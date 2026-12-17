# Rejecting Unsupported Methods or Protocol Versions

## Objectives

An HTTP request carries a method and protocol metadata so the server knows which operation the client wants to perform and which rules govern the message exchange. If an application accepts unsupported methods, lets requests fall through to a default route, or handles protocol versions inconsistently between gateway and backend, a request can enter an unintended processing path. This can lead to accessing undocumented functionality, improper state mutation, proxy control bypasses, parser errors, or connection desynchronization.

An application must explicitly define supported methods at the server and per-resource levels, reject disallowed methods with the proper status code, and accept only protocol versions genuinely supported by the infrastructure. Checks must remain consistent across the reverse proxy, API gateway, web server, and framework. These layers must agree on which requests are forwarded and which methods or versions are allowed.

This lesson falls within securing HTTP requests and untrusted inputs entering an application. It explains how to distinguish `400`, `405`, `501`, and `505`; how to establish per-route method allowlists; how to handle HTTP/1.x, HTTP/2, HTTP/3, and protocol negotiation; how to control method overrides; and how to test and monitor these behaviors.

After this lesson, learners will be able to:

1. Distinguish a method disallowed on a resource from a method unsupported by the server.
2. Choose appropriate status codes for disallowed methods, unimplemented methods, and unsupported protocol versions.
3. Design per-endpoint method allowlists and return accurate `Allow` headers.
4. Handle method tokens according to specification without arbitrarily altering casing.
5. Understand the differences between HTTP/1.x request versions and HTTP/2, HTTP/3 negotiation.
6. Align policies across proxies, gateways, and applications, including method override.
7. Test valid requests, invalid requests, protocol negotiation, and error paths.

## 1. Method and Protocol Version Are Part of the HTTP Contract

### 1.1. The Method Defines the Requested Operation

In HTTP/1.x, the request line contains a method, request target, and version, for example:

    GET /api/profile HTTP/1.1

A method is a token defining operation semantics. Common methods include `GET`, `HEAD`, `POST`, `PUT`, `DELETE`, `CONNECT`, `OPTIONS`, `TRACE`, and `PATCH`. Servers and frameworks may support extension methods, but should only implement them when there is an explicit need and clear contract.

The method is not merely a route label. It affects:

- Whether a resource is read or modified.
- How the request body is handled.
- Caching and conditional request execution.
- Safety and idempotency under HTTP semantics.
- CSRF protection and authorization checks.
- How proxies, gateways, and middleware enforce policy.

Never let a request with an unfamiliar method fall into a default handler or be interpreted as another method.

### 1.2. Protocol Version Defines Exchange Rules

HTTP/1.0 and HTTP/1.1 declare their version in the request line. HTTP/2 and HTTP/3 use their own framing and protocol negotiation mechanisms; they do not transmit a text request line ending with an `HTTP/2` or `HTTP/3` version token like HTTP/1.x.

The protocol version governs message framing, transport, multiplexing, header compression, stream lifecycle, and connection establishment. An application usually does not parse these low-level details directly; the web server or proxy terminates the protocol and forwards requests over an upstream protocol.

Distinguish HTTP version from TLS version. TLS 1.2 or TLS 1.3 is the transport security layer version; HTTP/1.1, HTTP/2, and HTTP/3 are application protocol versions. Never use an HTTP version check as a substitute for TLS policy, or vice versa.

### 1.3. Why Explicit Rejection Matters

If a server handles unsupported methods or versions ambiguously:

- A route may receive operations outside its contract.
- The proxy and backend may apply conflicting policies.
- Requests may unexpectedly fall back to `GET` or `POST`.
- One layer may ignore the body or misread framing while another continues parsing.
- Clients may retry unsafely or misinterpret the response.
- Logs and monitoring may misclassify configuration faults as business errors.

Rejecting early with accurate semantics limits the processing surface, keeps the API contract clear, and reduces divergence between components.

## 2. Distinguishing Key Status Codes

Do not use a single generic status code for every failure. The response status must reflect the actual cause.

