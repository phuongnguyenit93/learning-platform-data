# CONNECT and TRACE: protocol purpose and recognition scope

Among HTTP methods, **CONNECT** and **TRACE** serve purposes quite different from reading or modifying business resources. **CONNECT** asks a proxy to establish a **data transmission tunnel** to a target host and port. **TRACE** asks the final recipient to **echo back the received request message** to aid in diagnosing the HTTP message path. Both are standard methods, yet neither is a default choice for building CRUD endpoints.

For example, when an HTTP client uses a forward proxy to access `https://docs.example.org/guide`, the client can first send `CONNECT docs.example.org:443` to the proxy. Once the proxy confirms the tunnel, the client performs a TLS handshake **through the tunnel** and sends GET over the protected connection to the origin. Conversely, `TRACE /diagnostics` can help an authorized tool inspect which request line and headers a server or intermediary received.

Both methods are easily misunderstood: **CONNECT does not fetch a web page or provide TLS itself**, and **TRACE is not a network-layer traceroute**. A proxy opening a tunnel does not mean the client is authorized for every destination, and an echoed TRACE response does not prove you have mapped the entire physical network path.

This lesson belongs to the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Aiming to understand the request-response journey across URL, method, status code, headers, body, protocol versions, and connections, we will read real messages, separate HTTP outcomes from transport errors, examine caching and redirect limits, and practice recognizing CONNECT and TRACE with suitable tools.

After this lesson, you will be able to:

- Explain the role of **CONNECT in forward proxies**, the `host:port` request target form, and the meaning of a `2xx` success response.
- Distinguish the **CONNECT handshake**, **tunnel bytes**, **TLS handshake**, and **HTTP requests inside the tunnel**.
- Understand why a `200 Connection Established` response **has no ordinary HTTP body**, and how CONNECT differs between HTTP/1.1 and HTTP/2–HTTP/3.
- Explain TRACE as an **application-level message loop-back** mechanism, the role of `Max-Forwards`, and limits on echoed content.
- Distinguish `407 Proxy Authentication Required` from `401 Unauthorized`, recognize `405` and `501`, and diagnose connection errors before/after tunneling.
- Apply security principles: restricting CONNECT targets, avoiding sensitive data in TRACE, and not confusing TRACE with browser CORS preflight or distributed tracing.
- Practice in a controlled manner using `curl` and Java `HttpClient`.

## 1. Placing CONNECT and TRACE in the HTTP method landscape

| Method | Primary intent | Example | Expected outcome |
|---|---|---|---|
| `GET` | Retrieve a resource representation | `GET /documents/42` | Status, headers, and optionally body |
| `HEAD` | Retrieve response metadata matching GET | `HEAD /documents/42` | Status and headers, no response content |
| `POST` | Ask target resource to process request content | `POST /orders` | Processing result or new resource |
| `PUT` | Create/replace state at target URI | `PUT /profiles/u42` | Resource placed into desired state |
| `PATCH` | Apply set of changes per patch format | `PATCH /profiles/u42` | Resource modified per instructions |
| `DELETE` | Request removing association between target resource and current functionality | `DELETE /documents/42` | Current association removed per contract |
| **`CONNECT`** | Ask proxy to create a tunnel to host:port | `CONNECT docs.example.org:443` | Bidirectional data stream through tunnel |
| **`TRACE`** | Ask final recipient to echo the HTTP message received | `TRACE /diagnostics` | Diagnostic response, if server permits |
| `OPTIONS` | Query communication options | `OPTIONS /profiles/u42` | Advertised method/capability info |

Target resource remains foundational, yet **CONNECT's target is expressed as a `host:port` authority**, not a path like `/orders/123`. TRACE uses a normal URI/request target to route a diagnostic request to the point being inspected; its response is not meant to read a resource like GET.

### Method properties

| HTTP property | CONNECT | TRACE | Meaning |
|---|---|---|---|
| **Safe** | **No** | **Yes** | TRACE only requests echoing the message; CONNECT requests establishing a tunnel |
| **Idempotent** | **Not guaranteed** | **Yes** | Repeating CONNECT can open multiple tunnels; TRACE requests no business state change |
| **Response cacheable** | **No** | **No** | Responses for either method are not cacheable under HTTP Semantics |

**Safe does not mean security-harmless.** TRACE is safe under HTTP intent yet can leak headers if misconfigured; CONNECT can be abused to reach internal networks if a proxy fails to restrict targets. **Idempotent likewise does not mean identical outcomes on every call**, as systems change, logs are recorded, and connections can fail.

## 2. CONNECT: requesting tunnel establishment through a proxy

Under RFC 9110, `CONNECT` requests that the recipient establish a tunnel to the **destination server indicated in the request target** and then forward data bidirectionally through the tunnel until it is closed. CONNECT is commonly used when an HTTP client must reach an HTTPS origin **through a forward proxy**.

A tunnel does not mean the proxy must understand the application payload inside. Once the tunnel is active, the proxy relays bytes between the client and the target endpoint; those bytes may be TLS traffic, though CONNECT **does not encrypt data itself**.

### 2.1. Roles in a proxied connection

```text
Client ───── HTTP proxy ───── Origin server
            (forward proxy)    docs.example.org:443

1. Client tells proxy: CONNECT docs.example.org:443
2. Proxy attempts to open a connection to origin:443
3. Proxy reports 2xx: tunnel has been established
4. Client and origin exchange bytes through the proxy
5. If origin uses HTTPS: client performs TLS handshake with origin via tunnel
6. Client sends GET/POST/... inside the established TLS connection
```

There are **two distinct targets** here:

