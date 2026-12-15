# Consent Auditing and Revocation in the Secure Token Lifecycle

## 1. Why Must Consent and Token Revocation Be Audited?

In OAuth 2.0/OIDC, an application may be authorized by a user to access specific data or perform actions on their behalf. Granted permissions can change: the user withdraws consent, an administrator disables the application, an account is locked, a refresh token is stolen, or an organization terminates an integration. Systems need to know **what permissions were granted, to whom, when, under which terms/policy version, who modified them, and which credentials must no longer be accepted**.

Two related but distinct capabilities are involved:

- **Consent auditing** records evidence and history of granting, modifying, denying, or withdrawing consent/authorization in the system.
- **Token revocation** instructs the Authorization Server (AS) to invalidate tokens or credentials via supported mechanisms so resource servers stop accepting them per policy.

Simply logging that a user clicked “Revoke” does not guarantee that cached access tokens immediately become invalid. Conversely, revoking a refresh token does not automatically prove that every previously issued JWT access token is blocked immediately if resource servers verify offline.

This lesson focuses on the consent/grant lifecycle, audit evidence, OAuth token revocation, refresh-token rotation, per-session or per-client revocation, event propagation to resource servers, and testing post-revocation validity windows.

## 2. Distinguishing Consent, Authorization Grant, Session, and Token

These concepts are often lumped together as “granted permissions,” yet each has its own lifecycle:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Consent** | Records user agreement for a client to access described scopes when the flow/policy requires consent | Alice agrees to let an app read email |
| **Authorization grant** | Authorization managed by the AS to issue tokens under an OAuth flow | Alice's grant for client `mail-app` with approved scopes |
| **Access token** | Short-lived credential used to call resource servers | Token with `aud=api://mail` |
| **Refresh token** | Credential used at the token endpoint to obtain new access tokens under a grant | Application session's refresh token |
| **Login session** | Authentication session state at the OpenID Provider/browser | Alice's SSO session |
| **ID token** | OIDC assertion about an authentication event intended for an OIDC client | ID token with `aud=web-client` |
| **Client authorization** | Application/service permissions administered or granted by the AS | Client credentials of `billing-service` |
| **Audit event** | Record of a security/authorization event that occurred | `consent.revoked` |

**Consent is not synonymous with all forms of authorization.** In the Client Credentials Grant, a service is typically authorized by an administrator via client policy; no end user clicks consent for each token request. A client may be authorized by an organization, policy, or administrative agreement. Auditing must still capture who approved it and what scope was granted.

OAuth consent also does not automatically equate to “valid consent” under every data protection law. Establishing legal basis, processing purposes, privacy notices, and proving statutory consent belong to organizational governance/legal teams; OAuth logs serve as one piece of technical evidence.

## 3. Consent and Authorization Grant Lifecycle

A typical consent flow transitions through these states:

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Granted: User / policy approves
    Requested --> Denied: Rejected
    Granted --> Updated: Scope or resource changes
    Updated --> Granted
    Granted --> Revoked: User / admin revokes
    Granted --> Expired: Grant expires per policy
    Granted --> Suspended: Account / client / tenant locked
    Suspended --> Granted: Restored per workflow
    Denied --> Requested: Requested again
    Revoked --> Requested: New consent later
