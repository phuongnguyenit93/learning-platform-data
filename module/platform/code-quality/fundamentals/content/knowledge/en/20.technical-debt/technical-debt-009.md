# Distinguishing Improvement Investments from Preference-Driven Rewrites

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal of code quality is making software **reliable, understandable, and easy to change**. In the **Technical Debt** chapter, a tough decision is not merely spotting unpolished code, but determining **when to invest resources to improve it** versus when a rewrite mainly reflects the implementer's personal preference.

A system may have long classes, imperfect naming conventions, or a style different from what you are used to, yet still run stably and stay easy for the current team to modify. Conversely, a tidy-looking module that forces booting entire external services to test a tiny formula—causing frequent regressions on edits—can be technical debt worth paying down. Thus, **discomfort while reading code is not enough to conclude a rewrite delivers value**.

Consider two proposals:

> **Proposal A:** "I prefer `Stream` over `for` loops, so I want to rewrite all 40 list-processing methods."  
> **Proposal B:** "The discount rule is copied across checkout and invoice preview. In the last three policy changes, the two places diverged once. We can extract a shared rule after confirming identical contracts and adding regression tests."

Both produce different code, yet **B ties the change to a real risk and a concrete verification check**. A states no impact, cost, bounds, or why the new style is better in this project's context. That does not mean A is always worthless: if a project has consistent conventions aiding maintenance and the edit is small and low-cost, standardizing can still make sense. What separates them is **evidence and delivered value**, not the name of the technique used.

After this lesson, you will be able to:

- Explain technical debt as a **trade-off with maintenance cost**, without equating it to all unattractive code.
- Find evidence of change cost, regressions, slow testing, incidents, and operational risk.
- Distinguish bug fixes, refactoring, restructuring, technology upgrades, and full rewrites.
- Compare options by impact, cost, risk, and reversibility.
- Propose a small, tested improvement for a realistic Java case.
- Write a technical decision stating hypotheses, success criteria, limits, and post-change evidence.

## 1. Technical Debt Is the Cost of a Design Choice in a Specific Context

The **technical debt** metaphor helps discuss a trade-off: a solution may deliver value faster today while making **future edits, extensions, or operations costlier**. Debt "interest" can show up as slow onboarding/reading time, multiple edit sites, slow tests, recurring bugs, or hard upgrades.

Not all debt stems from bad decisions. For instance, a team might intentionally use a temporary structure in a pilot to validate market demand, with a plan to fix it once demand is confirmed. Debt can also arise unintentionally when requirements change, data scales up, tools reach EOL, or initial design boundaries no longer fit.

### Three Concepts to Distinguish

| Concept | Nature | Example |
| --- | --- | --- |
| **Behavioral bug (defect)** | System violates an active contract or invariant | Miscalculating total amount at discount threshold |
| **Technical debt** | Structure, dependencies, tests, or processes making change/ops costlier or riskier than necessary | A pricing rule must be updated in four places, often missed |
| **Design preference** | Alternative coding style or architecture lacking proven benefit large enough to justify cost | Switching `for` to `stream()` purely out of syntax preference |

The three groups can overlap. A behavioral bug may expose technical debt in data organization; a style convention can become a maintenance issue if the whole team routinely misreads it. Categorizing clarifies the **target of the change**, rather than dismissing anyone's suggestion.

### Technical Debt Does Not Equal "All Old Code"

- An old library that remains supported, meets security needs, and causes no change friction **is not automatically** debt to replace immediately.
- A new technology that few team members understand, is hard to operate, or lacks a fallback path **does not automatically** lower debt.
- A long method may need splitting because it changes constantly for unrelated reasons; yet a stable, easily tested long method may not be a priority.
- An EOL library with relevant vulnerabilities or blocking JDK upgrades may need action even if few operational bugs occurred so far.
- Test and operational observability debt can be severe even when production code looks tidy.

**The cost of debt is the relationship between design and real change demand.** A design may suit a low-variance system yet turn into an obstacle when new policies arrive weekly.

## 2. Investigable Symptoms Must Tie to Impact

A "this is ugly code" discussion easily stalls in clashing opinions. A better approach shifts to **observable phenomena**:

| Symptom | Evidence to Gather | Risk or Cost to Explain |
| --- | --- | --- |
| Adding one policy edits multiple unrelated classes | Diffs of recent changes, count of co-modified files | Higher omission risk, review cost, and regressions |
| A small edit takes long just to locate where to change | Lead time, investigation logs, developer feedback | High cost of change and hard onboarding |
| Tests need real DB/network even to verify a formula | Test runtime, flaky rate, dependency setup | Slow feedback loop, hard bug reproduction |
| Every release introduces bugs in the same area | Incidents, rollbacks, hotfixes, recovery time | User impact and reliability hit |
| Library blocks security or platform upgrades | Support status, security advisories, migration plan | Safety risk and cost of delay |
| Swapping one vendor forces business rule edits | Dependency graph, diff scope, integration tests | Coupling inflating change effort |
| Docs and deployment steps no longer match reality | Ops incidents, manual steps, failed rollbacks | Operational mistake risk and recovery duration |
| High static analyzer warning count | Verified findings, rule types, scope, edit frequency | **Insufficient** to conclude priority without impact |

Not every metric is available upfront. A small team can start with **the last two or three real changes**, noting who edited what, which bugs emerged, what slowed edits down, and the risk if the situation continues. Grounded qualitative notes beat an exact-looking number measuring the wrong problem.

### Do Not Read Metrics Out of Context

High **Cyclomatic Complexity** indicates many branches to test, yet does not prove a rewrite cuts bugs. High **test coverage** does not guarantee right assertions; tests may miss vital invariants. Many **modified files** can reflect an intentional protocol update rather than bad architecture.

A metric is a **starting point for questions**. To decide, link it to cost, behavior, change size, and concrete evidence. Avoid chasing metrics to "polish dashboards."

## 3. Improvement Investments Need Hypotheses and Verification Criteria

A proposal worth considering usually answers:

1. **Problem:** what work is hard, dangerous, slow, or expensive? Is there a verifiable example?
2. **Context:** how often is this area edited, who is affected, what is the current cost?
3. **Hypothesized cause:** how do code structure, dependencies, missing contracts, or missing tests contribute?
4. **Approach:** what is the smallest change likely to reduce the cause? Is there a non-rewrite option?
5. **Success evidence:** which results must hold before/after, and which indicators are expected to move?
6. **Cost and risk:** how much effort, which data migrations, could it break contracts or delay releases?
7. **Limits:** what remains unproven, and when should we stop or revisit the decision?

This does not demand heavy financial analysis for tiny improvements. Renaming an unclear variable inside a PR already touching that code is cheap, obvious, and needs no separate project. Yet **rewriting an entire module** demands stronger reasoning than renaming one method.

### Comparing Two Proposals for the Same Module

| Criterion | "Rewrite to Modernize" | "Reduce Repeated Bugs on Pricing Policy Changes" |
| --- | --- | --- |
| Rationale | "I prefer an architecture with more interfaces" | "Three recent pricing edits repeated two sites; one diverged" |
| Scope | Rewrite all of checkout | Extract one shared rule where contracts genuinely match |
| Expectation | "Code will look cleaner and nicer" | "Single policy edit site, boundary tests for checkout and preview" |
| Cost | Large; many business flows need re-testing | Bounded to one rule and two call paths |
| Verification | Unclear | Regression tests, before/after result comparison, diff review |
| Stop condition | Undefined | Stop if the two paths have differing contracts or rules are unsettled |

Only after weighing needs and constraints can you tell which option fits. A rewrite **can still be necessary** if old architecture truly blocks mandatory changes, lacks support, or cannot operate safely; that must be proved and managed as a risk decision.

## 4. Debt Cost, Paydown Benefit, and Uncertainty

The debt metaphor aids rough quantification, though not every benefit translates cleanly into money. A simple model:

\[
\text{Expected net benefit} =
\text{Avoided future cost}
- \text{Improvement cost}
- \text{New cost/risk}
\]

"Future cost avoided" can include per-change edit effort, regression testing, incident handling, deployment time, and delayed business opportunities. Avoid **double-counting** the same impact—such as counting engineer fix hours and then recounting those same hours inside incident cost estimates.

### Conditional Estimation Example

Suppose pricing policy changes roughly **5 times per month**. Based on internal history in this hypothetical scenario, each edit currently takes **3 hours of duplicated work**, which the team expects to cut to **1 hour** after refactoring. Over the next three months:

\[
5\ \text{changes/month} \times 3\ \text{months}
\times (3 - 1)\ \text{hours/change} = 30\ \text{expected hours saved}
\]

If refactoring, testing, review, and deployment take **18 hours**, the preliminary difference is **12 hours** in favor over that horizon, *before accounting for risks and other variables*. This is no guarantee: change frequency might drop, new work could emerge, and saved-time forecasts could miss.

| Assumption | Conservative Scenario | Baseline Scenario | Favorable Scenario |
| --- | ---: | ---: | ---: |
| Policy changes per month | 2 | 5 | 8 |
| Hours saved per change | 1 | 2 | 2.5 |
| Expected savings over 3 months | 6 hours | 30 hours | 60 hours |
| Assumed improvement cost | 18 hours | 18 hours | 18 hours |
| Pre-risk difference | -12 hours | +12 hours | +42 hours |

