# Token Revocation — Revoking Tokens in IAM Systems

**Token revocation** is invalidating a token's usability before its scheduled expiration, according to the scope and policies supported by the system. It is an essential mechanism when a user loses a device, revokes an application's access, an account is compromised, or a workload is no longer permitted to operate.

The hard part is not merely setting a `revoked` flag on the Authorization Server. APIs receiving tokens must also have a way to know or feel the effect of that decision. A token with a valid signature may already have been revoked; a token deleted from a browser may still be in someone else's hands.

This lesson distinguishes revocation scopes, enforcement mechanisms for opaque tokens and JWTs, and scenarios to verify that access is genuinely blocked.

## 1. Which Actions Differ from Token Revocation?

In IAM, many actions relate to stopping access yet do not produce the same effect:

| Action | What it directly changes | What must not be assumed |
|---|---|---|
| Token expiration | Token passes its accepted time window | An early revocation decision occurred |
| Client-side token deletion | Client no longer holds that copy | Stolen copies are invalidated |
| Revoking an access token | Specific access token invalidated per enforcement mechanism | Refresh tokens and all other sessions are also revoked |
| Revoking a refresh token | Credential for requesting new tokens is no longer accepted | All issued access tokens stop immediately at every API |
| Application logout | Session at the application ends per design | SSO session and other apps' tokens have stopped |
| Locking account | Account status changes | All circulating JWTs update state automatically |
| Rotating signing key | Key used to sign or verify changes | A specific token or device was revoked |

For example, an employee reports a lost phone. Deleting cookies in another browser does not address the refresh token sitting on the lost phone. Conversely, revoking the phone's refresh token does not necessarily log out all of the employee's legitimate devices if policy only calls for stopping the lost session.

Before implementing, define precisely which target must lose access and when it must take effect, rather than relying on a vague label like "logged out."

## 2. Access Tokens and Refresh Tokens Have Different Roles

Access tokens are used at resource servers to access resources. Refresh tokens are sent to the Authorization Server to obtain new access tokens, not as credentials for calling business APIs. This distinction is defined in [RFC 6749, Sections 1.4–1.5](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.5).

Suppose an application has:

```text
Refresh token R1
    |
    +---- obtains access token A1 -> calls API
    |
    +---- obtains access token A2 -> calls API
```

If only A1 is blocked, a still-valid R1 can keep requesting A3. If only R1 is blocked, the ability to obtain new tokens is cut off, yet unexpired A1 or A2 still need handling at APIs under the system's revocation architecture.

These are two related yet operationally independent goals:

1. **Stop issuing further access via existing credentials.** For example, rejecting refresh tokens or canceling an application grant.
2. **Stop accepting already-issued access.** For example, API status checks, denylists, or a current security version.

Propagation to other tokens under the same grant depends on policy and product capabilities. Do not write application logic assuming every provider cascades revocation identically.

## 3. Choosing the Right Revocation Scope

A system can offer multiple revocation levels. The table below describes design choices, not a mandatory endpoint list for every Authorization Server.

| Scope | Example use case | Relationships to track |
|---|---|---|
| Single token | Individual access token leaked | Token identifier or token hash |
| Single session/device | Lost phone; stop one sign-in | Session, client, subject, and linked tokens |
| Refresh-token family | Reuse of a rotated token detected | Chain of relationships across refresh tokens |
| An application grant | User revokes access granted to an app | Subject, client, grant, and derived tokens |
| All sessions/permissions of an account | Account takeover or offboarding | Grants, credentials, sessions, and tokens of account |
| A workload/client | Service compromised | Workload credentials, issuance rights, and active tokens |

Identifiers must be placed in the right issuer, tenant, and client context. Never use a bare `sub` to delete or lock data across multiple distinct issuing systems.

For workloads using client credentials, revoking the current access token is not enough if client credentials can still obtain new tokens. Evaluate keys/certificates/secrets or federation relationships granting that workload token issuance rights.

## 4. OAuth Token Revocation Endpoint

