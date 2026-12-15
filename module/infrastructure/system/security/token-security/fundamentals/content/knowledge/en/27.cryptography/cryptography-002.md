# Symmetric and asymmetric keys

In an OAuth 2.0/OIDC system, the **Authorization Server (AS)** issues access tokens for multiple **Resource Servers (RSs)** such as `orders-api`, `payments-api`, and `reports-api`. To ensure tokens are not tampered with and come from a trusted issuer, many systems use **JWS signatures**. With a **symmetric key**, parties share a single secret key; with an **asymmetric key**, the AS holds the private signing key, while RSs use the public verifying key.

This difference directly shapes the **trust boundary**: if `HS256` is shared between the AS and three RSs, any party holding the shared secret can generate a valid signature. If the AS signs with RSA/ECDSA/EdDSA, an RS can verify using the public key **without being able to forge tokens using only the public key**. However, a valid signature **does not automatically grant authorization**: the RS must still validate `iss`, `aud`, `exp`, `scope`, token type, principal/tenant, and resource-level permissions.

This lesson belongs to the **Cryptography** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module: understanding trust models and the secure token lifecycle; distinguishing JWT, opaque tokens, access/refresh tokens; issuing, validating claims/scope/audience, storing, revoking, and defending against token theft/replay in OAuth 2.0/OpenID Connect.

> **Key takeaway:** "Private key signs, public key verifies" belongs to **asymmetric signatures**. "Public key encrypts, private key decrypts" describes one usage of **public-key encryption**. **Signing** and **encryption** are not equivalent. A signed JWT is **not implicitly encrypted**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish symmetric keys, public/private key pairs, MACs, digital signatures, symmetric encryption, and key agreement.
2. Explain the differences among `HS256`, `RS256`, `PS256`, `ES256`, and `EdDSA`.
3. Distinguish **JWS** (integrity/source authentication under the trust model) from **JWE** (confidentiality), and understand why a JWS Base64URL payload is not secret.
4. Diagram an AS signer with multiple RS verifiers, highlighting the risks of broadly sharing an HMAC secret.
5. Read JOSE `alg`, `kid`, `typ`, JWK, and JWKS, and understand why `kid` is not a trust anchor.
6. Design key generation, storage, distribution, rotation, retirement, and incident response.
7. Connect signing keys to OAuth 2.0/OIDC: ID/access tokens, refresh/opaque tokens, `private_key_jwt`, `client_secret_jwt`, DPoP, and mTLS.
8. Configure JWT validation in Spring Security and use Java JCA to illustrate HMAC/RSA.
9. Prevent `alg=none`, algorithm confusion, attacker JWKS/key injection, token substitution, wrong issuer/audience, and token replay.
10. Build positive/negative test suites for token issuance, verification, rotation, key compromise, and authorization.

## 2. Two fundamental key models

### 2.1. Symmetric key — a shared secret

With **HMAC**, the issuer and verifier use **the same key `K`**:

~~~text
                 Shared secret K
                 /             \
        Authorization Server   Resource Server
            HMAC(K,M)             HMAC(K,M)
               |                     |
         Signature/MAC          Compare the MAC
~~~

- The AS knows `K` to sign/MAC tokens.
- The RS knows `K` to recompute and verify.
- **Every party knowing `K` can create a valid MAC**. Therefore signing authority is not strictly separated from verification authority.
- The key must have sufficient entropy and be distributed only through secure channels/processes.
- If one RS is compromised and leaks the shared `K`, an attacker can forge tokens under that key.

In symmetric encryption (for example AES-GCM), an appropriate shared secret is used for encrypt/decrypt. **Avoid reusing the same key material for both HMAC and encryption** unless a specific protocol designs safe key derivation and domain separation.

### 2.2. Asymmetric key — public and private

~~~text
Authorization Server                     Resource Server
   PRIVATE signing key                      PUBLIC verifying key
          |                                         |
      Sign(M)  -------- signed token ---------> Verify(M,S)
          |                                         |
      Can sign                              Cannot sign from public key
~~~

- The **private key** must be kept secret; only the issuer/signer holds signing authority.
- The **public key** can be published via a trusted JWKS and distributed to many verifiers.
- An RS holding only the public key **cannot generate a valid signature** if the algorithm/key is secure.
- The RS must prove that the public key genuinely belongs to a **trusted issuer**, never trusting a key supplied by the token or an attacker.

A key pair used for **encryption/key agreement** has different semantics from a signing key pair. Do not use a single key pair for all purposes when the scheme or key-usage policy prohibits it.

### 2.3. Operational comparison

| Criterion | Symmetric key | Asymmetric key |
|---|---|---|
| Key that must be kept secret | Shared secret at signer and verifiers. | Private signing key at signer; public key is not secret. |
| Token signing/MAC | HMAC `HS256`. | RSA `RS256`/`PS256`, ECDSA `ES256`, EdDSA. |
| Encryption | AES-GCM, ChaCha20-Poly1305. | RSA-OAEP/key agreement combined with symmetric encryption. |
| Can a compromised RS forge signatures? | Yes, if the shared signing secret is extracted. | No, if it holds only the public verification key. |
| Verifier key distribution | Must remain secret when provisioned to verifiers. | Public key via trusted JWKS/configuration. |
| Rotation | Synchronize secret across all secret holders. | AS rotates private key; RS updates public JWKS. |
| Cost | MACs are typically fast and compact. | Signing/verification has algorithmic cost depending on key type. |
| Incident | Exposure of one shared secret affects every party using it. | Public key exposure does not allow signing; private key exposure remains critical. |

**Asymmetric is not automatically safer in every situation.** Weak private key management, trusting arbitrary JWKS, or misconfiguring `alg` can completely undermine the model.

## 3. Four cryptographic goals often confused

### 3.1. Confidentiality — keeping content secret

Encryption protects content from parties **lacking the decryption key**. For example, AES-GCM protects encrypted data with a secret key, and JWE protects token payloads at the object layer. TLS protects the **transport channel**, yet once a token leaves the TLS channel, copies can still leak in logs/storage.

### 3.2. Integrity — detecting modification

A MAC or signature detects alterations to protected data. A standard compact JWS JWT has:

~~~text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
~~~

**The header/payload in JWS are not encrypted.** Anyone who sees the JWT string can normally read `sub`, `scope`, and `aud` after Base64URL-decoding, even though they cannot modify the payload while keeping a valid signature.

### 3.3. Source authentication — trusting the right signer

A valid HMAC proves **a party knowing the shared secret** created the MAC, which does not necessarily distinguish AS from RS if both hold the key. A digital signature proves **the private key matching the trusted public key** signed the message, though trust binding to `iss`/AS must still be verified.

### 3.4. Authorization and replay are separate layers

A token with `active=true` or a valid signature **does not by itself prove** the user is currently present or holds tenant permissions right now. A stolen Bearer token can be replayed before expiry; you need short TTLs, minimal audience/scopes, HTTPS, secure storage, DPoP/mTLS sender constraints, revocation/state, and object-level authorization.

### 3.5. "Non-repudiation" requires context

Asymmetric signatures can separate signer and verifier, yet legal "non-repudiation" also depends on key custody, certificates, auditing, timestamps, and governance processes. **A JWT signed by an AS is not a handwritten signature of the user identified by `sub` in the payload.**

## 4. Primitives: HMAC, AEAD, RSA, EC, and EdDSA

### 4.1. HMAC differs from a bare hash

~~~text
SHA256(message)             -> unkeyed digest
HMAC_SHA256(key, message)   -> keyed message authentication code
~~~

A homemade **`SHA-256(payload + secret)`** does not replace standard HMAC. Use a crypto library, a high-entropy secret, and separate key usage.

### 4.2. Symmetric encryption: AEAD

**AES-GCM** or **ChaCha20-Poly1305** provides authenticated encryption:

~~~text
AEAD_Encrypt(K, nonce, plaintext, AAD)
    -> ciphertext + authentication tag

AEAD_Decrypt(K, nonce, ciphertext, AAD, tag)
    -> plaintext OR authentication failure
~~~

- With AES-GCM, **never reuse a nonce under the same key**, or confidentiality and integrity can collapse.
- AAD is **authenticated but not encrypted**.
- Choose nonce/tag/key lengths per library and standard; never improvise parameters.
- AEAD authenticates ciphertext under the encryption key; **it does not by itself prove a specific user granted permission**.

### 4.3. Digital signature families

