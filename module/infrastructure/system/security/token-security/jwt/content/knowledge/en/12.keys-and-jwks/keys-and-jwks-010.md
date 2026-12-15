# Rate Limiting Key Refreshes and Preventing Request Storms

## 1. Why Must JWKS Reloading Be Controlled?

In the **SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)** module, verifiers typically rely on a **JSON Web Key Set (JWKS)** to obtain public keys for JWT signature validation. A JWKS is a collection of JWKs published by an issuer or configured trusted key source.

If a system fetches the JWKS on every request, or reloads it every time it sees an unknown `kid`, high JWT traffic can amplify into massive HTTP request volume against the issuing service. This causes:

- **Request amplification:** one token-verification request triggers one or more key-fetch requests.
- **Thundering herd:** many requests observe cache expiration simultaneously and fetch the same JWKS at once.
- **Unknown-kid flood:** an attacker sends tokens with random `kid` values to trigger continuous refreshes.
- **Upstream overload:** the issuer/JWKS endpoint becomes overloaded, slow, or returns errors.
- **Availability failure:** the verifier cannot fetch new keys and may reject legitimate tokens.
- **Stale-key risk:** relying on outdated keys too long risks accepting signatures from revoked or removed keys.

Refreshing a JWKS therefore carries cost and requires explicit policy. The system must balance key freshness, resilience during upstream outages, and load limits.

## 2. JWKS Cache Model

Instead of querying the JWKS endpoint on every request, the verifier should maintain a key cache per issuer or trusted key source.

A cache entry may store:

| Data | Purpose |
| --- | --- |
| Issuer / trust domain | Partitions the cache per issuer |
| Configured JWKS URI | Identifies the trusted key source |
| Current JWK Set | Downloaded and validated set of public keys |
| Successful fetch timestamp | Computes data age and refresh schedule |
| `Cache-Control` / `max-age` | Determines HTTP freshness lifetime |
| `ETag` | Sends conditional requests to check for JWKS changes |
| `Last-Modified` | Supports conditional requests by modification time |
| Next refresh timestamp | Enforces TTL, cooldown, and jitter |
| Error/backoff state | Prevents tight retry loops during upstream failures |
| Negative-cache entries | Temporarily remembers absent `kid` values to curb repeated lookups/refreshes |

**Caches must be partitioned by issuer or trust domain.** Never share one key pool across multiple issuers without explicit binding configuration. Never select an arbitrary JWKS URI from an unverified JWT; `iss` or `kid` inside the token is untrusted input. If `iss` is used to locate a configuration, map strictly against an allowed issuer list and validate exact issuer match post-verification.

### 2.1. Cache the Whole JWKS, Not Just a Single Key by `kid`

A JWKS is a snapshot containing multiple JWKs. The cache should store the validated key set per issuer, then select keys for each token using matching properties:

- `kid`: key identifier, matched strictly per issuer convention.
- `kty`: key type.
- `alg`: designated algorithm for the key, if present.
- `use`: intended usage, such as `sig`.
- `key_ops`: permitted operations, such as `verify`.

Never check `kid` alone and blindly accept any key. If multiple keys match without a safe profile-based tie-breaker, reject the ambiguous case rather than picking randomly.

`alg`, `use`, and `key_ops` are optional in JWK format. When present, they must be compatible with verification intent and recipient policy. When absent, handle per configured profile; neither assume every key is suitable nor write selectors assuming these fields always exist.

### 2.2. Validate the Snapshot Before Swapping the Cache

When fetching a new JWKS, validate JSON structure, payload size, key count, key types, and required fields. For public JWKS used in signature verification, reject keys containing private material. Swap the cache only after the entire snapshot parses and validates cleanly.

Updates should **swap snapshots atomically**: readers observe either the complete old version or the complete new version, never a half-updated state. Never automatically merge old keys into the new set indefinitely, as that retains keys the issuer explicitly removed.

## 3. When Should a JWKS Be Reloaded?

A system may receive multiple refresh signals, all unified under a single rate-limiting policy.

