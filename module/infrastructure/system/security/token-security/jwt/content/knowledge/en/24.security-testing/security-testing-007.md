# exp, nbf, and iat at Time Boundaries and Under Clock Skew

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Security Testing  
> **Scope:** Testing JWT temporal claims and behavior when issuer/verifier clocks diverge; focused on NumericDate semantics, boundary conditions, clock skew, and distributed system testing, independent of Java, Spring, or any specific framework.

Temporal claims govern when a JWT can be accepted. A small bug in a boundary comparison can allow expired tokens to remain usable, accept tokens before they become valid, or reject freshly issued tokens due to clock drift.

Three claims must be distinguished:

- **exp (Expiration Time):** the time at or after which the token must no longer be accepted.
- **nbf (Not Before):** the earliest time at which the token may be accepted.
- **iat (Issued At):** the time the token was issued; can be used to evaluate token age and detect implausible timestamps.

Per RFC 7519, these values use **NumericDate**: the number of seconds since the Unix epoch at 1970-01-01T00:00:00Z, ignoring leap seconds. They are not ISO 8601 date-time strings and do not default to milliseconds.

Proper testing must cover immediately before, exactly at, and immediately after each milestone, while also simulating verifiers running ahead of or behind the issuer. Do not test only an obviously expired token or a token valid for many hours.

## 1. Exact Semantics of exp, nbf, and iat

### 1.1. exp — Expiration Time

RFC 7519 specifies that the current time must be **before** the exp value. Thus, without leeway:

\[
accept_{exp} \iff now < exp
\]

Consequences:

- When now is less than exp, the exp check passes.
- When now equals exp, the token has reached its expiration time and must be rejected.
- When now is greater than exp, the token must be rejected.

The comparison must be strict. Mistakenly using now <= exp accepts tokens right at the exact exp instant.

### 1.2. nbf — Not Before Time

RFC 7519 specifies that the current time must be **equal to or after** the nbf value. Without leeway:

\[
accept_{nbf} \iff now \ge nbf
\]

Consequences:

- When now is less than nbf, the token is not yet valid and must be rejected.
- When now equals nbf, the token may be accepted.
- When now is greater than nbf, the nbf check passes.

The comparison differs from exp: at exact nbf it is allowed; at exact exp it is disallowed.

### 1.3. iat — Issued At Time

iat identifies when the JWT was issued. RFC 7519 does not define iat as an automatic expiration check like exp, nor does it mandate a universal maximum age threshold for all JWTs.

Applications may use iat to:

- Reject tokens whose issuance timestamp is in the future beyond clock tolerance.
- Enforce a maximum token age per profile.
- Investigate tokens issued before or after an event.
- Assess whether a token is too old under current policy.

Therefore, distinguish:

1. **Syntax/claim validation:** iat is present and has a valid NumericDate type.
2. **Future-time policy:** iat does not exceed allowed clock skew.
3. **Maximum-age policy:** token is not older than the profile-defined limit.

Do not assume every JWT shares the same maximum age. Access tokens, ID tokens, business tokens, and long-lived tokens have different lifecycles.

### 1.4. Boundary Semantics Table

| Claim | Condition Without Leeway | Immediately Before | Exactly At | Immediately After |
|---|---|---|---|---|
| exp = T | now < T | Accept exp | Reject | Reject |
| nbf = T | now >= T | Reject | Accept nbf | Accept |
| iat = T | No default expiration comparison | Depends on future/max-age policy | Depends on policy | Depends on policy |

Because exp and nbf have opposite equality semantics, separate boundary tests are required rather than sharing a generic time helper without verifying comparison direction.

## 2. NumericDate and Time Unit Errors

### 2.1. NumericDate Is Measured in Seconds

NumericDate is the number of seconds since the UTC Unix epoch. Example integer timestamps:

~~~json
{
  "iat": 1794800000,
  "nbf": 1794800000,
  "exp": 1794803600
}
~~~

This payload illustrates a token becoming valid at iat/nbf and expiring one hour later. Values are illustrative only, not current time or a real token.

Never write milliseconds as NumericDate when issuing JWTs. Milliseconds misinterpreted as seconds push timestamps thousands of years into the future; seconds misinterpreted as milliseconds cause tokens to appear long expired.

### 2.2. Seconds vs. Milliseconds

