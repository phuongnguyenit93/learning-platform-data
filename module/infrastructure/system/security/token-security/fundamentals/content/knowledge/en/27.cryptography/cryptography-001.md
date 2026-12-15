# Hash, MAC, and digital signature

## Learning objectives

After this lesson, you will be able to:

- Explain **cryptographic hash**, **Message Authentication Code (MAC)**, and **digital signature**; distinguish integrity, message origin authentication, public-key verification, and the limits of non-repudiation.
- Describe **SHA-256**, preimage resistance, second-preimage resistance, and collision resistance; avoid confusing hashing with encryption or authentication.
- Understand how **HMAC-SHA-256** uses a shared secret key and how it is verified; distinguish it from naively concatenating a secret and a message to hash.
- Distinguish **HS256** (HMAC), **RS256**, **PS256**, **ES256**, and asymmetric algorithms such as EdDSA by profile.
- Describe JWT/JWS signing input, signature protection, and why **Base64URL encoding, payload hashing, or a valid signature does not automatically grant API authorization**.
- Recognize **alg=none, HS/RS algorithm confusion, key confusion, kid/jku misuse, JWT substitution**, and the risk of sharing a signing secret across multiple Resource Servers.
- Apply signing-key policies, JWKS/rotation, HMAC secret management, and anti-replay controls.
- Use Mermaid diagrams, HTTP/Java examples, negative tests, and a security checklist for token systems.

## 1. Three cryptographic questions in token systems

Suppose the **Authorization Server (AS)** issues an access token for Dashboard to call the **Orders API**.

A Resource Server receiving a token over the network needs to know:

1. **Was the token modified?** This is the **integrity** problem.
2. **Did the token originate from a trusted issuer?** This is **origin authentication**, according to key/issuer trust.
3. **Is the token allowed to be used at the Orders API, right now, to perform a specific action?** This is **authorization**, which goes beyond cryptography alone.

The three primitives have different meanings:

| Primitive | Has a secret key? | Output | Primary guarantee |
| --- | --- | --- | --- |
| **Cryptographic hash** | No. | Fixed-length digest. | Data fingerprint; integrity when the reference digest is obtained from a **trusted source**. |
| **MAC/HMAC** | Has a **shared secret key**. | Authentication tag. | Integrity and origin authentication within the **group of parties that know the secret**. |
| **Digital signature** | **Private key to sign**, **public key to verify**. | Signature. | Integrity and signing source according to asymmetric key / trust configuration. |

**Cryptography is only one validation layer.** Even if a hash, MAC, or signature is valid, the RS still needs to check the issuer, token type, audience, expiration, scope, and permissions.

### Scope tampering example

The original token has the payload:

~~~json
{
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read"
}
~~~

An attacker wants to change it to:

~~~json
{
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:approve"
}
~~~

If the API merely Base64URL-decodes and reads the scope, modified data can be accepted.

- An unkeyed hash sent by the client does not prevent the attacker from recomputing the digest.
- An HMAC with the proper key prevents an attacker who does not know the secret from creating a valid tag for the modified payload.
- A digital signature with the proper private key prevents an attacker who only knows the public key from creating a valid signature.

**However, an access token genuinely issued by the AS with the `orders:approve` scope still does not automatically allow approving every order**: the RS must check tenant and business policy.

## 2. What is a cryptographic hash?

A cryptographic hash function takes an arbitrary-length byte sequence and returns a fixed-length digest.

For example, **SHA-256**:

~~~text
message = UTF8("orders:read")
digest = SHA256(message)

Output length:
    256 bits = 32 bytes
    64 hexadecimal characters
~~~

A SHA-256 digest can be encoded in hex or Base64URL, but encoding does not increase security strength.

### Important properties

| Property | Interpretation |
| --- | --- |
| **Deterministic** | The same input bytes produce the same digest. |
| **Preimage resistance** | Given a digest, it is hard to find a corresponding input. |
| **Second-preimage resistance** | Given an input, it is hard to find a different second input with the same digest. |
| **Collision resistance** | It is hard to find two different inputs that have the same digest. |
| **Avalanche behavior** | A small change in input typically flips many output bits; this is not by itself a security proof. |

**Fixed-length hashes still have collisions by the pigeonhole principle.** For ideal SHA-256, a generic birthday attack to find a collision requires about **2^128** work, whereas finding a generic preimage requires about **2^256**.

### Hashing is not encryption

~~~text
SHA256(message) -> digest is not designed to be decrypted

AES-GCM_encrypt(key, nonce, plaintext) -> ciphertext + auth tag
AES-GCM_decrypt(key, nonce, ciphertext, tag) -> plaintext or fail
~~~

Hashing does not allow recovering the hashed plaintext. Keyed encryption preserves **confidentiality**, and when it is AEAD like AES-GCM it also provides **integrity/authenticity** under the encryption key. Do not use SHA-256 instead of encryption for data that needs to be decrypted.

### An unkeyed hash does not authenticate

If a client sends:

~~~json
{
  "payload": "scope=orders:approve",
  "digest": "CLIENT_COMPUTED_HASH"
}
~~~

then the client can replace both the payload and the digest. An API that only checks whether the two fields match **does not prove that the AS granted that permission**.

A hash is useful when the canonical digest is **signed, MACed, transmitted over a trusted channel, or retrieved from a trusted metadata store**.

## 3. Byte-level signing and encoding

Hashes, MACs, and digital signatures all operate on **bytes**, not on a JSON meaning unless the protocol defines canonicalization.

For example:

~~~json
{"sub":"user-42","scope":"orders:read"}
~~~

and:

~~~json
{
  "scope": "orders:read",
  "sub": "user-42"
}
~~~

The two snippets may carry the same content semantically as JSON, but they have different byte sequences due to whitespace and property ordering.

### Key rules

- **Do not parse a JWT and re-serialize its JSON before verifying the signature.** You must check the exact JWS signing input.
- Explicitly specify UTF-8 and the encoding mandated by the standard/profile.
- For a custom-designed HMAC protocol, define lengths, fields, delimiters, and versions to prevent ambiguity.
- When multiple systems sign/verify documents, use **canonical serialization** per the relevant standard; do not assume JSON always has a single representation.
- **Base64URL is only an encoding** so byte data passes through URLs/JSON conveniently; it neither encrypts for confidentiality nor proves origin.

## 4. Hashing in token storage and lookup

Hashing is useful in token storage, but **high-entropy tokens** differ from **user passwords**.

### 4.1 High-entropy opaque tokens

An AS can generate an opaque access token from a sufficiently strong CSPRNG, and then store only a lookup digest:

~~~text
AS:
    T = CSPRNG(high-entropy opaque token)
    lookupKey = SHA256(T)
    database[lookupKey] = grant metadata, audience, status, expiry
    return T to authorized client

Introspection:
    receive presented token T
    lookupKey = SHA256(T)
    find record and verify status
~~~

This is a conceptual model and does not yet cover all concurrency, secure storage, and practical query requirements. For **randomly generated tokens with sufficient entropy**, hash lookup can reduce raw token exposure in the database.

### 4.2 Do not hash passwords with plain SHA-256

Human passwords are often guessable. `SHA-256(password)` does not impose intentionally expensive computational work to resist offline dictionary attacks.

