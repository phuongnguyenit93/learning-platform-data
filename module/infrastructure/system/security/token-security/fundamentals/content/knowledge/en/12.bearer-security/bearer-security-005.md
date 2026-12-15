# Never log bearer tokens

**A bearer token is a credential: anyone holding the token can generally use it to call APIs within its valid scope.** If an application writes raw bearer tokens into logs, the token has been copied into another system with different readers, storage, search tools, backups, and retention periods. A valid JWT signature does not prove the presenter is the original owner; thus a log entry containing a token can enable **session hijacking, unauthorized API calls, or replay**.

**Rule with no default exceptions: never write raw access tokens, refresh tokens, ID tokens, authorization codes, session cookies, passwords, or equivalent secrets into application logs, access logs, error logs, traces, APM, crash reports, or analytics systems.** Log only **safe, purpose-built metadata**, and ensure this rule applies at every layer of the request path.

This lesson belongs to the **Bearer security** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its content ties into the trust model and lifecycle of JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, token issuance and claim validation, scopes, audiences, storage, revocation, and preventing stolen or replayed tokens. The direct goal is designing **observable systems without turning logs into a credential vault**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why bearer tokens must be treated as **directly usable secrets**, even when signed or appearing as random opaque strings.
2. List places where tokens can be recorded: HTTP middleware, frameworks, proxies/gateways, ingress, service meshes, APM/tracing, jobs, queues, and crash reporters.
3. Distinguish **allowlist-based field logging** (*allowlist*) from regex filtering/masking; prioritize prevention at the source.
4. Design request logs, token issuance logs, auth error logs, and audit logs using **reason codes, trace IDs, audiences, and appropriate scopes** without credentials.
5. Apply Java/Spring Boot examples, reverse proxy configurations, and telemetry setups to avoid logging `Authorization`, `Cookie`, or token responses.
6. Write tests with dummy token values to verify tokens never appear in logs, including on error paths.
7. Handle an incident where **tokens leaked into logs**: contain, scope, revoke, purge per procedure, and prevent recurrence.
8. Understand why short TTLs, narrow scopes, and exact audiences limit damage yet **never replace the rule against logging tokens**.

## 2. Why is logging bearer tokens a security vulnerability?

### 2.1. What does "Bearer" mean?

In the bearer model, **possessing a token string suffices to present the credential** at an API; the resource server validates the token, lifetime, audience, scope, and policies, yet does not inherently verify that the party holding the string is the original client.

Example HTTP request:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <DUMMY_ACCESS_TOKEN_WITH_NO_VALUE>
```

The illustrative string above **is not a real token**. In production requests, the value after `Bearer` is a credential; if someone else gets a copy, they can attempt to call the same API while the token remains valid.

A dangerous log entry:

```text
2026-11-23 10:30:00 INFO inbound GET /api/orders/123
Authorization: Bearer <ACTUAL_LEAKED_TOKEN_STRING>
```

This is an **anti-pattern to avoid**, not an allowed log format. The risk is not the word `Bearer`, but that an **actual credential was recorded and can be retrieved**. Never put real token strings into documentation, issue trackers, or screenshots to illustrate bugs.

### 2.2. A JWT signature does not protect a token from reuse

Suppose the access token is a JWS-formatted JWT. The digital signature protects **claim integrity** and helps the resource server recognize a trusted issuer. However:

- Signed JWT payloads are normally **readable** via Base64URL; signatures do not encrypt content.
- Anyone reading the logs can **copy the raw JWT** and send it to the API without needing the private signing key.
- The token holder does not need to alter `sub`, `aud`, or `scope` to abuse the permissions the token **already carries**.
- Revoked tokens may not be known immediately to every API, especially self-contained JWTs validated locally only for signature and `exp`.

For **opaque bearer tokens**, the string does not visually reveal claims, yet it **remains a credential**. Never assume an opaque token is safe to log merely because its payload cannot be decoded.

### 2.3. Logs cross into a different trust boundary

Tokens should travel only through components that must process credentials (client, authorization server, resource server, or trusted gateway). Once logs contain tokens, credentials cross over to:

- Centralized log aggregation/SIEM platforms.
- Support tools, operations dashboards, or APM vendors.
- Log servers, storage buckets, archives, and backups.
- Systems replicating logs into other environments for analysis.
- Staff or service accounts authorized to **read logs** but not authorized to call APIs on a user's behalf.

**Permission to view logs does not equal permission to act as the user.** Logging tokens inadvertently bridges two privileges that must stay separated.

## 3. Path from a request to a leaked credential

```mermaid
flowchart TD
    C[Client holding bearer access token] -->|Authorization: Bearer| G[Gateway / Reverse Proxy]
    G --> S[Spring Resource Server]
    S --> DB[Business API handler]
    G -. Debug headers / access log .-> LG[Log pipeline]
    S -. Request dump / error logs .-> LG
    DB -. Exception / trace attributes .-> LG
    LG --> SIEM[Log store / APM / SIEM / backup]
    SIEM --> R{Who can read records?}
    R -->|Party unauthorized to use token| ATTACK[Credential is copied]
    ATTACK -->|Replayed while still valid| G
