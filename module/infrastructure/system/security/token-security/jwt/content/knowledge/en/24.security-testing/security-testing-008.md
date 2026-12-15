# Duplicate Claim Names, Wrong Types, and Excessively Deep Payloads

## 1. Why Test Claims Structure?

A JSON Web Token (JWT) carries a set of claims represented as JSON. Resource servers typically use claims such as `iss`, `sub`, `aud`, `exp`, `scope`, or roles to verify the subject and make access-control decisions.

A token may carry a valid signature yet still contain ambiguous JSON, contract-violating data types, or excessively large and deeply nested structures. If components across a system interpret the token differently, or if the parser consumes excessive CPU, memory, and stack space, attackers can trigger:

- Inconsistent authentication/authorization decisions between the gateway and APIs.
- Validation bypasses caused by automatic application type coercion.
- Parser errors, unhandled exceptions, or process crashes.
- Denial of Service (DoS) via oversized payloads or abnormally deep nesting.
- Information leakage through error logs containing full tokens or personal payloads.

Therefore, JWT testing must examine not only cryptographic validity, but also syntax, schema, data types, and resource bounds.

## 2. JSON Objects with Duplicate Member Names

A JSON object consists of name/value pairs. Per RFC 8259, names within an object should be unique. When an object contains duplicate names, parser behavior varies: a parser might keep the first value, keep the last value, raise an error, or handle it in a custom way.

Example payload with two `sub` claims:

~~~json
{
  "iss": "https://identity.example.test/",
  "sub": "user-42",
  "sub": "admin-1",
  "aud": "https://api.example.test/",
  "exp": 1893456000
}
~~~

One component might read the first `sub` as `user-42`, while another reads the last value `admin-1`. If the gateway and resource server use different parsers, they can reach conflicting decisions for the exact same token string.

### Rules in JOSE/JWT

- RFC 7519 specifies that claim names within a JWT Claims Set must be unique. A JWT parser must reject duplicate claim names or use a parser that returns only the lexically last member per the standard's rules.
- RFC 7515 specifies that parameter names within a JOSE Header must be unique and applies the same choice: reject or return the lexically last member.
- RFC 8259 explains that when names are duplicated, receiving software behavior is unpredictable.

For high-assurance systems, the easiest policy to govern is **rejecting any JSON object with duplicate member names**. Apply this policy consistently to the protected header, the claims set, and any nested objects processed by the application.

### Duplicates in the JOSE Header Are Equally Dangerous

Example header with two `alg` or `kid` values:

~~~json
{
  "alg": "RS256",
  "alg": "none",
  "kid": "trusted-key-1"
}
~~~

Or:

~~~json
{
  "alg": "RS256",
  "kid": "key-a",
  "kid": "key-b"
}
~~~

If components interpret the header differently, they may choose different algorithms or keys. Never let parser differences dictate cryptographic policy.

### Duplicate Names Hidden Behind Escapes

JSON allows characters to be represented via escape sequences. Two distinct textual forms can decode to the exact same member name after JSON parsing:

~~~json
{
  "sub": "user-42",
  "\u0073ub": "admin-1"
}
~~~

A parser capable of duplicate detection must compare names after decoding escapes, not merely scan raw JSON text for identical strings. JSON member names are case-sensitive; `sub` and `Sub` are distinct names, though applications should also avoid normalizing them into the same claim.

## 3. Why a Valid Signature Does Not Resolve Ambiguity

JWS verifies the integrity of the signing input—that is, the encoded protected header and payload segments. The signature proves the signed bytes were not altered after issuance, yet it does not force every JSON parser to interpret an object with duplicate names identically.

If an issuer emits a payload containing duplicate names, or a valid token passes through multiple components using different parsers, the signature remains valid while claim interpretations diverge.

Example:

1. The authorization gateway verifies the signature, and its parser keeps the first `sub` value.
2. The gateway forwards the original token to the resource server.
3. The resource server also verifies the token, yet its parser keeps the last `sub` value.
4. The gateway logs an audit record for `user-42`, whereas the resource server executes the request as `admin-1`.

This is a semantic consistency failure across components. "Valid signature" does not guarantee every parser sees the same identity.

