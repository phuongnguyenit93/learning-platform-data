# Kid, Key Sources, and Handling Unknown Keys

In JWTs signed with JWS, the header may contain a **kid** (Key ID) field to hint which key in a key set should be used to verify the signature. In OAuth 2.0 and OpenID Connect (OIDC), the authorization server typically publishes public keys in a JSON Web Key Set (JWKS). A resource server or OIDC client retrieves the JWKS from a trusted source, selects the appropriate key, and verifies the signature before using claims in the token.

**Kid is only a key identification label**, not a public key, does not prove token origin, and does not establish trust. The kid value lies in the JWT header provided by the token sender, so it must be treated as untrusted data until the entire verification flow completes. The key source must be bound to the configured issuer; never fetch keys from arbitrary URLs in the token and never use a key merely because it has a matching kid.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, this knowledge applies to token verification at resource servers, OIDC clients, and services in general. The scope is general protocol and security architecture, independent of Java, Spring, or Spring Security.

## What Role Does Kid Play?

A compact JWT/JWS typically has three parts:

~~~text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
~~~

The header may contain alg, typ, and kid. Example:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-key-2026-04"
}
~~~

Kid helps the verifier pick a key in the JWKS when the issuer has multiple keys, especially during key rotation. A JWKS may contain the active key and one or more backup/old keys still required for previously issued tokens.

Points to remember:

- Kid is a case-sensitive string; its internal structure is defined by the issuer.
- Kid may be absent if allowed by the profile and configuration, though the system needs explicit key selection rules rather than arbitrary selection.
- When a JWKS has multiple keys, the issuer should use distinct kids so recipients can select the right key.
- Kid is neither secret nor proof of authentication. An attacker can craft a header with any kid value.
- Kid is only meaningful within the scope of its corresponding key source/issuer. Two different issuers can both use the string key-1 for two completely different keys.
- Do not use kid as a global cache key without binding it to the issuer and JWKS source.

For instance, an issuer may issue JWTs with kid signing-key-2026-a, then rotate to kid signing-key-2026-b. The resource server uses kid to find the matching public key in that issuer's JWKS. If a token carries a kid not present in the trusted key set, the verifier must handle it as a missing matching key; never fabricate a key or fetch a key from elsewhere.

## What Is JWKS and Where Does It Come From?

A JSON Web Key (JWK) represents a cryptographic key as JSON. A JSON Web Key Set (JWKS) is a JSON object containing a keys array, where each element describes one key. With asymmetric signatures, the issuer typically publishes public keys for clients/resource servers to verify tokens; the private key used for signing must be kept secret on the issuer side.

Shortened JWKS example:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026-04",
      "alg": "RS256",
      "n": "PUBLIC_MODULUS_VALUE",
      "e": "AQAB"
    },
    {
      "kty": "EC",
      "use": "sig",
      "kid": "signing-key-2026-03",
      "alg": "ES256",
      "crv": "P-256",
      "x": "PUBLIC_X_COORDINATE",
      "y": "PUBLIC_Y_COORDINATE"
    }
  ]
}
~~~

The key values in the example are placeholders, not usable public keys. Common fields:

| JWK Field | Meaning | How the Verifier Uses It |
| --- | --- | --- |
| kty | Key type, e.g., RSA or EC. | Select a key type compatible with permitted algorithms. |
| kid | Key identifier. | Match against kid in the JWT header if the profile uses this field. |
| use | Intended use, typically sig or enc. | Use keys only for their intended purpose; do not use an encryption key for signature verification. |
| key_ops | Permitted operations on the key, if present. | Check that verify is permitted when verifying signatures. |
| alg | Algorithm bound to the key, if present. | Cross-check against the algorithm allowlist and the token's algorithm. |
| n, e | RSA public key components. | Used to construct the RSA public key. |
| crv, x, y | Elliptic curve and EC public key coordinates. | Used to construct the EC public key per the corresponding curve. |
| x5c | X.509 certificate chain, if provided. | Only use when explicit certificate chain verification policies and trust anchors exist. |

