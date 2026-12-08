# Preparing Evidence Before Changing Code

> **Chapter:** Refactoring  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and easy to change.

A developer sees a long fee calculation method with many `if` branches and several unnamed constants. They want to extract methods to make it easier to read and test. After editing, all code compiles and a few tests stay green, yet some orders right at the free-shipping threshold are priced differently than before. Is that a business change or a bug introduced by refactoring? Does anyone know what the old behavior and the right requirements actually are?

**Refactoring** means improving internal structure without **intentionally changing observable behavior** under a defined contract. To have grounds to claim a refactoring is safe, a team must prepare **evidence before editing code**: what the code currently does, what external observers can see, which invariants and error paths must hold, which tests can detect deviations, and what remains uncertain.

Crucially, **current behavior is not necessarily right behavior**. A test describing how software currently operates can be very helpful for catching unintended changes, yet it does not automatically prove the business should work that way. You must distinguish **characterization tests** (tests recording current behavior), **regression tests** (protecting accepted behavior), and **requirements/contracts** (the source defining desired behavior).

After this lesson, you will be able to:

- Define refactoring boundaries and behaviors to preserve before modifying code.
- Gather a reliable baseline: code version, build/test results, boundary inputs, API contracts, state, and side effects.
- Write Java/JUnit 5 characterization tests capable of detecting unintended changes.
- Distinguish recording a pre-existing bug from intentionally keeping that bug forever.
- Plan small refactorings, check before/after, and identify remaining evidence gaps.

## 1. Why Must You Have Evidence Before Refactoring?

Renaming a local variable may carry low risk. Yet "splitting a long method" can inadvertently:

- Change `null`-check order and cause a `NullPointerException` in scenarios previously handled.
- Change `>` to `>=` and alter results at boundary values.
- Drop an exception or turn a query error into an empty list.
- Execute a data write or emit an event more than once.
- Change element return order, money rounding timing, or state update timing.
- Move part of the code to another thread, changing ordering and consistency.
- Alter how configuration, clocks, or default locales are resolved, making output environment-dependent.

These discrepancies can go unnoticed if a team only checks whether the diff looks cleaner.

**Pre-change evidence** clarifies three distinct questions:

| Question | Required Evidence | Conclusion Not Yet Permitted |
| --- | --- | --- |
| **What does the code currently do?** | Characterization tests, controlled logs, input/output examples, current run results | Observed behavior is definitely business-correct |
| **What must the code do?** | API contracts, business requirements, data rules, approved decisions | Green tests mean all requirements are protected |
| **Did the edit keep what must be kept?** | Before/after comparison under same conditions, regression tests, integration tests | No difference in a few tests means zero remaining risk |

Refactoring usually adds no new features. Even so, changing structure can touch rarely executed paths. Preparing evidence helps align change strategy with **risk and scope**, rather than relying on intuition alone.

## 2. Define Scope and Contract Before Reading Line by Line

Start from the **boundaries observable by consumers**, not merely from the name of the function to edit.

For a Java business method, document:

| Aspect | Pre-Refactoring Question | Example |
| --- | --- | --- |
| **Inputs** | Valid domain, units, `null` values, preconditions? | Subtotal after discount non-negative, unit VND |
| **Outputs** | Type, meaning, empty cases, ordering? | Quote total including shipping fee |
| **Exceptions** | When are errors thrown; what type and cause? | Negative input rejected; addition overflow throws error |
| **Side effects** | DB writes, events emitted, cache updates? | Creating order may save record and send notification |
| **Execution order** | Does order of writes or condition checks matter? | Check permissions before exposing data |
| **State** | Are there invariants or state transitions to keep? | Paid order cannot revert to uncreated state |
| **Repeatability** | Can it be retried after failure or run concurrently? | Payment requests need proper idempotency |
| **Compatibility** | Are there callers, DTOs, schemas, or other versions? | Public API has un-upgraded clients |
| **Non-functional** | Significant response time, resource, or security constraints? | Processing time limit for uploaded files |

