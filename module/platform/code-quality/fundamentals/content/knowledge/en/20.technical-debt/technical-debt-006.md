# Estimating with Uncertainty Ranges Instead of False-Precision Scores

During planning, the development team notices an order-processing class has accumulated many special branches. Every time a promotion policy is added, the team must edit multiple places and re-run many manual tests. Someone proposes "pay down technical debt in 12 days," another rates "debt level 8.7/10," and the plan writes down **12 days** as if the workload were known for certain.

Yet nobody has confirmed how many tests are needed, which database constraints apply, which external systems depend on it, or how often upcoming requirements will change. A number precise to one decimal place does not make initial information any more certain. On the contrary, it can obscure the assumptions governing the decision.

**Good estimates do not pretend to eliminate uncertainty.** They state the scope of work, a **grounded range of outcomes**, assumptions, and how to gather evidence to narrow that range. That way, decision-makers know when to address debt now, when to investigate further, and when to defer intentionally.

This lesson belongs to the **Technical Debt** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, where code quality is viewed through being **reliable, understandable, and easy to change**. Estimating technical debt requires weighing the cost to fix structure, the cost of continuing to live with the current structure, and the risk of getting the fix wrong. It is an engineering–product decision, not just adding up lines of code.

After this lesson, you will be able to:

- Spot **false precision** in debt scores, person-day forecasts, or homemade metrics.
- Separate **observations**, **assumptions**, and **uncertainties** when estimating.
- Express effort using ranges with clear units and scope.
- Distinguish low–high scenario ranges from probabilistic intervals like P50/P90.
- Estimate paydown cost and "debt interest" from real changes.
- Use a small Java example to compute, verify, and make range addition explicit.
- Pick short investigation, prototyping, or small refactor steps that reduce uncertainty before committing.
- Update forecasts as new evidence arrives instead of clinging to old numbers.

## 1. Technical Debt Is Not an Entry Waiting on an Accounting Ledger

In software development, **technical debt** describes technical choices or conditions that make future changes, operations, or quality assurance costlier than a more fitting alternative. Examples:

- A pricing rule set copied across three services.
- Authorization logic depending on confusing flags and strings.
- An overly old library making security updates difficult.
- A repository lacking tests across critical error states.
- A data model needing manual conversion whenever a new order type is added.

**Technical debt does not equal all old code, long code, or bugs.** Old yet maintainable code may create negligible cost. A production bug needing immediate fixing may be incident remediation, while improving structure to stop recurrence can be the debt paydown part. Draw clear boundaries rather than dumping everything disliked into a "technical debt" backlog.

The financial metaphor typically separates two parts:

- **Metaphorical "principal":** effort required to bring the design to a target state.
- **Metaphorical "interest":** extra effort or risk incurred while continuing to work with the current design.

Not all debt accrues interest steadily like a bank loan. If a code area does not change for years and causes no incidents, maintenance cost may stay low. If next month the system must expand right in that area, cost can jump suddenly.

Therefore, no reliable rule converts "complexity score 20" directly into "20 person-days of debt." Those two quantities describe completely different things.

## 2. How Does False Precision Appear?

**False precision** happens when presentation creates an impression of greater certainty than real evidence supports.

Common examples:

```text
"This debt will take exactly 12 days."

"Technical debt index = 8.73."

"Refactoring increases team productivity by exactly 27.4%."

"ROI is 143% next quarter."
```

These statements can be valid **if** measurement methodology and data are strong enough, yet usually are invalid after inspecting just a few files. In particular, digits after the decimal point do not reflect reliability.

A more helpful presentation:

```text
"If scope covers only the checkout module, we estimate roughly
11–31 person-days of development effort. The wide range stems mainly
from unclear integration constraints and regression test volume.

There is not enough evidence yet to guarantee a completion date.
We need a 1–2 day spike to identify integrations
and lock scope before scheduling."
```

