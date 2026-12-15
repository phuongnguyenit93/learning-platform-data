# Expiration and Not-Before Validation

## Learning objectives

After this lesson, you will be able to:

- Explain the meaning of the two time claims **exp (expiration time)** and **nbf (not before)** in JSON Web Tokens (JWTs), and distinguish them from **iat (issued at)**.
- Apply exact boundary conditions: a JWT is **expired at timestamp `exp`** and **cannot be used before timestamp `nbf`**.
- Read **NumericDate** accurately as seconds since the Unix epoch, avoiding mixing seconds with milliseconds or UTC time with display time zones.
- Choose a small, bounded **clock skew/leeway** to tolerate clock drift without inadvertently overextending token validity.
- Design time checks alongside signature/status verification, issuer, audience, token type, scope, and authorization at the Resource Server.
- Write or test time validators covering expired, not-yet-valid, missing claims, mistyped data, clock skew, and revoked tokens.

## 1. Why is a valid signature still not enough?

Suppose the Authorization Server issues an access token for a client to call the Orders API at 10:00. The token is properly signed and carries scope **orders:read**, but is valid for only 15 minutes.

- At **10:05**, the token may be accepted if other conditions are also met.
- At **10:15**, the token has reached its expiration timestamp; the Resource Server must not accept it merely because its signature remains valid.
- If the token was set to be valid only **starting at 10:03**, any request before that timestamp must be rejected despite a valid signature.

This demonstrates that **signatures protect issuing origin and integrity**, whereas **time claims restrict when the token may be used**. Signature verification cannot substitute for checking **exp** and **nbf**.

In OAuth 2.0/OIDC systems, distinguish two layers:

1. **Token validation:** Is the token the right type, right issuer and audience, valid signature/status, and within its validity window?
2. **Authorization:** Is the principal permitted to perform this action on this resource, in this tenant, at the current time?

A token within its valid time window passes only part of the first layer; it **does not automatically grant business permissions**.

## 2. `exp`, `nbf`, and `iat` in JWTs have distinct meanings

RFC 7519 defines three time-related registered claims:

| Claim | Full name | Meaning | Default condition when enforced |
| --- | --- | --- | --- |
| **exp** | Expiration Time | Timestamp **from which onward** the JWT must not be accepted. | Token is valid only when evaluation time is **before `exp`**. |
| **nbf** | Not Before | Timestamp **before which** the JWT must not be accepted. | Token is valid only when evaluation time is **at or after `nbf`**. |
| **iat** | Issued At | Timestamp when the JWT was issued. | Helps evaluate token age; **does not replace `exp`/`nbf`**. |

Hypothetical payload example:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1730000000,
  "nbf": 1730000000,
  "exp": 1730000900
}
~~~

This is an **illustrative JSON payload**, not a signed JWT. The difference between **exp** and **iat** in the example is **900 seconds** (15 minutes).

### Mathematical conditions

Let **t** be the time at which the Resource Server evaluates the token, in the same NumericDate unit.

Without applying time tolerance (leeway):

~~~text
exp present:   t < exp      => not yet expired
               t >= exp     => expired

nbf present:   t >= nbf     => active validity has started
               t < nbf      => not yet valid

If both claims are required and nbf < exp:
               nbf <= t < exp
~~~

Crucial boundary details:

- At **t = exp**, the token **is already expired**. Never use `t <= exp`.
- At **t = nbf**, the token **is already allowed to be valid**. Never use `t > nbf`, which would wrongly reject the token right on the boundary.
- A JWT with only **exp** can be valid before `exp` under time checks; a JWT with only **nbf** can be valid from `nbf` under `nbf` rules. **Application/profile policy** may require both.
- **iat** does not by default make a token effective from `iat` or expire after a fixed interval. If an age limit measured from `iat` is needed, that is an **additional rule** that must be explicitly defined.

> The conditions above assume the token has passed other checks. `exp`/`nbf` data from an unverified payload **must never be used as evidence of validity**.

## 3. NumericDate: seconds, not milliseconds

Per RFC 7519, time claims like **exp**, **nbf**, and **iat** take **NumericDate** values: the number of seconds from the Unix epoch **1970-01-01T00:00:00Z**, following the RFC's time definition.

