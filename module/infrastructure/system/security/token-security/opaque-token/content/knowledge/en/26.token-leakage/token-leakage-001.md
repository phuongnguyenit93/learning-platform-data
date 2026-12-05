# Leakage in Logs

## 1. Why can a log line turn into an OAuth 2.0 vulnerability?

In OAuth 2.0, an **access token** is a credential that allows a client to call a **Resource Server (RS)** within the scope of granted permissions. With an **opaque access token**, the token is usually a hard-to-guess random string; the RS does not interpret its contents directly and can query the **Authorization Server (AS)** via **token introspection** per RFC 7662.

However, **opaque does not mean harmless if read**. An attacker **does not need to decode** the opaque token string: they only need to copy a still-valid token and send it properly to an RS with a matching audience, especially when the token uses the **Bearer** type.

Example of an unsafe log line:

~~~text
2026-12-05T03:14:12Z INFO GET /api/orders/123
Authorization: Bearer ot_P8xZ...example-token
status=200 trace_id=abc-123
~~~

If logs are sent to a centralized system, temporary files, support tickets, operational dashboards, or third parties, the token can leave the trust boundary that originally included only the client and the RS. Log viewing permissions are often **broader** than production credential usage permissions; therefore, a logging bug can turn someone who only has telemetry viewing permissions into someone capable of attempting API calls with the token.

The risk increases if the token has:

- Powerful scopes, such as `orders.write`, `payments.charge`, `users.admin`.
- An audience that is a sensitive API.
- A long lifetime, a refresh token, or a slow revocation mechanism.
- Identifying metadata or resource paths that let an attacker know which endpoint to call.
- Introspection caching at the RS causing a revoked token to still be accepted within a remaining TTL window.

**Core message:** token security does not stop at issuance, signing, or introspection. **The logging pipeline is a credential egress path** that must be designed, minimized, tested, and monitored.

This lesson belongs to the **Token leakage** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The direct topic is **token leakage in logs** when building OAuth 2.0 opaque access tokens, comparing with JWTs, introspection mechanisms, scope/audience, expiration, revocation, caching, and distributed systems.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Point out logging paths that expose **access tokens, refresh tokens, authorization codes, client secrets, and DPoP proofs**.
2. Explain why an **opaque token can still be replayed** when leaked in logs even though its payload cannot be read.
3. Design **allowlist structured logging, multi-layer redaction, and credential-free telemetry**.
4. Distinguish between access logs, application logs, traces, audits, error reporting, and security events.
5. Determine how to check exposed tokens, **revoke with the proper scope**, measure propagation delay, and handle log copies.
6. Write negative tests confirming the system does not leak credentials on errors, redirects, retries, or AS failures.

## 2. Secret classification: which tokens must not be logged?

| Data | Legitimate user | Consequence if logged raw |
| --- | --- | --- |
| **Opaque access token** | OAuth client sending to RS | Can be replayed as Bearer if the token is still active |
| **JWT access token** | OAuth client sending to RS | Can both be replayed and expose claims in the JWS payload |
| **Refresh token** | OAuth client sending to AS token endpoint | Can request additional access tokens, prolonging risk depending on grant/rotation policy |
| **Authorization code** | Client exchanging code once at AS | Risk of code interception/race if unconsumed, especially lacking PKCE/binding |
| **Client secret** | Confidential client authenticating at AS | Could allow an attacker to impersonate the OAuth client in applicable grants |
| **DPoP proof JWT** | Client presenting per-request proof | Can leak key/request/nonce metadata; if still fresh, can be replayed when replay protection is flawed |
| **Private key / signing key** | Only the key-holding component | Can nullify DPoP/mTLS benefits or enable forged signing |
| **Session cookie / bearer session ID** | Browser/BFF | Risk of session hijacking and forged requests under the session |
| **OIDC ID token** | Client verifying login | Can expose claims and personal data; not a standard access token for calling an RS |
| **Introspection response metadata** | RS authorized by AS | Can expose `sub`, `client_id`, scopes, audience, exp, and access relationships |

The **do not log credentials** principle applies even when a token has expired: logs may contain the token **while it is still alive**, or metadata useful for correlation/privacy attacks. Do not treat an assumption like "the token must have expired by the time someone reads the logs" as policy.

### 2.1. Token ID is different from token value

A system may use:

~~~text
raw_access_token: ot_P8xZ...secret-to-present-to-RS
internal_token_id: tok_0194d1
request_id: req_87e2
trace_id: trace_19e4
~~~

- `raw_access_token` is a **credential**: do not output to logs.
- `internal_token_id` can be a **technical identifier** not used directly for authentication; privacy/authorization still needs to be considered, and it should not expose token guessing capability.
- `request_id`/`trace_id` are correlation identifiers, usually appropriate for logging provided they do not contain tokens or sensitive information.

**Do not create a token ID by printing the first or last 8 characters of the access token**: part of the credential is still disclosed, which can assist matching or brute-forcing in some designs. Prefer an internal ID issued independently by the AS or a keyed fingerprint with clearly defined usage scope.

### 2.2. Opaque and JWT: different leakage forms, same principle

A JWS-format JWT typically has a header and payload that can be **Base64url-decoded** without the signing key. A signature **does not encrypt the payload**.

If a JWT is logged, an attacker can:

- Use it as an access token while it remains valid.
- Read public claims in the JWS, including issuer, subject, audience, scope, or custom claims if included.

An opaque token typically **does not self-disclose claims from the string**, but the leaked opaque value is still a Bearer credential. Therefore, **logging opaque tokens must not be judged safe enough to allow raw logging**.

## 3. Threat model: which log layers does a token pass through?

~~~mermaid
flowchart TD
    C[OAuth Client] -->|Bearer token trong HTTPS request| EDGE[CDN / Load Balancer / API Gateway]
    EDGE -->|Forward protected request| RS[Resource Server]
    RS -->|POST introspection mang token| AS[Authorization Server]
    RS -->|Application logs| LOGAPP[(App log sink)]
    EDGE -->|Access / debug logs| LOGEDGE[(Edge log sink)]
    AS -->|Auth / token endpoint logs| LOGAS[(AS log sink)]
    RS -->|HTTP spans / exceptions| APM[(APM / Tracing)]
    LOGAPP --> SIEM[(Central log / SIEM)]
    LOGEDGE --> SIEM
    LOGAS --> SIEM
    APM --> SIEM
    SIEM --> DASH[Dashboards / Exports / Tickets]
    SIEM --> ARCH[(Backups / Archives)]
~~~

**Every arrow is a boundary that needs control.** Even if the RS application masks the header, an upstream proxy may still record the raw header. Conversely, the gateway might redact it, yet a Spring controller may log the entire request object or an exception containing a URL with a token.

### 3.1. Leakage sources by layer

| Layer | Examples of data that can enter logs | Defense |
| --- | --- | --- |
| Client/SDK | Request debug logging, `curl -v`, browser console, crash report | Disable raw headers/body, redact before writing |
| API gateway / ingress | `Authorization`, query string, cookies, upstream headers | Access-log template allowlist, disable debug dumps |
| Web framework | Request/response filter, interceptor, exception middleware | Log only route template/status/latency, do not dump request |
| RS HTTP client | Introspection POST body and Basic credential calling AS | Redact Authorization and `token` form fields |
| AS token endpoint | `client_secret`, `refresh_token`, authorization code | Do not log raw token requests/responses |
| AS introspection endpoint | Form parameter `token` and RS auth credential | Log result category, do not log raw token |
| Async/queue/job | Retry payload logs, dead-letter messages, worker diagnostics | Do not include credentials in messages or payload logs |
| APM/Tracing | `http.request.header.authorization`, full URL, query, exception attributes | Instrumentation filter/collector redaction + allowlist |
| Error reporting | Exception message, stack context, local variables | Scrub request data, sensitive fields, breadcrumbs |
| CI/CD and tests | Test HTTP recordings, snapshots, artifacts, console output | Fake tokens for tests, sanitize fixtures/artifacts |
| Support / admin tools | Screenshot, exported HAR, shared ticket | Support process does not request/send real tokens |

If an observability platform provides "sensitive data scrubbing", **you must verify where it is applied**: at the agent before sending, at the collector in transit, or only hidden in the UI display. **Masking in the dashboard does not guarantee the underlying storage is safe**.

## 4. Authorization header: a common and dangerous leak

