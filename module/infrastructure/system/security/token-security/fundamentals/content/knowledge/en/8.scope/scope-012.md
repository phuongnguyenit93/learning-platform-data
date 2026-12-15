# Auditing Scope Issuance and Usage

In OAuth 2.0/OIDC, **scope** describes the access boundary a client requests and is permitted to use. To ensure security and accountability, a system must not only **check scopes** when APIs are called, but also know **who requested them, who or which policy approved them, which permissions the Authorization Server (AS) granted, where tokens were used, and what authorization outcomes occurred**.

That is the goal of **auditing scope issuance and usage**: creating a verifiable audit trail across the lifecycle of authorization grants, access tokens, refresh tokens, Resource Servers, and revocation. Auditing supports detecting privilege abuse, incident analysis, investigating stolen/replayed tokens, reviewing **least privilege**, and providing data for policy improvements.

This lesson belongs to the **Scope** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Beyond scope auditing, you must understand the trust model across user, client, AS, and API; distinguish JWT/opaque tokens and access/refresh tokens; and verify issuer, audience, claims, time, storage, revocation, and bearer token protections. Examples use hypothetical systems `orders-web`, `auth.example.test`, and `orders-api`, not a real production deployment.

> **Core principle:** *Audit is evidence of a past decision or action; it does not replace request-time authorization checks.* A `scope_granted` record does not on its own prove a current token is valid or a user may view a specific object.

## 1. What Questions Does Scope Auditing Answer?

A useful audit setup must answer questions across these layers:

| Layer | Investigative Question | Required Evidence |
|---|---|---|
| **Granting** | Which client requested which scopes? Which user/admin/policy approved or denied? | Authorization request, grant/consent decision, requested/granted scope sets, reason, and policy |
| **Token issuance** | Which client, subject, audience/API, lifetime, and grant did the AS issue the token for? | Token metadata, grant reference, `client_id`, `iss`, `aud`, granted scopes, TTL, grant type, and outcome |
| **Usage (enforcement)** | Which API accepted/rejected the token, which endpoint was called, which scope was required, and how were resource permissions evaluated? | Authenticated token context, route template, required scope, decision, reason code, and request correlation |
| **Changes and revocation** | Which permissions were expanded/narrowed, when was a grant canceled, and were tokens accepted afterward? | Grant change, revocation, refresh, introspection/revocation state, and subsequent API decisions |

Example: a reporting app only needs `orders:read`, yet the AS once also granted `orders:export`. Grant records show **granted permissions**; API records show **used permissions**. Combining both sources reveals overly broad scopes or suspicious data-export activity.

**Never conflate three states:** *requested* permissions, *granted* permissions, and *actually used* permissions.

## 2. Trust Boundaries and End-to-End Evidence Flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User / Admin
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    participant A as Audit Pipeline / SIEM

    C->>AS: Authorization request + requested scopes
    AS->>AS: Verify client, redirect, user/grant, policy
    AS->>U: Request consent if policy requires
    U-->>AS: Allow or deny
    AS->>A: authz.grant.decided (requested, granted, outcome)
    alt Valid grant
        AS-->>C: Authorization code
        C->>AS: Token request + PKCE / client authentication
        AS->>A: token.issued (client, audience, granted scope, TTL)
        AS-->>C: Access token (+ refresh token if applicable)
        C->>RS: API request with access token
        RS->>RS: Verify token + scope + object policy
        RS->>A: api.authorization.decided (scope, allow/deny, route)
        RS-->>C: 2xx / 401 / 403 / 404 depending on outcome
    else Denied
        AS-->>C: Authorization error
    end
    U->>AS: Revoke permission later (if applicable)
    AS->>A: grant.revoked / token.revoked
~~~

Key considerations:

- **The AS knows issuance decisions**, yet does not necessarily know every actual operation at the API if access tokens are self-verified JWTs.
- **The Resource Server knows request authorization decisions**, yet should not guess consent or grants from an unverified `scope` string.
- **The client is not a sole trusted audit source**, as clients can be compromised or deliberately omit logging actions.
- **The audit pipeline** receives records with source authentication, synchronized clocks, integrity protection, and appropriate access controls.
- **Resource ownership/tenant policy** must be evaluated independently from `scope`. Audit scope decisions and object-level decisions at a level sufficient for investigation without exposing sensitive data.

Across confidential clients, public clients, delegated user grants, or `client_credentials`, **actor and subject** information differs. Never assert a real human user exists when a token was issued for a service identity.

## 3. Events to Audit Across the Scope Lifecycle

Every product need not use identical event names, yet a **stable, versioned taxonomy** is valuable. These example names suggest an internal contract:

