# Code Size and the Scope Where Line Counts Matter

A system with 50,000 lines of Java is not necessarily lower quality than one with 5,000 lines. A 70-line method is not necessarily harder to understand than a 10-line method; deleting 800 lines does not automatically make a system simpler. **Lines of Code (LOC)** is a useful measurement, but only when we know **what is being counted, in what scope, and to answer which question**.

In the **CODE_QUALITY_FUNDAMENTALS** module, code quality relates to whether code is **reliable, understandable, and easy to change**. In the **Quality Metrics** chapter, LOC should be viewed as a **signal about size and scope needing attention**, not a direct score for correctness, security, or design quality.

This lesson clarifies ways of counting lines, when the numbers are meaningful, how to compare fairly, pitfalls of setting thresholds, and a Java example showing that **writing more lines can sometimes be easier to read**.

## 1. What Does Lines of Code Measure?

In its simplest sense, LOC answers: **how many lines are in a defined scope of source code?**

The catch is that tools and teams can use different definitions:

| Term | What is counted | Note |
| --- | --- | --- |
| **Physical LOC** | Physical lines in source files, per the tool's line-detection rules. | May include blank lines and comments. |
| **Source LOC (SLOC)** | Source lines according to the definition chosen by a tool or organization. | Not used identically by every tool; check the calculation rules. |
| **Non-comment LOC (NCLOC)** | Lines containing executable/declarative code, excluding comment-only or blank lines per tool rules. | A line with both code and a comment may still be counted; inspect the exact rule. |
| **Logical LOC / statements** | Logical units, such as statements or declarations, counted syntactically. | Does not necessarily equal physical lines; varies significantly by language and tool. |
| **Changed lines / churn** | Lines added, deleted, or modified over a period or diff. | Measures **rate of change**, not current codebase size. |

Do not treat SLOC and NCLOC as strict synonyms. Real reports must state the **tool name, version, definition, and filters**. One tool may count inline comments alongside code differently from another; counting newline characters is not equivalent to a syntax-aware parser.

### Example: Reformatting Increases Physical Line Count

~~~java
// Compact single-line style:
if (isActive && hasPermission) { process(); }
~~~

~~~java
// Same decision formatted across multiple lines:
if (isActive && hasPermission) {
    process();
}
~~~

Assuming calls are unchanged, **execution paths and conditions are equivalent**, yet the physical line count of the `if` block differs. Therefore, if LOC rises after changing a formatter, you cannot immediately conclude that business logic grew.

Conversely, cramming multiple statements onto a single line lowers Physical LOC while making code **harder to review**.

## 2. Measurement Scope Matters as Much as the Number Itself

Before reading the metric, define the **unit of analysis**. LOC at different scopes answers different questions:

| Scope | Useful question | Easy misinterpretation |
| --- | --- | --- |
| **A method** | Are there signs of too many steps or branches needing review? | A long method is not automatically buggy. |
| **A class** | Is the class accumulating too many responsibilities or too much state? | A large class may be a data mapping table or clear sequential logic. |
| **A package/module** | Which part of the system is large or growing quickly? | A module may intentionally own many features. |
| **A service/repository** | What is the scale of code to maintain, ownership split, and impact of edits? | Total LOC cannot rank quality across products with different missions. |
| **A pull request** | Roughly how many changed lines must reviewers inspect, and of what kind? | 1,000 format-only lines differ from 30 lines changing access control. |
| **A historical period** | Which areas tend to grow, shrink, or be edited frequently? | Moving files, code generation, and formatter changes skew trends. |

**120 lines** can be a helpful warning for one method, yet tiny for an entire module. **10,000 lines** can be small for a mature system, yet an alarming anomaly if a PR was only supposed to change one comparison operator.

**There is no universal LOC threshold** suited to all languages, code types, and change contexts.

## 3. Which Files Should Be Counted?

Suppose a repository contains the following components. These are **hypothetical numbers illustrating scope selection**, not measurements from a real project.

| File group | Lines under a consistent counting rule | Should they be combined? |
| --- | ---: | --- |
| Hand-written production Java | 6,200 | Use when analyzing product logic volume. |
| Hand-written test Java | 3,100 | Report separately because purpose and structure differ from production. |
| Schema-generated Java | 7,500 | Separate; size may be dictated by the generator. |
| Config and migration files | 900 | Important, but not equivalent to Java logic. |
| README, docs, and examples | 1,300 | Supporting content; do not mix into production Java LOC. |
| **Total across all groups** | **19,000** | Total file volume under this count, not "19,000 lines of Java business logic." |

