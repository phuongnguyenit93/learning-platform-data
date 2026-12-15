# `nbf`: When a JWT Becomes Valid

## 1. What Does `nbf` Represent?

In a JSON Web Token (JWT), **`nbf` (Not Before)** is a *registered claim* that identifies the time before which the token **must not be accepted for processing**. Under this timing rule, the recipient may accept the token only when the current time has reached or passed the `nbf` mark.

According to [RFC 7519, Section 4.1.5](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.5), the `nbf` claim identifies the time at which the JWT starts to be valid. If the processing party's current time is still earlier than this mark, the token is not yet permitted for use. The verifier may allow a small leeway to accommodate clock skew between systems.

Example payload:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-7821",
  "aud": "https://api.example.com/inventory",
  "nbf": 1893452460,
  "exp": 1893456000
}
```

In this example, the token is accepted under the `nbf` rule only from timestamp `1893452460` onward (assuming no leeway). Before that mark, the token is still considered not yet active, even if its signature is valid and all other claims are correct.

`nbf` helps the recipient answer the question: **"Has this token reached the time when it is permitted to be used?"** This claim is especially useful when a token is minted ahead of time but must be usable only starting at a defined future moment.

## 2. `nbf` Uses NumericDate

The value of `nbf` must be a **NumericDate** as defined in [RFC 7519, Section 2](https://www.rfc-editor.org/rfc/rfc7519#section-2). NumericDate represents the number of seconds since the Unix epoch:

```text
1970-01-01T00:00:00Z
```

This is a UTC reference point, ignoring leap seconds. NumericDate may be an integer or a non-integer value to represent fractional seconds.

Example:

```json
{
  "nbf": 1893452460
}
```

Data formats to distinguish:

| JSON value | Assessment | Reason |
| --- | --- | --- |
| `1893452460` | Valid type | Integer NumericDate, in seconds |
| `1893452460.5` | Valid type | NumericDate with fractional seconds |
| `"1893452460"` | Invalid | JSON string, not a numeric value |
| `null` | Invalid | Not a NumericDate |
| `true` | Invalid | Boolean is not a NumericDate |
| `{ "seconds": 1893452460 }` | Invalid | Object is not a NumericDate |

Do not coerce strings into numbers and do not guess units from the magnitude of the value. A number mistakenly minted in milliseconds still has JSON type `number`; type checking alone cannot prove a unit error. Both sides must agree on NumericDate in seconds, test issued tokens, and optionally enforce reasonable policy time bounds. Never silently divide by 1,000 based on guesswork.

If the system's current clock is provided in milliseconds, convert it to seconds before comparing:

```text
nowEpochSeconds = currentUnixTimeMilliseconds / 1000
```

Do not compare `nbf` in seconds directly against a current time in milliseconds. Also preserve sufficient precision if the system uses NumericDate with fractional seconds.

## 3. Activation Boundary: Before, Exactly At, and After `nbf`

Without leeway, the basic rule is:

\[
\text{currentTime} \geq \text{nbf}
\]

Unlike `exp`, the `nbf` boundary is inclusive of the declared timestamp itself:

| Current time | Result per `nbf` | Explanation |
| --- | --- | --- |
| `nbf - 1` second | Reject | Still before the activation time |
| Exactly `nbf` | Pass `nbf` check | Activation time has arrived |
| `nbf + 1` second | Pass `nbf` check | Activation time has passed |

Example with `nbf = 1893452460`:

```text
now = 1893452459  -> not yet active
now = 1893452460  -> active per nbf
now = 1893452461  -> active per nbf
```

This means `nbf` is not "the last second you must wait." It is the moment from which the token can be accepted under this rule. The token must still satisfy other conditions such as signature, issuer, audience, expiration, token type, and permissions.

## 4. Clock Skew and Leeway for `nbf`

The clocks of the authorization server and resource server can drift apart. For example, the issuer creates a token with `nbf` at 10:00:00 UTC, while the API's clock is running 20 seconds slow. The API may continue rejecting the token briefly after it has already become active according to the issuer's clock.

RFC 7519 permits the verifier to apply a small leeway to handle clock skew. Let:

- `nbf`: the activation timestamp in the JWT.
- `now`: the current time at the verifier.
- `L`: a non-negative leeway, in seconds.

The `nbf` acceptance condition with leeway can be expressed as:

\[
\text{now} + L \geq \text{nbf}
\]

When `L = 0`, the system requires `now >= nbf`. When `L > 0`, the system may accept the token up to `L` seconds before the `nbf` mark according to the verifier's clock.

Example with `nbf = 1893452460`, `L = 30` seconds:

| Current time | `nbf` check result | Explanation |
| --- | --- | --- |
| `1893452429` | Reject | `now + 30` is still less than `nbf` |
| `1893452430` | Accept within leeway | `now + 30` equals `nbf` |
| `1893452459` | Accept within leeway | Inside the tolerance window |
| `1893452460` | Accept | Reached exact `nbf` |
| `1893452461` | Accept | Past `nbf` |

Leeway has two sides: it reduces errors due to skewed clocks, yet also allows tokens to be accepted earlier than the start time published by the issuer. Therefore:

- Set only a small leeway with a clear operational rationale; RFC 7519 notes this is usually no more than a few minutes.
- Synchronize clocks with a trusted time source and monitor drift.
- Use a consistent policy across resource servers.
- Do not inflate leeway to cover up unsynchronized clocks.
- Recognize that leeway alters the effective acceptance boundary at the verifier.

Do not interpret leeway as the issuer having changed `nbf`. The claim keeps the timestamp declared by the issuer; leeway is the tolerance the recipient chooses to apply during verification.

## 5. Is `nbf` Mandatory in Every JWT?

At the generic JWT level, `nbf` is an **optional** registered claim. RFC 7519 does not require every JWT to contain this claim. When `nbf` is present, the processor must enforce its timing rule; if it is absent, no not-before constraint is provided by `nbf`.

However, a profile, protocol, or application policy may require this claim. If the integration contract mandates `nbf`, tokens lacking the claim must be rejected. Never assume `nbf` is always present or synthesize a fallback value when the claim is missing.

| Situation | Appropriate behavior |
| --- | --- |
| JWT has no `nbf`, profile does not require it | Do not apply a not-before check; continue other checks |
| Profile or policy requires `nbf` but token lacks the claim | Reject |
| `nbf` is present and is a valid future NumericDate | Do not accept until the time condition is met |
| `nbf` is present with an invalid data type | Reject invalid token |
| `nbf` is present and already in the past | `nbf` check passes, though the token must still pass all other checks |

For access tokens or tokens guarding sensitive resources, whether to require `nbf` should follow the profile and business requirements. Do not add the claim merely to appear secure if the system has no need to defer activation; equally, do not ignore the claim when the issuer uses it to constrain activation time.

## 6. Distinguishing `nbf` from `iat` and `exp`

The three time claims are related but not interchangeable:

| Claim | Name | Meaning | Typical time condition |
| --- | --- | --- | --- |
| `iat` | Issued At | Time when the token was issued | Records issuance time; policy may reject overly old tokens or unreasonable issuance timestamps |
| `nbf` | Not Before | Time when the token begins to be accepted | `now >= nbf` (leeway may apply) |
| `exp` | Expiration Time | Time when the token expires | `now < exp` (leeway may apply) |

Example:

```json
{
  "iat": 1893452400,
  "nbf": 1893452460,
  "exp": 1893456000
}
```

In this example:

- `iat` states that the token was issued at `1893452400`.
- `nbf` states that the token is not accepted before `1893452460`.
- `exp` states that the token expires on or after `1893456000`.

Thus, a token can be created in advance and scheduled to take effect later. `iat` does not automatically authorize token usage; a token issued at 09:00 with `nbf` at 10:00 must still be rejected at 09:30.

Do not confuse `iat` with `nbf`: `iat` records issuance time, whereas `nbf` sets the start-of-acceptance boundary. Also do not confuse `nbf` with `exp`: one sets the start boundary, the other sets the end boundary.

## 7. Combining `nbf` and `exp`: The Token Validity Window

When a JWT contains both `nbf` and `exp`, the two claims together define a usable time window. Without leeway, the timing condition can be expressed as:

\[
\text{nbf} \leq \text{now} < \text{exp}
\]

The start of the interval is inclusive (`now = nbf` is accepted per `nbf`), whereas the end is exclusive (`now = exp` is rejected per `exp`).

Example:

```json
{
  "nbf": 1893452460,
  "exp": 1893456000
}
```

| Current time | Result across both claims |
| --- | --- |
| `1893452459` | Reject: before `nbf` |
| `1893452460` | Pass timing check: at `nbf` |
| `1893454200` | Pass timing check: within validity window |
| `1893455999` | Pass timing check: before `exp` |
| `1893456000` | Reject: reached `exp` |

If `nbf` is greater than or equal to `exp`, no normal validity window satisfies both conditions without leeway. Issuers should avoid minting tokens with empty or inverted intervals; recipients can reject such cases under token format and consistency policies.

With leeway, conditions are typically checked separately for each claim:

\[
\text{now} + L_{nbf} \geq \text{nbf}
\]

\[
\text{now} < \text{exp} + L_{exp}
\]

`L_nbf` and `L_exp` are tolerances for each boundary; some systems share a single leeway configuration. Never accidentally add leeway twice or interpret a tolerance value in different units across components.

## 8. Use Cases for `nbf`

`nbf` is useful when the issuer must mint a token prior to use while delaying when the token becomes acceptable.

### Scheduled Token Activation

A scheduling system might generate a token for a work session starting at 08:00 the next day. The token is issued in advance for distribution or staging, while `nbf` is set to the session start time. The resource server rejects the token prior to that mark.

### Time-Windowed Access

A resource may be accessible only within a fixed time window. The issuer places `nbf` at the start of the window and `exp` at the end. The resource server checks both claims to ensure the token is used neither before nor after the granted window.

### Future-Effective Approval Workflows

An authorization decision may be approved today while taking effect tomorrow. A token representing that grant can carry a future `nbf`. Early token creation does not mean the grant is usable immediately.

These examples illustrate only how timing claims work. `nbf` does not itself verify work schedules, approval status, location, device, or other business conditions. If those conditions change, the system still needs appropriate permission updates or revocation mechanisms.

## 9. `nbf` Does Not Replace Cryptographic Verification and Authorization

A JWT payload can be read without verifying its signature. In JWS, the payload is typically only Base64URL-encoded, not encrypted. Thus, an attacker can craft or modify a payload to assert an `nbf` already in the past.

Example unverified payload:

```json
{
  "sub": "user-7821",
  "nbf": 1
}
```

A small `nbf` value does not prove the issuer actually minted the token with that timestamp. The recipient must verify the JWT's cryptographic protection per format and profile, restrict algorithms and keys via trusted configuration, and only then use claims for decision-making.

Furthermore, `nbf` is solely a timing constraint. Reaching `nbf` does not mean the user is allowed to perform any operation. The recipient must still check:

- `iss`: the token comes from a trusted issuer.
- `aud`: the token was issued for the intended receiving resource.
- `exp`: the token has not expired.
- Token type/profile: the token is being used for its intended purpose.
- Scopes, roles, or business permissions: the subject is authorized for the specific action.
- Revocation or login session state if the system requires early invalidation.

A token with a valid signature and a satisfied `nbf` must still be rejected for the wrong issuer, wrong audience, expiration, or insufficient permissions.

## 10. Safe `nbf` Verification Flow

A resource server can apply the following general workflow:

1. Check the JWT structure and verify the signature/MAC or corresponding cryptographic protection.
2. Read claims only from the verified token.
3. If the profile requires `nbf`, confirm the claim is present.
4. If the claim is present, confirm its value is a valid NumericDate.
5. Retrieve the current time from a trusted clock in the same unit of seconds.
6. Check `now + leeway >= nbf` per configured policy.
7. Check `exp`, issuer, audience, token type, and other conditions.
8. Accept the token only if all mandatory policy checks pass.

Illustrative pseudocode:

```text
REQUIRE_NBF = false
CLOCK_SKEW_LEEWAY_SECONDS = 30

