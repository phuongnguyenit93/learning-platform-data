# JWKS Caching and Signing Key Rotation

In OAuth 2.0 and OpenID Connect (OIDC), the Authorization Server (AS) typically signs JWTs with a private key and publishes the corresponding public key via a JSON Web Key Set (JWKS). The Resource Server (RS) retrieves the JWKS to verify access token signatures; OIDC clients can also use JWKS to verify ID tokens. Because keys are needed on the path of many requests, fetching JWKS on every request wastes resources and creates unnecessary network dependencies. Conversely, caching too long or rotating keys at the wrong time can cause valid tokens to be rejected or tokens signed with a compromised key to remain accepted.

A proper design must balance three requirements: verifying tokens using keys belonging to the right issuer, updating keys quickly enough when the AS rotates or revokes keys, and maintaining operations when the JWKS endpoint is temporarily unreachable. The JWKS cache must have bounded lifetimes and controlled refresh mechanisms; the rotation process must give the RS time to receive new keys before the AS starts signing with them.

## 1. JWKS and the Relationship Between Signing Keys and JWTs

JWTs are typically signed with the AS's private key. The AS keeps the private key in a key protection system and publishes the corresponding public key in JWKS. The RS uses the public key to verify the signature; the RS neither needs nor should receive the private key.

JWKS is a JSON object containing a keys array. Each element is a JSON Web Key (JWK), typically having attributes such as:

| Attribute | Meaning |
|---|---|
| kty | Key type, e.g., RSA or EC. |
| kid | Key ID to select the key matching the JWT header. |
| use | Key purpose, usually sig for signing/verification. |
| key_ops | Permitted operations, if published. |
| alg | Algorithm bound to the key, if present. |
| n, e | Public components of an RSA key. |
| crv, x, y | Curve and public coordinates of an EC key. |

Shortened JWKS example:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-2026-01",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

The JWT header may contain kid to indicate the signing key:

~~~json
{
  "alg": "RS256",
  "kid": "signing-2026-01",
  "typ": "at+jwt"
}
~~~

The RS uses kid to look up the matching JWK in the JWKS fetched from the trusted issuer. kid is only a key selection label, not proof of a trusted key. The RS must still verify the signature, algorithm, issuer, audience, expiration, and claims per the applicable access token or ID token profile.

## 2. Fetching JWKS from a Trusted Issuer

In OIDC, clients typically discover provider configuration via OpenID Provider Configuration. For OAuth resource servers, the AS may publish Authorization Server metadata. Trusted metadata specifies issuer and jwks_uri; the RS must obtain these values from verified configuration/metadata, over HTTPS, and in accordance with established trust policies.

Do not take a key URL from an unverified JWT and fetch it directly. Some JWT headers may contain jku or x5u; if the RS arbitrarily fetches a token-specified URL, attackers can redirect the RS to keys they control, or cause SSRF and access internal networks. The JWKS source must be bound to a trusted issuer, never decided by an unverified token.

The initialization flow should:

1. Identify the trusted issuer from application configuration or verified discovery metadata.
2. Check that issuer in the metadata matches the expected issuer exactly.
3. Retrieve jwks_uri from that metadata and only permit scheme/host per policy.
4. Call the endpoint over HTTPS, verify the TLS certificate, and restrict redirects.
5. Parse the JWKS, accepting only key types and algorithms matching the token profile.
6. Cache by issuer and jwks_uri; do not mix keys from different issuers.

If the system supports multiple issuers or multiple tenants, each issuer needs a separate cache namespace. Never look up kid globally and use a key found from another issuer.

## 3. Why Cache JWKS?

An API can receive hundreds or thousands of requests per second. Fetching JWKS on every request places heavy load on the AS, increases latency, depends on the network, and causes outages when the key endpoint has issues.

Caching JWKS provides:

- Reduced network calls and lower token verification latency.
- Reduced load on the AS and JWKS endpoint.
- Ability for the RS to continue verifying tokens using known keys for a period when the endpoint is temporarily unavailable.
- Opportunity to control refreshes, preventing multiple concurrent requests from fetching the same JWKS simultaneously.

