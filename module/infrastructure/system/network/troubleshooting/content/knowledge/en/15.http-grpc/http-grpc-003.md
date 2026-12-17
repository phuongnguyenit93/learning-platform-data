# Analyzing 400, 401, 403, and 404 by Response Source

When a client receives HTTP **400, 401, 403, or 404**, the first question should not be “what did the application do wrong?”, but rather: **which device or component generated this response?** In modern architectures, traffic may traverse a CDN, WAF, load balancer, ingress proxy, API gateway, authenticator, and one or more services before a single status line comes back. A 403 from a WAF does not share the same root cause as a 403 from an application permission check; a 404 from ingress does not mean a database record is missing.

This lesson belongs to the **HTTP and gRPC** chapter of **NETWORK_TROUBLESHOOTING**, focusing on how to **analyze 400, 401, 403, and 404 by response source**. The objective is to determine symptoms, scope, status origin, and evidence across DNS/IP/routing/TCP/TLS/HTTP or HTTP/2/gRPC using measurement tools, logs, and packet captures. Only modify configurations after forming a verified hypothesis with proper authorization.

> **Convention:** `api.demo.example`, `auth.demo.example`, and the IPs `192.0.2.10`, `198.51.100.20`, `203.0.113.15` are documentation examples, not live endpoints. TEST-NET ranges `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are not for live Internet testing. Log snippets in this lesson are simulated data; test only systems and accounts you are authorized to access.

## 1. Learning Objectives and Diagnostic Mindset

After this lesson, you can:

1. Correctly interpret the protocol meaning of HTTP **400 Bad Request**, **401 Unauthorized**, **403 Forbidden**, and **404 Not Found**, while avoiding root-cause attribution from a standalone status code.
2. Map the chain proxy/CDN/WAF/gateway/service and distinguish **locally generated status**, **forwarded upstream status**, **rewritten status**, and **cached status**.
3. Inspect request-target, method, path, query, Host/`:authority`, TLS SNI, HTTP version, Authorization, and route/identity context **without exposing secrets**.
4. Use `curl`, browser DevTools, gateway access logs, trace IDs, server logs, and timing measurements to locate **the first component returning the status**.
5. Distinguish **HTTP status** from **gRPC status**, understand the role of `grpc-status` in trailers, and recognize differences when gRPC fails before reaching the server.
6. Recognize when **HTTP/2, gRPC-Web, reverse proxies, mTLS, load balancers, or CDNs** alter how the client perceives an error.
7. Build a multi-point timeline around a single request ID, document bounded conclusions, design safe confirmation tests, and define recovery criteria.

Overarching principle: **a status code describes the outcome one component chose to report to the client; by itself, it does not prove which component created the status or its internal reason.**

## 2. Request Path: Who Can Return an Error?

Illustrative diagram for an HTTPS API:

```mermaid
flowchart LR
    C["Client / browser / grpc client"] --> D["DNS / routing / TCP / TLS"]
    D --> E["CDN / WAF / edge proxy"]
    E --> G["Load balancer / ingress"]
    G --> A["API gateway / auth middleware"]
    A --> S["Service / app router"]
    S --> B["Database / dependency"]
    L["Access log / trace / audit log"] -. "Correlate every hop" .-> E
    L -.-> G
    L -.-> A
    L -.-> S
```

A request can be answered at any component **before reaching service S**:

- **Client or browser:** can generate local errors (e.g., failing to send a request due to certificate/DNS), yet when **no real HTTP response is received**, never record an invented HTTP code.
- **CDN/edge:** can serve responses from cache, WAF rules, bot policies, hostname mappings, or access controls.
- **Load balancer/ingress:** can generate 400 for malformed requests, 404 when no host/path route matches, or 403 via access policy.
- **API gateway/auth middleware:** can return 401 for missing/failing authentication, 403 for policy, or 404 for unmatched route/tenant.
- **Application:** can return 400 for validation, 401/403 for permissions, and 404 for missing resources or intentional concealment.
- **Upstream dependency:** can return an error that the application/gateway forwards verbatim, wraps into a different body, or **remaps to another status**.
- **Cache:** can serve a previously cached error response per caching policy; receiving a status does not prove the origin was just called.

### 2.1. Three Independent Questions

| Question | Appropriate evidence | Common mistake |
| --- | --- | --- |
| **What code did the client actually receive?** | HTTP status line/`:status`, headers, body, timestamp, HTTP version | Seeing “Access denied” in UI and guessing 403 |
| **Which component generated that code?** | Edge/gateway/origin access logs, request ID, upstream status, response flags, trace | Relying solely on `Server` or `Via` headers in the response |
| **Why did that component produce the status?** | Rule ID, route match, auth decision, validation error code, resource lookup, audit log | Guessing the cause from 400/401/403/404 without checking logs |

The **response source** (*response origin*) can differ from the **TCP/TLS peer**. If a CDN terminates TLS and generates 403, the TCP peer seen by the client is the CDN. If the CDN receives 403 from origin and forwards it, the client still sees the CDN as peer, yet **the cause may lie at origin**.

## 3. Protocol Meaning of the Four HTTP Codes

| HTTP status | Core meaning | Common causes to distinguish |
| --- | --- | --- |
| **400 Bad Request** | Server cannot or will not process the request due to a perceived client-side request error | Request syntax/framing, invalid target/headers, invalid Host/authority, payload validation, proxy limits/protocol checks |
| **401 Unauthorized** | Request lacks valid authentication credentials for the target resource; effectively **authentication required/failed** | Missing token/cookie, expired/wrong issuer/audience token, auth challenge, invalid session |
| **403 Forbidden** | Server understood the request yet **refuses to fulfill it** | Authenticated user lacking permissions, WAF/geo/IP deny, mTLS/identity policy, tenant access, service policy |
| **404 Not Found** | Server did not find a matching resource or refuses to disclose its existence | Unmatched ingress route, wrong API path/version, missing resource, tenant namespace, deliberate concealment, cached 404 |

### 3.1. 400 Does Not Always Mean “Client Sent Bad JSON”

HTTP 400 can be generated **before the application reads the body** if a gateway detects invalid headers or request framing. Conversely, the application can return 400 after receiving a valid HTTP request whose business payload fails validation. Some APIs use 422 for validation, 413 for oversized bodies, 431 for oversized header fields, or 405 for unsupported methods; **do not lump every request error into 400** when the system emits another code.

### 3.2. 401 Concerns Authentication, Not Lack of Permissions

In standard HTTP authentication, a **401** response from origin should include an appropriate **`WWW-Authenticate`** challenge. In practice, some APIs or session-based apps return 401 without a standard challenge; noting the absence of that header is a useful observation, **though it does not by itself identify whether gateway or app emitted the status**. **`Authorization`** in requests carries credentials/secrets and should never be pasted verbatim into tickets.

**407 Proxy Authentication Required** is a separate code for proxy authentication using `Proxy-Authenticate`, not 401; encountering 407 requires investigating the proxy chain rather than the target API’s token.

### 3.3. 403 Can Occur Before or After Authentication

403 is commonly used when a policy decides not to allow a request. This can occur **after** authentication succeeds when the user lacks a role/scope, or **before** reaching auth middleware if a WAF blocks by IP/geo/rule. Some apps return 403 even without credentials; **never infer “403 means the token is definitely valid.”**

### 3.4. 404 Does Not Always Mean the Resource Never Existed

HTTP allows a server to return 404 to **conceal** the existence of a forbidden resource. Additionally, CDNs, ingress, or API gateways can return 404 due to mismatched host/path/method/routes even when services and databases are healthy. Distinguish **route-level 404** from **resource-level 404** via route matching/access logs, request IDs, and lookup records rather than inferring from a “Not Found” body.

## 4. Gathering Evidence: Never Alter the Request Before Saving the Error State

Collect at least the following facts from **one specific failed request**:

1. **Timestamp** in ISO 8601 with timezone and error window, plus a correlation/request ID if available.
2. **Source**: client/site, public IP behind NAT (if needed and authorized), VPN/proxy, browser/app, and anonymized user role or tenant ID.
3. **Target**: hostname, DNS A/AAAA, TCP peer, port, TLS SNI and HTTP Host/`:authority`, HTTP version.
4. **Request metadata**: method, path, query after **removing secrets/PII**, `Content-Type`, `Accept`, key routing headers, and body size.
5. **Response**: HTTP status, non-sensitive response headers, sanitized body error code, `WWW-Authenticate` if 401, `Age`/cache status if present.
6. **Measurement points**: client trace, edge log, ingress log, gateway log, origin/service log, auth decision, dependency log, and timestamps.
7. **Application symptom**: login loop, UI reporting resource missing, gRPC `UNAUTHENTICATED`/`PERMISSION_DENIED`, timeout, or actual TLS failure?
8. **Scope**: all users, one tenant, one region, one host, one route, one token, one HTTP version, or one CDN PoP?

Never put live **Bearer tokens**, session cookies, API keys, passwords, mTLS private keys, or query strings containing tokens into shared pcaps or ticket logs. You may keep **header names**, safely hashed token fingerprints, or selected/anonymized claims to compare policies per guidelines.

## 5. Investigation Paths by Code and Origin

| Code | If from edge/WAF | If from ingress/API gateway | If from app/auth service |
| --- | --- | --- | --- |
| 400 | Request syntax/headers violate policy, anomalous Host, protocol mismatch | Route/request validation, HTTP/2 pseudo-headers, size/encoding | Payload/schema validation, invalid field, business precondition mapped to 400 |
| 401 | Edge auth challenge/session invalid if enabled | JWT/OIDC verification, auth subrequest, token missing/expired | Login/session/token verification in service |
| 403 | WAF rule, bot/geo/IP, abuse policy | IP allowlist, role/scope/route policy, mTLS identity | RBAC/ABAC, tenant ownership, object-level authorization |
| 404 | CDN cached 404, hostname mapping, edge route | Missing virtual host/path/backend route, wrong rewrite | Non-existent resource, wrong API endpoint/version, intentional concealment |

**This table is a set of hypotheses, not an automatic lookup chart.** Any layer may forward an upstream-generated status or rewrite another status. You need **origin/forwarded/generated** evidence from the corresponding layer.

## 6. Distinguishing Locally Generated Status from Upstream Status

Consider a request through ingress:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN/WAF
    participant G as Ingress/Gateway
    participant S as Service
    C->>E: GET /v1/orders/42
    E->>G: Forward + request ID
    G->>S: Forward request
    S-->>G: HTTP 404 JSON (resource missing)
    G-->>E: HTTP 404 upstream_status=404
    E-->>C: HTTP 404, cache bypass
```

