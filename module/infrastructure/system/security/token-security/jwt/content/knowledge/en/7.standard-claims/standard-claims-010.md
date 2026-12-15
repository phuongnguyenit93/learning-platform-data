# Relationships and Consistency Checks Among JWT Time Claims

## 1. Why Must Time Claims Be Checked Together?

A JSON Web Token (JWT) can carry several time-based claims, most commonly:

- `iat` (*Issued At*): when the token was issued.
- `nbf` (*Not Before*): when the token begins to be accepted.
- `exp` (*Expiration Time*): when the token expires.

Each claim answers a separate question. Together, they form the token's temporal context. Inspecting each value in isolation can miss nonsensical combinations—such as a token expiring before it is permitted to be used, or claiming to be issued after its expiration time.

For example, a token with `nbf` at 10:00 UTC yet `exp` at 09:00 UTC defines no usable window under those two claims. A token with `iat` far in the future relative to the recipient's clock also warrants scrutiny, as the timestamps may reflect clock errors or malformed issuance data.

Verification should combine three layers:

1. **Standard semantics of each claim:** `nbf` is the lower activation bound, `exp` is the upper expiration bound, and `iat` records issuance time.
2. **Consistency among claims:** timestamps must form a coherent window per token type and profile.
3. **Time at the recipient:** a trusted clock, consistent units, and explicitly configured leeway.

## 2. Meaning and Baseline Rules of Each Claim

All three claims use **NumericDate**: seconds since the Unix Epoch `1970-01-01T00:00:00Z` under UTC/POSIX convention, ignoring leap seconds. Values are JSON numbers, either integers or non-integers.

| Claim | Meaning | Baseline condition when present |
| --- | --- | --- |
| `iat` | Time when the token was issued | Records issuance time; applications may use it to check future timestamps or token age |
| `nbf` | Time when the token becomes valid | Do not accept before `nbf`; satisfied at exact `nbf` |
| `exp` | Time when the token expires | Do not accept at or after `exp` |

Per [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519), these claims are optional at the generic JWT level. A specific profile or protocol may mandate one or more of them. When present, the value must be a valid NumericDate and processed according to its semantics.

### Boundaries Without Leeway

Given current time `now`:

**`nbf`:**

\[
\text{now} \geq \text{nbf}
\]

**`exp`:**

\[
\text{now} < \text{exp}
\]

**Token age from `iat` (if the application enforces max-age):**

\[
\text{tokenAge} = \text{now} - \text{iat}
\]

`iat` does not on its own set an activation or expiration boundary. RFC 7519 notes this claim may be used to determine the age of the JWT; maximum-age thresholds and policies rejecting future-dated `iat` values must be defined by the profile or application.

## 3. RFC Rules vs. Application Consistency Rules

An important principle when designing a validator is distinguishing requirements mandated by the RFC from extra conditions imposed by the system.

RFC 7519 defines the meaning and handling of each individual time claim, yet does not mandate one universal set of inequalities for all combinations of `iat`, `nbf`, and `exp`. A JWT profile or integration contract may impose stricter rules.

Examples of consistency checks commonly chosen by applications:

| Check | Purpose | Nature |
| --- | --- | --- |
| `nbf < exp` when both claims bound the validity window | Ensure a usable interval exists for the token | Sensible consistency rule for tokens with a validity window |
| `iat < exp` when positive lifetime is required | Ensure expiration comes after issuance | Application/profile policy; generic JWT RFC sets no universal ordering rule for all tokens |
| `iat <= now + futureSkew` | Detect issuance timestamps too far in the future | Recipient clock-validation policy |
| `now - iat <= maxAge` | Cap token age at processing time | Max-age policy, not a universal default of every JWT |
| `exp - iat <= maxLifetime` | Cap maximum duration granted by the issuer | Token lifecycle / profile policy |

Do not present these additional conditions as if every JWT under RFC 7519 were strictly required to obey them. Document the active profile and policies explicitly, especially when integrating multiple issuers or token types.

## 4. Validity Window When Both `nbf` and `exp` Are Present

If a token carries both `nbf` and `exp`, the two claims define an acceptance window. Without leeway:

\[
\boxed{\text{nbf} \leq \text{now} < \text{exp}}
\]

The start is inclusive: at exact `nbf`, the Not Before check passes. The end is exclusive: at exact `exp`, the token is expired.

Example:

```json
{
  "nbf": 1700000060,
  "exp": 1700003600
}
```

