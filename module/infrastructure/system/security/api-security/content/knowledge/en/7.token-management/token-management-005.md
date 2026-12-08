# Key rotation and public key resolvers

APIs commonly use JWT access tokens signed with asymmetric keys. The authorization server holds the private key to sign tokens; resource servers use the corresponding public key to verify signatures. This approach allows multiple APIs to verify tokens without sharing a signing secret. However, keys can expire, require scheduled replacement, be compromised, or need emergency revocation. If services do not recognize a new key on time, valid tokens will be rejected; if they keep trusting an old key after it is compromised, attackers can forge tokens.

**Key rotation** is the process of replacing signing keys on a schedule or during an incident. A **public key resolver** is the component that locates and supplies the right public key to the signature verifier, typically using `kid` in the JWT and the issuer's JWKS public key set. Both components must work together so the system transitions keys safely without unexpected outages and can respond when a key is compromised.

In API Security, a resolver must trust only key sources configured for trusted issuers; `kid` is merely a key-selection hint, not proof that a token is valid. After locating the public key and verifying the signature, the resource server must still check issuer, audience, timestamps, token type, scopes, and resource-level authorization.

## 1. Asymmetric keys and the role of public keys

With asymmetric digital signatures, two keys are mathematically related:

- **Private key:** used to sign JWTs. Must be kept secret and accessible only to the signing workload.
- **Public key:** used to verify signatures. Can be distributed to resource servers over a trusted channel without exposing signing capability.

For example, with RS256, the issuer signs using a private RSA key and the API verifies using the public RSA key. With ES256 or EdDSA, the corresponding mechanism uses elliptic-curve or Ed25519 keys where supported by libraries and infrastructure. Algorithm selection must be based on standards, compatibility, performance requirements, and organizational cryptographic policy.

Never publish private keys in a JWKS. An RSA public JWK typically contains `kty`, `kid`, `n`, and `e`; a private JWK also includes secret components such as `d`, `p`, `q`, and related values. For EC, the public key contains the curve and public coordinates; the private scalar must not be published.

### 1.1. Why not share the private key with every API?

If multiple resource servers hold the private signing key, a single compromised API can be abused to forge tokens for the entire system. When only the issuer holds the private key, APIs only need the public key to verify and cannot mint new tokens.

This model limits the blast radius of a compromised resource server. Private keys should be stored in a KMS/HSM or equivalent key management service; signing permissions are granted only to the exact workload and audited.

### 1.2. Distinguishing JWT signing keys from TLS keys

JWT signing keys and TLS certificate keys serve different purposes. TLS keys protect the transport channel and authenticate endpoints under PKI; JWT signing keys verify token integrity and issuer origin. Do not reuse one key pair for both purposes just to reduce key counts. Manage lifecycles, access permissions, and rotation separately for each key type.

## 2. JWKS and JWK structure

A JWKS (JSON Web Key Set) is a JSON object containing a `keys` array, where each element is a JWK (JSON Web Key). The issuer typically publishes its public JWKS at an HTTPS endpoint identified through trusted configuration or issuer discovery metadata.

Simplified JWKS example with two public keys:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "key_ops": ["verify"],
      "alg": "RS256",
      "kid": "signing-2026-01",
      "n": "base64url-encoded-modulus",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "use": "sig",
      "key_ops": ["verify"],
      "alg": "RS256",
      "kid": "signing-2026-02",
      "n": "base64url-encoded-new-modulus",
      "e": "AQAB"
    }
  ]
}
```

Modulus values in this example are placeholders, not usable keys. A public JWKS contains only material needed for verification; it must contain no private keys or other secrets.

Key attributes:

| Attribute | Meaning | How the resolver uses it |
| --- | --- | --- |
| `kid` | Key ID, identifying a key within an issuer's scope | Selects the public key matching the JWT header. |
| `kty` | Key type, e.g., `RSA`, `EC`, `OKP` | Verifies the key type fits the allowed algorithm. |
| `use` | Intended use, usually `sig` for signatures | Uses only keys designated for signature verification. |
| `key_ops` | Allowed operations, e.g., `verify` | Checks that the key permits verification. |
| `alg` | Algorithm bound to the JWK if present | Checks compatibility with the algorithm allowlist. |
| `n`, `e` | Public RSA components | Constructs the RSA public key. |
| `crv`, `x`, `y` | Public EC curve and coordinates | Constructs the EC public key. |

`kid` must be unique within an issuer's JWKS at any point in time. With multiple issuers, cache keys should combine issuer and `kid`, not just `kid`, because two different issuers might use the same ID string.

### 2.1. `kid` is a key-selection hint, not proof of trust

A JWT header may contain:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-2026-02"
}
```

