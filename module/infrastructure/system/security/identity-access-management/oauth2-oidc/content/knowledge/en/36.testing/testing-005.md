# Rotating JWKS, Unknown Keys, and Stale Caches

Resource Servers (RS) and OpenID Connect Relying Parties (RP) typically verify JWT signatures using public keys published by the Authorization Server (AS)/OpenID Provider (OP) via a JSON Web Key Set (JWKS). To avoid calling the JWKS endpoint on every request, these components cache the key set. When the AS rotates keys, the RS must acquire the new key early enough to verify new tokens while retaining the old key long enough to verify still-valid tokens signed earlier.

Three scenarios require dedicated testing: **key rotation**, **unknown kid**, and **stale JWKS cache**. Rotation is a planned key change; unknown `kid` indicates a token referencing a key not yet in the cache; stale cache refers to a cached JWKS that has aged out or cannot be revalidated. A sound system must handle all three without accepting unverifiable signatures, without rejecting valid tokens en masse, and without allowing forged tokens to trigger a request storm against the AS.

## 1. JWKS and the Role of `kid`

A JWKS is a JSON Web Key Set containing the public JWKs published by an issuer. A JWT header may include `kid` (Key ID) so the verifier can select the matching key from the JWKS. `kid` is a key identifier label within an issuer's key set; it is not proof of authenticity and is not guaranteed to be globally unique across issuers.

JWT header example:

~~~json
{
  "alg": "RS256",
  "kid": "signing-2026-03",
  "typ": "at+jwt"
}
~~~

Abbreviated JWKS example:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "signing-2026-03",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

When verifying, the RS/RP must:

1. Identify the issuer from established trust configuration.
2. Fetch the JWKS bound to that specific issuer.
3. Select the matching key by `kid` and key type, `use`, and `alg` attributes.
4. Verify the signature using an allowlisted algorithm.
5. Check issuer, audience, expiration, and token profile.

Never fetch keys from arbitrary `jku` or `x5u` URLs in a JWT header. Never iterate through every key of every issuer until a signature happens to match. Never skip signature verification just because a `kid` is missing from the cache.

## 2. Key Rotation Lifecycle

An AS must rotate signing keys periodically or during incidents. A planned rotation typically uses an overlap window so RS instances have time to pick up the new public key while still verifying tokens signed with the old key.

Typical sequence:

~~~text
T0: JWKS publishes K_old
       |
T1: JWKS publishes K_old + K_new
       |
T2: AS begins signing tokens with K_new
       |
T3: Tokens signed with K_old expire per policy
       |
T4: JWKS removes K_old, leaving only K_new
~~~

Principles:

- Publish the new public key before issuing tokens signed by the new private key.
- Keep the old key in the JWKS long enough for still-valid old tokens to be verified.
- Account for access token lifetime, ID token lifetime, clock skew, and cache/revalidation intervals.
- Switch signing keys according to an observable, rollback-capable plan.
- Remove the old key after no valid tokens remain that require verification under that key.
- Maintain a separate emergency procedure when a private key is compromised; never apply normal overlap mechanically.

The overlap window must not be chosen arbitrarily. It must cover the lifetime during which tokens signed with the old key remain accepted, plus clock skew and JWKS distribution delays. Long-lived tokens or offline clients require separate assessment.

## 3. Testing Rotation Across Phases

A rotation test must check more than whether the JWKS contains the new key. It must prove the verifier accepts valid tokens at every phase and rejects invalid ones.

| Phase | JWKS State | Tokens Tested | Expected Result |
|---|---|---|---|
| Pre-rotation | Only K_old | Token signed with K_old | Accept if other claims are valid. |
| Publish new key | K_old and K_new | Old token and test token signed with K_new | Both verify after cache updates. |
| Switch signer | K_old and K_new | New token signed with K_new | Accept. |
| Overlap | K_old and K_new | Unexpired old token, new token | Both accepted per policy. |
| Remove old key | Only K_new | New token | Accept. |
| After old key removal | Only K_new | Expired K_old token | Reject as expired or key no longer trusted. |
| After old key removal | Only K_new | Unplanned still-unexpired K_old token | Detect rotation/overlap bug; never re-add keys not published by the issuer. |