JWKS is typically published at jwks_uri in the OpenID Provider or authorization server metadata. With OIDC Discovery, the client starts from a configured/trusted issuer, fetches metadata over HTTPS, verifies that the issuer field matches the expected issuer exactly, and then uses jwks_uri from that metadata. For an OAuth authorization server not using OIDC Discovery, the JWKS URI can be configured via authorization server metadata or verified administrative configuration.

The trust workflow is:

1. Have a preconfigured issuer or one onboarded through a trusted process.
2. Fetch metadata for that exact issuer over HTTPS.
3. Verify that issuer in the metadata matches the configured issuer exactly.
4. Retrieve jwks_uri from the verified metadata or trusted administrative configuration.
5. Fetch JWKS over HTTPS and validate content/format.
6. Use the matching key to verify the token signature.
7. Check issuer, audience, expiration, and claims per the token profile after the signature is valid.

Do not fetch JWKS from a URL supplied by a user, token, or untrusted header. The key source is part of the trust configuration, not information for the token to self-declare.

## Do Not Trust Kid or Key URLs from the JWT Header

The JWT header is data provided by the token issuer. Before signature verification, every field in the header is untrusted. Kid must only be used as a lookup hint within a trusted JWKS. It must not be allowed to change the key source.

Headers like jku (JWK Set URL), jwk (embedded JWK), or x5u (certificate URL) can appear in certain JWS/JWT formats. If a verifier automatically fetches keys from a token-provided URL, an attacker can cause the system to load unwanted resources, verify against attacker-controlled keys, or create a Server-Side Request Forgery (SSRF) vulnerability.

Security principles:

- Only use jwks_uri from verified issuer metadata or trusted configuration.
- Do not automatically access jku or x5u in tokens unless the deployment profile explicitly defines a safe trust mechanism.
- Do not accept an embedded JWK in the header simply because it can verify that token's signature.
- Do not fetch keys over unencrypted HTTP.
- Do not let the token dictate the host, port, scheme, or path of the key source.
- If redirects are allowed when fetching JWKS, restrict them by host policy and HTTPS; do not let redirects route requests to internal networks or untrusted endpoints.
- Do not use token-specified DNS, hostnames, or certificates as trust anchors.
- Validate response size, key count, and JSON structure to reduce the risk of excessive resource consumption.

A JWT with a valid signature under an attacker-supplied key is still a forged token for the issuer the application trusts. What matters is that the verification key belongs to the right issuer, not merely that some key can validate the signature.

## Selecting the Right Key from JWKS

Upon receiving a JWT, the verifier may read the header to extract kid and alg, but must use trusted configuration to determine allowed algorithms and usable key sets. Do not let the token select an algorithm outside the allowlist.

Reference key selection flow:

1. Parse the JWT with strict format and size limits.
2. Check whether alg is in the allowlist for this token type and issuer; reject none.
3. Determine the issuer from configuration/transaction; do not rely on an unverified iss to fetch keys arbitrarily.
4. Look up the JWKS fetched from the issuer's trusted jwks_uri.
5. Filter keys by kid if the token includes kid.
6. Check whether kty, use, key_ops, alg, and required attributes are compatible.
7. If there is exactly one matching key per profile, use that key to verify the signature.
8. If there is no key or multiple ambiguous keys, do not pick randomly; handle via refresh/rotation rules or reject.
9. Verify the signature over the exact bytes of the header and payload parts per JWS.
10. After the signature is valid, check iss, aud, exp, nbf, iat, and other mandatory claims per token type.

The verifier must have clear rules when kid is absent. If the issuer/profile requires kid, tokens missing kid must be rejected. If the profile permits missing kid, a key may only be selected when the matching key set is unique and unambiguous. Do not iterate through every key in a large JWKS if doing so creates a DoS surface or blurs verification rules.

If a JWKS contains two keys with the same kid and identical attributes making selection ambiguous, do not pick the first key by array order. Treat this as a configuration/key-source error and reject the token until the provider resolves it. Within a JWKS, kid should distinguish keys that need to be selected individually.

## Unknown Kid: Handling Key Rotation Safely