However, caching introduces key update delay. If the AS replaces keys or removes old ones, an unrefreshed RS may still hold the old key set. Therefore, TTLs and refresh rules must align with rotation frequency, token lifetime, and key compromise response requirements.

## 4. How Should the JWKS Cache Operate?

The RS should cache the entire JWKS or parsed key set per issuer rather than reloading per token. The cache needs to store the fetch timestamp, validity duration, ETag/Last-Modified if supported by the endpoint, and refresh state.

A cache policy may include:

| Component | Recommended Behavior |
|---|---|
| TTL | Respect endpoint Cache-Control/max-age within local policy bounds. |
| Conditional request | Use ETag/If-None-Match or Last-Modified to reduce data transfer when JWKS has not changed. |
| Periodic refresh | Refresh when the cache nears expiration or expires per policy. |
| Unknown kid | Attempt a controlled refresh since the AS may have just published a new key. |
| Single-flight | Coalesce multiple concurrent refresh requests into a single fetch. |
| Negative cache | Briefly record non-existent kids to avoid forced continuous refreshes. |
| Stale policy | Explicitly specify whether stale cache can continue being used on endpoint error and for how long at most. |
| Size limits | Bound the number of JWKs, response size, and fetch/parse duration. |

Do not set an infinite TTL. Do not automatically refresh on every request when an unknown kid appears, as an attacker can send many forged JWTs with random kids to generate a burst of requests to the JWKS endpoint.

### Per-Issuer Caching

The cache key must be bound to the verified issuer, for example:

~~~text
cache_key = (issuer, jwks_uri)
~~~

If two tenants use different issuers that happen to share the same kid, do not share the JWK. kid is not globally unique; it is only meaningful within its corresponding issuer's key set.

### Cache-Control and Conditional Requests

A JWKS endpoint may return HTTP headers such as:

~~~http
Cache-Control: public, max-age=3600
ETag: "jwks-v42"
~~~

When the cache nears expiration, the RS can send:

~~~http
GET /.well-known/jwks.json HTTP/1.1
If-None-Match: "jwks-v42"
~~~

If the content has not changed, the endpoint can return 304 Not Modified; the RS extends the cache duration per response headers. If the content has changed, the endpoint returns the new JWKS and a new ETag. The RS must respect cache headers while still being able to enforce stricter local bounds for security requirements.

## 5. Handling Tokens with Unknown Kid

When a JWT arrives with a kid absent from the cache, two common possibilities exist:

- The AS recently published a new key and the RS has not refreshed yet.
- A forged token uses an arbitrary kid to force the RS to fetch JWKS or try to make the RS accept an untrusted key.

The RS should process this in order:

1. Check that the token's issuer is in the trusted list and route to the right issuer's JWKS cache.
2. Look up the JWK by kid in the current cache.
3. If not found, request a single JWKS refresh using single-flight and rate limiting.
4. After refresh, look up kid again.
5. If there is still no matching key, reject the token.
6. If a key exists, verify key type, use, key_ops, and alg per policy before verifying the signature.

Do not pick a "similar" key, use the first key in the JWKS, or skip signature verification simply because kid does not exist. Do not accept tokens merely because the JWKS endpoint is erroring.

### Preventing Refresh Storms and DoS

If every unknown kid triggered a JWKS request, an attacker could send many forged tokens with different kid values to overload the RS or AS. Required protections:

- Single-flight so multiple requests for the same issuer trigger only one in-flight refresh.
- Refresh rate limiting per issuer and time window.
- Short negative caching for missing kids after a successful refresh.
- Limits on the number of refreshes triggered by unknown kids.
- Timeouts, response size limits, and JWK count limits.
- Monitoring unknown kid rates, refresh failures, and invalid signatures.

The negative cache must have a short lifetime so newly published keys are not rejected for too long. When a refresh succeeds and the JWKS version changes, clear or refresh old unknown-kid results.

## 6. When the JWKS Endpoint Is Temporarily Unavailable

No single stale-cache policy fits all systems. The decision depends on API sensitivity, token lifetime, issuer control, and availability requirements.

A common approach:

- If kid is already in the cache and still permitted under the stale policy, the RS may continue verifying with the known key for a bounded duration.
- If kid has never been seen and a new JWKS cannot be fetched, the RS cannot verify the signature with a trusted key; reject the token.
- If the cache exceeds the maximum stale limit, the RS stops using old keys and rejects tokens until keys can be updated.
- If there are signals of key compromise, do not keep using stale keys merely to preserve availability; prioritize revoking and blocking that key.

Never turn "JWKS endpoint error" into a reason to skip signature verification. Old caches may be used under a bounded policy, but unknown keys or unverifiable tokens must not be accepted.

## 7. Scheduled Signing Key Rotation

The AS must rotate keys to limit how long a private key is used, meet cryptographic policies, and support algorithm or infrastructure changes. A normal rotation process includes an overlap period between the old and new keys.

### Planned Rotation Workflow

1. **Generate new key:** generate a key pair in a secure key management system; the private key resides only where the AS is authorized to sign.
2. **Publish new public key:** add the new JWK to JWKS with a new kid before starting to sign tokens with that key.
3. **Wait for propagation:** allow sufficient time for the RS to refresh JWKS and cache the new key. The wait time must account for cache TTL, refresh schedules, and deployment delays.
4. **Start signing with new key:** the AS puts the new kid in the JWT header and signs tokens with the new private key.
5. **Retain old public key:** keep publishing the old JWK in JWKS so the RS can verify unexpired old tokens.
6. **Stop issuing new tokens with old key:** use only the new key for new signatures.
7. **Remove old key:** after tokens signed with the old key expire plus clock skew and operational buffer, remove the old JWK from JWKS.
8. **Destroy or archive old private key:** per key management policy, auditing, and recovery requirements; ensure the old key cannot continue signing.

~~~mermaid
flowchart TD
    A["Generate new key pair"] --> B["Add new public key to JWKS"]
    B --> C["Wait for RS to refresh/cache new key"]
    C --> D["AS starts signing with new private key"]
    D --> E["Keep old public key to verify old tokens"]
    E --> F["Old tokens expire + clock skew + buffer"]
    F --> G["Remove old public key from JWKS"]
    G --> H["Retire/deauthorize old private key per key policy"]
~~~

### Why Is an Overlap Period Necessary?

If the AS starts signing with the new key before publishing the public key and letting RSs update JWKS, an RS may receive a new token without finding a verification key. If the AS deletes the old key immediately upon starting to sign with the new key, an RS will be unable to verify unexpired old tokens.

The overlap period ensures:

- The new key is present in JWKS before being used to sign.
- The old key remains in JWKS long enough to verify previously signed tokens.
- The RS has time to update its cache without fetching JWKS on every request.

## 8. Calculating Old Key Retention Duration

When to remove the old public key should be calculated from the last token signed with that key, not merely from the rotation start date.

Example:

- The AS stops signing with the old key at 10:00 on day 1.
- The last access token signed with the old key has a maximum lifetime of 30 minutes.
- The system allows 2 minutes of clock skew.
- An additional 5-minute buffer accounts for timing drift or queues.

In this case, the old public key should not be removed for at least 37 minutes after the last token was issued with the old key, unless another token revocation or blocking mechanism exists. If ID tokens have a different lifetime than access tokens, calculate using the longest-lived token type signed by that key.

For longer-lived tokens such as JWT-based refresh tokens or other assertions, their actual lifecycle must be factored in. Do not infer removal timing solely from access token lifetime if the same key also signs other token types.

The RS must also account for caching: if the AS removes the old key from JWKS, the RS may still retain that key in cache until the next refresh. Thus, normal rotation must coordinate TTLs and refresh schedules; when immediate key blocking is required, an emergency mechanism outside normal rotation is needed.

## 9. Emergency Key Rotation Upon Private Key Compromise

If a private signing key is suspected or confirmed compromised, periodic rotation is insufficient. Attackers can sign valid-looking forged JWTs with the leaked private key. An incident response workflow is required:

1. Identify the kid, issuer, algorithm, and systems using the affected key.
2. Immediately stop signing new tokens with that private key.
3. Generate a replacement key in a secure environment and publish the new public key.
4. Signal RSs to refresh JWKS and evict the compromised key from accepted key sets.
5. Do not use stale-cache policies to keep accepting a confirmed compromised key.
6. Revoke or invalidate related tokens per AS/RS capabilities: introspection, denylist, token status, session revocation, or kid/jti blocking policies.
7. Inspect audit logs and investigate tokens signed during the potentially affected window.
8. Rotate dependent credentials, re-secure the key store, and record root cause/events.

Removing a JWK from JWKS does not guarantee all RSs immediately stop accepting the key because RSs may be caching it. Emergency notification channels, denylist mechanisms, or RS-side kid blocking configs and predefined response SLAs are needed.

## 10. Selecting the Right Key and Algorithm

The RS should not merely match kid and use the JWK regardless of attributes. Compatibility conditions must be checked:

- kty belongs to a key type supported by the token profile.
- use, if present, must suit signing purposes (sig).
- key_ops, if present, must allow verify.
- alg, if present, must match the configured algorithm.
- Key size/curve meets cryptographic policy.
- Key belongs to the JWKS of the issuer being verified.
- JWT algorithm is in the RS's allowlist; do not trust token-chosen alg.

If multiple JWKs share the same kid, do not arbitrarily choose the first key. This may indicate a configuration error or invalid data; handle per profile and reject if a single valid key cannot be uniquely selected.

If a token lacks a kid, the RS may only process it per explicit issuer/profile rules. Do not try every key and accept the first key that verifies if doing so makes issuer, algorithm, or token purpose ambiguous. The token contract should define how to select keys without kid if that case is supported.

## 11. Private Key Management at the Authorization Server

JWKS only publishes public keys. Private keys used for signing JWTs must be protected with access controls, auditing, and an explicit lifecycle.

Best practices:

- Store private keys in KMS/HSM or an appropriate key management service.
- Restrict which workloads are permitted to request signing; applications do not need to read raw private keys.
- Isolate keys across development, staging, and production environments.
- Never place private keys in source code, images, logs, public config files, or unencrypted backups.
- Audit key creation, usage, rotation, disabling, and destruction activities.
- Maintain proper backup/restore procedures without creating uncontrolled key copies.
- Periodically review algorithms, key sizes, and cryptographic policies.
- Separate key store administration permissions from application deployment permissions when possible.

When signing tokens via a KMS/HSM service, the AS only needs permission to invoke signing operations. Keeping private keys from leaving the protection boundary reduces the risk of key leakage via process memory or the filesystem.

## 12. Operating JWKS Caches in Distributed Systems

A system with multiple pods, servers, or regions must avoid situations where instances hold divergent caches for too long. If one instance has received a new key while another has not refreshed, the same token may be accepted on one node and rejected on another.

Measures:

- Use consistent TTLs or uniform policy configuration across instances.
- Proactively refresh before scheduled rotations begin.
- Provide invalidation/refresh notifications if supported by the platform.
- Use single-flight per instance; cluster-level coordination can be used if refresh load is high.
- Track JWKS version/ETag and last update timestamps.
- Configure timeouts and retries with backoff; do not retry continuously when an endpoint errors.
- Alert when instances hold divergent JWKS versions for too long.
- Verify all regions before and during a rotation window.

Not every system needs a centralized distributed cache. Local caching within each RS can reduce dependencies and latency. What matters is having clear TTLs, refreshes, stale limits, and rotation coordination.

## 13. Observability and Alerting

RSs and ASs should track non-secret metrics:

| Metric/Event | Meaning |
|---|---|
| Timestamp of last successful JWKS refresh | Detect overly stale caches. |
| Refresh latency and HTTP errors | Monitor endpoint health. |
| Unknown kid count | Detect rotations or key probing activity. |
| Invalid signature rate | Detect forged tokens, key errors, or misconfiguration. |
| JWK count per issuer | Detect abnormal JWKS growth or misconfiguration. |
| Cache age per instance/region | Detect nodes that have not received new keys. |
| Rotation events and active kid | Cross-check AS against RS. |
| Token validation failures by issuer/audience | Detect misconfiguration or attacks. |