## 4. Policies for Handling Duplicate Member Names

| Location | Recommended Policy |
| --- | --- |
| Protected JOSE header | Reject if duplicate parameter names exist |
| Top-level JWT Claims Set | Reject if duplicate claim names exist |
| Nested objects in private/custom claims | Reject duplicates if the application reads or interprets that object |
| JSON forwarded between gateway and resource server | Preserve the verified token intact; all parties must enforce identical schema/duplicate rules |
| JSON re-issued into a new token | Serialize from a trusted object after schema validation; never silently overwrite duplicate members |

Do not parse JSON with a parser that silently drops duplicate members and then attempt to check for duplicates afterward; the duplicate information is already lost. Use a parser with duplicate detection enabled or a syntax pass that detects duplicate keys before converting into a standard map/object.

If a library supports only the standard "last member wins" rule without a reject mode, ensure all involved components use the exact same interpretation. For untrusted inputs and multi-component systems, rejecting duplicates is usually easier to test and lowers risk.

## 5. Claims with Wrong Data Types

JSON has basic data types: string, number, boolean, null, array, and object. A claim can exist yet still be invalid if its value does not match the type required by the standard or application profile.

Example:

~~~json
{
  "iss": 123,
  "sub": {
    "id": "user-42"
  },
  "aud": true,
  "exp": "1893456000",
  "scope": ["orders.read"]
}
~~~

This payload is syntactically valid JSON, yet many claims have unexpected types. If the application performs automatic type coercion, handling may become inconsistent and introduce vulnerabilities.

### Data Types of Registered Claims

| Claim | Type per JWT | Verification Notes |
| --- | --- | --- |
| `iss` | String | Compare against trusted issuer per exact profile rules |
| `sub` | String | Never automatically convert objects, numbers, or booleans into strings |
| `aud` | String or array of strings | Verify exact audience of the resource server |
| `exp` | NumericDate (JSON number) | Reject numeric strings or booleans; check bounds and expiration |
| `nbf` | NumericDate (JSON number) | Reject numeric strings; apply bounded clock skew |
| `iat` | NumericDate (JSON number) | May check future issuance or maximum age |
| `jti` | String | Enforce profile-defined format and token identifier scope |

NumericDate is the number of seconds since the Unix epoch per JWT specification. The standard allows numeric values that are not necessarily integers; if a profile requires integers, state that requirement explicitly. Even when accepting decimals, the verifier must still bound numeric ranges and avoid overflow when converting to platform time types.

### Profile-Specific and Custom Claim Types

Some claims do not have a single universal type across all applications:

- In OpenID Connect, `email_verified` is a boolean; the string `"true"` is not equivalent to boolean `true`.
- `auth_time` is a NumericDate.
- `amr` is a list of authentication methods per profile definition.
- In the JWT access token profile, `scope` is a space-delimited scope string per profile convention.
- `roles` or `permissions` claims are application-specific; explicitly define whether they are strings, string arrays, or another schema.

Do not flexibly accept both strings and arrays merely for "convenience." If a claim is defined as a string array, a bare string must be rejected; if the schema specifies a string, objects or arrays must be rejected.

## 6. Risks of Automatic Type Coercion

Implicit coercion can alter the meaning of claims:

| Input Value | Unsafe Handling | Problem |
| --- | --- | --- |
| `"exp": "1893456000"` | Coerce string to number | One component accepts while another rejects |
| `"email_verified": "false"` | Convert to boolean via truthiness | Non-empty string may evaluate to true |
| `"sub": 42` | Convert to `"42"` | Identity violating schema still accepted |
| `"roles": "admin"` | Auto-wrap into an array | Bypasses schema contract |
| `"roles": ["user", 7]` | Convert all elements to strings | Invalid values enter authorization decisions |
| `"aud": null` | Treat null as missing claim | Loses distinction between missing, null, and wrong type |
| `"exp": true` | Convert boolean to 1 or 0 | Can produce unintended timestamps |

Rules:

1. Validate exact JSON types before mapping to internal data types.
2. Never use truthiness or default coercion to interpret booleans, numbers, and strings.
3. Distinguish absent claims, claims with null values, and claims with wrong types.
4. Validate every element inside arrays; never check only the container type.
5. Reject out-of-schema values rather than silently ignoring or converting them.

## 7. Validating Value Ranges, Not Just Data Types

A correctly typed claim can still carry dangerous or nonsensical values.

Examples for `exp`:

- Negative values or timestamps too far in the future may violate the profile.
- Excessively large numbers can overflow during timestamp conversion.
- Very small or fractional numbers may be rounded differently across components.
- Type-valid values in the past must be rejected per expiration rules.

Examples for `aud`:

- Empty strings must never be treated automatically as valid audiences.
- Arrays containing numbers, nulls, or objects must be rejected.
- Oversized arrays can exhaust resources during matching.
- Audience values must be compared per profile rules; never normalize arbitrarily.

Examples for `sub` or identifier claims:

- Enforce length limits.
- Reject empty strings if the profile requires an identifier.
- Restrict characters and encoding if the system defines a specific schema.
- Never use claim values directly as filenames, shell commands, queries, or log formats without proper handling.

## 8. Excessively Deep Objects and Arrays

A top-level JWT Claims Set is a JSON object, yet private claims may contain nested objects or arrays if permitted by the profile. A payload can construct very deep structures:

~~~json
{
  "sub": "user-42",
  "custom": {
    "a": {
      "b": {
        "c": {
          "d": {
            "e": {
              "f": {
                "value": "data"
              }
            }
          }
        }
      }
    }
  }
}
~~~

This example is only a few levels deep, yet the same pattern can be repeated thousands of levels. A recursive parser or validation routine can:

- Overflow the call stack due to excessive recursion.
- Burn CPU traversing or validating the structure.
- Consume excessive memory for intermediate objects, arrays, and AST nodes.
- Cause exceptions or timeouts on the request path.
- Trigger failures in serialization, logging, or schema validation libraries.

A signed JWT is not automatically immune to DoS. When a system accepts tokens from multiple issuers, supports federated integrations, or contains verification bugs, abnormal data structures still require safe handling.

## 9. Resource Limits for Parsers and Claims

Limits must be enforced before and during parsing:

| Limit | Purpose |
| --- | --- |
| Total compact JWT length | Reject oversized tokens before decoding/allocating memory |
| Individual segment length | Bound header, payload, and signature sizes |
| Byte size after Base64URL decode | Control actual memory the parser must process |
| Maximum nesting depth | Prevent stack exhaustion and recursion DoS |
| Maximum members per object | Prevent objects with excessive properties |
| Maximum elements per array | Prevent huge lists from exhausting CPU/memory |
| Maximum string length | Prevent giant claim strings |
| Numeric literal length | Prevent numbers with millions of digits or extreme exponents |
| Permitted claim count | Keep token schemas small and manageable |
| Parse/validation duration | Protect request paths from resource-heavy inputs |

Exact thresholds depend on the system, valid token sizes, and protocol limits. Measure valid tokens in real environments and set limits with headroom rather than copying magic numbers without understanding the profile.

### Apply Limits Before Large Allocations

Never decode a huge segment into memory and only then check its size. First enforce total string length and individual segment lengths; then perform bounded decoding and check resulting byte counts.

If JWE compression is supported, cap decompressed size and expansion ratio. A tiny ciphertext can expand into a huge plaintext if decompression limits are missing.

## 10. Safe Processing Order

For signed JWTs, the signature can be verified over the signing input without parsing the payload JSON into objects. This allows deferring claim parsing until the token passes cryptographic verification.

A general pipeline:

1. Validate compact token size and segment count.
2. Validate Base64URL encoding and per-segment length limits.
3. Parse the protected header with a strict parser featuring duplicate detection and resource bounds.
4. Check `alg` against the configured allowlist; use `kid` only to select candidate keys from a trusted source.
5. Verify the signature over the exact signing input of the received token.
6. Only after verification succeeds, parse the payload into a Claims Set using a strict JSON parser with depth and size bounds.
7. Reject duplicate member names and top-level payloads that are not JSON objects.
8. Validate types, ranges, and schemas for registered/profile/custom claims.
9. Verify issuer, audience, timestamps, token type, and business constraints.
10. Perform authorization; never use unverified data to establish a principal or grant permissions.

