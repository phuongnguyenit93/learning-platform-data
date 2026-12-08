# What Is Technical Debt and How Does It Differ from Ordinary Defects?

A system may **currently run correctly**, yet every change to a single rule requires modifying six places. Conversely, a very short, clear, and readable function can still contain a bug in a single comparison operator. Both affect code quality, but they **are not the same problem**.

In the **CODE_QUALITY_FUNDAMENTALS** module, we explore the attributes that determine whether source code is **reliable, understandable, and easy to change**. In the **Technical Debt** chapter, we need to distinguish:

- **Defect / bug:** the software is violating a requirement or expected behavior.
- **Technical debt:** a technical choice or structure that creates **future cost, risk, or constraints when maintaining and changing the system**, compared to a more suitable alternative.
- **Design trade-off:** a choice with costs and benefits, which is **not inherently technical debt**.
- **Missing feature:** a need that has not been implemented yet; it is not automatically a bug or technical debt.

The goal of this lesson is to accurately identify the type of issue, understand the **"principal" and "interest"** of technical debt, and decide when to pay down debt without equating all legacy code or every task to debt.

## 1. Defining Technical Debt in the Context of Code Quality

Technical debt is a way to describe a **technical burden carried from the present into future changes**. The burden can come from choosing a quick solution to meet a deadline, a lack of understanding at design time, environmental changes, or not updating structures as needs evolve.

Examples:

- A fee calculation rule is **copied** across three flows; changing the fee requires remembering to update all three.
- Every test case requires booting the entire system; verifying small changes is very slow and isolating failures is difficult.
- A business module directly depends on an external vendor's SDK; switching vendors triggers widespread modifications.
- There are no clear transaction boundaries; each feature writing to multiple tables has to handle complex rollback logic on its own.
- A piece of code used to be appropriate, but new requirements turn its interface and structure into a bottleneck for change.

The common thread is not just "ugly code," but **actual or well-founded consequences for modifying, extending, testing, operating, or controlling risk**.

A useful working definition:

> **Technical debt is a technical decision or condition that makes future work more expensive, slower, or riskier, and has a sufficiently clear direction for improvement.**

This definition does not require every debt item to start with an intentional choice. However, without pointing out the **burden** and **what the improvement will solve**, the label "technical debt" easily becomes vague criticism.

## 2. Why Is It Called "Debt"?

The debt metaphor helps distinguish two types of costs:

| Concept in the Metaphor | Meaning for Software | Example |
| --- | --- | --- |
| **Principal** | The effort required to remove or reduce the existing technical burden. | Consolidating three copies of a fee rule and adding equivalent tests. |
| **Interest** | The extra cost or risk incurred each time development, operations, and changes continue on top of that structure. | Every fee change requires editing three places, reviews take longer, and it is easy to miss one place. |
| **Paying down debt** | Targeted improvement aimed at reducing future burden. | Extracting a shared policy and migrating callers to use that policy. |
| **Continuing to carry debt** | Keeping the current design for a period of time, with accepted consequences. | Deferring refactoring because the legacy integration branch will be retired in one month. |

This is a **metaphor to aid discussion**, not an exact financial formula. "Interest" does not necessarily compound evenly every day, and not every debt item can be reliably converted into money.

In particular, **technical debt is not always a moral failing or an unprofessional decision**. There are cases where a team intentionally chooses a limited solution to validate a product early, records the impact, and plans improvements once the need is confirmed.

## 3. Core Difference: Bugs Are About What Is Wrong Now, Debt Is About the Cost of Change

Let's compare by criteria:

| Criterion | Ordinary Bug / Defect | Technical Debt |
| --- | --- | --- |
| **Primary question** | What is the software **currently** doing wrong against its contract? | Which structure or decision makes **the next piece of work** costly or risky? |
| **Direct symptom** | There is an input or context producing an incorrect result. | There is identifiable duplicated work, widespread change, hard-to-test code, or difficult operations. |
| **Requires a current functional error?** | Usually involves a current deviation from requirements. | **Not required**; the system may still run correctly. |
| **Primary fix** | Fix the incorrect result, condition, contract, or side effect. | Improve the structure, tests, dependencies, or process causing the burden. |
| **Verification evidence** | Tests fail before the fix and pass after, or operational data proves the error. | Changes become less widespread, easier to verify, have fewer repeated errors, or show well-founded cost reduction. |
| **Prioritization** | Based on impact, severity, reproducibility, and risk. | Based on "interest" being paid, probability of change, risk level, and improvement cost. |
| **Can they appear together?** | **Yes.** | **Yes.** |

