# Cognitive Complexity and Differences Between Metrics

In a software project, saying “this piece of code is too complex” can mean many things: hard to read, too many control branches, a huge number of test paths, slow data processing, or depending on too many other components. Those issues are related, yet they **cannot be replaced by a single metric**.

This lesson belongs to the **Complexity** chapter of **CODE_QUALITY_FUNDAMENTALS**, aimed at understanding the attributes that determine whether source code is **reliable, understandable, and modifiable**. The focus is **Cognitive Complexity**, how it differs from other common metrics, and how to use measurements to improve code in real contexts.

## 1. We Must Ask “Complex in What Sense?”

Imagine three snippets of code:

- A method has many nested conditional blocks yet processes only a few records. It may run fast, but the reader has to hold many conditions in mind to understand when each branch runs.
- A method consists of a simple loop yet performs a two-level nested search over millions of elements. The structure may be easy to read, but runtime grows quickly with input size.
- A method is only three lines long, sequentially calling five different services. Its local complexity score may be low, yet the overall business behavior remains hard to understand and recover from on failure.

Therefore, clarify what you want to evaluate:

| Perspective | Primary question | Example metrics or evidence |
| --- | --- | --- |
| **Cognitive** | How much context must the reader hold and how many control flows must they trace? | Cognitive Complexity, reviewing nested branches, naming and code structure |
| **Control flow** | How many independent paths exist in the control-flow graph? | Cyclomatic Complexity |
| **Structural path count** | How many loop-free paths can arise in the method under a tool's model? | NPath Complexity |
| **Algorithmic and resource** | As data size grows, how do time and memory grow? | Big-O, benchmarks, profiling, actual measurements |
| **Size and code surface** | How many lines or code operations must be inspected? | LOC, statement count, method count |
| **Coupling / dependencies** | Which components are affected when one component changes? | Coupling, fan-out, dependency graphs, module boundary reviews |

There is no reliable formula like “low Cognitive Complexity ⇒ fast algorithm” or “fewer lines ⇒ easy to maintain.” Each metric captures only part of the picture.

## 2. What Is Cognitive Complexity?

**Cognitive Complexity** is a static measure designed to estimate **how difficult it is for a human to read and follow control flow**. The core idea, popularized by SonarSource, is that structures interrupting linear reading flow normally incur cognitive cost, and structures nested inside other control structures make tracking scenarios harder.

Three key ideas apply:

1. **Changes in reading flow:** `if` branches, loops, `catch`, multi-branch conditionals, or certain control jumps force the reader to think about where execution goes next.
2. **Cost of nesting:** understanding an `if` inside two outer `if` statements generally requires remembering the enclosing conditions. Thus, many structures receive an extra penalty proportional to nesting depth.
3. **Readability is not identical to fewer constructs:** some syntax that expresses familiar cases more clearly may be treated differently depending on tool rules and versions.

This is a **model-based scoring rule**, not the actual number of seconds a real person needs to understand a method. Actual comprehension also depends on variable names, domain knowledge, contract quality, side effects, responsibility placement, and reader experience.

### 2.1. Patterns That Commonly Increase Cognitive Cost

**Deep nesting of conditions:**

~~~java
if (authenticated) {
    if (accountActive) {
        if (hasPermission) {
            performAction();
        }
    }
}
~~~

To understand when `performAction()` is called, the reader must hold all three conditions at once. Adding `else`, error handling, loops, or nested `try/catch` increases tracking cost sharply.

**Many implicit control paths:** scattered return branches in a long method, labeled `break`, multiple `catch` blocks with differing behavior, or overly long boolean conditions make it hard for readers to reconstruct the execution flow.

**Scattering logic out of context in hard-to-follow ways:** a very short function calling a chain of vaguely named functions can still be hard to understand, even if its own Cognitive Complexity score is low.

On the other hand, some branches and loops are essential expressions of business rules. The goal is not to force every method to score 0, but to **reduce comprehension effort and risk of mistaken edits**.

