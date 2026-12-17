# Limits of Immediate Revocation with Offline API Verification

An API can verify a JWT access token locally in-process: check the signature using a public key fetched from a pre-downloaded JWKS, then validate claims such as `iss`, `aud`, `exp`, and `scope`. This approach reduces latency and allows the API to continue verifying when the token-issuing server is temporarily unreachable. In exchange, the API does not immediately learn when the token-issuing server revokes a token, login session, or granted permission.

This is the fundamental limitation of offline verification: **an issued JWT that remains valid in signature and lifetime can still be accepted by an API after the central system has recorded a revocation request**. To shorten or eliminate that window, the system must add a revocation state source that the API can query, or limit token lifetimes.

## 1. Why Does Revocation Not Automatically Propagate to APIs?

JWTs are typically self-contained tokens. The token-issuing server signs claims with its private key; the API uses the matching public key to verify the signature. Once it holds the public key, the API can independently determine whether the token was tampered with and whether claims satisfy conditions without calling back to the token-issuing server on every request.

Basic flow:

1. The token-issuing server authenticates the user or client, checks permissions, and issues an access token.
2. The client sends the access token to the API on each protected request.
3. The API selects a key by `kid` from its downloaded JWKS and verifies the signature.
4. The API checks issuer, audience, expiration, token type, and required permissions.
5. If all checks pass, the API processes the request.

When an administrator revokes a token, the token-issuing server can mark the token or grant as invalid, disable the refresh token, terminate the session, or refuse to issue new tokens. Those changes reside in the token-issuing server's state. An API verifying offline only sees the JWT and the public key already in memory or cache; it does not automatically receive notifications about state changes.

For example, an access token is issued at 10:00 and expires at 10:15. At 10:07, the system detects account compromise and revokes the session. If the API only verifies signatures and claims offline, the token can still be accepted at 10:12 as long as the signature is valid, expiration has not passed, and other checks succeed. Recording revocation at the token-issuing server does not alter the contents of the already-signed JWT.

Therefore, two actions must be distinguished:

- **Revocation at the token-issuing server:** the central system stops recognizing the token, grant, session, or refresh token per its policies.
- **Rejection at the resource server:** the API actually blocks requests carrying that token.

Both occur simultaneously only when the API has a way to learn revocation status quickly enough. Without such a status channel, the access token's expiration time is typically the final natural boundary the API can rely on.

## 2. How Long Can a Token Still Be Accepted?

Suppose an access token has expiration timestamp `exp`. When the API performs no online status check and the signing key remains trusted, the token can continue to be accepted until expiration, accounting for any clock skew permitted by the API.

If a token has maximum lifetime `T`, a token issued just before revocation may remain valid for nearly `T` longer. This is the approximate upper bound for the exposure window of that token, provided the API validates `exp` properly and no additional revocation policy exists.

Example:

- The access token has a 15-minute TTL.
- The token is issued at 10:00 and expires at 10:15.
- The system revokes it at 10:07.
- An offline-verifying API may still accept the token for roughly the next 8 minutes.

A practical design formula is:

`Post-revocation validity window = max(0, expiration time - revocation time) + clock skew leeway`

This is an estimate for a specific token, not a guarantee that every request will be blocked at that exact instant. One must also factor in how the API handles clock skew, caching, replicas, and permission evaluation policies.

Several factors can make the actual window longer than expected:

- The API allows excessive clock skew when checking `exp`.
- An intermediary component caches authentication results or authorization decisions longer than the intended TTL.
- APIs use inconsistent TTLs, clock skews, or key versions.
- A refresh token remains valid and can obtain new access tokens after the old token expires.
- An API skips expiration claims or validates tokens incompletely.

Thus, short TTLs only work when every resource server actually checks expiration and refresh tokens are properly managed.

## 3. Revoking a Refresh Token Does Not Mean Revoking an Access Token

Access tokens and refresh tokens serve two different purposes:

- Access tokens are sent to resource servers to access resources.
- Refresh tokens are sent to the authorization server to request a new access token when the current one expires or needs replacement.

Revoking a refresh token typically stops the client from continuing to refresh the session or obtain new access tokens. It does not automatically alter the signature, claims, or expiration of an already-issued access token. Hence, the current access token may still be accepted by an offline-verifying API until it expires or is rejected by another status-checking mechanism.

This is why the lifecycles of both token types must be coordinated. A configuration may use short-lived access tokens, rotate refresh tokens on each use, and revoke refresh tokens when risk is detected. Existing access tokens then have a shorter usage window, while the ability to continue minting new tokens is blocked at the authorization server.

In OpenID Connect, one must further distinguish the login session at the relying party (RP) application from access tokens used to call APIs. Ending an RP session or handling logout does not automatically cause every API to stop accepting an unexpired JWT access token. Applications and APIs must coordinate mechanisms matching the system's logout and revocation requirements.

## 4. JWKS Caching and Limitations During Key Rotation