Tests must cover both cache hits and cache misses, since one node may have refreshed its JWKS while another still holds the older copy. Test across multiple RS instances and deployment regions if the system is distributed.

## 4. Unknown `kid`: Handling Tokens Referencing Uncached Keys

When a JWT carries a `kid` absent from the JWKS cache, at least two possibilities exist:

- The AS just published a new key and a valid token was signed with it.
- A forged token uses a random `kid` to force repeated JWKS fetches or exploit weak key-selection logic.

Safe workflow:

1. Confirm the issuer is allowlisted and obtain the JWKS URI from trusted metadata.
2. Look up `kid` in the JWKS cache for that exact issuer.
3. If absent, request a bounded JWKS refresh.
4. Allow at most one concurrent refresh per issuer/cache generation (single-flight).
5. After refresh, look up `kid` again and validate key attributes.
6. If the key is still absent or the signature fails, reject the token.
7. Record unknown-`kid` and refresh-result metrics without logging raw tokens.

An unknown `kid` is never a reason to skip signature verification. Never accept a token simply because the issuer looks trusted or the claims look plausible.

## 5. Preventing Unknown-`kid` Request Storms

An attacker can send numerous forged JWTs, each carrying a random `kid`. If every request triggers a JWKS fetch, the RS can suffer local DoS or overload the AS.

Recommended controls:

- Single-flight refresh keyed by issuer and JWKS URI.
- Cooldown between refreshes triggered by unknown `kid`.
- Rate limiting on refreshes per issuer.
- Short negative cache for nonexistent `kid` values within a JWKS generation.
- Limits on JWT header size and key count in a JWKS.
- Timeouts, retries with backoff, and jitter.
- Never let clients dictate the JWKS URL.
- Partition unknown-`kid` metrics by normalized issuer, never by raw `kid` with unbounded cardinality.

Negative caching must be short-lived and bound to the JWKS generation/version. If the AS publishes a new key immediately after the verifier records a missing `kid`, the verifier must still have a path to refresh once the cooldown expires or a rotation signal arrives. An unbounded negative cache can cause valid new keys to be persistently rejected.

## 6. What Is a Stale JWKS Cache?

A JWKS cache becomes stale when the key set stored in the RS exceeds its freshness window or no longer reflects the key set currently published by the issuer. Staleness can arise from:

- Excessively long cache TTLs or ignoring `Cache-Control`.
- Revalidation failures due to DNS, TLS, network issues, or AS outages.
- Some nodes failing to refresh while others refreshed.
- Bugs handling `ETag`/304 responses.
- Invalid new JWKS responses causing the cache to retain the prior copy.
- Cache keys not namespaced by issuer or environment.

A stale cache does not automatically mean old keys are invalid. During planned overlap, old keys may still be published by the issuer and needed for valid tokens. What must be distinguished is whether the cache remains within policy-permitted usage bounds and whether the key is still published by the trusted issuer.

## 7. HTTP Caching and Revalidation

The JWKS endpoint may return `Cache-Control`, `Expires`, `ETag`, and `Last-Modified`. Verifiers should honor HTTP caching semantics while enforcing operational TTL bounds.

Revalidation request example:

~~~http
GET /.well-known/jwks.json HTTP/1.1
Host: identity.example.net
If-None-Match: "jwks-v42"
~~~

If the key set is unchanged:

~~~http
HTTP/1.1 304 Not Modified
ETag: "jwks-v42"
Cache-Control: public, max-age=300
~~~

A 304 response carries no body. The verifier retains the cached JWKS and updates freshness per the valid response. Never replace the cache with an empty key set simply because 304 lacks JSON.

If receiving 200:

1. Enforce response size and fetch timeout limits.
2. Parse JSON and validate JWKS structure.
3. Verify each JWK has required fields and contains no private key material.
4. Confirm key type/use/alg match policy.
5. Only after validation succeeds, swap the cache atomically.

Never overwrite a healthy cache with an error HTML page, malformed JSON, or a response from an untrusted host.

