# Understanding Requirements, Scope, and Risk of a Change

> **Chapter:** Code Review  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the attributes that determine whether source code is reliable, understandable, and easy to change.

When reviewing a pull request (PR), the first thing people often do is open the **Files changed** tab. We look at added or deleted lines, hunt for syntax issues, naming style, and suspicious logic. However, a diff only shows **how the code changed**; it does not answer **why it had to change, how far the change is allowed to reach, and what might be affected**.

For example, a PR is titled “Add free shipping from 500,000 VND” and modifies only two lines of Java. The new code compiles, and the large-quote test is green. However, the condition is evaluated on the total **before discount**, whereas the requirement explicitly states **after discount**. A 600,000 VND order with a 150,000 VND discount could wrongly receive free shipping. A reviewer who inspects only the form of the code without checking the requirement will easily miss the defect.

**High-quality code review starts with understanding the change, and only then evaluates the implementation.** The reviewer must build a sufficiently accurate picture of the goal, the behaviors that must be preserved, the places that could be impacted, and the verification evidence. As a result, comments focus on correctness, reliability, security, and changeability—rather than merely syntax preferences.

After this lesson, you will be able to:

- Translate change requirements into **testable contracts and acceptance criteria**.
- Distinguish **business scope**, **modified-code scope**, and **impact scope**.
- Identify high-risk areas such as access control, money, historical data, external failures, and side effects.
- Read diffs in the context of call paths, dependencies, data, and deployment conditions.
- Propose tests and review comments grounded in concrete examples rather than intuition.
- Clearly state what has been verified and which assumptions still require clarification.

## 1. Four Questions Before Evaluating a Single Line of Code

A reviewer should be able to answer these four questions:

| Question | Meaning | A Good Answer |
| --- | --- | --- |
| **Why?** | What problem needs to be solved? | Orders reaching the post-discount threshold should receive free standard shipping |
| **What changes?** | What behavior, data, or interface is allowed to differ? | Only the new quote rule for `STANDARD` mode |
| **What is affected?** | Which callers, error branches, data stores, or integrated systems are involved? | Checkout, order preview, fee lock-in; do not recalculate old invoices |
| **What is the risk?** | If misunderstood or misimplemented, what are the consequences and required evidence? | Incorrect charges, mismatched finalized totals; need threshold, mode, and order-save tests |

If the answers are unknown, the reviewer can ask for clarification. **Do not infer a new business rule from variable names or a single test**, especially when documentation has not specified how key cases should behave.

### Review Is Not Just Checking “Does the Code Run?”

A Java change can compile, pass style checks, and pass existing unit tests yet still:

- Fail to satisfy the user story or acceptance criteria.
- Alter a flow outside the PR's scope.
- Miss error cases, boundary values, or access-control checks.
- Introduce side effects causing duplicate writes, data loss, or incorrect notifications.
- Break compatibility of an existing API with un-upgraded clients.
- Increase coupling, making future edits harder even though today's feature works.

**Review evidence** must flow from need to contract, from contract to implementation, and from implementation to appropriate verification.

## 2. Reading Requirements in a Testable Way

Requirements often come from issues, PR descriptions, specifications, technical decisions, or discussions with business owners. Each source may carry different authority and timestamps. When sources conflict, identify the **authoritative source** instead of picking whichever sentence matches the code in front of you.

### 2.1. Separating the Goal from the Proposed Solution

Suppose an issue states:

> When a customer places a standard-delivery order with a post-discount merchandise subtotal of 500,000 VND or more, the system charges no shipping fee. Express delivery continues to be charged as before. Finalized orders must not be recalculated under the new policy.

The issue expresses the **desired behavior**. It does not necessarily demand creating a new class, using a specific `if`, or altering a particular API. Reviewers should distinguish:

- **Goal:** apply free standard shipping at the right threshold.
- **Constraints:** evaluate on post-discount subtotal, leave express delivery unchanged, do not alter historical data.
- **Technical solution:** may involve editing the existing policy, adding tests, and updating call sites, as long as the contract holds.

A PR that unilaterally redesigns the invoice table or adds a new network service needs its own rationale and scope, even if the author believes that solution is “better architecture.”

### 2.2. Turning Prose into Acceptance Criteria

From the issue above, we can build a table:

| Condition | Illustrative Input | Expected Behavior |
| --- | --- | --- |
| Below threshold | 499,999 VND **after discount**, standard delivery | Standard fee still charged |
| Exact threshold | 500,000 VND **after discount**, standard delivery | Free shipping |
| Above threshold | 500,001 VND **after discount**, standard delivery | Free shipping |
| Express delivery | 600,000 VND after discount, express delivery | Express fee preserved |
| Finalized invoice | Order created before policy change date | Recorded fee preserved |
| Invalid input | Negative discount or discount exceeding subtotal | Do not produce a valid-looking fake quote |

In this lesson, assume the standard fee is **30,000 VND** and the express fee is **50,000 VND**. This is an **illustrative policy**, not real product data.

These criteria give the reviewer a basis for judging **right/wrong**. A test like “700,000 VND order gets free shipping” is helpful, but it does not prove the **exact threshold** condition or the use of the post-discount amount.

### 2.3. Flagging Ambiguities Instead of Inventing Rules

For example, the issue might not yet specify:

- What is the shipping fee when merchandise subtotal is 0?
- Are all discount types deducted before checking the threshold?
- Does the threshold apply at order placement time or payment time?
- If the policy changes between quoting and finalizing the order, which price takes effect?
- Are there differences by delivery region or product category?

Reviewers must distinguish **ambiguities that change implementation decisions** from questions unrelated to the current scope. Points affecting money, authorization, or compatibility should be confirmed before accepting the PR.

## 3. Three Layers of Scope That Must Not Be Conflated

The phrase “scope of a change” has at least three meanings:

1. **Requirement scope:** which behaviors are allowed to change and which must be preserved.
2. **Implementation scope:** which files, methods, schemas, dependencies, and configurations the author edits.
3. **Impact scope:** all call paths and components that may be affected, including places **not appearing in the diff**.

| Scope Layer | Example in the Shipping Fee Change |
| --- | --- |
| Requirement | Free `STANDARD` shipping when post-discount total reaches 500,000 VND |
| Implementation | Edit `ShippingFeePolicy`, add `ShippingFeePolicyTest` |
| Impact | Checkout, preview screen, order creation service, persisted fee data, reports if they re-invoke the policy |

**A PR editing one file does not mean the impact scope is only one file.** A constant used by multiple processing paths can change behavior for every caller. Conversely, a reasonable change spanning multiple files is not automatically a code smell; updating APIs, tests, docs, and related adapters together is often necessary.

### 3.1. Diagramming to See Beyond the Diff

```mermaid
flowchart TB
    A["Free standard shipping requirement"] --> B["ShippingFeePolicy"]
    C["Checkout"] --> B
    D["Admin preview"] --> B
    E["Quote generation batch"] --> B
    C --> F["Order creation"]
    F --> G["Persisted fee in order"]
    H["Historical reports"] --> G
```

The diagram illustrates **responsibility relationships**: new quotes use the current policy, whereas historical reports must read the persisted fee. If historical reports call `ShippingFeePolicy` to recalculate, that is a path to investigate before editing.

### 3.2. Reading the Diff Along With Callers

The reviewer should trace the path:

```text
Input from request / UI
          |
          v
Construct normalized business data
          |
          v
Call the modified method
          |
          v
Compute return value
          |
          v
Persist / send / display / continue error handling
```

Do not only check whether the operator inside the method is right; check **whether callers pass the right kind of data** and **whether the result is misused downstream**.

## 4. Identifying Risk: Consequences First, Priority Labels Second

In review, *risk* is not merely the chance of throwing an exception. It combines **the likelihood of a discrepancy** and **the severity of consequences if it occurs**, along with the certainty of current evidence.

Domains that commonly warrant priority:

| Risk Domain | Review Question | What Discrepancies Can Cause |
| --- | --- | --- |
| **Money and numbers** | Are units, rounding, thresholds, overflow, and historical data protected? | Wrong charges, wrong reports, painful reconciliation |
| **Authorization** | Does the caller have permission on the exact object? Is it checked server-side? | Unauthorized data access or actions |
| **Data** | Are schemas, migrations, field defaults, or post-error state altered? | Data loss/corruption, poor compatibility |
| **Side effects** | Could DB writes, events, payments, or emails repeat or reorder? | Duplicate transactions, wrong notifications |
| **APIs and integrations** | Do signatures, JSON, error codes, timeouts, or retryability change? | Broken legacy clients, misinterpreted states |
| **Concurrency** | Is there shared state, a race condition, or a need for atomic operations? | Inconsistent results, overwritten updates |
| **Data security** | Are secrets logged or sensitive data returned? | Information leakage |
| **Performance/resources** | Does query count or resource consumption increase? | Slowdowns, overload, out-of-memory errors |
| **Operations** | Are configs, dependencies, rollout, or rollback changed? | Failed deployments or hard recovery |

