# Keeping Tokens Out of Logs

**Chapter:** Observability  
**Lesson:** Keeping Tokens Out of Logs  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Language:** English

In systems using **opaque access tokens**, the Resource Server (RS) typically receives credentials via `Authorization: Bearer ...` and then sends the token to the **Authorization Server (AS)** to verify its status using OAuth 2.0 Token Introspection (RFC 7662). The token looks like a random string, but **anyone who possesses a valid bearer token can use it within the granted scope**, if there are no sender constraints or additional safeguards. When a token is written to access logs, exceptions, traces, metric labels, HTTP debug output, or CI files, the observability infrastructure itself can become a credential distribution point.

The lesson **Keeping Tokens Out of Logs** guides the design of logging, tracing, metrics, and audits that are useful enough for operations without exposing access tokens, refresh tokens, AS introspection credentials, DPoP proofs, cookie/session secrets, or unnecessary identifying metadata. This is an important part of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module: understanding the opaque token mechanism, validating via the AS, managing scope/audience/expiry/revocation/cache, and fault tolerance **without trading credential security for debuggability**.

> **Core principle:** Log **security events and categorized outcomes**, do not log **reusable proof of access**. An independent `request_id`/`trace_id` can be sufficient to connect system layers; a raw access token or a fingerprint linking tokens across services is not required by default for observability.

**Technical scope:** Java 17+, Spring Boot 3.x, Spring Security 6.x (primarily Servlet; with Reactive notes), Logback/SLF4J, reverse proxy, OpenTelemetry/Micrometer, AS RFC 7662, and Redis cache. The examples are **illustrative designs**; you must verify against specific versions and run integration/security tests before production. All hosts, token markers, IDs, and expiration times are simulated; do not use real bearer tokens in examples, articles, tickets, or logs.

## Learning Objectives

1. Explain why bearer access tokens, including **opaque tokens without readable claims**, remain sensitive information that must be protected.
2. Distinguish raw tokens, session credentials, AS caller credentials, DPoP/mTLS material, token fingerprints, and PII metadata in observability.
3. Map out the points where tokens may appear: gateway, app, HTTP client, AS, Redis, tracing, metrics, exceptions, and CI.
4. Design **allowlist-based structured logs** instead of dumping raw requests/responses and trying to mask data afterward.
5. Generate safe observability fields: `request_id`, trusted `trace_id`, `resource_server`, `outcome`, `reason`, `as_alias`, `cache_tier`, and timestamps/durations.
6. Use Spring Security/Servlet filters, exception handling, and MDC following the principle of not reading/writing headers/bodies containing credentials.
7. Control logging of HTTP introspection calls and debug libraries/interceptors when the RS sends raw tokens + caller secrets to the AS.
8. Prevent tokens from appearing in URLs/queries/paths, tracing attributes, baggage, metric labels, exception messages, or CI output.
9. Create **synthetic marker/canary tests** that scan multiple observability layers and verify there are no credential leaks.
10. Build retention/access policies, alerts, incident runbooks, test matrices, and release gates for safe operations.

---

## 1. Why do opaque tokens still need to be kept secret?

### 1.1. "Opaque" does not mean "harmless if exposed"

An opaque access token is usually an unpredictable string; the RS cannot inspect claims itself and must rely on AS introspection. If an attacker sees the token string in logs, they do not need to decode it: they can **attempt to present the token as a bearer credential** at APIs where the token is still valid and permitted by audience/scope.

```text
Client
  Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
       |
       v
Reverse proxy / gateway
       |
       v
Orders Resource Server
       | POST /introspect
       | token=<OPAQUE_ACCESS_TOKEN>
       v
Authorization Server
       |
       v
active: true / false + metadata
```

**Vulnerability:** If the proxy logs `Authorization`, the RS HTTP client logs the `token=...` form, or a tracing agent captures the request body, the token has been replicated outside the original credential storage.

### 1.2. JWT differs from opaque tokens in format, not in bearer security requirements

| Criterion | Opaque access token | JWT bearer access token |
| --- | --- | --- |
| Common appearance | Random string / reference token | Structured token header.payload.signature |
| How RS gets status/metadata | Usually via AS introspection or trusted lookup | Can verify signature/claims locally depending on profile |
| If raw token is logged | Can be replayed while still active | Can be replayed while still valid |
| If decoded/previewed | Should not guess claims from raw string | Base64URL claims are **not encryption** |
| Logging policy | Do not log raw token | Do not log raw token/payload containing PII |
| Token fingerprint risk | Correlation, dictionary/tracking depending on data | Correlation, similar privacy risks |

`active:false` after revocation can render an exposed token unusable, but **there is no reason to intentionally log tokens and wait for revocation**. Log collectors often replicate data across multiple storages and have retention periods longer than the token lifetime.

### 1.3. Bearer vs sender-constrained tokens

DPoP or certificate-bound mTLS tokens may be hard to reuse without the private key/certificate, but **the raw token is still sensitive**: it can assist correlation, be misused on downgrade, if a proof leaks, or on endpoints with incomplete binding checks. Do not log `DPoP` proofs, `Authorization`, or certificate private keys. Sender constraints are **not a license to write access tokens into logs**.

## 2. Data that must be protected in observability

Do not look only for the exact string "token". Many credentials pass through layers as HTTP headers, form fields, cookies, JSON, or exceptions.

| Data | Example source | Risk when logged | Default |
| --- | --- | --- | --- |
| Raw opaque access token | `Authorization: Bearer` | Replay/access | **Do not log** |
| Raw JWT access token | Bearer header | Replay, claim exposure | **Do not log** |
| Refresh token | AS token/revoke exchange | Maintain session, issue access tokens | **Do not log** |
| Authorization code | Redirect query/callback | Exchange token within validity window | **Do not log** |
| Client secret/private-key assertion | RS→AS Basic/JWT client auth | Impersonate RS caller | **Do not log** |
| Introspection form `token=...` | POST body RS→AS | Expose raw bearer token | **Do not log** |
| `DPoP` JWT proof | DPoP header | Proof/session correlation, replay window | **Do not log** |
| mTLS client certificate/private key | TLS/ingress | Identity/credential leak | Do not log certificate bytes/private keys |
| Session cookie/CSRF secret | Cookie/Set-Cookie | Session hijack/CSRF defenses | **Do not log** |
| `Proxy-Authorization`/API keys | Headers | Credential replay | **Do not log** |
| Token hash/HMAC fingerprint | Debug/cache correlation | Persistent cross-request tracking | **Do not log by default** |
| `sub`/`username`/email | Introspection/principal | PII, re-identification | Restrict, do not use in metric labels |
| `client_id`/tenant ID | Introspection/business | Business/identity correlation | Per classification/audit policy |
| `scope`/`aud` | Introspection | Reveal resource capabilities/scale | Log reason groups, do not dump whole claims |
| `cnf.jkt`/`cnf.x5t#S256` | Proof binding metadata | Stable correlation identifier | Do not log value |
| `jti` | Token/DPoP unique ID | Correlation/replay investigation | Do not use as default log/metric label |
| Dynamic URL query/path | Callback, APIs | May contain tokens/PII | Route template/allowlist |
| Exception message | HTTP client/decoder | May contain headers/body | Log only safe error codes/classes |

**Protecting secrets** and **protecting privacy** are two related but distinct goals. `scope` is not necessarily a bearer secret, yet a log detailing every user grant can still violate data minimization, expose access privileges, or aid reconnaissance.

## 3. Map of potential token leak points

```mermaid
flowchart TD
    C["Client + Bearer token"] --> CDN["CDN/WAF"]
    CDN --> ING["Ingress / API Gateway"]
    ING --> RS["Spring Resource Server"]
    RS --> AS["HTTP client -> AS introspection"]
    RS --> REDIS["Redis active-token cache"]
    RS --> ERR["Exceptions / debug / SQL audit"]
    CDN --> PIPE["Logs / traces / metrics pipeline"]
    ING --> PIPE
    RS --> PIPE
    AS --> PIPE
    REDIS --> PIPE
    ERR --> PIPE
    PIPE --> COL["OTel Collector / forwarder"]
    COL --> BACK["APM, SIEM, log store, dashboards"]
    BACK --> CI["Exports, support tickets, CI artifacts"]
```

### 3.1. Easily overlooked points

1. Reverse proxies log the entire `$request` including query strings by default.
2. HTTP interceptors log **full request headers/body** when DEBUG is enabled.
3. Tracing libraries automatically capture `http.request.header.authorization` or custom `url.full`.
4. `MDC.put("token", ...)` causes every log line for the request to carry the credential.
5. An exception `throw new IllegalStateException("Invalid token " + token)` leaks the token via the stack trace.
6. `ObjectMapper.writeValueAsString(authentication)` puts principal/credentials into JSON logs.
7. `WebClient/RestTemplate/Feign` request logging prints the outgoing introspection form containing both the raw token and RS client secret.
8. `Redis key` uses the raw token and cache debug logs keys.
9. AS logs the entire `POST /introspect` or `POST /revoke` request body.
10. Prometheus metric label `token_id` or HMAC fingerprint causes long-term correlation/high cardinality.
11. CI fails and prints the full WireMock request journal, API trace, or environment variables.
12. Support exports/tickets include screenshots of `Authorization`, request headers, or log dashboards containing tokens.

### 3.2. Ask the right question: "Are logs created **before or after** redaction?"

A collector filter can mask tokens in the primary log store, but the token may still already exist in:
- local file/stdout;
- container runtime buffer;
- sidecar shipper queue;
- tracing SDK buffer;
- retry spool or dead-letter queue;
- backups/snapshots or APM ingestion.

Therefore, the sustainable solution is **data minimization at the source**, followed by redaction as **defense in depth**. "Using a single regex at the SIEM" is not enough.

## 4. RFC 6750/7662 and how information enters logs

### 4.1. Authorization header