Here, **11–31** is a *conditional scenario range*, not a probability interval. We do not claim "90% confident of finishing within that range" without probabilistic data.

### Questions to Ask When Hearing a Very Specific Number

1. **What is the unit?** Person-days, calendar days, machine hours, infra cost, or priority points?
2. **What is in scope?** Code edits only, or tests, migration, deployment, monitoring, and rollback too?
3. **Where did it come from?** Measured results, history of similar changes, or one person's guess?
4. **What conditions are assumed?** Stable dependencies, working existing tests, no schema changes?
5. **If an assumption is wrong, how much does the result shift?**
6. **Is there evidence to assign probabilities, or only three scenarios?**

Asking these questions does not mean refusing to plan. The goal is making **transparently conditional commitments**, rather than a single figure easily mistaken for an absolute promise.

## 3. Separate Three Information Layers in an Estimate

A good estimate should classify at least three things.

| Layer | Example | How to Use |
| --- | --- | --- |
| **Observation** | In 6 recent PRs, pricing rule changes usually edited three files and ran regression tests | Historical evidence, with source and timestamp |
| **Assumption** | Next quarter will bring 4–8 pricing policy changes | Must state who confirmed it and likelihood of change |
| **Uncertainty** | Unknown how many consumers use the old API | Needs investigation; widens the estimate range |

A common error is writing "expected 6 changes" and immediately turning it into "6 × 2 = 12 days saved" without showing whether **6** comes from a confirmed roadmap, statistics, or guesswork.

Similarly, a 10-day effort estimate from an old task may not apply if the new project lacks tests, requires backward compatibility, or must support two API versions in parallel.

### Epistemic Uncertainty and Aleatory Variability

Two useful sources of uncertainty to distinguish:

- **Epistemic uncertainty (lack of knowledge):** unknown which consumers call an API, unknown SQL scope, migration untested. Reducible through investigation, spikes, prototypes, or tests.
- **Aleatory variability (inherent variation):** review time, production load, requirement change counts, or future incidents can vary even when the system is well understood.

A dependency audit can narrow the effort range caused by missing knowledge, yet cannot guarantee next quarter brings exactly six feature requests. Both types require matching approaches.

## 4. Define Scope Before Giving a Range

Suppose the scenario is a `CheckoutManager` class combining pricing, order persistence, email sending, and many exception branches. The team wants to extract pricing policy from the checkout flow so promotions can change more safely.

Before estimating, answer:

- Separate pricing policy only for **new orders**, or refunds and historical order adjustments too?
- Keep the API and database schema intact, or change them?
- How many places call the pricing logic?
- Which rounding rules, currency units, and boundary conditions must match?
- Are existing tests strong enough as a "safety net"?
- Must multiple teams coordinate and deploy in phases?
- Must two calculation paths stay active concurrently during transition?

Until settled, "refactor checkout" is not a clear enough work unit for a meaningful number.

### Scope Includes Risk Reduction

A forecast counting only coding time often misses the heaviest parts:

```text
Inspect call sites
       |
       v
Document legacy behavior and boundary values
       |
       v
Create or update tests
       |
       v
Refactor and update callers
       |
       v
Integration / real-data testing
       |
       v
Deployment, observability, and rollback readiness
```

For code touching payments or shared state, skipping verification steps to shrink an estimate can add risk larger than the effort saved.

## 5. Use Ranges Instead of a Single Point

A simple approach is recording **conditional low–high effort ranges**, along with reasons:

| Item for Checkout Example | Low (person-days) | High (person-days) | Primary Source of Uncertainty |
| --- | ---: | ---: | --- |
| Build tests and extract pricing logic | 6 | 10 | Number of untested edge cases |
| Adjust integrations and call sites | 3 | 7 | Consumer scope unclear |
| Migration, deploy, and verification | 2 | 6 | Compatibility level and rollback |
| Conditional rework | 0 | 8 | Discovered dependencies or wrong assumptions |
| **Total illustrative range** | **11** | **31** | Conditional on scope stated above |

