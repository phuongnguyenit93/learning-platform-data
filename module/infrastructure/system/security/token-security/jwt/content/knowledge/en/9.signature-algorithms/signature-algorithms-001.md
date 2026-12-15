# HMAC and the HS256, HS384, HS512 Algorithm Family

## 1. The Big Picture

In **Security - JSON Web Token (JWT)** systems, a JWT is commonly transmitted in **JWS Compact Serialization** format: two information-bearing segments protected by a signature in the third segment. The `HS256`, `HS384`, and `HS512` algorithm family uses **HMAC** (Hash-based Message Authentication Code) to create and verify this signature with **the same secret key**.

The three primary goals of an HMAC signature are:

- **Integrity:** detecting modifications to the signed header and payload.
- **Key-based authenticity:** the verifier knows that a valid signature was created by a party possessing the shared secret key.
- **Content binding:** the signature is bound to the exact sequence of bytes signed; changing even a single byte changes the expected signature.

An HMAC signature **does not encrypt the JWT**. The header and payload of a typical JWS are only encoded for representation using Base64URL, so any recipient or observer who has the token can decode and read its contents. The signature also **does not automatically verify** expiration, issuer, audience, or access permissions: the application must validate those conditions after verifying the signature.

**Lesson scope:** HMAC principles, how the HS algorithm family operates in JWS/JWT, algorithm comparison and selection, token issuance and verification workflows, as well as key management and security risks. This knowledge applies to JWTs in general, independent of programming language or framework.

## 2. What Is HMAC?

### 2.1. How a MAC Differs from a Plain Hash Function

A hash function such as SHA-256 takes data and returns a hash value; anyone who has the data can recompute that value. If you simply append `SHA256(payload)` to the end of a token, an attacker can modify the payload and recompute the hash without needing to know any secret.

HMAC introduces a **secret key `K`** into the computation. Knowing a message and a valid HMAC tag is not sufficient to generate an HMAC tag for another message without knowing a sufficiently strong key. In the JWT model using HS256/HS384/HS512, the *signer* and the *verifier* must share the same key.

Given a hash function `H`, the standard definition of HMAC is:

```text
HMAC(K, m) = H((K' XOR opad) || H((K' XOR ipad) || m))

K       : secret key
m       : message to be authenticated
K'      : key normalized to the block size of H
ipad    : inner padding constant
opad    : outer padding constant
||      : byte string concatenation
XOR     : bitwise XOR on each byte
```

If the key is longer than the hash function's block size, the algorithm hashes the key first; the key is then padded to match the block size. Two hashing passes with `ipad` and `opad` are an essential part of the HMAC construction. Therefore, **HMAC-SHA256 is not equivalent to** `SHA256(secret || message)` or `SHA256(message || secret)`; you should never substitute it with manual concatenation and hashing.

Standard cryptographic libraries already provide HMAC functions. You should use a vetted implementation that accepts a **key byte array**, a **message byte array**, and the desired hash algorithm as inputs.

### 2.2. Symmetry and Trust Boundaries

The core difference between HMAC and asymmetric digital signatures is that an HMAC verifier **also has the capability to create new signatures**, because it holds the same secret key. For example, if service A issues JWTs using HS256 and service B verifies them using the same key, B also has everything needed to forge tokens that A or other services will accept if the remaining conditions match.

This fits systems where all parties holding the key belong to **the same trust boundary**. If multiple independent partners or systems only need verification capability, consider asymmetric algorithms such as `RS256`, `ES256`, or `EdDSA`: the issuer holds the private key, while verifiers receive only the public key.

## 3. How Do HS256, HS384, and HS512 Differ?

The name `HS` stands for **HMAC using SHA-2**. The numeric part indicates the underlying hash algorithm, not the token length or the length of a password string.