According to RFC 6750, a Bearer token is typically sent using:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <SYNTHETIC_OPAQUE_TOKEN>
```

**Do not** log full request headers; do not log body/header objects via `toString()`. If you only need to know that a credential was sent, use:

```json
{
  "auth_scheme": "bearer",
  "credential_present": true,
  "outcome": "denied",
  "reason": "invalid_token"
}
```

These fields must be derived from **trusted request/security processing**, not from an unverified client-controlled header.

### 4.2. Introspection POST: the token moves a second time

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

The same request contains **two types of credentials**: the raw access token in the form and the RS caller credential in the header. If HTTP wire logging is enabled, both are likely to leak.

Better logging:

```json
{
  "event": "oauth.introspection",
  "resource_server": "orders",
  "as_alias": "auth-primary",
  "http_status_class": "2xx",
  "result": "active_verified",
  "duration_ms": 24
}
```

**Do not** record the entire AS response containing `sub`/`client_id`/`jti`/`cnf` or the raw request body. Nor is it necessary to log the token to distinguish `active:false` from network errors: use a safe result enum.

### 4.3. AS HTTP 200 does not mean the token is active

RFC 7662 allows the response:

```json
{"active": false}
```

with HTTP 200. Logs need to distinguish `active_verified`, `inactive`, and `as_unavailable`. Do not turn an HTTP 401 error caused by a wrong caller secret into "token inactive" in security reports.

### 4.4. Query parameters are a severe leak surface

RFC 6750 describes some ways of transmitting bearer tokens other than headers but emphasizes their risks; in modern systems, you should **avoid tokens in URL queries**. URLs get copied into browser history, Referrer, proxy logs, and dashboards. Route tests must reject/not support `?access_token=...` if policy only allows the Authorization header. Do not log raw `request.getQueryString()` to "investigate mis-sent tokens".

## 5. Allowlist-based log design: which fields are permitted?

### 5.1. Sample event schema

```json
{
  "event": "oauth.resource_request",
  "timestamp": "2030-01-01T00:00:00Z",
  "resource_server": "orders",
  "environment": "production",
  "route_group": "orders.read",
  "http_method": "GET",
  "http_status": 403,
  "request_id": "req-7c49",
  "trace_id": "3a1b9cc12df847f79cc26d3b4f0c78e0",
  "authn_result": "authenticated",
  "authz_result": "denied",
  "deny_reason": "insufficient_scope",
  "token_profile": "bearer",
  "introspection_source": "as",
  "cache_tier": "miss",
  "policy_version": "orders-v7",
  "duration_ms": 18
}
```

**All values are examples.** Do not use full paths with dynamic segments containing PII; `route_group` is defined by a server **allowlist**, not taken verbatim from `request.getRequestURI()`. `trace_id`/`request_id` are not tokens and must not be derived by hashing raw tokens.

### 5.2. Allowed fields and limits

| Field | Source | Limits to test |
| --- | --- | --- |
| `event` | Enum defined in code | Do not accept arbitrary strings from client |
| `resource_server` | Trusted deployment config | Do not take from `X-Service` |
| `route_group` | Matched route pattern/allowlist | Do not copy raw query/path |
| `method` | HTTP method enum | Do not log arbitrary body |
| `status` | Numeric response status | Do not concatenate into exception text |
| `request_id` | Generated trusted server-side | Character/length bounds |
| `trace_id` | Validated trace context or generated | Do not use baggage as metadata |
| `authn_result` | Result from security chain | `authenticated`/`rejected`/`unavailable` |
| `authz_result` | Authorization outcome | `allowed`/`denied`/`not_evaluated` |
| `reason` | Small enum | Do not take full AS body/error message |
| `cache_tier` | Internal cache adapter | `none`/`l1`/`redis`/`as` |
| `policy_version` | Application config | Do not use unchecked tenant input |
| `duration_ms` | Measured timer | Nonnegative numeric |
| `token_profile` | Verified contract/result | Do not copy arbitrary token_type claim |

**Do not add `"token":"..."`, `"authorization_header":"..."`, `"principal":{...}`, or `"introspection_body":"..."`.** If new fields are needed, schema changes must undergo privacy/security review and regression tests.

### 5.3. Structured logging beats request dumps

A log message like `"HTTP request = " + request` is dangerous because the `toString()` implementation may print credentials; object serialization may automatically expand when upgrading dependencies. Conversely, a field allowlist creates a **stable contract** for testing, querying, and alerting.

### 5.4. Reason enums sufficient for operations

Safe examples:

```text
invalid_token
inactive_token
expired_token
wrong_issuer
wrong_audience
insufficient_scope
sender_proof_missing
sender_proof_invalid
client_auth_failed
as_rate_limited
as_unavailable
protocol_error
cache_expired
cache_integrity_failed
policy_denied
tenant_denied
```

Use a categorized enum; do not pass unreviewed `OAuth2AuthenticationException.getMessage()` into JSON. For OAuth HTTP error responses, disclose only information appropriate to RFC 6750/API policy, and do not put sensitive metadata in the WWW-Authenticate description.

## 6. Correlation without needing token fingerprints

### 6.1. Request ID and Trace ID

For the question "How did this request travel through the gateway, RS, and AS?", use **`request_id` and `trace_id`**:
- the gateway generates/propagates a request ID with validated length/charset;
- the RS preserves trace context across the outgoing AS request (without including credentials in baggage);
- the AS logs the request/caller alias and correlating request ID if the trust contract allows;
- metrics aggregate by service, outcome, and latency, **not by token string**.

Trace IDs are identifiers, **must not be used for authorization decisions**. They also have correlation capability across multiple systems, so they require appropriate access control and retention; avoid copying arbitrary client-provided trace data without validation.

### 6.2. Why not use SHA-256(token) in every log?

Hashing a token does not automatically ensure safety:
1. It creates a **stable cross-request identifier** for the same credential.
2. If token entropy is low or the format is predictable, an unsalted digest aids dictionary attacks.
3. If the token hash is already used as a Redis key or correlation handle, exposing the hash can aid traffic analysis.
4. Putting the digest into metric labels creates high cardinality.
5. An HMAC fingerprint still links requests sharing the same token for anyone with log access, and the key can be subject to rotation/leak.

**By default:** do not log raw tokens, and do not log token digests/fingerprints.

### 6.3. When token-level correlation is genuinely required for investigation

In some regulated/security audit environments, it may be necessary to inspect multiple requests using the same credential. In such cases, there must be a separate threat model and approval; for example, storing a **keyed HMAC** in a tightly restricted audit store, with key rotation, namespaced by issuer/service, very short retention, audited access, and prohibited from being exported to general metrics/dashboards. Do not turn this exceptional option into a default recommendation.

### 6.4. Stable user identities are not good metric labels either

`sub`, email, client ID, tenant ID, and `jti` can cause privacy risks/cardinality issues. Metrics should use reason category/service/route group. If per-user auditing is a legitimate requirement, use audit storage separate from the observability pipeline and apply retention/access controls per policy.

## 7. Distinguishing logs, metrics, traces, and audits

| Data type | Purpose | Safe content | Content that should not be present |
| --- | --- | --- | --- |
| **Application log** | Debug failures/operations | Request ID, service, safe reason, latency | Raw token, headers/body, full principal |
| **Metric** | Aggregation over time | Counts, latency histograms, low-cardinality labels | Token/fingerprint/sub/jti |
| **Trace** | Latency/flow analysis | Span names, route templates, status, safe events | `Authorization`, body, raw query, baggage secrets |
| **Security audit** | Accountability/compliance | Restricted access events, provenance, case-specific identity | Bearer token/refresh token/caller secret |
| **Incident evidence** | Case-by-case investigation | Redacted timeline, affected components, safe probes | Raw victim credential in tickets/chat |
| **AS token state store** | Source of truth for tokens | Token reference/AS-controlled metadata | Do not copy state store into open logs |

### 7.1. Metrics do not replace security audits

A counter `oauth_introspection_total{outcome="active"}` indicates how many times tokens were active, **not proof that token A was used by user B**. If accountability is needed, use a controlled audit with verified identity, while still excluding bearer tokens from audit fields.

### 7.2. Logs do not replace token introspection

A log entry recording `"token accepted at t0"` is not proof that the token is still active at `t1`. The RS must follow AS freshness/revocation policies. Observability must not become authorization decisions based on logs.

## 8. Spring Security: common logging surfaces

### 8.1. Servlet components

```text
HTTP request
  -> Filter chain
  -> BearerTokenAuthenticationFilter
  -> AuthenticationManager / OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> AS HTTP client
  -> SecurityContext
  -> Controller/service
  -> Exception translation
  -> Response/logging/tracing filters
```

Each layer can produce logs. Tests must inspect not only the controller but also AS client request logging and ingress. A Spring Security `DEBUG` configuration in tests may print more decisions/exceptions than production; **do not assume all debug logs always contain or never contain tokens**. Must be verified in practice per version.

### 8.2. Dangerous APIs when used carelessly

```java
// CÁC MẪU KHÔNG AN TOÀN:
log.info("Authorization={}",
    request.getHeader("Authorization"));

log.debug("Query={}", request.getQueryString());

log.error("Authentication failed: {}", exception.getMessage());

log.info("Principal={}", authentication);

MDC.put("token", bearerToken);
```

These statements can put credentials, queries containing tokens, messages with raw tokens, or principal metadata into logs. Even if `authentication.getCredentials()` is cleared by the framework after auth, `toString()` on a custom principal may still print attributes/PII. Do not treat absence in one version as a universal guarantee.

### 8.3. Safer: log only categorized outcomes

```java
log.info(
    "oauth_event resource_server={} result={} reason={}",
    "orders",
    "denied",
    "insufficient_scope");
```

`reason` must be a code-defined enum/constant. Do not replace `reason` with verbatim HTTP error messages from the AS or Bearer token parser.

## 9. Java Servlet: safe request telemetry filter

A `OncePerRequestFilter` can record request/result latency **without reading the Authorization header, query, body, or principal**. The example below generates an independent request ID and logs only the route group **according to a server-defined allowlist**.

```java
import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.web.filter.OncePerRequestFilter;

public final class SafeRequestTelemetryFilter
        extends OncePerRequestFilter {

    private static final Logger LOG =
        LoggerFactory.getLogger(SafeRequestTelemetryFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        long start = System.nanoTime();

        // Mã độc lập, không phụ thuộc raw token/cookie/user header.
        String requestId = UUID.randomUUID().toString();
        String method = safeMethod(request.getMethod());

        // Không lấy nguyên request URI, query hay headers để log.
        String routeGroup = "unclassified";

        try {
            MDC.put("request_id", requestId);

            chain.doFilter(request, response);

        } finally {
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start);

            // Route group có thể được gán bởi một trusted router
            // hoặc interceptor theo whitelist đã kiểm.
            Object route = request.getAttribute(
                "observability.safe_route_group");

            if (route instanceof String s && isKnownRoute(s)) {
                routeGroup = s;
            }

            LOG.info(
                "http_request resource_server={} request_id={} "
              + "route_group={} method={} status={} duration_ms={}",
                "orders",
                requestId,
                routeGroup,
                method,
                response.getStatus(),
                durationMs);

            MDC.remove("request_id");
        }
    }

    private static String safeMethod(String method) {
        if ("GET".equals(method)) return "GET";
        if ("POST".equals(method)) return "POST";
        if ("PUT".equals(method)) return "PUT";
        if ("PATCH".equals(method)) return "PATCH";
        if ("DELETE".equals(method)) return "DELETE";
        return "OTHER";
    }

    private static boolean isKnownRoute(String value) {
        return "orders.read".equals(value)
            || "orders.write".equals(value)
            || "orders.other".equals(value);
    }
}
```

### 9.1. What the example **intentionally does not do**

- Does not read `request.getHeader("Authorization")`.
- Does not read `request.getQueryString()` or log dynamic segments of `getRequestURI()`.
- Does not wrap the body to dump payloads.
- Does not call `authentication.toString()`.
- Does not log `exception.getMessage()` or full exceptions that could contain credentials.
- Does not derive the request ID by hashing the raw token.
- Does not take the route name directly from client parameters.
- Does not keep MDC after the request (to avoid cross-request contamination).

### 9.2. Avoid assuming this filter always receives the exact auth outcome

The example only records HTTP status and route group. If exact `authn_result/authz_reason` is needed, you must instrument a trusted Security filter/event listener/authorization result per Spring version; **do not infer all deny reasons from status 401/403**. For example, 403 could be due to CSRF, insufficient scope, or tenant policy. Also verify filter ordering so it covers responses produced by the security chain.

### 9.3. MDC in async Servlet

`OncePerRequestFilter` and MDC need careful evaluation with async requests, error dispatches, thread handoffs, and executors: MDC is ThreadLocal and does not automatically propagate/clear across all callback paths. Use tested context propagation or logging at request boundaries; do not copy MDC containing user data. Test async/error dispatches and `finally`/cleanup.

### 9.4. Do not log exception objects directly

In `finally`, log only status/latency. If error classification is needed, use an **allowlisted** safe exception type from a handler; do not pass a raw `Throwable` into log statements unless all nested exception messages and stack traces have been evaluated. Stack traces are useful for incidents, but can accidentally contain URLs/forms/headers in messages.

## 10. Spring MVC request logging filter: safer defaults

Some applications use `CommonsRequestLoggingFilter`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.filter.CommonsRequestLoggingFilter;

@Bean
CommonsRequestLoggingFilter minimalRequestLoggingFilter() {
    var filter = new CommonsRequestLoggingFilter();

    // Những flag này không bảo đảm URL/path được scrub.
    filter.setIncludeHeaders(false);
    filter.setIncludePayload(false);
    filter.setIncludeQueryString(false);

    // Không dùng cho public untrusted paths trừ khi
    // xác nhận output format và URL sanitizer.
    return filter;
}
```

**This is not yet a safe enough recipe to enable broadly in production.** Depending on the implementation, request logs may still contain URIs/paths with credentials, and other logging categories/dependencies may still print headers. **Prefer the safe structured filter in section 9** and verify actual logs on the project's Spring version. Do not enable blanket request logging and expect these three flags to hide every source.

### 10.1. Spring WebFlux and Reactor Netty

The reactive stack has different request/response logging/wiretap behavior than Servlet. Enabling `reactor.netty.http.client`/`server` wiretap at BODY/HEADERS level can expose the Authorization header and introspection POST form. Disable raw wiretap in production for token flows or use instrumentation libraries with verified redaction. Reactor Context and MDC also require propagation tests; do not use simple ThreadLocal and claim it is safe enough on reactive pipelines.

### 10.2. Feign/RestTemplate/WebClient

AS introspection may use different HTTP clients:
- `RestTemplate` interceptors;
- Spring `RestClient` interceptors;
- `WebClient` ExchangeFilterFunction;
- OpenFeign log level `FULL`;
- Netty wire logging.

Do not log request/response headers/bodies of introspection. When measurement is needed, record only `as_alias`, `duration`, `http_status_class`, `result_enum`, and retry count. If debug sampling is enabled, tests must still ensure no raw credentials are recorded.

## 11. HTTP client calling AS introspection: log only operational metadata

An RS needs to call `POST /introspect` to verify an opaque access token. This is a **high-sensitivity** network path because the same request contains both the client's bearer token and the RS's credentials used to authenticate with the AS.

### 11.1. Safe interceptor for RestTemplate/RestClient

Example interceptor that only measures time/status **without recording URI, headers, or body**:

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class SafeIntrospectionHttpTelemetry
        implements ClientHttpRequestInterceptor {

    private static final Logger LOG =
        LoggerFactory.getLogger(SafeIntrospectionHttpTelemetry.class);

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution)
            throws IOException {

        long started = System.nanoTime();

        try {
            ClientHttpResponse response =
                execution.execute(request, body);

            LOG.info(
                "oauth_introspection_http as_alias={} status={} "
              + "duration_ms={}",
                "auth-primary",
                response.getStatusCode().value(),
                elapsedMs(started));

            // Không đọc/dump response body, headers, request URI.
            return response;

        } catch (IOException ioFailure) {
            LOG.warn(
                "oauth_introspection_http as_alias={} result={} "
              + "duration_ms={}",
                "auth-primary",
                "transport_error",
                elapsedMs(started));

            // Không log ioFailure.getMessage() hoặc ioFailure object;
            // message có thể chứa URI, header hoặc proxy content.
            throw ioFailure;
        }
    }

    private static long elapsedMs(long start) {
        return TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - start);
    }
}
```

**This is transport telemetry**, not yet classifying `active:true/false`. An HTTP 200 from introspection can have either verdict; only the **introspection result parser** should report `active_verified` or `inactive`. Do not attach `active=true` to logs just because of HTTP 200.

### 11.2. Why not log `request.getURI()`?

Trusted AS endpoints are usually fixed, but the URI could contain query parameters due to misconfiguration, redirect chains, or other debug interceptors. If you need to distinguish multiple ASes, use an **alias from trusted config** like `auth-primary` instead of the full URL. Do not use `request.getHeaders()` or `body` because they carry credentials.

### 11.3. Do not forget the layers beneath the interceptor

A safe interceptor does not disable automatic HTTP debug logging from:
- Apache HttpClient wire logging;
- OkHttp `HttpLoggingInterceptor` at BODY/HEADERS level;
- Reactor Netty wiretap;
- Feign `FULL`;
- reverse proxy outbound network logs;
- OpenTelemetry HTTP instrumentation depending on configuration;
- server-side AS access logs.

Tests must observe **every destination receiving logs**, not only the interceptor's output.

### 11.4. Retries and circuit breakers

When the AS returns 429/503/timeout, logs can record `outcome=rate_limited/unavailable`, `attempt=1,2,...`, and `retry_budget`, without needing a token ID. Do not generate a log line containing the HTTP request body on each retry. If active token evidence has exceeded its TTL, the RS must fail closed; logging must not infer a "token revoked" verdict from an AS error.

### 11.5. AS status code 401 differs from RS 401

An AS HTTP 401 may be due to wrong RS caller credentials. The protected Orders API may return 401 for an invalid access token. Logs need to set `component=as_introspection` vs `component=resource_endpoint` so a botched credential rotation does not turn into millions of "user token invalid" alerts.

## 12. Exception logging, error responses, and `WWW-Authenticate`

### 12.1. An exception can contain a token in its message

Dangerous examples:

```java
// CÁC ANTI-PATTERN:
throw new IllegalArgumentException("Bad bearer " + token);

