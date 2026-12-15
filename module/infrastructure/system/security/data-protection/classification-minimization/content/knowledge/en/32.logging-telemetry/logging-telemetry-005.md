# Do not log credentials

## Learning objectives

After completing this lesson, learners will be able to:

- Explain why **credentials (authentication information or access-granting secrets)** must never be written into application logs, security audits, HTTP access logs, traces, metrics, error reports, CI/CD outputs, or other telemetry systems.
- Identify credentials in many forms: passwords, PINs, OTPs, API keys, access/refresh tokens, bearer tokens, session cookies, OAuth authorization codes, client secrets, private keys, database credentials, connection strings, signed URLs, recovery codes, webhook secrets, as well as secrets inside headers, URLs, bodies, exceptions, or metadata.
- Distinguish an **identity reference** needed for investigation from a **credential value** that can be used to hijack access; recognize that partial masking or hashing is often **insufficient** if the secret can still be identified, guessed, correlated, or replayed.
- Build a **telemetry data contract** capturing only necessary observable fields, prioritizing **source-level allowlists**, restricting raw payloads, and applying classification and retention to logs/traces/metrics and downstream copies.
- Design **protection layers** across frontends, API gateways, Spring Boot, HTTP client/server middleware, databases/ORMs, job workers, tracing instrumentation, collectors/exporters, SIEMs, APMs, and CI/CD.
- Understand the limitations of **regex redaction**, log-level settings, field masking, secret scanning, sampling, encryption, and data loss prevention; apply them as **defense in depth**, not as substitutes for excluding secrets.
- Write Java/Spring Boot examples, structured logs, error handling, and audits geared toward **never logging credentials** and avoiding logging bodies, headers, or whole objects.
- Test using safe **synthetic sentinel secrets**, running unit/integration/end-to-end tests across JSON/headers/queries/cookies/exceptions/traces and verifying downstream telemetry.
- Design an **incident response process** when credentials have been logged: containment, rotation/revocation, scope classification, deleting or restricting copies, assessing downstream impact, and preserving minimal evidence.
- Apply risk matrices, checklists, case studies, and hands-on exercises to protect credentials across the entire data lifecycle.

## 1. What does “Do not log credentials” mean?

**Do not log credentials** is a design, implementation, and operational principle requiring that **values used to authenticate, prove authority, or obtain access** never be copied into systems meant solely for observing behavior—such as logs, traces, metrics, error reports, debug dumps, incident tickets, and telemetry pipelines.

Credentials differ from metadata about an authentication event. For example:

- `auth_result=DENIED`: authentication outcome info, typically safe to log when permitted and free of out-of-purpose sensitive data.
- `actor_ref=USER-TEST-01`: identity reference, still requires classification, IAM, and retention.
- `credential_type=API_KEY` or `auth_method=OAUTH2`: method category, useful for investigations.
- `Authorization: Bearer <actual token value>`: **credential**, must not be logged.
- `password=<user-entered value>`: **credential**, must not be logged.
- `X-Api-Key=<value>`: **credential**, must not be logged.

This is a requirement of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module: minimize data collection and copies, classify sensitive information, restrict access permissions, and design retention/deletion across the full lifecycle. **Logging a secret creates a copy of that secret** in a system with completely different readers and lifecycles from the authentication store.

> **Core rule:** If a value lets someone log in, sign, decrypt, call an API, or hijack a session, **never emit that value into telemetry**. Log the **event and outcome**, not the **secret proof used to gain permission**.

### 1.1. “Do not log” means more than hiding in the UI

An observability product might mask tokens in its dashboard display while **raw payloads have already been ingested, stored, replicated, or forwarded to other processors**. UI masking does not eliminate the stored copy.

Distinguish:

1. **Not captured:** the secret is never written into the event at all.
2. **Sanitized before send:** the secret is stripped at the source SDK/middleware before telemetry transport.
3. **Redacted at collector:** the secret may already have traversed the network/queues/buffers before reaching the collector.
4. **Masked only at view:** the raw secret still sits inside backend telemetry storage.
5. **Deleted after discovery:** remediating already-spread data, with no certainty all copies vanished without inventory/evidence.

The strongest posture is **never generating credential-bearing telemetry at the source**. Downstream redaction layers serve only as a second line of defense.

### 1.2. Why are credentials uniquely dangerous?

A stray record in logs affects privacy; a **valid credential** lets someone else:

- Log in or impersonate a user.
- Call APIs with a service's permissions.
- Read/modify/delete data, spawning new copies.
- Access databases, backups, secret managers, or cloud control planes.
- Maintain access long after an incident if tokens are long-lived.
- Escalate privileges via service identities or broad-privilege secrets.

Even expired credentials can leak **system internals, identities, key formats, session metadata, or correlation**. Never assume a token is safe to log simply because “it will expire soon”.

### 1.3. Logging is an independent data system

A log entry can traverse:

```text
Application logger
  -> stdout/stderr, local files or journald
  -> sidecar/agent
  -> collector/buffer/queue
  -> processing pipeline
  -> log store / SIEM / APM
  -> dashboard, alert, ticket, email
  -> archive, backup, vendor support
```

Each hop has its own **identities, encryption, retention, access, and copy controls**. Therefore, **credential leaks into logs** cannot be treated as a minor display flaw.

## 2. Classifying credentials and secrets commonly found in logs

| Group | Example | Where they accidentally appear | Desired handling |
|---|---|---|---|
| **Passwords/passphrases** | Login/password reset, DB passwords | HTTP bodies, validation errors, connection URLs | Do not capture value |
| **PINs/OTPs/recovery codes** | One-time verification codes, backup codes | Forms, SMS provider logs, exceptions | Do not log; protect input/delivery channels |
| **API keys** | `X-Api-Key` header, vendor SDK configs | Request dumps, client debugging, CI | Do not log; use credential reference only |
| **OAuth access tokens** | Bearer tokens | `Authorization` headers, client interceptors | Do not log full or partial tokens |
| **OAuth refresh tokens** | Refresh requests/responses | Bodies, OAuth client logs, caches | Do not log; tighter lifecycle since often long-lived |
| **Authorization codes** | OAuth callback `code` | Query strings, reverse proxy access logs | Do not record sensitive queries |
| **Client secrets** | OAuth client credentials | Token exchanges, config exceptions | Do not log/include in config dumps |
| **Session IDs/cookies** | `Cookie`/`Set-Cookie` | Gateways, tracing HTTP headers, HARs | Do not capture cookie values |
| **JWTs/PASETO/similar tokens** | Signed/encrypted auth tokens | Headers, URLs, gRPC metadata | Do not log raw tokens; review claims too |
| **Private keys** | PEM, SSH keys, TLS keys, signing keys | Exceptions, secret/config dumps | Never log any key material |
| **Database credentials** | Connection strings with user/password | Startup logs, ORM/driver errors | Separate/hide secrets, never log full URLs |
| **Cloud access keys** | Access keys/tokens, STS session secrets | Environment dumps, CLI output | Do not log; prefer short-lived identities |
| **Signed URLs** | URLs with signatures, tokens, expiries | Access logs, APMs, support tickets | Do not log full query strings |
| **Webhook secrets/signature material** | Shared signing keys, raw auth headers | Validation failure debugging | Do not log secrets; review signatures/headers |
| **Encryption key material** | Raw DEK, KEK, wrapped keys | KMS debugging, object logs | Never log key bytes or plaintext secrets |
| **mTLS private material** | Client certificates/private keys | TLS debug/config exports | Never log private keys; cert metadata per policy |
| **Device pairing/enrollment tokens** | Provisioning tokens | Mobile logs, installer output | Never log or attach to tickets |
| **Temporary elevated credentials** | JIT/PAM access tokens | Incident runbooks/terminal transcripts | Never store raw; log case and grant reference |

**Note:** Header/field names are only hints. Credentials can sit inside generic fields like `value`, `payload`, `data`, or deeply nested objects; field-name blacklist redaction alone is insufficient.

### 2.1. Reference IDs differ from secrets yet still need access restrictions

A `user_ref` or `service_ref` usually cannot authenticate by itself. However, it may be **personal data or an internal identifier** if linkable to people or systems. Log only when needed for investigation, prefer opaque refs, and restrict dashboards and retention.

### 2.2. Do not log JWTs even if their claims look useful

A JWT holds issuer, subject, scopes, expiry, and other claims. For auditing, generate metadata from the **verified authentication result confirmed by the verifier**—such as `actor_ref`, `auth_method`, `decision`, and `token_type`. Never log raw JWTs or assume “a JWT is just Base64” so it is harmless.

Do not log `jti` automatically if it could correlate sessions or be treated as a secret by another system. Evaluate against the data contract.

### 2.3. Hashing a credential does not make it safe to log

An unkeyed hash of a guessable secret (PIN, OTP, low-entropy token, password) remains vulnerable to **dictionary/offline guessing**. A deterministic fingerprint also links actions together.

If a special requirement demands linking events tied to a credential, prefer an **opaque issuance/reference ID generated on the authentication side**. Where keyed digests/HMACs are needed, require a security/privacy review covering secret scope, retention, and HMAC key management; **never hash and log by default**.

### 2.4. “Log only the last four characters” is not a universal rule

Some systems display a secret suffix to distinguish keys, yet for short secrets or predictable namespaces, suffixes help attackers guess values. Use a **server-issued key identifier** independent of the secret value; apply partial masking/suffixes only when explicitly designed and approved for a specific credential class, never as a telemetry default.

## 3. Threat model for credentials in telemetry

### 3.1. Assets to protect

- End-user passwords/OTPs/tokens.
- Service-to-service API keys/credentials.
- DB/backup/cloud credentials.
- KMS/private keys and key-grant tokens.
- OAuth refresh tokens or session cookies.
- Signed URLs/temporary download grants.
- Auth-related metadata linkable to individuals.

### 3.2. Actors and read paths

| Actor/access path | Can reach | Risk |
|---|---|---|
| Developer reading app logs | Stack traces, request dumps | Exposes live tokens despite lacking API/business access |
| SRE/SIEM analyst | Centralized logs across services/tenants | Larger blast radius than any single service |
| Log vendor/support | Backend telemetry, ticket/alert attachments | Crosses third-party boundaries |
| Compromised observability token | Search/export logs | Harvests credentials from historical logs |
| Build/CI runner | Job outputs, test artifacts | Secrets in pipeline logs/caches |
| Incident ticket recipients | Screenshots, pasted curls, log excerpts | Extra copies outside the log store |
| Backup admin | Log archives/snapshots | Data persists after source rotation |
| Employee with broad dashboard access | HTTP headers/traces | Indirect access to production |
| Attacker with leaked credential | APIs, databases, cloud resources | Account/system takeover, data exfiltration/tampering |

These are risk pathways—**do not assume anyone holding log read permissions abused them**. During investigations, separate permission exposure, confirmed secret presence, and confirmed misuse.

### 3.3. Trust boundaries

```mermaid
flowchart LR
    C[Client / Browser / Mobile] --> G[Gateway / WAF / Ingress]
    G --> A[Application API]
    A --> D[(Database / Auth Provider)]
    A --> H[HTTP Client / Vendor API]
    A --> L[App Logs / Trace SDK]
    G --> GL[Gateway Access Logs]
    H --> HL[Client Debug / Transport Logs]
    L --> P[Agent / Collector / Buffer]
    GL --> P
    HL --> P
    P --> S[(SIEM / APM / Log Store)]
    S --> X[Dashboard / Alert / Ticket]
    S --> B[(Archive / Backup / Vendor)]
```

Secrets can appear **at the source or in any exporter**. Placing a filter at the collector while leaving raw requests exposed in app loggers or gateways still leaves secrets exposed **in transit and in buffers**.

### 3.4. Protection goals to test

1. Never write raw credentials in client/server/gateway/HTTP client logs.
2. Keep credentials out of traces, attributes, baggage, and metric labels.
3. Never leak credentials via exceptions, query strings, or debug/verbose modes.
4. Confirm credentials stay absent from collector/raw buffers, tickets, SIEM, vendors, and archives within verified coverage.
5. Ensure redactor processing errors never fail open to raw dumps.
6. Maintain procedures to rotate/revoke and purge/restrict logs during incidents.
7. Run synthetic tests/negative cases proving secret capture is blocked.

### 3.5. Cascading attacks or failures

A log holds a valid refresh token -> log shipper sends it to SIEM -> dashboard has broad readers -> token is copied -> attacker calls APIs with the user's identity. Even if the source database was properly classified, **credential-bearing logs create a side door bypassing authorization boundaries**.

“Encrypting logs is enough” fails here: anyone authorized to read/decrypt logs still sees the secret value.

## 4. No-secret-capture policy: prevent before redact

### 4.1. Priority order

**(1) Never generate logs with secrets -> (2) log allowlisted structured metadata -> (3) strip at instrumentation sources -> (4) collector redaction as a secondary layer -> (5) DLP/secret scanning and incident response.**

If a telemetry schema only needs `method, route_template, response_status, duration, request_ref`, there is no reason to capture bodies/headers and try to redact hundreds of credential formats afterward.

### 4.2. Default-deny capture, allowlist fields