| Situation | Status | Meaning and Handling |
|---|---:|---|
| Invalid request syntax or request line | 400 Bad Request | The message cannot be parsed or violates HTTP syntax |
| Method recognized by server but not permitted on the current resource | 405 Method Not Allowed | Reject the method for this resource; must send an `Allow` header listing currently supported methods |
| Server does not support the functionality required to fulfill the method | 501 Not Implemented | The server has not implemented or does not support that method/functionality |
| Server does not support or refuses the major HTTP version in the request | 505 HTTP Version Not Supported | The protocol version is unsupported at the server/protocol layer |
| Server requires the client to upgrade protocols | 426 Upgrade Required | Used for upgrade demands via the HTTP Upgrade mechanism; not a generic replacement for 505 |
| Request carries a body media type unsupported by the endpoint | 415 Unsupported Media Type | Body `Content-Type` error, not an HTTP method/version error |
| No representation satisfies `Accept` | 406 Not Acceptable | Content negotiation error, not a protocol version error |

### 2.1. 405 Method Not Allowed

Use `405` when the method is understood by the server but not allowed on the target resource. For instance, an endpoint supporting only `GET` and `HEAD` receives a `DELETE`.

A `405` response must include an `Allow` header listing the methods currently supported by the resource:

    HTTP/1.1 405 Method Not Allowed
    Allow: GET, HEAD
    Content-Type: application/json

    {
      "error": {
        "code": "METHOD_NOT_ALLOWED",
        "message": "This method is not supported for the resource."
      }
    }

`Allow` must reflect the resource's actual policy, not a server-wide generic list. Never list a method the route cannot execute. If the route supports `OPTIONS`, explicitly decide how `OPTIONS` behaves and reflect it consistently in `Allow`.

### 2.2. 501 Not Implemented

Use `501` when the server does not support the functionality required to fulfill the request. A method token not implemented by the server typically falls into this category.

For example, the server lacks an implementation for an extension method and has no handler capable of fulfilling its semantics. Do not pretend to handle it with a default route, do not rewrite the method to `GET`, and do not return success merely because the request target exists.

Some systems enforce an edge policy to block methods. Clarify whether the case is a method disallowed on a resource (`405`) or unsupported server functionality (`501`), and apply it consistently. Never let the gateway return `405` while the backend handles it as `POST` or `GET`.

### 2.3. 505 HTTP Version Not Supported

Use `505` when the server does not support or refuses the major HTTP version used in the request message. In HTTP/1.x, the version appears in the request line. If the request line is syntactically invalid or the version token cannot be parsed, treat it as a malformed request per parser and specification; never arbitrarily map every strange version string to `505`.

`505` is not the status for an unsupported `Content-Type`, legacy TLS version, or unknown method. Those belong to different layers and status codes.

### 2.4. 426 Upgrade Required Is Not 505

`426` indicates the server requires the client to upgrade to a different protocol to proceed, and the response must indicate the required upgrade protocol via the HTTP Upgrade mechanism. It is not a generic way to say the server does not understand the request version.

If the server supports only specific HTTP versions and refuses an unsupported major version, consider `505` per semantics. If the server requires switching to another protocol via the upgrade mechanism, consider `426`. Never invent out-of-contract upgrade headers or behaviors.

## 3. Establishing Per-Resource Method Allowlists

### 3.1. Explicitly Declare Allowed Methods per Route

Every endpoint should specify its permitted methods. For example:

| Resource | Allowed Methods | Notes |
|---|---|---|
| GET /api/profile | GET, HEAD | Read current profile |
| POST /api/orders | POST | Create an order |
| GET /api/orders/{id} | GET, HEAD | Read an order |
| PUT /api/orders/{id} | PUT | Replace representation per contract |
| PATCH /api/orders/{id} | PATCH | Partial update per contract |
| DELETE /api/orders/{id} | DELETE | Delete or deactivate per policy |
| OPTIONS /api/orders/{id} | OPTIONS | Provide method capabilities or handle CORS preflight |

This is an illustrative example. Actual methods must follow business requirements, the framework, and the API contract. Do not enable every method on every route simply because the router supports them.

### 3.2. Avoid Fallback Methods

A route that does not support a method must not automatically fall back to another handler. Avoid patterns such as:

- Treating unrecognized methods as `GET`.
- Routing any request with a body into a `POST` handler.
- A wildcard route accepting all methods and guessing intent.
- Middleware ignoring unknown methods and letting a default handler proceed.
- Automatically correcting improperly cased methods and executing them.

