# Choosing an Improvement Goal Specific Enough to Verify

In a retrospective meeting, the team agrees that "code quality needs to get better." Everyone offers ideas: increase coverage, reduce complexity, rewrite an old module, shorten review times, and add static analysis. After a few weeks, the team has more tests and a new dashboard, yet still cannot answer the question: **which user or engineering problem actually decreased?**

A broad call to action often generates plenty of activity but rarely produces a verifiable improvement decision. To improve continuously, a team must choose **a goal specific enough** to define scope, desired outcome, measurement method, timeline, and owner. Only when the goal is clear can the team choose appropriate actions and determine what evidence shows things actually got better.

In the **CODE_QUALITY_FUNDAMENTALS** module, we learn the properties that determine whether code is **reliable, understandable, and easy to change**. In the **Continuous Improvement** chapter, this lesson focuses on **choosing an improvement goal specific enough to verify**. The focus is turning vague statements into measurable goals tied to a real problem while keeping quality guardrails intact rather than sacrificing them to hit a target.

## Learning Objectives

After this lesson, you can:

- Distinguish broad wishes, activities to perform, outputs, and improvement outcomes.
- Select problems based on evidence of impact, frequency, cost, and controllability.
- Write a goal specifying scope, subject, baseline, target level, deadline, and owner.
- Choose suitable outcome metrics, leading indicators, and guardrail metrics.
- Define measurement rules, denominators, data sources, observation windows, and confounding factors.
- Avoid setting targets that incentivize optimizing scores while degrading real quality.
- Turn a goal into a hypothesis, small experiment, and evaluable improvement loop.

## 1. Start from the Problem to Improve, Not the Solution

Statements like the following often appear in technical plans:

- "Raise code quality."
- "Increase test coverage."
- "Reduce technical debt."
- "Make CI faster."
- "Improve maintainability."

These express areas of interest, yet **do not identify the specific problem to solve**. For instance, "increase coverage" is an activity or metric; it does not say which behavior lacks evidence, which bug is occurring, or what impact users experience.

Start by asking:

> **What is happening that we want to change, and who is affected?**

Examples:

| Initial statement | More specific problem |
| --- | --- |
| Code is hard to maintain | Every shipping-fee policy change requires editing two modules and manual checks to prevent mismatched results |
| Tests are not good enough | Free-shipping threshold tests do not check boundary values properly, allowing a `>` vs. `>=` bug to slip through |
| CI is too slow | p95 PR feedback time exceeds 45 minutes, most of which is waiting for runners and environment startup |
| Reviews are ineffective | PRs of the same type require many clarification rounds because goals and expected behavior are undocumented |
| High technical debt | A frequently changing module causes many regressions and has long recovery times |

A good improvement candidate usually has **initial evidence**, an affected group or component, and an investigable mechanism.

### Do Not Confuse Symptoms with Causes

Suppose regression bugs increase. Possible causes include:

- Missing tests for a business rule.
- A module with high coupling where changes ripple widely.
- CI skipping integration tests.
- Oversized PRs preventing deep review.
- Shifting requirements or unvalidated input data.

If the team picks "increase coverage" before investigating causes, they may write tests unrelated to the regressions. **A good goal ties to the problem; solutions are chosen only after forming a hypothesis about the cause.**

## 2. Distinguish Activities, Outputs, and Outcomes

An improvement plan usually has three layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Activity** | What will the team do? | Refactor fee policy, add boundary tests, update pipeline |
| **Output** | What artifact does the work produce? | One shared policy, tests for 499,999/500,000/500,001 VND |
| **Outcome** | What changes in workflow or system behavior? | Rate of fee-mismatched invoices drops; policy changes touch fewer places |

An improvement goal should describe the **outcome**. Activities and outputs are the means to achieve that outcome.

Examples:

- "Write 20 more tests" is an activity/output.
- "Raise branch coverage to 90%" is a metric target.
- "Reduce fee calculation errors at the free-shipping threshold across checkout and invoicing" is an outcome-oriented goal.