Not every PR needs every domain analyzed to the same depth. **Inspection rigor should match the impact of the change.**

### 4.1. Three Questions to Set Priority

1. **If it is wrong, what is the consequence?** A mistake in internal formatting differs from a mistake in authorization or billing.
2. **Can that path be triggered?** Who supplies the input, how often is it called, and is untrusted data involved?
3. **How certain are we right now?** Are there tests, specs, data, or execution-path analyses; what remains an assumption?

A tool warning labeled `HIGH` needs context; a line with no warnings can still pose high risk if it violates business logic. Do not use **number of changed lines**, **warning count**, or **PR length** as the sole measure of risk.

### 4.2. Indicative Priority Table

| Situation | Suggested Focus Level | Evidence to Request |
| --- | --- | --- |
| Changing data filtering by owner permissions | Very high | Negative authorization tests, evaluation of authentication and call paths |
| Changing a fee threshold | High | Boundary cases, units and post-discount data, persisting finalized fees |
| Switching a client from sync to async | High or medium depending on side effects | Ordering, timeouts, retries, handling undetermined outcomes |
| Renaming a local variable without API impact | Usually low | Clear diff, compilation or corresponding checks |
| Formatting with an agreed formatter | Usually low on business risk | Formatter convention and logic-preserving diff |

This is not a mandatory scoring rubric. A tiny change to log formatting can be critical if logs contain secrets or must preserve structure for monitoring systems.

## 5. Java Scenario: Reading a PR by Requirements, Not Only by Diff

Consider a PR adding free standard shipping. For consistency in the example, define two modes:

```java
// DeliveryMode.java
public enum DeliveryMode {
    STANDARD,
    EXPRESS
}
```

The application has a method receiving:

- `subtotalBeforeDiscountVnd`: merchandise total before discount.
- `discountVnd`: order discount amount.
- `mode`: delivery mode.

The desired contract requires evaluating free shipping from the **post-discount total**. To prevent negative amounts, discounts must be checked to be non-negative and not exceed the merchandise subtotal.

### 5.1. A Plausible-Looking Change with Wrong Semantics

A proposed method:

```java
// ProposedShippingFeeService.java — example with an intentional bug
import java.util.Objects;

public final class ProposedShippingFeeService {
    public long calculateFeeVnd(
            long subtotalBeforeDiscountVnd,
            long discountVnd,
            DeliveryMode mode) {

        if (subtotalBeforeDiscountVnd < 0L || discountVnd < 0L
                || discountVnd > subtotalBeforeDiscountVnd) {
            throw new IllegalArgumentException("Invalid amount");
        }
        Objects.requireNonNull(mode, "mode");

        if (mode == DeliveryMode.STANDARD
                && subtotalBeforeDiscountVnd >= 500_000L) {
            return 0L;
        }
        return mode == DeliveryMode.EXPRESS ? 50_000L : 30_000L;
    }
}
```

This code gets several things **technically right**: validating non-negative inputs, applying free shipping only to `STANDARD`, and preserving the express fee. However, it evaluates the threshold against **`subtotalBeforeDiscountVnd`**.

For a 600,000 VND order with a 150,000 VND discount:

```text
Subtotal before discount: 600,000 VND
Discount:                 150,000 VND
Subtotal after discount:  450,000 VND

Expected per requirement: 30,000 VND STANDARD fee
Proposed code output:          0 VND STANDARD fee
```

This is a **correctness bug** even though the patch might change only a few characters and pass every formatter rule.

### 5.2. An Implementation Matching the Illustrative Contract

```java
// ShippingFeeService.java
import java.util.Objects;

public final class ShippingFeeService {
    private static final long FREE_STANDARD_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;
    private static final long EXPRESS_FEE_VND = 50_000L;

    /**
     * Returns the shipping fee for a new quote, in VND.
     * Does not persist orders or modify external state.
     *
     * @throws IllegalArgumentException if subtotal or discount is invalid
     * @throws NullPointerException if mode is null
     */
    public long calculateFeeVnd(
            long subtotalBeforeDiscountVnd,
            long discountVnd,
            DeliveryMode mode) {

        if (subtotalBeforeDiscountVnd < 0L || discountVnd < 0L
                || discountVnd > subtotalBeforeDiscountVnd) {
            throw new IllegalArgumentException("Invalid amount");
        }
        Objects.requireNonNull(mode, "mode");

        long subtotalAfterDiscountVnd =
                subtotalBeforeDiscountVnd - discountVnd;

        if (mode == DeliveryMode.EXPRESS) {
            return EXPRESS_FEE_VND;
        }

        return subtotalAfterDiscountVnd >= FREE_STANDARD_THRESHOLD_VND
                ? 0L
                : STANDARD_FEE_VND;
    }
}
```