Not every small refactoring requires a long table. Yet **preparation must be commensurate with risk**: editing monetary calculations, authorization, or payment state demands more caution than formatting pure code.

### 2.1. Draw the Impact Boundary

```mermaid
flowchart LR
    C["API Caller"] --> S["Component to be refactored"]
    S --> D["Data store"]
    S --> E["External service"]
    S --> A["Audit / events"]
    T["Contract tests"] -.-> S
    I["Integration tests"] -.-> C
```

The diagram reminds us that a change inside `S` can affect commitments to callers **and** side effects downstream to `D`, `E`, `A`. Method name and return type describe only part of the behavioral surface.

### 2.2. Classify What Must Be Kept vs. What Needs Verification

Create a short list:

- **Must preserve:** confirmed contractual rules, e.g., orders with locked fees must not be recalculated.
- **Observed, correctness uncertain:** legacy code behavior at boundary values missing from docs.
- **Intentionally changing:** bug fix or new rule, needing separate description and testing.
- **Out of scope:** database schema, UI, or performance changes outside the current refactoring goal.

This classification prevents an existing bug from accidentally being treated as a "must-keep invariant" just because a test recorded it.

## 3. Establish a Reproducible Baseline

A **baseline** is the reference point of pre-change state. A useful baseline must tie to the exact version, runtime conditions, and comparable results.

| Information | Why Needed? |
| --- | --- |
| Commit or build identifier | Know the exact code before refactoring |
| JDK, library, plugin versions, and config | Avoid confusing environment changes with code changes |
| Which tests ran and their results | Do not claim the entire suite passed if only one class ran |
| Pre-existing test failures or flaky tests | Avoid blaming old failures on refactoring |
| Representative inputs and boundary values | Basis to compare critical branches |
| Schema/data/timezone/locale where relevant | Outputs may depend on environment |
| Static analysis/coverage warnings when used | Know before/after observation scope, not just raw counts |
| Constraints lacking evidence | Avoid overclaiming when a path has not been checked |

**Do not hide a red baseline.** If the original suite already had two failing tests, document their causes and scope; you cannot use "still two red tests after refactoring" as sufficient proof of no regressions. The two red tests could have switched causes while a new bug appeared elsewhere.

For software using production data, prefer **synthetic data or data properly sanitized for privacy**. Do not copy credentials, payment details, or sensitive user data into test fixtures just to get "realistic" examples.

### 3.1. Do Not Use Flaky Tests as Reliable Milestones

If a test depends on `Instant.now()`, network ports, or singleton state mutated by another test, outcomes can flip randomly between runs. Before using them as refactoring evidence, stabilize time, isolate data, or control dependencies.

Re-running a suite multiple times can **detect** unstable tests, yet it does not prove all race conditions are gone. When time is limited, document which checks are missing.

## 4. Running Example: An Under-Specified Quote Calculation

Suppose an illustrative system has this policy:

- Standard shipping fee **30,000 VND** below the free threshold.
- Express shipping fee **50,000 VND**, ineligible for free standard shipping.
- **Desired policy:** discounted merchandise subtotal **500,000 VND and above** gets free standard shipping.
- Negative input is invalid; totals are represented as `long` VND.
- The calculation method writes no data and makes no network calls.

The numbers are **hypothetical for this lesson**, not rules of a real application.

### 4.1. Current Code Has a Discrepancy at the Threshold

```java
// LegacyShippingQuote.java — BEFORE refactoring version
public final class LegacyShippingQuote {
    public long quoteTotalVnd(
            long subtotalAfterDiscountVnd,
            boolean express) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        if (express) {
            return Math.addExact(subtotalAfterDiscountVnd, 50_000L);
        }
        if (subtotalAfterDiscountVnd > 500_000L) {
            return subtotalAfterDiscountVnd;
        }
        return Math.addExact(subtotalAfterDiscountVnd, 30_000L);
    }
}
```