| Event Type | Source | When Recorded? | Key Attributes |
|---|---|---|---|
| `authz.request.received` | AS | Authorization request received | Client, request ID, requested scopes, resource |
| `authz.grant.decided` | AS | Policy/consent decides allow or deny | Requested scopes, granted scopes, decision, policy version, actor type |
| `authz.grant.changed` | AS | Grant expands/narrows rights or conditions | Before/after scope sets, grant ref, modifier person/source |
| `token.issued` | AS | Access token or refresh token issued | Grant/client ref, token type, audience, scope, expiry, issuance method |
| `token.refresh.decided` | AS | Refresh succeeds/fails | Grant/client ref, token family ref, outcome, reason (reuse, expired, revoked...) |
| `token.revoked` | AS | Token revoked via supported mechanism | Token ref, actor, reason, effective time |
| `authz.grant.revoked` | AS | User/admin/policy cancels grant | Grant ref, pre-revocation scope set, reason |
| `api.token.validation` | RS | Token accepted or rejected at authentication layer | Issuer/audience/result, failure category |
| `api.authorization.decided` | RS | Enforces scope, client/user, and resource rights | Route template, required scopes, granted scopes or scope reference, decision |
| `security.scope.anomaly` | Detection/SIEM | Risk indicators detected | Rule ID/version, correlated events, confidence, investigation status |

**Do not require logging every meaningless technical step** if it causes massive duplication; instead, ensure key control points produce evidence. One request may emit both token validation and authorization decision events, yet they must be correlatable without double-counting usage.

### Standardized Outcome Categories

Use `outcome` and `reason_code` with a managed vocabulary, for example:

- `ALLOW` / `DENY` / `ERROR`: decision or execution result, separating authorization decisions from system errors.
- `SCOPE_GRANTED`, `SCOPE_REDUCED`, `USER_DENIED`, `POLICY_DENIED`.
- `INVALID_TOKEN`, `INVALID_AUDIENCE`, `EXPIRED_TOKEN`, `INSUFFICIENT_SCOPE`.
- `OBJECT_POLICY_DENIED`, `TENANT_BOUNDARY_DENIED`, `REVOKED_GRANT`, `REFRESH_REUSE_DETECTED`.
- `AUDIT_SINK_UNAVAILABLE` as an operational event when evidence cannot be recorded per policy.

Never log merely `HTTP 403` and assume the cause is missing scope. `403` can stem from ACLs, tenants, policies, or business conditions; `404` may also be used to conceal the existence of unauthorized resources.

## 4. Designing Audit Schemas: Informative Enough to Investigate, Without Leaking Secrets

A good audit record must be **structured** and correlatable across services, without becoming a token copy or sensitive-data store.

| Data Group | Suggested Fields | Reason |
|---|---|---|
| **Event identity** | `event_id`, `event_type`, `schema_version` | Deduplication, contract tracing, and distinguishing versions |
| **Timestamps** | `occurred_at`, `observed_at` | Separates when the action occurred from when logs received it |
| **Source** | `source_service`, `environment`, `issuer` | Traces back to trusted AS/RS |
| **Correlation** | `correlation_id`, `trace_id`, `grant_ref`, `token_ref` | Links issuance/usage/revocation without storing raw tokens |
| **Principals** | `actor_type`, `actor_ref`, `subject_ref`, `client_id` | Distinguishes user, admin, service, client, and represented user |
| **Permissions** | `requested_scopes`, `granted_scopes`, `required_scopes` | Verifies whether granted and used scopes match |
| **Recipient** | `audience`, `resource_server`, `route_template` | Prevents wrong-API token confusion and aids aggregation |
| **Outcome** | `outcome`, `reason_code`, `policy_version` | Explains why allow/deny occurred at that moment |
| **Security & ops** | `token_type`, `grant_type`, `expires_at`, `assurance_ref` | Clarifies context and token lifecycle |
| **Controlled context** | `tenant_ref`, `resource_type`, `request_risk_band` | Investigates resource permissions while minimizing private data |

**Distinguish three timestamps:** when the event occurred, when the log system ingested it, and when the token/authorization grant becomes effective or expires. Synchronize clocks via a trusted source and store UTC in ISO 8601 to establish ordering.

### What Must Never Be Put in Logs?

- **Never store raw access tokens, refresh tokens, ID tokens, authorization codes, client secrets, passwords, PKCE `code_verifier`, or session cookies.**
- Never log `Authorization` headers, full URLs containing secrets in queries, or complete token responses.
- Never store raw JWT payloads just because they can be Base64url-decoded; they may contain PII and sensitive claims.
- Minimize emails, full IP addresses, detailed user agents, filenames, order numbers, and sensitive internal IDs unless genuinely required for audit goals. Consider pseudonymization, tiered read access, and retention limits.
- Never allow user-controlled strings into logs without canonicalization/escaping, to prevent log injection or format corruption.