- **The client's direct connection address** is the proxy, e.g., `proxy.example:3128`.
- **The target in the CONNECT request target** is `docs.example.org:443`, the endpoint the client wants to tunnel to.

Do not confuse `Host: docs.example.org:443` in a CONNECT request with the page URL `https://docs.example.org/guide`: the `/guide` path does not appear in a regular CONNECT request. The page's path is sent in the HTTP request **after the tunnel and, if needed, TLS are established**.

### 2.2. Special request-target form: authority-form

HTTP/1.1 uses **authority-form** for CONNECT:

```http
CONNECT docs.example.org:443 HTTP/1.1
Host: docs.example.org:443

```

In the start line:

- `CONNECT` is the method.
- `docs.example.org:443` is the **authority**, consisting of host and destination port.
- `HTTP/1.1` is the message version.
- `Host` holds the matching authority value.

**Never use** `CONNECT /guide HTTP/1.1` to request a tunnel: `/guide` is an origin-form path and specifies neither host nor port to connect to. Nor should you normally send `CONNECT https://docs.example.org/guide HTTP/1.1`: CONNECT does not use an absolute URL with scheme and path as its request target in HTTP/1.1.

Comparison with other proxied requests:

| Scenario | Illustrative HTTP/1.1 request line | Intent |
|---|---|---|
| Direct GET to origin | `GET /guide HTTP/1.1` | Fetch page from origin |
| Plain HTTP GET via forward proxy | `GET http://docs.example.org/guide HTTP/1.1` | Proxy processes/forwards HTTP request |
| CONNECT to HTTPS server via proxy | `CONNECT docs.example.org:443 HTTP/1.1` | Create tunnel to `docs.example.org:443` |

With traditional HTTP proxies, CONNECT requests are sent **to the proxy**, not directly to a web server merely to "use the CONNECT method." Typical origin servers do not expose CONNECT endpoints for applications.

## 3. Reading a successful CONNECT response: when does HTTP end and the tunnel begin?

Suppose the proxy connects to `docs.example.org:443`:

```http
HTTP/1.1 200 Connection Established
Proxy-Agent: Example-Proxy

```

Immediately after the **blank line terminating response headers**, the tunnel is established. From that point on, bytes sent by the client over the same connection pass through the tunnel; they **are no longer interpreted as an HTTP body of the `200` response**.

### 3.1. Why is there no Content-Length in a 2xx CONNECT?

Under HTTP Semantics, a server **must not send `Content-Length` or `Transfer-Encoding` in a successful `2xx` CONNECT response**. If a non-compliant proxy sends those fields, the client must ignore them for tunnel framing purposes.

Example **never to emit**:

```http
HTTP/1.1 200 Connection Established
Content-Length: 0

```

Although it looks like an "empty body," `Content-Length: 0` is invalid in a successful CONNECT response per RFC 9110. Response headers end, and the tunnel starts; **there is no finite HTTP response body to measure before using the tunnel**.

Upon receiving `200 Connection Established`, the client only knows the proxy reports opening the tunnel. It **does not yet prove**:

- the destination server has a valid TLS certificate;
- the TLS handshake with the destination succeeded;
- the subsequent GET request will return `200 OK`;
- the retrieved content is valid or the user is authorized;
- the connection will remain stable until transfer completes.

### 3.2. What if TLS fails after CONNECT 200?

A typical scenario:

```text
Client → Proxy: CONNECT docs.example.org:443
Proxy  → Client: HTTP/1.1 200 Connection Established
Client ↔ Origin via tunnel: TLS ClientHello / handshake
TLS fails due to invalid certificate or dropped connection
```

**A TLS error after a `200` CONNECT response does not turn that response into `502` or `500`.** CONNECT already received a successful HTTP status at the proxy layer, while the activity inside the tunnel failed at a different layer. When debugging, separate:

1. **Connecting to the proxy**.
2. **Proxy → target CONNECT phase**.
3. **In-tunnel protocol phase**, such as TLS.
4. **HTTP to origin after TLS succeeds**.

Only once TLS succeeds can the client send HTTPS requests inside the tunnel. With normal end-to-end TLS, the HTTP proxy sees the CONNECT target authority yet **cannot see the HTTPS path/body inside TLS** unless an explicitly configured TLS interception/decryption mechanism is present.

## 4. Full HTTPS journey through an HTTP proxy

Suppose a client wants to access `https://docs.example.org/guide` through proxy `proxy.example:3128`:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Forward Proxy
    participant O as Origin docs.example.org:443
    C->>P: TCP connect to proxy:3128
    C->>P: CONNECT docs.example.org:443 HTTP/1.1
    P->>O: Open connection to docs.example.org:443
    O-->>P: TCP connection ready
    P-->>C: HTTP/1.1 200 Connection Established
    Note over C,O: Tunnel open; bidirectional byte stream
    C->>O: TLS ClientHello through proxy
    O-->>C: TLS handshake through proxy
    C->>O: GET /guide inside TLS
    O-->>C: HTTP 200 + page content inside TLS