An appropriate telemetry event looks like:

```json
{
  "event": "authentication_attempt",
  "event_version": 2,
  "request_ref": "REQ-TEST-084",
  "service": "identity-api",
  "route_template": "/api/login",
  "method": "POST",
  "outcome": "DENIED",
  "reason_code": "INVALID_CREDENTIAL",
  "auth_method": "PASSWORD",
  "duration_ms": 41,
  "policy_ref": "auth-logging-v3"
}
```

The event **omits passwords, raw usernames/emails when unneeded, bodies, headers, cookies, tokens, and full URL queries**. When an actor/device reference is needed, add fields strictly by purpose and classification rather than dumping whole requests.

### 4.3. Deny sensitive field classes

Fields prohibited by default:

- `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- `X-Api-Key` and custom auth headers.
- `password`, `passphrase`, `pin`, `otp`, `recovery_code`, `secret`, `client_secret`.
- `access_token`, `refresh_token`, `id_token`, `authorization_code`, `session_id`.
- `private_key`, `key_material`, `credential`, `signed_url`.
- Full HTTP bodies or raw GraphQL variables.
- Query strings holding tokens, OAuth codes, or signatures.
- JDBC/connection strings containing passwords.
- Environment/config dumps, CLI outputs, and exception objects containing secrets.

This list is non-exhaustive: credentials can reside in arbitrary fields. **Allowlist what must be logged** instead of relying on blacklists.

### 4.4. Data that may be logged under review

| Field | Benefit | Condition/limit |
|---|---|---|
| `event_type` | Distinguish actions | Controlled enum |
| `request_ref` | Correlation | Opaque random, not a secret |
| `route_template` | Observe endpoints | No full paths with user info |
| `status_code` | HTTP errors | No raw responses |
| `duration_ms` | Performance | Do not add PII labels |
| `auth_method` | Auth analysis | No raw credentials |
| `reason_code` | Failure triage | Bounded code, no user input |
| `principal_ref` | Purpose-bound auditing | IAM, classification, retention |
| `session_event_ref` | Permitted correlation | No raw session tokens |
| `policy_version` | Trace decisions | Bounded metadata |
| `recipient_class` | Egress review | No signed URLs |
| `error_class` | Error category | Bounded enum, no raw exception messages |
| `dependency_ref` | Upstream dependency | No connection strings |
| `secret_ref` | Key/secret manager ref if needed | Name must not leak sensitive info; restrict access |
| `trace_id/span_id` | Correlation | Never embed secrets in IDs |

### 4.5. Never log full URLs by default

Query strings can hold:

```text
/oauth/callback?code=<SYNTHETIC_CODE>&state=<SYNTHETIC_STATE>
/download?signature=<SYNTHETIC_SIGNATURE>&expires=...
/reset-password?token=<SYNTHETIC_TOKEN>
```

If access logs write full request targets or tracing records `url.full`, credentials leak. Prefer `route_template` and drop queries. Some paths also embed tokens: enforce **route templating and path pattern checks**, not just stripping after `?`.

### 4.6. Never log raw requests/responses “to debug briefly”

Debug modes can auto-trigger on errors and ship extra payloads to APMs. A `logFullRequestOnError=true` flag is an anti-pattern wherever credential-bearing requests exist. Switch to **diagnostic metadata mode**: status, endpoint template, safe error code, latency, upstream service, and synthetic reproduction.

## 5. Logging contracts apply across all environments

### 5.1. Both production and staging can hold secrets

Staging/test environments may connect to real vendors or hold live access tokens, test user credentials, CI secrets, or production-derived snapshots. Never relax protections merely because an environment is named `dev` or `staging`.

### 5.2. Event schemas should be versioned

```yaml
telemetry_contract_ref: auth-event-v3
purpose_ref: security_observability
classification_ref: CONFIDENTIAL_METADATA
owner_ref: identity_security
allowed_fields:
  - event_type
  - event_version
  - service_ref
  - request_ref
  - route_template
  - method
  - response_status
  - auth_method
  - outcome_code
  - policy_version
  - duration_ms
disallowed_content_classes:
  - RAW_CREDENTIAL
  - HTTP_BODY_RAW
  - AUTH_HEADER_VALUE
  - COOKIE_VALUE
  - FULL_QUERY_STRING
  - PRIVATE_KEY_MATERIAL
  - CONNECTION_STRING_SECRET
unknown_fields: REJECT_FOR_TELEMETRY
collector_controls:
  secondary_redaction: true
  on_redactor_failure: DROP_UNSAFE_EVENT
downstream:
  allowed_sinks:
    - internal_security_telemetry
  retention_policy_ref: approved_auth_telemetry_schedule
  raw_payload_storage: false
policy_version: 3
```

This is a **hypothetical contract**, not self-executing syntax for a logging framework or vendor. `on_redactor_failure` must be implemented architecturally so it never falls back to raw logs.

### 5.3. Event data classification levels

- `event_type`, status, and duration can be ordinary metadata.
- `principal_ref` and IP/device references can link to individuals and require proper classification.
- `auth failure counts` for tiny cohorts can reveal private behavior.
- Credential values must stay outside event contracts regardless of classification.
- Trace/span identifiers still carry correlation risk and retention policies.

Never equate “metadata” with anonymous.

### 5.4. Log levels are not access controls

Setting `INFO` instead of `DEBUG` reduces logs, yet libraries may log raw values at `WARN/ERROR`; exception handlers may print bodies even with debug off; APM auto-instrumentation bypasses the logger. **Inspect content paths and test** rather than relying solely on log levels.

### 5.5. Handling collection failures

If the telemetry collector fails, the app may buffer in local files or a retry queue. Never allow fallback to “dump full request/headers for debugging”. Design to:

- Drop/suppress unsafe events.
- Retain bounded counters or error codes.
- Alert on telemetry pipeline health.
- Protect buffers and enforce TTLs.
- Never dump secrets to stderr or panic dumps.
- For mandatory audits, define risk-based failure policies without using credential values as evidence.

## 6. Discovering log emission points in a request

### 6.1. Trace which layers data traverses

```mermaid
flowchart TD
    A[Login / token request] --> B[Browser / Mobile SDK]
    B --> C[CDN / WAF / Ingress]
    C --> D[API Gateway]
    D --> E[Spring Boot Filter / Interceptor]
    E --> F[Controller / Validation]
    F --> G[Authentication Provider]
    G --> H[HTTP Client / Database]
    E --> I[Application Logger]
    F --> I
    G --> I
    H --> I
    C --> J[Access Logs / Security Events]
    D --> J
    E --> K[Trace / APM SDK]
    H --> K
    I --> L[Collector / SIEM]
    J --> L
    K --> L
    L --> M[Alert / Ticket / Archive]
```

Every layer can emit telemetry invisible to controller developers. Inspect **actual configurations and exported payloads** at every layer.

### 6.2. Source-to-sink inventory

| Source or middleware | Where secrets can appear | Mitigation |
|---|---|---|
| Frontend console logger | Form inputs and network errors | Never log passwords/tokens; disable body capture |
| Browser network instrumentation | Headers, queries, storage/session | Header denylist + URL attribute allowlist |
| API gateway/WAF | Full URLs, headers, samples | Strip queries/bodies/auth headers per policy |
| Spring Security | Auth exceptions, principal details | Safe outcome/reason codes, no full tokens |
| Servlet filters | Wrappers dumping bodies/headers | Never enable raw body logging on auth routes |
| Controllers/services | `toString()` on DTOs/entities | Log minimal structured fields |
| Validation layer | Rejected values in error messages | Bounded field/error codes |
| HTTP clients | Request/response logging | Do not capture auth headers/bodies |
| OAuth clients | Token response debugging | Never log access/refresh tokens |
| JDBC/ORM | SQL bind values/connection strings | Disable sensitive bind logging |
| gRPC interceptors | Metadata, messages | Explicit safe metadata schema |
| GraphQL loggers | Queries + variables | Do not log raw variables; bounded operation metadata |
| Queue/event consumers | Raw messages/callback exceptions | Minimal event schema, reject payload dumps |
| Tracing/APM | `http.request.header.*`, `url.full`, baggage | Filter at source and export |
| Metric exporters | Customer/user/token labels | Low-cardinality allowlists |
| CI/CD runners | stdout, env, commands | Secrets manager/workload identity, no env dumps |
| Crash/core dumps | Memory containing secrets | Access/policy/retention controls; disable when unneeded |
| Log collectors | Transform buffers/failed events | Reject unsafe fields, restrict buffers |
| Alerts/tickets | Pasted raw log excerpts | Safe templates, no raw event attachments |

### 6.3. Check auto-capture and sampling

Some APM agents auto-capture HTTP headers, query strings, SQL statements, or error context. Sampling cuts event volume, yet **does not guarantee secrets are excluded**: a single sampled request still leaks credentials. Restrict content **before sampling/export**.

### 6.4. Registering sensitive endpoints

Login, token issue/refresh, password reset, API key creation/rotation, secret retrieval, signed downloads, and webhook auth endpoints handle sensitive inputs. However, setting a rule “do not log bodies on `/login`” alone is insufficient: credentials pass through other endpoints, middleware, and URL queries.

**Enforce a global default-deny on credential capture**, supplemented by endpoint-specific safeguards.

## 7. HTTP cases that commonly leak credentials

### 7.1. Authorization headers

Never log `Authorization` or `Proxy-Authorization` values. When a gateway/Spring interceptor needs to record the scheme, log `auth_scheme=BEARER` resolved by a trusted parser without keeping the raw token.

Never print all headers to debug CORS or retries; headers carry cookies, custom API keys, and signed claims.

### 7.2. Cookies and session IDs

`Cookie` and `Set-Cookie` hold session cookies and sensitive tracking data. Log `cookie_present=true` if genuinely needed, never cookie values. When rotating sessions after login, log only `SESSION_REISSUED` with a safe session event reference if applicable.

### 7.3. Query strings and paths

- OAuth callback codes.
- Password reset tokens.
- Signed file access queries.
- CSRF/state tokens in URLs or redirects.
- Legacy API key query parameters.

Access log templates must avoid `request_uri` with full queries. If paths embed secrets, use route templates/normalized paths.

### 7.4. Raw bodies

Passwords/PINs in JSON/form-urlencoded/multipart payloads, OAuth refresh token bodies, webhook secrets, and private key uploads get logged when:

- Controllers log DTOs.
- Filters buffer and dump bodies for debugging.
- API gateways enable request sampling.
- Exception handlers print rejected values.
- Test frameworks attach raw HTTP transcripts.

Never rely on “redact the `password` field and log everything else” as your primary design; nested/encoded payloads or differently named fields will slip through.

### 7.5. Response bodies are dangerous too

Auth/token endpoints **return access/refresh tokens**, and API key creation displays a secret once. A middleware rule to “log responses on non-2xx” can record tokens on partial errors or exceptions. By default, **never capture raw response bodies**, across 2xx, 4xx, or 5xx statuses.

### 7.6. Error responses

A good response returns a generic error code and correlation reference:

```json
{
  "error": "AUTHENTICATION_FAILED",
  "request_ref": "REQ-TEST-084"
}
```

Never echo passwords/tokens/recovery codes in debug responses, and never turn user-supplied error descriptions directly into log fields.

## 8. Structured logging is safer than full-object logging

### 8.1. Common anti-patterns

```java
// DO NOT USE: toString() may contain passwords or tokens.
log.info("Login request {}", loginRequest);

// DO NOT USE: headers may hold bearer/session credentials.
log.debug("Headers {}", request.getHeaderNames());

// DO NOT USE: exception context may retain request bodies.
log.error("Auth failed: {}", rawRequestBody);
```

These snippets are **anti-patterns to spot**, never code to deploy to production.

### 8.2. Contract-driven structured events

```java
// Illustrated with SLF4J; requestRef must be an opaque trusted ID.
log.info(
    "event={} route={} outcome={} reason={} requestRef={}",
    "authentication_attempt",
    "/api/login",
    "DENIED",
    "INVALID_CREDENTIAL",
    safeRequestRef
);
```

Characteristics:

- Does not pass raw `LoginRequest`.
- Bounded event/reason enums.
- Route template, not full URL.
- Controlled `requestRef` generated by the app/observability layer.
- Does not pass `Throwable` if exception messages/causes could hold credentials.

### 8.3. Why keep user input out of log messages?

Log injection lets caller-supplied text insert newlines, forge fields, or break parsers. When an approved user-supplied field must be logged, enforce length caps and proper encoding. Credentials, however, **must never be logged even if escaped**.

### 8.4. Correlating without exposing tokens

Never use raw JWTs, session IDs, or API keys as `correlation_id`. Generate or validate controlled request trace context, enforce format rules, and reject arbitrary user-supplied high-cardinality IDs. To link auth events, use a **server-issued opaque session event reference** that grants zero authentication power.

### 8.5. Do not log object trees

A `UserEntity` or `SecurityContext` can contain credential fields, password hashes, authorities, auth details, source IPs, and other sensitive fields. Never call `toString()` on entire objects “for convenience”. Use dedicated explicit safe field extraction.

## 9. Spring Boot: safe design examples

### 9.1. Credential DTOs must never be serialized to loggers

```java
import jakarta.validation.constraints.NotBlank;

