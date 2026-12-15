# Unknown kid, JWKS Failures, and Key Changes During Active Requests

## 1. Why Test Key Lifecycle During JWT Verification?

A resource server verifies JWT signatures using public keys published by the issuer, typically via a JSON Web Key Set (JWKS). In a JWS token, the protected header may carry a kid (Key ID) so the verifier can pick the corresponding key from the issuer's key set.

In production operations, key sets are not static:

- The issuer adds a new key when preparing for rotation.
- The issuer stops signing with the old key yet keeps its public key to verify older tokens.
- The JWKS endpoint may time out, return HTTP errors, serve malformed data, or suffer network disruptions.
- The verifier may hold a stale cache when a token arrives signed by the new key.
- Multiple requests may simultaneously encounter an unknown kid and trigger concurrent JWKS fetches.
- A key may be compromised and require emergency invalidation while requests are actively being verified.

If mishandled, the system can reject valid tokens during rotation, accept tokens signed with a revoked key, trigger request storms against the JWKS endpoint, or inadvertently trust keys supplied by untrusted sources.

This article focuses on three scenario groups: **unknown kid, unreachable/malformed JWKS, and key changes while requests are in flight**. The goal is to test both correctness of verification decisions and resilience/DoS resistance.

This lesson belongs to the **Security Testing** chapter of the **Security - JSON Web Token (JWT)** module. Content applies generally to JOSE/JWT across all platforms, independent of Java or any framework.

## 2. JWT Verification Model Using JWKS

### 2.1. What Is a JWKS?

A JWKS is a JSON Web Key Set containing an array of JWKs. Each JWK describes a key and the attributes needed to use it. For asymmetrically signed JWTs, the issuer typically publishes public keys for resource servers to verify signatures.

Abbreviated JWKS example:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "rsa-2026-01",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    },
    {
      "kty": "EC",
      "kid": "ec-2026-02",
      "use": "sig",
      "alg": "ES256",
      "crv": "P-256",
      "x": "<public-x>",
      "y": "<public-y>"
    }
  ]
}
~~~

This is an illustrative structure. Key values are omitted; a public JWKS must never contain private key material.

### 2.2. kid Is a Key Selection Hint

kid resides in the JWS protected header and helps the verifier locate the matching JWK. Because it is supplied by the token, it must be treated as **untrusted input until the signature is verified**.

The verifier must never trust kid as proof the token came from the issuer, use kid to select algorithms outside the allowlist, concatenate kid into URLs or filesystem paths, fetch keys from token-declared URLs, or arbitrarily pick another key when kid is missing.

kid only assists in selecting a key candidate. The verifier must still validate the algorithm, key type, issuer, audience, lifetime, and signature per the token profile.

### 2.3. Basic Verification Flow

