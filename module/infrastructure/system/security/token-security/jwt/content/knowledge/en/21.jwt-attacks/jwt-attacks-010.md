# Ignoring `exp`, `nbf`, or Mishandling Time Units

JWTs rely on temporal claims to bound when a token is accepted. If a resource server ignores expiration, misparses data types, or confuses seconds with milliseconds, tokens may be accepted after expiration, used prior to their start time, or falsely rejected. This verification flaw can extend the attack window of stolen bearer tokens and cause services to reach inconsistent decisions.

This lesson belongs to the **JWT Attacks** chapter of the **Security – JSON Web Token (JWT)** module. It focuses on NumericDate semantics, validating `exp`/`nbf`/`iat`, time-unit bugs, clock skew, numeric precision, and time-boundary testing. Principles apply across all languages, runtimes, API gateways, and resource servers.

## 1. Three Time Claims Have Distinct Meanings

JWT Registered Claims define three common temporal claims:

| Claim | Full name | Meaning | Question answered |
| --- | --- | --- | --- |
| `exp` | Expiration Time | Time after which the token is no longer accepted | Has the token expired? |
| `nbf` | Not Before | Time at which the token begins to be accepted | Has the token reached its start time? |
| `iat` | Issued At | Time when the token was issued | When was the token minted, and is it unreasonably old or in the future? |

Never treat these three claims as variants of the same timestamp:

- `exp` bounds the end of the validity window.
- `nbf` bounds the start of the validity window.
- `iat` records issuance time; by itself it does not replace `exp`.

A JWT may omit one or more temporal claims under the general JWT specification. However, access token profiles or application policies may require them. Resource servers must enforce the exact contract of the tokens they accept, rather than assuming required claims are always present.

## 2. NumericDate Is Measured in Seconds, Not Milliseconds

RFC 7519 defines NumericDate as the number of seconds from the Unix epoch (`1970-01-01T00:00:00Z`) in UTC, ignoring leap seconds. Values may be integers or include fractional parts.

Illustrative example:

~~~json
{
  "iat": 1735689600,
  "nbf": 1735689600,
  "exp": 1735693200
}
~~~

These values are Unix seconds. The span between `nbf` and `exp` is 3,600 seconds—one hour.

### 2.1. Comparing Against the Current Clock

When implementing checks, convert the current clock to the same unit of seconds:

~~~text
now_seconds = current_unix_time_in_milliseconds / 1000
~~~

Then compare directly against NumericDate:

~~~text
if exp exists and now_seconds >= exp + leeway:
    reject_expired_token

if nbf exists and now_seconds + leeway < nbf:
    reject_token_not_yet_valid
~~~

This pseudocode illustrates applying a small leeway. In production, explicitly define leeway, numeric types, precision, and consistent boundary rules across components.

### 2.2. Seconds and Milliseconds Differ by a Factor of 1,000

One instant can be represented as:

| Unit | Example | Meaning |
| --- | ---: | --- |
| Unix seconds | 1735689600 | Seconds since epoch |
| Unix milliseconds | 1735689600000 | Milliseconds since epoch |

Both numbers represent the same instant, yet they cannot be compared directly. If one side sends seconds while the other interprets milliseconds, results will be wildly skewed.

## 3. What Can Seconds/Milliseconds Bugs Cause?

Time-unit bugs typically arise when the issuer, gateway, and resource service use different clock APIs. Some runtimes return current time in milliseconds, whereas JWT NumericDate mandates seconds.

### 3.1. Issuer Emits Milliseconds While Verifier Reads Seconds

Suppose the issuer writes:

~~~json
{
  "exp": 1735693200000
}
~~~

The issuer placed milliseconds into `exp`. A spec-compliant resource server treats that number as seconds since the epoch. The value becomes a date far in the future, causing the token to be treated as valid for an extraordinarily long time.

Consequences:

- Stolen tokens enjoy an abnormally long usability window.
- Logging out or revoking refresh tokens does not automatically invalidate already issued access JWTs.
- APIs may accept tokens far longer than the issuer intended.
- The flaw can go unnoticed if the system only checks signatures and compares `exp`.

### 3.2. Issuer Emits Seconds While Verifier Reads Milliseconds

Suppose the issuer emits correctly:

~~~json
{
  "exp": 1735693200
}
~~~

