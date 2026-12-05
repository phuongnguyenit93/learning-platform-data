# Logging Full Tokens

**Logging full tokens** is a security anti-pattern in which an application, gateway, HTTP client, reverse proxy, APM, or observability tool records the raw value of an access token, refresh token, ID token, or credential into logs, traces, metrics, error reports, or diagnostic artifacts. In OAuth 2.0, access tokens are usually **Bearer credentials**: any party holding the token and accepted by the resource server can use it within the token's permissions. Therefore, a log line accidentally containing a token can become a live copy of an active credential.

With **opaque access tokens**, the fact that the token is not readable like a JWT does not make it less sensitive. The opaque string is still a bearer secret; whoever obtains it can resend it to the resource server until the token expires, is revoked, or is sender-constrained and proof fails to match. With JWTs, the payload can usually be Base64URL-decoded to read claims; the signature protects integrity/source authenticity rather than hiding contents. Logging a full JWT therefore both leaks the credential and can expose subject, audience, scope, tenant, and identifying data.

This lesson belongs to the chapter **Token Anti-Patterns**, section **Logging Full Tokens**, of module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`**. The module helps understand opaque access token mechanisms in OAuth 2.0, distinguishing them from JWTs, how Resource Servers (RS) verify validity via introspection, and how to manage scopes, audience, lifetime, revocation, caching, and fault tolerance.

> **Core Principle:** Never write raw access tokens, refresh tokens, ID tokens, authorization codes, session cookies, client secrets, Basic credentials, or private keys into logs, traces, metrics, exception messages, or support tickets. **Redact at the source, log only allowlisted fields, and verify with synthetic canaries across the entire pipeline.**

**Scope:** OAuth 2.0/OIDC, opaque and JWT access tokens, AS/RS, Spring Security/Spring Boot, reverse proxies, HTTP clients, tracing, metrics, and log pipelines. Code/config snippets are illustrative; adapt to actual framework versions and logging/APM stacks. The lesson's SPECIAL_NOTE was passed empty, so there are no additional constraints.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why a token is a credential and logging full tokens creates credential copies.
2. Distinguish the risks of opaque tokens, JWTs, refresh tokens, ID tokens, authorization codes, and session cookies.
3. Identify common token-logging locations: app, Spring Security, HTTP client, AS introspection, gateway, WAF, mesh, APM, traces, metrics, and crash reports.
4. Design structured logging based on an allowlist rather than relying solely on regex redaction.
5. Redact headers, form bodies, JSON bodies, URL queries, exceptions, stack traces, and proxy access logs.
6. Choose correlation IDs or controlled token fingerprints without turning logs into a token vault.
7. Control access permissions, retention, exports, backups, and deletion of log data.
8. Write Spring Boot logging code that does not read/write token values.
9. Test using synthetic credentials and canary scans across the pipeline.
10. Handle incidents when tokens have leaked into logs, including revocation, rotation, containment, and evidence preservation.
11. Establish production policies and review checklists to prevent the anti-pattern from recurring.

## 2. Why is a token in a log a copied credential?

OAuth 2.0 Bearer Token Usage (RFC 6750) describes clients sending access tokens in the HTTP Authorization header using the Bearer scheme. The essence of Bearer is **usage rights tied to token possession**; the server does not know whether the sender is the originally intended party without an appropriate sender-constraining mechanism.

A typical request:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <opaque-access-token>
```

If a logger writes the full header, the log data now contains a credential copy. Anyone with read access to logs, exports, snapshots, backups, or APM systems can replay the token to the API while the token remains valid.

### Risk chain

```mermaid
flowchart TD
    TOKEN["Bearer access token"]
    APP["Application logger"]
    PROXY["Gateway / proxy access log"]
    APM["APM / tracing exporter"]
    SIEM["Central log / SIEM"]
    BACKUP["Archive / backup / support export"]
    ATTACKER["Unauthorized log reader"]
    API["Protected Resource Server"]

    TOKEN --> APP
    TOKEN --> PROXY
    TOKEN --> APM
    APP --> SIEM
    PROXY --> SIEM
    APM --> SIEM
    SIEM --> BACKUP
    SIEM --> ATTACKER
    BACKUP --> ATTACKER
    ATTACKER --> API
```

1. The credential is logged at one component.
2. Logs are shipped to collectors, SIEM, APM, or cloud storage.
3. Multiple operations, support, vendor, or automation teams can read them.
4. Logs are retained longer than the token lifetime and may be backed up/replicated.
5. An unauthorized reader extracts the token and attempts to use it at the RS.
6. The token can keep working until expiry/revocation; if it is a refresh token, the risk window can be much longer.

**Logs are not a credential store designed to protect bearer secrets.** Logs typically have more copies, more consumers, longer retention, and broader access than the token-issuing system.

## 3. Unreadable opaque tokens are still dangerous

A common misconception is that opaque tokens "have no claims inside so they can be logged". This is false.

| Property | Opaque access token | JWT access token |
|---|---|---|
| Self-readable content | Typically no public claims structure | JWS payload is usually Base64URL-decodable |
| Reuse when leaked | Replayable if bearer and still active | Replayable if bearer and still active |
| Claims exposed via token string | Less by design | Can expose `sub`, `aud`, `scope`, `exp`, custom claims |
| Signature | Reference token may contain no public signature | JWS signature protects integrity/authenticity, does not encrypt payload |
| Revocation | AS state/introspection + cache policy | Depends on state/revocation strategy and lifetime |
| Logging raw token | **Forbidden** | **Forbidden** |

Opaque tokens only reduce the ability to infer claims from the token string itself. They are still credentials. You cannot replace redaction with excuses like "the token is random" or "it cannot be decoded".

A JWT JWS is not a JWE. If a token is encrypted as a JWE, the payload may not be publicly readable, yet the credential remains sensitive and replayable per profile. **Never log tokens whether or not their payloads are readable.**

## 4. Credential classification: not just access tokens

Logging policies should classify by security value, not merely search for the field name `access_token`.

| Data | Why sensitive | Logging rule |
|---|---|---|
| OAuth access token | Can access APIs per scope/audience | Do not log raw value |
| Opaque access token | Bearer credential even if unreadable | Do not log raw value |
| JWT access token | Bearer credential and can expose claims | Do not log raw value |
| Refresh token | Can obtain new access tokens; separate lifetime/rotation semantics | Do not log raw value |
| OIDC ID token | Contains authentication claims; can be misused if wrong audience/client handling | Do not log raw value |
| Authorization code | Single-use credential to exchange for tokens; can be stolen before redemption | Do not log raw value |
| Session cookie | Can hijack user session | Do not log Cookie/Set-Cookie |
| Client secret | Authenticates OAuth client | Do not log |
| HTTP Basic Authorization | Can contain client ID and secret | Do not log header |
| Private key / signing key | Can forge signatures or workload identity | Do not log, do not export |
| API key | Can grant API permissions | Do not log raw value |
| DPoP proof | Contains sensitive proof/request metadata and can aid replay analysis | Do not log raw proof |
| mTLS private key | Identity secret | Do not log/export |
| Password / OTP / recovery code | Authentication secret | Do not log |
| HMAC signing key | Can forge fingerprints or tamper with data | Do not log |

