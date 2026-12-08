# Remediation Cost vs. Cost of Maintaining the Current Decision

## 1. Why Is "Fix Now or Keep As-Is" a Quality Decision?

A system may meet today's requirements correctly, yet every time a feature is added it requires editing multiple places, testing takes a long time, or tracing the impact of a failure is very hard. In that case, keeping the current design is not really "free": the cost shows up in future changes, deployments, and incidents.

Conversely, not every unsightly structure needs to be rewritten right away. Software scheduled for retirement may not justify a major redesign; a rarely changed legacy class with a stable contract may be safer to keep as-is with a few essential checks added.

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is to **understand the attributes that determine whether source code is reliable, understandable, and easy to change**. This lesson in the **Technical Debt** chapter focuses on both sides of a decision:

- **Remediation cost:** the resources, risk, and work required to change a technical decision that is causing friction.
- **Cost of maintaining the current decision:** the ongoing effort and risk borne if the current implementation is left unchanged.

The hard part is not asserting "technical debt is always bad," but choosing **the most beneficial action in a specific context**, grounded in evidence about expected changes, reliability, operability, and transition costs.

After this lesson, you will be able to identify sources of technical debt and their associated costs, estimate two options with explicit assumptions, avoid false precision on uncertain data, design an incremental paydown roadmap, and protect correctness with tests when refactoring.

## 2. Understanding Technical Debt Properly: Present State Creating Future Cost

**Technical debt** describes technical decisions or omissions that may deliver an immediate benefit while creating extra work, risk, or constraints for future changes or operations.

Examples:

- Copying a fee calculation rule in three places to ship quickly, forcing subsequent threshold changes to edit and synchronize all three.
- Not setting up tests for important edge cases, forcing every refactor to rely on manual verification or risk regressions.
- Letting business code read the database and partner SDKs directly, making vendor switching difficult.
- Keeping an old schema because multiple client versions still use it, even though a new schema is clearer.
- Writing a class that handles too many responsibilities to hit a deadline, making later bugs hard to isolate.

However, **not every piece of old, long, minimally abstracted, or stylistically different code is technical debt**. A simple design serving a small requirement does not automatically become debt just because it lacks interfaces or patterns. A limitation is only debt worth addressing when there is a **concrete mechanism** that increases cost or risk compared to a suitable alternative.

### 2.1. Intentional Debt and Unintended Debt

| Source | Example | Points to Note |
| --- | --- | --- |
| **Intentional trade-off** | Accepting a temporary filter implementation to test the market in time | Record assumptions, review deadline, and risk limits |
| **Initial lack of knowledge** | Discovering only after real data arrives that storage cannot meet load | Not necessarily anyone "doing wrong"; understanding has evolved |
| **Context shift** | Designed for one partner, now must support many partners | New costs arise from expanded requirements |
| **Accumulated lack of maintenance** | Dependencies, contract tests, and docs are not updated | Risk grows as the gap with the current system widens |
| **Technical defect** | Unfixed race condition or data loss bug | If violating an important contract, fixing may be a current obligation—do not delay just by "waiting to pay debt" |

Technical debt is a **decision-making model**, not a label for blaming earlier developers. Evaluate a decision under the information and constraints available when it was made, and determine whether those conditions still hold.

### 2.2. Distinguishing Debt from Harm-Causing Bugs

A shipping fee rule calculated incorrectly right at the threshold is a **bug to verify and fix based on impact**. Having that rule copied in multiple places—making bug fixes hard and error-prone—is a form of technical debt. The two issues are related but not identical:

- **Fixing a bug** restores promised behavior.
- **Paying down technical debt** reduces the cost or risk of subsequent changes and operations.

Both may be needed, but keep them distinct in plans and tests so it is clear which change fixes behavior and which only restructures code.

## 3. Principal, Interest, and Opportunity Cost

The financial metaphor is helpful when used carefully:

- **Principal** (metaphorical): the effort needed to fix the structure, add tests, or migrate data that the earlier decision omitted.
- **Interest** (metaphorical): the **extra** effort or risk incurred by continuing to work with the current design compared to a more suitable structure.
- **Opportunity cost:** the value of work that could have been completed if time were not spent dealing with the effects of debt.

Hypothetical example: every time the shipping fee policy changes, the team must update three copies of code, run multiple manual test steps, and resolve discrepancies across places. That repeated work is part of the "interest" of the current design. Creating a shared, tested policy is part of the "principal" spent to lower future costs.

**Not all maintenance time is debt interest.** Any business change has legitimate costs, even in high-quality code. When estimating, look for the **incremental portion caused by the current design**, rather than counting all development cost as debt.

### 3.1. Debt Does Not Necessarily "Accrue Interest" Steadily

Unlike a loan with a repayment schedule and fixed interest rate, technical debt can:

- **Incur almost no cost** when the software rarely changes.
- **Spike sharply** when a new requirement hits the exact constrained area.
- **Grow via interactions** as more modules depend on the old structure.
- **Lose significance** if the feature is removed or the product pivots.
- **Become urgent** when a severe bug, vulnerability, or compatibility standard change appears.

Therefore, do not assign an "interest rate of 20% per quarter" as fact merely because code is old. Forecast the **mechanism generating cost**, change frequency, and level of uncertainty.

### 3.2. Costs Appear in Many Places

| Where It Occurs | Cost Example | How to Find Evidence |
| --- | --- | --- |
| Development | Editing 4 modules for one rule | PR history, number of edit locations |
| Testing | Complex fixture setup, missing regression tests | CI duration, manual test cases, regression bugs |
| Review | Reviewers must trace too many layers or hidden states | Review time, recurring comments |
| Deployment | Having to upgrade multiple services together | Rollout time, contract changes |
| Operations | Missing logs, hard reconciliation, manual recovery | Incident reports, time to detect/recover |
| Integration | Locked into old SDK or schema | Adapter count, dependency points, conversion effort |
| Security | Outdated versions hard to upgrade | Dependency reports, patching difficulty |
| Opportunity | Delaying valuable features or reliability improvements | List of delayed items with clear causes |

These items should not be mechanically summed if they overlap. For example, time spent resolving an incident already counted under operations should not be double-counted in full under "development effort."

## 4. Remediation Cost Involves More Than Lines to Edit

A refactor that looks simple in an editor can trigger work across system boundaries.

| Remediation Cost Component | Questions to Ask |
| --- | --- |
| **Understanding current state** | Are all business branches, historical data, and active callers known? |
| **Target design** | Which boundaries need changing, which contracts must hold, which abstractions genuinely help? |
| **Behavior protection** | Which unit, contract, integration, and regression tests are needed before editing? |
| **Code changes** | How many places must change, and how many modules are affected? |
| **Data migration** | Is backfill, schema migration, reconciliation, or legacy data support required? |
| **Compatibility** | Do public APIs, mobile clients, background jobs, or third parties still use the old way? |
| **Rollout** | Are canary, feature flags, parallel runs, monitoring, or rollback needed? |
| **Training and docs** | Does the team need to change API call patterns, runbooks, or design conventions? |
| **Transition risk** | What bugs, data loss, or outages could the fix introduce? |
| **Post-release work** | Are reconciliation, data cleanup, and removing legacy parts needed? |

**Remediation cost is not synonymous with the cost of writing new code.** A Java rename may take a few minutes, but if the name belongs to a public API used by multiple client versions, migration and compatibility costs are the substantial part.

### 4.1. Must Account for the Cost of Verifying Correctness

Some technical debt persists for a long time because few people understand all legacy behaviors. Replacing everything with a "clean" implementation does not by itself prove contracts are preserved.

In systems involving data or money, consider:

- Regression tests for confirmed behavior.
- Contract tests for old and new callers.
- Integration tests for databases, transactions, and adapters.
- Checking historical data, missing-field cases, and schema versions.
- Failure, timeout, retry, and recovery scenarios.
- Post-deployment monitoring to confirm no business discrepancies.

Skipping these steps can make **debt paydown estimates look cheaper**, while shifting the cost into production risk.

### 4.2. Do Not Bundle Every Desired Improvement into One Paydown Effort

A single PR that changes the entire architecture, updates pricing rules, alters the schema, and upgrades the framework will be very hard to diagnose if it fails. Separate clearly:

1. Protect behavior with tests.
2. Isolate dependencies and establish boundaries.
3. Migrate callers gradually.
4. Delete old structures once confirmed unused.
5. Implement new business changes under clear contracts.

An incremental roadmap may add some short-term deployment overhead, but it lowers **transition risk and rollback cost**.

## 5. What Is the Cost of Maintaining the Current Decision?

If the code stays as-is today, the future still carries legitimate costs for bug fixes, new features, and operations. What must be evaluated is the **incremental cost caused by the current structure**.

### 5.1. Per-Change Cost

Suppose a policy appears in three services. When the business changes a threshold, the team must:

1. Locate all duplicated logic sites.
2. Update the condition at each site.
3. Check whether each site uses pre-tax or post-tax totals.
4. Write or update separate tests.
5. Deploy and monitor multiple components.

If one site is missed, the product may return inconsistent results. Every new change pays a **coordination surcharge** due to the missing shared boundary.

### 5.2. Risk Cost of Not Changing

An un-updated dependency can raise security risk; missing transaction tests can impede refactoring; a manual reconciliation path can prolong incidents. Cost here comprises **likelihood** and **impact if it occurs**, though both are often hard to estimate accurately.

Do not present a scientific-looking risk figure without data. You can use qualitative bands (**low/medium/high**), worst-case scenarios, and action triggers.

### 5.3. Option Cost (Lock-in)

An old library or API can block updating the JDK, switching databases, or adopting a better CI workflow. When no change is needed yet, the cost is nearly invisible; once demand arises, switching costs suddenly surface. Record **which dependency is locking options** and which expected changes could turn this cost real.

