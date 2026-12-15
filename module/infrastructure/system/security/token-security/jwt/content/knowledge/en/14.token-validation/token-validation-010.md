# Checking jti, Revocation Status, or Additional Bindings When Present

## 1. Why May Signature and Time Verification Still Be Insufficient?

A JWT with a valid signature, right issuer, right audience, and unexpired lifetime can still no longer be permitted for use. For example:

- The user logged out or an administrator terminated the session.
- The account or client was locked after the token was issued.
- The token was compromised and must be revoked prior to exp.
- A single-use JWT assertion or proof was already submitted previously.
- The token is valid only when presented alongside a corresponding client certificate or proof-of-possession.
- Tenant, client, session, or authentication level context changed since the token was issued.

Therefore, beyond cryptographic verification and basic claims, some systems need to check **JWT ID (jti)**, revocation status, session state, or additional bindings (token binding/context binding).

Three concepts must be distinguished:

1. **Cryptographically valid token:** signature/MAC or encryption protection has been verified with a trusted key.
2. **Token still permitted for use:** token is unexpired, unrevoked, and still satisfies current state constraints.
3. **Authorized request:** the presenter satisfies permissions for the specific action and resource.

A unique jti does not prevent replay on its own; a denylist does not replace signature verification; token binding does not grant permissions by itself. These checks complement one another and should be enabled only when required by policy/token profile.

This content belongs to the Security - JSON Web Token (JWT) module and applies across all languages and platforms, independent of Java or Spring Security.

## 2. What Is jti?

The **jti (JWT ID)** claim is a token's unique identifier. Per RFC 7519, the jti value is assigned in a manner ensuring negligible probability of random collision. When multiple issuers mint JWTs, collision avoidance across issuers must be handled within the consuming system's scope.

Example:

~~~json
{
  "iss": "https://identity.example.org/",
  "sub": "user-123",
  "aud": "https://api.example.org/invoices",
  "jti": "7c8f2d6a-2b9e-4d83-9f7b-0b5c2a4d1e60",
  "iat": 1893456000,
  "exp": 1893456900
}
~~~

jti identifies the token, not the user, login session, or request. Two separate tokens issued to the same subject should still have distinct jti values.

### 2.1. jti Is Neither a Secret Nor Proof of Authentication

jti values are typically designed to be unpredictable and unique, but jti itself is not a cryptographic key. An attacker can fabricate a jti string inside a forged JWT. Only after signature or cryptographic protection succeeds may the recipient treat jti as an issuer-confirmed identifier.

Do not use jti as:

- Proof that the token was issued by a trusted issuer.
- A password or secret to access an API.
- A global user identifier.
- Proof that the token has never been used before.
- A value recorded into a denylist merely because it appeared inside an unverified token.

### 2.2. Uniqueness Scope of jti

A jti must be interpreted within the scope of its issuer and token type. When storing state, do not use jti alone as a global key if multiple issuers can pick the same string.

A logical key can take the form:

~~~text
issuer + token_profile + jti
~~~

Example:

| Issuer | Profile | jti | State identifier |
| --- | --- | --- | --- |
| identity-A | access-token | token-001 | A/access/token-001 |
| identity-B | access-token | token-001 | B/access/token-001 |
| identity-A | one-time-assertion | token-001 | A/assertion/token-001 |

These cases must be treated as distinct if policy defines that scope. A hash of the normalized tuple may serve as a storage key; avoid ambiguous string concatenation using unescaped delimiters.

### 2.3. Is jti Mandatory?

RFC 7519 does not require every JWT to have a jti. The token profile or application decides whether it is mandatory. For instance, a single-use assertion flow or anti-replay mechanism may require jti; a short-lived stateless access token may not need jti tracking.

If policy requires jti:

- The claim must be present after cryptographic verification.
- The value must have the right type and stay within length limits.
- The issuer must generate jti with negligible collision probability.
- The recipient must define clearly whether jti is used for identification, revocation, or anti-replay.

Never assume that merely having a jti claim protects a token against replay.

## 3. Distinguishing Replay and Revocation

Replay and revocation are related yet solve two distinct problems.