| JOSE algorithm | Primitive | Usage and notes |
|---|---|---|
| `HS256` | HMAC-SHA-256 | Symmetric MAC; verifier can also generate MACs. |
| `RS256` | RSASSA-PKCS1-v1_5 + SHA-256 | RSA signature per JWS, **not RSA encryption**. |
| `PS256` | RSASSA-PSS + SHA-256 | RSA-PSS signature per JWA parameters. |
| `ES256` | ECDSA P-256 + SHA-256 | EC signature; JOSE uses raw `R \|\| S` encoding. |
| `EdDSA` | EdDSA per profile, commonly Ed25519 | Edwards-curve signature; requires provider/library support. |
| `A256GCM` | AES-GCM | **JWE content encryption**, not a JWS signature. |
| `RSA-OAEP-256` | RSA-OAEP key management | Used in JWE, **not for signing JWTs**. |
| `ECDH-ES` | ECDH key agreement | Used to derive keys for JWE, not ECDSA. |

### 4.4. Key agreement does not equal signer verification

ECDH/ECDH-ES performs key agreement/KDF to derive a key given appropriate public/private key material. It does not replace ECDSA/EdDSA signing. Without authenticating the source of the peer's public key, key agreement **does not by itself guarantee the peer's identity**.

## 5. JOSE: JWS, JWE, JWK, JWKS

### 5.1. Three-part compact JWS

~~~text
BASE64URL(protected-header) .
BASE64URL(payload) .
BASE64URL(signature)
~~~

Illustrative protected header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "as-signing-2026-11"
}
~~~

- `alg` is the algorithm **declared by the token** and must be checked against configured policy.
- `typ` can distinguish token purpose per profile, such as `at+jwt` for RFC 9068.
- `kid` helps locate a key within a trusted key set; **it is not by itself evidence of a valid issuer/key**.
- Unverified headers are **untrusted input**.

### 5.2. Five-part compact JWE

~~~text
protected-header .
encrypted-key .
initialization-vector .
ciphertext .
authentication-tag
~~~

Example JWE header:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "payments-encryption-2026-11"
}
~~~

`alg` specifies key management; `enc` specifies content encryption. **JWE does not by default carry an issuer signature.** If both issuer integrity/authentication and confidentiality are required, design a nested JWT (sign then encrypt) or the corresponding JOSE profile; you must **verify both the outer and inner layers** per policy.

### 5.3. JWK public key

Structurally illustrative RSA public JWK:

~~~json
{
  "kty": "RSA",
  "use": "sig",
  "kid": "as-signing-2026-11",
  "alg": "RS256",
  "n": "PLACEHOLDER_BASE64URL_RSA_MODULUS",
  "e": "AQAB"
}
~~~

`n` is a **placeholder, not a valid modulus**. A public JWKS **must not contain** private JWK fields such as RSA `d`, `p`, `q`; never expose private keys in public metadata.

EC public JWK:

~~~json
{
  "kty": "EC",
  "crv": "P-256",
  "kid": "as-ec-2026-11",
  "use": "sig",
  "alg": "ES256",
  "x": "PLACEHOLDER_X",
  "y": "PLACEHOLDER_Y"
}
~~~

For Ed25519, the JWK uses `kty=OKP`, `crv=Ed25519`, and public coordinate `x`; private `d` remains secret.

### 5.4. JWKS holding multiple public keys

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-old",
      "alg": "RS256",
      "e": "AQAB",
      "n": "PLACEHOLDER_OLD_PUBLIC_MODULUS"
    },
    {
      "kty": "RSA",
      "kid": "signing-new",
      "alg": "RS256",
      "e": "AQAB",
      "n": "PLACEHOLDER_NEW_PUBLIC_MODULUS"
    }
  ]
}
~~~

During rotation, the AS can publish **old + new public keys** over a transition period. Do not treat `kid` as a URL, file path, or authorization to download an arbitrary public key from the JWT header.

### 5.5. Key selection must rely on a trusted issuer

~~~text
trustedIssuerConfig
    -> trusted JWKS URI or pinned verifying keys

untrusted JWT header.kid
    -> look up matching key ONLY in trusted key set

then validate:
    signature + allowed alg/key type/use
    issuer + audience + expiry/time + token purpose
    scope + principal type + tenant/resource authorization
~~~

Headers `jku`/`x5u`/`jwk` can contain attacker-supplied URLs or keys. **Do not automatically fetch or trust them from a bearer token** without an evaluated protocol and trust policy. `kid` must also never be interpolated into a file path to read keys off disk.

## 6. AS and multiple RSs: consequences of signing-key distribution

### 6.1. HS256 shared-secret blast radius

~~~mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant O as Orders API
    participant P as Payments API
    AS->>O: Provision shared HMAC secret K via secure config
    AS->>P: Provision same HMAC secret K via secure config
    AS->>AS: Sign JWT using HMAC K
    AS-->>O: JWT HS256
    O->>O: Verify HMAC using K
    Note over O,P: Compromise of K in any RS can enable forgery
~~~

The diagram illustrates **distributing the secret via a secret manager/secure channel**, never sending the key directly like a token response. One secret shared across multiple RSs expands the impact when even a single RS is breached. Keys can be partitioned by resource/trust domain, though strict key governance and rotation are still required.

### 6.2. Asymmetric signing separates the private signer from public verifiers

~~~mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant JWKS as Trusted JWKS
    participant O as Orders API
    participant P as Payments API
    AS->>AS: Sign JWT with private signing key
    AS->>JWKS: Publish corresponding public verification key
    O->>JWKS: Retrieve issuer public JWKS
    P->>JWKS: Retrieve issuer public JWKS
    AS-->>O: Signed access JWT for orders-api
    O->>O: Verify signature, iss, aud, exp, scope
    AS-->>P: Signed access JWT for payments-api
    P->>P: Verify signature, iss, aud, exp, scope
~~~

**Sharing the same public key does not mean a token is valid at every RS**: `payments-api` must reject a JWT with `aud=orders-api` even if the signature verifies with the same AS key.

### 6.3. Four groups of private keys not to confuse

| Key | Holder | Purpose |
|---|---|---|
| **AS private signing key** | Issuer/AS, HSM/KMS where appropriate | Sign access/ID JWTs per issuer profile. |
| **OAuth client private key** | Confidential client | `private_key_jwt` client authentication or registered mechanism. |
| **DPoP private key** | Client/token holder | Sign proofs binding a token to the key. |
| **mTLS client private key** | Client or workload identity | Prove identity in the TLS handshake; can certificate-bind access tokens. |

**A client key does not grant authority to sign tokens like the AS.** Proving client identity and the AS granting scopes/claims must be enforced as two separate steps.

## 7. How does HS256 sign a JWT?

### 7.1. Signing input is fixed bytes

~~~text
H = BASE64URL(UTF8(serialized-protected-header))
P = BASE64URL(UTF8(serialized-payload))

SigningInput = ASCII(H + "." + P)

S = HMAC_SHA256(K, SigningInput)

JWS = H + "." + P + "." + BASE64URL(S)
~~~

The verifier uses the **exact signing input from the token**, without re-serializing JSON to check. Token strings can differ even with semantically identical JSON due to whitespace and key ordering.

### 7.2. HMAC secrets must have high entropy

`HS256` cannot turn a weak password into a strong key. Generate **at least 256 bits of secret entropy** using an appropriate CSPRNG, store it in a secret manager, and provision it only to the appropriate trust domain. A secret like `"myjwtsecret"` risks offline guessing if an attacker obtains a JWS signing input/signature.

**Never embed HMAC secrets in mobile apps, public JavaScript, source code, logs, or container images.** Anyone who extracts the secret can generate valid MACs.

### 7.3. A valid HMAC is still insufficient

The RS must verify `iss`, `aud`, `exp`/`nbf`, `typ`/token purpose, `scope`, principal type, tenant, and object-level policies. The signature protects the claims content but does not prove the claims have **appropriate meaning at the current endpoint**.

### 7.4. When is HS256 a justified choice?

It fits better when signer and verifier reside in the **same tight trust domain**, few parties hold the secret, rotation is controlled, and there is no need to separate signing authority from verification authority. When an AS serves many RSs or external partners, asymmetric signing generally improves boundaries by **not distributing signing secrets to RSs**.

## 8. Asymmetric: RSA, RSA-PSS, ECDSA, EdDSA

### 8.1. RSA RS256 differs from RSA PS256

- `RS256`: RSA PKCS#1 v1.5 signature with SHA-256 per JWA.
- `PS256`: RSA-PSS signature with SHA-256 and standard JOSE parameters.
- Although the same RSA key might be technically usable across signature schemes, **the validator must enforce the exact contracted algorithm**, not accept anything labeled "RSA".

**Java `Cipher` must not be used to verify RSA JWS signatures**; signing/verification must go through the `Signature` API or a JOSE library.

### 8.2. ECDSA ES256 and encoding pitfalls

