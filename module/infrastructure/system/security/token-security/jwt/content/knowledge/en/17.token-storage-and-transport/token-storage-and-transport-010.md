# Proxies, Browser History, Referrer, and Token Leakage Points

> **Chapter:** Storage and Transport  
> **Scope:** Security – JSON Web Token (JWT), part of module SECURITY_TOKEN_SECURITY_JWT. Focuses on token leakage during transit, redirects, logging, and system observability; applies generally to HTTP, browsers, and intermediary infrastructure, independent of any programming language or framework.

## 1. Where Can Tokens Be Exposed?

A JWT is typically treated as a bearer credential: anyone possessing the token and able to send it to an appropriate resource server can exercise the privileges it represents within its granted lifetime and scope. Thus, protecting the JWT's signature and encryption is not enough. You must also protect **the token's transit path** from client to resource server and every copy created along the way.

Tokens can appear in many places outside the request intended by the application:

- URLs, query strings, or fragments.
- Browser history, bookmarks, tab restore, clipboard, and browser sync data.
- The HTTP `Referer` header during navigation or resource loading.
- Reverse proxies, load balancers, CDNs, WAFs, and API gateways.
- Access logs, application logs, debug logs, audit logs, and error reports.
- APM, distributed tracing, crash reporting, and analytics.
- Redirect responses, error pages, third-party scripts, or pixels.
- Cookie/header forwarding between services.
- Caches, message brokers, support bundles, packet captures, or backups.

A token exposed at any point can still be used while valid. An attacker does not need to break the JWT signature if they can obtain an intact bearer token.

**Principle:** transmit tokens over appropriate channels, keep credentials out of URLs, restrict which components can see tokens, and strip or mask tokens from logs/traces/analytics.

## 2. Keep Access Tokens Out of URLs

### 2.1. Why Are Query Strings Dangerous?

Insecure example:

~~~text
https://api.example.test/invoices?access_token=eyJhbGciOi...
~~~

Query strings are commonly stored or observed across multiple tiers:

- Browsers store URLs in history and may sync history.
- Proxies, gateways, WAFs, and web servers commonly record the request target, including query strings.
- Analytics, monitoring, and error-reporting may collect full URLs.
- URLs can be copied, shared via chat, bookmarked, or appear in screenshots.
- When a page navigates or loads other resources, the source URL may appear in `Referer` depending on referrer policy.

RFC 6750 §2.3 describes passing bearer tokens in URI query parameters yet advises against using it because URLs are likely to be logged. RFC 9700 §4.3.2 states a stricter requirement for OAuth clients: they **MUST NOT** pass access tokens in URI query parameters.

### 2.2. Using the Authorization Header

For HTTP bearer tokens, the standard method is:

~~~http
GET /v1/invoices HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

The `Authorization` header keeps tokens out of URLs and reduces the chance of tokens appearing in browser history or referrers. However, headers can still be logged by proxies, gateways, WAFs, APMs, or debug tooling if request capture is configured too broadly.

Therefore:

- Send tokens only to the intended origin over HTTPS.
- Do not automatically forward `Authorization` to other origins.
- Redact this header at every logging and tracing layer.
- Never put token values in exceptions, metric labels, or internal URLs.
- Restrict request header read access in intermediate components.

### 2.3. Fragments Are Not an Absolute Safe Alternative

Example:

~~~text
https://client.example.test/callback#access_token=...
~~~

The fragment after `#` is not sent in the HTTP request target to the web server. Even so, a fragment can still:

- Appear in browser history.
- Be read by JavaScript via `window.location.hash`.
- Be read by third-party scripts running on the same page.
- Appear in clipboards, screenshots, browser sync, or client-side diagnostic tools.
- Be recorded in browser-side telemetry if the application collects full URLs.

RFC 9700 §4.3.2 also notes that access tokens returned via the implicit flow can appear in browser history as fragments. Moving a token from the query to the fragment should not be treated as a substitute for a safer OAuth flow.

For OAuth, prefer the Authorization Code flow with PKCE and keep access tokens out of URLs. When receiving authorization responses, follow exact response modes and anti-replay/mix-up measures per the chosen profile.

## 3. Browser History, Bookmarks, and Browser Data

### 3.1. Sensitive URLs Can Outlive the Request

If an access token, authorization code, or other credential appears in a URL, it can be stored in:

- Browsing history.
- Recent tabs lists and session restore.
- Bookmarks or user-created shortcuts.
- Synced data across multiple devices.
- The clipboard when copying the URL.
- Screenshots, screen recordings, or user support tools.
- Browser extensions with tab/URL read permissions.
- Crash reports or web application telemetry.

Removing the token from the address bar after page load does not guarantee all copies have vanished. Browser history, proxy logs, or telemetry may have already captured the URL earlier.

### 3.2. Redirecting to a Clean URL Is Only a Mitigation

In some callbacks, the application may need to read an authorization code or response parameters before navigating the user to a clean URL.

Conceptual flow example:

~~~text
GET /oauth/callback?code=<authorization-code>&state=<state>
    |
    | verify state, process code per protocol
    v
302 Location: /account
~~~

After the redirect, the address bar displays `/account`. That does not reliably erase the callback URL from browser history or logs already written before the redirect.

When handling callbacks:

- Keep the callback page minimal; do not load analytics, ads, pixels, or unnecessary scripts.
- Set a strict referrer policy on the callback.
- Never render codes/tokens into HTML or error messages.
- Replace the current URL with a clean URL after successful handling when suitable for the app.
- Ensure authorization codes are single-use, short-lived, and bound to client/PKCE per OAuth profile.
- Do not log full callback URLs.

Do not rely on redirects or client-side URL replacement as a substitute for keeping credentials out of URLs in flow design.

### 3.3. Browser-Side Measures

- Never put access tokens or refresh tokens in query strings.
- Limit browser extension permissions; avoid installing untrusted extensions on devices handling sensitive accounts.
- Avoid collecting full `location.href` in analytics and error telemetry.
- Never put tokens into displayed content, shareable links, QR codes, or error messages.
- Use minimal callback pages without loading third-party resources unless required.
- Instruct users not to share URLs containing authorization codes or credentials.
- For sensitive pages, consider `Cache-Control: no-store`; note that this directive does not clear browser history or previously generated logs.

## 4. Referer and Referrer-Policy

### 4.1. What Is Referer?

`Referer` is an HTTP request header indicating the source URL that led to the current request. The header name in HTTP is spelled `Referer` (with one 'r'), while the browser policy header is spelled `Referrer-Policy`.

When a page navigates to another page or loads resources like images, scripts, fonts, or iframes, the browser may send referrer information. Depending on policy, the referrer can include origin, path, and query string of the source page.

If the source URL contains credentials in its query string, certain configurations can cause those credentials to appear in requests to other resources.

### 4.2. Important Referrer-Policy Settings

| Policy | Information Sent | Notes |
|---|---|---|
| `no-referrer` | Sends no `Referer`. | Minimizes referrer leakage. |
| `same-origin` | Sends full URL minus fragment and userinfo for same-origin requests; sends nothing to other origins. | Can still expose path/query within the same origin. |
| `strict-origin` | Sends origin only when destination security level matches; sends nothing when downgrading from HTTPS to insecure targets. | Omits path/query. |
| `strict-origin-when-cross-origin` | Same-origin: may send full URL minus fragment/userinfo; cross-origin: sends origin only when security permits. | Common default today, yet full URL can still be sent on same-origin requests. |
| `unsafe-url` | May send source URL including path/query even to other origins. | Never use on sensitive pages. |

Common misconception: `strict-origin-when-cross-origin` does not always strip query strings. On same-origin requests, this policy sends the full URL minus fragment and username/password info. Consequently, if a page URL has a token in its query, same-origin requests to other resources can carry that query in `Referer`.

The W3C Referrer Policy defines the exact behavior of each policy. On pages handling credentials or sensitive callbacks, you can set:

~~~http
Referrer-Policy: no-referrer
~~~

If the app needs referrers for navigation analytics, pick the narrowest policy that satisfies requirements and strictly keep tokens out of URLs.

### 4.3. Where Can the Policy Be Set?

Apply via an HTTP response header:

~~~http
HTTP/1.1 200 OK
Referrer-Policy: no-referrer
Content-Type: text/html
~~~

Or via HTML metadata:

~~~html
<meta name="referrer" content="no-referrer">
~~~

For an individual link:

~~~html
<a href="https://external.example.test/" rel="noreferrer">Open external page</a>
~~~

Response headers are generally easier to enforce consistently across an entire page. Verify actual policy behavior in browsers and script-initiated requests; policies can be set at the document level or adjusted per request.

### 4.4. Referrer-Policy Does Not Replace Clean URLs

Even when using `no-referrer`, tokens in URLs can still appear in:

- Browser history and bookmarks.
- The request URL to the first server.
- Reverse proxies and access logs.
- Client-side analytics or telemetry.
- Screenshots, clipboards, and browser sync.

Therefore, the priority order is **keep tokens out of URLs first**, then apply `Referrer-Policy` as an additional mitigation layer.

## 5. Redirects and Third-Party Resources

### 5.1. Redirect Chains

A redirect can take the browser across multiple origins:

~~~text
Client
  -> Authorization Server
  -> Application Redirect URI
  -> Landing Page
  -> Third-party analytics
~~~

Parameters in callback URLs may be stored in history, logged at each proxy, or sent as a referrer on subsequent requests depending on policy.

Risk increases when:

- The redirect URI permits forwarding to arbitrary URLs.
- The callback page loads third-party scripts or images.
- The URL holds an authorization code or token.
- The landing page records full URLs into analytics.
- A subsequent redirect sends the user to an uncontrolled origin.

The OAuth Security BCP requires exact redirect URI matching under RFC 9700 rules and prohibits open redirectors accepting arbitrary target URLs from query parameters. Never let untrusted client-supplied redirect parameters decide where credentials are sent.

### 5.2. Third-Party JavaScript and Embedded Resources

A page may load:

- Analytics scripts.
- Tag managers.
- Advertising pixels.
- Chat widgets.
- External fonts, images, videos, or iframes.
- Error monitoring and session replay.

If a page handles tokens or authorization callbacks, every third-party script is a component able to observe page data within its execution privileges. A script running in the same origin can read the DOM and JavaScript values exposed by the app; scripts with `location` access can read query/fragment values depending on context.

Countermeasures:

- Do not load third-party scripts on callback pages or credential-displaying pages unless strictly required.
- Use Content Security Policy to restrict script, frame, connect, and image sources.
- Audit third-party script changes and use Subresource Integrity where appropriate.
- Never place tokens in the DOM, data attributes, analytics events, or session replay.
- Never pass full URLs into analytics.
- Set `Referrer-Policy: no-referrer` on sensitive pages.

CSP and SRI help constrain script sources and integrity, yet do not replace keeping tokens inaccessible from unnecessary JavaScript.

## 6. Reverse Proxies, Load Balancers, CDNs, WAFs, and API Gateways

### 6.1. Why Can Intermediary Infrastructure See Tokens?

In typical architectures, requests traverse multiple components before reaching the application:

~~~mermaid
flowchart LR
    A["Browser / Client"] --> B["CDN / WAF"]
    B --> C["Load Balancer"]
    C --> D["Reverse Proxy / API Gateway"]
    D --> E["Application"]
    E --> F["JWT Validator"]
~~~

TLS protects data in transit between TLS termination points. However, at each component terminating TLS, requests can be read and processed in plaintext, including:

- URLs and query strings.
- The `Authorization` header.
- `Cookie` and certain custom headers.
- Request bodies if the system logs bodies or inspects content.
- Response headers like `Set-Cookie` or response bodies if captured.

If a proxy terminates TLS and opens a new TLS connection upstream, the proxy can still inspect data between the two legs.

### 6.2. Places That Commonly Log Tokens

| Component | Data That May Be Logged | Required Controls |
|---|---|---|
| CDN | URL, query, request headers, cache keys, security events. | Never cache credentials; redact queries/headers; restrict log access. |
| WAF | Request URI, headers, rule matches, body samples. | Mask `Authorization`, `Cookie`, token parameters, and sensitive data. |
| Load balancer | Request line, headers, backend selection, trace metadata. | Disable sensitive header logging; log allowlisted fields only. |
| Reverse proxy | Request target, forwarded headers, upstream requests/responses. | Redact tokens and avoid full request/response dumps. |
| API gateway | Authorization context, policy decisions, requests/responses. | Never store raw tokens; log verification outcomes and normalized subjects as needed. |
| Application | Headers, URLs, exceptions, debug output. | Never log credentials; never echo tokens in errors. |
| Service mesh | Header capture, access logs, trace spans. | Configure header allowlists/denylists; audit default telemetry. |

### 6.3. Do Not Automatically Forward Authorization to All Upstreams

A proxy or gateway may receive a token from a client and call another service. Do not forward the raw `Authorization` header to every upstream by default.