| Concept | Question | Example |
| --- | --- | --- |
| **Replay detection/prevention** | Is a token or proof being re-presented in violation of usage policy? | A single-use assertion is submitted a second time |
| **Revocation** | Is a validly issued token still permitted for use? | User logs out, account is locked, or token is compromised |
| **Expiration** | Is the token still within its permitted time window? | exp has passed |
| **Authorization** | Does a valid, active token hold sufficient permissions for this action? | Has read scope but requests resource deletion |

A typical bearer access token can be used multiple times within its validity window. Simply seeing jti in one request does not mean rejecting subsequent requests. Conversely, a single-use assertion or DPoP proof typically requires reuse detection per its profile.

Policy must therefore specify:

- Is the token multi-use or single-use?
- Is state stored per issuer, client, user, session, or resource server?
- How long is state retained?
- Can concurrent requests simultaneously consume a single-use token?
- When the state store is unavailable, must the system reject or are there approved exceptions?

## 4. jti and Anti-Replay Mechanisms

### 4.1. Why Checking Only jti Presence Is Insufficient

Suppose a JWT assertion has jti assertion-789. If the recipient only checks that the claim exists without storing used state, the exact same assertion can be replayed repeatedly.

To detect replay, the recipient needs a state store or unique nonce mechanism. After signature verification, the system checks whether jti has been consumed and records usage atomically.

~~~mermaid
flowchart TD
    A["Receive assertion/JWT proof"] --> B["Verify signature and claims"]
    B --> C{"jti required and valid?"}
    C -- "No" --> X["Reject"]
    C -- "Yes" --> D["Construct state key issuer + profile + jti"]
    D --> E["Perform atomic insert-if-absent"]
    E --> F{"Already existed?"}
    F -- "Yes" --> Y["Reject: replay"]
    F -- "No" --> G["Accept first use if remaining policies pass"]
~~~

The insert-if-absent operation must be atomic. If implemented as two steps—"read to check if absent" then "write"—two concurrent requests can both see jti as absent and both get accepted.

### 4.2. Anti-Replay for Single-Use Tokens

For single-use tokens:

1. Verify signature or authenticated decryption.
2. Verify issuer, audience, exp/nbf/iat, and profile.
3. Verify jti is present and valid.
4. Construct a storage key scoped to issuer and profile.
5. Perform an atomic consume operation; only one request may succeed.
6. If jti already exists, reject subsequent presentations.

If business logic must run after consuming, define how to handle failures occurring between marking consumed and completing the business operation. Transactions, idempotency keys, or transaction state may be needed to avoid consuming a token without completing the action. Never automatically allow re-using the token after an error, as that opens replay windows.

### 4.3. Retention Period for Used jti

A replay record must persist at least as long as the token/proof could still be accepted. For tokens with exp and leeway L, TTL should generally not end before exp + L, plus a safety margin if needed by the system.

If a token lacks exp yet policy requires anti-replay, another finite time limit must exist. Never purge state early while the token could still be accepted.

## 5. Revocation: Revoking Tokens Before Expiration

JWTs are typically designed for local signature verification without querying the issuer on every request. This brings latency and scalability advantages, yet creates a trade-off: without additional state, a resource server can continue accepting issued tokens until exp lapses.

**Revocation** adds state indicating that a token or credential scope is no longer acceptable, even though its signature remains valid and exp has not passed.

Common situations requiring revocation:

- User logs out or administrator ends session.
- Account is locked, deleted, or suspected compromised.
- Client is disabled or loses usage rights.
- Anomalous usage of a refresh token or token family is detected.
- JWT is leaked or misdirected.
- Signing key is compromised.
- Access permissions or tenant bindings change and must take effect immediately.

Not every system needs revocation checks on every access token. Determine immediate revocation requirements, risk level, and acceptable latency.

## 6. JWT Revocation Strategies

