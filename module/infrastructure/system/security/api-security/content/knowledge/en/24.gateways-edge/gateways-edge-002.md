# WAF, bot control, and request size limits

The API Gateway and edge form the first layer that sees Internet traffic. This layer can block clearly malicious requests, mitigate automated bots, cap request sizes, and protect the application from bursts before requests consume backend resources. However, an out-of-the-box WAF or a body limit set solely at the gateway is insufficient to protect APIs if policies do not understand endpoints, if paths exist to bypass the edge, or if the application parses requests differently from how the WAF analyzed them.

In the `SECURITY_API_SECURITY` module, API security is designed around individual endpoints, data objects, and business flows. Therefore, WAF, bot control, and request size limits must be built on the API contract, operation sensitivity, and processing cost. The edge reduces the attack surface and filters early; the service must still authenticate, authorize, validate data, and enforce business invariants.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the role and limitations of a Web Application Firewall (WAF) in API architecture.
- Design WAF rules tailored by route, method, content type, and API schema.
- Use managed rules and the OWASP Core Rule Set with controlled false positives.
- Distinguish malicious bot automation, anomalous traffic, and legitimate users exhibiting unusual behavior.
- Combine rate limits, bot signals, challenges, and identity-aware controls.
- Configure limits on request lines, headers, bodies, multipart uploads, decompression, and read durations.
- Synchronize request size limits across CDN, gateway, reverse proxy, and application layers.
- Identify parser differentials, request smuggling, and edge-bypass paths.
- Safely test, monitor, and operate WAF, bot, and size-limit policies.

## 1. WAF and edge security in API architecture

### 1.1. What is a WAF?

A Web Application Firewall (WAF) inspects HTTP requests/responses and applies rules to detect or block certain web attack patterns. Depending on the product and configuration, a WAF can inspect:

- Method, path, query string, and HTTP version.
- Headers, cookies, and specific request attributes.
- Content-Type, body, and supported payload structures.
- Common patterns of SQL injection, cross-site scripting, path traversal, or protocol abuse.
- IP/network reputation, request rates, bot signals, and session behavior.
- Portions of the schema/API contract such as valid methods, paths, fields, or content types.

A WAF is typically deployed at the CDN, edge proxy, load balancer, or API Gateway. It can block requests before they reach the application, saving CPU, connection pools, database capacity, and downstream costs.

### 1.2. A WAF does not replace in-service security

A WAF does not fully understand the business permissions of each user and object. A request can pass through the WAF and still constitute BOLA, BFLA, or business-flow abuse. For example:

- A user calls `GET /orders/123` with completely valid syntax, yet does not own order 123.
- A client is permitted to call `POST /refunds`, yet requests a refund exceeding the amount paid.
- An attacker automates thousands of coupon claims using payloads containing no malicious syntax patterns.
- A valid API key is used from a botnet to exhaust quota.

A WAF cannot replace:

- Authentication and token/session validation.
- Function-, object-, and property-level authorization.
- Server-side schema and business-rule validation.
- Idempotency, transactions, concurrency control, and business quotas.
- SSRF destination validation in outbound HTTP clients.
- Output filtering and sensitive data protection.

Treat the WAF as an additional defensive layer, not the final authority on what a user is allowed to do.

### 1.3. Placement of WAF and edge controls

```mermaid
flowchart LR
    C[Browser / Mobile / Partner] --> D[CDN and DDoS Protection]
    D --> W[WAF and Bot Management]
    W --> G[API Gateway: Route, Authn, Rate Limit]
    G --> S[Application: Authz, Validation, Business Rules]
    S --> Q[Database / Queue / External Services]
```

Each layer has distinct responsibilities:

| Layer | Typical responsibility | Example controls |
|---|---|---|
| CDN/network edge | Absorb volumetric traffic and reduce unnecessary load | DDoS protection, risk-based geo/network policies, caching |
| WAF | Analyze HTTP traffic and block attack patterns | Managed rules, protocol validation, API schema rules |
| Bot management | Assess automation likelihood and behavior | Reputation, velocity, challenges, session signals |
| API Gateway | Route traffic and enforce per-client/route policies | Authentication integration, rate limits, quotas, request size |
| Application | Decide permissions and business validity | BOLA/BFLA checks, schema validation, state transitions |
| Data/downstream | Protect integrity and capacity | Constraints, transactions, queue limits, timeouts |

