# Distinguishing Refactoring, Bug Fixing, and Requirements Changes

One developer turns a long Java method into three smaller methods and sees tests stay green: that may be **refactoring**. Another developer changes `> 500_000` to `>= 500_000` because an existing specification required including the threshold: that is **bug fixing**. The next month, the product team decides to waive express shipping fees for a new customer group: that is a **requirements change**, even if it only requires editing one `if` statement.

All three tasks can touch the exact same source file. However, their **purpose, basis for judging correctness, test types, and impact on consumers** differ greatly. If everything is lumped under the label "refactor", a team might accidentally alter behavior without updating the contract, or preserve an existing bug due to the misconception that "refactoring must keep everything as is".

In the **Refactoring** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we learn to classify changes based on **the contract and observable behavior**, and then choose an evidence-backed implementation path so source code grows increasingly **reliable, understandable, and easy to change**.

## 1. Three Types of Changes: Same Code Edits, Different Goals

| Criterion | **Refactoring** | **Bug Fixing** | **Requirements Change** |
| --- | --- | --- | --- |
| Purpose | Improve internal structure, expressiveness, responsibility boundaries | Bring a faulty implementation back in line with a confirmed contract | Change the contract the system must fulfill |
| Expected public behavior | **Unchanged** within contract scope | **Intentionally changed** for previously broken cases | **Intentionally changed** per new decision |
| Verification basis | Before/after behavior conforms to the same contract | Existing spec + bug evidence + regression tests | New spec, acceptance criteria, and compatibility impact |
| Example | Extracting a fee expression into a pure method without altering results | Fixing failure to apply the free-shipping threshold properly | Adding free express shipping policy for a customer group |
| Primary risk | Accidentally altering behavior or side effects | Fixing the wrong root cause, causing regressions | Misunderstanding new requirements, breaking old clients and data |
| Definition of done | Code is easier to understand/change; old contract remains protected | Previously failing bug case passes; other cases unbroken | New scenarios pass; compatibility and migration handled |

**The distinction is not the number of lines changed.** A large rename can be a refactoring; adding a single `=` character to a condition can be a bug fix; changing a constant's value can be a significant product change.

### 1.1. Refactoring Is Not "Beautifying" at Any Cost

Refactoring is the process of changing **internal structure** to make code easier to understand, test, or extend without intentionally altering what callers have been promised. For example:

- Naming a local variable `amountDueVnd` instead of `x` in a private method.
- Separating pure calculation from database persistence.
- Replacing duplicated branches with a clearly responsible policy, **once confirmed they truly share the same meaning**.
- Reducing dependence on concrete infrastructure classes through an appropriate contract boundary.
- Splitting a long method into business-named steps while preserving critical side-effect ordering.

Refactoring does not mean "always split into more classes" or "fewer lines is always better". A new structure is only worthwhile if it reduces the cost of understanding and changing code **in practice**, instead of adding excessive layers of indirection.

### 1.2. Bug Fixing Is Evidence-Based Behavior Change

A *bug* is a discrepancy between current behavior and what the system **was already supposed to do**. For example, the agreed contract states free shipping when `amountDueVnd >= 500_000`, yet the code uses `>`.

Bug fixing requires:

1. Demonstrating **actual behavior** deviates from an existing requirement.
2. Creating a test case with failing inputs, ideally failing before the fix.
3. Fixing the root cause where the rule or data is owned.
4. Checking the happy path, boundary cases, side effects, and related flows.

You cannot call this a "pure refactoring" because the output at `500_000` **intentionally changes**.

### 1.3. Requirements Changes Alter What Is Promised

When product decides "starting from the new version, members reaching 1,000,000 VND get free express shipping", the old behavior may still have been completely faithful to the old contract. This change requires:

- Authorized stakeholders confirming the new rule, threshold, effective time, and exceptions.
- Updating specifications, decision tables, API documentation, and acceptance criteria.
- Analyzing compatibility with existing orders, old clients, and stored data.
- Writing tests for both the new policy and cases that must continue following the old policy.

If you skip requirement confirmation and simply swap a constant in code, there is no basis to claim the new output is right.

## 2. What Does "Behavior Preserved" Mean?

To decide whether something is a refactoring, you must answer **which behaviors are considered contractual**. Callers may not care how many private helpers exist or whether a loop or Stream is used, but they may care about:

- Return values, data types, and units.
- Exceptions, error codes, and input rejection conditions.
- Stored state after success or failure.
- Side effects such as DB writes, external service calls, sending emails, or publishing events.
- Atomicity, uniqueness under concurrency, and retryability.
- JSON schema, field ordering/publication, and API compatibility levels.
- Published non-functional commitments, such as latency, load, or memory limits.