| Signal | Recommended Action |
| --- | --- |
| Cache expired per freshness policy | Initiate one refresh for the issuer |
| `kid` absent from still-fresh snapshot | May request one controlled refresh, then look up again |
| New `kid` after issuer rotation | Refresh subject to cooldown or configured schedule |
| Rotation/revocation notice via trusted control channel | May trigger controlled refresh or invalidation |
| Invalid signature even though `kid` and key exist | Reject token; never refresh merely on invalid signature |
| Upstream errors or returns `429`/`5xx` | Apply backoff, retry caps, and stale policy |
| Every incoming request regardless of cache freshness | **Do not** reload JWKS |

Crucially, **an invalid signature is not a trigger to reload keys**. If `kid` already resolved to a valid candidate key yet the signature fails verification, reject the token. Reloading JWKS on every bad signature creates a trivial request-amplification vector.

### 3.1. TTL-Driven Refresh

Each snapshot has a freshness window. While fresh, use the snapshot for verification. Once expired, one request may initiate a refresh; concurrent requests should wait for that shared result or use the prior snapshot under a defined stale policy.

Do not let every request independently trigger a fetch simply because they all observe expiration simultaneously. Coordinate refreshes per issuer.

### 3.2. Unknown-`kid` Refresh

An issuer may rotate keys and start signing with a new `kid` before the recipient's cache TTL expires. An unknown `kid` can therefore signal a newly published key.

Sound workflow:

1. Look up `kid` in the current snapshot.
2. If no matching key is found, check the negative cache and the issuer's last refresh timestamp.
3. If refresh is permitted, start or join a shared refresh.
4. After refresh, look up the exact `kid` and key properties again.
5. If still absent, reject the token.

Unknown `kid` is merely a **reason to consider a refresh**, not proof the token is valid and not authorization for a per-request JWKS fetch.

## 4. Single-Flight: Coalescing Concurrent Refreshes into One

**Single-flight** (request coalescing) ensures at most one active refresh runs at a time for a given cache key—typically issuer/JWKS URI. Other requests needing a refresh for that issuer wait on or share the outcome of the in-flight operation.

Example: 500 concurrent requests detect cache expiration:

```text
Without single-flight:
500 requests -> 500 GET JWKS calls

With single-flight:
500 requests -> 1 GET JWKS call
             -> result shared across all 500 requests
```

Diagram:

```mermaid
flowchart TD
    A["Multiple JWT verification requests"] --> B["Look up cache by issuer"]
    B --> C{"Snapshot fresh?"}
    C -->|Yes| D["Use current snapshot"]
    C -->|No| E["Check for in-flight refresh"]
    E --> F{"Refresh already running for issuer?"}
    F -->|Yes| G["Wait for / share result"]
    F -->|No| H["Register single-flight"]
    H --> I["Single GET JWKS request"]
    I --> J["Validate and update snapshot"]
    J --> G
    G --> K["Look up key and verify JWT"]
    D --> K
```

Single-flight should be partitioned by issuer or full cache key, never a global lock where refreshing one issuer blocks another.

### 4.1. Single-Process vs. Multi-Process Single-Flight

In-process single-flight coalesces requests only within one instance. If a service runs 20 replicas and caches expire together, up to 20 refreshes may still fire—one per replica.

Techniques to reduce load across replicas:

- Use a controlled shared cache so replicas read a common snapshot.
- Use a distributed lease/lock per issuer when only one replica should refresh.
- Jitter refresh schedules so replicas do not expire simultaneously.
- Enforce egress rate limits or gateway caching to cap total calls to the JWKS endpoint.
- Accept a small bounded number of parallel refreshes if distributed coordination complexity outweighs the savings.

Any distributed lock must have a bounded TTL, handle dead owners, and include fencing/versioning. Never hold a lock indefinitely if a replica hangs.

## 5. Cooldowns, Rate Limits, and Token Buckets

Single-flight stops **concurrent** duplicate requests. It does not stop rapid sequential refreshes—for instance, a new random `kid` arriving every second. Rate limiting is therefore still needed.

### 5.1. Minimum Refresh Interval / Cooldown

Each issuer can enforce a minimum interval between unknown-`kid`-triggered refreshes. If a refresh just completed, another unknown `kid` arriving inside the cooldown triggers no new network request.

