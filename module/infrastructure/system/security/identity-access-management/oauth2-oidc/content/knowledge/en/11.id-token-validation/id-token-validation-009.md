# Signing Keys, Key IDs, and JWKS Rotation

An ID token in OpenID Connect (OIDC) is typically a JSON Web Token (JWT) signed using the OpenID Provider's (OP) private key. The client verifies the signature using the corresponding public key. The provider publishes these public keys in a **JSON Web Key Set (JWKS)**, usually at the `jwks_uri` address obtained from verified Discovery metadata.

Each key in a JWKS may carry a **key ID (`kid`)** so the client can select the matching key for the JWT under verification. `kid` is solely a key-selection hint; it does not prove a token is trustworthy and does not replace checking the signature, issuer, audience, expiration, or OIDC claims. When a provider rotates signing keys, clients and resource servers must update their JWKS in a controlled way so they both accept valid tokens during the transition window and stop trusting keys that have been retired or compromised.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, signing key management ties directly into ID token validation, JWT access tokens, provider metadata, caching, and revocation capability. The principles below apply to web apps, SPAs, mobile apps, and services in general, independent of Java, Spring, or any specific framework.

## 1. Why Does an ID Token Need a Signature?

An ID token carries information about the issuer, subject, target client, and authentication context. The client must have a way to detect whether a token has been altered or crafted by an untrusted party. For a JWS-formatted ID token, the OP signs the header and payload with a private key; the client uses the corresponding public key to verify the signature.

The asymmetric key model typically has two parts:

- **Private signing key:** held exclusively by the OP or an authorized signing system. This key creates signatures for ID tokens.
- **Public verification key:** published so clients can verify signatures. Anyone holding the public key cannot derive the private key under appropriate algorithms and key sizes.

The private key must be strictly protected because anyone able to use it can mint tokens bearing signatures trusted by clients. Public keys may be distributed broadly, yet clients must retrieve them only from sources bound to a configured, trusted issuer.

### Distinguishing Signing Keys and Encryption Keys

A provider may publish multiple types of keys in a JWKS. Signing keys create/verify signatures; encryption keys encrypt/decrypt contents. Never use a key merely because it appears in the same JWKS. Clients must verify the key's intended use and attributes against the agreed profile.

For ID tokens signed with JWS, the client needs a signature verification key. If the provider uses encrypted ID tokens (JWE), the client may need a private key to decrypt, and then proceed to verify the signature if the token was signed and then encrypted. Decryption does not substitute for origin verification.

## 2. What Are JWK and JWKS?

A **JSON Web Key (JWK)** is a JSON structure representing a cryptographic key. A **JSON Web Key Set (JWKS)** is a JSON object containing a `keys` field holding one or more JWKs. Providers typically publish their JWKS at `jwks_uri` in OIDC Discovery metadata.

