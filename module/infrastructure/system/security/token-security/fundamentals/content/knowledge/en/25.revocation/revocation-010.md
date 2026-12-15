# Audit Revoke Action

A user notices their phone is lost and clicks **"Log out this device"** on a session management page. The application calls the authorization server (AS) to revoke the refresh token; the UI displays **"Logged out."** Ten minutes later, the system detects a request sent to Orders API using an access token issued prior to revocation. The security team wants to answer: **Who requested the revocation? Which token/grant was affected? When did the AS apply the change? Are related access tokens still accepted by resource servers (RSs)? Who investigated and handled the incident?**

If the system only has a log line `POST /revoke 200 OK`, those questions are nearly impossible to answer accurately. Under **RFC 7009**, the revocation endpoint returns success for already-revoked tokens, unfound tokens, and validly processed tokens alike, so as **not to disclose token existence to clients**. Furthermore, **revoking at the AS does not automatically cause every access token copy to be rejected by RSs right away**: offline-verified JWTs, introspection caches, propagation, and application sessions all follow distinct lifecycles.

**Auditing revoke actions** is the design of a trustworthy, structured, secret-preserving audit trail for the **request**, **decision**, **state change**, **impact scope**, and **propagation outcome** of a revocation action. This audit trail must support investigations and policy compliance, yet **never become a leak source for access/refresh tokens** or user PII.

This lesson belongs to the **Revocation** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. The module context covers trust models and lifecycles of JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, issuers, scopes, audiences, storage, revocation, and preventing token theft/replay. The focus here is **auditing revocation actions**, not merely calling the revocation endpoint. No additional scope notes apply.

**Learning Objectives**

- Distinguish **revoke request**, **authorization/decision**, **state change**, **revocation propagation**, and **resource-server enforcement**.
- Understand HTTP and privacy semantics of **OAuth 2.0 Token Revocation (RFC 7009)**, especially returning 200 without confirming whether a token existed.
- Design an **audit event schema** capturing actor, target, action, outcome, timestamp, reason, correlation, and policy context **without raw tokens**.
- Verify permissions of users, OAuth clients, services, or administrators before permitting session/token revocation.
- Use **transactional outboxes**, idempotency, correlation, and race controls to preserve audit integrity alongside state changes.
- Audit effects across **refresh-token families**, opaque token introspection, offline JWT access tokens, and RS caches.
- Build an audit pipeline featuring access control, tamper resistance, retention, and data minimization.
- Author negative tests for spoofed, failed, retried, and concurrent revocations, token theft/replay, and audit loss.

## 1. Distinguishing "Revoking a Token" from "Auditing Revocation"

**Revocation** causes a token or grant to no longer be considered valid by the AS per policy. **Auditing** records a meaningful event chain proving who requested it, what conditions were checked, what the system did, and which outcomes were confirmed.

| Perspective | Revocation (Action) | Audit Revoke Action (Evidence) |
| --- | --- | --- |
| Core question | Is the token/grant still accepted or renewable? | Who requested it, why, what decision occurred, and how far did it take effect? |
| Processing components | AS, token store, revocation service | AS audit producer, outbox/event bus, audit store, monitoring |
| Sensitive data | Raw tokens, grant state, refresh-token families | **Minimal metadata**, non-redeemable target identifiers |
| Temporal nature | State mutation at a point in time | Timeline: attempted → accepted/rejected → committed → propagated |
| Success criterion | Revocation policy is enforced | Evidence is **tamper-resistant, traceable, and leaks no secrets** |
| Notable risk | Old tokens still accepted by RSs | Misleading "success" logs, dropped events, PII/token leaks |

**Never record `revocation_succeeded=true` solely from an HTTP 200.** Clarify whether "succeeded" refers to the **HTTP contract**, **AS state transition**, or **RS rejection**, as those three are not identical.

### 1.1. Questions a Strong Audit Trail Must Answer

1. **Who:** which authenticated actor? End user, administrator, OAuth client, or automated job?
2. **What:** which token/grant type, client, subject/tenant, and device/session/family scope was affected?
3. **When:** timestamps of request, decision, state commit, and downstream confirmations?
4. **Why:** standardized reason: user logout, lost device, suspicious reuse, admin disable, or incident response?
5. **How:** via RFC 7009, admin console, automated risk policy, or user self-service?
6. **Decision:** was the caller authorized, which policy applied, and was the request allowed or denied?
7. **Effect:** where was it marked inactive/revoked, did cascades occur, and were other tokens impacted?
8. **Evidence:** does the event carry correlation IDs, transaction IDs, integrity/retention controls, and who read it?

**Audit does not replace enforcement**: you can have clean events while an RS still accepts revoked tokens. Conversely, proper revocation without auditing makes incident investigation very difficult.

## 2. Four Distinct State Layers to Record Separately

A classic flaw is reusing a single `revoked=true` boolean across all system layers. In practice, distinguish:

| Layer | Illustrative Status | Accurate Audit Interpretation |
| --- | --- | --- |
| **1. Request** | Revocation endpoint receives HTTP POST | `REQUEST_RECEIVED`, does not prove caller is authorized |
| **2. Decision** | Policy checks client/actor and target | `AUTHORIZED` or `REJECTED`; may withhold target existence |
| **3. AS state** | Token/grant record marked inactive/revoked | `STATE_CHANGED` or `ALREADY_INACTIVE` if known internally |
| **4. Propagation/enforcement** | Introspection/RS/caches begin rejecting | `PROPAGATION_CONFIRMED` per specific RS(s), never assumed from state change |

Example timeline:

```text
T0   HTTP revoke request received
T1   Client authentication + ownership/policy validated
T2   AS token/grant state committed as revoked
T3   Outbox event published to audit/invalidation bus
T4   RS A invalidates cached introspection (if supported)
T5   RS B still accepts an offline JWT until expiry/policy check
T6   Measured endpoint probe confirms RS B rejects token
```

Milestones T0–T6 are **illustrative**, not a guarantee every system emits T4/T6. With offline JWTs, RS B may reject only at `exp` without a denylist/state lookup. Audits must state **what was observed/guaranteed**, never auto-populating `all_services_revoked=true`.

### 2.1. "Request Accepted" Is Not "Revocation Globally Effective"

An HTTP 200 at the AS can signify **the endpoint processed the request under privacy-preserving rules**, while:

- The raw token never existed or had already expired.
- A refresh token was revoked, yet live access tokens still work until `exp`.
- AS marked an opaque access token inactive, while an RS keeps cached `active=true`.
- A self-contained JWT access token continues passing offline signature checks at APIs.
- Invalidation events have not yet reached every gateway/RS instance.

Audits must **clarify the exact source of truth** for each reported state.

## 3. RFC 7009: Revocation Protocol and Audit Surface

**RFC 7009 — OAuth 2.0 Token Revocation** defines the revocation endpoint for OAuth tokens, typically called by clients to cancel further access. The endpoint must run over TLS, accepting HTTP `POST` with an `application/x-www-form-urlencoded` body containing `token` and optional `token_type_hint`.

Example revocation request **from a confidential client**:

```http
POST /oauth2/revoke HTTP/1.1
Host: login.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<refresh-token-secret>&token_type_hint=refresh_token
```

**`token` is a live secret** in the HTTP request and **must never be copied into audit events, access logs, tracing, or error reports**. `token_type_hint` is strictly a lookup hint for the AS; the AS must never grant authority solely from a client-supplied hint.

### 3.1. HTTP 200 Is Not a Token-Confirmation Oracle

RFC 7009 success response:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Under RFC 7009, the AS returns **HTTP 200** both when a token was revoked **and when the client submits an invalid token**. This prevents the revocation endpoint from becoming an oracle revealing token existence/validity.

Therefore:

- **HTTP contract:** 200 is a valid response to callers per revocation semantics.
- **AS internal audit:** can distinguish found, already-revoked, and non-existent targets **inside access-restricted audit storage**, per privacy design.
- **Client:** **must never** treat 200 as proof the AS knew the token or that all related access tokens died.

### 3.2. When Are Errors Returned?

| Case | Standard/Policy Behavior | Separate Audit |
| --- | --- | --- |
| Valid token belonging to authorized client | HTTP 200 | Record state transition and affected scope |
| Non-existent / already invalid token | HTTP 200 | Record appropriate internal outcome without leaking existence |
| Wrong client authentication (confidential) | Appropriate OAuth HTTP error, usually 401 | Record attempted/rejected without logging credentials |
| Body missing `token` or malformed | OAuth/AS request error | Record bounded validation failure |
| Unsupported `token_type_hint` | May return `unsupported_token_type` per RFC 7009 | Record policy/compatibility error |
| Caller tries revoking another client's token | AS enforces binding/ownership; hides target info | Record unauthorized attempt in restricted audit channel |

**Never design an RFC 7009 endpoint returning 404 or "token belongs to user X"** if doing so leaks info outside the contract. Internal admin endpoints may differ from RFC 7009, provided docs and access controls explicitly govern them.

### 3.3. The Revocation Endpoint Is Security-Sensitive

An attacker may try revoking others' tokens to cause denial of service. Thus the endpoint must enforce:

- Client authentication and token↔client binding per RFC 7009 and registration.
- Authorization for self-service/admin/automation actions at both gateway and business layers.
- CSRF protection when UIs use browser sessions/cookies to call management endpoints; rate limits/abuse controls.
- TLS, request size limits, and input validation against flooding.
- Separation between permissions to view audit events and permissions to trigger revocation.

**A log saying "called /revoke" does not prove the request was properly authorized.**