```

This is a conceptual state model; real AS implementations may use different states or data models. Key principles to preserve:

- **Requested:** record the client, resource, scopes, and requested purpose.
- **Granted:** record the exact approved permissions rather than merely storing `consented=true`.
- **Updated:** scopes, resources, client metadata, or privacy notices changed; determine whether re-consent is required.
- **Denied:** record denials to avoid prompting repeatedly outside policy; never turn a denial into a grant.
- **Revoked:** the grant can no longer serve as the basis for issuing new tokens; handle already-issued tokens according to revocation policy.
- **Expired/Suspended:** authorization expired or paused due to account/client/tenant status; distinguish this from explicit user-initiated revocation.

Do not delete consent history simply because current state changed. History is audit evidence, whereas current state is the outcome of a sequence of events. When personal data must be deleted under a retention policy, apply appropriate retention/anonymization policies without breaking mandatory audit requirements.

## 4. What a Consent Audit Record Must Capture

A useful audit record must answer: **who granted permission, to which client, on which resource, with which scopes, at what time, and based on what information?**

| Field | Meaning | Notes |
| --- | --- | --- |
| `event_id` | Unique event identifier | Used for deduplication and lookup |
| `event_type` | `consent.granted`, `consent.updated`, `consent.denied`, `consent.revoked` | Standardized event names |
| `subject_id` | Involved user/principal | Use internal/pseudonymous ID if appropriate |
| `tenant_id` | Grant's tenant | Verified canonical tenant |
| `client_id` | Application receiving permissions | Never log client secret |
| `resource` / `audience` | Authorized API/data | Store canonical value |
| `requested_scopes` | Requested scopes | Allows comparing request against decision |
| `granted_scopes` | Actually approved scopes | Never store only requested scopes |
| `consent_version` | Version of screen/notice/policy | Needed to know what information the user saw |
| `occurred_at` | Event timestamp | Use UTC with synchronized clocks |
| `actor` | User, admin, or system performing the change | Distinguish subject from actor |
| `decision` / `reason_code` | Outcome and reason per taxonomy | Avoid free-form sensitive content |
| `correlation_id` | Link to request/trace | Never use as a credential |
| `source` | Execution channel, e.g., account settings/admin console | Avoid storing excessive device fingerprints unnecessarily |

Example consent-grant event:

```json
{
  "event_id": "evt-01J-CONSENT-42",
  "event_type": "consent.granted",
  "subject_id": "user-123",
  "tenant_id": "tenant-01",
  "client_id": "reporting-app",
  "resource": "api://reports",
  "requested_scopes": ["reports:read", "profile"],
  "granted_scopes": ["reports:read", "profile"],
  "consent_version": "privacy-notice-v5",
  "actor": {
    "type": "user",
    "id": "user-123"
  },
  "occurred_at": "2026-11-23T10:00:00Z",
  "decision": "granted",
  "correlation_id": "req-7f31"
}
```

This schema is illustrative. Never store access tokens, refresh tokens, client secrets, private keys, full HTTP `Authorization` headers, or user data payloads in audit events. If you must reference a specific token, use a safely designed identifier/fingerprint and restrict audit access.

## 5. Audit Trails Must Protect Integrity

Audit logs are only reliable if operators cannot silently alter or delete history without detection. A design can incorporate:

- **Append-only event store:** append new events instead of updating/deleting past events.
- **Restricted writer:** only the AS/consent service may write events under an authenticated workload identity.
- **Read separation:** audit read permissions are separated from permissions to grant/revoke consent, supporting independent review.
- **Integrity protection:** hash chains, event signatures, or immutable/WORM storage where risk and audit requirements demand it.
- **Time integrity:** synchronized clocks, UTC timestamps, and rules for handling clock skew.
- **Retention policy:** clear retention windows aligned with purpose and obligations; delete or anonymize in a controlled manner upon expiration.
- **Sensitive data minimization:** record only essential claims/metadata, masking identifiers where feasible.
- **Alerting:** detect bulk revocations, abnormal scope changes, out-of-hours admin grant changes, or interruptions to the audit pipeline.

Conceptual hash-chain example:

```text
eventHash[n] = H(
    canonical(event[n]) ||
    eventHash[n - 1]
)
```

A hash chain helps detect modification, deletion, or reordering when anchored to an independently protected trusted checkpoint. If an attacker can alter both the events and the entire chain plus its anchor, a hash chain alone does not guarantee immutability. High-assurance requirements call for periodic hash signing/anchoring or an independently controlled audit store.

**Never handle logging failures by silently dropping events.** If the audit store is unavailable, the system must have an explicit policy: sensitive grant/revoke operations may fail closed or write to a protected durable local queue for forwarding. Never declare a revocation successful if grant state changed while mandatory audit evidence was not persisted per policy.

## 6. OAuth 2.0 Token Revocation per RFC 7009

RFC 7009 defines an endpoint for clients to ask the AS to revoke tokens. The client sends the token to be revoked to the **revocation endpoint**, not to a resource server.

Illustrative request:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

token=<token-to-revoke>&token_type_hint=refresh_token
```

Key points to remember:

- The client must authenticate to the AS per client and revocation endpoint policy.
- `token` is the token value to revoke; protect the request over TLS.
- `token_type_hint` hints at the token type, such as `refresh_token` or `access_token`; the AS must still determine the actual token.
- Do not record the token request in access logs or debug logs.
- The AS may handle related tokens per policy, such as access tokens derived from that refresh token.