```

**Reading the layers accurately:**

| Phase | Parties | Data type | Key insight |
|---|---|---|---|
| Connect to proxy | Client ↔ Proxy | TCP/TLS to proxy, per proxy config | Can fail at DNS or connect before CONNECT is even sent |
| CONNECT | Client → Proxy | HTTP message requesting tunnel | Target is `host:port`, not page path |
| Proxy opens connection | Proxy → Origin | Network connection | Can be rejected by DNS, firewall, port, or policy |
| CONNECT succeeds | Proxy → Client | HTTP `2xx` response | After headers, tunnel begins |
| TLS to origin | Client ↔ Origin via proxy | TLS handshake | Client verifies origin certificate per policy |
| HTTP to origin | Client ↔ Origin inside TLS | GET/POST/... and HTTP response | Browser/app finally receives intended content |

CONNECT is typically the foundational step for HTTPS when traversing an HTTP forward proxy. **If a client connects directly to an HTTPS origin**, it does not necessarily send CONNECT at any point. Therefore, never say "HTTPS always starts with CONNECT."

Moreover, **TLS between client and origin** differs from **TLS between client and proxy**. When using an HTTPS proxy, a TLS layer can protect the client→proxy channel before CONNECT is sent; the tunnel itself can also carry end-to-end TLS to the origin. That setup changes visibility and data protection surfaces without altering CONNECT semantics.

## 5. CONNECT is neither GET/POST nor WebSocket Upgrade

CONNECT solely establishes a bidirectional byte pipe. It **does not retrieve a resource representation** like GET and **does not ask an application resource to process request content** like POST.

For example, after CONNECT succeeds, the client can send a GET request inside the tunnel to fetch a page. Those two steps carry distinct semantics:

```text
CONNECT docs.example.org:443  → create tunnel via proxy
GET /guide                    → request resource from origin inside tunnel
```

Do not confuse with two related mechanisms:

- **HTTP/1.1 WebSocket Upgrade** typically begins with a **GET** request containing `Upgrade: websocket` and a protocol-switching handshake per WebSocket rules. That is not regular CONNECT.
- **Extended CONNECT in HTTP/2/HTTP/3** adds rules, e.g., to establish WebSockets under specialized RFCs. It does not mean every CONNECT is a WebSocket, and extra pseudo-headers outside basic rules must not be sent without agreed support.

For this lesson, the key recognition scope is: **regular CONNECT requests a tunnel**, whereas extended protocols over tunnels must be studied and implemented per their specific standards.

## 6. Failed CONNECT outcomes: 407, 403, 502, and other errors

If the proxy cannot or refuses to establish a tunnel, it sends a normal HTTP error response **before any tunnel begins**.

| Status from proxy | Common interpretation | Handling |
|---|---|---|
| `200 Connection Established` (or other `2xx` success) | Proxy reports tunnel created | Begin in-tunnel protocol, e.g., TLS |
| `400 Bad Request` | Invalid request target/headers | Check `host:port` and request syntax |
| `401 Unauthorized` | A server requires standard HTTP authentication | Identify who returned the response; do not confuse with proxy auth |
| `403 Forbidden` | Proxy rejects CONNECT due to policy/permissions | Check port, host, destination network, and permissions |
| `405 Method Not Allowed` | Receiving endpoint does not support CONNECT | Check `Allow`; verify request actually hit the right proxy |
| `407 Proxy Authentication Required` | Proxy requires valid credentials | Check `Proxy-Authenticate`, configure proxy auth |
| `429 Too Many Requests` | System rate-limited requests | Slow down, check `Retry-After` if present |
| `500 Internal Server Error` | Internal processing error | Check proxy logs |
| `501 Not Implemented` | Server/gateway lacks capability required for method | Verify proxy identity and version |
| `502 Bad Gateway` | Proxy/gateway errored communicating with upstream | Check reachability/upstream/policy |
| `503 Service Unavailable` | Proxy temporarily unable to serve | Check load and retry policy |
| `504 Gateway Timeout` | Gateway/proxy timed out waiting on upstream | Check timeouts and network connectivity |

Error responses like `407` follow standard HTTP framing and **may include a response body** describing the error. **Never start sending TLS to the origin unless CONNECT received a valid `2xx` response.**

### 6.1. Proxy Authentication differs from Origin Authentication

Example proxy requesting authentication:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Type: text/plain

Proxy authentication required
```

- **`407`**: proxy demands authentication; response may include `Proxy-Authenticate`.
- **`Proxy-Authorization`**: request header client uses to supply credentials to the proxy under proxy authentication.
- **`401 Unauthorized`**: typically indicates the target resource/origin requires authentication, possibly with `WWW-Authenticate`.
- **`Authorization`**: request header used for authentication toward the origin resource.

Never send **origin credentials** as if they were **proxy credentials**, or vice versa. Configure proxy auth properly in the HTTP library; avoid hardcoding passwords/tokens in source code or shell commands where they leak into history and logs.

If the proxy permits CONNECT yet the HTTPS origin subsequently returns `401` inside the tunnel, those are **two responses from two distinct phases**. A `401` from the origin does not prove CONNECT failed.

## 7. Security restrictions on CONNECT: a tunnel is not a free pass out

A poorly restricted CONNECT proxy can be abused to reach internal addresses, sensitive service ports, metadata services, or unauthorized hosts. Therefore, CONNECT security is part of **forward proxy** configuration and network policy, not just HTTP method parsing.

Deployment principles:

1. **Restrict target hosts and ports:** permit only required destinations/ports per policy; never run an open proxy allowing CONNECT anywhere.
2. **Validate resolved destination IPs after DNS:** do not rely solely on hostnames and accidentally allow private/loopback/link-local networks or unexpected DNS shifts.
3. **Authenticate/authorize before opening tunnels:** differentiate allowed users, groups, client machines, or service classes.
4. **Limit concurrent tunnels, duration, and bandwidth:** prevent the proxy from being used for network scanning or resource exhaustion.
5. **Protect credentials and metadata:** target host/port appear in CONNECT requests; use encrypted connections to the proxy where needed and limit sensitive logging.
6. **Enforce TLS verification:** CONNECT only creates a tunnel; clients must still validate origin certificates and never disable TLS verification just to "make it work."
7. **Bounded observability and auditing:** record destination, status, and duration where needed for diagnostics, without violating privacy policies.

