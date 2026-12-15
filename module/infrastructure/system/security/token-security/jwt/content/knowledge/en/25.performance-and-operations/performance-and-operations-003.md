# Public Key Caching and JWKS Freshness

> **Chapter:** Performance and Operations  
> **Scope:** Security – JSON Web Token (JWT), part of module `SECURITY_TOKEN_SECURITY_JWT`. This article focuses on distributing, caching, refreshing, and revoking JWT verification keys in single-issuer or multi-issuer systems; it is independent of programming language or framework.

## 1. Why Is JWKS Caching Both a Performance and a Security Problem?

Resource servers commonly verify JWT signatures using public keys published by the issuer via a JSON Web Key Set (JWKS). Fetching JWKS remotely on every request adds latency, network dependency, and unnecessary load on the authorization server. Therefore, resource servers typically cache JWKS and reuse downloaded public keys.

However, key caching has a property distinct from general data caching: **cache freshness directly governs which tokens are trusted**.

- Too short a cache TTL causes excessive requests to the JWKS endpoint, increases latency, and makes the system fragile during temporary issuer outages.
- Too long a cache TTL delays recognition of new keys when the issuer rotates keys.
- A cache retaining a revoked public key can continue verifying forged tokens signed with a compromised private key.
- Unbounded JWKS refreshes on every unknown `kid` can create a DoS vector against the resource server or the issuer.
- A cache shared across multiple issuers can allow one issuer's key to mistakenly verify another issuer's token.

Accordingly, JWKS cache design must balance three goals:

1. **Performance:** minimize network round-trips and key parsing/validation cost.
2. **Availability:** continue serving valid tokens during transient network or JWKS endpoint failures within accepted risk bounds.
3. **Trust-state currency:** recognize new keys, retired keys, and compromised keys within a controlled timeframe.

No single TTL fits every system. TTL, stale-cache policy, refresh triggers, and emergency invalidation procedures must derive from token lifetimes, key rotation cadence, the threat model, and availability requirements.

## 2. JWKS and the Role of kid

### 2.1. JWK Set Structure

RFC 7517 defines JSON Web Key (JWK) and JSON Web Key Set (JWKS). A JWKS is a JSON object with a `keys` member containing an array of JWKs.

Example JWKS containing two RSA public keys for signature verification:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-2026-01",
      "use": "sig",
      "alg": "RS256",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "signing-2026-02",
      "use": "sig",
      "alg": "RS256",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

Notable members:

| Member | Meaning | What to Validate |
|---|---|---|
| keys | List of JWKs | Must be a structurally valid array. |
| kty | Key type, e.g., RSA or EC | Must match allowed algorithm and profile. |
| kid | Key ID, used to select the matching key | Only an identifier within a trust context, not proof that a key is trustworthy. |
| use | Public key use, e.g., sig or enc | Signature verification keys must suit signing/verification use. |
| key_ops | Operations permitted for the key | If present, must allow verify operations. |
| alg | Algorithm bound to the key if declared | Must not bypass the validator's algorithm allowlist. |
| n, e | RSA public key components | Must be parsed and validated against algorithm requirements. |
| crv, x, y | EC curve and public key coordinates | Must match permitted curve/algorithm. |
| x5c | X.509 certificate chain if used | Must apply corresponding trust/validation policy; presence alone does not confer trust. |

Verification JWKS endpoints should publish only public keys. Private signing keys must never be placed in a public JWKS. In particular, JWKs with `kty` of `oct` contain symmetric keys in member `k`; that secret value must never be exposed on a public JWKS endpoint. For RSA/EC, omit private parameters such as `d`, `p`, `q`, or private scalars from the public set.

### 2.2. kid in the JWT Header

A JWS may contain `kid` in its JOSE header:

~~~json
{
  "alg": "RS256",
  "kid": "signing-2026-02",
  "typ": "at+jwt"
}
~~~

`kid` is a hint for the verifier to select the appropriate key from an already trusted key set. It is not a secret and does not prove signature validity. `kid` values are case-sensitive strings; lookups must match exactly within the trust context without lowercasing, trimming, or prefix/substring matching.

When receiving a JWT:

1. Select the issuer and trust configuration according to the resource server's trust setup.
2. Read `kid` as untrusted data to look up candidate keys in that issuer's JWKS.
3. Check that the candidate key matches the algorithm/profile.
4. Verify the signature.
5. Trust claims only after the signature and profile checks succeed.

Never look up keys globally by `kid` alone. Two different issuers can use the exact same `kid` string. Caching and key lookup must be isolated per issuer or trust domain.

### 2.3. kid May Be Absent or Not Found

RFC 7517 describes `kid` as an optional JWK member whose use is application-dependent. Likewise, JWS JOSE headers do not mandate `kid` on every token. Do not assume every JWT must carry `kid`.

A profile may require `kid`. If the profile requires it and the header lacks `kid`, reject the token. If the profile does not require it:

- Select the key when there is exactly one compatible candidate in the trusted key set.
- If there are multiple candidates and none can be safely disambiguated, reject or follow a bounded trial strategy defined by the profile.
- Do not try every key without limit on every request.

If `kid` is present but no matching key is found, the validator may trigger one JWKS refresh per policy. If no compatible key exists after refreshing, the token must be rejected.