| Data | Example | Interpretation |
|---|---:|---|
| Unix seconds | 1794800000 | Valid NumericDate unit |
| Unix milliseconds | 1794800000000 | Wrong unit for NumericDate |
| ISO 8601 string | "2026-11-16T12:00:00Z" | Not a NumericDate |
| Numeric string | "1794800000" | Wrong type if profile requires JSON number |

Some runtimes represent time in milliseconds while JWT uses seconds. Conversion layers must be explicitly tested at the boundary between time APIs and serializers.

### 2.3. Data Type Checks

If the profile requires NumericDate, verify:

- Value is a JSON number, not a string.
- Value is finite and within the time range supported by the system.
- Reject null, boolean, array, or object.
- Reject oversized numbers causing overflow or wraparound.
- Never silently coerce types by parsing strings.
- Define clear semantics for fractional values if the system supports fractional NumericDates.

RFC 7519 defines NumericDate as a JSON number and does not restrict it to integers. If an implementation supports only integer seconds, document that limitation in the profile and enforce it consistently across issuer and verifier.

### 2.4. Precision and Rounding

If timestamps have fractional parts, do not round prematurely before comparing. For example, if exp is T + 0.5 seconds:

- At T, the token is still before exp.
- At T + 0.5 seconds, the token has reached exp and must be rejected if there is no leeway.

If a parser truncates all values to integers by dropping fractional parts, actual boundaries shift. Specify supported precision and test fractional boundary behavior.

### 2.5. Duplicate Claims and Parser Consistency

A JWT payload containing two claims with the same name such as exp or nbf may be handled differently by different parsers. RFC 7519 requires parsers either to reject JWTs with duplicate claim names or to use the last occurring member per the standard's rules.

To avoid parser differentials between gateway and resource server:

- Choose clear, uniform semantics.
- Prefer rejecting duplicate sensitive claims if permitted by the profile.
- Ensure the parsing and validation layers operate on the same claim representation.
- Include tests with repeated exp/nbf/iat and reversed member order.

## 3. Leeway and Clock Skew

### 3.1. Why Do Clocks Drift?

Issuer and verifier may run on different hosts, containers, regions, or providers. Clocks can diverge due to:

- Unsynchronized NTP or lost connectivity to time sources.
- Newly booted VMs/containers whose clocks have not stabilized.
- NTP steps/slews or manual clock adjustments.
- Misconfigured timezones in display/conversion layers.
- Host suspend/resume events.
- Hardware clock or hypervisor issues.
- One component misusing a monotonic clock instead of a wall clock.

JWT timestamps represent absolute UTC/Unix instants. User timezones must never participate in the comparison.

### 3.2. What Is Leeway?

RFC 7519 allows a verifier a small leeway window to account for clock skew. Leeway should generally not exceed a few minutes; in well-synchronized systems, choose a small margin based on measured drift.

With leeway L:

\[
accept_{exp} \iff now < exp + L
\]

\[
accept_{nbf} \iff now + L \ge nbf
\]

Leeway widens the acceptance window on both ends:

- exp: tokens may remain accepted up to L after exp.
- nbf: tokens may be accepted up to L early before nbf.

Therefore, leeway is not merely a convenience to prevent user errors—it expands the window during which a token is accepted. Document it as a security decision.

### 3.3. Leeway Examples

Suppose exp = 1000 and L = 30 seconds:

| now | exp Result | Reason |
|---:|---|---|
| 999 | Accept | Before exp |
| 1000 | Accept | Within leeway |
| 1029.999 | Accept | Less than exp + L |
| 1030 | Reject | Reached exp + L |
| 1031 | Reject | Exceeded exp + L |

Suppose nbf = 1000 and L = 30 seconds:

| now | nbf Result | Reason |
|---:|---|---|
| 969.999 | Reject | Before nbf - L |
| 970 | Accept | Exact leeway boundary |
| 999 | Accept | Within leeway before nbf |
| 1000 | Accept | Exact nbf |
| 1001 | Accept | After nbf |

Examples use a single L for illustration. Systems may define different tolerances per claim/profile, provided they are documented and tested.

### 3.4. Do Not Stack Leeway Multiple Times

A common misconfiguration occurs when every layer adds its own tolerance:

- JWT library applies 60 seconds leeway.
- API gateway adds 60 seconds.
- Resource server adds 60 seconds.
- Cache status keeps tokens active for an extra 60 seconds.

The cumulative acceptance window can far exceed intent. Establish a single total budget and know which layer applies which tolerance. Never add leeway again if the library already applies it.

### 3.5. Distinguishing Clock Skew from Network Latency

