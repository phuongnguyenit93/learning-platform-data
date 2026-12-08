# Change Frequency and Number of Maintainers

In the **Context and Trade-Offs** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine why the same coding approach can fit one project well while creating a burden for another. The module's goal is to understand the properties that determine whether source code is **reliable, understandable, and changeable**. Two contextual factors that directly shape design choices are **how frequently the code must change** and **how many people need to collaboratively understand, modify, test, operate, or hand over that code**.

A piece of code modified only a few times over several years may not need many layers of abstraction. But if that exact code has to change rules every week and multiple teams depend on it, the cost of understanding, coordinating, and verifying changes can far exceed the time spent typing a few lines.

**Key message:** do not judge code quality solely by the elegance of its current structure. Evaluate the **predictable cost of change in its actual usage context**, including the people who will modify the code in the future.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why change frequency alters the value of understandability, testability, and flexibility.
2. Distinguish between the number of people who can read code and the number who actually co-maintain or depend on it.
3. Analyze four scenarios where the two factors “low/high change” and “few/many maintainers” combine.
4. Decide when to keep a direct solution, when to extract rules, create contracts, or add documentation.
5. Evaluate the benefits and costs of practices such as code review, regression testing, configuration, module ownership, and automation.
6. Use empirical signals from code change history to calibrate decisions, avoiding over-engineering based on assumptions.

## 2. Why Do These Two Factors Matter?

### 2.1. Change Frequency Repeats Maintenance Costs

Each code change typically involves more activities than editing a single line:

~~~text
Understand requirements
    ↓
Read and understand existing code
    ↓
Choose location and how to modify
    ↓
Modify code, data, or configuration
    ↓
Test and verify impact
    ↓
Review, integrate, deploy
    ↓
Monitor and resolve issues if any
~~~

With a simple mental model, we can picture:

**Total effort over a period ≈ initial design cost + number of changes × average cost per change + incurred operational cost.**

This is a **qualitative model for comparing options**, not an exact quantitative formula: changes vary in difficulty, and initial design investment can either decrease or increase the cost of subsequent changes.

Illustrative example:

- Option A takes 1 hour to build, and each change request takes about 2 hours.
- Option B takes 5 hours to build, and each change request takes about 30 minutes.
- If there is only one similar change, A may be more economical; if there are 10 similar changes, B's estimated total effort is lower.

These numbers only illustrate the **break-even point of investing in modifiability**. You should not infer that every “high-change” case needs more abstraction; some rules change frequently yet only require changing a configuration value.

### 2.2. Multiple Maintainers Increase Communication and Coordination Costs

When the author is also the only person reading and editing the code, some context can stay in personal memory. When multiple people are involved, **implicit context becomes a risk**:

- Newcomers do not know why one conditional branch must run before another.
- Two teams edit the same module on different development branches, causing conflicts or breaking each other's assumptions.
- A change to an internal API breaks consumers without the editor knowing.
- One individual understands all the rules; when that person is absent, bug fixes are delayed.

Therefore, the more maintainers there are, the more we benefit from **meaningful names, clear behavioral contracts, easy-to-run tests, well-placed documentation, and reasonable review mechanisms**.

However, adding people does not automatically mean adding cost at a fixed ratio. A team with clear scopes of responsibility, stable interfaces, and good automation tools can still coordinate effectively.

### 2.3. The Two Factors Can Interact

Code that changes frequently **and** is edited by many people easily becomes a point of contention. The same function modified across multiple pull requests can slow down reviews, increase merge conflict risk, and lead to inconsistent local decisions.

Conversely, code that rarely changes yet is used by many teams still carries high risk: a rare change can cause widespread compatibility failures. Therefore, examine **dependency level** and **criticality of behavior**, rather than just counting commits.

## 3. Accurately Assessing the Two Context Axes

### 3.1. What Kind of “Change Frequency”?

Three kinds of changes can be distinguished:

| Change type | Example | Design implication |
| --- | --- | --- |
| **Data or parameter change** | Free-shipping threshold changes per sales campaign. | Consider validated configuration and a clear update process. |
| **Business rule change** | Moving from a flat threshold to thresholds by region and customer tier. | Need a clear home for rules and boundary tests; can split policies when multiple real variants appear. |
| **Contract or integration change** | API changes data format; new payment service. | Need compatibility management, versioning when appropriate, contract testing, and cross-team coordination. |

A file edited often due to formatting changes, code generation, or comment updates does not necessarily contain volatile business logic. Conversely, a module with only two edits where both caused severe incidents still warrants investment.

Look at **meaningful change rate**, **unpredictability**, and **consequences of mis-editing**.

