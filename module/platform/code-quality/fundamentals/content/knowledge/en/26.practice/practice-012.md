# Planning Remediation for a Specific Technical Debt Item

A team knows its order module has "a lot of technical debt," yet during sprint planning nobody knows where to start. One engineer wants to rewrite the entire service, another wants to raise coverage, and the product manager needs a new pricing change shipped next week. Without pinpointing which debt item causes real cost and which plan reduces risk, the effort quickly turns into a sweeping rewrite that is hard to measure and hard to revert.

**Planning remediation for a specific technical debt item** starts by selecting a well-scoped issue, documenting evidence and impact, comparing options, and splitting the work into small steps with clear completion criteria. A solid plan never just says "refactor this class"; it explains **why action is needed, which part is targeted, in what sequence, what behavior stays unchanged, how outcomes are measured, and what triggers pausing or changing course**.

This lesson belongs to the **Practice** chapter of **CODE_QUALITY_FUNDAMENTALS**. Aligned with the module goal—understanding the attributes that make source code **reliable, understandable, and changeable**—it shows how to build a practical remediation plan from identification through post-completion follow-up.

## 1. What Is Technical Debt in a Concrete Decision?

**Technical debt** is the future cost incurred from a technical choice that makes developing, operating, or changing a system more expensive. Debt may be taken on deliberately to ship faster, or accumulate gradually as requirements and the system evolve.

Examples:
- Pricing rules live inside a large orchestration method, forcing every policy tweak to touch the entire checkout flow.
- A module uses an end-of-life library, raising security risk and upgrade friction.
- Tests depend on a shared database, running slowly and failing to reproduce reliably.
- An event schema lacks explicit versioning, causing producer edits to break consumers.
- Configuration is duplicated across multiple places, producing inconsistent runtime environments.
- A service holds shared mutable state, making concurrency bugs hard to diagnose.

Technical debt is not synonymous with:
- Every piece of old code.
- Every long class.
- Every analyzer warning.
- Everything outside a reviewer's personal style preference.
- Every design not using a trendy pattern.

A simple design can be the right choice even if imperfect. Call something actionable technical debt only when there is **cost, risk, or change friction explainable in real context**.

### 1.1. Separating Technical Debt From Bugs and Feature Work

| Work Type | Primary Question | Example |
| --- | --- | --- |
| **Bug** | Does current behavior violate the contract? | Order right at threshold is mischarged |
| **Feature** | What new behavior do users need? | Add a new payment method |
| **Technical debt** | How does current structure make necessary work costly or risky? | Pricing rules tightly coupled to I/O make changes and tests expensive |
| **Operations** | Does the system lack observability, recovery, or manageability? | No alert when import job stalls |
| **Mandatory upgrade** | Which component nears end-of-support or fails compliance? | Upgrading runtime because current version reaches EOL |

Debt can make bugs more likely, and the plan should note that link. Whenever a live defect affects users, schedule an appropriate **bug-fix plan**; never delay fixing a user-facing defect behind a vague "refactor later" ticket.

## 2. Selecting One Clearly Scoped Debt Item

Debt backlogs are usually long. Do not pick an item merely because it "looks ugly" or has many lines. Pick a debt item whose **boundaries, affected stakeholders, and current costs** the team can state clearly.

A good candidate usually answers these questions:
- Can you point to the exact class, module, workflow, or dependency involved?
- Are real scenarios forcing the team to pay a cost for this issue?
- Is there evidence such as multi-file PR edits, recurring bugs, slow tests, hard deploys, or long debugging times?
- Is there a business or component owner to confirm impact?
- Can remediation be split into small, verifiable steps?

### 2.1. From Vague Complaints to Concrete Debt

| Initial Description | Problem With Description | Narrowed Scope |
| --- | --- | --- |
| "Checkout is messy" | Unclear which part or what harm it causes | "Discount rules live inside `CheckoutService.placeOrder`, forcing tests to boot a DB just to verify thresholds" |
| "Need better tests" | Too broad, no completion criteria | "`PricingPolicy` lacks exact-threshold tests and arithmetic is tied directly to the repository" |
| "Should split into microservices" | Picks a solution before defining the problem | "Order schema edits force three modules to deploy together; need to inspect coupling and contracts" |
| "Lots of duplicate code" | Unclear which duplicates share the same contract | "Tenant authorization checks are copied across three endpoints and have already drifted" |
| "Modernize Java version" | States no benefit or requirement | "Current runtime loses security support on date X; need runtime upgrade and compatibility plan" |