Every figure in the table is an **assumption for learning purposes**, not survey data from a real project. When making a real estimate, list an owner, evidence, and specific unknowns for each row.

For the non-negative intervals above, add lower bounds and upper bounds for the total interval:

\[
[6,10]+[3,7]+[2,6]+[0,8]=[11,31].
\]

This interval addition provides a **conditional outer envelope** when each item truly stays within its stated bounds. It **does not require items to be independent** to form an outer envelope; however, it yields no probability distribution for where inside the interval the total will land.

Distinguish **scenario bounds** from **hard guarantees**. If the "high" bound is merely what the team imagined during initial browsing, unknown risks can still push work past 31 days. Never call it a "guaranteed maximum."

### A Wide Range Does Not Mean a Weak Estimator

The range 11–31 reflects high unknowns. Writing "21 days" by taking the midpoint \((11+31)/2\) does not make dependencies disappear. If stakeholders ask for a single scheduling number, provide **update milestones and commitment conditions**, rather than erasing uncertainty from the report.

Example: "After a spike confirming API consumers and test scope, the team will update the range and rollout plan; completion date is not locked yet."

## 6. Do Not Confuse Scenario Ranges with Probability Intervals

At least three distinct concepts often get lumped under "estimate range":

| Expression | What Does It Mean? | What Can Be Inferred? |
| --- | --- | --- |
| **Scenario low–high** | Effort levels under low/high work assumptions | Shows sensitivity to assumptions; **carries no inherent probability** |
| **Calibrated forecast interval** | Built from historical distributions and probabilistic forecasting | Can be interpreted probabilistically if method fits |
| **Commitment boundary** | Resource or time limit accepted by management | Management decision; not synonymous with probability of success |

If a team has solid data on similar tasks and builds a forecast model, they might publish:

- **P50** completion time: per the model, ~50% of outcomes do not exceed this level.
- **P90** completion time: per the model, ~90% of outcomes do not exceed this level.

These are **quantiles of a forecast distribution**, not labels for "moderate estimate" and "worst-case estimate." Saying "P90 is 25 days" requires a model, data, and calibration checks; it cannot be derived from three arbitrary optimistic–typical–pessimistic numbers.

Without probabilistic backing, use **low/central/high scenarios** and state each level's definition. Avoid slapping "90% confident" onto a gut-feel interval.

### Three Numbers Do Not Automatically Form a Distribution

A team might write:

```text
Favorable scenario: 11 person-days.
Currently viewed as plausible: 18–22 person-days.
High-friction scenario: around 31 person-days.
```

This presentation aids discussion; it **does not** mean 18–22 is a statistical confidence interval or 31 is P90. Probabilistic labels should only appear when a forecasting method supports that meaning.

## 7. Java Example: Representing Effort Ranges Without Hiding Origins

A tiny data type prevents mixing units and interval addition bugs:

```java
record EffortRange(int minPersonDays, int maxPersonDays) {
    EffortRange {
        if (minPersonDays < 0 || maxPersonDays < minPersonDays) {
            throw new IllegalArgumentException("Invalid effort range");
        }
    }

    EffortRange plus(EffortRange other) {
        if (other == null) {
            throw new IllegalArgumentException("Range is required");
        }
        return new EffortRange(
                Math.addExact(minPersonDays, other.minPersonDays()),
                Math.addExact(maxPersonDays, other.maxPersonDays())
        );
    }

    EffortRange times(CountRange count) {
        if (count == null) {
            throw new IllegalArgumentException("Count range is required");
        }
        return new EffortRange(
                Math.multiplyExact(
                        minPersonDays, count.minCount()),
                Math.multiplyExact(
                        maxPersonDays, count.maxCount())
        );
    }
}

record CountRange(int minCount, int maxCount) {
    CountRange {
        if (minCount < 0 || maxCount < minCount) {
            throw new IllegalArgumentException("Invalid count range");
        }
    }
}
```

