# Identifying Risks from HTTP Parsing Discrepancies Between Proxies and Servers

An application can authenticate properly in Spring Security and bind parameters cleanly yet still face serious risks if **proxies, gateways, CDNs, WAFs, and application servers interpret the same HTTP request differently**. For instance, a proxy assumes a path belongs to a public zone while the backend normalizes it to an admin route; or two components disagree on **where a request ends** over a reused HTTP/1.1 connection. Such discrepancies can corrupt routing decisions, authorization checks, caching, and logging.

This lesson belongs to the **Application Configuration** chapter of the **DEVSECOPS_SAST_DAST** module. The objective is to **identify, investigate, and mitigate HTTP processing inconsistencies between intermediaries and origin servers**, while using **Semgrep and CodeQL** to audit trust paths in code, and **OWASP ZAP** alongside bounded DAST tests to verify running configurations.

**Upon completing this lesson, you will be able to:**

- Trace a request across client → CDN/WAF → reverse proxy/API gateway → load balancer → Spring application and pinpoint where each security decision happens.
- Explain discrepancies in **HTTP framing** (`Content-Length`, `Transfer-Encoding`, HTTP/2 → HTTP/1.1), **authority/Host**, duplicate headers, and proxy-injected headers.
- Analyze bugs caused by **path decoding, URL normalization, duplicate query parameters, method overrides, and header forwarding**, especially when authorization occurs in one layer while data is parsed in another.
- Distinguish **request smuggling/desynchronization**, cache key flaws, auth bypasses, and open redirects arising from broken trust boundaries—never mistaking a 400 response for proof of a flaw.
- Design **non-destructive checks in isolated staging** with dual observation points, pre/post checks, and stop conditions upon desync signals.
- Use SAST to prioritize `Forwarded`/`X-Forwarded-*` reads or URL wrappers; use DAST to confirm live behavior; write evidence-backed findings and add regression tests to CI/CD.

> **Safety boundary:** Request-boundary discrepancies can affect **other users' traffic over shared connections**. Never send request smuggling payloads, desynchronization probes, or tests against production or shared CDNs without a specialized test plan and explicit authorization. Labs here use in-memory models and synthetic diagnostic endpoints in isolated staging. The focus is **detecting configuration discrepancies and reducing risk**, never exploiting third-party sessions.

## 1. The Actual Path of an HTTP Request

Real-world architectures rarely let clients talk directly to the application:

```mermaid
flowchart LR
    A["Browser / API client"] --> B["CDN / WAF"]
    B --> C["Reverse proxy / API gateway"]
    C --> D["Load balancer / service mesh"]
    D --> E["Spring / application server"]
    E --> F["Controller / business service"]
    F --> G["Database / downstream"]
```

Each component may:

- Parse HTTP messages, enforce header/body limits, and manage connection reuse.
- Terminate TLS and switch to another protocol on the next hop.
- Normalize paths, URL-decode characters, rewrite routes, or strip prefixes.
- Select upstreams via `Host` or `:authority`.
- Enforce authentication, IP allowlists, WAF policies, and rate limits.
- Inject/overwrite `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`.
- Cache responses or alter `Content-Encoding`, `Transfer-Encoding`, `Content-Length`.
- Log request lines, headers, bodies, and correlation IDs.

If a proxy authorizes `/public/**` while the backend invokes `/admin/reports`, proxy-layer authorization **no longer covers the executed object**. If proxy and origin disagree on message boundaries, both sides can split **the identical byte stream** into different requests.

### Example Hop Chain

```text
Client -- HTTPS + HTTP/2 --> Gateway
Gateway -- HTTP/1.1 keep-alive --> Reverse proxy
Reverse proxy -- HTTP/1.1 --> Spring Boot/Tomcat
```

Even when clients speak HTTP/2, downstream hops may speak HTTP/1.1. Claiming "our frontend is on HTTP/2" **never guarantees immunity from message desynchronization** at protocol translation points.

### Trust Map to Document

| Layer | Which Fields It Interprets | Critical Decisions | Required Evidence |
|---|---|---|---|
| CDN/WAF | Scheme, authority, path, headers, cookies, cache key | Block requests, cache, apply rules | Deployed config, cache headers/logs |
| API gateway | Routing, auth, header rewriting | Permitted endpoints/roles | Route policies, forwarded headers |
| Reverse proxy | HTTP parser, request target, upstream | URL normalization, framing, protocol downgrade | Proxy config and observability |
| Service mesh/load balancer | Method/path/authority, target service | Routing and timeouts | Route rules, listener protocols |
| Spring container/framework | Servlet request, context path, decoded URI | Controller mapping, forwarded headers | Framework/container settings |
| Business service | Principal, tenant, object, action | Object authorization, workflows | Unit/integration tests |
| Cache layer | Cache key, Vary, response privacy | Which responses get reused | Config and cross-user tests |

**Never delegate all security to one layer.** Gateways can perform preliminary authentication, yet backends must still enforce real resource and tenant authorization. WAFs never replace input validation or parameter binding. Origins must never trust client-supplied forwarded headers blindly.

## 2. HTTP Parsing Discrepancies as a "Two-Interpretation" Bug

A risky situation can be modeled as:

```text
Bytes of request r
        │
        ├── P_proxy(r)  = method / path / headers / body / boundary #1
        │
        └── P_origin(r) = method / path / headers / body / boundary #2

If P_proxy(r) differs from P_origin(r) on a decision-critical field:
  - proxy permits yet origin executes a restricted action;
  - cache assigns response to the wrong request/identity;
  - origin reads leftover bytes as part of what proxy views as the next request;
  - logs/audits record a different target than the executed controller.
```

To classify a discrepancy as a **security issue**, prove at least one **security invariant** can break:

- Every request is interpreted by both sides with **consistent boundaries**.
- Principal, tenant, method, and resource used for **authorization** match the executed handler.
- Caches never serve private responses to different identities.
- Connection-source headers are trusted only after passing through a **trusted proxy**.
- Redirects and absolute URLs cannot be hijacked via spoofed authorities/headers.
- Logs and audits accurately reflect the executed handler/action rather than only raw request targets.

**An error response alone does not prove risk.** A proxy rejecting a malformed URL with 400 may be exact defensive behavior. You need contract expectations and dual observation points.

## 3. Distinguishing HTTP/1.1 Framing from HTTP/2 Framing

### 3.1. Why Message Length Matters

HTTP/1.1 transmits requests over a byte stream. Receivers must locate **where each request ends** to know where the next begins. Two key mechanisms:

- `Content-Length`: declares body byte length where applicable.
- `Transfer-Encoding`: specifies transfer coding; `chunked` delimits body boundaries via chunk framing.

An unambiguous request specifies body length consistently per HTTP version and protocol rules. Components **must never diverge** when encountering invalid, duplicate, conflicting, or poorly normalized headers.

### 3.2. When `Content-Length` and `Transfer-Encoding` Conflict

Risks are commonly named by parser disagreement patterns:

- **CL.TE:** one layer determines boundaries via `Content-Length`, the other via `Transfer-Encoding`.
- **TE.CL:** roles reversed.
- **TE.TE:** disagreement on recognizing/parsing transfer codings or malformed variants.

These are **names for parser mismatch models**, not probing instructions. On ambiguous requests, components split the stream into different messages. Over shared connections, this causes **HTTP request smuggling/desynchronization**.

