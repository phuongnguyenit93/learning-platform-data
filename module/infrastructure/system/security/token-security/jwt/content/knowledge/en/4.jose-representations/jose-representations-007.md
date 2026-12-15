# Signed JWT, Encrypted JWT, and Unsecured JWT

## 1. Three JWT Representations by Protection Level

**JSON Web Token (JWT)** is a format for representing a set of claims (*JWT Claims Set*) in JSON. A JWT conveys assertions about a subject, issuer, recipient, or usage context. The mere fact that data has the shape of a JWT **does not itself guarantee integrity, authenticity, or confidentiality**. Those properties depend on how the JWT is protected.

In module **SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)**, this section focuses on JWT protection options under JOSE standards: signed/MACed JWS, encrypted JWE, and Unsecured JWT without cryptographic protection. This is general security-protocol knowledge, independent of any specific programming language or framework.

Per [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519), a JWT can be represented in three primary cases:

1. **Signed or MACed JWT (JWS):** claims are integrity-protected and can authenticate a party holding the appropriate key. The content usually remains readable.
2. **Encrypted JWT (JWE):** claims are encrypted so only a party able to recover the content encryption key can read them; authenticated encryption also protects ciphertext integrity.
3. **Unsecured JWT:** a JWT with no signature/MAC, using algorithm `alg: none`; the content has no JWT-level cryptographic protection.

| JWT Type | Mechanism | Token-Level Integrity | Claims Confidentiality | Compact Representation |
| --- | --- | --- | --- | --- |
| **Signed/MACed JWT** | JWS | Yes, if verification succeeds | No | 3 parts |
| **Encrypted JWT** | JWE | Ciphertext authenticated per JWE algorithm | Yes | 5 parts |
| **Unsecured JWT** | JWS with `alg: none` | No | No | 3 parts, empty signature |

In API practice, signed/MACed JWTs are commonly used when recipients need to verify claims; encrypted JWTs are used when contents must be kept confidential; Unsecured JWTs are generally unsuitable for authentication or authorization without an independent protection mechanism explicitly defined by the protocol.

## 2. Same Claims Set, Different Protection

Suppose an issuer constructs the claims:

```json
{
  "iss": "https://issuer.example",
  "sub": "account-42",
  "aud": "orders-api",
  "iat": 1795000000,
  "exp": 1795003600,
  "scope": "orders:read"
}
```

This is an illustrative example. The claims mean:

- `iss` (*issuer*): the party issuing the token.
- `sub` (*subject*): the subject the token refers to.
- `aud` (*audience*): the intended recipient.
- `iat` (*issued at*): time of issuance.
- `exp` (*expiration time*): time of expiration.
- `scope`: example of a protocol/application-defined claim; not a mandatory core registered JWT claim.

The exact same Claims Set can be:

- Placed as the payload of a JWS Compact token and signed/MACed.
- Used as the plaintext of a JWE Compact token and encrypted.
- Placed into a JWS with `alg: none`, producing no signature/MAC.

Claims do not change meaning just because the protection method changes. However, how far they can be trusted and how they are processed change substantially: claims may be used only after the recipient executes the exact protection mechanism required by the protocol.

## 3. Signed or MACed JWT: JWS

### 3.1. Structure

A signed/MACed JWT typically uses **JWS Compact Serialization**, consisting of three parts:

```text
BASE64URL(UTF8(Protected Header))
    .
BASE64URL(JWT Claims Set)
    .
BASE64URL(Signature-or-MAC)
```

Example header:

```json
{
  "alg": "PS256",
  "typ": "JWT",
  "kid": "issuer-signing-2026-01"
}
```

- `alg` indicates the JWS algorithm used to create/verify the signature or MAC.
- `typ` can identify the object type as JWT; this value is useful for distinguishing tokens by profile.
- `kid` hints at the key identifier used to locate the matching key in a trusted key source.

For example, `PS256` is an RSA-PSS signature with SHA-256. A JWS can also use a symmetric MAC such as `HS256`. Thus, the common phrase "signed JWT" often encompasses MAC-protected JWTs as well; cryptographically speaking, HMAC is a MAC rather than an asymmetric digital signature.

### 3.2. What Data Is Signed/MACed

For standard JWS Compact:

```text
headerSegment  = BASE64URL(UTF8(protectedHeaderJSON))
payloadSegment = BASE64URL(UTF8(claimsSetJSON))

signingInput = ASCII(headerSegment + "." + payloadSegment)

signatureOrMAC = SIGN_OR_MAC(alg, key, signingInput)

token = headerSegment + "." + payloadSegment
        + "." + BASE64URL(signatureOrMAC)
```

The signature/MAC protects the exact first two segments along with the dot between them. During verification, the recipient must use the original two segments from the token verbatim. Do not parse JSON and re-serialize it to construct the signing input, as property order, whitespace, or byte representation may differ.

### 3.3. Key Model and Trust Level

| Mechanism | Example Algorithm | Creation Key | Verification Key | Implication |
| --- | --- | --- | --- | --- |
| Symmetric MAC | `HS256` | Shared secret key | Same secret key | Both creator and verifier can produce MACs |
| Asymmetric signature | `PS256`, `ES256` | Issuer's private key | Corresponding public key | Recipient can verify without holding the private signing key |

With asymmetric signatures, public keys can be distributed via JWK/JWKS from a configured trusted source. With MACs, any party holding the shared key can create valid tokens, so a MAC alone cannot distinguish which party within the shared-key group created the token.

### 3.4. JWS Does Not Conceal Claims

The header and payload of JWS Compact are only base64url-encoded. Anyone holding the token can decode these two parts and read the claims without a secret key.

Therefore:

- Do not place passwords, secret keys, or confidential data into a JWS payload.
- Do not treat base64url as encryption.
- If only integrity and authenticity protection are needed, JWS may be appropriate.
- If claims must be kept confidential, JWE or an appropriate encryption mechanism is needed.

**A valid signature does not mean the claims are valid for business logic.** The recipient must still validate issuer, audience, timestamps, token type, and required permissions.

## 4. Encrypted JWT: JWE

### 4.1. Five-Part Structure

An encrypted JWT typically uses **JWE Compact Serialization**, which has five segments:

```text
BASE64URL(Protected Header)
    .
BASE64URL(Encrypted Key)
    .
BASE64URL(IV)
    .
BASE64URL(Ciphertext)
    .
BASE64URL(Authentication Tag)
```

