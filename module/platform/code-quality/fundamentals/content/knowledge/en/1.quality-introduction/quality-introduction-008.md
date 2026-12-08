# The Role of Design, Testing, Tooling, and Review in Code Quality

## Learning Objectives

After this lesson, you will be able to:

1. Explain why code quality must be built in from design and verified continuously throughout development.
2. Distinguish the roles of **design**, **testing**, **automated tooling**, and **code review**.
3. Choose the right technique for each risk type: wrong business logic, hard-to-change dependencies, integration failures, security vulnerabilities, or change-induced regressions.
4. Apply these four activities to a small Java change and identify signals showing the process is effective.

In the **CODE_QUALITY_FUNDAMENTALS** module, code quality is viewed through a program's ability to **work correctly, be understandable, be modifiable, be verifiable, and remain sufficiently secure and reliable** for its usage context. Compiling cleanly or passing a sample input is not enough to assert these attributes.

## 1. Four Activities Answer Four Different Sets of Questions

Suppose a team needs to add a free-shipping rule for qualifying orders. The change looks small, yet raises many questions: is the free-shipping condition defined in one place; what happens just below the threshold; does it affect current promo codes; will someone spot missed edge cases?

| Activity | Core Question | Contribution to Quality | Limitations to Remember |
| --- | --- | --- | --- |
| **Design** | How should responsibilities, data, and dependencies be organized? | Reduces complexity, isolates change, clarifies rules and extension points | A sound design can still be implemented wrongly |
| **Testing** | Does the system produce expected behavior in selected scenarios? | Catches deviations, guards behavior during edits, provides repeatable evidence | Cannot cover all inputs and cannot prove complete absence of bugs |
| **Tooling** | Which rules and signals can be checked consistently, quickly, and repeatedly? | Catches mechanical issues early, flags risks, standardizes CI feedback | Can miss semantic bugs or produce noisy warnings |
| **Review** | Does the change match intent, fit context, and stay maintainable? | Adds human judgment on domain, design, security, and readability | Depends on context quality and reviewer focus |

These activities **complement** rather than replace one another. Design makes systems testable; testing gives feedback on design and implementation; tooling runs frequent checks; review evaluates nuances hard to codify into automated rules.

### Quality Is Multi-Attribute, Not a Single Number

- **Correctness:** results match business rules, including boundary conditions and invalid inputs.
- **Maintainability:** others can read, locate edit points, and make changes with minimal ripple effects.
- **Reliability:** sensible handling of errors, abnormal states, and interactions with external systems.
- **Security:** proper control of input validation, access permissions, and sensitive data.
- **Performance:** meets practical needs at acceptable resource cost.

No single technique optimizes every attribute. For example, adding many abstraction layers can increase swappability while making a simple flow harder to trace. Quality choices must rest on specific risks and needs.

## 2. Design: Preventing Complexity Before It Spreads

Design is how responsibilities, boundaries, data, and contracts are divided across parts of a program. The goal is not creating lots of classes or applying as many design patterns as possible, but making intent clear and change scope predictable.

### Pragmatic Design Principles

**Clear responsibility and high cohesion.** A component should have a relatively focused reason to change. Billing code does not need to simultaneously open database connections, send emails, and format HTML. When responsibilities mix, testing a tiny rule drags in heavy configuration and side effects.

**Reduce unnecessary coupling.** Place dependencies at appropriate boundaries. For example, shipping fee logic can receive order data and pricing policies, while the application layer handles database access. Database changes then barely affect fee rules.

**Explicit contracts and invariants.** Define valid inputs, expected outputs, and behavior on bad data. Questions like "can quantity be zero?" or "can price be negative?" should be answered close to the relevant data.

**Simplicity for current needs.** Name things to express intent; avoid duplicating business rules; add interfaces or extension mechanisms only when concrete benefits exist. Separating pure calculations from I/O operations usually delivers clearer value than adding an unneeded abstraction layer.

### Java Example: Keeping Billing Rules Readable and Testable