| JWS Algorithm | MAC Computation | HMAC Output Length | Minimum Secret Key per JWA (RFC 7518) | Base64URL Signature Length, without `=` |
| --- | --- | --- | --- | --- |
| `HS256` | HMAC with SHA-256 | 256 bits = 32 bytes | 256 bits = 32 bytes | 43 characters |
| `HS384` | HMAC with SHA-384 | 384 bits = 48 bytes | 384 bits = 48 bytes | 64 characters |
| `HS512` | HMAC with SHA-512 | 512 bits = 64 bytes | 512 bits = 64 bytes | 86 characters |

RFC 7518, Section 3.2, requires the HMAC key to be **at least as large as the corresponding hash output length**. This is the **byte length of the key after decoding/loading into memory**, not the length of a Base64 string, hex string, or character count in a configuration variable. A sufficiently strong random key may be longer than the minimum.

For instance, **32 random bytes** is an appropriate key size for HS256; those same 32 bytes **do not meet** the 64-byte minimum for HS512, even though an HMAC library can still compute it. If you store 32 bytes as unpadded Base64URL, the string representation will be around 43 characters, yet the actual key is still only 32 bytes.

Several practical consequences follow:

- `HS256` is commonly used when a shorter signature, broad compatibility, and security policy alignment are desired.
- `HS384` or `HS512` produces a longer MAC tag; the signature segment size in the JWT increases accordingly.
- Switching from `HS256` to `HS512` **does not fix** weak keys, leaked keys, improper claims validation, or a verifier configured to accept unintended algorithms.
- Choose an algorithm based on policy requirements, interoperability among parties, token size, key governance, and the trust model; do not assume a larger number automatically makes the entire system more secure.

## 4. How Is HMAC Applied to JWT?

### 4.1. The Three Components of JWS Compact

A signed JWT in JWS Compact format typically has the structure:

```text
<base64url(protected-header)>.<base64url(payload)>.<base64url(signature)>
```

Example of a **header before Base64URL encoding**:

```json
{
  "alg": "HS256",
  "typ": "JWT"
}
```

Example of a **payload before Base64URL encoding**:

```json
{
  "iss": "https://identity.example",
  "sub": "user-123",
  "aud": "orders-api",
  "iat": 1893452400,
  "exp": 1893456000
}
```

This is illustrative data, not a complete token. According to JWT, `iat` and `exp` here are **NumericDate**: the number of seconds from the Unix epoch in UTC. `typ` helps applications distinguish object types, but by itself does not replace token verification policy.

To construct a JWS using HS256, first build the first two segments:

```text
encodedHeader  = BASE64URL(UTF8(headerJSON))
encodedPayload = BASE64URL(UTF8(payloadJSON))
signingInput   = ASCII(encodedHeader + "." + encodedPayload)

signatureBytes = HMAC_SHA256(secretKeyBytes, signingInput)
encodedSig     = BASE64URL(signatureBytes)

jwt = encodedHeader + "." + encodedPayload + "." + encodedSig
```

Replace `HMAC_SHA256` with `HMAC_SHA384` or `HMAC_SHA512` when the system configuration allows `HS384` or `HS512` and the key meets that algorithm's requirements.

**Base64URL** uses `-` and `_` instead of standard Base64's `+` and `/`; JWS Compact strings omit trailing `=` padding. Base64URL itself is a **representation encoding, not security encryption**.

### 4.2. Which Exact Bytes Are Signed?

In standard JWS Compact used for JWTs, the signature is computed over **the two Base64URL-encoded segments and the dot between them**, rather than over the parsed JSON objects.

```mermaid
flowchart TD
    A[Protected header JSON] --> B[UTF-8 then Base64URL]
    C[Payload JSON] --> D[UTF-8 then Base64URL]
    B --> E[Concatenate header64.payload64]
    D --> E
    K[Random secret key] --> F[HMAC per HS256 / HS384 / HS512]
    E --> F
    F --> G[Base64URL of signature]
    E --> H[3-segment JWT]
    G --> H
```

Field length, field order, whitespace, and escaping in JSON can vary across serializers even when the JSON meaning is equivalent. When **verifying** a JWT, you must take the **verbatim first two segments from the received token** to construct `signingInput`, instead of parsing the JSON and re-serializing it; otherwise, a valid signature could be compared against a different byte sequence.

