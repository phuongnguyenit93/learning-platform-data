# Complexity and Distribution of Hard-to-Understand Areas

A Java project has hundreds of methods. An analysis tool reports a fairly low average complexity, yet every time the team modifies the refund feature, they spend days untangling conditional branches and dealing with regressions. Meanwhile, a very long parser method in an internal library that has barely changed in years consistently tops the complexity leaderboard. Looking only at an average score—or picking the highest-scoring method to refactor—can lead the team to invest in the wrong place.

The issue is not just **how complex the code is**, but **where complexity is concentrated, how often it is touched, and how it affects real work**.

In the **Quality Metrics** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, measurement is used to understand what makes source code **reliable, understandable, and easy to change**. Metrics such as cyclomatic complexity, nesting depth, method size, or change frequency provide signals about hard-to-understand spots. Yet they are only **signals to investigate**, not a single score for software quality.

After this lesson, you will be able to:

- Distinguish control complexity, cognitive complexity, structural complexity, and business complexity.
- Understand common complexity metrics and their limitations in Java.
- Read metric **distributions** by method, class, and package rather than relying solely on project-wide averages.
- Identify **hotspots** by combining comprehension difficulty with change frequency, defect history, and feature criticality.
- Analyze a multi-branch Java snippet, refactor it in a controlled way, and verify behavioral equivalence.
- Design a quality tracking table useful for maintenance decisions without "gaming scores" that fail to improve reality.

## 1. Complexity Has Multiple Dimensions

No single number fully captures reading, understanding, and changing code.

| Complexity dimension | Core question | Commonly observed signs |
| --- | --- | --- |
| **Control flow** | How many choices and branches must be considered? | `if`, `switch`, loops, exit paths, compound conditions |
| **Cognitive** | How much state and context must a reader hold in mind at once? | Deep nesting, unclear names, negated conditions, hard-to-follow flow |
| **Data and state** | How many state combinations or invariants are involved? | Boolean flags, nullable state, mutable state, state transitions |
| **Structural** | How many components must be traversed to understand one behavior? | Multi-layer calls, circular dependencies, coupling, high fan-out |
| **Business domain** | How many actual rules exist in the problem itself? | Taxes, authorization, pricing policies, country-specific exceptions |
| **Operational** | How many external systems or conditions does behavior depend on? | Databases, networks, concurrency, retries, transactions |

The **essential** complexity of a business domain does not vanish simply by splitting methods. Multi-country tax calculation genuinely requires many real rules; separating them into clearly named components improves readability without eliminating the rules themselves.

By contrast, **accidental** complexity introduced by design can be reduced: flags passed down multiple layers, repeated validation branches, vague `process()` names, or a generic rule engine built for a tiny problem.

This is why a single metric can help yet remain insufficient: code with few branches can still be cryptic due to hidden dependencies, while code with many branches can be a cleanly organized state-transition table.

## 2. Cyclomatic Complexity: A Signal of Control-Flow Paths

**Cyclomatic complexity** is commonly used to estimate control-flow complexity. Conceptually, for a properly connected control-flow graph, it can be expressed as:

\[
V(G) = E - N + 2
\]

Where `E` is the number of edges and `N` is the number of nodes in the graph. For certain structured programs, an intuitive counting approach starts at 1 and adds decision points that increase the number of linearly independent paths.

Consider this Java method:

```java
boolean shouldNotify(Order order) {
    if (order.cancelled()) {
        return false;
    }

    if (order.totalVnd() >= 500_000L) {
        return true;
    }

    return order.vip();
}
```

Under an illustrative rule of **1 base + 2 `if` statements**, cyclomatic complexity is **3**. Readers may need to inspect the "cancelled," "meets threshold," and "below threshold but VIP" cases during testing.

Key points:

- Cyclomatic complexity reflects **path structure**, not whether a branch is business-wise hard to understand.
- A high score suggests examining more scenarios, yet **there is no rule saying "score N means N tests suffice."** Compound conditions, exceptions, data values, and invariants can require additional tests.
- Tools differ on how they count `&&`/`||`, `switch`, conditional expressions, exceptions, or language constructs. Read your tool's metric definition before comparing numbers.
- Comparing or summing scores across methods or versions only makes sense under the same definition, scope, and conditions.

