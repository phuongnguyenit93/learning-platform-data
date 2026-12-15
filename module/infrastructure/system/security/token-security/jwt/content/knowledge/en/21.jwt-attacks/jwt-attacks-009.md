# Duplicate Claims, Anomalous Data Types, and Parser Differentials

## 1. Why Is JWT Parsing Part of Security?

A JWT is a JSON data structure packaged in JOSE format. After decoding, the recipient must interpret the JOSE Header and JWT Claims Set to determine the issuer, subject, audience, expiration, scopes, and other authorization information.

A token can pass signature verification yet still be interpreted differently across components if they process JSON inconsistently. Dangerous discrepancies commonly appear when:

- A claim name or header parameter appears multiple times.
- A claim has a data type violating the profile, yet a parser or application coerces it.
- Numeric values are too large or exceed the precision representable by a runtime.
- Property names use Unicode escapes or alternative representations.
- Gateways, API gateways, JWT libraries, and backends parse the exact same bytes under different rules.
- One component verifies the token under one interpretation while another grants permissions under a different interpretation.

For example, a gateway might read the first `role` as `user`, while the backend reads the last `role` as `admin`. When both trust the verified token yet disagree on parsing, the security boundary between them breaks down.

The goal of this lesson is establishing consistent JWT interpretation rules: strict parsing, rejecting ambiguous structures, enforcing profile data types, and ensuring all security decisions use the same verified claim set.

This article covers general JWT/JOSE security, independent of Java, Spring Security, or any specific framework.

## 2. Duplicate Claims in JWTs

RFC 7519 specifies that claim names in a JWT Claims Set must be unique. The specification permits a parser encountering duplicate claim names to handle the JWT in one of two ways:

1. Reject the JWT containing duplicate claim names.
2. Retain the last value occurring lexically in the JSON.

RFC 8259 likewise recommends unique JSON member names and warns that behavior on duplicate names is inconsistent across implementations. Some parsers keep the first value, some keep the last value, some throw an error, and some retain multiple values.

For interoperability, RFC 7519 describes how parsers may behave. For authentication and authorization systems, the safer choice is to **reject any JWT containing duplicate claim names**, rather than letting the outcome depend on library quirks.

Ambiguous payload example:

~~~json
{
  "iss": "https://identity.example",
  "sub": "alice",
  "role": "user",
  "role": "admin",
  "aud": "https://orders.example/"
}
~~~

Parsers may interpret this differently:

| Parser behavior | Observed `role` value |
| --- | --- |
| First value wins | `user` |
| Last value wins | `admin` |
| Reject duplicates | Token rejected |
| Preserve all values | Application must decide, risking further disagreement |

Never allow an authorization check layer to see `user` while the execution layer sees `admin`.

### Sensitive Claims Requiring Attention

Duplicate members are especially dangerous when affecting:

- `iss`: two components may pick different issuers and apply different trust configurations.
- `sub`: audit or ownership checks may see a different subject than downstream services.
- `aud`: one layer sees a token for API A while another sees API B.
- `exp`, `nbf`, `iat`: layers may reach different conclusions about validity windows.
- `scope`, `roles`, `groups`: discrepancies can lead to over-privileging.
- `jti`: replay detection may track a different ID than auditing.
- `client_id`, `act`, `cnf`: can distort client, actor, or sender-constraint identity.

Do not inspect only top-level claims. When a profile uses nested objects such as `act`, `cnf`, or custom authorization objects, those objects must also be parsed strictly.

## 3. Duplicate JOSE Header Parameters

The JOSE Header is also a JSON object and can hold parameters controlling how the token is verified or decrypted. RFC 7515 and RFC 7516 require header parameter names to be unique; parsers may reject duplicate headers or retain the last occurrence per specification rules.

Example:

~~~json
{
  "alg": "PS256",
  "kid": "trusted-key-01",
  "alg": "none"
}
~~~

If one component reads the first value and another reads the last, they may disagree on the algorithm. Other parameters are similarly sensitive:

- `kid`: can cause components to pick different keys.
- `jku`, `x5u`: can point to different key sources.
- `jwk`, `x5c`, `x5t`, `x5t#S256`: can cause key/certificate disagreements.
- `crit`: can make one component enforce an extension while another ignores it.
- `b64`: affects how signing input is built in JWS under RFC 7797.
- For JWE, `alg`, `enc`, `zip`, `epk`, `apu`, `apv`, and key-management parameters must be interpreted consistently.