Example:

```text
Issuer A:
  last_refresh = 12:00:00
  minimum_refresh_interval = policy-defined

  12:00:01: unknown kid -> no new refresh
  12:00:02: unknown kid -> no new refresh
  12:00:03: unknown kid -> no new refresh
```

Configure the cooldown based on key rotation speed and freshness requirements. Too long delays recognizing new keys; too short leaves the system exposed to unknown-`kid` floods.

### 5.2. Per-Issuer Token Bucket

A token bucket permits a bounded number of refreshes over time:

- The bucket has a maximum capacity (burst capacity).
- Tokens refill at a steady rate.
- Each refresh consumes one token.
- When empty, refreshes are deferred or rejected until tokens replenish.

Enforce both per-issuer limits and a global egress limit. Per-issuer limits isolate noisy/attacked issuers; global limits protect total system capacity across all issuers.

### 5.3. Never Rate-Limit Solely by `kid`

An attacker can send a different `kid` on every request. Rate-limiting per `kid` alone still allows unlimited cache keys and refreshes. Primary rate limits must be enforced at the **issuer/JWKS endpoint level**, not merely per `kid`.

## 6. Negative Caching for Nonexistent `kid`

A **negative cache** temporarily records "no matching key found for this `kid`." When the same `kid` reappears shortly afterward, the system rejects quickly without repeating lookups or refreshes.

Logic example:

```text
lookup(issuer, kid):
    if negativeCache.contains(issuer, kid):
        reject as unknown key

    key = findEligibleKey(currentJwks[issuer], kid)
    if key exists:
        return key

    requestRefreshIfAllowed(issuer)
    key = findEligibleKey(updatedJwks[issuer], kid)

    if key exists:
        return key

    negativeCache.put(issuer, kid, shortBoundedTTL)
    reject as unknown key
```

### 6.1. Negative Caches Must Be Short and Bounded

A new key might be published immediately after a failed lookup. If a negative cache persists too long, valid tokens using the newly rotated key will be rejected unnecessarily.

Therefore:

- Keep negative cache TTL short and aligned with JWKS propagation times.
- Bound entry count and enforce an eviction policy.
- Namespace keys by issuer.
- Never store arbitrary unbounded `kid` strings; cap length and format.
- When a JWKS snapshot updates successfully, purge corresponding negative entries or re-check the updated snapshot before rejecting.

### 6.2. Negative Caching Does Not Replace Cooldowns

A negative cache keyed by `(issuer, kid)` cannot stop an attack sending fresh random `kid` values continuously, as each request creates a new entry. Combine:

- Single-flight to coalesce concurrent refreshes.
- Issuer-level cooldowns or token buckets.
- Short, capacity-bounded negative caches.
- Global caps on outbound JWKS requests.

## 7. HTTP Caching and Conditional Requests

JWKS is typically served over HTTP(S). Verifiers should leverage HTTP caching whenever the issuer supplies appropriate headers.

| Header / Mechanism | Meaning |
| --- | --- |
| `Cache-Control: max-age` | Duration a response is considered fresh under HTTP |
| `Cache-Control: no-cache` | May be stored, but must be revalidated before use per cache rules |
| `Cache-Control: no-store` | Must not be stored in caches |
| `ETag` | Validator identifying the representation version |
| `If-None-Match` | Sends stored validator to ask if the representation changed |
| `Last-Modified` | Last modification timestamp of the representation |
| `If-Modified-Since` | Conditional request based on modification timestamp |
| `304 Not Modified` | Representation unchanged; keep using stored snapshot with updated freshness metadata |

### 7.1. Conditional Refresh

When holding an `ETag`, the next refresh can send:

```http
GET /.well-known/jwks.json HTTP/1.1
If-None-Match: "jwks-version-42"
```

If unchanged, the server returns `304 Not Modified`. The verifier retains its current snapshot and updates cache metadata per the response, saving bandwidth and JSON parsing compared to re-downloading the whole payload.

If the server returns `200 OK`, validate the new response before swapping snapshots atomically. Never let an error response or malformed JSON overwrite a healthy cache.

