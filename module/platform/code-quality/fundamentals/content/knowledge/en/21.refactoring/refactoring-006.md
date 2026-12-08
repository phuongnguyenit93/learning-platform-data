# Extracting Methods, Renaming, and Moving Responsibilities With Purpose

## 1. Refactoring to Solve Concrete Friction, Not to Make Code "Look Prettier"

A method can be long while still expressing a cohesive algorithm. Another class may be only 50 lines yet carry business policies, database persistence details, and notification logic. If you look solely at line counts to decide whether to extract methods, rename, or spawn new classes, teams easily multiply places to read without making code more reliable.

In the `CODE_QUALITY_FUNDAMENTALS` module, learners examine **the properties that determine whether source code is reliable, understandable, and easy to change**. This lesson in the **Refactoring** chapter focuses on three common techniques:

1. **Extract Method:** name and isolate a meaningful processing step.
2. **Rename:** clarify concepts, behaviors, units, and side effects.
3. **Move Method / Move Responsibility:** place rules or operations in the component that owns the right data and decisions.

The common thread is **"with purpose"**. Not every long block needs extraction; not every short name needs renaming; not every rule needs a new interface. Before editing, answer:

> What are readers misunderstanding? Why must maintainers touch too many places? Which contracts or invariants are hard to protect? After refactoring, what evidence shows that friction decreased?

A good change may shorten code, yet its **primary value** is lowering reasoning effort and edit risk while preserving committed behavior.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **refactoring that preserves observable behavior** from **business changes** or **API contract changes**.
- Define method extraction boundaries based on a single intent and a consistent level of abstraction.
- Rename symbols to express intent, units, state, and side effects without accidentally breaking legacy callers.
- Move rules to the responsible component, limiting coupling and avoiding pointless middleman classes.
- Walk through a Java 17 example turning a long order-total calculation method into clearly named steps/policies.
- Write JUnit 5 tests protecting boundaries, exceptions, exact arithmetic, and existing contracts.
- Establish a step-by-step refactoring workflow, review diffs, and decide when **not** to refactor.

## 2. "Preserving Behavior" Means More Than Identical Outputs on Simple Examples

A practical definition of **refactoring** is changing the internal structure of code while **preserving observable behavior under the active contract**. Observable behavior goes beyond the main path's return value:

| Aspect to Preserve | Example of Accidental Change |
| --- | --- |
| Business outcome | Free-shipping threshold used to be free, afterward gets charged |
| Boundary condition | `>=` gets turned into `>` |
| Accepted inputs | Empty lists previously accepted, afterward throw an error |
| Exceptions and error timing | Inputs previously validated upfront, afterward fails only after DB call |
| Ordering and side effects | State saved then event emitted, afterward reordered |
| Nullability and return type | Previously returned `null` when missing, afterward returns `Optional` |
| Units and rounding | Previously handled cents, afterward mistakenly treated as main currency |
| Public API | Renaming/deleting methods breaks old callers' compilation |
| Concurrency | Splitting logic turns an atomic operation into separate read-then-write |
| Committed performance | Splitting into multiple I/O calls exceeds critical latency thresholds |

Not every implementation detail belongs to the contract. A test asserting the exact call count of a private helper may fail even when behavior stays right. Conversely, **event publishing order and commit points** may belong to the contract if they protect data consistency.

Therefore, before refactoring you must know **what is invariant** and **what is permitted to change**.

### 2.1. Refactoring vs. Bug Fixing

Suppose old code waives shipping when `subtotal > 200.00`, while the business confirms `200.00` itself must be free. Changing `>` to `>=` is **fixing buggy behavior**, not behavior-preserving refactoring.

They can be done in the same sprint if needed, yet separate them clearly:

1. Write a regression test confirming the bug per contract.
2. Fix the bug, observing test flip red → green.
3. Extract methods, rename, or move policies **without changing meaning further**.
4. Re-run tests and review the structural diff.

This distinction preserves root-cause traceability and reduces the risk of "code cleanup" masking business changes.

### 2.2. Changing Public APIs Is a Compatibility Issue

Renaming local variables usually leaves external callers unaffected. Renaming `calculateTotalCents(...)` to `quoteTotal(...)` can stop library consumers from compiling, or prevent compiled bytecode from linking. Adapters/deprecation and migration plans may be needed.

**Better naming alone does not authorize breaking supported contracts.**

## 3. Identify the Goal Before Picking a Technique

Start from observed symptoms, not from a favorite refactoring pattern.

| Symptom | Hypothesis to Test | Potentially Suitable Technique | Sign of Success |
| --- | --- | --- | --- |
| Readers must decode `a`, `n`, `f` | Names lack semantics/units | Rename Variable / Parameter | Callers understand data without reading method body |
| One method mixes validation, math, and I/O | Mixed abstraction levels, hard to test separately | Extract Method, Extract Class | Named steps; policy tests need no I/O |
| Updating one rule requires changing 3 controllers | Rule lives in wrong place, duplicated | Move Method / Extract Policy | Policy changes in one verified location |
| Logic heavily accesses another class's fields | Responsibility may be misplaced | Move Method or adjust boundaries | Less cross-data access and circular dependencies |
| Unit tests must spin up a database just to compute fees | Business logic coupled to infrastructure | Extract pure functions, move policy | Boundary tests run standalone |
| A helper merely forwards across 5 layers | Abstraction carries no value | Inline Method / Remove Middle Man | Fewer navigation jumps when reading |
| Adding features modifies many unrelated modules | Weak responsibility boundaries | Move Responsibility, module boundary | Smaller change radius, clearer contracts |
| Reviews often debate "why is this step here?" | Missing intent, invariant, or context | Rename, Extract Method, why-comment | Readers explain behavior and risks |

Do not turn this table into a mechanical formula. Sometimes **one clearer name** suffices without extracting a class. Sometimes tests/constraints must be added before moving responsibilities.

### 3.1. Three Decision Questions