These numbers solely **illustrate scenario analysis**, not benchmarks or data from an actual project. The takeaway is seeing how sensitive decisions are to **change frequency** and **realized savings**; never promise a "guaranteed ROI" built on untested assumptions.

### Count More Than Development Hours

Some issues take priority even when hard to quantify:

- **Security:** EOL dependencies or relevant vulnerabilities require action by exposure and mitigations, not waiting for incidents.
- **Correctness:** data loss, duplicate transactions, or wrong permissions carry high consequences despite low frequency.
- **Recoverability:** unreliable rollbacks or missing observability can turn minor bugs into wide outages.
- **Compliance and contracts:** mandatory platform upgrades, data standards, or audit rules can render current designs unacceptable.
- **Opportunity:** if the current structure blocks a confirmed critical feature, delay costs enter the decision too.

In these cases, "how many dev hours saved?" is **one part** of the reasoning, never replacing consequence assessment and operational responsibility.

## 5. Do Not Call Every Structural Change a "Rewrite"

Before deciding, name the option and scope accurately:

| Option | Common Goal | Trade-Offs to Watch |
| --- | --- | --- |
| **No change right now** | Accept current cost when impact is low or higher priorities exist | Must record review conditions, not simply forget risk |
| **Bug fix** | Correct wrong behavior against contract | Must test original scenario and caller impact |
| **Local refactor** | Improve internal structure while principally keeping observable behavior | Needs adequate spec of old behavior; avoid mixing business edits |
| **Opportunistic cleanup** | Rename, extract function, add tests right in touched area | Keep diff focused; avoid sprawling scope |
| **Dependency/tool upgrade** | Meet support, security, compatibility, or ops needs | Breaking APIs, config, migration risk |
| **Boundary restructuring** | Cut dependencies, isolate integrations, separate responsibilities | Adds adapter/interface, alters contracts and data paths |
| **Incremental replacement** | Migrate functional pieces to new implementation step by step | Needs routing, dual-version tracking, data management, fallback |
| **Big-bang rewrite** | Replace most of the implementation in one rollout | Hard equivalence proof, hidden behaviors, high deployment risk |

**Refactoring** generally changes structure **without altering behavior under the existing contract**. If new rules recalculate pricing, change output fields, or fix old bugs, explicitly document **intentional behavior changes** rather than hiding them under "code cleanup."

**Improvement investment does not have to mean rewriting.** Sometimes adding contract tests, CI checks, an adapter to swap vendors, or documenting data rules cuts major risk on its own. Every option must compare against **keeping as-is** and the opportunity cost of unbuilt work.

### Separating Engineering Needs from the Allure of Shiny Tech

Statements like "we should switch everything to reactive," "microservices would be cleaner," "turn all classes into records," or "rewrite in a new framework" do not describe problems. Ask:

- Is the task slow due to CPU, I/O, waiting, or service coordination latency?
- Does the current framework have measured limits or real support issues?
- Does the team have skills to build and operate the new solution?
- How does migrating affect contracts, data, monitoring, or rollback strategies?
- Which gains require new tech, and which can be achieved via local fixes?

New technology can deliver vital gains; it can also shift debt from **existing code** into **deployment and operational complexity**. Judging only the elegance of new code while ignoring integration risk is an incomplete comparison.

## 6. Java Example: Targeted Improvement Instead of Aesthetic Syntax Changes

Suppose two storefront flows—**checkout pricing** and **unfinalized invoice preview**—share a confirmed pricing rule:

- `REGULAR` customers receive no discount.
- `MEMBER` customers receive 5% off.
- `VIP` customers receive 10% off.
- Input is a non-negative amount in **whole VND**, rounded to 0 decimal places via `HALF_UP`.
- Invalid customer tiers must error, never silently default to 0% discount.

These rules are a learning scenario. Before reusing production code, verify the two paths **truly share the same contract**, especially if issued invoices must retain **historical prices** instead of recalculating from today's policy.

### 6.1. Before Improvement: Rule Embedded Inside Callers

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