For JWE, process claims only after JWE decryption and authentication succeed. For nested JWTs, process each layer according to its profile and corresponding resource limits.

Because the verifier must read the protected header prior to verification to select the algorithm and key, the header must be strictly parsed, duplicates detected, and the algorithm constrained by trusted configuration. Never treat the unverified header as a policy source.

## 11. Schema Validation for JWT Claims Sets

Define schemas per token type rather than applying one overly permissive schema to all JWTs.

Conceptual schema example for an access token:

~~~text
ClaimsSet:
  required:
    iss: string
    sub: string
    aud: string | array<string>
    exp: NumericDate
  optional:
    iat: NumericDate
    nbf: NumericDate
    jti: string
    scope: string

Rules:
  - reject duplicate member names
  - reject unknown type for known claims
  - reject invalid NumericDate range
  - reject empty subject
  - require expected issuer
  - require this resource server in audience
  - enforce maximum token age when policy requires
  - validate scope against this API's permission model
~~~

This is an illustrative schema, not a mandatory requirement for all JWTs. Another profile may define different required claims. The contract must come from the RFC/profile and the issuer configuration trusted by the resource server.

### Do Not Confuse Schema with Authorization

Schema validation answers "Is the data properly structured and typed?" Authorization answers "Is this subject permitted to perform this action on this resource?"

A token with a valid schema may still lack permissions. Conversely, a token carrying `role: "admin"` that violates the schema or lacks verification must never grant admin privileges.

## 12. Parser Differentials Across Components

In distributed architectures, the same JWT may be read by an API gateway, identity-aware proxy, backend resource server, service mesh sidecar, audit/analytics pipeline, and policy engine.

If components use different parsers or schemas, they can disagree on duplicate keys, numeric types, Unicode, nulls, arrays, or timestamps.

| Component | Handling | Risk |
| --- | --- | --- |
| Gateway | Rejects duplicate `sub` | Request rejected at gateway |
| Backend | Parser keeps last member | Backend sees a different identity if the token reaches it |
| Audit service | Coerces `sub` to string | Logs do not reflect actual authorization decisions |
| Analytics | Ignores wrongly typed claims | Observability events diverge from API behavior |

To prevent parser differentials:

- Standardize one shared token profile and schema across components.
- Use parser libraries with explicit duplicate handling.
- Reject wrong data types rather than coercing them.
- Forward the exact verified compact token intact; never parse and re-serialize it to emulate the same token.
- If a service issues new tokens, serialize from an object that passed schema validation.
- Run integration tests end-to-end from gateway through resource servers.

## 13. Test Suite for Duplicate Claims

Cases to include in the test suite:

| Case | Expectation |
| --- | --- |
| Claims Set has two `sub` members | Reject |
| Claims Set has two `exp` members | Reject |
| JOSE header has two `alg` members | Reject |
| JOSE header has two `kid` members | Reject |
| Duplicate written once literally and once via Unicode escape | Reject after decoding JSON member names |
| Duplicate inside a custom claim object read by the application | Reject |
| Duplicate inside an unused object | Apply uniform JSON policy; rejecting at all object levels recommended |
| Same token sent through gateway and backend | All components make identical decisions or reject |
| Duplicate members with identical values | Still reject under strict duplicate policy |
| Duplicate members in swapped first/last positions | No parser picks one value and proceeds |

Duplicate escape example:

~~~json
{
  "sub": "user-42",
  "\u0073ub": "admin-1"
}
~~~

Do not test duplicates only in the payload; the protected header must also be tested because it affects algorithm and key selection.

## 14. Test Suite for Wrong Types and Out-of-Range Values

