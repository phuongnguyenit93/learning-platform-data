# Do Not Pass Secrets in Query Strings or Logs

APIs often need credentials to authenticate callers: API keys, access tokens, refresh tokens, session cookies, passwords, OTPs, or webhook signatures. These values must be transmitted over an appropriate channel and kept confidential throughout processing. Placing secrets in URL queries or writing raw secrets to logs are two common mistakes that expose credentials even when requests use HTTPS and the system has authentication.

Insecure example:

```http
GET /api/orders?access_token=eyJhbGciOi... HTTP/1.1
Host: api.example.com
```

Or logging the raw request:

```text
GET /api/orders?api_key=sk_live_example123
Authorization: Bearer eyJhbGciOi...
```

URLs can appear in browser history, reverse proxy access logs, API gateways, APMs, analytics, error reports, and the `Referer` header. Logs are often copied across many systems, retained for long periods, and accessed by many teams. A secret exposed at any point allows someone else to impersonate the caller until the credential expires or is revoked.

In API Security, secrets must be transmitted via protocol-appropriate headers or bodies, and logs must be designed using allowlists and data minimization. HTTPS protects data in transit; it does not automatically strip secrets from URLs, logs, traces, browsers, or monitoring systems after the request arrives.

## 1. What Is a Secret and Why Must It Be Protected?

A secret is data that a holder can use to prove identity, exercise permissions, or generate signatures trusted by the system. Examples:

- API keys and client secrets.
- OAuth access tokens, refresh tokens, and authorization codes.
- Session IDs or authentication cookies.
- Passwords, OTPs, recovery codes, and password reset tokens.
- Private keys, shared signing keys, and webhook HMAC secrets.
- Database passwords, cloud credentials, and service account keys.
- Presigned URLs or capability links granting read/write access to resources.

Not every ID is a secret. `client_id`, `key_id`, or resource IDs may not suffice for authentication if properly designed. However, they can still be sensitive data or facilitate enumeration; classify them per the threat model rather than automatically treating every identifier as public.

A value must be treated as a secret if someone holding it can directly use it to access resources, sign requests, reset credentials, or bypass a verification step. When uncertain, apply the higher protection level until the owner clarifies.

## 2. Why Not Put Secrets in URL Queries?

URLs routinely pass through many components outside the API's processing scope. Query strings can be recorded or copied in the following places:

- Browser history, bookmarks, tab synchronization, and crash reports.
- Reverse proxy, load balancer, CDN, WAF, and API gateway access logs.
- Web server access logs and framework request logs.
- APM agents, distributed tracing, error monitoring, and support dumps.
- Analytics, click tracking, link previews, and URL inspection systems.
- The `Referer` header when a browser navigates or loads other resources.
- Support tickets, chats, emails, or screenshots shared by users.

Some components record only the path and query rather than the request body. Thus, secrets in query strings can be stored even when the application does not actively log requests. When URLs are included in traces or exception messages, secrets can also appear in third-party systems.

### 2.1. HTTPS Does Not Solve URL Leakage

HTTPS/TLS encrypts data in transit between the two endpoints of a connection. However:

- The browser knows the URL before encryption and can save it to history.
- TLS termination at a CDN, gateway, or load balancer decrypts the request; that layer can write the URL to logs.
- The API server receives the URL in readable form and may log it.
- Clients, proxies, or APMs may retain the URL after the request completes.

HTTPS remains mandatory to protect credentials in transit. However, it does not turn query strings into a safe place for secrets.

### 2.2. Query Strings Can Flow Into Referer

When a browser loads a link or another resource, it may send the current page's URL in the `Referer` header. Default policies in many modern browsers limit information sent cross-origin, yet the full URL can still appear in certain same-origin navigations or under custom policies. Do not rely on default browser behavior to protect secrets.

A page whose URL contains a secret and loads analytics, images, scripts, or external links can inadvertently broadcast the URL. `Referrer-Policy: no-referrer` mitigates risk for certain browser flows, but it does not replace removing secrets from URLs.

### 2.3. Secrets in Paths Are Also a Problem

Do not place tokens or API keys in path segments such as:

```text
/download/eyJhbGciOiJIUzI1NiJ9.secret.signature
/api/key/sk_live_example123/orders
```

Paths are also commonly recorded in access logs, traces, proxies, and browser history. Use protocol-appropriate headers or bodies instead of moving secrets from queries into paths.

## 3. Appropriate Credential Transmission Channels

