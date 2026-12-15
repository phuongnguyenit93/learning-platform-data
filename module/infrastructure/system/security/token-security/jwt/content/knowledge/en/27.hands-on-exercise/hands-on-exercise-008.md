# Designing Logout, Refresh, and Revocation by Risk Scenario

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Comprehensive Hands-on Exercises  
> **Exercise type:** Hands-on exercise — scenario analysis, flow design, state modeling, API contract, and test plan.  
> **Scope:** JWT/OAuth and session lifecycle management at the protocol, architectural, and operational levels; independent of Java, Spring, or any specific framework.

## 1. Exercise Objectives

You are tasked with designing **logout, token refresh, and access revocation** mechanisms for a SaaS service whose users log in from multiple devices. The system uses JWT access tokens to call APIs and refresh tokens to maintain sessions. Some APIs verify JWTs offline, while sensitive flows require centralized session-state checks.

The design must answer these questions:

- When a user logs out on one device, do other devices continue working?
- When a user chooses to log out everywhere, how are both refresh tokens and unexpired access tokens blocked?
- When a refresh token is replayed after rotation, how does the system detect and handle it?
- When there are signs of account takeover, how aggressive must revocation be?
- When an account is locked, a password changes, or administrative privileges change, how are active sessions affected?
- When caches or state services fail, can the system inadvertently continue accepting revoked credentials?

After this lesson, learners must produce a design ready for review, implementation, and testing. Merely stating "delete the token on the client" or "wait for the JWT to expire" is insufficient.

## 2. System Context

### 2.1. Hypothetical Product

An order-management SaaS platform has:

- A web application for operations staff.
- A mobile application for managers.
- APIs for service-to-service integrations.
- An Authorization Server issuing access tokens and refresh tokens.
- Multiple Resource Servers handling orders, customers, and payments.
- An API Gateway sitting in front of Resource Servers.
- Users able to log in concurrently across multiple devices.

Access tokens are asymmetrically signed JWTs. Resource Servers verify signatures, issuer, audience, expiration, and scopes. Certain sensitive endpoints look up centralized session/grant status. Refresh tokens are high-entropy random credentials whose state is managed server-side.

This is an architectural choice for the exercise, not a mandate that every system must use opaque refresh tokens. If using JWT refresh tokens, server-side state or an equivalent mechanism is still needed so rotation, reuse detection, and revocation take effect.

### 2.2. Initial Assumptions

| Component | Assumption |
|---|---|
| Access token | Short-lived JWT with `iss`, `aud`, `sub`, `exp`, `iat`, `jti`, and `sid`/session reference |
| Refresh token | Opaque random token, used only at the Authorization Server |
| Session | A login session tied to one device/app installation |
| Refresh rotation | Each successful refresh issues a new refresh token and invalidates the old one |
| Resource Server | Can verify JWTs offline; high-risk endpoints look up online status |
| Client | Web, mobile, and service integrations have different storage characteristics |
| State synchronization | Events propagate revocation/session changes to the gateway and Resource Servers |
| Time | Clocks are synchronized; leeway is small and consistent with the token profile |

### 2.3. Trust Boundaries

The Authorization Server is authoritative for issuing, refreshing, and revoking grants/sessions. Resource Servers accept tokens only per the configured contract. Clients must never self-declare whether a session is logged out or a token is revoked.

The Gateway may perform early checks, but must not become the sole point of enforcement if backends can be called directly. Components must share the same understanding of session IDs, token profiles, revocation semantics, and cache validity windows.

## 3. Risk Scenarios

Design a policy covering at least the five scenarios below.

### Scenario A — Single-Device Logout

A user is logged in on both a laptop and a phone. The user logs out on the laptop before handing it over. The phone must continue operating.

Requirements:

- Invalidate the laptop's session and refresh token family.
- Clear cookies/session state on the laptop.
- Do not revoke the phone's session unless signs of broader compromise exist.
- Define how unexpired JWT access tokens from the laptop are handled.

### Scenario B — Logout All Devices

A user selects "Log out of all devices" after using a public computer.

Requirements:

- Revoke all active sessions and refresh token families belonging to the subject.
- Block active access tokens according to the chosen assurance level.
- Emit revoke events to all relevant regions/resource servers.
- Display the list of terminated sessions and execution timestamps.

