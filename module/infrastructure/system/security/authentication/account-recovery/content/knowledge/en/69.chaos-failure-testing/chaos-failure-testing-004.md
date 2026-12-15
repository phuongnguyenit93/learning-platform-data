# Clock skew failure test — Testing clock skew failures in account recovery

## 1. Why must recovery be tested when clocks disagree?

A service issues a recovery link with a five-minute lifetime. The verifying node runs two minutes slower than the issuing node, so the link may be accepted longer than the designer intended. In the opposite direction, a verifying node running fast may reject the link as soon as the user receives the email. If the system is only tested on one machine sharing a single clock, both bugs are easily missed.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, a clock skew failure test examines the impact of time discrepancies on single-use tokens, identity verification, cooldowns, protective waiting periods, sessions, and authentication-method recovery steps. The goal is to preserve security boundaries and a controlled way forward when time is no longer trustworthy.

This lesson presents clock models, how to build repeatable tests, Java examples using `Clock`, how to interpret results, and how to verify system recovery after removing the fault. Lifetime and leeway configurations in examples are educational assumptions and must be replaced with the policy of the system under test.

After this lesson, learners can:

- Distinguish inter-node time offsets, clock steps, clock drift, and timezone bugs.
- Calculate a token's effective validity window when the issuer and verifier use different clocks.
- Test `exp`, `nbf`, cooldown, and waiting-period boundaries without long real-world waits.
- Verify that used tokens, cancelled recoveries, and revoked sessions do not regain authority when a clock steps backward.
- Collect evidence from the exact affected components, then verify state after synchronization is restored.

## 2. Distinguish types of time faults

### 2.1. Offset, drift, and clock step

In this lesson, use the following concepts to describe faults clearly:

| Fault type | Description | Example in recovery |
| --- | --- | --- |
| Fixed offset | One clock is consistently ahead of or behind a reference by a fixed amount | Verifier is 60 seconds behind issuer |
| Drift | Skew gradually increases or decreases over time | Node loses sync and drifts by a small amount every minute |
| Step forward | Clock jumps instantaneously into the future | Tokens, cooldowns, or sessions expire abruptly |
| Step backward | Clock jumps instantaneously into the past | Countdowns increase again; an already-passed window may reappear |
| Slew | Clock rate is adjusted to gradually correct skew | Time advances slower or faster during resynchronization |
| Unit or conversion error | Time values are misinterpreted | Epoch milliseconds read as epoch seconds |
| Timezone error | Incorrect conversion of an instant to local date/time | Using zoneless `LocalDateTime` to decide expiry |

Some literature uses the term clock skew for differences in clock rates. In this lesson, the test name covers time-disagreement faults broadly, while experiment configurations always specify offset, step, or drift to avoid ambiguity.

Changing the display timezone does not make an `Instant` run fast or slow. A timezone-change case can catch time-representation bugs, yet does not replace cases where issuer and verifier genuinely observe two different instants.

### 2.2. Wall clock and elapsed-time clocks

A wall clock answers "what time is it right now" and is used to compare absolute timestamps like `expiresAt`. An elapsed-time clock answers "how much time has passed" and is suitable for bounding timeouts within the same process.

In Java, [`System.nanoTime()`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()) documentation specifies that this value serves to measure elapsed time and is only meaningful when taking differences within the same JVM. Do not store it as a timestamp shared across nodes or reuse raw values across restarts.

If the test runner uses a wall clock being stepped backward to compute deadlines, the test wait itself may run abnormally long. The experiment orchestration clock must be separated from fault-injected clocks, and deadlines should rely on an appropriate elapsed-time source.

## 3. Map every time source in the recovery flow

Do not assume "server time" is a single source. A journey may traverse multiple components that obtain time in different ways.

```mermaid
flowchart LR
    U[Browser clock] --> F[Recovery frontend]
    F --> I[Issuer clock]
    I --> M[Mail or SMS delivery]
    M --> V[Verifier clock]
    V --> D[Database time]
    V --> K[Token store or cache time]
    V --> S[Session service clock]
    O[Independent test timeline] -. controls and observes .-> I
    O -. controls and observes .-> V
    O -. observes .-> D
    O -. observes .-> K
```