Not every system needs a standalone WAF product. A CDN, ingress, or gateway may provide part of this functionality. What matters is knowing which policy runs where, who owns it, and whether traffic can bypass that layer.

## 2. Building WAF policies from the API contract

### 2.1. Start from routes and operations

Do not apply identical rules across all endpoints. Each operation has different valid methods, content types, payload sizes, and behavior.

Examples:

| Endpoint | Common valid request | Risks to watch |
|---|---|---|
| `GET /catalog` | Short query, no body | Scraping, bursts, query abuse |
| `POST /auth/login` | Small JSON with username/password | Credential stuffing, enumeration, bots |
| `POST /files` | Multipart with specific file limits | Oversized files, spoofed content, archive bombs |
| `POST /reports/export` | Small filter JSON, resource-heavy execution | Expensive queries, concurrency, and quotas |
| `PATCH /accounts/{id}` | JSON with an allowed field set | Mass assignment, injection, property abuse |
| `POST /webhooks/provider` | Payload matching provider schema | Signature validation, replay, body size |

For each route, determine:

1. Allowed methods and methods to reject.
2. Supported Content-Types and content encodings.
3. Request line, header, body, and per-file size limits.
4. Schema, fields, data types, and maximum depth if supported by the WAF.
5. Sensitivity and backend cost of the operation.
6. Client types: browser, mobile, partner, webhook, or internal workload.
7. Rate/bot policies and how false positives are handled.

### 2.2. Positive security model vs. negative security model

A **negative security model** looks for patterns considered bad, such as strings resembling SQL injection or scripts. Managed WAF rules rely heavily on heuristics of this type. Its advantage is fast deployment and broad coverage of known patterns; its drawback is false positives and inability to understand all business semantics.

A **positive security model** defines what is allowed: valid methods, paths, content types, fields, sizes, formats, and schemas. For example, a JSON endpoint accepts only `application/json`, up to 64 KB, containing `name`, `email`, and `message`, rejecting unexpected fields outside the contract.

The two models should complement each other. Managed rules detect common attack patterns; positive rules constrain requests to the API contract. A seemingly suspicious string in a search field may be valid input, whereas a request with an unexpected method or oversized body can still be rejected per contract.

### 2.3. Using OpenAPI/schemas to generate policies

If an API has a maintained OpenAPI contract, it can serve as input to validate:

- Whether the route and HTTP method are defined.
- Whether the request Content-Type matches.
- Required fields, data types, enums, and string/array bounds.
- Payload size or item-count caps derivable from the schema.
- Response contracts and published headers.

A WAF may not support full OpenAPI specifications or may support only a subset. Do not assume WAF schema validation equals in-application validation. Keep server-side validation as the final source of truth and monitor drift between the runtime schema and what is deployed at the edge.

### 2.4. Methods, paths, and content types

Allow only the methods a route requires. For example, an order creation endpoint might accept `POST`; do not automatically enable `PUT`, `DELETE`, `TRACE`, or extended methods. If `OPTIONS` is needed for CORS preflight, handle it under a dedicated CORS policy.

Restrict Content-Type per route. A JSON endpoint should not accept `text/plain`, XML, or multipart unless there is a valid use case. Upload endpoints must define accepted media types and still verify actual content inside the application, because client-declared headers can be spoofed.

Do not rely solely on file extensions or `Content-Type` to judge file safety. Verify signatures/magic bytes, extract archives safely, run antivirus/sandboxing when appropriate, and store files outside the web root or in object storage with isolated policies.

## 3. Managed rules and the OWASP Core Rule Set

### 3.1. Managed WAF rules

Managed rule groups typically provide vendor-updated rulesets to detect common patterns such as:

- SQL injection and XSS.
- Local/remote file inclusion or path traversal.
- Protocol anomalies and malformed requests.
- Known exploit patterns for specific frameworks or platforms.
- Bad bot/reputation signals depending on the product.

Their advantage is reducing rule-authoring effort and receiving updates as threat patterns evolve. Their disadvantage is that rules can block legitimate requests, depend on how the WAF parses requests, and may lack awareness of API business semantics.

### 3.2. OWASP Core Rule Set (CRS)

The OWASP Core Rule Set is a widely used ruleset compatible with WAFs such as ModSecurity. CRS helps detect many common web attacks, though it requires tuning to the specific application and ruleset version.