Yet the verifier treats this value as milliseconds since the epoch. Converted to a date, it falls in early 1970, so the token is treated as already expired.

Consequences:

- Legitimate users are rejected.
- APIs return 401 even though the token is valid per specification.
- Services using different conversions yield inconsistent outcomes.
- Operations teams may try cranking up leeway to mask the bug, inadvertently opening an expiration gap.

### 3.3. Dividing or Multiplying Incorrectly on One Side

Other pitfalls:

- The issuer divides milliseconds by 1,000 twice, dropping `exp` near the epoch.
- The verifier multiplies NumericDate by 1,000 yet compares it against a current clock in seconds.
- A gateway converts `exp` to milliseconds while a downstream service treats it as seconds.
- One component converts numbers to strings and another parses them under custom rules.

The rule is to choose a clear internal unit, convert exactly once at the boundary, and contract-test issuer and verifier together. In JWTs, wire NumericDate values are always in seconds.

## 4. Boundary Semantics of `exp` and `nbf`

Comparisons at exact boundary instants matter. A single off-by-one operator can extend token validity or reject tokens prematurely.

### 4.1. `exp`: Reject At or After Expiration

RFC 7519 mandates that current time must be strictly before `exp`. Therefore:

- When `now < exp`: not yet expired.
- When `now = exp`: expiration reached; must reject.
- When `now > exp`: expired; must reject.

Condition without leeway:

~~~text
valid_exp = now_seconds < exp
~~~

A common bug is writing `now <= exp`. That comparison accepts the token at the exact instant `exp`, violating "current date/time MUST be before the expiration time."

### 4.2. `nbf`: Reject Before Start Time

For `nbf`:

- When `now < nbf`: token is not yet valid.
- When `now = nbf`: token has reached its start time and may be accepted.
- When `now > nbf`: token is past its start time.

Condition without leeway:

~~~text
valid_nbf = now_seconds >= nbf
~~~

A common bug is writing `now > nbf`, causing the token to be rejected at its exact start instant.

### 4.3. `exp` and `nbf` Define a Validity Interval

When a token carries both claims, the expected valid interval is:

~~~text
nbf <= now < exp
~~~

If `nbf` is greater than or equal to `exp`, the token has no usable validity window. Reject tokens with nonsensical temporal relationships per profile rather than guessing intent.

~~~mermaid
flowchart LR
    A["Before nbf"] -->|"Not yet valid"| B["At nbf"]
    B --> C["Within validity window"]
    C --> D["At exp"]
    D -->|"Expired"| E["After exp"]
    style A fill:#fee2e2,stroke:#b91c1c,color:#111827
    style B fill:#dcfce7,stroke:#15803d,color:#111827
    style C fill:#dcfce7,stroke:#15803d,color:#111827
    style D fill:#fee2e2,stroke:#b91c1c,color:#111827
    style E fill:#fee2e2,stroke:#b91c1c,color:#111827
~~~

## 5. Skipping `exp` Is a Critical Verification Flaw

If a resource server does not validate `exp`, JWTs can keep working long after the issuer intended access to end.

### 5.1. Common Ways `exp` Gets Skipped

- Verifying only the signature without invoking expiration checks.
- Configuring a library with time validation disabled.
- Catching expiration exceptions and continuing to process the request anyway.
- Treating a missing `exp` as infinite or a distant future timestamp.
- Failing to parse `exp` while the validator treats the claim as optional.
- Gateway checks `exp`, yet a downstream service skips it when reached directly.
- One code branch validates `exp`, while an internal-API branch skips it.

### 5.2. Attack Scenario

1. A user logs in and receives a short-lived access JWT.
2. An attacker steals the token from browser storage, logs, or a device.
3. The token expires according to `exp`.
4. The resource server checks only the signature or ignores expiration errors.
5. The attacker continues calling the API with the expired token.

The signature remains valid because the token was unaltered; only its validity period ended. If the API ignores `exp`, the token is still accepted.

### 5.3. Is `exp` Mandatory in Every JWT?

In general JWT, `exp` is optional. However, application profiles may mandate `exp`. For instance, the JWT Profile for OAuth 2.0 Access Tokens (RFC 9068) requires compliant access tokens to include `exp`.

Resource servers must distinguish:

- Generic JWTs whose contract allows omitting `exp`.
- Access token profiles requiring `exp`.
- Internal tokens with dedicated lifetime rules.

