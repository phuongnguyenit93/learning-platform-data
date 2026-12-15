# Handling Key Source Disconnection and Avoiding Accepting Tokens Without Sufficient Evidence

## 1. Why Is Key Source Disconnection a Security Scenario?

JWTs may be verified using keys from local configuration, a keystore, an HSM/KMS, or a remote key source such as a JSON Web Key Set (JWKS). Under the JWKS model, verifiers typically contact the issuer's endpoint to fetch new public keys, update rotated keys, or confirm a key remains published.

A key source may become temporarily unreachable due to:

- DNS, routing, proxy, or network connectivity failures.
- JWKS endpoint timeouts, server errors, or overload.
- TLS handshake failures or invalid server certificates.
- Unavailability of the key management system, HSM, or KMS.
- Malformed JWKS responses, oversized payloads, or policy violations.
- Issuer key rotation or distribution configuration changes.

This is both an availability issue and an authentication issue. When keys cannot be retrieved, the system may lack sufficient evidence to verify signatures or decrypt tokens. Skipping verification to keep the service running turns an availability outage into an authentication bypass vulnerability.

Principle:

> When a key source is unavailable, continue only if a previously trusted key exists and policy permits its use within the current timeframe. Whenever cryptographic evidence is insufficient, reject the token or halt the operation.

This lesson focuses on general JWT/JOSE security, independent of Java, Spring Security, or deployment platform.

## 2. Distinguishing Availability Failures from Trust Failures

Not every key-fetch error can be handled with the same fallback mechanism. Distinguish transient infrastructure outages from signals that the data source or configuration is no longer trustworthy.

| Situation | Classification | Handling |
| --- | --- | --- |
| Connection timeout to configured JWKS endpoint | Likely transient availability failure | May use validated cache if within policy freshness/grace limits |
| Temporary DNS resolution failure for configured host | Likely availability failure | Apply bounded retries; use trusted cache strictly within permitted window |
| JWKS endpoint returns HTTP 5xx | Usually transient service error | Use validated cache if policy permits; log error |
| JWKS endpoint returns 401/403 | Configuration or authorization error | Do not blindly treat as routine outage; check config/credentials and apply strict policy |
| JWKS endpoint returns 404 | URI may be wrong or resource removed | Never auto-switch to another source; reject if no permitted cached key exists |
| Expired TLS certificate, hostname mismatch, or invalid chain | Source authentication failure | Never disable TLS checks; reject the new fetch and alert |
| Redirect to an unpermitted host | Source policy violation | Reject; never follow redirects outside allowlist |
| Malformed JWKS JSON or invalid key parameters | Source data violates policy | Do not load into cache; do not use new keys from response |
| Key mismatches `alg`/`kty`/`use`/`key_ops` | Key policy failure | Reject token; never probe other keys or algorithms |
| KMS/HSM unable to execute cryptographic operation | Key source or crypto service unavailable | Halt operations requiring that key; never skip verification |

A TLS error or invalid response must never be masked by silently trusting stale cached data indefinitely. Where a last-known-good (LKG) mechanism exists, strictly bound eligible cases and maximum duration.

## 3. JWKS Caching and Previously Validated Keys

Caching helps a system keep verifying tokens through short outages, provided the cache holds keys fetched from a trusted source, fully validated, and still permitted by policy.

A JWKS snapshot should enter the cache only after confirming:

1. The response came from the configured JWKS URI for the right issuer.
2. Transport and server identity were verified per TLS policy.
3. The response stayed within size, timeout, and key-count limits.
4. JSON parsed strictly and the JWK Set structure is valid.
5. Each key passed validation for parameters, key type, algorithm, purpose, and operations.
6. The key set complies with issuer/profile policy.

Never overwrite a healthy cache with a partial response, malformed response, or response from an unverified source. Swap snapshots atomically: either accept the full new snapshot or keep the prior snapshot per policy.

### Metadata to Store Alongside the Cache

| Metadata | Purpose |
| --- | --- |
| Configured issuer and JWKS URI | Preserves trust source boundaries |
| Successful fetch timestamp | Computes cache age and freshness |
| Expiration / freshness deadline | Determines when refresh or rejection is needed |
| Last refresh attempt and last error | Tracks outages and paces retries |
| `ETag`/`Last-Modified` if supported | Enables conditional requests |
| Validated `kid` list and key metadata | Contextual key lookup |
| Snapshot version or fingerprint | Detects changes and aids forensics |
| Revocation status / local denylist notes | Blocks continued use of disabled keys |