Instead, use **reference identifiers generated by AS/RS** and, when linking without exposing original IDs, **controlled pseudonyms**. For example, `grant_ref` is an internal identifier rather than the authorization code; `token_ref` can be a safe reference ID from the AS or an HMAC of the token ID with a correlation-only key. Never use password/secret hashes or reuse the same pseudonym indefinitely across all systems if unnecessary.

If using HMAC to generate token references from guessable values, the HMAC key must live inside a trusted service and be managed per policy. An unkeyed hash of a low-entropy ID is **insufficient** protection against reversal.

## 5. Sample Audit Records

### 5.1. AS Recording an Issuance Decision

Example where `orders-web` requests `orders:read` and `orders:export`, yet policy approves only reading:

~~~json
{
  "schema_version": 1,
  "event_id": "ev-authz-102",
  "event_type": "authz.grant.decided",
  "occurred_at": "2026-11-23T10:01:05Z",
  "source_service": "authorization-server",
  "correlation_id": "req-flow-8f2",
  "actor_type": "user",
  "actor_ref": "usr-pseudo-71",
  "subject_ref": "usr-pseudo-71",
  "client_id": "orders-web",
  "grant_ref": "grant-ref-68",
  "audience": "https://orders-api.example.test",
  "requested_scopes": ["orders:read", "orders:export"],
  "granted_scopes": ["orders:read"],
  "outcome": "ALLOW",
  "reason_code": "SCOPE_REDUCED",
  "policy_version": "orders-authz-v4"
}
~~~

**Important:** log both **requested** and **granted** scopes; never conflate them. `outcome=ALLOW` means a restricted grant was approved, not that all requested scopes were granted.

If the user denies or policy rejects everything, the record must have `outcome=DENY`, an appropriate reason, and **must not** record that an access token was issued.

### 5.2. AS Recording Token Issuance

~~~json
{
  "schema_version": 1,
  "event_id": "ev-token-213",
  "event_type": "token.issued",
  "occurred_at": "2026-11-23T10:01:07Z",
  "source_service": "authorization-server",
  "correlation_id": "req-flow-8f2",
  "client_id": "orders-web",
  "grant_ref": "grant-ref-68",
  "token_ref": "tok-pseudo-213",
  "token_type": "access_token",
  "grant_type": "authorization_code",
  "audience": "https://orders-api.example.test",
  "granted_scopes": ["orders:read"],
  "expires_at": "2026-11-23T10:11:07Z",
  "outcome": "ALLOW",
  "reason_code": "TOKEN_ISSUED"
}
~~~

`token_ref` is only an audit correlation code, **not a real access token**. The token endpoint may issue a refresh token per separate policy; if auditing refresh token issuance is required, emit a separate event with the appropriate token type and never store the refresh token value.

### 5.3. API Recording Scope Usage

~~~json
{
  "schema_version": 1,
  "event_id": "ev-api-901",
  "event_type": "api.authorization.decided",
  "occurred_at": "2026-11-23T10:02:00Z",
  "source_service": "orders-api",
  "correlation_id": "api-req-55a",
  "issuer": "https://auth.example.test",
  "client_id": "orders-web",
  "subject_ref": "usr-pseudo-71",
  "grant_ref": "grant-ref-68",
  "token_ref": "tok-pseudo-213",
  "audience": "https://orders-api.example.test",
  "http_method": "GET",
  "route_template": "/orders/{orderId}",
  "resource_type": "order",
  "tenant_ref": "tenant-pseudo-4",
  "required_scopes": ["orders:read"],
  "verified_scopes": ["orders:read"],
  "outcome": "ALLOW",
  "reason_code": "SCOPE_AND_OBJECT_POLICY_PASSED",
  "policy_version": "orders-resource-v8"
}
~~~

This record must come from the **Resource Server after verifying token and permission policy**, not from a client-supplied `scope` header. Never put `/orders/123?token=...` in URL fields; use the route template `/orders/{orderId}` and resource type to reduce data exposure or excessive cardinality.

### 5.4. API Denying an Operation Missing Scope

