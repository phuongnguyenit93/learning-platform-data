# Limiting Length, Data Types, and Accepted Header Parameters

## 1. Why Must the JOSE Header Be Controlled?

The JOSE Header is metadata governing how JSON Web Signature (JWS) or JSON Web Encryption (JWE) is processed. It can specify algorithms, keys, certificates, content types, and extensions that directly affect verification or decryption.

In a JWT, the header sits at the beginning of the token and is therefore typically parsed before the signature is verified or the JWE content is decrypted. Hence, header data is **untrusted input**. A token could contain:

- An oversized header or deeply nested JSON designed to exhaust memory/CPU.
- Wrong data types, e.g., alg as an object instead of a string.
- Duplicate parameters causing two parsers to interpret the same token differently.
- Out-of-policy algorithms, keys, or URIs.
- Unsupported extension parameters that nevertheless affect how the token is interpreted.
- Invalid Base64URL or UTF-8 encodings.

Consequently, the recipient must enforce size limits, parse JSON strictly, check data types, and apply parameter allowlists per profile. The goal is to guarantee that every component in the system interprets the exact same header and performs only operations permitted by configuration.

This lesson applies to JOSE/JWT in general, independent of programming language or framework.

## 2. Header Structure in JWS and JWE

### Compact Serialization

JWS Compact has three dot-separated parts:

~~~text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

JWE Compact has five parts:

~~~text
BASE64URL(protected-header)
.
BASE64URL(encrypted-key)
.
BASE64URL(iv)
.
BASE64URL(ciphertext)
.
BASE64URL(authentication-tag)
~~~

The first segment is the protected JOSE Header, Base64URL-encoded from a JSON object. In JWS, the protected header is included in the signing input. In JWE, the protected header is used as Additional Authenticated Data (AAD) per the JWE structure.

### JSON Serialization

JWS JSON Serialization and JWE JSON Serialization can split headers into distinct areas:

- Protected Header: integrity-protected by the JWS signature or JWE authentication tag.
- Unprotected Header: not integrity-protected by the corresponding JOSE layer.
- JWE Per-Recipient Header: metadata specific to an individual recipient.

An application must know which area a parameter resides in. Information deciding algorithm, key, identity, decryption behavior, or payload interpretation must be protected per JOSE rules and the application profile. Never let values in an unprotected header override a protected value or alter trust policy.

Within serializations, header parameter names must not repeat across the effective headers of the same object. If a parameter appears in multiple areas causing conflict, reject rather than arbitrarily picking the first or last value.

## 3. Length and Resource Limits

The JOSE RFCs do not prescribe a universal byte limit for every system and token type. Applications must establish limits matching their protocol, expected token sizes, and operational capacity. Limits must be enforced **before allocating large buffers or performing expensive cryptographic operations**.

Limit tiers to consider:

| Component | Limit to Enforce | Rationale |
| --- | --- | --- |
| Entire token | Maximum bytes before parsing | Prevents oversized request bodies or header tokens |
| Protected header segment | Maximum Base64URL bytes | Bounds data requiring decoding and parsing |
| Decoded JSON header | Byte count, member count, and nesting depth | Prevents oversized JSON or parser DoS |
| Parameter names | Maximum length per profile | Avoids abnormal names or bloated input payloads |
| String values | Maximum length per parameter | E.g., kid, typ, URIs, and extension values |
| x5c/crit arrays | Element count and per-element size | Limits certificate or extension counts |
| JWK | Parameter sizes and member count | Prevents oversized keys or abnormal structures |
| JWE recipients | Maximum recipients in JSON Serialization | Bounds key-selection and decryption work |
| Nested JWT | Maximum nesting layers | Prevents unbounded recursion |
| Processing time | Timeouts for parsing, key fetching, verification, and decryption | Reduces CPU exhaustion and long-held resources |

