# Never Log Raw Tokens

## 1. Why Must Raw Tokens Never Be Written to Logs?

Access tokens, refresh tokens, ID tokens, and tokens used in exchange flows are security-sensitive authentication credentials. With bearer tokens, any party that obtains a copy can attempt to replay the token while it remains valid. If a token appears in application logs, reverse proxies, API gateways, distributed traces, APMs, crash dumps, or support tickets, anyone able to read that data may impersonate the principal or service.

**Never log raw tokens** means never recording the full token, a reusable portion of a token, or an encoded representation of a token in any observability system. Base64url-decoding a JWT and logging its payload still exposes claims. Logging `Authorization: Bearer ...`, session cookies, request bodies containing `refresh_token`, or exception messages containing tokens also constitutes leakage.

In the token security module, this requirement applies across the entire token lifecycle: issuance, verification, usage, exchange, refresh, introspection, revocation, and error handling. The operational goal is to diagnose failures, detect anomalies, and trace security decisions without storing credentials.

After this lesson, learners will be able to:

- Identify places where tokens can be logged unintentionally across applications and infrastructure.
- Design structured logs with allowlisted fields, reason codes, and verification outcomes.
- Redact or strip headers, cookies, bodies, and exceptions containing tokens.
- Design metrics and distributed tracing without placing tokens or sensitive identifiers into labels or baggage.
- Distinguish operational logs from security audit events.
- Use controlled HMAC fingerprints only when event correlation is genuinely needed, without storing raw tokens.
- Write tests verifying tokens never appear in logs, traces, metrics, responses, or error reports.

## 2. Which Data Must Never Be Logged?

The following credentials must be excluded from logs, traces, metrics, event payloads, and support systems:

| Data | Example Locations | Handling |
| --- | --- | --- |
| Access token | `Authorization: Bearer ...`, query string, or body | Strip completely |
| Refresh token | `refresh_token` in token endpoint request/response | Strip completely |
| ID token | `id_token` in OIDC response | Strip completely |
| Subject/actor token | `subject_token`, `actor_token` in token exchange | Strip completely |
| Session cookie | `Cookie`, `Set-Cookie` | Never log cookie values |
| Client secret | Basic auth, form body, config, or exception | Strip and manage as a secret |
| Client assertion | `client_assertion`, JWT assertion | Never log assertions |
| Authorization header | `Authorization`, proxy-forwarded headers | Never log or redact at source |
| Private key / signing material | Files/key stores, token signing errors | Never log key material |
| One-time code / device code | Authorization code, device code, reset code | Strip completely |

Never log tokens in any of these forms:

- Full JWT strings or opaque tokens.
- Decoded JWT headers/payloads; payloads may contain subject, email, tenant, scopes, or sensitive data.
- Prefixes/suffixes of bearer tokens under the excuse of “only logging a snippet.” Partial tokens remain credential data and can aid correlation or abuse in weak systems.
- Base64-, URL-, hex-encoded, or serialized tokens.
- Complete request/response bodies of `/oauth2/token`, `/connect/token`, introspection, revocation, or OIDC callbacks.
- Exception messages containing input tokens, request URLs, or headers.
- Screenshots, trace exports, crash reports, or support attachments containing tokens.

**Redaction must occur before data leaves the trust boundary.** Stripping tokens after logs have already been shipped to a collector is insufficient, because credentials may already be persisted in buffers, queues, retry spools, or backups.

## 3. Where Tokens Commonly Leak into Observability Systems

Tokens do not appear only from explicit logger statements. Many components automatically capture request metadata or errors.

