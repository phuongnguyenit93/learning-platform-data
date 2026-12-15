# `iat`: JWT Issued-At Time and Maximum Age Policies

## 1. What Does `iat` Represent?

In a JSON Web Token (JWT), **`iat` (Issued At)** is a *registered claim* identifying the time at which the token was issued. This claim indicates when the token was created according to the issuer's clock.

According to [RFC 7519, Section 4.1.6](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.6), the `iat` value is a `NumericDate`. This claim can be used to determine the age of the JWT. `iat` itself does not make a token become active, does not set an expiration time, and does not prove that the user just authenticated at that moment.

Example payload:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-7821",
  "aud": "https://api.example.com/inventory",
  "iat": 1893452400,
  "exp": 1893456000
}
```

In this example, `iat` records the issuance timestamp; `exp` sets the expiration timestamp. The two claims answer different questions:

- `iat`: When was the token issued?
- `exp`: From what time onward is the token no longer accepted?

`iat` enables the recipient to evaluate whether a token is fresh or stale under a maximum-age policy. This can be useful when the system wants to limit how long a token may be used, even if `exp` is set further in the future.

## 2. `iat` Uses NumericDate

The value of `iat` must be a **NumericDate** as defined in [RFC 7519, Section 2](https://www.rfc-editor.org/rfc/rfc7519#section-2). NumericDate is the number of seconds since the Unix epoch:

```text
1970-01-01T00:00:00Z
```

This is a UTC reference point, ignoring leap seconds. NumericDate may be an integer or a non-integer value representing fractional seconds.

Example:

```json
{
  "iat": 1893452400
}
```

Data formats to distinguish:

| JSON value | Assessment | Reason |
| --- | --- | --- |
| `1893452400` | Valid type | Integer NumericDate, in seconds |
| `1893452400.5` | Valid type | NumericDate with fractional seconds |
| `"1893452400"` | Invalid | JSON string, not a numeric value |
| `null` | Invalid | Not a NumericDate |
| `true` | Invalid | Boolean is not a NumericDate |
| `{ "seconds": 1893452400 }` | Invalid | Object is not a NumericDate |

Do not coerce strings into numbers and do not guess units based on magnitude. A value mistakenly minted in milliseconds still has JSON type `number`; type checking alone cannot prove a unit mistake. The issuer and recipient must agree on NumericDate in seconds, test issued data, and optionally apply reasonable policy bounds. Never silently divide by 1,000 based on guesswork.

If the system's clock provides time in milliseconds, convert it to seconds before comparing:

```text
nowEpochSeconds = currentUnixTimeMilliseconds / 1000
```

Do not compare `iat` in seconds directly against a current time in milliseconds. Also preserve sufficient precision if the system uses NumericDate with fractional seconds.

## 3. `iat` Is Issuance Time, Not User Authentication Time

This is a critical distinction when using JWTs in login systems.

`iat` tells you **when the current token was issued**. It does not necessarily tell you:

- When the user entered their password or completed authentication.
- When the user performed MFA.
- When the login session started.
- When the user most recently interacted with the application.

For example, a user logs in at 08:00 and receives a refresh token. At 10:00, the client uses the refresh token to request a new access token. The new access token has an `iat` near 10:00, even though the last user authentication still occurred at 08:00.

If the system needs to verify **authentication freshness**, it must use protocol-appropriate information. In OpenID Connect, the `auth_time` claim represents when the user was authenticated; when requesting recent authentication via `max_age`, the client checks `auth_time` per OpenID Connect rules. Never substitute `iat` for `auth_time`.

| Information | Meaning | Must not be interpreted as |
| --- | --- | --- |
| `iat` | Time when the token was issued | Time when the user logged in or completed MFA |
| `auth_time` (OpenID Connect) | Time when the user was authenticated | Time when the current access token was created |
| Session start time | Per the system's session-management model | Issuance time of every token in the session |
| Last activity time | Most recent interaction recorded by the system | Token issuance time |

Distinguishing these timestamps avoids a classic design flaw: refreshing a new access token and treating the user as having just re-authenticated, even though refreshing may not require re-entering credentials.

## 4. Is `iat` Mandatory in Every JWT?

At the generic JWT level, `iat` is an **optional** registered claim. RFC 7519 does not require every JWT to contain this claim. When present, it must carry a valid NumericDate value.

However, a specific profile or protocol may require `iat`. For example:

- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) includes `iat` in the set of mandatory claims for JWT access tokens under that profile.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html#IDToken) requires ID tokens to contain the `iat` claim and specifies how to verify ID tokens.

Consequently, the recipient's policy must specify clearly:

| Situation | Appropriate behavior |
| --- | --- |
| JWT has no `iat`, profile does not require it, and no max-age applies | Do not apply `iat`-based checks; continue other checks |
| Profile or max-age policy requires `iat` but token lacks the claim | Reject |
| `iat` is present and is a valid NumericDate | Apply time checks per profile/policy |
| `iat` is present with an invalid data type | Reject invalid token |
| `iat` lies in the future beyond allowed tolerance | Reject per time-validation policy |

Do not silently treat a token lacking `iat` as newly issued. Without an issuance timestamp, the system cannot compute token age from this claim.

## 5. Computing Token Age from `iat`

When `iat` and the current time use the same NumericDate unit, token age can be calculated as:

\[
\text{tokenAge} = \text{now} - \text{iat}
\]

Where:

- `now`: current time at the verifier, in seconds since the Unix epoch.
- `iat`: issuance time recorded in the JWT, also in seconds.
- `tokenAge`: elapsed time since the token was issued.

Example:

```text
iat = 1893452400
now = 1893453000