## 4. OAuth/OIDC Roles and Authority to Revoke

Never lump **end users**, **OAuth clients**, **AS**, **RS**, and **admins** into one generic `system` actor.

```mermaid
sequenceDiagram
    participant U as User/admin/automation
    participant APP as Client/app or admin backend
    participant AS as Authorization server
    participant DB as Token/grant state store
    participant AUD as Protected audit/outbox
    participant RS as Resource server
    U->>APP: Request revoke + reason/context
    APP->>AS: Authenticated revocation action
    AS->>AS: Authenticate actor/client and check permissions
    AS->>DB: Check target & atomic state transition
    DB-->>AS: Committed or no change needed
    AS->>AUD: Audit decision/state + correlation, no raw token
    AS-->>APP: RFC 7009 200 or matching error
    AUD-->>RS: Optional invalidation event per contract
    RS->>RS: Check token state/TTL/cache/denylist
    RS-->>AUD: Optional propagation/validation evidence
```

This diagram is a **conceptual model**. To prevent losing events between DB commit and publish, real implementations should **write audit/outbox records inside the same state transaction** and publish asynchronously. Never assume the diagram's audit arrow represents an infallible network call.

### 4.1. Common Actors

| Actor | Typical Permitted Actions | Mandatory Controls |
| --- | --- | --- |
| Registered OIDC/OAuth client | Revoke tokens issued to itself per contract | Client authentication/binding and tenant policy |
| Self-service end user | Unlink own devices/sessions | Session auth, CSRF, device ownership |
| Organization admin | Revoke user sessions within managed tenant | RBAC/ABAC, admin auditing, reason, optional step-up |
| Security automation | Revoke grants on suspected token theft | Workload identity, scoped privilege, change policy |
| AS internal job | Clean up expired tokens/grants or react to reuse | Service identity, policy version, correlation |
| Resource server | Typically verifies tokens; may report risk per contract | Must not arbitrarily revoke any client's tokens |

**Never trust `actor_id` in request JSON as an identity source.** Derive the actor from a **verified session, client authentication, service identity, or delegated context**.

## 5. Audits Must Record Denials Too, Not Only Successes

A system emitting events only after `update revoked = true` misses:

- Attackers probing thousands of token strings.
- Clients with revoked credentials still attempting to revoke or refresh.
- Users in tenant A trying to revoke tenant B's sessions.
- Admins lacking permissions or past step-up authentication windows.
- Requests blocked by rate limits/CSRF before touching the token store.

For invalid or unauthorized requests, audits should record a **bounded denial event**:

```json
{
  "event_type": "TOKEN_REVOCATION_REQUEST_REJECTED",
  "request_id": "req-7d0c",
  "actor_kind": "oauth_client",
  "authenticated_client_id": "orders-web",
  "action": "revoke",
  "decision": "deny",
  "reason_code": "CLIENT_NOT_AUTHORIZED",
  "occurred_at": "2026-11-23T02:45:00Z",
  "target_reference": null
}
```

Values **are examples**, logging no PII or raw target tokens. When the actor is unknown, record `actor_kind=unauthenticated` with filtered request metadata—**never attributing** unverified input user/client identities.

### 5.1. Recording Bounded Internal Outcomes

Requests probing random tokens must not learn from responses whether tokens existed. Internal audits may still record a code like `UNKNOWN_OR_INACTIVE` **for abuse analysis**, provided:

- No public API lets callers query status by request ID to infer existence.
- No raw tokens, full HTTP bodies, or verbose messages enter events.
- Read access and retention are tightly restricted.
- Audit volume is rate-limited so attackers cannot trigger unbounded log-flooding costs.

### 5.2. Authentication Logs Differ from Revocation Events

**Client authentication failures** belong in security/authentication logs; **revocation authorization denials** need correlation for investigations. Never log either as "revoke success" and never treat failed authentication as a token state change.

## 6. Standardized Event Model for Revoke Actions

Define an **audit taxonomy** so teams do not invent ambiguous log strings:

| Event Type (Example) | When Recorded | Meaning |
| --- | --- | --- |
| `REVOCATION_REQUESTED` | Valid minimum request received on identified channel | Attempt occurred; authorization unconfirmed |
| `REVOCATION_REJECTED` | Authentication/authorization/policy denied | No intentional target state change |
| `REVOCATION_ACCEPTED` | Actor authorized and action approved | Valid decision; **not necessarily committed yet** |
| `REVOCATION_COMMITTED` | Token/grant state transition committed | AS internal source of truth changed |
| `REVOCATION_NO_CHANGE` | Processed, yet target already inactive/unfound per policy | No new state created; undisclosed to client |
| `REVOCATION_FAILED` | Internal error before/during state transition | Must never report committed if uncertain |
| `REVOCATION_INVALIDATION_QUEUED` | Invalidation event written/outboxed | **Does not prove** RSs applied it |
| `REVOCATION_INVALIDATION_DELIVERED` | Subscriber/gateway received message | Delivery ≠ enforcement |
| `REVOCATION_ENFORCEMENT_CONFIRMED` | Evidence from specific RS checks | RS/route stops accepting target per contract |
| `REVOCATION_MANUAL_OVERRIDE` | Admin intervenes via approved process | Carries separate approval, actor, scope, and reason |

These event names are an **illustrative internal taxonomy**, not RFC 7009-standardized codes. Not every workflow needs every event; ensure **legally and security-significant milestones** are logged consistently.

### 6.1. Never End Auditing at "HTTP 200"

```text
HTTP 200:
    endpoint contract outcome

REVOCATION_COMMITTED:
    AS state transitioned and persisted

REVOCATION_ENFORCEMENT_CONFIRMED:
    evidence that a specified RS/route denied the credential
```

These are three distinct forms of evidence. Emit `REVOCATION_ENFORCEMENT_CONFIRMED` only when real observations/probes/acknowledgements meet defined criteria.

### 6.2. Versioned Event Schemas

Audits form a long-lived data contract. Include `schema_version`, `event_type`, and validation for:

- Required vs. optional fields.
- Timestamp, ID, and enum types.
- Rules for handling unknown fields/versions.
- Non-contradictory outcomes (e.g., never `COMMITTED` with `persisted=false`).
- Deterministic serialization if hash chains/signatures are applied.

When evolving schemas, ensure legacy consumers do not **silently drop new revocation events**.

## 7. Fields That Belong in an Audit Record

Model event for revoking a refresh-token family:

```json
{
  "schema_version": "1.0",
  "event_id": "evt-8f1b",
  "event_type": "REVOCATION_COMMITTED",
  "occurred_at": "2026-11-23T02:46:03.123Z",
  "recorded_at": "2026-11-23T02:46:03.140Z",
  "request_id": "req-7d0c",
  "correlation_id": "corr-device-unlink-91",
  "actor": {
    "kind": "end_user",
    "subject_ref": "u-ref-42",
    "authenticated_via": "verified_application_session"
  },
  "target": {
    "kind": "refresh_token_family",
    "family_ref": "fam-ref-39",
    "subject_ref": "u-ref-42",
    "client_id": "mobile-client",
    "tenant_ref": "tenant-a"
  },
  "action": "revoke",
  "reason_code": "DEVICE_LOST",
  "authorization_policy_version": "revocation-policy-v5",
  "decision": "allow",
  "state_change": "ACTIVE_TO_REVOKED",
  "affected_reference_count": 3,
  "propagation_status": "NOT_YET_CONFIRMED",
  "initiator_channel": "user_self_service"
}
```

IDs are **internal non-redeemable references**; affected counts are illustrative. If any real `token_id` could serve as a credential or expose PII, map it to a protected reference/alias.

### 7.1. Field Reference Table

| Group | Suggested Fields | Rationale |
| --- | --- | --- |
| Event identity | `event_id`, `schema_version`, `event_type` | Deduplication and schema parsing |
| Timeline | `occurred_at`, `recorded_at`, optional `committed_at` | Separates occurrence time from recording time |
| Request trace | `request_id`, `correlation_id` | Links HTTP, policy decision, state mutation, and outbox |
| Actor | `kind`, verified `subject_ref`/`client_id`, auth method | Establishes which person or workload acted |
| Target | Token/grant/family reference, token class, client, tenant | Captures impact scope without raw tokens |
| Reason | `reason_code` (enum), optional sanitized case ID | Distinguishes user logout vs. incident |
| Authorization | `decision`, policy version, optional approval ref | Proves action was permitted |
| Effect | `state_change`, affected classes/counts | Separates "accepted" from "committed" |
| Propagation | Version/outbox event ID, downstream status | Tracks RS enforcement where supported |
| Security context | Risk level, verified channel, optional trusted network class | Aids risk investigation while minimizing PII |

### 7.2. Strictly Prohibited in Audit Logs

- **Access tokens**, **refresh tokens**, authorization codes, device codes, DPoP private keys, client secrets.
- Full `Authorization` headers, Basic credentials, form-body `token=...`, cookies/session IDs.
- Passwords, OTPs, recovery codes, raw ID tokens, or private signing keys.
- Unneeded raw personal data, such as full email/address/profile blobs.
- Unredacted raw HTTP request/response bodies kept "for debugging" when carrying secrets.

A sound audit trail **preserves evidence**, not reusable credentials.

## 8. Identifying Targets Safely: Opaque Tokens, JWTs, Refresh Families

Different token kinds expose different metadata:

- **Opaque access tokens:** AS holds internal token/grant records; RSs cannot decode them.
- **JWT access tokens:** may contain `jti` and claims, yet `jti` is neither automatically a revocation key nor proof of inactivity.
- **Refresh tokens:** may be stored hashed, tied to a grant/session and **rotation family**.

**Never use raw tokens as audit primary keys.**

### 8.1. Prefer Stable Internal References

The AS can assign:

```text
token_record_ref     = "tokref-..."
grant_ref            = "grant-..."
refresh_family_ref   = "family-..."
device_session_ref   = "device-..."
```

These are random IDs or references carrying zero resource-access power. Investigators resolve details only via authorized admin consoles/APIs. Audit stores never need to decrypt or reconstruct raw tokens.

### 8.2. When Only the Raw Token Is Available at Ingestion

To correlate revocation attempts without logging raw tokens, compute:

```text
token_fingerprint =
    HMAC-SHA256(audit_fingerprint_key, issuer_namespace || token_bytes)
```

This is a **design pattern**, not an RFC 7009-mandated algorithm. Use a dedicated secret for HMAC with issuer domain separation; guard the key in a secret manager/HSM. Avoid storing plain SHA-256 over low-entropy tokens or guessable designs.

**Never feed fingerprints into public analytics**: even though unusable as bearer tokens, they correlate credential activity across events.

### 8.3. `jti` Is Not Replay-Prevention Magic

A JWT's `jti` is an issuer-assigned identifier; it does not prove revocation status and **does not automatically expire a token**. Using `jti` in denylists/audits requires verifying issuer and signature/profile first, guarding against collisions/namespace clashes, and managing lifetimes.

### 8.4. Grouping by Grant/Family

When revoking a **refresh-token family**, audits can record the **family reference** and affected scope instead of stuffing thousands of raw tokens into one event. If policy demands per-record transition proof, write **child events** or restricted detail tables linked via `correlation_id`.

## 9. Actor Authorization: Who May Request Revocation?

An authenticated user session **does not grant permission to revoke someone else's tokens**. Access checks must rely on **verified actor identity** and **target ownership/tenant**.

### 9.1. User Self-Service Revocation

Example session management request:

```http
POST /account/sessions/device-17/revoke HTTP/1.1
Host: shop.example.com
Cookie: <secure-application-session>
X-CSRF-Token: <session-bound-csrf-token>
Content-Type: application/json

{"reason":"LOST_DEVICE"}
```

This is an **illustrative application endpoint**, **not an RFC 7009 endpoint**. Backend steps:

1. Authenticate session and verify CSRF per design.
2. Look up device/session 17 and verify **it belongs to the current user/tenant**.
3. Create an internal request or call the AS under trusted authorization.
4. Emit **decision + state-change events** with exact actor and target.
5. Return appropriate UX without leaking tokens or refresh family identifiers.

Never let a client pass `user_id=other-user` and treat that as authorization to revoke.

### 9.2. Admin Revocation May Demand Elevated Privileges

An admin revoking another user's session requires RBAC/ABAC, tenant ownership, and standardized reasons. High-impact actions (revoking all tokens of a tenant) should consider **step-up authentication, dual approval, or break-glass workflows** per org policy.

Audits must record the **approval reference** and exact individual actor—never a generic `actor=admin`. Admin consoles must also enforce **separate permissions to read audit logs**.

### 9.3. Security Automation

A detector spots refresh-token reuse and triggers revocation. Audit:

```text
actor.kind          = security_automation
actor.service_id    = risk-engine-prod
reason_code         = REFRESH_TOKEN_REUSE_DETECTED
policy_version      = risk-revoke-v4
incident_ref        = restricted-incident-id
human_approved      = false / true / not_required
```

Never fake `actor=end_user` simply because the grant belongs to a user. **Affected subject** and **executing actor** are two distinct entities.

## 10. Access Tokens and Refresh Tokens: Revocation Scope Must Be Explicit

| Revocation Target | Direct Consequence | Possible Cascading Impact? | What Audit Must Show |
| --- | --- | --- | --- |
| **Refresh token** | That RT cannot request new tokens | AS may revoke related access tokens per policy | RT reference/family, AS cascade policy, affected token classes |
| **Access token** | That token is marked revoked/inactive by AS if supported | AS may revoke related refresh tokens per policy | AT reference, access TTL, linked grant action |
| **Grant/consent** | No new tokens issued under canceled grant | May revoke multiple tokens/sessions | Grant ref, subject/client/resource/scopes, affected counts |
| **Device session** | Unlinks device session per policy | May kill RT family and related ATs | Device ref, actor/owner, enforced scope |
| **Client credential** | Client cannot authenticate for new tokens with that credential | Does not expire already-issued ATs | Credential reference, client ID, separate disable/revoke action |

### 10.1. RFC 7009 Does Not Mean All Related Tokens Die Immediately

RFC 7009 supports token revocation and permits handling linked tokens per target type and AS policy. **Never write "all tokens revoked" in audits if only one refresh token was revoked without AS cascade support.** Record exact token/target classes, family/grant, and committed state transitions.

### 10.2. Refresh-Token Rotation and Families

When AS uses refresh-token rotation:

```text
RT-1 (used) -> RT-2 (used) -> RT-3 (active)
                |
           reuse of RT-1 detected
                |
           revoke family per AS policy
```

Audits must capture:

- Family reference, token reuse attempt, detector/actor type.
- Detection timestamp, reason, policy version.
- Pre/post family state, current valid RT invalidated per policy.
- Whether related ATs were revoked or left to expire.
- User notifications/incident response actions if any.

**Never store plaintext RT-1/RT-2/RT-3** in events. Those labels merely illustrate rotation lineage.

## 11. Distinguishing AS State, Offline JWTs, and Opaque Introspection

Revocation happens at the AS, yet **RSs are where access tokens are redeemed**. Audits must capture whether old tokens can still be accepted by APIs.

| Token Type / Check | AS Post-Revoke | When Will RS Know? | What Can Be Audited |
| --- | --- | --- | --- |
| Opaque AT, per-request introspection | `active=false` per state policy | Next introspection once AS/replicas sync | AS commit time, introspection state, sampled RS denials |
| Opaque AT, cached introspection | AS inactive | When `active=true` cache expires or is invalidated | Max cache TTL, event delivery, observed RS denials |
| Offline-verified JWT AT | AS may update denylist/state | Only if RS uses state/denylist lookup, else at `exp` | JWT expiry, denylist version, route coverage |
| JWT AT with per-request check | AS state changes | When RS queries fresh state source | State check latency, cache/invalidation |
| DPoP/mTLS-bound AT | AS state changes | RS still checks proof/binding per request | Proof failures logged distinctly from revocation decisions |

**A validly signed JWT cannot have its signature "erased" post-issuance.** Rotating signing keys to revoke one token breaks **many other tokens** and creates outages; it is not an ordinary per-token revocation method. Use TTLs, `jti` denylists, introspection/state lookups, or AS/RS integration as required.

### 11.1. Never Log Claims from Unverified JWTs as Proof

If audits need `client_id`, `sub`, `jti`, or `aud` of a JWT access token, the AS can read them from its **internal token record**. When only a JWT arrives at an entrypoint, verify signature, issuer, token type, audience, and claims per profile before treating them as reliable.

**Never Base64URL-decode a payload and record `actor=user-42` in audits** merely because JSON says `sub=user-42`. Payloads can be forged by attackers or issued for another purpose.

### 11.2. Resources Have "Revocation Latency Budgets"

Examples:

| Resource | Illustrative Business Target | Evidence Requirement |
| --- | --- | --- |
| Public catalog read | Tolerates brief revocation lag per policy | Cache TTL, `exp`, and periodic probes |
| Orders view | Must stop access within committed window | AS state + RS denials post-window |
| Refund approval | May require per-transaction state/step-up checks | Decision audits and transaction-time checks |
| Account privilege edit | Needs fast invalidation of old sessions/rights | Entitlement policy version, session/grant invalidation |

Concrete targets must be defined by the organization; **RFC 7009 alone gives no automatic "instant revoke."**

## 12. Introspection Caching: One Revoke Event Does Not Close Every Door

Suppose an RS introspected an opaque token at T0:

```text
T0  RS: active=true; cache valid for 60 seconds
T1  AS: token revoked (commit succeeded)
T2  RS: receives request, cache active=true still valid
T3  RS: eventually expires/invalidates cached result
T4  RS: asks AS again, active=false
```

Without invalidation events, the RS can **keep trusting cached `active=true` from T1 nearly to T3**. Hence AS audits log:

```text
REVOCATION_COMMITTED:
    committed_at = T1
    effect_scope = AS_TOKEN_STATE
    propagation_guarantee = NONE_OR_CONFIGURED
```

Never auto-emit:

```text
REVOCATION_ENFORCEMENT_CONFIRMED at T1  # Lacks evidence
```

### 12.1. Multi-Component Latency Budgets

A design estimate:

```text
possible_effective_delay
  ≈ AS_state_replication_delay
  + RS_introspection_cache_staleness
  + invalidation_delivery_or_polling_delay
  + in_flight_request_window
```

Do not sum terms mechanically if some overlap in parallel; this is an **analytical model**. Validate with probes/revocation tests in authorized environments.

### 12.2. Auditing Invalidation Across Layers

When gateways and backends maintain **multi-tier caches**, a `CACHE_INVALIDATED_BY_GATEWAY` event does not prove backend local caches were flushed. When SLAs require it, track:

- List of expected consumers/RS groups.
- Event versions or revocation epochs.
- Identity-bound idempotent processing ACKs.
- Observed denial timestamps at critical points.
- Alerts when ACKs go overdue.

