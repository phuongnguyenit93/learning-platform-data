# The Role of cty When Containing an Inner JWT

> **Chapter:** Nested JWTs  
> **Scope:** Security – JSON Web Token (JWT), belonging to module SECURITY_TOKEN_SECURITY_JWT. Applicable to systems using JWT/JOSE in general, independent of programming language or framework.

## 1. What Is cty?

`cty` stands for **Content Type**, a parameter in the JOSE Header used by JWT to describe **the structure of the content inside the JWT**.

When a JWT contains another JWT as a result of nested signing or encryption, the header of the enclosing layer must declare:

```json
{
  "cty": "JWT"
}
```

According to [RFC 7519 §5.2](https://www.rfc-editor.org/rfc/rfc7519.html#section-5.2), when nested signing or encryption is employed, the `cty` parameter **MUST** be present and its value must be `JWT`. The RFC recommends uppercase `JWT` for compatibility with existing implementations. Media type names are case-insensitive, but using the canonical spelling avoids unnecessary discrepancies.

Put simply:

- **Not nesting a JWT:** the content of the final JWS/JWE is a JSON Claims Set; `cty` is not recommended for normal use.
- **Nesting a JWT:** the JWS payload or JWE plaintext is another complete JWT; the enclosing layer's header sets `cty: "JWT"` to declare this.

`cty` is a **JOSE Header Parameter**, not a claim in the Claims Set. It describes the message structure so the recipient knows to continue processing an inner JWT.

## 2. Why Is cty Needed?

A JWT can be represented as a JWS or a JWE:

- JWS Compact Serialization has three parts: protected header, payload, and signature.
- JWE Compact Serialization has five parts: protected header, encrypted key, IV, ciphertext, and authentication tag.

In a Nested JWT, the JWS payload or JWE plaintext can be the serialized string of another JWT. Without this structural hint, the recipient might interpret the content as the final Claims Set when there is actually still a JWT layer left to process.

`cty: "JWT"` resolves this structural ambiguity by signaling:

**After the current layer is verified or decrypted successfully, the resulting content is another JWT. Continue the JWT processing workflow on that content.**

According to the JWT creation steps in [RFC 7519 §7.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-7.1), when performing an additional nested signing or encryption operation, the creator uses the just-created JWS/JWE as the Message and returns to the step of constructing a new JOSE Header with `cty: "JWT"`.

## 3. Where Does cty Go in a Nested JWT?

The practical rule is: **place `cty: "JWT"` in the JOSE Header of the JWT layer whose payload or plaintext is another JWT**.

This placement changes depending on the order of signing and encryption.

### 3.1. Sign-Then-Encrypt — JWE(JWS(claims))

Workflow:

1. Create the Claims Set.
2. Sign the Claims Set into a JWS.
3. Encrypt the entire JWS into a JWE.

The outer JWE contains the inner JWS string, so `cty: "JWT"` resides in the protected header of the **outer JWE**.

```mermaid
flowchart TD
    A["JSON Claims Set"] --> B["Inner JWS"]
    B --> C["Outer JWE"]
    C --> D["JWE Protected Header: cty = JWT"]
    C --> E["Ciphertext contains the entire JWS"]
```

Example JWE header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-encryption-01",
  "cty": "JWT"
}
```

After the recipient decrypts and authenticates the JWE, the resulting plaintext is the JWS. The recipient continues by verifying the JWS before reading and validating the Claims Set.

The inner JWS header does not need `cty: "JWT"` if the payload of that JWS itself is the JSON Claims Set rather than another JWT.

### 3.2. Encrypt-Then-Sign — JWS(JWE(claims))

Workflow:

1. Create the Claims Set.
2. Encrypt the Claims Set into a JWE.
3. Sign the entire JWE string into a JWS.

The outer JWS contains the JWE string in its payload, so `cty: "JWT"` resides in the protected header of the **outer JWS**.

```mermaid
flowchart TD
    A["JSON Claims Set"] --> B["Inner JWE"]
    B --> C["Outer JWS"]
    C --> D["JWS Protected Header: cty = JWT"]
    C --> E["Payload contains the entire JWE"]