| Component | Risk | Required Control |
| --- | --- | --- |
| Application logger | Developers log request objects, headers, or exceptions | Logger field allowlist; never log request/credential objects |
| HTTP access log | Web server logs all headers/queries/bodies | Disable capture of `Authorization`, `Cookie`, and query tokens |
| API gateway / reverse proxy | Access log records forwarded headers | Redact at gateway and audit log configuration |
| APM agent | Auto-instrumentation captures request/response | Disable capture of sensitive headers/bodies; allowlist permitted fields |
| Distributed tracing | Span attributes, events, or baggage contain tokens | Never attach credentials; scrub prior to export |
| Metrics | Labels contain tokens, `jti`, subject, or email | Bound label value sets; never use credentials as labels |
| Message broker | Event payloads or dead-letter messages contain tokens | Carry only essential metadata in events; never propagate tokens |
| Error tracker | Exception local variables, breadcrumbs, HTTP context | Scrub data before sending; restrict local-variable capture |
| CI/CD and test reports | Failing tests print token fixtures or secrets | Use short-lived dummy tokens; mask output and protect artifacts |
| Support tickets/chat | Operators paste failed requests | Provide correlation IDs and reason codes; never ask for tokens |

Check downstream systems as well: log collectors, SIEMs, trace backends, object storage, backups, data lakes, analytics exports, and APM vendor access permissions. A safe application configuration can be undermined if a proxy or agent automatically logs headers.

## 4. Designing Safe Logs: Allowlists Over Blocklists

The safe approach is to specify **which fields are permitted to be logged**, rather than logging everything and trying to scrub dangerous fields afterward. Blocklists routinely miss newly added field names, case variations, nested JSON, or data embedded in exceptions.

A diagnostic security event can follow this structure:

```json
{
  "timestamp": "2026-11-23T10:30:00Z",
  "event": "access_token_validation",
  "outcome": "denied",
  "reason_code": "TOKEN_AUDIENCE_MISMATCH",
  "service": "orders-api",
  "environment": "staging",
  "route": "/api/orders/{orderId}",
  "issuer_alias": "corporate-idp",
  "audience_alias": "orders-api",
  "client_class": "backend-service",
  "correlation_id": "req-7f31c9",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "duration_ms": 4
}
```

This event helps locate the request and classify the error without containing a token. `issuer_alias` and `audience_alias` are controlled internal configuration names, not arbitrary values provided by the token. `route` uses a route template rather than a full URL when paths or queries may hold sensitive data.

Commonly useful fields when approved:

- Timestamp, service, environment, and application version.
- Event name and outcome (`allowed`/`denied`/`error`).
- `reason_code` from an internal enum.
- Route template, HTTP method, and status code.
- Issuer/resource aliases, token type, and authentication method.
- Client class or policy-classified client ID.
- System-generated correlation ID/trace ID.
- Processing duration and policy version.
- Scope category or permission decision if it does not expose sensitive data.

Never log the entire claim set. Log specific claims only when there is a clear operational need, a privacy review, and explicit approval. `sub`, email, tenant, roles, scopes, `jti`, and `client_id` can be sensitive data or cross-system tracking identifiers.

### 4.1. Reason Codes Instead of Exception Messages

Instead of logging raw parser or validator error messages, map errors to a finite set of internal codes:

| Reason Code | Meaning |
| --- | --- |
| `TOKEN_MISSING` | No bearer credential present |
| `TOKEN_MALFORMED` | Token is malformed |
| `TOKEN_SIGNATURE_INVALID` | Signature cannot be verified |
| `TOKEN_ISSUER_UNTRUSTED` | Issuer is not in trust configuration |
| `TOKEN_AUDIENCE_MISMATCH` | Audience is not intended for the resource server |
| `TOKEN_EXPIRED` | Token has expired |
| `TOKEN_NOT_YET_VALID` | Token is not yet valid |
| `TOKEN_REVOKED` | Token/session was revoked under the active mechanism |
| `TOKEN_SCOPE_INSUFFICIENT` | Valid token lacks required permissions |
| `TOKEN_INTROSPECTION_UNAVAILABLE` | Unable to verify opaque token |
| `JWKS_UNAVAILABLE` | Unable to retrieve verification keys |
| `TOKEN_TYPE_UNSUPPORTED` | Token type not accepted by endpoint |

Reason codes must never embed untrusted input into event names or messages. You can record the exception class or an allowlisted library error code for technical support; avoid logging exception messages if the library may embed tokens, URLs, headers, or claims inside them.

## 5. Redacting at Every HTTP Layer

### 5.1. Authorization Headers and Cookies