function notBeforeSatisfied(claims, nowEpochSeconds):
    if claims.nbf is missing:
        return not REQUIRE_NBF

    if claims.nbf is not a valid NumericDate:
        return false

    return nowEpochSeconds + CLOCK_SKEW_LEEWAY_SECONDS >= claims.nbf

function validateRequest(token):
    claims = verifyTokenAndReadClaims(token)

    if verification failed:
        reject("invalid token")

    now = trustedCurrentUnixTimeInSeconds()

    if not notBeforeSatisfied(claims, now):
        reject("token is not active yet or required nbf is missing")

    if not expirationIssuerAudienceAndOtherChecksPass(claims, now):
        reject("token does not satisfy validation policy")

    accept(claims)
```

This is policy-illustrating pseudocode, not a specific library's API. The example sets `REQUIRE_NBF = false` to illustrate generic JWTs where this claim is optional. For profiles or applications that require `nbf`, configure the corresponding policy and reject tokens missing the claim. In practice, use a well-maintained JWT library with explicit leeway and validation settings rather than building a custom parser and cryptographic verifier.

## 11. Common Mistakes When Handling `nbf`

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Accepting tokens before `nbf` | Token gets used earlier than the issuer permitted | Check `now >= nbf` or the defined leeway rule |
| Using `now > nbf` instead of `now >= nbf` | Falsely rejects tokens at the exact start time | Use an inclusive boundary on `nbf` per RFC |
| Confusing `nbf` with `iat` | Assumes an issued token is immediately usable | Distinguish issuance time from activation time |
| Confusing `nbf` with `exp` | Inverts timing rules | `nbf` is an inclusive lower bound; `exp` is an exclusive upper bound |
| Reading `nbf` from an unverified payload | Attacker can alter the start timestamp | Verify cryptographic protection before trusting claims |
| Comparing seconds with milliseconds | Tokens are rejected or accepted incorrectly | Normalize time to NumericDate in seconds |
| Accepting strings or arbitrary data types | Malformed data may slip past checks | Enforce strict NumericDate type checks |
| Excessive leeway | Tokens can be accepted too early | Use only small, controlled tolerance |
| Skipping `nbf` when required by profile | Inactive tokens get used prematurely | Enforce profile rules and reject when missing or unmet |
| Treating satisfied `nbf` as full authorization | Subject may access beyond permissions | Independently check audience, scopes, roles, and business policy |
| Not checking the relationship between `nbf` and `exp` | Tokens with empty or inverted windows may be issued | Check consistency per profile and policy |

## 12. Real-World Scenario

A service provider schedules a warehouse access session from 09:00 to 11:00 UTC. The token is issued at 08:30 UTC so the device can pre-fetch it, but it must be usable only once the session starts:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "warehouse-operator-17",
  "aud": "https://api.example.com/inventory",
  "iat": 1893486600,
  "nbf": 1893488400,
  "exp": 1893495600,
  "scope": "inventory.read inventory.update"
}
```