A change can only be considered **behavior-preserving within a defined scope**. Do not promise "zero observable difference under any observation" if you change algorithms, time-dependent data, or multithreading.

### 2.1. External Observations vs. Internal Details

| Change | Usually a Refactoring? | Additional Checks Needed |
| --- | --- | --- |
| Renaming `private calculateFee` helper | Yes | Not referenced by name via reflection or framework |
| Changing `for` loop to Stream for calculation | Yes, if equivalent | Ordering, exceptions, side effects, and contractual performance |
| Splitting a large class into classes with clear responsibilities | Yes | Public call paths and state contracts unchanged |
| Renaming `totalChargeVnd` JSON field returned to client | **No** if it breaks JSON contract | API versioning, mapping, legacy clients |
| Changing exception type of a public method | Not by default | Which exceptions are clients catching? |
| Moving email sending from before commit to after commit | Often changes side-effect semantics | Error outcomes, retries, and business requirements |
| Optimizing SQL queries | Possibly | Results, data ordering, isolation, and response time |
| Changing maximum allowed value per product decision | No | Either a new requirement or a bug fix depending on prior spec |

**Important exception:** a private method name may be "internal" to ordinary Java callers yet invoked by a framework via reflection. If that dependency is part of the real runtime environment, renaming it must be treated as an observable change.

### 2.2. Preserving a Contract Differs From Copying Existing Bugs

When old code behaves wrongly, there are two kinds of expectations:

1. **Descriptive expectations (current state):** what the system *is doing*, including bugs.
2. **Normative expectations (specification):** what the system *is required to do*.

For example, old code uses `>` and returns 15,000 VND at exactly 500,000 VND. A *characterization test* may record that to guard structural migration. However, if the specification already requires `>=`, that test **must not be treated as the right business answer**.

A sound approach is **separating the step that preserves current behavior to change structure** from **the confirmed bug-fixing step**, clearly documenting which tests describe current behavior and which confirm the contract. If a bug poses severe risk, fixing the bug first may take priority; the key is not silently mixing both goals in a way that complicates review.

## 3. Decision Tree for Classifying Changes

When a code snippet needs editing, you can walk through this question flow:

```mermaid
flowchart TD
    A["Proposed code change"] --> B{"Does it change observable behavior per contract?"}
    B -- "No, with evidence" --> C["Refactoring"]
    B -- "Yes" --> D{"Does old behavior violate the agreed contract?"}
    D -- "Yes" --> E["Bug fix"]
    D -- "No, new contract approved" --> F["Requirements change"]
    D -- "Unclear" --> G["Clarify spec and expectation source first"]
    G --> B
    C --> H["Keep regression/contract tests"]
    E --> I["Add bug reproduction and anti-regression tests"]
    F --> J["Add acceptance tests, check versioning and data"]
```

The decision tree is a **reasoning tool**, not an absolute classifier. One pull request may contain all three kinds of changes. In that case, distinguish **which parts belong to each goal**, split commits or PRs when feasible, and ensure change history stays traceable.

### 3.1. What If There Is No Specification?

Lacking a clear specification does not automatically make every behavior of old code the standard. When encountering gaps:

1. Collect active usage examples and current system behavior.
2. Cross-check business rules, documentation, and client expectations.
3. Highlight boundary cases, errors, side effects, and compatibility.
4. Ask authorized stakeholders to **decide the policy**.
5. Record the choice and design test oracles before altering behavior.

If maintenance cannot wait for a decision, you can temporarily preserve current behavior to avoid regressions and note it as a **temporary assumption**, without calling it business truth.

## 4. Running Example: Shipping Fee Policy

Suppose the team has confirmed the contract for a simple quote calculation:

| Rule ID | Condition | Outcome |
| --- | --- | --- |
| R1 | Merchandise `subtotal` and voucher are non-negative; voucher does not exceed subtotal | If violated, throw `IllegalArgumentException` |
| R2 | Payable amount after discount = subtotal minus voucher | Return exact `amountDueVnd` |
| R3 | Express delivery | Shipping fee 30,000 VND |
| R4 | Standard delivery, member, `amountDueVnd >= 500_000` | Shipping fee is 0 |
| R5 | All other standard delivery cases | Shipping fee 15,000 VND |
| R6 | Total charge = amount due + shipping fee | Use integer VND; do not silently overflow `long` |
| R7 | No external state changes | Calculation does not write DB, send email, or publish events |

