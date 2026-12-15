# Session or User Versioning to Invalidate a Group of Tokens

## 1. Why Are Token Versions Needed?

JWTs are typically self-contained credentials: resource servers can validate signatures and claims like `exp`, `iss`, and `aud` without querying the Authorization Server (AS) on every request. While this reduces dependence on a centralized session store, it creates a problem: once issued, signed tokens remain accepted until expiration, even if the user logs out, changes their password, or has their account locked.

When many tokens need to be invalidated at once, a system can use a **token version** or **session version**. Each token carries the version value active at issuance. To revoke a group of tokens, the server increments the current version in the authoritative datastore. Older tokens carrying a lower version no longer match and are rejected.

Example:

- Alice holds three access tokens and two refresh tokens issued with `token_version = 4`.
- Alice changes her password, and the system increments her account version to `5`.
- Tokens carrying version `4` are rejected on their next verification check.
- New tokens are issued with version `5` only after authentication/authorization allows it.

This pattern enables group revocation without storing a separate `jti` for every token. In return, each verification must read or check current version state, directly or via cache. Consequently, JWTs using version checks are no longer purely stateless.

## 2. Two Commonly Used Version Scopes

There is no universal standard JWT claim named `token_version` or `session_version` shared across all systems. These are typically private application profile claims. Clearly define scope, data type, and where the authoritative value is stored.

### User/Account-Level Version

A field like `token_version` is persisted on the user record. All tokens for that user carry the same value at the time of issuance.

Example payload:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-4821",
  "aud": "orders-api",
  "token_version": 4,
  "iat": 1893450000,
  "exp": 1893450900
}
~~~

When the server increments `token_version` from `4` to `5`, every user token with version `4` becomes invalid under the version-checking policy.

This scope fits when revoking all login sessions of an account, such as when:

- The user changes or resets their password.
- The account is locked, disabled, or suspected of compromise.
- An administrator forces a global logout across all devices.
- Account privileges or security posture change under a policy requiring revocation of old credentials.

The drawback is that the user cannot keep an active session on Device A while logging out only Device B if only an account-wide version exists.

### Login-Session-Level Version

If a single session or the group of tokens from one login must be revocable independently, create a dedicated session record. Each token carries that session's identifier and version.

Example payload:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-4821",
  "aud": "payments-api",
  "session_id": "sess-7d2f91",
  "session_version": 2,
  "iat": 1893450000,
  "exp": 1893450900
}
~~~

The server persists matching state:

~~~json
{
  "session_id": "sess-7d2f91",
  "user_id": "user-4821",
  "session_version": 2,
  "status": "active"
}
~~~

When the user logs out one device, the server increments `session_version` or marks the session revoked. Access tokens and refresh tokens bound to that session are rejected, while sessions on other devices can continue.

`session_id` must be an unpredictable, system-wide unique identifier and must never be used as a secret replacing authentication. It merely locates the right session record; token signatures and other validations remain mandatory.

### Scope Comparison

| Mechanism | Where is current state stored? | On increment/revocation | Affected token scope |
| --- | --- | --- | --- |
| User token version | User/account record | Increment user's version | All tokens of that user |
| Session version | Per-session record | Increment version or revoke session | Tokens belonging to one session |
| Token family state | Refresh-token family record | Revoke family or mark reuse | Tokens in a specific refresh chain |
| `jti` denylist | List of revoked token IDs | Add one `jti` | One specific token |

These mechanisms can be combined. For example, check user version for account-wide revocation, session version for single-device logout, and refresh-token families to detect refresh token reuse.

## 3. Data Model and Claims

A simple design can use two record types:

~~~sql
CREATE TABLE user_security_state (
    user_id             VARCHAR(128) PRIMARY KEY,
    token_version       BIGINT NOT NULL,
    account_status      VARCHAR(32) NOT NULL,
    updated_at          TIMESTAMP NOT NULL
);

CREATE TABLE login_session (
    session_id          VARCHAR(128) PRIMARY KEY,
    user_id             VARCHAR(128) NOT NULL,
    session_version     BIGINT NOT NULL,
    status              VARCHAR(32) NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    expires_at          TIMESTAMP NOT NULL,
    revoked_at          TIMESTAMP NULL
);
~~~

This is an illustrative schema. A system may use a different database, key-value store, or session service; what matters is updating version state atomically and looking it up for the exact user/session.