~~~json
{
  "schema_version": 1,
  "event_id": "ev-api-902",
  "event_type": "api.authorization.decided",
  "occurred_at": "2026-11-23T10:03:00Z",
  "source_service": "orders-api",
  "correlation_id": "api-req-56b",
  "client_id": "orders-web",
  "token_ref": "tok-pseudo-213",
  "http_method": "POST",
  "route_template": "/orders/export",
  "required_scopes": ["orders:export"],
  "verified_scopes": ["orders:read"],
  "outcome": "DENY",
  "reason_code": "INSUFFICIENT_SCOPE",
  "http_status": 403,
  "policy_version": "orders-resource-v8"
}
~~~

The four JSON snippets above are only illustrative models, not mandatory standard schemas. In real systems, `grant_ref` might not reach the API or tokens might not carry that info. When no trusted correlation source exists, **record missing references rather than fabricating them or relying on client-declared data**.

## 6. Linking the Chain: Grant → Token → API → Revocation

Scope auditing often fails because AS logs and API logs cannot be correlated.

~~~mermaid
flowchart LR
    A["authz.grant.decided\n(grant_ref)"] --> B["token.issued\n(token_ref, grant_ref)"]
    B --> C["api.authorization.decided\n(token_ref or trusted mapping)"]
    B --> D["token.refresh.decided\n(token family ref)"]
    D --> E["new token.issued"]
    F["authz.grant.revoked\n(grant_ref)"] --> G["Check post-revocation requests"]
    E --> G
    C --> G
~~~

A correlation scheme should support:

1. **Authorization transaction ID** linking `state`/PKCE and AS decision outcomes, while **not logging `state`/`code_verifier` themselves** unless required and never logging authorization codes.
2. **Grant reference** identifying which authorization grant enabled token issuance.
3. **Token reference** distinguishing specific tokens; use AS-issued IDs or protected pseudonyms, never raw tokens.
4. **Refresh token family reference** if the AS uses rotation to trace refresh chains and handle reuse.
5. **Request/trace correlation ID** across gateway, APIs, and downstream services, with trust and length limits, to link decisions.
6. **Issuer/audience/client_id** to distinguish the same user signing in across multiple ASs/clients/APIs.

Not every token has a `jti`, and `jti` may be unstable or meaningless outside a profile. With opaque tokens, APIs can obtain token references through introspection/trusted mappings. If individual tokens cannot be matched, audits can still correlate by grant/client/audience/request while **explicitly noting investigative limitations**.

**Avoid confusing correlation IDs with security proof.** Client-sent request IDs can be duplicated, spoofed, or used to distort logs. Gateways/services should generate trusted IDs or accept headers only with proper validation. Correlation does not replace JWT/introspection verification.

## 7. Auditing at the Authorization Server: Request, Decision, and Token Issuance

The AS holds the authoritative record of **requested permissions** and **granted permissions**.

### User-Involved Authorization Grants

At the authorization endpoint, audit:

- Which registered client sent the request; which method/response type was used, and whether the redirect URI passed or was rejected.
- Requested scopes, desired resource/audience, and authorization details constraints if the system uses RAR.
- Authoritative user/tenant/admin or policy source, **without copying sensitive authentication data**.
- `ALLOW`/`DENY` decision, granted scopes, scope-reduction reason, policy/consent version, and timestamp.
- Whether re-authentication/MFA was required and satisfied per policy, using assurance-level codes or safe references instead of credential data.

If a user only holds permissions for tenant A, the AS must never grant permissions beyond organizational limits because of a consent screen. Audit logs must indicate which policy applied and which boundaries were **actually permitted**.

### Token Endpoint

When exchanging authorization codes, refresh tokens, or client credentials for access tokens:

- Record `grant_type`, authenticated client identity, token type, audience, granted scopes, and expiration.
- For `authorization_code`, link back to the grant/authorization transaction; **never log the code or PKCE verifier**.
- For `refresh_token`, track rotation/reuse via token-family reference; if the grant was downscoped or revoked, log the decision and outcome.
- For `client_credentials`, **never assign a fake user actor**. The token represents client/service rights per policy.
- For token exchange/on-behalf-of, log the new subject/actor/client/audience and anti-escalation policy; never assume downstream tokens share the same scopes.

If a token response issues scopes **different** from what the client requested, per OAuth 2.0 the AS must reflect the actual boundaries in the token response where appropriate. Audits must always store **actually granted scopes**, not merely requested scopes.

### Denials and Errors

Do not log only successes. Events like `invalid_client`, `invalid_grant`, `invalid_scope`, consent denials, or refresh token reuse are vital investigative data. However, under massive credential-stuffing/probing attempts, prevent log flooding using appropriate operational controls **without dropping mandatory security events**.

## 8. Auditing at the Resource Server: More Than HTTP Status

The Resource Server must verify the token before relying on scopes.

