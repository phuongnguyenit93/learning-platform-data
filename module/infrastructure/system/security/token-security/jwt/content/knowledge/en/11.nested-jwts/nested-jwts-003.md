# Encrypt-Then-Sign and Its Distinct Meaning for Participating Parties

> **Chapter:** Nested JWTs  
> **Scope:** Security – JSON Web Token (JWT), belonging to module SECURITY_TOKEN_SECURITY_JWT. Applicable to systems using JWT/JOSE in general, independent of programming language and framework.

## 1. What Is Encrypt-Then-Sign?

**Encrypt-then-sign** is a method of constructing a Nested JWT in the order:

**Claims → encrypted into a JWE → entire JWE signed into a JWS.**

The result has the structure:

`JWS(JWE(claims))`

The inner layer is a **JWE** containing the encrypted claims. The outer layer is a **JWS** containing the entire JWE string in its payload and a signature protecting that string.

This combination has an important property: **the outer signature can be verified without decrypting the content**. An intermediary with a trusted verification key can check who signed the exact JWE object being forwarded, while the claims remain confidential from parties lacking the decryption key.

According to [RFC 7519 §7.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-7.1), when performing nested signing or encryption operations, the resulting JWS/JWE from the previous layer becomes the Message for the next layer, and the new JOSE Header must contain `cty: "JWT"`. Therefore, in encrypt-then-sign, **`cty` resides in the protected header of the outer JWS**.

> **Key takeaway:** Encrypt-then-sign signs the **encrypted JWE representation**, not the JSON claims directly. The signature authenticates the signer of the JWE object; what it means for the issuer of the claims depends on who signed and the trust relationship between the parties.

## 2. Distinguishing the Roles of JWE and JWS

| Layer | Protected Object | Function | Who Can Verify? |
|---|---|---|---|
| **Inner JWE** | JSON Claims as the input plaintext of the JWE. | Encrypts for confidentiality and authenticates content integrity upon decryption. | Parties with the appropriate decryption key can decrypt and verify JWE authentication. |
| **Outer JWS** | The entire JWE string. | Digital signature or MAC authenticates the signed JWE object and detects tampering. | Any party with the appropriate verification key (for asymmetric signatures) or MAC secret (for MAC) can verify. |

The two layers answer two different questions:

- **JWE:** Who is authorized to read the content? The party possessing the appropriate decryption key can recover the claims.
- **JWS:** Who signed or endorsed this exact JWE string? The answer depends on the identity bound to the signing key.

**The issuer of the claims cannot be inferred solely from successful JWE decryption.** Any party possessing the recipient's public key can construct a JWE addressed to that recipient. The outer JWS signature confirms the signer of the ciphertext, but if the signer differs from the issuer, that signature does not by itself prove the `iss` inside the claims is genuine.

## 3. Participating Parties and Trust Boundaries

Consider a scenario with four roles:

- **Issuer A:** creates the claims, such as invoice access permissions.
- **Encryptor E:** encrypts the claims for recipient B using B's public key. E may be A or an authorized service.
- **Signer S:** signs the entire JWE string with its signing key. S may be the same as A/E or an intermediary gateway.
- **Recipient B:** receives the token, verifies the outer JWS signature, decrypts the JWE with its private key, and validates the claims.

An intermediary component **M** can forward the token or verify the signature without decrypting the JWE.

~~~mermaid
flowchart TD
    A["Issuer A creates Claims"] --> E["Encryptor E encrypts Claims for B"]
    E --> J["JWE containing encrypted Claims"]
    J --> S["Signer S signs the entire JWE string"]
    S --> T["Nested JWT: outer JWS"]
    T --> M["Intermediary M can verify signature"]
    M --> B["Recipient B receives token"]
    B --> V["Verify JWS with S's trusted key"]
    V --> D["Decrypt and authenticate JWE with B's private key"]
    D --> C["Validate Claims and permissions"]
~~~

### 3.1. Role of Each Party

