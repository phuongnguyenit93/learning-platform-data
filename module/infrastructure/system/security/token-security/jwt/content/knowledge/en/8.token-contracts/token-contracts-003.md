# Restricting Accepted Algorithms, Keys, and JWT Types

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Token Contracts  
> **Scope:** JWT security at the protocol and system level, independent of programming language or framework.

When receiving a JWT, the recipient must determine **which mechanism protects the token, which keys are authorized to create or verify it, and which JWT types are allowed to appear at that receiving endpoint**. Merely seeing an **alg** field or finding a key that appears to match is not enough to trust a token.

For example, an API might receive JWTs signed with RSA from an identity server. If the API also accepts HMAC using that same RSA public key data, an attacker can exploit confusion between key type and algorithm to forge tokens. Another risk is an API accepting every JWT form from the same issuer, allowing ID tokens, access tokens, or business-workflow JWTs to be substituted for one another.

A token contract must simultaneously specify:

1. **Token type and packaging:** JWS, JWE, nested JWT, or a specific token profile.
2. **Allowed algorithms:** signing/MAC algorithms or key management and content encryption algorithms.
3. **Allowed keys:** trusted key source, key type, intended usage, key-bound algorithm, and key lifecycle.
4. **Verification rules:** how keys are selected, header validation, signature verification/decryption, and rejection of out-of-contract tokens.

## 1. Distinguishing JWT, JWS, and JWE

**JWT (JSON Web Token)** is a format representing a set of claims. A JWT can be represented using JWS to protect integrity/issuer authenticity, or using JWE to encrypt contents. Some systems use nested JWTs, such as signing first and then encrypting.

| Form | Purpose | Common compact serialization | What the recipient must do |
|---|---|---|---|
| **JWS** | Digital signature or MAC protecting contents | 3 dot-separated parts | Verify signature/MAC using allowed algorithm and key |
| **JWE** | Encryption and integrity protection of contents | 5 dot-separated parts | Validate key management algorithm, decrypt, and verify authentication tag |
| **Nested JWT** | Combines protection layers, e.g., sign then encrypt | Typically a JWE containing a JWS | Verify/decrypt in the exact order and profile |
| **Unsecured JWT** | JWT with no signature/MAC, using alg = none in JWS | May have 3 parts with an empty signature segment | Normally must be rejected at security token endpoints |

Do not rely solely on the number of dot-separated parts in a compact string to trust a token. Structure only helps identify the initial data format; the contract must specify the exact supported format and corresponding verification steps.

### 1.1. JWS: Digital Signatures and MACs

JWS Compact Serialization has the conceptual structure:

~~~text
BASE64URL(protected header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

The signature is computed over the JWS Signing Input per JWS rules, not over an arbitrary JSON string re-serialized after parsing. The verifier must use the standard processing flow of a trusted JOSE library.

JWS can use:

- **Symmetric MAC algorithms** such as HS256: both creator and verifier hold the shared secret.
- **Asymmetric signatures** such as RS256, PS256, ES256, or EdDSA: the creator uses the private key; the verifier uses the corresponding public key.

JWS protects integrity and authenticity according to the key model. It **does not encrypt the payload**. Anyone holding the JWT string can generally Base64url-decode the header and payload to read their contents.

### 1.2. JWE: Content Encryption

JWE Compact Serialization has five parts:

~~~text
BASE64URL(protected header)
.
BASE64URL(encrypted key)
.
BASE64URL(initialization vector)
.
BASE64URL(ciphertext)
.
BASE64URL(authentication tag)
~~~

A JWE header has two critical algorithm groups:

- **alg:** algorithm/method for managing or establishing the content encryption key (key management).
- **enc:** content encryption algorithm.

Example:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-encryption-2026-01"
}
~~~

This is an illustrative header, not a real token. Recipients must constrain both **alg** and **enc** per the contract, select the proper key, and then decrypt and verify the authentication tag.

JWE encrypts data for the holder of the decryption key, but **does not automatically prove the sender's identity** in all models. For example, if anyone can encrypt using the recipient's public key, successful decryption does not prove the contents were created by a trusted issuer. When both payload confidentiality and issuer authenticity are required, a nested JWT with a JWS inside a JWE is typically used according to an agreed profile.

## 2. Restricting Accepted Algorithms

### 2.1. Algorithms Must Be Determined by the Contract

A JOSE header may contain **alg**, but headers come from the sender and must be treated as **untrusted** data prior to verification. Recipients must pre-configure allowed algorithms per issuer, token type, and receiving endpoint.

