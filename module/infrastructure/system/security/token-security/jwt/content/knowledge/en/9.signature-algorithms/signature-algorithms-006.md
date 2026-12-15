# Choosing an Algorithm Based on Key Distribution and Protection Models

## 1. Why Must Algorithm Selection Start from the Key Model?

In **Security - JSON Web Token (JWT)**, the signature algorithm defines how the issuer proves a token has not been tampered with and how the recipient verifies the signing source. Yet choosing an algorithm is not merely comparing SHA-256 against SHA-512 or picking a newer algorithm name. The most important decisions are **who must hold which secret, who has signing authority, who only needs verification authority, and across what trust boundaries keys are distributed**.

A JWT signed with HMAC, RSA, ECDSA, or EdDSA may use the exact same JWS format, yet their key governance models differ sharply:

- With **HMAC**, the signer and every verifier share one secret. Every verifier possesses the ability to mint valid tokens.
- With **asymmetric signatures**, the issuer retains the private key; verifiers only need the public key. The public key can be distributed broadly without granting signing authority.
- Across **RSA, ECDSA, and EdDSA**, signature sizes, key formats, library support, and operational requirements differ.

Therefore, start from the trust architecture and key lifecycle, and then pick an algorithm that satisfies security, interoperability, performance, and policy requirements.

This lesson belongs to the **Signature Algorithms** chapter of the **Security - JSON Web Token (JWT)** module. The material applies to JWT systems in general, independent of programming language or framework.

## 2. Define the Trust Model Before Choosing an Algorithm

### 2.1. Who Issues and Who Verifies Tokens?

Enumerate the components:

- **Issuer:** the system minting and signing JWTs.
- **Verifier/resource server:** API, gateway, or service verifying tokens.
- **Client:** application receiving and presenting tokens; typically should not hold signing keys.
- **Key distribution service:** source distributing public keys or secrets per policy.
- **Key management service:** where keys are generated, stored, rotated, revoked, and access-controlled.

Do not merely count services. Classify them by **trust boundary**. Two APIs inside the same organization operated by independent teams may carry different trust levels. An external partner should never automatically be considered inside the same trust boundary just because they need to verify tokens.

### 2.2. Separating Signing Authority from Verification Authority

Ask: if one verifier is compromised, could an attacker mint tokens accepted by other components?

- With HMAC, if the verifier extracts the shared secret, the answer is **yes**. They can compute valid MACs for arbitrary claims.
- With RSA/ECDSA/EdDSA, if the verifier holds only the public key, an attacker controlling that verifier does not inherently gain the ability to sign new tokens.
- If a verifier is granted permission to invoke a remote signing service, that permission still constitutes issuance authority and must be governed as a sensitive privilege.

This is the single most consequential architectural distinction when choosing between symmetric and asymmetric algorithms.

### 2.3. Blast Radius When a Key Is Compromised

A key shared across multiple issuers, environments, or tenants widens the blast radius:

- Compromise of a shared HMAC secret allows forging tokens for every verifier trusting that secret.
- Compromise of one issuer's private key affects tokens signed with that key, without necessarily affecting other issuers if keys are segregated.
- Exposure of a public key does not expose signing capability; however, substituting the public key source trusted by a verifier can trick the verifier into accepting an attacker's signatures.

Scope every key by issuer, token type, tenant, environment, and purpose. Never reuse one key everywhere just to reduce configuration work.

## 3. Comparing Algorithm Families by Key Distribution Model

| JWS Algorithm Family | Examples | Signer Key | Verifier Key | Who Can Create Signatures? |
| --- | --- | --- | --- | --- |
| HMAC | `HS256`, `HS384`, `HS512` | Shared secret | Same secret | Anyone knowing the secret |
| RSA PKCS#1 v1.5 | `RS256`, `RS384`, `RS512` | RSA private key | RSA public key | Party holding or authorized to use the private key |
| RSA-PSS | `PS256`, `PS384`, `PS512` | RSA private key | RSA public key | Party holding or authorized to use the private key |
| ECDSA | `ES256`, `ES384`, `ES512` | EC private key | EC public key | Party holding or authorized to use the private key |
| EdDSA | `EdDSA` | Ed25519/Ed448 private key | Corresponding public key | Party holding or authorized to use the private key |

### 3.1. HMAC: Simple Within a Small Trust Boundary

HMAC fits when:

- There is a single issuer or a small group of components sharing equal trust and authorized to sign.
- Secret distribution, storage, and rotation can be tightly controlled.
- Every verifier is acceptably trusted with token-minting capability.
- The integration profile requires or supports only HMAC algorithms.