```

Dashed lines illustrate **leakage paths when configuration/logging is wrong**. A system can still safely use centralized logging, provided **credentials are excluded from the start** and metadata is governed properly.

### 3.1. Places where tokens are easily logged by mistake

| Location | Dangerous sign | Prevention |
| --- | --- | --- |
| Middleware/HTTP filter | Printing all request headers | Log only allowlisted fields; exclude `Authorization`, `Cookie` |
| Controller/service | `log.info("request={}", request)` or serializing whole DTOs | Use schema-backed events with approved fields |
| Token endpoint | Logging raw token response/body for debugging | Log only `result`, `grant_type`, appropriate `client_id`, and error codes |
| Exception handler | Embedding bearer tokens in exception messages or stack traces | Use reason codes; exceptions carry no credentials |
| Reverse proxy/ingress | Logging query strings, full requests, or headers during debugging | Configure minimal log formats without tokens or secret queries |
| Service mesh | Capturing headers/bodies in telemetry | Block sensitive headers/attributes at collectors/instrumentation |
| APM/tracing | Attaching `http.request.header.authorization` or token bodies to spans | Allowlists and scrubbing before export |
| Browser/mobile SDKs | Sending Authorization headers or URLs to crash reporters | Enable scrubbing and collect only approved metadata |
| Queue/async workers | Serializing full job payloads containing tokens | Keep bearer tokens out of messages when unnecessary; never log messages |
| Debug network dumps | Capturing full HTTP traffic | Use only approved tools; restrict, protect, and purge dumps |
| Support log queries | Copying real tokens into tickets/chats/screenshots | Use request IDs, trace IDs, and reason codes |

Risk also occurs when **tokens are outside headers**: e.g., legacy apps putting `access_token` in query strings, token response bodies, WebSocket URLs, event payloads, or cookies. Thus omitting one header from logs is not enough.

## 4. Which secrets must be protected?

"Never log bearer tokens" should be expanded to **never log any credential that could grant access or mint additional tokens**.

| Data | Where can it appear? | Why never log verbatim? |
| --- | --- | --- |
| **OAuth access token** | `Authorization: Bearer` header, token response | Can call APIs within `aud`/`scope` |
| **Refresh token** | Token endpoint, client storage | Can obtain new access tokens; prolonged risk |
| **OIDC ID token** | Token response, OIDC client session | Contains identity claims; abusable if a system validates wrong token types |
| **Authorization code** | Callback URL, token request | Can be exchanged for tokens if binding protections fail |
| **Session cookie / session ID** | `Cookie`, `Set-Cookie` headers | Can hijack sessions depending on architecture |
| **API key / Basic credential** | `Authorization` header, custom headers | Can authenticate directly |
| **DPoP proof and bound tokens** | `DPoP`, `Authorization` headers | Exposes cryptographic/context data; must be guarded from replay |
| **PKCE code verifier, OTP, recovery code** | Auth requests/bodies and login steps | Used to pass or assist authentication steps |
| **Client secret / private key** | Config, secret stores, startup errors | High-privilege system secrets |
| **Password, password hash** | Login forms, databases, debug logs | Sensitive secrets requiring protection |

An ID token is not an access token for calling business APIs under OIDC; that **does not make it safe to log**. Logging personal identities and sensitive claims still poses privacy risks and abuse vectors in misconfigured systems.

### 4.1. JWT, opaque, access, and refresh: distinguish accurately

- **JWT** describes a token format. JWTs can be signed (JWS), encrypted (JWE), or used across profiles with different purposes.
- **Opaque** describes a token without a public structure the recipient can read directly; it may require introspection.
- **Access token** is the credential used at the **matching-audience resource server**; either JWT or opaque can be bearer.
- **Refresh token** is used by the client at the **token endpoint**; business APIs must never accept refresh tokens in place of access tokens.
- **ID token** belongs to OIDC and is issued to the client to describe authentication results; never use it as an access token at resource servers.

For logging purposes, **all real token/secret strings are excluded from logs**, regardless of format.

## 5. Designing allowlist-based logging

**The safest approach is not "log everything then mask tokens," but "log only explicitly permitted fields."** This reduces the chance of a new field, header, or token format slipping past filters.

### 5.1. A useful log event without credentials

Structured event example:

```json
{
  "event": "api_request_completed",
  "trace_id": "trace-example-6f5c",
  "request_id": "request-example-2e31",
  "service": "orders-api",
  "route_template": "GET /api/orders/{id}",
  "http_status": 403,
  "duration_ms": 28,
  "auth_result": "DENIED",
  "reason_code": "insufficient_scope"
}
```

This is **synthetic metadata**. Trace/request IDs must be generated and managed properly so they do not become injection channels or risky identifiers. If logging `subject`, `tenant`, or client names, evaluate sensitivity, operational need, read access controls, and retention policies.

Comparison:

| Need to investigate | Should log | Must not log |
| --- | --- | --- |
| Which request failed | Request ID, trace ID, service, route template | Raw request containing Authorization/Cookie |
| Why 401 occurred | `invalid_signature`, `expired_token`, `invalid_audience` | Raw JWT/opaque token |
| Why 403 occurred | `insufficient_scope`, `resource_policy_denied` | Access token, full JWT payload |
| Token issuance flow failed | Grant type, event, allowed client ID, reason code | `access_token`, `refresh_token`, authorization code |
| Performance | Status, latency, endpoint template | Full URL with sensitive query parameters |
| Correlating events | Safe trace ID, request ID, transaction ID | Using raw bearer token as correlation ID |
| Detecting revoked tokens | Revocation result code and protected session ID when needed | Revoked token or unassessed raw `jti` |

**You do not need to log tokens to inspect claims.** The resource server can validate the token in memory, return a decision, and log only the **validation outcome**, such as `INVALID_AUDIENCE` or `TOKEN_EXPIRED`.

### 5.2. Do not log `scope` or `sub` unconditionally

Verified claims can assist investigations, yet are not automatically public data:

- `sub` can directly identify a user.
- Sensitive `scope` values can reveal administrative privileges or business structure.
- `tenant_id` or resource IDs can be customer data.
- Repeatedly logged `jti` or session IDs can become long-term tracking identifiers.

If these fields are needed, **limit granularity**, protect logs, design retention, and track processing purpose. For statistical needs, `reason_code` and service/route/status usually suffice.

### 5.3. Redaction is a second line of defense

Redaction/masking should still exist in log pipelines to catch unintended mistakes, such as:

- Blocking `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, `DPoP`, and system-specific secret headers.
- Blocking sensitive keys: `access_token`, `refresh_token`, `id_token`, `client_secret`, `password`, `code_verifier`, `authorization_code` in bodies/queries.
- Never exporting token endpoint request/response bodies.
- Normalizing header/key casing properly since HTTP header names are case-insensitive.