| `now` | Result across `nbf` and `exp` | Explanation |
| --- | --- | --- |
| `1700000059` | Reject | Before `nbf` |
| `1700000060` | Pass time check | At `nbf` and still before `exp` |
| `1700001800` | Pass time check | Inside validity window |
| `1700003599` | Pass time check | Still before `exp` |
| `1700003600` | Reject | Reached `exp` |

### When `nbf` Is Equal To or Greater Than `exp`

If `nbf = exp`, no instant simultaneously satisfies `now >= nbf` and `now < exp`. If `nbf > exp`, the interval is inverted. For tokens where these two claims define the validity window, applications should reject such combinations even if leeway might arithmetically create an acceptance gap.

Leeway should never mask a malformed validity window. Check consistency among issuer-declared timestamps before applying clock-skew tolerance.

## 5. Relationship Between `iat` and `nbf`

`iat` records when the token was issued; `nbf` defines when it begins to be accepted. The two need not be equal.

### Token Issued for Immediate Use

If a token is valid immediately upon issuance, `nbf` may be omitted or set equal to or earlier than `iat`:

```json
{
  "iat": 1700000000,
  "nbf": 1700000000,
  "exp": 1700003600
}
```

### Token Issued Early for Future Activation

A token may be minted ahead of time for distribution or staging, yet accepted only from a later moment:

```json
{
  "iat": 1700000000,
  "nbf": 1700000600,
  "exp": 1700003600
}
```

The span from `iat` to `nbf` is the period when the token exists but is not yet permitted for use. This is valid when an application supports scheduled token activation.

### `nbf` Before `iat`

Example:

```json
{
  "nbf": 1699999900,
  "iat": 1700000000,
  "exp": 1700003600
}
```

The token had already passed its Not Before mark at issuance time, so `nbf` was satisfied as soon as it was minted. This combination is not temporally contradictory, though `nbf` may be redundant if tokens are always issued already active.

Do not enforce `iat <= nbf` as a universal rule for all JWTs. If an application's profile requires tokens to be issued prior to activation time, enforce that explicitly as a profile-specific constraint.

## 6. Relationship Between `iat` and `exp`

`iat` states issuance time, while `exp` sets the expiration limit. For tokens with positive lifetimes, a common policy requires:

\[
\text{iat} < \text{exp}
\]

This prevents tokens whose expiration precedes or equals issuance. However, clearly note that this is a consistency rule chosen by a profile or application; do not confuse it with an ordering rule mandated by RFC 7519 for all JWT types.

### `exp` Before `iat`

```json
{
  "iat": 1700003600,
  "exp": 1700000000
}
```

Under a policy requiring positive token lifetimes, this token must be rejected because it expired before it was issued.

### `exp` Equal to `iat`

```json
{
  "iat": 1700000000,
  "exp": 1700000000
}
```

The token has no positive usage window per these two marks. If the system requires a positive usage window, reject `exp <= iat`.

### Bounding Declared Lifetime

If an application sets `maxLifetime`, it can check:

\[
\text{exp} - \text{iat} \leq \text{maxLifetime}
\]

This is the **duration granted at issuance**, not the token's current age. For example, a token with `iat` at 08:00 UTC and `exp` at 09:00 UTC has a declared lifetime of 60 minutes. When a request arrives at 08:10 UTC, the token's current age is only 10 minutes.

## 7. Distinguishing Token Age from Declared Lifetime

Two calculations are frequently confused:

| Concept | Formula | Meaning |
| --- | --- | --- |
| Token age | `now - iat` | How long ago the token was issued at verification time |
| Declared lifetime | `exp - iat` | Total span granted by the issuer from issuance to expiration |
| Remaining lifetime | `exp - now` | Remaining time before expiration per the current clock |

Example:

```text
iat = 1700035200  # 08:00 UTC
exp = 1700038800  # 09:00 UTC
now = 1700035800  # 08:10 UTC

tokenAge = now - iat
         = 600 seconds

declaredLifetime = exp - iat
                 = 3600 seconds

remainingLifetime = exp - now
                  = 3000 seconds
```

The three values govern different policies:

- Max-age caps `tokenAge`.
- Max-lifetime caps `declaredLifetime`.
- `exp` defines the absolute expiration mark; `remainingLifetime` merely shows how much time remains per the current clock.

A token may still be within max-age yet carry an overly long declared lifetime. Conversely, a token with a one-hour declared lifetime may already be too stale if issued hours ago and `exp` was misconfigured or left unchecked.

## 8. Handling Future-Dated `iat`