Benefits include a simple structure, typically fast MAC operations, and no public/private key-pair distribution. However, every verifier must receive the secret. As the number of verifiers grows or spans independent organizations, sharing a secret expands the trust surface and risk.

**Do not choose HMAC merely because a token has few verifying services.** Evaluate whether those services are legitimately allowed to mint tokens if compromised.

### 3.2. RSA: Suitable When Public Keys Must Be Broadly Distributed

RSA cleanly separates signing authority from verification authority:

- The issuer retains the private key.
- Verifiers receive the public key.
- Public keys can be published via JWKS without exposing signing capability.

RSA enjoys broad ecosystem support and legacy integration. On the flip side, signatures are larger than common EC options; with 2,048-bit RSA, the binary signature is 256 bytes. Signing and verification have distinct performance characteristics that should be benchmarked under realistic load.

In JOSE, distinguish:

- `RS256/384/512`: RSASSA-PKCS1-v1_5.
- `PS256/384/512`: RSASSA-PSS with JWA-mandated parameters.

You cannot convert `RS256` to `PS256` simply by editing the header. Both sides must support the exact scheme and matching key configuration.

### 3.3. ECDSA: Compact Signatures, Requiring Nonce and Format Discipline

ECDSA enables verification with a public key and signing with a private key, producing smaller signatures than RSA at common configurations:

- ES256: P-256, 64-byte JWS signature.
- ES384: P-384, 96-byte JWS signature.
- ES512: P-521, 132-byte JWS signature.

Watch out for the ECDSA nonce. Reusing or generating weak nonces can expose the private key. Moreover, JWS mandates raw `R || S` signatures rather than ASN.1 DER. Systems need a JOSE library that handles conversions and range checks accurately.

ECDSA fits when compact signatures are desired and issuer/verifiers consistently support the curve, signature format, and key management.

### 3.4. EdDSA: Modern Design, Requiring Real-World Support Verification

In JOSE, `EdDSA` uses Ed25519 or Ed448:

- Ed25519: 32-byte public key, 64-byte signature.
- Ed448: 57-byte public key, 114-byte signature.

EdDSA produces deterministic signatures by standard design, avoiding the need for applications to generate a fresh ECDSA nonce per signature. Still, verify Ed25519 and Ed448 support individually across the protocol profile, JOSE library, crypto provider, KMS/HSM, gateways, and verifiers.

JWA uses `alg: EdDSA`; JWK uses `kty: OKP` and `crv: Ed25519` or `Ed448`. Do not assume every system supporting Ed25519 also supports Ed448 or supports EdDSA in JWS.

Example JWS header:

~~~json
{
  "alg": "EdDSA",
  "typ": "JWT",
  "kid": "issuer-ed25519-2026-11"
}
~~~

Example Ed25519 public JWK:

~~~json
{
  "kty": "OKP",
  "crv": "Ed25519",
  "kid": "issuer-ed25519-2026-11",
  "use": "sig",
  "alg": "EdDSA",
  "key_ops": ["verify"],
  "x": "<base64url-public-key>"
}
~~~

## 4. Decision Matrix by Key Distribution Model

| Deployment Model | Typically Suitable Direction | Rationale and Conditions |
| --- | --- | --- |
| One issuer and one verifier in the same trust boundary | HMAC or asymmetric signature | HMAC is simpler if the verifier is also allowed to sign; use asymmetric to separate authority |
| One issuer, multiple independent internal APIs | RSA, ECDSA, or EdDSA | Distribute public keys without sharing the private key |
| One issuer, multiple external partners | Asymmetric signature | Partners verify with public key without gaining issuance capability |
| Multiple independent issuers, one verifying API | Asymmetric signature with per-issuer key sets | Each issuer owns a distinct key pair; verifier binds keys to issuer |
| Multiple tenants needing isolation | Separate keys per tenant or issuer | Limits blast radius and cross-tenant impersonation |
| Legacy systems supporting only RSA PKCS#1 v1.5 | RS256/384/512 if allowed by policy | Compatibility; requires strict key management and allowlisting |
| Modern systems with full PSS support | PS256/384/512 | Use exact PSS profile and verify interoperability |
| Compact EC signatures needed | ES256/384/512 | Pick curve per JWA; handle raw R\|\|S and nonces properly |
| Wanting to use EdDSA | EdDSA | Enable only once entire profile, libraries, key store, and verifiers support it |