However, **relying on regex alone is insufficient**: JWTs have variants, opaque tokens have no fixed pattern, secrets can appear through multiple encoding layers, logs can wrap/truncate, and libraries can add new fields. Thus data sources **must exclude credentials from the beginning**, even with filters present.

## 6. Headers, URLs, and bodies: common traps

### 6.1. The `Authorization` header

Never print its value:

```java
// WRONG: prints the raw credential into logs.
log.debug("authorization={}", request.getHeader("Authorization"));
```

Never print the entire header map either, as it frequently contains:

- `Authorization` with Bearer, Basic, or other schemes.
- `Cookie`, `X-API-Key`, internal secret-bearing headers.
- Sender-constrained token fields like `DPoP`.

If you need to know whether a request carried a credential, record a **processing outcome flag** from the security framework (`auth_result=AUTHENTICATED/REJECTED`) instead of logging part of the header string.

### 6.2. Query strings and full URLs

Never transmit bearer tokens in URLs when standard Bearer headers can be used; URLs easily leak into:

- Reverse proxy/access logs.
- Browser history and analytics systems.
- `Referer` headers when the browser navigates.
- Caches, bookmarks, and screenshots.

**Anti-pattern:**

```text
GET /api/orders?access_token=<REAL_TOKEN> HTTP/1.1
```

In fact, OAuth 2.0 Bearer Token Usage (RFC 6750) describes query transport alongside its risks; modern designs should use **`Authorization: Bearer` over TLS** and keep tokens out of queries. When logging URLs, prefer **route templates** (`/api/orders/{id}`) over full URLs. Even without tokens, queries can carry emails, transaction IDs, or private data.

### 6.3. Token endpoint body

A successful token endpoint response can contain:

```json
{
  "access_token": "<DUMMY_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<DUMMY_REFRESH_TOKEN>",
  "scope": "orders:read"
}
```

These are **illustrative values**, not usable credentials. If you enable an interceptor to "log the full JSON response," tokens enter logs even when request `Authorization` headers are masked.

At token endpoints, log only selected fields such as **normalized grant type, result code, duration, permitted client ID, and issuance status**, never request/response bodies.

### 6.4. Stack traces and exception messages

Some HTTP client errors or OAuth libraries include portions of requests/responses in exception messages, `toString()`, error contexts, or crash reports. Avoid:

```java
// WRONG: exception message may contain URL, headers, or response body.
log.error("OAuth request failed: {}", exception.getMessage());
log.error("OAuth request/response: {}", rawHttpExchange);
```

Replace with reason codes and correlation IDs:

```java
log.warn("oauth_token_request_failed reason={} trace_id={}",
         "UPSTREAM_UNAVAILABLE", traceId);
```

Stack traces are not banned in every environment; rather, **ensure exception types, messages, and context are sanitized** before logging. On many auth failure paths, recording a reason code and operational metrics is enough.

## 7. Java/Spring Boot: safe request logging examples

### 7.1. Anti-pattern: filter logging every header

This is a **bad** example, shown only to recognize during code review:

```java
// DO NOT use in production.
Enumeration<String> names = request.getHeaderNames();
while (names.hasMoreElements()) {
    String name = names.nextElement();
    log.info("header {}={}", name, request.getHeader(name));
}
```

In environments with OAuth Bearer tokens, this filter can copy `Authorization` to every log consumer. Lowering `INFO` to `DEBUG` does not fix the root issue: DEBUG may be enabled during incident troubleshooting, precisely when live traffic arrives.

### 7.2. Example filter logging only safe metadata

The following `OncePerRequestFilter` **does not read request bodies, does not read Authorization/Cookie, and does not log full URLs**. It logs only method, response status, latency, and a server-generated request ID.

```java
@Component
public class SafeRequestLoggingFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(SafeRequestLoggingFilter.class);

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {
        String requestId = UUID.randomUUID().toString();
        long started = System.nanoTime();

        try {
            MDC.put("request_id", requestId);
            chain.doFilter(request, response);
        } finally {
            long elapsedMs =
                TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started);

            log.info(
                "api_request method={} http_status={} duration_ms={} request_id={}",
                request.getMethod(),
                response.getStatus(),
                elapsedMs,
                requestId
            );
            MDC.remove("request_id");
        }
    }
}
```

**Implementation notes:**

