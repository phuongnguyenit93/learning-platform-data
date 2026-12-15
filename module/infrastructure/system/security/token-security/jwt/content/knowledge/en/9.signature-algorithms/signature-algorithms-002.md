# RSA PKCS#1 v1.5 and the RS256, RS384, RS512 Algorithm Family

## 1. The Role of RSA Signatures in JWT

In **Security - JSON Web Token (JWT)**, a common use case is that the JWT issuer must prove the token contents have not been modified and were genuinely produced by a party holding a **valid signing key**. When a JWT is represented as a **JSON Web Signature (JWS)**, the `RS256`, `RS384`, and `RS512` algorithm family accomplishes this using **RSA with the RSASSA-PKCS1-v1_5 signature scheme**.

The most important characteristic of the RS family is **asymmetric cryptography**:

- **Private key:** kept secret by the issuer and used to **sign** tokens.
- **Public key:** parties that trust the key's origin can use it to **verify** signatures.
- Someone holding only the public key can verify signatures but cannot derive a valid RSA signature for a new message under standard security assumptions.

By separating signing authority from verification authority, an identity provider can issue JWTs for many independent APIs without sharing its private key. However, **an RSA signature does not encrypt the JWT**: the payload of a typical JWS remains readable after Base64URL decoding. If content confidentiality is needed, choose appropriate data design and encryption mechanisms, such as JWE.

**Scope:** This lesson belongs to the **Signature Algorithms** chapter of the **Security - JSON Web Token (JWT)** module, focusing on cryptographic standards, JWS format, key governance, verification, and implementation risks. All examples are independent of programming language and framework.

## 2. RSA and the RSASSA-PKCS1-v1_5 Scheme

### 2.1. Foundations of an RSA Key Pair

RSA uses a mathematically related pair of keys. Conceptually:

- **The public key** consists of a modulus `n` and a public exponent `e`.
- **The private key** holds the information needed to perform the signing operation, typically including `d` along with optimization parameters; those parameters must be protected as secrets.
- The signature is computed with the private key; the result is checked against the corresponding public key.

RSA security relies on proper key-pair generation, a sufficiently large modulus size, protection of the private key, and accurate signature-scheme implementation. You should never hand-roll RSA math, build padding manually, or inspect signature structure bytes directly in ordinary application code.

A common misconception is viewing RSA signing as "encrypting a hash with the private key." That phrasing is imprecise and often leads to flawed implementations. **RSASSA-PKCS1-v1_5 is a fully specified signature scheme**, comprising a hash function, standardized message encoding, the RSA primitive, and strict verification rules.

### 2.2. What Is PKCS#1 v1.5 for Signatures?

**PKCS#1** is a family of standards defining RSA-related mechanisms. The **RSASSA-PKCS1-v1_5** section specifies how to generate and verify *digital signatures*. This is a different mechanism from **RSAES-PKCS1-v1_5** used for *RSA encryption*; the two must not be conflated simply because both contain "PKCS#1 v1.5."

Given a byte message `M`, hash algorithm `H`, and RSA modulus size of `k` bytes, the encoding step for signing takes the conceptual form:

~~~text
digest = H(M)
T      = DER_Encode(DigestInfo(hashAlgorithm, digest))
EM     = 0x00 || 0x01 || PS || 0x00 || T

PS     = consecutive 0xFF bytes, at least 8 bytes long
length(EM) = k bytes
~~~

`DigestInfo` contains the hash algorithm identifier and the hash value, DER-encoded with an ASN.1 structure defined by the standard. After constructing `EM`, the scheme applies the RSA operation with the private key to produce the signature. The verifier applies the public-key operation and checks for an **exact** match against the standard-expected structure and encoding.

This has practical consequences:

1. Padding and the `DigestInfo` structure are **mandatory parts of the signature**; merely checking whether a hash substring appears inside the RSA output is insufficient.
2. A verifier must reject malformed padding, wrong lengths, or invalid DER structures; lenient verification has historically enabled RSA signature forgery vulnerabilities in practice.
3. With the same private key, signing input, and hash algorithm, RSASSA-PKCS1-v1_5 is **deterministic**: the generated signature is identical. This is not proof that a JWT cannot be replayed.
4. If the key size is too small to accommodate the required encoding, signing is invalid. Therefore, you must use RSA keys meeting the requirements of the standard and system policy.

