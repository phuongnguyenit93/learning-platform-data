# Refresh Token Rotation

## Learning objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, an access token allows a client to call a Resource Server for a limited time, whereas a **refresh token** allows a client to request a new access token from the Authorization Server (AS) without necessarily forcing the user to log in again upon every expiration. Because a refresh token can sustain access for a longer duration, a stolen refresh token poses a severe risk. **Refresh token rotation** is the mechanism of replacing a refresh token after each valid use to restrict reuse of old tokens and help detect theft or replay.

After this lesson, you will be able to:

- Distinguish between access token and refresh token lifecycles, and understand why **rotation differs from extending `exp`**.
- Describe the **R0 → R1 → R2** flow, the concept of a *token family*, the `ACTIVE`, `ROTATED`, and `REVOKED` states, and reuse detection.
- Explain why, when an old refresh token is reused, the AS typically must invalidate the **active refresh token within the same family** under anti-replay policy.
- Design handling for **concurrency, retries, lost responses, and atomic transactions** to reduce race conditions and errors that issue two active tokens.
- Enforce refresh token binding to client/session, authorized scopes, and resources; distinguish confidential clients, public clients, and sender-constrained tokens.
- Protect refresh token storage, write audit logs without leaking credentials, implement revocation, test thoroughly, and respond to suspected token theft.

## 1. What is a refresh token used for?

In OAuth 2.0:

- An **access token** is used by the Resource Server (API) to verify permission to call the API. It can be a JWT or an opaque token and usually has a short lifetime.
- A **refresh token** is a credential issued by the **Authorization Server** (when policy permits) to the **client** to request new access tokens. A refresh token **must not be sent to a Resource Server as an access token**.
- A **client** can be a web app with a backend, a mobile app, a desktop app, or a workload. How client identity is proved and credentials are protected depends on the client type.
- The **AS** decides the grant, client binding, authorization scope, validity, and state of the refresh token; the **RS** has no responsibility to handle the refresh-token grant.

For example, an access token lives for 15 minutes to call the Orders API. While the user still has an authorized session, the client can use the refresh token at the **token endpoint** to request a new access token instead of sending username/password to the AS again.

```text
Authorization Server          Client             Orders API
        |                       |                    |
        |--- AT0 + R0 ---------->|                    |
        |                       |--- AT0 ----------->|
        |<-- R0 -----------------|                    |
        |--- AT1 + R1 ---------->|                    |
        |                       |--- AT1 ----------->|
```

In the diagram, the **AS returns tokens to the client**, and then the client presents the access token to the RS. Only the refresh token is sent back to the AS at the token endpoint.

### Differences in purpose and verification points

| Criterion | Access token | Refresh token |
| --- | --- | --- |
| Recipient | Resource Server identified via `aud`/contract. | Token endpoint of the issuing AS. |
| Purpose | Call APIs according to scopes and data permissions. | Request new access tokens within the valid authorization grant. |
| Format | JWT, opaque, or another AS-defined format. | Usually a random opaque string; may also have internal structure. |
| Lifetime | Typically short per API risk. | Can be longer, but bounded by maximum lifetime, inactivity timeout, and session policy. |
| State | JWTs can be verified locally or opaque tokens via introspection. | AS must manage usage conditions, client binding, and rotation/revocation when implemented. |
| Anti-theft | Scope/audience/TTL, mTLS/DPoP when appropriate. | Rotation or sender-constraining, secure storage, session/family control, and revocation. |

**Not every OAuth flow issues a refresh token.** For `grant_type=client_credentials`, RFC 6749 specifies that the AS **SHOULD NOT** include a refresh token in the response. Do not assume that having an access token means having a refresh token or that every client may request offline access.

## 2. Rotation: replacing the refresh token on every successful use

With **refresh token rotation**, the AS treats a refresh token as valid for **only one successful refresh**. Upon receiving `R0`:

1. The AS verifies that the token is active, belongs to the right client and session/grant, and has not expired.
2. The AS issues a new access token `AT1` and a **new refresh token `R1`**.
3. The AS marks `R0` as no longer usable for refreshing.
4. The client **replaces `R0` with `R1`** in secure storage.
5. The next refresh uses `R1` to obtain `R2`, never reusing `R0`.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Refresh Token Store
    C->>AS: POST /token: grant_type=refresh_token, R0
    AS->>DB: Check R0 ACTIVE, client, family, expiration
    DB-->>AS: R0 valid
    AS->>DB: Atomic: R0 -> ROTATED, create R1 ACTIVE
    DB-->>AS: Commit succeeded
    AS-->>C: access_token AT1 + refresh_token R1
    C->>C: Store R1 securely, stop using R0
    Note over C,AS: Next time present only R1 to get R2