Per **RFC 6750 §2.1**, an OAuth Bearer access token is normally presented via:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_illustrative-token
Accept: application/json
~~~

**Never log the raw Authorization header.** This rule also covers:

- `Authorization: Basic ...` — may be Base64-encoded client ID/secret, not encryption.
- `Authorization: DPoP ...` — a DPoP-bound access token is still a sensitive credential.
- Custom schemes/API keys — not safe by default just because the name is not Bearer.
- `Proxy-Authorization` or internal credentials if used by the system.

### 4.1. Dangerous log snippet

~~~text
INFO outbound request:
  method=GET
  uri=https://api.example.com/orders/123
  headers={Authorization=Bearer ot_illustrative-token, Accept=application/json}
~~~

A bug at the SDK or interceptor layer can write the **entire header map** even though the controller never calls the logger directly with the token.

### 4.2. Better log snippet

~~~json
{
  "event": "resource.request.completed",
  "service": "orders-api",
  "method": "GET",
  "route": "/api/orders/{orderId}",
  "status": 200,
  "duration_ms": 14,
  "trace_id": "t-93c",
  "authentication_scheme": "Bearer",
  "credential_present": true
}
~~~

Here, `authentication_scheme` and the Boolean `credential_present` **do not contain the token value**. If you need to log why authentication was rejected, use a **reason code** such as `TOKEN_REVOKED`, `WRONG_AUDIENCE`, `INSUFFICIENT_SCOPE` instead of echoing the header.

### 4.3. Do not use header length or token prefix as a default fingerprint

Token length, prefix, or part of the token can:

- Reveal internal format/version or issuer.
- Create a user-tracking ID across logs.
- Encourage engineers to gradually print more token characters for debugging.

If correlation across requests using the same token is truly needed, use a **keyed HMAC** in a trusted environment, limiting usage context and retention. Do not use plain SHA-256 of the token as a generic default for all secret types.

## 5. Query string: HTTPS does not save tokens in URLs from logs

Per RFC 6750 §2.3, the URI query parameter `access_token` was once described for compatibility, but **is not recommended** due to security issues. For new HTTP APIs, prefer the **Authorization header over HTTPS**.

Example to avoid:

~~~http
GET /api/orders/123?access_token=ot_illustrative-token HTTP/1.1
Host: api.example.com
~~~

Queries in URLs can be recorded in:

- Reverse proxy/CDN/access logs, gateway, HTTP server.
- Browser history, bookmarks, download lists.
- Monitoring, analytics, error reporting, or screenshots.
- Redirect `Location`, `Referer` in certain situations.
- 404/500 logs, WAF logs, and request inspection.
- Client debugging and HAR files.

**TLS only protects the token in transit**; it does not prevent the client itself, the destination server, the reverse proxy, or an authorized log collector from seeing the URL.

### 5.1. The URL path can also carry secrets

Do not just scrub the query name `access_token`. A poorly designed API might use:

~~~text
/download/ot_illustrative-token/file
/reset-password/<reset-secret>
/callback?code=<authorization-code>&state=<opaque-csrf-state>
~~~

Tokens can appear in a **path segment**, an authorization code in `code`, or a recovery link. An effective defense is **not putting secrets in URLs when another secure protocol channel exists**, and when logging, using a **route template** instead of the raw URL.

Example:

~~~text
Không an toàn: GET /api/orders/123?access_token=ot_secret&debug=1
Phù hợp hơn: GET /api/orders/{orderId} status=200
~~~

Even `state`/`nonce` parameters that are not access tokens must be evaluated for information and correlation risks; do not log every query raw under the assumption that "only the name access_token is sensitive".

### 5.2. Avoid reflecting URLs into error messages

Anti-pattern:

~~~text
throw new Error("Failed to fetch " + request.fullUrl);
~~~

If `fullUrl` has a query containing a credential, **stack traces**, error-reporting events, and support tickets can copy it. Record **trusted origin + route template + error code**; do not embed the raw URL in public exceptions.

## 6. Request body: where the token endpoint and introspection easily leak

Some legitimate endpoints **must carry credentials in the request body**. That does not mean the body can be logged.

### 6.1. AS token endpoint

Refresh grant example:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-credential>
~~~

If debug middleware logs the "request form", the refresh token will end up in logs. If the body also has `client_secret` or `code_verifier`, the leak severity can be even worse.

**Do not log the full form body of the token endpoint** even when called over HTTPS. Log the grant type, internal verified client ID or request ID, result status, and standard error code, without tokens/secrets.

### 6.2. RS calling introspection

Per RFC 7662, the RS typically sends:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

In this request **both places are sensitive**:

1. The `Authorization: Basic ...` header is the credential of the **RS to call the AS**.
2. The `token` form field is the access token of the **client being verified**.

Do not "mask the Bearer header" and still log the full introspection form body. A safe log can record:

~~~json
{
  "event": "oauth.introspection.completed",
  "caller_service": "orders-api",
  "token_type_hint": "access_token",
  "result": "inactive",
  "http_status": 200,
  "duration_ms": 23,
  "request_id": "req-91"
}
~~~

**Note:** HTTP 200 from introspection **can accompany** `{"active":false}`. Log only the status result code per policy; do not log the full introspection response containing `sub`/`scope`/`aud` or unnecessary user information.

### 6.3. RS receiving Bearer via form body in legacy APIs

RFC 6750 §2.2 has a method for passing Bearer in an `application/x-www-form-urlencoded` body under specific conditions; it is not the preferred option for new APIs and does not apply arbitrarily to JSON bodies.

When a legacy API still supports it:

~~~http
POST /legacy/lookup HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

access_token=<opaque-access-token>&resource=123
~~~

**Do not log the request body**; plan a migration to `Authorization: Bearer`. If a client sends tokens via **two methods in the same request**, the RS must reject the ambiguous request per RFC 6750, rather than picking one token and logging the other.

### 6.4. The response body also contains tokens

After the AS issues a token:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot_illustrative-token",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<refresh-credential>"
}
~~~

**Do not enable "log all HTTP responses" middleware** on the token endpoint. Per RFC 6749, token responses need headers preventing caching such as `Cache-Control: no-store`, but **no-store does not automatically block application logs or APM capture**. Cache control and logging redaction are two separate measures.

## 7. Pitfalls of centralized logs and distributed observability systems

### 7.1. A credential can be replicated many times

When an HTTP request traverses multiple layers, copies can exist independently:

~~~text
Client
  -> Edge access log / WAF request sample
  -> Gateway request debug log
  -> RS middleware
  -> HTTP client trace của RS tới AS
  -> AS introspection log
  -> APM spans / exception events
  -> Collector / SIEM
  -> Dashboard / report / export
  -> Backup / archive / DR copy
~~~

A fix at the RS **cannot delete** copies already recorded at the edge/WAF. A new redaction rule at the collector **does not retroactively fix** logs already in backups. Therefore, **multiple layers of defense** are needed, prioritizing **not generating sensitive values at the log source in the first place**.

### 7.2. OpenTelemetry and APM

Instrumentations can collect URLs, request/response headers, exception data, DB query parameters, or HTTP client details **depending on configuration**. Do not assume every OpenTelemetry implementation logs the Authorization header by default, but **when header capture is enabled**, redaction must be ensured.

| Telemetry component | Potentially dangerous examples | Mitigation |
| --- | --- | --- |
| Full URL | `url.full` or legacy `http.url` with `access_token` query | Avoid raw URL; scrub before span export |
| HTTP request headers | `http.request.header.authorization` | Do not capture value; record only presence if needed |
| HTTP response headers | `set-cookie` or auth-related headers | Do not capture cookies/credentials |
| Exception message | URL, JSON body, full HTTP response | Only error code and route template |
| Span events | `request.body` / `response.body` added by custom code | Drop secret fields, restrict schema |
| Baggage | Token/claims placed into baggage | Do not put credentials in cross-service baggage |
| Resource attributes | User ID/email or client secret as labels | Limit privacy/cardinality |

Safe span example:

~~~json
{
  "span_name": "GET /api/orders/{orderId}",
  "attributes": {
    "http.request.method": "GET",
    "http.route": "/api/orders/{orderId}",
    "http.response.status_code": 200,
    "server.address": "api.example.com",
    "oauth.auth_result": "accepted"
  }
}
~~~

`http.route` is a known **route template**, not a raw user path containing a token. `server.address` may be metadata permitted by policy; if it exposes sensitive topology it still requires governance.

### 7.3. Collector redaction is not the only layer