For example, a fee calculation function uses **>** instead of **>=** at the free-shipping threshold: this is a **bug** if the contract specifies "from the threshold and above."

For example, the same fee formula is copied across five flows, and all currently calculate correctly: this **can be technical debt**, because a policy change must be rolled out in multiple places. There is no bug yet, but a burden of change and risk of omission already exist.

When one copy is not updated and calculates the wrong fee, **bug and debt appear simultaneously**. Fixing the wrong fee addresses the current symptom; eliminating the duplication can reduce the risk of similar errors recurring.

## 4. Not Every Flaw Is Technical Debt

"Flaw" in everyday language can cover many forms: wrong behavior, poor naming, missing tests, hard-to-modify design, or outdated documentation. In engineering work, we should **classify by the question that needs to be solved**.

| Situation | Reasonable Initial Classification | Why |
| --- | --- | --- |
| Delivery fee at the exact 500,000 VND threshold is calculated incorrectly | **Bug** | Produces a result contrary to current rules. |
| Same fee rule exists in three files, currently still calculates correctly | **Potential technical debt** | Every fee change requires editing multiple places; need to verify whether the flows truly share the same policy. |
| An unclear local variable name in a rarely changed method | **Readability issue / minor improvement**, not necessarily debt worth tracking | No significant future cost observed to warrant managing as a debt item. |
| System does not support PDF export yet, though never promised | **Missing feature** | Neither wrong behavior nor an architectural burden. |
| Using a stable, supported library with a suitable contract | **Normal technical trade-off** | The existence of a dependency does not by itself create debt. |
| Skipping tests for the refund flow to meet a release, making every edit require slow manual testing | **Test debt; possibly accompanied by current quality risk** | Clear verification burden and regression risk. |
| A vulnerability allowing someone to read private data | **Security issue requiring risk-based handling** | Must not be deprioritized just by calling it "debt." |
| An old, unpatched library blocking platform upgrades | **Dependency debt, possibly with security vulnerabilities** | Both makes changes hard and may create current risk. |

**Do not use "technical debt" to downplay security vulnerabilities, financial loss, or data breaches.** Issues with current impact must be assessed and handled according to their actual severity, even if the root cause is related to technical debt.

## 5. Java Example: Code That Runs Correctly but Accumulates Burden

Suppose both the **web** and **partner** flows use the **same shipping fee policy**:

- Merchandise subtotal must not be negative.
- Orders from **500,000 VND** and above qualify for free standard shipping.
- Below the threshold, the standard fee is **30,000 VND**.
- Express shipping adds **20,000 VND** in all cases.

An initial design copies the formula into two methods:

~~~java
public final class LegacyShippingFees {
    private LegacyShippingFees() {
    }

    public static long forWeb(long subtotalVnd, boolean express) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException("negative subtotal");
        }

        long base = subtotalVnd >= 500_000L ? 0L : 30_000L;
        return base + (express ? 20_000L : 0L);
    }

    public static long forPartner(long subtotalVnd, boolean express) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException("negative subtotal");
        }

        long base = subtotalVnd >= 500_000L ? 0L : 30_000L;
        return base + (express ? 20_000L : 0L);
    }
}
~~~

Both methods are **correct** under the assumed policy. If called with **500,000 VND, standard shipping**, both return **0**.

The problem lies in the **dependency structure of change**. When the business changes the threshold, the developer must remember two places. If mobile and batch flows are added, the number of places to keep in sync can grow.

Why is this a technical debt candidate rather than merely a code style preference?

1. The two flows **are confirmed to share the same rule**.
2. The rule is likely to change with product policy.
3. Each change incurs **repeated editing and review costs**.
4. If one flow is missed, the same order could be charged different fees.
5. There is a concrete plan to centralize the policy without mixing unrelated responsibilities.

If the two flows have **genuinely independent policies**, keeping them separate is not necessarily debt. Wrongly merging rules that merely "look similar" can create new, more dangerous coupling.

## 6. From Technical Debt to Bug: A Change Can Expose Risk

After some time, a new requirement is approved: the free standard shipping threshold changes to **600,000 VND** for **both flows**.

