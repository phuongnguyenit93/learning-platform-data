# Issued JWT Tokens and Limitations of Offline Verification

JWTs are frequently used as access tokens because a resource server can verify the signature and read claims directly in its own process. Once it has trusted public keys, the API does not need to call the authorization server on every request to determine whether the token was issued by that issuer and has not been tampered with. This verification style lowers latency, reduces load on the central service, and lets the API continue verifying when connectivity to the authorization server is disrupted.

On the other hand, a JWT is a record signed at the moment of issuance. When user status, session, grant, or permissions change afterward, the signature and claims inside the token do not automatically change. **A JWT may remain cryptographically valid while no longer reflecting the latest system state.** Resource servers must understand this limitation before deciding to rely solely on offline verification.

## 1. What Happens When a JWT Is Issued?

In OAuth 2.0, the authorization server issues an access token after authenticating the client and evaluating the grant, consent, and permission policies. For a JWT access token, the issuer creates a message containing a header and payload, then signs it with a private key. The client receives the token and sends it to the resource server when calling APIs.

A JWT typically has a compact structure consisting of three Base64URL-encoded parts:

```text
header.payload.signature
```

The header generally describes the algorithm and key identifier, such as `alg` and `kid`. The payload contains claims such as issuer, subject, audience, scope, and expiration. The signature allows verifiers to detect modifications made after issuance.

Abbreviated payload example:

```json
{
  "iss": "https://identity.example",
  "sub": "user-482",
  "aud": "orders-api",
  "client_id": "web-client",
  "scope": "orders:read orders:update",
  "iat": 1796407500,
  "exp": 1796408100,
  "jti": "b7f4c8d1"
}
```

The claims in this example are illustrative; the actual set of claims depends on the access token profile and issuer policy. The signature confirms that the token contents were not altered and were created by the corresponding key. It does not make the payload confidential. JWS-signed JWTs normally use Base64URL to represent the header and payload; anyone holding the token can decode both parts. Do not put passwords, secrets, or unnecessary sensitive data into claims.

JWTs must be distinguished from access tokens in general. OAuth 2.0 does not require access tokens to be JWTs; an issuer may also issue opaque tokens. Resource servers verify JWTs locally according to an agreed profile, whereas opaque tokens typically require introspection or another state lookup mechanism.

## 2. What Does Offline Verification Prove?

A verifier performs local checks before accepting a JWT:

1. Read the header and select the matching public key by `kid` from the trusted JWKS set.
2. Accept only signing algorithms in the configured allowlist; never let the token dictate which algorithm is permitted.
3. Verify the signature over the exact JWT data.
4. Check that `iss` matches the configured issuer exactly.
5. Check that `aud` contains the identifier of the API receiving the token.
6. Check `exp`, `nbf`, and time bounds according to policy.
7. Check token type and required claims per the chosen profile.
8. Check scopes or permissions required by the endpoint.

If all conditions pass, the API can conclude that the token was signed by a key it currently trusts, the checked claims match the context, and the token has not expired according to the verifier's clock.

These checks **do not prove** that the user is still logged in, the account has not been locked, consent has not been revoked, the grant has not been canceled, or permissions have not changed since issuance. Those are dynamic states outside the signed payload. If the API does not access a current state source, it cannot deduce those changes from the JWT alone.

Therefore, two questions must be separated:

- **Is the token valid according to its data and available keys?** This is the signature and claims verification part.
- **Is this request still permitted right now?** This question may require the latest session state, permissions, policies, or revocation data.

Token verification is a prerequisite for processing a protected request; it does not replace the full authorization decision.

## 3. Why Post-Issuance Changes Cannot Modify a JWT

A signed JWT is an immutable message. The issuer cannot edit the `scope`, `exp`, or `sub` claims inside an already-issued token while preserving a valid signature. If contents must change, the issuer must issue a new token with new claims and a new signature.

Consider this scenario:

- At 09:00, a user has `orders:read` permission and receives an access token valid until 09:15.
- At 09:06, an administrator removes the user's permission to read orders.
- At 09:08, the user sends the old JWT to the API.
- The API only verifies signature, `iss`, `aud`, `exp`, and the scope inside the token.

The old token still carries the `orders:read` claim, its signature is still valid, and `exp` is still in the future. If the API does not check current permission state, it may keep allowing requests until the token expires. Updating roles in a database or admin UI cannot alter already-signed claims.

Common changes occurring after token issuance include:

| System Change | What the Old JWT Shows | Risk if API Only Verifies Offline |
|---|---|---|
| Account locked | Claims and signature from issuance time remain | Token may continue to be accepted until expiration |
| Role or scope removed | Scopes inside the token do not shrink automatically | API may enforce stale permissions |
| Consent or grant revoked | JWT does not automatically know new grant state | Token may still be used for previously granted scope |
| User logs out or session ends | Token does not disappear from the client | Copied bearer tokens can still be submitted |
| Refresh token revoked | Current access token does not change automatically | Current token may remain valid, though it cannot be refreshed |
| Token compromise detected | JWT contents still carry a valid signature | Holder can use it within the remaining validity window |