### 7.2. Server TTL vs. Local Caps

Honor the key source's HTTP cache policies. Systems may also impose a stricter local maximum freshness cap per security requirements, provided they never extend freshness beyond the issuer's stated policy.

If responses omit explicit cache directives, the profile may define a default TTL and hard cap. If `no-store` is present, do not cache as a normal store. If `no-cache` is present, revalidate per HTTP rules before treating the stored copy as fresh.

Never set an excessively long TTL merely to reduce requests: it delays detecting new keys and removed keys. Overly short TTLs increase load and sensitivity to upstream blips.

## 8. Backoff, Jitter, and Upstream Error Handling

When a JWKS endpoint fails, tight retries worsen the outage. Use **exponential backoff** to space out retries:

```text
delay = min(maxDelay, baseDelay * 2^attempt)
actualDelay = random(0, delay)  // full jitter
```

Jitter stops multiple replicas from retrying in lockstep. Cap retry counts, total wait duration, and concurrent attempts.

### 8.1. Honoring `Retry-After`

When upstream returns `429 Too Many Requests` or another applicable response with `Retry-After`, respect the indicated retry time alongside local limits. Never ignore `Retry-After` and keep hammering the endpoint.

### 8.2. Circuit Breakers and Concurrency Limits

When upstream fails persistently:

- A **circuit breaker** pauses new fetches for a period after crossing a failure threshold.
- **Half-open probes** allow a few requests to test whether upstream has recovered.
- **Concurrency limits** cap simultaneous JWKS fetches globally or per source.
- A **retry budget** caps total retry overhead over a time window.

Circuit breaker state must be scoped per issuer/JWKS endpoint; one failing issuer must not block all other key sources.

### 8.3. Timeouts and Response Size Limits

Configure sensible connect and read timeouts. Bound JSON size, JWK count, `kid` length, field count, and supported key types. Never allow an anomalous JWKS payload to exhaust memory or CPU unboundedly.

## 9. Using Old Keys When Refresh Fails: Stale-Key Policy

During temporary upstream outages, the system may hold a prior JWKS snapshot. Whether to keep using that stale snapshot is a security policy decision.

| Case | Handling |
| --- | --- |
| Snapshot is fresh | Use key from snapshot |
| Snapshot expired, upstream temporarily failing, `kid` present in snapshot | May use stale key within maximum stale bounds if permitted by profile |
| Never-seen `kid`, upstream failing | Reject; cannot verify with a key absent from trusted sources |
| Key marked compromised/revoked | Stop using immediately per revocation policy; never fall back to stale |
| Exceeded hard max-stale | Reject or transition to an explicitly designed degraded mode |

### 9.1. Stale Fallback Applies Only to Known Keys

Stale fallback can apply solely to keys previously fetched and validated from the trusted source. Never use stale mode to guess keys for an unknown `kid` or accept tokens merely because upstream is failing.

### 9.2. Bounding Stale Age

Profiles should define:

- Maximum snapshot age permitted during upstream outages.
- Error classes eligible to trigger stale fallback.
- Whether stale fallback is permitted for long-lived tokens.
- Handling upon receiving emergency key-revocation signals.
- Conditions to exit stale mode and recover to a fresh snapshot.

Stale fallback improves availability at the cost of widening the window during which removed keys remain trusted. For leaked or revoked keys, availability must never override rejecting known-unsafe keys.

### 9.3. Never Fall Back on Invalid Signature

If a key is known yet signature verification fails, never fall back to an older snapshot or keep reloading the JWKS searching for another key just to make the token pass. Verification must adhere strictly to configured issuer, `kid`, algorithm, and policy.

## 10. Key Rotation and Cache Synchronization

Overly tight rate limits delay new keys; overly frequent refreshes create excessive load. Coordinate caching policy with the issuer's key-rotation workflow.

### 10.1. Normal Rotation

A safe workflow typically includes:

1. Generate the new key and publish its public key in the JWKS.
2. Wait an appropriate propagation/cache window so verifiers can fetch the new key.
3. Begin signing tokens with the new `kid`.
4. Retain the old public key long enough to verify unexpired old tokens, accounting for clock skew and cache lifetimes.
5. Once old tokens expire and overlap ends, remove the old key from the JWKS.