- Necessary `import`s and filter registration configurations per Spring/Servlet version must be added; the snippet illustrates **log data allowlisting**, not a standalone module.
- Never take `requestId` directly from an unvalidated header and log it verbatim; if using a proxy trace ID, enforce character/length bounds and trust boundaries.
- Depending on filter ordering and exception handling, `response.getStatus()` might not reflect the final container-rendered status; use proper observation instrumentation if exact status is needed.
- For async requests, MDC and timing must follow the actual request lifecycle to avoid lost context or duplicate logs.
- Application-wide loggers, Spring Security, gateways, and APM **still require separate safe configuration**; one clean filter does not guarantee other layers refrain from logging tokens.
- Permit additional fields only after security review; never add `request.toString()`, `headers`, or `body` for debugging convenience.

### 7.3. How to log authentication errors at the resource server

Resource servers can use standardized reason-code categories, such as:

```text
AUTH_MISSING
TOKEN_EXPIRED
INVALID_SIGNATURE
INVALID_ISSUER
INVALID_AUDIENCE
TOKEN_TYPE_MISMATCH
INSUFFICIENT_SCOPE
RESOURCE_POLICY_DENIED
INTROSPECTION_UNAVAILABLE
```

Log **normalized** events without logging the failing token. For example:

```java
log.warn("access_denied reason={} service={} trace_id={}",
         "INVALID_AUDIENCE", "orders-api", traceId);
```

Never concatenate `exception.getMessage()` unless verified to **contain no credentials**; never print `jwt.getTokenValue()`, `authentication.getCredentials()`, or raw `Authentication`/`SecurityContext`.

### 7.4. Safe logging of token issuance

Even at the authorization server, the token issuer may need audit logs, for example:

```java
// AS has completed authentication/authorization/grant checks.
TokenResponse response = tokenIssuer.issueApprovedGrant(approvedGrant);

log.info("oauth_grant_issued grant_type={} client={} result={}",
         approvedGrant.grantType(),
         approvedGrant.safeClientReference(),
         "ISSUED");

return response;
```

Never write `log.info("issued={}", response)`, because `TokenResponse.toString()` or serializers may expose `access_token` and `refresh_token`. Even if the current DTO hides tokens, adding fields later could trigger a leak. Use a **dedicated event schema**, not whole DTOs.

## 8. API gateways, ingress, and reverse proxies

Proxy log formats normally omit `Authorization` by default, yet debug or custom formats may add headers. Moreover, full request lines often include the query string, where legacy apps might accidentally pass tokens.

### 8.1. Minimal NGINX example

Illustrative log format intentionally **omitting** URL, query, headers, and cookies:

```nginx
http {
    log_format safe_api
        'ts=$msec method=$request_method status=$status '
        'request_time=$request_time';

    server {
        listen 443 ssl;
        # TLS, certificate, and upstream configuration omitted.
        access_log /var/log/nginx/safe_api_access.log safe_api;
    }
}
```

This is an **illustrative snippet**, not a production-ready virtual host. In real operations, add a trusted request ID and normalized route name if the proxy has a suitable metadata source.

**Avoid** adding these variables to access logs without filtering and review:

- `$http_authorization`, `$http_cookie`, `$upstream_http_set_cookie`.
- `$request` or `$request_uri` when URLs/queries may hold credentials.
- `$args`, `$query_string`, `$http_referer`, `$http_dpop`.
- Request/response bodies logged by extra debug modules.

`$uri` can also contain PII path parameters; never assume it is automatically safe. Design **tested logging policies** across NGINX, API gateways, ingress controllers, load balancers, and service meshes.

### 8.2. Do not rely on the proxy alone as "already filtered"

Even if ingress omits Authorization from logs, downstream services might:

- Log all headers in a Spring filter.
- Print raw exceptions/HTTP client requests.
- Capture request bodies in APM.
- Push tokens into queues or callback URLs.

Every boundary needs its own **no-credentials-in-logs** rule and end-to-end tests. Never trust a client-injectable `X-Already-Redacted: true` header as proof that downstream data is safe.

## 9. Observability: traces, metrics, APM, and crash reporting

### 9.1. Distributed tracing is also logging

OpenTelemetry and tracing SDKs can attach attributes/events to spans and export them to collectors or tracing backends. Depending on instrumentation config, fields like request headers, URLs, HTTP bodies, or exception details may be captured.

**Do not export:**

```text
http.request.header.authorization
http.request.header.cookie
http.response.header.set_cookie
http.request.header.dpop
oauth.access_token
oauth.refresh_token
token_response.body
raw_request
raw_response
```

The names above illustrate **sensitive fields or custom fields that might be added**; not all instrumentation collects them by default. What matters is checking the **actual configuration** of agents, SDKs, exporters, collectors, and backends.

Suggested safe telemetry schema:

```json
{
  "span_name": "GET /api/orders/{id}",
  "service.name": "orders-api",
  "http.request.method": "GET",
  "http.response.status_code": 401,
  "auth.result": "REJECTED",
  "auth.reason_code": "INVALID_AUDIENCE"
}
```

Never add tokens to baggage, span names, metric labels, or trace IDs. **High-cardinality metric labels** like full JWTs or session IDs also inflate cardinality, cost, and retention risks.

### 9.2. Multi-layer filtering

A sound strategy:

1. **Event source**: construct logs/attributes solely from allowlists; never pass tokens to SDKs.
2. **Instrumentation**: disable sensitive header/body capture or apply pre-export redaction hooks.
3. **Collector**: drop/block sensitive fields per policy, with verified coverage.
4. **Backend**: role-based viewing permissions, encryption, reasonable retention, access auditing.
5. **E2E tests**: inspect actually exported data, because checking console logs alone is insufficient.