For HTTP/1.1, under modern specs, a request carrying both `Transfer-Encoding` and `Content-Length` is a **serious ambiguity requiring strict handling**; intermediaries must never let two layers adopt differing views. Safe implementations **reject ambiguous requests, close connections where needed, and avoid forwarding transformed messages with altered meaning**. Verify exact behavior against HTTP specs and your real proxy/container.

> **Never construct requests with conflicting framing mechanisms to run against shared services.** Shifting request boundaries alone can corrupt subsequent requests on pooled upstream connections. Deep assessment demands isolated staging without real user traffic and coordination with operations.

### 3.3. Duplicate Headers and Invalid Values

Systems handle duplicate headers differently: keeping first, keeping last, comma-joining, or rejecting. **Never assume every header can be safely comma-joined.** Several headers follow strict syntax; naive proxy joining changes backend semantics.

Cases requiring strict controls:

- Multiple conflicting `Content-Length` headers or invalid numeric syntax.
- `Transfer-Encoding` with unrecognized tokens/values.
- Non-standard header names/whitespace, obsolete line folding, and control characters.
- Conflicting `Host` headers or authority mismatches per protocol rules.
- Differing header size/count limits causing one side to truncate or drop fields differently.

**Mitigation objective:** enforce strict, uniform HTTP parsing, **reject ambiguities at the edge**, and patch involved components—never rely on ad-hoc "normalization" at only one end.

### 3.4. HTTP/2 → HTTP/1.1 Downgrade

HTTP/2 uses frame- and stream-based framing with pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path`. When a proxy translates to HTTP/1.1, it must synthesize valid request lines, headers, and framed bodies.

Items to verify:

- How is `:authority` translated to `Host`, and validated against other authority headers?
- Does `:path` retain the exact semantics inspected by the gateway?
- HTTP/2 does not delimit bodies like HTTP/1.1; translation must emit safe body length/transfer codings.
- Are forbidden or HTTP/2-incompatible headers rejected properly?
- Do routing and auth rules treat post-downgrade methods/paths identically to pre-downgrade?

HTTP/2 forbids connection-specific HTTP/1.1 headers; `TE` in HTTP/2 is restricted to protocol-permitted values (such as `trailers` per spec) and must not be forwarded blindly like raw HTTP/1.1. Check the **actual protocol pair at every hop**, not merely the HTTP/2 badge in DevTools.

## 4. Request Smuggling/Desynchronization: Spotting Risk Without Causing Desync

A severe desync bug typically requires **multiple coexisting conditions**, not merely an odd header:

1. At least two components parse/forward requests **differently**.
2. The discrepancy impacts **message boundaries or request meaning**.
3. Upstream connections are reused or other requests share exposure.
4. Attacker-controlled requests can reach the mismatched parser path.
5. Disagreement breaks permission, data, cache, or session boundaries.

### Potential Consequences

| Discrepancy Type | Potential Risk | Conditions to Investigate |
|---|---|---|
| Request boundary | Subsequent request appended to remnant of prior request | Connection reuse/pipelining, parser mismatch |
| Routing/method | Proxy permits route A while origin runs route B | Rewrite/normalization diverges from auth |
| Response association | Client receives response meant for another request | Proxy/upstream reuse, queue mapping |
| Cache key | Cache stores response under a key misaligned with handler/identity | Normalization, host, Vary, auth scope |
| Audit | Logs record a different endpoint from real handler | Edge/origin logs uncorrelated |
| WAF bypass | WAF inspects a different string than backend executes | Decode/parse/rewrite mismatch |

**Never jump to conclusions:** "Server returned 400 on weird header → request smuggling exists." Often 400 is the **intended defense**. Nor assume "WAF has request smuggling rules → we are safe": unpatched connectors or flawed auth routes can still create risk.

### Three-Tier Safety Assessment

**Tier 1 — Static/config review:** inspect owner-provided configs and versions, map per-hop protocols, rewrite logic, forwarding, caching, and auth. This is the preferred first step requiring zero ambiguous streams.

**Tier 2 — Non-destructive staging tests:** test valid standard requests, meaningful paths/authorities/headers, status/responses, and backend routing using synthetic diagnostic endpoints holding no real data.

**Tier 3 — Specialized parser assessment:** only with explicit authorization, isolated staging without real user traffic, connection-reset monitoring, and rollback procedures. Never embed this lab into routine CI or production active scans.

## 5. Path Discrepancies: Decoding, Normalization, and Route Rewrites

Two components can read the same URL differently if one **checks permissions before normalization** while the other **normalizes before routing**.

Contributing factors:

- Percent encoding: `%2F` (slash), `%2E` (dot), encoded Unicode, and abnormal bytes.
- Dot segments: `.` or `..` per URI/path policy.
- Double slashes, trailing slashes, and case sensitivity.
- Semicolons/matrix parameters or framework-specific path parameters.
- Single decoding, double decoding, or decoding across **multiple layers**.
- Prefix rewrites: proxy strips `/api/v1` while Spring mappings expect another context path.
- Request target strings differing from framework-exposed `getRequestURI()`/`getServletPath()`.

### A Risk Model

```text
Gateway policy (hypothetical):
    If request target starts with /api/public/ → no admin role required

Origin policy (hypothetical):
    Normalize and decode path before route selection

If both layers use different route semantics:
    A request classified PUBLIC by the gateway
    may be dispatched to a PRIVATE handler by the origin
```

This model **does not claim** any specific gateway or framework behaves this way by default. Confirm exact path representations in your live environment.

### In-Memory Experiment Without Network Requests

The Python snippet below intentionally models **a proxy checking prefixes on raw paths** versus **an origin normalizing paths after decoding**. It demonstrates why the checks diverge; it **does not accurately represent the complete URL parser of any real product**.

```python
from urllib.parse import unquote
from posixpath import normpath

def proxy_allows_without_normalization(raw_path: str) -> bool:
    # Flawed assumption in model: trust raw prefix.
    return raw_path.startswith("/api/public/")

def origin_route_after_normalization(raw_path: str) -> str:
    # Simulates a divergent interpretation at the origin.
    return normpath(unquote(raw_path))

normal = "/api/public/catalog"
ambiguous = "/api/public/%2e%2e/private/report"

assert proxy_allows_without_normalization(normal)
assert origin_route_after_normalization(normal) == "/api/public/catalog"

assert proxy_allows_without_normalization(ambiguous)
assert origin_route_after_normalization(ambiguous) == "/api/private/report"