- **Lower cognitive load:** After the change, are fewer concepts held simultaneously in mind?
- **Smaller change radius:** Does a new business requirement touch fewer places without hiding side effects?
- **Lower mistake risk:** Do tests, data types, and boundaries protect critical rules more clearly?

A refactoring that lowers per-method complexity scores yet multiplies class counts so bugs become hard to trace may have achieved none of the above.

## 4. First Step: Lock the Contract With Appropriate Evidence

Safe refactoring does not necessarily require 100% coverage, yet it requires **strong enough evidence where risk lives**.

### 4.1. Read Public Behavior

Before editing a method, note:

- Who calls it: controllers, jobs, batches, other services, external libraries?
- Valid inputs, empty cases, `null`, negative values?
- Outputs and formats, especially money, dates/times, and JSON?
- Which exceptions do callers use to distinguish outcomes?
- Does it write data, emit events, process payments, or make network calls?
- Where do time rules, ordering, and transactions live?
- Are there legacy users/client versions requiring support?

Do not guess the contract from an odd arithmetic line; it could be a bug, workaround, or intentional rule. If current behavior contradicts documentation, confirm with business owners before deciding to **keep old behavior or fix the bug**.

### 4.2. Characterization Tests: Capturing What Happens to Guard Structural Changes

When legacy code lacks tests, **characterization tests** capture actual system behavior on representative cases. These tests help detect if refactoring alters outputs, yet **they do not automatically prove current behavior is business-right**.

If a characterization test exposes a wrong result, mark it clearly as legacy behavior and create a separate test/issue for the right expectation. Never change expecteds to match code just for green builds.

### 4.3. Test Where Risk Arises

| Planned Change | Minimum Evidence to Consider |
| --- | --- |
| Rename local variable | Compile + relevant tests; check references |
| Pure Extract Method | Unit tests for inputs/outputs, boundaries, exceptions |
| Move policy out of controller | Policy unit tests + controller integration/contract tests |
| Move transactional code | Integration tests and commit boundary checks |
| Change class holding public API | Source/binary compatibility, contract tests, and migration plan |
| Change serializer/DTO | Historical data tests, JSON/schema, and legacy consumers |
| Shift I/O logic across threads | Failure/concurrency tests, latency, and consistency |

**No test suite proves every case**, yet well-chosen tests catch unintended changes with high consequences.

## 5. Extract Method: Split by Single Intent, Not Line Count

A good extraction boundary wraps a **meaningful business step or cohesive transformation**, named after its outcome.

Before:

```java
long subtotalCents = 0L;
for (LineItem item : items) {
    subtotalCents = Math.addExact(
            subtotalCents,
            Math.multiplyExact(item.unitPriceCents(), item.quantity()));
}
```

After:

```java
long subtotalCents = subtotalOf(items);
```

If `subtotalOf` is clearly implemented and placed properly, this name lets callers focus on **intent** instead of line-summing mechanics. Yet if a helper is merely:

```java
long doStepOne(long value) {
    return value;
}
```

extraction adds zero knowledge.

### 5.1. Spotting a Cohesive Group of Statements

A good sign is lines transforming a single concept together:

- Validating inputs of **a command**.
- Summing values of **line items**.
- Applying **a discount policy**.
- Selecting **a shipping fee**.
- Building **a response message**.

A bad sign is a method extracted because it "hit 10 lines", mixing unrelated tasks or passing around too many temporary variables.

### 5.2. Names Must State What Callers Need to Know

Compare:

```java
// Vague: must open implementation to understand.
doCalculation(items);
checkData(order);
handleResult(response);

// Clearer intent:
subtotalOf(items);
validateCheckoutCommand(command);
recordPaymentOutcome(response);
```

However, `recordPaymentOutcome` is only a good name if the method **actually persists** the outcome. If it only inspects and returns an enum, a recording name misleads readers. Names must reflect real side effects.

### 5.3. Single Level of Abstraction in Orchestrating Methods

An orchestrating method reads well when main lines describe **business steps**, uninterrupted by dozens of lines of string manipulation, SQL, or JSON parsing.

```java
validateCheckoutCommand(command);
OrderSnapshot order = loadOrderSnapshot(command.orderId());
CheckoutQuote quote = quoteOrder(order);
persistAcceptedCheckout(command.requestId(), quote);
```

This is an architectural sketch, not a standalone runnable example. You need to understand transaction boundaries, idempotency, and when data is considered persisted before changing production code. Extracting methods **must not accidentally move operations outside a transaction**.

### 5.4. When Not to Extract?

- The code snippet is very short and its meaning is already obvious.
- The new helper merely forwards to one other method without adding useful abstraction.
- You must pass 10 parameters or use hidden state just to avoid a long method.
- An algorithm is better understood with steps kept together, and splitting makes invariant checks harder.
- Extraction pulls dependencies or I/O into previously pure code.

Do not target "shortest possible methods". Target **fewer concepts to reason about, and structure matching responsibilities**.

## 6. Rename: Good Names Are Part of the Comprehension Contract

Names are the first interface readers encounter. A name clarifies:

- **Action:** find, calculate, validate, persist, cancel, emit event?
- **Subject:** order, invoice, item quantity, payment request?
- **Unit:** cents, milliseconds, retry count, percentage?
- **Result:** pre-discount subtotal, discounted amount, shipping fee?
- **Side effects:** does the method merely look up data, or mutate state?

Examples:

| Unclear Name | Clearer Suggestion | Why |
| --- | --- | --- |
| `sum` | `subtotalCents` | Distinguishes merchandise total from payable total |
| `value` | `discountedSubtotalCents` | Prevents confusion with pre-discount price |
| `flag` | `hasMemberDiscount` | Boolean reads like a predicate |
| `time` | `paymentCapturedAt` | Pinpoints exact timestamp |
| `getFee` | `calculateStandardShippingFeeCents` | Expresses computation and unit |
| `process` | `recordReservationResult` | Shows subject and side effect |
| `id` | `customerId` or `requestId` | Avoids mixing identifier types |

### 6.1. Renaming Within a Safe Scope

An implementation approach:

1. Identify the old name and its **real meaning** across call sites.
2. Pick a name consistent with domain terminology.
3. Use symbol-aware refactoring tools when possible, rather than blind string find-and-replace.
4. Check references and places where names appear as strings (reflection, config, serialization, SQL, scripts, templates).
5. Compile/test and inspect the diff to ensure unrelated prose was not altered.

Renaming `subtotalCents` to `amountCents` can be a step backward if "amount" is too broad. Longer names are not always better; they need to be **accurate, consistent, and sufficiently distinct**.

### 6.2. Parameter Names, Properties, and Public APIs Have Different Boundaries

- **Local variables:** usually safer, provided they do not alter behavior via rare external reflection/macros.
- **Private methods:** most callers lie inside controlled code; still check reflection or framework conventions if any.
- **Public Java methods:** renaming can break source compatibility and binary linkage.
- **JSON fields or framework-bound parameter names:** renaming can break network APIs and historical data.
- **Database columns, event names, message keys:** renaming may require migrations and parallel compatibility windows.

If a public name is already misleading, you can **add a new API with the clearer name** and keep the old facade during transition. That is **contract evolution**, not merely local renaming.

### 6.3. Do Not Rename to Mask an Unclear Concept

If the team has not agreed whether "subtotal" includes tax, discounts, and shipping, swapping to another English word solves nothing. Confirm the **business model**, write contracts/tests, and then choose the fitting name.

## 7. Move Responsibility: Place Rules Where Ownership and Data Live

A key technique is **moving responsibility**: letting the component that owns the right decision perform it, rather than having controllers, utilities, or other services do it on its behalf.

### 7.1. Spotting Misplaced Responsibilities

Common signals:

- Controllers contain many lines calculating prices, discounts, or access permissions instead of coordinating requests/responses.
- A service repeatedly pulls internal fields from another class to compute that class's own rules.
- Identical rules are duplicated across APIs, batch jobs, and event consumers.
- Every policy change requires editing multiple unrelated call paths.
- A class acts purely as a "forwarder" while another component truly owns the semantics.
- Business domain code directly imports vendor email or HTTP SDKs.

These signals are **investigation prompts**, not absolute proof. A small controller doing minor data transformations is not necessarily wrong; a utility library can fit pure functions belonging to no single domain object.

### 7.2. Choose Ownership by Responsibility Cohesion

Guiding questions:

- Whose data and invariants does the rule use?
- Who must change when this policy changes?
- Does the method need access to another object's internal state?
- Does moving it invert dependencies in the wrong direction or create cycles?
- Can one spot test the policy without spinning up infrastructure?
- Is there a stable enough domain concept to name a policy after?

For example, the rule "members get 10% off when merchandise subtotal reaches 50,000 cents" can live in a `MemberDiscountPolicy`, avoiding repetition in controllers and exporters. This policy **does not need to know** how orders are persisted or how emails are sent.

### 7.3. Moving Responsibility Does Not Always Mean Adding Interfaces

If there is only one discount algorithm and no need to swap implementations dynamically, a plain class or method with a clear name can suffice. Creating `DiscountStrategyFactory`, `PolicyProvider`, and registries simply because you are refactoring adds coupling and complicates future edits.

**The goal is putting the right decision in the right place**, not raising class counts.

### 7.4. Distinguish Domain Decisions From Infrastructure Communication

A policy should answer "how much discount?"; a repository owns "how to persist?"; an adapter translates third-party protocols; orchestration coordinates processing steps. When moving responsibilities, guard boundaries:

```mermaid
flowchart LR
    A[HTTP Controller / Batch Job] --> B[Checkout Application Service]
    B --> C[Order Amount Policy]
    B --> D[Member Discount Policy]
    B --> E[Shipping Fee Policy]
    B --> F[Repository / Gateway]
    F -. Adapter .-> G[(Database / External API)]
```

The diagram shows just **one potentially suitable layout**. Not every small feature needs all these classes. What matters is that policy decisions do not depend backward on UI frameworks or connection details unnecessarily.

## 8. Running Example: A Checkout Method Carrying Too Many Decisions

Suppose a system has this **hypothetical policy for the lesson**:

1. Each line item has non-negative `unitPriceCents` and positive `quantity`.
2. The line-item list must contain at least one element.
3. Merchandise subtotal is the sum of `unitPriceCents × quantity`, in **cents**; if it overflows `long`, report an error instead of silently wrapping.
4. Members receive **10% off the merchandise subtotal** when subtotal is **50,000 cents or more**. Discount cents use integer division, i.e., rounded down per example rules.
5. Standard shipping fee is **3,000 cents** if **discounted subtotal is under 30,000 cents**; equal or above is free.
6. Payable total equals merchandise subtotal minus discount plus shipping fee.
7. This method only **calculates**; it does not write to DB or create payments.

These are illustrative rules, not a real-world business policy. All data shares the same cent unit; multi-currency products require richer monetary and rounding models.

### 8.1. Before Refactoring: Right Logic, Too Many Concepts in One Place

Below is the **pre-refactoring snapshot** of `CheckoutTotals.java`. It intentionally uses short local names and mixes multiple policies in one method to highlight improvement goals:

```java
import java.util.List;
import java.util.Objects;

public final class CheckoutTotals {
    private CheckoutTotals() {}

    public record LineItem(long unitPriceCents, int quantity) {
        public LineItem {
            if (unitPriceCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line item");
            }
        }
    }

    public static long calculateTotalCents(
            List<LineItem> items, boolean member) {
        Objects.requireNonNull(items, "items");
        if (items.isEmpty()) {
            throw new IllegalArgumentException("items must not be empty");
        }

        long s = 0L;
        for (LineItem i : items) {
            Objects.requireNonNull(i, "line item");
            s = Math.addExact(s,
                    Math.multiplyExact(i.unitPriceCents(), i.quantity()));
        }

        long d = (member && s >= 50_000L) ? s / 10L : 0L;
        long net = Math.subtractExact(s, d);
        long ship = net >= 30_000L ? 0L : 3_000L;

        return Math.addExact(net, ship);
    }
}
```

