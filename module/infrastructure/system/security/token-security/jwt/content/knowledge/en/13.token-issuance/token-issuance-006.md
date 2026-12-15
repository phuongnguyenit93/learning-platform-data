# Selecting Signing Keys and Attaching kid per Key Management Rules

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Token Issuance. This content applies to JWT systems in general, independent of programming language, library, or framework.

## 1. Why Does Signing Key Selection Matter?

JWTs are typically transmitted across multiple components: the issuer creates the token, the client forwards the token, and the resource server verifies the token. For JWS-signed JWTs, the signature protects integrity and lets recipients verify that the token was signed with the corresponding key. Therefore, the trustworthiness of a JWT depends directly on **the signing key, the signing algorithm, and how recipients select the verification key**.

If the issuer signs with the wrong key, an exposed key, or the recipient selects the wrong key, claims such as `iss`, `sub`, `aud`, `exp`, and `scope` can be falsely trusted. A successfully verified signature is meaningful only when the verification key is bound to a trusted issuer and an allowed algorithm.

In JOSE, `kid` (Key ID) is a parameter in the **protected header** that helps recipients identify which key in a trusted key set can be used to verify the signature. `kid` is a key-selection hint, **not proof of key trustworthiness** and not a registered claim in the payload.

Four decisions must be separated:

1. **Algorithm:** which class of signature algorithms is allowed by the profile and participating parties?
2. **Signing key:** which specific key belongs to the issuer and is still permitted for use?
3. **Key identifier (`kid`):** how do recipients look up the corresponding key?
4. **Key lifecycle:** through what process are keys generated, distributed, activated, rotated, retired, revoked, and destroyed?

## 2. Choosing an Appropriate Key Model

There are two common classes of signature algorithms for JWS: symmetric shared-secret algorithms and asymmetric key-pair algorithms.

| Model | How It Works | Advantages | Risks / Limitations |
| --- | --- | --- | --- |
| Symmetric (e.g., HS256) | Issuer and all verifiers share the same secret | Good performance, simple management with few components | Any verifier holding the secret can forge signatures; hard to restrict to verify-only access |
| Asymmetric (e.g., RS256, PS256, ES256, EdDSA) | Issuer signs with private key; recipients verify with public key | Public key can be distributed widely without granting signing capability | Requires managing key pairs, metadata, rotation, and proper public key distribution |

### 2.1. When to Use Symmetric Keys?

With HS256, the same secret is used to generate and verify HMACs. Every component holding the secret can create valid tokens. This model may fit when the issuer and verifiers reside in a small trust domain with centralized secret management and no need to separate signing privileges from verification privileges.

When multiple independent APIs or organizations must verify tokens, sharing the same secret expands the blast radius: one compromised verifier can forge JWTs accepted by all other verifiers. Never use weak secrets, passwords, memorable strings, or default configuration values as HMAC keys. The secret must have sufficient entropy and be stored and rotated like a cryptographic key.

### 2.2. When to Use Asymmetric Keys?

With RS256, PS256, ES256, or EdDSA, the issuer holds the private key to sign; resource servers only need the public key to verify. This model is usually appropriate when there are many verifiers or when issuing and verification privileges must be strictly separated.

- The private key must remain under the issuer's control and be tightly protected.
- The public key can be distributed via JWKS or trusted administrative channels.
- Verifiers must not be able to derive the private key from the public key.
- If a verifier is compromised, an attacker cannot use the public key alone to generate valid signatures.

### 2.3. Choosing Algorithms from Profile and Policy

Algorithms must be agreed upon between the issuer and verifiers per the token profile. For example:

| JWS Algorithm | Cryptographic Family | Notes |
| --- | --- | --- |
| HS256 | HMAC with SHA-256 | Uses a sufficiently strong shared secret; every verifier holding the secret has signing capability |
| RS256 | RSA PKCS#1 v1.5 with SHA-256 | Broad compatibility; requires appropriate key size and RSA policy |
| PS256 | RSA-PSS with SHA-256 | Uses PSS padding; ensure all parties support the same profile |
| ES256 | ECDSA on P-256 with SHA-256 | JOSE signature has a fixed format; check support and encoding rules |
| EdDSA | EdDSA family, typically Ed25519 per suitable config | Modern design; check library and profile support |

No single algorithm fits every system. Selection should be based on current standards, ecosystem support, interoperability requirements, performance, and organizational cryptographic policy.

