# Prioritizing by Risk, Change Frequency, and Improvement Value

A Java system can hold hundreds of points needing improvement: a long class, two places copying the same fee rule, a hard-to-test repository, an old data processor few understand, and a database connection occasionally not returned to the pool. The development team lacks time to fix everything at once. **Which technical debt item should be handled first?**

Picking "whichever snippet looks ugliest" can waste time. Picking "the file with the highest complexity" can also overlook code that is short yet frequently modified and error-prone. Conversely, an issue involving sensitive data leakage or data loss may require urgent action even if the related code is rarely edited.

In the **Technical Debt** chapter of `CODE_QUALITY_FUNDAMENTALS`, we learn how to **prioritize by risk, change frequency, and improvement value**. The module's goal is understanding the attributes that make source code **reliable, understandable, and easy to change**. Therefore, debt paydown should tie to impact on those attributes rather than merely optimizing scores or appearances.

After this lesson, you will be able to identify debt worth scheduling, assess risk and change cost, estimate improvement value conditionally, prioritize by evidence, and design a Java refactor with tests and clear completion criteria.

## 1. Distinguish Technical Debt from Bugs and Optional Improvements

**Technical debt** expresses decisions or gaps in design and implementation that make future development, operations, or system changes **costlier or riskier** than an alternative fitting current needs well enough.

Examples:

- The same free-shipping policy is written independently in three flows, so every threshold change requires editing three places.
- A service directly creates JDBC `Connection` objects and SMTP configurations, making simple logic tests require heavy infrastructure.
- An upload pipeline lacks resource limits and usage observability.
- A module has implicit contracts and lacks regression tests for behaviors edited often.

Technical debt **can be accepted intentionally**. For instance, a team picks a simple structure to validate product demand short-term, recording limits and review conditions. Debt can also appear unintentionally as architecture evolves, requirements change, or small edits accumulate over time.

However, distinguish:

| Issue Type | Nature | Response |
| --- | --- | --- |
| **Technical debt** | Current structure or choice makes future change, testing, or ops harder/costlier/riskier | Estimate impact, monitor, and pay down at a sensible time |
| **Confirmed functional bug** | Behavior currently violates requirements or contracts | Fix per impact and incident priority; never delay merely because labeled "debt" |
| **Security flaw, severe data-loss risk** | Threatens major harm or breaches acceptable thresholds | Apply risk/security response process and timely mitigations |
| **Cosmetic improvement** | Changing style, naming, or layout without clear impact on required quality | Consider within related refactor scope; do not default to high priority |
| **Essential technical cost** | Real complexity driven by product or platform requirements | Manage, test, and document; do not treat all complexity as debt |

A system can simultaneously hold **debt**, **bugs**, and **security risks**. Classifying them accurately avoids using debt scoreboards to delay fixing urgent problems.

### 1.1. What Is "Technical Debt Interest"?

**Debt interest** is the recurring cost or risk incurred while the debt remains. It can show up as:

- Extra reading time before editing a feature.
- Updating multiple copies of the same rule.
- Spending extra hours on regression testing because components are hard to isolate.
- Higher bug probability during edits or deployments.
- Recurring operational incidents, on-call load, and longer recovery times.
- Missed feature opportunities because the current foundation slows the team down.

Not every debt item carries fixed "interest" like a bank loan. **Cost depends on how often the code is touched, change size, risk level, and system context.** Rarely changed legacy code may cost little for a long while; that same snippet can turn into a bottleneck when the product prepares to expand.

## 2. Three Primary Prioritization Axes

For this lesson, evaluate debt along three questions:

1. **Risk:** If kept as-is, what harm could the system and users suffer, and how likely is it?
2. **Change frequency:** How often is that code or rule edited, extended, tested, and deployed?
3. **Improvement value:** If the debt is addressed, what gets better and how can it be verified?

Add one practical variable: **cost and risk of the remediation itself**. A high-benefit proposal requiring a major data migration, risking downtime, and lacking rollback plans needs different planning than a small, well-tested refactor.

| Axis | Investigation Question | Usable Evidence |
| --- | --- | --- |
| **Risk** | If unfixed, what bad outcomes can occur? | Incidents, regressions, missing access checks, corrupt data, severity, blast radius |
| **Change frequency** | How often is the code edited or depended on by new features? | Commit/PR history, product plans, edits to the same rule, merge conflicts |
| **Improvement value** | After fixing, what cost/risk drops or what capability unlocks? | Maintenance hours saved, faster/more stable tests, fewer incidents, new needs met |
| **Execution cost** | How much effort to fix, and what transition risks exist? | Edit scope estimate, migration, tests, release, monitoring, rollback |

**Do not use one axis to override all others.** For example, a rarely changed file can still hold unacceptable security risk; a heavily edited file that is already clear and well-tested may need no refactoring.

## 3. Prioritize by Risk: Look at Consequences and Exposure

Risk analysis usually separates two parts:

- **Impact:** If an incident occurs, how severe are the consequences?
- **Likelihood / exposure:** How often can the conditions triggering the failure occur?