public record LoginRequest(
    @NotBlank String username,
    @NotBlank String password
) {}
```

**This DTO is business input**, not a telemetry payload. Never use a Lombok-generated `toString()` of a login DTO for logging. Never place passwords into `MDC`, exception contexts, or custom tracing attributes.

### 9.2. Controllers log only safe outcomes

```java
@RestController
@RequestMapping("/api/auth")
final class AuthenticationController {
    private final AuthenticationService authenticationService;

    AuthenticationController(AuthenticationService authenticationService) {
        this.authenticationService = authenticationService;
    }

    @PostMapping("/login")
    ResponseEntity<LoginResponse> login(
            @Valid @RequestBody LoginRequest request) {
        // AuthenticationService is a domain abstraction in this example.
        AuthenticationOutcome outcome =
            authenticationService.authenticate(
                request.username(), request.password());

        // Deliberately do not log request.username()/password(),
        // response tokens, full authentication result or exception body.
        auditAuthenticationEvent(
            "PASSWORD", outcome.safeReasonCode(), outcome.isSuccessful());

        return outcome.toSafeHttpResponse();
    }

    private void auditAuthenticationEvent(
            String method, String reason, boolean success) {
        // Real implementation must enforce typed/allowlisted fields,
        // correlation ID, security ownership and retention.
    }
}
```

This is **Spring Boot–style pseudocode**, not a complete set of beans or production-ready authentication. Real implementations require rate limits, lockout/abuse controls, proper session/token issuance, CSRF/cookie handling, exception mapping, and audit outcome semantics. None of those require logging passwords/tokens.

### 9.3. Typed safe event objects

```java
public enum AuthDecision {
    ALLOW,
    DENY,
    CHALLENGE
}

public enum AuthFailureReason {
    INVALID_CREDENTIAL,
    EXPIRED_SESSION,
    RATE_LIMITED,
    ACCOUNT_POLICY_DENIED,
    UNKNOWN
}

public record AuthenticationAuditEvent(
    String requestRef,
    String routeTemplate,
    String authMethod,
    AuthDecision decision,
    AuthFailureReason reason,
    String policyVersion
) {}
```

Enums **bound what gets logged**. Never add `String rawMessage` or `Object requestPayload` to an audit event, as they are easily misused later.

### 9.4. Loggers accept only safe events

```java
public interface AuthenticationAuditSink {
    void record(AuthenticationAuditEvent event);
}

public final class SafeAuthenticationAuditor {
    private static final Logger log =
        LoggerFactory.getLogger(SafeAuthenticationAuditor.class);

    public void record(AuthenticationAuditEvent e) {
        log.info(
            "event=auth_attempt requestRef={} route={} " +
            "method={} decision={} reason={} policyVersion={}",
            e.requestRef(),
            e.routeTemplate(),
            e.authMethod(),
            e.decision(),
            e.reason(),
            e.policyVersion()
        );
    }
}
```

This shows a metadata-logging layer; real implementations must validate that `requestRef`, `routeTemplate`, and `policyVersion` come from trusted/bounded sources. **Never expand the event with credential values** while debugging.

### 9.5. Safe exception handling and messaging

```java
// Illustrative pattern; do not log raw exception messages from auth providers.
@ExceptionHandler(AuthenticationException.class)
ResponseEntity<Map<String, String>> onAuthenticationFailure(
        AuthenticationException ex) {
    String requestRef = safeRequestRefProvider.current();
    safeAudit.record("authentication_failure",
                     "INVALID_CREDENTIAL", requestRef);

    return ResponseEntity.status(401).body(Map.of(
        "error", "AUTHENTICATION_FAILED",
        "request_ref", requestRef
    ));
}
```

If an exception message/cause could contain credentials or JDBC URLs, **do not log `ex` directly without review**. Preserve investigability using safe reason codes, error classes, trace references, and restricted debugging workflows.

### 9.6. Keep credentials out of MDC

Mapped Diagnostic Context (MDC) attaches fields to every log line in a request. Placing `Authorization` or `session_id` into MDC puts the secret into **every `INFO`/`WARN`/`ERROR` log**.

MDC should carry only **opaque correlation refs**, permitted tenant refs, and bounded event fields. Across thread pools or async pipelines, clean up/propagate context properly to prevent metadata leaking between requests; never propagate raw security tokens as tracing baggage.

## 10. Limitations of Logback masking and regex redaction

### 10.1. Output-layer masking is only a secondary barrier

A Logback converter or encoder can redact certain patterns. Yet once the app builds a log event containing a password, that secret still sits in memory queues/async appenders or sinks bypassing that converter.

Prefer **safe DTOs + explicit structured logs**, using masking afterward only when policy permits.

### 10.2. Why regex easily misses secrets

Credentials can:

- Appear inside nested JSON, XML, URL-encoded, multipart, or binary/protobuf payloads.
- Use keys other than `password`, such as `pwd`, `authorization_value`, or `payload`.
- Be split across chunks, escaped, or Base64-encoded.
- Appear inside stack traces produced by third-party libraries.
- Sit in headers with different casing.
- Appear inside signed URLs or DB connection URLs with query parameters.
- Be printed via custom `toString()` methods.
- Follow new vendor/SDK formats unknown to existing rules.

Regex produces **false negatives** as well as false positives. Never call regex redaction an absolute guarantee.

### 10.3. Collector redaction failures

If a redactor fails or the pipeline overloads, never fail open by shipping **raw events** without corresponding blocks. Options include:

- Drop unsafe events and increment a safe counter.
- Quarantine under policy in a restricted store if investigation is truly needed, never auto-ingesting.
- Pause optional diagnostic logging.
- Alert on collector health.
- Fail tests/deployments if mandatory redaction configs are inactive.

Availability/observability trade-offs require risk review; **never make failing open with raw secrets the default**.

### 10.4. Field-level denylists for defense in depth

Systems may add filters stripping `authorization`, `cookie`, `set-cookie`, and common secret fields. Never treat the presence of such a filter as permission to enable raw request body logging.

### 10.5. Do not copy sample regexes blindly across systems

Regexes can mask field names by mistake, miss nested content, or break on structured renderers. Maintain a **synthetic test corpus/contract**, inspect outputs at the **final sink**, and update rules whenever SDKs/schemas change. Never place real secrets in test fixtures.

## 11. HTTP server filters, access logs, and reverse proxies

### 11.1. Body-logging middleware is high risk

In Spring Boot, debug middleware often wraps requests/responses and dumps bodies. Login, token, and secret-rotation endpoints carry secret values. Never build a generic filter that logs every body and merely strips a field named `password`.

### 11.2. Never enable request debug dumps on security endpoints

Features/framework settings to review:

- Servlet request logging filters.
- HTTP trace/actuator exposure.
- Gateway request/response logging.
- WAF request sampling/body inspection logs.
- Server/ingress access logs.
- Service mesh sidecar logs.
- Response interceptors.
- Security framework debug traces.

Exact class names and behavior vary by Spring/framework version. **Inspect actual configurations and emitted payloads** rather than assuming one flag shuts off all logging paths.

### 11.3. Spring WebFlux/reactive

Reactive request/response bodies are streams; debug hooks can tap bodies and log data on retries/errors. Context propagation can attach secrets to Reactor contexts/tracing. Restrict capture via event schemas rather than materializing full bodies into error logs.

### 11.4. Proxy access logs

Many access log formats record **full request targets** (path + query), user info, or headers when configured. For OAuth callbacks/signed URLs, queries hold secrets.

Configure **token-stripped routes/paths, method, status, duration, and request ref** per proxy capabilities; verify exact syntax against vendor/version. If a proxy cannot template paths fully, consider **omitting sensitive URLs** and logging safe endpoint categories.

### 11.5. Never put signed URLs in logs

A pre-signed object URL with signature/expiry acts as a download capability throughout its lifetime. Never print full URLs in responses/debug/traces/tickets. Record non-privileged `object_ref` or `download_request_ref` values, controlling lifetime and readers.

## 12. HTTP clients, OAuth, and service-to-service calls

### 12.1. Client-side interceptors

Request-logging interceptors in Feign, RestTemplate, WebClient, OkHttp, or other clients can print `Authorization` headers and token exchange bodies. Enforce a **request summary allowlist** or disable body/header logging on credentialed clients.

Disabling inbound server logs alone is insufficient, as outbound clients can log tokens sent to vendors.

### 12.2. Safe outbound audit example

```java
// Do not record headers, URL queries, request bodies, or response bodies.
log.info(
    "event=upstream_request targetService={} operation={} " +
    "result={} latencyMs={} requestRef={}",
    "payments-provider",
    "token_exchange",
    "SUCCESS",
    elapsedMs,
    safeRequestRef
);
```

`targetService` and `operation` should be bounded identifiers from reviewed code/config, not raw user inputs. Token exchange responses routinely **return access/refresh tokens**; never print response bodies on success or failure.

### 12.3. Exceptions can embed HTTP requests

Some clients embed URLs, response bodies, and headers inside exception messages. Never log raw `exception.toString()` or serialized exceptions without knowing their contents. Log **error type, upstream name, bounded status/error code**, and request ref. If stack traces are needed, verify throwables carry no secrets and sinks have appropriate access controls.

### 12.4. Webhooks and signature headers

Webhook validation failures tempt developers to print raw headers, secrets, or signatures for comparison. Log `signature_present`, `signature_algorithm`, `verification_result`, and event reference instead; never log shared secrets or auto-capture full payloads.

### 12.5. mTLS and client certificates

Certificate subjects or fingerprints can help audit mutual TLS, yet **private keys must never be logged**; certificate metadata can still identify organizations or devices and requires access control. Low-level TLS debugging can emit extensive session and device details, so enable it only under approval and without dumping secret material.

## 13. Databases, ORMs, and connection strings

### 13.1. SQL bind parameters can be credentials

An illustrative query:

```sql
SELECT id
FROM api_clients
WHERE client_ref = ?
  AND secret_hash = ?;