Leeway primarily compensates for clock offset. Transit time over the network does not alter exp; the verifier checks the time upon receiving the request.

If a token's exp is imminent, a request sent before exp that arrives after exp may be rejected. This is normal behavior for verification at receipt time. Do not inflate leeway solely to mask network latency; instead review token lifetime, timeouts, retries, and operation semantics.

## 4. How Fast/Slow Clocks Affect Each Claim

Let:

- T be true reference time.
- Issuer clock = T + I.
- Verifier clock = T + V.
- Relative clock offset between verifier and issuer is V - I.

If the verifier runs ahead of the issuer, V - I is positive. If the verifier runs behind the issuer, V - I is negative.

### 4.1. Verifier Running Ahead of Issuer

The verifier believes it is later than the issuer does:

- exp: tokens may be rejected earlier than the issuer intended.
- nbf: tokens may be accepted earlier than the issuer intended.
- iat: freshly issued tokens generally do not trigger future-iat rejections from this offset, since the verifier sees a later time than the issuer stamped. Conversely, a slower verifier may see iat in the future.

### 4.2. Verifier Running Behind Issuer

The verifier believes it is earlier than the issuer does:

- exp: tokens may remain accepted past actual exp.
- nbf: tokens may be rejected late, delaying acceptance.
- iat: freshly issued tokens may appear to have a future iat.

Leeway reduces false rejections yet also extends post-exp acceptance and pre-nbf acceptance. Consequently, test both directions of skew.

### 4.3. Skew Direction Matrix

| Verifier Clock vs. Issuer | exp | nbf | iat Future Check |
|---|---|---|---|
| Faster | May expire early | May become valid early | Rarely causes false future rejection |
| Slower | May stay accepted too long | May become valid late | May appear to be in the future |
| Synchronized | Per exact boundaries | Per exact boundaries | Per iat policy |

This describes the relative offset between two clocks. Both issuer and verifier may also drift together relative to true UTC; measure each side's offset against a reliable time source.

## 5. Policies for Validating iat

### 5.1. Do Not Treat iat as a Second exp

iat does not automatically expire tokens. To limit token age, define an explicit policy, for example:

\[
now - iat \le maxAge + tolerance
\]

And handle future iat timestamps:

\[
iat \le now + futureTolerance
\]

Both conditions are application policies, not universal default checks like exp/nbf for every JWT.

### 5.2. Future iat

A token with a future iat may indicate:

- The issuer clock runs ahead of the verifier.
- The token was issued by another issuer with an unsynchronized clock.
- A seconds/milliseconds timestamp unit bug.
- A forged token or invalid test data.
- Incorrect type/precision handling of iat.

The verifier may permit a small future tolerance, which must be documented. If iat exceeds the threshold, reject or route through profile error handling.

### 5.3. Maximum Token Age

If the profile requires tokens not to be too old:

- Define max age per token type.
- Compute from the verified iat; never use unverified token iat for privilege decisions.
- Define clock-skew tolerance.
- Verify iat is not excessively in the future.
- Verify the relationship between iat and exp.

For instance, an access token with a future exp yet an overly old iat may still be rejected if the profile enforces a max age. This is an additional policy bounding effective token lifetime.

### 5.4. Relationships Among iat, nbf, and exp

Common relationships to verify:

- iat is not in the future beyond tolerance.
- exp must follow iat for profiles with positive token lifetimes.
- nbf must not follow exp if that yields an empty or meaningless validity window.
- Lifetime exp - iat does not exceed profile limits.
- If nbf is present, validity interval exp - nbf satisfies policy.

Not every profile requires nbf. Do not mandate claims absent from the contract, yet when a claim is present, verify its type and semantics.

## 6. Time Boundaries to Test

### 6.1. Boundary Matrix for exp

With exp = T, zero leeway:

| Test Time | Expected Outcome |
|---|---|
| T - 1 second | Accept exp |
| T - 1 precision unit | Accept exp |
| T | Reject |
| T + 1 precision unit | Reject |
| T + 1 second | Reject |

With leeway L, replace the expiration boundary with T + L and test immediately before, exactly at, and immediately after that boundary.

### 6.2. Boundary Matrix for nbf

With nbf = T, zero leeway:

| Test Time | Expected Outcome |
|---|---|
| T - 1 second | Reject |
| T - 1 precision unit | Reject |
| T | Accept nbf |
| T + 1 precision unit | Accept |
| T + 1 second | Accept |

With leeway L, the acceptance boundary starts at T - L. Test immediately before, exactly at, and immediately after that instant.

