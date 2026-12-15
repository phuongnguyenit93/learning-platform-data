# Differences in NumericDate, JSON Types, and Missing Value Handling

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Interoperability and Migration  
> **Scope:** Differences across implementations when serializing, parsing, and verifying NumericDate, JSON types, and absent claims; focused on a language-agnostic interoperability contract independent of Java, Spring, or any specific framework.

Two systems can both comply with the JWT format yet still fail to interpret tokens identically. One side writes timestamps in milliseconds while the other reads them as seconds; one coerces numeric strings into numbers while the other rejects them; one treats `null` the same as a missing claim while the other raises an error; one accepts `aud` as a string while the other accepts only arrays. These discrepancies cause intermittent authentication failures, widen token acceptance windows, or create inconsistent behavior between gateways and resource servers.

Reliable interoperability requires defining a concrete **token profile and JSON contract**. The contract must specify which claims are required, which data types are accepted, time units, precision, leeway, handling of missing/`null` values, audience rules, and behavior for ambiguous JSON. Never rely on implicit coercion or runtime defaults.

## 1. NumericDate in JWT

### 1.1. Unit and Epoch

RFC 7519 defines **NumericDate** as the number of seconds since the Unix epoch at **1970-01-01T00:00:00Z**, ignoring leap seconds. The value is a JSON number.

Common time claims:

| Claim | Meaning | Type per JWT |
|---|---|---|
| **exp** | Time at which the token expires | NumericDate |
| **nbf** | Earliest time at which the token is accepted | NumericDate |
| **iat** | Time at which the token was issued | NumericDate |

NumericDate is not:

- Unix milliseconds.
- Unix microseconds or nanoseconds.
- An ISO 8601 date-time string.
- Local time with a timezone offset.
- Seconds since a custom application-defined epoch.

JSON example:

~~~json
{
  "iat": 1794800000,
  "nbf": 1794800000,
  "exp": 1794803600
}
~~~

The values above are seconds since the Unix epoch and are for illustration only.

### 1.2. Fractional Seconds Are Permitted

NumericDate may be a number with a fractional part. Example:

~~~json
{
  "iat": 1794800000.25,
  "exp": 1794800300.75
}
~~~

Some implementations only support integer seconds; others preserve the fractional part or convert to milliseconds. For interoperability, issuer and verifier must agree on precision.

If there is no business need for sub-second precision, integer seconds are usually simpler and reduce differences across parsers. This is a profile choice to improve compatibility, not a claim that the RFC forbids fractional NumericDate.

If fractional seconds are used:

- Preserve precision throughout parsing, comparison, and serialization.
- Do not round early in one component while keeping the fractional part in another.
- Define boundary handling explicitly.
- Test with values just below, exactly at, and just above expiration/validity boundaries.

### 1.3. JSON Number Does Not Mean Every Runtime Has the Same Numeric Type

JSON has a single `number` value type. Runtimes may map it to integer, decimal, floating-point, or a generic numeric type depending on syntax and parsing library.

All of the following representations are valid JSON numbers:

~~~json
{
  "a": 1700000000,
  "b": 1700000000.0,
  "c": 1.7e9
}
~~~

They can represent the same mathematical value while being placed into different internal types by parsers. The contract must require parsers to accept valid JSON numbers and not automatically convert a JSON string into a number.

### 1.4. Distinguishing Seconds and Milliseconds

| Value | Intended meaning | Is it a valid NumericDate in the right unit? |
|---:|---|---|
| 1700000000 | Unix seconds | Yes |
| 1700000000000 | Unix milliseconds | No |
| 1700000000000000 | Unix microseconds | No |
| 1700000000000000000 | Unix nanoseconds | No |

If an issuer uses milliseconds but a verifier interprets them as seconds, the token may be treated as expiring far in the future. If an issuer uses seconds but a verifier divides again by 1000, the token may be treated as long expired.

Unit cannot be reliably detected simply by guessing the magnitude of a number. A large value might be the wrong unit, but automatically dividing or multiplying to "fix" it causes the verifier to accept out-of-contract data. Reject it or handle it through a controlled migration path.

## 2. Precision, Range, and Numeric Representation Limits

### 2.1. Safe Integers in Floating-Point

Some runtimes use IEEE 754 binary64 for JSON numbers. This type represents all integers accurately in the safe range up to \(2^{53}-1\), but cannot represent every larger integer exactly.