If the issuer signs with the new key before publication or before recipients can refresh, new tokens may be rejected temporarily. Removing the old key prematurely breaks verification of valid old tokens.

### 10.2. Emergency Rotation

When a private key leaks or shows signs of compromise, do not wait for cache TTLs to expire. Trigger emergency invalidation/refresh via trusted administrative channels, shorten cache lifetimes per policy, and immediately reject the affected key.

Never retain a confirmed-compromised stale key merely for availability. Systems need a way to propagate revocation events or update trust configuration faster than routine refresh cycles.

### 10.3. Jittering Refresh Timing

If all replicas boot together with identical TTLs, their caches expire simultaneously. Add jitter to proactive refresh schedules:

```text
scheduledRefresh = expiryTime - refreshLeadTime - random(0, jitterWindow)
```

Jitter should spread refreshes strictly within freshness policy bounds—never extending a snapshot's perceived freshness past its permitted lifetime.

## 11. End-to-End Flow Preventing Refresh Storms

The diagram below combines caching, single-flight, cooldowns, negative caching, and backoff:

```mermaid
flowchart TD
    A["Receive JWT"] --> B["Identify issuer from trust configuration"]
    B --> C["Read cached JWKS snapshot"]
    C --> D{"Snapshot fresh?"}
    D -->|Yes| E["Look up key by kid/alg/kty/use"]
    D -->|No| F["Request controlled refresh"]
    F --> G{"Single-flight active?"}
    G -->|Yes| H["Wait for shared refresh result"]
    G -->|No| I{"Allowed by cooldown/token bucket?"}
    I -->|No| J["Use stale policy if valid"]
    I -->|Yes| K["Single JWKS fetch"]
    K --> L{"HTTP/JSON valid?"}
    L -->|Yes| M["Atomic snapshot swap"]
    L -->|No| N["Backoff + circuit breaker"]
    N --> J
    M --> E
    H --> E
    J --> E
    E --> O{"Exactly one matching key?"}
    O -->|No, unknown kid| P["Negative cache + reject"]
    O -->|Yes| Q["Verify signature"]
    Q --> R{"Signature valid?"}
    R -->|No| S["Reject, do not re-refresh"]
    R -->|Yes| T["Check claims and accept"]
```

### 11.1. Illustrative Pseudocode

```text
function resolveVerificationKey(tokenHeader, expectedIssuer):
    require expectedIssuer in configuredTrustedIssuers

    state = jwksCache.get(expectedIssuer)
    require state exists or refreshCanBeScheduled(expectedIssuer)

    if state is missing or state.isExpired:
        state = refreshSingleFlightWithRateLimit(expectedIssuer)
        if refresh failed:
            state = applyBoundedStalePolicy(expectedIssuer)

    candidates = selectKeys(
        state.jwks,
        kid = tokenHeader.kid,  // exact match when the token has a kid
        alg = tokenHeader.alg,
        kty = allowedKeyTypesFor(tokenHeader.alg),
        use = "sig" when JWK use is present,
        key_ops includes "verify" when JWK key_ops is present,
        JWK alg matches token alg when JWK alg is present
    )

    if candidates has exactly one eligible key:
        return candidates[0]

    if candidates is ambiguous:
        reject

    if tokenHeader.kid is present and
       negativeCache.has(expectedIssuer, tokenHeader.kid):
        reject

    if refreshAllowed(expectedIssuer):
        state = refreshSingleFlightWithRateLimit(expectedIssuer)
        candidates = selectKeys(state.jwks, tokenHeader)

    if candidates has exactly one eligible key:
        return candidates[0]

    if tokenHeader.kid is present:
        negativeCache.putBounded(expectedIssuer, tokenHeader.kid, shortTTL)
    reject as unknown key

function verifyJwt(token, expectedIssuer, expectedAudience):
    header = parseCompactJwsHeader(token)
    key = resolveVerificationKey(header, expectedIssuer)

    // A known key with an invalid signature is a verification failure.
    // Do not trigger another JWKS refresh for that same failure.
    require verifyJwsSignature(token, key)

    claims = parseClaims(token)
    require claims.iss == expectedIssuer
    require expectedAudience is allowed by claims.aud
    require temporalClaimsAreValid(claims)
    return claims
```