`ES256` uses ECDSA P-256 + SHA-256. JOSE represents the signature as **raw fixed-length `R || S`**, whereas Java JCA `Signature` normally uses **ASN.1 DER ECDSA signatures**. Avoid writing custom DER/raw conversions without full mastery; use a tested JOSE library.

### 8.3. EdDSA/Ed25519 requires provider support

Ed25519 belongs to the EdDSA family; keys are compact and have a distinct signing/verification profile. Both AS and RS require JOSE/JCA support, trusted public JWKs with `kty=OKP`/`crv=Ed25519`, and compatible compliance requirements. **Do not switch `alg` to EdDSA before verifiers support it.**

### 8.4. Key sizes and operational lifetime

Do not use 1024-bit RSA for modern JWT signing; reference policies requiring at least **2048-bit RSA or higher**, with EC P-256/Ed25519 per corresponding security strength. Algorithms are not compared bit-for-bit by equating 256-bit EC to 256-bit RSA. Choose based on organizational standards and crypto-agility capability.

### 8.5. A valid signature under an attacker's key is worthless

An attacker can generate their own RSA pair and sign a JWT containing `sub=admin`. Mathematical verification succeeding with the attacker's public key **does not make the JWT trustworthy**. The RS only accepts public verification keys bound to a **trusted issuer** with the proper token profile and allowed `alg`.

## 9. Verifying JWTs: the right key does not mean accepting the token

A Resource Server must not build a "JWT verifier" by simply **Base64-decoding the payload** and reading `sub`/`role`. It must verify both the signature and all semantic constraints.

### 9.1. Mandatory validation layers per profile

1. **Select the right trust configuration:** The API pre-determines trusted issuers and permitted token types.
2. **Bounded parsing:** The token is well-formed within size/depth limits; reject unexpected formats/JWE/JWS.
3. **Algorithm allowlist:** Accept only `alg` values configured for the issuer/resource with matching key types; reject `none` unless explicitly permitted by a special profile (real access tokens require proper protection).
4. **Trusted key source:** Select the verification key from the issuer-bound key set, not from arbitrary header URLs.
5. **Cryptographic verification:** Verify the signature/MAC over the exact JWS signing input.
6. **Issuer:** `iss` matches a trusted issuer exactly.
7. **Audience:** `aud` contains the exact target API; do not assume "issued by AS means valid here."
8. **Time:** `exp`, `nbf`, `iat`, and lifetime/clock-skew constraints per profile.
9. **Purpose:** Access JWT vs. OIDC ID token vs. client assertion vs. DPoP proof; enforce `typ`/token profile and issuer-specific contract.
10. **Authorization:** Scope/permissions, principal type, tenant, object ownership/ACL, and session/grant state if required.
11. **Sender constraint:** DPoP/mTLS proof and confirmation/binding when required by the token profile.
12. **Revocation:** State, denylist, or strategic TTL; **a valid signature does not make a revoked token valid**.

### 9.2. `alg=none` and algorithm confusion bugs

An attacker modifying a JWS header to:

~~~json
{"alg":"none","typ":"JWT"}
~~~

must not cause the RS to skip signature checking. Similarly, if the RS expects `RS256` but is tricked into processing `HS256` using **the public RSA key bytes** as an HMAC secret, the attacker can forge a MAC using the publicly known key—a classic **algorithm confusion** flaw.

**Rule:** Never determine the trusted algorithm solely from the header; configure allowlists and key type/usage/issuer associations. Modern libraries help prevent this class of flaw, but applications still need proper configuration.

### 9.3. Unknown `kid` does not permit arbitrary key fallback

If a token presents `kid=unknown-999`, the RS may **refresh JWKS from the trusted issuer per policy** to support rotation, but must never:

- Fetch keys from a URL declared by the token.
- Try a default HMAC secret.
- Let the token pass simply because JWKS was unavailable.
- Cache negative key IDs forever or trigger a JWKS fetch storm from attacker-generated random `kid` values.
- Skip issuer/audience checks once a key verifies the signature.

### 9.4. Right key, wrong audience

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

If `payments-api` verifies the signature using the right public JWKS yet **skips `aud`**, an Orders token can be misused at Payments. This is **token substitution**, not a signing algorithm flaw. RS-side `aud` validation is required by OAuth access token contracts/profiles.

### 9.5. An ID token is not an access token

An OIDC ID token with `aud=shop-web` is consumed by the **OIDC Client** to verify a login outcome; it is not sent as a Bearer token to `orders-api`. An RS checking signature/issuer while skipping token purpose may mistakenly accept an ID token, client assertion, or other JWT.

Under the **JWT Profile for OAuth 2.0 Access Tokens (RFC 9068)**, an access JWT has a specific token type/profile (e.g., `typ=at+jwt`) and must still validate issuer, audience, and profile claims. **Do not mechanically apply all ID token rules to access tokens**, or vice versa.

### 9.6. A JWT does not necessarily represent an end user

A token from a **Client Credentials Grant** may carry a `sub` referring to a service principal or the client's `client_id`. Even with a valid signature, a user-only endpoint like `GET /me` must still reject it if there is no trusted user authentication/delegation. **Public key verification only checks who issued the token, not the semantic role of the principal.**

## 10. Key lifecycle: generation, publication, rotation, retirement, incident response

### 10.1. Key states by role

~~~mermaid
stateDiagram-v2
    [*] --> GENERATED
    GENERATED --> PREPUBLISHED: Publish verifier key if needed
    PREPUBLISHED --> ACTIVE: Sign new tokens with key
    ACTIVE --> VERIFY_ONLY: Stop signing, retain verification
    VERIFY_ONLY --> RETIRED: All relevant tokens no longer accepted
    ACTIVE --> COMPROMISED: Key exposure or suspected compromise
    VERIFY_ONLY --> COMPROMISED: Key exposure or suspected compromise
    COMPROMISED --> DISABLED: Emergency revoke/deny and replace
    RETIRED --> [*]
    DISABLED --> [*]
~~~

This is an **operational model**, not a mandatory JOSE key-state machine. In practice, key rotation involves the **key-management service, issuer deployment, RS JWKS caches**, and token lifetimes.

### 10.2. Properly sequenced asymmetric rotation

A typical plan:

1. AS generates key pair **K2** inside an HSM/KMS or secret-managed environment, keeping the private key secret.
2. AS publishes **public K2** in trusted JWKS while still signing new tokens with **private K1**.
3. Wait for RS caches to observe K2 per the rollout strategy; measure JWKS refresh/`kid` propagation.
4. AS starts signing new tokens with K2, setting header `kid=K2`.
5. During the transition window, JWKS contains both **public K1 and public K2** so RSs can verify unexpired old K1 tokens.
6. Stop issuing tokens with K1; account for maximum token TTL, cache propagation, and clock skew.
7. Once no valid tokens require K1 verification, **retire K1** from JWKS and destroy private K1 per policy.
8. Verify canary tokens across all RSs/regions before and after the switch.

### 10.3. Illustrative rotation timeline

~~~text
Day 0 08:00   Publish public K2 in issuer JWKS.
Day 0 09:00   RS caches refreshed, K2 visible.
Day 0 10:00   AS signs new JWT with private K2 (kid=K2).
Day 0 10:30   Last JWT signed with K1 naturally expires.
Day 0 11:00   Retire public K1 after measured safety margin.

Verification:
  K1-signed token before expiration -> accepted only if still valid.
  K2-signed token -> verify with trusted public K2.
  Wrong issuer/audience -> rejected even when signature valid.
~~~

The timings are **examples**, not a universal "one hour is enough" rule. If the AS has refresh flows, long token lifetimes, replay grace periods, multiple regions, or long caches, the plan must account for them. **Never rely on a fixed schedule without measuring caches and actual token validity.**

### 10.4. Do not remove the old public key too early

If K1 tokens remain valid until 10:30 but the AS deletes public K1 at 10:01, RSs may reject legitimate users en masse. When uncompromised, keep **verify-only public key K1** until outstanding K1 tokens expire per policy.

If **private K1 is leaked**, keeping K1 as a verifier is dangerous because an attacker can keep signing forged tokens. Emergency rotation must **stop trusting K1**, revoke/deny related tokens, and reauthorize/reissue despite potential disruption. **Never mechanically retain K1 until expiry** once the key is compromised.

### 10.5. HS256 rotation requires synchronizing the secret

With a symmetric key:

~~~text
K1 -> old HMAC secret
K2 -> new HMAC secret

AS switches to K2 only when verifiers can validate K2 tokens.
Verifiers retain K1 temporarily for existing signed tokens.
After retirement, K1 must be removed from every signer/verifier.
~~~

