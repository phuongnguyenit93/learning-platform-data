# Testability and Verifiability

In the **Quality Dimensions** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine the attributes used to evaluate whether source code is **reliable, understandable, and easy to change**. Two attributes closely tied to this goal are **testability** and **verifiability**. When modifying a piece of code, the development team needs both to test its behavior and to have trustworthy evidence that the behavior meets stated requirements.

A program that runs does not mean it is correct; having many tests does not necessarily prove what needs to be proven either. Quality lies in designing behavior that is easy to observe, easy to construct test cases for, and backed by clear criteria for evaluating outcomes.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish testability, verifiability, and the activity of software testing.
2. Recognize source-code traits that make bugs hard to reproduce, isolate, or detect.
3. Redesign business logic for automated, repeatable testing with minimal environment dependency.
4. Translate requirements into verification criteria, test cases, and verification evidence.
5. Evaluate testing quality through multiple forms of evidence rather than looking only at code coverage percentage.

## 2. Two Related but Distinct Concepts

### 2.1. Testability

**Testability** is how easily you can set up input conditions, execute a part of the system, and observe results to detect deviations. It is an **attribute of the design and source code**, not the count of written tests.

For instance, a total-calculation function that only accepts order data and returns an amount is easier to test than a function that calculates totals while reading a database, fetching system time, calling a payment service, and sending email. With the first function, we control the inputs and know the exact expected output; with the second, many external factors can alter the outcome.

### 2.2. Verifiability

**Verifiability** is the degree to which **checkable evidence** can be established and gathered to conclude whether a product or part of a product meets predefined requirements, contracts, or rules.

To verify, you must know **correct by which criteria**. A requirement like "the system processes orders fast" is hard to verify because it does not say what "fast" means. A requirement like "at 200 requests/second load, 95th-percentile response time does not exceed 300 ms in a defined test environment" creates a measurable criterion to check against. This threshold is only an illustrative example; actual values must come from product requirements.

Activities providing verification evidence may include: code review, static analysis, automated tests, scripted manual testing, performance measurement, compatibility checks, and comparing logs/results against acceptance criteria.

### 2.3. Distinguishing Three Common Terms

| Term | Central question | Example |
| --- | --- | --- |
| **Testability** | Is it easy to set up conditions and observe behavior to spot bugs? | Can you test a coupon-expiration rule without waiting for the next day? |
| **Testing** | When running specific cases, does the actual result differ from expected? | Run a test with a coupon that expired yesterday and confirm rejection. |
| **Verifiability** | Can you produce evidence checkable against defined criteria? | Acceptance criteria state expiration is valid through end of day; a boundary-date test proves the rule matches the description. |

Software engineering also distinguishes **verification** (checking the product against specifications: "are we building the product right?") and **validation** (confirming the product meets actual user needs: "are we building the right product?"). Testing can support both; the two questions do not replace each other.

## 3. Characteristics That Make Source Code Testable

| Characteristic | Positive manifestation | Signs of difficulty |
| --- | --- | --- |
| **Observability** | Outputs, states, or events can be inspected through clear interfaces. | Function fails silently; bugs are only noticed by reading logs manually. |
| **Controllability** | Tests can supply data, time, configuration, and dependency responses. | Function reads the system clock directly, calls live APIs, or pulls random data. |
| **Isolation** | Business rules can be tested separately with dependencies replaced at boundaries. | Testing a single rule requires booting the whole system. |
| **Determinism** | Same inputs and controlled state produce the same result. | Tests pass intermittently due to execution order, timing, or background threads. |
| **Repeatability** | Bugs can be reproduced using recorded data and conditions. | Bug only occurs on one machine or once randomly. |
| **Diagnosability** | Error messages and assertions help pinpoint the cause. | Only receiving "test failed" without actual values. |

These characteristics reinforce one another. For example, making the system clock replaceable simultaneously gives **controllability** over test time, makes results **deterministic**, and makes failures **repeatable**.

### 3.1. Separating Business Logic from Side Effects

**Side effects** are actions affecting the outside world or shared state, such as writing to a database, making network calls, sending emails, or mutating global variables. Side effects are not inherently bad; many programs require them. Problems arise when they are mixed into calculation rules that could otherwise be tested independently.

A testable structure typically looks like this:

~~~text
Inputs from HTTP/DB/clock
            |
            v
      Transform to data
            |
            v
     Business rules      <-- tested in isolation
            |
            v
    Result / decision
            |
            v
  Write DB / call API / emit event  <-- integration tested at boundaries
~~~

