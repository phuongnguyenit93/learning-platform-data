# Recording Issuance Metadata

## Learning Objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, token issuance is not merely producing an access token or refresh token string. The Authorization Server (AS) also needs to know **which token was issued, to whom, via which flow, for which API, with what permissions and lifetime, and under which policy decision**. This body of information is **issuance metadata**—metadata of the issuance event—enabling secure token lifecycle operations, incident investigation, and revocation control.

After this lesson, you will be able to:

- Distinguish **claims inside a token**, **token endpoint response metadata**, and **server-side issuance records**.
- Select necessary metadata fields to trace issuer, client, subject, audience, scope, timestamps, signing key, token type, and issuance decision basis.
- Design issuance records for JWT or opaque access tokens, refresh tokens, OIDC ID Tokens, and various OAuth 2.0 flows.
- Record issuance events **reliably and correlatably**, while avoiding logging raw tokens, secrets, authorization codes, and excessive personal data.
- Correlate issuance metadata with usage, refresh, key rotation, revocation events, and detection of stolen or replayed tokens.
- Recognize limitations: issuance metadata **does not itself make a token valid and does not replace Resource Server token verification and authorization**.

## 1. What Is "Issuance Metadata" and Why Record It?

**Issuance metadata** is structured information describing **a token issuance decision and outcome** at the Authorization Server. It may exist as a database record, a relatively immutable audit event, or an entry in a token registry.

For example, the `report-worker` service authenticates with the AS and requests an access token to call Orders API. Aside from returning the access token, the AS can record:

```text
event            = TOKEN_ISSUED
issuance_id      = iss-8f75...
issuer           = https://identity.example.com
client_id        = report-worker
grant_type       = client_credentials
token_kind       = access_token
token_format     = jwt
audience         = api://orders
granted_scopes   = orders:summary:read
issued_at        = [UTC timestamp]
expires_at       = [UTC timestamp]
signing_key_id   = signing-key-v3
decision         = ALLOWED
```

This is a **server-side AS event**, not a sample JWT string or mandatory configuration for a specific IAM product. Timestamps, event names, and fields must be standardized to system requirements.

### Three Metadata Layers Easily Confused

| Layer | Where Does It Live? | Examples | Purpose |
| --- | --- | --- | --- |
| **Claims inside token** | Signed/encrypted JWT payload or AS-side data linked to an opaque token. | `iss`, `sub`, `aud`, `iat`, `exp`, `jti`, `scope`. | Resource Server verifies token, purpose, and access privileges. |
| **Token response metadata** | HTTP response from the token endpoint sent to the OAuth client. | `token_type`, `expires_in`, `scope` when needed; `access_token` itself is a credential, not audit metadata. | Client learns how to use the token, its lifetime, and granted scopes. |
| **Issuance record / audit event** | Protected **AS-side** datastore or event stream. | `issuance_id`, client, grant, policy version, outcome, key id, correlation id. | Auditing, tracking issuance, investigation, correlating revocations, and anomaly detection. |

Not every audit field belongs inside the token. The more internal or personal data you put into a JWT payload, the greater the risk of information disclosure, because standard JWS JWTs **are readable via Base64url decoding even without the private key**. Conversely, writing metadata to logs does not prove a token was verified: audit logs and token security controls serve different roles.

## 2. Questions an Issuance Record Should Answer

Metadata design begins with **investigative and operational needs**, rather than collecting everything available:

1. **Who issued it?** Which trusted Issuer/Authorization Server, environment, or tenant?
2. **Why was it issued?** Which grant type, which authenticated client, was there user delegation or only application permissions?
3. **What is the token for?** Which token kind, which target audience/resource, which scopes were granted after policy evaluation?
4. **When?** Issuance time, validity start and expiration times, and which clock was used?
5. **What protection mechanism is used?** JWT/opaque, signing algorithm and key version if applicable, bearer vs. sender-constrained if supported?
6. **How to correlate later?** `issuance_id`, correlation/trace ID, safe token reference, chain of refresh/revoke events.
7. **Under which policy decision?** Policy/rule version or denial reason at an auditable level without disclosing secrets.

### Why Not Just Re-Read the JWT Later?

You cannot rely solely on JWTs as an audit source because:

- A token may be **opaque**, containing no readable public claims.
- Self-contained JWTs may **omit** policy version, token request reference, or client authentication details.
- The token may have **expired, been revoked, or disappeared from the client** by investigation time.
- Logging raw JWTs "for auditing" turns the log store into a **repository of replayable bearer credentials**.
- **Denied issuance events** produce no successful token to inspect later, yet still carry high security value.

Thus, the AS should record a **minimal yet sufficiently linkable dataset** protected by its own security controls.

## 3. Issuance Metadata Field Catalog

There is no single universal issuance audit schema across all OAuth Authorization Servers. The table below is a **system design template**, not a list of mandatory RFC claims.

| Field | Example | Meaning and Notes |
| --- | --- | --- |
| `event_id` | `evt-92f...` | Unique audit event identifier supporting deduplication. |
| `issuance_id` | `issn-3ac...` | Dedicated identifier for a token issuance or token group issued in one transaction; **not** the `iss` claim. |
| `event_type` | `TOKEN_ISSUED` | Distinguishes successful issuance, denial, refresh, revocation, rotation. |
| `schema_version` | `1` | Helps readers handle event format evolution. |
| `occurred_at` | ISO 8601 UTC | When the AS recorded the event; may differ from `iat` and ingestion time. |
| `issuer` | `https://identity.example.com/realms/store` | AS-controlled issuer; never taken from untrusted requests. |
| `client_id` | `report-worker` | Authenticated or reliably identified client per client/grant type. |
| `grant_type` | `client_credentials` | Flow triggering the issuance decision. |
| `subject_ref` | `user-ref-42` or `service-ref-7` | Sufficient subject reference for auditing; consider pseudonymization and access limits. |
| `token_kind` | `access_token`, `refresh_token`, `id_token` | Token purpose; a single response may issue multiple kinds per flow. |
| `token_format` | `jwt_jws`, `opaque` | How the token is represented/handled; do not guess merely by counting dots. |
| `audiences` | `["api://orders"]` | Permitted recipients; binds token to target resources. |
| `granted_scopes` | `["orders:read"]` | **Granted** scopes, distinct from scopes merely requested by the client. |
| `issued_at` / `not_before` / `expires_at` | Timestamp | Issuance, validity start, and expiration milestones when applicable. |
| `token_reference` | `hmac:7f8...` | Protected reference for correlation, **never the raw token**. |
| `token_jti_ref` | `hmac:5ab...` | Safe reference to `jti` if the profile includes `jti`; avoid exposing predictable IDs in logs. |
| `signing_key_id` | `signing-key-v3` | Version/key ID of JWT signing key; may be absent for opaque tokens. |
| `policy_version` | `authz-policy-2027-01` | Rule version applied at grant time, useful when investigating historical decisions. |
| `sender_constraint` | `none`, `mtls`, `dpop` | Mechanism binding token to sender when deployed; **never log private keys or full proofs**. |
| `correlation_id` | `req-72bc...` | Links issuance logs with request/tracing per security policy. |
| `outcome` / `reason_code` | `ALLOWED` or `DENIED_INVALID_SCOPE` | Records decision and standardized reason code without leaking secrets or sensitive errors. |

**Not every field applies to every grant/profile.** For instance, Client Credentials has no default end user; opaque tokens do not necessarily have a `kid`; failed issuances have no successful token `issued_at`/`expires_at`. Do not fabricate dummy subjects or imaginary expirations just to keep schemas populated.

### 3.1. Fields Requiring Extra Consideration

- **`requested_scopes` vs. `granted_scopes`:** the difference proves the AS constrained permissions. You can log size-bounded requested scopes alongside granted scopes, while avoiding unbounded arbitrary strings or sensitive data in logs.
- **`requested_resource` vs. `granted_audiences`:** with RFC 8707, clients request `resource`, yet the AS evaluates policy and decides the final audience. Log both if investigating cross-API issuance bugs.
- **`authn_method` and assurance level:** record only the client authentication method type (e.g., `private_key_jwt` or mTLS) and outcome; never store client assertions, full certificates, or secrets.
- **`tenant_ref` and organization:** record only if meaningful in the authorization model; validate tenant source and avoid logging user names/emails unnecessarily.
- **`source_network`:** IP/User-Agent helps anomaly detection yet counts as sensitive data under many policies; classify, minimize, set retention, and restrict access.
- **`token_family_id`:** useful for refresh-token rotation to link token generations; never use the raw refresh token itself as the family ID.