tokenAge = 1893453000 - 1893452400
         = 600 seconds
         = 10 minutes
```

If `now` is less than `iat`, the resulting token age is negative. This can happen due to clock skew or an `iat` value in the future. The system should not ignore this case; it needs a policy for handling future timestamps and clock skew.

Token age is the time elapsed since the token was issued, not the remaining time before expiration. Remaining lifetime per `exp` is calculated from `exp - now`; the two calculations serve different policies.

## 6. Maximum Token Age Policy

RFC 7519 allows using `iat` to determine JWT age, yet **does not define a single universal maximum age for all tokens**. The recipient or profile must set a threshold suited to the use case.

For example, an API may enforce a policy that an access token must be no older than 15 minutes at request-processing time. Then:

\[
\text{now} - \text{iat} \leq \text{maxAge}
\]

With `maxAge = 900` seconds:

| Token age | Max-age policy result | Explanation |
| --- | --- | --- |
| 899 seconds | Pass max-age check | Below the limit |
| 900 seconds | Pass max-age check | Exactly at the limit if policy uses `<=` |
| 901 seconds | Reject | Exceeded the limit |

The boundary above is an example of a chosen policy. A system may define a different handling rule, but it must be stated explicitly and applied consistently across components.

### Why Use Max-Age When `exp` Already Exists?

`exp` and max-age constrain two different aspects:

- `exp` is the absolute expiration time recorded in the token by the issuer.
- Max-age is the token-age limit enforced by the recipient or profile during processing.

For instance, a token is issued at 08:00 with `exp` at 12:00, yet an API accepts only tokens with a maximum age of 15 minutes. At 08:20, the token has not reached `exp` yet has exceeded max-age, so the API rejects it.

Max-age can act as a tighter constraint than `exp`. When both are enforced, the token must simultaneously be unexpired per `exp` and within max-age per `iat`.

### Choosing a Max-Age Threshold

No single threshold fits every application. Consider:

- The token type and the resources the token can access.
- The sensitivity of the data and operations.
- The `exp` lifetime set by the issuer.
- How often clients can obtain new tokens.
- How tokens are refreshed and revocation capabilities.
- Clock skew between the issuer and recipients.
- Business requirements for fresh authentication or MFA.

Avoid setting max-age so short that clients constantly have to fetch new tokens, but also avoid setting it too long merely to reduce refresh calls. Choose the threshold based on your threat model and test under realistic operational conditions.

## 7. Handling Future-Dated `iat` and Clock Skew

Clocks on the issuer and recipient can be skewed relative to each other. As a result, a valid token may have an `iat` slightly greater than `now` according to the recipient's clock.

Let:

- `iat`: issuance timestamp in the token.
- `now`: current time at the recipient.
- `L`: non-negative clock-skew tolerance, in seconds.

A common policy for checking future timestamps is:

\[
\text{iat} \leq \text{now} + L
\]

If `iat` exceeds `now + L`, the token has a future issuance timestamp beyond the allowed tolerance and should be rejected under this policy.

Example with `now = 1893452400`, `L = 30` seconds:

| `iat` | Future-check result | Explanation |
| --- | --- | --- |
| `1893452370` | Pass future check | Issued before current time |
| `1893452400` | Pass future check | Matches current time |
| `1893452430` | Accept within tolerance | Exactly 30 seconds in the future |
| `1893452431` | Reject per policy | Future offset exceeds tolerance |

RFC 7519 defines the meaning of `iat`, but does not prescribe a single future-timestamp check for all applications. The threshold `L` and rejection behavior must be defined by the profile or deployment policy. Tolerance should stay small; clock synchronization remains the primary control.

### Combining Max-Age and Clock Skew

An illustrative policy may require:

1. `iat` is not more than `L` seconds in the future.
2. Token age does not exceed `maxAge`, optionally plus a small tolerance if policy permits.

Expressed as:

\[
\text{iat} \leq \text{now} + L_{future}
\]

\[
\text{now} - \text{iat} \leq \text{maxAge} + L_{age}
\]

`L_future` and `L_age` may share the same configuration or be two separate values. Do not accidentally add leeway multiple times across verification layers. Relaxing max-age also extends the accepted age of tokens, so use it only when necessary.

## 8. `iat` in the Access Token and Refresh Token Lifecycle

In a system using access tokens and refresh tokens, each time the issuer mints a new access token, the new token's `iat` reflects that new issuance time.

Example:

| Event | Time | Access token `iat` |
| --- | --- | --- |
| User authenticates and receives access token A | 08:00 | 08:00 |
| Client uses refresh token to request access token B | 09:00 | 09:00 |
| Client refreshes again and receives access token C | 10:00 | 10:00 |

If max-age relies solely on `iat`, token C has an age near 0 when issued, even though the login session or initial authentication existed since 08:00. Therefore:

- **Token** max-age limits age since the current token was issued.
- **Session** max-age limits time since the session began under the system's model.
- **User authentication** freshness limits time since actual user authentication.

These three policies are not equivalent. If you need to cap session age or force user re-authentication after a period, the system needs session data or an appropriate claim such as `auth_time` in OpenID Connect, rather than checking only the `iat` of a refreshed access token.

`iat` also does not automatically revoke older tokens when the issuer mints a new one. If an earlier token has not expired and has not been revoked, it may still be accepted if it passes other checks. Early invalidation requires appropriate revocation mechanisms or session state.

## 9. `iat` Does Not Replace `nbf`, `exp`, and `jti`

These claims can appear together but serve distinct roles:

| Claim | Meaning | Question answered |
| --- | --- | --- |
| `iat` | Issued-at time | When was the token created? |
| `nbf` | Activation time | From when is the token accepted? |
| `exp` | Expiration time | From when is the token no longer accepted? |
| `jti` | JWT ID | What ID identifies this specific token? |
| `auth_time` (OpenID Connect) | User authentication time | When did the user last authenticate? |

Example:

```json
{
  "iat": 1893452400,
  "nbf": 1893452460,
  "exp": 1893456000,
  "jti": "token-9f2a7c"
}
```

The token was issued at `iat`, must not be used before `nbf`, expires at `exp`, and has identifier `jti` for reference. `iat` is not a unique ID and does not replace `jti` in denylists or token-tracking systems.

## 10. Verifying `iat` Safely

In JWS, the JWT payload can typically be Base64URL-decoded without any key. An attacker can craft a payload or alter `iat` to make a token look newer. Thus, a plausible `iat` value **does not prove the token was issued at that time**.

The recipient must verify cryptographic protection according to the format and profile, restrict algorithms and keys via trusted configuration, and only then use claims to evaluate token age. Never accept a JWT simply because its payload was decoded or because `iat` falls inside the expected range.

General workflow:

1. Validate the JWT structure and verify the signature/MAC or corresponding cryptographic protection.
2. Read claims from the verified token.
3. Confirm `iat` is present if required by the profile or max-age policy.
4. Confirm `iat` is a valid NumericDate without arbitrary type coercion.
5. Obtain the current time from a trusted clock in the same unit of seconds.
6. Check future timestamps against the configured clock-skew tolerance.
7. If max-age is enforced, compute token age and compare against the threshold.
8. Continue checking `exp`, `nbf`, issuer, audience, token type, and permissions.
9. Accept the token only if all mandatory conditions pass.

Illustrative pseudocode:

```text
REQUIRE_IAT = true
MAX_TOKEN_AGE_SECONDS = 900
CLOCK_SKEW_SECONDS = 30