The resource server verifies the token and enforces both `nbf` and `exp`:

- Before 09:00 UTC: the token is rejected because `nbf` has not been reached.
- From 09:00 until before 11:00 UTC: the time conditions pass; issuer, audience, and permission checks must still pass.
- At or after 11:00 UTC: the token is rejected due to `exp`.

The fact that the device downloaded the token at 08:30 does not alter its activation time. If the session schedule is canceled at 08:45, `nbf` also has no awareness of the cancellation; the system needs token revocation or session-state checks to prevent the token from being used at 09:00.

## 13. `nbf` Test Scenarios

Suppose the system supports an optional `nbf` and configures a 30-second leeway. Test at a minimum:

| Case | Expected outcome | Objective |
| --- | --- | --- |
| `nbf` is a valid future NumericDate, outside leeway | Reject | Token not yet active |
| `now + L` is one second less than `nbf` | Reject | Lower boundary check |
| `now + L` equals `nbf` | Pass `nbf` check | Inclusive boundary check |
| `now` equals `nbf`, leeway is 0 | Pass `nbf` check | Exact activation time |
| `now` greater than `nbf` | Pass `nbf` check | Already past activation time |
| `nbf` missing and not required by profile | Do not reject on `nbf` alone | Optional claim |
| `nbf` missing when required by profile | Reject | Profile-mandated claim |
| `nbf` is a string, boolean, object, or `null` | Reject | NumericDate type validation |
| `nbf` unusually far off due to accidental issuance in milliseconds | Handle per configured time bounds and issuance contract | Unit errors cannot be determined from `number` type alone; do not auto-convert |
| Valid `nbf` but invalid signature | Reject entire token | Never trust unverified claims |
| Valid `nbf` but `exp` has passed | Reject entire token | Independent upper-bound check |
| `nbf` greater than or equal to `exp` | Reject per consistency policy | No normal validity window |
| Valid `nbf` but wrong issuer or audience | Reject entire token | `nbf` does not replace other checks |

