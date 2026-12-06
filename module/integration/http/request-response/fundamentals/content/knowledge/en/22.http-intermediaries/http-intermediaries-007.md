# Via and forwarding traces across intermediaries

When calling `https://api.example/v1/orders/42`, a client may pass through a CDN, reverse proxy, API gateway, and service mesh before reaching the backend. Each component can speak different HTTP/1.1, HTTP/2, or HTTP/3 versions, terminate TLS, open new upstream connections, check caches, or return errors. Looking solely at the final status code makes it very hard to know **which HTTP forwarding hops the request actually traversed** and which HTTP version was received on each leg.

HTTP's **`Via`** field was designed to help describe the **intermediaries that forwarded a message**. It helps analyze intermediary chains, protocol capabilities, request loops, and differences between request and response paths. However, `Via` is **metadata inside an HTTP message**, not a digitally signed log, does not authenticate the proxy declaring it, and does not replace distributed tracing.

This lesson belongs to the **HTTP Intermediaries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module aims to understand the full HTTP request–response journey across URL, method, status code, headers, body, protocol version, and connection, and to practice analyzing caching, redirects, content negotiation, and transport errors so client–server communication preserves semantics. Here, we focus on forwarding traces and reading evidence at **each hop**.

After this lesson, you will be able to:

- Explain what `Via` is used for, its limitations, and its RFC 9110 syntax.
- Read `received-protocol`, `received-by`, pseudonyms, and optional comments in each `Via` element.
- Distinguish element ordering on **requests** versus **responses**, without confusing the HTTP version of an inbound hop with the next outbound hop.
- Distinguish `Via` from `Forwarded`, `X-Forwarded-*`, `traceparent`, request IDs, socket peers, and access logs.
- Read HTTP/1.1 ↔ HTTP/2 ↔ HTTP/3 flows, TLS termination, and backend selection without over-inferring from `Via`.
- Know how to use `Max-Forwards` with `OPTIONS`/`TRACE` for hop diagnostics while recognizing operational risks and limits.
- Analyze privacy, spoofing, missing/combined `Via` values, loops, cache hits, tunnels, redirects, and common error codes.
- Practice simulating **bidirectional forwarding trace generation/reading in memory** in Java 11 without sending network requests.

## 1. Which question does Via answer?

An illustrative path:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTP/2"| E["CDN edge"]
    E -->|"HTTP/1.1"| G["API gateway"]
    G -->|"HTTP/2"| O["Origin"]
    O --> G
    G --> E
    E --> C
~~~

Each hop can have its own **connection** and **HTTP version**. When an intermediary performs HTTP message forwarding and appends a trace per protocol rules, its `Via` element describes the **protocol on which it received the message** plus an identifier for that intermediary.

For example, the request sent to the origin may carry:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Via: 2 cdn-edge, 1.1 api-gateway
Accept: application/json

~~~

In this **specific model**:

- `2 cdn-edge` can indicate the CDN received the request over HTTP/2 from the client.
- `1.1 api-gateway` can indicate the gateway received the request over HTTP/1.1 from the CDN.
- That the origin received the request over HTTP/2 **cannot be deduced directly from the last element `1.1 api-gateway`**; that records the version the gateway **received**, not necessarily the version the gateway **sent upstream**.

The H1 transcript above is merely an example of how it looks on an H1 hop; if the origin receives H2, the logical field block follows H2 format with no H1 request line. The key is that `Via` travels alongside HTTP semantics across versions.

### 1.1. Practical purposes of Via

Per HTTP semantics, `Via` supports:

1. **Tracking message forwarding:** seeing which declared intermediaries forwarded the message.
2. **Diagnosing protocol capabilities:** observing received protocol versions at hops that added `Via`.
3. **Detecting and limiting loops:** comparing traces and route configs to spot requests looping back to a proxy.
4. **Investigating protocol errors:** locating HTTP/1.1 ↔ HTTP/2 ↔ HTTP/3 boundaries in complex architectures.
5. **Preserving forwarding context:** avoiding pure guesswork from a single final status.

### 1.2. Via cannot answer every question

| Question | Can `Via` answer it alone? | What extra source is needed? |
|---|---|---|
| Which intermediaries **declared** forwarding the message? | Yes, within the `Via` chain's limits | Config/logs to verify |
| Which HTTP protocol did an intermediary declare it received? | Yes, via `received-protocol` | ALPN/connection metrics to cross-check |
| End-user IP? | **No** | Socket peer and trusted `Forwarded`/`X-Forwarded-For` when needed |
| Who is the logged-in user? | **No** | Session/token and authentication |
| Did TLS protect every hop? | **No** | Per-hop TLS configuration and telemetry |
| Which backend instance handled it? | **No, not necessarily** | Route logs, upstream pool/instance, trace spans |
| Did the request hit a CDN cache? | Cannot infer fully | CDN cache/access logs, response metadata |
| Is the `Via` list cryptographic proof? | **No** | Authenticated peer, trusted logs, protected tracing |

**Principle:** `Via` is a **trace carried inside the message**, not a verified complete topology map.

## 2. Via syntax per RFC 9110

A `Via` value consists of a list of *received-protocol* and *received-by* pairs, with optional comments:

~~~text
Via: 1.1 proxy-a, 2 gateway-b
     └───────┘  └─────────┘
      element 1    element 2
~~~

Summarized grammar:

~~~abnf
Via               = # ( received-protocol RWS received-by [ RWS comment ] )
received-protocol = [ protocol-name "/" ] protocol-version
received-by       = ( uri-host [ ":" port ] ) / pseudonym
protocol-name     = token
protocol-version  = token
pseudonym         = token
~~~

This notation follows HTTP ABNF (RFC 9110): `#` denotes list syntax per HTTP field rules; `RWS` is required whitespace; `comment` has its own syntactic rules.

### 2.1. `received-protocol`: the protocol the proxy received

~~~http
Via: 1.1 proxy-a
~~~

`1.1` is the protocol version the proxy declares it **received the message** on. The protocol name `HTTP/` can normally be omitted when it is HTTP:

~~~http
Via: HTTP/1.1 proxy-a
~~~

These two examples are conceptually equivalent for an HTTP/1.1 received-protocol. **Never hardcode `1.1` just because a proxy is older software or the backend runs H1**; the value must reflect the **inbound hop's** protocol.

### 2.2. `received-by`: name, host:port, or pseudonym

~~~http
Via: 1.1 edge.example
~~~

~~~http
Via: 1.1 edge.example:8080
~~~

~~~http
Via: 1.1 edge-a
~~~

`received-by` identifies the intermediary as permitted for disclosure. It can use a hostname, host and port, or a **pseudonym** hiding real machine names. You do not have to expose internal IPs, pod hostnames, or detailed deployment names in responses sent to the Internet.

**A pseudonym is not a digital certificate.** Attackers can still type `Via: 1.1 edge-a`. Never put such names in an authentication allowlist as if they were verified peer identities.

### 2.3. Comments are optional, never for secrets

~~~http
Via: 1.1 edge-a (public edge), 2 gateway-b
~~~

Comments can assist diagnostics yet should never leak internal service names, access tokens, tenant IDs, or sensitive configs. When parsing, never apply a naive `split(",")` across **all** raw values without handling comment/quoted syntax per grammar; delimiters inside syntactic constructs will break hand-rolled splitters.

### 2.4. Commas record the order of received hops

~~~http
Via: 1.1 edge-a, 2 gateway-b, 1.1 service-proxy-c
~~~

Order inside the field matters: each forwarding intermediary can **append** its received entry, so elements appear in the recorded forwarding order.

Never sort the list alphabetically or deduplicate proxy names, since the same name can appear legitimately in complex topologies or in an actual loop.

