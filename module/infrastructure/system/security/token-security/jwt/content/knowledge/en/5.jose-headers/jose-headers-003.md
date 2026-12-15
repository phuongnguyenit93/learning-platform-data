# `cty` in the JOSE Header and Identifying Nested JWT Content

## 1. Why Must Inner JWT Content Be Identified?

A JSON Web Token (JWT) typically carries a Claims Set protected by JSON Web Signature (JWS) or JSON Web Encryption (JWE). In some protocols, one JWT object is placed inside the payload of another JWT. This combination is called a **Nested JWT**.

A common pattern is to sign a JWT first and then encrypt the signed JWT:

- The inner JWT is a JWS, providing a signature so the recipient can verify the issuer and integrity.
- The outer JWT is a JWE, protecting content confidentiality in transit and at rest.

Upon receiving a JWE, the processor needs to know whether the decrypted payload is a regular JSON Claims Set or another JWT requiring further processing. The JOSE Header parameter **`cty` (content type)** is used to describe the type of the inner content. Under JWT rules in RFC 7519, when nested signing or encryption is used and a JWT is carried inside another JWT, `cty` must have the value `JWT`.

Remember: `cty` identifies structural content; it **does not verify signatures, decrypt, confirm the issuer, or grant permissions**. The recipient must authenticate the outer layer before trusting information about the content, then process the inner layer according to its own policy.

## 2. What Is `cty`?

`cty` is the **Content Type** parameter in the JOSE Header, describing the type of content carried in the payload of a JOSE object. JWT uses this parameter to express structure when JWTs are nested.

Example protected header of a JWE containing a JWS:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "recipient-encryption-key"
}
```

Meaning:

- `alg`: key management or key agreement algorithm of the JWE.
- `enc`: content encryption algorithm of the JWE.
- `cty: "JWT"`: the decrypted payload is another JWT.
- `kid`: lookup hint to select a key from the preconfigured trusted key set.

After successfully decrypting and authenticating the JWE, the payload may be a JWS Compact token:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

The inner JWS header might be:

```json
{
  "alg": "PS256",
  "typ": "at+jwt",
  "kid": "issuer-signing-key"
}
```

In this example, `cty` on the JWE layer states that the inner content is a JWT; `typ` on the JWS layer describes the type/profile of that inner JWT. The two fields answer two different questions.

### `cty` Rules in JWT

RFC 7519 specifies:

- When nested signing or nested encryption is **not** used, using `cty` in an ordinary JWT is not recommended.
- When nested signing or encryption is used and a JWT is contained inside another JWT, `cty` **must be present** and its value must be `JWT`.
- Media type names are case-insensitive, though the RFC recommends writing `JWT` in uppercase for compatibility with legacy implementations.

Thus, `cty: "JWT"` is not a mandatory field for every JWT. It has a specific role when the payload is a nested JWT. An application profile may impose additional requirements, but `cty` should not be interpreted under conventions not agreed upon by the participating parties.

## 3. Distinguishing `cty` from `typ`

Both parameters relate to data types, but they describe two different layers:

| Parameter | Question Answered | Examples |
| --- | --- | --- |
| `typ` (*type*) | What type is this **complete JOSE/JWT object**? | `JWT`, `at+jwt`, `dpop+jwt` |
| `cty` (*content type*) | What content type is the **payload inside the JOSE object**? | `JWT` when the payload is another JWT |

Illustration of a nested JWT:

```text
Outer JWE
  typ: outer object type (if specified by profile)
  cty: JWT
  decrypted payload:
    Inner JWS
      typ: at+jwt
      payload: Claims Set
```

In this structure:

- `cty: "JWT"` in the JWE header indicates the payload is another JWT.
- `typ: "at+jwt"` in the JWS header indicates the inner JWT is an access token per the corresponding profile.
- `cty` does not replace `typ`, and `typ` does not indicate whether an inner JWT layer exists.

Never infer that `cty: "JWT"` implies an access token. The inner JWT could be an ID token, access token, security event token, or another profile. The recipient must verify `typ` and the full policy of the inner layer.

## 4. Nested JWT Structures

### 4.1. Sign First, Encrypt Second (JWS Inside JWE)

This is a common structure when both issuer verification and content confidentiality are required:

```mermaid
flowchart TD
    A["JSON Claims Set"] --> B["Create JWS with issuer signing key"]
    B --> C["JWS Compact"]
    C --> D["Encrypt JWS into JWE"]
    D --> E["Send JWE Compact to recipient"]
    E --> F["Recipient authenticates and decrypts JWE"]
    F --> G["Extract inner JWS"]
    G --> H["Verify JWS signature"]
    H --> I["Validate claims and token purpose"]