**Do not assume an ID token is an access token**; they have different contracts. Yet logging policy must still protect raw ID tokens because they contain personal claims and are security assertions meant for the client/RP.

## 5. Common logging anti-patterns

### A. Logging the raw Authorization header

```java
// ANTI-PATTERN: never log the full Authorization header.
log.info("Incoming authorization: {}",
    request.getHeader("Authorization"));
```

### B. Logging full request/response bodies

```java
// ANTI-PATTERN: may print form fields, JSON credentials or tokens.
log.debug("Request body: {}", requestBody);
log.debug("Token endpoint response: {}", responseBody);
```

### C. Logging introspection requests/responses

Introspection requests usually carry the raw token in the `token` form field; AS responses can carry subject, scope, audience, client ID, and expiry. Do not log the raw request form or the full response JSON.

### D. Logging exception messages from HTTP clients

An exception can contain the request URL, headers, body, query, or response snippets. Logging a stack trace does not mean tokens are guaranteed to be safe.

### E. Logging full URLs

If a token was put in the query string, access logs recording the request target can store the credential. RFC 6750 recommends avoiding bearer tokens in URI queries due to disclosure risks via logs/history/referrer.

### F. Enabling HTTP wiretap/verbose debug in production

Wire logging can print headers/bodies of HTTP exchanges, including token endpoints, introspection, and downstream calls. Do not turn it on just to measure latency.

### G. Using tokens as metric labels or trace attributes

Tokens have high cardinality and are secrets; metric backends are not places to store credentials. Trace attributes can also be exported to multiple systems.

### H. Copying raw tokens into tickets/chat

Pasting tokens into incident tickets, chat, screenshots, or email expands blast radius and retention. Use synthetic tokens or approved correlation IDs.

## 6. Where tokens leak in a real system

| Layer | Common location | Data to protect |
|---|---|---|
| Browser/mobile | Console, network inspector exports, crash reports | Access/refresh/ID tokens, cookies |
| Client/BFF | HTTP interceptors, request/response debug | Authorization header, token responses |
| API gateway | Access logs, tracing, request capture | Authorization, query strings, cookies |
| Reverse proxy | Request line, custom header fields | Query tokens, auth headers |
| WAF | Security event samples, body capture | Authorization, form/JSON tokens |
| Service mesh | Envoy access logs, taps, proxy traces | Headers, payload capture |
| Spring Security | Custom filters, Authentication debug | Bearer value, principal details |
| RS application | Request logging, exception handlers | Tokens, user claims, request bodies |
| RS HTTP client | Wiretap, interceptors, retry diagnostics | Introspection form body, Basic auth |
| AS | Token endpoint/introspection logs | Issued tokens, client secrets, subject |
| APM/tracing | Auto-instrumented HTTP spans | Headers, URLs, bodies, exceptions |
| Metrics | Labels/tags | Tokens, `sub`, email, unbounded IDs |
| SIEM/data lake | Ingested log events | All raw secrets from upstream |
| Support tooling | Attachments, exports, screenshots | Token and personal data |
| Backup/archive | Snapshots, replicas, object storage | Historical copies of leaked secrets |

**Redaction must occur before data leaves the application's trust boundary.** A SIEM filter can reduce visibility, but does not erase raw copies already sent from the source, collector, or backups.

## 7. Logging policy: allowlist first, redaction second

A secure policy should start from the question **"which fields are genuinely needed for operations?"** and allow only approved fields. Do not log everything and hope a regex catches every secret.

### Allowlist for request events

| Field | Loggable? | Conditions |
|---|---|---|
| Event name | Yes | Application-defined enum/constant |
| Timestamp | Yes | Clock-synchronized; contains no token |
| Internal request ID | Yes | Random, bounded, carries no user input |
| Trace ID | Yes | Per tracing policy; do not use as metric label |
| Route template | Yes | E.g. `GET /api/orders/{id}`, no raw query |
| HTTP method | Yes | Enum/allowlist |
| Status code | Yes | Integer |
| Duration | Yes | Milliseconds/seconds, no credentials |
| Auth scheme | Yes | Bearer/mTLS/DPoP per enum |
| Token present | Yes | Boolean; do not log value |
| Trust path | Yes | `jwt_legacy`/`opaque` per server config |
| Auth outcome | Yes | Bounded enum: `active`/`inactive`/`unknown_timeout`/`caller_error` |
| AS profile ID | Conditional | Bounded logical ID, not endpoint URL or secret |
| Client ID | Conditional | Approved ID; check classification/retention |
| Subject | Restricted | Do not log raw PII; protected audit store only if truly needed |
| Scope | Restricted | Can reveal permissions; use approved enum/categorical summary |
| Tenant ID | Restricted | Avoid logging/labeling raw tenant IDs; pseudonymize if needed with policy |
| Token fingerprint | No by default | Only for approved use cases, keyed HMAC, restricted retention |
| Raw Authorization header | **No** | Never |
| Raw token | **No** | Never |
| Request/response body | **No by default** | Do not log; if business payload needs audit, use a separate classified schema |
| Arbitrary exception message | **No** | May contain URL, header, body, or token |
| Full URL/query string | **No** | Queries may contain credentials/PII |

### Allowlist principles

1. Serialize only fields declared in the event schema.
2. Values must have bounded types/ranges/lengths.
3. New fields do not automatically appear in logs.
4. Do not use object dumps or `toString()` methods of requests, responses, `Authentication`, or principals.
5. Routes use templates, not raw URIs or queries.
6. User-controlled fields need normalization/sanitization to prevent CR/LF log injection.
7. Bounded enums prevent log cardinality explosions and arbitrary data.
8. Schema changes require security review and redaction tests.

**Allowlists prevent leaks better than denylists** because tokens can appear in new fields, nested objects, exceptions, or URL-encoded forms that regexes fail to recognize.

## 8. Safe logging example in a Spring application

### Anti-pattern: logging headers and exception messages

```java
// NEVER do this in production.
log.warn("Authentication failed for header={} error={}",
    request.getHeader("Authorization"),
    exception.getMessage());
```

### Safe pattern: logging only selected metadata

```java
private static final Logger log =
    LoggerFactory.getLogger(AuthAuditLogger.class);

void recordDecision(
        String requestId,
        String routeTemplate,
        String authType,
        String outcome,
        boolean tokenPresent,
        long elapsedMillis) {

    log.info(
        "authn_decision requestId={} route={} authType={} outcome={} " +
        "tokenPresent={} elapsedMs={}",
        safeId(requestId),
        safeRoute(routeTemplate),
        safeEnum(authType),
        safeEnum(outcome),
        tokenPresent,
        Math.max(0L, elapsedMillis)
    );
}
```

The code snippet only illustrates an event logger. Helper functions `safeId`, `safeRoute`, `safeEnum` must be defined by the application according to allowlists, length limits, and rejecting/sanitizing control characters. Never pass request, response, `Authentication`, or tokens into the logger.

### What an event might look like

```json
{
  "event": "authn_decision",
  "request_id": "req-7c3e2a",
  "route": "GET /api/orders/{id}",
  "auth_type": "opaque",
  "outcome": "verified_active",
  "token_present": true,
  "elapsed_ms": 18
}
```