A concrete debt item fits in one sentence:

> "Checkout pricing rules are embedded inside a database- and notification-coupled orchestration method; policy edits require slow integration tests and previously caused threshold regressions, so we need to extract pure calculation and guard it with boundary tests."

This sentence identifies **location, cost, risk, and preliminary direction** without committing to rewriting the entire module.

## 3. Gathering Evidence Before Proposing a Solution

An evidence-backed plan is far easier to review and prioritize than gut impressions.

### 3.1. Evidence of Change Cost

You can gather:
- Number of PRs touching the area over a defined window.
- Files or modules frequently modified together.
- Cycle time from starting an edit to review and merge.
- Review rounds spent re-explaining the same rule.
- Runs requiring full integration suites just to test pure logic.
- Investigation time spent diagnosing regressions.
- Changes delayed due to missing owners or docs.

Numbers require **clear time windows and counting definitions**. "6 PRs in 90 days touched `PricingPolicy`" beats "this file changes constantly." Even then, high PR count alone does not prove bad design; a product area may simply be growing as planned.

### 3.2. Evidence of Risk and Reliability

- Confirmed defects and related incidents.
- Missing regression tests.
- Hard-to-verify data paths or authorization checks.
- End-of-life or vulnerable dependencies.
- Unbounded side effects and shared mutable state.
- Verified analyzer findings.
- Missing backups, rollbacks, or observability on critical paths.

Separate **bugs that actually happened**, **conditions capable of causing failures**, and **untested hypotheses**. Never present a hypothetical risk as a past incident.

### 3.3. Evidence From Users and Maintainers

Talk to engineers who regularly modify or operate the component:
- Which sections must they read before making an edit?
- Which step routinely stalls PRs?
- Which failure modes keep repeating?
- During incidents, which data is hardest to trace?
- Which parts only one person understands?
- What upcoming roadmap work will hit this area?

Anecdotes are leads to investigate. Cross-check them against source code, history, tests, metrics, and requirements.

## 4. Evaluating Impact: Who Pays the Cost?

Debt earns priority when it imposes meaningful cost. Impact spans multiple dimensions:

| Dimension | Question |
| --- | --- |
| **Correctness** | Does current structure make business bugs easy to introduce or hard to spot? |
| **Security** | Does it hinder permission checks, sensitive-data control, or dependency updates? |
| **Reliability** | Does it raise risk of timeouts, unsafe retries, duplicate writes, or data loss? |
| **Changeability** | How many places and layers must an ordinary change touch? |
| **Testability** | Are tests slow, flaky, or tied to unnecessary infrastructure? |
| **Operability** | Is it hard to observe, roll back, upgrade, or recover? |
| **Organizational** | Is knowledge siloed in one person, creating review or support bottlenecks? |

### 4.1. Distinguishing Frequency From Consequence

A rarely touched module governing authorization carries severe consequences if broken. A frequently modified module with strong tests and fast rollbacks may carry lower risk.

Do not rank purely by:
- Lines of code.
- File age.
- Analyzer finding counts.
- Commit counts.
- Total coverage percentage.
- Complexity score alone.

Treat those metrics as signals alongside **likelihood, impact, detectability, and recoverability**.

### 4.2. State Impact in Verifiable Terms

Instead of:
> "The code is hard to maintain."

Write:
> "In the last 4 pricing policy changes, all 4 required editing `CheckoutService` and running the full integration suite because the formula lives inside the order-persistence method. Two reviews required clarifying threshold rules. Extracting pure calculation should allow independent policy testing and narrow edit scope."

Use exact numbers only when verified. If data has not been counted yet, write "recent PRs" and note what needs collecting.

## 5. Identifying Root Causes Before Choosing a Solution