```

**Rotation is not "extending R0"** by changing the expiration time on the same string. The primary goal is that each refresh produces a **new unpredictable credential**, the old credential is marked invalid, and the system retains enough lineage to detect reuse.

### Illustrative states

```text
Family F-17

R0: ROTATED  --replaced_by--> R1
R1: ROTATED  --replaced_by--> R2
R2: ACTIVE

Only R2 can be used for the next refresh.
R0 or R1 reappearing => suspected reuse/replay.
```

`ROTATED` does not mean `EXPIRED`: R0 may still be within its issued time window, yet **is rejected because it has been consumed**. By contrast, `EXPIRED` refers to reaching the end of validity time, while `REVOKED` reflects a policy-driven invalidation decision.

## 3. Token families and signs of theft

A **token family** is the chain of refresh tokens associated with **a single grant/authorization session** across rotations. When issuing R1 to replace R0, the AS stores that relationship or an equivalent state. This helps the AS distinguish:

- An **active** token that can be used to continue the session.
- A **rotated** token that can no longer be used to refresh.
- A **revoked/expired** token that has no right to refresh.
- An entire **family** that can be marked invalid when reuse is detected or when the user withdraws consent.

### Illustration: an attacker holds a copy of R0

```mermaid
sequenceDiagram
    autonumber
    participant C as Legitimate Client
    participant AS as Authorization Server
    participant A as Holder of copied R0
    C->>AS: Refresh using R0
    AS-->>C: Return AT1 + R1, R0 -> ROTATED
    A->>AS: Attempt to reuse R0
    AS->>AS: Detect R0 is already ROTATED
    AS->>AS: Revoke currently ACTIVE refresh token in family
    AS-->>A: invalid_grant (neutral message)
    C->>AS: Attempt to refresh with R1
    AS-->>C: invalid_grant (family invalidated)
    Note over C,AS: Client must re-authorize/re-login when appropriate
```

This is **reuse detection**: the AS does not necessarily know whether the second request came from an attacker or from a legitimate client encountering an error, but the **reappearance of a consumed token** is a risk signal. Under the replay-detecting rotation model described in OAuth 2.0 Security Best Current Practice (RFC 9700), the AS maintains token relationships and can invalidate active refresh tokens belonging to the family upon detecting reuse.

**Why revoke R1 even if R1 was never exposed?** Because the AS cannot be sure which party holds the latest refresh token in the chain. If the attacker used R0 before the real client, the attacker may have received R1; when the real client resubmits R0, the exact same reuse signal appears. To avoid continuing to grant access to an unknown party, a strong defensive policy **closes the entire family**, forcing the client to re-authenticate/re-authorize.

### What rotation detects and what it does not detect

| Scenario | Automatically detected by rotation? |
| --- | --- |
| Old token copy R0 is used **after** R0 has rotated. | Reuse can be detected if the AS retains state/lineage of old tokens. |
| Attacker uses R0 before real client, then real client uses R0. | AS can detect reuse when real client presents the consumed token, but cannot be certain who the attacker is. |
| Attacker steals latest R1 and client never refreshes again. | **Not necessarily detected**; there may be no reuse event to observe. |
| Attacker holds both refresh token and sender-constrained key material. | Rotation/token binding may be insufficient; key and session compromise handling is required. |
| Access token `AT1` is copied and reused at the intended RS. | **Not directly**; rotation protects the refresh-token flow, not access token replay prevention. |
| AS immediately deletes all traces of R0 after rotation. | Hard to detect R0 reuse; need a strategy retaining references/state long enough. |

**Do not confuse `jti` with automatic replay protection.** If a refresh token is a JWT with a `jti`, the AS still needs single-use state or an equivalent mechanism. A valid JWT signature only proves the content was created with a trusted key, **not that the token has not been consumed**.

## 4. Practical refresh flow and token endpoint responses

A confidential client that has authenticated with the AS sends a refresh token to the OAuth token endpoint:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <encoded-registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<R0>
```

Client authentication here is only an **example for confidential clients**. For public clients (mobile, native, SPA), you must not assume the client can safely hold a shared `client_secret`; the AS must apply client binding, PKCE in the authorization flow, and refresh token protections appropriate to the profile/client classification.