Here, subtracting two non-negative numbers with `discountVnd <= subtotalBeforeDiscountVnd` cannot produce a negative result or overflow in the defined `long` domain. If a **payable total** is later calculated by adding the fee, whoever owns that addition must consider overflow, for instance with `Math.addExact(...)`.

Do not apply every rule from this example by default to a real product. Regional fees, discount types, taxes, refunds, or policy effective dates require dedicated specifications.

### 5.3. A Test Suite Giving Reviewers Direct Evidence

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeeServiceTest {
    private final ShippingFeeService service = new ShippingFeeService();

    @Test
    void afterDiscountJustBelowThresholdPaysStandardFee() {
        assertEquals(30_000L, service.calculateFeeVnd(
                600_000L, 100_001L, DeliveryMode.STANDARD));
    }

    @Test
    void afterDiscountAtThresholdGetsFreeStandardShipping() {
        assertEquals(0L, service.calculateFeeVnd(
                600_000L, 100_000L, DeliveryMode.STANDARD));
    }

    @Test
    void afterDiscountAboveThresholdGetsFreeStandardShipping() {
        assertEquals(0L, service.calculateFeeVnd(
                600_000L, 99_999L, DeliveryMode.STANDARD));
    }

    @Test
    void thresholdUsesAfterDiscountNotBeforeDiscount() {
        assertEquals(30_000L, service.calculateFeeVnd(
                600_000L, 150_000L, DeliveryMode.STANDARD));
    }

    @Test
    void expressShippingDoesNotUseStandardFreeThreshold() {
        assertEquals(50_000L, service.calculateFeeVnd(
                600_000L, 100_000L, DeliveryMode.EXPRESS));
    }

    @Test
    void discountCannotExceedSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> service.calculateFeeVnd(
                        100_000L, 100_001L, DeliveryMode.STANDARD));
    }

    @Test
    void negativeDiscountIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> service.calculateFeeVnd(
                        100_000L, -1L, DeliveryMode.STANDARD));
    }

    @Test
    void nullDeliveryModeIsRejected() {
        assertThrows(NullPointerException.class,
                () -> service.calculateFeeVnd(
                        100_000L, 0L, null));
    }
}
```

The test `thresholdUsesAfterDiscountNotBeforeDiscount` **catches the specific discrepancy** of the proposed version. This is targeted evidence, not just inflating test counts.

### 5.4. Reviewers Must Also Inspect Call Sites

A caller:

```java
long feeVnd = feeService.calculateFeeVnd(
        cart.getSubtotalVnd(),
        cart.getDiscountVnd(),
        mode);
```

A clear method signature **does not by itself prove** that the two getters return the right amounts. The reviewer should ask:

- Does `getSubtotalVnd()` return the pre-discount total or has some discount already been subtracted?
- Does `getDiscountVnd()` include shipping vouchers or other discount types?
- At what moment is the data locked in so it cannot change between fee calculation and order creation?
- If the caller previously had its own free-shipping logic, has that logic been removed or is it still applied a second time?

These questions target **semantics and data paths**, not renaming a variable for aesthetics.

## 6. Identifying Behaviors That Must Be Preserved Outside the New Feature

A feature-adding PR must usually also **protect behaviors outside the scope of the change**.

In the shipping fee example:

| Behavior | Allowed to Change? | Needs Proof |
| --- | :---: | --- |
| Free `STANDARD` based on post-discount total | Yes | Below, at, and above threshold tests |
| `EXPRESS` fee rate | No | Express delivery mode test |
| Rejecting negative inputs and excessive discounts | No, unless requested | Exception and post-error state tests |
| Persisted fees in old orders | No | Historical flow reads saved amount |
| Sending confirmation emails | No | No duplicate sends or unrequested content changes |
| Order saving and event publishing sequence | No | Verify if patch touches orchestration |
| Permissions to create or view orders | No | Do not drop authorization checks when updating services |

This is **negative scope**: things that must not silently change. If a PR modifies a shared helper, out-of-scope behaviors can shift unexpectedly; reviewers should request evidence or narrow the design.

### 6.1. Historical Data Is Not a New Quote

A dangerous example:

```java
// Wrong if the goal is to display the fee charged on a historical invoice.
long historicShippingFeeVnd = feeService.calculateFeeVnd(
        invoice.getSubtotalBeforeDiscountVnd(),
        invoice.getDiscountVnd(),
        invoice.getDeliveryMode());