### An Example With More Branches

```java
long deliveryFee(Order order) {
    if (order.digitalOnly()) {
        return 0L;
    }
    if (order.remoteArea()) {
        return 60_000L;
    }
    if (order.vip()) {
        return 0L;
    }
    if (order.totalVnd() >= 500_000L) {
        return 0L;
    }
    return 25_000L;
}
```

Under the simple convention above: base 1 + four `if` statements = **5**. This count helps describe structure, yet **precedence order** matters more: remote-area orders pay 60,000 VND before VIP status or the free-shipping threshold is checked. Swapping two branches changes behavior while leaving cyclomatic complexity at 5.

Thus, an edit that preserves the complexity score does not guarantee preserved logic.

## 3. Cognitive Complexity: How Hard Flow Is to Follow When Reading

Cyclomatic complexity mainly examines the control-flow graph. **Cognitive complexity** attempts to reflect the mental effort required when a reader must follow multiple branches and nesting levels. Tools apply their own scoring rules; do not assert an exact number without using a specific tool's definition.

Consider this method:

```java
String refundStatus(RefundRequest request) {
    if (request.paymentCaptured()) {
        if (!request.alreadyRefunded()) {
            if (request.withinRefundWindow()) {
                if (request.amountVnd() <= 1_000_000L
                        || request.managerApproved()) {
                    return "APPROVED";
                }
                return "NEEDS_APPROVAL";
            }
            return "EXPIRED";
        }
        return "ALREADY_REFUNDED";
    }
    return "NOT_CAPTURED";
}
```

The reader must hold the context of multiple nested `if` statements to understand the deepest branch. Each level deeper adds an implicit condition: "captured, not yet refunded, within window..."

A version using **guard clauses** expresses the check order via early-exclusion conditions:

```java
String refundStatus(RefundRequest request) {
    if (!request.paymentCaptured()) {
        return "NOT_CAPTURED";
    }
    if (request.alreadyRefunded()) {
        return "ALREADY_REFUNDED";
    }
    if (!request.withinRefundWindow()) {
        return "EXPIRED";
    }
    if (request.amountVnd() > 1_000_000L
            && !request.managerApproved()) {
        return "NEEDS_APPROVAL";
    }
    return "APPROVED";
}
```

Both versions have the **same four `if` statements** under simple counting, yet the second avoids tracking four levels of nesting. This illustrates how a cognitive metric can surface information cyclomatic complexity misses.

Note:

- These snippets are illustrative; the `RefundRequest` type and contract are fully defined in the hands-on section.
- Not every nested `if` is bad. Sometimes a hierarchical structure accurately mirrors domain relationships and reads better than guard clauses.
- Flattening nesting is only valuable when **check order, side effects, and exceptions remain accurate**.

## 4. Nesting Depth, Size, and Dependency Counts

Beyond those two complexity metrics, other measurements prompt maintainability questions:

| Metric | What can it suggest? | What it does not prove |
| --- | --- | --- |
| **Max nesting depth** | Readers must keep multiple conditions in mind at once | Does not prove all nesting is hard to read |
| **Method length / lines** | Multiple responsibilities or lots of detail in one place | Long code is not automatically complex; data tables can be long yet clear |
| **Parameter count** | API requires many inputs, possibly missing a domain model | Many parameters are not automatically wrong |
| **Fan-out / dependency count** | A component knows about many other services/classes | Dependencies may represent sensible business boundaries |
| **Fan-in / caller count** | Changing a component can have wide blast radius | Many callers can indicate good reuse |
| **Duplication** | A copied rule can drift out of sync during edits | Syntactically similar blocks need not share the same reason to change |
| **Churn / change frequency** | Code area edited often | High churn can mean active feature growth, not poor code |
| **Bug / incident history** | Area with observed failures | Few reported bugs may stem from low usage or weak monitoring |

Metrics can conflict. An 80-line method with clear names and small cases can be easier to grasp than a 10-line pipeline routing through eight generic classes using `Object` and `Map`.

