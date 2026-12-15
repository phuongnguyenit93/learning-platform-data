# `crit` in the JOSE Header and Handling Unsupported Critical Parameters

## 1. Why Does JOSE Need `crit`?

JSON Web Signature (JWS) and JSON Web Encryption (JWE) allow extending the JOSE Header with new parameters. An issuer may use an extension parameter to alter how signatures are created or verified, how content is encrypted or decrypted, or how the payload is interpreted. If a recipient does not understand that parameter yet continues processing the token, the two parties may interpret the exact same token differently.

The **`crit` (Critical)** parameter solves this problem. It lists extension JOSE Header Parameters that the recipient **must understand and process**. If a parameter marked critical is unsupported by the recipient, the JOSE object must be rejected.

For example, a JWS protected header might contain:

```json
{
  "alg": "HS256",
  "b64": false,
  "crit": ["b64"]
}
```

Here, `b64` is an extension defined in RFC 7797. The value `false` changes how the payload participates in the signing input. `crit: ["b64"]` requires the recipient to understand and enforce that exact rule. If the recipient ignores `b64` and handles the payload by default rules, it may verify the wrong bytes or misinterpret the token.

Principle:

> When a JOSE Header Parameter is listed in `crit`, the recipient may proceed only if it supports and accurately enforces the semantics of that parameter.

This lesson applies to JOSE/JWT in general, independent of programming language, framework, or deployment platform.

## 2. Structure and Rules of `crit`

`crit` is a JOSE Header Parameter whose value is an **array of strings**, each naming a JOSE Header Parameter used as a critical extension.

Example:

```json
{
  "alg": "PS256",
  "kid": "issuer-signing-key",
  "custom-mode": "strict",
  "crit": ["custom-mode"]
}
```

This example only illustrates structure. `custom-mode` is not a standard parameter defined by this example; a real protocol must have its own specification detailing its exact meaning, verification, and processing rules.

Core rules under JWS/JWE:

1. The value of `crit` must be an array of header parameter name strings.
2. The array must contain at least one element; never use `crit: []` to signify no critical extensions.
3. Each listed name must be a parameter present in the same JOSE Header.
4. Names in the array must be unique; never list the same parameter multiple times.
5. `crit` itself must not be listed in the array.
6. `crit` and every listed parameter must reside in the **protected header**—that is, integrity-protected by the JWS signature or JWE authentication mechanism.
7. An issuer must not mark a parameter critical unless the issuer itself understands and supports it.
8. A recipient must reject the object if any critical parameter is unknown, unsupported, or cannot be processed per its specification.

`crit` is not a list of "fields to pay attention to" or an optional annotation. It is a compatibility and security contract between the JOSE producer and consumer.

## 3. Scope in JWS and JWE

`crit` is used in both JWS and JWE. The common requirement is understanding all critical extensions and ensuring their integrity protection; specific extensions vary by object type.

| Object | Role of `crit` | Protection Requirement |
| --- | --- | --- |
| JWS Compact | Marks header extensions affecting signature or payload processing | Protected header is included in the signing input |
| JWS JSON Serialization | Marks critical extensions in the JOSE Header | `crit` and listed extensions must reside in the protected header, not solely in the unprotected header |
| JWE Compact | Marks extensions affecting key management, encryption, or payload interpretation | Protected header is authenticated as part of AAD |
| JWE JSON Serialization | Marks critical extensions for the JWE/recipient object per JOSE rules | Critical parameters must be placed in the shared protected header and integrity-authenticated |

In JSON Serialization, an object may have both a protected header and an unprotected header; JWE can also carry per-recipient headers. If an extension listed in `crit` appears only in an unprotected area, the recipient must reject. Never take an unprotected value and treat it as covered by the signature or authentication tag.

In JWS Compact and JWE Compact, the JOSE Header is always the protected header, so parameters listed in `crit` are protected by the corresponding layer.

## 4. Distinguishing Regular Extensions from Critical Extensions

Not every extension parameter needs to be listed in `crit`. The distinction is whether failing to understand the parameter causes the recipient to misprocess the JOSE object.