If the request succeeds and policy enables rotation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<R1>",
  "scope": "orders:read"
}
```

**Mandatory client requirement:** After receiving a successful response, store `R1` using a secure mechanism and **do not reuse `R0`**. The JSON response is illustrative only; tokens in angle brackets are placeholders, not real credentials.

For a refresh token that is invalid, expired, revoked, does not belong to the client, or was reused, the token endpoint usually returns the OAuth `invalid_grant` error (HTTP 400 per RFC 6749):

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

Returning a neutral message avoids turning the endpoint into an **oracle** for attackers to distinguish which tokens exist, which subjects have sessions, or which tokens were stolen. Internal systems still need detailed classification such as `REUSED_ROTATED_TOKEN`, `CLIENT_BINDING_MISMATCH`, or `EXPIRED_REFRESH_TOKEN` in protected telemetry.

**Note:** a **client** authentication error may be `invalid_client` (with HTTP status and `WWW-Authenticate` appropriate to the authentication method); do not lump all grant errors into `invalid_client`. If the AS cannot reach the state store due to an infrastructure outage, it must **fail closed**, not fabricate a conclusion that the token was reused.

### Refresh does not automatically expand scope

Suppose the initial grant only issued `orders:read`. The client sending:

```text
grant_type=refresh_token
refresh_token=R0
scope=orders:read orders:admin
```

does not allow the client to self-escalate to `orders:admin`. Per RFC 6749, the scope requested during refresh **must not include scopes not originally granted**; if scope is omitted, the AS uses the originally granted scope, potentially applying further restrictive policies. The AS must also check consent status, subject, client, and resource. **Rotation replaces credentials**, it does not create new authorization sources.

## 5. State that must be stored at the Authorization Server

An illustrative design for a refresh token store:

| Field | Example | Purpose |
| --- | --- | --- |
| `family_id` | `fam-7d12` | Links generations belonging to one grant/session. |
| `token_ref` | `hmac:v3:...` | Safe lookup reference, not the raw refresh token. |
| `generation` | `3` | Generation within the family, aiding audit and ordering. |
| `status` | `ACTIVE`, `ROTATED`, `REVOKED` | Current single-use state. |
| `replaced_by_ref` | `hmac:v3:...` | Links to successor token to detect reuse of old tokens. |
| `issuer` | `https://identity.example.com` | Issuing AS, anchored to trust boundary. |
| `client_id` | `sales-portal` | Binding to the issued client. |
| `subject_ref` | `user-42` | User/authorization reference when present; do not assume a user is always present. |
| `authorized_scopes` | `orders:read` | Maximum boundary of the grant/token family per policy. |
| `authorized_resources` | `api://orders` | Resources permitted by the AS; do not escalate audience on refresh. |
| `issued_at` / `expires_at` | UTC timestamp | Timestamps for the specific token generation. |
| `family_absolute_expiry` | UTC timestamp | Maximum lifetime limit of the family/grant. |
| `last_used_at` | UTC timestamp | Basis for inactivity timeout, if applicable. |
| `sender_key_binding_ref` | Secure key/cert reference | Sender-constraining binding when supported by profile. |
| `revoked_at` / `reason_code` | Timestamp/event code | Supports incident response and auditing. |

This is a **suggested implementation schema, not a mandatory RFC schema**. Depending on the AS, separate token records with a family table, session/consent state, or signed token identifiers plus family state may be used. The logical requirement is that the AS must know **which refresh token is still allowed to be used** and **whether an old token belongs to a family that must be invalidated**.

### Protecting tokens in the data store

Do not store refresh tokens in plaintext if the architecture does not strictly require it. With high-entropy random opaque tokens, a **reference hash/HMAC** can be stored and the raw string kept only transiently to return to the client. For sensitive bindings or audits, use an HMAC with a dedicated key, rotate keys safely, and enforce database access controls.

```text
client presents R0
    |
    v
token_ref = HMAC_SHA256(audit_or_lookup_key, context || R0)
    |
    v
lookup refresh_token_record by token_ref
```

This expression is **conceptual**; in implementation, each component must be encoded with clear lengths/delimiters to avoid ambiguity, with dedicated key management and constant-time comparison. **Do not use this same HMAC key as the access token signing key**, do not log `R0` or easily correlatable public hashes, and do not use low-entropy values as tokens.

An AS may need a different mechanism to manage structured refresh tokens, but **even if a token has a valid signature, rotation state must still be checked**. Do not allow a JWT refresh token with a valid `exp` to be used multiple times simply because signature verification succeeds.

## 6. Atomicity: only one refresh succeeds