A token carrying a kid not yet in the cache is not necessarily a forged token. The issuer may have just rotated keys and the resource server has not fetched the new JWKS yet. However, an attacker can also deliberately send tokens with random kids to trigger continuous JWKS fetches or exhaust resources.

The handling flow must balance key updates against DoS protection:

1. Check that the token has a valid structure and an allowlisted algorithm.
2. Look up kid in the right issuer's JWKS cache.
3. If not found, check cache timestamps and refresh policy.
4. Perform at most one controlled refresh for that issuer within an appropriate time window; coalesce concurrent requests so only one request fetches JWKS.
5. Upon receiving the new JWKS, validate its structure and safely update the cache.
6. Look up kid again and verify the signature if exactly one matching key exists.
7. If there is still no key, reject the token. Do not try keys from another issuer, do not use keys from the header, and do not skip signature verification.

~~~mermaid
flowchart TD
    A[Receive JWT] --> B[Read header and extract kid]
    B --> C[Select configured issuer]
    C --> D[Look up kid in issuer JWKS cache]
    D --> E{Exactly one matching key?}
    E -- Yes --> F[Verify signature and claims]
    E -- No --> G[Controlled JWKS refresh]
    G --> H{Does new JWKS have unique kid?}
    H -- Yes --> F
    H -- No --> I[Reject token]
    F --> J{Signature and claims valid?}
    J -- Yes --> K[Accept token]
    J -- No --> I
~~~

Do not refresh JWKS indefinitely for every unknown kid. If an attacker sends thousands of tokens with different kids, each token must not generate an outbound request. One can apply per-issuer rate limits, short negative caching for unfound kids, request coalescing, and limits on concurrent refreshes.

### Unknown Kid Does Not Mean Fetching JWKS Immediately

Some systems have a fresh JWKS cache and simply wait for TTL-based refresh; others need one immediate refresh upon encountering a new key. The choice depends on key rotation requirements and system load. Either way, there must be rate limits, timeouts, and explicit error handling. Never use a cache refresh to turn an invalid token into an accepted token.

## JWKS Caching and Key Updates

Fetching JWKS on every token request wastes resources and creates network dependencies. Resource servers typically cache metadata and JWKS for a period, but caching must support key rotation and revocation.

Principles:

- Cache separately by issuer and jwks_uri; do not share one key set across issuers.
- Respect HTTP cache headers such as Cache-Control, Expires, ETag, and Last-Modified when supported by the provider.
- Set a reasonable TTL and a refresh mechanism when the cache expires or an unknown kid is encountered.
- Coalesce concurrent refresh requests so multiple requests do not simultaneously fetch JWKS.
- Enforce timeouts, response size limits, and key count limits.
- When a refresh fails, continue using cached keys only if permitted by policy and those keys remain appropriate; do not use stale caches indefinitely.
- If a key is suspected of compromise or urgently revoked, provide a mechanism to evict the key from cache faster than the regular TTL.
- Do not remove old keys too early while tokens signed with old keys remain valid and unrevoked; conversely, do not keep revoked keys if policy mandates immediate blocking.
- Upon receiving a new JWKS, replace or merge the cache according to clear rules; do not retain keys no longer published indefinitely.

ETag can help clients ask whether the JWKS changed without downloading the entire body. However, 304 Not Modified is only meaningful within the context of the exact URI/issuer and cache policy. Never use issuer A's ETag for issuer B.

## Key Rotation

Issuers need to rotate keys to limit how long a private key is used, replace expiring keys, or respond when a key is suspected of compromise. A normal rotation process usually has a transition overlap period:

1. Generate a new key pair and protect the private key in an HSM/KMS or appropriate key management system.
2. Publish the new public key in JWKS with a new kid.
3. Wait an appropriate distribution/cache interval to give resource servers a chance to fetch the new key.
4. Begin signing new tokens with the new private key.
5. Keep the old public key in JWKS long enough to verify valid old tokens, based on token TTL and cache policy.
6. Once old tokens have expired or appropriate revocation mechanisms are in place, remove the old public key.
7. Monitor the ratio of tokens using old and new kids to confirm the transition.