These are **hypothetical rules for this lesson**, not rules from a real store. We use the **same table** to distinguish refactoring, bug fixing, and requirements changes.

### 4.1. Before Version: Contract-Compliant but Slightly Hard to Read

File `ShippingQuotes.java`, Java 17:

```java
package com.example.refactoring;

import java.util.Objects;

public final class ShippingQuotes {
    private static final long FREE_THRESHOLD_VND = 500_000L;

    public enum DeliverySpeed { STANDARD, EXPRESS }

    public record Request(
            long merchandiseSubtotalVnd,
            long voucherDiscountVnd,
            boolean member,
            DeliverySpeed speed) {}

    public record Quote(
            long amountDueVnd,
            long shippingFeeVnd,
            long totalChargeVnd) {}

    private ShippingQuotes() {}

    public static Quote quote(Request request) {
        Objects.requireNonNull(request, "request");

        if (request.merchandiseSubtotalVnd() < 0
                || request.voucherDiscountVnd() < 0
                || request.voucherDiscountVnd()
                > request.merchandiseSubtotalVnd()) {
            throw new IllegalArgumentException("invalid amounts");
        }
        Objects.requireNonNull(request.speed(), "speed");

        long payable = request.merchandiseSubtotalVnd()
                - request.voucherDiscountVnd();

        long fee;
        if (request.speed() == DeliverySpeed.EXPRESS) {
            fee = 30_000L;
        } else {
            if (request.member()) {
                if (payable >= FREE_THRESHOLD_VND) {
                    fee = 0L;
                } else {
                    fee = 15_000L;
                }
            } else {
                fee = 15_000L;
            }
        }

        long total = Math.addExact(payable, fee);
        return new Quote(payable, fee, total);
    }
}
```

The method obeys the policy: express fee is always 30,000 VND; exactly 500,000 VND qualifies for free standard delivery for members; invalid data is rejected; `Math.addExact` guards against overflow when adding the total.

The local smell is **deeply nested branches and writing `15_000L` twice**, along with variable names `fee`/`payable` being inconsistent with the return record fields. The refactoring goal is to make the logic easier to read **without altering the policy**.

### 4.2. After Version: Extracted Calculation, Same Results

This is the **entire refactored `ShippingQuotes.java` file**, replacing the prior version rather than placing two classes of the same name side by side:

```java
package com.example.refactoring;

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
            long amountDueVnd,
            long shippingFeeVnd,
            long totalChargeVnd) {}

    private ShippingQuotes() {}

    public static Quote quote(Request request) {
        Objects.requireNonNull(request, "request");

        if (request.merchandiseSubtotalVnd() < 0
                || request.voucherDiscountVnd() < 0
                || request.voucherDiscountVnd()
                > request.merchandiseSubtotalVnd()) {
            throw new IllegalArgumentException("invalid amounts");
        }
        Objects.requireNonNull(request.speed(), "speed");

        long amountDueVnd = request.merchandiseSubtotalVnd()
                - request.voucherDiscountVnd();

        long shippingFeeVnd = calculateShippingFeeVnd(
                amountDueVnd, request.member(), request.speed());

        long totalChargeVnd =
                Math.addExact(amountDueVnd, shippingFeeVnd);

        return new Quote(
                amountDueVnd, shippingFeeVnd, totalChargeVnd);
    }

    private static long calculateShippingFeeVnd(
            long amountDueVnd, boolean member, DeliverySpeed speed) {

        return switch (speed) {
            case EXPRESS -> EXPRESS_FEE_VND;
            case STANDARD ->
                    member && amountDueVnd >= FREE_THRESHOLD_VND
                            ? 0L : STANDARD_FEE_VND;
        };
    }
}
```

Structural changes:

- Named shipping fee constants instead of two repeated numeric literals.
- Moved fee selection into a clearly named `private` helper.
- Used `switch` over enum instead of deeply nested branches.
- Named `amountDueVnd`, `shippingFeeVnd`, `totalChargeVnd` consistently with business values.

**Unchanged by design:** public method signature, data types, input rejection order, return values, overflow cases, and absence of side effects.

If after refactoring we accidentally changed `>=` to `>`, it would no longer be a behavior-preserving refactoring; it would be a **regression**. If we simultaneously added free express shipping intentionally, that would be a **requirements change mixed into a refactoring**.

### 4.3. Behavioral Tests for Both Before and After

File `ShippingQuotesTest.java` using JUnit 5, placed in the same package:

```java
package com.example.refactoring;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingQuotesTest {
    @ParameterizedTest
    @CsvSource({
        "STANDARD, true,  499999, 0,      499999, 15000, 514999",
        "STANDARD, true,  500000, 0,      500000,     0, 500000",
        "STANDARD, true,  500001, 0,      500001,     0, 500001",
        "STANDARD, false, 500000, 0,      500000, 15000, 515000",
        "EXPRESS,  true,  500000, 0,      500000, 30000, 530000",
        "STANDARD, true,  600000, 100000, 500000,     0, 500000",
        "STANDARD, true,  600000, 100001, 499999, 15000, 514999"
    })
    void quoteMatchesApprovedRules(
            ShippingQuotes.DeliverySpeed speed,
            boolean member,
            long subtotalVnd,
            long voucherVnd,
            long expectedDueVnd,
            long expectedFeeVnd,
            long expectedTotalVnd) {

        var request = new ShippingQuotes.Request(
                subtotalVnd, voucherVnd, member, speed);

        var actual = ShippingQuotes.quote(request);

        assertEquals(new ShippingQuotes.Quote(
                expectedDueVnd, expectedFeeVnd, expectedTotalVnd),
                actual);
    }

    @Test
    void invalidAmountsAreRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingQuotes.quote(new ShippingQuotes.Request(
                        -1L, 0L, true,
                        ShippingQuotes.DeliverySpeed.STANDARD)));

        assertThrows(IllegalArgumentException.class,
                () -> ShippingQuotes.quote(new ShippingQuotes.Request(
                        100_000L, 100_001L, true,
                        ShippingQuotes.DeliverySpeed.STANDARD)));
    }

    @Test
    void nullSpeedIsRejected() {
        assertThrows(NullPointerException.class,
                () -> ShippingQuotes.quote(new ShippingQuotes.Request(
                        100_000L, 0L, true, null)));
    }

    @Test
    void overflowIsRejectedRatherThanReturningWrongTotal() {
        assertThrows(ArithmeticException.class,
                () -> ShippingQuotes.quote(new ShippingQuotes.Request(
                        Long.MAX_VALUE, 0L, false,
                        ShippingQuotes.DeliverySpeed.EXPRESS)));
    }
}
```

These test cases focus on **behavior and the agreed contract**, not on whether `calculateShippingFeeVnd` exists, is called once, or how many `if` statements exist inside the method. Therefore, the same test suite can be used when verifying **both versions** of the class at different points in time.

**Note:** these are code and test examples for learning; there is no claim they were compiled or executed with JUnit in a repository. This code is a pure computation, so it does not yet require database, transaction, or network tests; when placed in an I/O-capable API, add tests at those boundaries.

### 4.4. Why Green Tests Alone Do Not Guarantee a Safe Refactoring

Several discrepancies can still slip through:

- Tests fail to cover exact boundary values or rare input types.
- Test oracles are based on faulty legacy output rather than requirements.
- Hidden dependencies on helper names, call order, or framework configuration exist.
- Algorithmic changes alter side-effect order, atomicity, or concurrency stability.
- Operations have performance requirements that unit tests do not check.

Therefore, **re-running tests is necessary evidence, not the only evidence**. You must review the diff, analyze critical branches, and select supplementary checks based on risk.

## 5. Second Scenario: Bug Fixing Is Not Refactoring

Suppose another version of the code has this condition:

```java
// Faulty version compared to contract R4:
case STANDARD ->
        member && amountDueVnd > FREE_THRESHOLD_VND
                ? 0L : STANDARD_FEE_VND;
```

The confirmed contract states **500,000 VND and above**. For a member, standard delivery, and `amountDueVnd = 500_000L`, the snippet above returns **15,000 VND**, while the right result is **0 VND**.

Fix:

```java
// Bug fix: include the exact threshold value.
case STANDARD ->
        member && amountDueVnd >= FREE_THRESHOLD_VND
                ? 0L : STANDARD_FEE_VND;
```

Only a single `=` sign was added, yet behavior at the threshold **intentionally changes**. That is a **bug fix** per R4, not a refactoring. If the team uses the test suite from section 4.3, the `500_000` case fails before the fix and passes after the fix, matching the right kind of evidence.

### 5.1. Bug Fixes Should Start With a Failing Case

A useful bug-fixing cycle:

1. **Record observed failure:** inputs, environment, actual result, expected result.
2. **Confirm expectation source:** requirement R4 was already in effect before the bug appeared.
3. **Create a reproduction test:** exact threshold case fails on the buggy code.
4. **Fix at the appropriate root cause:** comparison operator in the component owning the policy.
5. **Run neighboring cases:** 499,999, 500,000, 500,001; member/non-member; standard/express.
6. **Audit call sites:** do quoting and order confirmation share the same policy?
7. **Note data impact if needed:** do customers who were overcharged need reconciliation or follow-up?

In payment systems, a fix that computes fees correctly for **new orders** does not automatically repair past overcharges. If real-world impact occurred, determine the affected data scope and a separate refund/reconciliation process.

### 5.2. If Current State Is Wrong Yet Old Tests Are Green

Perhaps an old test was written like this:

```java
// Test describing faulty old behavior per R4:
assertEquals(15_000L, feeAtExactly500000Vnd);
```

Do not let that test block fixing the bug by treating every old behavior as "the contract". Verify the **independent source of truth** and update the test to expect 0. You can keep historical notes in the issue or regression test explaining why it changed, without continuing to protect wrong output.

Conversely, if it is not yet known whether 500,000 counts as free or not, **do not unilaterally call it a bug**. At that point the spec is missing; a business decision is required before defining the right answer.

## 6. Third Scenario: New Requirements, Even When Old Code Is Completely Right

Suppose R3 currently states "express delivery is always 30,000 VND". Product approves a new rule:

> For **new orders** from a specified effective timestamp, members with `amountDueVnd >= 1_000_000` get free express shipping. Existing orders retain their locked prices and conditions.

Under the new contract, R3 no longer holds for all express orders. This is a **requirements change** because the system must provide behavior different from the previous contract.

A change snippet inside the helper might look like:

```java
case EXPRESS ->
        member && amountDueVnd >= 1_000_000L
                ? 0L : EXPRESS_FEE_VND;
```

This is only a **snippet illustrating the new expression**. Full implementation needs to determine the **effective time**, which orders qualify, whether locked prices stay intact, and how old quotes are restored. If rules are time-dependent, you should not merely replace a global constant and recalculate all historical orders as if the policy had always been that way.

### 6.1. What Else Must Be Done Beyond Editing the `switch`?

| Task | Reason |
| --- | --- |
| Lock down start time, timezone, and applicability scope | New orders and confirmed orders may use different policies |
| Update R3 spec and decision tables | Establish new test oracles, not just code outputs |
| Add cases at 999,999 / 1,000,000 / 1,000,001 VND | Protect the new threshold |
| Test express delivery for members and non-members | Avoid affecting groups outside the promotion |
| Consider versioning or storing price snapshots | Avoid changing totals of already confirmed orders |
| Check clients displaying quotes and placing orders | Clients clearly understand which price applies |
| Assess impact on reporting, refunds, and old data | Avoid silently altering historical calculations |

If a new requirement actually only wants to **reword text copy** without changing behavior, code may not even need changes. Conversely, if a tiny code change alters data observed by users, it must be handled as a behavior change.

### 6.2. Distinguishing Old Bugs From New Requirements Using Timelines

The exact same diff:

```diff
- return amountDueVnd > 500_000L;
+ return amountDueVnd >= 500_000L;
```

can carry two meanings:

- **Bug fix:** the requirement previously said "from 500,000 VND", yet programming mistakenly used `>`.
- **Requirements change:** product previously officially specified "greater than 500,000", and only now decided "500,000 and above".

Thus, **reading the diff alone is insufficient to classify a change**. You need the **history of active contracts**, who approved the rule, and what data is affected.

## 7. How to Combine All Three Change Types While Keeping Control

In practice, a feature may be hard to read while also having a bug, and product simultaneously wants to change a policy. You do not always have to split into three pull requests, but you must be able to **separate intents and evidence**.

### 7.1. Reference Sequence When Risk Is Controlled

```mermaid
flowchart TD
    A["Receive bug or change request"] --> B["Clarify old and new contracts"]
    B --> C["Add appropriate characterization/business tests"]
    C --> D{"Is there a critical bug needing immediate fix?"}
    D -- "Yes" --> E["Fix smallest bug, verify impact"]
    D -- "No" --> F["Small refactoring to make code easier to change"]
    E --> F
    F --> G["Run regression and contract tests"]
    G --> H["Apply new requirement within agreed scope"]
    H --> I["Run acceptance/integration tests and assess compatibility"]
    I --> J["Review, record milestones, and deploy with control"]
```

This diagram is an **adaptable strategy**. Never delay a high-risk hotfix just to finish a pretty refactoring. If refactoring is required to reach the buggy logic, keep it minimal and retain evidence at every step.