Also test fast and slow verifier clocks, zero leeway, maximum configured leeway, and time-retrieval failures. If trusted time cannot be retrieved, the system must never default to treating `nbf` as satisfied.

## 14. Key Principles to Remember

1. `nbf` defines the time before which a JWT is not accepted; without leeway, the token passes only when `now >= nbf`.
2. `nbf` uses NumericDate, measured in seconds since the UTC Unix epoch; not milliseconds or date-time strings.
3. `nbf` is optional in generic JWTs; a profile or application policy may mandate it.
4. At the exact `nbf` mark, the token satisfies the not-before condition; it is an inclusive boundary.
5. Leeway can allow a token to be accepted earlier than `nbf`; configure only a small, controlled tolerance.
6. `iat` is issuance time, `nbf` is activation time, and `exp` is expiration time.
7. When both `nbf` and `exp` are present, ensure a consistent validity interval and check both boundaries independently.
8. Use claims only after verifying cryptographic protection; `nbf` does not replace issuer, audience, token type, or permission checks.

### Standard References

- [RFC 7519 — JSON Web Token (JWT), Sections 2 and 4.1.5](https://www.rfc-editor.org/rfc/rfc7519): definitions of NumericDate and the `nbf` claim.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): practices for verifying signatures, algorithms, keys, and contextual claims.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and claim validation requirements.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token validation rules under OpenID Connect.

**Conclusion:** `nbf` establishes the earliest time a JWT can be accepted. The recipient must validate NumericDate on verified claims, enforce the `now >= nbf` boundary with a small leeway if needed, and then continue checking expiration, issuer, audience, token type, and permissions.