If asking "How large is the hand-written production Java we must maintain?", the right number is **6,200 lines under the chosen rule**, not the 19,000 total.

If asking "How much source and documentation content does the repository hold?", 19,000 can be useful, provided its breakdown is shown.

### How Does Generated Code Distort Judgment?

Upgrading an API client generator can jump generated Java from 3,000 to 8,000 lines even when the API contract barely changed. Without separating this group, a dashboard might report sudden system bloat while hand-written business code barely moved.

On the other hand, **generated code still needs integration verification**: it is compiled, shipped, and can fail at runtime. Separating it from hand-written size metrics **does not mean excluding it from testing, security, or dependency management**.

## 4. Questions LOC Can Answer Well

Line counts are most valuable as a **signal directing attention**:

1. **Spotting unusually large areas:** A method, class, or file much larger than peers in a similar role may warrant review.
2. **Tracking controlled growth:** A module whose LOC grows steadily without matching feature changes may be accumulating duplication or extra responsibilities.
3. **Estimating maintenance surface:** More product code owned by a team can mean higher demands on reviews, testing, contract comprehension, and handoffs.
4. **Detecting large mechanical edits:** A PR with a narrow requirement change touching thousands of lines may have run a formatter out of scope.
5. **Targeting comprehension investment:** Combining LOC with change frequency, regressions, and complexity identifies areas causing recurring friction.
6. **Guiding review splitting:** Oversized diffs may need splitting into focused PRs to keep verification effective.

However, LOC does not directly answer:

- Is the algorithm correct?
- Is access control safe?
- Does the code perform well?
- Are all failure paths handled?
- Are cohesion and coupling appropriate?
- Can a newcomer locate behavior quickly?
- Does the test suite catch critical bugs?

Those questions require **other evidence**.

## 5. Java: Fewer Lines Are Not Necessarily Easier to Understand

Suppose the shipping fee policy is:

- Orders have a **non-negative `subtotalVnd`**.
- From **500,000 VND** upward, standard shipping is free.
- Below that threshold, standard shipping is **30,000 VND**.
- Express shipping adds **20,000 VND**, even when the standard fee is 0.

Both implementations below are placed in one class for **lesson comparison**. In a real codebase, keep a single chosen implementation rather than maintaining two copies.

~~~java
public final class ShippingFeeCalculator {
    private static final long FREE_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;
    private static final long EXPRESS_FEE = 20_000L;

    private ShippingFeeCalculator() {
    }

    // Very compact form, but embeds magic numbers directly in the expression.
    public static long compact(long subtotalVnd, boolean express) {
        if (subtotalVnd < 0L) throw new IllegalArgumentException("negative");
        return (subtotalVnd >= 500_000L ? 0L : 30_000L)
                + (express ? 20_000L : 0L);
    }

    // Explicit form naming each intermediate step.
    public static long readable(long subtotalVnd, boolean express) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException("negative");
        }

        long standardFee = subtotalVnd >= FREE_THRESHOLD
                ? 0L
                : STANDARD_FEE;
        long expressSurcharge = express ? EXPRESS_FEE : 0L;

        return standardFee + expressSurcharge;
    }
}
~~~

**`readable`** has more method-body lines than **`compact`**, yet each step communicates intent clearly: precondition check, standard fee, express surcharge, and total fee.

Increasing line count on this small scale **can be a good tradeoff** for readability and independent rule edits. Still, splitting an expression into variables is not always better; new variables must carry names and roles that add clarity.

The two forms are treated as equivalent only within this **illustrative contract**. Equivalence must be tested rather than asserted by visual inspection.

## 6. Protecting Behavior With Concrete Expected Values

JUnit 5 can verify that both forms produce the same **specification-derived expected outputs**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeCalculatorTest {
    @ParameterizedTest
    @CsvSource({
            "0, false, 30000",
            "499999, false, 30000",
            "499999, true, 50000",
            "500000, false, 0",
            "500000, true, 20000",
            "2000000, true, 20000"
    })
    void bothFormsMatchContract(
            long subtotal, boolean express, long expected) {
        assertEquals(expected,
                ShippingFeeCalculator.compact(subtotal, express));
        assertEquals(expected,
                ShippingFeeCalculator.readable(subtotal, express));
    }

    @Test
    void negativeSubtotalIsRejectedByBoth() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeeCalculator.compact(-1L, false));
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeeCalculator.readable(-1L, false));
    }
}
~~~