[RFC 7009, Section 2](https://www.rfc-editor.org/rfc/rfc7009.html#section-2) standardizes revocation requests over HTTPS `POST` using form data with `token` and optional `token_type_hint`. The Authorization Server checks the client and the token's relationship to that client. Servers support revoking refresh tokens; supporting access tokens is recommended.

```http
POST /oauth/revoke HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic DEMO_CLIENT_AUTHENTICATION

token=DEMO_REFRESH_TOKEN&token_type_hint=refresh_token
```

The path and `DEMO_...` strings are illustrative only, not real credentials or configuration. Client authentication must match its registration; public clients must not impersonate confidential clients with an embedded secret in the app.

Key points about RFC 7009 responses:

- HTTP `200` applies when revocation succeeds or the token is invalid.
- `token_type_hint` is only a lookup hint; an inaccurate hint does not prove the token is the wrong type.
- `unsupported_token_type` can indicate the server does not support revoking the submitted token type.
- HTTP `503` does not confirm revocation; the client must assume the token may still exist.

HTTP `200` is not proof that every cache at every API has synchronized. The client must stop using the submitted token, while the system must verify enforcement where access is controlled.

An administrative operation to "revoke all sessions of a user" is not identical to the client protocol for revoking a single token. If the system exposes broader administrative APIs, those require administrative authorization, auditing, and separate scopes.

## 5. Why Self-Validating JWTs Do Not Automatically Know They Were Revoked

An API can verify a JWT completely locally using public keys and conditions like issuer, audience, time, and token type. Once a JWT is created, its claims and signature do not automatically change to match new state at the Authorization Server.

Example:

```text
09:00  JWT A1 issued, expires at 09:05
09:01  Revocation decision recorded
09:02  API checks locally: valid signature, valid audience, unexpired
09:05  A1 passes expiration deadline per time policy
```

If the API checks no dynamic state, it has no data distinguishing A1 revoked at 09:01 from an identical unrevoked token. Recording state solely at the Authorization Server does not transmit that fact into local validators.

In this example, relying solely on expiration leaves nearly four minutes from revocation until `exp`, plus any clock skew tolerance the API allows. This is an architectural limitation that must be disclosed in operational requirements; it cannot be solved by editing a claim in a copy of the JWT on the server.

`jti` is a JWT identifier, while `exp` is an expiration timestamp per [RFC 7519, Sections 4.1.4 and 4.1.7](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.7). Having `jti` does not automatically create a denylist, announce revocation, or turn a bearer token into a single-use token.

## 6. Ways for APIs to Enforce Revocation Decisions

### 6.1. Checking State via Introspection

A resource server can ask the Authorization Server about a token's status via introspection. An `active: false` response indicates the token is no longer considered active in the introspection context. This works for opaque tokens and can also be used with structured tokens if supported by the Authorization Server. [Source: RFC 7662, Sections 2.2 and 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2).

```json
{
  "active": false
}
```

Introspection does not mean the API skips all remaining checks: when a token is active, the API still must apply resource conditions and authorization policies. The Authorization Server must also genuinely check revocation status; merely parsing the token and returning claims will not achieve this.

If `active: true` results are cached, a revoked token can remain accepted for the cache window. RFC 7662 requires not caching beyond `exp` if that field is present. Longer cache durations reduce decision freshness.

### 6.2. Denylist for Revoked Tokens

In a denylist design, the API checks whether the token appears in a rejected set. A lookup key might combine issuer and `jti`, or use a hash of the entire token depending on design. Never write raw bearer tokens into logs or expose them in ways that leak credentials when only a lookup identifier is needed.

Illustrative conceptual record:

```text
issuer:           https://login.example.com/
tokenId:          access-1042-a1
state:            REVOKED
retainUntil:      end of window where APIs might still accept token
reason:           DEVICE_LOST
```

This is a custom data model, not a standard OAuth schema. The API only uses claims after verification for lookups. If selecting identifiers from claims, the contract must require their presence and uniqueness within the applicable scope.

Do not purge denylist records after an arbitrary short TTL. Retain them long enough that the token can no longer be accepted by any node under that policy, accounting for clock skew and configured maximum lifetimes.

### 6.3. Checking Session State or Security Version

Another option is tracking state per session, grant, or account. For instance, the token contains a custom claim `session_version`, while a state store holds the current version.

```text
Issued token:       session_version = 7
After revocation:   current version = 8
API comparison:     7 != 8 -> reject
```

`session_version` here is an internal claim example, not a required OAuth/JWT claim. The mechanism only works if the API actually compares it against sufficiently fresh state. Simply adding a version to a token and verifying signatures locally provides no revocation.

Account-level versioning has broad impact; per-session versioning can target one device. The system must choose the right granularity to avoid disconnecting every device when only one session should stop.

### 6.4. Short-Lived Access Tokens Combined with Stopping Refresh

A system can bound access tokens with short lifetimes and stop issuing new tokens after revoking a refresh token or grant. This reduces state lookups at APIs, but does not provide immediate access token revocation.

| Approach | Primary benefit | Cost or limitation |
|---|---|---|
| Introspection | Reads status provided by Authorization Server | Connection dependency, load, and caching policy |
| Denylist | Blocks specific tokens | Requires state distribution, retention, and lookup |
| Session/version state | Revokes by session, grant, or account | Requires defining scope and ensuring data freshness |
| Short-lived tokens, stop refresh | Limits how long tokens live | Old tokens remain usable until acceptance window ends |

Mechanisms can be combined. For example, routine data-reading APIs might accept a short revocation window, while administrative permission-changing operations require fresher state. That must be an explicit, verified design decision rather than accidental caching behavior.

## 7. Refresh-Token Rotation and Reuse Detection

Rotation issues a new refresh token upon successful refresh and invalidates the old one. The Authorization Server retains token lineage to detect reuse of old tokens. For public clients, [RFC 9700, Sections 2.2.2 and 4.14](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14) requires refresh tokens to be sender-constrained or use rotation to detect replay.

```text
R1 --successful refresh--> R2
R1 becomes an old invalid token

Later request arrives using R1:
    -> reuse detected
    -> process related family/grant under protective policy
    -> require legitimate party to re-authorize when needed
```

Reuse detection does not by itself tell which caller is the attacker. Protecting the token family can force the legitimate client to re-authenticate/re-authorize as well. Rotation also does not automatically revoke all access tokens already issued from that family; API enforcement still depends on the chosen mechanism.

Clients must coordinate concurrent refreshes. Two tabs or two requests using R1 simultaneously can collide and trigger reuse handling. Never fix this by letting old tokens be reused indefinitely. If a product has race-handling policies or grace windows, evaluate the impact on theft detection and test that exact policy.

Password changes or logouts can signal the system to revoke refresh tokens, yet propagation scope still requires configuration and verification. Do not assume that event handled all tokens and all sessions.

## 8. Logout, SSO Sessions, and Revoking Access

In an OIDC application, at least three distinct state layers typically exist: the application session, the login session at the identity provider, and the tokens/grants authorizing the application to call APIs.

[OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html) defines how a Relying Party asks an OpenID Provider to log out a user. This is a session management flow, distinct from OAuth token revocation requests.

For example, "sign out this device" may require terminating the application session and revoking the refresh-token family bound to that device. "Disconnect the accounting app" may require canceling the accounting client's grant, even while the user retains an SSO session for other applications.

An ID Token describes an authentication event under the OIDC contract; it is not an access token for calling business APIs. Revoking access tokens does not automatically delete application sessions previously created from a valid sign-in. If the goal is to force those sessions out, a mechanism targeting them is needed.

For offboarding employees, processes must consider account, credentials, token issuance rights, grants, sessions, and target-app permissions together. APIs without dynamic account-status checks may still accept old JWTs within their validity window, even after disabling the account in the central directory succeeded.

## 9. Revocation Is a Distributed Flow with Latency

In multi-instance systems, decisions must travel from the state source to every enforcement point. Those points may include gateways, APIs, introspection caches, session caches, and background workers.

Self-constructed example:

```text
10:00:00  Durably persist revocation decision for session S17
10:00:01  API node A receives update
10:00:08  Stale cache on API node B expires
10:00:09  New requests with token S17 are blocked at both A and B
```

If the business requirement is blocking within 5 seconds, this example falls short even though the Authorization Server returned success. Define latency budgets for state writes, replication, event delivery, caching, and subsequent checks; measure the end-to-end path rather than only measuring revocation endpoint speed.

Design constraints to state clearly:

- Revocation decisions must be stored durably; notification events should not be the sole record of critical state.
- Restarting nodes must load necessary state, not forget the denylist and resume accepting tokens.
- Lost or out-of-order events must have reconciliation; stale updates must not resurrect a revoked session.
- State-store failures need explicit policies. For sensitive operations, never treat "cannot read state" as "not revoked."
- If serving cached results during an error window is allowed, bound the duration and include that window in revocation SLAs.

Revocation also does not roll back already-completed transactions. In-flight requests, long data downloads, or queued jobs require appropriate re-check policies. High-risk actions may need live permission checks close to when critical mutations execute.

## 10. A Lost-Device Handling Flow

The flow below illustrates a policy for revoking a session on a phone, not a standard API of a specific product.

```text
revokeLostDeviceSession(operator, targetSession):
    requireAuthorizedRevocation(operator, targetSession)

    atomically:
        markSessionRevoked(targetSession)
        disableRefreshFamilyFor(targetSession)
        persistRevocationRecord(targetSession)
        enqueueRevocationNotification(targetSession)

    invalidateApplicableCaches(targetSession)
    recordAuditWithoutRawTokens(operator, targetSession, "DEVICE_LOST")
    return revocationAcceptedWithDefinedEnforcementWindow
```

At the API, with the chosen session-state checking architecture:

```text
authorizeRequest(rawAccessToken, operation):
    claims = verifySignatureIssuerAudienceTypeAndTime(rawAccessToken)
    session = readSessionStateUnderFreshnessPolicy(claims.sessionReference)

    require session is not revoked
    requireTokenNotDenied(claims)
    requireCurrentAuthorization(claims, session, operation)

    return allow()
```

Session reference in the pseudocode is an internal-contract field. Never trust a `sessionReference`, `sub`, or `jti` sent separately by a client without binding to a verified token.

The transactional boundary between revocation and refresh is especially important. If a refresh request read "still active," and then a revocation flow wrote the new state, the refresh request must not arbitrarily issue a new token family escaping revocation. Consistency mechanisms such as state versioning or concurrency checks per storage design are required.

Audit streams should distinguish requester, affected party, client/session, scope, reason, timestamp recorded, and enforcement evidence. Never log raw tokens in audit logs or put tokens in URLs, where proxies and access histories easily record them.

## 11. Why Rotating Signing Keys Is Not Per-Token Revocation

If an API stops trusting a signing key, many tokens signed by that key can be rejected simultaneously. This affects a much broader scope than one device or one grant; APIs caching keys may also react at different times.

During planned rotation, the old key typically remains trusted through a transition period so existing tokens work until expiration. Merely starting to sign with a new key does not invalidate tokens signed with the old key.

When key compromise is suspected, a dedicated incident process is needed to stop trusting the key, prevent further forged token issuance, and verify configuration rollout. This differs from a user revoking an app's access. Never use system-wide key rotation as a routine logout action.

## 12. Scenarios to Verify

The following cases are test suggestions for a system with a chosen revocation policy, not a test execution report.

| Scenario | What to observe |
|---|---|
| Revoke a refresh token | Cannot obtain new access tokens from that token |
| Reuse a prior refresh token after rotation | Reuse detected and related family handled per policy |
| Use access token issued before revocation | Blocked within committed enforcement window, or documented limit until expiration if using that model |
| Call API across multiple nodes | Revocation takes effect consistently within latency budget |
| Introspection cache holds `active: true` | Does not keep allowing access beyond cache limit and token expiration |
| API node restarts | Does not lose state required to reject tokens |
| Refresh and revoke occur concurrently | Does not issue new tokens escaping revocation scope |
| Re-send revocation request for same token | Does not un-revoke token and does not leak sensitive state outside contract |
| Revocation endpoint errors or times out | Does not claim system successfully revoked token |
| Revoke only phone session | Other sessions affected per exact policy scope |
| Workload still holds valid credentials | Verify new token issuance is also blocked if that is the incident goal |
| State store unreachable | Enforces defined error policy; does not silently skip checks |

Verification results should be measured at the resource server using controlled requests, rather than only looking at a flag in an admin UI. Also monitor for unintended side effects: revoking one token must not accidentally delete permissions of another tenant or client.

## 13. Self-Check

**Does deleting an access token from an app revoke a stolen copy?** No. Action is required at token verification/state checks or waiting for the designed validity window to expire.

**Does revoking a refresh token guarantee all JWT access tokens stop immediately?** No. It blocks refreshing within the revocation scope; issued access tokens require API enforcement mechanisms and appropriate propagation policies.

**Can a JWT with a valid signature already be revoked?** Yes. A signature proves integrity under a trusted key, not the latest revocation status.

**Is `jti` a list of revoked tokens?** No. It can serve as an identifier component to build such a mechanism, yet still requires a state store and actual checks.

**Does application logout end all SSO sessions and grants?** Not by default. Each state layer and its corresponding mechanisms must be specified explicitly.

**When can a revocation requirement be considered met?** When the target scope has been handled, no policy-violating token issuance path remains, and enforcement points deny access within the committed time limit with appropriate verification evidence.
