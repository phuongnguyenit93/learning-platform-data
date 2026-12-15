# Preventing Confusion Between Symmetric and Asymmetric Keys

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Signature Algorithms  
> **Scope:** JWT signature/MAC mechanisms at the cryptographic and protocol level, independent of Java, Spring, or any specific framework.

A JWT can be protected by a **symmetric MAC** or an **asymmetric digital signature**. Both mechanisms let recipients verify integrity and token origin per the key model, yet their key distribution and trust boundaries are completely different.

If a system mistakes an RSA public key for an HMAC secret, or lets the token dictate the verification algorithm, an attacker can forge tokens under certain misconfigurations. This flaw is commonly called **algorithm confusion** or **key confusion**. The root problem is that the verifier fails to strictly bind the algorithm to the key type and token contract.

Core rule: **the algorithm must be chosen from the verifier's trusted configuration; keys must be bound to the exact issuer, exact algorithm, and exact intended purpose.** Headers sent inside the token are untrusted data, not where cryptographic policy is decided.

## 1. Two Distinct Protection Models

### 1.1. Symmetric MAC: One Shared Secret to Create and Verify

With HMAC, the issuer and verifier hold the same secret. The issuer uses the secret to compute the MAC; the verifier uses that exact same secret to recompute and compare.

~~~text
                  SHARED SECRET
                  /            \
                 v              v
         +---------------+  +---------------+
         | Issuer        |  | Verifier      |
         | Computes HMAC |  | Verifies HMAC |
         +---------------+  +---------------+
                 |              ^
                 | JWT          |
                 +-------------->
~~~

HMAC algorithms in JWA:

| JOSE alg | Internal Hash | Minimum Secret Length per RFC 7518 |
|---|---|---:|
| **HS256** | HMAC-SHA-256 | 256 bits |
| **HS384** | HMAC-SHA-384 | 384 bits |
| **HS512** | HMAC-SHA-512 | 512 bits |

Minimum lengths in the table are JWA requirements for the corresponding HMAC keys. Secrets must also be generated from a strong cryptographic randomness source; a long yet guessable string does not become a secure key. Never use passwords, short config strings, or public data as an HMAC secret.

**Trust consequence:** any party holding the secret can create a JWT with a valid MAC. Thus, giving the secret to multiple APIs just so they "verify" tokens effectively grants every API the capability to mint forged tokens.

### 1.2. Asymmetric Signatures: Private Key Signs, Public Key Verifies

With digital signatures, the issuer retains the private key to sign. The verifier only needs the matching public key to check the signature.

~~~text
        +-------------------+
        | Issuer            |
        | Holds PRIVATE KEY |
        | Signs JWT         |
        +-------------------+
                  |
                  | JWT + signature
                  v
        +-------------------+
        | Verifier          |
        | Holds PUBLIC KEY  |
        | Verifies sig      |
        +-------------------+
~~~

Common JWS signature algorithm families:

| JOSE alg | Mechanism | Signing Key | Verification Key |
|---|---|---|---|
| **RS256/384/512** | RSASSA-PKCS1-v1_5 with SHA-2 | RSA private key | RSA public key |
| **PS256/384/512** | RSASSA-PSS with SHA-2 | RSA private key | RSA public key |
| **ES256/384/512** | ECDSA with SHA-2 | EC private key | EC public key |
| **EdDSA** | Edwards-curve signature per JWA | EdDSA private key | EdDSA public key |

A public key does not allow producing valid signatures when algorithms and implementations are used properly. Public keys can be distributed to many verifiers without granting token-issuance authority.

### 1.3. Comparing Trust Boundaries

| Criterion | Symmetric HMAC | Asymmetric Signatures |
|---|---|---|
| Key creating token | Shared secret | Private key |
| Key verifying token | Same secret | Public key |
| Can verifier mint tokens? | Yes, because it holds the secret | No, if holding only the public key |
| Key distribution | Must protect secret at every party | Public key can be distributed broadly via a trusted source |
| Impact if one verifier is compromised | Secret allows forging tokens anywhere sharing that secret | Exposed public key does not allow signing |
| Best suited for | Small trust boundaries where all parties are allowed to sign | One issuer minting for many independent APIs/verifiers |

