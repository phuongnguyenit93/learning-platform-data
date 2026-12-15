# Caching Verification Results and Expiration and Revocation Constraints

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Performance and Operations. This article presents cache design for JWT verification systems in general, independent of programming language, platform, and framework.

## 1. Objectives and Problems to Solve

JWT verification can consume CPU for parsing, signature checking, decryption, or key lookup. Under high traffic, a repeatedly sent token can cause the system to repeat identical computations many times. Caching can reduce that cost by storing verified results and reusing them for a bounded period.

However, tokens expire, keys can be rotated or revoked, permissions can change, and a token can be revoked prior to expiration. If a cache retains positive results too long, the system keeps accepting expired credentials, revoked credentials, or tokens signed by untrusted keys.

The design must simultaneously achieve these goals:

- reduce the number of expensive cryptographic verifications;
- preserve issuer, audience, token profile, and algorithm rules;
- reject tokens after their validity window ends;
- bound revocation enforcement delay within a measurable SLA;
- respond properly when keys, policies, or issuer configurations change;
- prevent cache poisoning, cross-tenant leakage, and cache stampedes;
- maintain safe behavior when caches or state stores are unavailable.

Caching is strictly an optimization of verification. It must never become an independent source of truth and must never alter the semantics of the token profile.

## 2. Distinguishing Cache Layers

Not all JWT-related data should share one cache. Each layer has distinct data, identifier keys, lifetimes, and invalidation rules.

| Cache Layer | Stored Data | Purpose | Primary Risk |
| --- | --- | --- | --- |
| JWKS/key cache | JWKs, certificates, or public keys from trusted sources | Avoid fetching key sets continuously | Using a removed key or caching under wrong issuer |
| Signature verification cache | Valid signature result with key/algorithm info | Avoid recomputing signatures for the same token | Ignoring key revocation or new policy |
| Full token validation cache | Profile and claims verification result | Avoid repeating the entire validation chain | Accepting expired or revoked tokens |
| Revocation-state cache | Revoked/not-revoked status per token or grant | Reduce revocation-store queries | Stale `not-revoked` status |
| Authorization decision cache | Allow/deny decision for subject, action, and resource | Reduce policy evaluation cost | Permissions or resource state changed |
| Negative cache | Reusable rejection result | Reduce repeated processing of bad tokens or unknown keys | Abused to exhaust memory or cause false rejections |

**JWKS cache is not verification-result cache.** A JWKS cache stores public keys; a verification cache stores the outcome of a specific token verified by a specific key. One key can verify many tokens, whereas one token has one specific signing input and signature.

**Verification cache is not authorization cache.** A token may be cryptographically valid while the user has been locked, resource permissions changed, or current policy no longer allows the action. Credential verification results should be separated from authorization decisions.

## 3. Security Invariants the Cache Must Uphold

Before choosing a technology or TTL, define these invariants:

1. A cache hit is returned only for the exact token, exact issuer, exact token profile, and exact verification context.
2. A verification result is valid only under the algorithm, key, and policy that produced it.
3. Never cache success if signature, claims, audience, or profile have not been fully checked at the cache layer being implemented.
4. Cache lifetime must never extend the window during which a token is accepted.
5. Revocation state must refresh within the committed delay bound.
6. When key trust or validation policy changes, stale cache results must be invalidated or become unlookupable.
7. Never use token-supplied data directly as a namespace or cache key susceptible to injection.
8. Cache unavailability must never become a reason to accept unverified tokens.
9. Never record raw tokens or secrets in logs, metrics, traces, or cache key names.
10. Caches must enforce capacity bounds, TTLs, and defenses against resource-exhaustion requests.

A cache hit must yield the exact same security outcome as re-running the validator at the current instant, within defined dynamic-state SLAs.

## 4. Defining Exactly What Is Cached

### 4.1. Caching Signature Results

This layer records only that the token's signing input and signature verified with a specific public key/secret under a specific algorithm.

On a cache hit, the system must still run remaining checks such as:

- issuer and audience per endpoint;
- token type/profile;
- `exp`, `nbf`, `iat`, and token age limits;
- required claims and data types;
- revocation status;
- sender constraint or request binding if required by profile;
- authorization under current policy.

The benefit is skipping signature computation, while the validator remains responsible for checking claims and current state.

### 4.2. Caching Full Verification Results