Simple conceptual model:

\[
\text{Expected risk level} \approx
\text{Likelihood} \times \text{Impact}
\]

This is only a **reasoning framework**. With limited data, do not pretend to have exact probabilities. Using a 1–5 scale for likelihood and impact produces products helpful only for **grouping items for discussion**, not statistical probabilities or real monetary loss.

### 3.1. Why Does "Rarely Changed" Not Mean "Low Risk"?

An authorization class rarely edited yet containing a bypass path can expose data when exploited. Conversely, a frequently edited status-label renderer might only cause minor UI glitches.

Therefore, assess **baseline risk** independently of change frequency:

| Situation | Potential Impact | Decision Point |
| --- | --- | --- |
| Missing access check on private documents | Very high | Handle per security policy; do not wait for a pretty ROI score |
| Unprotected concurrent inventory updates | High if leading to overselling | Measure errors; verify transaction/locking at inventory owner |
| Email template with two similar conditional strings | Usually lower | Review when editing templates or if actual bugs arise |
| Old, rarely used, unsupported library | Depends on flaws, ops, and upgrade plan | Assess exposure, dependency, and support deadline |
| Duplicated fee policy across quote and checkout | Can be high due to wrong money and UX | Prioritize by rule change frequency and past mismatches |

Values here are **illustrative**, not evaluations of a real system. Even an email copy bug can turn severe if it causes legal non-compliance; place every case in its concrete product and policy context.

### 3.2. Use Evidence Instead of Feelings

To evaluate risk, look for:

- Past incidents, recovery time, and impact scope.
- Consecutive bug fixes in the same component.
- Critical branches lacking tests, especially errors, access control, and concurrency.
- Blast radius of failures across modules/services.
- End-of-support dependencies or single points of failure.
- Irreversibility: data loss, wrong financial transactions, inability to roll back.

**Zero logged incidents does not mean zero risk.** A rare bug or unexploited vulnerability may not have left an incident yet. When potential impact is high and estimate confidence is low, perform risk verification/mitigation first rather than assigning a low score.

### 3.3. Cases That Must Not Queue Like Ordinary Debt

If there are signs of **data exposure, financial loss, data corruption, mandatory requirement breaches, or active incidents**, invoke the organization's incident response and risk governance processes. You may need to isolate functionality, apply temporary controls, notify stakeholders, or remediate immediately.

A "benefit / person-hours" ratio must never rank severe issues behind variable renaming or low-risk code cleanup. **Unacceptable risk thresholds must be handled before routine optimization.**

## 4. Change Frequency: Which Parts of the System Pay Interest Repeatedly?

Frequently modified code can be where **debt interest compounds quickly**. When every policy change requires editing multiple files, running a slow test suite, and fixing regressions, that cost repeats across cycles.

### 4.1. What Is a "Hotspot"?

In source code analysis, a **hotspot** usually denotes a code area that **changes frequently and exhibits complexity/risk signals**. A high-complexity file untouched for ages may create little maintenance cost right now; a file that is both complex and constantly modified can be a clear improvement priority.

```mermaid
quadrantChart
    title "Illustration: Complexity and Change Frequency"
    x-axis "Rarely changed" --> "Frequently changed"
    y-axis "Simple" --> "Complex"
    quadrant-1 "Hotspot to investigate"
    quadrant-2 "Monitor risk separately"
    quadrant-3 "Usually lower priority"
    quadrant-4 "May be normal maintenance cost"
    "A: pricing/checkout": [0.85, 0.82]
    "B: old parser": [0.18, 0.89]
    "C: UI labels": [0.82, 0.15]
    "D: small converter": [0.22, 0.25]
```

Coordinates and names A/B/C/D are **purely hypothetical** to explain how to read the chart, not based on project measurements. The chart does not represent security or data-loss impact; never use it alone to ignore severe risk spots.

### 4.2. Is Counting Commits Enough?

**No.** Several reasons:

- Auto-formatted files can have many commits with minimal business change.
- A stable, well-designed module still grows frequently due to strong product demand.
- File commit count does not show how many teams must coordinate or the impact of each change.
- A hotspot can live in a **rule** scattered across files rather than inside a single file.
- Low change history can happen because the team **avoids dangerous code**, not because it is safe.
- Upcoming goals may diverge completely from history.

Combine **edit history**, **cost per edit**, **related bugs**, and **upcoming change plans**.

### 4.3. Expected Frequency Matters More Than History When Product Direction Shifts

Suppose a fee module changed only twice last year, yet over the next three months the company plans to expand into multiple regions and shipping policies. Debt in that module may need addressing **before** the wave of changes begins, rather than waiting for historical churn reports to spike.

Ask:

1. Which upcoming features will use or modify this component?
2. Which business conditions are going to fluctuate?
3. Are migrations, JDK upgrades, partner API swaps, or new region launches coming?
4. If unimproved beforehand, how much will plans slow down?
5. If improved too early, do we risk designing around unconfirmed requirements?

