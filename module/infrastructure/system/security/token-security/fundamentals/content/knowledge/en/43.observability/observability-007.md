# Controlled Logging of Issuer, Client ID, and Subject

> **Chapter:** Observability  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS  
> **Context:** Observing the secure token lifecycle and OAuth 2.0/OIDC operations; distinguishing JWTs, opaque tokens, access tokens, and refresh tokens; verifying claims, scopes, and audiences; storage, revocation, and preventing token theft or replay.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why logging **issuer (`iss`), client ID, and subject (`sub`)** is valuable for authentication and authorization investigations.
2. Distinguish permitted log data from credentials or sensitive claims that must never be logged.
3. Design a structured log schema, field allowlist, identifier pseudonymization, and access controls.
4. Choose how to log issuer/client/subject based on sensitivity, correlation needs, and privacy requirements.
5. Avoid placing subjects or client IDs into metric labels where they cause high cardinality and data leakage.
6. Test redaction, pseudonymization, retention, audit trails, and incident investigation capabilities without storing raw tokens.

## 1. Why Log Issuer, Client ID, and Subject?

In an OAuth 2.0/OIDC system, a request often traverses multiple components: an API gateway, resource server, authorization server, service-to-service clients, and observability platforms. When a `401`/`403` error occurs, a token is revoked, or a client calls an API abnormally, operations teams need to know:

- Which **issuer** issued the token?
- Which OAuth **client** is requesting the token or calling the resource?
- Which **subject** does the token represent?
- Did the request authenticate successfully or fail?
- Which audience/scope did the resource server accept?
- Where and under which policy was the authorization decision made?

The fields **`iss`**, **`client_id`**, and **`sub`** are valuable for correlation and auditing. Yet they can also expose identity topology, internal application names, user identifiers, or account linkage information. Therefore, logs must have a clear purpose, record only necessary fields, restrict reader access, and enforce appropriate retention periods.

**Principle:** Log *verified authentication context* in a controlled form; never log the credentials used to prove identity.

~~~mermaid
flowchart LR
    R["Incoming request"] --> V["Token validation<br/>issuer, signature/introspection,<br/>audience, expiry"]
    V --> C["Build safe auth context<br/>issuer alias, client alias,<br/>subject reference"]
    C --> L["Structured security log"]
    C --> M["Low-cardinality metrics"]
    L --> SIEM["Restricted log platform"]
    M --> MON["Metrics / dashboards"]
~~~

Logs, metrics, and audit events serve different purposes. Logs can retain per-request details under restricted access; metrics should aggregate over low-cardinality labels; audit trails record critical security actions with dedicated integrity and retention controls.

## 2. Understanding Issuer, Client ID, and Subject Accurately

### Issuer (`iss`)

**Issuer** identifies the Authorization Server that issued the token. Resource servers use the issuer to select the appropriate trust configuration, public keys/JWKS, or introspection endpoint.

Example:

~~~json
{
  "iss": "https://identity.example.com/realms/workforce"
}
~~~

You can log a registered **issuer alias** such as `workforce-idp` instead of the full URI. Aliases help operations identify token origins while avoiding accidentally exposing internal URLs, realm names, tenant naming, or deployment details in general logs.

Extract the issuer from a token **only after** the token has been verified against allowed issuer configurations. If a token carries an untrusted issuer, do not treat the self-asserted `iss` value as a trusted identifier; record a code such as `untrusted_issuer` and an appropriate reason code.

### Client ID (`client_id`)

**Client ID** identifies the registered OAuth client, such as a service, web application, or batch worker. While usually not a secret, it can still reveal application names, system topology, service relationships, or environments.

Map client IDs to managed **client aliases**, such as `orders-service-prod`, `mobile-app-prod`, or `partner-17`. If raw client IDs must be retained for investigation, log them only in access-restricted audit streams with approved retention.

Do not confuse related concepts:

- **`client_id`** identifies the OAuth client per the authorization server.
- **`sub`** identifies the token's subject per the issuer.
- **`azp`** in OpenID Connect may represent the authorized party in certain ID tokens.
- **`act`** may represent the actor in certain token profiles.
- Workload identity from mTLS/service mesh is connection identity, not automatically identical to the OAuth client ID.