**Never use CONNECT as an API to bypass access controls** or treat an open tunnel as proof that the inner application traffic is authenticated, encrypted, and safe. The proxy protects the network boundary; the origin server must still protect its own resources.

## 8. CONNECT over HTTP/2 and HTTP/3: the tunnel is a stream, not the whole socket

In HTTP/1.1, after receiving `2xx CONNECT`, subsequent bytes on that connection are tunnel data. Because HTTP/2 and HTTP/3 are **stream/frame** protocols, transport cannot simply copy HTTP/1.1's raw TCP takeover behavior.

### 8.1. Regular CONNECT in HTTP/2

Pseudo-headers identifying regular CONNECT:

```text
:method = CONNECT
:authority = docs.example.org:443
```

Under HTTP/2 rules, **regular CONNECT must include `:authority` and must omit `:scheme` and `:path`**. Contrast with regular GET/POST:

```text
:method = GET
:scheme = https
:authority = docs.example.org
:path = /guide
```

When a proxy accepts CONNECT, it returns a HEADERS response with `:status = 200` and uses **DATA frames of that CONNECT stream** to carry bidirectional tunnel bytes. Other HTTP/2 streams on the same connection keep running; **the entire TCP connection is not converted into an exclusive tunnel** as in HTTP/1.1.

### 8.2. Regular CONNECT in HTTP/3

HTTP/3 preserves method/authority semantics and carries the tunnel over an HTTP stream on QUIC, with corresponding framing and flow-control rules. Never apply HTTP/1.1 `Transfer-Encoding: chunked` to describe HTTP/2/HTTP/3 tunnel data.

Extensions such as **Extended CONNECT** and UDP tunneling mechanisms exist under separate RFCs, yet **are not required to recognize regular CONNECT**. If an API/proxy uses extensions, explicit support and standard negotiation are required.

### 8.3. Three common capture-reading mistakes

- Seeing `:method = CONNECT` in HTTP/2 and assuming tunnel bytes begin immediately after a blank line as in HTTP/1.1.
- Misreading `:authority = docs.example.org:443` as the URL of the `/guide` page. CONNECT still specifies **host:port**.
- Confusing CONNECT's `:status = 200` response with GET's `200 OK` response **after** the TLS connection to origin. Those are two exchanges with different roles.

## 9. TRACE: echoing back the received HTTP message

Under RFC 9110, **TRACE requests an application-level loop-back**: the final recipient echoes back the request message it received so the client can observe what traversed the HTTP chain to that point.

TRACE **does not fetch a resource like GET**, **does not write data like PUT**, and **does not open a tunnel like CONNECT**. It is a message diagnostic tool that is frequently disabled on servers/proxies for security reasons.

### 9.1. A TRACE request carries no request body

Illustrative TRACE request:

```http
TRACE /diagnostics HTTP/1.1
Host: api.example.com
Max-Forwards: 0

```

**Clients must not generate request content for TRACE.** Per RFC 9110, clients **must also not intentionally generate request headers containing sensitive data** that could be exposed if echoed back. Never send cookies, bearer tokens, passwords, credentials, or sensitive identifiers when testing TRACE.

`Max-Forwards: 0` is a diagnostic header limiting forwarding, explained in the next section. Do not confuse it with IP TTL or redirect hop limits.

### 9.2. TRACE response: message/http and request echo

If the server supports TRACE and permits responding, an illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: message/http
Cache-Control: no-store
Connection: close

TRACE /diagnostics HTTP/1.1
Host: api.example.com
Max-Forwards: 0
```

**This example illustrates echoing an HTTP/1.1 message containing no sensitive info.** The server typically sends back the request it **actually received**, though it may strip headers risking sensitive data exposure. The response content has media type `message/http`; if an HTTP/1.1 response uses `Connection: close` without `Content-Length`/`Transfer-Encoding`, connection termination may delimit the body per framing rules. Real servers may use different framing.

Do not read a TRACE response like an ordinary JSON API. The content is **an HTTP message echoed as data**, showing the request line and headers at the recipient. It helps spot certain intermediary modifications, yet **does not guarantee byte-for-byte reflection of the wire** and reveals nothing directly about DNS, TCP, or TLS events.

### 9.3. TRACE differs from GET and HEAD

| Comparison | GET | HEAD | TRACE |
|---|---|---|---|
| Purpose | Read a resource representation | Read metadata corresponding to GET | Observe the request message arriving at recipient |
| General request body semantics? | No | No | **Client MUST NOT generate request content** |
| Response body | Usually present on success | None | May contain echoed HTTP message if supported |
| Common response media type | JSON, HTML, images... | Headers describing GET representation | `message/http` |
| Specific risk | Data leak if auth/cache wrong | Metadata leak | Header exposure if TRACE echoes unfiltered |
| Cacheable? | Possibly, per rules | Possibly, per rules | **No** |

## 10. Max-Forwards: determining where to stop forwarding TRACE or OPTIONS

**`Max-Forwards`** is a standard request header used with **TRACE and OPTIONS** to limit the number of proxies permitted to forward the request further. It is a non-negative integer.

Suppose a client sends:

```http
TRACE /diagnostics HTTP/1.1
Host: api.example.com
Max-Forwards: 2

```

Each intermediary must inspect and decrement the value before forwarding:

```mermaid
flowchart LR
    C["Client: Max-Forwards = 2"] --> P1["Proxy A receives 2, forwards 1"]
    P1 --> P2["Proxy B receives 1, forwards 0"]
    P2 --> P3["Proxy C receives 0: responds, does not forward"]