### 2.2. Scoring Rules Depend on the Tool

Sonar's rules for Cognitive Complexity account for constructs that break linear control flow, nesting depth, and specific cases such as sequences of logical operators, recursion, or special control syntax. How **`switch` / switch expressions, `else if`, ternary operators, lambdas, pattern matching, `catch`, and newer syntax** are scored must be verified against the documentation of **the exact tool version in use**.

Do not assert that one point-addition formula applies universally to every language and version. To compare two measurements, keep the language, analysis rules, analyzer version, and measurement scope consistent.

## 3. Java Example: Same Branch Count, Different Reading Difficulty

Suppose a business rule grants an order a discount when:

- The order exists.
- The order is paid.
- The order is not cancelled.
- The total amount is at least **500,000 VND**.

We use a `record` (Java 16+) to represent the data:

~~~java
record Order(long totalVnd, boolean paid, boolean cancelled) {}
~~~

### 3.1. Nested Branches Version

~~~java
final class EligibilityNested {
    static boolean eligible(Order order) {
        if (order != null) {
            if (order.paid()) {
                if (!order.cancelled()) {
                    return order.totalVnd() >= 500_000;
                }
            }
        }
        return false;
    }
}
~~~

Reading flow descends through three levels of `if`. To understand the innermost `return`, the reader must remember all three enclosing conditions.

### 3.2. Guard Clause Version

~~~java
final class EligibilityGuards {
    static boolean eligible(Order order) {
        if (order == null) {
            return false;
        }
        if (!order.paid()) {
            return false;
        }
        if (order.cancelled()) {
            return false;
        }
        return order.totalVnd() >= 500_000;
    }
}
~~~

In the second version, each condition rules out an ineligible case early. The main path sits at the bottom of the method without three levels of nesting.

### 3.3. Why Can the Scores Differ?

In a **simplified model** counting only `if` statements and nesting depth:

| Metric | Nested version | Guard clause version |
| --- | --- | --- |
| Number of `if` statements | 3 | 3 |
| Cyclomatic Complexity via “decisions + 1” | 4 | 4 |
| Cognitive cost from three `if`s (illustrative 1 + 2 + 3 vs. 1 + 1 + 1) | 6 | 3 |
| Number of cases to consider under business rules | Does not shrink automatically | Does not shrink automatically |
| How the main path is read | Track three nested conditions | Filter out failure cases sequentially |

**The cognitive values 6 and 3 in the table illustrate the principle of nesting penalties**, not raw output from a specific tool. For more complex expressions and syntax, consult your analyzer to see the actual reported score.

Both versions still have three `if` decisions, so **Cyclomatic Complexity does not drop** under basic counting. Readers may find the guard version easier to follow, yet that alone does not mean the code automatically tests all rules or has no bugs.

### 3.4. Protecting Behavior During Refactoring

You can use JUnit 5 to check boundary cases:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class EligibilityTest {
    @Test
    void rejectsMissingOrder() {
        assertFalse(EligibilityGuards.eligible(null));
    }

    @Test
    void rejectsUnpaidOrder() {
        assertFalse(EligibilityGuards.eligible(
                new Order(800_000, false, false)));
    }

    @Test
    void rejectsCancelledOrder() {
        assertFalse(EligibilityGuards.eligible(
                new Order(800_000, true, true)));
    }

    @Test
    void acceptsPaidActiveOrderAtThreshold() {
        Order order = new Order(500_000, true, false);
        assertTrue(EligibilityGuards.eligible(order));
        assertEquals(
                EligibilityNested.eligible(order),
                EligibilityGuards.eligible(order));
    }

    @Test
    void rejectsOrderBelowThreshold() {
        assertFalse(EligibilityGuards.eligible(
                new Order(499_999, true, false)));
    }
}
~~~

These tests confirm several important cases, yet **do not prove all inputs behave identically**. When changing structure, pay attention to check order, conditions with side effects, exceptions, and early exits. In this example, `record` accessors have no side effects and conditions preserve the same order, making refactoring relatively safe.