Never enable block mode in production without observing false positives first. A safe rollout process typically includes:

1. Select the CRS version and record the active configuration.
2. Run in detection/logging mode or an appropriate observation mode to collect matches.
3. Analyze matched rule IDs, routes, fields, and legitimate requests triggered.
4. Apply narrow exclusions scoped to the exact route, parameter, and rule.
5. Run regression tests and verify exceptions are not overly broad.
6. Transition to blocking mode in phases or per route group.
7. Monitor block rates, false positives, and behavioral changes after rule updates.

### 3.3. Controlled false-positive tuning

When legitimate requests are blocked by the WAF, do not hastily disable an entire rule group or allowlist whole IP ranges. First determine:

- Which rule ID matched and which data triggered it.
- Which route/method is affected.
- Whether that field genuinely needs to accept such content.
- Whether the client contract can be adjusted or input properly encoded.
- If an exclusion is needed, whether it can be scoped to a single parameter, route, and rule ID.

For example, a `search` field may require special characters for querying. The exclusion should apply strictly to that field and route rather than disabling SQLi inspection for all requests. Record the rationale, owner, review date, and reproducible test for every exclusion.

### 3.4. Virtual patching

A WAF can temporarily block a known exploit pattern while the application team prepares a patch. This is virtual patching. It reduces exposure, but it does not fix the underlying code bug and does not guarantee all payload variants are blocked.

For virtual patching:

- Identify the specific CVE/bug, route, and exploitation conditions.
- Craft a narrow rule and test both valid payloads and bypass variants.
- Monitor block events and user errors.
- Record a deadline to remove the rule once the application is patched and tested.
- Never treat a WAF rule as a reason to delay code or dependency patching.

## 4. API-aware WAF and protocol validation

### 4.1. HTTP protocol checks

The edge can reject requests exhibiting:

- Invalid methods or methods unsupported by the route.
- Overly long or malformed request targets.
- Invalid header names/values or ambiguous duplicate headers.
- Malformed `Content-Length` or conflicts with `Transfer-Encoding`.
- Unsupported `Content-Type`/`Content-Encoding`.
- Truncated, oversized, or improperly framed bodies.

Parsers in the WAF, proxy, and application must interpret request framing consistently. Discrepancies in handling `Content-Length`, `Transfer-Encoding`, duplicate headers, or HTTP/2-to-HTTP/1 translation can lead to request smuggling or request desynchronization.

### 4.2. Request smuggling and parser differentials

Request smuggling occurs when front-end and back-end components disagree on request boundaries—for example, when one layer prioritizes `Content-Length` while another prioritizes `Transfer-Encoding`, or when layers handle duplicate headers differently.

Mitigations:

- Run up-to-date gateway/proxy/server versions with hardened protocol settings.
- Reject requests with ambiguous framing, duplicate/conflicting length headers, or anomalous syntax.
- Normalize requests at the proxy and never forward untrusted framing verbatim.
- Align HTTP/2, HTTP/1.1, and upstream protocol behavior.
- Block direct backend access that bypasses edge parsers.
- Test using safe tools and scenarios in controlled staging environments.

Never try to handle ambiguous request framing by guessing the client's intent. Rejecting the request is the safer option.

### 4.3. Header and cookie policies

The WAF can cap header count, total header bytes, cookie sizes, and allowed header names. Avoid setting limits so low that valid OAuth/JWT tokens or cookies are truncated; simultaneously, never allow unbounded headers that exhaust memory.

Do not trust `X-Forwarded-For`, `Forwarded`, `X-Original-URL`, or routing headers when they arrive directly from clients. The edge must strip or overwrite forwarding headers according to the trusted proxy chain. If the backend trusts client-supplied headers, attackers can bypass IP or route policies.

## 5. Bot control and automation defense

### 5.1. Bots are not always malicious

A bot is an automated client. Legitimate bots include search crawlers, monitoring agents, webhook senders, and integration partners. Malicious bots may be used for:

- Credential stuffing and password spraying.
- Data scraping or inventory harvesting.
- Seat/ticket hoarding, coupon claiming, or bulk account creation.
- Form, OTP, comment, or review spam.
- Endpoint enumeration, payload fuzzing, or discovering unpublished APIs.
- Generating requests that consume CPU, database capacity, or third-party costs.