| Strategy | How it works | Trade-offs |
| --- | --- | --- |
| Short-lived access tokens | Limits window during which a leaked token is usable | Not immediate revocation; unexpired tokens still work |
| jti-based denylist | Stores revoked tokens; checked per request | Stateful and requires lookups; needs distributed sync |
| Token introspection | Queries authorization server for active status | Network/authorization server dependency; higher latency |
| Session or token version | Compares session/version claim against current state | Requires state or cache access |
| Signing key invalidation | Stops trusting a key or issuer | Affects all tokens signed with that key |
| Refresh token rotation/revocation | Revokes refresh token or entire token family | Mainly prevents minting new tokens; issued access tokens remain valid until exp without extra checks |

Strategies can be combined. For instance, short-lived access tokens plus a jti denylist for emergency revocations; introspection for sensitive resources; key revocation when a signing key is compromised.

## 7. jti-Based Denylists

A denylist is a state store holding identifiers of revoked tokens. When receiving a JWT, the resource server verifies cryptography and claims first, then checks whether the verified identifier appears in the denylist.

### 7.1. Record jti Only After Verifying the Token

Never allow a request carrying a forged JWT to create arbitrary revocation entries using an attacker-chosen jti. The revocation flow must:

1. Verify the token and issuer.
2. Check token profile and jti.
3. Verify the actor is authorized to revoke that token/session.
4. Write the revocation entry into the trusted state store.

For APIs exposing revocation endpoints, authenticate the client/actor and check ownership or administrative rights. Never expose an endpoint letting anyone place arbitrary jti values onto the denylist.

### 7.2. Storage Keys

Do not use jti alone as a global key. Construct a logical key:

~~~text
revocation_key = hash(issuer || token_profile || jti)
~~~

Concatenation must use unambiguous encoding (such as length-prefixing or canonical serialization), not arbitrary joining with delimiters that could appear inside values. Hashing bounds storage key length and avoids exposing identifiers directly in some stores; it does not replace access control or data-store protection.

Some systems use a fingerprint of the full canonical token to revoke an exact token string, particularly when the issuer does not provide jti. Note that a fingerprint identifies exact token bytes; re-signing the same claims produces a different fingerprint. If the profile provides jti, scoping jti by issuer usually represents token identity better.

### 7.3. TTL of Revocation Entries

If the token has exp, the denylist entry should persist until the token is guaranteed to no longer be accepted:

~~~text
revocation_record_expiry >= token.exp + accepted_clock_skew
~~~

If the system has multiple profiles or validators with differing leeway, base TTL on the latest possible acceptance time. Evicting a record earlier allows a revoked token to become acceptable again.

If the token lacks exp or has an unbounded lifetime, use another state retention policy; never set an arbitrarily short TTL and assume revocation remains effective.

### 7.4. What to Store in the Denylist?

Store only necessary data:

- Computed identifier key from issuer/profile/jti or token fingerprint.
- Revocation timestamp.
- Entry expiration timestamp.
- Standardized reason or event code if needed for auditing.
- Actor/system performing revocation per audit policy.

Do not store raw bearer tokens, private keys, HMAC secrets, or sensitive claims without clear justification. Protect the denylist store with access controls, appropriate encryption, auditing, and restricted access.

## 8. Checking Revocation Status During Requests

After cryptographic and claims verification:

1. Identify verified issuer, token profile, and jti.
2. Construct the state key in the defined namespace.
3. Look up the denylist or session state.
4. If an active revocation record exists, reject the token.
5. If no record exists and the state store responded reliably, proceed to authorization.
6. If status cannot be determined due to store failure, apply the predetermined failure-mode policy.

~~~mermaid
flowchart TD
    A["Receive JWT"] --> B["Verify signature / authenticated decrypt"]
    B --> C{"Cryptographic proof valid?"}
    C -- "No" --> X["Reject"]
    C -- "Yes" --> D["Validate iss, aud, exp, nbf, profile"]
    D --> E{"Claims valid?"}
    E -- "No" --> X
    E -- "Yes" --> F["Build revocation key from issuer/profile/jti"]
    F --> G["Look up denylist or session state"]
    G --> H{"Revoked?"}
    H -- "Yes" --> X
    H -- "No" --> I{"State checked reliably?"}
    I -- "No" --> Y["Reject per fail-closed policy"]
    I -- "Yes" --> J["Create validated token context"]
    J --> K["Check authorization"]
~~~