For example, an internal profile might limit total tokens to 32 KiB, protected headers to 4 KiB, up to 32 header parameters, JSON depth to 8, and up to 4 certificates in x5c. These are **illustrative values**, not RFC-mandated limits. Each system must measure real tokens and set adequate yet controlled bounds.

Do not check string length only after decoding. Bound the raw Base64URL input size first, then bound decoded and parsed sizes. Likewise, response limits when fetching JWKS or certificates must apply both before and after decompression if the HTTP client supports compression.

### Preventing Resource Exhaustion in JWE

If a profile enables the zip parameter to compress plaintext prior to encryption, consider disabling it if unneeded. When compression is enabled:

- Bound the decompressed plaintext size.
- Bound the compression ratio between decompressed and compressed sizes.
- Bound time and memory for decompression.
- Never decompress before the JWE authentication tag verifies successfully.
- Never feed unbounded decompressed output into a JSON parser or application logic.

Successful decryption does not mean the content is safe to process. The payload must still adhere to profile limits and schemas.

## 4. Strict JSON Header Parsing

The protected header in Compact Serialization is a Base64URL-encoded JSON object. After decoding, parse as standard JSON and reject malformed data.

Conditions to verify:

1. Base64URL uses only the JOSE-allowed character set and segments are not truncated.
2. Decoded bytes are valid UTF-8.
3. Top-level JSON must be an object, not an array, string, number, boolean, or null.
4. Reject comments, trailing commas, or non-standard JSON syntax extensions.
5. JSON member names must not be duplicated.
6. Depth, member count, string lengths, and total size are within bounds.
7. Each parameter's data type matches the specification; do not coerce types.
8. Do not normalize parameter names by case-folding.

JOSE Header Parameter names are case-sensitive. For example, alg and ALG are distinct names; ALG does not become alg merely because a parser lowercases keys. Unrecognized names must be handled according to extension and profile rules, never guessed.

### Why Must Duplicate JSON Names Be Rejected?

Example:

~~~json
{
  "alg": "PS256",
  "alg": "none",
  "kid": "issuer-key-01"
}
~~~

One parser might keep the first value, another might keep the last, and another might error. If one component checks PS256 while the verifier reads none, the steps no longer share the same interpretation.

RFC 7515 and RFC 7516 require header parameter names to be unique within their respective header sections. The safe approach is rejecting JSON with duplicate member names during parsing rather than relying on parser behavior.

## 5. Data Types of Common JOSE Header Parameters

Each parameter has its own data type and semantics. Never accept a value merely because it "looks like" a valid one.

| Parameter | JSON Data Type | Example / Notes |
| --- | --- | --- |
| alg | String | JWS algorithm or JWE key management algorithm identifier |
| enc | String | JWE content encryption algorithm identifier |
| typ | String | Object type, e.g., JWT or profile media type |
| cty | String | Payload content type, e.g., JWT in nested JWTs |
| kid | String | Context-scoped key identifier within a key set |
| jku | String | URI referencing a JWKS |
| x5u | String | URI referencing a certificate/certificate chain |
| jwk | Object | A JSON Web Key |
| x5c | Array of strings | Each element is Base64 of a DER certificate |
| x5t | String | Base64URL-encoded SHA-1 certificate thumbprint |
| x5t#S256 | String | Base64URL-encoded SHA-256 certificate thumbprint |
| crit | Array of strings | List of critical extension names |
| b64 | Boolean | Controls whether JWS payload is Base64URL-encoded in signing input |
| zip | String | JWE plaintext compression algorithm identifier |
| epk | Object | JWK representing ephemeral public key in key agreement algorithms |
| apu | String | Base64URL-encoded PartyUInfo in ECDH-ES |
| apv | String | Base64URL-encoded PartyVInfo in ECDH-ES |
| p2s | String | Base64URL-encoded salt in PBES2 |
| p2c | Integer | PBES2 iteration count per algorithm/profile bounds |

The table above lists common parameters, not the entire IANA JOSE Header Parameter Registry. A profile may support only a subset. A new extension or algorithm may define additional parameters and must have its own specification.