## 4. Issuance Metadata and Time Claims

JWT claims have specific meanings under RFC 7519:

| Value | Source | Proper Interpretation |
| --- | --- | --- |
| `iat` (*issued at*) | Claim inside JWT if issued. | Time the token was issued; normally NumericDate, **Unix UTC seconds**. |
| `nbf` (*not before*) | JWT claim when used. | Earliest time the token is considered valid. |
| `exp` (*expiration time*) | JWT claim when used. | Time after which the token is no longer accepted, subject to very small policy leeway. |
| `expires_in` | Token response property if provided by AS. | Advertised lifetime for the client, **in seconds**; not a Unix timestamp. |
| `occurred_at` | Internal issuance event field. | Time the event was recorded, typically ISO 8601 UTC; not automatically identical to `iat`. |
| `ingested_at` | Log/audit ingestion platform. | When the collector saw the record; may lag behind issuance time. |

Example:

```text
iat = 1800000000
nbf = 1800000000
exp = 1800000900
expires_in = 900
```

In this example, the token lives 900 seconds from `iat` to `exp`. This is **not** a universal mathematical invariant for every token: `nbf` may differ from `iat`, `expires_in` is computed per response contract, and the AS may use another policy. Do not synthesize `exp = iat + expires_in` in audit logs without **backing from the actual token or issuance state**.

**Time synchronization:** issuing, storage, and event-processing systems require UTC timestamps, consistent resolution, and clock drift monitoring. Resource Servers may apply small clock skew tolerances when checking `exp`/`nbf`; audit logs must still record actual timestamps from a controlled source, never fudging numbers to make tokens "match" checks.

## 5. Illustrative Issuance Event

Suppose backend `report-worker` is permitted to use the Client Credentials grant to obtain a JWT access token for Orders API with scope `orders:summary:read`. The AS authenticates the client, verifies the grant and policy before issuing the token.

An **AS-side** JSON record might look like:

```json
{
  "schema_version": 1,
  "event_id": "evt-c5d0aa12",
  "issuance_id": "issn-8b1e7f36",
  "event_type": "TOKEN_ISSUED",
  "outcome": "ALLOWED",
  "occurred_at": "2027-01-15T10:00:00Z",
  "issuer": "https://identity.example.com",
  "client_id": "report-worker",
  "grant_type": "client_credentials",
  "subject_ref": "service:report-worker",
  "token_kind": "access_token",
  "token_format": "jwt_jws",
  "audiences": ["api://orders"],
  "requested_scopes": ["orders:summary:read"],
  "granted_scopes": ["orders:summary:read"],
  "issued_at": "2027-01-15T10:00:00Z",
  "expires_at": "2027-01-15T10:15:00Z",
  "token_jti_ref": "hmac:v2:nonreversible-reference",
  "signing_key_id": "signing-key-v3",
  "sender_constraint": "none",
  "policy_version": "orders-authz-policy-12",
  "correlation_id": "req-7654abcd"
}
```

This is solely an **illustrative lesson schema**; `hmac:...` strings are placeholders, **not actual HMACs**. Timestamps are likewise mock data. Never assume `subject_ref` may contain arbitrary personal information; in Client Credentials flows, the subject is normally a **service principal**, not a user.

### What Is Excluded From the Event

Do not store:

```text
access_token  = <raw bearer credential>          # DO NOT LOG
refresh_token = <raw refresh credential>         # DO NOT LOG
client_secret = <OAuth client secret>            # DO NOT LOG
assertion     = <signed client assertion>        # DO NOT LOG
auth_code     = <authorization code>             # DO NOT LOG
private_key   = <key material>                   # DO NOT LOG
password      = <user password>                  # DO NOT LOG
```

Do not log full `Authorization` headers, cookies, DPoP proofs, raw `id_token`s, session secrets, or unfiltered request/response bodies. Being a **signed JWT** does not make it harmless: an unexpired JWT access token remains a reusable bearer credential.

### 5.1. Issuance Metadata vs. Token Response

