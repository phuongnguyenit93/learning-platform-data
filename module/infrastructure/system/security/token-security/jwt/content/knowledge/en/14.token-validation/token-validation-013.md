# Designing Error Responses for Callers and Internal Logs

When verifying a JSON Web Token (JWT), the system must inform the caller that the request was not accepted while helping operations and security teams pinpoint the cause. These two audiences require different levels of detail. An overly detailed response can leak issuer config, key states, signature verification logic, or internal infrastructure; a log lacking context makes incident investigation and remediation very difficult.

This lesson belongs to the **Token Verification** chapter of the **Security - JSON Web Token (JWT)** module. Its content applies to JWT security generally, independent of programming language, platform, and framework.

## 1. Goals and Design Principles

After reading this lesson, you will be able to:

1. Distinguish request errors, token authentication errors, authorization errors, and verification infrastructure errors.
2. Choose appropriate HTTP status codes and Bearer challenges.
3. Design concise, stable external messages that do not disclose sensitive details.
4. Build internal reason codes and structured logs for investigation.
5. Exclude tokens, secrets, sensitive claims, and untrusted raw data from logs.
6. Use correlation IDs, metrics, rate limits, and alerts to support operations.
7. Test both responses, log redaction, and behavior when dependencies fail.

Core principles:

- **Callers receive enough information to handle the next request.**
- **Operations receives enough information to diagnose and respond.**
- **Sensitive details are stored only in access-controlled internal systems.**
- **Infrastructure errors are not disguised as user token errors.**
- **Never log the very credentials the system is protecting.**

Do not use the exact same error string for every situation at every layer. Classify errors internally first, then map them to public responses and log events according to policy.

## 2. Three Audiences Needing Information

| Audience | Needs to know | Should not receive |
| --- | --- | --- |
| Client / API caller | Whether request was accepted; whether to acquire a new token, add permissions, or retry later. | Stack traces, KMS/HSM names, internal URLs, key details, issuer config, or overly specific cryptographic check reasons. |
| Operations / SRE | Which component failed, timestamp, dependency, request ID, impact scope, and remediation path. | Raw access tokens, private keys, HMAC secrets, or unnecessary personal data. |
| Security / Investigation | Reason code, issuer/profile, sanitized key ID, principal, request source, correlated events, and audit evidence. | Replayable credentials or secret material logged merely for convenience. |

A response may be displayed to end users, SDKs, API gateways, or another service. Identify the actual recipient clearly. Never place operations-only diagnostics inside a public API response.

## 3. Classify Errors Before Generating Messages

Not every verification failure has the same root cause or remediation.

| Error group | Examples | Operational meaning |
| --- | --- | --- |
| Invalid request | Malformed Authorization header, sending multiple disallowed bearer token transport methods | Client must fix the request. |
| Missing credentials | No bearer token on an endpoint requiring authentication | Client must supply credentials. |
| Invalid token | Malformed JWT, invalid signature, untrusted issuer, wrong audience, expired or revoked token | Token is not accepted. |
| Authenticated, insufficient permission | Insufficient scope/permission for the operation | Caller is identified yet lacks authority for the action. |
| Dependency temporarily unavailable | JWKS endpoint failed with no valid cache; key verification/KMS service unresponsive | System cannot complete verification safely. |
| Configuration or deployment error | Missing issuer profile, broken algorithm allowlist, conflicting key resolver config | Operations must fix configuration. |
| Unexpected internal error | Parser or verification component threw an unhandled exception | Needs investigation and bug fix. |
| Rate-limited | Excessive requests or quota exceeded | Caller must honor retry policy; operations should check abuse/load. |

Classification must reflect the actual pipeline state. For example, if the JWKS endpoint is unreachable and no trusted cached public key remains, the verifier cannot conclude the token's signature is invalid. That is a dependency error, even though the request must ultimately be denied under fail-closed principles.

## 4. Distinguishing Authentication, Authorization, and Availability

Three states are frequently conflated:

- **Authentication failure:** unable to prove the token is valid for this API/profile.
- **Authorization failure:** token verified, yet subject/client lacks permission for the action.
- **Validation infrastructure failure:** verifier cannot complete verification due to a dependency or internal configuration.