Prioritization must reflect **evidenced future work**, not just past dashboards.

## 5. Improvement Value: Describe Outputs as Observable Outcomes

A debt treatment proposal should state clearly **what will change after execution**. "Make code cleaner" is too vague to compare against other work.

More concrete goal examples:

- **Fewer policy edit sites:** Instead of adjusting the free threshold in three services, keep one policy with a clear contract.
- **Better testability:** Verify pricing calculations without connecting to a database or SMTP.
- **Shorter maintenance time:** A common edit drops from hours of hunting across places to one tested location.
- **Lower operational risk:** Connections return to the pool on both success and failure paths, with metrics tracking leased connections.
- **Feature unlock:** API design lets a new shipping channel plug in without editing the entire ordering flow.
- **Higher resilience:** Appropriate retry/idempotency handling prevents duplicate processing on network timeouts.

**Value does not have to be measured in money.** It can be lower data-loss risk, faster incident recovery, higher delivery speed, or reduced single-person dependency. Yet if you cannot explain how to tell the improvement succeeded, the proposal lacks completion criteria.

### 5.1. Estimating Debt Interest from Repeated Changes

For debt increasing time per change, an **illustrative** calculation:

\[
\text{Expected wasted hours per year}
\approx
\text{Changes/year}
\times
\text{Extra hours/change}
\]

And:

\[
\text{Payback period (months)}
\approx
12 \times
\frac{\text{Hours to implement improvement}}
{\text{Expected hours saved per year}}
\]

This formula carries **strong assumptions**: change frequency and saved hours stay fairly steady; the refactor actually delivers the benefit; maintenance of the new design, interest rates, deployment risk, bug-reduction value, and opportunity value are omitted.

Thus, payback period is only **one input** into the decision, not a ranking formula for every debt item.

### 5.2. Example with Hypothetical Numbers

Suppose a team records:

- Shipping fee rules change roughly **12 times/year**.
- Due to copied logic, each edit takes an average of **1.5 extra hours** to find locations, edit, and verify.
- Consolidating into one policy and adding tests is estimated at **9 hours**.

Maintenance-time interest:

\[
12 \times 1.5 = 18\text{ hours/year}
\]

Expected payback period:

\[
12 \times \frac{9}{18} = 6\text{ months}
\]

In other words, **if these assumptions hold**, after roughly 6 months cumulative saved hours may offset the 9-hour refactor. In addition, there is the benefit of lowering the risk of quoting and checkout applying two different policies, which is **not counted** in this calculation.

For an old parser modified only **2 times/year**, costing **2 extra hours** each time, yet needing **40 hours** to refactor, looking purely at maintenance cost:

\[
2 \times 2 = 4\text{ hours/year}
\]

\[
12 \times \frac{40}{4} = 120\text{ months}
\]

About **10 years**, under the same simple assumptions. That suggests not refactoring the parser solely because it is long and hard to read—**unless** other factors apply such as security bugs, corrupted data, upcoming protocol changes, or lack of operational support. Do not treat "10 years" as a certain forecast.

### 5.3. Do Not Double-Count Benefits

If a single incident costs 2 hours of engineering fix time and 3 hours of customer support, list each component clearly rather than arbitrarily summing overlapping figures. **Faster fixes**, **fewer incidents**, **shorter recovery time**, and **lower churn risk** may relate without being independent.

A good estimate states **assumptions, scope, confidence, and exclusions**, instead of presenting numbers to several decimal places when inputs are guesses.

## 6. Prioritization Is Not Just "Highest Score Wins"

A practical way to structure decisions is **filtering mandatory risks first**, then comparing benefit/cost of remaining proposals.

```mermaid
flowchart TD
    A["Identify debt item / quality signal"] --> B{"Incident or risk above acceptable threshold?"}
    B -->|"Yes"| C["Respond and mitigate via appropriate process"]
    B -->|"No"| D["Gather risk, churn, value, cost, and confidence"]
    D --> E{"Upcoming related change or blocker?"}
    E -->|"Yes"| F["Consider addressing before/during change"]
    E -->|"No"| G["Compare opportunity cost and order backlog"]
    F --> H["Choose smallest verifiable edit scope"]
    G --> H
    C --> H
    H --> I["Implement, test, observe, update decision"]
```

This is a **decision model**, not a replacement for organizational risk assessment or prioritization processes. An urgent item may need immediate isolation **before** any long-term refactoring plan is known.

### 6.1. Illustrative Comparison Table

