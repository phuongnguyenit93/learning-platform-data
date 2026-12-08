# Testing Behavior Instead of Implementation Structure

A team replaced a long `calculateFee()` method with several smaller, readable functions. The code returned the exact same results as before, yet dozens of tests failed because they checked the names of internal functions and how many times each helper was called. The team had to rewrite tests despite zero business change. That is a sign of **tests depending too heavily on implementation structure**.

In the **Testability** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, the goal is learning to write tests that verify **what the system promises its callers**, making code reliable, understandable, and easy to change. Tests should catch broken critical behaviors while remaining valuable when code is refactored without altering its contract.

## 1. What Does "Behavior" Mean in a Test?

**Observable behavior** is an outcome or side effect that callers of a component are entitled to rely on under its contract. It may include:

- Return values, data formats, and calculation rules.
- Exceptions or error results specified when inputs are invalid.
- State persisted or published after an operation.
- Meaningful side effects: creating an order, reserving inventory, emitting a required notification.
- Business-meaningful invariants and ordering: never charging before confirming inventory reservation, never creating duplicate registrations.

**Implementation details** are how code achieves the result: `private` helper names, loop counts, `for` vs. Stream usage, internal class decomposition, calling a cache once vs. multiple times, or call ordering of two independent computations unspecified by the contract.

| Question | Behavior-Based Testing | Implementation-Coupled Testing |
| --- | --- | --- |
| What does it protect? | Outcomes and side effects callers need | One current way the code is structured |
| On behavior-preserving refactor | Usually keeps passing | Easily fails simply because helpers or calls changed |
| When code returns wrong business results | Has grounds to catch it | May stay green if mocked calls matched |
| Example | "Orders at the 500,000 VND threshold get free standard shipping" | "`checkThreshold()` was called exactly once" |
| Desired stability | Stable with respect to the **contract** | Stable with respect to **code layout** |

**Behavior testing does not require going through a UI or HTTP network.** A unit test calling a public method of a calculation class can still be behavior-focused, provided it checks results against confirmed rules. Conversely, an end-to-end test can still bind too tightly to HTML structure or uncontracted request sequences.

## 2. Defining the Contract Before Writing Assertions

Before testing, spell out:

1. **Valid inputs:** types, value domains, allowed states.
2. **Success postconditions:** which result and which state changes must happen.
3. **Failure behavior:** which error occurs and whether state must remain intact.
4. **Boundary cases:** values right below, equal to, and right above thresholds.
5. **Observation boundaries:** what callers see versus what they need not know.

**The source of expected outcomes** is usually the business specification, API contract, acceptance criteria, or stakeholder-confirmed examples. That source is called the **test oracle**: the basis for concluding whether a result is right or wrong.

If you merely run current code to grab its output and write `assertEquals(actual, actual)` or paste that output into `expected`, tests may just lock in **an existing bug**. Expected outcomes need a basis independent of the implementation under test.

For example, "orders from 500,000 VND qualify for free shipping" must be clarified: calculated before or after discounts, applicable to which delivery types, does exact 500,000 qualify? Until those points are settled, tests cannot invent a policy and declare every other calculation wrong.

## 3. Walkthrough Scenario: Shipping Quote

Suppose the **illustrative policy** is confirmed as follows:

| Rule ID | Condition | Outcome or Guarantee |
| --- | --- | --- |
| R1 | Merchandise subtotal and voucher are both non-negative; voucher does not exceed subtotal | If violated, reject request |
| R2 | Payable subtotal = merchandise subtotal minus voucher discount | `payableVnd` must match |
| R3 | **Express** delivery | Shipping fee 30,000 VND, no free shipping |
| R4 | **Standard** delivery, **member** customer, `payableVnd >= 500_000` | Shipping fee is 0 |
| R5 | All other standard delivery cases | Shipping fee is 15,000 VND |
| R6 | Quote succeeds | Total charge equals payable subtotal plus shipping fee |
| R7 | Total sum exceeds `long` range | Report arithmetic error, never emit a wrong quote |

This is a teaching example, omitting taxes, refunds, remote regions, or multiple currencies. The contract also states the calculation **neither mutates order data nor emits events**.

### 3.1. Java 17 Implementation Under Test

File `ShippingQuotes.java`:

```java
package com.example.shipping;

import java.util.Objects;

public final class ShippingQuotes {
    private static final long FREE_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 15_000L;
    private static final long EXPRESS_FEE_VND = 30_000L;

    public enum DeliverySpeed { STANDARD, EXPRESS }

    public record Request(
            long merchandiseSubtotalVnd,
            long voucherDiscountVnd,
            boolean member,
            DeliverySpeed speed) {}

    public record Quote(
            long payableVnd,
            long shippingFeeVnd,
            long totalChargeVnd) {}

    private ShippingQuotes() {}

    public static Quote quote(Request request) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(request.speed(), "speed");

        if (request.merchandiseSubtotalVnd() < 0
                || request.voucherDiscountVnd() < 0
                || request.voucherDiscountVnd() > request.merchandiseSubtotalVnd()) {
            throw new IllegalArgumentException("invalid amounts");
        }

        long payableVnd =
                request.merchandiseSubtotalVnd() - request.voucherDiscountVnd();

        long shippingFeeVnd;
        if (request.speed() == DeliverySpeed.EXPRESS) {
            shippingFeeVnd = EXPRESS_FEE_VND;
        } else if (request.member() && payableVnd >= FREE_THRESHOLD_VND) {
            shippingFeeVnd = 0L;
        } else {
            shippingFeeVnd = STANDARD_FEE_VND;
        }

        long totalChargeVnd = Math.addExact(payableVnd, shippingFeeVnd);
        return new Quote(payableVnd, shippingFeeVnd, totalChargeVnd);
    }
}
```

The program structure has three fee-decision branches. Yet callers of `quote(request)` only need to know **inputs**, **fields in `Quote`**, and **error behavior**. Callers are not promised three exact `if` statements or a specific method named `calculateStandardFee`.

### 3.2. Behavior-Based Testing with JUnit 5

File `ShippingQuotesTest.java` in the same package. JUnit Jupiter provides `@Test`, `@ParameterizedTest`, and `@CsvSource`:

```java
package com.example.shipping;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingQuotesTest {
    @ParameterizedTest
    @CsvSource({
        "STANDARD, true,  499999, 0,      15000",
        "STANDARD, true,  500000, 0,          0",
        "STANDARD, true,  500001, 0,          0",
        "STANDARD, false, 500000, 0,      15000",
        "EXPRESS,  true,  500000, 0,      30000",
        "STANDARD, true,  600000, 100000,     0",
        "STANDARD, true,  600000, 100001, 15000",
        "EXPRESS,  false, 100000, 0,      30000"
    })
    void shippingFeeMatchesConfirmedRules(
            ShippingQuotes.DeliverySpeed speed,
            boolean member,
            long subtotalVnd,
            long discountVnd,
            long expectedShippingFeeVnd) {

        var request = new ShippingQuotes.Request(
                subtotalVnd, discountVnd, member, speed);

        var quote = ShippingQuotes.quote(request);

        long expectedPayableVnd = subtotalVnd - discountVnd;
        assertEquals(expectedPayableVnd, quote.payableVnd());
        assertEquals(expectedShippingFeeVnd, quote.shippingFeeVnd());
        assertEquals(
                expectedPayableVnd + expectedShippingFeeVnd,
                quote.totalChargeVnd());
    }

    @Test
    void rejectsDiscountLargerThanSubtotal() {
        var request = new ShippingQuotes.Request(
                100_000L, 100_001L, true,
                ShippingQuotes.DeliverySpeed.STANDARD);

        assertThrows(IllegalArgumentException.class,
                () -> ShippingQuotes.quote(request));
    }

    @Test
    void rejectsNegativeSubtotalAndNullSpeed() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingQuotes.quote(new ShippingQuotes.Request(
                        -1L, 0L, false,
                        ShippingQuotes.DeliverySpeed.STANDARD)));
        assertThrows(NullPointerException.class,
                () -> ShippingQuotes.quote(new ShippingQuotes.Request(
                        100_000L, 0L, false, null)));
    }

    @Test
    void rejectsOverflowInsteadOfReturningWrongTotal() {
        var request = new ShippingQuotes.Request(
                Long.MAX_VALUE, 0L, false,
                ShippingQuotes.DeliverySpeed.STANDARD);

        assertThrows(ArithmeticException.class,
                () -> ShippingQuotes.quote(request));
    }
}
```

This test suite guards rules R1 through R7 across the selected cases: free shipping right at threshold, outcomes on both sides of the threshold, membership effect, delivery speed, voucher impact, invalid inputs, and overflow. These cases **do not prove every possible input is right**, yet illustrate turning requirements into meaningful verification examples.