Never select parameters by order of appearance, and never let one parser verify while another re-parses and picks a different `kid`/`alg`.

## 4. Differences Across JSON Parsers

JSON appears simple, yet libraries diverge on edge cases. When a JWT traverses multiple components, subtle differences can become authorization bugs.

### First-Wins vs. Last-Wins

This is the most common discrepancy with duplicate member names. A gateway may keep the first value while the backend keeps the last. RFC 7519 permits rejecting or choosing lexical-last for duplicate claim names, whereas custom components or general-purpose JSON libraries may behave differently.

### Implicit Type Coercion

One layer may coerce string `"123"` into number `123`; another may reject it. One layer treats string `"false"` as `false`, whereas another treats any non-empty string as truthy (`true`). This is particularly dangerous when claims act as privilege flags.

### Large Numbers and Precision

One parser may preserve large integers exactly; another uses floating-point and rounds them. If the number is a NumericDate or a custom quota/limit, components may evaluate it differently.

### Unicode Escapes and Property Names

JSON allows characters to be represented via escapes. For instance, `role` and `\u0072ole` decode to the exact same property name. Duplicate detection must run on JSON-decoded names, not merely raw byte comparison.

### Member Ordering

Member order inside a JSON object carries no semantic meaning. Applications must never rely on field ordering to select values, determine precedence, or enforce policy.

### Null, Missing, and Empty Values

A missing claim, a `null` value, an empty string, an empty array, and numeric `0` are distinct states. If an application collapses them into a single default, an attacker can exploit differences between the validator and authorization logic.

## 5. Type Validation per JWT and Token Profiles

JWT defines types and semantics for several registered claims. Token profiles such as RFC 9068 add concrete requirements. Applications must verify exact JSON types before inspecting values.

| Claim/parameter | Expected data type | Notes |
| --- | --- | --- |
| `iss` | String | Match against trusted issuer per profile |
| `sub` | String | Subject identifier within issuer namespace |
| `aud` | String or array of strings | Every audience element must be a string; must contain intended recipient |
| `exp` | NumericDate (JSON number) | Reject strings or booleans; check range and time |
| `nbf` | NumericDate (JSON number) | Reject strings or booleans |
| `iat` | NumericDate (JSON number) | Reject strings or booleans; check reasonableness per policy |
| `jti` | String | JWT identifier; does not prevent replay without state |
| `scope` in RFC 9068 JWT access tokens | String | Space-delimited scope list per convention |
| `client_id` per RFC 9068 | String | OAuth client identifier |
| `cnf` | Object | Confirmation / key-binding metadata per profile |
| `alg` in JOSE Header | String | Must belong to allowlist |
| `enc` in JWE Header | String | Must belong to allowlist |
| `kid` | String | Lookup inside trusted key set, never an arbitrary path |
| `crit` | Array of strings | Every critical extension must be supported |
| `x5c` | Array of strings | Elements are Base64 DER certificates |
| `jwk` | Object | Must satisfy JWK structure and policy |
| `b64` | Boolean | Reject string `"true"` or number `1` |

This table does not replace the full registries. Custom claims must have explicit schemas in the token profile; never infer types from a sample value.

### When `aud` Is a String or an Array

RFC 7519 allows `aud` to be a single string or an array of strings. Both forms can be valid:

~~~json
{
  "aud": "https://orders.example/"
}
~~~

~~~json
{
  "aud": [
    "https://orders.example/",
    "https://inventory.example/"
  ]
}
~~~

However, the following forms are invalid by claim type:

~~~json
{
  "aud": ["https://orders.example/", 42]
}
~~~

~~~json
{
  "aud": {
    "primary": "https://orders.example/"
  }
}
~~~

The resource server must match its exact identifier per profile, avoiding substring matching or coercion.

## 6. Claim Type Confusion and Authorization Consequences

Type confusion occurs when an application or parser accepts a data type different from what the profile requires, or converts types inconsistently.

Example:

~~~json
{
  "sub": ["alice"],
  "aud": "https://admin.example/",
  "exp": "1999999999",
  "is_admin": "false",
  "scope": ["orders.read", "orders.write"]
}
~~~

If the application expects:

- `sub` as string,
- `exp` as NumericDate,
- `is_admin` as boolean,
- `scope` as string per the access-token profile,