One symptom can have multiple causes. For example, "pricing tests are slow" could stem from:
- Calculation logic coupled to the database.
- Oversized test fixtures.
- Slow test database startup.
- Every test spinning up a fresh container.
- Tests genuinely needing transaction verification.
- Pipelines running excessive end-to-end tests.

If you split the method while tests still boot a DB for fixtures or setup, the debt remains unsolved.

Ask:
1. What is happening?
2. When does it happen?
3. Which component is responsible?
4. Which mechanism creates the cost or risk?
5. What evidence could disprove this hypothesis?
6. If the proposed change succeeds, which cost drops?

### 5.1. Distinguishing Root Causes From Solutions

| Observation | Root-Cause Hypothesis | Options to Consider |
| --- | --- | --- |
| Unit tests require a DB | Business logic invokes repository directly | Extract pure function or narrow I/O port |
| Three endpoints check tenants inconsistently | Authorization rule was duplicated | Create shared policy with clear contract and tests |
| PRs modify multiple modules together | Circular dependencies or unstable contracts | Clarify boundaries, adapters, or versioning |
| CI frequently times out | Tests wait on fixed sleeps or runners lack resources | Investigate timing and infrastructure separately |
| Upgrading dependencies is painful | Internal APIs or configs lock versions | Check compatibility, upgrade incrementally |

Never jump to "extract a service," "add an interface," or "rewrite" before confirming the root cause. A smaller change may eliminate most of the cost.

## 6. Comparing Options and Picking the Smallest Useful Scope

For a debt item, multiple options typically exist:
- **Leave as-is and monitor:** fits when current cost is low or evidence is insufficient.
- **Add tests/observability:** reduces risk before altering structure.
- **Local refactor:** extract one responsibility while keeping contracts.
- **Replace dependency or config:** address infrastructure root causes.
- **Incremental migration:** needed when schemas or contracts have multiple consumers.
- **Rewrite:** consider only when maintenance costs and architectural limits are proven and a migration path is clear.

| Option | Benefit | Cost / Risk |
| --- | --- | --- |
| Leave as-is | Zero immediate change risk | Ongoing current cost |
| Add tests | Better evidence and regression safety | Does not fix coupling or structure alone |
| Local refactor | Small scope, easy to verify | May leave broader causes untouched |
| Replace dependency | Removes support/security exposure | Compatibility, config, library differences |
| Phased migration | Keeps system live during transition | Needs adapters, monitoring, dual paths temporarily |
| Major rewrite | Can reshape deep boundaries | High cost, dropped behaviors, delayed delivery |

### 6.1. Pick the Smallest Option That Solves the Problem

"Smallest" does not mean editing a single line. It means **the narrowest scope sufficient to cut the identified cost or risk**.

If the debt is pricing logic coupled to JDBC, extracting a pure calculation may suffice. There is no need to swap frameworks, schemas, API formats, and deployment topology at the same time.

### 6.2. State Explicitly What Is Not in the Plan

A solid plan lists out-of-scope items:
- Do not change pricing policy.
- Do not change API responses.
- Do not migrate the database.
- Do not add new currencies.
- Do not replace overall checkout orchestration.

This helps reviewers catch scope creep immediately. If a new need surfaces, file a separate plan or adjust intentionally with rationale.

## 7. Prioritizing Debt Under Finite Resources

Not every debt item deserves immediate work. Weigh factors side by side qualitatively:

- **Impact if the issue persists.**
- **Likelihood of triggering or recurring cost.**
- **Exposure to upcoming roadmap changes.**
- **Detectability and recoverability.**
- **Cost and risk of remediation.**
- **Dependencies and coordination timing.**

Use a matrix as a discussion aid:

| Consequence if Triggered | Low Frequency / Likelihood | High Frequency / Likelihood |
| --- | --- | --- |
| **Low** | Monitor or fix opportunistically when touching code | Consider lowering change cost |
| **High** | Verify controls, tests, and mitigation plan | Prioritize investigation and early action |

This matrix facilitates trade-off discussions, not exact probability calculations.

### 7.1. Avoid Scores That Create False Precision