### Scenario C — Refresh Token Reuse Detection

A refresh token that was already rotated and marked consumed reappears in a new request. The token may have been copied.

Requirements:

- Distinguish legitimate retries due to timeouts from suspicious reuse.
- Never allow two active refresh token family branches from the same parent token.
- Decide whether to revoke the family or entire session per risk policy.
- Write audit events without containing raw refresh tokens.

### Scenario D — Login from Unusual Location or Device

The risk engine detects a new session with anomalous signals: unfamiliar device, unusual access behavior, or repeated authentication failures.

Requirements:

- Allow triggering step-up authentication.
- Throttle or pause refreshes.
- Block sensitive actions until further verification.
- Avoid locking the entire account solely on a weak signal like an IP change.

### Scenario E — Account Takeover or Employee Offboarding

The organization confirms credentials were leaked or an administrator disables an employee account.

Requirements:

- Revoke all sessions, refresh token families, and related grants.
- Block unexpired access tokens across all Resource Servers within an emergency SLA.
- Prevent issuing new tokens for the locked subject/client.
- Confirm revocation status has propagated to all regions.
- Maintain an audit trail and capability to investigate actions taken prior to revocation.

### Scenario F — Password, MFA, or Privilege Change

A user changes their password, resets MFA, or has administrative privileges removed.

Requirements:

- Define which events require logging out the current session, other sessions, or all sessions.
- Revoke tokens carrying old privileges when privileges change.
- Do not retain administrative privileges in old access tokens too long if policy requires rapid revocation.

## 4. Risk Classification and Response Policy

Design a policy matrix before writing APIs. Levels can be tailored per organization, but triggers and actions must be unambiguous.

| Level | Typical Situation | Session/Token Action | User Action |
|---|---|---|---|
| R0 — Normal | Intentional single-device logout | Revoke that device's session and refresh family; handle access tokens per contract | Confirm logout success |
| R1 — Mild Anomaly | New device or IP change without compromise evidence | Step-up as needed; shorten lifetime; restrict sensitive operations | Request additional verification |
| R2 — Suspected Compromise | Refresh reuse, malware signal, strong anomalous access behavior | Revoke associated refresh family; optionally revoke session or all sessions depending on scope; block access tokens per SLA | Force re-authentication, send security alert |
| R3 — Confirmed Compromise | Account takeover, lost device with credentials, disabled employee | Revoke all sessions/grants/families; block access tokens; block new issuance | Lock or recover account per procedure |

### 4.1. Do Not Equate All Risk Signals

- A standalone IP change is insufficient to conclude account takeover.
- Refresh token reuse is a stronger signal, but race conditions and legitimate retries must be considered.
- A lost device reported by the user may require revoking that specific device immediately.
- Administrator account disablement is a policy decision; new token issuance must be blocked and active sessions revoked.
- Role/privilege reductions may require revoking tokens carrying stale privileges even without signs of credential theft.

### 4.2. Defining Revocation SLAs

Explicitly define:

- Single-device logout: that session cannot refresh immediately after the operation is confirmed.
- Logout all devices: all refresh families are revoked and access tokens are blocked within the published SLA.
- R2/R3: maximum propagation time is shorter than R0/R1.
- If centralized state is unavailable, sensitive endpoints fail closed per policy.

Never use the term "immediate" if the architecture relies solely on offline JWTs with no central state. In that case, tokens can remain acceptable until `exp` plus leeway.

## 5. Designing the Data Model

You must model at least three entities: Session, Refresh Token Family, and Token Revocation/Status.

### 5.1. Session

Example fields:

| Field | Meaning |
|---|---|
| `session_id` | Unique session identifier, not a secret |
| `subject_id` | User/subject owning the session |
| `client_id` | Application or OAuth client |
| `device_ref` | Pseudonymized device reference if needed |
| `status` | `active`, `revoked`, `expired`, `locked` |
| `created_at` | Creation timestamp |
| `last_seen_at` | Most recent activity |
| `absolute_expires_at` | Absolute expiration |
| `idle_expires_at` | Inactivity expiration |
| `risk_level` | Current risk level |
| `revoked_at` | Revocation timestamp |
| `revoke_reason` | Reason code, containing no secrets |
| `version` | State version for synchronization/cache invalidation |

