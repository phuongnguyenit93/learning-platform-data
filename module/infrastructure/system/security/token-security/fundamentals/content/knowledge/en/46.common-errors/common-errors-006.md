# Logging the Authorization Header

## 1. Why Must the Authorization Header Never Be Logged?

HTTP requests typically carry credentials in the `Authorization` header. For a Bearer access token, the value might look like:

```http
Authorization: Bearer eyJhbGciOiJSUzI1NiIsImtpZCI6ImtleS0xIn0.<claims>.<signature>
```

Anyone who obtains a Bearer token can use it within the scope and lifetime accepted by the Resource Server. If an application writes full headers into logs, centralized log aggregation, APM, traces, CI terminals, or support tickets can become stores of reusable credentials. An attacker does not need to break the JWT signature; they only need to grab a still-valid token and replay the request.

The risk does not apply only to `Bearer`. `Authorization: Basic ...` can contain a client ID and client secret or other authentication credentials. Some systems also use custom schemes or proxy authentication mechanisms. Therefore, the security rule is **never write the value of the Authorization header into logs**. Treat the entire header value as sensitive data, regardless of scheme or token format.

In the token security module, this error is directly tied to storing and protecting access tokens, refresh tokens, client credentials, and preventing token theft or replay. A token well protected in a database can still be exposed via another path if written to logs.

## 2. Places Where the Authorization Header Is Unintentionally Logged

This mistake often happens when enabling debug mode or logging full requests to troubleshoot integration issues. Every layer that can see the request must be reviewed, not just loggers inside controllers.

| Component | How the credential can be logged | Control |
| --- | --- | --- |
| Application filter/interceptor | Logging all headers or serializing the request object | Log only allowlisted metadata; never read/write the `Authorization` value. |
| API Gateway / reverse proxy | Custom access logs containing request headers | Omit sensitive headers from log formats; verify actual configuration. |
| HTTP client logging | Wire loggers recording request/response headers during debugging | Disable sensitive header/body logging or use tested redaction. |
| APM / distributed tracing | Agents automatically collecting HTTP headers or span attributes | Configure denylists/allowlists in agents and backends; verify trace exports. |
| Exception handler | Attaching request headers or request dumps to exceptions | Log only error codes, routes, and correlation IDs; never attach raw requests. |
| Audit/security events | Saving full request context for investigation | Store only decisions, credential types, and necessary event identifiers. |
| CI/CD and test reports | Printing requests when tests fail | Use fake credentials; filter outputs and artifacts; never dump headers. |
| Support bundles / diagnostic dumps | Collecting configuration and recent requests | Filter before export; restrict access permissions and retention. |

HTTP header names are case-insensitive. Filters must recognize `Authorization`, `authorization`, and equivalent casing variants. Also check multi-value headers, request wrappers, proxy headers, and other credential header names such as `Proxy-Authorization`.

## 3. Why Are Tokens in Logs Dangerous?

### 3.1. Bearer Tokens Can Be Replayed

A Bearer token is used simply by sending the token in a request. Whoever holds the token can replay it to the Resource Server before it expires or is revoked. A validly signed JWT does not prevent replay if the token is stolen; the signature only verifies the issuer and content integrity.

Example of unsafe logging:

```text
2026-11-23 INFO Incoming request headers={
  "Authorization": "Bearer eyJ...sensitive-token-value..."
}
```

Logs can be copied to many places: centralized logging systems, backups, dashboards, alert emails, search tools, and operator workstations. Deleting logs on the application host does not guarantee every copy has disappeared.

### 3.2. Basic Credentials Are Also Secrets

`Authorization: Basic ...` contains a Base64-encoded string of authentication credentials; Base64 is not secure encryption. If the header is logged, anyone reading the logs can decode it back to the original credential. Depending on the system, this credential could be a client secret or a username/password.

### 3.3. Logs Often Have Broader Access Than Token Systems

Support teams or developers may be granted read access to logs to troubleshoot errors without being authorized to call production APIs. When logs contain tokens, log read access inadvertently becomes permission to use tokens. Long log retention periods may also outlast access token lifetimes, increasing exposure if logs contain refresh tokens or long-lived credentials.

### 3.4. Late Redaction Does Not Erase Earlier Copies

If APM has already ingested the header before masking is applied in the backend, the token may already be stored in raw events or buffers. Redaction must happen as early as possible, before data leaves any process/proxy able to see the header. Inspect raw ingestion, exporters, queues, retry buffers, and backups.