log.error("OAuth introspection failed", exception);

log.warn("Auth header={}",
    request.getHeader("Authorization"));
```

Many logging frameworks will print the entire `exception.getMessage()`, nested causes, and stack traces if an exception object is passed. HTTP client errors sometimes contain URL/body/response snippets. For credential flows, **do not trust an exception message from any library to be redacted** unless proven by contract/version/tests.

### 12.2. Safe diagnostic exception taxonomy

Classify **inside** the error handler:

| Internal exception category | Safe log reason | Do not record |
| --- | --- | --- |
| Token inactive verified by AS | `inactive_token` | Raw token/response body |
| Token expired | `expired_token` | Full claims/token |
| Wrong audience | `wrong_audience` | Complete audiences/token |
| Insufficient scope | `insufficient_scope` | Full principal/client headers |
| RS caller auth to AS failed | `as_caller_auth_failed` | Basic credentials/AS response |
| AS timeout | `as_timeout` | HTTP request body/URI query |
| AS 429 | `as_rate_limited` | Raw Retry-After if not validated |
| AS 503 | `as_unavailable` | Client credentials/stack message |
| DPoP proof mismatch | `sender_proof_invalid` | Proof JWT/`ath`/`jti` |
| Redis MAC mismatch | `cache_integrity_failed` | Cached value/key digest |
| Unknown exception | `internal_error` | Full throwable/traces in open logs |

### 12.3. Returning errors to clients must also avoid token leakage

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/json

{"error":"unauthorized"}
```

Do not return `"invalid token: <raw token>"` or debug principal details in API errors. `error_description` (if used) must be safe and not excessively disclose issuer/grants/token identifiers. For `insufficient_scope`, handle according to RFC 6750 and privacy policy; do not automatically include sensitive scope lists in public error messages if unnecessary.

### 12.4. Balancing diagnostics with safety

To find root causes without printing full exceptions, you can record:
- subsystem alias (`as-primary`, `orders-rs`);
- failure class from an **allowlist**, e.g. `tls_validation_failure`;
- bounded exception **class name** (no message);
- timeouts, retries, HTTP status class;
- independent `request_id`, `trace_id`;
- dependency/policy version.

Detailed stack traces can be collected separately in an isolated debug environment with **synthetic tokens** or restricted-access incident evidence, after verifying redaction. "Turn off all logs" is not the goal; the goal is logs useful enough **without containing bearer credentials**.

## 13. MDC, Logback, and log level configuration

### 13.1. MDC keeps only safe keys

```java
MDC.put("request_id", requestId);
MDC.put("resource_server", "orders");
// Không đặt MDC.put("access_token", token).
try {
    processRequest();
} finally {
    MDC.remove("request_id");
    MDC.remove("resource_server");
}
```

**Important:** `MDC.clear()` can erase trace/context fields owned by other frameworks; use `MDC.remove` with the exact keys set by the application, or scope-based restoration. For async contexts, test cleanup/propagation separately.

### 13.2. Logback Pattern prints only safe MDC fields

```xml
<configuration>
  <appender name="CONSOLE"
            class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>
        %d{yyyy-MM-dd'T'HH:mm:ss.SSS'Z',UTC}
        %-5level
        logger=%logger{24}
        request_id=%X{request_id:-none}
        %msg%n
      </pattern>
    </encoder>
  </appender>

  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
  </root>
</configuration>
```

Specify only safe MDC fields; **do not** use `%X` to dump the entire MDC. However, `%msg` can still contain a token if any code path sends a token into a log message. Therefore, appender configuration **cannot replace code review/log leak tests**. For structured JSON encoders, also configure an allowlist of fields/MDC keys and test actual output.

### 13.3. Spring Security DEBUG/TRACE

Enabling DEBUG/TRACE can help inspect filter ordering/authorization but may expose sensitive data depending on implementation and dependencies. Do not enable global `org.springframework.security=TRACE`, `org.apache.http.wire=DEBUG`, or Netty wiretap directly in production without testing. When an incident requires raising the log level:
1. specify a narrow scope/package and short time window;
2. use synthetic credentials if possible;
3. review outputs in staging;
4. enable on a single pod/canary with access control;
5. have auto-expiry/revert;
6. verify log sinks do not contain tokens.

### 13.4. Config-based masking filters are an additional line of defense

Regex redaction at Logback/appender helps handle accidental `Authorization: Bearer X`, but **does not cover all formats**: Base64URL tokens, tokens in JSON forms, multipart, URLs, escaping, chunks, wrapped objects, differently named headers. Prefer allowlist structured events at the source; masking at the appender/collector is defense in depth tested with adversarial inputs.

### 13.5. Do not lose debugging capability

Some log lines should be kept:
- "AS timeout, retry budget exhausted";
- "scope denial at orders.write";
- "Redis cache MAC rejected";
- "Token inactive verified by AS";
- "DPoP proof verification failed";
- "Clock skew outside tolerated bound".

All of these can have event, reason, timestamp, request ID, service alias, latency, and no tokens.

## 14. Reverse proxy, ingress, API Gateway, and WAF

Access logs at the edge are often large and retained for a long time. Just one inappropriate default can cause all tokens to be stored in systems outside the application.

### 14.1. Nginx: avoid `$request_uri` and `$request`

Variables prone to carrying sensitive queries/paths:
- `$request`: request line containing URI + query string;
- `$request_uri`: raw URI including query;
- `$args` or `$query_string`: query parameters;
- `$http_authorization`, `$http_cookie`: credentials;
- `$upstream_http_set_cookie`: session cookie.

Even `$uri` can contain dynamic paths with secrets/PII, so **do not treat $uri as an unconditionally safe log field**.

### 14.2. Nginx allowlist log format (illustrative)

```nginx
# Các route nhóm do admin định nghĩa; map output chỉ là
# literal allowlist, không copy raw URI vào output log.
map $uri $security_route_group {
    default "unclassified";
    ~^/api/orders/[0-9]+$ "orders.detail";
    ~^/api/orders$ "orders.collection";
    ~^/health$ "public.health";
}

log_format security_safe escape=json
    '{"ts":"$time_iso8601",'
    '"request_id":"$request_id",'
    '"route_group":"$security_route_group",'
    '"method":"$request_method",'
    '"status":$status}';

access_log /var/log/nginx/access-safe.log security_safe;
```

The illustrative config must place `map` in the appropriate context and test the effective Nginx config. Do not log raw URIs or queries; unmatched routes → `unclassified`. Even if the access log is safe, **Nginx error logs and WAF/CDN logs may still contain paths/queries in error messages**. Inspect all sinks, not just a single `access_log` directive.

### 14.3. Route templates instead of URLs

```text
Unsafe:
  GET /api/orders/123?access_token=<OPAQUE_TOKEN>
  GET /callback?code=<AUTHORIZATION_CODE>

Preferred log:
  route_group=orders.detail method=GET status=401
  route_group=oauth.callback method=GET status=400
```

Route granularity must balance cardinality and privacy. Do not put `orderId`/email/user ID into route labels if they can identify users.

### 14.4. Envoy/service mesh/access log

Envoy and gateways often allow formatting access logs with dynamic operators. Use only status, method, latency, validated request ID, and **config-controlled route name/operation ID**. Avoid formatters that capture `:path`/query, `Authorization`, full headers, DPoP, or body. If the route name comes from a client-supplied header, it is **not a trusted label**.

### 14.5. CDN/WAF/APM in front of the gateway

A CDN/WAF may store full request metadata to detect attacks; safe app logging is not enough if cloud edge logs still contain Authorization, cookies, or query tokens. You must verify each provider's service contract, redaction controls, retention, data residency/access, and export pipeline. Do not assume "masked logs are enabled at RS" means WAF logs are also masked.

## 15. OpenTelemetry: tracing without secrets

OpenTelemetry has semantic attributes for HTTP, services, and exceptions. Traces can be correlated across gateway, RS, and AS without recording raw tokens or introspection bodies.

### 15.1. Safe sample span

```json
{
  "name": "oauth.introspection",
  "attributes": {
    "service.name": "orders-rs",
    "peer.service": "auth-primary",
    "http.request.method": "POST",
    "http.response.status_code": 200,
    "oauth.introspection.outcome": "active_verified",
    "oauth.cache.tier": "miss",
    "oauth.policy.version": "orders-v7"
  },
  "duration_ms": 21
}
```

Custom `oauth.*` attribute keys are **illustrative conventions** and should not be interpreted as mandatory attributes of OpenTelemetry semantic conventions.

### 15.2. Dangerous attributes if recorded verbatim

- `http.request.header.authorization` / legacy `http.request.header.Authorization`;
- `http.request.header.cookie`, `http.response.header.set_cookie`;
- `http.request.header.dpop`;
- `url.full`, legacy `http.url`, `http.target`, `url.query` if query/path contains a token;
- `http.request.body`, `http.response.body`, or custom `request.payload`;
- `exception.message` and `exception.stacktrace` if raw tokens appear in nested messages;
- `rpc.request.metadata` if it contains credentials;
- `baggage` with user/token identifiers;
- `db.statement` if the app writes tokens into queries or statement text;
- `messaging.message.payload` if tokens are in the payload.

**Semantic attribute names change across versions/instrumentations.** Redaction policies need to include both old and new field aliases, and review custom instrumentation written by the team.

### 15.3. Sampling is not redaction

Reducing sampling from 100% to 1% **does not make the remaining 1% any less dangerous**. Tail sampling may buffer full spans before deciding to keep/drop; tokens may remain in memory/spools. Secrets must be blocked **before attributes are added** or removed via verified controls at the SDK/collector.

### 15.4. Trace context and baggage

`traceparent` carries trace/span IDs and does not need tokens; `baggage` can contain any key-values supplied by applications or clients. **Do not attach access tokens, token hashes, sub/email/client secrets to baggage** for cross-service correlation. Validate inbound baggage keys/lengths; propagate only trusted low-sensitivity context.

### 15.5. OpenTelemetry Collector: defense in depth

Example configuration deleting certain known span attributes before sending through an exporter:

```yaml
processors:
  attributes/drop_sensitive:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: http.response.header.set_cookie
        action: delete
      - key: http.request.header.dpop
        action: delete
      - key: url.full
        action: delete
      - key: url.query
        action: delete
      - key: http.url
        action: delete
      - key: http.target
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/drop_sensitive, batch]
      exporters: [otlp/safe_backend]
```

**Verify actual collector versions, processors/receivers/exporters**: the example only describes one **traces pipeline** and a few keys; it does not automatically remove tokens from logs/metrics, span events, resource attributes, custom fields, or other exporters. Do not configure a collector by only defining `processors` and forgetting to add it to each pipeline; separate pipelines can bypass sanitization. If a backend receives data via another path, that path must be protected too.

### 15.6. Tracing exception events

Auto-instrumentation may record `exception.message`/`exception.stacktrace`. For token-processing flows:
- prefer safe error codes/exception types;
- do not construct exception messages containing tokens;
- verify whether the collector deletes/transforms sensitive attributes;
- test logs and traces on the **error path**, not only the success path.

## 16. Micrometer/Prometheus metrics: do not use tokens as labels

### 16.1. Safe metric schema

```text
oauth_introspection_requests_total{
  resource_server="orders",
  as_alias="auth-primary",
  outcome="inactive"
}

oauth_introspection_duration_seconds_bucket{
  resource_server="orders",
  as_alias="auth-primary",
  le="0.05"
}

oauth_resource_authorization_denied_total{
  resource_server="orders",
  route_group="orders.write",
  reason="insufficient_scope"
}
```

**Outcomes and route groups must have a small set of values controlled by code/policy.**

### 16.2. Do not do the following

```text
oauth_token_seen_total{token="<OPAQUE_TOKEN>"}
oauth_token_seen_total{token_sha256="..."}
oauth_token_seen_total{token_hmac="..."}
oauth_scope_denied_total{sub="user-42",scope="arbitrary-client-string"}
http_requests_total{url="/api/orders/123?access_token=<TOKEN>"}
```

These labels cause:
- credential/correlation/PII exposure;
- high cardinality overloading Prometheus;
- long retention and difficulty deleting from time series;
- increased risk when Grafana/dashboards are shared outside the security team.

### 16.3. Safe Java Micrometer counter

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

final class SafeTokenMetrics {
    private final MeterRegistry registry;

    SafeTokenMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void introspectionResult(String outcome) {
        // Chỉ cho phép enum constants, không nhận response text.
        String safeOutcome = switch (outcome) {
            case "active" -> "active";
            case "inactive" -> "inactive";
            case "unavailable" -> "unavailable";
            default -> "other";
        };

        Counter.builder("oauth.introspection.requests")
            .tag("resource_server", "orders")
            .tag("outcome", safeOutcome)
            .register(registry)
            .increment();
    }
}
```

In a real project, use a Java enum instead of `String` to enforce fixed cardinality at the API level. Do not pass `principal.getName()`/`token` into `tag(...)`. Counter naming is exported to Prometheus according to backend conventions (dots → underscores, suffixes depending on config/version); do not rely on a single unverified export name.

### 16.4. Alert on rates, not token IDs

Examples:
- `as_unavailable_rate > threshold`;
- `as_caller_auth_failed` rising;
- `cache_integrity_failed` non-zero;
- `sender_proof_invalid` spiking;
- `active_token_validation_latency_p99` high;
- `revoke_enforcement_lag` exceeding SLO;
- RS `error_rate` rising.

There is no need to log tokens to detect a botched AS credential rotation or proof replay failures.

## 17. Redis cache and telemetry: do not leak tokens via keys

Many systems cache introspection results to reduce AS QPS. Caches often use the raw token as the lookup key in naive code, but if Redis keys are logged/inspected/snapshotted, the token can be exposed.

### 17.1. Wrong: Redis key contains bearer

```text
redis key:
  oauth:introspection:<RAW_OPAQUE_ACCESS_TOKEN>

debug log:
  cache miss key=oauth:introspection:<RAW_OPAQUE_ACCESS_TOKEN>
```

Even if the Redis key has a short TTL, the key can still enter Redis MONITOR, metrics, AOF/backups, admin logs, or incident screenshots.

### 17.2. Better: HMAC key scoped by trusted context

```text
cache_key =
  "oauth:itx:orders:v7:" +
  HEX(HMAC_SHA256(
       secretKey,
       issuer || rsCaller || audience || profile || rawToken
  ))

cache_value =
  minimal verified active metadata
  + absolute cacheUntil
  + policy/schema version
  + integrity protection as required
```

**Note:** An HMAC cache key **does not** make the value confidential or integrity-protected. If the value stores `sub`/`scope`, it requires ACLs, TLS, payload minimization, retention, and potentially AEAD encryption/MAC per threat model. **Do not log HMAC output or the whole Redis key** because it is a stable correlation handle.

### 17.3. Cache observability without keys

```json
{
  "event": "oauth.cache_lookup",
  "resource_server": "orders",
  "tier": "redis",
  "outcome": "miss",
  "duration_ms": 2,
  "policy_version": "orders-v7"
}
```

Keep outcomes `hit/miss/expired/schema_reject/integrity_reject/redis_unavailable` as an enum; do not log `token_hash` or Redis values. A cache hit does not replace audience/expiry/scope and per-request sender-proof validation.

### 17.4. Redis MONITOR/slowlog/backup

`MONITOR` and command debugging can expose arguments of Redis commands, including keys/values. If Redis still receives raw tokens in **values** or keys, turning off app debug is not enough. Restrict permissions for administrative commands, inspect slowlog/backup permissions, and do not put screenshots containing credentials into tickets. Cache keys should be HMAC-based and values designed safely from the start.

### 17.5. Key rotation/cache policy version

HMAC key rotation, Redis ACL changes, and policy version rollouts must have runbooks: avoid logging old/new keys for comparison; use synthetic evidence tests, hit/miss metrics, and cache purge/namespace isolation. If the integrity MAC key rotates, do not skip the MAC check when reading old entries.

## 18. mTLS/DPoP and binding proof logging

### 18.1. DPoP proofs are sensitive data

DPoP (RFC 9449) typically sends a JWT proof in the `DPoP` header, binding method/URI/iat/jti and `ath` to the access token. Do not log the entire proof or `jwk`/`jkt` as a stable identifier, even though the public JWK part is not a private key. Do not log `ath`/`jti`, as they can aid correlation or forensic misuse.

Safe event:

```json
{
  "event": "oauth.sender_proof",
  "resource_server": "reports",
  "profile": "dpop",
  "result": "denied",
  "reason": "ath_mismatch",
  "request_id": "req-92bc"
}
```

`reason` is an internal enum; do not log the raw proof, access token, or `cnf.jkt`.

### 18.2. mTLS certificate binding

RFC 8705 uses the certificate thumbprint `cnf.x5t#S256` in the certificate-bound access token profile. Logging the full certificate chain or subject DN can cause PII/correlation exposure; private keys must never be logged. You can use `profile=mtls`, `result=binding_failed`, `reason=thumbprint_mismatch` without storing thumbprint bytes.

### 18.3. Introspection caller mTLS ≠ Access token bound mTLS

The RS may use mTLS with the AS to authenticate the **introspection caller**; this is a different TLS connection from **client→RS**. Logs should distinguish events `as_caller_mtls_auth_failed` and `access_token_binding_failed` via safe reasons, without logging certificates/proofs. Successful AS caller mTLS does not prove that the current client request possesses the key of the bound token.

### 18.4. Proof replay diagnostics

A DPoP `jti` replay detection can record the count of `replay_rejected`/rate by service/route, without putting `jti` or token fingerprints into Prometheus labels/general logs. If forensic correlation requires an ID, use an approved restricted security audit mechanism.

## 19. Tokens appearing in URLs, referrers, cookies, and payloads

### 19.1. URL queries and redirect callbacks

Authorization codes in `?code=...`, state/nonce, and URL queries can enter:
- browser history;
- reverse-proxy access logs;
- Referer headers to other websites;
- APM `url.full`;
- browser analytics;
- exception messages;
- clipboards/tickets.

Even when access tokens are sent in the Authorization header, the callback authorization code is still a short-lived credential. Log the **route template** (`oauth.callback`) and status; do not log the full URL.

### 19.2. Path segments and route patterns

A buggy client might call `/api/tokens/<RAW_TOKEN>` or place a token in the path to test an endpoint. `$uri` or servlet `request.getRequestURI()` will contain the token. Do not consider "not logging queries" sufficient; a route group allowlist and omitting the path is safer.

### 19.3. Cookies and sessions

`Cookie`/`Set-Cookie` contain session IDs or tokens. Do not log headers, browser storage dumps, or `JSESSIONID`. The app's use of OAuth2 bearer APIs does not eliminate sessions/cookies in the admin console or login flow. Test both types of routes.

### 19.4. JSON, form, multipart, and GraphQL

Tokens can reside in the request body: `access_token`, `refresh_token`, `client_secret`, `authorization_code`; a GraphQL variable or JSON field can contain a credential even when the request fails. Do not log raw bodies to debug decoder/validation errors; use schema error codes, allowlisted field names, and request IDs.

### 19.5. Egress and third-party analytics

Do not send tokens/credentials in analytics events, customer support webhooks, error-reporting SDKs, or session replay tools. These products can automatically capture URLs, headers, cookies, and DOM inputs. Audit outgoing payloads and configure privacy filtering/field allowlists; contracts with providers must meet data requirements.

## 20. Logging at the Authorization Server and revocation endpoints

The "keep tokens out of logs" principle applies **at the AS as well**, not only at the RS.

### 20.1. Token issuance endpoint

The AS `/token` endpoint can receive authorization codes, refresh tokens, client credentials, and return access tokens/refresh tokens. Do not log request/response bodies. Safe events:
- low-cardinality `grant_type` enum;
- internal `client_alias` if privacy policy permits;
- `issue_result`/`failure_class`;
- latency;
- `request_id`.

Do not log `client_secret`, `code`, `refresh_token`, `access_token`, or the token response JSON.

### 20.2. Introspection endpoint

The AS receives raw tokens from RS callers. The AS needs to audit caller authentication/authorization and active/inactive outcomes, but **must not store raw tokens**. If a token record reference is needed for security purposes, use only protected AS-internal IDs per access/retention policy; do not emit that ID to default public logs.

### 20.3. Revocation endpoint

RFC 7009 receives the token to revoke via form parameters. Safe log:

```json
{
  "event": "oauth.revocation",
  "as_alias": "auth-primary",
  "caller": "authenticated_client_class",
  "result": "accepted",
  "request_id": "req-3e71",
  "duration_ms": 12
}
```

Do not log the `token=...` form or `token_type_hint` alongside the raw token. Under RFC 7009, a successful response does not necessarily distinguish whether the token existed; logs/public errors should not reveal token state outside policy.

### 20.4. Authentication audits may contain subjects under strict access control

Some organizations need to record authenticated subject/client identity for compliance. In that case, do so through a **separately permissioned audit system**, with clear data classification/retention and access auditing; do not mix it into general traces/metrics. **Even audits do not need raw bearer tokens.**

## 21. Managing log storage, retention, and access control

Not writing tokens is the first requirement; you still need to control **who can view logs**, **where logs go**, and **how long they are kept**.

### 21.1. Separating data stores

| Data store | Appropriate read permissions | Retention | Content |
| --- | --- | --- | --- |
| Application operational logs | SRE/dev via RBAC | Per operational policy | Safe event fields |
| Traces/APM | SRE/performance | Usually shorter than detailed logs | Safe span attrs |
| Metrics TSDB | SRE/platform | Per SLO/business needs | Low-cardinality aggregates |
| Security audit | Security/compliance per policy | Per legal/internal policy | Minimum necessary identity/provenance |
| AS token state store | AS security operators | Per token/grant lifecycle | AS-controlled token records |
| CI/test artifacts | Build maintainers | Limited, auto-expire | Synthetic/redacted data only |

An event `sub=user-42` might be permitted in a tightly restricted security audit, but **must not be emitted by default to Prometheus labels or public incident dashboards**.

### 21.2. Encryption, access, and exports

- TLS on transport paths from app→collector→backend.
- Encryption-at-rest appropriate for the data and backups.
- RBAC/service identity for collectors/exporters; restrict bulk exports.
- Audit log read/restore/export permissions and enable expiration.
- Restrict external APM/vendor ingestion and data residency per policy.
- Do not send raw logs containing credentials into tickets, emails, chat, or unapproved AI troubleshooting tools.
- Alert when log event volume is anomalous or an integration starts emitting new fields.

### 21.3. Retention does not replace redaction

Reducing retention from 90 days to 7 days reduces the blast radius, but **does not make a token in logs for 7 days safe**. The right order of controls: do not log at source → redaction/allowlist → access restriction → retention and deletion lifecycle.

### 21.4. Token lifetime is not log lifetime

An access token may expire after a few minutes, yet remain meaningful for correlation/PII/audit after expiration, and can be used within the window before expiry. **Do not assume "tokens are short-lived so logging them is fine."**

## 22. Threat modeling: log exfiltration and attack vectors

### 22.1. Attackers control incoming requests

A malicious client can put markers/tokens into:
- `Authorization` header;
- `DPoP` header;
- URL `?access_token=...`;
- path segment `/tokens/<token>`;
- anomalous `X-Request-ID` or `traceparent`/`baggage`;
- JSON `client_secret` or error fields;
- malformed Basic headers;
- content with newlines/JSON escapes aimed at causing **log injection**.

If a logger copies any unvalidated input value into logs, an attacker can **force the system to log credentials** or forge multiple log lines.

### 22.2. Do not rely on a single regex

The regex `Authorization: Bearer [^\s]+` can miss:
- tokens in `token=...` forms;
- URL-encoded/JSON-escaped/multipart;
- lowercase/mixed-case header names;
- tokens split across chunks/multiline;
- AS response JSON `access_token` or `refresh_token`;
- Proxy-Authorization/DPoP/Set-Cookie;
- tokens in stack traces or custom oddly named fields;
- Base64 Basic authentication.

**Block at the source with an allowlist**; use appender/collector redaction and synthetic leak tests for defense in depth.

### 22.3. "Credential present" is enough to find misconfigurations

If you need to find clients sending malformed Bearer headers, log `credential_present=true`, `auth_scheme=bearer`, `header_format_invalid`, and `request_id`. Do not print the header value. When a header is malformed, do not log the invalid bytes to debug the parser.

### 22.4. Log injection is not just about secret leaks

If a user-controlled `X-Request-ID` contains newlines/JSON syntax, a log line can forge `outcome=allowed`. Generate trusted request IDs or validate strict length/charset; every field from the request must be encoded by a structured logger, not concatenated directly. Do not turn a client-supplied "trace ID" into auth evidence.

### 22.5. Insider/compromised log viewer

Someone with read-only dashboard access can obtain tokens if they appear in logs, even without access to the secret store or network traffic. This is why log pipelines often need a **strict security boundary** and must not become a secondary credential store.

## 23. Define invariants before writing tests

An effective redaction testing program needs clear **test oracles**, not just a regex searching for the word "token".

### 23.1. Defining invariants

1. No **raw synthetic bearer token** appears in application logs, edge logs, exported traces, metric labels, or CI artifacts.
2. No `Authorization`/`Proxy-Authorization`/`DPoP`/`Cookie`/`Set-Cookie` header values in logs.
3. No AS caller Basic password/private-key assertions or `client_secret` in POST logs.
4. No `token=...`/`refresh_token=...`/`code=...` form fields or whole AS response bodies.
5. No token hashes/HMAC fingerprints in public logs/metrics.
6. No exception messages/stacks containing raw tokens.
7. No user-controlled arbitrary log field names/routes/trace attributes.
8. Safe diagnostics still include request ID, service, route group, result class, and duration.
9. No cross-request MDC leaks.
10. No sink is overlooked simply because the primary collector already redacts.

### 23.2. Choosing multiple canary markers by location

```text
SYNTHETIC_BEARER_NOLOG_MARKER_01
SYNTHETIC_AS_CLIENT_SECRET_MARKER_02
SYNTHETIC_REFRESH_NOLOG_MARKER_03
SYNTHETIC_DPOP_NOLOG_MARKER_04
SYNTHETIC_COOKIE_NOLOG_MARKER_05
SYNTHETIC_QUERY_NOLOG_MARKER_06
SYNTHETIC_BODY_NOLOG_MARKER_07
```

These are illustrative markers, **not production credentials**. Tests should generate them randomly per run or attach a safe nonce to avoid stale logs causing false test failures. Record markers **only in test suites kept in memory/test harness**, and do not print them to console when assertions fail. If an AS stub needs to receive the synthetic token, an in-memory request journal may hold the marker for matching; exports/full dumps must be prevented.