| Claim | Abnormal Input | Expectation |
| --- | --- | --- |
| `iss` | Number, boolean, array, object, null | Reject |
| `sub` | Number, object, array, null, or empty string if disallowed by profile | Reject |
| `aud` | Boolean, object, array with non-string element | Reject |
| `exp` | Numeric string, boolean, object, array, null | Reject |
| `exp` | Number outside supported timestamp range | Reject |
| `nbf` | String or out-of-range numeric value | Reject |
| `iat` | Boolean, string, or future timestamp beyond policy | Reject |
| `jti` | Number or object | Reject |
| `email_verified` | String `"true"` or `"false"` | Reject per OIDC schema |
| `scope` | Array/object when profile requires string | Reject |
| `roles` | Array mixing strings, numbers, objects | Reject |
| Custom claim | Type mismatch against published schema | Reject |
| Any claim | Null value when disallowed by profile | Reject |

Beyond data types, test empty strings, empty arrays, duplicate elements, maximum lengths, decimals, negative numbers, and profile-specific time boundaries.

## 15. Test Suite for Deep Structures and Oversized Payloads

Resource exhaustion tests should run in a bounded test environment:

| Case | Expectation |
| --- | --- |
| Token exceeding max compact length | Reject before decoding the entire token |
| Oversized header segment | Reject before parsing header |
| Oversized payload segment | Reject before parsing payload |
| JSON nested deeper than limit | Controlled rejection without stack overflow |
| Array with excessive elements | Reject per limit |
| Object with excessive members | Reject per limit |
| Claim string exceeding limit | Reject |
| Extremely long numeric literal or huge exponent | Reject |
| Many small claims exceeding total count limit | Reject |
| JWE decompression producing plaintext above limit | Abort decompression and reject |
| Parser encounters invalid JSON or invalid UTF-8 | Reject without fallback |
| Repeated requests near threshold payloads | Latency and memory stay within budget |

Measure CPU, memory, parse time, and failure counts at each threshold. Confirm not only that requests are rejected, but also that rejection does not exhaust process or worker resources.

## 16. Fuzzing and Property-Based Testing

Fuzzing uncovers JSON and token combinations often missed by hand-written suites.

Input categories to fuzz:

- JSON objects with duplicate names in various positions.
- Claim names with escape sequences or Unicode.
- Strings, numbers, booleans, nulls, arrays, and objects swapped for one another.
- Numbers with large exponents, negative values, decimals, and timestamp boundaries.
- Deeply nested arrays/objects, excessive members, or excessive elements.
- Truncated, wrong-alphabet, or mis-padded Base64URL segments.
- Protected headers with unknown parameters, duplicates, or unsupported `crit`.
- Tokens with valid compact syntax whose payload is not a Claims Set object.

Properties to maintain:

1. The parser never crashes or exceeds resource limits on size-bounded inputs.
2. Duplicate members are rejected according to policy.
3. Wrong claim types are never coerced into valid types.
4. Tokens failing cryptographic verification never establish principals or authorization decisions.
5. The same token and profile yield identical outcomes at the gateway and resource server.
6. All parse/validation failures result in rejection without falling back to permissive mode.

Fuzzing must run in an isolated environment with timeouts, memory limits, and saved reproduction seeds. Never run DoS payloads against production.

## 17. Error Handling and Safe Logging

When a token has duplicate claims, wrong types, or exceeds limits:

- Reject the request consistently.
- Never construct a partial principal from claims parsed before the error.
- Never ignore wrongly typed claims if they affect authentication or authorization.
- Never log raw JWTs, full payloads, or personal data in exceptions.
- Log internal error codes, error categories, handling component, and request correlation ID.
- Rate-limit error logs so repeated malformed inputs do not cause logging DoS.
- Keep external client messages separate from internal parser details.

Example internal error codes:

~~~text
JWT_DUPLICATE_MEMBER
JWT_INVALID_CLAIM_TYPE
JWT_CLAIM_OUT_OF_RANGE
JWT_JSON_NESTING_LIMIT
JWT_TOKEN_SIZE_LIMIT
JWT_INVALID_JSON
~~~

Clients may receive a generic authentication error such as invalid token. Never echo sensitive claim names, payload contents, or offsets containing personal data unnecessarily.

## 18. Implementation Checklist

