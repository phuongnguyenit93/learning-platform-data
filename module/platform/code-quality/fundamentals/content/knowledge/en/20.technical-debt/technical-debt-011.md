# Verifying Cost or Risk Reduction After Remediation

A team spends three days addressing technical debt in the shipping fee feature. Two similar conditional blocks are consolidated into one shared policy class, duplication reports drop, and line counts shrink. The PR merges, and all tests pass. The manager asks: **"So from now on, will editing this feature be faster, or how much has the chance of miscalculating fees dropped?"**

If the team replies only "we deleted 80 lines" or "our quality score went up," they have described **activities performed**, without proving **paydown benefits**. Addressing technical debt does not end when refactoring completes; it requires verifying which risks dropped, which costs changed, and what evidence is strong enough to back the conclusion.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study attributes that make source code **reliable, understandable, and easy to change**. In the **Technical Debt** chapter, this lesson focuses on how to **verify cost or risk reduction after remediation**, from stating hypotheses beforehand, preserving existing behavior, and collecting comparable metrics to evaluating results and residual risks.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **structurally resolved debt** from **proven reductions in cost or risk**.
- Formulate improvement hypotheses with explicit metrics, baselines, scope, measurement milestones, and confirmation criteria.
- Combine signals such as duplication, complexity, edit duration, regression rates, incident resolution times, and test evidence.
- Design Java/JUnit 5 tests to **preserve behavior** during refactoring and verify critical business rules.
- Interpret before–after results without equating correlation with causation or zero incidents with zero risk.
- Report observed benefits, evidence limits, remediation costs, and residual debt transparently.

## 1. What Does Paying Down Technical Debt Aim to Change?

**Technical debt** refers to technical choices or structures that raise **future work cost or risk** relative to a better-fitting option in the project context. Debt can stem from an intentional trade-off to launch early, or an old design outgrown as requirements and scale evolved.

A debt item can manifest as:

- **Change cost:** modifying one rule requires editing multiple classes, modules, or coordinating teams.
- **Verification cost:** every edit requires heavy environment setup, dealing with flaky tests, or manually checking many paths.
- **Operational cost:** hard-to-diagnose incidents, long recovery times, manual deployment steps.
- **Correctness and safety risks:** duplicated logic prone to drift, data models permitting invalid states, missing authorization or transaction checks.
- **Future fragility:** partner swaps, traffic spikes, or added business types making the current approach brittle.

A useful mindset distinguishes **cost to fix** a debt item from **cost of continuing to carry debt**. Spending two days unifying fee rules may pay off if future changes edit fewer places and reduce policy-mismatch risks. Yet those benefits must be **evaluated through real work**, not assumed merely because code is shorter.

### Three Distinct Levels of Conclusion

| Level | Question | Example Evidence |
| --- | --- | --- |
| **Fix was executed** | Did structure change as planned? | PR merged; two duplicated logic branches replaced by one shared policy |
| **Behavior stayed right** | Did refactoring keep contracts and fix only authorized bugs? | Spec tests, boundary tests, integration tests, and review findings |
| **Cost/risk actually dropped** | Is future work genuinely cheaper, less error-prone, or easier to recover? | Edit sites needed, actual change durations, regressions per change opportunity, incidents and ops data |

Level one **does not automatically prove** level two; the first two **do not automatically prove** level three. A debt item may be cleanly restructured yet lack enough subsequent changes to observe long-term gains. In that case, the right conclusion is **"improvement completed with positive early indicators; long-term impact remains under measurement."**

## 2. Start with a Hypothesis, Not a Tool

Before refactoring, write down:

1. **Current problem:** What drives up cost or risk? Are there concrete tasks or incidents?
2. **Mechanism causing the issue:** Why does the current code structure create that cost or risk?
3. **Planned change:** Which boundaries, data, dependencies, or flows will change?
4. **Expected impact:** Afterward, what will happen less often, faster, or become easier to verify?
5. **Verification method:** Which metrics, tests, reviews, and real data can confirm or refute the hypothesis?
6. **Non-negotiable constraints:** Which behaviors, latency bounds, permissions, and ops rules must hold?

Example:

> **Hypothesis:** Having two independent shipping fee implementations forces every threshold update to touch two places, risking forgetting one and yielding inconsistent fees. Consolidating the policy into a shared component lets subsequent policy edits modify **one responsible place**, while checkout and invoicing keep matching outputs for identical orders.

This hypothesis beats "cut duplication to 0%" because it explains **why duplication hurts** and **which behavior must stay intact**.

### Minimal Measurement Plan Template

| Field | Illustrative Example |
| --- | --- |
| Problem | Shipping fee rule duplicated in checkout and invoicing |
| Goal | Policy edits touch fewer places and stop generating mismatched fees |
| Baseline | Two policy implementation sites; edited file counts and review times on prior similar edits |
| Immediate criteria | One rule source remains; both callers share contract; boundary tests pass |
| Tracking criteria | Policy change duration/scope; regressions per change opportunity |
| Must not degrade | Confirmed business rules, processing latency within limits, historical invoice accuracy |
| Review milestone | After several changes of the same kind or an agreed observation period |
| Owner | Team accountable for shipping policy |

Timelines, criteria, and thresholds must be **set by the project team based on real conditions**; no universal number proves every debt item was paid effectively.

## 3. Measuring Real Cost Differs from Measuring Code Shape

Structural metrics help detect and track debt signals, yet usually act as **proxies** for cost or risk.

| Signal Group | Examples | What Can Be Concluded? | What Cannot Be Concluded Yet? |
| --- | --- | --- | --- |
| **Structural** | Rule copy count, coupling, complexity | How code structure shifted | That bug-fix time will definitely drop |
| **Change process** | Start-to-review-complete time, edited file count | Scope and cost of observed edits | That all future edits will be faster |
| **Verification** | Boundary tests, mutation score, test runtime | Specific paths are better checked | Zero bugs remain or tests match all specs |
| **Operations** | Regressions, recovery time, rollback count | Recorded consequences in a period | Zero risk if no failures seen yet |
| **Qualitative review** | Responsibility clarity, readability, change boundaries | Rationale for reduced coupling/risk explained | Subjective assessment alone equals production outcome |

For example, after merging two methods into one, **edit points dropping from two to one** is immediately verifiable. Yet "change time dropped 50%" remains a **prediction** until measured across comparable subsequent edits.

A practical reasoning chain:

~~~text
Problem & debt-causing mechanism
          |
          v
Structural change completed
          |
          +----> Tests/reviews prove behavior remains right
          |
          v
Leading indicators: edit sites, dependencies, testability
          |
          v
Actual outcomes: change time, regressions, incidents, MTTR
          |
          v
Scoped conclusion + residual risk
~~~

**Never equate a positive leading indicator with confirmed long-term results.**

## 4. Running Example: Debt from Duplicated Shipping Fee Rules

Suppose a Java system has two flows: **checkout** calculates shipping fees for customer display, and **invoicing** recalculates fees for official billing records. Confirmed hypothetical policy:

- Merchandise subtotal is a non-negative integer in VND.
- **STANDARD** delivery is free if merchandise subtotal is **500,000 VND or above**; otherwise, the fee is 20,000 VND.
- **EXPRESS** delivery always costs 30,000 VND, with no free threshold above.
- Both flows must apply the same policy for identical business requests.
- The fee function makes no DB writes and takes no payments.

Examples use **Java 17+**; in real projects, each `public` type belongs in its own Java file. Numbers and policies are **illustrative data**, not rules for any real company.

### 4.1. Before Remediation: Two Places Independently Deciding One Rule

~~~java
public enum DeliveryType {
    STANDARD,
    EXPRESS
}
~~~

~~~java
import java.util.Objects;

public final class CheckoutDeliveryCalculator {
    public long calculateFee(long subtotalVnd, DeliveryType type) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(type, "type");

        if (type == DeliveryType.EXPRESS) {
            return 30_000;
        }
        if (subtotalVnd >= 500_000) {
            return 0;
        }
        return 20_000;
    }
}
~~~

~~~java
import java.util.Objects;

public final class InvoiceDeliveryCalculator {
    public long calculateFee(long subtotalVnd, DeliveryType type) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(type, "type");

        if (type == DeliveryType.EXPRESS) {
            return 30_000;
        }
        if (subtotalVnd >= 500_000) {
            return 0;
        }
        return 20_000;
    }
}
~~~