### 7.2. Using Commits/PRs With Clear Intent

An illustrative sequence:

| Change | Type | Description That Should Appear in History |
| --- | --- | --- |
| Name constants, extract `calculateShippingFeeVnd` | Refactoring | Rules unchanged; existing tests still apply |
| Replace `>` with `>=` per existing R4 | Bug fix | Exact-threshold failure case failed prior to fix |
| Add free express shipping for members reaching 1,000,000 | Requirements change | Product decision, new tests, and applicability scope included |
| Add contract tests preserving JSON compatibility | Test/verification | Protects clients during implementation change |

This separation helps reviewers trace the cause of regressions. If a policy change introduces an issue, the requirements-change commit/PR can be inspected separately instead of reading a giant diff that mixes formatting, structural shifts, and algorithm changes.

**Do not force mechanical splitting.** A one-line bug fix accompanied by tests and a minor variable rename can live in one understandable PR; what matters is that reviewers **clearly see which parts change behavior**.

## 8. Which Tests Fit Which Type of Change?

| Type | Priority Testing | Expectation When Differences Occur |
| --- | --- | --- |
| Pure calculation refactoring | Contract-based unit tests, boundary cases, input errors | Same input, same result/error behavior |
| DB-backed code refactoring | Unit + integration tests for transactions, mapping, and state | No change in observable data after success/failure |
| API refactoring | Schema/error-code contract tests, key E2E | Old clients are not broken |
| Rule bug fix | Bug reproduction test, neighbor cases, regression | Broken case flips from wrong to right |
| Concurrency bug fix | Contention tests, invariants, real adapters | No more double booking / lost updates within verified scope |
| Requirements change | New acceptance tests, compatibility/version/migration tests | New behavior passes; old behavior remains protected where compatibility is required |
| Non-functional change | Load/performance/resource tests with same workload | Meets new target without breaking existing limits |

### 8.1. "Tests Green Before and After" Is Necessary but Insufficient

If the test suite does not include the `500_000` case, changing `>=` to `>` can stay green. If tests use mocks and only assert helper invocations, real fee changes can go undetected. If refactoring reorders DB commit and event publishing, calculation unit tests will not know.

Therefore, you need:

- Test oracles independent of implementation.
- Boundary data, invalid inputs, post-error state.
- Testing at altered boundaries: DB, HTTP, queues, time, concurrency.
- Review of structure/dependency direction and business decisions.
- Acknowledging what **has not been tested**, instead of interpreting green tests as an absolute guarantee.

### 8.2. Characterization Tests vs. Acceptance Tests

**Characterization tests** capture what the legacy system is currently doing, reducing risk when changing structure without fully understanding the code. They are helpful for under-documented systems.

**Acceptance tests** confirm the **required** behavior. If current behavior is buggy, the two test types can expect different outputs.

| Case | Characterization Test | Contract-Based Test |
| --- | --- | --- |
| Old code uses `> 500_000` | Exactly 500,000 → charges 15,000 | Exactly 500,000 → free if R4 specifies `>=` |
| Temporary refactoring to isolate bug | May keep old behavior at this step | Contract test remains red, clearly noted |
| Subsequent bug fix | Test capturing old bug needs replacing or removal | Contract test must turn green |

Do not keep a bug-describing test as a **permanent quality gate** blocking the bug fix. Nor should you delete all characterization tests before understanding behaviors that real clients already depend on.

## 9. Watch Out for Error Behavior and Side Effects

In stateful code, distinguishing the three change types gets harder because outcomes go beyond a single return value.

Suppose a workflow is:

```text
1. Validate order preconditions
2. Persist order status
3. Call payment gateway
4. Publish confirmation event
```

A refactoring that moves step 3 ahead of step 2 may look like "reordering calls for readability", yet it changes the **consequence when a step fails**. If the payment gateway succeeds in charging and then DB persistence fails, system state differs from before.

### 9.1. Side-Effect Matrix Before and After

| Failure Point | Contract to Clarify | Risk If Refactoring Reorders Steps |
| --- | --- | --- |
| Invalid input | Do not write state and do not charge | Validation pushed after side effects |
| DB rollback | Do not commit transactional data | External system calls are not automatically rolled back |
| Payment gateway timeout | Outcome may be unknown; query by request ID | Retrying with a new ID creates duplicate charges |
| Event publishing failure | Confirmed orders need a replay mechanism | Losing notifications or sending duplicates |
| Two concurrent calls | Must not create two charges for one logical operation | Changing locks or transactions breaks guarantees |