## 8. Stale-if-Error and Fail-Closed Decisions

When the JWKS endpoint is temporarily unreachable, a system may consider using a stale cache within a bounded stale window. The decision depends on the token and key:

| Scenario | Safe Handling |
|---|---|
| Token uses a cached key within the stale window, no compromise signal | May continue verifying from cache per approved outage policy. |
| Token uses a new `kid`, key absent from cache, endpoint unreachable | Signature cannot be verified; reject token. |
| Issuer/key flagged compromised or suspended | Disallow stale allowance; block per incident policy. |
| Cache exceeds maximum stale limit | Fail closed; do not trust keys indefinitely. |
| New JWKS response fails validation while old cache remains within policy | Keep healthy cache; log refresh error and stale status. |

Failing closed may reduce availability during an AS outage, but when a signature cannot be verified there is no basis to accept new tokens. Never fail open to accept JWTs with unknown `kid` values.

## 9. Cache Isolation Across Issuers and Environments

In multi-issuer systems, `kid` values can collide. For example, Issuer A and Issuer B may both publish `kid` `key-1` with different public keys. Therefore caches must never use `kid` alone as the lookup key.

The cache key should include:

~~~text
(
  environment,
  trusted_issuer,
  verified_jwks_uri,
  configuration_version
)
~~~

JWKS caches must be partitioned by issuer and environment. Never use staging key sets to verify production tokens; never use Issuer A's key set for Issuer B's tokens. When a tenant is offboarded, invalidate only the relevant cache/trust entry per policy; avoid wiping shared issuer caches still used by other tenants.

## 10. Key Selection and Validation

Once a JWKS is obtained, the verifier should not pick a key solely by `kid` and ignore remaining metadata. Verify:

- `kty` matches an allowed signing algorithm.
- `use`, if present, allows signature verification.
- `key_ops`, if present, permits verification.
- `alg`, if declared, is in the allowlist.
- `kid` identifies a key within the matching issuer's key set.
- The JWK contains no private parameters.
- The JWT signature actually verifies successfully.

If `kid` is absent or multiple keys match, follow the defined token profile and policy. Never guess keys arbitrarily. A token must be rejected if the verifier cannot unambiguously resolve a valid key per configured rules.

## 11. Concurrency and Multi-Instance Testing

In production, many requests may encounter an unknown `kid` simultaneously. If each request refreshes independently, a single rotation can trigger hundreds of JWKS requests. Test:

1. Fire many concurrent requests with tokens using `K_new` while the cache holds only `K_old`.
2. Confirm only one JWKS refresh runs for that cache key.
3. Remaining requests wait for the result or receive bounded retry handling.
4. Once refresh completes, valid tokens signed with `K_new` verify successfully.
5. Tokens with forged `kid` values are still rejected.
6. One failing issuer does not block refreshes for other issuers.
7. Multiple RS instances eventually converge on the same JWKS generation.

With distributed caches, test locking/leases and consistency. With node-local caches, allow bounded convergence time and monitor stale nodes. Never assume one instance refreshing successfully means all instances have updated.

## 12. Testing Outages, Timeouts, and Error Responses

Construct controlled fault simulations:

| JWKS Endpoint Failure | Expected Result |
|---|---|
| Timeout while cache is still fresh | Requests continue using valid cache. |
| Timeout while cache is stale within stale window | Use cache only if outage policy allows and no compromise signal exists. |
| Timeout on cache miss | Key cannot be verified; reject token. |
| HTTP 500 | Do not overwrite healthy cache; retry with backoff. |
| DNS failure / TLS failure | Never fall back to an untrusted host; retain cache per policy. |
| HTTP 200 with non-JWKS JSON body | Reject response and retain healthy cache. |
| Empty JWKS or missing expected keys | Do not blindly wipe healthy cache; raise alert. |
| HTTP 304 | Keep existing representation and update freshness properly. |
| Oversized response or excessive key count | Reject per resource limits. |
| Issuer suspended/compromised | Revoke stale allowance and enforce emergency block. |