Never look up or record revocation state based on unverified claims. Preliminary parsing may check syntax, but its output must never determine active/revoked status or create state entries.

## 9. Token Introspection and OAuth Revocation

### 9.1. Introspection

OAuth 2.0 Token Introspection (RFC 7662) lets a resource server query the authorization server for a token's status. Responses typically include an **active** claim indicating whether the token is active per authorization server policy, optionally accompanied by scope, client, subject, audience, and timestamps.

Introspection is useful when:

- Near-real-time token status checks are needed.
- The authorization server centrally manages sessions/revocation.
- Resource servers prefer not to maintain a distributed denylist themselves.
- Tokens may be opaque or JWT, and the system wants a unified status mechanism.

The resource server must authenticate to the introspection endpoint per contract, protect the TLS channel, validate the response source, and enforce exact audience/scope. Never send tokens to untrusted introspection endpoints.

### 9.2. Caching Introspection Results

Caching active=true responses reduces load and latency yet creates a window where a freshly revoked token continues being accepted until cache expiration. Cache TTL must reflect revocation latency requirements.

For sensitive resources, use a very short TTL or do not cache active status. Caching inactive results poses lower access risk, yet still needs expiration and capacity bounds.

### 9.3. Token Revocation Endpoint

OAuth 2.0 Token Revocation (RFC 7009) defines how clients ask the authorization server to revoke a token. The authorization server can manage token status or related refresh tokens. That the endpoint returns success does not mean every resource server instantly updates state; the system must define propagation mechanisms, introspection, or cache invalidation.

The revocation endpoint must authenticate clients per protocol requirements and must not allow callers to revoke tokens of other principals outside their authority.

## 10. Revocation by Session, Token Version, and Key

### 10.1. Session State

A JWT may carry a session identifier claim such as sid under a specific profile/contract. The recipient can look up session state to learn whether the session has been terminated.

A session ID is not a universal mandatory claim for all JWTs. If used, define:

- Which issuer mints it and which namespace applies.
- Which subject/client the session is bound to.
- When the session is revoked.
- Retention time and caching rules.
- Handling of tokens issued before/after session changes.

### 10.2. Token Version or Credential Version

A system may maintain a credential version for users/clients. Tokens carry a signed version claim; resource servers compare it against the current version in trusted state. When an account is locked or all tokens must be invalidated, incrementing the version invalidates older tokens.

This is an application-specific mechanism, not a standard registered claim. Define how versions bind to subject/issuer, when updates take effect, cache invalidation, and concurrency handling.

### 10.3. Invalidating Signing Keys

If a private signing key is compromised, all tokens signed with that key may need to be untrusted. This action has broader scope than revoking a single jti:

- Mark the key/kid or fingerprint no longer accepted.
- Update policies and caches on all resource servers.
- Handle tokens signed before discovery per the incident response plan.
- Issue replacement keys and monitor the transition.

Do not merely remove the key from JWKS and assume every node stops using it immediately; stale caches may retain the key. An emergency invalidation mechanism or deny rule propagated to validators is required.

## 11. Binding Tokens to the Client or Presenter

JWT bearer tokens are bearer credentials: anyone holding the token can present it. If copied, another party can use it until it expires or is revoked. jti does not prove the request sender is the client to whom the token was issued.

To reduce theft and replay risk, use **sender-constrained tokens** or proof-of-possession. The token is then bound to a key or certificate that the client must prove it possesses.

### 11.1. Confirmation Claim (cnf)

Some OAuth profiles use the **cnf (confirmation)** claim to carry binding info tying the token to the client's key. Example:

~~~json
{
  "iss": "https://identity.example.org/",
  "aud": "https://api.example.org/",
  "sub": "client-42",
  "cnf": {
    "jkt": "base64url-thumbprint-of-client-public-key"
  }
}
~~~

cnf is not mandatory for all JWTs. Its inner structure depends on the profile, such as DPoP or mutual-TLS certificate-bound access tokens. The recipient must verify the exact mechanism; checking merely that cnf exists is insufficient.

### 11.2. DPoP