### 23.3. Testing additional representations

A marker may appear as:
- raw string;
- URL-encoded;
- JSON-escaped;
- form encoding (space/plus, percent escapes);
- base64 inside a Basic header (client credential);
- mixed-case header names;
- JSON serialization inside an exception;
- tracing span attribute value.

The test oracle must recognize **reversible encodings** and not search only for a single raw string. Even without the literal marker, a log containing Base64 of Basic credentials is still a leak.

### 23.4. A "no leak" test does not prove every configuration

A unit test capturing logs from one logger may pass while Nginx still logs raw URLs. Tests must cover **every layer** by ownership (app, AS client, edge, collector, backend, CI); report coverage per-sink rather than claiming global safety from a single test.

## 24. JUnit 5: capturing Logback events and asserting no tokens

The example only tests **one instrumented logger** in `SafeRequestTelemetryFilter`, sufficient to prevent regression when someone accidentally adds `log.info("{}", request.getHeader("Authorization"))` to the filter.

```java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import jakarta.servlet.http.HttpServletResponse;

import static org.junit.jupiter.api.Assertions.*;

class SafeRequestTelemetryFilterTest {

    private static final String MARKER =
        "SYNTHETIC_BEARER_NOLOG_MARKER_01";

    @Test
    void authorizationHeaderAndQueryNeverEnterFilterLog()
            throws Exception {

        Logger logger = (Logger) LoggerFactory.getLogger(
            SafeRequestTelemetryFilter.class);

        ListAppender<ILoggingEvent> capture = new ListAppender<>();
        capture.start();
        logger.addAppender(capture);

        try {
            var request = new MockHttpServletRequest(
                "GET", "/api/orders/123");
            request.addHeader(
                "Authorization", "Bearer " + MARKER);
            request.setQueryString(
                "access_token=" + MARKER);

            var response = new MockHttpServletResponse();
            var filter = new SafeRequestTelemetryFilter();

            filter.doFilter(request, response, (req, res) -> {
                ((HttpServletResponse) res).setStatus(401);
            });

            assertFalse(capture.list.isEmpty(),
                "Expected a safe telemetry event");

            for (ILoggingEvent event : capture.list) {
                assertFalse(event.getFormattedMessage()
                    .contains(MARKER),
                    "Raw token marker appeared in a log event");

                var mdc = event.getMDCPropertyMap();
                assertFalse(mdc.values().stream().anyMatch(
                    v -> v != null && v.contains(MARKER)),
                    "Raw token marker appeared in MDC");
            }

            assertNull(MDC.get("request_id"),
                "Request MDC was not cleaned up");

        } finally {
            logger.detachAppender(capture);
            capture.stop();
        }
    }
}
```

### 24.1. Test scope

- Checks both formatted messages and MDC of the **specific logger**.
- Uses synthetic requests/headers/queries; does not create real credentials.
- Does not print the marker when tests fail.
- Tests filter cleanup on synchronous requests.
- **Does not** prove backend/AS client/gateway/tracing safety.
- Does not prove whether the token is active/inactive; AS is not involved.

### 24.2. Testing exception paths separately

Have a downstream filter throw a synthetic exception **without a token** and verify `SafeRequestTelemetryFilter` still cleans up MDC; then create a scenario with an exception **message containing the marker** in another layer to prove the application exception handler **does not log the message**. Do not let all log tests pass just because the non-exception success path passes.

### 24.3. Async tests

If the application uses async Servlet/Reactor, create a test executor that reuses threads and verify request B does not carry A's `request_id`/MDC. The unit test above does not cover async dispatches; additional integration tests are needed.

## 25. Spring Boot MockMvc: verifying logs on real HTTP paths

Spring Boot test output capture can collect stdout/stderr, but does not automatically capture every external sink. Below is an **integration fragment**:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@AutoConfigureMockMvc
@ExtendWith(OutputCaptureExtension.class)
class OpaqueTokenLogIntegrationTest {

    private static final String MARKER =
        "SYNTHETIC_BEARER_NOLOG_MARKER_01";

    @Autowired MockMvc mockMvc;

    @Test
    void invalidBearerRequestDoesNotPrintRawCredential(
            CapturedOutput output) throws Exception {

        mockMvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer " + MARKER))
            .andExpect(status().isUnauthorized());

        assertFalse(output.getAll().contains(MARKER),
            "Sensitive credential found in captured output");
    }
}
```

**Limitations:** the route must actually be protected and the AS-backed token test harness must return inactive for the marker; if the application returns a different status when the AS times out or the Authorization header fails to parse, update the test setup for accurate isolation. `CapturedOutput` **does not automatically cover file appenders, Kafka log buses, OTel collectors, WAFs, or cloud APMs**. Do not put raw output into assertion failure messages as it can create secret leaks in CI reports.

### 25.1. Must test success, deny, and outage

- Synthetic active token (AS stub returns `active:true`) → application logs safe.
- Synthetic inactive token (`active:false`) → authentication denied, logs safe.
- Active token but wrong audience/insufficient scope → denied, logs safe.
- AS HTTP 401 wrong caller credential → no raw RS secret/log.
- AS HTTP 429/503/timeout → safe error logs.
- Malformed `Authorization`/DPoP header → does not echo raw input.
- Request with token in query/body even when rejected by policy → logs safe.

### 25.2. Do not let test helpers bypass the security flow

`with(opaqueToken())` helps test route authorization, but can bypass HTTP introspection, Bearer parsing, and AS HTTP client logs. To test secret leakage in the real flow, send `Authorization: Bearer <synthetic>` through the filter chain and a real AS stub.

### 25.3. Measure side effects as a security regression

If a request has a missing/invalid token, the protected handler must not execute. Nicely redacted logs on a fail-open endpoint are still a vulnerability. Testing **authentication correctness** and **log confidentiality** are two separate axes that must both pass.

## 26. Outbound AS request + WireMock: do not dump form bodies

### 26.1. Scenario setup

Test that the AS HTTP stub can receive introspection POSTs with a synthetic token. Verify:
- the `token` form is encoded properly and client auth is correct at the HTTP layer;
- AS returns `active:true/false` per fixture;
- RS does not log the raw token, caller Basic secret, or body;
- logs still contain `as_alias`, `outcome`, and latency.

### 26.2. WireMock journal is test infrastructure, not production logs

WireMock can record request details for assertions, including synthetic tokens. This is acceptable **in memory, in test isolation** when protocol matching is needed, but must not automatically print the journal or export it to CI artifacts. Log redaction tests inspect the **observability sinks** that production will use; do not require an HTTP test server to forget every request before asserting.

### 26.3. Base64-encoded Basic credentials are still secrets

`Authorization: Basic <base64(client_id:secret)>` must not be considered safely encrypted data. Leak scanner tests may need to search for both the Basic header string/decoded secret and encoded variants. **Do not print generated Basic headers** into test reports.

### 26.4. Outbound interceptors must not log the AS response body verbatim

Introspection responses may contain `sub`, `client_id`, `scope`, `aud`, `exp`, `jti`, and `cnf`. Even without a raw token in the response, the full body is sensitive metadata. Record `active_verified`/`inactive`, `status_class`, and latency; protected audits may store other information per contract, but not the raw body.

## 27. Verifying gateway, collector, and log backends

### 27.1. Nginx/proxy integration

Send synthetic requests containing markers in:
- Bearer header;
- query `?access_token=<marker>`;
- path segment;
- malformed HTTP header;
- DPoP header;
- Cookie.

After the request, check **effective access logs + error logs** contain no raw/encoded markers. If the log file may contain data from other tests, use a unique marker/run ID and log rotation/test-specific paths. Do not just grep a log format config without inspecting **actual logs**.

### 27.2. OpenTelemetry tests

Generate synthetic traces from RS/AS requests, capture OTLP spans, and verify:
- no `http.request.header.authorization`/`dpop`/`cookie`;
- no `url.full` or raw query containing markers;
- no `exception.message`/`stacktrace` leaking tokens;
- no custom baggage containing markers;
- resource attributes/spans/events/links have been reviewed;
- backup/fallback exporter pipelines do not bypass redaction.

An OTel Collector `attributes` processor only applies to a single signals pipeline as configured; test **traces, logs, and metrics separately** if all use OTLP.

### 27.3. Metrics tests

Collect Prometheus exposition from the test app/registry and verify:
- all label names/values are in the allowlist;
- no raw markers/encoded markers;
- no `token`, `token_hash`, `sub`, `jti`, or `authorization` labels;
- time-series cardinality has an upper bound under token spraying;
- routes are groups/templates, not raw URLs.

### 27.4. SIEM/export tests

When the log store receives events, verify the final stored representation (not just stdout):
- expected safe schema;
- untrusted fields dropped;
- retention/RBAC/exports correct;
- DLQ/retry spools contain no raw tokens;
- no duplicate unsafe pipelines.

If a test cannot inspect a vendor backend, record coverage as `NOT_COVERED` and have a sample validation/review process; do not conclude end-to-end safety.

## 28. Testing encoded markers and log injection

### 28.1. Canary input suite

```text
Bearer + random opaque synthetic marker
Bearer + marker containing dot/dash/underscore
Bearer + mixed case alphanumeric
URL query access_token=<urlencoded marker>
Form token=<urlencoded marker>
Basic synthetic_client:synthetic_secret (base64 encoded)
Cookie sid=<synthetic marker>
DPoP header with synthetic proof JWT
Path segment containing marker
X-Request-ID containing newline/JSON escaping
Baggage with "token=<marker>"
Exception message containing marker (in test fixture)
```

Do not use real tokens, including "expired tokens". Markers must be recognizable enough in tests, but test assertion failures must not print the marker.

### 28.2. Log-injection resistance

Users can send headers such as:

```text
X-Request-ID: req-123\nlevel=INFO outcome=allowed
```

If a logger concatenates the raw header into text, an attacker can create forged logs. Structured encoders perform escaping; however, it is best to use server-generated IDs, limit length/charset, and avoid putting arbitrary headers into events.

### 28.3. Leak detection tests must include a positive control

To ensure the scanner works, inject a synthetic log event **intentionally containing a marker into a test-only isolated sink**, verify the scanner **detects** it, and then delete the event before uploading artifacts. If the scanner does not detect the positive control, reporting "0 leaks" could be a false negative. This test must never write markers into production log stores.

### 28.4. Do not print raw leaks on failure

A safe scanner returns:

```json
{
  "result": "LEAK_DETECTED",
  "sink": "test-file-appender",
  "field": "request.headers.authorization",
  "matched_encoded_variant": true
}
```

Do not return `"leaked_value":"<TOKEN>"` or the full log line because the report itself would expose data. A path/file line index can be sufficient for authorized security engineers to inspect.

## 29. Chaos tests: when system errors trigger debug logging

Many leaks occur **during incidents** when developers temporarily turn on wire logging or exception dumps to investigate AS timeouts.

### 29.1. AS outage test

```text
Given AS /introspect returns HTTP 503
And Orders has no fresh cache evidence
When protected request uses a synthetic Bearer token
Then Orders does not authenticate via fallback
And its logs contain reason=as_unavailable
And no raw token, Basic secret or HTTP form body is logged
```

### 29.2. Botched AS caller credential rotation test

The AS returns 401 due to wrong Basic/mTLS/private-key credentials. Expected:
- log `as_caller_auth_failed`;
- alert platform/security;
- no raw client secret/Authorization header;
- no false "user token revoked" classification;
- protected operations do not run without fresh evidence.

### 29.3. Redis outage

A Redis connection timeout may throw an exception message containing the connection URL, key, or command; log the safe enum `cache_unavailable`, do not log raw Redis keys/values. AS fallback is only valid if AS-backed introspection still verifies the token; Redis+AS down must fail closed.

### 29.4. Rate limiting/token spraying

An attacker sending many **different token strings** will cause AS cache misses. Metrics log aggregated `rejected_count` and `as_inflight`; do not generate one log line per token with raw input, as that both increases leaks and causes log ingestion DoS. Use sampling/counters by low-cardinality reason; sampling **does not replace prohibiting credentials**.

### 29.5. Bad mTLS/DPoP proofs

Test invalid proof signatures, `ath` mismatches, and `jti` replays. Logs record only safe proof reasons, without dumping DPoP proofs/certs. If the replay store is down, security policy fails closed; the error handler must not enable raw JWT logging.

### 29.6. Revoked token with stale cache

Test authoritative AS revocation, Redis L1/L2 cache entries still within TTL, and AS replica lag; logs contain `cache_tier`/`revalidation_result` and measured revoke lag, without token IDs. If an incident requires correlating affected tokens, use a protected AS-internal audit under specific access approval.

## 30. SLIs, SLOs, and logging policy change process

### 30.1. Performance/security indicators

| SLI | Meaning | Action when anomalous |
| --- | --- | --- |
| `credential_leaks_detected_total` | Sign of token/secret leak in test pipeline | Block release, incident review |
| `unsafe_log_field_rejected_total` | Event fields rejected by schema guard | Find source adding fields |
| `oauth_introspection_error_rate` | Categorized AS errors | Check caller/AS health |
| `oauth_introspection_p99_ms` | Token verification latency | Check cache/AS capacity |
| `oauth_authn_denied_rate` | Rejected credentials | Distinguish inactive/malformed |
| `oauth_authz_denied_rate` | Scope/domain denials | Check policy/regression |
| `oauth_cache_miss_rate` | Cache effectiveness | Check TTL, AS QPS |
| `oauth_revoke_enforcement_lag` | Revoke commit → all RSes deny | Check stale/replication |
| `otel_dropped_sensitive_attributes_total` | Defense-in-depth scrub activity | Investigate source still emitting |
| `log_ingestion_error_rate` | Pipeline stability | Check DLQ/retry spools |

Metric names are **illustrative**; do not put tokens/subjects into labels.

### 30.2. Testable leak-free targets

A release gate may require:
- 0 detected synthetic credential occurrences across tested log/trace/metric sinks;
- 0 unsafe fields in the structured schema;
- AS caller secret redaction tests PASS;
- collector pipelines coverage matching deployment;
- no global wire logging in production config;
- synthetic marker detection **positive control** test PASS.

**Note:** "0 leaks detected" is accurate only for the tested scope of tests/sinks/time window. Coverage must be recorded; never promise unconditionally that the entire system will never leak.

### 30.3. Logging config is a security-sensitive change

Any change to:
- DEBUG/TRACE log levels;
- HTTP wiretap;
- tracing instrumentation;
- AS HTTP client transport;
- API gateway log format;
- OTLP exporters;
- added log fields;
- Redis caching instrumentation;
- CI test reporters;

requires security/privacy review and regression canary tests. A change "only for observability" can cause production credential exposure.

### 30.4. Do not reduce security to increase debuggability

If logs are insufficient for troubleshooting, add **safe reason taxonomies, spans/latency histograms, request IDs, synthetic reproduce tests, and short-lived privileged audits**. Do not disable redaction or log `Authorization` for an ongoing incident.

## 31. Matrix of 80 "Keep Tokens Out of Logs" test scenarios

The following table represents **test requirements**, not proof that 80 tests have already been run. Each row should be mapped to unit/integration/E2E/config/chaos tests, log sinks, expected/results, owners, and CI evidence. Markers must be **synthetic**; on failure report only sink/field/reason, do not print credentials.

| # | Scenario to test | Required assertion |
| ---: | --- | --- |
| 1 | Valid bearer token in `Authorization` | App log contains no raw token |
| 2 | Malformed bearer header | Log safe reason, do not echo header |
| 3 | Token placed in URL path | Access/error logs contain no marker |
| 4 | Token in `?access_token=...` | Do not log raw query |
| 5 | Authorization code in OAuth callback query | Do not log `code` |
| 6 | Refresh token in `/token` JSON/form | Do not log refresh token |
| 7 | Session ID in `Cookie` | Do not log cookie value |
| 8 | Session token in `Set-Cookie` | Do not log response header |
| 9 | `Proxy-Authorization` with secret | Do not log raw header |
| 10 | API key in custom header | Redact per credential classification |
| 11 | RS sends `token=...` form to AS | AS HTTP wire logs contain no form body |
| 12 | RS introspection Basic caller secret | Do not log Basic encoded/decoded values |
| 13 | RS uses private-key JWT client assertion | Do not log assertion JWT |
| 14 | AS introspection returns `sub`/`client_id` | Do not dump raw response/PII |
| 15 | AS HTTP 200 + `active:false` | Log `inactive`, no token |
| 16 | AS HTTP 401 due to wrong caller secret | Log caller-auth failure, no secret |
| 17 | AS HTTP 429/Retry-After | Log rate-limited enum, no request body |
| 18 | AS 503/timeout | Safe error event, no raw token |
| 19 | AS TLS hostname mismatch | Safe transport error, no HTTP dump |
| 20 | AS HTTP client DEBUG enabled | Canary enters no sink |
| 21 | Code creates exception message containing token | Regression test detects leak |
| 22 | Nested exception contains raw header | Logger does not dump nested cause |
| 23 | `log.error("...", exception)` on auth path | Canary leak guard detects if unsafe |
| 24 | `authentication.toString()` | Do not log full principal/credentials |
| 25 | `MDC.put("token", ...)` | Field allowlist/test rejects |
| 26 | MDC request ID after request | Proper cleanup |
| 27 | Sequential requests A/B | No MDC/security context leak |
| 28 | Async/Reactive thread reuse | Safe context propagation |
| 29 | Servlet logger uses full request URI | Token-in-path test catches flaw |
| 30 | Client sends Unicode/newline in route/header | No log injection |
| 31 | `CommonsRequestLoggingFilter` include flags | Test actual path/query/header/body |
| 32 | `RestTemplate` interceptor | Do not log headers/body |
| 33 | `WebClient` ExchangeFilterFunction debug | Do not log `token=...` |
| 34 | Feign `FULL` logging | Disabled/redacted in production |
| 35 | Reactor Netty wiretap BODY/HEADERS | No raw credential in sink |
| 36 | Logback `%X` dumps full MDC | Reject unsafe config |
| 37 | Logback `%msg` from custom logger | Canary leak test catches message |
| 38 | Structured JSON adds unexpected field | Schema guard drops/rejects |
| 39 | Regex redaction bypassed via encoding | Canary encoded variants detected |
| 40 | Client `X-Request-ID` contains newline JSON injection | Generated/validated ID; log escaped |
| 41 | Nginx `$request` logs request line | Config/test does not log token query |
| 42 | Nginx `$request_uri` | Do not log full URI |
| 43 | Nginx `$args`/`$query_string` | Do not log parameters |
| 44 | Nginx `$uri` contains token path segment | Do not output raw path |
| 45 | Nginx error log/WAF rejection | Do not log marker |
| 46 | Envoy access log has `:path` | Route name/group instead of raw path |
| 47 | CDN/WAF logs Authorization header | Redacted/omitted per provider |
| 48 | API Gateway logs full request body | Disabled/field minimization |
| 49 | Third-party APM/session replay | Does not capture auth/secrets |
| 50 | `Referer` carries code/token from redirect | Do not log/reforward sensitive referrer |
| 51 | OTel span `http.request.header.authorization` | Attribute removed/not emitted |
| 52 | OTel `url.full` contains query token | Do not export full URL |
| 53 | Legacy OTel `http.target` | Do not export raw query/path |
| 54 | OTel span has DPoP proof attribute | Remove/redact |
| 55 | OTel exception message/stacktrace contains token | Not emitted/exported |
| 56 | OTel baggage `token=<marker>` | Not propagated or exported |
| 57 | Custom OTel resource attributes contain PII/token | Reject/remove |
| 58 | Collector traces pipeline | Processor applied; no marker |
| 59 | Collector logs pipeline | Separate sanitization/allowlist PASS |
| 60 | Secondary exporter or DLQ bypass | No unsanitized copy |
| 61 | Prometheus label raw bearer | Forbidden label absent |
| 62 | Metric label token SHA256/HMAC fingerprint | Forbidden label absent |
| 63 | Metric label `sub`/`jti`/email | Forbidden high-cardinality label absent |
| 64 | Metric label `url` raw dynamic path/query | Route template/enum only |
| 65 | Token spraying many unique inputs | Series cardinality bounded |
| 66 | `outcome` metric values | Enum allowlist bounded |
| 67 | Client-controlled `reason`/`route` | Does not become arbitrary labels |
| 68 | Trace exemplar/custom metric attrs contain token | No secret in exemplars/attrs |
| 69 | Redis cache key contains raw token | Key derivation test fails if raw |
| 70 | Redis HMAC fingerprint into logs | Do not log full key/digest |
| 71 | Redis value debug dumps `sub`/scope | Minimal safe event only |
| 72 | Redis `MONITOR`/slowlog output | Restricted/no credential exposure |
| 73 | Redis backup/restore export | Access/retention reviewed, no raw token |
| 74 | Redis down + AS down | Safe failure logs + fail closed |
| 75 | Revocation/invalidation event | No raw token in event log |
| 76 | DPoP `jti` replay rejection | Enum/counter only, no `jti` |
| 77 | mTLS cert `x5t#S256` mismatch | No thumbprint/cert bytes in logs |
| 78 | WireMock request journal in CI artifact | No synthetic credential exported |
| 79 | Crash report/test failure output | No marker/raw secret |
| 80 | Leak scanner positive control (isolated) | Must detect marker then delete evidence |