This snippet exhibits the following **observable** behaviors:

1. Negative subtotal throws `IllegalArgumentException` before fee calculation.
2. Express shipping adds 50,000 VND.
3. Standard shipping is free only when subtotal is **strictly greater than** 500,000 VND.
4. Uses `Math.addExact(...)`; if adding the fee overflows `long`, the method throws `ArithmeticException` instead of returning an overflowed value.
5. No repository or HTTP calls exist in this illustrative snippet.

Point 3 **differs from the desired requirement**: at exactly 500,000 VND, current code still adds 30,000 VND. If you extract a function and change `>` to `>=` at the same time, how does a reviewer know which part is behavior-preserving refactoring and which is a business bug fix?

**Safe approach:** record existing behavior, verify the right rule with responsible stakeholders, and then separate structural edits from contract changes.

## 5. Characterization Tests: Recording What Code Currently Does

A *characterization test* is used to **describe what existing code currently does**, especially when legacy code lacks specs or tests. It is an evidence-gathering technique, **not a way to certify that every current behavior should remain forever**.

For `LegacyShippingQuote`, you can write the following JUnit 5 suite before modifying code:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class LegacyShippingQuoteCharacterizationTest {
    private final LegacyShippingQuote quote = new LegacyShippingQuote();

    @Test
    void belowThresholdCurrentlyPaysStandardFee() {
        assertEquals(529_999L, quote.quoteTotalVnd(499_999L, false));
    }

    @Test
    void atThresholdCurrentlyPaysStandardFee() {
        // Evidence of OLD behavior; needs cross-checking with requirements.
        assertEquals(530_000L, quote.quoteTotalVnd(500_000L, false));
    }

    @Test
    void aboveThresholdCurrentlyGetsFreeStandardShipping() {
        assertEquals(500_001L, quote.quoteTotalVnd(500_001L, false));
    }

    @Test
    void expressShippingCurrentlyChargesItsOwnFee() {
        assertEquals(550_000L, quote.quoteTotalVnd(500_000L, true));
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> quote.quoteTotalVnd(-1L, false));
    }

    @Test
    void arithmeticOverflowIsRejected() {
        assertThrows(ArithmeticException.class,
                () -> quote.quoteTotalVnd(Long.MAX_VALUE, true));
    }
}
```

The test names include **Currently** or comments noting **OLD behavior** so they do not imply charging at the exact threshold is a business requirement. The suite tells us:

- On the listed inputs, current code yields the corresponding outputs.
- When refactoring changes only structure, any value or exception discrepancy on these cases will be caught.
- You still need to investigate **why** an output exists and whether it meets requirements.

### 5.1. Do Not "Freeze" Old Bugs Indefinitely

If the specification confirms "500,000 VND and above", `atThresholdCurrentlyPaysStandardFee` serves as an **investigation record** for the existing bug. It can be used during the behavior-preserving refactoring phase, yet when fixing the bug intentionally, you must **update the expectation** and rename it accordingly:

```java
@Test
void standardShippingIsFreeExactlyAtThreshold() {
    // DESIRED business test, used after fixing the condition.
    assertEquals(500_000L,
            new LegacyShippingQuote().quoteTotalVnd(500_000L, false));
}
```

Two tests on the same input with **conflicting** expectations must not simultaneously serve as acceptance tests for one product version. Track the decision trail via issues, commits, or changelogs; update the test suite when transitioning from **recording current behavior** to **protecting approved new behavior**.

### 5.2. Assertions in Tests Must Be Meaningful

The following test provides very little evidence:

```java
@Test
void quoteDoesNotThrowForAnOrdinaryAmount() {
    new LegacyShippingQuote().quoteTotalVnd(600_000L, false);
}
```

It only indirectly confirms the call did not throw an exception. If the function silently returns 0, it stays green. A good characterization test must record **meaningful values or side effects**, not merely execute a code path.

## 6. Refactor Step by Step, Preserving Observed Behavior

Once tests are in place, you can extract the fee calculation logic into its own method while **not yet changing the boundary condition**.

```java
// LegacyShippingQuote.java — AFTER structural refactoring version.
// This is a replacement version, not placed alongside the old class.
public final class LegacyShippingQuote {
    private static final long STANDARD_FEE_VND = 30_000L;
    private static final long EXPRESS_FEE_VND = 50_000L;
    private static final long FREE_STANDARD_THRESHOLD_VND = 500_000L;