| Debt Item | Risk of Keeping | Expected Change | Improvement Value | Cost / Trade-Off | Priority Direction |
| --- | --- | --- | --- | --- | --- |
| **A. Duplicated fee rule in quote and checkout** | Amount mismatch | High: policy changes often | Fewer edit sites, more tests, prevents drift | Small–medium; must check caller flows | **Address early**, especially before fee updates |
| **B. Long old parser, rarely edited** | No confirmed high bugs/risks | Low in current plan | Potential readability gain | Large; risk of breaking old formats | **Monitor**, investigate risk first |
| **C. Auth path missing resource check** | Unauthorized data exposure | Possibly low | Cuts severe security risk | Scope-dependent; needs thorough verification | **Handle by security severity**, do not wait for ROI |
| **D. Flaky checkout integration tests** | Noisy CI, slow releases, hard to spot real bugs | High: runs every PR | Trusted feedback, fewer reruns/investigations | Medium; may need fixture isolation | **Prioritize if hurting delivery cadence** |
| **E. Utility library with inconsistent naming** | Low in current scope | Low | Small consistency gain | Small, yet many call sites | **Bundle with related edits** |

Ratings in the table are **example evaluations**, not findings from any repository's data. The table highlights differences among **development hotspots**, **severe risks**, and **small opportunistic improvements**.

### 6.2. Scores Aid Discussion, Not Absolute Truth

Some teams assign qualitative scales per criterion, e.g., 1–5, then sum a score for rough triage. This can help on a large backlog if everyone **agrees on what each level means**.

Still, stay cautious:

- "Risk = 4" does not mean 40% probability or 4 monetary units of loss.
- Adding "risk + churn + value" can **count the same impact multiple times**.
- Dividing a subjective total score by person-hours creates decimal numbers that look scientific without necessarily reflecting true value.
- A low-effort, tiny-benefit proposal should not always beat critical systemic issues.
- Items breaching security or compliance thresholds need a **separate handling track**, not waiting on score summation.

Use scores as a **tool for structured conversation**, then record decisions and rationale. When two items score closely, data confidence, deployment dependencies, and roadmap context may matter more than a one-point difference.

## 7. Java 17 Example: Addressing High-Churn Debt

Suppose quoting and checkout apply the same policy:

- VIP customers get free shipping.
- Standard customers with merchandise subtotal from **300,000 VND** get free shipping.
- Standard customers below the threshold pay **30,000 VND**.
- Subtotal is non-negative; addition must detect overflow.

This is a rule with **one business owner** in this illustrative scenario. If written independently in two places, every policy edit must modify and test both.

### 7.1. Before Improvement: Two Copies of One Decision

```java
// Illustrative version BEFORE refactoring.
final class QuoteCalculator {
    long totalVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        long fee = (vip || subtotalVnd >= 300_000L)
                ? 0L : 30_000L;

        return Math.addExact(subtotalVnd, fee);
    }
}

final class CheckoutCalculator {
    long totalVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        long fee = 30_000L;
        if (subtotalVnd >= 300_000L) {
            fee = 0L;
        }
        if (vip) {
            fee = 0L;
        }

        return Math.addExact(subtotalVnd, fee);
    }
}
```

Both classes use different phrasing yet share the same **policy knowledge**. Suppose the team raises the threshold to **350,000 VND**. Updating only `QuoteCalculator` causes users to see one quoted fee and pay another at confirmation. This debt clearly ties to **change frequency** and **monetary mismatch risk**, not merely cosmetic duplicate code.

### 7.2. After Improvement: Rule with Clear Ownership

```java
import java.util.Objects;

record ShippingFeePolicy(
        long freeThresholdVnd,
        long standardFeeVnd) {

    ShippingFeePolicy {
        if (freeThresholdVnd < 0 || standardFeeVnd < 0) {
            throw new IllegalArgumentException(
                    "Threshold and fee must be nonnegative");
        }
    }

    long feeFor(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return (vip || subtotalVnd >= freeThresholdVnd)
                ? 0L : standardFeeVnd;
    }
}

final class QuoteCalculator {
    private final ShippingFeePolicy policy;

    QuoteCalculator(ShippingFeePolicy policy) {
        this.policy = Objects.requireNonNull(policy);
    }

    long totalVnd(long subtotalVnd, boolean vip) {
        return Math.addExact(
                subtotalVnd, policy.feeFor(subtotalVnd, vip));
    }
}

final class CheckoutCalculator {
    private final ShippingFeePolicy policy;

    CheckoutCalculator(ShippingFeePolicy policy) {
        this.policy = Objects.requireNonNull(policy);
    }

    long totalVnd(long subtotalVnd, boolean vip) {
        return Math.addExact(
                subtotalVnd, policy.feeFor(subtotalVnd, vip));
    }
}
```

The **before** and **after** snippets are two standalone alternatives for comparison; do not place identically named classes in the same package when compiling. `record` requires Java 16+, hence the choice of Java 17.

In the improved version:

- `ShippingFeePolicy` owns the **free threshold** and **standard fee**.
- Both calculators only know the `feeFor` contract, holding no condition copies.
- A policy configuration can be instantiated at application wiring and passed to both flows.
- If different markets/effective dates need distinct policy versions, **explicitly specify which policy applies** rather than silently mutating a single global object.

The code uses `long` for integer VND amounts to keep focus on the technical debt lesson. For multi-currency, taxes, discounts, or rounding, a fuller money model and arithmetic contract are needed.