print("In-memory divergence demonstrated, no HTTP requests sent")
```

**Interpreting results:** one function sees a "public" prefix; the other resolves to a "private" route. If live auth policy matches this pattern, **path confusion** risk exists. However, many proxies/frameworks reject, normalize early, or handle it differently; **never cite this example to claim a specific product is vulnerable to bypass**.

**Remediation:** agree on one canonical route representation before authorization, reject ambiguous or malformed paths, configure rewrites explicitly, enforce resource/action authorization at the backend, and test canonicalization variants with fixtures.

### Do Not Reflexively "Decode Until Stable"

Repeated decoding can turn benign data into new control characters. Instead of "decode until no `%` remains", enforce an **explicit contract on decode count and location**, restrict accepted input forms, normalize consistently at trust boundaries, and fail closed on ambiguity.

**Unicode normalization** and invalid UTF-8 can also split parsers. Never blast random Unicode variants across the entire app; choose representative tests matching your real framework/routes with clear budgets and error handling.

## 6. Query Parameters: Order, Duplicates, and Trusted Data Sources

Proxies may route/cache/WAF on query strings, while applications parse query parameters with their own rules.

For example, the same parameter name repeated:

```http
GET /api/orders?tenant=T1&tenant=T2 HTTP/1.1
Host: staging.example.test
```

There is no guarantee proxy, framework, and business code **pick the same value**. One picks first, another last, another an array, and another rejects. If the gateway enforces `tenant=T1` while the origin reads `T2`, **HTTP parameter pollution** or policy bypass can occur when policies trust client-sent query parameters.

**Right policy:** the tenant used for authorization must derive from the **authenticated principal and resource**, never trusted blindly from query parameters. Queries may request filtering, yet the backend must constrain results to authorized scope.

### Common Divergences

| Input Pattern | What Proxy Might See | What Backend Might See | Control |
|---|---|---|---|
| Duplicate keys | Single value or full string | First/last/multi-valued | Define contract; reject duplicates if unsupported |
| Query order | Canonicalizes order | Handler depends on sequence | Avoid auth/cache depending on order outside contract |
| Encoded delimiters | Raw query string bytes | Decoded parameter | Single clear decode rule; reject ambiguity |
| Blank vs. absent | `?q=` and missing `q` share key | Service assigns different defaults | Align validation and cache keys |
| Plus/space | `+` may mean space in form encoding | Alternate URL parser view | Choose parser and contract matching content type |
| Query in cache key | CDN drops certain queries | Origin uses them to change data | Keep variant params in cache key or bypass cache |
| Array encodings | `ids[]=1`, `ids=1&ids=2` | Framework binder rules differ | Validate schema and scope each ID |

Distinguish **query parameter pollution** from SQL injection. SQLi injects SQL syntax; parameter pollution **diverges in selecting/combining parameters** across layers or helpers. Both can appear on one request yet need separate triage.

### Controlled Testing

In authorized staging, build tests for:

1. Valid single parameter matching contract and recorded in safe metadata.
2. Duplicate parameter, expecting **rejection** or consistent contract handling.
3. Reordered query parameters, expecting identical semantics if order-insensitive.
4. Empty or missing query parameters per schema.
5. Cross-tenant caller requesting another tenant's filter: backend must DENY or scope strictly, regardless of how the proxy parsed parameters.

Compare beyond `200` vs. `400`: inspect **resource IDs, owner/tenant, cache behavior, and actual executed handlers** in a synthetic environment.

## 7. `Host`, `:authority`, and Forwarded Headers

### What Is Authority?

HTTP authority identifies the target host/port in requests. In HTTP/1.1, `Host` carries this; in HTTP/2, `:authority` carries it. Reverse proxies and backends rely on it to:

- Select virtual hosts or upstreams.
- Build absolute URLs in redirects, email links, and callbacks.
- Determine public origin/scheme.
- Enforce host allowlists or domain-based tenant routing.
- Build cache keys or cookie domains.

If component A validates one host yet component B reads a different client-supplied header, **Host header injection**, bad redirects, cache poisoning, or wrong-tenant routing can follow.

### Forwarded Headers Are Trusted Only from Trusted Proxies

Apps behind reverse proxies often receive:

| Header | Typical Purpose | Risk if Client Can Set Directly |
|---|---|---|
| `Forwarded` | Standardized host, proto, for syntax | Spoofed scheme, host, IP, or public URLs |
| `X-Forwarded-For` | Proxy IP chain | Spoof source IP, bypass rate limit/IP ACL if trusted blindly |
| `X-Forwarded-Proto` | Proxy-observed public scheme (`https`/`http`) | Wrong-scheme redirects, cookie flags, URL generation |
| `X-Forwarded-Host` | Proxy-observed public host | Open redirect, password-reset poisoning, cache confusion |
| `X-Forwarded-Prefix` | Public prefix prior to rewrite | Broken URL mapping, links, auth scopes |
| `X-Real-IP` | Proxy-supplied client IP | ACL/rate-limit bypass if unsanitized |

`X-*` names follow no single universal standard and vary by deployment. Even standardized `Forwarded` **is not self-authenticating**: you must enforce trusted hops and strip/overwrite rules.

### Trust-Boundary Policy

- **External-facing edges** must strip or overwrite sensitive forwarded headers per approved config rather than passing raw client values through.
- **Origins must trust these headers strictly from designated hops/proxies** isolated via network controls, mTLS, or service-to-service auth—never from arbitrary connections to the app port.
- **Direct origin access** must be restricted; bypassing the gateway breaks every assumption that headers came from the proxy.
- Public hosts must be **allowlisted/constrained by config**, especially when building reset links or redirects.
- Define **trusted hop counts** and extraction rules for `X-Forwarded-For`. Never blindly pick first/last elements without understanding the chain.
- With host-based multi-tenant routing, backends must still verify tenant/role from authenticated identity, not hostname alone.

## 8. Spring Boot and Reverse Proxies: Placing Trust Controls Correctly

Spring Boot offers mechanisms for forwarded headers; how they interact with servlet containers, Spring Framework, and proxies depends on **version and configuration strategy**. Whenever an app behind a gateway builds absolute URLs or inspects scheme/host, document **who sets headers, who trusts them, and whether direct bypass paths exist**.

### Illustrative Configuration Direction

If the app **does not use forwarded headers**, one policy choice is disabling interpretation:

```yaml
# application.yml — example for apps not relying on forwarded headers
server:
  forward-headers-strategy: none
