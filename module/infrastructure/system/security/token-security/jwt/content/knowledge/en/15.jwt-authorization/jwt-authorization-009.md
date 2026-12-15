# Emergency Permission Changes and Token Revocation Strategies

> **Chapter:** JWT and Authorization  
> **Scope:** Security – JSON Web Token (JWT), part of module SECURITY_TOKEN_SECURITY_JWT. Applicable to JWT-based authentication and authorization systems in general, independent of programming language or framework.

## 1. Why Are Permission Changes and JWT Revocation a Distinct Problem?

Self-contained JWTs typically carry claims such as issuer, subject, audience, expiration, and permissions. Resource servers can verify signatures and inspect claims locally without querying the authorization server on every request.

This approach reduces latency and dependency on a central service. However, an issued token is a snapshot of state at issuance time. If a user's permissions change afterward, the token's contents do not update automatically.

Example:

1. At 09:00, a user holds permission to read and approve invoices. The authorization server issues an access token containing read and approve scopes.
2. At 09:05, an administrator discovers the account is compromised and revokes approval rights.
3. The old token still has a valid signature and does not expire until 09:30.
4. If the resource server only checks signature, audience, and expiration, the old token can still be used to approve invoices.

This is the interval between when privilege state changes and when every enforcement point observes that change. It is commonly called the **revocation window** or residual token validity window.

Distinguish two operations:

- **Authorization change:** updating the privileges a principal is permitted to exercise.
- **Token revocation:** rendering one token or a group of tokens unacceptable before natural expiration.

Changing permissions does not always require revoking all tokens. Conversely, when a token or account is compromised, merely updating live permissions may not suffice to block old tokens.

## 2. Inherent Limits of Self-Contained JWTs

A signed JWT is not an automatically synchronized stateful login session. Once issued, a JWT retains its original claims until it expires or is rejected by a recipient-side mechanism.

| Verification Check | Detects Recent Permission Changes? | Notes |
|---|---|---|
| Signature verification | No | Proves the token is untampered and signed by the matching key; does not refresh claims. |
| Checking exp | No | Determines only whether the token has expired. |
| Checking iss and aud | No | Binds issuer and recipient; does not reflect live permissions. |
| Checking scope/role inside token | No, if reading stale claims only | Claims reflect issuance-time permissions. |
| Querying session or token state | Yes, if data is updated and checked per request | Introduces state dependency and lookup overhead. |
| Evaluating live permissions from policy/service | Yes | Can apply changes promptly, subject to sync and cache lag. |

A token with a valid signature can still be unfit for use. **Authentication** answers whether the token is valid and which principal it represents; **authorization** decides whether the principal may perform a specific action on a resource right now.

Never treat successful JWT verification as the final authorization decision for sensitive operations.

## 3. Identifying the Required Revocation Scope

Before selecting a technique, pinpoint the exact scope of the incident or permission change. Broader scopes impose greater disruption on users and services.

| Scope | Example | Objective |
|---|---|---|
| Single access token | One token leaked in logs or on a lost device | Block that exact token. |
| Single session or device | User logs out of one device or reports a lost phone | Block all tokens tied to that session/device. |
| Single principal | Account locked or employee leaves organization | Block tokens belonging to that principal. |
| Privilege group | Admin or approval privilege revoked | Prevent actions under the revoked privilege. |
| Client/application | Client secret or integration device compromised | Block tokens issued to the affected client. |
| Issuer or signing key | Signing key compromised | Stop trusting tokens signed with the compromised key. |
| System-wide | Severe incident affecting trust boundaries | Trigger incident response and re-establish trust. |

Never default to the broadest measure. Revoking an entire signing key can disrupt all users signed with that key; blocking a single jti will not block other tokens on the same account. Match scope to evidence and response goals.

## 4. Token Revocation Strategies

### 4.1. Short-Lived Access Tokens

Issuing access tokens with short lifetimes limits how long stale tokens remain accepted.

For example, with a 5-minute lifetime, a revoked token lacking state checks can still be used during its remaining lifetime plus allowed clock skew.

**Advantages:**

- Simple to deploy with self-contained JWTs.
- No per-request token-state lookup required.
- Bounds exposure when tokens leak or permissions change.

