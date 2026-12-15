# Testing Clock Skew in Token Verification

## 1. Context and Objectives

In OAuth 2.0 and OpenID Connect, access tokens commonly carry timestamps to bound their lifecycle. For JWTs, claims such as **exp** (expiration time), **nbf** (not before), and **iat** (issued at) are represented as **NumericDate**. The authorization server issues tokens according to its own clock; the resource server verifies tokens according to the clock of the machine handling the request. If those two clocks drift apart, a valid token might be rejected prematurely or an expired token might still be accepted.

This drift is called **clock skew**. It can arise from unsynchronized NTP, suspended VMs/containers, misconfigured system time, manual host clock adjustments, nodes with differing offsets, or test environments with uncontrolled time.

**Clock skew testing** verifies that the token verification system behaves correctly when clocks between the issuer, resource server, and related components are not perfectly aligned. This lesson belongs to the **Integration testing** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, connecting to the trust model and token lifecycle, JWT/opaque tokens, access/refresh tokens, claims, scopes, audiences, storage, revocation, and defenses against stolen or replayed tokens.

After this lesson, you will be able to:

1. Explain the impact of clock skew on **exp**, **nbf**, and **iat**.
2. Determine how to apply bounded and consistent leeway (tolerance window).
3. Write deterministic tests before, exactly at, and after time boundaries.
4. Build integration tests with simulated clocks instead of relying on sleep.
5. Test drift across multiple resource servers, caches, issuers, and deployment environments.
6. Distinguish timing errors from signature, issuer, audience, scope, or revocation errors.

## 2. Clock Skew and Clock Types

Suppose an Authorization Server issues a JWT at 10:00:00 UTC with **exp** at 10:05:00 UTC. Resource Server A has a clock running 40 seconds fast; Resource Server B has a clock running 50 seconds slow. The same token may be treated as prematurely expired by A, while B continues accepting it past the actual expiration time.

| Component | Clock Used | Impact of Skew |
| --- | --- | --- |
| Authorization Server / issuer | Sets **iat**, **nbf**, **exp** when issuing tokens | Issues tokens with timestamps too early or too late. |
| API Gateway | Verifies tokens before routing | May reject requests before downstream receives them. |
| Resource Server | Verifies access tokens at the API | May accept or reject tokens differently from other nodes. |
| Introspection service | Evaluates opaque token status and metadata | Active status may vary in timing if services use inconsistent clocks/caches. |
| Job/worker | Refreshes tokens, runs scheduled tasks, or checks sessions | May refresh too early, too late, or process expired tokens. |
| Test runner | Generates tokens, controls time, and checks results | Flaky tests if relying on real clocks and real wait times. |

### 2.1. Wall Clock and Monotonic Clock

JWT NumericDate is based on absolute time since the Unix epoch, so checking **exp**, **nbf**, and **iat** requires a **wall clock** mappable to UTC/`Instant`. In Java, `Instant` or `Clock` are appropriate APIs to represent absolute points in time.

A **monotonic clock** measures elapsed duration and should not jump backward or forward due to system time synchronization. It is suited for measuring timeouts, latency, execution duration, and backoff. Do not use a monotonic counter for `exp` or `iat` values; conversely, do not use a wall clock to measure durations sensitive to clock adjustments.

Display time zones (UTC, GMT+7, etc.) do not alter NumericDate. Normalize processing to UTC/`Instant`; never manually add or subtract time zone offsets when validating JWTs.

## 3. Time Claims in JWTs

### 3.1. exp — Expiration Time

**exp** indicates the time on or after which the JWT must no longer be accepted. Per RFC 7519, the current time must be **before exp**; once this time is reached or passed, the token must not be accepted. Systems may allow a small leeway to compensate for clock skew.

Example token with `exp` at 10:05:00Z:

- With zero leeway: at 10:04:59 the token is valid; at 10:05:00 the token has expired.
- With 30-second leeway: the validator may keep accepting until just before 10:05:30; at or after the `exp + leeway` boundary, the token must be rejected.

Leeway extends how long a token remains accepted. Therefore, do not configure an overly wide leeway merely to reduce 401 errors.

### 3.2. nbf — Not Before