| Participant | Required Key or Data | What It Can Do | What Cannot Be Inferred Automatically |
|---|---|---|---|
| **Issuer A** | Valid claims; recipient info; signing key if A is also the signer. | Issue claims and request encryption for the right recipient; may sign the JWE itself if acting as signer. | Having `iss = A` in plaintext claims does not make them trustworthy on its own. |
| **Encryptor E** | B's public key (or configured shared-key mechanism). | Create a JWE that B can decrypt. | Creating a JWE does not prove E is the issuer; with public-key encryption, many parties can create a JWE for B. |
| **Signer S** | Signing private key or configured MAC secret. | Sign the exact JWE string; allow parties with the verification key to check the signature without decrypting. | If S does not know or verify the origin of the claims, S's signature does not prove the content was issued by A. |
| **Recipient B** | S's verification key and JWE decryption private key; issuer/audience policy. | Verify outer layer, decrypt inner layer, validate claims, and make authorization decisions. | The decryption key does not identify who created the JWE or who issued the claims. |
| **Intermediary M** | S's signature verification public key and token handling policy. | Verify the outer signature, detect post-signing tampering, and forward the intact token. | Cannot read claims or make authorization decisions based on the encrypted content. |

### 3.2. When the Signer Is the Same as the Issuer

If **A issues the claims, encrypts the JWE, and signs the JWE**, the outer signature can serve as cryptographic proof that A issued that exact JWE object, provided that:

- The signing key is authenticated and bound to A.
- A genuinely created the JWE from claims that A intended to issue.
- The recipient verifies the signature, authenticates the JWE, and validates the claims per the agreed profile.

In this case, B can verify A's signature **before decrypting**. M can verify A's signature without knowing the invoice contents.

### 3.3. When the Signer Is a Gateway Different from the Issuer

Suppose **A creates the claims and encrypts the JWE**, while **G is a gateway that signs the JWE** before forwarding it to B.

B's successful verification of G's signature only proves that **G signed that exact JWE string**. If G did not read or verify the origin of the claims, G's signature does not by itself prove that the claims were actually issued by A.

For B to trust claims stating `iss = A`, the protocol must establish an additional trust relationship, such as:

- G signs only after authenticating A over a channel or mechanism with trustworthy provenance.
- G is explicitly authorized by A to endorse messages on A's behalf.
- B has an independent mechanism to verify the origin of claims from A, such as a signature/MAC inside the JWE.
- B's policy explicitly identifies G as the token issuer authorized to assert those claims, rather than confusing G with A.

Without such a binding, the decrypted `iss` should not be treated as trustworthy merely because the outer JWS has a valid signature.

## 4. Nested JWT Structure: JWS(JWE(claims))

### 4.1. Claims Encrypted Inside the JWE

Example Claims Set:

~~~json
{
  "iss": "https://issuer.example.test",
  "sub": "customer-123",
  "aud": "invoice-api",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000300,
  "scope": "invoice:read",
  "invoice_id": "INV-456"
}
~~~

This is illustrative data. Timestamps are NumericDate, measured in seconds since the Unix epoch. The Claims Set is encrypted as the JWE plaintext.

### 4.2. Inner Layer — JWE

Example JWE protected header:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-B-encryption-02",
  "typ": "invoice-access+jwt"
}
~~~

- **alg:** JWE key management algorithm; for example, RSA-OAEP-256 protects the Content Encryption Key.
- **enc:** content encryption algorithm; for example, A256GCM is AES-256-GCM, providing authenticated encryption.
- **kid:** hint for selecting recipient B's decryption key.
- **typ:** specific JWT type per application profile. The example `invoice-access+jwt` is illustrative, not a mandatory standard value.

JWE Compact Serialization has five parts:

~~~text
BASE64URL(jwe_protected_header).BASE64URL(encrypted_key).BASE64URL(iv).BASE64URL(ciphertext).BASE64URL(authentication_tag)
~~~

In this structure, the JWE plaintext is the JSON Claims Set. Since the plaintext is not another JWT, the JWE header does not need `cty: "JWT"` to indicate a further nesting layer.

### 4.3. Outer Layer — JWS Signing the Entire JWE

Signer S takes the **complete JWE Compact string** and uses it as the JWS payload.

Example JWS protected header:

~~~json
{
  "alg": "ES256",
  "kid": "signer-S-signing-07",
  "cty": "JWT",
  "typ": "invoice-access+jwt"
}
~~~

- **alg:** signing algorithm; for example, ES256.
- **kid:** hint for S's signature verification key, looked up in a configured trusted key set.
- **cty: JWT:** mandatory for Nested JWTs; indicates that the payload contains another JWT, here the JWE.
- **typ:** example token-type identifier for the overall structure. When using explicit typing, `typ` must be present in the innermost JWT containing the Claims Set (in this example, the JWE); the same value can be placed on the outer layer to identify the entire Nested JWT.

