# Size Limits and Safe Parsing

## 1. Why Is This a Security Step, Not Just String Handling?

In systems using **JSON Web Tokens (JWT)**, tokens travel from a browser, client application, or another service into a trusted processing boundary. Before the signature is verified or the encrypted content is checked, the entire JWT string is **externally supplied data**. An attacker can control the length, number of segments, Base64URL content, JSON, JOSE header, and values used for key lookup.

Two risk categories emerge right at ingestion:

1. **Resource exhaustion (denial of service):** overly long tokens, deeply nested JSON, massive arrays, expanding decompressed data, multi-layered nested JWTs, or repeated key lookup requests consume CPU, memory, network, and processing time.
2. **Ambiguous parsing:** overly permissive decoders, duplicate JSON property names, wrong data types, inconsistent string normalization, or differing interpretations of JOSE headers can cause component A to accept data that component B interprets differently.

The goal of this lesson in the **Token Verification** chapter is to design a JWT input layer with **clear resource bounds**, **strict syntax handling**, **predictable outcomes**, and **safe rejection capabilities**. The content applies to JWTs in general, independent of programming language, framework, or authentication product.

> **Core principle:** Successful parsing only proves the data can be read in a given format; it does **not** prove the signature is valid, the issuer is trusted, the token is still active, or the caller has access permission.

## 2. Understanding the Exact Structure to Ingest

JWTs are based on the JOSE suite of standards. Two common Compact Serialization forms:

| Form | Structure | Key points |
| --- | --- | --- |
| **JWS Compact** – signed content | `protected-header.payload.signature` | Typically has **3 parts** separated by dots; the JWT header and payload are Base64URL-encoded |
| **JWE Compact** – encrypted content | `protected-header.encrypted-key.iv.ciphertext.tag` | Has **5 parts**; must decrypt and authenticate cryptographic protection before reading plaintext |

Where:

- **Protected header** is JSON protected by the corresponding cryptographic mechanism, yet still must be **preliminarily read as untrusted data** to determine how to verify.
- **Payload** of a JWS contains the JWT Claims Set, or inner nested content per the selected contract.
- **Signature** or **authentication tag** is the cryptographic proof to check; having three or five parts does not speak to the correctness of that proof.
- **Nested JWT** may contain another JOSE object inside; each layer incurs additional cost and must be subject to both per-layer and overall limits.

Classifying by part count is only an **early, cheap syntax check**. Do not use a three-part JWS parser to handle a five-part JWE; nor should you attempt to repair malformed tokens and continue.

For RFC 7519-compliant JWTs, the JWS **unencoded payload** variant using `b64=false` is disallowed: RFC 7797 forbids using that option with JWTs. For environments accepting only JWT Compact, out-of-contract JOSE JSON Serialization forms must be rejected immediately.

## 3. Defining Trust Boundaries and the Inspection Flow

~~~mermaid
flowchart TD
    A["Receive data from request"] --> B{"Token source valid and unambiguous?"}
    B -- "No" --> X["Reject safely"]
    B -- "Yes" --> C{"String length and part count within limits?"}
    C -- "No" --> X
    C -- "Yes" --> D["Bounded Base64URL decode"]
    D --> E{"JOSE header is valid, unambiguous JSON?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Header and token type allowed by policy?"}
    F -- "No" --> X
    F -- "Yes" --> G["Verify signature or authenticated decrypt"]
    G --> H{"Cryptographic proof valid?"}
    H -- "No" --> X
    H -- "Yes" --> I["Bounded decode/parse of claims or nested content"]
    I --> J{"Structure, data types, size, and depth valid?"}
    J -- "No" --> X
    J -- "Yes" --> K["Check issuer, audience, time, and token contract"]
    K --> L{"Validation policy passed?"}
    L -- "No" --> X
    L -- "Yes" --> M["Return verified claims/token context"]
~~~

This flow describes the logical stages. A library may pre-read certain fields to perform cryptography, but **no component may use unverified claims to grant identity or permissions**. For JWE, plaintext size checks, decompression, and claims parsing occur only after cryptographic protection is successfully authenticated. For JWS, preserve the original signed octets for signature verification; do not reconstruct JSON and feed the reconstructed string into cryptographic verification.

## 4. Establishing Multi-Layer Size Budgets

Do not rely solely on a single limit for the entire HTTP header. After Base64URL decoding, JWE decryption, or decompression, sizes and processing costs can change. **Multiple budgets** must be managed concurrently.