Modern Unix seconds are far below this limit. However, timestamps in microseconds/nanoseconds or unusually large values can exceed the exact representation range.

Risks:

- Two distinct timestamps round to the same value.
- `exp`/`nbf` comparisons diverge at boundaries.
- A value is parsed differently between two runtimes.
- A serializer writes back a number altered by precision loss.

The contract should bound NumericDate within the required business time range and specify explicit handling for out-of-range numbers.

### 2.2. Overflow in Narrow Integer Types

An implementation may store NumericDate in a signed 32-bit integer. Unix seconds exceeding the **2147483647** limit in year 2038 will overflow if unhandled.

Do not check only for the year 2038. Also check for:

- Values larger than the target numeric type's range.
- Negative values.
- Values with a fractional part when the target type accepts only integers.
- Multiplication `seconds × 1000` when converting to milliseconds.
- Addition `exp + leeway` that may overflow.

Use sufficiently wide numeric types or appropriate decimal/time representations, paired with range checks before conversion.

### 2.3. Negative Values

NumericDate is the number of seconds relative to the epoch; representationally, negative numbers indicate points in time before the epoch. A modern access token profile normally has no reason to issue a negative `exp`, but a parser should not assume every negative number is a syntax error.

Distinguish between:

- A value with valid NumericDate syntax/type.
- A value within the range permitted by the profile.
- Whether the time value is valid under the `exp`/`nbf`/`iat` policy.

A negative `exp` is already expired relative to the current time and will be rejected during time validation. If the profile forbids negative timestamps, that rule must be documented explicitly.

### 2.4. Do Not Round Before Verification

Suppose `exp` has a fractional part:

\[
exp = 1700000000.5
\]

If one verifier truncates down to `1700000000` while another keeps `1700000000.5`, the two sides can reach different decisions during the half-second around the boundary.

For interoperability:

- Choose a shared precision.
- Do not truncate/round before comparison.
- Define leeway in the same unit.
- Avoid unnecessary conversions across multiple numeric types.
- Test exact equality and epsilon according to the supported precision.

## 3. JSON Types of Claims

### 3.1. No Implicit Type Coercion

JSON clearly distinguishes number, string, boolean, null, array, and object. A claim whose type is defined by a standard or profile must be validated against that exact type.

For example, the following values are not equivalent:

~~~json
{
  "exp_number": 1700000000,
  "exp_string": "1700000000",
  "exp_null": null,
  "exp_boolean": false,
  "exp_array": [1700000000],
  "exp_object": {"value": 1700000000}
}
~~~

Only `exp_number` is a JSON number matching NumericDate. Do not parse `exp_string`, do not convert `false` to `0`, and do not take the first element of an array.

### 3.2. Common Claim Types

| Claim | Common standard type | Example |
|---|---|---|
| **iss** | StringOrURI (JSON string) | `"https://id.example.com"` |
| **sub** | StringOrURI (JSON string) | `"user-42"` |
| **aud** | StringOrURI or array of StringOrURI | `"orders-api"` or `["orders-api","billing-api"]` |
| **exp** | NumericDate (JSON number) | `1700000300` |
| **nbf** | NumericDate (JSON number) | `1700000000` |
| **iat** | NumericDate (JSON number) | `1700000000` |
| **jti** | StringOrURI (JSON string) | `"token-7f19"` |

Application-specific claims require their own schema: name, type, requiredness, namespace, and semantics. Never use a claim sometimes as a string and sometimes as a number simply because the runtime can auto-convert it.

### 3.3. Do Not Normalize Strings Arbitrarily

For issuer and audience, comparison must follow profile semantics. JWT defines `StringOrURI` and case-sensitive string comparison; do not automatically lowercase, trim whitespace, or normalize URIs speculatively.

For example:

- `https://id.example.com` differs from `https://ID.example.com` under JWT string comparison rules.
- `orders-api` differs from `Orders-API`.
- Do not strip trailing slashes or decode percent-encoding to treat two distinct values as one.

Issuer and audience must be configured identically on both the issuing side and the verifying side.

## 4. Missing Values, `null`, Zero, and Empty

### 4.1. Four States That Must Not Be Conflated

A JSON object can express different states:

~~~json
{}
~~~

~~~json
{"exp": null}
~~~

~~~json
{"exp": 0}
~~~