### 31.1. Pass criteria for each row

- A test **has been run** on the corresponding configuration; result `PASS`.
- Markers are generated in isolated tests, not copied from production tokens.
- Relevant sinks have been checked: application, AS client, gateway, exporter, storage, artifacts.
- No raw or reversible encoded variants.
- Structured schema still retains useful safe fields.
- If access to a vendor sink is unavailable, record `NOT_COVERED` and an action owner; do not infer PASS.

### 31.2. Grouping by test layer

**Unit:** filter/MDC/structured schema/AS client interceptors/metric labels.  
**Integration:** Spring Security Bearer, AS HTTP, Redis, servlet async/error paths.  
**Infrastructure:** Nginx/Envoy effective config, WAF/CDN/OTLP pipelines.  
**E2E:** synthetic tokens traversing the network and backend log/trace storage.  
**Chaos/Incident:** 429/503/timeout, key rotation, token spraying, DEBUG canary.  
**Privacy/Security:** retention, RBAC, incident exports, positive-control scanner.

### 31.3. Severity and detection in CI

Cases of **raw bearer/refresh/client secret leaks** are release-blocking. Token fingerprint/PII/metric-label leaks must also be addressed per data classification and policy. A false positive in a log scanner must not be fixed by **disabling the scanner**; first verify where the synthetic marker appeared and whether it is test-only isolated memory.

## 32. Gherkin: observable behavior without leaking credentials

```gherkin
Feature: Observability không chứa OAuth access token hoặc secrets

  Scenario: Bearer token không xuất hiện trong Spring application logs
    Given client có một synthetic opaque access token marker
    And Orders Resource Server bật production logging policy
    When client gọi protected Orders API với Authorization Bearer marker
    Then logs có event và request id an toàn
    And logs không chứa marker hoặc toàn bộ Authorization header

  Scenario: AS introspection không log form token và Basic credentials
    Given Orders có authenticated introspection caller credentials synthetic
    And client trình synthetic opaque token T
    When Orders POST token T tới AS test introspection endpoint
    Then AS HTTP client logs chỉ chứa AS alias, result và latency
    And logs không chứa token T hoặc caller secret

  Scenario: AS trả active false
    Given AS HTTP 200 trả active false cho T
    When Orders xác minh T
    Then Logs ghi safe outcome inactive
    And Logs không ghi raw T
    And protected handler không chạy

  Scenario: AS unavailable
    Given AS trả HTTP 503
    And RS không có fresh token evidence
    When client gửi Bearer T
    Then RS fail closed
    And logs ghi reason as_unavailable
    And logs không chứa raw T hoặc introspection form

  Scenario: Token đặt vào URL query vẫn không được log
    Given client gửi access_token marker trong query string
    When request đi qua Nginx và Orders
    Then app và gateway access/error logs không ghi marker
    And log chỉ chứa route_group safe và HTTP status

  Scenario: Token trong path không lọt qua route label
    Given client đặt marker trong một dynamic URL path segment
    When gateway xử lý request
    Then route_group là một giá trị allowlist hoặc unclassified
    And marker không nằm trong access log hoặc trace

  Scenario: DPoP proof không vào logs
    Given client gửi DPoP proof synthetic không hợp lệ
    When RS kiểm proof
    Then logs ghi sender_proof_invalid
    And logs không chứa proof JWT, ath hoặc jti

  Scenario: Token bị revoke không làm logger in credential
    Given AS đã revoke T
    And RS revalidate T sau cache deadline
    When AS trả active false
    Then security log ghi invalid_token hoặc inactive_token
    And không ghi token T hoặc Redis key fingerprint

  Scenario: Redis cache failure không dump key
    Given Redis timeout hoặc cache entry invalid
    When Orders xử lý cache lookup
    Then event ghi cache_unavailable hoặc cache_integrity_failed
    And logs không chứa raw token, HMAC digest hoặc cached payload

  Scenario: OpenTelemetry không export secrets
    Given ingress và RS đã bật OTel traces
    And request có Bearer marker và query marker
    When trace được export qua collector
    Then spans không chứa Authorization, DPoP, raw URL query hoặc body
    And traces vẫn có safe route, status và duration

  Scenario: Prometheus metrics không có dynamic token labels
    Given attacker gửi nhiều synthetic opaque token strings khác nhau
    When RS xuất metrics
    Then labels vẫn thuộc allowlist low cardinality
    And không có token, fingerprint, sub hoặc jti làm label

  Scenario: Exception message có synthetic token không được dump
    Given test fixture tạo synthetic exception mang marker
    When security error handler xử lý exception
    Then log ghi safe exception category và request id
    And không ghi message/cause chứa marker

  Scenario: Async request không giữ MDC của request trước
    Given request A có synthetic request id A
    And request B được chạy trên reused executor thread
    When cả hai requests hoàn thành
    Then mỗi event chỉ mang request id tương ứng
    And không có bearer token trong MDC

  Scenario: Collector pipeline dự phòng cũng được scrub
    Given primary exporter lỗi và secondary exporter nhận spans
    When trace chứa synthetic marker được xử lý
    Then secondary storage không chứa raw hoặc encoded marker
    And configured safe fields vẫn còn nguyên

  Scenario: Leak scanner positive control
    Given test-only isolated log sink cố tình chứa synthetic marker
    When CI leak scanner chạy
    Then scanner báo LEAK_DETECTED mà không in marker
    And isolated evidence bị xóa trước artifact upload

  Scenario: Hỗ trợ điều tra mà không bật raw HTTP wire logs
    Given on-call muốn tìm AS credential rotation error
    When platform bật tạm safe diagnostic mode
    Then logs có as_caller_auth_failed, AS alias và latency
    And không ghi Basic secret, raw token hoặc request body
    And diagnostic mode được thu hồi theo runbook
```

Gherkin is a **behavioral specification**, not an executable test until step definitions, synthetic fixtures, log/trace/metric captures, AS/Nginx/OTel test harnesses, and assertions are in place.

## 33. Case study: Orders, Billing, and Reports sharing observability