Parameterized tests require **JUnit Jupiter Params** in the project configuration. This is an instructional example; showing JUnit code does not imply test commands were executed.

The assertions use **30,000, 50,000, 0, and 20,000** derived directly from the requirements. Do not obtain expected values by calling one method and comparing against the other, because both versions could share the same bug.

The takeaway is not "longer methods are always better," but that **correctness and readability must be evaluated independently of LOC**.

## 7. Line Count and Complexity Are Separate Axes

A 15-line method can contain:

- Confusing compound boolean conditions.
- A nested Stream expression hard to debug.
- Multiple calls with hidden side effects.
- Security-sensitive logic or complex state transitions.

Meanwhile, a 60-line method might be a straightforward sequence of data transformations with clear variable names and few branches.

| Example | What LOC can indicate | What else must be inspected |
| --- | --- | --- |
| Short method with many branches | Small length. | Control complexity, boolean conditions, execution paths. |
| Long method with sequential steps | Large length. | Cohesion, step naming, and whether extraction adds clarity. |
| Class with hundreds of lines of getters/setters | Large class size. | How much meaningful logic exists; whether it is generated code. |
| 300-line service handling multiple responsibilities | Signal worth attention. | Do rules change together, dependencies, and testability. |
| 4,000-line module with frequent regressions | Size and ownership area. | Churn, defects, tests, ownership, and change history. |

LOC and **cyclomatic complexity**, **cognitive complexity**, coupling, or test coverage are **distinct measurements**. Read each metric's definition; do not invent a "composite quality score" by arbitrarily summing numbers with incompatible units.

## 8. Size Distribution Matters More Than a Single Total

Two modules both have **2,000 lines of hand-written production Java**:

- **Module A:** mostly small methods, a few sensible orchestration classes, each responsibility easy to locate.
- **Module B:** one class holding most rules, with long multi-branch methods edited frequently.

Total LOC is identical, yet the cost of understanding, modifying, and testing can differ drastically.

To spot areas needing review, analyze:

- Line counts **by file**, **class**, **method**, and **module**.
- Distributions and outliers rather than averages alone.
- Components that are **both large and frequently modified**.
- Large components that rarely change.
- Generated or config parts outside the scope of the evaluation.

Hypothetical report example:

| Method | Lines under agreed counting rule | Changes in period | Signal |
| --- | ---: | ---: | --- |
| calculateShippingFee | 24 | 1 time | Likely normal; check contract and tests. |
| parseLegacyPayload | 180 | 0 times | Large but stable; insufficient reason to refactor immediately. |
| confirmOrder | 95 | 12 times | Worth inspecting due to high size and change frequency together. |
| mapGeneratedDto | 260 | Regenerated from schema | Exclude from hand-written code analysis. |

**There is no default rule that a 95-line method must be split.** The numbers raise a question: does it hold multiple responsibilities, too many branches, or do edits touch unrelated parts?

## 9. Size Changes Over Time: Keep the Counting Method Constant

Basic formula:

\[
\Delta LOC = LOC_{after} - LOC_{before}
\]

Suppose a module has **1,600 NCLOC of hand-written production Java**, and after a release grows to **1,800 NCLOC** using the **same tool, configuration, and scope**. The increase is **200 NCLOC**, or **12.5%** relative to before.

This tells you **the counted code volume grew**, not whether it grew because of:

- Newly requested features.
- Added error handling, authorization, or missing input validation.
- Duplicating a rule instead of reusing it.
- Introducing pointless intermediate layers.
- Changing counting rules, language, or scope.

To interpret it, inspect the **diff, change requirements, and distribution**.

### Events That Create "Breaks" in the Metric

1. **Formatter change:** lines wrap differently.
2. **Counting tool change:** NCLOC/comment rules differ.
3. **Scope change:** adding/removing test or generated directories.
4. **Splitting/merging modules:** lines move elsewhere.
5. **Replacing code with a library:** LOC falls while dependencies and operational risk may rise.
6. **Language migration:** different languages express the same behavior in different line counts.
7. **Schema-based code generation:** LOC climbs without a matching increase in hand-written decisions.

If any measurement condition changes, **mark the break point** or recalculate historical data under the same rule if feasible. Do not plot an unbroken chart as if the numbers were strictly comparable.

## 10. Churn and Code Size Are Different Things

Suppose a pull request shows:

~~~text
+80 lines added
-70 lines deleted
-----------------
+10 net lines changed
~~~

This **does not mean** the PR only affected 10 lines. Up to 150 lines sit in the diff's additions/deletions, while the net change for this count is +10.

Conversely, moving files or running a formatter can produce massive churn even when intended behavior is unchanged. Diff tools, rename/move detection, and counting rules can also yield different figures.

To evaluate a review, look at:

- **Changed lines:** how much content must reviewers read?
- **Meaningful changed lines:** how many lines touch conditions, values, contracts, and side effects?
- **File/module spread:** which components does the edit reach?
- **Change type:** formatting, refactor, behavior, schema, dependency, or test?
- **Business risk:** does it touch money, permissions, private data, or consistency?

An 8-line PR editing an authorization check can require stricter review than an 800-line PR normalizing whitespace.

## 11. LOC Does Not Measure Runtime Performance

Short code is not guaranteed to run fast; long code is not guaranteed to run slowly.

For instance, a single database call can execute a query taking several seconds, whereas a Java loop spanning dozens of lines can finish rapidly on small data. One external API call can be the slowest step of an entire request.

When assessing performance, use appropriate measurements:

| Question | Better evidence than LOC |
| --- | --- |
| Where is the API responding slowly? | Profiling, distributed tracing, and per-dependency timing. |
| How does algorithm cost scale with data size? | Complexity analysis and benchmarks with representative data. |
| Why is memory usage high? | Allocation profiles, heap analysis, retained objects/bytes. |
| What is overloading the database? | Query plans, query counts, connections, wait times, and throughput. |
| Did a change improve p95/p99? | Controlled experiments with comparable load and environment. |

**LOC is a source-code size metric**, not operation count, latency, CPU time, or allocated bytes.

## 12. LOC Does Not Prove Test Thoroughness

A project with a **high test-to-production line ratio** does not necessarily have strong tests. A thousand lines of tests may repeat a single happy path, while one short boundary test catches a serious bug.

What to look for instead:

- Do key rules and boundaries have **concrete expected outcomes**?
- Are **boundary values**, invalid inputs, dependency failures, and concurrency cases tested?
- Do assertions verify **side effects**, not only return values?
- Do tests run reliably, reproducibly, and with clear failure diagnostics?
- When a rule changes, do tests fail in the right place?

**Code coverage** and LOC are not synonymous either. Coverage indicates which code parts ran under the tool's definition, while oracle quality must be inspected separately. A test executing a buggy branch without asserting the right outcome can still let defects slip.

## 13. Combining Metrics to Find Hotspots Worth Improving

LOC is more useful when paired with change and defect evidence:

~~~mermaid
flowchart TD
    A["Measure LOC in proper scope"] --> D["Identify areas worth attention"]
    B["Track change frequency / churn"] --> D
    C["Defects, tests, complexity, responsibilities"] --> D
    D --> E{"Is there a real pain point to solve?"}
    E -- "Unclear" --> F["Continue observing"]
    E -- "Yes" --> G["Review behavior and boundaries"]
    G --> H["Choose small change protected by tests"]
    H --> I["Re-measure and re-evaluate"]
~~~

For example, a class that is **large + frequently changed + defect-prone** is a reasonable candidate for design review. Yet the root cause might be:

- The class bundles independent responsibilities.
- Complex business rules lack clear naming.
- Infrastructure dependencies introduce hard-to-control errors.
- Tests miss boundary cases or side effects.
- The team lacks clarity on the contract rather than size being the root problem.

Only after identifying the cause should you decide to refactor, add tests, extract modules, or improve documentation. **A "hotspot" is a signal to prioritize investigation, not an automatic list of files from which to delete lines.**

## 14. How Should Threshold Warnings Be Used?

A team can set thresholds to spot long methods or large classes, distinguishing among:

- **Review-prompt threshold:** exceeding the limit asks the author to explain why the current structure remains clear.
- **Build-blocking threshold:** every violation fails CI.
- **Trend threshold:** alerts when a component grows unusually fast compared to its own history.

For LOC, **review prompts and trend thresholds** are usually easier starting points. If enforcing hard blocking gates, base them on project specifics, allow exemptions, and plan for legacy code; never treat an arbitrary number as a universal law of quality.

### Why Can Optimizing for LOC Backfire?

If rewarded for "fewer lines," developers may:

- Cram multiple conditions into one dense expression.
- Collapse business steps into unreadable one-liners.
- Drop error checks or useful logging.
- Push logic into config, code generation, or libraries outside the metric's scope.
- Stop writing tests or docs because they increase line counts.

The system may **score better on the metric while becoming harder to maintain or less safe**. That is the risk of turning one signal into the sole goal.

Conversely, encouraging "writing more code" does not prove productivity either. LOC is not an independent yardstick to grade individuals or compare developer output.

## 15. Example: Evaluating a Change With LOC and Real Evidence

Suppose a PR modifies a discount rule with these edits:

| Change group in PR | Hypothetical lines added/deleted | Review significance |
| --- | --- | --- |
| Adjust discount threshold | +2 / -2 | Behavior change at a critical boundary. |
| Add boundary test cases | +24 / -0 | Desired supporting evidence. |
| Improve error message clarity | +8 / -2 | Might affect contracts or operations. |
| Formatter touches 400 unrelated lines | +400 / -400 | Heavy diff noise without clarifying behavior. |

You cannot declare the PR good or bad from **net lines added**. Yet this breakdown asks the right questions: can the **format-only edits** be split into a separate PR/commit? Do tests hit the exact threshold? Do error messages alter any contract?

Splitting out formatting makes the functional PR easier to review even though **the codebase's final LOC is identical to merging them together**. Reviewability is a quality factor not fully captured by total LOC.

## 16. Writing a Reproducible Metric Report

Saying "this module has 8,500 lines" lacks context. At minimum, record:

| Report field | Illustrative example value |
| --- | --- |
| **Subject** | Checkout module, `main` branch, fixed revision. |
| **Timestamp** | Selected commit and specific reporting period. |
| **Language** | Production Java 17. |
| **Metric definition** | NCLOC per agreed counting tool. |
| **Tool/version** | Exact tool name and version during the measurement period. |
| **Include** | Hand-written production Java sources. |
| **Exclude** | Tests, generated code, vendored sources, and other resources. |
| **Comparison** | Same measurement at previous revision. |
| **Change context** | Feature additions, module split, generator upgrade, or formatter change. |
| **Conclusion limits** | Metric describes size; quality claims require additional evidence. |

You can use a Java-aware line counter or the project's static analyzer. Regardless of the tool, **do not mix numbers from two tools whose definitions differ**.

### Simple Line Counts Do Not Replace Language-Aware Metrics

Plain text line counting reports lines in a file, but cannot inherently distinguish:

- Blank lines.
- Comments.
- Code and comment on the same line.
- Multi-line strings or text blocks.
- Generated sources.
- Logical statements.

Counting bytes, text lines, and Java statements are **different measurements**. Pick the measure that fits the question instead of grabbing the easiest number and calling it quality.

## 17. How to Review a Large Class

When seeing a class with a high line count, do not start with "split into classes under 200 lines." Answer these questions first:

1. **What does it do?** Can its responsibility be stated in one or two sentences?
2. **Why are these methods together?** Do they change for the same reason, or by historical accumulation?
3. **Are dependencies clear?** Does the class mix database, email sending, pricing, and HTTP without boundaries?
4. **Are execution paths hard to follow?** Is there deep nesting or confusing boolean logic?
5. **Are data and state consistent?** Is there unpredictable mutation or unreleased resources?
6. **Are there real bugs or high modification costs?** What do bug-search time, regression counts, and edit frequency show?
7. **Would refactoring clarify responsibilities?** Or just create wrappers and increase file-jumping?
8. **Do tests strongly protect behavior?** Are boundary, failure, and side-effect cases covered?

If the class is a large schema-generated data table, the solution may be **managing the generation source** rather than splitting getters at a line limit. If the class mixes rules that change independently, splitting by responsibility makes more sense than chopping mechanically by line count.

## 18. Reading the Metric Differently in PRs vs. Long-Term Trends

**At the PR level**, changed lines help plan reviews:

- Is the PR large because of formatting or logic?
- Which execution paths change behavior?
- Can mechanical changes be separated from functional changes?
- Are there new tests covering each change's risks?

**At the long-term level**, LOC supports tracking:

- Which modules grow fastest under the same measurement definition?
- Is the generated/test/production ratio shifting unusually?
- Are there hotspots that are both large and frequently edited?
- Did reorganizing modules improve comprehension and edit scope rather than merely shifting lines elsewhere?

These two levels serve **different decisions**. Do not use a total-LOC dashboard to decide whether to merge a security patch, and do not infer long-term trends from a single PR.