Every edge in the diagram is a place to ask: who generates the timestamp, who checks it, and are there unit or precision conversions?

| Component | Purpose of using time | Test question |
| --- | --- | --- |
| Browser | Countdowns, cooldown display, session warnings | Does changing client time alter security decisions? |
| Issuer | Generate `issuedAt`, `notBefore`, `expiresAt` | Does a skewed issuer grant a window outside allowed limits? |
| Verifier | Accept or reject tokens | Are two-sided skews handled per leeway policy? |
| Database | Conditional updates, transaction timestamps | Do the app and update statements use the same time rules? |
| Cache/token store | TTL, lockouts, used tokens | Do expiring early, retaining too long, or missing markers allow privilege bypass? |
| Scheduler/queue consumer | Delays, retries, cleanup | Do clock jumps make sensitive actions run early or repeatedly? |
| Session service | Expiry, refresh, revocation cutoff | Are old credentials accepted again? |
| TOTP authenticator | Generate codes by time step | Do acceptance windows and replay protection hold when time shifts? |

Injecting a `Clock` into a Java service controls only the code paths that actually call that object. It does not automatically alter the time of the database, Redis, another JVM, the browser, or external providers. That is a limitation to record in reports, not a reason to infer every component was covered.

## 4. Model the token validity window

### 4.1. Absolute validity differs from user-perceived duration

Let `t` be the experiment reference time, `δi` be the issuer offset, and `δv` be the verifier offset. In a fixed-offset model:

```text
Ci(t) = t + δi
Cv(t) = t + δv

Token issued at reference time t0:
expiresAt = Ci(t0) + TTL

Verifier accepts the expiry condition when:
Cv(t) < expiresAt + L
```

`L` is the policy-permitted leeway on the expiry side. From these assumptions, the expiration boundary in reference time is:

```text
t_expiry = t0 + TTL + δi - δv + L
```

This formula is a derivation from the model and omits other limits such as `nbf`, used status, token-store expiry, maximum age, or clock-health checks. A token may be rejected earlier due to those conditions.

For example, `TTL = 300s`, issuer `40s` fast, verifier `20s` slow, leeway `15s`. The expiry condition alone allows up to `t0 + 375s`, 75 seconds longer than the nominal TTL. If that configuration is unacceptable under policy, the test should expose the design flaw or clock-health limit mechanism; do not simply increase leeway to make the test green.

If each node is allowed to skew by up to `D` relative to a reference source, the discrepancy between two nodes can reach `2D`. Distinguish per-node offset limits from the issuer–verifier discrepancy limit in the contract.

### 4.2. `exp`, `nbf` boundaries and the meaning of `iat`

[RFC 7519, sections 4.1.4–4.1.6](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4) distinguishes expiration time, not-before time, and issued-at time. The RFC allows small leeway for `exp` and `nbf`; specific leeway values must be defined by the application. `iat` by itself does not carry the same rejection rule as `nbf`.

With the sample policy in this article:

```text
Time conditions:
    now >= notBefore - L
    now < expiresAt + L

If maximum age or future-iat checks exist:
    those are additional rules specified separately
```

Test immediately before, exactly at, and immediately after the boundary at the resolution the system uses. With NumericDate represented in whole seconds, a test shifting by one nanosecond may fail to test what the author thinks because values are rounded during serialization.

Do not assume recovery tokens are JWTs. Opaque tokens typically have `expiresAt` in a store and may use a zero-leeway policy. Test suites must follow the actual contract, not attach JWT leeway to every OTP or business waiting period.

### 4.3. Leeway is not permission to extend lifetimes

Leeway is part of verification policy, not extra time added at every hop. A gateway that accepts within leeway must not rewrite `expiresAt` to "now plus TTL" when forwarding. Test cases must observe the original timestamp or equivalent limit enforced by downstream services.

A token rejected on a fast node yet accepted on a slow node may fit a loose leeway model, or violate a committed policy. Call it a bug only after checking against the exact limits, token state, and decision point under test.

## 5. Define invariants for the experiment

Separate security requirements from availability goals to see failure types clearly.