```

Finalized orders must use the **actual recorded fee** captured when the transaction completed:

```java
// Hypothetical method on the invoice model.
long historicShippingFeeVnd = invoice.getChargedShippingFeeVnd();
```

Changing policy today can cause a new-quote function to return a different value. If historical reports recalculate using current policy, finalized data can be misrepresented. Reviewers need to identify **where immutable transaction data is owned** and how it is accessed.

## 7. Small Changes Can Still Propagate Across APIs and Data

Risk does not live solely in return values. A “rename for clarity” PR can impact APIs:

| Type of Change | Risk to Consider |
| --- | --- |
| Renaming a `public` Java method | Are callers and pre-compiled libraries still compatible? |
| Changing a return type | Do callers lose information or fail to compile? |
| Renaming/changing JSON fields | Can older clients still send/read the data? |
| Changing the meaning of `null` | Can callers distinguish “no data” from “error”? |
| Changing exceptions or HTTP statuses | Are retries, error handling, and monitoring affected? |
| Adding a required field to a request | Do independently deployed clients need upgrades? |
| Changing storage schema | Are legacy data, migrations, and rollback safe? |
| Changing a transitive dependency | Does it alter APIs, runtime behavior, or known vulnerabilities? |

A change that preserves the signature can still **break the behavioral contract**. For instance, switching from returning an empty list when nothing is found to throwing an exception is an impactful change; catching a connection error and returning an empty list is also dangerous because it masks failures.

### 7.1. Do Not Look Only at Filenames in the Diff

If modifying an interface or DTO shared across modules, search for dependents in accessible code and consult contract documentation. If changing build configuration, watch plugins, runtime dependencies, and environment versions. If changing an HTTP endpoint, consider callers outside the repository that cannot be found via internal search.

No tool sees every client if those clients lie outside accessible scope. When evidence is lacking, reviewers should **explicitly state assumptions**, not assert “no clients are affected.”

## 8. Reviewing Side Effects and Failure Paths

In workflows that write data, asking “did the function return the right value?” is not enough. Consider an order-creation flow:

```text
1. Authenticate user and authorize order creation.
2. Validate cart and calculate totals.
3. Determine valid shipping fee.
4. Persist order with finalized fee.
5. Publish event or send notification once state is appropriate.
```

A refactor might accidentally swap steps 3 and 4, persisting the order with a default fee before the real fee is confirmed. Or it could execute step 5 twice after a retry.

### 8.1. Error Path Inspection Table

| When Does Failure Occur? | Questions Reviewers Should Ask |
| --- | --- |
| Invalid request data | Is it rejected before writing or calling external services? |
| Fee cannot be computed | Does it return a real error or default to `0 VND` as if free? |
| Saving order fails | Have any side effects already occurred and are they handled properly? |
| Publishing event fails | Is the saved order reconciled or re-published as designed? |
| Client times out after sending request | Is it certain the order was not created, or is state undetermined? |
| Request is retried | Could two orders be created or two charges be made? |

**Not receiving a response does not prove an operation did not occur.** With HTTP, queues, or payments, reviewers must look at idempotency, post-failure state, and appropriate query/reconciliation mechanisms. These guarantees depend on real infrastructure; they cannot be inferred merely from having a `try/catch` in Java.

### 8.2. Distinguishing Unit Tests from Integration Tests

A unit test mocking a repository can prove the code intends to call `save()` once in a given scenario. It does not prove the transaction committed, that other systems see consistent data, or that retries do not create duplicate records.

For changes with critical side effects, reviewers may request:

- Contract tests between service and repository.
- Integration tests on isolated, controlled data.
- Failure cases mid-way between steps and verification of final state.
- Evidence of idempotency or transaction configuration when needed.

There is no need to mandate every test type for every PR. **Evidence requirements should match the consequences if that path fails.**

## 9. Risk-Driven Testing, Not Chasing Test Counts

A PR adding ten “happy path” tests can still omit the single test that distinguishes right from wrong at a boundary value. Reviewers should inspect **which test proves which acceptance criterion**, rather than counting test cases.

### 9.1. Requirement → Test Map

| Acceptance Criterion | Test Data | Expected Outcome | Where Verified |
| --- | --- | --- | --- |
| Threshold based on post-discount subtotal | 600,000 before, 150,000 discount | Standard fee 30,000 | Policy unit test |
| Free at exact threshold | 600,000 before, 100,000 discount | Standard fee 0 | Boundary condition unit test |
| Express unchanged | 600,000 before, 100,000 discount | Express fee 50,000 | Regression test |
| Invalid input produces no valid quote | Discount greater than subtotal | Contract-compliant exception | Unit test + caller if needed |
| Checkout passes correct data | Cart with discount | Fee locked based on post-discount total | Integration/contract test |
| Old invoices not recalculated | Old order with saved fee | Historical fee unchanged | Historical data read test |

### 9.2. High Coverage Does Not Guarantee Detection Power

Line coverage and branch coverage tell you **how much code executed**, not whether assertions can catch defects. For example, a test at 700,000 VND will not detect `>=` being changed to `>` unless 500,000 is tested directly.

Mutation testing can help check whether tests are sensitive to small edits, though it does not cover every requirement discrepancy and may produce equivalent mutants. **Do not rely solely on coverage, mutation score, or green test counts as the final verdict.**

### 9.3. When Are Performance and Concurrency Tests Needed?

If a change merely adjusts a comparison inside a pure function, large-scale performance testing may not be the most important evidence. If a PR replaces a single aggregate query with a loop querying the DB per order, check query counts and behavior on large datasets. If shared state is updated across threads, check race conditions and atomic update guarantees.

Good reviews **focus effort on risky paths**, rather than applying an equally heavy checklist to every change.

## 10. PR Reading Order to Build an Accurate Picture

A practical review workflow can be:

1. **Read goal and rationale:** what user or business problem is being solved?
2. **Read acceptance criteria:** what outcomes must differ, and what must stay the same?
3. **Identify scope:** which modules, data, APIs, and callers are involved?
4. **Select risk paths:** money, permissions, data, errors, side effects, compatibility, operations.
5. **Read the diff with context:** changed locations, incoming/outgoing data, dependencies, and related call paths.
6. **Check tests and evidence:** do tests prove core requirements and error paths?
7. **Evaluate design:** responsibilities, readability, coupling, and future change cost.
8. **Write actionable comments:** specify scenario, consequence, priority, and verification method.
9. **Re-evaluate after fixes:** verify feedback was properly addressed without introducing out-of-scope changes.

This sequence does not have to be followed rigidly step by step. For tiny PRs, many steps take only minutes; for changes involving money or authorization, an open question may need resolution before the reviewer proceeds.

### 10.1. Large PRs Need a Structural Change Map

When many files are involved, the author can help reviewers with a short map:

```text
Goal: Apply free STANDARD shipping from 500,000 VND after discount.
In scope: ShippingFeeService, Checkout callers, tests.
Out of scope: EXPRESS fees, finalized invoices, payment API.
Key risks: Callers passing pre-discount totals, historical recalculation.
Evidence: Boundary unit tests; fee-locking integration test; old-invoice test.
Not checked: External client apps if they compute fees independently.
```

This is a **descriptive template** for the lesson scenario, not a report claiming those tests were actually executed. In real PRs, record **commands actually run, verifiable outcomes, and unchecked areas** accurately.

## 11. How to Ask Useful Review Questions and Comments

Good comments do not just say “this looks wrong”; they help the author pinpoint **inputs that trigger failure, expected behavior, and consequences**.

| Vague Comment | Requirement- and Risk-Based Comment |
| --- | --- |
| “This condition looks wrong.” | “The issue states the threshold uses the total **after discount**, yet this compares `subtotalBeforeDiscountVnd`. With 600,000 before and 150,000 discount, the fee must be 30,000 but the code returns 0. Please switch the compared variable and add a test.” |
| “Not enough tests.” | “I don't see cases for exactly 500,000 and just below the threshold. Could we add those two cases to protect the `>=` operator?” |
| “Why edit this file too?” | “The PR only changes fees for new quotes; why update fee computation on finalized invoices? The historical contract requires preserving the recorded fee.” |
| “This function is ugly.” | “This method both computes the fee and persists the order; if fee calculation fails, a record could be saved before the right fee is known. Can we separate the calculation boundary or add a post-error state test?” |
| “Is using this new library okay?” | “What transitive runtime dependencies does this new library pull in, and have source and version been verified? Do external-data paths need advisory checks?” |

### 11.1. Separating Facts, Assumptions, and Questions

Format:

> **Observation:** `calculateFeeVnd` currently uses the pre-discount total.  
> **Requirement:** acceptance criteria specify the post-discount total.  
> **Risk:** orders with promo codes may wrongly get free shipping.  
> **Suggestion:** compute the post-discount total and test the distinguishing case.

When a specification is missing, reviewers should not assert a rule is right purely from method names. You can write:

> “I don't see a contract specifying whether the fee is evaluated before or after vouchers. Could you link the decision source and add a concrete numeric example? That determines how the threshold applies.”

When requirements conflict, asking questions early is better than submitting a patch based on an unconfirmed assumption.

### 11.2. Clarifying Priority Without Losing Collaboration

Comments about billing errors, data, or access control should be distinguished from naming or formatting suggestions. Some teams use labels such as **blocker**, **must fix**, **suggestion**; label names may vary, but the message should be clear:

- **Must fix before merge:** violates contract, impacts security/data, or lacks essential evidence per team policy.
- **Should revisit:** hard-to-maintain structure, unjustified broad PR scope, or tests missing significant risks.
- **Suggestion:** naming, formatting, or phrasing where equivalent choices exist with no semantic issue.

A formatting warning can still be mandatory under CI, but make clear it is an **agreed convention**, not a business defect.

## 12. PR Types and Different Focus Points When Understanding Requirements

| Change Type | Sources to Understand | Priority Risks / Verification |
| --- | --- | --- |
| **Feature addition** | Need and acceptance criteria | New paths, interaction with old behavior, errors and permissions |
| **Bug fix** | Wrong behavior, desired result, reproduction steps | Regression test reproducing the bug and avoiding out-of-scope edits |
| **Refactor** | Preserved contract and baseline | Before/after equivalence, exceptions, side effects, callers |
| **Dependency upgrade** | Upgrade reason, release notes, advisories, compatibility | Resolved graph, integration behavior, real artifacts |
| **API/schema change** | Old/new contracts and client groups | Migrations, version compatibility, rollback |
| **Performance tuning** | Baseline measurements, load targets, and constraints | Representative benchmarks, correctness, resources |
| **Security change** | Threat model, permissions, and data | Negative tests, control bypass paths, sensitive logs |
| **Style cleanup** | Codebase conventions | Logic-preserving diff, avoiding mixed feature changes |

### 12.1. Refactors Promising “No Behavior Change”

For refactors, “the code looks cleaner” is not sufficient evidence. Check characterization/regression tests, input/output contracts, exceptions, side-effect ordering, and call sites. If an old bug is discovered during a refactor, **fixing the bug may be necessary, but must be documented as an intentional behavior change**, not mixed into a “nothing changed” claim.

### 12.2. Bug Fixes Requiring “Change Exactly One Behavior”

For bug fixes, the reviewer needs to see:

```text
Minimal input reproducing the bug
           |
           v