If a team scores debt items for comparison, make sure to:
- Define each scale explicitly.
- Explain weights.
- Note data confidence.
- Never let a composite score bury critical security or data risks.
- Review rankings with domain stakeholders.
- Check whether small weight tweaks flip priorities.

For a single debt item, concrete evidence and decisions beat an opaque score like 87/100.

### 7.2. Factor in the Upcoming Change Schedule

A quiet module becomes high priority if next quarter brings major feature work touching it. Conversely, low-cost debt outside the roadmap can simply be tracked.

Prioritization is not merely "which code is worst," but **which debt is worth paying down now to avoid repeated cost or lower upcoming delivery risk**.

## 8. Running Example: Separating Pricing Rules From Checkout Flow

Suppose a Java application has a `CheckoutService` doing several jobs in one method:
- Loading line items from the repository.
- Calculating subtotal and discount.
- Saving the order.
- Sending notifications.
- Building the API response.

Every pricing change requires spinning up a database in tests. A past bug occurred right at the discount threshold. The team wants to pay down this debt.

### 8.1. Problem Statement

> **Debt item:** Pricing calculation lives inside the checkout orchestration flow coupled to database and notification dependencies. This forces pricing unit tests to boot infrastructure, slows feedback, and exposes order persistence to policy edits.

### 8.2. Illustrative Scope

- Module: checkout.
- Main component: `CheckoutService`.
- Target extraction: computing subtotal, discount, and amount due.
- Contract to preserve: identical valid inputs produce identical outputs; order save and notification timing stay unchanged.
- Out of scope: altering discount rates, API responses, DB schema, or payment handling.

### 8.3. Required Evidence

Hypothetical illustrative data for a plan:
- 5 PRs in 90 days touched `CheckoutService`.
- 3 PRs changed pricing conditions.
- 2 reviews required adding integration tests because calculation could not run standalone.
- 1 confirmed regression occurred at the 500,000 VND threshold.
- Checkout tests currently require a test database to verify final amounts.

These numbers are **not real repository data**. In an actual plan, replace them with concrete PR links, test reports, and tickets/incidents.

### 8.4. Root-Cause Hypotheses to Verify

- Calculation sits inside the orchestration method.
- No standalone pricing-result type exists.
- Tests exercise full checkout instead of pure policy logic.
- Threshold rules lack boundary tests.

If investigation shows slow tests stem mostly from DB container startup, extracting the calculation still helps yet may not shrink overall pipeline time much. Re-measure to avoid overclaiming.

## 9. Designing Execution Steps

Never file a single giant task called "refactor CheckoutService." Break it into reviewable, verifiable checkpoints.

| Step | Task | Completion Evidence |
| --- | --- | --- |
| **1. Confirm contract** | Document pricing rules, input errors, and current behavior | Input/expected table confirmed by owner |
| **2. Guard behavior** | Add tests below, at, and above threshold; VIP and non-VIP | Tests catch operator bug against old code |
| **3. Extract quote type** | Introduce `PriceQuote` holding subtotal, discount, amount due | Tests confirm values and units |
| **4. Extract pure calculation** | Move formula into pure `PricingPolicy` | Unit tests pass without DB |
| **5. Rewire orchestration** | `CheckoutService` calls policy and keeps persistence/notifications | Integration tests verify full flow |
| **6. Measure and review** | Compare test times, diffs, and any remaining issues | Before/after report, unchanged contract |
| **7. Post-merge follow-up** | Watch for regressions and experience on next policy edit | Zero known regressions; owner sign-off |

Order can shift if existing tests are missing or contracts are unclear. Still follow the principle: **understand behavior first, protect behavior, then reshape structure**.

### 9.1. Define Tests Before Extracting

For the illustrative policy:
- VIP, subtotal 499,999 VND → discount 0.
- VIP, subtotal 500,000 VND → discount 50,000.
- VIP, subtotal 500,001 VND → discount 50,000.
- Non-VIP, subtotal 800,000 VND → discount 0.
- Negative values → rejected per contract.
- Overflowing multiplication/addition → fail on overflow rather than returning corrupted values.

Expected values must come from business requirements, never copied blindly from current code that might hold bugs.