**Limitations:**

- Not immediate revocation.
- Stolen tokens remain usable until expiration.
- Overly short lifetimes increase refresh frequency and authorization server load.

Short-lived access tokens are a risk-mitigation layer, not an immediate revocation mechanism.

### 4.2. Denylist by jti

JWTs can carry a jti claim to uniquely identify a token. When a specific token must be revoked, the system writes its jti to a denylist, and resource servers check it before accepting tokens.

Example:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-123",
  "aud": "billing-api",
  "jti": "at-7f4c1b2e",
  "iat": 1800000000,
  "exp": 1800000300,
  "scope": "invoice:read"
}
~~~

When revoking the token, store a lookup key built from issuer and jti—such as the (iss, jti) pair—in the revocation store.

**Advantages:**

- Revokes a specific token.
- Leaves other tokens for the user unaffected.
- Records only need TTLs lasting until token expiration.

**Limitations:**

- Resource servers must query state or use caches.
- Denylist must be shared across instances and regions.
- Requires explicit fail-open/fail-closed policy if the state store is unavailable.
- Must avoid jti collisions across issuers by namespacing with issuer.

Denylist entries only need to persist until after the token stops being valid, typically exp plus the system's allowed clock-skew leeway. Do not retain them indefinitely unless audit or investigation requires it.

### 4.3. Revocation by Session ID

If tokens carry a session identifier claim, such as sid per system profile, multiple access tokens can bind to the same session. sid is not a generic registered claim in RFC 7519; it is defined by specific profiles/protocols, so issuer and resource servers must agree on its meaning, origin, and scope.

When a user logs out of one device or reports it lost, the system marks that session ID revoked. Resource servers verify session status before accepting tokens.

**Advantages:**

- Revokes multiple tokens of a single session at once.
- Fits per-device or per-session logout.
- Keeps the user's other active sessions working.

**Limitations:**

- Requires managing session state.
- Every request requires a status check or cache lookup.
- Tokens must be explicitly bound to sessions; never infer sessions from unverified arbitrary claims.

### 4.4. Token Version or Authorization Version

Another approach stores the current security or authorization state version server-side. JWTs embed the version at issuance time. When privileges or account status change, the server increments the current version. Resource servers compare the token's value against the current value.

Example claims:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-123",
  "aud": "billing-api",
  "authz_ver": 12,
  "iat": 1800000000,
  "exp": 1800000300,
  "scope": "invoice:read invoice:approve"
}
~~~

The user's current state may be authz_ver = 13. Tokens carrying 12 are rejected.

**Advantages:**

- Invalidates multiple tokens for a principal simultaneously.
- Applies cleanly to role changes, scope changes, account status updates, or security incidents.
- Avoids storing individual revoked jti values.

**Limitations:**

- Requires querying or caching the current version synchronously.
- Incrementing a version revokes more broadly than a single token.
- Requires defining whether versions apply per user, tenant, client, or session.

Claim names like authz_ver or token_version are application conventions, not mandatory standard JWT claims. Protect version data and prevent clients from altering this value.

### 4.5. Revocation by Security Timestamp

Systems can store the latest token revocation timestamp for a principal or session, e.g., revoked_before. Resource servers compare the token's iat against this cutoff.

If the token was issued before the revocation cutoff, reject it.

**Advantages:**

- No need to store individual jti entries.
- Fits revoking all older tokens for a user or session.
- Integrates easily alongside account status checks.

**Limitations:**

- Depends on clock accuracy and clock-skew rules.
- Can accidentally block newly issued tokens if timestamps or propagation drift.
- Requires defining the exact scope of the revocation timestamp.

Never use iat alone as replay-prevention evidence. iat is an issuance timestamp, not a unique token identifier.

### 4.6. Introspection or Token State Lookup

Resource servers can ask the authorization server whether a token remains active. RFC 7662 defines OAuth 2.0 Token Introspection.

This pattern fits when:

- Near-real-time revocation state is needed.
- State decisions should stay centralized.
- Resource servers should not manage denylists or versions themselves.
- Additional latency and authorization server dependency are acceptable.