Java 17 illustrative snippet. `EffortRange` represents **person-days for an item**, while `CountRange` represents **number of changes or tasks**, both using non-negative integers for simplicity. Method `times` permits multiplying effort ranges only by count ranges; distinct types prevent meaningless multiplication of two effort ranges. This is **interval arithmetic**, not probabilistic forecasting.

Usage:

```java
EffortRange logicAndTests = new EffortRange(6, 10);
EffortRange integrations = new EffortRange(3, 7);
EffortRange rollout = new EffortRange(2, 6);
EffortRange unexpectedRework = new EffortRange(0, 8);

EffortRange total = logicAndTests
        .plus(integrations)
        .plus(rollout)
        .plus(unexpectedRework);

System.out.println(total); // EffortRange[minPersonDays=11, maxPersonDays=31]
```

Arithmetic clarifies how the number emerged yet **does not validate the input bounds**. If consumer count is unknown, `new EffortRange(3, 7)` remains an assumption. Types protect against representation bugs; engineering evidence and scope discussions protect estimate quality.

### Person-Days Differ from Calendar Days

**Person-day** is a unit of labor effort, not automatically one calendar day to completion. A 20-person-day job may take longer than 20 calendar days due to reviews, waiting on systems, cross-team dependencies, or sequential work that cannot be divided evenly.

Dividing person-days by headcount to predict deadlines immediately can also fail: adding people rarely shrinks duration linearly, especially when knowledge, coordination, and change boundaries overlap.

Thus, **11–31 person-days** of effort must not be written as "delivers in 11–31 business days" without scheduling dependencies and real team capacity.