When issuing a JWT, the AS reads current state and embeds the version into claims:

~~~text
userState = loadCurrentUserSecurityState(userId)
session = createOrLoadLoginSession(userId)

claims = {
    sub: userId,
    token_version: userState.tokenVersion,
    session_id: session.id,
    session_version: session.version,
    iss: configuredIssuer,
    aud: requestedAudience,
    iat: now,
    exp: now + accessTokenLifetime
}

return signJwt(claims, configuredSigningKey)
~~~

The claim names above are private application claims. Issuers and verifiers must agree on names, data types, and semantics in the token profile. Never use a single version claim with inconsistent meanings across APIs.

### Data Types and Values

- Versions should be non-negative integers with a well-defined range.
- Reject string `"4"`, float `4.0`, booleans, or objects where the profile requires an integer.
- Never default a missing claim to `0` when the profile mandates a version.
- Never allow clients to supply or increment versions.
- Never decrement versions, reuse old values, or reset to `0` when deleting and recreating an account.
- Versions are not secrets and do not replace signatures, session identifiers, or credentials.

If tokens issued prior to rolling out versioning must be supported, define an explicit migration policy with a clear cutoff timestamp. Never silently treat missing-version tokens as matching the current version.

## 4. Workflow for Verifying Versioned Tokens

The version inside a JWT is trustworthy only after the token passes signature verification using a trusted key. Never read `sub`, `token_version`, or `session_id` from an unverified token to decide which session is accepted.

Workflow for an access token:

1. Parse the token per profile and size limits.
2. Verify the signature using an allowlisted algorithm and trusted key.
3. Validate `iss`, `aud`, `exp`, `nbf`, token type, and mandatory claims.
4. Read `sub` and `token_version` from verified claims.
5. Load current security state for that exact user.
6. Reject if the user does not exist, is locked, or has a status disallowing login.
7. Compare the token's version with the current version per exact profile rules.
8. If using session versioning, look up the session, verify it belongs to the right user, confirm it is active/unexpired, and match its version.
9. Create the authenticated context and perform authorization only after every step passes.

~~~mermaid
flowchart TD
    A["Receive JWT"] --> B["Verify signature and token profile"]
    B --> C{"Token and claims valid?"}
    C -- No --> X["Reject"]
    C -- Yes --> D["Read verified sub and token_version"]
    D --> E["Read current user state"]
    E --> F{"Account active and version matches?"}
    F -- No --> X
    F -- Yes --> G{"Profile requires session version?"}
    G -- No --> H["Proceed to authorization"]
    G -- Yes --> I["Read session by session_id"]
    I --> J{"Session active, owned by user, and version matches?"}
    J -- No --> X
    J -- Yes --> H
    H --> K["Allow request processing per scope/role"]
~~~

### Exact Match or Less-Than Comparison?

Two common conventions exist:

- **Exact match:** accept when `token_version == current_token_version`.
- **Minimum version:** accept when `token_version >= minimum_accepted_version`, with issuance rules guaranteeing no arbitrary future-version tokens can be minted.

Exact match is generally simpler to reason about and fits an epoch counter incremented on every revocation. Minimum version can help in certain migration or distributed issuance models, but requires strict policies to prevent abnormally high-versioned tokens.

Never use `token_version >= current_version` casually if an issuer could mint future versions due to stale caches or synchronization bugs. For typical patterns, prefer exact match.

## 5. Invalidating All Tokens of a User

When logging out all devices or responding to an account incident, the server increments the user-level version atomically.

Example:

~~~sql
UPDATE user_security_state
SET token_version = token_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id;
~~~

Operational steps:

1. Authenticate the actor performing the action (user, administrator, or security workflow).
2. Update the version in the authoritative state store via an atomic operation/transaction.
3. Commit the change before reporting revocation complete.
4. Broadcast cache-invalidation events to resource servers/regions if caching is used.
5. Revoke refresh-token families/sessions per policy if they track separate state.
6. Log an audit event with user, reason, timestamp, and actor; never log raw tokens.
7. Older tokens are rejected at the next version check.

Example:

| Time | Account version | Token | Outcome |
| --- | ---: | --- | --- |
| Before revocation | 4 | Token A: version 4 | Valid if other checks pass |
| Before revocation | 4 | Token B: version 4 | Valid if other checks pass |
| After revocation | 5 | Token A: version 4 | Rejected |
| After revocation | 5 | Token B: version 4 | Rejected |
| After revocation and re-auth | 5 | Token C: version 5 | Valid if issued per policy |