Example Protected Header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "recipient-encryption-2026-01"
}
```

Important fields:

- `alg`: algorithm for managing/establishing the Content Encryption Key (CEK), e.g., `RSA-OAEP-256`.
- `enc`: algorithm for encrypting content using the CEK, e.g., `A256GCM`.
- `cty`: inner content type. `cty: JWT` is commonly used when the JWE contains a nested JWT.
- `kid`: hint for the recipient key used to decrypt or recover the CEK.

The five parts of JWE Compact:

| Part | Meaning |
| --- | --- |
| Protected Header | Algorithm metadata and JOSE parameters, integrity-protected |
| Encrypted Key | CEK encrypted/wrapped for the recipient; may be empty for some algorithms |
| IV | Initialization value/nonce for the content encryption algorithm |
| Ciphertext | Encrypted plaintext |
| Authentication Tag | Value authenticating the ciphertext and AAD |

### 4.2. Two Algorithm Layers: alg and enc

JWE separates key management from content encryption:

1. Sender generates or establishes a CEK appropriate for `enc`.
2. Sender uses `alg` to encrypt/wrap the CEK for the recipient or perform key agreement.
3. The CEK is used with IV and AAD to encrypt the plaintext, producing ciphertext and Authentication Tag.
4. Recipient uses the appropriate key to recover the CEK, then decrypts and verifies the tag.

For example, with `RSA-OAEP-256` and `A256GCM`, the CEK is wrapped for the recipient's public key; the recipient uses its matching private key to recover the CEK and decrypts the ciphertext with the CEK.

### 4.3. What Does JWE Protect?

JWE provides:

- **Confidentiality:** anyone unable to recover the CEK cannot read the plaintext under the security assumptions of the algorithms and keys.
- **Ciphertext integrity/authenticity:** modifying the ciphertext, IV, or AAD causes Authentication Tag verification to fail under the algorithm used.
- **Protected Header integrity:** protected parameters are bound into the AAD.

JWE does not independently prove who issued the content. For instance, anyone possessing the recipient's public encryption key can generally create a JWE that the recipient can decrypt. If verifying that the content was issued by a specific issuer is required, an inner JWS signature or another origin-authentication mechanism is needed.

### 4.4. JWE JSON vs. JWE Compact in JWT

RFC 7519 specifies that JWTs are represented using JWS Compact or JWE Compact. JWE JSON General/Flattened are general JWE serializations; a JWE JSON object containing claims inside should not automatically be treated as a Compact JWT.

## 5. Unsecured JWT: JWT Without a Signature/MAC

### 5.1. Structure with alg: none

RFC 7519 defines an **Unsecured JWT** as a JWT represented as a JWS using the `none` algorithm. The header takes the form:

```json
{
  "alg": "none",
  "typ": "JWT"
}
```

The Compact form has three parts, but the signature part is empty:

```text
BASE64URL(Protected Header).BASE64URL(Claims Set).
```

The trailing dot remains as the delimiter for the third part. Shape example:

```text
eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiJhY2NvdW50LTQyIn0.
```

The string above only illustrates structure. It has no signature/MAC and provides no JWT-level integrity guarantee.

### 5.2. Security Consequences

Because there is no signature/MAC:

- Anyone able to edit the payload can alter claims without needing a signing key.
- There is no cryptographic proof that the token was created by the issuer declared in `iss`.
- There is no JWT-level mechanism to detect header or payload tampering.
- Claims such as `sub`, `aud`, `exp`, and `scope` cannot be trusted merely because they appear in the token.

TLS can protect data in transit between two endpoints, but **it does not turn an Unsecured JWT into a signed JWT**. If the token is exposed, improperly stored, or forwarded through an untrusted component, its content can be modified with no token-level cryptographic check.

### 5.3. Should alg: none Be Accepted?

In ordinary authentication/authorization systems, policy should **reject Unsecured JWTs**. RFC 8725 recommends avoiding insecure algorithm configurations and requires strict algorithm control.

A specialized protocol might define a context for using cryptographically unprotected tokens if it has an independent protection mechanism and clearly defined trust boundaries. Even then, acceptance must be explicitly configured for that specific token type and context. Never:

- Accept `none` simply because a library supports it.
- Let the token choose `alg` freely without an allowlist.
- Share the same verification path for signed tokens and unsigned tokens.
- Accept an Unsecured JWT to grant access based solely on unverified claims.

## 6. Nested JWT: Both Signed and Encrypted

When both origin authentication and confidentiality are required, JWS and JWE can be combined in a **Nested JWT** pattern:

1. Construct the JWT Claims Set.
2. Package the claims as JWS Compact and sign/MAC with the issuer's key.
3. Use the entire JWS Compact string as the plaintext of a JWE.
4. Encrypt the JWE for the recipient.

Diagram:

```mermaid
flowchart TD
    C["JWT Claims Set"] --> S["JWS Compact<br/>Sign/MAC with issuer key"]
    S --> P["JWS Compact as plaintext"]
    P --> E["JWE Compact<br/>Encrypt for recipient"]
    E --> T["Outer Nested JWT"]
    T --> D["Recipient decrypts JWE"]
    D --> V["Verify inner JWS"]
    V --> Q["Validate claims and policy"]
```

The inner JWS Protected Header may look like:

```json
{
  "alg": "PS256",
  "typ": "JWT",
  "kid": "issuer-signing-key"
}
```

The outer JWE Protected Header may look like:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "recipient-encryption-key"
}
```

In this case:

- The outer JWE layer protects the confidentiality of the inner JWS.
- The inner JWS layer protects content integrity and authenticity under the signing/MAC key.
- `cty: JWT` on the outer layer indicates the inner content is a nested JWT.

Upon receipt, the recipient must successfully decrypt the JWE, then verify the inner JWS and check the claims. **Successful JWE decryption does not replace verifying the JWS signature.**

## 7. Comparison of the Three JWT Types

| Criterion | Signed/MACed JWT (JWS) | Encrypted JWT (JWE) | Unsecured JWT |
| --- | --- | --- | --- |
| Common serialization | JWS Compact | JWE Compact | JWS with `alg: none` |
| Compact segment count | 3 | 5 | 3, empty signature |
| Integrity protection | Yes | Ciphertext authenticated | No |
| Origin authentication | Possible, depending on key model | Not inherent | No |
| Keeps claims confidential | No | Yes | No |
| Payload directly readable? | Yes | Not without decryption | Yes |
| Key needed at recipient | Verification/MAC key | CEK recovery / decryption key | No JWT verification key |
| Common in APIs | Yes | When content secrecy is needed | Should not be used for authn/authz |