The most critical issue in distributed implementations is **two requests using the same R0 arriving nearly simultaneously**. If both read `R0.status = ACTIVE` and independently issue `R1a` and `R1b` before updating state, the AS may create **two active branches**—breaking the single-use principle and undermining replay detection.

### Unsafe sequence

```text
Request A: reads R0 -> ACTIVE
Request B: reads R0 -> ACTIVE
Request A: creates R1a
Request B: creates R1b
Request A: marks R0 ROTATED
Request B: marks R0 ROTATED
Result: both R1a and R1b may be accepted
```

### Transactional sequence

One approach is **row/family locking** or **compare-and-swap with state verification**:

```text
BEGIN TRANSACTION
  Identify R0 and family F from protected token_ref
  Lock F/R0 (or UPDATE ... WHERE status = 'ACTIVE')
  Verify R0 ACTIVE, F ACTIVE, client binding, and expiration
  Generate high-entropy R1
  Mark R0 ROTATED, record link R0 -> R1
  Insert R1 ACTIVE and update F's active_token_ref
  Write outbox/audit metadata if applicable
COMMIT
Only after successful commit return AT1 + R1 to the client
```

For implementations using optimistic concurrency, the AS must verify the number of rows actually updated rather than assuming the update statement succeeded. Enforce **at most one active refresh token at a time per family** via constraints, locks, or equivalent logic.

### Illustrative Java pseudocode

```java
// Pseudocode: class/method names do not belong to a specific framework.
RefreshResult rotate(String rawRefreshToken, AuthenticatedClient client) {
    String ref = secureTokenReference(rawRefreshToken);

    // Transaction and row/family lock must actually be enforced by the DB.
    RefreshDecision decision = transaction.execute(() -> {
        RefreshRecord record = repository.findByReferenceForUpdate(ref)
            .orElseThrow(InvalidGrantException::new);
        TokenFamily family = repository.lockFamily(record.familyId());

        requireBoundToClient(record, family, client);
        requireGrantActive(family);
        requireNotExpired(record, family, clock.now());

        if (record.status() == ROTATED) {
            repository.revokeActiveTokensInFamily(family.id());
            audit.outboxReuseDetected(family.safeReference(), client.id());
            // Return domain result so transaction COMMITS the revocation.
            return RefreshDecision.rejectedInvalidGrant();
        }
        requireStatus(record, ACTIVE);

        // Mint credentials with approved scopes/audience, never widen grant.
        MintedCredentials next = issuer.mintNewPair(
            family.subject(), family.clientId(),
            family.effectiveScopes(), family.effectiveResources()
        );

        repository.markRotated(record.id(), next.safeRefreshReference());
        repository.insertActiveRefresh(
            family.id(), next.safeRefreshReference(), record.generation() + 1,
            next.refreshExpiry()
        );
        repository.updateActiveTokenReference(family.id(), next.safeRefreshReference());
        audit.outboxTokenRotated(family.safeReference(), record.generation() + 1);

        return RefreshDecision.issued(next);
    });

    // Only after transaction COMMIT build HTTP response or public error.
    if (decision.isRejected()) {
        throw new InvalidGrantException();
    }
    return decision.toRefreshResult();
}
```

**Transaction warning:** If the code **throws an exception inside the transaction right after revoking**, the framework may roll back the revocation itself. The example above therefore returns `RefreshDecision.rejectedInvalidGrant()` so the transaction commits first, and then throws the public `invalid_grant` HTTP error outside. This is only pseudocode: ensure the real transaction method **commits when returning a domain result**, handles commit failures, and only emits credentials after commit. Token generation, state persistence, and response emission must also handle errors/rollbacks accordingly.

General rule: **revocation due to reuse must be durably persisted**, not left at the mercy of an exception rolling back all changes. When running multiple AS instances, locks and state data must share a single consistent source; synchronizing solely with an in-memory mutex inside one process does not solve cross-node races.

## 7. Two types of races: parallel refreshes and lost responses

Rotation creates a specific operational challenge: **non-malicious** situations can also cause R0 to reappear.

### 7.1. Multiple simultaneous refresh requests

An SPA with multiple tabs or a mobile app with concurrent requests:

```text
Tab A: AT0 expired -> sends R0
Tab B: AT0 expired -> sends R0

AS: A succeeds -> R1
AS: B uses already-ROTATED R0 -> reuse signal
```

With a strict reuse detection policy, request B **may trigger revocation of the family's R1**, forcing the user to log in again. This is a security-versus-UX tradeoff that must be recognized, not a reason to disable reuse detection altogether.

**Reducing client-side races:**