This is architectural guidance, not a mandatory algorithm list. The final choice also depends on profile, organizational policy, interoperability, cryptographic certifications, and data protection lifetimes.

## 5. Designing Key Distribution

### 5.1. Distributing HMAC Secrets

With HMAC, every signing and verifying party needs the exact same secret. Distribution must ensure:

1. The secret is randomly generated with appropriate entropy and meets algorithm length requirements.
2. The secret is transferred over protected channels exclusively to authorized components.
3. The secret is stored in a secret manager or equivalent secrets governance mechanism.
4. The secret is never written to source code, Git, logs, URLs, tickets, or broadly shared docs.
5. Secrets are segregated by environment, issuer, tenant, or purpose as required.
6. A synchronized secret rotation procedure and controlled transition window are established.

Never send secrets over email or casual chat for "quick setup." If an external verifier needs to verify without having issuance rights, do not distribute an HMAC secret to that party.

### 5.2. Distributing Asymmetric Public Keys

With RSA, EC, or OKP, an issuer can publish public keys via a **JSON Web Key Set (JWKS)**. Each JWK contains metadata suited to its key type:

| Key Type | `kty` | Key Fields |
| --- | --- | --- |
| RSA | `RSA` | `n`, `e` |
| ECDSA | `EC` | `crv`, `x`, `y` |
| Ed25519/Ed448 | `OKP` | `crv`, `x` |

Public keys are not secret, yet **authenticity of the key source is mandatory**. The verifier must know which issuer a JWKS belongs to via trusted configuration, verified discovery, or a trustworthy bootstrap mechanism.

Example distribution flow:

~~~text
1. Verifier is configured to trust issuer A.
2. Verifier fetches JWKS from the endpoint bound to issuer A.
3. Verifier validates source, TLS, caching, and key set structure.
4. Upon receiving a JWT, verifier looks up kid in issuer A's key set.
5. Verifier validates alg and key type before verifying the signature.
~~~

HTTPS protects the connection to the chosen endpoint, but does not solve picking the right issuer. Never allow an unauthenticated JWT to supply an arbitrary URL via `jku` or `x5u` and trigger the verifier to load keys from it.

### 5.3. Role of `kid`

`kid` is an identifier aiding selection of a key within an already-trusted key set. It is not proof that the key belongs to the issuer:

- Look up `kid` in the key set configured for the corresponding issuer.
- Bind the key to `alg`, key type, purpose, and token type.
- Never use `kid` directly as a file path, table name, or URL.
- Explicitly handle missing, duplicate, or not-found `kid` cases.

The same `kid` may be reused by another issuer; never resolve keys globally solely on the `kid` string.

### 5.4. Key Distribution Across Environments

At a minimum, segregate keys across:

- Development and test.
- Staging/pre-production.
- Production.
- Issuers or tenants with distinct trust boundaries.

If a test key is leaked, it must never be capable of verifying or signing tokens accepted by production. Never share the same HMAC secret or private key across multiple environments merely to simplify config.

## 6. Protecting Keys Throughout Their Lifecycle

### 6.1. Key Generation

Keys must be created using trusted cryptographic mechanisms:

- HMAC: random secret with adequate entropy; JWA minimums for HS256/384/512 are 32/48/64 bytes respectively.
- RSA: use a secure key generator; JWA mandates at least a 2,048-bit modulus for RS/PS.
- ECDSA: use the exact curve for ES256/384/512 and protect both private scalar and nonces.
- EdDSA: generate private seeds with secure randomness; confirm Ed25519/Ed448 support.

Never use memorable passwords, system names, self-generated UUIDs, timestamps, or hardcoded strings as HMAC secrets or private keys. The character length of a Base64 or hex representation is not the actual key length after decoding.

### 6.2. Storage and Usage Permissions

| Asset | Suitable Storage | Permissions to Control |
| --- | --- | --- |
| HMAC secret | Secret manager or MAC-capable HSM/KMS | Reading the secret or invoking MAC; either grants token-minting ability |
| RSA private key | HSM/KMS or protected keystore | Signing with exact key ID and exact algorithm |
| EC private key | HSM/KMS or protected keystore | Signing with exact curve and algorithm |
| EdDSA private key | HSM/KMS or EdDSA-capable keystore | Signing Ed25519/Ed448 per profile |
| Public key/JWKS | Authenticated public endpoint or config store | Read-only; protect integrity and provenance |