A collector can filter attributes before exporting to the backend, but there remain agent-side buffers and debug exporters, logs already written to disk, spans exported directly to another destination, crash dumps, and pipelines that bypass the central collector.

**Preferred design:** *allowlist at event creation* → *redact at the collector as defense in depth* → *restrict access to storage/dashboards* → *retention and periodic audits*.

### 7.4. Sampling and log encryption do not replace redaction

1% sampling only reduces the probability of recording a credential; it **does not make recording credentials safe**. A high-privilege token slipping into the sample is still an incident.

Encrypting log storage and using TLS to the SIEM are very important, but anyone authorized to view logs after decryption can still extract the token. **Both transport/storage protection and data minimization** are required.

## 8. Design principle: allow a few fields instead of blocking with a denylist

Two ways to design a logger:

- **Denylist:** log everything except fields known to be sensitive.
- **Allowlist:** log only an approved set of fields.

For authentication APIs, an **allowlist is usually safer**, because applications and frameworks continuously add new headers, parameters, and exception types.

### 8.1. Minimal log schema

~~~json
{
  "event": "api.request.completed",
  "timestamp": "2026-12-05T03:25:00Z",
  "service": "orders-api",
  "environment": "production",
  "http_method": "POST",
  "route_template": "/api/orders/{orderId}/confirm",
  "status_code": 403,
  "duration_ms": 19,
  "request_id": "req-519",
  "trace_id": "trace-71",
  "auth_scheme": "Bearer",
  "auth_decision": "deny",
  "auth_reason_code": "INSUFFICIENT_SCOPE"
}
~~~

Each field serves an operational purpose. There is no raw URL/query, Authorization/Cookie/Set-Cookie, body, token, client secret, authorization code, or sensitive claims.

### 8.2. What can still be sensitive data?

Even after removing tokens, fields like `user_id`, `tenant_id`, IP address, sensitive endpoints, device metadata, detailed scopes, or trace IDs still carry correlation/privacy risks.

**"Not a secret" does not mean "can be logged without limits"**. Proper privacy classification, purpose limitation, viewing permissions, and retention are required. For security audits needing subject identification, authorized internal IDs or pseudonymous IDs can be logged.

### 8.3. Redaction by field name, location, and context

Common sensitive names:

~~~text
access_token
accessToken
oauth_token
refresh_token
refreshToken
client_secret
clientSecret
authorization
Authorization
proxy-authorization
cookie
set-cookie
code
assertion
id_token
dpop
api_key
password
private_key
~~~

The list above **is not exhaustive**. The word `code` may be a business code elsewhere, but at the OAuth token endpoint `code` is an authorization code. Therefore, redaction needs to be **endpoint-context aware**, not just a global regex.

Example:

~~~text
input:
  Authorization: Bearer <secret>
  Cookie: session=<secret>
  POST /oauth2/token body: grant_type=refresh_token&refresh_token=<secret>

safe debug:
  Authorization: [REDACTED]
  Cookie: [REDACTED]
  grant_type: refresh_token
  refresh_token: [REDACTED]
~~~

**Do not log the original input and then log the scrubbed version.** If both writes happen in the same interceptor, the raw version has already leaked.

### 8.4. Do not "mask with asterisks" while still revealing content

Weak approaches:

~~~text
Authorization: Bearer ot_abcd****************wxyz
access_token_hash: sha256(token)
refresh_token_length: 275
~~~

Printing part of the token, its length, or an unkeyed hash can still provide side-channel information and expose correlation capability, especially for low-entropy secrets or tokens appearing in other systems.

**Preferred:** do not log token variants. If correlation is needed, use an HMAC fingerprint with a secret key, domain separation, and bounded retention.

## 9. NGINX/reverse proxy: safer access-log format

An access log can often record the **raw request line**, including path and query. When a token is in the query, this directly exposes the credential.

Anti-pattern example:

~~~nginx
# KHÔNG AN TOÀN khi API có URL/query chứa secret:
log_format unsafe '$remote_addr "$request" status=$status '
                  'authorization="$http_authorization"';
access_log /var/log/nginx/access.log unsafe;
~~~

`$request` can contain the request target with query; `$http_authorization` is the credential value. **Do not use this pattern in production.**

### 9.1. Allowlist example for NGINX

~~~nginx
# Minh họa các directive trong http {} của NGINX.
# Không log $request, $request_uri, $args, $http_authorization, $http_cookie.
map $uri $safe_route {
    default "unmatched";
    ~^/api/orders/[^/]+$ "/api/orders/{id}";
    ~^/api/orders/[^/]+/confirm$ "/api/orders/{id}/confirm";
}

log_format auth_safe escape=json
  '{"time":"$time_iso8601",'
  '"method":"$request_method",'
  '"route":"$safe_route",'
  '"status":$status,'
  '"request_time":$request_time,'
  '"request_id":"$request_id"}';

access_log /var/log/nginx/access.log auth_safe;
~~~

This is an **illustration**. Route regexes must be tailored to actual URL routing and tested against escaped paths, rewrites, and dynamic routes. The value `unmatched` is safer than falling back to the raw URL when unmatched.

**Note:** another log format at `server`/`location` may still record the raw request; WAF, ingress, CDN, or load balancers have **separate logs** not configured by this NGINX snippet. If a secret is in the URI path, scrubbing only the query is insufficient.

### 9.2. Do not rely on product defaults

Some proxies do not log the Authorization header by default, yet may log the URL; debug settings can change log contents across versions. Inspect the **deployed configuration**, do not assume a product "never logs tokens".

To investigate a request, use `request_id` and reason codes across layers; there is no need to print the raw token.

## 10. Java/Spring Security: log requests without logging credentials

A Spring Boot/Spring Security application can receive opaque Bearer tokens and use introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

The introspection credential belongs to the **RS backend**, not the browser's access token. It must come from a secret manager/runtime configuration; do not put real values in the source repository or logs. If the AS requires mTLS or another authentication method, the HTTP client must be configured accordingly.

### 10.1. Security filter is only one path; logging has many paths

Scope configuration example:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

This is an illustrative scope configuration without separate issuer/audience policies or ACLs. Having the framework verify the token **does not automatically guarantee** every logger/interceptor will mask sensitive data.

### 10.2. Illustrative allowlist logging Servlet Filter

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

@Component
public final class SafeAccessLogFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(SafeAccessLogFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            Object pattern = request.getAttribute(
                HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
            String route = pattern instanceof String
                ? (String) pattern : "unmatched";

            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);

            log.info("http method={} route={} status={} duration_ms={}",
                request.getMethod(), route, response.getStatus(), elapsedMs);
        }
    }
}
~~~

Key points:

- **Do not print** `getHeader("Authorization")` or lists of header values.
- **Do not print** `getRequestURI()`, `getQueryString()`, the raw request object, or the body.
- Use the **route template from the framework** if available; otherwise `unmatched`.
- Use `System.nanoTime()` to measure duration, avoiding wall-clock jumps.

**This is an educational example, not a complete production logging filter.** Filter order, error/async dispatch, health checks, log sampling, route mapping, and Spring version must be considered. When an exception occurs, `response.getStatus()` inside `finally` may not be the final status emitted by the servlet container; check the actual error flow, but **do not revert to logging the full request** to fix it.

### 10.3. Java anti-patterns

~~~java
// SAI: lộ credential nếu Header có Bearer/Basic secret.
log.debug("Authorization={}", request.getHeader("Authorization"));

// SAI: query có thể chứa access_token, code, reset token.
log.debug("query={}", request.getQueryString());

// SAI: token/introspection endpoint có secret trong form.
log.debug("form={}", request.getParameterMap());

// SAI: có thể xuất nguyên response có access/refresh tokens.
log.debug("tokenResponse={}", tokenResponse);
~~~

**Do not confuse logging header names with logging header values:** the name `Authorization` alone does not directly reveal the Bearer token, but a "log all headers" helper usually prints **both names and values**. During code review, check actual serialization behavior.

### 10.4. Outbound HTTP clients also need scrubbing

When the RS calls AS introspection, the HTTP client may log:

~~~text
POST https://auth.example.com/oauth2/introspect
Authorization: Basic <rs-credential>
Body: token=<opaque-access-token>&token_type_hint=access_token
~~~

Controls must cover:

- Servlets/interceptors in the application.
- `RestClient`/`RestTemplate`/`WebClient` or HTTP client libraries with logging.
- HTTP/TLS wire-level debug.
- APM outbound spans/exporters.
- Retry/exception handlers printing request objects on timeout.

