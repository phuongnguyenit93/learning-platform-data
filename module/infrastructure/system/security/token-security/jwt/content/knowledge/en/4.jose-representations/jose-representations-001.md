# Relationship Between JWT, JWS, JWE, JWK, and JWA

## 1. The Big Picture of JOSE

**JOSE** (*JSON Object Signing and Encryption*) is a family of standards that describes how to represent protected content, signatures/authentication codes, encrypted data, cryptographic keys, and algorithm names using JSON-based structures. In the domain of **Security - JSON Web Token (JWT)**, the following five concepts frequently appear together but serve distinct roles:

| Concept | Full Name | What Question Does It Answer? | Foundational Standard |
| --- | --- | --- | --- |
| **JWT** | JSON Web Token | **What data** is asserted about a subject, in the form of *claims*? | RFC 7519 |
| **JWS** | JSON Web Signature | How is **integrity and authenticity protected** using a digital signature or MAC? | RFC 7515 |
| **JWE** | JSON Web Encryption | How is content **encrypted** while protecting the integrity of the ciphertext? | RFC 7516 |
| **JWK** | JSON Web Key | How are **cryptographic keys represented** in JSON format? | RFC 7517 |
| **JWA** | JSON Web Algorithms | Which standardized names are used to **identify cryptographic algorithms** and related parameters? | RFC 7518 |

The core takeaway: **JWT is a representation of a set of claims; JWS and JWE are two forms of packaging/protection; JWK represents keys; JWA provides algorithm names and rules.** They work together, but they do not replace one another.

```mermaid
flowchart TB
    Claims["JWT Claims Set<br/>JSON containing assertions"]
    JWS["JWS<br/>Digital signature or MAC"]
    JWE["JWE<br/>Authenticated encryption"]
    JWK["JWK / JWK Set<br/>Key representation and distribution"]
    JWA["JWA<br/>Algorithm definitions"]
    Claims -->|"as the payload of"| JWS
    Claims -->|"as the plaintext of"| JWE
    JWS -->|"can be further encrypted<br/>into a Nested JWT"| JWE
    JWK -.->|"signing / verification keys"| JWS
    JWK -.->|"encryption / decryption keys"| JWE
    JWA -.->|"alg"| JWS
    JWA -.->|"alg and enc"| JWE
```

The diagram illustrates representation choices and a nested JWT case; it does not imply that every JWT is both signed and encrypted. Nor is every JWS/JWE a JWT: JWS can sign any byte sequence, and JWE can encrypt non-JWT data.

## 2. JWT: Claims Content, Does Not Self-Determine Protection Level

A **JWT Claims Set** is a JSON object containing name/value pairs asserted by an issuer about a subject or context. Illustrative example:

```json
{
  "iss": "https://issuer.example",
  "sub": "user-123",
  "aud": "https://api.example",
  "iat": 1795000000,
  "exp": 1795003600,
  "scope": "orders:read"
}
```

Where:

- `iss` (*issuer*): the issuing party.
- `sub` (*subject*): the subject the token refers to.
- `aud` (*audience*): the intended recipient.
- `iat` (*issued at*): the time of issuance, in Unix time in seconds.
- `exp` (*expiration time*): the time after which the token expires, also in seconds.
- `scope`: an application-defined claim; not a core registered claim defined by RFC 7519.

This JSON object is **not yet the serialized JWT string sent over the wire**. According to RFC 7519, a JWT is represented via **JWS Compact Serialization** or **JWE Compact Serialization**. The Claims Set becomes the payload of a JWS or the plaintext of a JWE. A JWT can be wrapped in multiple layers to be both signed and encrypted (*Nested JWT*).

A JWT has a **JOSE Header** indicating the protection operation in use, such as the algorithm name in `alg`. The header and claims serve different purposes: the header guides cryptographic processing, whereas the claims express the content that must be authenticated and validated according to business rules. The `typ` parameter can be used to indicate the object type, such as `"JWT"`; for nested JWTs, `cty` on the outer layer typically carries the value `"JWT"` as specified for nested cases.

**Base64url-decoding to read claims is not equivalent to verifying a JWT.** Anyone holding a standard JWS Compact token can read its header and payload; claims may be trusted only after verifying the signature/MAC and usage conditions.

## 3. JWS: Protecting Integrity and Origin via Signature/MAC

JWS protects a payload against undetected modification. There are two groups of mechanisms:

- **Asymmetric signatures**: the issuer signs with a private key; the recipient verifies with the corresponding public key. This is suitable when multiple parties need to independently verify a token without possessing the signing key.
- **Symmetric MAC**: the creator and verifier share a secret key, such as HMAC. This mechanism authenticates that the message came from a party holding the shared key, but it cannot distinguish which party among those sharing the key generated the MAC.