~~~mermaid
flowchart TD
    A[Receive JWT] --> B[Bounded parse of protected header]
    B --> C[Select issuer from trust configuration]
    C --> D[Read issuer's JWKS cache]
    D --> E{Found exactly one matching key?}
    E -->|Yes| F[Check alg, kty, use, key_ops]
    E -->|No| G[Controlled JWKS refresh]
    G --> H{Refresh succeeded and key appeared?}
    H -->|Yes| F
    H -->|No| I[Reject or report dependency unavailable]
    F --> J[Verify signature]
    J --> K[Validate iss, aud, exp, nbf, and token profile]
    K --> L[Authorization decision]
~~~

Exact execution order may vary by library, yet tokens must never reach authorization before signature verification and mandatory checks complete.

### 2.4. Trust Configuration Governs the JWKS Endpoint

The verifier must know which issuers are trusted and which JWKS URI belongs to each issuer. The URI can come from trusted static configuration or discovery metadata validated against an issuer allowlist.

Never use an unverified iss to query arbitrary metadata endpoints. Never use token-supplied jku or x5u as default key sources, as doing so enables SSRF or allows trusting attacker-controlled keys.

## 3. Selecting Keys Safely from JWKS

### 3.1. Do Not Compare Only kid

After locating a JWK by kid, the verifier must check compatible attributes:

| Attribute | What to Check |
| --- | --- |
| kid | Exact match with key identifier per policy |
| kty | Key type supported for the algorithm |
| use | If present, must suit signatures, typically sig |
| key_ops | If present, must allow the verify operation |
| alg | If present, must match algorithms configured for the issuer/token profile |
| Curve/key size | Within accepted algorithms and parameters list |
| Key material | Complete valid public parameters; no private material present or used |

Not every JWK carries all optional attributes. The verifier must apply explicit rules for omitted attributes without inferring broader usage than permitted by the profile.

### 3.2. One kid Must Unambiguously Map to One Key

If a single JWKS contains multiple JWKs sharing the same kid that could both be selected, the result is ambiguous. Never pick the first or last key in array order.

Safe policy:

- Reject key sets containing ambiguous duplicate kids.
- Never update the cache with a JWKS that failed validation.
- Log the event and alert the issuer/operator.
- Never fall back to another key simply because verification failed with the first key.

The same kid string may exist across distinct issuers if caches are namespaced by issuer, yet within a single issuer/key set, the identifier must enable unambiguous selection.

### 3.3. Tokens Without kid

kid is not mandatory across all JWS forms. Handling depends on the token profile:

- If the profile requires kid, tokens missing kid must be rejected.
- If the issuer has only one compatible key and the profile allows omitting kid, the verifier may unambiguously select that single key.
- If multiple compatible keys exist without a kid, never trial keys indiscriminately unless the profile explicitly specifies how to handle it.

Never treat a missing kid as an excuse to bypass the algorithm allowlist or other checks.

### 3.4. kid Does Not Determine the Algorithm

The verifier must maintain an algorithm allowlist independent of the token header. For example, an issuer might be permitted to sign only with RS256. If a token declares alg=HS256, the presence of kid in the JWKS does not make that algorithm valid.

Disallow alg=none, prevent confusion between symmetric and asymmetric algorithms, and never automatically accept an algorithm merely because the JWK lists a matching alg field.

## 4. When Is a kid Considered Unknown?

### 4.1. Unknown kid in Cache

The verifier holds a valid cached JWKS yet cannot find the token's kid. Several causes are possible:

- Forged token using a random kid.
- The issuer just rotated keys and the verifier has not refreshed its JWKS yet.
- The token came from a different issuer than configured on the verifier.
- The issuer misconfigured token issuance or used the wrong key ID.
- The cache is out of sync or holding an older snapshot.

You cannot immediately assume every unknown kid is an attack or that every unknown kid is a rotation. Perform a controlled refresh before deciding.

### 4.2. Bounded Single Refresh

A typical workflow:

1. Look up kid in the current JWKS cache.
2. If absent, request a JWKS refresh for the trusted issuer.
3. Coalesce concurrent requests via single-flight/coalescing.
4. If refresh succeeds, validate the full new JWKS and swap the cache atomically.
5. Look up kid again in the new snapshot.
6. If still no matching key exists, reject the token.

Never loop refreshes indefinitely within a single request. A request should perform a finite refresh attempt—typically a single refresh triggered by unknown kid—and terminate.

### 4.3. Unknown kid After Successful Refresh

If the JWKS endpoint returns valid data and the verifier updates its cache successfully yet kid still does not exist, the token cannot be verified against trusted keys.

The outcome is authentication rejection. For Bearer-token APIs, the response may indicate invalid_token per OAuth/resource-server contracts, typically HTTP 401.

Never pick an arbitrary key from the JWKS, accept an unverified signature, skip signature checks to validate claims, or fetch keys from a URL inside the token.

### 4.4. Missing kid vs. Unreachable JWKS Are Distinct States

If JWKS fetching fails, the verifier lacks proof that kid is absent from the active key set. This is a dependency error or indeterminate state.

Without a matching cached key, the system must still **fail closed**: grant no access. Operationally, however, distinguish:

- Invalid token or kid absent after a successful refresh: authentication error, typically 401.
- Unable to fetch JWKS and no matching cached key: dependency unavailable, potentially 503 or transient error per API contract.

Never return 200 or continue processing without verifying the signature. Also avoid mapping every JWKS outage to 401 if doing so masks infrastructure failures and misleads clients into thinking their credentials are definitely invalid.

## 5. Mitigating DoS via Unknown kid

### 5.1. Continuous Refresh Flood Attacks

An attacker can send many JWTs with random kids. If every request triggers a JWKS fetch, the attacker can cause a request storm against the authorization server, exhaust connection pools, degrade latency for valid tokens, inflate outbound network traffic, or overload the JWKS dependency.

This is a form of resource exhaustion through key discovery.

### 5.2. Single-Flight Refresh

When multiple requests simultaneously detect a cache miss for an issuer, only one refresh should execute; remaining requests wait for its result or read the updated snapshot.

~~~text
Request A: unknown kid ----\
Request B: unknown kid -----+--> one JWKS refresh per issuer
Request C: unknown kid ----/             |
                                         v
                                  atomic cache update
                                         |
                       +-----------------+----------------+
                       v                 v                v
                  retry lookup      retry lookup     retry lookup
~~~

Single-flight must be scoped appropriately for the cache/issuer. An in-process mutex does not protect across multiple instances if each instance runs its own refresh coordinator.

### 5.3. Cooldowns and Rate Limits

Combine defenses:

- Refresh cooldown per issuer/JWKS endpoint.
- Rate limiting verification requests from untrusted sources.
- Backoff with jitter when the JWKS endpoint errors.
- Cap the number of refreshes within a time window.
- Short, bounded connect and read timeouts.
- Bound response size and maximum number of JWKs processed.
- Bound kid length and allowed characters.
- Monitor unknown kid counts and actual refresh rates.

Cooldowns should be keyed by issuer/key set rather than maintaining per-kid refresh schedules. If caching negative results per kid, bound cache capacity and retention so attackers cannot insert unbounded entries.

### 5.4. Negative Caching

After a successful refresh where kid still does not exist, the verifier may briefly cache the "key absent" result to avoid immediate repeated refreshes.

Negative caches require a short bounded TTL tied to the specific issuer and JWKS version, invalidation whenever JWKS changes, strict capacity/eviction limits, and no unbounded storage of arbitrary kid strings.

If the issuer newly publishes a key, stale negative cache entries must not prevent the verifier from seeing the key once JWKS updates.

### 5.5. Never Turn kid into a URL or Path

kid is a selector within a key set. Never concatenate it into URLs to fetch keys, file paths, unparameterized table names or queries, or unbounded/unnamespaced cache keys.

Interpolating header data into URLs enables SSRF; into paths enables path traversal; into unbounded cache keys enables memory exhaustion.

### 5.6. Bounding Fetches and Validating JWKS Responses

When fetching JWKS:

- Connect only to URIs from the trust configuration.
- Use TLS with certificate verification.
- Restrict redirects by policy; disallow redirects to untrusted hosts.
- Bound timeouts and response sizes.
- Parse JSON safely and reject malformed structures.
- Verify keys is an array and every JWK satisfies policy.
- Never replace a good cache with an empty, malformed, or ambiguous response.

A failed refresh must never discard a valid cached key set.

## 6. JWKS Caching and Endpoint Outage Handling

### 6.1. Why Cache?

Calling the JWKS endpoint on every request makes every verification network-dependent on the authorization server. Caching reduces latency, lowers issuer load, improves availability during brief JWKS disruptions, and dampens transient network blips.

However, caching introduces a delay between when the issuer updates its key set and when verifiers observe the change.

### 6.2. Caching by Issuer and JWKS URI

Caches must be namespaced by issuer/trust configuration. Never share key sets between two issuers merely because kid values collide.

A cache entry can track the verified issuer, trusted JWKS URI, validated JWK set, fetch and expiration timestamps, ETag/Last-Modified if conditional HTTP requests are supported, snapshot generation/version, and last refresh timestamp.

Never store raw JWTs in the JWKS cache.

### 6.3. Respect Cache Headers Within Policy Bounds

The JWKS endpoint may emit Cache-Control, max-age, ETag, or Last-Modified. Verifiers can leverage these headers for cache efficiency and conditional requests.

Local security policy should enforce a maximum TTL, reasonable minimum TTL, maximum stale duration during endpoint outages, backoff/retry policy, and 304 Not Modified handling.

Never let upstream response headers force the verifier to retain keys indefinitely.

### 6.4. JWKS Timeouts or Network Failures

Possible failures: DNS resolution failure, TCP/TLS handshake timeout, read timeout, connection reset, or network partition.

If the cache holds a matching key still within the policy-permitted stale window, the verifier may continue verifying with the cached key. If no matching key exists, verification is impossible and the request must be rejected without granting access.

### 6.5. JWKS Returning 5xx, 429, or Other HTTP Errors

| Outcome | Recommended Handling |
| --- | --- |
| 5xx | Keep last-known-good cache within policy bounds; apply backoff |
| 429 | Honor valid Retry-After; avoid retry storms |
| 401/403 | Check client/network config; never treat response as valid JWKS |
| 404 | Check issuer/JWKS URI and discovery config |
| Redirect | Follow only if permitted by policy and destination remains inside trust boundary |
| 200 with invalid JSON | Do not overwrite good cache; log data error and alert |
| 200 with empty/abnormal key set | Treat as dangerous change or misconfiguration per policy; do not blindly purge good keys |

Do not treat all 4xx/5xx codes identically. Observe status, endpoint, timestamp, and cache state.

### 6.6. Bounded Stale-if-Error

A last-known-good key set keeps the system running during brief JWKS outages. Yet overly stale keys pose risks if the issuer revoked a key due to compromise.

Policy must specify maximum stale key age, whether stale keys apply only to known keys or new kids, whether stale applies only when the endpoint errors while keys remain valid, emergency denylist/push invalidation support, and immediate disabling of stale-if-error upon key compromise.

Never use a stale cache to verify a kid that never existed in that cache. Never allow stale-if-error indefinitely.

## 7. Safe JWKS Updates

### 7.1. Never Update the Cache Partially

Suppose a new JWKS contains multiple keys. If the verifier mutates the cache one JWK at a time, concurrent requests may observe a half-old, half-new key set.

Safer workflow:

1. Download the entire response.
2. Parse and validate the full key set.
3. Check for duplicate kids, key types, algorithms, and policies.
4. Build a new immutable snapshot.
5. Atomically swap the cache pointer to the new snapshot.
6. In-flight requests use the consistent snapshot they acquired; new requests use the new snapshot.

If validation fails, retain the last-known-good snapshot and log the error.

### 7.2. Never Delete a Good Cache Before Obtaining a Valid New One

Dangerous sequence:

~~~text
delete old JWKS cache
fetch new JWKS
parse response
~~~

If fetching or parsing fails, the verifier loses the old key set that could still verify valid tokens.

Safer sequence:

~~~text
fetch new JWKS
validate complete response
build immutable snapshot
atomic replace old snapshot
~~~

### 7.3. Cache Generations

Snapshots can carry a generation/version number:

~~~text
JWKS snapshot generation 41:
  keys = [K1]

JWKS snapshot generation 42:
  keys = [K1, K2]

JWKS snapshot generation 43:
  keys = [K2]
~~~

Generations help logs and tests identify which snapshot a request used. This is internal metadata; it never replaces kid, signatures, or trust validation.

### 7.4. Multiple Instances and Distributed Caches

If each instance holds a local cache, rotations can propagate unevenly. One instance may see K2 while another still holds only K1.

Mitigations include bounded TTLs with refresh-on-unknown-kid, authenticated shared caches or internal key distribution, pub/sub invalidation on key set updates, generation tracking to observe propagation lag, and health checks/metrics for cache age.

Shared caches are also trust boundaries. Protect write access, integrity, issuer namespacing, and defend against cache poisoning.

## 8. Planned Key Rotation

### 8.1. Why Overlap Is Needed

When an issuer rotates signing keys, tokens issued with the old key may still be valid. Removing the old public key immediately when signing switches to the new key causes verifiers with stale caches to reject new tokens, while updated verifiers reject still-valid old tokens.

Therefore, planned rotations typically use an overlap window: JWKS publishes both old and new public keys while signing transitions to the new key.

### 8.2. Reference Rotation Sequence

~~~mermaid
sequenceDiagram
    participant I as Issuer
    participant J as JWKS
    participant V as Resource Servers
    I->>I: Generate K2
    I->>J: Publish public K2
    J-->>V: JWKS contains K1 and K2
    V->>V: Cache and confirm K2
    I->>I: Switch signer from K1 to K2
    I->>J: Retain K1 to verify old tokens
    Note over I,V: Wait until K1 tokens expire + clock skew + cache window
    I->>J: Remove public K1
    V->>V: Evict K1 from cache per policy
~~~

Sequence:

1. Generate the new key pair in an appropriate KMS/HSM.
2. Publish public key K2 in JWKS alongside K1.
3. Wait long enough for verifiers/CDNs/caches to observe K2.
4. Begin signing new tokens with K2 and the new kid.
5. Stop issuing new tokens with K1.
6. Retain K1 in JWKS until the last K1-signed token expires, plus clock skew and operational safety margin.
7. Remove K1 from JWKS once no valid tokens depend on it.

Wait times must account for cache TTL, propagation delay, CDNs, and low-traffic verifiers that refresh only on unknown kid.

### 8.3. Never Reuse a kid for Different Key Material

Never reuse an old kid for a new public key. If the same kid maps to changed key material, verifiers may retain cached keys without knowing to refresh, and logs/audits cannot distinguish the two keys.

Generate a fresh kid for every new key material. A kid should remain stable over the key's lifetime and unique within the issuer/key set per policy.

### 8.4. Both Keys Must Comply with Policy

During overlap, the verifier must still check each key for valid kty and public parameters, use/key_ops if present, alg and issuer allowlist, approved key size/curve, and unambiguous kid.

Overlap is never a reason to relax signature checks.

## 9. Key Changes While a Request Is In Flight

### 9.1. Race Scenario

A request may begin verification while a background refresh swaps the JWKS snapshot:

~~~text
Request A                  JWKS Cache                 Refresher
   |                           |                          |
   |-- read snapshot G41 ----->|                          |
   |                           |<-- fetch JWKS G42 -------|
   |                           |<-- validate G42 ---------|
   |                           |<-- atomic replace -------|
   |-- verify using G41 ------>|                          |
   |                           |                          |
Request B                     |                          |
   |-- read snapshot G42 ----->|                          |
   |-- verify using G42 ------>|                          |
~~~

Requests A and B may use different snapshots. That is not automatically a bug if G41 remains valid under rotation policy. What matters is that each request uses a consistent snapshot rather than reading half an old key set and half a new key set.

### 9.2. Immutable Snapshots Per Request

At the start of verification, a request should acquire a reference to the current JWKS snapshot. Snapshots are never mutated in place. When the cache swaps, in-flight requests continue seeing the complete old snapshot; subsequent requests see the new snapshot.

This prevents collections mutating mid-iteration, keys vanishing between lookup and verify, transient duplicate/missing keys from partial updates, and thread-ordering-dependent outcomes.

### 9.3. Unknown kid While a Refresh Is Active

If a request cannot find kid in G41 and another refresh is already fetching G42:

1. The request joins/waits on that same refresh operation within a reasonable timeout.
2. After refresh completes, read snapshot G42.
3. Look up kid again exactly once.
4. If one eligible key matches, proceed with verification.
5. If missing or refresh failed, reject according to verification status.

Never let each request launch its own fetch. Never loop refreshes if G42 still lacks the key.

### 9.4. Key Removed While a Request Is Verifying

During planned rotation, a request holding a snapshot containing K1 may finish verifying a K1 token after the new snapshot removed K1. This is acceptable when K1 is still within the overlap window and the token is unexpired.

During emergency revocation for key compromise, allowing in-flight requests on old snapshots to proceed may be unacceptable. That requires an emergency revocation mechanism checked at authorization decision time, such as a denylist by kid or key thumbprint, revocation generation/epoch, confirmed cache invalidation, introspection or online status for tokens requiring immediate control, or aborting uncommitted requests when the key is marked compromised.

Removing a key solely from the JWKS origin does not guarantee every verifier purged its cache.

### 9.5. Choosing the Decision Linearization Point

Systems must define which moment acts as the verification decision point: when the request acquires the snapshot, when the signature verifies, when authorization decides, or when the business operation commits.

For routine rotation, the snapshot at verification start suffices if overlap is sized properly. For emergency revocation, policy may require re-checking key status once more before sensitive operations commit.

Instantaneous revocation cannot be guaranteed using only a delayed distributed JWKS cache. If immediate revocation is required, use revocation state with matching consistency and propagation guarantees.

## 10. Emergency Key Rotation When a Private Key Is Compromised

### 10.1. Difference from Planned Rotation

Planned rotation retains the old key to verify valid older tokens. Emergency rotation due to compromise aims to invalidate the exposed key as fast as possible.

Never mechanically apply normal overlap windows to a compromised key. Tokens forged by an attacker using the exposed private key will pass signature checks.

### 10.2. Response Workflow

1. Immediately stop signing new tokens with the compromised key.
2. Generate replacement key pairs in a secure key management system.
3. Update JWKS to publish the new key and remove or mark the compromised key per incident policy.
4. Push invalidations to verifiers/caches/CDNs.
5. Update denylists/revocation state to reject the compromised kid or key thumbprint.
6. Assess tokens issued while the key may have been exposed.
7. Revoke sessions/refresh tokens or force re-authentication as needed.
8. Monitor verifiers still holding old caches and confirm emergency state adoption.

### 10.3. Why Deleting the Key from JWKS Is Not Enough

Verifiers may hold old JWKS in memory caches, read un-invalidated shared caches, lose connectivity to the JWKS origin and rely on stale-if-error, hit CDN/proxy caches, or refresh only on unknown kid and therefore never notice the old key vanished.

Thus emergency rotation needs a dedicated revocation channel or short enough TTL/cache policies to meet incident targets. Without revocation state, tokens signed with the compromised key may continue being accepted by verifiers with stale caches.

### 10.4. Never Use Stale-if-Error for Compromised Keys

Upon receiving a trusted signal that a key is compromised, the verifier must override stale-if-error for that key. Availability must never allow a known compromised key to remain trusted.

If revocation state is unreachable while immediate invalidation is required, policy must fail closed for the affected issuer/key.

## 11. Multiple Issuers and Risk of Selecting the Wrong JWKS

### 11.1. Never Use Global kid

Two distinct issuers may both use kid=key-1. Verifiers must namespace keys by issuer/trust domain:

~~~text
issuer A:
  kid key-1 -> public key A1

issuer B:
  kid key-1 -> public key B1
~~~

Never look up keys solely by kid in a global cache.

### 11.2. Never Trust Unverified Issuer Claims to Fetch Arbitrary Keys

In an unverified token, iss is also untrusted data. With multiple issuers, the verifier must map permitted issuers to pre-known trust configurations.

Never take an arbitrary iss from a token and construct a discovery URL to fetch metadata/JWKS. This turns the verifier into an SSRF proxy or causes it to download attacker-supplied keys.

### 11.3. Ignore Unconfigured jku/x5u

JWS headers may contain jku or x5u in some profiles. Never fetch these URLs automatically simply because a token includes them. Accept only key sources configured and trusted per the issuer contract.

If a profile explicitly uses token URLs, enforce strict allowlists and binding verification; never allow arbitrary tokens to choose network destinations.

## 12. Handling Invalid or Dangerous JWKS Responses

### 12.1. Malformed JSON

Test cases:

- Non-JSON body.
- Missing keys field.
- keys is not an array.
- JWK missing required key material.
- Wrong data types or unusual duplicate fields.
- Oversized response or excessive key count.
- Ambiguous duplicate kid.

Never overwrite a last-known-good cache with an invalid response.

### 12.2. Unsuitable JWK

Test kty incompatible with algorithm, use not equal to sig when policy requires signatures, key_ops disallowing verify, alg mismatching allowlist, RSA modulus too weak per policy, EC curve outside allowlist, JWK containing only private material, or disallowed private key fields published.

An invalid JWK must never become a candidate key solely because kid matches.

### 12.3. HTTP Responses and Redirects

Test redirects to other hosts, redirect loops, invalid TLS certificates, DNS resolving to disallowed internal IPs, unusual content types/encodings, overly long or invalid Cache-Control headers, and broken ETag/304 handling.

JWKS fetching is an outbound operation crossing a trust boundary. Enforce egress policies and restrict redirects to prevent SSRF.

### 12.4. Never Log Private Keys

If a JWKS response contains private key material, treat it as a severe incident. Do not log the full response into logs or tickets. Protect evidence, restrict access, identify the leak source, and rotate per incident policy.

## 13. Unknown kid Test Matrix

| ID | Condition | Expected Outcome |
| --- | --- | --- |
| UK-01 | kid in cache, valid key | Verify succeeds if other claims pass |
| UK-02 | kid missing from cache, new JWKS contains key | Refresh once, update cache, verify succeeds |
| UK-03 | kid missing after successful refresh | Reject token, no fallback |
| UK-04 | N concurrent requests with same unknown kid | One shared refresh operation within coordinator scope |
| UK-05 | N requests with many random kids | Refresh bounded by cooldown/rate limit |
| UK-06 | Overly long kid or unusual characters | Reject safely, no URL/path injection |
| UK-07 | Duplicate kid in JWKS | Reject ambiguous key set and keep good cache |
| UK-08 | Token missing kid in profile requiring kid | Reject |
| UK-09 | Token missing kid yet one compatible key exists and profile allows | Select uniquely per policy or reject if profile requires |
| UK-10 | kid exists yet wrong alg | Reject |
| UK-11 | kid exists yet incompatible kty/use/key_ops | Reject |
| UK-12 | kid exists on issuer B yet token is for issuer A | Never use issuer B's key |

## 14. JWKS Outage Test Matrix

| ID | Condition | Expected Outcome |
| --- | --- | --- |
| JW-01 | JWKS timeout, matching key cached within stale policy | May verify using last-known-good key |
| JW-02 | JWKS timeout, no matching cache | Fail closed; report dependency unavailable per API contract |
| JW-03 | JWKS returns 500, cache still valid | Do not delete cache; continue per policy |
| JW-04 | JWKS returns 429 | Honor valid Retry-After and back off |
| JW-05 | JWKS returns invalid JSON | Do not overwrite good cache; alert |
| JW-06 | JWKS returns unexpectedly empty keys array | Do not blindly purge good keys; handle per policy |
| JW-07 | JWKS returns valid key set yet lacks kid | Reject token after refresh |
| JW-08 | JWKS outage exceeds stale limit | Stop using stale keys indefinitely |
| JW-09 | JWKS outage and key marked compromised | Never use revoked stale key |
| JW-10 | Conditional request returns 304 | Retain current snapshot and update cache metadata properly |
| JW-11 | Redirect to disallowed host | Reject fetch |
| JW-12 | Invalid TLS certificate | Reject connection; never downgrade to HTTP |

## 15. Planned Rotation Test Matrix

| ID | Condition | Expected Outcome |
| --- | --- | --- |
| KR-01 | JWKS publishes K1 and K2 before issuer uses K2 | Verifier recognizes both keys |
| KR-02 | New token signed with K2 after K2 published | Verify succeeds |
| KR-03 | Older unexpired token signed with K1 during overlap | Verify succeeds |
| KR-04 | Expired K1 token | Reject even while K1 remains in JWKS |
| KR-05 | K1 removed after last K1 token expires plus skew | K2 tokens continue verifying; K1 tokens rejected |
| KR-06 | Verifier cache has not seen K2 yet when K2 token arrives | Controlled refresh, then verify if JWKS has K2 |
| KR-07 | Verifier cache already holds K2 when K2 token arrives | No per-request fetch needed |
| KR-08 | JWKS updates yet old kid reused for another key | Reject or alert per policy; never treat as normal rotation |
| KR-09 | Slow CDN/instance updates | Measure propagation; never accept invalidly signed tokens |
| KR-10 | Old key removed too early | Tests catch unplanned rejection of valid older tokens |

## 16. In-Flight Request Race Test Matrix

### 16.1. Snapshots and Atomic Updates

| ID | Condition | Expected Outcome |
| --- | --- | --- |
| RC-01 | Request A holds snapshot G1 while cache swaps to G2 | A uses G1 consistently; new requests use G2 |
| RC-02 | Refresh swaps key set while request performs lookup | Never observes half-old/half-new collection |
| RC-03 | N simultaneous unknown-kid requests | Single refresh via single-flight |
| RC-04 | Refresh fails while multiple requests wait | Grant no access; preserve last-known-good per policy |
| RC-05 | Refresh succeeds yet kid still absent | Waiting requests all reject after one re-lookup |
| RC-06 | Two refresh responses arrive out of order | Prevent stale response from overwriting newer snapshot |
| RC-07 | Two instances hold different generations | Drift observable; consistent policy decisions |

### 16.2. Emergency Revocation

| ID | Condition | Expected Outcome |
| --- | --- | --- |
| ER-01 | K1 marked compromised while cache still holds K1 | New requests rejected under K1 |
| ER-02 | Request verifying using snapshot with K1 | Apply defined revocation check before authorization/commit |
| ER-03 | JWKS origin deleted K1 yet instance holds stale cache | Revocation channel/denylist still rejects K1 |
| ER-04 | JWKS outage after K1 compromise | No stale-if-error for K1 |
| ER-05 | Valid K2 token after emergency rotation | Verify succeeds once K2 is trusted |
| ER-06 | Request uses kid K1 yet signed with another key | Reject; no arbitrary fallback |

## 17. Designing the Test Harness and Fault Injection

### 17.1. Mocking Issuer/JWKS in the Test Environment

The test harness should include a test issuer with key pairs K1, K2, and K3; a JWKS endpoint able to vary responses by scenario; capability to return 200, 304, 429, 500, timeouts, and malformed JSON; a token signer capable of selecting kid and allowed/disallowed algorithms; a verifier running with configurable cache TTL, cooldown, and stale policy; a mock clock or ability to mint tokens with varied iat/exp; and tooling to issue concurrent requests and pause individual steps.

Never use production private keys in tests. Key fixtures must be test keys and never released to production environments.

### 17.2. Controlling Timing and Ordering

To reproduce races deterministically:

1. Have request A read snapshot G1 and pause before verification.
2. Update JWKS from G1 to G2.
3. Let the refresher validate and atomically swap.
4. Resume request A.
5. Send request B after the update.
6. Compare generations and verification outcomes.

Tests should control ordering explicitly rather than relying on random sleeps. Use barriers, latches, or equivalent fault-injection hooks in the test harness.

### 17.3. Load Testing Unknown kid

Send many requests with distinct kids and measure JWKS call counts, requests waiting on refresh, verifier CPU/memory, latency of valid tokens during the flood, negative-cache entry counts, and refreshes throttled by cooldown/rate limits.

Passing requires that attackers cannot scale outbound JWKS requests linearly with forged tokens.

### 17.4. Testing Multiple Issuers

Configure two test issuers both using kid=shared-id yet holding different keys. Issuer A's token must verify only against A's JWKS; issuer B's token only against B's.

Test forged iss, jku, and x5u values to confirm the verifier never fetches metadata/JWKS from hosts outside trust configuration.

## 18. Observability and Logging on JWKS Errors

### 18.1. Recommended Metrics

- JWKS fetch count and latency per issuer.
- JWKS fetch errors categorized by DNS/TLS/timeout/HTTP/parse.
- Cache age and cache generation.
- Unknown kid count.
- Unknown kid refresh count.
- Refresh coalescing/single-flight count.
- Negative-cache hit count.
- Signature verification failures by reason category.
- Count of keys marked revoked/compromised.
- Propagation delay across issuer and verifier instances.

Never attach unbounded arbitrary kid strings directly as metric labels, as attackers can trigger cardinality explosion. Length-bounded kids may appear in security logs when needed, while metrics should use normalized status categories or issuers.

### 18.2. Safe Logging

You may log configured issuer, length-bounded kid, generation, cache age, refresh outcome, error category, correlation ID, and final decision.

Never log raw JWTs, Authorization headers, private key material, full responses containing sensitive data, or arbitrary URLs supplied by tokens.

Never return internal details to clients such as JWKS hostnames, network paths, key material, or stack traces. Use stable error codes and keep detailed diagnostics in server logs.

### 18.3. Operational Alerts

Alert on spikes in unknown kids, consecutive JWKS fetch failures, cache age exceeding thresholds, JWKS containing duplicate kids or malformed structure, compromised key markings, prolonged generation skew across instances, or verifiers serving stale keys past limits.

## 19. Decision-Driven Error Handling Workflow

### 19.1. Decision Table

| State | Matching Key in Cache? | Refresh | Decision |
| --- | --- | --- | --- |
| Known kid, cache within policy | Yes | Not needed | Verify with matching key |
| Known kid, cache stale yet endpoint failing | Yes | Attempted or failing | Use only if stale policy allows and key is not revoked |
| Unknown kid, refresh succeeds, key appears | Present after refresh | Once | Verify with new snapshot |
| Unknown kid, refresh succeeds, key absent | No | Succeeded | Reject token |
| Unknown kid, refresh fails, no key | No | Failed | Fail closed; dependency unavailable |
| Compromised key | Possibly in old cache | Possibly failing | Deny per revocation state; no stale fallback |
| Invalid JWKS response | Possibly good cache | Failed validation | Retain good cache; ignore new response |

### 19.2. Reference Pseudocode

~~~text
function verifyJwt(token, trustedIssuer):
    header = parseProtectedHeaderWithLimits(token)
    require header.alg in trustedIssuer.allowedAlgorithms

    issuerConfig = trustedIssuer.configuration
    require issuerConfig is explicitly trusted

    snapshot = jwksCache.getSnapshot(issuerConfig)
    key = selectUniqueCompatibleKey(snapshot, header.kid, header.alg)

    if key is not found:
        refreshResult = refreshCoordinator.refreshOnce(issuerConfig)

        if refreshResult is unavailable:
            key = selectUniqueCompatibleKey(
                jwksCache.lastKnownGood(issuerConfig),
                header.kid,
                header.alg
            )
            if key is not found or key is stale beyond policy:
                return TEMPORARY_UNAVAILABLE
        else:
            snapshot = jwksCache.getSnapshot(issuerConfig)
            key = selectUniqueCompatibleKey(snapshot, header.kid, header.alg)

    require key is unique and compatible
    require key is not revoked or compromised
    require verifySignature(token, key, header.alg)
    require validateIssuerAudienceTimeAndTokenProfile(token)

    return AUTHENTICATED
~~~

This pseudocode illustrates the flow rather than a complete verification library. TEMPORARY_UNAVAILABLE must never turn into allow. When refresh succeeds yet kid is absent, the outcome must be invalid token; when refresh fails with no usable key, it is a dependency error.

### 19.3. Notes on Key Revocation

Checking that a key is unrevoked must read a state source sufficiently authoritative for the revocation goal. Reading only a stale denylist cache can still miss emergency revocations.

For operations demanding immediate revocation, define a final check point prior to authorization or business commit. For less sensitive requests, bounded TTLs and propagation SLAs may be an acceptable policy.

## 20. Common Pitfalls and Mitigations

| Pitfall | Cause | Consequence | Mitigation |
| --- | --- | --- | --- |
| Picking first key on unknown kid | Arbitrary fallback | Wrong-key verification or accepting invalid tokens | Controlled refresh then reject if still unknown |
| Fetching JWKS on every unknown-kid request | Missing coalescing/cooldown | Request storm and DoS | Single-flight, cooldown, rate limit |
| Skipping signature on JWKS failure | Misplaced availability priority | Accepting unverified tokens | Fail closed |
| Clearing old cache on JWKS error | Non-atomic refresh | Unnecessary rejection of valid tokens | Keep last-known-good within policy bounds |
| Serving stale keys indefinitely | No stale limit | Trusting revoked keys | Max stale age and emergency invalidation |
| Dropping old key immediately on signer switch | No overlap | Valid older tokens rejected | Planned rotation with overlap |
| Retaining compromised key for compatibility | Confusing emergency with planned rotation | Attackers keep forging tokens | Emergency revoke, denylist, and cache purge |
| Updating JWKS partially | In-place cache mutation | Requests see inconsistent key sets | Immutable snapshots and atomic swap |
| Picking arbitrarily on duplicate kid | Missing uniqueness validation | Order-dependent results | Reject ambiguous key sets |
| Trusting token jku/x5u | Token dictates key source | SSRF/key substitution | Use trusted JWKS URIs only |
| Sharing cache across issuers | Missing cache namespacing | Cross-issuer key misuse | Namespace by issuer and trust config |
| Using kid to select alg | No algorithm pinning | Algorithm confusion | Independent alg allowlist |
| Not tracking generation | Poor cache observability | Hard to debug races | Log generation/cache age |
| Logging raw tokens/JWKS private material | Unredacted debugging | Credential/key leakage | Redact and protect evidence |

## 21. Pre-Release Testing Checklist

### 21.1. Key Selection

- [ ] kid treated as untrusted input.
- [ ] Issuer selected from trust configuration.
- [ ] JWKS cache namespaced by issuer.
- [ ] Key selection validates kid, kty, use, key_ops, alg, and key parameters.
- [ ] Ambiguous duplicate kids rejected.
- [ ] Missing kid handled per token profile.
- [ ] Algorithms pinned via allowlist.
- [ ] Arbitrary jku/x5u from tokens never fetched.

### 21.2. Unknown kid and DoS

- [ ] Unknown kid triggers at most a finite refresh count.
- [ ] Concurrent requests use single-flight.
- [ ] Cooldown/rate limit/backoff implemented.
- [ ] Negative cache has bounded TTL and capacity.
- [ ] kid length and format bounded.
- [ ] kid never concatenated into URLs or filesystem paths.
- [ ] Unknown kid after successful refresh rejected.

### 21.3. JWKS Failures and Caching

- [ ] Timeouts, DNS, TLS, 429, 5xx, and parse errors tested.
- [ ] Last-known-good never overwritten by error responses.
- [ ] Stale-if-error bounded.
- [ ] Compromised stale keys never used.
- [ ] Cache updates are atomic snapshots.
- [ ] Cache headers bounded by local policy.
- [ ] Multi-instance propagation monitored with metrics and alerts.

### 21.4. Rotation and Revocation

- [ ] New public key published before signing with new key begins.
- [ ] Old key retained during overlap until old tokens expire plus skew/margin.
- [ ] New kid never reuses an old key's ID.
- [ ] Emergency rotation has a dedicated invalidation/denylist path.
- [ ] In-flight requests have explicit semantics on key revocation.
- [ ] Tests cover stale caches and JWKS outages during compromise.

## 22. Self-Check Questions

1. What is the role of kid, and why is it not authentication proof?
2. Why must verifiers never fetch JWKS from arbitrary jku or x5u headers?
3. What must happen if kid still does not exist after a successful JWKS refresh?
4. Distinguish unknown kid after a successful refresh from an unavailable JWKS endpoint.
5. Why must a verifier fail closed when no matching key is available?
6. Which type of DoS do single-flight and cooldowns defend against?
7. Why must negative caches enforce capacity and TTL bounds?
8. During a JWKS endpoint outage, when can a last-known-good cache be used?
9. Why must stale-if-error never be allowed indefinitely?
10. Why does planned rotation require overlap between old and new keys?
11. When can an old public key be safely removed from JWKS?
12. How do immutable snapshots handle in-flight requests?
13. Why is deleting a key from the JWKS origin insufficient for emergency revocation?
14. What should be tested when multiple instances hold different JWKS generations?

## 23. Standards and References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), protected headers, kid, and signature verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), JWK, JWKS, and key attributes.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), JWT structure and registered claims.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638), key identification via thumbprint.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414), metadata and jwks_uri.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), algorithm verification, issuer/audience checks, and secure verification practices.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068), JWT access token profile.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111), HTTP caching semantics and validation.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html), API protection and bearer credential handling.