| Category | Invariant to define |
| --- | --- |
| Time validity | Do not accept tokens outside the specified window for supported offsets |
| Single use | A successfully committed token cannot mutate credentials again, even if the clock steps backward |
| Cancellation or revocation | Effective cancel/revoke decisions are not reversed by stale time checks |
| Identity binding | Time skew never skips account, tenant, purpose, or still-required evidence |
| Mutation | Time faults never create partial credential or session updates violating contract |
| Availability | When clocks remain within supported bounds, users can continue the proper journey |
| Recovery | After removing the fault, new requests work and committed decisions remain durable |
| Operations | Detect out-of-bounds clocks and execute defined degraded behavior |

With out-of-bounds clocks, you cannot demand that a verifier knowing only its own wrong time always determine real time accurately. Stronger guarantees require a trusted time source, monitoring/quarantine mechanisms, or equivalent design. Tests must state which mechanism is being evaluated.

Do not treat every `5xx` as a "safe rejection." You must know whether credentials changed, whether attempts were consumed, and whether the user has a way to proceed. An infrastructure error might hold the privilege boundary at that moment yet still break recovery consistency.

## 6. Design repeatable experiments

### 6.1. Escalate scope of impact gradually

Three layers can be organized:

1. **Time-logic tests:** use fixed or controllable clocks to verify comparisons, boundaries, and units.
2. **Integration tests:** inject separate clocks into issuer/verifier, using the test environment's real backend and token store.
3. **Isolated infrastructure experiments:** affect the time source of designated components to additionally test database TTLs, TLS, schedulers, or process restarts.

The first layer does not cover components that do not receive the test clock. The third layer has broader impact and requires a defined environment, rollback mechanism, and operational permissions. Writing test documentation does not imply permission to alter clocks on active machines or real production environments.

### 6.2. Specify a fault before running

```yaml
experiment: verifier-backward-step-after-consume
scope: isolated-recovery-test-instance
target: recovery-verifier
injection: application-clock
initialOffsetSeconds: 0
fault:
  type: step
  deltaSeconds: -120
trigger:
  after: successful-recovery-commit
observations:
  - same-token-replay-decision
  - credential-revision
  - recovery-terminal-state
restore:
  action: restore-original-clock-provider
```

This is an illustrative experiment description structure for this lesson, not a configuration for an existing tool. The `successful-recovery-commit` point must be verified via real state or a clearly defined test barrier.

Record both the intended offset and the observed offset. A control command returning success does not prove requests actually went through the verifier using that clock. Use route/instance mapping and clock snapshots in the test environment to confirm scope.

### 6.3. Keep data, clocks, and orchestration independent

Each worker needs its own data namespace and clock or isolated instance. Mutating a shared singleton clock across an entire test suite can expire unrelated cases and produce hard-to-reproduce flakiness.

The runner keeps a fault-free reference timeline. Tokens, accounts, mail sinks, and sessions are created in isolation. Experiments have deadlines and cleanup inside `finally` or equivalent mechanisms, even when assertions fail.

When altering a component's time at the infrastructure level, verify the tool actually affects the needed clock type. Time-isolation mechanisms do not automatically allow shifting every wall clock or every time source inside a container.

## 7. Java example: controlling time without altering OS time

### 7.1. A test clock that can step forward and backward