In the `assertEquals` lines for `payableVnd` and `totalChargeVnd`, expected values are computed simply from the **specification**. In the selected CSV cases, totals never overflow `long`. For complex logic, obtain expectations from independent examples or a verifiable reference model, avoiding copying the entire production algorithm into tests.

### 3.3. Refactoring While Behavior Tests Remain Valuable

Suppose we want to clarify fee calculation with a dedicated method and a `switch` expression. We can replace the `shippingFeeVnd` selection in `quote(...)` with:

```java
long shippingFeeVnd = shippingFeeFor(
        request.speed(), request.member(), payableVnd);
```

And add a `private` method to `ShippingQuotes`:

```java
private static long shippingFeeFor(
        DeliverySpeed speed, boolean member, long payableVnd) {

    return switch (speed) {
        case EXPRESS -> EXPRESS_FEE_VND;
        case STANDARD -> (member && payableVnd >= FREE_THRESHOLD_VND)
                ? 0L : STANDARD_FEE_VND;
    };
}
```

This refactor uses Java 17's `switch` expression and preserves output values per the stated rules. **The test suite in section 3.2 does not need to know the new helper exists**, so it continues working. If the refactor accidentally changes `>=` to `>`, the exact 500,000 VND boundary test catches the regression.

The goal is not guaranteeing every refactor keeps tests green. When a refactor accidentally alters behavior, tests **should fail**. Good testability shows when tests fail because **the contract broke**, not merely because helper counts changed.

## 4. Structure-Coupled Tests That Cause False Alarms

The following examples are **anti-patterns to avoid**, not recommendations:

### 4.1. Checking Existence of Internal Helpers

```java
// Anti-pattern: checking only for a private helper's name.
assertNotNull(ShippingQuotes.class.getDeclaredMethod(
        "shippingFeeFor",
        ShippingQuotes.DeliverySpeed.class,
        boolean.class,
        long.class));
```

Reflection fails if `shippingFeeFor` is renamed or inlined inside `quote(...)`, even when quote outcomes stay unchanged. If `shippingFeeFor` is not a public API promised to callers, its name should not be a business acceptance condition.

### 4.2. Only Verifying Mock Calls

```java
// Conceptual Mockito example, not a complete test:
verify(calculator).calculateBaseFee(any());
verify(discountPolicy).checkMembership(any());
```

Both calls can run as expected while the total amount is still wrong. Conversely, a refactor merging computations fails both verifications even when totals are right. If **the contract does not require** calling those internal methods, verify the quote values instead of detailed interactions.

### 4.3. Freezing the Entire Representation Structure

Tests comparing snapshots of full JSON, HTML, internal objects, or logs can fail when an unrelated presentation attribute changes. Snapshots **are not inherently bad**: if a public JSON schema is the API contract, checking field names and types makes sense. The problem is overly broad snapshots turning harmless tweaks into unmotivated review failures.

### 4.4. Mocking Every Step Until Tests Mirror Production Code

A test mocking every helper, pinning call order, and returning scripted outputs checks little real computation. It proves "mocks follow the script" rather than "the system satisfies requirements." Where feasible, let **the logic under test execute for real** and substitute only hard-to-control external dependencies such as network, time, or databases.

## 5. Distinguishing Local Behavior from Side-Effecting Behavior

For **pure calculations**, inputs and outputs form convenient boundaries. For **state-mutating operations**, behavior can include post-call state, rejection rules, and idempotency on repeat calls.

Consider a student course-enrollment service. Illustrative contract:

- `studentId` and `courseId` must be positive.
- If no enrollment exists for the student/course pair, create one and return `CREATED`.
- If one already exists, leave enrollments unchanged and return `ALREADY_ENROLLED`.
- Two records must never be created for the same pair.

### 5.1. Use Case Expressing the Contract at the Boundary

File `EnrollmentService.java`, Java 17:

```java
package com.example.enrollment;

import java.util.Objects;

public final class EnrollmentService {
    public record Key(long studentId, long courseId) {}

    public enum Result { CREATED, ALREADY_ENROLLED }

    public interface EnrollmentStore {
        // Returns true the first time this pair is recorded.
        boolean addIfAbsent(Key key);
    }

    private final EnrollmentStore store;

    public EnrollmentService(EnrollmentStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    public Result enroll(long studentId, long courseId) {
        if (studentId <= 0 || courseId <= 0) {
            throw new IllegalArgumentException("ids must be positive");
        }

        return store.addIfAbsent(new Key(studentId, courseId))
                ? Result.CREATED
                : Result.ALREADY_ENROLLED;
    }
}
```