In **JWS Compact Serialization**, a string has **3 parts** separated by dots:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature-or-MAC)
```

Example JOSE Header before base64url encoding:

```json
{
  "alg": "PS256",
  "typ": "JWT",
  "kid": "issuer-sign-01"
}
```

Meaning:

- `alg: PS256` indicates the RSA-PSS signing algorithm with SHA-256; the algorithm name belongs to JWA.
- `kid` is an identifier that helps select the appropriate verification key from trusted keys; it **does not by itself prove** that the key is trustworthy.
- `typ: JWT` indicates that the object is intended to be processed as a JWT; this value does not replace claims validation steps.

In standard Compact form, the signature/MAC protects the exact encoded representation of the protected header and payload. If either the header or payload is altered, cryptographic verification must fail. The recipient must select a trusted key, verify that the algorithm is allowed, and verify the signature/MAC **before using the claims**.

**JWS does not conceal content.** Standard headers and payloads can be read after base64url decoding. Avoid placing passwords, secrets, or sensitive data inside a JWS simply because it is signed.

In addition to Compact, JWS also has **JSON Serialization**, which is useful for structures with multiple signatures or differing header representations. However, a JWT per RFC 7519 uses Compact serialization, so not every JWS JSON Serialization should automatically be treated as a Compact JWT string.

## 4. JWE: Content Encryption and Ciphertext Authentication

JWE provides **plaintext confidentiality** and **the ability to detect tampering with the ciphertext/protected data**. JWE typically uses *authenticated encryption*. In **JWE Compact Serialization**, a string has **5 parts**:

```text
BASE64URL(protected-header).BASE64URL(encrypted-key).BASE64URL(iv).BASE64URL(ciphertext).BASE64URL(authentication-tag)
```

Components:

| Component | Role |
| --- | --- |
| Protected header | Describes the JOSE algorithms and parameters; integrity-protected |
| Encrypted key | The wrapped/encrypted Content Encryption Key (CEK), or empty in certain modes |
| IV | Initialization value/nonce for the content encryption algorithm |
| Ciphertext | The encrypted data |
| Authentication tag | Value used to verify ciphertext integrity and authenticity under the selected algorithm |

Example protected header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-enc-01"
}
```

In JWE, **two algorithm parameters** must be distinguished:

- `alg` describes **key management/establishment**: how the CEK is encrypted, wrapped, or agreed upon, such as `RSA-OAEP-256`, `ECDH-ES`, or `dir`.
- `enc` describes **encryption of the content itself** using the CEK, such as `A256GCM` (AES-GCM with a 256-bit key).

For example, with `RSA-OAEP-256`, the sender can encrypt/wrap the CEK for the recipient's public key; the recipient uses the corresponding private key to obtain the CEK and then decrypts the ciphertext with `A256GCM`. With `alg: dir`, a shared symmetric key is used directly as the CEK, so the `encrypted-key` segment is empty, while the Compact structure still retains all five parts.

Remember: **JWE encryption does not by itself prove the issuer's identity the way a digital signature does**. Any party holding the recipient's public encryption key can generally construct a JWE that the recipient can decrypt. If signature authentication of the issuer is needed in addition to confidentiality, a Nested JWT can be used.

The header of a JWE Compact token remains readable; public values in the header must not be treated as secret. A JWE whose plaintext is a JWT Claims Set is an encrypted JWT; a JWE encrypting an arbitrary file or data string does not inherently become a JWT.

## 5. JWK and JWK Set: Describing and Selecting Keys

**JWK** defines how to write a cryptographic key in JSON so that components can exchange and process keys consistently. Common fields include:

| Field | Meaning |
| --- | --- |
| `kty` | Key type, such as `RSA`, `EC`, or `oct` |
| `kid` | Key identifier for matching against a JOSE Header |
| `use` | Key intended use, commonly `sig` (signing/verification) or `enc` (encryption) |
| `key_ops` | List of permitted key operations, such as `sign`, `verify`, `encrypt`, `decrypt` |
| `alg` | Intended algorithm associated with the key, when declared |
| `n`, `e` | RSA public key components, represented in the specified format |