```

Key rules:

1. If an intermediary receives `Max-Forwards: 0`, it **must not forward the request** and must respond as the final recipient for this request.
2. If the value is **greater than 0**, the intermediary must **decrement it by 1** when forwarding.
3. If the request omits `Max-Forwards`, this header-based limit does not take effect.
4. This header applies to TRACE **and OPTIONS**; it is not a CONNECT tunnel routing mechanism.

An authorized client can test varying values to observe responses at intermediate hops. However, not every proxy permits TRACE, and changes across NATs, gateways, or load balancers can obscure results. **`Max-Forwards` is not an IP hop counter and TRACE is not equivalent to traceroute**.

### Role of Via

Some proxies append a `Via` header when forwarding HTTP messages, indicating which intermediaries handled the request. When TRACE echoes the request, `Via` can appear in the returned body:

```http
TRACE /diagnostics HTTP/1.1
Host: api.example.com
Max-Forwards: 0
Via: 1.1 edge-proxy
```

However, TRACE output only reflects the **final recipient queried**, excluding fields stripped for security. Never rely on the count or values of `Via` to infer the full physical network topology.

## 11. Security risks and why TRACE is commonly disabled

TRACE has historically been restricted due to the risk of **echoing sensitive information**. If a recipient reflects headers like `Authorization` or `Cookie` in the body, a diagnostic request can turn data intended solely for the server into readable content elsewhere if browser or application controls are flawed.

Consequently:

- **Clients must not send credentials or sensitive data via TRACE**.
- **Servers supporting TRACE should strip headers potentially holding sensitive data** from echoed content.
- For most public web/API services, **disabling TRACE at the web server, reverse proxy, or gateway** is standard security practice.
- If TRACE is needed internally, **restrict callers, network paths, duration, and log safely**, and test that sensitive headers are never echoed.
- Never rely solely on CORS or browser blocking for safety; native HTTP clients can still send TRACE directly if the server enables it.

**Cross-Site Tracing (XST)** is the historical term for risks tied to TRACE echoing headers that scripts might attempt to exploit in certain contexts. Practical exploitability depends on browser and setup; never assume every TRACE response automatically proves an exploitable vulnerability.

### Can TRACE be sent with fetch or HTML forms?

In modern browsers' Fetch API, **CONNECT and TRACE belong to forbidden methods** (alongside TRACK): JavaScript is not permitted to freely call `fetch(..., {method:"TRACE"})` or `fetch(..., {method:"CONNECT"})` like GET/POST.

This **does not remove either method from HTTP**. Forward proxies and native clients can still use CONNECT; tools like cURL can send TRACE if the target permits it. Browsers themselves can use CONNECT **at the proxy-connection layer**, while page JavaScript cannot arbitrarily issue a CONNECT request.

Never confuse **TRACE** with **CORS preflight OPTIONS**, which is a request sent by browsers to check cross-origin policy before the actual request.

## 12. TRACE differs from traceroute and distributed tracing

Three similar names operating at different layers:

| Tool/mechanism | Primary layer | What it observes | What it cannot prove |
|---|---|---|---|
| **HTTP TRACE** | HTTP/application | Request line and headers received by the HTTP recipient | Full IP route, TLS certificates, internal logs |
| **traceroute/tracert** | IP/network | Network hops responding when testing TTL/hop limits | HTTP request contents received by proxies |
| **Distributed tracing** (trace ID, spans) | Application observability | Spans emitted by instrumented services | That any packet was echoed by HTTP TRACE |

A trace ID inside `traceparent` (from observability systems) **is not the HTTP TRACE method**. Distributed tracing requires cooperation and instrumentation across services; HTTP TRACE simply echoes an HTTP message at the corresponding final recipient.

**Accurate scoping helps debug the right layer:** if you need to see which headers a proxy adds, TRACE can help when permitted; if you need to debug DNS or network congestion, use network tools; if you want to trace latency across five microservices, use distributed tracing.

## 13. Which statuses does TRACE encounter, and how to read outcomes?

| Status | Interpretation when calling TRACE | Handling |
|---|---|---|
| `200 OK` | Recipient echoes message per TRACE if supported | Check `Content-Type: message/http` and filtered content |
| `400 Bad Request` | Invalid request | Check request-target, Max-Forwards, and headers |
| `401 Unauthorized` | Server requires auth per policy | Do not test real credentials via TRACE; inspect policy |
| `403 Forbidden` | TRACE blocked by policy/permissions | Do not bypass controls; use approved diagnostics |
| `404 Not Found` | URI unrecognized or resource undisclosed | Check routing; do not assume TRACE will run |
| `405 Method Not Allowed` | Recipient knows TRACE yet disallows it on resource | Inspect `Allow` if present |
| `407 Proxy Authentication Required` | Proxy requires auth before forwarding | Separate proxy auth error from origin TRACE support |
| `429 Too Many Requests` | Rate limited | Stop probing or slow down per policy |
| `501 Not Implemented` | Server lacks capability required for method | Do not treat as proof of broken network |
| `500` / `502` / `503` / `504` | Server/gateway/upstream error | Check logs and communication layers |

Under HTTP Semantics, `405` must include an `Allow` header advertising methods currently supported by the resource. Receiving `403` or `405` for TRACE in production **is normally intentional security policy**, not a bug to "fix" by enabling TRACE.

**Receiving no status** due to timeout, DNS, TCP/QUIC, or TLS failure is a transport error, not an implied `500`. If a proxy responds to TRACE with `Max-Forwards: 0`, that response comes from the proxy, **not the origin**, so do not generalize it to the backend application.

## 14. Caching, redirects, and content negotiation with both methods

### 14.1. Neither CONNECT nor TRACE has cacheable responses

Under RFC 9110, **CONNECT and TRACE responses are not cacheable**. For CONNECT, the outcome establishes a tunnel bound to the current connection/stream, unusable like a cached GET response. For TRACE, echoing the request at reception time is diagnostic and may contain metadata; it should never be reused for another request.

`Cache-Control: no-store` may appear to emphasize not storing diagnostic output, yet **is not the deciding factor**: both methods are uncacheable under HTTP Semantics.

### 14.2. Understand CONNECT redirects differently from GET redirects

If a client receives `3xx` during tunnel setup, **no tunnel has been established** merely because `Location` was returned. Never automatically forward CONNECT or credentials to an untrusted new destination, especially when a redirect could switch the proxy or target host/port.

Once `2xx CONNECT` succeeds, subsequent bytes belong to the tunnel; there is no HTTP redirect response "inside" the CONNECT phase for the client to follow as an ordinary response. A `301/302/307/308` redirect can appear **later in the HTTP exchange with the origin**, but that is a separate request traveling inside the tunnel.

### 14.3. TRACE echoes the request; Accept does not turn it into a JSON API

Standard successful TRACE uses `message/http` response content to echo the received message. Sending `Accept: application/json` **does not guarantee the server will emit JSON** for TRACE. If a server returns custom content, check its specific contract and actual `Content-Type`.

Never attach a body to TRACE to "test content negotiation"; clients **MUST NOT send request content** with TRACE per the standard.

## 15. Hands-on recognizing CONNECT with cURL

**Only test proxies and origins you are authorized to inspect.** The `example` domains below illustrate syntax only and do not imply live endpoints exist.

### 15.1. Accessing HTTPS through an HTTP forward proxy

```bash
curl -v \
  --proxy 'http://proxy.example:3128' \
  'https://docs.example.org/guide'