final class CheckoutQuote {
    BigDecimal total(BigDecimal subtotal, String tier) {
        if (subtotal == null || subtotal.signum() < 0) {
            throw new IllegalArgumentException("Invalid subtotal");
        }

        BigDecimal rate;
        if ("VIP".equals(tier)) {
            rate = new BigDecimal("0.10");
        } else if ("MEMBER".equals(tier)) {
            rate = new BigDecimal("0.05");
        } else if ("REGULAR".equals(tier)) {
            rate = BigDecimal.ZERO;
        } else {
            throw new IllegalArgumentException("Unknown tier");
        }

        return subtotal.multiply(BigDecimal.ONE.subtract(rate))
                .setScale(0, RoundingMode.HALF_UP);
    }
}
```

**This code is not automatically bad**: if there is only one call site, three stable tiers, and good tests, adding extra classes could actually hurt readability. Suppose, however, an identical copy sits in `InvoicePreview`, and the team edits both often with one omission bug already logged. Then the real issue to fix is **two rule sources prone to diverge**, not "unmodern" `if/else` chains.

An ungrounded idea would be "convert `if/else` to `switch` to look cleaner." That might improve local clarity slightly, yet **fails** to solve the fact that policy edits still touch two places. A targeted option extracts **one clearly named pricing policy** shared by both flows once the shared contract is confirmed.

### 6.2. Small Fix: Extract One Rule Source

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

final class TierPricing {
    BigDecimal totalAfterDiscount(BigDecimal subtotal, String tier) {
        if (subtotal == null || subtotal.signum() < 0) {
            throw new IllegalArgumentException("Invalid subtotal");
        }
        if (tier == null) {
            throw new IllegalArgumentException("Unknown tier");
        }

        BigDecimal rate = switch (tier) {
            case "REGULAR" -> BigDecimal.ZERO;
            case "MEMBER" -> new BigDecimal("0.05");
            case "VIP" -> new BigDecimal("0.10");
            default -> throw new IllegalArgumentException("Unknown tier");
        };

        return subtotal.multiply(BigDecimal.ONE.subtract(rate))
                .setScale(0, RoundingMode.HALF_UP);
    }
}

final class CheckoutQuote {
    private final TierPricing pricing;

    CheckoutQuote(TierPricing pricing) {
        this.pricing = Objects.requireNonNull(pricing);
    }

    BigDecimal total(BigDecimal subtotal, String tier) {
        return pricing.totalAfterDiscount(subtotal, tier);
    }
}

final class InvoicePreview {
    private final TierPricing pricing;

    InvoicePreview(TierPricing pricing) {
        this.pricing = Objects.requireNonNull(pricing);
    }

    BigDecimal total(BigDecimal subtotal, String tier) {
        return pricing.totalAfterDiscount(subtotal, tier);
    }
}
```

Here, `switch` is a stylistic choice, **not the primary source of value**. The real gain is having one place defining discount rates and rounding policy. No `PricingStrategy` interface per tier is needed while variants are small and stable. If policies later gain many independent variants, architecture can grow with new evidence instead of pre-designing every case.

An easy-to-miss detail is **exception type**: old code threw `IllegalArgumentException` when `subtotal` was `null`. If refactoring switches to `Objects.requireNonNull(subtotal)`, the error becomes `NullPointerException`. **If exception type is part of the contract callers rely on, that is no longer a strictly behavior-preserving refactor.** The extracted version above deliberately keeps the old error via explicit checks. Even small extractions must guard edge cases and error types, not only success outputs. For public APIs, exception-to-HTTP mapping can affect clients too.

### 6.3. Specification and Regression Tests