Key characteristics:

- NumericDate may be an integer or a number with a fractional part per the standard, not necessarily an integer only.
- This value is **not** a formatted datetime string like **2026-11-23T10:00:00+07:00**.
- This value is **not** the millisecond count typically returned by JavaScript's **Date.now()**.
- Vietnam time zone or UTC only affects how time is **displayed**, not the actual instant of `exp`/`nbf`.
- **iat**, **nbf**, and **exp** must be interpreted in the same time scale; never compare seconds against milliseconds.

Unit example in Java/JavaScript:

~~~text
Unix seconds:       1_730_000_000
Unix milliseconds:  1_730_000_000_000

The same instant, differing in unit by a factor of 1000.
~~~

### Common unit bug

~~~text
// Wrong because nowMillis and expSeconds have different units
nowMillis = currentTimeMillis()
if (nowMillis >= jwt.expSeconds) reject(EXPIRED)

// A more appropriate comparison
nowSeconds = currentTimeMillis() / 1000
if (nowSeconds >= jwt.expSeconds) reject(EXPIRED)
~~~

The pseudocode above uses integer seconds for illustration. When handling fractional NumericDates or when high precision is needed, convert both sides to **Instant** at the appropriate precision rather than truncating unintentionally.

### Bug making tokens live far too long

Conversely, if an **exp value in milliseconds** from a separate system is read as seconds, the token can be interpreted as remaining valid far into the future. This is a severe bug because it defeats token lifetime limits.

To guard against data errors, the server should:

1. Parse `exp`/`nbf` against the **trusted profile's** schema, rejecting arbitrary data types.
2. Reject values outside reasonable bounds or causing arithmetic overflow.
3. Enforce a maximum age/lifetime policy if required by the API.
4. Test values in seconds, milliseconds, fractions, negative numbers, and very large numbers.

## 4. Exact expiration checking

The **exp** claim specifies the point at which the token must no longer be accepted. Per RFC 7519, the processing time must be **before** `exp` for the request to satisfy the expiration check.

Example without leeway:

~~~text
exp = 1_000

t = 999       -> not expired
t = 1_000     -> expired
t = 1_001     -> expired
~~~

A buggy validator might allow `t` equal to `exp`:

~~~text
Wrong: if (now > exp) reject
Right: if (now >= exp) reject
~~~

Even in systems with millisecond or sub-second resolution, the condition remains the same: **now must be strictly less than exp**. Do not alter the logic because of rounding choices.

### How to handle missing `exp`?

In general JWTs, registered claims may be optional unless required by a profile or application. However, for **access tokens protecting APIs**, security policy normally requires a finite lifetime and a valid `exp`; many specialized token profiles also explicitly require `exp`.

Therefore, never conclude:

~~~text
If exp is absent, the token never expires.
~~~

Instead, specify by contract:

~~~text
If the access token profile requires exp:
    missing or mistyped exp -> reject token.
~~~

For opaque tokens, expiration may be managed by the Authorization Server in token state and reflected via introspection; the Resource Server does not peel apart an opaque string to infer `exp`.

### Additional maximum TTL checks

A validly signed JWT with `exp` set years after `iat` can still violate internal policy if the Resource Server only wants access tokens with a maximum age of 15 minutes.

When required, the validator should add a **max token lifetime** rule, for example:

~~~text
Configured limit:       15 minutes
Token:                  iat = 1_000, exp = 101_000
Outcome:                reject per policy due to excessive lifetime
~~~

The 15-minute limit is only a **policy example**, not an OAuth or JWT default. Understand `iat`/`exp` semantics per profile while checking consistency of the time pair.

## 5. Exact not-before checking

The **nbf** claim specifies the timestamp **before which** the token must not be accepted. It can be used for tokens issued ahead of an access window start, session timing rules, or scheduled activation cases.

Without leeway:

~~~text
nbf = 1_000

t = 999       -> not yet valid
t = 1_000     -> not-before condition satisfied
t = 1_001     -> not-before condition satisfied
~~~

Pseudocode:

~~~text
if (now < nbf) reject(NOT_YET_VALID)
~~~

