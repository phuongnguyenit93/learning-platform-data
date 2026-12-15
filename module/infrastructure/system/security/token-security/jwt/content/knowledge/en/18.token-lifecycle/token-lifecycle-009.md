# Password Changes, Account Lockouts, or Permission Changes While Tokens Are Still Valid

## 1. The Problem: An Unexpired JWT May No Longer Be Permitted

JSON Web Tokens (JWTs) are commonly used as access tokens. A self-contained JWT can carry claims about the subject, audience, lifetime, and permissions at issuance time. Resource servers can verify signatures and claims without querying the authorization server on every request.

While this lowers latency and state coupling, it creates an important limitation: **already issued JWTs do not automatically change when server-side account data changes**.

Examples:

- A user changes their password, yet an older access token still has 20 minutes remaining until `exp`.
- An administrator locks an account, yet a token on another device still carries a valid signature.
- A user's `payments.approve` permission is removed, yet an issued access token still carries the old scope or role.

If resource servers check only signature, `iss`, `aud`, and `exp`, the token can continue to be accepted until expiration. This is not a flaw in JWT signatures; it is a consequence of claims being a snapshot captured at issuance.

To enforce updated state before tokens expire, the system needs a policy specifying which events invalidate old tokens, the affected token scope, and how state changes propagate to all verifiers.

## 2. A JWT Is a Point-in-Time Snapshot at Issuance

Suppose the authorization server issues:

~~~json
{
  "iss": "https://identity.example.com/",
  "sub": "user-42",
  "aud": "https://api.example.com/payments",
  "iat": 1893452400,
  "exp": 1893456000,
  "jti": "access-7f3d9a",
  "scope": "payments.read payments.approve",
  "roles": ["approver"]
}
~~~

This JWT records that at issuance time, the subject held the permissions listed and was authorized for the Payments API for a bounded period.

Once the token is signed:

- Changing the password cannot edit the signed payload.
- Locking the account does not alter the signature or `exp`.
- Removing a role does not strip the `roles` claim.
- Revoking a login session does not notify a self-contained JWT that its session ended.

The issuer can mint a new token with updated claims, but minting a new token does not automatically invalidate older tokens. Verifiers need a mechanism to observe updated state.

### Cryptographic Verification Differs From Current-State Verification

| Check Layer | Question Answered |
| --- | --- |
| Signature/MAC or cryptographic protection | Was the token issued by a party holding a trusted key and left unmodified? |
| Issuer, audience, token type | Did the token come from the right source, for the right recipient, and for the right purpose? |
| Timing (`nbf`, `exp`, `iat` policy) | Is the token active yet, unexpired, and within allowed age? |
| Account/session status | Are the account and session still permitted to operate? |
| Current permissions | Does the subject still hold authority for this specific action? |

A token can pass all cryptographic and timing checks yet still require rejection because the account was disabled or the permission was revoked.

## 3. Defining Policies per Event Type

Not every account change warrants identical behavior. Policies should distinguish password changes, account lockouts/disablement, and permission changes.

| Event | Primary Risk | Policy Considerations |
| --- | --- | --- |
| User-initiated password change | Tokens on old devices or other sessions may still work | Keep current session or revoke others; revoke refresh tokens per policy |
| Admin-initiated password reset | Old credentials may be leaked or uncontrolled | Revoke existing sessions/refresh tokens and require re-authentication if policy mandates |
| Detected password leak or account takeover | Attacker may hold active access and refresh tokens | Emergency revocation of related sessions and credentials; investigate anomalous activity |
| Temporary account lock | May need to block only new logins or all activity | Explicitly define whether active sessions may continue |
| Permanent account disablement | Subject must no longer access any resources | Reject all tokens belonging to the subject once disablement takes effect |
| Permission removal or role downgrade | Old token may retain elevated privileges | Revoke or check current permissions prior to sensitive actions |
| Permission addition | Old token lacks the new permission | Require a new token or read current permissions from an authoritative source |

Policies must be driven by security and product requirements. Never implicitly assume a password change always logs out all devices or that an account lock only blocks future logins. Behavior must be explicitly documented, consistent, and testable.