### 2.5. Repeated field lines and lists

Two lines:

~~~http
Via: 1.1 edge-a
Via: 2 gateway-b
~~~

represent a list-valued field that recipients must interpret under HTTP field-combining rules, preserving element **order**. There is no rule to "take only the last Via line to learn all hops," and never extend `Via`'s list behavior to `Set-Cookie` — that field has its own exception.

### 2.6. Ports, IPv6, and tokens need a proper parser

If `received-by` uses an IPv6 literal, URI host syntax must be respected:

~~~http
Via: 1.1 [2001:db8::10]:8080
~~~

`2001:db8::10` belongs to the documentation IPv6 range. `[ ]` and `:8080` are syntactically significant; you cannot use `split(":")` to split host/port when IPv6 is present.

Limit size, entry count, comments, and total bytes before parsing externally supplied fields. Even a syntactically valid header, if huge, can exhaust parser resources or bloat logs.

## 3. Requests across multiple proxies: Via grows hop by hop

Suppose:

~~~text
Client --H2--> CDN edge --H1--> Gateway --H2--> Origin
~~~

Each intermediary adds an entry when forwarding the request:

| Step | Intermediary received message via | `Via` as request is forwarded on |
|---|---|---|
| Client sends to CDN | HTTP/2 | Initial request may have no `Via` |
| CDN → gateway | CDN received H2 | `Via: 2 edge-a` |
| Gateway → origin | Gateway received H1 | `Via: 2 edge-a, 1.1 gateway-b` |
| Origin processes | Origin receives H2 | Reads the value accompanying the request |

At the final hop, the logical H2 field block at the origin may be:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /v1/orders/42
via: 2 edge-a, 1.1 gateway-b
accept: application/json
~~~

These **are not** raw H2 wire bytes; H2 uses binary frames and field-block encoding. `:authority` specifies the HTTP target authority, while `via` is a regular field describing intermediaries that declared forwarding the message.

### 3.1. Common pitfall: entries record inbound protocol

In the example above:

~~~text
CDN receives HTTP/2 → it can record Via: 2 edge-a
CDN sends HTTP/1.1 → gateway receives H1
Gateway appends Via: 1.1 gateway-b
Gateway sends HTTP/2 → origin receives H2
~~~

Therefore, **`1.1 gateway-b` does not mean the gateway sent H1 to the origin**. It only records that the gateway **received H1** from the CDN. To learn the outbound protocol, check upstream connection/ALPN/telemetry or the next hop if it is also an intermediary recording its inbound protocol.

### 3.2. Via does not define the public URL

Client requests:

~~~text
https://api.example/v1/orders/42
~~~

Gateway may rewrite to:

~~~text
https://orders.internal:8443/orders/42
~~~

Yet `Via: 2 edge-a, 1.1 gateway-b` **describes neither paths, path rewrites, authority, nor backend IP**. To trace request targets across hops, inspect target URI logs, route configs, and trusted metadata.

### 3.3. When multiple backend replicas exist

A pool of `orders-1`, `orders-2`, and `orders-3` may sit behind one gateway. `Via` typically shows only the gateway's entry and does not guarantee identifying which instance processed the call. Never substitute Via for trace spans or upstream instance IDs.

## 4. Responses going back: response Via is the response-receiving chain

Consider:

~~~text
Request:
Client → Edge → Gateway → Origin

Response:
Origin → Gateway → Edge → Client
~~~

For **responses**, each intermediary can append an entry for the protocol **on which it received the response** along the return forwarding path. Consequently, the `Via` chain **seen by the client** does not have to match the `Via` chain seen by the origin on the request.

Suppose the hops are:

~~~text
Client --H2--> Edge --H1--> Gateway --H2--> Origin
Client <--H2-- Edge <--H1-- Gateway <--H2-- Origin
~~~

We can observe:

| Observation point | Illustrative trace | Meaning |
|---|---|---|
| Origin receives request | `Via: 2 edge-a, 1.1 gateway-b` | Edge received H2; gateway received H1 |
| Gateway receives origin response | No gateway response Via added yet | Gateway is receiving H2 from origin |
| Edge receives forwarded response | `Via: 2 gateway-b` | Gateway received an H2 response |
| Client receives response | `Via: 2 gateway-b, 1.1 edge-a` | Edge received an H1 response from gateway |

The response to the client can be written readably as:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Via: 2 gateway-b, 1.1 edge-a
Cache-Control: no-store

~~~

The H1 transcript above is solely a display example: in the actual model where the client receives H2, status travels via `:status` and field names are lowercase, not an H1 start-line. We print H1 here purely for readable syntax; **never infer the client used H1** from documentation formatting.

### 4.1. Why do request Via and response Via differ in order?

On requests, each proxy appends in the **client-to-origin** direction; on responses, each proxy appends in the **origin-to-client** direction. Thus "request trace" and "response trace" describe **two distinct forwarding passes**, even within one round trip.

Never build a validator requiring response `Via` to be a **byte-for-byte reversal** of request `Via`: caching, asymmetric routing, origin-generated `Via`, anonymization configs, failovers, and differing intermediaries can alter the traces.

### 4.2. What if the gateway generates the response itself?

A gateway may block authentication or return an error when no healthy backend exists:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Length: 0

~~~

In that case **the origin did not generate the response** for this request. Response `Via` cannot be read as proof an origin hop answered. When debugging, determine the **response source** (gateway, cache, WAF, or origin) from trusted logs or telemetry.

### 4.3. What if the return path is not completely symmetric?

Distributed edges, meshes, or intermediate caches can make request and response chains differ per message. Via reflects **the forwarding applications recorded on that message**, not a guaranteed symmetric physical topology diagram.

## 5. HTTP/1.1, HTTP/2, and HTTP/3 through Via

`Via` is a **general-semantic HTTP field**, usable across HTTP message versions. However, wire framing differs:

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Start-line | `GET /... HTTP/1.1` or status-line | No text start-line | No text start-line |
| Authority | `Host` | `:authority` | `:authority` |
| Status | Status-line in response | `:status` | `:status` |
| Header/field encoding | Header lines | Binary field blocks + frames | Field sections over QUIC |
| Stream multiplexing | Not like H2/H3 | Yes | Yes |
| `Via` | Field in H1 message | Regular field named lowercase `via` | Regular field named lowercase `via` |
| Hop-by-hop `Connection` | Has H1 semantics | Forbidden | Forbidden |

### 5.1. Version translation example

~~~text
Client --HTTP/3--> Edge --HTTP/2--> Gateway --HTTP/1.1--> Origin
~~~

A request arriving at the origin may carry logically:

~~~http
GET /items HTTP/1.1
Host: api.example
Via: 3 edge-a, 2 gateway-b

~~~

If the edge received H3 and the gateway received H2, those received-protocol values appear in the entries. **Yet the origin received H1** — something known definitively from the origin–gateway connection protocol, not from `2 gateway-b`.

### 5.2. TLS is a separate layer

The path might be:

~~~text
Browser --H3/QUIC-TLS--> CDN --H2/TLS--> Gateway --H1/cleartext--> Backend
~~~

`Via: 3 edge-a, 2 gateway-b` **does not prove**:

- Every hop uses TLS.
- Gateway/backend certificates are valid.
- mTLS or user authentication occurred.
- Whether the public URI is `https` or `http`, absent another verified source.

`Via` reports received protocol identifiers; **it does not carry TLS validation results**.

### 5.3. ALPN does not appear in Via

TLS can negotiate ALPN such as `h2` or `http/1.1`; HTTP/3 runs over QUIC with integrated TLS 1.3. To learn the actual protocol on each hop, cross-check `Via` against ALPN/HTTP-version metrics, connections, and gateway config. Never treat `Via` as stronger evidence than verified connection telemetry.