Incorrect behavior in old version
           |
           v
Correct behavior per contract
           |
           v
Regression test preventing the old bug from returning
```

If the patch also inadvertently alters unrelated cases, that may constitute scope expansion needing separate evaluation.

## 13. Common Misconceptions in Code Review

### “Small Diff Means Small Risk”

Changing `&&` to `||` in an authorization check is a one-character edit yet can leak data. Conversely, a formatter can produce a hundred-line diff without altering logic. **Diff shape does not represent consequence.**

### “If the PR Description Sounds Right, No Need to Check Callers”

Descriptions are the author's claims. Reviewers must inspect actual data crossing boundaries: callers might pass pre-discount money, skip permission checks, or treat exceptions as valid values.

### “Green Tests Mean Requirements Are Met”

Tests only verify cases with suitable assertions. A free-shipping test at 700,000 VND does not prove the 500,000 threshold. Compare tests against **acceptance criteria and risk paths**.

### “No Bugs Spotted Means Ready to Merge”

Spotting no issues after one read-through does not equal having verified essential guarantees. Reviewers should explicitly state missing assumptions, especially around historical data, external clients, timeouts, and deployment environments.

### “Everything in the Diff Is Within Requirement Scope”

A patch may include incidental edits, refactors, library bumps, or unnecessary config tweaks. Reviewers should ask for rationale and evidence rather than accepting every edit just because it rides along in the PR.

### “Only the Reviewer Is Responsible for Understanding Requirements”

Authors must supply context, acceptance criteria, and verification evidence. Reviewers provide independent assessment and ask about ambiguities. Responsibility for requirements may also belong to product owners, API designers, or data owners.

### “A Good Review Points Out as Many Issues as Possible”

Lots of small comments about personal taste can dilute critical issues. A good review **surfaces and explains meaningful risks**, supports design improvement, and maintains collaboration.

### “The Reviewer Must Guess the Optimal Solution”

Reviewers do not always need to rewrite the entire patch. They should state **the violated contract, proving scenario, and verification requirement**; the author can propose a different implementation as long as it guarantees the goal.

## 14. Checklist for Understanding Requirements, Scope, and Risk

| Question | Sign That Review Can Proceed |
| --- | --- |
| **Is the goal clear?** | User or business problem being solved is known |
| **What is the requirement source?** | Reliable spec/issue/contract exists; conflicts have been flagged |
| **Are there acceptance criteria?** | Normal, boundary, and out-of-scope cases are known |
| **What must remain unchanged?** | Negative scope and suitable regression tests exist |
| **Does the diff match the scope?** | Every significant change has a reason; no hard-to-explain side edits |
| **Were callers and input data checked?** | Did not read only the modified method |
| **Are API and external boundaries covered?** | Clients, data types, errors, and versioning considered when relevant |
| **Are side effects or historical state involved?** | Clear on what is written/published and preserved after errors |
| **Where is the biggest risk?** | Money, authorization, data, reliability, and operations prioritized appropriately |
| **Do tests prove the right requirement?** | Data distinguishes right/wrong, not only happy paths |
| **What evidence is missing?** | Unchecked environments, error paths, or integrations explicitly stated |
| **Are review comments actionable?** | Include observations, impact examples, and concrete verification requests |

A checklist is a **thinking aid**, not a grading machine. An authorization PR may require far deeper analysis than a formatting PR, even if both check off the general boxes.

## 15. Exercise: Reviewing a Refund Condition Change

An application allows refunds when an order is **paid**, **not yet refunded**, the requester **is the order owner**, and the time since payment is **no more than 30 days**. A PR aims to “allow refund requests on day 30 itself,” and the author edits the method to:

```java
// Example for review, not a complete implementation.
boolean canRefund(
        boolean paid,
        boolean alreadyRefunded,
        boolean ownerMatches,
        long daysSincePayment) {

    return paid
            && (!alreadyRefunded || ownerMatches)
            && daysSincePayment <= 30L;
}
```

Assume prior to this PR the time condition was `daysSincePayment < 30L`, and all other conditions had to be true. This method only checks **eligibility** and does not execute an actual refund transaction. A real refund execution flow must also ensure monetary amounts, state recording, payment gateway communication, and duplicate request handling.

Complete the following:

1. **Restate the goal:** which behavior is allowed to change and which conditions must remain unchanged?
2. **Identify out-of-scope change:** does `(!alreadyRefunded || ownerMatches)` preserve the requirement “not yet refunded **and** matching owner”?
3. **Build a boundary data table:** at days 29, 30, and 31; pick values for `paid`, `alreadyRefunded`, and `ownerMatches` that distinguish right/wrong code.
4. **Examine time assumptions:** is `daysSincePayment` computed from two `Instant`s, calendar dates in a timezone, or other data? Are negative values valid? When does a day start/end?
5. **Classify risks:** what are the consequences of wrong permission checks, duplicate refunds, wrong time limits, and payment service timeout errors?
6. **Propose a minimal fix:** keep all required conditions and update only the time threshold to match the requirement.
7. **Write JUnit 5 unit tests** for exactly day 30, overdue, non-owner, already refunded, and unpaid.
8. **List additional evidence** needed to review the real refund flow: state persistence, idempotency, transactions, result notifications, and reconciliation capability.
9. **Identify impact scope:** do refund APIs, UI, transaction data, and logs need checking? What more do you need to know before making claims?
10. **Write two PR comments:** one requiring a fix before merge and one question clarifying time assumptions, both with concrete examples.

**Hint:** reviewers should not merely verify that `<=` appeared on the time limit. Ensure **conditions outside the request are preserved**, especially authorization and duplicate-refund prevention. How day 30 is precisely calculated must follow the time contract, not be guessed from a `long` variable.

## Key Takeaways

**Code review begins by understanding the requirements, scope, and risks of a change.** Reading a diff without knowing the goal easily leads to superficial comments or missed business bugs. Translate requirements into testable criteria, separate behaviors allowed to change from behaviors that must be preserved, trace data across boundaries, identify side effects, and prioritize high-risk paths. When concluding, state clearly **what has evidence, what remains assumed, and which tests need to be added**. A valuable review not only makes the current patch more accurate, but helps the entire team understand why the change fits and can be safely maintained.