This pseudocode illustrates policy, not a complete implementation. Production code in `refreshSingleFlightWithRateLimit` must handle concurrency, timeouts, retry budgets, `Retry-After`, `ETag`/`304`, and parse errors. If a refresh is blocked by cooldown, never treat that block as permission to accept a key missing from the snapshot.

## 12. Multi-Replica Deployment Architecture

For a service running multiple instances, distinguish these control layers:

| Control Layer | Scope | Effect |
| --- | --- | --- |
| In-process cache | Single instance | Avoids repeated parsing and fetching within an instance |
| In-process single-flight | Single instance / issuer | Coalesces concurrent requests within an instance |
| Shared JWKS cache | Service cluster | Shares validated snapshots across instances |
| Distributed lease | Service cluster / issuer | Limits multiple instances refreshing simultaneously |
| Egress rate limit | Cluster-wide or gateway | Caps total requests to the JWKS source |
| Circuit breaker | Per issuer / endpoint | Isolates failing upstreams |

Not every system needs distributed locks. With few replicas, jittered TTLs, and a JWKS origin able to handle bounded refreshes, local single-flight can suffice. When using shared caches or distributed leases, handle access control, atomicity, snapshot versioning, and lease expiration during slow fetches.

Cache keys must include the trust domain/issuer identifier and configured JWKS URI. Never key caches solely on `kid`, as different issuers can share identical `kid` strings.

## 13. Operational Observability and Alerting

Track these metrics:

| Metric | Meaning |
| --- | --- |
| JWKS refresh attempts | Count of initiated refreshes |
| JWKS refresh success/failure | Success vs. error rates |
| JWKS cache age | Age of current snapshot |
| JWKS response status | Breakdown of `200`, `304`, `429`, `5xx` |
| Refresh coalesced waiters | Requests sharing a single refresh |
| Refresh cooldown denials | Refreshes suppressed by rate limits |
| Unknown-kid count | Occurrences of `kid` without a matching key |
| Negative-cache hit rate | Rejections served from negative cache |
| Backoff/circuit state | Retry and upstream health status |
| Stale-key usage | Usage of old snapshots under policy |
| Key rotation propagation | Time from new key publication until instances observe it |

Never use raw tokens, raw `kid` strings, or sensitive data as metric labels. An attacker can send unbounded distinct `kid` values and blow up metrics cardinality. For forensics, use bounded, sanitized logs without full tokens or secrets.

### 13.1. Alerting Signals

- Sudden spikes in refresh attempts without corresponding key rotations.
- Elevated unknown-`kid` rates from one source or across issuers.
- Multiple instances refreshing the same JWKS endpoint simultaneously.
- Cache age approaching or exceeding maximum stale thresholds.
- Upstream persistently returning `429`, `5xx`, or timing out.
- Sharp drop in valid signature rates right after an issuer key rotation.
- Rapid negative-cache growth indicating a likely random-`kid` flood.

## 14. Key Test Scenarios

| Scenario | Expected Outcome |
| --- | --- |
| Many concurrent requests on cache expiry | At most one refresh per issuer per single-flight scope |
| Many requests with the same unknown `kid` | Refreshes coalesced and rate-limited; rejected if key stays absent |
| Every request carries a random `kid` | Cooldown/token bucket blocks continuous fetches; negative cache stays bounded |
| Known `kid` with invalid signature | Token rejected; zero JWKS reloads triggered by signature failure |
| JWKS returns `304` | Retain current snapshot and update freshness metadata |
| JWKS returns `200` with new key | Validate snapshot, then swap cache atomically |
| JWKS returns malformed JSON or invalid key | Do not overwrite healthy current snapshot |
| Upstream returns `429` with `Retry-After` | Honor retry delay; avoid retry storm |
| Transient upstream outage, token uses known old key | Apply stale policy within permitted bounds |
| Token uses new `kid` during upstream outage | Reject; never guess keys or skip verification |
| Issuer revokes key urgently | Invalidate/refresh via trusted channel; never use compromised stale key |
| Multiple issuers share same `kid` | No cross-issuer cache or key sharing |
| One replica refreshes successfully | Other replicas adopt updated snapshot via sharing/sync |