An HSM/KMS does not automatically guarantee secure configuration. Confirm the product supports the exact algorithm, key format, signing operation, access controls, audit logging, and rotation workflow. If private keys are non-exportable, the JOSE library must integrate with signing operations via key handles or an appropriate signing service.

### 6.3. Planned Key Rotation

A rotation procedure for asymmetric signatures:

1. Generate a new key pair and store the private key in a protected location.
2. Distribute the new public key to JWKS and verifiers.
3. Confirm verifiers have picked up the new public key.
4. Switch the issuer to signing new tokens with the new private key, setting the new `kid`.
5. Keep the old public key active while older tokens remain valid, plus allowed clock skew and refresh latency.
6. After the transition window, remove the old public key and dispose of or archive the old private key per policy.

With HMAC, all parties share the secret, so rotation requires coordinated updates across signer and verifiers. Two secrets may be supported concurrently during transition if the design permits, yet verifiers must know strictly which secret maps to each `kid`/issuer and never broaden acceptance arbitrarily.

### 6.4. When a Key Is Compromised

Upon signs of private key or HMAC secret compromise:

- Identify affected keys, issuers, tenants, environments, and tokens.
- Cease using or trusting the compromised key per the incident response plan.
- Create and distribute replacement keys; update verifiers.
- Revoke affected sessions/tokens using stateful checks, denylists, or re-authentication as appropriate.
- Audit logs to assess anomalous signing activity.
- Never continue trusting a compromised key merely because tokens signed with it have not yet expired.

With HMAC, any party knowing the secret could have minted forged tokens. With an asymmetric private key, an attacker can impersonate the issuer until verifiers stop trusting the corresponding key.

## 7. Binding Algorithms to Keys and Verification Policies

### 7.1. Verifier-Side Allowlist

Verifiers must determine permitted algorithms from **trusted configuration**, never letting the token dictate the algorithm. For example:

- One issuer is accepted only with RS256.
- Another issuer is accepted only with EdDSA/Ed25519.
- A migrating system may temporarily accept two specific algorithms during a controlled transition window.

Never enable every algorithm just to maximize compatibility. Configuration must bind:

1. Issuer and token type.
2. Permitted JWS algorithms.
3. Matching key type and curve/modulus.
4. Key ID and trusted key source.
5. Post-verification claims policy.

### 7.2. Never Mix Key Types

Algorithm families have distinct key types:

| Family | Key Type | Required Bindings |
| --- | --- | --- |
| HS | Symmetric secret | Dedicated HMAC secret; never treat a public key as a secret |
| RS/PS | RSA | RSA key, valid modulus, exact scheme |
| ES | EC | Exact curve and valid public point |
| EdDSA | OKP | Exact Ed25519/Ed448 and exact profile |

A classic bug is algorithm confusion: a verifier expects to use an RSA public key, yet allows the token to select HS and interprets the public key bytes as an HMAC secret. An attacker knowing the public key can compute the corresponding MAC. Prevention requires separating allowlists, key types, and per-issuer config; never infer verification mode solely from the header.

### 7.3. Signature Verification and Claims Validation Are Two Layers

Once the signature is valid, the verifier must still check:

- `iss`: valid and trusted issuer.
- `aud`: token meant for the current API/resource.
- `exp`, `nbf`: validity time window.
- `iat`: issuance time per policy.
- Token type, subject, scope/role, and access permissions.
- `jti`, session state, or revocation if required by the system.

A token with a valid signature yet wrong audience or expired timestamp must still be rejected. A signature does not grant authorization by itself.

Concise pseudocode for an asymmetric verifier:

~~~text
function verifyAsymmetricJwt(token, policy, trustedKeySet):
    (header64, payload64, signature64) = parseJwsCompact(token)
    header = parseProtectedHeader(BASE64URL_DECODE(header64))

    require header.alg in policy.allowedAlgorithms
    key = trustedKeySet.find(policy.expectedIssuer, header.kid)
    require key exists
    require key.algorithm == header.alg
    require key.type and key.curve_or_modulus match header.alg

    signingInput = ASCII(header64 + "." + payload64)
    require JOSE_VERIFY(header.alg, key.publicKey,
                        signingInput, BASE64URL_DECODE(signature64))

    claims = parsePayloadStrictly(payload64)
    require claims.iss == policy.expectedIssuer
    require policy.expectedAudience in claims.aud
    require currentTime is within claims validity window
    require token type and authorization policy pass
    return claims
~~~

