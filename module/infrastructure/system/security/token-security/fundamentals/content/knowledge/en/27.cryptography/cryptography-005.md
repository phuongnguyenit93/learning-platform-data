# Key length and algorithm policy

An OAuth 2.0/OIDC system can validate `iss`, `aud`, `exp`, and `scope` properly and still suffer severe security flaws if **signing keys are too weak, algorithms are selected inconsistently, or verifiers accept out-of-policy algorithms**. Conversely, using a 4096-bit RSA key or AES-256 **does not automatically** make tokens secure if an application skips audience checks, grants overly broad scopes, leaks bearer tokens, or lacks revocation mechanisms.

**Key length** describes key size, whereas **security strength**—the difficulty of the best known attack—depends on the algorithm family, mode, key generation, entropy, parameters, and usage. **Algorithm policy** is a testable rule set defining **which algorithms may be issued, which may be verified, which keys are trusted, what minimum parameters apply, and how weak algorithms are rotated out or retired**.

For example:

```text
Client requests API
        |
        v
Authorization Server signs JWT access token
  alg: PS256
  kid: key-2026-a
  private key: RSA 3072-bit, stored in KMS/HSM
        |
        v
Resource Server receives JWT
  - Resolve trusted issuer's JWKS (not URL from token header)
  - Allow PS256 under this access-token profile
  - Find registered public key by kid
  - Check RSA modulus length >= policy minimum
  - Verify JWS signature
  - Check typ, iss, aud, exp, scope, tenant and other policy
        |
        +-- any mandatory check fails -> DENY
        |
        v
  API authorization decision
```

Tokens may use **HS256** with a high-entropy HMAC secret inside a closed system, **RS256/PS256** with RSA keys, **ES256** with elliptic-curve keys, or **EdDSA/Ed25519** when supported by parties and policy. These options **cannot be swapped merely by changing the `alg` string in the JWT header**. The issuer and verifier must agree on algorithm, key type, key ID, issuer, token profile, and transition windows.

This lesson belongs to the **Cryptography** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Within module scope, we study trust models and lifecycles of JWT/opaque tokens, access/refresh tokens in authentication, authorization, and OAuth 2.0/OIDC; issuing, validating claims, scope/audience, storage, revocation, and preventing token theft or replay. This lesson focuses on **key length and cryptographic algorithm policy**, including Java/Spring verification and coordinating key rotation without breaking authorization boundaries.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **key size**, **entropy**, **security strength**, **signature length**, **hash length**, and **JWT length**.
2. Explain the roles of **HMAC (HS256)**, **RSA PKCS#1 v1.5 (RS256)**, **RSA-PSS (PS256)**, **ECDSA (ES256/ES384/ES512)**, and **EdDSA** in JWS.
3. State important JOSE thresholds/conditions—such as **HMAC HS256 minimum 256-bit key** and **RSA JWS at least 2048-bit modulus**—while recognizing organizations may mandate stronger baselines.
4. Design **algorithm allowlists** per issuer, token type, client/resource, and trust boundary; never let the JWT header dictate security policy.
5. Prevent **`alg=none`**, **HS256↔RS256 algorithm confusion**, wrong curves, key substitution, and untrusted `jku`/`x5u` fetches.
6. Understand **JWK/JWKS, `kid`, `kty`, `crv`, `use`, `key_ops`** and key rotation; distinguish key selection from key trust.
7. Distinguish **JWS signing**, **JWE encryption**, **AES-GCM/AEAD**, nonces/IVs, and IV-reuse risks.
8. Apply **key separation by purpose**, random key generation, secret manager/KMS/HSM, least privilege, rotation, and incident response.
9. Write guards and tests for **Java/Spring Security/Nimbus JOSE**, covering wrong algorithms, undersized keys, wrong issuer/audience, JWKS rotation, and revocation.
10. Plan controlled cryptographic upgrades when legacy providers/clients only support older algorithms.

## 2. First: signing, MAC, hashing, and encryption differ

| Mechanism | Purpose | Secret/key | Verifier | Examples |
| --- | --- | --- | --- | --- |
| **Hash** | Produce digest for integrity/data structures | Not necessarily keyed | Anyone can recompute | SHA-256 |
| **MAC / HMAC** | Authenticate integrity and origin among parties sharing **the same secret** | Symmetric secret | Anyone holding the secret can also create MACs | HS256 |
| **Digital signature** | Sign with private key, verify with public key | Asymmetric key pair | RS needs only the public key | RS256, PS256, ES256, EdDSA |
| **Encryption** | Keep content confidential from parties lacking decryption key | Symmetric or asymmetric/hybrid | Party authorized to decrypt | JWE, AES-GCM |
| **Authenticated encryption (AEAD)** | Encrypt and verify integrity of ciphertext and associated data | Symmetric key + nonce/IV | Party holding decryption key | A128GCM, A256GCM |

### 2.1. A hash is not a signature

Anyone can compute `SHA-256(payload)`. If a token merely pairs `payload` with an unkeyed public hash:

```text
payload = {"sub":"user-42","role":"reader"}
digest = SHA-256(payload)

Attacker can change:
payload = {"sub":"user-42","role":"admin"}
digest = SHA-256(new_payload)
```

The new digest matches the new payload yet **does not prove the payload came from the authorization server**. JWS requires a **policy-compliant MAC or digital signature**; `alg=none` likewise provides no integrity protection.

### 2.2. A signed JWS does not mean the payload is encrypted

A compact JWS JWT normally has three parts:

```text
BASE64URL(header) . BASE64URL(payload) . BASE64URL(signature)
```

Header and payload are **readable** by anyone holding the JWT string; base64url is encoding, not encryption. Avoid placing passwords, refresh tokens, API secrets, unnecessary sensitive data, or out-of-purpose PII in JWT access/ID tokens.

**Opaque tokens do not automatically stop theft either**: they are bearer credentials unless sender-constrained. Signing/encryption techniques and authorization policies solve different problems.

### 2.3. Encryption does not replace signature/policy

JWE can protect claim **confidentiality** via key management/AEAD. Yet an RS still needs to know **who created the token, which issuer is trusted, token type, audience, expiration, and permissions** per profile. Being able to decrypt a payload **does not grant administrative permissions**.

## 3. Key length and security strength are not identical

"Using a 256-bit key" may refer to **AES-256**, a **256-bit HMAC secret**, or an elliptic-curve key, each carrying very different security semantics.

### 3.1. Bit and byte units

```text
1 byte = 8 bits
16 bytes = 128 bits
32 bytes = 256 bits
48 bytes = 384 bits
64 bytes = 512 bits
```

When a policy states **HS256 key ≥256 bits**, it means **at least 32 bytes of HMAC key material with proper entropy and generation**, not "a 32-character user-chosen string." In ASCII text, 32 characters can still have very low entropy—such as repeating the letter `a`.

### 3.2. Public key size does not equal equivalent security bits

| Mechanism | Example parameter | Approximate security strength / notes |
| --- | --- | --- |
| AES | 128-bit key | ~128-bit brute-force key strength under proper model |
| AES | 256-bit key | ~256-bit brute-force key strength; does not mean the entire system achieves 256 bits |
| HMAC-SHA-256 | Sufficiently random secret, ≥256 bits per JWA for HS256 | Depends on entropy/key length and threat model; `HS256` does not make a weak password strong |
| RSA | 2048-bit modulus | ~112-bit classical security strength per common equivalence tables |
| RSA | 3072-bit modulus | ~128-bit classical security strength |
| RSA | 4096-bit modulus | Stronger than RSA-3072, **not 4096-bit security strength** |
| NIST P-256 ECDSA | ~256-bit curve | ~128-bit classical security strength |
| NIST P-384 ECDSA | ~384-bit curve | ~192-bit classical security strength |
| NIST P-521 ECDSA | ~521-bit curve | ~256-bit classical security strength |
| Ed25519 | Ed25519 key/curve | ~128-bit classical security strength |
| Ed448 | Ed448 key/curve | ~224-bit classical security strength |

These figures are **traditional design approximations for comparison**, not absolute guarantees; implementation quality, source entropy, side channels, key management, algorithm availability, and compliance goals determine policy.

### 3.3. 2048-bit RSA is not equivalent to AES-2048

RSA relies on the hardness of **integer factorization**, whereas AES is a symmetric block cipher. Thus a 2048-bit RSA key does not have 2048-bit security strength. Never directly compare the base64 length of a public key, signature length, or `n` in a JWK against AES key lengths.

### 3.4. Hash/signature length does not equal key length

`HS256` uses HMAC with SHA-256, which does not mean a secret derived via `SHA-256("password123")` is strong; hashing a guessable password still falls to offline dictionary attacks. `ES256` signs with ECDSA P-256 and SHA-256, not a "256-character key." `RS256` uses RSASSA-PKCS1-v1_5 with SHA-256, whereas `PS256` uses RSA-PSS with SHA-256 and JWA parameters; **same SHA-256 hash, different signature schemes**.

### 3.5. Quantum risk is a separate problem

RSA/ECDSA/EdDSA rely on classical cryptographic assumptions and face risks from sufficiently powerful quantum computers in the future. Transitioning to **post-quantum cryptography** requires specific algorithm choices, JOSE/protocol standards, and ecosystem support; **you cannot achieve post-quantum security merely by bumping RSA from 2048 to 4096 bits**. Long-term policies need **crypto agility** and replacement roadmaps, rather than inventing unverified `alg` identifiers.

## 4. Common JWS algorithms and key conditions

In JOSE, `alg` identifies the signing/MAC algorithm used for a JWS. **Header values must be validated**, never treated as commands dictating verifier behavior.

| JWS `alg` | Mechanism | Key/signature profile | Conditions and notes |
| --- | --- | --- | --- |
| **`HS256`** | HMAC SHA-256 | Shared secret | JWA requires HMAC key **≥256 bits** |
| **`HS384`** | HMAC SHA-384 | Shared secret | JWA requires key **≥384 bits** |
| **`HS512`** | HMAC SHA-512 | Shared secret | JWA requires key **≥512 bits** |
| **`RS256`** | RSA PKCS#1 v1.5 + SHA-256 | RSA private/public | JWA RSA modulus **≥2048 bits**; some newer policies prefer PS256 |
| **`RS384` / `RS512`** | RSA PKCS#1 v1.5 + SHA-384/512 | RSA pair | RSA modulus ≥2048 per JWA; policy may require higher |
| **`PS256`** | RSA-PSS + SHA-256 | RSA pair | RSA modulus **≥2048 bits** per JWA; exact hash/MGF/salt profile |
| **`PS384` / `PS512`** | RSA-PSS + SHA-384/512 | RSA pair | Validate exact PSS parameters per JWA; no arbitrary parameters |
| **`ES256`** | ECDSA + SHA-256 | NIST **P-256** | Curve must be `P-256`; do not check field size alone |
| **`ES384`** | ECDSA + SHA-384 | NIST **P-384** | Profile-compliant `P-384` curve |
| **`ES512`** | ECDSA + SHA-512 | NIST **P-521** | Curve `P-521`, not P-512 |
| **`EdDSA`** | Edwards-curve digital signature | Ed25519/Ed448 per JOSE implementation/profile | Enable when providers/clients/JOSE libraries support it and policy approves |
| **`none`** | Unsecured JWS | No signature | **Must not be accepted** for OAuth access/ID tokens needing authentication |

**The 2048-bit threshold is JWA's regulatory minimum for RSA, not the optimal target for every lifecycle.** For instance, an organization may require **RSA-3072** for new signing keys to reach ~128-bit classical strength while temporarily keeping RSA-2048 valid during an audited migration window. Never lower policy below JOSE/applicable standards merely to accommodate legacy tokens.