then this payload must be rejected. Never coerce types to force processing to succeed.

A frequent bug is evaluating booleans by truthiness. The string `"false"` is non-empty and evaluates to `true` in several languages. Likewise, string `"0"` and number `0` behave differently across runtimes.

### Do Not Coerce Types to "Help" a Token Pass

Avoid:

- Converting strings to numbers for `exp`/`nbf`/`iat`.
- Converting numbers to strings for `sub`, `iss`, or `jti`.
- Converting string `"false"` to boolean via truthiness.
- Converting objects to strings to compare audience.
- Accepting a mistyped array element and silently skipping it.
- Turning `null` or missing claims into higher-privilege defaults.

If a profile intentionally supports multiple representations, explicitly define valid forms and enforce identical rules across all components. For registered claims, strictly follow the RFC-mandated types.

## 7. NumericDate, Large Numbers, and Precision

RFC 7519 defines NumericDate as a JSON number representing seconds since the UTC Unix epoch, ignoring leap seconds. Values may include fractional parts; do not assert that every NumericDate must be an integer unless the profile adds that constraint.

Risks to control:

- Oversized numbers causing overflow or wrap-around.
- Floating-point rounding causing expiration differences across runtimes.
- Syntactically valid JSON exponents exceeding the application's allowed range.
- Booleans or strings coerced into numbers.
- Negative values or timestamps absurdly far in the future breaking logic.
- Clock skew applied inconsistently between gateway and resource server.

### Time-Handling Rules

1. Parse `exp`, `nbf`, and `iat` as JSON numbers per the exact profile.
2. Reject non-finite values or values outside the system's safe representation range.
3. If the profile mandates integer seconds, reject fractional parts rather than rounding silently.
4. If the profile allows fractional NumericDate values, preserve required precision during comparisons.
5. Enforce reasonable bounds on issuance time and token lifetime.
6. Use a synchronized clock source and a single consistent clock-skew leeway policy.
7. Never confuse seconds and milliseconds.

Unit-error example:

- `exp = 1893453600` is measured in seconds.
- Misinterpreting it as milliseconds makes the token appear expired long ago.
- Multiplying by 1000 twice can keep a token alive far longer than intended.

For custom claims holding large integers such as account sequences or transaction IDs, avoid numeric types prone to precision loss. Define explicit ranges and consistent representations; where exact precision is mandatory, a profile may specify strings with a clear schema.

## 8. Null, Missing, Empty, and False Are Not Equal

JSON distinguishes these states:

~~~json
{}
~~~

~~~json
{
  "email_verified": null
}
~~~

~~~json
{
  "email_verified": false
}
~~~

~~~json
{
  "email_verified": true
}
~~~

Applications must not conflate them:

- Missing: the claim was not issued.
- Null: the claim is present with a JSON `null` value.
- False: boolean claim set to `false`.
- True: boolean claim set to `true`.

If a profile requires `email_verified` as a boolean, `null` or missing must be handled by policy (typically rejected if mandatory); never treat them as `true`. For permissions, the safe default is denying access when data is missing or mistyped.

Similarly:

- Missing `aud` differs from `aud` as an empty array.
- Missing `scope` differs from `scope` as an empty string.
- Missing `exp` differs from `exp` equal to `0`.
- Missing `jti` differs from `jti` as an empty string.

Never fall back to broader privileges when a claim is absent.

## 9. Unicode Escapes, Case Sensitivity, and Claim Names

Claim names and JOSE Header Parameters are JSON strings. JSON escapes are decoded before the application reads member names.

Example:

~~~json
{
  "role": "user",
  "\u0072ole": "admin"
}
~~~

After escape decoding, both names are `role`. A strict parser must detect the duplicate name and reject it.

Rules:

- Compare names after JSON escape decoding.
- Claim names are case-sensitive; `role` and `Role` are distinct names.
- Never automatically lowercase or uppercase claim names.
- Never Unicode-normalize claim names to merge two distinct strings unless mandated by profile.
- For identifiers like subject, issuer, and audience, use exact matching rules defined by the profile; never guess by trimming, lowercasing, or normalizing URIs.
- If custom claims use Unicode, specify canonical representation and comparison rules in the profile.

Unicode confusable characters can make two names look alike while having different code points. They are not JSON duplicates if code points differ, yet they can mislead operators. For security-critical claims, stick to defined ASCII names and reject lookalike aliases.