**Note:** JWE protects ciphertext using an authenticated encryption algorithm, which does not equate to having the issuer's digital signature. If both properties are required, use a Nested JWT or an equivalent origin-authentication mechanism.

## 8. JWT Acceptance and Verification Flow

Never rely solely on segment count or payload decoding to decide whether a token is valid. The recipient must know which JWT type the protocol expects and follow the proper steps.

### 8.1. Structure and Token Type Checks

1. Identify whether the endpoint/protocol expects JWS, JWE, or Nested JWT.
2. Check the corresponding Compact structure: JWS has three parts; JWE has five parts.
3. Parse the header strictly and enforce token size limits.
4. Check token type/profile against configuration; prevent tokens of another type from being substituted.

Segment count is only a preliminary structural check. A three-part string is not necessarily a valid JWT; a five-part string is not necessarily decryptable or acceptable.

### 8.2. For Signed/MACed JWT

1. Accept only `alg` values in the configured allowlist.
2. Select the key from a trusted source bound to the expected issuer/context; `kid` is only a lookup hint.
3. Verify the signature/MAC over the signing input formed from the original two segments.
4. If verification fails, reject the token; do not proceed to use claims.
5. On success, parse the Claims Set and check business conditions.

Do not treat a token-declared algorithm as policy. Do not allow `none` in flows requiring cryptographically protected tokens.

### 8.3. For Encrypted JWT

1. Accept only permitted `alg` and `enc` values.
2. Select the appropriate recipient/key from trusted configuration.
3. Recover the CEK and decrypt the JWE.
4. Verify the Authentication Tag before releasing plaintext.
5. If plaintext is a nested JWS, continue verifying the inner signature/MAC.
6. Parse the Claims Set and check business conditions.

Do not treat successful JWE decryption as proof that the issuer signed the claims.

### 8.4. For Unsecured JWT

In ordinary authentication/authorization flows, reject `alg: none`. Process it only if a specialized profile explicitly specifies independent protection, token type, sender source, and usage limits; never mix it into the signed/MACed JWS verification flow.

## 9. Claims Validation After Cryptographic Protection

JWS/JWE addresses only part of the security requirements. After completing cryptographic steps, the recipient must still validate claims according to protocol and intended use.

| Claim / Condition | How to Validate |
| --- | --- |
| `iss` | Exact match against a configured trusted issuer |
| `aud` | Ensure the current recipient is in the permitted audience |
| `exp` | Reject when current time is at or after expiration, optionally allowing a small policy-defined clock skew |
| `nbf` | Do not accept before the not-before time |
| `iat` | Check issuance time and maximum token age if required by policy |
| `sub` | Interpret subject within the right issuer and context |
| `jti` | Can assist token/replay tracking if the system stores and checks state accordingly |
| Token type | Ensure the token is used for its intended purpose, avoiding confusion among access tokens, ID tokens, or other JWT types |
| Permissions / application claims | Check required scopes/permissions and resource boundaries before executing actions |

Not every claim is mandatory for every JWT. Specific profiles/protocols must define required claims, matching rules, and time policies.

## 10. Common Security Mistakes

### 10.1. Only decoding and trusting claims

Base64url decoding neither verifies a signature/MAC nor decrypts a JWE. An attacker can modify the payload of a JWS or Unsecured JWT.

**Remediation:** perform cryptographic verification appropriate to the token type before using claims.

### 10.2. Confusing JWS with JWE

JWS normally exposes its payload; JWE encrypts the plaintext. Using JWS when data needs secrecy exposes claims to anyone holding the token.

**Remediation:** clearly identify required security properties: integrity/authenticity, confidentiality, or both.

### 10.3. Unintentionally allowing alg: none

A verifier accepting `none` in a flow expecting a signature/MAC allows tokens with no cryptographic protection.

**Remediation:** enforce an explicit algorithm allowlist; reject `none` in standard authentication/authorization flows.

### 10.4. Confusing JWE with an issuer signature