Never count lines, class names, or `if` statements and declare code good or bad. Always ask **which maintenance task is being hindered** and which metric helps investigate why.

## 5. Distribution Matters More Than a Single Average

Suppose two modules both have an **average cyclomatic complexity of 3** across six methods:

```text
Module A: 3, 3, 3, 3, 3, 3
Module B: 1, 1, 1, 1, 1, 13

Mean A = (3+3+3+3+3+3)/6 = 3
Mean B = (1+1+1+1+1+13)/6 = 3
```

Looking only at the mean, both modules appear identical. Yet Module B contains one method with many branches that likely warrants close inspection, whereas Module A spreads complexity evenly across small methods.

Another example with eight methods:

```text
Measured cyclomatic scores (hypothetical):
2, 2, 3, 3, 4, 4, 5, 25

Sum = 48
Mean = 6
Median = (3 + 4) / 2 = 3.5
Max method = 25 points
Share of largest method = 25 / 48 ≈ 52.1%
```

A single method accounts for over half of the total score here. This shows a **skewed distribution**: difficulty is concentrated in very few spots.

However, `25/48` is the **share of the summed metric convention**, **not** "52.1% of system incomprehensibility" or failure probability. Summed cyclomatic points have no physical unit matching a reader's mental strain.

### Useful Summaries When Reading Distributions

- **Median:** typical value, less pulled up by a few extreme outliers than the mean.
- **p90/p95 percentiles:** indicate scores in the upper tail; align on interpolation methods if tools differ.
- **Maximum / top-N:** pinpoint specific locations for manual reading.
- **Count and share of methods over threshold:** track emergence of risky regions under an agreed convention.
- **Share of points in top 10% of methods:** observe concentration; compare only against itself over time using the same definition.
- **Histogram / distribution curve:** reveal whether many methods are moderately complex or just a few outliers exist.

On tiny samples, percentiles are easily swayed by one method. In a module with 6–8 methods, listing every score is more informative than a seemingly "precise" p95 chart.

## 6. Mapping Hard-to-Understand Areas Instead of One Project Score

A good dashboard guides maintainers from **measurement → location → root cause → decision**.

Hypothetical report example:

| Location | Cyclomatic | Max nesting depth | Changes in 90 days | Recorded defects | Note to verify |
| --- | ---: | ---: | ---: | ---: | --- |
| `RefundPolicy.decide` | 18 | 5 | 14 | 3 | Many branches and continuous changes |
| `LegacyCsvParser.parse` | 31 | 4 | 0 | 0 | High score but stable; likely unavoidable format logic |
| `PromotionService.apply` | 12 | 3 | 21 | 2 | Volatile rules, regression risk |
| `HealthController.ping` | 1 | 0 | 8 | 0 | Frequent edits, very simple logic |
| `OrderRepository.findPage` | 4 | 1 | 17 | 1 | Low branch score; inspect SQL, I/O, and authorization |

**Every number in this table is a hypothetical example for practicing metric reading**, not a report from a real repository.

A sensible investigation order could be:

1. Inspect `RefundPolicy.decide` and `PromotionService.apply`, as both combine notable complexity with frequent changes and recorded bugs.
2. Do not rush to refactor `LegacyCsvParser.parse` just for its high score; check upcoming change needs, tests, and future risk.
3. For `OrderRepository.findPage`, low cyclomatic complexity does not rule out slow queries, intricate SQL, or authorization flaws.

A **hotspot** is not automatically the top row of any single table. It is typically where **technical difficulty meets change pressure or business impact**, causing the team to repeatedly pay maintenance costs.

### Observing Across Levels

```text
Repository
    |
    +-- Module/package: which area has a clear complexity tail?
    |       |
    |       +-- Class: are multiple complex methods concentrated here?
    |               |
    |               +-- Method: which branches and states are hard to follow?
    |
    +-- Change history: which files/classes are edited frequently?
    |
    +-- Domain impact: which flows are sensitive to errors, money, or permissions?
```

There is no need to collapse everything into an unexplained "composite quality score." Maps work better when you can drill down while keeping individual metrics visible.

## 7. Combining Complexity With Change Frequency

A pragmatic approach looks at two axes:

- **Complexity or comprehension difficulty:** static measurements combined with reader assessment.
- **Change frequency (*churn*):** edit counts, change scope, or revision history over a defined period.

Directional prioritization matrix:

| | Infrequent changes | Frequent changes |
| --- | --- | --- |
| **Low complexity** | Routine monitoring | Keep tests and contracts clear when modifying |
| **High complexity** | Assess risk when changes become necessary; not necessarily urgent | Strong candidate for investigation, stronger tests, and design improvement |

Complex but stable code may cost less day-to-day than complex code edited every week. Conversely, a rarely edited security format decoder may still warrant priority inspection if a single bug there has severe consequences.

### Using Git History With Limits

Version control history shows which files change often, with caveats:

- A repo-wide formatting commit spikes churn without logic changes.
- Renames/moves can break file history if retrieval does not track renames.
- Git records edits mainly by file/diff; attributing churn accurately to **one method** needs extra analysis beyond `git log --stat`.
- Large files naturally get touched more than small files; check change proportions, scope, and intent.
- Commit counts depend on squashing/merging habits and task slicing; not a universal yardstick.
- "Zero commits" does not mean "zero risk," especially in critical yet rarely exercised code.

If measuring over 90 days, state the window, file scope, and whether formatting commits or generated code were excluded. Never directly compare "20 edits" across two teams with totally different commit workflows and declare one team writes worse code.

## 8. Business Impact, Tests, and Defect History Change Priorities

Complexity is one factor; real risk also depends on the consequences of failure and the ability to catch bugs.

Examples:

- An access-control method with cyclomatic complexity 8 where one bug exposes private data.
- A string formatter scoring 25, used only internally with thorough test coverage.
- A discount function scoring 12, edited weekly with frequent regressions.
- A pipeline with few branches that updates multiple tables without a transaction.

Picking only the **highest complexity score** can miss the actual highest risk.

A helpful investigation table might track:

| Attribute | Question |
| --- | --- |
| Complexity | Are there many decisions, deep nesting, or hard-to-follow dependencies? |
| Churn | Has it been modified often recently? |
| Defects | Have incidents or regressions been observed? |
| Impact | Do errors affect money, data, permissions, or only UI display? |
| Tests | Do tests describe key branches and invariants? |
| Ownership | Is maintenance responsibility clear and understood? |
| Roadmap | Is major change planned for this feature soon? |

You do not need to multiply columns into a single risk score. If a team uses an internal ranking formula, publish the weights and validate them against real cases. Multiplying `complexity × churn` can seed an initial list, but never replaces assessing business impact.

## 9. Hands-On Java Example: From Deep Nesting to Clear Decision Flow

Suppose a system has simple refund rules:

- Only captured payments are eligible for refund.
- Do not refund twice.
- Only refund within the allowed window.
- Refunds **over** 1,000,000 VND require manager approval.
- Refunds of **exactly** 1,000,000 VND do **not** require extra approval.

Data model and decision enum:

```java
record RefundRequest(
        long amountVnd,
        boolean paymentCaptured,
        boolean alreadyRefunded,
        boolean withinRefundWindow,
        boolean managerApproved
) {
    RefundRequest {
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Refund amount must be positive");
        }
    }
}

enum RefundDecision {
    NOT_CAPTURED,
    ALREADY_REFUNDED,
    EXPIRED,
    NEEDS_APPROVAL,
    APPROVED
}
```

Initial version with multiple nested levels:

```java
final class LegacyRefundPolicy {
    RefundDecision decide(RefundRequest request) {
        if (request.paymentCaptured()) {
            if (!request.alreadyRefunded()) {
                if (request.withinRefundWindow()) {
                    if (request.amountVnd() <= 1_000_000L
                            || request.managerApproved()) {
                        return RefundDecision.APPROVED;
                    }
                    return RefundDecision.NEEDS_APPROVAL;
                }
                return RefundDecision.EXPIRED;
            }
            return RefundDecision.ALREADY_REFUNDED;
        }
        return RefundDecision.NOT_CAPTURED;
    }
}
```

We can rewrite it with early-exclusion guard clauses:

```java
final class RefundPolicy {
    private static final long APPROVAL_THRESHOLD_VND = 1_000_000L;

    RefundDecision decide(RefundRequest request) {
        if (!request.paymentCaptured()) {
            return RefundDecision.NOT_CAPTURED;
        }
        if (request.alreadyRefunded()) {
            return RefundDecision.ALREADY_REFUNDED;
        }
        if (!request.withinRefundWindow()) {
            return RefundDecision.EXPIRED;
        }
        if (request.amountVnd() > APPROVAL_THRESHOLD_VND
                && !request.managerApproved()) {
            return RefundDecision.NEEDS_APPROVAL;
        }
        return RefundDecision.APPROVED;
    }
}
```

The revised version has observable advantages:

- **Rejection reasons** appear in priority order; readers do not hold four nested conditions in mind.
- The threshold is named with its `VND` unit.
- Each branch returns a meaningful `RefundDecision` enum instead of free-form strings.
- Tests can target the `1_000_000L` and `1_000_001L` boundary directly.

Both still contain **four `if` statements**; under the simple cyclomatic rule shown earlier, the score **does not necessarily drop**. Yet nesting depth decreases and the business flow becomes clearer.

Here is a key lesson: **a successful refactor does not require every metric to go down**.

### Refactoring Can Alter Behavior If Boundaries Are Not Checked

Writing `amountVnd() >= APPROVAL_THRESHOLD_VND` instead of `>` would force an exact 1,000,000 VND refund to require approval, violating the stated requirement. Complexity score stays identical.

Similarly, swapping the check order of `alreadyRefunded` and `withinRefundWindow` changes which rejection reason the API returns. When the reason is part of the contract, this is not a purely structural change.

## 10. Verifying Equivalence and Branch Coverage

A behavior-oriented test suite should confirm key scenarios:

| Scenario | Expected outcome |
| --- | --- |
| Payment not captured | `NOT_CAPTURED` |
| Captured but already refunded | `ALREADY_REFUNDED` |
| Not refunded but expired | `EXPIRED` |
| Valid, 1,000,000 VND, unapproved | `APPROVED` |
| Valid, 1,000,001 VND, unapproved | `NEEDS_APPROVAL` |
| Valid, large amount, approved | `APPROVED` |

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RefundPolicyTest {
    private final RefundPolicy policy = new RefundPolicy();

    @Test
    void checksPriorityAndApprovalBoundary() {
        assertEquals(RefundDecision.NOT_CAPTURED,
                policy.decide(new RefundRequest(100L, false, false, true, true)));
        assertEquals(RefundDecision.ALREADY_REFUNDED,
                policy.decide(new RefundRequest(100L, true, true, true, true)));
        assertEquals(RefundDecision.EXPIRED,
                policy.decide(new RefundRequest(100L, true, false, false, true)));
        assertEquals(RefundDecision.APPROVED,
                policy.decide(new RefundRequest(1_000_000L, true, false, true, false)));
        assertEquals(RefundDecision.NEEDS_APPROVAL,
                policy.decide(new RefundRequest(1_000_001L, true, false, true, false)));
        assertEquals(RefundDecision.APPROVED,
                policy.decide(new RefundRequest(1_000_001L, true, false, true, true)));
    }

    @Test
    void newImplementationMatchesOldOnSelectedDomain() {
        LegacyRefundPolicy oldPolicy = new LegacyRefundPolicy();

        for (boolean captured : new boolean[] {false, true}) {
            for (boolean refunded : new boolean[] {false, true}) {
                for (boolean withinWindow : new boolean[] {false, true}) {
                    for (boolean managerApproved : new boolean[] {false, true}) {
                        for (long amount : new long[] {1L, 1_000_000L, 1_000_001L}) {
                            RefundRequest request = new RefundRequest(
                                    amount, captured, refunded, withinWindow,
                                    managerApproved);
                            assertEquals(
                                    oldPolicy.decide(request),
                                    policy.decide(request));
                        }
                    }
                }
            }
        }
    }
}
```

The final loop checks **48 combinations** of four boolean flags and three selected amounts (2 × 2 × 2 × 2 × 3). It provides equivalence evidence **over the tested set**, not mathematical proof across every `long` value and out-of-scope scenario.

The existence of this test **does not lower production complexity scores**. Never "optimize scores" by dropping essential test cases. The goal is reducing change risk, not reducing conditions inside tests.

### Coverage Awareness

- **Line coverage:** which lines executed during tests.
- **Branch coverage:** which decision branches were traversed.
- **Mutation testing:** intentionally mutating logic to verify tests catch the change.
- **Business-invariant testing:** verifying conditions the system must always uphold.

High coverage alone does not guarantee correctness. Tests can traverse every branch without asserting key outcomes. For complex code, design test cases from business rules, boundaries, and risks.

## 11. Re-Measuring After Refactoring: Do Not Chase Only a Lower Number

After updating `RefundPolicy`, a comparison table might look like this:

| Metric/observation | Before | After | Interpretation |
| --- | --- | --- | --- |
| Direct `if` count | 4 | 4 | Cyclomatic score under illustrative rule unchanged |
| Max `if` nesting depth | 4 | 1 | Reduced nested context |
| Threshold naming | Inline literal | `APPROVAL_THRESHOLD_VND` | Rule and unit easier to locate |
| Return type | `RefundDecision` | `RefundDecision` | Contract preserved |
| Key scenario tests | Baseline needed confirmation | Boundary and equivalence tests added | Better behavioral evidence |
| Understandability | Needs real review | Needs real review | Cannot be inferred from the numbers above |

This table reflects the **example's structure**, not output from a specific static analyzer. If a tool computes cognitive complexity, measure with the exact same tool/version and record real output rather than guessing scores.

A proper post-refactor check asks:

1. Are critical behaviors and precedence preserved?
2. Can a new reader quickly see why a refund is rejected?
3. When adding a new rule, is there a clear place to edit?
4. Did hotspots across the module shrink, stay flat, or merely move to another file?
5. Have tests and error contracts become easier to maintain?

Do not split one method into ten helpers just to lower each helper's score if readers now jump across ten files to trace one decision.

## 12. Beware of "Shifting" Complexity Elsewhere

A refactor can turn:

```text
OrderService.calculate()
    - multiple ifs
    - understood immediately in one file
