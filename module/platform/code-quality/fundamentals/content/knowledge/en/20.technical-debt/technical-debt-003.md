# Intentional Debt, Unintended Debt, and Shifting Context

> **Chapter:** Technical Debt  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the attributes that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **technical debt** in terms of change, testing, operational costs, or risks arising from a design decision compared to a more suitable alternative in the current context.
2. Distinguish **intentional debt**, **unintended debt**, and **debt emerging from shifting context**, without automatically equating them with programming bugs, old code, or irresponsible decisions.
3. Identify two independent dimensions: **awareness of the trade-off** and **whether the trade-off was weighed carefully**.
4. Interpret "**principal**" and "**interest**" as metaphors to discuss costs while avoiding treating them as exact financial figures.
5. Write an intentional debt decision record: rationale, limits, risks, alternatives, review signals, and paydown plan.
6. Analyze a Java example of duplicated pricing logic and the challenge of scaling from a single currency to multiple currencies; propose tests protecting behavior during improvement.
7. Prioritize debt paydown by **impact and frequency of blocking goals**, not by "code smell" count or who authored the code.
8. Choose between **monitored retention**, **incremental paydown**, **targeted redesign**, and **replacement**, based on evidence rather than discomfort while reading code.

## 1. Technical Debt Is Not Just "Bad Code"

A team needs to launch an ordering feature as a pilot for a single store. To learn from users quickly, the team selects a simple pricing class for VND and explicitly records that the system **does not yet support multiple currencies**. Six months later, the product expands across multiple countries and new requirements make the old money representation limiting.

Another team copies the same discount rule into two services without realizing it. Months later, the two copies diverge on the threshold condition; some orders display a price different from the charged amount.

Both situations can create future change costs. Yet their **origins and management** differ:

- In the first situation, the team **knew the limitation**, intentionally trading speed of learning against future expansion costs.
- In the second situation, the duplication or divergence may **not have been noticed immediately**, so costs arose unexpectedly.
- In the first situation, even a reasonable initial decision can become a bottleneck **when business context shifts**.

**Technical debt** is a metaphor for choices or system conditions that make future work costlier, slower, riskier, or less predictable than a suitable alternative. It must be viewed in **context**: product goals, timeline, scale, security, skills, and changeability.

Not every long snippet, old library, or TODO is technical debt. Stable old code that is well-tested and rarely needs edits may **create no significant cost**; conversely, a brand-new, very short feature that violates an authorization contract can be a **bug that must be fixed immediately**, and should not be delayed under the label "debt."

### Distinguishing Concepts Often Lumped Together

| Phenomenon | Core Meaning | Example | Appropriate Response |
| --- | --- | --- | --- |
| **Current defect** | Behavior currently violating a requirement or invariant | Bank transfer recorded twice | Handle by severity, not merely placed in a debt backlog |
| **Technical debt** | Structure/decision increasing future cost or risk | Pricing rule duplicated across flows; every edit requires syncing | Assess "interest," prioritize verifiable improvements |
| **Missing feature** | Product capability not yet committed for implementation | JPY orders not supported yet | Decide via product roadmap, then evaluate related architecture |
| **Intentional limitation** | Scope published and accepted under current conditions | VND-only handling in pilot release | Monitor conditions requiring limit review |
| **Legacy code** | Inherited or long-existing code | Service created many years ago | Evaluate with actual evidence; age is not a diagnosis |
| **Security/compliance risk** | Potential to cause harm or breach obligations | Able to read another tenant's orders | Apply appropriate risk policy; never excuse as "pay debt later" |

A single decision can fall into multiple rows. For instance, handling multiple currencies with `double` can create both changeability debt and **actual arithmetic bugs**; once a bug corrupts money, the first priority is **restoring correctness**.

## 2. Three Origins of Debt to Recognize

### 2.1. Intentional Debt: Knowing You Are Making a Trade-Off

The team **sees a more sustainable option** but picks a constrained solution to hit an important near-term goal. Examples:

- Using a VND-only pricing rule set when the product only serves VND, deferring investment in a multi-currency model.
- Not splitting a small module into a separate service yet because there is no scaling need and insufficient evidence on boundaries.
- Using simple configuration for a pilot while recording the trigger to switch to a configuration management system once deployed across multiple environments.
- Temporarily running monitored batch data conversions with a plan to add incremental processing once volume hits a threshold.

Intentional debt **is not inherently wrong**. It can be a sound economic/engineering decision if the team understands the cost, protects essential constraints, and sets a review point.

However, "we deliberately moved fast" **is not a license** to skip authorization checks, miscalculate payments, drop vital backups, or ignore unacceptable risks. Core invariants must still be protected.

### 2.2. Unintended Debt: Not Realizing the Cost When Created

Sometimes a team does not realize a choice will make future work harder:

- Two classes accidentally duplicate a business rule because policy ownership is unclear.
- An API returns `null` for both "not found" and "database timeout"; the ambiguity only surfaces as callers grow.
- A class accumulates too many responsibilities gradually without anyone intending a "god class."
- Missing contract tests allow JSON field changes to silently break legacy clients.
- Initial connection and transaction settings were untested under concurrency, making scaling costly.

The author may have acted properly given available information and conventions. **"Unintended" does not mean incompetence or individual blame**; specifications, team structure, docs, and feedback loops all contribute.

What matters is **detecting it, clarifying consequences, and adding safeguards**: contracts, tests, owners, and review rules where problems recur.

### 2.3. Debt from Shifting Context: An Old Solution That Once Fit

A design may have been sound at the start yet stop fitting when there is:

- **New scale:** from hundreds to millions of records, a simple query becomes a bottleneck.
- **New business model:** from single-store to multi-tenant; access boundaries must tighten.
- **New domain rules:** from VND to multiple currencies, multiple taxes, or multiple pricing policies.
- **New reliability needs:** an internal service becomes a public API with stricter SLAs and recovery needs.
- **New integrations:** multiple independent clients need stable contracts and versioning.
- **New infrastructure:** runtimes, libraries, or DBs change, invalidating earlier assumptions.

In these cases, **do not rewrite history** as "the initial design was terrible." As demands grow, yesterday's good-enough solution can generate tomorrow's costs. Recognizing this helps teams act at the right moment instead of blaming themselves or defending outdated decisions indefinitely.

### The Three Types Are Not Necessarily Separate

A VND-only solution is chosen intentionally; later, multi-currency needs arrive (shifting context); during rollout, the team also discovers hidden VND assumptions scattered in unknown places (unintended debt). A real debt story can combine **all three layers of causes**.

Categorizing helps pick the treatment, not find "who is at fault."

## 3. Another Two Dimensions: Awareness and Deliberateness

Decisions can be analyzed along two questions:

1. **Is there clear awareness** that a solution creates future costs/risks?
2. **Was there deliberate weighing** of deadlines, alternatives, consequences, and mitigations?

| | **Intentional** | **Unintended** |
| --- | --- | --- |
| **Deliberate** | Choosing a narrow solution to validate the product, recording boundaries and review conditions | Considered well given knowledge at the time, yet unforeseen limits still emerged |
| **Reckless / Careless** | Knowing severe risks yet accepting them indefinitely without safeguards or an owner | Ignoring available knowledge/standards, creating hard-to-change structures unknowingly |

This is a **thinking framework**, not an indictment table. It is very hard to deduce a "careless" decision just by reading code months later. To evaluate fairly, you must know the information and pressures **at the time the decision was made**.

A positive sign of well-managed intentional debt is **being able to recount the evidence and trade-offs**: what was chosen, for what goal, which limits were accepted, and when it must be reviewed.

## 4. Principal and Interest: Using the Metaphor in Moderation

The financial metaphor aids discussion:

- **Principal:** the one-time effort required to adjust structures, change contracts, migrate data, or remove constraints.
- **Interest:** the recurring cost incurred by keeping the solution: editing the same rule in multiple places, slow tests, hard debugging, incident retries, waiting on releases, manual patches...
- **Risk:** harms that might occur but have not happened yet; not "interest already paid" in the sense of guaranteed cost.
- **Opportunity:** postponing early investment can save effort if expected demands never materialize.

Example of a discount policy copied in three places:

~~~text
Every time the policy changes:
  ├─ Edit checkout
  ├─ Edit quote feature
  ├─ Edit reporting
  └─ Test consistency across all three paths
~~~

If price changes happen weekly, "interest" can be high. If the three paths are never modified, immediate costs may be smaller than imagined, though latent risk remains.

**Do not assume these estimates have bank-interest precision.** Usually we only estimate roughly: how many extra edits, incidents, CI minutes, onboarding time, or blocks the team suffers from the current choice.

### Distinguishing Incurred Cost from Future Risk

| Observation | Evidence Type | How to Use |
| --- | --- | --- |
| Four recent PRs all had to edit the same three copies of a rule | Observed actual cost | Estimate "interest" if changes continue |
| Two incidents from two copies applying different thresholds | Actual consequence and risk signal | Prioritize tests / policy consolidation |
| Possible data loss if DB times out at a tricky moment | Uncertain future risk | Analyze severity and mitigation options |
| Estimated ~1 week to refactor under current assumptions | Principal estimate | Weigh against reduced benefit/risk; do not treat as a hard number |
| Adding a new module forces readers through six intermediate layers | Cost of understanding and change | Evaluate simplifying instead of expanding abstractions |

A system may hold many debt items with vastly different impacts. **Counting debt items does not equal total system risk or total cost.**

## 5. When Is Intentional Debt a Reasonable Choice?

A trade-off decision can make sense when:

1. **Near-term goal is clear and valuable:** e.g., shipping a pilot to verify which features users need.
2. **Solution stays correct within declared scope:** does not corrupt monetary invariants, permissions, data, or basic security.
3. **Cost of a general solution is currently high or uncertain:** e.g., unknown how many currency policies will need support.
4. **Migration path is feasible:** design avoids locking data or APIs in an unmigratable way.
5. **Clear signals trigger re-evaluation:** preparing for a second currency, tenant growth, duplicate edit counts, p95 breaching a threshold...
6. **There is an assigned owner and appropriate budget/constraints:** avoiding indefinite "later."

### Example: Do Not Generalize Before Information Exists

In a VND-only pilot, a `VndPricing` class using integer arithmetic and clear rounding rules can be **simpler** than a framework supporting 100 currencies, tax plugins, reflection, and dynamic configuration.

Not building the general framework yet is not automatically debt. It becomes **a cost-generating constraint** when new requirements actually arrive or when concrete evidence shows VND-only assumptions leaking into hard-to-change areas.

### What Must Never Use "Intentional Debt" as an Excuse

Do not postpone fixing:

- Unauthorized access to another user's or tenant's data due to missing permission checks.
- Data loss, corrupted transaction writes, or uncontrolled duplicate payments.
- Sensitive data leaks in logs/APIs.
- Swallowing infrastructure errors and reporting false success.
- Lacking minimal controls for a risk already classified as unacceptable.

Manage these according to **severity, obligations, and risk policy**; never turn "technical debt" into a label for downgrading priority.

## 6. Java Example: Duplicated Rules Can Accrue Debt Interest

Suppose a system has two flows: **checkout** and **quoting**. Initially, both calculate totals with a 10% VIP discount starting at 1,000,000 VND.

Two implementations are written in two places (abbreviated):

~~~java
// In CheckoutService:
long amountForCheckout(long subtotalVnd, boolean vip) {
    if (vip && subtotalVnd >= 1_000_000L) {
        return subtotalVnd - subtotalVnd / 10;
    }
    return subtotalVnd;
}
~~~

~~~java
// In QuoteService:
long amountForQuote(long subtotalVnd, boolean vip) {
    if (vip && subtotalVnd > 1_000_000L) {
        return subtotalVnd - subtotalVnd / 10;
    }
    return subtotalVnd;
}
~~~

This is a **counterexample**. Because one side uses `>=` and the other uses `>`, an exact total of **1,000,000 VND** yields two different results. If the business requires "from the threshold and above," quoting is already wrong. If both used to match and one copy was missed during an update, that illustrates how the recurring cost of duplication turns into a bug.

What to distinguish:

- **Structural debt:** two places co-own a policy and must change in lockstep.
- **Current defect:** quoting and checkout diverge on a valid case.
- **Solution:** protect correctness with tests, then establish a single policy-ownership boundary to prevent recurrence.

Once an actual monetary bug exists, **do not wait for an arbitrary "debt paydown" sprint** to control it. Follow appropriate incident/defect handling while reducing the structural cause.

## 7. Targeted Debt Reduction via a Pricing Contract

Suppose the example's policy is confirmed:

- `subtotalVnd` is a non-negative integer in VND.
- VIP customers with subtotal **from 1,000,000 VND and above** receive 10% off.
- Discount is calculated by integer division `subtotalVnd / 10`, rounding down the discounted VND amount.
- Checkout and quoting must produce the **same result** for identical inputs.

Logic can live in a small, clearly named component called by both flows under the same contract:

~~~java
final class VndPricing {
    private static final long VIP_THRESHOLD_VND = 1_000_000L;

    private VndPricing() {}

    static long amountDueVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (vip && subtotalVnd >= VIP_THRESHOLD_VND) {
            return subtotalVnd - subtotalVnd / 10;
        }
        return subtotalVnd;
    }
}
~~~

This class makes no database calls, sends no payments, and holds no mutable state. It unifies **one confirmed rule**, rather than "adding abstraction because two lines of code repeated."

Callers use it:

~~~java
// Illustrative code; subtotalVnd and vip are supplied by each flow.
long checkoutAmount = VndPricing.amountDueVnd(subtotalVnd, vip);
long quotedAmount = VndPricing.amountDueVnd(subtotalVnd, vip);
~~~

This exemplifies a **single policy source**. In a real application, the contract must also define taxes, fees, other vouchers, refunds, value caps, and quote validity over time. Unifying one method does not automatically solve state races or duplicate charges.

### Tests for the Consolidated Rule

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VndPricingTest {
    @Test
    void appliesVipDiscountAtExactThreshold() {
        assertEquals(900_000L,
                VndPricing.amountDueVnd(1_000_000L, true));
    }

    @Test
    void doesNotDiscountVipBelowThreshold() {
        assertEquals(999_999L,
                VndPricing.amountDueVnd(999_999L, true));
    }

    @Test
    void doesNotDiscountNonVip() {
        assertEquals(1_500_000L,
                VndPricing.amountDueVnd(1_500_000L, false));
    }

    @Test
    void makesTheIntegerRoundingRuleObservable() {
        assertEquals(900_005L,
                VndPricing.amountDueVnd(1_000_005L, true));
    }

    @Test
    void rejectsInvalidNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> VndPricing.amountDueVnd(-1L, true));
    }
}
~~~