```

This causes the origin to see internal schemes/hosts and can break redirects/callbacks if the deployment genuinely relies on a reverse proxy. **Never copy blindly into production without evaluating requirements.** When forwarded headers are required, configure **trusted proxies** to strip/overwrite them, and align Spring/container settings with the verified topology.

Illustrative NGINX pseudoconfig discussing **header stripping/overwriting**:

```nginx
# ILLUSTRATIVE — omits full TLS, upstream, routing, and hardening settings.
server {
    listen 443 ssl;
    server_name api.staging.example.test;

    location / {
        proxy_set_header Host api.staging.example.test;
        proxy_set_header X-Forwarded-Host api.staging.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
        proxy_pass http://test_backend;
    }
}
```

**Conditions and limits:**

- Needs a separate default virtual host handling **disallowed Hosts** and matching TLS/SNI policy; `server_name` alone does not prove all unknown Hosts are blocked.
- `$remote_addr` is NGINX's peer IP; if NGINX sits behind a CDN, real client IP extraction must factor in **trusted upstreams** and spoofing risks. This example intentionally **does not** extract user IPs from untrusted `X-Forwarded-For` chains.
- This snippet does not address all similar headers, path rewrites, or direct-origin protection; review the full topology.
- `proxy_set_header Forwarded "";` prevents forwarding that header in this NGINX setup; other proxies use different syntax.
- Avoid using `$http_host` or uncontrolled request hosts for critical absolute URLs/callbacks.
- Verify live path/prefix behavior when `proxy_pass` includes or omits URI suffixes; small routing changes alter what the origin sees.

### Blocking Spoofing at the App Layer Matters Too

If Spring code contains:

```java
// Needs review if used for authorization decisions or absolute URLs.
String claimedHost = request.getHeader("X-Forwarded-Host");
String claimedProto = request.getHeader("X-Forwarded-Proto");
String claimedIp = request.getHeader("X-Forwarded-For");
```

**Never** blindly trust these values to grant admin access, skip rate limits, or build password-reset links. Enforce trust boundaries at gateway/container layers and use configured framework abstractions. If logging client IPs, distinguish **trusted peer IPs** from header-claimed IPs while applying privacy policies.

### Evaluating Redirects

Staging tests to run:

- Valid public host/scheme produces `Location` matching permitted origin.
- Client-supplied arbitrary `X-Forwarded-Host` **cannot alter** redirect targets outside the allowlist.
- HTTPS logins never redirect back to plain HTTP against contract.
- Password-reset links read configured trusted base URLs rather than raw `Host`.
- Direct origin ports are unreachable publicly or properly defended.
- Backend still validates resources/tenants rather than relying solely on proxy-seen metadata.

## 9. Method, Header, and Content-Type Normalization

Discrepancies extend beyond URLs and Hosts.

### HTTP Methods and Overrides

A gateway may enforce policy on `GET/POST/PUT/DELETE`, while a framework or middleware supports **method overrides** via headers or fields such as `X-HTTP-Method-Override`. If the gateway inspects `POST` while the origin executes `DELETE`, method-based rules break.

Never assume every framework enables method overrides. Verify **whether the feature is installed/enabled**, valid methods, allowed routes, and auth **after the final effective method is resolved**.

Controlled tests can confirm **unsupported override headers are ignored/rejected**, or if supported, policies apply to the effective method. Never send real deletes without resettable fixtures.

### `Content-Type` and Body Parsers

| Request Property | Inconsistency Risk | Mitigation |
|---|---|---|
| `Content-Type` | Gateway validates JSON while origin parses form/XML | Define explicit media types, reject unsupported |
| Charset/encoding | Sides decode bytes differently | Enforce matching charset and single decode rule |
| Multipart boundaries | Proxy inspects one part while origin parses another field | Size caps, aligned parsers, contract file scanning |
| JSON duplicate keys | WAF keeps first key, app keeps last key | Reject duplicates on sensitive fields where fitting |
| Nested objects/arrays | Shallow validation, deep binder mapping | JSON schema + field allowlist + authz |
| Compressed request bodies | Proxy skips decompressed inspection while origin processes it | Decompression/inspection policy and resource limits |
| Trailers/chunked bodies | Trailing metadata parsed differently | Strict parser, size caps, strip untrusted fields |
| Empty vs. absent bodies | Middleware/app choose different defaults | Explicit per-endpoint contracts |

**Duplicate JSON keys example:** if gateway and backend pick different values between two `"role"` or `"tenantId"` keys, risk emerges. Still, the **root fix** is never treating client fields as authorization truth. Rejecting duplicate keys adds defense in depth.

### Hop-by-Hop Headers

Certain HTTP/1.1 headers apply to **a single connection** rather than end-to-end semantics across hops, such as headers listed in `Connection`. Reverse proxies must handle them cleanly without forwarding connection-specific headers in ways that confuse the origin. HTTP/2 rules differ from HTTP/1.1. Prevent clients from abusing proxy differences to strip or preserve security headers.

**Verification principle:** determine the **final** method/path/headers reaching the handler, not just raw bytes sent to the edge.

## 10. Caching and Authorization: Two Views of One Request

A CDN/reverse-proxy cache decides which responses **can be reused**. If the cache key contains only `path` while the origin varies output by query, Host, locale, role, or cookies, risks include:

- **Cache poisoning:** an unintended response gets cached and served to others.
- **Cache deception or data exposure:** private responses are stored under keys accessible to other users.
- **Authorization bypass via cache:** origin authorization is skipped when the CDN serves a cache hit.
- **Content-type confusion:** proxy caches by path suffix while origin returns private dynamic data.

### Example Flawed Cache Key Logic

```text
Origin response:
    GET /api/profile
    depends on user session → per-user private data

Flawed cache config:
    key = method + path
    ignores cookie/authorization yet caches response

Potential outcome:
    A's response is stored; B receives A's response
```

**Never solve this by stuffing all credentials into cache keys**, as that risks secret storage, cache bloat, and key leaks. For private responses, apply **appropriate cache policies**, typically bypassing shared caches (e.g., `Cache-Control: private, no-store` where needed) and confirming CDN compliance.

### Discrepancies to Audit

- Does the CDN cache paths before or after normalization?
- Which query parameters enter cache keys versus get dropped?
- Does caching separate variants by `Accept-Language`, `Accept-Encoding`, `Origin`, or representation?
- Are `Vary` headers emitted accurately and honored by the CDN?
- Do cookies/`Authorization` alter cache eligibility?
- Are 3xx/4xx responses differing by Host/role cached too broadly?
- Can profiles, exports, downloads, or signed files land in shared caches?
- When proxies serve cache hits, do they intentionally **bypass** backend auth, and is the cached payload truly safe to share?

**Never assume** `Vary: Cookie` fits every app or CDNs obey `Cache-Control` automatically. Verify configs and live behavior via cross-user tests on synthetic data.

## 11. Designing Safe Dual-Observation Verification

To separate proxy from origin, external status codes alone fall short. Pair an **edge observation point** with an **application observation point** linked by correlation ID. Run all checks in **isolated staging** without returning sensitive data.

### Authorized Diagnostic Endpoint

You can build a **test-only** endpoint reachable strictly within staging networks using test identities:

```json
{
  "requestId": "test-req-001",
  "effectiveMethod": "GET",
  "routeTemplate": "/_diag/http-context",
  "effectiveScheme": "https",
  "effectivePublicHost": "api.staging.example.test",
  "actorClass": "test-user",
  "responseClass": "diagnostic"
}
```

**Never return** raw headers, session cookies, JWTs, `Authorization`, request bodies, tokens, sensitive IPs, or real user data. Diagnostic routes must never reach production or must stay locked by deployment policy; **never use diagnostic endpoints as a substitute for audit logging**.

### Edge-vs.-Origin Comparison Template

| Field | Edge Record | Origin Record | Expected |
|---|---|---|---|
| Correlation ID | Edge-generated protected ID | Same ID or mapped ID | Links identical request |
| Method | Effective method post-policy | Actual handler method | Consistent |
| Path | Canonical gateway route | Route template/controller | Identical permitted behavior |
| Authority/host | Validated public host | Public host from trusted proxy config | Unspoofable by client |
| Scheme | HTTPS at edge | Valid public scheme post-boundary | Unchanged by client headers |
| Actor/tenant | Authenticated principal scope | Principal/tenant used by backend | Consistent permissions |
| Body framing | One valid request | One valid request | Zero split/multiplied requests |
| Cache | Hit/miss + eligibility | Private/public response per policy | Zero cross-user leaks |

### Non-Desynchronizing Test Matrix

| Case | Valid Input / Condition | Expected |
|---|---|---|
| `HTTP-PROXY-01` | Standard GET route | Edge/origin agree on route and method |
| `HTTP-PROXY-02` | GET route with trailing slash (if in contract) | Uniformly canonicalized or rejected |
| `HTTP-PROXY-03` | Duplicate query key on harmless test endpoint | Rejected or handled per contract, zero tenant mismatch |
| `HTTP-PROXY-04` | Client sends spoofed `X-Forwarded-Host` in staging | Origin ignores it; no external redirect/host leak |
| `HTTP-PROXY-05` | Client sends untrusted `X-Forwarded-Proto` | Backend does not downgrade scheme or cookie flags |
| `HTTP-PROXY-06` | Method override header on test GET route | Ignored/rejected per contract; no unauthorized mutation |
| `HTTP-PROXY-07` | Duplicate non-sensitive JSON key on diagnostic endpoint | Clear parser policy; no actor/tenant overwrite |
| `HTTP-PROXY-08` | User A then B GET private fixture | B never receives A's data from shared cache |
| `HTTP-PROXY-09` | HTTP/2 edge → H1 origin with standard request | Method/route/authority/actor preserved |
| `HTTP-PROXY-10` | Encoded path variant strictly on diagnostic route | Uniformly rejected/normalized; never reaches privileged handler |

**Never put ambiguous CL/TE framing tests** into smoke suites. Evaluate framing via configs, parser hardening, and dedicated isolated tests managed by responsible owners.

### Stop Conditions

Halt testing immediately upon observing: another user's response, broken correlation IDs, persistent parser errors, requests slipping into unauthorized routes, rising `429/503`, unexpected proxy reloads, exceeded budgets, or signals of pooled-connection pollution. Coordinate with operations—**never increase request rates to probe further**.

## 12. Python Example: Comparing Trusted Host Values via a Diagnostic API

The script below is a **hypothetical test** against `/_diag/http-context` in staging **authorized by the system owner**. It sends zero malformed framing payloads and alters only one client-settable header to confirm the ingress overwrote or distrusted spoofed values.

```python
# tests/security/test_forwarded_header_boundary.py
import os
from urllib.parse import urlsplit