~~~json
{"exp": ""}
~~~

Meaning:

| State | Data meaning | Handling for a NumericDate claim |
|---|---|---|
| Member absent | Claim absent | Accept only if the profile allows it to be omitted |
| `null` | Member present with value `null` | Wrong type; do not treat as absent |
| `0` | NumericDate equal to epoch | Valid JSON number; evaluate under time policy |
| Empty string | Empty string | Wrong type |

`false`, `[]`, and `{}` are likewise not equivalent to absent. They are JSON values with specific types and must be rejected if incompatible with the claim.

### 4.2. Registered Claims Are Not Automatically Mandatory in Every JWT

RFC 7519 describes registered claims but does not require every JWT to contain all of them. Which claims are mandatory depends on the token profile and contract.

For example:

- One profile may require `exp`, `iat`, `iss`, and `aud`.
- Another business token may require only a custom claim set.
- `nbf` may be absent if the token takes effect immediately upon issuance.

The verifier must enforce required claims according to the profile. If `exp` is required and the token lacks `exp`, reject it; do not assign a default lifetime.

### 4.3. Absent Differs from `null`

If the issuer has no value for an optional claim, the clean approach is usually to omit serializing that member. Writing `null` means the member is present without a normal JSON value; for a typed claim such as NumericDate, this is invalid data type.

Do not use `null` to represent "no expiration" unless the contract explicitly defines those semantics. For access tokens, missing `exp` or `null` `exp` can cause dangerous discrepancies if one verifier skips the check while another rejects it.

### 4.4. Zero Is a Value, Not a Missing State

Checks based on truthiness are error-prone:

~~~text
if not claims.exp:
    treat exp as missing
~~~

This logic can treat `exp: 0` as if the claim were missing. Similarly, `nbf: 0` or `iat: 0` are type-valid numbers even if inappropriate for modern tokens.

Check member presence separately from value validation:

~~~text
if claim "exp" is absent:
    apply required/optional policy
else:
    require JSON number
    validate NumericDate range
    evaluate expiration
~~~

Never use truthiness to decide whether a claim exists.

### 4.5. Empty String, Empty Array, and Empty Object

An empty value is still a present value:

- `iss: ""` is not a valid issuer under the contract.
- `sub: ""` must be rejected if the profile requires a non-empty subject.
- `aud: []` identifies no recipient; verifiers must not accept it as an audience match.
- `scope: ""` is not equivalent to a missing `scope` if the profile gives them different semantics.
- `{}` in a custom claim cannot be treated as absent unless the schema allows it.

Explicitly define whether empty values are valid for each claim; do not apply one blanket rule to all JSON members.

## 5. Audience as String vs. Array

### 5.1. Two Valid Representations

JWT allows `aud` to be either a `StringOrURI` or an array of `StringOrURI`:

~~~json
{
  "aud": "https://api.example.com"
}
~~~

~~~json
{
  "aud": [
    "https://api.example.com",
    "https://reports.example.com"
  ]
}
~~~

A verifier accepting only strings may reject valid tokens using arrays. A verifier accepting only arrays may reject valid tokens using strings. The interoperability contract should state clearly whether both forms are supported per JWT or restricted to one form by profile.

### 5.2. How to Validate Audience

If the resource server has expected audience `https://api.example.com`:

- For string `aud`, compare the string value using exact matching rules.
- For array `aud`, verify that at least one element matches an allowed audience.
- Do not treat an array as a string by joining its elements.
- Do not accept simply because an element shares a prefix with the audience.
- Do not normalize host, path, or case outside the contract.

If the profile requires a specific audience, missing `aud` or non-matching `aud` must be rejected.

### 5.3. Checking Type and Array Elements

Cases:

~~~json
{"aud": 42}
~~~

~~~json
{"aud": ["orders-api", 42]}
~~~

~~~json
{"aud": null}
~~~

~~~json
{"aud": []}
~~~

Do not coerce numbers into strings, skip mistyped elements and continue, or treat `null`/empty array as unrestricted audience. If the profile requires an array of `StringOrURI`, a mistyped element makes the token invalid.

### 5.4. Audience Is Not Scope

Audience answers which resource server the token is intended for. Scope/permission describes which actions are allowed. A token with the right audience but lacking the scope must still be rejected at authorization. A token with the right scope but wrong audience must be rejected even earlier.

Never use one claim as a substitute for the other.