## 4. When a User Changes Their Password

### Changing a Password Does Not Automatically Expire Old Access Tokens

Suppose a user changes their password at 10:00. An access token issued at 09:50 with `exp` at 10:30 still carries a valid signature and old claims. If APIs only validate signature and `exp`, that token can still be accepted after 10:00.

This matters especially when:

- The user suspects their old password leaked.
- The user changes their password after logging in on a shared/public device.
- An administrator resets the password due to suspicious activity.
- An attacker already obtained a refresh token or access token before the password change.

### Distinguishing Proactive Password Changes From Incident Resets

Some systems let users change passwords inside an active session while keeping that device's session alive and revoking others. For resets triggered by suspected compromise, policy is typically stricter:

| Scenario | Possible Policy Choices |
| --- | --- |
| User proactively changes password in a trusted session | Keep current session and revoke others, or require re-login per policy |
| Administrator resets password | Revoke refresh tokens and active sessions; require re-authentication |
| Credential compromise detected | Revoke all sessions/refresh tokens, invalidate unexpired access tokens via stateful checks, and require re-authentication |
| Scheduled periodic password rotation | May update credential only if policy does not mandate logout; clearly communicate session impact |

Sensitive systems should offer explicit operations like "log out of all devices" or "revoke all sessions." Such actions must update session and refresh token state while ensuring older access tokens are rejected within an acceptable window.

### Refresh Tokens Must Also Be Handled

If you block only the current access token while leaving the refresh token active, a client can exchange that refresh token for a fresh access token. When policy mandates logout or revocation after a password change:

- Revoke associated refresh tokens or token families.
- Revoke login sessions for the subject.
- Rotate refresh tokens and detect reuse of old tokens if supported by the protocol.
- Refuse to issue new access tokens while an account is locked or credentials are invalid.

Revoking refresh tokens does not automatically revoke already issued access tokens. Pair with short access token lifetimes or stateful checks, denylists, or introspection.

## 5. When an Account Is Locked or Disabled

Account locking can mean several things: temporary lockout after failed logins, administrative lock, investigative suspension, or permanent disablement. Systems must define each status and its effect on existing tokens.

### Why Can Old Tokens Still Work?

An access token may contain only `sub`, `aud`, `exp`, and granted permissions. Unless the resource server checks account status, it cannot know the account was just disabled.

Example:

1. User logs in and receives a 30-minute access token.
2. Five minutes later, the system detects compromise and flips account status to `disabled`.
3. The access token still has a valid signature and 25 minutes left.
4. The API performs no account-status check and keeps accepting the token.

To block tokens upon disablement, account status must be checked at the decision point or reflected in a revocation mechanism accessible to verifiers.

### Distinguishing Login Blocks From Full Access Blocks

A "prevent new logins" policy blocks only new session creation or initial token issuance. It does not necessarily block already issued access tokens.

An "account disabled" policy usually needs to block:

- New logins.
- Refresh token usage and new access token issuance.
- Existing active access tokens.
- Other sessions or credentials belonging to the subject.

If only the first two are blocked, self-contained tokens can keep working until expiration unless verifiers enforce another check.

## 6. When Permissions or Roles Change

Access tokens commonly carry a permissions snapshot from issuance time, such as `scope`, `roles`, `groups`, or custom claims.

Suppose a token contains:

~~~json
{
  "sub": "user-42",
  "scope": "reports.read reports.export",
  "roles": ["analyst", "report-exporter"],
  "exp": 1893456000
}
~~~

An administrator revokes `reports.export` at 10:00. The old token still carries that permission. If the API relies solely on JWT scope/roles, the user can keep exporting reports until the token expires.

### Removing vs. Granting Permissions Have Asymmetric Impact

| Change | Risk With Claim Snapshots | Handling |
| --- | --- | --- |
| Permission removed | Old token may retain revoked privilege | Check current permissions, bump authorization version, or revoke old tokens |
| Role downgraded | Old token may retain elevated role | Check current role status before sensitive actions |
| Tenant/department change | Old token may reference stale scope | Enforce tenant/resource bindings against current state |
| Permission added | Old token lacks new permission | Mint a fresh token or fetch current permissions from an authoritative source |
| Permission suspended | Old token unaware of suspension | Check current policy at operation time |