### 3.2. Who Counts as “Maintainers”?

Do not use the total number of developers in the company as a proxy. For a specific module, identify:

- Who directly edits code and resolves incidents?
- Who reviews, tests, deploys, and holds operational responsibility?
- How many teams call the API or depend on the module's data?
- Who will take over handover when the current owner changes?
- Are business rules updated by people outside the development team?

A module edited by two people but called by ten teams has **few direct editors but a wide blast radius**. That module still needs sufficiently clear contracts and a compatibility strategy.

**Bus factor** is often used to describe how heavily knowledge depends on a very small number of people. Commit count per contributor does not automatically measure bus factor: a repository with 20 contributors may still have only one person who understands the hardest decisions.

### 3.3. How to Gather Empirical Signals

Within the scope of the module being evaluated, examine:

1. Change history: which parts change often, and what are the reasons in issues/PRs?
2. Incidents and regression fixes: how did past edits affect other components?
3. Release cadence and requirement volatility: are there campaigns or business rules changing periodically?
4. Review activity: do PRs often have to wait for the same person to explain or approve?
5. Dependency relationships: how many users and services are affected if the contract changes?

Do not use a single metric as a “quality score”. A high commit count may signal healthy activity; a low commit count may also hide hard-to-edit code that everyone avoids touching.

## 4. The Four-Context Maintenance Matrix

The following table is a **discussion starter**, not a rigid rule. “Few/Low” and “Many/High” are always defined relative to project scope and development cycle.

| | **Few direct maintainers** | **Many maintainers / many dependent teams** |
| --- | --- | --- |
| **Low change** | **Keep it simple.** Prioritize clear flow, comment non-obvious assumptions, minimal risk-based tests. Do not build a framework just “for later”. | **Stable and easy to hand over.** Document contracts, key invariants, ownership, and how to verify compatibility when edits are rare. |
| **Frequent change** | **Optimize the edit–verify loop.** Isolate volatile rules, increase automated tests for frequently touched branches, keep updates concise. | **Reduce coordination cost.** Design clear boundaries, prefer small changes, review conventions, CI testing, contract management, and document key decisions. |

### 4.1. Low Change, Few Maintainers

Example: a scheduled internal tool managed by only one or two people with nearly static rules.

A short, coherent function with tests for high-risk cases can be good enough. Adding interfaces for every class, a plugin system, or multi-tier approval workflows may raise total cost without corresponding benefits.

**Important exception:** if the tool handles money, access control, or critical data, low change frequency is no excuse for skipping correctness checks and recoverability.

### 4.2. Frequent Change, Few Maintainers

Example: a small team continuously tweaking promotional calculation logic to run product experiments.

Rule clarity, fast tests, and the ability to change each policy independently matter more than heavy process systems. If multiple policy versions have genuinely emerged, policies can be separated into distinct components; if only a number changes, simple configuration may suffice.

Non-obvious decisions still need to be recorded to avoid a situation where “only one person knows why”, even when the team is currently very small.

### 4.3. Low Change, Many Maintainers or Dependents

Example: an order-ID encoding library that barely changes yet is used by many services.

What matters is **predictability and compatibility**. A single change to return behavior, normalization rules, or error format can affect scores of callers. Interface documentation, specification tests, and breaking-change announcement mechanisms are often more valuable than creating many abstraction layers for a stable core.

For systems with external contracts, distinguish internal edits that preserve behavior from backward-compatible changes.

### 4.4. Frequent Change, Many Maintainers or Dependents

Example: shipping fee calculation updated regularly and used by cart, checkout, mobile apps, and reporting.

Design should clearly distinguish: **what is allowed to change independently**, **what contract must remain stable**, **who approves risky changes**, and **what evidence is required before release**.

Here, practices such as clear APIs, automated testing, and small changes are usually worth the investment. Still, avoid “splitting every rule into a microservice”: network boundaries and independent deployments also introduce complexity, observability overhead, and operational risk.

## 5. Java Example: When Shipping Fee Rules Change Over Time

Suppose a store has a policy: **carts of 500,000 smallest currency units or more get free shipping; lower carts pay a fee of 30,000**. For simplicity, the example assumes orders have no negative amounts and the rule applies uniformly to all customers.

### 5.1. When Policy Is Stable, a Direct Approach Can Be Reasonable

~~~java
final class ShippingFeeCalculator {
    int calculate(int subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        return subtotalCents >= 500_000 ? 0 : 30_000;
    }
}
~~~

This snippet has many advantages: little code, few steps to understand, no external dependencies, and easy to unit test. If the policy rarely changes and is used by only one module, **this can completely be a quality choice**.

