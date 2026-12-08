# Distinguishing Bugs, Code Smells, Convention Violations, and Technical Debt

In software development, a piece of code can run incorrectly, be hard to read, break conventions, or make future changes expensive. These four phenomena all relate to code quality, yet they are not synonymous. Distinguishing them properly helps the team choose the right fix, priority, and verification criteria.

This lesson belongs to the **Introduction** section of **CODE_QUALITY_FUNDAMENTALS**, focusing on the attributes that determine whether source code is **reliable, understandable, and easy to change**.

## 1. Four Core Concepts

### 1.1. Bug / Defect: Code Does the Wrong Thing

A **bug** occurs when software fails to meet a defined requirement, business rule, or quality attribute. A bug can produce wrong outputs, throw exceptions, corrupt data, open a security hole, or violate a committed performance threshold.

Example: the requirement states "orders of 500,000 VND or more get free shipping," yet the code grants free shipping only when the subtotal is **greater than** 500,000 VND. For an order of exactly 500,000 VND, the fee is wrong: this is a boundary bug.

Distinguish **defect** (a flaw in code or design) from **failure** (an incorrect manifestation observed at runtime). A defect may not surface as a failure yet because its trigger condition has not occurred. Conversely, before labeling something a bug, confirm expected behavior against requirements, API contracts, or business decisions.

Signs to recognize:

- A verifiable discrepancy between **actual output** and **expected output**.
- Reproducible conditions, input data, and impact can be described.
- Usually demonstrated via a failing test case, logs, or an incident report.

**How to handle:** fix the faulty logic or condition; add regression tests so the bug does not return. Priority depends on impact and likelihood, not merely the number of lines to change.

### 1.2. Code Smell: Structural Signal That May Cause Friction

A **code smell** is a sign in code organization or expression suggesting the design may be hard to understand, test, extend, or maintain. A code smell by itself **does not prove the program is running wrongly**.

Common examples:

- **Long Method:** one method handles many responsibilities, requiring scrolling through hundreds of lines to understand.
- **Duplicated Code:** the same calculation rule appears in multiple places, raising the risk of incomplete edits.
- **Magic Number:** numbers like 500_000 or 30_000 appear directly in multiple branches without names explaining their meaning.
- **Large Class / God Class:** a single class accesses data, applies business logic, formats output, and sends notifications.
- **Feature Envy:** a method repeatedly accesses another object's internal data to do most of that object's work.

A code smell is a **signal to investigate**, not an automatic verdict. For instance, two identical lines do not always need abstraction: they may represent two independent business rules expected to evolve differently. Design quality must be judged in the context of real change.

**How to handle:** controlled refactoring, such as naming constants, extracting methods, consolidating shared rules, or splitting responsibilities. When refactoring properly, **external behavior stays unchanged**; existing tests help prove it.

### 1.3. Convention Violation: Not Following Agreed Standards

A **convention violation** occurs when code does not follow naming rules, formatting, import ordering, file organization, or coding guidelines adopted by the project.

For example, in a Java project applying **lowerCamelCase** for method names, **calculate_fee()** violates the convention even though it compiles and computes accurately. Another team might have valid exceptions or different conventions; rely on the **project's actual standard**, not personal preference.

Common violations include whitespace, indentation, line length, variable names, import order, and declaration layout. Formatters, linters, and CI checks are well suited for catching mechanizable violations.

**How to handle:** rename, format, or adjust per conventions, preferring automated tools when safe. For renaming public APIs, check callers, compatibility, and impact scope instead of treating it as purely cosmetic.

### 1.4. Technical Debt: Future Cost from Technical Choices or Backlog

**Technical debt** is the burden a team will pay when developing, operating, or changing a system due to a technical solution ill-suited for long-term needs. Debt can be taken on deliberately to hit a release milestone, or accumulate unintentionally from missing knowledge, shifting requirements, and outdated past decisions.

Example: to meet a release deadline, a team copies shipping fee logic into three services instead of building one unified rule source. The system calculates accurately today, yet every fee change requires editing three places, risking drift and extra testing work. **Extra cost on each change** is the "interest" on the debt; consolidating and verifying the rule is paying down principal.

Not every shortcut is bad debt. A temporary choice with clear boundaries, tracking, and a cleanup plan can be business-sensible. What matters is **cost, risk, and control over the debt**, not whether a perfect solution was built on day one.

**How to handle:** record location, rationale, consequences, and trigger points for repayment; prioritize payoff by actual friction caused. Some debt should be paid immediately; other debt can wait until touching the related code area.

## 2. Quick Comparison Table