Example OAuth 2.0 token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<access-token-not-logged>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:summary:read"
}
```

The **client** needs the real token to call APIs, whereas the **audit pipeline does not need the real token** to know what the AS issued. Never automatically log full token endpoint responses: that convenience trades away security by storing stealable credentials.

## 6. Where in the Flow Is Issuance Metadata Recorded?

A simplified flow can be depicted as:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant P as Policy / Token Issuer
    participant DB as Issuance Registry
    participant O as Audit Outbox
    participant A as Audit Pipeline
    C->>AS: Token request + client authentication
    AS->>AS: Authenticate client, verify grant/resource
    AS->>P: Decide scope, audience, TTL, subject
    P-->>AS: Permitted decision
    AS->>AS: Create token, build metadata (no raw token logged)
    AS->>DB: Write issuance record / transaction
    AS->>O: Write corresponding outbox event
    DB-->>AS: Commit succeeds
    O-->>AS: Commit in same transaction (if supported)
    AS-->>C: Token response (over protected channel only)
    O-->>A: Publisher sends audit event
```

The diagram shows **one design option with the registry and transactional outbox sharing the same transactional datastore**. If the AS lacks that architecture, implementation and consistency guarantees will differ. Do not claim atomic transactions spanning an HSM, multiple services, databases, and HTTP responses if none actually exist.

Distinct milestones to separate clearly:

1. **Request received:** may record a request or preliminary rejection event, not yet `TOKEN_ISSUED`.
2. **Client authentication and authorization decision:** verify grant, consent/user context if applicable, resource, scope, and policy.
3. **Token created:** finalize token kind, claims, key/`kid`, reference ID, and actually applied timestamps.
4. **Record durably persisted:** depending on compliance needs, issuance may be deemed successful only after essential registry/audit persistence succeeds.
5. **Response sent:** the point where the token may leave the AS; clear rules are needed when sending fails or connections drop mid-flight.
6. **Event delivered to audit pipeline:** may lag slightly; needs retries and deduplication rather than fire-and-forget event loss.

### Recording "Issued" Differs From "Client Received"

The AS may create and persist a token successfully, yet the HTTP connection drops before the client reads the response. A `TOKEN_ISSUED` record **does not prove** the client received or used the token. If needed, use separate events for HTTP delivery outcomes or observe token usage at the Resource Server; never treat sending a response as certain proof the user exercised permissions.

If a token was created in memory yet mandatory audit persistence fails **before sending the response**, the system can abort completing issuance and discard the undistributed token per policy. For opaque tokens, ensure unissued token state is never accidentally accepted by the RS. For self-contained JWTs, the AS cannot "revoke by clearing RAM" once a token leaves the boundary. Error-handling and retry boundaries must be explicitly designed.

## 7. Recording Token Issuance Denials

A secure system records not only `TOKEN_ISSUED`, but also **token issuance denial** events to detect brute-force, credential stuffing, or clients requesting excess privileges.

Example:

```json
{
  "schema_version": 1,
  "event_id": "evt-7124ab90",
  "event_type": "TOKEN_ISSUANCE_DENIED",
  "outcome": "DENIED",
  "occurred_at": "2027-01-15T10:01:00Z",
  "issuer": "https://identity.example.com",
  "client_id": "report-worker",
  "grant_type": "client_credentials",
  "requested_resource": "api://identity-admin",
  "requested_scopes": ["users:roles:manage"],
  "reason_code": "RESOURCE_OR_SCOPE_NOT_ALLOWED",
  "correlation_id": "req-7654abce"
}
```

A `client_id` on an **unauthenticated request** may be self-declared and unproven. In denial events, distinguish `claimed_client_id` from `authenticated_client_id`, populating `authenticated_client_id` only after verification. Never accuse a legitimate client of an attack based purely on a name an attacker placed in a request.

The `reason_code` field should use a standardized internal code catalog to aid operations. Never put detailed error hints like "7 of 8 secret characters matched", public keys, assertions, or PII into logs/responses. Under high-rate attacks, rate-limit and separate mandatory auditing from aggregated telemetry so logging itself does not become a DoS vector.

## 8. Different Token Types Require Different Metadata