This header is unverified before the signature is validated. An attacker can craft a token with an arbitrary `kid`, an inappropriate `alg`, or other headers. The resolver only uses `kid` to look up within the key set fetched from a trusted source; it must never treat `kid` as evidence that the token was issued by the issuer.

Do not fetch a JWKS URL from JWT headers such as `jku` or `x5u` to load arbitrary keys. Accepting a token-controlled URL allows an attacker to direct the API to an attacker-controlled server or internal endpoint, creating SSRF risk and verification against attacker-supplied keys. `jwks_uri` must come from trusted issuer configuration or verified discovery metadata.

## 3. How does a public key resolver work?

The resolver bridges the JWT verifier and the public key store. For signed JWTs, the basic steps include:

1. Select the issuer from the API's configuration. If using an unverified `iss` claim as a routing hint, look up only within a registered issuer allowlist; never load metadata from arbitrary issuers.
2. Read the unverified header to extract `kid` and the declared algorithm.
3. Verify the algorithm belongs to the issuer/API allowlist.
4. Search for the matching `kid` in the issuer's JWKS cache.
5. If missing, perform a controlled single JWKS refresh from the trusted `jwks_uri`.
6. Check `kty`, `use`, `key_ops`, `alg`, and key size or curve against policy.
7. Verify the signature using the selected public key.
8. Validate claims such as `iss`, `aud`, `exp`, `nbf`, `iat`, token type, and required permissions.

```mermaid
flowchart TD
    A[Receive JWT] --> B[Read unverified header]
    B --> C{Algorithm in allowlist?}
    C -->|No| X[Reject token]
    C -->|Yes| D[Look up kid in cache by issuer]
    D --> E{Key found?}
    E -->|No| F[Bounded single JWKS refresh]
    F --> G{Exactly one matching key?}
    E -->|Yes| H[Check key type and intended use]
    G -->|No| X
    G -->|Yes| H
    H --> I[Verify signature]
    I --> J{Signature valid?}
    J -->|No| X
    J -->|Yes| K[Validate issuer, audience, time, and permissions]
    K --> L{Claims valid?}
    L -->|No| X
    L -->|Yes| M[Proceed to business authorization]
```

If no key is found or signature verification fails, the resource server must reject the token. Never skip verification simply because the JWKS endpoint is experiencing an error.

### 3.1. Sources for retrieving JWKS

`jwks_uri` can be configured directly in the resource server or retrieved from OpenID Connect/OAuth authorization server metadata at a known issuer. Discovery avoids hardcoding endpoints when the issuer supports the standard, yet metadata URLs and `jwks_uri` must remain bound to a trusted issuer.

Never let a token dictate the host, scheme, or port accessed by the resolver. Use HTTPS, verify TLS certificates, restrict hosts per configuration, and enforce egress policies. This also prevents the resolver from becoming an SSRF vector.

## 4. Public key caching and handling unknown `kid`

Do not fetch JWKS on every request. Resolvers typically cache the public key set and reuse it across verifications. Caching reduces latency, lowers load on the authorization server, and limits network dependency on the request path.

Caching requires clear policies:

- **Cache key:** issuer identifier combined with `kid`, or caching the entire JWKS per issuer.
- **TTL:** based on cache headers such as `Cache-Control: max-age`, `Expires`, or a bounded internal policy.
- **HTTP validators:** support `ETag`/`If-None-Match` or `Last-Modified` if provided by the issuer to reduce refresh load.
- **Refresh coordination:** multiple requests encountering a new `kid` trigger only one refresh (single-flight), preventing stampedes.
- **Timeouts and retries:** configure timeouts, bounded backoff retries, and limits; never retry infinitely on the request path.
- **Stale policy:** define whether previously cached keys may continue being used when the JWKS endpoint is temporarily unreachable, within approved time and risk limits.
- **Memory bounds:** limit JWKS size, key count, and cache entries to avoid abnormal resource consumption.