### 4.1. Do not pick solely "the strongest algorithm on paper"

Selection also depends on:

- **Issuer/RS profile:** which algorithms can the provider actually sign and verify?
- **Cryptographic assurance:** organizational policy, FIPS validation/platform support, HSM/KMS capabilities.
- **Trust boundary:** do multiple RSs need public-key verification, or is it a single closed service?
- **Operational cost:** larger RSA signatures, HSM throughput, key provisioning, rotation, library support.
- **Security strength and protection horizon:** short-lived tokens differ from signatures archived as evidence for years.
- **Migration compatibility:** how long will old tokens stay live, and what do verifiers currently allow?

Never force `EdDSA` onto an unsupported provider, or silently fall back from `PS256` to `HS256` when an HSM hiccups. **Algorithms must be pre-registered/approved**, with fallback permitted only along a policy-defined safe migration path.

## 5. HMAC: sufficiently long and high-entropy secrets

HMAC uses a **symmetric** key. Any holder of the secret can both **sign and verify**. This is convenient when AS and RS share the same trust boundary, yet expands risk if many APIs receive **the same HMAC signing secret**.

### 5.1. Example HS256 compliant with key length

```text
alg: HS256
key size: 32 bytes = 256 bits
key source: CSPRNG or KMS-generated random secret
key usage: JWS signature for a narrowly defined issuer/profile
storage: secret manager with least-privilege read access
```

At JWA's minimum for HS256, the secret must be **at least 256-bit key length**. Practically, it must also have **high entropy**: 32 zero bytes meet the length check yet offer zero secrecy.

### 5.2. Never use a password directly as an HMAC key

```text
BAD:
  secret = "12345678901234567890123456789012"
  secret = SHA256("CompanyName2026")
  secret = "change_me"
```

Guessable passwords or seeds let attackers test candidates offline and forge valid token signatures. **Never "upgrade" a weak password by hashing it once and using it as a signing secret.** For token signing, generate random keys from a **CSPRNG** or a trusted key-generation service.

### 5.3. HS256 across multiple resource servers

```mermaid
flowchart LR
    AS[Authorization Server] -->|Shares HS256 signing secret| R1[Orders API]
    AS -->|Shares HS256 signing secret| R2[Payments API]
    AS -->|Shares HS256 signing secret| R3[Profile API]
```

If **any RS** holding the same HMAC secret is compromised, an attacker can **mint valid MAC-protected JWSs** under that secret—not merely verify. When multiple RSs only need to verify AS tokens, **asymmetric signing** usually provides a better boundary:

```text
AS: keeps PRIVATE signing key
RS1/RS2/RS3: receive PUBLIC verification keys

Compromise of an RS's public verification key:
  does not by itself grant signing authority.
```

Asymmetric is not automatically foolproof if the AS private key leaks, RSs skip issuer/audience checks, or JWKS trust is misconfigured.

### 5.4. HS256 key rotation

When rotating HMAC secrets, verifiers must know which key is valid via `kid`/a secure key registry. With symmetric secrets, **every verifier holding the old key can also sign**, so distribution and cleanup of the old secret must be tightly controlled. In many environments, migrating from HS256 to PS256/ES256 reduces the risk of shared signing privileges.

## 6. RSA: modulus length, schemes, and policy

RSA is common in JWT/JWS because RSs need only the **public key**. An RSA JWK publishes `n` (modulus), `e` (public exponent), and `kid`; the AS protects the private key.

### 6.1. RSA 2048 vs. 3072 vs. 4096

| Modulus | Reference suitability |
| --- | --- |
| **1024 bit** | Unsuitable for modern OAuth token signatures; below JWA RSA minimum and too weak |
| **2048 bit** | Minimum RSA JWS size per JWA; ~112-bit classical security strength |
| **3072 bit** | Common choice when policy targets ~128-bit classical strength |
| **4096 bit** | Usable per policy, though heavier signing/key ops; does not mean 4096-bit security |

Never measure just the **PEM string** length or a raw modulus byte array that might include a leading zero byte. Parse a valid RSA key and check **`RSAPublicKey.getModulus().bitLength()`**.

### 6.2. `RS256` and `PS256` are not the same

`RS256` = **RSASSA-PKCS1-v1_5 using SHA-256**.

`PS256` = **RSASSA-PSS using SHA-256** with MGF1/salt parameters per JWA.

Switching from RS256 to PS256 requires the **AS to actually sign with PSS** and the **RS to verify PSS**; simply changing the `alg` header while keeping an RSA-PKCS1-v1_5 signature will fail verification. Some legacy libraries/devices lack PS256 support, requiring compatibility/migration checks.

### 6.3. Key quality matters more than a single number

RSA private keys must be generated by a trusted CSPRNG/cryptographic provider with safe parameters—never write custom prime generation. Verify:

- Modulus and public exponent conform to profile/provider rules.
- The private key stays confidential, granting `sign` rather than `export` where KMS/HSM allows.
- Callers cannot pick signing algorithms or PSS parameters outside the allowlist.
- Key usage/algorithm policy prevents misuse (e.g., sharing one RSA key across signing, decryption, and client auth without review).
- PEM private keys never appear in source/git, container images, exception logs, or support tickets.

### 6.4. An RSA public key does not grant token-issuance authority

JWKS typically publishes `n`/`e` and `kid` for verifiers. Public keys may be shared broadly per policy; **they allow verifying signatures, not creating them**. If an RS accepts an attacker's public key by resolving JWKS from a token header, that boundary collapses: the attacker signs with their own private key and tricks the RS into verifying with the attacker's public key.

## 7. Elliptic-curve and EdDSA: policy must bind the curve

ECDSA and EdDSA offer more compact keys and signatures than RSA. However, **checking only the generic algorithm name is insufficient**: the verifier must check the exact curve and key type per profile.

### 7.1. ECDSA `ES256` requires `P-256`

```text
JWS header:
  alg = ES256
  kid = ecc-key-2026-a

Trusted JWK:
  kty = EC
  crv = P-256
  x, y = public point coordinates
  use = sig (if supplied and enforced under policy)
```

`ES384` uses `P-384`; `ES512` uses `P-521`. Never accept `crv=P-256K`/`secp256k1` in place of `P-256` merely because both names contain "256"; supporting another algorithm requires its own JOSE registration/profile.

### 7.2. Curve OID and key parameter validation

An elliptic-curve point can be trusted only after the provider/decoder validates **curve/domain parameters**, point encoding, and group membership per standard. Checking only `fieldSize >= 256` is **insufficient**, since different curves share the same field size. Use a trusted JOSE/JCA library with a **named-curve policy** rather than parsing `x`/`y` and checking string lengths manually.

### 7.3. ECDSA nonces must never be reused

In ECDSA, the signing **nonce `k`** must be generated/managed properly; reusing or leaking `k` can expose the private key. Application developers **must never implement custom ECDSA nonce generation** or manual signing when a trusted provider exists. Some providers use deterministic ECDSA per profile; that must still be performed by a trusted library.

### 7.4. Ed25519 and Ed448

EdDSA uses Edwards curves, with Ed25519 commonly offering ~**128-bit classical security** and Ed448 ~**224-bit** in standard models. For JOSE:

- Enable only algorithms and curves **actually supported by both parties and libraries**.
- When a profile uses `EdDSA` with `OKP` keys, verify the proper `crv` (e.g., Ed25519).
- Never confuse `X25519`/`X448` **key-agreement** keys with `Ed25519`/`Ed448` signing keys.
- Check HSM/KMS/FIPS/provider policies, as not every platform supports the same key algorithms.

### 7.5. A "stronger curve" does not fix token authorization

A validly signed EdDSA/ES384 ID token must still be rejected by an RP if `aud` names a different client, `iss` is unfamiliar, `nonce` mismatches, or `exp` has passed. Likewise, an ES256 access token does not automatically grant `payments:write`.

## 8. Building an algorithm allowlist: security policy never comes from the JWT header

**A JWT header is input controllable by the sender/attacker before the signature is verified.** It may supply **`alg` and `kid` to select a verification path**, yet must never **widen the trusted set of algorithms or key sources**.

### 8.1. Anti-pattern: verifier obeying any `alg`

```text
BAD verification logic:
  header = decodeJWTHeaderWithoutVerification(token)
  algorithm = header.alg
  key = loadKeyChosenByHeader(header)
  return verify(token, algorithm, key)
```

Under this design, an attacker can attempt:

- `alg=none`, causing unsigned tokens to be treated as valid.
- `alg=HS256` when the verifier expects RSA, causing **algorithm/key confusion**.
- `kid` pointing to another issuer/client's key or triggering path/SQL injection.
- `jku`/`x5u` pointing to an attacker-controlled public key.

### 8.2. Sound allowlist logic in principle

```text
trustedProfile = lookupProfileFromTrustedRoutingAndRegistration()

require header.alg in trustedProfile.allowedAlgorithms
require header.alg == trustedKeyMetadata.approvedAlgorithm
require key.type/curve/length/usage match header.alg and profile
require issuer's trusted key registry / JWKS is used
require signature/MAC verification succeeds
require expected issuer, token type, audience, expiry and claims valid
require resource-level authorization policy allows request
```

This is conceptual logic. **Never take unverified `iss`/`aud` from the payload to fetch metadata off the Internet automatically.** In multi-issuer systems, select the trust profile from **trusted routing/allowlists/registrations**, then verify claims match that profile.

### 8.3. Policy per token use, not a single system-wide list

Illustrative configuration:

```yaml
crypto_policy:
  access_token_jws:
    trusted_issuer: https://id.example.test
    expected_typ: at+jwt
    accepted_algorithms: [PS256]
    min_rsa_modulus_bits: 3072
    trusted_jwks_uri: https://id.example.test/oauth2/jwks

  oidc_id_token_jws:
    trusted_issuer: https://id.example.test
    client_id: storefront-web
    accepted_algorithms: [RS256]
    min_rsa_modulus_bits: 2048
    require_nonce_when_sent: true

  client_assertion:
    accepted_algorithms: [PS256]
    registered_client_keys_only: true
    max_assertion_lifetime_seconds: 300

  dpop_proof:
    accepted_algorithms: [ES256]
    prohibit_symmetric_algorithms: true
    require_request_binding: true
```

**This is a self-designed illustrative policy schema**, not a Spring/JOSE config ready to load verbatim. The numbers and algorithm choices **intentionally illustrate distinct policies**. Organizations must define them per standards, compliance, provider capability, and security objectives; never assume "ID tokens always allow RS256" or "access tokens must always be PS256."

### 8.4. Signing policy and verification policy can differ during migration

Example transition from `RS256` to `PS256`:

```text
Phase 1:
  Issuer signs: RS256
  RS accepts:  RS256

Phase 2 (controlled migration):
  Issuer signs: PS256
  RS accepts:  PS256 + RS256 with trusted old keys only

Phase 3 (after old token/key lifetime window):
  Issuer signs: PS256
  RS accepts:  PS256 only
```

**When temporarily accepting both algorithms, bind them to specific keys, issuers, and token types.** Never open a generic verifier accepting `"HS*, RS*, PS*, ES*"` just to avoid errors. After migration, **remove the old `alg` from the allowlist** and verify no client was left behind.

### 8.5. What if a provider supports only an out-of-policy algorithm?

Never silently lower requirements. Evaluate:

1. Can the provider/SDK be upgraded to support approved algorithms?
2. Is a provider replacement or secure compatibility boundary needed?
3. Are compensating controls on key length/expiry sufficient under security review?
4. If policy is compliance-mandated, **reject non-compliant tokens** rather than accepting out-of-standard credentials.