| Token / Flow | Relevant Metadata | What to Avoid |
| --- | --- | --- |
| **JWT access token** | Issuer, audience, scope, subject/client, `iat`/`exp`, `kid`, `jti` if present, token type, policy version. | Storing full JWTs in logs; assuming valid signature means unrevoked. |
| **Opaque access token** | Token registry ID/safe reference, `active` state, permissions, audience, lifetime, client/subject. | Putting raw opaque tokens in audits; using raw tokens as easily queried primary keys. |
| **Refresh token** | Client, subject/consent if any, token family/rotation generation, lifetime/policy, revocation status, client binding. | Storing raw refresh tokens; assuming Client Credentials grants always issue refresh tokens. |
| **OIDC ID Token** | OP/issuer, client audience, subject, lifetime, login/issuance event, and safe reference when genuinely needed. | Treating ID tokens like access tokens; logging full `nonce` or personal claims in audits. |
| **Client assertion** (`private_key_jwt`) | Client authentication method and verification outcome; optionally trusted key ID/credential version. | Confusing client assertions with access tokens; logging raw assertions or signing keys. |
| **Token Exchange** (RFC 8693) | Actor/caller, subject reference, source issuance reference when available, requested/granted resource, scope, policy outcome. | Copying input privileges to new token without checking delegation/audience. |

**Client Credentials grant:** per RFC 6749, refresh tokens **SHOULD NOT** be issued in this flow; this lesson does not assume every token response contains a refresh token. For Authorization Code/OIDC, issuance metadata may link to user sessions and consent while minimizing personal data.

### 8.1. Refresh-Token Rotation Chain

When implementing **refresh-token rotation**, issuance metadata can model:

```text
family_id = fam-17
refresh generation 1 -> status ROTATED
refresh generation 2 -> status ROTATED
refresh generation 3 -> status ACTIVE

events:
  REFRESH_TOKEN_ISSUED
  TOKEN_REFRESHED
  REFRESH_TOKEN_ROTATED
  REFRESH_REUSE_DETECTED   (if detected)
  TOKEN_FAMILY_REVOKED     (when policy requires)
```

These event names are **illustrative conventions**. Detecting reuse typically requires a trusted state store, atomic updates, and policy decisions on invalidating the token family. Logging audit events alone without enforcing token state is **insufficient** to block old refresh token usage.

### 8.2. Sender-Constrained Access Tokens

For tokens bound via **mTLS** (RFC 8705) or **DPoP** (RFC 9449), record metadata about the **binding type** and a safe reference to the key/cert for investigation. Never log private keys, unfiltered DPoP proofs, or unnecessary full certificate details.

The Resource Server must still verify proof of key possession on every applicable request; seeing `sender_constraint = "dpop"` in audit logs **does not prove** a downstream request presented valid DPoP.

## 9. Linking Issuance Metadata With Verification and Revocation

Issuance metadata aids correlation but **does not itself determine whether a token remains valid**. When an API receives a token, it must verify according to format:

- **JWT access token:** verify signature with trusted issuer key, `iss`, `aud`, `exp`/`nbf`, token type, scope, and resource permissions. If revocation prior to `exp` is required, add state/denylist/introspection per design.
- **Opaque access token:** query a trusted introspection endpoint (RFC 7662) or controlled registry, verifying `active`, audience, scope, client/subject, and policy.
- **Refresh token:** verified by the AS at the token endpoint, **never sent to a Resource Server** to access APIs.
- **ID Token:** verified by the OIDC client per OIDC profile; **never substitutes for an access token** at APIs.

### Illustrative Event Lifecycle

```mermaid
flowchart LR
    A["TOKEN_ISSUED<br/>issuance_id + metadata"] --> B["TOKEN_USED<br/>RS audit per policy"]
    A --> C["TOKEN_REFRESHED<br/>issue new token"]
    A --> D["TOKEN_REVOKED<br/>when supported"]
    C --> A2["New TOKEN_ISSUED<br/>linked to prior issuance"]
    B --> E["Anomaly detection:<br/>scope abuse/replay"]
    E --> D
```

`TOKEN_USED` events, if collected, should be logged by the Resource Server at an appropriate level **without logging raw tokens**. Correlating issuance logs with usage logs relies on a **correlation/trace reference** or protected token reference by design. Do not assume every request carries a `jti` or RS-exposed JWT ID.

### `jti`, Token References, and Avoiding Credential Exposure

In a JWT, `jti` is an identifier, **not a signature or a secret**. If it is predictable or links to personal data, avoid printing it raw in every log/telemetry stream. For opaque tokens, the token itself may be a high-entropy secret; **never log the raw string as a lookup key**.