**Do not treat `nbf` as an expiration date.** After `nbf`, a token can still be rejected due to `exp`, signature, issuer, audience, scope, revocation, or business permissions.

### `nbf` is not `iat`

In some tokens, **nbf** equals **iat**; however, never assume the two values are always identical.

~~~text
iat = 1_000     // issued
nbf = 1_300     // usable after 300 seconds
exp = 2_200     // expires
~~~

In this situation, the token was issued before it is permitted to be used. If a validator checks only `iat` and ignores `nbf`, it can accept the token too early.

### Should `nbf >= exp` be rejected?

If both claims are present and **nbf >= exp**, there is no positive interval satisfying **nbf <= t < exp** without leeway. The validator may reject the token for inconsistent time configuration per policy.

Even with leeway, never use tolerance to turn a logically broken token interval into a long-lived valid token. Enforce claim consistency and proper token generation at the Authorization Server.

## 6. Leeway: clock-skew tolerance, not arbitrary lifetime extension

In distributed systems, clocks across the AS, API gateway, Resource Server, and client can drift slightly. RFC 7519 allows verifiers to apply a **small leeway**, usually a few minutes or less, to account for clock skew.

If **L** denotes the allowed leeway, a consistent formulation is:

~~~text
Expiration:
    valid if now < exp + L

Not-before:
    valid if now + L >= nbf

Without leeway:
    L = 0
~~~

**These formulas actively widen the token acceptance window.** Consequently, `L` must be configured on the Resource Server side based on risk and measured clock error; never let clients choose `L` or adjust `exp` to bypass checks.

Example:

~~~text
exp = 1_000
nbf = 800
L   = 30 seconds

now = 970   -> valid by time
now = 1_000 -> still acceptable due to leeway (though exp has been reached)
now = 1_029 -> still within tolerance
now = 1_030 -> expired under L=30 policy
~~~

A not-before example:

~~~text
nbf = 1_000
L   = 30 seconds

now = 969 -> not yet valid
now = 970 -> acceptable due to leeway
now = 999 -> acceptable due to leeway
now = 1_000 -> nbf timestamp reached
~~~

**Caution:** `L` on `exp` extends usability after `exp`; `L` on `nbf` allows early use before `nbf`. For sensitive permissions or strictly scheduled tokens, a smaller `L` or zero leeway for the corresponding claim may be necessary per contract and risk policy.

### Should `L` be set to hours to reduce errors?

No. Excessive leeway lets expired tokens stay accepted for a long time or lets future-dated tokens be used far too early. If servers drift badly, **fix clock synchronization** instead of hiding the issue behind a huge leeway.

### Should the same `L` be used for `exp` and `nbf`?

It can be, though not mandatory if the profile/library supports separate settings. What matters is having clear, risk-tested rules consistent across APIs accepting the same token type. Avoid letting individual teams add uncontrolled tolerances.

## 7. `iat` is issuance time, not a substitute for `exp` or `nbf`

The **iat (Issued At)** claim indicates when the JWT was created. It commonly assists with evaluating token age, checking time plausibility, or enforcing custom rules such as maximum token age.

Common misconceptions:

| Misconception | Reality |
| --- | --- |
| Having `iat` tells you when the token expires. | No. You need `exp` or an explicit lifetime rule established by profile/policy. |
| Token is valid when `now > iat`, no `nbf` needed. | No. `nbf` is independent and may be in the future relative to `iat`. |
| `iat` always equals `nbf`. | Not required. |
| `iat` of a new JWT equals when the user last logged in. | No. A token may be issued via a refresh token without fresh user authentication. |
| `iat` in the past proves the token has not been revoked. | No. Revocation/session status is a separate check. |

Some profiles require `iat`; a system may also reject tokens with `iat` too far in the future beyond clock-skew tolerance or older than policy allows. Those are **additional validation rules**, not changes to the definitions of `exp` and `nbf`.

In OIDC, **auth_time** (when present) indicates when the user actually authenticated. An ID token's **iat** does not replace `auth_time` when the application requires proof of recent authentication or step-up.

## 8. Order of responsibility: never trust `exp`/`nbf` in a forged token

