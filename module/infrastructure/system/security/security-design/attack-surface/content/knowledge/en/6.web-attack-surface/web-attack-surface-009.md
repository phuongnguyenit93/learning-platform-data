# Reviewing HTTP request headers

HTTP request headers are part of the web attack surface because they carry information about destination, identity, session, content type, request origin, client capabilities, and how intermediary layers handle a request. Headers are often constructed or partially controlled by the client. If a reverse proxy, CDN, WAF, API gateway, and application interpret the same request differently, the system may misroute, misauthenticate, log incompletely, or cache improperly.

Reviewing request headers helps teams understand which headers are accepted, which are trusted, which layers are authorized to add or alter them, and which security decisions the application bases on their values. Fields such as `Host`, `Forwarded`, `X-Forwarded-For`, `Authorization`, `Cookie`, `Origin`, `Content-Length`, and `Transfer-Encoding` can directly affect routing, authentication, authorization, content processing, or boundaries between components.

A header appearing in a request is not automatically trustworthy data. Even headers added by proxies are trustworthy only when the proxy lies within a verified chain, strips client-supplied values, and records values under explicit rules. This lesson explains how to inventory, classify, trace processing flows, identify risks, and harden HTTP request header handling within authorized scope.

## 1. Request headers in the web attack surface

An HTTP request consists of the request line or HTTP/2 and HTTP/3 pseudo-headers, header fields, a blank line, and an optional body. Headers convey metadata so servers and intermediaries can understand the request.

Illustrative HTTP/1.1 request example:

~~~http
GET /account/profile HTTP/1.1
Host: app.example.org
Accept: application/json
Accept-Language: vi
Authorization: Bearer <access-token>
X-Request-ID: 8f3a2c1d
~~~

This example only illustrates structure; the token is a placeholder. Never put real credentials in documentation, logs, or test examples.

Distinguish between:

- **Request header:** metadata sent by a client or intermediary to the server.
- **Response header:** metadata sent back by the server to the client, such as `Content-Security-Policy`, `Strict-Transport-Security`, or `Set-Cookie`.
- **HTTP/2 and HTTP/3 pseudo-headers:** colon-prefixed fields such as `:method`, `:scheme`, `:authority`, and `:path`; they represent corresponding request metadata in binary protocols.
- **Hop-by-hop headers:** metadata applying only to a single connection or transport hop; proxies must handle them per protocol rules rather than forwarding indiscriminately.
- **End-to-end headers:** metadata transmitted across hops under HTTP semantics unless specific rules require modification.

Request headers form an input surface because clients can supply values they control. Those values may drive critical decisions such as selecting a tenant, determining source IP, building URLs, checking CORS origin, authenticating clients, selecting backends, or computing cache keys.

## 2. Modeling header flows across web layers

A request typically traverses multiple components before reaching the application. Each layer can read, add, strip, normalize, or forward headers.

~~~mermaid
flowchart LR
    C[Browser or API client] --> E[CDN / WAF]
    E --> P[Reverse proxy / Load balancer]
    P --> G[API gateway]
    G --> A[Application]
    A --> S[Service or data store]
    E -->|Edge metadata| L[Central logging]
    P -->|Proxy metadata| L
    G -->|Gateway metadata| L
    A -->|Application event| L
~~~

Determine at every hop:

1. Which headers are received from the previous hop?
2. Which headers are stripped or overwritten?
3. Which headers are added by that component?
4. Which headers are forwarded untouched?
5. Which headers are used for routing or security decisions?
6. Which headers are logged, masked, or excluded from logs?
7. On parsing errors, does the component reject, normalize, or attempt recovery?

Discrepancies between layers cause many defects. For instance, a CDN might select a backend using `Host`, the next proxy might rewrite `Host`, while the application uses `X-Forwarded-Host` to build password reset links. If layers disagree on the authoritative data source, client-supplied values can influence internal decisions.

## 3. Inventorying critical headers

Start by cataloging headers observed at each entry point and layer. Do not record header names alone; record origin, handling rules, consumers, and the decisions they influence.

