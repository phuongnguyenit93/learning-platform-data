# `exp`: Expiration Time and the JWT Acceptance Boundary

## 1. What Does `exp` Define?

In a JSON Web Token (JWT), **`exp` (expiration time)** is a *registered claim* that identifies the time on or after which the token expires. This claim sets the final upper limit on the time window during which the token is permitted to be used.

According to [RFC 7519, Section 4.1.4](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4), a JWT **must not be accepted for processing on or after the expiration time** recorded in `exp`. When validating this claim, the current time must be strictly less than the expiration time. The verifier may allow a small clock-skew leeway, usually no more than a few minutes.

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

In this example, `exp` is the timestamp when the token's validity ends. Without leeway configured, the token is accepted while the current time is still less than `1893456000`; from that exact moment onward, the token is expired.

`exp` helps the recipient answer the question: **"Is this token still within its permitted usage window?"** This is a key safeguard for limiting the exposure window if a token is leaked.

## 2. `exp` Uses the NumericDate Data Type

The value of `exp` must be a **NumericDate** as defined in [RFC 7519, Section 2](https://www.rfc-editor.org/rfc/rfc7519#section-2). A NumericDate is a numeric value representing the number of seconds since:

```text
1970-01-01T00:00:00Z
```

This is the UTC Unix epoch, ignoring leap seconds. A NumericDate can be an integer or a non-integer value; non-integer values represent fractional seconds.

Example:

```json
{
  "exp": 1893456000
}
```

The value above is in seconds, not milliseconds. Some common formatting errors:

| Value | Assessment | Reason |
| --- | --- | --- |
| `1893456000` | Valid type | Integer NumericDate, in seconds |
| `1893456000.5` | Valid type | NumericDate with fractional seconds |
| `"1893456000"` | Invalid | JSON string, not a numeric value |
| `1893456000000` | Likely wrong unit | Number typically originating from milliseconds; do not guess and convert automatically |
| `null` | Invalid | Not a NumericDate |
| `true` | Invalid | Boolean is not a NumericDate |
| `{ "seconds": 1893456000 }` | Invalid | Object is not a NumericDate |

Do not automatically coerce strings to numbers or guess units based on the magnitude of the value. The issuer must generate the claim in the right format, and the recipient must enforce strict data-type checks.

Note: a large number mistakenly minted in milliseconds by the issuer is still a valid JSON number; looking only at the data type cannot prove that the token creator used the wrong unit. Both sides must agree on NumericDate in seconds, test issued data, and optionally enforce reasonable policy bounds. The recipient should not silently divide by 1,000 based on guesswork.

### Avoiding Seconds-vs.-Milliseconds Confusion

Many platforms provide the current time in milliseconds, whereas NumericDate uses seconds. When comparing, both values must share the same unit:

```text
nowEpochSeconds = currentUnixTimeMilliseconds / 1000
```

This is only an illustrative unit conversion. Maintain appropriate precision if the system uses NumericDate with fractional seconds. Never compare `exp` in seconds directly against a clock in milliseconds, because the result will be wildly inaccurate.

## 3. Expiration Boundary: Before, Exactly At, and After `exp`

The core rule of RFC 7519 is:

\[
\text{currentTime} < \text{exp}
\]

Without leeway, the boundary works as follows:

| Current time | Result | Explanation |
| --- | --- | --- |
| `exp - 1` second | Not expired | Current time is still before `exp` |
| Exactly `exp` | Expired | The condition "must be less than `exp`" no longer holds |
| `exp + 1` second | Expired | Already past the expiration mark |

A common point of confusion is that **`exp` is not the last second in which the token can still be used**. It is the boundary where expiration begins. With zero leeway, the check is equivalent to rejecting when `now >= exp`.

Example with `exp = 1893456000`:

```text
now = 1893455999  -> still valid per exp
now = 1893456000  -> expired
now = 1893456001  -> expired
```

These outcomes consider only the `exp` condition; the token must still pass signature, issuer, audience, token type, permission, and other policy checks.

## 4. Clock Skew and Leeway

The clocks on the token-issuing machine and the verifying machine may not be completely identical. For instance, the authorization server issued the token according to its clock, while the API's clock is running fast by tens of seconds. The API might conclude the token has expired earlier than expected.

RFC 7519 permits implementers to use a small leeway to account for clock skew. Let:

- `exp`: the expiration time in the JWT.
- `now`: the current time at the verifier.
- `L`: a non-negative leeway, in seconds.

The expiration check with leeway can be expressed as:

\[
\text{now} < \text{exp} + L
\]

When `L = 0`, the rule reduces to the strict boundary `now < exp`. When `L > 0`, the system accepts the token for a brief period after `exp` to compensate for clock skew.

Example with `exp = 1893456000`, `L = 60` seconds:

| Current time | Expiration check result | Explanation |
| --- | --- | --- |
| `1893455999` | Accepted per `exp` | Before expiration time |
| `1893456000` | Accepted within leeway | Exactly at `exp`, inside the tolerance window |
| `1893456059` | Accepted within leeway | Still before `exp + 60` |
| `1893456060` | Rejected | Reached the `exp + L` boundary |
| `1893456061` | Rejected | Exceeded the tolerance boundary |

Leeway is a security trade-off: it reduces errors caused by skewed clocks, while extending the period during which a token can be accepted. Therefore:

- Set only a small leeway with a clear operational rationale; the RFC notes this is usually no more than a few minutes.
- Use a consistent policy across verifying components.
- Do not use a large leeway to mask unsynchronized system clocks.
- Account for the fact that leeway allows a token to remain accepted after `exp` according to the issuer's clock.
- Monitor and synchronize machine clocks using a trusted time source.

Do not describe a token accepted under leeway as "expired at `exp` yet still valid." More accurately, `exp` remains the expiration time declared by the issuer; leeway is a verifier-applied exception on the acceptance boundary.

## 5. Is `exp` Mandatory in Every JWT?

At the generic JWT level, `exp` is an **optional** registered claim. RFC 7519 does not require every JWT to contain this claim. However, a protocol, token profile, or application policy may mandate `exp`.

For example:

- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) requires the `exp` claim in JWT access tokens conforming to this profile.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html#IDToken) requires ID tokens to contain `exp` and requires the client to verify the ID token's expiration.