## 4. What Does Cyclomatic Complexity Measure?

**Cyclomatic Complexity** is tied to the control-flow graph and its number of linearly independent paths. For a standard control-flow graph, it can be expressed as:

`V(G) = E - N + 2P`

where `E` is the number of edges, `N` is the number of nodes, and `P` is the number of connected components under the model's counting convention. For a single method with one entry and one exit in the simple model, we commonly approximate it as **1 + number of decision points**.

Example:

~~~java
static String feeLabel(int totalVnd, boolean vip) {
    if (vip) {
        return "FREE";
    }
    if (totalVnd >= 500_000) {
        return "FREE";
    }
    return "STANDARD";
}
~~~

There are two `if` branches, so basic counting gives a cyclomatic complexity of **3**. This describes the structure of independent paths, not “the method has exactly three input datasets” or “any three tests are enough.”

### 4.1. Where Is Cyclomatic Complexity Useful?

- Identifying methods with many control branches that deserve careful review.
- Suggesting the number of independent control-graph paths to consider when designing tests.
- Tracking control-structure changes across refactorings.
- Spotting high-branch regions at risk of hiding edge cases.

Do not interpret a cyclomatic score as the **minimum number of tests guaranteeing zero bugs**. Testing also requires boundary values, valid and invalid data, business contracts, shared state, side effects, and error conditions. One path can encompass many distinct important input conditions.

### 4.2. How Does It Differ from Cognitive Complexity?

Cyclomatic Complexity looks at **control-flow branching**. Cognitive Complexity also emphasizes **the burden of tracking nested structures**. Thus, reducing nesting depth with guard clauses can lower cognitive cost while the branch count stays the same.

Different analyzers may count `&&`, `||`, `switch` branches, ternary expressions, exception handling, or new syntax differently. Do not compare scores from two tools with different rules as if they shared identical units.

## 5. NPath Complexity: Path Counts Can Grow Faster Than Branch Counts

**NPath Complexity** estimates the number of acyclic execution paths in a piece of code based on the structure of conditions and branches. This measure is especially helpful for spotting cases with many execution combinations.

For example, consider four sequential independent conditions:

~~~java
if (needsEmail) {
    sendEmail();
}
if (needsSms) {
    sendSms();
}
if (needsAudit) {
    writeAudit();
}
if (needsReceipt) {
    generateReceipt();
}
~~~

Each `if` has a choice to enter or skip. Under a simple combinatorial model, four independent choices produce **2^4 = 16** path combinations. Meanwhile, basic Cyclomatic Complexity counting gives only **4 + 1 = 5**.

This is an important distinction: branch count grows linearly, whereas **path combinations** can grow exponentially when independent conditions are sequenced.

Not every combination is **feasible on real data**. For instance, `needsReceipt` might only be true when `needsEmail` is true; business constraints then rule out some combinations. Different NPath tools may also calculate boolean expressions, `switch`, loops, or early exits using different rules. Hence, NPath is a **signal of potential path space**, not an exact counter of business test cases needed.

When NPath is large, check whether many state combinations are allowed, which ones are meaningful, and whether related behaviors can be grouped into clearer decisions. Adding an abstraction layer does not by itself reduce the number of business cases.

## 6. Big-O: Runtime Cost Complexity, Not Reading Difficulty

**Big-O** typically describes the order of growth of time or memory relative to input size `n`, under assumptions about data structures and operations. A readable algorithm can still be far too slow as data grows.

Suppose we need to check whether a list contains duplicate IDs.

### 6.1. Scanning Pairs of Elements

~~~java
import java.util.List;
import java.util.Objects;

final class DuplicateSearch {
    static boolean hasDuplicate(List<String> ids) {
        for (int i = 0; i < ids.size(); i++) {
            for (int j = i + 1; j < ids.size(); j++) {
                if (Objects.equals(ids.get(i), ids.get(j))) {
                    return true;
                }
            }
        }
        return false;
    }
}
~~~