**Implementation rule:** use a vetted cryptographic/JOSE library to invoke `RSASSA-PKCS1-v1_5` directly with the appropriate hash function. Do not construct `DigestInfo`, padding, or modular exponentiation manually in JWT authentication code.

## 3. How Do RS256, RS384, and RS512 Differ?

According to **JSON Web Algorithms (JWA, RFC 7518)**, the following three `alg` values all use **RSASSA-PKCS1-v1_5**; they differ by their SHA-2 hash function:

| JWS `alg` | Signature Scheme | Hash Function | Digest Length |
| --- | --- | --- | --- |
| `RS256` | RSASSA-PKCS1-v1_5 | SHA-256 | 256 bits = 32 bytes |
| `RS384` | RSASSA-PKCS1-v1_5 | SHA-384 | 384 bits = 48 bytes |
| `RS512` | RSASSA-PKCS1-v1_5 | SHA-512 | 512 bits = 64 bytes |

**Each of these algorithms requires an RSA key with a modulus of at least 2,048 bits per RFC 7518, Section 3.3.** That is the JWA minimum, not necessarily the right choice for every protection lifetime or organizational policy. Systems may mandate 3,072-bit or larger keys depending on requirements and current cryptographic guidance.

### 3.1. Signature Length Does Not Equal SHA Length

A common confusion is thinking the `256`, `384`, and `512` suffixes **determine the RSA signature size**. With RSASSA-PKCS1-v1_5, the signature length equals **the RSA modulus length in bytes**, regardless of which hash function in the RS family is used with that same key pair.

| RSA Modulus Size | Binary Signature | Unpadded Base64URL Signature Segment |
| --- | --- | --- |
| 2,048 bits | 256 bytes | 342 characters |
| 3,072 bits | 384 bytes | 512 characters |
| 4,096 bits | 512 bytes | 683 characters |

These sizes assume the modulus has the exact bit length shown in the table. When using **the same 2,048-bit RSA key**, RS256, RS384, and RS512 all produce a **256-byte** signature, even though SHA-256, SHA-384, and SHA-512 have different digest lengths.

Changing `RS256` to `RS512` **does not automatically increase the RSA key size**, does not resolve the risk of a compromised private key, and does not replace claims validation. Algorithm selection must be grounded in cryptographic policy, compatibility, and the overall threat model.

### 3.2. Distinguishing the RS and PS Families

JWS also defines the `PS256`, `PS384`, and `PS512` family, which uses **RSASSA-PSS**. Both RS and PS are RSA signatures, but **their padding mechanisms differ**, so an RS256 signature cannot be verified as PS256 and vice versa. PSS incorporates randomness during signing, whereas PKCS#1 v1.5 produces deterministic signatures for the same message.

The algorithm name in the JWT header must match **the exact** scheme configured on the verifier. "RSA with SHA-256" is underspecified unless you know whether the system uses PKCS#1 v1.5 or PSS.

## 4. How Is an RS Signature Attached to a JWT?

### 4.1. JWS Compact Serialization

A signed JWT in JWS Compact format typically consists of three segments:

~~~text
BASE64URL(UTF8(protectedHeaderJSON))
.
BASE64URL(UTF8(payloadJSON))
.
BASE64URL(signatureBytes)
~~~

Example header **before encoding**:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-key-2026-q4"
}
~~~

Example payload **before encoding**:

~~~json
{
  "iss": "https://issuer.example",
  "sub": "user-123",
  "aud": "inventory-api",
  "iat": 1893452400,
  "exp": 1893456000
}
~~~

These values are for illustration only. `iat` and `exp` are **NumericDate**, representing seconds since the Unix epoch, not milliseconds. `typ` indicates the expected token type, while `kid` is a key identifier; neither replaces signature verification or JWT policy enforcement.