Before refactoring, write or confirm test cases for both flows against the contract:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class TierPricingTest {
    private final TierPricing pricing = new TierPricing();

    @Test
    void appliesRatesAccordingToTier() {
        BigDecimal subtotal = new BigDecimal("100000");
        assertEquals(new BigDecimal("100000"),
                pricing.totalAfterDiscount(subtotal, "REGULAR"));
        assertEquals(new BigDecimal("95000"),
                pricing.totalAfterDiscount(subtotal, "MEMBER"));
        assertEquals(new BigDecimal("90000"),
                pricing.totalAfterDiscount(subtotal, "VIP"));
    }

    @Test
    void keepsRoundingContract() {
        assertEquals(new BigDecimal("10"),
                pricing.totalAfterDiscount(
                        new BigDecimal("11"), "VIP"));
    }

    @Test
    void rejectsInvalidBusinessInputs() {
        assertThrows(IllegalArgumentException.class,
                () -> pricing.totalAfterDiscount(
                        new BigDecimal("-1"), "REGULAR"));
        assertThrows(IllegalArgumentException.class,
                () -> pricing.totalAfterDiscount(
                        new BigDecimal("100"), "UNKNOWN"));
        assertThrows(IllegalArgumentException.class,
                () -> pricing.totalAfterDiscount(null, "VIP"));
        assertThrows(IllegalArgumentException.class,
                () -> pricing.totalAfterDiscount(
                        new BigDecimal("100"), null));
    }
}
```

In real implementation, keep tests at `CheckoutQuote` and `InvoicePreview` call sites too to prove both use the right policy without dropping other rules. If historical data exists or rounding differs across flows, **do not merge at all costs**: code duplication may be hiding two independent reasons to change.

The cases above verify selected inputs, **not** every value or integration. Also test `null`, boundaries, potential overflow/limits, and monetary storage/reading in the real system.

### 6.4. What Evidence Proves the Investment Paid Off?

Not just "tests pass." Signals to monitor over several policy edits:

- When changing a discount rate, the team edits **one source** instead of two separate places.
- Tests for both checkout and preview run together, catching divergence before deploy.
- Review time and missed-copy regressions decline relative to baseline, given enough observations.
- Newcomers locate the rule and its applicability limits without tracing multiple flows.
- No new conflicts appear with historical invoices, finalized orders, or currency rules.

This is how to evaluate a **targeted improvement investment**. Changing `if` to `switch` can help internal consistency, yet if it fails to reduce the identified problem, do not claim the policy-duplication debt was paid.

## 7. When Can a Major Rewrite Be Reasonable?

Full rewrites tempt engineers because they offer a **fresh start** without deciphering old choices. Yet most systems hold undocumented contracts: historical data, edge values, client-relied quirks, inter-service protocols, and operational limits learned across past incidents.

A new implementation must **discover, preserve, or intentionally replace** those contracts. Looking only at unreadable code without listing which behaviors must stay can trade old technical debt for compatibility bugs and new operational debt.

### Signals Making a Rewrite Worth Analyzing

| Situation | Why Major Replacement May Have Value | Evidence and Questions Needed |
| --- | --- | --- |
| Platform reached EOL, critical risks unpatchable | Keeping system becomes unacceptable risk | Are temporary mitigations, mandatory migrations, or compatible deps available? |
| Data/architectural boundaries fail confirmed new needs | Local patches cannot enforce invariants or capacity | Where exactly is the limit; have incremental splits been tried? |
| Multi-year project unsafe to deploy due to tangled dependencies | Tiny edits cause wide blast radius and constant bugs | Incident history, lead time, edit scope, recurring causes |
| Legacy tech lacks tools or staff to operate | Operational and recovery risks fail standards | Can we upgrade in place or wrap behind adapters first? |
| Current data/rules differ completely from target product | Keeping old design turns every feature into a hack | Are new contracts stable; which systems must coexist? |

These are **signs to analyze**, not automatic mandates to rewrite. For many systems, an **incremental replacement** strategy carries lower risk than switching every capability in one day.

### Three Special Risks of Big-Bang Rewrites

1. **Losing hidden behavior:** old systems handle rare cases, legacy datasets, or vendor quirks in undocumented ways. The new system can look fine in demos yet fail in production.
2. **Long delivery gap:** while building the new version, the old one keeps receiving bug fixes and features. Two branches drift apart, making parity increasingly expensive.
3. **Hard-to-reverse transitions:** schemas and data migrated, clients hit new APIs, writes caused side effects. Rollback is no longer simply reverting a commit.

A rewrite can still be right when these risks are **identified, bounded, and managed**. A strong case states why piecemeal edits fall short, what stays intact, parity verification costs, shadow/reconciliation plans, and stop conditions.

## 8. Incremental Replacement: Lower Risk While Still Delivering Value

Suppose a promotion module wired into many flows needs replacing, and its output contract is clear enough. Place a **facade** at the boundary, then migrate slices of traffic to the new implementation once tests are in place.

```mermaid
flowchart LR
    A["Checkout / Preview / API"] --> B["PricingFacade"]
    B --> C["Old implementation"]
    B --> D["New implementation"]
    E["Contract tests"] -. "verify" .-> C
    E -. "verify" .-> D
    F["Controlled comparison data"] -. "analyze diffs" .-> B