## 10. Java 17 Example: Target Structure for the Debt Item

A simple result type:

~~~java
record PriceQuote(
        String orderId,
        long subtotalVnd,
        long discountVnd,
        long amountDueVnd) {
    PriceQuote {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                    "orderId is required");
        }
        if (subtotalVnd < 0L
                || discountVnd < 0L
                || amountDueVnd < 0L) {
            throw new IllegalArgumentException(
                    "price values must be non-negative");
        }
        if (Math.subtractExact(subtotalVnd, discountVnd)
                != amountDueVnd) {
            throw new IllegalArgumentException(
                    "amountDueVnd does not match quote");
        }
    }
}
~~~

Pure pricing policy:

~~~java
final class PricingPolicy {
    private static final long VIP_THRESHOLD_VND = 500_000L;

    PriceQuote quote(
            String orderId,
            long subtotalVnd,
            boolean vip) {

        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException(
                    "subtotalVnd must be non-negative");
        }

        long discountVnd =
                vip && subtotalVnd >= VIP_THRESHOLD_VND
                        ? subtotalVnd / 10L
                        : 0L;

        long amountDueVnd = Math.subtractExact(
                subtotalVnd, discountVnd);

        return new PriceQuote(
                orderId, subtotalVnd, discountVnd, amountDueVnd);
    }
}
~~~

Unit tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class PricingPolicyTest {
    private final PricingPolicy policy = new PricingPolicy();

    @Test
    void discountsVipAtExactThreshold() {
        PriceQuote quote = policy.quote("O-01", 500_000L, true);

        assertEquals(50_000L, quote.discountVnd());
        assertEquals(450_000L, quote.amountDueVnd());
    }

    @Test
    void doesNotDiscountVipBelowThreshold() {
        PriceQuote quote = policy.quote("O-02", 499_999L, true);

        assertEquals(0L, quote.discountVnd());
        assertEquals(499_999L, quote.amountDueVnd());
    }

    @Test
    void doesNotDiscountNonVip() {
        PriceQuote quote = policy.quote("O-03", 800_000L, false);

        assertEquals(0L, quote.discountVnd());
        assertEquals(800_000L, quote.amountDueVnd());
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.quote("O-04", -1L, true));
    }
}
~~~

This illustrates the **structural target**, not a prescription to swap code blindly. Real implementations must cross-check rounding, currency types, numeric bounds, exceptions, and live data. Never alter the contract simply because example code looks shorter.

### 10.1. What May Change and What Must Stay Fixed?

| Element | Within This Plan |
| --- | --- |
| Where calculation lives | Moved into `PricingPolicy` |
| Intermediate result type | May introduce internal `PriceQuote` |
| Pricing formula / conditions | Must preserve confirmed contract |
| Order save and notification order | Unchanged |
| API responses and schemas | Unchanged |
| Database transactions | Unchanged in this scope |
| Pricing tests | Moved to standalone unit tests |
| Checkout integration tests | Retained to verify wiring and side effects |

These boundaries help reviewers verify the PR addresses the target debt without sprawling into features or migrations.

## 11. Scheduling and Breaking Down Work

A plan can split into small tasks:

| Task | Dependency | Illustrative Estimate | Owner |
| --- | --- | --- | --- |
| Confirm spec and boundary examples | None | 0.5 day | Dev + business owner |
| Add regression tests | Confirmed spec | 0.5–1 day | Dev |
| Extract `PriceQuote` and policy | Baseline tests green | 1 day | Dev |
| Rewire checkout and integration tests | Policy unit tests pass | 0.5–1 day | Dev + reviewer |
| Post-merge monitoring | Successful deploy | Observation window | Module owner |

These are illustrative estimates, not time commitments. Remember to account for:
- Code review cycles.
- Waiting on business-owner confirmation.
- Running integration suites or staging verification.
- Cross-team dependencies.
- Investigation surprises.
- Deployment and observation overhead.

Never sum rough tasks into a false-precision total when unknowns remain. Report **ranges with confidence levels**.

### 11.1. Assigning Owners by Responsibility