Because issuer and verifier clocks can skew, `iat` may exceed `now` by a small margin. Applications should set an explicit future-skew bound rather than accepting arbitrary values.

Let `L_future` be the future-time tolerance:

\[
\text{iat} \leq \text{now} + L_{future}
\]

If `iat` exceeds `now + L_future`, the token's issuance timestamp lies beyond allowed tolerance in the future and should be rejected under this policy.

Example with `now = 1700000000`, `L_future = 30` seconds:

| `iat` | Result |
| --- | --- |
| `1699999970` | Passes future-timestamp check |
| `1700000000` | Passes, matches `now` |
| `1700000030` | Accepted within tolerance |
| `1700000031` | Rejected for exceeding tolerance |

RFC 7519 defines `iat` as issuance time and permits using it to assess JWT age; it does not mandate one universal future-skew value for all applications. Tolerance thresholds must fit the system's clocks, profile, and risk level.

## 9. Leeway and Combining Conditions

RFC 7519 permits processors to apply a small tolerance for clock skew, usually no more than a few minutes. Leeway is a verifier setting, not a claim, and does not alter timestamps inside the JWT.

Let:

- `L_nbf`: leeway for `nbf`.
- `L_exp`: leeway for `exp`.
- `L_future`: future-timestamp tolerance on `iat` per application policy.

Illustrative conditions:

\[
\text{now} + L_{nbf} \geq \text{nbf}
\]

\[
\text{now} < \text{exp} + L_{exp}
\]

\[
\text{iat} \leq \text{now} + L_{future}
\]

When sharing a single `L` across `nbf` and `exp`, the acceptance window across both claims can be expressed as:

\[
\text{nbf} - L \leq \text{now} < \text{exp} + L
\]

This shows leeway can allow acceptance earlier than `nbf` and later than `exp`. However, **never use leeway to legitimize invalid claim ordering**. If a profile requires `nbf < exp`, validate that condition on the raw values before applying tolerance.

Do not double-count leeway—for example, when a library already applies tolerance to `exp` and the application adds the same margin a second time. Read the policy and exact validator behavior carefully.

## 10. Optional Claims, Mandatory Claims, and Incomplete Combinations

At the generic JWT level, `iat`, `nbf`, and `exp` are optional registered claims. When a claim is absent, the recipient has no corresponding timestamp to check. A profile or application may require a claim to be present.

| Claim combination | What can be verified | Notes |
| --- | --- | --- |
| `iat` only | Issuance time, future skew, max-age if required by policy | No start or end bounds from `nbf`/`exp` |
| `nbf` only | Whether activation time has arrived | No expiration bound from `exp` |
| `exp` only | Whether the token has expired | No activation bound or token age from `iat` |
| `iat` and `exp` | Future `iat`, max-age, max-lifetime, expiration | No `nbf` to defer activation |
| `iat` and `nbf` | Future `iat`, activation time | No `exp` to define an end boundary |
| `nbf` and `exp` | Validity window and ordering of both marks | Can check `nbf < exp` |
| All three | All timestamps, token age, and validity window | Must follow the applicable profile and policy |

If a profile requires `exp` and a token lacks it, reject per the profile. Never treat a token without `exp` as non-expiring when security policy demands finite lifetimes. Likewise, never synthesize `iat = now` or `nbf = now` when claims are missing.

## 11. Common Temporal Relationship Patterns

The examples below use NumericDate in seconds and assume the current time is `now = 1700000100`.

| Pattern | `iat` | `nbf` | `exp` | Assessment in example |
| --- | ---: | ---: | ---: | --- |
| Active token | `1700000000` | `1700000000` | `1700003600` | Coherent; `now` is within the window |
| Scheduled token | `1700000000` | `1700000600` | `1700003600` | Coherent; currently still before `nbf` |
| `nbf` before issuance | `1699999900` | `1700000000` | `1700003600` | Coherent; `nbf` was already met upon issuance |
| Expired token | `1699990000` | `1699990000` | `1700000000` | No longer valid at `now` |
| Empty window | `1700000000` | `1700003600` | `1700003600` | Reject under non-empty-window policy |
| Inverted window | `1700000000` | `1700004000` | `1700003600` | Reject |
| Expired before issued | `1700004000` | `1700004000` | `1700003600` | Reject under chronology policy |
| Future-dated `iat` | `1700000200` | `1700000200` | `1700003600` | Reject if beyond future-skew tolerance |