We test core logic separately with direct inputs, while still needing integration tests to verify real connections work properly.

### 3.2. Clear Dependency Boundaries

A testable class typically receives what it depends on via constructor, parameters, or interfaces. For instance, a service that sends notifications can depend on a `NotificationSender` interface; unit tests supply a fake that records sent notifications, whereas the live program uses the real sender.

However, not every dependency needs an interface. For a small rule needing only "today's date," passing `LocalDate` into the function is usually simpler and clearer than building multiple abstraction layers.

## 4. Java Example: Testing a Coupon Expiration Rule

Suppose the business requirement is:

> A coupon is accepted if it is enabled, the order subtotal meets the minimum amount, and **the current date is not after the expiration date**. The coupon remains usable on the expiration date itself.

### 4.1. Harder-to-Test Version

~~~java
// Illustrative code: CouponRepository and Coupon are hypothetical system components.
class CheckoutService {
    boolean canApply(String code, int subtotalCents) {
        Coupon coupon = CouponRepository.findByCode(code);
        return coupon != null
                && coupon.enabled()
                && subtotalCents >= coupon.minimumCents()
                && !LocalDate.now().isAfter(coupon.expiresOn());
    }
}
~~~

A test trying to run this method must prepare data in the repository and depends on the executing machine's date. Tests for the "expiration date" scenario are hard to repeat because `LocalDate.now()` reads real time directly. Repository connection errors can also be mistaken for coupon-rule bugs.

### 4.2. Extracting the Rule into a Deterministic Component

~~~java
import java.time.LocalDate;
import java.util.Objects;

public final class CouponPolicy {
    public record Coupon(boolean enabled, int minimumCents, LocalDate expiresOn) {
        public Coupon {
            if (minimumCents < 0) {
                throw new IllegalArgumentException("minimumCents must be >= 0");
            }
            Objects.requireNonNull(expiresOn, "expiresOn");
        }
    }

    public boolean canApply(Coupon coupon, int subtotalCents, LocalDate today) {
        Objects.requireNonNull(today, "today");
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("subtotalCents must be >= 0");
        }

        return coupon != null
                && coupon.enabled()
                && subtotalCents >= coupon.minimumCents()
                && !today.isAfter(coupon.expiresOn());
    }
}
~~~

In this version:

- **Explicit inputs:** the coupon, order subtotal in smallest currency unit, and date under evaluation are all passed in.
- **No I/O dependencies:** no database, HTTP, or real clock needed to run the rule.
- **Clear contract boundaries:** `subtotalCents < 0` is invalid data signaled via exception; a missing coupon (`null`) means inapplicable.
- **Visible boundary case:** `!today.isAfter(expiresOn)` allows usage on the exact expiration date.

The assumption here is that the input date is already resolved in the business time zone. If the system serves multiple time zones, converting an instant into `LocalDate` must follow agreed time-zone rules and have dedicated tests.

### 4.3. Unit Testing with JUnit 5

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class CouponPolicyTest {
    private final CouponPolicy policy = new CouponPolicy();

    @Test
    void acceptsCouponOnExpiryDateAndAtMinimumAmount() {
        var coupon = new CouponPolicy.Coupon(
                true, 100_000, LocalDate.of(2026, 12, 31));

        assertTrue(policy.canApply(
                coupon, 100_000, LocalDate.of(2026, 12, 31)));
    }

    @Test
    void rejectsCouponAfterExpiryDate() {
        var coupon = new CouponPolicy.Coupon(
                true, 100_000, LocalDate.of(2026, 12, 31));

        assertFalse(policy.canApply(
                coupon, 100_000, LocalDate.of(2027, 1, 1)));
    }

    @Test
    void rejectsOrderBelowMinimumAmount() {
        var coupon = new CouponPolicy.Coupon(
                true, 100_000, LocalDate.of(2026, 12, 31));

        assertFalse(policy.canApply(
                coupon, 99_999, LocalDate.of(2026, 12, 1)));
    }

    @Test
    void rejectsDisabledCoupon() {
        var coupon = new CouponPolicy.Coupon(
                false, 100_000, LocalDate.of(2026, 12, 31));

        assertFalse(policy.canApply(
                coupon, 150_000, LocalDate.of(2026, 12, 1)));
    }

    @Test
    void rejectsMissingCoupon() {
        assertFalse(policy.canApply(
                null, 150_000, LocalDate.of(2026, 12, 1)));
    }

    @Test
    void rejectsNegativeOrderAmount() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.canApply(
                        null, -1, LocalDate.of(2026, 12, 1)));
    }
}
~~~