| Control layer | Target to bound | Effect |
| --- | --- | --- |
| Network input | Header, cookie, request size, and number of token-carrying fields | Stops oversized requests before entering the verifier |
| Raw JWT string | Total bytes/characters, number of parts, length of each part | Blocks abnormal tokens before allocating decode buffers |
| JOSE header | Bytes after Base64URL decode, JSON depth, field count, and value lengths | Restricts manipulation of algorithms, keys, and parser overload |
| JWS payload or JWE plaintext | Data size after decoding/decryption | Prevents processing oversized claims or nested data |
| Decompressed data | Output bytes, expansion ratio, CPU/time | Prevents **decompression bombs** if the profile allows compression |
| JSON structure | Depth, property count, string length, array element count, number magnitude | Prevents deep nesting, memory exhaustion, and type discrepancies |
| Nested JWT | Layer count, total data volume, cumulative processing time | Prevents infinite recursion or excessive layering |
| Verification and key lookup | Number of key attempts, JWKS refresh count, time, and concurrency | Blocks excessive CPU, network, or key-store consumption |

### 4.1. Example Deployment Budget

The values below **only illustrate how to configure limits**, not mandatory limits imposed by the JWT specification. They must be tuned to actual token sizes, compatibility requirements, and infrastructure capacity.

~~~yaml
validationInputBudget:
  maxCompactTokenBytes: 16384
  maxDecodedProtectedHeaderBytes: 2048
  maxDecodedClaimsOrPlaintextBytes: 12288
  maxJsonDepth: 16
  maxJsonPropertiesPerObject: 64
  maxJsonArrayElements: 128
  maxJsonStringBytes: 4096
  maxNestedJoseLayers: 2
  compressionAllowed: false
  maxTrustedKeyCandidatesPerToken: 3
~~~

This is an application-specific policy example, **not standard parameter names**. Real tokens may require smaller or larger limits. For example, an access token for a simple API can usually be kept very short, while a JWE or a token carrying embedded evidence may need larger capacity. If relaxing limits, measure the impact on gateways, proxies, memory, signature verification rate, and attack scenarios.

Implementation rules:

1. **Reject before allocating:** check input length before `split`, Base64URL decoding, JSON parsing, decryption, or costly signature verification.
2. **Bound by bytes:** do not rely solely on Unicode character counts because different strings occupy different numbers of bytes. For JWT Compact, segments must strictly follow the Base64URL alphabet; out-of-format octets must be rejected.
3. **Bound each segment:** a string with a valid total length can still contain an oversized protected header or an abnormal payload.
4. **Bound before and after transformations:** Base64URL data decodes to bytes; plaintext after decryption and especially after decompression must be re-checked against dedicated limits.
5. **Align across layers:** reverse proxies, API gateways, and verification services must have compatible limits. One layer accepting an oversized input may expend substantial resources before a downstream layer rejects it.

In addition to length, control **concurrent requests, timeouts, key fetches, key attempt counts, and cryptographic work per request**. For example, a token with an unknown `kid` must not trigger an unbounded JWKS fetch per request.

### 4.2. Size Limits Are a Contract with Controlled Exceptions

Limits that are too small can block legitimate tokens after an issuer adds claims; limits that are too large expand the DoS surface. A sustainable design approach is:

- Measure valid token size distributions at integration points.
- Prefer issuing minimal tokens, avoiding embedding profile data or overly long permission lists unless necessary.
- Configure limits by **token type and endpoint**, rather than applying one huge threshold everywhere.
- Define who may change limits, how compatibility is tested, and how limit-exceeded rejections are monitored.

Never automatically **truncate** an oversized JWT to attempt parsing. Truncating bytes alters the message and can cause ambiguous behavior; inputs exceeding policy must be rejected intact.

## 5. Strictly Ingesting Tokens from HTTP or Other Transport Channels

A system may receive JWTs via `Authorization: Bearer <token>`, cookies, or a defined channel. The extraction step must have rules independent of JWT parsing:

- **Accept only from configured locations.** Do not silently extract tokens from URLs, bodies, or cookies when an endpoint only supports the Authorization header.
- **Block ambiguous inputs.** Multiple `Authorization` headers, multiple bearer values, duplicate cookie names, or tokens simultaneously present in two sources must have clear handling rules; the safe choice is usually to reject.
- **Parse the token-bearing syntax accurately.** Do not search for `Bearer` arbitrarily inside a header and slice whatever follows; validate the scheme name, delimiter, whitespace, control characters, and empty strings per the HTTP contract.
- **Do not auto-repair suspicious data.** Do not strip unexpected characters, join split segments, ignore line breaks, or repeatedly decode to make a token "look valid."
- **Use a secure transport channel.** TLS helps protect bearer tokens; do not put tokens in URLs because they easily end up in history, logs, referrers, or monitoring systems.