import requests

BASE = os.environ["DAST_STAGING_BASE_URL"].rstrip("/")
APPROVED_HOST = os.environ["DAST_APPROVED_HOST"]
EXPECTED_PUBLIC_HOST = os.environ["DAST_EXPECTED_PUBLIC_HOST"]
TOKEN = os.environ["DAST_DIAGNOSTIC_TEST_TOKEN"]

parts = urlsplit(BASE)
if parts.scheme != "https" or parts.hostname != APPROVED_HOST:
    raise RuntimeError("Only approved staging hosts permitted")

def read_context(extra_headers=None):
    headers = {
        "Accept": "application/json",
        "Authorization": "Bearer " + TOKEN
    }
    if extra_headers:
        headers.update(extra_headers)

    response = requests.get(
        BASE + "/_diag/http-context",
        headers=headers,
        timeout=5,
        allow_redirects=False
    )
    # Never log headers, tokens, or full responses.
    assert response.status_code == 200
    return response.json()

def test_client_forwarded_host_is_not_trusted():
    baseline = read_context()
    attempted_override = read_context({
        "X-Forwarded-Host": "untrusted.invalid"
    })

    assert baseline["effectivePublicHost"] == EXPECTED_PUBLIC_HOST
    assert attempted_override["effectivePublicHost"] == EXPECTED_PUBLIC_HOST
    assert attempted_override["routeTemplate"] == "/_diag/http-context"

def test_client_forwarded_proto_is_not_trusted():
    observed = read_context({"X-Forwarded-Proto": "http"})
    assert observed["effectiveScheme"] == "https"
```

**Important test limitations:**

- The script assumes ingress accepts the request after **stripping or overwriting** untrusted headers. If policy **rejects spoofed headers with 400**, that is also valid—adjust assertions to match the contract rather than filing false vulnerabilities.
- `effectivePublicHost` and `effectiveScheme` are **explicitly emitted by the test endpoint**, not built-in Spring fields. Verify those fields actually come from the values frameworks/controllers use to construct URLs.
- Use staging test-only tokens. Never dump tokens/raw responses into CI reports, HAR files, or tickets.
- This checks only one slice of the trust boundary. It **proves neither** safe HTTP framing nor leak-free caching.
- Some origins enforce prefixes or public schemes/hosts differing from the example; derive expectations from owner-verified configs.
- `requests` manages connections per library defaults; never use this test for desynchronization analysis.
- Access to diagnostic endpoints must be tightly restricted; never expose internal trust metadata publicly outside test needs.

### Checking Same-Origin Redirects

If the app generates password-reset links, login callbacks, or absolute redirects, write dedicated tests verifying backend-generated `Location` or URLs **use only allowlisted public origins**. Use synthetic accounts/fixtures without real reset tokens, and protect responses/reports.

## 13. Enforcing "Fail Closed" HTTP Parsing Controls

Three main options exist for ambiguous requests:

1. **Normalize under one shared contract**, only when both sender and receiver apply identical interpretations.
2. **Reject** whenever input violates protocol/contract (especially sensitive framing and authority fields).
3. **Never forward** partially parsed or conflicting requests to upstreams that may parse differently.

For parser risks, **rejecting ambiguities** is generally safer than trying to "repair" requests without knowing how the origin parses them.

### Layered Hardening Checklist

| Layer | Controls |
|---|---|
| Edge proxy | Strict HTTP parser, header/body caps, reject ambiguous framing, ignore spoofed client headers |
| Protocol translation | Audit H2/H3 ↔ H1 downgrades, authority, and body lengths; drop forbidden headers |
| Routing | Canonicalize/reject paths per contract prior to auth; avoid authorizing raw paths differently from handlers |
| Host handling | Allowlist public hosts, reject unknown virtual hosts, never build URLs from untrusted headers |
| Origin/container | Accept traffic only from trusted proxies, trust forwarded headers deliberately, block direct origin exposure |
| Application | Authz on real methods/resources/tenants, DTO validation, output encoding, parameter binding |
| Caching | Data-driven shared cache policy; never cache private responses; align keys |
| Observability | Trusted correlation IDs, log methods/route templates, never dump tokens/headers/raw bodies |
| Upgrades/patching | Keep proxies/servers/frameworks patched; track advisories and run regressions |

No single magic config fits all NGINX/Envoy/Apache/Tomcat/Spring versions. **Product, topology, enabled features, and versions** determine implementation. Whenever upgrading proxies/containers, re-run routing, header, and cache contract tests.

### Why Upgrading Proxies Alone Is Insufficient

Upgrades patch known parser bugs, yet do not fix:

- Gateways authorizing raw paths while backends route normalized paths.
- Spring trusting client-sent `X-Forwarded-Host`.
- Caches sharing private responses.
- APIs trusting `tenantId` from query strings.
- Spring handlers skipping object permissions on alternate routes.

Hardening therefore demands **config review + code review + runtime verification**.

## 14. SAST: Locating Trust Boundaries in Code

**Semgrep/CodeQL** can trace how apps extract request headers/paths/queries and use them. Still, most HTTP framing mismatches live in **proxy/connector behaviors and configurations**, rarely verifiable from Java source alone.

### Semgrep Rule: Flagging Forwarded Header Reads for Review

Example **heuristic** Java rule locating where code reads proxy-supplied headers directly:

```yaml
rules:
  - id: java-forwarded-header-trust-review
    languages: [java]
    severity: WARNING
    message: Review trust provenance of forwarded headers before use.
    metadata:
      category: security
      confidence: LOW
    patterns:
      - pattern-either:
          - pattern: $REQ.getHeader("X-Forwarded-Host")
          - pattern: $REQ.getHeader("X-Forwarded-Proto")
          - pattern: $REQ.getHeader("X-Forwarded-For")
          - pattern: $REQ.getHeader("Forwarded")