**Important limitation:** Refactoring does not automatically prove `vip` comes from an authenticated identity, cart prices are authoritative, or real checkout uses the right policy instance. Verify those boundaries with appropriate tests.

### 7.3. Regression Tests Before and After the Change

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy =
            new ShippingFeePolicy(300_000L, 30_000L);

    @Test
    void standardCustomerPaysBelowThreshold() {
        assertEquals(30_000L, policy.feeFor(299_999L, false));
    }

    @Test
    void standardCustomerGetsFreeShippingAtThreshold() {
        assertEquals(0L, policy.feeFor(300_000L, false));
    }

    @Test
    void vipGetsFreeShippingBelowThreshold() {
        assertEquals(0L, policy.feeFor(50_000L, true));
    }

    @Test
    void rejectsInvalidSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.feeFor(-1L, false));
    }

    @Test
    void bothConsumersUseSamePolicy() {
        QuoteCalculator quote = new QuoteCalculator(policy);
        CheckoutCalculator checkout = new CheckoutCalculator(policy);

        assertEquals(329_999L, quote.totalVnd(299_999L, false));
        assertEquals(329_999L, checkout.totalVnd(299_999L, false));
        assertEquals(300_000L, quote.totalVnd(300_000L, false));
        assertEquals(300_000L, checkout.totalVnd(300_000L, false));
        assertEquals(50_000L, quote.totalVnd(50_000L, true));
        assertEquals(50_000L, checkout.totalVnd(50_000L, true));
    }

    @Test
    void newPolicyCanBeConfiguredWithoutCopyingBranches() {
        ShippingFeePolicy updated =
                new ShippingFeePolicy(350_000L, 30_000L);

        assertEquals(30_000L, updated.feeFor(300_000L, false));
        assertEquals(0L, updated.feeFor(350_000L, false));
    }
}
```

These JUnit 5 tests provide evidence for:

- Policy boundary conditions.
- VIP rules and invalid inputs.
- Both consumers using one policy.
- Ability to change the threshold without editing logic in each calculator.

**They do not yet prove** real application DI/wiring, database data, or HTTP contracts. If the debt reduction goal is "all quoting and checkout flows must always agree," **integration/contract tests** are needed to confirm both live flows apply the published policy version.

### 7.4. Why Prioritize This Refactor?

Not because Java line count shrank dramatically. In fact, total lines after adding `ShippingFeePolicy`, constructors, and tests might **increase**. The value lies in:

1. **Fewer decision sources:** Threshold and fee are defined in one policy for flows sharing that policy.
2. **Lower divergence risk:** Threshold changes are less likely to miss a consumer.
3. **Better verifiability:** Direct tests for the policy and consumer tests.
4. **Lower recurring change cost:** When policies update often, benefits compound across edits.

This is a textbook example of why you must inspect **change frequency and improvement value**, not merely metrics like lines of code or single-method complexity.

## 8. Remediation Cost Must Also Be Assessed as a Risk

An improvement plan can make the system better long-term yet still **cause bugs during execution**. That matters especially when refactoring touches historical data, financial transactions, or APIs with independent consumers.

Common risks to examine:

| Risk During Treatment | Example | Mitigation |
| --- | --- | --- |
| **Unintended behavior change** | Changing `>=` to `>` while merging conditions | Boundary value tests and before/after output comparisons |
| **Wrong dependency wiring** | Quoting uses new policy while checkout stays on old | Integration/contract tests; check config and versions |
| **Data migration** | Changing state representation in database | Inspect legacy data, verifiable migrations, phased rollout |
| **Increased coupling** | Two independently released services forced to upgrade a shared library together | Versioned contracts, backward compatibility, rollout plan |
| **Performance regression** | Adding extra calls or unnecessary allocations | Benchmark/profile with representative workload |
| **Operational disruption** | Swapping connection pool adapter during peak hours | Controlled rollout, monitoring, and rollback |
| **Missing exception tests** | Rare error branch shifts after refactor | Error, timeout, and concurrent update tests where relevant |

Hence, the **smallest option delivering essential value** often deserves first consideration. Instead of rewriting all of checkout, the team can start by extracting the fee policy, preserving output contracts, and adding tests. If larger architectural changes are needed, split them into verifiable steps.

### 8.1. "Opportunistic Cleanup While Touching Code" and Its Limits

A pragmatic principle is improving code **already being edited for a real requirement**, if scope stays safe enough. For example, when adding a new fee tier, first extract the duplicated fee rule into a policy, then implement the requirement.

Never turn an urgent bug fix into an untested whole-module refactor with no rollback plan. **Opportunity does not equal automatic scope creep.** Weigh risk level, release timing, and needs of product/operations owners.

## 9. Use a "Debt Register" to Turn Gut Feelings into Trackable Decisions

A **technical debt register** should give enough context for others to understand the debt, its impact, and why it is prioritized without interviewing the whole team.

Compact template:

| Field | What to Record |
| --- | --- |
| **ID / area** | Debt ID, affected module/business flow |
| **Context and symptoms** | What is currently hard, e.g., fee policy has three copies |
| **Evidence** | Regressions, change history, slow tests, handling time, scoped metrics |
| **Risk if unfixed** | Worst-case scenario, impact, exposure, unknowns |
| **Change frequency** | History and upcoming plans; confidence of estimate |
| **Expected value** | Measurable post-fix outcome: fewer edit sites, fewer bugs, faster tests |
| **Treatment option** | Smallest scope, affected contracts, testing approach |
| **Effort and execution risk** | Estimates, migration, rollout/rollback, dependencies |
| **Owner and review point** | Decision team, trigger conditions, deadline if any |
| **Decision** | Do now / with feature / monitor / conditional accept; rationale |

### 9.1. Illustrative Record

```text
ID: TD-SHIPPING-01
Area: Quote + Checkout
Issue: Shipping fee threshold and rate are implemented in two places.
Risk: Quote differs from checkout if an update misses one place.
Evidence: Two separate conditional blocks; frequent fee changes expected.
Frequency: Assumed 12 times/year; verify against history and roadmap.
Value: One authoritative policy; boundary and consumer tests.
Estimate: 9 hours to extract policy, update callers, add tests.
Fix risk: Compatibility mismatch, wiring across flows.
Decision: Prioritize ahead of the next policy change cycle.
Completion criteria: Flows verified using right policy;
                     no old condition copies left within agreed scope.