And another scenario with **the same 404 status**:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN/WAF
    participant G as Ingress/Gateway
    participant S as Service
    C->>E: GET /v1/orders/42
    E->>G: Forward + request ID
    Note over G: Host/path does not match any route
    G-->>E: HTTP 404 generated by ingress
    E-->>C: HTTP 404
    Note over S: Service never receives request
```

In both cases the client sees **404**. The difference lies in the logs:

- **404 from origin:** gateway has the request ID, upstream target, and `upstream_status=404`; service has a matching access log/trace recording a resource lookup miss.
- **404 at gateway:** ingress logs `route_not_found` or `no_route` per product terminology, makes no upstream call; the service may **have no log of that request**.
- **404 from cache:** edge logs `cache_hit` (or equivalent), origin may receive no new request; response may carry `Age` and cache metadata.
- **404 via rewrite:** edge/gateway receives 404/403 from backend and converts it; inspect **both `downstream_status` and `upstream_status`**, not just the code sent to the client.

**Absence of a service log alone does not prove the service never received the request.** Logging may be sampled, delayed in ingestion, routed to another instance, rejected before access-log middleware, or missing correlation ID propagation. Verify log config/coverage and inspect **upstream request counters** at the gateway.

## 7. Helpful Response Headers That Are Not Absolute Proof

| Header / signal | May suggest | Limitations |
| --- | --- | --- |
| `Server` | Product name at a fronting/generating layer | Configured, rewritten, or spoofed; often not the true origin |
| `Via` | Intermediary/proxy processing per HTTP standard | Not all proxies send it; can be stripped |
| `X-Request-ID`, `traceparent` | Ability to correlate logs across hops | Client may supply its own ID; check which layer creates/normalizes it |
| `X-Cache`, `Age`, `CF-Cache-Status` or similar | Cache hit/miss/revalidation depending on CDN | Vendor-specific names; does not independently confirm origin |
| `WWW-Authenticate` | Auth challenge for 401 responses | Does not tell which layer failed JWT without auth logs |
| `Content-Type` | Body format HTML/JSON/problem+json/grpc | Does not prove origin; edge can emit JSON and app can emit HTML |
| `Retry-After` | Retry wait guidance for applicable statuses | Absent on many 4xx responses; does not identify the layer |
| `Location` | Redirect target on redirect statuses | 401/403/404 do not automatically redirect simply because an app has a login UI |
| Gateway/WAF-specific headers | Rule ID, PoP/edge region, response flags, upstream time | Must consult internal docs and logs for that exact product |

In HTTP/2 and HTTP/3, response status is the `:status` pseudo-header in protocol framing; `curl`/DevTools usually display the familiar 400/401/403/404 number. Do not look for an HTTP/1.1 text status line inside an encrypted HTTP/2/TLS pcap.

### 7.1. Do Not Treat a “Familiar” Body as a Definite Signature

An HTML `403 Forbidden` page could come from a CDN template, reverse proxy default page, or the application returning HTML. JSON like `{"error":"not_found"}` may be normalized by a gateway across multiple upstreams. **Response bodies are only secondary clues**; use request IDs, route targets, rule IDs, or upstream statuses to pinpoint the source.

### 7.2. Final Status May Differ from Internal Codes

For example, an auth service returns 401 to the API gateway, and the gateway maps it to 403 to avoid exposing token state to clients; or the backend returns 404 while the edge serves a cached 200 in another time window. When reconciling, record **status at each hop** and transition time; do not blame the app based on a code visible only at the client.

## 8. 400 Bad Request: Which Layer Rejected the Request?

400 generally needs to be split into **malformed HTTP/protocol** and **application validation**.

### 8.1. 400 at Load Balancer/Ingress Before Calling Service

Suppose a client sends a request through a proxy with an unexpected `Host` domain, duplicate/invalid headers, or URL encoding violating policy; ingress returns 400 without calling the backend.

**Evidence to read:**

- Ingress access/error logs record 400 with connection ID/request ID and **no upstream target**.
- Proxy/parser logs indicate invalid header, malformed request line, invalid authority, or HTTP/2 framing error.
- `curl -v` shows HTTP version, Host/`:authority`, method/path, and peer; client logs must have **Authorization/cookies redacted**.
- If the route uses TLS, check whether **SNI and Host/`:authority`** align with the virtual host/certificate and gateway routing.

**Critical distinction:** TLS handshake/certificate errors can happen **before HTTP**; in that case the client never receives a real HTTP 400. Do not turn an `SSL certificate problem` error into “HTTP 400” in your report.

### 8.2. 400 from the Application Due to Validation

Suppose a service returns:

```json
{
  "error_code": "INVALID_FIELD",
  "field": "quantity",
  "message": "must be a positive integer",
  "request_id": "req-demo-42"
}
```

This is an **illustrative example**, not a mandatory standard schema. If service access logs contain the request ID and validation logs record invalid `quantity` while the gateway logs upstream 400, you have evidence the **app generated 400**. Do not conclude malformed HTTP framing merely because the status is 400.

### 8.3. Do Not Overlook HTTP/2 Pseudo-Headers

HTTP/2 uses pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path`. Proxies may reject out-of-order/invalid requests or mistranslate HTTP/2↔HTTP/1.1; an HTTP/2 stream may also terminate with **RST_STREAM** or a connection error **with no 400 status at all**. Distinguish the two using client traces and proxy logs.