Examples:

| Scenario | Classification | Common response |
| --- | --- | --- |
| No access token sent | Missing authentication | 401 Unauthorized |
| Token expired or signature invalid | Authentication failure | 401 Unauthorized |
| Valid token lacking required scope | Authorization failure | 403 Forbidden |
| JWKS unfetchable and no trusted cache | Availability/dependency failure | 503 Service Unavailable per API policy |
| Missing issuer config for deployment | Configuration failure | 500 Internal Server Error or matching operational status |

Do not return 401 invalid_token for every verifier error. If a verification dependency is down, having clients fetch new tokens won't solve the problem and generates unnecessary extra load.

## 5. HTTP Status Codes and Bearer Challenges

For APIs accepting OAuth 2.0 Bearer Tokens, RFC 6750 defines common error codes in the WWW-Authenticate header.

### 5.1. Missing Bearer Token

When a request lacks credentials, the resource server typically returns 401 Unauthorized and a Bearer challenge. Per RFC 6750, when credentials are absent, the server should omit error or additional error details from the challenge.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json
~~~

The response body can use a generic message:

~~~json
{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required to access this resource."
}
~~~

### 5.2. Request Misusing Bearer Token Transport

invalid_request typically applies when the request has an error in how the bearer token is transmitted—for example, using multiple token transport mechanisms simultaneously or violating supported syntax. May return 400 Bad Request:

~~~http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Content-Type: application/problem+json
~~~

Do not use invalid_request merely because the JWT has an invalid signature or is expired; those are token errors.

### 5.3. Invalid Token

invalid_token applies when a bearer token is provided but is invalid, expired, revoked, or unacceptable under validation policy. Resource servers typically return 401 Unauthorized:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
~~~

The body should avoid specifying whether failure occurred due to signature, issuer, key ID, audience, revocation state, or exact expiration time unless callers strictly need that information.

### 5.4. Insufficient Scope or Permission

If the token verified yet lacks sufficient scope for the resource, RFC 6750 defines insufficient_scope and typically uses 403 Forbidden:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Content-Type: application/problem+json
~~~

The scope attribute in the challenge may be included where appropriate. Expose only scope names designed as part of the public contract; never expose internal permission names, admin roles, or sensitive authorization rules in responses.

### 5.5. Verification Dependency Unavailable

If the JWKS endpoint is unreachable, the cache has exceeded its trust limit, and the verifier has no valid public key to check, the system cannot complete verification. Return 503 Service Unavailable with a generic message:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
~~~

~~~json
{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Authentication is temporarily unavailable. Please retry later."
}
~~~

Include Retry-After only if grounded in a reasonable retry interval. Do not return invalid_token when the token could not be checked. Still fail closed: never let requests through merely because JWKS/KMS is down.

### 5.6. Configuration or Internal Errors

If a deployment lacks issuer configuration or hits a programming bug, return 500 Internal Server Error with generic content. Never send stack traces, class names, file paths, internal endpoints, or configuration details to callers.

## 6. Mapping Internal JWT Errors to Public Responses

The table below is a reference policy for resource servers using Bearer tokens. APIs should publish a consistent contract and tailor details to their actual protocol.

| Internal error | Common response | External info |
| --- | --- | --- |
| Missing Authorization header | 401 | Bearer challenge without error code; note authentication is required. |
| Malformed Bearer header / multiple token transports | 400 | invalid_request; instruct using one valid credential transport. |
| Malformed JWT or invalid segment format | 401 | invalid_token; note token cannot be accepted. |
| Algorithm outside allowlist | 401 | invalid_token; do not expose internal allowlist. |
| Invalid signature | 401 | invalid_token; do not expose verified algorithm or signature details. |
| Untrusted issuer | 401 | invalid_token; do not disclose issuer registry. |
| Audience mismatch | 401 | invalid_token; do not disclose internal audiences. |
| Expired token / before nbf | 401 | invalid_token; client can acquire a fresh token via its flow. |
| Revoked token | 401 | invalid_token; do not expose session state or revocation mechanism. |
| Token profile mismatches endpoint | 401 | invalid_token; do not describe internal profile. |
| Valid token lacking scope | 403 | insufficient_scope when using Bearer semantics. |
| JWKS/KMS dependency temporarily failing, no trusted cache | 503 | Authentication temporarily unavailable. |
| Issuer/key resolver config error | 500 | Generic internal error; operations receives detailed reason code. |
| Rate limit exceeded | 429 | Retry-later message; optionally include Retry-After. |