### 5.4. Protocol conversion must preserve HTTP semantics

A gateway receiving H1 and forwarding H2/H3 must handle:

- Request target/`Host` ↔ `:scheme`/`:authority`/`:path`.
- `Connection` and H1 hop-by-hop fields.
- `Content-Length`/`Transfer-Encoding: chunked` and DATA frames.
- Trailers, end-of-stream, response status, and body properly.

`Via` cannot fix a broken protocol translation. It only helps spot **which hops participated in forwarding** for investigation.

## 6. Via and Forwarded: two different questions

An upstream request may carry:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal
Via: 2 edge-a, 1.1 gateway-b
Forwarded: for=198.51.100.77;proto=https;host=api.example

~~~

Here:

- `Via` describes **forwarding intermediaries and received HTTP protocols**.
- `Forwarded` describes properties of the **request before the proxies**—calling node, public scheme/host—as declared by proxies.
- `Host: orders.internal` is the authority of the **current request** on the backend hop.

All three can hold simultaneously under a proxy contract; never merge them into a single `host` variable.

### 6.1. Comparing common fields

| Field | Focus | Can it be client-declared? | Is it user authentication? |
|---|---|---|---|
| `Via` | Forwarding intermediaries and received protocols | Yes | No |
| `Forwarded` | `for`, `by`, `host`, `proto` across proxies | Yes | No |
| `X-Forwarded-For` | Chain of prior peer addresses by convention | Yes | No |
| `X-Forwarded-Proto` | Proxy-declared scheme | Yes | No |
| `X-Forwarded-Host` | Public/prior host by convention | Yes | No |
| `Host` / `:authority` | Target authority of current request | Client-influenced, must validate | No |
| `Authorization` | HTTP credentials for the resource | Client-supplied, server **verifies** | Can be part of authentication |
| `traceparent` | Linking trace context across spans | Yes | No |
| `X-Request-ID` | Correlation ID by custom convention | Yes | No |

**Never authenticate a proxy by its `Via` name**, and never authenticate a user via `Forwarded: for=127.0.0.1`.

### 6.2. Via does not replace X-Forwarded-For

~~~http
Via: 1.1 edge-a
~~~

This entry **states no client address**. To identify peers outside the trusted proxy zone, use edge observations or a `Forwarded`/XFF chain emitted/normalized by a **verified edge**.

### 6.3. Forwarded does not replace Via

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

This field **does not reveal the received HTTP version of each intermediary**. `proto=https` describes the scheme, not `HTTP/2`. A client can speak HTTPS over HTTP/1.1, HTTP/2, or HTTP/3.

### 6.4. Fields do not automatically match up

A system might produce:

~~~http
Via: 1.1 edge-a
Forwarded: for=198.51.100.77;proto=https, for=192.0.2.10
~~~

Mismatched entry counts **do not prove** an attack or a missing hop. Some forwarding metadata can be created/omitted under differing policies; L4 passthrough and CONNECT do not parse inner HTTP payloads; proxies may replace private details; or requests may take complex paths. Cross-check topology and policy rather than inventing missing hops.

## 7. Via differs from distributed tracing and request correlation IDs

`Via` rides inside HTTP messages as a forwarding metadata list. **Distributed tracing** models spans, parent–child relationships, timings, service names, and execution states in observability systems. Both tools complement each other yet serve different purposes.

A request may carry:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Via: 2 edge-a, 1.1 gateway-b
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
X-Request-ID: req-demo-42

~~~

`traceparent` here is a **W3C Trace Context syntax example**, not an auth token; `X-Request-ID` is an application convention with no universal standard HTTP semantics.

### 7.1. Via lacks timings, span IDs, and per-service status

| Need | Via | Distributed tracing / logs |
|---|---|---|
| See declared forwarding proxies | Yes | Possibly, if proxies are instrumented |
| Know received HTTP version per entry | Yes | Must be recorded separately if instrumented |
| Know which hop spent 50 ms | No | Yes, via span timing |
| Know which upstream the gateway picked | No | Route/upstream spans and logs |
| Know which requests share one trace | Not designed for this | Trace ID |
| Know whether a response was a cache hit or origin | Cannot decide alone | Cache/server logs, spans, headers |
| Verify user authorization | No | Requires dedicated auth context; logs only aid diagnosis |

### 7.2. Trace context also has a trust boundary

Untrusted clients can craft arbitrary `traceparent` headers, so:

- Never use a trace ID as an API key or verified identity.
- Validate structure and length before logging or propagating.
- Restrict sampling, baggage, and attributes controllable by attackers.
- Never blindly copy `Forwarded`, `Cookie`, or `Authorization` into trace attributes.
- When crossing boundaries, instrumented gateways can start fresh spans and record verified route details.

Likewise, a `Via` entry resembling a real proxy name **does not prove** traffic traversed that proxy.

### 7.3. Correlation IDs join logs; they do not prove topology

A gateway may emit:

~~~text
request_id=req-0042
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
route=orders-v1
upstream=orders-2
status=200
~~~

Such logs are more useful than `Via` for finding instances, yet you still must know where the log was emitted, write permissions, timestamps, identity, and whether inputs were spoofed. Client-supplied correlation IDs should be sanitized/replaced per policy and never used as credentials.

## 8. Request loops and Max-Forwards: Via helps diagnose, not block on your behalf

A misconfigured proxy can forward requests back to itself:

~~~mermaid
flowchart LR
    C["Client"] --> A["Gateway A"]
    A --> B["Proxy B"]
    B -->|"Misrouted"| A
~~~

If looping continues, the system burns connections, CPU, header bytes, and latency. `Via` may show repetition:

~~~http
Via: 1.1 gateway-a, 2 proxy-b, 1.1 gateway-a
~~~

This is a **signal to investigate**, not a complete loop-detection algorithm:

- The same proxy can legitimately be traversed twice in certain architectures.
- Attackers can craft or inject `Via` matching gateway names.
- Some L4 tunnels add no `Via` to inner HTTP messages.
- Names may be pseudonyms or policy-normalized.

### 8.1. What does real loop prevention require?

Loop-prevention design should include:

1. Route graphs and upstream targets free of unintended cycles.
2. Detecting when a proxy is about to forward to **itself** or one of its aliases.
3. Limits on request forwarding hops, timeouts, and retries.
4. Verification of DNS/service discovery and fallback/upstream redirects.
5. Telemetry flagging repeated routes for the same request/trace.
6. Header size caps so loops cannot grow headers indefinitely.

`Via` is **a supporting signal**, not a replacement for those controls.

### 8.2. Max-Forwards for OPTIONS and TRACE

HTTP provides `Max-Forwards` to bound forwarding hops for requests using **`TRACE` or `OPTIONS`**. It is not a universal hop limit automatically enforced on every `GET`/`POST`.

~~~http
OPTIONS /v1/orders HTTP/1.1
Host: api.example
Max-Forwards: 2

~~~

Under the semantics for those two methods, an intermediary receiving the request checks the value:

- If `Max-Forwards: 0`, the intermediary **does not forward further** and handles the request as the final recipient for that method.
- If greater than 0 and forwarding, the intermediary decrements the value per rules.
- If the field is absent, do not invent an arbitrary hop limit.

An illustrative chain:

~~~text
Client OPTIONS ... Max-Forwards: 2
    ↓
Proxy A sees 2, forwards → sends 1
    ↓
Proxy B sees 1, forwards → sends 0
    ↓
Proxy C sees 0 → stops forwarding, handles request at C
~~~