**Advantages:**

- Authorization server reflects the latest revocation status.
- Can return extra metadata on client, scope, and expiration.
- Fits stateful token models or centrally controlled architectures.

**Limitations:**

- Adds network calls and latency.
- Makes the authorization server a critical dependency.
- Resource servers calling introspection must be authenticated and responses protected.
- Caching active results delays revocation enforcement.

If caching introspection results, cache TTL becomes part of the revocation window. Never claim instant revocation while resource servers still honor stale active cache entries.

### 4.7. Revoking a Signing Key

If a signing key is compromised or untrusted, the issuer stops signing with it and removes it from the key set trusted by resource servers.

This measure affects every token signed by that key, not just one user.

**Advantages:**

- Blocks tokens signed by a compromised key across a wide surface.
- Appropriate for private signing key exposure incidents.

**Limitations:**

- Can disrupt many applications or users.
- Resource servers may cache old JWKS and keep trusting the key temporarily.
- Requires coordinating key rotation, trust store updates, in-flight tokens, and affected issuers/clients.

Never revoke a signing key simply because one user changed roles. Reserve this measure for key compromises or corresponding trust-policy changes.

## 5. Strategy Selection Table by Scenario

| Scenario | Typically Appropriate Strategy | Impact Scope |
|---|---|---|
| Single leaked access token | jti denylist | One token |
| User logs out of one device | sid/session revocation | One session |
| Account locked or employee offboarded | User token version, revoked_before, or account status | User's tokens |
| Single sensitive permission revoked | Authorization version or live policy check | Tokens/privileges in chosen scope |
| Permission change needs immediate effect | Live policy lookup or authz state check at resource server | Requests under changed policy |
| Refresh token compromised | Revoke refresh token/token family; evaluate issued access tokens | Session or token family |
| Signing private key compromised | Revoke key, rotate, and update trust store | All tokens tied to that key |
| Centralized state required | Token introspection | Per authorization server state |

Mechanisms can be combined. For example, short-lived access tokens plus a jti denylist for isolated leaks and token versions for account lockouts.

## 6. Emergency Permission Changes: Handling by Incident Type

### 6.1. Revoking One Permission While Retaining Others

For instance, an employee should no longer approve payments while still needing to view invoices.

If the current token holds both read and approve scopes, updating roles in the database alone does not erase the old scope from the JWT.

Options:

- Check live permissions at the resource server for the approval action.
- Bump the authorization version to force fresh token issuance.
- Revoke tokens/sessions holding the approval privilege.
- Use short-lived access tokens to limit residual lifetime.

For sensitive actions, live policy verification is usually preferable to trusting stale scopes alone. The token can identify the principal and maximum granted capabilities, while current policy decides whether the action is allowed at request time.

### 6.2. Immediate Account Lockout

When an account compromise is detected:

1. Mark the account locked or suspended in the central state store.
2. Increment token/authz version or set a revoked_before cutoff for the user.
3. Revoke related refresh tokens and token families.
4. Revoke session IDs or jtis if narrower scoping is needed.
5. Ensure resource servers check live status before sensitive actions.
6. Collect audit logs and review actions performed using old tokens.

If resource servers only verify signatures and exp, step 2 has no effect until tokens expire. Ensure the live status-checking path actually executes.

### 6.3. Password Change or Credential Reset

Changing a password does not automatically invalidate issued JWT access tokens.

Policies may specify:

- Keeping active sessions when a user proactively changes their password with no sign of compromise.
- Revoking all refresh tokens if credential exposure is suspected.
- Bumping security/token version to block old access tokens when necessary.
- Revoking all sessions during admin-initiated resets or account recovery flows.
- Requiring re-authentication or MFA for sensitive operations.

Distinguish routine password updates from incident-driven resets; revocation scope should follow the threat model and organizational policy.

### 6.4. Compromised Signing Key

If a private signing key leaks:

1. Stop using that key to sign new tokens.
2. Remove the key from the trust set or mark it untrusted on resource servers.
3. Generate a new key and distribute the public key through trusted channels.
4. Verify JWKS cache durations and cross-region propagation.
5. Assess tokens previously issued under the compromised key.
6. Consider revoking associated sessions/refresh tokens and requiring fresh token issuance.
7. Monitor old-token verification failures and anomalous activity.