| Criterion | Bug | Code Smell | Convention Violation | Technical Debt |
| --- | --- | --- | --- | --- |
| Main question | Does behavior violate requirements? | Does structure hinder understanding or change? | Does code deviate from agreed style? | What future cost does this choice or backlog create? |
| Typical evidence | Failing test, wrong result, production incident | High complexity, duplication, hard to test | Style rules, linter/formatter warnings | Decision history, repeated edit costs, accumulated risk |
| Does it necessarily make the program run wrongly? | Deviates from defined requirements/attributes | No | No | Not necessarily |
| Primary action | Fix behavior and add regression tests | Refactor while preserving behavior | Fix per conventions, automate where fitting | Reduce or manage debt based on impact |
| Verification of resolution | Bug test passes; behavior is right | Code easier to read/test/change, tests still pass | Convention check passes | Expected cost/risk drops, clear completion criteria |

**Note:** these are four *lenses*, not four mutually exclusive buckets. A single piece of code can simultaneously contain a bug, a smell, and signs of technical debt. Pick the label matching **the issue you want to solve** and note the other relationships when relevant.

## 3. End-to-End Java Example

Suppose a business specification states:

- Standard shipping fee is **30,000 VND**.
- VIP customers **or** orders with a total of **500,000 VND or more** get free shipping.
- Order total is non-negative.

An initial implementation:

~~~java
final class ShippingFeeCalculator {
    int calculate_fee(int orderTotalVnd, boolean isVip) {
        int fee = 30_000;

        if (orderTotalVnd > 500_000) {
            fee = 0;
        }
        if (isVip) {
            fee = 0;
        }

        return fee;
    }
}
~~~

**Analyzing each phenomenon:**

1. **Bug:** the condition **orderTotalVnd > 500_000** misses the exact 500,000 case. For a non-VIP customer, input 500,000 returns 30,000 instead of 0. Additionally, the code does not check negative totals under the input assumption; this counts as a bug only if the contract requires the method to reject negative values.
2. **Code smell:** business numbers sit directly inside the method body without explanatory names; **fee = 0** is assigned in two branches. For a tiny rule, this duplication is minor, yet becomes inconvenient if the policy grows more complex.
3. **Convention violation:** the method name **calculate_fee** breaks the lowerCamelCase convention used in this example.
4. **Technical debt:** suppose to ship on time, the team copied this exact logic across multiple services and deferred unifying the policy. That decision and ongoing maintenance cost constitute technical debt. **Looking at this single method alone is not enough to conclude debt exists.**

Improved version after fixing the bug and clarifying structure:

~~~java
final class ShippingFeeCalculator {
    private static final int FREE_SHIPPING_THRESHOLD_VND = 500_000;
    private static final int STANDARD_SHIPPING_FEE_VND = 30_000;

    int calculateFee(int orderTotalVnd, boolean isVip) {
        if (orderTotalVnd < 0) {
            throw new IllegalArgumentException(
                    "orderTotalVnd must not be negative");
        }

        if (isVip || orderTotalVnd >= FREE_SHIPPING_THRESHOLD_VND) {
            return 0;
        }
        return STANDARD_SHIPPING_FEE_VND;
    }
}
~~~

Regression test example using JUnit 5 (illustrative; requires JUnit 5 in the project to run):

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator =
            new ShippingFeeCalculator();

    @Test
    void waivesShippingAtExactThreshold() {
        assertEquals(0, calculator.calculateFee(500_000, false));
    }

    @Test
    void waivesShippingForVipBelowThreshold() {
        assertEquals(0, calculator.calculateFee(100_000, true));
    }

    @Test
    void chargesStandardFeeBelowThreshold() {
        assertEquals(30_000, calculator.calculateFee(499_999, false));
    }

    @Test
    void rejectsNegativeTotal() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculateFee(-1, false));
    }
}
~~~

The test at **exactly 500,000** directly catches the bug. Renaming the method and extracting numbers into constants improves readability. However, if logic remains copied across multiple services, **system-level technical debt has not been resolved**; you must inspect where the rule is used and establish a suitable single source of truth.

## 4. How Do the Concepts Relate?

### 4.1. Code Smells Can Raise Bug Risk

Overly long methods, deep branching, or duplicated rules across places make modifiers more likely to miss edge cases. This raises the **probability of bugs**, though a smell does not automatically become a bug if the program currently meets requirements.

### 4.2. Code Smells Can Signal Technical Debt

Copying logic across services is both **duplicated code** and potentially **technical debt** when the team knows the future synchronization cost and chooses to defer cleanup. Code smell describes a **pattern in the code**; technical debt emphasizes **cost and consequences over time**.