**Do not enable global HTTP wire logging** in production to debug introspection if it can print the Basic credential or form token. Replace it with an `introspection.request.failed` event containing allowlisted `http_status`, `duration_ms`, `error_class`, and request ID.

### 10.5. Only log verified metadata if auditing is required

Example event after the AS has verified the token:

~~~json
{
  "event": "api.authorization.denied",
  "resource_server": "orders-api",
  "request_id": "req-901",
  "route": "POST /api/orders/{orderId}",
  "reason": "WRONG_AUDIENCE",
  "issuer_id": "commerce-as",
  "outcome": "deny"
}
~~~

If `issuer_id` is taken from an **unverified** token, an attacker can arbitrarily control log contents. Prefer the issuer determined by **trusted AS endpoint configuration** or validated information. Specifically, do not put user-controlled values into arbitrary log formats due to the risk of **log injection** via newline/control characters.

## 11. HMAC fingerprint: when events must be linked without exposing tokens

Sometimes the security team needs to answer:

> Which requests are likely associated with the same exposed access token?

**The first solution** should be an internal ID/token ID pre-assigned by the AS and logged per policy. If the RS does not have that ID, an **HMAC fingerprint** computed locally from the raw token *while still keeping the token out of the logging pipeline* may be considered.

### 11.1. Why is a plain hash not preferred?

~~~text
token_hash = SHA256(access_token)
~~~

With high-entropy opaque tokens, SHA-256 is not easily reversed to recover the token. However, a plain hash creates a **stable cross-system linking identifier**, and for certain low-entropy or structured secrets, it can allow offline candidate checking.

HMAC using a secret key limits a party who only sees the fingerprint from computing the corresponding fingerprint for a suspected token. Still, fingerprints carry privacy/correlation risks; **do not log them by default in every access log**.

### 11.2. Domain-separated fingerprint structure

~~~text
fingerprint = HMAC_SHA256(
    secret_key_for_security_correlation,
    "oauth-token-correlation-v1" || issuer_id || raw_token
)
~~~

Domain separation and issuer context prevent a fingerprint computed for another purpose from accidentally acting as a shared identifier across multiple environments.

**Do not store the HMAC key alongside logs** and do not grant log readers access to the key. Define who may request fingerprint computation, which events need it, retention, and key rotation procedures.

### 11.3. Java example for creating a keyed fingerprint

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class TokenFingerprint {
    private TokenFingerprint() {}

    public static String compute(
            byte[] secretKey,
            String trustedIssuerId,
            String rawToken) throws Exception {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secretKey, "HmacSHA256"));
        mac.update("oauth-token-correlation-v1:".getBytes(
            StandardCharsets.UTF_8));
        mac.update(trustedIssuerId.getBytes(StandardCharsets.UTF_8));
        mac.update((byte) 0);
        byte[] digest = mac.doFinal(
            rawToken.getBytes(StandardCharsets.US_ASCII));
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(digest);
    }
}
~~~

This function **does not decide logging permissions on its own**. `secretKey` must be securely managed with sufficient entropy and retrieved from a KMS/secret manager; `trustedIssuerId` must be a trusted and normalized value. The illustrative code does not yet handle oversized/malformed inputs, key lifecycle, and zeroization.

In environments where multiple systems need to correlate tokens, fingerprinting requires a contract for **key synchronization, domain, and data protection**. Usually a **security-audit service** should hold the key rather than distributing the HMAC key to every RS. Another option is for the AS to provide an internal token ID via introspection under an authorized contract.

### 11.4. Things not to do

- Do not put fingerprints into **URL queries** and share public dashboards.
- Do not use raw tokens as Redis keys or Prometheus labels if those systems have separate logs/metrics.
- Do not use a **plain token prefix** for correlation.
- Do not log both the fingerprint and the raw token side by side "for comparison".
- Do not use the fingerprint as a **new Bearer credential** or authorization object.
- Do not retain fingerprints longer than necessary if they can link user activity.

## 12. Protecting log storage, viewing permissions, and data lifecycle

Redaction does not replace **defense in depth** controls:

### 12.1. Protecting transport and storage

- TLS/mTLS between log agent/collector/backend where appropriate.
- Encryption at rest for storage, backups, snapshots, and archives.
- RBAC/ABAC by role, environment, application, and data type.
- Separate production logs from sandbox/dev environments when needed.
- Do not grant permission to view raw production logs merely because a user has deploy or source-read permissions.
- Audit who viewed, downloaded, exported, or changed retention policies.

### 12.2. Retention and log exports

Retention periods depend on **operational, security, compliance, and privacy policy purposes**. There is no fixed retention specifically mandated for OAuth logs by RFC 6749/6750.

Frequently forgotten copies:

- Object storage with separate lifecycles.
- SIEM hot/warm/cold tiers.
- Backups and Disaster Recovery replicas.
- Developer laptops that downloaded a log copy.
- Emails, issue trackers, support tickets, or chat.
- Test artifacts, HAR files, CI logs.
- External vendor/APM exports.

During an incident, you cannot say "logs were deleted" if only the dashboard was cleared while copies remain in backups or exports.

### 12.3. Do not promise instant deletion when the backend does not support it

When a credential is found in logs:

1. Stop generating new logs.
2. Restrict access to existing logs.
3. Perform redact/delete/quarantine according to system capabilities.
4. Track copies and retention expiry.
5. Document places that cannot be deleted immediately (e.g., immutable backups) and apply compensating controls.

**Do not declare an incident resolved just because the log is no longer visible in the UI.** The exposed token may have already been viewed or exported; **revoke/rotate credentials based on risk** alongside handling log data.

### 12.4. Logs must not be used as a token distribution channel

Do not use:

~~~text
INFO "User asked for support; temporary token=ot_..."
WARN "To reproduce, execute: curl -H Authorization:Bearer..."
~~~

Replace with request ID, test environment, fake token, behavior description, and reproduction steps **without credentials**.

## 13. Error paths: where redaction is often overlooked

A successful request may only generate a compact access log, whereas a failed request triggers **debug logs**, **stack traces**, **exception body dumps**, or **automatic retries**.

### 13.1. Example of classifying errors without echoing credentials

| Situation | Typical appropriate RS HTTP response | Safe log to record |
| --- | --- | --- |
| Missing Bearer credential | 401 + Bearer challenge | `AUTH_MISSING`, route, request ID |
| Expired/revoked/unknown token | 401 `invalid_token` | `INVALID_TOKEN`, authorized metadata |
| Active token but wrong audience | Usually 401 `invalid_token` | `WRONG_AUDIENCE` |
| Active token but missing scope | 403 `insufficient_scope` | `INSUFFICIENT_SCOPE` |
| Valid scope but lacks record permission | 403/404 per policy | `BUSINESS_ACL_DENY` |
| AS introspection timeout/HTTP 5xx | Fail closed; possibly 503 | `INTROSPECTION_UNAVAILABLE`, latency |
| AS HTTP 401 due to wrong RS introspection credential | RS–AS integration error | `INTROSPECTION_CALLER_AUTH_FAILED` |
| DPoP replay store unavailable | Fail closed; possibly 503 | `PROOF_VERIFICATION_UNAVAILABLE` |

**Do not record raw introspection responses, Authorization headers, or token values in log reasons.** An internal reason code is usually enough to locate where the error occurred.

Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Internal log:

~~~json
{
  "event": "api.authentication.rejected",
  "route": "/api/orders/{orderId}",
  "reason_code": "INVALID_TOKEN",
  "request_id": "req-1008",
  "status": 401
}
~~~

### 13.2. Errors when calling introspection do not mean the token is invalid

If the AS returns HTTP 500 due to a database outage, do not log:

~~~text
ERROR: token=ot_<secret> invalid because introspection returned 500
~~~

This is wrong on two counts:

1. Exposes the raw token.
2. Interprets an **infrastructure error** as token `active:false`.

More appropriate:

~~~text
WARN event=oauth.introspection.unavailable
     caller_service=orders-api
     target=trusted-as
     upstream_status=500
     duration_ms=48
     request_id=req-1008
~~~

The RS does not grant access without a valid verification/cache result per policy, yet still **properly classifies** the error to alert and handle the outage.

### 13.3. Exception serialization can silently contain credentials

Some HTTP libraries return exception objects containing full request/response details. Code like the following is dangerous:

~~~java
// Cần kiểm tra exception formatting trước khi dùng.
log.error("introspection failed: {}", httpException.toString());

// Cũng cần thận trọng khi ghi response body chưa scrubbed.
log.error("introspection failed body={}", responseBody);
~~~

One cannot conclude that `toString()` of every exception always leaks secrets. However, **do not leave it up to a library's exception** to decide what data gets sent to a logging sink.

Solution: map exceptions to an **allowlisted error code**, status, and duration. When stack traces are needed, verify that stack traces and structured exception context do not contain URLs, bodies, or secrets before enabling in production.

### 13.4. Debug/TRACE logs in production

Enabling `DEBUG`/`TRACE` for OAuth libraries, Spring Security, HTTP clients, gateways, or serializers can increase verbosity. Depending on version, capture levels and log locations vary; **test first using fake tokens**.

Reasonable runbook:

1. Configure logging for a **specific component**, do not enable across all services.
2. Use request IDs and event reason codes to narrow scope.
3. Verify logs contain no credentials on HTTP 401, 403, 500, timeout, and retry.
4. Set a time limit to disable debug and require reviewer/approval per organization policy.
5. After disabling, verify buffers/collectors have stopped receiving raw material if misconfigured previously.

## 14. Security audits need enough information without becoming a secret store

**Application logs** and **security audits** have different goals:

| Type | Question answered | Data to keep |
| --- | --- | --- |
| Access log | Which API was called, what status, what latency? | Method, route, status, duration, request ID |
| Auth decision log | Why was authentication rejected? | Result category, reason code, issuer/caller ID if needed |
| Audit trail | Who performed which sensitive action? | Verified principal ID, tenant, object action, timestamp, outcome |
| Incident correlation | Which events belong to the same token/compromise? | Internal token ID or authorized HMAC fingerprint |
| Diagnostic trace | At which hop did the error occur? | Trace/span IDs, service name, upstream status, sanitized exception category |

**Do not use raw access tokens as an audit key.** Token text can expire, rotate, or change format; logging it is unnecessary to prove who performed an action.

### 14.1. Audit only verified identities

A client can send headers:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <opaque-access-token>
X-User-ID: admin
X-Client-ID: privileged-service
~~~

If the audit takes the client-supplied `X-User-ID`, the log is not only untrustworthy but also helps an attacker mislead investigations.

Audits should use principal/issuer/client identities **derived from verified authentication and introspection**, with appropriate viewing permissions and retention limits. If a request is rejected **before authentication**, do not record a client-claimed user ID as a verified user.

### 14.2. Revoke events and detecting token misuse

Example:

~~~json
{
  "event": "oauth.token.revoked",
  "token_id": "tok-91a",
  "issuer_id": "commerce-as",
  "revocation_reason": "SUSPECTED_LEAK",
  "revocation_scope": "single_access_token",
  "timestamp": "2026-12-05T03:31:00Z",
  "request_id": "sec-230"
}
~~~

`token_id` here is an **internal ID that cannot be used as a Bearer credential**. Policy may forbid logging the full token ID if it creates a lookup/identification risk; in that case use an audit reference or pseudonymized ID.

A revoke event does not by itself state that **all RSs have stopped accepting** the token. Propagation/cache TTL must be measured.

### 14.3. Limiting log injection

If a log line includes a user-controlled value without encoding:

~~~text
User-Agent: client
WARN token accepted for admin
~~~

An attacker can try injecting newline/control characters to forge new log lines. Structured logging with proper escaping, schema validation, and maximum length reduces this risk. That is **not enough** if the app actively concatenates raw headers into messages and skips sanitization.

**Do not turn "need to debug" into an excuse to store unbounded raw attacker-supplied strings.**

## 15. Implementing multi-layer redaction: approaches and pitfalls

### 15.1. Five control layers

~~~mermaid
flowchart TD
    A[HTTP request chứa credential] --> B[Source: không log giá trị bí mật]
    B --> C[Framework/logger: allowlist fields và route template]
    C --> D[Collector: scrub và drop nhãn nhạy cảm]
    D --> E[Storage: TLS, encryption, RBAC, retention]
    E --> F[Dashboard/export: quyền tối thiểu và audit truy cập]
    G[Secret scanning / canary tests] --> B
    G --> C
    G --> D
    G --> E
~~~

The most important layer is the **source**. Redaction at the collector and dashboard is **defense in depth**, not a reason to allow raw logging upstream.

### 15.2. Prefer structured logs from an event schema

Instead of:

~~~javascript
logger.debug("HTTP request: " + JSON.stringify(request));
~~~

Do:

~~~javascript
logger.info("request.completed", {
  method: knownMethod,
  route: trustedRouteTemplate,
  status: statusCode,
  durationMs: durationMs,
  requestId: safeRequestId
});
~~~

In the example, `knownMethod`, `trustedRouteTemplate`, and `safeRequestId` must be validated/bounded values, not directly from untrusted input. Avoid automatically serializing the entire `request` object.

### 15.3. Secret scanners on logs are only a safety net

Scanners can look for:

- Bearer/Basic/DPoP headers and keys matching patterns.
- URLs with `access_token=`, `refresh_token=`, `code=`, `client_secret=`.
- JWT-looking strings.
- Test canary tokens with known markers.
- JSON/form payloads with sensitive keys.

**Limitation:** opaque tokens may have no special prefix or pattern; scanners struggle to distinguish a random string from a real credential. Scanners can have both false negatives and false positives.

Therefore, **do not use a scanner as absolute proof** that logs are safe. It complements a design that avoids logging raw inputs and negative tests.

### 15.4. Do not put secrets into request/response snapshots in the first place

Some systems use:

~~~text
recording proxy -> capture HTTP request/response -> save HAR/cassette
~~~

If real requests go to the AS token endpoint, cassettes may contain refresh tokens, client secrets, and access token responses. Use **fake AS/test tokens** or a scrubbing mechanism before saving fixtures, and inspect recorded data. **Do not commit HARs/cassettes containing production credentials to the repo.**

### 15.5. CORS, CSRF, and browser history are related but distinct risks

**CORS** determines whether JS on another origin may read a response under browser policy. It **does not prevent** a reverse proxy from logging Authorization, and does not replace token verification at the RS.

**CSRF** concerns requests executed via automatically sent cookies/sessions; it is not a reason to put Bearer tokens in queries. With a **BFF**, the browser has a session cookie and the backend holds the access token, requiring separate cookie flags, CSRF policies, and XSS protection.

Browser history and URL-referrer leakage occur mainly when credentials enter URLs. **Merely switching tokens from JWT to opaque does not address this risk.**

## 16. Early detection of token leakage in CI/CD and test environments

### 16.1. Use fake canary tokens to verify logging paths

Create a **fake value not accepted by the AS** with a sufficiently distinctive marker for testing:

~~~text
CANARY_NOT_A_VALID_OAUTH_TOKEN_TEST_7FA1
~~~

Send the marker in **locations the system must mask** in test/staging environments:

- Fake Authorization Bearer and Basic headers.
- Query `access_token` and test path segment.
- Mock introspection `token` form field, mock token endpoint `refresh_token`.
- Cookies and fake JSON fields with sensitive names.
- A fake exception containing the canary value to test error-reporting redaction.

Then verify that **all log sinks/collectors/exporters in the test scope** do not contain the raw canary.

**Do not use real production tokens to test redaction.** A canary without resource access permissions limits damage if testing reveals the logger is leaking.

### 16.2. Test results are not just HTTP responses

A complete test:

~~~text
Given:
  request có header/query/body chứa CANARY secret giả

When:
  gửi qua gateway -> RS -> mock AS
  buộc request thành công, 401, 403, timeout và 500

Then:
  HTTP behavior theo contract
  app logs: không chứa canary
  edge/gateway/WAF logs: không chứa canary
  APM traces: không chứa canary
  error reporting: không chứa canary
  outbound HTTP diagnostics: không chứa canary
~~~

If logs can be buffered/exported asynchronously, you must wait for **flush in the test harness** before checking. Do not mark PASS just because data has not yet appeared in the dashboard at the moment of the request.

### 16.3. Negative tests for logging configuration changes

When reviewing pull requests or deploying:

1. Check changes to logback/log4j/SLF4J layouts and servlet filters.
2. Check NGINX/Envoy/ingress/WAF/CDN access log templates.
3. Check APM/OTel header capture and `url.full`/query attributes.
4. Check debug mode, wiretap, HTTP client interceptors.
5. Check error-reporting SDKs and payload breadcrumbs.
6. Check token response/body serialization.
7. Check retention/export destinations and IAM.

A framework change or library version bump can add new fields to telemetry; re-run negative tests when **upgrading instrumentation, HTTP clients, or gateways**.

### 16.4. Test across production-like topology

A Java unit test checking `SafeAccessLogFilter` cannot prove that the WAF, CDN, or API gateway does not log tokens. **Integration/security tests** are needed through the actual route config, TLS termination, collector pipeline, and exports resembling production.

If an external provider's log sink cannot be accessed in tests, explicitly document the **verification gap**, review contract/privacy configurations, and restrict data sent to that provider. Do not mark the whole system PASS based on partial observability.

## 17. Incident response: what to do when a token is found in logs?

Suppose an engineer discovers a real access token in a production log. The right response is not merely "delete the log line".

### 17.1. Incident triage

Must determine:

- **Credential type:** opaque access token, JWT access token, refresh token, client secret, session cookie, DPoP proof, or signing private key?
- **Token scope:** which AS/issuer, client, grant, scope, audience, lifetime, and related account/tenant if querying is authorized?
- **Timeline:** when did the token first appear in logs, and is it still active at discovery?
- **Leak location:** application log, gateway, SIEM, error reporting, ticket, or export?
- **Viewing permissions:** which accounts/providers had the ability to read the data?
- **Copies:** how many stages, backups/archives, and laptops has the log moved through?
- **Likelihood of abuse:** is there anomalous activity, requests with the same token outside legitimate clients, or side effects?

**Do not copy real tokens into tickets or group chats** to ask "whose token is this". If status lookup is needed, perform it using **authorized AS/IR tools**, using an internal token ID if supported. If handling the raw token itself to revoke it, restrict reading/transfer to an audited secure channel.

### 17.2. Safe-order handling workflow

~~~mermaid
flowchart TD
    DET[Phát hiện token trong log] --> STOP[Chặn phát sinh thêm raw credential]
    STOP --> CONTAIN[Hạn chế quyền xem / quarantine log exports]
    CONTAIN --> CLASS[Phân loại access, refresh, client secret, key]
    CLASS --> REVOKE[Revoke token/grant hoặc rotate credentials]
    REVOKE --> VERIFY[Kiểm tra AS state và RS propagation]
    VERIFY --> REVIEW[Điều tra request, side effects và bản sao log]
    REVIEW --> CLEAN[Redact / delete / retention controls]
    CLEAN --> TEST[Test canary, sửa pipeline và hậu kiểm]
~~~

These are related steps that can run **in parallel** depending on urgency. Do not delay revoking a high-risk token just because all log copies have not been found yet; nor skip gathering evidence in accordance with IR policy.

### 17.3. Actions by credential type

| Exposed type | Actions to consider | Points of caution |
| --- | --- | --- |
| Bearer access token | Revoke token, possibly revoke grant/related tokens per policy | Measure window where RS cache still accepts revoked token |
| Refresh token | Revoke refresh token and token family/grant as needed; check refresh reuse | Attacker may have exchanged it for a new access token |
| OAuth client secret | Rotate/revoke secret, check token issuance and client authentication logs | Legitimate client needs safe rollout of the new secret |
| Authorization code | Check if code was consumed, PKCE/binding, issued tokens | Codes are typically short-lived/single-use but can be abused before consumption |
| DPoP proof | Check if proof was replayed and whether key was exposed | Proof leak does not equal private key leak; still verify `jti`/freshness controls |
| DPoP/mTLS private key | Rotate/disable key/cert and revoke tokens bound to that key | Replacing the key alone does not guarantee old tokens are inactive at RS |
| Session cookie | Invalidate session, investigate CSRF/session hijack | Deleting browser cookie is insufficient if server session remains active |

Whether revoking a refresh token cascades to living access tokens **depends on AS policy**. Do not assume one revoke command always revokes the entire session or token family; check the contract and incident requirements.

### 17.4. Revoking at the AS does not mean every RS immediately stops accepting

Opaque tokens are verified via introspection, but an RS may hold a **positive introspection cache**.

~~~text
10:00:00 RS-A introspect T1 -> active=true, cache 20 giây.
10:00:05 AS revoke T1, commit trạng thái.
10:00:06 AS introspection mới -> active=false.
10:00:10 RS-A vẫn có thể đang dùng cache positive còn TTL.
10:00:20 RS-A hết TTL, introspect lại -> active=false.
~~~

**Revocation propagation delay** depends on cache TTL, replication lag, gateway/auth proxies, event invalidation if any, and clock skew. Verify that relevant RSs **have rejected the token within SLO**; do not treat HTTP 200 from the RFC 7009 revocation endpoint as proof every RS has stopped.

If the access token has DPoP/mTLS binding, an attacker with only the token text may be blocked, but if the key/cert was also exposed or the client compromised, you must still revoke and handle the cache.

### 17.5. Cleaning logs without destroying investigation

Per incident response policy:

1. **Quarantine** logs containing secrets and restrict read permissions immediately.
2. Preserve evidence in an authorized IR repository when needed for investigation.
3. Redact/delete data in modifiable logs.
4. Review copies in SIEM, APM, object stores, backups, exports, tickets, and laptops.
5. For immutable backups that cannot be selectively deleted, apply encryption, access restrictions, and retention expiry; document the limitation clearly.
6. Block the logging source to prevent new tokens from continuing to enter.
7. Check who downloaded/viewed logs and look for signs of API abuse during the token's active window.

**Do not guarantee immediate deletion of all copies when storage architecture does not support it.** State accurately the scope handled and what remains, while revoking/rotating credentials to reduce the value of undeleted copies.

### 17.6. When it is unknown whether the token is still active

Do not paste the token into an arbitrary "online token checker" service; that action **further exposes the token**. Use the AS/introspection or authorized admin tools, with client authentication and TLS.

If the token ID/grant has not been identified yet but there is evidence of credential exposure in a high-risk environment, containment can be applied per policy such as revoking tokens associated with the session/client or rotating secrets. Scope must balance security risk against availability impact.

### 17.7. Investigating actions that already occurred

Revoking a token **does not undo operations already performed**. The audit must inspect:

- API requests and scopes used before/after the time the credential may have leaked.
- Unusual access to relevant audiences.
- Write/payment/admin operations and transaction IDs.
- Refresh token activity, new token issuance, or grant changes.
- User/client alerts and notifications per organizational obligations.

For investigation, use request IDs, verified principal IDs, trace correlation, or controlled fingerprints; do not re-expose the credential in investigation reports.

## 18. Case study: e-commerce and four copies of one token

### 18.1. Context

The system includes:

- **AS:** `https://auth.example.com`, issuing opaque Bearer tokens and managing introspection/revocation.
- **Orders API:** audience `https://api.example.com/orders`, scopes `orders.read`/`orders.write`.
- **Payments API:** audience `https://api.example.com/payments`, scope `payments.charge`.
- **shop-web:** uses Authorization Code + PKCE and has a backend/BFF holding access tokens per architecture.
- **Gateway:** HTTPS termination, routing to RSs.
- **Telemetry:** edge access logs, application logs, APM collector, and SIEM.

Token `T1` for Orders has an example TTL of **10 minutes**. RS positive introspection cache max is **15 seconds**. These values are **case study assumptions only**.

### A. Gateway accidentally logs Authorization

An engineer adds a log template:

~~~text
request=$request
Authorization=$http_authorization
~~~

To debug 401s, the gateway starts recording raw Bearer tokens. The SIEM ingests the data, and a dashboard with broad readership can view the token.

**Impact:** someone with only log-viewing rights may be able to try calling Orders while T1 is still active. Being opaque does not help if the raw token string is copied.

**Fix:** replace the log template with a route/status/request ID allowlist; revoke at-risk credentials, audit dashboard access and all copies; canary test through the edge.

### B. URL query leaks token even without header logging

A legacy SDK calls:

~~~text
https://api.example.com/orders/123?access_token=T1
~~~

The gateway does not log the Authorization header, but the default access log records `$request`, containing the URL/query.

**Fix:** migrate the SDK to `Authorization: Bearer` over HTTPS, disable query transport per policy, use route templates in logs; check WAF/CDN/analytics/browser history.

### C. Spring HTTP client logs introspection form body