### 5.4. Cost of Lacking Evidence

Without contract tests and metrics, teams may need more manual review per release or hesitate to adjust structures. This is the cost of **uncertainty**; adding suitable tests and observability can pay off even before a major refactor.

## 6. Comparing Two Paths Over a Specific Time Horizon

Instead of asking "is refactoring good?", ask:

> Over the time horizon we genuinely care about, what are the costs and risks of keeping the current design compared to the costs and risks after changing it?

A simple model:

\[
C_{\text{keep}}(H)
= \sum_{t=1}^{H} \left(M_{\text{old},t}+R_{\text{old},t}\right)
\]

\[
C_{\text{change}}(H)
= C_{\text{remediate}}+
\sum_{t=1}^{H}\left(M_{\text{new},t}+R_{\text{new},t}\right)
\]

Where:

- \(H\): decision horizon (months/quarters or release count).
- \(M\): expected change and maintenance cost.
- \(R\): expected cost of risks that can be credibly estimated; if data is insufficient, note separately instead of fabricating exact numbers.
- \(C_{\text{remediate}}\): one-time cost to design, test, migrate, and roll out, including assessed transition risk.

The model can be extended for time value of money or demand uncertainty. In many engineering discussions, **a table of person-hour ranges alongside unmonetized risks** is more useful than a present-value calculation built on unfounded assumptions.

### 6.1. Hypothetical Example: Should Shipping Fee Rules Be Consolidated?

The team estimates:

- One-time paydown to build a shared policy, test it, and migrate callers: **40 hours**.
- Current maintenance effort due to duplicated logic and manual checks: **12 hours/month**.
- After consolidating policy and adding tests: **4 hours/month**.
- Expected savings: **8 hours/month**.
- Decision horizon: **9 months**.

If those assumptions hold:

\[
\text{Break-even point}\approx 40/8=5\text{ months}
\]

\[
\text{Gross savings in 9 months}=8\times9=72\text{ hours}
\]

\[
\text{Estimated net benefit}=72-40=32\text{ hours}
\]

**This is purely an illustrative scenario, not measurements from a real project.** Incident costs, release freezes, or transition risks have not been converted into person-hours. If policy edits decrease or the feature is retired before 5 months, expected benefits may not materialize.

### 6.2. Sensitivity Checks, Not Just One Nice Number

Keep remediation cost at 40 hours, but vary assumptions about monthly effort saved and remaining lifetime:

| Assumption Scenario | Monthly Savings | Remaining Lifetime | Gross Savings | Net vs. 40 Hours |
| --- | ---: | ---: | ---: | ---: |
| Few changes, early retirement | 3 hours | 6 months | 18 hours | **-22 hours** |
| Baseline | 8 hours | 9 months | 72 hours | **+32 hours** |
| Frequent changes | 12 hours | 9 months | 108 hours | **+68 hours** |

The table shows that **the same solution can be worth or not worth investing in depending on context**. When forecasts are uncertain, gather more evidence or start with small reversible steps.

### 6.3. Do Not Convert Every Risk into Person-Hours

If debt involves data leaks, double charging, or inability to recover after a power outage, a calculation of "refactor hours vs. monthly fix hours" can miss unacceptable consequences. For critical invariants, establish **mandatory safety thresholds** before using cost models to sequence work.

## 7. Gathering Cost Evidence Instead of Guessing from Gut Feeling

A common risk in managing technical debt is pricing based on subjective annoyance. Developer intuition remains helpful for spotting areas to inspect, but investment decisions should connect to observable events.

| Data Source | What It Tells You | Limitations |
| --- | --- | --- |
| PR history | Number of places edited, how often the same policy changes | Large PRs may stem from business scope, not just debt |
| Change lead/implementation time | Actual work during similar changes | Must separate review wait, org dependencies, and coding time |
| Bugs and incidents | Regressions, damages, diagnosis time | Some bugs go undetected or unlogged |
| Build/CI | How long test suites take, where flakiness occurs | Slow CI can also be infrastructure, not just code |
| Dependency graph | Modules or callers relying on old boundaries | Many dependencies are not automatically inappropriate |
| Manual operations count | Deployments, reconciliations, recoveries needing human action | Must distinguish required steps from design gaps |
| Tracing/metrics | Code areas or dependencies causing impactful bottlenecks | Only measures instrumented scope |
| Technical review | Which concepts make changes hard to understand | Must cite concrete change paths |

### 7.1. State Assumptions and Confidence Clearly

Example debt record:

```text
Issue:
  Shipping fee rule is copied in checkout and batch export.

Observed consequences:
  Two recent threshold changes required editing both places;
  one mismatch occurred right at the threshold.

Expected:
  Upcoming policy change under a new contract.
  Confidence: medium; exact count of future changes unconfirmed.

Approach:
  Consolidate shared policy; keep compatibility facade for legacy callers.

Remediation cost:
  Needs estimation across discovery, tests, migration, and rollout.

Cost of keeping as-is:
  Must edit multiple places each time; risk of missing boundary tests.

Review trigger:
  When a new requirement arrives, a new incident occurs, or after the scheduled review milestone.

Evidence:
  Link actual project PRs/incidents/tests when available.
```