Here business behavior comprises the **return outcome** and **persisted enrollment state**. `addIfAbsent` expresses uniqueness in the storage contract rather than having the use case check existence and then insert in two non-atomic steps.

### 5.2. Testing State with an In-Memory Fake

File `EnrollmentServiceTest.java`:

```java
package com.example.enrollment;

import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class EnrollmentServiceTest {
    static final class InMemoryStore
            implements EnrollmentService.EnrollmentStore {
        final Set<EnrollmentService.Key> entries = new HashSet<>();

        @Override
        public boolean addIfAbsent(EnrollmentService.Key key) {
            return entries.add(key);
        }
    }

    @Test
    void createsOneEnrollmentForRepeatedRequest() {
        InMemoryStore store = new InMemoryStore();
        EnrollmentService service = new EnrollmentService(store);

        assertEquals(EnrollmentService.Result.CREATED,
                service.enroll(7, 42));
        assertEquals(EnrollmentService.Result.ALREADY_ENROLLED,
                service.enroll(7, 42));

        assertEquals(Set.of(new EnrollmentService.Key(7, 42)),
                store.entries);
    }

    @Test
    void rejectsInvalidIdWithoutCreatingEnrollment() {
        InMemoryStore store = new InMemoryStore();
        EnrollmentService service = new EnrollmentService(store);

        assertThrows(IllegalArgumentException.class,
                () -> service.enroll(0, 42));

        assertEquals(Set.of(), store.entries);
    }
}
```

These tests verify **the enrollment is created exactly once and nothing is created on invalid input**. They do not care whether `EnrollmentService` called a `validate()` helper or used one vs. two `if` statements.

**Crucial limitation:** `HashSet` in the fake is not thread-safe under concurrent updates. These two tests verify **single-threaded** behavior of the use case against a fake. To prevent duplicate rows under concurrent requests, the real `EnrollmentStore` needs unique constraints, atomic writes/transactions, and integration tests under contention. A passing fake in unit tests does not prove the real adapter obeys the contract.

## 6. When Is Verifying Collaborator Interactions Reasonable?

There is no rule that "every `verify(...)` is wrong." In an orchestration use case, requiring **one confirmation notification sent**, **not charging payment if reservation fails**, or **never calling a payment API twice for one transaction** can be public system behavior. In unit tests, the only way to observe that behavior may be recording commands sent to a **port** and asserting on them.

Distinguish:

| Verified Interaction | Part of Contract? | How to Evaluate |
| --- | --- | --- |
| Calling `private calculateFee()` once | Usually no | Assert computed fee result |
| Calling an internal cache method once | Only if a quantitative caching/perf requirement exists | Use appropriate measurement or requirement-driven testing |
| Not sending a charge command on invalid order | Can be critical behavior | Verify payment port receives no command |
| Emitting a notification for a confirmed order | Can be a business commitment | Use a recording fake and inspect message content |
| Retrying an external service once | Only if retry policy is a contracted guarantee | Test retries, idempotency, and error cases at suitable test levels |

When using mocks, prefer mocking **boundaries between the code under test and external systems** (gateways, clocks, publishers, repositories) rather than internal methods. Mock data should model meaningful scenarios: payment declined, out of stock, timeout, etc., then assert the use case's final decision.

For example, a reasonable requirement is: "when order validation fails before charging, no payment request is sent." A recording fake can track `paymentRequests` and assert it is empty. What is protected is **avoiding payment side effects**, not the name of an internal state-transition method.

## 7. Picking the Right Test Level for Behavior Boundaries

No single test type can protect an entire system:

| Test Level | Observable Boundary | Used to Verify | Limitations |
| --- | --- | --- | --- |
| **Calculation unit test** | Public method or object | Rules, boundary values, bad inputs | Does not verify adapters, DB, or network |
| **Use-case unit test** | Business calls and fake ports | Decisions, logical state, boundary calls per contract | Fakes may miss real adapter traits |
| **Contract test** | Interface between components | Schemas, error codes, response semantics, compatibility | Does not prove the full flow on live infrastructure |
| **Integration test** | Real interaction with DB, queue, test gateway | Transactions, queries, mappings, config, integration failures | Slower and requires controlled environments |
| **End-to-end test** | Business workflow outcomes | Steps wired together, observable user behavior | Hard to pinpoint faults, flaky if external systems vary |

Organizations often write many unit tests for rules, fewer integration tests for infrastructure boundaries, and selected end-to-end tests for critical journeys. That is a **cost–reliability balance**, not a rigid numeric ratio.