### 4.3. Example of Payload Tampering

Suppose an original token contains the claim `"sub": "user-123"`. Someone modifies the payload to `"sub": "admin"` and re-encodes it with Base64URL. When the recipient recomputes the HMAC from the new `encodedHeader + "." + encodedPayload` using the real key, the result will differ from the old signature, so the token is rejected.

However, if an attacker **knows the secret key**, they can generate a new signature for the forged payload. Therefore, the security of the entire HS family depends directly on generating, storing, and restricting access to the key.

## 5. Secure Signing and Verification Workflow

### 5.1. When Issuing a JWT

1. Choose the **algorithm from issuer-side configuration**, such as fixing `HS256`; never let untrusted data dictate the algorithm.
2. Obtain a random secret key with sufficient entropy and length for the algorithm. Configure `kid` (key ID) if the system supports rotating multiple keys.
3. Build the protected header and claims, including issuer, audience, expiration, and details required for the usage context.
4. Encode the header and payload into exact Base64URL byte strings and join them into the signing input.
5. Use HMAC with the selected algorithm to produce the signature, Base64URL-encode the signature, and assemble the three-part token.

### 5.2. When Verifying a JWT

1. Enforce token size limits; validate JWS Compact structure, segment count, Base64URL characters, and decodability. Reject unsupported structures or header extensions.
2. Read the protected header to obtain metadata needed for verification, but treat the header as **unauthenticated data** until the signature is valid. Match `alg` against an **allowlist of permitted algorithms from configuration**; do not blindly accept whatever `alg` the token declares.
3. Select the proper key from a **configured or trustedly managed key set**, matching the issuer/intended audience. If `kid` is present, use it strictly as a lookup identifier within the valid key set; never turn `kid` into a file path, query string, or arbitrary key-loading URL.
4. Reconstruct the signing input from the **two intact encoded strings** at the beginning of the token; compute the HMAC with the chosen key and algorithm.
5. Decode the received signature, check its length, and compare it in **constant time** against the freshly computed MAC. Reject if they differ.
6. Only after signature verification succeeds should claims be used for security decisions: validate `iss`, `aud`, `exp`, `nbf` (if present), format and semantics of `sub`, `iat`, permissions, and application-specific constraints.

The following pseudocode illustrates verification with **a fixed algorithm** from configuration:

```text
function verifySignedJwt(token, expectedAlgorithm, trustedKey, policy):
    require expectedAlgorithm in {HS256, HS384, HS512}
    require trustedKey is valid for expectedAlgorithm

    (header64, payload64, signature64) = parseThreeSegmentsStrictly(token)
    header = parseProtectedHeader(BASE64URL_DECODE(header64))

    require header.alg == expectedAlgorithm
    require no unsupported critical header parameters

    inputBytes = ASCII(header64 + "." + payload64)
    receivedMac = BASE64URL_DECODE(signature64)
    expectedMac = HMAC(hashFor(expectedAlgorithm), trustedKey, inputBytes)

    require length(receivedMac) == length(expectedMac)
    require constantTimeEqual(receivedMac, expectedMac)

    claims = parseAndValidateJson(BASE64URL_DECODE(payload64))
    require claims.iss == policy.expectedIssuer
    require policy.expectedAudience is present in claims.aud
    require now < claims.exp                  # if the token must have exp
    require claims.nbf absent or now >= claims.nbf
    require all remaining context-specific policy checks pass

    return claims
```

This is **pseudocode illustrating the order of checks**, not a function to drop directly into production. A real system must enforce UTC time rules, small clock skew if permitted by policy, strict JSON parsing (such as handling duplicate keys), expected token type, lifetime limits, and proper error handling. A trusted JOSE/JWT library helps avoid implementing many of these sensitive details manually.

### 5.3. Two Verification Layers Must Be Independent

| Verification Layer | Question Answered | Rejection Examples |
| --- | --- | --- |
| **Cryptographic** | Was the token validly signed with the expected algorithm and a trusted key? | Tampered payload, invalid MAC, `alg` not in allowlist |
| **Semantic/Policy** | Is this valid token permitted for this application at this time? | Expired `exp`, wrong `aud`, wrong `iss`, before `nbf`, insufficient permissions |