Incrementing the version does not automatically make new tokens valid. The user must still pass authentication and authorization to obtain new tokens.

## 6. Invalidating Tokens of One Session or Device

When a user selects "log out this device" or an administrator needs to revoke a specific session, avoid incrementing the user-wide version if other devices should keep working.

One approach is incrementing the session's version:

~~~sql
UPDATE login_session
SET session_version = session_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE session_id = :session_id
  AND user_id = :user_id
  AND status = 'active';
~~~

Another approach is marking the session revoked:

~~~sql
UPDATE login_session
SET status = 'revoked',
    revoked_at = CURRENT_TIMESTAMP,
    updated_at = CURRENT_TIMESTAMP
WHERE session_id = :session_id
  AND user_id = :user_id
  AND status = 'active';
~~~

When checking a token, the server must verify that the session belongs to the exact `sub`. Never look up `session_id` alone and accept; if a session ID were mapped to another user due to a bug, wrong privileges could be granted.

Session versioning is helpful when a single session spans multiple access tokens or refresh tokens across renewals. Incrementing the version revokes the entire session's token group without tracking every individual `jti`.

## 7. Combining User Version and Session Version

A system can enforce both:

- `token_version` represents the account-level security epoch.
- `session_id` identifies a specific login instance.
- `session_version` represents that session's epoch.

A token is accepted only when:

~~~text
token.token_version == user.current_token_version
AND
session.status == "active"
AND
token.session_id == session.id
AND
session.user_id == token.sub
AND
token.session_version == session.current_session_version
~~~

As a result:

- Incrementing user version revokes tokens across all devices.
- Incrementing session version or revoking a session revokes tokens for one device/session.
- Revoking a refresh-token family stops a specific refresh chain upon detected reuse or compromise.

Not every system needs all three layers. Pick the granularity matching revocation needs, state-lookup cost, and operational complexity.

## 8. Refresh Tokens Must Respect Current Versions

If access tokens carry a version but the refresh endpoint ignores versions, a user can keep exchanging an old refresh token for new access tokens. That defeats group revocation.

During refresh:

1. Verify the refresh token via its appropriate mechanism; decoding alone is insufficient.
2. Validate issuer, audience/token type, expiration, and refresh-token family status.
3. Read the current user version and compare it against the refresh token's version.
4. If session-bound, verify the session is active and `session_version` matches.
5. If versions mismatch or the session is revoked, reject the refresh and handle the family per policy.
6. If valid, issue a new access token bearing the current version; apply refresh token rotation if required by the profile.
7. Persist the new refresh token state and invalidate the old token per rotation rules.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant DB as Security State Store
    C->>AS: Refresh token
    AS->>AS: Verify refresh token
    AS->>DB: Read user/session version and status
    DB-->>AS: Current version and active state
    AS->>AS: Compare token versions
    alt Version and session valid
        AS->>AS: Rotate refresh token if required
        AS-->>C: New access token with current version
    else Revoked or version mismatch
        AS-->>C: Reject refresh; apply family/session policy
    end
~~~

Never let a refresh request self-declare a new version. The incoming token's version must be verified and compared against server-managed current state.

## 9. Comparing Versioning With `jti` Denylists and Token Introspection

Versioning is a group-revocation technique; it does not replace every revocation mechanism.

| Mechanism | Revocation Granularity | Requires Online State Check? | Strengths | Limitations |
| --- | --- | --- | --- | --- |
| User token version | All tokens of a user | Yes, or cached | Simple account-wide revocation | Cannot revoke one device independently |
| Session version/status | Tokens of one session | Yes, or cached | Per-device/per-session logout | Requires session records and lookups |
| `jti` denylist | One specific token | Yes, or cached | Precise per-token revocation | Record count grows with number of revoked tokens |
| Token introspection | Token status at the AS | Request to AS or cached response | AS returns centralized status and metadata | Increases network/AS dependency |
| Short access token lifetime | Natural expiration over time | No lookup if signature/claims-only | Shrinks risk window and state overhead | Does not revoke immediately |

A system can combine these:

- Short-lived access tokens to limit exposure windows.
- User version for account-wide security events.
- Session version for single-device logout.
- `jti` denylist for individual compromised tokens needing targeted revocation.
- Introspection or centralized authorization for resources demanding near-instant revocation.