## 3. JWKS Cache Model

Implementations typically cache per trusted issuer or configured JWKS URI.

~~~mermaid
flowchart TD
    A["JWT request"] --> B["Resolve trusted issuer"]
    B --> C["Read JWKS snapshot for issuer"]
    C --> D{"Matching kid and compatible key?"}
    D -->|Yes| E["Verify signature"]
    D -->|No| F["Bounded JWKS refresh"]
    F --> G["Validate and atomically replace snapshot"]
    G --> H{"Key now available?"}
    H -->|Yes| E
    H -->|No| I["Reject invalid token"]
~~~

A cache entry may store:

| Field | Purpose |
|---|---|
| Trusted issuer ID | Distinguishes trust context. |
| Configured JWKS URI | Permitted key source. |
| JWK Set snapshot | Parsed and validated public keys. |
| fetched_at | Timestamp of most recent successful fetch. |
| fresh_until | Freshness expiration per policy/cache metadata. |
| ETag | Validator used for conditional requests. |
| Last-Modified | Timestamp validator if provided by the server. |
| last_success_at | Timestamp of most recent successful refresh. |
| last_error | Most recent error state for monitoring. |
| generation | Internal version for observability and cache synchronization. |
| revoked_kids or deny state | Emergency blocked key status if the system has a dedicated mechanism. |

The cache should store a consistent snapshot. Upon receiving a new JWKS, parse and validate the entire response first; replace the snapshot only if the response passes validation. Never update keys piecemeal in a way that lets concurrent requests observe a half-old, half-new key set.

Snapshot replacement should be atomic: in-flight requests can finish using the valid snapshot they read; subsequent requests use the new snapshot. For compromised keys, you need a deny/invalidation mechanism that takes precedence over ordinary cache snapshots.

## 4. Cache Per Issuer, Not Per Lone kid

`kid` is not a globally unique identifier. For example:

- Issuer A has key `current`.
- Issuer B also has key `current`.
- Both may use the same algorithm with different public keys.

If the cache keys solely on `current`, Issuer A's public key could mistakenly verify Issuer B's token.

Cache identity should bind at least to:

- Trust configuration/issuer.
- Configured JWKS endpoint for the issuer.
- `kid`.
- Required key/profile constraints such as `kty`, `alg`, `use`, or `key_ops`.

Example internal cache key:

~~~text
cache_key = (
    trusted_issuer_id,
    kid,
    expected_algorithm,
    key_usage
)
~~~

This is an illustrative model; you may cache the entire JWK Set per issuer and look up `kid` inside the snapshot. Either way, never let key lookups cross issuer boundaries.

Never use an unverified `iss` to fetch JWKS from an arbitrary URL. With multiple issuers, mapping issuers to metadata/JWKS URIs must come from a managed allowlist or trust configuration. Reading `iss` from a token can assist in choosing a candidate from the trusted list, but must never establish new trust.

## 5. HTTP Caching and JWKS Freshness

JWKS is typically served over HTTP(S), allowing caches to leverage HTTP caching mechanisms.

### 5.1. Cache-Control and max-age

An issuer may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/jwk-set+json
Cache-Control: public, max-age=300
ETag: "jwks-v42"

{ "keys": [ ... ] }
~~~

`max-age=300` indicates the response has a 300-second freshness lifetime under HTTP caching semantics. This is an illustration, not a recommended TTL for all JWKS deployments.

Key directives to understand:

| Directive | Practical Meaning for JWKS Caches |
|---|---|
| max-age=N | Response may be served as fresh for N seconds, subject to HTTP caching rules. |
| s-maxage=N | Freshness for shared caches; may override `max-age` in shared cache contexts. |
| no-cache | Response may be stored, but must be revalidated before reuse per HTTP semantics. |
| no-store | Do not store the response in HTTP caches. |
| must-revalidate | Once stale, the cache must revalidate before reuse per HTTP caching rules. |
| private | Shared caches must not store the response under this directive; private caches may store it if other rules permit. |

Do not interpret `no-cache` as "must not store." Likewise, do not interpret `no-store` as "store indefinitely in an application-specific cache." If an application builds a custom cache outside the HTTP cache, it must define an explicit policy respecting the issuer's key distribution contract.

### 5.2. ETag and Conditional Requests

Once JWKS is cached with an ETag, the resource server can revalidate:

~~~http
GET /.well-known/jwks.json HTTP/1.1
Host: identity.example.test
If-None-Match: "jwks-v42"
~~~

If the JWKS is unchanged, the server may respond:

~~~http
HTTP/1.1 304 Not Modified
Cache-Control: public, max-age=300
ETag: "jwks-v42"
~~~

`304 Not Modified` carries no new JWKS body. The cache retains its stored body and updates freshness metadata from the response. If contents have changed, the server returns `200 OK` with the new JWK Set and new validators.

ETag reduces bandwidth and data transfer costs. It does not make key caches update instantaneously: the resource server only learns of changes upon revalidation or via a separate invalidation signal.

### 5.3. Last-Modified and If-Modified-Since

If the endpoint does not provide an ETag, the cache may use:

~~~http
If-Modified-Since: Mon, 16 Nov 2026 10:00:00 GMT
~~~