Never store raw access tokens or refresh tokens in session records.

### 5.2. Refresh Token Family

A family represents the chain of rotated tokens originating from a single grant/session.

| Field | Meaning |
|---|---|
| `family_id` | Refresh chain identifier |
| `session_id` | Session owning the family |
| `subject_id`/`client_id` | Subject and client |
| `status` | `active`, `revoked`, `compromised`, `expired` |
| `created_at` | Family issuance timestamp |
| `absolute_expires_at` | Absolute expiration |
| `last_rotated_at` | Most recent rotation |
| `reuse_detected_at` | Timestamp when reuse was detected |
| `version` | Update version |

### 5.3. Refresh Token Record

| Field | Meaning |
|---|---|
| `token_id` | Internal identifier |
| `token_hash` | Hash/HMAC of the token; never store raw token |
| `family_id` | Family containing the token |
| `parent_token_id` | Predecessor token in the chain |
| `status` | `active`, `consumed`, `revoked`, `expired` |
| `issued_at` | Issuance timestamp |
| `expires_at` | Expiration timestamp |
| `consumed_at` | Timestamp of successful use |
| `replaced_by` | Successor token |
| `request_id` | Correlation ID of verified refresh request |

Refresh tokens require high cryptographic entropy. Store a keyed HMAC or suitable hash for lookup without storing raw tokens. If using HMAC, the key used for token lookup must be separate from issuer signing keys, encryption keys, and logging keys, with a rotation procedure.

### 5.4. Access Token Status

JWT access tokens can be verified offline. To revoke before `exp`, the design needs at least one of:

- Denylist by `issuer` + `jti`, with records retained until `exp + leeway`.
- Session lookup via `sid`/`session_id`.
- Session version or subject credential version.
- Introspection/central status lookup.
- Sender/key identity blocking during key or client compromise.

There is no way to automatically revoke offline JWTs solely by deleting tokens on the client. Choose mechanisms based on SLA, load, and risk level.

## 6. Session and Token Lifecycles

### 6.1. Session State Machine

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Login succeeds
    ACTIVE --> STEP_UP_REQUIRED: Risk increases
    STEP_UP_REQUIRED --> ACTIVE: Additional verification passes
    STEP_UP_REQUIRED --> LOCKED: Verification fails/times out
    ACTIVE --> REVOKED: Logout/revoke
    ACTIVE --> EXPIRED: Idle/absolute expiry
    LOCKED --> REVOKED: Revocation policy
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

`REVOKED` and `EXPIRED` are terminal states of a session. When a user logs back in, create a new session; never "resurrect" a revoked session.

### 6.2. Refresh Token State Machine

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Issue
    ACTIVE --> CONSUMED: Refresh succeeds
    CONSUMED --> REPLACED: Successor issued
    ACTIVE --> REVOKED: Logout/revoke
    CONSUMED --> COMPROMISED: Suspicious reuse
    REPLACED --> COMPROMISED: Ancestor replayed
    COMPROMISED --> REVOKED: Revoke family
    ACTIVE --> EXPIRED: Expired
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

Each refresh token transitions from `ACTIVE` to `CONSUMED` successfully at most once. Creating the successor and updating the parent must occur within a single transaction or equivalent atomic operation.

## 7. Designing Login and Token Issuance Flows

Upon successful authentication:

1. Identify subject, client, and authentication context.
2. Evaluate risk before creating a session.
3. Create a new session with absolute/idle expiration.
4. Create a refresh token family linked to the session.
5. Generate a high-entropy random refresh token; store only its hash/HMAC.
6. Issue a JWT access token with minimal audience and scope.
7. Include a session reference in the access token if Resource Servers need status lookups.
8. Write an audit event containing only necessary identifiers and metadata.

Illustrative access token payload:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-482",
  "aud": "orders-api",
  "iat": 1794800000,
  "exp": 1794800600,
  "jti": "access-7f1c",
  "sid": "session-a82d",
  "scope": "orders:read orders:update"
}
~~~

This is an illustrative payload. `sid` is a private claim under the system's contract; it is not a mandatory registered JWT claim. Never include sensitive data or excessive privileges in the payload.

## 8. Designing Refresh Rotation and Reuse Detection