[`java.time.Clock`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html) lets applications accept alternative time sources, including fixed or offset clocks. The example below uses a test clock sharing state across zone views while keeping sources separate per experiment.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class TestTimelineClock extends Clock {
    private final AtomicReference<Instant> instant;
    private final ZoneId zone;

    TestTimelineClock(Instant initial, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(initial)), zone);
    }

    private TestTimelineClock(
            AtomicReference<Instant> instant, ZoneId zone) {
        this.instant = instant;
        this.zone = Objects.requireNonNull(zone);
    }

    void moveTo(Instant value) {
        instant.set(Objects.requireNonNull(value));
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new TestTimelineClock(instant, newZone);
    }

    @Override
    public Instant instant() {
        return instant.get();
    }
}
```

This is a test helper class, not a production time source. `AtomicReference` makes reading/writing a single instant thread-safe; it does not make a multi-step business sequence atomic. When testing races, deterministic barriers are still required around clock shifts.

### 7.2. Testing boundary models and the effect of two offsets

The code below uses JUnit Jupiter and `record` types, suitable for Java versions supporting records. `timeDecision()` is solely an illustrative time-window oracle; it does not verify signatures, purposes, token status, or credential-update permissions.

```java
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RecoveryClockWindowExampleTest {
    enum TimeDecision {
        TOO_EARLY, INSIDE_TIME_WINDOW, EXPIRED
    }

    record Window(Instant notBefore, Instant expiresAt) {}

    private TimeDecision timeDecision(
            Window window, Clock verifier, Duration leeway) {
        if (leeway.isNegative()) {
            throw new IllegalArgumentException("Negative leeway");
        }

        Instant now = verifier.instant();
        if (now.isBefore(window.notBefore().minus(leeway))) {
            return TimeDecision.TOO_EARLY;
        }
        if (!now.isBefore(window.expiresAt().plus(leeway))) {
            return TimeDecision.EXPIRED;
        }
        return TimeDecision.INSIDE_TIME_WINDOW;
    }

    @Test
    void oppositeOffsetsExtendTheReferenceTimeWindow() {
        Instant t0 = Instant.parse("2030-01-01T00:00:00Z");
        TestTimelineClock timeline = new TestTimelineClock(t0, ZoneOffset.UTC);
        Clock issuer = Clock.offset(timeline, Duration.ofSeconds(40));
        Clock verifier = Clock.offset(timeline, Duration.ofSeconds(-20));
        Duration ttl = Duration.ofSeconds(300);
        Duration leeway = Duration.ofSeconds(15);

        Instant issuedAt = issuer.instant();
        Window window = new Window(issuedAt, issuedAt.plus(ttl));

        // Verifier is behind nbf beyond leeway at issuance time.
        assertEquals(TimeDecision.TOO_EARLY,
                timeDecision(window, verifier, leeway));

        // Expiry boundary on reference timeline: 300 + 40 - (-20) + 15 = 375 seconds.
        timeline.moveTo(t0.plusSeconds(374));
        assertEquals(TimeDecision.INSIDE_TIME_WINDOW,
                timeDecision(window, verifier, leeway));

        timeline.moveTo(t0.plusSeconds(375));
        assertEquals(TimeDecision.EXPIRED,
                timeDecision(window, verifier, leeway));
    }

    @Test
    void boundaryAtExpiryHasNoExtraImplicitSecond() {
        Instant t0 = Instant.parse("2030-01-01T00:00:00Z");
        TestTimelineClock timeline = new TestTimelineClock(t0, ZoneOffset.UTC);
        Window window = new Window(t0, t0.plusSeconds(300));

        timeline.moveTo(t0.plusSeconds(299));
        assertEquals(TimeDecision.INSIDE_TIME_WINDOW,
                timeDecision(window, timeline, Duration.ZERO));

        timeline.moveTo(t0.plusSeconds(300));
        assertEquals(TimeDecision.EXPIRED,
                timeDecision(window, timeline, Duration.ZERO));
    }
}
```

The year 2030 timestamp is a fixed example point, not the current time. Both classes can reside in test code with the corresponding JUnit dependency; they neither alter the OS clock nor wait five real minutes.

The example deliberately shows how a time configuration can make nominal TTL differ from the reference-timeline window. It does not prove the implemented application does or does not have a bug. Integration tests must issue real tokens via the issuer, pass through the real verifier, and verify business effects per policy.

Do not copy this oracle as an entire production validator: it lacks timestamp domain bounds, overflow handling, required claim checks, cryptographic verification, and atomic token consumption. Also, tests must never use the production validator function itself to compute all expected outcomes and compare it against itself.

## 8. Fault matrix for issuer and verifier

Keep a synchronized baseline, then vary one dimension at a time before trying combinations. For each row, record TTL, leeway, resolution, and where the decision is made.

| Code | Fault | Primary risk | Evidence to collect |
| --- | --- | --- | --- |
| CS-01 | Issuer and verifier aligned | Boundary or unit errors even with zero skew | Results before, at, and after expiry |
| CS-02 | Verifier fast | Tokens rejected prematurely | Actual offset, expiry decision, no erroneous mutations |
| CS-03 | Verifier slow | Tokens accepted longer in reference time | Effective window versus contract |
| CS-04 | Issuer fast | `nbf` may lie in future; expiry longer | Both conditions clearly distinguished |
| CS-05 | Issuer slow | Tokens appear old or nearly expired when issued | Token age and user ability to continue |
| CS-06 | Opposing skew directions | Pairwise discrepancy exceeds per-node offset | Discrepancy limits and clock-health policy |
| CS-07 | Step forward while form is open | Token or delay changes state before submit | Real request reaching server and business state |
| CS-08 | Step backward after used token | Evidence reused because time window reopened | Only one commit, durable terminal state |
| CS-09 | Drift past allowed threshold | Cumulative error missed by static offsets | Alerts and behavior when threshold exceeded |
| CS-10 | Sync restored after fault | Stale state revives or new requests stay stuck | Replays still rejected; new attempts work |

To test boundaries with single-use tokens, avoid accidentally consuming the token in the first step and treating later steps as expiry results. Use independent tokens per point or a non-consuming observation step if supported by the system. Do not add endpoints that bypass security checks just for test convenience.

Similarly, do not send the same token to three nodes expecting all three to succeed in changing credentials. After the first commit, subsequent attempts must be evaluated as replays. To compare time reading across nodes specifically, separate data or separate verification stages according to the design.

## 9. Clock rollback and states that must never regain authority

### 9.1. Used tokens must stay used

A critical test:

```text
Given recovery token R is unexpired and unused
When recovery completes successfully using R
And verifier clock steps backward before consumption time
Then replaying R does not change credentials again
And credential revision increases only from one valid commit
```

If a validator checks only signatures and expiration, the token may still fall inside the time window. Single-use enforcement must come from a state mechanism or equivalent design, never automatically from the `exp` claim.

Also test when "used" markers in the store are cleaned up, nodes restart, or caches miss. Marker retention must be designed alongside all windows where a token can still be accepted, including leeway and clock-health policy. If markers disappear while signed tokens are still considered unused, clock rollback can expose replay bugs.

With opaque tokens accepted only when a valid record exists in the store, a missing record usually results in rejection by design. Do not apply that conclusion to self-contained JWTs if the JWT verification path does not require the same server-side state.

### 9.2. Cancelled and revoked are business states

Cancelling recovery, revoking sessions, or disabling lost methods require similar tests. After an effective decision, step the clock backward and retry old requests, old refresh tokens, and recovery grants still open in another tab.

If revocation relies on comparing `issuedAt` against a time cutoff, test values within the same second and cases where the issuer is ahead of or behind where the cutoff was generated. An epoch or revision can avoid some ordering ambiguity, yet you still must test that every enforcement point genuinely checks the latest state.

### 9.3. Must an expired token always stay expired?

With a purely time-based check, `now >= expiresAt` can flip back to `now < expiresAt` if a wall clock steps backward. That differs from a committed "used" state.

If policy requires that a token once recorded as expired must never be accepted again, the system needs a corresponding terminal state, time source, or rollback limit mechanism. Tests must state that policy and how state is durably stored. Do not assume all self-contained JWTs inherently resist resurrection after one expiry check.

## 10. Cooldowns, protective waiting periods, and delivery delays

### 10.1. Cooldowns must not be browser-decided

Set the browser clock into the future, reload, and try requesting recovery before the server cooldown allows it. Then set the browser clock into the past and verify the user is not stuck waiting indefinitely in the UI when the server already permits proceeding.

The first case checks anti-abuse boundaries; the second checks usability. Both require observing server decisions rather than just submit-button states.

If rate limits use time buckets, test stepping forward then backward across bucket boundaries using small request counts in an isolated namespace. Confirm request budgets are not refreshed outside policy and requests do not land in wrong buckets just because nodes use different times.

### 10.2. Protective delay is a separate business condition

Suppose high-risk recovery has a `readyAt` after a waiting period so the owner can contest it. Do not automatically apply the same leeway used for token expiration, because leeway on `nbf` could cause a waiting condition to be treated as satisfied early.

Specify clearly the time source of the delay, maximum permitted earliness, and behavior when clocks are untrustworthy. Inject a fast clock into the scheduler and verifier separately; verify recovery does not complete merely because one component fired an event early.

Inject a slow clock to test whether pending state recovers after resynchronization or gets stuck because the job was mismarked. Cancel a waiting attempt and advance time past `readyAt`; cancellation must still be respected.

### 10.3. Delayed email is not clock skew

Messages arriving many minutes late can cause tokens to expire even when every clock is accurate. Separate delivery-delay cases from clock-skew cases first, then test combinations to isolate causes.

Record issuance timestamps and receipt timestamps on the appropriate timeline. Do not automatically extend TTL when resending emails or when the frontend opens a form, unless the system genuinely creates a new attempt/token per policy. If delivery retries resend the same token, original expiration must follow the contract.

## 11. Databases, token stores, and cleanup

### 11.1. Application clocks do not alter store clocks

A service might compute `expiresAt` using a Java Clock while the update statement uses the database's time function. Or the service considers a token valid while the key in the token store has vanished per store TTL.

Test each source individually, observing both decisions and record existence. Do not misread TTLs merely because data has not been physically deleted yet; some systems retain expired records while disallowing authentication. What matters is whether the token-acceptance path enforces the deadline.

For relative TTLs or absolute timestamps in stores, verify exact engine and deployment-version semantics before asserting. Do not assume changing an application clock shifts expirations in Redis or a database.

### 11.2. Verification and consumption must follow the same contract

Create a case where a token is checked as valid, then time advances past expiry before updating the credential. Place a barrier in between to test explicitly what transition window the application permits.

Some designs require the token to remain valid at commit; others exchange it for a bounded transactional grant after verification. The two designs require different assertions. Do not demand that commit fail against an expiry timestamp that is no longer the validity anchor of the new grant, nor allow an early verify step to open an indefinite privilege.

If the database performs the expiry comparison and atomic consumption, integration tests must hit that exact update path. A unit test using a service Clock does not prove SQL time conditions are right.

### 11.3. Cleanup must not create new authority

Stepping forward can trigger cleanup tasks early, deleting markers or closing attempts. Then step backward and replay old tokens. The security expectation is that cleanup does not turn missing data into a permissive default.

Also check usability: attempts closed per policy have a clear restart path without leaving users trapped on a form the server no longer accepts. After rolling back the experiment, cleanup must continue operating without accidentally purging new attempts' data.

## 12. MFA, TOTP, and passkeys

With TOTP, time is the moving factor, so a dedicated group of cases is needed. [RFC 6238, sections 5.2 and 6](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2) discusses step size, delay windows, clock skew, and rejecting OTP reuse after successful verification. Do not mechanically apply JWT windows to TOTP.

Create separate clocks for the test authenticator and verifier, then check:

1. Codes for the current step are processed per configured policy.
2. Codes in preceding/following steps are accepted or rejected according to the published window.
3. Used codes are rejected if the clock steps backward to an earlier step.
4. Skew exceeding limits routes users to an appropriate continuation path without bypassing the factor.
5. Resynchronization, if present, does not automatically widen the window indefinitely from weak evidence.

Use test vectors or deterministic code fixtures; do not assume two time steps always yield different digit strings. TOTP truncates to a finite code space so collisions can occur; replay-prevention oracles must understand the steps and state the system actually manages.

Backup recovery codes are typically not clock-derived like TOTP. Time checks may still apply to attempt state or policy expiry, yet single-use enforcement of backup codes must be verified via their consumption mechanism.

Passkeys/WebAuthn also do not turn into TOTP when the client clock is wrong. Challenges, recovery grants, or surrounding sessions may have separate lifetimes. Separate challenge expiry faults from signature verification and from recovery flows when a device is no longer usable.

## 13. Timeouts, retries, and independent duration sources

A fragile way to implement deadlines is computing `deadline = currentTimeMillis() + timeout` and comparing repeatedly while the wall clock can jump. Stepping backward can prolong waiting; stepping forward can immediately expire requests.

Within the same JVM, checking a duration budget can use:

```java
long started = System.nanoTime();
long budget = java.time.Duration.ofSeconds(2).toNanos();

