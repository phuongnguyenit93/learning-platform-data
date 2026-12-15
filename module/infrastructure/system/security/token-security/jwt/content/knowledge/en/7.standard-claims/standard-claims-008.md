# UTC Clocks, Clock Skew, and Leeway When Verifying JWTs

## 1. Why Does JWT Verification Depend on Clocks?

JWTs frequently carry time-based claims such as `iat` (issued-at time), `nbf` (not-before time), and `exp` (expiration time). The recipient compares these timestamps against the current time to decide whether a token is active, fresh, or expired.

These checks are reliable only when **the clocks of the issuer and the verifiers are sufficiently close to each other**. If clocks drift apart, a valid token can be rejected prematurely; conversely, an expired token can continue to be accepted.

For example, an authorization server issues a token with `exp` at 12:00 UTC. If an API's clock runs 90 seconds fast, the API may think 12:00 has arrived 90 seconds early. If the clock runs 90 seconds slow, the API may continue accepting the token after its actual expiration time.

Accordingly, time handling is part of JWT security policy. It encompasses a unified time definition, clock synchronization, skew validation, leeway selection, and operational monitoring.

## 2. UTC, Unix Time, and Timezones

### UTC Is the Common Reference

UTC (Coordinated Universal Time) is the time standard used to represent the same instant across all systems. Servers can reside in different countries and timezones while still comparing the same UTC instant.

JWTs should not depend on the local time of the issuing or verifying machine. For standard time claims, JWT uses **NumericDate**, which is the number of seconds since the Unix Epoch `1970-01-01T00:00:00Z` under the UTC/POSIX convention, ignoring leap seconds.

For example, the same instant can be formatted as:

```text
2023-11-14T22:13:20Z       (UTC)
2023-11-15T05:13:20+07:00  (UTC+07:00)
```

These two representations express the exact same instant and must produce the identical NumericDate. The `+07:00` offset is timezone display metadata, not something to add to the timestamp after converting to Unix time.

### Different Timezones Do Not Mean Skewed Clocks

A timezone is merely a rule for displaying local time relative to UTC. Two machines in different timezones can still be accurately synchronized to the exact same UTC instant.

Conversely, two machines displaying the same local time can still have incorrect clocks if they are unsynchronized. Daylight saving time (*daylight saving time*) transitions should also not affect NumericDate comparisons because comparisons use Unix time, not local time strings.

When minting or verifying JWTs:

- Read absolute time from a synchronized system clock.
- Use Unix time in seconds for NumericDate.
- Never parse `exp`, `nbf`, or `iat` as a local time string without a timezone.
- Never manually add or subtract timezone offsets on a NumericDate.

## 3. Wall Clock vs. Monotonic Clock

Operating systems typically provide two clock concepts with distinct purposes.

| Clock type | Characteristics | How it is used in JWTs |
| --- | --- | --- |
| Wall clock / system clock | Represents absolute calendar date-time, convertible to UTC or Unix time; may be adjusted during synchronization | Used to compare `iat`, `nbf`, and `exp` against the current time |
| Monotonic clock | Measures elapsed time; not designed to represent calendar date-time or Unix Epoch | Used for timeouts and measuring durations within a process; never compare directly with NumericDate |

For example, `exp = 1700003600` is a Unix timestamp. A monotonic reading such as "73.2 seconds elapsed since process startup" cannot be compared directly to `1700003600`.

A monotonic clock is useful for measuring a wait duration after an event because it does not jump backward or forward like a wall clock. However, monotonic values generally lack shared meaning across hosts or across restarts. Thus, it does not replace a UTC wall clock when checking absolute time claims in JWTs.

## 4. Clock Offset, Clock Drift, and Clock Skew

These terms are often used loosely, yet distinguishing them helps when diagnosing incidents.

- **Clock offset:** the difference between a machine's time and a reference time at a given instant.
- **Clock drift:** the rate at which a clock runs fast or slow relative to the reference; error can grow over time if uncorrected.
- **Clock skew:** the time difference between two clocks, such as the issuer's clock and the resource server's clock.

Convention in this article:

\[
\Delta = T_{local} - T_{reference}
\]

- If `Δ > 0`, the local clock is ahead of the reference.
- If `Δ < 0`, the local clock is behind the reference.
- If `Δ = 0`, the two clocks match at that measurement instant.