This layer may store a verified outcome containing normalized claims, issuer, audience, profile, algorithm, key thumbprint, verification timestamp, and cache deadline.

Ensure time-dependent or dynamic-state checks are re-evaluated on cache hits, or entries expire/invalidate before those conditions change.

For instance, if an entry caches a `not_revoked` result, its TTL must fall within revocation data freshness bounds. If policy can change immediately, the cache key needs a policy version or the system must emit invalidation events.

For proofs or assertions with single-use semantics, never cache an "accepted" state in a way that skips consumption. For example, a DPoP proof may require per-request replay checking of `jti`, server nonce, and `htm`/`htu`/`ath` binding. Cryptographic signature computation may be reused, yet every use must still validate request context and consume one-time state. Sending the exact same proof a second time must be rejected per replay policy, even when its signature hits cache.

### 4.3. Caching Authorization Decisions

Allow/deny decisions usually depend on more than the token: subject, client, tenant, resource, action, account status, ownership relations, and policy version.

If caching authorization, the key must reflect sufficient context, such as:

- subject reference;
- client/actor;
- tenant;
- resource ID or resource version;
- action;
- policy version;
- environmental attributes affecting the decision.

Never use a "user authenticated" cache entry to infer that every user action is permitted. Token authentication and permission authorization are two distinct decisions.

## 5. Designing Cache Keys Without Leaking Tokens

Never use raw JWTs as visible cache keys in a distributed cache. Cache keys can appear in dashboards, traces, dumps, statistics, or admin tools.

One way to build a fingerprint is HMAC over the exact bytes of the token:

~~~text
tokenFingerprint = HMAC-SHA-256(
    cacheFingerprintKey,
    exactSerializedToken
)
~~~

Then construct a namespaced cache key:

~~~text
cacheKey = (
    cacheSchemaVersion,
    issuerId,
    tokenProfileId,
    expectedAudience,
    verifierPolicyVersion,
    issuerConfigVersion,
    tokenFingerprint
)
~~~

Roles of these components:

- `issuerId`: prevents using Issuer A's results for Issuer B;
- `tokenProfileId`: separates access tokens, ID Tokens, assertions, and proofs;
- `expectedAudience`: prevents reusing results verified for a different resource;
- `verifierPolicyVersion`: invalidates entries when allowlists or validation rules change;
- `issuerConfigVersion`: binds entries to the trust configuration/JWKS policy version;
- `tokenFingerprint`: uniquely identifies the serialized token.

The HMAC fingerprint key must be managed as a dedicated secret, never reusing signing or encryption keys. Rotating the fingerprint key changes the cache namespace or triggers controlled cache clearance.

Never hash only the payload or `jti` to represent a token. Two JWTs with identical claims yet different signatures, headers, issuers, or keys do not necessarily share semantics. Fingerprinting the entire serialized token distinguishes the exact verified bytes.

Never use `kid` alone as a cache key. `kid` is not guaranteed unique across issuers, may be reused after rotation, and does not fully identify key material. When binding caches to keys, store the verified public key thumbprint or key version.

## 6. Binding TTL to JWT Expiration

### 6.1. Final Acceptance Timestamp

The `exp` claim specifies the time after which a JWT is no longer accepted. If the validator applies clock-skew leeway, define the exact validity cutoff per policy.

Let:

- `now`: current verification timestamp;
- `exp`: expiration timestamp from token;
- `L`: clock-skew leeway permitted by policy;
- `Tmax`: maximum cache TTL.

If policy allows leeway past `exp`, the maximum acceptance deadline is:

\[
D_{exp} = exp + L
\]

Baseline cache lifetime:

\[
TTL_{exp} = \max(0,\ \min(T_{max}, D_{exp} - now))
\]

This ensures cache entries never outlive the window during which the validator accepts the token under the chosen time policy.

If the system applies no leeway, set `L = 0`. Never arbitrarily increase leeway to compensate for unsynchronized clocks.

### 6.2. Do Not Cache Near-Expiry Tokens Too Long

Example:

- current time: 12:00:00;
- `exp`: 12:00:20;
- leeway: 0;
- max cache TTL: 60 seconds.

The effective TTL cannot be 60 seconds; only 20 seconds remain. The token must be rejected once expired, even if the cache entry has not yet been physically evicted.

One safe implementation caps entry TTL at the acceptance deadline. Another caches longer while **mandating re-validation of `exp` on every cache hit**; the second approach is more complex and must never skip the time check.