```

When the proxy supports CONNECT, verbose output shows milestones resembling:

```text
* Connected to proxy.example (...):3128
> CONNECT docs.example.org:443 HTTP/1.1
> Host: docs.example.org:443
< HTTP/1.1 200 Connection Established
* CONNECT tunnel established
* TLS handshake with docs.example.org (through tunnel)
> GET /guide HTTP/...
< HTTP/... 200 ...
```

This is a **simulated log format**; exact lines, HTTP versions, and lengths vary by cURL version, proxy, and negotiation. After CONNECT succeeds, cURL conducts TLS with the origin and then sends the URL's HTTP request, rather than requiring the user to run `curl -X CONNECT` and manage the tunnel manually.

If the proxy asks for `407`, configure proxy authentication per organizational instructions. Keep real passwords/tokens out of examples, shell history, and verbose logs that could leak them.

### 15.2. Separating failures by phase

```text
Cannot connect to proxy
  → DNS/TCP/TLS error to proxy, no CONNECT response yet

Receives 407 Proxy Authentication Required
  → proxy demands auth, tunnel not established

Receives 403 Forbidden for CONNECT
  → proxy blocks host/port or policy, no tunnel

Receives 200 Connection Established then TLS certificate error
  → tunnel opened yet TLS to origin failed

Receives 200 Connection Established then origin returns HTTP 404
  → CONNECT and TLS succeeded; error is on the URL request to origin
```

When reading logs, separate the **CONNECT status** from the **origin HTTP status**. They are two outcomes from two exchanges with distinct roles.

## 16. Hands-on TRACE and Max-Forwards with cURL

**Do not test TRACE on production services or endpoints outside your control.** Use an authorized internal lab server configured to allow TRACE, e.g., `http://127.0.0.1:8080/diagnostics` if preconfigured.

### 16.1. Sending TRACE with no body and no credentials

```bash
curl -i -X TRACE \
  -H 'Max-Forwards: 0' \
  'http://127.0.0.1:8080/diagnostics'
```

When supported by the server, the client sees `200 OK`, `Content-Type: message/http`, and the echoed request body. If you receive `403`/`405`/`501`, treat that as policy/capability info—**do not attempt to bypass the restriction**.

Never add `--data`, `--data-raw`, cookies, bearer tokens, or headers with personal info. Standard TRACE **has no request content** and must not echo sensitive data.

### 16.2. Max-Forwards requires intermediary proxies to observe multiple hops

```bash
# Two examples meaningful only when an intermediary along the path supports TRACE
curl -i -X TRACE -H 'Max-Forwards: 0' \
  'http://127.0.0.1:8080/diagnostics'

curl -i -X TRACE -H 'Max-Forwards: 1' \
  'http://127.0.0.1:8080/diagnostics'
```

If the request goes straight from client to origin with no proxy in between, both yield the same result: **Max-Forwards does not invent proxies or automatically enumerate the network**.

### 16.3. cURL notes

- `-X TRACE` sets the method without adding a body; importantly, **do not pass options that attach a body**.
- `-i` prints status/response headers; `-v` shows connection and proxy steps, though it can reveal metadata in logs.
- In Windows PowerShell 5.1, invoke `curl.exe` when you need real cURL instead of the `curl` alias; `\` line continuations follow Unix shell syntax.
- Never enable full logging of TRACE responses if any sensitive data could be present, even in a permissive lab.

## 17. Java HttpClient: configuring HTTPS through a proxy

In Java 11+, `java.net.http.HttpClient` supports proxy configuration for origin requests. The HTTP client manages proxy/tunnel protocol details automatically; applications normally **do not manually construct CONNECT requests**.

Example:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpsViaProxyExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .proxy(ProxySelector.of(
                        new InetSocketAddress("proxy.example", 3128)))
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://docs.example.org/guide"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Origin HTTP status: " + response.statusCode());
        System.out.println("Content-Type: " + response.headers()
                .firstValue("Content-Type").orElse("(absent)"));
        System.out.println("Body length: " + response.body().length());
    }
}
```