If an API accepts only time-bounded access tokens, reject tokens missing `exp`. Never assume a token without `exp` "never expires."

## 6. Skipping or Mishandling `nbf`

`nbf` prevents a token from being used before a specified instant. It is useful when tokens are pre-generated for future activation or when systems enforce scheduled access start times.

### 6.1. Skipping `nbf`

If a verifier ignores `nbf`, tokens can be used earlier than the issuer intended. This can result in:

- Access activating ahead of schedule.
- Tokens minted for a future rollout working immediately.
- Pre-created handoff tokens taking effect prematurely.
- Services disagreeing on when a token becomes valid.

### 6.2. Confusing Units or Inverting `nbf`

Common bugs:

- Comparing current milliseconds against `nbf` in seconds.
- Writing `now > nbf` and rejecting at the exact `nbf` instant.
- Writing `now + leeway < nbf` with excessive leeway, accepting tokens far too early.
- Treating `nbf` as an expiration timestamp and inverting the comparison.
- Silently ignoring `nbf` when the claim is mistyped or fails parsing.

### 6.3. `nbf` Does Not Replace `exp`

A token with `nbf` but no `exp` becomes valid without an end time. If a profile requires short-lived tokens, enforce `exp` explicitly. Never infer `exp` from `nbf` or issuance time unless explicitly specified by contract.

## 7. `iat`: Issuance Time Is Not Expiration Time

`iat` records when the JWT was issued. It aids auditing, detecting future-dated tokens, and enforcing maximum token age.

However, `iat` does not replace `exp`:

- A token with `iat` and no `exp` still has no `exp`-based expiration.
- A token with `exp` and no `iat` can still validate if the profile does not require `iat`.
- Checking `iat` alone does not prove the token is still within its intended lifetime.

### 7.1. Checking Future `iat`

A token whose `iat` lies far in the future may indicate:

- Issuer clock drift.
- Malformed token issuance.
- A component using the wrong time unit.
- A forged or deliberately manipulated payload.

General JWT defines `iat` as NumericDate without imposing a universal future-`iat` rejection rule. A profile may require that `iat` not exceed current time plus leeway.

Example policy:

~~~text
if iat exists and iat > now_seconds + allowed_clock_skew:
    reject_future_issued_at
~~~

### 7.2. Limiting Token Age Using `iat`

An application may require tokens not to exceed a maximum age:

~~~text
token_age = now_seconds - iat

if token_age > maximum_token_age + allowed_clock_skew:
    reject_token_too_old
~~~

This is an optional policy rule, not the default meaning of `iat`. When enabled, specify how missing `iat`, future `iat`, and clock skew are handled.

## 8. Clock Skew Across Issuer, Gateway, and Resource Server

Even when every component uses seconds, system clocks can drift apart. For example:

- Issuer runs 90 seconds ahead of the resource server.
- Gateway runs 40 seconds behind the resource server.
- A cluster node lacks NTP synchronization.
- A suspended/resumed container or VM retains a stale clock.
- A newly provisioned node has misconfigured time or timezone settings.

### 8.1. Fast vs. Slow Clocks Have Opposite Effects

| Verifier clock | Effect on `exp` | Effect on `nbf` |
| --- | --- | --- |
| Ahead of real time | May reject valid tokens prematurely | May accept tokens before real start time |
| Behind real time | May accept expired tokens longer | May reject tokens past real start time |

Clock skew is not merely a UX nuisance. A lagging verifier clock extends acceptance of expired bearer tokens; a fast clock can let tokens pass earlier than `nbf` if leeway is present.

### 8.2. Use UTC/Unix Time, Not Local Time

NumericDate is anchored to the Unix epoch, not local wall time. Never add or subtract timezone offsets when comparing `exp`/`nbf`.

Common mistakes:

- Taking UTC+7 local time and treating it as Unix seconds.
- Parsing a timezone-less date string and defaulting to machine local timezone.
- Applying daylight saving time adjustments to NumericDate.
- Formatting a timestamp as a date string and re-parsing it in another timezone.

Use clock APIs returning Unix epoch time and keep one uniform convention across all services.

### 8.3. Time Synchronization

Safe operations require:

- Synchronizing hosts against trusted time sources, typically NTP or managed time services.
- Monitoring node clock offsets and alerting on threshold breaches.
- Checking clocks after VM/container resume or node replacement.
- Preventing individual services from applying custom timezones or time rules.
- Recording audit timestamps in UTC.
- Testing behavior when clocks jump forward, backward, or lose sync.

Monotonic clocks suit measuring elapsed durations within a single process, whereas NumericDate is absolute epoch time. Never compare a monotonic clock directly against `exp`/`nbf`. Use wall clock to evaluate token timestamps, and monotonic clock for in-process timeouts/durations.

## 9. Leeway: Bounded Clock-Skew Tolerance

RFC 7519 allows a small leeway to tolerate clock skew when checking `exp` and `nbf`. Leeway prevents nodes with minor drift from rejecting valid tokens.

### 9.1. How Does Leeway Shift Boundaries?

Without leeway:

~~~text
exp valid when now < exp
nbf valid when now >= nbf
~~~

With leeway `L`:

~~~text
exp valid when now < exp + L
nbf valid when now + L >= nbf
~~~

Leeway allows tokens to be accepted slightly after `exp` or slightly before `nbf`. Consequently, larger leeway widens the window outside nominal validity.

### 9.2. Do Not Use Large Leeway to Mask Unit Bugs

If a token mixes up seconds and milliseconds, enlarging leeway cannot fix the broken contract. It merely makes timing decisions unpredictable and creates dangerously wide acceptance windows.

Never use leeway to compensate for:

- Clock offsets of hours or days.
- Issuers emitting milliseconds instead of seconds.
- Verifiers parsing the wrong data type.
- Unsynchronized nodes.
- One service using local time while another uses UTC.

Fix the root clock/unit issue and enforce a small, bounded leeway shared consistently across resource servers.

### 9.3. Centralize Leeway Definitions

A profile should specify:

- Maximum permitted leeway.
- Whether leeway applies to `exp`, `nbf`, and `iat` or a subset.
- Whether leeway differs by token class.
- Consistent configuration across gateways and resource services.
- Who may change it and how changes are audited.
- How clock skew is measured to size leeway.

Never let a client or token request a larger leeway than policy allows.

## 10. Data Types, Precision, and Anomalous Values

NumericDate is a JSON number. Do not silently accept arbitrary convertible types.

### 10.1. Do Not Coerce Strings to Numbers

These two payloads are not type-equivalent in JSON:

~~~json
{
  "exp": 1735693200
}
~~~

~~~json
{
  "exp": "1735693200"
}
~~~

The second example is a string, not a NumericDate number. If one service parses strings while another rejects them, they will disagree on token validity.

### 10.2. Reject Non-Valid JSON Numbers

Reject under schema:

- `exp` is `null`.
- `nbf` is boolean or string.
- `iat` is array or object.
- JSON containing `NaN` or `Infinity`, which are invalid JSON numbers under RFC 8259.
- Values exceeding numeric bounds supported by the runtime or profile.
- Numbers rounded in ways that shift time boundaries.

### 10.3. Precision and Overflow

Some runtimes represent numbers using finite-precision floating-point; others have bounded integer ranges. Oversized timestamps can:

- Get rounded.
- Overflow.
- Turn into infinity.
- Truncate fractional parts.
- Flip across signed/unsigned boundaries.

Enforce a sensible NumericDate range, verify finiteness/bounds, and reject extreme values. Ordinary access tokens need not accept timestamps thousands of years in the future.

### 10.4. Fractional NumericDate

RFC 7519 allows fractional NumericDate values. If a system supports fractional seconds, all components must enforce consistent precision rules. If an internal profile restricts timestamps to integer seconds, reject fractions under that profile rather than rounding differently across services.

## 11. Missing Time Claims or Contradictory Relationships

Never interpret a missing claim as infinite lifetime.

| Case | Risk | Recommended policy |
| --- | --- | --- |
| Missing `exp` in a profile requiring `exp` | Token lacks expiration boundary | Reject |
| `exp` is `null` | No valid NumericDate | Reject |
| Missing `nbf` | May be valid if profile does not require it | Follow schema |
| `nbf` greater than `exp` | No coherent validity window | Reject |
| `iat` greater than `exp` | Issuance time after expiration | Reject per profile |
| `iat` far in the future | Clock drift or anomalous token | Reject per policy |
| `exp` far in the future | Token may live excessively due to unit bug | Cap maximum lifetime |
| Negative or out-of-range `exp` | Abnormal timestamp | Reject per schema |