Testing at the exact threshold verifies the old bug fix. However, **unit tests alone do not prove** that real checkout and quoting both call `VndPricing`, that JSON/DB preserve units, or that payment adapters use the final amount rather than subtotal. Therefore, component/integration tests at key boundaries are needed, especially where flows have side effects.

### Avoid Turning Debt Reduction into a Silent Breaking Change

Some legacy behaviors may be buggy or ambiguous. When consolidating, distinguish:

- **Behavior-preserving refactor:** changing structure while keeping the confirmed contract.
- **Bug fix:** correcting wrong output (e.g., `>` to `>=`) per specification.
- **Policy change:** business decides on a different discount rate or unit.

Bundling all three into one PR labeled "code cleanup" makes risk hard for reviewers to assess. When needed, split into steps with appropriate tests and documentation.

## 8. When Context Shifts: VND-Only to Multi-Currency

The `VndPricing` example in Section 7 may fit when the system serves only VND. If the company decides to accept JPY and USD as well, the question is no longer "renaming variables," but **which data contracts and policies are changing?**

Questions to resolve:

- Which currency does each monetary value belong to? Can two different currencies be added?
- Are amounts stored in minor units or display units? Do currencies differ in decimal places?
- What are the rounding rules at each step, for each tax/fee, and for exchange rates?
- When is an exchange rate selected, and must history be stored for reconciliation?
- Will legacy APIs and stored data holding integer VND still be understood properly by old clients?
- Which classes implicitly assume `long amountVnd` or threshold `1_000_000L`?

### Scaling the Model Appropriately

You can create a money type with an explicit currency:

~~~java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

record Money(Currency currency, BigDecimal amount) {
    Money {
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(amount, "amount");
    }

    Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException(
                    "Cannot add different currencies");
        }
        return new Money(currency, amount.add(other.amount()));
    }
}
~~~

This is only a **model kernel**, not a complete currency library. `BigDecimal` gives exact decimal math under appropriate operations, yet **does not automatically enforce** rounding modes, valid decimal scales, exchange-rate policies, taxes/fees, or formatting. Do not assume the same `Money` fits all calculations and currencies without adding corresponding invariants.

During transition, inspect legacy data and consumers:

1. Distinguish stored integer VND from decimal values in the new type.
2. Choose appropriate representations and API versioning; never silently change an existing field's meaning.
3. Migrate and reconcile data in stages.
4. Test across multiple currencies, boundary conditions, rounding, and historical data.
5. Maintain compatible read/write paths as long as required, with appropriate rollback plans.
6. Measure performance/resource impact if money handling or queries change significantly.

**An initial VND-only solution is not necessarily "bad design."** When new requirements emerge, transition costs must be managed; judge accountability by the data available and assumptions published at decision time.

## 9. Detecting Unintended Debt Through Practical Signals

Signals suggesting accumulating debt:

| Signal | Verification Question |
| --- | --- |
| Every policy PR modifies multiple classes with identical logic | Are there inconsistent copies? Should the policy have one owner? |
| A small change requires extensive mocks, wiring, or migrations | Are responsibility/dependency boundaries appropriate? |
| Old bugs reappear after fixing elsewhere | Are tests or contracts missing at a shared boundary? |
| Newcomers spend days just finding where to edit | Do naming, modules, and docs reveal ownership? |
| Very slow or flaky CI makes the team afraid to change code | Are feedback loop and diagnosability "interest" on test design? |
| Hard to separate a feature from system-wide admin permissions | Are overly broad security dependencies needing risk-based handling? |
| Data requires manual conversion every time a tenant is added | Does the single-tenant assumption still hold? |
| Monitoring cannot distinguish timeout from "no data" | Is an error contract masking critical information? |

These signals **are not automatic conclusions**. Slow CI can stem from under-resourced runners, not test architecture. Many mocks might reflect valid integration components. **Verify the specific root cause** before labeling debt.

### Use Change History, Not for Blame

Files that frequently change together, areas with recurring bugs, or failing tests point to places worth reviewing. Yet high commit frequency can simply mean a feature is evolving rapidly; few commits do not prove good design.

Data should support the question: "Where are we losing time, and which changes are risky?"—never turn `git blame` into a hunt for "who created the debt" to rank individuals.

## 10. Recording Intentional Debt as a Reviewable Decision

An intentional debt item should be **expressed as a conditional decision**, not just a `// TODO: refactor later` comment.

Short template usable in an issue, architecture decision record (ADR), or team doc:

~~~text
Title:
  Temporarily keep VND-only pricing model for pilot release.

Context and Goal:
  During the first 3 months, all orders belong to one VND market.
  Need to ship to validate demand rather than designing multi-currency early.

Current Decision:
  Store integer VND amounts; variable/field names carry Vnd suffix.

Alternatives Considered:
  Build Money + currency-aware pricing from the start.