Do not treat this table as rigid for every protocol. For instance, internal APIs may use a custom error envelope, while still preserving the distinction between invalid token, permission denied, and verifier unavailable.

## 7. Designing Public Error Messages

External messages should be brief, stable, implementation-agnostic, and avoid over-exposing internal causes.

### 7.1. What to Include

- Appropriate HTTP status.
- Standard protocol error code if applicable, e.g., invalid_token or insufficient_scope.
- A brief sentence letting the caller know the request was not accepted.
- Correlation/request ID for contacting support when needed.
- Safe guidance if possible: obtain a new token, request proper scopes, or retry later.

### 7.2. What to Exclude

- "RSA signature did not match modulus of key X" or cryptographic check details.
- Internal issuer names, jwks_uri, KMS/HSM hosts, key resource IDs, or cache configurations.
- Raw key IDs, raw issuers, full claims, or payloads.
- Stack traces, exception messages, package names, file paths, or exploitable library versions.
- Authorization header contents or JWTs.
- Enumeration of existing or nonexistent users/tenants.

### 7.3. Use Stable Messages

Examples of appropriate messages:

| Public code | Message |
| --- | --- |
| invalid_request | The authentication request is invalid. |
| invalid_token | The access token is invalid or cannot be accepted. |
| insufficient_scope | The access token does not grant permission for this operation. |
| Dependency unavailable | Authentication is temporarily unavailable. Please retry later. |
| Internal error | The request could not be completed. |

Avoid varying messages for every fine-grained reason such as expired, unknown key, or invalid signature unless explicitly required by product specs. Guidance on fetching fresh tokens belongs in client/SDK docs rather than detailed verification failure reasons.

## 8. Using Problem Details or a Consistent Error Envelope

RFC 9457 defines Problem Details for HTTP APIs. application/problem+json can standardize response bodies:

~~~json
{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "The access token is invalid or cannot be accepted.",
  "instance": "/requests/req-7f2a"
}
~~~

Fields:

- type: problem type; about:blank suits cases not needing a custom URI type.
- title: short summary, usually tied to status.
- status: corresponding HTTP status code.
- detail: safe message for the caller.
- instance: identifier for this error occurrence if helpful; never use internal URLs or secret-bearing data.

Additional fields like code or traceId may follow the API contract, but never expose internal reason codes in responses. If using a custom envelope, preserve the same principles and keep required WWW-Authenticate headers intact.

## 9. Internal Reason Codes: Details for the System

Maintain stable internal reason codes independent of library exception strings.

| Internal reason code | Meaning |
| --- | --- |
| AUTH_HEADER_MISSING | No credentials supplied. |
| AUTH_HEADER_MALFORMED | Malformed Authorization header structure. |
| BEARER_TRANSPORT_INVALID | Bearer token sent via multiple or unsupported mechanisms. |
| JWT_COMPACT_FORMAT_INVALID | Invalid JWT compact serialization format. |
| JWT_HEADER_INVALID | Invalid protected header or missing required member. |
| JWT_ALGORITHM_NOT_ALLOWED | alg not in allowlist. |
| JWT_KEY_NOT_FOUND | No matching key found in trusted JWKS. |
| JWT_KEY_AMBIGUOUS | Multiple matching keys or ambiguous key ID. |
| JWT_KEY_TYPE_MISMATCH | kty/curve incompatible with algorithm. |
| JWT_SIGNATURE_INVALID | Invalid signature. |
| JWT_ISSUER_UNTRUSTED | Issuer not in trusted registry. |
| JWT_ISSUER_MISMATCH | iss mismatches configured issuer. |
| JWT_AUDIENCE_MISMATCH | Unsuitable audience. |
| JWT_EXPIRED | Token expired. |
| JWT_NOT_YET_VALID | nbf time not yet reached. |
| JWT_ISSUED_AT_INVALID | iat invalid per policy. |
| JWT_TOKEN_REVOKED | Token or key revoked per applied mechanism. |
| JWT_PROFILE_MISMATCH | Token does not match endpoint profile. |
| AUTH_SCOPE_INSUFFICIENT | Valid token lacking scope. |
| AUTH_PERMISSION_DENIED | Insufficient permission per business policy. |
| JWKS_FETCH_FAILED | Failed to fetch JWKS endpoint. |
| JWKS_RESPONSE_INVALID | Malformed or invalid JWKS response. |
| JWKS_CACHE_STALE | Cache exceeded trust limit. |
| ISSUER_METADATA_INVALID | Invalid or mismatched issuer metadata. |
| VALIDATION_CONFIG_ERROR | Broken verifier/issuer/key resolver configuration. |
| VALIDATION_DEPENDENCY_TIMEOUT | Verification dependency timed out. |
| VALIDATION_INTERNAL_ERROR | Unexpected internal error. |