This helps debug which layer receives a request **if intermediaries implement the semantics properly and permit those methods**. It does not guarantee revealing the entire topology.

### 8.3. Why is enabling TRACE broadly discouraged?

`TRACE` carries security considerations because it reflects the incoming request and can be abused. Many systems intentionally disable it. **Never enable TRACE in production merely to "inspect Via."** For diagnostics, use logs, tracing, metrics, or `OPTIONS` in permitted environments. Never send real credentials in a TRACE test.

### 8.4. Via and Max-Forwards differ

| Field | Semantics |
|---|---|
| `Via` | Trace of forwarding applications and received protocols |
| `Max-Forwards` | Forwarding hop limit for `TRACE`/`OPTIONS` per method rules |
| `Retry-After` | Suggested wait duration on certain responses, not a hop counter |
| `Connection: close` | Current HTTP/1.x connection control, not global route loop prevention |
| Trace ID | Telemetry correlation, not a proxy-enforced hop count |

## 9. Privacy, pseudonyms, and avoiding infrastructure exposure

An intermediary can identify itself with a descriptive name:

~~~http
Via: 1.1 edge-public.example, 2 payments-gateway-internal.svc.cluster.local
~~~

When responses travel out to the Internet, however, such names can leak infrastructure details, cloud regions, service topologies, or internal naming conventions externally. `received-by` supports **pseudonyms**, such as:

~~~http
Via: 1.1 edge-a, 2 gw-b
~~~

### 9.1. How do pseudonyms help?

- Reduce exposure of internal hostnames, ports, and addresses.
- Still allow operators to identify proxy chains via an internal mapping table.
- Keep sensitive tenant/workload names out of public logs.
- Provide identifiers stable enough for troubleshooting without pushing internal layout into public messages.

### 9.2. Never turn pseudonyms into credentials

`edge-a` is just a token inside an HTTP message. It has no signature and cannot act as an mTLS certificate or trusted-peer ACL. If a backend is configured "when seeing `Via: 1.1 edge-a`, skip WAF," attackers can send that exact string.

### 9.3. Minimizing disclosure while respecting forwarding duties

HTTP intermediaries have forwarding responsibilities under RFC 9110, including emitting `Via` traces appropriate to their forwarding role. **Reducing disclosure via allowed pseudonyms/identifiers** differs from **falsifying or arbitrarily deleting forwarding history**. When hiding internal info, design policies grounded in the standard and verified proxy behavior.

Do not reorder or delete entries created by other parties and treat the remaining `Via` as an intact audit log. Security policies may make portions of detail unobservable; record those limitations rather than fabricating paths.

### 9.4. Via is no place for user private data

Avoid putting into `Via`:

~~~text
Via: 1.1 alice-email@example
Via: 1.1 tenant-1234567890-secret-backend
~~~

These examples show **what not to do**: `Via` is for intermediary traces, not user emails, tokens, session IDs, or sensitive identifiers. Also govern server logs, tracing spans, and response headers to prevent PII exposure.

## 10. Trust boundaries: Via is also sender-declared data

An external client can send:

~~~http
GET /admin HTTP/1.1
Host: api.example
Via: 1.1 trusted-cdn, 2 internal-gateway
X-Forwarded-For: 127.0.0.1
Forwarded: for=127.0.0.1;host=admin.example;proto=https

~~~

This is an **unauthenticated request** regarding origin. The server must not infer from `Via` that the request passed through the CDN, nor from XFF that the caller is localhost.

### 10.1. Order of evidence

~~~mermaid
flowchart TD
    A["Receive HTTP request"] --> P["Verify socket peer / TLS identity"]
    P --> T{"Is peer an authorized proxy?"}
    T -->|"No"| R["Distrust forwarding metadata"]
    T -->|"Yes"| V["Validate contract, grammar, ingress path"]
    V --> C["Trusted normalized context"]
    C --> D["Route / auth / logging / cache policy"]
~~~

`Via` can be stored for diagnostics **after validation and sanitization**, yet never replaces:

- Proxy mTLS or service identity.
- Public host allowlists and TLS/listener policies.
- End-user authentication/authorization.
- Network policies preventing clients from bypassing edge/gateway.

### 10.2. The direct-to-backend bypass problem

~~~text
Intended path: Client → CDN → Gateway → Backend
Bypass path:   Client ────────────────→ Backend
~~~

If a backend exposes a TCP port directly to the Internet and trusts `Via: 1.1 gateway` as proof, attackers can reach it without passing edge policies. **Restrict ingress paths and verify the real proxy peer** before using any metadata.

### 10.3. Via cannot verify client address information

A `Via: 1.1 proxy-a` entry alone does not disclose the client's remote IP ahead of the proxy. If rate limiting needs IPs, use the **address observed by a trusted edge**, passed via an authorized mechanism such as stripped/normalized `Forwarded`/`X-Forwarded-For`. Never use a Via pseudonym as a per-user rate-limit key.

### 10.4. Host, Forwarded host, Via, and DNS are distinct layers

~~~http
GET /v1/orders HTTP/1.1
Host: orders.internal
Via: 1.1 gateway-a
Forwarded: for=198.51.100.77;proto=https;host=api.example

~~~

- `Host: orders.internal` — current request's authority per backend hop contract.
- `Forwarded: host=api.example` — proxy-declared public/prior host.
- `Via: 1.1 gateway-a` — proxy-declared received protocol and received-by.
- Socket peer and DNS — network connection info outside these three fields.

Never let a `Via` value drive authorization or route to an admin backend.

### 10.5. Preventing HTTP header and log injection

If a system concatenates:

~~~text
logLine = "via=" + rawRequestVia
~~~

without filtering control characters and capping bytes, attackers can corrupt logs. Building raw response headers from untrusted strings can even risk response splitting in buggy stacks. Use compliant HTTP parsers/libraries, validate `received-by`, escape/sanitize logs, and avoid logging all raw request headers.

### 10.6. Untrusted traces do not alter HTTP status semantics

A spoofed `Via` may warrant rejection on policy or syntax grounds, yet `Via` itself does not decide whether a user receives `401`/`403`/`429`. Those statuses must reflect real authentication, authorization, and quotas, not proxy names claimed by an attacker.

## 11. CDN, cache, gateway, and the true response producer

A request may be served from cache:

~~~mermaid
flowchart TD
    C["Client HTTPS GET"] --> E["CDN edge"]
    E --> H{"Valid fresh cache entry?"}
    H -->|"Yes"| R["CDN returns response"]
    H -->|"No"| G["Gateway"]
    G --> O["Origin"]
    O --> G
    G --> R
    R --> C
~~~

On a cache hit, **the origin never receives the request**. A response carrying `Via` does not prove the origin just processed that request.

### 11.1. Via and cache metadata have different jobs

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Cache-Control: public, max-age=120
Age: 23
Via: 1.1 edge-cache
Content-Length: 5

hello
~~~

This illustrative response has a 5-byte ASCII body `hello`. `Age: 23` states an estimated age per HTTP Caching rules; `Via` reports proxy forwarding. **`Via` carries no freshness lifetime, validator, cache-hit flag, or cache key.**

A cache may emit diagnostic fields like `Cache-Status` per standard/custom support, yet you should not infer a specific cache mechanism solely from a Via entry.

### 11.2. Cache hits and request Via

A client request reaching the edge might carry `Via` from a client-side forward proxy. The CDN then returns a cache hit. **The request trace the origin normally sees does not exist for that call** because no origin request happened. Inspect edge access logs, caching headers, and trace spans instead of hunting for a Via line in origin logs.

### 11.3. Content negotiation and Vary

Request:

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120
Via: 1.1 edge-cache

~~~