A **JWK Set** (commonly called **JWKS**) is a JSON object with a `keys` array containing multiple JWKs. **Structural** example, containing no real keys:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "issuer-sign-01",
      "use": "sig",
      "alg": "PS256",
      "n": "<modulus-base64url>",
      "e": "AQAB"
    }
  ]
}
```

In a scenario where a JWT is signed with an RSA private key:

1. The issuer holds the **private key** to sign the JWS and includes `kid: issuer-sign-01` in the protected header.
2. The recipient retrieves the corresponding **public key** from a JWKS source configured as trusted.
3. The recipient looks up `kid` within the key set belonging to the right issuer, checks key type/algorithm compatibility, and uses the key to verify the signature.

In an asymmetric JWE encryption scenario, the key-usage direction reverses: the sender uses the **recipient's public key** for encryption/key establishment; the recipient uses its **private key** to decrypt.

**Do not publish secret keys or private key components in a public JWKS.** A JWK can represent a public key, private key, or symmetric key depending on the use case, but only key material permitted for publication may be shared. `kid` is merely a lookup hint; key source, key ownership, and trust policy must be controlled independently. During key rotation, a JWKS can hold multiple public keys to continue verifying previously issued valid tokens.

## 6. JWA: A Common Language for Algorithms

**JWA** specifies algorithm identifiers and how they are used with JWS/JWE, along with associated key formats. It is not a separate token, key, or cryptographic operation. Examples:

| Context | Value | General Meaning |
| --- | --- | --- |
| JWS `alg` | `HS256` | HMAC-SHA-256, using a symmetric key |
| JWS `alg` | `PS256` | RSA-PSS with SHA-256, asymmetric signature |
| JWS `alg` | `ES256` | ECDSA on P-256 with SHA-256 |
| JWE `alg` | `RSA-OAEP-256` | Key management based on RSA-OAEP with SHA-256 |
| JWE `alg` | `ECDH-ES` | Key agreement using ECDH-ES |
| JWE `alg` | `dir` | Direct use of a shared symmetric key as the CEK |
| JWE `enc` | `A256GCM` | Authenticated content encryption using 256-bit AES-GCM |

A common point of confusion: the `alg` field in **JWS** specifies the algorithm for creating/verifying a signature or MAC, whereas `alg` in **JWE** specifies the key management algorithm. JWE has an additional `enc` field to specify the content encryption algorithm. Security policy cannot be inferred solely from an algorithm name appearing in a header: the verifying system must maintain an **allowed algorithms list** and check that algorithm against the key, token type, and usage context.

## 7. Usage Flows and How They Combine

### 7.1. JWT as JWS: Issuance and Verification

A service issues a JWT for another API to consume via the flow:

```text
Issuer:
  Claims Set JSON
    -> select configured JWS algorithm (e.g., PS256)
    -> sign with private key, produce JWS Compact (3 parts)
    -> send token

Recipient:
  receive token
    -> determine issuer and trusted key source from configuration
    -> use kid to locate matching public key in JWK Set
    -> check alg and verify signature
    -> check iss, aud, exp, nbf (if present), and application rules
    -> accept claims only when all checks pass
```

JWS is suitable when the recipient needs to know that the token has not been tampered with and was signed/MACed by a party possessing the appropriate key. It is unsuitable if token contents must be kept confidential from anyone who sees the token string.

### 7.2. JWT as JWE: Encryption and Decryption

An application needing to transmit claims confidentially to the intended recipient can:

```text
Sender:
  Claims Set JSON
    -> select key management alg and content encryption enc
    -> use recipient's appropriate key to produce JWE Compact (5 parts)
    -> send token

Recipient:
  receive token
    -> check allowed alg/enc and select trusted key
    -> decrypt/establish CEK, decrypt ciphertext, and verify authentication tag
    -> parse Claims Set JSON
    -> check iss, aud, exp, nbf (if present), and application rules
```

JWE is suitable when content must be concealed. However, if **authenticating the issuer via digital signature** is required, encryption alone is insufficient; an appropriate origin-authentication mechanism must be added.

### 7.3. Nested JWT: Both Signed and Encrypted

A common pattern is **sign first, then encrypt**:

```text
Claims Set JSON
    -> JWS using issuer's signing key
    -> JWS Compact as plaintext of JWE
    -> JWE using encryption key for recipient
    -> Nested JWT (outer string has 5 parts)
```

Example protected header on the **inner JWS layer**:

```json
{
  "alg": "PS256",
  "typ": "JWT",
  "kid": "issuer-sign-01"
}
```

Example protected header on the **outer JWE layer**:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "recipient-enc-01"
}
```

`cty: JWT` on the outer wrapper indicates that the content is a nested JWT; this is the content-type indicator required in nested workflows per RFC 7519. The recipient decrypts the JWE, extracts the inner JWS Compact, and then verifies the signature and validates the claims. **Do not stop after successful decryption and treat the claims as authenticated by the issuer.**

Nested JWTs can combine operations in other orders in appropriate protocols, but the implementer must clearly understand which layer protects which security property. When both claims confidentiality and issuer authentication are needed, signing first and then encrypting helps the recipient execute two clear verification steps.

## 8. Identifying Representations and Common Misconceptions

