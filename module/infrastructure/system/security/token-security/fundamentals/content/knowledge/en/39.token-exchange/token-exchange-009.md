# Audit Exchange: Auditing the Token Exchange Process

## 1. What is audit exchange and why is it necessary?

In systems using OAuth 2.0/OIDC, a token may be issued for an initial application but be unsuitable for calling another service. **Token exchange** allows an authorized component to present an existing token to an Authorization Server/Security Token Service (STS) and request a new token with an appropriate recipient, permission scope, and usage context. The common standardized mechanism is OAuth 2.0 Token Exchange per RFC 8693.

**Audit exchange** is the recording of structured evidence for each token exchange decision: who sent the request, based on what identity/permissions, which service they wanted to access, how the STS evaluated policy, whether a token was issued, and with what constraints. Auditing supports traceability, incident investigation, privilege control, and proving policy enforcement.

For example: a user logs into a retail application; the Orders service needs to call the Inventory service. The Orders service asks the STS to exchange the token representing the user for a token with the Inventory service as audience and scope limited to reading stock. If anomalous inventory access later occurs, audit exchange helps answer: which token sourced the authorization, which client and actor participated, which policy the STS applied, which audience the new token targeted, and how long it remained valid.

Within the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, audit exchange connects directly to trust models and token lifecycles: client authentication, JWT/opaque token verification, checking claims/scope/audience, issuing new tokens, privilege restriction, revocation, and detecting anomalous reuse. Auditing helps detect and explain security decisions; **audit records themselves do not validate tokens, do not revoke tokens, and do not prevent replay**.

After this lesson, learners should be able to:

- Distinguish security auditing from application logs, distributed traces, and metrics.
- Identify the minimum data required for a successful or failed token exchange.
- Design audit events that correlate across services without exposing bearer tokens.
- Know how to verify integrity, query anomalies, and handle audit system failures.

## 2. Context of a token exchange

Per RFC 8693, the client sends a request to the token endpoint, typically including:

| Component | Role | Significance for auditing |
| --- | --- | --- |
| <code>grant_type</code> | Identifies the token exchange protocol | Distinguishes from client credentials, authorization code, or refresh token |
| <code>subject_token</code> and <code>subject_token_type</code> | Source token and its type | Record only the **type** and protected correlation identifier; never log the raw token |
| <code>actor_token</code> and <code>actor_token_type</code> (optional) | Token information of the actor acting on behalf of the subject | Record actor identity **after verification**, if this mechanism is used |
| <code>audience</code> or <code>resource</code> (optional per request/policy) | Desired recipient or resource | Compare what was requested against what was permitted for issuance |
| <code>scope</code> | Requested permissions | Compare requested scopes against granted scopes |
| <code>requested_token_type</code> (optional) | Desired output token type | Explains whether the new token is an access token, JWT, or STS-supported type |

The illustrative request below uses placeholders and contains no real credentials:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.internal
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=REDACTED&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=inventory-api&
scope=inventory.read
~~~

If the STS accepts, it can return a new access token along with metadata such as <code>issued_token_type</code>, <code>token_type</code>, <code>expires_in</code>, and <code>scope</code>. The STS must enforce authentication, audience binding, and authorization policies before issuance. **You cannot infer that a client is permitted to exchange merely because the source token is still valid.**

Distinguish identities that are often conflated:

1. **Client**: the authenticated application calling the token endpoint, e.g., <code>orders-api</code>.
2. **Subject**: the principal represented by the source permissions/token, e.g., user <code>user-184</code>.
3. **Actor**: the entity performing the action on behalf of the subject in the delegation model; may be provided via <code>actor_token</code> or derived via a verifiable STS mechanism.
4. **Issuer**: the organization/component issuing and responsible for the token.
5. **Audience/resource**: the target system intended to consume the new token, e.g., <code>inventory-api</code>.