### 4.1. Encountering a `kid` absent from the cache

A new token may be signed with a freshly rotated key before the resource server refreshes its JWKS. The resolver should:

1. Check the cache by issuer and `kid`.
2. If not found, check the last refresh timestamp and use a single-flight mechanism to refresh JWKS.
3. After refreshing, look up `kid` again and validate key attributes.
4. If still missing or if duplicate keys share the same `kid`, reject the token.

Never refresh JWKS unboundedly on every unknown `kid`. An attacker can send thousands of tokens with random `kid` values to trigger a request storm against the issuer or exhaust resolver resources. Apply per-issuer refresh rate limits, cooldowns, concurrency limits, and record an `unknown_kid` metric.

### 4.2. When the JWKS endpoint is temporarily unavailable

If the cache already holds previously verified public keys, some systems may continue verifying tokens using cached keys within a defined stale window. This decision balances availability against key revocation speed. If a key was just compromised, continuing to trust an old cache is dangerous.

Thus, stale policies must align with sensitivity, token lifetime, and the ability to receive emergency revocation signals. For a previously unseen `kid`, no trusted public key exists for verification, so the token must be rejected. Never use a default key or fetch keys from another source to "rescue" a request.

## 5. Zero-downtime key rotation process

Scheduled rotation requires an overlap period so the issuer and all resource servers transition sequentially. Suppose `K_old` is currently signing tokens and `K_new` is the successor key.

1. **Generate the new key securely.** Generate `K_new` in KMS/HSM or a key management service. Grant signing permission to the issuer, assign a unique `kid`, and store metadata on algorithm, purpose, creation time, and status.
2. **Publish the new public key.** Add the public JWK of `K_new` to the JWKS while `K_old` remains present. Never publish private material.
3. **Wait for propagation.** Give resource servers enough time to refresh JWKS and discover the new `kid`. Wait time must account for cache TTLs, distribution lag, multiple regions, and low-traffic consumers.
4. **Switch signing to the new key.** The issuer begins signing new tokens with private key `K_new` and sets the matching `kid` in the header. Resource servers keep `K_old` to verify previously issued tokens.
5. **Maintain overlap.** Keep the old public key in the JWKS at least until all tokens signed by `K_old` have expired, plus clock skew and a policy safety margin. If tokens have varying TTLs, calculate based on the longest-lived token issued before the signing switch.
6. **Remove the old key.** After the overlap ends and verification confirms no valid tokens depend on `K_old`, remove the old public JWK from the JWKS. Retain metadata/audit logs of the retired key per key management policy.

Example timeline:

```text
T0       T1             T2                 T3
|--------|--------------|------------------|
Create   Publish Knew   Start signing Knew  Kold tokens expire
Knew     Kold + Knew    Keep Kold to verify Remove public Kold
```

`T1` to `T2` must be long enough for verifiers to pick up the new key. `T2` to `T3` must cover the remaining lifetime of tokens signed with the old key. Never remove the old public key immediately upon switching signing keys, because older tokens may still be valid.

### 5.1. Calculating overlap duration

Suppose access tokens have a maximum TTL of 10 minutes, allowed clock skew is 60 seconds, and the issuer stops using `K_old` at `T2`. The old public key must be retained at least until after the last issuance with `K_old` plus 10 minutes and 60 seconds, plus an operational buffer. If longer-TTL tokens exist or tokens are issued across multiple issuers/regions, use the true maximum across all flows.

Do not calculate overlap solely from when rotation started. Determine when the issuer actually stopped signing with the old key, token TTL configurations across all flows, and clock drift across systems.

### 5.2. Rollback if scheduled rotation encounters issues

If verifiers have not yet received `K_new`, signing key switchover can be paused or rolled back to `K_old` provided the old key remains safe and published. Never roll back to a key suspected of compromise. During rollback, keep both public keys as planned, investigate cache/distribution issues, and retry switchover only once verifiers are ready.

