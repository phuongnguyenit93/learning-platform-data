# Keeping Tests Stable During Refactoring

## 1. Lesson Objectives

In the **Testability** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore how to write tests so that **internal code structure can change without rewriting scores of tests that still verify the right behavior**.

The overall module goal is understanding the properties that make source code **reliable, understandable, and easy to change**. A good test suite gives teams confidence to modify code, whereas tests tightly coupled to implementation make refactoring costly and risky.

After this lesson, you will be able to:

- Explain **refactoring** and why tests should stay stable across **purely structural changes**, yet still detect unintended behavior changes.
- Distinguish **observable contracts** from **implementation details** that tests should avoid depending on unnecessarily.
- Write Java/JUnit 5 tests protecting business rules and boundary conditions before and after extracting methods or classes.
- Use deterministic test data, suitable fakes, and explicit dependency boundaries to avoid unstable tests.
- Recognize when tests must be updated because **requirements actually changed**, rather than because code organization changed.

## 2. "Stable" Does Not Mean Tests Always Pass

**Refactoring** means changing the internal structure of code while **preserving observable behavior under the applicable contract**. Examples: renaming local variables, extracting a block into its own method, swapping an algorithm for an equivalent one, or moving responsibilities to a better-fitting class.

A test that is **stable during refactoring** has two traits:

1. **Does not fail needlessly** when only non-contract details change, such as private method names, helper call order, or intermediate class counts.
2. **Fails at the right time** if promised results, errors, side effects, or key system properties change unintentionally.

Thus, a suite that stays green because it lacks meaningful assertions is **not** a stable suite. Conversely, a suite turning red whenever a helper is renamed despite producing the right outputs does not help a team change code safely.

We can state the goal as:

> **Tests should be sensitive to changes in behavior, yet insensitive to structural changes that do not affect the contract.**

### What Counts as Behavior?

Behavior is more than return values. Depending on the API contract, it can include:

| Observable Aspect | Example Worth Protecting | Usually Need Not Pin |
| --- | --- | --- |
| Return values | Amount due, eligibility, search results | Number of private methods used to compute it |
| Contracted errors | Invalid input rejected; business error has clear type | How many helper frames appear in a stack trace |
| Side effects | An order saved once; no email sent on failed transaction | Local variable names or call order of pure helpers |
| State and consistency | No negative inventory, no double charges | Internal collection type if results are equivalent |
| Constrained time/resources | Meeting defined latency or quota budgets | Exact nanosecond duration of one unit test run |

Not every internal call is "invisible." If persisting data before emitting an event determines consistency, that ordering can be critical behavior. The question to ask is **what callers have a right to expect**, not "what can be mocked."

## 3. Why Do Tests Become Brittle?

A **brittle test** fails due to changes unrelated to the outcome being protected, or requires heavy edits whenever code organization improves.

Common symptoms:

- Tests invoke private methods directly via reflection instead of verifying behavior through a meaningful API.
- Tests force a method to invoke helpers in one specific order when the contract only promises the final result.
- Tests assert exact log phrasing, exception message prose, or unpublished internal JSON structure.
- Tests call `LocalDate.now()` or `Instant.now()` directly assuming dates do not change; outcomes break across midnights, time zones, or CI machines.
- Tests rely on `HashMap`/`HashSet` iteration order when no ordering contract exists.
- Tests share databases, files, or mutable static fields without isolation, creating order dependencies.
- Tests hit flaky live network services in every unit test and mistake environment glitches for algorithm bugs.

### An Overly Implementation-Coupled Pattern

Suppose a service has `calculate()` and internally calls `loadDefaults()`, `normalize()`, and `selectRule()`. If a unit test only verifies "`normalize()` was called once" without checking the outcome, merging or removing `normalize()` makes the test red **even when the business contract holds**.

Not all interaction tests are bad: when the requirement is "send only one payment command" or "never call the partner on invalid requests," **call count at the side-effect boundary is critical behavior**. Distinguish business interactions from implementation helper sequences.