## 6. Different JSON Parsers and Parser Differential Risks

### 6.1. Duplicate Member Names

JSON may contain duplicate member names, for example:

~~~json
{
  "iss": "https://trusted.example",
  "iss": "https://attacker.example",
  "aud": "orders-api"
}
~~~

RFC 7519 requires JWT parsers to either reject objects with duplicate claim names or apply the last-member-wins rule described in the standard. Parsers can diverge if one keeps the first value and another keeps the last.

For new systems, reject duplicate members in security-sensitive positions to eliminate ambiguity. For existing systems, verify the behavior of all participating parsers before making changes.

Sensitive members to test:

- `alg`, `kid`, `typ` in the JOSE header.
- `iss`, `aud`, `exp`, `nbf`, `iat`, `sub`, `jti` in claims.
- Custom claims used for roles, tenant, scope, or delegation.

### 6.2. Member Order and Whitespace

JSON objects carry no semantics based on member order. However, JWS signs over the bytes of the encoded protected header and payload, not over an abstract JSON object.

Therefore:

- Two JSON payloads with different member order can carry the same logical data yet produce different signing inputs.
- Changing whitespace or re-serializing the payload before verification alters the bytes, and the signature will no longer match.
- The verifier must verify the original compact token against the original signing input.
- Never decode JSON and re-serialize it before verifying the signature.

Interoperability does not mean every implementation must serialize JSON identically; it means each side correctly interprets the signed token according to its byte sequence.

### 6.3. Unicode and Claim Names

Claim names and string values must be processed according to JSON/JWT rules. Do not perform Unicode normalization or case folding at one layer when another layer does not do the same.

For identifier claims like `iss`, `sub`, and `aud`:

- Compare according to profile semantics.
- Avoid creating two visually similar representations with different code points.
- If the application requires normalization, perform it at issuance time and store identifiers under one consistent contract.
- Never normalize token data before checking the signature.

### 6.4. JSON Numbers and Parser Coercion

Parsers may:

- Distinguish integers from decimals.
- Parse exponent notation into floating-point.
- Convert large integers into floating-point with precision loss.
- JSON numbers with leading zeros (other than `0` itself) must be rejected under the JSON grammar; permissive parsers accepting this extension create interoperability differentials.
- Automatically coerce types when binding to a model.

Do not let a permissive parser accept a token that downstream validators interpret differently. Test with tokens containing JSON number edge cases and verify all components produce the same outcome.

## 7. Claim Schema and Profile Contract

### 7.1. Defining a Schema for Each Token Profile

A contract should define:

| Attribute | Content |
|---|---|
| Profile ID | Name/version of the token profile |
| Issuer | Exact trusted issuer |
| Audience | Allowed resource server or recipient |
| Required claims | Mandatory claims |
| Optional claims | Claims that may be absent |
| Claim types | JSON type for each claim |
| NumericDate unit | Unix seconds |
| NumericDate precision | Integer seconds or fractional policy |
| Time policy | `exp`/`nbf`/`iat`, leeway, max age |
| Null policy | Whether `null` is rejected or has specific semantics |
| Duplicate policy | Reject duplicate members or apply a uniform rule |
| Unknown claims | Ignore, preserve, or reject per profile |
| Versioning | How to evolve the contract safely |

### 7.2. Conceptual Contract Example

~~~yaml
token_profile:
  id: orders-access-v1
  issuer: "https://id.example.com"
  audience:
    accepted:
      - "https://api.orders.example.com"

claims:
  required:
    iss: string
    aud: string_or_array_of_strings
    sub: string
    exp: numeric_date_seconds
    iat: numeric_date_seconds
    jti: string
  optional:
    nbf: numeric_date_seconds
    scope: string

json_policy:
  reject_wrong_claim_types: true
  reject_null_for_typed_claims: true
  reject_duplicate_members: true
  coerce_string_to_number: false
  numeric_date:
    fractional_seconds: false
    max_supported_epoch_seconds: 4102444800

time_policy:
  clock_leeway_seconds: 30
  max_token_age_seconds: 900
~~~

This is an internal contract example, not an RFC schema. `max_supported_epoch_seconds`, leeway, and max age must be chosen according to the system lifecycle. Choosing integer seconds in the profile is an additional interoperability constraint.

### 7.3. Unknown Claims and Forward Compatibility