General JWT does not turn every relationship among `exp`, `nbf`, and `iat` into a universal rule for all applications. Access token profiles must define additional constraints matching their model.

### 11.1. Capping Maximum Lifetime

Besides checking valid `exp`, systems can bound:

~~~text
if exp - iat > maximum_access_token_lifetime:
    reject_token_lifetime_too_long
~~~

This applies only when the profile requires both `exp` and `iat` and defines a maximum lifetime. It catches tokens whose `exp` was pushed far forward by unit bugs or issuance faults.

Do not rely on maximum-lifetime checks to replace `exp` checks; verify both.

## 12. Skew Between Gateway and Resource Server

An architecture may validate JWTs at a gateway before forwarding tokens to services. If the two tiers use different units or leeways, the same token can be accepted at the gateway yet rejected by the service, or vice versa.

Example:

| Component | Misconfiguration | Consequence |
| --- | --- | --- |
| Gateway | Reads `exp` in seconds | Rejects expired tokens |
| Resource API | Reads `exp` in milliseconds | May also reject valid unexpired tokens |
| Gateway | Enforces full `exp` check | Blocks expired tokens |
| Resource API | Skips `exp` on direct route | Expired tokens still accepted via direct path |
| Gateway | 30-second leeway | Accepts within short window |
| Resource API | 10-minute leeway | Accepts tokens much later |

Mitigations:

- Standardize on one shared token profile.
- Use identical NumericDate and type rules.
- Configure leeway centrally.
- Leave no route bypassing validation.
- Test the exact same token corpus at the gateway and every resource server.
- Monitor clock offsets and per-service verification outcomes.

## 13. Caching Can Extend Token Acceptance

Some systems cache verification results or authorization decisions to cut load. If a cache entry remains valid past `exp`, expired tokens may still be accepted from stale cache hits.

Principles:

- Never set cache TTL longer than the remaining time until `exp`.
- Factor leeway policy accurately into TTL calculations.
- Cached authorization decisions must also account for privilege changes and session state.
- Never cache active introspection results longer than the revocation SLA.
- Use the same clock basis when computing cache expiration.
- Test cache behavior right at and after token expiration boundaries.

Example:

~~~text
remaining_lifetime = exp - now_seconds
cache_ttl = min(configured_cache_ttl, max(0, remaining_lifetime))
~~~

This is illustrative; real TTLs must account for leeway, revocation state, and application cache policy. Never let caching keep a token alive past its accepted lifetime.

## 14. Secure Time Verification Workflow

~~~mermaid
flowchart TD
    A["Receive JWT"] --> B["Verify signature and token profile"]
    B --> C["Parse claims with strict JSON parser"]
    C --> D{"Are exp/nbf/iat valid NumericDate types?"}
    D -- "No" --> X["Reject"]
    D -- "Yes" --> E["Get UTC Unix time in seconds"]
    E --> F["Check numeric bounds and maximum lifetime"]
    F --> G{"Is exp present if required by profile?"}
    G -- "No" --> X
    G -- "Yes" --> H["Check now < exp + leeway"]
    H --> I{"Is nbf present?"}
    I -- "Yes" --> J["Check now + leeway >= nbf"]
    I -- "No" --> K["Proceed per profile"]
    J --> L{"Are time checks valid?"}
    K --> L
    L -- "No" --> X
    L -- "Yes" --> M["Continue validating issuer, audience, and permissions"]
~~~

Actual execution order may vary by library and profile, yet all time claims must be validated before the token is used for authorization.

### 14.1. General Pseudocode

~~~text
function validate_time_claims(claims, profile, clock):
    now = clock.unix_time_seconds()
    leeway = profile.allowed_clock_skew_seconds

    require(now is finite)
    require(leeway >= 0 and leeway <= profile.maximum_leeway)

    if profile.require_exp:
        require(claims contains exp)

    if claims contains exp:
        require(exp is a valid JSON number)
        require(exp is finite and within supported range)
        require(now < exp + leeway)

    if claims contains nbf:
        require(nbf is a valid JSON number)
        require(nbf is finite and within supported range)
        require(now + leeway >= nbf)

    if profile.require_iat:
        require(claims contains iat)

    if claims contains iat:
        require(iat is a valid JSON number)
        require(iat is finite and within supported range)
        require(iat <= now + leeway)

    if profile.maximum_token_lifetime exists:
        require(exp exists and iat exists)
        require(exp >= iat)
        require(exp - iat <= profile.maximum_token_lifetime)

    if nbf exists and exp exists:
        require(nbf < exp)

    return valid
