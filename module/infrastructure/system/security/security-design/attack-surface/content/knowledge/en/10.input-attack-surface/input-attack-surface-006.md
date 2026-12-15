# Header input

Header input (input from HTTP headers) consists of metadata fields sent alongside a request by clients, proxies, gateways, or intermediaries to describe the content, identity, capabilities, routing, and context of an HTTP request. Examples include `Authorization`, `Cookie`, `Host`, `Origin`, `Content-Type`, `Accept`, `User-Agent`, and custom system-defined headers.

In the web attack surface, headers are a critical input surface because applications routinely rely on them for authentication, tenant identification, virtual host selection, CORS policies, caching, or logging. A header may be user-generated, injected by a reverse proxy, or forwarded across multiple layers. If the system does not explicitly establish which sources are trusted, attackers can spoof metadata or exploit inconsistent header interpretations across components.

Every header value arriving in a request must be treated as untrusted data until verified against an explicit contract. The fact that a header bears a familiar name or is typically added by a gateway does not prove that the current value actually came from a trusted gateway.

## 1. Structure and characteristics of HTTP headers

An HTTP request consists of a request line or pseudo-headers depending on protocol version, header fields, and an optional body. Each header field typically has a name and a value. For example:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer REDACTED_TOKEN
X-Request-ID: req-7f31
~~~

Characteristics to understand when inventorying and protecting headers:

- Header names are case-insensitive under HTTP semantics.
- Header values follow specific syntactic rules; not every header may be repeated or folded arbitrarily.
- Some headers may appear multiple times; how values combine depends on each header's definition.
- Whitespace, delimiters, and normalization may be handled differently across proxies, gateways, and applications.
- HTTP/2 and HTTP/3 format headers differently from HTTP/1.1; header names are transmitted in lowercase alongside dedicated pseudo-headers.
- Certain HTTP/1.1 hop-by-hop headers are not forwarded as standard headers in HTTP/2 or HTTP/3.

Do not write custom HTTP parsers when maintained, standards-compliant libraries or server frameworks exist. Keep HTTP-handling components patched to reduce risks from parsing bugs and cross-layer discrepancies.

## 2. Classifying headers by purpose

Headers can be grouped by function to identify which ones impact security and where controls are needed.

