# Checking exp, nbf, and iat According to Time Policy

## 1. Why Is Time Part of JWT Verification?

JWTs are typically issued for use within a defined time window. A valid signature proves the token data matches the signing key, but does not prove the token is still valid at the time a request arrives. An expired token can still carry a completely valid signature.

Three time claims commonly appear in JWTs:

- **exp (Expiration Time):** the time when the token expires; the token must not be accepted at or after this time, optionally applying a small policy-defined tolerance.
- **nbf (Not Before):** the time when the token becomes valid; the token must not be accepted before this time, optionally applying a small tolerance.
- **iat (Issued At):** the time the token was issued; can be used to verify reasonableness of issuance time and enforce maximum token age.

These claims use the **NumericDate** type, measured in seconds since the Unix epoch per RFC 7519. They are not arbitrary datetime strings and are not milliseconds by default.

It is important to distinguish JWT standard rules from application policy. RFC 7519 defines the meaning and processing rules when these claims are present; the token profile or application contract determines which claims are mandatory, maximum lifetime, clock skew, and additional constraints. Not every JWT is required to include all three of exp, nbf, and iat.

This content belongs to Security - JSON Web Token (JWT) and applies generally across all languages and platforms, independent of Java or Spring Security.

## 2. NumericDate: Time Representation in JWT

RFC 7519 defines NumericDate as a numeric value representing the number of seconds from **1970-01-01T00:00:00Z** to the specified time, ignoring leap seconds. The value can be an integer or a number with a fractional part.

Illustrative example:

~~~json
{
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900
}
~~~

The values above correspond to a 15-minute window from issuance. These are illustrative values; the system must compute against real clocks and its own policy.

### 2.1. Seconds, Not Milliseconds

A common bug is taking a Unix timestamp in milliseconds and writing it directly into a JWT. For example:

| Representation | Example value | Meaning |
| --- | ---: | --- |
| Unix time in seconds | 1893456000 | Standard NumericDate used in JWT |
| Unix time in milliseconds | 1893456000000 | Not the NumericDate unit per RFC 7519 |

If the issuer writes milliseconds while the recipient interprets seconds, the token may be considered valid for tens of thousands of years. If the issuer writes seconds while the recipient interprets milliseconds, the token may be rejected as expired almost immediately.

Both sides must agree on the unit per standard and profile. Never guess units based on digit count.

### 2.2. Fractional Numbers and Precision

NumericDate can have a fractional part. For example:

~~~json
{
  "exp": 1893456000.5
}
~~~

Do not automatically round in a way that lets a token be accepted longer than policy permits. The verifier needs numeric types and comparisons of sufficient precision, checking for overflow and avoiding precision loss when converting across representations.

If the system's profile mandates whole-second timestamps, enforce that rule consistently on both issuer and recipient. Do not impose an integer-only rule on all JWTs unless the profile requires it.

### 2.3. Checking Data Types

The exp, nbf, and iat claims must be represented as JSON numbers per NumericDate. The following values are invalid for claim data types:

~~~json
{
  "exp": "1893456000",
  "nbf": true,
  "iat": {"seconds": 1893456000}
}
~~~

Never coerce strings to numbers, booleans to numbers, or objects to timestamps. Type coercion easily causes components in a system to interpret the same token differently.

Beyond data type, check whether the value falls within the numeric range supported by the system. Reject NaN, Infinity, values causing overflow during unit conversion or arithmetic, and out-of-profile values. Standard JSON has no NaN/Infinity literals; strict parsers must still ensure conversions never yield non-finite values.

## 3. Checking Expiration Time (exp)

The **exp** claim identifies the time after which the token is no longer accepted. Per RFC 7519, if exp is present, the token must not be accepted on or after the expiration time.

Without clock skew:

~~~text
accept_exp = now < exp
reject_exp = now >= exp
~~~

Example of a token with exp at 12:00:00 UTC:

| Evaluation time | Outcome without leeway |
| --- | --- |
| 11:59:59 UTC | Not yet expired |
| 12:00:00 UTC | Expired |
| 12:00:01 UTC | Expired |

Boundary comparisons must be consistent. Do not compare only dates or only minutes; compare full timestamps at the precision supported by policy and NumericDate.

### 3.1. exp Is a Temporal Condition, Not the Only Lifetime Limit

