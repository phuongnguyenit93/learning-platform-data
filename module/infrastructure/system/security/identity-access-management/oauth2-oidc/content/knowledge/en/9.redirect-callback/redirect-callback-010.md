# Preventing Codes from Being Recorded in Analytics, Referrer, and Access Logs

In the Authorization Code Flow, the Authorization Server typically redirects the browser to the callback with `code` and `state` in the URL. An authorization code is short-lived, single-use, and bound to the client and redirect URI; PKCE further requires the matching `code_verifier` during code exchange. Nevertheless, the code remains sensitive data while the transaction is in flight. If the callback URL is captured in analytics, transmitted in the HTTP `Referer` header, or stored with its full query string in access logs, multiple systems and operators may gain visibility into the login transaction.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module focuses on distinguishing OAuth 2.0 used for authorization from OpenID Connect used for authentication, and covers authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications. The content applies at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## 1. Why Must Callback URLs Be Protected?

An authorization response might look like this:

```text
https://planner.example.test/oauth/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj
```

Components to note:

- `code` is the authorization code used to obtain tokens. Anyone possessing the code can try exchanging it if they also satisfy the client's bindings, such as the PKCE verifier or confidential client authentication.
- `state` binds the callback to the initiated authorization request and helps prevent CSRF. It is not an access token, yet should still be protected because it can reveal transaction linkage or aid activity correlation.
- Other parameters such as `error_description`, `session_state`, or `iss` may carry diagnostic details or authentication context. Never log the entire query string merely because some fields are not credentials.

URLs are frequently copied across many layers before a request reaches the application: browser, CDN, load balancer, reverse proxy, WAF, web server, middleware, application, APM, error tracker, and analytics tools. A single layer logging full request URLs can persist `code` even when the application itself avoids logging it intentionally.

Authorization codes are typically short-lived and single-use, but that is no excuse to relax protection. If a code leaks before the client exchanges it, another party can attempt to exploit it. PKCE substantially reduces the likelihood of a stolen code being exchanged if the attacker lacks the verifier; however, PKCE does not stop URL collection, does not scrub existing log entries, and does not replace callback protection.

## 2. Three Common Leakage Paths

| Leak Source | Data That May Be Collected | Example |
|---|---|---|
| Analytics and tracking tools | Full URL, query string, page location, event properties, session replay, and breadcrumbs | An analytics script running on the callback page sends the URL containing `code` to an external platform. |
| HTTP `Referer` | Source URL or part of the URL depending on Referrer Policy and navigation context | Callback loads a third-party image, script, or pixel; the browser may send the callback URL in the `Referer` header. |
| Access logs and telemetry | Request target, query string, request body, headers, trace/span attributes, and errors | CDN or reverse proxy logs `$request`/full URL; APM automatically captures HTTP requests. |

These three sources are independent. Disabling analytics on the callback page does not stop a proxy from logging query strings. Configuring access logs to omit queries does not stop the browser from sending the URL in `Referer`. Each layer along the callback's entire path must be addressed.

## 3. Keep Analytics and Third-Party Scripts Out of the Callback

The callback should be a minimal endpoint executing only the steps required to finish the OAuth/OIDC transaction. Avoid initializing analytics, tag managers, ads, session replay, support widgets, or third-party scripts before response processing completes.

Measures to apply:

1. **Exclude the callback from tracking:** do not emit page views or events containing the raw callback URL.
2. **Load no third-party scripts:** the callback needs no pixels, fonts, images, iframes, or scripts from other domains to exchange a code.
3. **Disable session replay:** do not record DOM, URLs, interactions, or page contents on the callback or sensitive authentication pages.
4. **Use route names instead of URLs:** if metrics are needed, emit a static route name like `oauth_callback` with an aggregate outcome; never send queries, fragments, or tokens.
5. **Filter at ingestion:** configure analytics collectors, tag managers, and backend ingestion pipelines to strip sensitive queries before storage. Stripping parameters in the client UI alone is insufficient if the request was already captured earlier.
6. **Keep authentication data out of events:** never attach `code`, `state`, `id_token`, `access_token`, `refresh_token`, `code_verifier`, cookies, or Authorization headers to event properties.

Example of a safer analytics event:

```json
{
  "event": "oauth_callback_processed",
  "route": "oauth_callback",
  "result": "success",
  "request_id": "req-8f31c2"
}
```

This event records only the event name, normalized route, outcome, and an internal correlation ID. It records no full URL, authorization code, state, or tokens. For error analysis, record a normalized internal error code rather than the verbatim `error_description` from the callback.

