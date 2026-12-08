# Never put tokens in URLs or logs

Access tokens, refresh tokens, API keys, and session identifiers are authentication credentials. Anyone who obtains a valid bearer token can use it within the scope of its granted permissions. Therefore, tokens must be transmitted over appropriate channels and must never appear in URLs, logs, traces, error reports, or analytics tools.

Placing tokens in query strings or paths causes secrets to be copied across many systems: browser history, reverse proxy access logs, API gateways, CDNs, APMs, analytics, referrers, screenshots, and support tickets. Writing tokens to logs also creates copies that outlive the token's lifetime and are often accessible to many people and systems.

HTTPS protects data in transit between connection endpoints, but it does not stop URLs or headers from being recorded at endpoints, proxies, or applications. API Security must therefore govern both how credentials are transmitted and how telemetry is collected throughout the entire request lifecycle.

## 1. Why are URLs unsafe places for tokens?

URLs are designed to identify resources and can be saved, shared, logged, or forwarded. Tokens are authorization secrets. Putting a token in a URL turns an identifier frequently persisted everywhere into a credential container.

Unsafe examples:

```http
GET /api/orders?access_token=eyJhbGciOi... HTTP/1.1
Host: api.example.test
```

Or:

```http
GET /api/downloads/eyJhbGciOi.../invoice.pdf HTTP/1.1
Host: api.example.test
```

Both query strings and paths can appear in URL logs. Moving a token from the query string to the path does not solve the problem. Some systems mask only query parameters while logging the full path; conversely, others log the entire URL.

Places where URLs can be stored or propagated:

- Browser history, bookmarks, history sync, and recent URL lists.
- Reverse proxy, load balancer, API gateway, web server, and CDN access logs.
- APM, distributed tracing, error trackers, and crash reports.
- Analytics, session replay, frontend telemetry, and monitoring tools.
- The `Referer` header when a page navigates or loads resources from another origin.
- Links in emails, chats, support tickets, documentation, and screenshots.
- Browser, proxy, or intermediary caches if responses/requests are stored.
- HTTP debugging tools, HAR exports, and command history.

A URL can be copied to destinations that do not share the same protection policies as the token-issuing system. Once exposed, others can use the token until it expires or is revoked.

## 2. Distinguishing URL path, query, and fragment

Do not place credentials in any part of a URL:

| Component | Example | Risk |
|---|---|---|
| Query string | `?access_token=...` | Frequently logged with the request target in access logs and can appear in referrers or analytics |
| Path segment | `/download/{token}` | Frequently logged in access logs, traces, and route diagnostics |
| URL user info | `https://user:secret@host/path` | Can be recorded by parsers, debug tools, or logs; many clients/proxies handle it inconsistently |
| Fragment | `https://app.example.test/callback#access_token=...` | Not sent in standard HTTP requests, but can still be saved in browser history, read by JavaScript, and exposed via client telemetry |

Fragments are not sent to servers in normal HTTP requests, but that does not make them a safe place for tokens. JavaScript, browser extensions, browser history, or analytics scripts on the same page can still access the fragment. For OAuth, prefer Authorization Code Flow with PKCE and handle callbacks according to current protocol/library guidance; do not use the implicit flow to pass access tokens in fragments.

## 3. Appropriate channels for transmitting tokens

For resource APIs, bearer access tokens are typically sent in the HTTP `Authorization` header:

```http
GET /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Headers prevent tokens from becoming part of the URL, but they do not automatically protect tokens from logging. Proxies, middleware, APMs, or debug interceptors can still log headers. Therefore, configure redaction for `Authorization` across every request-observation layer.

Common options:

- **Resource APIs:** send access tokens in `Authorization: Bearer ...` over HTTPS/TLS.
- **Browser with backend-for-frontend (BFF):** keep OAuth tokens on the backend; browsers use session cookies configured with `HttpOnly`, `Secure`, and appropriate `SameSite`, paired with CSRF protections.
- **Native/mobile clients:** store credentials in OS secure storage and send them in headers when calling APIs.
- **Service-to-service:** use workload identity, mTLS, or short-lived credentials; send tokens in headers and restrict permissions per service/action.
- **OAuth token endpoint:** grant parameters such as refresh tokens may reside in the POST form body per protocol; the body remains sensitive data and must be protected from access logs, body logging, tracing, and error reports.

Do not move tokens into a POST body merely to avoid the URL if the API contract specifies the `Authorization` header. Bodies can also be recorded by middleware or debugging tools. Choose channels per protocol and protect data at every processing point.

## 4. Tokens in cookies: add CSRF protection

Cookies can fit browser sessions or BFFs because browsers automatically send cookies to matching origins and `HttpOnly` prevents JavaScript from reading cookie values. Conceptual configuration example:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Attributes to consider:

- `Secure`: transmit cookie only over HTTPS.
- `HttpOnly`: prevent JavaScript from reading the cookie via standard APIs.
- `SameSite`: mitigate certain cross-site requests; choose `Lax`, `Strict`, or `None` based on login and integration flows.
- `Path=/` and `__Host-` prefix: bind the cookie to the host, requiring Secure and omitting the Domain attribute per prefix rules.
- Cookie and server-side session lifetimes must match idle/absolute timeout policies.

Because browsers automatically attach cookies to requests, they carry CSRF risk. `SameSite` is one layer of defense; for state-changing operations, CSRF tokens or architecture-appropriate origin verification are still required. `HttpOnly` does not stop XSS from performing actions on the user's behalf inside a compromised page.

## 5. Do not write tokens to logs at any layer

Tokens can be logged before a request reaches the application and after the application handles it. Masking tokens only inside the application logger is not enough.

| Layer | Examples of data that may be logged | Controls needed |
|---|---|---|
| CDN/load balancer | Full URL, query, request headers | Do not log sensitive queries; redact credential headers |
| API gateway/reverse proxy | Request target, `Authorization`, cookies | Redaction in access/error logs and trace exporters |
| Web server/framework | URI, headers, form body, exception context | Disable body/credential logging; use route templates instead of full URLs |
| Application logger | Request objects, DTOs, debug dumps | Allow-list logged fields; never log tokens, cookies, or raw requests |
| APM/distributed tracing | Full URL, headers, baggage, span attributes | Scrub `url.full`, query, auth/cookie headers, and custom attributes |
| Error tracker/crash report | Local variables, HTTP client config, exception messages | Strip credentials from context and stack metadata |
| Frontend analytics/session replay | Location URL, DOM, network events | Do not send sensitive queries/fragments; mask inputs and network fields |
| SIEM/data lake | Centralized and long-retained logs | Data classification, access control, retention, and secret scanning |

Field names to evaluate for redaction include `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, `access_token`, `refresh_token`, `id_token`, `client_secret`, `api_key`, `code`, `state`, and custom headers containing credentials. Exact names depend on protocol and application; build a system-specific inventory rather than relying on a single regex.

Do not log full URLs when only the route is needed. Log route templates such as `/api/orders/{orderId}` instead of paths containing real values, and log only allow-listed query parameters. If query filters may contain emails, identifiers, or personal data, classify and mask them appropriately too.

## 6. Designing logs with an allow-list

A safe approach is selecting in advance which fields to record rather than logging entire requests and trying to scrub secrets afterward.

Example of an appropriate access log:

```json
{
  "timestamp": "2026-11-18T12:00:00Z",
  "request_id": "req-8c12",
  "method": "GET",
  "route": "/api/orders/{orderId}",
  "status": 200,
  "duration_ms": 42,
  "principal_ref": "user-123",
  "tenant_ref": "tenant-A"
}
```

Unsafe example:

```json
{
  "url": "https://api.example.test/api/orders?access_token=eyJhbGciOi...",
  "authorization": "Bearer eyJhbGciOi...",
  "cookie": "session=opaque-secret",
  "request_body": "{...sensitive payload...}"
}
```

Logs should focus on metadata needed for operations and security: request ID, route template, method, status, duration, principal reference, tenant reference, permission decision, and error code. Never log credentials or full payloads merely for debugging convenience.