Example input that should be rejected before reaching the JOSE parser:

~~~http
Authorization: Bearer token-A
Authorization: Bearer token-B
~~~

If two infrastructure layers handle duplicate headers differently (one takes the first value, the other takes the last), the system can reach conflicting decisions. A consistent extraction policy prevents this.

## 6. Validating Compact Serialization and Base64URL

Once **one** JWT string is obtained and passes overall size limits, validate its representation.

### 6.1. Part Count and Characters

For JWS Compact, there must be exactly **3** parts; for JWE Compact, **5** parts. The number of dots must correspond to the permitted form. Mandatory parts must be non-empty. Some JWE parts such as `encrypted-key` can be empty depending on the specific key management algorithm, so a blanket "all parts non-empty" rule must not be applied to all JWEs.

For Base64URL-encoded parts:

- Accept only the alphabet corresponding to Base64URL and JOSE encoding rules; do not arbitrarily accept `+`, `/`, spaces, newlines, or other Base64 variants.
- Reject `=` padding if the profile uses unpadded JOSE Base64URL.
- Check for invalid lengths—for example, a Base64URL string whose length has remainder **1 modulo 4** cannot be validly decoded.
- Use a **strict** decoder that does not silently skip invalid characters; when canonical representation guarantees are needed, re-encode decoded bytes to detect non-canonical representations.
- Preserve the original string and exact signed octets. Do not decode and re-encode the protected header/payload to construct a new signing input when verifying JWS.

A valid part count and valid Base64URL are **not sufficient** to accept a JWT. They are only necessary conditions for the parser to operate safely.

### 6.2. Bounding Each Segment Before Decoding

Because Base64URL increases representation length, compute or estimate output size before allocating buffers. When an encoded segment is already too long, reject before decoding; after decoding, still check actual byte length against content limits.

For JWE, evaluate the sizes of `encrypted-key`, `iv`, `ciphertext`, and `tag` individually per allowed algorithm. Do not evaluate ciphertext as JSON, and do not attempt to read claims from an unauthenticated ciphertext string.

## 7. Safe JOSE Header Parsing

The JOSE header determines how the token is verified, yet fields in the header remain **untrusted until the cryptographic mechanism succeeds**. The parser must check:

1. The protected header decodes to a **valid JSON object** using valid UTF-8; not an array, number, or JSON string.
2. No duplicate property names. For instance, two `alg` keys could cause a first parser to pick the first value and a second parser to pick the last.
3. Each field has the right type: `alg`, `kid`, `typ`, and `cty` are typically strings; `crit` is an array of field names per JOSE rules. Bound string lengths and element counts.
4. Reject unrecognized or disallowed `crit` parameters. Critical parameters must be processed according to specification, not merely stored for display.
5. `alg` is in the **predefined** algorithm list for the endpoint and issuer; do not let the token dictate policy.
6. `kid` is used only to look up in the **trusted key set bound to the issuer**; bound its length and do not turn `kid` into an uncontrolled file path, query, or URL.

Example of a dangerous header due to duplicate properties:

~~~json
{
  "alg": "RS256",
  "kid": "trusted-key",
  "alg": "none"
}
~~~

Even if a JSON library allows duplicate keys, the application should **reject** them to avoid processing discrepancies across components. With `alg: none`, an API requiring signed JWTs must reject it by policy. Do not allow switching from asymmetric verification to HMAC simply because `alg` declares a different algorithm.

Fields that can lead to external resource access such as `jku` or `x5u` must not cause the verifier to automatically fetch a URL in the token. If a profile genuinely uses them, there must be a trusted source, allowlist, network controls, response size limits, and dedicated caching. Likewise, a `jwk` key embedded in the header does not automatically become a trusted key.

The `typ` (token type) and `cty` (nested content type) fields must also be bound to the actual profile. When the system specifies that an endpoint only accepts JWT access tokens, the distinction between access tokens and ID tokens cannot be ignored.

## 8. Parsing the JSON Claims Set Without Ambiguous Interpretation

For **JWS**, the library verifies the signature over the original JWS content; only after the signature is valid are claims used as trusted input. For **JWE**, decryption and authentication must occur before parsing plaintext, followed by nested token handling if required by the contract.