The issuer may return `304 Not Modified` if the representation has not changed since that time. ETag is generally a more exact validator for representations; if both ETag and Last-Modified exist, follow HTTP caching precedence rules.

### 5.4. Fresh, Stale, and Revalidation

Distinguish three states:

- **Fresh:** cache is within its freshness lifetime and usable per policy.
- **Stale:** freshness lifetime has expired; cache must revalidate or handle per permitted stale policy.
- **Invalidated:** entry is removed or marked unusable, e.g., compromised key.

Stale does not mean the key is definitely wrong. It merely means the cache lacks current freshness proof per metadata. Conversely, fresh does not guarantee a key has not been compromised if an incident just occurred and the cache has not yet been invalidated.

JWKS freshness and key revocation status are distinct concepts. TTL governs routine update frequency; emergency invalidation handles incidents requiring rapid effect.

## 6. Choosing TTL Based on Risk and Operational Goals

Do not pick a TTL just to minimize calls to the JWKS endpoint. Determine:

- How long are access tokens valid?
- What is the issuer's key rotation schedule?
- How urgent is containment if a signing key is compromised?
- Is there a push invalidation channel or `kid` denylist?
- How many regions/clusters need updates?
- Does the system allow stale cache usage during endpoint failures?
- What is the maximum allowed time from a JWKS change until every validator observes it?

### 6.1. Short TTL

Pros:

- Validators pick up new keys and key removals faster when refreshes succeed.
- Lifetime of old snapshots is tightly bounded.
- Can suit environments with frequent key rotations.

Cons:

- Increases request volume to the issuer.
- Increases network dependency and refresh latency.
- The JWKS endpoint can become a bottleneck.
- Multiple validators may refresh simultaneously without jitter/single-flight.

### 6.2. Long TTL

Pros:

- Reduces load on the JWKS endpoint.
- Increases ability to keep verifying tokens during transient endpoint outages.
- Reduces network round-trips in normal request paths.

Cons:

- New keys may still be unknown when the issuer begins signing with them.
- Keys removed at the origin may linger in caches.
- Key compromises may take longer to take effect without dedicated invalidation.

### 6.3. Calculating a Freshness Budget

You can define a freshness budget:

~~~text
maximum_key_change_visibility =
    cache_freshness_lifetime
    + refresh_schedule_delay
    + network_retry_delay
    + propagation_delay
~~~

This formula is an operational model for estimating system latency, not an RFC-standardized formula. With synchronous refresh immediately upon staleness, `refresh_schedule_delay` can be near 0; with periodic background refresh, the delay can be larger.

Distinguish:

- **Key addition delay:** time for validators to learn a new public key.
- **Key removal delay:** time for validators to stop trusting a key removed from JWKS.
- **Emergency revocation delay:** time for all validators to stop accepting a compromised key.

Normal TTL is only one component of these intervals. Emergency revocation requires a faster mechanism if demanded by the threat model.

### 6.4. Policy Design Examples

| Environment | Illustrative Refresh Policy | Stale Behavior |
|---|---|---|
| Development | Short TTL to test rotations quickly | Easy error visibility, no production keys. |
| Staging | TTL close to production for drills | Can simulate endpoint outages and invalidation. |
| Standard Production API | Honor HTTP freshness, background refresh, bounded unknown-kid refresh | Use stale only per explicit policy with maximum staleness. |
| High-risk Data or Transaction API | Tightly monitored freshness and invalidation; deny state for revoked keys | Fail closed when required trust state cannot be verified. |

Concrete values must be chosen based on SLOs, token lifetimes, and issuer capacity. Never copy an example TTL as a system-wide constant.

## 7. Unknown kid: Refreshing Properly and Preventing DoS

### 7.1. Why Refresh on Unknown kid?

An issuer may rotate signing keys and begin issuing JWTs with a new `kid`. A validator holding an older JWKS will not find that key.

A common strategy:

1. Look up `kid` in the current snapshot.
2. If absent, check whether a refresh is already in progress for that issuer.
3. If not, initiate a bounded refresh.
4. Validate the response and atomically replace the snapshot.
5. Re-lookup the key once.
6. If still missing, reject the token.

Never loop refreshes indefinitely until a key appears.

### 7.2. Risk of Random-kid Floods

An attacker can send many forged JWTs, each using a random `kid`:

~~~json
{
  "alg": "RS256",
  "kid": "random-kid-7f19a2"
}
~~~

If every unknown `kid` triggers an HTTP request to the JWKS endpoint, an attacker can:

- Exhaust connection pools or threads.
- Spike DNS/TLS/HTTP load.
- Trigger a request storm against the issuer.
- Increase latency for legitimate requests.
- Stress parsers and key construction.

### 7.3. Defenses Against Refresh Amplification

- **Single-flight:** only one refresh per issuer executes at a time; concurrent requests wait for its result or use the current cache per policy.
- **Cooldown:** after a refresh, enforce a minimum interval before the next unknown-kid-triggered refresh.
- **Rate limit:** cap refreshes per issuer and per instance/cluster.
- **Negative caching:** briefly remember missing kids after a successful refresh; TTL must be short and cleared whenever JWKS changes.
- **Bounded retry:** each request triggers at most a finite number of refreshes.
- **Timeout:** enforce timeouts on DNS, connection, and response.
- **Backoff:** increase wait intervals on endpoint failures, with jitter to prevent synchronized retries.
- **Circuit breaker:** temporarily halt refresh requests when the endpoint repeatedly fails, retrying on a controlled schedule.
- **Response size limit:** cap JWKS response size and accepted key count.
- **Concurrency limit:** cap concurrent key parsing/building operations.
- **Metrics/alerts:** track unknown-kid rate and refresh rate to detect attacks or rotation issues.