### 8.1. Normal Refresh Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant DB as Session/Token Store
    C->>AS: Refresh token RT-1
    AS->>DB: Find hash, check family/session/status
    DB-->>AS: RT-1 active
    AS->>DB: Consume RT-1 + create RT-2 atomically
    DB-->>AS: Commit
    AS-->>C: New access token + RT-2
    C->>C: Replace RT-1 with RT-2 safely
~~~

Mandatory sequence:

1. Validate client/grant and token format.
2. Look up the token record by hash/HMAC.
3. Verify the token is active, family is active, session is active, and token is unexpired.
4. Check sender constraints if required by profile.
5. Inside a transaction, consume the old token and create the successor.
6. Issue a new access token matching current permissions.
7. Commit before returning new credentials.
8. Client replaces the old token with the new token and does not retain the old copy in storage/logs.

Never issue a new access token if the rotation transaction fails or the session/family is already revoked.

### 8.2. Refresh Token Reuse

If an already `CONSUMED`/`REPLACED` token reappears:

- It could be an attacker using a stolen copy of the old token.
- Or a client retry after a timeout, or two concurrent refresh requests.
- The server must have a policy to distinguish these and must never create multiple independent successors.

Default response when reuse is confirmed suspicious: mark the family `COMPROMISED`/`REVOKED`, revoke the associated session per risk policy, block further refreshes, and emit a security event.

### 8.3. Race Conditions and Retries

Two concurrent requests might submit the same refresh token. If both read `ACTIVE` status before updating, both could issue different successors.

Mitigations:

- Atomic compare-and-swap or transactions with appropriate locking/serialization.
- Only one request succeeds in consuming the token.
- Clients perform single-flight refreshes to prevent concurrent refresh requests.
- Use a request/idempotency identifier bound to the client/session when safe retries are needed.
- Never branch a token family when the parent is already consumed.

If supporting idempotent retries, clearly define which requests count as the same refresh attempt and how results are returned without enabling an attacker to use an old token to obtain a new successor. Wide grace windows or unconditionally accepting old tokens weakens reuse detection.

### 8.4. Handling Lost Responses

A tricky case: the server commits rotation, but the response is lost on the network. The client still holds only the old refresh token while the server has marked it consumed.

Design options:

- Client retries with the same request ID and the server returns a bound idempotent result within a brief window.
- Client must re-authenticate if unable to prove the retry belongs to the same request.
- For public clients, use sender constraints where appropriate to reduce token theft/cloning risk.

Never store raw new refresh tokens in plaintext solely for retry convenience. If the same credential must be returned, implement robust result protection and strict access controls.

## 9. Designing Scoped Logout

### 9.1. Logout Current Session

Conceptual API:

~~~http
POST /sessions/current/logout HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
~~~

Or with BFF/cookie sessions, the endpoint receives the session cookie over a protected channel with appropriate CSRF defenses.

Behavior:

1. Identify the current session from the verified credential.
2. Revoke the session.
3. Revoke the refresh token family bound to that session.
4. Write a revoke event to the transactional outbox.
5. Publish the event to gateway/resource status caches.
6. Clear cookies/session state on the client.
7. Return an idempotent result; repeated logout calls must not reactivate the session.

If access tokens are verified solely offline with no session lookup or denylist, they may remain valid until `exp`. The contract must state this clearly or use a mechanism to block them before `exp`.

### 9.2. Logout All Sessions

Conceptual API:

~~~http
POST /sessions/logout-all HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "reason": "user_requested"
}
~~~

Behavior:

- Authenticate the user and require step-up if risk is high.
- Revoke all active sessions of the subject within the tenant/client scope per contract.
- Revoke all associated refresh token families.
- Increment subject/session version if using version checks.
- Emit invalidation events.
- Revoke access tokens per `sid`/`jti`/version/introspection policy.
- Send a security notification and store an audit event.

The API must specify whether `logout-all` covers service tokens, delegated grants, trusted devices, and third-party app sessions. Never leave "all" ambiguous.

### 9.3. Logging Out Another Device from Session Management

Users can view a list of devices/sessions and revoke another session. Requirements:

- Allow only the subject or an appropriately authorized administrator.
- A Session ID is not proof of ownership; still verify the principal.
- Display enough metadata to recognize the device while avoiding excessive fingerprinting.
- Require step-up for revoking critical devices or administrative accounts.
- Revoke the session/family and block access tokens bound to that `sid`.