For revoked privileges, the priority is stopping old privileges from being exercised as soon as possible. For newly granted privileges, an old token missing them merely encounters temporary denial; the client can request a new token once authorized.

### Not Every Permission Belongs Exclusively Inside a JWT

JWT claims suit relatively stable permissions where brief propagation delay is acceptable. For frequently changing permissions or high-risk operations, resource servers should consult an authorization service or live permission store.

A hybrid model:

- JWT authenticates the subject and conveys baseline claims.
- Resource server checks account/session state when required.
- Policy engine or authorization service evaluates sensitive permissions against current data.
- Permission updates emit events to invalidate caches or bump permission versions.

## 7. Mechanisms to Invalidate Older Tokens

No single mechanism fits every architecture. Common choices include:

| Mechanism | How It Works | Revocation Scope | Characteristics |
| --- | --- | --- | --- |
| Short-lived access token | Set `exp` closer and let tokens expire naturally | Time-bounded tokens | Simple, but cannot revoke instantaneously |
| `jti`-based denylist | Store revoked token IDs; verifier looks up on arrival | One specific token | Exact, requires state and sufficient retention |
| Token/session version | Token embeds version; verifier compares to current version | All tokens of an account or session | Group revocation; requires current-state check |
| `tokens_valid_after` / `iat` cutoff | Reject tokens issued before a cutoff timestamp | Tokens before cutoff for a subject | Easy to grasp, sensitive to clock/timestamp precision |
| Introspection/status check | Verifier queries authorization server or status service | Per server-returned state | Centralized truth; adds latency and network dependency |
| Session store | Verify session is active rather than revoked | One session or session group | Well suited for session-level logout/disablement |
| Live authorization check | Read latest roles/permissions before action | Specific permission or resource | Fits rapid permission changes |
| Signing-key rotation | Stop trusting the signing key | All tokens signed by that key | Broad blast radius; meant for key lifecycle or emergencies |

Mechanisms can be combined. For example, short-lived access tokens plus refresh token rotation shrink the risk window; session versions or introspection enable early revocation; `jti` denylists handle targeted single-token revocation.

## 8. `jti`-Based Denylist: Revoking One Specific Token

If a JWT includes `jti`, the system can record revocation by that identifier. When a verifier receives a token:

1. Verify signature and baseline claims.
2. Extract `iss` and `jti` from verified claims.
3. Look up key `(iss, jti)` in the denylist.
4. If an active entry exists, reject the token.
5. Otherwise proceed to status and permission checks.

Example record:

~~~text
revoked_tokens:
    key: (issuer, jti)
    revoked_at: 1893452700
    expires_at: token_exp + maximum_verifier_leeway
~~~

In multi-issuer systems, keying by `(iss, jti)` scopes tokens to their verified issuer's namespace. Never use `jti` from an unverified payload as a lookup key for security decisions.

Denylist entries must generally persist at least until the token can no longer be accepted, including maximum verifier leeway. Purging early allows revoked tokens to become accepted again during the remaining window. If a token lacks `exp`, another lifetime or acceptance cap is required.

Denylists enable precise single-token revocation, but require shared state access across verifiers. If the denylist store is unreachable, policy must specify fail-closed or allowed fallback behavior. For sensitive actions, silently bypassing the denylist defeats revocation.

## 9. Token Version or Session Version

One group-revocation technique embeds a version counter in account or session state.

Example server-side state:

~~~json
{
  "user_id": "user-42",
  "account_status": "active",
  "token_version": 8
}
~~~

Issued tokens carry a custom claim:

~~~json
{
  "sub": "user-42",
  "ver": 7,
  "iat": 1893452400,
  "exp": 1893456000
}
~~~

Verifiers compare `ver` in the token against current `token_version`:

~~~text
token.ver == account.token_version
~~~

If an admin increments the version from `7` to `8` after a password change or global revocation, every version-`7` token is rejected once verifiers observe the new version.