Coverage can serve as a **leading indicator** if new tests genuinely exercise critical branches. Yet rising coverage does not automatically prove fee errors dropped. You need tests with independent expected results and data on actual discrepancies.

### Goal Alignment Tree

~~~text
PROBLEM
Customers receive invoices with a different shipping fee than quoted
                 |
                 v
HYPOTHESIS
Two modules implement the same policy independently, leading to drift
                 |
                 v
ACTIVITY
Consolidate policy + add boundary tests + verify both callers
                 |
                 v
OUTPUT
Single rule owner and contract test suite
                 |
                 v
DESIRED OUTCOME
Rate of orders with fee discrepancies drops
                 |
                 v
VERIFICATION
Reconcile using the same definition, denominator, and time window
~~~

Activities may finish on schedule while the outcome stays flat. If so, learn from the result and revise the hypothesis rather than defaulting to doing even more activities.

## 3. Choose a Problem That Matters Enough and Is Actionable

Not every problem should become the goal for the next cycle. Weigh at least five factors:

1. **Impact:** to what degree does the problem affect users, data, revenue, safety, or team time?
2. **Frequency:** does the problem occur often or only in a rare situation?
3. **Current cost:** how much time does the team spend handling, verifying, rolling back, or supporting it?
4. **Controllability:** does the team have the authority and capability to change the underlying mechanism?
5. **Uncertainty:** is there enough evidence to act, or is an exploratory step needed first?

### Illustrative Prioritization Table

| Problem | Impact | Current evidence | Controllability | Reasonable next step |
| --- | --- | --- | --- | --- |
| Invoices show wrong shipping fee | High, affects amount customers pay | Reconciliation mismatches recorded | Team owns both modules | Choose as an improvement goal |
| Confusing variable names in an internal utility | Low, rarely changes | Review noted poor readability | Quick to fix | Fold into routine work |
| CI occasionally waits long for runners | Medium, affects many PRs | Queue time metrics available | Needs infra team coordination | Investigate root causes first |
| A dependency nearing end-of-support | Potentially high security/ops impact | Confirmed end-of-support date | Team can upgrade | Put into separate risk plan |

This is not a fixed scoring rubric. For security or data-loss risks, **severity can outweigh frequency**. A rare incident with massive consequences can still be top priority.

### Keep Scope Small Enough to Learn

"Improve overall module quality" is usually too broad. Narrow it down to:

- "Reduce fee discrepancy errors in the checkout and invoicing flows."
- "Reduce p95 CI feedback time for PRs touching only the pricing module."
- "Reduce flaky test occurrences in the billing integration suite."
- "Reduce the number of places edited when changing the free-shipping threshold."

A narrow goal does not mean small impact. It helps the team see **which change produced which result**.

## 4. Writing a Verifiable Goal

A sufficiently specific goal usually answers:

- **Subject/scope:** which module, flow, user segment, or change type?
- **Result:** what should increase, decrease, or remain guaranteed?
- **Baseline:** where does it currently stand?
- **Target:** what level is desired?
- **Deadline:** when will it be evaluated?
- **Measurement:** what definition, data source, and denominator will be used?
- **Owner:** who coordinates and reports?
- **Guardrails:** what must not degrade while pursuing the goal?

### Goal Sentence Template

> Within **[scope/subject]**, decrease or increase **[outcome to change]** from **[baseline]** to **[target]** by **[deadline]**, measured by **[metric definition + data source]**, while keeping **[guardrails]** within agreed limits. **[Owner]** is responsible for tracking and reporting.

Example:

> Within the checkout and invoicing flows for STANDARD delivery, reduce the rate of orders with differing shipping fees between the two steps from a baseline of 8 cases per 10,000 eligible orders to no more than 2 per 10,000 orders within 8 weeks after deployment. Measured by reconciling matching order IDs under the same policy version; observe across at least 20,000 eligible orders. Do not increase checkout p95 latency by more than 5% over baseline and introduce zero invoice write errors. The Billing team owns weekly reporting.