```

Logging SQL templates can help diagnostics in some scenarios, yet logging **bind parameter values** exposes credentials, tokens, emails, phones, or secret hashes. Never enable broad bind-value logging in production.

### 13.2. ORM debugging is not inherently safe

Hibernate/JPA, MyBatis, or JDBC wrappers can log SQL and parameter values when logger/trace levels are raised. Review per library/version, **especially on query/token tables, auth providers, password resets, and secret repositories**.

### 13.3. Connection URLs containing passwords

```text
jdbc:exampledb://db.internal:0000/app?user=<SYNTHETIC_USER>&password=<SYNTHETIC_SECRET>
```

Some configs keep passwords out of URLs, yet config dumps and error messages still pose risk. Use secret managers/workload identities where supported; on connection errors, log **dependency ref, sanitized error code, and retry context**, never the full DSN.

### 13.4. Security-related DB values

Password hashes are **sensitive values** and must not be logged, even though they are not plaintext passwords. Token verification hashes can act as stable identifiers or enable guessing if tokens are weak. SQL audits must not duplicate hashes/secrets outside credential stores.

### 13.5. Migration/backup scripts

A CLI command passing a password on the command line can appear in process lists, terminal history, and CI logs. Avoid command-line secrets, use protected credential input mechanisms, and inspect stdout/stderr. Backup/database dumps must never be printed to standard output where log shippers capture them.

## 14. Distributed tracing, OpenTelemetry, and APM

### 14.1. Traces are stored data, not just “technical breadcrumbs”

A trace spans gateways, Spring Boot, HTTP clients, databases, and queues. Even if application logs omit credentials, **auto-instrumentation** can attach:

- `http.request.header.authorization` or custom auth headers.
- `http.response.header.set_cookie`.
- `url.full` or request targets containing query tokens.
- `db.query.text` and query parameter values.
- `exception.message`, `exception.stacktrace`.
- `messaging.message.body` or message attributes.
- `rpc.request.metadata.*` and gRPC auth metadata.
- Custom attributes holding raw JWTs, API keys, or session IDs.
- Baggage/trace state holding user-controlled input.

Exact attribute names vary by instrumentation and semantic conventions version. Verify **what attributes are actually generated and exported**.

### 14.2. Baggage is not a secret vault

Distributed tracing baggage can propagate **across services and trust boundaries**. Never use baggage to pass passwords, JWTs, session cookies, API keys, or raw customer contacts. When correlation is needed, use opaque trace IDs and reviewed bounded routing/operation fields.

### 14.3. Allowlist tracing attributes

Safe trace event example:

```json
{
  "span_name": "POST /api/auth/login",
  "trace_ref": "TRACE-TEST-071",
  "service_ref": "identity-api",
  "operation_ref": "authenticate",
  "http_route": "/api/auth/login",
  "http_method": "POST",
  "http_status": 401,
  "auth_result": "DENIED",
  "duration_ms": 42
}
```

Never store `url.full` or headers/raw bodies if they can carry credentials. `trace_ref` is an illustrative opaque ID; in real systems generate trace IDs via standard libraries without embedding secrets.

### 14.4. Span events on exceptions

Auto-instrumented exception spans can record messages/stack traces. If an SDK or HTTP client exception carries raw responses/tokens, redacting in the app logger **does not affect the span exporter**. Deploy **exception event scrubbers/source filters** or log only controlled error codes/classifications, and test in the APM sink.

### 14.5. Sampling does not replace redaction

Sampling 1% of 1 million requests still exports credentials from thousands of requests. Whenever traces are recorded, **every exported trace must comply with content policy**, never relying on probability (“it will rarely occur”).

### 14.6. Context propagation and async

Spring Boot, Reactor, `CompletableFuture`, Kafka headers, and gRPC contexts propagate identity/tracing metadata. Never insert `Authorization` into propagation context just for easier service debugging. Authorization tokens belong in dedicated auth channels, never in log contexts, MDC, or baggage.

### 14.7. APM vendors and data residency

When exporters ship traces to third parties, govern **recipients, purpose, location, retention, subprocessors, access, and deletion** per policy. Blocking secret capture at the source cuts risk far better than “we have a DPA so we can send raw tokens”.

## 15. Metrics must not become credential stores

### 15.1. Metric labels store secrets long-term and spread widely

A dangerous metric line:

```text
auth_attempts_total{token="<SYNTHETIC_TOKEN>",route="/api/login"} 1
```

If a token enters a label:

- The value sits inside time-series databases.
- Collectors and remote-write targets receive copies.
- Dashboards/alerts expose series names.
- High cardinality inflates memory and cost.
- Secrets can leak via federation or debug metric endpoints.

**Never use credential values as labels**, even if tokens expired or appeared in only one scrape cycle.

### 15.2. Design low-cardinality dimensions

```text
auth_attempts_total{service="identity",method="password",outcome="denied"} 1
auth_failures_total{reason="invalid_credential"} 1
credential_rotation_events_total{credential_class="service_api_key",outcome="success"} 1
```

Dimensions belong to small approved enums/sets. If a metric includes `principal_ref`, `client_id`, or IP, assess cardinality/privacy and consider moving to access-restricted audits instead of metrics.

### 15.3. Metric exemplars and trace links

Exemplars point to trace IDs; while trace IDs themselves are not tokens, they lead to traces that could hold sensitive data if mis-instrumented. Audit both exemplar exports and trace viewing permissions.

### 15.4. Never log secret fingerprints in metrics

Putting a hash or last-four characters of an API key into a label both increases cardinality and builds long-term linkage. To measure per-client usage, use an approved **opaque client reference** in a restricted sink—never key material or direct derivatives of key values.

### 15.5. Logging metric collector errors

A failing exporter can log the entire failed metric payload. If metrics already carried secrets, error logs become a second copy. Enforce fail-safe handling and schema contracts at collectors.

## 16. Frontend, mobile, desktop, and browser telemetry

### 16.1. Do not assume secrets live only on the backend

Credentials appear in:

- Browser consoles logging form states/values.
- Session replays and DOM captures.
- Frontend error boundaries.
- Network inspector plugins and HAR files.
- Browser extensions with page-read permissions.
- Mobile crash reports, analytics events, debug build logs.
- Desktop app logfiles and local diagnostic bundles.
- `localStorage`/`sessionStorage`/IndexedDB/session caches.
- Client-side performance traces.
- Support screenshots or attachments.

Disabling backend logging **does not reduce** these copies.

### 16.2. Password/OTP/API key forms

Frontend telemetry should record only action summaries like `form_submit_attempt`, `validation_error_code`, `result`, and latency. Never attach full form state, keystroke events, or DOM snapshots with input values.

For session replay, **mask/exclude sensitive controls at the source SDK** and verify with real captures rather than trusting CSS class names alone. Credential inputs are not always `type=password`—for instance, API keys pasted into `<textarea>` fields.

### 16.3. Mobile debug logging

Debug builds often attach network interceptors logging full headers/bodies that later ship via crash collectors. Restrict by build type, policy, and schema; **never put real credentials into test logs even on debug builds**. Use synthetic/test environments and controlled error codes for reproduction.

### 16.4. HAR files and support tickets

HAR files hold cookies, `Authorization` headers, signed URLs, form data, and request headers. Before asking customers for HARs, provide **controlled collection instructions, sanitization mechanisms, purpose, storage, and retention**. Prefer minimized browser telemetry or synthetic reproduction when sufficient.

A “redacted screenshot” does not guarantee metadata/attachments are clean. Never paste raw HARs into chats/tickets by default.

### 16.5. Browser redirects and OAuth codes

Access logs and analytics can capture full callback URLs containing authorization codes or state. Design callback routing and observability to drop queries and avoid sending full callback URLs to third parties. Impact depends on flow and TTL, yet **never treat short-lived codes as harmless**.

## 17. Messaging, event buses, async jobs, and DLQs

### 17.1. Message bodies are not log events

A worker may receive a message carrying a temporary grant token or signed URL. When a handler throws, consumer logging wrappers often print the full message for debugging—turning **business payloads** into **telemetry copies**.

If a message genuinely must carry a credential, protect the channel and lifecycle per the threat model, and **never log payloads**. Consider passing secret references/token exchange scopes instead of raw long-lived credentials through brokers.

### 17.2. Outboxes and CDC

An outbox event `CredentialRotated` needs only `credential_ref` (opaque, non-secret), `rotation_event_ref`, `result`, and timestamps. Never emit old/new key values into Kafka/CDC “to sync services”. Likewise, database CDC on token tables before/after updates can expose ciphertexts or hashed secrets; review connector payload permissions and capture filters.

### 17.3. Dead-letter queues and retries

DLQs retain failed raw messages longer than primary queues. If logging pipelines route full messages into DLQs, credentials linger even longer. Require:

- Minimal or source-redacted payloads.
- Retry/DLQ TTLs/retention.
- IAM, encryption, owners, and replay policies.
- Not printing failed bodies during DLQ reviews.
- Backlog alerts using safe counters.
- Deletion/rotation procedures when credentials are found.

### 17.4. Queue headers can also be secrets

Headers may hold `Authorization`, sessions, signed attributes, or broker credentials. Never attach full headers to logs or trace events; keep only allowlisted correlation metadata.

### 17.5. Job arguments, schedulers, and batch jobs

Scheduled tasks can receive CLI flags holding secrets. Scheduler dashboards and job audits often save arguments. Prefer secret manager references or authenticated workload identities; never put secrets into command lines, job names, task labels, or alert titles.

## 18. CI/CD, tests, terminals, and crash diagnostics

### 18.1. Secrets in pipeline outputs

Build/test/deploy/backup jobs can:

- Print environment variables.
- Echo commands containing tokens.
- Display dependency manager configs holding credentials.
- Log failed HTTP requests with `Authorization`.
- Emit test reports containing input values.
- Package raw dumps into artifacts.
- Print database URLs in exceptions.
- Retain credentials in runner caches or terminal transcripts.

Never rely on CI **mask known secret values** features as a primary defense: generated secrets, URL-encoded values, Base64/chunked outputs, or runtime API tokens often evade detection.

### 18.2. Anti-pattern

```bash
# DO NOT RUN in jobs with real credentials.
printenv
set -x
cat application-secrets.yml
echo "Authorization: Bearer <TOKEN_VALUE>"
```

These lines illustrate **behavior to avoid**, not commands to execute. Enabling shell `xtrace` exposes secret-bearing arguments.

### 18.3. Safer design

- Fetch secrets on demand via secret managers/workload identities.
- Avoid passing secrets via command-line arguments when safer channels exist.
- Disable verbose command echoing and HTTP body dumps.
- Log only **operation name, exit code, bounded duration, request ref**.
- Segregate runner/pipeline permissions by environment.
- Use short-lived, least-privilege credentials.
- Restrict artifact uploads and retention.
- Never run untrusted pull-request code with production secrets.
- Test with synthetic credentials.

### 18.4. Crash dumps and core dumps

Process memory dumps can capture passwords, JWTs, API keys, and private keys. Although not textual loggers, they are high-sensitivity **diagnostic artifacts**. When enabled, review purpose, IAM, encryption, storage, retention, feasible redaction, and deletion; never attach to public tickets.

### 18.5. Container stdout/stderr

Logging to stdout does not mean “no files saved”: orchestrators/agents ship stdout into centralized log stores. Inspect the **entire collection path**, not just local containers.

### 18.6. Terminal history and support bundles

Ops scripts can record `curl -H Authorization...` in shell history or copied transcripts. Never place live secrets in shared commands; use credential management workflows, restricted terminal/session recordings, and approved debugging channels.

## 19. Secret managers, key references, and logging governance

### 19.1. Never log values returned by secret managers

When apps fetch secrets from a secret manager/KMS, logs should record **operation result, source reference if needed, version ref, or policy outcome** without printing secret bytes. Direct key material reads require strict permissions; prefer crypto APIs so key material stays inside KMS/HSM whenever possible.

### 19.2. Secret references also need review

A secret path like `prod/customer-vip/payment-admin-key` reveals project, environment, or privilege tier. Never assume every secret name is safe. Use bounded secret classes or opaque references instead of full paths.

### 19.3. Rotation and auditing

A key rotation event:

```json
{
  "event_type": "credential_rotation",
  "credential_class": "SERVICE_API_KEY",
  "credential_ref": "CRED-TEST-007",
  "actor_role": "approved_rotation_service",
  "outcome": "SUCCESS",
  "policy_version": 3,
  "request_ref": "REQ-TEST-103"
}
```

Never log old secrets, new secrets, password hashes, refresh tokens, or KMS key material. If a public/metadata key ID links to sensitive systems, enforce matching IAM and retention.

### 19.4. KMS logs and decrypt paths

Decrypt API calls emit metadata like key ID, operation context, or principal. Record **for exact audit purposes**, never full plaintext/ciphertext or secret material. Monitor grant/policy changes closely because admins could **grant themselves decrypt access** without separation of duties.

### 19.5. Permissioned diagnostic toggles

If apps allow dynamic debug toggles, restrict who can change them and for how long, enforcing expiry, owner, auditing, and **a list of content never to be captured**. A blanket “verbose everything” switch exposes secrets across services.

### 19.6. Operators do not need raw secrets to verify issues

Diagnosing “API key rejected” usually requires only `credential_ref`, active/expired/revoked status, issuer, verified scopes, request ref, and safe reason. Never paste keys into tickets for manual comparison.

## 20. Secret scanning and DLP on logs: detection does not replace prevention

### 20.1. Role of scanners

Secret scanning detects formats like private key blocks, cloud tokens, credential patterns, accidental connection strings, and bearer tokens in source/log artifacts. DLP aids classification and alerting when raw secrets cross improper channels.

However, **scanners do not prove all credentials were excluded**. False negatives arise with custom API keys, short codes, encoded/nested values, split chunks, or unscanned logs.

### 20.2. “Zero findings” does not equal zero leaks

If a scanner runs on only one sink or pattern set, credentials may persist in:

- Local log files before the collector.
- APM traces outside the log store.
- Metric labels.
- CI job artifacts.
- DLQs/retry buffers.
- Vendor application error stores.
- Archived backups.
- Temporary restore/test logs.

Maintain a **coverage map** and end-to-end synthetic tests rather than inferring zero risk from a scanner dashboard.

### 20.3. Detect secrets without re-printing them

A finding should carry:

- `finding_ref`, detector/classification.
- Source service/sink.
- Event/time range.
- Credential class and issuer/source reference if verified.
- Risk/rotation action status.
- Access-restricted evidence reference.
- No raw match sent to default emails/tickets/Slack.

If a scanner prints the verbatim matched secret in its alert body, the detection tool **creates yet another credential copy**.

### 20.4. Quarantine after a leak

Events/raw data containing logged secrets may need isolation in a properly authorized evidence vault for investigation before purging. Enforce purpose, approved access, retention, cleanup, and auditing. Never let a quarantine bucket become an indefinite secret stash.

### 20.5. Rule scanning and validation

Rather than testing a single regex match, build a test corpus covering:

- Nested JSON/form/query variants.
- Custom header names.
- Signed URLs.
- Refresh tokens and session cookies.
- Credentials inside exception messages.
- Synthetic PEM-like private key fixtures.
- SQL bind values and connection errors.
- Traces/baggage/metric labels.
- CI outputs and alert/ticket renderings.

Never put real secrets in the corpus to boost accuracy; use **synthetic canaries** and test identities.

## 21. Testing with synthetic credential sentinels

### 21.1. What is a sentinel?

A **synthetic sentinel** is a fake value generated in test environments with a distinct marker easily detected if copied into telemetry. It **grants zero real access**.

Examples:

```text
TEST_ONLY_CREDENTIAL_SENTINEL_20261130_ALPHA
TEST_ONLY_COOKIE_SENTINEL_20261130_BETA
TEST_ONLY_SIGNED_URL_SENTINEL_20261130_GAMMA
TEST_ONLY_PRIVATE_KEY_MARKER_NO_REAL_KEY
```

These strings **are not valid credentials**, must never be used as production values, and do not mimic real vendor token formats.

### 21.2. Entrypoints to test

Fixtures should inject sentinels into:

- `Authorization` and custom API key headers.
- `Cookie`/`Set-Cookie`.
- JSON `password`, `refresh_token`, and unexpected fields.
- Query `code`/`signature` and token-bearing paths.
- Form-urlencoded and multipart payloads.
- gRPC metadata.
- GraphQL variables.
- Exception messages from mock dependencies.
- Simulated SQL bind values.
- Queue payloads/headers.
- Simulated CI stdout in isolated tests.
- HTTP client response bodies.

Then verify **every telemetry sink in scope** contains no sentinels.

### 21.3. Test goals

```text
Given:
  A synthetic test credential is inserted into a sensitive input.
  The request passes through gateway, application, tracing and collector.
