# `jti`-Based Revocation Lists and State Retention Lifetimes

## 1. Why Do JWTs Need a Revocation Mechanism?

In the **SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)** module, JWTs are commonly verified via signature validation or decryption without querying session state on every request. This reduces dependency on server-side state, but creates a problem: once a token is issued, user logout or account lockout does not automatically invalidate it.

**A JWT with a valid signature does not mean the token has not been revoked.** Cryptographic verification and revocation-status checking are two separate steps.

A **revocation list** (often implemented as a denylist) stores identifiers of invalidated tokens. The verifier checks whether an incoming JWT appears on the list. When a JWT includes the `jti` claim, the system can combine `jti` with the issuer to uniquely identify the token.

Revocation lists enable invalidating tokens prior to expiration, at the cost of an extra state lookup and requiring a datastore with appropriate availability, consistency, and retention policies.

## 2. How Does a Revocation List Work?

A typical processing flow:

1. The issuer mints a JWT containing a unique `jti` claim and an `exp` claim.
2. Upon a revocation event, the system authenticates revocation authority and writes the token identifier into the revocation store.
3. The recipient verifies the signature/MAC or decrypts the JWE per profile.
4. The recipient validates issuer, expiration, and required claims.
5. The recipient looks up the `(issuer, jti)` pair in the revocation store.
6. If a valid revocation entry exists, reject the token; otherwise proceed to authorization checks.

```mermaid
flowchart TD
    A["Receive JWT"] --> B["Verify signature/MAC or decrypt JWE"]
    B --> C{"Cryptography valid?"}
    C -->|No| X["Reject"]
    C -->|Yes| D["Validate issuer, exp, and claims"]
    D --> E["Build issuer + jti key"]
    E --> F["Query revocation store"]
    F --> G{"Revoked?"}
    G -->|Yes| X
    G -->|No| H["Check audience and permissions"]
    H --> I["Accept if all conditions pass"]
```

Never trust `iss` or `jti` from an unverified token to decide which issuer is allowed to query or write state. Unverified metadata may be used for preliminary routing to an allowlisted issuer configuration, but cryptographic verification and exact issuer matching must succeed before trusting any claims.

Note on JWE: decrypting a JWE and verifying its Authentication Tag protects confidentiality and integrity for the recipient, but does not by itself prove who created the JWE. If a revocation policy relies on `issuer` to identify the token source, the profile must require an inner JWS signature or an equivalent trusted origin/channel authentication mechanism.

## 3. The `jti` Claim and Token Identification

`jti` (*JWT ID*) is the JWT identifier claim. RFC 7519 defines it as a unique identifier for the token; the issuer must select values such that the probability of collision is negligible. `jti` is optional in JWTs generally, but any profile supporting per-token denylist revocation should require it.

RFC 7519 also requires preventing `jti` collisions across distinct issuers when an application supports multiple issuers. Even so, keying revocation entries by `(issuer, jti)` provides defense in depth: it isolates trust domains, limits damage from issuer misconfiguration, and clarifies the scope of each entry.

Example Claims Set:

```json
{
  "iss": "https://issuer.example",
  "sub": "user-42",
  "aud": "orders-api",
  "jti": "f4c8c9a6-4d9d-4a7a-a6e7-2e9c2e83a101",
  "iat": 1795000000,
  "exp": 1795003600
}
```

Design principles:

- Every token requiring independent revocation must carry its own `jti`.
- Never reuse a `jti` for a new token.
- `jti` is an identifier, not a secret or authentication proof.
- Constrain data type, length, and encoding of `jti`.
- Never embed personal data in `jti`; prefer random/opaque values.
- Namespace by issuer because two independent issuers may generate identical `jti` strings.

The logical key should be the pair of trusted `issuer` and `jti`. In multi-tenant systems, a configured trust domain or tenant may also be required. Never accept an issuer or tenant self-asserted by the client without matching against trusted configuration.

## 4. Designing Revocation Records

A record may include:

| Field | Purpose |
| --- | --- |
| issuer / trust domain | Token namespace |
| `jti` or digest of `jti` | Identifier of the revoked token |
| `revokedAt` | Timestamp when revocation was recorded |
| `retainUntil` | Timestamp after which state retention is no longer required |
| `reasonCode` | Revocation reason code, avoiding sensitive data |
| `revokedBy` / source | Requester/source for audit purposes if needed |

Never store the full raw JWT in the revocation list. A token may contain sensitive claims and is itself a bearer credential. Storing full tokens increases blast radius if the state store or logs are exposed.

`issuer` and `jti` can be stored directly if the store is secured. To minimize exposure of raw `jti` values in records or logs, store a keyed digest such as HMAC-SHA-256 over a canonicalized tuple of `issuer` and `jti` using an internal key. Use two separate fields or unambiguous tuple encoding; never concatenate strings arbitrarily if delimiters can appear in input values.

Example schema:

```json
{
  "issuer": "https://issuer.example",
  "jtiDigest": "base64url-of-keyed-digest",
  "revokedAt": 1795001000,
  "retainUntil": 1795003660,
  "reasonCode": "USER_LOGOUT"
}
```

Enforce a unique key on the revocation identifier combining issuer and `jti` digest. Revocation operations should be idempotent: repeated requests must not create duplicate entries or accidentally shorten retention.

## 5. Computing Record Retention Lifetime From `exp`

The goal is retaining revocation state at least until verifiers will no longer accept the token.

`exp` in a JWT is a `NumericDate`, representing expiration time in seconds since the Unix epoch. Per RFC 7519, a token must not be accepted on or after its expiration time; a profile may allow a small clock-skew leeway to absorb clock drift.

If the profile allows a maximum clock skew of `L` seconds, the latest time the token can be accepted is:

```text
retainUntil = exp + L
```

At revocation time `now`, the remaining TTL is:

```text
ttlSeconds = max(0, retainUntil - now)
```

If the datastore expects integer seconds for TTL, round up to avoid premature deletion:

```text
ttlSeconds = ceil(max(0, exp + clockSkew - now))
```

Example:

| Value | Time |
| --- | ---: |
| `exp` | 12:00:00 |
| Allowed clock skew | 60 seconds |
| `retainUntil` | 12:01:00 |
| Revocation time | 11:40:00 |
| Required storage TTL (approx.) | 21 minutes |

If the token is already past its acceptance boundary at revocation time, no new entry is needed. If the system uses custom timing rules, apply identical rules during verification and TTL calculation.

### 5.1. Do Not Forget Clock Skew

If verifiers accept tokens for up to 60 seconds past `exp` while the revocation store evicts entries right at `exp`, a revoked token could be accepted during that remaining clock-skew window. Therefore, retention lifetime must cover the entire period in which the token could still be accepted.

### 5.2. Physical TTL vs. Logical Expiration

Automatic datastore TTL eviction typically runs asynchronously. An entry may linger briefly past its TTL; this is generally harmless as long as the system treats entries with `retainUntil > now` as active revocations.

Crucially, the datastore must never purge an entry before `retainUntil`. Understand your datastore's TTL precision and units, and store the logical expiration timestamp to validate on read.

## 6. What If a Token Lacks `jti` or `exp`?

### 6.1. Missing `jti`

If a token lacks `jti`, the system cannot precisely revoke that single token via a per-token identifier.

Options:

- Profiles requiring per-token revocation must mandate `jti` and reject tokens missing it.
- To revoke an entire session, use a session claim such as `sid` or a separately managed session identifier.
- A subject/session version can invalidate groups of tokens, requiring a state check per request.

Never synthesize a `jti` on the verifier side and treat it as an issuer-signed identifier; that value is absent from the token and cannot be recognized consistently on subsequent requests.

### 6.2. Missing `exp`

If a token lacks `exp`, a natural retention boundary cannot be computed from expiration. A denylist may have to keep the entry indefinitely to prevent the token from ever being re-accepted.