OAuth 2.0 Demonstrating Proof of Possession (DPoP, RFC 9449) uses a separate proof JWT per request. The proof typically binds to:

- HTTP method (htm).
- Target URI (htu).
- Issuance time (iat).
- Proof identifier (jti).
- Public key inside the proof's header.
- Server nonce if a nonce mechanism is used.

For DPoP-bound access tokens, the token can carry cnf.jkt as the thumbprint of the public key. The resource server must verify the proof with the corresponding key and check that the thumbprint matches the token, request method/URI match, timestamps are valid, access token hash (ath) matches when required by profile, and the proof has not been replayed.

To prevent proof replay, resource servers typically store jti scoped by key/issuer for a short duration, or use server nonces per profile. Verifying only the DPoP proof signature without checking htm/htu/iat/jti/ath is insufficient.

### 11.3. Mutual-TLS Certificate-Bound Access Tokens

OAuth mutual-TLS (RFC 8705) can bind an access token to a client certificate. The token contains a confirmation claim referencing the certificate thumbprint, typically cnf.x5t#S256.

The resource server must:

1. Verify the access token and claims.
2. Retrieve the client certificate from a TLS connection authenticated by trusted infrastructure.
3. Compute the thumbprint per profile.
4. Match the thumbprint against cnf in the token.
5. Reject if the request fails to present the bound certificate.

Never accept a certificate from a client-supplied HTTP header as an authenticated TLS certificate. Ensure proxies forward certificate identity over a trusted channel and the application trusts only configured proxies.

## 12. Additional Context-Binding Constraints

Beyond jti, revocation, and token binding, a policy may need to check context-binding claims:

| Constraint | Purpose | Verification method |
| --- | --- | --- |
| client_id / azp | Which client the token was issued to | Match against client context or profile |
| tenant_id | Which tenant the token belongs to | Match tenant identified from trusted context |
| sid | Which session the token belongs to | Check session state when required by policy |
| auth_time | When the user authenticated | Check authentication freshness for sensitive operations |
| acr / amr | Authentication level/method | Check assurance level and method per policy |
| nonce | Bind response to an initiated request/flow | Match nonce stored in transaction state per profile |
| cnf | Bind token to key/certificate | Verify proof or certificate binding |
| scope / roles | Granted permission scope | Feed into authorization after claims are verified |

Not all of the above are registered JWT claims. Some belong to OIDC, OAuth profiles, or application contracts. Clearly distinguish standard source, data type, semantics, and authoritative issuer for each claim.

Unverified claims must not be used to select tenant, client, authentication level, or permissions before verify succeeds. Afterward, they must still be cross-checked against request context and current state data.

## 13. Distributing State in Multi-Node Systems

Revocation and replay prevention reduce JWT statelessness. When multiple resource servers verify tokens, they must observe consistent state within an acceptable timeframe.

Questions to resolve:

- Do all nodes requiring checks share the same denylist/nonce store?
- What is the maximum propagation time for revocation events?
- How long may local caches retain stale active state?
- Can two concurrent requests simultaneously consume the same jti?
- When the state store fails or loses connectivity, what is each endpoint's behavior?
- Does an emergency cache-purge mechanism exist when an account, session, or key is disabled?

### 13.1. Consistency and Revocation Window

If node A records a jti as revoked while node B has not yet received the event, the token can still be accepted at node B. Define the maximum **revocation propagation window** and evaluate it against resource sensitivity.

Ways to shrink the window:

- Use a central state store or reliable event distribution system.
- Limit active-state cache TTLs.
- Actively invalidate caches on revocation events.
- Keep access token TTLs short.
- Use introspection on endpoints needing near-real-time status.

Do not claim immediate revocation if the architecture only updates state asynchronously and nodes keep long caches.

### 13.2. Fail Closed vs. Fail Open?

If policy requires revocation/replay checks yet the state store is unreachable, the system cannot know whether the token is still active.

| Choice | Behavior | Risk |
| --- | --- | --- |
| **Fail closed** | Reject request when mandatory state check cannot run | Can reduce availability during state store outage |
| **Fail open** | Temporarily accept token if signature and basic claims are valid | Revoked or replayed tokens may be accepted |

