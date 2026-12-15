# Preventing Protection Layer Bypass or Inner Content Confusion

> **Chapter:** Nested JWTs  
> **Scope:** Security – JSON Web Token (JWT), belonging to module SECURITY_TOKEN_SECURITY_JWT. Applicable to systems using JWT/JOSE in general, independent of programming language and framework.

## 1. Core Risks When Processing Nested JWTs

A Nested JWT can combine multiple JWS and JWE layers. Each layer has a distinct task: signature/MAC protects integrity and authenticates under a trusted key relationship; JWE protects confidentiality and ciphertext integrity through authenticated encryption.

Risk arises when the recipient processes only one layer and **treats the entire token as valid**. For example:

- Decrypting a JWE successfully while skipping the inner JWS signature.
- Verifying an outer JWS successfully while assuming the inner claims were issued by the original issuer, even though the actual signer is a gateway.
- Reading `cty` or `typ` and trusting the content before verifying the layer protecting the header.
- Accepting a single token or a different nesting order when the expected Nested JWT structure fails.
- Parsing a payload as a JSON Claims Set when the payload is actually another JWT.

[RFC 8725 §3.3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.3) requires verifying all cryptographic operations performed on a JWT. If a token has multiple signing and encryption layers, every required operation must succeed. One valid layer does not compensate for another layer being skipped or failing.

**Principle:** define upfront the exact token structure an endpoint accepts; verify each layer in the exact order; use a layer's content only after that layer's cryptographic operation succeeds.

## 2. Understanding the Two Common Structures Properly

### 2.1. Sign-Then-Encrypt — `JWE(JWS(claims))`

Creation flow:

1. Issuer creates the Claims Set.
2. Signer signs the Claims Set into a JWS.
3. Encryptor encrypts the entire JWS into a JWE for the recipient.

Receiving flow:

1. Validate the outer JWE structure and policy.
2. Decrypt and authenticate the JWE.
3. Extract the JWS from the authenticated plaintext.
4. Verify the JWS signature using the trusted signer's key.
5. Validate claims and permissions.

~~~mermaid
flowchart TD
    A["Receive outer JWE"] --> B["Check structure and allowlist"]
    B --> C["Decrypt + authenticate JWE"]
    C -->|Fail| X["Reject"]
    C -->|Success| D["Extract inner JWS"]
    D --> E["Verify JWS signature"]
    E -->|Fail| X
    E -->|Success| F["Validate claims, audience, and permissions"]
    F -->|Fail| X
    F -->|Pass| G["Accept"]
~~~

**The outer JWE layer does not replace the inner JWS signature.** With public-key encryption, any party holding the recipient's public key can create a JWE addressed to that recipient. Successful decryption and tag verification do not by themselves prove the claims were issued by a trusted issuer.

### 2.2. Encrypt-Then-Sign — `JWS(JWE(claims))`

Creation flow:

1. Issuer creates the Claims Set.
2. Encryptor encrypts the claims into a JWE.
3. Signer signs the entire JWE string into a JWS.

Receiving flow:

1. Validate the outer JWS structure and policy.
2. Verify the JWS signature.
3. Extract the JWE from the verified payload.
4. Decrypt and authenticate the JWE.
5. Validate claims and permissions.

~~~mermaid
flowchart TD
    A["Receive outer JWS"] --> B["Check structure and allowlist"]
    B --> C["Verify JWS signature"]
    C -->|Fail| X["Reject"]
    C -->|Success| D["Extract inner JWE"]
    D --> E["Decrypt + authenticate JWE"]
    E -->|Fail| X
    E -->|Success| F["Validate claims, audience, and permissions"]
    F -->|Fail| X
    F -->|Pass| G["Accept"]
~~~

**The outer JWS signature authenticates only the signer of the JWE object.** If the signer is a gateway different from the issuer, that signature does not by itself prove the issuer in the claims issued the content. The recipient must still check the signer–issuer relationship or origin mechanism defined by the contract.

### 2.3. Comparing Verification Order

| Structure | Outer Layer | First Operation | Next Operation |
|---|---|---|---|
| `JWE(JWS(claims))` | JWE | Decrypt and authenticate JWE | Verify JWS signature |
| `JWS(JWE(claims))` | JWS | Verify JWS signature | Decrypt and authenticate JWE |

Do not reverse the order merely to try making a token work. The contract must explicitly specify the outer layer, inner layer, allowed algorithms, and allowed keys.