For access tokens protecting APIs, requiring `exp` is generally a safe and predictable policy. If an application mandates `exp`, tokens missing the claim must be rejected. Never silently treat a token without `exp` as never expiring.

Policy should clearly distinguish:

| Situation | Appropriate behavior |
| --- | --- |
| Profile requires `exp` but token lacks the claim | Reject |
| Application requires `exp` but token lacks the claim | Reject |
| Generic JWT with no profile requiring `exp` | Handle per an explicit policy; consider rejecting tokens without a time bound |
| `exp` is present but wrong type or invalid | Reject |

## 6. Distinguishing `exp` from `iat` and `nbf`

The three time claims often appear together but have distinct meanings:

| Claim | Name | Meaning | Typical time condition |
| --- | --- | --- | --- |
| `iat` | Issued At | Time when the token was issued | Used to record issuance time and enforce related policies |
| `nbf` | Not Before | Token is not accepted before this time | `now >= nbf` (with optional policy-defined leeway) |
| `exp` | Expiration Time | Token expires on or after this time | `now < exp` (with optional policy-defined leeway) |

Example:

```json
{
  "iat": 1893452400,
  "nbf": 1893452460,
  "exp": 1893456000
}
```

The token in this example was issued at `iat`, is accepted only from `nbf` onward, and expires at `exp`. The usable window defined by these claims lies between `nbf` and `exp`, after applying any configured leeway.

`iat` does not automatically expire a token and does not replace `exp`. `nbf` is not the issuance time. A token with a valid `exp` whose `nbf` lies in the future must still not be accepted. Conversely, a token past `nbf` that has reached or passed `exp` must still be rejected.

If `iat`, `nbf`, and `exp` are all present, the application can additionally verify consistency of their chronological relationships per the profile or policy—such as rejecting an inverted validity window. That is an additional validation rule; do not ascribe the semantics of other claims to `exp` itself.

## 7. Token Lifetime and Usage Lifecycle

`exp` limits the acceptance window of a specific token. The issuer typically chooses the lifetime when minting the token, based on the token type, resource sensitivity, and acceptable risk level.

### Short vs. Long Lifetimes

| Lifetime | Benefit | Trade-off |
| --- | --- | --- |
| Short | Shrinks the window during which a leaked token can be replayed; permission changes take effect sooner on new tokens | Clients must obtain new tokens more frequently; higher dependency on the token-issuing service |
| Long | Reduces token refresh frequency; convenient for certain workflows | Compromised tokens can be abused longer; permission changes are not automatically reflected in already-issued tokens |