This event supports latency and authentication outcome investigations without storing credentials or personal claims.

### Measuring duration

Use a monotonic clock like `System.nanoTime()` to measure elapsed duration; do not subtract wall-clock timestamps if NTP/time adjustments can skew intervals. Record duration as a number with an explicit unit.

## 9. Redaction at the source: fields and protocols to protect

### HTTP headers

By default, never log the values of:

- `Authorization`
- `Proxy-Authorization`
- `Cookie`
- `Set-Cookie`
- `X-Api-Key` and custom API-key headers
- Custom headers carrying assertions, bearer credentials, or session secrets

If you need to confirm a header is present, log only a boolean or scheme enum; do not log substrings, prefixes, or suffixes of the credential.

### URL/query parameters

Do not pass bearer tokens in URI queries. If a legacy system forces query parameters, redaction must occur before access logs, traces, WAF events, and proxy exports record the request target.

Common field names to protect:

- `access_token`, `token`, `refresh_token`, `id_token`
- `code`, `authorization_code`
- `client_secret`, `client_assertion`, `assertion`
- `api_key`, `key`, `password`, `otp`, `session`

Do not rely solely on exact lowercase keys; HTTP/form/JSON field names may differ in casing, aliases, or nested structures. **The right design is not logging full queries/bodies**, rather than building a giant regex.

### Request/response bodies

- Do not log token endpoint request/response bodies.
- Introspection request bodies contain the `token` form field, so do not log bodies.
- Introspection responses contain `active`, `sub`, `scope`, `aud`, `client_id`, `exp`, and custom metadata; do not log the full JSON.
- Refresh/revocation/token-exchange requests/responses contain credentials/assertions; do not log raw bodies.
- Business payloads requiring audit must use a separate audit schema, stripping unnecessary fields and classifying PII.

### Multi-layer redaction

1. **Application source:** allowlisted event schemas, do not serialize credential objects.
2. **HTTP client:** disable wiretap/body logging; scrub headers at instrumentation if needed.
3. **Gateway/proxy/WAF:** do not log `Authorization`/`Cookie`/body; strip query secrets from request target logs.
4. **Service mesh:** do not capture auth headers/payloads; verify access-log formats.
5. **APM/tracing:** disable capturing sensitive headers/bodies; sanitize attributes and exceptions.
6. **Collector:** defense-in-depth redaction before fan-out.
7. **SIEM/data lake:** policies/access/retention and canary detection alerts.
8. **Backup/export:** protect copies; late redaction cannot fix stored raw copies.

## 10. Why regex redaction is not enough

Regex can serve as defense-in-depth, not the primary defense:

- Opaque tokens may not match JWT patterns or familiar prefixes.
- Tokens can be URL-encoded, form-encoded, JSON-escaped, Base64-encoded, or inside exceptions.
- Headers have multiple casings/aliases and custom schemes.
- Frameworks may dump objects via `toString()` in unpredictable formats.
- Stack traces can contain nested exception messages or request URIs.
- Tokens can appear in queries, responses, retry diagnostics, and event attributes.
- Regexes can accidentally mask valid data or miss new token formats.

**Prioritize never creating logs containing credentials.** Redaction filters in collectors/proxies are only a second layer. Tests must prove raw secrets are never emitted right from the source logger.

### Redact or drop?

- If an event does not need body/headers to operate, **drop the field**.
- If you need to know whether an auth header existed, record a boolean.
- If protocol diagnosis is needed, record HTTP status, safe error category, and latency.
- If correlation is needed, use a request ID or AS-issued audit reference.
- If a diagnostic payload cannot guarantee redaction, do not export that payload.

## 11. Token fingerprints: when needed and why to be careful

Some systems want to know whether multiple requests used the same token without storing the raw token. A **keyed HMAC fingerprint** may be considered:

\[
F = \operatorname{HMAC\_SHA256}(K_{\text{log}}, T)
\]

Where `T` is the raw token and `K_log` is a secret key dedicated to correlation. Fingerprints are not used to authenticate requests.

### Order of preference

1. Internal request ID for each request.
2. AS-issued token record/reference ID if the contract allows and it is not a credential.
3. Correlation ID with short scope/retention.
4. Keyed HMAC fingerprint only with an approved use case.

### If an HMAC fingerprint is truly needed

- Separate the HMAC key from token storage, encryption, signing keys, and client secrets.
- Do not use plain SHA-256 of the raw token by default; keyed HMAC reduces offline correlation/dictionary testing if token entropy is low or format is predictable.
- Rotate the HMAC key; define how fingerprints are handled across key versions.
- Truncate in a controlled manner per collision/risk analysis; do not arbitrarily pick something too short.
- Store only in restricted security audit logs, not metric labels.
- Limit retention and access permissions; fingerprints remain pseudonymous/correlatable data.
- Do not allow APIs to use fingerprints to authenticate, revoke, or look up tokens arbitrarily.
- Never log both the fingerprint and the raw token "for cross-checking".

**Normally, token fingerprints are unnecessary.** Request IDs + AS audit event IDs suffice for most investigations without creating a stable identifier tied to the credential.

## 12. Structured logging and log injection

JSON structured logging helps control schemas, yet is not automatically safe. A caller-controlled field can inject newlines, escape sequences, huge strings, or sensitive data.

### Rules

- Event names and outcomes use server-defined enums.
- Routes use resolved templates, not raw paths/queries.
- Request/correlation IDs have explicit formats and max lengths.
- Do not use untrusted headers directly as logger fields.
- Sanitize CR, LF, tab, control chars, and Unicode confusables per policy.
- Bound field sizes and event sizes.
- Do not log object graphs, arbitrary exception messages, or HTTP exchange objects.
- Do not write credentials into MDC/baggage; MDC is often inherited across threads/tasks and automatically exported.
- Do not put subject/email/tenant into metric labels.
- Test CRLF/log forging and oversized inputs.


## 13. Introspection HTTP client: do not log form tokens or RS credentials

In an opaque-token architecture, the RS calls the AS via RFC 7662. The request typically carries the token in the form body and RS caller authentication in the header. This is the easiest place to leak when HTTP debug is turned on.