- Forward only to services that require that token and are authorized to receive it.
- If downstream services need distinct credentials, use token exchange or an appropriate service-to-service mechanism.
- Strip sensitive headers before forwarding to unrelated origins.
- Never copy tokens into `X-Forwarded-*` or custom headers for "debugging convenience."
- Sanitize client-supplied headers to prevent spoofing trusted metadata.
- Ensure logs at both the gateway and upstream services are redacted.

Just because a proxy is authorized to see a token does not mean every downstream component needs that privilege.

## 7. Logs, Tracing, APM, and Analytics

### 7.1. Where Can Tokens Leak into Logs?

Observability systems routinely collect requests for troubleshooting and performance measurement. Tokens can show up in:

- Access logs recording request lines and queries.
- Debug logs printing full request headers.
- Exception messages containing URLs or request objects.
- Trace span attributes like `http.url`, `url.full`, `http.request.header.authorization`.
- APM transaction snapshots.
- WAF forensic samples.
- Crash reports and browser telemetry.
- Analytics events containing `location.href`.
- Support bundles or incident diagnostic dumps.

Application logs are not the only place requiring redaction. Inspect every collector, exporter, dashboard, archive, backup, and destination receiving telemetry.

### 7.2. Fields to Strip or Mask

Sensitive fields should be stripped, masked, or replaced with non-reusable values:

- `Authorization` and headers carrying bearer tokens.
- `Cookie`, `Set-Cookie`, and session identifiers.
- Query parameters such as `access_token`, `refresh_token`, `id_token`, `token`, `code`.
- OAuth `state`, `code_verifier`, or authentication transaction details.
- Request/response bodies containing credentials.
- Full callback URLs if they hold codes or sensitive data.

Prefer configuring an **allowlist of permitted log fields** rather than logging everything and trying to mask known fields. Allowlisting reduces risk when the application introduces a new parameter not yet recognized by a redaction pipeline.

The OWASP Logging Cheat Sheet recommends against directly logging access tokens and session identification values; when correlation is needed, use masked, sanitized, or hashed values per policy.

### 7.3. Correlation IDs Instead of Tokens

To correlate logs across services, use a random correlation ID or trace ID—never use a bearer token as a request ID.

Safe log example:

~~~json
{
  "event": "jwt_validation_failed",
  "request_id": "req-8f19d3",
  "endpoint": "/v1/invoices",
  "reason": "INVALID_TOKEN",
  "issuer": "trusted-issuer-a",
  "duration_ms": 12
}
~~~

Never log the full token, authorization header, or plaintext. If correlating events for the same token is needed during investigations, compute an HMAC fingerprint using a protected, dedicated log key. Fingerprints assist correlation only—they are not proof of token verification and should not be used as high-cardinality metric labels.

### 7.4. Restrict Access to Logs and Traces

- Only teams that need them should read logs containing security metadata.
- Enforce access control, access auditing, and retention limits.
- Protect logs in transit to centralized logging systems.
- Audit APM/analytics vendors and data residency locations.
- Disable request/response body capture unless needed.
- Verify whether exports, backups, and support bundles retain sensitive data.
- Maintain a runbook for tokens leaked into logs: revoke tokens, restrict access, and purge/expire copies per retention policy.

## 8. Cookies and Header Forwarding

Tokens may travel in headers or cookies depending on architecture. Both require protection at the proxy and application layers.

### 8.1. Authorization Header

If using bearer tokens in `Authorization`:

- Send over HTTPS only.
- Exclude the header from access logs, traces, and analytics.
- Never forward across untrusted domains/origins.
- Never copy the header into error reports or diagnostic dumps.
- Minimize the number of TLS-terminating components permitted to read the token.

### 8.2. Cookies

If the system puts tokens or session credentials in cookies, browsers may automatically send cookies according to domain/path and cookie attributes.

Attributes requiring review:

- `Secure`: sends cookie only over secure channels.
- `HttpOnly`: blocks normal JavaScript from reading cookies.
- `SameSite`: partially governs cookie sending in cross-site contexts.
- `Domain` and `Path`: narrow cookie transmission scope.
- `Max-Age`/`Expires`: bound retention lifetime.

These attributes do not stop proxies or servers receiving the cookie from logging it. Hence `Cookie` and `Set-Cookie` must also be redacted. Automatically sent cookies also introduce CSRF risks if the design lacks appropriate defenses.

### 8.3. Header Forwarding and Trust Boundaries

When proxies forward requests:

- Define which headers are preserved, stripped, or regenerated.
- Do not trust client-supplied `X-Forwarded-For`, `X-Forwarded-Host`, `X-Forwarded-Proto` unless normalized by trusted proxies.
- Do not forward `Authorization` or `Cookie` to upstreams that do not need them.
- Strip diagnostic or internal headers spoofed by clients.
- Use TLS between hops when sensitive data traverses the network.
- Document explicitly which components terminate TLS and which are authorized to inspect tokens.

## 9. Caches and Temporary Stores

Tokens or URLs containing tokens can be unintentionally stored in caches or intermediate queues.

Examine:

- Browser caches and history.
- CDN cache keys containing query strings.
- Reverse proxy caches.
- Shared caches across users.
- Service worker caches.
- Application or HTTP client library caches.
- Message brokers, retry queues, and dead-letter queues.
- Database snapshots, backups, and support exports.

For responses carrying authentication details or sensitive data, consider `Cache-Control: no-store` per protocol and threat model. Never build cache keys from bearer tokens and store tokens in metadata. Never place tokens into message names, routing keys, or dead-letter reasons.

`no-store` is a directive for HTTP caches, not a command erasing every copy. It does not clear browser history, access logs, traces, or data already collected by third parties.

## 10. Designing a Low-Leakage Token Transport Flow

Example API flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy/Gateway
    participant A as Application
    participant V as JWT Validator
    participant R as Resource

    C->>P: HTTPS request + Authorization: Bearer token
    Note over P: Redact Authorization in access logs
    P->>A: Forward only to authorized upstream
    Note over A: Do not log token in logs/traces
    A->>V: Verify token in memory
    V-->>A: Verified claims or generic error
    A->>R: Enforce policy/authorization
    R-->>C: Response containing no token
~~~

Principles:

1. Client sends the token in the `Authorization` header over HTTPS.
2. Proxy forwards the header only to upstreams needing to verify the token.
3. Proxy and application redact the header before logging or tracing.
4. Validator verifies the token in memory without storing raw tokens in caches/logs.
5. Application enforces authorization based on claims and current policy.
6. Responses do not echo tokens or credential material.
7. Monitoring uses request IDs/trace IDs instead of tokens.

For OAuth browser flows, use Authorization Code with PKCE; keep access tokens out of URLs. Callback pages avoid unnecessary third-party resources and apply an appropriate `Referrer-Policy`.

## 11. Responding When a Token Is Found Exposed

When a token is discovered in URLs, logs, traces, or third-party systems:

1. **Identify credential type:** access token, refresh token, authorization code, or session cookie.
2. **Determine scope:** which tokens, subjects/clients/issuers, start time, and which systems received the data.
3. **Assess usability:** expiration, audience, scope, sender constraint if any, and whether the token is still active.
4. **Revoke appropriately:** revoke the token/session/token family or related keys based on incident scope.
5. **Stop ongoing leakage:** fix URL construction, proxy logging, referrer policy, APM capture, or analytics.
6. **Contain copies:** restrict log/trace read access, and delete or expire data per policy and legal requirements.
7. **Check for unauthorized use:** inspect requests using the token from unusual sources or times.
8. **Re-issue credentials:** only after the root cause of exposure is fixed and account status is verified.
9. **Verify:** re-test end-to-end to ensure new tokens never appear in URLs, logs, or traces.

Do not merely remove the token from the current URL and consider the incident resolved. Copies may persist in browser history, proxy logs, telemetry, backups, or third-party systems.

## 12. Pseudocode for Redaction Before Logging

The following pseudocode illustrates principles for filtering sensitive data before logging. It does not represent a specific library API.

~~~text
function build_safe_request_log(request, correlation_id):
    safe_headers = allowlist_headers(
        request.headers,
        ["content-type", "accept", "user-agent", "x-request-id"]
    )

    return {
        "request_id": correlation_id,
        "method": request.method,
        "path": path_only(request.url),
        "headers": safe_headers,
        "authorization": "[REDACTED]",
        "cookie": "[REDACTED]"
    }

function log_validation_result(result, correlation_id):
    write_log({
        "event": "jwt_validation",
        "request_id": correlation_id,
        "outcome": result.safe_outcome,
        "reason_code": result.internal_reason_code
    })
~~~

In real implementations:

- Prefer allowlisting essential headers and URL fields.
- Do not rely solely on redacting a fixed list of query parameters if the app might introduce new credential parameter names.
- Never log raw request objects or exceptions containing request URLs.
- Ensure redaction occurs before data is shipped to collectors.
- Test redaction across proxies, applications, APMs, WAFs, and analytics; do not test just a single logger.
- Internal `reason_code` values should not be returned verbatim to clients.