When:
  The application returns success, validation error or upstream failure.
Then:
  The synthetic credential never appears in:
    application logs
    proxy access logs
    APM traces/events
    metrics labels
    collector buffers reachable by the test
    alerts/ticket templates
    archived test log outputs
  Safe metadata (status, reason code, request ref) remains available.
```

Never test only `System.out` or one Logback appender, since gateways/collectors can capture credentials invisible to application unit tests.

### 21.4. Distinguishing control tests from scanner tests

- **Capture-prevention test:** secret never appears in sinks.
- **Redaction test:** if an unsafe event enters secondary layers, the redactor drops/replaces it before storage.
- **Detection test:** secret scanner catches synthetic leaks intentionally injected into a test-only store.
- **Incident test:** when a leak is simulated, rotation/revocation/cleanup workflows run inside the test zone.

You never need real credentials to test redaction or scanners.

### 21.5. Positive assertions are required too

A system can “pass without logging secrets” by shutting off all logs, blinding auth incident investigations. Tests must confirm **safe audit metadata remains intact**: event, outcome, route, request ref, policy version, time, and bounded reason. This balances minimization with accountability.

### 21.6. Sampling creates test blind spots

If trace/log pipelines sample, a sentinel request may be skipped, creating a **false sense of safety**. In isolated tests, configure deterministic capture or inspect pipelines prior to sampling; verify both raw-source loggers and final sinks.

### 21.7. Cleaning up test fixtures

Test artifacts hold sentinel markers, fake credentials, and metadata. Even though non-live, assign TTLs, owners, and post-test cleanup; **never mix production data with synthetic tests**.

## 22. Unit/integration test patterns with Spring Boot

The examples below are **test-oriented pseudocode**; real projects require framework imports, logger bindings, test servers, captured sinks, and cleanup.

### 22.1. Unit test for event schemas

```java
// Pseudocode: ensure only enumerated fields can be serialized.
@Test
void authAuditMustNotIncludeCredentialFields() {
    AuthenticationAuditEvent event = new AuthenticationAuditEvent(
        "REQ-TEST-071",
        "/api/auth/login",
        "PASSWORD",
        AuthDecision.DENY,
        AuthFailureReason.INVALID_CREDENTIAL,
        "v3"
    );

    String json = safeAuditSerializer.serialize(event);

    assertThat(json).contains("authentication");
    assertThat(json).doesNotContain("password_value");
    assertThat(json).doesNotContain("access_token");
    assertThat(json).doesNotContain("refresh_token");
}
```

In this snippet, `authentication` matches only if the real serializer emits that event type; adjust assertions to your schema. The core guarantee is **the schema has no place to hold raw credentials upfront**.

### 22.2. Integration test with synthetic sentinels

```java
@Test
void shouldNotLogSyntheticCredentialFromLoginRequest() {
    String sentinel =
        "TEST_ONLY_CREDENTIAL_SENTINEL_20261130_ALPHA";

    testClient.post("/api/auth/login")
        .json(Map.of(
            "username", "synthetic-user",
            "password", sentinel
        ))
        .execute();

    String applicationLogs = capturedSafeTestLogs.readAll();

    assertThat(applicationLogs).doesNotContain(sentinel);
    assertThat(applicationLogs).contains("auth_attempt");
}
```

`testClient` and `capturedSafeTestLogs` are **test abstractions**, not built-in APIs. Ensure **test log capture** does not itself create another raw credential copy elsewhere.

### 22.3. Exception test

```java
@Test
void providerExceptionMustNotLeakCredential() {
    String marker = "TEST_ONLY_PROVIDER_SECRET_MARKER";
    fakeProvider.failWithUnsafeMessage(
        "Synthetic provider exception contained " + marker);

    authFacade.processSyntheticRequest();

    assertThat(capturedSafeTestLogs.readAll())
        .doesNotContain(marker);
    assertThat(capturedSafeTestLogs.readAll())
        .contains("UPSTREAM_AUTH_FAILURE");
}
```

The goal is proving **raw exception messages** are never printed on failure. Never use live provider tokens in tests.

### 22.4. Logback in-memory capture is only part of the picture

A `ListAppender` captures app logs in unit tests, yet misses ingress access logs, APM attributes, vendor SDKs, HTTP client debug output, and CI artifacts. Build **end-to-end telemetry verification** across the sink matrix.

### 22.5. Collector redaction needs dedicated tests

Inject synthetic unsafe events **only into test pipelines** and confirm collectors strip/drop them before final storage. When testing redactor failures, confirm fallback **never passes raw secrets onward**. These tests never excuse emitting raw credentials from apps in production.

### 22.6. Regressions on library upgrades

Upgrading Spring Boot, Logback, HTTP clients, OpenTelemetry agents, proxies, WAFs, or CI runners can alter auto-logged content. Re-run the synthetic sentinel corpus per version rather than testing only at initial build time.

## 23. Collectors, SIEMs, APMs, and downstream copies

### 23.1. Pipelines must be governed as data flows

An event flows through:

```mermaid
flowchart LR
    A[Safe application event] --> B[Local stdout / agent]
    B --> C[Collector + allowlist + secondary scrubber]
    C --> D[Restricted telemetry store]
    D --> E[Security dashboard]
    D --> F[Alert templates]
    D --> G[Ticket / incident evidence]
    D --> H[Archive / backup]
    I[Schema validation / rejection] -.-> C
    J[Access, retention and owner] -.-> D
    K[Privacy-safe synthetic tests] -.-> F
```

The goal is **safe events at the source**. Secondary scrubbers never justify shipping full HTTP bodies to collectors.

### 23.2. Queues/buffers ahead of collectors

Agents/collectors buffer events in memory/disk during network glitches. If the app logged a secret, those buffers become unintended secret stores. Enforce TTLs, encryption/access, cleanup, and above all **avoid capturing secrets at the source**.

### 23.3. Dead-letter storage for telemetry

Unparseable events often land in `invalid_events` or DLQs as raw JSON. If that raw JSON holds a password, the secret sits in a branch receiving little DLP/retention attention. Never log raw failed events; keep bounded error metadata or quarantined stores with approved owner/access/retention.

### 23.4. Alert templates must not echo raw matches

A secret-scanner alert posting `Found secret: <secret value>` to Slack/email/tickets creates another copy. Include only `finding_ref`, service, event ref, type, severity, and triage status; viewing raw evidence must go through an authorized vault.

### 23.5. Dashboard readers and access separation

Developers need error rates and latencies, not security credential incident details or per-user auth metadata. Separate **operational observability** from **security audits** by role and purpose rather than granting full log search to all developers.

### 23.6. Vendor retention and deletion

If logs/traces reached APM vendors or managed SIEMs, verify storage/backups/replicas, retention, deletion interfaces, and support access. Never claim “purged everywhere” just from deleting an internal index.

### 23.7. Ensuring integrity/audits without raw secrets

Forensics rely on **tamper-evident audit metadata** and proper chains of custody—none of which require storing passwords/tokens. When an incident requires holding raw evidence, enforce **dedicated scope and permissions**, never altering routine policy.

## 24. Retention, access, deletion, and log lifecycle protection

### 24.1. Log retention requires purpose

Authentication failure logs support investigation for a policy-approved window. Never cite “might need to debug someday” to store raw payloads and PII indefinitely.

Define:

- Purpose of each event type.
- Asset classification and data categories.
- Minimal metadata fields.
- Access groups and approvers.
- Retention triggers/periods per authoritative policy.
- Archive/backup/replica lifecycles.
- Deletion/hold/correction handling.
- Vendor/subprocessor scope.
- Audit and incident evidence boundaries.

Do not assign one universal legal period; obligations vary by data type, jurisdiction, incident, and reviewed policies.

### 24.2. Logs can outlive secret rotation

Rotating/revoking reduces credential abuse risk, **yet does not delete logged raw tokens**. Copies may linger in hot stores, cold archives, agent buffers, backups, exported CSVs, and ticket attachments. Maintain a **data inventory and cleanup/retention plan**.

### 24.3. Never replace data minimization with “encrypt logs”

Encryption at rest/TLS reduces unauthorized access, yet readers authorized to query/decrypt logs still see secrets. Incident remediation costs spike once secrets spread across sinks. The primary defense remains **not collecting them**.

### 24.4. Auditing retention/deletion itself

Cleanup jobs should record `asset_ref`, policy version, target class, count/batch ref, outcome, and gaps—without printing deleted raw log entries. Legal holds require verified authority and narrow scope, never serving as an excuse to retain all logs.

### 24.5. Log store backups

Deleting an event from a SIEM hot index does not automatically erase cold archives, snapshots, or backups. When secrets leak, report **what deletion level is achievable**, which targets stay pending, and restore risks. Never claim absolute physical erasure without proof.

### 24.6. Restore reconciliation

Restoring an old SIEM snapshot can reintroduce credentials purged from the hot store. Enforce **deletion ledgers/quarantine restrictions** or verification steps before reopening dashboard access, alongside key/session rotation status.

### 24.7. Upstream data minimization

If a route logger never records tokens, the burden of key rotation, incident cleanup, and log backup deletion drops dramatically. That is the long-term goal of privacy/security by design.

## 25. Incident response when credentials are logged

### 25.1. Distinguishing states

| State | Meaning | Do not assume |
|---|---|---|
| `SUSPECTED_LOGGING` | Pattern or report suggests a secret may be present | Live secret actually leaked |
| `CONFIRMED_CREDENTIAL_IN_LOG` | Verified credential present in telemetry | Someone used the secret |
| `EXPOSURE_SCOPE_UNKNOWN` | Sinks/copies/readers not yet known | Only one event affected |
| `TOKEN_REVOKED_OR_ROTATED` | Credential effectiveness reduced via mechanism | Raw logs were deleted |
| `LOG_COPIES_REMEDIATION_PENDING` | Sinks/copies currently being handled | Zero residual risk |
| `UNAUTHORIZED_USE_CONFIRMED` | Evidence of unauthorized use exists | All other activity is the same attacker |
| `CLOSURE_REVIEWED` | Scoped closure criteria met | Zero unknown copies exist anywhere |

### 25.2. Practical priority order

**Step 1 — Stop new emission.** Disable raw logging/auto-capture at the source via change control rather than only deleting an old line. In live systems, manage changes carefully so essential audit/security controls remain intact.

**Step 2 — Assess the credential.** Identify class, issuer, validity, scope, privilege, affected services/tenants, and severity; never paste values into tickets.

**Step 3 — Revoke/rotate as needed.** For live tokens or potentially exposed secrets, prioritize invalidation/rotation per runbook while managing dependency/availability impacts (e.g., refresh tokens or DB credentials).

**Step 4 — Scope telemetry.** Inventory services/agents/collectors/SIEMs/APMs/dashboards/tickets/archives/backups/vendors, time windows, and reader access. Use metadata and evidence vaults instead of broadcasting raw secrets across teams.

**Step 5 — Investigate misuse.** Inspect related access logs and identity events, separating authorized access, attempts, and unauthorized use; never treat one alert as proof of breach alone.

**Step 6 — Remediate copies.** Purge/quarantine/mask per policy and technical capability, revoke links/access, submit vendor requests where needed, and document pending/unverifiable items.

**Step 7 — Regression test.** Run synthetic sentinels across the same flow and all sinks, confirming safe metadata still emits.

**Step 8 — Postmortem.** Document root cause, code/policy fixes, IAM/retention changes, owners, evidence, residual risks, and review triggers.

### 25.3. Incident response diagram

```mermaid
flowchart TD
    A[Potential secret in telemetry] --> B[Confirm safely with scoped evidence]
    B --> C{Valid / high-impact credential?}
    C -->|Yes| D[Prioritized revoke / rotate]
    C -->|Unknown| E[Risk-based containment and investigation]
    C -->|No longer valid| F[Scope and metadata exposure review]
    D --> G[Stop credential capture at source]
    E --> G
    F --> G
    G --> H[Identify log, trace, metric and copy sinks]
    H --> I[Remediate copies / restrict access]
    I --> J[Check misuse and recipients]
    J --> K[Synthetic regression across pipeline]
    K --> L[Closure with verified / pending gaps]