The limitation appears when the 500,000 threshold and 30,000 fee start changing frequently. Every change requires editing source code, re-testing, and releasing the application, even when the only thing changing is a policy value.

### 5.2. When Parameters Change Frequently, Separate Them from the Algorithm

~~~java
// Java 17+
public record ShippingPolicy(int freeFromCents, int flatFeeCents) {
    public ShippingPolicy {
        if (freeFromCents < 0 || flatFeeCents < 0) {
            throw new IllegalArgumentException("Policy values must be non-negative");
        }
    }
}
~~~

~~~java
import java.util.Objects;

public final class ShippingFeeCalculator {
    private final ShippingPolicy policy;

    public ShippingFeeCalculator(ShippingPolicy policy) {
        this.policy = Objects.requireNonNull(policy, "policy");
    }

    public int calculate(int subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        return subtotalCents >= policy.freeFromCents()
                ? 0
                : policy.flatFeeCents();
    }
}
~~~

Usage example with two different policies:

~~~java
var regular = new ShippingFeeCalculator(
        new ShippingPolicy(500_000, 30_000));

var campaign = new ShippingFeeCalculator(
        new ShippingPolicy(300_000, 20_000));

int regularFee = regular.calculate(400_000);   // 30_000
int campaignFee = campaign.calculate(400_000); // 0
~~~

When only the **threshold** and **flat fee** change, the algorithm does not have to be touched. The policy becomes separate data that can be validated and injected at initialization. Policy values can be read from application configuration or a managed source, though the example does not yet implement configuration loading.

Separating policy introduces **new costs**: an extra data type, an initialization step, and the need to manage configuration sources and versions. If configuration changes while the application is running, you must also determine when changes take effect, how to roll them out consistently, and how to recover from invalid configuration. Separating configuration therefore **does not automatically solve the entire change problem**.

### 5.3. Tests Protecting the Contract When Multiple People Edit

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void usesFlatFeeJustBelowThreshold() {
        var fee = new ShippingFeeCalculator(
                new ShippingPolicy(500_000, 30_000));

        assertEquals(30_000, fee.calculate(499_999));
    }

    @Test
    void givesFreeShippingAtExactThreshold() {
        var fee = new ShippingFeeCalculator(
                new ShippingPolicy(500_000, 30_000));

        assertEquals(0, fee.calculate(500_000));
    }

    @Test
    void acceptsZeroSubtotalButChargesFlatFee() {
        var fee = new ShippingFeeCalculator(
                new ShippingPolicy(500_000, 30_000));

        assertEquals(30_000, fee.calculate(0));
    }

    @Test
    void rejectsNegativeSubtotal() {
        var fee = new ShippingFeeCalculator(
                new ShippingPolicy(500_000, 30_000));

        assertThrows(IllegalArgumentException.class,
                () -> fee.calculate(-1));
    }
}
~~~

These tests illustrate a contract easy to explain to another maintainer: at the exact threshold the fee is 0; one unit below incurs the fee; negative subtotal is invalid input. They do not prove that results displayed across all devices, APIs, or invoices are correct; those boundaries require appropriate integration testing.

**Business note:** the example accepts a zero-value cart and calculates shipping; real products may forbid empty orders. If so, order validity checks must be explicitly placed at the right boundary. The numbers only illustrate policy maintenance; they are not universal fee levels.

### 5.4. When Rule Shape Changes, Configuration Alone Is Not Enough

Suppose the new policy is:

> The free-shipping threshold varies by province/city; VIP member orders have different fees; certain item categories are ineligible for free shipping.

This is a **structural rule change**, no longer changing one or two values. Trying to cram dozens of boolean flags or arbitrary expression strings into configuration can make the system harder to understand.

At this point, you need to model the business concepts clearly and find the real variation boundaries: for example, separating **determining the applicable policy** from **calculating the fee under that policy**. Different implementations can be considered once multiple distinct behaviors are confirmed to exist. **Do not build a rule engine or plugin framework solely out of distant speculation that “it might change”.**

## 6. What Needs to Be Understandable When Multiple People Co-Maintain?

### 6.1. Clarify Intent, Contracts, and Invariants

For a function or module touched by multiple people, the hardest part is often not reading syntax, but understanding **why a decision exists**.

For example, the following comment is helpful:

~~~java
// The promotional threshold applies to the merchandise subtotal
// before shipping, as specified by checkout policy SHIP-12.
~~~

It states a business decision that could be broken if a later developer does not know it. By contrast, a comment like “Check if subtotal is above threshold” next to an `if` statement merely repeats what the code already shows.

A good contract specifies:

- Which input values are allowed and what are the units of measurement?
- How are boundary cases handled?
- Which component is responsible for returning errors or logging?
- Which behaviors can callers rely on?
- Which rules were agreed upon and require asking before changing?

### 6.2. Keep Structure Easy to Locate Responsibilities

A newcomer should be able to find where to change shipping rules without reading hundreds of files. Class, package, method names, and module structure should reveal responsibilities. Do not split every class just to hit a “standard line count” number; splitting wrongly can force readers to jump across many files just to follow one flow.

A positive sign is that **a business change typically has an easily identifiable primary edit location and an explainable impact scope**.

### 6.3. Reduce Knowledge Concentration in One Person

You can use rotating reviews, pair programming as needed, short handover docs, and incident runbooks. Pay attention to the **actual ability to edit and verify code**, not just the number of people with repository access.

Having a clear owner helps prevent omissions; however, if every change must wait for that single person, ownership has become a bottleneck. Code approval rules should fit risk levels and ensure backups when the owner is away.

## 7. Coordination Practices When Code Changes Frequently

Useful measures need to address the exact kind of cost being incurred.

| Common problem | Measures worth considering | Trade-offs and limits |
| --- | --- | --- |
| Multiple PRs editing one large file | Split responsibilities along business boundaries; prefer small, focused PRs. | Splitting too finely creates more interfaces and navigation. |
| Small changes repeatedly break old features | Regression tests focused on contracts, run automatically in CI. | Tests need maintenance; weak tests can create a false sense of security. |
| Reviews take long due to missing context | Describe changes, business decisions, and boundary cases in the PR. | Overly long PR templates lead authors to fill them out perfunctorily. |
| Two teams interpret an API differently | Contract documentation, contract tests, breaking-change announcements. | Managing versions and contracts increases maintenance work. |
| Newcomers frequently break old rules | Document decision rationale, name tests after requirements, explain in reviews. | Documentation can grow stale if not updated alongside changes. |
| One person must approve every change | Reasonable ownership rules, designated backups, cross-training. | Rotating reviews need shared standards to maintain consistency. |
| Frequent releases cause environment failures | Repeatable deployment processes, operational observability, and recovery. | Automation requires upfront investment, testing, and operation. |

### 7.1. Small PRs and Clear Change Boundaries

A PR that simultaneously changes a fee formula, an API format, and a database schema is hard to review. Split them when parts can evolve independently and each part leaves the system in a valid state.

Conversely, forcing an atomic bug fix into multiple interdependent PRs can complicate integration. The goal is not “fewest lines per PR”, but **each change having an easily evaluated rationale, scope, and evidence**.

### 7.2. Assigning Ownership Does Not Mean Creating Silos

A primary team or owner should be designated for a boundary, yet handover must remain possible. In large systems, conventions on ownership and review help identify whom to ask when changing contracts. Those conventions do not replace documentation and tests, nor should they bottleneck every edit.

### 7.3. CI and Testing Support Coordination

An automatically runnable test suite gives editors early signals about a change's impact. With multiple people, the benefit grows because tests become a **shared set of criteria** instead of hard-to-reproduce manual checks.

Still, not every behavior is checked by unit tests. Changes involving databases, integrations, authorization, timing, or compatibility still need additional evidence.

## 8. Avoiding Two Design Extremes

### 8.1. Over-Simplification Despite Evidence of Constant Change

Signs:

- Every campaign modifies multiple locations containing the same constant.
- Rules change often without tests for boundary values.
- Making an edit requires asking the original author which behaviors “must not be touched”.
- APIs or data are changed arbitrarily and break multiple consumers.

Here, maintenance costs have repeated enough to consider separating responsibilities, naming rules, adding tests, or introducing configuration.

### 8.2. Premature Abstraction Before Real Variants Exist

Signs:

- Only one implementation exists, yet multiple interfaces, factories, strategies, and registries are created with no current need.
- A two-line rule is scattered across multiple packages.
- Every change requires editing abstract layers even though only one behavior exists.
- No one can explain the concrete value of the extension layer over a direct implementation.

Abstraction is useful only when it **clarifies a genuinely stable boundary or isolates an existing variant**. When it is not yet known what will change, understandable code with tests and clear dependency boundaries is usually a better starting point.

### 8.3. Do Not Equate All Types of “Flexibility”