A JWT with a valid signature can still be an **unauthorized token**: for example, an access token intended for another API, an expired token, or a token revoked by policy. A valid signature does not replace authorization.

## 6. Secret Key Management for the HS Family

### 6.1. Generating Sufficiently Strong Keys

HMAC keys must be generated using a **Cryptographically Secure Pseudorandom Number Generator (CSPRNG)**. Minimum lengths by algorithm are listed in the table in Section 3; actual entropy matters just as much as length.

Never directly use values like `my-secret`, project names, memorable passwords, default strings from examples, or keys copied across every environment. A 64-character repetitive string may look long yet still have low entropy. Passing a weak password through SHA-512 or Base64 does not turn it into a strong random secret either.

When storing keys in Base64 or hex format, you must **decode them back to their exact raw bytes** before passing them to HMAC. Avoid mismatches where one system uses the decoded bytes while another feeds the Base64 string itself as UTF-8, causing signature verification failures or flawed key governance.

### 6.2. Storage and Distribution

- Keep keys in a secret manager or appropriate secrets management mechanism; restrict permissions following the principle of least privilege.
- Never place keys in source code, Git history, screenshots, URLs, application logs, or JWT payloads.
- Use separate keys for development, testing, and production; further segregate by issuer, tenant, token type, or trust boundary when the model demands it.
- Transmit tokens over TLS and avoid logging full tokens; even though a JWT is signed, anyone who obtains a still-valid bearer token can replay it.
- Every service holding an HS key for verification also has signing capability. Only share the key with parties truly trusted with that capability.

### 6.3. Key Rotation with `kid`

A JWS header may include `kid`, for example:

```json
{
  "alg": "HS256",
  "typ": "JWT",
  "kid": "jwt-signing-2026-11"
}
```

`kid` is solely a **key identifier**, not the secret key itself. This value must be looked up within the configured key set, combined with issuer, algorithm, and intended usage if needed. An unauthenticated header must never cause the application to automatically fetch a key from a URL declared by the token.

Typical rotation procedure:

1. Prepare the new key and make **both the old key and the new key** known to verifiers during a transition window.
2. Switch the issuer to **signing with the new key** and assign the new `kid`; older tokens can still be verified with the old key until they expire.
3. Once all valid tokens signed with the old key have expired (plus any applicable clock skew margin), remove the old key from the verification list.

If **key compromise** is suspected, do not wait for the normal token lifecycle: invalidate the compromised key, revoke or block related tokens via appropriate mechanisms, and reissue access sessions. Removing the old key may cause unexpired tokens to be rejected, which is a required incident-response trade-off.

## 7. Implementation Pitfalls and Attack Patterns to Recognize

| Pitfall | Why It Is Dangerous or Causes Failures | Mitigation |
| --- | --- | --- |
| Using a guessable password as the secret | Anyone with a sample token can brute-force the key offline by computing HMAC and comparing against the signature | Generate random keys with sufficient entropy, store securely, and rotate when needed |
| Trusting `alg` self-declared by the token | Can lead to accepting `none`, confusing symmetric/asymmetric algorithms, or misusing keys | Bind allowed algorithms to verifier configuration and each key; reject all other values |
| Accepting both `HS256` and `RS256` without key-type checks | Flawed implementations may treat an RSA public key as an HMAC secret (algorithm confusion) | Strictly separate keys/algorithms; use a JOSE library configured with a strict allowlist |
| Parsing JSON and re-serializing before verification | Original signed byte sequence may change despite identical JSON semantics | Use the verbatim `header64.payload64` received as the signing input |
| Comparing signatures with regular string equality | Certain comparison routines may leak timing differences | Use a constant-time byte comparison function provided by the library |
| Verifying signature while skipping `exp`, `iss`, `aud` | A validly signed token can still be expired or meant for another target | Enforce full claims policy and context-aware authorization |
| Sharing an HS key across parties with different trust levels | A party meant only to verify can also forge valid JWTs | Segregate sharing boundaries or adopt asymmetric signatures |
| Trusting `kid`, `jku`, or header key references to access arbitrary resources | Unauthenticated headers can redirect key lookup/fetching to untrusted sources | Only look up within a configured key list and restrict key sources |
| Confusing Base64URL with encryption | Sensitive data in the payload can be read | Put only necessary information into claims; use JWE or separate encryption when confidentiality is required |