Tests must verify both API behavior and metrics/logs. A fetch error should not be masked as a generic signature failure; distinguish upstream outages from invalid tokens.

## 13. Testing Key Compromise and Emergency Rotation

Key compromise differs from normal rotation. If a private signing key leaks, attackers can mint forged tokens with valid signatures. When a compromise is reported, verify:

- Has the AS stopped signing with that key?
- Has the public key been removed from the JWKS?
- Does the RS perform an emergency refresh or receive an invalidation event?
- Is the stale cache invalidated for that issuer/key?
- Are tokens issued with the compromised key revoked/denied per system capability?
- Are alerts triggered for unknown `kid` and anomalous new signatures?
- Do token lifetimes and session/grant policies require emergency handling?

Simulation test:

1. Cache currently holds `K_compromised`.
2. Incident signal flags the key/issuer as compromised.
3. Updated JWKS removes `K_compromised` and includes `K_replacement`.
4. Verifier receives invalidation or performs emergency refresh.
5. New tokens signed with `K_replacement` are accepted after verification.
6. Tokens signed with `K_compromised` are rejected per emergency policy, even if the prior cache had stale allowance.

Never rely on stale-if-error to preserve trust in a confirmed compromised key. Emergency denial must override cache availability.

## 14. Testing Metadata and JWKS URI Trust

The JWKS URI must come from verified issuer metadata or trusted administrative configuration. Tests must ensure:

- `issuer` in metadata matches the expected issuer exactly.
- JWKS URI uses HTTPS per policy.
- Redirects to other hosts are checked against an allowlist.
- JWKS is never fetched from `jku`/`x5u` headers of unverified JWTs.
- Tenants/clients cannot supply arbitrary JWKS URLs for the verifier to fetch.
- DNS, redirect, and proxy behavior cannot enable SSRF into internal networks.
- Metadata changes to JWKS URIs are validated and audited.

If metadata refresh fails, never automatically trust a new JWKS URI delivered over an unverified channel. Metadata caches and JWKS caches are related yet require independent validation.

## 15. Comprehensive Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| ROT-01 | K_old token before rotation, key still in JWKS | Accept if token and claims are valid. |
| ROT-02 | JWKS publishes K_new, cache refresh succeeds | K_new token verifies. |
| ROT-03 | K_old token during overlap and unexpired | Accept per policy. |
| ROT-04 | K_old removed after tokens expire | K_old token rejected. |
| ROT-05 | K_old compromised with emergency invalidation | Do not continue using stale K_old. |
| KID-01 | Unknown `kid` seen first time, refresh finds key | Verify signature then accept if other checks pass. |
| KID-02 | Unknown `kid` still missing after refresh | Reject token. |
| KID-03 | Multiple concurrent requests with same unknown `kid` | Only one refresh runs for that cache key. |
| KID-04 | Many tokens with random `kid` values | Rate limit/cooldown prevents request storm. |
| KID-05 | Negative cache holds old `kid`, issuer publishes new key | Can refresh again after limit; new key is not permanently rejected. |
| CACHE-01 | Fresh JWKS cache | No fetch needed per request. |
| CACHE-02 | Unchanged ETag and server returns 304 | Keep current key set, update freshness. |
| CACHE-03 | Valid 200 JWKS with new key | Validate then atomically replace cache. |
| CACHE-04 | Invalid JSON/HTML JWKS response | Keep healthy cache, log error and alert. |
| CACHE-05 | Stale cache within stale window during upstream outage | Behavior matches outage policy. |
| CACHE-06 | Cache exceeds stale maximum | Fail closed. |
| ISS-01 | Two issuers share same `kid` with different keys | Each issuer uses only its own JWKS. |
| ISS-02 | Staging and production use identical `kid` | No cache sharing across environments. |
| ISS-03 | JWT header points `jku` to unknown host | Do not fetch that URL. |
| LOAD-01 | Multiple nodes refresh simultaneously | Single-flight/locking present and convergence within bounds. |

Each test should verify status/decision, JWKS fetch count, cache generation, log codes, and metrics—not just request success or failure.

## 16. Test Harness and Test Data