### Correct Type Is Necessary but Insufficient

For instance, alg being a string is not enough for acceptance. The value must belong to the allowlist and match the key type. Likewise, x5c being an array still requires each element to Base64-decode into a valid DER certificate; jwk being an object still requires properly structured key parameters.

Numeric fields such as p2c must parse as integers within a safe range—never accept a string "4096", float 4096.0, or out-of-bounds number just because a parser coerces types. Profiles should set min/max bounds per algorithm requirements.

## 6. Per-Parameter Value Validation

### alg and enc

- alg must be a non-empty string in the configured allowlist for the right object type.
- For JWS, alg is the signature/MAC algorithm; for JWE, alg is the key management/agreement algorithm.
- For JWE, enc must be a string in the content encryption algorithm allowlist.
- Never derive allowlists from the header or from library capabilities.
- Bind algorithms to key types and key usages.
- Reject none for tokens used in authentication or authorization unless a specialized protocol explicitly specifies and designs for it.

### typ and cty

- typ and cty must be strings when present.
- Match token type per profile; never accept an arbitrary JWT on every endpoint.
- cty: JWT is appropriate only when the JOSE object's payload is another JWT per nested JWT rules.
- Never treat typ or cty as proof of issuer authentication.

### kid, jku, and x5u

- kid must be a length-bounded string used solely to look up a key in a trusted set.
- Never concatenate kid directly into file paths, SQL queries, or commands.
- jku/x5u must be governed by the issuer's trusted source; never fetch arbitrary URLs from tokens.
- When fetching resources, enforce HTTPS/TLS, hostname, DNS/IP, redirects, timeouts, and response size controls.

### jwk and x5c

- jwk must be a JSON object per JWK; verify kty, required parameters, size, curve, and alg/use/key_ops if present.
- Reject private keys or symmetric secrets in public headers.
- x5c must be an array of Base64 strings of DER certificates; limit count and sizes.
- After parsing certificates, validate PKIX path, trust anchor, issuer/recipient identity, Key Usage, and revocation status per profile.

### crit and b64

- crit must be a non-empty array of unique strings, each present in the same protected header.
- crit and all listed extensions must be integrity-protected.
- If a critical extension is not understood or cannot be processed accurately, reject.
- b64 must be a boolean. When b64=false, it must be listed in crit per RFC 7797 and handled under unencoded JWS payload rules.

## 7. Profile-Based Parameter Allowlists

Do not accept every parameter merely because it appears in the JOSE registry. An endpoint should explicitly define the parameter set suited to its token type and function.

Conceptual profile example for a JWS access token:

~~~yaml
accessTokenJws:
  serialization: compact
  allowedAlgorithms:
    - PS256
  allowedHeaderParameters:
    - alg
    - typ
    - kid
  requiredHeaderParameters:
    - alg
    - typ
  expectedType: at+jwt
  allowCriticalExtensions: false
  maxTokenBytes: 32768
  maxProtectedHeaderBytes: 4096
~~~

This is an illustrative application configuration, not an RFC-mandated schema. If an endpoint uses x5c, jwk, or another extension, add them along with their corresponding validation rules. If an endpoint does not need jku/x5u, omit them from the allowlist.

A JWE profile may need alg, enc, kid, cty, and algorithm parameters such as epk, apu, apv, p2s, p2c. Permit only the exact subset needed for the selected algorithms.

### Unknown Parameters

JOSE is designed to be extensible. Under JWS/JWE rules, unrecognized parameters not marked critical may be ignored. Parameters listed in crit must be understood and processed.

However, an application profile may enforce a stricter policy, such as rejecting any parameter outside an allowlist to reduce differences across implementations. If a profile does so, ensure issuer and receiver agree on the list; never unilaterally drop protocol-required extensions.

Do not confuse "unknown non-critical parameters may be ignored" with "every value in the header is safe." Known parameters must still undergo type, value, protection-location, and context validation.