- Use a **single-flight** mechanism: only one refresh request runs at a time per session/client instance.
- Other API requests wait on the same refresh result instead of independently sending R0.
- Across multiple tabs or multiple processes, use a platform-appropriate coordination mechanism; single-flight within one tab is not sufficient for every environment.
- When refresh succeeds, update the new token sequentially and synchronously; avoid overwriting R1 with stale R0 data from a slow callback.
- Upon receiving `invalid_grant` or a session-invalidation signal, stop retrying R0 and trigger the appropriate re-login/re-authorization flow.

### 7.2. AS returns new tokens but the client does not receive them

```text
AS: R0 -> ROTATED, R1 ACTIVE, commit
AS: sends AT1/R1
Network: response lost
Client: only has R0 left, retries with R0
AS: sees reuse of R0
```

In strict rotation, the AS **cannot know for sure** whether the retry is a legitimate client retry or an attacker using an old token. One safe option is to detect reuse, revoke the family, and force client re-authorization. Therefore, clients and UX must plan for lost-session scenarios.

Some systems implement **retry idempotency**, a very narrow grace window, or controlled duplicate-request handling to reduce false positives. However, the tradeoffs must be understood:

| Strategy | Benefits | Risks/conditions |
| --- | --- | --- |
| **Strict single-use** | Easy to reason about: R0 cannot be used after rotation; reuse can revoke the family. | Concurrent refreshes or lost responses may force users to log in again. |
| **Client single-flight + strict server** | Reduces parallel refreshes without loosening token policy. | Does not completely solve lost responses or multiple devices improperly sharing credentials. |
| **Strictly bound idempotency** | Can handle retries of the same logical request. | AS must verify retry identity, bind client/session, and protect the new response payload; must not allow unlimited R0 use. |
| **Grace/overlap window** | Reduces errors from closely spaced requests. | Weakens replay detection during that window; must be thoroughly threat-modeled and tested. |

**There is no mandatory "grace period" across providers.** If a grace window is chosen, bound its duration, usage count, and context by policy; do not write a rule like "accept R0 for 30 seconds" as a universal security standard. For systems requiring strong replay detection, **prefer strict rotation and client-side retry handling**.

## 8. Binding refresh tokens to client, grant, and resources

Rotation is only one layer. The AS must also ensure a **refresh token is used only within its issued context**:

1. **Client binding:** the refresh token is bound to `client_id` and must be presented by the appropriate client. Confidential clients must also authenticate using an AS-permitted mechanism.
2. **User/grant binding:** for delegated access, the refresh token is bound to the subject's grant/consent/session; disabled users or revoked consent must be checked on refresh.
3. **Scope/resource binding:** refresh does not mint new permissions. The AS issues scopes and audiences only within the original grant and current policy.
4. **Time limits:** check token lifetime, inactivity expiry, and family/session limits. Rotation **must not defeat the purpose of absolute expiry** if policy sets a maximum cap.
5. **Sender binding if present:** when a refresh token is bound to a client key/certificate, the AS must properly verify proof of possession on the refresh request.
6. **Revocation:** logout, password change, suspected theft, or consent withdrawal may cause the AS to revoke the family/session per policy.

For example, `R0` is bound to `sales-portal`, `aud=api://orders`, and grant `orders:read`. On refresh:

```text
Current client:           sales-portal
Original grant:           orders:read
Original audience/resource: api://orders
Request:                  asks for orders:read + orders:admin at api://billing

Result: Must not escalate scope/resource;
AS must reject or restrict per grant and applicable policy.
```

**Client Credentials grant has no end user by default.** An access token issued to a service principal does not turn a service refresh token into a user-impersonating token. When acting on behalf of a user is required, use an appropriate delegation/authorization model.

## 9. Public clients, confidential clients, and sender-constrained tokens

According to OAuth 2.0 Security Best Current Practice (RFC 9700), for **public client refresh tokens**, the AS should use **refresh token rotation or sender-constrained refresh tokens** to detect/mitigate replay as required by the profile. The two approaches are not mutually exclusive and can be combined depending on the threat model.

| Client | Notable risks | Appropriate controls |
| --- | --- | --- |
| **Backend confidential client** | DB/secret exposure, logs, weak token store implementation, or unauthorized internal access. | Strong client authentication, server-side storage, rotation/revocation, access controls on token store. |
| **Mobile/native public client** | Lost device, malware, or token extraction from memory/storage. | Platform secure storage, authorization code with PKCE, rotation or sender-constraining as supported by AS. |
| **Browser SPA public client** | XSS, malicious extensions, storing tokens in JavaScript-accessible storage. | Avoid storing refresh tokens in localStorage when better options exist; consider BFF, protected cookies, rotation/TTLs, and XSS/CSRF defenses. |
| **Browser with BFF (Backend for Frontend)** | Browser holds session cookie while tokens remain server-side; CSRF/session hijacking risks. | `HttpOnly`, `Secure`, context-appropriate `SameSite` cookies, CSRF protection, session binding, rotation at BFF. |