`Vary` guides cache representation selection, whereas `Via` does not. Never put `Via` arbitrarily into a cache key; likewise, never merge two public hosts/tenants just because they share a `Via` pseudonym.

### 11.4. Shared caches and private data

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: sid=REDACTED

~~~

Shared caches must obey strict restrictions on requests carrying `Authorization` and response directives. For sensitive personal data, APIs commonly use:

~~~http
Cache-Control: private, no-store
~~~

A valid `Via` does not prove cache safety or authorize sharing account data. Separate **cache correctness** from **forwarding traces**.

### 11.5. Impact on redirects

A gateway can return:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example/v2/orders/42
Content-Length: 0

~~~

When a client follows `Location`, it makes a **new request**. The `Via` trace of the follow-up request **does not have to match** the earlier one due to DNS, cache, edge region, auth, or route changes. Never merge two requests into one message just because they belong to one redirect chain.

## 12. Forward proxies, CONNECT tunnels, TLS passthrough, and trace gaps

Not every component on the path is an **HTTP intermediary able to read the current HTTP message**.

### 12.1. Standard HTTP forward proxy

A client using a forward proxy for HTTP may send:

~~~http
GET http://catalog.example:8080/items HTTP/1.1
Host: catalog.example:8080
Accept: application/json

~~~

The proxy receives an **absolute-form** request-target, determines the destination from the absolute URI, and can forward to the origin as:

~~~http
GET /items HTTP/1.1
Host: catalog.example:8080
Via: 1.1 corp-proxy
Accept: application/json

~~~

Here `Via: 1.1 corp-proxy` reports the HTTP/1.1 inbound proxy reception; it does not replace `Host`. `Host` and target URI must be processed per HTTP/1.1 rules; a valid `Via` value cannot rescue a request routed to the wrong authority.

### 12.2. CONNECT tunnel to an HTTPS origin

With an HTTP/1.1 forward proxy:

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

The proxy may return a success response establishing the tunnel. Once the tunnel starts, the client sends **TLS bytes** through it to the remote TLS endpoint. In a standard CONNECT tunnel:

- The proxy knows the tunnel target `api.example:443`.
- The proxy knows socket peers and CONNECT request metadata.
- The proxy **does not decrypt** HTTP requests/responses inside TLS.
- It cannot append `Via` to **encrypted HTTP messages inside the tunnel** without authorized TLS termination/inspection.

Therefore, if the origin sees a request lacking the corporate forward proxy's `Via`, that **does not prove no proxy exists**; it may have established an outer CONNECT tunnel.

### 12.3. `200 Connection Established` differs from an API `200 OK`

A `200` on CONNECT merely marks successful tunnel setup per CONNECT semantics. Afterward come the client TLS handshake and HTTP requests to `/v1/orders`. Never count that `200` as the API's response.

### 12.4. TLS passthrough at Layer 4

~~~text
Client == TLS (protected H2/H3 content) ==> L4 device ==> TLS endpoint
~~~

An L4 passthrough load balancer does not terminate TLS to read HTTP messages, so it cannot append `Via` **inside encrypted messages**. It may keep its own transport/load-balancer logs, which are not equivalent to HTTP `Via`.

If an organization performs authorized TLS inspection, the trust model changes: the proxy terminates one TLS session, reads HTTP, and opens a new session, enabling Via handling as an HTTP intermediary. **Never equate passthrough with termination.**

### 12.5. PROXY protocol is not Via

An L4 load balancer can convey source/destination addresses via **PROXY protocol** if downstream listeners support it and restrict peers. PROXY protocol uses its own **transport-layer** framing, not an HTTP field line. Never inject:

~~~text
Via: 1.1 edge-a
~~~

into a TLS byte stream as a substitute for PROXY protocol. That breaks handshakes and provides no identity proof. For both forms of metadata, verify the **actual peer** before trusting source data.

## 13. Via and hop-by-hop failure diagnostics

`Via` helps spot which forwarding hops touched a message, yet every status must still be checked against the **response producer**:

| Status / symptom | Appropriate interpretation | What else to inspect |
|---|---|---|
| `400 Bad Request` | Malformed HTTP request, Host, Via, or invalid framing | Parser logs at receiving hop |
| `401 Unauthorized` | Origin/API requires authentication | `WWW-Authenticate`, token/session |
| `403 Forbidden` | Authorization/WAF/policy rejection | Policy at gateway or backend |
| `407 Proxy Authentication Required` | Forward proxy requires authentication | `Proxy-Authenticate`, before CONNECT finishes |
| `421 Misdirected Request` | Authority incompatible with connection/origin served | TLS/SNI, `:authority`, H2 coalescing |
| `429 Too Many Requests` | Quota/rate limit exceeded | Rate-limit key, `Retry-After` if present |
| `431 Request Header Fields Too Large` | Header section too large, possibly due to Via chain | Header bytes, element count, loops |
| `502 Bad Gateway` | Gateway hit invalid upstream response or corresponding proxy error | Protocol/TLS/framing, upstream logs |
| `503 Service Unavailable` | No ready backend or overload/maintenance | Service discovery, pool health |
| `504 Gateway Timeout` | Gateway missed upstream response deadline | Timeout phase, deadlines, retries |
| `200 OK` yet origin has no log | CDN/cache hit or another responder | Cache logs, `Age`/`Cache-Status` if present |

### 13.1. Via may not reveal where the error originated

Suppose a client receives:

~~~http
HTTP/1.1 502 Bad Gateway
Via: 1.1 edge-a, 2 gateway-b
Content-Length: 0

~~~

You cannot conclude **`gateway-b` received `502` from the origin** solely from seeing `2 gateway-b`. The gateway may have generated `502` on upstream TLS failure; the edge may have generated `502` on an invalid gateway message; and entries appeared per forwarding policy. You need **upstream status, error phase, and request ID** from logs.

### 13.2. 504 after a state-changing request

If `POST /payments` reached the backend and the gateway timed out, the origin failing to reply on time **does not prove the transaction failed to commit**. A `Via` entry does not determine retryability. Use idempotency contracts, deduplication keys, transaction lookups, deadlines, and retry budgets.

### 13.3. 431 when a Via chain balloons

If a proxy loop grows `Via` across many hops, recipients may return `431` due to oversized headers. Raising header limits endlessly will not stop the loop; fix routing, cap forwarding/retries, and sanitize input. `431` can also stem from cookies or other large headers, not just Via.

### 13.4. Pre-HTTP TLS errors have no status

If a client rejects the edge certificate or a gateway fails upstream verification, **the TLS handshake can fail before any HTTP message**. Only when a gateway emits an HTTP response to the client does a status like `502` appear. Never claim "every TLS error is HTTP 502."

### 13.5. Absent response Via does not prove a direct path

Possible reasons include:

- The client received a response generated directly by an intermediary under its policy.
- Messages traveled inside a TLS tunnel unread by outer proxies.
- Some hops were L4 proxies rather than HTTP forwarders.
- Implementations were non-compliant or configured to suppress/strip info.
- The request went through a cache/reverse proxy with its own behavior.

**Diagnostic conclusions should say "no Via observed in the response,"** rather than asserting "no proxy existed."

## 14. Workflow for observing and diagnosing multi-intermediary requests

A practical workflow:

~~~text
Client URL / request method
        ↓
Connection to edge: DNS, TLS, ALPN, HTTP version
        ↓
Inbound HTTP message: Host/:authority, Via, Forwarded
        ↓
Gateway routing: route, upstream pool, protocol conversion
        ↓
Origin processing or cache/gateway-generated response
        ↓
Response: status, Via, cache/redirect fields, body
        ↓
Correlate using trace ID + per-hop access logs
~~~

### 14.1. Build a two-way table