**An ACK proves a component received/processed the event per contract**, not that every in-flight request stopped.

## 13. Logout, Unlink, Disable Client, and Revoke Are Not One Word

A user might click "Log out" in an SPA, clearing local caches without calling AS revocation. An admin might disable a client, blocking new issuance while already-issued access tokens stay valid until expiry. A "log out all devices" action can span multiple grants/refresh-token families.

| UX / Action | Possible Actual Change | What Audit Should Record |
| --- | --- | --- |
| Browser local logout | Clears application session/cookie | `APPLICATION_SESSION_ENDED`; separate AS revoke if executed |
| Revoke one refresh token | Invalidates RT or family per policy | Token/family target, actual cascade |
| "Log out this device" | Unlinks device + revokes related credentials | Device/session ref, user ownership, AS state |
| "Log out everywhere" | Revokes multiple grants/session families | Bulk operation ID, counts, failures/partial results |
| Admin disables OAuth client | Blocks client auth/new issuance | `CLIENT_DISABLED`; linked access-token impact checked |
| User permission downgrade | Updates entitlement/policy | Policy version + affected sessions/tokens if any |
| Password change | May invalidate sessions/RTs per policy | Do not assume all ATs were revoked |
| OIDC end-session | Logout at OP/RP per profile | Never conflate with RFC 7009 revoking all API tokens |

### 13.1. Do Not Rebrand "Canceled UI" as "Server Revoked"

If a client merely clears the refresh token from localStorage/Keychain, an attacker holding an old copy **can keep using it** until the AS marks it revoked/expired. A `LOCAL_CREDENTIAL_REMOVED` audit event must never be labeled `REVOCATION_COMMITTED`.

### 13.2. Application Sessions and OAuth Grants Are Related Yet Distinct Lifecycles

A BFF maintains an application session cookie alongside server-side access/refresh tokens. Logout requires:

1. Ending the cookie/session.
2. Removing tokens from the server-side session store.
3. Revoking RTs/ATs/grants if AS supports and policy demands.
4. Auditing each action by type and target.
5. Explaining how TTLs/caching affect previously issued tokens.

**An HTTP 200 from a logout endpoint does not automatically prove every RS blocked bearer tokens.**

## 14. Idempotency: Multiple Revoke Requests, One State Outcome

Reasons revocation gets retried:

- Network timeout after AS committed.
- Double-clicking "Log out device" in UI.
- Gateway retrying POST after dropped response.
- Security automation re-emitting an event.
- User clicking revoke concurrently on two devices.

Under RFC 7009, the same token can be submitted multiple times; endpoints should still **never reveal whether the token existed or was already revoked**. Audits, however, must separate:

- **Multiple attempts**: several HTTP requests arrived.
- **One state transition**: token/grant moved from active → revoked logically once.
- **Multiple response deliveries**: HTTP 200 returned on multiple calls.
- **At-least-once event delivery**: consumers may receive the same audit/outbox event multiple times.

### 14.1. Request IDs, Idempotency Keys, and Event IDs

```text
request_id       = unique per HTTP attempt
operation_id     = stable per business revoke command (if supplied/trusted)
event_id         = unique per emitted audit event
target_ref       = stable internal token/grant/family reference
correlation_id   = shared across command, state mutation, outbox, RS notices
```

Never use `request_id` as the deduplication key to "revoke once," because request IDs change across retries. When using `Idempotency-Key` on private admin endpoints, **scope by actor/tenant/action/target and expiry**, check input binding, and stop attackers from reusing others' keys.

### 14.2. Auditing Retries Without Flooding Fake Commit Events

Example:

```text
req-01  REVOCATION_REQUESTED
req-01  REVOCATION_COMMITTED  event_id=evt-11

req-02  REVOCATION_REQUESTED  (same token, retried)
req-02  REVOCATION_NO_CHANGE  (already revoked)
```

Never record two equivalent `REVOCATION_COMMITTED` events for the same transition if state did not change. Optionally include `retry_of_operation_id` when trustworthy for investigations.

## 15. Race Conditions and Audit Ordering

Notable races:

1. **Revoke vs. refresh:** token refresh executes near-simultaneously with family revocation.
2. **Revoke vs. API request:** RS accepts access token just before/after propagation.
3. **Concurrent revokes:** two admins/processes revoke the same grant simultaneously.
4. **Revoke vs. issue:** AS mints a new access token from a grant being canceled.
5. **Retry vs. lost HTTP response:** AS commits yet caller thinks it failed.

### 15.1. Linearization Point

The AS must enforce a **consistent state-transition point** in the token/grant store. Once authenticated and authorized, revoke/refresh races must serialize via:

- Appropriate transaction isolation/row locks.
- Optimistic concurrency control (CAS/versioning).
- Generation/epoch numbers for refresh-token families.
- Idempotent state machines.
- Outbox writes inside the committing transaction.

A `COMMITTED` audit event should include the **state version/transaction reference** proving it corresponds to a real committed transition.

### 15.2. Which Timestamps to Record?

In distributed systems:

- `received_at` when AS receives request.
- `decision_at` when policy evaluation finishes.
- `committed_at` when state mutation commits.
- `recorded_at` when event is durably saved.
- `published_at` when outbox publishes.
- `consumed_at`/`applied_at` observed by consumers.

Never rely solely on wall clocks across separate machines for strict ordering; **event versions/sequences, correlation, and source identifiers** resolve clock skew/delays. Synchronized UTC clocks remain essential for monitoring.

## 16. Transactional Outbox: Keeping Audits Coupled to State Transitions

Anti-pattern:

```text
UPDATE refresh_token SET revoked = true;
COMMIT;
publishAuditEvent(...);     # If process crashes here, audit is lost
```

Opposite anti-pattern:

```text
publishAuditEvent("REVOKED");
UPDATE token_state ...;     # If DB fails, audit claims revoked while state stayed unchanged
```

The **transactional outbox pattern** persists the state mutation and an **event/outbox record** inside the same local transaction, preventing "revoked without durable audit" or "audit emitted without state change."

```mermaid
sequenceDiagram
    participant API as Revocation handler
    participant DB as Token state DB
    participant OUT as Outbox table
    participant PUB as Outbox publisher
    participant AUD as Protected audit store
    participant RS as RS invalidation consumer
    API->>API: Client/actor auth + target policy
    API->>DB: Begin transaction
    API->>DB: Check/mark token or family revoked
    API->>OUT: Insert audit/outbox record, same transaction
    API->>DB: Commit transaction
    API-->>API: Local state commit confirmed
    PUB->>OUT: Read unpublished records
    PUB->>AUD: Publish audit event with event_id
    AUD-->>PUB: ACK durable ingestion
    PUB->>OUT: Mark published (idempotent)
    PUB->>RS: Optional revocation invalidation event
    RS-->>PUB: ACK processed (when contract defines it)
```

Here the outbox shares the **same database/transactional boundary** as the state mutation; across multiple stores, use saga/eventual consistency designs recording **per-target outcomes**. Never assume multiple calls in one method are automatically atomic.

### 16.1. When the Outbox Publisher Fails

- **State committed:** token/grant stays revoked in the source of truth.
- **Outbox event pending:** retries cause zero duplicate state mutations.
- **Consumers may see duplicates:** use `event_id`/versions to dedupe.
- **Audit sink lagging:** maintain backlog metrics, alerts, retention, and recovery plans.
- **Never report "propagated"** without proof.

### 16.2. Should Revocation Succeed If the Audit Sink Is Unreachable?

This is a **security/availability policy decision**. With a durable local outbox, systems can accept **committing state and publishing events later**. If a system cannot durably persist any evidence while mutating state, compliance rules may break; define explicit **fail-closed for audit** or approved emergency fallbacks.

Avoid "staying safe" by **refusing to revoke a compromised credential** merely because an external log aggregator is down, unless policy explicitly requires it. A durable local outbox usually satisfies both goals.

### 16.3. Event Deduplication

Ensure:

```text
event_id: stable across retry of same outbox record
state_version: monotonic where supported
consumer_dedupe_key: (producer_id, event_id)
consumer_effect: idempotent
```

Never use raw tokens as dedupe keys on buses.

## 17. Java-Style Pseudocode: Revocation + Audit in One Transaction

Classes and APIs below are **hypothetical**, illustrating sequencing/security invariants rather than runnable Java SE or Spring code.