```

Example JWS header:

```json
{
  "alg": "ES256",
  "kid": "issuer-signing-01",
  "cty": "JWT"
}
```

After verifying the outer JWS signature, the recipient extracts the payload—which is the JWE string—decrypts and authenticates the JWE, and then validates the Claims Set.

The inner JWE header does not need `cty: "JWT"` if the plaintext of the JWE is the JSON Claims Set.

### 3.3. Placement Quick-Reference Table

| Structure | Outer Layer | Wrapped Content | Header Carrying `cty: "JWT"` |
|---|---|---|---|
| `JWE(JWS(claims))` | JWE | A complete JWS | Outer JWE |
| `JWS(JWE(claims))` | JWS | A complete JWE | Outer JWS |
| `JWE(JWS(JWE(claims)))` | JWE | A complete JWS | Outer JWE and middle JWS |
| Single JWT `JWS(claims)` or `JWE(claims)` | JWS or JWE | JSON Claims Set | `cty` not needed |

With multiple nesting layers, every JWT layer that **wraps another JWT** must describe its nested content with `cty: "JWT"`. The innermost layer whose payload/plaintext is the JSON Claims Set no longer needs `cty` for an inner JWT.

## 4. How Does cty Work Within the Verification Workflow?

`cty` does not replace cryptographic operations. It tells the recipient to process the next structure after the current layer is verified or decrypted successfully.

[RFC 7519 §7.2](https://www.rfc-editor.org/rfc/rfc7519.html#section-7.2) describes the validation procedure recursively:

1. Parse the JOSE Header and determine whether the structure is JWS or JWE.
2. Verify the JWS or authenticate/decrypt the JWE according to the corresponding rules.
3. Obtain the Message from the verified JWS payload or authenticated JWE plaintext.
4. If the header has `cty` equal to `JWT`, treat the Message as another JWT and return to the start of the validation workflow.
5. If `cty: "JWT"` is absent, process the Message as the final content according to the JWT format and application profile.

General diagram:

```mermaid
flowchart TD
    A["Receive current JWT"] --> B["Parse JOSE Header"]
    B --> C["Check policy and format"]
    C --> D{"What is the current layer?"}
    D -->|"JWS"| E["Verify signature"]
    D -->|"JWE"| F["Decrypt and authenticate tag"]
    E --> G["Extract verified payload"]
    F --> H["Extract authenticated plaintext"]
    G --> I["Read cty"]
    H --> I
    I --> J{"cty = JWT?"}
    J -->|"Yes"| K["Message is inner JWT"]
    K --> A
    J -->|"No"| L["Process Claims Set per profile"]