For passwords, use **Argon2id** or a dedicated KDF/password-hashing algorithm per platform/policy such as scrypt/PBKDF2, with a unique salt and appropriate cost parameters.

| Value type | Approach |
| --- | --- |
| High-entropy CSPRNG opaque token | Hash/HMAC lookup key can be appropriate. |
| User password | Password KDF with salt/cost parameters. |
| Low-entropy client secret | Do not assume raw SHA-256 is sufficient; design appropriate credentials. |
| Token that must be recovered to call an API | A hash cannot be reversed; use secure storage/authenticated encryption if storing the raw token is truly necessary. |

### 4.3 Token fingerprints for audit/logs

Some systems need to correlate repeated uses of a token. You can generate a **fingerprint that does not reveal the raw token** using HMAC with a dedicated logging key:

~~~text
fingerprint = HMAC_SHA256(loggingSecret, tokenBytes)
log: requestId, eventType, truncatedFingerprint
~~~

A fingerprint may still constitute data that **links user behavior**, requiring limits on retention, read permissions, and sharing. Do not use a fingerprint as a Bearer credential. Do not reuse the JWT-signing HMAC secret to generate fingerprints.

**Never log raw access tokens, refresh tokens, ID tokens, or signing secrets** in the name of "debugging".

## 5. MAC: Message Authentication Code

A **MAC** takes a message and a secret key and produces an authentication tag:

~~~text
tag = MAC(K, message)
valid = VerifyMAC(K, message, tag)
~~~

If an attacker does not know K, they cannot easily produce a valid tag for a modified message when the algorithm and key are used properly.

### What does a MAC protect?

- Detects message tampering (**integrity**).
- Proves the tag creator **knows the shared secret K** (**origin authentication within the group that knows K**).
- Does not strictly distinguish which party in the group knowing K created the tag, because the verifier also knows K and can generate tags.

This differs from a digital signature: an RS holding a public key to verify a signature **cannot re-sign** without the private key.

### A MAC does not encrypt the message

~~~text
message = {"sub":"user-42","scope":"orders:read"}
tag = MAC(secretKey, UTF8(message))
~~~

Anyone who sees the message can still read `sub`/`scope`. If **confidentiality** is required, use TLS, JWE, or appropriate AEAD/encryption; do not treat a MAC as encryption.

## 6. HMAC-SHA-256 and the proper construction

**HMAC**, defined in RFC 2104, is a hash-based MAC. **HMAC-SHA256** uses SHA-256.

General representation:

\[
\operatorname{HMAC}_K(m) =
H\big((K' \oplus opad)\,\Vert\,H((K'\oplus ipad)\,\Vert\,m)\big)
\]

Where:

- **K** is the secret key.
- **m** is the message bytes.
- **H** is SHA-256 when using HMAC-SHA256.
- **ipad/opad** are the constants/padding defined by the HMAC standard.
- K' is normalized according to the block size of H.
- \(\Vert\) denotes concatenation of byte sequences.

**HMAC is not a homemade `SHA256(secret + message)` construction.** That naive construct is prone to design flaws, ambiguity, or length-extension attacks under certain conditions. Always use a **standard HMAC library**; do not implement the formula yourself.

### HMAC-SHA-256 output

HMAC-SHA-256 typically has a **256-bit** tag. In JWS HS256, the tag is Base64URL-encoded as the signature segment. Practical security still depends on secret entropy, key protection, attempt rate, and proper verification.

### Replay is not solved by HMAC

A webhook request has:

~~~text
body = {"event":"order.approved","orderId":"123"}
timestamp = 2026-11-23T01:00:00Z
requestId = "evt-123"
tag = HMAC_SHA256(K, canonicalRequest)
~~~

An attacker can replay the **exact same message, timestamp, and tag** if the recipient does not check freshness and replay. Combine it with a **timestamp window, nonce/requestId store, and idempotency**. HMAC prevents content modification; it does not by itself prevent replay.

## 7. JWS HS256 is HMAC

According to JSON Web Algorithms, **HS256 = HMAC using SHA-256**:

~~~text
AS:
    holds secret K
    creates HS256 JWS signature/tag using HMAC(K, signingInput)

Resource Server:
    also holds secret K
    uses HMAC(K, signingInput) to verify
~~~

**Any verifier that knows K has the capability to create a valid HS256 JWT.** This is a **trust boundary and secret distribution** issue; it does not mean HMAC-SHA-256 itself is a weak algorithm.

~~~mermaid
flowchart TD
    AS["Authorization Server holds secret K"] --> O["Orders API also holds K"]
    AS --> P["Payments API also holds K"]
    AS --> R["Reports API also holds K"]
    O -.->|"If K leaks from Orders, an attacker can forge tokens for any service trusting K"| P
~~~

With multiple RSs, partners, or multiple trust domains, sharing a signing secret across every verifier increases the **blast radius**. Evaluate using asymmetric signatures: the issuer holds the private key, and the RS only holds the public key.

### HS256 key management

- Generate the secret from a **cryptographically secure random number generator** with sufficient entropy per profile/policy; never use a password, company name, or guessable string.
- Store it in a KMS/secret manager; never hardcode it into a repository, image, or build artifact.
- Separate secrets by issuer, environment, and token purpose if the trust model requires it.
- Control key retrieval, rotation, auditing, and access permissions for each RS.
- Do not reuse the JWT-signing secret for HMAC logging fingerprints or unrelated webhooks.
- When a secret is compromised, rotate/disable the old secret and review JWTs still accepted by RSs.
- Do not choose a JWT algorithm arbitrarily from the header; HS256 should only be allowed when the verifier **has the exact HMAC secret intended for that purpose**.

## 8. Digital signatures use two types of keys

**Asymmetric digital signatures** separate:

- **Private key**: held only by the issuer/signing service to create signatures.
- **Public key**: distributed via trust configuration/JWKS so RSs can verify.

~~~text
signature = Sign(privateKey, messageBytes)
valid = Verify(publicKey, messageBytes, signature)
~~~

With a secure algorithm/key, the public key **does not allow creating a valid signature**.

~~~mermaid
flowchart LR
    AS["Authorization Server holds private signing key"] -->|"Signed JWT"| C["OAuth Client"]
    C -->|"Bearer JWT"| RS["Orders Resource Server"]
    JWKS["Trusted JWKS / public verification key"] --> RS
    RS --> CHECK["Verify signature and token claims"]
~~~

**A party verifying with a public key does not need to know the private key.** This is an important advantage when multiple APIs need to verify tokens while only the AS has issuance authority.

### Is non-repudiation absolute?

A digital signature can support evidence that **the private key was used to sign the data**, but it does not by itself prove a specific person intentionally signed it or establish absolute legal non-repudiation.

You also need certificate/issuer trust, key custody, auditing, timestamps, governance processes, and key-compromise assessment.

In JWTs, the primary goal is **integrity and origin authentication based on issuer/key trust**. It does not by itself confirm an End-User's action.

## 9. RS256, PS256, ES256, and EdDSA

Common JOSE algorithms:

| JWS alg | Algorithm family | Key points to remember |
| --- | --- | --- |
| **HS256** | HMAC-SHA-256. | **Symmetric MAC**; any verifier knowing the secret can forge. |
| **RS256** | RSASSA-PKCS1-v1_5 with SHA-256. | Asymmetric RSA signature; verify padding/algorithm strictly. |
| **PS256** | RSASSA-PSS with SHA-256. | RSA-PSS differs from RS256; PSS parameters follow JWA profile. |
| **ES256** | ECDSA P-256 with SHA-256. | Signature in JWS uses fixed-width r\|\|s, do not confuse with DER. |
| **ES384** | ECDSA P-384 with SHA-384. | Profile and key/curve must match. |
| **EdDSA** | Edwards-curve signature such as Ed25519 when profile supports it. | Algorithm/curve/JWK support must be profile-compatible. |

### RS256 differs from PS256

Both algorithms use RSA but differ in padding/signature schemes. A verifier must not silently "try every RSA algorithm" until one passes. **Allow the exact configured algorithm and validate the proper profile.**

### ECDSA requires a secure nonce/k

ECDSA requires proper algorithmic handling of the nonce/k; reuse or weak generation can leak the private key. Use a reputable cryptographic library or HSM; **never pick a random k yourself**.

Ed25519 has its own signature design; do not apply ECDSA nonce rules to Ed25519.

### Choosing an algorithm by architecture

Consider:

- Algorithms/curves supported by the AS, RS, JOSE library, and runtime environment.
- Organizational security regulations.
- Trust boundaries: who is allowed to sign and who only needs to verify.
- Key management: HSM/KMS, rotation, `kid`, JWKS cache.
- Token size/performance based on measurement, not guesswork.
- Ecosystem compatibility and negative test coverage.

No algorithm saves a system if the **private key or HMAC secret is leaked**, or if the RS ignores issuer/audience checks.

## 10. Comparing security properties

| Property | Unkeyed hash | HMAC/MAC | Digital signature |
| --- | --- | --- | --- |
| **Integrity with a trusted expected digest/tag/signature** | Yes. | Yes. | Yes. |
| **Authenticates a party knowing the shared secret** | No. | Yes. | No (not via shared-secret mechanism). |
| **Public-key verification** | No. | No. | Yes. |
| **RS cannot mint tokens when holding only verification material** | Not applicable. | No if the RS knows the MAC secret. | Yes if the RS holds only the public key. |
| **Payload confidentiality** | No. | No. | No. |
| **Prevents token replay** | No. | No. | No. |
| **Automatically checks audience, scope, exp** | No. | Only protects claims; RS must still check. | Only protects claims; RS must still check. |
| **Automatically grants permission on a record** | No. | No. | No. |

**A valid signature is not an authorization decision.** A token with a valid signature but the wrong audience, expired lifetime, or revoked status must still be rejected.

## 11. Which bytes does JWT/JWS sign?

**JWT** is a format for representing claims; **JWS** is the integrity/authenticity protection mechanism commonly used for signed JWTs.

Standard JWS Compact Serialization has **three parts**:

~~~text
BASE64URL(UTF8(protectedHeaderJson))
.
BASE64URL(payloadBytes)
.
BASE64URL(signatureBytes)
~~~

The segments are **Base64URL encoded**, not encrypted for confidentiality.

Illustrative header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "key-2026-11"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "https://orders.example.test/api",
  "client_id": "dashboard-web",
  "scope": "orders:read",
  "iat": 1730000000,
  "nbf": 1730000000,
  "exp": 1730000900,
  "jti": "example-token-123"
}
~~~

The NumericDate values in the example are dummy past data; this is not yet a signed token.

### Signing input

For standard Compact JWS:

~~~text
signingInput =
    ASCII(
      BASE64URL(UTF8(protectedHeaderJson))
      + "."
      + BASE64URL(payloadBytes)
    )
~~~

Depending on the algorithm:

~~~text
HS256:
    tag = HMAC_SHA256(secret, signingInput)

RS256:
    signature = RSASSA_PKCS1_V1_5_SIGN(privateKey, signingInput, SHA256)

PS256:
    signature = RSA_PSS_SIGN(privateKey, signingInput, SHA256, JWA parameters)

ES256:
    signature = ECDSA_SIGN(privateP256Key, signingInput, SHA256, JOSE encoding)
~~~

This is **pseudocode**, not a formula to implement yourself in a controller. The JOSE library handles signing input, encoding, padding, signature format, and cryptographic errors.

**Do not parse JSON and re-serialize it to check the signature.** A JSON payload can share the same semantics with different bytes. You must verify the exact JWS bytes per profile.

Extensions such as unencoded payload per RFC 7797 should be enabled/checked **only when permitted by the profile**; do not apply them by default to JWT access tokens.

## 12. Token issuance and verification pipeline

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant K as KMS / HSM signing key
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant J as Trusted JWKS

    AS->>AS: Check client, grant, audience, scope, and policy
    AS->>AS: Build header and claims per JWT profile
    AS->>K: Sign JWS signing input
    K-->>AS: Signature bytes
    AS-->>C: Signed JWT access token
    C->>RS: Bearer JWT over HTTPS
    RS->>J: Fetch public key by trusted issuer/kid
    J-->>RS: Verification JWK
    RS->>RS: Verify signature/alg/key
    RS->>RS: Check issuer/audience/time/type/scope/permission
    RS-->>C: Allow or deny
~~~

If the AS uses KMS, having a non-exportable private key is a major advantage, but **KMS may not know on its own which claims/scopes are valid**. The AS must enforce issuance policy before requesting a signature.

**A signing service permitted to sign arbitrary payloads can still be abused even when the private key sits safely inside an HSM.**

## 13. Cryptographic validation differs from authorization

A validly signed access token might contain:

~~~json
{
  "iss": "https://identity.example.test",
  "aud": "https://payments.example.test/api",
  "scope": "payments:read",
  "exp": 1730000900
}
~~~

The Orders API must reject it because `aud` is not intended for Orders.

| Check group | Required condition |
| --- | --- |
| **Cryptographic** | Valid signature, allowlisted algorithm, correct key type and key trust. |
| **Issuer** | `iss` matches the RS's trusted issuer. |
| **Type/profile** | It is an OAuth access token conforming to the profile supported by the RS. |
| **Audience** | `aud` matches the exact resource identifier of Orders. |
| **Time** | `exp` has not passed, `nbf`/`iat` follow profile and clock-skew policy. |
| **Scope** | Exact granted scope for the endpoint/method. |
| **Principal** | Client/user/service identity matches grant and context. |
| **State** | Not revoked/denied within SLA if a state mechanism exists. |
| **Proof** | DPoP/mTLS proof if the token is sender-constrained. |
| **Resource policy** | Permission on the order, tenant, ownership, and business state. |

~~~text
function allowOrdersAccess(jwt, request):
    verified = trustedJwtVerifier.verify(jwt, allowedAlgorithmsAndKeys)
    if not verified:
        DENY_401()

    requireIssuer(jwt.iss, expectedIssuer)
    requireAccessTokenProfile(jwt)
    requireAudience(jwt.aud, ordersAudience)
    requireValidTime(jwt.exp, jwt.nbf)
    requireNotRevokedWhenPolicyRequires(jwt)
    requireSenderProofIfApplicable(request, jwt)
    requireExactScope(jwt.scope, "orders:read")
    requirePermission(jwt.principal, request.order)
    return PROCESS_REQUEST
~~~