**Base64URL** merely encodes data into a URL-safe character string and **provides no confidentiality**. In JWS Compact, `-` and `_` replace `+` and `/` from standard Base64; trailing `=` padding is omitted from each segment.

### 4.2. Which Exact Data Is Signed?

For standard JWTs using JWS Compact, the signing input is formed from **the first two encoded segments**, including the dot between them:

~~~text
header64 = BASE64URL(UTF8(protectedHeaderJSON))
payload64 = BASE64URL(UTF8(payloadJSON))

signingInput = ASCII(header64 + "." + payload64)

signatureBytes = RSASSA_PKCS1_V1_5_SIGN(
    privateKey,
    signingInput,
    SHA-256
)

jwt = header64 + "." + payload64 + "." + BASE64URL(signatureBytes)
~~~

When choosing `RS384` or `RS512`, use SHA-384 or SHA-512 respectively in the signature scheme. **Do not sign only the payload JSON**, do not manually hash and treat the digest as a signature, and do not pass Base64URL-decoded bytes into the verification function when the standard requires the signing input string.

~~~mermaid
flowchart TD
    H[Protected header JSON] --> HE[UTF-8 and Base64URL]
    P[Payload JSON] --> PE[UTF-8 and Base64URL]
    HE --> I[header64.payload64]
    PE --> I
    I --> S[RSASSA-PKCS1-v1_5 with SHA-2]
    PR[Issuer private key] --> S
    S --> B[Base64URL of signature]
    I --> T[Three-segment JWT]
    B --> T
    T --> V[Verifier with trusted public key]
~~~

**Note on JSON representation:** changing field order, whitespace, or escaping can alter the signed bytes even if the JSON data carries the same meaning. Consequently, the verifier must take the **verbatim two Base64URL segments from the received token** and join them with a dot for verification, rather than parsing and re-serializing JSON to reconstruct the token.

### 4.3. Why Tampering with the Payload Invalidates the Signature

Suppose a validly signed JWT contains `"sub": "user-123"`. An observer can decode the payload, edit it to `"sub": "admin"`, and regenerate the Base64URL segment. However, the signing input has changed. Without the corresponding private key, that person cannot produce a valid new RS256 signature; a verifier using a trusted public key will reject the modified token.

Unlike HMAC (`HS256`, `HS384`, `HS512`), **a service holding an RSA public key only has verification capability**; it does not inherently possess the capability to sign new tokens. This is why the RS family is well suited when a single issuer serves many independent verification systems.

## 5. Designing Issuance and Verification Architecture

### 5.1. Boundary Between the Issuer and JWT-Consuming Services

Consider a system comprising an **Identity Provider** and two APIs: Inventory API and Billing API.

1. The Identity Provider generates and protects an RSA key pair.
2. The Identity Provider uses the **private key** to issue JWTs with `alg: RS256`.
3. Inventory API and Billing API obtain the **public key** from a trustedly configured source, such as the issuer's JWKS.
4. Each API verifies the signature and checks its own **audience**: a token meant for Inventory API must not be accepted at Billing API merely because the signature is valid.

~~~mermaid
flowchart LR
    Issuer[Issuer / Identity Provider]
    Secret[(RSA private key)]
    Public[(Trusted RSA public key)]
    Api1[Inventory API]
    Api2[Billing API]
    Client[Client]

    Secret -->|Sign JWT| Issuer
    Issuer -->|Issue token| Client
    Client -->|Bearer JWT| Api1
    Client -->|Bearer JWT| Api2
    Public -->|Verify signature| Api1
    Public -->|Verify signature| Api2
~~~

Whether an API accepts a JWT also depends on token type, issuer, expiration, permission scopes, and access policy. **Signature verification only proves the cryptographic part**: the token matches a signing key in the trusted set.

### 5.2. Issuing Tokens with the Private Key

Recommended issuance workflow:

1. Select the JWS algorithm based on **issuer-side configuration**, for instance fixed `RS256`.
2. Choose a valid RSA key pair: sufficient modulus size; private key securely governed and stored.
3. Build the protected header with the configured `alg` and the `kid` corresponding to the active signing key.
4. Construct appropriate claims such as `iss`, `sub`, `aud`, `iat`, `exp`, and permissions; avoid placing unnecessary secrets in the token.
5. Build the signing input from the two Base64URL segments as in Section 4; sign with **RSASSA-PKCS1-v1_5 + the matching SHA-2 function**.
6. Return the assembled three-segment JWT over a protected transport channel, typically HTTPS.

**Illustrative pseudocode**:

~~~text
function issueJwt(claims, signerConfig):
    require signerConfig.algorithm in {RS256, RS384, RS512}
    require signerConfig.rsaKeyBits >= 2048

    header = {
        "alg": signerConfig.algorithm,
        "typ": "JWT",
        "kid": signerConfig.keyId
    }

    header64 = BASE64URL(UTF8(JSON_SERIALIZE(header)))
    payload64 = BASE64URL(UTF8(JSON_SERIALIZE(claims)))
    signingInput = ASCII(header64 + "." + payload64)

    rawSignature = RSASSA_PKCS1_V1_5_SIGN(
        signerConfig.privateKey,
        signingInput,
        hashFor(signerConfig.algorithm)
    )

    return header64 + "." + payload64 + "." + BASE64URL(rawSignature)
~~~

This pseudocode emphasizes the order of processing and does not replace a vetted JOSE/JWT library.

### 5.3. Verifying Tokens with the Public Key

A rigorous verification workflow should:

1. Enforce size limits and three-part token formatting; reject invalid Base64URL or JSON, or headers containing unrecognized critical (`crit`) parameters.
2. Parse the header but treat it as **unauthenticated data** until the signature is verified. Match `alg` against the list of **permitted algorithms from verifier-side configuration**.
3. Select a trusted public key for the expected issuer, token type, and algorithm. `kid` only assists key lookup within the managed set; never use it as an arbitrary file path or URL.
4. Verify the signature using **the exact RSASSA-PKCS1-v1_5 scheme and hash function**. Validate signature length and verification correctness via a standard cryptographic library.
5. **After the signature passes**, validate `iss`, `aud`, `exp`, `nbf`, token type, lifetime limits, `sub`, scopes/roles, and context-specific authorization policies.
6. Grant access only if all required conditions pass.

~~~text
function verifyJwt(token, verificationPolicy, trustedKeySet):
    (header64, payload64, signature64) = parseThreeSegmentsStrictly(token)
    header = parseProtectedHeader(BASE64URL_DECODE(header64))

    require header.alg in verificationPolicy.allowedAlgorithms
    require header.alg in {RS256, RS384, RS512}
    require no unsupported critical header parameters

    publicKey = resolveTrustedPublicKey(
        trustedKeySet,
        verificationPolicy.expectedIssuer,
        header.kid,
        header.alg
    )

    require publicKey exists
    require publicKey.type == RSA
    require publicKey.modulusBits >= 2048
    require publicKey is authorized for this algorithm and issuer

    signingInput = ASCII(header64 + "." + payload64)
    signatureBytes = BASE64URL_DECODE(signature64)

    require RSASSA_PKCS1_V1_5_VERIFY(
        publicKey,
        signingInput,
        signatureBytes,
        hashFor(header.alg)
    )

    claims = parseAndValidateJson(BASE64URL_DECODE(payload64))
    require claims.iss == verificationPolicy.expectedIssuer
    require claims.aud contains verificationPolicy.expectedAudience
    require claims.exp is valid and now < claims.exp
    require claims.nbf absent or now >= claims.nbf
    require token type, subject, scope and other policy checks pass

    return claims
~~~

The pseudocode assumes a **JWT access token** case where `exp` is mandatory. The JWT standard does not force every JWT type to contain all claims; which claims are required is a **policy decision of the recipient**. Real systems must properly handle `aud` as either a string or array, NumericDate in UTC seconds, small clock skew if permitted, duplicate claims, and differing token types.

Reading certain *unauthenticated* header or issuer fields to identify **candidate keys within a trusted set** can be necessary, but those fields must never be granted authority to pick an arbitrary key provider or make authorization decisions before the signature is verified.