function issuedAtIsAcceptable(claims, now):
    if claims.iat is missing:
        return not REQUIRE_IAT

    if claims.iat is not a valid NumericDate:
        return false

    if claims.iat > now + CLOCK_SKEW_SECONDS:
        return false

    tokenAge = now - claims.iat

    if tokenAge > MAX_TOKEN_AGE_SECONDS + CLOCK_SKEW_SECONDS:
        return false

    return true

function validateRequest(token):
    claims = verifyTokenAndReadClaims(token)

    if verification failed:
        reject("invalid token")

    now = trustedCurrentUnixTimeInSeconds()

    if not issuedAtIsAcceptable(claims, now):
        reject("missing, future-dated or too-old iat")

    if not expirationNotBeforeIssuerAudienceAndOtherChecksPass(claims, now):
        reject("token does not satisfy validation policy")

    accept(claims)
```

This is policy-illustrating pseudocode, not a specific library's API. The example requires `iat` and sets a 15-minute max-age; for generic JWTs, `iat` need not be mandatory unless a policy requires this claim. In production, use a well-maintained JWT library and explicitly configure mandatory claims, max-age, clock skew, issuer, audience, algorithms, and keys.

## 11. Common Mistakes When Using `iat`

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Treating `iat` as login time | Misjudges user authentication freshness | Use `auth_time` or appropriate session data |
| Treating `iat` as activation time | Tokens get accepted before `nbf` | Check `nbf` independently |
| Treating `iat` as expiration time | No true expiration boundary | Use `exp` and/or a max-age policy |
| Failing to check token age despite policy | Old tokens remain accepted if `exp` is far away | Compute `now - iat` and compare to max-age |
| Treating a token missing `iat` as newly issued | Bypasses token-age restriction | Reject when profile/max-age requires `iat` |
| Accepting unbounded future `iat` | Unreasonable timestamps skew age calculation | Set a future-skew bound and synchronize clocks |
| Reading `iat` from an unverified payload | Attackers can alter issuance time | Trust claims only after cryptographic verification |
| Comparing seconds with milliseconds | Severely corrupts token age computation | Use NumericDate in seconds on both sides |
| Coercing strings or other types to numbers | Malformed data may pass checks | Enforce strict NumericDate type checks |
| Refreshing an access token and treating the session as newly authenticated | Bypasses session age or authentication freshness policy | Separate token age, session age, and authentication age |
| Using `iat` instead of `jti` for revocation | No per-token unique identifier | Use `jti` or an appropriate token-identification mechanism |

## 12. Real-World Scenario

An inventory management API accepts access tokens with `exp` 60 minutes out, but internal policy requires that the token was issued no more than 15 minutes before each request. This policy reduces the window during which a leaked access token can be used.

The token is issued at 08:00:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "warehouse-operator-17",
  "aud": "https://api.example.com/inventory",
  "iat": 1893452400,
  "exp": 1893456000,
  "scope": "inventory.read inventory.update"
}
```