```java
// PSEUDOCODE: tokenStore, auditOutbox, policyEngine are hypothetical abstractions.
final class RevocationService {
    private final TokenStore tokenStore;
    private final AuditOutbox auditOutbox;
    private final RevocationPolicy policyEngine;
    private final EventIdGenerator eventIds;

    @Transactional
    InternalRevokeResult revoke(
            VerifiedActor actor,
            RevocationCommand command,
            RequestContext context
    ) {
        // NEVER trust self-declared actorId/tenantId from request.
        policyEngine.requireAuthenticatedActor(actor);

        // Look up via protected token reference/digest; never log raw token.
        TokenRecord target = tokenStore.findForUpdateByProtectedLookup(
            command.protectedTokenLookup()
        );

        // For unknown tokens, RFC 7009 response still does not
        // disclose existence. Never let invalid actors bypass auth.
        if (target == null) {
            auditOutbox.add(RevokeAudit.noChange(
                eventIds.next(), context.requestId(),
                actor.safeReference(), "UNKNOWN_OR_INACTIVE"
            ));
            return InternalRevokeResult.noChange();
        }

        if (!policyEngine.canRevoke(actor, target, context)) {
            auditOutbox.add(RevokeAudit.rejected(
                eventIds.next(), context.requestId(),
                actor.safeReference(), "NOT_AUTHORIZED_FOR_TARGET"
            ));
            // RFC 7009 adapter returns a response hiding another
            // OAuth client's target. Admin APIs follow their own contract.
            return InternalRevokeResult.noChangeForPrivacy();
        }

        if (target.isAlreadyInactive()) {
            auditOutbox.add(RevokeAudit.noChange(
                eventIds.next(), context.requestId(),
                actor.safeReference(), target.safeReference()
            ));
            return InternalRevokeResult.noChange();
        }

        // Depending on AS policy, may also revoke grant/refresh family.
        RevocationEffect effect = tokenStore.transitionToRevoked(
            target, command.reasonCode(), policyEngine.cascadePolicy()
        );

        // WRITE IN SAME TRANSACTION; do not publish remotely directly here.
        auditOutbox.add(RevokeAudit.committed(
            eventIds.next(),
            context.correlationId(),
            actor.safeReference(),
            effect.targetReferencesOnly(),
            command.reasonCode(),
            policyEngine.version(),
            effect.stateVersion(),
            effect.affectedCounts()
        ));
        return InternalRevokeResult.committed(effect.safeSummary());
    }
}
```

**Important note:** in real systems, **authorization must run in proper sequence with available facts**. The sample illustrates lookup/ownership checks and handling another client's token **without disclosing existence in RFC 7009 responses**, while protected internal audits record the rejection. For **admin/private APIs** returning 403 per contract, handlers separate internal outcomes inside a trust boundary rather than blindly applying RFC 7009 masking. Non-existent inputs must never bypass auth or reveal ownership; rate limiting and timing-difference mitigation should also be evaluated.

### 17.1. How Does the RFC 7009 Adapter Return Its Response?

```java
// PSEUDOCODE: separating HTTP contract from internal auditing.
HttpResponse revokeHttp(RevocationHttpRequest request) {
    VerifiedClient client = oauthClientAuthenticator.authenticate(request);
    requireSupportedMethodAndForm(request);
    requireTokenPresentWithValidSyntax(request);

    // Internal result never contains raw tokens in responses/logs.
    InternalRevokeResult result = revocationService.revoke(
        client.asVerifiedActor(),
        toCommandWithoutRawLoggableToken(request),
        RequestContext.current()
    );

    // RFC 7009: success or unknown/inactive token share HTTP 200.
    // Policy/auth/request errors return corresponding OAuth responses.
    return HttpResponse.okWithoutTokenDetails();
}
```

In real frameworks, **another client's token** must never inadvertently produce an RFC 7009 response distinguishable from a non-existent token and act as a target-existence oracle. ASs must apply consistent **policy + response normalization**; admin endpoints carry their own authorization/error contracts and cannot self-escalate. See the test cases below.

### 17.2. Event Publishing Pseudocode

```java
final class AuditOutboxPublisher {
    void publishBatch() {
        for (OutboxRecord row : repository.claimPendingWithLease(100)) {
            try {
                auditSink.publish(
                    row.eventId(), row.serializedSafeAuditPayload()
                );
                // Consumer must be idempotent; ACK can be lost.
                repository.markPublished(row.eventId());
            } catch (TemporaryPublishFailure error) {
                repository.scheduleRetryWithBackoff(row.eventId());
            }
        }
    }
}
```

**Never pass raw protected tokens into `serializedSafeAuditPayload()`.** Encryption on an event bus does not waive data minimization.

### 17.3. Auditing Denials

No state transition occurs on unauthorized requests, yet **security audit attempts** must still exist. They can be recorded before/outside mutation transactions via a **durable security event channel** with explicit failure policies and rate limits. Never emit `COMMITTED` for denials or failures prior to DB commit.

## 18. Audit Integrity, Tamper Resistance, and Access Controls

An audit log kept solely "for records" that app admins can freely edit or delete is weak evidence. Strong designs layer controls:

| Layer | Control | Limitations to Understand |
| --- | --- | --- |
| **Append-only/WORM** | Prevents modifying/deleting written events | Does not stop a producer from submitting false events initially |
| **RBAC/ABAC** | Controls read, export, admin, and deletion by role | Privileged admins remain an insider risk |
| **Encryption at rest/in transit** | Protects data during storage/transmission | Does not prevent key holders from altering events |
| **HMAC/signatures/hash chains** | Detects tampering with event contents/sequence | Requires key management, checkpoints/rotation, and trusted anchors |
| **Clock synchronization** | Shrinks time drift across systems | Sequences/versions still needed for out-of-order handling |
| **Retention/archival** | Supports investigations/compliance | Over-retention increases privacy exposure |
| **Audit-of-audit** | Records who read/exported/changed audit policy | Prevent readers from erasing their own access trails |

### 18.1. Tamper-Evident Is Not Absolutely Tamper-Proof

Hash chaining can work as:

```text
event_hash[n] =
    HMAC(audit_integrity_key,
         canonical_event[n] || event_hash[n-1])
```

This is an **illustrative example**. Integrity also requires:

- Canonical serialization; avoid unstable JSON field ordering.
- Protecting integrity keys and rotation procedures.
- Storing checkpoints/signatures externally to detect whole-chain rewrites.
- Verification, alerting, and recovery procedures upon mismatches.
- Separating administrative control over token stores and audit storage wherever feasible.

Never confuse `event_hash` with bearer-token fingerprints: different purposes and keys.

### 18.2. Who Can Query Revocation Audits?

An audit endpoint `GET /audit/revocations` should enforce:

- Valid security/admin role, tenant scoping, and access purpose.
- Field-level redaction of user IDs, IPs, and client IDs by role.
- Time ranges, pagination, rate limits, and export controls.
- Auditing of **reading/exporting the audit log** itself.
- No lookup parameters accepting raw access or refresh tokens.

Audit endpoints must avoid becoming a **token existence oracle** for unauthorized users or clients.

### 18.3. Do Not Use Operational Logs as Sole Evidence

Access logs rotate/purge easily, lack stable schemas, redact inconsistently, and rarely record state transitions. Operational logs aid debugging, while **domain audit events** must originate at the business point where decisions and commits happen.

## 19. Data Minimization, Retention, and Privacy

Revocation audits link users, devices, IPs, accounts, and security reasons. Ask **which fields are genuinely necessary** to prove actions, aid investigations, and satisfy retention policies.

### 19.1. Preferred Fields

- Internal subject/tenant references instead of full emails/names/addresses.
- Client IDs within allowed scope, never client secrets.
- Device/session references rather than raw device fingerprints when unnecessary.
- Standardized reason codes rather than free-text ticket copies loaded with PII.
- Correlation/event IDs, policy versions, and outcomes.

### 19.2. IP Addresses and User-Agent Only When Purposeful

IPs or User-Agents sometimes help forensic abuse investigations. Still:

- They can qualify as personal data.
- Headers like `X-Forwarded-For` are spoofable without trusted proxies.
- Retention should align with concrete purpose and obligations.
- They may belong in a **restricted security log** rather than every general audit event.

Never blindly keep "all request headers forever" just in case.

### 19.3. Retention and Deletion

No universal retention period is mandated by OAuth/RFC 7009. Organizations decide per applicable law, policy, and investigative needs:

- How long are audit records kept?
- Which events fall under incident/legal holds?
- How is PII minimized in archives/backups?
- Who may purge expired data, and are deletions audited?
- How is integrity verified after export/archival?

**Preserving an audit trail never justifies holding sensitive data indefinitely.**

## 20. Multi-Region, Eventual Consistency, and Propagation Evidence

A multi-region AS can exhibit replication lag:

```text
Region A: revoke committed at T0
Region B: token store replica updated at T0 + delta1
Gateway C: cached active=true expires at T0 + delta2
RS D: offline JWT remains accepted until exp/policy
```

For auditing:

1. Distinguish **producer region** and event/transaction version.
2. Record **AS commit at source of truth**.
3. Track replication/invalidation across participating components.
4. Prevent late events from overwriting newer state with older state.
5. Measure end-to-end revocation latency along **live request paths**.

### 20.1. Delayed Audit Ingestion Does Not Mean Delayed Revocation

If commit occurred at T0 while the event uploaded at T0+30s, preserve:

```text
occurred_at / committed_at = T0
recorded_at / published_at = T0 + 30s
```

Never overwrite `committed_at` with broker-receipt time. Equally, never blindly trust producer-supplied timestamps without trusted clocks, event signatures/IDs, and commit-metadata cross-checks.

### 20.2. Bulk Revocation Needs Per-Target Outcomes

For "revoke all sessions":

- Operations may queue and run in batches.
- Some families succeed while others fail/retry.
- "Job accepted" must never be logged as `ALL_SESSIONS_REVOKED`.
- Audit parent `operation_id` plus child target outcomes/counts.
- Emit completion events once criteria pass, plus partial failure/retry events.

At large scale, audits need not pack hundreds of thousands of child rows into one payload; store linked details in protected tables.

## 21. Metrics, Alerts, and Dashboards for Revoke Audits

Measure **observable states**, not merely HTTP 200 counts.