## 6. RSA Key Management and JWKS

### 6.1. Protecting the Private Key

The private key is the issuer's most sensitive asset:

- Generate keys with a trusted library/CSPRNG and RSA key generator; use at least a 2,048-bit modulus per JWA and satisfy the organization's long-term policy.
- Store private keys in a **KMS, HSM, or secret manager** if architecture allows; minimize the number of processes and people permitted to read or use the key.
- Never place private keys in source code, Git repositories, public build artifacts, logs, JWT payloads, or configurations distributed to verifiers.
- Segregate keys by environment, issuer, usage purpose, or tenant as needed. Never reuse the same private key across all systems without a clear design rationale.
- Control signing permissions, monitor key management operations, and maintain a revocation/rotation procedure in case of suspected compromise.

Private keys can appear in different packaging formats, such as **PKCS#8** (often PEM `BEGIN PRIVATE KEY`) or **PKCS#1 RSA private key** structure (often PEM `BEGIN RSA PRIVATE KEY`). Public keys are commonly exchanged using **SubjectPublicKeyInfo** (PEM `BEGIN PUBLIC KEY`) or JWK. These representation formats differ from the **RSASSA-PKCS1-v1_5 signature scheme**; you should not infer the JWS algorithm merely from a PEM label.

### 6.2. Sharing Public Keys with JSON Web Key

**JSON Web Key (JWK)** is a JSON format describing cryptographic keys. A public JWK for RSA typically contains these properties:

| JWK Field | Meaning |
| --- | --- |
| `kty` = `RSA` | Key type is RSA |
| `n` | RSA modulus, Base64URLUInt-encoded |
| `e` | RSA public exponent, Base64URLUInt-encoded |
| `kid` | Key identifier to support selection and rotation |
| `alg` | Intended algorithm metadata, if provided |
| `use` = `sig` | Intended use: signing/verifying, if provided |

Illustrative example, **not a real key and cannot be used for verification**:

~~~json
{
  "kty": "RSA",
  "kid": "signing-key-2026-q4",
  "use": "sig",
  "alg": "RS256",
  "n": "<base64url-modulus>",
  "e": "AQAB"
}
~~~

`e = AQAB` is the Base64URLUInt representation of the common public exponent 65537. The `n` field in the example is only a placeholder. **A public JWK must never contain private key parameters** such as `d`, `p`, `q`, `dp`, `dq`, or `qi`.

**JWKS (JSON Web Key Set)** is a set of JWKs, typically published by the issuer over a known, trustedly configured HTTPS endpoint. Making a public key public **does not automatically make it trusted**: the verifier must know the key set comes from the right issuer and was not substituted with a source specified by the token sender.

### 6.3. `kid`, Key Sources, and Preventing Key Substitution

`kid` resides in the protected header and is **untrusted upon initial parsing**. The verifier may use it as a lookup index within a trusted key set, while also binding the key to the issuer, algorithm, token type, and intended use.

Key-referencing header fields such as `jku` or `x5u` must not cause the system to fetch arbitrary URLs supplied by the token: doing so can allow use of an attacker-controlled key or lead to **SSRF**. If a design uses remote sources, use only approved/configured endpoints, enforce TLS verification, and control redirects, caching, and network access policies.

A `kid` value does not need to be globally unique across the Internet. Two issuers might both use `kid: current`; therefore you must establish the **issuer's trust namespace** before looking up a key. Never match `kid` across systems and assume any key sharing the same name is valid.

### 6.4. RSA Key Rotation Procedure

Suppose an issuer has an old key `key-2026-q3` and is preparing to switch to `key-2026-q4`:

1. Generate a new key pair, verify cryptographic requirements, and deploy the **new public key** to trusted verifiers (via JWKS or configuration distribution).
2. During the transition period, verifiers accept signatures from **both the old and new keys** per policy; the issuer switches to **signing new tokens with the new private key**, attaching the new `kid`.
3. Wait for valid tokens signed with the old key to expire, adding margin for sync delays or allowed clock skew; then remove the old public key from verifiers.
4. Revoke usage permissions and destroy or archive the old private key according to policy.