With a 15-minute max-age and zero age tolerance:

- At 08:10: token age is 10 minutes; passes max-age check.
- At 08:15: token age is exactly 15 minutes; passes if policy allows equality at the threshold.
- At 08:16: token age is 16 minutes; rejected for exceeding max-age, even though `exp` is still in the future.

The client can request a new access token via an authorized refresh flow. The new token will carry a new `iat`. If the business operation also requires the user to have recently authenticated or completed MFA, the system must check the actual authentication timestamp rather than relying solely on the refreshed access token's new `iat`.

## 13. `iat` Test Scenarios

Suppose the profile requires `iat`, max-age policy is 900 seconds, and clock-skew tolerance is 30 seconds. Test at a minimum:

| Case | Expected outcome | Objective |
| --- | --- | --- |
| `iat` is a valid NumericDate, token age under 900 seconds | Pass max-age check | Token is still fresh |
| Token age equals 900 seconds | Pass if policy uses `<=` | Max-age boundary |
| Token age exceeds 900 seconds and outside tolerance | Reject | Token is too old |
| `iat` in the future by no more than 30 seconds | Pass future-skew check if policy permits | Minor clock skew |
| `iat` more than 30 seconds in the future | Reject | Unreasonable future timestamp |
| `iat` missing when required by profile | Reject | Mandatory claim |
| `iat` missing when not required by profile and no max-age applies | Do not reject on `iat` alone | Optional claim |
| `iat` is a string, boolean, object, or `null` | Reject | NumericDate type validation |
| `iat` mistakenly issued in milliseconds | Handle per contract and configured time bounds | Do not guess units |
| Plausible `iat` but invalid signature | Reject entire token | Never trust unverified claims |
| Fresh `iat` but `exp` already expired | Reject entire token | Independent expiration check |
| Fresh `iat` but wrong issuer or audience | Reject entire token | Token age does not replace source and recipient checks |
| New access token after refresh with old `auth_time` | Evaluate under separate auth freshness policy | Do not confuse token age with authentication age |

