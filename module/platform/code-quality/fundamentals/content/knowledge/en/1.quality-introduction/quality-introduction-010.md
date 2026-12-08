# Roadmap from Identifying Issues to Evidence-Backed Improvement

A piece of code can run fine today yet create friction for upcoming changes: updating one rule touches multiple places, old bugs keep resurfacing, or every edit takes a long time to verify. Conversely, a long piece of code is not automatically an urgent problem if it is stable, easy to verify, and rarely changes.

In **Code Quality Fundamentals**, quality improvement is an intentional process: **spot signals → verify the issue → establish a baseline → select a suitable change → verify results → record evidence**. The goal is making the system more understandable, changeable, and reliable in its real context, rather than merely making code "prettier" by personal taste.

## 1. Defining "Quality" by the Impact to Improve

Code quality has multiple dimensions, and each dimension requires appropriate evidence:

| Quality Dimension | Question to Answer | Usable Evidence |
| --- | --- | --- |
| **Correctness** | Does the feature yield right results, including edge cases? | Behavioral tests, reproducible defects, acceptance criteria |
| **Maintainability** | Can one rule be understood and edited with minimal ripple effects? | Change scope, number of places holding the same rule, review feedback, change-related bug history |
| **Testability** | Can outcomes be checked independently and stably? | Automated tests, component isolation, flaky test rate |
| **Performance** | Does the program meet time and resource requirements? | Response time, throughput, memory, query count for the same workload |
| **Reliability** | Does the system stay stable under errors or real load? | Incidents, error rate, recovery time, fault-path experiments |
| **Security** | Are data and operations handled within security constraints? | Access checks, malformed input tests, security analysis, risk assessment |

No single number fully represents quality. For example, **high test coverage** does not guarantee tests verify the right requirements; **high complexity** is a signal to examine, not automatic proof of a bug. Before editing, identify which impact is causing cost or risk for users and the engineering team.

## 2. Process Map from Detection to Confirmation

```mermaid
flowchart TD
    A[Observe quality signal] --> B[Isolate and verify issue]
    B --> C{Concrete issue worth addressing?}
    C -- Unclear --> D[Collect more data or monitor]
    D --> B
    C -- Yes --> E[Write hypothesis and success criteria]
    E --> F[Record baseline and guard tests]
    F --> G[Make small, controllable change]
    G --> H[Test, re-measure, and compare]
    H --> I{Criteria met with no regressions?}
    I -- Not yet --> J[Analyze, adjust, or revert]
    J --> G
    I -- Yes --> K[Record evidence in review and keep monitoring]
```

These steps form a loop. When outcomes fall short, the team should revisit the hypothesis or measurement method; do not keep pushing forward merely because effort was already invested in the first attempt.

## 3. Step 1 — Spot Signals and Verify the Issue

Initial signals can come from bug reports, user feedback, code review comments, automated tests, static analysis tools, or repeated maintenance friction. Distinguish a **signal** from a **verified issue**:

| Observed Signal | What Needs Verification? | Example of Concrete Impact |
| --- | --- | --- |
| One business rule appears in multiple places | Can copies diverge during changes? | Updating a fee rate in one method while missing another |
| A long method with many branches | Which branches are hard to read, easy to miss, or untested? | Fixing one case breaks another |
| A test fails intermittently | Does it depend on timing, execution order, data, or environment? | Unstable CI errors erode trust in alerts |
| An API has high response time | Which path is slow, on what dataset and load? | Response time exceeds agreed target |
| Many static analyzer warnings | Which warnings correspond to real risks? | Invalid input enters a critical execution path |

A clear problem statement has three parts: **context**, **reproducible symptom**, and **impact**. For example:

> In shipping fee calculation, the same weight threshold is checked in two branches. When adjusting the rate table, a modifier must sync multiple values; missing one branch can cause two shipping modes to behave inconsistently.

That states a concrete risk. Saying "this code is ugly and needs refactoring" gives no clue what to verify after editing.

**Questions before acting:** Under what conditions does the issue occur? What data reproduces or demonstrates it? Who or which workflow is impacted? If evidence is weak, document and observe further instead of rushing to edit.

## 4. Step 2 — Form a Hypothesis, Bound Scope, and Prioritize

An improvement hypothesis connects a planned change to observable outcomes:

> **If** we turn the weight threshold and discount into named constants and separate base fee calculation, **then** maintainers will locate and update the rule in fewer places, **while** fee results across input combinations remain unchanged.

Define success criteria **before** editing:

1. All combinations of standard/express delivery, light/heavy items, and member/non-member yield the same fees as before.
2. Invalid weight inputs are still rejected.
3. The fee threshold is defined in one clearly named place.
4. No function signatures or business rules change outside the chosen scope.

When facing multiple issues, prioritize by **impact × likelihood**, then weigh fix cost, evidence certainty, and risk control. A rigid scoring formula is not always necessary.

| Situation | Prioritization Approach |
| --- | --- |
| Reproducible functional bug affecting users | High priority; fix bug and add regression tests |
| Duplicated rule in a frequently changing area | Prioritize alongside planned edits; consolidate responsibility and verify behavior |
| Hard-to-read method that is stable and rarely touched | Log it; consider fixing when real need or risk increases |
| Pure debate over naming or formatting taste | Follow team conventions and formatters; avoid expanding change scope |