### 6.3. Boundary Matrix for iat

iat has no universal accept/reject boundary without a policy. Test each chosen policy:

| Policy | Just Below Boundary | Exactly At Boundary | Just Above Boundary |
|---|---|---|---|
| Future tolerance F: iat <= now + F | Pass | Pass | Exceeds F -> reject |
| Max age A: now - iat <= A | Within age -> pass | Passes at A | Exceeds A -> reject |

Define equality semantics for each policy and enforce them consistently across verifiers.

### 6.4. Testing Claim Combinations

Do not test each claim solely in isolation. Test:

- Valid exp yet future nbf.
- Valid nbf yet past exp.
- Future iat while exp/nbf are valid.
- exp before iat.
- nbf equal to exp.
- Lifetime exceeding maximum lifetime.
- Missing or wrongly typed exp/nbf per contract.
- Clock skew causing one claim to pass while another fails.

A token is accepted only when all required temporal conditions of the profile hold.

## 7. Time Synchronization and Clock Sources

### 7.1. Use UTC/Unix Time for JWTs

JWT NumericDates carry no timezone. Systems must:

- Convert instants to Unix epoch seconds.
- Never use the host's or user's local timezone.
- Never apply daylight saving time in comparisons.
- Normalize seconds/milliseconds at boundaries.
- Use identical precision rules across issuer and verifier.

Misconfigured timezones can shift apparent time by hours even when NTP keeps epoch time accurate. Distinguish display timezone bugs from real clock drift.

### 7.2. Wall Clock vs. Monotonic Clock

JWT claims are absolute timestamps, so comparisons against exp/nbf/iat require a wall clock anchored to the Unix epoch.

Monotonic clocks suit measuring durations, timeouts, and elapsed intervals because they do not step backward/forward like wall clocks. Never compare NumericDates directly against a monotonic clock without a properly designed mapping.

A system may read the wall clock once at request start and use a monotonic clock for internal timeouts. Never mix the two clock types without understanding their semantics.

### 7.3. NTP and Offset Monitoring

Operations should:

- Use trusted time sources and uniform synchronization configuration.
- Monitor offset, jitter, synchronization state, and last sync timestamp.
- Alert when offset exceeds budget.
- Detect clock jumps or unexpected backward time steps.
- Ensure containers/VMs obtain time properly from hosts/infrastructure.
- Verify time sync across all regions, nodes, and DR environments.

Do not treat a running NTP daemon as proof the clock is synchronized. Observe actual synchronization state and measured offsets.

### 7.4. Clock Jumps While a Service Is Running

Clocks may step or adjust while a process is active. Test:

- Wall clock jumping forward past exp.
- Wall clock jumping backward making old tokens appear valid again.
- Clock resynchronizing after an NTP outage.
- One node having a different offset from sibling nodes.

After a clock jump, the verifier must not preserve active caches past policy bounds. For high-risk systems, require resynchronization or fail closed when clock health degrades.

## 8. Distributed Testing and Multiple Verifiers

### 8.1. Each Verifier May Have a Different Clock

In a multi-API architecture, each node can have its own offset. The exact same token might:

- Be accepted by node A.
- Be rejected by node B.
- Remain accepted longer by node C due to a slow clock or larger leeway.

This causes intermittent load-balancer-dependent failures and inconsistent security windows.

### 8.2. Clock Offset Test Matrix

Treat the issuer clock as the reference. Run the same token through verifiers with offsets:

| Verifier Offset | Meaning |
|---:|---|
| -120 seconds | 2 minutes behind issuer |
| -30 seconds | 30 seconds behind issuer |
| 0 seconds | Synchronized |
| +30 seconds | 30 seconds ahead of issuer |
| +120 seconds | 2 minutes ahead of issuer |

These values illustrate a sample test matrix. Choose offsets based on real time-sync SLOs and approved leeway.

### 8.3. Consistency Between Gateway and Resource Server

If both gateway and backend validate JWTs:

- Both must interpret exp/nbf/iat identically.
- Leeway must be governed by contract, never configured ad hoc per service.
- Avoid letting the gateway accept tokens the backend rejects or vice versa outside design.
- If the gateway caches verification results, cache TTL must not exceed exp + leeway.
- The backend must still verify tokens/claims at its trust boundary; never blindly trust verification headers supplied by clients.

### 8.4. Caching and Expiration

If a verifier caches active token validation results:

- Cache TTL must not extend beyond when the token is rejected under exp + leeway.
- When a token nears expiration, cache TTL must be capped by remaining lifetime.
- Cached active status must never revive a revoked token.
- When clock offset changes, caches populated under the old clock should be re-evaluated.

Do not test only the JWT validation function; also test the cache layer and request routing.

## 9. Designing Deterministic Tests

### 9.1. Inject a Clock Instead of Waiting for Real Time

Time tests should inject a controllable clock:

~~~text
clock = FixedClock(epochSeconds = T)
result = validator.validate(token, clock)
assert result == expected
~~~

The validator accepts a clock abstraction or swappable time source in tests. Never use sleep to wait for exp because tests become slow, flaky, and scheduler-dependent.

### 9.2. Test with Explicit Precision

Choose precision matching the implementation:

- Integer seconds if only integer NumericDate is supported.
- Milliseconds or fractional seconds if the parser preserves that precision.
- Verify serializer/parser round-trips do not inadvertently drop fractional parts.

When testing "immediately before" and "immediately after", use an epsilon smaller than or equal to the supported precision unit. If the implementation supports only integer seconds, use T-1 and T+1 rather than fractional values it cannot represent.

### 9.3. Test Both Issuer and Verifier

Issuer tests:

- exp is emitted in seconds, not milliseconds.
- iat/nbf/exp share a consistent clock source or explicit policy.
- Lifetime does not exceed profile limits.
- Tokens are never issued with empty validity windows.

Verifier tests:

- Exact boundary comparisons.
- Leeway applied at most once.
- Future iat and max age enforced per policy.
- Data types and precision validated.
- Clock health and skew observed.

### 9.4. Keep Tests Independent of Real Host Time

Never let test outcomes depend on the OS clock at runtime. Use fixed clocks for unit tests and an integration test harness capable of adjusting test component clocks. Never alter production or shared-host system clocks just to run tests.

## 10. Temporal Security Test Matrix

| ID | Scenario | Expected Outcome |
|---|---|---|
| T01 | now = exp - 1 second, no leeway | Accept exp |
| T02 | now = exp | Reject |
| T03 | now = exp + 1 second | Reject |
| T04 | now = nbf - 1 second, no leeway | Reject |
| T05 | now = nbf | Accept nbf |
| T06 | now = nbf + 1 second | Accept nbf |
| T07 | exp with leeway, now immediately before exp + L | Accept |
| T08 | exp with leeway, now exactly exp + L | Reject |
| T09 | nbf with leeway, now immediately before nbf - L | Reject |
| T10 | nbf with leeway, now exactly nbf - L | Accept |
| T11 | Future iat within future tolerance | Handle per defined policy |
| T12 | iat exceeding future tolerance | Reject per policy |
| T13 | Token exceeding maximum age | Reject per profile |
| T14 | exp/nbf/iat as strings instead of JSON numbers | Reject if profile requires NumericDate |
| T15 | NumericDate in milliseconds | Reject or flag unit error per validation policy |
| T16 | Oversized NumericDate causing overflow | Controlled rejection |
| T17 | Fractional NumericDate | Compare using supported precision |
| T18 | Duplicate exp/nbf/iat | Handle per defined parser semantics, no parser differential |
| T19 | exp before iat | Reject per profile |
| T20 | nbf equal to exp | Reject if profile requires positive validity window |
| T21 | nbf after exp | Reject |
| T22 | Verifier slower than issuer | Outcome matches leeway/skew policy |
| T23 | Verifier faster than issuer | Outcome matches leeway/skew policy |
| T24 | Clock jumps backward while service runs | Does not make old tokens valid outside policy |
| T25 | Clock jumps forward past exp | Token properly rejected |
| T26 | Two verifiers with different offsets | Discrepancy detected; policy harmonized |
| T27 | Gateway caches active past exp + leeway | Cache capped and never accepts expired tokens |
| T28 | Leeway configured at two layers | Total tolerance stays within budget |
| T29 | Time source loses sync | Health alert/failure policy enforced |
| T30 | Temporally valid token with wrong audience | Still rejected |