### 6.3. Binding to Maximum Age via iat

Some profiles enforce a maximum token/proof age based on `iat`, in addition to `exp`. If a token is accepted for at most `A` seconds after issuance, the maximum age deadline is:

\[
D_{age} = iat + A + L
\]

Then:

\[
D_{token} = \min(exp + L,\ iat + A + L)
\]

If the profile requires `iat` and a max age, caching must never allow the token to persist past this deadline. Profiles may differ in `A`; never use one global bound for all JWT types.

### 6.4. Zero or Negative TTL

If `exp` or the max-age deadline has passed, create no positive cache entry. Return the expired result from the validator.

Never round TTL up to the nearest second if doing so lets an entry survive past the deadline. When converting seconds to milliseconds or cache TTL units, round in the direction that never extends acceptance.

## 7. Constraints with nbf, iat, and Clock Skew

`nbf` defines the time before which a token is not yet accepted. `iat` is issuance time and may be used to enforce max age or detect future-issued tokens.

When caching results:

- never create a positive entry before the token satisfies `nbf`;
- on cache hits, recheck current time if an entry could be used across `nbf`, `exp`, or max-age boundaries;
- apply an identical leeway policy across all nodes;
- reject `iat` too far in the future beyond threshold;
- prevent a slow-clock node from accepting a token longer than other nodes outside policy.

JWT `NumericDate` values are based on UTC time. Synchronize clocks across issuers, verifiers, and cache nodes. Cache TTLs should rely on monotonic timers for in-process durations, whereas claim checks rely on synchronized UTC clocks.

If system time jumps backward or a clock source fails, never use caches to mask the error. Alert, enforce safe time policies, and avoid extending acceptance deadlines.

## 8. Binding TTL to Revocation Status

JWTs do not inherently provide immediate revocation. A signed JWT continues passing signature checks until expiration unless the system introduces state or blocking mechanisms.

Common models:

| Model | How It Works | Characteristics |
| --- | --- | --- |
| Short-lived token | Short-lived access tokens | Limits window of exposure after compromise/revocation |
| Denylist by `jti` | Records specific revoked tokens | Requires lookup and issuer namespacing |
| Denylist by fingerprint | Records revoked token fingerprints | Useful when tokens lack reliable `jti` |
| Grant/session version | Compares token version against current state | Can revoke all tokens for a grant/session |
| Introspection | Queries authorization server for token state | Centralized state, introduces network dependency |
| Signing key revocation | Distrusts a key or key version | Affects all tokens signed with that key |
| Account/client disable | Checks subject or client status | May require dynamic state lookup |

If the system does not check denylists, introspection, grant versions, or key status, never claim JWTs can be revoked immediately. In that case, practical bounds are token lifetime and controls at other layers.

## 9. Distinguishing Cached Revoked vs. Not-Revoked Status

The two outcomes carry different risks:

**Revoked:** caching a rejection is usually safe until token expiration or state renewal. Keeping it longer than necessary primarily risks falsely rejecting a validly reissued credential; therefore, namespace and version carefully.

**Not revoked:** this is a negative revocation-query outcome. Caching it too long allows revoked tokens to remain accepted.

For example, the revocation store marks a token revoked at 12:00:00. A resource server retains a `not_revoked` cache entry until 12:05:00. Without invalidation, the system may accept the token for nearly 5 extra minutes.

Therefore, for `not_revoked` results, set:

\[
D_{revocation} = checkedAt + T_{revocationCacheMax}
\]

`T_revocationCacheMax` must be less than or equal to the committed maximum revocation delay, accounting for propagation and invalidation latency.

Never cache revocation-store query failures as `not_revoked`. Timeouts, connection failures, or invalid responses represent **unknown** status, not proof the token is unrevoked.

## 10. Determining the Final Cache Expiration

A positive cache entry must persist only until the earliest relevant deadline.

For example:

- `D_exp`: end of token acceptance window;
- `D_age`: max token age cutoff if defined by profile;
- `D_rev`: when `not-revoked` status must be refreshed;
- `D_key`: when key/trust material must be re-evaluated per policy;
- `D_policy`: when current policy/configuration expires;
- `D_max`: operational maximum TTL cap.

Final deadline:

\[
D_{cache} = \min(D_{exp}, D_{age}, D_{rev}, D_{key}, D_{policy}, D_{max})
\]