## 8. Protected and Unprotected Headers: Acceptance Rules

In Compact Serialization, the header is protected. In JSON Serialization, some parameters may reside in unprotected sections per each format's rules. The recipient must define which parameters are allowed where.

Information that should generally be protected when participating in security decisions:

- alg of JWS and alg/enc of JWE.
- kid, jwk, jku, x5c, x5u, x5t, or x5t#S256 when used to select keys or key sources.
- typ/cty when the profile uses them to classify or route processing flows.
- crit and all listed extensions.
- Parameters affecting signing input construction, key management, decryption, or payload interpretation.

If the same parameter appears in both protected and unprotected headers or across multiple header sections, reject under JOSE duplicate rules. Never let a parser merge objects with overwrite semantics where security decisions depend on order.

Header protection does not authenticate the sender's identity if the verification key is not yet trusted. After integrity verification succeeds, still validate the key, issuer, and claims.

## 9. Header Validation Flow Before Processing the Token

General workflow:

1. Select endpoint/profile from trusted configuration.
2. Check raw token size before decoding.
3. Verify segment count and Compact/JSON Serialization structure per profile.
4. Base64URL-decode per JOSE rules; reject invalid character sets or malformed encodings.
5. Strictly parse UTF-8 JSON; require a top-level object and reject duplicate member names.
6. Check sizes, parameter count, JSON depth, data types, and value ranges.
7. Verify parameters belong to the profile's allowlist and reside in the proper protected/unprotected area.
8. Check alg/enc against the allowlist; bind to key type and purpose.
9. Validate crit and fully enforce any listed extensions.
10. Select a key from a trusted source; never let the token arbitrarily choose a key source.
11. Verify JWS signature or authenticate/decrypt JWE.
12. Once the cryptographic layer succeeds, validate issuer, audience, timestamps, token type, and business rules.

~~~mermaid
flowchart TD
    A["Receive untrusted token"] --> B["Bound total token size"]
    B --> C["Verify serialization and Base64URL"]
    C --> D["Strict JSON parsing"]
    D --> E{"No duplicates, valid types and limits?"}
    E -- No --> X["Reject"]
    E -- Yes --> F["Check allowlist and header placement"]
    F --> G{"alg/enc/crit valid?"}
    G -- No --> X
    G -- Yes --> H["Select key from trusted source"]
    H --> I["Verify JWS or authenticate/decrypt JWE"]
    I --> J{"Cryptographic protection valid?"}
    J -- No --> X
    J -- Yes --> K["Validate claims and profile"]
    K --> L{"Claims valid?"}
    L -- No --> X
    L -- Yes --> M["Accept token"]
~~~

### Platform-Independent Pseudocode

~~~text
function validateJoseHeader(token, profile):
    require byteLength(token) <= profile.maxTokenBytes
    parts = parseExpectedSerialization(token, profile.serialization)
    protectedBytes = strictBase64UrlDecode(parts.protectedHeader)
    require byteLength(protectedBytes) <= profile.maxProtectedHeaderBytes

    header = parseUtf8JsonObjectStrictly(
        protectedBytes,
        rejectDuplicateNames = true,
        maxDepth = profile.maxJsonDepth,
        maxMembers = profile.maxHeaderParameters
    )

    require allParameterTypesAreCorrect(header)
    require allParameterValuesWithinLimits(header, profile)
    require headerNamesAreAllowed(header, profile)
    require protectedAndUnprotectedNamesDoNotConflict(parts)
    require algorithmAndKeyPolicyMatch(header, profile)
    require allCriticalExtensionsAreSupported(header, profile)

    return header
~~~