A client can easily craft a JSON payload with `exp` set far in the future. Therefore, **a mathematically valid `exp` cannot turn a forged token into a trusted one**.

Sensible workflow for JWT access tokens:

1. Receive token via an allowed channel and identify the right token profile/format.
2. Use a verifier configured for a **trusted issuer**, with allowed algorithms/keys; prevent token confusion.
3. Verify the JWT signature; if encrypted per profile, handle decryption per spec.
4. Verify **iss**, **aud**, token type, and profile-mandatory claims.
5. Verify **exp**, **nbf**, **iat if policy requires**, consistency, and configured leeway.
6. Check token revocation/session status or sender binding if required by the API.
7. Check **scope**, principal, tenant, permission, and resource policies.

Different libraries arrange steps differently in their pipelines. The invariant is **never using unverified claims to grant access or pick arbitrary trust roots**.

~~~mermaid
flowchart TD
    A["Receive access token"] --> B{"Valid profile and trusted issuer?"}
    B -->|No| X["Reject token"]
    B -->|Yes| C{"Valid signature/status and audience?"}
    C -->|No| X
    C -->|Yes| D{"exp valid within configured leeway?"}
    D -->|No| X
    D -->|Yes| E{"nbf valid within configured leeway?"}
    E -->|No| X
    E -->|Yes| F{"Scope, sender proof, and extra status pass?"}
    F -->|No| X
    F -->|Yes| G{"Principal authorized for resource?"}
    G -->|No| Y["Deny operation"]
    G -->|Yes| H["Allow request"]
~~~

**Signature and time validity are two separate checks.** A JWT with a valid signature that is expired must be rejected; a JWT with a future `exp` and an invalid signature must also be rejected.

## 9. How do JWT and opaque tokens differ in time checks?

A JWT access token can carry **exp** and **nbf** for local Resource Server verification after verifying signature/issuer/audience appropriately. Opaque access tokens do not ask the Resource Server to read claims from the token string itself.

| Aspect | Self-verified JWT access token | Opaque access token via introspection |
| --- | --- | --- |
| Source of time checks | Claims verified by signature and trusted profile. | Token status/metadata returned by AS over trusted introspection channel. |
| `exp`/`nbf` | RS checks time properly after verifying token validity. | AS normally computes `active` considering validity; RS enforces profile-required attributes when supplied. |
| Early revocation | Not inherent from `exp`/`nbf` alone; needs separate status mechanism. | AS can return **active=false** when token is revoked/expired per policy. |
| Caching | Public keys and policies can be cached; token remains valid per `exp`/`nbf`. | Caching **active=true** can delay revocation visibility at the RS. |
| Clock skew | RS needs an explicit clock/leeway. | AS and RS still need synchronized clocks; cache/introspection also have TTLs and policies. |

Illustrative introspection response:

~~~json
{
  "active": true,
  "client_id": "dashboard-client",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1730000000,
  "nbf": 1730000000,
  "exp": 1730000900
}
~~~

An **active=true** response indicates the AS considers the token active according to its records at check time. It does not mean the Resource Server can skip checking audience, scope, token type, or resource permissions.

Do not take an opaque token string and try decoding it as a JWT unless the AS defines it that way. **Token format must follow the issuer contract**, never inferred from dot count or input string length to decide trust.

## 10. Boundary error cases to handle

| Case | Condition | Expected behavior |
| --- | --- | --- |
| **Expired right at boundary** | `now = exp`, `L = 0`. | Reject. |
| **One time unit early** | `now < exp`, `nbf` reached, `L = 0`. | Passes time check; still requires other checks. |
| **Not yet valid** | `now < nbf - L`. | Reject. |
| **Just reached `nbf`** | `now = nbf`. | Passes `nbf` check. |
| **Missing `exp`** | Profile requires `exp`. | Reject token violating profile. |
| **String `exp`** | `exp = "1730000900"` in profile requiring NumericDate. | Reject mistyped data. |
| **`exp` out of range** | Value cannot parse safely or exceeds max token age. | Reject per schema/policy without integer overflow. |
| **`nbf` after `exp`** | `nbf >= exp` when policy requires positive validity interval. | Reject inconsistent claims. |
| **`iat` far in future** | `iat` exceeds `now` + accepted tolerance. | Reject if policy/profile checks `iat` this way. |
| **Missing `nbf`** | Profile permits omission. | Do not enforce `nbf`; still check `exp` and other conditions. |
| **Multiple hosts with drifted clocks** | RS clock fast/slow relative to AS. | Synchronize clocks; apply small bounded leeway if needed. |
| **Token revoked before `exp`** | Valid signature, before `exp`. | Reject if revocation mechanism/policy requires and status is reflected. |