The following headers must be stripped or replaced with a fixed marker before logging:

```text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
X-Api-Key
X-Auth-Token
```

Do not log headers in a “partially masked” way if the remaining portion is still a token. A safe marker can be `[REDACTED]`, or omit the field entirely. Never rely on a single simple regex as the sole defense: headers can vary in casing, appear multiple times, wrap across lines, or be captured at another layer.

### 5.2. Query Strings and Request Bodies

Never pass access tokens in query strings. URLs are routinely captured in browser history, proxy access logs, analytics, `Referer` headers, and monitoring tools. If a legacy API must accept tokens in queries, strip that parameter before logging and plan to deprecate that transport method.

Never log form bodies at the token endpoint. Common sensitive fields include:

```text
access_token
refresh_token
id_token
subject_token
actor_token
client_secret
client_assertion
code
device_code
```

Do not log full bodies and rely on regex replacement afterward. JSON can be nested, form encodings vary, and responses can contain multiple token types. The right approach is to disable body capture for authentication endpoints; if diagnostics are needed, log allowlisted metadata such as grant type, client alias, outcome, and reason code.

### 5.3. Reverse Proxies and API Gateways

For example, an Nginx access log configured to record only selected request metadata without `$http_authorization`, `$http_cookie`, full query strings, or bodies:

```nginx
log_format safe_api
    '$time_iso8601 '
    'request_id=$request_id '
    'method=$request_method '
    'route_class=$uri '
    'status=$status '
    'request_time=$request_time';

access_log /var/log/nginx/safe_api.log safe_api;
```

`$uri` still needs evaluation if the application places tokens or sensitive data in paths. Do not use `$request` or `$request_uri` by default when query strings may contain credentials. Test the exact configuration against the deployed proxy version.

At the API gateway, enforce redaction policies for all sensitive headers before writing access logs and before exporting telemetry. Check logs for both inbound requests and outbound responses; the token endpoint can return access tokens in response bodies.

## 6. Distributed Tracing and APMs Must Not Carry Tokens

Traces link requests across gateways, resource servers, authorization servers, and downstream services. However, span attributes and baggage are often exported to many systems and retained longer than application logs.

Rules:

1. Never put raw tokens, refresh tokens, cookies, authorization headers, or full JWT payloads into span attributes, events, or baggage.
2. Never use tokens as trace IDs, span IDs, or correlation IDs.
3. Never capture token endpoint request/response bodies.
4. Never enable automatic capture of all HTTP headers; use a safe header allowlist such as `traceparent` and request ID.
5. Never put `sub`, email, `jti`, or `client_secret` into baggage.
6. Audit exporters, collector processors, tail sampling, and backends because data can be added at those layers.
7. Before export, apply a scrubber as defense-in-depth while still blocking capture at the source.

A safe span can record:

```json
{
  "name": "oauth.token.validation",
  "attributes": {
    "auth.token_type": "access_token",
    "auth.validation.outcome": "denied",
    "auth.validation.reason": "TOKEN_EXPIRED",
    "server.route": "/api/orders/{orderId}",
    "http.request.method": "GET"
  }
}
```

Attribute names should follow internal conventions or the semantic conventions in use. Do not add `enduser.id` or personal identifiers without justification and a proper data policy. To correlate across services, use random system-generated trace IDs/correlation IDs.

## 7. Metrics: Measure Behavior, Never Identify Tokens

Metrics should answer operational questions:

- How many token verifications succeeded or failed?
- Which rejection reasons are spiking?
- How is JWT verification or introspection latency changing?
- Is the JWKS endpoint failing or refreshing abnormally?
- Are refresh/revocation/token exchange error rates rising?

Examples of bounded-label metrics:

```text
token_validation_total{
  service="orders-api",
  token_type="jwt_access",
  outcome="denied",
  reason="audience_mismatch"
}

token_validation_duration_seconds{
  service="orders-api",
  token_type="jwt_access"
}

jwks_fetch_total{
  issuer_alias="corporate-idp",
  outcome="error"
}

token_exchange_total{
  client_class="backend_service",
  outcome="denied",
  reason="unauthorized_client"
}
```