| Metric / Event Counter | Meaning | Risk Signal |
| --- | --- | --- |
| `revocation_requests_total` | Requests arriving at revoke actions | Spikes from bots, incidents, or login/logout loops |
| `revocation_authorization_denied_total` | Insufficient actor/client permissions | Cross-tenant probing, broken policies |
| `revocation_committed_total` | Successful AS state transitions | Surges after breaches/forced logouts |
| `revocation_no_change_total` | Processed without changing state | Repeated retries, token guessing; hide individual tokens |
| `revocation_internal_error_total` | Errors before/during commit | Revocations failing to take effect |
| `revocation_outbox_pending_age_seconds` | Age of unpublished events | Audit or invalidation events stalled |
| `audit_ingestion_failure_total` | Audit sink errors | Missing/backed-up audit evidence |
| `revocation_invalidation_lag_seconds` | Event emit → RS processing lag | Stale caches, event bus outages |
| `revocation_effective_latency_seconds` | Measured AS commit → RS deny lag | Revocation budget violations |
| `revoke_without_audit_record_total` | State transitions missing outbox/evidence | **Critical integrity incident** |
| `refresh_token_reuse_detected_total` | Rotation reuse/risk events | Token theft or client races |
| `audit_integrity_check_failures_total` | HMAC/signature/hash-chain mismatch | Tampering, corruption, or key issues |
| `audit_export_total` | Evidence export counts | Insider/privacy risks |

### 21.1. Never Put Token Fingerprints in Metric Labels

High-cardinality labels like raw tokens, refresh-family IDs, emails, or request IDs overload metric systems and leak data. Stick to approved dimensions: **trusted issuer, action kind, resource class, risk class, normalized reason, outcome**.

Per-event details belong in **ACL-protected audit storage**, not public dashboards.

### 21.2. Context-Aware Alerts

- Unusual surge of `REJECTED` from the same **verified client/account/actor**.
- Access tokens still accepted by RSs past the revocation latency budget.
- Outbox backlog exceeding SLA or missing consumer ACKs in critical regions.
- Multi-tenant bulk revocations by an admin who rarely runs them.
- Multiple audit integrity mismatches or unexpected retention edits.
- Successful refreshes from a revoked family violating policy.

**Alerts alone do not prove an attack**: load tests, maintenance, or clock skew happen; correlate event IDs and state.

## 22. Incident Response: Using Audits to Investigate Stolen Tokens

Reference runbook:

1. **Identify trigger:** user reported lost device, security detector spotted refresh reuse, or urgent admin request.
2. **Verify actor and permission scope:** was the revoker authorized for that target/tenant?
3. **Identify affected grants/families:** use protected references, never pulling raw tokens from logs.
4. **Check `REVOCATION_COMMITTED`:** which targets did the AS commit, and when?
5. **Check outbox/invalidation:** did critical resource servers/gateways receive state updates?
6. **Check RS enforcement:** are tokens still accepted via safe probes or RS decision logs, and on which endpoints?
7. **Cut off re-issuance paths:** client credentials, refresh families, issuer sessions, and policies per threat model.
8. **Collect controlled evidence:** export audit chains/incident metadata under ACLs and retention rules.
9. **Remediate:** add denylists/TTLs/propagation, fix caches, rotate keys if needed—without indiscriminately revoking all users.
10. **Post-incident review:** measure detection → AS commit → RS denial; fix dropped/missing events.

### 22.1. Do Not "Rotate Signing Keys" for One Bearer-Token Leak

A single leaked bearer access token **differs** from a leaked private signing key. Rotating global signing keys for one leaked access token disrupts millions of tokens and API instances. Match the response to the compromise class, target scope, and existing revoke/denylist/TTL controls.

### 22.2. Providing Evidence to Customers

A tenant/customer-facing audit report should include only:

- Actions executed in UTC timestamps.
- Confirmation level: AS commit vs. verified RS enforcement.
- Targets described at **device/session/client** level with zero secrets.
- Known delays/limits, corrective actions, and support references.

**Never ship raw audit payloads** containing others' identifiers, token fingerprints, or over-privileged forensic internals.

## 23. Case Study 1 — RFC 7009 Returns 200 for a Non-Existent Token

**Context:** A web client sends `POST /revoke` with a random refresh token string that doesn't exist in the AS. The AS returns 200 per RFC 7009. Operations logs `TOKEN_REVOKED_SUCCESSFULLY` for every 200 response.

**Bug:** Dashboards report thousands of successful token revocations when zero state transitions occurred. Attackers distort metrics and security teams miscount invalidated tokens.

**Sound design:**

1. Public responses follow RFC 7009 semantics without disclosing existence.
2. Internal audits log **request received** and accurate outcomes like `NO_CHANGE` where policy permits internal visibility.
3. Emit `COMMITTED` only when a real target state transition committed.
4. Rate-limit inputs and cap retention on unknown-token attempts.
5. Expose no public lookup API on `NO_CHANGE` by request ID that could infer existence.

**Lesson:** **Protocol responses and state-mutation evidence are two separate things.**

## 24. Case Study 2 — Refresh-Token Family Reuse Triggers Cascading Revocation

**Context:** A mobile app uses refresh-token rotation. An old refresh token is reused from another network; the AS flags suspected theft and revokes the family per policy.

**Common mistake:** Audits log only `revoke access_token` without family ID, reason, detector, or linked tokens. Support cannot explain why the user was forced to re-login.

**Sound design:**

- `actor.kind=security_automation`, never attributing the action to the user.
- `reason_code=REFRESH_REUSE_DETECTED`, detector/policy version, and restricted incident reference.
- Family ID/reference, old/current state, affected token classes/counts.
- AS commit time, outbox publication, AS/RS propagation where applicable.
- Log rejected post-revocation refresh attempts safely without exposing tokens.

**Lesson:** **Audits must capture cascade scope and decision origin**, not just an isolated token.

## 25. Case Study 3 — AS Revoked, Yet Cached `active=true` Keeps Serving API Access

**Context:** A security admin revokes an opaque access token at T0. The gateway introspection cache uses a 10-minute TTL without invalidation events. At T0+5 minutes, the thief still reads the API.

**Bug:** Incident report claims "revocation finished at T0; all subsequent access was invalid" without inspecting RS logs and cache policies.

**Sound design:**

1. Audit `REVOCATION_COMMITTED` at T0.
2. Identify gateway TTL/invalidation windows; record expected propagation.
3. Verify events/ACKs if invalidation mechanisms exist.
4. Run valid probes or analyze RS decision events to determine `T_effective`.
5. Record `REVOCATION_ENFORCEMENT_CONFIRMED` **only with evidence**.
6. Shrink TTLs or add lookups/denylists for strict-SLA endpoints.

**Lesson:** **AS revocation success does not equal immediate enforcement across all RSs.**

## 26. Case Study 4 — Tenant A Admin Tries Revoking Tenant B's Session

**Context:** An admin for tenant A has "manage organization sessions" rights, yet submits a device ID belonging to a user in tenant B.

**Risk:** If the backend trusts `tenantId=A` in JSON and looks up globally by device ID without ownership checks, admin A can kill other users' sessions.

**Sound design:**

- Resolve admin and tenant membership from verified auth context.
- Look up targets strictly within **tenant-authorized scope**, never global IDs alone.
- Deny when unauthorized; audit `REJECTED` with real actor and reason.
- Never disclose tenant B's subject to admin A in responses.
- Add IDOR/BOLA tests for admin revocation endpoints.

**Lesson:** Revocation is a **privileged action**, not "any admin can revoke any target."

## 27. Case Study 5 — Revocation Commits, Yet the Audit Event Is Lost

**Context:** AS commits `revoked=true` in the DB and then calls an audit service over HTTP. The audit service temporarily returns 503. The AS still returns 200 to the client, leaving zero durable proof of when revocation happened.

**Risk:** During investigations, trusted timestamps and correlation are missing; security teams cannot tell unrevoked tokens apart from dropped audits.

**Sound design:**

1. Write state transitions and **outbox audit events in the same transaction**.
2. Publisher retries with backoff, stable event IDs, and idempotent consumers.
3. Alert on backlog/unpublished age; protect outbox rows from premature eviction.
4. Audit sinks ingest events and store receipts per contract.
5. Reconcile state transitions against outbox records periodically.

**Lesson:** Auditing must be guaranteed **at the mutation point**, never left to post-commit best-effort HTTP calls.

## 28. Case Study 6 — Concurrent Revoke and Refresh Skew Counts

**Context:** A refresh-token family sees two nearly simultaneous requests: the device requests a new RT while an admin orders revoking all sessions.

**Bug:** Revocation reads the family as `active` and stalls; refresh mints a new token; revocation marks only the old token inactive without blocking the newly minted one. Yet the audit logs `ALL_SESSIONS_REVOKED`.

**Sound design:**

- Versioned family/grant state and concurrency control.
- Both refresh issuance and revocation check generation/current family state under consistent isolation.
- `COMMITTED` audits record state version and affected counts.
- On partial failures during bulk revokes, emit `PARTIAL` or child outcomes instead of faking total success.
- Test concurrency with barriers/fault injection.

**Lesson:** Accurate auditing demands a **consistent state machine**, not merely logging more text.

## 29. Case Study 7 — User Logs Out Locally Without Revoking the Grant

**Context:** An SPA clears access tokens from memory on "Log out," yet refresh tokens in another session or stolen bearer tokens remain valid at the AS.

**Bug:** Frontend fires an analytics event `TOKEN_REVOKED` after simply clearing local storage. Support tells customers "tokens can no longer be used" without proof.

**Sound design:**

1. Separate `SESSION_CLEARED_LOCALLY` from `REVOCATION_REQUESTED` and `REVOCATION_COMMITTED`.
2. When policy requires, server calls AS RT/grant revocation and logs exact outcome.
3. Track RS enforcement/TTLs when needed.
4. UX accurately states that ending an app session and revoking token access have separate lifecycles.