Remaining TTL:

\[
TTL = \max(0,\ D_{cache} - now)
\]

Include only deadlines that actually apply. If a profile has no max-age, omit `D_age`. If there is no online revocation check, do not fabricate `D_rev`; instead document that revocation is bounded by token TTL or key policy.

If a cache hit re-evaluates a particular condition directly, the entry need not be bounded by that condition's deadline; however, never omit deadlines for state that the cache entry substitutes for.

## 11. Revocation by jti, Fingerprint, and Grant

### 11.1. Denylist by jti

If the token profile provides `jti` and the issuer guarantees uniqueness within the appropriate scope, you can build a revocation key:

~~~text
revocationKey = namespace(
    issuerId,
    tokenProfileId,
    jti
)
~~~

Never use bare `jti` globally across the whole system. Two issuers can generate identical values; one issuer can have distinct profiles or namespaces.

Denylist entries usually must survive until the end of the token's acceptance window. Do not purge the entry right at `exp` if verifiers apply leeway. When a token is revoked prior to `exp`, retain the entry long enough for every verifier to reject it.

### 11.2. Denylist by Token Fingerprint

If tokens lack `jti`, or `jti` is untrusted, use an HMAC fingerprint of the serialized token. This identifies exact token bytes without storing raw credentials in the revocation store.

Manage HMAC key versions. During key rotation, maintain compatible lookups for old entries while tokens remain valid, or proactively migrate/invalidate as planned.

### 11.3. Grant or Session Version

A token can carry a claim like session/grant version. Resource servers compare that version against current grant/session state.

Upon grant revocation or full-session logout, increment the version or mark the grant revoked. Tokens bearing older versions are rejected.

Caches of version state must have TTLs matching the revocation SLA. If an old version stays cached for 10 minutes, incrementing the version at the authorization server will not take immediate effect at resource servers.

## 12. Cache Invalidation on Revocation

Three approaches are commonly combined:

**Short TTL:** guarantees stale state expires naturally within the chosen bound. Simple, but creates maximum revocation delay close to TTL.

**Push invalidation:** the revocation service emits events when tokens/grants/sessions are revoked. Nodes purge matching entries. Must handle disconnects, duplicate events, out-of-order delivery, and newly started nodes.

**Versioned namespace:** cache keys include revocation epoch, grant version, or policy version. When versions increment, stale entries become unreachable even before physical eviction.

A solid operational pattern uses push invalidation to cut latency alongside TTL as a safety ceiling if events drop. Versioned namespaces avoid scanning entire caches.

Invalidation events should carry:

- issuer and profile namespace;
- token `jti` or pseudonymized grant/session reference;
- monotonic version/sequence number;
- timestamp;
- reason code;
- affected scope.

Never include raw JWTs in events. Consumers must process events idempotently and ignore events older than current version.

## 13. Key Rotation and Signing Key Revocation

A verification-result cache can keep treating a token as valid even after the signing key disappears from JWKS. This is why entries must bind to key identity and trust configuration.

An entry should retain:

- issuer ID;
- selected `kid`;
- key thumbprint or key version;
- algorithm;
- JWKS/configuration version;
- key verification timestamp;
- key trust deadline or policy.

`kid` is solely a selection label, insufficient to identify key material. If the same `kid` is reused for a different key, stale caches can cause confusion. Use the thumbprint or version of the verified public key.

During normal rotation:

1. Issuer publishes the new key in JWKS.
2. Verifier fetches the key set and updates version.
3. New tokens are signed with the new key.
4. During overlap, tokens using the old key remain accepted per policy.
5. Once the old key is removed and the transition window ends, invalidation or version change renders old cache entries invalid.

During key compromise:

- mark the key thumbprint/version revoked;
- push invalidation across all nodes/regions;
- do not wait for routine JWKS TTL when the incident demands urgent containment;
- reject tokens signed by the compromised key;
- inspect related caches and downstream decision caches;
- track elapsed time from revocation issuance to the final actual acceptance/rejection.

If verification caches cannot be emergency-invalidated, their TTL directly extends the exposure window of a compromised signing key.

## 14. Versioning Verifier Policy and Configuration

Cached outcomes become wrong when policies change, even if tokens and signatures stay identical.

Impacting changes include:

- algorithm allowlists;
- issuer allowlists;
- expected audience;
- token profile or `typ`;
- required claims;
- clock skew and max token age;
- key size/curve policy;
- sender-constraint rules;
- revocation policy;
- tenant/resource mappings.

Include `verifierPolicyVersion` in the cache key. When policies change, bump the version or rotate namespaces. Do not rely purely on waiting out old TTLs if the change addresses an urgent security requirement.

Maintain consistent version rollouts across nodes. If some nodes run the new version while others run the old one, decisions can diverge by node. Monitor active versions and consider draining un-updated nodes from sensitive traffic.

## 15. Negative Caching and Cache Poisoning Protection

### 15.1. Caching Invalid Tokens

Certain deterministic rejections may be cached, such as:

- malformed token structure;
- invalid signature;
- policy-disallowed algorithm;
- nonexistent `kid` after a bounded JWKS refresh;
- unsupported token profile for the endpoint.

TTLs must be short and capacity strictly bounded. Attackers can send endless random tokens to fill negative caches.

Never cache transient infrastructure failures as permanent token invalidity. For instance, a JWKS endpoint timeout is `verification_dependency_unavailable`, not `invalid_signature`. When dependencies recover, the validator must have a chance to retry.

### 15.2. Caching Unknown kid

An unknown `kid` can trigger a JWKS refresh. If every request with a distinct `kid` hits the JWKS endpoint, an attacker can trigger a refresh storm.

Mitigations:

- single-flight refresh per issuer;
- rate-limit refreshes;
- short negative caching for missing `kid`;
- cap `kid` count and header length;
- never fetch URLs provided by tokens;
- recheck keys after a successful JWKS refresh;
- if still absent, reject the token.

Negative caches must invalidate whenever the JWKS version changes, ensuring newly published keys are not rejected longer than needed.

### 15.3. Never Cache Unknown Status as Valid

If the revocation service, JWKS endpoint, or policy service fails to respond, the state is unknown. Never coerce unknown to `not_revoked`, `trusted_key`, or `valid_token` merely to boost availability.

Failure policies must match endpoint risk. For sensitive operations, failing closed is typically mandatory when required state cannot be confirmed.

## 16. Distributed Caching, Consistency, and Multi-Region

In multi-node deployments, local caches can diverge across nodes. For example, Node A receives a revoke event and evicts the entry, while Node B misses the event and continues returning a cache hit.

Questions to answer:

- What consistency model governs revocation state?
- How are invalidation events retried and replayed?
- How does a newly booted node learn the current version?
- Can local caches operate when the distributed cache disconnects?
- What maximum stale state can multi-region deployments tolerate?
- Can stale or out-of-order events roll state backward?

Use monotonic sequence/version numbers so old events never overwrite newer state. When a node stays disconnected past its allowed window, it must resynchronize state before resuming token acceptance on endpoints requiring near-real-time revocation.

Do not assume eventual consistency suffices for every use case. If the business requires near-instant revocation, use a state store with matching consistency or online introspection; caches must enforce clear invalidation and staleness limits.

## 17. Cache Outages and Fail-Open / Fail-Closed Choices

Distinguish verification-result caches from security state stores:

| Failing Component | Considerations |
| --- | --- |
| Verification cache unavailable | Bypass cache and verify cryptographically using trusted keys |
| JWKS cache unavailable, valid key set still cached | Use stale keys strictly within approved policy limits |
| No trusted key and JWKS endpoint failing | Cannot verify signature; reject or return dependency error |
| Revocation store failing | Never assume unrevoked; fail closed on endpoints requiring this check |
| Invalidation bus failing | Bound stale cache lifetime; resynchronize version before continuing |
| Authorization cache failing | Re-evaluate policy if data suffices; never auto-allow |
| Policy/config service failing | Use versioned config within safe lifetime or reject per policy |

A verification cache only skips recomputing already-verified results. On cache misses when trusted keys are available, verify directly.

When a cache is the sole repository of revocation state or grant versions, cache outages carry different security implications. Never apply one blanket fail-open rule across all cache types.

## 18. Capacity, Eviction, and Stampede Prevention

Caches must bound:

- total entries and entries per issuer/tenant;
- claim/metadata size per entry;
- total memory footprint;
- maximum TTL;
- concurrent JWKS refreshes;
- requests waiting on the same key;
- rate of negative entry creation.