If a route has no handler for a method, return the appropriate response. Never let fallbacks alter semantics or bypass route controls.

### 3.3. Method Tokens Are Case-Sensitive

HTTP method tokens are case-sensitive. Standard methods are uppercase. Never automatically uppercase or lowercase a non-standard method before checking it, because doing so can cause an unrecognized token to be interpreted as a standard method.

For example, `GET` and a lowercase equivalent token should not be treated as identical merely because the application normalizes casing. If the method does not match a supported token, handle it per unsupported-method rules.

Frameworks or servers may have their own built-in behavior; verify actual behavior and avoid adding arbitrary normalization layers in gateways or middleware.

### 3.4. Standard Methods and Extension Methods

If an application supports an extension method, explicitly define:

- Exact method name and semantics.
- Permitted routes or resources.
- Request body and response rules.
- How proxies and gateways recognize it.
- How clients, caches, and monitoring handle it.
- How authentication, authorization, and auditing apply.

Do not allow an extension method merely because the server accepts syntactically valid tokens. A syntactically valid token may still be unimplemented or disallowed on the resource.

## 4. Controlling Methods with Special Semantics

### 4.1. GET and HEAD

`GET` retrieves a representation and is defined as a safe method: the client does not request business state changes. `HEAD` is identical to `GET` except the response carries no body; it is typically used to fetch metadata.

Never implement state-changing operations over `GET` for convenience. Actions such as deleting, approving, or creating transactions must use appropriate methods and flows, paired with authorization and CSRF protection where required.

If a route supports `GET`, decide whether `HEAD` is supported automatically. Some frameworks map `HEAD` to `GET` while stripping the body; verify this behavior. Never return a body for `HEAD` or trigger side effects simply because the `GET` handler ran.

### 4.2. POST, PUT, PATCH, and DELETE

These methods typically modify state or process data. The server must:

- Validate `Content-Type` and parse the body against a schema.
- Enforce size and resource limits.
- Authenticate identity and authorize the specific action.
- Enforce CSRF protection when using cookie-based browser sessions.
- Enforce idempotency or concurrency rules per contract.
- Emit audit events for sensitive operations.

A method allowlist does not replace these controls. A `POST` allowed on a route may still be unauthorized for the current caller or specific resource.

### 4.3. OPTIONS and CORS Preflight

`OPTIONS` can query communication options for a resource. Browsers also send `OPTIONS` during CORS preflight to ask whether the server permits the intended origin, method, and headers.

Distinguish:

- `Allow`: methods supported by the resource under HTTP.
- `Access-Control-Allow-Methods`: methods allowed by CORS policy for cross-origin requests.
- `Access-Control-Allow-Origin`: origins permitted by CORS to read the response.

`Allow` and `Access-Control-Allow-Methods` are related but not interchangeable. CORS configuration does not make a method implemented or authorized. Ensure preflight responses do not advertise methods that the actual route rejects.

### 4.4. TRACE and CONNECT

`TRACE` and `CONNECT` carry special semantics. `TRACE` can reflect request details; `CONNECT` establishes a tunnel to a destination. If the application does not need these capabilities, disable or restrict them at the server/proxy per appropriate configuration.

Never route `CONNECT` to normal business routes. Never allow clients to arbitrarily tunnel through a proxy unless the service is intentionally designed as a forward proxy. Evaluate `TRACE` for header disclosure risks and server settings. Rejection must happen at the layer responsible for understanding the method and managing connections.

## 5. Handling Method Override

### 5.1. What Is Method Override?

Some frameworks or APIs support method override via a header like `X-HTTP-Method-Override` or a form field like `_method`. The client sends `POST` while asking the application to interpret it as `PUT` or `DELETE`.

This mechanism is occasionally used for legacy clients or HTML forms, yet it introduces an extra semantic layer. A gateway might inspect `POST` while the backend executes `DELETE`. If authorization, CSRF, or auditing evaluates different methods across layers, bypasses can occur.

### 5.2. Disable When Unneeded

If the API does not need method override, disable support in the framework and middleware. Never accept an arbitrary override header or field merely because a library enables it by default.

If support is mandatory:

1. Accept overrides only over a designated transport method, typically `POST`.
2. Allow only target methods in an explicit allowlist.
3. Reject multiple override sources or conflicting values.
4. Establish a single point where the effective method is resolved.
5. Enforce routing, authorization, CSRF, auditing, and rate limiting against that same effective method.
6. Ensure the gateway and backend share the exact same contract.
7. Log both the transport method and the effective method as structured metadata.

Never let middleware authorize `POST` while the handler executes `DELETE`. When overrides are enabled, the effective method must be resolved prior to any permission or routing checks.

### 5.3. Do Not Trust Client-Supplied Headers as Internal Metadata

Client-supplied override headers remain untrusted data. If a proxy attaches internal metadata, it must strip any same-named header from the client before writing the verified value. The backend may trust internal headers only when requests arrive from an authenticated proxy over a controlled network path.

## 6. Protocol Version and Negotiation

### 6.1. HTTP/1.0 and HTTP/1.1

For HTTP/1.x, the server parser reads the version from the request line. Let the HTTP server or reverse proxy handle syntax and version parsing. Business applications should generally receive only requests already accepted by the parser.

If the server does not support the major version in the request, it may return `505`. If the request line is malformed, the parser typically returns `400` or closes the connection per specified behavior. Never use regex in application middleware to re-parse the raw request line after the server has processed it.

Deciding whether to support HTTP/1.0 should be based on client requirements, infrastructure, and policy. If only HTTP/1.1 and above are supported, configure this at the listener or edge proxy and test actual responses.

### 6.2. HTTP/2

HTTP/2 uses binary framing and has no text request line like `GET /path HTTP/2.0`. Over HTTPS, clients and servers typically negotiate HTTP/2 via TLS ALPN using the `h2` protocol identifier. Some environments support prior knowledge or upgrades through specific mechanisms.

Applications should not attempt to read an assumed HTTP version string from the request. Configure HTTP/2 on the web server, load balancer, or gateway and let the protocol stack handle the preface, frames, streams, and protocol errors.

If the edge terminates HTTP/2 and forwards upstream over HTTP/1.1, the backend sees HTTP/1.1 on the internal hop. That does not prove the original client used HTTP/1.1.

### 6.3. HTTP/3

HTTP/3 runs over QUIC and uses its own negotiation mechanism, typically via TLS ALPN with identifier `h3`. It likewise has no HTTP/1.x request line containing a version token. Protocol framing and negotiation errors must be handled by the QUIC/HTTP/3 stack.

Do not attempt to detect HTTP/3 by searching for an `HTTP/3` string in headers or request bodies. Use telemetry and trusted metadata from the terminating server or proxy to observe the actual client protocol.

### 6.4. TLS Version Is Not HTTP Version

A request can use HTTP/2 over TLS 1.3, or HTTP/1.1 over TLS 1.2. HTTP protocol version and TLS protocol version are two separate policies.

If the TLS version fails requirements, the handshake or TLS policy handles it at the transport security layer. Never return `505` simply because TLS 1.0/1.1 is disallowed. Conversely, never treat a successful TLS handshake as proof that the HTTP method or version is allowed.

### 6.5. Do Not Use Arbitrary Headers to Determine Protocol Version

Do not trust client-supplied headers such as `X-HTTP-Version`, `X-Forwarded-Proto`, or custom headers to determine which HTTP version was used. `X-Forwarded-Proto` typically describes the client-facing scheme such as `http` or `https`, not the HTTP version. Proxies may attach internal metadata, but must strip client-sent copies and secure the backend link.

If the application needs to know the client protocol, read it from telemetry or metadata supplied by the connection-terminating component, trusting it only from an authenticated source.

## 7. Synchronizing Policy Across Edge, Proxy, and Application

### 7.1. Choose Where Protocol Checks Are Owned

The component terminating the HTTP connection is the component that observes the real protocol version. Therefore, HTTP/1.x, HTTP/2, and HTTP/3 checks must be configured on the listener or proxy owning the connection. The backend application only sees the upstream hop protocol unless trusted metadata is passed.

Clearly define:

- Which HTTP versions the edge accepts.
- Whether the proxy translates versions between client and backend.
- Which upstream versions the backend accepts.
- Whether method allowlists are enforced at the gateway, route handler, or both.
- Which layer generates error responses.
- How method and protocol metadata are forwarded.

Do not let each layer infer policy from different fields.