## 4. Principles for Safe Log Design

Prefer an **allowlist**: only record fields explicitly determined to be safe. Logging all headers and trying to mask a few sensitive names easily misses new headers, aliases, different casings, or data inside bodies/queries.

Information that can typically be logged if internal policy permits:

- HTTP method and route template, e.g., `GET /v1/orders/{orderId}` instead of a URL containing sensitive data.
- Status code, latency, service name, environment, and region.
- Generated/controlled correlation ID or trace ID, never using the token as an ID.
- General authentication outcome such as `authenticated=true/false` or `auth_result=denied`.
- Scheme classification if genuinely needed, e.g., `auth_scheme=bearer`; never log the credential portion after the scheme.
- Standardized error codes such as `invalid_token`, `insufficient_scope`, or `authentication_failed`, avoiding arbitrary error messages that might include request data.

Do not log:

- Full or partial values of `Authorization` and `Proxy-Authorization`.
- Access tokens, refresh tokens, ID tokens, JWTs, opaque tokens, or authorization codes.
- Client secrets, passwords, private keys, client assertions, or service account credentials.
- Session cookies, session IDs, or headers reusable for authentication.
- Raw request/response bodies of the token endpoint containing `client_secret`, `refresh_token`, `code_verifier`, `assertion`, or tokens.
- Query strings if the application might receive `access_token` or authentication data in URLs.

Do not log tokens as prefixes/suffixes, such as the first or last 8 characters. Truncated token fragments can still aid correlation, guessing, or structure disclosure. If a special business requirement calls for token correlation, use a dedicated security-reviewed design; do not arbitrarily replace the token with an unkeyed SHA-256 hash because the hash can still become a stable tracking identifier. Usually an independent correlation ID suffices.

## 5. Safe Application Logging Examples

### 5.1. Log Metadata, Do Not Serialize Requests

Java/Spring example in the style of `OncePerRequestFilter`:

```java
@Component
public class RequestAuditFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(RequestAuditFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        long started = System.nanoTime();
        String route = safeRouteTemplate(request);
        String correlationId = validatedCorrelationId(request);

        try {
            filterChain.doFilter(request, response);
        } finally {
            long elapsedMs = (System.nanoTime() - started) / 1_000_000;
            log.info("http_request method={} route={} status={} duration_ms={} correlation_id={}",
                request.getMethod(), route, response.getStatus(),
                elapsedMs, correlationId);
        }
    }
}
```

This example never reads or logs `request.getHeader("Authorization")`. The helpers `safeRouteTemplate` and `validatedCorrelationId` must ensure raw URLs, query strings, or unfiltered client-controlled data are not written to logs. This is an illustrative example, not a complete security configuration for every application.

### 5.2. Safe Log Output Example

```text
2026-11-23 INFO http_request method=GET route=/v1/orders/{orderId} \
status=200 duration_ms=42 correlation_id=7f4c2a...
```

Logs still help locate slow or failing requests using route, status, duration, and correlation ID. Operators can trace authentication decisions via related safe events without viewing tokens.

### 5.3. If Knowing the Scheme Is Necessary

Log only the classified scheme parsed against an allowlist, and never log the remainder:

```java
String authScheme = "none";
String authorization = request.getHeader("Authorization");
if (authorization != null) {
    int separator = authorization.indexOf(' ');
    String candidate = separator > 0
        ? authorization.substring(0, separator)
        : "unknown";
    authScheme = switch (candidate.toLowerCase(Locale.ROOT)) {
        case "bearer" -> "bearer";
        case "basic" -> "basic";
        default -> "other";
    };
}
log.debug("authentication_attempt scheme={}", authScheme);
```

Never log the `authorization` variable, token substrings, Basic payloads, or exceptions containing the header. If the scheme is not operationally needed, omit reading the header entirely in logging code.

## 6. Redaction at Gateways, Proxies, and APM

Not every request passes only through application logging code. Gateways, reverse proxies, service meshes, HTTP clients, and APM agents can capture headers automatically. Configure and verify every layer.

### Configuration Checklist

1. Review access log formats, debug logs, and tracing instrumentation at ingress/gateway/proxy layers.
2. Exclude `Authorization`, `Proxy-Authorization`, `Cookie`, and credential headers from exported fields.
3. Disable capturing request/response bodies at the token endpoint, or capture only fields filtered against a safe schema.
4. Configure APM agents not to collect sensitive headers; if using a redaction list, verify casing and aliases.
5. Filter data before sending it to collectors/backends, not just in dashboard UIs.
6. Check log buffers, retry queues, crash dumps, support bundles, and CI artifacts.
7. When upgrading agent/proxy versions, re-run tests to confirm default capture behavior has not changed.