This pseudocode generalizes across RSA, EC, and OKP families; `JOSE_VERIFY` must be a standard implementation of the allowlisted algorithm. HMAC follows a different key flow because the verifier requires the shared secret.

## 8. Factors Beyond the Key Model

### 8.1. Protocol and Library Compatibility

Before finalizing an algorithm, verify:

- Whether the JWT/JWS or OIDC profile permits the algorithm.
- Whether the issuer and all verifiers support the same algorithm and key format.
- Whether the JOSE library supports both sign and verify, or only one operation.
- Whether the crypto provider supports the exact curve, RSA padding, or HMAC.
- Whether JWK/JWKS correctly imports/exports `kty`, `crv`, `n`, `e`, `x`, `y`.
- Whether KMS/HSM can execute signing under the exact profile.
- Whether gateways, reverse proxies, middleware, and observability systems accept the tokens.

A library having cryptographic primitives does not guarantee JWS support. Likewise, a JOSE library supporting Ed25519 does not imply the production KMS supports Ed25519.

### 8.2. Policy and Certification

Organizational profiles or compliance mandates may restrict permitted algorithms, curves, key sizes, or crypto modules. If the environment requires an evaluated/certified module, verify the exact certificate, version, operating mode, and approved algorithm list.

Never assume that an RFC-standardized algorithm is automatically permitted in every compliance environment. Nor should you conclude that a library with a FIPS flag places every algorithm it implements inside the FIPS boundary.

### 8.3. Performance, Token Size, and Load

Compare using real measured data:

- Signing and verification time.
- Throughput and p95/p99 latency.
- Signature size and total JWT size.
- Remote KMS/HSM call overhead.
- JWKS fetch and cache overhead.
- Number of issuers, verifiers, and rotation frequency.

Signature length is one component of the token; payload, header, and Base64URL also contribute to size. With 2,048-bit RSA, the signature is 256 bytes; ES256 is 64 bytes; Ed25519 is 64 bytes. HMAC-SHA256 also yields a 32-byte MAC. Still, never choose an algorithm solely by size, because trust model and key policy matter more.

## 9. Illustrative Architectural Scenarios

### 9.1. A Single Internal Service

A small application has its issuer and verifier within one trust boundary. HMAC can be a simple choice if both sides are authorized to sign and the secret is well protected. If you want signing authority separated from verification from the start, use asymmetric signatures.

### 9.2. One Issuer Issuing Tokens for Many APIs

The issuer mints JWTs for Inventory, Billing, and Reporting. Each API only needs to verify:

- The issuer keeps the private key in KMS/HSM.
- APIs receive the public key via JWKS.
- Each API validates its own audience.
- APIs hold no private key and have no permission to invoke signing.

This model suits RSA, ECDSA, or EdDSA depending on support, policy, and performance.

### 9.3. Multiple Independent Organizations Verifying Tokens

One issuer emits tokens for multiple partners. With HMAC, every partner must hold the secret capable of signing. That hands token-minting power to external parties. Asymmetric signatures are generally more appropriate: the issuer keeps the private key, and partners receive the public key.

### 9.4. Multiple Issuers Sharing One API

An API accepts tokens from multiple issuers. Never use one shared secret or shared key that fails to distinguish source. Each issuer owns its own key set; the verifier:

1. Identifies the issuer from permitted configuration.
2. Selects the JWKS/key set bound to that issuer.
3. Binds `kid`, `alg`, key type, and purpose.
4. Verifies the signature.
5. Validates issuer and audience against API policy.

Never load JWKS from an arbitrary URL merely because an unauthenticated payload or header contains an `iss`/URL.

### 9.5. Multiple Tenants Needing Isolation

If each tenant is a security boundary, consider separate keys per tenant or per issuer. When one tenant is compromised, key segregation helps limit the ability to forge tokens for other tenants. The verifier must determine the tenant from a trusted source and bind the token to the exact tenant, rather than trusting a self-declared claim in the token alone.

## 10. Decision and Rollout Process

### 10.1. Selection Flow

```mermaid
flowchart TD
    A[Identify issuers and verifiers] --> B{Are verifiers allowed to sign?}
    B -->|Yes| C{Can shared secret be managed securely?}
    C -->|Yes| D[HMAC may be suitable]
    C -->|No| E[Evaluate asymmetric signatures]
    B -->|No| E
    E --> F{Do parties support same profile and key format?}
    F -->|No| G[Upgrade or pick governed compatibility option]
    F -->|Yes| H{Which algorithms does policy allow?}
    H --> I[Select suitable RSA / ECDSA / EdDSA]
    D --> J[Design key lifecycle and verifier policy]
    I --> J
    G --> J
    J --> K[Cross-test, rotation, and incident drills]
    K --> L[Deploy with monitoring]
```