~~~

This pseudocode illustrates a strict policy. Conditions like `require_iat`, `maximum_token_lifetime`, and inter-claim constraints are profile choices, not universal MUSTs in generic JWT.

## 15. Attack Scenarios and Real-World Failures

### Scenario A — Long-Lived Tokens Because Milliseconds Were Treated as Seconds

An issuer used a clock API returning milliseconds and wrote it directly into `exp`. The resource server properly treated NumericDate as seconds, placing `exp` far in the future.

**Lesson:** verify units at both issuer and verifier; cap maximum token lifetime.

### Scenario B — Valid Tokens Rejected Because Seconds Were Treated as Milliseconds

The issuer emitted `exp` in seconds. The gateway converted the value assuming milliseconds and saw a timestamp in 1970.

**Lesson:** convert units exactly once; use identical units in all comparisons.

### Scenario C — API Swallows Expiration Exceptions

The verification library detected an expired token, yet middleware caught the exception and continued processing the request to avoid disruption.

**Lesson:** expiration errors must fail validation. Never fail-open on expired access tokens.

### Scenario D — `now` Equals `exp` Yet Token Is Accepted

The verifier used `now <= exp`. At the exact instant `exp`, the token was still accepted.

**Lesson:** without leeway, current time must be strictly less than `exp`; reject at or after `exp`.

### Scenario E — `nbf` Ignored

An issuer issued a token with `nbf` set to 12:00 so access would begin only after a contract took effect. The API skipped `nbf` and accepted the token at 11:30.

**Lesson:** validate `nbf` whenever present; profiles must agree on handling.

### Scenario F — Excessive Leeway

An operations team set leeway to 24 hours to work around a drifted node. Expired tokens remained usable for a full day.

**Lesson:** fix the clock; leeway must be small, bounded, and monitored.

### Scenario G — Gateway and Service Use Different Leeways

The gateway accepted tokens for 30 extra seconds, while the resource service accepted them for 10 extra minutes. Expired tokens were blocked on one path yet accepted on another.

**Lesson:** standardize time validation policy and test across services.

### Scenario H — Missing `exp` Treated as Infinite

An access token profile mandated `exp`, yet the validator checked expiration only if the claim existed. Tokens omitting `exp` were accepted.

**Lesson:** validate required claims per profile; reject missing `exp` when required by contract.

## 16. Checklist for Preventing JWT Timing Flaws

### NumericDate and Units

- [ ] Issuers emit `exp`, `nbf`, and `iat` in Unix seconds.
- [ ] Verifiers compare using the same unit of seconds.
- [ ] Milliseconds-to-seconds conversion occurs exactly once at the boundary.
- [ ] Local time or timezone offsets are never used when comparing NumericDate.
- [ ] Values are verified as finite JSON numbers within supported ranges.
- [ ] Strings, `null`, and booleans are never coerced to NumericDate.
- [ ] Reasonable maximum lifetime is capped for access tokens.

### Claim Semantics

- [ ] Reject tokens at or after `exp` per profile rules.
- [ ] Reject tokens before `nbf` per profile rules.
- [ ] Enforce mandatory `exp` when required by the access token profile.
- [ ] Never treat `iat` as a substitute for `exp`.
- [ ] Check future `iat` or maximum age if required by profile.
- [ ] Reject incoherent temporal relations such as `nbf >= exp` when disallowed by profile.

### Clocks and Leeway

- [ ] Hosts synchronize clocks via a trusted time source.
- [ ] Clock offsets across issuer, gateway, and resource servers are monitored.
- [ ] Leeway is small, bounded, and uniformly configured.
- [ ] Leeway is never used to mask seconds/milliseconds bugs or large clock drift.
- [ ] Behavior is tested under fast, slow, forward-jumping, and backward-jumping clocks.

### Infrastructure and Testing