## 6. Emergency rotation when a private key is compromised

Scheduled rotation differs from compromise response. If a private key is leaked, assume an attacker can forge tokens with the corresponding `kid`. Waiting for old tokens to expire is not enough.

Response steps may include:

1. **Stop signing immediately with the affected key.** Revoke key usage permissions in KMS/HSM and lock associated workloads or credentials.
2. **Generate and publish a replacement key.** Create a new key, publish its public JWK, and switch the issuer to sign with the new key.
3. **Reject the compromised key.** Remove the key from JWKS and/or broadcast a denylist signal by `issuer + kid` to resource servers. If the same public key could appear under multiple `kid`s, also identify it by key material thumbprint/fingerprint to prevent aliases from bypassing the denylist. Removing from JWKS alone may not take immediate effect because verifiers may still cache it.
4. **Invalidate caches.** Trigger emergency invalidation or refresh across regions, gateways, and services; track confirmations that the new policy has been applied.
5. **Handle already-issued tokens.** Consider short TTLs, token introspection, denylists, or revoking sessions/token families depending on architectural capabilities. With self-contained JWTs, resource servers will not automatically know a token was revoked without supplemental signals.
6. **Investigate impact scope.** Determine when the key may have been exposed, which forged tokens were used, and which APIs/data were accessed; revoke related credentials and record audits.

During an incident, prioritize rejecting the compromised `kid` even if it briefly disrupts authentication. Availability must never be used as an excuse to keep accepting potentially forged signatures.

### 6.1. Limitations of removing a key from JWKS

Verifiers may be caching the old public key until its TTL expires. Therefore, removing a JWK from the endpoint does not guarantee every API immediately stops trusting the key. Systems need emergency invalidation channels, `kid` denylists, bounded cache TTLs, and verification that all verifiers updated.

If immediate revocation requirements are very strict, consider opaque tokens/introspection or an extra token-status policy layer. Evaluate availability and cost of this dependency, as it places the authorization server on every request path.

## 7. Algorithms and validating key suitability

The resolver must never let the JWT header dictate algorithms arbitrarily. APIs must configure an algorithm allowlist—for example, accepting only RS256 or ES256 per internal standards. Never accept `alg: none`, weak algorithms, or confusion between HMAC and asymmetric signatures.

When selecting a JWK, check:

- `kid` matches uniquely within the current issuer's JWKS.
- `kty` is compatible with the allowed algorithm.
- `use` is `sig` if provided.
- `key_ops` permits `verify` if provided.
- JWK `alg`, if present, matches the configured algorithm.
- RSA modulus meets policy size; EC curve is allowed; key material is well-formed.
- The key is not on a revocation/denylist and the issuer remains trusted.

After signature verification, still validate `iss`, `aud`, `exp`, `nbf`, `iat`, and required claims. A valid `kid` does not replace claim validation. Never use ID tokens in place of access tokens; resource servers must enforce token type per the applicable profile.

## 8. Spring Security Resource Server configuration example

Spring Security Resource Server can use `NimbusJwtDecoder` with a JWKS URI to resolve public keys. The decoder selects keys by `kid` from JWKS and verifies signatures; the application must configure trusted issuer, audience, and accepted algorithms.

```java
@Configuration
public class JwtResourceServerConfiguration {

    @Bean
    JwtDecoder jwtDecoder() {
        String issuer = "https://identity.example.internal/";
        String jwksUri = "https://identity.example.internal/.well-known/jwks.json";
        String audience = "https://orders-api.example.internal";

        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(jwksUri)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator = token ->
            token.getAudience().contains(audience)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token", "Invalid audience", null));

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            issuerAndTime, audienceValidator));

        return decoder;
    }
}
```

This is a simplified configuration example; adjust packages/imports, Spring Security version, algorithms, and claims according to the real issuer. `jwksUri` must be a pre-configured trusted URL, never taken from the JWT header. With multiple issuers, map issuers to registered decoders and JWKS URIs rather than loading metadata from arbitrary issuers.