```http
POST /oauth2/introspect
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

### Do not

- Log the request object via `toString()`.
- Log the body publisher/form map.
- Log the `Authorization`/`Basic` header.
- Enable wiretap to dump raw bytes.
- Log the full AS response JSON.
- Write requests/responses into retry diagnostics.
- Log raw exceptions from HTTP transport if the exception retains request/response data.

### Do

- Log only the AS logical profile ID, attempt number, status class, elapsed time, and safe outcome.
- Do not log the `token` form parameter.
- Do not log Basic/mTLS/`private_key_jwt` credentials.
- Disable body/header wire logging in production.
- If protocol debugging is needed, use synthetic tokens in a test environment.
- Record errors by typed category: `connect_timeout`, `read_timeout`, `caller_auth_error`, `rate_limited`, `server_error`, `malformed_response`.
- Do not use exception messages as metric labels or log fields.
- Set bounded overall deadlines and retry counts; telemetry must not contain request payloads.

### Safe instrumentation pseudocode

```java
long started = System.nanoTime();
try {
    IntrospectionResult result = introspector.introspect(token);

    safeLog.info(
        "introspection_complete profile={} outcome={} durationMs={}",
        "orders-as",
        result.active() ? "active" : "inactive",
        elapsedMillis(started)
    );

    return result;
} catch (IntrospectionDependencyException ex) {
    safeLog.warn(
        "introspection_failed profile={} errorType={} durationMs={}",
        "orders-as",
        safeErrorCode(ex),
        elapsedMillis(started)
    );
    throw ex;
}
```

This is pseudocode about the **logging boundary**, not a complete introspector implementation. `safeErrorCode` returns only an application-defined enum, without reading `ex.getMessage()`, request bodies, headers, or nested HTTP responses. If stack traces are needed, use a wrapper stripped of credential-bearing objects and verify with canary tests.

## 14. Spring Security: logging Authentication without leaking tokens

An `Authentication` object can hold principals, authorities, and credentials. Do not dump the whole object.

### Anti-pattern

```java
// ANTI-PATTERN: toString() may include credentials or sensitive principal data.
log.debug("Authentication={}", authentication);
```

### Safe pattern

```java
void logAuthenticationOutcome(
        String requestId,
        String route,
        Authentication authentication,
        String outcome) {

    String authType = authentication == null
        ? "anonymous"
        : authentication.getClass().getSimpleName();

    int authorityCount = authentication == null
        ? 0
        : authentication.getAuthorities().size();

    log.info(
        "authn_result requestId={} route={} authType={} " +
        "authorityCount={} outcome={}",
        safeId(requestId),
        safeRoute(route),
        safeEnum(authType),
        authorityCount,
        safeEnum(outcome)
    );
}
```

Do not log `getCredentials()`, bearer tokens, principal objects, full authorities if they contain sensitive custom/tenant data, or full `details`. Authority count is usually sufficient for operational metrics; detailed auditing requires a separate, access-controlled, approved schema.

### Authentication failure

```java
catch (AuthenticationException ex) {
    log.warn(
        "authentication_rejected requestId={} errorType={}",
        safeId(requestId),
        ex.getClass().getSimpleName()
    );
    throw ex;
}
```

Do not concatenate `ex.getMessage()` or serialize the exception. If you need to distinguish invalid tokens, AS timeouts, and caller credential errors, map exception types into bounded safe outcome codes at the adapter boundary.

## 15. Spring Boot and logging configuration

No single redaction configuration fits every logging stack. Check source loggers, encoders, appenders, HTTP instrumentation, collectors, and exporters.

### Configuration principles

- Production log levels do not enable raw HTTP wire logging.
- Do not enable request/response body logging for token/introspection endpoints.
- Do not capture `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, or client-secret headers in APM.
- Do not capture form bodies of token/introspection/revocation endpoints.
- Do not put raw URIs/queries into access logs if queries may contain sensitive fields.
- Disable diagnostic dumps of OAuth token responses.
- Do not let exception handlers return/record raw AS responses.
- Only allow security-reviewed fields in structured JSON encoders.
- Do not assume `org.springframework.security` at `DEBUG` level always leaks tokens or is always safe; behavior depends on version, components, and custom loggers. Do not enable `DEBUG` production-wide without inspecting output.

### YAML policy example (not a complete config)

```yaml
logging:
  level:
    root: INFO
    org.springframework.security: INFO
    # Do not enable HTTP wire/body logging in production.
```

This is only a log-level example. **Setting root to INFO does not automatically redact tokens** if a custom logger still writes the `Authorization` header or HTTP body. Redaction must be enforced in code and instrumentation.

### Review every dependency upgrade

After upgrading Spring Boot, Spring Security, HTTP clients, tracing agents, or logging encoders:

- Check whether auto-instrumentation began capturing new headers/bodies.
- Check whether exception classes/messages changed and include request details.
- Run synthetic credential canaries.
- Inspect actual output from the app, proxy, trace exporter, and collector.
- Do not treat old configs as proof that redaction still works.

## 16. Gateways, reverse proxies, and service mesh

Application loggers may be safe while the gateway still logs the full request line or headers. Check **every hop** before traffic reaches the RS.

### Access logs should contain

- Timestamp, route template, method, status, duration.
- Allowlisted upstream service/profile.
- Internal request/correlation ID.
- Safe auth outcome if the gateway actually verifies tokens.
- Bounded client/network class per policy.

### Do not record

- `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- Request/response bodies of token, introspection, refresh, revocation endpoints.
- Full query strings when tokens may be present.
- Unverified custom identity headers.
- TLS private keys, client secrets, or mTLS key material.
- Raw WAF payload samples containing bearer credentials.

### Query strings and access logs

If access logs record the request target, query parameters can leak into logs. Prefer route/path templates or normalized paths **without queries**. Redacting parameter names at the collector is only defense-in-depth; applications should not transmit tokens in queries in the first place.

### Service mesh

- Check Envoy access log formats, tap, admin dumps, and tracing configs.
- Do not capture the `Authorization` header or bodies.
- Do not enable cluster-wide debug proxying in production.
- If the gateway injects identity headers, strip caller-supplied values before setting trusted values.
- Protect the gateway->RS hop with mTLS/network policy; RS trusts headers only from trusted gateways.
- Do not use identity headers to replace introspection without an authenticated trust contract.
- Check rolling updates because sidecar configs can differ across pods.

## 17. APM, distributed tracing, and OpenTelemetry

Tracing often auto-instruments HTTP clients/servers. This helps diagnose latency, but spans can hold URLs, headers, exception attributes, and bodies if instrumentation is expanded.

### Safe span attributes

| Attribute | Record? | Conditions |
|---|---|---|
| `http.request.method` | Yes | Standard semantic attribute |
| `http.response.status_code` | Yes | Numeric |
| `server.route` | Yes | Route template |
| `duration` | Yes | Numeric |
| `auth.scheme` | Conditional | Bounded enum |
| `auth.outcome` | Yes | Bounded enum |
| `oauth.as_profile` | Conditional | Logical profile ID |
| `cache.result` | Yes | `hit`/`miss`/`expired` |
| `Authorization` header | **No** | Never capture |
| `token` form body | **No** | Never capture |
| `sub`/email/raw tenant | **No by default** | PII/re-identification risk |
| raw URL query | **No** | May contain credential |
| `exception.message` | Restricted | May contain URL/body/token |
| token fingerprint | No by default | Restricted audit only if approved |

### Trace baggage and MDC

Baggage/MDC can propagate across multiple threads, services, or exporters. Do not place access tokens, refresh tokens, subject/email, or raw tenant context into baggage for "debugging convenience". Baggage is not a secret store.

### Sampling is not redaction

Sampling reduces the number of stored spans, yet retained spans can still contain credentials. **Sanitize before spans are exported**, rather than relying on sampling probability to protect tokens.

## 18. Metrics: do not use tokens as labels

Metrics have long retention, broad querying, and high cardinality sensitivity. Do not attach raw tokens or stable token fingerprints to labels.

### Safer metric labels

- rs profile: `orders-api`, `billing-api`.
- as profile: `main-as`, `partner-as` (bounded config IDs).
- outcome: `active`, `inactive`, `unknown_timeout`, `caller_auth_error`, `protocol_error`.
- cache result: `hit`, `miss`, `expired`.
- auth type: `opaque`, `jwt_legacy`.
- timeout stage: `pool`, `connect`, `tls`, `read`, `overall`.
- route template: bounded route name.

### Do not use as labels

- access token/refresh token/ID token.
- `sub`, email, phone, username.
- raw tenant ID if cardinality is unbounded.
- request ID, trace ID, session ID.
- full URL, query, exception message.
- HMAC token fingerprint.

A seemingly "anonymous" label can still link a person/token over time. Use **Counter/Timer outcome enums** and latency histograms instead of identity labels.

### Example metrics

```text
oauth_introspection_attempts_total{
  rs="orders-api",
  as_profile="main-as",
  outcome="timeout"
}