**Lesson:** **Never rename local cleanup to revocation.**

## 30. Case Study 8 — Audit Pipeline Leaks Refresh Tokens

**Context:** Middleware logs entire HTTP bodies of `POST /revoke` into centralized logs: `token=<refresh-token>`. Many staff can view security dashboards, and an attacker gains log access.

**Risk:** Even for just-revoked tokens, logs can capture **valid tokens from other requests** or client credentials, triggering credential-theft incidents. The security audit becomes the leak vector.

**Sound design:**

- Redact `token`, `Authorization`, and cookies **before entering the logging pipeline**.
- Use protected target references or HMAC fingerprints when correlation is genuinely needed.
- Restrict log read/export permissions, rotation/retention, and audit-of-audit.
- On secret exposure, scope impact, revoke/rotate affected credentials, and handle backups per policy.
- Add automated tests asserting zero raw tokens appear on HTTP 200/400/500 paths.

**Lesson:** **Audit evidence never needs to contain a reusable bearer credential.**

## 31. Anti-Patterns to Avoid

| Anti-Pattern | Harm | Right Approach |
| --- | --- | --- |
| Logging `revoke success` just from HTTP 200 | Miscounts actual revocations | Separate protocol response from state transition |
| Returning 404 for unknown tokens on RFC 7009 endpoint | Token existence oracle | Per RFC 7009, 200 success for unknown/invalid tokens |
| Logging full `token=...` in access logs | Refresh/access token theft | Redact pre-logging; use protected target refs |
| Logging Basic headers / client secrets | Confidential client compromise | Never log `Authorization`/cookies/secrets |
| Taking actor ID from user-submitted JSON | Spoofed audit actor | Verified session/client/service identity |
| Tenant A admin revoking tenant B target | Cross-tenant denial of service | Tenant-scoped authorization |
| Logging `all_tokens_revoked` when only RT canceled | Misleading cascade reporting | Record actual affected token classes/states |
| Offline JWT RSs ignored after AS revokes | Tokens stay accepted | RS state/denylist/TTL strategy and audit coverage |
| Assuming `active=false` on one RS means all RSs deny | False propagation guarantee | Per-RS/path evidence per contract |
| Forgetting introspection cache TTL | Higher revoke latency than reported | Bound TTL/invalidate and measure SLA |
| Best-effort HTTP audit post-DB commit | Drops trail when audit sink is down | Transactional outbox / durable evidence |
| Publishing `COMMITTED` before DB commit | Event lies when transaction rolls back | Commit-coupled audit/outbox |
| Fresh event ID per publisher retry | Consumers double-count mutations | Stable event ID, idempotent consumers |
| Retried request emits fresh commit event despite revoked state | Double counting | Separate attempts vs. no-change vs. transitions |
| Collapsing bulk actions into one `success` | Masks partial failures | Parent/child outcomes, operation IDs |
| Equating local session deletion with AS revocation | Stolen tokens keep working | Distinct logout vs. AS-revoke event types |
| Reuse events lacking family reference | Cannot scope incident | Family/grant ref, reason, policy version |
| Audits lacking correlation IDs | Cannot stitch request/DB/RS timelines | Request, operation, event, outbox IDs |
| Relying on single-host wall clocks for strict order | Skewed timelines on drift | Commit version/sequence + UTC timestamps |
| Keeping audits only on app stdout | Unreliable integrity/retention | Protected durable audit store |
| Letting operators edit/delete audits like business rows | Tampering risk | Append-only/WORM, RBAC, audit-of-audit |
| Trusting hash chains as unforgeable | Key holders can rewrite chains | Key management, external checkpoints, verification |
| Retaining IPs, emails, User-Agents forever | Privacy/compliance risk | Data minimization + purpose-bound retention |
| Putting token fingerprints into metric labels | Correlation leaks / cardinality DoS | Aggregated labels; details in protected audits |
| Masking revoke errors behind HTTP 200 | False operational state | Distinguish valid unknown tokens from internal errors |
| Skipping approvals/step-up on bulk admin revokes | Misuse/insider risk | Scoped authz, approvals, and alerts |
| Skipping audits on audit reads/exports | Insider exfiltration unseen | Audit-of-audit and field filtering |

## 32. 52-Case Test Matrix

Divided across **protocol**, **authorization**, **state/audit consistency**, **propagation**, **privacy/integrity**, and **operations**. Expected outcomes represent design requirements; HTTP details on private admin endpoints may differ from RFC 7009 and must be documented.

| # | Scenario | Expected Result |
| --- | --- | --- |
| 1 | RFC 7009 revokes valid token for owning client | HTTP 200; AS commits transition if active; accurate audit |
| 2 | RFC 7009 revokes random non-existent token | HTTP 200, existence hidden; internal no-change/attempt per policy |
| 3 | Revoke already-revoked token | HTTP 200 per contract; no duplicate state commit counted |
| 4 | Request missing `token` | Appropriate OAuth request error; audit validation failure |
| 5 | Wrong/unsupported `token_type_hint` | AS processes per RFC/provider; never authorizes from hint |
| 6 | Wrong confidential client authentication | Does not revoke; auth rejection safely audited |
| 7 | Public client spoofs another client's ID | AS client/token binding denies without disclosing target |
| 8 | Caller tries revoking another OAuth client's token | Blocks unauthorized mutation; creates no oracle |
| 9 | User revokes own device/session | Authorized, scoped to target; verified actor audited |
| 10 | User A submits User B's session ID | Denied; rejection audited; response hides B's session |
| 11 | Tenant A admin revokes tenant B session | Cross-tenant denied; policy reason recorded |
| 12 | Low-privilege admin calls bulk revoke | Denied or demands approval/step-up per policy |
| 13 | Valid security automation revokes family | Actor logged as authenticated service, not spoofed user |
| 14 | Request declares `actor=admin` in JSON | Cannot override verified actor |
| 15 | Cookie-based self-service revoke lacks CSRF token | CSRF controls block per design |
| 16 | Rate-limit/abuse throttle on token probing | No state mutations; security auditing rate-controlled |
| 17 | Active refresh-token family revoked | Grant/family state and affected counts committed/audited |
| 18 | Revoking RT does not revoke AT per AS policy | Audit **never** claims AT revoked without that effect |
| 19 | Access token revoked while linked RT stays active per policy | Audit separates token classes accurately |
| 20 | Client credential disabled while old AT unexpired | Credential disablement not mislogged as AT revoked |
| 21 | Two concurrent revokes on same token | Single state transition/commit; attempts traceable |
| 22 | Revoke races grant refresh | Transaction/epoch policy issues no out-of-state tokens |
| 23 | Bulk session revoke across 100 targets, 3 fail | Parent operation = partial; child outcomes/counts accurate |
| 24 | HTTP 200 response lost post-AS commit | Retry causes no duplicate commit; event ID/source of truth intact |
| 25 | DB transaction rolls back after audit prep | Zero durable `COMMITTED` records for uncommitted changes |
| 26 | AS state committed, external audit sink 503 | Durable outbox preserves event for retry |
| 27 | Publisher retries same event after lost ACK | Stable event ID; idempotent consumer |
| 28 | Event bus delivers messages out of order | Consumers check state version/order and never undo revoke |
| 29 | Outbox backlog breaches SLA | Monitoring/alerts fire; records never silently dropped |
| 30 | Extended audit sink outage | Emergency/recovery policy clear; never fakes audit delivery |
| 31 | Audit event lacks correlation/target ref | Schema validation/QA blocks it |
| 32 | Event timestamps skew across NTP jump | Commit sequence/`recorded_at` anchor ordering |
| 33 | Opaque AT revoked at AS; RS introspects fresh | RS sees inactive and denies per contract |
| 34 | Cached introspection `active=true` within TTL | Audit tracks stale window within budget |
| 35 | Cache invalidation event lost at one RS | TTL fallback/alerts keep lag bounded |
| 36 | Gateway receives event while backend local cache stays active | Never logs global enforcement confirmed |
| 37 | Offline JWT still valid post-AS state revoke | Audit reflects `exp`/denylist limits honestly |
| 38 | JWT uses `jti` with no denylist | Audit never treats `jti` alone as replay prevention |
| 39 | RS receives ID token as OAuth AT post-revoke | Resource-server profile validation rejects |
| 40 | Stolen DPoP-bound token lacks proof | RS rejects independently of AS revocation |
| 41 | mTLS-bound AT with mismatched certificate | RS rejects; proof denial audited with accurate reason |
| 42 | RT reuse detected | Family revoke/audit reason/detector/affected refs accurate |
| 43 | Audit event contains raw `token` | Redaction/security test fails and blocks publish |
| 44 | Audit event contains `Authorization` or cookie | Redaction fails; zero credentials stored |
| 45 | HMAC target fingerprint tested across issuers | Namespacing/domain separation verified |
| 46 | Unauthorized actor reads another tenant's audits | Denied; audit-of-audit records attempt |
| 47 | Admin exports bulk audits | Approvals/ACLs/redaction/export-audit enforced |
| 48 | Stored audit event tampered post-write | Integrity checks/hash-chain/checkpoints catch it |
| 49 | Audit storage drops an event mid-sequence | Checkpoint/sequence gap alerts fire |
| 50 | Metrics contain raw tokens/fingerprints/PII | Telemetry tests detect and block |
| 51 | Tenant/session policy changes between request and revoke | Decision uses consistent state/policy version |
| 52 | Security incident requires revocation report | Timeline actor→commit→propagation produced with stated limits |