JWT allows applications to define private claims. Verifiers can usually ignore unknown claims if the profile does not require processing them; however:

- Required claims must not be missing.
- Claims used for authorization decisions must have an explicit schema.
- Never infer permissions from undefined claims.
- Changing a claim's type must be treated as a contract change.
- Unknown critical JOSE headers must not be ignored when the standard requires handling them.

Distinguish unknown application claims from critical header parameters; they do not share the same semantics.

## 8. Interoperable Verification Pseudocode

### 8.1. Checking Member Presence and JSON Type

~~~text
validateNumericDateClaim(claims, name, required, policy):
    if name is absent:
        if required:
            reject MISSING_REQUIRED_CLAIM
        return ABSENT

    value = claims[name]

    if value is null:
        reject NULL_FOR_NUMERIC_DATE

    if JSON type of value is not number:
        reject INVALID_NUMERIC_DATE_TYPE

    if value is NaN, infinite, out of range, or loses required precision:
        reject INVALID_NUMERIC_DATE_RANGE

    if policy.requires_integer and value has fractional part:
        reject FRACTIONAL_NUMERIC_DATE_NOT_ALLOWED

    return validated NumericDate
~~~

### 8.2. Time Validation

~~~text
validateTimes(claims, now, profile):
    exp = validateNumericDateClaim(
        claims, "exp", profile.requiresExp, profile.numericDate
    )
    nbf = validateNumericDateClaim(
        claims, "nbf", profile.requiresNbf, profile.numericDate
    )
    iat = validateNumericDateClaim(
        claims, "iat", profile.requiresIat, profile.numericDate
    )

    if exp is present and not (now < exp + profile.leeway):
        reject EXPIRED

    if nbf is present and not (now + profile.leeway >= nbf):
        reject NOT_YET_VALID

    if iat is present:
        reject if iat > now + profile.futureIatTolerance
        reject if profile.maxAge exists and now - iat > profile.maxAge

    validate profile-specific relations among iat, nbf and exp
~~~

The pseudocode illustrates leeway and application policy. Equality boundaries must be defined and tested consistently; do not copy these expressions without accounting for the semantics of the library in use.

### 8.3. Audience Validation

~~~text
validateAudience(aud, expectedAudiences):
    if aud is absent:
        reject if audience is required

    if JSON type is string:
        candidates = [aud]
    else if JSON type is array:
        reject if any item is not a string
        candidates = aud
    else:
        reject INVALID_AUDIENCE_TYPE

    reject if candidates is empty
    accept audience check only if an exact allowed value matches
~~~

This is conceptual logic for a contract allowing both `aud` forms. If the profile restricts `aud` to one specific form, the validator must enforce that restriction.

## 9. Common Interoperability Discrepancies Between Implementations

| Discrepancy | Side A behavior | Side B behavior | Mitigation |
|---|---|---|---|
| NumericDate unit | Writes milliseconds | Reads seconds | Contract standardizes on Unix seconds |
| Fractional seconds | Keeps decimal | Truncates to integer | Choose shared precision and test boundaries |
| JSON number | Integer/decimal parser | Binary64 parser | Bound range and validate precision |
| String number | Auto-coerces | Rejects | No coercion; wrong type must reject |
| Missing `exp` | Skips check | Requires `exp` | Profile defines required claims |
| `exp` `null` | Treats as absent | Reports error | `null` does not substitute for absent |
| `exp` zero | Truthiness treats as missing | Evaluates as epoch | Check presence separately from value |
| `aud` string | Accepts | Accepts only arrays | Contract defines union type or restricted form |
| `aud` array | Matches elements | Compares whole array as string | Match each recipient exactly |
| Duplicate `iss` | Takes first member | Takes last member | Reject duplicates or align on standard |
| Large timestamp | 64-bit integer | 32-bit integer | Choose sufficiently wide shared numeric range |
| Unicode string | Normalizes | Compares verbatim | Do not auto-normalize; agree on semantics |
| JSON whitespace | Parses then re-serializes | Verifies original bytes | Verify original compact token, never re-serialize |
| Leeway | 60 seconds | 0 seconds | Single unified policy and measure skew |

## 10. Safe Contract Migration Procedure

### 10.1. Inventory Issued Tokens

Before changing validators, gather statistics from redacted data or a test corpus:

- Issuers and token profiles.
- Which claims are present.
- Rate of missing `exp`/`iat`/`nbf`.
- Whether NumericDate is in seconds or milliseconds.
- Whether fractional values appear.
- Whether `aud` is a string or an array.
- Whether mistyped, `null`, or duplicate claims exist.
- Libraries/runtimes issuing and verifying tokens.

Do not collect raw production tokens into spreadsheets or migration documents. Analyze redacted metadata or use reconstructed test fixtures.

### 10.2. Define the Canonical Profile

Choose a new contract specifying:

- Required/optional claims.
- Exact JSON types.
- NumericDate unit/precision/range.
- Null/missing policy.
- Audience semantics.
- Duplicate member policy.
- Leeway and clock policy.
- Token type/version.

Document the contract as a versioned specification and share it with all producers and consumers.

### 10.3. Create a Conformance Corpus

Build a token fixture suite including:

- Canonical valid tokens.
- Valid tokens with string and array `aud` if the profile supports both.
- `exp`/`nbf` boundaries.
- Fractional NumericDate if supported.
- Missing/`null`/zero/wrong type.
- Large numbers and seconds vs. milliseconds.
- Duplicate members and malformed JSON.
- Issuer/audience/profile mismatches.

Every implementation runs the same corpus and produces equivalent results. Record results by library/runtime version to catch regressions.

### 10.4. Roll Out Producers First, Consumers Second

A safe rollout approach:

1. Publish the canonical profile and test suite.
2. Update producers to issue tokens conforming to the new profile.
3. Update consumers to validate strictly against the new profile.
4. During the transition phase, if legacy tokens must be supported, create a separate legacy profile with explicit conditions, issuer, and end date.
5. Never relax the new validator for all tokens just for legacy data compatibility.
6. Monitor rates of legacy tokens, mistyped claims, and anomalous timestamps.
7. Retire the legacy profile after the published migration deadline.

Never silently patch old tokens by converting milliseconds to seconds or coercing strings inside production verifiers. If migration is needed, do it via token re-issuance at the issuer/flow or a narrowly scoped adapter with a clear end date.

### 10.5. Avoid Dual-Parser Ambiguity

During rollout, never let a single endpoint try multiple parsers/semantics arbitrarily until one accepts. Select the profile based on configured trust context, then verify with one deterministic semantics.

If multiple versions must be supported:

- Distinguish them by verified issuer, audience, `typ`, or version claim per the contract.
- Never use unverified claims to expand trust.
- Never allow a legacy parser to accept algorithms or key types forbidden by the new profile.
- Record an explicit end-of-support date.

## 11. NumericDate and JSON Types Test Matrix

| ID | Input/scenario | Expected outcome |
|---|---|---|
| I01 | `exp` is JSON number integer seconds, unexpired | Pass time check |
| I02 | `exp` is millisecond timestamp | Reject per profile; do not auto-divide |
| I03 | `exp` is string `"1700000000"` | Reject wrong JSON type |
| I04 | `exp` is `null` | Reject `null` for NumericDate |
| I05 | `exp` is boolean `false` | Reject wrong type |
| I06 | `exp` is array/object | Reject wrong type |
| I07 | `exp` absent when profile requires it | Reject missing required claim |
| I08 | `exp` absent and profile allows optional | Skip `exp` check per contract |
| I09 | `exp = 0` | Recognize as present number; evaluate against time |
| I10 | `exp` is fractional seconds | Accept or reject per precision policy |
| I11 | `exp` uses valid exponent notation | Parse with same JSON number semantics |
| I12 | `exp` exceeds supported numeric range | Reject cleanly |
| I13 | `exp` overflows narrow integer type | Reject, no wraparound |
| I14 | `exp` near year 2038 limit | No overflow in representation |
| I15 | `nbf` absent | Handle per optional/required policy |
| I16 | `nbf` `null` | Reject wrong type |
| I17 | `iat` in the future beyond tolerance | Reject per future-time policy |
| I18 | `iat` exceeds maximum age | Reject per profile |
| I19 | `aud` is matching string | Pass audience check |
| I20 | `aud` is array with one matching element | Accept if profile supports array |
| I21 | `aud` is number or `null` | Reject wrong type |
| I22 | `aud` array contains non-string element | Reject |
| I23 | `aud` is empty array | Reject as no valid recipient specified |
| I24 | `iss` differs in case or differs from configured string | Reject exact issuer mismatch |
| I25 | Duplicate `exp`/`iss`/`aud` | Reject per duplicate policy |
| I26 | JSON member order/whitespace altered after signing | Signature must be verified on original bytes; re-serialize then verify must fail |
| I27 | Claim name with different case | Do not treat as the same claim |
| I28 | Token has unknown optional private claim | Handle per forward-compatibility policy |
| I29 | Token has required claim with wrong type | Reject |
| I30 | Gateway and API parse same fixture | Consistent type/time/audience results |
| I31 | Legacy issuer emits milliseconds during migration | Legacy profile accepts only if explicitly configured and time-bounded |
| I32 | Legacy adapter auto-converts units for all issuers | Test must FAIL; no global coercion |