Example timeline:

~~~text
T0       Publish public key K2 in JWKS, keeping K1
T0 + Δ   Resource servers fetch JWKS containing K1 and K2
T1       Issuer starts signing tokens with private key K2
T1..T2   Both old K1 and new K2 tokens can be verified
T2       Tokens signed with K1 have expired/been handled per policy
T3       Remove public key K1 from JWKS
~~~

Durations depend on access token TTL, JWKS cache, clock skew, propagation time, and revocation capabilities. No single fixed duration fits every system. Removing the old public key before resource servers update or before old tokens expire can break legitimate requests. Keeping the old key too long after a private key leak allows attackers to continue signing forged tokens.

### Emergency Rotation When a Key Is Compromised

When a private key is suspected of compromise, the workflow differs from periodic rotation:

- Stop using the affected private key to sign new tokens.
- Remove or mark the affected public key per provider-supported mechanisms.
- Issue a new key and update JWKS immediately.
- Notify resource servers/clients of the emergency change via trusted operational channels.
- Refresh JWKS caches and purge the compromised key from caches per emergency policy.
- Identify unexpired tokens signed with the compromised key; consider revoking grants/tokens, denylisting, or requiring online status verification.
- Inspect logs by kid, issuer, timestamp, and request source for signs of forgery.
- Do not accept tokens signed by a compromised key merely because they have an old iat or unexpired exp, unless explicitly authorized by an approved incident response procedure.

Removing a key from JWKS does not guarantee every resource server immediately notices the change if they are using caches. Emergency update distribution channels, introspection, or denylists are needed to reduce the exposure window.

## Binding Keys to Issuers

Kid is not globally unique. One issuer can use kid=key-01, and another issuer can use the exact same string for a completely different key. Therefore, caching and key selection must be bound to the issuer:

~~~text
cache_key = (trusted_issuer, jwks_uri, kid)
~~~

This is an illustrative cache key. Algorithm, token type, or configuration version can be added if needed. Never use only kid as the cache key.

A multi-issuer workflow requires:

- Using an issuer allowlist or configured tenant/provider mapping.
- Fetching metadata and JWKS separately for each issuer.
- Checking iss in the token after signature verification to match the expected issuer exactly.
- Checking audience per client or resource server.
- Never using issuer A's key to verify issuer B's token, even if kid matches.
- Not letting users input an arbitrary issuer and having the server fetch JWKS from any host without controlled onboarding and SSRF protection.
- Separating caches, metrics, and refresh states per issuer so one issuer does not impact another.

## Algorithms, Key Types, and Intended Usage

A matching kid is not enough to select a key. The verifier needs to check the key type and intended usage:

- kty must be compatible with permitted signature algorithms.
- use, if present, must be sig when used for signature verification.
- key_ops, if present, must permit verify.
- alg, if present, must match the configured algorithm and the token's algorithm.
- For EC, the curve must be within the allowed set.
- For RSA, key length must meet security policy.
- Do not use a symmetric key shared with an untrusted client to verify tokens issued by an authorization server if the model allows that client to forge valid MACs.
- Do not let the header alg dictate the algorithm; application and issuer configuration are the authoritative source.

A JWT can be a signed JWS or an encrypted JWE. For JWE, headers and decryption key selection have separate rules. This lesson focuses on kid when selecting JWS/JWT signature verification keys; do not mechanically apply JWS key selection to JWE. If a token nests a JWS inside a JWE, decrypt the outer layer and then verify the inner signature per the registered profile.