| Group | Examples | Impact on the application |
|---|---|---|
| Routing and destination | `Host`, `:authority` | Selects virtual host, application, or upstream |
| Authentication and session | `Authorization`, `Cookie` | Carries credentials and user sessions |
| Request content | `Content-Type`, `Content-Length`, `Content-Encoding` | Determines how to read and decode the body |
| Content negotiation | `Accept`, `Accept-Language`, `Accept-Encoding` | Selects response format or representation |
| Origin and browser context | `Origin`, `Referer`, `Sec-Fetch-*` | Supports CORS, CSRF defense, and browser policies |
| Proxy forwarding | `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, `X-Forwarded-Proto` | Passes original client and connection details |
| Caching | `Cache-Control`, `If-None-Match`, `Vary` | Affects cache keys and response reuse |
| Observability and tracing | `User-Agent`, `traceparent`, `X-Request-ID` | Records client, request, and trace info |
| Custom headers | `X-Tenant-ID`, `X-User-Role`, `X-Internal-*` | Can affect tenant, identity, or permissions if trusted |

A header's name alone does not determine its trust level. For example, `X-Tenant-ID` might be metadata added by a trusted gateway, yet if the application accepts that same header directly from the Internet, clients can pick their own tenant. Always specify where a header is created, where it may be modified, and how the application verifies it.

## 3. Inventorying header input

For each endpoint or endpoint group, catalog headers that affect application logic. You do not need to list every standard header handled transparently by libraries, but you must record headers affecting authentication, routing, authorization, data, caching, or business flows.

Fields to record:

- Endpoint, HTTP method, and environment.
- Header name and intended purpose.
- Whether the header is required or optional.
- Value type, format, max length, and repetition rules.
- Component creating the header: client, browser, proxy, gateway, or backend.
- Components permitted to trust the header.
- Validation, normalization, and invalid-value handling rules.
- Impact on identity, tenant, routing, cache, or data.
- Whether the header carries credentials or sensitive information.
- Endpoint owner and documentation or evidence source.

Data sources may include OpenAPI contracts, API gateway configurations, middleware, source code, reverse proxy configs, WAF logs, and telemetry. Cross-check documentation against actual behavior because endpoints may consume custom headers undocumented in contracts.

Never put actual `Authorization`, `Cookie`, token, session ID, or raw personal data values into the inventory. Record only data types, purpose, and protections.

## 4. Trust boundaries and header origin

A request can traverse browsers, CDNs, WAFs, load balancers, reverse proxies, API gateways, and applications. Each layer can add, strip, alter, or forward headers. Therefore, explicitly define which headers are caller-controlled and which are trusted only after an intermediary authenticates or overwrites them.

A secure processing model:

1. At the Internet edge, strip or overwrite internal headers that clients are not allowed to set.
2. The gateway verifies the request and generates internal metadata from verified sources.
3. The gateway forwards metadata to the backend under an explicit contract.
4. The backend trusts internal headers only when requests genuinely arrive over the trusted connection path.
5. The backend still checks identity, permissions, and data per its own policies.

Never rely solely on header names such as `X-Authenticated-User` or `X-Internal-Role` to trust that a sender was authenticated. If the backend is reachable directly from other networks, attackers can send spoofed headers. Restrict network paths, authenticate service-to-service traffic, and strip client-supplied headers before the gateway injects trusted values.

## 5. Authorization, Cookie, and credential-bearing headers

`Authorization` typically carries access tokens or other credentials. `Cookie` often carries session identifiers or login state. These are high-sensitivity headers.

Protection principles:

- Accept only authentication mechanisms published by the endpoint.
- Verify token signatures or state, issuer, audience, expiration, and scopes per token type.
- Reject ambiguous or repeated `Authorization` headers if servers and proxies could interpret them differently.
- Never use a client-supplied custom header as a substitute for identity verification.
- Never log raw `Authorization`, `Cookie`, session ID, or token values.
- Enforce TLS across all paths carrying credentials.
- For session cookies, set `Secure`, `HttpOnly`, and `SameSite` aligned with the application model.
- Scope cookies appropriately using `Domain` and `Path`; avoid sharing cookies more broadly than necessary.
- Invalidate sessions or revoke tokens upon logout, credential resets, or detected compromise.

If a request contains both a session cookie and an `Authorization` bearer token, the application must explicitly specify which mechanism applies and whether conflicting requests are rejected. Avoid letting different middleware pick different credentials for the same request.

## 6. Host, :authority, and routing headers

`Host` in HTTP/1.1 and the `:authority` pseudo-header in HTTP/2 and HTTP/3 help identify the request destination. Reverse proxies and applications may use this value to select virtual hosts, construct absolute URLs, build links, or determine domains inside emails.

If a system trusts arbitrary `Host` values provided in requests, host header injection can occur. Consequences can include wrong-domain links, password reset links pointing to unintended hosts, cache poisoning, or misrouted requests.

Controls to enforce:

- Use an allowlist of valid hostnames for each application and environment.
- Configure the default virtual host to reject unrecognized hostnames.
- Never build sensitive absolute URLs directly from unverified `Host` headers.
- Use a server-configured canonical base URL for emails, redirects, and callbacks.
- Verify consistency among `Host`, `:authority`, and proxy routing details.
- Disallow bypassing the gateway to hit the backend directly with arbitrary hosts.
- Monitor invalid or unexpected hostnames in logs.

When multiple valid domains exist, manage them as owned configurations under change control. Avoid broad wildcards if the application does not need to accept arbitrary subdomains.

## 7. Forwarded and X-Forwarded-* headers

Reverse proxies frequently need to pass original connection details, such as client IP, scheme, and host. Common headers include `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto`.

These values can be spoofed by callers if proxies fail to strip or overwrite incoming values. For instance, an application relying on `X-Forwarded-For` for administrative access or IP allowlists without verifying the source proxy could trust client-forged addresses.

Secure design requires:

- Trusting forwarded headers only from explicitly identified proxies or load balancers.
- Configuring explicit lists of trusted proxies or trusted hops.
- At the trusted edge, stripping forwarded values sent by Internet clients and generating fresh values.
- Defining exact rules for extracting the client IP across multiple proxy hops.
- Never using IPs from forwarded headers as the sole authentication factor.
- Checking scheme and host against trusted configurations when building redirects or URLs.
- Restricting backends to accept traffic only from permitted proxies when architecture dictates.

You cannot reliably determine the true client IP merely by always picking the first or last entry in `X-Forwarded-For`. The exact rule depends on proxy topology and how each hop appends values. Configure according to the actual proxy chain and test the full path from Internet to backend.

## 8. Origin, Referer, and CORS

`Origin` indicates the scheme, host, and port of the request initiator in browser contexts. `Referer` may contain the previous page URL. These headers help enforce browser policies, CORS, and certain anti-CSRF controls, yet they are not identity authentication proofs.

CORS governs whether a browser permits JavaScript from one origin to read responses from another origin. It does not replace server-side authentication or authorization.

Principles:

- Use an explicit origin allowlist for credentialed applications.
- Never reflect arbitrary incoming `Origin` values into `Access-Control-Allow-Origin`.
- Never use wildcard origins for responses requiring credentials.
- Allow only necessary HTTP methods and headers.
- Configure `Access-Control-Allow-Credentials` appropriately for the session model.
- Handle `Origin: null` under explicit policy rather than trusting it by default.
- Send `Vary: Origin` when responses vary by `Origin` and are cached.
- Enforce CSRF protection with tokens or suitable mechanisms; do not rely solely on `Referer`.

`Referer` can be stripped by browser or proxy policies, so it should never be the sole check for sensitive operations. `Origin` may also be absent in non-browser clients. Servers need authentication and CSRF defenses suited to each endpoint.

## 9. Content-Type, Content-Encoding, and body limits

`Content-Type` indicates the data type of the request body. `Content-Encoding` describes how content is encoded or compressed. If the server trusts headers without inspecting the actual body, parser errors, misformatting, or excessive resource consumption can occur.

Requirements:

- Accept only media types supported by the endpoint.
- Verify actual content matches the selected parser.
- Reject invalid or unsupported content types.
- Limit body size before and after decompression.
- Limit compression ratios and processing time.
- Allow only required content encodings.
- Handle charsets with explicit rules.
- Never treat client-declared `Content-Type` as proof that data is safe.

For file uploads, client-sent `Content-Type` can be inaccurate or forged. Validate format via appropriate mechanisms, enforce size limits, scan content per policy, and store files outside executable directories. Never trust file names or MIME types alone.

## 10. Content-Length, Transfer-Encoding, and parser discrepancies

HTTP/1.1 uses framing rules to delimit request bodies. If a reverse proxy and backend interpret `Content-Length` or `Transfer-Encoding` inconsistently, HTTP request smuggling or desynchronization can occur.

Risks typically stem from parser differences across layers, duplicate header handling, malformed values, or protocol translation between HTTP/1.1 and HTTP/2.

Defensive measures:

- Use maintained, patched proxies, gateways, and HTTP servers.
- Configure all layers with consistent framing rules.
- Reject requests with ambiguous, conflicting, or non-standard `Content-Length` or `Transfer-Encoding` headers.
- Do not forward untrusted raw framing verbatim once a proxy has decoded the body.
- Normalize requests at the edge and emit fresh framing downstream when architecture permits.
- Avoid protocol translation across components with divergent parsing behavior without testing.
- Monitor parsing errors, rejected requests, and abnormal backend connections.

Do not implement custom string-based framing or HTTP parsers. Perform testing in authorized environments using malformed test requests designed to confirm proxies and backends reject consistently without disrupting production services.

## 11. Header injection and response splitting

Some request header values may be used by applications to construct response headers, such as redirect URLs, download file names, cookies, or custom metadata. If unvalidated data is concatenated directly into response headers, control characters like CR or LF can enable header injection or response splitting in unsafe implementations.

Controls:

- Use framework response-header APIs instead of manual HTTP string concatenation.
- Reject CR, LF, and invalid control characters inside header values.
- Contextually encode or normalize when generating `Location` or `Content-Disposition`.
- Allow only approved schemes and hostnames in redirects.
- Never reflect arbitrary request headers verbatim into responses.
- Keep frameworks and reverse proxies updated with safe response-header handling.
- Test boundary inputs in test environments.

Distinguish request header injection from misconfigured response headers. Both require checking data sources and header construction points. A value validated at an earlier layer may still require encoding when placed into another context.

## 12. Headers and cache poisoning

CDNs, reverse proxies, and browser caches may combine URLs with specific request headers to form cache keys. If a response depends on a header that is omitted from the cache key or handled inconsistently, caches may serve inappropriate responses to subsequent requests.

Review:

- Which headers alter response content?
- Does `Vary` list every header affecting the response?
- Does the cache key include the proper hostname, path, query, and required headers?
- Are responses depending on `Authorization` or `Cookie` cached safely?
- Can client-controlled headers alter cached response content?
- Do the CDN and backend normalize headers identically?
- Do responses containing personal or tenant data enforce appropriate `private`/`no-store` policies?

Never cache private responses under shared cache keys. For responses varying by `Origin`, `Accept-Language`, or content negotiation, configure `Vary` and cache keys consistently. Custom headers should affect caches only with clear justification and testing.

## 13. Custom headers and internal metadata

Applications often use custom headers like `X-Request-ID`, `X-Tenant-ID`, `X-Authenticated-User`, or `X-Feature-Flag`. While useful, these headers easily become spoofing vectors if systems treat them as sources of truth.

Classifying custom headers:

- **Client metadata:** information sent by clients, usable only for non-sensitive purposes after validation.
- **Correlation metadata:** request IDs or trace contexts linking logs; require length limits and normalization.
- **Gateway metadata:** values generated by the gateway after verifying the request.
- **Identity metadata:** user ID, tenant, or role established by a trusted system.
- **Control metadata:** feature flags or operational switches capable of altering behavior.

For internal metadata:

- Use clear naming conventions or namespaces.
- Strip matching header names sent by clients before the gateway inserts trusted values.
- Authenticate the gateway-to-backend channel and restrict access paths.
- Never substitute identity headers for token or session checks if the backend can verify directly.
- Verify tenant values and access permissions on the backend.
- Never allow clients to select roles, privileged groups, or authentication states.
- Never let custom headers control sensitive behavior without policy and auditing.

## 14. Header size, count, and complexity limits

Oversized or excessive headers can exhaust memory, CPU, and connection resources. Huge cookies, repeated headers, unbounded trace baggage, or long forwarding chains can push requests past proxy or server limits.

Configure consistent limits across CDN, WAF, load balancer, proxy, and application server:

- Maximum total header size.
- Maximum size of a single header field.
- Maximum number of header fields.
- `Cookie` size limits.
- Length limits for `User-Agent`, `Referer`, and custom headers.
- Limits on hop counts or forwarded chain lengths.
- Header-read timeouts and request timeouts.
- Explicit behavior upon exceeding limits, typically rejecting the request.

Do not set wildly divergent limits across layers. If a proxy accepts a request that a backend rejects in a desynchronizing way, operational outages or parsing weaknesses can arise. Base limits on actual requirements, monitor usage, and update through change control.

## 15. Logging and monitoring header input

Header logs aid investigation yet can leak credentials. Define log schemas and redaction policies rather than logging all request headers by default.

Acceptable to log:

- Allowlisted header names tracked for observability.
- Validation outcomes and error categories.
- Total header size and header count.
- Normalized host and endpoint.
- Verified/normalized request ID or trace ID.
- Indicators of duplicates or unsupported headers.
- Connection source as determined from trusted proxies.
- Metadata-level CORS or authentication outcomes.

Never log raw `Authorization`, `Cookie`, `Set-Cookie`, tokens, session IDs, or headers holding personal data. Retain `User-Agent` and `Referer` only with clear justification and proper retention.

Signals to monitor:

- `Host` or `:authority` outside the allowlist.
- Forwarded headers arriving from untrusted sources.
- Internal identity headers sent directly from the Internet.
- Repeated or malformed `Authorization` or `Cookie` headers.
- Disallowed `Origin` values or sudden origin shifts.
- Inconsistent `Content-Length` and `Transfer-Encoding`.
- Headers exceeding limits or containing many duplicate fields.
- Unusual spikes in parsing-related request rejections.
- Sudden shifts in cache-affecting headers.

## 16. Security testing header input

Testing must follow endpoint contracts and run in authorized environments, assets, and time windows.

Test categories:

1. **Required headers:** missing headers, empty values, or malformed formats must be handled explicitly.
2. **Repeated headers:** test duplicate `Authorization`, `Host`, or single-valued custom headers; servers must reject or follow a consistent contract.
3. **Casing and whitespace:** confirm normalization does not alter meaning or bypass checks.
4. **Host validation:** unapproved hostnames must be rejected or routed to a safe default handler.
5. **Forwarded trust:** client-supplied values must not overwrite trusted-proxy-determined values.
6. **Authentication:** missing, invalid, expired, wrong-issuer, or wrong-audience tokens must be rejected.
7. **CORS and CSRF:** out-of-allowlist origins must not read credentialed responses; state-changing actions have proper CSRF defenses.
8. **Content handling:** unsupported media types, oversized bodies, or invalid encodings must fail safely.
9. **Parser consistency:** proxy and backend must agree on framing and reject ambiguous requests.
10. **Response header safety:** input data cannot create invalid response headers or redirect to disallowed destinations.
11. **Cache behavior:** headers affecting responses must be reflected in cache policies.
12. **Resource limits:** oversized or excessive headers must be bounded consistently.

Each test must record endpoint, method, relevant headers, preconditions, expected result, actual result, and evidence. Avoid testing out-of-scope systems directly or sending malformed requests that could disrupt production services.

## 17. Example: reviewing requests behind a reverse proxy

A backend API sits behind a reverse proxy. The proxy forwards requests and adds `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Authenticated-User`. The backend uses `X-Authenticated-User` to identify the user and `X-Forwarded-Proto` to construct redirect URLs.

If the proxy merely appends headers without stripping matching client-supplied headers, requests can carry spoofed metadata. If the backend is reachable directly, callers can bypass the proxy and send `X-Authenticated-User` themselves.

Hardening steps:

- The proxy strips client-supplied identity and forwarding headers at the Internet boundary.
- The proxy verifies requests via its designed mechanism and generates internal metadata.
- The backend accepts connections only from trusted proxies or a service mesh.
- Proxy-to-backend connections are authenticated and protected with appropriate TLS.
- The backend enforces authorization by user, tenant, and object instead of trusting identity headers alone.
- Redirect URLs use a configured base URL rather than reading directly from unverified headers.
- Audit logs record trust source and verification result without logging credentials.
- Test both direct access paths and proxied paths to confirm consistent policy enforcement.

## 18. Common mistakes

- **Trusting headers by name:** `X-Internal-*` headers can still be sent by clients.
- **Trusting forwarded headers from any source:** enables spoofing of IPs, schemes, or hosts.
- **Using arbitrary Host headers to build URLs:** leads to host injection or misdirected links.
- **Treating Origin as identity:** CORS does not replace authentication and authorization.
- **Logging all headers:** exposes tokens, cookies, and personal data.
- **Leaving duplicate-header rules undefined:** proxy and backend may pick different values.
- **Omitting size limits:** creates resource exhaustion or parser failure risks.
- **Validating only at the gateway:** backends may be called directly or receive headers via other paths.
- **Trusting client-declared Content-Type:** skips verifying actual payload content.
- **Skipping cache key checks:** can serve responses to wrong users or tenants.
- **Writing custom HTTP parsers:** increases divergence from standard proxies or servers.
- **Failing to re-review after proxy changes:** a routing tweak can shift trust boundaries.

## 19. Practical checklist

When designing or reviewing header input, verify:

- [ ] Have headers affecting auth, routing, tenant, cache, and business logic been inventoried?
- [ ] For each header, is the creator clearly identified as caller, proxy, or gateway?
- [ ] Are client-sent internal headers stripped before the gateway adds trusted values?
- [ ] Are `Host` and `:authority` validated against an allowlist?
- [ ] Are `Forwarded` and `X-Forwarded-*` trusted only from configured trusted proxies?
- [ ] Are `Authorization`, `Cookie`, and credentials verified and excluded from logs?
- [ ] Do duplicate, malformed, or unsupported headers have explicit handling?
- [ ] Are `Origin`/CORS and CSRF controlled appropriately for the application model?
- [ ] Are `Content-Type`, `Content-Encoding`, `Content-Length`, and `Transfer-Encoding` handled consistently?
- [ ] Do proxies and backends use maintained parsers with consistent framing settings?
- [ ] Can request data generate invalid response headers or unsafe redirects?
- [ ] Do cache keys and `Vary` account for all headers that alter responses?
- [ ] Are size, count, and read-timeout limits enforced on headers at every layer?
- [ ] Do logs redact tokens, cookies, and sensitive data?
- [ ] Are tests run for duplicates, spoofing, host validation, forwarded trust, and parser consistency?
- [ ] Can the backend be reached around the gateway or proxy outside design intent?
- [ ] Are owners and documentation updated whenever header contracts or proxy topology change?

Header input is a vital part of the web attack surface because it can affect identity, routing, content, caching, and how infrastructure layers interpret requests. When organizations clearly establish trust origins, normalize and validate values, synchronize parsing between proxies and backends, limit resources, and protect sensitive log data, headers can serve their intended functions without introducing spoofing vectors or control bypasses.