Assessments marked "reject under chronology policy" represent application consistency rules. Check against your actual profile before implementation to avoid imposing conditions outside the token contract.

## 12. Overall Verification Workflow

A validator should evaluate timing inside the complete token verification flow:

1. Determine the expected token type and profile from trusted configuration.
2. Check JWT structure and verify signature/MAC or corresponding cryptographic protection with allowed algorithms and keys.
3. Use only verified claims for trust decisions.
4. Check presence of claims mandated by the profile.
5. Check that `iat`, `nbf`, and `exp`, when present, are valid NumericDates in seconds within system-supported bounds.
6. Read `now` from a trusted wall clock in Unix time; confirm the clock is in an acceptable operational state.
7. Check `iat` future timestamps per future-skew policy if applicable.
8. Check consistency among timestamps per profile/policy, such as `nbf < exp` and `iat < exp` when positive lifetime is required.
9. Check `nbf`, `exp`, max-age, and max-lifetime with configured leeway, avoiding double tolerance.
10. Check issuer, audience, token type, permissions, and revocation state.
11. Accept the token only if all mandatory conditions pass.

### Illustrative Pseudocode

```text
REQUIRE_IAT = true
REQUIRE_NBF = false
REQUIRE_EXP = true

MAX_TOKEN_AGE_SECONDS = 900
MAX_DECLARED_LIFETIME_SECONDS = 3600
FUTURE_IAT_SKEW_SECONDS = 30
NBF_LEEWAY_SECONDS = 30
EXP_LEEWAY_SECONDS = 30

function isNumericDate(value):
    return value is a finite JSON number

function validateTimeClaims(claims, now):
    if REQUIRE_IAT and claims.iat is missing:
        return false
    if REQUIRE_NBF and claims.nbf is missing:
        return false
    if REQUIRE_EXP and claims.exp is missing:
        return false

    for claim in [claims.iat, claims.nbf, claims.exp]:
        if claim exists and not isNumericDate(claim):
            return false

    if claims.iat exists:
        if claims.iat > now + FUTURE_IAT_SKEW_SECONDS:
            return false

        if now - claims.iat > MAX_TOKEN_AGE_SECONDS:
            return false

    if claims.nbf exists and claims.exp exists:
        if claims.nbf >= claims.exp:
            return false

    if claims.iat exists and claims.exp exists:
        if claims.exp <= claims.iat:
            return false
        if claims.exp - claims.iat > MAX_DECLARED_LIFETIME_SECONDS:
            return false

    if claims.nbf exists:
        if now + NBF_LEEWAY_SECONDS < claims.nbf:
            return false

    if claims.exp exists:
        if now >= claims.exp + EXP_LEEWAY_SECONDS:
            return false

    return true
```

This pseudocode illustrates a specific policy, not a universal requirement of all JWTs or a library API. The example requires `iat` and `exp`, keeps `nbf` optional, and enforces max-age, max-lifetime, and individual leeways. Other systems must tune values and conditions to the profiles they support. In practice, libraries may already check `exp`/`nbf`; avoid duplicate checks or unintended tolerance expansion.

## 13. Common Mistakes When Checking Temporal Relationships

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Checking only `exp`, skipping `nbf` | Tokens get used before permitted time | Check start boundary when present or required |
| Checking only `nbf`, skipping `exp` | Expired tokens may still be accepted | Check end boundary independently |
| Treating `iat` as activation time | Scheduled tokens get mishandled | Use `nbf` for start boundary |
| Treating `iat` as expiration time | No real end bound | Use `exp` or explicit max-age |
| Failing to check `nbf < exp` when both bound a window | Accepts tokens with empty/inverted validity intervals | Verify consistency before applying leeway |
| Failing to check future `iat` per policy | Faulty issuance timestamps distort token age | Enforce future-skew tolerance |
| Confusing token age with declared lifetime | Wrong lifetime policy selected | Distinguish `now - iat` from `exp - iat` |
| Treating every claim relationship as an RFC requirement | Falsely rejects tokens from other profiles | Distinguish standard rules from application policies |
| Using leeway to excuse malformed claim ranges | Nonsensical tokens get accepted | Check chronology on raw values |
| Applying leeway in the library and again in application code | Unintended extension of acceptance window | Clarify which layer enforces checks |
| Comparing seconds with milliseconds | Severe timing errors | Use NumericDate in seconds for all calculations |
| Trusting claims prior to cryptographic verification | Attackers can alter timestamps to bypass checks | Verify token before trusting claims |
| Filling missing claims with current time | Masks issuance bugs and bypasses profiles | Reject when mandatory claims are absent |