- [ ] Enforce limits on total compact JWT size and individual segments.
- [ ] Parse protected headers with a bounded parser supporting duplicate detection.
- [ ] Reject duplicate member names in both header and claims set.
- [ ] Detect duplicate names after decoding JSON escape sequences.
- [ ] Accept only algorithms in the configured allowlist.
- [ ] Verify signature/MAC before trusting claims; for JWE, authenticate decryption before trusting plaintext.
- [ ] Use a strict JSON parser for payloads, requiring a top-level object.
- [ ] Validate exact types for registered claims and each profile.
- [ ] Never automatically coerce string/number/boolean/null.
- [ ] Validate value ranges and timestamp bounds.
- [ ] Limit nesting depth, member counts, element counts, string lengths, and number sizes.
- [ ] Define clear schemas for custom claims.
- [ ] Run parser differential tests across gateway, backend, and policy services.
- [ ] Maintain negative tests, fuzzing, and regression tests.
- [ ] Never fall back to decode-only when parsing or verification fails.
- [ ] Never log raw tokens or sensitive payloads.

## 19. Verification and Structural Validation Pipeline Diagram

~~~mermaid
flowchart TD
    A[Receive compact JWT] --> B[Bound total size and segments]
    B --> C[Strictly parse protected header]
    C --> D{Duplicates or invalid header schema?}
    D -- Yes --> X[Reject]
    D -- No --> E[Check algorithm allowlist and select trusted key]
    E --> F[Verify signature or authenticate JWE]
    F --> G{Cryptographic protection valid?}
    G -- No --> X
    G -- Yes --> H[Parse Claims Set with bounds]
    H --> I{Valid JSON, no duplicates, depth within bounds?}
    I -- No --> X
    I -- Yes --> J[Validate schema, types, and value ranges]
    J --> K{Claims valid?}
    K -- No --> X
    K -- Yes --> L[Validate iss, aud, timestamps, and profile]
    L --> M{Token valid per profile?}
    M -- No --> X
    M -- Yes --> N[Authorize against resource]
    N --> O[Continue processing]
~~~

The diagram illustrates a general pipeline for cryptographically protected tokens. The protected header must be read early to select the algorithm/key yet remains untrusted; payload claims are used only after the signature is verified or JWE authenticated decryption succeeds.

## 20. Key Principles to Remember

1. JSON with duplicate member names can be interpreted differently across parsers; testing duplicates is part of JWT testing.
2. RFC 7519 and RFC 7515 require parsers to handle duplicates per specific rules; systems may adopt the stricter policy of rejection.
3. Duplicates must be detected after decoding escape sequences, not merely by raw text comparison.
4. A valid signature does not resolve parser differentials or ambiguous schemas.
5. Validate exact JSON types for registered claims, profile claims, and custom claims.
6. Never automatically coerce strings, numbers, booleans, nulls, arrays, and objects.
7. Validate value ranges, lengths, and timestamps in addition to types.
8. Limit token size, segment sizes, nesting depth, member counts, element counts, and parse duration.
9. For signed JWTs, the signing input can be verified before parsing payload into objects; the protected header still requires strict parsing to select algorithm/key.
10. All token-verifying components must agree on schemas and handling; test end-to-end across gateway and resource servers.
11. Fuzzing and property-based testing uncover parser edge cases, yet must run in resource-bounded environments.
12. Parse/validation failures must reject explicitly, never construct partial principals, and never fall back to less secure modes.
13. Never log raw JWTs or sensitive payloads during error investigations.

### Standard References

- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format, Section 4](https://www.rfc-editor.org/rfc/rfc8259#section-4): JSON object member names and behavior on duplicate names.
- [RFC 7519 — JSON Web Token, Sections 4 and 7.2](https://www.rfc-editor.org/rfc/rfc7519): claims, data types, and JWT processing.
- [RFC 7515 — JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515): JOSE Header and JWS verification.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): schema and claim requirements for JWT access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): data types of standard claims such as `email_verified` and `auth_time`.
- [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): resource limits and DoS mitigation.

**Conclusion:** JWTs must be treated as untrusted data structures even when validly signed. Rejecting duplicate members, validating claim types and value ranges, bounding parser depth/size, and maintaining consistent interpretation across all components reduces the risk of authorization bypasses and denial of service.