If correlating usages of a token is necessary, prefer token IDs (`jti`) or irreversible fingerprints generated with HMAC using a dedicated logging key. Never use raw tokens. For low-entropy or predictably formatted API keys, plain hashes may permit brute-force reversal; HMAC with a private key reduces this risk. Fingerprints remain sensitive data and require access controls.

## 7. Redaction must happen before data leaves the process

Do not rely on a SIEM or operator removing tokens after logs have been shipped. Redaction must be applied at the log source and every intermediate collector.

A sound configuration workflow:

1. Identify credential fields in headers, URLs, bodies, cookies, and exceptions.
2. Disable full request/response body capture by default; enable selectively only in test environments with synthetic data.
3. Redact `Authorization`, cookies, and custom secret headers at gateways, applications, HTTP clients, and APM agents.
4. Strip query strings/fragments from telemetry URLs or retain only allow-listed query keys free of sensitive data.
5. Inspect logs in collectors, trace backends, error trackers, and SIEMs to verify redaction is not lost downstream in the pipeline.
6. Establish retention, read permissions, access auditing, and procedures for handling logs that accidentally contain secrets.

Redaction at one layer does not guarantee all other layers are protected. For instance, a gateway may mask `Authorization` in access logs while an in-app tracing agent still records that header in span attributes.

## 8. Spring example: do not log request credentials

In Spring applications, avoid interceptors/filters that log all headers, query strings, or bodies. If access logs are needed, construct records from an allow-list:

```java
@Component
class SafeRequestAuditFilter extends OncePerRequestFilter {
    private final RequestAuditWriter auditWriter;

    SafeRequestAuditFilter(RequestAuditWriter auditWriter) {
        this.auditWriter = auditWriter;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long durationMs = (System.nanoTime() - started) / 1_000_000;
            auditWriter.write(new RequestAuditEvent(
                    request.getMethod(),
                    routeTemplateOrSafePath(request),
                    response.getStatus(),
                    durationMs,
                    request.getHeader("X-Request-Id")));
        }
    }
}
```

This is an illustrative example; `routeTemplateOrSafePath` must retrieve the route template resolved by the framework/router or use a value stripped of sensitive path parameters. Do not blindly replace it with `request.getRequestURI()` if paths may contain tokens. `RequestAuditEvent` must also exclude full headers, query strings, cookies, or bodies.

Never write filters that log `request.getHeader("Authorization")`, `request.getQueryString()`, or the full `request.getRequestURL()`. When identifying the caller is needed, extract the subject/tenant reference from the verified security context and log only identifiers permitted by data policy.

## 9. HTTP clients and outbound request logging

Tokens can also leak when a service calls another API. HTTP client interceptors, retry loggers, or exceptions can print entire request configurations.

When configuring outbound clients:

- Never log full request headers or `HttpRequest` objects.
- Redact `Authorization`, cookies, client secrets, and signed headers in wire logs.
- Never append tokens to URLs or queries when constructing requests.
- Never place tokens in trace baggage or MDC/context propagation.
- Never include credentials in exception messages or retry metadata.
- If HTTP debugging must be enabled temporarily, use synthetic credentials, short durations, and restricted log access.

Example service-to-service request:

```http
POST /internal/invoices/reconcile HTTP/1.1
Host: billing.internal.example.test
Authorization: Bearer <short-lived-service-token>
Content-Type: application/json
X-Request-Id: req-8c12
```

Outbound logs only need route, status, latency, dependency name, and request ID. Never log bearer tokens or sensitive bodies. When using mTLS, never log private keys or material used to access certificate stores.

## 10. OAuth callbacks and authorization codes

OAuth redirect URIs are a special case requiring attention. Authorization codes and `state` may appear in the query string at the callback depending on the response mode. An authorization code is a short-lived credential that can be exchanged for tokens if unprotected.

Mitigations:

- Use Authorization Code Flow with PKCE for public clients and applicable applications.
- Verify `state` to prevent CSRF/login injection; verify issuer/response per protocol and library used.
- Exchange authorization codes immediately at the token endpoint over TLS; never log codes, `state`, verifiers, or tokens.
- After handling the callback, redirect to a clean URL without query parameters containing code/state if compatible with the flow.
- Set a strict referrer policy on the callback page and avoid loading third-party resources before the URL is cleaned.
- Never store full callback URLs in analytics, session replay, or error trackers.
- Authorization codes must be short-lived, single-use, and bound to the exact client, redirect URI, and PKCE verifier.