Use LRU/LFU or suitable eviction policies, ensuring eviction never weakens validation. When an entry is evicted, re-verify the token or re-query required state.

To prevent cache stampedes:

- single-flight: concurrent requests for the same token trigger one verification/refresh;
- request coalescing per issuer or key;
- jitter that shortens TTL toward earlier expiration, never extending deadlines;
- bounded concurrency and timeouts;
- circuit breakers for external dependencies;
- `stale-while-revalidate` only when policy allows and never on sensitive revocation state without staleness bounds.

Never use `stale-while-revalidate` to keep accepting revoked tokens when the SLA requires prompt revocation.

## 19. Observing Performance and Revocation Latency

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `jwt_verify_cache_hit_total` | Cache hits for verification results |
| `jwt_verify_cache_miss_total` | Cache misses |
| `jwt_verify_duration_seconds` | Verification duration on misses |
| `jwt_verify_cache_entry_ttl_seconds` | Remaining TTL or TTL bucket |
| `jwt_revocation_lookup_duration_seconds` | Cost of revocation state lookup |
| `jwt_revocation_cache_hit_total` | Hits on revocation state cache |
| `jwt_revocation_invalidation_delay_seconds` | Delay from revoke event to invalidation |
| `jwt_key_cache_version` | Active key set version |
| `jwt_unknown_kid_refresh_total` | Refreshes triggered by unknown keys |
| `jwt_cache_eviction_total` | Evicted entries |
| `jwt_cache_dependency_error_total` | Cache/store dependency errors |

Never use raw tokens, token fingerprints, `jti`, emails, or subjects as metric labels. Use low-cardinality labels like issuer alias, profile, algorithm, result class, and region.

Measure end-to-end revocation delay:

\[
RevocationDelay = t_{lastAcceptedAfterRevoke} - t_{revokeRequested}
\]

The goal is keeping this value within the committed SLA. Track p50/p95/p99 and maximum; averages can hide one stale node or region.

Distinguish high cache hit ratios from a secure system. A high hit ratio means nothing if caches retain positive results too long or invalidation fails.

## 20. Pseudocode for Creating and Using a Positive Validation Cache

~~~text
function validateJwt(request, token):
    profile = endpointPolicy.expectedProfile
    issuer = selectTrustedIssuerCandidate(token, endpointPolicy.trustedIssuers)

    require issuer exists
    header = parseBoundedProtectedHeader(token)
    require header.alg in endpointPolicy.allowedAlgorithms(profile)

    fingerprint = HMAC_SHA256(cacheFingerprintKey, exactBytes(token))

    cacheKey = buildKey(
        issuer.id,
        profile.id,
        endpointPolicy.expectedAudience,
        endpointPolicy.policyVersion,
        issuer.configurationVersion,
        fingerprint
    )

    entry = verificationCache.get(cacheKey)

    if entry exists:
        require entry.keyThumbprint is currently trusted
        require entry.policyVersion == endpointPolicy.policyVersion
        require timeClaimsStillValid(entry.claims, currentUtcTime)
        require revocationStateFreshOrRechecked(entry, request)
        return verifiedClaims(entry.claims)

    key = trustedKeyResolver.resolve(issuer, header.kid, header.alg)
    claims = verifySignatureAndValidateFullProfile(token, key, profile)

    revocation = checkRevocation(claims, issuer, profile)
    require revocation == NOT_REVOKED

    deadline = min(
        effectiveTokenExpiry(claims, profile),
        maxTokenAgeDeadline(claims, profile),
        revocationFreshUntil(revocation),
        keyTrustDeadline(key, issuer),
        policyValidityDeadline(endpointPolicy),
        currentUtcTime + endpointPolicy.maxVerificationCacheTtl
    )

    ttl = deadline - currentUtcTime
    if ttl > 0:
        verificationCache.put(
            cacheKey,
            value = verifiedClaimsAndProvenance(claims, key, policy),
            ttl = ttl
        )

    return verifiedClaims(claims)
~~~

This is illustrative pseudocode. Time, revocation, issuer selection, and key trust functions must match the exact profile. If a cache hit skips re-checking revocation state, the entry's deadline must be bounded by `not_revoked` max freshness and must be invalidated on revoke events.

Never return `ACCEPT` simply because an entry exists. Verify policy version, trust material, and any dynamic condition not guaranteed by the entry.

## 21. Cached Verification Flow Diagram