    public long quoteTotalVnd(
            long subtotalAfterDiscountVnd,
            boolean express) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        long feeVnd = calculateFeeVnd(subtotalAfterDiscountVnd, express);
        return Math.addExact(subtotalAfterDiscountVnd, feeVnd);
    }

    private static long calculateFeeVnd(long subtotalVnd, boolean express) {
        if (express) {
            return EXPRESS_FEE_VND;
        }
        return subtotalVnd > FREE_STANDARD_THRESHOLD_VND
                ? 0L
                : STANDARD_FEE_VND;
    }
}
```

Compared to the old version, this edit:

- Names the fee amounts and threshold.
- Extracts fee calculation into `calculateFeeVnd(...)`.
- Consolidates total addition in one place.
- **Keeps `>`**, preserving the old output at exactly 500,000 VND during the refactoring phase.
- Retains negative input validation and `Math.addExact(...)`.

Re-running the characterization tests against the refactored version helps spot differences in recorded cases. If all pass, you can say **the tested behaviors were preserved**, without claiming that **all behaviors across the entire input domain have been proven equivalent**.

### 6.1. The Business Bug-Fix Step Must Be Clearly Distinguished

After the policy owner confirms the right threshold is **500,000 VND and above**, edit:

```java
return subtotalVnd >= FREE_STANDARD_THRESHOLD_VND
        ? 0L
        : STANDARD_FEE_VND;
```

At this point, the output right at the threshold changes **intentionally** from 530,000 to 500,000 VND. This is a **bug fix**, not a behavior-preserving refactoring. You must update boundary tests to the new contract, examine pending quotes/orders, and clarify whether the policy affects historical data.

A reviewable change history might read:

```text
Commit A: Characterize and refactor quote calculation, preserving old behavior.
Commit B: Fix threshold condition from > to >= per specification,
          updating regression tests and related documentation.
```

Splitting into two exact commits is not mandatory in every scenario. However, **the intent and evidence of both change types must remain distinguishable**, especially in pricing, authorization, or sensitive data code.

## 7. Existing Tests, Characterization, and Oracles: Using the Right Evidence

A *test oracle* is the authority determining expected output. Depending on the goal, oracles come from different sources:

| Evidence Type | Where Do Expected Results Come From? | Best Suited For | Limitations |
| --- | --- | --- | --- |
| **Characterization test** | Observing the current version | Detecting unintended behavior changes when refactoring legacy code | May also record existing bugs |
| **Requirement-based regression test** | Business spec, confirmed contract | Protecting accepted behavior and bug fixes | Only covers designed cases |
| **Property-based test** | Invariants independent of implementation | Checking broad input domains with meaningful properties | Weak properties may miss discrepancies |
| **Golden master / snapshot** | Recorded reference output | Comparing large outputs hard to spell out assertion by assertion | Easily captures noise or buggy behavior |
| **Differential test** | Two implementations run on the same input | Finding differences between before and after versions | Does not tell which version is right |
| **Integration/contract test** | Inter-component contracts or real stored/read outcomes | Catching wiring, data, and side-effect mistakes | Can be slow, environment-dependent |

### 7.1. Avoid Oracles Based on the Code Under Test

Weak example:

```java
long expected = new LegacyShippingQuote()
        .quoteTotalVnd(500_000L, false);
long actual = new LegacyShippingQuote()
        .quoteTotalVnd(500_000L, false);