| Case | Recipient Behavior |
| --- | --- |
| Standard parameter supported by recipient | Process according to the parameter's definition |
| Extension parameter not listed in `crit` | Per general JOSE rules, may be ignored if not understood; application profiles may impose stricter policies |
| Extension parameter listed in `crit` and supported by recipient | Must apply its exact semantics before accepting the object |
| Extension parameter listed in `crit` but unsupported by recipient | Must reject |
| Name listed in `crit` missing from JOSE Header | Must reject |
| `crit` or critical parameter located only in unprotected header | Must reject |

For instance, a header might contain a non-critical extension parameter:

```json
{
  "alg": "PS256",
  "typ": "JWT",
  "display-hint": "compact"
}
```

If `display-hint` is purely a UI hint that does not affect verification or token interpretation, an unsupported recipient may ignore it under general JOSE rules. If that same parameter alters payload interpretation or security decisions, it must be properly specified and marked critical.

Never use `crit` to turn an ad-hoc parameter into a standard. An extension parameter needs a specification defining its name, data type, location, semantics, security impact, creation, and handling.

## 5. Example: The `b64` Extension in JWS

RFC 7797 defines the JWS Header parameter `b64` to control whether the payload is Base64URL-encoded in the JWS Signing Input:

- `b64: true` is the default behavior: the payload is Base64URL-encoded.
- `b64: false` requires using the unencoded payload directly in the signing input.
- When `b64` is `false`, it **must be listed in `crit`**.

Example protected header:

```json
{
  "alg": "PS256",
  "b64": false,
  "crit": ["b64"]
}
```

Why critical marking is needed: a verifier that does not support RFC 7797 would Base64URL-decode or encode the payload by default when constructing the signing input. In doing so, it would verify a different byte sequence than the signer used.

For JWS Compact Serialization, using an unencoded payload also imposes formatting constraints so separator dots do not introduce ambiguity into the Compact structure; an implementation must follow RFC 7797 completely rather than merely reading `b64: false` and doing custom string manipulation. For JSON Serialization and detached payloads, the corresponding RFC rules must likewise be followed.

If a recipient does not support `b64: false`, it must reject any JWS with `crit: ["b64"]`. Never silently ignore `crit`, ignore `b64`, or fall back to default behavior.

## 6. Why Must Critical Parameters Be in the Protected Header?

Suppose a JWS JSON Serialization contains:

```json
{
  "protected": "eyJhbGciOiJQUzI1NiJ9",
  "header": {
    "custom-mode": "strict"
  },
  "payload": "...",
  "signature": "..."
}
```

In this example, `custom-mode` is in the unprotected header. If it affects how verification or payload interpretation works, an intermediary could alter its value without invalidating the JWS signature. Therefore, it is ineligible to serve as a critical extension.

A compliant header must put both `crit` and the listed parameter in the protected header. The JSON illustration below shows the logical structure; the actual Base64URL value of `protected` must be generated from the corresponding JSON header:

```json
{
  "protected": "<BASE64URL({\"alg\":\"PS256\",\"custom-mode\":\"strict\",\"crit\":[\"custom-mode\"]})>",
  "payload": "...",
  "signature": "..."
}
```

In JWE, the protected header is likewise included in the authenticated data of authenticated encryption. If an extension affects decryption or plaintext interpretation, it must be protected per JOSE requirements.

## 7. Safe `crit` Validation Flow

Critical extension validation must run as part of JOSE processing. Headers may be parsed prior to verification to determine structure and algorithm, yet all header values remain untrusted until the signature or authentication tag is validated.

General workflow:

1. **Select trusted profile:** the endpoint or context determines whether to accept JWS or JWE, token type, and algorithm set.
2. **Parse with limits:** check Compact/JSON Serialization structure, enforce size bounds, and reject JSON with duplicate member names or conflicting headers.
3. **Validate `crit`:** if present, require an array of strings, non-empty, unique names, not containing `crit`, and every listed name present in the header.
4. **Verify protected placement:** `crit` and every listed extension must reside in the protected header.
5. **Check support:** every listed name must belong to the set of extensions the implementation actually understands and supports.
6. **Enforce semantics:** verify data type, value, applicability, and processing behavior per each extension's specification.
7. **Verify cryptography:** perform JWS signature verification or JWE decryption/authentication with policy-allowed algorithms and keys.
8. **Validate content and purpose:** after the cryptographic layer succeeds, validate issuer, audience, lifetime, token type, and relevant claims.
9. **Accept or reject:** any unmet critical requirement results in rejecting the entire object.