Negative caching must only prevent repeated failed lookups over a brief interval. When JWKS updates or invalidation occurs, related negative entries must be cleared so new keys are not rejected unnecessarily long.

### 7.4. Never Trust Arbitrary jku or x5u

A JWT header may contain `jku` or `x5u` under some profiles. If a validator automatically fetches URLs from unverified headers, an attacker can force the server to access unauthorized endpoints, including internal addresses.

For issuer JWKS, use URIs from verified trust configuration or metadata discovery. If a profile permits key-reference headers, enforce strict allowlists and validation; never use arbitrary token-supplied URLs to expand trust.

## 8. Background Refresh, On-Request Refresh, and Multi-Instance Coordination

### 8.1. On-Request Refresh

The validator fetches JWKS only when the cache expires or encounters an unknown `kid`.

Pros:

- Few refreshes during low traffic.
- No separate scheduler needed.
- Can be simple for small systems.

Cons:

- First request after cache staleness pays latency.
- Many concurrent requests may observe staleness simultaneously.
- Unknown-kid floods must be controlled.

### 8.2. Background Refresh

A background task refreshes JWKS before freshness expires:

- Normal requests primarily hit cache.
- Refresh latency is removed from the request path.
- Can discover new keys before the issuer starts signing with them when rotation prepublishes properly.

Requires single-flight, jitter, and retry bounds. Never let all instances refresh at the exact same instant.

### 8.3. Combining Both Strategies

A common design:

- Background refresh prior to freshness expiration.
- Revalidate via ETag when appropriate.
- Unknown `kid` triggers a cooldown-guarded refresh.
- If a refresh is running, requests use its outcome once complete or fail per latency budget.
- On endpoint error, apply the defined stale policy.
- On emergency invalidation, bypass normal cache and block keys immediately within propagation capabilities.

### 8.4. Multi-Instance and Multi-Region

Suppose 50 validators run across 3 regions. If every instance refreshes independently, one key rotation can generate many identical requests.

Options include:

- Local in-instance cache for fast lookups.
- Shared cache or distribution layer to reduce duplicate fetches.
- Single-flight per instance and cluster-level refresh coordination.
- Invalidation events to announce new JWKS generations.
- Jittered refresh schedules.
- Readiness/health signals to spot instances lacking the latest key state.

A shared cache reduces load but introduces another trust boundary and failure mode. If using a shared cache, authenticate writers, restrict access, version entries, and prevent one issuer from overwriting another's keys.

There is no universal push invalidation mechanism defined by JWKS itself. Event buses, cache purge APIs, or control planes are implementation-specific mechanisms; they require retries, acknowledgments, and monitoring.

## 9. Normal Key Rotation Procedure

A planned key rotation should avoid a window where the issuer already signs with a new key before validators know the new public key.

~~~mermaid
sequenceDiagram
    participant I as Issuer
    participant J as JWKS Endpoint
    participant V as Resource Server

    I->>J: Publish public key K2
    J-->>V: JWKS contains K1 and K2
    Note over V: Validators refresh and cache K2
    I->>I: Wait for propagation/freshness window
    I->>I: Start signing new tokens with K2
    I-->>V: JWT with kid=K2
    V->>V: Select K2 and verify signature
    Note over I,V: Keep K1 published while K1 tokens remain valid
    I->>J: Remove K1 after retirement window
    J-->>V: JWKS without K1 on revalidation
~~~

### 9.1. Rotation Steps

1. Generate a new key pair in the appropriate key management system/HSM.
2. Protect the private key and assign a new, issuer-unique `kid`.
3. Publish the new public JWK alongside currently active public keys.
4. Wait long enough for validators to receive the new JWKS per the freshness/propagation budget.
5. Begin signing new tokens with the new private key.
6. Continue publishing the old public key while tokens signed with it may still be valid.
7. After old tokens expire plus clock-skew/retirement margin, remove the old public key from JWKS.
8. Verify validators have received the new snapshot and no longer depend on the old key.

### 9.2. Calculating Old Key Retention

A conservative calculation:

~~~text
old_public_key_retention >=
    time_from_last_old_key_issuance_to_maximum_token_expiry
    + accepted_clock_skew
    + operational_retirement_margin
~~~

This interval is measured from the last time the issuer signed a token with the old key until the final token can expire—not simply from key creation date or rotation start.

If resource servers can continue using stale JWKS after key removal, also account for the maximum stale window. However, do not rely on removing a key from JWKS to immediately revoke unexpired tokens; removal only takes effect once validators update their trust state.

### 9.3. Prepublishing the New Key

If the issuer signs with K2 immediately upon publishing K2, validators holding cached old JWKS will still fail to find the new `kid`.

The safe pattern is publishing K2 first, waiting for validators to obtain the key, and then switching signing traffic. Wait time should account for maximum cache freshness, refresh schedules, propagation delay, and realistic retry budgets.