In addition, bearer-style JWTs carry **replay** risk: anyone who obtains a valid token can replay it until it expires or is blocked. HMAC does not solve this by itself. Use reasonable lifetimes, restrict audience and permission scope, manage revocation if required, and apply token binding to users/sessions according to your security model.

## 8. When Should You Choose HS256, HS384, or HS512?

**Scenario A — A single system issues and verifies tokens within the same trust boundary.** `HS256` with a random key of at least 32 bytes is often a pragmatic choice if policy permits; make sure checks for `alg`, `iss`, `aud`, `exp`, and permissions are in place.

**Scenario B — Organizational policy or integration contracts mandate SHA-384/SHA-512.** You may choose `HS384` or `HS512` if all components support it, the signature size is acceptable, and keys meet at least 48/64 bytes respectively. Upgrading the algorithm requires coordinating issuer config, verifier config, and proper key rotation.

**Scenario C — Multiple independent entities need to verify tokens without being allowed to issue them.** Do not distribute a shared HMAC key just so they can verify. Consider asymmetric JWS algorithms so verification keys can be published without exposing signing capability.

**Scenario D — Data inside the JWT needs to be hidden.** Switching from HS256 to HS512 does not make the payload confidential. Minimize sensitive data in tokens or use an encryption mechanism such as JWE when appropriate.

Questions to answer before locking in an algorithm include: who has signing authority, who has verification authority, whether a secret must be shared, what the lifetime/revocation requirements are, and what the key governance policy is. Overall security is determined by the entire processing pipeline.

## 9. Common Misconceptions

**"HS512 is always more secure than HS256."** Not necessarily. HS512 has a longer HMAC output and requires a longer key per JWA, but it cannot rescue a guessable key, a leaked secret, or a misconfigured verifier. Evaluate system requirements and the threat model rather than just looking at the numeric suffix.

**"Header and payload are signed, so nobody can read them."** False. JWS protects against undetected tampering; the payload can usually still be read via Base64URL decoding.

**"Only the issuer can sign because the token states the issuer's `iss`."** False. The `iss` field is just a claim inside the payload; anyone knowing the HMAC key can craft an `iss` claim and sign it. The verifier must validate both the signature and the trusted issuer.

**"Seeing a valid signature means access can be granted."** False. The token still needs checks for audience, timestamps, token type, scopes/roles, revocation status, and resource access policy.

**"A 64-character key can be used for HS512."** You cannot conclude that from character count alone. Check the **actual key byte length** and entropy; 64 Base64 characters represent roughly 48 bytes without padding, whereas HS512 requires at least 64 bytes of key material.

## 10. Knowledge Self-Check

1. Why does replacing `HMAC(secret, message)` with `SHA256(message)` eliminate source authenticity?
2. In JWS Compact, which exact portion is fed into HMAC, and why should you not re-serialize JSON when verifying?
3. If a system uses HS512 with only 32 bytes of random key material, what is the standard compliance issue?
4. Why is a service authorized to verify JWTs with HS256 also capable of issuing new JWTs?
5. Should a JWT with a valid signature whose `aud` points to another system be accepted? Why?
6. How does `kid` help during key rotation? Why must a URL or file path supplied by an unauthenticated header never be trusted?

## 11. Standards Reference

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104), structure and principles of HMAC.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS format and how to construct the signing input.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518), especially **Section 3.2** on `HS256`, `HS384`, `HS512`, and key sizes.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), JWT structure and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), recommendations to prevent algorithm confusion, weak keys, token type confusion, and verification flaws.