A developer updates web but forgets partner. Now the code in the two places looks like this:

~~~java
// Web: updated to the new policy.
long webBase = subtotalVnd >= 600_000L ? 0L : 30_000L;

// Partner: still using the old threshold.
long partnerBase = subtotalVnd >= 500_000L ? 0L : 30_000L;
~~~

With a subtotal of **550,000 VND** and standard shipping:

| Flow | Actual Result | Expected Under New Policy | Assessment |
| --- | ---: | ---: | --- |
| Web | 30,000 | 30,000 | Correct. |
| Partner | 0 | 30,000 | **Wrong: bug.** |

At this point:

- **Bug:** the partner flow returns the wrong fee under the new contract.
- **Underlying technical debt:** a shared rule has multiple copies that must be maintained.
- **Impact of "interest":** increased editing effort, higher risk of missing a place, more regression testing for every change.

Distinguishing the two tasks helps avoid two extremes:

- **Bug fix only:** changing the threshold in the partner flow makes the fee calculation right again, but the duplicated structure remains.
- **Refactor only:** grouping the two methods into one helper while keeping the old threshold might make the code cleaner while **still being business-incorrect**.

Both **current correctness** and **future changeability** need attention, but their verification criteria are different.

## 7. Paying Down Debt by Giving the Rule a Clear Owner

Once there is evidence that web and partner truly use the same policy, we can place the calculation in a single component:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_STANDARD_THRESHOLD = 600_000L;
    private static final long STANDARD_FEE = 30_000L;
    private static final long EXPRESS_SURCHARGE = 20_000L;

    private ShippingFeePolicy() {
    }

    public static long calculate(long subtotalVnd, boolean express) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException("negative subtotal");
        }

        long standardFee =
                subtotalVnd >= FREE_STANDARD_THRESHOLD
                        ? 0L
                        : STANDARD_FEE;

        return standardFee + (express ? EXPRESS_SURCHARGE : 0L);
    }
}
~~~

Both flows now call the same contract:

~~~java
long webFee = ShippingFeePolicy.calculate(subtotalVnd, express);
long partnerFee = ShippingFeePolicy.calculate(subtotalVnd, express);
~~~

This is a simple example. In a real system, you need to determine policy ownership, currency units, effective-date configuration, and other conditions before consolidating.

**The goal of paying down debt is not just reducing lines of code.** The expected value is:

- A policy change is made in one responsible place.
- Both flows use the same conditions and calculation.
- Boundary tests for the policy are written intentionally.
- Maintainers know where to find and update the rule in future changes.

Creating extra layers like **FeeFacade → FeeManager → FeeProcessor → ShippingFeePolicy** just to forward calls can increase debt due to unnecessary indirection. You want to improve the **cost of change**, not chase the lowest class count or line count.

## 8. Tests Need to Prove Two Different Things

A sufficiently clear test suite should protect:

1. **Correct results under current rules**: subtotals below the threshold pay the fee; at the threshold, standard shipping is free.
2. **Flows sharing the policy**: web and partner do not independently calculate with different formulas when the contract requires them to match.

JUnit 5 example for ShippingFeePolicy:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    @Test
    void justBelowThresholdPaysStandardFee() {
        assertEquals(30_000L,
                ShippingFeePolicy.calculate(599_999L, false));
    }

    @Test
    void atThresholdStandardShippingIsFree() {
        assertEquals(0L,
                ShippingFeePolicy.calculate(600_000L, false));
    }

    @Test
    void expressStillHasSurchargeAtThreshold() {
        assertEquals(20_000L,
                ShippingFeePolicy.calculate(600_000L, true));
    }

    @Test
    void expressBelowThresholdPaysBothCharges() {
        assertEquals(50_000L,
                ShippingFeePolicy.calculate(599_999L, true));
    }

    @Test
    void invalidSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeePolicy.calculate(-1L, false));
    }
}
~~~

The results **30,000, 0, 20,000, 50,000** are derived from the specification, **not taken from the function under test**.

Tests for ShippingFeePolicy do not yet prove that all callers have migrated to use it. In a real system, integration tests or call-path checks for **web** and **partner** are needed, along with protecting external contracts such as HTTP responses or persisted data.

### In What Order Should Bugs and Refactoring Be Handled?

Depending on risk and release needs:

- When a bug is actively causing harm: prioritize a **small patch with a reproduction test**, then pay down the debt in a separate change if appropriate.
- When the refactor is small enough and well-evidenced: you can perform a **behavior-preserving mechanical refactor** first, then update the new rule and tests.
- When urgent on a maintenance branch: avoid forcing a broad refactor into an emergency patch.
- For data, transactions, and authorization: require appropriate integration tests and deployment procedures, not just unit tests.

**A single change can address both bug and debt**, but in review it should still be clear which part fixes the current output and which part reduces structural burden.

## 9. Technical Debt Can Be Created Intentionally or Unintentionally

A useful classification is based on awareness and attitude toward accepting trade-offs:

| Context | Example | How to Evaluate |
| --- | --- | --- |
| **Intentional, deliberate** | Using a simplified solution for a 2-week product experiment, noting when it must be upgraded. | Can be a reasonably accepted debt item; scope and review time must be known. |
| **Intentional but uncontrolled** | Skipping all tests to meet a deadline even though the feature involves money and has no safety plan. | High risk; "intentional" cannot serve as sufficient justification. |
| **Unintentional due to incomplete understanding** | Copying rules before realizing they need to be managed together. | Needs improvement once contracts and impacts are understood. |
| **Emerging when context changes** | A design for a single vendor becomes hard to extend when multiple vendors must be integrated. | Not necessarily a wrong decision at the time it was made. |
| **Accumulated from neglecting maintenance** | Repeatedly delaying library upgrades; workarounds grow and platform changes get harder. | Need to make the "interest" and risk of continuing to carry debt explicit. |

Avoid classifying debt as **the fault of the previous author**. A design appropriate at an earlier time can become a burden when load, rules, or organization change.

What matters is **what the current system needs**, whether old constraints still hold, and whether a reasonable improvement path exists.

## 10. Technical Debt Is Not Just Source Code

Burdens can appear across many layers of a system:

| Type of Debt | Common Symptoms | Possible "Interest" Paid |
| --- | --- | --- |
| **Code / structural debt** | Duplicated rules, multi-responsibility classes, circular dependencies. | Changing one requirement touches many places; high regression risk. |
| **Architectural debt** | Blurry module boundaries; external integrations leaking into business logic. | Adding features or changing vendors requires widespread changes. |
| **Test debt** | Missing tests at risky points, hard-to-build fixtures, slow or flaky suites. | Longer verification time, fear of refactoring, bugs slipping through. |
| **Data debt** | Hard-to-extend schemas, unplanned migrations, inconsistent data definitions. | Manual conversions required; higher risk of corrupt data when adding features. |
| **Operational debt** | Lack of observability, outdated runbooks, manual deployments and recovery. | Time lost investigating; slow recovery during incidents. |
| **Dependency debt** | Outdated libraries or platforms no longer maintained. | Upgrades blocked; rising compatibility and security risks. |
| **Documentation / contract debt** | APIs change without updating examples and guides. | Wrong integrations, needing to ask specialists, hard handovers. |

A **TODO** comment does not automatically represent a priority debt item. Conversely, much debt exists **without any TODO**. Decisions should rely on actual burden and evidence.

In particular, a vulnerability or non-compliance with legal/security requirements must be managed by **current impact level**, without waiting for a periodic "technical debt paydown sprint."

## 11. Understanding "Interest" on a Solid Basis

In the duplicated rule example, repeated costs can appear in:

- **Search time:** locating all copies that need changing.
- **Implementation time:** editing multiple branches and handling variants.
- **Review time:** comparing to ensure all flows remain consistent.
- **Testing time:** running and evaluating results across multiple call paths.
- **Risk of omission:** bugs escaping to production causing extra rework and customer support.
- **Harder large changes:** when adding a new channel, not knowing which copy to use.

However, do not automatically conclude "five copies means five times the interest." Cost also depends on team familiarity, tooling, frequency of policy changes, divergence between flows, and test quality.

Evidence can be recorded such as:

| Signal | Reasonable Way to Collect | What Cannot Be Concluded Yet |
| --- | --- | --- |
| One fee change had to edit four files | Inspect PRs/diffs from previous changes. | Do not yet know all four files are debt; they might belong to four valid responsibilities. |
| Each policy change takes 2 days of review | Compare history of similar PRs and wait reasons. | Cannot attribute the entire 2 days to code duplication. |
| Three missed-update bugs across channels | Link bugs to the changes and origin points. | Not certain every bug stems from one cause. |
| Integration tests take 40 minutes and fail randomly | Observe duration, flaky rate, and logs. | Not necessarily worth shortening at any cost if tests protect critical risks. |