Unknown-kid refresh is a fallback safety net, not the primary mechanism for planned rotations.

## 10. Emergency Revocation When a Signing Key Is Compromised

This is the scenario where JWKS freshness directly affects whether forged tokens are accepted.

If a private signing key leaks, an attacker can sign fresh JWTs with it. Resource servers caching the corresponding public key can still verify forged signatures until the key is blocked in their trust state.

### 10.1. Why Removing the Key from JWKS Is Not Enough

Suppose the JWKS origin deletes K1, while a validator holds a cached JWKS containing K1 whose `max-age` has not expired. The validator may keep using K1 without revalidating.

Therefore:

- Changing the origin does not mean every cache has changed.
- `Cache-Control` is not a push invalidation channel.
- ETag only detects changes when a validator revalidates.
- Lowering TTL after detecting an incident does not immediately expire existing caches.
- Caches or validators with custom stale fallbacks may retain the key longer than expected.

### 10.2. Emergency Response

1. Confirm the compromised `kid`, issuer, and key via incident procedures.
2. Stop using the affected private key to sign new tokens.
3. Isolate/disable the key in KMS/HSM or the key management system.
4. Remove the public key from the issuer's JWKS.
5. Emit an emergency signal to all validators to invalidate snapshots and block the compromised `kid`.
6. Purge shared and local caches via the control plane if available.
7. If a key ID denylist exists, update the deny state before continuing token processing.
8. Verify every region/cluster has applied the new state.
9. Issue a new key and publish its public key through trusted channels.
10. Investigate forged tokens and actions performed during the potential exposure window.

Emergency deny state must be checked prior to using a cached public key. Relying solely on normal TTL can exceed containment requirements.

### 10.3. Distinguishing Routine Key Removal from Emergency Key Revocation

| Scenario | Handling |
|---|---|
| Planned rotation | Retain old key while old tokens remain valid, then remove on schedule. |
| Key retired without compromise | Retire per policy and key retention rules. |
| Private key exposed | Immediately block `kid`, invalidate caches, and reject signatures made with that key. |
| JWKS endpoint failing with no signs of key compromise | Apply bounded stale policy if the threat model permits. |
| JWKS endpoint failing during an active key compromise | Fail closed for affected key/issuer state if revocation status cannot be verified. |

### 10.4. Do Not Confuse Key Removal with Token Revocation

Removing a public key from JWKS invalidates verification for all tokens signed with that key once validators update. This is a broad measure: all tokens signed by that key may be rejected, including legitimate tokens unrelated to the attacker.

If only a single token or session is exposed, revoking by `jti`, session, grant, or token status mechanism may be more appropriate. If a private signing key is compromised, revoking the key is necessary because the attacker can mint arbitrary new tokens with any `sub` or `scope` allowed by the profile.

## 11. JWKS Endpoint Failures or Unavailability

A network error does not automatically invalidate cached public keys. Nor can stale caches be trusted indefinitely.

### 11.1. Categorizing Scenarios

| Scenario | Recommended Handling |
|---|---|
| Cache fresh, known key, no emergency deny | Can verify using fresh snapshot per policy. |
| Cache stale, endpoint returns 304 | Keep body, update freshness metadata per HTTP semantics. |
| Cache stale, endpoint returns valid 200 | Validate and replace snapshot. |
| Cache stale, endpoint timeout/5xx | Apply maximum stale window if policy allows; alert. |
| Unknown `kid`, endpoint failing | No public key to verify; reject token. |
| JWKS response invalid JSON or invalid key | Do not replace snapshot with bad response; log alert. |
| Key under emergency deny | Reject key even if still present in cache. |
| Cache exceeds maximum staleness | Stop trusting the key merely because it previously loaded cleanly. |

### 11.2. Stale-if-error and Risks

HTTP caching includes extensions such as `stale-if-error` described in RFC 5861. It allows caches to serve stale responses for a period when the origin errors if policy permits.

For JWKS, `stale-if-error` is a security decision, not merely a performance optimization:

- Lets the system keep verifying known tokens during transient issuer outages.
- Can prolong trust in keys already removed from the origin.
- Cannot discover new keys from a stale cache alone.
- Must never override an emergency deny state.
- Must enforce maximum staleness, monitoring, and explicit ownership.

If the system cannot determine whether a key was emergency-revoked while disconnected from the endpoint, evaluate fail-open vs. fail-closed based on API sensitivity. There is no universal answer; policy must state endpoint scope and maximum duration.

### 11.3. Fail Closed on Unknown Keys

If a token carries a `kid` that was never trusted and the JWKS endpoint is unavailable, the signature cannot be verified with an unknown key. Never skip signature verification or accept the token simply because the issuer is temporarily down.

If a token uses a known key from a fresh snapshot, it can be handled per cache policy. That differs fundamentally from an unknown key.

## 12. Validating JWKs Before Caching

Not every JWK in a response is permitted for token verification.

Validate:

- Valid JSON with `keys` as an array.
- `kid` has proper type if required by profile.
- `kty` is a supported key type.
- Key material is structurally valid.
- Key meets required length or curve.
- `use`, if present, matches signing/verification.
- `key_ops`, if present, permits `verify`.
- `alg`, if present, conforms to the algorithm allowlist.
- Reject private key members in public JWKS unless explicitly allowed by system/profile.
- Do not pick a key merely because `kid` matches if `kty`/`alg`/usage is incompatible.
- Handle duplicate `kid` or ambiguous candidates per policy; never pick the first key arbitrarily.
- Cap key count, response size, and parse complexity.