Limit where K2 is distributed and verify that RSs have permissions to read the secret. If an RS holds only K1 while the AS already signs with K2, requests fail. If both K1/K2 remain accepted too long, the key surface widens. **Every verifier holding the new HMAC secret can also sign**—rotation does not fix the shared-key trust boundary.

### 10.6. JWKS cache and unknown `kid`

JWKS is typically cached per HTTP/provider policy. RSs should perform bounded refreshes upon seeing a new `kid`, enforcing rate limiting and handling key-mismatch failures. **A JWKS endpoint outage** is never a reason to accept unverified JWTs. With unexpired cached keys, the application may continue verifying under a strict cache policy; do not extend trust indefinitely when issuer key state is unknown.

## 11. Protecting private keys and secrets at runtime

### 11.1. Key generation

- Use a **CSPRNG** and a standard crypto library. RSA/EC/Ed25519 key pairs must be generated via the proper algorithm API/provider.
- Set security strength and key sizes per organizational standards; never craft RSA primes or custom EC curves yourself.
- Never derive keys from usernames, timestamps, regular `Random`, or weak passwords.
- Production, staging, and dev environments need proper key isolation; never share a private signing key across environments just for testing convenience.
- Separate **signing**, **encryption**, **client authentication**, and **sender proof** keys.

### 11.2. Key storage: secret manager, KMS, HSM

| Mechanism | Goal | Notes |
|---|---|---|
| **Secret Manager** | Distribute shared secrets/private keys under RBAC and rotation policy. | Never dump secrets into environment diagnostics, crash logs, or CI outputs. |
| **KMS signing API** | Sign without the app reading the raw private key per service policy. | Manage key IAM, algorithms, rate limits, latency, and revocation. |
| **HSM** | Protect key material in dedicated hardware/trusted boundary. | Key export policies, backup, failover, key generation, and auditing. |
| **Java KeyStore/PKCS#12** | Store/read keys at runtime per configuration. | Protect keystore passwords, file permissions, and lifecycle; copying the file leaks the key. |
| **JWKS public endpoint** | Publish public verification keys. | Public fields only; TLS, issuer binding, caching, and integrity. |

**A public JWKS is not a place to store a symmetric HMAC secret.** A JWK with `kty=oct` carries a symmetric secret; **never expose it in a public JWKS**.

### 11.3. IAM least privilege for signing keys

- Only the AS signing workload may invoke `Sign` with the issuer private key.
- RSs only need verify/public JWKS; do not grant KMS sign permissions.
- CI/CD pipelines do not need to read production private keys to run unit tests.
- Audit key-use events by service identity and security policy without logging raw private keys.
- Separate duties for approving key rotation, revocation, distribution, and rollback.
- Protect backups, log snapshots, container layers, and support bundles.

### 11.4. Key compromise differs from token compromise

A stolen access token allows replay **within that token's scope/audience/lifetime** if it is a Bearer token. **A leaked AS private signing key** can allow an attacker to mint new tokens with forged claims until trust in the key is severed—a far larger incident. **A leaked shared HS256 secret at an RS** can likewise enable token forgery. Rotation, denylisting, and reissuance must match the type of compromised credential.

### 11.5. Avoid arbitrary key export

If KMS/HSM supports internal signing, do not export the private key to files/`tmp`/containers merely because a JWT library is easier to use that way. Choose a signer adapter/JOSE integration that supports KMS signing where appropriate and benchmark performance. Avoid exposing private keys/secrets in metrics, stack traces, or object `toString()` methods.

## 12. Encryption in token security: when is JWE needed?

### 12.1. JWS, JWE, and TLS serve different boundaries

| Measure | Protects | Does not automatically do |
|---|---|---|
| **HTTPS/TLS** | Confidentiality/integrity of the connection between two endpoints. | Hide the token from processes/logs after TLS termination. |
| **JWS** | Integrity/source verification per signing-key trust. | Encrypt claims from the token holder. |
| **JWE** | Payload confidentiality for recipients holding the proper key. | Grant authorization or provide an inner issuer signature by default. |
| **Disk encryption** | Stored data against lost drives/backups per threat model. | Stop apps/DB accounts authorized to read plaintext. |
| **Opaque reference token** | Avoids exposing claims in the token string by contract. | Prevent bearer replay if the token is stolen. |

### 12.2. Hybrid encryption

In JWE, a **Content Encryption Key (CEK)** normally encrypts plaintext using AEAD; the CEK is protected/derived via a key-management scheme.

~~~text
JWE recipient public key / agreed key material
       |
Key management (e.g., RSA-OAEP-256 or ECDH-ES)
       |
Content Encryption Key (CEK)
       |
AEAD encryption (e.g., A256GCM)
       |
Ciphertext + tag, plus protected header
~~~

Do not use an RSA private signing key to encrypt plaintext with a homemade scheme; use a **JWE library** with specific algorithms, key usage, and a recipient profile. JWE encryption is not by itself an AS signature.

### 12.3. Sensitive JWT claims and data minimization

A JWS access token may include `email`, `phone`, `address`, or `roles`. Anyone holding the token can read the payload if unencrypted. If claims are sensitive:

1. **Minimize claims in the token**; include only fields needed by the RS.
2. Consider an **opaque access token** if you want the RS to look up metadata instead of exposing a payload.
3. Consider **JWE** when token-layer payload confidentiality is required and recipients support decryption.
4. Protect transport/storage and never log tokens.
5. Do not dump raw PII into JWTs just because encryption is used; the payload is still accessible at recipients.

### 12.4. AES-GCM nonce reuse is a critical flaw

If the same AES-GCM key and the same nonce are used twice, security guarantees can collapse. Let the crypto library/JOSE implementation manage IVs/nonces safely per scheme, track/count appropriately if calling lower-level APIs directly, and use the full authentication tag per profile.

### 12.5. When an encrypted JWT is used as an access token

The Resource Server must decrypt **per the registered profile**, and if it contains a nested signed JWT, verify its signature/issuer/audience/expiry and purpose. **Successful decryption does not automatically authorize the request.** Do not accept arbitrary JWEs if the API only supports signed access JWTs/JWS.

## 13. Key roles in OAuth 2.0 and OIDC

### 13.1. ID token: a JWT for the OIDC Client

An OIDC ID token is normally **signed by the OP** so the Client checks `iss`, `sub`, `aud` (client ID), expiration, `nonce` when applicable, and profile requirements. **An ID token is not an access token to send to UserInfo/Resource Servers.**

### 13.2. Access token: JWT or opaque

- **JWT access token:** RS uses the AS's signing key/public JWKS per profile to verify, then checks scope/tenant/object policy.
- **Opaque access token:** RS introspects/looks up via a trusted source; "opaque" does not automatically mean "unsigned" in every internal implementation.
- **Bearer access token:** can be replayed if leaked; the signing algorithm does not replace bearer transport protection.
- **Sender-constrained access token:** RS additionally verifies proof key/certificate binding per profile.

### 13.3. Refresh token and authorization code

A refresh token is typically an opaque reference credential whose rotation/revocation/token family is managed by the AS; **never send it to an RS**. An authorization code is a short-lived, one-time credential bound to client/redirect/PKCE per flow. Do not treat refresh tokens and authorization codes as JWT access tokens merely because they are strings.

### 13.4. `client_secret_jwt` and `private_key_jwt`

These are **OAuth client authentication methods at the token endpoint**, not access token types for an RS.

| Method | Key material | Meaning |
|---|---|---|
| `client_secret_jwt` | Corresponding shared client secret. | Client signs a JWT assertion using HMAC per registration/profile. |
| `private_key_jwt` | Client's private signing key. | Client signs a JWT assertion; AS verifies using the registered public key. |
| `client_secret_basic` | Client ID + client secret via HTTP Basic over TLS. | Confidential client authentication; not user authentication. |
| mTLS client authentication | Client certificate/private key. | Proves client identity at the TLS layer per registration. |

Client assertion `iss`/`sub`/`aud`/`exp`/`jti` carry semantics and constraints per RFC 7523 and profile. **The AS public JWKS used for ID/access token signing is not the client JWKS used for `private_key_jwt`** unless an explicit, secure configuration requires otherwise. A client must not use an assertion it signed to turn itself into an access-token issuer.

### 13.5. Distinguish client authentication from user consent

A validly signed `private_key_jwt` only proves **the client possesses the registered private key**. It does not prove the end user consented to `payments:refund`, elevate a Client Credentials Grant into user permissions, or replace tenant/resource authorization.

## 14. DPoP and mTLS: possession keys differ from AS signing keys

### 14.1. DPoP proof