**Do not craft malformed requests against out-of-scope systems.** Sending anomalous requests to probe parser discrepancies can impact security/routing; this lesson focuses on reading observed errors and controlled lab reproduction.

## 9. 401 Unauthorized: Where Did Authentication Fail?

To diagnose 401, distinguish **missing credentials**, **rejected credentials**, and **authenticated account lacking permissions**. Depending on API design, these three may map to different statuses, yet operational causes differ sharply.

| Symptom | Hypothesis | Verification source |
| --- | --- | --- |
| Request missing `Authorization`/session cookie | Client omitted credentials or proxy stripped them | Client request metadata (without secret values), gateway auth logs |
| Token expired over time | Invalid `exp`, clock skew, or refresh failure | Identity provider/validator reason code, client/gateway clocks |
| Well-formed token with wrong issuer/audience | Auth policy does not trust token for this API | Authorized issuer/audience indicators, validator logs |
| JWT signature/algorithm verification fails | Corrupted/altered token or key rotation mismatch | Auth component logs, key/JWKS refresh logs |
| Session cookie no longer valid | Session expired/revoked, SameSite/domain/path/cookie delivery | Browser DevTools and session store logs, do not print cookies |
| `WWW-Authenticate` challenge changed | Different auth scheme or another auth layer emitted response | Headers + route/auth logs |
| Fails only in one region | Auth cache/JWKS/time/secret distribution drift | Regional gateway/IdP logs, request ID |

An **edge-generated 401** can occur before the API gateway sees the request. If edge logs record `auth_rejected` and origin has no request (with confirmed coverage), prioritize edge policy/identity integration. If the gateway forwards the request with a valid principal and the service returns 401 from its own session logic, prioritize application logs.

### 9.1. Do Not Expose Tokens for “Comparison”

Never place real JWT/Bearer tokens in sample commands, tickets, logs, or shared pcap files. To correlate:

- Record **presence/absence of the header**, scheme (Bearer, Basic), and token issuer source.
- Record validator reason codes like expired, signature_invalid, or audience_mismatch **if logs allow**.
- Mask sensitive claims; if token correlation is needed, use an approved one-way fingerprint per internal standards.
- Reproduce only with **lab-issued test credentials**, never production tokens in documentation.

### 9.2. 401 After Login Redirect

A browser may follow a `302` to login where the login endpoint returns `401`, or an SPA displays “session expired” while an API returns 403. Record the full **redirect chain, per-request HTTP status, cookie scope, CORS, and browser console**. A UI banner does not replace the HTTP status of the failing API request.

## 10. 403 Forbidden: Whose Policy Blocked It?

403 is often trickier than 401 because multiple layers hold authorization power:

| 403 creator | Stronger verifiable signal | Investigation direction |
| --- | --- | --- |
| **WAF/CDN** | WAF `action=block`, rule ID, edge request ID/PoP/timestamp; not forwarded upstream | Rule match, bot/geo/IP reputation, policy false positive |
| **API gateway** | Route/consumer/API key/quota/allowlist decision in gateway logs | Scope, subscription, IP allowlist, usage plan, policy |
| **Identity-aware proxy** | Authenticated principal, device posture, group/policy deny | IAP policy, identity, device trust, mTLS |
| **Service authorizer** | Principal/tenant/resource/action, `decision=deny` in app audit log | RBAC/ABAC, object-level rights, tenant mismatch |
| **Storage/CDN origin** | Origin returns access denied or mapped to 403 | Bucket/object policy, signed URL, origin access permissions |
| **Network/host security** | Firewall can drop/RESET traffic; **does not inherently return HTTP 403** | Identify which HTTP layer generated the status; do not equate ACL drop with 403 |

**Key point:** an L3/L4 firewall blocking SYN typically causes timeouts/RST/ICMP, **never generating HTTP 403 on its own**. Producing an HTTP status requires an **HTTP-aware component** (proxy/WAF/L7 gateway or app) to actively construct the response.

### 10.1. RBAC/ABAC and Object-Level Authorization

To verify a 403 from the app, determine the **authenticated principal**, action (READ/UPDATE), anonymized resource ID, tenant context, and policy revision. Example:

```text
request_id=req-demo-42
route=GET /v1/orders/{id}
principal_id=actor-demo
tenant=tenant-A
action=order.read
resource_tenant=tenant-B
decision=DENY
downstream_status=403
```

This log provides evidence from the **service authorizer** if it actually belongs to the flow under investigation. Do not assume from 403 that the principal ID is trusted system-wide; verify where it was authenticated and whether it was propagated securely.

### 10.2. WAF-Generated 403 May Depend on Access Path

The same URL can get 403 via one CDN PoP yet succeed via an internal path or another source IP. Before disabling a rule, compare the WAF rule ID, sanitized request fingerprint, path/headers, method, client address, user agent, and timestamp. **Do not attempt to evade the WAF, spoof IPs, or send anomalous payloads to bypass policy**; testing must stay within security team authorization and processes.

## 11. 404 Not Found: Missing Route or Missing Resource?

### 11.1. Four Layers That Can Return 404

| Layer | Example | Distinguishing evidence |
| --- | --- | --- |
| CDN/edge | Unconfigured hostname, negative-cached 404, wrong edge rewrite | Edge cache status, zone/route mapping, origin hit logs |
| Ingress/API gateway | `/api/v2/orders` has no route or wrong prefix strip | Empty matched route ID, `upstream_not_selected`, ingress 404 |
| Application router | Service receives request but lacks handler for path/method/version | Access log path, router decision, deploy/version |
| Business resource | Handler runs but order ID does not exist or belongs to another tenant | Handler trace, lookup result, and policy (data anonymized) |

**404 can be an intentional security policy.** An application may deliberately return 404 instead of 403 to avoid leaking resource existence; do not compare “user A gets 404, user B gets 200” and immediately assume a missing database row. Check access controls before assuming the cause.

### 11.2. URL Normalization, Path Prefix, and Method

Many real-world 404s stem from:

- Gateway routing by **host/path prefix** while the client uses a different hostname or path.
- Proxy stripping/appending prefixes twice: `/api/v1/orders` becomes `/orders` or `/api/api/v1/orders`.
- Trailing slashes, URL encoding, case sensitivity, and path rewrites causing handler mismatches.
- Client calling a deprecated API version or a new route deployed only to one region.
- A wrong HTTP method (POST instead of GET), which an app may answer with 404 or 405 depending on its router; do not assume wrong method always produces 404.
- Calling the wrong **service port/ingress** or DNS returning a different edge.

To pinpoint it, record the **raw path sent by the client** and the **post-rewrite path** at the gateway instead of fuzzing URLs to find a working route. Note that query strings may hold tokens or PII and must be redacted before entering tickets.

### 11.3. Cached 404 and Negative Caching

HTTP permits caching certain 404 responses per system policy and semantics. If clients still receive 404 after a resource is created, inspect `Age`, cache keys, stale behavior, CDN edge location, conditional requests, and origin logs.

Do not purge the entire CDN cache just to “test.” First prove a cache hit is serving a stale response and verify cache key/TTL; any invalidation should follow authorized procedures to protect origin load.

## 12. Host, HTTP/2 :authority, and TLS SNI: Three Places That Can Diverge

In HTTPS, clients typically perform:

1. DNS returns an IP for the hostname.
2. TCP/TLS connects to IP/port; TLS ClientHello carries **SNI** when not hidden by ECH, letting the server pick a certificate/virtual host.
3. HTTP/1.1 sends `Host`; HTTP/2/HTTP/3 typically use **`:authority`** in pseudo-headers.
4. Proxy/ingress selects routes via host/path, sometimes factoring in ALPN, client identity, or internal headers.

If **SNI, HTTP authority, and ingress route mapping disagree**, you may see pre-HTTP certificate failures, HTTP 400 for invalid request/authority, 404 for missing virtual host, or 403 by policy. There is no rigid rule that “wrong SNI → always 400.”

### 12.1. Testing Without Randomly Altering Host

When you know an **authorized ingress IP to test**, `curl --resolve` preserves the hostname in the URL (typically keeping SNI and Host/`:authority` aligned with the URL) while directing TCP to the chosen IP:

```bash
# Illustrative example: replace only with an ingress IP you are authorized to test.
# --resolve overrides curl's DNS resolution for host/port without altering system DNS.
curl -v -i --connect-timeout 3 --max-time 12 \
  --resolve api.demo.example:443:198.51.100.20 \
  'https://api.demo.example/v1/orders/demo'
```

**Limitations:** if the client uses an HTTP proxy, DNS/protocol flow may be handled by the proxy so the test won’t force the target backend; check `-v`. Never use `-k/--insecure` to bypass TLS verification just to see a status: that alters security conditions and can mask real errors. If the endpoint requires client certificates/mTLS or special routing headers, tests must be designed accordingly with the administrator.

### 12.2. Same IP Does Not Guarantee Same Backend

A load balancer/CDN can route to different backends by hostname, path, ALPN/HTTP version, cookie, source, region, or pool health. Comparing two tests requires keeping **hostname, path, method, auth identity, HTTP version, and time window** equivalent—not just pinning the same IP.

## 13. Using curl to Measure HTTP Responses and Preserve Useful Metadata

The goal is to capture the **true HTTP status, headers, peer IP, timing, request ID**, and any TLS/TCP error.

### 13.1. Reading Headers and Timing

```bash
# Use a safe GET against an authorized endpoint; may appear in access logs
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} port=%{remote_port} http=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/v1/orders/demo'
```

On Windows PowerShell, use `curl.exe` and `-o NUL` instead of `-o /dev/null`:

```powershell
curl.exe -sS -D - -o NUL --connect-timeout 3 --max-time 12 -w 'peer=%{remote_ip} http=%{http_code} version=%{http_version} ttfb=%{time_starttransfer}s total=%{time_total}s\n' 'https://api.demo.example/v1/orders/demo'
```

- `-D -` prints response headers; `-o /dev/null` discards the body locally **for the probe**, without stopping the server from executing the GET.
- `http_code` = `000` generally means the tool **received no HTTP status**; check curl exit code/stderr to separate DNS, TCP, TLS, timeout, and proxy failures.
- `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, `time_total` are **cumulative milestones** and must not be summed directly.
- `curl -I` sends **HEAD**, not GET; endpoints may apply different routes/policies/caching. To diagnose GET errors, prefer GET rather than assuming HEAD is equivalent.
- With `-L`, the client may follow redirects across multiple endpoints; record every response in the chain, not just the final status.

### 13.2. Supplying a Test Request ID

If your gateway is **designed** to accept a client-supplied correlation header, you can use a non-PII test ID:

```bash
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -H 'X-Debug-Request: lab-20261208-001' \
  'https://api.demo.example/health'
```

Do not assume the gateway trusts or logs `X-Debug-Request`. **Client-supplied correlation IDs can be spoofed**; for formal investigations, prefer IDs generated and propagated by the gateway per policy, or trace IDs controlled by the tracing system. Only send approved custom headers verified not to alter routing/caching/security policy.

### 13.3. Why `-v` Risks Exposing Secrets

`curl -v` can print request headers including **Authorization, Cookie**, or URLs carrying tokens when credentials are supplied. Before sharing transcripts, mask tokens/cookies, trim query strings, and strip response bodies containing PII. Avoid `--trace`/`--trace-ascii` on sensitive production sessions without authorization and proper log handling.

## 14. Analyzing 400/401/403/404 Across HTTP Versions and Proxies

### 14.1. HTTP/1.1, HTTP/2, and HTTP/3

HTTP semantics for 400/401/403/404 remain largely unchanged across versions, yet framing, routing, and logging differ:

| Version | What to verify | Errors that may lack an HTTP status |
| --- | --- | --- |
| HTTP/1.1 over TCP/TLS | Host, request line, header syntax, keepalive, proxy | TCP reset/timeout, TLS handshake failure |
| HTTP/2 over TCP/TLS | `:method`, `:scheme`, `:authority`, `:path`, stream ID, ALPN `h2` | `RST_STREAM`/GOAWAY/connection error, TLS error |
| HTTP/3 over QUIC | ALPN `h3`, QUIC session, stream framing, gateway support | QUIC transport/application connection error, UDP block/timeout |

Do not equate an **HTTP/2 stream reset** with 400; nor conclude a gateway returned nothing simply because no HTTP body is readable in an encrypted TLS pcap. HTTP/3 uses encrypted QUIC; passive packet captures mainly show UDP metadata and cannot read statuses without endpoint logs or authorized decryption.

### 14.2. HTTP/2/gRPC at Ingress

An ingress may terminate external HTTP/2 and forward HTTP/1.1 to a REST backend, or preserve HTTP/2 for gRPC. If a gRPC backend does not receive proper HTTP/2/content-type/te/trailers and the proxy lacks full support, the client may receive a **proxy-generated HTTP status**, a **gateway-synthesized gRPC status**, or a transport error without any valid status.

Therefore record the **protocol at each hop**: client↔edge, edge↔gateway, gateway↔service; never infer the backend protocol solely from `curl %{http_version}` at the client.

## 15. gRPC: Two Status Spaces Easily Confused

In standard gRPC over HTTP/2, requests/responses use HTTP/2 headers such as `:method: POST`, `:path: /package.Service/Method`, `content-type: application/grpc`, and typically `te: trailers`. A valid gRPC response **can carry HTTP `:status: 200` yet fail as an RPC** because `grpc-status` in **trailers** is non-zero.

### 15.1. Example: RPC Failure Despite HTTP 200

```text
HTTP/2 :status: 200
content-type: application/grpc