Neither option is automatically safe in every situation. Choose based on the number of key-holding parties, trust levels among them, storage mechanisms, and operational demands. With many resource servers needing only to verify tokens from one issuer, asymmetric signatures help confine signing authority to the issuer.

## 2. JWT/JWS Headers Must Never Dictate Algorithm Policy

A JWS Compact token has three parts:

~~~text
BASE64URL(protected header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

The header may contain **alg** and **kid**:

~~~json
{
  "alg": "RS256",
  "kid": "signing-2026-01",
  "typ": "JWT"
}
~~~

These values are supplied by the sender. Before signature verification, the verifier must treat them as **untrusted data**. The verifier may use them as hints to select candidates from a trusted config set, yet must never let them widen policy.

For example:

- If a contract permits only **PS256**, a token declaring **RS256** must be rejected.
- If a contract uses only RSA signing keys, a token declaring **HS256** must never cause the verifier to switch to HMAC.
- If **kid** is absent from the configured issuer's JWKS, never fetch a key over the network from a URL supplied by the token.
- If signature verification fails, never retry with another algorithm or key interpretation until one succeeds.

### 2.1. Contract-Based Allowlists

Verifiers must pre-configure:

| Component | Policy Example |
|---|---|
| Issuer | https://id.example.com |
| Profile | OAuth 2.0 JWT access token |
| JWS algorithm | Only **PS256** |
| Key type | RSA public key |
| Key source | Trusted JWKS of the issuer |
| Key usage | Signature verification only |
| Unsigned tokens | Reject |

Allowlists should be bound to issuer, profile, and receiving endpoint. Never use a single overly broad global algorithm list for all tokens across a system if contracts have different requirements.

### 2.2. Do Not Trust `alg` Merely Because a Library Supports It

A JOSE library may support many algorithms, yet that does not mean the application should accept them all. Checks must follow application configuration:

~~~text
contract = trustedConfiguration.forReceiver(receiver)

header = parseAsUntrusted(token)

if header.alg not in contract.allowedAlgorithms:
    REJECT

key = selectKeyFromTrustedIssuerSet(contract.issuer, header.kid)

if key.algorithmBinding != header.alg:
    REJECT

verifyUsingExactly(header.alg, key)
~~~

This pseudocode illustrates the principle, not a specific library API. Selecting the contract must originate from the configured endpoint/purpose, never from an unverified claim.

## 3. Algorithm Confusion: Mistaking RS256 for HS256

### 3.1. How Does the Flaw Occur?

Suppose a system is designed so that:

- The issuer signs JWTs with **RS256** using an RSA private key.
- The API verifies using the RSA public key fetched from JWKS.

A flawed implementation may read **alg** from the header and pick the algorithm accordingly. If a token changes **alg** to **HS256** and the verifier feeds the RSA public key bytes as an HMAC secret, the already-public key becomes the assumed secret for computing HMAC.

The attacker does not need the RSA private key. They only need the public key bytes that the verifier mistakenly uses as a secret. A token can carry a valid MAC under the misconfigured HMAC branch, even though the issuer never signed it with the private key.

### 3.2. Confusion Flow Diagram

~~~mermaid
flowchart TD
    A[Real issuer signs RS256 with private key] --> B[Verifier configured with RSA public key]
    C[Forged token declares alg = HS256] --> D[Verifier reads alg from untrusted header]
    B --> E{Does verifier bind key to alg?}
    D --> E
    E -->|No| F[Uses public key bytes as HMAC secret]
    F --> G[Forged MAC may be accepted]
    E -->|Yes| H[Rejects HS256 as outside allowlist]
~~~

This is a conceptual flaw model. Actual exploitability depends on how the library accepts keys and how the app selects algorithms; yet the defensive principle never changes: never treat an asymmetric public key as an HMAC secret and never let the header dictate the algorithm.

### 3.3. Why Was the Digital Signature Never Broken?

In this scenario, RSA was not cracked. The attacker exploited a **wrong verification branch** in the application:

1. The system originally trusted an RSA public key to verify signatures.
2. The application allowed the token to request switching to HMAC.
3. Public key bytes were interpreted as an HMAC secret.
4. The verifier verified a MAC self-created by the attacker.

This is an algorithm/key classification and validator configuration flaw, not an attack recovering the RSA private key.

### 3.4. Other Confusion Variants

Beyond RS256/HS256, guard against:

- One key being used across multiple algorithm families when not designed for it.
- A signing key misused as an encryption key or vice versa.
- Issuer A's key matched against Issuer B's key set due to colliding **kid** values.
- Systems accepting **alg: none** or treating unsigned tokens as authenticated.
- Verifiers falling back from a strong algorithm to another when verification fails.
- JWKs declaring incompatible **alg**, **use**, or **key_ops** that the application ignores.

## 4. Binding Algorithms to Key Types

### 4.1. Fundamental Compatibility Rules

| Algorithm Family | JWK kty | Permitted Keys | Prohibited Actions |
|---|---|---|---|
| HS256/384/512 | oct | Strong symmetric secret | Using RSA/EC public keys as HMAC secrets |
| RS256/384/512 | RSA | RSA private to sign, public to verify | Using HMAC secrets or EC keys |
| PS256/384/512 | RSA | RSA private/public by role | Switching to PKCS#1 v1.5 or HMAC |
| ES256/384/512 | EC | Curve and parameters matching algorithm | Using a different curve or RSA key |
| EdDSA | OKP | JOSE-supported EdDSA keys/curves | Interpreting key as RSA, EC, or HMAC |

JWK **kty** is only one part of verification. The verifier must also inspect curve, key parameters, algorithm, purpose, and key provenance.

### 4.2. JWK Fields to Cross-Check

| Field | Meaning | Validation Rule |
|---|---|---|
| **kty** | Key family | Must match configured algorithm |
| **alg** | Intended algorithm for the key, if present | Must be compatible with contract; never establish trust from untrusted JWK sources |
| **use** | General purpose, e.g., sig or enc | Signature verification keys must be restricted to signature |
| **key_ops** | Permitted operations, e.g., verify or sign | Never use a key for unlisted operations |
| **kid** | Key identifier | Meaningful only within a trusted issuer/JWKS scope |
| **crv** | Curve of EC/OKP key | Must match algorithm |
| **n**, **e** | Public RSA parameters | Validate key structure and quality |
| **x**, **y** | Public EC coordinates | Validate curve and point validity |
| **d** | Private key component | Must never appear in public JWKS; protect as secret |

JWK metadata does not replace verifying key provenance. An attacker can craft a JWK declaring **alg: RS256**; the verifier must only use keys obtained from an authorized source for that issuer.

### 4.3. Segregating Keys by Purpose

Maintain separate boundaries for:

- Access token signing keys vs. ID token signing keys if policy/profile requires separation.
- Signing keys vs. encryption keys.
- Keys per issuer.
- Production, staging, and development keys.
- Keys per trust domain or tenant when required by the model.

Never share an HMAC secret across multiple independent services if those services are not permitted to issue tokens. With asymmetric signatures, only the issuer holds the private key; verifiers receive only the public key.

## 5. Choosing HMAC vs. Asymmetric Signatures

### 5.1. When HMAC May Be Suitable

HMAC may fit when:

- Issuer and verifiers reside in the same small trust boundary.
- Every party holding the secret is authorized to mint tokens with valid MACs.
- Secure mechanisms exist to distribute, store, and rotate the secret.
- The number of verifiers is small and tightly governed.
- A secret revocation workflow exists if any party is compromised.

Before picking HMAC, answer: **if one verifier is compromised, can an attacker mint tokens accepted by all other verifiers?** If yes and that is unacceptable, a symmetric key model is unsuitable.

### 5.2. When Asymmetric Signatures Are Better Suited

Asymmetric signatures are typically appropriate when:

- One issuer mints tokens for many resource servers.
- Verifiers belong to different operational teams or trust domains.
- Verifiers only need verification rights, not signing rights.
- Public keys can be distributed via JWKS or managed trust mechanisms.
- Blast radius must be contained if a resource server is compromised.

The private key must be protected at the issuer, preferably via KMS/HSM or an access-controlled keystore. Public keys can be distributed, yet provenance and issuer binding must still be verified.

### 5.3. Decision Table

| Question | If Answer Is "Yes" | Direction to Consider |
|---|---|---|
| Are all verifiers authorized to mint tokens? | Yes | HMAC may fit if the trust boundary is clear |
| Must verifiers only have verification capability? | Yes | Asymmetric signatures |
| Are there multiple independent APIs? | Yes | Prioritize evaluating asymmetric signatures |
| Cannot securely distribute a secret to all parties? | Yes | Asymmetric signatures |
| Small, single-owner system with well-protected secret? | Yes | HMAC can be a reasonable option |
| Need to limit blast radius if one verifier is compromised? | Yes | Asymmetric signatures with centralized private key |

Never select an algorithm solely on benchmark speed. Operational cost of key management, secret distribution, signing authority, and compromise blast radius typically carry greater weight.

## 6. Secure Verifier Configuration Rules

### 6.1. Select Algorithms from Trusted Configuration

An illustrative configuration:

~~~yaml
contract_id: orders-access-v1
issuer: "https://id.example.com"
accepted_format: JWS_COMPACT
allowed_algorithms:
  - PS256
key_source:
  type: trusted_jwks
  issuer_bound: true
required_key:
  kty: RSA
  use: sig
  operation: verify
  algorithm_binding: PS256
reject:
  - none
  - HS256
  - unsupported_algorithm
  - key_type_mismatch
  - unknown_critical_header
~~~

This is a conceptual example, not a standard schema. Listing **PS256** illustrates just one choice. Production systems must use algorithms permitted by their profile and cryptographic policy.

### 6.2. Select Keys Within the Right Issuer Scope

Workflow:

1. Endpoint selects the contract from trusted configuration.
2. Contract identifies the issuer and JWKS source.
3. Header **kid** is used to look up candidates inside that issuer's JWKS.
4. Validate key matches **kty**, **alg**, **use**, **key_ops**, and curve/size.
5. Verify exclusively with the algorithm permitted by the contract.
6. If key is not found, refresh JWKS per rate-limited policy; if still absent, reject.

Never look up keys globally by **kid** alone. Two issuers can coincidentally share the same `kid`; key identification must stay scoped to the issuer and trusted key set.

### 6.3. No Algorithm Fallback

When verification fails:

- Never try HS256 if RS256/PS256 fails.
- Never use a public key as an HMAC secret.
- Never switch from JWS to JWE or vice versa.
- Never skip the signature to proceed with claims validation.
- Never auto-fetch keys from **jku**, **x5u**, or untrusted URLs.
- Never accept **none** as a workaround for misconfiguration.

A token failing the contract must be rejected. If a contract needs updating, apply a versioned, tested change.

## 7. Specifics of Each Algorithm Family

### 7.1. HMAC

- Secret must be cryptographically random and meet algorithm length requirements.
- Every party holding the secret holds valid-MAC creation authority.
- Secrets must never be published in a public JWKS.
- Never share one secret across multiple issuers or environments without explicit intent and strict controls.
- MAC comparison must use a cryptographic library's constant-time comparison rather than custom comparisons that could leak timing information.

### 7.2. RSA: RS256 and PS256

- RS256 uses RSASSA-PKCS1-v1_5 with SHA-256.
- PS256 uses RSASSA-PSS with SHA-256 per JWA parameters.
- Both use an RSA private key to sign and public key to verify.
- RFC 7518 mandates at least a 2,048-bit RSA modulus for RSA algorithms in JWA.
- Never treat RS256 and PS256 as interchangeable; the selected algorithm must match the contract and key policy.

### 7.3. ECDSA: ES256, ES384, and ES512

- Each algorithm pairs with a specific curve and hash per JWA.
- ES256 uses P-256/SHA-256; ES384 uses P-384/SHA-384; ES512 uses P-521/SHA-512.
- EC keys must have valid curves and parameters.
- JWS represents ECDSA signatures as fixed-width concatenation of two integers **R || S**; this differs from ASN.1 DER common in some crypto APIs. Use a JOSE library for encoding rather than ad-hoc conversions.

### 7.4. EdDSA

- JOSE defines EdDSA via profile-supported curves such as Ed25519 and Ed448.
- Keys must have exact type **OKP** and the matching curve.
- Do not assume all EdDSA implementations or all Edwards keys are automatically compatible.
- Enable only when issuer, verifiers, and libraries all support the exact algorithm per JWA/RFC 8037.

## 8. Testing Against Key and Algorithm Confusion

A strong test suite proves valid tokens pass and tokens showing confusion indicators are rejected.

| ID | Scenario | Expected Result |
|---|---|---|
| A01 | RS256, valid issuer, valid RSA key, valid audience | Acceptable after remaining checks |
| A02 | Token declares HS256 under a RS256/PS256-only contract | Reject |
| A03 | RSA public key passed into HMAC branch | Reject; no branch interprets keys this way |
| A04 | HMAC token signed with secret not belonging to issuer/contract | Reject |
| A05 | Token uses alg none | Reject |
| A06 | PS256 token sent to RS256-only verifier | Reject |
| A07 | RSA key used for ES256 | Reject due to key type mismatch |
| A08 | EC key with curve not matching ES algorithm | Reject |
| A09 | OKP key/curve unsupported by profile | Reject |
| A10 | JWK with alg or use incompatible with contract | Reject |
| A11 | Duplicate kid across two issuers | Search only in selected issuer's JWKS; never cross-use keys |
| A12 | kid absent from JWKS after bounded refresh | Reject |
| A13 | Signature fails under chosen algorithm | Reject; never try another algorithm |
| A14 | Verifier holding only public key is compromised | Cannot produce valid signatures |
| A15 | One verifier holding HMAC secret is compromised | Assess token forgery risk everywhere sharing that secret |

### 8.1. Test Configuration, Not Only Tokens

Beyond test vectors, verify configuration:

- Does the allowlist match the contract?
- Does each key entry bind algorithm and purpose?
- Were both HMAC and RSA accidentally enabled on the same endpoint?
- Was an HMAC secret distributed to verifiers needing no signing authority?
- Are public keys retrieved from the right issuer's JWKS?
- Is there any fallback path when verification fails?
- Are unsigned tokens or wrong-profile tokens accepted?

Tests must run against the actual issuance and verification configs slated for deployment. An isolated unit test does not prove production config is safe.

## 9. Key Lifecycle Management

### 9.1. Asymmetric Key Rotation

1. Generate a new key pair in a controlled keystore.
2. Publish the new public key via trusted JWKS.
3. Let verifiers refresh/cache the new key.
4. Issuer begins signing with the new private key and new **kid**.
5. Retain the old key for a bounded overlap period to verify valid existing tokens.
6. Remove the old public key once older tokens expire and transition ends.

If a private key is compromised, do not wait for routine rotation. Perform emergency revocation, evaluate issued tokens, and update all verifiers.

### 9.2. HMAC Secret Rotation

HMAC requires the issuer and all verifiers to transition to a new secret:

- Generate a strong new secret and distribute via secret-management channels.
- Support two secrets during a transition window if the contract permits and each secret is clearly identified.
- Issuer begins computing MACs with the new secret.
- Verifiers stop accepting the old secret after old tokens expire or per revocation schedule.
- If a verifier is compromised, evaluate every system sharing that secret.

Never publish HMAC secrets in a public JWKS. Protect the secret at every party holding it; compromise at a single party affects the entire shared domain.

### 9.3. Avoid Confusing Key ID Reuse

**kid** is not a global identifier. Avoid reusing a `kid` within the same issuer when the new key has different semantics, or ensure resolvers handle namespaces and validity windows unambiguously. Never use one `kid` to refer to both an HMAC key and an RSA key, or both a signing key and an encryption key, within the same contract.

## 10. End-to-End Secure Verification Workflow

~~~mermaid
flowchart TD
    A[Receive JWT at endpoint] --> B[Select contract from trusted config]
    B --> C[Parse header as untrusted data]
    C --> D{alg in allowlist?}
    D -->|No| X[Reject]
    D -->|Yes| E[Select key from issuer trusted source]
    E --> F{Key matches issuer, kty, alg, and use?}
    F -->|No| X
    F -->|Yes| G{Key role valid?}
    G -->|No| X
    G -->|Yes| H[Verify with exact algorithm]
    H --> I{Signature valid?}
    I -->|No| X
    I -->|Yes| J[Validate iss, aud, typ, claims, and timestamps]
    J --> K{Contract satisfied?}
    K -->|No| X
    K -->|Yes| L[Check scope and resource permissions]
    L --> M{Authorized?}
    M -->|No| X
    M -->|Yes| N[Accept for intended purpose]
~~~

Pseudocode:

~~~text
verifyJwt(receiver, compactToken):
    contract = trustedContracts.forReceiver(receiver)
    reject if contract does not exist

    header = parseHeaderAsUntrusted(compactToken)
    reject if header.alg not in contract.allowedAlgorithms
    reject if token format/type does not match contract

    key = trustedKeySet(contract.issuer).find(header.kid)
    reject if key does not exist
    reject if key.kty/alg/use/key_ops do not match contract
    reject if key role is inappropriate for algorithm

    verify signature using exactly contract algorithm and key
    reject if signature is invalid

    validate issuer, audience, required claims and time
    validate scope and resource authorization
    ACCEPT
~~~

Never use claims for authorization before the signature is verified. Never try a different algorithm if verification fails.

## 11. Anti-Key-Confusion Checklist

**Key Model**

- [ ] Explicitly decided HMAC vs. asymmetric signatures for each contract.
- [ ] Identified which parties can mint tokens and which only verify.
- [ ] If using HMAC, all secret-holding parties are trusted as signing authorities.
- [ ] If using digital signatures, private key stays solely at issuer; verifiers hold only public key.

**Algorithm Binding**

- [ ] Algorithm comes from configured allowlist, never delegated to header decision.
- [ ] Reject **none** and any algorithm outside the contract.
- [ ] No fallback among HMAC, RSA, EC, EdDSA, or other algorithms.
- [ ] JWE **alg/enc** managed separately if JWE is used.

**Key Binding**

- [ ] Keys match **kty**, **crv**, **alg**, **use**, **key_ops**, and purpose.
- [ ] Never use an RSA public key as an HMAC secret.
- [ ] **kid** looked up strictly within the right issuer's JWKS.
- [ ] Never load keys from arbitrary URLs in tokens.
- [ ] Controls exist for key quality, storage, rotation, and revocation.

**Testing and Operations**

- [ ] Tests cover RS256/HS256 algorithm confusion prevention.
- [ ] Tests cover wrong key type, wrong issuer, unknown kid, and revoked keys.
- [ ] Production config verified free of unintended enabled algorithms.
- [ ] Secrets/private keys absent from logs, repositories, or public JWKS.
- [ ] Incident response plan exists for secret/private key compromise.

**Key takeaway:** HMAC uses a shared secret, so every verifier holding the secret can mint tokens. Asymmetric signatures separate signing authority from verification authority: the issuer holds the private key, verifiers hold the public key. Algorithm confusion happens when a system lets the token or a wrong key interpretation alter the verification mechanism. Bind **contract → algorithm → key type → issuer → purpose**, and reject every unconfigured combination.

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure and signature/MAC procedures.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): Key types, parameters, and JWKS.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): HS, RS, PS, ES and JOSE algorithms; corresponding key requirements.
- [RFC 8037 — CFRG Elliptic Curve Algorithms for JOSE](https://www.rfc-editor.org/rfc/rfc8037): EdDSA in JOSE.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): Algorithm/key binding and preventing algorithm confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): Example access token profile using signatures and verification requirements.