```

Reasonable steps:

1. **Document the contract at the facade:** inputs, currencies, outputs, errors, idempotency, data dependencies, and policy effective dates.
2. **Write characterization/contract tests:** normal cases, boundaries, historical data, and past failure modes.
3. **Migrate read paths or pure calculations first if fitting:** side-effect-free calculations are easier to compare than order creation or payments.
4. **Shift a small observable cohort:** enable the new path within narrow scope, watch diffs and rollback readiness.
5. **Inspect data and ops impact:** latency, error rates, business outcomes, consistency, and support load.
6. **Expand gradually, remove old path at the right time:** avoid running two versions forever just because closure criteria were never defined.

### Shadow Mode Must Separate Reads from Writes

In **shadow comparison**, pure pricing math can run on both old and new versions, comparing results while **only one result drives business decisions**. That catches mismatches before shifting live traffic.

Never blindly fire two **charging, stock-reserving, email-sending, or order-writing** calls just to compare! Dual side-effecting calls can double-charge or corrupt state. To verify write paths, use sandbox environments, isolated test data, idempotency, or safe simulations.

### Define Cutover Criteria Upfront

For example, replacing `PricingService` might require:

- 100% of critical contract tests passing on both versions within declared scope.
- Discrepancies on historical data classified: intentional old bug fixes, changed rules, or bugs in the new version.
- Zero increase in billing errors or broken confirmed order states.
- Latency and resource use within team-defined bounds.
- A safe rollback path for migrated capabilities, or a recovery plan if data changed.

Targets/thresholds must reflect real risk set by the project team. Never cherry-pick pass rates for pretty reports: on financial transactions, **a single unexplained mismatch** can be enough to halt rollout.

## 9. Prioritize the Debt Portfolio Instead of "Cleaning Everything"

Team time is limited. Debt piles up across slow tests, old dependencies, N+1 queries, tangled orchestration, and missing logs for reconciliation. Not every item needs fixing today; manage them as **competing resource investments**.

A debt list should carry both **impact** and **review conditions**, instead of bare "ugly code" tags:

| Field | What to Record |
| --- | --- |
| Description | Which area, which specific obstacle/risk? |
| Evidence | PRs, incidents, test/CI stats, examples where one feature edits many sites |
| Impact scope | Change frequency, affected users/services, consequences if ignored |
| Cause hypothesis | Tight coupling, duplicated rules, missing tests, EOL library... |
| Options | Do nothing, local cleanup, refactor, incremental replace, rewrite |
| Cost & risk | Effort estimate, delayed work, regression risk, migration/rollback |
| Success criteria | Behavior, tests, latency, incidents, or expected edit duration |
| Owner and review point | Who is accountable and when to revisit |

### Prioritization Should Not Hide Uncertainty

Discuss across factors: **consequences if kept**, **likelihood/frequency of trouble**, **how soon the code must change**, **risk reduction achieved**, **execution cost**, and **evidence confidence**.

Hypothetical portfolio example:

| Debt Item | Current Impact | Suggested Priority | Rationale |
| --- | --- | --- | --- |
| EOL auth dependency with matching security advisory | Security exposure and upgrade need | High, assess concretely right away | Severe consequence even with zero incidents observed so far |
| Pricing policy copied in two fast-changing places | One recent divergence bug; many PRs edit both | Do in nearest improvement cycle | Clear problem and tests; narrow scope |
| Variable `tmp` in stable 10-line function | Minor readability drag, rarely edited | Fix when touching it | Small helpful edit, no separate project needed |
| Migrate entire codebase to new architectural pattern | No measured impact yet | Not prioritized | No concrete problem or risk justifying the cost |
| Flaky CI integration tests blocking releases | Rerun history, wait times, untrusted results | Prioritize if routinely slowing releases | Hurts verification capability and feedback speed |

Do not treat "low priority" as permanent. Debt can turn urgent when user scale jumps, JDK bumps become mandatory, partners change APIs, or linked incidents hit.

### Should Intentional Debt Be Recorded?

Yes. If a team chooses a limited workaround to reach market faster, record:

- **Short-term gain** obtained.
- **Accepted limits**, e.g., supporting one load tier or product type.
- **Review triggers**, e.g., multiple promotion variants or rising regression count.
- **Removal plan** and accountable owner.

This turns debt into a responsible decision instead of an eternal, unowned "TODO refactor later."

## 10. Defending a Proposal in Code Review

When suggesting structural edits, avoid turning code review into a clash of schools. Separate **observable facts**, **problem hypothesis**, and **design choice**.

Unclear comment:

> "This class is ugly, must use SOLID. Rewrite it."

Better version:

> "The last three PRs adding promotions all edited both `CheckoutQuote` and `InvoicePreview`. Once, only one updated, showing customers two totals. If both truly share one policy, should we extract the rule and add contract tests on both paths? If contracts differ due to historical pricing, let's document that and avoid merging wrongly."

The second comment remains open to debate, yet provides **data, hypothesis, conditions, and verification**. Reviewers can propose cheaper fixes or refute the hypothesis with evidence instead of defending personal preferences.

### Distinguishing "I Dislike This Style" from "Readers Commonly Misread This"

Preferences can still become real issues if they cause practical harm:

- Variable `p` in a 5-line local helper needs no separate project; `p` meaning "percentage" across 12 billing paths after causing `20` vs `0.2` confusion is a risk worth fixing.
- A `for` loop and `stream()` yielding identical behavior and similar performance: follow existing project conventions and team readability rather than mass-converting for personal taste.
- A long conditional block with tests and zero churn may not be urgent; one edited weekly that misses branches and lacks boundary tests warrants a refactor assessment.
- Automated formatters cut bike-shedding cheaply without needing elaborate ROI spreadsheets per space, yet never bundle repo-wide reformatting into functional PRs.

The helpful test is **clarity for readers and real workflow risk**, not which style the author prefers.

### Short Technical Decision Record Template

Major decisions fit nicely in a PR description, issue, or ADR (*Architecture Decision Record*). Example:

```text
Problem:
  Adding a pricing policy requires editing two equivalent flows;
  one divergence incident already occurred.