Illustrative reference approach:

```text
token_reference = HMAC_SHA256(
    audit_reference_key,
    issuer_id || token_kind || raw_token_or_token_identifier
)
```

This is a **conceptual formula**, not a standard protocol. Real implementations must use **structured field encoding with unambiguous component delimiters**, a separately managed HMAC key, restricted access permissions, and key rotation procedures. Never log the raw input, never share the same secret as the JWT signing key, and never treat an HMAC reference as an API-authenticating credential.

If a token already carries a non-sensitive random registry ID or internal `issuance_id`, you can use **that reference** instead of computing an HMAC over the raw token, depending on your threat model. Never send a plain unsalted hash of a low-entropy token to public logging systems.

## 10. Audit Storage Design and Consistency

### 10.1. Immutable Events and Token State

Two storage models typically work side-by-side:

| Store | Properties | Goal |
| --- | --- | --- |
| **Issuance/audit event log** | Append-only event writes with `event_id`, timestamp, schema version, actor/source, and read access controls. | Trace decision history, investigate incidents, support compliance audits. |
| **Token registry / session state** | Mutable state: active/revoked token, refresh family, expiry, client binding. | Check whether token remains usable; handle refresh/rotation/revocation. |

An **audit event stating "revoked"** does not automatically mean every Resource Server has stopped accepting self-contained JWTs: state synchronization or appropriate policy checks are still needed. Conversely, live token state alone cannot replace full history of "who issued it, when, under what policy."

### 10.2. Durable Writes, Outbox, Retries, and Idempotency

If the system requires **every emitted token to have an issuance record**, prefer durably persisting essential metadata before delivering the token and using a **transactional outbox** to publish events to the audit pipeline. When the registry and outbox share a transactional database, both records can commit in one transaction.

When publishing asynchronously:

- **At-least-once delivery** may produce duplicate events; consumers must deduplicate via `event_id` or an appropriate idempotency key.
- **Bounded retries and dead-letter handling** avoid dropping events during transient failures.
- **Latency and volume monitoring** detects stalled audit pipelines or missing data.
- **Schema evolution** via `schema_version` prevents breaking consumers when fields are added.
- **Correlation** across request, issuance, and outbox events helps reconcile lost responses or retried requests.

There is no guarantee that a retried HTTP token request yields the identical token as the first attempt. Address token issuance idempotency separately when business requirements demand it; avoid accidentally minting multiple active refresh tokens or duplicate tokens in stateful flows.

### 10.3. Java Pseudocode Example

The snippet below illustrates **one way** to record events after policy permits and a token is minted inside the AS's protected boundary. Classes/methods are pseudocode, **not real APIs to copy into Spring Security**.

```java
TokenResponse issueToken(TokenRequest request) {
    AuthenticatedClient client = authenticateClient(request);
    AuthorizationDecision decision = authorizeGrantAndScope(client, request);
    if (!decision.allowed()) {
        auditWriter.recordDenied(safeDeniedEvent(client, request, decision));
        throw new OAuthAuthorizationException(decision.publicErrorCode());
    }

    // Tokens/credentials stay strictly in protected path; never log.
    MintedToken minted = tokenIssuer.mint(decision);
    IssuanceRecord record = IssuanceRecord.fromTrustedData(
        newIssuanceId(),
        securityConfig.issuer(),
        client.id(),
        decision.grantType(),
        decision.grantedAudiences(),
        decision.grantedScopes(),
        minted.kind(),
        minted.format(),
        minted.issuedAt(),
        minted.expiresAt(),
        minted.keyId(),
        auditReference(minted), // protected reference only, never raw token
        decision.policyVersion()
    );

    // Write registry and outbox in the same transaction if sharing a DB.
    transaction.run(() -> {
        issuanceRegistry.insert(record);
        auditOutbox.insert(eventFrom(record));
    });

    // Return credential to client only after durable write requirement is met.
    return minted.toOAuthResponse();
}
```

In practice, HSM signing, database writes, message publishing, and HTTP responses **do not form a single atomic distributed transaction**. Therefore, design compensating states/recovery paths for cases where a token is minted yet the transaction fails, the connection drops, or consumers receive duplicates. If the business accepts *best-effort* auditing, document those limits and risks explicitly rather than claiming guaranteed delivery.