exp marks the end of validity, yet a policy may impose additional limits:

- Maximum token lifetime measured from iat.
- Maximum elapsed time since user authentication.
- Specific limits per token type or resource sensitivity.
- Session termination or account status managed outside the JWT.

For example, a token whose exp is 24 hours away when policy allows access tokens to live at most 15 minutes from iat must still be rejected if it exceeds the age limit.

### 3.2. exp Does Not Provide Revocation by Itself

Once issued, a JWT usually cannot have its exp altered while keeping its signature valid. However, waiting until exp to invalidate a token may be unsuitable when a user logs out, an account is locked, or a signing key is compromised.

If early revocation is needed, the system must add mechanisms such as session state, a jti denylist, introspection, or policy-based key invalidation. Checking exp alone does not guarantee a token has not been revoked.

## 4. Checking Not-Before Time (nbf)

The **nbf** claim identifies the time before which the token must not be accepted. If nbf is present, the recipient must reject the token prior to that time.

Without clock skew:

~~~text
accept_nbf = now >= nbf
reject_nbf = now < nbf
~~~

Example of a token issued in advance that becomes valid at 12:05:00 UTC:

| Evaluation time | Outcome without leeway |
| --- | --- |
| 12:04:59 UTC | Not yet valid |
| 12:05:00 UTC | Becomes valid |
| 12:05:01 UTC | Valid |

nbf is useful when tokens must be minted ahead of use—such as credentials prepared for a deployment window or scheduled job. However, using nbf requires care because clocks between issuer and recipient may drift.

### 4.1. Relationship Between nbf and exp

If both claims appear, policy should require a meaningful validity interval:

~~~text
nbf < exp
~~~

If nbf is equal to or after exp, no normal window exists where the token can be used. Tokens with contradictory time relationships should be rejected, unless a specialized profile explicitly defines another interpretation.

Do not infer nbf from iat or exp if the issuer did not emit that claim and the profile does not define such inference.

## 5. Checking Issued-At Time (iat)

The **iat** claim indicates when the token was issued. Unlike exp and nbf, iat does not by itself define when the token expires or takes effect. It is commonly used to check token reasonableness and enforce policy-defined maximum token age.

### 5.1. Detecting Future-Dated iat

If iat sits too far in the future relative to the current clock, causes may include:

- Misconfigured issuer clock.
- Drifted recipient clock.
- Token created with forged or anomalous timestamps.
- Timestamp unit or precision conversion error.

Policy may allow a small tolerance, but must enforce an upper bound:

~~~text
require iat <= now + allowedClockSkew
~~~

If iat exceeds this boundary, reject the token. Never accept an arbitrarily future iat merely because exp is also in the future.

### 5.2. Bounding Token Age with iat

If policy specifies a maximum age **maxTokenAge**, verify:

~~~text
token_age = now - iat
require token_age <= maxTokenAge + applicableLeeway
~~~

Whether leeway is added to max age must be stated explicitly in policy; a system may choose not to add leeway or to apply a distinct tolerance. Never let different endpoints interpret this differently.

Example:

| Policy | Value |
| --- | ---: |
| maxTokenAge | 900 seconds |
| clock skew | 60 seconds |
| iat | 10:00:00 UTC |
| now | 10:15:30 UTC |

The token age is 930 seconds. If policy applies the 60-second leeway to the age check, the token remains within the 960-second limit; if policy does not apply leeway to max age, the token exceeds 900 seconds and is rejected. The decisive point is that policy must specify how tolerance applies, leaving neither the library nor individual endpoints to guess.

### 5.3. iat Does Not Replace exp

A token with a very recent iat can still be expired if exp has passed or precedes the current time. Conversely, a token with a far-future exp can still be rejected if its iat is too old under maxTokenAge.

Therefore:

- exp checks the end of validity.
- nbf checks the start of validity.
- iat records issuance time and supports age/reasonableness checks.

Never use iat alone to determine whether a token is currently valid.

## 6. Overall Time Policy

A time policy should define at minimum:

| Component | Question to answer |
| --- | --- |
| Required claims | Are exp, nbf, and iat mandatory? |
| Maximum lifetime | What is the maximum exp - iat duration? |
| Maximum token age | How old may a token be measured from iat? |
| Clock skew/leeway | How much drift is permitted between clocks? |
| Time source | Which clock source supplies current time? |
| Precision | Whole-second comparison or fractional support? |
| Missing claims | How are missing required claims handled? |
| Relationship | Which nbf, iat, exp relationships must hold? |
| Profile | What are the specific rules for access tokens, ID tokens, or assertions? |

Illustrative policy example:

~~~yaml
timeValidation:
  requireExp: true
  requireIat: true
  requireNbf: false
  maxTokenLifetimeSeconds: 900
  maxTokenAgeSeconds: 900
  clockSkewSeconds: 60
  rejectFutureIatBeyondSkew: true
  requireNbfBeforeExp: true
~~~

This is not standard JWT configuration syntax; it illustrates an application contract. Real systems must specify exactly how leeway applies to each condition rather than using a single tolerance with ambiguous scope.

### 6.1. Time Rules Must Match the Token Profile

Do not apply the same lifetime to every JWT:

| Token type | Common time-design approach |
| --- | --- |
| Access token | Relatively short lifetime; max age bounded per API risk |
| ID token | Per OIDC Core and OpenID Provider lifetime; client checks exp and flow conditions |
| Client assertion | Typically short-lived with anti-replay rules per profile |
| JWT bearer assertion | Per token exchange contract; may require jti and reuse checks |
| Internal token | Based on risk, clock sync capability, and inter-service sensitivity |
| Single-use token | Beyond timestamps, requires usage state/nonce/jti against replay |

These are design guidelines, not mandatory lifetimes for all systems. Policy must derive from the concrete profile and threat model.

## 7. Clock Skew and Clock Synchronization

**Clock skew** is the offset between the clocks of the issuer, resource servers, and related systems. If the issuer mints tokens with iat/nbf/exp using a clock running ahead of the recipient, valid tokens may be rejected prematurely. If the recipient's clock runs slow, expired tokens may be accepted longer than intended.

### 7.1. Use Small, Consistent Leeway

A policy may permit tolerance L:

~~~text
exp: accept only when now < exp + L
nbf: accept only when now + L >= nbf
iat: reject when iat > now + L
~~~

This is a common way to express time tolerance. Maximum token age and maximum lifetime conditions must be specified separately; do not assume L is added to every comparison unless policy explicitly says so.

Leeway should be:

- Small and commensurate with measured clock offset.
- Identical across instances sharing a policy.
- Bounded by a managed maximum, never chosen by the request or token.
- Monitored and reduced as infrastructure time sync improves.
- Never used to mask chronic clock drift.

Excessive leeway widens the token acceptance window, allowing expired or not-yet-valid tokens to be accepted for a substantial duration.

### 7.2. System Time Synchronization

Servers must synchronize UTC time from a trusted source, typically via infrastructure time-synchronization services. Operations should:

- Monitor clock offset across nodes and alert when thresholds are exceeded.
- Ensure containers, VMs, and hosts share consistent time sources.
- Avoid arbitrary manual clock adjustments while serving requests.
- Check synchronization status after VM resume, failover, or server recovery.
- Use a monotonic clock to measure durations and timeouts; use synchronized UTC wall-clock time to compare NumericDate.

A monotonic clock does not replace UTC wall-clock time when comparing Unix timestamps, yet is valuable for measuring elapsed time unaffected by system clock jumps.

### 7.3. Never Trust Client-Supplied Time

Never use client-sent headers, query parameters, or body values as the current time for JWT verification. Evaluation time must come from the verifier's own clock or a trusted internal time source.

## 8. Relationships Between Time Claims

When a profile requires multiple claims, policy may validate sensible relationships:

~~~text
iat <= exp
nbf < exp
exp - iat <= maxTokenLifetime
now - iat <= maxTokenAge
~~~

These conditions are policy examples; not all are mandatory under RFC 7519 for every JWT. Distinguish which conditions belong to the standard/profile and which are additional application rules.

Some cases:

| Scenario | Interpretation | Typical policy behavior |
| --- | --- | --- |
| exp less than or equal to iat | Token expires before or immediately at issuance | Reject |
| nbf equals exp | No useful validity interval | Reject |
| nbf after exp | Contradictory validity interval | Reject |
| iat too far in future | Anomalous clock or token | Reject |
| exp far away, but iat too old | Token exceeds max age | Reject if policy enforces age limit |
| Missing exp when policy requires exp | Missing required claim | Reject |
| Missing nbf when policy makes it optional | Optional claim absent | Continue checking remaining conditions |