### 12.1. Algorithm Allowlist

The JWT header `alg` is untrusted data. The validator must enforce an algorithm allowlist derived from trust configuration and profile.

Do not treat `alg` from the token as permission to use any algorithm. Never use an RSA public key as an HMAC secret or vice versa. If the JWK specifies `alg`, confirm it matches permitted algorithms.

### 12.2. use and key_ops

Example JWK:

~~~json
{
  "kty": "RSA",
  "kid": "signing-2026-02",
  "use": "sig",
  "key_ops": ["verify"],
  "alg": "RS256",
  "n": "<base64url-modulus>",
  "e": "AQAB"
}
~~~

`use: sig` and `key_ops: ["verify"]` match a public key used to verify signatures. If a key is marked for encryption or does not allow `verify`, the validator must not use it to verify JWS. RFC 7517 recommends not using `use` and `key_ops` simultaneously; if both appear, their expressed meanings must be consistent.

Not every JWK is required to carry all these members. Missing members must be handled per RFC, profile, and system policy; declared members must be mutually consistent.

## 13. Do Not Mix JWKS Cache with JWT Validation-Result Cache

These caches serve different purposes:

| Cache | What It Stores | Primary Risk |
|---|---|---|
| JWKS/key cache | Issuer public keys and key metadata | New keys missed or revoked keys still trusted. |
| JWT validation-result cache | Verification result for a specific token | Revoked token or changed policy still uses stale allow result. |
| Authorization decision cache | Allow/deny result for subject/action/object | Membership, ACL, role, or object state changes while old decision persists. |

A valid public key does not mean every token signed by it remains valid. Tokens can expire, be revoked by `jti` or session, have the wrong audience or scope, or violate policy.

If caching validation results:

- Never cache unverified tokens.
- Cache keys must isolate by issuer/profile and a secure fingerprint of the token.
- TTL must not exceed token expiration or policy bounds.
- Account for revocation state if the system supports pre-`exp` revocation.
- Never let a cache hit bypass emergency key deny state.
- Never log raw tokens as cache keys or metric labels.

The JWKS cache only supplies key material. The validator must still run full token checks on every request or within a strictly bounded validation-result cache.

## 14. Pseudocode for Controlled JWKS Caching

The pseudocode below illustrates conceptual logic, not a specific library API.

~~~text
function verify_jwt(token, trusted_issuer_config):
    parsed = parse_untrusted_jwt(token)

    issuer_config = trusted_issuer_config.lookup_candidate(parsed.untrusted_issuer)
    if issuer_config is null:
        reject("invalid_token")

    if not issuer_config.algorithm_allowlist.contains(parsed.header.alg):
        reject("invalid_token")

    kid = parsed.header.kid
    if issuer_config.profile.requires_kid and kid is missing:
        reject("invalid_token")

    if kid is present and emergency_denylist.contains(issuer_config.id, kid):
        reject("invalid_token")

    snapshot = jwks_cache.get(issuer_config.id)
    refreshed_this_request = false

    if snapshot is missing or snapshot is stale:
        refresh_if_due_single_flight(issuer_config)
        snapshot = jwks_cache.get(issuer_config.id)
        refreshed_this_request = true

    key = select_compatible_key(snapshot, kid, parsed.header.alg)

    if key is missing and not refreshed_this_request:
        refresh_once_with_rate_limit(issuer_config)
        snapshot = jwks_cache.get(issuer_config.id)

        if kid is present and emergency_denylist.contains(issuer_config.id, kid):
            reject("invalid_token")

        key = select_compatible_key(snapshot, kid, parsed.header.alg)

    if key is missing:
        reject("invalid_token")

    if kid is present and emergency_denylist.contains(issuer_config.id, kid):
        reject("invalid_token")

    verify_signature(parsed, key)
    validate_issuer_audience_type_and_claims(parsed, issuer_config.profile)

    return verified_principal(parsed.claims)


function refresh_jwks(issuer_config):
    response = conditional_get(
        uri = issuer_config.trusted_jwks_uri,
        etag = issuer_cache[issuer_config.id].etag,
        last_modified = issuer_cache[issuer_config.id].last_modified,
        timeout = issuer_config.fetch_timeout
    )

    if response.status == 304:
        update_freshness_metadata(issuer_cache[issuer_config.id], response)
        return

    if response.status != 200:
        record_refresh_failure(response.status)
        apply_bounded_stale_policy()
        return

    candidate = parse_and_validate_jwks(response.body, issuer_config)

    if candidate is invalid:
        record_invalid_jwks_response()
        keep_current_snapshot_unless_emergency_policy_requires_block()
        return

    atomic_replace_snapshot(issuer_config.id, candidate, response.cache_metadata)
~~~

Key requirements:

- `trusted_jwks_uri` comes from trusted configuration, never an arbitrary URL inside the JWT.
- `select_compatible_key` checks `kid`, issuer context, key type, usage, and algorithm.
- Unknown `kid` triggers only bounded refreshes.
- Emergency denylist is checked even when cache is fresh.
- Error responses must never corrupt a valid active snapshot.
- Never use a stale snapshot if the key is emergency-denied.
- After signature verification, still validate issuer, audience, expiration, token type, and required claims.

## 15. Monitoring and Operational Metrics

JWKS freshness cannot be managed merely by observing endpoint HTTP status. Monitor both caching and verification outcomes.

| Metric | Meaning |
|---|---|
| JWKS cache hit ratio | Share of lookups served by the existing snapshot. |
| JWKS cache age | Age of the snapshot currently in use. |
| Time since last successful refresh | Elapsed time since the last successful refresh. |
| JWKS refresh count | Number of refreshes per issuer. |
| JWKS refresh latency | Fetch/parse/validate latency. |
| JWKS refresh failure rate | Rate of timeouts, 5xx, invalid responses. |
| HTTP 304 ratio | Share of revalidations with unchanged content. |
| Unknown kid rate | Frequency of tokens referencing unknown keys. |
| Refreshes per unknown kid | Indicator of refresh amplification. |
| Stale-key use count | Number of times stale cache is used per policy. |
| Emergency deny propagation time | Time from deny issuance until every validator enforces it. |
| Key selection failure | Failure to find a compatible candidate key. |
| Signature verification failure | Invalid signature after selecting key. |

Split metrics by safely aliased issuer, environment, and region. Never use raw JWTs, sensitive `sub` values, or token values as metric labels.

### 15.1. Recommended Alerts

- JWKS snapshot exceeds maximum age.
- Persistent refresh failures.
- Sudden spike in unknown `kid`.
- An issuer publishes a new key but some regions have not received it.
- Cache generations diverge for too long across instances.
- Emergency deny not yet acknowledged by all validators.
- JWKS response contains malformed keys or policy-noncompliant keys.
- Abnormal jump in key count for an issuer.
- Resource servers continuously serving from stale keys.

### 15.2. Safe Logging

You may log:

~~~json
{
  "event": "jwks_refresh",
  "issuer_id": "identity-primary",
  "cache_generation": 42,
  "http_status": 200,
  "key_count": 3,
  "duration_ms": 24,
  "result": "updated"
}
~~~

Log `kid` if policy permits and it is not considered sensitive in your system; never log raw JWTs or private key material. For incidents, logging a key fingerprint or RFC 7638 JWK thumbprint helps correlate keys without exposing private keys.

## 16. JWKS Cache and Freshness Test Matrix

| Category | Scenario | Expected Result |
|---|---|---|
| Cold start | Empty cache, token uses current key | Fetch JWKS from trusted URI, verify successfully if key is valid. |
| Warm cache | Multiple requests same issuer/key | Reuse snapshot, do not fetch per request. |
| Issuer isolation | Two issuers share `kid` with different public keys | Keys never crossed across issuers. |
| Kid match | `kid` exists and key matches algorithm | Select exact key and verify signature. |
| Kid missing | Profile requires `kid` but header omits it | Reject. |
| Kid missing optional | Profile does not require `kid`, single valid candidate | Handle per defined policy. |
| Unknown kid | New `kid` was just prepublished | Bounded refresh, then select new key. |
| Unknown kid absent | Refresh succeeds yet `kid` is absent | Reject token; no unbounded retry loops. |
| Random-kid flood | Many tokens with random `kid` | Single-flight, cooldown/rate limit; no request storm. |
| Freshness boundary | Cache just exceeded `max-age` | Revalidate/refresh per HTTP policy. |
| ETag unchanged | Endpoint returns 304 | Retain body, update freshness metadata. |
| ETag changed | Endpoint returns 200 with new JWKS | Validate and atomically replace snapshot. |
| Last-Modified | Conditional request receives 304 | Update freshness from response. |
| JWKS timeout | Endpoint unresponsive | Apply bounded stale policy or reject per policy. |
| JWKS 5xx | Origin transient failure | Backoff/circuit breaker, no retry storm. |
| Invalid JSON | Unparseable response | Do not replace snapshot with bad data; alert. |
| Invalid JWK | Key lacks material or wrong type | Exclude key from cache. |
| Algorithm mismatch | JWT `alg` incompatible with key/profile | Reject. |
| Wrong key usage | JWK designated for encryption only | Do not use for signature verification. |
| Planned rotation | K2 published before signing | Validators receive K2 before K2 tokens appear. |
| Old key overlap | K1 still has valid tokens | K1 remains published through retirement window. |
| Old key retirement | K1 valid-token window elapsed | Remove K1 and confirm validators revalidate. |
| Emergency compromise | K1 compromised while cache fresh | Emergency deny/purge makes all validators reject K1. |
| Multi-region | Regions receive updates at different times | Monitoring detects propagation gap. |
| Concurrent refresh | Multiple requests see unknown `kid` simultaneously | Single refresh per issuer inside single-flight window. |
| Header URL injection | JWT has `jku` pointing to untrusted host | Do not access URLs outside trust configuration. |
| Duplicate/ambiguous kid | JWKS has duplicate or unclear candidates | Reject or handle per profile rules; never pick arbitrarily. |
| Emergency deny precedence | Key still in snapshot but denied | Reject key prior to signature verification step. |

## 17. Operational Runbooks