It is vital to distinguish **passing time checks** from **being authorized**: a token passing every row above can still be invalid for wrong issuer, wrong audience, or insufficient scope.

## 11. Java example: checking timestamps after verifying a JWT

The example below uses **java.time.Instant**, **Clock**, and **Duration** to illustrate boundary conditions. It is a **time-claims checker component**, **not** a JWT decoder, and does not verify signatures or issuer/audience. In production, use a reputable security library performing full validation per profile.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class TokenTimeChecks {
    public enum Result {
        VALID_TIME,
        MISSING_EXP,
        INCONSISTENT_INTERVAL,
        NOT_YET_VALID,
        EXPIRED,
        ISSUED_IN_FUTURE
    }

    public record Times(Instant exp, Instant nbf, Instant iat) {}

    public static Result check(
            Times times, Clock clock, Duration leeway
    ) {
        Objects.requireNonNull(times);
        Objects.requireNonNull(clock);
        Objects.requireNonNull(leeway);

        if (leeway.isNegative() || leeway.compareTo(Duration.ofSeconds(30)) > 0) {
            throw new IllegalArgumentException("Unsupported leeway");
        }

        if (times.exp() == null) {
            return Result.MISSING_EXP;
        }
        if (times.nbf() != null && !times.nbf().isBefore(times.exp())) {
            return Result.INCONSISTENT_INTERVAL;
        }

        Instant now = clock.instant();

        // From exp onward, must not be accepted, except configured leeway.
        if (!now.isBefore(times.exp().plus(leeway))) {
            return Result.EXPIRED;
        }

        // Accepted from nbf onward, accounting for small configured tolerance.
        if (times.nbf() != null && now.plus(leeway).isBefore(times.nbf())) {
            return Result.NOT_YET_VALID;
        }

        // Application-specific rule: reject iat too far in the future.
        if (times.iat() != null && now.plus(leeway).isBefore(times.iat())) {
            return Result.ISSUED_IN_FUTURE;
        }

        return Result.VALID_TIME;
    }

    private TokenTimeChecks() {}
}
~~~

**Limitations to note in this example:**

- The **30-second** cap on leeway is **illustrative policy only**, not a universal recommendation. `Duration.ZERO` can be configured if no drift is tolerated.
- The code assumes **exp, nbf, and iat have already been parsed into valid `Instant`s from verified claims**. For untrusted input, enforce schema and bounds **before** calling this method; `.plus(...)` can overflow with extreme instants.
- In real applications, returning **VALID_TIME** **does not mean the JWT is valid**; signature, issuer, audience, token type, scope, sender binding, and related status still apply.
- Checking **iat in the future** is an optional policy addition, not a mandatory requirement of `iat` in RFC 7519.
- Passing **Clock** as a parameter enables deterministic testing at fixed instants independent of the test machine's wall clock.

### A Java test focusing on boundary conditions

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

public class TokenTimeExample {
    static void example() {
        Instant exp = Instant.ofEpochSecond(1_000);
        Instant nbf = Instant.ofEpochSecond(900);
        TokenTimeChecks.Times times =
                new TokenTimeChecks.Times(exp, nbf, null);

        Clock before = Clock.fixed(
                Instant.ofEpochSecond(999), ZoneOffset.UTC);
        Clock atExp = Clock.fixed(
                Instant.ofEpochSecond(1_000), ZoneOffset.UTC);
        Clock atNbf = Clock.fixed(
                Instant.ofEpochSecond(900), ZoneOffset.UTC);

        assert TokenTimeChecks.check(times, before, Duration.ZERO)
                == TokenTimeChecks.Result.VALID_TIME;
        assert TokenTimeChecks.check(times, atExp, Duration.ZERO)
                == TokenTimeChecks.Result.EXPIRED;
        assert TokenTimeChecks.check(times, atNbf, Duration.ZERO)
                == TokenTimeChecks.Result.VALID_TIME;
    }
}
~~~

