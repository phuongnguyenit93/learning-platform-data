# Designing Claims Schemas and Type Validation

## 1. Why Is a Claims Schema Needed?

A **JSON Web Token (JWT)** carries a set of claims (*JWT Claims Set*) represented as a JSON object. Each claim is a name–value pair. For example, `sub` can identify the subject, `aud` identifies the intended recipient, and `tenant_id` can indicate the tenant under a system's contract.

If an issuer emits `exp` as a number but the consumer reads it as a string, or one party sends `roles` as an array while the other expects a string, the two components will not interpret the token the same way. Type mismatches can cause valid requests to be rejected; more dangerously, inconsistent type coercion or default fallbacks can introduce access control vulnerabilities.

A **claims schema** describes the structure and constraints of the Claims Set accepted by a token profile. It typically specifies:

- Which claims are allowed and which claims are required.
- The JSON type of each claim: string, number, boolean, array, or object.
- The structure of elements inside arrays/objects.
- Length limits, item counts, value ranges, and formatting rules.
- Relationships that must be checked across multiple claims.
- How missing, wrongly typed, invalid, or unknown claims are handled.

A schema is part of the **contract between issuer and consumer**. It helps both sides generate, validate, and evolve tokens consistently. A schema does not replace signature verification, issuer/audience validation, or authorization decisions.

## 2. A Claims Set Is a JSON Object

### 2.1. Distinguishing Header, Payload, and Claims

A JWT in JWS compact serialization typically has three parts: JOSE header, payload, and signature. The payload contains the Claims Set. The header describes protection/representation metadata for the token, such as the signing algorithm or content type.

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
       |                  |                    |
       |                  |                    +-- Integrity protection
       |                  +-- JWT Claims Set (JSON object)
       +-- JOSE Header (protection mechanism metadata)
```

For example, `alg` is a parameter in the JOSE header; `iss`, `sub`, and `exp` are claims in the payload. Do not place header validation rules into the Claims Set schema, and do not treat a header field as a business claim.

JWTs may also be encrypted using JWE or nested within JOSE structures. In those cases, the decryption/verification flow depends on the accepted token type and profile. Regardless of the protection mechanism used, the consumer must only trust the Claims Set after completing cryptographic verification and required token constraint checks.

### 2.2. Basic JSON Data Types

JSON defines six value types:

| JSON Type | Example | Usage in Claims |
| --- | --- | --- |
| String | `"user_42"` | Identifiers, names, codes, scopes per contract |
| Number | `1893456900` | NumericDate such as `exp`, `iat`, `nbf`; other numeric values if defined by contract |
| Boolean | `true` | True/false flags, e.g., custom verification-status claims |
| Object | `{"id":"store_17"}` | Structured groups of information when genuinely needed by contract |
| Array | `["read","write"]` | Lists of audiences, roles, or multi-valued attributes |
| Null | `null` | Explicit empty value; valid only if permitted by contract |

Data types are part of the contract. The following values are **not equivalent**:

```json
{
  "exp": 1893456900,
  "enabled": true,
  "roles": ["order_reader", "order_creator"],
  "tenant_id": "tenant_17"
}
```

and:

```json
{
  "exp": "1893456900",
  "enabled": "true",
  "roles": "order_reader,order_creator",
  "tenant_id": 17
}
```

In the second example, `exp` is a string, `enabled` is a string, `roles` is a string, and `tenant_id` is a number. If the contract requires a number, boolean, array of strings, and string tenant ID, the token must be rejected. Do not coerce types automatically just to make data "look valid".

## 3. Types and Semantics of Registered Claims

RFC 7519 defines data types and semantics for common registered claims. When designing a schema, reflect those definitions accurately.

| Claim | Type per RFC 7519 | Key Rules |
| --- | --- | --- |
| `iss` | StringOrURI | Issuer identifier string; consumer matches against trusted issuers |
| `sub` | StringOrURI | Subject identifier string within issuer/contract scope |
| `aud` | StringOrURI or array of StringOrURI | Token may be intended for one or more recipients |
| `exp` | NumericDate | Expiration time |
| `nbf` | NumericDate | Time before which token is not accepted |
| `iat` | NumericDate | Time at which token was issued |
| `jti` | String | JWT identifier |

**StringOrURI** is a JSON string value as defined by RFC 7519. If the string contains a colon (`:`), it must be a valid URI per RFC definition. Do not turn `iss`, `sub`, or `aud` into numbers or objects.

**NumericDate** represents seconds since the Unix epoch per RFC 7519 conventions. Values may be integers or numbers with fractional parts; they are not date-time strings and not milliseconds. Schemas should use the number type. If an application profile allows only non-negative timestamps or restricts to a specific time range, document that as an application profile constraint.

An important point: RFC 7519 does not require every JWT to contain `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, and `jti`. **The required list is determined by the system's token profile.** APIs typically need stricter rules than the base standard to ensure specific intended use.