A refactoring may preserve **the final outcome on the success path** while breaking **the failure contract**. Thus, you must check success paths, failure paths, state, and side effects.

### 9.2. When Is Changing Error Handling a Bug Fix vs. Requirements Change?

For example, an API currently returns `500 Internal Server Error` for insufficient inventory requests.

- If the contract **already specified** the corresponding business error must return a meaningful rejection response (such as `409 Conflict` in a specific design), changing how it reports is a **bug fix**.
- If the API previously **officially promised** one error format and product now wants a new format, that is a **contract change**, requiring client impact checks.
- If you merely extract validation logic while keeping the promised error codes/body/status, that can be a **refactoring**.

An HTTP status code or exception name does not answer the question on its own; you need the **before and after contracts**.

## 10. Refactor Safely in Small Steps With Stopping Points

A workflow applicable in Java projects:

### Step 1 — Write Down the Change Goal

For example: "Reduce nested branches in `ShippingQuotes.quote`, without changing rules R1–R7 and without changing the public API". This is an **evaluation criterion**, not a slogan like "clean up".

### Step 2 — Lock Down the Observable Contract

Document inputs, outputs, errors, side effects, and concurrency scope. If current code is suspected of having a bug, flag the ambiguous case so bug fixing is not silently mixed into refactoring.

### Step 3 — Build Evidence First

Use unit tests for rules, contract/integration tests for affected boundaries, and characterization tests to understand legacy behavior when specs are missing. You do not need to write thousands of tests before every private rename, but risky changes need commensurate verification points.

### Step 4 — Perform One Easy-to-Review Transformation

Choose meaningful names, extract a helper, move a pure calculation, remove a duplicate branch. Do not rush to move every file, switch frameworks, update the DB, and alter policies all at once.

### Step 5 — Verify Immediately After the Transformation

Read the diff, run relevant checks, and compare against the contract. On failure, isolate: is the bug from the structural shift, from tests coupled to private helpers, or from a flawed prior contract?

### Step 6 — Record Results and Limits

Review whether code is easier to read, responsibilities are clearer, and dependencies improved; note which risks still lack tests. Do not simply report "reduced 40 lines of code".

### Step 7 — When Behavior Needs Changing, Switch to a Separate Goal

If you uncover a bug or new requirement, record the decision, test oracle, and compatibility impact. Execute the behavioral change as a traceable step.

### 10.1. What Makes a Good "Stopping Point"?

After a good refactoring step, the repository should remain understandable and verifiable: code compiles, relevant tests pass under verified conditions, and the diff has a clear purpose. Do not linger for days in a state of "halfway through a dozen simultaneous edits, unable to run tests".

This is a **risk-reduction principle**, not a demand to commit every keystroke. When renaming a public method across multiple files, you can perform it as one unified slice so the project always compiles.

## 11. Examples Classifying Easily Confused Changes

| Proposed Change | Likely Valid Classification | Deciding Condition |
| --- | --- | --- |
| Rename `private getFee` to `calculateShippingFeeVnd` | Refactoring | No client/framework depends on old name |
| Change `List` to `Set` to drop duplicate records | Bug fix or requirements change | Were duplicates previously wrong, or only now forbidden? |
| Add `@NotNull` to a JSON field | Bug fix or requirements change | Was null previously valid under the contract? |
| Eliminate a DB call using a cache | Could be refactoring/optimization | Are data freshness and non-functional requirements preserved? |
| Switch `double` to `BigDecimal` for money | Could be bug fix, refactoring, or requirements change | Was there prior precision error violating contract, or is the rounding rule changing? |
| Change `>` to `>=` at a business threshold | Bug fix or requirements change | What did the prior contract state? |
| Split `OrderService` into domain and adapter | Refactoring | Public behavior, errors, and transactions remain accurate |
| Change `HTTP 200` to `HTTP 201` | Bug fix or requirements change | What do the current contract and clients commit to? |
| Optimize algorithm reducing p99 | Could be refactoring/optimization | Results, errors, ordering/side effects unchanged; did speed targets change? |
| Add a user confirmation step | Requirements change | Business flow approved for change by product |

The table intentionally uses the phrase **"Could be"**. Classifying changes requires **contract context**, not just diff syntax.

## 12. Common Misconceptions