```

into:

```text
OrderService.calculate()
    -> PolicyFactory
       -> PolicyRegistry
          -> RuleDispatcher
             -> RuleEvaluator
                -> business conditions
```

The complexity score of `OrderService.calculate()` drops while **indirection** and total concepts needed to understand the flow can increase.

Therefore, when tracking improvements, inspect:

- Metrics in the **modified method**.
- Distribution across the **class, package, or related business flow**.
- Number of hops across classes, dependencies, and configuration to locate a rule.
- Whether new requirement changes now touch more places.
- Perceived clarity verified through reviews or real maintenance tasks.

That is why you cannot simply post "every method must be under 10" and call it done. Thresholds can alert you, yet **optimizing scores in isolation** encourages cosmetic splitting without solving system-level complexity.

### "Low" Complexity Can Hide Major Risks

A repository method with a single SQL call can contain multi-join queries and business branches inside the database. A one-line HTTP call can contact an unstable service requiring uncertain state handling.

Java syntax metrics miss the complexity of query plans, schemas, retries, timeouts, or cross-service dependencies. Combine measurements at the appropriate layers.

## 13. Use Metrics to Prioritize Work, Not Rank People

A constructive workflow with metrics:

1. Pick top methods in the high-complexity tail.
2. Combine with churn, recorded bugs, and upcoming change plans.
3. Read representative examples with someone who understands the domain.
4. Identify the risk type: branching, state explosion, coupling, or missing contracts.
5. Choose the smallest helpful action: add tests, rename, split responsibilities, simplify conditions, or keep intact if justified.
6. Re-measure and re-evaluate when real changes happen.

Never use cyclomatic complexity or line counts as **individual productivity KPIs**. These figures depend on task type, responsibility boundaries, frameworks, and code history. Someone cleaning up a complex legacy subsystem can deliver huge quality gains while the module's complexity score stays elevated for some time.

Setting "lowest score wins" incentivizes hiding necessary logic or over-fragmenting code to look good. The true quality goal is **reducing defect risk and change cost in areas that matter**.

### Alert Thresholds Should Be Local Policy

A team can configure tool warning thresholds when new code exceeds an agreed level. Thresholds should be:

- Interpreted per **tool definition and version**.
- Applied to the right scope (production code, excluding generated code where appropriate).
- Treated as signals to review, not automatic proof of bad code.
- Adjusted when producing too many false alarms or missing risky areas.
- Open to documented exceptions for clear business reasons.

No single cyclomatic/cognitive threshold fits every Java project.

## 14. Collecting and Presenting Data to Track Trends

A periodic report can group by module:

| Module | Methods measured | Median | p90 | Methods over threshold | Hotspot to inspect |
| --- | ---: | ---: | ---: | ---: | --- |
| Checkout | 120 | 2 | 9 | 7 | Free-shipping and delivery policies |
| Payments | 90 | 3 | 11 | 9 | Payment state transitions |
| Reports | 150 | 2 | 7 | 5 | Report data filters |

This table is **illustrative**, not measured from a repository. To compare weekly trends, keep scope and counting consistent, or annotate clearly when analyzer versions change.

Beyond static snapshots, track:

- **New hotspots emerging** in actively changing code.
- **Improved hotspots** alongside their test and review coverage.
- **Complexity distribution of new code** vs. legacy code, avoiding raw totals alone.
- **Relationship between hotspots and regression bugs** over a period.
- **Frequently edited code lacking behavioral tests**.

Distinguish **code changes** from **measurement changes**. Upgrading an analyzer can score certain syntax differently; mark tool changes on charts so trends do not mislead.

### Suggested Distribution Chart

```text
Methods by cyclomatic complexity range (hypothetical example)