## 4. Designing a Schema Around Consumer Needs

### 4.1. Start from the Decisions the API Must Make

Do not copy an entire database schema into a JWT. Determine:

1. Which consumer receives the token and for what purpose was the token issued?
2. What information does the consumer need to determine the subject, context, and operation scope?
3. Which claims are needed on every request, and which are needed only for certain request types?
4. Which data is stable enough to carry in a token, and which data must be fetched from a live source?
5. Where must the consumer reject a missing or wrongly typed claim?

For example, a multi-tenant orders API may require `iss`, `sub`, `aud`, `exp`, and `tenant_id`. The API may accept `scope` to check endpoint access scope. Fine-grained roles or permissions on an individual order may still need to be checked against policies and current data.

### 4.2. Classifying Required, Optional, and Conditional

| Level | Meaning | Example |
| --- | --- | --- |
| **Required** | Must be present in every token under the profile | `iss`, `aud`, `exp` in the example API's access token |
| **Optional** | May be present or absent; absence does not invalidate the token if the related feature is unused | `jti` when the profile does not require per-JWT identification |
| **Conditional** | Mandatory when a business condition holds | `tenant_id` required for multi-tenant APIs; `device_id` required only for device-bound tokens |

Do not confuse **optional** with **nullable**. An optional claim may be omitted. A nullable claim is present with a `null` value. These two states differ and should be accepted only when explicitly described in the schema.

### 4.3. Value Constraints

Beyond data types, a schema can define:

- `minLength`, `maxLength`: string length bounds.
- `pattern`: string pattern, when a stable, controlled format exists.
- `minimum`, `maximum`: numeric bounds per application policy.
- `minItems`, `maxItems`, `uniqueItems`: array bounds and element uniqueness requirements.
- `required`: properties that must exist within an object.
- `enum`: allowed values when the value domain is small and stable.
- `additionalProperties`: whether properties outside the listed ones are permitted.

Do not impose arbitrary limits that reject valid tokens. Conversely, do not leave strings, arrays, or objects unbounded, as that can increase memory usage, parsing time, and processing overhead.

## 5. JSON Schema Example for an Access Token