```

**Security order is critical:** never use an unverified payload or plaintext to grant permissions, perform sensitive routing, or execute business actions. The header may be read beforehand to select configuration from an allowlist, yet it remains untrusted data until the corresponding layer is verified.

## 5. How Does cty Differ from typ?

Both parameters reside in the JOSE Header, yet serve two different purposes.

Per RFC 7519 §5.1, `typ` describes the media type of the **entire current JWT** and is optional. When merely indicating that the current object is a JWT, the RFC recommends `JWT`. When distinguishing specific JWT profiles, RFC 8725 recommends explicit typing using a distinct type, such as `invoice-access+jwt`.

| Criterion | `cty` — Content Type | `typ` — Type |
|---|---|---|
| Question answered | What kind of data is the wrapped content? | What type is this complete JWT? |
| Meaning in Nested JWT | Indicates that the payload/plaintext is another JWT. | Identifies the JWT profile or type, e.g., access token or security event token. |
| Value when nesting | Mandatory `JWT` per RFC 7519. | Depends on profile; can use a specific explicit type. |
| Processing role | Tells the recipient to continue processing an inner nested JWT. | Helps the application distinguish token types and apply corresponding verification rules. |
| Interchangeable? | No. | No. |

Example:

```json
{
  "alg": "ES256",
  "cty": "JWT",
  "typ": "invoice-access+jwt"
}
```

In this example:

- `cty: "JWT"` indicates that the current layer's payload is another JWT.
- `typ: "invoice-access+jwt"` indicates the token type per the application's profile.

Do not set `cty` to `invoice-access+jwt` simply to describe an access token type. Under RFC 7519 Nested JWT rules, `cty` must have the value `JWT`.

### 5.1. Placement of typ When Using Explicit Typing

[RFC 8725 §3.11](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.11) recommends explicit typing for new JWT types to reduce the risk of confusion between token types.

When applying explicit typing to a Nested JWT:

- The `typ` header carrying the specific type value **MUST** appear in the innermost JWT, i.e., the JWT whose payload is the Claims Set.
- In some cases, the same `typ` value may also appear on the outer JWT to identify the overall Nested JWT.
- RFC 8725 recommends media types of the form `application/example+jwt`; in the `typ` header value, omitting the `application/` prefix is recommended, e.g., `invoice-access+jwt`.
- `cty` still serves to indicate the nested structure and uses the value `JWT`.

For example, in `JWE(JWS(claims))`, if the JWS is the innermost JWT containing the Claims Set, the explicit `typ` must be placed in that JWS header. The outer JWE sets `cty: "JWT"`; `typ` may be repeated if the profile wishes to identify the outer structure as well.

## 6. Is cty Proof of Trust?

**No.** `cty` is a structural indicator, not a signature, MAC, or encryption mechanism.

A token can declare:

```json
{
  "cty": "JWT"
}
```

yet the payload may still not be a valid JWT. The recipient must verify the outer layer, check that the resulting content is indeed a JWT, and continue validating each layer.

Three tasks must be distinguished:

1. **Structural recognition:** `cty` states that the inner content is a JWT.
2. **Cryptographic authentication:** JWS/JWE protects content via signatures, MACs, or authenticated encryption.
3. **Semantic validation and authorization:** the application checks issuer, audience, lifetime, token type, and permissions.

Successful authentication must never be inferred from `cty` alone. Nor may signature or authentication tag checks be skipped simply because the header declared the expected values.

In JWT Compact Serialization, the JOSE Header appears at the beginning and can be read without decrypting the payload. In JWS, the protected header is bound by the signature; in JWE, the protected header is used as Additional Authenticated Data and is verified during JWE authentication. Even so, before verifying the respective layer, the recipient must still treat the header as untrusted input data.

## 7. How to Handle cty Safely

A validator should pre-define the profile accepted by the endpoint, including nesting structure, algorithms, trusted keys, JWT type, and resource limits.

### 7.1. Validation Rules

- If the endpoint requires a Nested JWT, require `cty: "JWT"` on the enclosing layer matching the expected structure.
- If the endpoint accepts only single JWTs, reject nesting structures not declared in the profile.
- Validate JWS/JWE formatting at every layer; do not merely count dots and conclude the token is valid.
- Verify the JWS signature or decrypt and authenticate the JWE before using that layer's content.
- If `cty` indicates an inner JWT, the post-verification content must parse as a well-formed JWT.
- Continue verifying inner layers until reaching the final Claims Set.
- Enforce an algorithm allowlist independently of the `alg` value supplied in the token.
- Limit token size, nesting depth, and processing time to prevent resource exhaustion.
- Validate `typ`, issuer, audience, expiration, and permissions per the application's profile.

### 7.2. Nesting Handling Pseudocode

This pseudocode illustrates the processing flow and is not tied to a specific library:

```text
function validate_jwt_layer(token, policy, depth):
    require(depth <= policy.max_nesting_depth)
    require(token.size <= policy.max_token_size)

    header = parse_jose_header(token)
    require_header_syntax_is_valid(header)
    require_allowed_parameters_and_algorithms(header, policy)

    if header.cty is present and header.cty != "JWT":
        reject("Unsupported content type")
    if policy.requires_nested_content and header.cty != "JWT":
        reject("Expected Nested JWT")

    if token_is_jws(token):
        message = verify_jws_and_get_payload(token, policy.trusted_signing_keys)
    else if token_is_jwe(token):
        message = decrypt_and_authenticate_jwe(token, policy.recipient_keys)
    else:
        reject("Unsupported JWT representation")

    if header.cty == "JWT":
        inner_jwt = parse_utf8_jwt_message(message)
        return validate_jwt_layer(inner_jwt, policy, depth + 1)

    claims = parse_claims_set(message)
    require_expected_inner_typ(header, claims, policy)
    require_valid_issuer_audience_and_time(claims, policy)
    require_authorized_claims(claims, policy)

    return claims