Rationale for Accepting Trade-Off:
  Multi-currency requirements remain unconfirmed; avoid premature complex abstractions.

Non-Negotiable Limits:
  Prices and discounts must be accurate; overflow checks, boundary tests,
  access controls, and payment reconciliation remain mandatory.

Expected Risks/Costs:
  Supporting a second currency will require migrating models, APIs, and legacy data.

Review Triggers:
  Planned launch in a market using a second currency,
  or a new integration requiring multi-currency data.

Owner:
  Pricing owning team; update if ownership shifts.

Paydown Approach:
  Design Money, clarify rounding/exchange, contract testing,
  data migration, and compatible rollout.

Review Date:
  Before multi-currency release planning milestone or on agreed schedule.

Status:
  Accepted / Needs review / In progress / Resolved.
~~~

This is a **template**, not a decision existing in this project. Not every minor item needs a long ADR. What must be preserved are **assumptions, trade-offs, owner, and conditions for changing the decision**.

### Trigger Signals Are Better Than Vague Promises

"Refactor when we have free time" rarely starts. Better triggers might be:

- Before adding a second tenant/currency/partner.
- When a policy frequently requires editing across more than one boundary.
- When a bug with the same root cause has recurred at significant cost.
- Before opening an API to independent clients.
- When test feedback time exceeds targets and causes real drag.
- When security/compliance assumptions or data volume shift.

A **review date** can supplement triggers so items are not forgotten, though dates are only reminders; prioritization still requires real data and risk.

## 11. Prioritize Paydown by Benefit and Risk, Not "Code Smell" Count

A list of 300 static analysis warnings does not necessarily outrank one item corrupting payment state. Conversely, a module with many TODOs that rarely changes may need monitoring rather than rewriting.

To prioritize, weigh:

1. **Impact if kept as-is:** business errors, security, reliability, edit time, release risk.
2. **Touch frequency:** frequent future edits make recurring costs matter more.
3. **Evidence of incurred cost:** PRs, incidents, investigation time, manual steps.
4. **Ability to de-risk in small steps:** tests, deduplication, contract clarity, permission scoping.
5. **Transition cost of the new option:** migration, dependencies, downtime, API compatibility, skills, review cost.
6. **Uncertainty:** backed by evidence or just prediction; what extra data is needed?
7. **Window of opportunity:** already editing that module, upcoming major change, or safe paydown alongside a task.

### Illustrative Decision Matrix

| Debt/Risk Item | Observed Interest or Risk | Fix Cost / Difficulty | Priority Direction |
| --- | --- | --- | --- |
| Different VIP threshold between quote and checkout | Already wrong behavior on valid inputs | Moderate to add tests and consolidate policy | **Fix defect by severity first**, then remove duplication |
| Three adapters share mapping code, changed a few times/year | No divergence yet; each edit takes extra time | Small refactor, tests ready | Do when nearby or in a targeted improvement cycle |
| Rarely changed query class, fairly long | No evidence of bugs or slow edits | High-risk full restructuring | Keep as-is, monitor; do not refactor for line count |
| VND-only model ahead of multi-currency demand | New requirement coming soon; many APIs must change | Complex migration, contracts needed | Begin design/migration per product roadmap |
| Missing per-tenant authorization check on one route | Risk of cross-tenant data exposure | May need hotfix and broad testing | Follow security process; **do not** defer like ordinary debt |
| Flaky integration suite forcing repeated PR reruns | Slow CI, untrusted feedback | Requires data isolation and proper test doubles | Prioritize if blocking many changes |

These descriptions are not objective scores. If scoring is used, explain the formula and inputs, avoiding false precision from multiplying "high/medium/low" labels.

### When Not Paying Immediately Is Reasonable

Keeping a debt item can be right when **change cost is high, benefit is uncertain**, or the area will soon be retired. Record assumptions, accepted risks, and review triggers. "Not fixing now" differs from "not managing."

## 12. Common Debt Reduction Strategies

Not every debt item requires a big rewrite. Choose by scope:

| Strategy | When Appropriate | Example | What to Protect |
| --- | --- | --- | --- |
| **Clarify contract** | Main issue is understanding data/errors | Distinguish not-found vs. timeout | API/consumer compatibility |
| **Add characterization tests** | Unsure what current code does | Tests at VIP threshold, payment states | Tests reflect confirmed contract |
| **Selective deduplication** | One policy edited in multiple places | Move pricing into `VndPricing` | Real flows call same policy |
| **Gradual separation of concerns** | Large class edited often for varied reasons | Move serialization to adapter | New coupling does not grow excessively |
| **Adapter/compatibility layer** | External consumers rely on old contract | Still emit `totalVnd` while adding `amountDueVnd` | Guarantee fields share meaning |
| **Phased data changes** | Domain/schema no longer fits | Add currency, convert records | Reconciliation, rollback, historical data |
| **Temporary guardrails** | Cannot migrate immediately, need risk reduced | Validation, timeouts, permissions, feature flags | Do not mask real errors or grant wrong access |
| **Replace component** | Current structure incurs constant cost and resists improvement | Replace unsupported library | Migration, tests, performance, ops |
| **Monitored retention** | Low interest, stable area, or retiring soon | Legacy module reading only historical data | Access controls, incidents, review triggers |

