# Coordinating Centralized State Checks With Self-Contained JWTs

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Token Lifecycle  
> **Scope:** Combining local JWT verification with centralized revocation/session state at the protocol and system-architecture level; independent of Java, Spring, or any specific framework.

JWTs are often called self-contained tokens because resource servers can read claims and verify signatures with a public key without calling the authorization server on every request. This lowers network dependency and lets multiple APIs verify independently. However, a signed token may still need to be invalidated before **exp**: a user logs out, an account is locked, a refresh token is reused, permissions are revoked, or a signing key is compromised.

If every API checks only signatures and lifetimes, revoked tokens stay accepted until expiration. Conversely, if every request calls a centralized state service, the system becomes tightly coupled to that service's availability, latency, and consistency.

The common solution is a **hybrid model**: resource servers locally verify signatures, issuer, audience, token type, lifetimes, and baseline permissions, then query centralized state to the degree required by risk. Centralized state can represent an individual token, session, grant, account, or permission version. The contract must clearly define the authoritative source of truth, maximum revocation latency, caching, and behavior when the state service is unavailable.

## 1. Self-Contained JWTs and the Limits of Offline Verification

### 1.1. What Can Offline Verification Check?

For a JWS JWT, a resource server can locally verify:

- Token structure and input size limits.
- Key selection from a trusted source bound to the issuer.
- Signature verification using an allowlisted algorithm.
- **iss**, **aud**, token type/profile, and mandatory claims.
- **exp**, **nbf**, **iat**, lifetime, and timing bounds.
- Scopes/permissions embedded in the token against configured policy.

These checks require no per-token state lookups when relying strictly on signed claims and local configuration.

### 1.2. What Cannot Be Known From Signatures Alone?

A valid signature proves the payload was signed with the matching key and unmodified since signing, assuming the key remains uncompromised. It does not tell you whether:

- The user just logged out or an admin revoked the session.
- The refresh token or grant was revoked after the access token was issued.
- The account was just locked or flagged for risk.
- Access permissions just changed.
- A one-time token was already spent in another request.
- A transaction was canceled or already finalized.
- A specific token was added to a denylist.

These events happen **after issuance** and cannot mutate the signed payload. To react before **exp**, the resource server must receive updated state from an authoritative source.

### 1.3. Self-Contained Does Not Mean Purely Stateless

A system can still use self-contained JWTs while additionally looking up:

- A **jti**-based denylist.
- Session or grant status.
- Account status.
- Permission or credential versions.
- Introspection results.

The JWT remains self-contained for routing and identity/claim verification; centralized state supplies time-varying status. Once these lookups exist, authorization is no longer purely stateless, but achieves faster revocation.

## 2. Types of State That Can Be Checked Centrally

Avoid dumping everything into one generic denylist table. First identify which entity is being invalidated and the intended blast radius.

| State Entity | Common Lookup Key | Revocation Scope | Example |
|---|---|---|---|
| Specific token | **iss + jti** or normalized token identifier | Single token | One leaked access token |
| Session | **sid** or server-side session ID | All tokens tied to that session | User logs out one device |
| Grant/authorization | Grant ID or refresh-token family ID | Tokens derived from one authorization grant | User revokes an app's access |
| Account/subject | **iss + sub** or internal principal ID | Multiple sessions/tokens of one account | Account locked |
| Credential version | Subject ID + credential/authentication version | Tokens issued prior to current version | Password change or global logout |
| Permission version | Subject/client/tenant + policy version | Tokens carrying stale permissions | Role or tenant membership change |
| Transaction/workflow | Transaction ID or request ID | Single business action | Spent password-reset or approval token |

Fields like **sid**, grant ID, credential version, or authorization version are typically private claims or server-linked attributes; not every JWT includes them. Contracts must define names, types, issuers, requirements, and validation rules when used.

### 2.1. Specific Token Revocation via `jti`

The **jti** claim is the JWT ID. If the issuer mints unique **jti** values per issuer and verifiers check status by **iss + jti**, the system can block a single token without disrupting the user's other tokens.

Example state record:

~~~json
{
  "issuer": "https://id.example.com",
  "jti": "access-7f19a2",
  "status": "revoked",
  "reason": "suspected_token_theft",
  "revoked_at": "2026-11-16T12:00:00Z",
  "expires_at": "2026-11-16T12:10:00Z"
}
~~~