assertEquals(expected, actual);
```

This snippet calls the exact same algorithm on both sides. If both calls return a wrong result, the test still passes.

In characterization, a value like **530,000 VND** must be **recorded independently at baseline** (knowing it is current behavior), rather than calling the function under test each run to generate fresh expectations.

### 7.2. Never Update Snapshots Just to Turn Tests Green

If a snapshot changes after refactoring, ask:

1. Which logic caused the difference?
2. Is it an intentional change or out of scope?
3. What business meaning do the old and new values have?
4. Are volatile factors like timestamps, element ordering, or random IDs involved?

Only after understanding the diff should you update snapshots. Blindly accepting all machine-generated new snapshots can turn regressions into "standard behavior" with no review.

## 8. Gathering Evidence at Hard-to-See Points

For impure code, return values can stay right while side effects have changed. You must identify **observations beyond return values**.

### 8.1. Side Effects: Saving Data and Emitting Events

Suppose a use case has this contract:

```text
Creating a quote succeeds:
1. Compute total according to active policy.
2. Save exactly one quote record.
3. Only after saving succeeds, emit the "quote created" signal.

Fee calculation fails:
- Do not save a record.
- Do not emit a success signal.
```

Refactoring could swap the order of `save()` and `publish()`, or invoke an operation twice. To verify, use a recording fake in tests:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingEffects {
    private final List<String> events = new ArrayList<>();

    void saveQuote(String quoteId) {
        events.add("save:" + quoteId);
    }

    void publishCreated(String quoteId) {
        events.add("publish:" + quoteId);
    }

    List<String> events() {
        return List.copyOf(events);
    }
}
```

An orchestration test can assert the list:

```java
assertEquals(
        List.of("save:Q-1", "publish:Q-1"),
        effects.events());
```

This is an **illustration of observing side effects**: `RecordingEffects` is not a real database or message broker integration. Integration tests are still warranted when save/publish ordering must be guaranteed across systems that can fail independently.

### 8.2. Public APIs and Serialized Data

When restructuring classes, seemingly "internal" edits can affect:

- JSON field names if serializers rely on getters.
- Field types or order in data transfer contracts.
- Exception types or HTTP statuses when an error occurs.
- Mutability/immutability of returned objects.
- Collection ordering when the API promised order.
- Binary/source compatibility when a Java library is shared across modules.

Before refactoring, capture a few sample request/response payloads and key API contracts, or use suitable contract tests. **Do not rely on internal framework structure as a contract if the application never published it as such**.

### 8.3. Databases and State Transitions

For data-mutating code:

| What to Record | Example |
| --- | --- |
| Preconditions | Order is in `DRAFT` status, unlocked |
| Changed data | Status becomes `CONFIRMED`, locked fee unchanged |
| Data that must stay unchanged | Do not alter totals of other orders |
| Failure behavior | If validation fails, do not partially write data |
| Concurrency | Two confirmation requests do not create two payment records |

Transactions, rollbacks, and idempotency must be evaluated against real infrastructure. Unit tests with in-memory fakes cannot prove a database exhibits the same atomicity or isolation.

## 9. Making External Dependencies Controllable in Tests

Refactoring code that relies on clocks, randomness, filesystems, or networks is hard to evaluate if inputs are unstable.

### 9.1. Example With an Explicitly Passed Clock

Suppose an offer policy expires at an `Instant`:

```java
// OfferEligibility.java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class OfferEligibility {
    private final Clock clock;

    public OfferEligibility(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    public boolean isActiveUntil(Instant expiresAt) {
        Objects.requireNonNull(expiresAt, "expiresAt");
        return Instant.now(clock).isBefore(expiresAt);
    }
}
```