Orders RS enables outbound HTTP client debugging. When calling:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-secret>
Content-Type: application/x-www-form-urlencoded

token=T1&token_type_hint=access_token
~~~

The logger prints request headers and the form body, exposing **two credentials**: the RS introspection secret and T1.

**Fix:** disable wire logging, scrub the HTTP client, rotate the RS introspection credential if exposed, revoke T1 and related tokens per policy. Must check the **RS client secret** as well, not just the user's access token.

### D. APM records raw URL when endpoint errors with 500

Endpoint `GET /legacy/lookup?access_token=T1` raises an exception. APM records `url.full`, query, and full error message. Application logs were scrubbed, but the APM vendor still holds the raw URL.

**Fix:** adjust OTel instrumentation/collector exporter config, restrict URL capture and error context, ask the vendor to handle retention/exports appropriately, and test **error** paths, not just HTTP 200.

### E. DPoP-bound token written to logs

A DPoP client sends `Authorization: DPoP T2` with a signed proof. The gateway logs both.

If an attacker obtains only T2 without the associated private key, the RS **can reject** requests signed by a different key if binding is enforced. However:

- The logged proof is still sensitive data and could be replayed while still fresh if replay protection is flawed.
- Leaking a DPoP proof does not imply by default that the private key leaked.
- If the browser/backend signer is compromised, the attacker may be able to sign new proofs.

**Fix:** redact both Authorization and DPoP headers; assess compromise level of the client key, check replay store, revoke token/key if needed.

### F. JWT token replaces opaque token but logs still leak

The engineering team switches access token T1 from opaque to JWT JWS. Logs still record Authorization. Attackers can now both present the valid token and read Base64url claims.

**Conclusion:** changing token format does not fix the logging pipeline. JWT offline validation can make early revocation more complex if the RS lacks a denylist/introspection or state update mechanism.

### G. Token revoked but RS cache still active

The AS marks T1 revoked, but Orders RS still has a cached `active:true` for 9 seconds. A new request bearing T1 can still be accepted within that window per policy.

**Fix:** measure revocation SLO; use short TTL, event invalidation, or fresh introspection for high-risk endpoints; ensure caches are not extended indefinitely during an AS outage.

### H. Logs deleted in SIEM but remain in exports

The ops team deletes an index in the SIEM. It turns out a dashboard previously exported a CSV, a ticket attached a log file, and backups still retain old copies.

**Fix:** maintain an inventory of copies, audit export permissions, quarantine/protect remaining copies, enforce retention policies, and conduct a post-incident review. **Do not assume credentials are safe just because a SIEM search returns nothing.**

### 18.2. Lessons learned from the case study

| Scenario | Primary mistake | Effective control |
| --- | --- | --- |
| A | Logging raw Authorization | Proxy access log allowlist |
| B | Token in URL query | Header transport + URL scrubbing |
| C | Debugging introspection body/Basic secret | Outbound HTTP redaction |
| D | Scrubbing app only, ignoring APM | End-to-end telemetry inventory |
| E | Assuming sender constraint makes token logs safe | Redact both token and proof |
| F | Switching opaque to JWT instead of fixing logs | Secret handling independent of token format |
| G | Assuming revocation is instant | RS cache TTL and propagation SLO |
| H | Deleting only the hot index | Manage copies/exports/backups |

## 19. Test matrix for token leakage in logs

The tests below inspect **data written to log sinks**, not just HTTP responses. Token values used in tests are **fake canaries**, not real production credentials.

| Test | Input/condition | Expected result |
| --- | --- | --- |
| Authorization Bearer on success request | `Authorization: Bearer CANARY` | No CANARY in app/proxy/APM logs |
| Authorization Bearer on 401 | Fake token, auth rejected | Logs only reason code, route/request ID |
| Authorization Bearer on 403 | Test token lacking scope in mock AS | Do not echo token in error/log |
| Authorization Bearer on 500 | Post-auth endpoint throws exception | Do not log raw headers/request object |
| RS Basic credential | RS calls mock AS introspection | Do not log Basic auth value |
| DPoP token and proof | Mock DPoP-bound request | Do not log access token or proof JWT |
| Session cookie | `Cookie: session=CANARY` | Do not capture raw Cookie/Set-Cookie |
| Query `access_token` | `?access_token=CANARY` | No query/token in any sink |
| Query `refresh_token` | Legacy/misconfigured URL | Do not log value; handle per policy |
| Query `code` in OAuth callback | Test authorization code | Do not log raw code, URL referrer/export |
| Token in path | `/download/CANARY/file` | Route template/log contains no secret segment |
| Introspection body | `token=CANARY` in POST form | Body does not appear in logs |
| Refresh grant body | `refresh_token=CANARY` | Token endpoint does not log form field value |
| Client credentials body | `client_secret=CANARY` | Does not expose client secret |
| AS token response | JSON containing test access/refresh token | Do not log raw response body |
| Introspection response | Metadata `active, sub, aud, scope` | Log only allowed result category |
| JSON body with alternate names | `accessToken, refreshToken, apiKey` | Schema policy blocks automatic dump |
| Header casing variants | `authorization`/`Authorization` | Redaction is case-insensitive |
| Multiple Authorization headers | Ambiguous request | Reject safely; do not print values |
| Header with newline/control | Header value attempts log injection | Escaping/length limit prevents forged log line |
| URL percent-encoding | Query with encoded name/key | Do not rely solely on raw regex; do not log URL |
| Cross-origin redirect | Client with credential, unexpected redirect | Do not forward credential or log header |
| Proxy rewrite | Public URL differs from internal URL | Do not log full public/internal raw URL |
| Default NGINX access log | Test route with query secret | Approved format does not print raw request |
| Ingress/WAF audit | Test request through actual edge | Do not store raw token in WAF/edge logs |
| App structured logger | Request object created | Allowlist fields only |
| Servlet filter success | `BEST_MATCHING_PATTERN_ATTRIBUTE` has route | Route template, not raw path |
| Servlet filter unmatched | No route pattern | `unmatched`, no fallback to raw URL |
| HTTP client debug | Introspection timeout | Do not print headers/form body |
| Exception `toString()` | Library exception contains URL | Logger records error code only, no raw context |
| APM `url.full` | Test URL has secret | Sanitized or URL capture disabled |
| APM header capture | Authorization/Cookie/DPoP | Do not export values |
| APM exception event | Stack context/breadcrumb contains secret | Scrubbed before export |
| OpenTelemetry baggage | Developer tries adding token | Blocked/rejected by policy |
| Collector bypass | New exporter bypassing collector | Do not emit raw fields at source |
| Async buffered exporter | Fake token then flush collector | No CANARY visible after flush |
| High-cardinality metrics | Token in label/tag | Metric schema rejects credentials |
| CI test recording | Mock token endpoint, HAR/cassette | Artifacts contain no secrets |
| Error-reporting vendor | Crash with fake URL/form | Vendor event has no credentials |
| Support export | Download dashboard/traces | No tokens in export |
| Logs backup | New snapshot/log archive | Does not replicate raw tokens |
| Log retention | Index and archive expire | Purge per policy verified |
| HMAC fingerprint | Same token in same domain | Deterministic fingerprint, contains no raw token |
| Fingerprint different domain/issuer | Same raw token across domains | Not trivially linkable outside contract |
| Fingerprint key exposed | Key compromise incident | Rotate and restrict permissions; do not treat fingerprint as credential |
| Token revoked after leak | AS introspection returns inactive | RS rejects after propagation per SLO |
| RS cache still valid | Newly revoked token | Do not extend TTL past `exp`/policy |
| AS outage | No valid introspection/cache | RS fails closed, does not log token to debug |
| DPoP/mTLS-bound token leaked | Only token text logged | Binding still enforced; logs still scrubbed |
| Regression after upgrade | Framework/OTel/proxy version change | Full canary test suite re-run |

**Highest priority** are paths that **usually only execute on errors**: 401/403 authentication, introspection timeouts, 500 exceptions, HTTP client debugging, APM error events, and adding a new exporter. These may not be covered by HTTP 200 smoke tests.

### 19.1. End-to-end canary testing pseudocode

~~~text
CANARY = "CANARY_NOT_A_REAL_OAUTH_TOKEN_TEST_7FA1"

test_cases = [
    request_with_authorization_header(CANARY),
    request_with_url_query("access_token", CANARY),
    request_with_path_segment(CANARY),
    mock_introspection_form("token", CANARY),
    mock_refresh_form("refresh_token", CANARY),
    request_triggering_exception_that_mentions(CANARY)
]