This is an illustrative state record, not a JWT claim or RFC schema. Never store raw bearer tokens when only a verified identifier is needed for lookup.

If a token lacks **jti**, or the issuer fails to guarantee uniqueness, you cannot rely on an uncontracted random string for precise revocation. Add `jti` to the profile or revoke by session/grant instead.

### 2.2. Session-Based Revocation

An access token can include a **sid** claim or custom session reference. Verifiers query session status to confirm the session remains active.

Appropriate when:

- A user logs out one device.
- An admin terminates a specific session.
- Session hijacking is suspected.
- All access tokens issued under one session must be revoked together.

When a user has multiple devices, session-based revocation avoids logging out all devices unnecessarily. Conversely, global account logout can revoke all sessions or bump credential version per policy.

### 2.3. Grant or Refresh-Token Family Revocation

A refresh token represents authority to keep requesting access tokens. When a grant is revoked or refresh-token reuse is detected, the authorization server must stop issuing new tokens for that grant/family.

However, previously issued access tokens may remain valid if resource servers only verify offline. To block them immediately, you must:

- Tie access tokens to grant/session IDs and check status; or
- Individually revoke issued access tokens; or
- Use authoritative introspection/central status; or
- Keep access token lifetimes short enough to bound the risk window.

Never assume revoking a refresh token automatically invalidates all previously issued access tokens.

### 2.4. Subject, Account, or Version-Based Revocation

To invalidate a user's tokens en masse, maintain a credential version or token version on the server. Tokens carry the version active at issuance; verifiers compare it against the current version.

Example custom claim:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "credential_version": 12,
  "exp": 1794800600
}
~~~

If user-42's current version increments to 13, tokens carrying version 12 are rejected. This is an application pattern, not a standard registered claim. Clearly define when versions increment, blast radius, caching, and missing-state handling.

## 3. Patterns for Combining JWTs With Centralized State

### 3.1. Fully Offline Verification

Resource servers verify signatures and claims directly from the token without per-request state lookups.

Benefits:

- Low latency and minimal network dependency.
- Resource servers keep operating when the authorization server is temporarily unreachable.
- Easy horizontal scaling of verifiers.

Limitations:

- Revoked tokens may continue to be accepted until **exp**.
- Account/permission updates do not propagate to already issued tokens.
- Shrinking the exposure window requires short lifetimes or supplemental blocking mechanisms.

Suited for short-lived tokens, lower-risk endpoints, or systems accepting a defined revocation delay.

### 3.2. Per-Request Introspection

Resource servers call the authorization server or an introspection service to check whether a token is still active. RFC 7662 defines OAuth 2.0 Token Introspection; responses include an **active** boolean and optional metadata depending on the authorization server.

Benefits:

- Authorization server enforces updated state before token expiration.
- Resource servers do not need to maintain full grant/session state locally.
- One centralized decision point ensures consistent policy across multiple APIs.

Limitations:

- Adds a network round-trip and latency per request.
- Makes the introspection service a critical dependency.
- Requires authenticating resource servers, protecting the endpoint, controlling load, and handling errors.
- During introspection outages, fail-open/fail-closed behavior directly impacts availability.

Not every JWT requires introspection. It is an architectural choice balancing revocation immediacy against operational overhead.

### 3.3. Offline JWT + `jti` Denylist

Verifiers validate signatures/claims locally, then check whether **iss + jti** appears on a revocation list.

Benefits:

- Stores only revoked tokens rather than state for every active token.
- Can block individual tokens precisely.
- Supports local caches and invalidation events.

Limitations:

- Requires unique `jti` values and explicit namespacing.
- Denylist updates must propagate rapidly to all verifiers.
- Every request may incur a lookup or cache hit.
- If an attacker forges tokens using a leaked signing key, a denylist of known `jti` values will not catch newly minted forged tokens; key identities or issuers must be blocked per incident policy.

### 3.4. Offline JWT + Session/Grant/Version Lookup

Verifiers validate signatures then query session, grant, subject status, or version state. This fits cases where a single change invalidates many tokens simultaneously.

Examples:

- Single-device logout: mark session ID revoked.
- Account lock: mark subject inactive or increment credential version.
- Client de-authorization: mark grant revoked.
- Tenant privilege change: increment authorization version for the tenant/principal.