```

Outer JWE header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "api-recipient-key"
}
```

Inner JWS:

```json
{
  "alg": "PS256",
  "typ": "at+jwt",
  "kid": "issuer-signing-key"
}
```

Processing sequence:

1. The recipient validates the JWE structure and checks `alg`, `enc`, and `kid` against configured policy.
2. The recipient uses the appropriate decryption key to decrypt and verify the integrity authentication of the JWE.
3. Only after the JWE is valid does the recipient trust the outer protected header and interpret `cty: "JWT"`.
4. The decrypted payload must be a well-formed JWT of the format expected by the profile—in this example, a JWS.
5. The recipient verifies the JWS signature using the trusted issuer's public key.
6. After the signature is valid, the recipient validates issuer, audience, lifetime, token type, and authorization rules.

JWE protects confidentiality and ciphertext integrity via authenticated encryption. However, **successful JWE decryption does not by itself prove who issued the token**. In public-key encryption, anyone holding the recipient's public key can create a ciphertext for that recipient. The inner JWS signature provides proof of the signer under a trusted key.

### 4.2. Encrypt First, Sign Second (JWE Inside JWS)

A protocol may also place a JWE inside the payload of a JWS:

```text
Claims Set
  -> encrypt into JWE
  -> sign the JWE object into an outer JWS
  -> send JWS
```

In this structure, the outer signature protects the JWE string itself and allows the recipient to verify the signature before decrypting the inner layer. Because the JWS payload is another JWT, the outer JWS header must use `cty: "JWT"` under nested JWT rules. After verifying the outer signature, the recipient decrypts the inner JWE according to its own policy.

The two orderings have different goals and properties:

| Structure | Recipient Processing | Characteristics |
| --- | --- | --- |
| JWS inside, JWE outside | Decrypt/authenticate JWE first, then verify JWS | The signature sits inside the encryption layer; content and signature are hidden from observers without the decryption key |
| JWE inside, JWS outside | Verify JWS first, then decrypt JWE | Allows verifying the signer before decrypting; the JWE object is signed on the outer layer |

Do not automatically try both orderings to "see which one decodes." Each endpoint or profile must mandate the accepted structure upfront. Auto-detecting structures increases risks of token type confusion, downgrade, and parser differentials across components.

## 5. When Is `cty` Needed?

| Payload Content | Is It a Nested JWT? | How to Handle `cty` |
| --- | --- | --- |
| Regular JSON Claims Set | No | Under general JWT rules, adding `cty` just to say the payload is JSON is not recommended |
| A JWS Compact JWT | Yes | Set `cty: "JWT"` in the outer JWT header |
| A JWE Compact JWT | Yes | Set `cty: "JWT"` in the outer JWT header |
| A JWT nested across multiple JWT layers | Yes | Each layer carrying another JWT must describe its content per structure/profile; define explicit order and depth limits |
| Text, binary data, or non-JWT content | Not a nested JWT | Use another content type only when defined by a specific JOSE protocol and agreed upon by all parties; never fake `JWT` |