Client and actor are **not automatically identical**. When there is no actor token or trusted delegation mechanism, the audit must represent actor as <code>null</code>/<code>unknown</code> per schema rather than fabricating an identity. A JWT can carry the <code>act</code> claim to represent the actor in a delegation context per RFC 8693; opaque tokens may require introspection or server-side data. Record only claims verified by the STS.

### 2.1 Execution flow and audit emission points

~~~mermaid
sequenceDiagram
    participant C as Orders API (client)
    participant S as STS / Authorization Server
    participant A as Audit pipeline
    participant R as Inventory API
    C->>S: Token exchange request
    S->>S: Authenticate client and verify source token
    S->>S: Evaluate actor, audience, scope, and policy
    alt Permitted
        S->>S: Issue bounded token
        S-->>A: TOKEN_EXCHANGE_ISSUED (metadata)
        S-->>C: New token + metadata
        C->>R: Call API with new token
        R-->>A: TOKEN_USE_ACCEPTED / REJECTED (if implemented)
    else Denied
        S-->>A: TOKEN_EXCHANGE_DENIED (reason code)
        S-->>C: OAuth error
    end
~~~

This diagram describes **logical order**, without requiring the STS to ship logs synchronously over the network. In practice, a durable queue, transactional outbox, or audit agent can transport events to an audit store/SIEM. Evidence of <code>TOKEN_EXCHANGE_ISSUED</code> only shows that the STS issued a token; confirming that the target service accepted the token requires additional authentication/authorization auditing at the target service.

## 3. Questions the audit must answer

A good record lets investigators reconstruct key decisions without storing secret tokens:

| Investigative question | Required evidence |
| --- | --- |
| Who made the request? | Authenticated client, client auth method, tenant/zone if applicable |
| On whose behalf was the request made? | Verified subject, verified actor, delegation/impersonation mode if supported by the system |
| Where did the source token come from? | Issuer, token type, fingerprint or verified <code>jti</code>, expiration timestamp if needed |
| What was the token requested for? | Requested audience/resource, requested scope, requested token type |
| What did the STS actually allow? | Granted audience, granted scopes, issued token type, TTL |
| Why was it allowed/denied? | Decision, standardized reason code, policy ID/version, key check results |
| When and where did the event occur? | UTC timestamp, service/instance, environment, trace/request ID |
| Can related steps be linked? | Exchange ID, correlation ID, token fingerprint, parent exchange ID for chained exchanges |
| Is the audit trustworthy? | Unique event ID, emitting source, write access controls, tamper protection, delivery evidence |

**Never record unverified data as if it were an authenticated identity.** For example, if a source JWT has an invalid signature, the <code>sub</code> value placed in the payload by an attacker is untrusted input. The audit should record <code>subject_verified=false</code>, error classification <code>INVALID_SUBJECT_TOKEN</code>, and a safe fingerprint if policy allows, instead of logging <code>subject_id</code> as a valid identity.

## 4. Designing the audit event schema

A versioned schema helps logging services and SIEMs agree on meaning. Use consistent naming and clearly separate **requested** from **granted**. The table below is a design suggestion, **not a mandatory schema of RFC 8693**.