**nbf** indicates the time before which the JWT must not be accepted. If the resource server's clock runs slower than the issuer's, a newly issued token may appear not yet valid. Leeway permits a small tolerance before `nbf`.

With leeway L, a common rule rejects when `now + L < nbf`. At the boundary `now + L = nbf`, the token may be accepted. Verify the exact semantics of the JWT library in use, as equality signs and time units may differ.

### 3.3. iat — Issued At

**iat** records when the JWT was issued. RFC 7519 does not require every validator to reject tokens solely because `iat` is in the future; applications may enforce an `iat` policy to detect tokens with anomalous issuance times.

If a policy validates `iat`, clarify:

- Whether to reject `iat` greater than `now + leeway`.
- Whether a maximum token age limit applies (e.g., tokens must not be older than 10 minutes).
- When the issuer clock runs slower than the resource server, `iat` may appear further in the past than reality.
- When the issuer clock runs faster than the resource server, `iat` may appear in the future.

Never use `iat` as a substitute for `exp`. A token with an old `iat` does not inherently expire without `exp` or an enforced max-age policy.

### 3.4. NumericDate and Precision

NumericDate represents seconds since the Unix epoch in UTC; values may be integers or include fractional seconds. Many libraries or storage formats retain only whole-second precision. Tests need to know whether the system rounds, truncates fractions, or preserves milliseconds to set expected boundaries accurately.

Never construct tokens by formatting timestamps into local strings like `2026-11-23 10:05:00` and parsing them ad hoc per service. Use consistent epoch/`Instant` values and test fractional millisecond boundaries if supported by the system.

## 4. Leeway: Bounded Tolerance

**Leeway** is the allowed margin to absorb drift between issuing and verifying clocks. RFC 7519 permits a small margin, noting it should typically be no more than a few minutes. That is not a recommendation to default to several minutes for every system. The right value depends on time synchronization capability, API sensitivity, and threat model.

Example with 30-second leeway:

| Claim | Illustrative Acceptance Condition | Rejection Condition |
| --- | --- | --- |
| exp | `now - L < exp` | `now - L >= exp` |
| nbf | `now + L >= nbf` | `now + L < nbf` |
| iat if policy checks future | `iat <= now + L` | `iat > now + L` |
| Max age if policy applies | `now - iat <= maxAge + L` | `now - iat > maxAge + L` |

This is an illustrative model for test design. Confirm your library's actual semantics, especially boundary equality, NumericDate precision, and how leeway applies to each claim.

### 4.1. Overly Small or Inconsistent Leeway

- Too small: nodes with a few seconds of offset may reject tokens near `nbf` or `exp`, causing intermittent errors.
- Too large: expired tokens remain usable longer, increasing the replay window if a token is stolen.
- Different settings per service: the API Gateway accepts while downstream rejects, or vice versa.
- Leeway configured on only some validators: JWT, opaque introspection, and refresh token flows behave inconsistently.

Manage leeway as an intentional policy, consistent across resource server groups and verified by configuration tests. Do not arbitrarily raise leeway on individual services to patch incidents.

## 5. Clock Skew Testing Model

Assume:

- Issuer clock: T.
- Resource Server clock: T + delta.
- delta > 0: resource server runs **faster** than issuer.
- delta < 0: resource server runs **slower** than issuer.
- L: leeway configured at the validator.

~~~mermaid
flowchart TD
    I[Issuer issues JWT at T] --> C[JWT has iat, nbf, exp]
    C --> R[Resource Server checks at T + delta]
    R --> V{delta and leeway L}
    V -->|Token within acceptance window| A[Accept]
    V -->|Past exp or before nbf| D[Deny]
    A --> P[Continue checking scope, audience, and permissions]
    D --> E[401 / invalid_token per policy]
~~~

### 5.1. Dimensions to Test

| Test Dimension | Purpose |
| --- | --- |
| Issuer faster than resource server | Verify tokens whose `iat`/`nbf` appear in the future relative to the validator. |
| Issuer slower than resource server | Verify tokens treated as expired prematurely. |
| Positive and negative clock offsets | Do not test only one direction of offset. |
| Offset below, equal to, and above leeway | Verify exact acceptance boundaries. |
| `exp` near current time | Test recently expired tokens and leeway. |
| `nbf` in the future | Test tokens not yet active. |
| Future `iat` / token age | Test additional policies if enabled by the application. |
| Multiple resource servers | Verify nodes use consistent policies/time sources. |
| Cache and introspection | Test update lag when state changes. |