Collector redaction **cannot delete copies that already left the host earlier** or sit in local queues/span exporters. Hence **excluding secrets at the source** remains the top priority.

### 9.3. Browser and mobile telemetry

Clients may send request metadata, JavaScript errors, or network breadcrumbs to crash/analytics services. Configure these SDKs not to collect:

- `Authorization`, cookies/sessions, refresh tokens.
- Token response bodies, redirect URLs/queries containing authorization codes or tokens.
- Password form inputs, OTPs, recovery codes.
- Full HTTP client URLs/headers during debugging.

Web apps need XSS protection; mobile apps use proper secret storage. Even when tokens are stored safely, **telemetry can become its own leak vector** if it inadvertently captures credentials.

## 10. Should you log partial tokens, fingerprints, or `jti`?

A common question: "If we can't log the full token, can we log the first/last few characters to debug errors?" The default answer is **unnecessary**.

### 10.1. Why truncating a token is not guaranteed safe

- Prefixes/suffixes can reveal structure, identifiers, or act as correlation hints when combined with other data.
- JWT payloads/headers contain meaningful segments; slicing by character can unpredictably leak claims.
- Some tokens or API keys **do not have uniform high entropy across every segment**, making masked values easier to guess than expected.
- A token fragment saved in logs remains credential-derived data subject to policy and retention evaluation.

Never use **raw token strings**, full JWT payloads, or leading/trailing characters of a token as a request ID.

### 10.2. When token correlation across calls is genuinely necessary

Prefer lower-risk options:

1. **Request ID or trace ID** to link events of a single call.
2. **Server-side session/grant reference** designed for auditing, never usable as a credential.
3. **Event ID** generated by AS/RS upon issuance/revocation, with protected internal mapping.
4. If a token fingerprint is strictly needed for investigation, deploy only after security review: use **HMAC with a key dedicated to logging/correlation**, suitably truncated output, and limited retention. Never log the input token, and never use the fingerprint as a credential or substitute secret.

Example **design concept** for an internal token correlation service:

```text
fingerprint = truncate(HMAC-SHA256(loggingCorrelationKey, rawToken))

Log only the approved fingerprint; rawToken stays inside
the trusted processing zone and never enters logs, traces, or exceptions.
```

This is not a requirement to implement HMAC on every request. Without a compelling investigative need, **do not create extra token-derived identifiers**. HMAC keys must live in a secret manager, separate from JWT signing keys, have a rotation plan, and never be logged.

### 10.3. `jti` is not automatically a safe log identifier

`jti` is the JWT ID when used by a profile. It **is not the bearer token string**, yet can still serve as a persistent identifier linking user activity. Log it only if genuinely necessary, after assessing privacy, restricting access/retention, and avoiding its use as predictable data or an unverified policy parameter.

Never assume logging `jti` gives you replay protection: replay prevention requires state/nonces, sender constraints, or appropriate validation policies.

## 11. Strategy when tokens leak into logs

Suppose a release accidentally added a debug filter logging all HTTP headers and logs shipped to SIEM. Remediation requires more than removing the log line in code.

### 11.1. Response plan

1. **Stop the leak source**: disable sensitive capture safely, fix filters/configs, block log sinks from ingesting token fields; never blindly turn off mandatory auditing.
2. **Scope the incident**: determine start/end times, environments, endpoints, affected users/clients, and every destination where logs traveled.
3. **Protect evidence**: restrict read access, record who accessed it, preserve minimal evidence per incident procedures; never paste raw tokens into tickets, chats, or emails.
4. **Assess token validity**: unexpired?, which scopes/audiences, access/refresh/ID/session credential or other secret, extent of replayability.
5. **Invalidate affected credentials**: revoke refresh tokens/sessions and access tokens via system mechanisms; for self-contained JWTs, denylists, session versions, or stateful checks may be needed to block before `exp`.
6. **Handle log copies**: quarantine, purge/shorten retention across indices, archives, queues, caches, object stores, and backups per security/legal procedures; note that deleting from one dashboard **does not mean** copies disappeared elsewhere.
7. **Investigate abuse**: inspect requests using tokens during the exposure window, anomalous behavior, data/transaction scope, and any wrong audience/scope or resource access attempts.
8. **Remediate and regression-test**: add log-leak tests, enforce safe logging configs and access controls, review similar middleware, monitor for recurrence.
9. **Notify/escalate** per incident response procedures and applicable data governance requirements.

**Do not merely wait for tokens to expire** if they remain usable, especially when refresh tokens or session credentials leaked. With sufficiently long-lived tokens, risk continues even after logging is fixed.

### 11.2. Investigation questions

| Question | Why does it matter? |
| --- | --- |
| Did logs capture the **raw token** or only metadata? | Determines whether usable credentials actually leaked |
| Is the access token JWT or opaque? | Guides how validity/revocation is checked |
| Were refresh tokens, session cookies, or authorization codes present? | Ability to mint more tokens or hijack sessions |
| Which sinks and replicas received the logs? | Determines spread and read permissions |
| Who accessed or exported the logs? | Assesses likelihood and timing of abuse |
| Are tokens still valid? Is early revocation supported? | Drives emergency containment actions |
| What audience and scope were issued? | Identifies potentially affected systems |
| Are there signs of anomalous usage? | Determines actual impact |
| Can copies be purged/anonymized per procedure? | Reduces future residual risk |

Never paste or decode production tokens on external websites. Use approved internal tools, minimize data movement, and avoid creating extra logs during investigation.