| Group | Suggested fields | Notes |
| --- | --- | --- |
| Identification | <code>schema_version</code>, <code>event_id</code> | Contract version; unique event ID to deduplicate retries |
| Type and outcome | <code>event_type</code>, <code>decision</code> | E.g., <code>TOKEN_EXCHANGE_ISSUED</code>/<code>DENIED</code>/<code>ERROR</code> |
| Timing | <code>occurred_at</code>, <code>duration_ms</code> | UTC ISO 8601; measure processing duration when possible |
| Origin | <code>service</code>, <code>environment</code>, <code>tenant_id</code> | Restrict tenant fields per data policy |
| Correlation | <code>exchange_id</code>, <code>request_id</code>, <code>trace_id</code> | Convenient trace ID; never use it as proof of identity |
| Client | <code>client_id</code>, <code>client_auth_method</code> | Trust <code>client_id</code> only after authentication; record separate status on failure |
| Principals | <code>subject_id</code>, <code>actor_id</code>, <code>delegation_mode</code> | Verified and minimized values |
| Source token | <code>subject_token_type</code>, <code>source_issuer</code>, <code>source_token_fp</code> | Keyed-HMAC-protected fingerprint; never store raw tokens |
| Issued token | <code>issued_token_type</code>, <code>issued_token_fp</code>, <code>expires_in_seconds</code> | Present only when issuance actually succeeded |
| Target recipients | <code>requested_audiences</code>, <code>granted_audiences</code> | Normalized arrays keeping requested vs. granted distinct |
| Permissions | <code>requested_scopes</code>, <code>granted_scopes</code> | Normalized arrays; never assume granted equals requested |
| Policy decision | <code>policy_id</code>, <code>policy_version</code>, <code>reason_code</code> | Finite, stable reason codes; avoid arbitrary error strings |
| Operations | <code>http_status</code>, <code>failure_stage</code> | Separate auth, validation, policy, issuance, and infrastructure errors |
| Fingerprint control | <code>fingerprint_key_version</code> | Supports key rotation and clarifies when traces can be correlated |

Subject to regulations, add IP/device/location only to the minimum extent genuinely needed for investigation; they may constitute personal data. Never use user-agent, IP, or client-supplied headers as verified security identities.

### 4.1 Successful exchange event

This is a **mock** metadata example after the STS validates and issues a token. Fingerprints are illustrative only:

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-7ef21",
  "event_type": "TOKEN_EXCHANGE_ISSUED",
  "occurred_at": "2026-11-23T09:20:18.421Z",
  "service": "central-sts",
  "environment": "production",
  "exchange_id": "exc-81a4",
  "request_id": "req-53c1",
  "trace_id": "e4e8a2fba06944f99000a1ceaa8a0e73",
  "client_id": "orders-api",
  "client_auth_method": "private_key_jwt",
  "subject_id": "user-184",
  "actor_id": "orders-api",
  "delegation_mode": "delegation",
  "subject_token_type": "access_token",
  "source_issuer": "https://auth.example.internal",
  "source_token_fp": "f8e94a5e8b8eaa708226fb09c2771964",
  "requested_audiences": ["inventory-api"],
  "granted_audiences": ["inventory-api"],
  "requested_scopes": ["inventory.read", "inventory.write"],
  "granted_scopes": ["inventory.read"],
  "issued_token_type": "access_token",
  "issued_token_fp": "f11947a2f1053bd22ad9e1326a51f4c8",
  "expires_in_seconds": 300,
  "policy_id": "orders-to-inventory",
  "policy_version": "v12",
  "decision": "ALLOW",
  "reason_code": "SCOPE_REDUCED_BY_POLICY",
  "http_status": 200,
  "duration_ms": 37,
  "fingerprint_key_version": "audit-k3"
}
~~~

The example shows **the STS granting only read scope even though the client also requested write**. Downscoping is a policy decision that should be explicitly recorded if policy permits returning narrower scopes. <code>actor_id</code> in the example is assumed verified by the system's delegation mechanism; not every token exchange has an actor.

### 4.2 Denied exchange event

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-7ef22",
  "event_type": "TOKEN_EXCHANGE_DENIED",
  "occurred_at": "2026-11-23T09:21:02.103Z",
  "service": "central-sts",
  "exchange_id": "exc-81a5",
  "client_id": "orders-api",
  "subject_id": "user-184",
  "subject_token_type": "access_token",
  "requested_audiences": ["payment-admin-api"],
  "requested_scopes": ["payments.admin"],
  "decision": "DENY",
  "reason_code": "AUDIENCE_NOT_ALLOWED",
  "failure_stage": "POLICY_EVALUATION",
  "policy_id": "orders-token-exchange",
  "policy_version": "v12",
  "http_status": 400,
  "duration_ms": 9
}
~~~