**Refactoring must not be equated with fixing business bugs.** When moving functionality, distinguish preserved behavior from known bugs that must be fixed separately.

### Bounded "Boy Scout Rule"

Small improvements in an area you are already touching can save time: renaming an unclear variable, adding boundary tests, extracting a single-purpose function. Do not, however, turn every PR into an occasion to reformat an entire module or alter public contracts. **Improvement scale must match risk and review capacity**.

## 13. Incremental Debt Reduction Plan with Protected Correctness

Suppose a team needs to reduce pricing-policy duplication debt and prepare for a second currency:

~~~mermaid
flowchart TD
    A["Observe interest/risk"] --> B["Confirm contract and scope"]
    B --> C["Test key behaviors and boundaries"]
    C --> D["Reduce duplication / clarify ownership"]
    D --> E["Re-measure and monitor"]
    E --> F{"Does new context require model change?"}
    F -->|"No"| G["Keep simple, record review trigger"]
    F -->|"Yes"| H["Design Money type + migration/compatibility"]
    H --> I["Phased rollout, test data"]
    I --> J["Reconcile and narrow old contract when safe"]
~~~

The workflow does not demand doing everything at once. Proceed step by step to learn from evidence:

1. **Scope decisions and behavior:** discount policy, currency units, code ownership.
2. **Confirm specification:** threshold rules, rounding, stacking discounts, valid input ranges.
3. **Protect with tests:** unit tests at thresholds, component tests for quote/checkout, contract/API tests with clients, DB/gateway integration tests where relevant.
4. **Separate structural changes from behavior changes:** handle current bugs explicitly rather than hiding them in "cleanup."
5. **Route flows to one policy:** swap callers one by one, compare outputs, remove duplicates once verified.
6. **Track outcomes:** edit counts, PR time, recurring bugs, and impact on code reviews.
7. **Only when multi-currency demand is clear:** design `Money` domain, new APIs, data roadmap, and compatibility.
8. **Deploy and reconcile:** avoid deleting old representations while consumers or historical records remain unmigrated.
9. **Review debt decision:** update status, document lessons; do not leave issues open merely because "the debt existed long ago."

### Tests Accompanying Each Change

| Change | Recommended Tests | What Low-Level Tests Do Not Prove |
| --- | --- | --- |
| Consolidate discount function | At/just below/just above threshold, non-VIP, negative inputs, rounding | Real checkout and quoting both invoke the new function |
| Swap function call in checkout | Component test verifying final amount passed to adapter | Real gateway uses right unit and idempotency |
| Change money API field | Contract tests for old/new clients, real serialization | Every independent client has upgraded |
| Add currency in data | Migration tests, old/new amount reconciliation, historical tests | Every production ops scenario is safe |
| Change query or caching | Integration/load tests with representative tenants, data, and load | Every real-world traffic pattern and failure mode has been tried |

Do not treat compiler/formatter/linter passes as full proof that debt reduction preserves behavior. They matter, but protect different properties than contracts and real data.

## 14. Track Technical Debt as a Decision Portfolio, Not an Individual Leaderboard

A useful debt portfolio does not need to score every code smell with one number. It must answer:

- **Which goal or risk is affected?**
- **Who owns this system area** and holds decision authority?
- **Which assumptions still hold or have changed?**
- **What costs have already occurred**, such as fix time, incidents, or blocked work?
- **What is the impact of inaction** and cost/hazard of transition?
- **What are the triggers** and review schedule?
- **What is the verification plan** after remediation?
- **Is there a replacement/retirement path** making a full overhaul ineffective?

### Sample Debt Management Table

| Item | Origin | Evidence of "Interest"/Risk | Trigger | Current Decision |
| --- | --- | --- | --- | --- |
| VIP logic across multiple flows | Unclear; found via threshold mismatch | Quote result differs from checkout | On policy edit / active defect | Fix bug and consolidate with tests |
| VND-only pricing | Intentional, later context shifted | New market requires USD | Ahead of multi-currency product design | Plan migration |
| Long legacy adapter | Accumulated over time | No concrete cost yet | Frequent edits or incident occurs | Keep as-is, observe |
| Flaky CI integration suite | Unintended | Frequent retries and hard failure triage | When affecting release velocity | Isolate data, improve tests |
| API v1 keeps old JSON name | Compatibility constraint | External clients still use field | When published support window ends | Maintain adapter, do not delete early |

In this portfolio, "**origin**" provides context, while "**evidence and decision**" drive action. Never turn debt items into an accountability table blaming commit authors by name.

### Metrics Support Tracking, Not Replace Judgment