Not every token contains all of these claims. Follow the Authorization Server's actual token profile and metadata.

### Subject (`sub`)

**Subject** is the identifier of the principal represented by the token. A subject may be a user, service account, or another principal type depending on the grant and issuer.

Example:

~~~json
{
  "sub": "user-92841",
  "client_id": "orders-service"
}
~~~

Subject is often linkable to a real account. Consequently, logging raw subjects across all application logs can create a behavioral tracking repository for users. A better default is to use a **pseudonymized subject reference** for routine operational logs; record raw subjects only in controlled audit logs when there is an explicit business or legal requirement.

Trust the subject only after the token or introspection response has been verified. Never read subject from client-supplied headers like `X-User-Id`, request bodies, or trace baggage.

## 3. Verify Before Logging

Logging identity fields from a token prior to verification can cause the system to record forged data crafted by an attacker. A request bearing a forged JWT with `sub=admin` must never generate logs implying that `admin` actually called the API.

### JWT Access Tokens

Before using claims for logging:

- Verify the signature using a key belonging to a trusted issuer.
- Allow only configured algorithms; never let the token choose algorithms outside policy.
- Verify `iss`, `aud`, `exp`, `nbf` (if present), and the token profile.
- Distinguish access tokens from ID tokens; never accept an ID token in place of an access token for resource APIs.
- Map `client_id`, `sub`, tenant, and scope according to the issuer's actual schema.
- If the token is invalid, log only the reason code and safe request origin; never trust unverified claims.

### Opaque Access Tokens

Opaque tokens cannot be decoded locally to extract claims. Resource servers typically use introspection or a protected lookup mechanism. Only log `active`, subject, client metadata, or scopes after the introspection response has been verified and bound to the request in flight.

If introspection times out or fails, log `introspection_unavailable` or an equivalent error code. Never infer subject/client from the opaque token string itself.

### Client Authentication

When logging token endpoint activity, obtain client identity from the result of client authentication such as HTTP Basic, `private_key_jwt`, mTLS, or a registered mechanism. Never log a client ID read from the request body as an authenticated client before credentials have been verified.

## 4. Data Classification: What to Log and What Not to Log?

| Field | Default Operational Log | Restricted Audit | Notes |
|---|---|---|---|
| Issuer alias | Yes | Yes | Alias from trusted registry |
| Raw issuer URI | Only when needed | Possible | May expose realm/topology |
| Client alias | Yes | Yes | Stable name, contains no secrets |
| Raw `client_id` | Policy-dependent | Possible | May reveal service/partner names |
| Raw subject | Usually no | Only when needed | May be a personal identifier |
| HMAC subject reference | Possible | Possible | Pseudonymous; still requires protection |
| Audience/resource alias | Yes | Yes | Use registered values |
| Scope/authority | Selective | Yes | Log only needed scopes; avoid dumping all claims |
| Token type | Yes | Yes | E.g., `access_token`, `opaque`/`jwt` |
| Token expiry bucket | Possible | Possible | Avoid logging unnecessary claims |
| Token value / Authorization header | **No** | **No** | Bearer credential |
| Refresh token | **No** | **No** | Credential capable of minting new access tokens |
| Client secret / password | **No** | **No** | Authentication secret |
| Private key / key material | **No** | **No** | Never log in any log |
| Full JWT payload | **No** | **No** | May contain PII and sensitive permissions |
| Raw cookie/session | **No** | **No** | Could enable session hijacking |

Never log `Authorization` headers, cookies, refresh tokens, client assertions, private keys, secrets, or complete token endpoint request/response payloads. Logging even a signed JWT exposes a usable bearer credential; a signature does not turn a token into public data.

## 5. Subject Pseudonymization for Controlled Correlation

If operations teams need to know that multiple requests share the same subject without exposing real identity, use **HMAC-SHA-256** with a separately managed pseudonymization key.

Example of generating a subject reference:

~~~text
subject_ref = HMAC-SHA-256(
    dedicated_log_key,
    environment + issuer_alias + tenant_id + subject
)
~~~