For example, an API access token contract may specify:

~~~yaml
token_profile: oauth2-jwt-access-rfc9068
jws:
  allowed_algorithms:
    - PS256
    - RS256
  reject_unsecured: true
~~~

This is a conceptual configuration. Real systems must choose algorithms based on standards, interoperability, and their own cryptographic policy; do not copy a sample list without evaluation.

Principles:

- **Explicit algorithm allowlist.** Do not accept every **alg** value a library is capable of handling.
- **Reject out-of-contract algorithms**, even if the token appears to have a valid signature.
- **Reject none** for access tokens or security tokens requiring a signature/MAC.
- **Bind each key to its appropriate algorithm.** Never reuse the same key arbitrarily across multiple algorithm families or multiple purposes.
- **Never automatically downgrade** to a weaker algorithm when verification fails.
- If using JWE, maintain separate allowlists for **alg** (key management) and **enc** (content encryption).

### 2.2. Common JWS Algorithm Families

| JOSE value | Algorithm family | Key model | Contract notes |
|---|---|---|---|
| **HS256**, **HS384**, **HS512** | HMAC with SHA-256/384/512 | Shared symmetric secret | Every party holding the secret can create valid MACs/tokens |
| **RS256**, **RS384**, **RS512** | RSASSA-PKCS1-v1_5 with SHA-256/384/512 | RSA private/public key | RSA keys must meet current key size and policy requirements |
| **PS256**, **PS384**, **PS512** | RSASSA-PSS with SHA-256/384/512 | RSA private/public key | Requires proper PSS parameter support per JWA |
| **ES256**, **ES384**, **ES512** | ECDSA with SHA-2 | Elliptic curve key | Curve must match the algorithm exactly; verify signature per JOSE encoding |
| **EdDSA** | Edwards-curve signature per JOSE | EdDSA private/public key | Use only when the profile and parties support the exact same algorithm/curve |

Algorithm names are not arbitrary choices. For example, **ES256** is bound to P-256 and SHA-256 per JWA; it cannot be swapped for another curve just because a library supports ECDSA. **EdDSA** in JOSE is defined via its corresponding algorithm profile, which does not mean every EdDSA implementation is interoperable with every other.

Selection must be based on standards and implementation capabilities on both issuer and recipient sides. Prefer algorithms currently recommended by the applicable security profile, and test interoperability prior to deployment.

### 2.3. Avoiding Algorithm Confusion and Downgrades

A severe design flaw is letting the token dictate arbitrary algorithms. For example:

~~~text
DANGEROUS:
    read alg from header
    if library supports alg, try verifying with available key
    if it fails, try another algorithm or another key interpretation

SAFER:
    fetch contract from configured endpoint/issuer
    check alg belongs to contract allowlist
    retrieve key bound to exact issuer, alg, and purpose
    verify using the single contract-specified mechanism
    reject on mismatch
~~~

In particular, never use an RSA public key as an HMAC secret. If a system signs tokens with RSA but the recipient mistakes the RSA public key for an **HS256** secret, an attacker can forge MACs using that public data under certain flawed verification designs.

RFC 8725 requires applications to restrict allowed algorithms and ensure keys are used only with their corresponding algorithms. This rule prevents algorithm confusion and downgrade attacks.

### 2.4. JWE Algorithms Have Two Layers

| Header | Role | Examples |
|---|---|---|
| **alg** | How the content encryption key is established/transported/wrapped | **RSA-OAEP-256**, **ECDH-ES**, **dir** |
| **enc** | How content is encrypted with the content encryption key | **A128GCM**, **A256GCM**, **A128CBC-HS256** |

Allow only **alg + enc** pairs supported by both the contract and the implementation. Do not check **alg** and ignore **enc**. For authenticated modes, the authentication tag must be verified; if verification fails, reject the entire token and never pass partial plaintext to the business layer.

## 3. Restricting Key Types and Intended Usage

### 3.1. Symmetric vs. Asymmetric Keys

| Characteristic | Symmetric key (MAC / direct encryption) | Asymmetric key (digital signature) |
|---|---|---|
| Secret | Both creator and verifier hold the secret | Only the signer holds the private key |
| Verification | Requires the secret used to generate the MAC | Recipient uses the public key |
| Trust scope | Every party holding the secret can mint valid tokens | Parties holding only the public key cannot sign |
| Distribution | Must distribute and protect the secret across authorized parties | Public keys can be distributed via a trusted source |
| Exposure risk | Secret exposure can enable token forgery | Public key exposure does not allow signing; private key exposure can enable forgery |