### 10.2. Pre-Production Checklist

- [ ] Enumerated all issuers, verifiers, gateways, and integrating organizations.
- [ ] Defined trust boundaries and signing authority for every component.
- [ ] Assessed blast radius if each key were compromised.
- [ ] Chosen an algorithm permitted by profile and policy.
- [ ] Bound the algorithm to the exact key type and issuer.
- [ ] Generated keys from a secure randomness source at proper sizes.
- [ ] Protected private keys/secrets inside a key management system.
- [ ] Distributed keys via trusted channels and sources.
- [ ] Established `kid`, JWKS/caching, and a suitable rotation workflow.
- [ ] Verified the JOSE library, crypto provider, KMS/HSM, and gateways.
- [ ] Executed test vectors and cross signer-verifier tests.
- [ ] Executed negative tests for tampered tokens, wrong issuer, wrong audience, expired tokens, and disallowed algorithms.
- [ ] Established an incident response procedure for key compromise.
- [ ] Measured performance and token sizes under realistic load.

### 10.3. Recording Architectural Decisions

An algorithm selection decision should document:

| Item | Content to Record |
| --- | --- |
| Issuer | Identity and trust boundary |
| Verifier | List of APIs/gateways/partners |
| JWS algorithm | Permitted `alg` values |
| Key type | Secret, RSA, EC, or OKP |
| Key custody | Secret manager, KMS, HSM, or protection mechanism |
| Key distribution | Method for provisioning secrets or public JWKS |
| Rotation | Cadence, overlap, cache, and retirement |
| Compatibility | Profile, libraries, provider, gateway, KMS |
| Claims policy | Issuer, audience, expiry, token type, scopes |
| Incident response | How to invalidate keys and handle affected tokens |
| Evidence | Test vectors, cross-tests, benchmarks, and test results |

This decision record helps operations teams understand why an algorithm was chosen, which components must support it, and what is required when scaling the system.

## 11. Common Misconceptions

**"The strongest algorithm is always the best choice."** No selection exists apart from the trust model. An algorithm mismatched with key distribution or unsupported by verifiers breaks systems or leads to dangerous fallback configs.

**"Public keys are public so source authentication isn't needed."** False. Public keys need not be secret, yet the verifier must know which issuer they belong to and ensure they haven't been swapped.

**"Using HMAC is safer because the secret isn't public."** The secret must be distributed to every verifier. Every party receiving the secret gains signing capability; risk depends on party count and trust boundaries.

**"Using RSA/ECDSA/EdDSA eliminates key management."** False. Private keys still require generation, storage, access control, rotation, and revocation.

**"Having JWKS automatically makes rotation safe."** False. You must publish the new public key before signing with the new key, maintain proper overlap, cache cleanly, and retire old keys.

**"A valid signature is enough to accept a JWT."** False. You must check issuer, audience, expiration, token type, and permissions.

**"Increasing SHA-256 to SHA-512 solves every risk."** False. Overall strength also depends on key entropy, key protection, verifier policy, and the trust model.

## 12. Self-Check Questions

1. Why does HMAC grant signing capability to every verifier holding the secret?
2. In a system with multiple independent partners, what key distribution problem do asymmetric signatures solve?
3. When is HMAC a reasonable choice, and what trust condition must hold?
4. Distinguish RS256 from PS256, and ES256 from EdDSA in terms of key type and signature format.
5. Why can public keys be distributed widely while the JWKS source must still be authenticated?
6. Does `kid` prove a key belongs to the issuer? Which attributes must the verifier bind it to?
7. If an HMAC verifier is compromised, how does the blast radius differ from a verifier holding only an RSA public key?
8. Which layers must be verified before enabling EdDSA in production?
9. Why does rotation need an overlap window, and why does key compromise require separate handling?
10. Beyond the signature, which claims and policies must be checked before granting access?

## 13. Standards and References

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104), HMAC principles.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS Compact format and signing input.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), JWK/JWKS and key metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518), HS, RS, PS, ES algorithms and JWA parameters.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), JWT structure and registered claims.
- [RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://www.rfc-editor.org/rfc/rfc8032), Ed25519 and Ed448.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037), EdDSA and OKP in JOSE.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), recommendations on algorithm selection, key management, and token verification.