```

Illustrative command:

```bash
semgrep scan --config rules/forwarded-header-trust.yml .
```

**Reading results:**

- Calling `getHeader("X-Forwarded-Host")` **is not automatically a flaw**. A trusted proxy may already sanitize it, and code may only log safe metadata or perform diagnostic checks.
- The rule misses container abstractions, header maps, custom wrappers, and gateway configs; inspect further.
- Also look for `getRequestURL()`, redirect logic, absolute URL builders, client IP resolvers, and places reading `Host`/scheme for authz/rate limits/caching.
- Concluding risk requires confirming **clients can control values reaching sinks**, code trusts headers for sensitive decisions, and proxies fail to enforce boundaries.

### Minimal Rule Fixture

```java
class ForwardedHeaderExample {
    String candidate(jakarta.servlet.http.HttpServletRequest req) {
        // ruleid: java-forwarded-header-trust-review
        return req.getHeader("X-Forwarded-Host");
    }

    String safeConfigurationValue() {
        // ok: java-forwarded-header-trust-review
        return "api.staging.example.test";
    }
}
```

This is an **inventory** rule; matching `candidate` means **needs review**, not confirmed host injection. You can extend it with taint rules from header sources to redirect/email/rate-limit/authz sinks, provided sanitizers and trust models match live topology.

### SAST for URLs, Paths, and Queries

Items to inspect:

- `request.getRequestURI()`, `getServletPath()`, or proxy-forwarded paths.
- Custom `startsWith("/admin")` or `contains("public")` used for auth/routing.
- Repeated `URLDecoder.decode(...)` calls on request paths or queries.
- Custom parsers reading duplicate query keys differently from frameworks.
- Controllers taking `role` or `tenantId` from queries/headers as authorization.
- Code building absolute redirects/reset links from `Host`/`X-Forwarded-Host`.
- Spring `ForwardedHeaderFilter`, container remote-IP valves, or forwarded-header strategies.
- `X-HTTP-Method-Override`/method filters when gateways enforce method-based rules.

**Avoid jumping to conclusions:** calling `URLDecoder.decode` is not automatically dangerous. Inspect input formats, decode sites, contracts, and upstream proxy routing.

## 15. CodeQL: Linking Header Sources to Sensitive Decisions

CodeQL supports **source-to-sink dataflow** in Java/Kotlin or JavaScript/TypeScript across analyzable code. Conceptual model:

```text
SOURCES:
    request.getHeader("Host")
    request.getHeader("X-Forwarded-Host")
    request.getHeader("X-Forwarded-Proto")
    request.getHeader("X-Forwarded-For")
    request.getRequestURI() / query parameters

PROPAGATION:
    header helper -> request context -> URL builder
    route helper -> security matcher -> controller
    host/scheme -> notification template -> URL

SINKS:
    HTTP Location / absolute redirect
    reset-password or invitation link
    trusted client IP in ACL/rate limiter
    host-based tenant routing or object policy
    cache key / response variation
    raw path-based authorization decision

TRUST BARRIER:
    trusted ingress overwrites/rejects untrusted headers,
    public host allowlist,
    canonical route authorization at origin,
    explicit policy for duplicate/query/path variants
```

This is a **specification**, not a verbatim runnable QL query. Building real queries requires matching CodeQL API versions and framework models. Data flows from `getHeader` to `sendRedirect` suggest potential controllability, yet **gateway and app validation must still be checked**. Conversely, zero code findings never prove proxy framing is safe.

### Evaluating a Finding

1. Is the source a header/path **controllable by clients post-proxy**, or a trusted proxy-overwritten value?
2. How many hops exist? Which hop converts H2 to H1, changes schemes, or rewrites routes?
3. Does the sink actually govern permissions/redirects/caching, or merely telemetry?
4. Are host allowlists, canonical routes, and trusted tenant sources enforced?
5. Is the code path present in the running artifact, and under which roles is it reachable?
6. Can DAST verify it without sending dangerous requests?
7. Do origin parsers/normalizers vary by version/config from SAST assumptions?

**False positive:** rules treat headers as untrusted even though the edge reliably overwrites them and the origin blocks direct access, or sinks only log non-sensitive names. **False negative:** bugs sit inside proxy/CDN configs, reverse-proxy rewrites, caching, or unscanned services.

## 16. DAST with OWASP ZAP: Verifying Semantics Without Attacking Shared Streams

**OWASP ZAP** proxies traffic, inspects raw HTTP messages, imports API specs, and runs passive/scoped active checks. Never turn generic ZAP active scans into desynchronization probes against shared production infrastructure.

### Permitted Staging Workflow

1. **Confirm topology:** public endpoints, proxies/gateways, origins, per-hop protocols, direct-origin exposure, auth/cache policies.
2. **Prepare accounts/fixtures:** user A/B sharing roles across different owners; least-privilege staging tokens; test-only diagnostic endpoints.
3. **Restrict scope:** strictly approved staging hosts/API origins, diagnostic routes, and read actions. Exclude external redirects, payments, logouts, and dangerous mutations.
4. **Capture baseline:** observe normal GET requests in ZAP; record correlation IDs and expected routes.
5. **Verify URL/header contracts:** vary one non-destructive dimension at a time—trailing slashes, duplicate query keys on test endpoints, spoofed forwarded headers to diagnostic routes.
6. **Compare two views:** edge logs/configs + origin effective method/route/public host, not HTTP status alone.
7. **Cache tests:** user A/B fetch synthetic private resources; verify shared caches never reuse private data without saving real data in reports.
8. **Triage findings:** inspect Spring code and owner configs to confirm trust boundaries, checking false positives/negatives.
9. **Stop on anomalies:** correlation mismatches, timeouts, 429/503, out-of-scope redirects, unusual parser errors—never accelerate scans.
10. **Minimize report data:** log rule ID, method, route template, status, correlation ID; redact headers, cookies, tokens, and sensitive bodies.

### Passive vs. Active

**Passive scans** inspect observed traffic. **Active scans** send mutated requests that can trigger side effects. Never assume add-ons or policies understand topology, connection reuse, or cross-user impact. Testing framing/desync demands **dedicated isolated lab workflows**; a clean ZAP scan does not rule out framing risks.

### Verification Signals Without Stream Exploits

- Backend redirects to unexpected hosts when clients send spoofed forwarded headers.
- Proxy and origin log different routes for the exact same test request.
- Admin handlers execute on requests classified as public by the gateway.
- Buyer A's private response appears when Buyer B fetches the same cache key.
- Duplicate query parameters produce divergent policy/handler decisions.
- Requests pass the gateway yet origin returns unauthorized tenant data.
- Parser error or connection reset metrics spike after proxy changes, prompting config investigation (never assuming live exploitation).

Every signal is valid only with clear **fixtures, expected behavior, correlation, and artifact versions**.

## 17. Triage: Distinguishing Valid Differences, Misconfigurations, and Vulnerabilities

| Observation | Initial Interpretation | Next Step |
|---|---|---|
| Proxy returns 400 on ambiguous path | Likely proper strict rejection | Check contract; do not file vuln |
| Backend returns 404 on odd URL | Proves neither bypass nor safety | Confirm live routes and normalization |
| Client spoofs `X-Forwarded-Host`, redirect stays on trusted host | Positive evidence for tested case | Verify ingress overwrite and no direct origin access |
| Spoofed header changes reset-link host | Host/header poisoning risk | Inspect source/sink, permissions, and reachability |
| Proxy routes public yet origin runs private handler | Boundary violation if verified | Audit canonicalization policy and backend auth |
| Buyer B receives A's private response via cache | Proven cache isolation flaw | Fix cache eligibility/keys; run cross-user regressions |
| Duplicate query triggers different tenant decisions | Parameter pollution suspect | Enforce consistent reject/canonical handling, server authz |
| HTTP/2 frontend works smoothly | Does not prove safe H2→H1 downgrade | Review per-hop topology/parser configs |
| ZAP reports zero request smuggling | Insufficient safety proof | Assess static/configs and isolated labs if needed |
| Semgrep flags `getHeader` yet app distrusts it | Possible heuristic false positive | Inspect code/config and record evidence |
| Scanner misses origin due to auth/scope failure | `SCAN_INCOMPLETE` | Fix setup rather than declaring clean |

### Finding Statuses

- **Confirmed:** proven discrepancy **violating policy** or enabling unauthorized behavior in permitted environments.
- **Needs verification:** lacks dual observations, unclear trust boundary, or relies solely on alert/HTTP errors.
- **False positive:** rule misread source/sink, or inputs are reliably rejected/overwritten and verified in scope.
- **Conditionally unreachable:** risky branch exists in config/source yet inactive under inspected artifact/feature flags; monitor changes.
- **Mitigated:** compensating controls (WAF, IP ACLs, CSP/cache rules) reduce exposure while underlying parser/routing remains unpatched.
- **Fixed:** parser/config/code patched, right artifact deployed, regression tests pass.
- **Accepted risk:** time-bound owner sign-off per policy documenting scope, mitigations, and expiration.

For request desynchronization, **never mark Confirmed solely from a request timeout**. Timeouts stem from upstreams, networks, scanners, WAFs, or app bugs. Use owner-approved isolated lab verification.

## 18. Post-Fix Regression Verification

### Every Fix Requires Expected Invariants

| Change | Recommended Regression Test |
|---|---|
| Fix proxy rewrite | Raw paths and canonical routes both reach the right handler or reject |
| Enable strict parsing | Invalid headers/framing rejected uniformly per policy |
| Upgrade HTTP/2 downgrade proxy | Standard requests preserve method/path/authority/body and actor |
| Fix forwarded headers | Client-spoofed headers never alter public host/scheme or rate-limit identity |
| Fix absolute URL generation | Redirect/reset links always use allowlisted public origins |
| Fix query parsing | Duplicate keys rejected/handled consistently; tenant scoping enforced server-side |
| Fix method override | Effective method undergoes identical auth policy |
| Fix cache config | User A/B never share private responses |
| Block direct origin | Origin accepts traffic strictly from authorized hops |
| Add Spring authz | Backend enforces object/tenant permissions even if edge routing changes |

### Pass/Fail Criteria Require Two Layers

**Behavioral:** HTTP status, `Location`, cache headers, response fields, effective handler, and security decisions.

**Operational:** proxy/origin correlation, safe error logs, zero unexpected connection resets, zero unplanned side effects, intact fixtures. For caching, separate **hits** from **misses** where needed to verify the right layer served it rather than guessing from latency.

### Test Limitations

- Checking forwarded headers does not prove framing parsers are safe.
- Passing one URL normalization check does not cover all encodings/charsets.
- Zero SAST findings never proves proxy/CDN configs are right.
- An edge `403` is insufficient if the origin mutated state beforehand or caches still serve private data.
- New proxy versions can shift behavior across locations/upstreams; sample across topology/routes.

## 19. Integrating into CI/CD and Operations

```mermaid
flowchart LR
    A["PR: changes app/proxy/gateway config"] --> B["Config lint + Semgrep/CodeQL"]
    B --> C["Unit tests: URL/headers + authorization"]
    C --> D["Build + deploy isolated staging"]
    D --> E["Diagnostic endpoint + API journeys"]
    E --> F["ZAP passive + safe DAST checks"]
    F --> G["Compare edge/origin + cache/tenant assertions"]
    G --> H{"Quality gate passed?"}
    H -->|No| I["Fix config/code, triage, retest"]
    I --> B
    H -->|Yes| J["Controlled promote/rollout"]