Choose the channel based on client type and protocol. There is no single location suited for every kind of secret.

| Credential Type / Scenario | Preferred Transmission Method | Security Notes |
| --- | --- | --- |
| OAuth access token for API | `Authorization: Bearer ...` | Over HTTPS only; never put tokens in URLs; verify issuer, audience, expiry, and scope. |
| API key for service integration | Header such as `X-API-Key` or standard platform auth mechanism | Key must have scope, owner, quota, and rotate/revoke capability. |
| Username/password or OTP | Request body of authentication endpoint over HTTPS | Do not log body; do not use GET; rate-limit retries and protect against brute force. |
| Browser session authentication | Cookie with `Secure`, `HttpOnly`, appropriate `SameSite` | Include CSRF protection for state-changing requests. |
| OAuth client secret | Backend secret manager in client authentication | Never embed in mobile apps, SPAs, or browser-executed JavaScript. |
| Webhook signing secret | Stored in secret manager; used to verify HMAC on receiver side | Never send secret in webhook; send only signature/timestamp per contract. |
| mTLS private key | Keystore/HSM or workload identity | Never transmit private keys in requests or logs. |
| File download capability | Authenticated endpoint or bounded presigned URL | A presigned URL is a bearer capability; treat as a secret if used. |

### 3.1. Authorization Header for Bearer Tokens

For OAuth bearer tokens, the common approach is:

```http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
```

The resource server must verify signatures or introspection per token model, issuer, audience, lifetime, and permissions. The `Authorization` header is still a secret and can be logged if gateways/APMs record all headers; redaction must be configured at every layer.

RFC 6750 recommends against using URI query parameters to transmit bearer tokens because URLs can be logged. Use the Authorization header per the applicable profile.

### 3.2. API Keys in Headers

Example:

```http
GET /v1/reports HTTP/1.1
Host: api.example.com
X-API-Key: <API_KEY>
Accept: application/json
```

If an API uses `Authorization` for API keys or a custom scheme, follow a consistent contract. A header does not make a key safe by itself: the key must still be sent over TLS, omitted from logs, scoped/quotaed, and backed by rotate/revoke procedures.

Do not use custom headers as a replacement for OAuth when the system needs user delegation, audiences, scopes, or token lifecycles. Choose the authentication mechanism based on caller type and required permissions.

### 3.3. Credentials in Request Bodies

Login or credential-change endpoints typically receive passwords/OTPs in the body over HTTPS:

```http
POST /api/session HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "username": "user@example.com",
  "password": "<PASSWORD>"
}
```

Bodies avoid many URL leakage vectors but are not automatically safe. Middleware, debug loggers, request recorders, or APMs may capture bodies. Log only allowlisted metadata; disable body capture for authentication endpoints and sensitive data. Never include passwords/OTPs in exception messages or validation errors.

### 3.4. Cookies for Browsers

For session-based browser APIs, the server can send:

```http
Set-Cookie: __Host-SESSION=<OPAQUE_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Authentication cookies must have `Secure`, `HttpOnly`, and an appropriate `SameSite`. Browsers send cookies automatically, so CSRF protection is needed for state-changing operations. Never log `Cookie` or `Set-Cookie`; a session ID is a credential even without "token" in its name.

## 4. Avoiding Secrets in Queries in Special Flows

Some legacy integrations permit `?api_key=...`, `?access_token=...`, or `?password=...`. Phase them out on a roadmap:

1. Inventory endpoints/clients using query credentials.
2. Release compatible header or cookie/body mechanisms.
3. Update SDKs, sample code, documentation, and gateway policies.
4. Track legacy requests using metrics containing no secret values.
5. Warn consumers and set a sunset deadline for query authentication.
6. Reject query credentials after sunset and rotate potentially exposed keys.

Do not log query values to find legacy clients. You may log the route template, normalized parameter name (e.g., `credential_parameter_present=true`), verified client reference, and status; strictly never log the parameter value.

### 4.1. The Presigned URL Case

Object storage often supports presigned URLs containing signatures, expiry, and query parameters permitting uploads or downloads for a limited time. This is an intentional exception using the capability URL model: anyone holding the URL can exercise its granted permissions until it expires or is invalidated via storage mechanisms.

If presigned URLs must be used:

- Restrict strictly to the needed object/key, HTTP method, lifetime, and content constraints.
- Use the shortest TTL suited to the business flow; never issue broadly scoped or arbitrarily long-lived URLs.
- Never log full URLs in applications, gateways, CDNs, analytics, tracing, or support tooling.
- Redact the entire query string of signed URLs in logs; keep only the internal object reference and request ID.
- Never send URLs over public channels or put them into telemetry/error messages.
- Restrict referrers using `Referrer-Policy: no-referrer` for pages/flows using the URL where appropriate.
- Review object storage policies for versioning, overwrites, content type, size, and access control.
- Audit URL generation/issuance by actor, object reference, method, expiry, and policy; never store the signature.

Presigned URLs can often be used multiple times until expiration depending on the provider; do not assume they are one-time tokens. If immediate revocation is needed, consider an authenticated proxy/download service or a stateful, revocable capability mechanism.

### 4.2. OAuth Authorization Codes in Redirect Callbacks

The OAuth 2.0 Authorization Code flow commonly returns the authorization code via redirect URI; under the default response mode, the code may appear in the query string. This is short-lived sensitive data usable only once per contract, though it differs from an access token or client secret. Do not arbitrarily alter the protocol to "strip queries" if the authorization server and client do not support an alternative method.

To reduce risk:

- Use Authorization Code + PKCE, verify `state`, and enforce exact redirect URI binding.
- Exchange the code for tokens immediately on callback and never log `code`, `state`, or token response values.
- If the authorization server supports `response_mode=form_post` and the client suits it, POST callbacks can keep the code out of URLs; body logging must still be disabled.
- Keep the callback page minimal, loading no analytics, scripts, or third-party resources before processing the callback.
- Set `Referrer-Policy: no-referrer` and `Cache-Control: no-store` on callback responses as appropriate.
- After processing, redirect to a clean URL without code/state; never put codes into exceptions, traces, or support tickets.

Authorization codes still need redaction from access logs, gateways, APMs, and browser telemetry. PKCE, `state`, and short lifetimes limit abuse of an exposed code; they are not an excuse to log codes.

## 5. Why Do Logs Often Expose Secrets?

Logging middleware is often configured to record the "full request" for debugging: method, full URL, headers, body, and response. This is convenient in development but dangerous in production because requests can carry credentials, PII, payment data, or business payloads.

Secrets can appear in:

- Access logs recording `$request`, `$request_uri`, query strings, or full URLs.
- Gateway logs recording full `Authorization`, `Cookie`, or custom API key headers.
- Application logs printing request objects via `toString()`.
- Exception logs containing URLs with queries, request bodies, or downstream errors.
- APM agents capturing request/response headers and bodies.
- Distributed traces storing `url.full`, `url.query`, or HTTP header attributes.
- Audit events saving raw requests to "preserve evidence".
- Log shippers, SIEMs, data lakes, archives, and backups replicating logs across regions.

Logs may have longer retention than token lifetimes. An expired access token does not mean logs containing it vanish; refresh tokens, API keys, or private keys can remain valid far longer.

## 6. Designing Allowlist-Based Logging

Prefer explicitly defining which fields are permitted to be logged rather than logging everything and trying to mask a few fields. Allowlists reduce the risk of missing new headers or fields as APIs grow.

A safe structured log might include:

```json
{
  "timestamp": "2026-11-18T10:15:30.125Z",
  "service": "orders-api",
  "event": "http_request_completed",
  "request_id": "req_01JXYZ",
  "route": "/api/orders/{id}",
  "method": "GET",
  "status_code": 200,
  "duration_ms": 42,
  "client_ref": "orders-web-prod",
  "auth_result": "AUTHENTICATED",
  "authorization_result": "ALLOWED"
}
```

These fields support request investigation without storing credentials or raw URLs. `client_ref` must be a verified application identifier, not an arbitrary caller-supplied value. `request_id` links logs/traces and should not be used as a high-cardinality metric label.

### 6.1. Fields That Must Never Be Logged Verbatim

Minimum list to block or redact:

| Source | Fields/Values to Protect |
| --- | --- |
| HTTP headers | `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key`, `X-Auth-Token`, headers containing signatures or custom credentials. |
| Query string | `access_token`, `refresh_token`, `api_key`, `key`, `token`, `password`, `secret`, `client_secret`, `code`, `otp`, `signature`, `X-Amz-Signature`, and contract-defined sensitive parameters. |
| Request/response body | Passwords, OTPs, recovery codes, tokens, session IDs, private keys, payment data, and PII unnecessary for logs. |
| URL/path | Tokens or capabilities embedded in paths; signed URLs; full query strings. |
| Exception/debug | Request/response objects, SQL binds containing secrets, downstream URLs, or error messages containing credentials. |

Header/query names must be normalized case-insensitively. Handle percent-encoding, duplicate parameters, and contract aliases. Still, an allowlist of logged fields remains safer than relying solely on blocklists.

### 6.2. Redact or Drop?

Sensitive values can be replaced with `[REDACTED]`, with caveats:

- For secrets, it is usually best to drop them completely or replace with a fixed marker; avoid keeping partial tokens to prevent leaking structure or entropy.
- Do not hash secrets with an unkeyed hash for use as identifiers if the secret has low entropy; attackers can brute-force offline. If correlation is required, use a separate HMAC key and protect that key.
- Do not log API key prefixes/suffixes unless safely evaluated; some keys have predictable structures.
- Redaction must occur before logs are serialized or sent to exporters, not merely masked in a dashboard UI.
- If redaction cannot be guaranteed for a payload type, disable body logging on that endpoint.

## 7. Redaction Must Apply at Every Layer

You cannot configure only the application logger and assume secrets are safe. Requests traverse multiple components, each with its own logging.

```mermaid
flowchart LR
    A[Client] --> B[CDN / WAF]
    B --> C[API Gateway / Ingress]
    C --> D[Reverse Proxy / Web Server]
    D --> E[Application / Framework]
    E --> F[APM / Trace Agent]
    E --> G[Log Collector / SIEM]