JWS Compact Serialization has three parts:

~~~text
BASE64URL(jws_protected_header).BASE64URL(UTF8(jwe_compact_string)).BASE64URL(jws_signature)
~~~

The signature is computed over the JWS Signing Input per JWS rules, covering the encoded protected header and the base64url-encoded payload. Because the payload is the **JWE string**, the signature binds the entire JWE representation.

### 4.4. Two Easily Confused Header Fields

| Header | Placement in Example | Meaning |
|---|---|---|
| `cty: JWT` | Outer JWS | Indicates the JWS payload is another JWT, namely the nested JWE inside. |
| `typ: invoice-access+jwt` | Inner JWE | Identifies the type of JWT containing the Claims Set. When using explicit typing in a Nested JWT, RFC 8725 requires `typ` on the innermost JWT. |
| `typ: invoice-access+jwt` | Outer JWS (optional) | Can be repeated to identify the entire Nested JWT under the same profile. |
| `kid` | Inner JWE | Hint for the recipient's encryption/decryption key. |
| `kid` | Outer JWS | Hint for the signer's signing/verification key. |

**`cty` describes the nested structure**, whereas **`typ` describes the token type**. Neither replaces validating the signature, JWE tag, issuer, or claims.

## 5. Token Creation Workflow: Encrypt First, Sign Second

### Step 1 — Build the Claims Set

The issuer creates minimal claims, specifying audience, lifetime, and permissions. For example, B is allowed to read only invoices within the granted scope.

### Step 2 — Encrypt Claims into a JWE

Encryptor E uses B's public key (or corresponding key configuration) to encrypt the Claims Set. E must use a key management algorithm and content encryption algorithm from the protocol allowlist.

The result is a five-part JWE Compact string. The claims content cannot be read without the appropriate decryption key.

### Step 3 — Sign the JWE String into a JWS

Signer S takes the **entire JWE string** as the payload, builds a JWS protected header with an allowed algorithm and `cty: JWT`, and signs using S's private key (if using asymmetric signatures).

The result is a three-part JWS Compact string. The payload after base64url-decoding must be the exact signed JWE string.

### Issuance Pseudocode

~~~text
function issue_encrypt_then_sign(context):
    issued_at = now_in_unix_seconds()
    claims = {
        iss: context.issuer,
        sub: context.subject,
        aud: "invoice-api",
        iat: issued_at,
        nbf: issued_at,
        exp: issued_at + 300,
        scope: "invoice:read",
        invoice_id: context.invoice_id
    }

    inner_jwe = JWE.encrypt(
        plaintext = UTF8(JSON(claims)),
        recipient_public_key = recipient_B_encryption_public_key,
        protected_header = {
            alg: "RSA-OAEP-256",
            enc: "A256GCM",
            kid: "recipient-B-encryption-02",
            typ: "invoice-access+jwt"
        }
    )

    outer_jws = JWS.sign(
        payload = UTF8(inner_jwe),
        signing_private_key = signer_S_private_key,
        protected_header = {
            alg: "ES256",
            kid: "signer-S-signing-07",
            cty: "JWT",
            typ: "invoice-access+jwt"
        }
    )

    return outer_jws
~~~

This pseudocode illustrates the workflow and is not a specific library API. If signer S differs from issuer A, the application must have explicit delegation/provenance rules before treating S's signature as evidence for claims issued by A.

## 6. Verification Order at the Recipient

With `JWS(JWE(claims))`, recipient B processes **from outside to inside**:

**Inspect and verify JWS → extract JWE payload → decrypt and authenticate JWE → validate Claims Set → make authorization decision.**

~~~mermaid
flowchart TD
    A["Receive Nested JWT: outer JWS"] --> B["Check structure and input limits"]
    B --> C["Check alg, typ, cty policy"]
    C --> D["Select S's key from trusted key set"]
    D --> E["Verify JWS signature"]
    E -->|Invalid| X["Reject token"]
    E -->|Valid| F["Extract payload: JWE string"]
    F --> G["Check JWE format and policy"]
    G --> H["Decrypt and authenticate JWE"]
    H -->|Invalid| X
    H -->|Valid| I["Parse JSON Claims Set"]
    I --> J["Validate iss, sub, aud, exp, nbf, typ, and permissions"]
    J -->|Fail| X
    J -->|Pass| K["Accept per granted permissions"]
~~~

### 6.1. Inspecting the Outer JWS Structure