(gRPC messages or response body may be empty)

Trailers:
grpc-status: 7
grpc-message: permission denied
```

Explanation:

- **HTTP 200** at the HTTP/2 protocol layer indicates the response was handled as valid gRPC framing at that hop.
- **grpc-status: 7** means **PERMISSION_DENIED**, meaning the RPC failed per gRPC semantics.
- **`grpc-message`** is optional explanatory text, may be percent-escaped, and **does not replace the status code**.
- Trailers may not be visible in pcaps because TLS/QUIC encrypts payloads; obtain them from gRPC client/server logs or authorized gRPC tools.

**Never report “gRPC OK because HTTP 200”** when the client RPC failed and trailer `grpc-status` is non-zero.

### 15.2. gRPC Status Cross-Reference Table

| gRPC code | Name | How it differs from HTTP 4xx |
| ---: | --- | --- |
| **0** | `OK` | RPC succeeded; do not infer solely from HTTP 200 |
| **3** | `INVALID_ARGUMENT` | Payload/request semantically invalid; analogous to app validation 400 without a mandatory 1:1 mapping |
| **5** | `NOT_FOUND` | Service could not find requested entity; analogous to some 404 cases |
| **7** | `PERMISSION_DENIED` | Caller lacks permission for action; similar to some 403 cases |
| **12** | `UNIMPLEMENTED` | gRPC method/service unimplemented or route incompatible |
| **16** | `UNAUTHENTICATED` | Missing or invalid credentials, similar to some 401 cases |
| **13** | `INTERNAL` | Internal error/protocol mapping; does not automatically prove “server bug” |
| **14** | `UNAVAILABLE` | Service temporarily unavailable/transport error depending on case |
| **4** | `DEADLINE_EXCEEDED` | RPC deadline expired; not synonymous with HTTP 408 |

**gRPC statuses form a separate code space.** A `NOT_FOUND` RPC is usually expressed via `grpc-status: 5` with HTTP/2 `:status: 200`, not necessarily HTTP 404. Likewise, gRPC `INVALID_ARGUMENT` can still use HTTP 200.

## 16. When gRPC Receives HTTP 400/401/403/404 Before a gRPC Response

This happens when a **CDN/ingress/auth gateway** returns an HTTP status directly instead of a valid gRPC response. For instance, a proxy returns:

```text
HTTP/2 :status: 401
content-type: text/html
www-authenticate: Bearer ...

(no grpc-status trailer)
```

Depending on the library, the gRPC client may report a gRPC error **inferred from the HTTP status** or a transport/protocol error. You cannot assert the wire carried `grpc-status: 16` solely from HTTP 401.

### 16.1. HTTP → gRPC Fallback Mapping When `grpc-status` Is Absent

The gRPC-over-HTTP/2 specification defines fallback mappings **when `grpc-status` is missing**, including these examples:

| HTTP response missing `grpc-status` | Fallback gRPC status defined by gRPC spec | Diagnostic interpretation |
| --- | --- | --- |
| **400** | `INTERNAL` (13) | Request/proxy/HTTP framing failure; not `INVALID_ARGUMENT` by default |
| **401** | `UNAUTHENTICATED` (16) | Edge/auth layer may have returned HTTP 401 before gRPC |
| **403** | `PERMISSION_DENIED` (7) | Gateway policy may have returned 403 before the service |
| **404** | `UNIMPLEMENTED` (12) | Proxy may not know the gRPC route; not synonymous with business entity `NOT_FOUND` |
| **200** missing grpc-status | `UNKNOWN` (2) per fallback | HTTP 200 is insufficient to confirm RPC OK |
| **429 / 502 / 503 / 504** | `UNAVAILABLE` (14) per fallback mapping | May be intermediary/upstream failure; inspect logs |

This is a **fallback mapping when a response lacks `grpc-status`**, **not** a reverse formula turning every gRPC code into an HTTP status. Libraries/proxies vary in diagnostic messages and edge cases; inspect **raw HTTP status + trailers + gRPC client error**. Do not report an RPC as “NOT_FOUND” just because the gRPC client received `UNIMPLEMENTED` synthesized from an ingress HTTP 404.

### 16.2. Trailers-Only Responses

A gRPC service can send a **Trailers-Only** response: gRPC status appears in the final header block with no message body. When inspecting, distinguish a standard gRPC response carrying `grpc-status` and appropriate content-type from a gateway-generated HTTP error page. Do not assume “no DATA frame” means the request never reached the server.

### 16.3. gRPC-Web Differs from Traditional gRPC

Browser gRPC-Web typically uses a gRPC-Web proxy or gateway bridging browser-compatible formats and the gRPC backend. Trailer framing, HTTP statuses, and error surfaces can differ; do not apply raw HTTP/2 gRPC measurements directly to gRPC-Web. Check client protocol, proxy config, and request IDs on both **browser→proxy** and **proxy→gRPC service**.

## 17. gRPC Path, Method, and Route-Level 404

Native gRPC typically uses paths like:

```text
:method: POST
:scheme: https
:authority: grpc.demo.example
:path: /demo.orders.v1.OrderService/GetOrder
content-type: application/grpc
te: trailers
```

A gRPC path is a **service/method identifier**, not a REST resource path. If a proxy/ingress only configures a REST route `/v1/orders/{id}`, it may return HTTP 404 because no route matches `/demo.orders.v1.OrderService/GetOrder`. The gRPC client may then map that HTTP 404 without `grpc-status` to `UNIMPLEMENTED`.

If the request **reached the gRPC service** but the method is not implemented, the server may return gRPC `UNIMPLEMENTED` (12) in `grpc-status` alongside HTTP 200. Distinguish the two cases using gateway route targets, backend access logs, and trailers.

**Do not conclude “the GetOrder resource was deleted”** upon seeing gRPC `UNIMPLEMENTED`: it may stem from a wrong fully-qualified service/method name, wrong package/version, deployment route mismatch, or missing backend method.

## 18. gRPC Tools: grpcurl and Logs Are More Meaningful Than REST curl

To inspect gRPC on an **authorized service**, use gRPC-aware tooling instead of treating raw HTTP responses as RPC results.

```bash
# Run only in labs or authorized gRPC endpoints.
# Server must enable reflection or you must supply .proto/protoset.
grpcurl -vv grpc.demo.example:443 list

# Illustrative example using gRPC health checking; server must implement Health service.
grpcurl -vv -d '{"service":"demo.orders.v1.OrderService"}' \
  grpc.demo.example:443 grpc.health.v1.Health/Check