**PKCE protects the authorization code flow**; it does not replace protecting the refresh token after issuance. Similarly, using HTTPS is mandatory in secure deployments, but does not solve every case where tokens leak via logs, XSS, or compromised devices.

### Sender-constrained refresh tokens

- **mTLS** (RFC 8705): the AS can bind tokens to a certificate/key and verify when the client presents the token per supported profile.
- **DPoP** (RFC 9449): binds tokens to a client key and verifies proof on requests per profile. Must be properly supported at the token endpoint if applied to refresh.
- **Rotation**: replaces tokens and tracks reuse of old tokens.

Sender-constraining prevents an adversary who only **copies the raw token string** from using it without the key; it does not protect when both the key and token are stolen. A system using DPoP/mTLS must still verify issuer, client binding, expiration, scope/resource, and grant policy.

## 10. From refresh token rotation to revocation and logout

### 10.1. Revoking one token vs. revoking an entire family

Distinguish between:

- **Rotate R0 → R1:** R0 is no longer usable to refresh; R1 may be active.
- **Revoke R1:** invalidates the active token; depending on policy, may revoke the entire family.
- **Revoke family:** all refresh tokens in the family can no longer be used to issue new tokens, including the current one.
- **Revoke grant/session:** may affect multiple families or corresponding authorization rights, depending on AS data.
- **Revoke access token:** a separate matter; old JWT access tokens may still be accepted by RS until `exp` if additional denylist/state checks are lacking.

OAuth 2.0 **Token Revocation** (RFC 7009) defines an endpoint for clients to ask the AS to revoke tokens. The specific impact on related tokens and when the RS notices the change depend on token format, AS policy, and the RS's verification mechanism.

### 10.2. Logout and changed permissions

When a user logs out, changes their password, or an admin removes permissions, the AS should have an appropriate policy to stop issuing new tokens from old refresh tokens. However, **deleting the refresh token on the client does not mean the AS has revoked it**; the client must invoke the appropriate revocation/logout mechanism and the AS must update state.

If the current access token is a self-contained JWT, even if the refresh family has been revoked, the Resource Server **does not automatically know** the old JWT must be rejected immediately. To achieve near-real-time revocation, short TTLs, introspection/session state, or corresponding denylists/dynamic policies can be used.

**Do not push refresh tokens down to Resource Servers to check logout.** RS receives access tokens and validates them per contract; the AS manages refreshing, families, and revocation.

## 11. Safe auditing and reuse monitoring

A good rotation system needs auditing to distinguish operational errors from suspected theft, without turning logs into a credential store.

Example internal event:

```json
{
  "schema_version": 1,
  "event_type": "REFRESH_REUSE_DETECTED",
  "event_id": "evt-dc97b1",
  "occurred_at": "2027-01-15T11:00:00Z",
  "issuer": "https://identity.example.com",
  "client_id": "sales-portal",
  "family_ref": "fam-ref-291e",
  "used_generation": 0,
  "current_generation": 1,
  "outcome": "FAMILY_REVOKED",
  "correlation_id": "req-8b391d"
}
```

This is a **custom illustrative schema**, not an RFC-mandated event. Do not log `refresh_token`, `access_token`, `Authorization` headers, passwords, client secrets, raw DPoP proofs, full session cookies, or private keys.

| Signal | What might it indicate? | Appropriate action |
| --- | --- | --- |
| Many `invalid_grant` errors from the same client/device group. | Expired tokens, client using stale token, misconfiguration, or attack behavior. | Analyze cause from safe metadata; do not automatically attribute to intrusion. |
| `REFRESH_REUSE_DETECTED`. | A consumed token was re-presented, possibly replay or retry/race. | Revoke per policy, attach correlation ID, alert by risk level, re-login UX. |
| Multiple refresh failures due to client binding. | Token brought to another client or client authentication bug. | Block, audit, check configuration or signs of compromise. |
| Unusually high refresh frequency or from multiple locations in a short window. | Client retry storm or unauthorized credential usage. | Rate limit, investigate using verified context; avoid treating a single IP as proof. |
| Revoked token family repeatedly presented. | Client failed to clear state, malware, or replay. | Issue no tokens, apply monitoring, do not leak family status to attacker. |