### 8.1. Structure and Data Types

The JWT Claims Set must be a **JSON object**. Apply a JSON parser with resource limits and explicit policy:

- Reject invalid JSON: missing closing delimiters, invalid control characters, invalid escapes, trailing data after the object, or invalid UTF-8.
- Reject duplicate property names; do not rely on "first key wins" or "last key wins" rules.
- Bound object/array depth, property count per object, array element count, and string sizes.
- Do not automatically coerce strings to numbers, booleans, or vice versa. Claims must be type-checked against the standard and profile.
- Reject non-finite numbers or numbers not safely representable in the chosen data type, and detect overflow during time calculations.
- Do not silently truncate oversized strings or arrays and treat the result as the original claim.

Example of wrong types:

~~~json
{
  "iss": "https://issuer.example.org/",
  "aud": {"service": "payments"},
  "exp": "1893456000",
  "sub": ["user-123"]
}
~~~

Under a standard JWT contract, `aud` must be a **string or array of strings**, `exp` a **JSON number** per NumericDate, and `sub` a **string**. A parser might read the JSON above, but the verifier must reject it due to invalid data types. NumericDate is seconds since the Unix epoch and **may include a fractional part**; it must not be assumed to be milliseconds or coerced from a string.

### 8.2. Consistent Interpretation Across Services

Components processing the same JWT must agree on:

- UTF-8 decoder and rules for rejecting invalid bytes.
- Detection of duplicate JSON keys and overly deep structures.
- Handling of claim names and string values: avoid speculative Unicode normalization, case folding, or adding/stripping `/` in URLs.
- Validation rules for `iss`, `aud`, `sub`, `exp`, `nbf`, `iat`, and profile-specific claims.
- Representation of large numbers, floating-point numbers, negative numbers, and clock limits.

A JWT can be **parsed** validly yet still be **rejected** for having the wrong issuer, audience, timestamp, or intended purpose. Syntax checking, cryptographic verification, and claims validation are sequential steps with distinct responsibilities.

## 9. Specifics of JWE, Compressed Data, and Nested JWTs

### 9.1. Do Not Process Plaintext Before Authenticating Encryption Protection

A JWE may use authenticated encryption to protect content. The recipient must verify the allowed algorithm and key, successfully authenticate the cryptographic protection, and only then use the plaintext. Depending on the contract, plaintext may be a Claims Set or a nested JWS/JWE; successful encryption **does not automatically prove the issuer** if multiple parties can produce valid ciphertext.

For large JWE inputs, enforce bounds on ciphertext and auxiliary parts **before** decryption; then enforce bounds on plaintext **before** parsing or processing nested layers.

### 9.2. Preventing Decompression Bombs

JOSE defines a `zip` parameter for certain JWE cases. Small compressed data can expand enormously after decompression. The safe policy is **not to enable decompression unless necessary**.

If an integration requires enabling compression:

1. Accept only `zip` values allowed by the profile, and process only after the header is protected and checked per JOSE rules.
2. Enforce a **decompressor output byte limit**; abort immediately when exceeded rather than decompressing everything first and measuring afterward.
3. Enforce CPU/time budgets and optionally expansion-ratio limits; bounding output bytes is the most critical condition.
4. After decompression, re-apply size limits, JSON depth limits, and nested-layer processing limits.

### 9.3. Limiting Nesting Depth

For example, a signed JWT can be encrypted into a JWE; after decryption, the recipient must verify the inner JWS according to policy. Do not let self-declared `cty: JWT` content trigger unbounded recursive processing.

The design should enforce limits on **maximum JOSE layers**, **total bytes processed across layers**, and **time budget**. Each layer must be individually checked for serialization type, algorithm, key, syntax, and cryptographic proof. When a limit is exceeded, reject the entire token.

## 10. Pseudocode for Ingestion and Parsing

The following code illustrates **logical steps** in a language-neutral manner. Base64URL, JSON, and JWS/JWE functions must come from maintained standard libraries configured for strict handling.