Timestamps **1000** and **900** are synthetic Unix second values for testing logic, not real token issuance times. For production tests, use a test framework whose assertions run even when the JVM is launched without **-ea**, rather than relying on Java's `assert`.

## 12. Why must time be synchronized across multiple machines?

Suppose the AS issues a token with `exp = 10:15:00 UTC`, and two Resource Servers have clocks:

~~~text
AS clock:               10:14:45 UTC
Resource Server A:      10:14:45 UTC
Resource Server B:      10:15:35 UTC   // 50 seconds fast
~~~

If `L = 0`, Server B rejects the token earlier than Server A even though requests arrive at the same physical instant. If Server C runs slow behind the AS, it can accept tokens long past expiration.

Measures:

1. Synchronize server clocks via a trusted time source like NTP in a managed environment.
2. Monitor drift and alert above thresholds rather than cranking up leeway until all tests pass.
3. Configure small leeway aligned with acceptable real-world drift and token risk.
4. Use **Clock/Instant** consistently in code; never mix UTC with local time zones or seconds with milliseconds.
5. Test fast clocks, slow clocks, sudden clock jumps, and multiple API instances.

### Wall clock vs. monotonic clock

**exp/nbf** are absolute timestamps, so they require a **wall clock** mappable to the Unix epoch. Monotonic clocks are useful for measuring **durations** and timeouts within a process, but cannot convert to JWT `exp` without a trusted reference point.

If a server's clock jumps backward or forward abruptly, token evaluation changes. Therefore, clock synchronization and monitoring are just as important as the timestamp comparison code.

## 13. Expiration and not-before in the OAuth 2.0/OIDC lifecycle

**Access token:** the AS can issue JWT access tokens with `exp`/`nbf` or opaque tokens with managed expiration. The RS must reject tokens no longer valid under the contract.

**Refresh token:** sent to the token endpoint to obtain new access tokens. Refresh token lifetime/status is **independent** of the access token's `exp`; a refresh token can expire, be revoked, rotate, or be rejected under session policy.

**OIDC ID token:** serves the **client/relying party**, not the Resource Server. The client must verify signature, issuer, audience, `exp`, and related OIDC conditions; never use an ID token instead of an access token to call the Orders API.

**Authorization code:** usually very short-lived and single-use, not an access token for a Resource Server to check `exp` like a JWT. The AS manages code validity at the token endpoint and verifies client, redirect URI, and PKCE.

### Should clients refresh before or after `exp`?

Clients can proactively request a new access token **near expiration** to avoid in-flight rejections. However:

- **The client predicts expiry** for better UX; **the Resource Server independently verifies** tokens on each request.
- The **expires_in** field in a token response expresses access token lifetime relative to response time; **exp** is an absolute timestamp in a JWT when present. Never conflate the two or treat the client's clock as authoritative for API authorization.
- If the AS does not issue a refresh token, the client must follow an eligible flow for a new token; it cannot edit `exp` in a JWT.
- Do not retry every **401** infinitely. Wrong audience, forged tokens, or issuer errors are not cured by refreshing.
- Use **single-flight** coordination if concurrent requests trigger refreshes, especially when refresh token rotation uses single-use refresh tokens.

### Does passing `exp` mean the user is logged out?

Not necessarily. An expired access token only means that specific token can no longer be used. Login sessions, grants, and refresh tokens have independent lifecycles. Conversely, **logging out or revoking an RT does not guarantee all issued JWT access tokens are immediately invalidated** if RSs verify offline only.

## 14. `exp`/`nbf` do not replace revocation and replay protection

These two claims bound the **acceptable time window**, but do not prevent a stolen copy of a token from being used inside that window.

Example:

~~~text
Token issued:     10:00
nbf:              10:00
exp:              10:15