The downside is that status lookups can become hot spots requiring caching, partitioning, event propagation, and consistency policies.

### 3.5. Risk-Tiered Hybrid Model

Not every endpoint needs identical state lookups:

| Request Group | Baseline Verification | Supplemental State |
|---|---|---|
| Routine data reads | Signature, issuer, audience, `exp`, scope | Short status cache or offline allowed if risk policy permits |
| Critical data mutations | Full JWT verification | Fresh session/grant/revocation check |
| Payments or sensitive actions | JWT and resource authorization | Live status, transaction state, and step-up if required |
| One-time reset/verification tokens | Profile and lifetime checks | Mandatory consumed/unconsumed atomic state check |
| Post-lockout or account-compromise tokens | JWT verification | High-priority denylist/key block/subject status |

Classifications must be documented in the contract and applied consistently. Never skip signature/issuer/audience checks on "low-risk" endpoints.

## 4. Hybrid Verification Pipeline

A typical pipeline:

~~~mermaid
flowchart TD
    A[Request with JWT] --> B[Select contract for endpoint]
    B --> C[Bounded parse and signature verification]
    C --> D{Signature, issuer, audience, type, and time valid?}
    D -->|No| X[Reject]
    D -->|Yes| E[Read verified jti, sid, grant, or version]
    E --> F{Contract requires central status?}
    F -->|No| J[Check scope and resource permissions]
    F -->|Yes| G[Query introspection or status store]
    G --> H{Active and unrevoked?}
    H -->|No| X
    H -->|Yes| J
    J --> K{Authorized?}
    K -->|No| X
    K -->|Yes| L[Accept request]
~~~

Exact step ordering may be optimized for cost, but unverified claims must never authorize access or drive arbitrary status-store lookups. Only after cryptographic verification and trusted contract selection may `issuer`, `jti`, `sid`, or `grant_id` serve as lookup keys.

### 4.1. Pseudocode

~~~text
authorizeRequest(endpoint, jwt, request):
    contract = trustedContracts.forEndpoint(endpoint)
    reject if contract does not exist

    claims = verifyJwtCompletely(jwt, contract)
    reject if signature, iss, aud, type, claims, or time are invalid

    if contract.statusPolicy.requiresCentralCheck:
        status = statusService.lookup(
            issuer = verified claims.iss,
            tokenId = verified claims.jti,
            sessionId = verified claims.sid,
            grantId = verified claims.grant_id,
            subject = verified claims.sub
        )
        reject if status is not active per policy

    reject if scope or resource permissions are insufficient
    ACCEPT
~~~

Fields **sid** and **grant_id** are passed only if defined by the contract. Avoid sending unneeded identifiers on every lookup; pass only necessary keys to minimize personal data exposure and load.

## 5. Status Store and Token State Design

### 5.1. Minimal Data Model

A status record might contain:

| Field | Meaning |
|---|---|
| `issuer_id` | Normalized issuer identifier per trust configuration |
| `token_id` / `jti` | JWT ID when revoking per token |
| `session_id` | Associated session if applicable |
| `grant_id` | Grant or refresh-token family if applicable |
| `subject_id` | Associated principal, namespaced by issuer |
| `status` | `active`, `revoked`, `expired`, or `consumed` per model |
| `reason` | Internal reason code |
| `created_at` | Record creation time |
| `revoked_at` | Revocation timestamp |
| `expires_at` | Timestamp when record may be purged |
| `version` | Record or state version |

One table does not need every field. Separating token status, session, grant, and subject tables by access pattern can be more efficient. Never store raw JWTs or secrets when minimal identifiers and metadata suffice.

### 5.2. States and State Transitions

A simple model:

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Revoked: logout / admin revoke / compromise
    Active --> Consumed: one-time token used
    Active --> Expired: exp reached
    Revoked --> [*]
    Consumed --> [*]
    Expired --> [*]
~~~

Not every token needs an explicit **active** record stored. In a denylist model, only revoked/consumed entries are persisted; absent records allow processing to continue if other checks pass. In an allowlist/session-store model, tokens/sessions require an explicit active record to be accepted. The two models behave differently when data is missing or the state store disconnects.

### 5.3. Denylist vs. Allowlist