## 10. Discrepancies Between Gateway, Verifier, and Backend

Architectures often have multiple components reading the same token:

~~~mermaid
flowchart LR
    C["Client"] --> G["API Gateway"]
    G --> V["JWT Verifier"]
    V --> A["Authorization Layer"]
    A --> B["Backend Service"]
    G -. "forward token/claims" .-> B
~~~

If each component parses the JWT independently, ensure they apply identical rules. Common pitfalls:

- Gateway takes the first duplicate claim; backend takes the last.
- Gateway validates string `aud`; backend supports only arrays or stringifies objects.
- Gateway checks `exp` with floating-point; backend truncates to integer.
- Gateway ignores mistyped claims; backend substitutes defaults.
- Gateway verifies one JOSE Header, yet backend re-parses and picks a different `kid`/`alg`.
- Gateway trusts a verified token and forwards claims in internal headers without stripping or overwriting caller-supplied headers.

### Single-Interpretation Principle

- Use one strict parser and shared token-validation component wherever architecture allows.
- Verify signatures and parse claims over the exact same data representation.
- Once verified, pass a structured authenticated context over an authenticated internal channel; never trust client-supplied headers.
- If the backend verifies tokens itself, it must enforce the identical profile and duplicate/type rules.
- Never verify a token over an object that was parsed and re-serialized in a way that could alter the signing input.
- Never invoke a second parser with looser settings to make authorization decisions.

A JWS signature protects the raw bytes of the protected header and payload inside the signing input. It does not guarantee two parsers interpret the JSON identically. An issuer might inadvertently emit JSON with duplicate member names; different verifiers could both validate the exact same signature yet reach different authorization decisions.

## 11. Proper Parsing Order in JWS, JWE, and Nested JWTs

### JWS

1. Bound token size and validate Compact/JSON Serialization.
2. Strictly Base64URL-decode the protected header.
3. Parse header JSON, reject duplicate parameters, and validate types.
4. Select an allowlisted algorithm and a key from a trusted source.
5. Verify the signature over the original signing input.
6. Only after signature verification succeeds, treat payload claims as trusted data.
7. Parse/validate claims against a strict schema; reject duplicate names and type mismatches.

The header must be parsed first to select the algorithm/key, yet every header value remains untrusted until the signature validates. Key selection must be constrained by independent policy so the token cannot arbitrarily steer trust sources.

### JWE

For JWE, the recipient must verify decryption and the authentication tag before processing plaintext as JWT claims. Never parse, authorize, or trigger actions from unauthenticated plaintext.

Once JWE authentication succeeds, if the plaintext is a JWT or JSON claims, still enforce duplicate/type validation. If a JWE wraps a nested JWS, proceed to verify the inner JWS layer per profile.

### Nested JWTs

Never skip a protection layer merely because the outer layer succeeded. If the profile requires sign-then-encrypt or encrypt-then-sign, verify layers in the exact required order and types. Claims may be used only after all mandatory protection layers have been verified.

## 12. Strict Validation Workflow

A token profile should establish a clear schema and parser policy. General workflow:

1. **Input bounds:** cap token bytes, segment count, header/payload sizes, and JSON depth.
2. **Serialization check:** accept only Compact or JSON Serialization supported by the endpoint.
3. **Strict decoding:** valid Base64URL alphabet, valid UTF-8, no truncated segments.
4. **Object parsing:** header and claims must be top-level JSON objects per JOSE/JWT structure.
5. **Reject duplicates:** check duplicate members after JSON escape decoding, including nested objects used by the profile.
6. **Type validation:** registered and custom claims must match defined types.
7. **Range validation:** NumericDate, string lengths, array counts, enums, and identifiers stay within bounds.
8. **Header validation:** `alg`/`enc` allowlist, `kid`, `crit`, and protected/unprotected placement per profile.
9. **Cryptographic verification:** verify JWS or authenticate/decrypt JWE using trusted keys.
10. **Claim validation:** `iss`, `aud`, `exp`, `nbf`, `typ`, `scope`, subject, and token profile constraints.
11. **Authorization:** enforce resource access strictly from validated authenticated claims.
12. **Cross-component consistency:** gateway, verifier, and backend use the same validation result or identical parser profile.