**Never let the request or JOSE header dictate the algorithm.** The issuer configures an algorithm allowlist and binds each algorithm to permitted key types. The verifier also maintains its own allowlist; never accept an algorithm solely because the token declares it in the `alg` field.

Never use `none` for tokens requiring signature verification. Never downgrade to another algorithm when verification fails. Never allow arbitrary switching between symmetric and asymmetric algorithms, because interpreting the same key material differently can lead to algorithm confusion.

## 3. Selecting and Protecting Signing Keys

### 3.1. Private Keys Must Remain Under the Issuer's Control

A signing key is a high-value security asset. Anyone or any service authorized to use the private key can mint JWTs with any claims within what verifiers accept. Therefore, grant key usage permissions only to authorized token-issuing components.

Protection principles:

- Prefer dedicated key stores, HSMs, or Key Management Services (KMS) when risk level and infrastructure permit.
- Restrict signing permissions by service identity, environment, issuer, and purpose; verifiers receive only public keys in asymmetric models.
- Never embed private keys or secrets in source code, container images, public config files, logs, repositories, or client applications.
- Protect backups, replicas, and recovery procedures; key backups must have access controls and auditing equivalent to active keys.
- Enforce least privilege, strong authentication for administrative operations, and appropriate approvals for sensitive actions.
- Audit who/what used the key, when, the key identifier, and purpose; never log key material.
- Isolate keys by environment and security domain. Never use production keys for testing.

### 3.2. Selecting Keys by Algorithm and Purpose

A key must be compatible with the chosen algorithm and marked for the appropriate signing/verification purpose. When using JWK, fields such as `kty`, `use`, `key_ops`, `alg`, and key parameters must be consistent:

- `kty` specifies the key type (RSA, EC, OKP, or oct).
- `use` may indicate whether the key is for signatures (`sig`) or encryption (`enc`).
- `key_ops` describes permitted operations, such as `sign` or `verify`.
- `alg` can bind the key to an intended algorithm when the profile/metadata uses this field.
- EC/OKP keys must use the exact curve and parameters matching the algorithm.

These metadata fields support consistency checks; they do not replace trust configuration. For symmetric JWKs, the `k` field holds the secret and must never be published in a public JWKS.

### 3.3. Separating Signing Keys from Encryption Keys

JWS signing keys and JWE encryption keys serve different purposes:

- Signing keys create/verify signatures, protecting integrity and issuing origin.
- Encryption keys protect confidentiality of JWE contents.

Do not use the same key for both purposes unless an explicit cryptographic design and policy permit it. Never place private keys or secrets inside a JWT payload. Signing does not encrypt content: standard JWS payloads are readable.

## 4. What Is kid and How to Attach It

`kid` is an optional parameter in the JOSE header, defined to indicate the corresponding key in a key set. It is not in the payload and is not a secret.

Example decoded header of a JWS:

~~~json
{
  "alg": "RS256",
  "kid": "signing-2026-03",
  "typ": "JWT"
}
~~~

Where:

- `alg` declares the JWS signing algorithm.
- `kid` helps the recipient select the corresponding public key in the trusted key set.
- `typ` can indicate the content/token type per profile and must be handled according to policy.

`kid` should be a short string, stable throughout the key's lifecycle, containing no secrets, personal data, or sensitive internal details. Random IDs or versioned IDs per key-management rules can be used. Avoid values that can change while the key stays the same, as that complicates caching and operations.

### 4.1. Rules for Setting kid

Practical rules:

1. Each signing key has a distinct `kid` within the issuer/key set scope.
2. Do not reuse a `kid` for a different key while old tokens may still be verified or old metadata may still be cached.
3. When rotating keys, generate a new `kid`; never change key material while keeping the same `kid` if doing so prevents recipients from distinguishing the two versions.
4. Define a clear charset and length; disallow control characters or injection-prone strings in `kid`.
5. `kid` must never be used directly as a filename, query, URL, or uncontrolled path.
6. Attach `kid` to the protected header before signing so the header is integrity-protected by the signature.

There is no requirement that `kid` be a UUID or contain a timestamp. What matters is that it stably identifies a key within a trusted key set and causes no ambiguity during transition windows.

### 4.2. kid Does Not Create Trust