Owner: App/business team owning shipping policy.
```

This is a **hypothetical template**, not measured data from the current project. Keep the debt register updated when assumptions fail, roadmaps shift, or risks disappear.

### 9.2. Record Why Debt Is Temporarily Accepted

A "leave for now" decision can be sound when:

- The feature rarely changes and failure impact is acceptable.
- Current refactoring carries higher risk than near-term benefit.
- The system has a grounded retirement or replacement plan.
- Evidence is insufficient to pick an option; a measurement/investigation step is needed first.

Still, **accepting debt** should pair with **review triggers**, such as "when updating protocol," "if an incident occurs," or "before market expansion." Otherwise, "later" can become a permanent state whose rationale everyone forgets.

## 10. Metrics to Verify Post-Improvement Value

Never declare "debt paid" simply because a PR merged. Check the **promised goal** and see whether risk/cost actually dropped.

| Goal | Before/After Metric or Evidence | Caution Needed |
| --- | --- | --- |
| Fewer places editing same rule | Count of independently maintained policy sources | Multiple runtime copies can still be valid if built from an authoritative source |
| Fewer bugs on policy changes | Related regressions after similar updates | Needs enough time and sample size; fewer bugs may just mean fewer edits |
| Faster edit time | Time from start to completion for similar edits | Requirement complexity and author familiarity vary |
| Better testability | Setup time, infra dependency, test stability | More tests do not automatically mean better tests |
| Fewer operational incidents | Incidents/timeouts, recovery time, active/idle connections | Compare under reasonable load conditions |
| Lower risk exposure | Protected access paths, security tests, review outcomes | Never substitute subjective scores for real verification |
| Faster delivery speed | Lead time, PR reopen counts, blocked items | Affected by many factors beyond one debt item |

### 10.1. Measure Before, Measure After, Without Overclaiming

Suppose a team cuts test writing time from 20 minutes to 5 minutes for a specific flow. That is a good result **if measured under identical conditions** and tests still enforce needed contracts.

However, replacing real integration tests with all mocks might make tests faster while losing database evidence. **Prettier numbers do not mean higher quality** if verification goals changed.

Record:

1. Baseline and measurement conditions.
2. Code versions before/after.
3. Changes in environment, load, or tests.
4. Confidence level and result limits.
5. Next step: done, monitor further, or remaining dependent debt.

## 11. Allocating Capacity for Technical Debt in Development Plans

Teams can handle debt on several cadences:

- **Alongside features:** When modifying fee policy, clean up duplication making that exact change unsafe.
- **Continuous small improvements:** Frequent, low-risk, narrow-scope, tested refactors.
- **Dedicated investment cycles:** When debt spans migrations, platform upgrades, test architecture, or multiple modules, establish explicit plans and owners.
- **Urgent risk fixes:** Separate from normal improvement backlogs to address under safety and ops criteria.
- **Investigate before deciding:** Gather profiling, real bugs, edit counts, permission checks, or small experiments to cut uncertainty.

No fixed rule like "every sprint spends X% on debt" fits every team. Capacity allocation depends on system state, product obligations, risks, and roadmap.

### 11.1. Dependencies Between Debt Items

One debt item can be a **prerequisite for solving another**. For instance, before swapping the entire database adapter, the team needs reliable integration tests. Even though "writing tests" delivers no immediate user feature, it **unlocks safe changeability**.

A plausible sequence:

```mermaid
flowchart LR
    A["Clarify contracts and invariants"] --> B["Add critical tests"]
    B --> C["Separate rule ownership"]
    C --> D["Swap adapter / migrate incrementally"]
    D --> E["Monitor and verify in operations"]