The lines above describe an **example record**, not verified history from a learner's repository. In real projects, never invent ticket IDs, incident counts, or person-hours.

### 7.2. Do Not Equate Ease of Measurement with Importance

A formatting change may count in thousands of lines; fixing a rare race condition may change only a few lines yet protect vital data. Use metrics to help locate issues, without making "deleting many lines of debt" the sole goal.

## 8. Java Example: The Cost of a Duplicated Rule

Suppose both **online checkout** and the **invoice export job** must apply a hypothetical policy:

- Merchandise subtotal uses the same currency and is non-negative.
- **From 200.00 and above**, standard shipping is free.
- Below that threshold, the fee is **30.00**.
- Results must be identical across both processing paths.

### 8.1. Current Design: Two Copies Prone to Drift

Illustrative code:

```java
// In CheckoutService:
BigDecimal fee = subtotal.compareTo(new BigDecimal("200.00")) >= 0
        ? BigDecimal.ZERO
        : new BigDecimal("30.00");

// In InvoiceExportJob:
BigDecimal fee = subtotal.compareTo(new BigDecimal("200.00")) > 0
        ? BigDecimal.ZERO
        : new BigDecimal("30.00");
```

The two snippets look nearly identical, differing by one `=` character. At exact subtotal `200.00`, checkout returns a fee of 0 while the invoice export job returns 30.00. This is a **consistency bug** as well as an example of debt caused by duplicated business logic.

Merely changing `>` to `>=` in the job resolves the current bug, but the cost on every future threshold change remains. Consolidating all calculations into a shared policy can reduce divergence risk—provided you verify both callers actually share the **same contract**.

**Do not merge just because code looks alike.** If checkout evaluates pre-tax subtotal while invoicing evaluates post-tax total under a different policy, the two snippets may represent **two different rules**. Before refactoring, confirm data source, currency, rounding, and threshold conditions.

### 8.2. Target Design: A Policy with Clear Responsibility

Place the following Java 17+ code in `StandardShippingFeePolicy.java`:

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class StandardShippingFeePolicy {
    private final BigDecimal freeThreshold;
    private final BigDecimal standardFee;

    public StandardShippingFeePolicy(
            BigDecimal freeThreshold,
            BigDecimal standardFee) {
        this.freeThreshold = requireNonNegative(
                freeThreshold, "freeThreshold");
        this.standardFee = requireNonNegative(
                standardFee, "standardFee");
    }

    public BigDecimal calculate(BigDecimal merchandiseSubtotal) {
        requireNonNegative(merchandiseSubtotal, "merchandiseSubtotal");

        // Confirmed rule includes values equal to the threshold.
        if (merchandiseSubtotal.compareTo(freeThreshold) >= 0) {
            return BigDecimal.ZERO;
        }
        return standardFee;
    }

    private static BigDecimal requireNonNegative(
            BigDecimal amount, String fieldName) {
        Objects.requireNonNull(amount, fieldName);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                    fieldName + " must not be negative");
        }
        return amount;
    }
}
```

This class has several important traits:

1. **Clear contract:** the fee depends on `merchandiseSubtotal` and two validated configuration values.
2. **No hidden I/O:** calculation needs no database, network, or clock.
3. **One place defining the boundary condition:** callers do not have to remember `>=` themselves.
4. **Independently testable:** requires no mocks or policy framework.
5. **Simple enough:** does not add strategy/factory abstractions when only one real policy exists.

The example assumes data is already normalized for currency, tax, and scale at another boundary. If the policy depends on multiple currencies or rounding rules, add an appropriate domain model rather than using a lone `BigDecimal` to pretend all monetary invariants are protected.

### 8.3. Keeping the Legacy API During Transition

If many callers still depend on a public method name, the old API can **delegate** to the new policy instead of being deleted immediately. Place in `LegacyShippingFees.java`:

```java
import java.math.BigDecimal;

public final class LegacyShippingFees {
    private static final StandardShippingFeePolicy POLICY =
            new StandardShippingFeePolicy(
                    new BigDecimal("200.00"),
                    new BigDecimal("30.00"));

    private LegacyShippingFees() {}