### 9.4. Logout Does Not Mean Deleting History

Retain audit records of terminated sessions for investigation. Deleting credentials from clients and marking state revoked does not mean deleting login, request, or security event history under retention policies.

## 10. Revoking JWT Access Tokens Before `exp`

### 10.1. The Offline JWT Problem

A Resource Server verifying only signatures and claims may continue accepting an issued JWT until `exp + leeway`. Revoking a session on the Authorization Server does not alter the bytes of an already-issued JWT.

Therefore, choose one of these models:

| Model | How It Works | Revocation Latency |
|---|---|---|
| Short-lived access token | No status lookup; wait for `exp` | Up to remaining time + leeway |
| `jti` denylist | Look up revoked token IDs | Depends on update/cache propagation |
| Session lookup | Check whether `sid`/session is active | Depends on cache/consistency |
| Version check | Compare token version against current version | Depends on lookup/cache |
| Introspection | Query Authorization Server/status service | Near real-time when online |
| Hybrid | Verify JWT offline, then check status by risk level | Per each endpoint's SLA |

### 10.2. Denylist by `jti`

When revoking an access token:

- Extract `jti` from the verified token or trusted issuance record.
- Namespace by issuer and token profile.
- Store `revoked-until` as `exp + leeway`.
- Resource Server rejects if `jti` is in the denylist.
- Purge the record once the token can no longer be accepted by any verifier.

`jti` is only an identifier. It does not revoke a token if verifiers do not query state.

### 10.3. Session Reference or Version

An access token can include `sid`. Resource Servers look up session status to check whether the session remains active.

Another option is including `session_version`/`credential_version` in the token. On `logout-all` or compromise events, the server increments the version; tokens with old versions are rejected.

Trade-offs:

- Online lookups add latency and state dependencies.
- Caching reduces load but creates a stale window.
- Subject-level versions revoke multiple sessions simultaneously.
- Session-level versions allow narrower revocation but require more records.

### 10.4. Introspection

Opaque access tokens are commonly checked via introspection. JWTs can also use introspection when the architecture requires centralized state, though doing so trades away part of JWT's offline verification benefit.

Introspection responses must be protected and cached per policy. When a token is revoked, the status service must reflect the new state and consumers must bound active caching within the revocation budget.

## 11. Event Propagation and Multiple Regions

### 11.1. Transactional Outbox

Session/family updates and revoke events must be written atomically or use a mechanism guaranteeing no lost events:

~~~mermaid
flowchart LR
    A[Logout / Risk event] --> B[Transaction]
    B --> C[Update session and token family]
    B --> D[Write outbox event]
    D --> E[Outbox publisher]
    E --> F[Event bus]
    F --> G[Gateway cache]
    F --> H[Resource Server cache]
    F --> I[Audit / Security monitoring]
~~~

If the database commit succeeds but event publishing fails, the outbox worker must retry. Consumers must be idempotent so duplicate events do not corrupt state.

### 11.2. Event Schema

Example:

~~~json
{
  "event_id": "evt-91ac",
  "event_type": "session.revoked",
  "subject_ref": "user-482",
  "session_id": "session-a82d",
  "family_id": "family-42",
  "version": 18,
  "reason_code": "user_logout",
  "occurred_at": 1794800200
}
~~~

Events contain no raw access tokens, refresh tokens, or secrets. Events should include `event_id`, `version`/sequence, subject/session references, and a reason code so consumers process them idempotently and in order.

### 11.3. Cache Invalidation

Consumers must:

- Handle duplicate events.
- Detect stale versions or out-of-order events.
- Invalidate active caches upon receiving revoke events.
- Prevent older active events from overwriting newer revoked state.
- Enforce a maximum TTL on active caches.
- Run periodic reconciliation against the primary state source.

For R2/R3, provide a priority revocation channel and confirmation that regions received the event. If a region fails to confirm, have a mechanism to block traffic or force online status lookups.

### 11.4. Fail-Open vs. Fail-Closed

Policy must reflect risk levels:

- Low-sensitivity read endpoints may tolerate a very short cache window if the threat model permits.
- Payment, privilege-change, or administrative endpoints should fail closed when required status cannot be verified.
- Upon R3 signals, never use stale active caches to continue granting access.
- If the Authorization Server is unavailable, never issue new refresh tokens based on client-supplied data.