Decision flow:

```mermaid
flowchart TD
    A["Receive JWS/JWE"] --> B["Select profile and parse header with limits"]
    B --> C{"crit present?"}
    C -- No --> D["Process standard parameters; apply non-critical extension policy"]
    C -- Yes --> E["Check type, non-empty array, unique names"]
    E --> F{"All names exist and none is crit?"}
    F -- No --> X["Reject"]
    F -- Yes --> G{"crit and extensions all protected?"}
    G -- No --> X
    G -- Yes --> H{"Understand and support all extensions?"}
    H -- No --> X
    H -- Yes --> I["Enforce each extension's rules"]
    D --> J["Verify JWS signature or authenticate/decrypt JWE"]
    I --> J
    J --> K{"Cryptographic protection valid?"}
    K -- No --> X
    K -- Yes --> L["Validate claims and token purpose"]
    L --> M{"Profile valid?"}
    M -- No --> X
    M -- Yes --> N["Accept"]
```

For an extension like `b64`, enforcing semantics directly affects how the signing input is constructed before signature verification. Applying extension rules prior to verification serves solely to perform the cryptographic check accurately; never trust the payload or execute application actions until verification succeeds.

## 8. Handling Unsupported Critical Extensions

Suppose an issuer sends:

```json
{
  "alg": "PS256",
  "custom-canonicalization": "mode-2",
  "crit": ["custom-canonicalization"]
}
```

If the recipient does not recognize `custom-canonicalization` or cannot execute the specified canonicalization algorithm, it must **reject the token**. The fact that a generic library can verify the signature does not make the content safe to use: the recipient still does not know the rules under which the data was produced or meant to be interpreted.

Mandatory rejection scenarios:

- `crit` has a non-array-of-strings type, such as a string, number, or object.
- The `crit` array is empty.
- Duplicate parameter names appear in the array.
- The array lists `crit` itself or a name absent from the JOSE Header.
- A listed parameter appears only in an unprotected header or an unprotected per-recipient header.
- The implementation does not understand or support a listed extension.
- An extension's value or data type violates its specification.
- An extension requires an algorithm/serialization combination disallowed by the endpoint.

Do not:

- Ignore `crit` because "the signature is still valid."
- Strip the extension name from the array and continue.
- Ignore just the unknown parameter while accepting the rest.
- Guess semantics based on the extension name.
- Try alternative interpretations until one succeeds.

A **fail-closed** policy is essential: if a critical extension cannot be processed properly, do not accept that JOSE object.

## 9. Designing and Rolling Out New Extensions

An extension marked critical needs a specification clear enough that independent implementations interpret it identically. Extension documentation should define at least:

| Aspect | Question to Answer |
| --- | --- |
| Parameter name | What is the exact JOSE Header Parameter name? |
| Data type | String, boolean, number, array, or object? Are there size/value limits? |
| Location | Which protected header must it reside in? Used in JWS, JWE, or both? |
| Semantics | Which processing step or interpretation does the parameter alter? |
| Critical rule | When is listing the name in `crit` mandatory? |
| Verification | Which conditions must the recipient check before/after the cryptographic step? |
| Compatibility | What is the behavior for implementations that do not support it? |
| Security | Are there downgrade, parser differential, replay, or resource-exhaustion risks? |
| Testing | Are valid and invalid test vectors provided for cross-implementation verification? |

An issuer should only send a critical extension when it knows the recipient supports it, or accepts that legacy consumers will reject it. Rollout can follow stages:

1. Specify and register/govern the parameter name via an appropriate process.
2. Implement support on the recipient side and run compatibility tests.
3. Configure endpoints/profiles to allow the extension.
4. Have the issuer begin placing the parameter in the protected header and listing it in `crit`.
5. Monitor rejection errors and handle incompatible versions.