## 11. Security and Privacy of Issuance Metadata

Issuance metadata is valuable for indirect attacks: it reveals which clients exist, which admin scopes exist, who uses tokens when, and which key versions are active. Therefore, **protect audit data as security-sensitive data**, even though it contains no raw credentials.

### Implementation Principles

1. **Data minimization:** log only fields serving audit/incident response goals; do not copy all JWT claims.
2. **Never log credentials:** place filters/redaction at the token endpoint, reverse proxy, tracing, error handlers, and application logs; inspect queue payloads too.
3. **Access control:** separate permissions for writers, readers, security teams, and operators; avoid letting every developer browse all token history.
4. **Retention and deletion:** retain per data classification, legal/organizational obligations, and investigation needs; do not keep indefinitely "just in case."
5. **Protection at rest and in transit:** TLS, appropriate storage encryption, key management, backups, access monitoring, and tamper protection.
6. **Pseudonymization:** separate the mapping from `subject_ref` to real user; restrict access to the mapping and avoid using emails/phones as audit keys.
7. **Tamper evidence:** append-only events, modification controls, integrity checks, or immutable storage when high assurance is needed.
8. **Reliability:** shield the audit pipeline from cascading failures via queues/buffers, resource limits, drop alerts, and backpressure controls.

### Anti-Patterns to Avoid

| Flawed Design | Risk | Alternative |
| --- | --- | --- |
| Logging full token responses. | Exposes replayable access/refresh tokens. | Log selective metadata and safe references. |
| Logging raw `Authorization` headers at gateway. | Turns central logs into a credential vault. | Redact headers/tokens at collection time. |
| Using email or phone number as audit primary key. | Leaks PII and breaks on identifier changes. | `subject_ref` or protected internal ID pair. |
| Treating `client_id` in denied requests as verified client. | Misattributes attacks to legitimate clients. | Separate `claimed_client_id` and `authenticated_client_id`. |
| Treating `jti` as a secret or automatic replay defense. | Does not stop bearer token reuse. | Token binding, TTL, state/revocation, and replay policies when needed. |
| Logging `TOKEN_ISSUED` before completing decision and persistence. | Audit reports false successes. | State-aligned events; commit per requirements before response. |
| Writing async audits only in RAM and returning token immediately. | Crashes lose all issuance trails. | Durable queue/outbox with explicit failure policies. |
| Letting all staff view admin scopes, subjects, and clients. | Exposes permission map and system structure. | RBAC, redaction, data classification, and audit-access auditing. |
| Retaining logs forever without schema versioning. | Data liability and brittle queries. | Retention policies, versioning, migration testing. |

## 12. Test Scenarios

Configure an AS issuing tokens for Orders API and Billing API. Standard metadata is recorded **only upon successful issuance**, denials emit separate events, and credentials are never logged.

| Scenario | Expected Metadata/Behavior |
| --- | --- |
| Client Credentials issues JWT for `api://orders` with `orders:read`. | `TOKEN_ISSUED` event with issuer/client/grant/audience/granted scope, TTL, and key id; no raw JWT. |
| Client requests `orders:read orders:admin` yet AS issues only `orders:read`. | Record distinguishes `requested_scopes` and `granted_scopes`; client handles granted scope. |
| Client spoofs `client_id` with wrong secret. | Denial event records `claimed_client_id` (if permitted), **never** claims client authenticated; no secret logged. |
| Client requests access token for Billing while registered only for Orders. | Denied/constrained per AS policy with appropriate reason code; no false Billing issuance event. |
| An issuance record is delivered twice from outbox. | Audit consumer deduplicates by `event_id`, not double-counting issuance. |
| Registry DB fails before returning token when durable audit is required. | Do not send unrecorded token; handle failure state without marking false success. |
| Token endpoint sends `200 OK` yet client disconnects before reading body. | Issuance event does not prove client receipt; records issuance only, tracking delivery separately if evidenced. |
| Refresh token rotated successfully. | Rotation/refresh events link family/generation and update old token state per policy. |
| Old refresh token reused after rotation. | Reuse detected if stateful checks exist; security event and revocation per policy. |
| JWT revoked while signature remains valid. | Revocation event may exist; RS needs a way to learn revocation status if blocking before `exp`. |
| Token has `sender_constraint=dpop`. | Metadata records binding type without private key/proof; RS still enforces live DPoP. |
| Operators look up issuance via `correlation_id`. | Retrieves matching event under proper permissions without leaking credentials or out-of-scope PII. |

