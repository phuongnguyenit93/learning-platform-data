# JWKS Caching, Time-to-Live, and Handling Unknown `kid`

## 1. Why Do Verifiers Need to Cache JWKS?

A JSON Web Key Set (JWKS) is a JSON object containing a set of JSON Web Keys (JWKs). For JWTs signed with asymmetric keys, verifiers typically obtain the corresponding public key from the JWKS published by the issuer.

If every request carrying a JWT fetched the JWKS remotely, the system would add latency, increase network traffic, and depend directly on the availability of the key endpoint. Verifiers therefore normally **cache the fetched JWKS** and reuse it for a period of time.

Caching helps:

- Reduce calls to the JWKS endpoint.
- Reduce signature verification latency.
- Allow token verification during brief JWKS endpoint outages within cache policy limits.
- Reduce load on the issuer and key distribution infrastructure.

However, caching also introduces lag between when the issuer changes its key set and when all verifiers observe that change. If cached too long, verifiers may fail to recognize new keys or keep trusting removed keys. If cached too briefly, the system hits the endpoint constantly and becomes brittle under network errors.

JWKS caching is therefore part of key trust policy and the key lifecycle, not merely a performance optimization.

## 2. How Do JWKS and `kid` Work Together?

A JWK describes a single key and its associated properties. A JWKS contains a `keys` array of multiple JWKs. Example:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "rsa-signing-2026-01",
      "alg": "RS256",
      "n": "...",
      "e": "AQAB"
    },
    {
      "kty": "EC",
      "use": "sig",
      "kid": "ec-signing-2026-02",
      "alg": "ES256",
      "crv": "P-256",
      "x": "...",
      "y": "..."
    }
  ]
}
```

In this example, the JWKS publishes two public keys intended for signing/verification. `kid` (Key ID) helps the recipient match the key referenced in the JWT header to the corresponding JWK.

Example JOSE header of a JWS:

```json
{
  "alg": "RS256",
  "kid": "rsa-signing-2026-01",
  "typ": "JWT"
}
```

The verifier uses `kid` to find a candidate in the JWKS fetched from a trusted source, then must still validate the key type, permitted algorithm, intended usage, and actual signature.

`kid` is solely a **key-identifier hint**. It is not the key itself, does not prove signature validity, and does not specify a trusted URL. Never treat an arbitrary `kid` as a hostname, path, or network fetch target.

## 3. JWKS Caches Are Scoped by Issuer and Trusted Key Source

A system may trust multiple issuers. Each issuer can publish its own JWKS URI and maintain its own key set. Consequently, a cache must never use `kid` alone as a global lookup key.

A sound cache key can be based on:

```text
(trusted_issuer, trusted_jwks_uri)
```

After retrieving the JWKS, key selection happens strictly within that issuer's key set, typically by `kid` alongside matching key attributes.

Example:

| Issuer | `kid` | Cache Namespace |
| --- | --- | --- |
| `https://issuer-a.example.test` | `signing-01` | `(issuer-a, jwks-uri-a)` |
| `https://issuer-b.example.test` | `signing-01` | `(issuer-b, jwks-uri-b)` |

Two issuers may use the same `kid` string; that never permits one issuer's key to verify another issuer's token.

### The JWKS Source Must Come from Configuration or Verified Metadata

Verifiers should obtain `jwks_uri` from trusted issuer configuration or protocol-verified metadata discovery. Never fetch keys from `jku`, `x5u`, or other URLs arbitrarily proposed by an unverified token.

When using metadata discovery, confirm `issuer` in metadata matches the configured expected issuer exactly and enforce appropriate HTTPS, redirect, hostname, DNS, and network policies. This prevents tokens from tricking the verifier into accessing internal hosts or unauthorized endpoints (SSRF).

## 4. Where Does JWKS Cache Lifetime Come From?

JWKS defines no mandatory universal TTL field inside the JWK Set JSON object. Cache duration is typically governed by **HTTP caching headers** on the response alongside verifier or intermediary cache policies.

Common headers:

| Header | Role |
| --- | --- |
| `Cache-Control: max-age=300` | Response may be reused for up to 300 seconds per HTTP freshness rules |
| `Cache-Control: no-cache` | Response may be stored, but must be revalidated with the origin before reuse |
| `Cache-Control: no-store` | Response must not be stored in caches under this directive |
| `Cache-Control: must-revalidate` | Once stale, cache must revalidate before reuse under applicable conditions |
| `Expires` | Timestamp when response loses freshness absent higher-precedence directives |
| `ETag` | Validator identifying the response representation version |
| `Age` | Current age of response in shared caches; reduces remaining freshness |

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/jwk-set+json
Cache-Control: public, max-age=300
ETag: "jwks-version-42"
```

In this example, the cache may reuse the response during its HTTP-computed freshness lifetime—up to 300 seconds per `max-age` and related headers. This is not a promise that the key itself is valid only for 300 seconds; it is how long the JWKS response may be cached without revalidation.

### Distinguishing `no-cache` and `no-store`

- `no-cache` **does not mean "do not store."** A cache may store the response, provided it revalidates with the origin before reusing it.
- `no-store` instructs caches not to store the response at all.

Do not confuse these two directives. With JWKS, `no-cache` can still save bandwidth via `ETag` revalidation and `304 Not Modified` responses.

### `max-age` and `Expires`

When a response contains `Cache-Control: max-age`, freshness is normally calculated from `max-age` rather than `Expires` alone. When designing a JWKS endpoint, publish clear, consistent caching policies aligned with key rotation cadence.

Without explicit cache directives, some HTTP caches apply heuristic caching. For security-critical verification keys, do not let uncontrolled heuristic caching govern verifier lifetimes; define explicit policies on the server or client.

## 5. Freshness, TTL, and When to Reload JWKS

**Freshness lifetime** is how long a response remains considered fresh under HTTP caching rules. **TTL** is often used in implementations to describe how long a cache entry is retained or permitted for use; distinguish clearly between storage retention and freshness lifetime.

Example JWKS caching with `max-age=300`:

```text
t = 12:00:00  JWKS fetched successfully
t = 12:00:00  response begins 300-second freshness lifetime
t = 12:04:59  response remains fresh (unless reduced by Age/metadata)
t = 12:05:00  response reaches freshness boundary
t > 12:05:00  must revalidate or fetch a new response before use per policy
```

Exact timing also depends on `Date`, `Age`, transit time, intermediary caches, and HTTP current-age calculations. Do not blindly add full `max-age` to receipt time if the response already arrived with a large `Age`.

### When the Cache Is Fresh

The verifier can use the cached JWKS to look up keys without fetching on every request. This is the normal case, minimizing latency and network load.

### When the Cache Is Stale

The verifier must revalidate or fetch a fresh JWKS per HTTP caching rules and application policy. If the origin supports validators like `ETag`, the verifier can check whether the representation changed without downloading the entire body.

### When Cache Is Cleared or Verifier Starts Up

The verifier must fetch the JWKS from the trusted source before verifying tokens requiring that public key. If the needed key cannot be retrieved, never accept the signature anyway or substitute an untrusted key.

## 6. Revalidation with ETag and `304 Not Modified`

To avoid downloading the entire JWKS when keys have not changed, the endpoint can emit an `ETag`. The verifier stores that validator and sends conditional requests:

```http
GET /.well-known/jwks.json HTTP/1.1
If-None-Match: "jwks-version-42"
```

If the JWKS is unchanged, the server can reply:

```http
HTTP/1.1 304 Not Modified
Cache-Control: public, max-age=300
ETag: "jwks-version-42"
```

A `304` response carries no new JWKS body. The cache keeps using the stored representation and updates freshness metadata per HTTP rules. If content changed, the server returns `200 OK` with the new JWKS and a new validator.

Notes:

- `ETag` must change whenever the JWKS representation changes in a way caches need to detect.
- Do not assume `304` means keys were newly rotated; it only means the revalidated representation remains current.
- Process cache headers on revalidation responses accurately.
- Across multiple intermediary caches, understand freshness and validator behavior at each layer.

Revalidation saves bandwidth, yet does not eliminate detection delay for new keys while the cache remains fresh unless the verifier has a trigger to refresh early.

## 7. Choosing Cache TTL: Balancing Performance and Key Rotation Lag

Long and short TTLs impose different trade-offs:

| Policy | Benefit | Trade-off |
| --- | --- | --- |
| Long TTL | Fewer JWKS endpoint requests, lower network dependency | New keys detected slowly; removed keys linger longer in cache |
| Short TTL | Faster detection of key changes | Higher request volume, latency, and sensitivity to endpoint failures |
| Frequent `ETag` revalidation | Detects changes often without re-downloading full body | Still generates network requests and endpoint dependency |
| HTTP-header TTL plus refresh on unknown `kid` | Efficient normal caching with early rotation discovery | Requires rate limits, concurrency control, and clear error policies |

No single fixed TTL fits all systems. When choosing a TTL, weigh:

- Issuer key-rotation frequency and workflow.
- Maximum JWT lifetime per key.
- Number of verifiers, regions, and intermediary caches.
- JWKS change propagation time.
- Ability to push proactive refreshes or cache purges.
- Risk exposure if a key leaks or needs emergency revocation.
- JWKS endpoint availability and offline verification needs.

TTL must be designed alongside key rotation. Never choose a TTL purely for performance without accounting for how long verifiers take to see new keys or stop trusting retired keys.

## 8. Handling Unknown `kid`

An **unknown `kid`** occurs when a JWT header carries a `kid` value missing from the currently cached JWKS.

Possible causes include:

- The issuer just rotated keys and began signing with the new key.
- The verifier's cache has not updated yet.
- The token came from a different issuer or environment.
- The token contains an invalid `kid` or was forged by an attacker.
- The JWKS endpoint is serving an outdated set or updates have not propagated.
- The verifier is configured with the wrong issuer or JWKS URI.

Do not immediately assume every unknown `kid` is an attack; equally, never trust the token or fetch keys from a token-supplied URL. Execute a controlled refresh flow.

### Recommended Handling Flow

1. Select the issuer/JWKS URI from trusted configuration or metadata.
2. Search the right issuer's cache for a JWK matching `kid` and allowed algorithm/key type.
3. If missing, trigger **one controlled refresh or revalidation** to handle recent issuer key rotation.
4. If multiple concurrent requests encounter an unknown `kid`, coalesce them into one refresh (*single-flight*) instead of issuing parallel fetches.
5. Upon receiving the new JWKS, validate its structure and swap the cache atomically.
6. Look up the key again in the updated JWKS.
7. If still no matching key exists, reject the token.
8. Apply cooldowns, rate limits, or a short negative cache for misses so subsequent requests do not keep triggering fetches.

This flow discovers rotated keys faster than normal TTL expiry while capping endpoint calls.

## 9. Why Never Refresh JWKS Infinitely on Unknown `kid`?

Unverified JWT headers can be crafted by any client. An attacker can send thousands of tokens with random `kid` values:

```text
kid = random-001
kid = random-002
kid = random-003
...
```

If the verifier fetches JWKS for every unknown value, the key endpoint can overload and the verifier can be forced into excessive outbound connections. This is a form of **resource exhaustion / DoS via key refresh**.

Mitigations:

- Rate-limit refreshes per issuer, not merely per `kid`.
- Use single-flight so concurrent requests share one in-flight refresh.
- Enforce a cooldown after a failed refresh or after confirming a `kid` is absent.
- Optionally apply a short negative cache for `(issuer, kid, alg)` after a successful refresh still lacks the key.
- Bound header size, `kid` length, JWKS response size, and network timeouts.
- Prevent requests for one issuer from exhausting caches or refresh budgets of other issuers.
- Monitor unknown `kid` rates and anomalous refresh spikes.

### Negative Caches Must Be Short-Lived

A negative cache temporarily records that a `kid` was looked up and absent from the latest JWKS. It stops the same unknown `kid` from triggering repeated refreshes.

Example:

```text
negativeCacheKey = (issuer, kid, alg)
negativeCacheTTL = short, bounded interval
```

Never keep negative caches too long, because the issuer might publish that key shortly after the failed lookup. Whenever the JWKS snapshot updates successfully, clear or invalidate matching negative entries so new keys are recognized promptly.

Never treat a negative cache as permanent proof a `kid` is invalid. It is strictly a request-throttling mechanism, not a substitute for key verification.

## 10. Selecting a Key After Refresh: `kid` Alone Is Not Enough

Even after locating `kid` in the JWKS, the verifier must confirm the JWK satisfies the active verification operation.

Properties typically checked:

| Property | How It Is Used |
| --- | --- |
| `kid` | Match key identifier strictly by exact string; never normalize case |
| `kty` | Must be compatible with allowed algorithm family and key structure |
| `alg` | If declared in JWK, must match configured algorithm and verifier policy |
| `use` | If present, must fit signature purpose (`sig`) for signature verification |
| `key_ops` | If present, must permit `verify` |
| `crv` | For EC/OKP keys, curve must be supported and compatible with algorithm |
| Key material | Key components must be structurally valid and properly sized for the algorithm |

If multiple JWKs share the same `kid` and match ambiguously, never arbitrarily pick the first one. Require unambiguous key identifiers or reject per policy.

Never let the token dictate the algorithm solely through header `alg`. Verifiers must enforce a preconfigured algorithm allowlist, bind algorithms to key types, and forbid fallback to weak algorithms or mismatched key types.

## 11. Safe and Atomic Cache Updates

During a JWKS refresh, never clear the existing cache at the start of the fetch. If the network request fails or returns malformed data, the verifier would lose its last known valid key set.

Safer workflow:

1. Fetch response from the trusted JWKS URI with timeouts and size limits.
2. Validate HTTP status, policy-appropriate content type, JSON structure, and `keys` array.
3. Validate each JWK, key type, required fields, and security constraints.
4. Build a complete new JWKS snapshot.
5. Only when the snapshot is valid, replace the active cache via an atomic swap.
6. Update `ETag`, freshness metadata, and refresh timestamp.
7. Clear relevant negative cache entries once the new JWKS is accepted.

Public JWKS used for verification must contain only public material appropriate for publication. Verifiers must reject or refuse JWKs containing unexpected private material such as RSA/EC/OKP `d` or symmetric `k`. Never log sensitive key material while parsing responses.

If the new response is invalid, preserve the in-memory last-known-good state for diagnostics and apply error policy. Never treat an unexpected error or empty response as a command to wipe all trusted keys unless explicitly confirmed by protocol/governance.

### Preventing Thundering Herd

When a cache expires, many requests may demand the JWKS simultaneously. If each opens a separate connection, the endpoint suffers a burst.

Mitigations:

- Single-flight or request coalescing: at most one refresh in flight per issuer/cache key.
- Proactive background refresh ahead of freshness expiry where feasible while continuing to serve the fresh cache.
- Refresh jitter so nodes do not query the endpoint in lockstep.
- Cap retries and apply backoff on endpoint failures.
- Limit refreshes triggered by unknown `kid`.

## 12. Using Stale JWKS on Endpoint Errors: Defining the Trade-Off

If the JWKS cache goes stale and the endpoint is unreachable, the verifier must decide whether to continue using the old snapshot or reject verification.

| Option | Benefit | Risk |
| --- | --- | --- |
| Fail closed when unable to revalidate per policy | Prevents trusting potentially revoked keys | JWKS endpoint outages can disrupt verification |
| Use last-known-good within a configured maximum stale window | Preserves availability during brief network blips | May keep trusting keys recently removed or compromised |
| Use stale cache indefinitely | Continues verifying during prolonged outages | Unbounded trust in outdated keys; high security risk |

For sensitive services, default conservatively: never use stale keys indefinitely. Stale usage must also respect HTTP cache directives—for instance, `no-cache` mandates revalidation before reuse and `must-revalidate` forbids serving stale responses arbitrarily. Apply exceptions only under explicit, supported stale-if-error policies. If stale-on-error is allowed, bound its duration, record state, alert, and ensure emergency revocation can override the cache.

**Unknown `kid` must never be resolved using an arbitrary old key.** If refresh fails and the cache lacks a matching key, reject the token. Never try all keys or skip signature checks for availability.

## 13. JWKS Caching and Normal Key Rotation

Key rotation coordinates publishing the new key, switching signing to the new key, and removing the old key.

Common workflow:

1. Generate a new key pair and assign a new `kid`, never reusing an ID already assigned to another key.
2. Publish the new public key in the JWKS while retaining the old key.
3. Wait for propagation and maximum expected cache freshness so verifiers can fetch the new key; or trigger controlled proactive refreshes.
4. Begin signing new JWTs with the new key and set the new `kid` in headers.
5. Keep the old public key in the JWKS until all tokens signed with the old key pass their acceptance window, including leeway and profile time bounds.
6. Remove the old key from the JWKS after the transition window.
7. Monitor unknown `kid`, verification failures, and cache refreshes throughout.

### Why Pre-Publish Before Use?

Verifiers may hold a still-fresh JWKS unaware of the new key. If the issuer signs with the new key before verifiers can fetch it, valid tokens will fail with unknown `kid`.

When relying on periodic refresh cycles, pre-publication lead time should cover at least the longest permitted verifier freshness interval, plus CDN/proxy propagation delay and refresh cooldowns. Unknown-`kid` refresh speeds up discovery, but should not be the sole key distribution mechanism.

### Why Keep the Old Key?

JWTs already signed with the old key still require verification until their acceptance window ends. Deleting the old key prematurely causes updated verifiers to reject unexpired tokens.

Old-key retention must consider:

- Latest timestamp the issuer signed a token with the old key.
- Maximum lifetime of tokens signed by that key.
- Maximum leeway applied by verifiers.
- Clock skew and applicable profile rules.

Do not retain old keys indefinitely without justification. Once older tokens are no longer acceptable, retire the key from the JWKS per governance.

## 14. Handling Compromised Keys or Emergency Revocation

Routine rotation differs from private key compromise. If a private signing key leaks, an attacker can forge cryptographically valid tokens until verifiers stop trusting the matching public key.

Deleting the key from the JWKS does not guarantee all verifiers stop trusting it immediately, because many verifiers hold cached copies.

Response steps to consider:

1. Stop using the compromised private key to sign new tokens.
2. Remove the matching public key from the JWKS and publish the new version.
3. Trigger cache purges/invalidations or proactive refreshes on controllable verifiers and intermediary caches.
4. Maintain a revoked `kid`/key-fingerprint denylist so verifiers reject the key even while stale JWKS copies sit in cache.
5. Issue new tokens with a replacement key and update trust configuration.
6. Assess the window in which tokens may have been forged; revoke affected tokens or sessions per policy.
7. Verify every node has eliminated the old key from verification paths.

In emergencies, availability may yield to untrusting the compromised key. Overly aggressive stale-on-error policies or long cache TTLs slow down revocation, making a cache-independent purge/deny-key channel essential.

## 15. JWT Processing Flow with Cached Keys and Missing/Present `kid`

The flow below illustrates a verifier with a trusted configured issuer and JWKS URI:

```mermaid
flowchart TD
    A[Receive JWT] --> B[Read unverified header for alg and kid]
    B --> C[Select issuer/JWKS URI from trusted config]
    C --> D[Read issuer's JWKS cache]
    D --> E{Header has kid?}
    E -- Yes --> F{JWKS has this kid?}
    F -- Yes --> I[Look up key by kid and check properties]
    I --> J{Exactly one matching key?}
    J -- Yes --> K[Verify signature with permitted algorithm]
    J -- No --> X
    F -- No --> G[Rate-limited single-flight refresh/revalidate]
    G --> H{New JWKS valid?}
    H -- No --> X[Reject]
    H -- Yes --> L[Look up key again by kid and properties]
    L --> M{Exactly one matching key?}
    M -- No --> X
    M -- Yes --> K
    E -- No --> Y[Apply profile key-selection rule]
    Y --> Z{Exactly one safe candidate?}
    Z -- No --> X
    Z -- Yes --> K
    K --> N{Signature valid?}
    N -- No --> X
    N -- Yes --> O[Validate claims and token policy]
    O --> P{Claims valid?}
    P -- No --> X
    P -- Yes --> Q[Accept token]
```

This diagram shows a reference policy. Some profiles permit omitting `kid`; verifiers must then apply safe deterministic rules using key type, algorithm, and other properties. If no candidate or ambiguous candidates exist, reject rather than guessing. Refresh only when no matching candidate exists; never trigger repeated refreshes merely because a signature fails against a matched key.

## 16. Common JWKS Caching Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Not caching JWKS, fetching every request | High latency, endpoint overload, network fragility | Cache per HTTP freshness and explicit policy |
| Caching too long with no refresh path | Verifiers miss new keys or keep trusting old ones | Choose balanced TTL and controlled refresh |
| Using `kid` as a global cache key | Cross-issuer key confusion | Namespace cache by issuer/JWKS URI |
| Fetching JWKS from arbitrary `jku` in JWT | SSRF risk and trusting attacker-specified keys | Use configured/metadata-verified trusted key sources |
| Issuing a new fetch on every unknown `kid` | Refresh-driven DoS | Rate limits, single-flight, cooldown, and negative cache |
| Not refreshing when a new `kid` appears | Valid rotated tokens rejected until TTL expires | Perform controlled one-time revalidation |
| Trusting token merely upon finding `kid` in JWKS | Bypasses signature verification and key constraints | Verify cryptography and key properties |
| Picking the first match when multiple JWKs collide | Ambiguous key selection | Require a unique candidate or reject |
| Clearing cache before validating new JWKS | Failed responses wipe valid key sets | Validate snapshot first, then swap atomically |
| Using stale keys indefinitely on endpoint outage | Keeps trusting revoked keys | Bounded stale policy and purge mechanisms |
| Deleting old key immediately upon switching signing key | Valid unexpired old tokens fail | Maintain overlap per lifetime and leeway |
| Reusing `kid` for a different key | Caches and verifiers confuse key versions | Assign a fresh `kid` per new key |
| Failing to purge caches on key compromise | Verifiers keep trusting compromised keys | Emergency invalidation and deny-key policies |
| Treating `no-cache` like `no-store` | Misunderstands caching and revalidation behavior | Distinguish HTTP directives properly |
| Ignoring `Age` when computing freshness | Uses responses longer than intended | Follow HTTP cache age/freshness math |

## 17. Monitoring JWKS Caches in Operations

To catch rotation or endpoint issues early, track:

- Cache hit/miss rates per issuer.
- Last successful JWKS fetch time and current snapshot age.
- Remaining freshness, configured TTL, and stale state.
- Refresh counts, `304` revalidations, `200` responses, and HTTP errors.
- JWKS fetch, parse, and validation latencies.
- Unknown `kid` counts, unknown-`kid` refresh counts, and post-refresh misses.
- Refreshes coalesced by single-flight or blocked by rate limits.
- Verifiers still holding revoked key IDs.
- Last-known-good/stale snapshot usage counts if permitted by policy.

Logs should identify issuer, `kid`, cache version, and rejection reason without recording full bearer tokens, signatures, or secret material. Bound/sanitize `kid` and issuer lengths to prevent log injection or log flooding.

During incidents, distinguish:

- Unknown `kid` due to legitimate rotation ahead of cache update.
- Unknown `kid` due to wrong-issuer or forged tokens.
- JWKS endpoint errors or invalid metadata.
- JWK matches `kid` yet fails algorithm/key-type compatibility.
- Invalid signature despite finding the matching key.

Each cause requires distinct error codes and operational handling to avoid refresh loops or accidental policy relaxation.

## 18. Test Scenarios for Caching and Unknown `kid`

Verify the following cases:

| Scenario | Expectation | Goal |
| --- | --- | --- |
| Fresh cache contains matching key | Use cache, zero endpoint calls | Cache hit |
| Stale cache | Revalidate or fetch fresh per HTTP policy | TTL/freshness |
| Response has `ETag` and JWKS unchanged | Send `If-None-Match`, process `304`, update freshness | Conditional request |
| JWKS changes and `ETag` changes | Receive `200` with new snapshot | Key rotation detection |
| `Cache-Control: no-cache` | Revalidate before reuse | `no-cache` semantics |
| `Cache-Control: no-store` | Do not store response | `no-store` semantics |
| Response carries large `Age` | Compute remaining freshness accurately without adding full `max-age` | Shared cache age |
| Unknown `kid` while cache is fresh | Trigger controlled early refresh | New key discovery |
| Simultaneous requests with same unknown `kid` | Only one refresh per cache key via single-flight | Thundering herd protection |
| Unknown `kid` still missing after successful refresh | Reject token and apply cooldown/negative cache | Unknown key |
| Continuous stream of random `kid` values | Refreshes rate-limited per issuer | DoS protection |
| JWKS endpoint times out on unknown `kid` | Reject token; never use arbitrary key | Missing verification key |
| New JWKS has invalid JSON or lacks `keys` | Preserve last-known-good snapshot | Atomic cache update |
| Two JWKs share `kid` and both match | Reject due to ambiguous selection per policy | Candidate ambiguity |
| JWK matches `kid` but `kty`/`alg` mismatches | Reject | Key constraints |
| Token uses new key before verifiers fetch JWKS | Reject or refresh per policy; rotation tests catch missing propagation window | Pre-publication overlap |
| Old key removed while old tokens remain valid | Old tokens continue verifying during overlap | Retention |
| Compromised key purged from caches | Tokens signed by revoked key are rejected | Emergency revocation |
| Two issuers share identical `kid` | No cross-issuer key usage | Issuer namespace |
| Verifier starts up with cold cache | Fetch JWKS from trusted URI before verifying | Cold start |
| Endpoint fails while cache is stale | Follows configured stale policy; never stale indefinitely | Availability/security trade-off |

Run integration tests across multiple verifiers/nodes and intermediary caches to confirm consistent JWKS propagation and unknown-`kid` handling.

## 19. Key Principles to Remember

1. JWKS caching lowers load and latency, yet introduces lag in seeing key changes.
2. Namespace caches by issuer and trusted JWKS source; never use global `kid` keys.
3. Cache freshness is typically governed by HTTP headers such as `Cache-Control`, `Expires`, `ETag`, and `Age`.
4. Distinguish `no-cache` (must revalidate before reuse) from `no-store` (never store response).
5. Use `ETag`/`If-None-Match` to revalidate and handle `304 Not Modified` per HTTP rules.
6. On unknown `kid`, allow one early refresh backed by single-flight, rate limits, cooldowns, and a short negative cache.
7. If no matching key exists after refresh, reject the token; never fall back to untrusted keys.
8. Select keys strictly matching `kid`, `kty`, `alg`, `use`, `key_ops`, and algorithm policy.
9. Validate the new JWKS before replacing cache; keep last-known-good solely within bounded stale policy.
10. Pre-publish new keys before signing with them, and keep old keys until old tokens exit their acceptance window.
11. Compromised keys require emergency invalidation/purge workflows; removing from JWKS does not purge verifier caches automatically.
12. Monitor cache age, refreshes, unknown `kid`, endpoint errors, and revocation status in operations.

### Reference Standards

- [RFC 7517 — JSON Web Key (JWK), Section 5](https://www.rfc-editor.org/rfc/rfc7517#section-5): JWK Set format and key properties.
- [RFC 7515 — JSON Web Signature (JWS), Section 4.1.4](https://www.rfc-editor.org/rfc/rfc7515#section-4.1.4): JOSE header parameter `kid`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, validation, cache directives, and HTTP cache behavior.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm/key selection and secure JWT verification.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer metadata and `jwks_uri`.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): authorization server metadata and JWKS endpoints.

**Conclusion:** JWKS caching must balance freshness, availability, and key rotation speed. When encountering an unknown `kid`, verifiers should perform a controlled refresh from the trusted JWKS source, validate the new snapshot, limit repeated fetches, and reject if no matching key exists. Caching, old/new key overlap, and emergency cache purging must be designed together to ensure stable verification and timely untrusting of retired or compromised keys.