## 8. Testing Arithmetic Is Not Testing Forecast Accuracy

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class EffortRangeTest {
    @Test
    void sumsRangesUsingBothBounds() {
        EffortRange result = new EffortRange(6, 10)
                .plus(new EffortRange(3, 7))
                .plus(new EffortRange(2, 6))
                .plus(new EffortRange(0, 8));

        assertEquals(new EffortRange(11, 31), result);
    }

    @Test
    void rejectsInvertedAndNegativeRanges() {
        assertThrows(IllegalArgumentException.class,
                () -> new EffortRange(8, 5));
        assertThrows(IllegalArgumentException.class,
                () -> new EffortRange(-1, 5));
    }

    @Test
    void multipliesNonNegativeBounds() {
        EffortRange extraDaysPerChange = new EffortRange(1, 3);
        CountRange numberOfChanges = new CountRange(4, 8);

        assertEquals(new EffortRange(4, 24),
                extraDaysPerChange.times(numberOfChanges));
    }

    @Test
    void detectsIntegerOverflow() {
        assertThrows(ArithmeticException.class,
                () -> new EffortRange(Integer.MAX_VALUE, Integer.MAX_VALUE)
                        .plus(new EffortRange(1, 1)));
    }
}
```

These tests verify Java type invariants and operations, **not that a real refactor will take 11–31 days**. This is an important distinction: a spreadsheet with correct formulas can still hold flawed assumptions.

A professional estimation system may use decimals, forecast distributions, correlations, and historical data. The example above simply teaches **keeping bounds and units explicit** rather than compressing everything into one number and forgetting its origin.

## 9. Estimating "Debt Interest": Extra Effort from Keeping Old Designs

Debt should be evaluated against the option of **not paying it down yet**, not solely by refactoring effort.

Suppose recent pull requests show each pricing policy change requires about **1–3 extra person-days** to edit duplicated logic, adjust tests, and run regression checks compared to a cleaner flow. The team forecasts **4–8 similar changes** next quarter.

**Potential** extra cost range if conditions resembling history repeat:

\[
[1,3]\text{ person-days/change}\times
[4,8]\text{ changes}=[4,24]\text{ person-days}.
\]

This example carries strong assumptions:

- 1–3 days is genuinely the **extra portion caused by debt**, not total feature implementation time.
- Future changes sufficiently resemble past changes.
- The 4–8 forecast reflects roadmap plans, not arbitrary numbers.
- If refactored, that drag **can be reduced**, though it does not automatically vanish completely.

Hence, **4–24 is not guaranteed savings**. It is an illustrative range of pressure that may persist if debt remains under the stated assumptions.

### Do Not Assign All Work Time as "Debt Interest"

If a feature previously took 5 days, do not assume all 5 days are debt interest. Part of that is work required regardless of how clean the design is.

To estimate the incremental portion, gather data like:

- Number of places requiring synchronized identical rules.
- Time spent tracing root causes in legacy classes.
- Observed regression fixes due to coupling.
- Environment/test setup overhead from missing boundaries.
- Repeated migration effort from lacking a shared data model.

These figures are imperfect, yet more concrete than claiming "bad code costs the team 30% productivity."

### Cost of Carrying Debt Is Not Only Person-Days

There is also production bug risk, recovery time, operational cost, and delayed product value. You can describe **impact level** and **frequency uncertainty** separately. Avoid converting every risk into money or person-days using invented probabilities.

## 10. Comparing Two Ranges Does Not Yield an Answer Automatically

In the example:

- **Pay down debt:** roughly **11–31 person-days** under the described scope.
- **Continue carrying debt this quarter:** extra effort **might be 4–24 person-days** if change assumptions hold.

The two ranges **overlap**. You cannot conclude "guaranteed payback within the quarter" or "guaranteed loss" merely by comparing midpoints.

Discuss by scenarios instead:

| Scenario | Debt Fix Cost | Extra Cost If Unfixed | What to Examine |
| --- | ---: | ---: | --- |
| Few changes, complex refactor | Near high end | Near low end | Major paydown may not be urgent yet |
| Many changes, clear refactor scope | Near low end | Near high end | Paydown may deserve priority |
| High production risk | Uncertain | Not just person-days | Evaluate consequences and safety controls |
| Unclear consumers/integrations | Wide range | Unclear | Reduce uncertainty before deciding |

Do not apply standard ROI formulas mechanically when assumptions remain preliminary. Computing expected values or probability distributions requires proper models, data, and checking **correlation** across factors.

For instance, heavy promotion changes might simultaneously make refactoring harder and raise debt-carrying cost. Never assume variables are independent merely because a spreadsheet puts them in separate cells.

## 11. Uncertainty Can Be Reduced with a Small "Spike"

A wide range often carries a message: **important questions remain unanswered**. Rather than debating 18 vs. 22 days, the team can choose a short technical experiment.

Example 1–2 day spike to:

1. List consumers of `CheckoutManager` and pricing logic.
2. Determine whether schema/database dependencies exist.
3. Try extracting one calculation with boundary tests.
4. Run key integration tests to uncover unprotected areas.
5. Note migration risks and dependencies needing coordination.

Outcomes can shift the range:

```text
Before investigation:
  11–31 person-days, consumers unknown.

After hypothetical investigation:
  14–21 person-days, three consumers confirmed,
  pricing tests can be isolated independently, no schema changes needed.