**A valid signature is a necessary condition, not sufficient for authorization.**

## 14. Algorithm confusion and alg=none

A JWT header contains **alg**, but the header comes from an **unverified** token. Flawed design:

~~~text
algorithm = untrustedJwtHeader.alg
verifyWithAnyAlgorithm(algorithm, configuredKey)
~~~

### HS256/RS256 confusion

A class of vulnerabilities occurs when a verifier:

1. Is designed to accept **RS256**, holding an RSA public key.
2. The attacker knows the public key, which is not secret.
3. The attacker crafts a header with **alg=HS256**, using the public-key bytes as an HMAC secret.
4. A misconfigured verifier uses the same public-key bytes to verify HS256.
5. A forged JWT may be accepted.

Modern libraries typically help prevent this class of bug, provided **the algorithm and key type are properly configured**.

### Prevention rules

- **Explicitly allowlist `alg`** per issuer/profile; never trust `alg` in the header as policy.
- **Bind `alg` to key type**: HS256 only uses a symmetric secret, RS/PS use an RSA public key, ES uses the proper EC key/curve.
- Never try all algorithms until one passes.
- During algorithm migrations, manage key/issuer/`alg` policies explicitly.
- Never accept **alg=none** for APIs requiring cryptographically authenticated access tokens.
- Reject JOSE critical headers/extensions outside the supported profile.
- **Separate validators** by token type to prevent using an ID token in place of an access token.

JOSE includes unsecured JWTs for specialized scenarios, but **being able to parse an `alg=none` token does not mean an API is allowed to accept it**.

## 15. kid, JWKS, and key source selection

A JWS header may contain:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "issuer-key-2026-11"
}
~~~

**`kid` is a token-supplied identifier**, and should only be used to look up keys in a **trusted issuer-specific JWKS/key registry**. It does not by itself prove the key is trustworthy.

### Trusted JWKS

RS issuer configuration:

~~~text
expectedIssuer:
    https://identity.example.test

trustedMetadata:
    issuer = https://identity.example.test
    jwks_uri = https://identity.example.test/.well-known/jwks.json
~~~

The RS needs issuer binding, TLS/hostname verification, algorithm allowlisting, key use/curve checks, and a cache policy. Do not take the JWKS URL from query parameters, client HTTP headers, or untrusted claims.

### jku and embedded jwk trust-boundary attacks

An attacker can supply:

~~~json
{
  "alg": "RS256",
  "jku": "https://attacker.example.test/jwks.json",
  "kid": "attacker-key"
}
~~~

If the verifier fetches keys from that URL and trusts them, the attacker can mint JWTs with their own private key. **A valid signature against an attacker's public key does not prove the AS issued the token.**

Similarly, enforce explicit policies for **jwk/x5u/x5c**: do not arbitrarily trust URLs or certificates proposed by the token.

### kid injection and multi-issuer

Do not concatenate `kid` into filesystem paths or unparameterized SQL statements:

~~~text
readFile("/keys/" + jwt.header.kid)
lookupSQL("... WHERE kid = '" + jwt.header.kid + "'")
~~~

Restrict `kid` format/length, use a parsed trusted key map/JWKS, handle unknown `kid`/duplicate IDs, and never fall back to keys from another issuer. **`kid` is not globally unique**; two issuers can assign the same `kid`.

## 16. Key rotation: planned vs. emergency

### Planned rotation

Suppose the issuer transitions from **K-old** to **K-new**.

~~~text
K-new:
    AS uses private key to sign new tokens
    RS fetches public key from trusted JWKS

K-old:
    may continue to be trusted to verify unexpired old tokens
    only when K-old is not compromised
~~~

A safe rollout:

1. Generate K-new in KMS/HSM or a trusted key store.
2. Publish public key K-new via JWKS before or concurrently with starting to sign, per the rollout plan.
3. AS signs new tokens with private key K-new using the corresponding `kid`.
4. RS refreshes trusted JWKS and checks issuer/key type/allowed algorithms.
5. If K-old is not compromised, retain the old public key long enough to verify valid unexpired tokens.
6. Remove K-old per TTL and verify all RSs have updated.
7. Monitor unknown `kid`, signature failures, and JWT issuer/type/audience mismatches.

### When a private key is compromised

An attacker can sign forged JWTs on their own. **Denylisting a few known `jti` values is insufficient**, because the attacker can generate different `jti` values.

An emergency response is required:

- Stop signing with K-old and generate a new key in a clean environment.
- Remove **K-old from the trust set** of all RSs/gateways, handling JWKS caches and offline RSs.
- Re-evaluate legitimate tokens under the same key that may be affected; prepare to reissue tokens.
- Measure propagation SLO; do not declare completion just because the JWKS endpoint removed the key.
- Investigate signs of forged tokens, resource impact, and the root cause of key exposure.

### If an HS256 secret is leaked

Every verifier holding the same HMAC secret has the capability to sign tokens. A secret leak at one RS can affect every service trusting K. You must rotate/disable the old secret, audit distribution, and evaluate migrating to asymmetric signing for multiple RSs.

## 17. JWS, JWE, and TLS are not interchangeable

| Tool | Primary protection | Does not automatically protect against |
| --- | --- | --- |
| **JWS** | Integrity and authenticity via signature/MAC. | Confidentiality, expiry, replay, business authorization. |
| **JWE** | Confidentiality/integrity per encryption profile. | Issuer trust and API authorization without proper checks. |
| **TLS** | Authenticated transport between endpoints. | Claims/token type/audience issues and token theft from storage. |
| **AES-GCM at rest** | Authenticated encryption for stored data/tokens. | Revoking a copied Bearer token. |
| **Hash lookup** | Reduces raw opaque tokens stored in DB if entropy is sufficient. | Recovering tokens or authenticating the issuer. |

Base64URL-encoded JWT/JWS payloads are normally **readable**, so do not put unnecessary PII or secrets into a JWT.

A signed Bearer token must still travel over HTTPS. TLS does not prevent token leakage from XSS, extensions, logs, or malware; storage hygiene, least privilege, and revocation policies are required.

## 18. Valid MAC/signature does not prevent token replay

Suppose an attacker obtains a JWT T:

~~~text
T.signature = valid
T.aud = orders-api
T.scope = orders:read
T.exp = future
~~~

The attacker can send **T as-is** to the Orders API if T is a Bearer token and has not been invalidated. There is no need to break SHA-256/RSA or modify the payload.

Countermeasures:

- Short-lived access tokens, narrow scopes/audiences, TLS, and log redaction.
- Protect client token storage; never put bearer tokens in URLs.
- Revocation/denylist/introspection when blocking before `exp` is needed.
- Tenant/resource-level authorization and anomaly monitoring.
- **DPoP or mTLS-bound AT** if the threat model requires proof of possession.

### DPoP proof is a different signature from the AS signature

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant C as Client holding DPoP private key
    participant RS as Resource Server

    AS-->>C: Access token bound to DPoP key thumbprint
    C->>C: Sign proof with method, URI, timestamp, jti
    C->>RS: Bearer/bound AT + DPoP proof per profile
    RS->>RS: Verify AS token and audience/scope
    RS->>RS: Verify proof signature, binding, and replay guard
    RS-->>C: Allow or deny
~~~