For client authentication failures, leave the trusted <code>client_id</code> empty or explicitly represent <code>client_authenticated=false</code>; never treat a self-declared client ID from the request as verified evidence. When denied prior to issuance, omit <code>issued_token_fp</code> and <code>granted_scopes</code>.

### 4.3 Event, decision, and reason code taxonomy

| Event | When recorded | Example reason codes |
| --- | --- | --- |
| <code>TOKEN_EXCHANGE_ISSUED</code> | STS has finished issuing a new token | <code>POLICY_APPROVED</code>, <code>SCOPE_REDUCED_BY_POLICY</code> |
| <code>TOKEN_EXCHANGE_DENIED</code> | Request rejected due to authentication, token, permissions, or policy | <code>CLIENT_AUTH_FAILED</code>, <code>INVALID_SUBJECT_TOKEN</code>, <code>AUDIENCE_NOT_ALLOWED</code>, <code>SCOPE_NOT_ALLOWED</code>, <code>ACTOR_NOT_TRUSTED</code> |
| <code>TOKEN_EXCHANGE_ERROR</code> | Processing/infrastructure error that cannot be classified as an intentional policy denial | <code>KEY_SERVICE_UNAVAILABLE</code>, <code>ISSUANCE_FAILED</code> |
| <code>TOKEN_EXCHANGE_STARTED</code> (optional) | Security team needs to track in-flight requests without a final outcome yet | Does not replace terminal events; requires proper timeout/dedup |

For most systems, **at least one terminal event** (`issued`/`denied`/`error`) per handled request is a solid baseline. If adding a started event, correlate via <code>exchange_id</code> rather than counting started and issued as two separate exchanges. <code>reason_code</code> is an intentional internal code; do not claim it is a standard OAuth error code. OAuth errors returned to clients (e.g., <code>invalid_grant</code>, <code>invalid_scope</code>, <code>invalid_target</code> when appropriate) can be mapped separately so internal policy details are not leaked.

## 5. Data security rules in auditing

### 5.1 Never record secrets or raw tokens

**Never log** <code>subject_token</code>, <code>actor_token</code>, new access tokens, refresh tokens, ID tokens, cookies, <code>Authorization</code> headers, client secrets, private keys, unmasked signatures, full request bodies, or full response bodies. A bearer token leaked from logs remains usable until expiry/revocation; even expired tokens expose structure and identity details.

Never log raw request/response objects, decoded JWT payloads, or uncontrolled exception messages. An unverified JWT payload can contain attacker-crafted content; arbitrary fields can carry PII or log-injection strings. Use an **allowlist of fields** from the audit schema and proper JSON serialization.

### 5.2 Correlation via secure fingerprints

To link exchange events without storing tokens, the STS can compute:

<code>source_token_fp = truncate_128bit(HMAC-SHA256(K_audit, token_bytes))</code>

This value helps find requests sharing a source token or link a token issued in exchange A to the source token in exchange B, **within the same HMAC key scope and when permitted by security policy**. Prefer keyed HMAC over bare SHA-256; HMAC reduces brute-force guessing risks for low-entropy or predictable-structure tokens. Fingerprints remain correlatable data requiring restricted access and retention limits.

Java 17+ example for computing fingerprints; the key must be loaded from a secret manager/keystore and never hardcoded:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class AuditTokenFingerprint {
    private final SecretKeySpec key;

    public AuditTokenFingerprint(byte[] auditKey) {
        if (auditKey == null || auditKey.length < 32) {
            throw new IllegalArgumentException("Audit HMAC key must be at least 256 bits");
        }
        this.key = new SecretKeySpec(auditKey.clone(), "HmacSHA256");
    }

    public String fromToken(String rawToken) {
        if (rawToken == null || rawToken.isEmpty()) {
            throw new IllegalArgumentException("Missing token");
        }
        try {
            // Mac is instantiated per call because it is not thread-safe.
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(key);
            byte[] digest = mac.doFinal(rawToken.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest, 0, 16); // 128 bits
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("Cannot compute audit fingerprint", e);
        }
    }
}
~~~