## 11. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using now <= exp | Accepts exactly at expiration instant | Use now < exp when no leeway applies |
| Using now > nbf | Rejects exactly at nbf | Accept when now >= nbf |
| Confusing seconds and milliseconds | Tokens expire too early or too late | Standardize NumericDate in seconds |
| Auto-parsing timestamp strings | Verifiers may interpret formats differently | Require JSON numbers per profile |
| Rounding timestamps before comparing | Shifts effective boundaries | Preserve supported precision |
| Excessively large leeway | Widens replay window | Choose small leeway based on measurements |
| Stacking leeway across multiple layers | Cumulative tolerance exceeds intent | Manage one overall budget |
| Using iat like exp without policy | Rejects valid tokens or passes old ones | Define explicit future tolerance/max age |
| Testing only long-expired tokens | Misses equality boundary bugs | Test immediately before, at, and after milestones |
| Using sleep in tests | Flaky and slow | Inject a fixed clock |
| Using local timezones | Time shifts by environment | Use Unix time/UTC |
| Ignoring per-node clock offsets | Divergent verifier outcomes | Monitor and test distributed skew |
| Caching active status past expiration | Expired tokens remain accepted | Cap cache TTL by exp + leeway |
| Trusting unverified iat/exp | Attacker-controlled data affects decisions | Verify signature/profile before trusting claims |

## 12. Investigation Procedure When Time Errors Occur

When a token is accepted past expiration or rejected unexpectedly:

1. Record request ID, issuer, token profile, and handling verifier/node.
2. Never log raw JWTs; use token IDs or safely designed fingerprints.
3. Record wall-clock times at issuer, gateway, and verifier.
4. Collect offset/NTP health, leeway, and actual time-policy configurations.
5. Check timestamp units and precision during issuance/parsing.
6. Inspect active caches, JWKS/status caches, and TTLs.
7. Reproduce with a fixed clock using the exact NumericDates.
8. Compare outcomes at exp, nbf, and leeway boundaries.
9. Determine the scope of affected nodes/regions.
10. Fix the policy or clock synchronization, then run the regression matrix.

If expired tokens were accepted, evaluate requests processed during that window. If valid tokens were rejected due to clock skew, assess availability impact and retries that could cause duplicate operations.

## 13. Checklist for Testing exp, nbf, and iat

**Semantics and Data**

- [ ] exp enforces now < exp when no leeway applies.
- [ ] nbf enforces now >= nbf when no leeway applies.
- [ ] iat is handled under its own policy, never confused with exp.
- [ ] NumericDate uses seconds since UTC Unix epoch.
- [ ] JSON number type, precision, range, and duplicate claims are tested.
- [ ] iat/nbf/exp relationships and max lifetime are verified per profile.

**Clock Skew and Leeway**

- [ ] Actual offset measurements exist for issuer/verifier.
- [ ] Leeway is small, justified, and governed by a total budget.
- [ ] exp + L and nbf - L boundaries are tested for exact equality.
- [ ] Future iat tolerance is defined separately.
- [ ] Faster/slower clocks in both directions are tested.
- [ ] Desynchronized time sources or clock jumps have alerts/failure policies.

**Distributed Systems**

- [ ] Gateway, APIs, and workers enforce consistent time policies.
- [ ] Active caches never outlive exp + leeway.
- [ ] Every region/node is monitored for clock offset.
- [ ] No unintended stacked leeway across layers.
- [ ] Local timezones never enter NumericDate comparisons.

**Test Quality**

- [ ] Fixed/injected clocks are used, never sleep.
- [ ] Tests cover immediately before, exactly at, and immediately after each boundary.
- [ ] Fractional precision is tested if supported by the implementation.
- [ ] Seconds/milliseconds, overflow, and malformed claim cases are tested.
- [ ] Regression tests exist for every discovered bug.

**Key takeaway:** exp is an exclusive upper bound, nbf is an inclusive lower bound, and iat becomes a rejection condition only when a profile defines future-time or maximum-age policies. NumericDate uses UTC seconds. Leeway reduces false rejections from clock skew yet expands the token acceptance window; measure clock offsets, bound tolerances, and test immediately before, at, and after boundaries across every verifier.

## References

- [RFC 7519 — JSON Web Token (JWT), Section 2 and Section 4.1](https://www.rfc-editor.org/rfc/rfc7519): NumericDate and semantics of exp, nbf, and iat.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification practices and profile-based validation.
- [RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token profile and temporal claims.
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): textual timestamp format to contrast with NumericDate.
- [RFC 5905 — Network Time Protocol Version 4](https://www.rfc-editor.org/rfc/rfc5905): time synchronization via NTP.
- [RFC 8915 — Network Time Security for the Network Time Protocol](https://www.rfc-editor.org/rfc/rfc8915): cryptographic authentication for NTP exchanges.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): recording and correlating events for investigations.