Policies must classify bots by identity, purpose, and access rights. Do not block all automation simply because a `User-Agent` does not look like a browser.

### 5.2. Combining multiple signals

Bot detection should combine multiple signal categories:

| Category | Signals | Limitations |
|---|---|---|
| Network | IP reputation, ASN, proxy/VPN, datacenter origin | NAT, mobile carriers, and corporate VPNs share IPs |
| Request behavior | Velocity, bursts, cadence, endpoint sequence, error ratio | Legitimate users may retry or act rapidly |
| Session/account | Account age, login history, verification state, session consistency | Real accounts can be compromised or automated |
| Client/browser | Header consistency, cookies, JavaScript/browser signals | Can be emulated; not proof of identity |
| Device | Device and session consistency | Privacy risks and false positives |
| Business outcome | Claim, checkout, cancel, refund, and failed login rates | Requires baselines and business context |
| Identity | API client ID, mTLS identity, signed tokens, partner registration | Valid credentials can still be abused or stolen |

Do not rely solely on `User-Agent`, `Referer`, or a single IP. For partner APIs, client identities authenticated with OAuth client credentials, mTLS, or equivalent mechanisms carry far greater assurance than self-declared headers.

### 5.3. Progressive friction

Apply escalating friction commensurate with risk:

1. **Low risk:** allow requests under normal quotas.
2. **Elevated risk:** throttle velocity, apply concurrency limits, or require login.
3. **Medium risk:** require a challenge such as CAPTCHA or additional verification.
4. **High risk:** pause sensitive operations, require step-up authentication, or trigger review.
5. **Confirmed abuse:** revoke credentials/sessions or block under incident response procedures.

Challenges must be bound to the session/request context, time-limited, and verified server-side. Never accept a client-supplied flag like `captchaPassed=true`. CAPTCHAs raise automation costs but can be solved via external solver services, real browsers, or human labor; they do not replace authentication, authorization, and quotas.

### 5.4. Classifying and allowing legitimate bots

Legitimate bots should have distinct identities or verification methods:

- Partners use client credentials or mTLS identities.
- Webhooks verify signatures, timestamps, and event IDs.
- Monitoring agents use narrow-scoped credentials and dedicated routes.
- Search crawlers are permitted only on public content under explicit policy.

Do not allowlist bots by `User-Agent` alone, as it is trivially spoofed. If using IP allowlists, verify official IP sources, update them when providers change, and still enforce appropriate authentication.

### 5.5. Fairness and false positives

Many users share IPs via NAT, mobile networks, universities, or corporate networks. A single user may also rotate IPs frequently or use a VPN. Consequently, blocking entire IPs can heavily impact legitimate users.

Measure:

- Challenge issuance and challenge completion rates.
- Share of blocks confirmed as malicious bots.
- Complaints or support tickets caused by false-positive blocks.
- Variance across client types, network regions, and endpoints.
- Policy impact on conversion and business completion.

Collect device/browser signals only to the extent necessary, with a clear purpose, access controls, and retention limits.

## 6. Per-route rate limiting and bot control

Bot control and rate limiting complement each other but are not identical. Rate limiting caps request counts or costs over a window; bot control evaluates automation probability and selects an appropriate response.

Example policies:

| Route | Suggested policy | Rationale |
|---|---|---|
| `POST /auth/login` | Limit by account, source network, and client; detect credential stuffing; risk-based challenges | Protects accounts and authentication capacity |
| `POST /auth/otp` | Cooldown per destination/account, network, and global provider budget | Prevents spam and SMS costs |
| `GET /catalog` | Edge caching, per-client/network rate limits, and scrape detection | Protects public data and backend |
| `POST /events/{id}/reserve` | Authenticated identity, per-account quota, concurrency, and event capacity | Prevents automated hoarding |
| `POST /reports/export` | Tenant quotas, cost units, concurrent job limits | Protects database and workers |
| `POST /webhooks/{provider}` | Provider identity/signature, replay protection, bounded retries | Permits controlled legitimate automation |

Do not apply a uniform threshold like 100 requests/minute across all routes. One export request can cost as much as thousands of cached reads; a single OTP send incurs real cost even on one request.

## 7. Request size limits: multi-layer enforcement

### 7.1. Why size limits matter

Oversized requests can exhaust memory, disk, connections, parser CPU, or queue capacity. Attackers may send:

- Bodies larger than the application expects.
- Extremely long headers/cookies or excessive header counts.
- Deeply nested JSON, huge arrays, or abnormally long strings.
- Multipart payloads with many small files or fields creating high overhead.
- Small compressed archives that expand into massive payloads.
- Long-running, trickle-fed, or unterminated chunked bodies.
- GraphQL queries/batches containing excessive operations.

Do not configure only `max body size`. Limit request lines, header counts/bytes, body bytes, file bytes, part counts, field counts, nesting depth, read durations, and concurrency.

### 7.2. Distinguishing limit types

| Limit | Scope | Illustrative policy example |
|---|---|---|
| Request line/target | Method, path, and query string | Cap at a few KB per contract |
| Header | Total bytes, header count, individual headers, and cookies | Cap total headers and cookies |
| Body | Total request payload | JSON API capped at 64 KB or 256 KB per endpoint |
| File | Individual file size | Image upload capped at 10 MB/file |
| Multipart | Total body, part count, and field count | Maximum 5 files and 20 fields |
| Decompressed body | Size after decompression | Hard cap independent of compressed bytes |
| JSON complexity | Depth, element count, string length | Cap nesting and array size |
| Read duration | Time for client to send full body | Header/body timeouts and minimum data rate |
| Concurrency | Simultaneous upload/parse requests | Cap per instance/tenant |

These numbers are illustrative examples only. Actual limits must reflect the API contract, product requirements, memory budget, proxy limits, and downstream capacity.

### 7.3. Enforcing limits at the edge before buffering bodies

The edge should reject oversized requests as early as possible, before proxies buffer the entire body into RAM or disk. For streaming bodies, the gateway needs a byte counter that aborts the stream as soon as the hard cap is exceeded.

Do not trust `Content-Length` alone: requests can use chunked transfer encoding or omit length upfront. Enforce limits on actual bytes received. When HTTP/2 is translated to HTTP/1.1 upstream, verify how the gateway constructs new framing and ensure no parser disagreement arises.

### 7.4. Aligning limits across layers

Suppose the CDN permits 20 MB, the gateway 10 MB, and the application 5 MB. Users may encounter different errors depending on the route or path; requests may consume edge resources only to be rejected by the backend.

Document policies in a shared table:

| Route | Edge max body | Application max body | Notes |
|---|---:|---:|---|
| `POST /auth/login` | 16 KB | 16 KB | Small JSON |
| `POST /orders` | 128 KB | 128 KB | Cap item count and field length |
| `POST /files` | 12 MB | 12 MB | Cap file size and multipart parts |
| `POST /webhooks/{provider}` | 256 KB | 256 KB | Per provider schema |

These figures are illustrative. The edge and application should align, or the edge may enforce a tighter cap for early protection provided the contract is clearly published. Never let the application accept larger payloads than the edge if clients require that size; equally, never let the edge allow payloads that exceed the service's memory/processing budget.

### 7.5. Returning proper error semantics