The token signature proves the AS signed the claims. The DPoP proof proves the caller possesses the private key bound to the token **in the current request**. The two mechanisms do not replace each other.

## 19. ID token and access token: same key, different purpose

In OIDC, an **ID token** is intended for the Relying Party/client to verify authentication; in OAuth, an **access token** is intended for a Resource Server.

~~~text
ID token:
    aud = dashboard-web
    intended for RP login context

Access token:
    aud = https://orders.example.test/api
    scope = orders:read
    intended for Orders API
~~~

An OP/AS may use the same signing key for both. If an RS only checks the signature without checking **type/audience**, an ID token can be wrongly accepted as an AT (**cross-JWT confusion**).

Countermeasures:

1. Separate the RP's ID-token validator and the RS's access-token validator.
2. Check issuer, `aud`, time, type/profile, and required claims **per purpose**.
3. The RFC 9068 JWT access token profile includes explicit typing such as **at+jwt** per profile rules.
4. Never treat an ID token containing a custom role as a token authorized to call APIs.
5. Never forward a Payments AT to Orders just because they share the same issuer/`sub`.
6. When multiple token types share a key, enforce mutually exclusive rules to prevent cross-JWT confusion per RFC 8725.

The **`typ=at+jwt` header** does not replace verifying the signature, issuer, and audience.

## 20. Valid crypto with flawed issuance policy

An AS might have a bug:

~~~text
Client = reporting-bot
Requested scope = payments:approve
AS grant policy = buggy, mistakenly grants the entire requested scope
Signature = completely valid
~~~

The signature only protects the **bytes the AS signed**; it does not ensure the claims were granted properly under business rules.

Defense in depth is needed across layers:

- AS checks **client–resource–scope allowlists**, consent, grant, and audience.
- The signing service has restricted invocation permissions, auditing, and private-key protection.
- RS checks issuer, audience, type, `exp`, scope, client/principal, and resource/tenant permissions.
- Anomaly monitoring on sensitive permission issuance.
- When mis-issued, block new issuance, revoke related tokens/grants, and measure RS enforcement.
- Negative test coverage for over-privilege and cross-resource token forwarding.

**A valid MAC/signature cannot substitute for a sound authorization policy.**

## 21. Java: SHA-256 and HMAC-SHA256 with standard APIs

Java provides **MessageDigest** for SHA-256 and **Mac** for HMAC. The following code demonstrates using JCA rather than implementing HMAC manually.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HashAndHmacDemo {

    public static byte[] sha256(byte[] message) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        return md.digest(message);
    }

    public static byte[] hmacSha256(
            byte[] key,
            byte[] message) throws Exception {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(message);
    }

    public static boolean verifyHmacSha256(
            byte[] key,
            byte[] message,
            byte[] suppliedTag) throws Exception {

        byte[] expectedTag = hmacSha256(key, message);
        return MessageDigest.isEqual(expectedTag, suppliedTag);
    }

    public static void main(String[] args) throws Exception {
        byte[] message =
                "orders:read".getBytes(StandardCharsets.UTF_8);

        // Demo: credential retrieved from a controlled secret source.
        // Never hardcode keys in source code.
        String encoded = System.getenv("EXAMPLE_HMAC_KEY_B64");

        if (encoded == null) {
            throw new IllegalStateException("Missing demo HMAC key");
        }

        byte[] key = Base64.getDecoder().decode(encoded);

        byte[] digest = sha256(message);
        byte[] tag = hmacSha256(key, message);

        String digestUrl = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(digest);

        System.out.println("SHA-256 digest: " + digestUrl);
        System.out.println(
                "HMAC verification: "
                + verifyHmacSha256(key, message, tag)
        );

        // Never log real credential keys or tags.
        java.util.Arrays.fill(key, (byte) 0);
    }
}
~~~

### Security remarks

1. **MessageDigest** only computes a digest with no secret key. It does not by itself authenticate the issuer.
2. **Mac** uses HMAC-SHA256 with a secret key. Ensure the key has sufficient entropy and is retrieved from a secret manager or trusted key-management mechanism.
3. **StandardCharsets.UTF_8** ensures consistent bytes; never rely on the default charset.
4. **MessageDigest.isEqual** should be used instead of naively comparing byte by byte and returning immediately on mismatch. Even so, the application still needs to handle tag length/profile properly.
5. The example only produces an HMAC tag and **does not encrypt the message**.
6. Zeroing out `byte[]` only reduces the lifetime of one key copy and does not guarantee the secret disappears from every JVM/OS copy; prefer a KMS or secret manager with appropriate boundaries.
7. Environment variables also carry exposure risks via process dumps/configs; secret injection must follow security policy.
8. When using HMAC to sign JWTs, **do not manually assemble and verify JWS in a controller**. Use a JOSE/JWT library that validates headers, `alg`, issuer, and claims.

### Do not use hashes as password verifiers for low-entropy tokens

For opaque tokens generated by a strong CSPRNG, hash lookup can be reasonable. For passwords, the API must use a password KDF like Argon2id, not plain SHA-256. For client secrets lacking sufficient entropy or already leaked, hashing cannot replace credential rotation.

## 22. Java: RSA-PSS signing and verification

**RSASSA-PSS** is an asymmetric signature scheme; Java JCA provides **Signature**. The example below generates an **in-memory key strictly for learning**, signs a message, and verifies with the public key.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;

public final class RsaPssDemo {

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");

        generator.initialize(3072, new SecureRandom());
        KeyPair pair = generator.generateKeyPair();

        byte[] message =
                "example-signed-message".getBytes(
                        StandardCharsets.UTF_8);

        // Parameters aligned with JOSE PS256 design:
        // SHA-256, MGF1(SHA-256), 32-byte salt length.
        PSSParameterSpec pss = new PSSParameterSpec(
                "SHA-256",
                "MGF1",
                MGF1ParameterSpec.SHA256,
                32,
                1
        );

        Signature signer = Signature.getInstance("RSASSA-PSS");
        signer.setParameter(pss);
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.setParameter(pss);
        verifier.initVerify(pair.getPublic());
        verifier.update(message);

        boolean valid = verifier.verify(signature);

        if (!valid) {
            throw new SecurityException("Invalid signature");
        }

        System.out.println("Signature verified: " + valid);
    }
}
~~~

### Why is this not yet PS256 JWT generation code?

- The **message** in the example is an arbitrary string, not a **JWS signing input**.
- It does not construct a protected header, payload, Base64URL compact serialization, `kid`, or JWKS.
- It lacks issuer/audience/`exp`/scope and an access-token profile.
- Generating a private key on every run is **unsuitable for production**; signing keys must have a proper lifecycle, security boundary, backup/rotation, and auditing.
- RSA-PSS has mandatory parameters per JWA; the snippet only illustrates the SHA-256/MGF1-SHA256/saltLen 32 parameter set for PS256. Use a JOSE library to handle protocol checks rather than guessing.
- Providers/JDKs may have different API requirements for `init`/`setParameter`; always test on the target runtime.

### ES256 is not RSA-PSS

ES256 uses ECDSA P-256. The JWS representation of an ECDSA signature is fixed-width **R || S**, whereas some JCA APIs use ASN.1 DER for ECDSA signatures.

**Never copy an ECDSA DER signature directly into a compact JWS** without converting properly per JWA. It is better to use a JOSE library supporting the chosen algorithm rather than writing conversion logic manually.