### Cleaning the URL in the Browser

For browser-based applications, after reading required parameters, the app can use `history.replaceState` to replace the current URL with a clean path:

```javascript
// Illustrative example only; read and verify the callback before stripping parameters.
const cleanUrl = window.location.pathname;
window.history.replaceState({}, document.title, cleanUrl);
```

This reduces the chance that the code remains in the visible URL and active navigation history. However, it **does not erase** the request URL already sent to the server, access logs already written, analytics already collected, browser extensions that already read it, or third-party resources already loaded. Therefore, combine it with minimal callback handling, proper headers, and upstream log filtering.

## 4. Controlling HTTP `Referer`

When a browser loads resources or navigates to another page, it can send the `Referer` header identifying the source page's URL. Depending on the Referrer Policy and navigation context, the source URL may include path or query strings. If a callback URL contains an authorization code, loading an external resource before cleaning the URL can leak transaction data.

### Set a Strict Referrer Policy

For callback endpoints, a strong protective choice is sending the header:

```http
Referrer-Policy: no-referrer
```

This header instructs the browser not to send `Referer` on requests originating from the document under that policy. Set the header server-side on callback responses and sensitive authentication pages before any content or subresource loads. Meta tags can serve as an extra layer for HTML documents, but response headers are the clearer choice when controlling the server.

Other Referrer Policies such as `strict-origin-when-cross-origin` may send only the origin on cross-origin navigation, yet can still send the full URL on certain same-origin requests. For callbacks carrying authorization codes in queries, `no-referrer` avoids relying on differences between same-origin and cross-origin behavior.

### Avoid External Resources on the Callback

Never load third-party images, fonts, scripts, iframes, pixels, or stylesheets on a page currently holding a code. If navigation after sign-in is required, process the callback and redirect to a clean internal page. You may add a Content Security Policy restricting resource origins, though CSP does not substitute for keeping tracking scripts off the callback altogether.

### `noreferrer` for Links

The `rel="noreferrer"` attribute on links can suppress referrer transmission when a user clicks that specific link. This covers only that link; it does not replace a document-level Referrer Policy and does not cover requests initiated by scripts, images, or iframes.

## 5. Preventing Access Logs from Storing Sensitive Query Strings

Access logs are useful for troubleshooting and incident investigation, yet default configurations often record the full request target, including path and query. The following log entry leaks the authorization code:

```text
203.0.113.8 - - "GET /oauth/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj HTTP/1.1" 302 0
```

Do not log the full URL or raw request line for callbacks. Instead, log the normalized route and fields needed for operations:

```json
{
  "timestamp": "2026-12-04T10:15:30Z",
  "event": "http_request",
  "route": "/oauth/callback",
  "method": "GET",
  "status": 302,
  "request_id": "req-8f31c2",
  "duration_ms": 42
}
```

### Apply Across Every Infrastructure Layer

Audit and configure all components capable of logging request URLs:

- CDN and edge proxies.
- Load balancers and reverse proxies.
- Web Application Firewalls (WAF) and API gateways.
- Web servers and HTTP access loggers.
- Applications, middleware, and exception handlers.
- APM, distributed tracing, error reporting, and session replay.
- Centralized logging systems, SIEMs, and log backup archives.

Do not inspect only application logs. If a CDN already stored the full URL before the request reached the application, fixing the application logger will not remove the record at the CDN.

### Prefer Allowlists Over Blacklists

Design logs around an explicit allowlist of permitted fields: route template, method, status, duration, request ID, and normalized error code. Avoid logging raw URLs, raw query strings, request bodies, or full headers.

If the system must log certain query parameters for diagnostics, apply redaction before writing data to disk or shipping it to centralized collectors. Fields requiring removal typically include:

- `code`, `state`, `access_token`, `id_token`, `refresh_token`.
- `code_verifier`, `client_secret`, `client_assertion`.
- `session_state`, `error_description`, and other profile-specific authentication parameters.
- Session cookies and `Authorization` headers.

Do not merely mask a handful of known parameter names while logging everything else. Allowlisting is safer because protocols or providers may introduce new parameters in the future.

### Do Not Forget Request Body Logging

If using `response_mode=form_post`, response parameters travel in the HTTP request body instead of the query string. This reduces the chance of codes appearing in URLs and referrers, but bodies can still be logged by proxies, WAFs, APM, or middleware. POST callbacks also require stripping `code`, `state`, and sensitive fields before logging. Never enable full body capture on callback endpoints.

## 6. Safe Callback Workflow

A well-designed callback should execute steps in sequence:

1. Receive the request at a dedicated endpoint over HTTPS.
2. Do not initialize analytics, session replay, or third-party resources.
3. Identify the pending transaction and validate `state`; check issuer/authorization response per profile when multiple issuers exist.
4. Exchange the authorization code at the trusted token endpoint over TLS, sending `code_verifier` and client authentication if required.
5. For OIDC, verify the ID token before accepting authentication; for pure OAuth, never infer user identity solely from a successful code exchange.
6. Establish the application session or update connection state strictly per the verified result.
7. Purge single-use transaction data from memory/state store per policy.
8. Return a redirect to an allowed internal path without reflecting user-supplied target URLs.
9. Ensure responses carry appropriate anti-cache and referrer headers; the landing page receives neither code nor state in the URL.
10. Emit normalized event logs without callback parameters or tokens.

Example response after successful handling:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: no-referrer
```

`Location` should be a validated internal path. Never read an arbitrary absolute URL from `next`, `return_to`, or similar parameters and redirect to it. Redirecting to a clean page allows the browser to proceed without carrying the code in the destination URL.

For SPAs, `history.replaceState` can be used after the callback is processed. However, when the callback is handled on a backend, a 303 redirect to a clean page keeps sensitive URLs out of the user interface altogether. In both models, servers and proxies must still avoid recording the original URL.

## 7. Query Mode vs. form_post: Reducing Leakage Does Not Replace Log Controls

With `response_mode=query`, the code usually appears in the query string. This is the standard Authorization Code Flow pattern and must be protected using the controls in this lesson.

With `response_mode=form_post`, the code is sent inside an HTTP POST body. This avoids placing the code in the URL and reduces exposure via browser history or `Referer`, but carries limitations:

- Request bodies can still be logged by WAFs, reverse proxies, APM, or debug tools.
- POST callbacks interact differently with `SameSite` cookies and application CSRF protections.
- The client still must validate `state`, PKCE, and exchange the code for the right transaction.
- Full body logging must never be enabled on the callback.

Consequently, `form_post` is a response mode choice when supported by both provider and client, not a replacement for filtering analytics, referrers, and logs.

## 8. Data That Should Never Appear in Telemetry

| Data | Why It Needs Protection | Safer Alternative to Record |
|---|---|---|
| Authorization code (`code`) | Can be attempted in code exchange while valid. | Record processing outcome, never the code value. |
| `state` | Binds transactions and can aid callback correlation. | Record a separate internal request ID, never raw state. |
| Access token / ID token | Authentication credentials or identity assertions. | Record token type, configured issuer, or verification outcome if truly needed. |
| Refresh token | Can sustain access longer than access tokens. | Record rotation/refresh success or failure events, never the token. |
| PKCE `code_verifier` | Secret used to exchange the authorization code. | Record only PKCE validation outcome if safely observable. |
| Client secret/private key assertion | Client authentication credentials. | Record authentication method and outcome, never credentials. |
| Session cookies and Authorization header | May permit session continuation or API calls. | Record protected internal session ID or request ID, never cookie/header values. |
| Verbatim `error_description` | May contain internal details or user data. | Map to an internal error code and store filtered diagnostics. |

Do not use a plain hash of an authorization code or token as a default correlation ID. Hashing still creates a stable linking fingerprint across systems. Prefer a random application-generated request ID not derived from credentials.

## 9. Testing for Leakage Paths

Once configured, test in staging with a test login transaction and confirm sensitive data does not appear in any observability tier.

| Inspection Point | How to Verify | Expected Result |
|---|---|---|
| Analytics dashboard | Inspect page location, event properties, breadcrumbs, and session replay | No code, state, token, or full callback URL. |
| Browser Network panel | Observe requests issued by the callback | No third-party resource requests before URL is cleaned. |
| HTTP `Referer` | Inspect requests to same-origin and cross-origin resources during testing | No callback URL with sensitive queries sent. |
| CDN/proxy access logs | Search for callback requests in each layer's logs | Normalized route only, no query string. |
| WAF/API gateway | Inspect request logs and body capture | No callback parameters or body containing code logged. |
| Application logs | Inspect success, error, and exception paths | No code, state, token, verifier, or raw callback URL logged. |
| APM/distributed trace | Inspect span attributes, URLs, and header capture | No raw query, Authorization header, or cookies. |
| Error reporting | Trigger an error callback in a test environment | Stack traces/breadcrumbs contain no sensitive parameters. |
| Post-callback landing page | Inspect URL, cache, and referrer | Clean URL; response does not cache auth data; no referrer leakage. |

Test both successful callbacks and error callbacks, including `access_denied`, state mismatch, expired codes, and failed token exchanges. Failures often cause applications to dump full URLs or request objects for diagnostics; those are the moments most likely to produce leaks.

## 10. Responding When Codes Appear in Logs or Analytics

If an authorization code or authentication secret is found recorded in an inappropriate location:

1. Identify the layer that stored the data, the time window, downstream recipients, and who has access.
2. Restrict access to affected logs/analytics; pause log forwarding if necessary.
3. Assess whether the code is still valid or already exchanged. Authorization codes are normally short-lived and single-use, yet verify using timestamps, transaction status, and token endpoint logs.
4. If unauthorized code usage is suspected, handle tokens/grants issued from that transaction: revoke refresh tokens or grants where possible, terminate related sessions, and investigate anomalous API requests.
5. Delete or shorten retention of records containing sensitive data per retention policy and legal requirements; avoid creating extra copies while investigating.
6. Fix the configuration at the source: analytics, Referrer Policy, CDN, proxy, application logger, APM, and error reporting.
7. Run a new test transaction to confirm data is no longer recorded before closing the incident.

Do not assume deleting a log in one place deletes every copy. Data may have shipped to a SIEM, cold archive, backup system, or telemetry vendor. Identify all sinks and follow the organization's sensitive data handling procedures.

## 11. Common Implementation Mistakes

- **Stripping queries only with JavaScript:** servers, CDNs, or proxies may have already logged the URL before the script runs.
- **Disabling analytics while keeping full access logs:** infrastructure tiers can still persist authorization codes.
- **Relying on default Referrer Policy:** the callback URL could be sent in certain document-initiated requests; callbacks should use `no-referrer`.
- **Allowing third-party scripts on callbacks:** scripts can read the URL, DOM, or emit telemetry before the URL is cleaned.
- **Logging `$request` or full URLs:** query strings containing code and state are saved verbatim.
- **Filtering only known parameter names:** new parameters or provider-specific names can slip through; prefer log field allowlists.
- **Switching to form_post and enabling body logging:** the code merely moves from the URL to the request body and is still recorded.
- **Testing only the happy path:** error branches often log raw requests for debugging.
- **Assuming PKCE makes codes non-sensitive:** PKCE reduces exploitability of stolen codes, yet does not stop leakage or protect other transaction data.
- **Redirecting to user-supplied URLs:** can create open redirects and leak data post-callback.

## 12. Callback Protection Checklist

- [ ] Callback is a dedicated, minimal endpoint using HTTPS only in production web environments.
- [ ] No analytics, tag managers, pixels, session replay, or third-party scripts load on the callback.
- [ ] Analytics receives only normalized route and outcome, never URLs/queries/fragments.
- [ ] Callback and sensitive auth pages return `Referrer-Policy: no-referrer`.
- [ ] Callback returns `Cache-Control: no-store` and does not cache auth content.
- [ ] CDNs, proxies, WAFs, web servers, applications, and APM do not log sensitive queries/bodies.
- [ ] Logging uses a field allowlist; never logs raw URLs, raw request bodies, Authorization headers, or cookies.
- [ ] Redaction occurs before data is persisted or shipped to centralized systems.
- [ ] Callback verifies `state`, issuer per profile, and PKCE; codes are exchanged strictly once.
- [ ] After handling, the app redirects to a clean internal URL and reflects no external targets.
- [ ] Both success and error callbacks are tested across every logging/telemetry layer.
- [ ] Incident response procedures exist in case callback data is accidentally logged or shared.

## 13. Key Takeaways

Authorization codes and state can leak through callback URLs if analytics capture page locations, browsers send `Referer` to external resources, or infrastructure logs full request URLs. Protection must operate across all three layers: keep analytics and third-party scripts off the callback and emit only normalized events; set `Referrer-Policy: no-referrer` and redirect early to a clean URL; configure CDNs, proxies, WAFs, application loggers, and APM with allowlists that strip sensitive queries, bodies, and headers before storage. `history.replaceState` and `form_post` reduce certain leak vectors but do not replace server-side log filtering. PKCE protects code exchange yet does not turn codes or transaction metadata into publicly loggable information. Test both happy and error paths, and maintain response procedures in case sensitive data ever lands in logs or analytics.

## Standard References

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Authorization Code Grant and Redirection Endpoint.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, protecting authorization responses and credentials.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*, notes on bearer token protection.
- W3C — *Referrer Policy*, defining the `Referrer-Policy` header and browser referrer behavior.