This is a **planned rotation**. When a private key is compromised or suspected of compromise, you cannot wait for old tokens to expire: you must **cease trusting the compromised key**, assess blast radius, and handle token/session revocation under incident response procedures. Removing the old public key from verifiers causes signatures made with the corresponding key to no longer be accepted, even for tokens not yet expired.

## 7. Common Risks and Implementation Mistakes

| Risk / Mistake | Consequence | Prevention |
| --- | --- | --- |
| Trusting `alg` from the header without an allowlist | May accept `none`, weak algorithms, or a policy-disallowed algorithm family | Pin allowed algorithms per issuer/application and key |
| Mixing RSA with HMAC without checking key type | **Algorithm confusion**: flawed implementations may interpret a public key as an HMAC secret | Do not share key handling across algorithm families; verify `alg`, key type, and usage bindings |
| Confusing `RS256` with `PS256` | Both sides use different padding schemes causing verification failure, or flawed custom checks | Explicitly configure the JWS `alg` name and exact cryptographic scheme |
| Lenient PKCS#1 v1.5 verification | Malformed padding or `DigestInfo` might be accepted | Use a library enforcing standard checks and rejecting invalid encodings |
| RSA key too short or insecurely generated | Cryptographic weakness or JWA compliance violation | Use at least 2,048 bits, preferring sizes per current security guidance |
| Fetching public key from a URL declared by the token | Allows attacker-chosen keys or causes SSRF | Only accept trustedly configured endpoints and key sets |
| Using `kid` directly as a file path or SQL query input | Can cause data disclosure, injection, path traversal, or wrong key selection | Look up `kid` in a valid key identifier set bound to the issuer |
| Parsing and re-serializing JSON before checking signature | Signing input differs from original bytes, causing valid tokens to be rejected | Use the verbatim two Base64URL segments from the token |
| Verifying only the signature, ignoring `aud`/`iss`/`exp` | Expired tokens or tokens issued for other services are still accepted | Validate claims, token type, and authorization after signature verification |
| Assuming a signed JWT has confidential contents | JWS header/payload can still be read | Avoid putting secrets in payload; use encryption when required |
| Assuming RSA eliminates replay | Stolen bearer tokens can still be replayed | TLS, reasonable lifetimes, specific audiences, revocation, and token binding as needed |

**Illustrative algorithm confusion case:** a system intends to verify `RS256` with a public key, yet also permits `HS256` and passes the exact same public key bytes into the HMAC function as the secret. An attacker who knows the public key can compute an `HS256` MAC and submit a self-signed token. A buggy verifier risks accepting that token. Prevention means **never choosing the verification mechanism based solely on the token's declared `alg`**; algorithm, key type, and key source must be bound by trust policy.

**Illustrative wrong-audience case:** an issuer emits a JWT with `aud: inventory-api` and a valid RS256 signature. Billing API must still reject the token if its policy requires `aud: billing-api`. RSA only proves the signature, not access rights.

## 8. How to Diagnose Invalid RS Signatures

When an issued JWT fails signature verification at the verifier, check the following areas in order:

1. **Algorithm:** is the header `RS256`, `RS384`, or `RS512`? Is the verifier using the right SHA-2 hash and **PKCS#1 v1.5**, rather than RSA-PSS?
2. **Matching key pair:** does the public key genuinely match the private key used to sign? Does `kid` point to the right key version? Has the key set synced during rotation?
3. **Format and signed bytes:** is the signing input the exact `header64.payload64` received? Was Base64 padding added, JSON canonicalized, encoding altered, or signing performed over a decoded payload?
4. **Signature format:** the signature in a JWT is Base64URL of **the RSA signature byte sequence equal in length to the modulus**; it is not an ASN.1 DER structure containing a pair of integers like some other signature families.
5. **Verification bindings:** are the algorithm, issuer, key purpose, and key status permitted? Cryptographic verification may succeed while the token still fails `aud`, `exp`, `nbf`, or other policy checks.