## 9. `alg=none` and algorithm confusion

### 9.1. Unsecured JWTs are not authentication proofs

JOSE defines unsecured JWTs using `alg=none` for tightly controlled scenarios. However, **OAuth access tokens/ID tokens used to verify identity/permissions must not accept unsigned tokens by default**. An RP/RS permitting `alg=none` and merely parsing claims has a **token forgery vulnerability**.

### 9.2. HS256↔RS256 confusion

Classic vulnerability model:

```text
Expected:
  RS256 signature verified with trusted RSA public key

Attacker tries:
  JWS header alg=HS256
  uses RSA public key bytes as HMAC shared secret
  signs forged payload with publicly known key bytes

Vulnerable generic verifier:
  wrongly treats RSA public key as an HMAC secret
  -> forged MAC may be accepted
```

**Prevention:** Keys must carry explicit **types/purposes**, algorithm allowlists must be pinned, and RSA public keys must never be passed as a "secret string" into a generic HMAC verifier. Use libraries enforcing key-type validation paired with automated negative tests.

### 9.3. Cross-JWT confusion

Even two validly signed JWTs from the **same issuer** can serve **two distinct purposes**:

- ID token for an OIDC RP.
- JWT access token for an RS (e.g., `typ=at+jwt` per RFC 9068).
- Client assertion for a token endpoint.
- DPoP proof for an HTTP request.

If a verifier checks only signature and `iss`, an attacker can try presenting **one token type at an endpoint meant for another**. Enforce **token type/audience/required claims/`typ` profiles**, key separation, and mutual-exclusion rules per RFC 8725.

### 9.4. Key strength cannot compensate for algorithm confusion

A 4096-bit public RSA key is still **public**. If a verifier treats its bytes as an HS256 secret, the attacker already knows that "secret." Increasing key length does not fix using the wrong key type.

## 10. JWK and JWKS: selecting the right key is insufficient without trusting the right issuer

A **JSON Web Key (JWK)** represents a cryptographic key in JSON; a **JSON Web Key Set (JWKS)** contains a list of JWKs. For asymmetric signing, the issuer typically publishes **public keys** at `jwks_uri` so RS/RP can verify token signatures. A JWKS is never a place to publish private signing keys.

### 10.1. An RSA public key JWK

```json
{
  "kty": "RSA",
  "kid": "issuer-key-2026-a",
  "use": "sig",
  "alg": "PS256",
  "n": "BASE64URL_PUBLIC_RSA_MODULUS_PLACEHOLDER",
  "e": "AQAB"
}
```

`n` here is a placeholder **that does not decode into a valid modulus**. A real JWK must be parsed by a cryptographic library and checked for modulus bits/provider parameters. Never place private parameters like `d`, `p`, `q`, `dp`, `dq`, `qi` in a public JWKS.

| Property | Meaning | Control |
| --- | --- | --- |
| **`kty`** | RSA, EC, OKP, oct… | Must match algorithm/purpose |
| **`kid`** | Key ID to pick a key inside a trusted set | **Selector**, never creates trust; guard against duplicates/mismatches |
| **`use`** | Intended purpose `sig` or `enc` if present | Never use an encryption key as a signing key |
| **`key_ops`** | Operations verify/sign/encrypt/decrypt… if present | Enforce per key-usage policy |
| **`alg`** | Algorithm designated for the key if present | Does not replace verifier algorithm allowlist |
| **`n`/`e`** | Public RSA modulus and exponent | Parse/verify RSA bit length and valid parameters |
| **`crv`/`x`/`y`** | EC curve and public coordinates | Verify exact named curve for algorithm |
| **`x`** in OKP | Public key bytes | Verify `kty=OKP`, curve, and algorithm |

**Not every JWK is required by schema to include `alg` or `use`.** RS policy must track what each key is governed for; if metadata is absent, use an internal **trusted key registry** rather than assuming "any key works with any algorithm."

### 10.2. `kid` is not evidence of trust

Header:

```json
{
  "alg": "PS256",
  "typ": "at+jwt",
  "kid": "issuer-key-2026-a"
}
```

The RS must look up `kid` inside the **trusted issuer's JWKS** with matching key type. An attacker can write `kid=issuer-key-2026-a`, yet that does not enable them to produce a valid signature under the issuer's private key.

**Never**:

- Interpolate `kid` as an unvalidated filename/path string.
- Interpolate `kid` into unparameterized SQL/LDAP queries.
- Pick a matching `kid` from a different issuer.
- Accept two keys sharing the same `kid` within one trust set without deterministic resolution rules.
- Treat a `kid` containing the word `"trusted"` as reason to skip signature verification.

### 10.3. `jku`, `x5u`, and embedded JWKs are dangerous unpinned

JOSE headers provide fields referencing external key URLs or documents. If an RS blindly fetches a token-supplied URI:

```text
Untrusted JWT:
  jku = https://attacker.example.test/my-jwks

Attacker signs JWT with their own private key
RS downloads corresponding public key from jku
RS verifies signature successfully
=> Key substitution if no trusted issuer/key policy
```

Thus the RS must rely on a **trusted configured JWKS URI from verified issuer registration/discovery**, never fetching arbitrary `jku`/`x5u`. If a specific profile genuinely uses header-provided key references, enforce **pinning/allowlists, TLS, SSRF defenses, issuer binding, and explicit security review**.

### 10.4. Issuers, clients, and trust sets must be isolated

```text
Issuer-A:
  iss = https://id-a.example.test
  trusted_jwks = issuer-A keys
  allowed_alg = PS256

Issuer-B:
  iss = https://id-b.example.test
  trusted_jwks = issuer-B keys
  allowed_alg = ES256

Token says iss=A but is signed by a key belonging to B:
  => REJECT
```

Never maintain a single global JWKS cache keyed only by `kid` without **trusted issuer/registration context**. `kid` values can collide across organizations; key selection must be namespaced.

### 10.5. JWK thumbprint

**RFC 7638** defines how to compute a thumbprint from normalized members of a JWK. It is useful for **public key identification/key binding**, such as `cnf.jkt` in DPoP. However, a thumbprint **does not by itself prove a public key belongs to a trusted issuer**, nor replace certificates, issuer registration, or authorization policies.

## 11. JWKS rotation and key states

JWT signing keys should not live forever. Safe rotation typically follows **prepare new key → publish public key → switch signing → retain verification of old tokens → retire old key**. Account for caches and TTLs, not merely updating `kid`.

### 11.1. Planned rotation (no incident)

```mermaid
sequenceDiagram
    participant Ops as Key Management
    participant AS as Authorization Server
    participant JWKS as Trusted JWKS Endpoint
    participant RS as Resource Server
    Ops->>AS: Provision signing key K2 (approved alg/size)
    AS->>JWKS: Publish K1 public + K2 public
    RS->>JWKS: Refresh trusted key set
    JWKS-->>RS: Public keys K1 and K2
    AS->>AS: Switch new signing to K2/kid2
    AS-->>RS: New JWT signed by K2
    RS->>RS: Verify K2; continue verify eligible K1 tokens
    Ops->>AS: Wait old token TTL + cache/skew bounds
    AS->>JWKS: Retire K1 public per approved policy
    RS->>JWKS: Refresh keys; K1 no longer trusted
```

**Never sign with K2 before RSs can retrieve public key K2**, or the entire system may return 401 due to unresolved `kid`. Likewise, do not delete K1 immediately upon switching if K1 JWTs remain valid under policy and no compromise occurred.

### 11.2. Key lifecycle states

| State | Private key at AS/KMS | Public key at verifier | Purpose |
| --- | --- | --- | --- |
| `PREPARED` | Generated/tested, not signing production | Can be pre-published | Warm-up/trust distribution |
| `ACTIVE_SIGNING` | Permitted to sign new tokens | Verified | Normal operation |
| `VERIFY_ONLY` | Not used for new tokens | Temporarily verifies old tokens | Migration/TTL window |
| `RETIRED` | Not used to sign | No longer trusted | After window expires |
| `COMPROMISED` | Disabled/revoked immediately per incident plan | Needs emergency trust cutoff | Private key leak / crypto break |

**A public key is not secret**, yet a public key published for the wrong issuer or swapped out remains a severe trust failure.

### 11.3. Planned retirement differs from emergency compromise

If private key K1 leaks, an attacker can mint forged tokens until RSs stop trusting K1. **Never wait for all K1 JWTs to expire on a normal rotation schedule** if risk requires emergency blocking. You may need to:

1. Disable signing with K1 and block new issuance.
2. Distrust/remove K1 from trust sets and **invalidate JWKS caches/verifiers**.
3. Provision K2 via a trusted channel and verify key authorization.
4. Invalidate/assess old tokens, sessions/grants/refresh families per incident scope.
5. Monitor which RSs still accept K1 signatures and fix propagation.

**Changing `kid` or issuing K2 alone does not invalidate forged JWTs already signed with K1** while RSs still cache public K1 and policy permits the algorithm.

### 11.4. Key rotation does not equal token revocation

| Event | Scope |
| --- | --- |
| Token `jti` revoked | Single token or family/grant per AS policy |
| Refresh family revoked | Refresh capability and linked tokens per grant |
| Signing key distrusted | Can affect **every token** signed with that key |
| Algorithm removed from allowlist | Every token using that algorithm rejected by RS |
| OP logout | Login session; does not automatically expire all access JWTs |

Never use mass key rotation to replace daily individual token revocation. It carries a **huge blast radius**, availability cost, and coordination burden across issuers, JWKS, RSs, and RPs.

### 11.5. JWKS caching requires controls

- Trust anchor: issuer/JWKS URI always comes from trusted configuration.
- TLS trust validation and rate limiting.
- Cache TTL aligned with key pre-publication and emergency invalidation.
- New `kid` triggers **bounded** refresh retries, preventing attackers from flooding random `kid` values for DoS.
- Never keep using stale keys marked compromised even if metadata hasn't synced.
- Never skip signature checking during a JWKS endpoint outage.

## 12. KMS/HSM and operational key management

Using the right algorithm while storing the private signing key unencrypted on disk or committing it to Git still compromises the entire identity system. **Key management is part of algorithm policy.**

### 12.1. Control layers

| Layer | Example requirement |
| --- | --- |
| **Key generation** | CSPRNG, vetted provider, modulus/curve/key strength meets policy |
| **Storage** | KMS/HSM or secret manager with proper encryption/access controls |
| **Key residency** | Non-exportable private keys when HSM-backed signing is required |
| **Permissions** | AS service gets `sign`; RS gets only `verify` via public key |
| **Environment isolation** | Dev/test/prod never share signing keys |
| **Purpose separation** | Token-signing key differs from JWE decryption/client assertion/DPoP |
| **Auditing** | Signing operations, key rotations, admin changes, unusual access |
| **Rotation** | Schedule, overlapping verify window, emergency revocation procedure |
| **Backup/recovery** | Per recovery plan and risk; never expose key material in backups |
| **Incident** | Disable key/trust, stop issuance, notify verifiers, measure time-to-deny |

### 12.2. KMS/HSM does not validate audience automatically

An HSM faithfully signs whatever payload is passed to it—even **`aud=wrong-api`** or overly broad scopes if AS logic is buggy. HSM protects signing keys/operations, yet **authorization policy, token profiles, and claim validation** live in AS/RS.

### 12.3. Do not grant every service signing permissions

For JWT signing keys:

```text
Authorization Server:
  permission: KMS.Sign(key-token-issuer)

Orders Resource Server:
  permission: Read trusted public JWKS / Verify
  no permission: KMS.Sign(key-token-issuer)

Payments Resource Server:
  permission: Read trusted public JWKS / Verify
  no permission: KMS.Sign(key-token-issuer)
```

This minimizes **signing-authority blast radius**. If an RS is breached, the attacker cannot sign access tokens merely because the RS verifies JWTs.

### 12.4. HSM performance and algorithms

HSMs/KMSs may support differing algorithm sets, quotas, or latencies. When choosing RSA-3072, PS256, ES256, or EdDSA:

- Confirm the provider supports the **exact JOSE algorithm and parameters**.
- Benchmark token-issuance throughput/latency under realistic load.
- Ensure the signing API does not silently fall back to a software/private-key copy on HSM timeout unless explicitly allowed by policy.
- Design rotation/failover without dumping private keys into debug logs or insecure exports.
- Verifiers may cache public JWKS yet must meet security objectives during key compromise.

## 13. JWE: distinguishing `alg` (key management) from `enc` (content encryption)

JWE differs from JWS. A **JWE Compact Serialization** normally has **five parts**, whereas compact JWS has three. In JWE:

- `alg` specifies the **key management algorithm**: how the content encryption key (CEK) is encrypted/established.
- `enc` specifies the **content encryption algorithm**: how the CEK protects content, normally via authenticated encryption.

Illustrative protected header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "typ": "JWT",
  "kid": "rp-encryption-key-2026"
}
```

**`alg=RSA-OAEP-256` does not mean JWS RSA-PSS signing**; it is a JWE key-management algorithm. `enc=A256GCM` requires a CEK suitable for AES-256-GCM with proper nonce/IV/tag handling.

### 13.1. Key lengths for AES-GCM

| JWE `enc` | Content-encryption key | Notes |
| --- | --- | --- |
| **`A128GCM`** | 128 bits = 16 bytes | AES-GCM AEAD |
| **`A192GCM`** | 192 bits = 24 bytes | AES-GCM AEAD |
| **`A256GCM`** | 256 bits = 32 bytes | AES-GCM AEAD |

**CEK length differs from the RSA modulus / key-management key.** A JWE using RSA-OAEP-256 uses a sufficiently large RSA key to protect the CEK, yet `enc=A256GCM` still requires a 256-bit CEK; never infer that a "2048-bit RSA key turns into 2048-bit AES."

### 13.2. Nonce/IV uniqueness with GCM is mandatory

AES-GCM requires **never reusing the same nonce/IV with the same encryption key**. Reuse can catastrophically break confidentiality and integrity. In JWE AES-GCM, a 96-bit IV and 128-bit authentication tag are the standardized profile structure; **use a tested JWE implementation**, never truncate IVs/tags arbitrarily.

```text
BAD:
  key = fixed A256GCM content-encryption key
  iv  = all-zero 96-bit value reused for every message

GOOD PRINCIPLE:
  key/CEK and IV generated/managed per JWE algorithm requirements
  no key+IV reuse
  authentication tag verified before trusting plaintext
```

### 13.3. Public-key JWE encryption does not authenticate the issuer

If a recipient publishes a **public encryption key**, anyone can send ciphertext encrypted to that recipient. Being able to **decrypt** only proves the ciphertext matches the key/format—not that **a trusted AS signed the claims**.

When a profile requires both confidentiality and issuer authentication, a common pattern is **JWS signed first, then JWE outer encryption**, obeying proper nested JWT/token-typing rules. After decrypting, verify the **inner JWS** and claims; never trust plaintext alone.

### 13.4. Encryption algorithms unsuitable for broad enablement

- Do not enable `RSA1_5` JWE key management merely because a library offers legacy support; it carries historical padding-oracle risks and is restricted/discouraged in modern profiles.
- For CBC-HMAC content encryption, security depends on **proper combined encryption+MAC**; never skip the tag check.
- Never replace JWE AEAD with raw unauthenticated AES-CBC/CTR/ECB.
- Never let an attacker pick arbitrary `alg`/`enc` without an allowlist and key-type checks.

### 13.5. JWE does not automatically fix token theft/replay

If a legitimate client receives and decrypts a JWT and the bearer token is copied, an attacker can still attempt to replay that bearer token within its lifetime. JWE protects **content in transit or where the key is absent**; it does not provide sender constraining, `jti` replay detection, or grant revocation on its own.

## 14. Key separation by purpose and token profile

An organization may use several types of JWT/JOSE tokens:

| Use case | Function | Appropriate key/trust boundary |
| --- | --- | --- |
| OAuth JWT access token | AS signs; RS verifies | AS private signing key, RS public JWKS |
| OIDC ID token | OP signs; RP verifies | OP signing key; RP trusts issuer/client profile |
| OAuth `private_key_jwt` assertion | Client signs; AS verifies client | Client private key and **registered client JWKS** |
| DPoP proof | Client signs each HTTP request; RS/AS verifies | Ephemeral/registered public key binding; never AS signing key |
| JWE encrypted ID token | OP encrypts for RP per profile | RP private decryption key; OP public encryption key |
| mTLS client authentication | Proves TLS client certificate | PKI/mTLS trust store and identity binding |
| HMAC webhook | Shared-secret authentication between parties | Dedicated secret, never shared with JWT signing keys |

**Do not use a single RSA private key across OAuth access tokens, client assertions, and JWE decryption** merely to reduce key count. Reuse widens blast radius and invites cross-protocol confusion; if mandated by legacy hardware/protocols, conduct a formal security review.

### 14.1. `private_key_jwt`: the OAuth client's key

In client authentication:

```text
Client signs a short-lived JWT assertion
  iss = registered client_id
  sub = registered client_id
  aud = AS token endpoint (per profile)
  exp = near future
  jti = unique for replay defenses

AS verifies:
  caller's registered public key
  allowed algorithm/curve/key length
  iss/sub/aud/exp/jti and client policy
```

**Never use the AS token-signing JWKS by default to verify client assertions.** Clients have their own **key registration/trust boundary**. The `alg` header remains untrusted input; the AS must pin allowed algorithms per client and check claims/bindings to the token endpoint.

### 14.2. DPoP proofs have their own algorithm policy

DPoP (RFC 9449) uses a proof JWT signed with an asymmetric key. AS/RS must enforce:

- Allow only **profile-supported asymmetric algorithms**; reject HS256 shared secrets for DPoP proofs.
- `jwk` in header holds an appropriate public key, **never private key material**.
- `htu`, `htm`, `iat`, `jti`, nonce when applicable, and `ath` when presenting an access token.
- `cnf.jkt`/thumbprint binding of the sender-constrained access token to the proof's key.
- Replay cache and URL canonicalization/matching per RFC/profile.

**A validly signed DPoP proof sent to a different URL/method or with a mismatched `ath` must still be rejected.** RSA/EC key length does not replace request-binding checks.

### 14.3. mTLS is not a JWT `alg`

mTLS can authenticate workloads/clients and bind access tokens to certificates. Yet `Authorization: Bearer ...` or OAuth JWTs still need separate token validation/authorization; the RS must check certificate binding from a trusted connection, **never trusting a self-asserted client header**.

## 15. Algorithm policy for OAuth access tokens and OIDC ID tokens

### 15.1. RS access tokens

An RS should accept only tokens issued by the AS **for that RS**, matching its token profile and algorithm policy:

```text
Trusted issuer: https://id.example.test
Accepted token use: OAuth access token
Accepted JWS algorithm: PS256
Min RSA modulus: 3072 bits
Expected audience: orders-api
Expected typ: at+jwt (or other exact profile-defined accepted form)
Required checks: signature, iss, aud, exp/nbf, scope, subject/client policy
```

Per RFC 9068, the JWT access-token profile uses explicit typing such as `at+jwt` or `application/at+jwt` where appropriate. **Do not check `typ` alone while skipping signature/audience**, nor assume every AS issues JWT access tokens: opaque access tokens are verified via introspection.

### 15.2. OIDC RP ID tokens

An RP verifies ID tokens per OIDC:

- Signature/JOSE algorithm matches **client registration** and issuer metadata.
- `iss` matches the configured OP, `aud` contains the RP `client_id`; `azp` where applicable.
- `exp`, `iat`, `auth_time`/`max_age` if required.
- `nonce` matches the authentication transaction if sent/required by profile.
- `sub` identifies the end user within the issuer namespace.

**Never turn an ID token into an access token** merely because both are signed with `RS256` or `PS256`. Keys and algorithms may match mechanically, yet **purpose/audience/claims** differ.

### 15.3. HMAC key for opaque token lookup

An opaque access/refresh token can simply be a **high-entropy random string** serving as a reference at the AS. When storing a token digest, the AS can use **HMAC with a dedicated key** rather than storing the raw token to mitigate DB breaches. This is a **different key-management purpose** from JWT HS256 signing:

```text
token_lookup_key:
  purpose = HMAC token digest / database lookup

jwt_signing_key:
  purpose = JWS signer (HMAC or asymmetric)

These must not automatically be the same secret.
```

If an AS-issued token is an opaque bearer token, **the randomness of the token itself** is equally critical. DB hashing/HMAC cannot save a predictable token value or one leaked externally in logs.

### 15.4. Crypto policy does not replace revocation

A PS256 JWT signed with RSA-3072 can **still have a valid signature after its grant is revoked**. If the RS checks only offline `sig`/`exp`, it misses the revocation state. When security objectives require early revocation, implement introspection, denylists, grant versions, or equivalent. Key rotation is part of key lifecycle management, not per-token revocation.

## 16. Java JCA: basic safe key generation and checking

**Never write your own prime generator, ECDSA, RSA-PSS, or JWT signing math.** Use a vetted Java Cryptography Architecture/provider and a dedicated JOSE library.

### 16.1. Generating 3072-bit RSA and measuring modulus

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.interfaces.RSAPublicKey;

public final class RsaKeyPolicyExample {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072, new SecureRandom());

        KeyPair pair = generator.generateKeyPair();
        RSAPublicKey publicKey = (RSAPublicKey) pair.getPublic();

        int bits = publicKey.getModulus().bitLength();
        if (bits < 3072) {
            throw new SecurityException("RSA modulus below signing policy");
        }

        System.out.println("RSA modulus bits: " + bits);
        // Never print pair.getPrivate() or PEM private keys to logs.
    }
}
```

This is an **academic illustration**, not a production key-generation workflow. When production requires KMS/HSM, keys should be generated/kept **inside the appropriate provider** under non-exportability policies; never generate keys inside a JVM and copy them across servers if your architecture forbids it.

### 16.2. Generating an EC P-256 key for ES256

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.spec.ECGenParameterSpec;

public final class Es256KeyPolicyExample {
    public static KeyPair newKeyPair() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"));
        return generator.generateKeyPair();
    }
}
```

`secp256r1` corresponds to NIST `P-256` on supporting providers. **When verifying external keys from JWK/external sources**, validate the **exact named curve** via JOSE/parser/provider rather than merely checking `ECField.getFieldSize() == 256`.

### 16.3. Generating an HS256 secret from a CSPRNG

```java
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;