Reason codes form an internal contract. Domain-specific codes may be added, but never use raw exception messages directly as codes because they vary across library versions and may expose sensitive data.

## 10. Distinguishing Internal Reason Codes from Public Error Codes

Multiple internal reason codes can map onto the same public error:

| Internal reason code | Public status | Public error |
| --- | --- | --- |
| JWT_COMPACT_FORMAT_INVALID | 401 | invalid_token |
| JWT_SIGNATURE_INVALID | 401 | invalid_token |
| JWT_ISSUER_UNTRUSTED | 401 | invalid_token |
| JWT_AUDIENCE_MISMATCH | 401 | invalid_token |
| JWT_EXPIRED | 401 | invalid_token |
| JWT_TOKEN_REVOKED | 401 | invalid_token |
| AUTH_SCOPE_INSUFFICIENT | 403 | insufficient_scope |
| JWKS_FETCH_FAILED with no trusted cache | 503 | Do not use invalid_token |
| VALIDATION_CONFIG_ERROR | 500 | Generic internal error |

Do not collapse every failure into one single public code if doing so prevents clients from responding properly. Conversely, do not expose every internal reason code externally if doing so leaks system state or creates an attacker oracle.

## 11. Designing Token Verification Logs

A good event log must help answer:

- When and where did the request occur?
- Which component processed it?
- Did token validation succeed or fail?
- At which stage and with which reason code did it fail?
- Which issuer/profile/key set was used?
- Which caller or workload sent the request?
- Did a dependency fail or did caching encounter issues?
- Is there a correlation ID linking gateway, API, and trace?

Use structured logging (such as JSON) rather than free-form string concatenation. Log fields need a stable schema, clear data types, and bounded sizes.

## 12. Reference Log Schema

Example failure event:

~~~json
{
  "timestamp": "2026-11-16T10:20:30.125Z",
  "level": "WARN",
  "event": "jwt.validation.failed",
  "event_id": "evt-91d2",
  "request_id": "req-7f2a",
  "trace_id": "trace-12ab",
  "service": "orders-api",
  "environment": "production",
  "outcome": "rejected",
  "reason_code": "JWT_SIGNATURE_INVALID",
  "validation_stage": "signature",
  "issuer_profile_id": "customer-identity-prod",
  "token_profile": "access-token",
  "algorithm": "RS256",
  "key_id": "signing-2026-04",
  "jwks_cache": "hit",
  "http_status": 401,
  "duration_ms": 4
}
~~~

This is an example schema, not a mandate to log every field in every system. Add fields only when there is a clear operational/security purpose and data retention is permitted.

### 12.1. Field Groups to Consider

| Group | Example fields | Purpose |
| --- | --- | --- |
| Timestamp and identifiers | timestamp, event_id, request_id, trace_id | Event correlation and investigation. |
| Component | service, environment, region, instance_id | Identify where processing happened. |
| Outcome | outcome, http_status, reason_code, validation_stage | Understand acceptance or rejection. |
| Trust context | issuer_profile_id, token_profile, audience_profile_id | Identify which policy applied. |
| Algorithm/key | algorithm, key_id, jwks_cache, key_version_ref | Investigate key and rotation issues. |
| Caller | Authenticated client_id or workload identity, source_ip per policy | Identify caller and request origin. |
| Performance/dependency | duration_ms, dependency, dependency_status, retry_count | Track timeouts and availability. |