Before verifying the signature, parse the exact format expected by the endpoint. For JWS Compact, there are three parts separated by two dots.

The protected header can be read prior to verification, but it remains untrusted data. `alg` and `kid` can be used to check against policy and select a key from the configured key set. The header must not be allowed to expand algorithms, pick arbitrary key sources, or alter the expected signer identity.

Input checks should include:

- Valid JWS Compact format or agreed serialization profile.
- Within token size and nesting depth limits.
- `alg` is in the endpoint's allowlist.
- `cty` equals `JWT` when a Nested JWT is required.
- `kid` maps to a verification key in the expected signer's trusted key store.

### 6.2. Verifying the Outer JWS Signature

Use the corresponding verification key to verify the signature over the exact JWS Signing Input. If the signature is invalid, do not proceed to JWE decryption and do not accept the token.

When the signature is valid, the JWS payload is verified as the JWE string signed by signer S. This is also the point where an intermediary can stop if its role is solely to check the signature and forward the token.

**The signature proves only S's identity per the key trust relationship.** If S is a gateway, the signature proves the gateway signed the ciphertext. The recipient may treat claims as issued by A only when A is the signer or when another policy-accepted delegation/origin verification mechanism is in place.

### 6.3. Decrypting and Authenticating the Inner JWE

After the outer JWS is valid, take the verified payload as the JWE string. Verify the JWE format and the allowlist for `alg` and `enc`, then select B's decryption key from the configured key store.

The recipient uses the appropriate private key to decrypt the JWE and **must successfully verify the authentication tag** before using the plaintext. If decryption or tag authentication fails, reject the token.

Even though the outer signature already protected the integrity of the JWE string, the recipient must still validate the JWE according to standard rules. Both cryptographic operations must succeed.

### 6.4. Validating the Claims Set After Decryption

After the JWE is authenticated, parse the plaintext into a JSON Claims Set and validate it per the application profile:

| Condition | What Must Be Verified |
|---|---|
| **Issuer (`iss`)** | Is the issuer on the trusted list? Does the outer signing key belong to that issuer, or is the signer authorized to endorse for the issuer? |
| **Subject (`sub`)** | Does the subject exist and fit the issuer/application context? |
| **Audience (`aud`)** | Was the token issued for the current API/recipient? |
| **Expiration (`exp`)** | Is the token still valid? |
| **Not Before (`nbf`)** | Has the token reached the time when it becomes valid? |
| **Issued At (`iat`)** | Is the issuance timestamp valid and within token age limits? |
| **Token type** | Does `typ` match the profile required by the endpoint? |
| **Scope and resource** | Do the token permissions authorize the action on the specific resource? |
| **Replay** | Is checking `jti`, nonce, or used state needed to prevent replay? |

Accept the token only when every required cryptographic operation and every claim condition passes. A valid signature does not replace audience, expiration, or authorization checks.

### 6.5. Verification Pseudocode

~~~text
function validate_encrypt_then_sign(token, request):
    # Trust policy pre-configured at the recipient
    expected_signer = "trusted-signer-S"
    expected_issuer = "https://issuer.example.test"
    expected_audience = "invoice-api"
    allowed_jws_alg = ["ES256"]
    allowed_jwe_alg = ["RSA-OAEP-256"]
    allowed_jwe_enc = ["A256GCM"]

    # 1. Parse outer JWS; header is unauthenticated
    require_jws_compact_format_and_size_limit(token)
    outer_header = read_untrusted_jws_header(token)
    require_member(outer_header.alg, allowed_jws_alg)
    require_equal(outer_header.cty, "JWT")

    signing_key = find_configured_signing_key(
        signer = expected_signer,
        key_id = outer_header.kid,
        allowed_algorithms = allowed_jws_alg
    )

    # 2. Verify signature before using payload
    inner_jwe = verify_jws_signature_and_get_payload(token, signing_key)

    # 3. Parse inner JWE
    require_jwe_compact_format_and_size_limit(inner_jwe)
    inner_header = read_untrusted_jwe_header(inner_jwe)
    require_member(inner_header.alg, allowed_jwe_alg)
    require_member(inner_header.enc, allowed_jwe_enc)
    require_equal(inner_header.typ, "invoice-access+jwt")

    decryption_key = find_configured_recipient_key(inner_header.kid)

    # Operation must decrypt and fully authenticate the tag
    claims_json = decrypt_and_authenticate_jwe(inner_jwe, decryption_key)
    claims = parse_utf8_json_claims(claims_json)

    # 4. Verify issuer identity and token policy
    require_trusted_issuer(claims.iss, expected_issuer)
    require_signer_authorized_for_issuer(expected_signer, claims.iss)
    require_valid_subject(claims.sub)
    require_expected_audience(claims.aud, expected_audience)
    require_valid_time_window(claims.iat, claims.nbf, claims.exp)
    require_authorized_resource(claims.scope, request.invoice_id)
    require_replay_policy_if_configured(claims.jti)

    return claims