This version is not necessarily "bad" for a very small problem. Yet if rules change independently by membership, shipping, and call paths, one method holds at least **three responsibilities**: summing line items, deciding discounts, and deciding shipping fees. Names `s`, `d`, `net`, `ship` force readers to keep meanings in memory across steps.

The refactoring goal **is not changing the formula**. We will preserve the public class, public nested record, and signature `calculateTotalCents(List<LineItem>, boolean)` to reduce risk for existing callers.

### 8.2. Boundaries That Can Be Extracted

Reading the old version reveals these steps:

| Logic Cluster | Suggested Clear Name | Responsibility |
| --- | --- | --- |
| Validate list and sum lines | `LineAmounts.subtotalCents` | Merchandise subtotal |
| Check discount eligibility and divide by 10 | `MemberDiscountPolicy.discountCents` | Member discount rule |
| Compare discounted subtotal to 30,000 | `StandardShippingFeePolicy.feeCents` | Shipping policy |
| Combine outcomes | `CheckoutTotals.calculateTotalCents` | Coordinate total calculation steps |

Separation follows **distinct reasons to change**: discount terms can change while shipping stays fixed; line summation can be protected independently; shipping policy can be shared across call paths under the same contract.

## 9. After Refactoring: Clear Names, Small Orchestrator, Dedicated Responsibilities

Below is the **replacement snapshot** of `CheckoutTotals.java`. Do not compile alongside the "before refactoring" snapshot since both declare `CheckoutTotals`. The example keeps helpers **package-private in the same file** for readability and compilation ease; in larger codebases, move helpers into separate files in suitable packages.

```java
import java.util.List;
import java.util.Objects;

public final class CheckoutTotals {
    private CheckoutTotals() {}

    public record LineItem(long unitPriceCents, int quantity) {
        public LineItem {
            if (unitPriceCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line item");
            }
        }
    }

    // Preserve existing public API so callers do not need immediate migration.
    public static long calculateTotalCents(
            List<LineItem> items, boolean member) {

        long subtotalCents = LineAmounts.subtotalCents(items);
        long discountCents =
                MemberDiscountPolicy.discountCents(subtotalCents, member);
        long discountedSubtotalCents =
                Math.subtractExact(subtotalCents, discountCents);
        long shippingFeeCents =
                StandardShippingFeePolicy.feeCents(discountedSubtotalCents);

        return Math.addExact(discountedSubtotalCents, shippingFeeCents);
    }
}

final class LineAmounts {
    private LineAmounts() {}

    static long subtotalCents(List<CheckoutTotals.LineItem> items) {
        Objects.requireNonNull(items, "items");
        if (items.isEmpty()) {
            throw new IllegalArgumentException("items must not be empty");
        }

        long subtotalCents = 0L;
        for (CheckoutTotals.LineItem lineItem : items) {
            Objects.requireNonNull(lineItem, "line item");
            subtotalCents = Math.addExact(
                    subtotalCents,
                    Math.multiplyExact(
                            lineItem.unitPriceCents(), lineItem.quantity()));
        }
        return subtotalCents;
    }
}

final class MemberDiscountPolicy {
    private MemberDiscountPolicy() {}

    static long discountCents(long subtotalCents, boolean member) {
        return member && subtotalCents >= 50_000L
                ? subtotalCents / 10L
                : 0L;
    }
}

final class StandardShippingFeePolicy {
    private StandardShippingFeePolicy() {}

    static long feeCents(long discountedSubtotalCents) {
        return discountedSubtotalCents >= 30_000L ? 0L : 3_000L;
    }
}
```

### 9.1. What Improved?

- **Extract Method / Extract Class:** summing, discounting, and fee calculation have dedicated places with intent-revealing names.
- **Rename:** `s` to `subtotalCents`, `d` to `discountCents`, `net` to `discountedSubtotalCents`, `ship` to `shippingFeeCents`.
- **Move Responsibility:** discount and shipping rules live in dedicated policies instead of mixing inside the orchestrator.
- **Public contract preserved:** `CheckoutTotals.LineItem` and `calculateTotalCents` keep the same signatures and validation rules as the old example.
- **No added I/O:** policies are pure, testable with concrete values.
- **No self-invented framework:** only small static classes since each policy currently has a single variant.

Do not assume more classes automatically mean better maintainability. If a system never needs splitting, the old version may be simple enough. The value of this structure shines when rules **change independently or are shared across contexts with the same contract**.

### 9.2. Calculation Order Must Stay Intact

In the hypothetical policy:

1. Merchandise subtotal.
2. Member discount calculated on **merchandise subtotal**.
3. Discounted subtotal.
4. Shipping fee calculated on **discounted subtotal**.
5. Payable total.

If refactoring accidentally calculates shipping on the **pre-discount** subtotal, it violates policy intent and **can** change fees under other threshold configurations. Extracting helpers makes order easier to read yet does not guarantee correctness by itself; determine which scenarios can discriminate between both calculations via tests.

**Note on the illustrated threshold values:** discount applies only from 50,000 cents, so the discounted subtotal remains at least 45,000 cents, above the 30,000-cent free-shipping threshold. For valid inputs under this policy, computing shipping before or after discount **does not yet change the resulting fee**, even though the business model requires computing on the discounted subtotal. Hence, do not claim existing amount tests can catch every order-swapping bug; review the contract and add discriminating tests when real policies/thresholds make the two orders diverge. Never alter thresholds just to turn a test red during behavior-preserving refactoring.

### 9.3. Do Not Change Rounding Rules Just Because a Policy Class Exists

The operation `subtotalCents / 10L` uses integer division on non-negative values; that is the **round-down-to-cents rule** already present in the prior example. Switching to `BigDecimal` with different rounding, though potentially a better business choice elsewhere, **is no longer a behavior-preserving refactoring**.

Similarly, `Math.addExact` and `Math.multiplyExact` throw `ArithmeticException` on overflow. Replacing them with `+`/`*` risks silent overflow and breaks the contract. Preserve exception handling when moving code.