**The numbers above are illustrative examples only.** In real projects, targets must reflect baseline data, acceptable risk, transaction volume, and measurement feasibility. If 20,000 orders are insufficient to evaluate a very rare error, extend the observation window or pair with controlled testing.

### Testing a Good Goal with Questions

| Question | If the answer is "no" |
| --- | --- |
| Will others understand the exact scope? | Narrow the module, flow, or change type |
| Is the current state known? | Collect baseline before committing to a target |
| Is the metric defined? | Specify numerator, denominator, source, and period |
| Can the team influence the outcome? | Pick an issue within control or coordinate owners |
| Is there an evaluation deadline? | Lock milestone and observation window |
| Are quality protections defined? | Add guardrails |
| Is someone accountable? | Assign a clear owner |

## 5. Use SMART as a Sanity Check, Not a Rigid Formula

The SMART framework checks whether a goal is clear enough:

| Component | Meaning | Question |
| --- | --- | --- |
| **Specific** | Specific | Exactly what needs improvement? |
| **Measurable** | Measurable | What evidence shows progress? |
| **Achievable** | Achievable | Does the goal fit available resources and scope? |
| **Relevant** | Relevant | Does the outcome address an important problem? |
| **Time-bound** | Time-bound | When will results be evaluated? |

SMART alone does not guarantee the right goal. A target like "100% coverage in two weeks" can be specific and measurable yet unrelated to defect causes. A goal like "zero critical security bugs" can be important yet requires defining scope, detection methods, and observation window.

Use SMART to spot **ambiguities**, then add baseline, metric definition, and guardrails.

## 6. Choosing Outcome Metrics and Leading Indicators

An improvement goal usually needs multiple metric types:

### Outcome Metric — Measuring Results

Outcome metrics answer what changed for users, the product, or the work:

- Rate of fee-mismatched invoices.
- Post-release regression defect rate.
- Median completion time for a comparable change.
- Incidents per comparable volume of requests.
- p95 latency of a business flow.

### Leading Indicator — Early Signals

Leading indicators show whether the team completed actions likely to drive the outcome:

- Number of places implementing a rule dropped from two to one.
- Verified tests exist for boundary values.
- Percentage of policy-changing PRs using the new shared policy.
- Percentage of flaky tests triaged and assigned an owner.
- Number of modules able to build/test independently.

Leading indicators typically move earlier than outcomes, yet **do not replace final results**.

### Guardrail Metric — Protecting Against Regressions

Guardrails prevent improving one dimension by degrading another:

- No increase in invoice write failures.
- Checkout p95 stays within agreed limits.
- Integration tests protecting permissions or transactions are not dropped.
- No rise in rollback rate or critical incidents.
- Review turnaround does not drop by skipping required reviewers.

### Illustrative Metric Set for the Fee-Mismatch Goal

| Type | Metric | Role |
| --- | --- | --- |
| Outcome | Orders with fee discrepancy / total eligible orders | Measures the problem to reduce |
| Leading | Number of places owning the fee rule | Verifies structural change |
| Leading | Passing tests immediately below, at, and above threshold | Verifies critical edge cases are protected |
| Guardrail | Checkout p95 latency | Prevents solution from slowing the flow noticeably |
| Guardrail | Invoice write failures and rollbacks | Protects integrity and deployability |

You do not need dozens of metrics for one small goal. Pick **one primary outcome**, a few meaningful leading indicators, and relevant guardrails.

## 7. Define Measurement Before Setting a Target

A well-named metric can still mislead if its calculation is undefined.

For "rate of orders with fee discrepancies," clarify:

| Element | Definition to lock down |
| --- | --- |
| **Numerator** | Count of order IDs whose checkout shipping fee differs from the invoiced fee after normalizing to the same policy |
| **Denominator** | Total eligible orders containing both values for reconciliation |
| **Unit** | Cases per 10,000 eligible orders |
| **Scope** | STANDARD delivery across selected checkout channels |
| **Timeframe** | Weekly, starting from deployment of the new version |
| **Exclusions** | Test orders, orders canceled before invoicing, incomplete records — must be explicitly defined |
| **Source** | Reconciliation table or events carrying order ID and policy version |
| **Cadence** | Weekly aggregation, checking for missing data |