For a structurally valid Compact string:

- **3 segments**, separated by **2 dots**: JWS Compact format; can be a JWT if the payload contains a conformant JSON Claims Set.
- **5 segments**, separated by **4 dots**: JWE Compact format; can be a JWT if the plaintext is a valid JSON Claims Set or Nested JWT.
- The segment count only helps **identify the structure**; it does not prove that the token is valid, securely signed, decryptable, or authorized for use.

| Misconception | Correct Understanding |
| --- | --- |
| “JWTs are always encrypted.” | A JWT using JWS is usually only signed/MACed, so its payload remains readable. Only a JWT using JWE protects plaintext confidentiality. |
| “JWT, JWS, and JWE are three names for the same thing.” | JWT describes claims; JWS and JWE are content-protection formats and can also be used with non-JWT data. |
| “Having three parts means the signature is valid.” | Three parts is the JWS Compact format; cryptography, algorithms, keys, and claim conditions must still be verified. |
| “Base64url decoding is verification.” | Base64url is merely a data encoding, performing no integrity or trust checks. |
| “If a JWE decrypts, it must have been issued by the issuer.” | Successful JWE decryption confirms the ciphertext is cryptographically valid; it does not prove who created the ciphertext via an issuer signature. |
| “A JWT carries its key and algorithm trust inside the token.” | The header typically states an algorithm and `kid`; keys are managed separately and can be represented using JWK/JWK Set. |
| “A JWK is only a public key.” | A JWK can describe a public key, private key, or symmetric key; what may be published depends on key sensitivity. |
| “JWT is a dedicated standard for access tokens.” | JWT is a claims format usable across many message types; whether it means an access token or ID token comes from the protocol and application rules. |

## 9. Trust Boundaries and Mandatory Design Checks

Mistakes in how **JWT, JWS, JWE, JWK, and JWA are wired together** can break security even when the token format is valid. When accepting external tokens:

1. **Enforce algorithms from trusted configuration:** accept only permitted `alg` and, for JWE, `enc` values; do not blindly follow whatever algorithm the header declares. In particular, do not accept `alg: none` in contexts requiring signed/MACed tokens.
2. **Bind keys to the proper trust source and purpose:** look up `kid` within the configured issuer/recipient key set, while checking `kty`, `use`/`key_ops`, and algorithm where applicable. Do not fetch keys or trust key URLs arbitrarily from an untrusted header.
3. **Distinguish token purpose:** validate `iss`, `aud`, `exp`, and `nbf` as applicable; verify token type and required claims per application policy. `iat` only states issuance time and does not substitute for an expiration limit.
4. **Enforce all protection layers:** JWS-based JWTs must have their signature/MAC verified; JWE-based JWTs must be decrypted and have their ciphertext authenticated; Nested JWTs must process every required layer before granting access.
5. **Protect keys and key lifecycles:** never expose private/symmetric JWKs on public channels, design proper key rotation/revocation, and secure the JWKS distribution source.
6. **Continue protecting transport and storage:** JWS/JWE do not replace transport security, token theft prevention, least-privilege scoping, and application-level protections.

RFC 8725 (*JSON Web Token Best Current Practices*) specifically emphasizes validating allowed algorithms, binding keys to issuers, verifying audiences, and separating JWT types to prevent context confusion.

## 10. A Scenario Connecting All Five Concepts

Suppose **Service A** issues claims for **Service B**, and the contents must remain confidential in transit:

1. **JWT:** A constructs a Claims Set containing `iss`, `sub`, `aud`, `exp`, and relevant data.
2. **JWA:** A and B agree on a policy using `PS256` for signing, `RSA-OAEP-256` for encryption key management, and `A256GCM` for content encryption.
3. **JWK:** A holds the private signing key and publishes the corresponding public verification key in a trusted JWKS; B holds the private decryption key and provides its public encryption key to A over a trusted channel.
4. **JWS:** A signs the Claims Set into a JWS Compact token. B will use A's public JWK to verify it after decrypting the content.
5. **JWE:** A encrypts the JWS Compact token for B, producing a Nested JWT in JWE Compact form. B decrypts with its own private key, verifies the JWS with A's public key, and accepts the claims only when every check passes.

The outer string on the wire is a **five-part JWE**; inside, it contains a **three-part JWS**. Both representations share algorithm names from JWA and use keys described/managed via JWK. This illustrates how all five terms relate in a practical security workflow.

## 11. Normative References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)

**Takeaway:** JWT carries claims; JWS protects via signature/MAC; JWE protects via authenticated encryption; JWK represents keys; JWA defines algorithm names. Security comes from **correct structure, correct keys, correct algorithms, and proper contextual checks**, not merely from a string having the shape of a JWT.