### 7.2. Avoid Parser Differentials

If a proxy and backend interpret methods or request framing differently, a request may pass edge policy and be handled differently downstream. This falls under parser differentials, which can lead to request smuggling or route confusion.

Controls:

- Use up-to-date servers and proxies with documented HTTP behavior.
- Normalize and validate requests at the edge before forwarding.
- Reject ambiguous request syntax or framing.
- Align `Content-Length`, `Transfer-Encoding`, and connection reuse handling per standard implementations.
- Do not modify methods or versions inconsistently across layers.
- Restrict upstream access so it accepts traffic only from trusted proxies.
- Test end-to-end across a production-like proxy/backend chain.

This lesson does not replace dedicated request smuggling defenses, but method/version policies must avoid introducing diverging interpretations between hops.

### 7.3. Consistent Error Responses

If the API contract specifies JSON, `405`, `501`, and `505` responses generated by the application should return a JSON body with `Content-Type: application/json`. However, protocol-level errors may be returned by the web server or proxy before reaching the application. Configure edge error handling appropriately or ensure clients safely handle the actual media type returned.

Never return stack traces, internal configuration, or detailed software versions in error bodies. For `405`, always include an accurate `Allow` header. Internal logs may retain necessary technical details under appropriate access control.

## 8. Body and Connection Handling on Early Rejection

### 8.1. Do Not Parse Unnecessary Bodies

If a method is disallowed on a route, the server should reject early before invoking business handlers or expensive body parsers. This reduces CPU, memory, and unnecessary parsing exposure.

However, the HTTP server must still handle message framing to keep the connection synchronized. On HTTP/1.x persistent connections, if the server rejects before reading the body, it must drain the body per framing rules or safely close the connection prior to reuse. Never let unread body bytes be interpreted as the next request.

For HTTP/2 and HTTP/3, manage streams per protocol stack semantics; do not blindly apply HTTP/1.x full-connection teardown logic.

### 8.2. Bound Resources Before and During Parsing

An allowed method does not mean the body may be arbitrarily large. Enforce:

- Per-route body size limits.
- Header size and header count limits.
- Request read and processing timeouts.
- JSON/XML depth limits or multipart structure limits.
- Rate limits by identity, IP, or resource as appropriate.
- Cancellation when the client resets the stream or exceeds quotas.

Do not buffer the entire body into memory before resolving the route and method if the framework supports route-level limits or streaming.

## 9. Authorization, CSRF, and Method Semantics

A method allowlist only determines whether an endpoint supports an operation. It does not determine whether the caller is authorized to execute it.

For example, `DELETE` may be supported on `/api/orders/{id}`, yet the server must still verify the caller owns or has permission to delete that exact order. Similarly, `POST` may be supported, yet a request may lack a CSRF token or exceed business quotas.

Principles:

- Authorize by user, tenant, resource, and action.
- Never use `GET` for business side effects.
- For cookie-based browser sessions, evaluate CSRF protection on state-changing operations.
- Method override must be resolved before authorization and CSRF checks.
- Audit events must record the effective action and outcome.
- Idempotency and concurrency controls must follow endpoint semantics, not just method names.

Safe and idempotent methods have defined HTTP semantics, but those definitions do not grant access or guarantee an implementation lacks unintended side effects.

## 10. Logging, Monitoring, and Operations

### 10.1. Capture Sufficient Context for Investigation

For rejected requests, structured logs should include:

- Request ID or correlation ID.
- Route or resource template.
- Received method token and effective method if overridden.
- Protocol verified by the connection-terminating component.
- Status code and the rejecting layer.
- Client identity or network source per policy.
- Trusted gateway/upstream metadata.
- Processing duration and request size.

Never log full bodies, `Authorization` headers, cookies, tokens, or personal data merely to record a method/version error. The method token is untrusted input; encode or truncate it before logging to prevent log injection and bound log size.

### 10.2. Monitor Anomalous Patterns

Useful metrics:

- `405` rate by route and method.
- `501` rate and unrecognized method tokens.
- `505` rate or edge negotiation errors.
- Malformed `400` request rate.
- Method override usage rate and rejected overrides.
- Status discrepancies between gateway and backend.
- Rate of requests rejected before reading the body.
- HTTP/2 or HTTP/3 protocol errors at listeners.