Cache keys must bind to issuer, JWKS source, and usage context. Never cache keys globally by `kid` string alone, since multiple issuers may use the same `kid`.

## 4. Fresh Caches, Stale Caches, and Limits on Old Keys

During a JWKS endpoint outage, using the cache depends on cache age and application policy.

### Fresh Cache

If the key came from a trusted source, the cache remains within its configured freshness window, and no revocation/disable signal exists, the system can continue verifying signatures with the cached key. A failed JWKS fetch does not invalidate a previously authenticated public key.

Conditions:

- The token's `kid` matches exactly one key in the snapshot.
- The algorithm is in the allowlist and matches key constraints.
- The key remains permitted by policy.
- Signature verification succeeds.
- Claims still pass issuer, audience, expiration, and profile checks.

### Stale Cache Within Grace Period

A system may define a brief grace period to use a last-known-good JWKS during transient availability errors. This is a **risk-based policy decision**, not an open license to use stale caches forever.

When permitting stale fallback:

1. Use only a previously fully validated snapshot.
2. Enforce an absolute maximum stale age.
3. Trigger solely for policy-enumerated availability errors such as timeouts or 5xx.
4. Never use stale fallback to bypass TLS verification errors, wrong-host sources, forged responses, or changed trust configs.
5. Never accept keys flagged by a revocation/denylist directive or emergency disablement.
6. Emit alerts and continue bounded scheduled refresh attempts.
7. Once past the grace period, reject tokens relying on that key source until trusted evidence is restored.

### Cache Exceeding Limits

If an old snapshot exceeds maximum stale age, the system lacks sufficient grounds to assert the key remains valid. Reject verifications relying on that snapshot. Never extend freshness every time a refresh fails; doing so lets stale caches survive indefinitely across prolonged outages.

### Decision Matrix

| Key Source State | Key in Cache? | Behavior |
| --- | --- | --- |
| JWKS fetched and validated | Yes, valid key | Use new snapshot after full validation |
| JWKS temporarily unreachable | Yes, cache fresh | May verify using cached key |
| JWKS temporarily unreachable | Yes, cache stale within policy grace period | May continue conditionally with alerts and time limits |
| JWKS temporarily unreachable | Yes, cache past maximum stale age | Reject |
| JWKS temporarily unreachable | No matching key | Reject |
| JWKS returns invalid data | LKG cached | Ignore bad response; use LKG only if error policy and freshness permit |
| TLS/source validation fails | LKG cached | Never bypass source authentication; use cache only if policy explicitly covers this scenario, else reject |
| Key revoked / emergency disabled | Old cache exists | Reject that key and invalidate related caches |

No single freshness/grace duration fits all systems. High-privilege tokens, sensitive data, or environments demanding rapid revocation require shorter limits or zero stale fallback. Systems allowing stale caches must document the trade-off: higher availability at the expense of slower awareness of keys removed from JWKS.

## 5. What Happens on an Unknown `kid`?

This case demands the strictest handling when the JWKS source is unavailable.

Suppose a token carries header:

~~~json
{
  "alg": "PS256",
  "kid": "issuer-signing-key-new"
}
~~~

Yet the current cache lacks `issuer-signing-key-new`. Either the issuer just rotated keys and signed with the new key, or an attacker crafted a token with a random `kid`.

Safe workflow:

1. Search for `kid` in the cached snapshot for the exact issuer/profile.
2. If absent, attempt a single bounded refresh to the configured JWKS URI, coalescing concurrent requests.
3. If the refresh succeeds, validate the full JWKS, then search for the key again.
4. If `kid` remains missing or refresh fails, reject the token.
5. Never try unrelated keys, never use keys from another issuer, and never skip signature verification.

**Never use a stale cache to verify a `kid` that was never previously trusted.** Old caches can support only keys present in a prior validated snapshot; they provide zero evidence for a new key.

### Why Never Try Arbitrary Keys?

Trying every key in the cache or keystore:

- Increases CPU cost linearly with key count and enables DoS.
- Risks picking a key from another issuer/tenant or purpose.
- Blurs the boundary between authorized keys and keys that verify by coincidence.
- Produces inconsistent behavior across implementations.

Trial across a candidate set is acceptable only if explicitly defined by protocol, tightly bounded, and every candidate belongs to the exact issuer, algorithm, and purpose. Under standard JWKS models, selecting one exact key by `kid` and policy is far clearer.

## 6. Never Bypass Verification on Key Source Failures

When JWKS or KMS is unreachable, all of the following workarounds are unsafe:

- Decoding the payload and trusting claims because the public key could not be fetched.
- Accepting empty signatures or switching to `alg=none`.
- Skipping signature checks while still establishing an authenticated principal.
- Switching algorithms or falling back to a default key unbound to the issuer.
- Extracting keys from token-supplied `jwk`, `jku`, or `x5u` without a trust anchor.
- Using another issuer's key merely because `kid` or algorithm matches.
- Treating a connection error as proof a token is valid.

Disconnection means only that fresh key data could not be retrieved. It never relaxes cryptographic verification requirements. Without a valid, trusted key, the outcome must be **unverified**, never **verified**.

## 7. Key Rotation During an Outage

Rollovers must be engineered so verifiers can fetch the new key before the issuer signs with it.

Normal workflow:

1. Issuer publishes the new public key in the JWKS.
2. Verifier fetches and validates the new JWKS; cached snapshot holds both old and new keys.
3. Issuer begins signing tokens with the new key and new `kid`.
4. Verifier uses the new key to verify tokens while keeping the old key for unexpired old tokens.
5. After transition, issuer removes the old key; verifier updates cache on successful refresh.

If a JWKS endpoint outage hits right as the issuer switches to the new key:

- Tokens using the new key with an unknown `kid` must be rejected until the key can be fetched from the trusted source.
- Tokens using the old key can still verify from cache if fresh or within policy grace limits.
- Never synthesize or infer the new public key from the token.
- Issuers should design rollovers to avoid requiring all consumers to refresh at the exact cutover moment; pre-publish keys and maintain overlap windows.

~~~mermaid
flowchart TD
    A["Issuer publishes key-new in JWKS"] --> B["Verifier refreshes and validates snapshot"]
    B --> C["Issuer begins signing with kid-new"]
    C --> D{"JWKS endpoint available?"}
    D -- Yes --> E["Verifier fetches new snapshot and selects key-new"]
    D -- No --> F{"kid-new already in trusted cache?"}
    F -- Yes --> G["Verify with key-new per freshness policy"]
    F -- No --> H["Reject token; wait for key source recovery"]
    E --> I["Verify signature and claims"]
    G --> I
~~~

Rollovers must not rely on keeping old keys indefinitely. Old keys may be revoked or compromised; overlap duration must align with token lifetimes, clock skew, and system revocation SLAs.

## 8. Key Revocation and Emergency Scenarios

Removing a JWK from a JWKS signals that a key is no longer in use, yet consumers learn of the change only upon receiving a fresh snapshot. During a JWKS endpoint outage, stale caches may continue holding the removed key.

Systems must therefore distinguish:

- **Normal rollover:** keeping the old key during overlap to verify old tokens.
- **Retirement:** key no longer issues new tokens, though still potentially needed to verify unexpired ones.
- **Emergency revocation/compromise:** key is no longer trusted and must be invalidated immediately via emergency coordination channels.

For a compromised key:

1. Push the `kid` or key fingerprint into a denylist/trust policy updated over a trusted admin channel.
2. Delete or invalidate related cache entries.
3. Reject every token requiring the disabled key, even tokens with mathematically valid signatures.
4. Rotate keys and update JWKS through an authenticated channel.
5. Assess issued tokens and revoke sessions/tokens per policy.
6. Track consumers that have not received the update and restrict acceptance of stale caches.

You cannot rely on an unreachable JWKS endpoint to learn that a key was just revoked. Systems needing rapid revocation require an independent emergency status channel or very short freshness windows. Without that, recognize that stale fallback widens the exposure window.

## 9. Handling Outages Across Different Key Source Types

### Remote JWKS Serving Public Keys for JWS Verification

- Authenticated public key caches may continue serving within freshness/grace bounds.
- A new `kid` absent from cache must be rejected if a fresh JWKS cannot be retrieved.
- Never skip signatures or accept token-supplied keys.

### KMS/HSM Holding Private Keys for Signing

If an issuer relies on KMS/HSM to sign tokens and the service is unavailable:

- Halt issuing tokens requiring that key until signing succeeds.
- Never issue Unsecured JWTs or fall back to weaker default keys.
- Never export private keys to local files or temp memory merely to ride out an outage.
- If a backup signing key exists, use it only if previously provisioned, its public key is distributed, and recipients already trust it.

### KMS/HSM Holding Private Keys for JWE Decryption

If a recipient cannot access the required private key:

- JWE decryption/authentication cannot complete; reject the operation.
- Never attempt decryption using public keys or another recipient's key without explicit recipient rules.
- Never return partial plaintext before the authentication tag is verified.
- A governed HSM replica/failover may be used if policy permits and it preserves equivalent key protection.

### HMAC Keys or Symmetric Secrets

For HS256/HS384/HS512, verifiers require the shared secret. When secrets come from a secrets manager:

- Use only a protected cached secret within its policy-permitted window.
- Never write secrets to logs, temp files, or unencrypted caches.
- Never substitute an empty value, default value, or another secret when the source fails.
- Never accept tokens merely because the secrets manager is unreachable.

## 10. Secure Caching and Refresh Architecture

Good operational design decouples key source refreshes from the request path where possible:

- Background refreshes prior to cache expiry, with jitter so consumers do not refresh in lockstep.
- Request paths query the validated snapshot without blocking indefinitely on network I/O.
- On unknown `kid`, perform a single bounded, single-flight refresh per issuer.
- Use exponential backoff with jitter for availability errors; never retry per request.
- Protect JWKS endpoints and consumers with circuit breakers; circuit breakers control network connectivity only and never alter token verification outcomes.
- Keep the last-known-good snapshot immutable and swap atomically upon validating a new snapshot.
- Partition caches by issuer/tenant/profile and key usage.
- Support denylists or cache invalidation for emergency key revocation.

### Pseudocode for Handling JWKS Outages

~~~text
function getTrustedKey(issuerPolicy, kid, algorithm):
    snapshot = cache.get(issuerPolicy.cacheIdentity)

    if snapshot.containsUsableKey(kid, algorithm):
        if snapshot.isFresh():
            return snapshot.getUniqueKey(kid, algorithm)

        if snapshot.isWithinMaximumStaleAge()
           and issuerPolicy.allowsStaleOnTransientOutage
           and not issuerPolicy.isKeyRevoked(kid):
            refreshResult = refreshConfiguredJwksWithSingleFlightAndTimeout()
            if refreshResult.isValid:
                return refreshResult.getUniqueKeyOrReject(kid, algorithm)
            if refreshResult.isTransientAvailabilityFailure:
                emitStaleCacheWarning(issuerPolicy, kid)
                return snapshot.getUniqueKey(kid, algorithm)
            reject("JWKS source or response failed security validation")

    else:
        refreshResult = refreshConfiguredJwksWithSingleFlightAndTimeout()
        if refreshResult.isValid:
            return refreshResult.getUniqueKeyOrReject(kid, algorithm)
        reject("No trusted key available for this kid")

    reject("Trusted key unavailable or stale beyond policy")
~~~

This pseudocode illustrates principles only. In real implementations, if a stale cache refreshes successfully yet the key was removed from the updated JWKS, enforce rollover/retirement/revocation policy rather than retaining old keys indefinitely. If a key triggers a revocation or denylist signal, reject even while the cache remains fresh.

## 11. Observability, Alerting, and Operations

Treat key source outages as both operational and security events. Record:

- Issuer and JWKS URI by configured identifier (never log tokens).
- Last successful refresh timestamp.
- Cache snapshot age and time remaining until maximum stale age.
- Counts of timeouts, DNS errors, TLS errors, HTTP statuses, and parse/validation failures.
- Tokens rejected due to unknown `kid` or missing matching key.
- Stale-cache usage counts and actual staleness durations.
- Circuit breaker open/close transitions.
- Key rotation, retirement, and emergency revocation events.

Never log raw JWTs, private keys, HMAC secrets, or full payloads. When tracing tokens, log only safe fingerprints/IDs per policy and redact sensitive identifiers.

Alert thresholds should watch for:

- No successful refresh within a defined interval.
- Cache approaching maximum stale age.
- Abnormal spikes in unknown `kid` rate.
- Sharp unexpected changes in JWKS key count or metadata.
- TLS validation failures or unscheduled JWKS source changes.
- Consumers still presenting requests for a revoked key.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Skipping verification on JWKS endpoint failures | Forged tokens may be accepted | Reject whenever trusted keys are unavailable |
| Using stale caches indefinitely | Revoked keys continue to be accepted | Bound freshness and maximum stale age |
| Resetting TTL whenever a refresh fails | Unbounded stale cache lifetime | Anchor age to last successful fetch; never reset cache age |
| Using stale caches for unseen `kid` values | Zero evidence for the new key | Unknown `kid` requires bounded refresh, then rejection if absent |
| Accepting JWKS responses with bad TLS or wrong source | Rogue key sources can poison caches | Never disable TLS or source validation |
| Overwriting LKG with partial/malformed responses | Destroys healthy snapshot or injects bad keys | Validate completely, then swap atomically |
| Probing every key across every issuer | Breaks trust boundaries and enables DoS | Partition caches; select strictly by issuer/`kid`/`alg` |
| Retrying per request | Creates request storms against JWKS endpoints | Backoff, jitter, single-flight, and circuit breakers |
| Using unprovisioned backup keys | Expands trust uncontrollably | Use only pre-provisioned backup keys trusted by consumers |
| Ignoring revocation because cache is fresh | Compromised keys stay active | Maintain emergency denylist/invalidation channels |
| Extending token lifetimes to mask outages | Extends credential exposure windows | Keep `exp` and token lifetime policies unchanged |
| Issuing unsigned JWTs when KMS signing fails | Loses integrity and origin authentication | Halt issuance or fail over to governed backup keys |
| Using another recipient's key to decrypt JWE | Mixes recipients or cross-tenant data | Select exact recipient/key per policy; reject if unavailable |

## 13. Outage and Fail-Closed Test Suite

Suppose an API verifies JWS access tokens from an issuer using PS256 and a configured JWKS URI. Policy allows last-known-good cache up to 10 minutes solely for transient timeout/5xx failures. These numbers are test illustrations, not universal recommendations.

| Case | Expected Outcome |
| --- | --- |
| JWKS healthy, valid new key, valid signature and claims | **Accept** |
| JWKS times out, `kid` present in fresh cache | **Accept** if signature/claims valid |
| JWKS returns 5xx, `kid` in LKG cache stale by 3 minutes (within policy) | May **accept** within grace window while alerting |
| JWKS times out, LKG cache stale by 11 minutes (exceeds 10-minute cap) | **Reject** |
| JWKS times out, `kid` never cached | **Reject** after bounded refresh |
| JWKS times out, token supplies `kid` from another issuer | **Reject** |
| JWKS times out, token has empty signature or `alg=none` | **Reject** |
| JWKS TLS hostname mismatch | **Reject** fetch; never disable TLS validation |
| JWKS returns malformed JSON | Ignore response; use LKG only if policy conditions hold, else **reject** |
| New JWKS valid yet omits old key | Apply retirement/revocation policy; never retain old key forever |
| Key is on emergency denylist even with fresh cache | **Reject** |
| Concurrent JWKS refreshes from multiple unknown-`kid` requests | Single refresh via single-flight; others wait within limits or reject |
| KMS unavailable during JWT signing | Do not issue token; never fall back to `none` |
| KMS/HSM unavailable during JWE decryption | **Reject** operation; never return partial plaintext |
| HMAC secrets manager fails, secret cache past limit | **Reject**; never fall back to default secrets |
| Circuit breaker open while fresh matching key is cached | Local verification can continue per policy; circuit breaker does not invalidate cached keys |

Tests must confirm rejections create no authenticated context, grant zero privileges, and halt business processing. For stale fallback, verify exact fetch timestamps, cache age, error types, and revocation status.

## 14. Key Takeaways

- Key source disconnection is an availability failure, not proof a token is valid.
- Verification can continue with cached trusted keys only when fresh or within policy bounds.
- Stale fallback must strictly bound duration, error classes, and issuer/key scope; never extend cache life upon failed refreshes.
- Previously untrusted `kid` values require refreshing from the configured source; reject if no key is found.
- Never skip signatures, fall back to `alg=none`, borrow keys from another issuer, or pull arbitrary keys from tokens.
- A new JWKS replaces last-known-good only after TLS, structure, keys, and policy validate cleanly.
- Emergency revocation channels are needed to invalidate caches upon compromise; stale caches delay noticing removed keys.
- For KMS/HSM or secrets managers, if cryptographic operations cannot run with an authorized key, halt the operation; never substitute default secrets or emit unprotected tokens.
- After signature verification succeeds, continue enforcing issuer, audience, expiration, token type, and profile permissions.

### Reference Standards

- [RFC 7517 — JSON Web Key (JWK), Section 5](https://www.rfc-editor.org/rfc/rfc7517): JWK Set structure and key-set distribution.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS signature verification and key-related header parameters.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE key handling, recipients, and content authentication.
- [RFC 8725 — JSON Web Token Best Current Practices, Section 3.1](https://www.rfc-editor.org/rfc/rfc8725): algorithm verification requirements and application policy binding.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP error handling, status codes, and request semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, validation, and cached response usage.