Consider a component calculating line-item subtotals before tax, discounts, and shipping. We want to reject invalid lines and keep the math independent of databases or system clocks.

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public final class OrderCalculator {

    public record Line(String productId, int quantity, BigDecimal unitPrice) {
        public Line {
            Objects.requireNonNull(productId, "productId");
            Objects.requireNonNull(unitPrice, "unitPrice");

            if (productId.isBlank() || quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }

        public BigDecimal amount() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    public BigDecimal subtotal(List<Line> lines) {
        Objects.requireNonNull(lines, "lines");

        return lines.stream()
                .map(Line::amount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
~~~

Here, the **Line** type protects invariants: non-blank product ID, positive quantity, non-negative unit price. **OrderCalculator** simply sums valid lines. Using **BigDecimal** avoids binary representation errors of **double** in many decimal calculations; rounding rules and decimal scale must be defined separately when business rules require them.

This example uses Java 17 or newer (due to **record**). A real system must still decide the return value for an empty order, currency units, and where taxes/discounts apply. Those decisions belong to the contract and should not be hidden in code implementation details.

### Signs That Design Is Causing Friction

| Sign | Common Consequence | Improvement Direction |
| --- | --- | --- |
| One method calculates, writes data, and calls APIs | Slow tests, hard to isolate bug causes | Separate pure computation from external operations |
| One rule copied across multiple places | Missing one branch during edits causes inconsistent behavior | Assign a clear owner for the rule and reuse via clean interface |
| Many boolean flags driving tangled branches | Combinatorial explosion, unclear state | Name states explicitly or split cases by domain meaning |
| Deep abstraction for a single scenario | Readers must traverse many classes to follow flow | Simplify structure until concrete extension needs arise |

## 3. Testing: Providing Evidence of Behavior

Testing answers "under these conditions, does the outcome honor the contract?" A good test describes observable behavior and fails when that behavior breaks. Tests only confirm the scenarios they cover; choosing scenarios by risk matters far more than counting test cases.

### Common Testing Levels

| Test Level | Scope | Example in Order System |
| --- | --- | --- |
| **Unit test** | A small unit of logic with isolated dependencies | Summing order lines, rejecting quantity 0 |
| **Integration test** | Collaboration among real components | Writing and reading orders via repository with a test database |
| **Contract test** | Communication commitment between provider and consumer | API returns expected schema, error codes, and required fields |
| **End-to-end test** | Business flow spanning multiple system parts | Customer places order, runs test payment, receives confirmation |

Unit tests are usually fast and pinpoint defect locations fairly clearly. Integration tests catch mistakes in configuration, queries, data mapping, and communication. End-to-end tests verify key journeys yet can be slow and sensitive to environment state. Balance across levels based on architecture and product risk rather than a fixed ratio.

### Writing Tests Around Behavior, Boundaries, and Invalid Inputs

Example using JUnit Jupiter (JUnit 5) to test the component just designed:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderCalculatorTest {
    private final OrderCalculator calculator = new OrderCalculator();

    @Test
    void sumsValidLines() {
        var lines = List.of(
                new OrderCalculator.Line("A", 2, new BigDecimal("40.00")),
                new OrderCalculator.Line("B", 1, new BigDecimal("70.00")));

        assertEquals(new BigDecimal("150.00"), calculator.subtotal(lines));
    }

    @Test
    void emptyOrderHasZeroSubtotal() {
        assertEquals(BigDecimal.ZERO, calculator.subtotal(List.of()));
    }

    @Test
    void rejectsZeroQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> new OrderCalculator.Line("A", 0, new BigDecimal("40.00")));
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(IllegalArgumentException.class,
                () -> new OrderCalculator.Line("A", 1, new BigDecimal("-1.00")));
    }
}
~~~

This test suite covers the normal case, an empty list, and two invalid conditions. Next risks might include **null** inputs, resource exhaustion on huge lists, rounding rules, or threshold discounts. Only write extra tests once the corresponding contract is clear; never turn accidental program behavior into a business requirement.

A simple structure is **Arrange – Act – Assert**: set up data, execute behavior, verify outcome. Test names should explain what went wrong when failing. For example, "rejectsZeroQuantity" immediately tells a modifier which rule broke.

### Coverage Does Not Equal Test Quality

Line or branch coverage shows which code paths executed, not whether outcomes were asserted properly. A test running through a method without meaningful assertions raises coverage yet catches no bugs. Treat coverage as a **signal for gaps**, combined with assertion quality, boundary cases, side effects, and business risks.

When a bug occurs in production, a helpful workflow is: reproduce the bug with a failing test, fix the root cause, and keep the test to prevent regressions. Avoid altering tests merely to legitimize wrong outputs.

## 4. Tooling: Fast, Consistent, Repeatable Feedback

A team should not rely on reviewers memorizing formatting rules, syntax pitfalls, vulnerable dependencies, or static warnings. Tools automate checks expressible as rules and run repeatedly both locally and in CI (continuous integration).

### Tool Categories and Purposes

| Category | Examples in Java Ecosystem | What It Detects or Supports |
| --- | --- | --- |
| Formatter | Spotless, google-java-format | Consistent code layout, fewer formatting debates |
| Code rules | Checkstyle, PMD | Naming conventions, structural rules, notable code patterns |
| Static analysis | SpotBugs, Error Prone | Potential bug patterns without running the program |
| Testing and metrics | JUnit, JaCoCo | Automated test execution, coverage reporting |
| Dependency & security analysis | OWASP Dependency-Check, secret scanners | Advisories for known vulnerable libraries or secret leaks |
| Continuous integration | Jenkins, GitHub Actions, GitLab CI | Runs checks on changes and publishes results |

This list illustrates tool types, not a mandate to adopt every tool. Each tool differs in detection scope, configuration, speed, and false-positive rate. Warnings require contextual review; not every warning represents a real bug.

### Example Feedback Flow for a Pull Request

~~~mermaid
flowchart TD
    A[Code and test changes] --> B[Formatter and code rules]
    B --> C[Build and unit tests]
    C --> D[Static analysis and dependency checks]
    D --> E[Appropriate integration tests]
    E --> F[Code review]
    F --> G[Merge when criteria are met]
    B --> H[Fix feedback]
    C --> H
    D --> H
    E --> H
    F --> H
    H --> A
~~~

The flow above illustrates check gates; in practice, independent jobs can run in parallel to cut wait times. Run fast checks before or alongside slower ones, and ensure failures truly block the protected step. For bugs appearing only in real integrations, passing unit tests alone is insufficient.

### Using Tools Responsibly

1. **Set clear rules:** everyone knows what blocks a merge versus what is an advisory warning.
2. **Keep results reproducible:** pin or control tool, dependency, and config versions; avoid "green on my machine, red on yours."
3. **Triage warnings by risk:** prioritize issues with concrete evidence, high impact, or easy exploitability; document rationale when granting exceptions.
4. **Watch feedback speed:** overly slow pipelines delay feedback and raise fix costs.
5. **Do not game tool scores:** fix the underlying cause; never delete assertions, disable critical checks, or raise thresholds arbitrarily just to make CI green.

For instance, formatters remove noisy whitespace diffs from pull requests. Once mechanical details are automated, reviewers gain time to focus on correctness and design choices.

## 5. Code Review: Evaluating Context That Machines Struggle to Understand

Code review is the activity where one or more peers read a change, question intent, and inspect impact. A good review does not merely hunt for "ugly code," but confirms **the right problem is solved properly**, edge cases are handled, and future maintainers can understand the decisions.

### What Should the Change Author Provide?

An easy-to-review pull request typically states: the problem or requirement, before/after behavior, change scope, verification steps, key design decisions, and remaining risks. If the change affects data, APIs, or deployment config, explain the impact so reviewers do not have to guess from raw diffs.

Example short change description:

> **Requirement:** Order lines must have positive quantity. **Before:** data with quantity 0 could pass into subtotal calculation. **After:** creating an invalid line throws IllegalArgumentException. **Verification:** added unit tests for zero quantity, multi-line sums, and empty orders.

### What Should Reviewers Ask?

- **Domain:** do outputs match requirements and edge cases? Is the rule duplicated elsewhere?
- **Design:** does the change place responsibilities cleanly? Does it couple components unnecessarily?
- **Security:** are inputs, permissions, sensitive data, errors, and returned messages handled safely?
- **Testing:** would tests fail on a real bug? Are critical integration or regression cases missing?
- **Operations:** if failures occur, are detection, tracing, and recovery adequate? Is the change compatible with existing data?
- **Understandability:** do names, separation, and docs help the next reader grasp intent?

Feedback should be specific and reasoned, e.g., "Zero quantity must be rejected per Line's contract; please add a test for this input," rather than "Code isn't clean." Separate mandatory fixes from style suggestions. Authors should also explain valid trade-offs with technical reasoning. Review is a two-way conversation and an opportunity to share system knowledge.

### Review Is Not the Only Line of Defense

When a pull request is huge, mixes refactoring with behavioral changes, or lacks reproduction instructions, reviewers struggle to evaluate it. Break changes into meaningful pieces, use automated checks to reduce noise, and highlight high-risk areas. One approval does not replace integration testing or post-deploy monitoring.

## 6. Combining the Four Activities in a Real Change

Suppose we need to add the rule: **orders with a subtotal of 500,000 VND or more get free shipping**, while lower orders pay 30,000 VND. This is a hypothetical practice example; actual rules must be confirmed by business owners.

**Step 1 — Clarify the contract.** Is "subtotal" before or after promotions? Do orders equal to the threshold qualify? How are empty orders, foreign currencies, or cancelled orders handled? These questions must be clarified before coding.

**Step 2 — Design responsibilities.** Put fee calculation into a separate component receiving subtotal and fee policy, keeping it from calling databases or shipping APIs directly. Keep the threshold rule in one place so UI and API do not calculate differently.

**Step 3 — Pick boundary tests.** Test at least subtotals of **499,999**, **500,000**, and **500,001** VND; confirm invalid inputs follow the contract; add integration tests if touching order-to-shipping wiring.

**Step 4 — Run automated checks.** Formatters and builds ensure baseline consistency; unit tests verify the rule; static analysis and dependency scans surface extra risks; integration checks confirm components connect properly.

**Step 5 — Review the change.** Reviewers verify the threshold, promotion timing, rule ownership, and test sufficiency. If review reveals "subtotal" is interpreted differently across teams, go back to clarify the contract.

**Step 6 — Monitor after integration.** Watch error rates and unusual fee charges; retain regression tests after fixing any bug. Operational feedback may drive adjustments to design and test suites.

Crucially, these steps form a **feedback loop**. A hard-to-write test may expose tight I/O coupling; recurring warnings may suggest an architectural rule; review comments may uncover an unclarified business edge case. When new facts emerge, revisit the relevant step rather than treating the process as a one-way assembly line.

## 7. Choosing Investment Level by Risk

Not every change needs the same verification effort. Fixing typos in docs and changing a billing algorithm carry vastly different stakes. Consider:

| Situation | Reasonable Priority |
| --- | --- |
| Renaming internal variable, no behavioral change | Formatter, build/relevant tests, quick review for clarity |
| Changing pricing, tax, or access-control rules | Clarify contract, boundary & error-branch tests, deep business/security review |
| Changing database queries or mappings | Integration tests on representative environment, data compatibility & performance checks |
| Adding dependencies or upgrading library versions | Vulnerability/dependency scan, compatibility tests, license check per project policy |
| Changing inter-service communication | Contract/integration tests, timeout & error handling, rollout/recovery review |

A single metric like high coverage, zero static warnings, or many approvals does not capture full quality. Combine **pre-integration** signals (failing tests, feedback turnaround, valuable review catches) with **post-deploy** signals (escaped defects, change-failure rate, recovery time) and read them in context. Avoid rewarding or penalizing based on one score, which pushes teams to game metrics instead of improving the product.

## 8. Self-Practice Exercise

A teammate proposes writing the following method to calculate shipping fees:

~~~java
double shippingFee(double subtotal) {
    if (subtotal > 500000) {
        return 0;
    }
    return 30000;
}
~~~

Answer on your own:

1. **Design:** Which condition and data type need changing if the rule is "from 500,000 VND"? Where should negative inputs be handled? Should threshold and fee move to config/policy if they change often?
2. **Testing:** Propose at least four test cases, including values just below, equal to, and above the threshold. State expected outputs.
3. **Tooling:** Which tool catches syntax/type errors? Which tool automatically runs your tests? Will static analysis reliably catch the mismatch between "from" and "greater than"?
4. **Review:** How would you write a concrete review comment so the author understands the business bug and how to verify the fix?

**Self-check hints:** In the hypothetical rule from Section 6, exactly 500,000 VND must get free shipping. Thus the current **>** condition has a boundary bug. Tools unaware of business requirements struggle to detect this without tests or custom rules. When handling money in Java, consider **BigDecimal** and explicitly define currency units and rounding policies.

## Key Takeaways

**Design** lowers the risk of building hard-to-change systems; **testing** provides repeatable evidence of behavior; **tooling** keeps feedback fast and consistent; **review** adds contextual judgment and shared knowledge. Strong code quality emerges when these four activities connect into a continuous learning and error-correction loop matched to real system risk.