### 5.2. Boundary Matrix for exp and nbf

With L=30s and validator time `now`:

| Claim | Claim Value | Expectation per Illustrative Rule |
| --- | --- | --- |
| exp | `now + 1s` | Accept |
| exp | `now` | Accept if leeway allows; if L=0, reject |
| exp | `now - 29s` | Accept when L=30s |
| exp | `now - 30s` | Reject at boundary `now - L == exp` |
| exp | `now - 31s` | Reject |
| nbf | `now - 1s` | Accept |
| nbf | `now + 29s` | Accept when L=30s |
| nbf | `now + 30s` | Accept at boundary `now + L == nbf` per illustrative rule |
| nbf | `now + 31s` | Reject |

Rows with `exp=now` require reading semantics carefully: if leeway is 0, the JWT is already expired at `exp`; if leeway is positive, it may still fall inside the tolerance window. Do not guess expected outcomes solely from method names; test the real library and policy.

## 6. Designing Deterministic Integration Tests with Simulated Clocks

Never use `Thread.sleep()` to wait for tokens to expire. That makes tests slow, machine-load-dependent, and flaky. Instead:

1. Inject a `Clock` or time provider into the token-issuing component if you control the issuer in tests.
2. Inject a clock into custom validators or configure a library-supported time source.
3. Generate tokens with specific `iat`, `nbf`, and `exp` values anchored to a fixed `Instant`.
4. Shift the issuer clock and resource server clock independently.
5. Verify outcomes at offsets before and after boundaries without waiting for real time to elapse.

### 6.1. Java Example: Testable Time Policy

The snippet below illustrates time logic independent of a JWT library. This is a learning example; production validators must still verify signatures, issuer, audience, token type, and other policies.

~~~java
public final class JwtTimePolicy {
    private final Clock clock;
    private final Duration leeway;

    public JwtTimePolicy(Clock clock, Duration leeway) {
        if (leeway.isNegative()) {
            throw new IllegalArgumentException("leeway must not be negative");
        }
        this.clock = clock;
        this.leeway = leeway;
    }

    public boolean isValid(Instant expiresAt, Instant notBefore) {
        Instant now = clock.instant();

        // exp: now - leeway must still be before exp.
        if (expiresAt != null && !now.minus(leeway).isBefore(expiresAt)) {
            return false;
        }

        // nbf: now + leeway must reach or pass nbf.
        if (notBefore != null && now.plus(leeway).isBefore(notBefore)) {
            return false;
        }

        return true;
    }
}
~~~

Testing with `Clock.fixed`:

~~~java
class JwtTimePolicyTest {
    private static final Instant BASE =
        Instant.parse("2026-11-23T10:00:00Z");

    @Test
    void acceptsTokenWithinExpirationLeeway() {
        Clock clock = Clock.fixed(BASE, ZoneOffset.UTC);
        JwtTimePolicy policy =
            new JwtTimePolicy(clock, Duration.ofSeconds(30));

        assertThat(policy.isValid(BASE.minusSeconds(29), null)).isTrue();
    }

    @Test
    void rejectsTokenAtExpirationLeewayBoundary() {
        Clock clock = Clock.fixed(BASE, ZoneOffset.UTC);
        JwtTimePolicy policy =
            new JwtTimePolicy(clock, Duration.ofSeconds(30));

        assertThat(policy.isValid(BASE.minusSeconds(30), null)).isFalse();
    }

    @Test
    void rejectsTokenNotYetValidBeyondLeeway() {
        Clock clock = Clock.fixed(BASE, ZoneOffset.UTC);
        JwtTimePolicy policy =
            new JwtTimePolicy(clock, Duration.ofSeconds(30));

        assertThat(policy.isValid(null, BASE.plusSeconds(31))).isFalse();
    }
}
~~~