| What to record | Request path | Response path |
|---|---|---|
| Source and destination per connection | Client→edge→gateway→origin | Origin→gateway→edge→client |
| Inbound HTTP version at each proxy | H2 / H1 / H2 | H2 / H1 / H2 in reverse |
| `Via` | Entries appended forwarding request | Entries appended forwarding response |
| Target URI/authority | May be rewritten across hops | `Location` may point to public URL |
| Status-emitting layer | N/A | Origin, cache, gateway, or edge |
| Log correlation | Trace/request ID | Same trace or contract link |

### 14.2. What to record in logs

An internal access log might look like:

~~~text
time=2026-11-29T09:00:00Z
request_id=req-example-42
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
hop=gateway
received_http=1.1
forwarded_http=2
route=orders-v1
upstream_pool=orders-service
upstream_status=200
response_status=200
duration_ms=32
~~~

This data is **illustrative**, not real system output. `received_http` and `forwarded_http` are separated intentionally so inbound `Via` protocol is not confused with outbound protocol.

Never log `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, or query secrets. If logging raw Via/Forwarded for debugging, restrict access, bound length, and sanitize control characters.

### 14.3. Common CLI checks

Reference commands (**not executed in this lesson**):

~~~bash
# Observes only the public endpoint curl actually connects to.
curl -v -I https://api.example/

# Requests HTTP/2 if curl supports it; does not force H2 selection.
curl --http2 -v https://api.example/

# Runs only if curl supports HTTP/3 and infrastructure permits QUIC/UDP.
curl --http3 -v https://api.example/

# Inspects TLS/ALPN of a TCP/TLS public connection.
openssl s_client -connect api.example:443 \
  -servername api.example -alpn h2,http/1.1
~~~

These commands **cannot see the gateway→backend connection** when hitting only the public endpoint. `openssl s_client` checks TCP/TLS here, not HTTP/3 over QUIC directly.

When using `curl -I`, remember it normally sends `HEAD`, which servers may handle differently from GET; never conclude streaming/POST behavior solely from a HEAD check.

### 14.4. When multiple Via field lines appear

Record the field respecting list semantics and order before drawing conclusions. An HTTP API may expose `allValues("Via")` instead of `firstValue("Via")`. **Never join strings in a way that breaks quote/comment grammar**, and never assume the first or last entry is the only proxy.

### 14.5. The best starting point is the first anomalous event

Suppose the client sees `502`, yet gateway logs show the upstream handshake failed right after receiving an H1 request. Investigate TLS/certificates on **gateway→upstream** first rather than changing client HTTP versions just because Via lists `1.1 gateway`.

If the client sees `200` with no origin log, check **edge cache hits** first. If a request has repeated proxies in Via, inspect **routing loops** and retries before raising header limits.

## 15. Java 11+: simulating bidirectional Via construction without network calls

This Java 11 example builds trace lists **in memory**. It simulates two proxies with distinct inbound protocols on the request and response paths. The program **opens no sockets, sends no HTTP requests, runs no HTTPS/TLS handshakes, and parses no raw wire formats**.

~~~java
import java.net.http.HttpHeaders;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.StringJoiner;

public final class ViaHopTraceDemo {
    // Versions cover only H1/H2/H3 examples, not a general parser.
    static final Set<String> DEMO_VERSIONS =
        Set.of("1.1", "2", "3");

    static final class ReceivedHop {
        final String receivedVersion;
        final String pseudonym;

        ReceivedHop(String receivedVersion, String pseudonym) {
            if (!DEMO_VERSIONS.contains(receivedVersion)) {
                throw new IllegalArgumentException(
                    "Unsupported demo version");
            }
            if (!pseudonym.matches("[a-z][a-z0-9-]{0,31}")) {
                throw new IllegalArgumentException(
                    "Invalid demo pseudonym");
            }
            this.receivedVersion = receivedVersion;
            this.pseudonym = pseudonym;
        }

        String asViaElement() {
            return receivedVersion + " " + pseudonym;
        }
    }

    static void appendReceivedHop(
        List<ReceivedHop> trace,
        String actuallyReceivedVersion,
        String intermediaryPseudonym
    ) {
        trace.add(new ReceivedHop(
            actuallyReceivedVersion, intermediaryPseudonym));
    }

    static String renderVia(List<ReceivedHop> trace) {
        StringJoiner list = new StringJoiner(", ");
        for (ReceivedHop hop : trace) {
            list.add(hop.asViaElement());
        }
        return "Via: " + list;
    }

    public static void main(String[] args) {
        // Request: client --H2--> edge --H1--> gateway --H2--> origin.
        List<ReceivedHop> requestVia = new ArrayList<>();
        appendReceivedHop(requestVia, "2", "edge-a");
        appendReceivedHop(requestVia, "1.1", "gateway-b");

        System.out.println(renderVia(requestVia));
        // Via: 2 edge-a, 1.1 gateway-b

        // Response: origin --H2--> gateway --H1--> edge --H2--> client.
        List<ReceivedHop> responseVia = new ArrayList<>();
        appendReceivedHop(responseVia, "2", "gateway-b");
        appendReceivedHop(responseVia, "1.1", "edge-a");

        System.out.println(renderVia(responseVia));
        // Via: 2 gateway-b, 1.1 edge-a

        // Any client can send a Via that looks very trustworthy.
        HttpHeaders untrustedClientFields = HttpHeaders.of(
            Map.of(
                "Via",
                List.of("1.1 internal-admin-proxy")
            ),
            (fieldName, fieldValue) -> true
        );

        System.out.println(
            untrustedClientFields.allValues("Via"));
        // [1.1 internal-admin-proxy] - NOT proof of proxy identity

        // Do not read client headers to populate requestVia/responseVia:
        // ReceivedHop entries come from verified simulated hops.
        System.out.println(requestVia.size());
        // 2
    }
}
~~~

### 15.1. Four things the program demonstrates

1. Each entry stores an intermediary's **received protocol** and **pseudonym**.
2. Request Via `2 edge-a, 1.1 gateway-b` differs from response Via `2 gateway-b, 1.1 edge-a`.
3. An `HttpHeaders` object can hold a valid-looking Via string from client input, yet **cannot authenticate its source**.
4. The program emits each entry upon a simulated "hop received message" event. **Never infer outbound protocol from the last entry's received-protocol.**

### 15.2. Intentional limitations

- The program generates only a **syntax subset**: `1.1`, `2`, `3` and simple pseudonyms. RFC 9110 also allows protocol-names, hostnames/ports, comments, and richer syntax.
- It does not parse client-sent `Via` values, handle multiple field lines, or unescape/parse nested comments.
- It never calls `java.net.http.HttpClient.send(...)`; no DNS, TLS, ALPN, H1/H2/H3 negotiation, or network observation occurs.
- No real reverse proxy, request/response forwarding, `Max-Forwards`, caching, redirects, or authentication exist.
- `ReceivedHop` objects are not cryptographically verifiable traces; production requires independent peer identity/logs/tracing.
- When implementing a real proxy, **process upstream Via entries per RFC**; do not take this fresh-list demo as permission to wipe valid earlier entries.

### 15.3. Distinguishing simulated records from evidence-backed logs

In the code, `"2"` is passed as an **assumed-known string**. At real runtime, an intermediary must read the protocol version of the message it actually parsed/received. If middleware trusts a custom client field like `X-Http-Version: 2`, any Via built from it **does not reflect transport evidence**.

To know TLS/mTLS on a connection, pull listener TLS telemetry rather than substituting `Via` or `X-Forwarded-Proto`.

## 16. Test matrix for Via and forwarding traces

| Scenario | Illustrative observation | Safe conclusion |
|---|---|---|
| Edge receives H2, gateway receives H1 | `Via: 2 edge-a, 1.1 gateway-b` | Both entries describe **inbound protocols** |
| Origin receives H2 | Last entry is still `1.1 gateway-b` | No contradiction; gateway outbound is H2 |
| Response returns | `Via: 2 gateway-b, 1.1 edge-a` | Response Via need not match request Via |
| Client sends Via itself | `Via: 1.1 trusted-edge` | Never treat as proxy identity |
| User uses corporate CONNECT proxy | Origin sees no Via from corporate proxy | Does not prove proxy absent; tunnel may not inspect inner HTTP |
| L4 passthrough | Adds no Via to encrypted HTTP | L4 does not parse HTTP messages |
| CDN cache hit | Backend has no request log | May be valid; inspect cache |
| Gateway self-generates 503 | `Via` still appears on response | Does not prove origin processed request |
| H1 → H2 | `Via` remains a regular HTTP field | Framing must translate properly; do not copy `Connection` |
| Two Via field lines | `Via: 1.1 a` and `Via: 2 b` | Parse as ordered list; do not pick only first/last |
| IPv6 received-by | `Via: 1.1 [2001:db8::10]:8080` | Parse valid authority; never split on colon |
| Pseudonym | `Via: 1.1 edge-a` | Reduces host leakage; does not self-authenticate |
| Comment in Via | `Via: 1.1 edge-a (public edge)` | Comments are optional; parse per grammar |
| Repeated proxy in Via | `Via: 1.1 a, 2 b, 1.1 a` | Suspect loop; check logs and route graph |
| OPTIONS Max-Forwards 0 | Intermediary receives at that hop | Do not forward request further under these semantics |
| GET with Max-Forwards 0 | GET request | Do not treat as a general hop limit for GET |
| Too many entries | Oversized header section | May return 431; cap size and fix loop |
| Redirect `308` | Client may make a new request | Subsequent request's Via may differ |
| Source IP in Forwarded | `Forwarded: for=...` | Absent from Via; needs trusted chain |
| Personalized response via CDN | Has edge `Via` | Does not prove safe caching; inspect `Cache-Control`/auth |
| Client TLS handshake failed | No HTTP response | No status/Via to read for that attempt |
| Origin 502 | Proxy chain present | Inspect which hop emitted 502 and upstream error phase |
| Valid trace context | `traceparent: ...` | Correlation only, not authentication |
| Gateway changes public Host | `Host: orders.internal` | Via carries no public URI contract |

### 16.1. Minimum tests before deploying a proxy to production

1. Measure received/outbound protocols at every hop and confirm `Via` declares **received** accurately.
2. Inspect request Via at origin and response Via at client, noting **direction**.
3. Test multiple requests over one H2 connection targeting different valid authorities.
4. Test client-forged `Via`/`Forwarded`/`X-Forwarded-*`; verify authorization cannot be bypassed.
5. Test cache hits, origin errors, gateway-generated errors, and upstream timeouts.
6. Test malformed HTTP/1.1 framing, duplicate fields, and header-section size caps.
7. Test route loops and timeout/retry budgets in staging; never force production to expose `TRACE`.
8. Verify pseudonyms and logs do not leak internal hosts, tokens, or sessions.

## 17. Worked scenario exercises

### Exercise A — Reading a single Via element

~~~http
Via: 1.1 edge-a
~~~

**Question:** What do `1.1` and `edge-a` represent?

**Solution:** `1.1` is the **received-protocol** intermediary `edge-a` reports it received the message on; `edge-a` is the `received-by` pseudonym or node name. Do not infer `edge-a` sent HTTP/1.1 upstream.

### Exercise B — Request Via across two hops

Client sends H2 to edge; edge sends H1 to gateway; gateway sends H2 to origin.

**Question:** What `Via` can the request at the origin carry?

**Solution:** `Via: 2 edge-a, 1.1 gateway-b`. Edge received H2, gateway received H1; origin receives H2 on the final connection, yet that H2 protocol **is not described by the last entry `1.1 gateway-b`**.

### Exercise C — Does response Via match request Via?

Response travels origin→gateway over H2, gateway→edge over H1, edge→client over H2.

**Question:** What might response Via at the client be?

**Solution:** `Via: 2 gateway-b, 1.1 edge-a`. Those are the inbound protocols when gateway and edge **received the response**. Order differs from Exercise B's request Via because the message travels in reverse.

### Exercise D — Outbound protocol

~~~http
Via: 1.1 gateway-b
~~~

**Question:** Can you assert the gateway sent the request to the origin over HTTP/1.1?

**Solution:** No. The value states the gateway **received** HTTP/1.1. Outbound may be H1/H2/H3 per config and connection; check per-hop telemetry.

### Exercise E — HTTP/3 and Via

Client uses H3 to CDN; CDN uses H2 to gateway; gateway uses H1 to origin.

**Question:** How might the request trace look?

**Solution:** `Via: 3 edge-a, 2 gateway-b` if intermediaries declare received protocols per this model. `3` does not prove gateway→origin used H3; the origin receives H1.

### Exercise F — Is Via a user IP?

~~~http
Via: 1.1 edge-a
Forwarded: for=198.51.100.77
~~~

**Question:** Which field carries the proxy-claimed calling node address?

**Solution:** `Forwarded: for=198.51.100.77`; `Via` identifies proxy/protocol. Even so, `Forwarded` requires a trusted boundary before using the address as a policy signal.

### Exercise G — Via pseudonym

~~~http
Via: 1.1 gw-a
~~~

**Question:** Is `gw-a` sufficient for the backend to verify the request came from the official gateway?

**Solution:** No. Pseudonyms are self-declared HTTP data; verify socket peer/mTLS/workload identity instead of using `Via` as credentials.

### Exercise H — IPv6 received-by

~~~http
Via: 1.1 [2001:db8::10]:8080
~~~

**Question:** Can you `split(":")` and take the first token as the host?

**Solution:** No. IPv6 has multiple colons and square brackets delimiting the literal; use an appropriate URI/Via parser.

### Exercise I — Commas and comments

~~~http
Via: 1.1 edge-a (public edge), 2 gateway-b
~~~

**Question:** Is splitting the raw field on every comma and stripping parenthesized text arbitrarily good enough?

**Solution:** Not for a general parser. Handle `comment` grammar, escapes, and delimiters per RFC before splitting the list, then preserve entry order.

### Exercise J — Multiple Via field lines

~~~http
Via: 1.1 edge-a
Via: 2 gateway-b
~~~

**Question:** Does reading only the first `Via` line give the complete trace?

**Solution:** No. `Via` has list semantics; recipients must handle multiple field lines per combining rules and preserve order.

### Exercise K — Client spoofs gateway name

An Internet client sends:

~~~http
Via: 1.1 internal-gateway
~~~

**Question:** Should the backend skip authorization thinking the request passed the gateway?

**Solution:** No. Attackers can fabricate fields; authenticate the connection peer and enforce authentication/authorization independently.

### Exercise L — Direct-to-backend bypass

A backend exposes a public TCP port while security lives solely in the CDN. Direct requests still carry `Via: 1.1 trusted-cdn`.

**Solution:** This is a bypass risk. The backend must restrict ingress and authenticate the real gateway/CDN peer; headers cannot prove CDN traversal.

### Exercise M — CONNECT tunnel

Client goes through a corporate forward proxy via `CONNECT api.example:443`; TLS to the origin is not decrypted.

**Question:** Must the origin see the corporate proxy's Via inside the tunneled HTTP request?

**Solution:** No. Tunnel proxies forward TLS bytes without reading/modifying encrypted inner HTTP messages. A proxy can exist on the transport path without an entry in inner HTTP Via.

### Exercise N — L4 TLS passthrough

An L4 load balancer does not terminate TLS.

**Question:** Does it automatically insert `Via` into HTTP/2 inside TLS?

**Solution:** Not when purely passing through. It cannot read/edit encrypted HTTP fields, even if it keeps transport-level logs.

### Exercise O — Loops and repeated Via

~~~http
Via: 1.1 proxy-a, 2 proxy-b, 1.1 proxy-a
~~~

**Question:** Is this guaranteed to be a loop?

**Solution:** It is a suspicious clue, not complete proof. Cross-check the route graph, aliases, telemetry, and request ID; attackers can also spoof Via. Fix loops via routing/limits, not just deleting entries.

### Exercise P — OPTIONS Max-Forwards

Proxy A receives `OPTIONS /debug` with `Max-Forwards: 1` and forwards to proxy B.

**Question:** What value is sent onward if A follows proper semantics?

**Solution:** `Max-Forwards: 0`. Receiving 0, B stops forwarding and handles OPTIONS as the final recipient per HTTP rules.

### Exercise Q — GET Max-Forwards

Client sends:

~~~http
GET /orders HTTP/1.1
Host: api.example
Max-Forwards: 0

~~~

**Question:** Is there a general rule forcing every proxy to stop forwarding GET due to this field?

**Solution:** No. `Max-Forwards` is defined for `TRACE` and `OPTIONS`, not as a universal hop limit across all methods. Proxies need separate loop/timeout policies for GET.

### Exercise R — Cache hit

Client receives `200 OK` with `Via: 1.1 edge-cache` yet the origin has no request log.

**Solution:** The edge may have returned a valid cache hit. Check `Cache-Control`, `Age`, `Vary`, and cache logs before assuming a dropped request.

### Exercise S — `Age` and `Via`

~~~http
Age: 23
Via: 1.1 edge-cache
~~~

**Question:** Which field relates to estimated age under caching semantics?

**Solution:** `Age`. `Via` describes forwarding intermediaries; it does not state cache freshness or hit/miss.

### Exercise T — Content negotiation

Response carries:

~~~http
Vary: Accept-Language, Accept-Encoding
Via: 1.1 edge-cache
~~~

**Question:** Can the cache ignore `Vary` just because `Via` identifies the same edge?

**Solution:** No. Caches must obey representation selection conditions per `Vary` and target URI; Via alters neither cache keys nor freshness rules.

### Exercise U — Gateway-generated 503

Client receives `503` with the edge's `Via`, and no backend log exists.

**Question:** Can you conclude the backend sent `503`?

**Solution:** No. The gateway/edge may have generated the response when no healthy upstream existed; check status source in logs.

### Exercise V — TLS failure

Browser distrusts the public edge certificate and receives neither a status line nor Via.

**Solution:** TLS handshake/validation can fail **before any HTTP response**. There is no HTTP status/Via to inspect for that attempt; inspect TLS certificate/hostname.

### Exercise W — Traceparent and Via

~~~http
Via: 1.1 gateway-a
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

**Question:** Can you use a trace ID as an API key or Via as a span timeline?

**Solution:** No. `traceparent` aids distributed tracing correlation, not credentials; `Via` lists forwarding metadata without durations or span timing.

### Exercise X — Combining all evidence

Browser sends H2 to edge, edge sends H1 to gateway, gateway sends H2 to origin. Backend sees:

~~~text
:method: GET
:scheme: https
:authority: orders.internal
:path: /orders/42
via: 2 edge-a, 1.1 gateway-b
forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

**Question:** Distinguish public host, upstream authority, received HTTP versions, and user address.

**Solution:** `orders.internal` is the backend request authority under the illustrative contract. `api.example` is the **proxy-declared** public/prior host inside `Forwarded`. Edge reports receiving H2, gateway reports receiving H1; origin receives H2 on gateway→origin. `198.51.100.77` is a proxy-declared observed node, **not an authenticated user**; verify the trusted proxy chain before relying on it. `Via` proves neither TLS nor identity across all hops.

## 18. Operational checklist and references

### 18.1. When designing systems

1. **Draw hops:** client→CDN→gateway→origin, marking where HTTP is parsed versus pure L4/tunnels.
2. **Track inbound and outbound versions separately** per intermediary, since `Via` records received protocols.
3. **Read Via directionally:** request Via and response Via are built along two separate forwarding passes.
4. **Preserve field semantics:** parse lists/received-by/comments accurately, keep entry order, and bound length.
5. **Use pseudonyms where appropriate** to avoid exposing internal hostnames, ports, or topology.
6. **Never trust Via as credentials:** authenticate socket peer/mTLS/service identity and ingress boundaries.
7. **Never confuse Via with Forwarded:** source IP and public scheme/host need a separate verified contract.
8. **Never confuse Via with tracing:** use spans/logs/trace IDs to measure timing, routes, and upstream instances.
9. **Prevent route loops:** audit upstream targets, aliases, retries, timeouts, and header growth.
10. **Scope Max-Forwards properly:** `TRACE`/`OPTIONS` where permitted, never arbitrarily applied to POST/GET.
11. **Account for caches/redirects separately:** CDN hits create no origin requests; redirects create new requests.
12. **Check H1/H2/H3 conversion:** field names, pseudo-headers, framing, and connection-specific fields.
13. **Read status with producer:** 502/503/504 cannot be attributed to a hop from Via alone.
14. **Protect observability:** never log secrets, sanitize raw header fields, and bound PII/retention.

### 18.2. When investigating an incident

~~~text
1. Public URL, method, HTTP status, and timestamp
            ↓
2. Endpoint client connected to, TLS/ALPN, protocol version
            ↓
3. Request Via at observable hops
            ↓
4. Trusted peer identity, route, upstream protocol, trace ID
            ↓
5. Response source: origin, gateway, CDN/cache, WAF
            ↓
6. Response Via + cache/redirect/content metadata
            ↓
7. Cross-check logs starting at the first hop diverging from expectations
~~~

Absent `Via` does not prove no proxy exists. Present `Via` does not prove that proxy truly participated. **The right mindset treats Via as one trace clue to verify against per-connection evidence and authenticated logs.**

**Conclusion:** `Via` is most valuable when you understand **both forwarding directions**, **each intermediary's inbound protocol**, and the **trust limits** of data carried inside HTTP messages. It helps locate protocol conversions and investigate loops, yet cannot replace `Forwarded`, distributed tracing, connection/TLS telemetry, cache metadata, or authentication. To trace the full request–response journey accurately, combine all those layers per their exact semantics and trust boundaries.

### 18.3. Normative sources and further reading

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request–response semantics, intermediaries, message forwarding, and HTTP fields.
- [RFC 9110 — Section 7.6.3: Via](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.3): `Via` syntax, received-protocol, received-by, pseudonyms, and field purpose.
- [RFC 9110 — Section 7.6.2: Max-Forwards](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.2): forwarding limits for `TRACE` and `OPTIONS`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): request-target, `Host`, connection management, message framing, and `Transfer-Encoding`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, field blocks, streams, protocol conversion, and connection-specific field restrictions.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP semantics over QUIC streams and field sections.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `for`, `by`, `host`, `proto`, and duties protecting proxied information.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Age`, `Vary`, freshness, and shared caches.
- [RFC 9211 — Cache-Status HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9211.html): cache metadata when implemented, distinct from `Via`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` and `431 Request Header Fields Too Large`.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): authority, URI host/port, and reference syntax.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS peer authentication and connection protection.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): QUIC connections/streams, the transport foundation of HTTP/3.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate` for linking spans, **not user authentication**.