For revocable tokens, a safer design is mandating `exp` in the profile. If a specialized protocol omits `exp`, define a maximum age limit based on verified issuance claims or server-side session state. Never assign an arbitrary short TTL and delete entries while the token could still be accepted.

### 6.3. Wrong Type or Invalid `exp`

If `exp` is not a valid `NumericDate`, the verifier must reject the token per profile. Never fall back to a permissive default to compute TTL.

## 7. Revocation Recording Workflow

A revocation endpoint or administrative workflow should:

1. Authenticate the caller or system requesting revocation.
2. Verify the JWT and extract `issuer`/`subject`/`jti`/`exp` from the validated token.
3. Verify the caller is authorized to revoke that token or corresponding session.
4. Compute `retainUntil` from `exp` and the clock-skew policy.
5. If the token is already past its acceptance window, complete idempotently without storing an entry.
6. Insert the record keyed uniquely by `issuer` and `jti` (or its digest).
7. Ensure state visibility meets the system's consistency commitment.
8. Emit a minimal audit event without logging raw JWTs or refresh tokens.
9. Return a response that does not leak information about another user's tokens.

Pseudocode:

```text
function revokeJwt(compactToken, caller):
    require caller is authenticated
    verified = verifyJwtUsingConfiguredProfile(compactToken)
    require callerMayRevoke(verified.issuer, verified.subject, caller)
    require verified.jti exists
    require verified.exp is valid NumericDate

    retainUntil = verified.exp + configuredClockSkew
    now = currentTime()
    if retainUntil <= now:
        return successAlreadyExpired

    key = makeRevocationKey(verified.issuer, verified.jti)
    revocationStore.putIfAbsent(
        key,
        { revokedAt: now, retainUntil: retainUntil },
        ttl = ceil(retainUntil - now)
    )
    publishRevocationInvalidation(key)
    return success
```

This pseudocode outlines the workflow. If implementing an OAuth 2.0 Token Revocation Endpoint per RFC 7009, endpoint behavior and responses must follow that RFC. Never expose an endpoint accepting arbitrary tokens while skipping client authentication, token ownership checks, or abuse controls.

## 8. Revocation Checking Workflow Upon Receiving a JWT

The verifier should perform:

1. Check JWT serialization and structure per profile.
2. Verify the signature/MAC or decrypt the JWE and validate the Authentication Tag.
3. Validate issuer, audience, expiration, and required claims.
4. Require `jti` if the profile uses per-token revocation.
5. Construct the lookup key from `issuer` and `jti`.
6. Query the revocation store.
7. If an active revocation record exists, reject the token.
8. If unrevoked, continue validating scopes/roles and authorization.

Pseudocode:

```text
function validateAccessToken(token, expectedIssuer, expectedAudience):
    jwt = verifyJwtAndParseClaims(token, expectedIssuer)
    require jwt.iss == expectedIssuer
    require audienceMatches(jwt.aud, expectedAudience)
    require jwt.exp is valid and not expired
    require jwt.jti exists

    key = makeRevocationKey(jwt.iss, jwt.jti)
    entry = revocationStore.get(key)
    if entry exists and entry.retainUntil > currentTime():
        reject("revoked token")

    require claimsAndAuthorizationPolicyPass(jwt)
    return jwt
```

Never query the revocation store using an unverified `jti`. Without prior verification, an attacker could supply arbitrary values to generate lookup load or target incorrect namespaces.

### 8.1. Check on Every Request or Only at Login?

If revocation must take effect nearly immediately, the recipient must check status on every protected request or use a state-distribution mechanism with equivalent guarantees. Checking only at login and caching the outcome in a long-lived session undermines revocation.

For high-risk actions, re-check state immediately prior to sensitive operations. An action already accepted and committed cannot be retroactively revoked.

## 9. Caching Lookup Results and Consistency Issues

Revocation lookups can become a significant cost at high request volumes. Caching lowers load, but affects revocation propagation time.

### 9.1. Caching Revoked Status

Caching **revoked** results is generally safer than caching unrevoked results. Once a token is confirmed revoked, retaining that result until `retainUntil` enables fast rejection. If un-revoking is ever supported, it requires a dedicated workflow and explicit cache invalidation.