~~~

The line `require_signer_authorized_for_issuer` expresses a **trust-relationship policy**. If signer S is issuer A itself, the check confirms S's key belongs to A. If S is a gateway, delegation rights or an agreed independent provenance mechanism must be verified. Never automatically accept every signer simply because a signature is valid.

## 7. What Can an Intermediary Do Without Decrypting?

This is where encrypt-then-sign differs significantly from sign-then-encrypt.

With an outer JWS, intermediary M can:

- Verify S's signature with a trusted public key without needing a decryption key.
- Detect whether the token was tampered with after signing.
- Identify the signer from the verified key.
- Forward the intact JWS string to the recipient.
- Make certain routing decisions based on authenticated metadata permitted to be visible.

Intermediary M **cannot**:

- Read the claims inside the JWE.
- Independently verify `iss`, `sub`, `aud`, `scope`, or `exp` inside the plaintext.
- Decide which invoice a user is authorized to read.
- Assert that signer S is issuer A unless a trust/delegation relationship exists.

The JWS Compact payload is only base64url-encoded, not encrypted. Observers can decode the JWS representation layer to obtain the JWE string and read the JWE protected header. They cannot extract claims from the ciphertext without the decryption key.

## 8. Comparing Encrypt-Then-Sign with Sign-Then-Encrypt

| Criterion | **Encrypt-then-sign** — `JWS(JWE(claims))` | **Sign-then-encrypt** — `JWE(JWS(claims))` |
|---|---|---|
| Creation order | Encrypt claims → sign JWE. | Sign claims → encrypt JWS. |
| Outer layer | JWS. | JWE. |
| Recipient check order | Verify JWS signature → decrypt/authenticate JWE → validate claims. | Decrypt/authenticate JWE → verify JWS signature → validate claims. |
| Verification without decryption | Outer signature can be verified before decryption. | Inner JWS cannot be verified before decryption. |
| Intermediary inspection | Can verify the signature and signer of the ciphertext. | Cannot see the inner JWS signature without decrypting. |
| Signature metadata | Outer JWS header, algorithm, and signature are observable. | JWS header/signature are inside the ciphertext, concealed by the outer JWE. |
| Claims content | Encrypted in both approaches. | Encrypted in both approaches. |
| Signature semantics | Signature authenticates the exact JWE object; signer may be the issuer or a gateway. | Signature authenticates the inner claims/JWS and is checked by the recipient after decryption. |
| Suitable when | A gateway or multiple parties need to verify the signer without reading the content. | Both claims and the issuer's signature/metadata must be hidden from intermediaries. |

Both approaches are valid nested structures. The choice depends on **who needs to verify what, who is allowed to see metadata, and what relationship the signer has with the issuer**.

### Selection Examples

- **Choose encrypt-then-sign:** A gateway checks an issuing organization's signature before forwarding an encrypted payload to a destination service. The gateway does not need to decrypt, yet still needs to verify the payload was sent by an authorized signer.
- **Choose sign-then-encrypt:** The destination service needs to verify the issuer's signature, while intermediary systems should not see either the issuer's signature or the claims. The outer JWE hides the entire inner JWS.
- **Need to authenticate the original issuer while the signer is a gateway:** You must design an additional authentication/delegation mechanism between the issuer and gateway, or keep an issuer signature/MAC in an inner layer. Do not rely on the gateway's signature as if it were the issuer's signature.

## 9. Risks and Mitigations