This table describes the limitations of pure offline verification. Systems can add state-checking mechanisms so APIs reject tokens earlier.

## 4. Token Expiration Creates a Natural Bound

The `exp` claim defines the time after which a token must not be accepted. Without online state checks or a denylist, expiration is one of the primary bounds on how long an issued token can still be used.

If a token has a maximum lifetime `T`, a token issued just before state revocation can still be accepted for nearly `T`. If revocation occurs after the token has already existed for part of its lifetime, the remaining TTL is that token's risk window.

`Remaining time = max(0, exp - revocation time) + clock tolerance`

This is an estimate based on time and verifier configuration. Clock skew, verification decision caching, and clock synchronization across APIs must be accounted for. A verifier configured with excessive leeway may keep accepting tokens longer than policy intends.

Short TTLs reduce how long old tokens can be used, but carry costs:

- Clients must request new access tokens more frequently.
- Authorization servers receive more token issuance or refresh requests.
- During network or authorization server outages, clients may fail to obtain new tokens.
- Mobile clients and background services must handle refresh, retries, and expiration errors carefully.

TTL must match resource sensitivity, load capacity, and revocation requirements. Do not pick a TTL just because a number is popular; define the risk acceptance window permitted by the business.

## 5. Specific Limitations to Evaluate Separately

### 5.1. Account, Session, and Grant State

A JWT does not automatically update when an account is locked, a user logs out, a session is revoked, or consent changes. If these actions must take effect nearly immediately, APIs need to check the relevant state or receive reliable revocation signals.

A session identifier claim can bind a token to a specific session, or a user state version can be used. However, claims are only meaningful when the API has a current data source to compare against. If versions are cached for too long, latency still persists.

### 5.2. Permission Changes

Scopes in an access token usually represent the set of permissions granted at issuance time. When permissions change, existing tokens still hold the old scopes. The API must decide whether token scopes act as an upper bound on permissions or just one input into an authorization policy.

For sensitive resources, the API can combine token scopes with the current permission state of the resource or user. This applies permission changes sooner but increases dependency on the authorization data source. Permission caching and invalidation mechanisms must be defined to avoid stale decisions persisting too long.

### 5.3. Compromised Signing Key

Offline verifiers typically cache JWKS. If the issuer's private key is compromised, an attacker can forge JWTs with valid signatures under the public key that verifiers currently trust. Removing the key from JWKS does not immediately purge cached copies at every API.

Incident response must coordinate stopping signing with the affected key, issuing or switching to a new key, refreshing verifier caches, and having an emergency block mechanism for the compromised `kid`. Normal key rotation must ensure valid old tokens still have enough time to be verified; emergency procedures must prioritize removing trust in the leaked key.

### 5.4. Copied or Replayed Tokens

A bearer JWT access token lets any party holding the token string use it, as long as the token is still accepted. Offline signature verification does not identify who is sending the token. If a token is extracted from logs, browser memory, a device, or a proxy, another party can replay it.

Mitigate risk by protecting tokens in storage and transit, avoiding logging tokens, using appropriate TTLs, restricting audience and scope, detecting anomalies, and considering sender-constrained tokens such as mTLS or DPoP where appropriate. Sender binding reduces the usability of a stolen token alone, though verifiers must still validate proofs per protocol and prevent proof replay.

### 5.5. Divergence Across Resource Servers

A system with multiple APIs may not share identical issuer, audience, leeway, TTL, or JWKS cache configurations. One API may reject a token while another still accepts it. If each API keeps a local denylist or cache, revocation data may be distributed unevenly.

Manage verification configuration centrally, monitor JWKS cache age, measure event propagation latency, and test the same token across all resource servers. Revocation goals must be defined at the system level, not just at a single instance.

## 6. Complementary Mechanisms for Offline Verification

Not every request needs to call the authorization server. Local verification can be combined with complementary mechanisms based on risk level.

| Mechanism | How It Is Applied | Remaining Limitation |
|---|---|---|
| Short access token TTL | API checks `exp`; old tokens expire quickly | Does not block immediately before expiration |
| Introspection | API queries token state from authorization server | Network dependency; introspection cache adds delay |
| `jti` denylist | API rejects tokens whose identifier is revoked | Requires state distribution and cleanup |
| Revocation events | API updates local cache upon receiving event | Events may be delayed, duplicated, or lost |
| Session or permission version | Compare claim against current version | Requires reading current state; cache may be stale |
| Online permission check | Evaluate current permissions on sensitive operations | Adds latency and dependency on authorization service |

Mechanisms can be combined. For example, an API can verify JWTs offline for most read requests, while requiring an online session check prior to administrative operations. Revocation events update API caches, while short TTLs cap risk if an event is missed.

If using `jti` to identify tokens, pair the identifier with the issuer during lookup—such as `(iss, jti)`—to avoid collisions across issuers. Denylist records can be retained until token expiration plus clock tolerance. Plaintext bearer tokens do not need to be stored in the denylist.

## 7. Building a Secure Verification Pipeline