Tests construct their own data and dates without waiting for time to pass or connecting to external services. Alongside **testability**, the test names and assertions also give direct evidence of the rules being verified.

The Java snippet above uses `record` (Java 16+) and JUnit Jupiter APIs from JUnit 5. In a real project, place `CouponPolicy` and `CouponPolicyTest` in appropriate files and source sets, and declare the JUnit dependency in your build tool.

### 4.4. From Rules to a Test-Case Matrix

| Scenario | Order amount | Current date | Coupon status | Expected |
| --- | ---: | --- | --- | --- |
| Typical eligible case | 150,000 | Before expiry | Enabled | Accepted |
| Exact minimum threshold | 100,000 | Before expiry | Enabled | Accepted |
| Exact expiration date | 100,000 | Equal to expiry | Enabled | Accepted |
| One day past expiry | 100,000 | After expiry | Enabled | Rejected |
| One unit below minimum | 99,999 | Before expiry | Enabled | Rejected |
| Coupon disabled | 150,000 | Before expiry | Disabled | Rejected |
| Coupon missing | 150,000 | Before expiry | Non-existent | Rejected |
| Negative subtotal | -1 | Any valid date | Any | Invalid data error |

A matrix is useful because it forces test authors to think about **equivalence partitioning** (groups of inputs sharing the same behavior), **boundary values**, and abnormal paths. The numbers are examples for the described policy, not universal thresholds for every store.

## 5. Making Requirements Verifiable

Code testability pays off when requirements can be translated into acceptance criteria. A practical workflow:

1. **State an observable rule:** "The coupon remains valid on the expiration date itself."
2. **Identify data and conditions:** current date, applicable time zone, minimum threshold, coupon status.
3. **Define expected outcomes:** return `true`, `false`, or a specific contract error.
4. **Link criteria to test cases:** on expiration date, one day past expiration, amount at threshold, and one unit below threshold.
5. **Preserve evidence:** test results, code version, run configuration, and enough information to reproduce failures.

~~~mermaid
flowchart LR
    A["Business requirement"] --> B["Acceptance criteria"]
    B --> C["Test cases"]
    C --> D["Execute and observe"]
    D --> E["Verifiable evidence"]
    E --> F{"Meets criteria?"}
    F -->|Yes| G["Accept check result"]
    F -->|No| H["Investigate and fix deviation"]
    H --> C
~~~

Not every requirement is verified via unit tests. For example, load requirements need measurements in a defined environment; authorization requirements need access-control scenarios; data consistency requirements need integration tests or transaction checks. **The type of evidence must match the type of risk and requirement.**

### 5.1. Multiple Complementary Layers of Evidence

| Activity | What does it verify well? | Key limitation |
| --- | --- | --- |
| Compilation, type checking, static analysis | Syntax errors, type mismatches, certain bug patterns or coding rule violations. | Does not prove business rules are right. |
| Unit tests | Individual rules and branches under controlled conditions. | Does not confirm components wire together properly in real environments. |
| Integration tests | Interactions among app code, database, message broker, or APIs. | Usually slower and costlier to set up than unit tests. |
| Contract tests | Expectations at boundaries between components, like schemas and API behavior. | Does not replace full user-journey testing. |
| End-to-end tests | Complete user flows across multiple components. | Sensitive to environment, data, and external dependencies. |
| Reviews and specification cross-checks | Alignment with design intent, missing cases, risk reasoning. | Depends on spec quality and reviewers. |
| Scripted performance/security checks | Non-functional properties under defined measurement conditions. | Results only hold for the measured load, config, and scenario. |

Combine activities based on risk rather than forcing a single test type to answer every question.

## 6. Signs of Hard-to-Test Code and How to Improve It

### 6.1. Hard-Coded Environment Dependencies

**Sign:** a test requires an external API, real clock, uncontrolled environment variables, or a database pre-populated with special data.

**Improvement:** pass dependencies via interfaces or constructors; supply a controllable clock; initialize independent test data; separate core logic from I/O. When integration tests are needed, manage environments and data deliberately.

### 6.2. Shared State and Hidden Execution Order

**Sign:** a test passes in isolation but fails in the full suite; outcomes depend on which test ran earlier.

**Improvement:** avoid unnecessary mutable global variables; clean shared data; initialize isolated state per case; do not let tests share mutable resources unintentionally.

### 6.3. Unobservable Results

**Sign:** methods swallow exceptions, log instead of returning outcomes, or emit untrackable signals.