One task may involve multiple roles:
- **Technical owner:** accountable for execution and implementation quality.
- **Business owner:** confirms pricing contract.
- **Reviewer:** verifies structure, tests, and scope.
- **Operations owner:** confirms observability and rollout readiness when runtime behavior is touched.

One person may wear multiple hats in small teams. What matters is leaving no critical question unowned.

## 12. Risks, Dependencies, and Stop Conditions

Every plan carries assumptions. Document them upfront.

| Risk / Assumption | Impact if Wrong | Mitigation |
| --- | --- | --- |
| Current tests reflect the real spec | Could cement an existing bug | Owner confirms expecteds and flags known bugs |
| Zero callers outside the module | Could break external APIs | Search references, inspect public contracts and configs |
| Policy holds no state | Could alter lifecycle/concurrency | Keep policy stateless, review scope carefully |
| Transactions stay untouched | Could reorder side effects | Preserve orchestration, keep integration tests |
| Slow tests stem from logic/I/O coupling | Refactoring won't speed up runs | Time unit and integration runs separately before/after |
| Zero schema changes | Simpler rollback | Enforce scope, keep migrations out |

### 12.1. Stop or Pivot Conditions

Stop to reassess if:
- Pricing contract cannot be clarified.
- Baseline tests reveal legacy bugs needing separate fix decisions.
- External callers or public APIs depend on the old structure.
- Extracting the policy forces changes to transactions or side-effect ordering.
- Test slowness stems mainly from infrastructure rather than targeted coupling.
- The PR starts pulling in schemas, APIs, or payment flows outside scope.

Stopping is not failure. It prevents pouring effort into a disproven hypothesis.

## 13. Measurable Completion Criteria

Never accept "cleaner code" as the sole criterion. Define observable outcomes:

- `PricingPolicy` can be unit-tested without starting a database or sending notifications.
- Below-, at-, and above-threshold cases are verified against spec-derived expected values.
- Integration tests confirm checkout still persists orders and emits notifications per contract.
- API responses, schemas, and side-effect ordering remain unchanged.
- Zero new blocker findings appear in mandatory checks.
- Reviewers can locate where to change pricing rules without tracing repositories or notification adapters.
- Policy test runtime is measured and reported; make no improvement claims without comparable measurements.
- Module docs or design notes update if locating the policy changed.

### 13.1. Match Metrics to Objectives

| Objective | Metric / Evidence |
| --- | --- |
| Independent pricing tests | Tests run without DB; separate execution time |
| Protect right behavior | Oracle tests on boundary cases |
| Shrink change blast radius | Number of places touched on next policy edit |
| Cut repeat defects | Regressions from same root cause over observation window |
| Preserve side effects | Integration tests and ordering checks |
| Ease handover | Reviewers or teammates can explain the new flow |

Not every metric needs to become a KPI. Many criteria are satisfied directly through tests and review.

## 14. Rollout and Rollback Plan

Internal refactors that preserve contracts may roll out simply. Still verify:
- Can the commit be reverted if regressions surface?
- Is the previous artifact compatible with current persisted data?
- Did wiring or configuration change?
- Were new side effects added or reordered?
- How will failures be detected after deploy?

In this pure-policy extraction, keeping APIs, schemas, and side-effect order intact makes source reverts far simpler than schema migrations. Even so, verify DI initialization and integration tests in a representative environment.

Whenever a plan drags in schemas or event versions, split compatibility planning separately. **Git revert never undoes already-written database rows or emitted messages.**

### 14.1. Signals Requiring Rollback or Halt

- Checkout failure rate climbs above agreed thresholds.
- Totals or discounts diverge between old and new versions.
- Integration or smoke tests show side effects firing out of order.
- Database errors or latency spike abnormally under new wiring.
- Logs reveal the policy was misconfigured or called improperly.

Thresholds must align with the system's SLOs and operational baselines rather than arbitrary numbers invented inside a plan.

## 15. Follow-Up After Remediation

A debt item is finished only when **the underlying problem is resolved against criteria with evidence**, not merely when the PR merges.