```

At each layer, determine:

- Do access logs record query strings or full URLs?
- Which headers are captured and is there an allowlist/redaction?
- Are request/response bodies logged?
- Do exceptions and trace attributes contain URLs or credentials?
- Where are logs shipped, who has read access, how long is retention, and how are backups handled?
- Are there automated tests to detect secrets appearing in output?

If the gateway redacts headers yet an in-application APM agent captures `Authorization`, the secret still leaks. If the application disables query logging yet CDN access logs retain full URLs, risk persists.

### 7.1. Reverse Proxies and Web Servers

Check access log formats to avoid variables that write full request URIs. For instance, in Nginx, `$request` and `$request_uri` can include queries; `$uri` is typically the normalized URI without query parameters. However, do not swap variables mechanically without confirming actual format, rewrite behavior, and active modules. You can log method, normalized path, status, request time, and upstream time; do not log queries or credential headers.

At the API gateway/CDN, configure log field allowlists. Disable raw query capture or use parameter redaction if supported by the platform. Do not export all headers for production debugging convenience.

### 7.2. Application Loggers

Never log `HttpServletRequest`, request DTOs, or entire header maps using `toString()`. Construct log events from explicitly chosen fields. Avoid logging bodies in `OncePerRequestFilter` or default interceptors; if debugging payloads is needed, use dummy fixtures in local/test environments only and keep disabled in production.

Spring Boot example with `CommonsRequestLoggingFilter`:

```java
@Bean
CommonsRequestLoggingFilter requestLoggingFilter() {
    CommonsRequestLoggingFilter filter = new CommonsRequestLoggingFilter();
    filter.setIncludeQueryString(false);
    filter.setIncludePayload(false);
    filter.setIncludeHeaders(false);
    filter.setIncludeClientInfo(false);
    return filter;
}
```

This example disables queries, payloads, headers, and client info in the filter. It does not by itself produce safe structured access logs nor configure other loggers, gateways, or APMs. Enable the filter only purposefully; production should generally emit a dedicated allowlisted event rather than request dumps.

### 7.3. APM and Distributed Tracing

APM agents can capture HTTP attributes automatically without application code calling a logger. Inspect header, URL, and body capture settings of agents/SDKs/exporters. Strip or redact `Authorization`, `Cookie`, `Set-Cookie`, API keys, and URL queries. With OpenTelemetry, avoid attaching `url.full` or `url.query` containing credentials to spans; use route templates and safe attributes per semantic conventions.

Never put secrets into baggage or custom span attributes because baggage can propagate across multiple services. Trace sampling is not a data protection control: unsampled traces may still be recorded at another layer.

## 8. Safe Structured Logging Example in Spring

Construct events from defined fields without serializing the request:

```java
public record ApiRequestLog(
    String requestId,
    String route,
    String method,
    int statusCode,
    long durationMs,
    String clientRef,
    String authResult
) {}