Including issuer and tenant prevents collisions between two subjects sharing the same ID string across different issuers or tenants. Including environment separates staging and production data. You can add a purpose/domain separator such as `auth-log-subject-v1` so the same subject does not yield the same reference across different processing contexts.

### Java Example

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class SubjectPseudonymizer {

    private final SecretKey logKey;
    private final String keyVersion;
    private final String environment;

    public SubjectPseudonymizer(
            SecretKey logKey,
            String keyVersion,
            String environment
    ) {
        this.logKey = logKey;
        this.keyVersion = keyVersion;
        this.environment = environment;
    }

    public String reference(
            String issuerAlias,
            String tenantId,
            String subject
    ) throws GeneralSecurityException {
        String canonical = String.join(
            "\n",
            "auth-log-subject-v1",
            environment,
            issuerAlias,
            tenantId == null ? "" : tenantId,
            subject
        );

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(logKey);

        byte[] digest = mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8)
        );

        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);
    }

    public String keyVersion() {
        return keyVersion;
    }
}
~~~

The HMAC key must be retrieved from a KMS/secret manager with least-privilege permissions, never hardcoded in source code or stored alongside logs. Instantiate a new `Mac` per invocation because `Mac` is not designed for concurrent multi-threaded use. In production, handle exceptions by failing closed for emitting the subject reference and avoid falling back to logging the raw subject.

### Pseudonymization Is Not Anonymization

An HMAC subject reference can still link the actions of the same principal across multiple events. Anyone holding the key or access to mapping data can link the reference back to real identity. Therefore:

- Treat subject references as pseudonymous data requiring controls.
- Never expose references in public dashboards or metric labels.
- Restrict retention periods and lookup permissions.
- Have a rotation plan for pseudonymization keys.
- Log the key version so data can be interpreted across key rotation boundaries.
- Never reuse the same HMAC key for logs, analytics, marketing, or other purposes.

If correlation is needed over a specific period, a key version can be retained for that retention window. Upon key rotation, new references will differ; do not retain old keys indefinitely merely to preserve linkability.

## 6. Designing a Structured Log Schema

Logs should be structured events rather than concatenating all claims into an unmanageable string.

Example of a safe event:

~~~json
{
  "event": "oauth_access_token_validation",
  "outcome": "success",
  "reason_code": "validated",
  "issuer_alias": "workforce-idp",
  "client_alias": "orders-service-prod",
  "subject_ref": "hmac:v3:Q2x...",
  "subject_ref_key_version": "v3",
  "tenant_alias": "tenant-a",
  "audience": "orders-api",
  "scope_summary": ["orders.read"],
  "token_format": "jwt",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "service": "orders-api",
  "environment": "production",
  "timestamp": "2026-11-23T10:30:00Z"
}
~~~

Values in this example are dummy data. `subject_ref` is not a token and cannot be used to call APIs, yet it must still be protected as pseudonymous data.

### Field Groups a Schema Should Include

| Group | Suggested Fields | Purpose |
|---|---|---|
| Event | `event`, `timestamp`, `outcome`, `reason_code` | Understand what happened |
| Request | `trace_id`, `request_id`, `route`, `method` | Correlate requests |
| Service | `service`, `environment`, `deployment_version` | Identify handling component |
| Issuer | `issuer_alias` | Identify verified token source |
| Client | `client_alias`, `grant_type` | Identify OAuth client |
| Subject | `subject_ref`, `key_version` | Controlled correlation |
| Authorization | `audience`, `scope_summary`, `policy_decision` | Understand permissions used |
| Token metadata | `token_format`, `token_type`, `expiry_bucket` | Investigate token lifecycle |
| Failure | `reason_code`, `validation_stage` | Classify errors |

You do not need to log every field on every event. Record only fields relevant to the decision and investigative purpose. Never serialize `Jwt`, `Authentication`, or request security context objects directly, as they may contain token values and unnecessary claims.

## 7. Logging Example in Spring/Java

Suppose an application uses Spring Security Resource Server and has already verified a JWT before invoking a controller or service. You can build an audit event from allowlisted fields.

Example using SLF4J 2.x fluent logging:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;

public class TokenAuditLogger {

    private static final Logger log =
        LoggerFactory.getLogger("SECURITY_AUDIT");