With **DPoP (RFC 9449)**, the client creates a proof JWT signed with a **client-controlled private key**. The token is bound by the AS to the corresponding public key (per profile). The RS validates the proof signature, method/URI/time/`jti`, `ath` when applicable, and token confirmation key binding.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Request access token with DPoP proof
    AS->>AS: Verify proof and bind token to client key
    AS-->>C: Sender-constrained access token
    C->>RS: Token + DPoP proof for HTTP method/URI
    RS->>RS: Validate token, proof, key binding and replay
    RS-->>C: Protected resource when authorized
~~~

**The DPoP private key is not the AS signing key.** An attacker holding a copy of the access token without the proof key will find replay much harder, provided the RS validates proofs properly. If the attacker compromises the client's private key/process itself, risk remains.

### 14.2. mTLS certificate-bound access token

Under **RFC 8705**, a client certificate and private key can be bound to an access token. The RS must verify the TLS peer certificate/confirmation binding per profile. **Never trust an `X-Client-Cert` header sent arbitrarily by callers**; if TLS terminates at a gateway, identity forwarding requires a strict trust boundary and internal channel authentication.

### 14.3. HMAC/signature still does not prevent replay without binding

A JWS signature proves the token bytes were not altered; **it does not prove the current HTTP request belongs to the original client**. DPoP/mTLS adds a possession requirement, yet **does not replace** `iss`, `aud`, `scope`, token TTL, revocation, or object-level authorization.

### 14.4. Key rotation and sender binding

When a client rotates its DPoP/mTLS key, old access tokens bound to the old key **do not automatically transfer to the new key**. Request new tokens and handle old tokens per policy. Never disable binding just to make "rotation easier."

## 15. Java JCA: illustrative HMAC-SHA-256

Using Java `Mac` for illustration rather than writing HMAC via digest concatenation. Comparison should avoid data-dependent string timing leaks.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacExample {
    private HmacExample() {}

    public static byte[] computeMac(byte[] secret, byte[] message)
            throws Exception {

        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("HS256 key too short");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    public static boolean verifyMac(
            byte[] secret, byte[] message, byte[] candidateMac)
            throws Exception {

        if (candidateMac == null || candidateMac.length != 32) {
            return false;
        }

        byte[] expected = computeMac(secret, message);
        return MessageDigest.isEqual(expected, candidateMac);
    }

    public static void demo(byte[] secretFromSecretManager)
            throws Exception {

        byte[] message = "signed-data".getBytes(StandardCharsets.UTF_8);
        byte[] mac = computeMac(secretFromSecretManager, message);

        if (!verifyMac(secretFromSecretManager, message, mac)) {
            throw new IllegalStateException("HMAC failure");
        }
    }
}
~~~

**Security constraints and conditions:**

- `secretFromSecretManager` must have **real entropy**, not 32 bytes of a repeated password; checking `length >= 32` does not prove entropy.
- The code signs an illustrative `message`, **not a JWT**: creating a JWS requires signing `base64url(header).base64url(payload)` properly and following JOSE encoding.
- `MessageDigest.isEqual` helps avoid application-branch byte-by-byte timing leaks, yet **does not guarantee absolute timing invariance across the entire request**.
- Do not write secrets, credential-bearing messages, or MACs to logs unnecessarily.
- Do not share this HMAC secret across all RSs if you need to separate signer/verifier authority.
- Never use `HS256` to sign tokens in public frontend applications where a secret cannot be protected.

## 16. Java JCA: RSA signing and verification with public/private keys

Example using the `Signature` API for RSA PKCS#1 v1.5 with SHA-256, corresponding to the signing primitive in `RS256`; **do not manually build JOSE Compact Serialization**.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

public final class RsaSignatureExample {
    private RsaSignatureExample() {}

    public static byte[] sign(PrivateKey privateKey, byte[] message)
            throws Exception {

        Signature signature = Signature.getInstance("SHA256withRSA");
        signature.initSign(privateKey);
        signature.update(message);
        return signature.sign();
    }

    public static boolean verify(PublicKey publicKey,
            byte[] message, byte[] detachedSignature) throws Exception {

        Signature verifier = Signature.getInstance("SHA256withRSA");
        verifier.initVerify(publicKey);
        verifier.update(message);
        return verifier.verify(detachedSignature);
    }

    public static void demoForLearning() throws Exception {
        // Ephemeral test key. In production keep private key in KMS/HSM.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair pair = generator.generateKeyPair();

        byte[] message = "signed-data".getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(pair.getPrivate(), message);

        if (!verify(pair.getPublic(), message, signature)) {
            throw new IllegalStateException("Signature failed");
        }

        // Public key alone cannot create a valid signature.
        // Never export or log pair.getPrivate() in production.
    }
}
~~~

### 16.1. RSA-PSS is a different algorithm

If `PS256` is needed, Java JCA typically uses `Signature.getInstance("RSASSA-PSS")` with a JWA-compatible `PSSParameterSpec` (SHA-256, MGF1 SHA-256, salt length 32, trailer field 1). **Do not switch from `SHA256withRSA` to `PS256` merely by editing the JWT header**; you must sign and verify with the exact primitive and parameters.

### 16.2. Do not build ECDSA JWTs manually from JCA signatures

ECDSA JCA normally returns DER; JOSE `ES256` requires raw `R || S`. Without accurate conversion, signatures are incompatible or trigger parser bugs. Use a tested JOSE library instead of packing bytes manually. Likewise, EdDSA/Ed25519 must match JWK/`alg`/provider support on both AS and RS.

### 16.3. Do not store private keys indefinitely in environment variables

A private key loaded into an application process can leak via memory dumps/snapshots/diagnostics. When feasible, use a **KMS/HSM signer** keeping the private key non-exportable and scoping permissions/signing operations via IAM. The Java demo generates an ephemeral key solely for learning, **not as a production operational pattern**.

## 17. Spring Security Resource Server: verifying JWTs with trusted JWKS

With **Spring Security OAuth2 Resource Server**, an application can verify access JWTs against an issuer and public JWKS. The following example targets **Spring Security 6.x**, verifying `RS256`, issuer, and audience. It does not replace scope, tenant, object ACL, or sender-bound proof checks.

### 17.1. Decoder with allowed algorithm

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class JwtValidationConfig {
    private static final String ISSUER = "https://login.example.com";
    private static final String AUDIENCE = "orders-api";

    @Bean
    NimbusJwtDecoder jwtDecoder() {
        // JWKS URI is trusted configuration, NOT a JWT header URL.
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://login.example.com/oauth2/jwks")
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Audience is not accepted",
                        null
                    )
                );

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime, audience
            )
        );
        return decoder;
    }
}
~~~

Explanation:

1. `withJwkSetUri` uses the **trusted issuer's** JWKS, never reading a URL from the token's `jku`.
2. `jwsAlgorithm(RS256)` pins the accepted algorithm, preventing tokens from selecting `HS256` or `none`.
3. `JwtValidators.createDefaultWithIssuer` handles the issuer and default checks, including timestamps per Spring version.
4. The `audience` validator explicitly requires `orders-api`; **never assume Spring infers audience from issuer automatically**.
5. If using RFC 9068, you also need a token-profile/purpose validator such as `typ=at+jwt`; this snippet does not check that automatically.
6. `scope`/tenant/ownership must be enforced at the appropriate authorization layer.
7. Public JWKS caching, unknown `kid`, clock skew, and timeouts must be tested against your actual provider/version.

### 17.2. SecurityFilterChain checking scopes

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersSecurityConfig {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http)
            throws Exception {

        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults())
            )
            .build();
    }
}
~~~

**`hasAuthority("SCOPE_orders:read")` does not mean the user can read every order.** The Resource Server must check owner/tenant/ACL, order state, and business policy. User-only endpoints must also verify a USER principal rather than accepting a service token and trusting an `X-User-Id` header from the request.

### 17.3. When JWKS has not yet seen a new `kid`

~~~text
K1: trusted old public key
K2: new public key, prepublished in trusted issuer JWKS

Token kid=K1, not expired, issuer/aud valid:
    verify using K1 if key still authorized.

Token kid=K2:
    refresh JWKS from trusted URI with bounded policy.
    verify with K2 if available.

Token kid=attacker-key, URL jku=attacker.example:
    reject; never download attacker-supplied key.

Trusted JWKS service down:
    do not accept unverified tokens.
    apply strict cache/outage policy.
~~~

**Public-key rotation differs from grant/token revocation.** Switching signing keys on the AS does not invalidate all refresh tokens or sessions; independent policies are required.

## 18. Authorization Server: using the private key after checking the grant