In tests, use `Clock.fixed(...)`:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class OfferEligibilityTest {
    private static final Instant NOW =
            Instant.parse("2026-01-01T10:00:00Z");

    @Test
    void offerIsActiveBeforeExpiry() {
        OfferEligibility eligibility = new OfferEligibility(
                Clock.fixed(NOW, ZoneOffset.UTC));

        assertTrue(eligibility.isActiveUntil(NOW.plusSeconds(1)));
    }

    @Test
    void offerHasExpiredAtExactExpiry() {
        OfferEligibility eligibility = new OfferEligibility(
                Clock.fixed(NOW, ZoneOffset.UTC));

        assertFalse(eligibility.isActiveUntil(NOW));
    }
}
```

This **isolates the time source**, allowing tests to re-run under identical conditions. However, if legacy code used real system time, switching to an injected `Clock` is itself a structural change requiring checks on the **production clock source** and expiration semantics.

### 9.2. When to Use Mocks, Fakes, or Real Execution?

| Dependency Type | Fast Evidence for Unit Tests | Supplementary Evidence When Risk Is High |
| --- | --- | --- |
| Clock | `Clock.fixed(...)` | Verify timezone and deployment config |
| Repository | Contract-compliant fake or mock | Integration test with real DB and transactions |
| HTTP client | Stub success/error/timeout responses | Contract tests and integration environment |
| Filesystem | Dedicated temporary test directory | Test permissions, sizes, real paths |
| Message broker | Fake recording emitted events | Test publish/consume, retries, duplicates, ordering as appropriate |

Do not mock everything. Over-mocking couples tests to **internal call ordering** outside the contract, making harmless refactoring difficult. Prefer verifying **meaningful outcomes at boundaries**; lock call order only when order is genuinely part of the commitment.

## 10. How Coverage, Mutation Testing, and Static Analysis Help

During preparation, know what current tests **see** and what they **leave uncovered**:

| Signal | Helpful For | Insufficient to Conclude |
| --- | --- | --- |
| **Line coverage** | Finding lines never executed by tests | That outputs and exceptions were properly asserted |
| **Branch coverage** | Finding untraversed branches | That boundary values and combined conditions are sufficient |
| **Mutation testing** | Checking if tests catch certain injected fault mutations | That all real-world bugs are caught |
| **Static analysis** | Finding suspicious patterns, nulls, resources, and structure | That zero warnings equals business correctness |
| **Contract review** | Confirming what must stay vs. what must be fixed | Automatically proving every execution path right |
| **Integration test** | Verifying collaborating components along selected paths | Guaranteeing all network/DB or concurrency conditions |

For example, a suite with only:

```java
assertEquals(600_000L,
        quote.quoteTotalVnd(600_000L, false));
```

will not detect changing `>` to `>=` in the example above. To expose the risk, add **499,999**, **500,000**, **500,001**; these cases say far more about the threshold than an overall coverage percentage.

**Do not use mutation score or warning count as the sole measure of refactoring readiness.** More important is whether tests protect the contract and high-impact failure paths.

## 11. Comparing Before and After Without Hiding Discrepancies

Once the baseline is ready, proceed with refactoring in small cycles:

```mermaid
flowchart TD
    A["Document contract and refactoring boundaries"] --> B["Baseline: code, environment, tests, data"]
    B --> C["Characterization / regression tests"]
    C --> D["Small structural change"]
    D --> E["Re-run relevant evidence"]
    E --> F{"Any discrepancy?"}
    F -->|None seen within tested scope| G["Review diff and take next step"]
    F -->|Yes| H["Classify: intentional, regression, or flaky test"]
    H --> I["Fix, separate bug fix, or update approved contract"]
    I --> E
    G --> J["Assess integration, remaining risks"]