Evidence:
  Last three PRs edited both places; one post-deploy hotfix;
  current tests do not verify consistency across both results.

Options:
  A. Keep as-is and increase manual review.
  B. Extract tested TierPricing shared by both flows.
  C. Rewrite the entire pricing module.

Recommended decision:
  B, after confirming checkout and preview share the same contract.

Success criteria:
  Preserve outputs and error types on confirmed cases;
  changing a discount rate edits one place;
  both flows carry regression tests.

Risks / boundaries:
  Finalized invoices must not recalculate under new rules;
  do not expand scope to payments or historical data.

Review point:
  After the next three policy changes, inspect divergence bugs,
  review duration, and team feedback.
```

The template needs no fake numbers; it helps future engineers understand **why the path was chosen**, **which conditions held**, and **when to revisit**.

## 11. Executing Improvements as Controlled Changes

Even beneficial proposals can fail if implemented too broadly or unverifiably. Debt paydown plans should prioritize:

### 11.1. Lock Down Behavior to Protect

Create or confirm tests for:

- Common valid paths.
- Boundary values and invalid inputs.
- External service errors, timeouts, and indeterminate states if relevant.
- Public contracts (APIs, schemas, exceptions, or error messages clients rely on).
- Data invariants under concurrent requests.

Not **all old behavior must stay**. If old behavior is a bug, secure confirmed bug-fix requirements and tests showing **the right new behavior**. Separating those goals shows reviewers what is structural vs. product change.

### 11.2. Keep Changes in Small Slices

For a tightly coupled module:

1. Write characterization tests around the current boundary.
2. Wrap SDK calls in an explicit-contract adapter while preserving behavior.
3. Switch one client to the adapter and run related integration tests.
4. Migrate remaining clients in small batches.
5. Delete the legacy path only once callers are gone and related data is reconciled.

Each small slice shows **which change broke things**, lowers rollback cost, and delivers early value. When flows cannot split like that, document total risk openly rather than assuming a big swap will magically go smoothly.

### 11.3. Define Rollback by Real Side Effects

Rolling back code does not undo written data. If a change affects:

- **Schemas:** are migrations compatible with the older version during transition?
- **Payment transactions:** could retrying after rollback cause a double charge?
- **Events:** have consumers already processed emitted messages?
- **Identifiers:** can the old system read records created by the new code?
- **Caches and read models:** do they need rebuilding or convergence wait on revert?

Establish safety conditions ahead of deploy instead of scrambling during an outage.

### 11.4. Measure Afterward, Even Without Incidents

An improvement should check against committed conditions:

| Goal | Before/After Evidence to Inspect | Limitations |
| --- | --- | --- |
| Shorter policy edit time | Implementation time, edit sites, review time on similar edits | Small sample size and varying task difficulty |
| Fewer regressions | Defects in same category, targeted test failures, hotfixes | Cannot conclude bug probability is 0 |
| Better testability | Tests free of DB/network, runtime, flakiness | Fast tests do not guarantee useful assertions |
| Lower coupling | Diff scope when changing one integration, clients touching SDK | More interfaces do not prove lower coupling |
| Better performance | p95/p99, throughput, CPU/GC/I-O under comparable load | Must control data scale, cache, environment |
| Lower operational risk | Rollback readiness, runbook reliability, recovery time | Short incident-free runs do not prove absolute safety |

If benefits fail to show up, revisit the hypothesis: wrong debt targeted, insufficient fix, too few product edits to measure, or uncounted new costs. **Never keep investing merely because much was spent earlier**; sunk effort does not justify further spending.

## 12. Common Mistakes When "Paying Down Debt"

| Mistake | Consequence | Grounded Approach |
| --- | --- | --- |
| Calling all code outside personal taste debt | Bloated backlog, unclear priorities | State impact, context, and acceptance conditions |
| Rewriting everything due to "not understanding old code" | Lost hidden behavior, delayed features, hard rollback | Learn contracts via tests/docs; swap one boundary if possible |
| Relying only on code smell counts | Dashboard gaming, missing real risks | Triage findings and link to observable quality |
| Refactoring and changing business rules in one big commit | Hard to trace discrepancy causes | Separate intentional behavior edits from structural edits |
| Splitting one class into pointless pass-through layers | Longer call traces, higher comprehension cost | Split by reasons to change and useful contracts |
| Converting all code to new frameworks/syntax | Heavy migration effort, possible new ops debt | Specify current limitations the new tech actually solves |
| "Preserve 100% of old behavior blindly" | Accidentally legitimizing old bugs | Classify kept behaviors vs. bugs to fix via specs |
| Skipping tests on historical data | New code only works on clean data | Inspect, test, and intentionally migrate legacy data |
| No stop condition | "Code cleanup" drags endlessly | Define scope, success criteria, budget, review checkpoints |
| Defending a path because much was already invested | Rising costs yielding zero value | Use new evidence to adjust or halt investment |
| Failing to record intentional debt | Temporary workarounds become permanent defaults | Log bounds, owner, and review signals |

What unites these mistakes is **making implementation form the end goal**. Code quality must be judged by how well it supports critical behaviors and changes, not pattern counts, interfaces, or rewritten lines.

## 13. Practice Exercises

### Exercise 1 — Classify Proposals

Read these four statements:

1. "Convert all loops to Streams because I prefer reading them."
2. "Every payment SDK bump requires editing three business services; last month it caused timeouts on two endpoints."
3. "The encryption library vendor ended support and issued a security advisory matching our call path."
4. "A variable `x` in a small rarely edited function should become `discountFraction` while I'm editing that function."

Classify which are unsubstantiated preference, debt/risk to evaluate, and small opportunistic cleanup when touching code. For each statement, name **one piece of added information** that could flip the priority decision.

### Exercise 2 — Write Falsifiable Hypotheses

A checkout class has 900 lines and many branches. A reviewer suggests "split into 20 classes because 900 lines is bad." Turn the suggestion into two behavior-based hypotheses: e.g., multiple independent reasons to change, missing boundary tests, or regressions. For each hypothesis, pick one check that could **disprove** it.

### Exercise 3 — Targeted Refactor

Using `CheckoutQuote` and `TierPricing` from Section 6, write tests for all three customer tiers, 0, negative values, unknown tier, and `null`. Assume the real preview flow shares the policy and extract one shared rule source without changing error contracts. Explain why merely swapping `if/else` for `switch` fails to fix policy-duplication debt.

### Exercise 4 — Investment Scenario Analysis

A refactor is projected at 25 hours. Each rule change currently costs 2 extra hours due to code structure; edit counts next quarter could be 4, 12, or 20. Calculate potential hours saved across the three scenarios against initial cost. Name at least three assumptions that could break the model, and one critical risk unmeasurable in dev hours alone.

### Exercise 5 — Assess a Major Rewrite Proposal

A team wants to rewrite a 5-year-old ordering module in a new framework. The module currently handles payments, inventory, legacy invoices, and many async events. List contracts to protect, how to prove the current solution genuinely blocks new needs, and how to migrate in slices instead of all at once.

### Exercise 6 — Safe Shadow Mode

Design a comparison between old and new pricing algorithms on identical inputs without generating two orders. Distinguish running **pure calculations** in parallel from running **side-effecting payment commands** in parallel. State when rollout must stop even if match rates look very high.

### Exercise 7 — Prioritize a Debt Portfolio

A team faces three items: an EOL authentication library, stable 15-minute CI tests, and renaming hundreds of methods to match taste. With current facts, list data needed to prioritize; never rank solely by affected file counts. Create one debt record with owner, evidence, and review conditions.

### Exercise 8 — Bias-Free Style Review

A reviewer prefers `for`; the author prefers `stream()`. Both are correct with comparable performance on current data. Write a review comment focusing on project conventions, clarity, change risk, and diff scope rather than personal taste. When is standardizing via formatters or guidelines actually worthwhile?

### Exercise 9 — Write a Technical Decision

Draft a short ADR proposing pricing policy extraction: problem, evidence, at least three options (including keep as-is), expected benefits, risks and contracts to preserve, success criteria, and review point. Explain why the decision might change if pricing edit frequency drops sharply after six months.

**Self-assessment criteria:** solutions must connect **problem → evidence → hypothesized cause → lower-risk option → verification → conclusion limits**. Learners must distinguish cases requiring immediate safety/correctness fixes from improvements aimed mostly at change efficiency, and know when **not rewriting** is the responsible call.

## Takeaway

**Paying down technical debt is an investment in changeability and reliability, not a contest to write code in a favored style.** A change brings value when it solves an identified obstacle or risk at an acceptable cost and scope, backed by tests and measurements proving the outcome. When a small edit meets the goal, do not rewrite the whole module; when a legacy system truly stops fitting, plan a controlled replacement protecting critical contracts. Accepting, deferring, local fixing, or rewriting can all be right **depending on evidence and context**. The end goal stays source code that is **reliable, understandable, and easy to change**, not code that is newer or matches one person's taste.