10:04   Attacker steals a bearer access token.
10:05   Token is valid; can be used against the API.
10:06   System detects token compromise.
10:07   Policy requires blocking new requests even before exp.
~~~

To satisfy the 10:07 requirement, the Resource Server needs revocation/state mechanisms or dynamic policy, not just `exp` checks. Implementations can include:

- **Opaque tokens + introspection** to check status with SLA-appropriate freshness.
- **JWT + denylist/session/policy lookup** or revocation notifications to the API.
- **Short-lived access tokens** to shrink the exposure window when SLAs permit.
- **Sender-constrained tokens** such as DPoP or mTLS per profile to hinder stolen bearer copies without the matching key.
- Checking **audience**, scope, tenant, current permissions, and transaction policies; an unexpired token does not authorize operating on every resource.
- For state-changing transactions, adding business **idempotency/nonces** to block duplicate execution. `exp`/`nbf` do not verify whether a request was already processed.

Expiration and not-before also do not replace **issuer, signature, algorithm, type, and audience** checks. Every condition must be enforced at the proper trust boundary.

## 15. Error behavior and observability

If an access token is not yet valid or has expired, the Resource Server typically treats it as an unacceptable credential and returns **401 Unauthorized** per the API security profile, optionally with Bearer error **invalid_token** per RFC 6750. Valid tokens lacking scope/permissions can lead to **403 Forbidden**; distinguish the two error classes.

Keep in mind:

- **Never return the full JWT**, refresh token, or sensitive payload in error responses or logs.
- Log internal reason codes such as **TOKEN_EXPIRED**, **TOKEN_NOT_YET_VALID**, **CLOCK_SKEW_DETECTED** and minimal context for incident triage.
- Do not let clients infer excessive details about accounts, keys, or sensitive states via error differentiation.
- Track rejection rates by `exp`, `nbf`, and inter-node clock skew. A sudden spike in rejections can indicate a clock sync failure rather than an attack.
- When using introspection, monitor cache TTL and revocation lag so you never claim "instant revocation" while active results remain cached.

**Never adjust the server clock to match a client clock** and never accept a client-supplied **current_time** field to evaluate `exp`/`nbf`.

## 16. Suggested validator test suite

A test suite can use **Clock.fixed** and generate test JWTs with dedicated test keys or claims-parsing stubs. In integration tests, verify signature, audience, issuer, and policy alongside time.

| Test | Setup | Expected |
| --- | --- | --- |
| Exactly at `exp`, no leeway | `now = exp`, `L = 0` | **EXPIRED**. |
| Just before `exp` | `now = exp - 1 second`, `nbf` reached | Passes time check. |
| Just after `exp` | `now = exp + 1 second`, `L = 0` | **EXPIRED**. |
| Within `exp` leeway | `now = exp + 5 seconds`, `L = 30 seconds` | May pass time check per `L` policy. |
| At end of leeway | `now = exp + 30 seconds`, `L = 30 seconds` | **EXPIRED**. |
| Before `nbf` | `now = nbf - 1 second`, `L = 0` | **NOT_YET_VALID**. |
| Exactly at `nbf` | `now = nbf` | Passes `nbf` check. |
| Within `nbf` leeway | `now = nbf - 5 seconds`, `L = 30 seconds` | May pass `nbf` check per `L` policy. |
| Too early | `now = nbf - 31 seconds`, `L = 30 seconds` | **NOT_YET_VALID**. |
| Missing `exp` | Profile requires `exp` | Reject. |
| Missing `nbf` | Profile allows omission | Not an error by itself if other conditions pass. |
| Mistyped `exp` | `exp` is string or object in JWT profile requiring NumericDate | Reject schema. |
| Seconds/milliseconds | `exp` from external source passed in wrong unit | Reject/flag schema error or unreasonable lifetime. |
| Extreme `exp` | Value overflows when adding leeway | Reject safely, no crash/bypass. |
| `nbf >= exp` | Empty validity interval per policy | Reject inconsistent claims. |
| `iat` far in future | `iat > now + tolerance` | Reject if policy checks `iat`. |
| Bad signature, valid time | JWT with tampered `exp` | Reject signature. |
| Wrong audience, valid time | JWT meant for another API | Reject audience. |
| Revoked before expiry | `exp` not reached, token revoked | Reject per required status mechanism. |
| Drifted server clocks | Two RSs have different `now` | Correct leeway behavior, drift alerts. |