```

The diagram illustrates only one reasonable dependency chain. For an active security incident, the team may need **immediate mitigation** before finishing the full test suite.

## 12. Four Real-World Prioritization Scenarios

### Scenario A: Frequently Changing Fee Policy Implemented in Multiple Places

**Evidence:** Fee thresholds appear in quoting, checkout, and a reporting job; product plans include new shipping campaigns.

**Assessment:** Edit frequency is likely high; monetary mismatch risk and customer impact are substantial. Reducing decision sources makes future edits easier to verify.

**Direction:** Confirm it is truly one shared policy; place in clear owner; test at boundaries and consumers. Do not merge if one flow must apply historical policy versions.

### Scenario B: Long, Hard-to-Read CSV Import Module Rarely Modified

**Evidence:** Many branches and legacy code; zero confirmed incidents; modified once in recent years; few near-term changes planned.

**Assessment:** Full refactoring costs heavy effort and risks breaking legacy formats. Still, check untrusted input handling, resource bounds, and known bugs before accepting to monitor.

**Direction:** Investigate risks, add critical format/input tests opportunistically, record review triggers. Not necessarily worth rewriting all of it solely for high complexity metrics.

### Scenario C: A Payment Path Capable of Creating Duplicate Transactions

**Evidence:** Observed or clearly possible that retrying after a timeout re-executes side effects without idempotency control.

**Assessment:** Impact can be severe for money and correctness. This is not merely "unattractive code." Waiting on maintenance-hour payback math may be inappropriate.

**Direction:** Assess and mitigate risk urgently; verify transaction states, retry policy, and idempotency; add integration tests at real boundaries. Split major refactoring into controlled phases if needed.

### Scenario D: Regression Test Suite Frequently Fails Randomly

**Evidence:** CI pipeline requires repeated reruns; failures do not correspond to product bugs; PR wait times grow.

**Assessment:** Improvement value may lie in **real-bug detection ability and feedback time**, not just edited test line counts.

**Direction:** Find root causes like shared fixtures, nondeterministic time, stale data, or network dependencies; fix the exact flakiness source. Do not just raise timeouts or retry infinitely and declare debt gone.

## 13. Common Prioritization Mistakes

### 13.1. "The File with the Most Code Smells Must Be Fixed First"

Code smells are investigation signals. A large or high-complexity file may rarely change and pose no near-term risk; a tiny file holding a key authorization check carries far higher risk.

### 13.2. "The Easiest Fix Always Gives the Best ROI"

A 30-minute change with negligible benefit should not cut ahead of debt causing repeated incidents. Low cost lowers execution risk, yet **cannot substitute for impact and value**.

### 13.3. "No Incidents Means No Debt"

Triggers may simply not have occurred yet, or monitoring may lack visibility to catch errors. When potential impact is high, assess exposure even with zero logged incidents.

### 13.4. "Higher Commit Frequency Means Larger Debt"

High commit counts can reflect a well-designed area receiving many new features. Pair churn with bugs, fix times, complexity, and future change expectations.

### 13.5. "Hour-Savings Benefits Are Calculated Precisely"

Hours-per-change estimates carry large uncertainty. Presenting ranges and conditions keeps decision-makers from false expectations. Never assign an exact dollar risk figure without supporting data.

### 13.6. "Refactor Merged Means Delete Debt from the Register"

Without running tests, verifying real adapters, or observing post-release, evidence is still insufficient to conclude benefits materialized. Closure must follow agreed **acceptance criteria**.

### 13.7. "To Clear Debt, We Must Rewrite the Whole System"

Big rewrites can introduce functional, data, and deployment risks larger than the debt itself. Many debts shrink incrementally via contract extraction, tests, adapters, or phased replacement.

### 13.8. "Merging Everything That Looks Similar Reduces Debt"

Two independent rules can look syntactically identical by coincidence. Wrongly merging them creates coupling and new costs. Base consolidation on **same reason to change and same owner**, not duplicated line counts.

### 13.9. "One Score Suffices to Decide"

Risk, frequency, and benefit scores aid grouping, yet fail to capture unacceptable severity, deployment constraints, confidence, or strategic goals.

### 13.10. "Old Debt Must Always Be Paid Down"

If a component is retiring soon, risk is controlled, and no edits are needed, paying off all debt may be wasteful. A sound decision can be **maintaining mitigations and monitoring until replacement**, with clear rationale and review dates.

## 14. Checklist for Reviews and Prioritization Meetings

When proposing a technical debt item, answer:

1. **What is the specific issue?** Name the affected code, boundary, or process; avoid merely "bad code."
2. **Is this debt, a bug, or an urgent risk?** Does it need escalation to incident response?
3. **What happens if kept as-is?** Data loss, wrong money, slow edits, noisy CI, or rising ops cost?
4. **What evidence exists?** Incidents, tests, code reviews, edit history, metrics, upcoming requirements?
5. **What is expected change frequency?** Are product plans or migrations approaching?
6. **What is the measurable improvement goal?** Fewer edit sites, shorter lead time, fewer bugs, or unlocked capability?
7. **Is debt interest calculated with transparent assumptions?** Are numbers measured, estimated, or assumed?
8. **What are remediation cost and opportunity cost?** Effort, test time, migration, ops, and deferred features?
9. **What is the smallest useful option?** Can core risk be addressed without a full rewrite?
10. **Who owns the decision and contract?** Is a team accountable for updating the policy or module?
11. **How to prove old behavior is not broken?** Boundary tests, error tests, contracts, integration tests, rollout plan?
12. **When to review?** Is there a clear trigger if monitoring or accepting the debt?
13. **Are there dependencies on other debt items?** Must tests or observability come before big refactors?
14. **After completion, what evidence confirms value?** Equivalent measurement conditions, maintainer feedback, and ops metrics?

A strong proposal can be stated concisely:

> "The fee policy is currently implemented independently in quoting and checkout. In upcoming plans, thresholds will change often. Extracting into one policy and adding boundary tests lowers amount-mismatch risk; edit scope is small and verifiable via unit and integration tests."

This proposal states **risk, frequency, value, and verification**, rather than merely asking to "refactor for cleanliness."

## 15. Self-Check Questions

**Question 1.** A Java file has very high cyclomatic complexity yet has not been edited in three years. Should it be prioritized solely for this number?

*Hint:* Insufficient grounds. Assess risk exposure, upcoming change plans, known bugs, refactoring cost, and replacement likelihood. Complexity is an investigation signal, not an automatic rank.

**Question 2.** Two flows share shipping fees and the policy will soon change repeatedly. What do the three prioritization axes highlight?

*Hint:* Risk of monetary and behavioral mismatch; high change frequency; value of an authoritative policy and regression tests. Refactoring and wiring costs must also be weighed.

**Question 3.** Why might a severe data-exposure risk be handled ahead of a debt item with a 3-month payback period?

*Hint:* Risks breaching acceptable thresholds and user-protection duties should not be ranked like work saving a few maintenance hours. Apply appropriate remediation/response procedures.

**Question 4.** A refactor takes 9 hours, saves an estimated 1.5 hours per change, and faces 12 changes per year. What is the estimated payback period?

*Hint:* `12 × 9 / (12 × 1.5) = 6 months`, assuming frequency and savings hold, excluding other risks/benefits.

**Question 5.** A module rarely changed, yet next quarter it must support five new partners. Should commit history alone drive the decision?

*Hint:* No. Upcoming plans can spike change frequency; evaluate extensibility, contracts, and risk of expected changes.

**Question 6.** Duplicated code dropped after refactoring, yet a new helper takes eight boolean flags. Can we conclude debt decreased?

*Hint:* Not yet. You may have traded one smell for harder-to-control coupling and branch combinations. Measure readability, testability, rule source counts, and real change cost.

**Question 7.** After creating `ShippingFeePolicy`, all unit tests are green. Is that enough to know quote and checkout endpoints use the same policy in production?

*Hint:* No. Verify wiring, version configuration, and end-to-end behavior at real boundaries; suitable integration/contract tests supply additional evidence.

**Question 8.** A flaky test forces CI reruns repeatedly. How should improvement value be framed?

*Hint:* Reduced PR wait time and investigation effort, higher trust in failure signals. Fix the flakiness root cause and re-measure under comparable conditions.

**Question 9.** When is deciding "not to pay down debt yet" reasonable?

*Hint:* When risk is justifiably accepted, edits are rare, current refactoring costs exceed near-term benefit, or the component is retiring soon. Decisions need an owner and review trigger.

**Question 10.** Two services hold copies of a rule because they deploy independently. Must they be forced to share one Java library?

*Hint:* Not necessarily. Weigh versioning, release cadence, contracts, consistency, and ownership. A shared library is one option, not the only answer.

**Question 11.** A technical debt report says only "OrderService class is too long, needs splitting." What is missing to justify priority?

*Hint:* Missing concrete consequences, bug/cost evidence, change frequency, expected value, solution scope, fix cost/risk, and verification criteria.

**Question 12.** After refactoring, test runtime dropped 70% because real databases were replaced with mocks across every test. Can we assert quality rose proportionally?

*Hint:* No. Faster tests may sacrifice integration evidence. Keep appropriate verification layers for each risk and assess the overall test strategy's effectiveness.

## Takeaways

**Prioritizing technical debt is a risk and investment decision, not a code-cleaning contest.** Examine what harm the issue can cause, how often the code area will change, what concrete benefit improvement brings, and what cost/risk the fix itself carries.

**Severe risks need a dedicated track;** ordinary debt can be compared by expected debt interest, change frequency, and unlocked value. Use metrics and calculations as supporting evidence, record assumptions and confidence levels, and never treat scores as absolute truth.

A debt item is handled well when **rules have clearer ownership, behavior stays verified, change cost or real risk drops**, and outcomes are monitored afterward. Prioritizing this way helps Java codebases stay **reliable, understandable, and safe to change** across many development cycles.