A stable test suite needs a JWKS test server or mock issuer allowing control over key sets and HTTP responses. Never use production keys or real production tokens.

Fixtures can include:

- `K_old` and `K_new` with dedicated test key pairs.
- Valid JWTs signed with `K_old`/`K_new`.
- JWT with a nonexistent `kid`.
- JWT with an invalid signature and an existing `kid`.
- JWT with an algorithm not in the allowlist.
- JWKS responses with `ETag`, 304, 200, 500, timeouts, and malformed bodies.
- Two test issuers sharing a `kid` with different public keys.
- Fake clock to test token expiry and stale windows.
- Multiple RS instances or cache workers to test concurrency.

Tests must never print private keys or raw tokens to logs. Use non-sensitive fixture keys stored strictly in test environments.

## 17. Observability and Alerting

Track these metrics keyed by normalized issuer:

| Metric | Meaning |
|---|---|
| JWKS cache hit/miss | Ratio of requests served from cache vs. requiring fetch. |
| JWKS age / stale duration | Cache age and time spent operating stale. |
| Refresh success/failure | Connectivity and response validation status. |
| Unknown `kid` count | Count of tokens referencing unknown keys. |
| Refresh triggered by unknown `kid` | Helps detect rotations or `kid` floods. |
| Refresh concurrency/suppressed count | Effectiveness of single-flight and cooldowns. |
| Key count / key generation | Tracks JWKS changes. |
| Signature validation failure | Detects forged tokens, key mismatches, or broken caches. |
| Rotation propagation time | Time for all nodes to receive new keys. |

Alert when:

- JWKS refreshes fail persistently.
- Cache exceeds maximum stale threshold.
- Unknown `kid` counts spike unexpectedly.
- JWKS fetch counts spike abnormally.
- One node stays on an old key generation after other nodes updated.
- Issuer publishes an empty key set or changes keys unscheduled.
- A compromise signal exists while a verifier still uses the old key.

Never put raw JWTs, access tokens, or arbitrary `kid` values in metric labels. Use internal issuer IDs and error categories to avoid leaks and high cardinality.

## 18. Incident Response Runbooks

### Sudden Spike in Unknown `kid`

1. Identify which issuer has rising unknown `kid` counts.
2. Check for announced rotation events or JWKS changes.
3. Verify whether refreshes succeeded and the new key appears in the JWKS.
4. Inspect request rates, IP/source patterns, and distinct `kid` counts.
5. Enable/tighten cooldowns and rate limits if flood indicators appear.
6. Never bypass signature validation.
7. If the new key is legitimate, confirm all RS instances received the new JWKS generation.

### JWKS Endpoint Unavailable

1. Check DNS, TLS, egress, and issuer status.
2. Record cache age and last successful refresh time.
3. Determine whether tokens use cached keys or new `kid` values.
4. Apply stale policy; reject tokens if a new key cannot be verified.
5. Check for compromise/suspension signals before allowing stale keys.
6. When the endpoint recovers, perform a controlled refresh and validate the key set.
7. Measure recovery time and affected request counts.

### Rotation Causes Widespread 401s

1. Identify which `kid` incoming tokens are signed with.
2. Compare the issuer's live JWKS against RS caches.
3. Check whether the new key was published before the signer switched.
4. Check whether `ETag`/304 or TTLs prevented caches from updating.
5. Check whether the old key was removed before the overlap window ended.
6. Restore JWKS/rotation through issuer-governed procedures; never establish out-of-band key trust manually.
7. Re-test old and new tokens before closing the incident.

### Private Key Compromise Detected

1. Trigger the incident process and flag the issuer/key compromised.
2. Stop signing with the exposed private key.
3. Remove the public key from JWKS and emit an emergency invalidation signal.
4. Disable stale allowance for that key.
5. Rotate to a new key and publish per emergency procedure.
6. Assess tokens/grants/sessions issued under the compromised key.
7. Monitor requests carrying tokens signed with the old key and preserve safe audit evidence.