| Check Order | Appropriate Audit Evidence | What to Avoid |
|---|---|---|
| **Token supplied properly?** | Present/absent, credential type, outcome; no raw token | Logging `Authorization` header |
| **Token valid?** | Trusted issuer, matching audience, signature/`active`/time, failure reason | Trusting `scope` from unverified JWT |
| **Right token profile?** | Access token vs. ID token, bearer vs. sender-constrained | Accepting ID token instead of access token |
| **Sufficient scope?** | Verified scopes or reference, required scopes, scope decision | Substring match, assuming `write` implies `read` |
| **Sufficient object/tenant rights?** | Policy/decision, tenant ref, resource type | Checking scope only and skipping ACL/BOLA |
| **Final outcome?** | `ALLOW`/`DENY`/`ERROR`, http status, reason code, policy version | Collapsing business, missing scope, and expiry into one reason |

For example, an API receives a JWT with valid signature/issuer yet `aud` for Billing API. Orders API **must reject**; the record should show `INVALID_AUDIENCE` rather than `INSUFFICIENT_SCOPE`, because the token was not accepted to evaluate Orders scopes.

With **opaque tokens**, the API obtains `active`/scope/audience from authenticated introspection. If the API caches introspection results, cache policy and revocation latency must be auditable/measurable; **long caches can allow revoked tokens to keep being accepted**.

A request denied because the principal does not own the object should log `OBJECT_POLICY_DENIED` or `TENANT_BOUNDARY_DENIED`, never falsely `INSUFFICIENT_SCOPE`.

### Must Every Success Be Logged?

This decision balances investigative requirements and cost:

- For sensitive endpoints (bulk data export, permission changes, deletions, payments), **complete and reliable evidence** is usually required per policy.
- For high-volume reads, aggregation/sampling can be used for **telemetry**, yet **must never replace mandatory audit logs**.
- If the log sink fails, **fail closed** vs. **fail open with durable queuing and alerting** must be explicitly defined for the business risk level; never silently drop by default.

## 9. How Does Auditing Differ from Monitoring and Tracing?

| Property | Audit | Monitoring / Metrics | Distributed Tracing |
|---|---|---|---|
| Primary goal | Evidence of who/what permissions/what was done/which decision | Trends, error rates, system health, anomalies | Tracking requests across hops |
| Data | Security-semantic events, provenance, and reasons | Counters, histograms, aggregates | Span IDs, timings, service edges |
| Completeness | Per policy requirements; critical events must not be lost | Controlled sampling/aggregation allowed | Usually sampled |
| Protection | Strict access control, retention, immutability/tamper evidence | Per operational needs | Can contain sensitive attributes; also needs controls |
| Interchangeable? | No | No | No |

A trace with `spanId` and latency does not tell whether a user was **granted** `orders:export`. A dashboard showing "rising `HTTP 403`" does not distinguish missing scopes from ACL violations. Auditing requires **a `reason_code` field and a trusted decision source**, which can then link to traces/metrics for deeper investigation.

## 10. Detecting Overgranting, Misuse, and Token Replay via Audit

Once trustworthy data exists, build explainable rules/analyses:

| Signal | Example Condition | Investigative Action |
|---|---|---|
| **Overgrant / least privilege** | Many clients granted `orders:export` with zero API usage in observation window | Review whether to narrow scopes; account for seasonality |
| **Issuance anomaly** | User/client recently received sensitive scope or admin grant outside normal process | Cross-check request/approval/policy version |
| **Repeated scope denials** | Spike in `INSUFFICIENT_SCOPE` on sensitive endpoints | Check client bugs, scope probing, or attack behavior |
| **Wrong-audience token use** | Multiple `INVALID_AUDIENCE` events from one client or API route | Check audience/token forwarding config and token confusion |
| **Post-revocation reuse** | API logs `ALLOW` for token/grant after revocation effective time | Investigate cache latency, local JWT verification, or sync bugs |
| **Refresh token reuse** | AS observes old rotated refresh token re-presented | Distinguish concurrent legitimate requests from copied tokens |
| **Out-of-pattern access** | Sensitive scope suddenly used on rare API/tenant | Analyze timing, device/service identity, context; do not conclude from one signal |
| **Suspected stolen token** | Token reference shows abnormal frequency, network origin, or behavior | Investigate compromise, restrict/tighten token, consider sender-constrained |
| **Policy change removing access** | `DENY` spikes after deploying new policy version | Compare against policy changes and API contract |

**Do not treat every post-logout request as an attack.** An unexpired bearer JWT may not yet be revoked at the API; in-flight requests or introspection caching may exist. Accurately establish **revocation effective time**, verification mechanisms, and acceptable latency bounds.