For instance, an API's clock reads `12:00:45 UTC` while the reference time is `12:00:00 UTC`. The API is 45 seconds fast (`Δ = +45s`).

Offset can change over time due to hardware oscillator drift, virtual machine environments, network or time-source failures, or configuration changes. A single successful clock check does not guarantee a host stays synchronized; continuous monitoring is required.

## 5. How Does Clock Skew Affect Each Claim?

Skew can occur at the issuer, at a resource server, or across multiple resource servers. The table below assumes true time is the reference and examines each case independently.

| Situation | Typical effect | Risk |
| --- | --- | --- |
| Issuer clock runs fast | `iat`, `nbf`, and `exp` are written further in the future than reference time | `nbf` may cause tokens to be rejected longer; `exp` may allow tokens to be accepted longer than intended |
| Issuer clock runs slow | Timestamps are written earlier than reference time | `nbf` may become active early; `exp` may expire tokens early; `iat` may make tokens look older |
| Verifier clock runs fast | `now` is greater than true time | `nbf` passes early; `exp` may expire tokens early; age from `iat` appears larger than actual |
| Verifier clock runs slow | `now` is smaller than true time | `nbf` may not yet be reached; `exp` may be accepted late; age from `iat` appears smaller than actual |
| Verifiers skewed relative to each other | The same token yields different outcomes across APIs/nodes | Requests succeed on one node yet fail on another |

Example: both the issuer and verifier are 30 seconds fast relative to UTC by the exact same amount over the token's lifetime. Their relative skew is near zero, so time checks may appear consistent. However, if another component uses accurate time or skews in the opposite direction, results can diverge.

Accordingly, the operational goal is to synchronize all components to a trusted time source—not merely hoping two hosts happen to share the same offset.

## 6. Leeway: Tolerance When Validating JWT Timestamps

RFC 7519 allows a JWT processor to apply a small tolerance to handle clock skew. This is commonly called **leeway** or clock-skew tolerance; the RFC notes it should usually be no more than a few minutes.

Leeway is a verifier-side configuration. It is not recorded inside the JWT and does not alter `exp`, `nbf`, or `iat` generated by the issuer.

Let `L` be a non-negative leeway in seconds. Typical illustrative rules are:

**Not Before (`nbf`):**

\[
\text{now} + L \geq \text{nbf}
\]

**Expiration (`exp`):**

\[
\text{now} < \text{exp} + L
\]

**Future Issued At (`iat`), if policy checks future timestamps:**

\[
\text{iat} \leq \text{now} + L
\]

This illustrates a common symmetric tolerance policy. RFC 7519 permits small leeway for time checks, yet does not mandate that every library or profile apply the exact same formula to every claim. Verify the exact behavior of the library and profile in use.

### Leeway Widens Boundaries on Both Sides

With the same `L`:

- `nbf` can be accepted up to `L` seconds early according to the verifier's clock.
- `exp` can continue to be accepted up to `L` seconds late according to the verifier's clock.
- `iat` can be treated as valid even if up to `L` seconds ahead of `now` under future-timestamp checks.

Example with `nbf = 1700000060`, `exp = 1700003600`, `L = 30` seconds:

| Verifier time | `nbf` check | `exp` check |
| --- | --- | --- |
| `1700000030` | Passes right at the tolerance boundary | Not expired |
| `1700000060` | Passes, exact `nbf` | Not expired |
| `1700003599` | Passes | Not expired |
| `1700003600` | Passes | Accepted within leeway |
| `1700003629` | Passes | Accepted within leeway |
| `1700003630` | Passes | Rejected at the `exp + L` boundary |

Leeway helps prevent failures from minor skew while widening the token's acceptance window. If an asymmetric policy is needed—for instance, allowing tolerance on `exp` without accepting tokens before `nbf`—configure it separately if supported by the library or enforce the extra policy explicitly after verifying the token.

## 7. Why Should Leeway Not Be Too Large?

Suppose an access token has a 5-minute lifetime, yet the verifier configures a 5-minute leeway on `exp`. Under the formula above, the token can be accepted for up to 5 extra minutes after `exp`. The effective acceptance window thus becomes significantly longer than the lifetime intended by the issuer.

Excessive leeway can:

- Extend the usable window of a stolen token.
- Delay the effect of permission changes or expiration-based revocation.
- Create confusing discrepancies across systems if their leeway configurations differ.
- Mask persistent clock-synchronization failures instead of fixing the root cause.

Selection guidelines:

1. Synchronize clocks first; use leeway only to absorb minor residual skew.
2. Pick a small value grounded in actual measured offsets between hosts.
3. Use consistent configuration across verifiers sharing the same policy.
4. Weigh token sensitivity, token lifetime, and risk tolerance separately.
5. Measure and alert whenever offset exceeds the chosen leeway threshold.
6. Re-evaluate leeway when changing infrastructure, time sources, or geographic service distribution.

Do not treat "a few minutes" as a default value to turn on blindly. That is an upper guidance bound for a small tolerance; the actual value should be as low as practical while accommodating measured skew.

## 8. Time Synchronization in Distributed Systems

Servers need one or more stable reference time sources. The choice depends on required precision, network scale, deployment environment, and security requirements.

### NTP

**Network Time Protocol (NTP)** synchronizes clocks over a network and is the standard choice for servers, VMs, and service infrastructure. NTP estimates offset and delay between the client and time server, after which the OS or sync daemon adjusts the clock.

Operational practices:

- Use trustworthy, redundant NTP sources.
- Configure nodes in the same system uniformly.
- Monitor offset, jitter, reachability, and synchronization state.
- Do not merely check that the NTP process is running; verify the clock is actually synchronized and within offset bounds.
- Protect configuration and network paths to time sources.

### NTS and Time-Source Authentication

Standard NTP does not by itself guarantee that every time response comes from a legitimate source. An attacker able to spoof or tamper with time traffic can try to make a clock run fast or slow.