    private final SubjectPseudonymizer pseudonymizer;
    private final IssuerRegistry issuerRegistry;
    private final ClientRegistry clientRegistry;
    private final TenantRegistry tenantRegistry;

    public TokenAuditLogger(
            SubjectPseudonymizer pseudonymizer,
            IssuerRegistry issuerRegistry,
            ClientRegistry clientRegistry,
            TenantRegistry tenantRegistry
    ) {
        this.pseudonymizer = pseudonymizer;
        this.issuerRegistry = issuerRegistry;
        this.clientRegistry = clientRegistry;
        this.tenantRegistry = tenantRegistry;
    }

    public void accepted(
            JwtAuthenticationToken authentication,
            String tenantId,
            String traceId
    ) throws GeneralSecurityException {
        var jwt = authentication.getToken();

        String issuerAlias = issuerRegistry.aliasForVerifiedIssuer(
            jwt.getIssuer()
        );
        String clientAlias = clientRegistry.aliasForVerifiedClientOrUnknown(
            jwt.getClaimAsString("client_id")
        );
        String tenantAlias = tenantRegistry.aliasForVerifiedTenantOrUnknown(
            tenantId
        );
        String subjectRef = pseudonymizer.reference(
            issuerAlias,
            tenantId,
            jwt.getSubject()
        );

        log.atInfo()
            .addKeyValue("event", "oauth_access_token_validation")
            .addKeyValue("outcome", "success")
            .addKeyValue("issuer_alias", issuerAlias)
            .addKeyValue("client_alias", clientAlias)
            .addKeyValue("subject_ref", subjectRef)
            .addKeyValue(
                "subject_ref_key_version",
                pseudonymizer.keyVersion()
            )
            .addKeyValue("tenant_alias", tenantAlias)
            .addKeyValue("trace_id", traceId)
            .addKeyValue("token_format", "jwt")
            .log("Access token validated");
    }
}
~~~

This is an illustrative example; adjust it to your Spring Security and SLF4J versions. `IssuerRegistry`, `ClientRegistry`, and `TenantRegistry` must map verified metadata to managed aliases. `aliasForVerifiedClientOrUnknown` handles tokens lacking a `client_id` claim using a non-identifying value like `unknown`/`not_applicable`; never guess it from headers. `tenantId` passed to the pseudonymizer must be the server-verified tenant context; logs record only the tenant alias.

If the application uses opaque tokens, build events from verified `Authentication`/introspection metadata. Never attempt to call `getToken()` as a JWT when the actual principal is not a `JwtAuthenticationToken`.

### Logging Validation Failures

For tokens with invalid signatures or untrusted issuers, do not log unverified subject/client claims as real identities. Example failure event:

~~~json
{
  "event": "oauth_access_token_validation",
  "outcome": "failure",
  "reason_code": "invalid_signature",
  "issuer_alias": "untrusted",
  "client_alias": "unknown",
  "subject_ref": null,
  "validation_stage": "jwt_signature",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

You can log an issuer alias derived from request/route configuration or the selected verification source, while clearly distinguishing `configured_issuer` from `verified_issuer`. Never log `sub` from an invalid token to prevent attackers from polluting audits with arbitrary identifiers.

## 8. Issuer and Client ID: Aliases, Normalization, and Allowlists

Issuer/client IDs should be mapped through a configured registry rather than taking arbitrary strings directly from tokens and logging them verbatim.

### Issuer Registry

- Store an exact list of trusted issuer URIs.
- Map URIs to short, stable aliases.
- Do not normalize loosely in ways that could collapse two distinct issuers into one.
- Never follow redirects or token-supplied URLs to fetch JWKS.
- For unrecognized issuers, log `untrusted` alongside a reason code.

### Client Registry

- Map verified client IDs to operational aliases.
- Separate production/staging and partner environments.
- Maintain `enabled`/`disabled` status and ownership metadata to support investigations.
- Never put secrets, certificate private keys, or assertions into registry logs.
- Never log a self-asserted client ID from a request as an authenticated client.

### Normalization and Length Control

Bound log field sizes, and filter control characters and newlines to prevent log injection. Do not arbitrarily truncate strings before looking up aliases, as truncation can cause two distinct IDs to collide. Use an alias registry and fixed reason codes to keep the schema stable.

## 9. Never Put Subject/Client ID into Metric Labels

Metrics are usually stored with labels/tags. Adding high-volume subjects or client IDs to metrics causes cardinality to spike, consuming excessive memory, slowing queries, or triggering ingestion rejections.

**Avoid:**

~~~text
http_requests_total{
  subject="user-92841",
  client_id="client-unique-123",
  tenant_id="tenant-very-many"
}
~~~

**Use bounded-value labels instead:**

~~~text
token_validation_total{
  issuer_alias="workforce-idp",
  token_format="jwt",
  outcome="success",
  reason_code="validated"
}
~~~

Suitable metric examples:

- `token_validation_total{issuer_alias, token_format, outcome, reason_code}`
- `token_exchange_total{client_class, audience_alias, outcome}`
- `token_introspection_duration_seconds{issuer_alias, outcome}`
- `authorization_denied_total{service, policy_code, resource_type}`
- `jwt_unknown_kid_total{issuer_alias}`

Avoid labels for `sub`, raw `client_id`, token ID, email, unbounded tenant IDs, or full URLs containing identifiers. If per-client breakdown is needed, use `client_class` or a bounded set of client groups.

### Logs and Metrics Serve Different Needs

- **Logs:** per-event details, controlled subject reference, trace ID, reason code.
- **Metrics:** aggregated counts, latency, and outcomes with low-cardinality labels.
- **Traces:** connect service hops; add identity attributes only after privacy/cardinality review, and never attach raw tokens.

Do not use metrics as an audit store, and do not use logs as a substitute for aggregated metrics.

## 10. Correlation Across Microservices

A request may traverse a gateway, Orders Service, Inventory Service, and Payment Service. Investigation requires correlation without leaking tokens into logs.

~~~mermaid
sequenceDiagram
    participant G as API Gateway
    participant O as Orders Service
    participant I as Inventory Service
    participant P as Payment Service
    G->>O: Request + trace context
    Note over G,O: Log issuer/client alias<br/>subject_ref + trace_id
    O->>I: Request + token suited for Inventory API
    Note over O,I: Preserve trace_id; never log bearer token
    I-->>O: Response
    O->>P: Request + token suited for Payment API
    Note over O,P: Log actor/client alias<br/>subject_ref per policy
    P-->>O: Response
    O-->>G: Response
~~~

### Trace ID Is Not a Token ID

- **`trace_id`** links spans within the same distributed trace.
- **`request_id`** identifies a single request or operation per system convention.
- **`subject_ref`** links events belonging to a pseudonymized subject.
- **`jti`** is a JWT ID when the token includes that claim; never use it in place of a trace ID, and consider pseudonymization if it must be logged.
- **`access token`** is a credential; never place it in trace baggage, span events, or propagation headers outside protocol needs.

Do not accept arbitrary trace context from the Internet without bounding size and validity. W3C trace context is tracing metadata, not proof of authentication or authorization.

### Token Exchange

When a service exchanges a token to call a downstream service, logs can record:

- Pseudonymized subject reference of the represented principal.
- Verified client alias/actor alias.
- Audience alias of the newly issued token.
- Granted scopes in allowlist or summary form.
- Outcome and trace ID.

Never log `subject_token`, `actor_token`, new `access_token`, or `refresh_token`. If token exchange fails, log a reason code such as `invalid_subject_token`, `unauthorized_client`, `invalid_target`, or a standardized internal code—never the raw request body.

## 11. Event and Reason Code Classification

Use fixed reason codes so logs can be aggregated and alerted on without parsing free-form error strings.

| Event | Suggested Outcome/Reason Code | Meaning |
|---|---|---|
| Token validation | `validated` | Token accepted |
| Token validation | `invalid_signature` | Invalid signature |
| Token validation | `untrusted_issuer` | Issuer not in trust configuration |
| Token validation | `audience_mismatch` | Token not intended for this API |
| Token validation | `expired` | Token expired |
| Token validation | `not_yet_valid` | Token not yet valid |
| Token validation | `revoked_or_inactive` | Token no longer active |
| Client authentication | `invalid_client` | Client failed authentication |
| Token exchange | `exchange_denied` | Policy disallowed token exchange |
| Authorization | `insufficient_scope` | Missing required scope |
| Authorization | `tenant_mismatch` | Tenant context mismatch |
| Authorization | `resource_access_denied` | Lacks permission on resource |
| Introspection | `introspection_unavailable` | Unable to verify token status |

Do not put full exception messages into `reason_code` because messages may contain URLs, request data, subjects, or credentials. You may record the exception class and a filtered error category in technical logs with appropriate access controls.

## 12. Access Control, Retention, and Log Protection

Identity logs may contain personal data or sensitive system topology. Protect logs as security assets.

### Access Control

- Only authorized operations/security/audit teams may read streams containing subject references.
- Separate general operational logs from audit streams holding raw subjects if raw subjects are truly required.
- Enforce RBAC/ABAC, SSO, and MFA on logging platforms.
- Audit searches, exports, and access to sensitive logs.
- Do not grant all developers or vendors default read access to production identity logs.
- Encrypt in transit and at rest; manage keys separately from log data.

### Retention

- Define retention by purpose: troubleshooting, security investigation, auditing, and legal obligations.
- Delete or aggregate data once retention expires.
- Do not retain raw subjects longer than approved needs.
- Check copies in backups, archives, SIEMs, and data lakes; retention must apply across all replicas.
- Maintain a controlled, audited legal-hold process if required.

### Integrity

For critical audit events, consider append-only logs, immutable storage, checksums/signatures, or tamper-evident controls as required. Protect logs against a compromised service writing forged events by using workload identities and per-source write permissions.

## 13. Log Injection and Attacker-Controlled Data

Claim or header values may contain control characters, newlines, very long strings, or confusable Unicode characters. If logged directly, an attacker can forge log entries, break JSON structure, or corrupt dashboards.

Controls:

- Derive identity only from verified tokens or client authentication results.
- Prefer an alias registry over logging free-form strings.
- Validate lengths and encodings; escape properly using a JSON encoder.
- Never build log strings by concatenating unencoded input data.
- Keep reason codes inside an enum/allowlist.
- Limit field counts and event sizes.
- Test CR/LF, control characters, Unicode confusables, and duplicate headers.
- Never log raw tokens for parsing debug purposes.

Unsafe example:

~~~java
log.info("Authentication failed for subject: " + rawSubject);
~~~

A safer approach is logging verified/transformed fields with a structured logger:

~~~java
log.atWarn()
    .addKeyValue("event", "token_validation")
    .addKeyValue("outcome", "failure")
    .addKeyValue("reason_code", "untrusted_issuer")
    .addKeyValue("subject_ref", null)
    .log("Token rejected");
~~~

Do not rely on placeholders or post-hoc redaction after a secret has already reached a log sink; prevent sensitive data from entering events at the source.

## 14. Testing That Logs Do Not Leak Credentials

Automated tests must verify the log schema and redaction. Relying solely on code review and hoping developers will not add dangerous logs later is insufficient.

| Test Case | Execution | Expected Result |
|---|---|---|
| Valid token | Send valid JWT | Contains issuer/client alias and `subject_ref` per policy |
| Invalid signature token | Tamper signature or use wrong key | Does not log unverified subject |
| Unknown issuer | Use issuer outside allowlist | `issuer_alias=untrusted`; appropriate reason code |
| Missing `client_id` | Use token profile omitting that claim | `client_alias=unknown`/`not_applicable`; no guessing |
| Sensitive subject | Subject contains email/personal identifier | Operational logs contain only `subject_ref` |
| Raw Authorization header | Send bearer token | Never appears in logs |
| Refresh token | Call token endpoint | Never appears in logs |
| Client secret | Send invalid credential | Never appears in exceptions/logs |
| CR/LF injection | Claim/metadata contains newline | Event remains a single valid record with encoded fields |
| Oversized subject | String exceeds limit | Rejected or handled per policy without bloating logs |
| Pseudonymization key rotation | Rotate key version | Reference updates by version; no raw subject logged |
| Metric cardinality | Many subjects/client IDs | No labels created per subject or raw client ID |
| Access control | Unauthorized user queries logs | Denied and action audited |
| Retention | Retention window expires | Data deleted/aggregated per policy |

### Verifying Log Output with a Test Appender

Use a test appender or in-memory log collector to capture events in tests. After sending requests with dummy tokens, assert:

- Expected events and reason codes are present.
- Correct issuer/client aliases appear when tokens are verified.
- Subjects appear only as pseudonymized references in operational logs.
- No token strings, secrets, cookies, or raw `Authorization` headers exist.
- Log events are valid JSON and cannot be split into forged records via newlines.
- No claims outside the allowlist are logged.

Never place real tokens in test fixtures. Use dummy tokens containing test data that do not identify real people.

## 15. Incident Investigation Examples

### Scenario A — One Client Repeatedly Receives 401

Metrics dashboards show `token_validation_total` rising with `issuer_alias=partner-idp` and `outcome=failure`. Log events show:

- `issuer_alias` = `partner-idp`
- `client_alias` = `partner-sync`
- `reason_code` = `audience_mismatch`
- `service` = `orders-api`
- `trace_id` links to the upstream request

Operations teams can confirm the client is sending a token meant for another API without needing to view the bearer token or real subject.

### Scenario B — A Subject Makes Unusual High-Volume API Calls

The security team searches logs sharing the same `subject_ref` over a time window and compares services, outcomes, audiences, and traces. If real identity must be resolved, mapping lookup goes through an authorized, justified, and audited workflow.

Never promote `subject_ref` to a metric label or broadly accessible dashboard. The reference still allows correlating one user's activity.

### Scenario C — Forged Token Self-Asserts `sub=admin`

An attacker sends a JWT with an invalid signature and payload `sub=admin`. The resource server rejects it during signature validation. Logs record only:

~~~json
{
  "event": "oauth_access_token_validation",
  "outcome": "failure",
  "reason_code": "invalid_signature",
  "issuer_alias": "untrusted",
  "subject_ref": null
}
~~~

Thus the system avoids generating misleading audit events suggesting an administrator made the request.

### Scenario D — A Disabled Client Continues Appearing

Logs show `client_alias=old-billing-client` alongside `reason_code=invalid_client`. Operations teams can track how often the old credential is used, source services, and request timestamps. Never log the disabled secret; if version correlation is needed, log a managed non-sensitive `credential_version_id`.

## 16. Production Design Checklist

- Are issuer/client ID/subject extracted only after verification rather than from untrusted input?
- Are issuer URIs mapped to an allowlisted alias?
- Are client IDs mapped to stable client aliases?
- Are subjects pseudonymized with issuer, tenant, environment, and purpose?
- Are raw subjects genuinely necessary in audits? Who can read them and for how long?
- Are access tokens, refresh tokens, `Authorization` headers, cookies, client secrets, or private keys logged at any layer?
- Does the structured log schema enforce a field allowlist and fixed reason codes?
- Are size limits, control-character escaping, and log-injection protections enforced?
- Are subjects/client IDs unnecessarily added to metric labels or span attributes?
- Are trace IDs used for correlation instead of passing bearer tokens?
- Does log access enforce RBAC/MFA, search/export auditing, encryption, and retention?
- Are pseudonymization keys managed and rotated independently from log data?
- Do automated tests verify raw credentials never appear in logs?
- For both JWTs and opaque tokens, are identity fields logged only after validation/introspection succeeds?
- Do failure events clearly distinguish verified issuer/client from untrusted claims?

## 17. Summary

Logging **issuer, client ID, and subject** aids in investigating token provenance, OAuth clients, and represented principals across multi-service architectures. However, these fields must be drawn from trusted verification results, recorded using a structured schema, and scoped strictly to operational needs.

In operational logs, prefer **issuer aliases**, **client aliases**, and **pseudonymized subject references**. Raw subjects should appear only in audit streams when there is an approved requirement, strict access control, and defined retention. Never log raw access tokens, refresh tokens, `Authorization` headers, client secrets, or private keys.

Metrics require low-cardinality labels; distributed tracing uses trace IDs to link service hops. Logs must be protected with access control, encryption, retention, integrity controls, and automated redaction tests. **Good observability explains authentication/authorization decisions without turning the logging platform into a credential store or an uncontrolled behavioral tracking archive.**