| Misconception | Why It Is Inaccurate | Appropriate Perspective |
| --- | --- | --- |
| "Refactoring is anything that makes code prettier." | Can accidentally change outputs, errors, or side effects | Put behavior preservation criteria first |
| "A one-line edit must be a small refactoring." | A single character can alter pricing policy | Look at behavioral impact, not line counts |
| "Whatever old code does is the contract." | Code may contain bugs or lack specs | Distinguish current behavior from approved expectations |
| "Old tests staying green guarantees behavior is kept." | Tests may lack boundaries and integration boundaries | Add oracles, failure cases, and reviews |
| "Characterization tests must be kept forever." | They may encode legacy bugs | Use for temporary understanding/protection; update when contract is finalized |
| "Changing requirements is just editing a constant." | Can impact old orders, clients, versions, and data | Analyze policy lifecycle and compatibility |
| "Bug fixes don't need to care about structure." | Fixing in the wrong spot creates duplicates or regressions | Identify rule owner and test call paths |
| "Extracting a method cannot change behavior." | Can alter evaluation order, exceptions, and side effects | Inspect the full observable contract |
| "Performance optimization is definitely refactoring." | Can alter ordering, precision, resources, and SLOs | Measure boundaries and verify semantics |
| "Always refactor everything before fixing bugs." | Can delay hotfixes and expand risk | Choose order based on severity and evidence |

## 13. Applied Exercise: Fixing a Refund Service

A system has `refund(orderId, amountVnd, requestId)`. The **currently active** contract states:

- Only paid orders can be refunded.
- `amountVnd` must be positive and not exceed the remaining refundable amount.
- The same `requestId` for the same request must not create a second refund.
- After sending a command to the payment gateway without receiving a response, the outcome may be **unknown**; the client must reconcile before sending a new command.
- A fully refunded order cannot be refunded further.

In the current code, `refund` is 180 lines long, containing tangled conditions, deducting remaining refundable amount, DB writes, payment gateway calls, and sending emails. Customers report occasionally receiving duplicate refunds after timeouts. The product team also wants to **allow multiple partial refunds**, with the new condition applying only to orders created after a specific cutoff time.

Complete the following:

1. **Classify the changes:** extracting `refund` into clearly named helpers, preventing duplicate refunds by `requestId`, and adding multi-partial-refund eligibility—are these refactoring, bug fixes, or requirements changes? Explain per contract.
2. **Interrogate the specification:** list at least six questions to lock down, including total refund cap, state after timeout, request ID uniqueness, concurrent request handling, new policy effective time, and email-sending responsibility.
3. **Write a decision table:** at least six rows covering unpaid orders, `amountVnd = 0`, exceeding the limit, successful refund, retry with same ID, and unknown outcome.
4. **Propose a step-by-step change path:** when characterization tests are needed, when bug-reproducing regression tests are needed, when refactoring happens, and when acceptance criteria are updated.
5. **Design tests:** at least two unit tests for amount invariants, two integration tests for transactions/idempotency, one contract test for `PENDING/UNKNOWN` state, and one reconciliation test after lost response.
6. **Assess compatibility:** if the new policy applies only to new orders, how do you prevent recalculating old orders under the new policy?
7. **PR description template:** separate behavior-preserving parts, bug-fix parts, and requirements-change parts; state which data and systems must be monitored post-deployment.

**Self-check guide:** extracting helpers while keeping results/errors/side effects identical is refactoring. If one `requestId` was already promised not to create two refunds, fixing duplicate processing is a bug fix. If valid prior policy forbade multiple refunds and only now permits them, that is a requirements change needing an effective time. Timeouts do not prove a refund failed to occur; tests must observe **side effects and durable state**, not just error codes. Refactoring cannot substitute for idempotency, transaction, and reconciliation mechanisms.

## 14. Key Takeaways

- **Refactoring** intentionally improves structure while preserving behavior within the contract scope.
- **Bug fixing** intentionally alters faulty behavior to satisfy **an existing requirement**.
- **Requirements changes** intentionally alter what the system must do per **a new decision**.
- **Reading a diff alone cannot classify a change**; you need the before/after contracts and expectation sources.
- **Preserving behavior includes errors and side effects**, not just return values on the happy path.
- **Characterization tests and acceptance tests serve different goals**; do not turn legacy bugs into permanent invariants.
- **Execute changes in evidence-backed slices**, separating intents in history and placing tests at the right boundaries.
- **Requirements changes must consider effective times, versions, historical data, and clients** to avoid silently breaking old commitments.

A quality change is not judged solely by shorter code or fewer `if` statements. It must demonstrate **what is preserved, what is intentionally fixed, what is newly required, and what evidence proves each claim**. Distinguishing the three change types helps teams manage risk and improve code modifiability sustainably.