The JOSE header is read before signature verification to choose a candidate key. Therefore, the initial header is completely **untrusted data**. The verifier may only use `kid` as a lookup index into the key set configured as trusted for the corresponding issuer.

Do not do the following:

- Do not treat `kid` as a URL to download keys.
- Do not concatenate `kid` into arbitrary file paths or queries.
- Do not trust `jku` or `x5u` fields from tokens to fetch arbitrary JWKS/certificates.
- Do not accept a key solely because `kid` matches; still validate key type, algorithm, issuer, purpose, and signature.
- Do not allow tokens to arbitrarily choose the issuer or JWKS source.

## 5. Publishing and Distributing Public Keys via JWKS

With asymmetric models, the issuer can publish current and upcoming public keys in a JSON Web Key Set (JWKS). A JWKS is a JSON object containing a `keys` array of JWKs. Verifiers retrieve the JWKS from an endpoint configured per issuer or another trusted channel.

Illustrative RSA public JWK:

~~~json
{
  "kty": "RSA",
  "use": "sig",
  "alg": "RS256",
  "kid": "signing-2026-03",
  "n": "base64url-modulus",
  "e": "AQAB"
}
~~~

The `n` and `e` values in this example are placeholders, not real usable keys.

A public JWKS contains only the public components of asymmetric keys. Never publish private exponents or secret parameters. For symmetric keys, never publish a JWK containing the `k` field on a public endpoint.

### 5.1. Binding JWKS to the Issuer

Verifiers must know in advance which issuers are accepted and which JWKS endpoint belongs to each issuer. In OpenID Connect/OAuth systems, discovery metadata may publish `jwks_uri`; verifiers must only use metadata retrieved via a configured trust process with TLS verification and issuer validation.

Never derive a JWKS URL by concatenating strings from an untrusted `iss` or fetching an endpoint self-declared by a token. The `jku` header field has no authority to override the verifier's trust configuration.

### 5.2. Caching and Updating JWKS

JWKSs are commonly cached to reduce load and latency. Caches should respect HTTP cache metadata or internal policies while supporting key rotation:

- Cache separately per trusted issuer and endpoint; never merge key sets from different issuers.
- Upon encountering an unknown `kid`, refresh the JWKS once per policy; rate-limit refreshes to prevent request floods.
- If refresh fails and no matching key is cached, reject the token; never try keys from another issuer.
- When a JWKS contains multiple keys, select the exact key by `kid` and verify matching metadata.
- Do not accept multiple distinct keys sharing the same `kid` in one key set if that creates ambiguous selection.
- Monitor cache update times, metadata fetch failures, and unusual unknown-kid spikes.

## 6. Securely Selecting the Verification Key

Verification must begin from configured trust policy:

1. Determine which token type/profile the resource server accepts.
2. Read the untrusted header/payload strictly for limited routing hints; never use claims to grant privileges before verification.
3. Select a candidate issuer from the registered issuer list.
4. Retrieve the trusted key set bound to that issuer.
5. Use `kid` to look up the candidate key; if absent, perform a rate-limited JWKS refresh.
6. Verify the key matches the algorithm allowlist, key type, purpose, and profile.
7. Verify the signature.
8. Once the signature is valid, check `iss`, `aud`, timestamps, token type, and required claims.
9. Only after all steps above use claims to make authorization decisions.

Flowchart:

~~~mermaid
flowchart TD
    A["Receive JWS"] --> B["Read untrusted header"]
    B --> C["Select issuer from trust configuration"]
    C --> D["Retrieve issuer's trusted JWKS"]
    D --> E["Look up candidate key by kid"]
    E --> F{"Exactly one matching key?"}
    F -- "No" --> X["Reject or rate-limit JWKS refresh"]
    F -- "Yes" --> G["Check alg, kty, use, key_ops"]
    G --> H["Verify signature"]
    H --> I{"Signature valid?"}
    I -- "No" --> X
    I -- "Yes" --> J["Check iss, aud, exp, typ, and profile"]
    J --> K{"Claims valid?"}
    K -- "No" --> X
    K -- "Yes" --> L["Proceed to authorization"]
~~~

**Never try every algorithm or every key sequentially until a signature matches.** That pattern creates avenues for algorithm confusion and increases processing cost. Allowed algorithms must be established first, then a key compatible with that algorithm selected.

## 7. Signing Key Rotation