JWKS publishes public keys used by resource servers to verify JWT signatures. APIs typically fetch JWKS periodically and cache it to reduce calls to the authorization server. This cache improves performance, yet also introduces latency when the key set changes.

Suppose a signing key leaks and operators remove its corresponding public key from JWKS. An API that cached that key can continue verifying signatures created with the leaked private key until its cache refreshes or an emergency key-blocking policy takes effect. Removing a key from JWKS cannot immediately revoke public key copies already downloaded by APIs.

Distinguish between:

- **Revoking a single token:** rejecting a specific token, usually based on token ID or session/grant state.
- **Removing a signing key:** stopping trust in signatures produced by a key, which can impact many tokens sharing that key.
- **Normal key rotation:** adding the new key to JWKS, switching to sign with the new key, and removing the old key only after tokens signed by it expire and verifiers have had time to update.

In normal operations, issuers should publish the new key before using it to sign. APIs must handle unknown `kid`s via a controlled JWKS refresh and then retry verification. Caches should follow appropriate HTTP policies, such as `Cache-Control` and `ETag`, alongside explicit maximum cache age limits.

When a private key is suspected of compromise, normal JWKS refresh cycles may be too slow. Systems need an emergency response procedure: stop signing with the affected key, publish the new key set, instruct verifiers to refresh caches or consume key-invalidation signals, and apply policies rejecting the compromised `kid`. Simply deleting the key from JWKS without addressing existing caches is insufficient to ensure APIs block old signatures immediately.

## 5. Ways to Shorten the Revocation Window

No single mechanism fits all systems. Each option trades off revocation latency, offline resilience, operational load, and complexity.

| Mechanism | How the API Learns Status | Revocation Latency | Key Trade-Offs |
|---|---|---|---|
| Short access token TTL | Offline `exp` check | Up to remaining TTL plus clock skew | Increases token refresh frequency |
| Token introspection | Calls authorization server to ask if token is active | Close to status update time; may grow with caching | Adds network and central service dependency |
| `jti` denylist | Looks up revoked token identifier | Depends on denylist update and cache latency | Requires storage, distribution, and pruning |
| Revocation events | API receives events from central system | Depends on event delivery and processing delay | Needs delivery guarantees, retries, and resync |
| Session or permission version | Compares token version claim with current state | Depends on freshness of read state | Adds state reads or caching overhead |

### 5.1. Using Short-Lived Access Tokens

This is the simplest way to put an upper bound on how long an exposed token can remain usable. If APIs verify solely offline, shorter TTLs yield smaller post-revocation validity windows.

However, overly short TTLs force clients to refresh tokens more often, increasing authorization server load and network round trips. Systems must tune TTLs according to resource sensitivity, load capacity, user experience, and refresh reliability.

Short TTLs must be paired with appropriate refresh token lifecycles and revocation policies. If a refresh token is stolen and remains usable, attackers can continuously obtain fresh access tokens.

### 5.2. Checking Tokens via Introspection

With token introspection, the resource server asks the authorization server about a token's current status. Under this model, the API can receive whether the token is active along with information needed for access decisions.

The advantage is that revocation status takes effect quickly after the authorization server updates it. In return, API requests depend on connectivity and availability of the authorization server or introspection service. If introspection fails, the system must decide whether to continue accepting based on stale data or reject requests.

Introspection results can be cached to reduce load, though caching introduces a new delay window. If an `active=true` result is cached for 60 seconds, a newly revoked token may remain accepted during that cache window. Cache TTLs must therefore match the resource's revocation requirements.

Introspection can be used with either JWT or opaque access tokens. Having a JWT format does not force the resource server to verify strictly offline.

### 5.3. Using a Denylist with `jti`

The issuer can assign a unique `jti` claim to each JWT. When revoking a token, the system records that identifier in a denylist; the API checks the denylist before accepting requests.

To avoid identifier collisions across issuers, lookup keys should pair `jti` with the issuer, e.g., `(iss, jti)`. Denylist records only need to be retained until the token expires plus API-allowed clock skew. Afterward, the token is already invalid, so records can be pruned per retention policy.

A denylist is only effective when all protected APIs can access sufficiently fresh revocation data. If each API keeps a local replica with slow synchronization, the revocation window depends on propagation delay. If an API cannot read the denylist, fail-open policies may let revoked tokens keep working; fail-closed policies may disrupt legitimate requests when the store fails.

### 5.4. Distributing Revocation Events

The authorization server or session management service can emit events when tokens, grants, or sessions are revoked. APIs consume events and update local caches, such as adding `jti` to a denylist or incrementing a user's revocation version.

This keeps most requests in local verification mode while requiring distributed-systems handling:

- Events can arrive late, duplicate, or out of order.
- Consumers can go down and miss events.
- Some APIs may update successfully while others have not yet updated.
- Newly started caches must recover revocation state before serving sensitive requests.