Not every field is safe in every environment. For instance, source_ip, client_id, sub, or tenant identifier may constitute personal/sensitive data under organizational policy. Evaluate purpose, access controls, and retention.

## 13. Strictly Never Log Credentials or Sensitive Data

Never log:

- Full JWT compact strings.
- Authorization headers or cookies holding bearer tokens.
- Refresh tokens, API keys, HMAC secrets, or private JWKs.
- RSA private parameters (d, p, q, dp, dq, qi), EC/OKP d, symmetric k.
- Private key exports, key wrapping material, or KMS credentials.
- Raw signing input or full payloads/headers containing sensitive claims.
- Passwords, session secrets, recovery codes, or other authentication material.

Bearer tokens are possession credentials: anyone obtaining the token can use it within its remaining lifetime and scope. Logging tokens turns log platforms, SIEMs, tickets, backups, or support tools into credential distribution points.

### 13.1. Should sub, jti, or Claims Be Logged?

Log them only with a clear investigative need, policy justification, and appropriate data controls. Generally:

- Use internal issuer_profile_id instead of raw iss.
- Use token_profile instead of full header/payload.
- Omit raw sub unless needed; use pseudonymized internal identifiers where possible.
- Avoid logging jti directly if it links user activity; store only when revocation/incident workflows require it.
- Omit full scopes if they reveal sensitive permissions; log policy groups or scope counts instead.

### 13.2. Token Fingerprints When Correlation Is Required

In certain investigations, knowing whether multiple requests presented the same token matters. Store a fingerprint instead of the token:

- Compute a digest or keyed digest over the compact token in memory.
- Log only a truncated fingerprint per policy, never the original token.
- Never use the fingerprint as a credential or send it to clients.
- Restrict access because fingerprints still allow correlating requests using the same token.

If using HMAC for fingerprinting, the HMAC key must be a dedicated logging key, never a JWT signing secret. Skip fingerprints altogether if request IDs or other correlation data already suffice.

## 14. Sanitizing Untrusted Data Before Logging

JWT headers, payloads, key IDs, iss, Authorization headers, and request values can all be attacker-controlled prior to verification. Logging them verbatim risks:

- Log injection via newlines, control characters, or field-spoofing strings.
- Log forging that misleads investigations.
- Log flooding via oversized strings or high counts of unique values.
- Cardinality explosion in metrics/traces.
- Exposing sensitive data via exception messages.

Mitigations:

1. Prefer mapped IDs from a trusted registry rather than logging raw issuers.
2. If logging key IDs, bound lengths, sanitize or safely encode, and mark them as untrusted values.
3. Escape control characters and use a structured logger with safe serialization.
4. Never concatenate request data directly into log lines.
5. Bound individual field sizes and total event size.
6. Keep raw tokens/headers/payloads out of exceptions and debug logs.
7. Never use attacker-supplied values as unbounded metric labels.

Do not treat parser success as proof that headers/payloads are trustworthy. Only claims surviving signature and policy verification may enter business logic; logging them must still obey data policy.

## 15. Correlation IDs and Tracing

Correlation IDs connect caller-visible responses with internal logs without leaking failure causes.

Recommended approach:

1. Gateway or API edge generates a request ID if the request lacks a trusted one.
2. If accepting a caller-supplied ID, validate format and bound length; never trust arbitrary values.
3. Attach the request ID to request context and propagate across services via defined trace propagation.
4. Return the request ID or trace ID publicly in response headers/bodies if permitted by the API contract.
5. Log the same ID across gateway, verifier, and resource servers.

Example:

~~~http
HTTP/1.1 401 Unauthorized
X-Request-ID: req-7f2a
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

The caller can share req-7f2a with support. Operations looks up logs by ID to view the internal reason code. There is no need to expose JWT_SIGNATURE_INVALID or key resolver internals in the response.