## 4. Java 17 Example: Protecting Behavior Before Splitting Structure

Suppose a store defines return eligibility rules:

- Delivery date and return request date are valid non-null `LocalDate` values.
- Item is **unused** and requested **from delivery date through the 30th day** → eligible.
- If request date is **before delivery date** or **after day 30** → ineligible.
- If item was already used → ineligible.
- We examine only **date and usage rules**, excluding non-returnable categories, receipts, or refund amounts.

This illustrates a **30-day inclusive-endpoint policy**: delivery day has `0` days elapsed; day 30 is still accepted. All dates are calendar dates under an agreed policy; multi-timezone or exact-hour problems would require a different contract.

### 4.1. Pre-Refactor Version

```java
// ReturnEligibility.java - initial version
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Objects;

public final class ReturnEligibility {
    private ReturnEligibility() {}

    public static boolean isEligible(
            LocalDate deliveredOn,
            LocalDate requestedOn,
            boolean used) {
        Objects.requireNonNull(deliveredOn, "deliveredOn");
        Objects.requireNonNull(requestedOn, "requestedOn");

        if (used) {
            return false;
        }

        long elapsedDays =
                ChronoUnit.DAYS.between(deliveredOn, requestedOn);
        return elapsedDays >= 0 && elapsedDays <= 30;
    }
}
```

This method implements the rule accurately, yet as more deadline policies emerge, the team may want to encapsulate date-range checks in a dedicated type. That is a **code organization reason**, not a change to return policy.

### 4.2. Writing Tests Against the Public Contract

Rather than inspecting how `elapsedDays` is computed or calling a separate helper, tests invoke `ReturnEligibility.isEligible(...)` and assert outcomes across meaningful conditions.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.LocalDate;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class ReturnEligibilityTest {
    private static final LocalDate DELIVERED_ON =
            LocalDate.of(2026, 1, 1);

    static Stream<Arguments> returnCases() {
        return Stream.of(
                Arguments.of("2025-12-31", false, false), // before delivery
                Arguments.of("2026-01-01", false, true),  // day 0
                Arguments.of("2026-01-15", false, true),
                Arguments.of("2026-01-31", false, true),  // day 30
                Arguments.of("2026-02-01", false, false), // day 31
                Arguments.of("2026-01-15", true, false)   // used
        );
    }

    @ParameterizedTest
    @MethodSource("returnCases")
    void followsReturnPolicy(
            String requestDate, boolean used, boolean expected) {
        boolean result = ReturnEligibility.isEligible(
                DELIVERED_ON, LocalDate.parse(requestDate), used);
        assertEquals(expected, result);
    }

    @Test
    void rejectsNullDatesAccordingToContract() {
        assertThrows(NullPointerException.class,
                () -> ReturnEligibility.isEligible(
                        null, DELIVERED_ON, false));
        assertThrows(NullPointerException.class,
                () -> ReturnEligibility.isEligible(
                        DELIVERED_ON, null, true));
    }
}
```

These tests guard **boundaries** and conditions distinguishing the policy. If a refactor accidentally replaces `<= 30` with `< 30`, the day-30 case catches it. If the before-delivery check is dropped, `2025-12-31` catches it.

Note: dates, expected values, and `null` rejection are declared explicitly before modifying code. If those expectations were not confirmed against requirements, tests could **freeze a wrong assumption**. Tests guard agreed specifications; they do not manufacture correctness for a spec.

### 4.3. Post-Refactor Version: Extracting a Date-Window Type

This is a **replacement version** for `ReturnEligibility` above, not a second class added alongside the old one.

```java
// ReturnEligibility.java - post-refactor version
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Objects;

public final class ReturnEligibility {
    private ReturnEligibility() {}

    public static boolean isEligible(
            LocalDate deliveredOn,
            LocalDate requestedOn,
            boolean used) {
        Objects.requireNonNull(deliveredOn, "deliveredOn");
        Objects.requireNonNull(requestedOn, "requestedOn");

        if (used) {
            return false;
        }

        ReturnWindow window = new ReturnWindow(deliveredOn, 30);
        return window.contains(requestedOn);
    }