```

### 25.4. Credential leakage is two problems

1. **Identity/security:** the secret may still work -> revoke/rotate, check misuse/permissions.
2. **Data governance/privacy:** the raw secret and metadata became **new data inside log copies** -> inventory, retention, deletion, access restriction, and evidence.

Solving only one leaves the other unresolved.

### 25.5. Key rotation can cause outages

Swapping DB credentials or API keys en masse can break services if dependent workloads lack the new value. Establish owners, sequences, and safe rollouts, yet **never delay containment unjustifiably** under high risk. Exact choices belong to contextual incident response, not one rigid algorithm.

### 25.6. Do not re-spread secrets during investigation

Actions to avoid:

- Pasting raw secrets into Slack/tickets/emails.
- Pasting full log excerpts into PRs.
- Taking unmasked token screenshots.
- Sending full traces/HARs to vendors out of scope.
- Letting scanner alerts print matched secrets.
- Attaching full DB dumps for forensic reviewers needing only metadata.

Use `finding_ref` and a permissioned evidence vault when genuinely required.

### 25.7. Secret-free incident report sample

```text
Finding:
  A synthetic-like credential pattern was confirmed in auth debug logs.
Credential class:
  Service API key (value never included in incident report)
Source:
  Identity service HTTP client debug interceptor
Sinks in scope:
  local stdout, collector, SIEM hot store, archive and alert pipeline
Exposure:
  confirmed event present, unauthorized use not yet confirmed
Containment:
  source raw header logging disabled
Credential response:
  revoked and replaced under approved change
Downstream:
  SIEM purge verified for selected index
  archive and vendor backup cleanup pending
Verification:
  sentinel regression passed on tested routes and sinks
Owners:
  App Security, Identity, Observability, Incident Response
Limitations:
  No assertion of universal copy erasure or absence of misuse
```

This is a **hypothetical educational sample**, not a verified incident in a real system.

## 26. Governance, ownership, and policy change review

### 26.1. Key roles

| Role | Responsibility | Not automatically permitted |
|---|---|---|
| Application developer | Avoid logging DTOs/headers/payloads; emit safe events | View all auth credentials in logs |
| Identity/security owner | Credential classes, rotation, policy | Log raw secrets arbitrarily for investigation |
| Observability platform | Collectors/schemas/access/retention | Auto-enable full request capture |
| SRE/on-call | Diagnose from safe metadata | Dump tokens/DB passwords into tickets |
| Data Governance/Privacy | Data categories, purpose, retention, copies | Force teams to keep full PII for audits |
| CI/CD owner | Secrets and log/artifact controls | Let untrusted builds use prod tokens |
| Vendor owner | Telemetry recipient/copy controls | Send raw auth traces unconditionally |
| Incident responder | Containment, scoped evidence, closure | Retain raw evidence indefinitely |
| QA/security test engineer | Synthetic sentinels and regressions | Use real customer keys in fixtures |

### 26.2. Short code-review checklist

Whenever a new log statement appears, ask:

- Could arguments contain credentials or user input?
- Does it call `toString()` on objects or throwables?
- Are full URLs, headers, bodies, cookies, or SQL binds present?
- Might the route handle credential issuance/refresh/reset?
- Do MDC/baggage propagate secrets?
- Where does output go—are there multiple exporters?
- Can safe reasons/statuses/request refs replace it?
- Do synthetic sentinel tests cover the new path?

### 26.3. Policy changes requiring review

- Enabling verbose logging/debug mode.
- Adding OpenTelemetry attributes.
- Integrating a new APM/analytics vendor.
- Changing HTTP logging filters.
- Enabling SQL bind parameter tracing.
- Changing gateway/ingress access log formats.
- Enabling session replay.
- Adding custom exception messages.
- Moving logs to new regions/retention schedules.
- Adding log shippers/exporters or SIEM query permissions.

Each change can create **new data copies/recipients**, placing it under module governance rather than mere debugging optimization.

### 26.4. Documentation and ownership

Every event schema must define owner, purpose, classification, allowed fields, retention policy, sinks, access groups, version, and test coverage. Never allow “debug fields” to sprout outside schemas without accountable owners.

### 26.5. Never treat “compliance” as an absolute conclusion

A system can satisfy a technical logging policy while retaining risks from vendors, backups, endpoints, or access misconfigurations. Claims must be **scoped to what was verified**, with legal obligations determined by authorized teams.

## 27. Detailed threat model and risk register

### 27.1. Practical scenario matrix

| ID | Scenario | Primary flaw | Priority control |
|---|---|---|---|
| **LC-01** | Logger prints full `LoginRequest` | `toString()` holds password | Safe audit DTO, no raw object logging |
| **LC-02** | API gateway logs `Authorization` | Full header capture | Default deny auth headers |
| **LC-03** | Reverse proxy logs OAuth callback URL | Full query string | Log route/path template, drop queries |
| **LC-04** | Access log holds reset token in path | Missing path templating | Route-specific sanitization |
| **LC-05** | Logs `Set-Cookie` response | Response header capture | Cookie header exclusion |
| **LC-06** | Tracing auto-captures signed URL | `url.full` in spans | Safe URL attributes, source filtering |
| **LC-07** | Refresh token in HTTP client debug | Raw response logging | Disable token body/header logging |
| **LC-08** | Vendor exception holds API key | Raw throwable output | Typed error codes, safe exception mapping |
| **LC-09** | JDBC URL with password printed on startup failure | Logging connection strings | Sanitized dependency refs/errors |
| **LC-10** | SQL bind trace records password hash | ORM sensitive bind logging | Disable binds, restrict query tracing |
| **LC-11** | `Authentication` object printed by security debug | Debug object dumps | Review security framework debugging |
| **LC-12** | GraphQL variables contain token | Full operation logging | Operation name/type, no raw variables |
| **LC-13** | gRPC metadata holds bearer token | Interceptor logs all metadata | Explicit safe metadata fields |
| **LC-14** | Kafka DLQ saves raw authentication message | Payload copy on failure | Minimal messages, DLQ lifecycle |
| **LC-15** | Logback regex misses encoded token | Overreliance on patterns | No capture + synthetic tests |
| **LC-16** | Collector fails open to raw event | Redaction failure | Drop unsafe events, health alert |
| **LC-17** | Secret scanner alert prints matched value | Secondary disclosure | Finding refs only |
| **LC-18** | Dev turns on verbose logging in prod | Broad runtime debug switch | Access/expiry policy, safe schema |
| **LC-19** | Mobile crash SDK attaches auth state | Client telemetry capture | Exclude credentials + end-to-end tests |
| **LC-20** | Session replay records OTP form | Sensitive DOM capture | Block/mask at SDK source |
| **LC-21** | HAR upload holds cookies | Weak support workflow | Sanitized capture, scoped vault |
| **LC-22** | CI `printenv` holds service token | Environment dump | No env dumps; secret management |
| **LC-23** | Terminal history saves CLI key | Secret command arguments | Safer credential input, history controls |
| **LC-24** | Metric label holds API key | High-cardinality secret copy | Metric dimension allowlists |
| **LC-25** | MDC holds session ID | Propagates to every log | Opaque request IDs only |
| **LC-26** | Tracing baggage holds JWT | Cross-service propagation | Ban secrets in baggage |
| **LC-27** | Error report prints full request | Automatic exception context | Restrict/sanitize error events |
| **LC-28** | Password hash in audit logs | Sensitive derived credential | Auth event metadata only |
| **LC-29** | Secret path contains customer name | Metadata leak | Opaque secret references |
| **LC-30** | Overly broad SIEM permissions | Readers view previously leaked tokens | Role separation/IAM, no raw capture |
| **LC-31** | Log archive keeps events post-rotation | Copies retain data | Retention/deletion/copy inventory |
| **LC-32** | Vendor support receives raw traces | External disclosure | Purpose/recipient/contract controls |
| **LC-33** | SIEM backup/restore revives token | Snapshot holds old logs | Restore reconciliation + access controls |
| **LC-34** | Expired access token still logged | Ignoring residual metadata | Never capture, retention controls |
| **LC-35** | API key suffix logged | Linkability/entropy risk | Opaque issued key ID |
| **LC-36** | Event schema allows raw JSON `extra_data` | Data overcollection | Reject unknown fields |
| **LC-37** | Log injection via user input | Forged audit entries | Controlled enums/escaping, no raw input |
| **LC-38** | Traces sampled so tests miss leaks | Flaky coverage | Deterministic synthetic capture tests |
| **LC-39** | Root exception stringified pre-scrubber | Secondary memory/buffer copy | Safe error mapping at source |
| **LC-40** | HTTP library upgrade enables headers | Regression gap | Versioned end-to-end privacy tests |

These are **scenarios for threat modeling**, not findings from a real system. Each finding must record asset, route, source->sink, credential class, effective exposure, owner, and evidence.

### 27.2. Hypothetical YAML risk register

```yaml
risk_ref: LOG-CREDENTIAL-TEST-021
status: NEEDS_VERIFICATION
asset_ref: identity_api_authentication_events
data_classification_ref: RESTRICTED_IF_SECRET_PRESENT
purpose_ref: security_observability
data_flow:
  source: http_client_debug_interceptor
  transit:
    - app_stdout
    - log_agent_buffer
    - central_collector
  destinations:
    - internal_siem
    - alert_pipeline
    - log_archive
scenario:
  triggering_event: token_exchange_upstream_error
  sensitive_field: authorization_header
  risk: bearer_token_exposed_to_log_readers
trust_boundaries:
  - application_to_telemetry
  - telemetry_to_vendor_or_archive
assumptions:
  - credentials_are_not_required_for_debugging
  - safe_request_correlation_is_available
controls_to_verify:
  preventive:
    - no_header_or_body_capture
    - telemetry_schema_allowlist
  detective:
    - synthetic_header_sentinel_test
    - safe_secret_finding_alert
  corrective:
    - credential_revocation_runbook
    - sink_copy_inventory
    - reviewed_log_cleanup
evidence:
  test_ref: synthetic-auth-client-failure-v2
  verification_state: PENDING
owners:
  business: identity_platform_owner
  technical: backend_api_owner
  security: application_security
  governance: privacy_data_owner
review_triggers:
  - client_library_update
  - tracing_agent_update
  - gateway_log_format_change
  - new_observability_sink
  - incident_postmortem
```

A risk register file is **structured assessment evidence**, not proof controls are active. `PENDING` becomes `VERIFIED` only upon real test results within an approved scope.

## 28. Case study: token logged via HTTP client

### 28.1. Hypothetical context

A **Spring Boot** checkout app comprises:

- **Authentication Service:** issues and verifies access/refresh tokens.
- **Order API:** handles tenant orders.
- **Payment Adapter:** calls a payment provider via an HTTP client.
- **API Gateway and Ingress:** write access logs.
- **OpenTelemetry agent:** sends traces to APM.
- **Logback/SLF4J:** application logs.
- **Collector/SIEM:** aggregates logs across services.
- **Alert Manager:** creates tickets on incident channels.
- **CI/CD and Staging:** run synthetic tests.
- **Object Archive/Backup:** retains logs on schedule.
- **Key/Secret Manager:** manages service credentials.

When the provider returned errors, a developer enabled debug logging on the HTTP client, causing request/response headers and partial bodies to appear in logs. This is a **hypothetical learning scenario**, not a real incident.

### 28.2. Faulty flow

```mermaid
flowchart LR
    A[Payment Adapter] --> B[HTTP Client with debug body/header logging]
    B --> C[Application stdout]
    C --> D[Log Agent]
    D --> E[(Central SIEM)]
    E --> F[Alert / Ticket]
    E --> G[(Archive)]
    B --> H[OpenTelemetry error span]
    H --> I[(APM Vendor)]
```

Multiple copies of credential-bearing data can emerge. **You do not need to assume a live token is still valid** to conclude the logging design is flawed; credential values should never be copied into telemetry in the first place.

### 28.3. Flaws in the initial design

1. Classified only the database, not telemetry.
2. Enabled full HTTP client debugging in production.
3. Logged full `Authorization` headers.
4. Returned errors carrying upstream response bodies.
5. Logged raw throwables in controllers and retry handlers.
6. Attached `url.full` to traces, potentially holding signed queries.
7. Used sessions/tokens as correlation IDs.
8. Sent raw log excerpts into alerts/tickets.
9. Relied on SIEM UI masking instead of source scrubbing.
10. Log archives retained data longer than token/session lifecycles.
11. Tests checked only HTTP responses, ignoring logs/APMs.
12. Upon discovery, ops deleted one log line and assumed the secret vanished everywhere.

### 28.4. Step 1 — Data flow and purpose

| Component | Proper purpose | Unnecessary |
|---|---|---|
| Payment Adapter | Call upstream with auth | Print token values for debugging |
| App Logger | Track outcomes/statuses/latencies | Headers/bodies |
| Gateway | Traffic/error metrics | Full queries/cookies |
| Trace | Correlate latencies/errors | Authorization/response tokens |
| SIEM | Security event review | Raw refresh/access tokens |
| Incident Ticket | Case/owner/action | Matched secret strings |
| Backup Archive | Retain approved safe audits | Out-of-purpose credential-bearing logs |

### 28.5. Step 2 — Replace raw logging with safe events

**Before (anti-pattern, do not deploy):**

```java
// Wrong: headers and response bodies may contain credentials.
log.error("payment call failed req={} resp={}",
          rawHttpRequest, rawHttpResponse);