| Risk | Why It Happens | How to Handle |
|---|---|---|
| Treating a gateway signature as proof that the issuer created the claims. | The outer JWS only authenticates the signer of the JWE string. | Bind the signer to the issuer or verify the delegation relationship. |
| Trusting `iss` after decryption without provenance checks. | Anyone can craft a JWE for the recipient if B's public key is used. | Verify the signature and signer–issuer relationship per profile. |
| Skipping JWE decryption because the outer signature is valid. | The outer signature does not expose plaintext; claims remain unvalidated. | Require JWE decryption and authentication. |
| Skipping outer signature verification because the JWE tag is valid. | The JWE tag does not uniquely identify who created the ciphertext. | Enforce verification of every cryptographic layer. |
| Accepting token-selected `alg` or `enc`. | Can lead to algorithm confusion or weak configurations. | Pin an algorithm allowlist and bind each key to its exact algorithm. |
| Selecting keys via unvalidated `kid` or fetching arbitrary `jku`/`x5u`. | Can cause key substitution, injection, or SSRF. | Look up keys only from trusted stores; validate/sanitize key IDs. |
| Omitting `cty: JWT` on the outer JWS. | Fails to explicitly describe the nested payload structure. | Require `cty` as specified for Nested JWTs. |
| Not using `typ` for easily confused token types. | Tokens intended for other purposes may be wrongly accepted. | Set explicit `typ` on the innermost JWT and apply separate verification rules. |
| Treating signatures as replay protection. | A signed token can still be replayed intact. | Use short lifetimes, `jti`, nonces, or appropriate replay protection. |
| Using a MAC while claiming unique signer identification. | Any party holding the shared secret can generate a valid MAC. | Distinguish shared-key group authentication from asymmetric signatures with identified keys. |
| Signing, then parsing and re-serializing the JWE before verification. | Changing the payload string can break the signature or cause misinterpretation. | Verify the exact JWS Signing Input and preserve the signed payload verbatim. |
| Logging raw tokens or plaintext. | Tokens can be reused; claims may contain sensitive data. | Minimize logs, redact data, and restrict access permissions. |

[RFC 8725 §2.3](https://www.rfc-editor.org/rfc/rfc8725.html#section-2.3) highlights the risk of implementations decrypting encrypted JWTs without verifying an inner signature. The general rule in §3.3 is that **all cryptographic operations in a Nested JWT must be verified**; if even one operation fails, the entire JWT must be rejected.

## 10. Test Matrix for JWS(JWE(claims))

| Case | Expected Outcome |
|---|---|
| Valid outer JWS, trusted signer; valid JWE; claims match profile. | Accept per granted permissions. |
| Outer JWS signature invalid or tampered with. | Reject before the JWE decryption step. |
| JWS has an `alg` outside the allowlist or `kid` not in the trusted key store. | Reject. |
| Valid JWS, but missing `cty: JWT` per Nested JWT profile. | Reject. |
| JWS payload after verification is not a well-formed JWE. | Reject. |
| JWE has an invalid authentication tag or fails decryption. | Reject after the JWS step. |
| JWE uses an `alg`/`enc` outside the allowlist. | Reject. |
| Valid JWE, but `typ` does not match the token type accepted by the endpoint. | Reject. |
| JWS validly signed by gateway G, but policy does not allow G to represent issuer A. | Reject claims requiring authentication from A. |
| JWS validly signed by issuer A, key bound to A, claims have `iss` other than A. | Reject. |
| Claims have an audience excluding the current recipient. | Reject. |
| Claims are expired or not yet valid. | Reject. |
| Cryptographically valid token, but scope does not permit the operation. | Reject on authorization. |
| Valid token replayed in violation of replay policy. | Reject via replay detection mechanism. |

## 11. Self-Check Questions

1. In `JWS(JWE(claims))`, which layer is verified first and why?
2. Why can an intermediary verify the outer JWS signature without needing the JWE decryption key?
3. What does gateway G's signature on a JWE created by A prove? What still needs to be checked to trust `iss = A`?
4. Why does a valid JWE tag not replace an issuer-authenticating signature?
5. In an encrypt-then-sign structure, which header must contain `cty: JWT`? If explicit typing is used, where must `typ` appear?
6. What metadata can be exposed when JWS is the outer layer?
7. When is encrypt-then-sign more suitable than sign-then-encrypt?

## 12. References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): Nested JWT, `cty`, creating and verifying nested JWTs (§5.2, §7.1–7.2).
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html): JWS Compact Serialization, signature computation, and signature verification (§3, §5).
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516.html): JWE Compact Serialization, encryption, decryption, and message authentication (§3, §5, §7).
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518.html): signing, key management, and content encryption algorithm identifiers.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): signing/encryption combination pitfalls (§2.3), verifying all cryptographic operations (§3.3), issuer/audience checks and explicit typing (§3.8–3.12).