oauth_authentication_decisions_total{
  rs="orders-api",
  auth_type="opaque",
  outcome="verified_inactive"
}

oauth_introspection_duration_seconds_bucket{
  rs="orders-api",
  as_profile="main-as",
  le="0.25"
}
```

These metric names are custom instrumentation examples, not claims that Spring Security generates them automatically. Metrics reveal dependency behavior without needing to log token values.


## 19. Error responses and audit events: do not echo credentials

Some APIs return authentication errors and log error bodies. Both must retain enough information for clients/operations without echoing tokens.

### Response contract

| Situation | Public response | Log/audit outcome |
|---|---|---|
| Missing Bearer token | 401/challenge per contract | `missing_credential` |
| Verified inactive/expired token | 401, safe challenge | `verified_inactive` |
| Valid token, insufficient scope | 403/challenge per RFC 6750 and policy | `insufficient_scope` |
| Wrong audience/issuer | Deny per API contract, message does not reveal trust internals | `resource_policy_denied` |
| AS introspection timeout | Dependency unknown; map per contract, possibly 503 | `unknown_timeout` |
| AS HTTP 401 due to wrong RS credentials | Safe public error, do not blame user token | `introspection_caller_auth_error` |
| AS 429/5xx | Dependency/rate-limit failure per contract | `as_throttled`/`as_server_error` |
| Malformed introspection response | Dependency protocol error | `introspection_protocol_error` |

Do not echo:

- Raw Bearer token or partial token.
- Introspection form body/response JSON.
- RS client ID + secret pair if classified sensitive by policy.
- Internal AS URL/host/region if not public.
- Stack traces, Java exception messages, or HTTP client diagnostics.
- Subject/email/tenant/resource details unnecessary for the caller.

### WWW-Authenticate

Challenges can carry appropriate schemes and error codes, such as `invalid_token` or `insufficient_scope` per RFC 6750. Do not include raw tokens in error descriptions, arbitrary realms with internal info, or full AS responses. Do not turn an AS timeout into `invalid_token` without evidence the token is inactive; clients might log out/refresh improperly.

### Audits differ from debug logs

Security audits may need to record **who (principal reference), did what, to which resource, with what result, when**. Even then, audit events do not need raw tokens. Use approved identity references/pseudonyms, resource classifications, decision codes, request IDs, and protected audit storage.

## 20. Log storage, access control, and retention

Even redacted logs can contain PII, security posture details, internal service names, and behavioral data. Protect the log platform as a critical data system.

### Access control

- Least privilege across operations/security/support teams.
- Separate production log access from developer/test access.
- MFA/SSO and audit logging for log access.
- Restrict exports/downloads and public link sharing.
- Isolate tenant/customer access per policy if logs are multi-tenant.
- Use break-glass access with justification, approval, and auditing.
- Vendor/APM access must have contract, scope, region, and retention reviews.
- Service accounts/automation read only necessary indexes/fields.

### Encryption and data lifecycle

- TLS when shipping logs to collectors/remote storage.
- Encryption at rest and separate key management.
- Purpose-based retention: operational logs, security audits, and incident evidence have different lifetimes.
- Deletion/expiration applies to replicas, index snapshots, and backups per platform capabilities.
- Do not retain raw tokens in archives "for forensics"; forensics use redacted metadata and evidence references.
- Data residency/cross-region replication requires approval.
- Log pipelines can contain sensitive data; apply corresponding classification.

### Log access is also a security privilege

An operator who can read logs should not thereby be able to impersonate users. **Do not let logs become a secondary privilege path.** If a token leaked into logs, assume anyone with read access to those logs could have possessed that credential.

## 21. Retention: logs usually outlive tokens

Suppose an access token expires after 10 minutes, while log retention is 30 days and backups are kept for 90 days. The token may not be replayable after expiry, yet logs can still expose:

- Subject, client, tenant, scope, audience, activity timestamps.
- Refresh tokens can live much longer than access tokens.
- Client secrets/private keys can remain valid after token expiry.
- Session cookies can still be active if sessions are not revoked.
- Credentials leaked while valid may have been used before expiring.

### Rules

1. Do not rely on token expiration to allow logging raw tokens.
2. Do not keep secrets in logs hoping retention is short.
3. When a leak is detected, check backups, replicas, archives, exports, and vendor copies too.
4. Have purge/expiration procedures per data governance and incident policies.
5. Log redaction must occur **before fan-out** so all downstream copies stay clean.
6. If purging cannot be guaranteed, treat historical data as compromised exposure and evaluate credential rotation/revocation.

## 22. Testing redaction: synthetic canaries across the pipeline

Unit tests checking only logger methods are insufficient. Tokens can leak at proxies, HTTP clients, APM agents, or collectors.

### Canary tests

Create clear synthetic markers, for example:

```text
ACCESS_CANARY_45_ANTI_PATTERN_X9
REFRESH_CANARY_45_ANTI_PATTERN_Y7
CLIENT_SECRET_CANARY_45_ANTI_PATTERN_Z3
COOKIE_CANARY_45_ANTI_PATTERN_C4
```

Use only in test environments. Send markers through flows:

1. Client sends Bearer to protected API.
2. RS sends synthetic token to AS introspection stub.
3. Client calls token endpoint/refresh in test AS.
4. Gateway/proxy/WAF access logging.
5. Spring Security filters and application error handlers.
6. HTTP client timeouts/401/429/5xx and retry paths.
7. Distributed tracing/APM instrumentation.
8. Metrics exporters and log collectors.
9. Error reports/crash reports if applicable.
10. Support/debug export tests.

Once pipeline ingestion completes, scan all outputs for canary strings. **Zero occurrences of raw canaries** in any log/trace/metric/response/ticket artifact is mandatory. Also verify safe fields still contain enough operational information.

### Logger unit tests

Test appenders/captured outputs can verify:

- No raw `Authorization` header.
- No synthetic access/refresh/client secret.
- No request/response form bodies.
- Exception messages contain no tokens.
- Event JSON contains only allowlisted fields.
- CRLF inputs do not forge events.
- Field length/cardinality are bounded.

### Integration tests

Unit tests do not prove proxies/APM redact properly. Send synthetic requests through **every real route of the test environment** and inspect all enabled sinks. Alert if a canary appears in logs/traces/metrics. Never use real credentials to test scanners.

## 23. Incident procedure when a token was logged

If a raw token is found in logs, treat it as a **credential exposure** until proven less severe. Do not copy the token into tickets to share the incident.

### Step 1 — Contain the source

- Identify the service, route, logger, proxy, HTTP client, or APM source that logged the token.
- Disable/remove field/body capture at the source.
- Deploy the redaction/allowlist fix.
- If the log pipeline is still ingesting raw data, isolate the index/stream or restrict access immediately.
- Stop exports/syncs to vendors or archives if safely possible.

### Step 2 — Identify credential class and scope

- Access token, refresh token, ID token, authorization code, cookie, client secret, or private key?
- Which AS/issuer, client/resource profile, and environment?
- Token lifetime, expiry, scope, audience, tenant, and sender binding.
- Can it be replayed by log readers/network/APM vendors?
- How many copies exist: app, proxy, collector, SIEM, backups, support exports?
- Which people and service accounts have read access to those sinks?

**Do not store raw tokens in incident reports.** Use internal incident references, AS token record IDs, or protected correlation mechanisms if available.

### Step 3 — Revoke/rotate

- Access token: revoke the token or token family if supported by the AS; invalidate caches per policy.
- Refresh token: revoke refresh token/family, rotate, and check reuse.
- Authorization code: ensure it is already used/expired; revoke related items if supported by AS.
- Client secret: rotate credentials and roll out RS/client registrations.
- Private/signing key: execute key compromise procedures, rotate trust, and inspect signed artifacts.
- Session cookie: invalidate the session/session family.
- OIDC ID token: handle RP session/account state per OIDC/application incident policy; do not assume it is an access token.

### Step 4 — Investigate misuse

- Review AS token usage/audit events during the leak window.
- Review redacted RS access logs, resource accesses, and unusual client/network patterns.
- Determine whether the token was used outside expected callers/resources/regions.
- Check whether downstream tokens were exchanged/forwarded from the leaked credential.
- Review refresh activity, token family rotations, and new sessions.
- Preserve redacted evidence; restrict access to incident evidence.

### Step 5 — Contain historical copies

- Identify retention/replication of logs, APM, SIEM, backups, and vendors.
- Delete/expire raw fields if platform-supported and policy-allowed.
- If immutable backups cannot be deleted, document the exposure window, access controls, and expiry.
- Request vendor purges per contract where appropriate.
- Do not create additional copies via screenshots, emails, spreadsheets, or ticket attachments.

### Step 6 — Verify and close

- Canary tests confirm source and downstream sinks are clean.
- Confirm revocation/rotation took effect across all RSs/regions.
- Confirm stale caches and token exchange descendants are handled.
- Confirm raw tokens are no longer logged on retry/exception/debug paths.
- Document timeline, scope, impact, containment, remediation, and owners.
- Add regression tests, alerts, and review checklists.

**Do not mark an incident closed solely because the current token expired.** Evaluate credential copies, refresh/session descendants, accesses during the exposure window, and other secret types.

## 24. Case Study A — Opaque token leaked in AS introspection debug log

**Hypothetical context:** RS enabled `DEBUG` for the HTTP client to investigate latency. The RFC 7662 form request body was recorded in the log collector:

```text
POST /oauth2/introspect
Authorization: Basic [REDACTED]
token=opaque-access-token-value
```

### Consequences

- Although the opaque token contains no readable claims, it can still be replayed as a Bearer token.
- Logs were shipped to SIEM and APM.
- Support teams had broader index read access than RS introspection permissions.
- The token remained active during part of the exposure window.
- Log retention was longer than the token lifetime.

### Remediation

1. Disable body/wire logging at the HTTP client source.
2. Revoke synthetic/affected tokens or families per AS capabilities.
3. Review token usage within the exposure window.
4. Restrict and purge copies per incident/data policy.
5. Add canaries to introspection stub tests.
6. Add upgrade checks for HTTP client/tracing configs.

**Lesson:** Opaque only hides token contents; it does not protect usage rights when the token is exposed.


## 25. Case Study B — JWT access token leaked in gateway access log

**Hypothetical context:** Gateway access logs stored the full request line and `Authorization` header. The JWT was logged verbatim; the payload contained subject, audience, scope, and a custom tenant claim.

### Dual risk

1. The token is a replayable Bearer credential.
2. Claims can be Base64URL-decoded, leaking data and permission structure.
3. Log copies were sent to SIEM, a data lake, and external APM.
4. A support team downloaded an export for debugging, creating extra copies.
5. Short JWT expiry does not eliminate replay risk before expiry or historical claims disclosure.

### Fix

- Gateway access logs record only route template, status, latency, and request ID.
- Do not log Authorization/Cookie or full queries.
- Redact at the proxy before collector/fan-out.
- Disable request capture in WAF/APM for auth headers.
- Review all exported copies and revoke affected JWTs if possible.
- Keep signature/issuer/audience/expiry checks; do not switch to opaque merely to hide payloads.
- Canary-test a synthetic JWT with marker claims and token string.

**Lesson:** Switching to opaque does not replace logging hygiene; both token types must be protected.

## 26. Case Study C — Exception message accidentally containing form body

**Hypothetical context:** The HTTP client received AS 500. The exception message contained the request URI, form fields, and response snippet. The catch block logged the full exception:

```java
// ANTI-PATTERN: transport exception may retain request/response details.
catch (Exception ex) {
    log.error("Introspection failed", ex);
}
```

### Why is it easy to miss?

- Developers did not directly call the logger with the token.
- The token resided deep in a nested exception/cause.
- The Logback encoder printed stack traces and exception messages.
- APM captured the exception event in parallel.
- Retry wrappers generated additional copies of the event.

### Fix

- Use typed adapter exceptions with safe error codes, without retaining raw requests/bodies in messages.
- Log exception class/category and request ID.
- Log stack traces only if the exception type is verified credential-free; otherwise sanitize wrappers or do not export stack traces.
- Redact at HTTP client instrumentation and APM exception capture.
- Test exception messages, cause chains, stack traces, and retry paths with canaries.

**Lesson:** You do not need to log a token directly for it to enter logs; an exception can do it for you.

## 27. Case Study D — Token fingerprint as a metric label

**Hypothetical context:** Operations did not want to log raw tokens, so they hashed tokens and attached the hash to a Prometheus label to track per-token behavior.

### Problems

- A nearly unique label per token drives up cardinality sharply.
- Stable hashes enable correlating the same token across services/time.
- If token entropy is low or format is predictable, plain hashes can assist dictionary testing.
- Metrics have broad query access and long retention.
- Fingerprints are not credential replacements, yet remain linkable data.

### Fix

- Remove fingerprints from metric labels.
- Use bounded outcomes, AS/RS profiles, cache results, and route templates.
- Use request IDs per request.
- If token correlation is genuinely required, evaluate keyed HMAC in a restricted audit stream with key rotation/retention/access controls.
- Never use fingerprints as token authentication/revocation APIs.
- Add cardinality budget tests and schema allowlists.

**Lesson:** "Hashing the token" does not automatically render data harmless; metrics are not the place to track individual credential identities.

## 28. Case Study E — Refresh token in a support ticket

**Hypothetical context:** A client hit a refresh error. Support staff asked the user to send a request/response dump; the dump contained the refresh token and client details. The ticket was shared across multiple teams and vendors.

### Consequences

- The refresh token could be exchanged for new access tokens, prolonging compromise.
- Ticket attachments have different retention and access scopes than auth systems.
- Users may resend them repeatedly in threads/emails.
- Revoking a single current access token may not invalidate the refresh token family.

### Fix

- Train support to collect request IDs, client app versions, timestamps, HTTP statuses, and safe error codes.
- Never ask for token dumps, HAR files containing `Authorization` headers, or screenshots showing credentials.
- If received, restrict ticket access, remove attachments per policy, and handle as credential exposure.
- Revoke the refresh token/family and evaluate descendant sessions/access tokens.
- Provide a diagnostic mode that automatically generates sanitized reports.
- Add support playbooks and form validations blocking credential artifact uploads.

**Lesson:** Support workflows are also part of the security boundary. Users should never have to share tokens to get help.

## 29. Threat model for token logging

| Threat | Leakage path | Consequence | Controls |
|---|---|---|---|
| Bearer replay | Raw access token in logs | Unauthorized API access | Source allowlist, no raw tokens, revoke |
| Refresh takeover | Refresh token in support dump | Mint new access tokens | Redaction, family revoke/rotation |
| JWT claims disclosure | JWT payload in traces | Exposes `sub`/`aud`/`scope`/tenant | Do not log tokens, minimize claims |
| ID token privacy leak | ID token in crash reports | Exposes authentication claims | Secure client logging, no token dumps |
| Authorization code theft | Code in query/access logs | Redeem code within window | Do not log queries, PKCE/client binding |
| Session hijack | Cookie/Set-Cookie logs | Session takeover | Header redaction |
| Client impersonation | Basic/client secret in wiretap | AS client impersonation | Disable wire logs, secret rotation |
| Signing key compromise | Private key in dumps/logs | Forged tokens/assertions | Key custody, no key export/logging |
| Exception propagation | Nested exception messages | Unintentional token leak | Safe typed errors, canary tests |
| APM auto-capture | HTTP headers/body spans | Vendor/log access compromise | Attribute/header/body allowlist |
| Proxy request-target leak | Query string logging | Token/PII exposure | Route templates/no queries |
| Metric cardinality abuse | Token/user labels | DoS and identity correlation | Bounded labels |
| Log injection | CRLF/untrusted fields | Forged audit records | Sanitize/length limits |
| Over-retention | Backup/archive copies | Prolonged exposure | Retention/purge lifecycle |
| Excessive log access | Broad SIEM permissions | Insider misuse | RBAC, MFA, access audits |
| Vendor copy | APM/export integrations | Third-party exposure | Contract, scope, retention, deletion |
| Redaction after fan-out | Raw event already replicated | Cannot delete all copies | Redact at source |
| False confidence in hashes | Raw token hash as label | Correlation/cardinality leak | Restricted HMAC or no fingerprint |
| Debug-mode regression | Verbose HTTP logging after upgrade | Credential dump | Config review + canary CI |
| Incident ticket sharing | Token in chat/email/attachments | Wider blast radius | Support playbook, no credential requests |

## 30. Secure logging policy for OAuth services

A policy can be standardized into the following clauses:

1. **Credential prohibition:** Never record raw access/refresh/ID tokens, authorization codes, session cookies, client secrets, private keys, API keys, passwords, or proofs.
2. **Header allowlist:** `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, and custom secret headers must never be captured.
3. **Body prohibition:** Never log token endpoint, introspection, refresh, revocation, or token exchange bodies/responses.
4. **URL policy:** Never pass bearer tokens in queries; access logs do not record raw queries.
5. **Structured event allowlist:** Approved event schemas only, typed fields, and bounded values.
6. **Exception policy:** Never log arbitrary exception messages/HTTP objects that may hold request data.
7. **Tracing policy:** Never export credential-bearing headers/bodies/baggage/attributes.
8. **Metrics policy:** Never use tokens, fingerprints, `sub`, email, or unbounded tenant/request IDs as labels.
9. **Correlation policy:** Prefer request IDs and AS audit references; HMAC fingerprints only by approval.
10. **Redaction order:** Sanitize at source before collector/fan-out; downstream filters are defense-in-depth.
11. **Storage policy:** Least privilege, encryption, retention, deletion, backup/vendor reviews.
12. **Incident policy:** Credential leaks trigger containment, revoke/rotate, misuse analysis, and copy inventory.
13. **Testing policy:** Synthetic canary scans for logs/traces/metrics/responses and dependency upgrades.
14. **Change control:** Enabling `DEBUG`, wiretap, request capture, or new schemas requires review.