The **debt smell** is two places owning the same policy. When the free threshold shifts from 500,000 to another figure, developers must remember to update **both**. Updating only checkout lets customers see one fee while invoices record another.

Note: **two identical blocks are not automatically technical debt**. If checkout and invoicing have genuinely distinct rules, merging them could be bad design. In this example, requirements confirmed both must **use the same policy**; that justifies merging.

### 4.2. After Remediation: Single Policy Responsibility

~~~java
import java.util.Objects;

public final class DeliveryFeePolicy {
    private static final long FREE_STANDARD_THRESHOLD_VND = 500_000;
    private static final long STANDARD_FEE_VND = 20_000;
    private static final long EXPRESS_FEE_VND = 30_000;

    public long calculateFee(long subtotalVnd, DeliveryType type) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(type, "type");

        if (type == DeliveryType.EXPRESS) {
            return EXPRESS_FEE_VND;
        }
        return subtotalVnd >= FREE_STANDARD_THRESHOLD_VND
            ? 0
            : STANDARD_FEE_VND;
    }
}
~~~

Both components reuse the policy:

~~~java
import java.util.Objects;

public final class CheckoutDeliveryCalculator {
    private final DeliveryFeePolicy policy;

    public CheckoutDeliveryCalculator(DeliveryFeePolicy policy) {
        this.policy = Objects.requireNonNull(policy, "policy");
    }

    public long calculateFee(long subtotalVnd, DeliveryType type) {
        return policy.calculateFee(subtotalVnd, type);
    }
}
~~~

~~~java
import java.util.Objects;

public final class InvoiceDeliveryCalculator {
    private final DeliveryFeePolicy policy;

    public InvoiceDeliveryCalculator(DeliveryFeePolicy policy) {
        this.policy = Objects.requireNonNull(policy, "policy");
    }

    public long calculateFee(long subtotalVnd, DeliveryType type) {
        return policy.calculateFee(subtotalVnd, type);
    }
}
~~~

Before and after illustrate **two alternative design versions**, not identically named classes to compile together. In the improved version, instantiate one `DeliveryFeePolicy` and inject it into both components at application wiring.

**Immediate observable gain:** threshold and fee rules have one owner. Yet centralization creates a **shared blast radius**: a bug introduced in `DeliveryFeePolicy` breaks both checkout and invoicing together. Thus, deduplication must pair with **strong contracts and boundary tests**, not just fewer lines.

## 5. First Verification Step: Preserving Correct Behavior

Refactoring differs from changing policy. Here, the goal is **preserving confirmed outputs** on valid inputs and keeping invalid-input handling where published as part of the contract.

Before deleting the two old branches, build a **requirement-driven decision table**, not merely copying expressions from the legacy code:

| Subtotal (VND) | Delivery Type | Expected Fee (VND) | Why Test It? |
| ---: | --- | ---: | --- |
| 0 | STANDARD | 20,000 | Valid lower boundary |
| 499,999 | STANDARD | 20,000 | Just below threshold |
| **500,000** | **STANDARD** | **0** | **Exact threshold, easy to confuse `>=` with `>`** |
| 500,001 | STANDARD | 0 | Just above threshold |
| 500,000 | EXPRESS | 30,000 | EXPRESS gets no free threshold |
| -1 | STANDARD | Error | Negative values disallowed |

### Testing the Rule with JUnit 5

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DeliveryFeePolicyTest {
    private final DeliveryFeePolicy policy = new DeliveryFeePolicy();

    @ParameterizedTest
    @CsvSource({
        "0,      STANDARD, 20000",
        "499999, STANDARD, 20000",
        "500000, STANDARD, 0",
        "500001, STANDARD, 0",
        "500000, EXPRESS,  30000"
    })
    void followsConfirmedBusinessPolicy(
            long subtotalVnd, DeliveryType type, long expectedFee) {
        assertEquals(
            expectedFee,
            policy.calculateFee(subtotalVnd, type)
        );
    }

    @Test
    void rejectsInvalidSubtotalAndType() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.calculateFee(-1, DeliveryType.STANDARD)
        );
        assertThrows(
            NullPointerException.class,
            () -> policy.calculateFee(100_000, null)
        );
    }
}
~~~