    private record ReturnWindow(LocalDate startsOn, int allowedDays) {
        private ReturnWindow {
            Objects.requireNonNull(startsOn, "startsOn");
            if (allowedDays < 0) {
                throw new IllegalArgumentException(
                        "allowedDays must not be negative");
            }
        }

        boolean contains(LocalDate candidate) {
            Objects.requireNonNull(candidate, "candidate");
            long elapsedDays =
                    ChronoUnit.DAYS.between(startsOn, candidate);
            return elapsedDays >= 0 && elapsedDays <= allowedDays;
        }
    }
}
```

**What changed?** The rule "a date lies within a bounded period" moved into `ReturnWindow`, keeping the caller focused on *unused item* and *within window*. In a problem with a single small policy, extracting this type might not be necessary yet; the example shows a refactor that **becomes practical** as code grows.

**What stayed the same?** The public method's name, parameters, results, and `null` handling remained identical; for valid dates, day 0 through day 30 behaves identically. The exact same test suite runs **with zero edits to tests**.

Watch true equivalence: we reused `ChronoUnit.DAYS.between` rather than hastily rewriting to `startsOn.plusDays(30)`. The latter could behave differently near extreme `LocalDate` limits due to date-range overflow. When claiming "no behavior change," verify contracted boundary values as well as ordinary inputs.

## 5. What Should Tests "Lock Down" Without Blocking Refactoring?

A test suite enabling safe refactoring places **assertions at the right contract level**:

| Should Stay Stable | Example | Why |
| --- | --- | --- |
| Output rules | Day 30 allowed, day 31 rejected | Business requirement, not implementation detail. |
| Data invariants | No negative amounts; reservations never exceed stock | Protects correctness. |
| Promised errors | `null` arguments rejected per API contract | Callers may depend on that behavior. |
| Critical side effects | Never send two payment calls for one idempotency key | External action counts matter. |
| Constrained performance properties | Meets resource budgets or SLOs in suitable benchmarks | May be a non-functional obligation. |

| Avoid Locking Unless Contracted | Example Causing Brittle Tests | Alternative |
| --- | --- | --- |
| Helper names and call counts | Asserting `calculateDays()` called once | Assert boundary outcomes via public API. |
| Internal collection choices | Asserting `HashMap` over `TreeMap` | Assert contents, or order only when order matters. |
| Exact log prose | Exact whitespace matching on debug messages | Assert stable events or error codes if contracted. |
| Concrete objects instantiated internally | Mocking helper constructor just to prove instantiation | Inject dependencies where real variation exists. |
| Exact unit-test execution time | `assertTrue(elapsedNanos < 1000)` | Separate benchmarks or perf tests with appropriate thresholds. |

Another mistake is **checking only final return values while ignoring important side effects**. For a payment API, returning "success" is insufficient if it sent two charge requests. Hence test coverage must track the **full contract**, not just one value.

## 6. Fakes, Mocks, and Spies: Using the Right Level

To keep tests independent of networks or databases, we often replace external dependencies with test-controlled components.

| Tool Type | How It Works | When Suitable | Risk |
| --- | --- | --- | --- |
| **Fake** | Simplified working implementation, e.g. in-memory data store | Need to verify logic interacting with an external port | Fakes may miss real DB/service constraints. |
| **Stub** | Returns predefined values or errors | Need to force success/failure branches deterministically | Over-detailed stubs obscure test intent. |
| **Mock/spy** | Records or verifies interactions | When **boundary actions** belong to the contract, e.g. sending one notification | Verifying every helper call couples tests tightly to implementation. |

For example, with a notification service, a fake can record requests **emitted across the boundary**:

```java
import java.util.ArrayList;
import java.util.List;

interface NotificationGateway {
    void send(String recipientId, String message);
}