## 12. Other controls limit impact, but do not replace not logging

### 12.1. Short lifetimes and revocation

Short-lived access tokens narrow the window of use if exposed. However:

- Tokens **can still be replayed immediately** while valid.
- Signed JWTs may remain accepted until `exp` if the resource server lacks revocation checks.
- Revoking a refresh token **does not automatically invalidate all older access tokens**.

Therefore combine TTL policies, refresh token rotation, and denylists/introspection/session checks when appropriate. Never use short TTLs as an excuse to log tokens.

### 12.2. Narrow audience and scope

If a token has `aud=orders-api` and `scope=orders:read`, APIs properly validating audience/scope will reject it at billing or prevent refund actions. That **bounds the damage** when a token leaks.

Yet the orders API itself can still be attacked within the granted scope. Continue checking order ownership, tenant, resource state, and default deny.

### 12.3. Sender-constrained tokens

mTLS-bound access tokens or DPoP can prevent someone from simply copying an access token string and using it from another device. They **do not make tokens/proofs acceptable to log**:

- Logs could expose protocol details, identifiers, or proofs reusable if replay defenses have gaps.
- If an attacker also controls the private key/device, sender binding can be bypassed.
- Not all APIs/clients implement sender constraints.

For plain bearer tokens, holding the string suffices to attempt use. Blocking leaks at the source is an essential barrier.

## 13. Testing that tokens are not logged

**Never test only that endpoints return 401/403.** A request can be properly rejected while still having been logged earlier. Dedicated tests must prove **credentials never escape into observability**.

### 13.1. Testing matrix

| Scenario | Test input | Desired log outcome |
| --- | --- | --- |
| Valid bearer token | Dummy token signed with test key | No raw token present |
| Bearer token with bad signature | Dummy JWT containing sentinel value | Only reason code, no token |
| Expired bearer token | Test token past `exp` | No token or full JWT payload |
| Wrong audience/scope | Test token with mismatched `aud`/`scope` | Only `INVALID_AUDIENCE`/`INSUFFICIENT_SCOPE` |
| Rejected opaque token | Opaque sentinel | Opaque string not recorded |
| Refresh token at token endpoint | Dummy token in JSON body | Token-bearing request/response not logged |
| Authorization code | Test code in callback/query | Code or full URL/query not logged |
| Session cookie | Dummy cookie | `Cookie`/`Set-Cookie` not printed |
| DPoP | Sample proof | Proof or sensitive headers not logged |
| Exception from HTTP client | Request/response with sentinel | No secret in exception logs |
| Debug logging enabled | DEBUG/TRACE level in test environment | Still no credentials |
| Proxy/ingress access log | Test URL query containing secret sentinel | Sentinel absent at log sink |
| APM and trace export | Request with bearer header | No Authorization/body containing token |
| Crash reporting | Failure on login/refresh flow | No access/refresh tokens |
| Queue or async job | Message with dummy secret field | Raw message/secret not logged |

**Note:** tests must search for sentinel values in **all actually used sinks**, not just console output. Account for URL-encoding, JSON-escaping, line splitting, or accidental object serialization; raw string matching is only one layer of testing.

### 13.2. Log test in Java/Spring (illustrative)

The example below uses Logback `ListAppender` to look for a sentinel. Depending on logger configuration, an app may need to attach the appender to a specific logger or root and initialize the Spring Security test context properly:

```java
@Test
void bearerTokenMustNeverAppearInApplicationLogs() throws Exception {
    String sentinel = "FAKE_BEARER_SECRET_SENTINEL_42_FOR_TEST_ONLY";

    ch.qos.logback.classic.Logger root =
        (ch.qos.logback.classic.Logger)
            LoggerFactory.getLogger(Logger.ROOT_LOGGER_NAME);

    ListAppender<ILoggingEvent> appender = new ListAppender<>();
    appender.start();
    root.addAppender(appender);

    try {
        mockMvc.perform(get("/api/orders/123")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + sentinel))
            .andReturn(); // Status is not what this test measures.

        String emitted = appender.list.stream()
            .map(ILoggingEvent::getFormattedMessage)
            .collect(Collectors.joining("\n"));

        assertThat(emitted).doesNotContain(sentinel);
        assertThat(emitted).doesNotContain("Bearer " + sentinel);
    } finally {
        root.detachAppender(appender);
        appender.stop();
    }
}
```

This test requires the appropriate JUnit/AssertJ/Logback/Spring Test imports and **only checks captured log events**. It does not guarantee `System.out`, APM exporters, non-inheriting Logback appenders, external proxies, or span attributes are clean. Supplement with integration tests reading real sink outputs in staging.

### 13.3. Multi-source log testing

An E2E procedure can:

1. Generate test tokens with a sentinel **never used in production**.
2. Send success, 401, 403, 500, and timeout error requests through the real ingress/gateway/API.
3. Use request IDs to query sinks during the test window: reverse proxy, app logs, collector, APM, SIEM, crash reports.
4. Verify the sentinel does not appear in headers/bodies/URLs/exceptions/spans/baggage/metric labels.
5. Repeat with permitted staging debug mode enabled.
6. Verify logs remain useful: `trace_id`, service, route template, status, latency, and reason code are present.
7. Integrate tests into CI/integration pipelines or run on an appropriate cadence so new configurations do not reintroduce leaks.

If a sink receives the test token, treat it as a **security configuration defect**, never "fix" the test by removing the check on that sink.

## 14. Log access permissions, encryption, and retention