**Do not** fix failures by bypassing signature verification, accepting any `alg`, automatically fetching keys from headers, or disabling expiration checks. Clearly distinguish **cryptographic** failures from **token policy** failures.

## 9. Choosing RS256, RS384, or RS512 in Practical Scenarios

**Scenario 1 — One issuer issues tokens for many independent APIs.** The RS family fits when the issuer must keep the private key secret and APIs only need the public key to verify. `RS256` is a common choice when it meets security policy and interoperability requirements.

**Scenario 2 — Policy mandates SHA-384 or SHA-512.** `RS384` or `RS512` provides the corresponding hash function, but verify that all components support the exact algorithm and key-pair requirements. Do not rely on a larger numeric suffix to neglect key governance.

**Scenario 3 — Compact tokens are needed.** With a 2,048-bit RSA key, the signature alone is roughly 342 Base64URL characters. All three RS algorithms produce the same signature size for the same key; changing RS512 down to RS256 **does not shorten the signature** if the modulus size remains unchanged. Evaluate transport constraints or token design, and consider another signature family when appropriate.

**Scenario 4 — RSA-PSS is desired.** You must explicitly select the **PS** family, since RS and PS use different signature encoding schemes. Migrating algorithms requires coordinating the issuer, verifiers, key policy, integration docs, and compatibility testing.

**Scenario 5 — Claims inside the JWT must be hidden.** RS256/384/512 only provide integrity and signature-based source authenticity; minimize data in the token or use encryption such as JWE when payload confidentiality is required.

## 10. Misconceptions to Avoid

**"RS512 produces a signature twice as long as RS256."** False when using the same RSA key pair. The number in the RS name indicates the hash function. Signature length depends on the RSA modulus size.

**"Having the public key allows creating valid new JWTs."** False in a secure RSA signature model. The public key is for verification; only the corresponding private key signs.

**"If the public key was downloaded over HTTPS, it must be the right key."** Not sufficient. You must establish trust in the right issuer, right endpoint/key set, and matching policy; HTTPS only protects the transport connection to the chosen endpoint.

**"An RSA-signed JWT has encrypted contents."** False. JWS contains a Base64URL-decodable payload. The signature ensures unauthorized modifications are detected, not that contents are concealed.

**"A valid signature means the token must be granted access."** False. The verifier must validate timestamps, issuer, audience, token type, permissions, and all required business conditions.

**"PKCS#1 v1.5 is always the same whether used for signing or encryption."** False. RSASSA-PKCS1-v1_5 for signatures differs from RSAES-PKCS1-v1_5 for encryption. Distinguish the schemes accurately.

## 11. Self-Check Questions

1. Why is an architecture with many independent APIs often better served when the issuer uses RSA rather than sharing an HMAC key?
2. At which step of the signature scheme do RS256, RS384, and RS512 differ? If using the same 2,048-bit RSA key, how many bytes long are their signatures?
3. Which bytes make up a JWS Compact signing input? Why should you not re-serialize the payload JSON before verification?
4. Why must the verifier bind the algorithm, key type, and issuer instead of blindly trusting `alg` or `kid` in the header?
5. Should a JWT with a valid RSA signature that is expired or has the wrong `aud` be accepted?
6. Distinguish `RS256` from `PS256` and explain why their signature verifiers must not be mixed.
7. During a key rotation, why does JWKS typically need to publish the old and new keys concurrently?
8. If an issuer's private key is compromised, is switching `RS256` to `RS512` sufficient to handle the incident? Why?

## 12. Standards and References

- [RFC 8017 — PKCS #1: RSA Cryptography Specifications Version 2.2](https://www.rfc-editor.org/rfc/rfc8017), especially the sections on **RSASSA-PKCS1-v1_5** and **EMSA-PKCS1-v1_5**.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS Compact format, protected header, and signing input.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518), especially **Section 3.3** specifying `RS256`, `RS384`, `RS512`, and minimum RSA key requirements.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), JWK/JWKS representation and key metadata.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), token structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), recommendations on algorithm verification, key management, cross-JWT confusion, and context validation.