When multiple independent APIs must verify tokens issued by one issuer, asymmetric signatures help restrict issuance authority: APIs need only the public key, while the private key stays with the issuer. With HMAC, any API granted the secret can mint valid MAC tokens; trust boundaries and the number of secret holders must be carefully evaluated.

### 3.2. Key Type Must Match Algorithm

JOSE/JWK defines different key types and parameters:

| JWK field / type | Meaning | Required checks |
|---|---|---|
| **kty: RSA** | RSA key | Check modulus/exponent and usage; use only with appropriate RSA algorithms |
| **kty: EC** | Elliptic curve key | Check **crv** and coordinates; curve must match algorithm |
| **kty: OKP** | Octet Key Pair, used for certain modern curves like Ed25519 | Check **crv**, algorithm, and profile support |
| **kty: oct** | Octet symmetric key | Secret must have sufficient strength and be used only for authorized purposes |

Related JWK attributes:

- **alg:** algorithm the key is intended to be used with, if declared.
- **use:** general purpose such as **sig** (signature) or **enc** (encryption).
- **key_ops:** permitted operations such as **sign**, **verify**, **encrypt**, **decrypt**, or other appropriate operations.
- **kid:** key identifier within a key set/issuer scope; commonly used to select candidates.
- **kty**, **crv**, and key parameters: identify the key family and structure.

These attributes must be checked consistently against application policy. Do not treat self-declared **use**, **key_ops**, or **alg** values in a JWK as sufficient reason to trust a key if the JWK source itself is untrusted. A single key should not be used for both signing and encryption merely because the format allows representing both.

### 3.3. Key Quality Requirements

**RSA keys:** RFC 7518 sets a minimum of 2048 bits for RSA algorithms in JWA. Real-world policies may require stronger keys depending on data lifecycles and organizational standards.

**HMAC keys:** the secret needs sufficient entropy and a minimum length matching the hash function; RFC 7518 specifies that HMAC keys must not be shorter than the output size of the corresponding hash. Never use user passwords, predictable strings, or hard-coded secrets in source code.

**EC/OKP keys:** must use curves/groups supported by the relevant standards, valid parameters, and vetted cryptographic libraries. Never invent custom curve parameters or hand-roll curve arithmetic.

**Encryption keys:** require strength, size, and generation methods suitable for the **alg/enc** algorithms. For AES-GCM, nonces/IVs must obey per-key uniqueness requirements and mode rules; never misuse or reuse nonces.

### 3.4. Separating Keys by Purpose and Environment

Keys should be separated by:

- **Issuer:** issuer A's keys must not automatically apply to issuer B.
- **Environment:** production, staging, and development must have separate key sets and trust stores.
- **Purpose:** signing access tokens, signing ID tokens, signing business tokens, and JWE encryption should maintain clear key boundaries.
- **Algorithm:** a key should be bound only to its designated algorithm/usage scope.
- **Tenant or trust domain:** separate keys when operational and risk models require it.

Do not share the same HMAC secret across multiple services or environments if doing so widens forgery exposure. Do not share signing private keys with APIs whose only role is verification.

## 4. Secure Key Selection and Distribution

### 4.1. JWKS and Trusted Key Sources

An issuer typically publishes public keys via a **JWKS (JSON Web Key Set)**. Abbreviated example structure:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-2026-01",
      "use": "sig",
      "alg": "RS256",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

This is illustrative data, not a real key. The JWKS must be retrieved from a **source bound to a trusted issuer** via secure configuration/discovery. Never take an arbitrary JWKS URL from an unverified JWT, download it, and use it immediately.

When receiving a JWT with **kid**, the verifier may use it to locate a candidate key in the trusted JWKS. However:

- **kid is neither a secret nor proof of a valid key.** A token sender can set this value arbitrarily.
- **kid has meaning only within the scope of an issuer/key set.** Never look up keys globally by kid alone.
- If the kid is not found, the JWKS may be refreshed under a rate-limited policy; never switch to a token-specified key source.
- If multiple keys share a kid or key data is inconsistent, reject or handle per an explicit conflict policy; never pick arbitrarily.
- Verify the key matches **kty**, **alg**, **use**, **key_ops**, curve/size, and status.

### 4.2. Managing the JWKS Cache

Caching JWKS reduces latency and load on the key source, but must have bounds:

1. Use HTTPS and authenticate the source per issuer configuration.
2. Respect an appropriate cache policy; limit how long old keys are retained and refresh cooldown intervals.
3. When encountering a new **kid**, refresh only through a controlled mechanism; rate-limit refreshes to prevent request-flood abuse.
4. Do not immediately delete old keys during normal rotation if valid tokens signed with them are still unexpired.
5. When a key is compromised, prioritize emergency invalidation per incident response procedures, even if it causes unexpired tokens to be rejected.

No single cache duration fits every system. TTLs must balance picking up new keys, retiring old keys, availability, and token risk.

### 4.3. Key Rotation

A typical signing key rotation workflow:

~~~mermaid
flowchart LR
    A[Old key actively signing] --> B[Publish new public key]
    B --> C[Recipients fetch and recognize new key]
    C --> D[Issuer begins signing with new key]
    D --> E[Old tokens still verified with old key within allowed window]
    E --> F[Old tokens expire or transition period ends]
    F --> G[Remove old public key from JWKS]
~~~

Principles:

- **Publish before use:** recipients need the opportunity to fetch the new public key before new tokens appear.
- **Controlled overlap:** during the transition period, both old and new keys may be accepted per policy.
- **Justified overlap duration:** based on maximum token lifetime, JWKS cache TTL, clock skew, and rollout schedule.
- **Retire old keys on time:** do not keep them indefinitely, as old keys keep expanding the set of accepted signatures.
- **Incidents differ from normal rotation:** if a private key is compromised, do not wait for tokens to expire on a normal rotation schedule; revoke immediately and assess issued tokens.

### 4.4. Storage and Access Control

Private keys and signing secrets must be protected via mechanisms commensurate with their sensitivity, such as an HSM, KMS, or access-controlled secret store. At a minimum:

- Restrict which identities/services have permission to sign or decrypt.
- Separate key administration privileges from application operations privileges where feasible.
- Audit key creation, usage, rotation, and revocation events.
- Maintain appropriate backups/recovery without creating uncontrolled copies of secrets.
- Never log private keys, HMAC secrets, or sensitive plaintext tokens.
- Maintain incident procedures for exposed, lost, or suspected unauthorized key usage.

## 5. Enforcing the Exact Allowed JWT Type

### 5.1. Token Type Must Bind to the Receiving Endpoint

JWT is a general format; it does not imply every service can accept it. Recipients must specify a token profile per function:

| Receiving endpoint | Expected type/profile | Protection form | Reject |
|---|---|---|---|
| OAuth resource server | JWT access token per RFC 9068 | JWS per profile | ID token, reset token, JWE, or other types unless allowed by profile |
| OIDC relying party | ID token per OpenID Connect | Per OIDC requirements | Access token used as ID token; ID token issued for another client |
| Account recovery | Recovery token per dedicated contract | JWT/JWS or opaque token by design | Access token, ID token, token for wrong transaction |
| Service receiving confidential data | JWE or nested JWT per contract | JWE, possibly containing JWS | Plaintext JWS if content confidentiality is required |

### 5.2. The typ Header and Token Profiles

The JOSE header may contain **typ** to indicate the content type. Example:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "signing-2026-01"
}
~~~

For the OAuth 2.0 JWT Access Token profile per RFC 9068, **typ** is specified as **at+jwt**; the full media type **application/at+jwt** is also accepted per profile compatibility rules. Do not force this value onto all JWTs or all access token types outside that profile.

**typ** helps distinguish object types but does not replace **iss**, **aud**, signature, expiration, and authorization checks. A generic value like **JWT** is not enough to prove a token is an access token. For custom tokens, a dedicated purpose claim may be used, provided that claim is explicitly specified and verified after cryptographic verification.

### 5.3. Data Types and Headers Requiring Explicit Handling

| Component | Meaning | Recommended policy |
|---|---|---|
| **typ** | JOSE object/media type | Match configured profile; do not infer permissions from typ |
| **cty** | Content type of protected payload, may be used in nested JWTs | Check per profile when used; nested JWTs require explicit rules |
| **crit** | List of critical header extensions that must be understood | Accept only when every extension is supported and handled properly; otherwise reject |
| **kid** | Key identifier hint | Select keys only from trusted sources, never treat as proof |
| **jku / x5u** | URIs referencing key/certificate sources in some JOSE headers | Never fetch arbitrarily from unverified tokens; support only when profile specifies trusted sources |
| **zip** | Compression info in JWE under certain profiles | Accept only when needed, with resource limits and risk assessment |