## 10. Caching, Consistency, and Revocation Latency

Querying the database on every request to compare versions can increase cost and load. Caching versions lowers load, but introduces a lag window: resource servers may keep seeing an old version after the server has incremented it.

Example:

1. Database updates version from `4` to `5`.
2. Resource Server A cached version `4` for 60 seconds.
3. Old tokens with version `4` may still be accepted by A until that cache expires.
4. Once the cache expires or receives an invalidation event, A reads version `5` and rejects the old token.

Therefore, cache duration is part of **revocation latency**, not merely a performance tuning knob.

Options:

- **Strongly consistent lookup:** read current state from a suitably consistent store on each verification. Lower revocation latency, higher load and infrastructure coupling.
- **Short-lived cache:** cache versions briefly. Maximum revocation delay approximates TTL plus propagation delay.
- **Event-driven invalidation:** emit events on version changes to evict node caches. Always pair with a fallback TTL in case events are lost.
- **Hybrid:** short cache plus event invalidation, plus authoritative lookups for high-risk actions.

### Multi-Region and Replica Lag

If a version write occurs in Region A while a resource server in Region B reads an out-of-sync replica, Region B may continue accepting old tokens. Define:

- Where the authoritative data source lives.
- What consistency level revocation operations require.
- How invalidation events propagate across regions.
- How to behave if a region loses connectivity to the state source.
- Maximum duration old tokens may still be accepted post-revocation.

Never advertise "instant logout" if caches, replicas, or in-flight requests can still observe stale state. Define and measure real revocation latency.

## 11. Race Conditions During Issuance and Revocation

Versioning must account for concurrent operations:

### Token Issuance Concurrent With Version Increment

Suppose the AS reads version `4`, then an admin increments it to `5`, and then the AS signs a token containing version `4`. That token will fail on the next check once resource servers observe version `5`. This is safe, though a freshly logged-in client might receive an unusable token.

To reduce errors:

- Read the version and create the session inside a transaction or suitably consistent operation.
- Optionally re-check the version right before completing issuance if workflows require.
- Ensure tokens are never minted from stale cached versions after a committed revocation event.
- Accept that tokens issued concurrently with a revocation may be rejected; clients must handle re-authentication requests.

### In-Flight Requests When Version Changes

A request may pass a version `4` check moments before the server increments to `5`, continuing execution past the revocation timestamp. Version checks do not automatically abort an already verified request.

For high-risk actions, re-check state inside the business transaction or right before commit. Not every request can be aborted mid-flight.

### Version Increments Must Be Atomic

Avoid unlocked read-modify-write patterns:

~~~text
current = readVersion(user)
writeVersion(user, current + 1)
~~~

Two concurrent requests can both read `4` and both write `5`, losing an increment. Use atomic increments, optimistic locking with retries, or transactions/row locks.

Versions must increase monotonically. Never reset or reuse versions when deleting and recreating accounts; use immutable user IDs and fresh security state epochs so old tokens can never accidentally match again.

## 12. Events That Should Increment Versions or Revoke Sessions

| Event | Typical Appropriate Scope | Notes |
| --- | --- | --- |
| User-initiated password change | User version or other sessions per policy | Some systems preserve the current session; must be explicitly specified |
| Password reset due to suspected compromise | User version and revoke all sessions/refresh families | Usually requires revoking all old credentials |
| Account locked/disabled | User status + user version | Do not rely solely on version if account is inactive |
| Single-device logout | Session status/version | Keeps other devices active |
| All-device logout | User version and revoke all sessions | Requires cache state synchronization |
| Refresh token reuse detected | Revoke token family or session; optionally increment user version depending on severity | Depends on AS policy |
| Critical role/permission change | Increment user version if tokens hold stale disallowed privileges | Or evaluate current permissions at the authorization layer |
| JWT signing key compromised | Handle per key/issuer-wide policy | User version cannot revoke tokens of all users signed by that key |
| User closes a specific session | Revoke session | No need to increment user-wide version |

Not every profile change warrants a version bump. Assess whether old tokens may keep previously granted claims and pick the narrowest revocation scope that satisfies security requirements.