Formula:

\[
\text{Fee mismatch rate per 10,000 orders}
=
\frac{\text{Orders with fee mismatch}}
{\text{Eligible reconciled orders}}
\times 10,000
\]

If one order is miscalculated multiple times, should the numerator count **unique orders** or **mismatch events**? The answer depends on the goal, but it must be decided upfront and applied consistently.

### Do Not Change Definitions Between Baseline and Results

Suppose baseline included EXPRESS orders while the follow-up period counted only STANDARD. The rate might drop even though the system did not improve. If test-order exclusions change or a new data source is added, document it and recompute baseline if possible.

When direct comparison is impossible, report that **the measurement method changed** and avoid claiming an exact reduction.

## 8. Baselines and Targets Must Be Grounded

Baseline shows the state before intervention. It can come from:

- Reconciled production data.
- PR and ticket history over a defined window.
- CI durations and runner-minutes from the pipeline.
- Triaged test failures and incidents.
- A representative work sample observed systematically.

If no baseline exists yet, the first goal can be **establishing reliable measurement** rather than promising an ungrounded reduction.

### Choose Targets Based on Impact and Measurability

Do not pick a target because it is a round number or because another team hit it. Consider:

- Is baseline volatile or stable?
- Is observation volume high enough to distinguish real change from normal noise?
- Do the team's actions directly influence the metric?
- Do technical or operational constraints make the target infeasible?
- Is the expected improvement meaningful for users or team cost?

For rare errors, a few incident-free weeks may not be enough evidence. Combine **targeted risk testing** with longer production monitoring. Never use zero incidents to conclude failure probability is zero.

## 9. Writing a Falsifiable Hypothesis

After picking the problem and goal, state the mechanism hypothesis:

> If **[specific change]** is made in **[scope]**, then **[outcome]** will shift in **[expected direction/level]**, because **[causal mechanism]**. We will verify using **[metrics/tests]** while monitoring **[guardrails]**.

Example:

> If checkout and invoicing both call a single `DeliveryFeePolicy`, cases where the two flows apply different thresholds will decline, because the rule is no longer implemented independently in two modules. The team will reconcile fees by order ID and verify tests at 499,999, 500,000, and 500,001 VND, while monitoring checkout p95 and invoice write errors.

A good hypothesis can be falsified. If the shared policy is deployed yet input data differs between the two flows, fee mismatches can still happen. In that case, the initial causal hypothesis was incomplete.

## 10. Turning the Goal into a Small Experiment

Do not start with a sweeping refactor before knowing whether the change helps. Pick a small observable scope:

1. Pick one order type or module with a confirmed problem.
2. Gather baseline and verify measurement data.
3. Write acceptance tests for the business rule and boundary values.
4. Change one primary mechanism: e.g., move the policy into a shared component.
5. Run unit/integration tests and review callers.
6. Deploy within an observable scope if risk permits.
7. Reconcile results over the defined period.
8. Compare against baseline, check guardrails, and note confounders.

### Java Example: Tests Protecting the Policy Boundary

Suppose the STANDARD rule is free shipping from 500,000 VND upward:

~~~java
public final class DeliveryFeePolicy {
    private static final long FREE_THRESHOLD_VND = 500_000;
    private static final long STANDARD_FEE_VND = 20_000;

    public long calculateStandardFee(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return subtotalVnd >= FREE_THRESHOLD_VND
            ? 0
            : STANDARD_FEE_VND;
    }
}
~~~

Tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DeliveryFeePolicyTest {
    private final DeliveryFeePolicy policy = new DeliveryFeePolicy();

    @Test
    void standardDeliveryIsChargedBelowThreshold() {
        assertEquals(20_000, policy.calculateStandardFee(499_999));
    }

    @Test
    void standardDeliveryIsFreeAtThreshold() {
        assertEquals(0, policy.calculateStandardFee(500_000));
    }

    @Test
    void standardDeliveryIsFreeAboveThreshold() {
        assertEquals(0, policy.calculateStandardFee(500_001));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.calculateStandardFee(-1)
        );
    }
}
~~~