In real code, avoid rewriting an entire validator if your JWT library or Spring Security already provides a tested mechanism. Use the example to understand semantics and build tests against your **real validator configuration**. If a library does not support clock injection, wrap the time policy or use an adapter abstraction in your application; avoid mutating the OS clock in routine test suites.

### 6.2. Testing Issuer and Resource Server with Two Clocks

~~~java
Instant base = Instant.parse("2026-11-23T10:00:00Z");
Clock issuerClock = Clock.fixed(base, ZoneOffset.UTC);
Clock resourceClock = Clock.offset(issuerClock, Duration.ofSeconds(45));

String jwt = testIssuer.issueAccessToken(
    issuerClock,
    base.minusSeconds(10),   // iat
    base.minusSeconds(5),    // nbf
    base.plusSeconds(60));   // exp

HttpResponse response = resourceServer.callWithBearer(jwt, resourceClock);
~~~

`issueAccessToken` and `callWithBearer` are hypothetical test harness helpers. The key point is that the test controls issuer time and resource server time **independently**, without altering the machine-wide system clock. Vary the offset across tests to exercise fast/slow clocks and leeway.

## 7. Testing JWT Validator Configuration in Spring Security

Spring Security Resource Server provides timestamp validators for JWTs. Check your exact library version and application configuration, as default leeway and configuration APIs can vary across versions. For example, `JwtTimestampValidator` supports configuring clock skew; do not assume custom validators automatically share the same value.

Conceptual configuration example:

~~~java
Duration allowedClockSkew = Duration.ofSeconds(30);
JwtTimestampValidator timestampValidator = new JwtTimestampValidator();
timestampValidator.setClockSkew(allowedClockSkew);

OAuth2TokenValidator<Jwt> issuerValidator =
    new JwtIssuerValidator("https://auth.example.com");

OAuth2TokenValidator<Jwt> validator =
    new DelegatingOAuth2TokenValidator<>(
        issuerValidator,
        timestampValidator,
        audienceValidator("orders-api")
    );
~~~

`audienceValidator` above is an application-defined validator. When writing tests, verify:

- Configured leeway is accurate and applies to `exp`/`nbf`.
- Whether future `iat` is checked per application policy; do not assume the framework rejects it automatically.
- The audience validator still executes; clock skew must never bypass issuer, audience, or signature checks.
- All resource servers share the same time policy.
- Tokens with invalid signatures or wrong issuers are still rejected even if `exp`/`nbf` fall within the leeway window.

If you need to control the library's clock, inspect the exact API of your version. You can test time logic in unit tests with a dedicated `Clock` and run integration tests against the real validator using tokens carrying claims constructed relative to test time. Avoid reflection or mutating the global system clock to force the library.

## 8. Test Matrix for Clock Skew