Never use request IDs as authentication credentials. Prevent callers from deliberately reusing IDs to overwrite or mix logs across different requests.

## 16. Severity, Sampling, and Log Rate Limiting

Not every token failure merits the same log severity:

| Scenario | Reference log level | Reason |
| --- | --- | --- |
| Missing token on protected endpoint | INFO or metric | May reflect normal client behavior. |
| Expired token / audience mismatch | INFO or WARN depending on rate | Typically client/config issue; watch for anomalous patterns. |
| Repeated invalid signatures or unknown issuer | WARN | Potential forged tokens or misconfiguration. |
| JWKS endpoint timeout | ERROR for dependency event, not necessarily per request | One dependency outage can affect many requests. |
| Private key exposure / anomalous key policy change | CRITICAL or security alert | Incident impacting trust boundary. |
| Unexpected internal error | ERROR | Requires investigation. |

These are reference levels. Severity must reflect impact and signal, not status code alone.

### 16.1. Preventing Log Storms

Attackers can send millions of invalid tokens to generate massive log volume. Controls:

- Rate-limit requests and throttle logs per source/route appropriately.
- Aggregate repeated events by reason code and time window.
- Sample common events while preserving anomaly/spike detection.
- Retain mandatory audit events for key/config changes and administrative actions.
- Never sample in a way that drops all evidence of a serious incident.

Metrics can count every request without storing a detailed log per request. Use low-cardinality labels such as service, environment, outcome, and reason category; never use arbitrary raw key IDs, sub, tokens, or IPs as labels.

## 17. Protecting Log Systems and Retention

JWT verification logs can hold metadata on issuers, key IDs, callers, IPs, and authentication behavior. Thus, logs themselves are data requiring protection.

- Enforce role-based and need-to-know access controls for log reading.
- Separate write, read, delete, and retention-admin permissions.
- Encrypt logs in transit and at rest per policy.
- Protect audit/security logs from unauthorized modification/deletion; consider immutable storage.
- Synchronize clocks across components for accurate investigation timelines.
- Set retention per legal, operational, and security requirements; do not retain indefinitely by default.
- Maintain deletion or pseudonymization workflows once retention purposes end.
- Audit access to sensitive logs and external log exports.

Do not paste full logs into tickets, emails, or support chats unnecessarily. When sharing, extract only needed fields and redact tokens, claims, IPs, or sensitive identifiers per policy.

## 18. Operational Metrics and Alerting

Logs explain individual events; metrics reveal trends and impact scope.

Reference metrics:

| Metric | Meaning |
| --- | --- |
| jwt_validation_requests_total | Total requests routed through verification. |
| jwt_validation_failures_total | Verification failures by reason category. |
| jwt_validation_duration_seconds | Verification latency. |
| jwks_fetch_requests_total | JWKS fetch/refresh attempts. |
| jwks_fetch_failures_total | JWKS fetch failures. |
| jwks_cache_age_seconds | Age of active JWKS cache. |
| jwt_unknown_kid_total | Unfound key ID occurrences. |
| jwt_revoked_key_rejections_total | Tokens blocked due to revoked keys/credentials. |

Labels should stay low-cardinality: service, environment, issuer profile ID, token profile, outcome, and reason category. Never use raw issuers, raw key IDs, sub, jti, request IDs, or tokens as labels.

### 18.1. Alert Signals

- Sudden spike in JWT_SIGNATURE_INVALID rate.
- Many nonexistent key IDs from a single request source.
- JWKS fetch failures or cache age exceeding threshold.
- Frequent unknown issuers appearing.
- Sharp jump in 401 rates following a rotation.
- Unusual KMS/HSM signing or verification latency spikes.
- Changes to key policies, JWKS URIs, or issuer metadata outside deployment windows.

Alerts must include service, environment, issuer profile, and runbook links. Never generate per-arbitrary-key-ID alerts, as attackers can trigger an alert flood.

## 19. End-to-End Example: Expired Token

Suppose a client calls an API with an expired access token.

**Caller receives:**

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
X-Request-ID: req-9a31
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "The access token is invalid or cannot be accepted."
}
~~~

**Internal log:**