### 17.1. Publishing a New Key

1. Confirm the new key pair is generated and private key protected.
2. Assign a new `kid`; never reuse an identifier still within its lifecycle.
3. Publish the public key into JWKS.
4. Verify the endpoint serves the proper key and cache metadata.
5. Monitor refresh generations across all regions.
6. Wait for the propagation/freshness budget.
7. Switch the issuer to sign with the new key.
8. Monitor unknown `kid`, signature failures, and refresh rates.
9. Retain the old public key until old tokens expire per policy.
10. Remove the old key and confirm validators pick up the new snapshot.

### 17.2. When the JWKS Endpoint Is Unavailable

1. Check DNS, TLS, network, status codes, and latency.
2. Check cache age per issuer/region.
3. Determine whether failing requests use known keys or unknown kids.
4. Apply the approved maximum stale policy.
5. Do not let unknown keys pass when they cannot be verified.
6. Monitor refresh retries, circuit breakers, and API impact.
7. Restore endpoint, revalidate caches, and confirm generation convergence.
8. Record stale-key usage duration and any exceptions.

### 17.3. When a Signing Key Is Compromised

1. Trigger incident response and identify issuer/`kid`.
2. Halt signing with the affected private key.
3. Disable the key in the key management system.
4. Publish JWKS with the compromised key removed.
5. Push emergency deny/invalidation to all validators.
6. Purge local/shared caches and verify deny state is active.
7. Issue a new key and distribute the public key.
8. Test that forged tokens signed with the old key are rejected in every region.
9. Investigate potentially forged tokens and actions.
10. Close the incident only after propagation and monitoring confirm safe state.

## 18. Design and Production Readiness Checklist

- [ ] JWKS URI sourced from trusted configuration or trusted metadata.
- [ ] Cache partitioned by issuer/trust domain.
- [ ] Public keys never looked up globally by `kid` alone.
- [ ] `kid` treated as an untrusted selector, not proof of trust.
- [ ] Keys validated for `kty`, algorithm, `use`, `key_ops`, and key material.
- [ ] Algorithm allowlist enforced independently of header `alg`.
- [ ] Snapshots fully parsed/validated before atomic replacement.
- [ ] HTTP `Cache-Control`, ETag, and conditional revalidation handled properly.
- [ ] TTL/freshness budget and maximum stale window documented.
- [ ] Unknown `kid` triggers only bounded refreshes.
- [ ] Single-flight, cooldown, rate limit, timeout, backoff, and circuit breaker implemented.
- [ ] Short-lived negative cache cleared when JWKS changes.
- [ ] Response size, key count, and concurrency bounded.
- [ ] Rotation prepublishes public keys before signing begins with new keys.
- [ ] Old public keys retained until old tokens are no longer valid per policy.
- [ ] Emergency key deny takes precedence over cache freshness.
- [ ] Purge/invalidation and multi-region propagation verification in place.
- [ ] `stale-if-error` decided per threat model, with bounds.
- [ ] Unknown `kid` rejected when trusted keys cannot be fetched.
- [ ] JWKS cache not confused with token validation cache or authorization cache.
- [ ] Metrics/alerts for cache age, refresh failures, unknown `kid`, and propagation configured.
- [ ] Runbooks ready for planned rotation, endpoint outage, and key compromise.
- [ ] Tests cover issuer isolation, random-kid floods, ETag, rotation, and emergency revocation.

## 19. Self-Check Questions

1. How does a JWKS differ from a single JWK?
2. How does `kid` help select a public key, and why is it not proof of trust?
3. Why must cache keys be scoped to the issuer instead of using `kid` alone?
4. How does `Cache-Control: no-cache` differ from `no-store`?
5. How do ETag and `If-None-Match` reduce refresh costs?
6. Why does 304 not mean the cache should delete its JWK Set body?
7. How can long TTLs impact key rotation and emergency revocation?
8. Why can unknown `kid` become a DoS vector?
9. How do single-flight, cooldown, and negative caching work together?
10. Why must a public key be prepublished before the issuer starts signing with the new key?
11. When can an old public key be removed during a planned rotation?
12. Why does removing a key from the JWKS origin not immediately block validators caching that key?
13. How does emergency deny state differ from cache freshness?
14. During a JWKS endpoint failure, under what conditions may stale cache usage be allowed?
15. Why cannot an unknown `kid` be accepted when the endpoint is unavailable?
16. How does a JWKS cache differ from a token validation-result cache?
17. Which metrics indicate whether all regions have received the new key state?
18. What is required to verify a compromised key is blocked across all validators?

## 20. References

- [RFC 7517 – JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517.html): JWK/JWKS structure, `kid`, `use`, `key_ops`, `alg`, and public key distribution.
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html): JOSE headers and using `kid` as a key selection hint.
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): JWT Claims Set and relationship between tokens and verification mechanisms.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): key management, algorithm verification, trust, and secure validation requirements.
- [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness lifetime, cache validation, `Cache-Control`, ETag, and conditional requests.
- [RFC 5861 – HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html): `stale-while-revalidate` and `stale-if-error`.
- [RFC 7638 – JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638.html): generating thumbprints to identify JWKs via specified members.
- [RFC 8414 – OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414.html): metadata discovery and authorization server `jwks_uri`.