## 14. Real-World Scenario

A document approval service issues tokens ahead of an approval session. The token is issued at 08:00 UTC, becomes acceptable only at 09:00 UTC, and expires at 10:00 UTC:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "reviewer-42",
  "aud": "https://api.example.com/approvals",
  "iat": 1700035200,
  "nbf": 1700038800,
  "exp": 1700042400
}
```

The resource server enforces this policy:

- `iat` must not be in the future beyond tolerance, and token age must be within max-age.
- `nbf < exp` to ensure a valid window.
- Before `nbf`, the token is rejected even though its signature is valid.
- From `nbf` until before `exp`, time checks pass; issuer, audience, and permissions must still pass.
- At or after `exp` per leeway, the token is rejected.

If an administrator reschedules the approval session to another day, editing `nbf` alone in the payload invalidates the signature. The issuer must mint a new token with consistent timestamps and a fresh `jti` if the profile mandates a token identifier.

## 15. Temporal Relationship Test Scenarios

Test individual values, inter-claim relationships, and time boundaries:

| Case | Expected outcome | Objective |
| --- | --- | --- |
| `nbf < now < exp` | Pass window check | Token inside validity interval |
| `now = nbf` and `now < exp` | Pass time check | Inclusive lower bound |
| `now = exp` with zero leeway | Reject | Exclusive upper bound |
| `now < nbf` outside leeway | Reject | Token not yet active |
| `now >= exp + leeway` | Reject | Past acceptance window |
| `nbf = exp` | Reject under non-empty-window policy | Empty validity window |
| `nbf > exp` | Reject | Inverted validity window |
| `iat < nbf < exp` | Acceptable per policy | Scheduled token |
| `nbf <= iat < exp` | Acceptable per policy | Token active upon issuance |
| `iat = exp` | Reject if positive lifetime required | Zero lifetime |
| `iat > exp` | Reject per chronology policy | Expired before issued |
| `iat` exceeds `now + futureSkew` | Reject | Unreasonable future timestamp |
| `now - iat` exceeds max-age | Reject | Token too old |
| `exp - iat` exceeds max-lifetime | Reject | Issuer granted excessive lifetime |
| A time claim is a string or object | Reject | NumericDate check |
| A mandatory claim is missing | Reject | Profile compliance |
| Claims are consistent yet signature is invalid | Reject entire token | Never trust unverified payload |
| Clock skew within leeway | Handle per tolerance policy | Clock skew check |
| Leeway applied in both library and app | Detect if total tolerance exceeds config | Prevent double leeway |

Run tests at exact boundaries, one second before, one second after, and at leeway boundaries. For fractional NumericDates, also test precision and rounding behavior.

## 16. Key Principles to Remember

1. `iat` records issuance time; `nbf` is the activation bound; `exp` is the expiration bound.
2. Without leeway, the usable window when both `nbf` and `exp` exist is `nbf <= now < exp`.
3. When `nbf` and `exp` jointly bound a validity window, applications should reject `nbf >= exp`.
4. `iat` can precede or follow `nbf` depending on whether tokens are active immediately or scheduled; do not impose one universal ordering unless required by the profile.
5. `iat < exp`, max-age, and max-lifetime are useful consistency policies that must be defined explicitly per profile/application.
6. Distinguish token age (`now - iat`) from declared lifetime (`exp - iat`) and remaining lifetime (`exp - now`).
7. Handle future timestamps and leeway via small, explicit policies; never use tolerance to conceal bad timestamps.
8. Distinguish optional generic JWT claims from mandatory profile claims.
9. Verify NumericDate type, seconds units, and precision before comparing.
10. Trust claims only after verifying cryptographic protection; continue checking issuer, audience, token type, and permissions.

### Standard References

- [RFC 7519 — JSON Web Token (JWT), Sections 2 and 4.1.4–4.1.6](https://www.rfc-editor.org/rfc/rfc7519): definitions of NumericDate and time claims `exp`, `nbf`, `iat`.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): practices for verifying JWTs, keys, algorithms, and contextual claims.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and specific claim requirements.
- [OpenID Connect Core 1.0, Section 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDToken): ID token and time-claim validation rules.

**Conclusion:** Temporal validity in a JWT requires evaluating `iat`, `nbf`, and `exp` together. Recipients must check each claim's boundaries, confirm timestamps form a coherent interval per profile, apply controlled leeway, and clearly separate RFC requirements from additional application policies.