| Category | Common headers | Role |
|---|---|---|
| Routing | `Host`, `:authority` | Selects hostname or virtual host |
| Proxy and connection source | `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, `X-Forwarded-Proto`, `X-Real-IP` | Passes client and connection metadata through proxies |
| Authentication | `Authorization`, `Cookie`, `Proxy-Authorization` | Transports credentials or session information |
| Request content | `Content-Type`, `Content-Length`, `Content-Encoding` | Describes body format and size |
| Message framing | `Transfer-Encoding`, `Trailer` | Controls how payload framing and termination work |
| Browser origin | `Origin`, `Referer`, `Sec-Fetch-Site`, `Sec-Fetch-Mode` | Provides origin and navigation context |
| Content negotiation | `Accept`, `Accept-Language`, `Accept-Encoding` | Expresses content formats accepted by client |
| Caching and conditionals | `Cache-Control`, `If-None-Match`, `If-Modified-Since`, `Range` | Controls caching, version validation, and partial retrieval |
| Client and correlation | `User-Agent`, `X-Request-ID`, `traceparent` | Describes client and correlates requests |
| Custom headers | `X-Tenant-ID`, `X-Internal-User`, `X-Role` | System- or client-defined metadata |

Header names alone do not establish trust level. A custom header may affect access rights; a standard header may serve only display purposes. Inspect source code, gateway configs, and how the application consumes values.

### 3.1. Header registry

For each important header, record:

| Attribute | Content |
|---|---|
| Name and standard | Header name, relevant protocol rules |
| Source | Client, CDN, proxy, gateway, internal service |
| Client-controllable? | Yes, no, or partially |
| Overwriting component | Layer authorized to set a trusted value |
| Consumer | Component reading or using the header |
| Purpose | Routing, authentication, authorization, cache, logging, or content |
| Validation rules | Allowlist, syntax, size, occurrence count |
| Forwarding rules | Keep, strip, normalize, or regenerate |
| Sensitive data | Credentials, identifiers, IPs, or personal data |
| Evidence | Configurations, source code, masked logs, and confirming owner |

Update the registry when adding proxies, changing gateways, switching frameworks, enabling HTTP/2, or altering authentication mechanisms.

## 4. Routing headers: Host and :authority

`Host` in HTTP/1.1 identifies the request hostname. In HTTP/2 and HTTP/3, `:authority` carries equivalent authority metadata. Components may use this value to choose a virtual host, backend, tenant, or construct absolute URLs.

Risk arises when systems accept hostnames outside a valid list or when layers rely on conflicting authority sources.

Questions to verify:

- Is there a hostname allowlist for each application?
- Do the CDN, load balancer, gateway, and application share the same host selection rules?
- Are unknown hosts or invalid authorities rejected early?
- Does the application use `Host` to construct password reset links, callback URLs, or email content?
- Can a tenant be selected merely by changing `Host`?
- Are requests rejected for host configuration mismatches logged and monitored?

**Host header injection** can occur when an application uses a client-supplied `Host` to build absolute URLs, account recovery links, or redirect targets without validation. This can produce links pointing to unintended destinations or content tied to unexpected hostnames.

Controls:

- Use an explicitly configured list of valid hostnames.
- Select a canonical host at the edge or gateway and reject unsupported hosts.
- Do not build security-critical URLs from arbitrary `Host` values; use an approved public base URL configuration.
- Do not treat `Host` as authentication or authorization evidence.
- Verify consistency between `Host` and `:authority` during protocol translation.
- Log requests rejected for invalid hosts without storing sensitive data.

## 5. Proxy headers: Forwarded and X-Forwarded-*

When an application sits behind a CDN or reverse proxy, the connection address visible to the application is typically the proxy's address. Proxies may pass original client metadata via `Forwarded` or `X-Forwarded-*` headers.

Common headers:

| Header | Information commonly represented |
|---|---|
| `Forwarded` | `for`, `by`, `host`, and `proto` in standardized syntax |
| `X-Forwarded-For` | Purported IP addresses of the client and prior proxies |
| `X-Forwarded-Host` | Original host received by the proxy |
| `X-Forwarded-Proto` | Original scheme such as `http` or `https` |
| `X-Forwarded-Port` | Original port |
| `X-Real-IP` | Client IP address per conventions of certain proxies |

Clients can send these headers directly if the edge does not strip or overwrite them. If an application trusts values from any source, callers can spoof source IP, scheme, or host in decisions such as allowlists, audits, rate limiting, or URL generation.

Handling principles:

1. Precisely identify trusted proxies and hop ordering.
2. At the trusted edge, strip client-supplied `Forwarded` and `X-Forwarded-*` values or handle them under verified configuration.
3. Trusted proxies regenerate or append metadata under consistent rules.
4. The application reads forwarded metadata only from connections arriving via configured trusted proxies.
5. Bound hop counts and validate address syntax.
6. Never use forwarded headers as user authentication factors.
7. Never allow clients to dictate `X-Forwarded-Host` for building security-sensitive URLs.

Trust flow example:

~~~text
Client
  -> CDN: strip untrusted client-supplied forwarding headers
  -> Reverse proxy: record client IP per configuration
  -> Gateway: accept metadata only from trusted proxies
  -> Application: use trusted client address for defined purposes
~~~

Do not arbitrarily take the first or last element of `X-Forwarded-For`. Address extraction depends on topology and the trusted proxy list. If topology changes, update configs and re-test.

## 6. Authentication and session headers: Authorization, Cookie

`Authorization` typically carries credentials such as Bearer tokens or other authentication schemes. `Cookie` can carry session identifiers, refresh tokens, or application state. These are highly sensitive headers.

Common risks:

- Credentials written into access logs, traces, error reports, or debug output.
- Tokens forwarded to unnecessary upstream services.
- Proxies or middleware handling multiple `Authorization` headers differently.
- Cookies lacking proper domain, path, or protective attributes.
- Old session tokens remaining valid after logout or password change.
- Caches storing personalized responses from requests carrying `Cookie` or `Authorization`.
- Truncated headers due to size limits causing inconsistent handling.

Recommended controls:

- Accept only authentication schemes supported by the application.
- Reject requests with duplicate `Authorization` headers or ambiguous representations under clear policies.
- Never log `Authorization` or `Cookie` values.
- Restrict where credentials are forwarded; strip headers before calling services that do not need them.
- Set appropriate Cookie attributes: `Secure`, `HttpOnly`, `SameSite`, and minimal `Domain`/`Path` scope.
- Rotate or revoke sessions upon security events.
- Do not cache sensitive responses unless cache policy is explicitly designed and tested.
- Apply secret redaction across gateways, applications, APM, and support tooling.

If the application uses multi-layer authentication, document processing order. For example, the gateway validates the token while the application still enforces business-level resource permissions. Presence of an `Authorization` header does not prove permission for every action.

## 7. Browser origin headers: Origin, Referer, and Fetch Metadata

`Origin` indicates the origin of the page initiating a request in certain browser contexts. `Referer` may hold the source URL depending on browser policy and referrer policy. `Sec-Fetch-*` headers supply context about site, mode, destination, and user activation.

They are useful for CSRF defenses and browser access policies, yet they are not strong proof of identity. Non-browser clients can forge arbitrary header values.

Check:

- Is `Origin` compared against an allowlist of scheme, host, and port?
- Does the application distinguish `Origin: null` from a missing `Origin`?
- Does CORS allow credentials only for specific origins?
- Is `Origin` reflected into `Access-Control-Allow-Origin` without validation?
- Is `Referer` mistakenly used as an authentication or authorization factor?
- Is `Sec-Fetch-Site` used as an additional signal rather than the sole control?
- Do non-browser requests have separate authentication paths and policies?

CORS is a browser mechanism controlling whether JavaScript can read responses across origins. It does not replace authentication, authorization, or CSRF defense. Never allow arbitrary origins with credentials simply because an `Origin` header is present.

For cookie-based state-changing operations, use anti-CSRF tokens and origin checks per appropriate policy. Do not rely on `Referer` alone because the header may be omitted or altered by environments.

## 8. Content-description and request-framing headers

`Content-Type` describes body format; `Content-Length` indicates body length; `Transfer-Encoding` describes payload framing in certain HTTP versions. These fields govern how proxies and applications determine request boundaries.

If components interpret framing differently, request desynchronization or HTTP request smuggling can occur. This is a severe risk category because proxies and backends can disagree on where one request ends, causing request data to be misparsed.

Points to check:

- Do proxies and backends use compatible parsers?
- Can requests contain both `Content-Length` and `Transfer-Encoding` in unsupported situations?
- How are duplicate or malformed framing headers handled?
- At which layer are HTTP/2 or HTTP/3 translated to HTTP/1.1?
- Do proxies regenerate framing during protocol translation?
- Are malformed requests consistently rejected at the edge?
- Are body size limits and timeouts uniform?

Defensive measures:

- Run supported and patched versions of proxies, gateways, and servers.
- Standardize request parsing at the edge.
- Reject requests with ambiguous or non-standard framing.
- Prevent backends from re-interpreting a request understood differently by the edge.
- When translating from HTTP/2 or HTTP/3 to HTTP/1.1, use tested translation mechanisms.
- Bound header size, body size, field counts, and request read timeouts.
- Monitor parser errors and rejected requests.

Do not test request smuggling by sending desynchronizing framing payloads to production without dedicated scope and test environments. Prioritize configuration review, version audits, test harnesses, and controlled staging environments.

## 9. Custom headers and security decisions

Applications frequently define custom headers such as `X-Tenant-ID`, `X-Internal-User`, `X-Role`, `X-Original-URL`, or `X-Request-Source`. While convenient for integrations, they pose risk if clients can set them directly.

Principles:

- Never use client-supplied headers to grant roles, identify authenticated users, or bypass permission checks.
- Internal headers must be generated by authoritative components and cannot be spoofed across the edge.
- Strip or overwrite client-supplied internal headers before entering trusted networks.
- Define schemas, data types, lengths, and permitted values.
- Avoid header names that mislead operators into treating them as verified identity data.
- Assign an owner and purpose to each custom header.
- Verify downstream services do not trust headers unauthenticated by upstream layers.

For example, `X-Tenant-ID` may select a tenant. If the application accepts this value straight from the client without checking against the authenticated identity, callers could request access to other tenants. Tenant context should be derived from verified identity and permissions, then passed among services over trusted channels.

## 10. Cache headers and cache poisoning risk

Caches may live at CDNs, reverse proxies, gateways, or applications. Cache keys are typically formed from the URL and a selected set of headers. If a cache omits a header that influences the response, users may receive content generated for another context.

Relevant headers:

- `Cache-Control` and `Pragma`.
- `Vary`.
- `Accept-Encoding` and `Accept-Language`.
- `Authorization` and `Cookie`.
- Conditional headers such as `If-None-Match`.
- Custom headers used to select tenant, locale, or content.

Risks include:

- Cache keys omitting headers that alter responses.
- Personalized responses stored and served to other users.
- `Host` or forwarded headers affecting content without inclusion in cache keys or proper normalization.
- Caches interpreting queries and headers differently than backends.
- Caches ignoring `private` or `no-store` directives at one layer.

Controls:

- Explicitly define which responses are cacheable.
- Do not cache responses containing personal data or credentials unless explicitly designed.
- Configure cache keys to cover every header genuinely affecting responses.
- Use `Vary` intentionally and avoid excessive unnecessary variants.
- Normalize `Host` and forwarded metadata before caching.
- Test cache behavior across users, tenants, and languages.
- Verify purge rules when content or configurations change.

Do not infer cache poisoning solely from a response containing `Vary` or a custom header. Verify cache keys, responses, and recipient contexts in an authorized environment.

## 11. Header injection and character handling

Some applications place header values into response headers, logs, emails, URLs, or HTML content. If values contain unhandled control characters, header injection, response splitting, or log injection can result.

Risk points:

- Applications reflecting `User-Agent`, `Referer`, or `X-Forwarded-Host` into responses.
- Header values concatenated into `Location` or `Content-Disposition`.
- Custom headers written into line-formatted logs.
- Header data passed into commands or templates without checks.
- Frameworks and proxies differing on CR/LF or control character handling.

Mitigations:

- Use safe framework header APIs rather than manual string concatenation.
- Reject CR, LF, and disallowed control characters in header values.
- Apply allowlists for hostnames, filenames, MIME types, and reflected values.
- Encode or structure data when writing logs.
- Never place raw headers into responses or error messages.
- Verify validation errors across both gateway and application.

Do not attempt to sanitize invalid values by stripping characters arbitrarily and continuing to use them for security decisions. For structured values, reject invalid input and log the event.

## 12. Duplicate headers, ordering, and normalization

Header names are case-insensitive in HTTP. Some headers can appear multiple times; combining rules depend on each field's semantics. Comma-joining cannot be applied safely to every header.

For example, `Cookie`, `Set-Cookie`, `Authorization`, `Content-Length`, and list-valued fields follow different rules. `Set-Cookie` is a response header, yet it clearly illustrates why duplicate fields must not be merged arbitrarily. For requests, different parsers can handle duplicate headers differently.

Verify:

- Which headers are permitted to repeat?
- Which headers must appear at most once?
- Is header ordering preserved across proxies?
- Does the framework merge duplicate values?
- Do proxies and backends share identical rules?
- Are header names normalized consistently?
- Does HTTP/2 reject uppercase header names per protocol rules?
- Are invalid headers rejected or silently repaired?

Secure designs define explicit policies per critical header. For high-security headers, reject duplicates or ambiguity when standards and applications do not define safe handling. Never assume every layer selects the same value.

## 13. Size limits and resource abuse prevention

Headers can carry numerous fields, oversized values, or excessive junk data. Without limits, parsing requests can exhaust memory, CPU, and connection slots.

Uniform limits to establish:

- Total header size.
- Maximum size of a single header field.
- Number of header fields.
- Request line or pseudo-header size.
- Body size.
- Header and body read timeouts.
- Concurrent connections and request rates.
- Permitted redirect or proxy hop counts.

Limits must accommodate legitimate business needs such as valid cookies, tokens, and tracing metadata. If one layer allows larger sizes than the next, requests may be truncated or rejected unpredictably. Verify configurations end-to-end across CDN, load balancer, gateway, and application.

Monitor signals such as oversized headers, abnormal field counts, parser errors, timeouts, and rejection rates. Never log raw values of headers containing credentials or personal data.

## 14. HTTP/2, HTTP/3, and protocol translation

HTTP/2 and HTTP/3 use binary framing and pseudo-headers to represent request metadata. These protocols enforce specific rules regarding pseudo-header ordering, header names, connections, and translation to HTTP/1.1.

In multi-protocol architectures:

- Identify client-to-edge and edge-to-backend protocols.
- Verify how proxies translate pseudo-headers into the request line and `Host`.
- Reject invalid pseudo-headers or disallowed ordering.
- Ensure connection-specific headers are not improperly forwarded.
- Check `Content-Length` and framing handling after translation.
- Keep proxies and servers updated per vendor advisories.
- Test parser consistency with a test suite in an approved environment.

A configuration working properly for HTTP/1.1 does not guarantee equivalent behavior when clients use HTTP/2 or HTTP/3. Verify each active protocol path and translation point.

## 15. Logging, observability, and header data protection

Logging headers aids troubleshooting routing, errors, and abuse, yet logging all request headers can expose tokens, cookies, personal identifiers, and internal details.

Design logging via allowlists:

| Data | Handling |
|---|---|
| Normalized `Host` | Log if needed for routing and investigation |
| `User-Agent` | Log with bounds, considering personal data and length |
| `X-Request-ID` / `traceparent` | Log for event correlation; validate format |
| Forwarded metadata | Log only values verified from trusted sources per policy |
| `Authorization` | Never log values; optionally log auth scheme type |
| `Cookie` | Never log values; log only necessary state |
| `Referer` | Mask query strings or strip if sensitive data may be present |
| Custom headers | Log only when classified and justified |
| Parser errors | Log error category, processing layer, and request ID |

Additional measures:

- Apply redaction at every log, trace, and telemetry collector.
- Control log access permissions and retention periods.
- Avoid dumping raw headers in exceptions or production debug modes.
- Generate correlation IDs at trusted boundaries when clients supply untrusted values.
- Retain sufficient metadata to analyze cross-layer discrepancies without storing secrets.
- Alert when unexpected headers or internal headers arrive from client sources.

## 16. Header review and testing workflow

A thorough review combines configuration, source code, documentation, and scoped testing.

### Step 1: Define scope

Specify approved domains, hostnames, environments, protocols, entry points, proxies, and gateways. Define request types, test accounts, and rate limits. Do not expand into third-party systems merely because they appear in headers or redirects.

### Step 2: Gather baseline

Document supported request headers from documentation and configs. Collect samples from masked logs or approved test requests. Classify client-supplied headers versus proxy-generated headers.

### Step 3: Trace consumers

Locate where the application reads `Host`, `Forwarded`, `Authorization`, `Cookie`, `Origin`, `Content-Type`, and custom headers. Determine which headers drive routing, tenant selection, authentication, authorization, caching, or response generation.

### Step 4: Reconcile across layers

Compare how CDN, WAF, reverse proxy, gateway, and backend handle:

- Missing or invalid headers.
- Duplicate headers.
- Case variations in values.
- `Host` or forwarded metadata outside allowlists.
- Requests translated across HTTP/2, HTTP/3, and HTTP/1.1.
- Headers exceeding size limits.
- `Content-Length` and `Transfer-Encoding` per framing rules.

### Step 5: Safe testing

In approved environments, use benign requests to verify policy: valid hosts accepted, invalid hosts rejected, clients unable to spoof trusted proxy metadata, credentials absent from logs, and oversized headers handled consistently.

Do not attempt request desynchronization, auth bypass, cross-tenant access, or load generation on production without explicit approval. For parser differentials or request smuggling, prioritize test harnesses and staging configured close to production.

### Step 6: Document and remediate

Each finding must record affected headers, handling components, data sources, evidence, impact, owner, and recommendations. Distinguish misconfigurations, parser discrepancies, and application misuse of headers.

## 17. Example: protecting trusted proxy headers

Suppose an application sits behind a CDN and reverse proxy. The application needs the client IP for rate limiting and the original scheme to build HTTPS redirects. Clients could send arbitrary `X-Forwarded-For` and `X-Forwarded-Proto` values if the edge does not handle them.

Safe design:

~~~mermaid
flowchart TD
    C[Client request] --> E[CDN edge]
    E -->|Strip client supplied forwarding headers| P[Reverse proxy]
    P -->|Set trusted client address and scheme| G[API gateway]
    G -->|Accept only from trusted proxy range| A[Application]
    A --> R[Rate limit and URL generation]
    G --> L[Audit log with sanitized metadata]
    A --> L
~~~

Implementation steps:

1. The edge accepts only valid hostnames and strips client-supplied forwarding headers.
2. The edge records connection metadata per config and forwards to the next proxy.
3. The reverse proxy trusts connections only from configured topology sources.
4. The gateway validates proxy source, normalizes metadata, and rejects ambiguous requests.
5. The application uses trusted metadata from the gateway solely for defined purposes.
6. Rate limiting never uses IP headers supplied directly by clients.
7. Security-sensitive URLs use configured canonical public base URLs rather than arbitrary `Host` or `X-Forwarded-Host`.
8. Logs retain only necessary metadata and never store `Authorization` or `Cookie`.

If a new proxy is introduced, review the trusted-hop list and client IP extraction logic. Never widen trust ranges to allow all internal addresses blindly.

## 18. HTTP request header review checklist

- [ ] Headers are inventoried across CDN, WAF, proxy, gateway, and application.
- [ ] Source, consumer, and purpose are identified for every sensitive header.
- [ ] `Host` and `:authority` are validated against valid hostname lists.
- [ ] The application does not use arbitrary `Host` values to construct security-sensitive URLs.
- [ ] `Forwarded` and `X-Forwarded-*` are trusted only from designated proxies.
- [ ] The edge strips or overwrites client-supplied forwarding headers.
- [ ] `Authorization` and `Cookie` do not appear in logs or traces.
- [ ] Session cookies have appropriate attributes and scope.
- [ ] `Origin` and Fetch Metadata act only as supplementary signals, not authentication replacements.
- [ ] CORS does not allow arbitrary origins with credentials.
- [ ] `Content-Length` and `Transfer-Encoding` are parsed consistently.
- [ ] Duplicate or ambiguous headers are handled under explicit policies.
- [ ] Custom headers cannot grant roles or select tenants solely from client input.
- [ ] Header values reflected into responses are validated and properly encoded.
- [ ] Cache keys include headers that genuinely affect responses.
- [ ] Header sizes, counts, and timeouts are bounded across all layers.
- [ ] HTTP/2 and HTTP/3 are tested at protocol translation points.
- [ ] Logs have allowlists, redaction, owners, and retention limits.
- [ ] Testing stays within approved scope, limits, and environments.
- [ ] An update process exists when changing proxies, gateways, frameworks, or auth flows.

## 19. Common mistakes

**Trusting all X-Forwarded-For values.** Clients can supply this header themselves. Use only metadata generated or verified by proxies in the trusted chain.

**Using Host to build sensitive links.** `Host` can be controlled by clients. Use configured canonical base URLs and hostname allowlists.

**Treating CORS as authentication.** CORS primarily governs browser response reading. APIs still require authentication, authorization, and appropriate CSRF defenses.

**Joining all duplicate headers with commas.** Semantics vary per header. Define per-header policies and reject ambiguity on sensitive headers.

**Validating only at the edge.** Backends may be reachable internally or through another proxy. Each layer must verify trust sources and processing policies.

**Logging all request headers.** `Authorization` and `Cookie` can expose credentials. Use allowlists and redaction at every collection point.

**Ignoring HTTP/2 and HTTP/3.** Protocol translation can alter framing and header representation. Test every protocol path.

**Using custom headers as proof of privilege.** Client-supplied `X-Tenant-ID` or `X-Role` does not prove permission. Derive permissions from verified identity and policy.

**Allowing oversized headers or unlimited field counts.** This increases resource exhaustion risk. Enforce consistent limits and monitor parser errors.

**Skipping user-context cache tests.** Cache keys missing headers can leak responses across users or tenants. Test caching across differing contexts.

## 20. Required outputs

A request header review should produce:

1. **Header registry:** name, source, consumers, purpose, trust level, and handling rules.
2. **Header flow diagram:** how headers traverse CDN, WAF, proxy, gateway, and application.
3. **Trust matrix:** which proxies are trusted, which headers are regenerated, and how sources are verified.
4. **Security-usage matrix:** how headers affect routing, authentication, authorization, caching, or logging.
5. **Parser test results:** handling of missing, duplicate, malformed, oversized headers, and protocol translation.
6. **Cache and data assessment:** which headers influence responses, cache keys, and potentially logged data.
7. **Findings list:** evidence, impact, priority, owner, and recommendations.
8. **Test scope:** hostnames, environments, protocols, limits, and permitted actions.
9. **Tracking plan:** configuration changes, proxy versions, frameworks, and header policies.

When these outputs are maintained, teams know which headers are client-controlled, which are produced by trusted infrastructure, and which components use them for security decisions. This forms the foundation for reducing metadata spoofing, parser discrepancies, credential exposure, contextless caching, and unintended routing in the web attack surface.