When a request exceeds the permitted size, typically return `413 Content Too Large` (formerly known as Payload Too Large). Keep the response brief and do not echo the body:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/request-too-large",
  "title": "Request content is too large",
  "status": 413,
  "code": "REQUEST_TOO_LARGE",
  "detail": "The request exceeds the maximum size allowed for this endpoint."
}
```

If headers or the request line are too large to parse safely, the edge can reject early with an appropriate status or close the connection as dictated by protocol capabilities. Do not include raw headers or bodies in error responses.

## 8. Upload, multipart, and decompression safety

### 8.1. Multiple dimensions of multipart limits

For `multipart/form-data`, limit:

- Total request body size.
- Individual file size.
- Total number of files/parts.
- Individual field size and total field bytes.
- Filename length and part headers.
- Upload duration and concurrent uploads.

Do not rely solely on individual file size. A single request can contain thousands of tiny parts, generating heavy parser overhead. Never use client-provided filenames directly as storage paths.

### 8.2. Checking file content in the application

A WAF can block certain file types or patterns, but it is not a full antivirus solution. The application should:

- Allowlist file types based on business needs.
- Check magic bytes and parse formats using up-to-date libraries.
- Rename files with server-generated IDs.
- Store files outside the web root or in private buckets.
- Prevent uploaded files from being executed.
- Scan for malware/sandbox when risk and use cases require it.
- Cap archive entry counts, nesting depth, expanded bytes, and block path traversal inside archives.
- Issue download URLs with proper authorization and short expirations.

### 8.3. Decompression bombs

A small compressed payload can expand into enormous data. If the gateway or application decompresses automatically before checking limits, attackers can exhaust memory/CPU.

Cap both compressed bytes and decompressed bytes; restrict compression ratios, entry counts, and decompression duration. Accept only necessary `Content-Encoding` values. If the WAF does not decompress or understand a format, do not assume it has inspected the decompressed content.

## 9. Slow requests and resource exhaustion

Small requests can still exhaust resources if clients send bytes very slowly or hold connections open. These are commonly known as slow client/slow request attacks.

Edge/proxy mitigations:

- Header timeouts and body/read timeouts.
- Minimum data rates or total upload duration caps.
- Max concurrent connections per source and globally.
- Connection idle timeouts and keep-alive limits.
- Capping requests per connection where appropriate for the protocol.
- Bounded queues and buffers.
- Backpressure and load shedding when upstreams are overloaded.

Timeouts must fit the client type and payload. Large uploads over mobile networks may take longer than small JSON requests; define per-route profiles rather than a single global timeout.

## 10. Example configurations at edge and application

### 10.1. Illustrative Nginx configuration

The following example illustrates common directives; adjust them to your version, architecture, and actual routes:

```nginx
http {
    # Default request body size limit.
    client_max_body_size 1m;

    # Limit buffer size and count for large request headers.
    large_client_header_buffers 4 8k;

    # Timeout waiting for client headers/body.
    client_header_timeout 10s;
    client_body_timeout 15s;

    server {
        listen 443 ssl;
        server_name api.example.com;

        location ^~ /api/files/ {
            client_max_body_size 12m;
            proxy_request_buffering on;
            proxy_pass http://application;
        }

        location /api/ {
            client_max_body_size 128k;
            proxy_pass http://application;
        }
    }
}
```

These directives are not a complete production configuration. `client_max_body_size` caps body size in Nginx; `large_client_header_buffers` controls buffers for large request lines/headers. `client_body_timeout` limits the interval between two successive reads from the client, not the maximum total time to upload the body; add a request deadline or upload duration limit at the appropriate layer. TLS, upstream trust, logging, rate limiting, and route-specific policies must also be configured.

Do not set a large global `client_max_body_size` just to accommodate a single upload endpoint. Separate locations or virtual hosts with per-use-case limits; the application must still enforce the same caps.

### 10.2. Spring Boot multipart limits

For upload endpoints using Servlet multipart, limits can be set in the application:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
      file-size-threshold: 1MB
```

`max-file-size` limits each file; `max-request-size` limits the total multipart request; `file-size-threshold` determines when temporary buffering spills from memory to disk depending on the container. These do not replace gateway, request header, JSON nesting, or decompression limits.

Place temporary storage on a volume with appropriate quotas and permissions. Ensure temporary files are cleaned up on upload errors or client disconnects. Verify how the servlet container handles multipart requests before the controller is invoked.

### 10.3. JSON limits in the application

Body size limits do not prevent deeply nested JSON or huge arrays if total bytes remain below the cap. Configure parsers to limit nesting depth, token/string length, and element count where supported by the library; also validate collection sizes and business constraints after parsing.

Do not deserialize large or complex payloads into unbounded object graphs. For batch endpoints, limit the item count and total cost, not merely the HTTP request count.

## 11. Handling WAF false positives and policy changes

### 11.1. Phased deployment

A rollout workflow can include:

1. Inventory routes, clients, and valid payloads.
2. Enable rules in detection/logging mode in staging or canary.
3. Collect matches and classify false positives.
4. Tune narrow rules/exclusions and strengthen contract validation.
5. Test regressions, performance, and request size boundaries.
6. Transition route groups to block mode incrementally.
7. Monitor 4xx rates, conversions, latency, and support signals.
8. Maintain fast rollback to the previous policy version if unexpected impact occurs.

### 11.2. Managing exclusions

Every exclusion must specify:

- Specific rule ID and route/method.
- Parameter or header exempted from inspection if needed.
- Business justification and evidence of the false positive.
- Owner and creation timestamp.
- Review expiration or removal condition.
- Regression tests ensuring no bypass expansion.

Never create exclusions for `/api/*` broadly or disable an entire rule group for all clients just to accommodate one field. Do not allowlist static IPs if the real issue lies in payload parsing.