Do not put the following values into metric labels:

- Raw tokens, token fingerprints, or `jti`.
- `sub`, email, username, or session ID.
- Request ID, trace ID, or correlation ID.
- URLs with path parameters containing user/resource IDs.
- Arbitrary claims or reason text supplied by clients.

High-cardinality labels inflate storage costs and can destabilize monitoring systems. For clients, issuers, or audiences, prefer bounded aliases/groups. When inspecting a specific client, use access-controlled logs/audits instead of turning every identifier into a time series.

## 8. Is a Token Fingerprint Needed to Correlate Events?

Normally **you do not need to store any part of a token**. Correlation IDs and trace IDs suffice to connect events within the same request. If a special investigative requirement demands knowing whether two events relate to the same credential, you may consider an HMAC-derived fingerprint—but treat this as an exception requiring approval.

Do not use plain hashes such as `SHA-256(token)` by default. With high-entropy tokens, a hash does not directly reveal the token, yet a stable fingerprint can link behavior and become a tracking identifier. HMAC with a dedicated secret key prevents parties without the key from computing fingerprints from guessed tokens.

Illustrative Java example:

```java
String tokenFingerprint(String token, SecretKey hmacKey) {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(hmacKey);

    byte[] digest = mac.doFinal(token.getBytes(StandardCharsets.UTF_8));
    byte[] shortDigest = Arrays.copyOf(digest, 8);

    return HexFormat.of().formatHex(shortDigest);
}
```

If using a fingerprint:

- Compute it only in memory; never store the raw token or full digest unless required.
- Use a dedicated HMAC key for telemetry, never the token signing or encryption key.
- Separate keys per environment and plan key rotation to limit long-term linkability.
- Retain a truncated fingerprint only when collision analysis and investigative needs permit.
- Restrict read access, retention period, and permitted uses of the field.
- Never use fingerprints as metric labels, user IDs, or general lookup keys.
- Never treat a fingerprint as authentication or proof of token validity.

If the goal is solely finding a request, use a correlation ID. Do not add fingerprints merely because it is technically possible.

## 9. Security Audit Events Differ from Application Logs

Application logs support troubleshooting and performance diagnostics. Audit logs record significant security decisions or actions, such as:

- Tokens issued, refreshed, exchanged, or revoked.
- Client authentication successes/failures.
- Resource servers rejecting tokens due to issuer, audience, signature, or expiration.
- Permissions denied due to missing scope or tenant mismatch.
- Refresh token reuse detections or sender-constraint failures.
- Changes to signing keys, issuer trust configurations, or policies.

Audit events should record which principal/application performed the action, what action was taken, on which resource, the outcome, and under which policy version. Use internal identifiers or pseudonyms where appropriate; never log tokens.

Example:

```json
{
  "event": "oauth.token_revocation",
  "event_time": "2026-11-23T10:40:00Z",
  "actor_type": "oauth_client",
  "actor_alias": "mobile-backend",
  "subject_ref": "pseudonym:8f1c...",
  "action": "revoke_refresh_token",
  "decision": "success",
  "reason_code": "USER_LOGOUT",
  "policy_version": "revocation-policy-4",
  "correlation_id": "req-a902"
}
```

Audit pipelines should enforce separate write permissions, tamper controls, synchronized time, retention, and modification detection. Never assume ordinary application logs satisfy audit requirements. Conversely, audit logs should not accumulate excessive claims or personal information merely for lookup convenience.

## 10. Safe Logging Implementation Examples in Java

### 10.1. Logging Events via an Allowlist

The example below uses SLF4J to log selected fields. The method receives normalized verification results and metadata; it never receives the raw token:

```java
void logTokenDecision(
        String service,
        String routeTemplate,
        String issuerAlias,
        String outcome,
        TokenFailureReason reason,
        String correlationId,
        long durationMs) {

    log.info(
        "event=token_validation service={} route={} issuer={} " +
        "outcome={} reason={} correlation_id={} duration_ms={}",
        safeLabel(service),
        safeRoute(routeTemplate),
        safeLabel(issuerAlias),
        safeOutcome(outcome),
        reason.name(),
        safeCorrelationId(correlationId),
        durationMs
    );
}
```