## 3. Common Ways Protection Layers Are Bypassed

### 3.1. Decrypting JWE and Skipping the Inner JWS

This is a critical flaw with `JWE(JWS(claims))`.

Suppose an API requires tokens signed by issuer A and then encrypted for the API. An attacker can use the API's public key to construct a new JWE containing a Claims Set of their choosing. If the API only decrypts the JWE, checks the tag, and trusts the claims, the forged token may be accepted despite lacking A's signature.

**Prevention:**

- The endpoint must require a JWE containing a JWS per the contract.
- After decrypting and authenticating the JWE, enforce parsing the content into a well-formed JWS.
- Verify the JWS signature with a key bound to a trusted issuer/signer.
- Validate `iss`, `aud`, expiration, and permissions after the signature passes.
- If the JWS is missing, the signature is wrong, or the token type does not match, reject the entire Nested JWT.

### 3.2. Verifying Outer JWS and Skipping the Inner JWE

With `JWS(JWE(claims))`, the outer signature may be valid, yet the payload is still a JWE requiring decryption and authentication.

If the endpoint requires confidential claims and a specific recipient, checking only the outer signature is insufficient. The system has not read the claims and cannot check audience, expiration, or inner permissions. A valid JWS can contain a malformed JWE, an undecryptable JWE, or a JWE encrypted for a different recipient.

**Prevention:**

- After verifying the JWS, verify that the payload is a JWE matching the profile.
- Check `alg`, `enc`, `kid`, and JWE structure against the allowlist.
- Decrypt and verify the authentication tag using an allowed recipient key.
- Parse the Claims Set only after the JWE is fully authenticated.
- Reject if the JWE is invalid, the tag fails, or the plaintext is not a Claims Set per profile.

### 3.3. Trusting a Gateway Signature as the Issuer Signature

In `JWS(JWE(claims))`, the outer signer may be gateway G, while the claims were issued by A.

G's signature proves that G signed that exact JWE string. If G did not verify the origin of the claims or is not delegated by A, that signature does not prove A issued the content.

**Prevention:**

- Identify the expected signer for the outer JWS layer.
- Bind the verification key to the signer's identity.
- If the signer differs from the issuer, check delegation rights or a claims-origin verification mechanism.
- Do not rely solely on the `iss` value in plaintext as proof.
- If proof of the original issuer's signature is needed, preserve that signature in an appropriate layer and verify it per contract.

### 3.4. Bypassing the JWE Authentication Tag

Some decryption APIs may process intermediate data before finishing authentication tag verification. If the application uses plaintext before the tag is validated, unauthenticated data can enter parsers or business logic.

**Prevention:**

- Accept plaintext only from a JWE operation that has completed authentication.
- Do not log, parse claims, perform sensitive routing, or grant permissions based on plaintext before tag verification.
- If a library streams output, ensure the application does not consume the data as trusted plaintext prior to complete authentication.

### 3.5. Checking Only the Outermost Layer

A token may have multiple layers. If the validator verifies only the first layer and stops, all inner-layer protections can be bypassed.

**Prevention:**

- Traverse the structure per contract from outside to inside.
- At each layer, execute the exact JWS or JWE operation.
- When an authenticated layer has `cty: "JWT"`, continue processing the inner JWT.
- Stop only upon reaching the final Claims Set matching the profile.
- Reject if the structure terminates early, has extra layers, or has the wrong type.

## 4. Preventing Inner Content Confusion

### 4.1. cty Indicates an Inner Nested JWT