Post-deploy steps:
1. Monitor relevant metrics and error rates over an appropriate window.
2. Watch for regressions and user/operator feedback.
3. Verify the next pricing rule edit actually touches only the policy.
4. Record any newly uncovered debt or deferred pieces.
5. Update docs, ownership records, and ticket status.
6. Capture lessons on sizing and scoping debt work.

Never close the ticket merely because the old class was deleted. If tests still boot a DB to verify pricing, or edits still span multiple places, the root debt remains unpaid.

## 16. Template Plan for a Technical Debt Item

Use the template below for an issue or short design note. Not every section requires identical detail; mark unknowns explicitly as "unverified."

~~~markdown
# TECH-DEBT-012 — <debt item name>

## 1. Description
- Location / module:
- Current behavior or structure:
- Specific problem:
- Why this is technical debt rather than preference:

## 2. Evidence
- Related PRs / incidents / tests / logs:
- Measurement window and method:
- Confirmed impact:
- Unverified hypotheses:

## 3. Impact
- Affected users / business flows:
- Correctness / security / reliability risks:
- Change / test / operational cost:
- What happens if deferred?

## 4. Options
- Keep as-is and monitor:
- Small targeted improvement:
- Broader option:
- Trade-offs and risks of each option:
- Chosen option and rationale:

## 5. Scope
- Included:
- Excluded:
- Affected consumers / dependencies:

## 6. Step-by-Step Plan
1. <step> — owner — completion evidence
2. <step> — owner — completion evidence
3. <step> — owner — completion evidence

## 7. Testing and Acceptance
- Baseline:
- Unit / integration / contract tests:
- Expected values and boundaries:
- Structural criteria:
- Operational criteria:

## 8. Risks and Rollback
- Assumptions:
- Stop conditions:
- Source revert approach:
- Data / deployment impact if any:
- Rollback decision maker:

## 9. Follow-Up
- Metrics and sources:
- Observation window:
- Owner:
- Closure criteria:
- Residual debt or follow-up tasks:
~~~

## 17. Common Mistakes When Planning Technical Debt Work

**"Rewrite the module" is a plan.** Insufficient. Specify problem, scope, steps, contracts, and verification criteria.

**"The class is too long so split it."** Length is a signal, not an impact. Name tangled responsibilities or concrete change costs.

**"Oldest debt comes first."** Age does not measure risk. Newer security debt may outrank harmless legacy code.

**"Coverage went up so debt is paid."** Coverage proves neither valid test oracles nor better changeability.

**"Adding an interface reduces coupling."** An interface without a meaningful contract or boundary simply adds indirection.

**"Mix refactoring and business edits to save a PR."** That blurs old vs. new behavior and complicates rollbacks. Combine only with strong justification and tests isolating each change.

**"Estimate to the exact hour before knowing the root cause."** Give ranges and confidence levels, then refine after investigation.

**"Total findings fell so the debt is gone."** Rules may have been disabled, files excluded, or findings relocated. Verify actual evidence.

**"No owner needed since anyone can fix it."** Unowned work stalls and lacks a decision-maker when scope shifts.

**"Close the ticket once merged."** Monitor post-deploy and confirm completion criteria.

**"Pay down every debt immediately upon discovery."** Priority weighs impact, likelihood, upcoming edits, and remediation cost. Tracking and deferring can be right.

**"Priority scores are objective truth."** Scores depend on definitions and weights; explain them, challenge them, and combine them with domain judgment.

## 18. Practice Exercises

### Scenario A — Slow Tests From Tangled Logic and DB

A pricing method queries the repository for configuration, calculates totals, and writes logs. Each test takes seconds because it boots a database.

**Task:** write a one- or two-sentence debt description and propose evidence to collect.

**Hint:** point out mixed pricing and I/O; collect test timings, PR counts touching pricing, config contracts, and existing tests. Do not promise splitting the method cuts total runtime if DB startup is the real bottleneck.

### Scenario B — Hundreds of Analyzer Warnings in a Legacy Module

A module has 150 findings: 2 touch sensitive data handling, while the rest are mostly complexity and style alerts.

**Task:** outline prioritization and scope for the first remediation plan.