| ID | Scenario | Setup | Expected Result |
| --- | --- | --- | --- |
| CS-001 | No skew | Issuer and resource server both at T | Unexpired token past `nbf` is accepted. |
| CS-002 | Resource server faster than issuer | delta=+10s, L=30s | Token within leeway is accepted. |
| CS-003 | Resource server slower than issuer | delta=-10s, L=30s | Newly issued token is not rejected because `nbf` is within bounds. |
| CS-004 | Skew smaller than leeway | abs(delta)=20s, L=30s | Result matches leeway policy; no spurious 401s. |
| CS-005 | Skew equal to leeway | abs(delta)=30s, L=30s | Result matches exact validator boundary semantics. |
| CS-006 | Skew exceeds leeway | abs(delta)=31s, L=30s | Token outside time boundary is rejected. |
| CS-007 | Token just expired | `exp` at `now` | Rejected with zero leeway; with positive leeway, check exact window. |
| CS-008 | Expired token within leeway | `now - exp < L` | Accepted if all other checks pass. |
| CS-009 | Expired token beyond leeway | `now - exp > L` | Rejected. |
| CS-010 | Before `nbf` within leeway | `nbf - now < L` | Accepted per policy. |
| CS-011 | Before `nbf` beyond leeway | `nbf - now > L` | Rejected. |
| CS-012 | `iat` in the future | `iat > now + L` | Rejected if application enables future-iat validation. |
| CS-013 | Token too old | `now - iat` exceeds max token age | Rejected if max-age policy is configured. |
| CS-014 | Invalid signature with valid time | Altered payload without re-signing | Rejected for signature, never accepted due to leeway. |
| CS-015 | Wrong issuer with valid time | `iss` not in trust config | Rejected. |
| CS-016 | Wrong audience with valid time | `aud=payments-api` sent to Orders | Rejected. |
| CS-017 | Multiple resource servers | Nodes A/B with different offsets | Outcome conforms to policy and defined offset limits. |
| CS-018 | Introspection cache | Active result cached for TTL | Measure lag and verify behavior per policy. |
| CS-019 | Opaque token expiry | Introspection returns inactive after expiry | Resource server rejects; do not apply JWT leeway unless STS specifies it. |
| CS-020 | Clock jumps backward/forward | Time source adjusted in test | Controlled behavior; timeouts/durations are not measured wrongly with wall clock. |
| CS-021 | Clock skew across date/month/year | Time near calendar boundary | Verifies use of `Instant`/epoch without time zone/DST bugs. |
| CS-022 | Millisecond boundary | Claim has fractional NumericDate | Library rounding/truncation verified. |
| CS-023 | Expired refresh token | Token endpoint clock differs from client | Refresh rejected per policy; do not apply excessive leeway. |
| CS-024 | Inconsistent leeway | Gateway 30s, downstream 0s | Test detects behavioral mismatch and enforces policy alignment. |

## 9. System Testing and NTP

Unit tests with `Clock.fixed` verify logic, but do not prove production servers have synchronized clocks. Add system testing and operational observability:

1. Check synchronization status of NTP/chrony or infrastructure time sync services.
2. Monitor offsets across nodes and alert when exceeding operational thresholds.
3. Test newly booted nodes, resumed VMs, container host changes, or nodes losing NTP connectivity.
4. Test across multiple availability zones/regions with differing offsets.
5. Verify gateways and downstream services share the same leeway policy.
6. Define behavior when the time source is untrusted or the system detects a clock jump.

Never skew a real production machine's clock for testing. Use a test harness, virtual clock, isolated container/VM, or controlled staging environment. If testing NTP at the OS level, use an isolated environment and safe operational procedures; never modify the clock on a shared user-facing machine.

### 9.1. Wall-Clock Jumps and Durations

If the wall clock steps backward, duration calculations using `Instant.now()` can become negative or abnormally large. HTTP timeouts, circuit breakers, retry delays, and latency measurements should rely on the runtime/library's monotonic time. JWT validation still needs the wall clock because claims are absolute timestamps. Both responsibilities must be tested separately.

## 10. Opaque Tokens and Introspection Under Clock Skew

With opaque access tokens, the resource server usually does not read `exp` directly from the token string. It calls the introspection endpoint and receives fields such as `active`, `exp`, `scope`, `aud`, or profile attributes. Distinguish:

- **Authorization server clock:** determines whether the token is still active or expired.
- **Resource server clock:** may be used to interpret returned `exp` if the client checks timestamps locally.
- **Cache TTL:** stale introspection results may continue to be used after token expiration or revocation.
- **Cache/node clock:** affects cache expiration timing if the implementation relies on a wall clock.

If the authorization server already returned `active=false`, the resource server must not flip the result to active based on local leeway. If the contract permits local `exp` validation, explicitly define the time source and semantics. Do not apply JWT leeway to opaque introspection responses by default without design approval.

Tests should create opaque tokens in a test issuer, control issuer and resource server clocks, observe introspection responses, cache hits/misses, and when the API begins rejecting. Also measure lag when caches are invalidated after expiry.