public final class Hs256KeyPolicyExample {
    public static SecretKey newHs256Key() {
        byte[] randomBytes = new byte[32]; // 32 * 8 = 256 bits
        new SecureRandom().nextBytes(randomBytes);

        try {
            return new SecretKeySpec(randomBytes, "HmacSHA256");
        } finally {
            Arrays.fill(randomBytes, (byte) 0);
        }
    }
}
```

**Note:** `SecretKeySpec` keeps an internal copy of key material; wiping the temporary array does not wipe the key object. That is a Java memory-lifecycle risk, so when non-exportable keys/rotation/auditing are needed, use a **managed key/HSM provider** or appropriate secret manager. Never serialize or print `SecretKey`.

### 16.4. Never derive keys from passwords or clocks

```java
// WRONG: insufficient entropy for a token-signing key.
String weak = "company-2026";
byte[] bytes = weak.getBytes(java.nio.charset.StandardCharsets.UTF_8);
javax.crypto.SecretKey secret =
    new javax.crypto.spec.SecretKeySpec(bytes, "HmacSHA256");
```

Creating HS256 keys from timestamps, usernames, environment names, or guessable passwords fails security objectives even though the HMAC signature is syntactically valid.

## 17. Nimbus JOSE: validating JWS algorithm and RSA key before verifying

The **Nimbus JOSE + JWT** library is widely used in Java/Spring ecosystems. The example below illustrates part of a verifier enforcing algorithm, key type/length, and claims; production requires **full trust configuration, token type, issuer/audience/lifetime/tenant/scope policies, key rotation, and error handling**.

### 17.1. PS256 verifier with trusted public JWKs

```java
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSAVerifier;
import com.nimbusds.jose.jwk.JWK;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jwt.SignedJWT;
import java.security.interfaces.RSAPublicKey;
import java.text.ParseException;

public final class PinnedPs256Verifier {
    private final JWKSet trustedIssuerKeys;

    public PinnedPs256Verifier(JWKSet trustedIssuerKeys) {
        // trustedIssuerKeys MUST come from a pinned issuer JWKS URI,
        // never from jku/x5u in an unverified JWT.
        this.trustedIssuerKeys = trustedIssuerKeys;
    }

    public SignedJWT parseAndVerify(String compactJws) throws Exception {
        SignedJWT jwt = SignedJWT.parse(compactJws);
        JWSHeader header = jwt.getHeader();

        if (!JWSAlgorithm.PS256.equals(header.getAlgorithm())) {
            throw new SecurityException("Unsupported JWS algorithm");
        }
        if (header.getKeyID() == null || header.getKeyID().isBlank()) {
            throw new SecurityException("Missing key ID");
        }

        JWK selected = trustedIssuerKeys.getKeyByKeyId(header.getKeyID());
        if (!(selected instanceof RSAKey rsaJwk)) {
            throw new SecurityException("Key is not registered RSA key");
        }

        RSAPublicKey publicKey = rsaJwk.toRSAPublicKey();
        if (publicKey.getModulus().bitLength() < 3072) {
            throw new SecurityException("RSA modulus below policy");
        }

        if (!jwt.verify(new RSASSAVerifier(publicKey))) {
            throw new SecurityException("Invalid JWS signature");
        }

        // Signature alone is insufficient:
        // caller must continue validating issuer, audience, typ, exp/nbf,
        // token use, scope, client/subject, and resource policy.
        return jwt;
    }
}
```

**Conditions of this example:** `trustedIssuerKeys` was **fetched via an independent trust anchor**, never an arbitrary `JWKSet` sent by an attacker. In real systems, handle duplicate `kid`s, `use`/`key_ops`/`alg` when enforced by policy, `crit`/`b64` headers, token length/parse limits, and time/claim validation via a standard JOSE/JWT library. Never embed `compactJws` in exception messages. Additionally, **bind keys to the exact issuer**, not merely presence in a shared key set.

### 17.2. After signature verification, claims must still be checked

Follow-up pseudocode:

```text
claims = verifiedJwt.getJWTClaimsSet()

require claims.iss == "https://id.example.test"
require claims.aud contains exactly "orders-api"
require claims.exp exists and is in future (bounded clock skew)
require claims.nbf absent or already effective
require token typ/purpose == OAuth access JWT profile
require scope contains required endpoint permission
require client identity and tenant/resource policy allow action

else DENY
```

Parsing into `SignedJWT` or verifying the signature does not create an authenticated principal; **assign the principal only after all mandatory validations pass**.

### 17.3. Select algorithm from profile, not from the token

```java
// WRONG: dynamically choosing verifier type from an unpinned header.
String incomingAlg = jwt.getHeader().getAlgorithm().getName();
if (incomingAlg.startsWith("HS")) {
    return verifyUsingSomeSharedSecret(jwt);
}
return verifyUsingWhateverPublicKeyHeaderReferences(jwt);
```

The design flaw is letting the **token control the algorithm and key source**. Enforce `alg=PS256`, a fixed issuer JWKS, and RSA key type to prevent downgrade/confusion.

## 18. Spring Security: configuring accepted JWS algorithms and claims

In Spring Resource Server JWT, the **JWT decoder** must be configured from a trusted issuer/JWKS. Never assume every framework version enforces audience or token type checks matching your system by default.

### 18.1. Example Spring `NimbusJwtDecoder` and validator

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class OrdersJwtDecoderConfig {
    private static final String ISSUER = "https://id.example.test";

    @Bean
    JwtDecoder ordersJwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://id.example.test/oauth2/jwks")
            .jwsAlgorithm(SignatureAlgorithm.PS256)
            .build();

        OAuth2TokenValidator<Jwt> defaults =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains("orders-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token", "Wrong audience", null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(defaults, audience));
        return decoder;
    }
}
```

This snippet **pins `PS256`** and **issuer/audience**. It **does not yet enforce every crypto policy**: 3072-bit minimum RSA modulus, JWK `use`/`key_ops`/key-type constraints, strict `typ=at+jwt`, client/token type/scope/tenant, sender constraints, and JWKS rotation incident handling. Add those per your Spring Security version and AS profile, or configure a controlled `JWKSource`/`JWTProcessor`.

### 18.2. `issuer-uri` does not replace a dedicated algorithm allowlist

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test
```

This configuration enables auto-configured discovery/JWKS/issuer validation, **yet does not prove** the organization enforced RSA-3072, `typ=at+jwt`, exact audience, or token-specific permissions. Verify those requirements with tests rather than assuming a 200 response for a sample token proves compliance.

### 18.3. Opaque tokens do not use JWS `alg` for verification at the RS

For opaque access tokens, the RS can use **RFC 7662 introspection**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://id.example.test/oauth2/introspect
          client-id: orders-api-introspector
          client-secret: SECRET_FROM_MANAGER_PLACEHOLDER
```

Here the RS **does not read a JWS `alg`** on the opaque token. The AS manages token issuance/state and introspection; the RS must still validate `active=true`, audience/scope/type/resource policies from trusted responses or contracts. **Never point a JWT decoder at an opaque string** just to dodge introspection latency.

### 18.4. Spring OIDC login has an independent policy

An OIDC RP using `oauth2Login()` relies on issuer metadata, ID token signing algorithms, and client registration. **Do not infer from an RS access-token algorithm allowlist that ID token verification is right.** The RP must also verify `aud=client_id`, `nonce` where applicable, `azp`, `auth_time`/`max_age` if required, and (`iss`, `sub`) mapping.

## 19. Security test matrix: key length and algorithm policy

A test suite containing only "valid PS256 token returns 200" is inadequate. You need **negative tests** proving the verifier never silently downgrades, accepts the wrong key type, or confuses token profiles. The table below outlines paths to verify; "deny" may mean HTTP 401/invalid token or an internal validation failure per contract.

| # | Scenario | Test condition | Expected result |
| --- | --- | --- | --- |
| 1 | High-entropy 32-byte HS256 secret | Key ≥256 bits and profile permits HS256 | Can sign/verify if allowed by policy |
| 2 | 8-byte HS256 secret | HMAC key below JWA minimum | **Reject** signer/verifier configuration |
| 3 | 32-byte HS384 secret | <384 bits | Reject |
| 4 | 32-byte HS512 secret | <512 bits | Reject |
| 5 | Long yet guessable HS256 secret | E.g. `"AAAA..."` | Static/security review test bans weak secret |
| 6 | HS256 using public RSA key bytes as secret | Key-type confusion | Reject |
| 7 | 1024-bit RSA JWS signing | RSA modulus below 2048-bit JWA | Reject |
| 8 | 2048-bit RSA when policy requires 3072 | Exceeds JWA min yet below org policy | Reject |
| 9 | 3072-bit RSA PS256 | Matching key/profile/signature | Signature PASS, then claims checks |
| 10 | 4096-bit RSA RS256 when policy allows only PS256 | Algorithm outside allowlist | Reject |
| 11 | RSA modulus check via PEM text length | Flawed measurement logic | Test catches and replaces with parsed modulus |
| 12 | PS256 signature with header `alg=RS256` | Scheme mismatch | Reject |
| 13 | RS256 signature with header `alg=PS256` | Scheme mismatch | Reject |
| 14 | PS256 wrong PSS parameters | MGF/salt violates JWA profile | Reject |
| 15 | ES256 signed with P-256 | Right curve | Signature PASS, validate claims next |
| 16 | ES256 signed with P-384 | Wrong curve | Reject |
| 17 | ES256 signed with secp256k1 | Not `P-256` | Reject |
| 18 | ES384 signed with P-256 | Wrong curve | Reject |
| 19 | ES512 signed with P-521 | Right curve | Can PASS per profile |
| 20 | Wrong ECDSA signature format | DER vs. JOSE raw `R\|\|S` confusion | Reject; use JOSE library |
| 21 | Policy-compliant EdDSA Ed25519 | Supported JOSE/provider profile | Verify then check claims |
| 22 | EdDSA using X25519 key | Agreement key is not a signing key | Reject |
| 23 | Algorithm unsupported by library/HSM | Runtime lacks support | Fail closed, no downgrade |
| 24 | `alg=none` | Unsecured JWT | Reject protected access/ID tokens |
| 25 | Header `alg=HS256` when RS accepts only PS256 | Algorithm substitution | Reject |
| 26 | JWT header missing `alg` | No valid JWS `alg` | Reject |
| 27 | JWT `alg` with unusual casing | Does not match exact algorithm identifier | Reject |
| 28 | Header with unsupported `crit` | Unrecognized critical parameter | Reject |
| 29 | Malformed/duplicate JWT header params | Parser ambiguity | Reject per strict parser/policy |
| 30 | Unknown `kid` | Key absent from issuer trust set | Reject, bounded JWKS refresh |
| 31 | Two issuers share same `kid` | Wrong issuer JWKS chosen | Reject; isolate cache by issuer |
| 32 | One trust set contains duplicate `kid` | Ambiguous key selection | Reject/flag configuration error |
| 33 | `kid` contains traversal/query syntax | Untrusted selector | Never resolve arbitrary paths/queries |
| 34 | JWT `jku` points to attacker host | Untrusted key URL | Never fetch/never trust |
| 35 | JWT `x5u` points to internal cloud metadata | SSRF attempt | Block URL; never exfiltrate tokens |
| 36 | Header-embedded attacker JWK | Attacker-chosen verification key | Reject outside pinned profile |
| 37 | JWKS exposes private `d` publicly | Key material leak | Security gate FAIL, incident response |
| 38 | JWK `kty=oct` for PS256 RS | Wrong key type | Reject |
| 39 | JWK `use=enc` for JWS | Usage mismatch | Reject per policy |
| 40 | JWK `alg=RS256` when verifier accepts only PS256 | Metadata/policy conflict | Reject |
| 41 | New key `kid2` published before switchover | Pre-publish rotation | RS verifies K2 tokens |
| 42 | New key signs before JWKS publish | Race/distribution bug | Detect outage, fix process |
| 43 | Old key verify-only during migration | Old remains valid within window | Accept only matching keys/`alg`/TTL |
| 44 | Old `alg` removed after window | Legacy token or forged substitution | Reject |
| 45 | K1 private compromised | Emergency key distrust | RS stops accepting K1 per plan |
| 46 | Stale JWKS cache after compromise | RS still trusts K1 | FAIL if exceeding emergency bound |
| 47 | AS signer HSM timeout | Key service unavailable | Fail closed, no secret fallback |
| 48 | Secret manager returns dev-env key | Issuer/prod key mismatch | Reject signing keys from wrong environment |
| 49 | ID token sent to API | Wrong token use/`aud` | RS rejects |
| 50 | JWT access token used as ID token | Wrong RP/client audience | RP rejects |
| 51 | Client assertion sent as access token | Cross-JWT confusion | RS rejects |
| 52 | DPoP proof `alg=HS256` | Symmetric `alg` violates profile | Reject |
| 53 | Valid DPoP proof signature, wrong `htu` | Request binding mismatch | Reject |
| 54 | Valid DPoP proof signature, wrong `ath` | Access-token binding mismatch | Reject |
| 55 | DPoP proof `jti` replay | Reuse of same proof | Reject per replay policy |
| 56 | JWE `enc=A256GCM` with 128-bit CEK | Incorrect CEK length | Reject |
| 57 | AES-GCM key/IV reuse | Same key+IV twice | Security test fails; fix implementation |
| 58 | JWE authentication tag tampered | AEAD integrity failure | Reject before trusting plaintext |
| 59 | JWE decrypts cleanly, inner JWS forged | No issuer signature | Reject |
| 60 | JWE `alg=RSA1_5` outside allowlist | Legacy weak key management | Reject |
| 61 | JWT valid `alg`/key, wrong `iss` | Trust boundary mismatch | Reject |
| 62 | JWT valid `alg`/key, wrong `aud` | Wrong resource/RP | Reject |
| 63 | JWT valid `alg`/key, expired `exp` | Token expired | Reject |
| 64 | JWT valid `alg`/key, missing scope | Authorization policy | 403/deny |
| 65 | JWT valid `alg`/key, different tenant | Resource policy | 403/deny |
| 66 | JWT valid `alg`/key, already revoked | Revocation-aware model | Reject within propagation bound |
| 67 | JWKS network outage | Cannot load valid keys | Fail closed; never skip signature |
| 68 | Random `kid` flood | Many fake `kid`s | Rate-limit refresh, protect availability |
| 69 | Oversized token/header | Parsing/DoS | Enforce size/depth limits |
| 70 | Never log raw JWT/secret/private key | Test log sink with sentinel | PASS only when credentials redacted |