### 11.3. Fail-open or fail-closed?

If the WAF or bot service becomes unavailable, the system needs risk-based policies:

- For low-sensitivity public endpoints with downstream protections, a short-lived local fallback rate limit may be used.
- For login, OTP, payment, admin, or high-cost operations, fail closed or safely degrade functionality if requests cannot be evaluated.
- If edge inspection is bypassed due to failure, alert immediately and ensure alternative capacity limits protect the backend.
- Never allow fail-open mode to persist without an owner and deadline.

The decision must weigh the impact of false blocks against the impact of permitting uninspected traffic. No single mode suits every route.

## 12. Preventing WAF and edge policy bypasses

A WAF only protects traffic that passes through it. Audit for:

- Direct origin access via IP or secondary hostnames.
- Legacy API versions or route aliases missing policies.
- Internal endpoints exposed through alternative ingresses.
- WebSocket, GraphQL, gRPC, or streaming routes on separate pipelines.
- Direct uploads via presigned object storage URLs bypassing the WAF.
- Alternate ports/listeners or exposed staging domains.
- IPv4/IPv6 listeners lacking identical policies.
- HTTP/2/HTTP/3 paths and upstream protocol downgrades.
- Gateway route rewrites causing the WAF and application to see different paths.

Origins should accept traffic only from authorized edges/gateways via network ACLs, private listeners, or gateway-to-origin authentication. If presigned uploads bypass the WAF, size/type/quota constraints must be bound in the signed policy and verified post-upload.

## 13. Testing WAF, bot control, and request size limits

Testing must include both known malicious payloads and valid requests near boundary limits. Perform all attack simulations only in staging or authorized environments.

| Test category | Scenario | Expected result |
|---|---|---|
| Managed rules | Representative SQLi/XSS/path traversal test payloads | Rules detect/block per policy without leaking data |
| False positives | Search field containing valid characters resembling patterns | Valid requests succeed after narrow tuning |
| API methods | Call methods unsupported by the contract | Rejected at edge or application |
| Content-Type | Send XML/text to a JSON-only endpoint | Explicitly rejected |
| API schema | Missing fields, unexpected fields, or wrong data types | Blocked by schema if enabled; application still validates |
| Header size | Oversized headers/cookies | Rejected before exhausting resources |
| Body size | Payload exactly at limit and one byte over | Boundary works consistently; over-limit receives 413 |
| Chunked body | Chunked body exceeding limit without Content-Length | Byte counter still blocks accurately |
| Slow upload | Trickle-feed body or hold connection open | Timeouts/minimum rates protect workers and connections |
| Multipart | Many small parts, oversized file, overly long field | Enforces part count, file size, and total size |
| Archive bomb | Small compressed body, huge expanded size | Decompression limits halt processing |
| JSON complexity | Deep nesting, huge arrays, or ultra-long strings | Parser/validation rejects before excessive resource consumption |
| Bot automation | Multiple accounts/IPs repeating scripted flows | Identity, velocity, and business signals combine appropriately |
| Legitimate bots | Registered partner webhooks/monitoring agents | Verified via identity and narrow policies |
| Shared NAT | Multiple valid users sharing an IP | Not blocked solely on IP |
| Challenges | Forged, expired, or replayed challenges | Server rejects invalid challenges |
| Direct origin | Call origin bypassing CDN/gateway | Connection blocked or equivalent policies still enforced |
| IPv6/bypass | Call via IPv6 or alternate hostname | No paths lack WAF policy |
| Parser differential | Ambiguous framing or duplicate length headers | Edge rejects; no request desynchronization |
| WAF outage | WAF/bot service timeout | Fail-open/closed matches route policy and triggers alerts |
| Policy rollout | Rule update causes false positives | Canary detects; rollback succeeds |

### 13.1. Size boundary testing

For a body limit of `N` bytes, test at minimum:

- `N - 1` bytes: request accepted if payload is valid.
- `N` bytes: request accepted if matching contract.
- `N + 1` bytes: request rejected with the appropriate status.
- Chunked body whose total bytes exceed `N`.
- Truncated body or mid-stream client disconnect.
- Compressed body whose expanded size exceeds the limit.

Verify at both the edge and the application to confirm no mismatch allows one layer to buffer excessively before another rejects.

## 14. Logging, metrics, and incident response

### 14.1. WAF metrics