~~~text
function acceptJwtFromRequest(request, endpointPolicy):
    rawToken = extractExactlyOneAllowedToken(request)
    require rawToken exists
    require byteLength(rawToken) <= endpointPolicy.maxCompactTokenBytes
    require rawToken has no illegal whitespace or control characters

    parts = splitCompactSegmentsWithBoundedAllocation(rawToken)
    require partCount(parts) is allowed by endpointPolicy
    require each segment's encoded size is within its budget

    protectedHeaderBytes = strictBase64UrlDecodeBounded(parts[0])
    require byteLength(protectedHeaderBytes) <= maxProtectedHeaderBytes
    header = strictJsonObjectParse(
        protectedHeaderBytes,
        rejectDuplicateNames = true,
        budget = endpointPolicy.jsonBudget
    )
    require header matches endpointPolicy.allowedJoseHeaders
    require header.alg is explicitly allowed for this token profile
    require all critical headers are understood and permitted

    trustedKeys = endpointPolicy.preconfiguredTrustedKeys
    key = selectBoundedTrustedKeyCandidate(trustedKeys, header.kid, header.alg)
    require key is permitted for the requested cryptographic operation

    if partCount(parts) == 3:
        require endpointPolicy.allowsSignedJwt
        require decodedPayloadSizeEstimate(parts[1]) <= maxClaimsBytes
        require verifyJwsWithOriginalSigningInput(rawToken, key)
        claimsBytes = strictBase64UrlDecodeBounded(parts[1])
        claimsOrNestedToken = strictParseClaimsOrNestedJwt(
            claimsBytes, endpointPolicy
        )

    else if partCount(parts) == 5:
        require endpointPolicy.allowsEncryptedJwt
        require jweComponentsMatchApprovedAlgorithmAndSizes(parts, header)
        plaintext = authenticatedJweDecryptBounded(parts, key)
        require byteLength(plaintext) <= maxPlaintextBytes
        plaintext = decompressOnlyIfApprovedAndBounded(plaintext, header)
        claimsOrNestedToken = strictParseClaimsOrNestedJwt(
            plaintext, endpointPolicy
        )

    else:
        reject

    verifiedClaims = validateRequiredClaimsAndTokenContract(
        claimsOrNestedToken, endpointPolicy
    )
    return ValidatedTokenContext(verifiedClaims, endpointPolicy.id)
~~~

In the pseudocode, `strictParseClaimsOrNestedJwt` must apply **nesting, depth, and size budgets**; when dealing with a nested JWT, it continues verifying the inner layer before returning claims. For JWE, `authenticatedJweDecryptBounded` includes mandatory cryptographic checks per the algorithm. For JWS, `verifyJwsWithOriginalSigningInput` must not verify against re-serialized JSON.

This is the token ingestion and contract-checking layer, **not the entire authorization mechanism**. Once `ValidatedTokenContext` is obtained, the application must still decide whether the caller is permitted to perform the action on the specific resource.

## 11. Real-World Scenarios to Distinguish

Suppose an API accepts only JWS Compact with a fixed issuer and algorithm set, with limits of 16 KiB for the full token, 2 KiB for the protected header, and 12 KiB for decoded claims.

| Scenario | Expected behavior | Why |
| --- | --- | --- |
| 200 KiB token | Reject **before decoding** | Exceeds raw string limit |
| Token with 4 parts while endpoint accepts only JWS Compact | Reject | Wrong part count for permitted format |
| A segment contains `+`, newline, or invalid Base64URL | Reject | Not part of accepted JWT Compact representation |
| Header JSON has two `alg` fields | Reject | Algorithm interpretation can be ambiguous |
| Header has a `kid` thousands of characters long or pointing to an external URL | Reject or ignore external lookup capability per policy | Prevents overloading parser, key lookup, or network |
| Valid signature, but payload contains a 100,000-element array | Reject under claims limits | Valid signature does not eliminate resource exhaustion risk |
| `exp` is string `"1893456000"` | Reject | Wrong NumericDate type |
| Compressed JWE has small ciphertext but decompresses to hundreds of MB | Abort at decompressed byte limit | Prevents decompression bomb |
| JWE nested beyond policy layer count | Reject | Exceeds layer limit and processing budget |
| Structurally valid token with invalid signature | Reject | Valid parsing does not mean verified |
| Token passes syntax and cryptography checks but has wrong `aud` | Reject | Not intended for this API |

If a token is received through a gateway and forwarded to another service, ensure both share consistent understandings of the raw JWT string, size limits, and rejection policies. Do not allow one component to silently alter/normalize the token before passing it to another component.

## 12. Testing and Safe Observability in Operations

### 12.1. Mandatory Test Matrix