| Model | Decision Rule | Benefits | Risks / Costs |
|---|---|---|---|
| Denylist | Proceed if no revoked record exists and other checks pass | Few records when revocations are rare | Disconnection may miss recent revokes; needs deny-event sync |
| Allowlist | Accept only if an active token/session record exists | Explicit state; easy invalidation | Must persist state for every token/session; store dependency |
| Version check | Compare token version against current version | Efficient bulk revocation | Subject/session lookup; requires version and cache management |
| Introspection | Authorization server returns active status | Centralized policy | Adds dependency and latency |

Pick based on revocation rate, token volume, latency budgets, offline tolerance, and state storage capacity. Never assume a denylist is always lighter; under high revocation volumes or strict fail-closed demands, allowlists or versioning may fit better.

### 5.4. TTL and Data Cleanup

`jti` denylist records only need to survive until tokens are guaranteed unacceptable. Base TTL on:

- Verified **exp**.
- Contract-allowed leeway / clock skew.
- Synchronization lag across verifiers.
- Maximum cache duration.
- Investigative retention requirements if applicable.

Never purge records right at `exp` if verifiers still honor post-`exp` leeway. Conversely, avoid retaining state indefinitely without a clear legal or operational purpose.

## 6. Caching and Consistency

### 6.1. Why Cache?

Querying centralized state on every request can generate high load and latency. Local or distributed caches help:

- Reduce introspection/status-service calls.
- Lower resource-server latency.
- Reduce load on the state datastore.
- Maintain availability across brief network blips per policy.

However, caching opens a window where verifiers may not yet see fresh revocation events.

### 6.2. Bounding Valid Active Cache TTL

Active-status cache entries must never outlive the tightest relevant constraint:

\[
TTL_{active} \leq \min(
TTL_{policy},
exp-now,
revocation\_latency\_budget
)
\]

This is a design model. If session/grant/version checks also apply, TTL must stay within their maximum allowed staleness. For high-sensitivity tokens, skip active caching altogether or use a very short TTL.

For example, if the contract caps revocation latency at 15 seconds, caching `active` for 60 seconds violates the objective even if the token has 10 minutes left. Set cache TTL so detection, event delivery, and invalidation combined stay inside the 15-second budget.

### 6.3. Caching Revoked Status

Revoked/consumed states can safely be cached longer because those transitions are typically monotonic: a revoked token does not revert to active on its own. Still:

- Bound TTL and retain until token expiration plus leeway.
- Prevent stale updates from overwriting newer revoked state.
- Guard against race conditions across concurrent nodes.
- For one-time tokens, ensure consumption is atomic so only one request succeeds.

### 6.4. Proactive Invalidation

Rather than waiting for TTL expiration, the status service can broadcast events to verifiers/caches:

~~~mermaid
flowchart LR
    A[Logout / revoke / account disable] --> B[Central status store]
    B --> C[Publish revocation event]
    C --> D[API Gateway]
    C --> E[Orders API]
    C --> F[Inventory API]
    D --> G[Invalidate active cache]
    E --> H[Invalidate active cache]
    F --> I[Invalidate active cache]
~~~

Events should carry minimal identifiers like `issuer + jti`, session ID, grant ID, or subject/version—never raw JWTs. Consumers must handle idempotency, retries, and duplicate events.

### 6.5. Eventual Consistency and Revocation Budgets

Across multi-region deployments, events can arrive late or be temporarily dropped. Contracts should specify:

- Target time from revocation until every verifier blocks the token.
- Retry, dead-letter, and event-replay mechanisms.
- Consumer lag detection.
- Periodic reconciliation between caches and the authoritative store.
- Behavior when the event stream or status store disconnects.

If "instant revocation" is mandated, define precisely what "instant" means. In distributed systems, express it via a measurable time budget and verification conditions rather than vague wording.

## 7. Introspection and Status Endpoints

### 7.1. Introspection per RFC 7662

RFC 7662 defines an endpoint where resource servers query an authorization server for token status. Responses carry an **active** field and optionally scope, client, subject, audience, issuer, and timestamps depending on the authorization server.

Resource servers must:

- Authenticate to the introspection endpoint via the configured mechanism.
- Transmit tokens over secure channels; never put tokens in URLs.
- Query only trusted authorization server endpoints.
- Verify responses originate from that endpoint and interpret **active** per profile.
- Never treat an omitted **active** field as active.
- Never log raw tokens or unnecessarily sensitive response fields.