### Digital signatures differ from TLS client authentication

The AS's signature on a JWT does not prove the connecting client holds an associated private key or certificate. For DPoP/mTLS-bound tokens, the RS must additionally verify the HTTP request's proof/certificate against the token binding.

## 23. Spring Security: JWT decoder with issuer/audience/algorithm policy

Example Resource Server configuration for a single issuer and **RS256**. This illustrates where to attach validators and must be adapted to your Spring Security version and deployed profile.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class OrdersJwtValidationConfig {

    private static final String ISSUER =
            "https://identity.example.test";

    private static final String JWKS_URI =
            "https://identity.example.test/.well-known/jwks.json";

    private static final String AUDIENCE =
            "https://orders.example.test/api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(JWKS_URI)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> withIssuer =
                JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> withAudience = jwt -> {
            List<String> aud = jwt.getAudience();

            if (aud != null && aud.contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }

            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Invalid access token audience",
                            null
                    )
            );
        };

        OAuth2TokenValidator<Jwt> withType = jwt -> {
            String typ = jwt.getHeaders().get("typ") instanceof String
                    ? (String) jwt.getHeaders().get("typ")
                    : null;

            // RFC 9068 explicit typing per profile.
            if ("at+jwt".equals(typ)
                    || "application/at+jwt".equals(typ)) {
                return OAuth2TokenValidatorResult.success();
            }

            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Wrong JWT token type",
                            null
                    )
            );
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        withIssuer,
                        withAudience,
                        withType
                )
        );

        return decoder;
    }
}
~~~

### Limitations of the example

- **Not a complete production configuration**: you also need `SecurityFilterChain`, routes/methods, authorities/scopes, and business permissions.
- **Issuer/JWKS URI** are trusted values from configuration, not taken from the JWT header `jku` or user request.
- **RS256** is an illustrative allowlist. For PS256/ES256/EdDSA, use library APIs supporting the exact profile/algorithms and key type.
- **Audience `contains`** fits some profiles; if the RS requires a **single audience**, reject multi-`aud` tokens outside policy.
- **`typ`** may be interpreted or handled internally differently by JOSE libraries/decoders depending on the Spring version; verify supported APIs, actual behavior, and RFC 9068 profile rather than assuming the example's string check suffices for every environment.
- Other **RFC 9068 JWT AT profile** requirements still need checking; `typ` alone is not enough. You must distinguish `client_credentials` from user grants via subject/client/policy.
- **`exp`, `nbf`, and issuer validators** are wired via the library, but verify actual behavior and allowed clock skew/version.
- **`orders:read` permissions** and tenant/ownership must be enforced at the RS; the signing key says nothing about business permissions.
- For tokens revoked before `exp`, you need state lookup/denylist/introspection by design; offline signature validation does not automatically know about revocation.
- Never enable a fallback decoder for `alg=none`, HS256, or another issuer when RS256 validation fails.

### Why not rely entirely on the JWT header?

Headers like `typ`/`alg`/`kid` are **data inside the token that must be cryptographically verified**. The library configured with trusted issuers/keys/algorithms must process headers per policy rather than letting the token dictate the trust anchor.

### Comparing HMAC and RSA verifiers in Java

- **HMAC**: the verifier holds a secret that can also create MACs; do not distribute the secret indiscriminately to every service.
- **RSA/ECDSA/EdDSA**: the verifier holds the public key; only the signing service holds the private key.
- **JWT signing**: produces a signature over the JWS signing input, not just signing an arbitrary user-role string.
- **JWT authorization**: after verification, still check issuer, audience, type, `exp`, scope, and permissions.

**Configuring the library properly usually matters far more than writing an extra `RSA.verify()` method in a controller.**

## 24. Cryptographic misconceptions leading to token vulnerabilities

| Misconception | Why is it wrong? | Right approach |
| --- | --- | --- |
| **`SHA-256(payload)` counts as a signature** | An attacker can compute the digest for a modified payload. | Use JWS HMAC or digital signature with a trusted key. |
| **Base64URL is encryption** | Encoding protects neither confidentiality nor integrity. | JWS for integrity; JWE/TLS/AEAD for confidentiality at the proper layer. |
| **Hashing low-entropy tokens** | Vulnerable to offline dictionary brute-force. | High-entropy CSPRNG tokens; passwords use KDF with salt/cost. |
| **`SHA256(secret + message)` is HMAC** | Homemade constructs suffer from flaws/length-extension/ambiguity. | Use standard HMAC via a library. |
| **An RS holding an HS256 secret cannot sign** | An HMAC verifier holding the secret can generate tags. | Separate trust; consider asymmetric signatures. |
| **RS256 and PS256 are the same** | RSA signature schemes differ in padding/parameters. | Allowlist and verify the exact algorithm. |
| **A DER ECDSA signature is always a JWS ES256 signature** | JOSE uses fixed-width `r\|\|s`. | Let a JOSE library handle conversion. |
| **Just read JWT claims without verifying** | Payload can be forged/modified. | Verify JOSE signature/`alg`/key before trusting. |
| **Use `alg` header as policy** | Header before verification is attacker-controlled. | Allowlist `alg` by issuer/profile. |
| **Accept `alg=none`** | No cryptographic authentication for JWTs requiring signatures. | Reject per access-token profile. |
| **Fetch public key from arbitrary `jku`** | Attacker supplies their own key to verify self-signed tokens. | Trusted issuer-specific JWKS. |
| **Trust `kid` as the key's origin** | `kid` is just a hint/ID and can collide across issuers. | Bind issuer, key type, use, and `alg`. |
| **Valid JWT signature means API access is allowed** | Token may have wrong `aud`/scope/time/type/tenant. | Cryptographic + semantic + business validation. |
| **Use an ID token as an access token** | ID token is for the RP; audience/purpose differs. | RS accepts only AT matching profile/`aud`. |
| **One AS signs everything so use one validator** | Risks cross-JWT confusion. | Separate validators per token purpose. |
| **Signatures prevent replay** | Attacker can present the exact Bearer token. | TTL, audience, TLS, sender-constraining, and revocation. |
| **Rotating keys immediately stops RS from trusting old keys** | JWKS keys may be cached. | Measure propagation; emergency trust removal on compromise. |
| **Denylisting known `jti`s solves a signing key leak** | Attacker mints forged JWTs with new `jti`s. | Remove trust in the compromised private key. |
| **Comparing HMAC with string `==` / early byte exit** | May introduce timing/encoding ambiguity. | Validate length/profile and use library constant-time compare. |
| **JWS keeps `sub`/`email` secret** | Payload is normally decodable. | Minimize claims; use JWE/other confidentiality controls when needed. |
| **A client secret in JWT payload is safe because it is signed** | Signature does not encrypt the secret. | Never put credentials in token payloads. |
| **KMS protects the key so the AS cannot issue wrong permissions** | KMS will sign payloads requested by a compromised AS. | Issuance policy, ACLs, approvals, and monitoring. |

### A specific pitfall: hashing to make a homemade "signed JWT"

Wrong:

~~~text
header.payload.SHA256(header + "." + payload)
~~~

Without a secret or private key, an attacker can craft a new header/payload and recompute the hash. Never use this pattern for token authentication.