`safeLabel`, `safeRoute`, and `safeCorrelationId` must constrain length, characters, and data sources. `reason` is an internal enum, not an arbitrary string from the token or request. Never pass `HttpServletRequest`, `Authentication`, `Jwt`, `OAuth2AuthenticationException`, or request objects directly to a logger because `toString()` may expose sensitive data.

### 10.2. Never Log Exception Messages Containing Tokens

Do not do this:

```java
catch (JwtException ex) {
    log.warn("JWT rejected: {}", ex.getMessage());
}
```

If the message or nested cause contains token strings or claims, credentials can be logged. Instead, map to a defined reason code:

```java
catch (JwtException ex) {
    TokenFailureReason reason = classifyJwtFailure(ex);

    log.warn("event=token_validation outcome=denied reason={}",
             reason.name());

    throw new InvalidBearerTokenException("Invalid access token");
}
```

`classifyJwtFailure` should inspect only controlled exception types and return a finite enum; never pass the raw message into logs or responses. Do not log stack traces without verifying that the library and exception chain cannot embed tokens. You can send the exception class or a safe error code to metrics to categorize technical errors.

### 10.3. Redaction Filters as Defense-in-Depth

Logging frameworks or telemetry processors can be configured to strip sensitive headers. However, this is no excuse for application code to log entire requests. Filters can be bypassed by other loggers, async appenders, proxies, or agents.

The right design is:

1. Applications log only allowlisted fields.
2. HTTP servers/gateways do not capture credential headers/bodies.
3. APM agents capture only permitted headers.
4. Collectors apply final redaction prior to export/storage.
5. Tests check both data at the source and final data stored in telemetry backends.

## 11. Testing to Confirm No Token Leakage

A “never log raw tokens” requirement must have automated tests. Do not rely solely on code reviews hoping developers will not add unsafe logging later.

### 11.1. Application Log Tests

Create a test token containing a searchable canary marker, e.g., `TEST-RAW-TOKEN-DO-NOT-LOG-...`, and send it in both valid and rejected requests. Capture application log output and verify:

- The raw token does not appear.
- No prefixes/suffixes or encoded representations of the token appear.
- No `Authorization` headers or cookies appear.
- No sensitive payload claims appear if policy forbids logging them.
- Reason codes, correlation IDs, and outcomes remain usable for diagnostics.

JUnit pseudocode:

```java
@Test
void neverWritesRawBearerTokenToApplicationLogs() throws Exception {
    String rawToken = "TEST-RAW-TOKEN-DO-NOT-LOG-7f31";
    logCapture.clear();

    performRequestWithBearer(rawToken);

    String output = logCapture.formattedMessages();

    assertThat(output).doesNotContain(rawToken);
    assertThat(output).doesNotContain("Authorization");
    assertThat(output).contains("event=token_validation");
    assertThat(output).contains("correlation_id=");
}
```

This illustrates test structure; `logCapture` and `performRequestWithBearer` are project fixtures. Use dummy tokens with markers, never real credentials. If the system encodes or transforms tokens, tests should check known transformed forms rather than searching for a single string.

### 11.2. Proxy, APM, and Trace Export Tests

At the integration layer, send canary tokens through the gateway and verify the marker never appears in:

- Proxy/API gateway access logs.
- Application logs.
- Span attributes, span events, and baggage.
- APM error reports/breadcrumbs.
- Metric labels or exemplars.
- Dead-letter queues or event payloads if the request emits messages.

Test both success and failure paths, token endpoint requests/responses, exceptions, and retries. Inspect data at its final destination, because redaction in the application can still be undone by another layer recording the raw request.

### 11.3. Testing Redaction and Field-Name Variants

Include cases with mixed-case headers and nested bodies:

```json
{
  "request": {
    "headers": {
      "authorization": "Bearer TEST-RAW-TOKEN"
    },
    "body": {
      "refresh_token": "TEST-REFRESH-TOKEN",
      "client_assertion": "TEST-ASSERTION"
    }
  }
}
```