| Version Type | Effect |
| --- | --- |
| Account token version | Can invalidate all tokens of a subject |
| Session version/identifier | Can invalidate one session or a session's token group |
| Authorization version | Can invalidate tokens holding stale permission snapshots |
| Credential version | Can tie to password or credential changes per policy |

Multiple separate version numbers are not mandatory. Systems may use one overall version or purpose-specific versions, provided scope and increment rules are well defined. Verifiers must still read the current version or use caches with invalidation; overly long caches allow old tokens to stay accepted.

Version claims are private application claims, not standard JWT registered claims.

## 10. Cutoff-Based Revocation Using `tokens_valid_after`

Another option stores a timestamp from which newly issued tokens are valid:

~~~text
account.tokens_valid_after = 1893452700
~~~

Verifiers reject tokens if:

~~~text
token.iat < account.tokens_valid_after
~~~

When a user changes their password or is locked out, the system updates this timestamp. Tokens issued prior to the cutoff are rejected once verifiers observe the updated state.

Limitations to handle:

- `iat` is a `NumericDate` typically at 1-second resolution; two tokens minted closely together may share the same timestamp.
- If the cutoff falls in the same second as a token meant to be revoked, `<` may still allow that token through.
- Clock skew between issuer and verifier can distort decisions.
- Tokens missing `iat` cannot be checked this way and must be handled per profile.
- Verifiers must fetch current cutoffs or use caches with bounded lag.

Do not solve resolution issues by arbitrarily adding or subtracting one second without evaluating the impact on newly issued tokens. For exact revocation boundaries, token/session versions are usually clearer to express.

## 11. Introspection and Centralized Status Checks

OAuth 2.0 Token Introspection is defined in [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662). The resource server sends the token to the authorization server or a trusted introspection endpoint to ask if it is still `active` and retrieve metadata.

Abbreviated example response:

~~~json
{
  "active": true,
  "scope": "payments.read",
  "client_id": "payments-client",
  "sub": "user-42",
  "iss": "https://identity.example.com/",
  "exp": 1893456000
}
~~~

When an account is locked or a token is revoked, the authorization server returns `active: false` per policy and current state.

Benefits:

- Reflects centralized revocation state.
- Can return current scopes/metadata per policy.
- Resource servers do not have to maintain full token state themselves.

Trade-offs:

- Adds network calls and latency to request handling.
- Makes the authorization server / introspection endpoint a critical dependency.
- Caching introspection responses increases revocation latency.
- Requires protecting the endpoint, authenticating resource servers, and scoping query rights.
- Requires explicit fail-closed or fallback policies on endpoint outages.

Introspection does not magically exist just because a token is a JWT. The architecture must implement it deliberately and resource servers must honor the introspection contract.

## 12. Checking Live Account Status and Current Permissions

For sensitive operations, resource servers can check account status or an authorization service right before executing the action.

~~~text
claims = verifyJwt(token)
account = accountDirectory.getCurrent(claims.sub)

if account.status != "active":
    reject("account is disabled")

if not authorizationService.isAllowed(
    subject = claims.sub,
    action = "payments.approve",
    resource = paymentId
):
    reject("permission no longer granted")

processApproval()
~~~

This is illustrative pseudocode. Production systems must query authoritative data sources, handle errors, and guard against race conditions between permission checks and action commit.

A request might pass verification at `10:00:00`, have its permission revoked at `10:00:01`, and commit payment approval afterward. If business rules require permissions to hold at commit time, checking only at request entry is insufficient. Critical transactions may need authorization checks inside the same transaction or right before commit, using state versions to detect concurrent changes and logging the authorization decision for audit.

## 13. Access Tokens and Refresh Tokens on State Changes

Access tokens go to resource servers to access resources; refresh tokens go to the authorization server to request new access tokens. When passwords change, accounts lock, or permissions change, address both credentials.

| Event | Existing Access Tokens | Refresh Tokens |
| --- | --- | --- |
| Password change keeping current session | May continue to `exp` or per session policy | Keep current session, revoke other sessions |
| Admin-initiated password reset | Should reject old tokens if reset due to incident or policy requires | Revoke related refresh tokens/sessions |
| Account locked | Reject via account status or revocation mechanism | Block refreshes and revoke active tokens |
| Sensitive permission removed | Check live permissions or revoke tokens holding old privilege | Newly minted tokens must reflect updated permissions |
| Account takeover detected | Revoke or block current tokens as quickly as possible | Revoke refresh token family and require re-authentication |