```

In a real implementation, parsing the final message must follow the exact JWS/JWE payload/plaintext representation rules per the chosen standard and profile. Do not call a JSON parser directly on a message for which `cty` indicates another nested JWT remains.

### 7.3. Handling Anomalous Cases

| Situation | Handling |
|---|---|
| `cty: "JWT"` is present, but payload/plaintext is not a valid JWT. | Reject the token. |
| Endpoint requires nesting, but `cty` is missing. | Reject for non-compliance with the profile. |
| Unnested single JWT self-declares `cty: "JWT"`. | Reject if the inner content is not a well-formed JWT. |
| JWT nests extra layers beyond the limit. | Reject when exceeding the nesting limit. |
| JWS layer has an invalid signature. | Reject immediately; do not continue using the payload. |
| JWE layer decrypts, but authentication tag is invalid. | Reject; do not use the plaintext. |
| Header contains unsupported algorithms or parameters. | Reject per endpoint policy. |
| `cty` uses a value other than `JWT` in a profile requiring a Nested JWT. | Reject; do not guess the content type. |
| `cty` is valid, but `typ`, issuer, or audience is wrong. | Reject per profile and application policy. |

## 8. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing `cty` with the access token type name. | Parser may fail to recognize the Nested JWT structure properly. | Use `cty: "JWT"`; use `typ` for the specific token type. |
| Placing `cty` on the innermost layer instead of the enclosing layer's header. | The layer containing the inner JWT fails to signal the payload/plaintext structure properly. | Place `cty` in the JOSE Header of the JWT that wraps another JWT. |
| Putting `cty` on only one layer when there are multiple nesting operations. | Parser may stop too early or misinterpret a layer's content. | Each time a new JWT wraps a previous JWT, add `cty: "JWT"` to the new JOSE Header. |
| Trusting `cty` before verifying the outer layer. | A forged header can cause misprocessing or resource exhaustion. | Use the structural indicator only after the corresponding layer is verified; beforehand, use it only to validate against a fixed profile. |
| Treating `cty` as proof that the inner content is valid. | A sender can declare `JWT` while sending malformed data. | Parse and fully verify the inner JWT. |
| Skipping signature or JWE tag checks because `cty` is present. | No longer guarantees integrity or cryptographic authentication. | Verify all cryptographic layers per RFC 8725 §3.3. |
| Confusing `typ` and `cty`. | Applies the wrong profile or confuses token type with structure. | Separate the purpose and placement of each header. |
| Allowing unbounded recursive nesting. | Can be exploited to exhaust CPU, memory, or stack. | Set limits on layer count, size, and processing time. |
| Accepting any algorithm simply because `cty` is valid. | Can lead to algorithm confusion. | Fix an algorithm allowlist and bind keys to their intended use. |

## 9. Combined Example

Suppose a system issues a JWT for an invoice API. The claims contain `sub`, `aud`, `exp`, and `scope`.

**Case A — Sign-then-encrypt**

```text
JSON Claims
    ↓ sign
JWS(claims)
    ↓ encrypt
JWE(JWS(claims))
```

The outer JWE header has `cty: "JWT"`, because the JWE plaintext is another JWT (the JWS). After decrypting the JWE, the recipient processes the inner JWS.

**Case B — Encrypt-then-sign**

```text
JSON Claims
    ↓ encrypt
JWE(claims)
    ↓ sign
JWS(JWE(claims))
```

The outer JWS header has `cty: "JWT"`, because the JWS payload is another JWT (the JWE). After verifying the signature, the recipient processes the inner JWE.

Both examples show that `cty` is not tied exclusively to JWS or JWE. It appears in the header of the **enclosing layer**, regardless of whether that layer is a JWS or a JWE.

## 10. Self-Check Questions

1. Is `cty` a header parameter or a claim in a JWT?
2. When does RFC 7519 require `cty`, and what is its required value?
3. With `JWE(JWS(claims))`, which header contains `cty`? Why?
4. With `JWS(JWE(claims))`, which header contains `cty`? Why?
5. When there are three nested JWT layers, on which layers must `cty` be set?
6. How does `cty` differ from `typ`?
7. Why must a parser not trust `cty` before verifying the current layer?
8. After verifying or decrypting a layer with `cty: "JWT"`, what is the next step?
9. Why is it necessary to limit nesting depth even when each layer is structurally valid?

## 11. References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): definition of `cty` (§5.2), Nested JWT creation workflow (§7.1), and recursive validation (§7.2).
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html): JOSE Header and Content Type Header Parameter (§4.1.10).
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516.html): JOSE Header and Content Type Header Parameter (§4.1.11).
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): validating all cryptographic operations (§3.3), explicit typing (§3.11), and separate JWT type validation rules (§3.12).