**Improvement:** use return values, result types, meaningful exceptions, or capturable events; assert on observable behavior. Avoid asserting on private implementation details when public behavior suffices to verify the requirement.

### 6.4. Flaky Tests

**Sign:** without code changes, the same test alternates between passing and failing; causes are typically timing, asynchrony, race conditions, data, or networking.

**Improvement:** remove arbitrary sleep waits, synchronize on real conditions, control randomness with seeds where appropriate, isolate resources, and capture failure diagnostics. Re-running tests can assist investigation, but does not fix the root cause.

### 6.5. Tests Tightly Coupled to Implementation Details

**Sign:** changing how methods are split or renaming private methods breaks many tests even though external behavior is unchanged.

**Improvement:** prioritize testing contracts and user-visible outcomes; verify internal interactions only when that interaction itself is the requirement to prove, e.g., "do not send a duplicate payment request."

## 7. Reading Test Metrics Accurately

### 7.1. Code Coverage Does Not Equal Verification Quality

**Code coverage** shows which lines or branches executed during a test run under the chosen measurement method. It helps uncover untested code areas, yet **cannot tell whether assertions are accurate and strong enough**.

For example, a test that simply calls `canApply(...)` without checking the return value still increases line coverage. Conversely, a focused group of tests covering key business boundaries can be worth far more than many tests repeating the same scenario. Branch coverage gives more information than line coverage in some cases, yet still is not complete proof of correctness.

### 7.2. Mutation Testing as a Complementary Signal

**Mutation testing** makes deliberate small changes to code (such as changing `>=` to `>`) and re-runs the test suite. If tests fail by catching the change, the mutant is "killed"; if tests still pass, we may be missing a test case or assertion.

For the discount rule, changing the "minimum threshold" condition from `>=` to `>` will be caught by the test right at `100_000`. However, a surviving mutant is not always a test gap: some mutants are behaviorally equivalent or fall outside the intended input domain.

### 7.3. Evaluating by Risk and Signal Quality

When evaluating a test suite, examine together:

- Are critical business requirements and boundaries covered by tests?
- Do assertions distinguish right outcomes from wrong ones?
- Can failures be re-run and reproduced in a consistent environment?
- Do failure outputs help identify the root cause?
- Do high-risk changes include appropriate integration, security, or performance checks?

No universal coverage percentage or test count automatically guarantees a reliable product.

## 8. Real-World Scenario: Fixing a Bug While Keeping Confidence in Changes

Suppose the team receives a report: *"A coupon expiring on Dec 31 cannot be applied on Dec 31 itself."* A verifiable approach:

1. **Confirm the rule:** the business requirement allows usage through the end of Dec 31 in the defined time zone.
2. **Reproduce the bug:** write a test with `today = expiresOn` and expect `true`.
3. **Isolate the cause:** check whether code used `today.isBefore(expiresOn)` (excluding the expiration date) or converted time zones wrongly.
4. **Fix and verify:** use a rule inclusive of the last day; run tests on, before, and after the expiration date.
5. **Verify at boundaries:** if date data arrives from HTTP or DB, check date parsing, time zones, and integration with the caller of `CouponPolicy`.
6. **Keep regression evidence:** retain the bug's test so future edits easily detect regressions.

The crux is that each step has **inputs, expected results, and evidence**. Testable design lets you execute these steps quickly, with minimal noise, and repeatably.

## 9. Checklist When Writing or Reviewing Code

- [ ] I can describe correct behavior using concrete conditions and outcomes.
- [ ] Key inputs (time, data, config, dependency responses) are controllable in tests.
- [ ] Important business rules are not unnecessarily tangled with network, file, or database access.
- [ ] Tests run independently and yield deterministic results under the same conditions.
- [ ] Normal cases, boundary cases, invalid inputs, and failure branches are adequately covered.
- [ ] Assertions check meaningful behavior, not merely invoke functions to boost coverage.
- [ ] Integration tests exist for boundaries prone to component mismatches.
- [ ] Test failures provide enough details to reproduce and isolate causes.
- [ ] Key acceptance criteria map to verification evidence.

## 10. Summary

**Testability** makes setting up conditions, executing, and observing behavior convenient. **Verifiability** compares that behavior against requirements and produces checkable evidence. Both attributes strengthen code reliability and lay the groundwork for safer changes.

In the **CODE_QUALITY_FUNDAMENTALS** module, the key takeaway is **to write testable code from the initial design, express rules as clear criteria, and select evidence matched to each risk**. Automated tests are crucial tools, yet the strength of your conclusions still depends on specifications, data, assertions, and the scope of scenarios verified.