~~~mermaid
flowchart TD
    A["Receive JWT"] --> B["Bounded parse and select profile"]
    B --> C["Select issuer from trust configuration"]
    C --> D["Compute HMAC fingerprint and cache key"]
    D --> E{"Verification cache hit?"}
    E -- "Yes" --> F["Check policy/key version and time claims"]
    F --> G["Check revocation freshness or re-query"]
    G --> H{"All conditions still valid?"}
    H -- "Yes" --> I["Return verified claims"]
    H -- "No" --> J["Delete entry and run full validation"]
    E -- "No" --> J
    J --> K["Fetch key from trusted JWKS"]
    K --> L["Verify signature and token profile"]
    L --> M["Check revocation"]
    M --> N{"Valid and not revoked?"}
    N -- "No" --> O["Reject"]
    N -- "Yes" --> P["Compute max cache deadline"]
    P --> Q["Store entry if TTL is positive"]
    Q --> I
~~~

Cache hits skip work already proven valid; time-dependent checks, trust versions, and revocation state must still be guaranteed.

## 22. Example Calculation of TTL and Revocation Delay

Suppose:

- `now` = 10:00:00;
- `exp` = 10:05:00;
- clock skew leeway = 10 seconds;
- max verification cache TTL = 60 seconds;
- revocation status was just checked at 10:00:00;
- max age of `not_revoked` result = 15 seconds;
- key trust and policy remain valid longer.

Then:

- policy token deadline = 10:05:10;
- max cache deadline = 10:01:00;
- revocation freshness deadline = 10:00:15.

The final deadline is 10:00:15, as it expires earliest. Effective TTL is 15 seconds.

If the token is revoked at 10:00:07 and the invalidation event drops, the `not_revoked` cache entry could still be served until 10:00:15. Maximum delay in this example is 8 seconds after revocation. If the system requires under 1-second delay, a 15-second TTL fails the SLA; more reliable invalidation or online state checks are needed.

This example demonstrates that TTL must derive from revocation requirements and token lifetime, not hit ratio alone.

## 23. Testing Caches and Expiration/Revocation Constraints

| Group | Test Case | Expected Result |
| --- | --- | --- |
| Positive cache | Valid token verified once, repeated request | Cache hit, outcome still complies with profile |
| Cache isolation | Same token hits endpoint with different audience | Wrong-audience entry never reused |
| Profile isolation | ID Token sent to access token endpoint | ID Token cache entry never reused |
| One-time proof | Identical DPoP proof sent twice while signature cache hits | Replay rejected; cache does not skip `jti`/nonce consumption |
| Issuer isolation | Two issuers share `kid` | Caches/keys never crossed |
| Policy version | Allowlist or claim policy changes | Old-version entries never reused |
| Expiry | Cache entry near `exp` | TTL never exceeds acceptance deadline |
| Expiry boundary | Request at/after expiration | Rejected per time rules |
| Max age | `iat` exceeds max age | Rejected even if stale cache entry remains |
| Nbf | Token prior to `nbf` | No positive entry created |
| Revocation | Token revoked while `not_revoked` cache is live | Invalidation or TTL enforces rejection within SLA |
| Grant revoke | Grant version increments | Tokens with old version rejected |
| Key revoke | Key thumbprint revoked | Cache entries signed by that key invalidated |
| Key rotation | Old/new keys during overlap | Accepted accurately within policy window |
| Unknown kid | Many requests with unknown `kid` | JWKS refresh rate-limited/single-flighted |
| Revocation outage | Revocation store times out | Unknown never coerced to not-revoked |
| Cache outage | Verification cache down | Verifies directly if trusted dependencies remain available |
| Distributed invalidation | Node A gets revoke, Node B drops event | B refreshes version within stale bound |
| Out-of-order event | Old version event arrives after new event | State never rolls backward |
| Cache poisoning | Different token/context crafts similar cache key input | Namespace/fingerprint prevents cross-use |
| Capacity | Attacker sends many random tokens | Cache bounded, no memory exhaustion |
| Logging | Cache misses/hits and errors | No raw tokens or secrets logged |

Test with fixed clocks and simulated revocation stores capable of controlling revoke timing, event delivery, timeouts, and replication lag. Test across multiple nodes/regions to measure actual delay rather than relying solely on adapter unit tests.

## 24. Incident Response When a Cache Accepts a Revoked Token