final class RecordingNotificationGateway
        implements NotificationGateway {
    final List<String> sentMessages = new ArrayList<>();

    @Override
    public void send(String recipientId, String message) {
        sentMessages.add(recipientId + ":" + message);
    }
}
```

In tests, if the requirement is *"when eligibility is rejected, send no notification,"* asserting `sentMessages` is empty is a meaningful behavioral check. Yet if a test asserts the service called private `formatMessage` before `validate` when nothing gets sent and the contract specifies no such order, the test locks down implementation details.

**Keep fakes simple and properly scoped.** Passing tests with a fake database do not replace integration tests for transactions, uniqueness, timeouts, or database concurrency behavior. When refactoring the persistence layer, those properties must be verified at the integration boundary.

## 7. Mastering Time, Randomness, and I/O for Test Stability

A test whose outcome changes with date/time, run order, or network is a **flaky test**: it does not consistently return the same result for the same code version and logic conditions. Flakiness erodes trust in red/green signals during refactoring.

### 7.1. Injecting a Clock Instead of Reading Real Time in Logic

If policy genuinely depends on "today" or "current instant," inject `Clock` from outside so tests can freeze time:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class TokenExpiry {
    private final Clock clock;

    public TokenExpiry(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isExpired(Instant expiresAt) {
        Objects.requireNonNull(expiresAt, "expiresAt");
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TokenExpiryTest {
    @Test
    void expiryIsDeterministicAtBoundary() {
        Instant now = Instant.parse("2026-11-16T10:00:00Z");
        var service = new TokenExpiry(Clock.fixed(now, ZoneOffset.UTC));

        assertTrue(service.isExpired(now));
        assertFalse(service.isExpired(now.plusSeconds(1)));
    }
}
```

The test never depends on when it runs. The invariant "token expires right at `expiresAt`" is also demonstrated at the boundary. `Clock` should be injected across appropriate boundaries rather than passing simulated real-time timestamps everywhere ad hoc.

### 7.2. Controlling Other Data Sources

- **Randomness:** use fixed seeds or substitutable generators in tests; state explicitly when non-determinism is part of the contract.
- **Database:** create isolated data; roll back or clean up after tests; never let later tests reuse earlier tests' state.
- **Files:** use temporary directories; ensure resources close; avoid personal machine paths.
- **Wait durations:** avoid `Thread.sleep(...)` assuming CI is fast; prefer conditional waits, bounded deadlines, or async test tools.
- **Concurrency:** verify invariants and race cases via controllable designs, yet do not assume running two threads once proves zero concurrency bugs remain.
- **Data ordering:** assert ordering only when guaranteed by the API, or sort deterministically inside the test.

These measures reduce "red due to environment" noise so teams can clearly spot refactoring regressions.

## 8. When Legacy Systems Lack Clear Specifications

In legacy code, much behavior exists without good documentation. Before refactoring, teams can write **characterization tests**: run existing code on representative data, record observed outputs or side effects, and use them to detect changes.

Yet **characterization tests do not prove old behavior is right**. For instance, legacy code allows returns on day 31 even though policy says 30 days; if tests lock in 31 days without checking requirements, refactoring preserves a bug.

A careful process:

1. **Gather known contracts:** requirements, user cases, API rules, error responses, and external dependencies.
2. **Record current behavior:** add tests for typical inputs, boundaries, and failure cases, marking unconfirmed expectations clearly.
3. **Classify expectations:** distinguish rules to preserve from accidental or suspected buggy behavior.
4. **Confirm with product owners:** do not silently "fix" suspicious behavior inside a pure refactoring PR.
5. **Refactor incrementally:** retain tests for confirmed contracts; separate bug-fix or requirement-change decisions for clearer review.

### Comparing Two Implementations on Identical Inputs

When substantially changing an algorithm or logic layout, you can use **differential testing**: feed identical inputs to old and new versions, then compare results and relevant side effects. For example, on `ReturnEligibility`, generate dates before, inside, and after the 30-day window across both `used = true` and `used = false`.