Monitor:

- Allowed/blocked requests by route, method, rule group, and action.
- Rule ID matches, anomaly scores if used by the product, and top false-positive routes.
- 403/413/429/5xx rates and changes after policy rollouts.
- Request size distributions, header bytes, body bytes, and upload durations.
- Direct-origin attempts and traffic bypassing the edge.
- WAF latency, inspection timeouts, capacity, and service availability.

### 14.2. Bot metrics

- Bot/challenge/allow/block rates by route and client type.
- Challenge completion and false-positive rates.
- Login failures, account creations, OTP sends, scraping, and reservation velocity.
- Partner identity and credential anomalies.
- Impact on conversion, checkout completion, and support tickets.

### 14.3. Request size and resource metrics

- Rejections due to request line/header/body/file size.
- Upload duration, concurrent uploads, temporary disk usage, and parser CPU.
- Decompression ratios and expanded bytes.
- Queue depth, connection count, worker saturation, and memory pressure.
- Timeout and client disconnect rates.

### 14.4. Safe logging

Logs may capture request ID, route template, method, rule ID, action, size, normalized client identity, and rejection reason. Never log raw `Authorization` headers, cookies, API keys, passwords, or entire bodies. For blocked WAF payloads, retain redacted samples or fingerprints if needed for investigation with proper access controls and retention.

Never use raw URLs/queries or user IDs as unbounded-cardinality metric labels. Use route templates, policy IDs, and error categories.

### 14.5. Responding to WAF/bot control abuse or misconfiguration

1. Identify affected routes, rules, clients, and request scope.
2. Distinguish real attacks, legitimate bursts, legitimate bots, and false positives.
3. Apply narrow policy adjustments or enable risk-based challenges/limits.
4. If the backend is overloaded, apply concurrency limits, load shedding, and downstream protection.
5. If the origin is bypassed, close direct paths and check IPv4/IPv6/secondary listeners.
6. Inspect request size, parser, and upload storage metrics to quantify resource consumption.
7. Record policy versions, changes, and outcomes; add regression tests before the next rollout.

## 15. Pre-release checklist

- [ ] Every route has clear methods, content types, schemas, and resource costs.
- [ ] WAF managed rules/CRS are rolled out in phases with a false-positive tuning process.
- [ ] Exclusions are scoped to rule, route, and parameter with an owner and review date.
- [ ] Positive security rules constrain methods, paths, content types, and request schemas where feasible.
- [ ] The WAF is treated as a supplemental layer; the application still enforces authentication, authorization, and validation.
- [ ] Bot control combines network, identity, session, behavior, and business signals.
- [ ] Legitimate bots use verified identities/registrations; never allowlist solely by `User-Agent`.
- [ ] Challenges are verified server-side with expiry and replay protection.
- [ ] Rate limits, quotas, and concurrency are set per route/client/tenant/resource.
- [ ] Request lines, headers, cookies, bodies, files, multipart uploads, and JSON complexity are capped.
- [ ] Chunked bodies are counted by actual bytes received; never trust `Content-Length` alone.
- [ ] Both compressed and decompressed sizes are capped.
- [ ] Uploads enforce file type validation, safe storage, and malware/archive controls where appropriate.
- [ ] Header/body timeouts, slow-client protection, and bounded queues/buffers are configured.
- [ ] Edge and application align on the request size contract.
- [ ] WAF, gateway, and backend parse request framing consistently; ambiguous requests are rejected.
- [ ] Direct origin, IPv6, alternate domains, WebSocket/GraphQL/gRPC, and presigned uploads are audited.
- [ ] WAF/bot outages have risk-based fail-open/closed policies and alerts.
- [ ] Boundary tests cover `N-1`/`N`/`N+1`, chunked, multipart, decompression, and parser differentials.
- [ ] Metrics track false positives, bot challenges, 413s, resource saturation, and policy rollouts.
- [ ] Logs redact credentials, cookies, PII, and sensitive bodies.

## Conclusion

WAFs, bot controls, and request size limits help the edge filter malicious requests, automation, and overloading payloads before they hit the application. Their effectiveness depends on policies understanding the API contract, consistent enforcement across all access paths, and clear tuning and monitoring workflows. Combining managed rules with positive security, multi-signal bot detection, per-route size caps, and application-side validation provides far stronger defense than turning on a default WAF or setting a single global body limit.