**Points to distinguish:**

1. `ProxySelector` configures where the client connects initially.
2. The request URL remains `https://docs.example.org/guide`; the client wants the page, so the app chooses `GET`.
3. When tunneling through an HTTP forward proxy is needed, the HTTP client handles CONNECT at the corresponding transport layer. The application does not send `GET` directly to the proxy pretending it is CONNECT.
4. `response.statusCode()` is the status of the **HTTP response to GET at the origin** when `send(...)` succeeds. Failures during CONNECT/TLS manifest as exceptions or client-specific outcomes; never assume that value is the CONNECT status.
5. `connectTimeout` and request timeouts bound waiting; DNS/TLS/network errors surface as `IOException`, not an HTTP status.
6. Proxy authentication must be configured properly for the environment, without hardcoding passwords in source code.

The code uses an illustrative hostname and does not guarantee live connectivity. In production, verify proxy type (HTTP vs. HTTPS), authentication policy, certificate trust, and timeouts before deploying.

### Should Java programmatically call TRACE for diagnostics?

Native HTTP clients can technically emit uncommon methods, yet many servers/proxies actively block TRACE. In this lesson, **cURL in an authorized lab** is a clearer way to observe TRACE. Never embed `TRACE` inside business flows just to trace requests; prefer structured logging, request IDs, and properly designed distributed tracing.

## 18. Layer-by-layer diagnostics for CONNECT and TRACE

When an error occurs, identify whether the issue lies in **CONNECT, TRACE, or the protocol inside the tunnel** before looking at status codes.

### 18.1. Common scenarios table

| Symptom | Likely accurate interpretation | What to inspect |
|---|---|---|
| Cannot connect to `proxy.example:3128` | Has not even reached CONNECT stage | DNS, TCP, proxy URL, firewall |
| CONNECT returns `407` | Proxy demands authentication | `Proxy-Authenticate`, credential config |
| CONNECT returns `403` | Proxy blocks target/port | Proxy policy, allowed host and port |
| CONNECT returns `405` | Recipient does not support CONNECT there | Is forward proxy configured right? Check `Allow` |
| CONNECT returns `502`/`504` | Proxy failed to establish/reach upstream | DNS and reachability from proxy to origin, timeout |
| CONNECT returns `200` then HTTPS gives certificate error | Tunnel works, TLS to origin failed | Certificate chain, SNI, hostname, trust store |
| CONNECT `200` then GET receives `404` | Origin cannot find URL | Check path/route; do not blame CONNECT |
| HTTP/2 CONNECT includes `:path` in regular request | Wrong pseudo-headers for regular CONNECT | Use `:method CONNECT` + `:authority` per rules |
| TRACE returns `403`/`405` | TRACE likely disabled by policy | Use observability logs or separate lab |
| TRACE returns `200` yet missing some headers | Server may strip sensitive fields | Check policy; never try adding credentials |
| TRACE with `Max-Forwards: 0` gets proxy response | Intermediary stopped forwarding per standard | Identify final recipient for that hop check |
| TRACE confused with traceroute | Two tools at different layers | Use appropriate network or distributed tracing tools |
| Client reports timeout with no status | Transport/pre-response failure | Check each phase, do not assume `500` |

### 18.2. Step-by-step workflow

1. **Read the real method:** is it CONNECT/TRACE, or are GET/OPTIONS mixed up in logs?
2. **Read the target:** CONNECT must have a `host:port` authority; TRACE uses an appropriate request target such as `/diagnostics`.
3. **Identify the recipient:** forward proxy, gateway, intermediary, or origin? Same status carries different operational meaning.
4. **Find the actual HTTP response:** was there `200`, `407`, `403`, `405`, or `502`, or only a timeout?
5. **If CONNECT succeeded:** locate the boundary where response headers end and tunnel bytes begin; then inspect TLS and origin HTTP separately.
6. **If TRACE succeeded:** check `Content-Type`, echoed content, and `Max-Forwards`, without treating stripped headers as proof proxies never saw them.
7. **Check cache/redirects:** CONNECT/TRACE responses are not cacheable; `3xx` or intermediate cache artifacts are not business content results.
8. **Check permissions and security:** proxy target policy, proxy authentication, TRACE-disabled policy, sensitive data in headers and logs.
9. **Do not retry endlessly:** for CONNECT, retries open new tunnels; for TRACE, retrying does not help when the method is disabled and adds unnecessary diagnostic load.
10. **Record conclusion by layer:** proxy setup failure, tunnel established but TLS failed, origin HTTP failure, or TRACE policy denied.

## 19. Self-check exercises

**Question 1.** A client sends `CONNECT docs.example.org:443` and receives `200 Connection Established`. Can you conclude the origin's `GET /guide` request will also return `200`?

*Answer:* No. CONNECT only confirms the proxy established a tunnel. The client still must complete the in-tunnel protocol, typically TLS and then HTTP to the origin.

**Question 2.** In HTTP/1.1, which is the valid regular CONNECT form: `CONNECT /guide`, `CONNECT https://docs.example.org/guide`, or `CONNECT docs.example.org:443`?

*Answer:* `CONNECT docs.example.org:443`, using the authority-form request target consisting of host and port.

**Question 3.** A proxy emits `HTTP/1.1 200 Connection Established` with `Content-Length: 0`. Is this a standard way to indicate an empty body?

