# NumericDate: Seconds Since the Unix Epoch and the Milliseconds Mistake

## 1. What Is NumericDate?

In a JSON Web Token (JWT), time-based claims such as `exp`, `nbf`, and `iat` use the **NumericDate** value type. This is a numeric value representing the number of seconds elapsed since:

```text
1970-01-01T00:00:00Z
```

This reference point is called the **Unix Epoch**. According to [RFC 7519, Section 2](https://www.rfc-editor.org/rfc/rfc7519#section-2), NumericDate is the number of seconds from the Unix Epoch in UTC to the specified time, ignoring leap seconds. The calculation matches the POSIX Seconds Since the Epoch convention, in which every day has exactly 86,400 seconds; the RFC also permits non-integer values.

Example:

```json
{
  "iat": 1700000000,
  "nbf": 1700000060,
  "exp": 1700003600
}
```

All values above are in **seconds**, not milliseconds. They represent the issuance time, activation time, and expiration time, respectively.

Key takeaway: **NumericDate is a representation of a point in time, not a complete validation rule**. The semantics and validation checks for each claim still depend on that claim and the JWT profile in use.

## 2. The Unix Epoch and How to Read a NumericDate

The Unix Epoch is the absolute point in time at 00:00:00 UTC on January 1, 1970. NumericDate measures the distance in seconds from that mark.

Examples:

| NumericDate | Corresponding UTC time |
| --- | --- |
| `0` | `1970-01-01T00:00:00Z` |
| `1` | `1970-01-01T00:00:01Z` |
| `86400` | `1970-01-02T00:00:00Z` |
| `1700000000` | `2023-11-14T22:13:20Z` |

Because each day is treated as 86,400 seconds, the basic relationship is:

\[
\text{NumericDate} = \text{seconds from Unix Epoch to UTC time}
\]

And when converting back to a timestamp:

\[
\text{UTC DateTime} = \text{Unix Epoch} + \text{NumericDate seconds}
\]

NumericDate stores neither timezone names nor offsets. It represents an absolute instant in time. For example, the same instant may be displayed as `2023-11-14T22:13:20Z` in UTC or as a local time with a different offset; the NumericDate value remains identical.

When converting a local date-time into a NumericDate, first determine the exact timezone and offset at that instant, then convert to UTC. Never drop timezone information and treat local time as UTC.

## 3. NumericDate Is Seconds, Not Milliseconds

This is the most common integration mistake when minting or verifying JWTs. Many time APIs return timestamps in milliseconds, while JWT NumericDate uses seconds.

Relationship between the two units:

\[
1\ \text{second} = 1000\ \text{milliseconds}
\]

Therefore:

\[
\text{epochSeconds} = \frac{\text{epochMilliseconds}}{1000}
\]

Example for the same instant:

| Unit | Value |
| --- | ---: |
| Unix timestamp in seconds | `1700000000` |
| Unix timestamp in milliseconds | `1700000000000` |

When creating a JWT, if the time source returns milliseconds, convert to seconds before writing into a NumericDate claim. When verifying, also ensure `now` and the claim value use the same unit.

### Consequences of Confusing Units

Suppose the intended instant is `1700000000` seconds, but the issuer writes `1700000000000` into `exp` because it forgot to divide by 1,000. The recipient compares the current time in seconds against a much larger `exp` value, causing the token to appear unexpired for an extraordinarily long time.

Other cases:

| Claim | Milliseconds-instead-of-seconds error | Common consequence when recipient expects seconds |
| --- | --- | --- |
| `exp` | Value is 1,000 times larger than intended | Token may be accepted for an abnormally long duration |
| `nbf` | Value is 1,000 times larger than intended | Token may be treated as not yet active for a very long time |
| `iat` | Value exceeds current time in seconds | Token may appear future-dated or yield a huge negative token age |

The reverse mistake is also hazardous: if the verifier reads `now` in milliseconds while the claim is in seconds, `now` is thousands of times larger than `exp` and tokens are rejected immediately.

Do not use digit count as a rule to determine the unit. Digit counts vary by era and timestamp type; a large number can still be a type-valid NumericDate while violating the integration contract. The issuer and recipient must agree on the unit, test real values, and enforce reasonable policy bounds. Never automatically divide or multiply by 1,000 based on guesswork.

## 4. JSON Data Type of NumericDate

NumericDate is represented as a **JSON number**. Type-valid examples:

```json
{
  "iat": 1700000000,
  "nbf": 1700000060.5,
  "exp": 1700003600
}
```

RFC 7519 permits non-integer values, so fractional seconds can be represented. However, the issuer and recipient must agree on the practical precision supported by the system.

Type-invalid examples:

```json
{
  "iat": "1700000000",
  "nbf": "2023-11-14T22:14:20Z",
  "exp": null
}
```

| Value | Assessment | Explanation |
| --- | --- | --- |
| `1700000000` | Valid type | JSON number representing seconds |
| `1700000000.5` | Valid type | JSON number with fractional part |
| `"1700000000"` | Invalid type | Numeric string is not a JSON number |
| `"2023-11-14T22:13:20Z"` | Invalid type | ISO 8601 string is not a NumericDate |
| `null` | Invalid type | Not a number |
| `true` | Invalid type | Boolean is not a number |
| `[]` or `{}` | Invalid type | Array/object is not a number |

Do not perform arbitrary coercion from strings, booleans, or objects to numbers. If a claim is present with the wrong type, the safe action is to reject the token under format/profile rules rather than trying to interpret an ambiguous value.

## 5. Integers, Fractional Seconds, and Precision

NumericDate does not have to be solely an integer. A value like `1700000000.25` represents an instant 250 milliseconds after `1700000000`.

```json
{
  "iat": 1700000000.25
}
```

In many systems, whole-second precision is sufficient. In that case, the issuer can use integer seconds. If fractional seconds are used, both sides must ensure serialization, parsing, and comparison do not lose precision in ways that affect boundary decisions.

Do not arbitrarily round before comparing. For example, rounding an `exp` timestamp up to the next second can extend acceptance; rounding down can cause premature rejection. Rounding rules, if any, must be an explicit part of the data contract and policy.

### Numeric Type Limits

JSON defines `number`, yet languages and JSON parsers store numbers in different internal types. Some environments use IEEE 754 floating-point numbers; others support 64-bit integers or decimal types.

Notes:

- For modern timestamps in seconds, values generally fall within the range represented accurately by common numeric types.
- Very large integers can exceed floating-point precision limits, causing adjacent seconds to collapse to the same value.
- Signed 32-bit integers are insufficient for all modern timestamps and face the Year 2038 problem.
- Do not coerce NumericDate into a 32-bit integer if current and future timestamps must be supported.
- Validate finite values and reasonable ranges per policy; avoid overflow, infinity, or unrepresentable values after parsing.

For systems requiring wide time spans or high precision, choose numeric types and JSON libraries with adequate range, and test round-trips from issuance through verification.

## 6. Negative Values and Times Before the Unix Epoch

By definition, NumericDate is the number of seconds from the Unix Epoch to a UTC time. Therefore, negative numbers can represent instants prior to `1970-01-01T00:00:00Z`.

Arithmetic examples:

| NumericDate | UTC instant |
| --- | --- |
| `-1` | `1969-12-31T23:59:59Z` |
| `0` | `1970-01-01T00:00:00Z` |
| `1` | `1970-01-01T00:00:01Z` |

However, whether a negative NumericDate is accepted in a specific token type depends on the profile and application policy. For example, an access token issued in the modern era has no valid reason to carry an `iat` prior to the Unix Epoch. A system may reject such values by policy, while distinguishing that rule from the core definition of NumericDate.

Do not enforce `value >= 0` as if it were the universal definition of NumericDate. Define valid time ranges according to claim type, profile, and business requirements.

## 7. Seconds per Day and Ignoring Leap Seconds

RFC 7519 specifies that NumericDate ignores **leap seconds**. Under the POSIX convention referenced by the RFC, every day is treated as exactly 86,400 seconds.

This means NumericDate is not an astronomical clock tracking individual leap seconds. Standard JWT systems do not add an extra second to NumericDate calculations on days containing a leap second.

Therefore:

- Use consistent Unix/POSIX time rules when creating and verifying tokens.
- Do not manually insert or subtract leap seconds into NumericDate values.
- Do not convert timestamps by assuming every local date-time has the same UTC offset.
- Let standard date-time libraries handle UTC and timezone conversions rather than computing calendar days/months manually.

## 8. Which Claims Use NumericDate?

In standard JWTs, three common time-based registered claims use NumericDate:

| Claim | Full name | Meaning | Basic time condition |
| --- | --- | --- | --- |
| `iat` | Issued At | Time when the token was issued | Can be used to compute token age; the claim itself sets no max-age |
| `nbf` | Not Before | Time when the token begins to be valid | Not accepted before `nbf`; satisfied at `nbf` |
| `exp` | Expiration Time | Time when the token expires | Not accepted at or after `exp` |

Example of a JWT carrying all three claims:

```json
{
  "iat": 1700000000,
  "nbf": 1700000060,
  "exp": 1700003600
}
```

Without leeway, the validity window can be expressed as:

\[
\text{nbf} \leq \text{now} < \text{exp}
\]

`iat` records issuance time; it does not replace `nbf` or `exp`. Max-age based on `iat` is an additional policy defined by a profile or application.

### All Three Time Claims Can Be Optional

At the generic JWT level, `iat`, `nbf`, and `exp` are optional registered claims. A specific profile or protocol may require one or more of them. For example, the JWT access token profile in RFC 9068 mandates the relevant time claims per its specification. Recipients must follow the chosen profile rather than assuming every JWT shares the same claim set.

## 9. Leeway and Clock Skew Are Not Part of NumericDate

NumericDate represents only a point in time. It contains no information about clock offset or verification tolerance.

Clocks on the issuer and recipient may be skewed. RFC 7519 allows the processor to apply a small tolerance, usually no more than a few minutes, when checking `exp` and `nbf`.

With a non-negative leeway `L`:

**Checking `nbf`:**

\[
\text{now} + L \geq \text{nbf}
\]

**Checking `exp`:**

\[
\text{now} < \text{exp} + L
\]

Leeway can allow a token to be accepted earlier than `nbf` or later than `exp`, depending on the boundary being checked. It is a verifier-side policy and does not alter the NumericDate value inside the token.

For `iat`, a system may enforce its own policy to reject issuance times too far in the future or cap token age. The RFC defines how `iat` is represented, while future-skew and max-age thresholds must come from the profile or application policy.

Do not add leeway multiple times across verification layers. Standardize on seconds, configure tolerances explicitly, and synchronize clocks against a trusted time source.

## 10. Workflow for Creating and Verifying NumericDate

A general workflow can proceed as follows.

### When Issuing a JWT

1. Obtain the current instant from a trusted clock.
2. Convert the time to a Unix timestamp in UTC seconds.
3. Compute the `iat`, `nbf`, and `exp` marks per policy and token type.
4. Write values as JSON numbers, not strings or millisecond timestamps.
5. Serialize the payload and protect the token with appropriate cryptography.
6. Test tokens after serialization to verify values neither shifted units nor lost precision.

### When Verifying a JWT

1. Validate the structure and verify the signature/MAC or corresponding cryptographic protection.
2. Read claims from the verified token.
3. Validate NumericDate data types and policy ranges per profile.
4. Obtain the current time in seconds using the same Unix Epoch convention.
5. Apply timing rules for `nbf`, `exp`, `iat`, and max-age if required.
6. Continue checking issuer, audience, token type, permissions, and revocation state.
7. Accept the token only if all mandatory conditions pass.

Pseudocode illustrating conversion and validation:

```text
function toNumericDate(epochMilliseconds):
    return epochMilliseconds / 1000

function validateNumericDate(value):
    if value is not a JSON number:
        return false

    if value is not finite:
        return false

    if value is outside the supported policy range:
        return false

    return true

function validateJwtTimeClaims(claims, nowEpochSeconds, leewaySeconds):
    if claims.exp is required and missing:
        return false

    if claims.exp exists:
        if not validateNumericDate(claims.exp):
            return false
        if nowEpochSeconds >= claims.exp + leewaySeconds:
            return false

    if claims.nbf exists:
        if not validateNumericDate(claims.nbf):
            return false
        if nowEpochSeconds + leewaySeconds < claims.nbf:
            return false

    return true
```

This pseudocode illustrates the concepts, not a specific library's API. The `supported policy range` must be defined by the system; do not invent a single limit for every type of JWT. The example also illustrates only `exp` and `nbf`; if enforcing `iat`, add NumericDate checks, future-timestamp checks, and max-age per policy.

## 11. Common Mistakes When Working with NumericDate

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Writing milliseconds into a seconds claim | Severely distorted token lifetime or activation time | Convert to seconds before serializing |
| Comparing seconds with milliseconds | Token accepted far too long or rejected immediately | Normalize both sides to seconds |
| Writing timestamps as strings | Claim has wrong JSON type | Write JSON numbers |
| Writing ISO 8601 strings into `exp`, `nbf`, or `iat` | Non-compliant with NumericDate type | Convert UTC instant to seconds |
| Using local time without timezone | Timestamps shifted by offset | Resolve timezone and convert to UTC |
| Manually adding leap seconds | Timestamps diverge from NumericDate convention | Ignore leap seconds per RFC/POSIX |
| Inconsistent rounding | Acceptance boundary shifts | Agree on precision and rounding rules |
| Using 32-bit integers for modern timestamps | Overflow or Year 2038 failure | Use a numeric type with adequate range |
| Parsing large numbers with insufficient floating-point precision | Precision loss at distant times | Select appropriate numeric types and parsers; test round-trips |
| Guessing units or coercing types automatically | Malformed tokens are interpreted inconsistently | Reject invalid data and fix the issuance contract |
| Trusting NumericDate from an unverified payload | Attackers can alter time claims | Verify cryptographic protection before trusting claims |
| Assuming every JWT requires all of `iat`, `nbf`, `exp` | Falsely rejects valid tokens under another profile | Follow the chosen profile and policy |

## 12. Real-World Scenario: Milliseconds Bug Makes Tokens Not Expire

An authorization server creates access tokens with a 15-minute lifetime. The system's time source returns milliseconds, yet the issuer writes that value directly into `exp`:

```json
{
  "iat": 1700000000000,
  "exp": 1700000900000
}
```

Meanwhile, the resource server reads `now` as standard NumericDate, in seconds. When comparing `now` to `exp`, `exp` is enormously larger than the current time in seconds. The token can keep passing expiration checks far beyond the intended 15 minutes.

The correct values in seconds for the same instants should be:

```json
{
  "iat": 1700000000,
  "exp": 1700000900
}
```

If both sides mistakenly use milliseconds, things may appear to work inside a closed system, but the data violates JWT NumericDate. Another integrator using a standard library will interpret the values in seconds, potentially with severe consequences. Enforce the standard unit at the issuer and run interoperability tests across systems.

## 13. NumericDate Test Scenarios

Include the following test cases for each time-based claim:

| Case | Expected outcome | Objective |
| --- | --- | --- |
| NumericDate is a valid integer in seconds | Parses successfully | Integer form |
| NumericDate has fractional seconds | Parses per supported precision | Non-integer form |
| Value is a numeric string | Reject | No string coercion |
| Value is an ISO 8601 string | Reject | Strict JSON number type |
| Value is `null`, boolean, array, or object | Reject | Strict type checking |
| Millisecond time source converted to seconds | Value equals expected instant | Unit conversion verification |
| Milliseconds written directly into claim | Caught by contract/range checks | Prevent unit bugs |
| Clock and claim use the same seconds unit | Accurate comparison | Avoid unit mismatch |
| Non-UTC date-time converted properly | Same instant yields same NumericDate | Timezone verification |
| Value prior to Unix Epoch | Handled per definition and policy | Negative timestamp check |
| Value with fractional part through serialize/parse | No precision loss beyond policy | Round-trip verification |
| Timestamp exceeds numeric range in use | Reject or handle per explicit policy | Prevent overflow/precision loss |
| `exp` at exact boundary | Reject at or after `exp` without leeway | Claim semantics check |
| `nbf` at exact boundary | Accept at or after `nbf` without leeway | Claim semantics check |
| `iat` in the future | Handled per future-skew policy | Issuance timestamp check |

Integration tests should mint tokens in one component and verify them in another rather than testing conversion helpers in isolation. This catches parser, precision, and unit discrepancies across platforms.

## 14. Key Principles to Remember

1. NumericDate is the number of seconds since the UTC Unix Epoch `1970-01-01T00:00:00Z`, ignoring leap seconds.
2. NumericDate is a JSON number, never a numeric string or ISO 8601 date-time string.
3. NumericDate uses seconds, whereas many time APIs return milliseconds; convert explicitly by dividing by 1,000.
4. NumericDate can be an integer or non-integer; agree on precision and rounding behavior.
5. Never use local time without resolving timezone and converting to UTC.
6. Choose numeric types with adequate range and precision; avoid 32-bit integers, overflow, and precision loss.
7. NumericDate only represents a point in time; `iat`, `nbf`, and `exp` have different usage rules.
8. Leeway is a verifier-side policy, not part of the NumericDate value.
9. Use time claims only after verifying cryptographic protection and adhering to the corresponding JWT profile.

### Standard References

- [RFC 7519 — JSON Web Token (JWT), Sections 2 and 4.1.4–4.1.6](https://www.rfc-editor.org/rfc/rfc7519): definitions of NumericDate and time claims `exp`, `nbf`, `iat`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): time claims and rules in the JWT access token profile.
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): timezone-aware date-time format commonly used when exchanging time data.
- [The Open Group Base Specifications — POSIX Seconds Since the Epoch](https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/V1_chap04.html): POSIX time convention referenced by RFC 7519.

**Conclusion:** NumericDate represents an instant in time as seconds since the UTC Unix Epoch. When creating and verifying JWTs, use JSON numbers in seconds, handle timezones and precision consistently, avoid milliseconds confusion, and enforce the distinct rules for `iat`, `nbf`, and `exp`.