## 19. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Switching signer to K_new before publishing public key | RS lacks the key to verify new tokens. | Publish first, wait for propagation, then switch signer. |
| Removing K_old immediately once K_new exists | Still-valid old tokens get rejected. | Maintain overlap covering token lifetime and clock skew. |
| Retaining K_old indefinitely | Continues trusting keys no longer published by issuer. | Remove after overlap; support emergency removal. |
| Triggering a fetch on every unknown `kid` | DoS and JWKS endpoint overload. | Single-flight, cooldown, rate limit, and short negative cache. |
| Excessively long negative cache | Legitimate new keys suffer prolonged rejection. | Short TTL, tied to cache generation, allowing refresh. |
| Caching solely by `kid` | Key collision across issuers or environments. | Namespace by issuer, JWKS URI, and environment. |
| Unlimited stale key usage | Trusts removed or compromised keys. | Maximum stale bound and emergency invalidation. |
| Overwriting cache with invalid JWKS responses | Valid tokens fail verification or cache breaks. | Validate response then replace atomically. |
| Mishandling `ETag`/304 | Repeated refreshes or accidental cache clearing. | Follow HTTP caching semantics. |
| Accepting JWT when no key is found | Bypasses signature proof. | Reject whenever signature cannot be verified. |
| Fetching keys from token `jku`/`x5u` | SSRF and key injection. | Use only JWKS URI from trusted issuer configuration. |
| Using stale cache after compromise signal | Continues trusting attacker-forged signatures. | Emergency denial overrides availability. |

## 20. Testing Completion Checklist

Before signing off on JWKS cache/rotation implementation, verify:

- [ ] Issuer and JWKS URI come from verified trust configuration/metadata.
- [ ] Cache keys include issuer and environment.
- [ ] Key selection checks `kid`, `kty`, `use`, `key_ops`, and `alg` per policy.
- [ ] Arbitrary `jku`/`x5u` URLs in JWTs are never fetched.
- [ ] Rotation publishes new keys before the signer uses them.
- [ ] Overlap covers valid old tokens and clock skew.
- [ ] Old keys are removed after overlap per policy.
- [ ] Emergency key compromise invalidates stale allowance.
- [ ] Unknown-`kid` refreshes enforce single-flight, cooldown, and rate limiting.
- [ ] Negative caches are short-lived and expire when JWKS generation changes.
- [ ] HTTP `Cache-Control`, `ETag`, `Last-Modified`, and 304 are handled properly.
- [ ] JWKS responses are validated before atomic replacement.
- [ ] Outage behavior is defined for fresh cache, stale cache, cache miss, and unknown `kid`.
- [ ] Multi-instance propagation and cache consistency are tested.
- [ ] Metrics/alerts exist for cache age, refresh failures, unknown `kid`, and rotation propagation.
- [ ] Runbooks have owners and have been rehearsed.
- [ ] Test fixtures use no production private keys/tokens and log no credentials.

## 21. Principles to Remember

1. `kid` only helps select a key within a trusted issuer's JWKS; it does not verify a token.
2. Safe rotation requires publishing the new key before use and keeping the old key for an appropriate overlap.
3. Unknown `kid` requires bounded refresh; if the key is still missing or signature fails, reject the token.
4. Single-flight, cooldowns, rate limits, and short negative caches prevent unknown-`kid` request storms.
5. Stale caches may be used only within policy-approved windows and without compromise signals.
6. When a new key cannot be verified during a cache miss and JWKS endpoint outage, reject the token.
7. JWKS caches must be namespaced by issuer and environment; `kid` is not globally unique.
8. New JWKS responses must be validated before replacing the cache; upstream errors must not corrupt healthy caches.
9. Emergency key compromise requires immediate invalidation and takes priority over stale availability.
10. Testing must cover multiple nodes, HTTP cache semantics, rotation, unknown `kid`, outages, and key compromise.

The JWKS cache is part of the signature trust mechanism, not merely a performance optimization. Good testing must prove the system picks up new keys on time, continues verifying old tokens during valid overlap, rejects tokens using unknown keys, and handles outages according to clear policy. Never trade away signature verification to mask cache bugs or preserve availability at any cost.