```

The post-investigation numbers remain an **example**, not real results from any repository. Narrowing a range is justified only when evidence resolves prior uncertainty.

### Choose Investigation Work by Value of Information

A good question is: "If we learn the answer, will the decision change?"

- If discovering an external consumer adds 10 days to the plan, investigating consumers is valuable.
- If learning whether a helper is 86 or 91 lines changes nothing about scope, that check has little value.
- If transaction risk could cause rollback failure, check transaction boundaries before splitting classes.

Do not spend weeks measuring just to get pretty numbers. A spike's goal is **reducing enough uncertainty for the upcoming decision**, not eliminating every unknown.

## 12. Update Ranges as Evidence Changes

An estimate is a conditional forecast, not a number to defend at all costs.

After each significant step, update:

| Milestone | New Evidence | Reasonable Adjustment |
| --- | --- | --- |
| Before investigation | Consumers unclear | Keep wide range and note assumptions |
| After listing consumers | Found two integration paths needing edits | Adjust integration line item |
| After writing boundary tests | Found legacy code handles one case wrong | Separate bug fix from refactor; update scope |
| After prototype | Policy separates without schema edits | Reduce migration uncertainty |
| After pilot rollout | Mapping error in one adapter | Update effort and rollback plan |

The range does not always have to **narrow**. If investigation uncovers complex previously unknown dependencies, the range may widen or shift upward. That signals a more honest forecast, not proof of poor estimation.

### Do Not Rewrite the Past to Make Plans Look Accurate

When reporting, keep version history of estimates with timestamps and assumptions. If the initial forecast was 11–31 and became 20–35 after investigation, do not overwrite the old record to 20–35 and claim "the estimate was accurate from the start."

What holds value is **why the range changed** and what the team learns from that variance.

## 13. Scheduling When Effort Has Uncertainty Ranges

Distinguish two quantities:

- **Effort:** person-days needed to execute a body of work.
- **Elapsed time:** calendar time from start to completion, potentially including review wait, dependencies, holidays, release windows, and parallelizability.

An 11–31 person-day refactor may not finish in 11–31 calendar days because:

- Product confirmation of business rules is pending.
- Migration depends on deployment windows.
- One person understanding legacy internals is a bottleneck.
- Integration tests or staging environments are unavailable.
- Steps must run sequentially to protect consistency.

Do not simply divide person-days by team size to get a delivery date. When forecasting schedules, map dependencies, real capacity, and step variability; if sufficient history exists, use calibrated completion-time distributions.

### How to Make Conditional Commitments

Plans can split into two milestones:

1. **Discovery milestone:** audit dependencies, existing tests, and verify migration, then update the range.
2. **Delivery milestone:** commit to a schedule only once scope, dependencies, and risk controls are clear enough.

If the organization requires a target date immediately, label it a **management target with accepted risk**, not a guaranteed result of technical estimation.

## 14. Uncertainty Ranges and Severe Incident Probability

Some debt cannot be prioritized solely by person-day cost. For example, confusing access control models can create data-leak risk when adding endpoints; a payment flow lacking idempotency can cause duplicate charges on retries.

In these cases, separate:

- **Consequence if failure occurs:** severity and who is affected.
- **Likelihood of failure:** evidence from incidents, upcoming changes, tests, architecture.
- **Detectability and recoverability:** logging, monitoring, rollback, blast-radius limits.
- **Risk-reduction effort:** small fix range, test improvements, architectural shifts, or operational controls.

Without data to estimate exact probability, use reasoned qualitative statements like "severe risk, probability unclear; needs specialist security review," rather than inventing "17.3% chance of incident."

**Never let a single debt score obscure rare but high-consequence risks.** Decisions involving security, money, and data may demand immediate action even when a person-day savings model cannot prove payback.

## 15. Comparing Options: Full Paydown, Partial Paydown, or Deferral

The choice is not strictly "full refactor" vs. "do nothing."

Suppose the goal is making pricing policy additions possible without editing checkout logic in many places. Possible options:

| Option | Expected Benefit | Risks/Costs to Estimate |
| --- | --- | --- |
| **Keep as-is, add tests** | Lowers short-term regression risk | Keeps coupling and multi-site edit work |
| **Extract pricing policy only** | Centralizes most frequent reason for change | Must maintain checkout contract; update some call sites |
| **Full checkout refactor** | Can reduce multiple forms of coupling | Broad scope, many dependencies, harder rollback |
| **Wait for new feature, improve touched area** | Avoids editing rarely used code | Risks doing it under deadline pressure |
| **Spike to narrow uncertainty** | Enables better-grounded decision | Costs time ahead of product changes |

A smaller option can achieve enough benefit with a far more predictable effort range. Still, partial splitting that creates two sources of truth for a pricing rule can worsen debt. Watch **transition states** and the plan to remove the old path.

Pick options by real value, risk, and timing of changes; do not treat big refactors as the only way to "pay off debt."

## 16. Use Decision Thresholds Instead of Pretending Certainty

A strong plan sets conditions that alter the choice:

```text
Decision: investigate first.