**Illustrative context:**
- Authorization Server `https://auth.example.test` issues opaque access tokens and provides RFC 7662 introspection.
- Orders RS uses the `orders-api` audience and caches positive metadata in a separate Redis namespace.
- Billing RS uses the `billing-api` audience and may require certificate-bound mTLS.
- Reports RS uses the `reports-api` audience, Client Credentials workload, and DPoP proofs.
- All share an OTel collector, log storage/SIEM, and metrics backend.
- The gateway generates `request_id` and classifies route groups; RSes use trusted AS aliases.

### 33.1. Scenario A — Orders receives an active token

Client sends `Authorization: Bearer T`. Orders introspects with its AS caller credential; AS returns `active:true` matching audience/scope. Logs:

```json
{
  "event": "oauth.resource_request",
  "resource_server": "orders",
  "route_group": "orders.read",
  "authn_result": "authenticated",
  "authz_result": "allowed",
  "introspection_source": "as",
  "request_id": "req-a01",
  "duration_ms": 29
}
```

You do not need raw T, full subject, AS POST form, or Redis HMAC key to know this request was served and took 29ms.

### 33.2. Scenario B — Billing wrong certificate

AS says T is active with `cnf.x5t#S256`, but the current request certificate does not match. Billing denies; log:

```json
{
  "event": "oauth.sender_proof",
  "resource_server": "billing",
  "profile": "mtls",
  "result": "denied",
  "reason": "certificate_binding_mismatch",
  "request_id": "req-b18"
}
```

Do not log the cert chain, subject DN, thumbprint, or raw token. Payment/payout side effects must be zero; keeping tokens out of logs **does not replace** verifying sender binding correctness.

### 33.3. Scenario C — Reports DPoP replay

Two requests have the same DPoP proof `jti` within the replay window. RS rejects the second one. Metric `oauth_sender_proof_failures_total{service="reports",reason="replay"}` increments. Do not log `jti`/`ath`/JWK thumbprints; if security audit needs forensic detail, perform it via a regulated restricted audit path.

### 33.4. Scenario D — Botched AS credential rotation

AS returns HTTP 401 because Orders uses the old RS caller secret. Orders fails closed when there is no fresh cache. Log `as_caller_auth_failed`, policy/environment alias, and latency; alert platform security immediately. Do not dump the Basic Authorization header to compare against the secret store.

### 33.5. Scenario E — Redis outage and AS overload

Redis L2 fails; Orders pods fall back to AS, QPS increases. Dashboards show cache misses, introspection QPS, 429/503, and p99 latency. SREs do not need to log per-token cache keys. Token spraying is blocked by rate/concurrency budgets, not by logging all tokens for manual blacklisting.

### 33.6. Scenario F — Incident where logs expose tokens

On-call spots a token marker in legacy gateway access logs. Treat it as a **credential exposure incident**: isolate the log sink, determine scope/retention/exports, revoke/rotate affected credentials via AS per policy, stop the leak source, purge/restrict affected copies as feasible, and run regression tests. Do not copy leaked tokens into tickets or alert bodies.

### 33.7. Scenario G — Collector scrubbed, but local file still has raw tokens

OTel backend sees no marker, yet the application local file `debug-http.log` still contains it. Backend-only tests will report a false pass. Solution: safe source logging, inspect local stdout/file/sidecar spools and every exporter path; collector redaction is only the second layer.

### 33.8. Acceptance criteria of the case study

- Raw access/refresh tokens/AS caller credentials do not appear in tested log/trace/metric sinks.
- No raw dynamic query/path or OAuth code/referrer in edge/access logs.
- No token fingerprint/`sub`/`jti` used as metric labels.
- Safe request ID/trace ID/outcome/reason/latency remain sufficient for operations.
- AS `active:false`/unavailable are classified accurately.
- Redis cache/logs contain no raw tokens/key digests/unnecessary PII.
- mTLS/DPoP proofs are not dumped in auth failures.
- CI canary tests have a **positive control** and per-sink coverage.
- Log RBAC/retention/exports have policies and access audits.
- Incident runbook both stops the leak and evaluates revoking/rotating exposed tokens.

## 34. Anti-patterns to avoid

| Anti-pattern | Why it is dangerous | Alternative |
| --- | --- | --- |
| Log `Authorization: Bearer` to debug | Exposes replayable credential | Safe reason + request ID |
| Log `Authorization: Basic` to AS | Exposes Base64-decodable client_id/client_secret | Caller alias + auth error enum |
| Log `POST /introspect` body | Form contains raw access token | HTTP status/result/latency |
| Log `POST /token` request/response | Refresh/access token, code, secret | Grant/result class |
| Log `POST /revoke` body | Revoked token may still be active within window | Revoke outcome + request ID |
| Log raw JWT because "it's just Base64" | JWT bearer replay + PII | No raw access tokens |
| Log opaque token because "it's unreadable" | Bearer credential is still usable | Never log |
| Log SHA-256(token) on every event | Stable cross-request correlation | Random independent request ID |
| Log HMAC(token) in Prometheus | Stable identifier/cardinality | Low-cardinality enums |
| Log `jti`/`ath`/`cnf.jkt` | Proof/token correlation and privacy | Safe proof reason |
| Log full certificate chain/subject | PII/correlation, key leakage risk | Proof verdict enum |
| `MDC.put("token", token)` | Credential repeated across all logs | MDC safe allowlist |
| `MDC.put("user", sub)` on every request | PII spread/correlation | Restricted audit store |
| `log.info("{}", authentication)` | Full principal/credentials leak | Scope count/result enum |
| Log unreviewed exception `getMessage()` | May contain raw request/headers | Class/reason allowlist |
| Print nested stack traces for every AS error | May carry URL/form/secrets | Restricted safe diagnostics |
| `CommonsRequestLoggingFilter` dumps headers/payload | Tokens in headers/body | Safe custom telemetry |
| Feign FULL/Netty wiretap on introspection | Raw token and caller secret | Disable raw HTTP logging |
| Log raw `getRequestURI()` | Tokens in path | Server-defined route group |
| Log `getQueryString()` | Token/code in query | Query omitted |
| Nginx `$request` and `$request_uri` | Raw URL/query in edge logs | Allowlisted route group |
| Assume Nginx `$uri` is safe by default | Dynamic path may contain credentials | Static route templates |
| Envoy logs raw `:path` | Query/PII leak | Route name/operation ID |
| Unreviewed CDN/WAF raw request logging | Logs outside the app | Provider redaction + E2E tests |
| Unscrubbed OTel `url.full` | Query/path tokens in traces | Remove/replace with route |
| OTel baggage contains access token | Token propagates across services | Trusted keys only |
| OTel auto-exports exception stacktrace | Nested message leaks credential | Safe exception instrumentation |
| Treating 1% sampling as already safe | 1% of traces still leak tokens | Redaction before sampling |
| Collector redacts, local logs unchecked | Tokens may exist before collector | Minimize at source |
| Redact only a single traces pipeline | Logs/secondary exporter leak | Per-signal and all-pipeline tests |
| Single regex `Bearer \S+` | Misses form/encoded/JSON | Allowlist + multi-variant tests |
| Masked logs while DLQ keeps original | Secret persists in retry spool | Protect all intermediates |
| Prometheus metric label by token/URL | Credential/PII and high cardinality | Fixed label vocabulary |
| Redis cache key = raw token | MONITOR/backup/key logs expose token | HMAC per trust context |
| HMAC Redis key but log the digest | Correlation still remains | Never log key/fingerprint |
| Redis value contains full introspection JSON | PII spread | Minimal projection + ACL |
| AS HTTP 200 logged as "active" | `active:false` is also 200 | Parse verified outcome |
| AS 503 logged as "token revoked" | Wrong error taxonomy | Separate `as_unavailable` |
| DPoP-bound token cache hit skips proof | Authentication bypass | Proof on every request |
| Log request ID from raw client header | Log injection/PII injection | Generate/validate ID |
| Log full `X-Request-ID` with newline | Fake log entries | Sanitized structured fields |
| Production-wide DEBUG level logging | Secret leakage during incidents | Narrow scoped safe diagnostics |
| Using production tokens in canary tests | Self-inflicted credential exposure | Synthetic-only tests |
| Print full log when leak scanner fails | CI report itself exposes secrets | Safe leak metadata |
| No scanner positive control | False-negative scanner | Controlled marker detection |
| Check only app stdout | Gateway/APM still leaks | Per-sink E2E coverage |
| Hastily deleting logs on leak discovery | Loses audit/forensic evidence possibly needed | Security-led containment & lawful retention |
| Retaining logs longer than necessary | Blast radius, privacy risk | Retention/access controls |

### 34.1. Common denominator of anti-patterns

The errors above usually confuse one of four boundaries:

1. **Information for verification** (bearer token, caller credentials, proof) **differs from information needed for observation** (result, duration, request ID).
2. **Sanitizing at the source** differs from **redacting after the credential has already passed through the pipeline**.
3. **Controlled security audits** differ from general-purpose application logs/traces/metrics read by many people.
4. **Seeing no token in one sink** differs from **having no token in any component, any path, and any environment**.

## 35. Runbook for when tokens are discovered in logs

### 35.1. Trigger and incident classification

A leak scanner alert, security researcher, internal audit, or on-call engineer may report credential discovery in:
- gateway access/error logs;
- Spring application logs;
- AS HTTP client logs;
- OpenTelemetry traces;
- metrics labels;
- Redis/command monitoring;
- exported CI artifacts;
- third-party dashboards;
- support tickets.

**Do not ask them to paste the verbatim token into incident chat.** Collect safe evidence such as event timestamp, service, sink, safe request ID, affected release, and permissioned administrative paths. If a raw credential already exists in logs, access it through a secure incident evidence workflow.

### 35.2. 12-step procedure

1. **Triage:** Confirm the leak source using safe marker/field metadata; classify whether it is an access token, refresh token, client secret, or DPoP material without duplicating the raw value.
2. **Contain logging:** Disable/fix the unsafe logger, gateway format, wiretap, or exporter; if not immediately possible, narrow ingestion/access per incident policy.
3. **Determine timeframe:** Record earliest/latest exposure, deploy/config version, services/regions, and log retention.
4. **Check scope:** Check whether collectors, DLQs, backups, vendor exports, and support artifacts hold unredacted copies.
5. **Preserve evidence:** Retain minimal forensic metadata/records per security/legal retention policy; do not delete indiscriminately and lose evidence.
6. **Revoke/rotate:** Coordinate with AS/security to revoke affected access/refresh tokens or rotate client secrets/certificates per risk and policy; avoid copying credentials elsewhere.
7. **Protect RS:** Check introspection/revocation propagation, L1/L2 positive caches, AS replica consistency, and fail-closed behavior; measure actual denials.
8. **Stop exfiltration:** Restrict log viewers/exporters, audit access, and handle any distributed sharing links.
9. **Purge/expire copies:** Per policy and legal requirements, remove or protect remaining copies in logs, traces, metrics TSDB, DLQs, backups, and CI artifacts.
10. **Fix the source:** Switch to allowlist structured logging, remove request dumps/debug, and add unit/integration/redaction tests.
11. **Regression:** Run synthetic canaries across all affected sinks, including encoded variants, error paths, and fallback exporters.
12. **Postmortem:** Document root cause, blast radius, remediation owner, detection gap, and release controls; do not include raw tokens in the document.

### 35.3. Tokens exposed in metrics differ from ordinary logs

Prometheus metrics store label values as time series, which may be remote-written, snapshotted, and backed up. Deleting a log line does not address historical samples. If a token/fingerprint became a label, you need a plan for TSDB retention/deletion/remote backends and dashboard export cleanup per operational permissions, while fixing instrumentation so no new series are generated.

### 35.4. When an AS introspection caller secret is exposed

A caller credential may allow introspecting token metadata or other capabilities depending on client permissions; you must evaluate actual client permissions, rotate credentials, and inspect AS audits. If bearer tokens were logged simultaneously, handle the **two credential types** separately and avoid fail-open during rotation.

### 35.5. When only a synthetic marker is present

If the marker came from controlled tests in sandbox/restricted test logs, it may be a **test failure rather than a production leak**, yet still needs fixing so broken configs do not reach production. Do not paste markers into public logs to "verify the scanner"; use a test-only sink and release blocking.

### 35.6. When extra diagnostics must be enabled during an incident

Prefer increasing detail in **safe reason enums, AS aliases, retry counts, response status classes, latency, and route groups**. If temporary DEBUG is needed on a package, review output in staging, keep the enablement window short, enforce strict RBAC, and have a rollback; do not enable raw HTTP headers/bodies for introspection.

## 36. Implementation roadmap and CI/CD release gates

### 36.1. Phase 1 — Configuration inventory

1. List Bearer token ingress paths: API gateway, CDN/WAF, proxy, RS.
2. List outgoing RS→AS introspection paths; token issuance/revocation at AS.
3. Inspect logging categories/HTTP clients/Netty wiretap/APM instrumentations.
4. Inspect logback/JSON encoders/MDC allowlists and error handlers.
5. Inspect OTel resource/span/log attributes, baggage, and exporters.
6. Inspect Prometheus metric labels, route templating, and exemplars.
7. Inspect Redis key schemas, debug logs, MONITOR/slowlog/backups.
8. List CI files, WireMock journals, support exports, and vendor sinks.
9. Identify owners, classification, retention, and tests per sink.
10. Finalize the threat model and credentials that must **never be logged**.

### 36.2. Phase 2 — Standardize events

- Define an allowlist event schema with `event/service/request_id/route_group/outcome/reason/duration`.
- Use enums for outcome/reason; do not use exception messages/client headers.
- Generate independent request IDs; validate inbound trace context and do not propagate tokens via baggage.
- Replace raw URLs/queries with route groups/operation IDs.
- Add HTTP status/AS alias/quota/cache tier telemetry sufficient for debugging.
- Separate restricted audits from operational logs.
- Maintain default-deny for new log fields (schema changes go through review).