### A specific pitfall: comparing HMAC tags as text strings

A tag is **bytes**. If the producer uses Base64URL while the verifier decodes standard Base64, or if padding/normalization differs from the profile, logic errors or acceptance of non-canonical representations can occur.

You should:

1. Parse the token/tag strictly per the encoding.
2. Check expected tag length and algorithm.
3. Compute the expected tag with a standard HMAC library.
4. Use an appropriate comparison primitive to reduce timing leaks.
5. Fail closed on malformed encoding or mismatched tags.

Do not write your own loop returning `false` on the first differing byte and consider it constant-time.

## 25. Integrated scenarios in OAuth systems

### Case A — Orders API and Payments API both verify JWTs

**Context:**

~~~text
AS:
    issues ATs for Orders and Payments using a private RSA key

Orders:
    holds public key
    aud = orders-api

Payments:
    holds public key
    aud = payments-api
~~~

An attacker steals an AT with `aud=Orders` and sends it to Payments.

**Correct outcome:** Payments may verify the signature successfully, **but must reject it** because `aud` is wrong. Using RSA does not replace audience restriction.

**Lesson:** The signature proves the AS issued the claims; the RS must enforce intended recipient and API permissions.

### Case B — HS256 secret shared across three services

AS, Orders, and Payments all hold the HMAC secret K. Orders is compromised and K appears in a memory dump log.

**Risk:** The attacker has K and can create HMAC tags for new tokens, not just read old ones. Impact can spread to Payments because it also trusts K.

**Containment:**

1. Disable/rotate K per incident playbook.
2. Securely distribute the new secret and measure when RSs stop trusting old K.
3. Audit forged JWTs used, scopes/audiences, and affected data.
4. Consider isolating trust domains or migrating to asymmetric signing so RSs only hold public verification keys.
5. Remediate the source of K leakage and harden memory/log/secret retrieval controls.

**Do not declare the incident resolved** just because the AS changed the secret while RSs still use the old secret from cache/config.

### Case C — Forged token with alg=HS256 sent to an RS expecting RS256

An attacker knows the issuer's public RSA key and constructs an HS256 JWT using those key bytes as the HMAC secret.

**Correct outcome:** The verifier configured for RS256 and an RSA public key **rejects `alg=HS256` immediately per algorithm policy**. It does not switch to an HMAC verifier.

**Negative test:** An `alg=HS256` header with a mathematically valid HMAC signature under the public-key bytes is still rejected by the RS.

### Case D — Signing key leaked while old JWTs have not expired

A backup containing the signing private key K-old becomes public. The AS rotates to K-new, but RSs still cache K-old in JWKS.

**Risk:** The attacker signs forged JWTs with K-old. RSs still trusting K-old may accept forged tokens, even though the AS never issued them.

**Containment:** Emergency-remove trust in K-old across RSs, check caches/edges/replicas, assess legitimate tokens under the affected key, measure SLOs, and audit anomalies.

### Case E — Validly signed claims with wrong permissions

The AS mistakenly grants `scope=payments:approve` to `reporting-bot` due to a policy bug. The JWT is properly signed with PS256.

**Correct architectural outcome:**

- The AS fixes the allowlist to stop issuing improper new tokens.
- Revoke affected tokens/grants per policy.
- The Payments API enforces **client/principal permissions**, not only scope/signature.
- Investigate actions taken prior to containment.

**Digital signatures do not fix flawed policy.**

### Case F — DPoP access token copied

An attacker copies an access token bound to a DPoP public key but does not possess the corresponding private key.

**Expected outcome:** The RS verifies the AS token but **rejects requests lacking a valid DPoP proof** or when the proof fails key/method/URI/time/replay constraints.

If the client runtime itself is compromised, the attacker may still ask the legitimate client to sign proofs; combine client protection, limited scopes, and monitoring.

## 26. Negative tests for hashes, HMACs, and digital signatures

The following tests use **test keys and synthetic tokens in an authorized environment**, without needing access to production signing secrets.

| Test | Input/scenario | Expected result |
| --- | --- | --- |
| **SHA-256 deterministic** | Same input bytes. | Same digest. |
| **Hash different bytes** | Change one input byte. | Different digest in the test case. |
| **Hash-only forged signature** | Attacker modifies payload and recomputes SHA-256. | RS rejects due to lack of valid MAC/signature. |
| **Hash vs encryption** | Attempt to decode digest to recover plaintext. | No corresponding decrypt operation exists. |
| **Plain SHA-256 password** | Password storage using only `SHA256(password)`. | Security review rejects; require password KDF. |
| **Weak opaque token** | Token is a guessable string. | Detected as lacking entropy; require CSPRNG. |
| **HMAC correct secret** | Valid message and tag. | Verification succeeds. |
| **HMAC wrong secret** | Same message, different key. | Verification fails. |
| **HMAC modified message** | Change scope, keep old tag. | Verification fails. |
| **HMAC modified tag** | Flip a bit in tag. | Verification fails. |
| **HMAC truncated tag** | Tag shorter than profile permits. | Fails strict policy. |
| **HMAC ambiguous encoding** | Malformed Base64URL/extra bytes. | Parser/verifier rejects. |
| **Timing-sensitive compare** | Tag compared using early-return code. | Test/review detects and replaces with safe primitive. |
| **Guessable HMAC secret** | Secret is a short password. | Weak key detected; blocked from deployment. |
| **HMAC secret leaked at RS** | Attacker obtains shared secret. | Incident response rotates and evaluates forgery scope. |
| **Valid RSA signature** | Matching key/message/`alg`. | Verification succeeds. |
| **Modified RSA payload** | Change bytes after signing. | Verification fails. |
| **Forged RSA signature** | Signed with attacker's private key. | RS rejects against trusted public key. |
| **Different issuer public key** | Token signed by issuer B sent to RS trusting issuer A. | Rejected. |
| **RS256 token on PS256-only RS** | Header/`alg` is RS256. | Rejected per allowlist. |
| **PS256 wrong parameters** | Mismatched PSS salt/hash/MGF parameters. | Verification fails. |
| **ECDSA wrong signature encoding** | JWS signature supplied as DER outside profile. | Rejected. |
| **ECDSA wrong curve** | EC key/curve outside allowed profile. | Rejected. |
| **alg=none** | Unsigned JWT. | RS rejects. |
| **HS/RS confusion** | HS256 tag using RSA public key bytes. | RS256 verifier rejects. |
| **Unknown alg** | Header proposes unsupported algorithm. | Rejected, no fallback. |
| **Unknown kid** | `kid` absent from trusted JWKS. | Rejected/refreshed under safe policy. |
| **kid from another issuer** | Two issuers share the same key ID. | Does not use wrong issuer's key. |
| **kid injection** | Path traversal/SQL fragment in `kid`. | Does not read files or execute dangerous queries. |
| **Untrusted jku** | Token points to attacker JWKS. | RS neither fetches nor trusts that URL. |
| **Attacker embedded jwk** | Token carries self-asserted public key. | Not treated as an issuer trust anchor. |
| **Wrong key use** | JWK not designated for appropriate signing/`alg`. | Rejected per profile. |
| **Cached compromised JWKS key** | K-old removed but RS still caches it. | Detected/blocked; do not report early containment. |
| **Valid JWT payload, invalid signature** | Valid claims, invalid signature. | Rejected. |
| **Valid JWT signature, wrong iss** | Issuer differs from trust config. | Rejected. |
| **Valid JWT signature, wrong aud** | Payments AT sent to Orders. | Rejected. |
| **Valid JWT signature, expired exp** | Token expired. | Rejected. |
| **Valid JWT signature, future nbf** | Token not yet valid. | Rejected. |
| **Valid JWT, insufficient scope** | Read-only AT calls approve. | Authorization denied. |
| **ID token as AT** | Validly signed ID token sent to RS. | Rejected on type/audience. |
| **Wrong typ** | JWT lacks RS-accepted profile. | Rejected. |
| **Revoked token** | Unexpired JWT but `jti`/grant revoked per policy. | RS blocks within SLA. |
| **Bearer replay** | Exact unexpired token resent. | Demonstrates signature alone does not prevent replay; apply sender/replay policy. |
| **Missing DPoP proof** | DPoP-bound AT request lacks proof. | Rejected. |
| **Wrong DPoP key** | Proof signed by key not matching token binding. | Rejected. |
| **DPoP replay** | Proof `jti`/time reused per policy. | Rejected. |
| **Wrong JWE parsing** | JWE treated as signed JWS AT. | Rejected or handled per profile. |
| **Token leaked in logs** | Logging records raw Authorization header. | Leakage test detects; redaction mandatory. |
| **Signing key leak** | Forged token signed with K-old after rotation. | All RSs with K-old distrusted must reject. |
| **AS overgrant** | Validly signed JWT with excessive scope. | Verify issuer/AS issuance and RS permissions; not just signature. |
| **Cross-tenant** | Valid signature/scope AT accessing another tenant's resource. | RS rejects. |