## 11. Common Mistakes When Testing Clock Skew

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Testing only tokens expired by several hours | Misses boundaries and leeway | Test before, at, and after `exp`/`nbf` down to seconds/milliseconds. |
| Using `Thread.sleep()` | Slow tests dependent on machine load | Inject a controllable `Clock` or time provider. |
| Testing only fast issuers, skipping slow issuers | Misses bugs where new tokens have `nbf` in relative future | Test both positive and negative deltas. |
| Increasing leeway to eliminate 401s | Masks clock sync bugs and widens replay window | Monitor NTP; pick small leeway backed by measurements. |
| Giving different leeway to each validator | Gateway and downstream disagree | Manage policy centrally; test configuration per node. |
| Assuming `iat` must be validated like `exp` | RFC 7519 does not require rejecting future `iat` by default | Define application policy and test explicitly. |
| Testing only time claims, skipping signature/audience | Might accept forged tokens or tokens for another API | Combine independent negative tests for every validator. |
| Using local time zones | DST/offset bugs and inconsistent comparisons | Use UTC/`Instant`/NumericDate. |
| Confusing clock skew with cache delay | Unclear whether error comes from validator or introspection cache | Record time source, cache state, and introspection responses separately. |
| Mutating the system clock in shared test suites | Disrupts other processes, DBs, logs, and CI | Use a virtual clock or isolated environment. |

## 12. Logging, Metrics, and Diagnostics

When a token is rejected due to timing, capture enough diagnostics without exposing tokens. You may log:

- Logical issuer ID and resource server ID.
- Timing claim causing failure: `exp`, `nbf`, `iat`, or max-age policy.
- Policy/leeway version or applied configuration value.
- Normalized offset if safely measurable.
- Node ID, request/trace ID, and UTC timestamp.
- Validator outcome and reason code, without raw tokens.

Never log Authorization headers, refresh tokens, complete JWTs, or full claims containing personal data. Metrics can track `expired`, `not_yet_valid`, and `future_iat` rates, rejected request counts per node, and NTP offsets. Avoid putting subjects/emails or tokens into metric labels, as that leaks sensitive data and causes high cardinality.

A useful dashboard can compare:

| Metric | Meaning |
| --- | --- |
| `clock_offset_seconds` | Node time offset relative to the time source. |
| `jwt_validation_failure_total{reason="expired"}` | Rejections caused by `exp`. |
| `jwt_validation_failure_total{reason="not_yet_valid"}` | Rejections caused by `nbf`. |
| `jwt_future_iat_total` | Count of `iat` values outside permitted policy. |
| `introspection_cache_age_seconds` | Age of the introspection result currently served. |
| `auth_validation_skew_seconds` | Observed time skew between issuer and resource server if measurable by the system. |

## 13. Implementation and Testing Checklist

- [ ] Use UTC/`Instant` and NumericDate consistently; never compare local time strings.
- [ ] Define policies for `exp`, `nbf`, `iat`, and max token age.
- [ ] Set a small leeway justified by measured offsets and the threat model.
- [ ] Verify exact boundary semantics of the JWT library in use.
- [ ] Inject clocks/time providers into testable logic; avoid sleep and system clock mutation.
- [ ] Test fast/slow issuers, fast/slow resource servers, and multiple nodes.
- [ ] Test before, at, and after `exp`/`nbf` boundaries, including milliseconds if supported.
- [ ] Confirm clock skew never bypasses signature, issuer, audience, scope, or token type checks.
- [ ] Test opaque introspection, cache TTL, and revocation propagation separately.
- [ ] Monitor NTP offsets and alert when nodes exceed thresholds.
- [ ] Use monotonic time for timeouts/durations and wall clock for absolute JWT timestamps.
- [ ] Scrub sensitive tokens/claims from logs, traces, and metrics.

## 14. Conclusion and References

Clock skew is an issue between time sources, not a reason to loosen token validation indefinitely. Leeway absorbs minor drift at the cost of widening the token acceptance window; configure it with justification, keep it consistent, and test it at boundaries. Effective tests use controllable clocks to verify `exp`, `nbf`, `iat` policies, positive/negative offsets, and multi-node behavior, while keeping signature, issuer, audience, scope, and revocation checks intact.

Relevant standards:

- **RFC 7519 — JSON Web Token:** NumericDate and semantics of `exp`, `nbf`, and `iat`.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT profile for access tokens.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** access token and refresh token lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque token status via introspection.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation and its impact on token status.
- **RFC 3339 — Date and Time on the Internet:** Internet timestamp format for exchanging/displaying times.
- **Spring Security Resource Server JWT documentation:** timestamp, issuer, and audience validators for the deployed framework version.