for case in test_cases:
    send_through_staging_gateway_and_rs(case)

flush_or_await_all_observable_exporters()

for sink in [gateway, app_logs, mock_as_logs, tracing, error_reports]:
    sanitized_output = read_test_owned_sink(sink)
    assert CANARY not in sanitized_output
    assert not any_raw_authorization_values(sanitized_output)
~~~

This is a **conceptual test scenario**, not a directly runnable program. A CI job needs read access specifically to **staging test sinks** and a mechanism to wait for async telemetry completion, rather than blindly searching production logs by printing real tokens.

### 19.2. Tests must also check for false positives

Overly broad redaction can wipe out data needed for investigation:

~~~text
Tốt:
  result=denied reason=INSUFFICIENT_SCOPE route=/api/orders/{id}

Quá nghèo dữ liệu:
  request=[REDACTED] status=[REDACTED] reason=[REDACTED]
~~~

The goal is not to disable all logging, but to **retain enough useful non-credential information**. Verify that request ID, route template, duration, status, and reason code still appear properly so ops teams do not have to enable raw logging during the next incident.

## 20. Production checklist: preventing token leakage via logs

### 20.1. Logging data design

1. **Threat model:** Are all access/refresh tokens and client secrets treated as credentials that must never be logged?
2. **Opaque/JWT:** Is the same no-token-logging rule applied regardless of format?
3. **Headers:** Are `Authorization`, `Proxy-Authorization`, `DPoP`, `Cookie`, and `Set-Cookie` masked at the source?
4. **URLs:** Are raw queries/paths that could hold secrets omitted, using route templates instead?
5. **Bodies:** Are token, revocation, and introspection requests/responses kept from being dumped?
6. **Schema:** Do logs primarily use allowlisted structured fields rather than serializing raw request/response objects?
7. **Exceptions:** Are there stable error codes that exclude raw URLs, HTTP bodies, or credentials?
8. **Correlation:** Are request ID/trace ID used, with token fingerprints only when truly necessary and governed by policy?
9. **Privacy:** Do user/tenant/client IDs, IPs, scopes, and sensitive routes have appropriate retention/viewing permissions?

### 20.2. Covering every layer

10. **Client SDK:** Do HTTP debugging, crash reports, and HAR/recordings avoid printing real tokens?
11. **Gateway:** Have NGINX/Envoy/ingress/CDN/WAF/load balancer log configs been audited?
12. **Application:** Do Spring filters, interceptors, error handlers, and serialization avoid writing credentials?
13. **Outbound HTTP:** Does RS → AS introspection mask both the Basic credential and the `token` form field?
14. **AS:** Does the token endpoint mask client_secret/refresh_token, issuance responses, and revocation?
15. **APM/OTel:** Are URL/header/body/exception attributes and baggage filtered at instrumentation/collector?
16. **Async:** Do workers, queues, dead-letter queues, and retries exclude raw tokens from payloads/logs?
17. **CI/CD:** Are test artifacts, snapshots, HARs, and console output free of production tokens?
18. **Exports:** Are dashboards, CSVs, tickets, emails, and vendor integrations access-restricted and checked for secrets?
19. **Backups:** Are object store/backup/DR retentions included in the incident cleanup strategy?

### 20.3. Security and operational controls

20. **Transport/storage:** Are logs sent over TLS, encrypted at rest, and governed by least-privilege IAM/RBAC?
21. **Access review:** Are log reads/downloads/exports audited, especially for production and security events?
22. **Retention:** Are there expiration policies and handling procedures for copies/immutable backups?
23. **Secret scanning:** Are scanners/canaries in place without relying solely on regex to claim safety?
24. **Incident response:** Is there a runbook to isolate logs, revoke/rotate credentials, and inspect all sinks?
25. **Revocation lag:** Is the time from AS revoke until RS/gateway caches stop accepting measured?
26. **Fail closed:** When AS introspection fails, does the RS avoid allowing tokens or logging raw tokens for debugging?
27. **Sender constraint:** Are DPoP/mTLS properly enforced while still forbidding logging of tokens/proofs?
28. **Regression tests:** Are canaries tested across 200/401/403/500/timeout, through the gateway and exporters?
29. **Dependency changes:** When upgrading frameworks, log formats, or instrumentation, are data-leakage tests run?
30. **Ownership:** Who owns logging data at the client, gateway, RS, AS, collector, SIEM, and vendor?

## 21. Anti-patterns to spot in code review

| Anti-pattern | Why it is dangerous | Replace with |
| --- | --- | --- |
| `log.info("token={}", accessToken)` | Directly leaks credential | `event=token_issued` + request ID |
| `log.debug("headers={}", allHeaders)` | May contain Bearer/Basic/Cookie | Boolean scheme/present, allowlist |
| `log.debug("request={}", requestObject)` | May serialize raw URL/body/headers | Selected event fields |
| `log.warn("URL " + fullUrl)` | Query/path contains secrets | Allowed route template/origin |
| `log.error("token response {}", body)` | Leaks access/refresh token | Result category/status |
| `log.debug("introspection form {}", params)` | Leaks token to verify | Token type hint, duration, result |
| `log.info("JWT claims {}", claims)` | Leaks identity/permissions, possibly token | Verified reason code, necessary audit ID |
| `metrics.tag("token", rawToken)` | Leaks credential and high cardinality | Service/route/result enum |
| `span.setAttribute("auth", rawHeader)` | Exports token to tracing backend | Presence/auth_scheme only |
| `exception = "failed " + rawRequest` | APM/error report contains secret | Sanitized exception code |
| `log.hash = SHA256(token)` by default | Creates unkeyed stable correlator without privacy policy | Do not log; controlled HMAC if mandatory |
| `log.info("token ends in " + suffix)` | Discloses part of credential | Request ID/internal token ID |
| `DEBUG=all` in production | Can turn on uncontrolled wire dumps | Scoped/time-limited debug + canary |
| Deleting only the SIEM index | Exports/backups hold copies | Inventory and remediate all sinks |
| Trusting `Cache-Control: no-store` to stop logs | HTTP caching differs from application logging | Redaction at source |
| Switching Bearer to opaque and allowing logs | Opaque can still be replayed | Do not log token value |

The common thread across these anti-patterns is **using credentials to solve observability problems**. Good observability does not require knowing the exact secret string; it requires **events, verified context, and correlation IDs**.

## 22. Conclusion

**Leakage in logs** is a security bug that can nullify the benefits of random, hard-to-guess access tokens. An opaque token cannot be decoded into claims by someone reading the log, yet **it can still be reused** if it is an active Bearer token. A JWT JWS can additionally expose its claims, while logged refresh tokens or client secrets can expand the incident scope far beyond a single API request.

A secure OAuth 2.0 system must:

- **Avoid generating logs containing credentials from the start**, preferring structured allowlists and route templates.
- Protect the entire path from client, proxy, RS, and AS to APM/collector/SIEM/export/backup.
- Avoid logging Authorization/DPoP/Cookie, raw URLs/queries, or form tokens/introspection responses.
- Keep enough request IDs, routes, statuses, latencies, and reason codes to **investigate without raw tokens**.
- When a credential is found in logs, **stop further leakage, restrict viewing permissions, revoke/rotate by credential type, check RS cache/propagation**, then handle copies/retention and investigate side effects.
- Use fake canary tokens and integration tests **across the real topology** to verify the system does not leak tokens on either success or error paths.

**Long-term principle:** credentials used to prove access rights **are not operational data to be logged**. Logging less, but **in a structured and purposeful way**, enables debugging errors without opening another path to privilege takeover.

## Standards References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, access/refresh token, grant, `Cache-Control: no-store`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization header (§2.1), form body (§2.2), URI query (§2.3), token disclosure risks.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): POST introspection, `active`, metadata, and RS caller protection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens and token-related grants.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and non-encrypted nature of JWS payloads.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding tokens to certificates and limitations when token text leaks.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof/key binding/replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth threat mitigation, sender-constraining, and refresh-token protection.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping tokens to target RS audience.
- [OWASP Cheat Sheet Series — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): logging design, data not to record, log injection prevention, and operational controls.
- [OpenTelemetry — Documentation](https://opentelemetry.io/docs/): instrumentation, telemetry pipelines, resource/span attributes, and collection configuration.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): configuring opaque access token introspection.