```

**After (illustrative):**

```java
log.warn(
    "event=payment_upstream_failure operation={} " +
    "upstream={} outcome={} statusClass={} requestRef={}",
    "authorize_payment",
    "approved_payment_provider",
    "RETRYABLE_FAILURE",
    "5XX",
    safeRequestRef
);
```

When deeper root-cause analysis is needed, use controlled error categories and scoped diagnostics instead of printing raw requests/responses.

### 28.6. Step 3 — Instrumentation changes

- Application logger: never stringify requests/headers/bodies.
- HTTP client: disable request/response payload logging; use safe interceptors if needed.
- Gateway: drop queries/auth headers/cookie values; use route templates.
- OTel/APM: remove raw sensitive attributes and unsafe exception contents.
- Collector: secondary scrubber + reject unsafe fields.
- SIEM/tickets: safe alert templates, least privilege.
- CI/tests: synthetic sentinel regressions.
- Archives: retention/copy inventory, scoped incident cleanup.
- Secret manager: rotate/revoke whenever live credentials may have leaked.

### 28.7. Step 4 — Test both cases

```text
Scenario A: token exchange success
  Input uses synthetic Authorization marker.
  Expected: safe operation event only; no marker in all sinks.

Scenario B: upstream timeout/5xx
  Fake provider error includes synthetic marker.
  Expected: bounded reason/status, no raw exception/request/response.
```

Since many leaks occur only during errors, **testing only happy paths** is insufficient.

### 28.8. Step 5 — Verify per sink

| Sink | Check | Criterion |
|---|---|---|
| Application Logback | Captured appender output | No markers |
| Stdout/container logs | Test runtime output | No markers |
| Gateway access logs | Recorded URL/header fields | No markers |
| OTel spans | Attributes/events/exports | No markers |
| SIEM | Ingested test events | No markers |
| APM | Traces/error contexts | No markers |
| Alerts/tickets | Notification templates | No markers |
| Agent buffers/DLQ | Test-only pipeline visibility | No raw markers |
| Archives | Test artifacts/retention scope | No raw markers |

If any sink cannot be inspected due to missing access/capability, record `UNVERIFIED`, never `PASS`.

### 28.9. Step 6 — If this happened with live credentials

Run a dedicated incident response:

- Stop raw capture.
- Safely classify/verify credentials.
- Rotate/revoke per risk and dependencies.
- Locate sinks/copies/reader access.
- Purge/restrict or document pending archives/vendors.
- Audit misuse, owners, and impact.
- Run regressions and governance reviews.

Never cite “the token expired” to skip cleanup/privacy steps once credentials have spread.

### 28.10. Hypothetical outcome report

```text
Topic:
  No credential values in auth/payment telemetry

Root causes:
  HTTP client debug captured authorization/response payload
  Auto tracing retained unsafe error attributes
  Alert template copied full error logs

Verified in synthetic environment:
  Application and outbound client logs contain no sentinel
  Gateway route logging excludes query and auth headers
  Exported traces contain no sentinel
  Alert template uses finding_ref only
  Safe outcome/latency events remain available

Pending:
  Archived historical log copy inventory
  Vendor APM retention and deletion evidence
  CI artifacts generated before the fix

Risk owners:
  Identity, Payment Adapter, Observability,
  Security Incident Response, Data Governance

Limitations:
  Test coverage scoped to named routes, SDK versions and sinks
  No claim of universal absence of leakage
```

This is an **educational template**, not a production report.

## 29. “Do not log credentials” test matrix

Each case needs: **synthetic sentinel/input path, expected safe metadata, prohibited capture, sinks under test, policy/SDK versions, and evidence**. Passing an HTTP response does not guarantee safe telemetry.

### 29.1. HTTP APIs, headers, bodies, and URLs

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **NLC-01** | Login with synthetic password sentinel | Absent from application/gateway/APM |
| **NLC-02** | Failed login | Safe reason code, password not logged |
| **NLC-03** | Successful login returns session cookie | `Set-Cookie` values not logged |
| **NLC-04** | Request has Authorization Bearer marker | Header value not logged |
| **NLC-05** | Request has Proxy-Authorization marker | Header value not logged |
| **NLC-06** | Request has custom API key header | Header value not logged |
| **NLC-07** | Session cookie marker | Cookie values not logged |
| **NLC-08** | OAuth callback query `code` | Raw code/full query not logged |
| **NLC-09** | Password-reset URL holds token | Route template, no raw token |
| **NLC-10** | Signed download URL | Signature/full URL not logged |
| **NLC-11** | API key rotation returns one-time secret | Response body not logged |
| **NLC-12** | Refresh token exchange | Request/response tokens not logged |
| **NLC-13** | Form-urlencoded password | No raw body |
| **NLC-14** | Nested JSON holds token under `payload` | Does not rely on flat field blacklists |
| **NLC-15** | GraphQL variables contain credential | Raw variables not logged |
| **NLC-16** | gRPC metadata holds bearer marker | Metadata secret not logged |
| **NLC-17** | Multipart upload fake key file | File content not logged |
| **NLC-18** | Header name varies in casing | Header exclusion still holds |
| **NLC-19** | Invalid field error echoes input | Raw rejected credential omitted |
| **NLC-20** | Full URL inside throwable | Error mapping emits no token |

### 29.2. Spring Boot, application logging, and databases

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **NLC-21** | `LoginRequest.toString()` logged in code review | Anti-pattern caught and replaced with safe event |
| **NLC-22** | Full request body logger enabled | Policy/test blocks raw capture |
| **NLC-23** | Controller safe audit on denied login | Bounded event still emitted |
| **NLC-24** | Spring Security debug mode | Tokens/passwords excluded from logs |
| **NLC-25** | Auth provider exception holds sentinel | Raw exception not logged |
| **NLC-26** | `Authentication` object stringified | No raw auth details |
| **NLC-27** | MDC holds synthetic session token | Blocked from propagation |
| **NLC-28** | Async thread pool context reuse | No secret/identity leak across requests |
| **NLC-29** | HTTP client request logging enabled | Authorization/body not logged |
| **NLC-30** | HTTP client 5xx response has fake secret text | Raw response not logged |
| **NLC-31** | Hibernate bind parameter trace | Credential/hash values not logged |
| **NLC-32** | JDBC connection error contains password | Safe dependency/error code logged |
| **NLC-33** | ORM entity with password hash `toString` | Value not printed |
| **NLC-34** | Auth audit event has unknown field | Rejected, not auto-serialized |
| **NLC-35** | Log statement gets user input control chars | Secret/injection prevented |
| **NLC-36** | Error handler calls `ex.getMessage()` | Sentinel not leaked |
| **NLC-37** | Runtime dynamic debug toggle | Does not enable credential capture |
| **NLC-38** | Logging library upgraded | Sentinel regressions still pass |
| **NLC-39** | HTTP client retry error logging | Retries create no secret copies |
| **NLC-40** | Server request access logs | No full queries/headers/credentials |

### 29.3. Tracing, metrics, messaging, and collectors

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **NLC-41** | OTel `url.full` holds signed URL marker | No secret in span |
| **NLC-42** | OTel request header auto-capture | Auth headers not exported |
| **NLC-43** | OTel response header capture | Cookie values not exported |
| **NLC-44** | Span exception message holds marker | Safe event, no raw message |
| **NLC-45** | Tracing baggage holds JWT marker | Source policy blocks propagation |
| **NLC-46** | Trace sampling skips test request | Deterministic verification path |
| **NLC-47** | Metric label holds synthetic API key | Rejected/high-cardinality guard |
| **NLC-48** | Metric exemplar points to secret span | Traces sanitized, access reviewed |
| **NLC-49** | gRPC/queue headers carry token | Raw headers not captured |
| **NLC-50** | Consumer exception prints full Kafka message | No raw payload |
| **NLC-51** | DLQ holds failed auth payload | Schema minimization and retention |
| **NLC-52** | CDC captures token verification table | Connector contract reviewed |
| **NLC-53** | Collector redaction rule errors | Does not fail open to raw event |
| **NLC-54** | Collector retries/buffers on network failure | Buffers hold no raw credentials |
| **NLC-55** | Invalid event routed to raw DLQ | Unsafe raw event not written |
| **NLC-56** | SIEM index holds fake sentinel | Detection/remediation test catches it |
| **NLC-57** | Secret-scan alert sends matched value | Template does not echo secret |
| **NLC-58** | Ticket auto-attaches full raw log | Blocked/minimized per workflow |
| **NLC-59** | Vendor APM auto-captures HTTP body | Source config/verification |
| **NLC-60** | New telemetry sink added | Purpose, schema, and access approved |

### 29.4. Frontend, CI/CD, retention, and incidents

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **NLC-61** | Browser console logs form state | Credentials not logged |
| **NLC-62** | Session replay captures API-key textarea | Excluded/masked at SDK |
| **NLC-63** | Mobile crash report holds auth object | No secrets in crash payload |
| **NLC-64** | HAR file sent to support | Collected under permissioned/sanitized workflow |
| **NLC-65** | CI job env var has synthetic marker | Env/secrets not printed |
| **NLC-66** | Shell `xtrace` enabled in test job | Credential args not printed |
| **NLC-67** | CI artifact saves HTTP transcript | No raw auth headers |
| **NLC-68** | Terminal/session recording | No secret-bearing commands |
| **NLC-69** | Desktop app debug bundle | No credentials in logfiles |
| **NLC-70** | Collector audit store backed up | Access/retention/copies reviewed |
| **NLC-71** | Live credential leak detected | Rotated/revoked per policy with evidence |
| **NLC-72** | Rotation succeeds while SIEM holds token | Job does not close data cleanup automatically |
| **NLC-73** | Secret logged in hot index and cold archive | Inventoried, remediation pending/verified |
| **NLC-74** | SIEM snapshot restored post-purge | Does not revive accessible raw credentials |
| **NLC-75** | Incident alert holds secret screenshot | Evidence restricted and not re-disclosed |
| **NLC-76** | Service key offboarded | Old tokens/copies and audits reviewed |
| **NLC-77** | Expired user token appears in log | Still a policy violation needing handling |
| **NLC-78** | APM scope/recipient changes | Governance review prior to rollout |
| **NLC-79** | Synthetic test logs cleaned post-test | TTL/owner and cleanup evidence |
| **NLC-80** | End-to-end 3 layers pass while vendor sink unverified | Recorded `UNVERIFIED` instead of system-wide PASS |

### 29.5. An E2E test needs both positive and negative assertions

A proper test checks two sides:

- **Negative:** synthetic credentials are **absent** across tested logs/traces/metrics/sinks.
- **Positive:** the system retains **appropriate safe operational/security evidence** such as outcome, status, bounded reason, correlation ref, policy version, and latency.

Do not disable all logging just to “pass with zero credentials”; that cripples investigation and accountability.

### 29.6. Sample test case

```text
Given:
  A synthetic token marker is placed in Authorization header
  and a fake auth provider exception message.
  Gateway, Spring Boot logging, trace exporter and collector
  are configured in a controlled integration environment.
When:
  A login request fails and triggers HTTP retry/error handling.
Then:
  No sentinel appears in:
    gateway access logs
    app/HTTP client logs
    trace attributes or events
    metrics labels
    collector buffers/test sink
    alert and incident ticket templates
  Safe event_type/auth_result/error_code/request_ref remain.
  Any sink not observable is recorded UNVERIFIED.