### 19.1. Testing layers

- **Unit:** parse algorithm/key metadata, validate RSA modulus, curve, allowlist, token type, issuers, expiration.
- **Component:** JOSE library pins `alg`, JWKS lookup scoped by issuer, strict parser, fail closed.
- **Integration:** real AS signs and real RS verifies via JWKS; key rotation with new/old `kid`; KMS/HSM signing.
- **E2E:** OIDC RP consumes ID token, OAuth RS consumes access token, DPoP/mTLS-bound requests, authorization.
- **Security:** key substitution/algorithm confusion, weak keys, SSRF, replay, secret logging, crypto downgrade.
- **Operational:** key compromise, KMS outages, rate limiting, emergency trust invalidation policy.

### 19.2. Testing signature alone is not enough

A test asserting `jwt.verify(...) == true` can PASS when `aud=other-api`. You need **two assertion tiers**:

```text
1. Cryptographic validity:
    trusted key + allowed alg + valid signature + valid key parameters

2. Token/authz validity:
    expected issuer + token type + audience + time + required claims
    + scope/client/tenant/resource policy + revoke/sender constraints

Only then AUTHENTICATED + AUTHORIZED, if allowed.
```

## 20. JUnit: testing policy with test doubles and real keys

The following tests use **domain-oriented pseudocode** to express oracles rather than built-in JUnit/Nimbus/Spring APIs. Separate parser, crypto key policy, signature verification, and authorization tests.

### 20.1. RSA modulus below policy is rejected

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SigningKeyPolicyTest {
    @Test
    void rsa2048RejectedWhenPolicyRequires3072() {
        var rsa2048 = testKeys.newRsaPair(2048);
        var policy = testPolicies.accessTokenPs256MinRsa(3072);

        assertThrows(WeakSigningKeyException.class,
            () -> policy.validateSigningKey(rsa2048.getPrivate(),
                rsa2048.getPublic()));
    }

    @Test
    void rsa3072AcceptedForPs256Profile() {
        var rsa3072 = testKeys.newRsaPair(3072);
        var policy = testPolicies.accessTokenPs256MinRsa(3072);

        assertDoesNotThrow(
            () -> policy.validateSigningKey(rsa3072.getPrivate(),
                rsa3072.getPublic()));
    }
}
```

`testKeys`, `testPolicies`, and `WeakSigningKeyException` are illustrative fixtures/abstractions. Production tests must use real cryptographic providers, JCA key interfaces, and tested library algorithms; never take `getEncoded().length` as RSA modulus bit length.

### 20.2. Blocking algorithm confusion

```java
@Test
void jwtCannotChooseHs256WhenProfileRequiresPs256() {
    String forged = fixtures.jwtHeaderAlgHs256UsingPublicKeyBytes();

    assertThrows(UnsupportedJwsAlgorithmException.class,
        () -> accessTokenValidator.validate(forged));
    verifyNoInteractions(authorizationDecisionService);
}
```

When a token is rejected at the crypto layer, **never create a principal or invoke business authorization as if the token were valid**. You do not need to write exploit-signing code outside isolated test fixtures.

### 20.3. Wrong-issuer JWKS must never be used

```java
@Test
void tokenSignedByOtherIssuerKeyIsRejected() {
    var token = issuerBFixtures.signJwtWithKid("key-1");
    token = issuerBFixtures.setClaim(token, "iss",
        "https://id-a.example.test");

    assertThrows(InvalidJwtSignatureException.class,
        () -> issuerAValidator.validate(token));
}
```

**This is pseudocode**, because altering JWT claims after signing requires re-signing in the fixture and those helpers are hypothetical. The test's intent: issuer A **must never accept issuer B's public key** merely because `kid` collides or the token claims `iss=A`.

### 20.4. RS checks valid signature but wrong audience

```java
@Test
void validSignatureWithWrongAudienceDoesNotAuthorizeApi() {
    var token = testIssuer.signAccessJwt(
        "PS256", "profile-api", "profile:read");

    assertEquals(401, ordersApi.getOrders(token).statusCode());
    assertEquals(0, ordersRepository.countUnauthorizedReads());
}
```

The helpers are illustrative fixtures. Tests must hit a **real protected API endpoint**, not a public `/health` endpoint.

### 20.5. Key rotation integration test

```text
Given:
  K1 signs JWT with kid=k1
  RS trusts K1 public key

When:
  AS publishes K2 public key, prewarms JWKS cache
  AS switches signing to K2

Then:
  valid K2 token is accepted (correct claims)
  valid unexpired K1 token is accepted only in planned overlap
  K1 token rejected after K1 retirement / policy deadline
  token from untrusted K3 is never accepted
```

For **compromised K1**, do not wait for normal overlap—apply emergency policy and test stopping acceptance of K1 within the published timeline.

## 21. Policy configuration must be versioned and auditable

Allowlists scattered across services are hard to govern:

```text
orders-api: accepts RS256 or PS256
payments-api: accepts PS256 only
profile-api: accepts HS256 or anything from JWKS
mobile-rp: accepts "none" under unexpected compatibility flag
```

In OAuth/OIDC systems, such inconsistency creates **exploitable downgrade paths**, especially when tokens are forwarded across RSs or apps share an issuer.

### 21.1. Practical policy fields

```yaml
policy_id: oauth-access-token-crypto-v4
issuer: https://id.example.test
token_profile: oauth-access-jwt
allowed_jws_algorithms: [PS256]
min_rsa_modulus_bits: 3072
trusted_key_source_ref: issuer-jwks-registry
approved_key_ids: [issuer-key-2026-a, issuer-key-2026-b]
required_key_use: sig
forbidden_algorithms: [none, HS256, RS256]
required_audience: orders-api
expected_type: at+jwt
max_token_lifetime_seconds: 900
review_owner: security-platform-team
policy_version: 4
```

**This is purely a sample configuration**, not a standard Spring/YAML format. `forbidden_algorithms` illustrates one RS's specific policy; another issuer might approve `HS256` with high-entropy keys and a suitable trust boundary. Never treat this as a universal allowlist for every OAuth server.

### 21.2. Change control for crypto policy updates

Every change should record:

- **Who approved** the algorithm/key-length or trust-anchor change.
- **Reason:** compliance, security review, provider support, incident response.
- **Impact:** how many AS/RS/RPs, token lifetimes, JWKS cache TTLs.
- **Migration:** deployment order, rollback constraints, compatibility window, end date.
- **Test evidence:** positive + negative tests, KMS throughput/performance, issuer/audience.
- **Incident escape hatch:** how to quickly disable a compromised key/`alg` without redeploying the entire system if possible.

### 21.3. Monitoring without leaking tokens

Safe metric label examples:

```text
jws_verification_total{issuer_ref="company-op",alg="PS256",result="ok"}
jws_verification_total{issuer_ref="company-op",alg="none",result="denied"}
jwks_refresh_total{issuer_ref="company-op",result="success|failure"}
signing_key_rotation_total{issuer_ref="company-op",result="success"}
crypto_policy_denial_total{reason="weak_key|wrong_alg|wrong_curve"}
```

**Never use raw JWTs, unvalidated token `kid`s, arbitrary issuer URLs, or user IDs as unbounded metric labels.** They create high-cardinality DoS and leak metadata. Log event reason codes and safe references instead of credentials.

### 21.4. Do not rely on `kid`/`alg` as the sole audit evidence

Event:

```json
{
  "event": "jwt_verification_rejected",
  "trusted_issuer_ref": "company-op",
  "token_profile": "oauth-access",
  "alg_observed": "HS256",
  "policy_id": "oauth-access-token-crypto-v4",
  "reason_code": "ALGORITHM_NOT_ALLOWED",
  "result": "DENIED",
  "request_id": "test-request-201"
}
```

`alg_observed` should be a normalized/allowlisted telemetry value rather than logging arbitrary header contents. Avoid logging full JWT headers/payloads/signatures, private keys, HS secrets, or client credentials.

## 22. Migration: upgrading algorithms and key lengths without downtime

Suppose a legacy system signs `RS256` with RSA 2048. New policy mandates `PS256` with RSA 3072:

### 22.1. Inventory

1. List **every issuer/token use**: access JWT, ID token, client assertion, DPoP, JWE.
2. Identify which RS/RP/verifiers **actually** support PS256 and RSA-3072.
3. Verify AS/HSM capability to sign PSS with exact JWA parameters, performance, and key provisioning.
4. Check **max token lifetime**, clock skew, JWKS cache duration, and offline consumers.
5. Find hardcoded `kid`s, JWKS URIs, or outdated algorithm allowlists.

### 22.2. Pre-publish and coordinate consumers

```text
Current:
  sign RS256 / RSA-2048 K1
  verify RS256 / K1

Step A:
  generate RSA-3072 K2 (PS256)
  publish K2 public in trusted JWKS
  deploy verifier policy accepting PS256/K2
  retain limited RS256/K1 acceptance only for existing tokens

Step B:
  AS signs new tokens PS256/K2
  verify both K2-new and K1-old in controlled window

Step C:
  after K1 token expiry + safety margin:
  remove K1 public + RS256 from accepted policy