There is no single lifetime suited to every system. Choose the lifetime based on your threat model, data sensitivity, user experience, refresh cadence, and token revocation capabilities.

### Expiration Is Not Immediate Revocation

With self-contained JWTs, an API can verify tokens without querying the authorization server on every request. As long as a token has not expired and passes all other checks, it can still be accepted even if the user's account state or permissions have changed, unless the system has supplementary checks.

Therefore, **`exp` is not an immediate token revocation mechanism**. If a token must be blocked before expiration, the system can consider mechanisms such as:

- A denylist keyed by `jti` or token identifier, checked at the recipient.
- Introspection or token status queries to the authorization server.
- Token or session versioning, allowing older tokens to be invalidated per policy.
- Revocation events and state synchronization mechanisms across components.
- Short access token lifetimes to bound the risk window when immediate revocation is unavailable.

Each mechanism carries costs in statefulness, latency, availability, and operational complexity. Choose according to actual revocation requirements; do not assume setting `exp` alone solves every logout or account-lock scenario.

### Access Token Expiration vs. Refresh Tokens

When an access token expires, the client typically needs to obtain a new access token via an authorized issuance flow. If the system uses refresh tokens, a refresh token is a separate credential with its own lifetime, audience/scope, storage rules, and revocation policy.

Never extend an expired JWT by modifying `exp` in the payload. Any new token must be minted and cryptographically protected by the issuer through a legitimate process. Refreshing can also be denied if the login session or refresh token has expired or been revoked.

## 8. Verifying `exp` Safely

The `exp` claim resides in the JWT payload. In JWS, the payload can usually be Base64URL-decoded and read without any verification key. Thus, a plausible-looking `exp` value **does not prove the token was actually issued with that timestamp**.

Before trusting claims, the recipient must verify cryptographic protection according to the format and profile in use—for example, a JWS signature or MAC, or JWE authenticated encryption. It must also restrict algorithms and keys via trusted configuration. Never accept a token merely because the payload could be decoded.

General workflow:

1. Validate the JWT structure and verify its cryptographic protection.
2. Read the verified claims.
3. Confirm `exp` is present if required by the profile or policy.
4. Confirm `exp` is a valid NumericDate without arbitrary type coercion.
5. Obtain the current time from a trusted clock in the same unit of seconds.
6. Compare against `exp` using the configured leeway.
7. Continue verifying issuer, audience, `nbf`, token type, and permissions.
8. Accept the request only if all mandatory conditions pass.

Illustrative pseudocode:

```text
REQUIRE_EXP = true
CLOCK_SKEW_LEEWAY_SECONDS = 30

function isNotExpired(claims, nowEpochSeconds):
    if claims.exp is missing:
        return not REQUIRE_EXP

    if claims.exp is not a valid NumericDate:
        return false

    effectiveDeadline = claims.exp + CLOCK_SKEW_LEEWAY_SECONDS

    return nowEpochSeconds < effectiveDeadline

function validateRequest(token):
    claims = verifyTokenAndReadClaims(token)

    if verification failed:
        reject("invalid token")

    now = trustedCurrentUnixTimeInSeconds()

    if not isNotExpired(claims, now):
        reject("token expired or missing required exp")

    if not issuerAudienceAndOtherTimeChecksPass(claims, now):
        reject("token does not satisfy validation policy")

    accept(claims)
```

This is policy-illustrating pseudocode, not a specific library's API. In production systems, use a well-maintained JWT library and explicitly configure leeway, required claims, issuer, audience, algorithms, and keys. Avoid building a custom JWT parser and cryptographic verifier from scratch unless there is a specialized need.

## 9. Clocks and Common Operational Errors

Validating `exp` depends on the verifier's current time. Common situations include:

| Issue | Symptom | Mitigation |
| --- | --- | --- |
| Verifier clock runs fast | Tokens are rejected earlier than expected | Synchronize clocks and set a small leeway if needed |
| Verifier clock runs slow | Tokens may be accepted longer in real time | Synchronize clocks, monitor drift, and bound leeway |
| Comparing seconds with milliseconds | Tokens appear abnormally expired or long-lived | Standardize units to NumericDate in seconds |
| Using local time instead of UTC | Outcomes shift by timezone or host config | Use absolute Unix time / UTC |
| Converting `exp` to string or unchecked type coercion | Malformed data may slip through or fail | Enforce strict standard numeric type checking |
| Excessive leeway | Tokens continue to be accepted long after `exp` | Use only small, controlled tolerance |
| Token without `exp` accepted by default | Tokens may have no time bound | Define mandatory claims explicitly and fail when missing |
| Trusting `exp` from an unverified payload | Attackers can alter the expiration timestamp | Use claims only after verifying cryptographic protection |