### Refresh Token Rotation and Reuse Detection

When rotating refresh tokens, each successful use issues a new refresh token and invalidates the old one. If an old token reappears, the authorization server detects potential duplication and revokes the token family or session per policy.

Rotation catches certain refresh-token theft scenarios, but does not revoke previously issued access tokens. Access tokens still require short lifetimes, introspection, denylists, or session state if early revocation is needed.

## 14. State Caching and Revocation Latency

A revocation mechanism is only effective once all verifiers observe the change within an acceptable window.

Suppose the account service increments `token_version` from `7` to `8`, while resource servers cache versions for 60 seconds. During that window, version-`7` tokens can still pass on nodes that have not received invalidation.

Revocation latency arises from:

- Cache TTL at resource servers.
- Event emission and delivery latency.
- Database replication lag.
- Intermediary caches or introspection response caches.
- Nodes reconnecting after outages with stale state.
- Requests already in flight before revocation.

| Model | Characteristics | Trade-off |
| --- | --- | --- |
| Query state on every request | Reflects changes as fast as source consistency permits | Increases latency and dependency load |
| Short-lived cache | Reduces load with bounded staleness | Tokens stay accepted within TTL |
| Event-driven invalidation | Proactively clears caches on change | Must handle dropped/reordered events and offline nodes |
| Cache + events + sensitive-op recheck | Balances performance and assurance | Higher complexity; requires monitoring and testing |

Never claim "instant revocation" if caches or asynchronous replication exist. Define a measurable target, such as:

~~~text
From the moment account lock is confirmed
until every resource server rejects old tokens
<= 5 seconds
~~~

The 5-second figure is an example only. Set targets based on sensitivity, infrastructure capabilities, and acceptable risk.

## 15. When the State Source or Revocation Service Is Unavailable

If a resource server cannot reach the account service, introspection endpoint, session store, or denylist, it cannot be sure whether a token was revoked.

Options:

- **Fail closed:** reject state-checked operations when the dependency is unreachable. Safer, at the cost of availability.
- **Bounded fail open:** continue using cached state for a short, explicitly defined window. Preserves availability, but risks accepting revoked tokens during that window.
- **Risk-tiered handling:** allow low-sensitivity reads using fresh cache, while requiring live state for payments, permission edits, or sensitive data.

Never silently degrade from fail closed to fail open on network errors. Fallback behavior must be explicitly designed, logged, alerted on, and tested ahead of time.

When caching state, align TTLs with the revocation-latency target, pair with event invalidation and reconnect resynchronization, never serve unbounded stale cache, and record whether decisions used cached or live data.

## 16. Signing-Key Rotation Is Not Standard Account Revocation

Rotating a signing key prevents tokens signed by the old key from verifying once verifiers stop trusting it, but its blast radius is sweeping:

- Invalidates tokens across many users simultaneously.
- Can disrupt active services and integrations.
- JWKS caching can leave some verifiers trusting the old key for a while.
- Cannot distinguish which specific account was locked or which permission was removed.

Thus, signing-key rotation suits key lifecycle management or compromised signing keys—not routine password changes or role removals for one user. For account-, session-, or token-level changes, prefer appropriately scoped mechanisms like session state, versioning, introspection, or denylists.

## 17. Workflow for Handling Account State Changes

A general workflow:

1. Authenticate and record the password change, account status change, or permission update.
2. Update authoritative state inside a transaction.
3. Determine affected credential scope: one token, one session, all subject sessions, or a specific permission.
4. Increment token/session/authorization version, or update denylist/session state per policy.
5. Revoke refresh tokens and block new token issuance if the account is locked or credentials compromised.
6. Broadcast invalidation events to affected resource servers/caches.
7. For sensitive operations, require verifiers to check live state or perform introspection.
8. Log audit events, effective timestamps, and revocation scope.
9. Confirm verifiers observe the change within the latency target.
10. Notify the user of terminated sessions or re-authentication requirements.