According to [RFC 7519 §5.2](https://www.rfc-editor.org/rfc/rfc7519.html#section-5.2), when a JWT wraps another JWT due to nested signing or encryption, the JOSE Header of the wrapping layer must contain:

~~~json
{
  "cty": "JWT"
}
~~~

For example:

- With `JWE(JWS(claims))`, the outer JWE has `cty: "JWT"`.
- With `JWS(JWE(claims))`, the outer JWS has `cty: "JWT"`.

After the current layer is authenticated, `cty: "JWT"` tells the validator that the resulting message must be processed as another JWT. It does not mean that message is already valid.

**Do not:**

- Ignore `cty` when the endpoint requires nesting.
- Arbitrarily set `cty` to force a parser to treat JSON as a JWT.
- Trust `cty` before authenticating the layer protecting the header.
- Continue processing if the inner message cannot be parsed into a well-formed JWT.

If the profile does not accept the declared content type, reject rather than guessing.

### 4.2. typ Distinguishes JWT Types

`typ` describes the JWT type per profile. For example:

~~~json
{
  "typ": "billing-access+jwt"
}
~~~

If the system uses explicit typing, the specific `typ` value must be checked on the innermost JWT containing the Claims Set, per [RFC 8725 §3.11](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.11). `typ` may be repeated on the outer layer if the profile needs to identify the overall Nested JWT, yet the outer value must not replace checking the innermost JWT's type.

Distinction:

| Header | Meaning | Usage |
|---|---|---|
| `cty: "JWT"` | The wrapped content is another JWT. | Controls continuing to process the inner layer per contract. |
| `typ: billing-access+jwt` | The JWT belongs to a specific type/profile. | Selects the right verification rules and prevents cross-purpose token confusion. |

Both `cty` and `typ` are JOSE Header Parameters, not claims. They do not replace signatures, authentication tags, or issuer/audience checks.

### 4.3. Do Not Guess Payload Interpretation

A payload can be:

- The final JSON Claims Set.
- A complete JWS Compact string.
- A complete JWE Compact string.
- Other content permitted by the profile.

The validator should not try parsing the same byte sequence in multiple ways until one succeeds. The contract must specify the expected serialization and content type at each layer.

For instance, if after decrypting an outer JWE the profile requires a JWS Compact, yet the plaintext is directly a JSON Claims Set, reject it. Never automatically accept JSON simply because parsing succeeds.

For JWS, verify the signature over the exact JWS Signing Input of the received token. Do not parse the payload and re-serialize JSON before verification, because changing bytes or representation can alter the signed content. After verification succeeds, use only the payload tied to that exact verified JWS.

## 5. Preventing Downgrade and Layer Stripping

**Downgrade** occurs when a system accepts a token form with weaker protection than the endpoint requires. **Layer stripping** occurs when a signing or encryption layer is removed, yet the recipient still accepts the remaining portion.

For example:

| Endpoint Requirement | Downgraded Input | Risk If Accepted |
|---|---|---|
| `JWE(JWS(claims))` | `JWE(claims)` | Skips the inner issuer signature. |
| `JWE(JWS(claims))` | `JWS(claims)` | Bypasses the encryption/confidentiality requirement. |
| `JWS(JWE(claims))` | `JWS(claims)` | Accepts a token missing the required encryption layer. |
| `JWS(JWE(claims))` | `JWE(claims)` | Skips the outer signature and signer identity. |
| `JWE(JWS(claims))` | `JWS(JWE(claims))` | Reverses layer order relative to the contract. |

### 5.1. Use Separate Profiles per Endpoint

Each endpoint should define:

- Accepted serialization.
- Required outer layer.
- Inner layer type and nesting order.
- Allowed algorithms and keys per layer.
- Required `cty` and `typ`.
- Accepted issuer, audience, and permissions.

If a system must support multiple token types, use separate profiles/endpoints or mutually exclusive verification rules. Do not use a single generic verification branch that arbitrarily accepts JWS, JWE, and any nesting style.

[RFC 8725 §3.12](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.12) recommends that JWTs for different purposes have distinct validation rules, preventing one type of JWT from being wrongly accepted in another context.

### 5.2. Do Not Fall Back When a Required Layer Fails

For example, an endpoint requires `JWE(JWS(claims))`. If JWE decryption fails or the plaintext is not a JWS, do not attempt to:

- Parse plaintext as a JSON Claims Set.
- Treat the whole token as a standalone JWS.
- Switch to a `JWS(JWE(...))` structure.
- Ignore the inner layer because the outer layer passed.

Similarly, if an endpoint requires `JWS(JWE(claims))` and the outer signature is valid yet the payload is not a well-formed JWE, reject it.

A failure at any required layer invalidates the entire token.

## 6. Selecting Algorithms and Keys per Layer

Confusing algorithms or keys can cause the validator to verify the wrong object, wrong identity, or wrong purpose.

### 6.1. Independent Allowlists per Layer

For each layer:

- JWS checks `alg` against the signing/MAC allowlist.
- JWE checks both key management `alg` and content encryption `enc`.
- Keys must be compatible with the algorithm and have the right purpose.
- Never automatically switch from asymmetric signatures to MAC.
- Never allow the token to enable unconfigured algorithms or profiles.

### 6.2. Binding kid to Context

`kid` is only a key lookup hint. The same `kid` string can appear across different key stores, so distinguish:

- Outer JWS: outer signer's verification key.
- Inner JWS: inner issuer/signer's verification key.
- Outer JWE: outer-layer recipient's decryption key.
- Inner JWE: decryption key of the recipient corresponding to the inner layer.

Do not use `kid` to dynamically fetch keys from untrusted URLs. Do not use an unverified `iss` as the sole basis for trusting a key. After verifying the signature, check that `iss` matches the identity bound to the key.

### 6.3. Fully Authenticating Every Cryptographic Operation

| Layer | Mandatory Condition |
|---|---|
| JWS | Signature/MAC verification succeeds over the exact JWS Signing Input. |
| JWE | Decryption succeeds and the authentication tag or corresponding integrity mechanism verifies. |
| Nested JWT | Every operation across all layers succeeds; neither inner nor outer layers are skipped. |

Do not use JWE plaintext before authentication finishes. Do not use JWS payload before the signature/MAC is valid. Do not parse the Claims Set to grant permissions before all required layers are verified.

## 7. Validating Claims After Every Layer Passes

Only after verifying each cryptographic layer does the validator check the semantics of the final Claims Set.

| Condition | Question |
|---|---|
| `iss` | Is the issuer on the trusted list and matching the signer or configured delegation relationship? |
| `sub` | Is the subject valid within the issuer's domain? |
| `aud` | Is the token intended for the exact current API/recipient? |
| `exp` | Is the token still valid? |
| `nbf` | Has the token reached its valid start time? |
| `iat` | Is the issuance time valid and within token age limits? |
| `jti` | Are replay checks or used-state checks needed? |
| `typ` | Does the innermost JWT match the type/profile required by the endpoint? |
| Scope/resource | Is the subject authorized to perform the action on the current resource? |

A valid signature does not automatically grant permission. Successful encryption does not prove the issuer. Well-formed claims are also insufficient if audience, expiration, or permissions do not match.

## 8. Pseudocode: Verifying Strictly per Contract Without Layer Bypass

The pseudocode below accepts only one specific profile: `JWE(JWS(claims))`. A `JWS(JWE(claims))` profile requires a separate contract with the corresponding operation order.

~~~text
function validate_signed_then_encrypted(token, policy):
    require_raw_token_size_within_limit(token, policy.max_token_bytes)

    # This endpoint accepts only JWE Compact at the outer layer.
    outer = parse_expected_jwe_compact(token)
    require_allowed_jwe_alg(outer.header.alg, policy.outer_jwe_alg)
    require_allowed_jwe_enc(outer.header.enc, policy.outer_jwe_enc)
    # Header is not yet authenticated: use cty only to validate the fixed profile,
    # not to process or trust the inner content yet.
    require_equal(outer.header.cty, "JWT")

    recipient_key = resolve_recipient_key(
        expected_recipient = policy.recipient,
        kid = outer.header.kid,
        allowed_alg = policy.outer_jwe_alg
    )

    # Do not use plaintext before JWE authentication completes.
    inner_jws_bytes = decrypt_and_authenticate_jwe(outer, recipient_key)
    require_size_within_limit(inner_jws_bytes, policy.inner_token_bytes)

    # Authenticated cty indicates content must be a JWT; profile requires JWS.
    inner_jws = parse_expected_jws_compact(inner_jws_bytes)
    # Inner JWS header remains untrusted until the signature is verified.
    require_allowed_jws_alg(inner_jws.header.alg, policy.inner_jws_alg)
    require_expected_type_if_configured(inner_jws.header.typ, policy.inner_typ)

    signing_key = resolve_trusted_issuer_key(
        expected_issuer = policy.issuer,
        kid = inner_jws.header.kid,
        allowed_alg = policy.inner_jws_alg
    )

    claims = verify_jws_and_parse_claims(inner_jws, signing_key)

    require_equal(claims.iss, policy.issuer)
    require_expected_audience(claims.aud, policy.audience)
    require_valid_time_window(claims.iat, claims.nbf, claims.exp)
    require_expected_subject(claims.sub, policy.subject_rules)
    require_authorized_scope_and_resource(claims, policy.request)

    return claims
~~~

This pseudocode describes the contract, not a specific library API. Another profile must have its own workflow. For example, with `JWS(JWE(claims))`, verify the outer JWS first and then decrypt the inner JWE.

## 9. Test Matrix Against Layer Bypass and Content Confusion

| Case | Expected Outcome |
|---|---|
| Valid outer JWE, valid inner JWS, claims match profile. | Accept per granted permissions. |
| Valid outer JWE, yet plaintext is JSON claims instead of JWS per contract. | Reject. |
| Outer JWE decrypts, yet inner JWS has an invalid signature. | Reject. |
| Invalid JWE authentication tag. | Reject; do not use plaintext. |
| Valid outer JWS, yet payload is not JWE per contract. | Reject. |
| Outer JWS has invalid signature, yet payload is a valid JWE. | Reject; do not decrypt payload. |
| Valid outer JWS signed by a gateway, yet gateway is not authorized for the issuer in claims. | Reject per signer–issuer relationship. |
| Missing `cty: JWT` on wrapping layer per Nested JWT profile. | Reject. |
| `cty: JWT` present, yet inner message cannot parse into a properly serialized JWT. | Reject. |
| `typ` of innermost JWT does not match profile. | Reject. |
| Standalone token sent to an endpoint accepting only Nested JWTs. | Reject; no fallback. |
| Nesting order reversed. | Reject. |
| Algorithm or key of a layer outside allowlist. | Reject at that layer. |
| Valid signature and encryption, yet wrong audience or expired token. | Reject at claims step. |
| An extra nesting layer outside the contract. | Reject. |

## 10. Error Handling and Logging

A failure at one layer must fail the entire token. However, external responses should not expose details that could help an attacker distinguish keys, signatures, or decryption states.

Appropriate practices:

- Return generic authentication errors per the protocol and API policy.
- Record the failing layer type, internal error code, correlation ID, and timestamp.
- Never log raw bearer tokens, keys, CEKs, or sensitive plaintext.
- Restrict log access permissions and retention periods.
- Maintain metrics distinguishing format errors, signature errors, decryption errors, claims errors, and authorization errors without leaking secrets to clients.
- Never automatically try fallbacks or alternate structures on error.

Do not suppress all error visibility in internal observability systems. Enough detail is needed for investigation without exposing cryptographic material or reusable tokens.

## 11. Design Checklist

- [ ] Endpoint explicitly defines the accepted Nested JWT structure.
- [ ] JWS/JWE ordering is fixed and never guessed.
- [ ] Each layer has an algorithm allowlist and purpose-bound keys.
- [ ] `cty: "JWT"` is required on any layer wrapping another JWT.
- [ ] `typ` of the innermost JWT is checked if the profile uses explicit typing.
- [ ] All JWS signatures are verified.
- [ ] All JWEs are decrypted and fully tag-authenticated.
- [ ] Payload/plaintext is never used before its corresponding layer is authenticated.
- [ ] An outer signer is never trusted as the issuer without binding/delegation.
- [ ] No fallback to standalone JWS/JWE or another nesting order.
- [ ] Claims are checked only after all required layers pass.
- [ ] Issuer, audience, expiration, token type, and permissions are verified.
- [ ] Logs do not store raw tokens or sensitive plaintext.

## 12. Self-Check Questions

1. Why is successful JWE decryption insufficient to accept `JWE(JWS(claims))`?
2. In `JWS(JWE(claims))`, what does the outer signature prove and what does it not prove?
3. Why must the JWE authentication tag be verified before using plaintext?
4. What does `cty: "JWT"` indicate? Does it prove the inner JWT is valid?
5. How does `typ` differ from `cty`?
6. Under what circumstances can layer stripping and downgrade happen?
7. Why should an endpoint not automatically fall back to a standalone JWS/JWE?
8. When the signer is a gateway different from the issuer, what additional relationship must be checked?
9. Why does RFC 8725 require verifying all cryptographic operations in a Nested JWT?
10. Why must claims and authorization be checked after all cryptographic layers succeed?

## 13. References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): Nested JWT, `cty`, creating and verifying nested layers (§5.2, §7.1–7.2).
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html): JWS Compact Serialization, protected header, payload, and signature verification.
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516.html): JWE Compact Serialization, decryption, and content authentication.
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518.html): signing, key management, and content encryption algorithms.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): avoiding JWT confusion (§2.3), verifying all cryptographic operations (§3.3), explicit typing (§3.11), and mutually exclusive verification rules (§3.12).