### 9.2. Caching Unrevoked Status

Caching **unrevoked** (negative) results can delay revocation enforcement:

1. Instance A checks a token and caches "not revoked" for 2 minutes.
2. An administrator revokes the token.
3. Instance A continues honoring its stale cache for the remainder of the TTL.

If fast revocation is required, avoid negative caching or use a very short TTL paired with reliable invalidation. Pub/sub reduces latency, but requires handling dropped events, disconnected consumers, and node restarts.

### 9.3. Multiple Instances and Multiple Regions

If revocation data replicates asynchronously, another region may not yet see a new entry and continue accepting a revoked token.

Options depend on requirements:

- Use a store offering read-after-write or strong consistency for sensitive state.
- Query an authoritative source or route checks to the owning trust domain.
- Broadcast invalidation events with periodic reconciliation for missed events.
- Define the maximum acceptable revocation propagation delay explicitly.

Never claim "instant revocation" if the architecture relies on negative caches or asynchronous replication without bounded latency.

## 10. Fail-Open or Fail-Closed When the Revocation Store Fails?

If the revocation store is unreachable, the verifier cannot tell whether a token has been revoked. This is a security-versus-availability trade-off that must be specified in the profile.

| Policy | Behavior | Trade-off |
| --- | --- | --- |
| **Fail-closed** | Reject requests when revocation status cannot be verified | Stronger security, but store outages disrupt service |
| **Fail-open** | Skip revocation check and proceed if other checks pass | Higher availability, but risks accepting revoked tokens |
| **Bounded grace mode** | Rely on recent cached state within a defined window | Must bound cache age, failure modes, and eligible token scope |

For sensitive operations such as security setting changes, payments, or administration, fail-closed is usually appropriate. Where business needs force fail-open, bound the duration, scopes, and eligible endpoints, while logging degraded state and alerting.

Do not confuse "entry not found" with "store unreachable." No entry means not revoked; timeouts or connection failures represent an unknown state.

## 11. Single-Token Revocation vs. Session-Wide Revocation

`jti` identifies **one specific JWT**. If a user holds multiple access tokens, revoking one `jti` does not revoke the others.

| Goal | Appropriate Mechanism |
| --- | --- |
| Revoke one access token | Denylist by `issuer` and `jti` |
| Revoke one refresh token | Revocation by refresh token ID and rotation policy |
| Revoke all tokens in a session | Session identifier such as `sid` or server-checked session version |
| Revoke all sessions of a user | User/session version or account status |
| Revoke a compromised signing key | Key-level trust policy removing the key from accepted key sets |

To revoke an entire session, include a `sid` claim in tokens and maintain server-side session state. Upon logout or detected intrusion, invalidate the session identifier so all tokens tied to it are rejected per profile.

Never share one `jti` across multiple access tokens for the same user if per-token revocation is needed; doing so eliminates the ability to distinguish individual issuances.

## 12. Distinguishing Revocation From Replay Prevention

Revocation lists and replay detection are related, but not identical:

- **Revocation:** marks a token as no longer accepted from a given point onward.
- **Replay prevention:** stops a valid message or proof from being reused repeatedly outside protocol rules.

A `jti`-based denylist does not prevent replay before the token is revoked. A copied bearer token can be reused freely until it expires or is explicitly revoked.

If a protocol requires one-time tokens, the system must persist consumed state and execute an atomic check-and-mark transition so two concurrent requests cannot both pass. With DPoP or proof-of-possession, validate the proof, nonce/replay window, and bindings per the applicable RFC; access token `jti` alone is not sufficient.

## 13. Protecting the Revocation Store

The revocation store is part of the verification trust boundary. If an attacker can edit or delete records, they can make revoked tokens acceptable again. If they can insert arbitrary records, they can cause mass denial of service against legitimate tokens.

Required controls:

- Only authorized components may write or delete revocation state.
- Separate read and write permissions; verifiers generally need read-only access.
- Secure connections and credentials to the store.
- Protect stored data and backups per data protection policy.
- Audit all revocation, restoration, and deletion operations.
- Rate-limit revocation endpoints to prevent abuse as a denial-of-service vector.
- Never log raw JWTs, access tokens, or refresh tokens.
- Validate format and bound lengths of `iss` and `jti` before constructing keys.
- Protect against unauthorized tampering/deletion and monitor for anomalous entry count spikes.

Revocation requests must be authenticated and checked for ownership/authorization. Never let a user revoke another subject's token simply by submitting an arbitrary `jti`.

## 14. Capacity and Performance

TTLs bound storage growth because each revoked token entry only needs to persist until the token can no longer be accepted.

Simple estimate:

```text
activeRevocationEntries
    ≈ revocationsPerSecond × averageRetentionSeconds
```

For example, if the system averages 20 revocations per second and an average retention of 3,600 seconds:

```text
20 × 3600 = 72,000 active entries
```

This is a rough approximation; actual capacity also depends on key/value sizes, indexes, replication, audit metadata, and token lifetime distributions.

For stable operations:

- Use automatic TTL expiration to clean up expired entries.
- Cap the size of `jti` and `issuer`.
- Index/key properly by `issuer` and `jti`.
- Avoid full-list scans on every request.
- Monitor active entry counts, write rates, lookup rates, and latency.
- Run background cleanup batches if the datastore lacks native TTL support.
- Never evict entries before `retainUntil` solely to save space.

For high-revocation workloads, size capacity using peak revocation rates and maximum token lifetimes rather than averages alone.

## 15. Common Design Mistakes

### 15.1. Retaining Revocation Entries Indefinitely

This causes the denylist to grow forever even after tokens expired long ago.

**Fix:** calculate `retainUntil` from `exp` plus clock skew; use proper TTLs and check logical expiration.

### 15.2. TTL Shorter Than the Token's Acceptance Window

If verifiers allow clock skew but TTL omits leeway, tokens can become accepted again after the entry is purged.

**Fix:** use `exp + maximumAcceptedClockSkew` as the retention boundary.

### 15.3. Keying Only by `jti` Without `issuer`

Two issuers may emit identical `jti` values; key collisions cause cross-issuer false revocations.

**Fix:** namespace by issuer/trust domain and verify issuer before lookup.

### 15.4. Accepting Tokens Without `jti`

The system cannot precisely look up a token that lacks an identifier.

**Fix:** mandate `jti` in profiles needing per-token revocation, or use a separately defined session-level mechanism.

### 15.5. Overly Long Negative Caching

Stale "not revoked" caches allow tokens to continue passing after revocation has been recorded.

**Fix:** disable negative caching when immediate revocation is needed; otherwise keep TTL very short with invalidation/consistency guarantees.

### 15.6. Unbounded Fail-Open Behavior

When the store fails, the system bypasses all revocation checks and keeps accepting tokens indefinitely.

**Fix:** define risk-based failure policies, cap degraded mode duration, log, and alert.

### 15.7. Trusting `jti` Before Verifying the JWT

An attacker can submit forged tokens with arbitrary `iss` or `jti` values to trigger lookup load or abuse wrong namespaces.

**Fix:** perform cryptographic and trusted-issuer verification before using claims in security decisions.

### 15.8. Assuming Revoking One `jti` Logs Out All Devices

Each token can have a distinct `jti`; revoking one token does not invalidate others.

**Fix:** use session identifiers, token families, or version state when session/account-wide revocation is required.

## 16. Test Scenarios