System time should be synchronized against a trusted source and monitored. Leeway does not replace accurate clock operations.

## 10. Real-World Scenario

An inventory management API accepts only access tokens with a 10-minute lifetime. The authorization server mints a token with `iat` and `exp`:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "warehouse-operator-17",
  "aud": "https://api.example.com/inventory",
  "iat": 1893452400,
  "exp": 1893453000,
  "scope": "inventory.read inventory.update"
}
```

The API verifies the signature, issuer, and audience, then checks the expiration time. Once the current clock crosses the policy-defined expiration boundary, the API rejects the token and requires the client to execute a flow to obtain a new token if still eligible.

If the token is copied at the two-minute mark, whoever holds it can only attempt to use it for the remaining time before expiration, unless it is revoked early or additional checks apply. Once the token expires, modifying the `exp` field alone will not make the token valid because the signature will no longer match the altered payload.

This example shows that a short lifetime shrinks the abuse window of a leaked token, though it does not eliminate the need to protect tokens, verify signatures, check audiences, and build proper revocation mechanisms.

## 11. `exp` Test Scenarios

Suppose the application requires `exp` and configures a 30-second leeway. Test at a minimum:

| Case | Expected outcome | Objective |
| --- | --- | --- |
| `exp` is a valid NumericDate, current time before effective deadline | Pass expiration check | Token still within permitted window |
| `now` equals `exp`, leeway is 0 | Reject | Exact boundary validation |
| `now` greater than `exp`, leeway is 0 | Reject | Expired token |
| `now` within leeway after `exp` | Pass expiration check if still before `exp + L` | Clock-skew tolerance check |
| `now` equals `exp + L` | Reject | Leeway boundary is also strict |
| `now` greater than `exp + L` | Reject | Past both expiration and tolerance |
| `exp` missing in a profile requiring the claim | Reject | Mandatory claim |
| `exp` is a string, boolean, object, or `null` | Reject | NumericDate type validation |
| `exp` mistakenly issued in milliseconds and outside reasonable system bounds | Reject per configured policy | Do not guess units; validate contract and issued data |
| Valid `exp` but invalid signature | Reject entire token | Never trust unverified claims |
| Valid `exp` but `nbf` in the future | Reject entire token | Activation time validation |
| Valid `exp` but wrong issuer or audience | Reject entire token | Expiration does not replace other checks |

Also test fast and slow clock skew, zero leeway, maximum configured leeway, and failures to retrieve trusted time. Never let a time-retrieval failure cause the application to accept tokens by default.

## 12. Key Principles to Remember

1. `exp` defines the expiration boundary of a JWT; with zero leeway, the token must be rejected when `now >= exp`.
2. `exp` uses NumericDate, measured in seconds since the UTC Unix epoch; not milliseconds or date-time strings.
3. `exp` is optional in generic JWTs, but profiles or application policies can require it.
4. Leeway should be small and controlled; it widens the token's effective acceptance boundary.
5. Validate `exp` only after verifying cryptographic protection and trusting the claims.
6. `exp` differs from `iat` and `nbf`; each claim governs a distinct timestamp.
7. Expiration is not immediate revocation; early invalidation requires supplementary mechanisms.
8. Synchronize clocks, verify units, and test strictly at boundaries to avoid accepting out-of-window tokens.

### Standard References

- [RFC 7519 — JSON Web Token (JWT), Sections 2 and 4.1.4](https://www.rfc-editor.org/rfc/rfc7519): definitions of NumericDate and the `exp` claim.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): best practices for validating JWTs, keys, algorithms, and contextual claims.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `exp` requirement in the JWT access token profile.
- [OpenID Connect Core 1.0, Sections 2 and 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDToken): ID token lifetime and validation.

**Conclusion:** `exp` establishes the point at which a JWT is no longer accepted. The recipient must validate NumericDate on verified claims, compare against a trusted clock using strict boundaries, and apply only a small leeway when genuinely needed for clock skew.