### 4.3. Convention Violations Can Coexist with Bugs or Smells

A non-standard method name can make code harder to search, yet renaming does not fix calculation bugs. Conversely, well-formatted code can still violate business logic. Never rely on linter metrics as sole proof of correctness.

### 4.4. Deferred Bugs Are Not Always Equal to All Technical Debt

A bug sitting in the backlog is an **unfixed defect**. If a team deliberately accepts a workaround or defers technical improvements that create future maintenance cost, that decision may need to be **managed as debt**. Keep tracking bug severity separately, especially when money, data, or security is involved.

## 5. Triage Workflow During Reviews or Alerts

When encountering a code issue, follow this order:

**Step 1 — Check behavior and requirement sources.** Describe inputs, outputs, business rules, API contracts, or non-functional requirements. If a verifiable discrepancy exists, log a **bug** with reproduction steps. When specs are unclear, check with business stakeholders before declaring output wrong.

**Step 2 — Evaluate readability and changeability.** If code is currently correct yet requires decoding implicit conditions, mixes responsibilities, or resists testing, note a **code smell**. Describe the concrete friction rather than just writing "bad code."

**Step 3 — Check project conventions.** If an explicit guideline is broken, log a **convention violation**, cite the rule, and prefer automated formatters/linters. Avoid turning personal opinions into mandatory rules.

**Step 4 — Assess accumulated cost.** Ask why the current design exists, how many places an edit touches, how often it changes, and the risk of continuing to defer. When future cost is clear, record **technical debt** along with impact and planned remediation.

**Step 5 — Apply multiple labels if multiple problems truly exist.** For example, "boundary condition bug" needing an immediate fix and "debt from duplicated policy" needing a separate task. Do not use a single label to obscure distinct impacts.

You can write a finding using a short template: **Phenomenon → Evidence → Impact → Action → Done Criteria**. Example: "Shipping fee bug at 500,000 VND → threshold test returns 30,000 instead of 0 → overcharging → change > to >= and add test → boundary tests pass."

## 6. Prioritize by Impact, Not by Label

| Situation | Suggested Priority | Rationale and Action |
| --- | --- | --- |
| Bug causing wrong charges, data loss, or security exposure | Very high | Contain impact, fix root cause, test, and monitor post-release |
| Rare bug, minor impact, with a workaround | Based on real risk | Evaluate frequency, scope, and deferral cost |
| Code smell in frequently modified code | High when preparing related edits | Refactor incrementally, guard behavior with tests |
| Code smell in stable, rarely touched code | Monitor | Avoid big refactors without clear payoff |
| Low-risk formatting violation fixable automatically | Automate via tooling/CI | Reduce manual debates, keep codebase consistent |
| Technical debt forcing multi-place edits on every change | High if "interest" grows fast | Estimate cost, schedule payoff timing and owner |

A practical prioritization model evaluates **impact × likelihood × blast radius**, then weighs fix effort and regression risk. There is no absolute rule like "every bug always beats every debt item": debt that slows every release may deserve fixing ahead of a tiny UI glitch.

## 7. Common Confusions

**"Zero linter warnings means zero quality issues."** False. Linters detect a specific rule set; they do not prove business correctness or maintainable architecture.

**"A code smell means we must refactor immediately."** Not necessarily. Evaluate context, change frequency, benefit versus risk, and existing test coverage.

**"Working code has no technical debt."** False. Technical debt often shows up most clearly when adding features, modifying rules, or operating the system, even when current behavior works.

**"Convention violations are functional bugs."** Not by default. Non-standard naming usually does not alter runtime output, though it can hinder maintenance or fail CI if strict rules are enforced.

**"Fixing a bug means the debt is paid off."** Not necessarily. Fixing a boundary condition in one copy does not solve having the same logic duplicated across services.

**"Technical debt always comes from sloppy developers."** Untrue. Debt also stems from shifting product goals, time constraints, technology dependencies, and growing domain understanding. What matters is making impact explicit and managing it transparently.

## 8. Principles for Applying in Projects

When evaluating source code, combine four groups of evidence:

1. **Correctness:** requirements, test cases, real data, boundary conditions.
2. **Understandability:** clear responsibilities, meaningful names, sensible structure, controlled dependencies.
3. **Consistency:** agreed code style, formatters, linters, and review practices.
4. **Long-term changeability:** number of places requiring edits, verification cost, regression risk, and open technical decisions.

For any finding, state **what happens, where the evidence is, and why it matters**. This avoids subjective arguments, picks the right remedy, and keeps the focus of code quality clear: **reliable at runtime, clear when read, and safe to change as requirements evolve**.