~~~json
{
  "timestamp": "2026-11-16T10:20:30.125Z",
  "level": "INFO",
  "event": "jwt.validation.failed",
  "request_id": "req-9a31",
  "service": "orders-api",
  "environment": "production",
  "outcome": "rejected",
  "reason_code": "JWT_EXPIRED",
  "validation_stage": "claims",
  "issuer_profile_id": "customer-identity-prod",
  "token_profile": "access-token",
  "http_status": 401,
  "duration_ms": 3
}
~~~

The caller knows the token was rejected and can fetch a new one. Operations knows the internal reason is JWT_EXPIRED, plus which request and service handled it. Logs do not need to store the token, subject, or full claims.

## 20. End-to-End Example: JWKS Dependency Unavailable

Suppose a token carries a new key ID. The verifier tried refreshing from the trusted JWKS URI, but the endpoint timed out; the current cache lacks that key and has exceeded its trust window.

**Caller receives:**

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
X-Request-ID: req-4c88
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Authentication is temporarily unavailable. Please retry later."
}
~~~

**Internal dependency log:**

~~~json
{
  "timestamp": "2026-11-16T10:25:00.000Z",
  "level": "ERROR",
  "event": "jwks.fetch.failed",
  "request_id": "req-4c88",
  "service": "orders-api",
  "environment": "production",
  "issuer_profile_id": "customer-identity-prod",
  "dependency": "trusted-jwks",
  "reason_code": "JWKS_FETCH_FAILED",
  "failure_class": "timeout",
  "cache_state": "stale",
  "cache_age_seconds": 9200,
  "http_status": 503
}
~~~

The verifier rejects the request because it lacks a trusted key to verify with. It does not record the token as JWT_SIGNATURE_INVALID since signature verification could not occur. The caller does not need to know which internal endpoint or infrastructure failed.

## 21. End-to-End Example: Valid Token Lacking Scope

Suppose signature and claims are valid, yet the token lacks the required scope to delete an order.

**Caller receives:**

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
X-Request-ID: req-2b71
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "The access token does not grant permission for this operation."
}
~~~

**Internal log:**

~~~json
{
  "timestamp": "2026-11-16T10:27:11.500Z",
  "level": "INFO",
  "event": "authorization.denied",
  "request_id": "req-2b71",
  "service": "orders-api",
  "outcome": "denied",
  "reason_code": "AUTH_SCOPE_INSUFFICIENT",
  "token_profile": "access-token",
  "policy_id": "orders.delete",
  "http_status": 403
}
~~~

This event is not a JWT validation failure. The signature was valid; the denial occurred at the authorization policy layer.

## 22. Testing Responses and Logs

Tests must confirm both protocol behavior and non-leakage of sensitive data.

| Test case | Expected response | Log verification |
| --- | --- | --- |
| Missing bearer token | 401, challenge without error code | Do not log Authorization header; reason AUTH_HEADER_MISSING. |
| Malformed Authorization header | 400, invalid_request where appropriate | Log reason code, not raw header. |
| Malformed JWT | 401, invalid_token | Do not log token or payload. |
| Invalid signature | 401, invalid_token | Reason JWT_SIGNATURE_INVALID; do not log signature/signing input. |
| Wrong issuer/audience | 401, invalid_token | Log issuer profile ID/reason code, not full claims. |
| Expired token | 401, invalid_token | Reason JWT_EXPIRED, do not log full JWT. |
| Insufficient scope | 403, insufficient_scope | Authorization denied event, safe policy ID. |
| JWKS unavailable and cache stale | 503 per policy | Dependency event, cache age, and timeout; do not classify as bad signature. |
| Verifier config error | 500 | Reason VALIDATION_CONFIG_ERROR, no stack trace returned. |
| Request ID with newline/long string | Valid response ID or new ID | No log forging; field bounded/escaped. |
| JWT with huge key ID or control chars | 401 if invalid | Do not log raw value; do not cause unbounded cardinality. |
| Continuous burst of invalid tokens | Status per rate limit/policy | Logs aggregated/sampled, metrics still reflect trend. |

### 22.1. Automated Redaction Checks

