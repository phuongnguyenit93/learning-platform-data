# What Is a Nested JWT and When Should Signing Be Combined with Encryption?

> **Chapter:** Nested JWTs  
> **Scope:** Security – JSON Web Token (JWT), applicable independently of programming language, framework, and deployment platform.

## 1. What Is a Nested JWT?

A **Nested JWT** is a JWT placed as the content (payload or plaintext) of another JWS or JWE structure. Instead of applying only a single cryptographic operation, the issuer can apply multiple consecutive layers of protection. This definition is specified in [RFC 7519, Section 2](https://www.rfc-editor.org/rfc/rfc7519.html#section-2).

Two foundational technologies must be distinguished:

| Structure | Primary Function | What Can and Cannot Be Concluded |
|---|---|---|
| **JWS** (JSON Web Signature) | Protects integrity using a digital signature or MAC. | When verification succeeds with a trusted key, it can be determined that the content was not modified and was created by the party holding the corresponding key. **Does not conceal claims**: a standard JWS payload is only base64url-encoded. |
| **JWE** (JSON Web Encryption) | Encrypts content and provides ciphertext integrity protection via an authenticated encryption mechanism. | Anyone without the appropriate decryption key cannot read the plaintext. However, **successful JWE decryption does not by itself prove that the JWT was issued by the expected issuer**, especially when anyone possessing the recipient's public key can construct a JWE. |
| **Nested JWT** | Places a JWS/JWE inside another JWS/JWE layer. | Can combine **issuer authentication, content integrity, and confidentiality**, depending on layer order and verification policy. |

The most common configuration when both signing and encryption are needed is:

**Claims → signed into a JWS → entire JWS encrypted into a JWE.**

In this configuration, the transmitted JWT takes the form of a **JWE**, while the inner content after decryption is a **JWS**. This is commonly referred to as **sign-then-encrypt**.

Not every JWT with multiple claims or multiple dot-separated segments is a Nested JWT. The defining criterion is that **one complete JWT object is embedded inside an outer JOSE structure**.

## 2. Why Are Both Signing and Encryption Needed?

Suppose a system issues a token for a partner API. The token contains an account identifier, permitted access scopes, and sensitive business information.

- **Signing only with JWS:** The API can verify the issuer's signature, but any party holding the token string can base64url-decode it to read the claims.
- **Encrypting only with JWE:** External parties cannot read the claims, but successful decryption alone is insufficient to establish who issued the content and whether that issuer is trusted by the API.
- **Sign-then-encrypt:** The API decrypts using its own key, then verifies the JWS using the trusted issuer's key. The two layers address two distinct requirements.

Goals that must be separated:

1. **Confidentiality:** Prevents parties without decryption authorization from reading the content.
2. **Integrity:** Detects unauthorized modification of the content.
3. **Issuer authentication:** Verifies the signature/MAC and binds the verification key to an authorized issuer.
4. **Authorization:** Validates claims, access permissions, and business context; a token with a valid signature may still not be authorized to perform the requested action.

JWE provides plaintext confidentiality and integrity through authenticated encryption; JWS helps authenticate the issuer when a key trust relationship exists. **No cryptographic layer replaces application-level authorization checks.**

## 3. Sign-Then-Encrypt Structure and Processing Flow

~~~mermaid
flowchart TD
    A["JSON Claims"] --> B["Issuer signs claims with JWS"]
    B --> C["Inner JWT: JWS"]
    C --> D["Encrypt entire JWS with JWE for recipient"]
    D --> E["Outer Nested JWT: JWE"]
    E --> F["Recipient decrypts and authenticates JWE"]
    F --> G["Verify JWS signature and issuer"]
    G --> H["Validate claims, expiration, audience, and permissions"]
~~~

### 3.1. Inner Layer: Signed JWT (JWS)

Example hypothetical claims set:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "account-123",
  "aud": "invoice-api",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000300,
  "scope": "invoice:read",
  "invoice_id": "inv-456"
}
~~~

The timestamps above are **Unix timestamps in seconds**. The example lifetime is 300 seconds from issuance; this is illustrative data only, not a real production token.

The JWS protected header may look like:

~~~json
{
  "alg": "ES256",
  "typ": "invoice-access+jwt",
  "kid": "issuer-sign-03"
}
~~~

In this example:

- **alg = ES256**: ECDSA signature algorithm on the P-256 curve with SHA-256; the issuer signs with its private key and the recipient verifies with a trusted public key.
- **typ = invoice-access+jwt**: identifies an *application-specific JWT type*, helping prevent accidental reuse of the token for another purpose. This is an illustrative value, not a default standardized token type.
- **kid = issuer-sign-03**: a hint for selecting the signature verification key configured for the issuer; `kid` itself is not proof of trust.

The JWS Compact Serialization format has **3 parts**:

~~~text
BASE64URL(jws_protected_header).BASE64URL(claims_json).BASE64URL(jws_signature)
~~~

### 3.2. Outer Layer: JWE Containing the Entire JWS

The issuer takes the **complete JWS string**, encodes it as UTF-8 bytes, and uses those bytes as the plaintext for the JWE. It does not encrypt only the claims portion.

Hypothetical JWE protected header:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "recipient-enc-02"
}
~~~

Meaning:

| Header | Role |
|---|---|
| **alg** | Key management or key exchange algorithm used for the JWE. In this example, RSA-OAEP-256 protects the Content Encryption Key (CEK) using the recipient's public key. |
| **enc** | Content encryption algorithm; A256GCM is AES-256-GCM, providing authenticated encryption. |
| **cty** | Indicates that the content is a nested JWT inside. When nesting is used, [RFC 7519 §5.2](https://www.rfc-editor.org/rfc/rfc7519.html#section-5.2) **requires** this header with the value **JWT**. |
| **kid** | A hint for selecting the **recipient's** decryption key, serving a different role from the `kid` in the JWS layer. |

The JWE Compact Serialization format has **5 parts**:

~~~text
BASE64URL(jwe_protected_header).BASE64URL(encrypted_key).BASE64URL(iv).BASE64URL(ciphertext).BASE64URL(authentication_tag)
~~~

This is illustrative syntax, **not a cryptographically verifiable token**. For some key management algorithms such as direct encryption (**alg = dir**), the `encrypted_key` part can be empty, though the separating dots still remain.

The JWE ciphertext contains the entire inner JWS. An observer can read the JWE protected header and infer some information such as token length; they cannot read the JWS header, claims, or signature encrypted inside the ciphertext without the decryption key.

### 3.3. Roles of cty and typ

Two fields that are easily confused:

- **cty = JWT** on the **outer layer** signals that the wrapped content is another JWT; according to RFC 7519, this is mandatory when nesting.
- **typ** identifies the **JWT type** so the recipient selects the right processing policy. When explicit typing is used with a Nested JWT, [RFC 8725 §3.11](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.11) requires `typ` to carry the specific type value in the **innermost JWT containing the claims**. Some systems also place `typ` on the outer layer.

Neither `cty` nor `typ` **authenticates the token on its own**. The recipient trusts those values only after completing the relevant cryptographic checks and matching them against the accepted token type policy.

## 4. When Should Signing Be Combined with Encryption?

| Context | Why Plain JWS Is Insufficient | Added Value of Nested JWT |
|---|---|---|
| **Cross-organization identity exchange** | Intermediary parties receiving the token can read sensitive data in the JWS payload. | The target recipient decrypts the content with the corresponding key and verifies the issuer via the signature. |
| **APIs receiving private business claims** | Claims may appear in devices, proxies, monitoring systems, or storage outside the intended trust boundary. | Encrypts claims end-to-end while preserving the ability to verify the issuing source. |
| **Tokens traversing multiple forwarding components** | TLS only protects each hop; TLS-terminating components can read a JWS. | JWE keeps the content confidential from intermediaries lacking the decryption key. |
| **Recipient requires cryptographic proof of the issuer** | A JWE encrypted with the recipient's public key can be created by many different parties. | The inner JWS proves that the holder of the signing key created the content, when the key is bound to a trusted issuer. |
| **Information must be stored or transferred so only one recipient can read it** | A JWS can still be read from token storage. | JWE adds a layer of data protection even if the token string leaks; the signature also serves to verify the issuer. |

For example: **System A** issues a JWT granting invoice-read permission to **service B**. A signs the claims with A's private key, then encrypts the JWS with B's public key. B decrypts using B's private key, then uses A's trusted public key to verify the signature and checks that `aud` is B, the token has not expired, and the scope is appropriate.

This combination is useful when **both requirements genuinely exist**: (1) the recipient must be able to verify the issuer; (2) the content requires confidentiality beyond transport-layer protection.

## 5. When Is a Nested JWT Not Needed?

Using multiple cryptographic layers adds processing overhead, key distribution, key rotation, token size, and misconfiguration risk. Simpler mechanisms can be chosen when the threat model allows:

| Actual Requirement | Potentially Suitable Option |
|---|---|
| Need issuer authentication and integrity; claims are not sensitive to parties that can observe the token. | **JWS**, combined with TLS and strict claims validation. |
| Need content confidentiality and already have an independent issuer authentication mechanism explicitly bound to the message. | **JWE** within a protocol designed to handle issuer origin via another mechanism. |
| No need to transmit claims to the recipient, or easy centralized access revocation is desired. | **Opaque/reference token** with lookup at the issuer or a trusted service. |
| Claims contain data unnecessary for access decisions. | **Minimize data in the token** before considering adding encryption. |

**Do not use a Nested JWT merely because a token has many claims.** Putting overly sensitive data or long-lived secrets into a JWT is usually still a poor design choice, even when the JWT is encrypted.

## 6. Secure Creation and Verification Workflow

### 6.1. At the Issuer

1. Determine the issuer, recipient, token type, audience, minimal claims set, and lifetime.
2. Select the signing algorithm from an allowlist; sign the JWT with the key appropriate for the issuer to produce a JWS.
3. Select the key management and content encryption algorithms for the intended recipient; create a JWE whose **plaintext is the entire JWS**, with the protected header containing **cty = JWT**.
4. Transmit or store the JWE token over an appropriate channel, continuing to use TLS during network transit.

The pseudocode below expresses these steps and is **not an API of any specific library**:

~~~text
claims = build_minimal_claims(issuer, audience, subject, expiry, permissions)

inner_jws = sign_jws(
    claims,
    issuer_private_signing_key,
    allowed_signature_algorithm = "ES256",
    protected_header = { "typ": "invoice-access+jwt", "kid": "issuer-sign-03" }
)

outer_jwe = encrypt_jwe(
    plaintext = utf8(inner_jws),
    recipient_public_encryption_key,
    allowed_key_management_algorithm = "RSA-OAEP-256",
    allowed_content_encryption_algorithm = "A256GCM",
    protected_header = { "cty": "JWT", "kid": "recipient-enc-02" }
)

send(outer_jwe)
~~~

### 6.2. At the Recipient

**Both the outer and inner layers must be validated**; successful decryption alone is not enough to accept the token.

1. **Accept only the agreed format.** If the endpoint expects a Nested JWT in JWE Compact format, accept only that structure; enforce limits on size, nesting depth, and processing resources.
2. **Check the JWE policy.** Allow only configured `alg`/`enc` pairs; require `cty = JWT`; use a controlled `kid` to look up the appropriate recipient key. Do not let the token dictate the algorithm or trusted key source.
3. **Decrypt and authenticate the JWE.** Perform authentication tag verification. If the key, tag, algorithm, or plaintext is invalid, reject the token and do not pass unauthenticated data to application logic.
4. **Identify the inner JWS.** Enforce the agreed format and token type; verify the specific `typ` if required by the profile. Do not automatically accept extra nesting layers outside policy.
5. **Verify the JWS signature/MAC.** Use only allowed signing algorithms, select the key from trusted configuration, and verify that the key genuinely belongs to an accepted issuer. For asymmetric signature systems, verify using the issuer's public key.
6. **Validate claims and context.** Check `iss`, `aud`, `sub`, `exp`, `nbf`, and `iat` according to application rules; account for small clock skew if needed; constrain permissions by scope, target resource, and caller context. For replay protection requirements, add `jti`/nonce checks or an appropriate token-binding mechanism.
7. **Return a trusted result only after all steps succeed.** Any cryptographic, structural, timing, or authorization failure must lead to rejection. Do not fall back to accepting an unencrypted JWS if the endpoint requires a JWE.

Verification pseudocode:

~~~text
function validate_nested_jwt(token):
    require_expected_outer_jwe_format(token)
    require_allowed_outer_alg_enc_and_cty(token, cty = "JWT")
    inner_jws = decrypt_and_authenticate_jwe(token, recipient_private_key)

    require_expected_inner_jws_and_typ(inner_jws, "invoice-access+jwt")
    claims = verify_jws_signature(inner_jws, trusted_issuer_keys, allowed_alg = "ES256")

    require_trusted_issuer(claims.iss)
    require_expected_audience(claims.aud, "invoice-api")
    require_valid_subject_and_time_window(claims.sub, claims.iat, claims.nbf, claims.exp)
    require_sufficient_permission(claims.scope, requested_resource)

    return claims
~~~

The pseudocode omits key lookup and some checks for readability; actual implementations must use a trusted JOSE library, verify the issuer–key binding, and define a complete token policy.

## 7. Can You Encrypt First and Then Sign?

**Syntactically, yes.** Nested JWT allows nesting JWS/JWE structures in multiple orders. However, [RFC 7519 §11.2](https://www.rfc-editor.org/rfc/rfc7519.html#section-11.2) recommends that when both signing and encryption are needed, **signing first and encrypting second is normally used**.

| Approach | Outer Layer | Recipient Processing | Considerations |
|---|---|---|---|
| **Sign-then-encrypt** | JWE containing JWS | Decrypt and verify JWE tag → verify JWS → validate claims. | Conceals the claims, JWS header, and issuer signature; generally the recommended choice. |
| **Encrypt-then-sign** | JWS containing JWE | Verify outer JWS signature → decrypt inner JWE → validate claims. | The outer signature can leak information about the signer; the signature signs the ciphertext object, so a specific policy is needed to bind the signer to the semantics of the inner claims. |

Do not apply a single processing rule to every configuration: the recipient must **know the order and allowed algorithms in advance**, then verify each layer according to the security contract. JWE uses authenticated encryption, so the encryption layer itself checks ciphertext integrity; the JWS signature adds guarantees aligned with the issuer trust relationship.

## 8. Common Pitfalls and How to Prevent Them

| Pitfall | Consequence or Correct Handling |
|---|---|
| Checking only the JWE and trusting the claims while skipping the JWS signature. | May accept content issued by an unauthorized party. **Every cryptographic operation** of the Nested JWT must be verified. |
| Blindly accepting algorithms from the token's `alg`/`enc` values. | Creates algorithm confusion and weak configuration risks. Enforce an **application-side allowlist** and pin keys to fixed algorithms. |
| Treating `kid` as proof of the issuer or fetching keys from a token-supplied URL. | Can select an attacker-controlled key, causing injection/SSRF when using headers like `jku` or `x5u`. Resolve keys only from trusted configuration. |
| Missing `cty = JWT` or ignoring the `typ` profile. | Mishandles layers or accepts the wrong token type. Distinguish the wrapper's **content type** from the inner layer's **token type**. |
| Accepting a validly signed token with the wrong `aud`, wrong issuer, or expired time. | A valid signature does not equate to authorization. Validate **`iss`, `aud`, `exp`, `nbf`, `sub`** and business claims. |
| Uncontrolled key sharing or lacking key rotation. | Increases blast radius if a key is compromised. Separate signing and decryption keys, and manage key versions, lifetimes, and revocation policies. |
| Compressing data before encryption by default. | Ciphertext length variations can leak information; [RFC 8725 §3.6](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.6) recommends avoiding input compression before encryption. |
| Logging decrypted plaintext, keys, or full tokens. | Defeats the security goal even when encryption is implemented correctly. Limit logging, control access, and restrict log retention. |
| Treating encryption as replay protection or theft protection for bearer tokens. | Anyone holding a valid bearer token can still present it without additional binding. Enforce short lifetimes, `jti`/nonce where appropriate, or sender-constrained tokens. |

Additionally, the size of a JWE can reveal **some information about plaintext length**, and the protected header of JWE Compact Serialization remains readable. Encryption does not hide all metadata or replace end-to-end transport-layer protection.

## 9. Self-Check Questions

1. Why is a validly signed JWS still unsuitable if the claims contain sensitive information visible to multiple intermediaries?
2. If an API successfully decrypts a JWE created with the API's public key, is that sufficient to conclude the token was issued by a trusted issuer? Why or why not?
3. In sign-then-encrypt, which layer contains the claims, which layer contains the entire JWS, and why does the outer header need `cty = JWT`?
4. Why must **both the JWS signature and the JWE authentication tag** be verified, and why must `aud`, `exp`, and permissions still be checked afterward?
5. When only issuer authentication is needed and there is no additional confidentiality requirement for the token content beyond TLS and controlled storage scope, why might JWS be a more reasonable choice than Nested JWT?

## 10. References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): defines Nested JWT, the `cty` header, nesting processing steps, and signing/encryption ordering (especially §2, §5.2, §7, and §11.2).
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html): signatures/MACs, protected headers, and JWS serializations.
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516.html): authenticated encryption, JWE structure, and the 5 parts of Compact Serialization.
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518.html): algorithm identifiers, key requirements, and JOSE cryptographic mechanisms.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): validating all cryptographic operations (§3.3), restricting algorithms (§3.1), issuer/audience validation (§3.8–3.9), explicit typing (§3.11), and preventing token type confusion (§3.12).