Example of a JWE encrypting only a JSON Claims Set:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-key"
}
```

The decrypted payload is JSON containing claims, not another JWS/JWE string. This is not a nested JWT simply because the content is JSON or because the outer object is a JWE. Do not add `cty: "JWT"` in this case.

Conversely, if the header declares `cty: "JWT"` but the authenticated/decrypted payload is not a valid JWT, the recipient must reject it. Never treat `cty` as proof that the payload genuinely has JWT structure.

## 6. Protecting and Trusting `cty`

`cty` lives in the JOSE Header. Its trustworthiness depends on how the header is protected:

- **JWS Compact:** the protected header is part of the signed data. Trust `cty` only after the JWS signature is valid.
- **JWE Compact:** the protected header is included in the JWE Additional Authenticated Data (AAD). Trust `cty` only after decryption and authentication tag verification succeed.
- **JWS/JWE JSON Serialization:** both protected and unprotected headers may exist. If security-relevant processing depends on `cty`, require it to reside in the protected header. Values in the unprotected section can be altered without invalidating the signature or authentication tag.

Never use an unauthenticated `cty` to fetch keys, choose issuers, grant permissions, or perform sensitive actions. The header may be parsed beforehand for syntax checks and routing into a configured profile, but every trust decision must wait until the corresponding cryptographic layer is verified.

Additional rules:

1. Select the expected JWT structure from the trusted endpoint or profile, never arbitrarily based on sender-declared `cty`.
2. Require `cty: "JWT"` on the proper outer layer when the profile uses nested JWTs.
3. After authenticating the outer layer, verify that the payload is actually the JWT representation required by the profile.
4. Verify each layer independently: algorithm, key, issuer, audience, lifetime, and intended use.
5. Reject headers with duplicate/conflicting parameters or unsupported `crit` extensions.
6. Enforce token size limits and nesting depth limits to avoid resource exhaustion or unbounded recursion.

## 7. Processing Flow for JWS Inside JWE

Suppose an API only accepts access tokens signed by a trusted issuer and then encrypted for that API. The profile explicitly mandates:

- The outer layer must be JWE Compact.
- `alg` and `enc` belong to the API's allowlist.
- The JWE's `cty` must be `JWT`.
- The decrypted payload must be JWS Compact.
- The inner JWS must have `typ: "at+jwt"`, with signing algorithm and issuer within policy.

```mermaid
flowchart TD
    A["Receive token at endpoint"] --> B["Select nested JWT profile from trusted config"]
    B --> C["Parse JWE Compact and protected header"]
    C --> D{"alg, enc in allowlist?"}
    D -- No --> X["Reject"]
    D -- Yes --> E["Decrypt and authenticate JWE"]
    E --> F{"Authentication tag valid?"}
    F -- No --> X
    F -- Yes --> G{"cty = JWT?"}
    G -- No --> X
    G -- Yes --> H["Parse payload as JWS per profile"]
    H --> I["Check typ, alg, and trusted signing key"]
    I --> J["Verify JWS signature"]
    J --> K{"Signature valid?"}
    K -- No --> X
    K -- Yes --> L["Validate iss, aud, exp, nbf, and permissions"]
    L --> M{"Claims and purpose valid?"}
    M -- No --> X
    M -- Yes --> N["Accept for the API context"]
```

Pseudocode:

```text
function verifyNestedAccessToken(token, endpoint):
    policy = trustedPolicyFor(endpoint)
    require policy.expectedOuterFormat == "JWE-Compact"

    outer = parseJweCompactWithLimits(token)
    outerHeader = outer.protectedHeader
    require outerHeader.alg in policy.allowedKeyManagementAlgorithms
    require outerHeader.enc in policy.allowedContentEncryptionAlgorithms

    recipientKey = selectConfiguredRecipientKey(policy, outerHeader.kid)
    require recipientKey matches outerHeader.alg

    innerToken = decryptAndAuthenticateJwe(outer, recipientKey)
    require jweAuthenticationSucceeded
    require outerHeader.cty == "JWT"

    require innerToken is an allowed JWS Compact representation
    inner = parseJwsCompactWithLimits(innerToken)
    innerHeader = inner.protectedHeader
    require innerHeader.typ == policy.expectedInnerType
    require innerHeader.alg in policy.allowedSignatureAlgorithms

    signingKey = selectTrustedIssuerKey(policy, innerHeader.kid)
    require signingKey matches innerHeader.alg
    claims = verifyJwsSignature(inner, signingKey)
    require signatureVerificationSucceeded

    require claims.iss == policy.expectedIssuer
    require claims.aud contains policy.expectedAudience
    require timeClaimsAreValid(claims)
    require accessTokenClaimsMatchPolicy(claims)
    return claims