**Network Time Security (NTS)**, specified in [RFC 8915](https://www.rfc-editor.org/rfc/rfc8915), adds cryptographic protection to NTP exchanges. NTS authenticates and protects time messages within the protocol's scope; it does not guarantee that the time server itself is uncompromised or that the upstream source's time is always infallible.

### PTP

**Precision Time Protocol (PTP, IEEE 1588)** is used in environments requiring high precision, typically inside controlled internal networks with supporting hardware. PTP can achieve tighter precision than NTP in suitable environments, but demands corresponding design, equipment, and operations.

Not every JWT system needs PTP. For typical web/API applications, properly configured and monitored NTP suffices. The essential point is choosing a time source aligned with actual requirements and testing the skew your system may encounter.

## 9. Clock Adjustments: Step, Slew, and Time Jumps

When clock offset is detected, synchronization services adjust time in different ways:

- **Step:** changes the wall clock in a single jump to bring it close to the reference. This can produce a forward or backward jump.
- **Slew:** adjusts the clock's tick rate over a period to gradually eliminate offset without abrupt jumps.

Adjustments can affect JWT checks:

| Wall clock change | Potential impact |
| --- | --- |
| Jump forward | Tokens may be treated as expired early; `iat` may appear too old; `nbf` may pass early |
| Jump backward | Expired tokens may temporarily appear valid again; `nbf` may revert to not yet reached; age from `iat` may shrink abruptly |
| Slew | Time keeps advancing, though its rate differs slightly during adjustment |

Backward jumps deserve special attention because a token already rejected as expired can pass time comparison again if the wall clock moves back before `exp`. Applications should never assume the wall clock is strictly monotonic.

Operational practices:

- Synchronize time before bringing a node into service.
- Monitor large clock step events or abnormal time shifts.
- Alert when clocks step backward or jump past policy thresholds.
- Consider pausing verification or draining a node from load when its clock is untrustworthy, based on system risk level.
- Never substitute a monotonic clock for Unix time; reserve it for appropriate local duration measurements.

## 10. Leap Seconds and Leap Smear

NumericDate under RFC 7519 ignores leap seconds and follows the POSIX convention of 86,400 seconds per day. However, operating systems and infrastructure providers may handle leap-second instants differently.

Some providers use **leap smear**: rather than stepping the clock at the leap second, they spread the adjustment smoothly over a window so the clock advances gradually. During a smear window, displayed time may differ slightly from a non-smeared source.

If an issuer uses a smeared source while a verifier uses a non-smeared source, temporary clock skew can arise between them. Mitigations:

- Know the leap-second/smear policy of your time sources.
- Prefer using the same timing policy across tightly coordinated components.
- Measure actual skew and set a small, controlled leeway accordingly.
- Never manually add or subtract leap seconds on a NumericDate.

This is rarely a daily issue for ordinary APIs, yet it can matter in distributed systems with tight time-precision requirements.

## 11. Aligning Time Policy Across Multiple Verifiers

In architectures with multiple APIs or nodes running the same service, every verifier should enforce compatible time policies.

For example, a load balancer distributes requests across three nodes:

| Node | Offset vs. UTC | `exp` leeway | Behavior near expiration boundary |
| --- | ---: | ---: | --- |
| API-A | `+2s` | `30s` | UTC deadline roughly `exp + 28s` |
| API-B | `-25s` | `30s` | UTC deadline roughly `exp + 55s` |
| API-C | `+70s` | `30s` | UTC deadline roughly `exp - 40s`; offset exceeds leeway |

A request may succeed on API-B yet fail on API-C. When failures appear intermittently per node, inspect clock-synchronization status alongside tokens and signatures.

To reduce divergence:

- Use the same time-source configuration and leeway policy across nodes in the same role.
- Monitor offset per node, not just at the cluster level.
- Do not let a node with an unhealthy clock continue handling sensitive requests.
- Test tokens near time boundaries across all verifier types.
- Log current time, time claims, and rejection reasons at a diagnostic level without logging full JWTs or sensitive secrets.

## 12. Behavior When the Time Source Is Untrustworthy

If a host cannot synchronize its clock or does not know how far off its clock is, checks on `exp`, `nbf`, and `iat`-based max-age are no longer reliable.

Common scenarios:

- A newly booted node has not yet completed time sync.
- NTP sources have been unreachable for a prolonged period.
- Offset exceeds the allowed threshold.
- The system clock was manually altered.
- Time responses show signs of tampering or anomalies.

Policy should be defined upfront:

1. Mark nodes not ready until their clock reaches the required sync state.
2. If offset crosses thresholds, alert and consider draining the node from traffic.
3. For security-sensitive operations, never default to accepting tokens when reliable time cannot be determined.
4. Restore synchronization and verify stable offset before returning the node to service.
5. Maintain fallback time sources while ensuring fallback sources are also trusted.

Exact behavior depends on availability requirements and risk appetite. The key is detecting time-source failures and treating them as security-relevant operational conditions.

## 13. JWT Time Verification Workflow

A general workflow for a resource server:

1. Verify the JWT structure and cryptographic protection before trusting claims.
2. Read the current wall clock in Unix time from a synchronized system.
3. Verify synchronization state and ensure clock offset is within operational bounds.
4. Check `nbf` if present or required by the profile.
5. Check `exp` if present or required by the profile.
6. If max-age applies, validate `iat` and compute token age.
7. Apply small, consistent policy-defined leeway at each boundary.
8. Continue checking issuer, audience, token type, permissions, and revocation state.
9. Reject if any mandatory condition fails or current time is untrustworthy.

Illustrative pseudocode:

```text
MAX_ALLOWED_CLOCK_OFFSET_SECONDS = 5
CLOCK_SKEW_LEEWAY_SECONDS = 30

function validateTimeClaims(claims, trustedNowEpochSeconds, clockHealth):
    if not clockHealth.isSynchronized:
        return false

    if abs(clockHealth.offsetSeconds) > MAX_ALLOWED_CLOCK_OFFSET_SECONDS:
        return false

    if claims.nbf exists:
        if not isValidNumericDate(claims.nbf):
            return false
        if trustedNowEpochSeconds + CLOCK_SKEW_LEEWAY_SECONDS < claims.nbf:
            return false

    if claims.exp exists:
        if not isValidNumericDate(claims.exp):
            return false
        if trustedNowEpochSeconds >= claims.exp + CLOCK_SKEW_LEEWAY_SECONDS:
            return false

    return true
```

This is policy-illustrating pseudocode, not a specific library's API. The 5-second and 30-second limits are purely illustrative; systems must select thresholds based on requirements, measurements, and profiles. The example omits `iat`, issuer, audience, signature, token type, and permission checks, which still must run if required by policy.

## 14. Monitoring and Diagnosing Clock Skew

To distinguish token faults from clock faults, observe time health as part of telemetry.

Useful metrics:

- Offset between node clock and reference source.
- Drift or offset trend over time.
- Synchronization status and elapsed time since last successful sync.
- Currently active time source.
- Count of clock steps or abnormal time jumps.
- Count of JWTs rejected due to `exp`, `nbf`, or `iat`.
- Distribution of remaining time or delta between `now` and claims upon rejection.

Diagnostic logs should record specific reasons such as `token expired`, `token not active yet`, `iat too far in future`, or `clock unhealthy`. Never log raw bearer tokens, signatures, refresh tokens, or sensitive credentials.

If many valid tokens suddenly fail on one node while other nodes accept them, compare clock offsets and leeway configurations before blaming the issuer.

## 15. Clock and Leeway Test Scenarios

Suppose a system uses `L = 30` seconds for `nbf` and `exp` checks while requiring verifier clock offset not to exceed 5 seconds.

| Case | Expected outcome | Objective |
| --- | --- | --- |
| Issuer and verifier clocks aligned to UTC | Results match claims and leeway | Baseline case |
| Verifier 20s slow, `nbf` approaching | Handled per configured leeway | Negative clock skew |
| Verifier 20s fast, `exp` approaching | Handled per configured leeway | Positive clock skew |
| Offset exceeds 5s | Mark clock unhealthy per example policy | Operational threshold |
| `now + L` equals `nbf` | Pass `nbf` check | Inclusive boundary |
| `now` equals `exp + L` | Reject | Expiration boundary with leeway |
| Wall clock jumps forward | Detect jump and verify early-rejection behavior | Clock step forward |
| Wall clock jumps backward | Detect rollback and reject out-of-policy tokens | Clock step backward |
| NTP source unavailable | Alert and handle per clock-health policy | Loss of time source |
| Newly booted node, unsynchronized | Not ready to verify sensitive tokens | Startup readiness |
| Nodes have differing offsets | Detect inconsistent verification results | Cluster consistency |
| Time sources use different leap smear policies | Measure and handle offset per policy | Leap smear interoperability |
| OS timezone changes while Unix time stays constant | JWT outcomes remain unchanged | Timezone independence |
| Local clock crosses DST transition | NumericDate for the same instant is unaffected | Daylight saving independence |

Run tests in an environment capable of safely simulating time or clock offsets. Never alter production system clocks solely to test a JWT case.

## 16. Key Principles to Remember

1. Use UTC/Unix time as the shared reference for JWT time claims; never compare local times directly.
2. Distinguish wall clocks (for absolute instants) from monotonic clocks (for measuring durations).
3. Clock offset is instantaneous difference; drift is rate error; skew is difference between clocks.
4. Skewed issuer and verifier clocks can distort `iat`, `nbf`, and `exp` evaluations in opposite directions.
5. Synchronize clocks against trusted sources and monitor offset continuously.
6. Leeway is a verifier-side tolerance, does not change NumericDate inside the token, and widens acceptance at both boundaries.
7. Choose a small leeway grounded in real measurements; never use large leeway to hide sync failures.
8. Detect clock steps, rollbacks, and untrustworthy time-source states.
9. Verifiers within the same system need compatible time policies.
10. Accept a JWT only when both the token and the time source backing verification meet trust policy.

### Standard References

- [RFC 7519 — JSON Web Token (JWT), Sections 2 and 4.1.4–4.1.6](https://www.rfc-editor.org/rfc/rfc7519): NumericDate and time claims `exp`, `nbf`, `iat`.
- [RFC 5905 — Network Time Protocol Version 4](https://www.rfc-editor.org/rfc/rfc5905): NTP time synchronization protocol.
- [RFC 8633 — Network Time Protocol Best Current Practices](https://www.rfc-editor.org/rfc/rfc8633): NTP deployment and operational best practices.
- [RFC 8915 — Network Time Security for the Network Time Protocol](https://www.rfc-editor.org/rfc/rfc8915): cryptographic protection for NTP exchanges.
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): timezone-aware timestamp format.
- [IEEE 1588 — Precision Time Protocol](https://standards.ieee.org/ieee/1588/6825/): high-precision network time synchronization standard.

**Conclusion:** JWTs require a trusted UTC time source to evaluate `iat`, `nbf`, and `exp`. Synchronizing clocks between issuers and verifiers, measuring skew, configuring a small and consistent leeway, and handling clock jumps or faulty time sources are essential conditions for accepting tokens at the right time.