`JwtValidators.createDefaultWithIssuer` validates issuer and default framework rules; verify exact behavior for your library version. If the system requires `typ`, `client_id`, token use, or other claims, add corresponding validators. Audience configuration must match the resource server's exact identifier.

### 8.1. How does Spring Security handle rotation?

When the issuer publishes both `K_old` and `K_new`, the decoder can fetch the updated JWKS and use `kid` to select the corresponding public key. Once the issuer begins signing with `K_new`, verifiers must be able to retrieve that JWK. During the overlap window, older tokens continue verifying with `K_old`.

Specific caching, refresh, timeout, and unknown `kid` behavior depend on the Spring Security/Nimbus version and HTTP/JWK source configuration. Verify the exact behavior of your library version, set explicit timeout/cache policies, and test rotation scenarios; never assume all versions refresh or invalidate caches identically.

## 9. Operating the key lifecycle

Each key should have explicit metadata and lifecycle states:

| State | Meaning | Action |
| --- | --- | --- |
| `GENERATED` | Key was just created | Not yet used for signing; verify metadata and permissions. |
| `PUBLISHED` | Public key is in the JWKS | Wait for verifiers to pick up the key. |
| `ACTIVE` | Private key is actively used by issuer for signing | Monitor signing activity and KMS/HSM permissions. |
| `RETIRING` | Stopped signing new tokens, but public key still needed for old tokens | Retain in JWKS during overlap window. |
| `RETIRED` | Valid verification period has ended | Remove from JWKS per plan and retain audit metadata. |
| `REVOKED` | Key revoked due to compromise or policy violation | Block usage, broadcast revocation signal, and investigate. |

Do not confuse `RETIRED` with `REVOKED`: a retired key may still be needed briefly or archived for audit, whereas a revoked key must be rejected immediately under incident policy.

Good key management practices require:

- Inventory of issuer, key ID, algorithm, purpose, owner, creation date, activation date, and planned retirement date.
- KMS/HSM policies restricting who or which workload can sign, export, rotate, or revoke keys.
- Auditing for key creation, activation, deactivation, export, and deletion.
- Scheduled rotation calendar, expiring-key alerts, and emergency rotation drills.
- Separating keys across environments, issuers, and purposes; never reuse private keys across dev, staging, and production.
- KMS/HSM-appropriate backup/recovery procedures; protecting backups and recovery permissions.
- Access controls on modifying JWKS and discovery metadata so attackers cannot swap trusted public keys.

## 10. Common pitfalls when implementing resolvers and rotation

- **Publishing a new key only after signing tokens with it:** verifiers lack the public key and reject valid tokens.
- **Removing the old key immediately upon switching signing:** still-valid older tokens fail verification.
- **Keeping old keys forever:** expands the trust surface and complicates compromise response.
- **Omitting issuer from the cache key:** can mix up keys across two issuers.
- **Accepting `jku` or `x5u` from tokens:** creates SSRF risk and lets attackers supply verification keys.
- **Refreshing JWKS on every unknown `kid`:** easily abused to cause request storms.
- **Not restricting algorithms:** risks algorithm confusion or accepting unwanted algorithms.
- **Only removing the key from JWKS when compromised:** verifiers with cached keys can still accept forged signatures.
- **Putting private keys in JWKS or repositories:** completely destroys signing key confidentiality.
- **Skipping multi-region and cache testing:** some APIs receive new keys while others keep using old keys.
- **Confusing client secret rotation with JWT signing key rotation:** the two credential types have different scopes and distribution mechanisms.

## 11. Testing key rotation and public key resolvers

Testing must cover normal operation, overlap, new keys, old keys, and compromise scenarios.