These tests are **leading evidence**: they show the selected cases are protected in unit tests. They do not yet prove production fee mismatches dropped. Confirming the outcome requires checking both actual flows and reconciling appropriate production data.

## 11. Tracking Progress Without Turning Metrics into Perverse Targets

When a metric becomes a target, teams can accidentally optimize the number by stripping its meaning:

| Gameable target | Resulting behavior | Safeguard |
| --- | --- | --- |
| Coverage must reach 95% | Add tests that execute code without assertions | Review expected-value quality and test risky scenarios |
| PRs must close in 1 day | Over-split PRs or close unresolved tickets | Measure quality, rework, and escaped defects too |
| Zero reported bugs | Avoid logging bugs or downgrade severity | Cross-check telemetry, support, and user data |
| CI must be under 10 minutes | Drop integration tests from required gates | Track post-merge bugs and keep broad suites on schedule/milestones |
| Reduce line count by 20% | Collapse code into cryptic abstractions | Review responsibilities and real change cost |
| Zero findings | Disable rules or exclude directories | Audit scan config, baselines, and suppressions |

Do not use metrics mechanically for individual performance evaluation. Quality goals should help the team **learn and improve the system**, not incentivize hiding issues or picking easy score-boosters.

### Watch for Unintended Consequences

An improvement can hit its main outcome while causing side effects:

- Fee mismatch rate drops, yet checkout p95 rises.
- CI speeds up, yet more integration bugs escape.
- Affected module count shrinks, yet one shared module becomes a bottleneck.
- Logged bug count drops, yet telemetry also dropped.

This is why guardrails and qualitative reviews are needed, not just a target table.

## 12. Using the PDCA Cycle to Learn from Results

PDCA consists of four steps:

| Step | Action | Question |
| --- | --- | --- |
| **Plan** | Pick problem, baseline, hypothesis, target, metrics, and guardrails | What do we want to change and why? |
| **Do** | Test the change within controlled scope | Did we apply the planned change accurately? |
| **Check** | Measure outcome, leading indicators, and guardrails | What does the evidence show changed? |
| **Act** | Standardize, adjust, or stop the approach | Should we scale, revise the hypothesis, or revert? |

~~~text
        +-----------------------+
        | PLAN                  |
        | Problem, baseline,    |
        | target, hypothesis    |
        +-----------+-----------+
                    |
                    v
        +-----------------------+
        | DO                    |
        | Scoped experiment     |
        +-----------+-----------+
                    |
                    v
        +-----------------------+
        | CHECK                 |
        | Measure results/risks |
        +-----------+-----------+
                    |
                    v
        +-----------------------+
        | ACT                   |
        | Standardize / adjust  |
        +-----------+-----------+
                    |
                    +------> Next cycle
~~~

If the target is missed, do not assume the team simply did not work hard enough. Possible reasons:

- The causal hypothesis was wrong.
- The change was not applied broadly enough within scope.
- The metric was misdefined or data was missing.
- The observation window was too short.
- External factors shifted.
- The solution caused side effects offsetting its gains.

An improvement cycle has value even when the hypothesis is disproved, provided the team records what was learned and adjusts based on evidence.

## 13. Reusable Improvement Goal Template

You can use this concise template in an issue or team plan:

~~~text
PROBLEM
What is happening? Who/what is affected?

INITIAL EVIDENCE
Which incidents, PRs, data, tests, feedback, or observations confirm the problem?

SCOPE
Modules, flows, change types, user groups, and what is out of scope.

BASELINE
Current metric, definition, numerator/denominator, data source, timeframe.

GOAL
Target outcome, magnitude of change, and evaluation deadline.

HYPOTHESIS
Which change will affect the outcome, and via what mechanism?