```

Reading output:

- **gRPC code** (e.g., `Unauthenticated`, `PermissionDenied`, `NotFound`, `Unimplemented`).
- Response metadata and trailers per permissions, especially `grpc-status`/`grpc-message` and request ID.
- Timeouts, connection/TLS/ALPN errors, and correct target IP/hostname.
- Reflection errors may simply mean **reflection is disabled on the server**, not that all RPCs fail.
- `grpc.health.v1.Health/Check` works only if the service implements health checking; otherwise it returns `UNIMPLEMENTED`, which does not prove the backend is down.

If reflection is unavailable, use **proto/protoset files provided by the development team** to invoke the right service/method; do not probe out-of-scope methods. Use provisioned test credentials per procedure and never print real access tokens into transcripts.

### 18.1. Correlate Metadata from Both Sides

A gRPC client log saying `PERMISSION_DENIED` alone cannot pinpoint the origin: it could come from the service authorizer via `grpc-status: 7`, or from a proxy HTTP 403 mapped by the client. Record **HTTP response status, content-type, whether `grpc-status` actually exists, trailers, and request ID** at the gateway/endpoint.

## 19. Diagnosing Browser Requests: DevTools, CORS, and Observed Status

In a browser, use the Network tab to examine the **specific request**:

1. Select the failing request and record **Request URL, method, status code**, remote address if shown, timing, and protocol.
2. Check **Headers**: request Host/authority/Origin, response `WWW-Authenticate`, cache headers, request ID; **never export verbatim cookies/tokens**.
3. Separate **CORS preflight OPTIONS** from the actual request. A 403/404 on OPTIONS at the gateway can prevent the browser from **even sending the intended GET/POST request**.
4. Inspect the redirect chain: the final failure may be a 401 from a login endpoint, not the original API.
5. Check Service Workers/caches/browser extensions if the UI status disagrees with network logs.
6. Correlate same-origin/CORS policies with server logs; a CORS block in the console can prevent JavaScript from **reading the response**, even though the network request received an HTTP status.

**Do not automatically equate every CORS error to HTTP 403.** CORS is a browser-enforced mechanism governing response access; the server may return 200 without `Access-Control-Allow-Origin`, or preflight may fail before the real request is sent. Inspect the statuses of **both OPTIONS and the actual request**.

## 20. From 400/401/403/404 Back to DNS, TCP, TLS, and HTTP

Not every issue starts at HTTP. Use this distinction table:

| Symptom | True HTTP status received? | Investigation path |
| --- | --- | --- |
| DNS `NXDOMAIN`/`SERVFAIL` | No, if no connection established | Resolver, DNS policy, A/AAAA, split DNS |
| TCP SYN timeout | No | Route, L3/L4 firewall, NAT, load balancer reachability |
| TLS certificate validation error | No HTTP response on that connection | SNI, certificate, chain, client clock, trust store |
| TLS/mTLS handshake rejected | No HTTP response in most cases | Client cert, TLS policy, server error logs |
| HTTP **400** | Yes | Request protocol vs. app validation, status-emitting layer |
| HTTP **401** | Yes | Challenge and auth logs at edge/gateway/app |
| HTTP **403** | Yes | WAF/IAP/API policy or RBAC/ABAC |
| HTTP **404** | Yes | CDN cache, gateway route, app router, resource lookup |
| HTTP/2 stream reset, no `:status` | Not necessarily | H2 framing, ingress/proxy logs, transport |
| gRPC `UNAUTHENTICATED` | Possibly via `grpc-status` or transport mapping | Inspect HTTP status and gRPC trailers separately |

**An HTTP 4xx proves the request traveled far enough to reach the component generating the response**, not that the final backend is reachable. Conversely, an HTTP status could originate from a local/forward proxy and never reach the destination server the client intended.

## 21. Step-by-Step Workflow to Pinpoint Response Origin

```mermaid
flowchart TD
    A["Client reports 400/401/403/404"] --> B{"Real HTTP status received?"}
    B -->|No| C["DNS / TCP / TLS / proxy / HTTP2 stream error"]
    B -->|Yes| D["Save URL, method, status, request ID, peer, timing"]
    D --> E{"Did edge/CDN/WAF generate or forward?"}
    E -->|At edge| F["Cache / WAF / auth / host mapping log"]
    E -->|Forwarded| G{"Did ingress/gateway call upstream?"}
    G -->|No| H["Route match / parser / gateway auth"]
    G -->|Yes| I["Compare downstream_status vs upstream_status"]
    I --> J{"Did service record the same request?"}
    J -->|Yes| K["Auth/validation/resource lookup / dependency"]
    J -->|Unclear| L["Check log coverage, trace propagation, other backends"]
    K --> M["Pick hypothesis and confirmation test"]
    F --> M
    H --> M
    L --> M