~~~mermaid
flowchart TD
    A[Password, status, or permission change] --> B[Update authoritative state]
    B --> C{Determine blast radius}
    C --> D[Revoke single token via jti]
    C --> E[Increment session/account version]
    C --> F[Update account or permission state]
    C --> G[Revoke refresh tokens and sessions]
    D --> H[Emit invalidation events]
    E --> H
    F --> H
    G --> H
    H --> I[Resource servers update cache/state]
    I --> J[Subsequent request verifies token and state]
    J --> K{Token, account, and permissions valid?}
    K -- No --> L[Reject]
    K -- Yes --> M[Proceed with authorization and processing]
~~~

This diagram shows a general flow. Not every event requires all mechanisms. Removing one permission may only need an authorization-state update; locking a compromised account may require revoking every session and refresh token.

## 18. Pseudocode for Stateful Access Token Verification

The example below illustrates token versioning paired with account status checks:

~~~text
function authorizeRequest(rawToken, action, resource):
    claims = verifyJwtCryptographically(rawToken)

    if verification failed:
        reject("invalid token")

    if not issuerAudienceAndTimeChecksPass(claims):
        reject("token claims are invalid")

    if claims.sub is missing or claims.ver is missing:
        reject("required subject/version claim is missing")

    account = accountStateStore.getCurrent(claims.sub)

    if account is unavailable:
        rejectOrApplyExplicitFallbackPolicy("account state unavailable")

    if account.status != "active":
        reject("account is not active")

    if claims.ver != account.token_version:
        reject("token has been revoked")

    if not authorizationService.isAllowed(claims.sub, action, resource):
        reject("permission is no longer granted")

    accept()
~~~

This is pseudocode, not a specific library API. Read `sub` and `ver` only after signature and profile verification. `ver` is an application-defined private claim, not a standard JWT claim. Account status and permissions must come from an authoritative source or a cache with explicit latency bounds. Never let state-lookup errors silently fall through as "allowed."

Also define handling for in-flight requests when state is revoked between verification and commit.

## 19. Real-World Scenarios

### Scenario A: User Changes Password After Logging In on a Public Computer

A user logs in on a public computer and later changes their password from a personal device. If the system only updates the password, the JWT on the public machine may remain valid and its refresh token may keep minting new access tokens.

An appropriate policy revokes all other sessions, revokes refresh token families, and increments the account token version. Resource servers check the version to reject old access tokens. The personal device's session may be retained if verified as the active trusted session.

### Scenario B: Administrator Locks an Employee Account

An employee leaves or an account is suspended. Blocking only new logins is insufficient if existing access tokens retain API access. The system sets `account.status = disabled`, revokes refresh tokens, and broadcasts events to resource servers. APIs check account status or token version before sensitive actions. Revocation latency targets must be measured and monitored.

### Scenario C: Removing Payment Approval Permission

A user may still view reports, but loses payment approval rights. If an old JWT carries `payments.approve`, APIs relying solely on stale scopes could allow approvals.

The system updates authorization policy and increments the authorization version. APIs check the version or query the authorization service before approving payments. Old tokens are rejected or restricted to actions still allowed under the updated policy.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming password changes auto-expire JWTs | Old tokens stay accepted until `exp` | Pair with session/version/denylist revocation or live state checks |
| Revoking only refresh tokens | Issued access tokens keep working | Pair with access-token revocation or short lifetimes |
| Blocking only new logins on account lock | Existing tokens keep accessing APIs | Check account status or perform group revocation |
| Updating roles only in the database | Old JWTs still carry previous roles/scopes | Check live permissions or authorization version |
| Treating `exp` as an instant revocation control | Cannot reflect events prior to expiry | Add stateful revocation mechanisms |
| Using signing-key rotation to lock one account | Disrupts all tokens signed with that key | Use subject/session/token-scoped revocation |
| Keeping a denylist only in one node's memory | Tokens remain accepted on other nodes | Use shared, synchronized state |
| Caching account/version state too long | Revocation lag exceeds target | Reduce TTL, add event invalidation, or check live state |
| Failing to revoke token families on refresh reuse | Attackers keep renewing sessions | Enforce reuse detection and policy-based revocation |
| Failing open unconditionally when state service fails | Revoked tokens keep passing | Define risk-based failure behavior |
| Skipping permission checks at critical action time | Permission may be revoked between request arrival and commit | Re-check inside transaction or right before commit |
| Claiming instant revocation despite cache/event lag | Operational expectations mismatch reality | Define and measure revocation latency targets |