The typical response is:

```http
HTTP/1.1 200 OK
Content-Length: 0
```

Under RFC 7009, the endpoint returns HTTP 200 both when the token was revoked and when the token was invalid or no longer existed. This response avoids leaking to the client whether a particular token is currently valid. If the token type is unsupported, the AS may return `unsupported_token_type` per the specification.

**HTTP 200 is not sole proof that every resource server has stopped accepting the token.** It indicates the AS processed the request under the revocation contract; propagation delay to APIs depends on the token verification mechanism, caching, and event propagation.

## 7. Revoking Consent/Grant Differs from Revoking a Single Token

This is the most critical distinction in design:

| Operation | What Changes | Effect on Tokens |
| --- | --- | --- |
| **Revoke consent/grant** | Authorization basis of subject for client/resource/scope | AS should stop issuing new tokens for the grant; existing tokens require revocation/denylist/introspection/TTL policy |
| **Revoke refresh token** | Credential used to request new access tokens | Cannot continue refreshing with that token; related tokens may be revoked per policy |
| **Revoke access token** | A specific access token | Resource servers need a way to learn the token is invalid before `exp` if required |
| **Logout OIDC session** | Login session at OP/IdP | Does not automatically guarantee all user/client access tokens are revoked |
| **Disable OAuth client** | Client registration/ability to authenticate or request tokens | AS can reject new token requests; already-issued tokens must be handled separately |
| **Disable user/tenant** | Status of principal or organization | Must block tokens, memberships, and related authorization decisions within SLA |

For example: Alice revokes consent for `reporting-app`. The AS marks the grant inactive and rejects new refresh/token requests for that grant. However, a JWT access token issued 5 minutes earlier may still be accepted by an API if the API checks only signature and `exp` without checking grant/token state. If the requirement states “revocation must take effect within 30 seconds,” the system must design revocation-state propagation to meet that SLA.

Never assume a “Disconnect app” button that merely deletes a refresh token from the browser has revoked all permissions. The action must invoke the proper AS consent and token management APIs/endpoints.

## 8. Refresh Token Rotation and Revoking the Entire Token Family

Refresh tokens generally live longer than access tokens and can mint new access tokens. When the AS supports rotation, each use of a refresh token issues a new token and invalidates the old one.

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization Server
    C->>AS: Refresh RT-1
    AS->>AS: Validate RT-1 and grant
    AS-->>C: AT-2 + RT-2
    Note over AS: RT-1 becomes invalid
    C->>AS: Reuse RT-1 (replay)
    AS->>AS: Detect reuse according to policy
    AS-->>C: invalid_grant / revoke token family