### 18.1. Do not treat the signer as the authorization engine

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant P as Grant and Resource Policy
    participant K as KMS/HSM Signer
    participant RS as Resource Server
    C->>AS: Token request under valid OAuth grant
    AS->>P: Verify client, subject, consent, scope, audience
    P-->>AS: Approved token claims
    AS->>K: Sign JWS signing input with authorized private key
    K-->>AS: Digital signature
    AS-->>C: Access JWT
    C->>RS: Bearer access JWT
    RS->>RS: Verify AS key and token claims, apply resource ACL
    RS-->>C: Protected result only when authorized
~~~

KMS/HSM can sign whatever bytes are submitted, but **it does not know whether the user is authorized for a refund**. The AS must compute proper claims before requesting a signature; the RS must also enforce permissions at the target API.

### 18.2. A properly signed token can still grant wrong permissions

If the AS has a bug and emits `scope=payments:refund` for an unauthorized user, the `RS256` signature can be completely valid. This is an **issuance policy vulnerability**, not signature math failure. Tests must prove issued scopes never exceed client registration, current grant/consent, user/service permissions, resource, and tenant policies.

### 18.3. Multiple token types may share one issuer key

An OP may issue an **ID token (`aud=shop-web`)**, an **access token (`aud=orders-api`)**, and **client assertion/token exchange profiles**. Even when signatures all verify against the same public JWKS, the RS must validate **token type, audience, issuer, lifetime, and principal semantics**. When reducing cross-JWT confusion, consider separating signing keys/issuers by purpose, yet **never skip type checks**.

### 18.4. Least privilege for KMS/HSM

- The AS signing service is permitted to invoke `Sign` with the registered issuer key.
- Resource Servers may only read the public JWKS; never grant `Sign` permissions to an RS.
- CI/test uses test key pairs, never the production private signer.
- Never log raw private keys, test-sign arbitrary user-supplied data, or export keys from an HSM merely for debugging convenience.
- Rotation controllers and operators require IAM/auditing/two-person controls where risk demands.

## 19. Migrating from HS256 to asymmetric signatures

You cannot switch `HS256` → `RS256`/`PS256` merely by changing the `alg` header: you must change cryptographic primitives, keys, trust configurations, JWKS, and verifier behavior.

### 19.1. Execution plan

1. **Inventory:** List ASs, RSs, audiences, issuers, HS256 secrets, token TTLs, secret storage locations, and clients/partners.
2. **Generate K2:** Create an RSA/EC/EdDSA signing key pair per policy, keeping the private key inside a KMS/HSM/secret-managed signer.
3. **Publish:** Publish public K2 in the issuer JWKS over trusted HTTPS while protecting private material.
4. **Prepare verifiers:** Configure explicit algorithm allowlists and issuer/audience/key-usage policies across RSs; canary-test K2.
5. **Switch AS signer:** Begin issuing tokens with private K2/`kid=K2` once verifiers are ready.
6. **Transition:** During the necessary window, RSs may support **two explicitly configured profiles** to handle legacy HS256 tokens until expiration; never let `alg` pick key sources arbitrarily.
7. **Retire old secret:** Stop signing HS256, reject legacy tokens after the policy window, and delete the HS256 secret from RSs/configs/CI.
8. **Verify:** Measure errors, JWKS propagation, wrong-algorithm rejections, and ensure no endpoint still accepts HS256 outside policy.

### 19.2. Pitfall: dynamically selecting algorithms from the JWT header

**Wrong:**

~~~text
if header.alg == "HS256":
    verify using publicRsaKeyBytes as HMAC secret
else if header.alg == "RS256":
    verify using embedded header.jwk
else if header.alg == "none":
    accept payload
~~~

**Right in principle:**

~~~text
trusted issuer + token profile
    -> configured allowed algs and key types
    -> issuer-trusted key source or secret
    -> signature/MAC verification
    -> issuer/audience/time/purpose validation
    -> scope/tenant/object authorization
~~~

Never accept unverified JWTs to reduce outages. If security policy forbids dual acceptance, opt for **immediate reissuance with controlled disruption** rather than keeping HS256 longer; document a clear migration plan.

## 20. Threat model: common key and JWT pitfalls

| Mistake/attack | Consequence | Countermeasure |
|---|---|---|
| Weak HS256 secret | Attacker guesses secret offline given one token. | CSPRNG, sufficient entropy, secret manager. |
| HS256 secret shared across many RSs | One compromised RS can forge tokens. | Asymmetric signing or strict trust-domain isolation. |
| JWT `alg=none` accepted | Unsigned tokens become valid. | Strict algorithm allowlist. |
| HS256/RS256 confusion | Public RSA key used as HMAC secret. | Bind key type/use/`alg`; separate validators. |
| `kid` path traversal | Arbitrary key file access. | Look up only inside trusted key set. |
| Attacker-supplied `jku`/`x5u` | SSRF or trusting attacker's public key. | Never trust token-provided URLs. |
| Embedded `jwk` trusted | Attacker signs with own private key and embeds public key. | Pinned issuer JWKS. |
| Public JWKS contains `d`/RSA private fields | Private signing key leaked. | Automated key export checks and incident response. |
| Publishing `kty=oct` JWK | HMAC secret exposed publicly. | Never publish symmetric secrets. |
| Skipping `iss` check | Accepts tokens from untrusted issuers. | Exact issuer validation. |
| Skipping `aud` check | Orders token used at Payments. | Resource audience validation. |
| Skipping token type/purpose checks | OIDC ID token used as access token. | Validate token profile/`typ`/`aud`. |
| Skipping `exp`/`nbf` | Expired or not-yet-active tokens accepted. | Time validators and bounded clock skew. |
| Base64-decoding only without verifying | Attacker edits `scope=admin`. | Cryptographic verification before trusting claims. |
| Treating JWS as encrypted | Leaks email/PII from payload. | Minimize claims; opaque/JWE when needed. |
| Accepting JWE merely because decryption succeeded | Unverified signing source/purpose. | Enforce JWE/JWS profile, issuer, and claim checks. |
| AES-GCM nonce reuse | Can break confidentiality/integrity. | Unique nonce under key; AEAD library. |
| Private key in frontend/CI logs | Token forgery if key stolen. | Server-only signer, KMS/HSM/secret manager. |
| RS holds KMS `Sign` permission | RS compromise becomes issuer compromise. | IAM least privilege; verify-only RS. |
| Removing K1 public key too early | Unexpired tokens rejected. | Prepublish/reasonable overlap when K1 is uncompromised. |
| Retaining K1 after private K1 leaks | Attacker keeps forging tokens. | Emergency deny/rotate/reissue. |
| Random unknown `kid` fetch storm | JWKS/AS DoS. | Bounded refresh/rate limit/cache. |
| Bearer token logged | Replay despite valid JWT signature. | Never log tokens; TTL/sender binding/revocation. |
| DPoP proof misses key binding check | Sender protection bypassed. | Verify proof, `ath`/`jti`/`htu`/`htm` per profile. |
| Validly signed token, wrong tenant | BOLA/IDOR or cross-tenant data access. | Tenant/object-level authorization. |

**Distinguish incidents:** exposing **one access token** permits bearer abuse within that token's scope; exposing an **AS private signing key** or **shared HS256 secret** can enable minting forged tokens. Never respond to both incidents with the exact same "revoke one JWT" action.

## 21. Key lifecycle: auditing, metrics, and incident response

### 21.1. Auditing without storing raw keys or tokens

~~~json
{
  "event": "jwt_signing_key_activated",
  "issuer": "https://login.example.com",
  "key_id": "as-signing-2026-11",
  "algorithm": "RS256",
  "key_use": "sig",
  "previous_phase": "PREPUBLISHED",
  "current_phase": "ACTIVE",
  "actor_type": "SERVICE",
  "actor_id": "key-rotation-controller",
  "approval_ref": "rotation-approval-81",
  "result": "SUCCESS",
  "trace_id": "68a1c238039c4d1d953198723afb7db8"
}
~~~

`key_id` is an operational identifier, not private material. Never log/export private RSA/EC/JWK `d`, HMAC secrets, KMS credentials, raw access/refresh/ID tokens, or `Authorization` headers. Key usage audit logs require RBAC and appropriate retention.

### 21.2. Illustrative metrics

~~~text
jwt_signature_validation_total{issuer,algorithm,result}
jwt_wrong_audience_total{resource}
jwt_unknown_kid_total{issuer}
jwks_refresh_total{issuer,result}
jwks_refresh_latency_seconds{issuer}
kms_sign_request_total{key_group,result}
kms_sign_latency_seconds{key_group}
jwt_key_rotation_phase{issuer,phase}
jwt_expired_total{resource}
~~~

Never use raw tokens, `jti`, email/user IDs, or bearer-header `kid` values as unbounded-cardinality metric labels. If recording `kid` for investigation is necessary, bound length, escape it, and place it in controlled audit/logs.