**The strongest proof of technical debt** is showing a testable relationship: **structure X makes change type Y more costly or risky; improvement Z is expected to reduce that burden**.

## 12. "Paying Principal" Does Not Guarantee Immediate "Interest Savings"

A refactor may cost effort today while only paying off when similar changes occur in the future. If the system is about to be replaced, the expected benefit may be low.

Consider two scenarios:

**Case A:** A service will continuously add new policies every month. The same policy is currently copied across multiple flows. Consolidating the contract can reduce cost and risk across many changes.

**Case B:** A small internal application will be decommissioned in a few weeks. It has a long but stable class, no planned changes, and no known vulnerabilities or severe bugs. A major refactor may not yield enough value relative to its cost and deployment risk.

Therefore, **not every debt item must be paid down immediately**. Decisions should weigh remaining lifetime, expected demand, bug consequences, paydown effort, and certainty of evidence.

However, **debt with high current risk** (such as conditions that could lose data or provide insufficient access control) should not be delayed simply because refactoring benefits are hard to estimate. In such cases, manage the risk directly.

## 13. Prioritize Debt Paydown by Consequences, Not "Ugliness"

A technical debt backlog can be ordered by:

1. **Current risk:** is there security, data loss, outage, or major customer impact risk?
2. **Touch frequency:** is the component edited often, or almost unchanged?
3. **Friction level:** how many steps, files, or teams must a normal change work around?
4. **Regression likelihood:** is there a history of omissions, hard testing, or hard reconciliation?
5. **Paydown effort:** how much effort does improvement take, and can it be split?
6. **Certainty:** are root cause and solution clear, or only suspected?
7. **Deadlines / triggers:** is an upcoming feature depending on that area or a mandatory upgrade?
8. **Verification budget:** are suitable tests, tooling, and rollback plans available?

A qualitative matrix:

| Technical Debt | Change Frequency | Consequence If Wrong | Improvement Cost | Priority Direction |
| --- | --- | --- | --- | --- |
| Pricing policy copied across multiple growing channels | High | High | Medium | **Worth addressing early**, especially before the next price change. |
| Refund tests missing duplicate submission case | Medium | Very high | Medium | **Prioritize risk protection**, do not wait for code style metrics. |
| Poor variable names in a rarely changed helper | Low | Low | Low | Improve when touching the area; no separate project needed. |
| Legacy compatibility layer to be removed in 2 weeks | Low | Low if isolated | High | Can defer refactoring; focus on a safe removal plan. |
| Unpatched library in a sensitive processing flow | Varies | Potentially very high | Medium/high | Assess security and upgrade deadline; do not treat merely as code cleanup. |

This table is an **illustrative model**, not fixed scoring for every organization.

## 14. Recording a Debt Item Specifically Enough to Be Actionable

An issue saying "bad code, needs refactoring" does not help the team decide. A useful description should state **the problem, evidence, impact, proposed direction, owner, and review point**.

Example **technical debt ticket**:

~~~markdown
## Technical Debt: Duplicated shipping fee rule

**Scope:** Web checkout and partner checkout.
**Owner:** Team responsible for fee policy.
**Status:** Unresolved; flows must share the same contract.

**Evidence:**
- Same formula and threshold appear in two call paths.
- A recent threshold change missed partner checkout.
- Existing tests do not verify consistency across flows.

**Consequences:**
- Policy changes require editing multiple places.
- Increases risk of charging different fees under identical conditions.

**Improvement Direction:**
- Confirm both flows still share one policy.
- Place calculation in ShippingFeePolicy.
- Migrate callers and add tests for threshold, surcharge, and both integration paths.

**Definition of Done:**
- Flows use a single rule owner.
- Tests at 599,999/600,000 VND and with express shipping pass.
- No unintended changes to API contract or side effects.

**Review Point:** Before the next fee policy change.
~~~

A good ticket **does not need an exact estimate of "monthly interest"** when data is lacking. Qualitative descriptions can be used and observations added over time.

Do not turn the backlog into a dumping ground for every TODO and every code beautification idea. If everything is labeled "debt," the team will struggle to separate **real risk** from **personal preference**.