At the exchange service, pass the token string to the HMAC function solely in memory, place the **fingerprint** into the audit event, and exclude the token string from log structures. Systems must agree on canonical input (exact token bytes/string without arbitrary whitespace edits or normalization), key scope, key version, and rotation schedule. When keys rotate, old and new fingerprints differ; include <code>fingerprint_key_version</code> in events to avoid misinterpretation.

For verified JWTs, <code>jti</code> can serve as an additional lookup key if provided by the issuer and permitted by policy. <code>jti</code> is not always present, is not guaranteed unique across all issuers, and **is not proof that a token has never been replayed**. For opaque tokens, use trusted metadata from the STS/introspection alongside the fingerprint for correlation.

### 5.3 Access controls, retention, and tamper resistance

- Send audit logs to a dedicated pipeline with restricted write permissions; applications should generally not be able to modify or delete old records.
- Enforce TLS in transit; encrypt at rest; apply least-privilege role-based read access; audit accesses to sensitive audit data itself.
- Use append-only/WORM or appropriate tamper-prevention controls, authenticate senders, and monitor drop rates/latency. Batch signing or hashing can strengthen integrity verification; label a system **tamper-evident** only when verifiable controls and audit procedures are genuinely in place.
- Define retention periods, timely deletion, and PII minimization per legal/organizational policy; never retain indefinitely by default.
- Avoid using audit data as a backup token store, user profile store, or dumping ground for unvalidated claims.

## 6. Event emission timing and correctness under failure

An exchange typically passes through these gates:

1. Receive the request and assign <code>exchange_id</code>/<code>request_id</code>; never log the body.
2. Authenticate the client and establish a trusted identity (on failure, record error at this stage).
3. Verify the source token: issuer/signature or introspection, expiry, token type, audience/binding, and trust rules.
4. Check actor and delegation/impersonation policy if applicable; match requested audience/resource and requested scopes against policy.
5. Complete or deny issuance; construct the **final event** from actual results, then send it to a durably designed audit pipeline.

For failures in steps 2–4, never mark subject/actor as verified if verification did not actually succeed. If issuance fails after policy approval, the event must be <code>ERROR</code>, not <code>ISSUED</code>. If a token was generated but responding to the client failed, distinguish "token created" from "client received token"; do not assume the two are identical.

**Durability:** printing to stdout and losing logs on container restart is insufficient for critical audit requirements. Use a durable queue, a transactional outbox when issuance data and events share an appropriate transaction, or an audit transport with retries, acknowledgements, and a dead-letter queue. Ensure idempotency via <code>event_id</code> on retries. When the audit backend fails, whether to block sensitive operations or continue must be decided upfront by policy; trigger alerts and reconciliation rather than silently dropping events.

**Distribution:** use NTP-synchronized UTC timestamps, <code>trace_id</code> to link hops, and <code>exchange_id</code> for the specific exchange. When token A is exchanged further into token B, record <code>parent_exchange_id</code> or the source token's fingerprint (subject to access rules) to trace chains. Do not rely solely on timestamps to infer ordering across nodes with clock skew.

## 7. Comparison with other defense mechanisms

Auditing is the observability and investigative layer of token security. It does not replace direct preventive controls:

| Risk | Direct control | How auditing helps |
| --- | --- | --- |
| Exchanging a token for a disallowed audience | Audience/resource policy, client auth, source token validation | Records requested/granted audience and denial reason |
| Scope escalation | Least-privilege scope policy, issuing only permitted permissions | Compares requested/granted scopes and alerts on escalation patterns |
| Unauthorized delegation | Actor authentication, trust/delegation policy, subject binding | Traces verified actor, delegation path, and policy/version |
| Stolen token | Short TTL, holder binding (mTLS/DPoP when supported), token store protection | Spots a token fingerprint appearing from unfamiliar clients/contexts |
| Request/token replay | Audience, expiry, sender constraints, rate limits, use-case-appropriate replay controls | Detects unusual repetition; never assumes all reuse is fraud |
| Revoked token still accepted | Revocation/introspection and resource server cache policy | Links exchange to revocation/introspection audits and token use |
| Silent policy changes | Config management/approvals/versioning | Pinpoints the policy version used for each decision |