If the callback URL is recorded in web server access logs before the application processes it, redirecting to a clean URL does not erase already-written log entries. Configure redaction at the proxy/web server for callback routes or sensitive query keys upfront.

## 11. Referrer, cache, and frontend telemetry

If a page's URL contains a token or authorization code, the browser may send that URL in `Referer` when loading resources or navigating. Modern referrer policies can limit some cross-origin disclosure, yet behavior depends on browser, policy, and same/cross-origin context. Do not use `Referrer-Policy` as an excuse to place tokens in URLs.

Additional measures:

- Keep tokens out of URLs from the start.
- Set `Referrer-Policy: no-referrer` or an appropriately strict policy on pages handling callbacks/credentials.
- Avoid third-party scripts, analytics, or tracking pixels on authorization callback pages.
- Never capture full location, query, or fragment in session replay.
- Use `Cache-Control: no-store` for token responses and pages containing sensitive authentication data where appropriate.
- Never cache API responses containing tokens or private data in CDNs/shared proxies.
- Remove sensitive callback URLs from the address bar after processing, while still redacting at server logs.

`Referrer-Policy` and `Cache-Control` are supplemental risk-reduction layers. They do not fix a token that already appeared in a URL, browser history, or prior logs.

## 12. Signed URLs are an intentional exception, not a normal way to pass access tokens

Some storage services use pre-signed URLs to grant short-lived access to an object. These URLs typically carry a signature or query parameter with bearer capability. This is an intentionally designed capability URL, not a general pattern for passing API access tokens.

When signed URLs are needed:

- Grant permissions only for the exact object and exact operation, typically only `GET` or `PUT`.
- Set the shortest feasible TTL and constrain file size/content type if supported by the provider.
- Never log full signed URLs to logs, analytics, tickets, or unprotected notifications.
- Prevent arbitrary redirects or proxies from leaking the URL to other origins.
- Consider a download proxy if immediate revocation or per-download tenant state verification is required.
- Maintain a process to revoke/rotate signing keys or change object policies if a URL leaks.
- Treat the URL as a credential: anyone possessing a valid signed URL can exercise the embedded permissions.

Signed URLs do not replace authorization at URL issuance time. The server must verify the caller has permission on the object before generating the capability. Do not use long-lived or broadly scoped signed URLs as a workaround for token transmission inside an application.

## 13. Handling legacy systems that accept tokens in query strings

If an older API supports `?access_token=...`, establish a controlled deprecation plan:

1. Inventory endpoints/clients using query tokens; do not record token values while measuring usage.
2. Update clients to send `Authorization: Bearer` per contract.
3. Enable telemetry counting only requests containing sensitive parameter names, without capturing values.
4. Issue deprecation notices and migration deadlines to integrating clients.
5. Reject query tokens after the deadline; never silently accept both header and query if two different tokens are sent.
6. Remove query-token support from code and contracts; add regression tests ensuring requests are rejected.
7. Verify log pipelines redact sensitive query parameters before rollout, as older clients may keep sending tokens during transition.

Never build a fallback like "if header is missing, read `access_token` from query." Such fallbacks perpetuate insecure credential channels and often linger indefinitely. If a transition period is unavoidable, strictly limit clients, endpoints, and deadline; never log parameter values.

## 14. If a token has already appeared in a URL or log

Treat the exposed token as a potentially copied credential. Deleting a string from one dashboard does not invalidate the token.

Typical response steps include:

1. Identify token type, subject/client/tenant, scopes, expiration, and systems where the token appeared.
2. Revoke the corresponding access/refresh token, session, API key, or OAuth grant; with refresh token rotation, consider revoking the entire token family.
3. If it is a signed URL, invalidate object access/keys or wait out a short TTL per pre-defined plan; inspect download logs.
4. Review audit/usage logs for anomalous requests since the likely exposure time.
5. Redact or restrict access to affected logs, traces, tickets, and artifacts; handle retention/immutable storage per incident procedure.
6. Issue new credentials over a secure channel and update clients/secret managers.
7. Fix the root cause: query tokens, access logs, APM capture, debug interceptors, or analytics.
8. Add regression tests and document incident/evidence records.