LEADING INDICATORS
Which outputs/early signals show actions are moving in the right direction?

GUARDRAILS
What must not degrade?

OWNER
Who coordinates, who provides data, and who validates business rules?

VERIFICATION PLAN
Tests, reviews, dashboards, observation window, and fallback plan if unmet.

RISKS / CONFOUNDERS
What could make results hard to interpret?
~~~

This template does not need lengthy prose for every task. For small improvements, condense it to a few lines; for changes affecting money, data, or security, preserve enough assumptions and evidence for others to review.

## 14. Case-Study Exercise

A billing engineering team has three proposals for the next improvement cycle:

**Proposal A — Increase coverage**

> Raise line coverage across the whole module from 68% to 90% within one month.

**Proposal B — Reduce fee discrepancy bugs**

> In the STANDARD checkout and invoicing flows, reduce the rate of orders with mismatched fees from the measured baseline to a lower level within eight weeks; reconcile by order ID and keep checkout p95 within current limits.

**Proposal C — Rewrite billing**

> Replace the entire billing module with a new framework next quarter because current code is hard to read.

The team currently has some data:

- Multiple cases exist where invoices and checkout disagree on fees right at the free-shipping threshold.
- Two modules contain two nearly identical fee-calculation snippets.
- No branch coverage report exists yet for boundary values.
- No agreed definition of "fee-mismatched order" or reconciliation data source exists yet.
- No evidence indicates the current framework cannot be upgraded.

**Question A.** Which proposal is closest to an outcome goal? Why?

**Question B.** What data must be collected before setting a concrete target for Proposal B?

**Question C.** Propose one outcome metric, two leading indicators, and two guardrails for Goal B.

**Question D.** Why shouldn't line coverage be used as the sole goal?

**Question E.** Rewrite Goal B using scope, baseline, target, deadline, measurement, and owner. If no reliable baseline exists yet, what should be done first?

### Suggested Answers

**A.** B is closest to an outcome because it ties to a specific user-facing issue: checkout and invoicing calculate different fees. A targets a proxy metric without naming a defect or behavior to improve. C is a major solution with no evidence that the current framework is the cause.

**B.** Define eligible orders, fee comparison logic, numerator/denominator, channels and delivery types, handling of canceled orders or missing data, baseline timeframe, and policy version. Order volume is also needed to assess whether a target is meaningful.

**C.**

- Outcome: orders where checkout fee differs from invoice fee per 10,000 eligible orders.
- Leading indicator 1: independent implementations of the fee policy reduced from two to one.
- Leading indicator 2: tests with independent expected values immediately below, at, and above the threshold, plus tests verifying both callers.
- Guardrail 1: checkout p95 does not exceed agreed limits.
- Guardrail 2: invoice write errors and rollbacks do not increase.

**D.** Coverage measures code executed under the tool's model, not whether expected values are correct or important business scenarios were chosen. A test can hit a branch without asserting the right threshold output. Inspect test oracles, branches, and real data.

**E.** Example once baseline exists: "In STANDARD checkout and invoicing flows, reduce fee-mismatched orders from 8/10,000 to at most 2/10,000 within eight weeks post-deployment, measured by order-ID reconciliation under the same policy across at least 20,000 eligible orders; keep checkout p95 and invoice write errors within agreed guardrails. The Billing team owns weekly tracking." Numbers are illustrative only. If no reliable baseline exists yet, first agree on definitions and collect baseline data; do not fabricate a baseline to fill out the template.

## Key Takeaways

**A good improvement goal specifies the outcome to change, scope, baseline, target, deadline, measurement method, and owner.** Activities like adding tests, refactoring, or upgrading CI are only means; explain which problem they help solve.

Pick a problem that is important enough, backed by evidence, and within your control to influence. Use outcome metrics to measure results, leading indicators to track progress, and guardrails to protect quality. If data is insufficient, start by establishing a reliable baseline. **Continuous improvement is not setting as many targets as possible; it is choosing the right thing to change, testing under control, and learning from evidence.**