## 19. Common Misconceptions

| Unfounded claim | Better understanding |
| --- | --- |
| "Fewer LOC means better code." | Less code can be good when removing duplication; bad when dropping checks or hiding intent. |
| "A method over 50 lines is wrong." | It may be a review-prompt threshold, not proof of a bug or poor quality. |
| "20% LOC growth means 20% more technical debt." | LOC can grow from features, error handling, tests, or counting changes; debt does not scale linearly. |
| "More test lines than production lines means safe." | Test quality depends on inputs, expected values, failure paths, and verified side effects. |
| "Two teams writing the same LOC have equal output." | Tasks, difficulty, languages, and outcome quality differ; LOC cannot compare productivity. |
| "Small PRs are always low risk." | A few lines altering permissions or money can be highly sensitive. |
| "Generated code doesn't count so we can ignore it." | Separate it from hand-written metrics, but still manage testing and integration risks. |
| "One total number is enough so breakdown isn't needed." | Distribution, purpose, and component history are what explain the number. |

## 20. Practical Checklist for Using LOC

Before including LOC in a report or proposing a refactor, check:

1. **Is the measurement goal clear?** Measuring scale, trend, review scope, or finding hotspots?
2. **Is the scope declared?** Method, class, module, production, test, generated, config?
3. **Is the counting definition explicit?** Physical LOC, NCLOC, or logical statements?
4. **Are tools and configs consistent?** Same version and filters?
5. **Were there formatting or file-move fluctuations?**
6. **Are distributions analyzed instead of totals alone?**
7. **Is it combined with churn, complexity, tests, and real defects?**
8. **Is behavioral criticality considered?** Especially for security, money, and data?
9. **Does a proposed edit make code easier to understand?** Or just shrink LOC mechanically?
10. **Can before/after behavior be proven with appropriate tests?**

If answers to several items are missing, present the LOC figure as an **initial observation**, not sufficient grounds for conclusions or reward/penalty targets.

## 21. Practice Exercises

### Scenario A — Two Ways to Write the Same Behavior

A developer expands a 2-line expression into 8 lines with clear variable names and boundary tests.

**Question:** Does higher LOC mean lower quality?

**Hint:** No. Compare readability, responsibility scope, test results, and why intermediate steps were named. More lines can make intent clearer.

### Scenario B — Generator Upgrade

After upgrading a client generator, total LOC jumps from 12,000 to 18,000 while hand-written code stays unchanged.

**Question:** Can we conclude the module grew 50% in business complexity?

**Hint:** No. Separate generated code and inspect actual contract changes. Total LOC rose under one counting rule, but the claim about business logic is unsupported.

### Scenario C — A Threshold-Only PR

A PR edits a fee condition on one line, adds three boundary tests, and reformats 2,000 unrelated lines.

**Question:** What does the changed-lines metric help detect, and what should be done to review safely?

**Hint:** The diff is unusually large for a very narrow goal; separate format-only edits from behavioral changes, review the raw diff, and keep tests independent.

### Scenario D — Enforcing a Hard Threshold

A team sets "every method over 40 lines fails CI" across hand-written production Java, generated code, and several large parsers.

**Question:** What is the risk of this policy?

**Hint:** The threshold ignores code type and responsibility, incentivizing mechanical method splitting and extra indirection. Apply sensible scopes/exemptions alongside structural and real-risk reviews.

### Scenario E — Fewer Lines, More Bugs

A refactor removes 300 lines by introducing a shared helper; afterward several use cases break because the helper assumes every flow follows the same rule.

**Question:** Why didn't lower LOC prove the refactor succeeded?

**Hint:** Distinct concepts were likely merged improperly. Evaluate each flow's contract, newly introduced coupling, tests, and regression defects.

### Scenario F — Comparing Two Teams

Team A maintains 20,000 lines of Java; Team B maintains 4,000 lines of Kotlin. A manager concludes Team A is five times as productive.

**Question:** What data is missing?

**Hint:** Different languages, product types, code generation levels, tasks, risks, delivered features, and output quality. LOC does not directly represent individual or team value or productivity.

---

**Key takeaway:** **Lines of code are meaningful when scope, definition, and measurement goal are stated clearly.** LOC helps spot scale, trends, review cost, and areas worth investigating; it never replaces inspecting **correctness, complexity, dependencies, testing, and business risk**. Use LOC as a **signal to ask questions**, not a target forcing developers to write fewer or more lines.