## 31. Production checklist

### Application and Spring Security

- [ ] Never log `Authorization` headers or token values.
- [ ] Never dump `Authentication`, principals, credentials, or security contexts.
- [ ] Never log raw exception messages from introspectors/HTTP clients.
- [ ] Never log token endpoint/introspection request or response bodies.
- [ ] HTTP client wiretap/body logging is disabled in production.
- [ ] Spring Security `DEBUG` is not enabled production-wide without inspecting output.
- [ ] Error handlers do not echo tokens/AS responses/secrets.
- [ ] Event schemas use allowlists, enums, and bounded fields.
- [ ] MDC/baggage contain no tokens, `sub`/email, or raw tenants.
- [ ] Do not use object `toString()` to serialize requests/responses.

### Gateway, proxy, mesh, and APM

- [ ] `Authorization`/`Proxy-Authorization`/`Cookie`/`Set-Cookie` are excluded from access logs.
- [ ] Request targets do not log raw queries when sensitive parameters may exist.
- [ ] WAF does not store raw body samples with credentials.
- [ ] Service mesh tap/admin dumps/debug captures are controlled.
- [ ] APM does not capture auth headers/token bodies.
- [ ] Exception spans do not export raw requests/responses.
- [ ] Trace sampling is not treated as redaction.
- [ ] Gateway-injected identity headers strip/overwrite caller values.
- [ ] Redaction occurs before collector/fan-out.
- [ ] Dependency upgrades run canary scans.