For sensitive operations, single-use tokens, or policies demanding immediate revocation, fail closed is typically appropriate. If a system chooses fail open for a less sensitive endpoint, that must be a documented risk decision with time bounds, monitoring, and mitigations—never a silent fallback.

## 14. Pseudocode for jti, Revocation, and Binding Checks

The pseudocode assumes the token has passed cryptographic and basic claims verification:

~~~text
function validateAdditionalTokenState(tokenContext, request, policy, now):
    claims = tokenContext.verifiedClaims

    if policy.requireJti:
        require claims.jti exists
        require claims.jti is a valid bounded string

    if policy.requireOneTimeUse:
        require claims.jti exists
        replayKey = namespacedKey(
            tokenContext.issuer,
            tokenContext.profile,
            claims.jti
        )
        expiry = effectiveAcceptanceEnd(claims.exp, policy.clockSkew)
        require atomicInsertIfAbsent(replayKey, expiresAt = expiry)

    if policy.checkRevocation:
        require claims.jti exists or policy.revocationIdentifier exists
        revocationKey = namespacedKey(
            tokenContext.issuer,
            tokenContext.profile,
            revocationIdentifier(claims, policy)
        )
        state = trustedRevocationStore.lookup(revocationKey)
        require stateStoreAvailable(state)
        require state is not REVOKED

    if policy.requireSessionActive:
        require trustedSessionStore.isActive(claims.sid, claims.sub)

    if policy.requireClientBinding:
        require verifiedClientContextMatches(claims, request.clientContext)

    if policy.requireTenantBinding:
        require claims.tenant_id == request.trustedTenantContext.id

    if policy.requireDpop:
        proof = strictParseDpopProof(request.dpopHeader)
        require verifyDpopProof(proof)
        require proof.publicKeyThumbprint == claims.cnf.jkt
        require proof.htm == request.method
        require proof.htu == canonicalRequestUri(request)
        require proof.iat is within policy.proofAgeWindow
        require proof.ath matches hashOfPresentedAccessToken(request)
        require atomicInsertIfAbsent(
            dpopReplayKey(proof.publicKeyThumbprint, proof.jti),
            expiresAt = proof.iat + policy.proofReplayWindow
        )

    return AdditionalTokenChecksPassed
~~~

This is high-level pseudocode; not every policy requires every step. DPoP, mTLS, session, and revocation functions must conform strictly to their protocol profiles. If mandatory state cannot be determined due to a store failure, never assume the token is active.

## 15. Example Mechanism Selection

| Scenario | Suitable check | Reason |
| --- | --- | --- |
| API receiving short-lived bearer access tokens without immediate revocation needs | exp and time policy; optionally short access token TTL | Simple, accepts risk window up to exp |
| User logs out and token must be blocked immediately | jti denylist or session/introspection check | Provides revocation status prior to exp |
| Single-use JWT assertion | jti + atomic consume store | Prevents reusing the same assertion twice |
| Token discovered leaked | Revoke jti/session; consider key invalidation if wide scope | Reduces exposure of leaked token |
| Resource server needs near-real-time token status | Introspection or centralized state | Authorization server decides active status |
| Access token must bind to client key | DPoP and cnf.jkt | Presenter must prove key possession |
| Access token bound to client certificate | mTLS and cnf.x5t#S256 | Token usable only with matching certificate |
| Issuer signing key compromised | Emergency key invalidation and rotation | Cannot just revoke a few jtis if all tokens signed by the key are suspect |

Do not enable every mechanism on every endpoint. Start from security requirements, infrastructure capabilities, and target revocation latency.

## 16. Common Mistakes