With an `ArrayList`, indexed lookup normally has constant cost. Without an early duplicate, the algorithm compares roughly `n(n-1)/2` pairs, i.e., **O(n²)** time. Extra memory beyond the input list is **O(1)**.

If a `LinkedList` is passed in, `get(i)` does not have the same index-access cost as `ArrayList`. Therefore, complexity analysis must state **the data structure and operation assumptions**; looking solely at loop count is insufficient.

### 6.2. Using a Set to Detect Seen Elements

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

final class DuplicateSearchFast {
    static boolean hasDuplicate(List<String> ids) {
        Set<String> seen = new HashSet<>();
        for (String id : ids) {
            if (!seen.add(id)) {
                return true;
            }
        }
        return false;
    }
}
~~~

Assuming reasonable hash distribution and constant average cost for `HashSet.add`, the second algorithm has expected time **O(n)** and extra memory **O(n)** when storing seen elements. Actual performance also depends on data size, hashing cost, collisions, allocation, and memory limits.

Comparison:

| Perspective | Pairwise scan | Using `HashSet` |
| --- | --- | --- |
| Typical time order | O(n²) with O(1) indexed access | Expected O(n) with suitable hashing |
| Extra memory | O(1) | O(n) |
| Loop depth | Two levels | One level |
| Things to verify | `List` implementation, data size | `equals`/`hashCode` behavior, memory budget |
| Readability | Can be easy to read for very small inputs | Often directly expresses the “already seen” idea |

An algorithmic improvement can simultaneously reduce nesting depth and speed up execution, while also introducing a data structure, memory consumption, and reliance on hash contracts. Never choose mechanically from Big-O without considering input size and resource constraints.

## 7. LOC, Statement Counts, and Composite Metrics

**Lines of Code (LOC)** or statement counts help gauge relative scale, yet **long code is not automatically hard to understand**. A 50-line method of clearly named assignments can be easier to read than a 5-line expression with nested conditionals and ternary operators. LOC also shifts easily with formatting or rules for counting comments and blank lines.

**Halstead metrics** derive from operator and operand counts under a syntactic model. They can describe expression volume and certain lexical properties, yet do not express business rules or architectural comprehension cost.

**Maintainability Index** is a composite metric with variants combining measures such as Halstead, Cyclomatic Complexity, and LOC. Normalization, scales, and alert thresholds are not uniform across tools. You cannot take “80” from tool A and claim it beats “75” from tool B without knowing how each calculates its score.

**Coupling/fan-out** shows how many other parts a component depends on, which can hint at change fragility when dependencies are unstable. However, high dependency count is not automatically a flaw: a coordinator class may legitimately call multiple well-separated components. Boundary quality, stability, and the nature of dependencies matter more than raw counts.

## 8. Comparison Table of Metrics

| Metric | Focuses on | Good at detecting | Cannot prove |
| --- | --- | --- | --- |
| **Cognitive Complexity** | Effort to follow control structures | Deep nesting, tangled reading flow | Runtime speed, business correctness, all reading costs |
| **Cyclomatic Complexity** | Independent paths in control-flow graph | Heavy branching, spots needing care in test design | Sufficient test count, actual reading difficulty |
| **NPath Complexity** | Structural path combinations | Combinatorial explosion across branches | That all paths are feasible or need separate tests |
| **Big-O** | Resource growth with input size | Risk of failing to scale on large data | Constant factors, real latency, readability |
| **LOC** | Code size under a counting rule | Oversized areas worth reviewing for splitting | Design quality or correctness |
| **Halstead/MI** | Syntactic properties or composite score | Comparing trends under the same ruleset | Absolute quality or good architectural decisions |
| **Coupling/fan-out** | Relationships between components | Dependency reach that may impact edits | Business meaning and stability of dependencies |

Metrics **complement one another**. When a metric increases, the next question should be “why?” rather than “how do I tweak the code to get the lowest number?”

## 9. A Low Score Does Not Guarantee Understandable Code

Consider this pseudocode:

~~~java
final class CheckoutCoordinator {
    Receipt checkout(OrderRequest request) {
        return orchestrator.execute(request);
    }
}
~~~

The method makes one call and typically has low Cognitive Complexity and Cyclomatic Complexity. Yet `orchestrator.execute` may hide validation, pricing, inventory reservation, payment, event publishing, and failure handling. To understand correctness across the whole flow, the reader still has to trace contracts across multiple components.

This highlights two risks:

1. **Merely shifting complexity to other functions:** slicing a long method into vaguely named functions can lower local scores without reducing total comprehension effort.
2. **Distributed complexity:** retries, shared state, asynchrony, multi-step transactions, and API versioning often live outside the branches visible inside a single method.

Extracting functions is valuable when it represents an **independent unit of meaning** with a clear name, simple contract, and fitting responsibility. When evaluating, examine called functions, outputs, errors, side effects, and data boundaries too.

## 10. Distinguishing Metrics from Signals from Code Maintainers

A static metric is a **signal**, not a verdict on quality. Some methods have many branches because they clearly represent a state machine, are thoroughly tested, rarely change, and carry clear business annotations. Conversely, code with few branches can still be hard to control due to vague names, global variables, or external service calls.

You can combine multiple sources of evidence:

- **Maintainer review:** how long does it take to identify entry conditions, success flow, and failures?
- **Change history:** how many locations must be edited for one small rule change, and have regressions occurred?
- **Tests:** are business cases, edge conditions, error states, and integration paths protected?
- **Static metrics:** which methods have unusual structural profiles compared to the rest?
- **Operational observation:** are error rates, processing times, load, and memory usage meeting targets?
- **Context:** is this a throwaway PoC, an internal tool processing real data, or a service maintained for years?

A well-grounded refactoring decision should state the **real difficulty**, the **improvement goal**, and **how preserved behavior will be verified**.

## 11. Reducing Cognitive Complexity Meaningfully

### 11.1. Clarify Conditions and Exit Early on Failure Cases

Guard clauses help when preconditions are unmet and no further work is needed. However, avoid turning a long method into dozens of scattered `return` statements that are hard to follow; prioritize keeping the main path readable.

### 11.2. Name Business Concepts

Example:

~~~java
boolean eligible = customer.isVip()
        && order.totalVnd() >= minimumVipOrderVnd
        && !order.isCancelled();
~~~

These can be expressed as named functions or variables when each condition has an independent meaning. If logic repeats across multiple places for the same business rule, consider consolidating the rule into a single tested source. Do not extract just to shorten individual lines.

### 11.3. Use Structures That Match the Model

For discrete state lists, `switch` or data mappings can be clearer than long `if/else if` chains. For rules with multiple combinations, a *decision table* helps spot missing or conflicting cases. For processing stages, explicit states and transitions can outperform multiple independent boolean variables.

Whichever approach you choose, preserve requirements—especially unknown values, defaults, error cases, and future state extensibility.

### 11.4. Separate Pure Processing from External Dependencies

A pure calculation function is usually easier to test than one that calls APIs, checks conditions, writes data, and sends notifications. Keep orchestration flow straightforward, extract business rules into functions with clear inputs and outputs, and manage integration errors at appropriate boundaries.

### 11.5. Confirm Improvements with Tests and Review

Basic refactoring workflow:

1. Document current behavior and important business cases, including invalid inputs.
2. Write or strengthen appropriate regression tests.
3. Make only needed structural changes: reduce nesting, improve naming, or split responsibilities.
4. Re-run tests and inspect side effects, exceptions, and operation ordering.
5. Re-read the code from the perspective of someone who has never edited it, evaluating clarity of the main flow.
6. Use metrics as supporting evidence, checking scores in both new methods and called methods.

**Lowering a score while increasing coupling, hiding business rules, or altering behavior is a failed refactoring.**

## 12. How to Use Alert Thresholds Without Optimizing the Wrong Goal