If handling a production bug, define fast recovery and fix verification. If **refactoring** (changing structure while keeping observable behavior intact), put behavioral guard tests in place. Mixing refactoring with business changes in one edit makes root-cause tracing hard if outputs diverge.

## 5. Step 3 — Establish a *Baseline*

A baseline is the state **before editing**, recorded with the exact criteria you plan to evaluate afterward. Without a baseline, claiming "much improved" is hard to verify.

For each hypothesis, pick just enough measurements to answer the question at hand:

| Goal | What to Save Before Editing | What to Compare Afterward |
| --- | --- | --- |
| Preserve behavior | Test cases, expected inputs/outputs, reproduced bugs | Same case set passes; prior bugs stay prevented |
| Reduce rule scatter | Locations containing the same rule or constant | Rule has a clear owner, risky copies removed |
| Reduce change-induced bugs | Past bug types and reproduction steps | Regression tests guard those bug types; keep watching post-integration |
| Improve performance | Input data, environment, version, run count, timing distribution | Re-measure under equivalent conditions; check variance, not just average |

For response time, p50/p95 figures or run distributions are usually more informative than a single reading. For maintainability, reviewer feedback and rule centralization support arguments, while metrics like line count or PR cycle time are also shaped by task size, people, and environment. **State measurement limitations explicitly** rather than treating correlation as causation.

## 6. Step 4 — Small Changes Guarded by Tests: Java Example

Consider a **hypothetical illustrative scenario**: shipping fee depends on weight, delivery speed, and membership status. Rules used in this example:

- Items up to 1,000 g: standard 15,000 VND, express 30,000 VND.
- Items over 1,000 g: standard 25,000 VND, express 45,000 VND.
- Members receive a 5,000 VND discount regardless of delivery type.
- Non-positive weight is invalid input.

### 6.1. Code Before Improvement

```java
public class ShippingFeeCalculator {
    public int shippingFee(int weightGrams, boolean express, boolean member) {
        if (weightGrams <= 0) {
            throw new IllegalArgumentException("weightGrams must be positive");
        }

        int fee;
        if (express) {
            if (weightGrams > 1000) {
                fee = 45000;
            } else {
                fee = 30000;
            }
        } else {
            if (weightGrams > 1000) {
                fee = 25000;
            } else {
                fee = 15000;
            }
        }

        if (member) {
            fee -= 5000;
        }
        return fee;
    }
}
```

This code returns accurate results per the illustrative rules. However, `weightGrams > 1000` is repeated; numeric literals lack named roles; two fee decisions are nested inside one another. This is a **candidate for maintainability improvement**, not proof of a functional bug.

### 6.2. Tests Capturing Behavior Before Editing

Example using JUnit 5. The test suite covers all eight main combinations and one invalid input case:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest
    @CsvSource({
        "1000, false, false, 15000",
        "1000, false, true, 10000",
        "1001, false, false, 25000",
        "1001, false, true, 20000",
        "1000, true, false, 30000",
        "1000, true, true, 25000",
        "1001, true, false, 45000",
        "1001, true, true, 40000"
    })
    void keepsShippingFeePolicy(
            int weightGrams, boolean express, boolean member, int expected) {
        assertEquals(expected, calculator.shippingFee(weightGrams, express, member));
    }

    @Test
    void rejectsNonPositiveWeight() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.shippingFee(0, false, false));
    }
}
```

Checking **1,000 g** and **1,001 g** pins down the `>` boundary, where accidentally flipping to `>=` easily occurs. In real code, add boundaries and invariants tied to actual requirements (such as weight caps, currency, rounding, edge exceptions). This test suite proves the stated cases, not every conceivable input.

### 6.3. Code After Improvement

```java
public class ShippingFeeCalculator {
    private static final int HEAVY_WEIGHT_THRESHOLD_GRAMS = 1_000;
    private static final int MEMBER_DISCOUNT_VND = 5_000;

    public int shippingFee(int weightGrams, boolean express, boolean member) {
        if (weightGrams <= 0) {
            throw new IllegalArgumentException("weightGrams must be positive");
        }

        boolean heavy = weightGrams > HEAVY_WEIGHT_THRESHOLD_GRAMS;
        int baseFee = baseFee(heavy, express);
        return member ? baseFee - MEMBER_DISCOUNT_VND : baseFee;
    }