```

This pseudocode expresses security conditions, not a specific library API. Parsing the protected header may occur before authentication to validate syntax and select a key from the configured set; neither header contents nor payload may be trusted until the corresponding cryptographic step succeeds.

## 8. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Treating `cty: "JWT"` as proof of a valid payload | Sender can declare a false content type or send non-JWT data | Authenticate the outer layer, then validate the actual format and content |
| Omitting `cty` in a nested JWT profile | Structure is misidentified or payload layers are mishandled | Require `cty: "JWT"` per RFC 7519 when using nested JWTs |
| Placing `cty` in an unprotected header while still trusting it | Value can be altered without breaking cryptographic protection | Place `cty` in the protected header when processing relies on it |
| Using `typ` instead of `cty` | Confusing outer object type with inner content type | Validate the right field on the right layer |
| Assuming JWE decryption proves the issuer | Mistakenly accepting data encrypted for the recipient by someone else | Verify the inner JWS signature or the profile's issuer authentication mechanism |
| Auto-detecting JWS/JWE and nesting order | Creates ambiguous processing paths, risking downgrade or implementation differences | Mandate a single structure per endpoint/profile |
| Verifying only the outer layer | Inner JWT claims or signature may go unchecked | Fully verify every layer before trusting claims |
| Failing to limit depth and size | Potential memory, CPU, or stack exhaustion | Enforce limits on token size, nesting depth, and processing time |
| Accepting the inner JWT without checking purpose | ID tokens, refresh tokens, or proof tokens may be misused as access tokens | Check `typ`, issuer, audience, and claims per profile |

## 9. Test Suite for Nested JWTs

Suppose an endpoint only accepts JWS inside JWE, `cty: "JWT"`, with the JWE encrypted for the endpoint and the JWS signed by a configured issuer.

| Case | Expected Result |
| --- | --- |
| Valid JWE, valid auth tag, `cty: "JWT"`, payload is valid JWS, claims match profile | **Accept** |
| JWE missing `cty` | **Reject** (violates nested JWT profile) |
| JWE with `cty` other than `JWT` | **Reject** |
| `cty: "JWT"` but decrypted payload is directly a JSON Claims Set | **Reject** (structure mismatch) |
| JWE with invalid authentication tag | **Reject** before processing inner payload |
| JWE using `alg` or `enc` outside allowlist | **Reject** |
| Valid JWE but malformed inner JWS | **Reject** |
| Inner JWS with invalid signature or untrusted key | **Reject** |
| Valid JWS but `typ` is ID token rather than access token | **Reject** |
| Valid JWS but wrong issuer, wrong audience, or expired | **Reject** |
| `cty` appears only in unprotected header when profile requires protected header | **Reject** |
| Token nested deeper than configured limit | **Reject** |
| Endpoint expecting JWE containing JWS receives JWS containing JWE | **Reject** |

Also test cases where each individual layer is valid on its own but combined in the wrong order. A valid JWS and a valid JWE do not guarantee that their combined structure fits the endpoint.

## 10. Key Takeaways

- `cty` describes the **payload content type** of a JOSE object; `typ` describes the complete JOSE/JWT object type.
- Under RFC 7519 JWT rules, when nested signing/encryption is used and a JWT resides inside another JWT, `cty` must have the value `JWT`.
- `cty: "JWT"` only signals the expected structure; the recipient must still verify that the payload is genuinely a valid JWT.
- For JWS inside JWE, the recipient authenticates/decrypts the JWE first and then verifies the inner JWS signature.
- Successful JWE decryption does not by itself prove issuer identity; signature verification or another issuer authentication mechanism is a separate step.
- Trust `cty` only after the corresponding protection layer succeeds; if security decisions depend on `cty`, place it in the protected header.
- Each layer requires its own policy for algorithms, keys, issuer, audience, lifetime, and intended use; enforce nesting depth limits.

### Standards References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): protected header, payload, and signature verification.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE structure, protected header, AAD, and content authentication.
- [RFC 7519 — JSON Web Token (JWT), Sections 5.2 and 7.2](https://www.rfc-editor.org/rfc/rfc7519): meaning of `cty`, nested JWTs, and verification procedure.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): separating JWT types and context-aware verification.