    /**
     * Legacy contract still supported while migrating callers.
     * New callers should use the policy directly at an appropriate boundary.
     */
    @Deprecated(since = "2.0")
    public static BigDecimal calculateStandardFee(
            BigDecimal merchandiseSubtotal) {
        return POLICY.calculate(merchandiseSubtotal);
    }
}
```

This is a **transition facade**. It lets callers continue using the same name, parameter, and return type while behavior is consolidated in one source. Note the distinctions:

- If the legacy API originally had buggy behavior right at the threshold, the fix **intentionally** changes that behavior to match the confirmed contract. This is not a semantics-preserving "pure refactor."
- `@Deprecated` only warns and documents the migration intent; it does not automatically schedule removal of the old method.
- **Source/binary/API compatibility** also depends on how libraries are distributed, public API surface, and already-compiled callers. Keeping signatures usually lowers risk but does not replace checking actual callers.
- After migrating, verify no remaining place recalculates the threshold condition with another copy.

### 8.4. Unit Tests for Behavior and Migration Path

JUnit 5 example in `StandardShippingFeePolicyTest.java`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class StandardShippingFeePolicyTest {
    private final StandardShippingFeePolicy policy =
            new StandardShippingFeePolicy(
                    new BigDecimal("200.00"),
                    new BigDecimal("30.00"));

    @Test
    void chargesFeeJustBelowThreshold() {
        BigDecimal actual = policy.calculate(
                new BigDecimal("199.99"));

        assertEquals(0, actual.compareTo(new BigDecimal("30.00")));
    }

    @Test
    void makesFeeZeroAtExactThreshold() {
        BigDecimal actual = policy.calculate(
                new BigDecimal("200.00"));

        assertEquals(0, actual.compareTo(BigDecimal.ZERO));
    }

    @Test
    void makesFeeZeroAboveThreshold() {
        BigDecimal actual = policy.calculate(
                new BigDecimal("200.01"));

        assertEquals(0, actual.compareTo(BigDecimal.ZERO));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.calculate(new BigDecimal("-0.01")));
    }

    @Test
    void keepsOldFacadeConsistentWithPolicy() {
        var subtotal = new BigDecimal("200.00");

        BigDecimal viaPolicy = policy.calculate(subtotal);
        BigDecimal viaFacade =
                LegacyShippingFees.calculateStandardFee(subtotal);

        assertEquals(0, viaPolicy.compareTo(viaFacade));
    }
}
```

These tests verify boundary cases and guard the facade at a critical value. In a real project, add **caller contract/integration tests** to confirm data and monetary representations match. If the team identifies legacy callers relying on `BigDecimal` scale or a specific JSON format, test that too, because `compareTo` checks only **numerical value**, not scale like `equals`.

The test suite above **has not been run in this document** and does not by itself prove reductions in person-hours or incident counts. It illustrates the kind of technical evidence required for a safe debt paydown.

## 9. Incremental Paydown Roadmap and Risk Limits

A full rewrite often increases remediation cost and transition risk. With the shipping fee rule example, you can proceed step by step:

1. **Confirm the shared contract:** clarify pre/post-tax subtotal, currency, threshold conditions, and legacy data.
2. **Create characterization tests for legacy and business-correct behavior:** clearly mark which tests describe confirmed bugs and which guard compatibility.
3. **Extract a pure policy:** keep databases, HTTP, or unrelated services out of fee calculation logic.
4. **Migrate one caller first:** use a facade/delegation or adapter to preserve needed contracts.
5. **Compare outputs in a test environment:** choose datasets with values below/at/above the threshold and historical cases.
6. **Migrate remaining callers:** remove duplicated logic after corresponding tests pass.
7. **Observe post-rollout:** watch fee mismatch rates, exceptions, invoice data, and rollback readiness.
8. **Clean up legacy parts:** delete the facade only after confirming no supported caller still needs it.

```mermaid
flowchart TD
    A[Identify debt and callers] --> B[Confirm contract and historical data]
    B --> C[Write boundary protection tests]
    C --> D[Extract shared policy]
    D --> E[Migrate callers one by one via facade/adapter]
    E --> F{Tests and data reconciliation pass?}
    F -->|No| G[Fix discrepancies or roll back small scope]
    G --> E
    F -->|Yes| H[Migrate remaining callers]
    H --> I[Observe production]
    I --> J[Remove duplicates and old API when safe]
```

Proceeding incrementally has a **temporary integration cost**, because for a while both the facade and the new policy coexist. However, it allows gradual verification, lowers the likelihood of rolling back a massive change, and keeps business work moving during paydown.

### 9.1. Avoid "Paying Debt" by Changing Everything at Once

If the same PR also changes the free threshold from 200.00 to 250.00, switches currencies, and swaps the HTTP framework, verifying outcomes becomes hard. Separate changes to **business behavior**, **code structure**, and **infrastructure** when possible, since each group has its own evidence sources and rollback strategy.

## 10. When Should You Keep Debt or Reduce Interest Instead of Paying It All Off?

Not all debt needs to be "paid off in full" right away. Intermediate options exist:

| Option | When It Fits | Notes |
| --- | --- | --- |
| **Keep, record, and monitor** | Stable code, rarely changed, low risk | Must have review conditions; avoid unowned debt |
| **Add tests around old code** | Behavior poorly understood, rewriting is risky | Tests do not lower coupling on their own, but lower change risk |
| **Create adapter/facade** | Legacy API still has callers, need gradual implementation change | Adds a temporary layer; needs a cleanup plan |
| **Extract a small policy** | Business rule is copied and changes often | Confirm it is the same rule; do not merge wrongly |
| **Isolate risk zone** | Old dependency hard to upgrade or unstable infra | Design boundaries and contract tests |
| **Change piecewise along natural changes** | Area edited frequently | Avoid out-of-scope "opportunistic refactors" causing regressions |
| **Full replacement** | Platform no longer meets needs and migration path is controlled | Must account for compatibility, data, and large transition risk |
| **Deprecate / remove feature** | Business value ended or an alternative exists | Needs plan for data, callers, and legal retention if applicable |

Sometimes the best way to lower maintenance cost is to **shrink the scope of the system that needs maintaining**, rather than reworking an ever-larger old structure. Feature removal, however, must rest on current demand and obligations, not merely because the code is hard to edit.

### 10.1. A Debt Item Can Be an Acceptable Choice

A two-week demo that handles no real data and can be easily deleted does not necessarily need full extensible architectural layers. YAGNI and KISS prevent paying upfront for unsubstantiated variations.

The key condition is **never trading away mandatory guarantees**—especially security, correctness, zero data loss, and real-user contracts—just by calling a solution "temporary."

### 10.2. Re-evaluate When the Environment Shifts

A sound early-stage decision can become debt when:

- Change frequency rises sharply.
- New callers or external integrations appear.
- Multiple versions must run concurrently.
- Legal and security requirements change.
- Incident/reconciliation costs increase.
- Old structures become incompatible with supported JDK versions or infrastructure.

Re-evaluating a decision is not admitting it was wrong back then; it is a normal response to new information.

## 11. Prioritize Technical Debt by Value and Risk, Not Annoyance

When multiple debt items exist, the team must decide which to tackle first. A pragmatic evaluation table:

| Criterion | Question |
| --- | --- |
| **User impact** | Does it cause bugs, performance degradation, or major outages? |
| **Mandatory nature** | Are there security, compliance, or data-consistency requirements needing immediate fulfillment? |
| **Change frequency** | How often does the team touch this code area? |
| **Per-edit surcharge** | How much extra time, risk, and coordination does it add? |
| **Blast radius** | How many callers and modules depend on the current structure? |
| **Ability to de-risk incrementally** | Can tests, adapters, or constraints be added first? |
| **Transition cost** | Are data migrations, public APIs, or complex rollouts involved? |
| **Remaining lifetime** | How long will the feature survive; is there a replacement plan? |
| **Evidence** | Observed numbers/incidents or just predictions? |
| **Reversibility** | If the decision is wrong, can we roll back or pivot easily? |

Items can be grouped for discussion:

1. **Severe risks needing action:** data bugs, security issues, or scenarios with unacceptable consequences.
2. **Debt blocking frequent work:** repeated edits and recurring bugs in a constantly changing area.
3. **Debt with clear economic return:** cost reductions likely exceed transition costs over the remaining lifetime.
4. **Debt to monitor:** low impact, infrequent changes, high fix cost, or insufficient evidence so far.
5. **Debt that disappears on feature retirement:** confirm the deprecation plan before major investment.

Do not turn these groupings into automated scores that replace the judgment of accountable engineers. A rare data vulnerability can take top priority even if its "person-hour ROI" looks lower than routine code cleanup.

### 11.1. Pick Small Items with Repeated Impact

A 4-hour improvement saving 1 hour on every PR in a weekly-edited area can deliver clear returns. A 6-month rewrite that only improves naming without reducing risk or change scope may be unjustified.

The crux is **real benefit in active workflows**, not the grandeur of a new abstraction.

## 12. Mistakes When Estimating Paydown and Maintenance Costs

### 12.1. Counting Only Time to Write New Code

Omitting testing, migration, and deployment underestimates `C_{\text{remediate}}`. Consequently, "small refactors" drag on when dozens of callers or legacy data are discovered late.

### 12.2. Attributing All Maintenance Effort to Debt

Every product needs bug fixes and feature additions. Counting all 12 hours/month as "debt interest" when the new policy still takes 4 hours/month exaggerates benefits. Compare the **incremental difference** between the two options.

### 12.3. Relying on a Single Forecast

If you assume a product has three years left when it actually retires after one quarter, the decision changes drastically. Use low-change, baseline, and high-change scenarios alongside lifetime assumptions.

### 12.4. Confusing Past Cost with Future Cost

A system that cost thousands of hours to build does not have to be preserved at all costs. **Sunk costs** are already spent and unrecoverable; today's decision should rely on costs, benefits, and risks **from this point forward**. Conversely, do not treat all lessons and accumulated data from the old system as worthless during a transition.

### 12.5. Refactoring for Scores or Aesthetics

Lowering line count, class count, or cognitive complexity can help, yet does not prove maintenance savings. If after refactoring readers must search more places or tests become brittle, you may have merely changed the shape of the debt.