Matching outputs across all tested inputs gives **supporting evidence** that the refactor preserved behavior within that range, though not mathematical proof for all inputs. If both versions share a bug relative to the spec, the comparison still passes. Independent requirement-based tests remain essential.

## 9. Distinguishing Refactoring from Requirement Changes

**Pure refactoring:** contract remains unchanged, e.g., moving date comparisons from a large method into a `ReturnWindow` type. Contract-level tests should stay unchanged.

**Fixing a known bug:** fixing a wrong day-30 boundary or improper negative-input handling. Here the **correct business expectation** is the source of truth; if an old test asserted buggy behavior, update the test with requirement evidence and a regression case.

**Feature change:** the store changes the return window from 30 days to 14 days, or switches from calendar days to exact timestamps. This is an approved behavior change: related tests **must change**. Never call it a refactor to obscure scope of impact.

| Change Type | What Should Contract-Level Tests Do? | What to Review |
| --- | --- | --- |
| Extract method, rename local variable, move helper | Stay unchanged and stay green | No unintended behavior change. |
| Swap to an equivalent algorithm | Stay unchanged; optionally add boundary/differential checks | Outcomes, errors, side effects, resource cost. |
| Fix bug in legacy behavior | Add or correct wrong expectations per spec | Evidence of right contract and blast radius. |
| Change 30-day policy to 14 days | Update affected test cases | Update code, docs, and affected callers. |
| Change public API or contracted error types | Check compatibility; tests may need updates | How callers depend on the old contract. |

**Never edit tests merely to make the pipeline green** after code changes. Every assertion edit should answer: "which requirement changed, and why is the new result what callers are entitled to expect?"

## 10. Refactoring Process with Tests as a Safety Net

A practical workflow for small-to-medium changes:

1. **Scope the contract to preserve:** inputs, outputs, errors, side effects, boundaries, invariants, and critical performance bounds.
2. **Run a baseline:** know whether related tests are green or already failing; if already red, note root causes instead of blaming the refactor.
3. **Add missing behavior tests:** focus on error-prone areas, especially boundary values and failure paths. Do not write tests around the future structure you plan to introduce.
4. **Make small incremental edits:** extract methods, rename, or move responsibilities piece by piece; favor independently verifiable steps.
5. **Rerun relevant tests:** unit tests first, then needed integration/contract tests, plus regression checks for shared callers.
6. **Review the diff:** confirm no unintended outcome or side-effect changes; avoid mixing refactoring with business logic changes in one hard-to-follow commit.
7. **Remove implementation-coupled assertions once identified:** replace helper assertions with behavior assertions, ensuring new tests preserve necessary protection.
8. **Measure non-functional impact:** if changing algorithms, I/O, or concurrency models, verify performance and reliability in suitable environments rather than relying solely on unit tests.

Decision flowchart when a test fails:

```mermaid
flowchart TD
    A[Test fails after refactor] --> B{Was contract change approved?}
    B -->|Yes| C[Update spec and test expectations for new behavior]
    B -->|No| D{Did observable behavior change?}
    D -->|Yes| E[Restore prior behavior or fix refactor bug]
    D -->|No| F[Is test locking implementation details?]
    F -->|Yes| G[Rewrite assertion around contract, keeping protective intent]
    F -->|No| H[Investigate environment, test data, flakiness]
```

Do not apply the flowchart mechanically: sometimes a failing test reveals an underspecified contract. Confirm semantics before modifying code or tests.

## 11. Evaluating Test Suite Quality: Low Implementation Coupling Yet Trustworthy

No single metric captures full testability:

| Signal | What Can Be Inferred | What Cannot Be Concluded |
| --- | --- | --- |
| Line/branch coverage | Which code lines executed during tests | Whether assertions match business rules or catch bugs. |
| Mutation testing | Whether tests catch selected simulated faults | Whether all real defects or risks are covered. |
| Flaky rate | How often tests fail inconsistently on the same code | Whether non-flaky tests check the right contract. |
| Execution time | Cost of getting feedback on code edits | Whether fast tests include sufficient integration or boundary coverage. |
| Test churn during refactoring | Likelihood tests are coupled to structure | Whether edits were unneeded; contract changes may be valid. |
| Bug fix speed and regressions | Signal of safe modifiability over time | That tests alone explain it; process and requirements matter too. |