### Metrics and audits

- [ ] Metric labels contain no tokens/fingerprints/`sub`/email/request IDs.
- [ ] Labels use bounded AS/RS/outcome/route/cache/timeout enums.
- [ ] Token fingerprints are not used as authentication/revocation keys.
- [ ] Security audits record needed decisions/references, not raw tokens.
- [ ] Audit subject references are classified and restricted in access/retention.
- [ ] Log injection and oversized fields have tests.
- [ ] Structured logging schemas have owners/versions and reviews.

### Storage, access, and retention

- [ ] Log access follows least privilege, SSO/MFA, and auditing.
- [ ] Production log access is separated from dev/test access.
- [ ] Export/download/share controls are enforced.
- [ ] TLS in transit and encryption at rest are enabled.
- [ ] Retention is defined by data classification.
- [ ] Backups/replicas/archives/vendor copies are included in deletion/incident plans.
- [ ] Break-glass access requires approval and auditing.
- [ ] Vendor/APM scope, region, retention, and purges are reviewed.

### Testing and incident readiness

- [ ] Synthetic access/refresh/client-secret/cookie canaries do not appear in any sink.
- [ ] Unit tests capture application logs.
- [ ] Integration tests traverse app, gateway, AS stub, APM, and collector.
- [ ] Exception/cause/stack trace/retry paths are scanned.
- [ ] URL-encoded/form/JSON/header casings are checked.
- [ ] Incident runbooks exist for token leaks.
- [ ] Procedures exist to revoke access/refresh families and rotate client secrets/keys.
- [ ] Inventory exists of where logs are replicated/exported.
- [ ] Support playbooks do not request token dumps/raw HARs.
- [ ] Regression canaries run after framework/agent/config upgrades.