Signing keys must be rotated periodically per policy or during security incidents. Proper rotation ensures the issuer begins signing with the new key while verifiers can still validate existing active tokens.

A standard process:

1. **Generate:** create a new key pair in KMS/HSM or a secure environment.
2. **Register:** assign a new `kid` and register the public key in JWKS/metadata.
3. **Pre-publish:** publish the new public key before signing with it, giving verifiers time to update caches.
4. **Activate:** switch the issuer to sign with the new private key; headers carry the new `kid`.
5. **Overlap:** retain the old public key in JWKS while tokens signed with the old key may still be valid.
6. **Retire:** stop publishing/using the old key after the acceptance window for old tokens expires and caches have updated per policy.
7. **Archive or destroy:** archive or destroy the key per compliance, audit, and recovery requirements.

The overlap window must account for **maximum token TTL, clock skew, JWKS propagation delay, and verifier cache lifetimes**. Removing the old public key too early causes valid issued tokens to be rejected. Keeping an old key active for too long increases exposure if it is compromised.

### 7.1. Illustrative Rotation Timeline

~~~text
T0            T1               T2                   T3
|-------------|----------------|--------------------|
Publish K2    Start signing    Old K1 tokens        Retire K1
in JWKS       with K2          still accepted       after expiry/cache
              kid=K2           using public K1      transition
K1 + K2       K1 + K2          K1 + K2              K2 only
~~~

This is an illustrative model. T0 must be early enough for verifiers to update; T3 happens only once all tokens signed with K1 can no longer be accepted under policy.

### 7.2. Handling Old Keys

After the issuer stops signing with an old key, verifiers still need the old public key to verify previously issued tokens. Do not confuse **stopping signing** with **immediately deleting the verification key**.

The old key can remain verify-only during the overlap period. The old private key should have its signing permission disabled after cutover, while being archived/destroyed per key management procedures. If a key has been compromised, emergency procedures may require removing the public key from the trust set immediately and accepting disruption to valid tokens.

## 8. Exposed or Suspected Compromised Key Incidents

If a JWT signing private key is exposed, an attacker can forge tokens with fabricated claims that verifiers will accept until the key is removed from the trust set or blocked otherwise. This is a far more severe incident than a single leaked token.

Response procedures should include:

1. **Containment:** stop using the suspected key; revoke signing permissions or isolate affected services/devices.
2. **Replacement:** generate a new key in a secure domain, assign a new `kid`, and update JWKS/metadata.
3. **Trust update:** distribute the new public key and purge the compromised key from trusted key sets with appropriate urgency.
4. **Token response:** evaluate rejecting tokens signed by the compromised key; revoking only a few `jti` values is insufficient because the attacker can mint arbitrary new tokens.
5. **Investigation:** determine exposure time, affected issuers, potentially forged tokens/audiences/scopes, and indicators of unauthorized use.
6. **Recovery:** restore service with the new key, verify verifiers have updated, and monitor verification errors.
7. **Audit:** record decisions, timestamps, key IDs, acting people/software, and outcomes; never log private keys.

If a key set is shared across multiple issuers or systems, the response scope becomes broader. Design key isolation per issuer, environment, and purpose to limit blast radius.

## 9. Pseudocode for Key Selection and JWT Signing

~~~text
function issueJwt(claims, issuerPolicy):
    algorithm = issuerPolicy.allowedSigningAlgorithm
    signingKey = trustedKeyStore.getActiveSigningKey(
        issuer = issuerPolicy.issuer,
        algorithm = algorithm
    )

    require signingKey.isActive
    require signingKey.permits("sign")
    require signingKey.algorithm == algorithm

    header = {
        "alg": algorithm,
        "kid": signingKey.keyId,
        "typ": issuerPolicy.tokenType
    }

    issuerPolicy.validateClaims(claims)
    return jws.sign(header, claims, signingKey.privateMaterial)
~~~

The issuer must retrieve the algorithm and key from trusted configuration. Private material should only be accessed through key-protection mechanisms; if KMS/HSM provides remote signing operations, the application does not need to export the private key into its memory.

Verification pseudocode:

~~~text
function verifyJwt(compactJws, verifierPolicy):
    untrustedHeader = parseProtectedHeader(compactJws)

    require untrustedHeader.alg in verifierPolicy.allowedAlgorithms
    issuer = verifierPolicy.resolveTrustedIssuerCandidate(compactJws)
    require issuer exists

    keySet = trustedJwksCache.get(issuer)
    key = keySet.findUniqueKey(untrustedHeader.kid)

    if key is absent:
        keySet = refreshTrustedJwksWithRateLimit(issuer)
        key = keySet.findUniqueKey(untrustedHeader.kid)

    require key exists
    require key.permitsVerificationFor(untrustedHeader.alg)

    verified = jws.verify(compactJws, key, verifierPolicy.allowedAlgorithms)
    require verified.signatureValid
    require verified.claims.iss == issuer.identifier
    require verifierPolicy.acceptsAudience(verified.claims.aud)
    require verifierPolicy.acceptsTokenType(verified.header.typ)

    return verified.claims
~~~

This pseudocode depicts trust boundaries, not a concrete API. In practice, use vetted JOSE/JWT libraries to handle serialization, signatures, algorithm checks, and formatting details. Pre-verification token parsing serves strictly to select candidate configuration/keys in a bounded way; never use unverified claims to grant privileges.

## 10. Common Mistakes and Prevention

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Sharing the same HMAC secret across multiple independent verifiers | Every verifier can forge tokens | Consider asymmetric signatures to separate signing from verification |
| Letting the client decide `alg` | Algorithm confusion or downgrade | Algorithm allowlists at both issuer and verifier |
| Selecting a key solely by `kid` without checking issuer | Key confusion across trust domains | Look up within the key set bound to the configured issuer |
| Fetching arbitrary `jku`/`x5u` from header | SSRF, loading untrusted keys | Use only configured JWKS endpoints or trusted metadata |
| Reusing `kid` for a new key too early | Caches may map to the old key | Assign a new ID and enforce a clear overlap period |
| Deleting the old public key right when rotation starts | Valid existing tokens get rejected | Keep verify-only until the acceptance window ends |
| Leaving a compromised key in the trust set | Forged tokens continue to be accepted | Emergency key revocation, rotation, and investigation |
| Publishing private keys in JWKS | Complete loss of signature protection | Publish public parameters only |
| Using a signing key for encryption | Violates purpose separation | Manage key purposes separately |
| Not rate-limiting JWKS refreshes on unknown kid | Exploitable for request floods | Rate limit, cache, and cap refreshes per issuer |

## 11. Signing Key Management Checklist

**Before issuance:**

- [ ] Token type/profile and signing algorithm are defined.
- [ ] Algorithm is in the allowlist and compatible with the key type.
- [ ] Key belongs to the right issuer and environment; status is active.
- [ ] Private key is protected by KMS/HSM or an equivalent risk-appropriate mechanism.
- [ ] Signing permission is granted only to the token-issuing component.
- [ ] `kid` is unique within the key set scope and attached to the protected header.
- [ ] Claims are validated against the profile before signing.

**For verifiers:**

- [ ] Trust only configured issuers and JWKS endpoints.
- [ ] `kid` is used solely to find a key within a trusted key set.
- [ ] Verify `alg`, key type, purpose, and signature.
- [ ] Never fetch keys from arbitrary URLs in headers.
- [ ] Unknown `kid` is handled with rate-limited refresh; reject if no matching key exists.
- [ ] Verify issuer, audience, timestamp, and token type claims after signature verification.

**Key lifecycle:**

- [ ] Processes exist for generate, register, pre-publish, activate, overlap, and retire.
- [ ] Overlap period covers maximum TTL, clock skew, and cache propagation.
- [ ] Incident response plan exists for compromised keys.
- [ ] Key store access auditing, monitoring, and reviews are in place.
- [ ] Secure backup/restore or destruction plan exists.

## 12. References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): protected header, JWS signatures, and the `kid` parameter.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JSON key model, `kid`, `use`, `key_ops`, and JWKS.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE signature and encryption algorithms.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and how JWT uses JWS/JWE.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): checking algorithms, keys, issuer, audience, and preventing JWT confusion.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE structure and the difference between encryption and signing.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): guidance on cryptographic key lifecycle, protection, and management.

**Remember:** The issuer must sign using a key under its control and for the proper purpose; verifiers must verify using keys retrieved from configured trust domains. `kid` helps select a key within that set—it does not establish trust and does not replace signature verification. Rotation, overlap, revocation, and incident response must be designed as an end-to-end key management workflow across the token lifecycle.