A well-designed test suite spans layers:

- **Unit tests:** verify pure rules, invariants, and boundary cases with deterministic inputs; fast and minimally environment-dependent.
- **Integration tests:** verify real communication with databases, frameworks, files, or services where fakes fall short.
- **Contract tests:** protect expectations between API consumers and providers, especially when payloads, error codes, or protocols evolve.
- **End-to-end tests:** prove critical user journeys work across components, though typically costlier and more environment-sensitive.

During internal refactoring, most business unit tests should stay intact; boundary tests catch unexpected communication changes. Not every implementation detail warrants its own test.

## 12. Misconceptions to Avoid

**"Tests mirroring code line-for-line are best."** If tests mirror every implementation line, both code and tests can share the same flawed assumption. Tests are most valuable when expectations derive from an independent contract.

**"Every mock interaction is an internal detail."** Sending exactly one payment command or sending no email on rejected transactions is critical behavior. Verify meaningful boundary impacts, not every helper call.

**"If tests turn red during refactoring, just fix the tests."** First check whether behavior changed, which expectation is valid, and whether the test caught a real bug.

**"Unmodified tests are absolute proof of unchanged behavior."** Tests protect only the cases and properties they assert; uncovered edge inputs, concurrency bugs, or integration issues may still exist.

**"100% coverage suffices for safe refactoring."** You can execute every line without asserting meaningful outputs. Assertion quality and test-case selection matter far more than chasing one number.

**"Every dependency must be mocked."** Blanket mocking ties tests to call structure. Pure rules need only inputs/outputs; mock or fake only at boundaries involving I/O, clocks, randomness, or clear external responsibilities.

**"Use old tests to preserve all legacy behavior."** Some legacy behaviors are bugs. Confirm requirements before treating them as contracts to preserve.

## 13. Self-Check Questions

**Question 1.** You extract `private calculateDays()` into `ReturnWindow.contains()`. Tests calling the public API stay green, yet a test using reflection to invoke `calculateDays()` turns red. What must you check before editing the test?

**Question 2.** A test confirms "used items are ineligible for return" but lacks a day-30 case. When switching `<= 30` to `< 30`, will the suite reliably catch the bug?

**Question 3.** A payment service was refactored into three classes. A unit test verifying helper call count increased from one to two fails. Is this a behavior change? What should be verified at the payment boundary?

**Question 4.** A token-expiration test calls `Instant.now()` directly and occasionally fails on CI. How would you change the design or test setup?

**Question 5.** During refactoring, the team discovers legacy code permits returns on day 31. Official docs state "maximum 30 days." Should you keep a day-31 test expecting `true` just to ensure the refactor preserves behavior?

**Hints:** (1) Check whether the helper belongs to the contract; if it is an implementation detail, switch to testing public behavior while keeping meaningful boundary cases. (2) No; add day-30 and day-31 cases. (3) Not necessarily; verify the charge command at the boundary is issued the right number of times with valid outcomes/effects. (4) Inject `Clock` or pass the instant from outside, using `Clock.fixed` for deterministic tests. (5) Do not preserve bugs blindly: confirm the spec, add regression tests for the right policy, and separate bug-fix decisions from pure refactoring if possible.

## 14. Takeaways

**Keeping tests stable during refactoring** means anchoring trust in **contracts and observable behavior**, not individual implementation details. Tests must be strong enough to catch regressions in edge cases and critical side effects, yet avoid breaking simply from renaming helpers or reorganizing responsibilities. Use deterministic data, isolate unstable dependencies, verify error paths, and confirm requirements before editing assertions. As a result, source code becomes **clearer to understand, safer to change, and consistently trustworthy after every refactor**.