Do not synthesize default values for missing claims. If policy requires exp and the token lacks exp, never treat the token as never expiring.

## 9. Time Calculation Examples

Suppose policy specifies:

- exp required.
- iat required.
- nbf optional.
- maxTokenLifetime = 900 seconds.
- maxTokenAge = 900 seconds.
- clock skew = 30 seconds.
- Leeway applies only to exp, nbf, and future iat checks; maxTokenAge adds no leeway.

Token has:

~~~json
{
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900
}
~~~

| now (Unix seconds) | Check | Outcome |
| ---: | --- | --- |
| 1893455970 | now + 30 = nbf | Acceptable for nbf under leeway; still check other conditions |
| 1893456000 | now = iat = nbf | Validity begins |
| 1893456750 | now < exp | Not yet expired |
| 1893456920 | now = exp + 20 | Acceptable for exp under 30-second leeway |
| 1893456930 | now = exp + 30 | Out of tolerance if rule requires now < exp + L |
| 1893456960 | now = exp + 60 | Expired, reject |

In this example, the token duration exp - iat is exactly 900 seconds. If current time exceeds iat by more than 900 seconds, maxTokenAge can also reject the token even if exp still lies within the leeway window. All conditions must apply concurrently.

## 10. Pseudocode for Checking exp, nbf, and iat

The pseudocode assumes signature verification or authenticated decryption succeeded and claims were parsed with valid types:

~~~text
function validateTimeClaims(claims, policy, trustedNow):
    require claims is a verified JSON object

    if policy.requireExp:
        require claims.exp exists
    if policy.requireIat:
        require claims.iat exists
    if policy.requireNbf:
        require claims.nbf exists

    validateNumericDateTypeAndRange(claims.exp, when present)
    validateNumericDateTypeAndRange(claims.nbf, when present)
    validateNumericDateTypeAndRange(claims.iat, when present)

    now = trustedNow.unixSeconds
    leeway = policy.clockSkewSeconds

    if claims.exp exists:
        require now < claims.exp + leeway

    if claims.nbf exists:
        require now + leeway >= claims.nbf

    if claims.iat exists:
        require claims.iat <= now + leeway

    if claims.exp and claims.iat exist:
        require claims.exp > claims.iat
        if policy.maxTokenLifetimeSeconds is configured:
            require claims.exp - claims.iat <= policy.maxTokenLifetimeSeconds

    if claims.nbf and claims.exp exist:
        require claims.nbf < claims.exp

    if claims.iat exists and policy.maxTokenAgeSeconds is configured:
        require now - claims.iat <= policy.maxTokenAgeSeconds

    return TimeValidationResult(valid = true)
~~~

This is illustrative pseudocode. The system must explicitly specify whether maxTokenAge applies leeway, how fractional NumericDates are handled, and profile-specific conditions. The function obtaining current time must use the synchronized verifier clock, never client data.

## 11. Common Mistakes

| Mistake | Consequence | Avoidance |
| --- | --- | --- |
| Ignoring exp | Token can be used indefinitely | Mandate exp per access-token profile and check when present |
| Checking exp by date/minute | Accepting expired tokens within remaining interval | Compare full timestamps |
| Confusing seconds with milliseconds | Premature expiration or overly long lifetime | Use NumericDate in seconds |
| Coercing strings to NumericDate | Inconsistent parsers | Reject mistyped values |
| Ignoring nbf | Token used before permitted time | Check nbf when present or required by profile |
| Treating iat as exp | Misinterpreting temporal semantics | Use exp for expiration; iat for issuance time/age |
| Not bounding max age | Token with distant exp used longer than intended | Apply maxTokenAge when risk warrants |
| Excessive clock skew | Widens token acceptance window | Small, measured, monitored leeway |
| Using client clock | Sender can manipulate evaluation | Use trusted server clock |
| Not checking claim relationships | Nonsensical validity intervals | Check iat/nbf/exp per policy |
| Treating exp as revocation | Compromised tokens stay usable until exp | Implement revocation/session checks where needed |