### Querying Granted-but-Unused Scopes

Conceptual SQL model (adapt to your warehouse and scope storage layout):

~~~sql
-- Hypothetical example assuming scope_grants and api_scope_usage tables
-- ETL'd from trusted audit events, containing each grant_ref + scope pair.
SELECT
    g.client_id,
    g.scope_name,
    COUNT(DISTINCT g.grant_ref) AS active_grants_without_usage
FROM scope_grants AS g
LEFT JOIN api_scope_usage AS u
    ON u.grant_ref = g.grant_ref
   AND u.scope_name = g.scope_name
   AND u.used_at >= TIMESTAMP '2026-10-01 00:00:00'
   AND u.used_at <  TIMESTAMP '2026-11-01 00:00:00'
WHERE g.is_active = TRUE
  AND g.granted_at < TIMESTAMP '2026-11-01 00:00:00'
  AND u.grant_ref IS NULL
GROUP BY g.client_id, g.scope_name
ORDER BY active_grants_without_usage DESC;
~~~

Results **do not prove a scope is useless**: usage might be seasonal, requests might be blocked at the gateway, or audits might lack coverage across all APIs. Verify **coverage** before automating revocation.

### Detecting Access Allowed After Revocation

~~~text
For each api.authorization.decided where outcome = ALLOW:
    find trusted revocation event for same grant/token reference
    if revocation effective_at < API decision occurred_at:
        account for clock skew, in-flight request and cache policy
        if beyond permitted propagation window:
            alert with linked grant, client, audience and policy versions
~~~

This is **detection logic**, not a rule that blocks requests on its own. Actual blocking must be enforced at the API using appropriate state/revocation mechanisms. Before alerting, ensure correlation references are trustworthy and clocks are synchronized.

## 11. Protecting Audit Logs from Leakage and Tampering

An audit system has investigative value only when records are trustworthy and unauthorized parties cannot easily delete or alter them.

### Collection and Transport

1. Log at **trusted decision points**: AS, token-verifying gateway, authorization middleware, and object-policy decision services.
2. Use **versioned schemas**, allowlisted fields, enum reason codes, and validation.
3. Ship logs over TLS with service authentication; restrict who can spoof log emitters.
4. Provide durable queues/buffers, retries, event deduplication/loss detection via `event_id`, and backpressure control.
5. Use `occurred_at` and `observed_at` to detect ingestion lag; monitor clock drift.
6. Alert when the audit sink stops writing, throughput drops abnormally, or event sequence gaps appear.

### Storage, Access Control, and Integrity

- Use storage restricting modification/deletion (append-only/immutable or WORM depending on requirements), separate read/write/admin permissions, and maintain an evidence export procedure.
- Key-managed signing/hash-chaining/tamper-evident mechanisms can detect tampering; **do not invent custom cryptography** when certified storage solutions or trusted mechanisms already exist.
- Enforce encryption at rest, restrict human access on a need-to-know basis, and **audit every access to audit logs**.
- Set retention per legal, investigative, contractual, and organizational policies; never pick an arbitrary "universal" number of days.
- After retention expires, delete/destroy securely per process; for data under legal hold, apply controlled special retention rules.
- Never use audit logs as a re-authentication mechanism. Log data may be incomplete or delayed and is unsuitable for real-time authorization instead of the AS/RS.

**Privacy by design:** audit data such as actor, tenant, timestamp, IP, or behavior sequences can enable re-identification. Minimize data, separate identity from event payloads when feasible, define who can perform re-identification, and enforce personal-data protection policies.

## 12. Java: Emitting Audit Events After Trusted Decisions

Java 17 example illustrating the principles: **never extract scopes from an unverified JWT**, never log raw tokens, and emit events once policy returns a decision.

~~~java
import java.time.Instant;
import java.util.Set;

public final class ScopeAuditExample {

    // This object must be constructed by trusted token-verification middleware.
    public record VerifiedAccess(
            String issuer,
            String clientId,
            String tokenReference,
            Set<String> grantedScopes
    ) {}

    public record ScopeAuditEvent(
            String eventType,
            Instant occurredAt,
            String correlationId,
            String clientId,
            String tokenReference,
            String routeTemplate,
            Set<String> requiredScopes,
            Set<String> verifiedScopes,
            String outcome,
            String reasonCode
    ) {}

    public interface AuditSink {
        void emit(ScopeAuditEvent event);
    }