Redaction is an additional defense layer. If the platform supports it, avoid collecting sensitive headers in the first place. When redacting, replace the entire value with a fixed placeholder such as `[REDACTED]`; do not preserve credential prefixes/suffixes.

Example result after redaction if a system is required to log header names for debugging:

```text
request_headers={
  "accept": "application/json",
  "authorization": "[REDACTED]",
  "content-type": "application/json"
}
```

Better still, do not log the full header map; log only specific safe headers needed for the use case.

## 7. Other Credential Fields That Must Also Be Protected

Masking only `Authorization` is insufficient if the system can transmit tokens or secrets elsewhere. Review the entire OAuth/OIDC flow:

| Location | Sensitive Data | Control |
| --- | --- | --- |
| Token endpoint request body | `client_secret`, `refresh_token`, `code`, `code_verifier`, `client_assertion` | Never log raw form bodies; redact per schema before export. |
| Token endpoint response body | `access_token`, `refresh_token`, `id_token` | Never log response bodies; `Cache-Control: no-store` does not replace log hygiene. |
| URL query | `access_token` (if permitted by legacy systems), authorization codes, session data | Do not put bearer tokens in URIs; strip sensitive queries from access logs. |
| Cookies | Session cookies, refresh/session handles | Never log cookie values; apply proper cookie flags. |
| WebSocket/subprotocol or custom headers | Protocol-specific credentials | Identify and classify as credentials; do not rely solely on the name `Authorization`. |
| Exception/validation errors | Raw inputs or request dumps | Translate to safe error codes; never concatenate raw requests into messages. |
| Test fixtures | Mock tokens/secrets or accidental production credentials | Use test data only; inspect CI artifacts and logs. |

OAuth Bearer Token Usage (RFC 6750) recommends using the Authorization request header for bearer tokens and warns about risks of passing tokens in URIs. Regardless of how a token is transmitted, logs must never store values usable for authentication.

## 8. Detecting and Responding When the Authorization Header Has Been Logged

If a real token or credential is discovered in logs, treat it as a credential exposure incident. Do not simply delete the log line and close the ticket, as copies may already have been forwarded to multiple systems.

Response procedure:

1. **Scope:** identify the credential type, issuer/client, timeframe, log/APM/trace systems, and copies/consumers that may have received the data.
2. **Restrict access:** tighten read permissions on affected logs, halt exports/forwarding if necessary, and preserve evidence per incident policy.
3. **Assess usability:** check if the token is still valid, whether the refresh token is still active, whether a client secret was exposed, and whether the token is sender-constrained or purely Bearer.
4. **Revoke:** revoke affected refresh token families/sessions/grants; invalidate access tokens via introspection, denylists, account/token versions, or appropriate mechanisms. For exposed client secrets, rotate credentials and review client activity.
5. **Handle log copies:** delete or shorten retention per approved procedures, including indexes, exports, attachments, and manageable backups. Do not destroy evidence required for investigation or retention obligations.
6. **Investigate unauthorized use:** review requests by timestamp, client, resource, and anomalous behavior; never paste exposed tokens into public tools to inspect them.
7. **Fix the root cause:** disable raw header/body capture, add early allowlisting/redaction, and update runbooks and log access controls.
8. **Verify:** run sentinel tests across every layer to prove values no longer appear in logs/traces/APM/CI artifacts after changes.

If logs contain Basic credentials, assess and rotate the corresponding secret/password. If logs contain refresh tokens, the risk lasts longer than access tokens because refresh tokens can mint new access tokens until revoked. If logs contain ID tokens, handle personal data and sessions per OIDC/client contracts; do not use ID tokens like access tokens to call APIs.

## 9. Testing to Ensure No Log Leakage