Encrypting with the recipient's public key does not prove who created the JWE. Anyone knowing that public key can create ciphertext.

**Remediation:** add an inner JWS signature if issuer origin authentication is required.

### 10.5. Using one JWT type for multiple purposes

A token issued for one audience or protocol is not automatically valid in another context. Mixing token types can cause *cross-JWT confusion* vulnerabilities.

**Remediation:** validate `iss`, `aud`, token type, and required claims; separate verification profiles for distinct JWT types.

### 10.6. Treating a valid signature as sufficient for authorization

A valid signature does not prove the token is unexpired, targets the right audience, carries appropriate permissions, or remains unrevoked under application policy.

**Remediation:** verify cryptography first, then validate all claims and permissions in context.

### 10.7. Releasing JWE plaintext before tag validation

If an application uses partially decrypted data before verifying the Authentication Tag, it can create leakage channels or process tampered content.

**Remediation:** use plaintext only after tag verification succeeds; handle decryption failures uniformly.

## 11. Selection and Implementation Checklist

- [ ] Determine whether claims must be kept confidential or only require integrity/authenticity protection.
- [ ] Use JWS Compact for signed/MACed JWTs when the payload may be read.
- [ ] Use JWE Compact for JWTs needing encryption with a single recipient.
- [ ] Use Nested JWT if both confidentiality and issuer signature verification are required.
- [ ] Reject Unsecured JWTs in ordinary authentication/authorization flows.
- [ ] Allowlist `alg` and `enc`; bind algorithms to keys and token types.
- [ ] Select keys from trusted sources; do not trust token-supplied `kid` or key URLs.
- [ ] Verify the signature/MAC or Authentication Tag before using claims/plaintext.
- [ ] Validate `iss`, `aud`, `exp`, `nbf`, token type, and application permissions.
- [ ] Segregate token types to prevent cross-JWT confusion.
- [ ] Protect tokens against theft, leakage, and replay per protocol requirements.
- [ ] Limit token size, lifetime, and permission scope.

## 12. Self-Check Questions

**Question 1.** Does a signed/MACed JWT conceal its payload?

**Answer:** No. A standard JWS payload is only base64url-encoded, so anyone holding the token can read it.

**Question 2.** Is a JWS using `HS256` an asymmetric digital signature?

**Answer:** No. `HS256` is HMAC-SHA-256, a symmetric MAC. Both creator and verifier hold the shared secret key.

**Question 3.** Does successful JWE decryption prove the issuer issued the claims?

**Answer:** No. JWE protects confidentiality and ciphertext integrity; an inner JWS or another origin-authentication mechanism is needed to prove issuer identity.

**Question 4.** What is the Compact structure of an Unsecured JWT?

**Answer:** Three parts `header.payload.` with an empty signature segment and `alg: none`.

**Question 5.** Why should `alg: none` not be accepted in ordinary APIs?

**Answer:** Because the token has no JWT-level signature/MAC, so claims can be altered without detection by cryptographic verification.

**Question 6.** When is a Nested JWT needed?

**Answer:** When both JWE confidentiality and JWS signature/MAC verification are required. Typically the JWT is signed first, then the JWS is encrypted with JWE.

**Question 7.** After verifying a signature or decrypting a JWE, is it still necessary to check `aud` and `exp`?

**Answer:** Yes. Cryptographic verification does not substitute for validating audience, expiration, issuer, token type, and contextual permissions.

## 13. Normative References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT Claims Set, signed JWT, encrypted JWT, Unsecured JWT, and Nested JWT.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS Compact Serialization, signatures/MACs, and verification workflow.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE Compact Serialization, content encryption, and Authentication Tag.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JWS/JWE algorithm names, including `none` and encryption algorithms.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation and JWK Set.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security practices, algorithm control, distinguishing token types, and claims validation.

**Takeaway:** Signed/MACed JWTs use JWS to protect integrity and key-based authenticity, though their payload remains readable. Encrypted JWTs use JWE to keep content confidential and authenticate the ciphertext, though they do not inherently prove the issuer signed the claims. Unsecured JWTs with `alg: none` have no token-level cryptographic protection. When both confidentiality and origin authentication are needed, use a Nested JWT or equivalent mechanism; in all cases, verify cryptography and validate claims in context before granting access.