| Category | Typical test cases |
| --- | --- |
| Size boundaries | 0 bytes, exact limit, 1 byte over limit, very long string, small header with oversized claims, decompressed data exceeding limit |
| Source extraction | Missing token, two Authorization headers, multiple cookies with same name, token in disallowed source, control characters |
| Compact/Base64URL | Missing/extra dots, invalid segments, disallowed padding, out-of-alphabet characters, invalid Base64URL length |
| JSON | Empty/non-object root JSON, duplicate properties, overly deep JSON, huge arrays, long strings, invalid UTF-8, invalid escapes, trailing data |
| JOSE header | Mistyped `alg`, `alg: none`, out-of-allowlist algorithm, oversized `kid`, unrecognized `crit`, untrusted key source |
| Claims | Mistyped `aud`, string `exp`, overflowing numbers, out-of-policy `iss`, future `nbf` |
| JWE/nested | Corrupted ciphertext, invalid authentication tag, JWE with unsupported parameters, huge decompression expansion, exceeded nesting depth |
| Load and DoS resistance | Many concurrent malformed tokens, many unknown `kid`s, slow JWKS, timeouts, memory and CPU staying within controlled thresholds |

Use **fuzz testing** on Base64URL/JSON/JOSE readers and test for parser discrepancies when the system uses multiple languages/libraries. Tests must confirm that syntax errors never turn into "valid tokens" or crash the application. For time limits, tests should measure time and resource consumption under load.

### 12.2. Errors, Logging, and Monitoring Metrics

When input is invalid, return errors per the API protocol—typically an authentication error when the JWT is invalid; for oversized headers, an HTTP layer may block the request early with an error appropriate to that layer. The recipient **need not disclose** which byte failed, which key is used, or detailed algorithm info in public responses.

Instead of logging the raw JWT, the system can log less sensitive facts such as:

- Reason codes: `TOKEN_TOO_LARGE`, `INVALID_BASE64URL`, `INVALID_JOSE_HEADER`, `DUPLICATE_JSON_MEMBER`, `UNSUPPORTED_ALGORITHM`, `INVALID_SIGNATURE`, `CLAIMS_TOO_LARGE`.
- Token length or length buckets, threshold-exceeded counts, rejected request counts, parse/verification duration, and key refresh counts.
- Request ID and service context permitted in logs per data protection policy.

Do not log access tokens, cookies, full Authorization headers, private keys, secrets, or sensitive claims. Values from an **unverified** token must be treated as untrusted data even in logs to prevent log injection or misleading forged data.

## 13. Deployment Checklist

Before deploying a JWT verifier to production, confirm:

1. [ ] The ingestion point reads tokens only from permitted sources and rejects duplicate or ambiguous cases.
2. [ ] Limits exist for **total JWT bytes**, **individual segment lengths**, and **decoded bytes**.
3. [ ] JWS/JWE formats are selected by policy; the parser does not guess and repair invalid inputs.
4. [ ] Base64URL is decoded strictly without skipping invalid characters or normalizing signed content.
5. [ ] JOSE header and claims are parsed with JSON limits, rejecting duplicate fields and wrong types.
6. [ ] Algorithms and key sources are pre-bound; `kid`, `jku`, and `x5u` do not expand the trust boundary.
7. [ ] JWE, decompression, and nested JWTs have per-layer limits, total limits, and correct cryptographic verification ordering.
8. [ ] Signature/cryptographic protection, issuer, audience, time, and token type are fully verified before accepting claims.
9. [ ] The verifier fails closed safely on format errors, resource limits, key errors, network errors, or timeouts.
10. [ ] Boundary testing, fuzzing, resource monitoring, and non-sensitive logging are in place.

## 14. Reference Standards

- **RFC 7519 — JSON Web Token (JWT):** JWT structure, JWT Claims Set, and standard claim rules.
- **RFC 7515 — JSON Web Signature (JWS):** Compact Serialization, protected header, and signature verification rules.
- **RFC 7516 — JSON Web Encryption (JWE):** Compact Serialization, encryption, decryption, and `zip` parameter.
- **RFC 7517 — JSON Web Key (JWK):** representation and selection of appropriate keys.
- **RFC 7797 — JSON Web Signature (JWS) Unencoded Payload Option:** rules regarding `b64`, including restrictions on use with JWTs.
- **RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format:** format, data types, interoperability, and ambiguous JSON issues.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT security practices, algorithms, key sources, issuer/audience, and token type differentiation.

**Key takeaway:** No single check layer is enough to trust a JWT. **Size limits protect resources; strict parsers protect consistency; cryptographic verification and the claims contract produce a trusted result.**