Do not log raw access tokens, ID tokens, or private keys. Kid, configured issuer, error codes, timestamps, and correlation IDs may be logged per policy. While kid is typically not secret, logging full token headers/payloads containing sensitive claims should still be avoided.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Fetching JWKS on every request | Increases latency, AS load, and outage risk. | Cache by issuer with TTL and controlled refreshes. |
| Caching JWKS indefinitely | RS fails to pick up new keys or drop old ones. | Respect Cache-Control and set TTL/stale limits. |
| Trusting jku/x5u from unverified JWT | Can load attacker-controlled keys or cause SSRF. | Obtain jwks_uri from trusted issuer metadata. |
| Sharing caches across issuers | Tokens from one issuer may be verified with another's key. | Cache key includes issuer and jwks_uri. |
| Every unknown kid triggers a refresh | Can cause a refresh storm/DoS. | Single-flight, rate limiting, and short negative caching. |
| Not refreshing on unknown kid | Valid tokens signed with a new key are rejected. | Perform one controlled refresh and look up the key again. |
| Selecting keys solely by kid | May use wrong key type or algorithm. | Verify kty, use, key_ops, alg, and allowlist. |
| Skipping audience/issuer after signature check | Properly signed tokens for wrong resources/issuers are accepted. | Validate all claims per profile. |
| Deleting old keys immediately at rotation start | RS cannot verify unexpired old tokens. | Maintain overlap until old tokens expire plus buffer. |
| Using new keys before publishing JWKS | RS lacks the public key to verify new tokens. | Publish public key, wait for propagation, then sign. |
| Keeping stale compromised keys | Forged tokens signed with leaked private key remain accepted. | Emergency block/refresh and revocation per policy. |
| Not coordinating regions | Some nodes accept tokens while others reject them. | Align TTLs, proactively refresh, and monitor cache age. |

## 15. JWKS Caching and Rotation Checklist

Before going to production, verify:

- JWKS is fetched from the jwks_uri bound to a trusted issuer and over HTTPS.
- RS does not fetch arbitrary key URLs from unverified JWT headers.
- Cache is partitioned by issuer and has a maximum TTL.
- Cache-Control and ETag/conditional requests are handled if supported by the endpoint.
- Unknown kid triggers a bounded refresh with single-flight and rate limiting.
- Short negative cache exists and is cleared/refreshed when JWKS changes.
- On endpoint failure, RS applies a bounded stale policy and rejects unknown keys.
- RS checks kty, use, key_ops, alg, key size, and algorithm allowlist.
- Rotation publishes the new public key before starting to sign with the new private key.
- Old public keys are retained until the last token expires plus clock skew and buffer.
- Emergency rotation has clear kid-blocking, refresh, and token revocation procedures.
- Private keys are protected in KMS/HSM or an appropriate key store; only AS has signing permissions.
- Instances/regions can receive new keys within a defined timeframe.
- Metrics/alerts exist for cache age, refresh failures, unknown kids, and signature failures.
- Logs do not contain tokens or private keys.

## 16. Key Principles to Remember

1. JWKS publishes public keys; private signing keys must only remain within the AS's key protection system.
2. Retrieve jwks_uri from trusted issuer metadata; do not trust key URLs specified by unverified JWTs.
3. Cache by issuer with TTL, conditional requests, and controlled refresh.
4. An unknown kid may signal a new key; perform one bounded refresh and reject if no matching key is found.
5. Single-flight, rate limiting, and negative caching help prevent refresh storms from forged tokens.
6. When the JWKS endpoint errors, use cached keys only within stale policy limits; do not accept unknown keys or skip signatures.
7. Scheduled rotation must publish the new key before signing with it and retain the old key for unexpired tokens.
8. Old key removal timing must account for the last token, lifetimes of all JWT types, clock skew, and operational buffers.
9. When a private key is leaked, emergency key blocking and related token handling are required; normal rotation is insufficient.
10. RS must verify the right key, algorithm, issuer, audience, and claims per token profile; a valid signature does not replace authorization.

JWKS caching is part of token verification, and rotation is a coordinated process between the AS and every RS trusting that issuer. When new keys are distributed before use, old keys are retained for the right duration, and key incidents have an emergency handling path, the system both maintains verification continuity and limits how long any single key can cause impact.