Do not assume all copies vanished after deleting logs in one place. Replicated logs, backups, or exports may still persist per retention settings. Prioritize revoking credentials and restricting access to copies, then handle deletion according to data policy.

## 15. Testing to prove tokens do not leak

Testing must inspect multiple layers rather than merely asserting that a controller does not log tokens. Use a synthetic token with a unique marker, such as `TEST_TOKEN_CANARY_7f31`, to search test logs and artifacts.

| Scenario | Outcome to verify |
|---|---|
| Send access token in Authorization header | API works; token does not appear in access/app/APM logs |
| Send `access_token` in query | Request rejected per contract; value not written to logs |
| Send token in path | Endpoint does not use path tokens; route logs do not store secrets |
| Send token in browser fragment | Frontend telemetry/session replay does not collect fragment |
| Failing 4xx/5xx requests | Exception/error tracker contains no headers, queries, or tokens |
| Outbound HTTP client calls | Wire logs and traces contain no outbound credentials |
| OAuth callback with `code` and `state` | Proxy/app/analytics do not store values; callback URL is cleaned after handling |
| Cookie session | Logs do not record `Cookie` or `Set-Cookie`; CSRF protection works |
| Signed URL | Logs and analytics do not contain full signed URL; TTL and object scope verified |
| APM/tracing | No `Authorization`, cookies, query tokens, or raw bodies in spans |
| Secret rotation/revocation | Old token rejected; logs contain only safe IDs/fingerprints |
| Log aggregation/backups | Access control and retention are accurate; no canary copies in pipelines |

Tests can follow these steps:

1. Create a synthetic token with no access to real environments.
2. Send requests through the gateway and test application using the unique marker.
3. Trigger success, validation error, authentication failure, and server error paths.
4. Collect access logs, application logs, traces, APM events, and error reports.
5. Search for the marker/token across all artifacts; the result must have zero matches.
6. Verify route templates and required metadata remain present to support investigation.

Never use production tokens to test redaction. Treat test artifacts as sensitive data if they accidentally contain markers or credentials.

## 16. Design and operational checklist

- [ ] Never place access tokens, refresh tokens, API keys, session IDs, or authorization codes in queries, paths, URL user info, or fragments.
- [ ] Resource APIs use the `Authorization` header over HTTPS per protocol.
- [ ] Session cookies have appropriate `Secure`, `HttpOnly`, `SameSite`, and CSRF protection.
- [ ] OAuth callbacks use appropriate flows, verify `state`/PKCE, and do not log codes/tokens.
- [ ] Token endpoint POST bodies are protected from body logging and telemetry capture.
- [ ] Access logs use route templates; never log full URLs/sensitive queries.
- [ ] `Authorization`, `Cookie`, `Set-Cookie`, API keys, and custom secret headers are redacted across gateways, apps, APMs, and collectors.
- [ ] Do not log raw request/response bodies or HTTP client objects by default.
- [ ] Traces, baggage, error trackers, analytics, and session replay do not capture credentials.
- [ ] Signed URLs are treated as bearer capabilities, with narrow scope, short TTL, and no logging.
- [ ] Legacy query-token support has a deprecation plan and is removed.
- [ ] Revoke/rotate procedures exist for leaked tokens along with anomalous log/usage checks.
- [ ] Canary tests scan for tokens across all log/trace/error pipelines.
- [ ] Logs have proper access control, auditing, and retention; immutable copies are handled per incident policy.

## Conclusion

Tokens do not belong in URLs or logs because both can be stored, copied, and forwarded through many systems outside the application's control. Resource APIs should receive bearer tokens via the `Authorization` header; browser sessions can use protected cookies paired with CSRF controls; OAuth token endpoints and sensitive bodies require equivalent redaction. Use logging allow-lists, mask credentials across gateways, applications, HTTP clients, APMs, and SIEMs, and verify with canary tokens. If a token leaks, revoke or rotate credentials first, then handle affected logs and artifacts according to incident procedures.