## 13. Token Leakage Test Matrix

| Case | Expected Result |
|---|---|
| Access token sent in `Authorization` header over HTTPS. | Handled per policy; header never appears in logs/traces. |
| Access token appears in query string. | Clients/endpoints reject this transport; request denied or handled per security policy. |
| Callback page contains authorization code in query. | Minimal callback, no third-party scripts loaded, redacted logs, and code processed once. |
| Source URL has sensitive query and page uses `strict-origin-when-cross-origin`. | Test confirms same-origin requests can still carry full referrer; do not rely on this policy to protect URL tokens. |
| Sensitive page uses `Referrer-Policy: no-referrer`. | Requests originating from the page omit `Referer`. |
| Redirect from callback to clean URL. | Token/code does not appear in logs; verify browser history and callback handling separately. |
| CDN/WAF logs request URI. | Sensitive query parameters are omitted or stripped. |
| Reverse proxy logs request headers. | `Authorization`/`Cookie`/`Set-Cookie` are redacted. |
| APM captures HTTP spans. | No bearer tokens, cookies, or URL query credentials in span attributes. |
| Analytics collects page URLs. | Sensitive queries/fragments are not transmitted. |
| Third-party script runs on callback page. | No unnecessary scripts present; CSP and referrer policy mitigate risk. |
| Cookie holds session credential. | Proper cookie flags applied and cookie values absent from logs. |
| Cache receives sensitive response. | Cache policy configured appropriately; credentials are not unintentionally stored. |
| Token leaked into logs. | Procedures exist to revoke, restrict access, and handle copies. |
| Multiple proxy tiers log concurrently. | Redaction verified at every tier, not only at the application. |

## 14. Design and Operations Checklist

- [ ] Do not pass access tokens or refresh tokens in URI query parameters.
- [ ] Do not use fragments as a long-term token store.
- [ ] Use the `Authorization` header over HTTPS or a profile-permitted credential transport.
- [ ] Callback pages load no unnecessary third-party scripts/analytics.
- [ ] Configure appropriate `Referrer-Policy`; consider `no-referrer` on sensitive pages.
- [ ] Do not rely on redirects or `history.replaceState` to erase all URL copies.
- [ ] CDN, WAF, load balancers, proxies, and gateways redact sensitive queries/headers.
- [ ] `Authorization`, `Cookie`, and `Set-Cookie` never appear in logs/traces.
- [ ] APM, analytics, crash reporting, and session replay collect no credentials.
- [ ] Never forward tokens to unnecessary or untrusted upstreams.
- [ ] Configure `Secure`, `HttpOnly`, `SameSite`, and proper `Domain`/`Path` scope when cookies are used.
- [ ] Apply appropriate cache policies to sensitive responses.
- [ ] Logs use correlation IDs instead of tokens.
- [ ] Maintain an exposed-token runbook and run end-to-end tests across the entire path.

## 15. Self-Check Questions

1. Why can an access token in a query string leak even when the request uses HTTPS?
2. What information can browser history and fragments retain?
3. How do fragments differ from query strings regarding transmission in HTTP requests?
4. Why can `strict-origin-when-cross-origin` still send queries in `Referer` on same-origin requests?
5. When should `Referrer-Policy: no-referrer` be used?
6. Why does redirecting to a clean URL not reliably erase browser history and proxy logs?
7. Under what circumstances can a reverse proxy or WAF see a token?
8. Why do APM and distributed tracing require dedicated redaction?
9. Why should the `Authorization` header not be forwarded to every upstream?
10. What can and cannot `Cache-Control: no-store` protect?
11. When a token leaks into logs, why should revocation be considered rather than merely deleting logs?
12. Which tiers must be tested to prove tokens do not appear in URLs, `Referer`, logs, and traces?

## 16. References

- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer token transmission via `Authorization` header and warnings on URI query parameters (§2.1, §2.3).
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): credential leakage via browser history (§4.3), prohibition on transmitting access tokens in URI query parameters (§4.3.2), protecting redirect-based flows, and open redirectors.
- [W3C Referrer Policy](https://www.w3.org/TR/referrer-policy/): `no-referrer`, `same-origin`, `strict-origin-when-cross-origin`, `unsafe-url` policies, and the Referer generation algorithm.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data that should never be logged directly, including access tokens and session identifiers.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): semantics of HTTP request headers, including `Referer`.