Never ignore the **crit** header if it contains unsupported extensions. Per JOSE rules, a recipient that does not understand an extension marked critical must reject the object. Avoid inventing interpretations for undefined extensions.

### 5.4. Nested JWT: Specify Exact Layer Ordering

When both issuer signature and payload confidentiality are needed, a common pattern is **signing the JWT first and then encrypting the JWS inside a JWE**:

~~~text
Claims
  |
  v
JWS (signed with issuer private key)
  |
  v
JWE (encrypted for recipient)
  |
  v
Token sent to recipient
~~~

The recipient decrypts the JWE and then verifies the inner JWS against the contract's issuer, audience, algorithm, and key. Layer order and nested JWT type must follow an agreed profile; never try multiple decryption/verification orders until one happens to succeed.

## 6. Example Contract for Algorithms, Keys, and Token Type

The example below describes an API that accepts only JWT access tokens signed by a designated issuer using RSA keys. This is a conceptual configuration:

~~~yaml
contract_id: orders-access-v1
receiver: orders-api
issuer: "https://id.example.com"
audience: "https://api.orders.example.com"
token_profile: "oauth2-jwt-access-rfc9068"

accepted_representation:
  format: JWS
  serialization: compact
  nested_jwt: false
  unsecured_jwt: false

signature:
  allowed_algorithms:
    - PS256
    - RS256
  key_source:
    type: trusted_jwks
    uri: "https://id.example.com/.well-known/jwks.json"
  required_key_use: sig
  required_key_type: RSA
  key_must_match_algorithm: true

header_policy:
  accepted_typ:
    - at+jwt
    - application/at+jwt
  unknown_critical_headers: reject
  arbitrary_key_urls: reject

claims_policy:
  require_issuer_match: true
  require_audience_match: true
  require_exp: true
  require_nbf_when_profile_requires: true
  required_scope_for_read: "orders:read"

key_lifecycle:
  jwks_cache: "bounded"
  rotation: "publish-before-use"
  compromised_key: "revoke-immediately"
~~~

The property names in YAML are an illustrative model, not a standard schema. **PS256/RS256** values are illustrative choices; a real deployment should pick the smallest algorithm set that satisfies security and interoperability requirements.

If an API needs to accept JWE instead of JWS, it must explicitly declare JWE format, allowed **alg + enc** pairs, decryption keys, and issuer authentication requirements. Never widen the contract by automatically accepting both JWS and JWE.

## 7. Secure Verification Workflow

~~~mermaid
flowchart TD
    A[Receive token] --> B[Select contract by endpoint]
    B --> C[Parse untrusted structure and headers]
    C --> D{Token format in allowlist?}
    D -->|No| X[Reject]
    D -->|Yes| E{typ and critical headers valid?}
    E -->|No| X
    E -->|Yes| F{alg/enc in contract allowlist?}
    F -->|No| X
    F -->|Yes| G[Select key from trusted issuer and source]
    G --> H{Key matches type, algorithm, purpose?}
    H -->|No| X
    H -->|Yes| I[Verify JWS or decrypt/authenticate JWE]
    I --> J{Cryptographic protection valid?}
    J -->|No| X
    J -->|Yes| K[Check issuer, audience, expiration, and profile claims]
    K --> L{Entire contract valid?}
    L -->|No| X
    L -->|Yes| M[Check scopes and resource permissions]
    M --> N{Operation permitted?}
    N -->|No| X
    N -->|Yes| O[Proceed with request]
~~~

Actual execution order may vary slightly for side-effect-free parsing steps, but **never authorize based on unverified data**. For JWE, authenticated decryption must succeed before passing plaintext to business logic. For nested JWTs, every layer of protection must be processed in exact order.

Conceptual pseudocode:

~~~text
validateJwtAt(receiver, token):
    contract = trustedRegistry.contractFor(receiver)
    reject if contract does not exist

    parsed = parseStructureAsUntrusted(token)
    reject if format does not belong to contract.acceptedRepresentation

    reject if typ does not match profile
    reject if unsupported crit extension is present

    if format is JWS:
        reject if alg not in contract.allowedJwsAlgorithms
        key = findKeyOnlyInTrustedIssuerSet(contract.issuer, parsed.kid)
        reject if key fails kty/alg/use/key_ops/profile match
        verify JWS using exact alg and key
    if format is JWE:
        reject if alg or enc not in allowlist
        key = findDecryptionKeyOnlyInTrustedStore(contract, parsed.kid)
        decrypt and verify authentication tag
        if nested JWT is required: verify inner layer per profile

    check iss, aud, exp, nbf, and required claims
    check scope, resource permissions, and business state
    ACCEPT only when all conditions of the same contract pass