If you merely remove the key from JWKS while resource servers keep stale caches, tokens remain accepted until caches expire. Ensure emergency trust-cache update or purge mechanisms exist.

## 7. Refresh Tokens and Access Tokens Have Different Lifecycles

Refresh tokens are typically used to obtain new access tokens. Revoking a refresh token blocks minting new access tokens from it, yet **does not automatically invalidate previously issued JWT access tokens**.

| Action | Effect |
|---|---|
| Revoke refresh token | Prevents using that refresh token to obtain new access tokens. |
| Revoke token family | Blocks refresh tokens in the related chain/family per authorization server policy. |
| Revoke access token jti | Blocks a specific access token if resource servers check the denylist. |
| Increment user token version | Blocks older access tokens if resource servers compare current versions. |
| Wait for access token exp | Token expires naturally over time; not immediate revocation. |

When supporting refresh token rotation, detect reuse of rotated-out refresh tokens per policy. Upon detecting replay, revoke the token family and require re-authentication.

RFC 7009 defines OAuth 2.0 Token Revocation at the authorization server and recommends handling other tokens belonging to the same authorization grant. However, resource servers verifying JWTs locally will continue accepting issued access tokens unless they receive revocation status. Therefore, resource servers need a mechanism such as denylists, token versions, or introspection when early revocation is required.

## 8. Synchronizing Revocation State in Distributed Systems

A revocation strategy only works when every resource server enforces the new state within the required timeframe.

### 8.1. Sources of Lag

- Denylist or token-version caches holding stale values.
- JWKS caches missing key rotation or revocation.
- Lost or delayed invalidation events.
- Lagging database replicas.
- Regions or clusters disconnected from the state service.
- Clock skew between issuer, resource servers, and revoked_before stores.

### 8.2. Setting Explicit Propagation Targets

Define concrete targets such as:

- Maximum delay before single-token revocation takes effect?
- How fast locked accounts are blocked from sensitive operations?
- How fast a compromised signing key is purged from trust caches?
- Which endpoints fail-closed when state sources are unreachable?

Avoid claiming "instant" if the system uses caches or asynchronous replication without proven propagation bounds.

### 8.3. Caches and TTLs

| Cached Data | Risk of Overly Long TTL | Control |
|---|---|---|
| jti denylist | Revoked tokens stay accepted on stale instances. | Short TTL, invalidation events, and issuer namespacing. |
| Session status | Slow logout/session revocation enforcement. | Pub/sub invalidation, versioning, or live lookup for sensitive ops. |
| User token version | Old tokens keep passing. | TTL aligned with revocation SLA and proactive updates. |
| JWKS/trusted signing keys | Tokens signed by compromised keys keep verifying. | Bounded cache policy and emergency key-revocation channel. |
| Introspection active results | Resource servers keep trusting revoked tokens. | Short TTL matched to risk and latency requirements. |

If a resource server cannot verify revocation state, choosing fail-open versus fail-closed must match sensitivity. For money movement, admin privilege changes, or high-impact actions, fail-closed is usually appropriate. For low-risk endpoints, organizations may choose another policy to preserve availability while explicitly accepting the revocation window.

## 9. Fail-Open and Fail-Closed in Revocation Checks

| Policy | Behavior When Revocation Store Is Unreachable | Advantage | Risk |
|---|---|---|---|
| **Fail-open** | Continue accepting JWTs if signature and basic claims pass. | Preserves availability. | Revoked tokens can still be used during outages. |
| **Fail-closed** | Reject requests requiring status checks. | Prioritizes protection against revoked tokens. | State-store outages disrupt service availability. |
| **Risk-tiered** | Sensitive endpoints fail-closed; low-risk endpoints use bounded cache/TTL or fail-open per policy. | Balances availability and security. | Requires clear endpoint classification and policy testing. |

Never let individual services improvise behavior when dependencies fail. The decision must be part of unified security policy and tested operationally.

## 10. Emergency Revocation Response Procedure