JSON Schema is a common way to describe JSON structure and constraints. The example below uses **JSON Schema Draft 2020-12** for an orders API access token profile. This is an illustrative application-defined schema, not a mandatory schema for every JWT.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["iss", "sub", "aud", "exp", "tenant_id"],
  "properties": {
    "iss": {
      "type": "string",
      "minLength": 1
    },
    "sub": {
      "type": "string",
      "minLength": 1
    },
    "aud": {
      "oneOf": [
        {
          "type": "string",
          "minLength": 1
        },
        {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {
            "type": "string",
            "minLength": 1
          }
        }
      ]
    },
    "exp": {
      "type": "number"
    },
    "nbf": {
      "type": "number"
    },
    "iat": {
      "type": "number"
    },
    "jti": {
      "type": "string",
      "minLength": 1
    },
    "tenant_id": {
      "type": "string",
      "minLength": 1,
      "maxLength": 128
    },
    "scope": {
      "type": "string",
      "maxLength": 2048
    },
    "roles": {
      "type": "array",
      "uniqueItems": true,
      "items": {
        "type": "string",
        "minLength": 1,
        "maxLength": 128
      }
    }
  },
  "additionalProperties": false
}
```

Notable decisions in this schema:

- `required` mandates `iss`, `sub`, `aud`, `exp`, and `tenant_id` because this is the example multi-tenant access token profile. These fields are not mandatory in every JWT.
- `aud` accepts a string or an array of strings per RFC 7519 types; the array must contain at least one element with no duplicates.
- `exp`, `nbf`, and `iat` are numbers because they represent NumericDate values.
- `roles` is an array of strings per private contract. JWT does not define a `roles` claim or the meaning of those roles.
- `additionalProperties: false` enforces a strict profile: unlisted claims are rejected. Use this option only when issuer and consumer agree on the exact claim set; if compatible extensibility is needed, design a controlled extension policy.

The schema above validates types and structural constraints. It is **not sufficient** to prove `iss` is a trusted issuer, `aud` contains the current API, `exp` has not passed, or the user is permitted to access an order. Those conditions require dedicated semantic and policy validation steps.

Additionally, `type: "string"` only verifies the JSON type. It does not fully enforce the **StringOrURI** rule of RFC 7519, under which strings containing `:` must be valid URIs. If the profile requires this rule, add appropriate URI checks during semantic validation; do not assume every JSON Schema validator automatically enforces that format rule.

## 6. Type Validation and Semantic Validation

### 6.1. Validate Types Before Interpretation

Consumers should verify exact JSON types before using claims:

| Claim | Valid per Example Schema | Type Mismatch Example |
| --- | --- | --- |
| `iss` | String | `{"iss": 17}` |
| `sub` | String | `{"sub": null}` |
| `aud` | String or array of strings | `{"aud": 17}` |
| `exp` | Number | `{"exp": "1893456900"}` |
| `tenant_id` | String | `{"tenant_id": 17}` |
| `roles` | Array of non-empty strings | `{"roles": "admin"}` |

Do not perform type coercion such as turning numbers into strings, converting `"false"` into boolean false, splitting a comma-delimited string into an array, or treating `null` as an absent claim. If an issuer changes a data type, that is a contract change requiring version and compatibility management.

### 6.2. Format and Value-Domain Validation

A value of the right type can still have an invalid format. For instance, `tenant_id` is a string but could be empty, too long, or contain characters disallowed by tenant ID conventions. A `roles` array could contain empty strings or values outside the published set of roles.

Set explicit constraints when the data domain is stable:

```json
{
  "tenant_id": "tenant_17",
  "roles": ["order_reader", "order_creator"]
}
```

If the contract specifies that roles may only come from `order_reader`, `order_creator`, and `order_manager`, the consumer must check every element against that list. Do not accept arbitrary values just because they are strings.

For identifiers, clearly define uniqueness scope, casing, and reusability. Do not automatically lowercase characters or strip characters to "fix" received identifiers unless the contract defines such normalization.

### 6.3. Cross-Claim Relationship Validation

Structural schemas often cannot express all temporal and business constraints. Consumers also need to check:

- `exp` must be greater than the current time, optionally allowing a small, explicitly bounded clock skew.
- If `nbf` is present, the token must not be accepted before that time, accounting for policy-defined clock skew.
- If `iat` is present, verify the token was not issued too far in the future and does not exceed the profile's maximum allowed age.
- If the profile requires temporal ordering, confirm `iat <= exp` and `nbf <= exp`; this is an additional profile rule.
- `aud` must contain the exact identifier of the receiving API, not merely any non-empty string.
- `iss` must match an exact trusted issuer for the token type and audience under evaluation.
- `tenant_id` must fall within the scope the issuer is authorized to assert; when accessing a resource, the resource's tenant must be verified separately.

Do not use a schema to replace real-clock time checks or cross-claim relationship checks. These comparisons must be performed in the profile's token validation step.

## 7. Token Validation Flow and Schema Checking

Schema validation must sit inside a complete token verification pipeline. A general processing flow:

```text
Receive token
    |
    v