Avoid sending a critical extension to a heterogeneous group of recipients without knowing their capabilities. Where multiple profiles exist, each profile must explicitly publish its supported extensions.

## 10. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Ignoring `crit` | Recipient may process the token with different semantics than the issuer | Validate and process all listed extensions |
| Accepting an unknown critical extension | Skips critical changes to verification or content | Reject if unsupported |
| `crit` contains a non-existent name | Header is self-contradictory or malformed | Reject |
| Critical extension placed in unprotected header | Value can be altered without breaking cryptographic protection | Require the extension in the protected header |
| Listing `crit` inside the `crit` array | Header violates parameter rules | Reject |
| Allowing empty arrays or duplicate names | Inconsistent parsing and processing | Enforce non-empty array and unique names |
| Checking names only without enforcing extension semantics | Token accepted even though extension rules were not actually applied | Implement full extension semantics |
| Using `crit` as a list of all header parameters | Causes compatibility failures and misuses the parameter | List only extensions the recipient must understand |
| Using different parsers for validation and verification | Parser differentials can yield conflicting interpretations | Parse strictly once; reject duplicate/malformed JSON |
| Checking critical parameters on the outer layer while ignoring inner layers | Nested JWTs may be mishandled | Validate `crit` independently on each JOSE object |

## 11. Test Suite for `crit`

Suppose an implementation supports RFC 7797 `b64` and a specified internal extension `custom-mode`, but does not support `future-mode`.

| Case | Expected Result |
| --- | --- |
| No `crit`, only supported standard parameters used | Process normally per profile |
| `crit: ["b64"]`, `b64: false` in protected header, handled per RFC 7797 | **Accept** if signature and other conditions are valid |
| `crit: ["custom-mode"]`, parameter present and implementation supports specification | **Accept** if remaining steps are valid |
| `crit: ["future-mode"]` unsupported by implementation | **Reject** |
| `crit` is a string instead of an array | **Reject** |
| `crit: []` | **Reject** |
| `crit: ["custom-mode", "custom-mode"]` | **Reject** (duplicate name) |
| `crit: ["crit"]` | **Reject** |
| `crit: ["missing-param"]` when header lacks `missing-param` | **Reject** |
| `crit: ["custom-mode"]` when `custom-mode` is only in unprotected header | **Reject** |
| `crit` only in unprotected header | **Reject** |
| Extension present with wrong type or out-of-range value | **Reject** |
| Valid signature but unsupported critical extension | **Reject** |
| JWE with unsupported critical extension despite valid authentication tag | **Reject** |
| Nested JWE has valid `crit`, but inner JWS has unsupported `crit` | **Reject** when processing inner JWS layer |

Test cases must also ensure rejection occurs before the application uses any claims. A token rejected due to a critical extension must never create an authenticated principal, grant permissions, update session state, or trigger business actions.

## 12. Key Takeaways

- `crit` lists extension JOSE Header Parameters that the recipient **must understand and process**.
- The `crit` array must be a non-empty array of unique strings, each present in the header, and must not contain `crit` itself.
- `crit` and every listed extension must reside in the protected header.
- Failing to understand or support any critical extension requires rejecting the entire JWS/JWE.
- Extension parameters not listed in `crit` may be ignored under general JOSE rules, unless an application profile sets stricter requirements.
- `crit` does not replace verifying signatures, authentication tags, algorithms, keys, issuer, audience, or claims.
- For nested JWTs, check `crit` independently on each JOSE layer; one valid layer does not make another layer automatically valid.

### Standards References

- [RFC 7515 — JSON Web Signature (JWS), Sections 4.1.11 and 5.2](https://www.rfc-editor.org/rfc/rfc7515): Critical Header Parameter and handling unrecognized parameters.
- [RFC 7516 — JSON Web Encryption (JWE), Sections 4.1.13 and 5.2](https://www.rfc-editor.org/rfc/rfc7516): Critical Header Parameter in JWE.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): extensibility rules and related JOSE metadata.
- [RFC 7797 — JSON Web Signature (JWS) Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797): `b64` parameter and critical marking requirement.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): profile-based JWT processing and avoiding interpretation differentials.