```

### 21.1. Measure at Boundaries Instead of Collecting All Logs at Once

First ask: **“Did the request cross the edge→gateway boundary?”** If yes, check **gateway→service**. A pair of logs on both sides of a boundary with matching timestamps and request ID narrows the scope faster than grepping an entire cluster.

At each boundary, record:

- **request received** vs. **request forwarded**?
- Was a **route/upstream target** selected?
- **response generated** vs. **upstream response**?
- **downstream status** vs. **upstream status** and response flags.
- **principal/tenant/resource policy** for 401/403/404 cases.
- **timestamp and request/trace ID** issued by a trusted component; account for NAT, proxies, and clock offset.

### 21.2. Negative Evidence Has Boundaries

“No service log seen” only means **the inspected log lacked a matching record**. The service might have processed the request on another replica, sampled out the log, rejected it before access logging, or dropped correlation ID propagation. To prove upstream was never called, add **gateway upstream request counters/traces, verified access log coverage**, or a boundary capture.

## 22. Five Detailed Diagnostic Scenarios

### Scenario A — 400 from Ingress Parser, Not JSON Body

**Simulated data:** Client receives 400 calling `POST /v1/orders`. Ingress log shows `downstream_status=400`, `upstream_cluster=-`, and reason `invalid_authority`; service logs with full coverage show no request. Client trace shows HTTP/2 `:authority` differs from the configured hostname.

**Evidence-based conclusion:** Ingress rejected the request before calling the service due to an authority/protocol issue; there is no evidence of JSON body validation failure. Investigate client URL/authority, gateway route/host policy, and HTTP/2 proxying. After authorized remediation, rerun the test request and confirm the service processes it cleanly.

### Scenario B — 401 Due to Expired Token at API Gateway

**Simulated data:** A group of users gets 401 with `WWW-Authenticate: Bearer ...`; gateway auth logs show `token_expired` for the exact request ID. Upstream service is not invoked. The same user succeeds after refreshing a valid token.

**Conclusion:** Gateway authentication rejected expired credentials. Investigate refresh flow, client clock, token lifetime, and gateway validation config; do not widen service RBAC permissions since the request never reached it. Do not store real tokens in tickets.

### Scenario C — 403 from WAF, Not RBAC

**Simulated data:** An order-read URL returns 403 at one edge PoP, while service access logs show no hits; WAF logs record `action=BLOCK`, matching rule ID and client request ID, and origin receives no traffic (verified via counters/traces).

**Conclusion:** WAF generated the 403 response at the edge under the active rule; ask the security team to verify whether this block is intentional or a false positive. Do not assume the user passed authentication, nor disable the WAF just to get HTTP 200.

### Scenario D — 404 Due to Missing Gateway Route After Deploy

**Simulated data:** `GET /api/v2/orders/42` returns 404; edge forwards the request, ingress logs an empty route match after a deployment; v2 server still answers on an authorized internal path yet receives nothing via ingress.

**Conclusion:** API routing error at gateway/ingress is the supported hypothesis. Inspect host/path prefixes, rewrites, and route revisions; follow the admin team’s rollout/rollback procedure. Do not modify order records in the database to “fix 404.”

### Scenario E — 404 from App to Conceal Unauthorized Resource

**Simulated data:** A tenant-A user accessing an order belonging to tenant-B gets 404. Gateway forwarded the call; service logs for the same request ID record `authorization_hide_existence=true` per policy, with lookup/resource IDs anonymized. An authorized tenant-B user reads the order in an independent test.

**Conclusion:** 404 can be an intentional security choice by the app rather than a missing route or deleted DB row. Do not propose replacing 404 with 403 or relaxing policy without application owner approval.

## 23. Three Easily Misdiagnosed gRPC Scenarios

### Scenario F — gRPC `PERMISSION_DENIED` Over HTTP 200

**Simulated data:** `grpcurl` calling `GetOrder` receives:

```text
HTTP/2 :status = 200
content-type = application/grpc
grpc-status = 7
grpc-message = permission denied
```

Gateway logs upstream HTTP 200; service authorizer logs `decision=DENY` for that exact RPC ID. **Conclusion:** The RPC failed per gRPC semantics, originating at the service authorizer; dashboards counting only non-2xx HTTP miss this failure. Monitor **`grpc-status`** or gRPC server/client metrics rather than HTTP status alone.

### Scenario G — gRPC Client Sees UNIMPLEMENTED from Ingress HTTP 404

**Simulated data:** Ingress returns HTTP 404 with `content-type: text/html` and **no `grpc-status`**. The gRPC client displays `UNIMPLEMENTED` via fallback mapping. There is no backend hit.

**Conclusion:** The problem may be the ingress route for `/package.Service/Method`, HTTP/2 backend protocol, or route target—**not necessarily an unimplemented service method**. Inspect raw HTTP 404 and gateway match logs; do not alter gRPC handlers based solely on the client code.

### Scenario H — gRPC UNAUTHENTICATED from Auth Interceptor Without HTTP 401

**Simulated data:** The gRPC server receives the RPC, and an auth interceptor emits `grpc-status: 16` in trailers with HTTP/2 `:status: 200`. API gateway still logs HTTP 200.

**Conclusion:** The service/interceptor generated gRPC `UNAUTHENTICATED`. Investigate auth metadata, interceptor logs, token validators, and gRPC propagation. Do not blame an edge HTTP 401 when **no HTTP 401 exists** in this flow.

## 24. Quick Decision Table by Response Source

| Observation | Appropriate interpretation | Next check |
| --- | --- | --- |
| 400 + gateway `invalid_header` + no upstream selected | HTTP parser/route layer likely returned 400 | Host/authority, HTTP version, error logs |
| 400 + matching service validation log | App processed and rejected payload | Schema/field validation, sanitized request sample |
| 401 + `WWW-Authenticate` + edge auth reject | Edge authentication likely failed | Auth reason code, IdP/session logs |
| 401 from service, gateway upstream status 401 | Service or upstream auth likely the source | Service token/session logs, trace |
| 403 + matching WAF block rule ID | Edge policy likely returned 403 | Rule ID, security approval, false-positive review |
| 403 + principal resource access deny | Service authorizer returned 403 | RBAC/ABAC/tenant/action audit logs |
| 404 + gateway route not found | Gateway failed to forward to backend | Host/path/method/rewrite, deployed route table |
| 404 + service resource lookup miss | Business resource not found | Lookup context, tenant namespace, app logs |
| 404 + edge cache hit/Age | Likely serving negative-cached response | Cache key, TTL, origin hit logs |
| HTTP 200 + `grpc-status: 7` | RPC PERMISSION_DENIED | Interceptor/app auth decision |
| HTTP 404 + no `grpc-status` | gRPC fallback may yield UNIMPLEMENTED | Ingress route/gRPC protocol, raw headers |
| HTTP 403 + no `grpc-status` | gRPC fallback may yield PERMISSION_DENIED | Gateway/WAF vs. service logs |
| No HTTP status, TLS error | Never reached HTTP layer on that connection | DNS, TCP, SNI, cert, mTLS |
| UI reports 403 yet OPTIONS returns 404 | Preflight may be blocking actual request | Browser Network: OPTIONS vs. POST, CORS/gateway logs |

## 25. Combining Latency Analysis with Status

HTTP 4xx does not mean all errors return “instantly.” For example:

| Scenario | Notable timing | Meaning |
| --- | --- | --- |
| WAF returns 403 right at edge | Low TTFB, zero upstream hits | Does not prove app health; only shows fast edge rejection |
| Gateway calls external auth then returns 401 | Elevated TTFB from auth subrequest | Inspect auth service latency and timeout logs |
| 404 from DB lookup miss in app | Higher server processing, gateway upstream 404 | Separate lookup/path/business context |
| CDN negative-cached 404 | Low TTFB, rising `Age` | Origin may not be called |
| HTTP 400 after large request upload | May wait on body read/validation | Check bytes received, content-length, client upload time |
| gRPC `PERMISSION_DENIED` HTTP 200 | Client RPC latency reflects interceptors | Do not rely on HTTP status for success |

`curl -w` provides **`time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, `time_total`**, which are **cumulative milestones**. If the request body is large or backend/auth lookups are slow, break down upload vs. server time using gateway logs and traces; TTFB alone does not tell which layer created the status.

### 25.1. Receiving 4xx Does Not Rule Out Network Issues

A service can return an accurate 401 while high RTT/packet loss makes the response very slow. Conversely, a 400 can reflect a proxy altering headers across a VPN path or different HTTP version. **Classifying app/HTTP error origin and assessing network quality are two orthogonal dimensions.** When necessary, correlate routes, TCP retransmissions, TLS handshakes, and statuses on one timeline.

## 26. Scenario-Based Practice Exercises

Perform exercises only in an **isolated lab** or authorized test systems. Never test other users’ accounts, guess resource IDs/tokens, or craft non-standard payloads to probe a WAF out of scope.

### Exercise 1 — Identifying the Author of 404

Client gets 404. Gateway log: `status=404 upstream_status=404 upstream_cluster=orders-v1`. Service log: matching request ID, `resource_not_found`.

**Question:** Should you inspect ingress routes or resource lookup first?

**Answer:** There is evidence the service received the request and returned 404, which the gateway forwarded. Prioritize app lookup/tenant/anonymized resource ID over ingress routes; still inspect routes if cluster attribution is questionable.

### Exercise 2 — 404 at Ingress Never Reaching Service

Gateway logs `route_not_found`, empty upstream target, and the app sees no request. Client calls `/api/v3/orders` while gateway only configures `/api/v2/orders`.

**Answer:** The primary hypothesis is API version/path mismatch against ingress routes; verify raw path/host, route revision, and gateway access logs. Do not edit order records in the database.

### Exercise 3 — 401 or 403?

Request A has no Authorization header and gateway returns 401; request B carries an authenticated principal, yet the policy service logs `order.read DENY` and returns 403.

**Answer:** A is missing authentication; B is an authorization denial. However, this conclusion rests on **decision logs**, not status numbers alone.

### Exercise 4 — WAF Returns 403

Edge log records `waf_rule_id=demo-rule action=block` with matching request ID; origin counters show zero hits.

**Answer:** Edge/WAF is the 403 source; escalate to the security team to review the rule and block condition. Do not propose allowing all traffic straight to origin.

### Exercise 5 — 400 from Gateway or App?

Client gets 400; ingress logs `upstream_status=-` and parser error `invalid_header`. On another request, ingress logs `upstream_status=400` and service logs `INVALID_FIELD`.