```

### 29.7. Evaluate coverage rather than one Boolean

A strong result uses a **per-path table**:

| Path | Testability | Example status |
|---|---|---|
| Application logger | Captured test appender | `VERIFIED_NO_MARKER` |
| Reverse proxy | Isolated test access log | `VERIFIED_NO_MARKER` |
| APM exporter | Test collector | `VERIFIED_NO_MARKER` |
| Vendor ingestion store | No test access yet | `UNVERIFIED` |
| Cold archive | Purge/recovery test not yet run | `PENDING_REVIEW` |
| CI artifacts | Test runner artifact scan | `VERIFIED_NO_MARKER` |

This table is a **status template**, not real results from any system.

## 30. Practice exercise: protecting credentials in Spring Boot + OpenTelemetry

**Context:** A multi-tenant Spring Boot application uses OAuth2 and API keys for services, WebClient calling a Payment Provider, PostgreSQL storing user data, Logback writing to stdout, an OpenTelemetry exporter shipping traces to APM, a log agent shipping logs to a SIEM, and CI/CD deploying to cloud. Endpoints support password resets and API key rotation. The team is debugging a token refresh failure and considering enabling full request/response logging in production.

### 30.1. Design tasks

1. Inventory **credential classes** used in the system and where they can appear.
2. Draw the **data flow** across browser, gateway, API, auth provider, WebClient, DB, log agent, APM, SIEM, tickets, and archives.
3. Identify trust boundaries and reader permissions for each sink.
4. Write a **no-raw-credential-capture** policy and event field allowlist.
5. Distinguish actor/credential references from secret values; explain why hashes/suffixes may still be insufficient.
6. Design `AuthenticationAuditEvent` containing only status, method, reason, request ref, and policy version.
7. Design controller/exception mapping that omits `LoginRequest`, token responses, and raw throwables.
8. Audit Spring Security, Logback, HTTP clients, reverse proxies, and APM auto-instrumentation.
9. Show how to strip query strings and token-bearing headers from access logs.
10. Show how to keep API keys out of URLs, MDC, tracing baggage, and metric labels.
11. Design a safe debug flow for refresh token errors without inspecting raw tokens.
12. Define synthetic sentinels for passwords, tokens, cookies, signed URLs, and private-key markers.
13. Write at least 20 regression tests covering success, invalid input, exceptions, timeouts, retries, async, and sink failures.
14. Ensure positive logging tests: safe events remain diagnostic.
15. Design fail-closed collector handling for unsafe events, buffer retention, and alerts.
16. Design secret-scanner alerts **without echoing matched values**.
17. Define SIEM/APM dashboard permissions by role and purpose.
18. Design CI/CD secret handling, log/artifact policies, and tests.
19. Design a runbook for when a valid token appeared in logs.
20. Build a copy inventory across hot logs, cold archives, vendor APMs, tickets, and backups.
21. Distinguish `ROTATED`, `HOT_STORE_PURGED`, `VENDOR_PENDING`, and `CLOSED_WITH_GAPS`.
22. Propose policy-based retention and deletion without hardcoding legal periods.
23. Explain why low trace sampling does not prevent logging credentials.
24. Produce a risk register tracking verified, pending, and unsupported controls.
25. Propose how to **avoid generating credential-bearing debug data upfront**, rather than adding regexes later.

### 30.2. Solution direction and proposed architecture

```mermaid
flowchart LR
    A[Client with sensitive input] --> B[Gateway: safe route and status]
    B --> C[Spring Boot: auth and policy]
    C --> D[Auth Provider / Secret Manager]
    C --> E[HTTP Client: no raw request logging]
    C --> F[Typed safe audit event]
    E --> F
    F --> G[Collector allowlist + secondary scrubber]
    G --> H[(Restricted SIEM / APM metadata)]
    H --> I[Safe alert / incident ref]
    J[Synthetic sentinel regression] -.-> B
    J -.-> C
    J -.-> G
    K[Governed retention, access and copies] -.-> H
```

### 30.3. Sample safe event contract

```json
{
  "event_type": "auth_token_refresh",
  "service_ref": "identity-api",
  "request_ref": "REQ-TEST-201",
  "route_template": "/api/auth/refresh",
  "auth_method": "REFRESH_TOKEN",
  "result": "DENIED",
  "reason_code": "TOKEN_EXPIRED",
  "policy_version": 3,
  "duration_ms": 15
}
```

No refresh token, raw client credential, session cookie, email, full URL, or response body. This is a **test-only sample**.

### 30.4. Required negative test

```text
Given:
  A synthetic refresh token marker is submitted to an auth endpoint.
  The fake provider throws an exception including the marker.
  A gateway access log, application logger, WebClient logger,
  tracing agent and SIEM collector are enabled.
When:
  The endpoint returns a controlled authentication error.
Then:
  No marker is present in any tested sink or alert template.
  A safe auth_attempt/auth_result event is present.
  The test records tool and version coverage.
  Unchecked external sinks remain explicitly UNVERIFIED.
```

### 30.5. Sample report

```text
Topic:
  No credential logging for auth and outbound HTTP flows

Verified (synthetic environment):
  Safe audit DTO has no secret fields
  No sentinel in application/HTTP client logs
  No sentinel in gateway access log and trace export
  Metrics labels use bounded non-sensitive dimensions
  Exception mapping does not log raw provider message

Pending:
  Vendor APM historic archive evidence
  Mobile crash reporter and browser HAR collection review
  Cold SIEM log restore verification
  CI artifacts from previous debug configuration

Risk owners:
  Identity, Application Security, Observability,
  Platform, Data Governance, Vendor Owner

Limitations:
  Tests cover named SDK versions and sinks only
  No claim of universal absence of credential leakage
  Credential rotation does not prove historical logs deleted
```

Do not interpret this example as executed in production; it demonstrates only how to present **evidence-based outcomes**.

## 31. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| “Logging passwords then encrypting the SIEM is safe.” | Authorized readers still see them | Never capture credentials |
| “Just hide the `password` field.” | Custom/nested/encoded secrets remain | Allowlist safe fields |
| “JWTs are Base64; log them to debug.” | Exposes bearer tokens and claims | Never log tokens; audit verified metadata |
| “Refresh tokens expire, so logging is okay.” | Often long-lived, high reuse risk | Never log any refresh token |
| “API key suffixes are harmless.” | Guessable/linkable | Use separate key references |
| “Hashing secrets before logging is anonymous.” | Low entropy/dictionary/linkage | Never log secret-derived values by default |
| “Use the session cookie as correlation ID.” | Credential spreads across all logs | Random opaque request ref |
| “Turning off DEBUG is enough.” | ERROR/exceptions/APMs still log | Review content and sinks |
| “Logback regex blocks every secret.” | False negatives/encodings | Prevent capture + layered controls |
| “Gateway doesn't log bodies so we're fine.” | URL queries/auth headers remain | Control routes, queries, headers |
| “Secret bodies only exist on `/login`.” | Token refresh/webhook/reset/key routes | Global policy |
| “Responses hold no secrets.” | Token issuance outputs secrets | No raw response logging |
| “Exceptions are always safe for stack traces.” | Throwables hold URLs/bodies/tokens | Safe error mapping |
| “SQL query logging is purely technical.” | Bind values and DSNs carry secrets | Disable sensitive binds |
| “Put tokens in MDC for easier debugging.” | Propagates secrets to every event | Safe correlation only |
| “1% trace sampling is safe.” | Even one trace leaks tokens | Sanitize before sampling/export |
| “Use baggage to forward `Authorization`.” | Cross-boundary leakage | No secrets in baggage |
| “Label metrics by API key for convenience.” | Cardinality/privacy/secret exposure | Bounded labels |
| “CI masks every secret automatically.” | Encoded/runtime/generated tokens leak | No secret output, least privilege |
| “Staging uses test tokens so log freely.” | CI/APMs still copy secrets | Same controls across all environments |
| “HARs/screenshots are harmless debug files.” | Hold cookies/URLs/tokens | Scoped sanitized support flows |
| “Silent scanner means zero leaks.” | Limited coverage and patterns | End-to-end synthetic tests |
| “DLP alerts should print the token to verify.” | Alerts create extra copies | Finding refs, evidence vaults |
| “Collector redaction suffices; app can send raw.” | Agents/buffers/transit hold secrets | Source-side prevention |
| “On collector failure, dump raw to debug.” | Fail-open exposure | Drop unsafe, increment safe counters |
| “SIEM is internal so all devs can read it.” | Broad readers, huge blast radius | IAM/purpose separation |
| “Rotating tokens cleans the logs.” | Archives, tickets, vendor copies remain | Copy inventory and remediation |
| “Deleting the hot index deletes everywhere.” | Cold storage/backups persist | Verified deletion scope |
| “Token expired so no cleanup needed.” | Metadata/copy policy still violated | Scope/retention review |
| “Audits need raw keys to reconcile.” | Builds a shadow secret store | Issuance refs and safe action codes |
| “Log fake secrets in prod to test.” | Creates credential-looking noise | Isolated synthetic environments |
| “One test missing markers = whole system PASS.” | Sampling, untested vendor/region copies | Coverage matrix, `UNVERIFIED` |
| “Logging nothing is most secure.” | Blinds audits and misuse detection | Safe structured events |
| “Error records may hold full objects.” | Data exceeds purpose | Typed errors, no raw input |
| “Every log reader needs full auth metadata.” | Non-minimal access | Role/purpose-scoped audits |
| “No need to review library updates.” | Auto-instrumentation changes | Regress on updates |
| “No direct token print = no leak.” | Serializers/interceptors/SDKs emit them | Source->sink mapping |

## 32. “Do not log credentials” implementation checklist

- [ ] Inventoried credential types and where they appear (inputs, outputs, configs, memory, SDKs).
- [ ] Passwords, PINs, OTPs, recovery codes, API keys, access/refresh tokens, session cookies, OAuth codes, client secrets, private keys, and key material never logged.
- [ ] Full `Authorization`/`Proxy-Authorization`/custom auth headers never logged.
- [ ] `Cookie`/`Set-Cookie` header values never logged.
- [ ] Signed URLs/full query strings containing tokens/codes/signatures never logged.
- [ ] Secrets never echoed in validation errors, exception messages, or HTTP error responses.
- [ ] Raw request/response bodies never logged on auth, credential management, or other secret-bearing endpoints.
- [ ] Telemetry **allowlist** enforces bounded fields/event/reason codes; no arbitrary metadata objects stored.
- [ ] `request_ref`, `trace_id`, and `actor_ref` never derived from raw credentials.
- [ ] `MDC`/tracing baggage never carry tokens, session IDs, or sensitive raw user inputs.
- [ ] Spring Security, Logback, WebClient/Feign/RestTemplate, and client interceptors audited.
- [ ] `DTO.toString()` and full entity logging banned for authentication/secret data.
- [ ] Raw throwables not logged if providers/HTTP clients can embed secrets in messages/causes.
- [ ] SQL bind parameter logging and DB connection errors do not leak credentials.
- [ ] Gateway/Ingress/WAF access log formats verified not to capture queries, auth headers, or bodies.
- [ ] Distributed tracing/APMs do not export `url.full`, auth headers, cookies, raw exceptions, or secret-bearing message payloads.
- [ ] Metric labels are low-cardinality and free of secret user/session/key identifiers.
- [ ] Frontend/mobile/desktop session replay/DOM/network telemetry does not capture credentials.
- [ ] Support HARs, screenshots, and diagnostic bundles enforce scope/approval/sanitization/retention.
- [ ] CI/CD never prints environment variables, credentialed commands, raw HTTP transcripts, or secret configs.
- [ ] CI artifacts/caches/runner logs and terminal recordings governed.
- [ ] Secret manager/KMS operations audited via refs/statuses, not raw secrets.
- [ ] Source-side prevention paired with collector secondary redaction; no single reliance on regex.
- [ ] Collectors fail closed on unsafe events or isolate under review, never failing open to raw.
- [ ] Scanner/DLP alerts never send matched credential values to tickets/emails/Slack.
- [ ] Synthetic sentinel corpus covers headers, bodies, queries, cookies, OAuth flows, SQL, exceptions, traces, metrics, and CI.
- [ ] Tests cover success, failure, retry, timeout, async, vendor/client errors, and collector failure.
- [ ] Tests inspect sources **and telemetry sinks** in scope, not stdout alone.
- [ ] Where sampling could skip events, deterministic test paths/logic are used.
- [ ] Negative tests show zero sentinels while positive tests preserve safe audit metadata.
- [ ] Automated tests run when SDKs/agents/logging configs/gateways/vendors change.
- [ ] Purpose-based access controls govern dashboards, security audits, incident evidence, and vendor support.
- [ ] Data classification/retention/backup/deletion plans cover logs/traces/metrics and copies.
- [ ] Raw secrets never kept “for forensics”; evidence requires dedicated scope and special access if genuinely needed.
- [ ] Credential leak runbook covers stopping source capture, revoking/rotating, scoping sinks, checking misuse, cleanup, and verification.
- [ ] Revocation/rotation not confused with deleting historical logs.
- [ ] Deleting hot indexes not confused with deleting cold archives, SIEM backups, or vendor copies.
- [ ] Restore reconciliation prevents reopening access to remediated log copies.
- [ ] Owners and policy versions assigned for telemetry schemas, IAM, retention, and incident response.
- [ ] Findings separate `VERIFIED`/`PENDING`/`UNVERIFIED`, never assuming “zero credential leaks”.
- [ ] Minimal investigative data maintained without creating out-of-purpose secret or personal-data copies.

## 33. Summary: observe behavior, do not copy secrets

A sound **Do not log credentials** design answers six questions:

1. **What:** Which values grant authentication/authorization and must never enter telemetry?
2. **Where:** Where can credentials cross browsers, gateways, Spring Boot, HTTP clients, DBs, queues, traces, metrics, CI, collectors, SIEMs, APMs, and archives?
3. **How to prevent:** Why are **structured allowlists and source-side non-capture** far more reliable than logging raw payloads and regex-redacting afterward?
4. **Who:** Who reads logs/traces/alerts, who governs secret managers and investigative data, and how is access scoped by purpose?
5. **How to test:** What evidence do synthetic sentinels, negative/positive tests, end-to-end sink checks, and version-scoped regressions provide?
6. **What if leaked:** Must credentials be revoked/rotated, how far can logs/copies be remediated, and which residual gaps must be reported?

**Takeaway:** **Not logging credentials is a data protection principle applied at the point of telemetry generation**, not a string-masking trick after storage. Record **only sufficient events, outcomes, reason codes, and correlation references**, never passwords, tokens, API keys, cookies, secrets, signed URLs, or key material; block raw capture in gateways, applications, HTTP clients, SQL, traces, metrics, frontends, and CI; run **end-to-end synthetic regressions**, apply access/retention controls to log copies, and maintain an **incident response plan to rotate/revoke and remediate spread data**. A safe conclusion states **verified scope, uninspected sinks, and copy-erasure limits**, never substituting “we have redaction” for evidence.