*Answer:* No. RFC 9110 forbids `Content-Length` and `Transfer-Encoding` in `2xx` successful CONNECT responses. Immediately after response headers is the tunnel.

**Question 4.** CONNECT receives `407 Proxy Authentication Required`. What kind of credentials should the client check?

*Answer:* Check **proxy authentication** via `Proxy-Authenticate` and configure `Proxy-Authorization`, rather than confusing it with the origin's `401`/`Authorization`.

**Question 5.** CONNECT returns `200`, yet the subsequent TLS handshake fails. Can you say the CONNECT status was `500`?

*Answer:* No. The CONNECT response was already `200`. The failure occurred in the protocol inside the tunnel, requiring separate TLS/connection diagnostics.

**Question 6.** A regular HTTP/2 CONNECT carries `:method CONNECT`, `:authority docs.example.org:443`, and `:path /guide`. Is that compliant?

*Answer:* Not for **regular CONNECT**. Regular CONNECT uses `:method` and `:authority`, and must omit `:scheme` and `:path`; specialized extensions follow separate rules.

**Question 7.** Can HTTP TRACE show every IP hop and replace traceroute?

*Answer:* No. TRACE echoes an HTTP message at the final HTTP recipient as an application-level mechanism. Traceroute probes network hops at the IP layer.

**Question 8.** A client sends TRACE with a bearer token and cookies to "check whether the server received them right." Is this compliant and safe?

*Answer:* No. RFC 9110 states clients must not send request content and must not generate headers with sensitive data that might be echoed in TRACE. Use safe logging/diagnostic tools instead.

**Question 9.** A client sends TRACE with `Max-Forwards: 0` through a proxy. May the proxy forward the request to the origin?

*Answer:* No. An intermediary receiving 0 must act as the final recipient instead of forwarding.

**Question 10.** TRACE receives `405 Method Not Allowed`. Must an administrator enable TRACE for the API to be standard-compliant?

*Answer:* No. Servers may disallow TRACE by policy. A `405` response must include `Allow` per HTTP rules, yet there is no requirement that every resource support TRACE.

**Question 11.** TRACE is safe and idempotent. Does that make TRACE responses cacheable?

*Answer:* No. RFC 9110 defines TRACE responses as uncacheable. Safety/idempotency and caching are distinct properties.

**Question 12.** Browsers block scripts from calling `fetch` with CONNECT; does that mean browsers cannot use CONNECT proxies to visit HTTPS sites?

*Answer:* No. Browsers use CONNECT internally at the proxy/connection layer, while page JavaScript cannot arbitrarily initiate a CONNECT request.

**Question 13.** A CONNECT tunnel is established through a forward proxy. Does the proxy automatically see the JSON body of a POST sent inside the HTTPS connection?

*Answer:* Under normal end-to-end TLS, the proxy sees the CONNECT target authority yet cannot read the encrypted HTTPS path/body unless a separate TLS interception mechanism is present. The tunnel does not replace TLS verification at the client.

**Question 14.** A server returns TRACE `200` yet strips `Authorization` and `Cookie` from the echoed body. Should you conclude the server responded "wrongly" by omitting headers?

*Answer:* No. Servers supporting TRACE should avoid reflecting sensitive fields; clients should never send such data in TRACE requests in the first place.

**Question 15.** When GET via a proxy reports `404`, why should you not conclude CONNECT failed?

*Answer:* `404` can be the origin's response to the GET request **after** tunnel and TLS already succeeded. Inspect CONNECT status, TLS outcome, and GET status separately.

## 20. Key takeaways

**CONNECT** is used to **establish a tunnel to a `host:port` through a proxy**. In HTTP/1.1, the request target uses authority-form; a `2xx` success response ends the HTTP response and starts tunnel bytes, **with no `Content-Length` or `Transfer-Encoding`**. In HTTP/2–HTTP/3, CONNECT runs over a dedicated stream. CONNECT neither grants network authorization nor provides TLS on its own, nor does it act as a GET for content inside the tunnel.

**TRACE** is used to **echo the received request message at an HTTP endpoint**, typically returning `200 OK` with `Content-Type: message/http` if enabled. `Max-Forwards` caps intermediary hops for TRACE/OPTIONS, without replacing traceroute. Clients **must not send a body or sensitive headers** in TRACE; servers commonly disable or strictly restrict TRACE.

When diagnosing, identify the **exact method, request target, responding party, status code, headers, and protocol boundaries**. Separate proxy auth errors (`407`), tunnel setup failures, post-CONNECT TLS failures, origin HTTP errors, and pre-status transport failures. Neither method is **cacheable**, and neither replaces authentication, authorization, TLS, or application observability.

### Standards for further reference

- [RFC 9110 — HTTP Semantics, Section 9.3.6 CONNECT](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.6): purpose of CONNECT, authority target, tunneling, success statuses, framing, and security.
- [RFC 9110 — HTTP Semantics, Section 9.3.8 TRACE](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.8): loop-back, `message/http`, request content restrictions, and sensitive fields.
- [RFC 9110 — Section 7.6.2 Max-Forwards](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.2): forwarding limit for TRACE and OPTIONS.
- [RFC 9110 — Section 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): `200`, `403`, `405`, `407`, `501`, `502`, `504`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): request-target forms and message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): regular CONNECT, pseudo-headers, and tunneling over an HTTP/2 stream.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP messages and CONNECT over QUIC streams.
- [Fetch Standard — forbidden methods](https://fetch.spec.whatwg.org/): restrictions on CONNECT/TRACE/TRACK when web apps invoke Fetch.