Notably, bearer access tokens are generally **allowed to be used multiple times within their validity window**. Thus, seeing the same fingerprint multiple times is not enough to conclude malicious replay. Combine client identity, audience, timing, velocity, and actual behavior; single-use enforcement applies only when specified by the token/token exchange contract.

## 8. Querying, anomaly detection, and investigation

Useful SIEM audit signals:

- Sudden spikes in <code>CLIENT_AUTH_FAILED</code>, <code>INVALID_SUBJECT_TOKEN</code>, <code>AUDIENCE_NOT_ALLOWED</code>, or <code>SCOPE_NOT_ALLOWED</code> rates relative to baseline.
- A client sequentially requesting multiple new audiences, especially privileged audiences.
- The same source token fingerprint submitted to the STS from multiple clients or deployment zones inconsistent with policy.
- Long or unusual actor/delegation chains; requested scopes consistently exceeding granted scopes.
- Issued tokens with TTLs or audiences exceeding defined limits; policy version changes near anomalous timestamps.
- <code>ISSUED</code> events lacking expected usage traces, or resource server token usage lacking a corresponding issuance event (accounting for ingestion lag and alternative token sources).

Illustrative SQL query over a normalized audit store:

~~~sql
SELECT client_id,
       reason_code,
       COUNT(*) AS denied_count
FROM security_audit
WHERE event_type = 'TOKEN_EXCHANGE_DENIED'
  AND occurred_at >= CURRENT_TIMESTAMP - INTERVAL '15 minutes'
GROUP BY client_id, reason_code
HAVING COUNT(*) >= 20
ORDER BY denied_count DESC;
~~~

The threshold of 20 per 15 minutes is only an **example** and must be tuned to traffic, baselines, and transport jitter. Distinguish errors caused by new client rollouts, misconfigurations, rate limiting, and genuine attacks.

Investigation scenario: the system alerts on repeated requests from <code>orders-api</code> to <code>payment-admin-api</code>. An operator queries the <code>exchange_id</code> chain and sees all were denied with <code>AUDIENCE_NOT_ALLOWED</code> under <code>policy_version=v12</code>, with no corresponding <code>ISSUED</code> events. The verifiable conclusion is that **the STS rejected the observed requests**. You cannot yet conclude that no other valid tokens exist or that the resource server has no gaps without reconciling issuer and resource server audits.

During incident response, the practical sequence is usually identifying events/correlations, aligning timestamps and policy versions, linking source/issued fingerprints, checking resource server audits, classifying misconfiguration vs. abuse, and then taking action such as disabling the client, revoking tokens, or tightening policy. Remediation decisions should never rest on a single isolated log entry.

## 9. Testing audit exchange

Tests must evaluate **both the security decision and the audit evidence**. Use the following test case table as acceptance criteria:

| Scenario | Expected exchange outcome | Expected audit |
| --- | --- | --- |
| Valid client; valid subject token; permitted audience and scope | Issue new token | <code>ISSUED</code>, verified client/subject, accurate requested/granted audience/scope and TTL |
| Client requests <code>inventory.write</code> when policy allows only read and supports downscoping | Issue read permission only | <code>ISSUED</code> with requested differing from granted, reason reflecting downscope |
| Client authentication fails | Reject | <code>DENIED</code>; never treat self-declared client ID as verified identity |
| Source JWT invalid signature or opaque introspection invalid | Reject | <code>DENIED</code>, <code>INVALID_SUBJECT_TOKEN</code>; never trust claims from bad token |
| Disallowed audience or untrusted actor | Reject | <code>DENIED</code>, accurate reason code; no issued token fingerprint |
| Issuance service fails after policy step | Exchange error | <code>ERROR</code> with stage <code>ISSUANCE</code>, never report as issued |
| Audit sink interrupted, then recovers | Per policy and durability design | No lost/logically duplicated events on retry; dedup via event ID |
| Repeated token exchange with same source token | May be allowed per policy | Correlatable by same fingerprint; not auto-flagged as attack if valid |
| Raw token or secret appears in exception/request | Must not appear in audit | Tests confirm absence of tokens, Authorization headers, passwords, or full bodies |
| Unauthorized audit reader | Access denied to audit data | RBAC, access logging, retention, and tamper protections active |

Remember to test failure-path events, which are exercised less frequently than happy paths. Failing to capture audits for denied requests costs the system its most valuable data for investigating privilege probing.

## 10. Applied exercise

**Context:** A system consists of <code>web-frontend</code>, <code>orders-api</code>, <code>inventory-api</code>, and an STS. <code>orders-api</code> exchanges a user-subject access token to call <code>inventory-api</code>. The client is permitted to request <code>inventory.read</code>, and is not permitted <code>inventory.write</code> or audience <code>payment-admin-api</code>.

1. Design a minimal event schema for two cases: successful exchange (read scope) and denied exchange (payment admin audience).
2. Identify which fields may only be recorded after client authentication or subject token verification succeeds.
3. Explain why logging raw <code>subject_token</code> is risky, and how to use an HMAC fingerprint to correlate two exchanges.
4. Propose a query to detect a client probing multiple unauthorized audiences within 15 minutes.
5. Explain what additional evidence from <code>inventory-api</code> is needed to prove the newly issued token was actually used.

**Self-assessment hints:** A strong solution explicitly separates requested/granted scopes, uses UTC timestamps, captures decision and policy version; avoids conflating client with actor; uses trusted subject identifiers; leaks no tokens; distinguishes token issuance events from resource server acceptance events; and accounts for audit pipeline delay or duplicate delivery.

## 11. Implementation checklist

- [ ] Explicitly enumerate <code>ISSUED</code>, <code>DENIED</code>, <code>ERROR</code> outcomes and failure stages.
- [ ] Record client, subject, and actor accurately at their verified level; leave actor empty when absent.
- [ ] Separate requested and granted audiences/scopes.
- [ ] Include policy ID/version, event ID, UTC timestamp, and correlation/exchange ID.
- [ ] Log only safe metadata; block raw tokens, client secrets, headers/cookies, and request/response bodies.
- [ ] Compute token fingerprints via HMAC with a protected key and include key version.
- [ ] Implement durable transport, retry/dedup, and monitoring for dropped or delayed audits.
- [ ] Enforce least-privilege access, retention/deletion policies, and tamper protection on the audit store.
- [ ] Tune alerts against baselines; repeated identical fingerprints do not automatically imply an attack.
- [ ] Test happy paths, denial paths, infrastructure errors, and audit pipeline outages.

## Reference standards

- **RFC 8693 — OAuth 2.0 Token Exchange:** exchange mechanism, subject/actor tokens, audience/resource, and response fields.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token endpoint, client authentication, scopes, and OAuth error handling.
- **RFC 7519 — JSON Web Token (JWT):** registered claims such as <code>iss</code>, <code>sub</code>, <code>aud</code>, <code>exp</code>, <code>jti</code>.
- **RFC 8705 / RFC 9449:** sender-constrained access token mechanisms based on mutual TLS and DPoP to reduce stolen-token abuse when supported by the system.

Effective audit exchange is a **structured stream of security evidence that minimizes sensitive data, links STS decisions to resource server behavior, and can be verified for integrity**. This design enables organizations to detect over-privileged requests, investigate delegation, and assess token lifecycles without turning logging systems into credential distribution channels.