## 10. JUnit 5: Protecting Business Outcomes and Key Boundaries

Place the following tests in `CheckoutTotalsTest.java` using the **post-refactoring** version of `CheckoutTotals.java`. JUnit 5 must be configured in the project to run.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutTotalsTest {
    private static CheckoutTotals.LineItem line(long priceCents) {
        return new CheckoutTotals.LineItem(priceCents, 1);
    }

    @Test
    void chargesShippingJustBelowShippingThreshold() {
        long total = CheckoutTotals.calculateTotalCents(
                List.of(line(29_999L)), false);

        assertEquals(32_999L, total);
    }

    @Test
    void waivesShippingAtExactThreshold() {
        long total = CheckoutTotals.calculateTotalCents(
                List.of(line(30_000L)), false);

        assertEquals(30_000L, total);
    }

    @Test
    void doesNotApplyMemberDiscountBelowDiscountThreshold() {
        long total = CheckoutTotals.calculateTotalCents(
                List.of(line(49_999L)), true);

        assertEquals(49_999L, total);
    }

    @Test
    void appliesMemberDiscountAtExactThreshold() {
        long total = CheckoutTotals.calculateTotalCents(
                List.of(line(50_000L)), true);

        assertEquals(45_000L, total);
    }

    @Test
    void doesNotDiscountNonMemberAtThreshold() {
        long total = CheckoutTotals.calculateTotalCents(
                List.of(line(50_000L)), false);

        assertEquals(50_000L, total);
    }

    @Test
    void retainsIntegerCentRoundingRule() {
        long total = CheckoutTotals.calculateTotalCents(
                List.of(line(50_001L)), true);

        // 10% via integer division: 5,000 cents; total 45,001.
        assertEquals(45_001L, total);
    }

    @Test
    void preservesLineItemMultiplication() {
        var lineItems = List.of(
                new CheckoutTotals.LineItem(10_000L, 2),
                new CheckoutTotals.LineItem(10_000L, 1));

        assertEquals(30_000L,
                CheckoutTotals.calculateTotalCents(lineItems, false));
    }

    @Test
    void rejectsEmptyCart() {
        assertThrows(IllegalArgumentException.class,
                () -> CheckoutTotals.calculateTotalCents(List.of(), false));
    }

    @Test
    void rejectsInvalidQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> new CheckoutTotals.LineItem(10_000L, 0));
    }

    @Test
    void rejectsNullLineList() {
        assertThrows(NullPointerException.class,
                () -> CheckoutTotals.calculateTotalCents(null, false));
    }

    @Test
    void reportsOverflowInsteadOfWrappingAmount() {
        var items = List.of(new CheckoutTotals.LineItem(
                Long.MAX_VALUE, 2));

        assertThrows(ArithmeticException.class,
                () -> CheckoutTotals.calculateTotalCents(items, false));
    }
}
```

These tests state **expected behavior under the hypothetical contract**, rather than comparing outcomes against the same implementation. For instance, the test at `30_000L` protects the free-shipping threshold; `50_000L` protects the discount condition; `50_001L` protects integer division.

### 10.1. Comparing Before/After Without Falling Into the "Expected Equals Actual" Trap

In refactoring practice, you may record outputs of the old version on valid fixtures and compare them with the new version. However, **if the old version has a bug**, tests merely comparing the two preserve the bug. Thus, two forms of evidence are needed:

1. **Characterization:** both versions yield identical outputs on cases approved to stay unchanged.
2. **Specification/regression:** expected values derived independently from business rules, especially boundary cases prone to prior bugs.

Never generate expected values by calling the function under test itself:

```java
long expected = CheckoutTotals.calculateTotalCents(items, member);
long actual = CheckoutTotals.calculateTotalCents(items, member);
assertEquals(expected, actual); // Verifies virtually nothing.
```

In this example, **no real build or test commands were run**; this is instructional code for learners to set up and verify in an appropriate project. A real project report may only mark PASS after executing tests.

### 10.2. Unit Tests Do Not Replace Tests of Real Callers

If policies are used by controllers, export jobs, and event consumers, unit tests on `CheckoutTotals` only prove rules inside that class. Add tests at call boundaries to verify:

- Callers pass **amounts in the right units**.
- Taxes, fees, and discounts are neither double-counted nor omitted.
- Number and JSON formatting do not change unexpectedly.
- Legacy data is processed per contract.
- If the service performs I/O, transactions and external errors remain handled properly.

Moving a policy does not automatically prove every call path migrated to that policy.

## 11. Separating Steps Across Commits for Easy Verification and Rollback

Changing a large block all at once prevents reviewers from distinguishing structural changes from behavioral changes. For the checkout example, a safer sequence is:

1. **Record the goal:** "Separate summation, discount, and shipping logic so each policy has a clear change spot; preserve public signature and results."
2. **Add behavioral tests first:** discount boundary, free-shipping boundary, empty data, exceptions, and overflow.
3. **Rename local variables:** `s`, `d`, `net`, `ship` to names reflecting units and state; re-run checks.
4. **Extract Method for merchandise subtotal:** keep loop order and overflow detection intact.
5. **Extract discount logic:** preserve `member`, threshold, and integer division.
6. **Extract shipping fee logic:** preserve threshold and usage of discounted subtotal.
7. **Move Responsibility:** move helpers to appropriate policies/owners while temporarily keeping the old API.
8. **Inspect call sites and package dependencies:** create no dependency cycles, pull no I/O into policies.
9. **Run appropriate test layers:** new unit tests, regression tests, contract/integration tests of affected callers.
10. **Review diff against goal:** every edit is explainable without mixing unrelated rule edits.

```mermaid
flowchart TD
    A[Define goal and contract] --> B[Write input, output, and boundary tests]
    B --> C[Rename local variables]
    C --> D[Extract Method by intent]
    D --> E[Move Responsibility to owner]
    E --> F[Check dependencies and API]
    F --> G{Behavior and tests still pass?}
    G -->|No| H[Narrow diff, investigate, and recover]
    H --> C
    G -->|Yes| I[Review scope and release appropriately]
    I --> J[Measure change quality after several uses]