// After each individually bounded processing step:
boolean budgetExceeded = System.nanoTime() - started >= budget;
```

This is a local duration measurement, not a clock for verifying JWTs or writing shared `expiresAt` values. Do not compare `System.nanoTime()` values directly across two JVMs and do not store such deadlines for reuse after restarts.

Test clock steps while waiting on email providers, identity verification, or token stores. Requests must terminate within the specified processing budget without looping retries infinitely or extending recovery authority past business deadlines.

Distinguish three lifetimes: single-call timeout, overall operation retry budget, and token/grant expiry. Remaining retry budget does not mean the token still carries usage rights. Uncertain post-commit failures also must not lead to executing the mutation again.

## 14. Clock health, controlled degradation, and recovery

A system may be designed to halt issuing or completing sensitive operations when skew exceeds a threshold, while still providing status or non-privileged guidance. Another design uses a trusted time service or a centralized decision point. Test against the chosen mechanism rather than imposing one universal policy on every application.

Experiments must verify both signals and behavior: that the threshold was crossed, which component detected it, which actions were blocked, and what guidance users received. A dashboard alert alone does not prove the skewed node stopped processing tokens.

When clocks return to normal, check:

- New requests can be issued and verified per policy.
- Used tokens or cancelled recoveries still hold no authority.
- Old sessions within revocation scope do not come back to life.
- Data and markers were not lost due to cleanup running during the fault phase.
- Previously quarantined nodes are returned to serving paths only after appropriate health checks.

If altering wall clocks at the infrastructure layer prevents TLS from verifying certificates, that connection failure is a relevant infrastructure finding, yet does not test the recovery validator. Use application-clock faults to isolate token logic, and separate infrastructure experiments to test the full chain.

## 15. Observe results without misattributing causes

Wall-clock logs can appear out of order when clocks step backward. Correlate using attempt IDs, correlation IDs, sequences/versions, handling nodes, and milestones on the orchestration timeline. Do not use raw timestamp ordering alone as proof that two actions committed in that order.

A test record may look like:

```text
experiment=CS-08
phase=after-consume-clock-rollback
issuerOffsetMs=0
verifierOffsetMs=-120000
clockSource=application-test-provider
decision=replay-rejected
credentialRevisionDelta=0
terminalState=completed
target=verifier-test-instance-2
```

Do not write tokens, OTPs, passwords, TOTP seeds, or recovery URLs into records. Token references are test labels carrying no access rights. When collecting traces or snapshots, choose a scrubbing mechanism before placing artifacts in storage.

Some results are easy to misread:

| Observation | Insufficient to conclude | Additional evidence needed |
| --- | --- | --- |
| Browser displays expired | Server rejected token | Real request and mutation state |
| Token rejected after fault | Expiry specifically caused rejection | Safe internal reason; baseline with valid account/purpose and unused state |
| Key gone from store | Verifier logic cannot accept token | Probe real verification path and missing-key handling |
| Response is `500` | No credential change occurred | Commit, attempt, and session state after failure |
| Node reports expected offset | Request went through that node | Serving-instance mapping and correlation |
| New recovery succeeds after rollback | Old tokens did not resurrect | Replay used/cancelled tokens and test old session credentials |

Every conclusion must be scoped to the altered components. A test that only swaps `Clock` in the issuer must not report that Redis clocks, scheduler clocks, or TLS clocks were tested.

## 16. Lab exercise: building the experiment

Pick a test application with single-use recovery tokens, cooldowns, and at least two verification nodes. Document the time policy including TTL, leeway if any, delay time source, and handling when clocks skew past threshold.

Execute in order:

1. Test the baseline before, at, and after expiry with independent data for each point.
2. Make the verifier fast and then slow relative to the issuer; compare observed windows against your written model.
3. Skew issuer and verifier in opposite directions to test the two-sided discrepancy limit.
4. Open a form first, step forward before submit, and confirm server-side impact.
5. Complete recovery, step backward, and replay the used token.
6. Cancel a waiting attempt, advance time past `readyAt`, and try continuing with the old grant.
7. Trigger cleanup during the fault phase, then check markers, replays, and state after restoration.
8. Confirm new requests work after rollback while previously invalidated authorities remain rejected.

For each case, record which clocks were swapped, which kept running independently, which steps actually executed, and which data distinguishes expiry from replay. If a dependency was not controlled, note the coverage limit rather than assuming it skewed alongside the Java service.

Completion criteria are that the experiment reproduces time faults per defined config, verifies privilege boundaries alongside business effects, and proves the system recovers per policy without recreating consumed, cancelled, or revoked authority.