## 21. Test Scenarios

Test both state-change events and behavior across all resource servers:

| Case | Expectation | Objective |
| --- | --- | --- |
| Valid token, active account, matching version | Accepted if permissions pass | Baseline flow |
| User changes password under all-session revocation policy | Old access tokens rejected via version/state | Password change revocation |
| Password change preserving current session per policy | Only preserved session keeps working | Revocation scope |
| Old refresh token used after revocation | Does not mint new access token | Refresh revocation |
| Old refresh token reused after rotation | Reuse detected and family handled per policy | Refresh reuse detection |
| Account transitions to `disabled` | Old tokens rejected across all verifiers within target window | Account disablement |
| Account temporarily locked | Behavior matches defined lock policy | Temporary lock |
| Sensitive role removed | Action requiring role denied even if old token unexpired | Permission revocation |
| New permission granted | Old token does not gain permission; new token or live policy used | Permission grant |
| `jti` present in denylist | Specific token rejected | Per-token revocation |
| Token version older than current version | Rejected | Version invalidation |
| `iat` earlier than `tokens_valid_after` | Rejected per cutoff policy | Time-based invalidation |
| Two tokens sharing same-second `iat` around cutoff | Deterministic behavior; new tokens not falsely revoked | Timestamp precision |
| One node receives invalidation event late | Lag measured and alerted; within target | Event propagation |
| Node offline then reconnects | Resynchronizes state before handling sensitive requests | Stale node recovery |
| Introspection endpoint unavailable | Failure policy enforced correctly | Dependency failure |
| Denylist store unavailable | Revocation checks never silently skipped | Revocation store failure |
| Permission revoked mid-flight during request | Sensitive action blocked per commit-time policy | Authorization race |
| Revoked token with distant `exp` | Rejected via state without waiting for expiration | Early revocation |

Test across multiple nodes and deployment regions. A single-server test does not prove revocation state propagates across the entire system.

## 22. Principles to Remember

1. Self-contained JWTs are claim snapshots from issuance time; password changes, account status updates, or permission changes do not alter older tokens.
2. A valid signature and unexpired `exp` do not prove the account or permissions remain valid.
3. Distinguish user-initiated password changes, admin resets, credential incidents, and account lockouts.
4. On account lockout, explicitly decide whether existing access tokens, refresh tokens, and all sessions are blocked.
5. When revoking privileges, snapshot claims may still carry stale permissions; use live authorization state or version/revocation checks.
6. Short-lived access tokens limit exposure windows, but do not replace early revocation.
7. `(iss, jti)` denylists suit individual tokens; token/session versions suit group revocation.
8. `tokens_valid_after` can revoke older tokens by `iat`, but requires careful handling of timestamp precision and clock skew.
9. Introspection or centralized status checks reflect changes quickly, at the expense of latency and service dependency.
10. Revoking a refresh token does not automatically revoke already issued access tokens.
11. Caches and event propagation introduce revocation latency; define, measure, and monitor targets.
12. Signing-key rotation has a broad blast radius and should not be the default response for one account or permission change.
13. For sensitive operations, check permissions close to execution/commit time to limit race conditions.
14. Never claim instant revocation if verifiers can still observe stale state or skip state checks.

### Standard References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, signatures, and lifetimes.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): token verification and context separation best practices.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): OAuth token revocation endpoints and rules.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying token status at the authorization server.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and associated claims.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection, rotation, and credential handling.

**Conclusion:** Password changes, account lockouts, or permission removals do not automatically invalidate already issued JWTs. To apply updated state to unexpired tokens, systems must define revocation scopes and give verifiers a way to observe changes—such as denylists, token/session versions, introspection, or live permission checks. Propagation latency and dependency-failure behavior must be defined, measured, and tested.