If after investigation:
- Only one module uses the rule and no migration is needed:
  prioritize extracting pricing policy.
- External consumers exist or schema changes are needed:
  phase the work, lock contract tests and rollout plan.
- No pricing changes remain in next quarter's roadmap:
  consider keeping tests and deferring broad refactoring.
- Severe money or permission risk is found:
  prioritize risk-reduction measures even if person-day ROI is unclear.
```

**Decision thresholds** make estimate ranges actionable: as information shifts, the team knows the next move. A "debt 8.7/10" score does not specify decisions like that on its own.

### Assign Risks and Owners

Every major assumption needs a confirming owner and an action:

- Who confirms the pricing change roadmap?
- Who owns contracts with external consumers?
- Who checks whether migration is required?
- Who prepares rollback?
- When does the team revisit the estimate range?

A table of numbers without assumption owners quickly goes stale.

## 17. Recording Technical Debt Items in the Backlog

A debt item can be described as follows:

```text
Title:
  Extract pricing policy from CheckoutManager.

Observed issue:
  Recent pricing PRs repeatedly edit logic in multiple places.
  Regression occurred at free-shipping threshold condition.

Consequences if deferred:
  Adding pricing features requires heavy verification and risks boundary bugs.

Proposed scope:
  Extract CartPricing; keep external API, schema, and save/send order intact.
  Add tests at thresholds, overflow, and persistence errors.

Preliminary estimate:
  11–31 person-days for full hypothetical scope, not a P90.
  Major uncertainties: consumers, integration tests, rollout.

Data/evidence:
  Attach related PRs/issues/traces, confirming owners, and survey date.

Alternatives:
  Tests only; extract policy per call site; defer until next edit.

Next step:
  1–2 day spike to confirm consumers and compatibility needs.

Decision triggers:
  Pick scope after spike; update range and schedule per dependencies.

Owner and review point:
  Engineering owner, product owner, agreed review milestone.