## 12. Testing Time Boundaries

Time tests must target values immediately before, exactly at, and immediately after boundaries:

| Claim | Test cases |
| --- | --- |
| exp | now = exp - 1; now = exp; now = exp + 1 |
| exp with leeway | now = exp + L - epsilon; now = exp + L; now = exp + L + epsilon |
| nbf | now = nbf - 1; now = nbf; now = nbf + 1 |
| nbf with leeway | now = nbf - L; now = nbf - L - epsilon |
| iat | iat = now; iat = now + L; iat = now + L + epsilon |
| max age | now - iat = maxAge - 1; = maxAge; = maxAge + 1 |
| maximum lifetime | exp - iat at exact limit; one second over; negative value |
| Claim presence | Missing exp/nbf/iat when required and when optional |
| Data types | String, boolean, null, object, oversized number, fractional number |
| Clock behavior | Clock drift, clock jumps, differing nodes, post-failover/resume |

Fix the clock in unit tests rather than sleeping for real time. Choose an epsilon matching the system's precision; if the profile supports fractional NumericDate, test fractional values too.

### 12.1. Testing Clock Skew Across Multiple Nodes

In multi-resource-server environments, the same token should not be accepted on one node and rejected on another solely due to differing leeway configuration. Test that:

- Nodes share the same time policy.
- Actual clock offset remains within defined bounds.
- When a node drifts beyond threshold, the system alerts or drains the node per operational procedure.
- After re-synchronization, tokens are evaluated consistently.

## 13. Time Operations and Monitoring

Time is an operational dependency. Monitor:

- Clock offset between servers and time sources.
- Token rejection rates due to exp, nbf, iat, or max age.
- Counts of tokens with future iat.
- Counts of tokens exceeding policy lifetime.
- Actual token lifetime distribution by issuer/profile.
- Cases where the same token produces differing outcomes across nodes.

Logs should record only error codes and necessary metadata such as policy ID, verified issuer ID, processing timestamp, and offending claim type. Never log full tokens or sensitive claims.

Example internal error codes:

~~~text
TOKEN_EXPIRED
TOKEN_NOT_YET_VALID
TOKEN_ISSUED_IN_FUTURE
TOKEN_TOO_OLD
TOKEN_LIFETIME_EXCEEDED
INVALID_NUMERIC_DATE
REQUIRED_TIME_CLAIM_MISSING
CLOCK_OFFSET_OUT_OF_POLICY
~~~

Public responses may use a generic invalid-authentication message; internal logs distinguish specific reasons for operations and investigation.

## 14. Deployment Checklist

1. [ ] exp, nbf, and iat are parsed as NumericDate in seconds, not milliseconds.
2. [ ] Wrong types, invalid numbers, overflows, and out-of-profile values are rejected.
3. [ ] exp is checked at the boundary now >= exp, with small leeway if allowed by policy.
4. [ ] nbf is checked to reject tokens before their valid start time.
5. [ ] iat is not confused with exp; future iat and max token age are checked when required by policy.
6. [ ] Required claims are determined by token profile; do not assume every JWT has all three.
7. [ ] Relationships among exp/iat/nbf and maximum lifetime are checked if specified by policy.
8. [ ] Clock skew is small, uniform, and explicitly applied per condition.
9. [ ] Current time comes from a trusted server clock; never use client timestamps.
10. [ ] Nodes are time-synchronized and clock drift is monitored.
11. [ ] Negative tests cover time boundaries, fractional numbers, wrong units, and missing claims.
12. [ ] Revocation/session mechanisms exist if tokens must be invalidated prior to exp.
13. [ ] Logs contain no tokens or sensitive claims.

## 15. Reference Standards

- **RFC 7519 — JSON Web Token (JWT):** NumericDate and exp, nbf, and iat claims.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE algorithms; does not replace JWT time rules.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT verification practices and profile/claims enforcement.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claim and validation requirements for JWT access tokens.
- **OpenID Connect Core 1.0:** ID token time rules and verification across authentication flows.

**Core principle:** exp marks the end of validity, nbf marks the start of validity, and iat records issuance time and supports token-age checks. Parse NumericDate accurately, use a trusted clock, apply small policy-defined leeway, and verify temporal relationships before accepting a JWT.