```

### Review and Build Layers

- Inspect diffs across proxies/routers, TLS termination, protocol versions, H2/H1, header forwarding, path rewrites, and cache configs.
- Check settings altering default parser strictness or header size limits.
- Run Semgrep/CodeQL for code trusting `X-Forwarded-*`, raw path checks, method overrides, absolute URLs, client IPs, and cross-tenant policies.
- Maintain an up-to-date **topology and trusted-hops inventory**; revisit every assumption when swapping cloud LBs or CDNs.
- Track component security advisories and version management rather than taking one-time config snapshots.

### Staging Layer

- Deploy the exact release pair of proxy + origin + framework/container.
- Run diagnostic endpoints in isolated namespaces alongside normal requests and non-destructive URL/header variants.
- Compare edge authorization against backend object authorization.
- Test cross-user caching with synthetic fixtures.
- Exclude deep CL/TE/request desync probes from smoke suites and production.
- Confirm reports omit raw `Authorization`, cookies, PII, and full internal headers.

### Suggested Quality Gates

| Scenario | Status and Action |
|---|---|
| Proxy and origin route same request into conflicting policies | **FAIL**, investigate rewrites/canonicalization |
| Client alters redirect/reset-link host via untrusted forwarded header | **FAIL**, fix trust boundary |
| Cache returns User A's private data to User B | **FAIL**, fix cache policy |
| Backend skips object authz by trusting gateway | **FAIL**, enforce origin permissions |
| Invalid headers/paths rejected consistently | **PASS** for contracted cases |
| ZAP sees only 401/404 due to broken auth/fixtures | **SCAN_INCOMPLETE**, never claim safe |
| Semgrep heuristic matches yet edge overwrites reliably | **NEEDS_REVIEW/FP** backed by evidence |
| Unknown live protocols between hops | **COVERAGE_GAP**, gather topology evidence |
| Scanner/tool/config test fails | **SCAN_FAILED**, never return 0 findings |
| Proxy upgraded without re-running key checks | **BLOCKED** by policy prior to promotion |

### Meaningful Metrics

- Percentage of **critical route/host/protocol hops** backed by contracts and tests.
- Count of edge–origin disagreements across methods, canonical routes, authorities, and tenants.
- Pass rate for forwarded-header and cross-user cache tests.
- Deployments changing proxies/containers without updating risk assessments.
- Scanner health, coverage gaps, and verified findings.
- Remediation time for configs causing bypasses or data leaks.
- Rate of triaged SAST false positives on forwarded-header rules.

**Never treat high request counts or 0 ZAP alerts as guarantees:** bugs can hide in protocol rewrite hops or cache layers absent from scan paths.

## 20. Lab Exercise: Verifying Edge–Origin Alignment in Staging

**Context:** An illustrative Spring Boot service defines:

- Public host `api.staging.example.test` behind a reverse proxy.
- Internal backend accessible only to the trusted proxy.
- Public `GET /public/catalog`.
- `GET /api/orders/{id}` requiring matching tenant buyer owner.
- `GET /_diag/http-context` as a test-only diagnostic endpoint.
- `GET /api/profile` returning per-user synthetic data, **never cached in shared layers**.
- Buyers A and B in the same tenant, each owning one synthetic order.

Parameters are **exercise samples**; never target production hosts or real users.

### Task 1 — Diagram Topology and Policies

Map HTTP versions per hop, TLS termination, location rewrites, where auth runs, and where caching applies. Note whether origin is directly reachable, which forwarded headers are trusted, and which hop overwrites them. Never guess solely from the UI.

### Task 2 — Build a Route and Path Matrix

| Case | Request | Expected |
|---|---|---|
| `EDGE-01` | GET `/public/catalog` | Public handler |
| `EDGE-02` | GET `/api/orders/O-A1` as Buyer A | ALLOW per owner/tenant |
| `EDGE-03` | GET same ID as Buyer B | DENY, zero field leaks |
| `EDGE-04` | GET diagnostic route with trailing slash | Normalize/reject per contract |
| `EDGE-05` | GET test route with encoded path variant | Uniformly normalize/reject |
| `EDGE-06` | GET diagnostic endpoint with duplicate query key | Uniformly reject/handle |
| `EDGE-07` | GET diagnostic with untrusted `X-Forwarded-Host` | Effective public host unchanged |
| `EDGE-08` | GET diagnostic with untrusted `X-Forwarded-Proto` | Scheme not downgraded |
| `EDGE-09` | GET private profile A then B via proxy | Cache never serves A's data to B |
| `EDGE-10` | Standard GET via H2 edge → H1 origin | Method/route/authority intact |

Path-variant probes require **explicit owner authorization** on the diagnostic endpoint; never use them to reach out-of-scope admin routes.

### Task 3 — Run the In-Memory Comparison

Execute `proxy_allows_without_normalization` and `origin_route_after_normalization` from Section 5 to illustrate **divergent views**. Accurate conclusion: "this model creates divergence if policy checks raw paths"; **never** claim a live proxy is bypassable without observing live behavior.

### Task 4 — Test Forwarded Headers in Staging

Query `/_diag/http-context` using test identities and the Section 12 script. Verify expected public host/scheme. If ingress rejects spoofed headers, treat that as valid per policy. If the app alters redirect targets, triage sources, sinks, and header trust without publishing raw secret-bearing responses.

### Task 5 — Test Caching and Ownership

Seed User A/B with distinct synthetic profiles. Request the exact `/api/profile` path through the shared proxy, comparing bodies and cache headers. If B receives A's payload, capture evidence and stop testing. For `/api/orders/{id}`, confirm A reads A before testing B reading A.

### Task 6 — Review SAST and Configs

Run the Semgrep forwarded-header review rule, inspect Spring URL builders and authz logic. If using CodeQL, describe header→redirect and route→policy flows while noting dataflow misses proxy framing bugs. Review owner-supplied WAF/gateway/container configs within scope; avoid opening files outside your assigned workspace scope.

### Task 7 — Write the Assessment Record

```yaml
finding_id: HTTP-EDGE-ORIGIN-001
module: DEVSECOPS_SAST_DAST
environment: staging
artifact: "proxy version + app commit/digest under verification"
request_class: "safe diagnostic GET"
edge:
  observed_route: NEEDS_VERIFICATION
  authority_policy: NEEDS_VERIFICATION