**Remember:** a self-declared `client_id` in an unauthenticated request is not a verified identity. When logging client authentication failures, distinguish `claimed_client_id` from `authenticated_client_id` if needed. Audit logs must have appropriate retention and read permissions.

## 12. Common implementation mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Re-issuing the same R0 on every refresh. | No single-use rotation; exposed token can keep refreshing. | Issue a new credential on every refresh and invalidate the consumed token. |
| Marking R0 rotated then immediately deleting all traces. | Cannot detect R0 reuse and related family. | Keep tombstones/references long enough for replay detection policy. |
| Allowing two concurrent R0 requests to create R1a/R1b. | Produces two active tokens, complicating compromise detection. | Transactions/locks/CAS and a one-active-token-per-family invariant. |
| Revoking family inside transaction then throwing exception causing rollback. | Revocation state is not saved; reused token remains usable. | Commit revoke/reuse state before generating error response. |
| Client always retries R0 on HTTP timeout. | Already-consumed R0 may be flagged as reuse, invalidating session. | Single-flight, clear retry policy, and re-authorization UX; idempotency if safely designed. |
| Uncontrolled wide "grace window". | Replay window stays open despite token rotation. | Strict policy or tightly bounded overlap with threat modeling. |
| Not binding refresh token to client/grant. | Credential usable by another client or requests permissions beyond grant. | Client binding, scope/resource constraints, and session/consent checks. |
| Allowing refresh to expand into `admin`. | Privilege escalation beyond original authorization. | Validate granted scope and current policy at AS. |
| Rotating refresh tokens while omitting absolute lifetime limit. | Sessions can persist forever through continuous activity. | Enforce absolute/inactivity limits per policy. |
| Storing plaintext refresh tokens in logs/analytics. | Anyone with log access can use valid credentials. | Redaction and safe references; protect DB/storage. |
| Sending refresh tokens to Resource Server. | Exposes credential able to mint new tokens; protocol violation. | Present refresh tokens only at AS token endpoint. |
| Assuming revoking a refresh family immediately cancels JWT access tokens. | Old AT remains usable at RS until expiration. | Short TTLs and state/denylist/introspection when needed. |
| Using a static `client_secret` in an SPA as "client authentication". | Secret is not actually secret in a public client. | Use public-client flows and protections aligned with client classification. |

## 13. Mandatory test scenarios

Assume the AS issues 15-minute access tokens, and the refresh token family uses single-use rotation with reuse detection; timestamps and identifiers are examples.

| Scenario | Expected result |
| --- | --- |
| Refresh with ACTIVE R0, valid client, valid grant. | Issue AT1 + new R1, R0 → ROTATED, R1 → ACTIVE, commit atomically. |
| Subsequent refresh with ACTIVE R1. | Issue AT2 + R2, R1 → ROTATED; R2 is the sole active token. |
| Reuse R0 after R1 was issued. | Detect reuse, reject with `invalid_grant`, revoke active family token per policy. |
| Attacker uses R0 first, real client presents R0 later. | Reuse detected on later presentation; revoke family to avoid trusting the wrong holder. |
| Two R0 requests arrive concurrently at two AS nodes. | Must never create two active branches; at most one refresh succeeds, the other is handled by reuse policy. |
| DB rollback while preparing rotation. | Do not return uncommitted new tokens and leave no half-updated state. |
| Transaction detects reuse and returns error. | Family **revoked state stays committed**, not rolled back by an exception. |
| AS commits R0→R1 but HTTP response is lost. | Client cannot keep using R0 as unrotated; retry behavior follows policy, potentially requiring re-login. |
| Refresh token expired or family past absolute TTL. | Reject with `invalid_grant`, do not reset lifetime indefinitely. |
| Refresh token belonging to client A presented by client B. | Reject per client binding, issue no access token. |
| Refresh requests scope beyond granted permissions, e.g., `orders:admin`. | Do not escalate permissions; reject or handle per `invalid_scope`/grant policy. |
| User revoked consent or account locked. | Issue no new tokens, update grant/family state per policy. |
| Reuse occurs after access token AT1 was issued. | Block further refreshes; AT1 may remain valid until `exp` if RS has no extra revocation mechanism. |
| Refresh token and DPoP proof do not share the same key binding. | Reject per DPoP profile, do not fall back to treating as an unbound bearer token. |
| Raw refresh token appears in exceptions/logs/traces. | Test fails; redaction configuration must be fixed before deployment. |