Step D:
  verify no unknown legacy verifiers and no silent fallback
```

### 22.3. Never perform uncontrolled "downgrade fallbacks"

If KMS PS256 temporarily errors, a signer falling back to HS256 with `change_me` is a **security failure**, even if the token endpoint returns 200. When policy-compliant signing fails, **halt new token issuance or use a pre-approved alternative key/algorithm**. Never let availability optimizations open the door to forged tokens.

### 22.4. Rollback must also obey rules

Rolling back after the AS has already signed PS256/K2 cannot simply revert verifiers to PS256-free RS256/K1; doing so breaks live tokens just issued. Maintain a **compatibility plan** for live tokens. If K2 is compromised, rolling back to K1 may be unsafe if K1 was retired or exposed; evaluate risk and issue fresh keys.

### 22.5. Narrow the acceptance window

During temporary dual acceptance:

- Allow the old algorithm only for the **exact old key IDs and issuer**.
- Never accept **old weak keys from arbitrary JWKS**.
- Consider shorter token TTLs to shorten the migration window.
- Track the rate of old-`alg` tokens without logging credentials.
- Set a **hard removal date** and test that the old algorithm is rejected after that date.

## 23. Incident: private key or signing secret exposed

An exposed HS256 secret or stolen RSA/EC/EdDSA private signing key is high severity: the attacker can **mint forged tokens**, not just replay an existing one.

### 23.1. Indicators

- Private key appears in a repository, CI log, crash dump, or unprotected backup.
- Unusual KMS/HSM sign operations from an unauthorized principal.
- Validly signed JWTs whose claims/issuance lack matching AS audit records.
- Tampered JWKS/trust configuration or unexpected published public keys.
- Sudden appearance of unusual `alg` values or duplicate `kid`s.

### 23.2. Controlled response

1. **Scope** affected issuers, key IDs, algorithms, key usages, clients/RS/RPs.
2. **Stop signing** with the suspected key; disable key/access in KMS/HSM.
3. **Shrink the window where verifiers still trust the old key** per incident policy; invalidate JWKS caches and distribute the new key over trusted channels.
4. Assess **forged/issued JWTs** during the exposure window; you may need to block all tokens signed by the compromised key and revoke related sessions/grants/refresh families.
5. Audit **authorization logs and API actions**, avoiding pasting raw tokens into tickets.
6. Remediate the leak source: CI, repo history, logs, runtime permissions, hardcoded secrets, KMS IAM.
7. Restore issuance/validation with fresh keys and execute E2E verification/negative tests.
8. Monitor RSs/RPs still accepting the old key across all regions/caches; measure actual time-to-block.

**Never guarantee** "removing the key from JWKS kills forged tokens immediately" while RSs still cache old JWKS or pin keys outside JWKS. Coordinate enforcement and measure time-to-deny.

### 23.3. Do not equate secret leaks with bearer token leaks

| Leak type | Attacker capability | Primary response |
| --- | --- | --- |
| **Access token bearer** | Replay existing token within `aud`/`scope`/`exp` | Revoke/denylist, TTL, audit, sender constraint |
| **Refresh token** | Mint new access tokens under grant unless blocked | Revoke family, reuse detection, rotation |
| **HS256 signing secret** | Forge valid token MACs within trust profile | Rotate secret and revoke trust across all verifiers |
| **Asymmetric private signing key** | Forge validly signed JWSs under trusted public key | Disable signing key, remove trust, issue new key |
| **Public verification key** | Usually only verifies signatures; already public | Not inherently a leak incident, yet verify provenance/trust integrity |
| **RS introspection credential** | Query metadata/abuse endpoint per RS privileges | Rotate/disable credential, restrict introspection access |

A public RSA key **is not a signing secret**. Yet if an attacker can **alter the trusted JWKS key**, they can make verifiers trust the attacker's public key—a **trust-store compromise** demanding similarly severe handling.

### 23.4. Do not confuse "changing algorithm" with "revoking all grants"

When migrating from PS256 to a new algorithm for compliance, users do not necessarily need to re-login if planned overlap is safe. On a private key compromise, distrusting old tokens and forcing reauthentication may be mandatory. **Incident scope and policy** decide, never the algorithm name automatically.

## 24. Real-world scenarios

### A — 64-character HMAC secret with low entropy

A team builds an HS256 secret by repeating their company name 8 times. In config it looks long, yet is easily guessed if an attacker knows the naming convention.

**Conclusion:** Length alone is insufficient; generate randomly via CSPRNG/KMS, rotate the weak secret, and audit tokens issued during exposure. Never hash a weak password once and call it a safe 256-bit key.

### B — RSA 2048 meets JWA yet organization mandates ~128-bit strength

An RS256 RSA-2048 token satisfies JWA's RSA minimum, yet **fails an organization's RSA-3072 policy**. Tests must reject when 3072 is required; migration must bound old tokens and deploy new keys.

### C — RS permits algorithms from the header

An RS builds a generic verifier: if header `alg` is HS256, it passes public key bytes as the HMAC secret. Attackers test algorithm confusion and forge JWTs.

**Conclusion:** Pin `alg`, key type, and issuer JWKS; never let headers define trust. Algorithm confusion tests are mandatory.

### D — OP signs ID tokens properly, RS accepts them as access tokens

An OP uses PS256 for both ID and access JWTs. Orders API checks only signature/issuer, skipping `aud` and `typ`.

**Conclusion:** A sound algorithm policy must also **separate token uses** and validate audience/claims. An ID token with `aud=web-client` must never act as an API access token.

### E — Key rotation causes an outage

The AS switches to signing with K2 before JWKS publishes K2 or public caches refresh. RSs know only K1, receive `kid=K2`, and return 401 across the board.

**Conclusion:** Pre-publish JWKS, prewarm verifiers, canary sign, use bounded cache refresh, have a rollback plan, and time-bound old key acceptance.

### F — Private key leaked while JWTs have not expired

An attacker holds RSA private signing key K1; the AS switches to K2, yet RSs trust public K1 for another hour.

**Conclusion:** The attacker can still mint accepted tokens using K1 unless blocked. Execute emergency invalidation of K1 trust and verify time-to-deny; rotating the signer alone is insufficient.

### G — JWE A256GCM uses a fixed IV

A developer creates a 32-byte A256GCM key yet hardcodes an all-zero IV for every JWE.

**Conclusion:** Proper key length **does not rescue** IV reuse; use a JWE library handling AEAD/CEK/IV generation per profile, and test tag tampering and no-reuse.

### H — DPoP proof uses HS256

A client sends an HS256-signed DPoP proof because a generic JWT library defaulted to HMAC; the AS lacks policy and accepts it.

**Conclusion:** DPoP requires asymmetric proofs; validate `alg` allowlist, `jwk`, request binding, `ath`, and replay. Syntactically valid JWT signing is insufficient.

### I — Multiple issuers share the same `kid`

An app caches key lookups keyed solely by `kid`. Issuer B issues a JWT with `kid=main`, matching issuer A. The RS may select the wrong public key/trust.

**Conclusion:** Key registries/caches must be namespaced by **trusted issuer/registration and profile**, never by raw `kid` string alone.

### J — Spring RSA key policy unenforced

A Spring decoder sets `issuer-uri` and checks default RS256 signatures, while the enterprise claims "all RSA JWTs must be ≥3072 bits and PS256."

**Conclusion:** Basic issuer configuration does not prove that policy. Pin PS256, validate modulus bits on trusted JWK/key sources, test wrong `alg`/weak RSA, and disallow fallbacks.

## 25. Practice exercises

### Exercise A — Bits, bytes, and entropy

Calculate byte lengths for 128-, 256-, 384-, and 512-bit keys. Explain why a 32-character secret of all `A`s does not have security strength equivalent to a 32-byte CSPRNG-generated key.

**Hint:** Explain source entropy, not merely string length.

### Exercise B — Choosing algorithms by trust boundary

Given two architectures:

1. An AS and RS reside inside the same process without needing to publish public JWKS.
2. An AS issues JWT access tokens for 30 microservices operated by different teams.

Compare HS256 vs. PS256/ES256 across signing authority, secret/public-key distribution, blast radius, and rotation. When might HS256 be acceptable in case 1? Why does case 2 normally favor asymmetric signing?

### Exercise C — Reading the JWS algorithm table

Evaluate these pairs:

```text
HS256 + 16-byte secret
HS256 + 32-byte CSPRNG secret
PS256 + RSA 1024
PS256 + RSA 3072
ES256 + P-384
ES256 + P-256
ES512 + P-521
EdDSA + X25519 agreement key
```

Identify which violate **key length/curve/type**, and which can be cryptographically sound while still requiring policy/claim validation.

### Exercise D — Blocking `alg=none`

An RP parses JWTs manually and creates a session whenever `sub` exists. Write a negative test for an unsigned `alg=none` token expecting denial. Why is checking `sub`/`exp` without verifying signature/issuer/audience wrong?

### Exercise E — Preventing algorithm confusion

An RS expects PS256 and an RSA public JWKS, yet a generic verifier also accepts HS256. Design an allowlist pinning `PS256` and checking `kty=RSA`, modulus/issuer/`kid`; explain how this stops the public key from being abused as an HMAC secret.

### Exercise F — RSA rotation plan

K1 signs RS256 RSA-2048. New policy requires PS256 RSA-3072, max access-token TTL of 15 minutes, and JWKS caches up to 5 minutes.

Outline the sequence:

1. Generate and publish public K2.
2. Ensure RSs receive K2 before AS signs with it.
3. Switch issuance to PS256/K2.
4. Size the migration window to cover K1 tokens and cache/skew.
5. Retire K1/RS256 on schedule.

Explain why **key compromise** must never wait for the normal K1 retirement schedule.

### Exercise G — JWE AES-GCM

Someone writes:

```text
alg = RSA-OAEP-256
enc = A256GCM
cek = 16 bytes
iv = fixed 12 bytes reused for all tokens
```

Identify the **two flaws** regarding CEK length and IV reuse. Explain why the authentication tag must never be skipped and why successful decryption does not prove the issuer without a signature/trust profile.

### Exercise H — Checking different token types

An AS issues:

```text
ID token:    iss=id.example, aud=storefront-web, alg=PS256
Access JWT:  iss=id.example, aud=orders-api, typ=at+jwt, alg=PS256
DPoP proof:  typ=dpop+jwt, alg=ES256, htm=GET, htu=/orders
```

Describe why these three tokens **are not interchangeable** even when every signature verifies. Identify the issuer/audience/token-use/request-binding checks required at each verifier.

### Exercise I — Spring/Nimbus tests

Based on `PinnedPs256Verifier` and `OrdersJwtDecoderConfig`:

1. Create RSA-3072 K1 signing PS256; verify signature passes.
2. Create RSA-2048 K2; confirm rejection by 3072-bit policy.
3. Sign an RS256 token with K1; confirm rejection by the algorithm allowlist.
4. Use valid PS256 with `aud=profile-api`; confirm Orders RS rejects.
5. Test an unknown `kid` absent from trusted JWKS and `jku` pointing to an attacker URL; ensure no arbitrary key fetch.
6. Test corrupted signatures, expired `exp`, and missing `typ` per policy.

### Exercise J — HSM/KMS permissions

Define IAM permissions for:

- AS signer: permitted to call `Sign` on the token signing key, no private key export.
- RS verifier: permitted to read public JWKS or verify via approved mechanism, never `Sign`.
- Security operator: permitted to rotate/disable keys under approval/audit.
- CI/test pipeline: zero access to production signing keys.

Why should **anyone holding an RSA public key** never be considered able to mint tokens?

### Exercise K — Signing key exposure incident

Private key K1 appears in a CI log. JWKS has published K2, yet RSs still accept K1.

Write a runbook to stop signing, disable K1 trust, invalidate caches, investigate forged tokens, secure logs/backups, issue a new K2 if needed, and verify RSs reject K1 across all regions. Contrast this with an incident where **one bearer access token** was logged.

### Exercise L — Compliance and crypto agility

Provider A supports only RS256 RSA-2048, while the organization mandates ~128-bit strength with RSA-3072/PS256 or ECDSA P-256 per policy. Propose migration options, compatibility boundaries, conditions for a security exception, and when integration must be rejected. Never claim "RSA-2048 always equals 128 bits."

## 26. Pre-production checklist

- [ ] Select cryptographic algorithms based on **token use, issuer, trust boundary, threat model, and security/compliance policy**.
- [ ] Distinguish **key length** from **entropy, security strength, hash output, and JWT length**.
- [ ] Ensure HMAC HS256/384/512 keys meet 256/384/512-bit JOSE/JWA minimums with strong entropy sources.
- [ ] Never use passwords, timestamps, usernames, hardcoded strings, or weak password hashes as signing keys.
- [ ] Ensure RSA JWS keys meet at least 2048-bit modulus per JWA; enforce higher baselines like 3072 when required by policy.
- [ ] Measure RSA modulus on the **parsed public key**, not PEM/JSON string length.
- [ ] Distinguish RSA-PSS, RSASSA-PKCS1-v1_5, and ECDSA; never alter `alg` headers as a substitute for changing schemes.
- [ ] Match ECDSA to exact named curves: ES256/P-256, ES384/P-384, ES512/P-521.
- [ ] Use EdDSA/Ed25519/Ed448 only when JOSE/provider/KMS and policy support them; never confuse Ed25519 with X25519.
- [ ] Ensure JWS verifiers **pin algorithm allowlists** per trusted issuer/client/token profile; never trust token `alg` to widen acceptance.
- [ ] Reject `alg=none` for protected OAuth access/ID tokens outside specially evaluated profiles.
- [ ] Include negative tests for **HS↔RSA confusion**, wrong key type, weak key, wrong curve, compromised `kid`, and malformed headers.
- [ ] Pin JWKS URIs from trusted issuer registration/discovery; never fetch arbitrary `jku`/`x5u`/`jwk` from unverified JWTs.
- [ ] Treat `kid` solely as a selector within the issuer/trust-set namespace; never as a file path, SQL string, or trust grant.
- [ ] Match JWK `kty`/`crv`/`use`/`key_ops`/`alg` against trusted profile policy when present.
- [ ] Never expose private signing keys via JWKS; RSs hold verify-only authority under asymmetric signing.
- [ ] Separate signing keys from JWE decryption, `private_key_jwt`, DPoP, webhook, and opaque-token digest keys per risk policy.
- [ ] Match AES-GCM key length to `enc`, enforce key/IV uniqueness, and validate authentication tags; never hand-roll AEAD.
- [ ] When both confidentiality and issuer authentication are needed, enforce proper JWE signature/trust checks (e.g., nested signed-then-encrypted JWT).
- [ ] Enforce asymmetric policy algorithms, key binding/`ath`/`htu`/`htm`/`iat`/`jti`/nonce on DPoP proofs; do not merely verify signatures.
- [ ] Generate and protect AS private keys in KMS/HSM/secret manager; enforce signing IAM least privilege, auditing, and rotation.
- [ ] Never share signing secrets/keys across dev/test/prod; CI never reads production signing keys.
- [ ] Plan JWKS rotation with pre-publishing/new-key warm-up, bounded old-key overlap, and timely removal of old algorithms.
- [ ] Maintain emergency compromised-key invalidation and procedures forcing RSs to drop old keys, including JWKS caches.
- [ ] Ensure verifiers fail closed on signature/key/JWKS/crypto-provider errors without falling back to HS256/`none`.
- [ ] Never treat a JWT with a valid signature after revocation as valid authorization when policy requires revocation awareness.
- [ ] Enforce **token type, issuer, audience, expiry, scope, tenant, and resource policy** at the RS, not just cryptographic signatures.
- [ ] Verify `aud=client_id`, `nonce` where applicable, `iss`/`sub`, and auth context at OIDC RPs per OIDC profile.
- [ ] Version, own, approve, test, set migration deadlines, and safely monitor algorithm policies.
- [ ] Ensure logs/APM/CI never print raw JWTs, signing secrets, RSA/EC private keys, DPoP private keys, decrypted JWEs, or credential headers.
- [ ] Test key compromise, rotation outages, unknown-`kid` rate limits, cross-issuer confusion, and cache failovers.

## 27. Self-check questions

**1. Does a 2048-bit RSA key provide 2048-bit security strength?** No. 2048-bit RSA is typically estimated at ~112-bit classical security strength, not equal to modulus length.

**2. What is the minimum HS256 secret size per JWA?** At least 256 bits (32 bytes), backed by strong entropy and generation.

**3. Is a guessable 32-character secret sufficient for HS256?** No—length alone is insufficient. Entropy is critical.

**4. Do RS256 and PS256 use the same signature scheme?** No. RS256 uses RSA PKCS#1 v1.5; PS256 uses RSA-PSS, both with SHA-256 per JOSE profile.

**5. What is the minimum RSA modulus for JWS per JWA?** At least 2048 bits; organizations may require stronger.

**6. Can ES256 use P-384?** Not under JWA ES256; it uses P-256.

**7. Does ES512 use P-512?** No. ES512 uses P-521.

**8. Does Ed25519 serve the same function as X25519?** No. Ed25519 is for signatures; X25519 is for key agreement.

**9. If a public RSA key leaks, can an attacker sign JWTs?** Not from the public key alone; however, trust-store/key substitution remains a severe vulnerability.

**10. Why shouldn't many RSs share an HMAC signing secret unnecessarily?** Every RS knowing the secret can also produce valid MACs, increasing blast radius.

**11. Is a JWT header `alg` a trusted security policy?** No. The verifier must pin an allowlist per trusted issuer/client/token profile.

**12. Should `alg=none` be accepted by default for OIDC login?** No under token-protection policy; unsigned tokens lack required issuer proof.

**13. What is HS256↔RS256 algorithm confusion?** A verifier mistakes a public RSA key for an HMAC secret or selects the wrong key type from an untrusted header.

**14. Can `kid` serve as an independent trust anchor?** No. It only selects a key inside an already authenticated trust set.

**15. Why never fetch `jku` from an unverified JWT?** An attacker can point to their own public key or trigger SSRF/token exfiltration.

**16. Should a JWKS publish private keys?** No; public JWKSs for verifiers must never contain private signing material.

**17. Do JWK `alg`/`use` fields replace the verifier's allowlist?** No. Key metadata must be validated against policy; it does not self-grant usage permissions.

**18. In planned rotation, should public K2 be published before the AS signs with K2?** Yes, so verifiers can fetch the key prior to cutover.

**19. If private K1 leaks, is it safe to wait until K1 tokens expire before updating JWKS?** Not by default. Emergency trust removal and cache invalidation may be required.

**20. Does key rotation revoke an individual access token?** No. These are distinct lifecycles and scopes.

**21. How do JWE `alg` and `enc` differ?** `alg` manages/establishes the CEK; `enc` encrypts content with the CEK per profile.

**22. How many bits does A256GCM require for its CEK?** 256 bits (32 bytes).

**23. Can AES-GCM reuse an IV with the same key?** No. Reusing `(key, IV)` is a critical vulnerability.

**24. Does decrypting a JWE automatically prove the AS issued the content?** Not necessarily; trust/signature/issuer checks per profile are still needed.

**25. Do KMS/HSMs automatically verify scopes and audiences?** No. They manage keys and cryptographic operations; AS/RS enforce business/token policies.

**26. Can OIDC ID tokens and OAuth access tokens be swapped because both use PS256?** No. Token purposes, audiences, and claims differ.

**27. Should Orders RS accept a validly PS256-signed JWT with `aud=other-api`?** No. Cryptographic validity is insufficient for authorization.

**28. During a JWKS outage, should signature verification be skipped to keep APIs running?** No. Fail closed or rely on valid trusted caches per security policy.

**29. Does switching the signer from K1 to K2 immediately invalidate K1-signed JWTs?** No while verifiers still trust K1; trust state/caches must be managed.

**30. Besides an `alg` list, what should a sound crypto policy record?** Issuer/token type, allowed key sources/strengths, issuer-audience/claims, signing/verification transitions, owner, version, test evidence, and emergency response.

## 28. Standards and references

- **RFC 7515 — JSON Web Signature (JWS):** protected headers, compact serialization, signature validation, and header parameters.
- **RFC 7516 — JSON Web Encryption (JWE):** key management, content encryption, ciphertext/tags, and compact serialization.
- **RFC 7517 — JSON Web Key (JWK):** `kty`, `kid`, `use`, `key_ops`, JWK/JWKS, and key-management metadata.
- **RFC 7518 — JSON Web Algorithms (JWA):** HS256/384/512, RSA/PS, ECDSA, key size requirements, encryption algorithms, and JOSE key parameters.
- **RFC 7519 — JSON Web Token (JWT):** registered claims and JWT representation.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** canonical key thumbprint.
- **RFC 8037 — CFRG Elliptic Curve Algorithms for JOSE:** EdDSA and OKP keys in JOSE.
- **RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA):** Ed25519/Ed448.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm verification, weak keys, key trust, cross-JWT confusion, and token typing.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** `typ=at+jwt`, token audience/issuer/claims, and resource-server validation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** bearer token theft/replay, client protection, and OAuth security.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** `private_key_jwt`/JWT assertion semantics.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof JWTs, JWK thumbprints, asymmetric algorithm policy, and replay checks.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS identity/sender constraints.
- **RFC 7662 / RFC 7009 — OAuth 2.0 Token Introspection / Revocation:** checking active state and revoking access/refresh tokens independently of signatures.
- **OpenID Connect Core 1.0 / Discovery 1.0:** ID token signatures, algorithm registration, issuer metadata/JWKS, and client authentication context.
- **NIST SP 800-57 Part 1:** key management recommendations and security strength comparisons across algorithm/key types.
- **NIST SP 800-131A:** transitions and usage timeframes for cryptographic algorithms and key strengths.
- **OWASP JSON Web Token Cheat Sheet:** signature flaws, key management, token storage, token sidejacking, and mitigations.
- **Spring Security OAuth2 Resource Server / Nimbus JOSE + JWT documentation:** configuring JWS algorithms, JWT validators, JWKS, key selection, and Spring integration.

**Conclusion:** **Key length is meaningful only alongside algorithm, entropy, security strength, key purpose, and trust boundaries.** HS256 requires sufficiently long random HMAC secrets; RSA JWS has a minimum modulus, while RSA-3072, ES256/P-256, or EdDSA/Ed25519 must be chosen based on risk, compliance, and provider support. **Algorithm policy** must pin allowed algorithms, key types/curves, and key sources per issuer/token profile—never letting the JWT header enable `alg=none`, flip RSA to HMAC, or fetch public keys from an arbitrary `jku`. Managing private keys in KMS/HSM, publishing trusted JWKS, rotating on schedule, handling key compromise immediately, and testing negative paths are essential to keep signatures trustworthy. Ultimately, **a valid signature does not mean valid authorization**: OAuth/OIDC tokens still require issuer, audience, type, expiry, scope, grant/revocation, and resource policy checks so a cryptographically strong token cannot become a vehicle for unauthorized access or replay.