    private int baseFee(boolean heavy, boolean express) {
        if (express) {
            return heavy ? 45_000 : 30_000;
        }
        return heavy ? 25_000 : 15_000;
    }
}
```

This change clarifies two concepts—*weight threshold* and *member discount*—while separating base fee selection from discount application. The `shippingFee(...)` signature and output rules remain intact. The four fee values stay inline inside `baseFee`; if frequent updates or shared rate tables across places arise later, a next step could extract them into a named policy structure. There is no need to add that structure before a clear need exists.

**Practice sequence:** run tests on the old version to confirm baseline → apply a small refactor → re-run the exact same tests → review the diff for out-of-scope edits. If tests reveal discrepancies, investigate or revert before continuing. These two snippets and test cases are learning examples of building evidence, not reports from an actual production run.

## 7. Step 5 — Evaluate Outcomes with Appropriate Evidence

After editing, answer both questions: **Is behavior still right?** and **Did the targeted quality issue actually decrease?** An evaluation table for the example above can be prepared like this:

| Criterion | Baseline (Before) | Expected After Refactor | How to Confirm |
| --- | --- | --- | --- |
| Fee behavior | Eight input combinations per illustrative rules | All eight outcomes unchanged | Run parameterized tests before and after |
| Input validation | `weightGrams <= 0` throws exception | Unchanged | Run exception test and add boundaries if needed |
| Threshold definition | Literal `1000` appears in two branches | One named constant and one comparison | Read diff, check count of rule definitions |
| Logic organization | Fee selection and discount sit in one nested branch flow | Clear separation between base fee and discount | Review readability and changeability |
| Out-of-scope impact | No API change expected | Public signature unchanged | Compare interface and related call sites |

These are **verification criteria**, not measurements from a real project. In real work, log execution results (timestamp, commit, environment, test report if available) in the PR or changelog. If the goal is performance, compare on identical hardware, config, data, and load; run multiple trials and check resource usage and edge cases. Never claim "20% faster" without reliable repeated measurements.

An improvement is accepted when:

1. Post-change evidence meets the pre-set criteria.
2. Regression tests and related checks pass.
3. There are no unexplained business changes or side effects.
4. Reviewers understand the problem, edit scope, and why risk has decreased.

If you merely cut line count while creating cryptic names, hiding responsibilities, or making tests harder, the quality goal may still be missed. Evaluation must return to the original problem rather than chasing a convenient number.

## 8. Step 6 — Record Decisions, Share, and Monitor

A pull request or change note should carry enough information for someone uninvolved from the start to verify the reasoning. The short template below works well:

```text
Problem:
- What signals and impacts were observed?

Hypothesis:
- Which change is expected to resolve which cause?

Baseline:
- Reproduction cases, measurements, and pre-edit measurement conditions.

Change:
- What parts were modified; what scope stayed unchanged?

Post-change evidence:
- Test/measurement results, comparison with baseline, links to reports.

Risks and monitoring:
- What remains unproven; what should be watched after integration?
```

After integration, keep monitoring the exact signal that prompted the change. For recurring bugs, watch whether the bug reappears in later versions; for performance edits, inspect metrics under real traffic. Sustainable improvement requires a feedback loop and does not stop when a PR is merged.

## 9. Common Mistakes

| Mistake | Why It Is Risky | How to Handle |
| --- | --- | --- |
| Refactoring every "code smell" | Wastes effort without proving impact | Scope by change frequency, bugs, and maintenance cost |
| Writing tests after changing behavior | Easily tests new behavior instead of behavior to preserve | Record requirements, tests, and baseline before refactoring |
| Using coverage or line count as sole goal | Optimizes metrics without raising real quality | Pair metrics with business cases and test quality reviews |
| Changing too many things at once | Hard to trace root cause when outputs shift | Break into small changes with checkpoints between steps |
| Measuring before and after under different conditions | Comparisons are skewed easily | Keep conditions equivalent, record environment and sample size |
| Declaring success solely because CI is green | CI checks only what it is configured to check | Cross-check against goals, risks, and real feedback |
| Failing to record results or assumptions | Others cannot re-verify | Briefly document method, results, and limits in the PR |

## 10. Application Exercise

**Scenario:** An order-processing method is around 180 lines long with deeply nested conditions. An analysis tool flags high complexity. The team plans to add a new promotion type next week.

Try answering four questions before writing code:

1. What signals are already known, and what extra evidence is needed to assess the risk of adding the promotion?
2. Which behaviors must be locked down with tests before restructuring (e.g., orders without promos, boundary conditions, discount stacking rules)?
3. What is the first small change to isolate promotion calculation without altering current outputs?
4. After editing, what evidence suffices to show that adding the promotion is safer and easier to test?

**Self-check guide:** A strong answer does not conclude "180 lines is wrong" from line count alone. It pinpoints the business path about to change, gathers input/output examples, identifies rules likely to collide, writes guard tests, applies small incremental edits, and reports test results on the same case set. Analysis tools point to where to look, while conclusions rest on risk and evidence in the specific context.

## 11. Takeaways When Starting to Improve Code Quality

- **State issues by impact**, not merely personal taste or a "code smell" name.
- **Set criteria before editing** so success or failure can be verified.
- **Guard current behavior** with meaningful test cases prior to refactoring.
- **Keep edits small** for easier review, comparison, and rollback if needed.
- **Re-measure under equivalent conditions**, stating evidence limitations openly.
- **Document outcomes and keep monitoring** so improvements stay verifiable and sustainable for others.

Code quality improves reliably when a team can answer a clear chain of questions: *What is the real problem? Why fix it this way? What was the state before editing? After editing, what changed, what stayed the same, and what evidence confirms it?*