A runbook should specify who is authorized to trigger revocation, scope selection, synchronization, and verification.

### 10.1. High-Level Flow

~~~mermaid
flowchart TD
    A["Detect incident or permission change"] --> B["Identify subject, session, token, client, or signing key"]
    B --> C["Choose minimal revocation scope sufficient to protect"]
    C --> D["Update central state and revoke refresh/sessions"]
    D --> E["Propagate invalidation/version/key update"]
    E --> F["Resource servers enforce new state"]
    F --> G["Test old tokens and fresh tokens"]
    G --> H["Monitor propagation, audit, and close incident"]
~~~

### 10.2. Operational Steps

1. **Confirm incident:** identify potentially affected tokens, principals, sessions, clients, or keys.
2. **Select scope:** one jti, one sid, one user, one client, or one signing key.
3. **Stop new issuance:** revoke refresh tokens/token families or stop signing with compromised keys.
4. **Update state:** denylist, token version, session state, account status, or trust store.
5. **Propagate change:** publish invalidation events, purge caches, or update JWKS/trust sets.
6. **Verify enforcement:** test old tokens against resource servers across deployment regions.
7. **Restore access/tokens:** only after account status and privileges are verified.
8. **Monitor:** watch rejected requests, lingering old-token traffic, and dependency errors.
9. **Record audit:** who triggered it, reason, scope, timestamps, outcomes, and exceptions.

### 10.3. Controlling Who Can Trigger Revocation

Broad revocation can disrupt many users. Therefore:

- Only authorized operational roles may revoke signing keys or all tokens for a tenant.
- Audit every revocation operation and policy change.
- Require additional approval for wide-impact actions per organizational process.
- Provide rollback mechanisms for faulty configuration or cache updates, while never restoring a compromised key.
- Perform independent verification after operations complete.

## 11. Pseudocode: Checking Token Version and Denylist

The pseudocode below illustrates a resource server combining JWT verification with revocation state. Claim names and state store structures are application conventions.

~~~text
function authorize_request(token, request, policy):
    claims = verify_jwt_signature_and_standard_claims(token, policy)

    # Never query revocation using unverified claims.
    require_expected_issuer(claims.iss, policy.issuer)
    require_expected_audience(claims.aud, policy.audience)

    # Revoke a specific token.
    token_key = namespace(claims.iss, claims.jti)
    if revocation_store.is_revoked(token_key):
        reject("invalid_token")

    # Revoke all older tokens of a session if sid is present.
    if claims.sid is present:
        if session_store.is_revoked(claims.iss, claims.sid):
            reject("invalid_token")

    # Revoke older user tokens when security/authz version increments.
    current_version = user_state.get_authz_version(claims.iss, claims.sub)
    if claims.authz_ver != current_version:
        reject("invalid_token")

    # Check current account status.
    if user_state.is_disabled(claims.iss, claims.sub):
        reject("invalid_token")

    # Live permissions still apply to the specific resource/action.
    require_current_policy_allows(
        subject = claims.sub,
        action = request.action,
        resource = request.resource
    )

    return allow()
~~~

State checks only matter if resource servers actually execute them and the data stores are protected. Production implementations must handle caching, dependency errors, timeouts, and fail-open/fail-closed policies.

Never use jti, sid, iss, or sub from an unverified token to perform security-sensitive lookups. You may parse preliminarily to prepare structures, yet only act on values after signatures and required verification checks succeed.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking deleting a refresh token revokes issued access JWTs. | Old access tokens keep working until exp if resource servers skip state checks. | Combine short-lived access tokens with denylists/versions/introspection where needed. |
| Updating roles only in the database. | Role/scope claims in existing JWTs remain unchanged. | Check live policy or increment authz version / revoke old tokens. |
| Using a denylist that resource servers skip checking on requests. | Revoked tokens stay accepted. | Enforce checks inside the mandatory verification pipeline. |
| Storing jti without issuer namespacing. | Collision risks across tokens from multiple issuers. | Key lookups by issuer+jti or namespaced keys. |
| Caching revocation state for too long. | Slow revocation propagation. | Align TTLs with SLA, use invalidation, and test caches. |
| Revoking a signing key for a single user. | Disrupts all tokens signed by that key. | Use jti/session/user revocation for narrow incidents. |
| Only deleting a key from JWKS. | Resource servers may still keep the old key cached. | Provide key-revocation/purge paths and bound JWKS cache TTLs. |
| Assuming introspection caches always reflect fresh state. | Revoked tokens remain active during cache TTL. | Set TTL per risk tier and propagation targets. |
| Not separating state-lookup errors from token errors. | Unintended fail-open or unnecessary downtime. | Define fail policies per endpoint tier. |
| Failing to revoke refresh token family upon replay. | Attackers keep minting new access tokens. | Implement rotation/reuse detection and family revocation. |
| Using iat alone as a token ID. | Multiple tokens can share the same issuance timestamp. | Use jti for token identification; iat is solely a timestamp. |
| Letting clients supply versions or revocation flags. | Users can spoof fresh state. | Server-manage all version and revocation state. |