Tests must pass through the entire logging pipeline in a test environment. Use a recognizable dummy sentinel string, never a production token.

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Bearer header | Send `Authorization: Bearer <SENTINEL>` | Sentinel does not appear in application logs, gateway logs, traces, or APM. |
| Basic header | Send dummy Basic credential | Neither the Base64 value nor the decoded credential appears. |
| Different header casing | Send `authorization`, `AUTHORIZATION` | Filters still strip the value. |
| Proxy auth | Send dummy `Proxy-Authorization` | No credential in proxy/gateway logs. |
| Multiple header values | Send duplicate headers or multi-value headers as supported | No sensitive value is serialized. |
| Token endpoint body | Send sentinel refresh token, client assertion, and code verifier | Body does not appear in logs or traces. |
| Exception path | Trigger parse/authentication error | Exception messages contain no request/header/token. |
| APM/debug mode | Enable instrumentation in test | Sensitive headers are not exported even in debug mode. |
| Legacy URL query | Send query containing test sentinel | Access logs do not write sensitive values; app rejects or handles per policy. |
| CI artifacts | Intentionally fail a test | Console, reports, and artifacts contain no sentinel. |

### Example Log Testing With a Sentinel

```java
@Test
void authorizationHeaderIsNeverWrittenToApplicationLogs() {
    String sentinel = "SENTINEL-BEARER-DO-NOT-LOG-9f31";

    mockMvc.perform(get("/v1/orders/123")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + sentinel))
        .andReturn();

    String capturedLogs = testLogAppender.contents();
    assertFalse(capturedLogs.contains(sentinel));
    assertFalse(capturedLogs.contains("Authorization: Bearer"));
}
```

This is a Spring MVC/JUnit-style example; `testLogAppender` is a test suite fixture. Checking application logs is only part of the job. Equivalent tests must run for gateways, reverse proxies, APM exporters, trace collectors, and CI pipelines because those layers can log headers independently.

## 10. Wrong Fixes to Avoid

- **Masking JWTs only in controllers:** gateways or APM may already have logged the token before the request reached the controller.
- **Masking only the word `Bearer`:** the token portion remains in logs and can be reused if reassembled.
- **Masking only a few characters:** token fragments remain sensitive data and can aid correlation or guessing.
- **Relying on log access controls:** logs can be exported or backed up; log readers should not possess credentials.
- **Leaving unrestricted debug enabled in production:** debug mode can log headers/bodies in HTTP libraries or frameworks outside direct application control.
- **Assuming HTTPS protects logs:** TLS protects data in transit, not records written after an endpoint receives the request.
- **Assuming signed JWTs cannot be abused:** signatures do not stop others from replaying a valid Bearer token.
- **Deleting logs without revoking tokens:** exposed credentials may still be used from another copy or before expiration.
- **Logging token hashes by default:** stable hashes can still serve as tracking identifiers; only use dedicated correlation mechanisms when approved.

## 11. Implementation Checklist

- [ ] Application does not log values of `Authorization` or `Proxy-Authorization`.
- [ ] Gateways, reverse proxies, service meshes, and HTTP clients do not capture credential headers.
- [ ] APM/tracing redacts or excludes headers before export, not just in UI views.
- [ ] Token endpoint request/response bodies do not appear with secrets/tokens in logs.
- [ ] Cookies, query strings, exceptions, and diagnostic dumps have been reviewed.
- [ ] Logging uses an allowlist of safe fields and route templates rather than serializing full requests.
- [ ] Redaction matches header names case-insensitively and handles multi-value headers.
- [ ] Token fragments, refresh tokens, client secrets, and private keys are never logged.
- [ ] Log access, retention, exports, and backups are controlled.
- [ ] A runbook exists to revoke tokens/rotate client credentials if logs are exposed.
- [ ] Sentinel tests run across apps, gateways, APM, traces, and CI pipelines.

**Key point:** The Authorization header carries credentials usable for authentication. Logging that header turns observability systems into a secondary token store, often accessible to far more people and systems. Do not collect header values, log only allowlisted metadata, test the entire pipeline, and revoke credentials if exposure occurs.

## References

- IETF, **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage**: transmitting bearer tokens and token exposure risks. <https://www.rfc-editor.org/rfc/rfc6750>
- IETF, **RFC 6749 — The OAuth 2.0 Authorization Framework**: access tokens, refresh tokens, and client authentication. <https://www.rfc-editor.org/rfc/rfc6749>
- IETF, **RFC 7009 — OAuth 2.0 Token Revocation**: revoking access tokens and refresh tokens. <https://www.rfc-editor.org/rfc/rfc7009>
- IETF, **RFC 9110 — HTTP Semantics**: HTTP field and header semantics. <https://www.rfc-editor.org/rfc/rfc9110>
- OWASP, **Logging Cheat Sheet**: data not to log, log controls, and handling sensitive information. <https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html>
- OWASP, **Secrets Management Cheat Sheet**: managing and protecting secrets in systems. <https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html>