Create tests using mock tokens containing an easily recognizable marker, such as DO_NOT_LOG_TOKEN_123, and send requests down every error path. Scan log outputs to verify that the marker, Authorization header, private key placeholders, and raw payloads never appear.

Check across:

- Application logs.
- API gateway/access logs.
- Reverse proxy/load balancer logs.
- Distributed traces and span attributes.
- Error reporting/crash telemetry.
- Audit exports and support systems.

Redacting only in the application logger is insufficient if a gateway or APM logs full headers.

## 23. Anti-Patterns to Avoid

| Anti-pattern | Risk | Mitigation |
| --- | --- | --- |
| Returning "signature invalid", "unknown key ID", "issuer not trusted" to callers | Leaks trust/key resolver internals and aids config probing. | Consolidate into invalid_token; keep reason codes in internal logs. |
| Returning 401 for JWKS/KMS timeouts | Causes pointless client token refreshes; hides dependency outage. | Classify as availability failure and use 503 per policy. |
| Returning 403 for expired tokens | Conflates authentication with authorization. | Use 401 for invalid tokens. |
| Logging full JWTs or Authorization headers | Turns logs into a replayable bearer credential store. | Never log tokens; use request IDs or fingerprints only when truly needed. |
| Logging raw exception messages | Can expose URLs, key IDs, claims, stacks, or input data. | Map exceptions to stable internal reason codes. |
| Logging unbounded raw key IDs, issuers, subjects | Log injection, PII exposure, cardinality explosion, and log flooding. | Map to trusted IDs, sanitize, truncate, and control logged data. |
| Using identical error bodies for all failures | Caller doesn't know whether to refresh token, add permissions, or retry. | Distinguish invalid token, insufficient scope, and dependency unavailable. |
| Logging every failure at ERROR | Alert fatigue and obscured real incidents. | Choose severity by impact and pattern. |
| Missing correlation IDs | Hard to join responses with multi-service logs. | Generate/validate request IDs and propagate via trace. |
| Exposing raw reason codes as public API contract | Leaks internals and hinders refactoring. | Decouple public error codes from internal reason codes. |

## 24. Design Checklist

**External Responses**

- [ ] Missing token, invalid token, insufficient permissions, and dependency failure are classified separately.
- [ ] HTTP statuses and Bearer challenges align with the protocol.
- [ ] invalid_token does not leak signature, issuer, key ID, or cache details.
- [ ] insufficient_scope exposes only permitted scope names.
- [ ] Dependency failures are not returned as invalid tokens.
- [ ] Responses contain no stack traces, internal URLs, secrets, or sensitive claims.
- [ ] Request/correlation IDs exist to aid investigation.

**Internal Logs**

- [ ] Include event name, timestamp, outcome, reason code, and validation stage.
- [ ] Include appropriate service/environment/issuer profile/token profile.
- [ ] Include request ID/trace ID and necessary dependency details.
- [ ] Never log JWTs, Authorization headers, refresh tokens, private keys, or HMAC secrets.
- [ ] Untrusted data is sanitized, escaped, and size-bounded.
- [ ] Never use attacker-controlled data as high-cardinality metric labels.
- [ ] Severity, sampling, and rate limits are defined.

**Operations and Testing**

- [ ] Logs enforce RBAC, retention, encryption, and access auditing.
- [ ] Metrics/alerts cover invalid signatures, unknown key IDs, JWKS outages, and stale caches.
- [ ] Tests cover 400/401/403/429/500/503 across appropriate scenarios.
- [ ] Tests confirm tokens and sensitive claims never appear in logs/traces.
- [ ] Runbooks exist for dependency outages, key rotation, and credential compromise.

## 25. Reference Standards

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer challenges, invalid_request, invalid_token, insufficient_scope, and status codes.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status semantics such as 400, 401, 403, 429, 500, and 503.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): standardized error response format.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): safe JWT verification, issuer/audience, and algorithm restrictions.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to exclude from logs, preventing log injection, and log protection.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): error handling and REST API security practices.

**Takeaway:** Callers need stable status codes and messages; operations needs structured reason codes and context. Use 401 for invalid tokens, 403 for valid tokens lacking permissions, and classify dependency outages separately. Never turn logs into a store of bearer tokens or private material.