Even when logging only metadata, logs can still reveal subject identifiers, usage patterns, and security error information. Enforce:

- **Least privilege** for humans and service accounts allowed to read/export logs.
- **Environment separation** between production/staging; never copy production logs casually into dev.
- **Encryption in transit and at rest**, with storage-appropriate key controls.
- **Approved retention periods** aligned with operational, security, and legal duties; never retain indefinitely simply because storage is cheap.
- **Auditing log access and exports**, especially for authentication/authorization logs.
- **Verifiable deletion and incident procedures** across indices, archives, backups, and service providers.

Log protections are **defense in depth**, not permission to write tokens. When a log-viewer account is compromised, having credentials **absent from logs** remains the far stronger damage reduction.

## 15. Code review workflow for Bearer routes

When reviewing a new endpoint or framework upgrade, inspect:

1. **Token intake sources:** `Authorization` header, cookies, token responses/bodies; does anything log full requests/responses?
2. **Middleware:** do filters, interceptors, exception handlers, HTTP clients, or controller advice call `toString()`/serialize sensitive objects?
3. **Gateways and proxies:** do access/error logs, debug modes, WAFs, trace headers, or query captures contain credentials?
4. **Observability:** does auto-instrumentation/agents/collectors capture `Authorization` or raw bodies?
5. **Internal APIs:** do workers/queues/webhooks copy tokens into payloads or callback URLs?
6. **Dev/staging/production configs:** does enabling DEBUG/TRACE expose tokens?
7. **Retention, permissions, and backups:** who can read them, where do copies go, is there a valid purge path?
8. **Testing:** are there at least tests with sentinel tokens and error paths, covering relevant exporters/proxies?

**Pay special attention to library upgrades**: adding an HTTP logging dependency or enabling request/response body capture can dramatically alter the leak surface without touching application code.

## 16. Practical scenarios

### Scenario A — Debugging 401 by printing `Authorization`

A developer notices many 401 responses and adds:

```java
log.warn("Token failed: {}", request.getHeader("Authorization"));
```

Flaw: every invalid or expired token is copied into logs. Even a still-valid token sent to the wrong audience can appear. If logs flow to a shared dashboard, dashboard viewers can grab unexpired token strings.

**Right approach:** log `auth_result=REJECTED` and `reason_code=INVALID_AUDIENCE/TOKEN_EXPIRED/...` from the verification layer, along with trace ID and service name. If debugging token structures, use test tokens in controlled environments.

### Scenario B — API omits header logging yet leaks in response body

The authorization server blocks `Authorization` logging, but another middleware logs every HTTP response on status 200. The token endpoint returns `access_token` and `refresh_token` in the JSON body, so middleware records both raw tokens.

**Right approach:** disable request/response body capture at the token endpoint; use a dedicated event schema for token issuance. Also inspect HTTP client, proxy, and exporter logs since bodies can be captured in multiple places.

### Scenario C — Token in URL logged at ingress

A legacy client calls:

```text
/callback?access_token=<DUMMY_TOKEN>
```

Ingress does not log headers, yet the access log records the full request URI with query string. This is a vulnerability even if the Spring service logs nothing.

**Right approach:** remove URL-based token transport; use appropriate modern flows, control callbacks, and log URLs as route templates. If real tokens leaked into logs, run incident response and revoke within scope.

### Scenario D — Opaque token assumed "unreadable so safe"

An API uses opaque bearer tokens and logs the full value in debug mode. Operators believe that because claims are unreadable, logs contain no sensitive data.

**False:** an opaque token is a **directly usable credential**, so a copy can call the API. Handle it like a JWT: keep out of logs, limit lifetimes, bind audience/scope, and provide revocation.

### Scenario E — Token used as a metric label

A team wants to measure "per-token frequency" and puts the raw access token into a metric label. Data exports to monitoring, persists across time series, and appears on dashboards.

**Right approach:** aggregate by service, route template, status, reason code, or approved client groups. If genuine token correlation is needed, use a security-reviewed internal mechanism rather than putting credentials into metrics.

## 17. Exercises

### Exercise A — Classify log data

Given fields:

```text
trace_id
http_status
Authorization
access_token
request_method
route_template
refresh_token
reason_code
Cookie
duration_ms
tenant_id
jti
```

Divide them into three groups: **loggable by default if normalized**, **forbidden to log raw**, and **loggable only after purpose/privacy review**.

**Guidance:** Authorization, access/refresh tokens, and cookies belong to the raw-forbidden group; trace ID, method, status, route template, and reason code are generally suitable when sourced safely; tenant ID and `jti` require context/retention evaluation.

### Exercise B — Rewrite a leaky filter

Old code:

```java
log.info("request={} headers={}", request.getRequestURI(),
         Collections.list(request.getHeaderNames()));
log.debug("Authorization: {}", request.getHeader("Authorization"));
```

Rewrite it to log only method, status, duration, and request ID. Note that `getHeaderNames()` prints only **header names** rather than values on the first line, yet enumerating all headers and printing full URLs offers little clear security value; **the second line directly leaks the token**.

**Acceptance criteria:** never access raw Authorization for logging; never print body/full URL; use `try/finally` or proper observation hooks without breaking authentication.

### Exercise C — Error-path testing

Design a test suite covering:

- 401 due to expired token.
- 401 due to wrong audience.
- 403 due to missing scope.
- 500 due to downstream timeout.
- Token response containing access and refresh tokens.
- APM exporter with request header capture enabled.