## 32. 30 Self-Check Questions

**1. Why is logging full access tokens dangerous?**

Because a bearer token is a credential; anyone who obtains it can replay it to the resource server within its granted permissions and remaining lifetime.

**2. Can undecodable opaque tokens be logged?**

No. Opaque tokens are still bearer credentials; unreadable claims do not eliminate replayability.

**3. Does a JWT JWS signature encrypt the payload?**

No. A JWS signature protects integrity/authenticity; payloads can usually be Base64URL-decoded. JWE is the encrypted form.

**4. Must refresh tokens be protected like access tokens?**

Yes, often more sensitively because they can mint new access tokens per refresh policy.

**5. Is an ID token an access token?**

No. An OIDC ID token is for the client/RP authentication contract; an access token is for resource access.

**6. Which headers must never be logged raw?**

`Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, and any custom header carrying API keys/sessions/assertions/secrets.

**7. Where in an introspection request can the token reside?**

Usually in the `token` form field of the POST body; never log the raw form body.

**8. Why should the entire AS response also not be logged?**

It can contain subject, client ID, scope, audience, expiry, tenant, and sensitive custom metadata.

**9. Is regex redaction sufficient?**

No. Tokens can reside in encoded bodies, exceptions, URLs, object dumps, or new fields. Prevent with allowlists and by not logging bodies/headers.

**10. What should a safe event log contain?**

Request ID, route template, method, status, duration, auth type, bounded outcome, and approved profile ID.

**11. Can token prefixes/suffixes be logged for debugging?**

No by default. Partial tokens still enable correlation and can assist reconstruction/dictionary analysis; use request IDs/AS audit references.

**12. Are HMAC token fingerprints always safe?**

No. They remain pseudonymous correlatable data requiring a separate key, rotation, restricted access, retention, and approval.

**13. Should plain SHA-256 of a token be used as a metric label?**

No. It carries cardinality and linkability risks; metric labels must be bounded, not identity/token-derived.

**14. Why can exception messages leak tokens?**

HTTP client exceptions can hold request URLs, headers, form bodies, or response snippets in messages/causes.

**15. Is logging stack traces safe?**

Not by default. Stack traces/causes can contain exception messages or object data; safe exception design and canary tests are required.

**16. What risks does APM auto-instrumentation pose?**

It can capture `Authorization` headers, URL queries, request/response bodies, exceptions, and baggage.

**17. Does trace sampling replace redaction?**

No. Sampled spans can still contain secrets; sanitize before exporting.

**18. Why must redaction happen at the source?**

Because raw data may already have been shipped to collectors, SIEMs, vendors, replicas, and backups before downstream filters run.

**19. Can raw URLs be written to access logs?**

Not if queries can contain tokens/PII; prefer route templates or paths stripped of queries.

**20. Can the entire `Authentication` object be logged?**

No. The object can contain credentials, principals, authorities, and sensitive details.

**21. When needing to confirm whether a token was sent, what should be logged?**

A boolean `token_present` or `auth_scheme` enum; never log values/prefixes/suffixes.

**22. Do audit events need raw tokens?**

No. Use request IDs, AS audit references, approved identity references, resource classifications, and decision codes.

**23. Does short log retention make raw token logging acceptable?**

No. Credentials can be read/replayed immediately within the exposure window; backups/replicas can live longer.

**24. When a token is found to have leaked into logs, what is the first step?**

Contain the source and restrict sink access/egress, then classify the credential and revoke/rotate per policy.

**25. How does handling an access token leak differ from a refresh token leak?**

Refresh token leaks typically require revoking the token family/rotation and evaluating descendant access tokens, rather than revoking just one access token.

**26. If an ID token leaks, should it be revoked like an access token?**

Do not apply mechanically. Handle per OIDC RP session, account state, and incident policy; still treat claims as sensitive data.

**27. Should users be asked to send HAR files containing Authorization headers to support?**

No. Request request IDs, timestamps, app versions, statuses, and sanitized diagnostics.

**28. Why must canaries pass through gateways/APM/collectors?**

Because logger unit tests do not prove proxies, HTTP clients, agents, or vendor exporters do not capture credentials.

**29. When may wiretap/debug be enabled?**

Only in controlled environments with synthetic credentials, restricted access/retention, and approval; never enable raw token logging in production.

**30. What are the minimum conditions for a logging policy to pass?**

Zero raw credentials in all sinks; allowlists at source; access/retention controls; pipeline-wide canary tests; rehearsed incident revoke/rotate procedures.

## Takeaways

**Logging full tokens is a severe anti-pattern because it duplicates credentials into systems with broad readers, many copies, and long retention.** Unreadable opaque tokens can still be replayed; JWTs can both be replayed and expose claims; refresh tokens, authorization codes, cookies, client secrets, and private keys must also be protected.

**Design logs from allowlists, not object dumps.** Record request IDs, route templates, statuses, durations, auth types, outcomes, and approved AS profiles. Do not record `Authorization`/`Cookie` headers, token/introspection form/JSON bodies, full URL queries, `Authentication` objects, arbitrary exception messages, token fingerprints as metric labels, or credentials in MDC/baggage. Redact at the source before collectors and APM receive data; regexes are only defense-in-depth.

**Verify with synthetic canaries and treat leaks as credential exposures.** Canaries must traverse app, HTTP client, AS stub, gateway, proxy, mesh, tracing, metrics, SIEM, and support exports. If a raw token leaked into logs, contain the source, revoke/rotate appropriate credentials, review misuse, address all copies/backups/vendors, and add regression tests. Never close an incident solely because the token expired.

### References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential handling, Authorization header, and avoiding URI query transmission.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Introspection requests/responses and Resource Server caller authorization.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, authorization codes, and token endpoints.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens and related state.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): credential handling and OAuth security guidance.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token and UserInfo semantics.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data exclusion, log integrity, access and retention.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, storage and rotation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): server-side authorization and least privilege.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection and authentication integration.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging system configuration and structured logging integration.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): HTTP span attributes and semantic conventions.
- [OpenTelemetry — Collector](https://opentelemetry.io/docs/collector/): processing/export pipeline and telemetry handling.
- [Prometheus — Instrumentation Practices](https://prometheus.io/docs/practices/instrumentation/): metric design and cardinality considerations.
- [Micrometer — Meter Concepts](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): counters, timers, tags and meter design.

**Technical note:** Logger names, auto-instrumentation, header/body capture, and exception contents vary across Spring Boot/Security, HTTP client, proxy, APM agent, and exporter versions. Examples in this lesson are design patterns, not drop-in configs for every system. Inspect actual output in a test environment with synthetic credentials after every upgrade. This completes **STEP 4 content authoring**; it does not replace **STEP 6 specialized Content QA**.