### Testing Both Callers Use the Same Policy

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DeliveryFeeIntegrationOfComponentsTest {
    private final DeliveryFeePolicy policy = new DeliveryFeePolicy();
    private final CheckoutDeliveryCalculator checkout =
        new CheckoutDeliveryCalculator(policy);
    private final InvoiceDeliveryCalculator invoice =
        new InvoiceDeliveryCalculator(policy);

    @ParameterizedTest
    @CsvSource({
        "499999, STANDARD, 20000",
        "500000, STANDARD, 0",
        "500001, STANDARD, 0",
        "500000, EXPRESS, 30000"
    })
    void bothCallersFollowSamePolicy(
            long subtotalVnd, DeliveryType type, long expectedFee) {
        assertEquals(expectedFee, checkout.calculateFee(subtotalVnd, type));
        assertEquals(expectedFee, invoice.calculateFee(subtotalVnd, type));
    }
}
~~~

The second test **does not merely check whether two results equal each other**. If both returned the same wrong answer, `checkoutFee == invoiceFee` would still pass. Hence it checks **independent expected values from the policy**, verifying both components comply.

### Can Differential Testing Be Used?

During migration, you can run identical inputs through **old and new versions** to spot unintended deviations (*differential testing*). This catches refactoring bugs whenever legacy behavior was confirmed right within that scope.

If the old version had business bugs, however, matching results **do not prove** both are right. Pair old–new comparisons with an **independent specification suite** and label which differences are intentional bug fixes. For side-effecting paths like payments, never fire both implementations concurrently on live transactions just to compare; use safe test sandboxes and proper observability.

## 6. Once Tests Pass, Has Change Cost Actually Dropped?

Right after refactoring, the team can verify these **structural** facts:

- One threshold/fee policy has a single implementation site.
- Both call paths depend on the same `DeliveryFeePolicy` contract.
- Simulating a threshold change in review no longer edits two separate fee expressions.
- Tests verify the policy directly without booting full checkout and invoicing environments.

This is **early evidence** that change cost *is likely* to drop. To know **actual** cost, observe subsequent similar changes.

### Pick Metrics Reflecting Real Work

| Metric | How to Collect | Interpretation Risk |
| --- | --- | --- |
| **Places needing rule edits** | Review diffs of policy-change PRs | Fewer rule sites does not guarantee less overall work |
| **Affected files/modules** | Git diffs/PRs and review notes | File count ignores edit difficulty |
| **Time to make changes** | Sensible start milestone → PR ready/merged | Varies by requirement size, author, review wait times |
| **Verification duration** | Test runtime, setup, and manual check time | Faster tests might skip vital scenarios |
| **Review iterations** | Review cycles for comparable changes | Stricter review can raise rounds while cutting bugs |
| **Regressions per change opportunity** | Changes causing bugs / similar changes in period | Small samples, varying detection quality, impact scale |
| **Incident resolution time** | Detection to recovery per agreed convention | Depends on severity, ops, and external systems |

Define these metrics **before comparing**. For instance, does "fix time" include waiting while a reviewer is on leave? Counting full lead time means review schedules can skew figures unrelated to code structure.

**Never measure productivity solely by deleted lines.** Deleting 500 lines while adding a cryptic abstraction layer can raise edit cost; adding a clear domain class can make future work easier even as line count grows.

## 7. Before–After Comparisons Must Share Scope

Suppose a team gathers illustrative data from **comparable** shipping-fee policy changes:

| Illustrative Metric | Before Remediation | After Remediation |
| --- | ---: | ---: |
| Independent locations holding the rule | 2 | 1 |
| Median time to implement a policy change | 6 hours | 4 hours |
| Median code files modified | 4 | 2 |
| Observed changes of the same category | 20 | 24 |
| Changes with logged regression bugs | 3 | 1 |

From the table:

- Rule implementation points fell **2 → 1**: a direct structural outcome.
- Median edit time dropped **6 → 4 hours** across the two observed samples.
- Logged regression rate per change was **3/20 = 15%** before vs. **1/24 ≈ 4.2%** after.

**These are purely illustrative numbers showing how to read reports**, not measurements from any real project. Sample differences **do not prove refactoring alone caused the drop**. Moreover, 20 and 24 changes form a fairly small sample for drawing firm conclusions about future bug rates.