**Answer:** In the first case, 400 came from ingress/parser; in the second, evidence shows app validation returned 400. Same status, completely different fixes.

### Exercise 6 — HTTP Status vs. gRPC Status

gRPC client gets HTTP/2 `:status=200` with trailer `grpc-status=5`.

**Answer:** RPC is **NOT_FOUND**, despite HTTP 200. Investigate resource-level gRPC logic or interceptors via server logs; do not record it as HTTP 404.

### Exercise 7 — HTTP 404 Mapped to gRPC UNIMPLEMENTED

Gateway returns HTTP 404 without `grpc-status`; `grpcurl` reports UNIMPLEMENTED. Backend has no logs.

**Answer:** Fallback mapping from HTTP 404 can yield UNIMPLEMENTED; prioritize gateway route/method path and HTTP/2/gRPC forwarding before asserting the backend lacks the method.

### Exercise 8 — CORS Preflight

Browser shows API failed; DevTools logs OPTIONS returning 403, with no actual POST sent.

**Answer:** Preflight was rejected at CORS/route/policy level; there is no evidence the backend processed the POST. Check gateway CORS middleware and allowed Origin/method/headers (never open CORS unconditionally).

### Exercise 9 — Cache Prolonging a 404

Origin now returns 200, yet CDN still returns 404 with cache hit and increasing `Age`.

**Answer:** Verify negative cache key/TTL/caching policy, origin request logs, and Host/path differences; purge cache only with authorization and after assessing origin load.

### Exercise 10 — Separating TLS Errors from HTTP 400

A curl client reports certificate verification failure and `http_code=000`; the responder writes “HTTP 400.”

**Answer:** No HTTP 400 was received; the failure is in TLS validation before any HTTP response. Inspect hostname/SNI, certificate, chain, trust store, and clock—never use `-k` to equate “runs” with “secure.”

### Exercise 11 — Same URL, Different Region

Clients in region A get 403 while region B gets 200; edge A has a WAF block rule that edge B lacks. Origin application logs show no request from A.

**Answer:** Compare WAF configs/versions/PoPs, request metadata, source/IP policies, and timestamps. Do not conclude the user lacks a role when blocking happens before origin.

### Exercise 12 — High Latency Despite Expected Status

API returns 401 from gateway; request ID shows the auth subrequest took 900 ms while TCP/TLS finished quickly.

**Answer:** 401 likely reflects rejected authentication, whereas the 900 ms latency likely stems from the auth service/dependency. Inspect auth traces and timeout logs; separate **cause of status** from **cause of slowness**.

### Quick Self-Check

1. **Does 401 guarantee the token expired?** No; it could be missing, wrong issuer/audience, invalid session, or edge auth policy.
2. **Does 403 guarantee the user is authenticated?** No; a WAF can block before authentication.
3. **Does 404 guarantee the resource is missing from the database?** No; ingress routes, CDN caches, app routers, and concealment can also emit 404.
4. **Does 400 guarantee invalid request JSON?** No; proxy parsers/Host/HTTP framing can also return 400.
5. **Does the `Server` header accurately identify the origin?** No; intermediaries can alter or forge it.
6. **Does HTTP 200 prove gRPC succeeded?** No; require `grpc-status=0` or equivalent RPC outcome.
7. **Does gRPC `UNIMPLEMENTED` always mean the backend lacks code for the method?** No; it can be fallback-mapped from an ingress HTTP 404.
8. **Does a CORS error mean the server definitely returned 403?** No; it could be 200 missing CORS headers or a rejected OPTIONS preflight.
9. **Can you pinpoint a 4xx source solely because the service has no logs?** Not necessarily; verify log coverage, trace propagation, and gateway upstream counters.
10. **Is `curl -I` always equivalent to reproducing a user’s GET 404?** No; HEAD may follow different routes, caches, or policies.

## 27. Investigation and Handoff Report Template

```text
Incident ID / ISO 8601 timestamp and timezone:
Application, client, region/site/VPN, appropriately redacted source IP:
Endpoint: hostname, redacted path, safe query, method:
DNS A/AAAA, TCP peer, TLS SNI, HTTP Host/:authority, HTTP version:
Request Content-Type/Accept, body size, Authorization present/absent:
Observed HTTP status, redacted body error code, useful headers:
WWW-Authenticate / cache Age/status / redirect chain if any:
Browser OPTIONS (preflight) and actual request if relevant:
Edge/CDN/WAF: request ID, action, rule, cache hit/miss:
Ingress/API gateway: matched route, upstream target, downstream_status:
Upstream status/flags and whether response was rewritten:
Auth service decision/reason, redacted principal/tenant context:
Origin app log/request ID, validation/authorization/resource lookup:
If gRPC: raw HTTP status, content-type, grpc-status, trailers:
gRPC method path, interceptor result, and fallback mapping if any:
DNS/TCP/TLS/HTTP timing (cumulative milestones), curl exit code:
Pcap capture point (when needed), encrypted TLS data and analysis limits:
Log coverage/tracing sampling, clock offset across systems:
Last confirmed boundary the request crossed:
Layer that actually generated or rewrote the status and evidence:
Confirmed hypothesis / hypotheses still needing verification:
Approved change, executor, rollback plan:
Re-measurement with same test request, identity/protocol/region, and result:
```

### 27.1. Formula for Writing Strong Conclusions

Instead of: “API returned 403 because user lacks permission,” write:

> “Client received HTTP 403 at 10:24 ICT for request ID R. Edge WAF logs show `action=BLOCK`, rule X, matching timestamp and source/URI; ingress recorded zero upstream requests per verified counters. Thus 403 was generated at the WAF before calling the service. There is no basis to evaluate application RBAC yet. Requesting security team review of rule X per procedure.”

Instead of: “gRPC service failed with 404,” write:

> “gRPC client reported UNIMPLEMENTED; gateway returned HTTP 404 without `grpc-status` and had an empty route match for `/demo.orders.v1.OrderService/GetOrder`. There is no evidence the gRPC backend was called. Inspect gateway route/service mapping before checking method implementation.”

## 28. Completion Criteria and Summary

An analysis session for **400, 401, 403, and 404 by response source** is ready for handoff when it answers:

1. **Which status was actually returned** and for **which exact request**? Separate HTTP status, redirects, CORS preflight, transport failures, and gRPC status.
2. **Which layer generated the response**: CDN/WAF, ingress/gateway, auth middleware, app, dependency, or cache? Based on which upstream/downstream status, rule/route/trace?
3. **What is the business/policy meaning** of the failure? For 400 check parser vs. validation; for 401 check authentication; for 403 check policy/authorization; for 404 check route/resource/concealment.
4. **Evidence and limitations**: are request IDs aligned per hop, clocks synchronized, log coverage, cache behavior, HTTP version, and credential redaction verified?
5. **For gRPC**, do you have raw HTTP status and `grpc-status`/trailers, or only a client-inferred status derived from an HTTP error?
6. **After authorized remediation**, do the same client, hostname, path, method, identity, region, and protocol yield the expected outcome? Are both status and latency/response contents verified?

An HTTP status is only **the starting point of an investigation**, never the root cause. In **NETWORK_TROUBLESHOOTING**, the reliable approach is to trace the request from DNS/IP/TCP/TLS through edge, gateway, and application, pinpoint **the first component generating 400/401/403/404 or `grpc-status`**, and verify the cause using logs, traces, and control tests before changing configurations.