| Mistake | Consequence | Avoidance |
| --- | --- | --- |
| Assuming jti prevents replay automatically | Token can still be submitted multiple times | Maintain replay store/nonce and atomic consume when needed |
| Using unverified jti to write to denylist | Attackers can forge state or overload store | Write only after verification and revocation permission checks |
| Using bare jti across multiple issuers | Collisions or revoking wrong tokens | Namespace by issuer and profile |
| Using replay cache for multi-use access tokens | Second legitimate request gets rejected | Distinguish single-use tokens from bearer access tokens |
| Denylist TTL shorter than token validity window | Revoked token becomes acceptable again | Retain records at least until exp + leeway |
| Checking revocation before verify | Wastes resources and trusts attacker-controlled data | Verify/check claims before querying state |
| Caching active status too long | Delayed revocation effect | Match cache TTL to revocation SLA |
| Non-atomic consume | Two concurrent requests reuse a single-use token | Use atomic operations in state store |
| Assuming refresh rotation revokes old access tokens | Already issued access tokens remain usable until exp | Combine denylist/introspection if needed |
| Treating valid DPoP signature as sufficient | Proof may have wrong method/URI or be replayed | Check all DPoP bindings |
| Trusting certificates in HTTP headers | Clients can spoof bindings | Use certificates from verified TLS/trusted proxy channel |
| Failing open on revocation store failure | Revoked tokens can be accepted | Define explicit failure policy, preferring fail closed for sensitive actions |

## 17. Testing Replay, Revocation, and Binding

| Group | Test cases |
| --- | --- |
| jti | Missing, empty, wrong type, oversized, cross-issuer collision, intra-issuer duplicate |
| Replay | Same assertion sent twice; two concurrent requests; already-consumed jti |
| TTL | Record persists through exp + leeway; not evicted early |
| Revocation | Active token, revoked token, locked account/session, invalidated signing key |
| Store failure | Timeout, connection loss, stale data, lagging replica, un-invalidated cache |
| Multi-node | Revoked on node A and tested on node B; measure propagation window |
| Introspection | active true/false, endpoint failure, untrusted response, cache TTL |
| DPoP | Key thumbprint mismatch, wrong htm/htu, old/future iat, replayed jti, wrong ath, wrong nonce |
| mTLS | Valid cert, wrong fingerprint, expired cert, spoofed proxy header |
| Context binding | Tenant mismatch, client mismatch, session mismatch, unmet authentication context |
| Non-leakage | Logs contain no bearer tokens/secrets; errors expose no sensitive state |

In particular, concurrency testing is mandatory for single-use tokens. Sequential tests can pass even when the implementation has a race condition between lookup and insert.

## 18. Deployment Checklist

1. [ ] Determine whether jti is mandatory per token profile.
2. [ ] Issuer generates jti with negligible random collision probability.
3. [ ] jti state is namespaced by issuer and token profile.
4. [ ] Multi-use bearer tokens are distinguished from single-use assertions/proofs.
5. [ ] Replay detection uses atomic consume operations; TTL covers the full acceptance window.
6. [ ] Revocation is queried only after cryptographic and claims verification.
7. [ ] Denylist does not store raw bearer tokens; read/write access and auditing are protected.
8. [ ] Revocation record TTL is no shorter than exp plus clock skew/leeway.
9. [ ] If immediate revocation is needed, an appropriate denylist, introspection, or session state mechanism is selected.
10. [ ] Active-status cache TTL aligns with propagation/revocation requirements.
11. [ ] Fail-closed/fail-open behavior is defined per endpoint; no silent fallbacks.
12. [ ] Key revocation includes emergency invalidation across all nodes.
13. [ ] DPoP/mTLS bindings are verified per profile, not merely checking whether cnf exists.
14. [ ] Tenant, client, session, and authentication contexts are matched against trusted sources.
15. [ ] Tests cover concurrent replay, multi-node, store outages, and cache invalidation.
16. [ ] Logs contain no tokens, secrets, or sensitive binding data.

## 19. Reference Standards

- **RFC 7519 — JSON Web Token (JWT):** jti claim and registered claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** practices for protecting JWTs and profile-based validation.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile, including jti and related claims.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation protocol.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking active token status.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** binding access tokens to client certificates.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof JWT, cnf/jkt, and per-request anti-replay.

**Core principle:** jti only identifies a token; preventing replay requires storing and consuming state atomically. Revoking before exp requires a stateful mechanism such as a denylist, introspection, or session check. Preventing bearer token theft requires binding to a key/certificate and verifying the corresponding proof. Apply additional checks only after the token is cryptographically verified and in accordance with endpoint policy.