Sudden spikes can indicate misconfigured clients, scanners, probing, broken integrations, or proxy changes. Do not treat every unusual method request as an attack; correlate with source, frequency, route, and other signals.

### 10.3. Error Responses Without Internal Disclosure

Responses should return the proper status code and a short, stable message. Avoid disclosing:

- Lists of unrelated internal endpoints.
- Detailed server or framework versions.
- Backend addresses and proxy topology.
- Listener configuration or operational details.
- Stack traces or sensitive request data.

The `Allow` header on `405` must list methods supported by that resource; this is required protocol metadata. Do not use `Allow` to dump all internal capabilities.

## 11. End-to-End Example: Order Management API

Suppose an API exposes these routes:

- `GET /api/orders/{id}`: view an order.
- `PATCH /api/orders/{id}`: update selected fields.
- `DELETE /api/orders/{id}`: cancel an order per policy.
- `POST /api/orders`: create an order.

### 11.1. Method Not Allowed on Resource

A client sends `PUT` to `/api/orders/{id}`, whereas the API supports only `GET`, `HEAD`, `PATCH`, and `DELETE` on this resource.

Server response:

    HTTP/1.1 405 Method Not Allowed
    Allow: GET, HEAD, PATCH, DELETE
    Content-Type: application/json

    {
      "error": {
        "code": "METHOD_NOT_ALLOWED",
        "requestId": "req-42"
      }
    }

Do not convert `PUT` into `PATCH` or `POST`. If the API later adds `PUT`, update the route contract, gateway policy, `Allow` header, and tests together in one release.

### 11.2. Method Not Implemented by Server

A client sends an extension method unsupported by the server. The server returns `501` per implementation semantics and never invokes a default business route.

Logs record the length-bounded method token, route, status, and request ID. Neither the body nor credentials are logged.

### 11.3. Unsupported Protocol Version

If an HTTP/1.x request reaches the listener with an unsupported major version and the parser identifies the request under the protocol, the edge returns `505`. If the request line is syntactically invalid, the parser handles it as malformed, typically `400` or closing the connection per implementation.

If a client uses HTTP/2 via ALPN while the gateway forwards upstream over HTTP/1.1, the backend must not infer the client used HTTP/1.1 from the upstream hop. Client protocol policy is enforced at the edge, and metadata is forwarded only when needed over a trusted channel.

## 12. Testing and Acceptance Criteria

### 12.1. Method Matrix

| Test | Expected Outcome |
|---|---|
| Permitted method on route | Correct handler executes |
| Standard method unsupported by route | `405` and accurate `Allow` header |
| Method unimplemented by server | `501` per semantics |
| Malformed method token | Parser rejects per protocol, typically `400` |
| Method token with wrong casing | Not automatically normalized to standard method |
| Method override disabled | Override header/field does not change effective method |
| Method override enabled | Allowlisted values only; routing/authz/CSRF share effective method |
| OPTIONS preflight | CORS policy and route method policy are consistent |
| HEAD | No response body and no side effects |
| Unused CONNECT/TRACE | Blocked at the appropriate layer |

### 12.2. Protocol Matrix

- HTTP/1.0 and HTTP/1.1 per support policy.
- Malformed request line.
- Unsupported major version.
- HTTP/2 via ALPN `h2`.
- HTTP/3 via ALPN `h3` if infrastructure supports it.
- HTTP/2/3 connections translated by proxy to HTTP/1.1 upstream.
- TLS versions rejected per separate policy.
- Proxy/gateway returning errors before reaching the application.
- Persistent connections when requests are rejected prior to body read.
- Stream resets or protocol errors per HTTP/2/3 stack.

Never rely solely on a controller unit test to prove protocol versions are handled properly. Test through a real listener or reverse proxy using protocol-capable clients.

### 12.3. End-to-End and Regression Testing

- Compare method policy between gateway and backend.
- Verify routes have no method fallbacks.
- Verify `Allow` accurately reflects currently supported methods.
- Check error response status codes and `Content-Type`.
- Verify bodies are not read or parsed unnecessarily upon rejection.
- Verify method override does not skew authorization, CSRF, or auditing.
- Verify logs contain no credentials or sensitive payloads.
- Verify CDNs/caches do not cache error responses in ways affecting other representations.
- Add regression tests for every discovered method/version bypass.