**Hint:** triage the 2 sensitive-data findings under security processes; never rank everything equally by raw count. Pick one high-impact, clearly owned debt cluster to address incrementally while baselining the rest if policy permits.

### Scenario C — Dependency Approaching End-of-Support

An authentication library nears EOL, yet multiple modules rely on its legacy API.

**Task:** classify this debt type and list dependencies required in the plan.

**Hint:** time-bound security/operational debt. Inspect versions, used APIs, compatibility tests, consumers, release schedules, and rollback plans; an adapter or phased upgrade may be needed.

### Scenario D — Sweeping Refactor Without Criteria

A proposal states "refactor all of OrderService this sprint" with no stated reason, tests, or scope.

**Task:** rewrite it into a reviewable plan.

**Hint:** select one costly responsibility—for example, separating pricing from order persistence—and state preserved behaviors, baseline tests, steps, completion criteria, and exclusions.

### Scenario E — Debt That May Not Need Immediate Action

A helper rarely changes, sits off critical paths, and causes negligible cost. The team wants to clean it up because its name looks awkward.

**Task:** decide whether to plan a dedicated effort now.

**Hint:** log and monitor, or rename opportunistically when touching nearby code. Avoid spinning up a dedicated refactor project when payoff is minor.

### Scenario F — Debt Increasing Data Integrity Risk

An import job lacks idempotency. On timeout after a successful write, retries create duplicate records.

**Task:** list root-cause questions and the first step.

**Hint:** identify business keys, transaction boundaries, indeterminate timeout states, retry behavior, and reconciliation. Add tests for retries with the same request ID; assess existing data impact before picking the fix. This likely outranks readability debt.

### Scenario G — Metrics Unchanged After Refactoring

The team extracted `PricingPolicy`, yet pipeline times stayed slow because DB container startup dominates execution.

**Task:** should the team declare the refactor a failure?

**Hint:** check the original goal. If policy unit tests now run isolated and fast, testability debt dropped; total pipeline duration is a separate test-environment problem needing its own plan. Never dismiss real gains based on a metric measuring something else.

### Scenario H — Mid-Flight Scope Creep

While extracting the policy, the team spots unclear field names in an API response and wants to change the schema too.

**Task:** how should this be handled?

**Hint:** log the new issue and its compatibility impact. If unnecessary for resolving the original debt, split it into a separate issue/PR; if required together, update the plan, consumers, contract tests, and rollback strategy before proceeding.

## 19. Pre-Backlog Checklist

- **Debt item:** is it a concrete problem rather than a vague "bad code" label?
- **Location:** are affected modules, components, and flows identified?
- **Evidence:** do PRs, tests, incidents, logs, or observations back it up?
- **Impact:** is it clear who pays the cost and under which conditions?
- **Root cause:** are symptoms separated from underlying mechanisms?
- **Priority:** were consequence, likelihood, timing, and remediation cost weighed?
- **Options:** were do-nothing, small improvements, and broader options compared?
- **Scope:** are inclusions and exclusions explicit?
- **Steps:** is work split into reviewable, reversible checkpoints?
- **Testing:** are baseline, expected values, and risk-appropriate tests defined?
- **Owners:** are business, implementation, review, and operational owners identified?
- **Risks:** are assumptions, dependencies, and stop conditions documented?
- **Completion:** are criteria measurable and tied to original goals?
- **Follow-up:** are owner, observation window, and closure criteria clear?
- **Communication:** can teammates reading the plan see why this debt deserves attention?

## 20. Conclusion

**Technical debt becomes actionable only when teams turn vague complaints into an evidence-backed decision with clear scope and completion criteria.** Start with one concrete problem, verify root causes, assess impact, compare options, and break changes into verifiable checkpoints.

A strong plan also states what will not change, who owns decisions, when to stop, and how to confirm the debt truly shrank. Post-deploy, inspect evidence and residual cost instead of closing tickets just because a PR merged.

In **CODE_QUALITY_FUNDAMENTALS**, planning remediation for a specific technical debt item makes software **more reliable by reducing identified risks, more understandable through clear responsibilities and decisions, and easier to change via well-scoped investments with verifiable outcomes**.