- [ ] Gateways and all resource servers enforce time validation.
- [ ] Caches never extend acceptance past policy limits.
- [ ] Expiration errors are never swallowed to continue processing.
- [ ] Tests cover instants before, equal to, and after `exp`/`nbf`.
- [ ] Tests cover seconds/milliseconds mismatches in both directions.
- [ ] Tests cover missing claims, wrong types, overflow, fractional values, and future `iat`.
- [ ] The same test corpus runs across all services and runtimes.

## 17. Time Validation Test Matrix

| Input / Scenario | Condition | Expected outcome |
| --- | --- | --- |
| `exp` in the future | `now < exp` | Accept if other checks pass |
| `now` equal to `exp` | `now = exp`, `leeway = 0` | Reject |
| `exp` in the past | `now > exp` | Reject |
| `exp` within leeway | `exp <= now < exp + leeway` | May accept per published leeway policy |
| `nbf` in the future outside leeway | `now + leeway < nbf` | Reject |
| `now` equal to `nbf` | `now = nbf` | Accept per `nbf` semantics |
| `exp` sent in milliseconds | Verifier expects NumericDate seconds | Reject via maximum lifetime/range or contract validation |
| `exp` in seconds, parser reads milliseconds | Unit mismatch | Test must catch this; proper verifier uses seconds |
| `exp` is a string | Wrong type | Reject |
| `exp` is `null` | Wrong type | Reject |
| `exp` is `Infinity`/`NaN` | Invalid JSON | Reject |
| `exp` outside supported numeric range | Overflow/range | Reject |
| `iat` in the future beyond leeway | Future-`iat` policy | Reject |
| `iat` too old | Configured maximum age | Reject per policy |
| Missing `exp` in mandatory profile | Required claim missing | Reject |
| `nbf >= exp` | No valid interval | Reject per profile |
| Gateway and service have different leeways | Same token | Tests catch configuration inconsistency |
| Cache remains active after `exp` | Cache TTL exceeds remaining lifetime | Test must fail |

## 18. Self-Check

| Question | Answer |
| --- | --- |
| Does JWT NumericDate use seconds or milliseconds? | **Seconds** since the Unix epoch. |
| At the exact instant `exp`, is a token still valid? | **No** without leeway; current time must be strictly before `exp`. |
| At the exact instant `nbf`, is a token permitted to be used? | **Yes**, current time has reached `nbf`. |
| Does `iat` replace `exp`? | **No.** `iat` records issuance time and does not set an expiration time. |
| Does general JWT always mandate `exp`? | **No.** However, access token profiles may mandate it, such as RFC 9068. |
| What happens if an issuer puts milliseconds into `exp` while the verifier reads seconds? | The token may appear to expire far in the future. |
| What happens if an issuer emits seconds while the verifier reads milliseconds? | The token may appear expired around the year 1970. |
| Can large leeway fix unit errors? | **No.** Fix the time conversions and clocks. |
| What risk does a slow verifier clock introduce? | It can keep accepting tokens past `exp` longer than intended. |
| Should a missing `exp` be treated as never expiring? | **No** when the profile requires `exp`; tokens missing the claim must be rejected. |

## 19. Key Takeaways

- `exp` is the expiration time; at or after `exp`, the token is no longer accepted under timing rules.
- `nbf` is the start time; at `nbf` the token becomes acceptable.
- `iat` records issuance time and does not replace `exp`; future-`iat` or maximum-age checks are profile policies.
- NumericDate uses Unix seconds, not milliseconds, and is independent of local timezones.
- Treating milliseconds as seconds can keep tokens alive abnormally long; the reverse causes immediate rejection.
- Never skip `exp`/`nbf`, and never fail-open when time parsing or validation fails.
- Clock skew should be monitored; leeway should be small and bounded.
- Data types, precision, overflow, missing claims, and temporal relationships must be schema-validated.
- Gateways, resource servers, and caches must enforce the exact same timing policy.

### Standards and References

- [RFC 7519 – JSON Web Token (JWT), Section 2: NumericDate](https://www.rfc-editor.org/rfc/rfc7519#section-2)
- [RFC 7519 – JWT Registered Claim Names, Section 4.1.4–4.1.6](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4)
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 8259 – The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)
- [RFC 5905 – Network Time Protocol Version 4](https://www.rfc-editor.org/rfc/rfc5905)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [OWASP API Security Top 10](https://owasp.org/API-Security/)