Static analysis tools commonly set alert thresholds for Cognitive Complexity or Cyclomatic Complexity. Thresholds help teams prioritize reviews, yet they are **not an absolute scientific line between good and bad code**.

Practical usage:

- **Tie thresholds to purpose:** are you looking for hard-to-read functions, or areas needing more tests? Those two goals may use different metrics.
- **Start from codebase reality:** inspect score distributions, code types, language, age, and risk before applying uniform thresholds everywhere.
- **Watch new changes:** notice when an edited method increases nesting or control paths without a clear reason.
- **Do not force every function to 0:** some branches are real business logic; hiding them via syntax tricks can reduce clarity.
- **Track trends over time:** compare within the same analyzer version and rule set to avoid misreading tool changes.
- **Prioritize high-risk areas:** branches in payment, security, or data persistence may need deeper review and testing even below the threshold.

When a method triggers an alert, the right response is to **identify what makes it hard for readers to follow**. If the warning comes from a syntax quirk while the structure is clear and well tested, the team can document the rationale rather than refactoring solely to make a report look nicer.

## 13. Analysis Exercises

### Scenario A: Converting Nested `if`s to Guards

A function has four nested `if` statements. The team converts them into four guard clauses while preserving check order. Cognitive Complexity drops, yet Cyclomatic Complexity stays at 5 under the basic model.

**Question:** is the tool reporting incorrectly?

**Hint:** Not necessarily. The number of decision points did not change, while nesting depth dropped. The two metrics answer different questions. Tests are needed to confirm the transformation did not alter behavior.

### Scenario B: Replacing Double Loops with `HashSet`

A duplicate-checking method has two loops over an `ArrayList`. After refactoring, only one loop remains and it uses `HashSet`.

**Question:** which criteria improved, and what are the trade-offs?

**Hint:** Assuming suitable hashing, expected time can drop from O(n²) to O(n), and code may express intent more clearly. In exchange, extra memory rises from O(1) to O(n). Verify `equals`/`hashCode` semantics and input data characteristics.

### Scenario C: Splitting One Function into 12 One-Line Functions

The original function's Cognitive Complexity drops significantly after splitting, yet the new functions have names like `step1`, `step2`, and understanding the flow requires jumping across multiple files.

**Question:** did quality definitely improve?

**Hint:** No. Splitting code can scatter comprehension burden. Examine responsibility boundaries, naming, cohesion, side effects, and how many places must be tracked during edits.

### Scenario D: Many Tests Passing Yet Production Results Are Wrong

A method has low Cyclomatic Complexity and very high branch coverage, yet still miscalculates fees when an order hits the exact discount threshold.

**Question:** which metric failed to answer the business question?

**Hint:** Complexity scores and branch coverage do not prove tests supply the right input values. Boundary tests grounded in the specification and business invariants are required.

## 14. Review Question Checklist

When a method is flagged as “complex,” ask in turn:

1. **Complex in what way?** Many nested conditions, many path combinations, slow algorithm, or too many component dependencies?
2. **How was the score computed?** Which tool, version, rules, method scope, and language?
3. **Is any business behavior actually obscured?** Boundary conditions, early exits, errors, side effects, or shared state?
4. **Can intent be expressed more clearly?** Guard clauses, domain naming, decision tables, or responsibility boundaries?
5. **What is being traded off?** Memory, time, new dependencies, operational cost, or testing effort?
6. **How do we protect behavior when editing?** Regression tests, contract tests, benchmarks, or risk-based reviews?
7. **Are we merely shifting the problem elsewhere?** After extracting functions, are the overall flow and dependencies easier to understand?

**Cognitive Complexity helps spot where control flow may be hard to trace; Cyclomatic Complexity describes branching; NPath looks at path combinations; Big-O and benchmarks look at execution cost.** Knowing each metric's boundary helps teams use the right evidence for the right decision. In **CODE_QUALITY_FUNDAMENTALS**, the ultimate goal is code that is **reliable at runtime, easy to read, and safe to change as requirements evolve**, rather than hitting an isolated metric target.