| Scenario | Condition | Expected outcome |
| --- | --- | --- |
| Active key | JWT signed with `K_old`, `kid` in JWKS | Verifies successfully if claims are valid. |
| New key published | JWKS contains both `K_old` and `K_new` | Verifier retrieves both keys. |
| Signing switchover | New JWT has `kid=K_new` | Verifier refreshes/selects the right public key and verifies successfully. |
| Old valid token | JWT signed with `K_old` during overlap | Still verifies successfully. |
| Old expired token | JWT signed with `K_old` past `exp` | Rejected even though old public key remains present. |
| Timely removal of old key | JWKS holds only active keys | New tokens work; old tokens are no longer accepted per lifetime. |
| Unknown `kid` | Token contains an ID absent from JWKS | Bounded refresh, then rejects if still absent. |
| Duplicate `kid` | JWKS has multiple keys with same ID for one issuer | Rejects ambiguous match and raises alert. |
| Wrong algorithm/key type | Header or JWK violates allowlist | Rejects token. |
| Malicious `jku` header | URL points to unconfigured host | Resolver ignores header URL and makes no request to that host. |
| JWKS outage | Cache holds previously loaded valid keys | Follows stale policy; never accepts unverified new keys. |
| Emergency revoke | Compromised `kid` is denylisted | Rejects token as soon as verifier receives revocation signal. |
| Multiple regions | Caches in different regions refresh at different times | Rotation propagates and is confirmed within defined SLA. |
| Issuer collision | Two issuers share the same `kid` | Each issuer looks up keys only within its own JWKS. |

Include integration tests against a test JWKS server capable of changing key sets, cache headers, timeouts, `304` responses, removed keys, and unknown `kid`s. Tests must verify not only HTTP status codes, but also refresh counts, network side effects, cache durations, and rejection of revoked tokens.

## 12. Monitoring and handling key incidents

Monitor at minimum:

- Timestamps when keys are created, published, activated, retired, and revoked.
- Count of JWTs verified by `issuer` and `kid` in safe form.
- JWKS cache hits/misses, refresh successes/failures, refresh latency, and cache age.
- Count of tokens with unknown `kid`, duplicate `kid`, wrong algorithm, or wrong key type.
- Signature validation failures by issuer, route, and client; avoid logging full tokens.
- Key distribution status across regions/resource servers.
- Keys approaching rotation deadlines or anomalous certificate/key metadata.

When spikes in unknown `kid` occur, distinguish legitimate rotation, misconfigured issuers, and probing attempts. When private key compromise is detected, trigger emergency rotation, denylist `kid`, flush caches, and audit tokens accepted during the suspected exposure window.

Never log full JWTs, private keys, client secrets, or sensitive payloads. Log normalized `issuer`, `kid`, reason code, correlation ID, and timing metadata for investigation.

## 13. Design checklist for key rotation and resolvers

- [ ] Private signing keys stay only inside KMS/HSM or protected storage; resource servers receive only public keys.
- [ ] JWKS publishes only public JWKs and each `kid` is unique per issuer.
- [ ] `jwks_uri` comes from trusted configuration/discovery; issuer routing uses an allowlist, not JWT headers.
- [ ] Resolver caches per issuer with TTL, timeout, refresh coordination, and memory bounds.
- [ ] Unknown `kid` triggers only bounded refreshes; if still absent, the token is rejected.
- [ ] Enforce allowlists for algorithms, `kty`, `use`, `key_ops`, key size, and curves.
- [ ] Verify signature before trusting claims; continue validating issuer, audience, timestamps, and token type.
- [ ] Publish new public keys before starting to sign with new private keys.
- [ ] Retain old public keys until old tokens expire plus clock skew and safety margin.
- [ ] Maintain safe rollback procedures for scheduled rotation and separate emergency revocation procedures.
- [ ] Have cache invalidation/denylist mechanisms by issuer and key ID (or thumbprint when needed) for key compromise across all regions.
- [ ] Test overlap, unknown `kid`, JWKS outages, duplicate keys, wrong algorithms, and emergency revocation.
- [ ] Maintain key inventory, owners, rotation schedule, auditing, and lifecycle alerts.
- [ ] Logs/metrics support investigation without containing tokens or private key material.

Key rotation and public key resolvers are part of the token lifecycle, not merely swapping key files. When public keys are distributed before use, resolvers select keys from trusted issuers, caches are bounded, and old keys are removed only after an appropriate interval, systems transition smoothly while still verifying tokens accurately. When a key is leaked, denylists, cache invalidation, and emergency rotation stop resource servers from continuing to trust potentially forged signatures.