```

### 11.1. State Clearly What "No Differences Seen" Covers

A good report:

> The refactoring was tested against six recorded quote cases, including negative input, overflow, and threshold; observed outputs did not change. HTTP environment and historical data were not tested yet.

An overstated report:

> Refactoring is completely safe because tests are green.

The difference lies in **evidence scope**. A test only establishes what it actually observed and verified.

### 11.2. Review Diffs by Intent

If a patch simultaneously moves logic, changes data structures, upgrades libraries, and alters business rules, reviewers must evaluate multiple causes at once. Consider separating:

1. Strengthening evidence (tests, baseline, contract clarification).
2. Behavior-preserving refactoring.
3. Separately described bug fixes or functional changes.
4. Integration/deployment changes if needed.

Separating them does not guarantee zero bugs, yet it helps **trace why results changed** and narrows investigation scope when a test fails.

## 12. When Comprehensive Pre-Refactoring Tests Cannot Be Written

In legacy systems, sometimes a method depends on DB, singletons, clocks, hardcoded files, or unavailable services. That is no excuse to declare "no evidence can be prepared".

Graduated strategies:

- **Characterization at a higher boundary:** call the API via integration tests with dedicated data; record observable outputs and state.
- **Build a small seam:** extract a time-fetching point or communication adapter to swap dependencies in tests. The seam itself must be reviewed and verified not to intentionally change behavior.
- **Add controlled logging:** log non-sensitive input cases/branch outcomes to understand execution paths, without relying on logs as the sole evidence.
- **Read and cross-check historical data:** inspect permitted sample transaction records, mindful of privacy and policy versions.
- **Limit refactoring scope:** if side effects cannot yet be verified, avoid bundling multiple high-risk edits at once.
- **Pair review or domain-expert review:** verify assumptions and untested behaviors.

What to avoid is using **a handful of mock-based unit tests** to conclude that distributed DB and queue operations are fully protected.

### 12.1. Accepting Gaps Must Be Transparent

If a path cannot be tested yet, explicitly document it:

```text
Refactoring scope: extract pure quote calculation.
Verified: boundary cases, exceptions, totals, checkout caller tests.
Not verified: batch notification flow in live environment.
Remaining risk: event emission ordering in batch flow might differ.
Mitigation: do not touch batch code in this round; schedule separate integration test.
```

This is an example of **risk documentation**, not an executed test report. Honest phrasing lets decision-makers see which parts are protected.

## 13. Common Mistakes When Preparing Evidence

### 13.1. "Legacy Code Has Run for Years, So Every Behavior Must Be Right"

Long-lived systems can harbor unencountered bugs or issues worked around manually by users. Characterization helps understand the status quo, yet it must be cross-checked against specs, data, and business needs.

### 13.2. "Generating a New Snapshot After Refactoring Is Enough"

If expectations are generated from the new version itself, tests can bake in regressions. Before changing code, establish a **reference baseline**; afterward, review differences.

### 13.3. "High Coverage Means Sufficient Evidence"

Coverage shows code was executed, not that assertions distinguish right from wrong outputs. Meaningful boundary cases or failure paths matter far more than an aggregate percentage.

### 13.4. "While Changing Structure, Might as Well Fix Every Bug Spotted"

Fixing bugs is good when justified, yet mixing multiple behavior changes into a refactoring makes evaluation difficult. Document bug fixes, new expectations, and tests distinguishing them from old behavior separately.

### 13.5. "Green Tests After Refactoring Prove Behavior Did Not Change"

You can only state **tested cases detected no discrepancies**. Untested paths, concurrency, historical data, and external dependencies can still pose risks.

### 13.6. "Mock Everything for Fast Tests and Call It a Day"

Mocks isolate logic units, yet they can bind tests to internal call details or miss real contract errors. Select unit/integration/contract test levels per risk path.

### 13.7. "Evidence Means Only Test Pass/Fail Counts"

For monetary calculations, inputs/outputs and exceptions matter; for operations with side effects, before/after state, call counts, atomicity, and failure reactions matter. **Evidence type must match behavior type**.

### 13.8. "Pre-Existing Failures Mean Any Red Test Can Be Ignored"

Pre-existing failures must be documented and classified. A refactoring introducing a new bug can hide among existing failures; when the baseline is unstable, shrink scope or add targeted checks.

## 14. Checklist Before Hitting Refactor

| Question | Minimum Needed |
| --- | --- |
| **What is the refactoring goal?** | One clear structural change, avoiding mixed features |
| **Where are behavioral boundaries?** | API, inputs, outputs, errors, and side effects |
| **What is confirmed as contract?** | Reliable specs / data units / boundary rules |
| **What is merely current behavior?** | Characterization tests or recorded observations, not assumed to be requirements |
| **Which version does the baseline tie to?** | Commit/build, configuration, and executed test results |
| **Are existing tests stable and properly scoped?** | Pre-change results recorded, without hiding flaky tests |
| **Are critical paths checked?** | Boundaries, invalid inputs, dependency errors, side-effect order when needed |
| **Are call sites and external boundaries tested?** | Not testing only the extracted class while ignoring how callers pass data |
| **Is sensitive data protected?** | Fixtures/test logs contain no secrets or unauthorized data |
| **Can before/after outputs be compared?** | Sample data, reviewed snapshots, or independent tests |
| **Is there a plan for discrepancies?** | Classify intentional bug fix, regression, baseline failure |
| **Are evidence gaps identified?** | Clearly state unverified risks |

If you can answer the key questions, the team has a stronger basis to reorganize code without losing the contract. **Not every technique is needed for every refactoring**: what matters is balancing preparation effort with risk level.

## 15. Applied Exercise

An application has this method:

```java
long calculateFinalPriceVnd(
        long originalPriceVnd,
        long discountVnd,
        boolean premiumCustomer) {

    long afterDiscount = originalPriceVnd - discountVnd;
    if (premiumCustomer && afterDiscount > 1_000_000L) {
        return afterDiscount - 20_000L;
    }
    return afterDiscount;
}
```

The team wants to refactor this into `DiscountPolicy` and `FinalPriceCalculator`. Current documentation only states: "Premium customers receive an extra **20,000 VND discount when the price after discount reaches at least 1,000,000 VND**". Handling of negative price/discount, discount exceeding price, subtraction overflow, and how locked invoice prices are stored is not yet specified.

Complete the following:

1. **Classify information:** what is current behavior, what is the desired requirement, and where is the contract missing? Specifically, does `>` match the phrase "reaches at least"?
2. **Build a baseline table:** for discounted inputs of **999,999**, **1,000,000**, **1,000,001 VND**, pick corresponding original prices and discounts; record current results for premium and non-premium.
3. Write **characterization tests** for the legacy code at the three boundary points and one unusual input case. Clearly mark which tests only record current behavior.
4. Write a **requirement-based regression test** for the premium case at exactly 1,000,000 VND; explain why this test may fail before the bug fix.
5. Identify **preconditions** still needing clarification: negative price, negative discount, discount exceeding price, overflow. Do not assume negative outputs are valid simply because current code returns `long`.
6. Propose two change steps: **refactoring preserving old behavior** and then **fixing threshold from `>` to `>=`** with separate evidence. State how to handle old characterization tests once the new rule is approved.
7. Suppose calling this method sits inside an order-saving and event-publishing flow. Point out what evidence on **side-effect ordering and count** must be recorded before moving code.
8. If historical invoice data must also be checked, why should you not call the current pricing policy to recalculate already charged prices?
9. Pick two supplementary metrics or techniques beyond "tests pass" to spot testing gaps. State the limitations of each.
10. Write a short, accurate refactoring report distinguishing **verified**, **intentionally changed**, and **unverified**.

**Hint:** a good solution does not need many frameworks. It needs to show reviewers **what grounds exist to keep old behavior, what grounds exist to change behavior per requirements, and which risk areas need further verification**.

## Key Takeaways

Before refactoring, prepare **evidence of current behavior and the contract to preserve**, not just a list of files to edit. Characterization tests help explore legacy code; regression tests protect confirmed requirements; baselines tied to versions and runtime conditions allow before/after comparison; integration tests and side-effect checks reveal risks beyond return values. **Refactoring is structural change without intentional behavior change; bug fixing is evidence-based behavior change.** Distinguishing both goals, recording gaps, and choosing suitable tests allow changing code in a controlled manner, rather than hoping cleaned-up code automatically turns out right.