```

Do not treat numbers in this template as a real system's state. They illustrate **how to frame a discussion** so decision-makers see evidence and boundaries.

A good debt backlog does not just collect "code cleanup" chores. It explains **which debt creates real cost, when it might block plans, and what extra evidence is needed before acting**.

## 18. Common Mistakes When Estimating Debt

**"One score suffices to convert to person-days."** Cyclomatic complexity, line counts, or code smell counts do not directly measure refactoring cost.

**"Two decimal places mean a reliable forecast."** Number formatting does not replace data and measurement methods.

**"Estimating a range means committing to nothing."** You can commit to discovery steps, budgets, boundaries, and update conditions without promising an exact date when dependencies are unknown.

**"Low–high range equals P10–P90."** Scenario ranges hold no probabilistic meaning unless calibrated via models/data.

**"Taking the midpoint gives the best estimate."** The midpoint is not automatically the median, expected value, or most likely outcome.

**"Add ranges and treat the high bound as unbreakable."** The outer envelope relies on assumed bounds; unknown risks can still exceed it.

**"Adding a generic percentage buffer solves uncertainty."** Buffers help management, yet do not replace identifying dependencies and risk scenarios.

**"All feature implementation time is debt interest."** Only the **incremental** cost caused by technical condition belongs in this comparison.

**"Total effort divided by headcount equals deadline."** Schedules depend on sequencing, reviews, capacity, and wait times, not just person-day sums.

**"Wide ranges show team incompetence."** Wide ranges reflect missing information; decide whether to investigate or accept uncertainty.

**"Start refactoring right away to skip survey days."** When dependencies are unclear, a small spike prevents refactoring the wrong scope; keep spikes time-boxed too.

**"Once refactored, debt interest is definitely zero."** New architectures still require edits, tests, and operations; benefits must be observed post-deploy.

**"Stable debt costing nothing today never needs revisiting."** Roadmap shifts, security advisories, or dependencies can spike risk fast; review when context changes.

## 19. Scenario Exercises

### Scenario A: Complexity Score Turned into Person-Days

A dashboard reports `CheckoutManager` has cyclomatic complexity 28. A manager proposes "so we need 28 days to pay down the debt."

Explain why this conversion has no basis. Propose scope items, evidence, and effort ranges with units for the team to begin discussing.

### Scenario B: Two Overlapping Ranges

Debt paydown is estimated at **11–31 person-days**. Extra effort from carrying debt this quarter might be **4–24 person-days**.

Can we conclude for certain we should pay down debt right now? Identify at least three assumptions to verify, one valuable spike step, and one condition that flips the decision.

### Scenario C: Range Expands After Investigation

Before investigating, the team estimates integration at **3–7 person-days**. Afterward, they discover a partner system lacks contract tests, updating integration to **8–15 person-days**.

Build a before–after table with reasons for the shift. Why should an expanding range not be treated as estimator failure? How should the plan and rollback approach change?

### Scenario D: P90 Forecast Without Data

A member provides three numbers—"optimistic 10 days, normal 15 days, pessimistic 30 days"—and reports "P90 = 30 days."

Explain what P90 actually means and why it cannot be derived from three arbitrary scenario figures. If the team wants grounded probabilistic forecasts, what data must they gather and how should model quality be checked?

### Scenario E: Person-Days vs. Calendar Time

A task has an effort range of **12–20 person-days**. The team has four people and wants to promise delivery in 3–5 calendar days by dividing by four.

List dependencies that can stretch the schedule, sensible ways to parallelize work, and information needed before committing to a deadline.

### Scenario F: Security Risk Despite Rare Changes

An authorization library is rarely modified, so person-day debt interest is nearly zero. However, adding a new API could bypass a permission check, with severe consequences if triggered.

Explain why person-day ROI analysis falls short. Propose risk-reduction steps, effort range, and how to decide when incident probability cannot be credibly quantified.

### Scenario G: Partial Fix vs. Full Overhaul

The team is torn between adding tests for legacy code, extracting `CartPricing`, and rewriting all of checkout.

Create a comparison table across scope, expected benefits, transition risks, and effort ranges (you may assume figures, **explicitly marking them as assumptions**). State what information must be gathered to pick an option and what limits should stop refactoring.

For each scenario, structure your response along: **current evidence → scope → range and unit → assumptions/uncertainties → uncertainty-reduction step → conditional decision**.

## 20. Takeaways

**Estimating technical debt is not finding the prettiest single number; it is expressing what the team knows, what remains unknown, and what would change the decision.**

- Distinguish technical debt, bugs needing immediate fixes, paydown cost, and incremental effort from keeping debt.
- State **scope, units, data sources, and assumptions** before presenting an estimate range.
- Use low–high scenario ranges when probabilistic data is absent; never invent P50/P90 labels or confidence levels.
- Interval arithmetic must be valid, yet input data and uncertainty drivers decide forecast trustworthiness.
- Weigh fix cost, inaction cost, high-consequence risks, and real benefits of smaller options.
- Prefer spikes or small checks when new information can change the decision.
- Update estimates with evidence and keep forecast history; wider ranges after discovery are sometimes epistemically more accurate.
- Use decision thresholds, owners, and review milestones to turn estimates into actionable plans.

An estimate with **explicit uncertainty ranges and clear assumptions** helps engineers, managers, and product teams see risks together, time debt paydown wisely, and avoid turning missing information into a false-precision score.