@Component
public class ApiRequestLogger {
    private static final Logger log =
        LoggerFactory.getLogger(ApiRequestLogger.class);

    public void completed(ApiRequestLog event) {
        log.info(
            "http_request_completed requestId={} route={} method={} " +
            "status={} durationMs={} clientRef={} authResult={}",
            event.requestId(),
            event.route(),
            event.method(),
            event.statusCode(),
            event.durationMs(),
            event.clientRef(),
            event.authResult()
        );
    }
}
```

`route` must be the framework-resolved route template, not the raw request URI. `clientRef` must come from the verified authentication context. Do not include queries, header maps, request bodies, or exception messages in this event. For exceptions, log class/reason codes and correlation IDs; stack trace details must be controlled to keep URLs or credentials out of messages.

### 8.1. Do Not Let Exceptions Leak Secrets

Some HTTP clients embed full request URLs in exceptions, such as `Request failed for https://host/path?token=...`. Before logging exceptions, inspect messages and nested causes. Best of all, never put credentials into URLs in the first place; simultaneously, use exception handlers that record error categories, normalized destination hosts, and correlation IDs instead of dumping full requests.

Do not strip stack traces blindly if needed for error investigation. Protect sinks, scrub sensitive data, and restrict exception details to access-controlled areas. Public API responses must strictly never return stack traces or secrets.

## 9. Managing Secrets Across Client and Server

Avoiding secrets in URLs is part of overall credential design:

- Backends fetch secrets from secret managers or workload identities; never hard-code in source code, Docker images, or committed config files.
- SPAs/mobile apps cannot keep client secrets safe because users can inspect binaries or JavaScript. Use public-client flows such as Authorization Code + PKCE where appropriate.
- Never place API keys in SDK or sample code queries; SDKs should attach credentials in headers via tested HTTP client interceptors.
- Secret managers grant read access only to workloads that need them; never log secrets during client initialization or refresh.
- Separate credentials by environment, service, and purpose; limit scopes and lifetimes.
- Rotate/revoke credentials if suspected of appearing in URLs, logs, or traces.

Do not share one secret across multiple services if credentials can be scoped per workload. When a single log or integration leaks, the blast radius of an individual credential is smaller.

## 10. Detecting and Preventing Secrets in Logs

Redaction must be tested with dummy marker data rather than waiting for production incidents.

### 10.1. Automated Tests

Create requests containing markers such as `TEST_API_KEY_ABC123`, `TEST_BEARER_TOKEN_XYZ`, and `TEST_PASSWORD_456` in queries, headers, and bodies. Send them through a test environment and inspect all collected log/trace outputs:

- Secrets never appear verbatim.
- Query strings are not written to access logs.
- Credential headers are not captured by APMs.
- Login/upload endpoint bodies are not logged.
- Exception messages contain no URLs/credentials.
- Logs still retain necessary request IDs, route templates, statuses, latencies, and reason codes.

Tests must include secrets with varying header casing, percent-encoded queries, duplicate query parameters, and application-specific aliases. Verify actual log collector output rather than relying solely on mocked loggers in unit tests.

### 10.2. Secret Scanning

Use secret scanning in pre-commit, CI, repositories, and artifact registries to detect accidentally committed credentials. Scanners can also inspect log samples or data pipelines for token/API key patterns. Scanners need false-positive handling and incident workflows; never copy real secrets into tickets when reporting findings.

Secret scanning does not replace not logging secrets. A log containing a token is still a leak even if a scanner detects it afterward.

## 11. Handling Secrets Already Exposed in URLs or Logs

Treat a credential as compromised if it appeared in an unauthorized place, even without proof of misuse.

1. Identify credential type, owner, scope, expiry, and which systems recorded it.
2. Revoke or rotate the credential based on risk level; for sessions/access tokens, revoke the session/token family or shorten TTLs where possible.
3. Generate a new credential via the secret manager and update workloads/consumers safely.
4. Block query authentication or the leaking log path; deploy redaction across all relevant layers.
5. Determine the scope of logs, traces, browsers, analytics, backups, and third-party systems that may have received the secret.
6. Review audit/access logs for abnormal credential usage during the suspected window.
7. Restrict access and retention on leaking logs; handle copies under incident/data retention policies while preserving needed evidence.
8. Record an incident log without repeating the secret; test to confirm the new secret is not logged.