```

Some AS implementations use a *token family* or reuse detection mechanism: when a previously used refresh token is replayed, the AS can invalidate the entire associated family. Exact behavior depends on the AS and policy—consult vendor documentation.

Implementation requirements:

1. Store refresh tokens in a secure, encrypted store with restricted read access.
2. Synchronize refreshes for the same principal/client/grant so multiple workers do not reuse the old token.
3. Upon receiving a refresh response, store the new access token and refresh token using an atomic/CAS operation.
4. Stop using the old refresh token after rotation.
5. If reuse/replay is detected, flag the session/grant/family per policy, revoke related tokens, and require re-authentication if needed.
6. Audit rotation/reuse/revocation events without logging token values.
7. Never send refresh tokens to resource servers, logs, queues, or services not responsible for token management.

The Client Credentials Grant normally does not require refresh tokens; the service re-authenticates with its credentials to request a new access token. Do not build refresh-token workflows for a grant if the AS does not issue them.

## 9. JWTs and Opaque Tokens: How Far Does Revocation Reach?

### 9.1. Opaque Access Tokens

With opaque tokens, resource servers typically call the introspection endpoint (RFC 7662) or an AS-provided verification mechanism. If the AS marks the token `active=false`, the API can reject it. However, if the resource server caches `active=true` for 5 minutes, a token revoked right after a cache refresh may continue to be accepted until the cache expires or is invalidated.

Therefore, define:

- Maximum introspection cache TTL.
- Cache invalidation events when tokens/grants/consents are revoked.
- Behavior when the AS/introspection endpoint times out.
- Whether to fail closed or use stale cache during an outage.
- How to distinguish `inactive` from connection/5xx errors.

Never default introspection errors to `active=true`. If an API cannot verify a token per policy, it must not silently accept it.

### 9.2. JWT Access Tokens

JWTs can be verified offline using signature, issuer, audience, and time claims. Once issued, the resource server does not necessarily call the AS on every request, making immediate revocation harder.

Options:

| Strategy | How It Works | Trade-offs |
| --- | --- | --- |
| **Short-lived access tokens** | Reduce TTL so tokens expire quickly | Shrinks exposure window but does not revoke immediately |
| **Denylist by `jti`/fingerprint** | API checks whether the token ID is revoked | Requires store/cache and lookup; must verify token before trusting `jti` |
| **Grant/session version** | Token carries version/session ID; API compares against current state | Requires up-to-date state source and clear policy |
| **Introspection** | Resource server queries AS for token status | Adds latency/AS dependency; cacheable |
| **Revocation event push** | AS emits events so APIs evict caches/block tokens | Requires delivery guarantees, ordering, retries, and event replay |
| **Signing-key rotation** | Replace/remove signing key | Broadly affects all tokens using that key; never use to revoke a single token |

If using `jti`, the API must verify signature/issuer/audience before checking the denylist. Never trust `jti` in an unverified JWT. Denylist entries must live at least until the token expires or per policy; keys should be namespaced by issuer to prevent ID collisions across issuers.

**Do not rotate the system-wide signing key to revoke a single access token** unless responding to a signing-key compromise. Key rotation can break many other valid tokens and cause widespread disruption.

## 10. Propagating Revocation to Services

A system with an API Gateway, Orders, Billing, and Inventory needs a revocation-state propagation path. For example:

```mermaid
flowchart LR
    U[User / Admin] -->|Revoke consent| AS[Authorization Server]
    AS --> DB[(Grant + token state)]
    AS --> AU[Append-only audit]
    AS --> EV[Revocation event]
    EV --> G[API Gateway]
    EV --> O[Orders API]
    EV --> B[Billing API]
    EV --> I[Inventory API]
    G --> C1[(Local denylist/cache)]
    O --> C2[(Local denylist/cache)]
    B --> C3[(Local denylist/cache)]
    I --> C4[(Local denylist/cache)]