1–3      ############################  56
4–6      ##########                    20
7–10     ######                        12
11–20    ####                           8
>20      ##                             4

Total: 100 methods
```

The chart shows most methods stay low while a small tail scores high. From here, inspect the 12 methods above 10 alongside churn and business scope.

Do not treat the chart as a bug ranking; it is a guide to **where to read closely first**.

## 15. Workflow for Inspecting and Improving a Hotspot

Suppose `RefundPolicy.decide` scores high, changes continuously, and produces bugs. Follow this workflow:

### Step 1: Verify Measurement Data

Confirm method name, scope, analyzer version, and change history are accurate. Never start refactoring from just a filename and a number.

### Step 2: Read Flow and Map Rules

Diagram or list the decisions: payment captured, already refunded, within window, exceeds approval threshold. Identify **precedence order and invalid inputs**.

### Step 3: Choose Action Based on Root Cause

- If unreadable solely from nesting: consider guard clauses.
- If conditions repeat across places: name and centralize shared rules.
- If multiple booleans create impossible combinations: consider enums/domain types.
- If one method mixes decisions and I/O: separate boundaries for testability.
- If multiple algorithms vary independently: consider strategy or responsibility extraction.

### Step 4: Pin Down Behavior Before Editing

Write tests covering key branches, boundary values, error cases, and side effects. Document current behavior when needed to separate refactoring from intentional business changes.

### Step 5: Refactor Incrementally and Re-Measure

Run the same analyzer; check method score and related module distribution. If one method's score drops while overall coupling rises, it may not be an improvement.

### Step 6: Evaluate Maintenance Outcome

Have someone else read the updated code, walk through an upcoming requirement, or count files touched. Passing tests and lower complexity are useful evidence, but do not replace comprehension checks.

### Step 7: Record the Decision

You may intentionally keep a complex method if it is the clearest expression of a state-transition table and has strong tests. **Intentionally keeping code intact** after review is a valid engineering decision, not a failure.

## 16. Common Misinterpretations of Complexity Metrics

**"Low average complexity means maintainable code."** Averages hide a handful of hotspots in the tail of the distribution.

**"The highest-scoring method must be fixed first."** Factor in churn, criticality, tests, and roadmap; it may be stable and low risk.

**"High cyclomatic complexity means exact test count equals that score."** The metric describes control paths, not data values, invariants, or compound conditions.

**"All tools calculate cyclomatic/cognitive complexity the same way."** Counts depend on definitions and versions; comparisons require matching conditions.

**"Fewer `if` statements are always better."** A clear `switch` or guard clauses can be the right expression. Replacing `if` blocks with string maps/registries does not guarantee clarity.

**"Splitting methods small enough eliminates complexity."** Logic may simply move from one file into many indirection layers.

**"High coverage proves code has no risk."** Coverage signals executed code; correctness depends on assertions, data, and tested invariants.

**"Frequently changed files mean bad code."** Active feature areas naturally have high churn; separate change purpose from real impact.

**"Metrics jumping after a tool upgrade mean quality dropped."** First verify whether measurement definitions changed.

**"Metrics can evaluate individual developers."** Code metrics do not directly capture skill, task difficulty, or a person's broader impact.

**"Passing quality thresholds means we are done."** Thresholds are supporting guardrails; high-risk flows still demand proper tests, reviews, and design.

## 17. Case Study Exercises

### Scenario A: Same Average, Very Different Distributions

Module A method scores: `3, 3, 3, 3, 3, 3`. Module B scores: `1, 1, 1, 1, 1, 13`.

Compute the mean, median, and max for both modules. Why can relying solely on the mean miss a spot worth inspecting? What else would you ask before prioritizing Module B?

### Scenario B: Complex Yet Stable Parser

A parser has cyclomatic complexity 28, rarely changed in two years, strong tests, and zero recorded incidents. Another policy scores 12 but changes weekly with recurring regressions.

Choose which to inspect first based on **impact, change pressure, and evidence**, not the highest raw score. Under what conditions should the parser still be prioritized?

### Scenario C: Lower Score, Higher Dependencies

A 150-line method scoring 20 is split into 15 helpers across multiple classes. Every helper scores under 5, yet a single business edit now requires updating 8 files and a registry config.

Analyze whether method-level scores are masking structural complexity. Propose metrics and review checks to assess true maintainability.

### Scenario D: Refactoring Refund Rules

Starting from `LegacyRefundPolicy`, rewrite it with guard clauses while preserving rejection order and the 1,000,000 VND threshold. Write tests for uncaptured payments, already refunded, expired, large unapproved amounts, and exact threshold amounts. Point out which metrics might drop and which might stay unchanged.

### Scenario E: High Coverage With a Bug Still Present

A pricing method has 100% line coverage and 90% branch coverage. In production, orders of exactly 500,000 VND are charged wrongly because the condition used `>` instead of `>=`.

Explain why coverage failed to prove correctness and how to add boundary tests. Does the method's cyclomatic complexity need to change to fix the bug?

### Scenario F: Cross-Team Complexity Leaderboard

A dashboard compares commit counts, complexity, and bug counts across three teams to rank individual productivity. One team maintains a legacy payment system, one builds new UI, and one works with generated code.

List factors distorting the comparison. Redesign the dashboard's goal toward finding **maintenance hotspots** and guiding improvements instead of grading people.

For each scenario, reason through the chain: **metric → distribution → change context → business risk → manual inspection → action and verification**.

## 18. Key Takeaways

**Complexity and distribution of hard-to-understand spots** should build a map supporting maintenance, not a single-number scoreboard.

- Cyclomatic complexity reflects control-flow structure; cognitive complexity tries to reflect reading effort, especially nesting.
- Size, nesting depth, coupling, churn, defects, and tests add dimensions a single metric misses.
- Averages can hide a few highly complex methods. Inspect medians, distribution tails, top-N, and specific locations.
- Prioritize inspecting areas that are both hard to understand and **frequently changing or high-impact**, rather than chasing the highest score.
- Keep tool definitions, scopes, and timeframes consistent; every metric needs a source and context.
- Refactor to make rules clearer and safer, not merely to pull scores down. Protect behavior with tests and evaluate impact across the business flow.
- Use metrics as conversation signals within the team; never infer individual ability or bug probability straight from a score.

The ultimate goal is knowing **which code makes changes hard, why it is hard, and what action genuinely improves it**. A well-understood, bounded set of metrics helps teams locate those spots sooner.