## 15. How Do You Verify a Debt Item Has Been Reduced?

Do not merely write "deleted 300 lines so the debt is gone." Reducing lines can make code better, or it can move logic somewhere harder to find or drop important checks.

More meaningful criteria:

| Improvement Goal | Appropriate Evidence |
| --- | --- |
| Reduce duplicate edits | A rule change only requires editing the primary owner; callers hold no copies. |
| Reduce regression risk | Before/after tests protect critical paths; previously failing cases do not recur. |
| Improve understandability | Reviewers clearly locate where the rule lives and the path to side effects. |
| Reduce verification time | Test/execution duration is measured under comparable conditions and drops reasonably. |
| Reduce infrastructure coupling | Vendor SDK is isolated; business logic needs no protocol details. |
| Reduce operational debt | Runbooks and observability signals help resolve incidents quickly and are tested by procedure. |

If the goal lacks evidence, record "refactored" rather than claiming "reduced technical debt by 80%."

**Technical debt has no universal standard unit** like meters or seconds. LOC, class count, complexity, churn, and review time are only **signals**, not absolute measurements of "amount of debt."

## 16. Two Mistakes When Using the Debt Metaphor

### Mistake A — "Any imperfect code is debt"

Every design has trade-offs. There are simple choices that remain appropriate for years. Without meaningful burden or risk, calling them debt can distract the team from real problems.

Better question: **"For which change or goal is this structure creating unnecessary cost?"**

### Mistake B — "Once it's called debt, everything can be postponed"

A bug currently losing money or leaking data must be assessed by current impact. Applying the label "technical debt" does not alter the obligation to handle it safely.

Better question: **"Is this a current risk that needs fixing now, or a future burden that can be scheduled?"**

Also avoid assuming debt paydown is an activity completely separate from feature development. When modifying a fee rule, you can take the opportunity to **remove related duplicates** and add tests, provided the change scope stays small enough to verify.

## 17. When to Pay Down Incrementally vs. When a Separate Project Is Needed

**Incremental paydown during daily changes** fits when:

- The code is already being modified for a new feature.
- The refactor has a clear scope and does not require a large migration.
- Good tests exist or tests can be added beforehand.
- The improvement immediately reduces work within the ongoing change.

**A separate debt paydown project** may fit when:

- A major platform upgrade or data model migration is needed.
- Multiple services must change contracts together.
- A transition plan, parallel run capability, and rollback are needed.
- A large one-time cost unlocks capability for many subsequent changes.
- Security/operational risks require cross-team coordination.

In both cases, prefer **small verifiable steps**, record decisions, and avoid mixing bulk formatting changes with sensitive bug fixes unnecessarily.

## 18. Process for Distinguishing Bugs, Debt, and Trade-offs During Review

When someone says "this part is technical debt," follow these steps:

~~~mermaid
flowchart TD
    A["Spot an issue in code"] --> B{"Violating current behavior/contract?"}
    B -- "Yes" --> C["Log bug or current risk"]
    B -- "No" --> D["No bug proven yet"]
    C --> E{"Is there a structural cause creating repeated cost?"}
    D --> E
    E -- "Yes" --> F["Describe debt: burden, evidence, plan"]
    E -- "Unclear" --> G["Evaluate further, do not auto-label"]
    F --> H["Prioritize by impact and improvement cost"]
    G --> I["Keep trade-off if fitting; monitor as context shifts"]
    H --> J["Fix/test, evaluate cost of change after improvement"]
~~~

A key question: **"If the structure stays as is and a new requirement arrives next month, what extra work will the team have to do?"** If unnecessary steps can be pointed out, the case that this is debt worth investigating becomes clearer.

If currently there is only an isolated bug, fixing it leaves no recurring burden, so there may be no need to open an extra "technical debt" issue for the same problem.

## 19. Signs Easy to Confuse Between Technical Debt and Essential Complexity

Not all complexity comes from debt:

- A payment system must handle idempotency, indeterminate states, and reconciliation; that may be **essential business complexity**.
- An algorithm has many edge cases due to a complex mathematical specification; you cannot "pay down debt" simply by deleting branches.
- A clear authorization boundary increases component count, but can **reduce security risk**.
- An adapter layer for an external API may increase file count while **reducing coupling**.
- Detailed tests for rare errors can be longer than the implementation, yet provide safety evidence.