### Confounders to Check

- **Requirement difficulty:** did post-refactor edits only tweak constants, whereas prior edits added new delivery types?
- **Staffing:** did the team add senior engineers or finish onboarding?
- **Process:** did CI, test automation, or review turnarounds shift during the same period?
- **Usage volume:** were order volume, markets, and order mixes comparable?
- **Bug logging:** did regression definitions or bug-reporting systems change?
- **Versions and configs:** same JDK, business flows, and deployment setup?
- **Side effects outside edited area:** did a shared policy increase bugs in another feature?

When these factors shift heavily, **document and qualify interpretations**. Compare similar change cohorts, stratify by difficulty, examine pre-improvement trends, or use a fitting control area if available. Never run risky experiments on real users just to measure risk reduction.

## 8. "Fewer Incidents" Must Be Read Alongside Incident Opportunity

Suppose after remediation, zero fee bugs are reported for one month. You may say:

> "Within this month's monitoring scope, no fee calculation bugs were observed."

**Never say:**

> "We completely eliminated any possibility of miscalculating fees."

Bugs can be rare; transaction volume might be low; edge data might not have appeared yet; monitoring might miss minor discrepancies. **Zero observed events does not mean zero probability.**

When measuring operational risk, record:

| Field | Question |
| --- | --- |
| **Event to prevent** | "Invoice disagrees with checkout fee" or "all delivery bugs"? |
| **Denominator / opportunity** | Orders processed, policy updates, feature requests? |
| **Time window** | Observed from which date to which date, and which versions? |
| **Detection method** | Data reconciliation, alerts, customer reports, or regression tests? |
| **Impact level** | Fee discrepancy size, affected customers, refunds needed? |
| **Blind spots** | Is any data unreconciled or flowing outside the system? |

A useful metric might be **orders showing fee discrepancies per 10,000 orders with both checkout and invoice data**, rather than raw ticket counts. Still, this only means something if both data sources are **properly reconciled**, the denominator is clear, and detection coverage is known.

Even as bug rates fall, check whether **a single bug now carries a bigger blast radius**. Consolidating logic into one shared component puts multiple flows at the mercy of one shared mistake.

## 9. Verifying Risk Reduction via Layered Evidence

For debt touching correctness, security, or concurrency, never wait for production outages before evaluating.

| Evidence Layer | What Can Be Verified Early | Limitations |
| --- | --- | --- |
| **Code/design review** | Single rule owner; clear dependencies, preconditions, side effects | Review does not prove all runtime paths |
| **Unit tests** | Correct outputs on boundaries and key combinations | Does not test live DB, APIs, or real config |
| **Mutation/property testing** | Tests catch specific logic mutations; invariants hold across generated inputs | Limited to chosen mutants/generators and oracles |
| **Integration/contract tests** | Real components exchange results and data per contract | Test environment can differ from production |
| **Controlled staging/canary** | Near-real flow behavior, latency, and error signals on deploy | Does not represent all loads/states |
| **Production observation** | Fee mismatches, complaints, post-release incidents | Reporting lag, confounders, detection blind spots |

### Key Verifications in the Shipping Fee Example

1. **Correctness:** do fees at 499,999, 500,000, 500,001 VND and EXPRESS match the rules?
2. **Consistency:** do checkout and invoicing pull from the same policy, or does another path still calculate separately?
3. **Compatibility:** do issued invoices avoid wrongly recalculating when policy changes over time?
4. **Performance:** did the shared policy introduce I/O or raise critical-path latency?
5. **Availability:** can one bad policy update break every channel together? Are tests, alerts, and rollback ready?
6. **Input data:** does `subtotalVnd` in checkout and invoicing share exact definitions for tax, discounts, rounding, and timing?

Point six is vital: **calling the same function does not guarantee matching results if two callers pass values with different semantics**. Verify data contracts, not just code consolidation.

## 10. Do Not Turn Risk Reduction into Score Chasing

Common traps leading to false conclusions:

| After Fixing, Metric... | What May Have Improved | What Still Needs Verification |
| --- | --- | --- |
| Duplication drops | Fewer logic copies, fewer edit points | Do both cases truly share the same rule? |
| Complexity drops | Fewer branches inside one method | Is overall flow clearer, or just fragmented? |
| Coverage rises | More lines/branches executed by tests | Do assertions verify real business expectations? |
| Static warnings drop | Some issues were resolved | Were rules silenced or files excluded? |
| CI duration drops | Faster feedback loop | Were critical tests deleted or weakened? |
| Bug tickets drop | Fewer bugs logged | Did denominator, traffic, or reporting change? |
| Review time drops | PRs may be easier to read | Are reviews still checking real risks? |

Before announcing "debt reduced," combine **metrics + causal mechanism explanation + behavioral verification**. Any metric turned into a target loses value as a quality signal.

## 11. Paydown Cost and Benefit Do Not Arrive Simultaneously

Fixing technical debt carries costs too:

- Analysis, design, and writing characterization/spec tests.
- Refactoring and code review effort.
- Deployment, data migration, or compatibility support.
- Regression risk from structural changes.
- Ongoing maintenance of new abstractions or post-fix operations.

Therefore, evaluate **net benefit** over a period, not just hours saved on a single PR.

**Hypothetical** example: a team spends 16 hours consolidating policy and adding tests. If each subsequent similar policy edit saves ~2 hours on average, then after **8 comparable changes**, observed saved hours may **offset the initial 16 hours**, *provided* measurement and task scope remain comparable.

This is only a **simplified break-even model**; it omits ops cost, new test maintenance, opportunity costs of other work, benefit certainty, and avoided-incident value. For high-impact risks, the primary gain may be **cutting probability of major loss**, not immediately saving a few work hours.

Never pretend to compute exact dollar values for every risk without probability and impact data. Present **estimate ranges**, assumptions, and unknowns instead of a pseudo-precise ROI figure.

## 12. When to Conclude "Reduced," "Early Signs," or "Unclear"?

Honest reporting separates **levels of evidence**:

| Assessment Status | When Appropriate | Example Wording |
| --- | --- | --- |
| **Confirmed structural improvement** | Diffs/reviews prove responsibilities or dependencies changed | "Two independent fee calculators were consolidated into one policy." |
| **Confirmed behavior within test scope** | Fitting tests and reviews passed | "STANDARD/EXPRESS boundary cases pass at unit level and across checked callers." |
| **Early indicators of lower cost/risk** | Edit sites or testability improved, lacking long-term data yet | "Policy edits now touch one place; monitoring upcoming similar PRs." |
| **Observed cost/risk drop in sample** | Before–after data using matching definitions, sample size, and declared conditions | "Median edit time dropped across comparable PRs during the observation window." |
| **Insufficient evidence** | Too few changes, missing baseline, non-comparable environments | "Cannot yet conclude effect on regression rate." |
| **Failed or new debt created** | Regressions appeared, shared structure slows edits, or cost rose | "Shared policy widened blast radius; boundary needs adjustment." |

**Never use a single "DONE" state for both execution progress and verified impact.** A ticket can be technically complete while impact monitoring remains open with a specific milestone and owner.

## 13. Post-Remediation Verification Process

A repeatable workflow for many debt items:

1. **Document before fixing.** Describe the debt mechanism, evidencing changes/incidents, code scope, and business impact. Avoid merely writing "ugly code."
2. **Pick baseline and success criteria.** Define matching metrics, observation windows, denominators, and limits. Separate structural, behavioral, and real-world outcome criteria.
3. **Protect behavior before refactoring.** Write spec and regression tests for critical paths. Verify real requirements instead of assuming old code is the oracle.
4. **Fix in controllable scope.** Refactor step by step, keeping API boundaries and side effects; separate intentional policy edits from structural edits.
5. **Verify right after fixing.** Unit/integration tests, structural review, behavioral checks, and boundary tests; document what remains untested.
6. **Monitor subsequent changes and incidents.** Track edit counts, duration, bug reproducibility, incidents per opportunity, and performance under set conditions.
7. **Evaluate confounders.** Did staffing, load, processes, tools, requirement difficulty, or bug-reporting practices influence outcomes?
8. **Conclude by evidence level.** You may confirm cleaner structure without claiming long-term costs dropped yet. If gains miss, adjust the design or hypothesis.
9. **Record residual risk and lessons.** Update ADRs, debt tickets, design docs, or measurement reports per project conventions.