    public static boolean authorizeScope(
            VerifiedAccess verified,
            Set<String> requiredScopes,
            String correlationId,
            String routeTemplate,
            AuditSink auditSink
    ) {
        // Checks scope only; object/tenant policies must still be checked separately.
        boolean hasScopes = verified.grantedScopes()
                .containsAll(requiredScopes);

        auditSink.emit(new ScopeAuditEvent(
                "api.scope.decided",
                Instant.now(),
                correlationId,
                verified.clientId(),
                verified.tokenReference(),
                routeTemplate,
                Set.copyOf(requiredScopes),
                Set.copyOf(verified.grantedScopes()),
                hasScopes ? "ALLOW" : "DENY",
                hasScopes ? "SCOPE_CHECK_PASSED" : "INSUFFICIENT_SCOPE"
        ));

        return hasScopes;
    }
}
~~~

**Explicit limitations of this code:**

- `VerifiedAccess` is an illustrative contract; in real systems it must be built **after** checking signature/issuer/audience/expiration or introspection, never from a client-sent payload.
- `tokenReference` is a trusted pseudonym code, **not** a verbatim bearer token/JWT or refresh token.
- This method records only the **scope decision**, not final authorization. If object policy subsequently denies, emit a final decision event with the matching reason; never treat `SCOPE_CHECK_PASSED` as `api.authorization.decided ALLOW`.
- `AuditSink` must implement queuing/retries/delivery guarantees, privacy, and handling when unable to write; returning cleanly from `emit` does not mean the record is durable.
- `correlationId` and `routeTemplate` must be supplied/normalized by a trusted component; never put raw URLs, headers, or unsanitized user data into logs.

In real frameworks, place auditing at **shared decision points** (authorization middleware, policy enforcement point, authorization endpoint, token endpoint) instead of scattering log calls across every controller, which causes omissions or conflicting events.

## 13. Case Study: Over-Scoped Issuance and Abuse Signals

Application `reporting-client` needs to read orders periodically. Orders API's two scopes are `orders:read` and `orders:export`.

### Hypothetical Event Timeline

| UTC | Evidence | Outcome and Meaning |
|---|---|---|
| 10:00 | `authz.request.received` asks for `orders:read orders:export` | Only a request, does not prove issuance |
| 10:01 | `authz.grant.decided` grants **`orders:read`** | Policy reduces permissions; must log both requested/granted |
| 10:02 | `token.issued` token A, `aud=orders-api`, scope `orders:read`, exp 10:12 | Issued successfully; do not store raw token |
| 10:04 | `api.authorization.decided` GET `/orders/{id}` = ALLOW | API verified token, scope, and order rights |
| 10:05 | `api.authorization.decided` POST `/orders/export` = DENY / `INSUFFICIENT_SCOPE` | Client attempted to use an ungranted scope |
| 10:07 | Multiple similar DENYs | Investigate UI/client bug, scope probing, or misuse |
| 10:08 | User/admin revokes grant | Log `authz.grant.revoked` with effective time |
| 10:09 | API receives token A | Must enforce revocation policy or explain why still/no longer accepted |

**How to investigate layer by layer:**

1. Inspect `authz.grant.decided`: `orders:export` was only **requested**, not **granted**. Never describe this as the AS having "granted export rights."
2. Cross-check `token.issued`: token A has the Orders API audience and actual scope `orders:read`.
3. Cross-check API logs: GET was allowed if the user held object rights; POST export was denied for `INSUFFICIENT_SCOPE`. Both outcomes align with the grant.
4. When multiple export requests appear, inspect client version, recent deployments, grant type, policy, and request origin within authorized data-collection limits.
5. After revocation, check whether the API uses introspection, denylists, server sessions, or local JWT verification only; establish acceptable time windows before classifying as a security bug.
6. If token copying is suspected, execute incident response: restrict client/grant, revoke refresh tokens, apply token blocking where needed, protect keys, and preserve immutable evidence.

### Metrics to Track

| Metric | Purpose | Caveat When Interpreting |
|---|---|---|
| **Grant approval rate** | Share of valid requests approved | Separate policy denies, user denies, and technical errors |
| **Scope reduction rate** | Share of grants issuing fewer scopes than asked | Can reflect healthy least privilege, not automatically an error |
| **Scope usage coverage** | Share of granted scopes with matching API usage in window | Requires audit coverage and adequate duration/seasonality |
| **Insufficient-scope deny rate** | Share of valid API requests rejected for missing scope | Do not lump together with invalid tokens or object policy denies |
| **Unauthorized object deny rate** | Detects resource-level rights issues beyond scope | Do not use as proof of wrong scope issuance |
| **Revocation propagation delay** | Interval from revocation effective time until verifiers reject | Depends on JWT/opaque/cache architecture and clock skew |
| **Refresh reuse alerts** | Indicator of token theft or refresh race | Investigate client concurrency before concluding compromise |
| **Audit ingestion lag / gap rate** | Reliability of audit evidence | If logs are lost, scope-usage metrics become unreliable |