~~~mermaid
flowchart TD
    A["Receive untrusted JWT"] --> B["Bound size and serialization"]
    B --> C["Strict Base64URL and UTF-8 decode"]
    C --> D["Parse JSON object"]
    D --> E{"Duplicate names or invalid JSON?"}
    E -- Yes --> X["Reject"]
    E -- No --> F["Check types and ranges"]
    F --> G{"Schema/profile valid?"}
    G -- No --> X
    G -- Yes --> H["Check JOSE algorithm/key policy"]
    H --> I["Verify signature or JWE authentication"]
    I --> J{"Cryptographic protection valid?"}
    J -- No --> X
    J -- Yes --> K["Validate issuer, audience, time, and token type"]
    K --> L{"Claims valid?"}
    L -- No --> X
    L -- Yes --> M["Authorize with authenticated context"]
~~~

### Platform-Independent Pseudocode

~~~text
function validateJwtStrictly(token, profile):
    require byteLength(token) <= profile.maxTokenBytes
    parts = parseSupportedJoseSerialization(token, profile)

    headerBytes = strictBase64UrlDecode(parts.protectedHeader)
    header = parseJsonObject(
        headerBytes,
        rejectDuplicateNames = true,
        rejectInvalidUtf8 = true,
        maxDepth = profile.maxJsonDepth
    )
    validateHeaderTypesAndAllowlist(header, profile)

    if parts.isJwe:
        plaintext = authenticateAndDecryptJwe(parts, trustedKeyPolicy(profile))
        require authenticationSucceeded
        payloadBytes = plaintext
    else:
        require verifyJwsSignature(parts, trustedKeyPolicy(profile), profile.algorithms)
        payloadBytes = strictBase64UrlDecode(parts.payload)

    claims = parseJsonObject(
        payloadBytes,
        rejectDuplicateNames = true,
        rejectInvalidUtf8 = true,
        maxDepth = profile.maxJsonDepth
    )
    validateRegisteredClaimTypes(claims, profile)
    validateCustomClaimSchema(claims, profile)
    validateIssuerAudienceAndTime(claims, profile)

    return authenticatedClaims(claims)
~~~

This pseudocode illustrates processing order. For JWS, the signature must be verified over the original signing input bytes; never re-serialize JSON and verify over new bytes. For JWE, parse plaintext only after authentication succeeds.

## 13. Error Handling and Safe Logging

Tokens with duplicate claims, wrong types, or ambiguous structures should fail closed. Never try to repair a token by picking one value or coercing types to let a request proceed.

Useful log metadata:

- Validation failure category: duplicate claim, invalid type, invalid NumericDate, malformed UTF-8, invalid audience.
- Offending claim/parameter name if it contains no sensitive data.
- Configured issuer or profile ID, if safe to log.
- System-managed request/correlation ID.
- Parser component and policy version to investigate parser differentials.

Never log raw JWTs, full payloads, Authorization headers, or unnecessary personal data. If event correlation is needed, use a policy-compliant fingerprint/token ID.

To clients, return generic authentication errors per protocol; never leak internal key, parser, or claim-structure details that help attackers probe configuration.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Accepting duplicate claims and letting the parser pick one | Gateway and backend may see different values | Reject duplicate names |
| Checking duplicates only on raw bytes | Unicode escapes can create duplicate names after decoding | Compare names after JSON string decoding |
| Checking duplicates only at top level while using nested objects for authorization | Nested claims can suffer parser differentials | Enforce duplicate rules across all objects used by the profile |
| Coercing strings to numbers or booleans | Different runtimes can make divergent decisions | Enforce exact JSON types |
| Accepting an `aud` object or array with mistyped elements | Inconsistent audience validation | Accept only string or array of strings |
| Parsing NumericDate with insufficient numeric precision | `exp`/`nbf` may round or overflow | Bound numeric range and preserve precision per profile |
| Treating missing, `null`, empty, and `false` identically | Required claims may be bypassed or privileges over-granted | Explicitly distinguish each state in schema |
| Lowercasing claim names or auto-normalizing URIs | Can alter identifiers | Match per profile rules without ad-hoc normalization |
| Gateway and backend using differently configured parsers | One token can be verified and authorized under two interpretations | Share validation components/profiles |
| Trusting claims before signature verification | Forged tokens can steer subject/role/audience | Trust claims only after cryptographic verification |
| Parsing JWE plaintext before checking the authentication tag | Unauthenticated data can trigger processing | Authenticate/decrypt successfully before parsing claims |
| Re-serializing JSON before JWS verification | Alters signing input and potentially semantics | Verify over original bytes/signing input |
| Ignoring mistyped claims and falling back to defaults | Non-compliant tokens may still pass | Fail closed when required claims are mistyped/missing |