### 32.1. Multi-Layer Integration Testing

**Unit tests** cover target references, verified actors, reason enums, schema validation, idempotency, and outcome mappings. **Integration tests** exercise a real AS in a test sandbox: client authentication, RFC 7009 responses, token-store transactions, and audit outboxes. **Concurrency/fault injection** tests revoke vs. refresh, DB rollbacks, lost HTTP responses, audit sink outages, and event replays. **E2E security tests** validate RSs with opaque introspection/offline JWTs/caches, refresh family reuse, wrong audiences, and tenants. **Audit security tests** check redaction, RBAC, retention, and tamper detection.

Never run token guessing, mass revocation, or outage experiments against unauthorized third-party production ASs. Use **test identities/tokens** in isolated environments to protect real users.

### 32.2. Strong Assertions to Put in Tests

Never assert only HTTP 200:

```text
assert revocation_http_contract_is_correct
assert actor_was_authenticated_and_authorized
assert source_of_truth_state_transition_was_correct
assert durable_audit_event_exists_for_state_transition
assert event_contains_no_redeemable_token_secret
assert retries_do_not_create_duplicate_state_mutations
assert target_family_effect_matches_policy
assert RS_enforcement_matches_documented_revocation_window
```

**Each assertion guards a distinct boundary.** A "POST revoke returned 200" test verifies only a tiny slice.

## 33. Production Checklist for Auditing Revoke Actions

1. **Outcomes cleanly separated?** Request received, rejected, accepted, committed, no-change, failed, and propagated never conflated?
2. **RFC 7009 followed?** POST, form token, TLS, client auth/binding, 200 for invalid tokens, and OAuth errors per profile?
3. **No token existence leaks?** Public responses, timings, and audit lookup permissions prevent caller oracles?
4. **Actor verified?** End user, client, admin, and automation identities come from trusted auth, never self-declared JSON?
5. **Target ownership/tenant checked?** Zero IDOR/BOLA on self-service or admin revocations?
6. **Reason/authorization policies versioned?** Sensitive actions enforce approvals/step-up/break-glass per policy?
7. **Zero secrets in audits?** Raw ATs/RTs, client secrets, cookies, and authorization headers kept out of logs/events?
8. **Safe target references?** Internal IDs/HMAC fingerprints with issuer namespacing, completely non-redeemable?
9. **Token classes separated?** ATs, RTs, grants, refresh families, device sessions, and client credentials kept distinct?
10. **Cascades logged accurately?** Never claim linked ATs/RTs revoked when only one token changed?
11. **State mutations bound to durable audits?** Transactional outbox or equivalent, never best-effort post-commit only?
12. **Idempotency complete?** Retries/double-clicks/concurrent requests create no duplicate commits or bogus states?
13. **Event IDs, operation IDs, correlation IDs present?** Full cross-service timelines reconstructible?
14. **Commit vs. event timestamps separated?** Never mistake broker publish time for revocation commit time?
15. **Event consumers idempotent/ordered?** Out-of-order events cannot restore stale active state?
16. **Outbox backlogs monitored?** Publish/ingest failures have alerts and recovery runbooks?
17. **RS enforcement evaluated?** Opaque introspection, offline JWTs, caches, denylists, and `exp` have clear policies?
18. **Revocation latency measured?** Budgets, probes, AS replication, and cache invalidations tuned to resource risk?
19. **Propagation never marked confirmed without evidence?** Delivery ACKs separated from actual RS denials?
20. **Audit integrity protected?** Append-only/WORM, access controls, immutable checkpoints, and key lifecycles?
21. **Audit access audited?** Reading, exporting, and retention edits trigger audit-of-audit?
22. **Data minimization/retention defined?** IPs/UAs/PII kept only when necessary; archived/purged per policy and law?
23. **Bulk revokes record partial outcomes?** Parent/child events, retries, affected counts, and failures tracked accurately?
24. **Incident runbooks ready?** Traceable from request to AS commit and RS denial without raw bearer tokens?
25. **Negative tests complete?** Unknown tokens, foreign clients, cross-tenant, CSRF, duplicates, lost ACKs, AS outages, audit sink outages, stale caches, and secret redaction?

## 34. Frequently Asked Questions

**Q1. RFC 7009 returned 200—does that prove the token existed and was revoked?**  
**No.** By design for endpoint privacy, 200 is also returned for invalid tokens. Confirming AS state transitions requires **trusted internal evidence** and proper lookup rights, not guessing from HTTP status.

**Q2. If a token never existed, should we still audit?**  
A **restricted attempt/no-change event** helps detect probing/abuse, without emitting fake `REVOCATION_COMMITTED` events or disclosing target status in public responses.

**Q3. Why not log raw refresh tokens to simplify investigations?**  
Because valid refresh tokens can mint new access tokens. A breached audit store would turn into a compromise source. Use protected **internal references/HMAC fingerprints**.

**Q4. Does revoking a refresh token invalidate all access tokens immediately?**  
**Cannot be assumed.** Depends on AS/token profile, cascade policy, AT type, RS state checks, and caching. Audits must record actual enforced scope and effective lag.

**Q5. Once a revocation audit event publishes, are tokens unusable across every API?**  
No. Publishing is **event delivery**, not RS enforcement. Offline JWTs or introspection caches may still accept tokens per expiry/invalidation/denylist policy.

**Q6. Why is a transactional outbox necessary?**  
So **state mutations and publishable evidence** commit together durably, preventing crashes between DB commit and audit service calls from dropping events. Consumers still must handle retries/duplicates.

**Q7. Should denied revocation requests be audited?**  
Yes, appropriately bounded, because unauthorized attempts signal CSRF, IDOR, brute force, or credential compromise. Cap **detail disclosure and volume** without exposing others' targets.

**Q8. Does user logout count as revocation?**  
Only when the system **actually invokes AS revocation or mutates grant/token state**. Clearing cookies/local caches proves only local session cleanup and requires a separate event type.

**Q9. Can audit events include IP addresses?**  
Yes when justified for security/forensics per policy, bearing in mind IPs can be personal data and proxy headers can be spoofed. Apply minimization, ACLs, and bounded retention.

**Q10. Do hash chains guarantee audits can never be forged?**  
Not absolutely. They **detect tampering** given trusted keys, external checkpoints, and verification checks. An attacker controlling producer, keys, and checkpoints can forge a chain—use separation of duties and independent anchors.

**Q11. Should admins view token identifiers across every tenant?**  
No. Audit access is sensitive and must be **scoped by tenant/purpose, field-filtered, and logged via audit-of-audit**. Never let business admins browse all users' forensic data by default.

**Q12. When the audit service is down, should we refuse to revoke dangerous tokens?**  
Balance per risk/compliance policy. A **durable local outbox** lets revocations commit while publishing later without losing evidence. If no durable evidence can be saved at all, follow a pre-approved failure policy rather than silently faking audit success.

## 35. Conclusion: An Accurate Audit Trail Beats One "Revoke Success" Line

```mermaid
flowchart TD
    A[Revoke request from client/user/admin/automation] --> I[Verified actor/client identity]
    I --> P{Authorization/tenant/policy?}
    P -->|Deny| D[Audit REJECTED, no mutation]
    P -->|Allow| ST[Token/grant state machine]
    ST --> C{Active target, transition needed?}
    C -->|No| NC[Audit NO_CHANGE, privacy-preserving protocol response]
    C -->|Yes| TX[Commit revoke + durable outbox in same transaction]
    TX --> AU[Protected audit ingestion]
    TX --> EVT[Optional cache/RS invalidation]
    EVT --> EN[Per-RS enforcement evidence]
    AU --> Q[Integrity checks, retention, RBAC, audit-of-audit]
    EN --> Q
```

**Auditing revoke actions** must accurately answer **who acted, on which target, why, under what authority, which state actually changed, and how far token usability ceased**. Under RFC 7009, HTTP 200 **is neither** proof the token existed nor proof the whole system revoked instantaneously. Audit trails must separate **attempt → authorization → AS commit → propagation → RS enforcement**, carrying **event IDs/correlation, safe target references, reason codes, policy versions, and state-transition evidence**.

In implementation, use **transactional outboxes/idempotency**, guard against revoke-vs-refresh races, protect audit stores with ACLs/integrity/retention, keep raw access/refresh tokens out of logs, and enforce actor tenant permissions. With opaque introspection caching or offline JWTs, **explicitly record and measure revocation latency** rather than claiming absolute instant success. A trustworthy revocation audit report is not the one with the most log lines—it is the one **verifiable, unexaggerated in impact, and introducing zero new leaks**.

## References

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, token/token-type hints, HTTPS, client authentication, 200 responses, and privacy semantics.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, client authentication, access/refresh token lifecycles, grants, and scopes.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` metadata, protected resource authorization, introspection caching, and token status.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh-token rotation/reuse, bearer token theft, sender-constrained tokens, and OAuth security models.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access token usage and disclosure protection.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `aud`, `jti`, `exp`, NumericDate.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): issuer/audience/type/algorithm validation, cross-JWT confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token JWT profile/`typ`, subject/client identity, and resource server validation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens, DPoP proof validation, and replay controls.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS certificate binding and client authentication.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, OIDC Relying Parties, and authentication events; separating logout/identity from OAuth revocation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): security-event logging, data to exclude, integrity/availability, and log access controls.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session termination, logout, and session security controls.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): token management, threat modeling, and refresh token protection.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): enforcing target/tenant ownership in APIs.