### 12.6. Adding Abstractions That Increase Cost

A simple rule gets turned into `AbstractRuleFactory`, `RuleRegistry`, and `StrategyProvider` despite having only one calculation. Without solving real dependencies or needs, the system takes on extra contracts, configuration, and diagnostic points. "Paying debt" can **create new debt**.

### 12.7. Ignoring Existing Consumers of Old APIs

Changing types, altering null semantics, deleting JSON fields, or bumping database versions without accounting for legacy clients can cause outages. Verify compatibility and parallel support windows.

### 12.8. Turning Projected Savings into Measured Results

"Expected savings of 8 hours/month" is a hypothesis. After execution, re-measure edit counts, review effort, test stability, and incidents. Do not report benefits as facts simply because the plan was approved.

## 13. Evaluating Effectiveness After Addressing Technical Debt

A good decision does not end when the PR is merged. The team should check whether initial predictions became real outcomes.

| Investment Hypothesis | Post-Deployment Evidence | Limits to Conclusions |
| --- | --- | --- |
| One place to edit policy reduces divergence | Callers use the same policy; threshold tests pass together | Does not prove all business bugs vanish |
| Policy changes become faster | Time from request to release on similar edits | Also affected by reviewers, requirement difficulty |
| Regression incidents drop | Incident history by bug category | Sample size may be small and load conditions vary |
| System becomes easier to test | Boundary tests, fixture setup time, CI stability | Test count does not equal test strength |
| Deployments become safer | Contract tests, canary, rollback rate, and data discrepancies | Must compare same release type and impact |
| Lower operational cost | Reconciliation effort, manual interventions, infra cost | Must check for load changes and service pricing |

A helpful practice is to **write down the hypothesis before editing** and **review after several real changes**, rather than demanding conclusions one day after deploy. If benefits fail to appear, investigate why: wrong debt chosen, overly high expectations, incomplete migration, or wrong metric.

### 13.1. What Does "Debt Paid Off" Mean?

Not simply "added a new class." In the shipping fee example, completion conditions might include:

- Shared policy confirmed by the business owner.
- Key callers consistently use the policy or facade.
- Tests below, at, and above the threshold pass in a configured real-like environment.
- No drift-prone rule copies remain within the agreed scope.
- Old APIs remain supported if required; removal plan is clear.
- Relevant monitoring/reconciliation shows no new discrepancies.
- Maintenance effort is re-observed on subsequent changes.

If a critical job still uses old code, declaring the debt fully paid may be premature.

## 14. A Technical Debt Decision Record Template

When proposing debt paydown in a review or sprint planning, write enough for others to evaluate without guessing:

```text
DECISION TITLE
  Consolidate duplicated standard shipping fee policy.

SPECIFIC ISSUE
  Two processing paths may use inconsistent thresholds;
  changes require editing and verifying multiple places.

CURRENT EVIDENCE
  [Verified PRs, incidents, test cases, callers, and edit counts].

OPTION A: KEEP AS-IS
  Extra cost per change: [estimate + source].
  Risks: [divergence, hard verification, potential impact].
  Review triggers: [business change, incident].

OPTION B: REMEDIATE
  Approach: [shared policy + transition facade].
  Costs: [discovery, coding, tests, migration, rollout].
  Transition risks: [compatibility, data, rollback].

ASSUMPTIONS
  Remaining lifetime: [range and confidence].
  Future change count: [range].
  Unquantifiable limits: [state explicitly].

GUARDRAILS
  [Do not alter boundary values, do not corrupt invoices].
  [Contract/integration tests, rollout, rollback].

DECISION
  [Do now / incremental steps / conditional deferral / deprecate].
  Rationale based on evidence and risk.

POST-CHANGE EVALUATION
  [Metrics and events to review; owner].
```

Brackets indicate information to be filled **from the actual project**. Never invent hours, test results, or incident IDs and present them as facts.

## 15. Checklist When Reviewing "Pay Down vs. Maintain" Decisions

1. **Is the problem real?** Does the debt create specific extra cost or risk, or is it merely a design preference difference?
2. **What is the interest mechanism?** What extra steps must each change take, and which sites can drift apart?
3. **Which contracts must not break?** Boundary values, historical data, APIs, time, currency, concurrency?
4. **Have current bugs been separated from the bug-inducing structure?** Which item needs an immediate fix, and which is an investment against recurrence?
5. **Does remediation cost include tests/migration/rollout?** Are you counting only coding time?
6. **Is the cost of keeping as-is only the incremental part?** Are you accidentally counting normal maintenance?
7. **Are there multiple future scenarios?** If changes are few or retirement is soon, does the decision change?
8. **Are there risks that should not be traded for person-hours?** Do security, financial loss, data loss, and correctness have guardrails?
9. **Is there a smaller option?** Adding tests, adapters, constraints, or isolating boundaries before rewriting?
10. **Does migration protect compatibility?** Legacy callers, schemas, APIs, running versions, and rollback plans?
11. **Do tests guard behavior rather than structure?** Boundary cases, legacy data, and real interactions where needed?
12. **Do we know when it is done?** Where has debt been reduced, and which dependencies remain unmigrated?
13. **Who reviews when context changes?** Are ownership and trigger signals clear enough?
14. **Will we measure afterward?** How will hours, edit counts, incidents, and rollout safety be compared against the hypothesis?