**Behavior boundaries depend on the consumer:** JSON field names matter to API clients even though they reflect server memory layout. Renaming a private helper is an internal refactor; renaming a public field can be a breaking contract change that proper tests should catch.

## 8. Designing Test Data from Rules

Instead of writing one test per line of code, start from **input partitioning and decision tables**:

| Technique | How to Use | Example |
| --- | --- | --- |
| Equivalence partitioning | Pick representatives for groups with equivalent behavior | Member vs. non-member; express vs. standard |
| Boundary value analysis | Test just below, right at, and just above thresholds | 499,999, 500,000, 500,001 VND |
| Decision tables | Enumerate condition combinations affecting outcome | Membership × delivery speed × payable subtotal |
| State transitions | Exercise valid action sequences and states | `CREATED → PAID → REFUNDED` |
| Property-based testing | Verify an invariant across many generated inputs | Shipping fee non-negative; total equals payable plus fee |
| Metamorphic testing | Compare outputs across two inputs with a known relation | For qualifying member standard delivery, raising valid subtotal preserves free shipping |

Example of a **behavioral invariant** for valid quotes:

```text
quote.payableVnd >= 0
quote.shippingFeeVnd ∈ {0, 15000, 30000}
quote.totalChargeVnd = quote.payableVnd + quote.shippingFeeVnd
```

The invariant applies only when inputs are valid and the sum fits in `long`. With generated tests, constrain that domain or explicitly assert `ArithmeticException` when overflowing.

A metamorphic relation needs scope: increasing merchandise subtotal for **members on standard delivery**, keeping voucher fixed, once past the 500,000 VND threshold keeps shipping fee at 0 as long as totals fit. Never claim "increasing subtotal never changes shipping fee" across every policy or delivery mode without matching specs.

### 8.1. Naming Tests by Scenario and Outcome

Names like `calculatesCorrectly()` or `testMethod1()` do not explain the rule. Use names expressing **condition → outcome**:

```text
memberWithExactlyThresholdGetsFreeStandardShipping
expressShippingNeverUsesMemberFreeShippingBenefit
invalidVoucherIsRejected
repeatedEnrollmentDoesNotCreateDuplicate
paymentRejectionDoesNotChangeOrderToPaid
```

A clear test name lets reviewers immediately see *why* the test exists and which rule broke if it fails.

### 8.2. Arrange–Act–Assert Separates Test Intent

```text
Arrange: prepare enough data and state to create the scenario.
Act:     invoke one primary operation across the boundary under test.
Assert:  check outcomes, errors, and side effects per contract.
```

You do not need to force exactly three blocks or a single assertion. Returning a `Quote` exposes three related properties; checking all three is sensible if they describe **one quote behavior**. The key is focusing on one understandable scenario rather than chaining unrelated flows that obscure failure causes.

## 9. Testability Depends on Design, Not Designing Just for Mocks

A testable design typically exhibits:

- **Explicit inputs and outputs:** no hunting through hidden config or globals to understand outcomes.
- **Scoped side effects:** pricing rules separated from DB writes or network calls where responsibilities allow.
- **Controllable dependencies:** `Clock`, notification services, or stores can be supplied to components that need them.
- **Observable state and timing:** able to confirm desired state without guessing via `Thread.sleep(...)`.
- **Error-path contracts:** clear which state changes occurred when an exception is thrown.

For time: instead of calling `LocalDate.now()` inside multiple business branches, inject `Clock` into components determining "today." Tests pass `Clock.fixed(...)` to verify expiry dates deterministically. **Time remains a business input**, without depending on the real clock when tests run.

Likewise, separating pricing into a pure computation makes boundary testing easy. Yet creating interfaces and mocks for every class, including dependency-free pure functions, harms readability of both code and tests. Introduce substitution points when they **protect meaningful boundaries**.

## 10. Common Misconceptions

| Misconception | Consequence | Sound Perspective |
| --- | --- | --- |
| "Behavior tests must run through the UI." | Slow tests, hard fault localization for small rules | Call the right boundary: public method, use case, API, or UI |
| "Never verify mock interactions." | Misses contracted side effects like not charging on error | Verify port side effects when they are explicit obligations |
| "Every private helper needs its own test." | Locks structure and increases refactoring cost | Verify through the behavior of the unit owning the helper |
| "Green tests mean code is correct." | Test oracle might be wrong or missing boundaries | Trace expectations back to an independent specification |
| "High coverage proves quality." | Covers lines while missing business decisions | Inspect assertion quality, data partitioning, and error paths |
| "Bigger snapshots are always better." | False alarms when uncontracted details shift | Snapshot selectively and assert key public fields |
| "Mocking DB proves real transactions." | Fakes miss isolation, constraints, commits | Add integration tests at persistence boundaries |
| "During refactor all tests must always pass." | Unintentional behavior changes slip through | Tests must fail when the contract is violated |
| "Tests with `Thread.sleep` are realistic." | Timing dependence causes flaky tests | Use controllable clocks, event sync, and observable conditions |