Also test fast and slow recipient clocks, max-age of 0 or at the configured maximum, zero leeway, and time-retrieval failures. When a trusted clock is unavailable, the system must never assume the token is fresh by default.

## 14. Key Principles to Remember

1. `iat` specifies when the JWT was issued; it does not itself set an activation or expiration time.
2. `iat` uses NumericDate, measured in seconds since the UTC Unix epoch; not milliseconds or date-time strings.
3. `iat` is optional in generic JWTs, though a profile or max-age policy may mandate it.
4. Token age can be computed as `now - iat` and compared against a max-age defined by the profile or application.
5. Check future timestamps and clock skew per an explicit policy; do not accept unbounded future `iat` values.
6. `iat` is token issuance time, not user authentication time; OpenID Connect uses `auth_time` for authentication time.
7. `iat` does not replace `nbf`, `exp`, `jti`, issuer, audience, or authorization checks.
8. Use `iat` only after verifying cryptographic protection; a readable payload is not proof of issuance time.

### Standard References

- [RFC 7519 — JSON Web Token (JWT), Sections 2 and 4.1.6](https://www.rfc-editor.org/rfc/rfc7519): definitions of NumericDate and the `iat` claim.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): practices for verifying signatures, algorithms, keys, and contextual claims.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): mandatory claims and rules for JWT access tokens.
- [OpenID Connect Core 1.0, Sections 2, 3.1.2.1, and 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html): `iat`, `auth_time`, `max_age`, and ID token validation.

**Conclusion:** `iat` records when a JWT was issued and can be used to compute token age. To enforce a maximum age, the recipient must verify the token first, validate that `iat` is a valid NumericDate, apply the max-age threshold alongside a clock-skew policy, and keep token age distinct from session age and user authentication freshness.