In code review, a useful question is: **"Which mechanism making changes costly or error-prone did we eliminate, and what evidence shows that holds beyond a diagram?"**

## 14. Actionable Result Report Template

A concise summary can record:

| Item | Illustrative Content |
| --- | --- |
| **Debt item** | Two independent shipping fee branches in checkout and invoicing |
| **Encountered issue** | Policy updates touched multiple places; risk of mismatched results |
| **Hypothesis** | Consolidating rules cuts edit sites and risk of missing a flow |
| **Changes made** | Created `DeliveryFeePolicy` and wired both callers to reuse it |
| **Structural evidence** | Two implementation sites → one site; eliminated two separate threshold constants |
| **Behavioral evidence** | Tested 499,999/500,000/500,001 VND and EXPRESS; tested both callers |
| **Post-change data** | Tracking time, edited files, and regressions on comparable PRs |
| **Limitations** | Insufficient comparable changes yet to conclude long-term defect rate |
| **Residual risks** | One policy bug affects both flows; potential subtotal definition differences |
| **Next actions** | Add end-to-end integration test and review results after observation period |

No need to turn every minor debt fix into a huge report. Yet for debt affecting **payments, access control, sensitive data, or availability**, preserving evidence, assumptions, and decisions is vital.

## 15. Case Exercise

A team just replaced three duplicated timeout handlers with a shared `RetryPolicy`. They report:

~~~text
Before: 3 retry logic locations, 420 lines, 12 tests.
After: 1 retry logic location, 300 lines, 20 tests.
Conclusion: Technical debt reduced by 50%, system is safer.
~~~

Suppose the system sends transaction-creation requests to a partner. Cases occur where **the partner succeeded in processing, yet the response back to our app was lost**.

**Question A.** What did the report actually prove? What remains unproven?

**Question B.** Name one major risk of consolidating retries without handling idempotency.

**Question C.** Propose appropriate tests and operational evidence before claiming risk dropped.

**Question D.** After one month with zero reported incidents, can you claim duplicate-transaction risk is 0? What extra data is needed?

**Question E.** Rewrite the conclusion separating structural outcomes, verified behaviors, and long-term impact needing continued monitoring.

### Suggested Answers

**A.** The report shows **retry logic locations** and **line counts** fell while test count rose. It **did not measure** edit duration, coverage of critical failure paths, duplicate transaction counts, incident rates, or operational costs. More tests do not prove tests check the right risks; there is no basis for claiming "debt dropped 50%" from line counts.

**B.** When the partner completed the transaction yet the client timed out, retrying can create a **second transaction** without an idempotency key or reconciliation check. Centralizing retry logic can even spread that same bug across more flows.

**C.** Review retry and idempotency contracts; test normal success paths; test timeouts before partner processing; **test timeouts after partner processing**; test re-submitting the same request ID; test max retry caps, backoff, and non-retryable errors. At integration boundaries, verify two transactions are never created for one logical request, and track real duplicate transactions, timeouts, and retries against an appropriate denominator.

**D.** No. Traffic might be insufficient, that specific timeout case might not have hit, or duplicate detection might be missing. You need request counts, timeout/retry counts, reconciliation records, monitoring coverage, time window, and deployment environment. Even zero logged cases carry uncertainty.

**E.** A grounded report reads: "Consolidated retry logic from three places into one and added eight tests. Verified scenarios are listed by scope; currently there is insufficient data to confirm duplicate-transaction risk or long-term change costs dropped. The team will add post-success timeout tests, transaction reconciliation, and monitor similar changes next cycle." That beats an undefined "debt reduction" percentage.

## Takeaway

**Addressing technical debt is an investment aimed at cutting future work cost or risk.** Merged PRs, fewer lines, or lower complexity/duplication are only **evidence of structural change**. To prove benefit, verify **behavior stays right**, confirm **the debt-causing mechanism was removed**, then observe **cost and risk across real edits or operations**.

State hypotheses and baselines beforehand, measure under consistent definitions, declare denominators and confounders, use proper tests and reviews, and report clearly **what is confirmed, what is only an early indicator, and what lacks sufficient evidence**. The goal is not prettier dashboards, but making source code **more reliable, understandable, and changeable with lower cost and risk**.