### Self-assessment exercises

Given:

~~~text
iat = 1_000
nbf = 1_100
exp = 1_400
L   = 0
~~~

**Question 1:** At `now = 1_050`, is the token accepted by time checks?

**Answer:** No. The token has not yet reached `nbf = 1_100` even though it was issued at `iat = 1_000`.

**Question 2:** `now = 1_100`?

**Answer:** Passes `nbf` and has not reached `exp`. Still requires verifying signature, issuer, audience, and permissions.

**Question 3:** `now = 1_400`?

**Answer:** Expired, because at timestamp `exp` the token must not be accepted.

**Question 4:** With `L = 20 seconds` enabled, does `now = 1_390` pass the `exp` check?

**Answer:** Yes under time check with leeway; in this case `now` is even before `exp` with `L = 0`.

**Question 5:** With `L = 20`, does `now = 1_420` pass the `exp` check?

**Answer:** No. It hits the exact **exp + L** boundary; `now < exp + L` is no longer true.

**Question 6:** If a client alters `exp` from `1_400` to `2_400` on a signed JWT, is the token valid?

**Answer:** No, if the signature is properly verified. The modified payload will no longer match the valid signature; it must never be accepted just because the new `exp` is in the future.

## 17. Implementation checklist

Before deploying expiration and not-before checks to production, verify:

1. **Trust source:** claims are used only after verifying issuer, algorithm/key, audience, and token profile; opaque tokens are checked via trusted AS/introspection.
2. **Schema:** `exp`/`nbf`/`iat` are read strictly as NumericDate **seconds**; invalid values/overflows are checked, and max TTL limits are enforced if policy requires.
3. **`exp` boundary:** ensure **now >= exp** is rejected when leeway is zero.
4. **`nbf` boundary:** ensure **now < nbf** is rejected when leeway is zero.
5. **Missing claims:** rules clearly specify which of `exp`/`nbf`/`iat` are mandatory vs. optional for each token type/profile.
6. **Leeway:** server-configured, small, justified, and measured; never used to compensate for broken server clocks.
7. **Time sync:** AS/RS clocks are monitored, using UTC/Instant consistently, tested for drift and time jumps.
8. **Authorization:** valid `exp`/`nbf` never implies permission; scope, principal, tenant, and resource permissions are still verified.
9. **Revocation:** clear policy exists when accounts are locked or tokens leak before `exp`; measure revocation and cache latency.
10. **Client refresh:** clients never modify tokens; handle `expires_in`, refresh grants, and controlled retries avoiding races.
11. **Observability:** log reason codes and minimal metadata, never bearer tokens, full JWTs, or refresh tokens.
12. **Boundary tests:** cover exactly-at-`exp`, exactly-at-`nbf`, fractions, seconds/milliseconds, missing/invalid claims, and overflow.

## Conclusion

**`exp` and `nbf` define the time window in which a JWT is permitted to be used**: with zero leeway, the time condition is **nbf <= now < exp** when both claims are present. **`iat`** indicates issuance time and does not replace these two boundaries. NumericDate uses **Unix seconds**, so unit bugs or wrong boundary operators can leave tokens accepted too long or rejected too early.

In OAuth 2.0/OIDC, time checks are just one part of **token validation**. A secure system must also verify signature/status, issuer, audience, token type, scope, and current permissions; manage clock skew and token revocation; and guard against theft and replay. Proper time bounds shrink the abuse window, but **never turn a token into permanent proof of authorization or replace Resource Server access control policies**.

### References

- [RFC 7519 — JSON Web Token (JWT), Section 2: NumericDate](https://www.rfc-editor.org/rfc/rfc7519#section-2)
- [RFC 7519 — Section 4.1.4: exp](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4)
- [RFC 7519 — Section 4.1.5: nbf](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.5)
- [RFC 7519 — Section 4.1.6: iat](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.6)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [OpenID Connect Core 1.0 — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation)