Fail-closed can affect availability. Define fallbacks, alerts, and runbooks instead of silently skipping status checks.

## 12. Proposed API Contract

The endpoints below form a conceptual contract. Names and responses must be adapted to your system's OAuth/OIDC profile and API conventions.

| Endpoint | Purpose | Security Behavior |
|---|---|---|
| `POST /oauth/token` | Refresh token grant | Rotation, family/session check, reuse detection |
| `POST /oauth/revoke` | Revoke token per RFC 7009 | Identify token/grant and revoke state |
| `POST /sessions/current/logout` | Log out current session | Revoke session + family |
| `POST /sessions/logout-all` | Log out all sessions in scope | Revoke all families/sessions per contract |
| `GET /sessions` | List subject's sessions | Return safe metadata only |
| `DELETE /sessions/{id}` | Revoke a selected session | Verify ownership and revoke |
| `GET /sessions/{id}/status` | Internal status check | Accessible only to trusted services |

### 12.1. Refresh Response

Example success response:

~~~json
{
  "token_type": "Bearer",
  "access_token": "<new-access-token>",
  "expires_in": 600,
  "refresh_token": "<rotated-refresh-token>"
}
~~~

Do not log the response body. Clients must replace the old refresh token with the new token atomically in appropriate storage. If saving the new token fails, the client must follow recovery procedures per contract rather than reusing the old token.

### 12.2. Revoke Response

RFC 7009 defines the revocation endpoint and requires returning success even if the submitted token does not exist or is already revoked, to avoid leaking token state. The system should still write an internal audit entry with an appropriate reason code without exposing sensitive token details.

### 12.3. Idempotency

Logout and revoke should be idempotent:

- Repeating the same request does not reactivate state.
- Does not create a new session/family.
- Can return the same completion status.
- Audit events may record retries separately without duplicating side effects.

Refresh rotation is not like idempotent logout: a consumed refresh token cannot simply be reused arbitrarily. If supporting retries, enforce request binding and explicit replay rules.

## 13. Step-by-Step Hands-On Scenarios

Work through these steps on paper, diagrams, or an isolated prototype. Never use production tokens, accounts, or keys.

### Step 1 — Inventory Credentials

List:

- Access tokens for web/mobile/services.
- Refresh token families.
- Session cookies/BFF sessions if present.
- DPoP keys or client certificates if using sender constraints.
- OAuth grants and client credentials.

For each credential, document issuer/owner, storage location, audience, lifetime, revocability, and potential leak surfaces.

### Step 2 — Define Logout Scopes

Design three operations:

1. Logout current session.
2. Logout selected session/device.
3. Logout all sessions/grants.

For each operation, identify which records transition state, which events are emitted, and how unexpired access tokens are blocked.

### Step 3 — Diagram Refresh Rotation

Draw the sequence from client to Authorization Server and token store. Identify the atomic commit point, parent/successor states, and behavior when:

- Refresh succeeds.
- Token is expired.
- Session is revoked.
- Family is compromised.
- Old token is reused.
- Response is lost after commit.
- Two refresh requests run concurrently.

### Step 4 — Write the Risk Policy

Map R0–R3 to:

- Is refresh allowed?
- Is step-up required?
- Revoke one session, one family, or all sessions?
- How long are access tokens blocked?
- Which endpoints fail closed?
- What notifications does the user receive?

### Step 5 — Design Revocation Propagation

Specify:

- Transactional state update and outbox event.
- Event schema/version.
- Consumers in each region.
- Cache TTL and invalidation.
- Reconciliation when events are lost.
- How R2/R3 SLAs are verified.

### Step 6 — Write the Test Matrix

Create tests for happy paths, boundaries, replays, concurrency, partial failures, multi-region setups, and permission changes. Each test must specify initial state, action, and expected results at the Authorization Server, Resource Server, client, and audit logs.

## 14. Submission Deliverables

Submit a design containing the following deliverables:

| Deliverable | Minimum Content |
|---|---|
| D1 — Architecture | Diagram of Client, Authorization Server, token/session store, gateway, Resource Server, and event bus |
| D2 — Risk matrix | R0–R3, triggers, revocation scope, step-up, SLAs, and fail policy |
| D3 — State model | Session, refresh family, refresh token record, and state transitions |
| D4 — API contract | Refresh, logout current, logout-all, revoke, and session management |
| D5 — Sequence diagrams | Login, refresh rotation, refresh reuse, logout current, logout-all, and emergency revoke |
| D6 — Access token strategy | Choose short-lived, `jti` denylist, `sid` lookup, version, introspection, or hybrid; explain trade-offs |
| D7 — Failure handling | DB/event bus/status service/cache outage, race conditions, and lost responses |
| D8 — Test plan | Positive, negative, boundary, concurrency, replay, multi-region, and audit tests |
| D9 — Operations | Metrics, alerts, auditing, runbooks, recovery, and owners |

### 14.1. Mandatory Questions to Answer

1. Does logging out one device invalidate tokens on another device? Why?
2. If a Resource Server verifies JWTs offline only, what is the maximum time an access token remains usable after logout?
3. When an old refresh token is reused, what conditions warrant revoking only the family vs. revoking the entire subject?
4. How do you distinguish a legitimate retry after a timeout from an attacker replay?
5. If a revoke event is lost in one region, how is it detected and remediated?
6. What is the maximum time an active cache may persist after revocation?
7. Does downgrading a role from administrator to user require revoking old access tokens?
8. Does `logout-all` revoke delegated grants/service tokens?
9. If refresh rotation commits but the response is lost, how does the client recover?
10. Which telemetry and tests prove your revocation SLA?

## 15. Acceptance Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| H01 | Log in on device A and device B | Create two separate sessions for the same subject |
| H02 | Log out device A | Session/family A revoked; B continues operating |
| H03 | Refresh using family A after logout | Reject |
| H04 | Unexpired access token A after logout | Blocked per designed mechanism/SLA; if offline-only, remaining window explicitly disclosed |
| H05 | Logout-all | All sessions/families in scope revoked |
| H06 | Active refresh token used for the first time | Consume parent, create exactly one successor |
| H07 | Consumed refresh token reused | Detect reuse and handle family per policy |
| H08 | Two concurrent refresh requests with same token | Only one rotation succeeds; never two active successors |
| H09 | Refresh response lost after commit | Recover per idempotency/re-auth policy; never branch family |
| H10 | Expired refresh token | Reject |
| H11 | Session revoked while refresh token unexpired | Reject refresh |
| H12 | Family revoked while child tokens remain | Reject entire family |
| H13 | Subject disabled | Block new token issuance; active sessions blocked per SLA |
| H14 | Password changed | Apply revoke scope per published policy |
| H15 | MFA reset | Require step-up/revoke per risk policy |
| H16 | Administrative role removed | Tokens with stale privileges blocked or permissions re-evaluated per SLA |
| H17 | Logout endpoint called repeatedly | Idempotent; session never becomes active again |
| H18 | Revoke event delivered twice | Consumer handles idempotently |
| H19 | Events arrive out of order | Version prevents stale state from overwriting revoked state |
| H20 | Outbox publish fails after DB commit | Worker retries; no lost revoke event |
| H21 | One region loses connection to event bus | Alert/reconciliation or fail-closed satisfies SLA |
| H22 | Active cache has not received revocation | TTL/online check bounds stale window |
| H23 | Status service unavailable on payments API | Fail closed per policy |
| H24 | Status service unavailable on low-risk endpoint | Fall back per risk policy, never bypass outside contract |
| H25 | `jti` denylist updated | Token rejected until `exp + leeway` |
| H26 | Log out one session of a subject | Other sessions are not revoked outside scope |
| H27 | Refresh reuse with valid sender constraint | Still detect reuse of consumed token; sender constraint does not replace rotation |
| H28 | Standalone IP change | Does not automatically revoke entire account unless policy requires |
| H29 | Confirmed R3 compromise | Revoke all sessions/grants/families and block access tokens per SLA |
| H30 | Post-revoke audit | Includes subject/session/action/reason/time; no raw tokens |

## 16. Evaluation Rubric

| Category | Weight |
|---|---:|
| Risk classification and choosing the right revocation scope | 20% |
| Refresh rotation, reuse detection, and concurrency | 20% |
| Access token revocation and offline JWT limitations | 15% |
| Session/family model and API contract | 15% |
| Event propagation, caching, and multi-region | 15% |
| Test matrix, auditing, and incident response | 15% |