### 21.3. Private signing key exposure incident

Playbook:

1. **Stop further exposure:** Revoke access, disable key export, secure logs/CI/backups.
2. **Verify scope:** Issuer, key ID, usage locations, unexpired tokens, affected RSs/regions.
3. **Generate new key safely:** Protect private key in KMS/HSM; prepublish public key if time allows.
4. **Stop trusting old key:** Place the exposed key into emergency denial/retirement across RSs; handle outage/reissuance.
5. **Revoke/deny tokens:** Assess issued tokens, denylist/issuer-key cutoff, and token/grant policies.
6. **Issue new tokens:** Only under current grants/authorization; never "re-sign" arbitrary self-declared user claims.
7. **Verify all RSs:** Test that old K tokens are rejected across every region; account for JWKS caches and mobile/partner verifiers.
8. **Investigate:** Search for forged tokens, abnormal audiences/scopes, KMS `Sign` audits, and accessed data.
9. **Fix root cause:** IAM, backups, CI, private key handling, signer deployment.
10. **Measure remediation:** Prove forged tokens under the old key are no longer accepted within the incident SLA.

If only **a single bearer token** leaked while the signing key remains safe, do not blindly rotate the issuer signing key; prioritize revoking the token/grant and fixing token leakage. The two incident types carry different blast radii.

### 21.4. Rollback must not introduce vulnerabilities

When a K2 deployment fails, rolling back to K1 is permissible only if K1 **has not been compromised**, complies with allowed key policy, and RSs are ready to verify it. Never "roll back" to a previously leaked HS256 secret or enable `alg=none` to preserve availability.

## 22. Cryptography and token validation test matrix

Tests must use **synthetic issuers, public/private keys, users, and bearer tokens in an isolated environment**, never production signers/private keys.

### 22.1. Fixtures

~~~text
Issuer trusted: https://login.example.com
Issuer untrusted: https://other-login.example.com
Resource Server: orders-api
Accepted access JWS alg: RS256
Expected audience: orders-api
Expected access JWT type: at+jwt (if RFC 9068 profile)
Required scope: orders:read

Key K1: test RSA private/public pair, trusted kid=K1
Key K2: test RSA pair for safe rotation
Key Kx: test attacker RSA pair, NOT in trusted JWKS
HS1: test HMAC secret, NOT accepted by RS256-only RS
~~~

### 22.2. Signatures and key sources

| Test | Action | Expected |
|---|---|---|
| Valid RS256 JWT | Signed with K1, `kid=K1`, valid claims. | Verifies then applies authorization. |
| Modified payload | Change `scope=orders:read` to `admin`. | Signature fails. |
| Modified header `alg=none` | Strip signature. | Rejected. |
| RS256/HS256 confusion | Compute HS256 MAC using RSA public bytes. | RS256-only RS rejects. |
| PS256 on RS256-only | Valid RSA-PSS signature. | Reject algorithm outside allowlist. |
| Attacker Kx | Valid JWT signature under private Kx. | Reject because Kx is untrusted. |
| Embedded `jwk` | Attach attacker public JWK. | Not accepted as trust anchor. |
| Attacker `jku` URL | Header points to attacker host. | Not fetched/rejected. |
| `kid=../../key` | Attempt to read file outside key set. | No path traversal/key source injection. |
| Unknown `kid` | Key absent from trusted JWKS. | Bounded refresh of trusted URI then reject. |
| Wrong key usage | `use=enc` on key needed to verify signature. | Reject per profile/key policy. |
| Weak RSA key | Fails key-strength policy. | Reject/do not deploy. |
| Public JWKS contains `d` | Accidental private key export. | Security/pipeline test fails; incident response. |
| Public JWKS contains `kty=oct` with `k` | HMAC shared secret leaked. | Security/pipeline test fails. |
| ES256 wrong DER encoding | JWS signature not raw `R \|\| S`. | Verification rejects. |
| Unsupported EdDSA | `alg=EdDSA` token at unconfigured RS. | Fail closed, no downgrade. |

### 22.3. Claims, purpose, and API permissions

| Test | Action | Expected |
|---|---|---|
| Wrong issuer | JWT signed by another issuer. | Rejected. |
| Wrong audience | `aud=payments-api` at Orders. | Rejected despite valid signature. |
| Missing audience | `aud` absent where profile requires it. | Rejected. |
| Expired token | `exp` in the past. | Rejected. |
| Future `nbf` | Not yet valid. | Rejected. |
| ID token substitution | OIDC ID token `aud=shop-web` at Orders. | Rejected on purpose/audience. |
| Client assertion substitution | `private_key_jwt` sent as access token. | Rejected. |
| Service token at user-only endpoint | `client_id=reporting-worker`, lacks USER context. | Rejected. |
| Missing scope | `orders:write` only calling GET orders. | Rejected. |
| Cross-tenant request | User Beta requests Alpha's resource. | Rejected on ACL/tenant. |
| BOLA/IDOR | Sufficient read scope but does not own the order. | Rejected. |
| Revoked JWT with valid signature | Token state/denylist no longer active. | Rejected per policy. |
| DPoP-bound token missing proof | Copied bearer without sender key. | Rejected. |

### 22.4. Rotation, JWE, and storage

| Test | Condition | Expected |
|---|---|---|
| K2 prepublished | JWKS contains public K1 + K2. | RS can accept K2 tokens after rollout. |
| Signer switches to K2 | New JWT uses `kid=K2`. | RS verifies K2 against trusted JWKS. |
| Unexpired K1 token | K1 uncompromised, verify-only. | Permitted per policy until expiry. |
| K1 retired | Tokens needing K1 expired. | K1 rejected after retirement. |
| K1 private compromised | Key leaked. | Emergency cutoff; do not keep K1 as in normal rotation. |
| JWKS outage, unknown kid | RS cannot verify new key. | Fail closed. |
| Random kid storm | Many fake `kid` values. | Does not DoS AS/JWKS. |
| JWS contains email/PII | Base64URL decode. | Proves it is not ciphertext; minimize claims. |
| JWE wrong recipient key | Lacks decryption key. | Decryption fails. |
| JWE authentication tag tampered | Modify ciphertext/tag. | AEAD verify fails. |
| JWE decrypted, invalid inner signature | Profile requires nested signed JWT. | Rejected. |
| Nonce reuse in sample code | GCM same key+nonce. | Security design test/policy fails. |
| HMAC secret in Git/logs | Caught by canary/secret scanner. | Pipeline fails; rotate as needed. |
| RS has KMS Sign permission | Misconfigured IAM policy. | Permission test fails. |

### 22.5. Verification in pseudocode

~~~text
test "trusted signer plus valid audience":
    K1 = testIssuer.generateRsaKeyPair()
    access = signJwt(
        key=K1.private, kid="K1", alg="RS256",
        claims={iss:trustedIssuer, aud:"orders-api",
                sub:"user-742", scope:"orders:read",
                exp:futureTime}
    )
    assert ordersApi.verifiesWithTrustedPublicK1(access)
    assert paymentsApi.rejects(access)
    assert ordersApi.rejects(tamperPayload(access, scope="admin"))

test "attacker key is not issuer key":
    Kx = attacker.generateRsaKeyPair()
    forged = signJwt(Kx.private,
                     claims={iss:trustedIssuer, sub:"admin"},
                     header={kid:"Kx", jku:attackerUrl})
    assert ordersApi.rejects(forged)
    assert no network request is made to attackerUrl

test "algorithm confusion is rejected":
    forged = makeHs256JwtUsingPublicRsaKeyAsHmacSecret()
    assert rs256OnlyApi.rejects(forged)

test "rotation of signing key":
    issuer.publishPublicKey(K2)
    assert allRSCanResolveTrustedKid("K2")
    issuer.switchSigningPrivateKey(K2.private)
    assert allRSVerify(issuer.issueAccessJwt())
    afterLastK1TokenExpires():
        issuer.retireK1()
        assert K1 not accepted

test "valid signature is not resource authorization":
    token = issuer.issueAccessJwt(
        sub="user-742", aud="orders-api",
        scopes={"orders:read"}
    )
    assert ordersApi.rejectsReadFromUnauthorizedTenant(token)
~~~

Pseudocode is not directly runnable tests; integration tests across AS/RS are needed using test signing keys/certificates, JWT profile validators, mock clocks, JWKS caching, and resource database ACLs.

## 23. Scenario exercises and answers

### Exercise 1 — Can an HS256 verifier become a signer?

An AS and two APIs share the same HMAC secret `K`. An attacker compromises one API and reads `K`.