## 13. Revocation Testing Matrix

| Scenario | Expected Outcome |
|---|---|
| Valid JWT, unexpired, not revoked. | Accept if claims and policy allow. |
| jti is in denylist. | Reject that token. |
| jti from another issuer has identical string but different namespace. | Do not falsely revoke the other issuer's token. |
| sid revoked. | Reject tokens belonging to that session. |
| Token authz_ver is lower than current version. | Reject old token. |
| Account disabled. | Reject per current status. |
| Role revoked while old token still holds old scope. | Sensitive action denied by live policy or version check. |
| Refresh token revoked while old access token unexpired. | Access token blocked only if revocation check exists; otherwise expires naturally. |
| Signing key revoked and trust cache updated. | Tokens signed by that key rejected. |
| Signing key revoked while one resource server holds stale cache. | Tests catch the propagation gap and do not mark revocation complete. |
| Revocation store unreachable on fail-closed sensitive endpoint. | Request safely denied per policy. |
| Introspection returns inactive. | Token rejected. |
| Introspection cache still active after token revocation. | Staleness remains within published SLA; tests verify TTL/invalidation. |
| Valid token without scope for action. | Authorization denied. |
| User logs out of one session while keeping another active. | Only the revoked session is blocked when policy scopes revocation to session. |

## 14. Design and Operations Checklist

- [ ] Revocation scope defined: jti, session, user, client, tenant, or signing key.
- [ ] Access token lifetimes match risk level.
- [ ] Revocation strategy exists for leaked tokens or emergency privilege changes.
- [ ] jti is scoped within the issuer namespace.
- [ ] sid/sessions are managed and checked when used.
- [ ] Token versions/authz versions are strictly server-managed.
- [ ] Refresh token revocation is separated from access token revocation.
- [ ] Signing key rotation/revocation and trust-cache purge procedures exist.
- [ ] Cache TTLs and propagation meet revocation targets.
- [ ] Fail-open/fail-closed behavior is defined by sensitivity tier.
- [ ] Resource servers verify state before executing protected actions.
- [ ] Live permissions are enforced for sensitive operations.
- [ ] Emergency runbook, auditing, and end-to-end tests are in place.

## 15. Self-Check Questions

1. Why can a validly signed JWT still carry permissions that are no longer allowed?
2. What is the revocation window, and which factors affect it?
3. When should a jti denylist be used instead of a token version?
4. How does revoking by sid differ from revoking by user?
5. Why can bumping authz version block multiple tokens simultaneously?
6. Why does revoking a refresh token not automatically invalidate issued access tokens?
7. When is token introspection appropriate?
8. Why does revoking a signing key have such a wide blast radius?
9. How can JWKS and revocation-state caching delay revocation enforcement?
10. When should a resource server fail-closed if the revocation store is unreachable?
11. Why is updating roles in the database insufficient to remove stale scopes from a JWT?
12. What must be verified to confirm a revocation command took effect across all resource servers?

## 16. References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): claims for issuer, subject, audience, expiration, and JWT ID (jti, §4.1).
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoking access and refresh tokens at the authorization server.
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): querying token active status from resource servers.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): security practices for validating JWTs and controlling claims.
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): JWT access token profile and resource server validation requirements.