## 11. Process for Moving Implementation-Coupled Tests to Behavior Tests

Suppose a pull request refactors internal helpers and breaks dozens of unit tests with no evidence behavior changed. Do not delete tests blindly. Follow this process:

1. **List failing tests and the rule each protects.** If you cannot explain the rule, reconsider why the test exists.
2. **Classify assertions.** Are they checking contracted outputs/state/side effects or class names, helper orders, and internal call counts?
3. **Find an independent oracle.** Cross-check requirements, boundary examples, and confirmed contracts; fix tests if old expectations came from a mistake.
4. **Pick the right observation boundary.** Public methods for calculations; state or recording fakes at ports for I/O workflows; contract tests for schemas.
5. **Preserve critical coverage.** Retain boundary cases, input rejections, post-error state, and crucial side effects before rewriting assertions.
6. **Refactor in small steps and rerun tests.** When a test fails, distinguish a broken contract from structural coupling; add integration tests where real dependencies carry risk.
7. **Review test readability.** Can someone read the name, inputs, and expected outcome and know which rule is protected without reading production code?

### Template for Documenting a Useful Test

```text
Behavior: Standard-delivery member gets free shipping when
          post-voucher subtotal reaches exactly 500,000 VND.

Oracle source: Confirmed rule R4.
Arrange: subtotal=600,000, voucher=100,000,
         member=true, speed=STANDARD.
Act:     ShippingQuotes.quote(request).
Assert:  payable=500,000, shippingFee=0, total=500,000.

Independent of: helper count, if count, internal variable names.
```

This record helps authors and reviewers see why the test exists. If fee-calculation structure changes later, the test remains living documentation of **promised behavior**.

## 12. Applied Exercise

**Scenario:** a refund system has confirmed rules:

- Customers can refund only paid orders.
- Refund amount is positive and must not exceed the order's remaining refundable amount.
- On success, cumulative refunded amount increases by the requested amount; order status updates per policy.
- Duplicate `refundRequestId` requests must not create a second refund.
- If the payment gateway returns an indeterminate response, record a pending-reconciliation state rather than assuming failure.

Legacy tests verify that `RefundService` calls `validateAmount()`, `calculateRefundable()`, and `saveRefund()` in exact order. During refactoring, the three helpers are replaced by a new policy object and all tests fail.

**Tasks:**

1. Write at least **six behavior-based test cases**, covering successful refund, zero amount, exceeding limit, unpaid order, duplicate request ID, and indeterminate gateway response.
2. For each case, specify **inputs, initial state, expected outcome, and post-operation state**.
3. Indicate which tests can run with fakes and which require integration against a DB / simulated payment gateway to verify atomicity or idempotency.
4. Distinguish two interactions: "calling helper `calculateRefundable()` once" versus "not sending a second refund command." Which is behavior to protect and why?
5. If refund persistence moves from one table to two tables while API and business state stay identical, state which tests stay unchanged, which must update, and which new tests should be added.

**Self-check hint:** behavior tests must prove refund amounts and statuses cannot mutate illegally. Ensuring identical `refundRequestId` never triggers a second refund is a contract, verifiable via state or gateway traces. Internal helper call counts are not acceptance criteria. Integration tests remain required to guarantee transactions, unique constraints, and concurrent contention; a fake returning desired values does not prove a database enforces them.

## 13. Takeaways

- **Test what the system promises**, including outputs, errors, state, and critical side effects; do not lock down internal helper decomposition.
- **Derive expectations from contracts**, avoiding copying current code outputs to self-validate.
- **Use boundary cases and decision tables** to test business rules, adding invariant checks where suitable.
- **Mock or fake at meaningful boundaries**, and verify real adapters at integration level when needed.
- **Distinguish refactoring from behavior changes:** preserving contracts should keep tests stable; violating contracts should make tests fail.

A strong test suite lets developers restructure code with grounded confidence. Its value lies in answering clearly: **when does software do what it promised, and which change would break that promise?**