```

Some steps can be combined if changes are tiny and easily verifiable. What matters is **keeping checkpoints close enough to each transformation**, not committing every keystroke.

### 11.1. When Formatting Needs Standardization

If a formatter changes hundreds of lines, consider separating mechanical reformatting from business refactoring so diffs remain readable. Otherwise, a critical conditional edit can drown in whitespace noise.

### 11.2. Unusual Steps With Reasons Should Be Documented

If shipping fee calculation stays post-discount due to a contractual clause, a short comment **explaining why** may help while tests protect boundary values. You do not need comments translating "subtract discount then add shipping" when the code already states it clearly.

## 12. Moving Responsibilities Across Data Boundaries: Where Extreme Care Is Required

`Move Method` looks mechanical: cut a block from class A to class B and update calls. Yet in stateful systems, moving code can accidentally change **who owns data** and **when an operation takes effect**.

### 12.1. Do Not Break Transactions When Splitting and Moving

Suppose old code performs two actions inside one transaction:

```java
// Sketch: same transaction saves order and outbox event.
orderRepository.save(order);
outboxRepository.append(order.createdEvent());
```

If `append` is moved to a service running **outside the transaction**, the system may save the order successfully yet lose the event if the process stops between the two steps. Code may look "better separated" while breaking data invariants.

Before moving code with side effects, determine:

- Which operations does the transaction boundary cover?
- Can partial writes succeed and then fail?
- Does retrying with the same request ID produce duplicate side effects?
- Can callbacks/events arrive before persisted state commits?
- Where do rollback, outbox, or reconciliation mechanisms belong?

### 12.2. Never Move Validation After Side Effects

Going from:

```java
validateQuantity(command.quantity());
repository.reserve(command);
```

to:

```java
repository.reserve(command);
validateQuantity(command.quantity());
```

is not an equivalent refactoring. Invalid inputs may mutate data before getting rejected. Extracting validation into a helper is fine, yet **execution position** must stay intact when the contract requires validating before side effects.

### 12.3. Do Not Let New Policies Depend on HTTP or Databases

A pure fee-calculation policy that starts reading `System.getenv`, calling repositories, or querying HTTP config becomes harder to test and gains more failure modes. If a rule needs configuration, consider **passing a validated value object** into the policy, or letting the application service fetch data before invoking the policy.

Good boundaries reduce coupling from business logic down to infrastructure; never turn a pure calculation into a side-effectful operation without documenting it in the contract.

## 13. Renaming and Moving in Public APIs: Migrating Without Breaking Callers

Sometimes a public method name truly stops fitting, such as `getPrice` actually returning the payable total after all policies. If the API has external consumers, renaming in place can break builds or installed apps.

A controlled path is **adding the new name and keeping the old route delegating**. Illustrative library example:

```java
public final class CheckoutApi {
    /**
     * Legacy API name; still returns payable total in cents.
     */
    @Deprecated(since = "2.0")
    public long getPrice(CheckoutCommand command) {
        return calculatePayableTotalCents(command);
    }