~~~

When a key is not found or verification fails, return a safe rejection. Never try a different algorithm, a different issuer, a different key URL, or a different token type just to make a token pass.

## 8. Failure Scenarios and Proper Handling

| Scenario | Risk | Correct handling |
|---|---|---|
| Token declares **alg: none** | No signature/MAC protection | Reject for security tokens requiring cryptographic verification |
| Token declares **HS256**, API only configured for RS256 | Algorithm confusion/downgrade | Reject because algorithm is outside allowlist |
| RSA public key used as HMAC secret | Attacker can forge MACs in flawed implementations | Bind kty/alg; never share keys across algorithm families |
| **kid** missing in JWKS | Token uses unpublished key or rotation error | Refresh JWKS within rate limits; if still missing, reject |
| Duplicate **kid** or inconsistent key metadata | Wrong key selected | Reject or apply defined conflict handling rule |
| Token-supplied JWKS URL | SSRF or trusting attacker-controlled keys | Never fetch arbitrary URLs; use trusted issuer-bound source |
| Token has wrong **typ** | Confusing ID/access/business tokens | Reject per token profile |
| JWE has unsupported **enc** | Failed decryption or out-of-policy configuration | Reject; do not try other enc values |
| JWE decrypts but issuer cannot be verified | Confusing content secrecy with sender authenticity | Require signature/nested JWS if contract needs issuer authentication |
| **crit** contains unknown extension | Ignoring mandatory JOSE semantics | Reject |
| Revoked old key remains cached | Accepting signatures from compromised key | Emergency refresh/revocation mechanism and bounded cache TTL |
| Signing private key compromised | Attacker mints forged tokens | Revoke key, assess issued tokens, rotate, and run incident response |

## 9. Contract Control Checklist

**Algorithms**

- [ ] Contract explicitly specifies JWS allowlist and/or JWE **alg + enc** pairs.
- [ ] **none**, unlisted algorithms, and downgrade mechanisms are rejected.
- [ ] Each key is used only with its matching algorithm and purpose.
- [ ] No automatic fallback between HMAC, RSA, EC, EdDSA, or between JWS/JWE.

**Keys**

- [ ] Key sources are bound to trusted issuers; keys are never fetched from arbitrary URLs in tokens.
- [ ] **kty**, **crv**, **alg**, **use**, **key_ops**, **kid**, and key quality are checked.
- [ ] Private keys/secrets are protected, access-restricted, and never logged.
- [ ] Processes exist for JWKS caching, normal rotation, and emergency revocation.
- [ ] Keys are separated across issuers, environments, and purposes as needed.

**Token Types**

- [ ] Receiving endpoints accept only declared JWT/JWS/JWE/nested JWT forms.
- [ ] Token profiles and **typ** are validated per applicable standards.
- [ ] **crit**, **cty**, and header extensions are handled per contract.
- [ ] ID tokens, access tokens, and business tokens are not interchangeable.
- [ ] If JWE is used, content confidentiality is clearly separated from issuer identity authentication.

**Verification and Operations**

- [ ] Unverified headers/payloads are never used for authorization.
- [ ] Issuer, audience, time, scopes, and resource permissions remain fully validated.
- [ ] Negative tests exist for wrong algorithm, wrong key type, unknown kid, wrong typ, unsigned tokens, and revoked keys.
- [ ] Logs capture sufficient diagnostic details without exposing tokens, secrets, or sensitive data.

**Key takeaway:** Algorithms define how a token is protected; keys define who can create, verify, encrypt, or decrypt; token profiles define which JWT types may appear at a receiving endpoint. A contract is secure only when these three elements **are bound together** and anything outside policy is rejected.

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure, protected headers, and signature/MAC verification.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE structure, key management, and content encryption.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): Key format and JWKS.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JWS/JWE algorithms and key requirements.
- [RFC 8037 — CFRG Elliptic Curve Algorithms for JOSE](https://www.rfc-editor.org/rfc/rfc8037): EdDSA and related curve algorithms in JOSE.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): Algorithm restrictions, key binding, issuer/audience validation, and preventing JWT type confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and **at+jwt** type.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens and relying party verification rules.