For every KPI, define **numerator, denominator, data source, and time window** explicitly. If only denied requests are logged, that data cannot measure overall scope usage rates. If an API has not implemented auditing yet, never conclude a scope is rarely used just because records are absent.

## 14. Audit Testing Scenarios in CI and Operations

Write test cases verifying not only HTTP responses, but also **accurate, complete, and secret-free audit events**.

| Scenario | Expected Security Outcome | Audit Event to Observe |
|---|---|---|
| AS receives request for `read export` yet grants only `read` | Client receives only `read` permission | `authz.grant.decided` records distinct requested/granted |
| User denies consent | No code/token issued for that request | `DENY` / `USER_DENIED`; no matching `token.issued` |
| Client uses `read` token on export endpoint | API rejects `403`/`insufficient_scope` | `api.authorization.decided DENY`, required scope export |
| JWT with invalid signature or issuer | API rejects `401` | `api.token.validation DENY` / `INVALID_TOKEN` |
| Valid JWT with wrong `aud` | API rejects | `INVALID_AUDIENCE`, never logs ALLOW |
| Token has read scope yet user does not own order | API denies per object policy | `OBJECT_POLICY_DENIED`, never falsely logs missing scope |
| Refresh token reused after rotation | AS enforces policy, may revoke family | `token.refresh.decided DENY` and alert event |
| Grant revoked | No new tokens issued under grant; API meets revocation policy | `authz.grant.revoked`; API logs verify latency |
| Audit sink fails | Behaves per defined fail-safe policy | Telemetry/alert for audit loss; never silent |
| Client sends token/secret in headers | System never logs sensitive values | Tests assert logs contain no raw `Authorization`/token |

**Especially important negative tests:** a user injects newlines into a field, sends a URL with a token in the query string, client self-declares `scope=admin` in the body, or sends a fake `x-request-id`. The audit pipeline must escape/canonicalize and **never turn untrusted input into a granted-permission event**.

In staging environments, test issuance and scope usage flows with safe test tokens (never production credentials), then query related events by `correlation_id` to confirm all stages are covered.

## 15. Scope Auditing Implementation Checklist

1. **Define audit objectives:** is the goal accountability for issuance, API usage, detecting abuse, or specific compliance obligations?
2. **Finalize versioned taxonomy and schema:** `grant.decided`, `token.issued`, `api.authorization.decided`, `grant.revoked`, and standardized reasons.
3. **Log both requested and granted scopes:** never treat requested scopes as granted permissions.
4. **Log trusted decision sources:** actor type, client, issuer, policy version, and timestamp; never let clients self-declare authoritative roles/scopes.
5. **Separate grant/issuance/usage:** an issued token is not guaranteed to be used; API requests can still be denied even when a token holds scope.
6. **Controlled correlation:** grant ref, token ref, correlation ID, audience, and token family ref; never log raw tokens/secrets.
7. **Audit at both AS and RS:** ensure neither issuance-only nor usage-only blind spots exist.
8. **Record scope and object-policy decisions accurately:** distinguish `INSUFFICIENT_SCOPE`, `INVALID_AUDIENCE`, and `OBJECT_POLICY_DENIED`.
9. **Protect the pipeline:** source authentication, TLS, event IDs, retries/queues, clock sync, log-loss monitoring, append-only/tamper evidence.
10. **Protect privacy:** minimize PII, pseudonymize, restrict access, and enforce policy retention.
11. **Track lifecycle:** refresh/rotation, revocation, scope changes, JWT/opaque, introspection caches, and revocation latency.
12. **Build verifiable alerts:** overgranting, scope probing, wrong audience, token reuse, post-revoke allows; avoid concluding from incomplete data.
13. **Security and log testing:** no token leaks, no log injection, full coverage for allow/deny events, no false "granted" events.
14. **Periodic review:** tighten overly broad scopes, close audit gaps, and audit access to logs themselves.

**Key takeaway:** scope auditing is meaningful when it connects **requested permissions → issuance decision → issued token → actual API usage → revocation or expiration** with evidence from trusted components. Maintain clear separation between scope, audience, object/tenant permissions, and token state, while never turning the audit log itself into a source of leaked access tokens or private data.

### Reference Standards and Guides

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope, authorization grant, client, and token issuance.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token protection, `invalid_token`, and `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token status, audience, and scope.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens and related claims.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security practices.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): secure logging design, data protection, and integrity.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): object-level authorization, authentication, and API configuration risks to monitor.