The design should include event IDs, idempotent updates, retry mechanisms, durable event storage, and a resynchronization procedure after consumer outages. If security requirements dictate a bounded blocking time, measure end-to-end latency and provide fallbacks when thresholds are exceeded.

### 5.5. Using Session or Permission Versions

Another approach is embedding a state version inside the token, such as `session_version` or `authz_version`. When revoking all user sessions or changing permissions, the system increments the current version. The API compares the version inside the JWT against the latest state it can read.

This helps invalidate many tokens simultaneously without recording individual `jti`s. However, if the API fails to read current state or caches versions too long, revocation delays persist. Version claims are only meaningful when backed by a trusted data source for comparison.

## 6. Choosing Policies by Risk Level

Explicitly define what the system needs to block and within what timeframe. An endpoint reading public data can tolerate a longer revocation window than an endpoint modifying payment details or granting administrative privileges.

A practical policy may layer multiple controls:

- Use short-TTL access tokens for high-risk APIs.
- Rotate refresh tokens and detect reuse of already-rotated refresh tokens.
- Use introspection, denylists, or online session checks for sensitive operations needing fast revocation.
- Use events to update revocation caches at APIs, paired with resync mechanisms.
- Cap JWKS cache age and establish procedures for compromised signing keys.
- Verify `iss`, `aud`, `exp`, `nbf`, allowed signing algorithms, `kid`, token type, and required permissions on every resource server.

Decide in advance how to behave when the status-checking service is unavailable:

- **Fail-open:** continue using cached data or plain JWT verification. This preserves availability but can extend how long revoked tokens are accepted.
- **Fail-closed:** reject requests if required state cannot be verified. This reduces the risk of accepting revoked tokens but can reduce availability.

The same decision need not apply across every API. One can require fail-closed for particularly sensitive operations and permit a bounded policy for lower-risk operations. Decisions must be documented as policy, tested, and monitored.

## 7. Design Example: Revoking a Compromised Session

A web application calls multiple APIs using JWT access tokens. Access tokens have a 10-minute TTL; refresh tokens rotate. APIs fetch JWKS and verify signatures offline for standard requests. The system also maintains centralized session state.

When a user reports a lost device:

1. The session management service marks the session revoked and disables related refresh tokens.
2. The system emits a revocation event containing the session or token identifier; full bearer tokens are never placed in events or logs.
3. APIs consume the event, update session-state caches, and reject tokens tied to that session.
4. For sensitive operations, APIs verify session state from a data source with defined freshness, or use introspection.
5. If an API misses the event, the short access token TTL caps exposure duration; monitoring detects lagging consumers and triggers resynchronization.

In this design, the 10-minute TTL is not a promise that every token is blocked only after 10 minutes. When revocation events reach APIs on time, tokens can be rejected much earlier. If events are delayed or lost, APIs may continue validating tokens until expiration depending on fail-open/fail-closed policies. Separately measure event emission latency, cache update latency, and resync latency to know actual bounds.

## 8. Testing and Operations

A revocation mechanism is only reliable when tested under both normal and failure conditions. Test the following scenarios:

- Revoke a token immediately after issuance; verify how long offline APIs still accept it.
- Revoke a refresh token; verify the client cannot obtain new access tokens while checking the current access token per policy.
- Add, rotate, and remove keys in JWKS; verify APIs update caches and handle unknown `kid`s.
- Revoke a `jti` while an API holds stale cache; measure time until all APIs reject the token.
- Disrupt introspection, the denylist store, or the event channel; verify fail-open/fail-closed behavior.
- Restart an API after multiple revocation events occurred; verify the API recovers state before handling sensitive requests.
- Test clock skew and leeway configs to confirm tokens are never accepted longer than policy.

Metrics to monitor include JWKS cache age, JWKS refresh count, signature verification failure rate, tokens rejected as expired or revoked, latency from revocation to API enforcement, introspection/denylist cache age, and backlogged events. Logs should record only controlled identifiers; never log raw bearer tokens or refresh tokens.

When setting revocation targets, state them as measurable bounds, such as "all APIs must reject revoked tokens within at most 30 seconds for administrative operations." Then select mechanisms, cache configs, and failure policies meeting that bound, and test under load and component failures.

## 9. Key Takeaways

- Offline JWT verification proves a token has a valid signature and satisfies checked claims; it does not itself prove the token has not been revoked elsewhere.
- Revocation at the authorization server and rejection at the API are two separate events unless the API receives revocation state.
- Revoking a refresh token blocks future refreshes but does not automatically invalidate already-issued access tokens.
- Removing a key from JWKS does not delete key copies already cached by APIs; compromised-key response must handle running verifiers.
- Short TTLs cap the exposure window; introspection, denylists, events, and session versions can shorten that window if state propagates fast enough.
- Every mechanism has latency and failure modes. Explicitly define target revocation bounds, measure actual latency, and choose fail-open or fail-closed based on each operation's risk.