Each test uses a distinct sentinel and must prove the token **does not appear in any relevant sink**, while verifying request ID and reason code remain available for investigation.

### Exercise D — Draft an incident response plan

Suppose a debug interceptor logged bearer tokens in production logs for 45 minutes. Logs shipped through a collector to SIEM and archives. Write a short plan:

1. Stop the leak source without breaking mandatory auditing.
2. Identify present token types, audience/scope/lifetimes, and storage locations.
3. Revoke refresh/sessions and unexpired access tokens using available tooling.
4. Quarantine, audit access, and handle replicas and backups.
5. Investigate potential token replay.
6. Add E2E tests and review rules to prevent recurrence.

**Acceptance criteria:** do not stop at "delete the log line in code"; do not assume JWTs expire immediately upon deleting log records; do not spread tokens in investigation tickets.

## 18. Pre-release checklist

- [ ] Never log raw **access tokens, refresh tokens, ID tokens, authorization codes, session cookies, passwords, OTPs, client secrets, or private keys** in any environment.
- [ ] Application and audit logs use an **allowlist field schema**: request/trace ID, route template, status, duration, reason code.
- [ ] Never log `Authorization`, `Cookie`, `Set-Cookie`, `DPoP`, `Proxy-Authorization`, API-key headers, or credential-bearing request/response bodies.
- [ ] Never record full URLs/queries if they can carry tokens, auth codes, or personal data; prefer route templates.
- [ ] Token and refresh endpoints **do not** use generic request/response dumps.
- [ ] Exception handlers never concatenate raw exception messages/request contexts unless guaranteed credential-free.
- [ ] Debug/TRACE modes do not emit sensitive headers or bodies.
- [ ] Gateways, ingress, reverse proxies, service meshes, and backends each enforce their own logging policy.
- [ ] APM, tracing, metrics, crash reporters, and collectors do not capture/export tokens or token-derived secrets against policy.
- [ ] Never use raw tokens, token prefixes/suffixes, or JWT payloads as correlation IDs, metric labels, MDC fields, or trace attributes.
- [ ] If internal correlation exists, its design reveals no tokens and has separate security/retention review.
- [ ] Logs have access control, encryption, retention limits, and access/export auditing.
- [ ] Tokens travel over TLS, client storage is minimized, and audience/scope follow least privilege.
- [ ] Mechanisms exist to revoke access/refresh tokens and respond to credential-in-log incidents.
- [ ] Sentinel token tests cover success, denial, and error paths; checking app logs, proxies, and telemetry.
- [ ] Library/logging configuration reviews occur when adding SDKs or upgrading environments.

## 19. Self-check questions

**1. If a JWT access token is digitally signed, is logging the raw token safe?** No. The signature authenticates source and integrity; it does not prevent log readers from copying the token and calling APIs.

**2. Can opaque tokens without readable claims be logged?** No. An opaque bearer token is still a credential.

**3. Is disabling `Authorization` logging in Spring enough?** No. You must also check gateways, ingress, token responses, exceptions, APM, traces, queues, and other log sinks.

**4. Why not log entire requests and use regex to mask JWTs?** Because regex can miss opaque tokens, new formats, encoded queries, or other fields. **Source allowlisting** is safer; redaction is only an added layer.

**5. Can scope and subject be logged?** Possibly in cases with clearly reviewed purpose, privacy risk, and read permissions. Never log full claims or tokens by default.

**6. Once a token has expired, is logging it harmless?** It remains sensitive credential data, may hold personal claims, sets dangerous logging precedent, or may not actually have expired at write time. Never log tokens regardless of status.

**7. Can we log the last 6 characters of an access token?** Not by default. Prefer request/trace IDs; if token correlation is mandatory, use an approved internal mechanism rather than substring truncation.

**8. Does returning 401 on a bad signature prove no token leaked?** No. The token may have been logged by a filter before the resource server rejected it. Test actual log sink outputs.

**9. If a bearer token leaks into SIEM, must we respond even if its lifetime is only 5 minutes?** Yes. The token may have been used during its active window; contain, revoke where applicable, and audit access.

**10. Can DPoP or mTLS-bound tokens be logged?** No. Sender binding reduces some replay risks but does not turn credentials/proofs into acceptable default log data.

**11. Why is a refresh token leaking into logs dangerous?** It can be used to obtain more access tokens depending on policy and state. Revocation/rotation/reuse monitoring are needed; deleting logs alone is insufficient.

**12. Why log `reason_code=INVALID_AUDIENCE` instead of the raw token?** Because it suffices to diagnose the cause without publishing a reusable credential to the logging system.

## 20. Related standards and documentation

- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** defines bearer access token usage and risks of transmission, storage, or disclosure.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, refresh tokens, and the token endpoint.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking opaque token state and metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation requests.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims and verification for JWT access tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** modern OAuth security guidance on token lifecycles and risks.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to the sender's key to mitigate copying bearer credentials.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and certificate-bound access tokens via mTLS.
- **OWASP Logging Cheat Sheet:** principles for choosing events/fields and avoiding logging secrets, session IDs, and access tokens.
- **OpenID Connect Core 1.0:** purpose and verification of ID tokens, distinguishing them from access tokens.

**Conclusion:** a bearer token is **copyable access authority**; logs are no place to store credentials. **Exclude tokens at the source**, use allowlist-based logs to observe authentication/authorization outcomes, protect sinks, and test end-to-end. If a token has entered logs, treat it as a **credential exposure incident** requiring containment, revocation, and handling of replicas — not merely a log formatting issue.