## 12. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using milliseconds in JWT | Verifier treats token as valid far too long or at wrong time | Issue NumericDate in seconds |
| Coercing string to number | Different parsers yield different outcomes | Strict JSON type validation |
| Treating `null` as absent | Schema-invalid tokens pass validation | Distinguish member presence from `null` |
| Using truthiness to check claim | Zero values treated as missing | Check presence separately |
| Using 32-bit integer | Overflow when timestamp exceeds range | Wide numeric type and range check |
| Truncating fractional seconds | Boundary divergence across verifiers | Precision contract and no early truncation |
| Ignoring `aud` array | Rejects valid tokens or checks recipient wrongly | Support union type per contract |
| Converting array to string | Broken audience semantics | Compare each element |
| Lowercasing issuer/audience | Improperly expands trust | Exact comparison per profile |
| Parsers picking different duplicate members | Gateway and API disagree | Reject duplicates and use consistent parser |
| Re-serializing JSON before verify | Alters signing input | Verify original token bytes |
| Not defining required claims | One side accepts missing `exp`, another rejects | Versioned profile |
| Coercion for indefinite legacy compatibility | Preserves ambiguous data | Time-bounded migration profile |

## 13. Interoperability and Migration Checklist

**NumericDate**

- [ ] Use UTC Unix epoch seconds.
- [ ] Specify integer vs. fractional seconds explicitly.
- [ ] Define range and precision bounds.
- [ ] Do not auto-convert milliseconds/microseconds.
- [ ] Prevent overflow when converting or adding leeway.
- [ ] Test `exp`/`nbf`/`iat` boundaries and clock tolerance.

**JSON types and claims**

- [ ] Schema defines types for each claim.
- [ ] No coercion of string/boolean/null to number.
- [ ] Distinguish absent, `null`, zero, and empty.
- [ ] Required claims defined per profile.
- [ ] `aud` string/array handled per contract.
- [ ] `iss`, `sub`, `aud` compared per exact semantics.
- [ ] Consistent duplicate member policy.

**Parser and signature**

- [ ] Verify original compact token; never re-serialize before verifying.
- [ ] Parser has explicit semantics for numbers, duplicate members, and Unicode.
- [ ] Gateway, issuer, and resource server use the same conformance corpus.
- [ ] Unverified claims are never used to grant permissions.

**Migration**

- [ ] Legacy token inventory is redacted.
- [ ] Canonical profile has version and owner.
- [ ] Legacy profile has scope, telemetry, and end date.
- [ ] No global coercion or fallback.
- [ ] Producer/consumer rollout follows a plan.
- [ ] Regression suite runs after library upgrades.

**Key takeaway:** JWT interoperability depends on all parties understanding the same JSON contract. NumericDate uses seconds; JSON numbers are not strings; absent differs from `null`, zero, and empty; `aud` may be a string or an array per JWT semantics; duplicate members and precision can introduce parser differentials. Define a versioned profile, enforce strict type validation, preserve exact token bytes during verification, and validate against a shared conformance corpus before migrating.

## References

- [RFC 7519 — JSON Web Token (JWT), Sections 2, 4.1 and 7.2](https://www.rfc-editor.org/rfc/rfc7519): NumericDate, registered claims, audience, and parsing JWTs.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON numbers, object member names, strings, and interoperability.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): profile-based validation, issuer/audience, and parser considerations.
- [RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): example access token contract with required claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signing input and verification on the original representation.
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): textual timestamps to contrast with NumericDate.
- [RFC 5905 — Network Time Protocol Version 4](https://www.rfc-editor.org/rfc/rfc5905): time synchronization for distributed systems.