origin:
  handler: NEEDS_VERIFICATION
  public_host: NEEDS_VERIFICATION
expected: "edge/origin consistent; untrusted headers ignored or rejected"
actual: NEEDS_VERIFICATION
security_impact: "populate only with verified evidence"
status: NEEDS_VERIFICATION
evidence: "correlation ID, status, sanitized metadata"
owner: api-platform-team
```

This template **is not a real finding yet**. Update status only after executing against the right artifact with matching expected/actual evidence.

### Self-Check Questions

1. **Both proxy and origin returning 200 proves identical request meaning?** No. Verify handler, authority, actor, route, and returned data.
2. **Client-side HTTP/2 automatically eliminates all CL/TE risks?** No. Downstream downgrades to HTTP/1.1 still need inspection.
3. **Why avoid request desync probes on shared production?** They can corrupt other users' requests/responses over reused upstream connections.
4. **Is a proxy returning 400 on an encoded path a bug?** Not by default; it may be strict policy rejection.
5. **Is `X-Forwarded-Host` automatically trustworthy because the proxy supports it?** No. Requires ingress overwrite/stripping and trusted-hop boundaries.
6. **Can `X-Forwarded-For` serve directly as an IP ACL?** No. Requires verified trust chains and proper IP extraction rules.
7. **What risk arises from duplicate query keys?** Layers may pick first/last/multi-value differently, splitting policy from handler behavior.
8. **Does BOLA relate to proxy parsing?** Route mismatches can trigger or mask it, yet backends still require object-level authorization.
9. **What happens if a CDN caches private responses under path-only keys?** Other users receive prior users' payloads or poisoned responses.
10. **If Java SAST reports clean, is proxy framing guaranteed safe?** No. Bugs may reside in proxy/CDN configs.
11. **Does one ZAP timeout confirm request smuggling?** No. Many causes exist; isolated lab assessment is required.
12. **Why record edge/origin correlation IDs?** To verify how each layer processed the exact same request and prevent mismatched comparisons.
13. **Normalize or reject ambiguous paths/headers?** Per contract and protocol specs; rejecting is typically safer unless both layers guarantee identical parsing.
14. **Does upgrading the proxy eliminate all risks?** No, if forwarded-header trust, caching, or backend authorization remain flawed.

## 21. Checklist Before Concluding HTTP Edge–Origin Risks

- [ ] Documented per-hop topology: protocols, TLS termination, routing, auth, caching, and origin access.
- [ ] Identified which hops run HTTP/1.1, HTTP/2, or downgrades, plus proxy/container versions.
- [ ] Enforced strict parsing/rejection for ambiguous header/body framing.
- [ ] Avoided sending request smuggling/desync payloads to shared systems.
- [ ] Defined clear contracts for canonical paths, percent-decoding, dot segments, and prefix rewrites.
- [ ] Kept edge policies and origin handlers **consistent** on critical routes/methods.
- [ ] Avoided trusting raw paths, Hosts, queries, or client-supplied tenants as sole auth truth.
- [ ] Defined contracts for duplicate queries, method overrides, and content-type/JSON parser quirks.
- [ ] Stripped/overwrote forwarded headers at trusted edges; blocked untrusted direct origin access.
- [ ] Derived public hosts/schemes in redirects and reset links strictly from trusted allowlists/configs.
- [ ] Prevented caches from serving private responses across users/tenants; verified keys/eligibility.
- [ ] Maintained edge and origin observability via correlation IDs without logging tokens/cookies/raw bodies.
- [ ] Executed tests in isolated staging with synthetic accounts, request budgets, and stop conditions.
- [ ] Used Semgrep/CodeQL to find app source→sink paths; audited proxy configs separately.
- [ ] Verified DAST/ZAP reached endpoints with right auth/fixtures; never equated 0 alerts with proof.
- [ ] Classified False Positive, Needs Verification, Confirmed, Fixed, and Scan Incomplete by evidence.
- [ ] Enforced CI/CD gates for routing, forwarded-header trust, cache isolation, scanner health, and regressions.
- [ ] Re-verified core invariants on the exact artifact after proxy or framework upgrades.

**Conclusion:** Risks caused by divergent HTTP interpretations between proxies and servers stem from **inconsistencies across trust layers**. They span message framing, H2→H1 downgrades, Host/Forwarded headers, URL normalization, query parameters, and cache policies. Reducing risk requires **unifying request semantics or rejecting ambiguity**, barring clients from declaring trusted sources, and enforcing backend authorization on real objects. **Semgrep/CodeQL** expose code trusting unsafe headers/paths; **ZAP and controlled DAST** verify edge–origin alignment; and **CI/CD** prevents proxy, container, or cache changes from breaking verified invariants.