Do not just delete a log line in one dashboard and consider the incident closed. Logs may already have been replicated or backed up. Deleting or retaining copies must follow organizational incident, legal, and forensic procedures; prioritize invalidating the credential so old copies become useless.

## 12. Security Testing for URLs and Logging

| Scenario | Expected Outcome |
| --- | --- |
| Bearer token sent in Authorization header | API verifies successfully; token does not appear in logs/traces. |
| Bearer token sent via query | Request rejected per contract; metric records only query credential detection, not value. |
| API key in query | Not accepted for authentication; client receives guidance to move to header. |
| Secret in path | Route rejects credentials in path; access logs do not store token. |
| Password/OTP in POST body | Endpoint processes over HTTPS; body not captured by request logger/APM. |
| Session cookie | Cookie sent per policy; `Cookie`/`Set-Cookie` absent from logs. |
| Gateway access log | No query credentials or sensitive headers. |
| Application exception | Stack/message scrubbed; no full URL containing secret. |
| APM trace | No `url.query`, Authorization, Cookie, or sensitive body. |
| Presigned URL | Query redacted at all log sinks; URL has appropriate TTL and scope. |
| Case variation/encoding | Header/query aliases and percent-encoding do not bypass redaction. |
| Log export/backup | Access controls and retention meet policy; audience not unnecessarily broadened. |
| Secret rotation after leak | Old credential unusable; workloads use new secret. |

### 12.1. End-to-End Testing Across the Entire Path

Do not call controllers directly in isolation. Send requests through the CDN/WAF (if present), gateway, ingress, web server, application, and test environment's APM/log collector. Use dummy markers and search every sink for those markers. A single upstream layer can log a URL before application redaction executes.

## 13. Common Mistakes

- **Putting access tokens in queries for GET convenience:** URLs get saved in many places; use the Authorization header.
- **Trusting HTTPS to hide URLs from logs:** TLS terminates at client and server/proxies, where URLs can be logged.
- **Redacting only inside the application:** gateways, CDNs, APMs, or proxies can still log secrets.
- **Logging full requests for debugging:** bodies/headers can contain passwords, tokens, cookies, and PII.
- **Using incomplete blocklists:** header aliases or new parameters can slip through; prefer allowlists.
- **Masking secrets only in dashboards:** raw data remains intact in log stores.
- **Hashing secrets with SHA-256 and logging:** allows offline brute-forcing for low-entropy secrets; if fingerprinting is needed, use a dedicated HMAC key.
- **Assuming presigned URLs are not secrets:** anyone holding the URL exercises its capabilities until expiry.
- **Using API keys in frontend:** users can extract keys from JavaScript/binaries; use public-client flows or backend proxies.
- **Deleting logs only after a leak:** credentials may already be copied; revoke/rotate and handle all sinks.

## 14. Checklist for Keeping Secrets Out of Queries and Logs

- [ ] No API keys, access/refresh tokens, passwords, OTPs, session IDs, or signatures in queries/paths.
- [ ] Use Authorization headers, API-key headers, cookies, or bodies matching client type and protocol.
- [ ] Enforce HTTPS; never treat TLS as a substitute for URL/log hygiene.
- [ ] Endpoints receiving credentials in bodies disable body logging in production.
- [ ] Browser cookies use Secure/HttpOnly/SameSite and appropriate CSRF defenses.
- [ ] Never embed client secrets in SPAs/mobile apps or public artifacts.
- [ ] Access/gateway logs use allowlists, omitting full queries or sensitive headers.
- [ ] Application loggers never serialize raw request/response objects or header maps.
- [ ] APM/tracing does not capture Authorization, Cookie, bodies, or sensitive URL queries.
- [ ] Exception handlers never log full URLs or downstream errors containing credentials.
- [ ] Redaction handles case variations, encoded parameters, and custom credential names.
- [ ] Presigned URLs use narrow TTLs/scopes and have full queries redacted across all sinks.
- [ ] Log stores enforce access control, retention, encryption, and auditing.
- [ ] Automated tests inject dummy secret markers through the entire pipeline.
- [ ] Revoke/rotate and incident response procedures exist when secrets are exposed.

Secrets must never appear in URL queries, paths, or logs because these places are frequently stored and copied beyond the API's control. Transmit credentials via headers, cookies, or bodies appropriate to the client type; design allowlist-based logging, redact at every layer, and test with dummy markers. If a secret ever enters logs or URLs, treat it as a potentially compromised credential, revoke/rotate it, and audit all locations that received copies.