What needs reducing is **unnecessary complexity relative to requirements**, not all complexity.

Conversely, a very short method can still create debt if it hides side effects, duplicates logic, or introduces hard-to-change dependencies.

## 20. Practice Exercises

### Scenario A — One Wrong Condition

A single method uses **quantity > 10**, while the contract requires **quantity >= 10**. The method is readable, has tests for other cases, and has no duplicates.

**Question:** Is this a bug, technical debt, or both?

**Hint:** First and foremost, it is a **bug** at threshold 10. Add tests for 9, 10, 11 and fix the condition. There is not enough evidence to treat the current structure as a separate debt item.

### Scenario B — Three Copies Are All Correct

Three sales channels calculate the same type of fee in three separate methods. No wrong results have been observed. Each time the rule changes, the team must check and edit all three places.

**Question:** Why can this still be technical debt?

**Hint:** A current bug is not required. Repeated update costs and inconsistency risk are signs of "interest." Before consolidating, confirm all three channels truly follow one contract.

### Scenario C — Time-Boxed MVP

A team chooses to handle one data step manually in a one-month pilot, clearly documenting the owner, risks, and review date. If the product continues growing, that step will be automated.

**Question:** Is this decision inherently irresponsible?

**Hint:** No. This can be a reasonable intentional trade-off if risks are acceptable and a plan exists. Watch for accruing costs if the product stays in use longer than expected.

### Scenario D — Deleting Tests to "Reduce Debt"

A refactor deletes 300 lines of tests and causes the LOC report to drop. Without replacement tests, payment error cases are no longer checked.

**Question:** Can this be called paying down debt?

**Hint:** No. Lower LOC does not prove improvement, and verifiability may worsen. Consider current risk, test evidence, and cost of change.

### Scenario E — System About to Be Decommissioned

An old module has a hard-to-extend structure but will stop being used in three weeks. There are no new business changes, no known vulnerabilities, and refactoring cost is high.

**Question:** Should all the debt be paid down immediately?

**Hint:** Not necessarily. Evaluate risk until retirement, improvement cost, and safe removal plan. Intentional deferral differs from forgetting the problem.

### Scenario F — Vulnerability in an Outdated Library

An unmaintained library has a vulnerability affecting the authentication flow. The team plans to put the upgrade into the "next quarter debt paydown" backlog.

**Question:** Is that classification sufficient?

**Hint:** No. This is also a **current security risk** that must be assessed and handled according to severity, mitigations, and remediation schedule. The technical debt label does not replace vulnerability handling processes.

### Scenario G — Looks Duplicated but Different Policies

The shipping fee formula for two markets looks identical today, yet each market has an independent management team, rollout schedule, and regulations.

**Question:** Should you immediately merge them into one function with multiple ifs to remove duplication?

**Hint:** Not necessarily. These may be **two different concepts that happen to share values coincidentally**. Wrongly merging them can increase coupling and create new debt; identify change ownership before refactoring.

## 21. Checklist Before Logging or Addressing a Debt Item

- **Is a current contract being violated?** If yes, have you classified the bug/risk by severity?
- **What is the specific future burden?** Searching multiple places, repeated edits, slow tests, hard migrations, or brittle dependencies?
- **Is there evidence or a representative change scenario?** Or just a feeling that "the code looks ugly"?
- **Why does the current design exist?** Due to deadlines, legacy constraints, context changes, or intentional choice?
- **Do the parts planned for consolidation share the same responsibility/contract?** Avoid creating the wrong abstraction.
- **When does the benefit of paydown appear?** Are there upcoming changes or ongoing risks being carried?
- **What are the improvement cost and deployment risk?** Can it be split, rolled back, or kept compatible?
- **Which tests confirm behavior does not change unintentionally?** Have boundary cases, errors, and side effects been checked?
- **Who owns it and when is it reviewed?** Do not leave indefinite issues labeled only "technical debt."
- **How is completion verified?** How is a post-refactor change less widespread or less risky?

---

**Takeaway:** A **bug** says the software **is currently doing something wrong** against required behavior. **Technical debt** says a current structure or decision is making **future maintenance and change costlier or riskier**. Both issues can exist independently or together. Do not call every unpolished snippet debt, and do not use the debt label to delay serious bugs. Point out the **burden, evidence, impact, and improvement plan**, then prioritize paydown where it delivers real value and risk reduction.