You can track build duration, flaky rates, module comprehension time, recurring bugs, or edits to the same rule across places. Always record **calculation method, denominator, and limits**. A metric improving after a refactor does not prove the refactor was the sole cause if change volume, data, or CI also changed simultaneously.

## 15. When Is Debt Not Worth Paying or Paying Too Early a Problem?

### 15.1. Stable, Rarely Changed Modules

A 600-line legacy report formatter class has good tests, zero bugs, and will be replaced next quarter. Splitting it into 12 classes today can create **review, regression, and migration costs** outweighing the benefit.

### 15.2. Lacking Requirements to Pick the Right Abstraction

Writing a multi-currency framework before knowing where the product actually sells, how taxes apply, and which APIs are needed can bake wrong assumptions into the design. Premature generalization also creates **new debt** when the abstraction stops matching reality.

### 15.3. Focusing on the Wrong Kind of Debt

Reformatting code or renaming every class does not fix a bug where timeouts return `Optional.empty()`. Target the **cost or risk causing the issue**.

### 15.4. Optimizing Structure While Breaking Contracts

Deleting field `totalVnd` to standardize naming to `amountDueVnd` can break legacy clients. When paying internal debt, **API compatibility and historical data** remain constraints to protect.

### 15.5. Turning "Technical Debt" into a Synonym for Design Disagreements

Two developers may prefer different styles. To call a choice debt, point out **existing or mechanistically predictable cost/risk**, not just "I dislike this pattern."

Useful feedback: "Every time we add a discount policy, we edit three copies and missed one once; this cost can drop with a single rule source and integration tests," instead of "this class is ugly, rewrite it."

## 16. Code Review Questions That Spot Real Debt

When reading a Java change, ask:

1. **What is the current scope?** Which cases does the solution support, and is that documented clearly?
2. **Is the limitation intentional or accidental?** If intentional, why was it chosen and what is the review condition?
3. **What makes the code hard to change?** Duplicated logic, shared state, cross-dependencies, missing tests, or public APIs?
4. **How many times have we paid "interest"?** Which PRs, incidents, or manual steps illustrate it?
5. **What context has changed?** Users, tenant count, currency, SLAs, traffic, tech stack, or security duties?
6. **Does the alternative genuinely reduce risk?** Or does it just add abstractions and coupling?
7. **Can it be reduced incrementally?** Adding tests, migrating one caller, adding an adapter, removing duplicates?
8. **What must absolutely never break?** Permissions, monetary accuracy, transactions, API compatibility, historical data?
9. **How will we know the improvement succeeded?** Tests, feedback metrics, fewer recurring bugs, or an easier future task?
10. **Who decides and when do we review?** Component ownership, without seeking someone to blame.

A good review comment includes **observation, risk, proposal, and verification method**, not just mentioning the words "tech debt."

### Example Constructive Comment

> "The VIP condition currently exists in both checkout and quote, and the two differ right at the 1,000,000 VND threshold. This is both a pricing bug to fix and a sign of duplication debt. Can we confirm the rule with product, add threshold tests for both flows, and then consolidate into `VndPricing` and check the payment adapter?"

This comment neither blames the author nor confuses an urgent bug fix with long-term refactoring.

## 17. Common Misconceptions

**"All technical debt is low-quality code from someone being sloppy."** Some debt is chosen deliberately and some appears as context shifts; understand the information available at decision time.

**"Intentional debt is always okay to postpone."** Not if it violates safety, security, correctness, or current obligations.

**"Old code is definitely debt."** Age does not measure cost of change; a stable, tested old component may need no edits.

**"All TODOs and linter warnings are debt to pay immediately."** Many warnings are signals needing triage; priority depends on actual impact and cost.

**"Paying off all debt once yields a permanently clean architecture."** Context keeps changing; new designs also carry trade-offs. The goal is managing quality over time, not declaring permanent debt zero.

**"Intentional debt just needs a // TODO comment."** You need limits, rationale, triggers, owner, and verification methods when revisiting the decision.

**"Total code smell score determines priority."** A money bug or data leak can outweigh hundreds of style warnings.

**"Refactoring means fixing business rules at the same time."** Refactoring should preserve confirmed behavior; bug fixes and policy edits require explicit description and intentional tests.

**"If metrics improve after refactoring, the refactor is definitely the cause."** Also consider changes in workload, CI, code scope, and concurrent interventions.

**"Debt makes code hard to edit, so adding more classes is always good."** Too many classes and wrong abstractions can increase coupling and new debt.

**"Because the initial decision was reasonable, it cannot be called debt today."** A choice can be sound earlier yet incur cost today because requirements changed; acknowledging that does not dismiss the original effort.

## 18. Practice Exercises

### Exercise A — Classify Origins and Priorities

Consider four situations:

1. A pilot supports only VND, with a documented plan to add USD upon market expansion.
2. Two endpoints accidentally handle timeouts differently; one returns empty instead of an error.
3. A program built for one tenant must now serve multiple independent tenants.
4. A background job uses a permanent admin token capable of dropping any table, though it only needs to read one view.