A JWT verification pipeline should have a clear order and fail fast when any condition is unmet:

```text
Receive Authorization: Bearer
          |
          v
Parse JWT structure safely
          |
          v
Select issuer and key from trusted configuration
          |
          v
Check allowlisted algorithm and verify signature
          |
          v
Check iss, aud, exp, nbf, and token profile
          |
          v
Check endpoint scopes / permissions
          |
          v
Check dynamic state if risk requires
          |
          v
Allow request processing
```

Principles to uphold:

- Never fetch arbitrary JWKS URLs from token claims or headers to load keys. Issuer and JWKS sources must be statically configured or discovered from trusted metadata via controlled processes.
- Never accept the `none` algorithm or algorithms outside the allowlist. Key and algorithm settings must match the agreed issuer profile.
- Match `iss` exactly; do not merely check whether the string contains the desired domain.
- Check `aud` to ensure the token was issued for the right API. A token valid for another API is not automatically valid for the current API.
- Check `exp` and `nbf` with small, bounded clock skew. The `iat` claim can be used to detect overly old tokens per policy.
- Check token type and profile. Do not treat an ID token as an access token merely because both are JWTs.
- Only use permission claims after the signature and token context have been verified.
- Apply dynamic state checks on operations requiring fast revocation enforcement.

When verification fails, the API returns an appropriate error without revealing internal details that could aid an attacker. Logs should capture error type and correlation ID, avoiding full tokens.

## 8. Deciding Between Fail-Open and Fail-Closed

If an API adds introspection, a denylist, or online session checks, state services may become temporarily unavailable. The system must predefine behavior when fresh state cannot be fetched.

- **Fail-closed:** reject requests if required state cannot be confirmed. This limits the risk of accepting revoked tokens but may reduce availability.
- **Bounded fail-open:** use cached data within a defined maximum stale window. This preserves partial availability but extends the acceptance window for stale state.
- **Per-endpoint policy:** sensitive operations require fresh state; lower-risk operations may use cached state within approved bounds.

Do not let connection errors automatically turn into accepting every JWT. If fail-open is permitted, there must be stale bounds, telemetry, and clear cutoff conditions. If fail-closed is applied, plan capacity redundancy and error handling so a state service outage does not cause unintended disruption.

## 9. Design Example by Sensitivity Level

An order management platform uses JWT access tokens with an 8-minute TTL. The order-listing read API verifies JWTs offline, checking audience and scope. When a user is locked, existing tokens may still be accepted until expiration if the API does not check account status.

For refund operations, the system additionally requires current session state and current permissions before processing. When an administrator revokes a session:

1. The authorization server marks the session and associated refresh tokens as inactive.
2. The system emits an event containing a controlled session identifier.
3. APIs update their session state caches and reject tokens bound to that session.
4. The refund endpoint checks current state before executing the operation.
5. If an API misses an event, the access token TTL and online checking policy provide an additional layer of limitation.

In this design, offline verification remains beneficial for ordinary requests. High-risk operations receive extra state checks because the consequence of using stale permissions outweighs the cost of an extra check. Revocation goals must be measured from when the system records revocation until each API rejects requests.

## 10. Testing Limitations of Issued Tokens

Test the following scenarios before putting the policy into production:

- Issue a JWT then remove a scope; verify how the API responds to changed permissions.
- Issue a JWT then lock the account or end the session; measure how long it takes for the API to stop accepting the token.
- Revoke a refresh token; verify the client cannot refresh and separately inspect any still-valid access tokens.
- Use a token with a valid signature but wrong issuer or audience; verify the API rejects it.
- Use an expired token, one before `nbf`, or one with clock skew; verify leeway matches configuration.
- Rotate keys and simulate a compromised key; verify verifiers update JWKS and have an emergency blocking path.
- Submit a token copied from another client; verify bearer token limitations and sender-constraint checks if used.
- Disrupt introspection or the event channel; verify fail-open/fail-closed behavior and stale bounds.
- Test the same token across all resource servers to detect inconsistent verification configurations.

Monitor rejected token counts by reason, JWKS cache age, introspection rates, denylist entry counts, event propagation latency, and revocation-to-rejection time at each API. Monitoring data must avoid containing bearer tokens or refresh tokens.

## 11. Key Principles to Remember

- Signed JWTs reflect claims at issuance time; account, session, consent, or permission changes do not alter old tokens automatically.
- Offline verification proves the signature and checked claims match current configuration; it does not prove dynamic state remains valid.
- `exp` sets a natural bound on tokens, but TTL and clock skew must be chosen deliberately.
- Token scopes are granted data; APIs may also need current permission checks for sensitive operations.
- JWKS caches, denylists, and revocation events all introduce propagation latency that must be factored into policy.
- Copied bearer JWTs can be replayed while still valid; protect tokens and consider sender constraints.
- Combine offline verification with risk-based state checks, set clear time bounds, and measure when every API actually rejects tokens.

A secure system must be able to answer two things: what the API is verifying from the JWT itself, and where the API obtains information about what state has changed since the JWT was issued.