**Answer:** Yes—the attacker can generate valid HMAC signatures and forge JWTs within the trust domain using `K` if no other sufficient constraints block them. Key-exposure response, secret rotation, and auditing of issued tokens are required; long-term, consider asymmetric signing so RSs only hold public keys.

### Exercise 2 — Does an RS256 JWT encrypt email?

An access JWT signed with `RS256` contains `email` and `sub` in its payload.

**Answer:** No. The Base64URL payload is readable, even though an attacker cannot alter the payload while preserving a valid signature. Minimize PII, consider opaque/JWE when confidentiality is required, and protect transport/storage.

### Exercise 3 — Attacker supplies their own public key

An attacker signs a `sub=admin` token with Kx and embeds public JWK Kx in the header.

**Answer:** The RS must reject it because Kx is not in the **trusted issuer public key set**. A mathematically valid signature under an attacker-chosen key creates no identity or authorization trust.

### Exercise 4 — K2 rotation hits stale cache

The AS starts signing with K2 at 10:00, while an RS caches JWKS until 10:30 knowing only K1.

**Answer:** K2 tokens may be rejected due to unknown `kid`. Pre-publish public K2, use bounded refreshes, run canary tests, and measure cache propagation before switching the signer. Never skip verification to avoid errors.

### Exercise 5 — Private signing key leaked

The issuer's private K1 leaks while public K1 remains in JWKS for unexpired old tokens.

**Answer:** This is an **emergency compromise**, not a normal rotation. Keeping the key trusted lets the attacker sign forged tokens. Cut off trust in the key, revoke/reissue per policy, update RSs/partners, audit forged tokens, and accept/mitigate controlled disruption.

### Exercise 6 — Use the same RSA key for signing and encryption?

A team wants to use the issuer's RSA private signing key to decrypt JWEs.

**Answer:** Do not reuse the same key for both purposes. Separate signing and decryption keys by key usage, scheme, trust boundary, and lifecycle to avoid cross-protocol/key-compromise blast radius.

### Exercise 7 — Valid signature, wrong tenant

A token has a valid `RS256` signature, issuer, audience, and scope, yet the user belongs only to tenant Beta and requests Alpha's resource.

**Answer:** Reject. Cryptography validates token issuer trust and integrity, not record/tenant permissions. The Resource Server must enforce membership and object ACLs.

### Exercise 8 — Does a DPoP proof replace the access token signature?

A client generates a valid DPoP proof, but an attacker altered `scope` in the access token.

**Answer:** No. The RS must verify the **AS's access token signature/claims** and the DPoP proof/key binding separately. A proof does not "validate" a tampered access token.

### Exercise 9 — Is a public JWK a secret?

The AS's JWKS publishes RSA `n` and `e`.

**Answer:** These are **public key parameters** intended for publication. An incident occurs if the JWKS contains private `d`/RSA CRT fields or a symmetric `oct` secret key.

### Exercise 10 — Does successful JWE decryption authenticate the issuer?

An RS successfully decrypts a JWE and extracts `role=admin` from the plaintext.

**Answer:** Not necessarily. You must know whether the ciphertext creator is trusted, whether there is an inner signed token to verify, and check issuer/purpose/audience/expiry and resource authorization. Decryption success does not grant authorization.

## 24. Implementation checklist

- [ ] Distinguish MAC, digital signature, encryption, and key agreement by **security goal**.
- [ ] Do not assume a JWS JWT is encrypted; the payload is readable.
- [ ] Do not use bare hashes or homemade hash+secret instead of standard HMAC.
- [ ] Ensure HS256 secrets have sufficient entropy, are CSPRNG-generated, and stored securely.
- [ ] Recognize that an HS256 verifier holding the secret can also create valid MACs.
- [ ] Keep the private signing key at the AS; distribute public JWKS to RSs when using asymmetric signatures.
- [ ] Never publish private signing keys, private JWKs, or symmetric `oct` keys in public JWKS.
- [ ] Separate keys for issuer signing, encryption, client assertions, DPoP, and mTLS.
- [ ] Load JWKS URIs/issuers from trusted configuration over HTTPS, never controlled by token headers.
- [ ] Allowlist `alg` with compatible key types/uses; reject `none` and algorithm confusion.
- [ ] Use `kid` only to select a key in the trusted key set, never as a path/URL.
- [ ] Never fetch arbitrary `jku`/`x5u`/embedded `jwk` from untrusted JWTs.
- [ ] Verify signature/MAC before using claims; Base64 decoding is not verification.
- [ ] Enforce issuer, audience, expiry/`nbf`, purpose, scope, principal, tenant, and object policies at the RS.
- [ ] Reject OIDC ID tokens, client assertions, or refresh tokens presented as access tokens.
- [ ] Issue scopes/claims at the AS per client/grant/consent/resource policy rather than copying self-declared permissions.
- [ ] Use standard libraries for JWE and AEAD; verify nonce uniqueness and authentication tags.
- [ ] When both encryption and signature are required, apply nested/provenance validation per profile.
- [ ] Keep RSA/EC/EdDSA key sizes and algorithms aligned with security policy; never use 1024-bit RSA.
- [ ] Store private keys/secrets in KMS/HSM/Secret Manager or equivalent with RBAC/auditing.
- [ ] Never share private signing keys between production and test environments.
- [ ] Plan rotation with K2 pre-publishing, signer cutover, bounded K1 overlap, and post-expiry retirement when uncompromised.
- [ ] Maintain an emergency compromised-key cutoff, revocation, and reissuance playbook.
- [ ] Never disable signature/issuer/audience/time validation during JWKS outages.
- [ ] Protect bearer access tokens from theft/replay: TLS, storage, TTL, revocation/state, and sender proofs where applicable.
- [ ] Enforce DPoP/mTLS proof key binding, HTTP method/URI, freshness, and replay policy.
- [ ] Never grant tenant/object permissions solely from a valid token signature.
- [ ] Never log private keys, HMAC secrets, raw tokens, or client credentials in logs/metrics/traces.
- [ ] Include negative tests for `alg` confusion, `kid` injection, token substitution, wrong issuer/audience, rotation/outage, and ACLs.
- [ ] **Fail closed** whenever signer/key/token trust cannot be established.

**Remember:** **Symmetric keys** share a secret so any party holding the key to verify HMAC can also create MACs. **Asymmetric key pairs** let the AS hold the private signing key while RSs verify with the public key, separating signing authority from verification authority. **JWS protects integrity and source verification under the trust model without encrypting the payload; JWE protects confidentiality but does not grant authorization or prove an issuer signature on its own.** Regardless of algorithm, the RS must verify **issuer, audience, time, token purpose, scope, tenant, and resource permissions**. Key rotation, key security, token storage, replay defense, and revocation form essential complementary layers.

## 25. Standards and references

- **RFC 7515 — JSON Web Signature (JWS):** protected headers, signing input, compact serialization, and signature verification.
- **RFC 7516 — JSON Web Encryption (JWE):** compact serialization, key management, content encryption, and authentication tags.
- **RFC 7517 — JSON Web Key (JWK):** `kty`, `kid`, `use`, `key_ops`, and public/private key parameters.
- **RFC 7518 — JSON Web Algorithms (JWA):** `HS256`, `RS256`, `PS256`, `ES256`, `RSA-OAEP`, `A256GCM`, and key/algorithm parameters.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp`, `nbf`, and JWT claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm confusion, issuer/audience validation, `typ`, and cross-JWT confusion.
- **RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE:** `OKP`, Ed25519/EdDSA, and related profiles.
- **RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA):** Ed25519/Ed448.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** `at+jwt`, access token claims, and RS validation.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client/grant/access-refresh token/scope and AS/RS roles.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer token replay, theft, and RS authentication challenges.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth token/authorization security and replay mitigations.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque access token metadata and server-side state.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant lifecycle revocation.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** client JWT assertions and key roles.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof JWT, sender binding, and replay checks.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client/key usage.
- **OpenID Connect Core 1.0 / Discovery 1.0:** ID token verification, issuer/JWKS metadata, and client trust.
- **NIST SP 800-57 — Recommendation for Key Management:** key generation, protection, cryptoperiod, rotation/retirement.
- **NIST SP 800-131A — Transitioning the Use of Cryptographic Algorithms and Key Lengths:** cryptographic algorithm/key-strength transitions.
- **OWASP JSON Web Token Cheat Sheet / Cryptographic Storage Cheat Sheet / Key Management Cheat Sheet:** JWT/key validation, secure storage, and rotation.
- **Spring Security Reference — OAuth2 Resource Server JWT:** `NimbusJwtDecoder`, JWKS, issuer/audience validators, and authorities.
- **Spring Authorization Server Reference:** `JWKSource`, token signing/issuance, and OAuth/OIDC server profiles.