### 7.2. Introspecting JWTs Does Not Skip Other Steps

If a system pairs JWT access tokens with introspection, the authorization server can serve as the centralized status authority. Resource servers must still enforce contractual issuer, audience, token type, and trust rules for the introspection response. Depending on architecture/profile, resource servers may validate signatures locally first or rely on authenticated introspection responses; document the choice clearly.

Never blend both models ambiguously—for instance, treating local signature validity as enough while ignoring `active=false` from introspection. If introspection returns **active=false**, the token must be rejected per contract.

### 7.3. Protecting Status Endpoints

Introspection/status endpoints are sensitive infrastructure:

- Permit calls only from authorized resource servers.
- Enforce TLS and strong client authentication.
- Enforce rate limits, request size bounds, and processing timeouts.
- Prevent the endpoint from acting as an oracle exposing account info to arbitrary callers.
- Avoid returning excessive principal data if verifiers only need active/inactive.
- Monitor errors, latency, request volume, and anomalous access patterns.

## 8. Policy When the Status Service Is Unavailable

### 8.1. Fail-Closed

When the contract mandates centralized status verification and status cannot be determined, verifiers reject requests or return protocol-appropriate service errors. Suitable for:

- Payments, funds transfers, or security setting changes.
- One-time password resets or email verifications.
- High-revocation-risk tokens.
- Active lockout incidents or accounts under containment.

The benefit is never accepting a token of unknown revocation status. The trade-off is tying availability to the status service.

### 8.2. Conditional Fail-Open

Some low-risk APIs may keep honoring cached active results briefly during status-service outages. Apply this only when:

- Explicitly permitted by contract.
- The cache came from a trusted source and has not exceeded its TTL.
- The JWT remains valid on signature, issuer, audience, token type, and timing.
- No newer emergency denylist/key block overrides the cache.
- Allowed actions in degraded mode are restricted.
- Alerting and degraded-mode time caps are enforced.

Never use fail-open to skip signature, audience, token type, or algorithm checks. If an emergency compromise signal exists, newer denylists/key blocks must always override older active caches.

### 8.3. Decision Matrix

| Scenario | Typically Appropriate Policy | Rationale |
|---|---|---|
| Status service down, no valid cache | Fail-closed if central check required | Token status is unknown |
| Status service down, active cache within TTL, low-risk endpoint | Degraded mode allowed per contract | Balances availability and revocation lag |
| Active key compromise or emergency revoke event | Fail-closed for affected key/subject | Stale active cache is no longer trustworthy |
| One-time token needing atomic consume, store down | Fail-closed | Cannot enforce replay prevention |
| Unrelated auxiliary dependency failing | Proceed if contract permits | Avoid turning unrelated faults into total outage |

No single fail-open/fail-closed rule suits every endpoint. Classify by risk, and never let individual services improvise fallbacks outside the contract.

## 9. Revocation and Lifecycle Events

### 9.1. Session Logout

A logout workflow may:

1. Identify the session from cookie/session context or verified claims.
2. Mark the session revoked in the authoritative state store.
3. Publish invalidation events to verifiers/caches.
4. Revoke refresh tokens/grants bound to the session per policy.
5. Clear client cookies or tokens.
6. Emit an audit event without logging raw tokens.

Clearing tokens only from `localStorage` or `sessionStorage` leaves copied tokens usable elsewhere.

### 9.2. Account Lockout or Credential Changes

When an account is locked or a password changes:

- Mark the subject inactive or bump credential version per policy.
- Revoke necessary sessions/refresh grants.
- Emit events to verifiers caching subject state.
- Clarify which tokens must fail immediately versus persist until `exp`.
- Never assume password changes automatically invalidate offline JWTs.

### 9.3. Permission or Tenant Membership Changes

If JWT scopes/roles are issuance-time snapshots, server-side permission edits do not rewrite issued tokens.

Options:

- Accept stale permissions until `exp` with short-lived access tokens.
- Look up authorization version/tenant membership on sensitive requests.
- Revoke sessions or grants when changes are severe enough.
- Use introspection so the authorization server reports live status.

Decisions must weigh consistency against UX. Not every role edit requires revoking every active token immediately, but acceptable lag must be documented.