## 13. Common Security Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Incrementing version without checking it at resource servers | Old tokens stay accepted until `exp` | Check versions in every verification path requiring group revocation |
| Checking version before verifying signature | Forged tokens can drive user/session lookups | Use claims only after signature and profile validation |
| Checking access tokens only, ignoring refresh tokens | Old refresh tokens keep minting new access tokens | Verify version and family state at the refresh endpoint |
| Using a user-wide version for single-device logout | Unintentionally logs out other devices | Use session version/status |
| Using session version without binding session to `sub` | Token could reference another user's session | Verify `session.user_id` matches verified subject |
| Defaulting missing version claims to `0` | Legacy or wrong-profile tokens might pass | Require claims per profile or handle migration explicitly |
| Letting clients submit desired versions | Clients could attempt to bypass revocation | Versions are strictly server-managed |
| Using `>=` without policy constraints | Future-versioned tokens might be accepted | Prefer exact match or strictly define minimum-version semantics |
| Caching versions too long | Old tokens stay accepted after revocation | Define revocation-latency objectives and matching TTLs |
| Not invalidating caches across nodes/regions | Some nodes keep using stale versions | Event invalidation, fallback TTLs, and consistency policies |
| Non-atomic read-modify-write increments | Lost updates under concurrency | Atomic increments or concurrency-controlled transactions |
| Resetting version when deleting/recreating users | Old tokens might match again if IDs are reused | Keep immutable IDs/fresh epochs; never reuse state |
| Treating versioning as a complete substitute for `jti`/introspection | Fails per-token or near-instant revocation needs | Combine mechanisms per required granularity |
| Claiming instant logout despite caches/in-flight requests | Mismatched security expectations | Publish and measure real revocation latency |

## 14. Test Suite

Suppose user `user-4821` has `token_version = 4`, and sessions `sess-A` and `sess-B` are both active with `session_version = 1`.

| Case | Expected Result |
| --- | --- |
| User version 4 token, session A version 1, all other checks valid | **Accept** |
| Increment user version to 5, present old version 4 token | **Reject** |
| Increment user version to 5, issue new version 5 token after auth | **Acceptable** |
| Increment session A version to 2, present session A version 1 token | **Reject** |
| Revoke session A; session B token remains active and version matches | **Accept** if other checks pass |
| Token missing `token_version` in profile requiring it | **Reject** |
| `token_version` is string `"4"` instead of integer | **Reject** |
| Token version higher than current version in exact-match profile | **Reject** |
| Token with invalid signature carrying matching version | **Reject before trusting claims** |
| Token with subject A referencing user B's session | **Reject** |
| Expired or `revoked` session | **Reject** |
| Stale-version refresh token after user version bump | **Reject refresh** |
| Matching-version refresh token whose family is revoked/reuse detected | **Reject refresh** |
| Cache still holds old version within TTL post-revoke | Behavior must match revocation-latency policy; test verifies upper bound |
| Lost invalidation event | TTL/authoritative refresh still updates cache within bound |
| Two concurrent revocation requests | Atomic increment loses no updates |
| Token issued concurrently with revocation | No old-version token accepted once new state takes effect |
| Disabled user even though version matches | **Reject** due to account status |
| Version reset to prior value after user recreation | Test prevents ID/version reuse from reviving old tokens |

Tests should cover multiple nodes and multiple regions in distributed deployments. Measure the elapsed time from committing a revocation until every resource server rejects the old token—this is the real evidence for your revocation objective.

## 15. Key Takeaways

- Token version is a server-managed epoch; JWTs embed the version active at issuance for comparison against current state.
- Incrementing user token version invalidates a user's entire token group; session version/status enables revoking a single session or device.
- Version claims are trustworthy only after signature and token profile validation.
- The refresh endpoint must also verify versions and session/family state; otherwise old refresh tokens can mint new access tokens.
- Version checks require online state or caching; TTLs and replica lag govern revocation latency.
- Unknown/missing versions, nonexistent/disabled users, or inactive sessions must be handled under clear policies, typically rejection.
- Version increments must be atomic, monotonic, and never reset or reused.
- Versioning does not replace every mechanism: `jti` denylists fit per-token revocation, introspection fits centralized checks, and short-lived access tokens cap exposure windows.
- Immediate revocation cannot be guaranteed if caches, replicas, or in-flight requests still observe stale state; define and measure revocation latency.

### References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, lifetimes, and structure; `token_version`/`session_version` are private application profile conventions.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation at the Authorization Server.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying token status and metadata.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection, rotation, and reuse detection.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying JWTs by issuer, algorithm, and context.