When a revoked token is discovered still being accepted:

1. Determine when revocation was recorded at the source.
2. Identify the last node/region that accepted the token after that time.
3. Identify which cache layer caused staleness: verification result, revocation state, JWKS, or authorization decision.
4. Inspect entry TTLs, key namespaces, policy versions, and invalidation events.
5. Flush or bump the affected namespace version; do not merely clear a dashboard metric.
6. If a signing key was compromised, invalidate that key thumbprint and related cache entries system-wide.
7. Audit side effects executed with the token during the stale window.
8. Measure end-to-end revocation delay against the SLA.
9. Remediate event loss, stale replicas, cache TTLs, or failure policies.
10. Add a regression test for the exact failing path.

Do not simply increase cache flush frequency without finding root cause. If key namespacing or issuer binding is broken, temporary flushes will not fix the underlying bug.

## 25. Common Design Mistakes

- Caching `valid=true` indefinitely.
- Using a fixed TTL longer than remaining token lifetime.
- Omitting max token age enforcement based on `iat`.
- Caching `not_revoked` too long relative to the revocation SLA.
- Treating revocation store timeouts as unrevoked status.
- Failing to invalidate caches on grant or signing-key revocation.
- Using `kid` alone as key identity.
- Sharing cache entries across issuers, audiences, or profiles.
- Conflating token validation with authorization decisions.
- Allowing per-node local caches to diverge unboundedly.
- Using `stale-while-revalidate` on sensitive revocation state.
- Caching infrastructure outages as permanent token invalidity.
- Allowing unknown `kid` to trigger JWKS refresh storms.
- Leaving negative caches and total capacity unbounded.
- Using raw JWTs as cache keys or metric labels.
- Failing to version policies/configurations.
- Assuming JWTs revoke immediately without supplementary revocation state.

## 26. Implementation Checklist

**Cache scope:**

- [ ] Separate JWKS cache, signature cache, full validation cache, revocation cache, and authorization cache.
- [ ] Explicitly define which checks are skipped on cache hits and which must re-execute.
- [ ] Cache keys include issuer, profile, audience, policy/config version, and token fingerprint.
- [ ] Token fingerprint uses a dedicated HMAC key; raw tokens never appear in keys/logs/metrics.

**Expiration:**

- [ ] TTL never exceeds `exp` deadline plus permitted leeway.
- [ ] Max token age enforced via `iat` when required by profile.
- [ ] `nbf`, `iat`, `exp`, and clock skew validated consistently.
- [ ] TTL calculated from earliest deadline, never rounded up to extend validity.
- [ ] Clocks synchronized across issuers, verifiers, and cache nodes.

**Revocation and keys:**

- [ ] Explicit revocation model defined: `jti`, fingerprint, grant/session version, introspection, or key revocation.
- [ ] `not_revoked` cache bounded within revocation SLA.
- [ ] Dependency errors never treated as `not_revoked`.
- [ ] Push invalidation, TTL fallback, or versioned namespaces implemented.
- [ ] Key rotation/revocation invalidates stale cache entries.
- [ ] Caches namespaced by issuer and key thumbprint/version.

**Distributed and operations:**

- [ ] Multi-node and multi-region consistency/freshness policies defined.
- [ ] Single-flight, rate limiting, and negative caching implemented for unknown `kid`.
- [ ] Cache capacity bounded and stampede protections active.
- [ ] Fail-open/fail-closed behavior defined individually per dependency.
- [ ] Metrics measure hit ratio and revocation delay without exposing credentials.
- [ ] Tests cover fixed clocks, dropped revoke events, out-of-order events, and cache outages.
- [ ] Runbook ready for handling tokens accepted after revocation.

## 27. Reference Documents

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): registered claims `exp`, `nbf`, `iat`, `iss`, `aud`, and `jti`.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and public key management.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification by profile, issuer, audience, and algorithm.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation at authorization servers.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying active token state.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token profile and related claims.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting token lifecycles and mitigating OAuth security risks.

**Key takeaway:** Caching reduces verification cost but must never extend token usage rights. Namespace entries by issuer, profile, audience, key, and policy; bound TTLs by token expiration and revocation freshness; invalidate when grants, keys, or policies change; and measure end-to-end latency from revocation to final acceptance. A cache hit is solely a mechanism to reuse verified outcomes within defined trust limits.