### 9.4. One-Time Tokens

For password reset, email verification, or transaction tokens, status checking must pair with atomic consumption:

~~~text
consumeOneTimeToken(issuer, jti):
    begin atomic operation
    record = load token status
    reject if record is not active
    reject if token expired
    mark record consumed
    commit
    ACCEPT
~~~

If two concurrent requests present the token, only one may transition `active → consumed`. Never separate "read active" and "update consumed" without a transaction or conditional update, or both requests can succeed.

## 10. Multi-Region and State Synchronization

### 10.1. Choosing the Source of Truth

Multi-region systems must specify:

- Which status store is authoritative.
- Which regions may write revocations.
- How cross-region partitions/disconnects are handled.
- Event ordering and versioning.
- How stale caches or replicas reconcile.
- Which regions may use stale caches in degraded mode.

Never let regions write independent state without reconciliation rules. An older event must never overwrite newer state.

### 10.2. Event Versioning and Idempotency

Each event can carry:

- Unique event ID.
- Aggregate key (token/session/grant/subject).
- Monotonic version.
- Event type: `revoked`, `consumed`, or `reactivated` if allowed.
- Creation timestamp and emitter identity.

Consumers must handle duplicate events safely. Revoked/consumed states should generally never revert to active; if a session must be restored, issue a fresh session/token instead of resurrecting old credentials.

### 10.3. Outbox and Retries

If an app updates a database and publishes an event as two independent steps, state can end up revoked without the event ever firing. Using a transactional outbox or equivalent writes the state mutation and event inside the same transaction, then delivers reliably.

Beyond event-driven invalidation, run periodic reconciliation to catch stopped consumers, dropped messages, or stale caches.

## 11. Performance, Privacy, and Data Minimization

### 11.1. Reducing Lookup Cost

- Enforce centralized status checks only on profiles/endpoints that need them.
- Use indexed lookup keys such as `issuer+jti`, session ID, or subject ID.
- Align cache TTLs with the revocation budget.
- Use batch lookups when processing multiple tokens in one task if semantics allow.
- Avoid multi-table joins on every request.
- Monitor cache hits, misses, staleness, invalidation lag, and status-service latency.

### 11.2. Minimizing Personal Data

The status service does not need the entire JWT merely to check status. Pass only minimal verified identifiers. Logs should avoid storing:

- Raw access/refresh tokens.
- Full payloads containing personal data.
- Secrets or private keys.
- Principal attributes unnecessary for auditing.

Where storing `jti`/session IDs, apply access controls, retention limits, and data protection policies.

### 11.3. Never Expose Status Endpoints Without Restriction

Status/introspection services must verify callers. If arbitrary clients can query any token's status, attackers could probe tokens or infer account activity. Restrict callers to registered resource servers/clients and return only necessary fields.

## 12. Example Hybrid Policy

### 12.1. Example Access Token Contract

~~~yaml
token_validation:
  profile: oauth2-jwt-access
  issuer: "https://id.example.com"
  audience: "https://api.orders.example.com"
  verify_signature: required
  allowed_algorithms:
    - PS256
  required_claims:
    - iss
    - sub
    - aud
    - exp
    - iat
    - jti

central_status:
  mode: hybrid
  lookup:
    - token_revocation_by_issuer_and_jti
    - session_status_when_sid_present
  active_cache_ttl_seconds: 10
  revoked_cache_ttl_seconds: 600
  max_revocation_propagation_seconds: 15
  status_service_unavailable: fail_closed
  emergency_key_block_overrides_cache: true

authorization:
  required_scope: orders:read
  resource_level_check: required
~~~

This is an illustrative example, not an RFC schema or library config. TTLs, required claims, algorithms, and failure policies must reflect the actual contract. If active cache is 10 seconds while event delivery can take another 20 seconds, a 15-second propagation target is already missed; calculate end-to-end latency.

### 12.2. Example Request Processing

Suppose an access token has 8 minutes remaining, a valid signature, and `orders:read` scope:

1. Orders API verifies the signature using the configured issuer's key.
2. API validates `iss`, `aud`, `typ`, `exp`, and mandatory claims.
3. API extracts `jti` and `sid` from verified claims.
4. Status service reports the session is active and `jti` is unrevoked.
5. API verifies the user is authorized to read the specific order.
6. Request is accepted.