### Five-check mandatory matrix

~~~text
1. Modified payload + old signature -> DENY cryptographic verification.
2. alg HS256 in RS256-only verifier -> DENY algorithm policy.
3. Valid signature but wrong aud -> DENY recipient validation.
4. Valid signature but missing scope/permission -> DENY authorization.
5. Copied Bearer token -> assess replay risk, sender binding, and revocation.
~~~

## 27. Design and implementation checklist

1. **Purpose:** Have hash, MAC, and digital signature been clearly distinguished in the architecture?
2. **Hash:** Are SHA-256 or policy-approved primitives used without treating a hash as authentication?
3. **Passwords:** Are passwords never stored as plain SHA-256, using a standard password KDF instead?
4. **Opaque tokens:** Are tokens generated with sufficient CSPRNG entropy, and are lookup digests/HMACs designed safely?
5. **Hash logs:** Are raw tokens excluded from logs, with any needed fingerprints governed by privacy/retention policies?
6. **MAC:** Is standard HMAC used instead of `SHA256(secret+message)`?
7. **HMAC keys:** Are secrets strong, never hardcoded, and managed via secret manager/KMS?
8. **Key separation:** Are JWT, webhook, and logging fingerprint keys kept separate from cross-purpose reuse?
9. **HS256 trust:** Do only parties truly authorized to have signing power receive the secret?
10. **Asymmetric:** Do RSs hold only the public key while the private key stays with the signing authority?
11. **Algorithms:** Is there an explicit `alg` allowlist per issuer/profile rather than trusting the header?
12. **Key type:** Are HMAC secrets prevented from being used as RSA verification keys and vice versa?
13. **Unsigned:** Is `alg=none` rejected on OAuth APIs requiring signed tokens?
14. **JWS signing input:** Does a JOSE library verify the exact bytes rather than re-serializing JSON?
15. **Key lookup:** Does `kid` only look up keys in trusted issuer-specific JWKS, handling unknown/duplicate `kid` safely?
16. **Remote keys:** Does the verifier refuse to fetch token-specified `jku`/`x5u` without an explicit trust contract?
17. **Issuer:** Are JWTs bound to trusted issuers without mixing keys across multiple ASs?
18. **Token purpose:** Do ID tokens, access tokens, logout tokens, and client assertions have separate validators?
19. **Audience:** Does the RS validate the exact resource identifier rather than just the signature?
20. **Time:** Are `exp`/`nbf`/`iat` validated per profile with reasonable clock skew?
21. **Scope/permission:** Does the RS enforce endpoint scopes and resource/tenant policies?
22. **Revocation:** For offline JWTs, are TTL/denylist/version/introspection aligned with the threat model?
23. **Replay:** Short-lived ATs, TLS, no token leakage; DPoP/mTLS when sender proof is needed?
24. **JWE:** If claim confidentiality is required, is a proper encryption profile used rather than mistaking JWS for encryption?
25. **Key rotation:** Is there a plan for pre-publishing, JWKS caching, retiring old keys, and negative tests?
26. **Key compromise:** Is there an emergency playbook to remove compromised keys from trusted RSs and measure propagation?
27. **ECDSA/PS256:** Does the library handle curves, encoding, and PSS parameters per JOSE?
28. **Constant-time:** Does HMAC/tag verification use an appropriate comparison primitive instead of timing-leaky custom comparisons?
29. **Authorization:** Is a valid signature never treated as permission for any action?
30. **Monitoring:** Are `alg` mismatches, unknown `kid`, bad signatures, wrong audiences, replays, key retrieval, and cache lag monitored?
31. **Incident response:** Can secrets/private keys be rotated/revoked and enforcement verified upon exposure?
32. **Negative tests:** Is there a suite for tampering, `alg` confusion, `kid`/`jku`, signature errors, wrong token type/`aud`, and replay?

## Conclusion

**Hash, MAC, and digital signature are three distinct cryptographic tools**, not arbitrarily interchangeable:

- **Cryptographic hash**, such as SHA-256, produces an unkeyed digest as a data fingerprint; **it does not by itself authenticate the issuer or sender**.
- **MAC/HMAC**, such as HMAC-SHA256 or **HS256 in JWS**, protects integrity and origin authentication among parties knowing **the same secret**; any verifier holding the secret can also generate a valid tag.
- **Digital signature**, such as **RS256, PS256, ES256, or EdDSA per profile**, allows the issuer to keep the **private signing key** while Resource Servers only need the **public verification key**, separating issuance authority from verification.

When applied to JWT/OAuth, **a valid signature/MAC is only the starting point of validation**. The Resource Server must still check **issuer, audience, token type/profile, expiration, scope, principal, revocation status, sender proof when applicable, and resource-level permissions**. No primitive by itself resolves token theft/replay or flawed authorization policies.

Investing in **standard algorithms, trusted JOSE libraries, key management, JWT profile isolation, negative testing, and revocation/incident response** is what builds a token system with solid trust boundaries.

### References

- [FIPS 180-4 — Secure Hash Standard](https://csrc.nist.gov/pubs/fips/180-4/upd1/final)
- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104)
- [RFC 4231 — Identifiers and Test Vectors for HMAC-SHA algorithms](https://www.rfc-editor.org/rfc/rfc4231)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7797 — JWS Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797)
- [RFC 8037 — CFRG Elliptic Curve EdDSA for JOSE](https://www.rfc-editor.org/rfc/rfc8037)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [NIST SP 800-57 Part 1 — Key Management Guidance](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [OWASP JSON Web Token Cheat Sheet for Java](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