## 15. Test Case Suite

Suppose an API accepts JWT access tokens per a published profile requiring `iss`/`sub` as strings, `aud` as string or array of strings, `exp` as NumericDate, and `scope` as string.

| Case | Expected outcome |
| --- | --- |
| Payload has unique claim names and all types match profile | Continue verification/authorization |
| Payload has two `role` members | **Reject** |
| Payload has duplicate `iss` with two distinct values | **Reject** |
| Payload has duplicate `aud`, one for API A and one for API B | **Reject** |
| Protected header has duplicate `alg` | **Reject** |
| Header has duplicate `kid` with two distinct values | **Reject** |
| Header has duplicate `alg`/`crit` after JSON escape decoding | **Reject** |
| Both `role` and `\u0072ole` appear together | **Reject** due to duplication after JSON decoding |
| Claim `aud` is a valid string | Accept type; proceed to exact audience check |
| Claim `aud` is an array containing only strings | Accept type; proceed to audience check |
| Claim `aud` is an object or an array containing a number | **Reject** |
| Claim `exp` is a valid JSON number within profile range | Accept type; proceed to time checks |
| Claim `exp` is a string containing digits | **Reject** |
| Claim `exp` is boolean/null/object | **Reject** |
| Claim `exp` is too large causing overflow/precision loss | **Reject** |
| Claim `exp` is fractional when profile requires integer | **Reject** |
| Claim `scope` is an array while profile requires string | **Reject** |
| Claim `is_admin` is string `"false"` while profile requires boolean | **Reject** |
| Required claim is missing | **Reject** |
| Required claim has value `null` | **Reject** |
| Boolean claim is `false` | Preserve `false`; never coerce to `true` or treat as missing |
| Gateway and backend parse the same duplicate-member token | Both reject under identical policy |
| Validly signed JWT whose payload contains duplicate claims | **Reject** per strict profile |
| Invalid JWE authentication tag | **Reject before parsing plaintext** |
| Token exceeds JSON nesting depth limit | **Reject** |
| Token has invalid UTF-8 or malformed Base64URL | **Reject** |

Run the exact same test vector suite across every parser/verifier deployed in gateways, authorization services, and backends. The objective is identical accept/reject outcomes and identical interpretation across all components for every valid token.

## 16. Key Takeaways

- JWT Claims Sets and JOSE Headers must not contain duplicate member names; security profiles should reject duplicates rather than relying on first-wins/last-wins.
- RFC 7519 and RFC 7515 specify dedicated duplicate rules; general JSON parsers may behave differently.
- Duplicate detection must run on names after JSON escape decoding and cover nested security-relevant objects.
- Enforce exact data types: `iss`/`sub`/`jti` as strings; `aud` as string or array of strings; `exp`/`nbf`/`iat` as NumericDate; custom claims per defined schemas.
- Never coerce strings/numbers/booleans, never conflate missing/`null`/empty/`false`, and never invent elevated default values.
- NumericDate is a JSON number in seconds; bound numeric ranges, precision, clock skew, and integer/fractional rules per profile.
- A valid signature does not guarantee parsers interpret JSON identically; gateways and backends must follow identical rules.
- Never trust claims before JWS verification; never process JWE plaintext before authentication-tag validation.
- Use a single validated authenticated context for authorization; never re-parse tokens under different settings.

### Reference Standards

- [RFC 7519 — JSON Web Token (JWT), Section 4](https://www.rfc-editor.org/rfc/rfc7519): registered claims, data types, NumericDate, `jti`, and unique claim names.
- [RFC 7515 — JSON Web Signature (JWS), Section 4](https://www.rfc-editor.org/rfc/rfc7515): JOSE Header and uniqueness of header parameters.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): header parameters, authenticated decryption, and plaintext handling.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format, Section 4](https://www.rfc-editor.org/rfc/rfc8259): object member names, duplicate names, and parser behavior.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): validation by issuer, audience, algorithm, and token profile.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claim types and semantics in JWT access tokens.