## Common Mistakes When Handling Kid

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Treating kid as the key or proof of validity | Forged tokens can pick an untrusted key. | kid only selects a key in a trusted issuer's JWKS; signature verification must still run. |
| Fetching arbitrary jku/x5u from headers | SSRF or verifying with attacker's key. | Only use verified jwks_uri or configured keys. |
| Caching globally by kid | Another issuer's key could be mistakenly used. | Cache by issuer and JWKS URI. |
| Not refreshing on a new key | Valid tokens after rotation get rejected. | Perform one controlled JWKS refresh, then retry. |
| Refreshing JWKS for every unknown kid | DoS or excessive load on the issuer. | Rate limiting, request coalescing, negative caching, and timeouts. |
| Picking the first key on duplicate kids | Non-deterministic verification or using the wrong key. | Reject when selection is ambiguous among multiple matches; have the provider fix JWKS. |
| Accepting use=enc keys for verification | Using a key for the wrong purpose. | Check use, key_ops, kty, and alg. |
| Accepting token alg without an allowlist | Algorithm confusion or downgrade. | Configure allowlists per issuer and token type. |
| Using stale cache indefinitely | Revoked keys may continue to be trusted. | TTLs, refreshes, and emergency update procedures. |
| Removing old public keys too early | Valid unexpired tokens get rejected. | Rotate with a transition period accounting for TTL/cache. |
| Sharing keys with identical kid across issuers | Tokens may be verified using another issuer's key. | Bind keys to issuer and verify iss strictly. |
| Skipping verification on JWKS endpoint failure | Unverified tokens may be accepted. | Fail closed if no suitable trusted key is available. |

## Error Handling and Fail-Closed Behavior

When no matching key can be found, the verifier must never skip signature verification. Errors should be categorized so operations can respond without lowering security:

| Scenario | Appropriate Behavior |
| --- | --- |
| kid absent from cache, JWKS refresh succeeds and finds one matching key | Verify signature with the new key, then check claims. |
| kid absent from JWKS after refresh | Reject token; record unknown key by issuer and correlation ID. |
| JWKS endpoint times out, but cache holds a matching key permitted by policy | May use cached key per defined policy; do not exceed TTL/stale window arbitrarily. |
| JWKS endpoint errors and no matching key exists | Reject token or return transient error; do not accept unverified tokens. |
| Multiple matching keys share the same kid | Reject due to ambiguous selection and report configuration error. |
| Signature fails even though kid is found | Reject token; do not try other untrusted key sources. |
| Algorithm not in allowlist | Reject before verification. |
| Wrong issuer or audience | Reject even if signature is valid. |
| Key marked as compromised | Reject tokens using that key per incident response process. |

Fail closed means the system does not grant access based on unverified tokens. If infrastructure errors prevent verification, transient errors may be returned so clients can retry with backoff; never turn a JWKS outage into token acceptance. At the same time, do not let a single invalid token generate unlimited load on the JWKS endpoint.

## JWKS Observability and Operations

Operating key discovery requires sufficient metrics and logs to detect broken rotations, forged tokens, and DoS without exposing credentials.

Recommended telemetry:

- Count of tokens successfully verified by issuer and kid.
- Rates of unknown kid, invalid signature, issuer/audience mismatch, and rejected algorithms.
- Count of JWKS refreshes, response latency, network errors, and rate-limited refreshes.
- Timestamp when JWKS cache was last updated and cache age.
- Number of keys in JWKS, duplicate kids, or incompatible key metadata.
- Percentage of tokens still using old keys during a rotation window.
- Key compromise, key removal, and cache invalidation events.

Do not log full JWTs, access tokens, or ID tokens. Kid, issuer alias, client/resource identity, and correlation IDs may be logged if they contain no sensitive data. Do not log full payloads merely for debugging.

When an issuer suddenly exhibits a high rate of unknown kids, it could indicate an unpropagated legitimate rotation, issuer misconfiguration, or an attack. Compare key issuance time, cache age, refresh results, and request sources. Never automatically widen allowlists or accept new keys from other sources just to quiet alerts.

## Comprehensive Example: Issuer Rotating Access Token Signing Keys

Suppose authorization server https://id.example.com/ signs JWT access tokens with key K1, having kid=signing-2026-a. Resource server Billing API has cached a JWKS containing K1. The authorization server prepares to rotate to K2.