### 16.1. Critical Failures Resulting in Failing Grade

- Only deleting client-side tokens and claiming logout is secure.
- Allowing a consumed refresh token to mint new successors without replay control.
- Failing to handle race conditions during concurrent refreshes.
- Claiming offline JWTs are revoked immediately without status checks or equivalent blocking.
- Leaving stale caches unbounded after revocation.
- Failing to distinguish single-device logout from logout-all.
- Logging raw access/refresh tokens in audits or debug logs.
- Allowing older active events to overwrite newer revoked states.

## 17. Reference Sample Policy Configuration

~~~yaml
session_policy:
  idle_timeout_seconds: 1800
  absolute_lifetime_seconds: 2592000
  revoke_on_password_change: true
  revoke_on_account_disable: true
  revoke_on_privilege_reduction: true

refresh_policy:
  rotation: required
  reuse_detection: required
  family_absolute_lifetime_seconds: 2592000
  concurrent_refresh: atomic_single_successor
  sender_constraint:
    required_for_public_clients: according_to_client_risk

access_token_policy:
  lifetime_seconds: 600
  audience: resource_specific
  revocation:
    default: short_lived_plus_session_status_for_sensitive_routes
    emergency: denylist_or_version_block
  status_cache_max_seconds: 15

risk_policy:
  R0:
    action: revoke_current_session_and_family
  R1:
    action: step_up_and_limit_sensitive_actions
  R2:
    action: revoke_related_family_and_assess_subject_wide_scope
  R3:
    action: revoke_all_sessions_grants_and_block_access

event_policy:
  transactional_outbox: required
  consumers_idempotent: true
  monotonic_version: required
  reconciliation: required
~~~

This is an illustrative configuration for the exercise, not a standard schema or universal default for every organization. Lifetimes, cache TTLs, risk triggers, and failure policies must be chosen from your actual threat model, SLAs, and traffic load.

## 18. Design Completion Checklist

**Sessions and logout**

- [ ] Each login creates a distinct session identity.
- [ ] Logout current revokes only the target session/family.
- [ ] Logout selected device verifies session ownership.
- [ ] Logout-all clearly defines subject/client/grant scope.
- [ ] Cookies/session state are safely cleared on the client.
- [ ] Unexpired access tokens are handled per contract, not by local deletion alone.

**Refresh**

- [ ] Refresh tokens have high entropy and raw values are never stored.
- [ ] Rotation is atomic; parents are consumed at most once.
- [ ] Reuse detection has explicit policy and auditing.
- [ ] Retries/lost responses and concurrency are handled.
- [ ] Revoked refresh families reject all descendant tokens.
- [ ] Refresh refuses to issue new tokens when session/subject/grant is revoked.

**Access tokens and revocation**

- [ ] Clearly selected `jti` denylist, `sid` lookup, version, introspection, or hybrid.
- [ ] Revocation window for offline JWTs is explicitly disclosed.
- [ ] Cache TTL does not exceed the revocation budget.
- [ ] R2/R3 have emergency blocks and multi-region confirmation.
- [ ] Role/credential/account changes trigger the right revocation scope.

**Operations**

- [ ] State updates and revoke events stay in sync.
- [ ] Consumers are idempotent and prevent stale events from overwriting newer state.
- [ ] Reconciliation, alerts, and runbooks exist.
- [ ] Audits do not record raw tokens.
- [ ] Tests cover concurrency, retries, outages, and multi-region setups.

**Remember:** Logout, refresh rotation, and revocation are three related operations with distinct semantics. Logout terminates one or more sessions; rotation replaces refresh credentials and detects reuse of old tokens; revocation renders issued credentials no longer acceptable. A sound design scopes actions by risk, handles state atomically, propagates revocation status to all verifiers, and transparently discloses any window where offline JWTs might still be accepted.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Access tokens, refresh tokens, and grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): Token revocation endpoint and semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Centralized token state inspection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): Refresh token rotation, reuse detection, and sender-constrained tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, `exp`, `iat`, `jti`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): Sender-constrained tokens using DPoP.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Certificate-bound access tokens.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): Session lifecycle and logout.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth security practices.