| Scenario | Expected Result |
| --- | --- |
| JWT with unrevoked `jti` and valid signature | Proceeds to claims/authorization checks |
| JWT whose issuer and `jti` are in denylist | Rejected |
| Two issuers using identical `jti` | Revoking under one issuer does not affect the other |
| Token revoked near `exp` | Entry retained until `exp + leeway` |
| Token already past acceptance window before revoke | No new entry required |
| Token missing `jti` in required profile | Rejected |
| Token missing `exp` in profile requiring expiration | Rejected |
| Wrong type or invalid `exp` | Rejected; no default TTL fallback |
| Revoking same token multiple times | Idempotent outcome; no duplicate entries |
| Store timeout | Configured fail-open/closed/grace policy enforced |
| Active negative cache after revocation | Delay measured and confirmed within SLA via invalidation/TTL |
| Two replicas reading state post-revoke | Consistent results within committed revocation latency |
| Unauthorized caller invokes revoke | Rejected without writing an entry |
| Revoked token with invalid signature | Rejected at cryptographic verification; unverified claims never trusted |
| Multiple tokens in one session | Revoking one `jti` blocks only that token; session revoke blocks session tokens per profile |

## 17. Design Checklist

- [ ] Profile mandates `jti` for individually revocable tokens.
- [ ] Every token issuance gets a distinct `jti` that is never reused.
- [ ] Revocation store key includes issuer/trust domain and `jti`.
- [ ] JWTs undergo cryptographic and issuer verification before trusting `jti`/`exp`.
- [ ] Raw JWTs or refresh tokens are never stored in the denylist.
- [ ] Unique constraints and idempotent revocation writes are enforced.
- [ ] Records clearly store `revokedAt` and `retainUntil`.
- [ ] TTL is calculated from `exp + clockSkew` with no premature eviction.
- [ ] Profile defines handling for missing `jti` or `exp`.
- [ ] Status is checked on every request requiring revocation guarantees.
- [ ] Negative caches use very short TTLs or are invalidated by revocation events.
- [ ] Multi-instance/multi-region consistency policies and revocation latency SLAs are defined.
- [ ] Clear fail-open/fail-closed policies govern store unavailability.
- [ ] Revocation store write/delete permissions, connections, audits, and backups are protected.
- [ ] Session/family revocation exists if multiple tokens must be revoked together.
- [ ] Revocation is not confused with replay prevention.
- [ ] Entry count, TTLs, lookup latency, store errors, and propagation delay are monitored.

## 18. Self-Check Questions

**Question 1.** What is the `jti` claim used for?

**Answer:** Uniquely identifying a JWT so it can be referenced, revoked, or subjected to replay-prevention policies per profile.

**Question 2.** Why should the revocation key include both `iss` and `jti`?

**Answer:** Because two different issuers can generate identical `jti` strings; namespacing by issuer prevents accidental cross-issuer revocations.

**Question 3.** Until when should a revocation record be retained?

**Answer:** At least until the token can no longer be accepted: typically `exp` plus the profile's maximum clock skew.

**Question 4.** Should the full JWT be stored in the revocation store?

**Answer:** No. Store `issuer` and `jti` (or a digest); raw JWTs are bearer credentials and may contain sensitive data.

**Question 5.** Can a token lacking `jti` be individually revoked via a `jti` denylist?

**Answer:** No. Profiles requiring per-token revocation must mandate `jti`, or else use a different session-level mechanism.

**Question 6.** Why can caching "not revoked" results be dangerous?

**Answer:** Because stale caches can continue permitting tokens after revocation state has been written.

**Question 7.** Does a revocation list prevent token replay before the token is revoked?

**Answer:** No. It only blocks tokens after revocation state is recorded and observed; replay prevention requires separate mechanisms.

**Question 8.** When the revocation store fails, what does fail-open mean?

**Answer:** The system skips the revocation check and may continue accepting tokens; this preserves availability at the risk of accepting revoked tokens.

## 19. Standard References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): defines `jti`, `exp`, `iss`, and JWT claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT validation, issuer, algorithm, and token context controls.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): protocol for revoking access tokens and refresh tokens at the authorization server.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying token status via the introspection endpoint.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics relevant to endpoints and service responses.

**Key takeaway:** A `jti`-based revocation list allows invalidating a JWT before `exp`, provided keys are namespaced by issuer and claims are only used after verification. Retain records until `exp` plus maximum clock skew; never store raw tokens; control negative caching and cross-instance consistency. When session-wide revocation is required, use session/family identifiers; when replay prevention is required, add dedicated controls.