This pseudocode covers structural/header validation. It does not replace signature verification, authentication tags, issuer verification, or claim checks.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Not bounding token/header sizes | Memory exhaustion or parser DoS | Enforce limits before and after decoding |
| Bounding total token size without bounding JSON depth | Parser can be exhausted by deeply nested structures | Bound depth, members, and arrays |
| Accepting duplicate JSON member names | Parser differentials across components | Reject duplicates during parsing |
| Lowercasing parameter names automatically | Alters case-sensitive meanings or creates unintended aliases | Match exact JOSE names |
| Coercing string/number/boolean types | Implementations may interpret values differently | Enforce exact JSON types without coercion |
| Allowing every parameter supported by the library | Processing surface wider than the profile | Use per-endpoint/token-type allowlists |
| Ignoring unknown critical extensions | Misinterprets token relative to issuer | Reject if crit is unsupported |
| Placing security-relevant parameters in unprotected headers | Values can be altered outside cryptographic protection | Require protected header placement per profile |
| Allowing arbitrary alg/enc from tokens | Algorithm confusion or downgrade | Independent allowlist and key binding |
| Fetching jku/x5u without limits | SSRF, large downloads, or spoofed key sources | Trusted sources, network controls, and response limits |
| Failing to limit zip/decompression | Decompression bomb | Disable or bound decompressed size and ratio |
| Parsing headers and granting access before verification | Forged payloads treated as authenticated | Grant access only after full cryptographic and claim validation |

## 11. Test Suite

Suppose an endpoint accepts only JWS Compact access tokens with allowlist alg=PS256, typ=at+jwt, kid as a string, no critical extensions allowed, and a 4 KiB header limit.

| Case | Expected Result |
| --- | --- |
| Valid JSON header, alg/typ match profile, valid signature and claims | **Accept** |
| Token exceeds total size limit | **Reject before parsing** |
| Protected header exceeds byte limit | **Reject before JSON parsing** |
| Decoded header is not valid UTF-8/JSON | **Reject** |
| Top-level JSON is an array or string instead of an object | **Reject** |
| Header contains duplicate alg parameter names | **Reject** |
| Header has alg as an object or number | **Reject** |
| kid is an array/object or exceeds profile length | **Reject** |
| alg is RS256 or none outside allowlist | **Reject** |
| Header contains parameter outside profile's strict allowlist | **Reject** per profile |
| Header contains unknown non-critical parameter and profile allows ignoring | May **proceed** if all other checks pass |
| crit lists an unsupported extension | **Reject** |
| crit is empty array, has duplicate names, or lists missing name | **Reject** |
| crit/extension located only in unprotected header | **Reject** |
| Header has invalid Base64URL characters or truncated segment | **Reject** |
| Deeply nested JSON or excessive members/array elements | **Reject per limits** |
| Valid header but invalid signature | **Reject** |
| Valid header and signature but wrong iss/aud/exp | **Reject** |

Test cases must verify that the parser neither creates an authenticated context nor executes application actions before the signature is verified and claims are validated.

## 12. Key Takeaways

- The JOSE Header is untrusted input until the corresponding cryptographic protection layer is verified.
- Enforce bounds on total token, protected header, JSON depth, parameter count, strings, arrays, JWKs, certificate chains, recipients, and nested JWTs.
- Parse JSON strictly: valid UTF-8, top-level object, no duplicate names, no coercion, and no automatic parameter-name normalization.
- Each parameter has its own data type; validate type, value range, and usage context.
- Use parameter/algorithm allowlists per endpoint and token profile; never expand policy from header data.
- Unknown non-critical parameters may be ignored per JOSE rules, whereas unknown critical extensions must be rejected; profiles may enforce stricter policies.
- Parameters affecting verification, keys, decryption, or payload interpretation must be protected per JOSE rules.
- Grant permissions only after verifying the signature/JWE authentication and validating all claims.

### Standards References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure, header parameters, serialization, and critical extensions.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE structure, protected/unprotected headers, and header parameter handling.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS structure and key metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and parameters.
- [RFC 7797 — JWS Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797): b64 parameter and critical marking.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON syntax and object member names.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT processing by profile and context.