## 15. Design Checklist

- [ ] Cache JWKS by configured trusted issuer/trust domain and URI.
- [ ] Never fetch keys from arbitrary URLs in JWT headers or claims.
- [ ] Retain snapshots with explicit TTL/freshness and staleness limits.
- [ ] Leverage `Cache-Control`, `ETag`, `If-None-Match`, `Last-Modified`, and `304` where applicable.
- [ ] Parse and validate the full snapshot before swapping caches atomically.
- [ ] Use single-flight to coalesce concurrent refreshes per issuer.
- [ ] Use cooldowns or token buckets to cap sequential refreshes.
- [ ] Enforce global egress caps when running multiple replicas.
- [ ] Negative-cache absent `kid` values with short TTL, capacity bounds, and issuer namespacing.
- [ ] Never refresh JWKS simply because a matched key fails signature validation.
- [ ] Use exponential backoff, jitter, timeouts, retry budgets, and honor `Retry-After`.
- [ ] Protect failing upstreams with circuit breakers and concurrency limits.
- [ ] Use stale fallback solely for known keys within policy bounds; never for revoked/compromised keys.
- [ ] Align TTLs, refreshes, and overlaps with key rotation workflows.
- [ ] Monitor refresh rates, cache age, unknown-`kid` floods, and stale-key usage.
- [ ] Never log full tokens, private keys, or create unbounded metric cardinality from `kid`.

## 16. Self-Check Questions

**Question 1.** Why shouldn't the verifier fetch JWKS on every JWT request?

**Answer:** Every verification request amplifies into an HTTP call to the issuer, raising latency and overloading upstream.

**Question 2.** What problem does single-flight solve?

**Answer:** It coalesces concurrent refreshes for the same issuer into a single fetch, sharing its result across waiting requests.

**Question 3.** Is single-flight enough to defend against a random-`kid` flood?

**Answer:** No. It only coalesces concurrent requests; issuer-level cooldowns or token buckets are needed to throttle sequential refreshes.

**Question 4.** Why must per-`kid` negative caches have capacity bounds?

**Answer:** Attackers can send endless random `kid` values, growing the cache unboundedly unless TTL and eviction caps exist.

**Question 5.** If a key is found yet the signature fails, should we refresh the JWKS?

**Answer:** No. That is a signature verification failure; refreshing repeatedly creates a request-amplification path.

**Question 6.** What do `ETag` and `304 Not Modified` provide?

**Answer:** They check whether the JWKS representation changed without downloading the entire body, saving bandwidth and processing cost.

**Question 7.** Can stale keys be used during upstream errors?

**Answer:** Yes for known keys, if permitted by profile and within hard max-stale bounds. Never use stale keys for unknown keys or confirmed-compromised keys.

**Question 8.** Why is overlap needed during key rotation?

**Answer:** So recipients have time to fetch the new public key before the issuer signs with it, while retaining the old key long enough to verify unexpired older tokens.

## 17. Reference Standards

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): definitions of JWK, JWK Set, and parameters like `kid`, `use`, `key_ops`.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): protected header, `kid`, and JWS signature verification.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims requiring validation.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT verification practices, algorithm selection, and key management.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): conditional requests, validators, and `Retry-After`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, validation, `Cache-Control`, `ETag`, and cache revalidation.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `429 Too Many Requests` and rate-limit signaling.

**Remember:** JWKS refreshes must be governed per issuer. Caches eliminate repetitive fetches; single-flight coalesces concurrent refreshes; cooldowns/token buckets throttle sequential refreshes; negative caches curb repeated lookups but must stay short and bounded; HTTP validators cut transfer costs; backoff and stale policies contain upstream outages. Never refresh simply on invalid signatures, never trust unauthenticated keys, and never serve stale keys that have been revoked.