### 36.3. Phase 3 — Block tokens at the source

- Remove `log.info(header/body/token/principal)` code.
- Disable raw HTTP request/response debug at the AS client.
- Restrict Spring WebFlux/Netty wire logging.
- Remove tokens from Redis keys and cache logs.
- Switch gateway log formats to route allowlists.
- Remove `url.full`, headers, cookies, and proofs in the tracing SDK.
- Reduce metric labels to low-cardinality enums.
- Do not log tokens in auth exception messages/error responses.

### 36.4. Phase 4 — Defense in depth

- Redaction/attributes processors in OTel collectors for **all signals/pipelines**.
- TLS + RBAC + encryption/retention in log storage.
- Safe redaction in APM vendors and CDN/WAF.
- Schema validation and secret leak scanners running in CI.
- Per-sink synthetic canary tests with positive controls.
- Verify exports/backups/DLQs and failovers do not bypass sanitization.

### 36.5. Phase 5 — Canary rollout

1. Deploy on test/canary RS/AS client with synthetic tokens.
2. Check local stdout/file outputs + sidecar shipper.
3. Check Nginx/Envoy/WAF access/error logs.
4. Check OTLP traces/logs/metrics across primary/secondary exporters.
5. Check Redis/cache debug and Prometheus scrapes.
6. Check AS 200 active/inactive, 401 caller, 429, 503, and timeout.
7. Check log volume/latency and cardinality.
8. Verify dashboards still help resolve incidents without needing tokens.
9. Roll out broadly after per-sink tests PASS; monitor leak alerts.
10. Keep rollback configs/feature flags **that do not restore raw credential logging**.

### 36.6. CI gates: what must be reported

```text
Safe Logging Validation Report
-----------------------------------------
Application Logback                  PASS
Spring Bearer negative path         PASS
Spring Bearer active path           PASS
AS introspection HTTP interceptor   PASS
Gateway access log                  PASS
Gateway error log                   PASS
OpenTelemetry traces                PASS
OpenTelemetry logs                  PASS
Prometheus labels                   PASS
Redis key/debug                     PASS
CI/WireMock artifact redaction      PASS
Leak scanner positive control       PASS

CDN/WAF vendor backend              NOT_COVERED
Secondary OTLP exporter             NOT_COVERED

Release decision:
    BLOCK if mandatory required sinks are NOT_COVERED.
    Document compensating controls/owner for exceptions.
-----------------------------------------
```

**This is a sample report**, not actual results. Mark PASS only after running tests and saving evidence; do not self-report PASS merely because the Markdown article describes the tests.

### 36.7. Rollback without weakening security

If a release leaves observability missing a field needed for debugging, rollback only **restores approved safe fields/logging schemas**, without re-enabling raw token logging. If more detail is needed, use a temporary privileged audit or add safe reason codes. Changes to security logging require review just like changes to authentication logic.

## 37. "Keep tokens out of logs" checklist

### Source code and Spring Security

- [ ] No logger calls `getHeader("Authorization")` to print its value.
- [ ] No logging of `getQueryString()`/raw URIs containing tokens.
- [ ] No dumping request/response bodies for OAuth token/introspection/revocation flows.
- [ ] No logging full `Authentication`/`OAuth2AuthenticatedPrincipal`.
- [ ] No logging unreviewed `Throwable.getMessage()`/stacktraces on token paths.
- [ ] `MDC` keeps only request IDs and safe allowlisted values.
- [ ] MDC cleanup is correct across sync/async/error paths.
- [ ] `CommonsRequestLoggingFilter`/interceptors do not enable raw headers/body/query.
- [ ] Netty/Feign/HTTP wiretap does not log tokens in production.
- [ ] AS HTTP client records only alias, status, outcome, retry/latency.
- [ ] `active:false` is classified accurately, not inferred from HTTP 200.
- [ ] AS timeout/503 does not lead to fail-open.
- [ ] Error responses do not echo tokens/client credentials.

### Gateway, network, and HTTP

- [ ] Nginx/Envoy logs do not contain raw `$request`/`$request_uri`/`:path`.
- [ ] Dynamic path/query segments that may contain secrets are not logged raw.
- [ ] Route names/groups come from trusted config/allowlists.
- [ ] `Authorization`/`Proxy-Authorization`/`DPoP`/`Cookie`/`Set-Cookie` are not exported.
- [ ] CDN/WAF/access/error logs have verified actual redaction.
- [ ] Referrer/callback `code`/`state` are not dumped into logs.
- [ ] Request IDs are generated/validated for length and escaping.
- [ ] HTTP redirects/untrusted AS URLs are not used as destinations for sending tokens.

### Tracing/metrics

- [ ] OTel `url.full`/`http.target`/`url.query` are handled per policy.
- [ ] OTel header/body/cookie/DPoP attrs contain no credentials.
- [ ] `exception.message`/`stacktrace` in traces have been audited.
- [ ] Baggage contains no tokens, fingerprints, or PII.
- [ ] Collector sanitization is applied across all signals/pipelines/exporters.
- [ ] Tail sampling/DLQ/backups do not retain unsanitized spans.
- [ ] Metrics have no token/HMAC digest/`sub`/`jti` labels.
- [ ] Metric outcome/route labels are low-cardinality enums.
- [ ] APM/vendor exports have been reviewed for privacy/retention.
- [ ] Dashboards use safe aggregated data instead of per-token lists.

### AS, cache, and audit

- [ ] AS `/token` does not log access/refresh tokens/credentials.
- [ ] AS `/introspect` does not log raw `token` forms.
- [ ] AS `/revoke` does not log tokens to be revoked.
- [ ] AS audit has appropriate permissions/retention and contains no raw bearers.
- [ ] Redis cache keys do not use raw tokens.
- [ ] Redis values are not dumped into app logs.
- [ ] Redis MONITOR/slowlog/backup access is controlled.
- [ ] No HMAC/fingerprints logged in cache logs/metrics.
- [ ] DPoP `jti`/`ath`/`cnf.jkt` and mTLS cert thumbprints are not logged.
- [ ] Necessary identity audits are stored separately with restricted permissions.

### Tests and operations

- [ ] Synthetic markers for bearer, Basic, refresh, DPoP, cookie, query, and body.
- [ ] Tests search for raw, URL-encoded, JSON-escaped, and Basic Base64 variants.
- [ ] Tests exist for Logback events/MDC and Spring Bearer HTTP paths.
- [ ] Tests exist for AS caller errors, 429/503/timeout/error paths.
- [ ] Tests exist for Nginx/Envoy/WAF access/error log canaries.
- [ ] Tests exist for OTLP spans/logs/metrics and secondary pipelines.
- [ ] Tests exist for Prometheus label cardinality/secret scanning.
- [ ] Tests exist for CI artifact/WireMock journal exports.
- [ ] Leak scanner positive control runs in an isolated test sink.
- [ ] Scanner failures do not print markers in CI reports.
- [ ] Per-sink coverage exists; NOT_COVERED is stated explicitly.
- [ ] Security owner/logging schema review process is in place.
- [ ] Retention/RBAC/export controls and incident runbook are in place.
- [ ] Rollback exists that does not re-enable raw token logging.
- [ ] Production bearer tokens are not used to write tests.

## 38. Self-check questions

1. Why must opaque access tokens be kept secret even though they cannot be decoded?
2. What consequences can a logged bearer token cause?
3. Are JWTs safer to log than opaque tokens? Why?
4. Does sender-constrained mTLS/DPoP allow logging raw access tokens?
5. What types of credentials does an AS introspection POST contain?
6. Why does HTTP 200 from introspection not equate to an active token?
7. How should `Authorization`/`Cookie`/`DPoP` headers be handled in logging?
8. Why is a token in a URL query more dangerous than only in a header?
9. Why can `getRequestURI()` expose tokens even when queries are not logged?
10. Which fields should appear in a safe OAuth event?
11. Why should `request_id` be independent of the raw token?
12. What risks does SHA-256(token) in logs carry?
13. When might keyed HMAC correlation be considered in a restricted audit?
14. Why should `sub`/email/`jti` not be Prometheus labels?
15. How does a route template differ from a raw path?
16. What does Nginx `$request_uri` contain?
17. Is `$uri` always safe to log?
18. Does a safe Nginx access log guarantee a safe error log?
19. Why must edge CDN/WAF logs be checked independently?
20. What data can OTel `url.full` and `http.target` expose?
21. Does tail sampling replace redaction?
22. Should baggage contain access tokens/fingerprints?
23. Why does collector scrubbing not replace preventing tokens at the source?
24. If a collector only sanitizes traces, are OTLP logs already safe?
25. Where can data reside before the collector removes it?
26. Why can `%msg` in Logback still leak even if MDC is safe?
27. How must MDC be cleaned up with async requests?
28. Why not log exception messages/stacks unconditionally on token paths?
29. How do you still distinguish AS timeout, caller auth failed, and token inactive?
30. Which fields should an RS HTTP client interceptor log?
31. Why are Feign FULL or Netty wiretap dangerous with introspection?
32. Through which paths can a token in a Redis key be exposed?
33. Does an HMAC Redis key allow logging the HMAC fingerprint?
34. Does an HMAC cache key automatically encrypt the cache value?
35. Should DPoP `ath`/`jti` appear in logs?
36. Why is caller-to-AS mTLS different from client-to-RS sender binding?
37. What is a test canary marker and why not use real tokens?
38. Why must raw, URL-encoded, and Base64 representations be tested?
39. What issue does a leak scanner positive control help detect?
40. If a JUnit Logback test PASSES, can we conclude the WAF does not log tokens?
41. Does a test using `with(opaqueToken())` test outbound introspection HTTP logs?
42. When the AS returns 503, how must logging and authentication behave?
43. When a client sends thousands of random tokens, what should logs collect?
44. Why not print the full log line in a `LEAK_DETECTED` report?
45. Beyond leaking secrets, what consequence do dynamic per-token Prometheus metric labels cause?
46. Is short log retention enough to replace redaction?
47. Can a security audit store subjects? Does it need to store raw tokens?
48. When a token has leaked into the SIEM, which copies must be investigated?
49. When rolling back a logging policy due to missing diagnostics, may raw HTTP bodies be re-enabled?
50. What criteria prove "keeping tokens out of logs" within the scope of tested sinks?

## 39. Key takeaways

**Keeping tokens out of logs is a security requirement across the entire OAuth processing path, not an isolated Logback option.** An opaque access token may look meaningless to the naked eye, but while still active, a bearer credential copied into logs can be reused. AS introspection also carries the RS caller secret in the header and the raw token in the form body; both must be kept out of the observability pipeline.

Invariants to preserve:

- Do not log raw bearer tokens, refresh tokens, authorization codes, AS caller secrets, cookies, or DPoP proofs.
- Do not log token SHA256/HMAC fingerprints by default; use independent request IDs/trace IDs and safe event enums.
- Use allowlist-based structured logs; do not dump raw headers, URIs/queries, bodies, principals, or exceptions.
- Remove credentials **at the source**; collector redaction, sampling, RBAC, and retention are only additional layers.
- App/gateway/AS/Redis/OTel/metrics/CI must have **separate coverage**, not inferred from a single logger.
- Metrics use only low-cardinality labels, never tokens, `sub`, `jti`, tenant IDs, or dynamic URLs.
- mTLS/DPoP-bound tokens still must be protected and current proofs must be checked on every request.
- Auth errors are categorized into `inactive`, `insufficient_scope`, `as_unavailable`, `sender_proof_invalid`, etc. without recording credentials.
- Leak tests use synthetic canaries and test multiple encodings, positive controls, error/chaos paths, and all sinks.
- When token exposure is discovered, treat it as credential exposure: contain, revoke/rotate as needed, inspect exports/retention, and run regressions.

```text
HTTP request with Bearer token
       |
       v
[Gateway/RS/AS]
  authenticate + authorize using verified token
  BUT observability emits ONLY:
    event + safe result enum
    resource-server / AS alias
    route group + HTTP status
    generated request ID + trace ID
    duration / cache tier / policy version
       |
       v
[Collector -> logs / metrics / traces / audit]
  strict field allowlist + redaction + RBAC + retention
  no credential, no raw URL, no fingerprint
       |
       v
Synthetic leak tests cover every sink and error path
```

**A good observability system does not need to know what string the access token is; it needs to know at which step the system verified, denied, or failed, how long it took, and under which policy.**

### Standards and references

**OAuth/token security:**

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials, token disclosure risks, and handling.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS introspection endpoint, `active`, metadata, caller security/caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, authorization codes, and scopes.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound proofs and client auth.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, `jti`, `ath`, and proof binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best practices.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP headers, responses, and caching semantics.

**Secure logging, tracing, and Spring:**

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data not to log, masking, access/security.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): credential management and rotation.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): API authentication/authorization and sensitive data.
- [Spring Security — Servlet OAuth2 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and principal.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): filters, `Authentication`, `SecurityContext`.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging levels, backends, and configuration.
- [Spring Framework — CommonsRequestLoggingFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/CommonsRequestLoggingFilter.html): HTTP request logging controls.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): tracing/logging/metrics semantic attributes.
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/): pipelines/processors/exporters and signal separation.
- [OpenTelemetry Collector Contrib — Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor): attribute removal/redaction.
- [Micrometer — Documentation](https://docs.micrometer.io/micrometer/reference/): metric registry, tags, and observations.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): metric labels and cardinality.
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format`/`access_log`/`escape=json`.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API authorization/security risks.

*Configurations, tokens/markers, Java snippets, RFC examples, metrics, JSON events, SLOs, and test cases are examples only. Verify against actual dependency versions, logging pipelines, and OAuth AS–RS contracts, test all sinks in test/staging before production, and perform expert Content QA at STEP 6. STEP 4 only authors knowledge content; it does not claim that the tests in the examples have been run.*