For each situation, state: debt origin (possibly multiple), current bug/risk, missing information, and the **safe near-term decision**. Which situation must not be put into a "do when free" backlog?

### Exercise B — Find Principal and Interest

A team spends about two hours per discount policy change because three copies must be edited; over the past year, the team made six such changes. A refactor is estimated at three workdays, with migration/testing risks remaining.

Do the following:

- Calculate **observed recurring time** from the illustrative figures.
- Explain why that number **is not the total cost of the debt** (bugs, testing, opportunity, and uncertainty remain).
- Identify what data is needed to estimate the value of refactoring early.
- Propose a small, low-risk, beneficial step before committing to a full rewrite.

### Exercise C — Refactor Without Hiding Bugs

From the two quote/checkout functions in Section 6:

1. Identify the input value causing them to return different results.
2. Write tests describing the confirmed policy.
3. Propose the sequence for fixing the defect and consolidating logic.
4. Specify integration tests proving both callers use the same rule.
5. Why should changing `>=` and extracting the function not be described loosely as "format cleanup"?

### Exercise D — Shifting Context

A system stores money as `long totalVnd`, yet the product is preparing to support multiple currencies and exchange rates. Write a short technical decision covering approach, historical data, API compatibility, rounding rules, rollout, tests, and rollback conditions.

### Exercise E — Critique a Debt Paydown Proposal

A team member wants to rewrite 20,000 lines of a legacy module because "the architecture looks messy." The module is modified once a year and is scheduled for replacement.

Ask questions about debt interest, real risk, transition cost, and retirement deadline; propose **not refactoring right away** if evidence is insufficient, while keeping current risks controlled.

## 19. Checklist When Recording and Addressing Technical Debt

### Understand the Situation Accurately

- [ ] I distinguish active defects, missing features, accepted limitations, and technical debt.
- [ ] I identify the original intent, available information, and current context.
- [ ] I do not use debt origin to rank or blame individuals.
- [ ] I know which constraints are non-negotiable: correctness, security, data, permissions, and essential contracts.

### Assess Impact

- [ ] I have evidence or a clear hypothesis about recurring cost ("interest").
- [ ] I have an estimate and uncertainty range for remediation cost ("principal").
- [ ] I considered code edit frequency, exposure, and impact if a failure occurs.
- [ ] I distinguish observed metrics from causal claims.
- [ ] I checked whether the solution might be retired or requirements remain uncertain.

### Choose Remediation Direction

- [ ] I know why we should retain, reduce incrementally, make a major transition, or replace.
- [ ] For intentional debt, there is a decision, owner, trigger, and review schedule.
- [ ] For unintended debt, there is systemic root-cause analysis and recurrence prevention.
- [ ] For new context, new requirements are confirmed with compatibility/migration plans.
- [ ] I have tests guarding current behavior and tests for planned changes.
- [ ] I do not hide business changes or API breaks inside a "refactor" PR.
- [ ] I monitor side effects on coupling, CI, performance, resources, and operations.
- [ ] After improvement, I update status and document lessons learned.

## 20. Self-Check Questions

1. How does technical debt differ from defects, TODOs, and legacy code?
2. Why can an intentional decision be reasonable while still creating future cost?
3. Does unintended debt necessarily prove the author lacked competence? Why?
4. Give an example of a design that was good initially becoming a bottleneck when scale or business rules changed.
5. How do the two dimensions "awareness" and "deliberateness" help view debt origins more accurately?
6. What are principal and interest? Why cannot they be used as exact financial figures?
7. In the VIP example, what is the difference between duplication debt and the threshold defect?
8. Why are unit tests on `VndPricing` not enough to prove the entire payment flow is correct?
9. When expanding from VND to USD/JPY, besides `BigDecimal`, which policies must be aligned?
10. What information is a "TODO refactor later" missing to be managed usefully?
11. When is monitored retention better than paying down debt immediately?
12. Why can ranking debt by code smell count lead to wrong priorities?
13. What would you do if a "debt" item is leaking customer data?
14. Does a drop in CI time after a refactor prove the refactor was the sole cause?
15. Why can deleting an old API field to unify internals create more debt or bugs?
16. Describe a scenario where all three—intentional, unintended, and shifting context—appear together.
17. List three trigger conditions for reviewing an intentional debt decision.
18. What evidence does a full rewrite need before being prioritized over incremental change?
19. When should a compatibility adapter be kept longer than planned?
20. Write a code review comment proposing debt reduction with clear evidence, risks, and verification method.

## Takeaway

**Technical debt is the cost and risk of decisions or limitations within a given context, not a label judging people.** Some debt is accepted intentionally, some appears unexpectedly, and some arises because requirements shift; these origins can overlap. Separate urgent defects from structural costs, document decisions and review conditions, track "interest" with real evidence, prioritize by impact, and pay down debt in tested steps. The goal of `CODE_QUALITY_FUNDAMENTALS` is not wiping out every trace of old code, but keeping code **reliable, understandable, and easy to change** as the system evolves.