```

A revocation event may contain metadata:

```json
{
  "event_id": "rev-00042",
  "event_type": "token.grant.revoked",
  "issuer": "https://auth.example.test",
  "tenant_id": "tenant-01",
  "subject_id": "user-123",
  "client_id": "reporting-app",
  "grant_id": "grant-9f81",
  "resource": "api://reports",
  "revoked_at": "2026-11-23T10:05:00Z",
  "reason_code": "user_withdrawal",
  "version": 8
}
```

This event schema is illustrative; never send raw tokens in events. To block a specific access token, the event can carry a verified `jti` or a keyed, issuer-namespaced fingerprint. When revoking an entire grant, the event must identify grant/session/client/subject/tenant sufficiently for resource servers to look up affected state.

### 10.1. Requirements for Event Propagation

- **Reliable delivery:** broker/outbox, retries, and dead-letter handling so revocation events are not lost.
- **Idempotency:** each consumer stores `event_id`/version and handles duplicate events safely.
- **Ordering/versioning:** older events must not overwrite newer state; use per-grant or per-aggregate versions/sequences.
- **Authentication:** consumers accept events only from authenticated producers; protect the channel with TLS/mTLS and ACLs.
- **Tenant binding:** an event for tenant A must not invalidate tenant B if the revocation scope is limited to A.
- **Bounded processing time:** measure the time from when the AS persists revocation until all resource servers enforce it.
- **Recovery:** when a consumer comes back online after downtime, replay events or reconcile against AS state before serving sensitive traffic.
- **Audit:** record that the consumer received/applied the event, without logging tokens.

The Outbox pattern helps synchronize updating grant state in the database and emitting events: persist the revocation state together with an outbox record in one transaction; a publisher dispatches the event afterward; consumers are idempotent. Never update the database to revoked and emit the event best-effort without recovery if the process crashes between the two steps.

## 11. Audit Event Taxonomy and History Example

Standardize event names by entity type and action:

| Event | When Emitted | Core Contents |
| --- | --- | --- |
| `consent.requested` | Consent prompt begins | Subject, client, requested resource/scope |
| `consent.granted` | Consent approved | Granted scopes, consent version, actor |
| `consent.denied` | User declines | Client, request context, reason code |
| `consent.updated` | Scope/resource/notice changes | Controlled before/after, policy version |
| `consent.revoked` | User/admin withdraws consent | Grant ID, actor, timestamp, reason |
| `token.issued` | AS issues token | Client, grant, audience, scope, token type, expiry; never store token |
| `token.revocation.requested` | Client requests revocation | Client, token type hint, request ID; never log token |
| `token.revoked` | AS processes revocation | Safe token/grant reference, outcome |
| `refresh.reuse_detected` | Old refresh token reused | Family/grant ID, client, risk signal |
| `client.disabled` | Client disabled | Actor/admin, reason, scope of impact |
| `tenant.suspended` | Tenant suspended | Tenant, actor, policy action |
| `revocation.propagated` | Resource server applies revocation event | Consumer, event ID/version, latency |

A condensed audit sequence might look like:

```text
10:00 consent.granted       subject=user-123 client=reporting-app scopes=reports:read
10:01 token.issued          grant=grant-9f81 audience=api://reports ttl=300s
10:05 consent.revoked       grant=grant-9f81 actor=user-123
10:05 token.revoked         grant=grant-9f81 result=accepted
10:05 revocation.propagated consumer=reports-api version=8
10:05 authorization.denied subject=user-123 reason=grant_revoked
```

Timestamps in the example illustrate ordering only. Audits need precise timestamps, correlation IDs, actors, outcomes, and versions for investigation. Do not rely on free-form text logs as the sole source of state; use a versioned event schema and a data store suited for querying and retention.

## 12. OIDC Logout Differs from Consent/Token Revocation

OIDC logout concerns ending a login session at the OpenID Provider or notifying Relying Parties that the user's session has ended. Mechanisms such as RP-Initiated Logout and Back-Channel Logout help synchronize session state between the OP and clients.

However:

- **Logout** does not implicitly revoke every issued OAuth access token.
- **Token revocation** does not necessarily terminate a browser SSO session.
- **Consent revocation** alters permissions/grants between a subject and a client; it does not mean logging out of every application.
- **Disabling an account** may require simultaneously ending sessions, invalidating grants, and revoking tokens depending on policy.

For example, Alice logs out of a portal, yet an access token used by a background job may remain valid until `exp` unless the system enforces revocation/denylisting/session checks. Conversely, Alice revoking consent for one app may remain signed into SSO in other applications.

If an application needs a comprehensive “disconnect” behavior, explicitly define what is revoked: consent/grant, refresh token family, access tokens, sessions, client authorization, or all of them. The UI must accurately describe the scope of impact.

## 13. Error Handling, Retries, and Uncertain State

Revocation is a security operation with side effects. Clients must distinguish:

| Situation | Handling |
| --- | --- |
| AS returns HTTP 200 from revocation endpoint | Record that AS processed per RFC 7009; monitor propagation if SLA requires |
| Client times out after sending request | Outcome is uncertain; safely retry per endpoint semantics using correlation ID and check grant state as needed |
| Token invalid/already revoked | RFC 7009 typically still returns 200 to prevent token probing |
| `unsupported_token_type` | Verify token type and AS capabilities |
| `invalid_client` | Fix client authentication; do not retry indefinitely |
| Audit store fails to write | Apply fail-closed/durable-queue policy for sensitive actions; do not report completion unless audit requirements are met |
| Revocation event fails to reach consumer | Retry/replay/reconcile; measure propagation lag and alert |
| Resource server loses connection to AS | Apply defined fail policy; never default unverified tokens to valid |

On timeouts, do not assume the request was not processed. The AS may have revoked the token while the response was lost. Client design needs appropriate idempotency/reconciliation—never re-grant permissions just to recover a request.

If revoking a token cannot immediately confirm state, the UI can display a “processing” state until the workflow confirms. Do not report “completely disconnected” merely because the HTTP request was sent.

## 14. Designing Consent/Revocation Management APIs

A permission management application may expose operations such as:

```http
GET /account/authorized-apps
GET /account/authorized-apps/{clientId}
POST /account/authorized-apps/{clientId}/revoke
```

This is an illustrative business API, not a standard OAuth endpoint. The AS/vendor may provide a dedicated consent management API; the RFC 7009 endpoint handles only token revocation.

When a user revokes an app, the backend must:

1. Authenticate the user session and validate CSRF if browser cookies are used.
2. Resolve grant/client/tenant from server-side data; never trust client-supplied `clientId` or `tenantId` without authorization checks.
3. Verify the user is authorized to manage that grant.
4. Update grant/revocation state transactionally and write the audit record.
5. Revoke refresh tokens/related tokens per AS policy.
6. Emit invalidation events to resource servers or update state so introspection/denylists can observe it.
7. Return a clear outcome and propagation status.
8. Retain audit history per retention policy.

This API must enforce strict authorization. Users cannot revoke another user's grants; administrators may act only within their assigned tenant/role scope. Protect against CSRF, enforce rate limits, and audit admin actions.

## 15. Testing Consent Auditing and Revocation

| Test | Condition | Expected Result |
| --- | --- | --- |
| T1 — Grant audit | User approves client and scopes | `consent.granted` recorded with actual scopes, version, and actor |
| T2 — Denial audit | User declines consent | `consent.denied` recorded; no grant created |
| T3 — Update consent | Scopes change | Controlled before/after recorded; re-consent prompted if policy requires |
| T4 — Revoke grant | User withdraws consent | Grant moves to revoked; new token/refresh requests rejected |
| T5 — Revoke refresh token | Valid refresh token sent to AS | Cannot use that refresh token to obtain new access tokens |
| T6 — Revoke access token | Access token revoked | Resource server rejects per designed revocation mechanism |
| T7 — Unknown token | Non-existent token sent to RFC 7009 endpoint | Response does not leak whether token existed |
| T8 — Invalid client | Wrong client auth at revocation endpoint | AS rejects client per policy |
| T9 — Rotation reuse | Old refresh token reused after rotation | Reuse detected and token family handled per policy |
| T10 — Offline JWT | Unexpired JWT after grant revoked | API rejects within SLA if denylist/version/introspection/events exist |
| T11 — Introspection cache | Token revoked while stale active cache entry exists | Invalidation/TTL bounds acceptance window |
| T12 — Duplicate event | Consumer receives same revocation event multiple times | Idempotent handling; state remains accurate |
| T13 — Out-of-order event | Older version event arrives after newer version | Does not roll back grant state |
| T14 — Consumer offline | Resource server disconnected during revocation | Replay/reconcile after coming online; propagation lag measured |
| T15 — Tenant boundary | Revoke grant in Tenant A | Does not mistakenly revoke Tenant B's grant if policy is tenant-scoped |
| T16 — OIDC logout | User logs out of OP | Do not assume access tokens are revoked; verify designed behavior |
| T17 — Audit integrity | Attempt to modify/delete stored events | Detected via integrity/WORM/hash/signature controls |
| T18 — Audit outage | Audit store unavailable during revocation | System follows fail policy/durable queue; does not report false success |
| T19 — Token leakage | Enable HTTP debug or error logging | No tokens, secrets, or `Authorization` headers in logs |
| T20 — Bulk revoke | Admin disables client or tenant | Accurate impact scope; approvals/audits/alerts and propagation tracking present |

Beyond functional tests, measure **revocation propagation latency**: from when the AS records revocation until every resource server actually rejects the token. Set SLA thresholds according to risk, e.g., 30 seconds for a system requiring fast revocation; this is only an example, not an OAuth standard. Test under load and when the broker/consumer/AS encounters failures to confirm the SLA holds meaningfully.

## 16. Key Takeaways and References

Consent auditing answers **what permissions were granted or withdrawn, by whom, to which client/resource, and based on what information**. Token revocation answers **which credentials the AS stopped accepting and when resource servers learn about it**. The two activities must be linked via grant ID, client, subject, tenant, and event correlation, yet neither replaces the other.

A sound design records integrity-protected audits, separates consent/grants from access tokens and sessions, revokes the right token families, handles offline JWT validation and introspection caches, propagates events reliably, measures propagation latency, and never logs raw credentials.

Reference standards:

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, client authentication, and response semantics.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization grants, access tokens, and refresh tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking token state at resource servers.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting refresh tokens, rotation, and replay detection.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): consent, authentication, and ID tokens in OIDC.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): initiating logout at the OpenID Provider.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): notifying relying parties of session termination.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `sub`, `aud`, `exp`, `jti` claims and JWT structure.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and validation.