Check size, segment count, and encoding structure
    |
    v
Parse JOSE header safely, enforce algorithm/key allowlist
    |
    v
Verify JWS signature or decrypt JWE per allowed profile
    |
    v
Parse Claims Set into JSON object
    |
    v
Check duplicate claim names and JSON structure
    |
    v
Validate schema: required, type, format, bounds, arrays, objects
    |
    v
Validate semantics: iss, aud, exp, nbf, iat, token type
    |
    v
Evaluate policies: subject, tenant, scope, roles, resource
    |
    v
Accept or reject request
```

The exact order depends on JWT type and library, but one rule holds: **never use unverified claims to grant access or mutate state**. The header must be read to select the verification path, yet header values are also untrusted data until cryptographic protection is verified.

### 7.1. Input Limits Before Validation

Tokens are external input. Before deep parsing, enforce sensible limits on:

- Total token size and payload size.
- Nesting depth of objects/arrays.
- Number of claims and number of array elements.
- Length of claim names and string values.
- Supported numeric ranges, exponent sizes, and numeric precision.
- Processing time and resource consumption allowed for the parser.

Limits must match realistic token profiles; limits that are too small can reject valid tokens, while overly large limits create opportunities for resource exhaustion. Never truncate data to turn an invalid token into a valid one.

### 7.2. Duplicate Claim Names and JSON Parsers

RFC 7519 requires claim names in a Claims Set to be unique. Parsers must reject objects with duplicate names or handle them per the last-member-wins rule allowed by the RFC. For security-sensitive data, reject duplicate names to prevent different components from interpreting one token in two ways.

Duplicate detection must occur before the parser converts the object into a map/dictionary and silently overwrites earlier values. If a library lacks duplicate-detection support, choose a suitable parser or add a validation step that preserves duplicate-key visibility.

### 7.3. Fail Closed When a Required Claim Is Invalid

If an endpoint requires `tenant_id` and the token is missing the claim, has the wrong type, or has an invalid value, do not take a default tenant from the client and do not infer it from another claim. Reject the operation and log at a safe level. Logs should not record full tokens or sensitive payload data.

For unknown claims, apply a clear policy: unrelated extension claims may be ignored if the profile permits, but never use an unknown claim to grant permissions. Strict profiles may reject all claims outside an allowlist.

## 8. Distinguishing Schema Validation from Authorization

A Claims Set passing schema validation proves only that the data conforms structurally to the contract. It does not prove that all assertions are true in reality or that the subject is allowed to perform an action.

For example, a token has:

```json
{
  "iss": "https://id.example.org",
  "sub": "user_42",
  "aud": "https://orders.example.org",
  "exp": 1893456900,
  "tenant_id": "tenant_17",
  "scope": "orders:read",
  "roles": ["order_reader"]
}
```

The token may match the schema, have a valid signature, and be unexpired. Yet when the user reads `order_777`, the API must still check:

1. Does the order actually belong to `tenant_17`?
2. Does the user have an authorized relationship with the order?
3. Do the role or scope apply to the action and current state?
4. Was the account or membership revoked since the token was issued?

If the order belongs to a different tenant or the user is not allowed to view that specific order, the request must be denied. A schema does not replace resource-level authorization checks.

## 9. Schema Versioning and Compatibility Management

### 9.1. Which Changes Are Compatible?

| Change | Compatibility Risk | Handling Approach |
| --- | --- | --- |
| Add new optional claim | Legacy consumers may ignore; strict consumers may reject | Add only when unknown-claim policy and allowlist permit |
| Add claim to required list | Older tokens without the new field will be rejected | Release a new schema/profile with a migration roadmap |
| Change string to number | Legacy consumers may hit type errors or unsafe coercion | Treat as incompatible change; use a new claim/version |
| Narrow enum or value limits | Previously valid tokens may be rejected | Audit currently issued data before enforcing |
| Change semantics while keeping name | Consumers may make wrong decisions | Do not change semantics in place; create a new name or contract version |
| Remove legacy claim | Legacy consumers may lack required data | Deprecate following a schedule and maximum token lifetime |

### 9.2. Version Identification

If a system needs multiple claim profiles in parallel, it can use a contract version configured per issuer/audience, token type, or an explicitly defined version claim. Do not assume a custom `version` field carries standard meaning in JWT.

The consumer must determine which schema applies from **trusted configured context**. Never allow an unverified version claim to select a schema with weaker requirements. If using a version claim in the payload, use it only after token verification and still bind it to allowed issuers, audiences, and token types.

### 9.3. Contract Testing Between Issuer and Consumer

Every schema change should share a common test suite:

- Minimal valid token with required claims.
- Valid token with optional claims.
- Missing each required claim individually.
- Wrong type for every JSON data type.
- Empty strings, oversized strings, pattern mismatches, or out-of-enum values.
- Empty arrays, oversized arrays, duplicate elements, or wrongly typed elements.
- Wrongly typed NumericDate, too far in the future, or invalid temporal ordering.
- Unknown claims, duplicate claim names, and malformed JSON.
- Wrong issuer/audience, invalid signature, or expired token.
- Legacy tokens during schema transition windows.

Tests must verify both accept/reject outcomes and the absence of side effects when a token is rejected.

## 10. Common Design Pitfalls

| Mistake | Why It Is Dangerous | Mitigation |
| --- | --- | --- |
| Storing NumericDate as string | Parsers or validators may interpret inconsistently | Use JSON number per RFC 7519 |
| Using `null` instead of optional claim | Consumers may treat null as present with wrong type | Clearly distinguish absent vs. nullable |
| Automatic type coercion | String `"false"` can be misread; malformed data gets accepted | Enforce strict type checking, no coercion |
| Checking only claim existence | Values may be wrong type, empty, or out of valid domain | Validate type, constraints, and semantics |
| Treating schema as signature verification | Attackers can craft schema-valid payloads without trust | Verify cryptographic protection before using claims |
| Using `additionalProperties: false` without extension strategy | New tokens may be rejected by older consumers | Define versioning and unknown-claims policy |
| Allowing unbounded objects/arrays | Increases memory and CPU exhaustion risk | Enforce size, depth, and item-count limits |
| Checking only `scope` while ignoring resources | Endpoint-level permission gets confused with access to all objects | Enforce resource-level authorization |

## 11. Self-Check Scenario

An API requires access tokens matching this schema:

- `iss`: string and must be a configured issuer.
- `sub`: non-empty string.
- `aud`: string or array of strings containing the current API.
- `exp`: number as NumericDate.
- `tenant_id`: non-empty string.

The received token contains:

```json
{
  "iss": "https://id.example.org",
  "sub": "user_42",
  "aud": ["https://orders.example.org"],
  "exp": "1893456900",
  "tenant_id": "tenant_17"
}
```

**Question:** Can the token be accepted simply because `exp` represents a number that looks like a Unix timestamp?

**Answer:** No. `exp` is a string, whereas the schema requires a number. Do not coerce the string to a number. The token must be rejected under the profile; the issuer must fix its token issuance. Once the type is correct, the consumer still must validate signature, issuer, audience, actual time, and business permissions.

Another scenario: a token matches the schema and has `tenant_id = "tenant_17"`, but the requested order belongs to `tenant_99`. The API must deny access because a valid schema does not prove permission to access the resource.

## 12. Takeaways

Designing a claims schema means defining the **data structure a token type commits to providing**: which names are required, which types are allowed, which value domains are valid, and how related conditions must be checked. Use RFC-compliant JSON types for registered claims, strictly define custom claims, and manage schema changes with a clear roadmap.

**Type validation is a necessary condition, not a sufficient one.** An API should use claims only after verifying the token against the right issuer, audience, purpose, and time constraints; the final decision must still obey business policies and resource-level permissions.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT Claims Set, StringOrURI, NumericDate, and registered claims.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON data types, objects, and arrays.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): vocabulary and rules for describing JSON schemas.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security practices when verifying and using JWTs.