1. The authorization server generates K2 and publishes public key K2 in JWKS alongside K1.
2. Billing API refreshes JWKS per cache policy and receives both K1 and K2.
3. The authorization server starts signing new tokens with K2, with header kid=signing-2026-b.
4. Billing API receives the new token, selects K2 from cache, and verifies the signature.
5. Billing API verifies iss, aud, exp, scope, and policies before accepting the request.
6. Old tokens signed with K1 can still be verified during the transition window if valid and K1 has not been revoked.
7. After K1 tokens have expired or been handled per policy, the authorization server removes K1 from JWKS.
8. Billing API refreshes JWKS and drops K1 from cache per policy.

If Billing API receives kid=attacker-key not present in JWKS, it performs one rate-limited refresh. If the new JWKS still lacks that key, the API rejects the token. The API does not fetch jku from the header to locate another public key and does not use another issuer's key.

~~~mermaid
sequenceDiagram
    participant AS as Authorization server
    participant JWKS as JWKS endpoint
    participant API as Billing API
    AS->>JWKS: Publish K1 and K2
    API->>JWKS: Refresh JWKS per cache policy
    JWKS-->>API: Public keys K1, K2
    AS->>AS: Sign new tokens with K2
    AS-->>API: JWT header kid=signing-2026-b
    API->>API: Select K2 by issuer + kid
    API->>API: Verify signature and claims
    API-->>AS: Request authenticated per policy
    AS->>JWKS: Remove K1 after transition window
    API->>JWKS: Refresh JWKS
    JWKS-->>API: Only K2 remains
~~~

## Implementation Checklist

| Area | Question to Confirm |
| --- | --- |
| Issuer trust | Is the issuer configured or onboarded through a trusted source? |
| Discovery | Is metadata fetched over HTTPS and does issuer match exactly? |
| JWKS source | Does jwks_uri come from verified metadata or administrative config? |
| Header | Are kid and alg treated as untrusted data prior to verification? |
| Key selection | Are kid, kty, use, key_ops, alg, and uniqueness of the matching key checked? |
| Missing kid | Is there a clear policy for tokens without a kid? |
| Unknown kid | Are bounded refreshes, request coalescing, rate limits, and negative caching implemented? |
| Multi-issuer | Is the cache partitioned by issuer/JWKS URI? |
| Rotation | Are there phases for publishing the new key, switching signing, and removing the old key? |
| Emergency revoke | Is there a way to purge compromised keys from caches and handle issued tokens? |
| Fail closed | When signature verification cannot be performed, does the system reject tokens? |
| Logging | Do logs strip tokens and secrets while keeping sufficient metrics by kid/issuer? |
| Testing | Are unknown keys, duplicate kids, wrong issuers, JWKS timeouts, rotation, and refreshes tested? |

## Common Design Pitfalls

- **Treating kid as a key or proof of signature.** Kid is only a key selection label; a public key from a trusted JWKS and signature verification are required.
- **Using token-specified key sources.** Do not fetch arbitrary jku, x5u, or embedded JWKs; key sources must be bound to a verified issuer.
- **Caching solely by kid.** Add issuer and JWKS URI to avoid key mix-ups across providers.
- **Picking the first key when multiple match.** If selection is ambiguous, reject and resolve the JWKS error.
- **Not handling unknown kid.** Support one controlled refresh to pick up new keys after rotation.
- **Infinite refresh on unknown kid.** Apply rate limits, request coalescing, and timeouts to prevent DoS.
- **Allowing stale keys indefinitely.** Enforce TTLs and emergency eviction procedures when a key is compromised.
- **Removing old public keys too soon.** Account for token lifetimes and JWKS caches during the transition period.
- **Trusting algorithms in the header.** Use allowlists per issuer and token type; verify key compatibility.
- **Using another issuer's key.** Isolate JWKS caches and independently check issuer/audience.
- **Failing open when the JWKS endpoint errors.** If no trusted key is available for verification, reject tokens or return transient errors.

Kid helps select the appropriate key within a JWKS, but trust comes from the verified issuer and key source. Verifiers must bind JWKS to the right issuer, validate key type/usage/algorithm, refresh with rate limits upon encountering an unknown kid, and support key rotation with a transition window. If a matching key is still not found or the signature is invalid, the token must be rejected. This approach enables normal key updates while preventing tokens from dictating key sources, cross-issuer confusion, and DoS via kid.