## 16. Case Exercises

### Exercise 1 — A Refactor with a Break-Even Period

An old policy costs the team an extra 6 hours per month. Paying down the debt takes 30 hours, excluding transition risk. Determine the ideal break-even time, then analyze two scenarios: the feature lasts 3 months vs. 12 months. Name at least three costs or risks omitted from the calculation.

### Exercise 2 — Duplicated Code, but Is It the Same Rule?

Checkout and the invoice generation job both compare shipping fees against a threshold. One uses pre-tax price, the other uses post-tax price. Describe how to verify the contract before consolidating, what tests are needed, and the consequences of extracting a shared function just because the code looks similar.

### Exercise 3 — Rarely Changed Code with a Security Issue

An old library is called once a month and almost never changes. The team wants to keep it because "debt interest is low," but that version contains an exploitable vulnerability via untrusted input. Distinguish mandatory risk protection decisions from person-hour break-even math; propose short-term actions and a safe upgrade plan.

### Exercise 4 — Underestimated Migration Cost

An old API returns `null` when not found; the new API returns `Optional<Order>`. The proposer estimates only 2 hours to change Java code, yet many compiled clients and background jobs need parallel support. List the costs of source/binary/API compatibility, tests, rollout, and removal conditions for the old API.

### Exercise 5 — Technical Debt or Just Simple Design?

A 40-line utility has only one caller, rarely changes, and uses no DI framework. Someone wants to create 5 interfaces and a factory because it "lacks clean architecture." Identify the evidence needed to call this debt, weigh the cost of added abstractions against actual benefit, and relate to KISS/YAGNI.

### Exercise 6 — Paying Debt to Reduce Regression Bugs

A module lacks regression tests for a boundary bug that has happened twice. Every bug fix requires days of manual testing. Compare "rewriting the entire module" with "writing boundary tests and extracting a small policy," and identify what to measure after several changes.

### Exercise 7 — Debt That Might Disappear When a Feature Retires

A partner integration is old and hard to edit, but the partner contract ends in three months. Propose scenarios: keep and isolate, partially pay down to reduce incidents, or fully replace. Identify what factors would reverse the choice.

### Exercise 8 — After Refactoring, Metrics Look Better but Real Productivity Drops

A team reduces average complexity scores by splitting a class into many intermediate layers. Afterward, files edited per change rise from 2 to 9 and review time lengthens. Evaluate whether debt was paid down or just reshaped, and propose follow-up comparison evidence.

### Exercise 9 — Do Not Double-Count Incident Costs

A debt report counts 20 hours of incident remediation under operations and counts those same 20 hours again under development. Fix the tracking method, distinguish person-hours from business damage, and explain how to report cost ranges when probability data is lacking.

For each exercise, structure your answer as: **current state → cost-generating mechanism → alternatives → costs/risks → evidence to gather → decision and review conditions**.

## 17. Takeaways

- **Technical debt is incremental cost and risk from current decisions**, not a label for all old code or stylistic differences.
- **Remediation cost has many components:** understanding behavior, design, coding, testing, migration, compatibility, rollout, and post-release checks.
- **Cost of keeping as-is is not all maintenance:** look for the incremental part caused by the current structure and the mechanism repeating that cost.
- **"Interest" is not fixed:** it depends on change frequency, risk level, caller count, and remaining system lifetime.
- **Compare over a meaningful horizon:** a refactor may pay off if used long-term and changed often, but not if the feature is retiring soon.
- **Estimates need scenarios and uncertainty:** never turn unverified person-hours or incident probabilities into hard numbers.
- **Correctness and safety are guardrails:** data loss, security, double charges, or broken contracts should not be treated as minor details in ROI math.
- **Incremental paydown lowers risk:** tests, adapters/facades, controlled migrations, and cleaning up old paths when safe.
- **Keeping as-is is sometimes the right call:** when cost is low, risk is acceptable, remaining lifetime is short, or evidence for change is lacking.
- **Results must be re-measured:** confirm improvement only when subsequent edits or operations genuinely lower cost or risk.
- **Good choices should be easy to explain:** future engineers should know why debt was kept or paid, which assumptions applied, and when to re-evaluate.

Managing technical debt is not a contest to delete old code or achieve the highest quality score. It is about making **verifiable decisions on cost, risk, and future changeability**. Understanding both the **cost to fix** and the **cost of living with the current structure** enables teams to invest in the right places, protect critical behavior, and keep source code **reliable, understandable, and easy to change**.