    public long calculatePayableTotalCents(CheckoutCommand command) {
        // Call confirmed total-calculation policy.
        return pricingPolicy.quote(command).payableTotalCents();
    }
}
```

This is an **API sketch**, not a standalone runnable example; `CheckoutCommand` and `pricingPolicy` must be defined in the project. It shows the direction from an ambiguous name to a unit-explicit name, not a guarantee that simply adding `@Deprecated` completes compatibility.

Additional items to check:

- Can pre-compiled callers still see the class and method with the expected signature?
- If moving classes/packages, is a suitable adapter or bridge library present?
- Is the method name invoked via reflection, expression language, or serialization frameworks?
- Do JSON fields, event types, and database schemas change?
- When can the old name be removed—based on **evidence callers migrated** or mere guesswork?
- Did we accidentally leave the old name and new name with two diverging implementations?

In Java, renaming a public method usually breaks source compatibility and can break bytecode linkage. Thus, **internal refactoring** and **contract migration** should be planned separately.

### 13.1. Avoid Ambiguous Overloads Just to "Support Both"

Adding multiple overloads with unrelated reference types can make calls like `method(null)` ambiguous. Sometimes **a clear new name** plus an old adapter creates fewer surprises than two hard-to-distinguish overloads.

### 13.2. Do Not Sneak Return Type Changes

Changing `Order find(String id)` returning `null` on miss into `Optional<Order> find(String id)` is a **contract change**, not just a rename. You need a transitional API, tests for missing items and infrastructure errors, documentation, and a migration timeline if legacy callers require support.

## 14. When Good Refactoring Can Be Broken by Mis-Targeted Tests

Tests overly coupled to implementation can block the exact refactorings needed:

```java
// Fragile test sketch:
verify(checkoutService).doStepA();
verify(checkoutService).doStepB();
verify(checkoutService).doStepC();
```

If A/B/C are internal helpers and refactoring changes how steps are split, the test can fail even though final totals are completely accurate. For fee calculations, prioritize assertions on **totals, discounts, boundary conditions, errors, and meaningful side effects**.

However, if call order is a real invariant—for instance, checking permissions before returning sensitive data, or saving outbox within the order transaction—then tests on ordering and boundaries can be very valuable. There is no rule saying "never test interactions".

### 14.1. Test Layering for High-Impact Changes

| Verification Type | What Does It Protect? | Limitations |
| --- | --- | --- |
| Policy unit tests | Calculation rules, boundary values, rounding, exceptions | Do not prove callers pass right amounts |
| Characterization tests | Existing behavior on specific fixtures | May protect unconfirmed bugs |
| Contract tests | Names/states/schemas/APIs relied upon by callers | Depend on defined contract scope |
| Integration tests | Wiring service, DB, serialization, and transactions | Environment cost; do not cover every scenario |
| Failure/concurrency tests | Behavior under timeouts, retries, contention | Do not prove all execution schedules |
| Profiling/load tests | Resource/latency behavior under load | Do not replace correctness verification |
| Code review | Naming, responsibilities, change risk, abstraction cost | Requires clear evidence and goals |

### 14.2. Rising Coverage Does Not Mean Refactoring Succeeded

A refactoring can add helpers and getter tests so coverage rises, yet changing one rule still edits five places. Metrics like coverage, complexity, and line counts help surface signals, yet true value must be judged by **understandability, change radius, and reduced risk**.

## 15. Common Mistakes When Using the Three Techniques

| Mistake | Why Harmful | How to Improve |
| --- | --- | --- |
| Splitting methods mechanically by line threshold | Spawns intentless helpers and adds jump points | Split by responsibility and single abstraction level |
| Naming everything `handle`/`process` | Callers cannot tell side effects or subjects | Name by action, subject, and unit |
| Renaming without checking callers | Breaks public APIs, reflection, or JSON binding | Classify scope and build migration plan |
| Moving code to a new class while keeping old coupling | Only raises class counts and forwarding calls | Move responsibility along with needed data/contracts |
| Merging two syntactically similar rules with different meanings | Introduces wrong business changes | Confirm pre/post-tax amounts, statuses, deadlines... |
| Creating strategy/factory for non-existent variants | Raises comprehension and maintenance cost | Use simple class/function when sufficient |
| Mixing bug fixes into broad refactoring | Hard to isolate cause when tests fail | Separate behavior changes from structural changes |
| Changing side-effect ordering | Breaks transactions, idempotency, or validation | Check invariants, integration/failure tests |
| Refactoring without boundary cases | `>`/`>=` or rounding bugs slip through | Test below/at/above thresholds and unusual data |
| Tests asserting private helper call counts | Blocks valid structural changes | Test outcomes/side effects per contract |
| Changing money models while forgetting units | Mixes cents with dollars or alters rounding | Unit-explicit types, arithmetic tests, and historical data |
| Moving methods into packages creating cycles | Later blocks compiling and changing modules cleanly | Check dependency direction before/after |
| "Cleaning up" comments explaining workarounds | Future maintainers lose rationale for constraints | Preserve why-context and protective tests |
| Refactoring for quality scores | Numbers look prettier yet editing gets harder | Evaluate touched areas, review time, and regression bugs |

### 15.1. The Value of Well-Placed Comments

Code with a surprising boundary condition may warrant a comment explaining **why the threshold includes equality**, if not obvious from the contract. You do not need comments saying "call discount function" next to `discountCents(...)` when the name already tells the action.

### 15.2. Do Not Refactor in a Burning Area While Abandoning Risk Control

If production faces a severe outage, prioritize restoring contracts and containing impact. Wide responsibility moves lacking tests, observability, or rollback can make incidents harder to control. Fix narrowly first, add regression tests, and plan structural debt paydown later.

## 16. When to Stop, Measure Results, and Stop Splitting Further?

Refactoring without a "stopping point" easily becomes a perfection-chasing project. Define criteria before starting.

### 16.1. Goal-Tied Stopping Points

For example, set a goal: "Member discount rule is edited in one place, unit tests run without controller/DB setup, and old callers receive the same results". Once achieved with matching evidence, you do not need to keep spawning more interfaces or classes.

Good stopping signals:

- Newcomers can trace the main processing path from chosen names.
- Independently changing policies have clear ownership locations.
- Small changes no longer touch duplicate rules across multiple places.
- Tests protect results, boundaries, errors, and contracts without locking internal implementation.
- No circular dependencies or hidden I/O remain inside policies per refactoring scope.
- Supported public APIs still work or have a verified migration plan.
- Comprehension cost or risk dropped commensurately with time invested.

### 16.2. Evaluating After Several Real Changes

Do not report "productivity jumped 50%" just because a refactoring PR merged. To evaluate, inspect:

| Hypothesis | Post-Refactoring Evidence | Note |
| --- | --- | --- |
| Discount edits touch fewer spots | Number of files actually edited on the next policy update | File count is only a proxy; difficulty varies |
| Easier reviews | Reviewers clearly grasp boundaries and policies during edits | Needs concrete feedback, not impressions |
| Faster, easier tests | No DB needed to test pricing; CI stable | Do not confuse unit tests with integration guarantees |
| Fewer behavioral regressions | Meaningful regression tests; bugs caught pre-release | Fewer incidents can also reflect fewer edits |
| Easier infrastructure swaps | Policies import no external adapters; clear contract tests | True benefit shows when an actual swap occurs |
| Performance unharmed | Benchmarks or latency under matching workload | Skip measuring if code has negligible impact |

If extracting another class forces opening three extra files to read a simple flow, you may have gone too far. **Simplicity means enough to protect behavior and stay understandable**, not minimizing lines or maximizing abstractions.

### 16.3. Criteria for Deciding Not to Refactor

Keep the current structure if:

- The contract is clear and rarely changes.
- The software is scheduled for retirement per confirmed plans.
- Migration costs outweigh justified benefits over remaining lifespan.
- Sufficient tests/observability do not yet exist to move safely; build evidence first.
- The proposal only alters style or raises class counts without solving a concrete problem.

Choosing not to refactor **never** means ignoring security flaws, data loss, or active business bugs. Those issues must still be addressed according to impact.

## 17. Review Checklist for Extracting Methods, Renaming, and Moving Responsibilities

1. **What is the concrete goal?** Which comprehension cost, edit radius, or risk does it lower?
2. **Which contract must hold?** Inputs, outputs, exceptions, units, rounding, ordering, side effects?
3. **Are bug fixes separated from refactoring?** Are behavioral changes flagged distinctly?
4. **Are existing tests trustworthy enough?** Boundaries, invalid data, overflow, nulls, and key callers?
5. **Are new methods named by intent?** Or just `part1`/`helper2`?
6. **Does each method do one consistent job?** Or still mix abstraction levels?
7. **Are renames semantically and unit-accurate?** Do names overclaim or hide side effects?
8. **Is the rename scope safe?** Public APIs, reflection, JSON/schemas, and binary callers checked?
9. **Does the new responsibility live with the right owner?** Rules in policy/domain rather than controller/adapter when appropriate?
10. **Did it add coupling or dependency cycles?** Did moving pull packages in the wrong direction?
11. **Are execution order and transactions intact?** Validation, persistence, event emission, retries?
12. **Do tests protect behavior or internal details?** Which assertions carry real value?
13. **Why must the new abstraction exist?** Evidence of independent change, real duplication, or I/O boundary?
14. **Is the edit compatible with old callers?** Are facades and migration plans needed?
15. **Is the diff small enough to review?** Are formatting, renames, extractions, and business changes separated?
16. **Is there a real verification plan?** Integration/failure tests, metrics, and rollback when production is affected?
17. **When is it considered done?** Are there stopping criteria tied to the initial goal?

## 18. Scenario Exercises

### Exercise 1 — Extracting a Method by Intent

A 90-line `createInvoice` method normalizes addresses, sums line items, computes tax, persists to DB, and sends an email. Identify responsibility groups, propose step names, choose which steps can become pure functions, and state which transaction/side-effect boundaries must remain intact.

### Exercise 2 — Renaming to State the Right Unit

An API has `setTimeout(long time)`, where caller A passes milliseconds and caller B passes seconds. Explain why local variable renaming alone cannot resolve the conflict; propose an API using `Duration` or unit-explicit names, along with a compatibility strategy if the API is already public.

### Exercise 3 — Move Policy or Create a Utility?

Three controllers calculate free shipping using similar snippets, yet one path uses post-discount price and two paths use pre-discount price. Identify conditions permitting consolidation into one policy, when two distinct policies must stay, and what tests are needed for protection.

### Exercise 4 — Refactoring or Bug Fix?

An old method uses `total > 50000` for discounts, yet approved docs state discounts apply **from 50,000 cents**. The author both extracts a method and flips to `>=`, labeling the PR "pure refactor". Distinguish the two change types and design an appropriate RED → GREEN → refactor sequence.

### Exercise 5 — Brittle Test Tied to Helper Details

A mock test asserts `calculateSubtotal` is called once. After refactoring, a new method uses a different summation yet final price stays identical. State when the test should be updated/removed and write assertions matching monetary, discount, and shipping contracts.

### Exercise 6 — Transaction Shift When Moving Responsibility

An old class saves the order and outbox record in the same transaction. The team moves `appendOutbox` to a background task to "split classes". Analyze event-loss risks, define invariants, propose an appropriate boundary, and specify required integration/failure tests.

### Exercise 7 — "More Splits Always Equal Cleaner"?

A clear 25-line function gets split into 12 helpers `step1` through `step12`, each 1–3 lines long. Per-method complexity scores drop, yet readers must open 6 files. Evaluate against real quality goals, decide what to keep/merge, and describe how to verify impact.

### Exercise 8 — Old Callers Still Need the API

A library exposes `calculateTotalCents(List<LineItem>, boolean)`; the team wants to switch to `quoteCheckout(CheckoutCommand)` returning a multi-field object. Analyze source/binary compatibility, the new contract, transitional facades, and criteria to remove the old API. What is internal refactoring vs. API evolution?

### Exercise 9 — Discrepancy Due to Fee Calculation Order

After extracting policies, code computes the shipping fee before subtracting the member discount. Under **current thresholds** (10% discount only from 50,000 cents, free shipping from 30,000 cents), prove whether any valid input causes the two calculation orders to yield different shipping fees. Explain why green tests alone do not fully prove the design keeps the intended logic. Next, **suppose a new policy** raises the free-shipping threshold to 48,000 cents while keeping the 10% discount from 50,000 cents: write a test for a 50,000-cent member order, compare pre-discount vs. post-discount fee calculations, and explain why changing the threshold is a separate business change rather than pure refactoring.

### Exercise 10 — Deciding Whether to Refactor Yet

A legacy service has barely changed in two years and is scheduled to decommission in one quarter. A proposal suggests rewriting it into 15 classes following a new pattern, while regression tests are lacking. Compare costs/risks, propose worthwhile small steps, and state conditions that would reverse the refactoring decision.

For each exercise, answer using the structure **goal → contract to preserve → chosen or rejected technique → verification approach → compatibility/operational risks → completion criteria**.

## 19. Key Takeaways

- **Refactoring must be purposeful:** extract, rename, or move responsibilities to reduce comprehension effort, edit radius, and bug risk—not to hit style numbers.
- **Contracts define what "preserving behavior" means:** boundary values, exceptions, units, rounding, side effects, transaction ordering, and legacy callers can all matter.
- **Extract Method by intent:** names state meaningful processing steps and keep orchestrating methods at a consistent abstraction level.
- **Rename per real concepts:** names state accurate data, units, actions, and side effects; public API renames require compatibility checks.
- **Move Responsibility by owner:** policies belong where rules are decided, adapters at infrastructure boundaries, orchestration coordinating; avoid circular dependencies and pointless middlemen.
- **Never equate refactoring with bug fixing:** behavior changes require separate rationale, tests, and review.
- **Tests protect behavior, not implementation:** prioritize boundary cases, exceptions, invariants, and meaningful side effects.
- **Moving side-effectful code requires extra care:** transactions, idempotency, outbox, retries, and validation must not shift accidentally.
- **Do not maximize abstractions:** KISS/YAGNI still apply. Sometimes one clearer name beats four new classes.
- **Work in verifiable steps:** state goal, protect behavior, rename, extract, move, run checks, and evaluate impact.
- **Measure real post-refactoring value:** a modifiable codebase is one where subsequent requirements need fewer cross-cutting edits, reviews get easier, and regressions are caught early.

A valuable refactoring does not merely make source code "look tidy" at merge time. It enables the next maintainer to **read names to grasp intent, find the exact place to update a rule, and have evidence that prior commitments remain intact**. That is how extracting methods, renaming, and moving responsibilities contribute to source code that is **reliable, understandable, and easy to change**.