### Reasoning exercises

**Question 1.** If a client refreshes using R0 and receives R1, why should it not keep storing R0 "just in case R1 fails"?

**Question 2.** In the family model R0 → R1 → R2, what happens when the AS receives R0 again?

**Question 3.** Why is checking only `exp` and the signature of a JWT refresh token insufficient to enforce rotation?

**Question 4.** What error do two tabs simultaneously refreshing R0 cause, and how does single-flight help?

**Question 5.** The AS committed R1, but the client lost the response. Why might retrying R0 be treated as replay?

**Question 6.** If the AS has revoked a refresh family, must an unexpired JWT access token necessarily be rejected immediately by the RS?

**Question 7.** Does rotation stop an attacker who possesses the **latest active token** if the client never refreshes again?

**Question 8.** Why does sender-constraining via mTLS/DPoP not replace checking grant/client/scope during refresh?

**Question 9.** If pseudocode revokes a family and then throws an exception causing transaction rollback, what security incident could occur?

**Answer hints:**

1. R0 has been consumed; reusing it generates a reuse signal and may revoke the family. It should be replaced securely with R1.
2. R0 is no longer active; the AS detects an old token being re-presented, rejects it, and may revoke R2 to limit risk.
3. A token with valid remaining time and signature may already be ROTATED; single-use state is required.
4. Both requests may send R0; one succeeds, causing the other to be flagged as reuse. Single-flight reduces concurrent refreshes.
5. The server already replaced R0 with R1, so the retry uses a consumed credential; the AS cannot tell whether it is a legitimate retry or an attacker.
6. No; a self-contained JWT may still be accepted by the RS until `exp` without additional state checks.
7. Not necessarily; if no reuse occurs, rotation alone cannot detect an already-captured active token.
8. Key proof verifies the sender, but does not prove the token is still active, matches the client/grant, or is authorized for new scopes.
9. The family could remain ACTIVE after the error, allowing continued use of tokens that should have been invalidated.

## 14. Implementation checklist

- [ ] Identify which grants/clients/subjects/resources should receive refresh tokens; do not assume every OAuth flow has a refresh token.
- [ ] Enforce **single-use**: R0 → ROTATED when issuing R1; only one active refresh token per family.
- [ ] Maintain token generation/tombstone lineage long enough to detect re-presented consumed tokens.
- [ ] When reuse is identified, revoke the active family per policy; **ensure the transaction commits the revocation**.
- [ ] Use transactions/row locks/CAS across multiple AS nodes to prevent two active branches on concurrent refreshes.
- [ ] Client uses single-flight and replaces refresh tokens safely; handle lost responses, retries, and `invalid_grant` clearly.
- [ ] Do not relax grace/retry idempotency without assessing token replay risks and bounding the window.
- [ ] Bind refresh tokens to client, grant, and user/consent when applicable; prevent scope or audience escalation beyond authorization.
- [ ] Define clear absolute lifetime, inactivity timeout, TTL, and logout/revocation policies.
- [ ] For public clients, use rotation or sender-constrained refresh tokens per RFC 9700 and deployment profile; consider combining defenses.
- [ ] Store refresh tokens in platform-appropriate secure storage; do not log raw tokens, secrets, proofs, or full `Authorization` headers.
- [ ] Log rotation/reuse/revocation events via safe references; monitor anomalies without automatically attributing a single retry to an attacker.
- [ ] Distinguish refresh family revocation from the validity of already-issued access tokens at Resource Servers.
- [ ] Test the happy path, concurrent refreshes, replay from old tokens, rollback/commit behavior, network response loss, client binding, expiry, scope escalation, and log redaction.

## Foundational references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** refresh token grant, token responses, client binding, and scope limits at the token endpoint.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** recommendations on refresh token protection, replay detection, rotation/sender-constraining, and authorization scope.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation mechanism at the AS and related impacts.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking opaque access token state at Resource Servers.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS and certificate-based token binding per profile.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof of key possession and token binding where supported.
- **RFC 7519 — JSON Web Token (JWT):** claims, expiration, and why a valid signature does not replace rotation state.

**Remember:** **Refresh token rotation = issuing a new refresh token and preventing the old token from refreshing again**. To meaningfully reduce replay, the AS must maintain **token families and state**, process refreshes **atomically**, detect consumed tokens being re-presented, and enforce an appropriate **family revocation** policy. Rotation does not replace secure storage, client binding, scope/TTL limits, sender-constraining, or access token revocation checks at Resource Servers.