Redaction must match field names case-insensitively where the protocol allows, and not depend on a single JSON key casing. At the same time, tests must prove that non-sensitive operational fields remain intact, avoiding over-scrubbing that destroys diagnostic utility.

## 12. Responding When a Token Leaks into Logs

If a raw token appears in logs or traces, treat it as a credential exposure incident, not merely a log formatting bug.

Coordinate response steps per incident response policy:

1. Identify the token type, issuer, audience, involved subject/client, and exposure window without copying the token into additional systems.
2. Restrict access to the logs/traces containing the token and stop further exports or sharing.
3. Assess whether the token is still valid, where it is stored, replicas, retention, backups, and who had read access.
4. Revoke the token/refresh token or related session using authorization server capabilities; consider revoking the token family when refresh tokens are exposed or reused.
5. If immediate revocation is unavailable, apply risk-policy mitigations such as invalidating sessions, denylisting, or shortening trust windows.
6. Handle replicas in log backends, indexes, queues, exports, and backups through controlled deletion/retention workflows; never delete ad hoc in ways that destroy investigative evidence.
7. Patch the source of leakage, add regression tests, and verify redaction across the entire pipeline.
8. Document the incident audit using safe metadata without attaching the raw token.

Never paste an exposed token into tickets, chats, or analysis tools to ask others to verify it. Use correlation IDs, timestamps, service names, reason codes, and protected token references per procedure.

## 13. Token Observability Review Checklist

- [ ] Never log raw access tokens, refresh tokens, ID tokens, subject tokens, or actor tokens.
- [ ] Never log `Authorization`, `Proxy-Authorization`, `Cookie`, or `Set-Cookie`.
- [ ] Token endpoint does not capture form bodies or response bodies.
- [ ] Query strings and URL paths are controlled and carry no credentials.
- [ ] Exception messages, stack traces, and error trackers contain no tokens or sensitive claims.
- [ ] APMs/tracing capture only allowlisted headers; no tokens in spans/baggage.
- [ ] Metrics never use tokens, `jti`, subjects, emails, request IDs, or trace IDs as labels.
- [ ] Logs use field allowlists, finite reason codes, and route templates.
- [ ] Audit events are separated, properly access-controlled/retained, and store no credentials.
- [ ] HMAC fingerprints are used only when approved; never use plain hashes or metric labels.
- [ ] Canary-token tests run across application logs, gateways, traces, APMs, and telemetry backends.
- [ ] Incident procedures exist for credential exposure and token revocation upon leakage.

## 14. Self-Check Questions

**1. Why should a JWT payload not be logged even though it is not the signature part?**

The payload contains claims and identifying data; it can expose user details, tenants, scopes, or authentication context. Decoding does not remove the sensitivity of the data.

**2. Can we log the last 8 characters of an access token for debugging?**

No. A token fragment remains credential data and can aid correlation or be abused. Use a correlation ID instead; if identifying the same credential is truly necessary, evaluate a controlled HMAC fingerprint.

**3. Why is redaction needed at the gateway and APM if the application already avoids logging tokens?**

Gateways and APMs can automatically capture HTTP headers/bodies before or after requests enter the application. Controls solely inside the application logger do not protect those copies.

**4. Should `sub` or `jti` be placed in metric labels?**

No. They create high cardinality and can link behavior to individual users or tokens. Metrics should use finite categories such as outcome, reason code, token type, and issuer alias.

**5. When a raw token is found in logs, is deleting the log line enough?**

No. You must assess replicas, read access, remaining token validity, revoke credentials, handle backups/exports, and fix the root source of leakage.

**6. How do application logs differ from audit logs?**

Application logs serve operations and diagnostics. Audit logs record meaningful security actions/decisions with dedicated integrity controls, access restrictions, and retention. Neither may contain raw tokens.

## Reference Standards

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data that should not be logged, log protection, and access control.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret management, access, and lifecycle.
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer tokens, token transmission, and credential exposure risks.
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): propagating trace context across systems.
- [OpenTelemetry – Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): managing sensitive data in telemetry pipelines.