If the user logs out right after step 4, a race window exists. Shrinking that window depends on cache TTL, event invalidation, and commit timing. For very sensitive actions, re-check status immediately prior to committing the transaction.

## 13. Testing Status and Revocation

| ID | Scenario | Expected Result |
|---|---|---|
| L01 | Valid JWT, active status | Accepted if resource permissions pass |
| L02 | Valid JWT, `jti` revoked | Rejected |
| L03 | Valid JWT, session revoked | All tokens in session rejected per policy |
| L04 | Refresh grant revoked, old access token unexpired | Handled per contract; never assume access token auto-revokes |
| L05 | Subject inactive / credential version incremented | Old tokens rejected per policy |
| L06 | Role/tenant version changed | Old tokens handled within published privilege latency |
| L07 | Token lacks `jti` when contract mandates revoke-by-`jti` | Rejected |
| L08 | Status service down, no cache | Configured failure policy enforced |
| L09 | Status service down, active cache expired | Stale cache not used |
| L10 | Emergency revoke arrives after active cache entry | Newer invalidation/block takes precedence |
| L11 | Duplicate revocation event delivered | Consumer handles idempotently |
| L12 | Event delayed or dropped in one region | Caught by monitoring/reconciliation |
| L13 | Two requests concurrently consume one-time token | Only one request succeeds |
| L14 | Active cache TTL exceeds remaining `exp` | TTL capped by `exp` and policy |
| L15 | Cached status for same `jti` under different issuer | Status never cross-applied |
| L16 | Key compromise where attacker mints fresh `jti` | Key identity block rejects; `jti` denylist alone insufficient |
| L17 | Introspection returns `active=false` | Rejected |
| L18 | Unauthorized caller invokes introspection | Endpoint rejects caller |

### 13.1. Measuring Revocation Latency

Measure the full timeline:

- When the user/admin submits the revocation request.
- When the authoritative store commits state.
- When the event is published.
- When each verifier receives the event.
- When caches are invalidated.
- When the last request using the old token is rejected.

Measuring only database write duration does not prove tokens are blocked across every API.

## 14. Hybrid Model Design Checklist

**Contract**

- [ ] Specify which checks run offline and which require centralized status.
- [ ] Define whether state tracks tokens, sessions, grants, subjects, or policy versions.
- [ ] Claims identifying state (`jti`/`sid`/grant ID) have clear schemas and namespaces.
- [ ] Define maximum revocation latency per request category.

**Status store and cache**

- [ ] Authoritative state source and read/write rules are defined.
- [ ] Active cache TTL is bounded by `exp` and the revocation budget.
- [ ] Revoked/consumed state cannot be overwritten by stale data.
- [ ] One-time tokens are consumed atomically.
- [ ] Event invalidation, retries, idempotency, and reconciliation exist.

**Availability and security**

- [ ] Fail-open/fail-closed behavior is specified per risk level and endpoint.
- [ ] Emergency key blocks/revocations always override stale active caches.
- [ ] Introspection/status endpoints authenticate callers and enforce TLS.
- [ ] Signature, issuer, audience, and token type checks are never skipped when the status service fails.
- [ ] Raw JWTs and unnecessary sensitive data are never saved in status stores/logs.

**Testing and operations**

- [ ] Tests cover revocation by `jti`, session, grant, subject, and one-time tokens.
- [ ] Tests cover stale cache, event lag, multi-region, and dependency outages.
- [ ] End-to-end latency from revocation to request rejection is measured.
- [ ] Dashboards track cache hits/misses, event lag, status latency, and introspection errors.
- [ ] Playbooks exist for status store, event stream, or issuer outages.

**Key takeaway:** Self-contained JWTs enable verifying signatures and claims without calling the issuer on every request, but cannot automatically reflect post-issuance state changes. A hybrid model keeps cryptographic verification at resource servers while adding centralized status lookups by token, session, grant, or subject. Good designs explicitly specify the source of truth, revocation latency, caching, multi-region consistency, and dependency-failure behavior.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims, including `jti`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): endpoint for inspecting token status and the `active` field.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access tokens and refresh tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token profile and resource server validation requirements.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification practices and profile enforcement.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection, rotation, and reuse detection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens via proof-of-possession.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained access tokens via mTLS.