| Actual need | Reasonable change to consider | What to avoid |
| --- | --- | --- |
| Only price threshold changes per campaign | Validated parameter or configuration. | A rule engine for a single comparison. |
| Two fee calculation methods are in use | Two clearly named strategies if they genuinely isolate behavior. | One long shared function with a tangle of obscure flags. |
| Multiple services must preserve data format | Contracts and compatibility tests. | Quietly changing the API because “it was only a few lines”. |
| A team hands over maintenance | Decision docs, test run instructions, and clear ownership. | Rewriting everything into a new architecture just to make handover “easier”. |
| Speculating there may be 20 variants in the future | Collect real examples and keep safe refactoring feasible. | Building 20 unused extension points in advance. |

## 9. A Decision Method Usable in Reviews

Before adding an abstraction layer, tool, or maintenance process, answer in sequence:

**Step 1 — Name the change that is occurring.** Is a value, a rule, an external interface, or infrastructure changing? How many times and over what period? Is there enough data or is it just speculation?

**Step 2 — Identify people and impact scope.** Who directly edits? Who needs to understand, review, operate? How many components call the module? Do bugs affect users or critical data?

**Step 3 — Pinpoint the actual cost.** Where is each change spending time: finding edit locations, understanding behavior, updating tests, waiting for reviews, integrating, releasing, or fixing regressions?

**Step 4 — Choose the smallest improvement that addresses that cost.** It might just be renaming, turning a constant into a parameter, adding regression tests, writing a contract doc, or extracting a class. Increase architectural complexity only when there is verifiable benefit.

**Step 5 — Define signals to re-evaluate.** After a few change cycles, have edit time, regression bugs, and time waiting for explanations decreased? Have extra sync steps, configuration, or hard-to-follow paths emerged?

A way to articulate the trade-off in a review:

> “The shipping fee policy changed parameters in the last four campaigns, while the algorithm stayed the same. Extracting the two parameters into `ShippingPolicy` reduces source code edits per campaign. Reading configuration remains at the initialization layer and needs tests confirming valid values. We do not need a strategy framework yet because there are not two different fee algorithms.”

This argument shows **evidence of volatility, the chosen measure, benefits, and costs**, helping reviewers evaluate the decision rather than debating architectural preferences.

## 10. Case Study Exercise

A team manages an invoicing service. Over six months:

- The invoice-number generation algorithm has barely changed.
- Display templates and information labels are updated nearly every week.
- Three teams must coordinate because the service is used by the admin portal, customer app, and reconciliation system.
- Every template update currently requires editing multiple places; sometimes the admin portal and PDF output display differently.

**Questions:**

1. Which part has high change frequency, and which part is stable?
2. Why does the number of consuming teams matter even if only one team edits the core code?
3. Where should improvements be tried first, and what evidence is needed to know it improved?
4. Is it necessary to split the entire service into multiple microservices?

**Analysis hints:**

- **High volatility:** display templates and labels; **stable:** number generation algorithm. Avoid putting frequently changing parts and stable parts into the same configuration/release mechanism without good reason.
- Dependent teams need clear **data contracts and compatibility handling**. A rare change to the invoice number format can impact many consumers.
- You can start with **a single template definition source**, separating display data from the algorithm where sensible, and adding tests comparing outputs across consuming channels. First confirm whether the two channels are actually supposed to display identically per product requirements.
- There is insufficient evidence to conclude microservices are needed. Measure maintenance difficulty, contention levels, and independent deployment needs before taking on network, operational, and data-consistency costs.

## 11. Daily Evaluation Checklist

- [ ] I have identified the exact code unit and type of change to optimize, rather than looking at total repository commits.
- [ ] I know who directly edits, who reviews/operates, and which components depend on the module's contract.
- [ ] I distinguish between requirements that have actually occurred and hypothetical future possibilities.
- [ ] Important rules are clearly expressed via names, interfaces, and meaningful tests.
- [ ] I have weighed the costs of reading, editing, verifying, integrating, handing over, and operating when proposing structure.
- [ ] The new solution genuinely makes an observed category of change cheaper.
- [ ] Added abstractions or configuration deliver clear benefits exceeding their maintenance cost.
- [ ] When multiple people collaborate, appropriate contracts, review responsibilities, and bug reproduction methods exist.
- [ ] I can explain why the solution is simple enough for now and when it should be re-evaluated.

## 12. Conclusion

**Change frequency** determines how often a maintenance cost repeats. **Number of maintainers and dependents** determines how much shared understanding, contract stability, and coordinated change verification are required. These two factors shift the relative value of simplicity, testability, documentation, modularity, and development workflows.

In **CODE_QUALITY_FUNDAMENTALS**, code quality has no single fixed form applicable to every project. Quality code is code that is **reliable, understandable, and changeable for the people and types of changes that actually exist**. Start with a clear design, observe real change costs, and invest in the actual pain points—avoiding both neglecting bug-prone code and building unneeded complexity.