### Reasoning Exercises

1. Why shouldn't the raw access token string be the primary key of the issuance table?
2. How do `iat` in a JWT, `expires_in` in a token response, and `occurred_at` in an audit event differ?
3. Can you conclude a client **used** a token merely because a `TOKEN_ISSUED` event exists?
4. Why does an opaque access token typically need a registry/introspection yet still must not be logged raw?
5. If the AS unexpectedly issues a token containing `orders:admin`, what should the metadata record help investigate?
6. In an outbox event retry scenario, why do `event_id` and idempotency matter?
7. Why is logging `TOKEN_REVOKED` insufficient to guarantee all Resource Servers immediately reject old JWTs?
8. Why separate **claimed** `client_id` from **authenticated** `client_id` when recording denial events?

**Answer Hints:**

1. Because it is a sensitive bearer credential; use safe references and keep raw tokens out of audit stores.
2. `iat` is the JWT issuance claim timestamp, `expires_in` is the advertised duration in seconds for the client, and `occurred_at` is when the system recorded the event; they are not identical.
3. No. Issuance, response transmission, client receipt, and API usage are separate milestones.
4. Opaque tokens are secret references to AS state, and if leaked can still be used as credentials.
5. Identify policy version, grant, client, requested/granted scopes, audience, AS decision, timestamp, key version, and related tokens to respond.
6. So retries do not create phantom records or double-count issuance events.
7. Self-contained JWTs may be accepted by RSs until `exp` without state/denylist checks or additional policy enforcement.
8. Because an attacker can declare another client's `client_id`; logs must accurately reflect verified authentication level.

## 13. Implementation Checklist

- [ ] Clearly distinguish **token claims**, **token endpoint responses**, and **issuance audit events**.
- [ ] Define schema/versioning for issuance events with `event_id`, `issuance_id`, and UTC timestamps.
- [ ] Record issuer, authenticated client, grant, token kind, audience/resource, granted scopes, lifetime, and appropriate policy version.
- [ ] Separate requested scopes/resources from granted scopes/audiences; never treat client requests as granted privileges.
- [ ] Use safe `subject_ref`/`token_reference`; never store raw JWTs, opaque tokens, refresh tokens, authorization codes, secrets, or private keys in audits.
- [ ] Log denials with safe reason codes, separating `claimed_client_id` and `authenticated_client_id`.
- [ ] Pick the event recording point after the issuance decision; define durability guarantees and behavior on DB/queue failures.
- [ ] Consider transactional outbox, retries, deduplication, and schema evolution handling.
- [ ] Link issuance, refresh, rotation, revocation, and token usage without disclosing credentials.
- [ ] Restrict audit read access, encrypt, classify PII, set retention, and monitor integrity.
- [ ] Never replace RS verification of issuer, audience, lifetime, token type, scope, and resource permissions with audit data.
- [ ] Test successful/failed issuances, response timeouts, outbox retries, revoked tokens, refresh reuse, and accidental token logging in telemetry.

## Foundational References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token endpoint, scope issuance, token response, and refresh tokens.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `iat`, `nbf`, `exp`, `jti`, and NumericDate.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** claims/profile for JWT access tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying status and metadata of opaque access tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** mechanism for clients to request token revocation and limitations of revocation effectiveness.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** requesting tokens for target Resource Servers.
- **RFC 8693 — OAuth 2.0 Token Exchange:** exchanging tokens and actor/subject context.
- **RFC 8725 — JSON Web Token Best Current Practices:** handling JWTs safely and avoiding token profile confusion.
- **RFC 8705 / RFC 9449:** mTLS and DPoP for sender-constraining access tokens.

**Key takeaway:** **Recording issuance metadata means recording evidence of the issuance decision**, not archiving credentials. A useful event reveals **issuer, client/subject, grant, audience, granted scopes, lifetime, and policy outcome** using correlatable identifiers without **exposing tokens or secrets**. Good auditing supports investigation and revocation; only token verification and authorization at the Resource Server decide whether a request may access an API.