### 12.4. Acceptance Criteria

Controls can be considered complete when:

- Every route has a documented method allowlist.
- Methods unsupported by a resource return `405` with an accurate `Allow` header.
- Unimplemented server functionality returns `501` per semantics.
- Unsupported major protocol versions are rejected at the connection-owning layer.
- HTTP/2 and HTTP/3 are handled by the protocol stack, not custom string parsing.
- Gateway and backend do not interpret methods or framing differently.
- Method override is disabled or governed by a consistent contract and controls.
- Authorization, CSRF, auditing, and rate limiting apply to the effective action.
- Error responses do not disclose internals.
- Real protocol tests and regression tests cover the entire request path.

## 13. Common Mistakes

- **Returning 404 for all invalid methods:** obscures semantics; use `405` when a resource disallows a recognized method.
- **Returning 405 for all unknown methods:** can confuse unimplemented server methods with methods forbidden on a resource.
- **Using 505 for TLS version or Content-Type:** confuses protocol layers; TLS and media types have separate policies.
- **Falling back to GET/POST:** alters semantics and can bypass route policies.
- **Auto-uppercasing methods:** HTTP method tokens are case-sensitive.
- **Allowing all methods on all routes:** needlessly expands capability surface.
- **Forgetting the Allow header:** `405` responses must indicate methods supported by the resource.
- **Confusing Allow with Access-Control-Allow-Methods:** HTTP method capability and CORS policy are separate layers.
- **Inconsistent method override:** gateway and backend may authorize one method while executing another.
- **Parsing HTTP/2 or HTTP/3 like HTTP/1.x:** those protocols do not share the same request-line representation.
- **Trusting client-supplied version headers:** unauthenticated metadata does not prove the actual protocol.
- **Letting backend infer client protocol from upstream hop:** the proxy may have translated versions.
- **Mishandling HTTP/1 connection teardown or reuse:** unread bodies can corrupt subsequent requests.
- **Testing only controllers:** misses listeners, proxies, ALPN, and protocol framing.
- **Treating method allowlists as authorization:** a route supporting a method does not mean the caller is permitted to execute it.
- **Exposing internal details in error bodies:** leaks topology or implementation versions.

## 14. Review Checklist

Before releasing HTTP endpoints or changing protocol policies, confirm:

- [ ] Every resource has an explicit method allowlist.
- [ ] No fallback rewrites methods and no wildcard route accepts every method.
- [ ] Method tokens follow exact case-sensitive semantics.
- [ ] Recognized methods disallowed by a resource return `405`.
- [ ] `405` responses carry an accurate `Allow` header.
- [ ] Unimplemented server functionality is handled as `501`.
- [ ] Unsupported major protocol versions are handled at the connection-terminating layer with `505` where appropriate.
- [ ] Malformed request syntax is distinguished from unsupported versions.
- [ ] `426` is used only when a protocol upgrade is genuinely required per contract.
- [ ] HTTP/2 and HTTP/3 are managed by the server/proxy protocol stack.
- [ ] HTTP version and TLS version have separate policies.
- [ ] Proxy metadata is authenticated; client headers are never trusted as internal metadata.
- [ ] Method override is disabled or enforces a clear allowlist and control ordering.
- [ ] Gateway, proxy, and backend agree on methods, framing, and error behavior.
- [ ] Body size, timeouts, and connection/stream lifecycles are safely bounded.
- [ ] Authorization, CSRF, auditing, and rate limiting apply to the effective action.
- [ ] Error bodies do not leak stack traces, topology, or secrets.
- [ ] Logs include request IDs and required method/protocol metadata without sensitive payloads.
- [ ] Tests run through listeners/proxies for HTTP/1.x, HTTP/2, HTTP/3, and error paths.

Rejecting unsupported methods or protocol versions is part of the HTTP contract and must be enforced at the exact layer that understands the request. Use per-resource method allowlists, distinguish `405`, `501`, and `505` by root cause, let the protocol stack manage HTTP/2 and HTTP/3, and keep policies aligned between proxy and backend. Pairing these checks with authorization, CSRF protection, resource limits, and end-to-end testing ensures unsupported requests are cleanly rejected without falling into unintended handlers or interpretations.