Abbreviated JWKS example for two RSA keys used for signature verification:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-2026-a",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-2026-b",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS_NEW",
      "e": "AQAB"
    }
  ]
}
```

The modulus values in this example have been replaced with placeholder strings and are not usable keys. During key rotation, the JWKS may contain both old and new keys simultaneously so clients can verify tokens signed with either key.

### Common JWK Attributes

| Attribute | Meaning | Verification Notes |
|---|---|---|
| `kty` | Key type, e.g., `RSA`, `EC`, `OKP` | Must match the configured algorithm |
| `kid` | Key identifier | Used to select a key in the right issuer's JWKS; not proof of trust |
| `use` | Intended use, commonly `sig` or `enc` | For signature verification, select only keys permitted for signing if this attribute is provided |
| `key_ops` | Permitted key operations | Must be compatible with the `verify` operation |
| `alg` | Algorithm bound to the key, if specified | Must match the allowlist and permitted token algorithms |
| `n`, `e` | Modulus and exponent components of an RSA key | Used to construct the RSA public key |
| `crv`, `x`, `y` | Curve and coordinates of an EC key | Curve must match the configured algorithm |
| `x` | Public key component of certain OKP types | Must verify matching `kty` and `crv` |
| `x5c` | X.509 certificate chain associated with the key | Trust only when the chain and certificate policy are verified per contract |

Not every JWK includes every attribute. Clients must follow the active JWK/JWS/OIDC profile and reject keys with the wrong type, wrong intended use, or incompatibility with configured algorithms.

## 3. What Is `kid` and How Is It Used?

`kid` (Key ID) is an identifier inside the JOSE header of a JWT/JWS that helps the verifier locate the matching key in a trusted key set. An example header may look like:

```json
{
  "alg": "RS256",
  "kid": "signing-2026-b",
  "typ": "JWT"
}
```

Upon receiving an ID token, the client can use `kid` to select the corresponding JWK from the JWKS fetched via `jwks_uri`. `kid` does not necessarily have global uniqueness; it is meaningful only within the corresponding key set/issuer context. Two different providers may use the exact same `kid` string for two different keys.

### What `kid` Does Not Prove

- `kid` does not prove the token was issued by a trusted issuer.
- `kid` does not prove the signature is valid.
- `kid` does not permit the client to look up keys from an arbitrary URL inside the token.
- `kid` does not tell whether the key is still active or revoked without corresponding trust/configuration information.
- `kid` does not replace checking `iss`, `aud`, `exp`, `nonce`, and other OIDC claims.

The JWT header is supplied by the sender and must be treated as untrusted input until the signature is verified. The client uses `kid` strictly as an index to locate a key in the JWKS of the issuer determined from trusted configuration/transaction state. Never automatically fetch `jku` or `x5u` from a JWT header; doing so can allow malicious tokens to make the client contact untrusted endpoints or cause SSRF.

If a JWKS contains multiple keys with duplicate `kid` values or a single matching key cannot be uniquely selected, the client should not guess. Reject the token and log a configuration/metadata error. Providers should ensure `kid` uniquely distinguishes concurrent keys within the same key set.

## 4. Trusted Sources for Fetching JWKS

Clients must not construct key URLs from `iss` inside an unverified token. Trust typically begins with a configured issuer or one chosen via a secure sign-in workflow:

1. The client identifies the issuer permitted for the application/tenant.
2. The client downloads OIDC Discovery metadata from a trusted source over HTTPS.
3. The client verifies that the `issuer` field in the metadata matches the configured issuer exactly.
4. The client reads `jwks_uri` from the verified metadata.
5. The client downloads the JWKS over HTTPS, verifies the TLS connection, and validates the data structure.
6. The client caches the JWKS per issuer, never sharing keys across different issuers.

In multi-provider systems, each issuer needs its own metadata, JWKS cache, client registration, and algorithm policy. Never read `iss` from an unverified token and use that value to fetch metadata/JWKS; that creates a flawed trust loop and opens the door to SSRF or token substitution.

### Do Not Fetch Keys from JWT Headers

JWT headers may contain `jku` (JWKS URL) or `x5u` (certificate URL). Clients must not automatically access these URLs unless an explicit trust profile, allowlist, and verification workflow exist. For standard OIDC, clients should use the `jwks_uri` obtained from the verified issuer's metadata.

Fetching URLs self-asserted by a token can cause the client to access internal addresses, cloud metadata services, or unexpected hosts. If a specialized system is required to support token-embedded key URLs, enforce strict restrictions on domain, scheme, port, DNS, redirects, and target networks, while binding the URL to approved issuer configuration.

## 5. Key Selection and ID Token Signature Verification Order

OIDC clients typically validate the ID token after exchanging the authorization code at the token endpoint. The key-related steps are:

1. Correlate the token response to the transaction already validated for `state` and PKCE.
2. Determine the issuer from trusted configuration/transaction state, not from an unverified payload.
3. Retrieve the cached JWKS corresponding to that issuer.
4. Read the JOSE header as untrusted data; inspect `alg`, `kid`, `typ`, and profile-relevant parameters.
5. Check whether the algorithm is in the allowlist configured for that issuer.
6. Select the JWK with matching `kid`, correct `kty`, `use`, `key_ops`, and `alg` when those attributes are present.
7. Verify the JWS signature using the selected public key.
8. If `kid` is not found, perform a controlled JWKS refresh and retry selection; if still no matching key exists, reject the token.
9. After signature verification succeeds, continue verifying `iss`, `aud`, `azp`, `exp`, `iat`, `nonce`, and mandatory OIDC claims.
10. Link the identity and create an application session only when every check succeeds.

```mermaid
flowchart TD
    A[Receive ID token] --> B[Determine issuer from trusted transaction]
    B --> C[Get issuer's cached JWKS]
    C --> D[Read alg and kid headers as untrusted data]
    D --> E{alg in allowlist?}
    E -- No --> X[Reject token]
    E -- Yes --> F[Find JWK by kid and key attributes]
    F --> G{Matching key found?}
    G -- No --> H[Bounded JWKS refresh]
    H --> F
    G -- Yes --> I[Verify signature]
    I --> J{Signature valid?}
    J -- No --> X
    J -- Yes --> K[Check iss, aud, exp, nonce, and claims]
    K --> L{All checks pass?}
    L -- No --> X
    L -- Yes --> M[Accept ID token and create session]
```

A valid signature confirms only that the token has not been tampered with and was signed using the private key corresponding to the selected public key. It does not by itself prove the token is meant for the current client or that the user is authorized to access a resource. Claims and authorization policies must still be evaluated separately.

## 6. Signing Algorithms and Preventing Algorithm Confusion

OIDC Discovery metadata advertises ID token signing algorithms supported by the provider, such as `RS256` or others per configuration. The client must maintain an allowlist of accepted algorithms for the issuer and client registration. Never accept an algorithm solely because the JWT header asserts it.

Key principles:

- Reject `alg: none` in standard ID tokens.
- Do not automatically accept new algorithms merely because the provider begins advertising them or a JWT header names them.
- Ensure key type matches algorithm: RSA keys for RSA algorithms, EC keys with the matching curve for EC algorithms, OKP keys with the matching curve for corresponding algorithms.
- Do not confuse asymmetric signatures with symmetric MACs; never use a public key as a shared secret.
- Inspect JWK `use`, `key_ops`, and `alg` when provided.
- Treat algorithm changes as security configuration changes requiring approval and testing.

Algorithm confusion happens when a library or application lets an attacker dictate the algorithm and causes the system to reinterpret the same key material differently. An explicit allowlist, strict key-type matching, and a vetted JOSE library prevent this class of vulnerabilities.

## 7. JWKS Caching and When to Refresh

JWKS should not be re-downloaded on every request. Clients and resource servers typically cache JWKS to reduce latency and load on the provider. However, caches need a TTL and refresh mechanism to pick up new keys and drop retired keys.

### Per-Issuer Caching and HTTP Cache Policy

- Cache separately by issuer and environment; never mix staging JWKS with production or different tenants.
- Honor `Cache-Control`, `max-age`, `ETag`, and `Last-Modified` if published by the provider.
- Set a bounded default TTL if the provider does not supply explicit cache headers.
- Use conditional requests (`If-None-Match`/`If-Modified-Since`) where appropriate to reduce bandwidth.
- Track fetch timestamp, cache age, refresh results, and key set version.
- Atomically swap the cache only after the new JWKS has been validated; never let instances read a half-updated state.

### Encountering an Unknown `kid`

A provider may begin signing tokens with a new key before the current cache expires. When a client receives a token whose `kid` is absent from the cache, the client may perform a single JWKS refresh per policy. After refreshing:

- If a matching new key exists, continue validating the signature and claims.
- If `kid` is still absent, the key has the wrong type, or the algorithm is disallowed, reject the token.
- If the JWKS endpoint errors and no matching key exists in cache, signature verification cannot proceed; reject the token.

Never let every token with an unfamiliar `kid` trigger a JWKS fetch. An attacker can send floods of forged JWTs with random `kid` values to overload both provider and client. Enforce single-flight deduplication, rate limits, backoff, timeouts, and short-lived negative caching for nonexistent `kid` values.

### Negative Caching and DoS Protection

Negative caching records that a `kid` was not found during the most recent refresh. Its TTL must be short and bounded, since the provider could publish a new key shortly thereafter. Never cache negative results indefinitely. Also rate-limit refreshes per issuer and coalesce concurrent requests to prevent duplicate outbound queries.

## 8. Planned Key Rotation

Providers must rotate signing keys per key-management policy, usage lifetimes, algorithm upgrades, or operational requirements. Planned rotation typically uses an overlap period so clients can verify tokens signed with both old and new keys.

### Typical Rotation Sequence

1. **Generate new key:** the OP generates a new key pair in a trusted keystore; the private key is non-exportable if signing occurs inside an HSM/KMS.
2. **Publish public key:** add the new JWK to the JWKS with a new `kid` and appropriate attributes.
3. **Allow clients to update:** clients pick up the updated JWKS through periodic refreshes or upon seeing the new `kid`; caches hold both old and new keys.
4. **Switch signing:** the OP begins signing ID tokens with the new private key; JWT headers carry the new `kid`.
5. **Maintain overlap:** the OP keeps publishing the old public key while previously issued tokens remain valid and clients may need to verify them.
6. **Stop using old key:** once no valid tokens need the old key, the OP stops signing with it.
7. **Remove old key:** the OP drops the old key from the JWKS per plan; clients refresh caches and stop trusting the old key.
8. **Archive records:** record timestamps, approver, `kid`, algorithm, configuration version, and verification outcomes.

```mermaid
sequenceDiagram
    participant OP as OpenID Provider
    participant C as Client / Resource Server
    OP->>OP: Generate new key pair (kid-new)
    OP-->>C: JWKS contains kid-old and kid-new
    C->>C: Fetch and cache verified JWKS
    OP->>OP: Switch to signing ID tokens with new key
    OP-->>C: ID token carrying kid-new
    C->>C: Select new key and verify signature
    Note over OP,C: Overlap period; old tokens may still be valid
    OP->>OP: Stop signing with old key
    OP-->>C: JWKS drops kid-old after transition window
    C->>C: Refresh cache and stop trusting old key
```

### Determining the Overlap Period

The overlap window must be long enough so that:

- Clients have an opportunity to fetch the updated JWKS before the provider starts using the new key.
- Still-valid tokens signed with the old key can be verified until they expire per policy.
- Stale JWKS caches across instances refresh or reach TTL expiration.
- Minor clock skew and configuration propagation delays are accounted for.
- Different regions, tenants, and resource server systems have time to update appropriately.

There is no single fixed overlap duration for all systems. It must be derived from maximum token lifetime, cache TTL, token issuance/consumption timing, instance count, and revocation requirements. Removing the old key too early causes valid tokens to fail; keeping it too long extends the trust window for a key no longer needed.

## 9. Emergency Revocation When a Private Key Is Compromised

Planned rotation differs from incident response. If there is evidence or reasonable suspicion that a private signing key was exposed, an attacker could mint forged tokens with signatures valid under the public key currently trusted by clients. Simply generating a new key and waiting for cache TTLs to expire may not suffice.

Incident response steps typically include:

1. Confirm the `kid`, issuer, algorithm, and scope of systems using the suspected key.
2. Immediately stop using the compromised private key to sign new tokens.
3. Remove or mark the corresponding public key untrusted via the provider's emergency mechanism.
4. Force clients/resource servers to update their JWKS/trust caches early without waiting for normal TTLs.
5. Generate a new key in a trusted environment, publish the public key, and switch signing once clients can verify it.
6. Assess tokens signed during the exposure window, including both ID tokens and access tokens if they shared the key.
7. Identify sessions and tokens that may have been established from forged tokens; revoke sessions/refresh tokens and require re-authentication as needed.
8. Investigate key management infrastructure, access permissions, audit logs, and the root cause of the compromise.

When a key is compromised, the system may have to reject previously valid tokens signed by that key. This is an intentional trade-off to block forged tokens. Do not retain a compromised key merely to avoid requiring users to sign in again.

### Revocation Limits of Self-Contained JWTs

If clients/resource servers validate JWT signatures solely via a cached JWKS without online status checks, already-issued tokens may continue to be accepted until the key is purged from trust caches or the tokens expire. Removing a key from the provider's JWKS does not instantaneously remove it from every client's cache.

For emergency containment, you need rapid cache invalidation mechanisms, denylists/status checks by `jti` or issuer-specific key status if supported, introspection for opaque tokens, short-lived access tokens, and session invalidation workflows. Understand the limits of each mechanism; never claim a token is revoked if APIs can still validate it with a stale cached key.

## 10. Signing Key Lifecycle Management

Signing keys require a managed lifecycle and state tracking, not merely a private key file replaced during emergencies.

| Stage | Key Activities | Controls |
|---|---|---|
| Generation | Generate keys using a cryptographic RNG and approved algorithms | Use KMS/HSM where appropriate; record owner and purpose |
| Registration | Assign `kid`, publish public key in JWKS | Ensure distinct `kid`, accurate JWK attributes, and correct issuer |
| Active | Sign tokens using private key | Restrict signing permissions; audit operations and monitor anomalies |
| Transition | Publish new key and retain old key as needed | Monitor caches, token lifetimes, and instance updates |
| Deactivation | Stop signing with old key | Confirm no workloads remain on old key |
| Revocation | Remove key from trust on schedule or emergency | Refresh caches and assess affected tokens |
| Destruction/Archival | Destroy private key or retain records per policy | Keep no uncontrolled copies; preserve required audit trails |

### Protecting the Private Key

- Store private keys in a KMS, HSM, or keystore protected appropriately for the risk level.
- Restrict signing permissions by workload and role; separate key administration privileges from key-usage privileges where possible.
- Never commit private keys to source repositories or bake them into container images or distribution artifacts.
- Encrypt backups and restrict recovery access; control export/import procedures.
- Audit key creation, signing, rotation, permission changes, and revocation; never log private key material.
- Periodically test recovery, rotation, and revocation procedures in staging environments.
- Maintain emergency runbooks in case the KMS/HSM, admin accounts, or signing pipeline are compromised.

Even when a key is non-exportable from an HSM, invocation rights for signing operations must still be tightly controlled. An attacker does not need to read the private key if they can abuse the signing service to mint forged tokens.

## 11. When the JWKS Endpoint or Provider Is Unavailable

Failure handling depends on whether the client already holds a matching key in cache.

| Scenario | Safe Behavior |
|---|---|
| JWKS endpoint fails, but cache holds a matching, still-trusted key | May continue validating tokens within configured cache age/grace limits |
| Token carries a new `kid`, cache lacks the key, and JWKS is unreachable | Unable to verify signature; reject the token |
| `kid` is still missing after a successful refresh | Reject the token; never pick a similar-looking key or a key from another issuer |
| JWKS returns malformed JSON or invalid keys | Do not overwrite the last-known-good cache; alert and handle per policy |
| Metadata changes `jwks_uri` | Verify metadata and issuer before switching key sources |
| Provider performs emergency key revocation | Refresh trust cache early and stop accepting the revoked key |

Never bypass signature verification merely because the provider is experiencing an outage. If the cache holds a verified key, you may continue within policy bounds; if no matching key exists, reject the token. Last-known-good does not mean trusting stale keys indefinitely or ignoring signals that a key was compromised.

## 12. Multiple Issuers, Tenants, and Key Caching

An application may support multiple OPs, such as enterprise accounts across multiple tenants. Different issuers may happen to use identical `kid` values for completely different keys. Therefore, caches must be keyed by issuer (and tenant/client context if required by architecture), never by `kid` alone.

Example:

```text
Issuer A:
  kid = key-01 -> public key A

Issuer B:
  kid = key-01 -> public key B
```

Two identical `kid` values do not imply the same key. The client must select the JWKS according to the issuer bound to the transaction and verify the `iss` claim in the ID token. Never use a key fetched from issuer A to verify a token from issuer B or vice versa.

When an issuer changes, execute a dedicated trust-transition workflow. Never automatically onboard a new issuer or trust new keys simply because an endpoint responds successfully. Discovery metadata, `issuer`, `jwks_uri`, TLS, and algorithm policies must all be verified.

## 13. Monitoring and Auditing Key Operations

Secure operations require tracking both key changes and token verification behavior:

- Inventory of active, retiring, retired, and revoked `kid` values per issuer.
- Timestamps for generation, publication, signing start, signing stop, and removal from JWKS.
- JWKS cache age, latest refresh timestamp, and refresh success/failure rates.
- Count of tokens carrying unknown `kid` values, refreshes triggered by unknown `kid`, and key-not-found counts.
- Rates of signature failures, disallowed algorithms, mismatched key types, or invalid JWK attributes.
- Changes to `jwks_uri`, issuer, algorithms, and Discovery metadata.
- KMS/HSM usage counts, principals invoking signing, and anomalous permission errors.
- Token issuance and API access events during key rotation or revocation windows.

Logs may record the configured issuer, `kid`, algorithm, client ID, timestamp, outcome, and correlation ID. Never log private keys, access tokens, full ID tokens, or refresh tokens. If full tokens ever need inspection for incident forensics, enforce special protection workflows, strict access controls, and defined retention limits; by default, log sanitized metadata only.

## 14. Practical Example: Provider Rotating ID Token Signing Keys

An organization operates an OP issuing ID tokens with an RSA key. Clients fetch the JWKS at startup and cache it for the duration advertised by the provider.

1. The OP generates a new key and publishes a JWK with `kid=signing-2026-b` while keeping `signing-2026-a` in the JWKS.
2. Clients fetch the updated JWKS on schedule or upon encountering the new `kid`, verify the issuer, and atomically update their cache.
3. The OP begins signing new ID tokens with the private key corresponding to `signing-2026-b`.
4. Clients receive ID tokens with header `kid=signing-2026-b`, select the new public key, and verify the signature.
5. Older tokens carrying `kid=signing-2026-a` continue verifying during the transition window if their signatures and claims remain valid.
6. Once older tokens no longer need verification, the OP stops publishing the old key; clients refresh JWKS and drop the old key from cache.

If a client receives a token with `kid=signing-2026-c` and a JWKS refresh lacks that key, the client rejects the token. If the JWKS endpoint is temporarily down while the cache still holds `signing-2026-a`, the client can verify only tokens signed by that key within configured trust/cache limits. The client cannot infer or synthesize `signing-2026-c`.

If private key `signing-2026-a` is compromised, the OP must immediately stop signing with it and execute emergency revocation. Clients/resource servers must refresh trust caches early, reject tokens signed with the compromised key, and audit sessions/tokens issued during the exposure window.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Defense |
|---|---|---|
| Trusting `kid` without verifying the signature | Accepts forged tokens merely because the header names a key ID | Use `kid` only to select a key, then mandate signature verification |
| Fetching JWKS from arbitrary `jku`/`x5u` in the token | SSRF or verifying with attacker-controlled keys | Use `jwks_uri` from verified trusted issuer metadata |
| Caching solely by `kid` | Confuses keys across issuers sharing the same key ID | Partition cache by issuer and tenant context |
| Accepting any `alg` in the JWT header | Algorithm confusion or weak algorithms | Enforce an algorithm allowlist per issuer/client |
| Failing to check `kty`, `use`, `key_ops` | Uses keys of the wrong type or wrong intended purpose | Inspect JWK attributes before verification |
| Never refreshing on seeing a new key | Rejects valid tokens after provider key rotation | Perform bounded JWKS refresh on unknown `kid` |
| Fetching JWKS on every unknown `kid` | Enables DoS or amplifies provider outages | Single-flight coalescing, rate limiting, backoff, and short negative cache |
| Removing the old key too early | Previously issued valid tokens get rejected | Size overlap window based on token lifetime and cache TTL |
| Retaining the old key indefinitely | Extends trust window for unneeded keys | Schedule signing cutoff, JWKS removal, and cache update checks |
| Lacking an emergency revocation workflow | Forged tokens may remain accepted after private key compromise | Emergency rollover, forced cache updates, and token/session audit |
| Storing private keys in source code or images | Easy to copy and forge tokens | KMS/HSM, secret management, least privilege, and auditing |

## 16. JWKS Verification Implementation Checklist

- Is the issuer configured/registered from a trusted source and checked with exact comparison?
- Is `jwks_uri` obtained from verified Discovery metadata?
- Do metadata/JWKS downloads use HTTPS with TLS verification?
- Is the JWKS cache partitioned by issuer/tenant with an explicit TTL?
- Does the client select keys by `kid` within the right JWKS and verify `kty`, `use`, `key_ops`, and `alg`?
- Are signing algorithms restricted to an allowlist, rejecting `none` and algorithm confusion?
- Does the client verify the signature before trusting ID token claims?
- On an unknown `kid`, is refresh rate-limited, single-flighted, and bounded with timeouts?
- Does negative caching use a short TTL so new keys are not missed?
- Does the provider have a plan for publishing new keys, overlap windows, and retiring old keys?
- Does the overlap period account for token lifetime, cache TTL, clock skew, and rollout latency?
- Is there an emergency rollover workflow if a private key is compromised?
- Can trust caches be updated rapidly across all instances during emergency revocation?
- Are private keys protected in a KMS/HSM or appropriate keystore with audited signing access?
- Do logs capture `kid`, issuer, algorithm, and error details without exposing tokens or secrets?
- Are malformed JWKS, new keys, old keys, unknown `kid`, revoked keys, and multi-issuer cases tested?

## 17. Recommended Reference Standards

- **JSON Web Key (JWK) – RFC 7517:** JWK and JWKS structures.
- **JSON Web Signature (JWS) – RFC 7515:** signature format and verification workflow.
- **JSON Web Algorithms (JWA) – RFC 7518:** signature, MAC, and JSON Web encryption algorithms.
- **OpenID Connect Core 1.0:** ID token, signing algorithms, signature verification, and claims.
- **OpenID Connect Discovery 1.0:** OpenID Provider metadata and `jwks_uri`.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** token protection and modern OAuth configuration guidance.

Signing keys and JWKS are integral to the OIDC trust chain. Clients must fetch keys strictly from verified issuers, use `kid` to select compatible keys, validate algorithms and JWK attributes, and verify signatures before trusting claims. Planned rotations require a calculated overlap period; when a key is compromised, execute emergency revocation and flush trust caches to prevent forged tokens from remaining accepted.
