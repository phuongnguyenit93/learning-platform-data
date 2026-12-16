# Scope, Depth, and State-Count Limits of Practical Analysis

## Learning Objectives

Static analysis does not execute a program on a single input. It must reason over multiple branches, loops, Java calls, and object states to detect bugs before execution. However, **a practical analysis run always has a scope, a computation budget, and modeling assumptions**. Therefore, a result of “zero warnings” does not automatically mean “no bugs anywhere in the application.”

This lesson belongs to the **Analysis Sensitivity** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. These limits are framed in the context of Java source code and bytecode analysis: CFGs, data flow, abstract interpretation, symbolic execution, bug/security rules, and tool deployment in IDEs, builds, and CI.

After this lesson, you will be able to:

1. Distinguish **analysis scope**, **analysis depth**, and **state/path budget**.
2. Explain why skipping a library, capping call depth, or stopping loop unrolling can prevent a tool from seeing a buggy path.
3. Compute the maximum growth in path count from independent boolean branches and understand *path explosion*.
4. Distinguish **conservative over-approximation** from **dropping unexplored paths** (*under-approximation* or incomplete analysis).
5. Accurately interpret results: **bug**, **safe within proven scope**, **unknown**, **timeout**, and **not analyzed**.
6. Choose how to tune budgets, method summaries, invariants, tests, and scan priorities to handle Java warnings in IDEs, builds, and CI.

## 1. Three Limits to Keep Separate

Imagine an analyzer exploring the state graph of a Java application. Each state may contain a program location, abstract variable values, sets of pointed-to objects, branch conditions, and events that have occurred.

Three distinct questions:

| Limit Axis | Question | Java Example | Risk If Limited |
| --- | --- | --- | --- |
| **Scope** | Which **parts of the code or types of behavior** is the tool allowed to inspect? | Only one module; excludes dependency JARs; does not model native methods | Data paths passing outside the scope are not analyzed accurately |
| **Depth** | How **many steps far** does the tool follow a path before stopping, summarizing, or approximating? | Expands only 2 call layers; unrolls at most 3 loop iterations; call-string length 1 | Bugs lying past the cap may remain unseen |
| **State/path budget** | How **many distinct states** does the tool retain and explore? | At most N symbolic states, queued paths in worklist, or solver queries | May merge branches too coarsely or stop exploring some paths |

These axes are related yet **not synonymous**. A whole-project analysis may still follow calls only two levels deep. An analysis with deep call depth may still abort upon state explosion. Conversely, a tool inspecting a single package can analyze methods inside that package very deeply.

Beyond these three main axes, there are **runtime**, **memory**, **solver budgets**, call-graph/points-to precision, and context, path, object, and field sensitivity. Together, these limits determine the actual coverage of a scan.

### 1.1. A Common Example

Suppose there is a call chain:

```text
REST endpoint
    -> OrderService.submit(...)
        -> PricingPolicy.validate(...)
            -> CostCalculator.compute(...)
                -> risky division or multiplication
```

If an analyzer inspects `OrderService` solely as an isolated method, knowing nothing about `PricingPolicy` or `CostCalculator`, it cannot fully reason about the arithmetic at the end of the chain. The tool **may** use callee summaries, whose precision depends on those summaries. One should not conclude “the tool will miss it” or “definitely catches it” solely from call-chain length.

## 2. Scope Limits: Which Program Is Being Modeled?

**Scope** is not just the source folder selected when clicking Run on an analyzer. In a Java application, effective scope can include:

- **Modules/packages/source sets:** production code, test code, generated sources, plugins, tasks, or excluded directories.
- **Classpath and dependencies:** `.class` files, JARs, external libraries, and dependency versions readable by the analyzer.
- **Entry points:** execution starting from `main`, endpoints, tasks, listeners, tests, or all methods selected as analysis roots.
- **Interprocedural:** call targets in the call graph, including virtual calls, interfaces, overloads, and implementations loadable at runtime.
- **Runtime environment:** reflection, dynamic proxies, native/JNI, framework callbacks, network I/O, databases, or system data.
- **Checked properties:** nullness, overflow, resource leaks, races, taint source-to-sink; an analyzer may not implement every rule category.

For example, a web application reads an HTTP parameter and passes it through three helper layers before concatenating SQL. If scanning only an internal library without modeling the controller as a taint source, the tool may **fail to mark initial data as untrusted**. If lacking a sink model in the query library, it may also fail to recognize the output hazard.

### 2.1. How Are Out-of-Scope Paths Handled?

When a method body is missing or a call target cannot be determined, the tool has several options:

1. **Use known summaries/contracts**, e.g., non-null result or the method may write a field.
2. **Conservative approximation**, e.g., return value may be any valid `int`, or certain heap locations may be mutated.
3. **Ignore effects / stronger assumptions**, to cut cost at the risk of unsoundness if assumptions fail.
4. **Mark unknown/incomplete** due to lacking facts needed to conclude.

Read the documentation and settings of **the specific rule**: there is no single universal policy across all analyzers. Some rules only analyze intraprocedurally, so lacking deep call graphs is a design boundary rather than a tool bug.

### 2.2. Source Scope vs. Bytecode Scope Differ

Java source/AST analysis can run during compilation, when certain symbols or other modules are not yet provided. Bytecode analysis can read compiled classes while lacking corresponding source code, annotations, debug metadata, or matching-version dependency artifacts.

When comparing IDE and CI results, verify **the same commit, JDK/toolchain, classpath, build profile, JAR versions, exclusion lists, and analyzer version**. Mismatches between source and bytecode or dependencies can make the call paths analyzed by the tool differ from actual execution paths.

## 3. Depth Limits: Bugs Lying Behind Multiple Calls

Consider a Java method chain:

```java
public final class DepthBudgetDemo {
    static int api(int divisor) {
        return layerOne(divisor);
    }

    static int layerOne(int divisor) {
        return layerTwo(divisor);
    }

    static int layerTwo(int divisor) {
        return layerThree(divisor);
    }

    static int layerThree(int divisor) {
        return 64 / divisor;
    }
}
```

Call:

```java
DepthBudgetDemo.api(0); // ArithmeticException: / by zero
```

This is a real bug: Java integer division throws `ArithmeticException` if the denominator is 0. The call path from `api` to the division crosses **three call edges**:

```mermaid
flowchart TD
    A["api(0), depth 0"] --> B["layerOne(0), depth 1"]
    B --> C["layerTwo(0), depth 2"]
    C --> D["layerThree(0), depth 3"]
    D --> E["64 / 0 → ArithmeticException"]
```

Suppose a **specific explorer** starts at `api`, expands at most two call edges, does not analyze remaining callees independently, and has no summary for the division in `layerThree`. It may **fail to reach the buggy statement**.

One must not state universally that “setting depth to 2 will definitely miss this bug,” because:

- An analyzer may scan **every method** in the module as independent roots and spot the division right inside `layerThree`.
- A tool may build **interprocedural summaries** containing exception-throwing conditions without deeply inlining inside `api`.
- How *call depth* is counted varies across tools: some count call edges, some count open frames, and some use call-string/context depth.

The example simply proves that **a real path can lie outside the exploration limit from an entry point if no compensating mechanism exists**.

### 3.1. Call Depth, Context Depth, and Recursion Depth Are Not the Same

| Limit | Core Question | Illustration |
| --- | --- | --- |
| **Call depth** | At most how many calls deep from the starting point? | `api → layerOne → layerTwo → layerThree` |
| **Context depth / call-string length** | How many prior call locations are retained to separate callee states? | Same `validate` called from two callers with different conditions |
| **Recursion/unroll depth** | How many times is the same recursive method expanded? | `walk(n) → walk(n-1) → ...` |
| **Path length / exploration depth** | At most how many statements/branches along a single path? | Many consecutive conditionals without calling any method |

**Context-sensitive** analysis can separate two call sites sharing a callee; **context-insensitive** analysis may merge states from call sites. Raising *context depth* does not mean expanding more callees by *call depth*: these are two distinct tuning knobs.

### 3.2. When Callee Bodies Are Absent, Summaries Can Compensate for Depth

An appropriate summary for `layerThree` might state:

```text
Input: divisor = D
Normal return: D != 0; result = JavaIntDivision(64, D)
Exceptional exit: D == 0; ArithmeticException
```

If this summary is applied properly when analyzing outer layers, the tool can detect the buggy path without expanding the entire call chain at each call site. Yet if the summary only says “returns int” or “throws no exceptions,” conclusions can be imprecise or wrong.

## 4. Loop Unrolling Limits: A Bug Appears Only on the Fourth Iteration

Consider:

```java
public final class LoopBudgetDemo {
    static int divideAtFourthElement(int[] values) {
        if (values == null) {
            throw new IllegalArgumentException("values");
        }
        for (int i = 0; i < values.length; i++) {
            if (i == 3) {
                return 100 / values[i];
            }
        }
        return 0;
    }
}
```

Call:

```java
LoopBudgetDemo.divideAtFourthElement(
        new int[] {9, 8, 7, 0}); // ArithmeticException: / by zero
```

Loop-body entries:

| Body Entry | Index `i` | `i == 3` | Behavior |
| ---: | ---: | --- | --- |
| 1 | 0 | False | Continues loop |
| 2 | 1 | False | Continues loop |
| 3 | 2 | False | Continues loop |
| 4 | 3 | True | Executes `100 / values[3]`, denominator 0 |

An analyzer that **unrolls only three loop-body iterations** and halts further exploration, without invariants or conservative approximations for remaining iterations, may miss this buggy path.

However, **fixed-point-based** analyzers do not necessarily need to unroll every iteration to see the possibility `i == 3`. They can join states, infer value intervals, and prove or warn soundly. Thus “loop bound = 3” matters only if the tool **actually relies on bounded unrolling** as described.

### 4.1. Difference Between *Unrolling* and *Invariant*

- **Loop unrolling**: replaces iterations with multiple copies of the body, preserving path detail though state count can grow quickly.
- **Loop invariant**: describes a property holding at the start of every iteration, e.g., `0 <= i <= values.length` when proven in context.
- **Join and widening**: summarizes states across iterations in an abstract domain, aiding convergence at the potential cost of precision.

A tool choosing a low unroll limit is not automatically unsound: it may **cover unexpanded iterations** with a generalized state. The difference lies in whether the tool *conservatively over-approximates the unanalyzed tail*, *marks inconclusive*, or *silently drops it*.

## 5. How Does State Count Explode?

A state in symbolic execution can typically be described by a tuple:

```text
(program location, symbolic store, path condition, heap/call context, ...)
```

Each condition can split one state into two. With `n` **independent** boolean conditions, each path feasible and the analyzer **not merging**, distinct execution paths can reach:

```text
2^n

n = 4  -> 16 paths
n = 10 -> 1,024 paths
n = 20 -> 1,048,576 paths
```

Consider:

```java
static int countEnabled(
        boolean a, boolean b, boolean c, boolean d) {
    int count = 0;
    if (a) count++;
    if (b) count++;
    if (c) count++;
    if (d) count++;
    return count;
}
```

There are 16 input combinations, yet the return value lies only in `{0,1,2,3,4}`. If the goal is solely proving `0 <= count <= 4`, keeping 16 separate states is unnecessary; an interval domain suffices to cover it.

If the goal instead is verifying an invariant **pairing specific values with specific flags**, merging all states into `count ∈ [0,4]` can lose the required correlation.

### 5.1. Counting “State Count” Has No Single Universal Meaning

A tool may report:

- **Active states:** states currently on the frontier/worklist.
- **Explored states:** states traversed so far, including terminated ones.
- **Path count:** complete paths or paths explored at any point.
- **Solver queries:** constraint solver queries executed.
- **Abstract states:** program points/contexts with stored abstract states, potentially summarizing vast numbers of runtime paths.

Do not treat these numbers as equivalent. For instance, one abstract state at a loop head can cover **arbitrarily many iterations**, whereas per-path symbolic execution can generate many states.

### 5.2. Techniques for Controlling State Count

| Technique | How It Cuts Cost | What May Be Lost |
| --- | --- | --- |
| **Solver pruning** | Drops paths with UNSAT path conditions | Loses no real paths if model and solver are sound |
| **State merging / join** | Merges states at the same CFG location | Correlations across variables, branches, and call targets |
| **Widening** | Broadens domains at loops for fast convergence | Tight bounds and correlations |
| **Method summaries / memoization** | Reuses callee results | Context details if summary is coarse |
| **Path prioritization** | Explores paths near sinks or lacking coverage first | Lower-priority paths may remain unexamined on budget exhaustion |
| **Bounded exploration** | Stops after N calls/iterations/states | Paths past the limit remain unexamined |
| **Lowering context/object sensitivity** | Merges call sites, receivers, or heap locations | Distinguishing aliases, side effects, and caller conditions |
| **Incremental analysis/caching** | Skips re-analyzing unchanged code | Must invalidate cache properly when dependencies change |

**Not every cost-cutting technique sacrifices soundness.** Pruning a path **proven UNSAT** is valid. Sound join/widening can cover all cases. Conversely, simply halting early and treating remaining paths as safe sacrifices coverage guarantees.

## 6. Three “Sensitivity” Dimensions That Change State Count

In static analysis literature, **sensitivity** is not wholly synonymous with “high budget.” It indicates what information the analysis **distinguishes**:

| Sensitivity | When Present | When Absent |
| --- | --- | --- |
| **Flow sensitivity** | Distinguishes state before and after assignments | May merge assignments across the entire method |
| **Path sensitivity** | Preserves per-branch conditions or equivalent constraint sets | May cross-combine values from different branches |
| **Context sensitivity** | Distinguishes callees by some caller information | Callee states from multiple call sites are merged |
| **Object sensitivity** | Distinguishes contexts by receiver/object | Instances may mix |
| **Field sensitivity** | Tracks fields separately | Loses distinction across different fields |
| **Index sensitivity** | Distinguishes certain array elements | Must use an array summary for multiple indices |

Increasing these sensitivity dimensions typically raises state counts or cost, yet **does not strictly guarantee** that every warning decreases. A sharper analysis may uncover previously hidden buggy paths, or explain why an earlier warning was spurious.

### 6.1. Example of Losing Correlation When Merging Paths

```java
static int safeDivision(boolean chooseFirst) {
    int numerator;
    int denominator;
    if (chooseFirst) {
        numerator = 100;
        denominator = 1;
    } else {
        numerator = 200;
        denominator = 2;
    }
    return numerator / denominator;
}
```

On each branch, the denominator is non-zero; independent interval analysis also sees `denominator ∈ [1,2]` and proves safety. **Not every state merge causes false warnings.**

Yet if modified to:

```java
static int correlatedDivision(boolean first) {
    int x, y;
    if (first) {
        x = 1;
        y = 2;
    } else {
        x = 2;
        y = 3;
    }
    return 100 / (y - x); // Denominator is always 1.
}
```

After merging independent intervals:

```text
x ∈ [1,2]
y ∈ [2,3]
y - x ∈ [0,2]
```

The model admits denominator 0, even though the real program produces only `(1,2)` and `(2,3)`. That is a **false positive due to lost correlation** if a division-by-zero rule triggers on `[0,2]`. Raising the analysis budget **may** allow keeping two paths or using a relational domain, yet merely increasing timeout does not automatically restore correlation.

## 7. Key Point: Soundness, Completeness, and Unknown Results

Suppose `R` is the set of all concrete states genuinely reachable by the program **within the chosen semantics and scope**. A **sound over-approximating** analysis computes abstract state `A` such that:

```text
R ⊆ γ(A)
```

where `γ(A)` is the set of concrete states represented by `A`. It may contain **spurious states** yet must not drop real states within its committed scope.

This implies:

- If the analyzer **proves no error state exists** even inside `γ(A)`, we have a proof of safety for the property, scope, and assumptions guaranteed by the model.
- If the analyzer finds only a **potentially buggy state** in `γ(A)`, we must check whether it is feasible; if it is merely a spurious state, it may be a *false positive*.
- If an analyzer **drops paths beyond a bound without over-approximating or reporting incompleteness**, it must not claim the program is safe outside the examined scope.

A **bounded model checker** or concolic/symbolic explorer can find bugs by exploring finitely many paths. Finding a real counterexample is useful evidence. Yet **finding no bugs within bound K** usually speaks only about what was explored, unless there is a proof that bound K covers all relevant behavior or the tool uses another general proof mechanism.

### 7.1. Five Reporting Statuses to Distinguish

| Conceptual Result | What Can Be Asserted | What Must Not Be Inferred |
| --- | --- | --- |
| **Bug / counterexample found** | A buggy path was found in the model; inspect counterexample and model assumptions | The bug has definitely occurred in production |
| **Safe / proved** | Property is proved within the analyzed scope and model if algorithm is sound | The whole system is immune to all bugs |
| **Unknown / inconclusive** | Insufficient evidence to conclude true or false | No bugs exist |
| **Timeout / resource limit** | Analysis did not finish due to budget | Code is safe or warnings are baseless |
| **Not analyzed / excluded** | Code lies outside scan scope | That code was inspected |

Some tools emit only a list of warnings without surfacing these statuses directly. Thus, inspect **coverage, configuration, skip notices, exit codes, and rule limits**, rather than turning a “0 issues” screen into a certificate of safety.

### 7.2. “Relaxing Limits” Can Both Increase and Decrease Warnings

Both scenarios are plausible:

1. **Finding more bugs:** expanding one more call layer or loop iteration reaches a previously missed sink.
2. **Eliminating false warnings:** retaining more path constraints or analyzing deeply enough proves a dangerous value cannot reach a sink.

On the other hand, larger budgets can cause jobs to hit memory limits, time out, or abort before finishing. There is no algorithm-independent rule that “raising every number always yields better results.”

## 8. Solver Limits and Java Semantics

In symbolic execution, symbolic states typically hold a **path condition** and value expressions. A SAT/SMT solver may be queried:

```text
PC ∧ (denominator == 0)
```

Outcomes can be:

- **SAT:** a solution exists in the model; try converting it into an input to reproduce.
- **UNSAT:** no solution exists in the model; the path can be pruned.
- **UNKNOWN/timeout:** solver did not conclude within budget; **must not be treated as UNSAT**.

Example:

```java
static boolean overflowCondition(int x) {
    return x + 1 < x;
}
```

For Java `int`, input `Integer.MAX_VALUE` makes the expression true via 32-bit wraparound. If a tool uses unbounded mathematical integers and deduces `x+1<x` is infeasible, that modeling bug **is not solved by giving the solver more time**. Accurate bit-vector, casting, division, and corresponding Java rules are required.

Similarly, solver time can be dominated by arrays, strings, regexes, heap, aliases, or unmodeled functions. Raising timeouts does not automatically make library models accurate.

## 9. Where Limits Commonly Lose Effectiveness in Java

### 9.1. Virtual Dispatch and Dependency Injection

```java
interface Policy {
    int divisor(int input);
}

final class StrictPolicy implements Policy {
    public int divisor(int input) {
        return input == 0 ? 1 : input;
    }
}

final class PermissivePolicy implements Policy {
    public int divisor(int input) {
        return input;
    }
}

final class PolicyClient {
    static int compute(Policy policy, int input) {
        return 100 / policy.divisor(input);
    }
}
```

If the receiver can be `PermissivePolicy` and `input=0`, division by zero occurs. If the analyzer puts only `StrictPolicy` in the call graph without modeling the other implementation, **raising call depth is not enough** to find a bug in a missing call target.

Conversely, if the receiver in a specific context is **definitely** only `StrictPolicy` yet a coarse call graph includes `PermissivePolicy`, the tool may report a false positive. This is a **call-target precision** issue, not just state count.

### 9.2. Heap, Aliases, and Field Updates

If a reference may point to multiple objects, the analyzer may need a **weak update** on field writes, keeping both old and new possible values. For a strong update, the tool must know the write target precisely enough; an **abstract** points-to singleton can still represent many concrete objects at the same allocation site.

Thus, raising state counts while still using an overly coarse heap abstraction may fail to eliminate alias-induced warnings, and increasing object sensitivity can sometimes matter more than raising call depth.

### 9.3. Reflection, Native Code, and Concurrency

- **Reflection/dynamic proxies/class loading:** call graph may miss real targets.
- **JNI/native methods:** Java body is absent, requiring summaries or extra models.
- **Threads and async callbacks:** bugs depend on schedule interleavings, not just a single sequential path.
- **External environment:** network, files, and databases have state not fully modeled.

In these cases, the first question is “**does the tool model that behavior at all?**” before asking “**how much should we raise the budget?**”.

## 10. Analysis Budget Tuning Table

The table below describes **conceptual parameters**, not actual flag names or config syntax of any specific tool.

| Conceptual Tuning Knob | When Increased/Enabled | Cost / Risk | When to Use |
| --- | --- | --- | --- |
| **Scope: modules/dependencies** | More code and callees visible | Resource usage; extra out-of-goal warnings | Bug paths cross modules or libraries |
| **Call depth** | Chance to reach sinks in longer call chains | Higher interprocedural analysis cost | Warnings/bugs sit behind multiple helpers |
| **Context depth** | Reduces mixing caller contexts | State growth across call sites | One helper used in both safe and dangerous contexts |
| **Loop unroll bound** | Examines more concrete iterations | Path and constraint formula growth | Bug appears at a late iteration k |
| **State/path budget** | Can explore more branches | Higher memory, time, solver queries | Analysis reports frontier/budget exhaustion |
| **Solver timeout** | More time for hard queries | Slower jobs; still not guaranteed to solve | Many UNKNOWN states from timeouts |
| **Path sensitivity** | Better retention of branch conditions | Risk of path explosion | Warnings from wrongly merged branches |
| **Object/field sensitivity** | Sharper heap/alias distinction | High memory/points-to cost | Bugs or warnings involving shared fields |
| **Summary/model quality** | Preserves more callee effects and I/O relations | Requires building/maintaining models | Out-of-scope libraries, heavily called helpers |

**The goal is not maximizing every parameter**, but choosing settings sufficient to answer key analysis questions within suitable resource limits.

### 10.1. An Illustrative Budget Report

A **hypothetical** example, not log output from any specific product:

```text
Target: DepthBudgetDemo.api(int)
Scope: source module under analysis
Entry point: api
Call-depth budget: 2 call edges
Explored states: 42
Unexpanded callee: layerThree(int)
Termination: INCOMPLETE_CALL_DEPTH
Conclusions: no proof for calls beyond depth limit
```

Seeing `INCOMPLETE_CALL_DEPTH`, we must not conclude `api` is safe. Next steps are checking whether the callee was scanned independently, has an appropriate summary, or needs deeper expansion. The number 42 merely illustrates the kind of metric, **not an actual measurement from the example**.

## 11. Workflow for Handling a Warning or “No Errors Found” Report

When receiving static analyzer output, separate **coverage** from **rule conclusions**:

1. **Identify rule and property.** Null dereference, division by zero, overflow, resource leak, data race, or taint source-to-sink? Do not apply one conclusion across all bug classes.
2. **Determine scan scope.** Modules, source sets, classpath, exclusions, entry points, dependency JARs, and methods treated as external.
3. **Check depth limits.** Call depth, context depth, recursion bound, loop bound, path length. Was any path cut at a boundary?
4. **Check state and solver budgets.** Did it stop due to `max states`, timeout, out-of-memory, `UNKNOWN` queries, or sensitivity fallback?
5. **Verify Java semantics and models.** Are overflow, exceptions, null/heap, dynamic dispatch, libraries, and concurrency modeled appropriately?
6. **Inspect counterexample when warned.** Is there a concrete input and feasible condition chain to the sink? If so, verify via test on the matching build.
7. **Check reasons for zero warnings.** Was safety proved, code skipped, or sinks never reached? Without coverage evidence, record “inconclusive,” not “no bugs.”
8. **Increase budget selectively.** E.g., expand call depth only for relevant methods, or improve summaries for heavily called helpers.
9. **Compare results across two configurations.** Record completion status, processed methods/paths, new warnings, vanished warnings, and CI stability.
10. **Preserve review evidence.** Record rule ID, path trace, JDK/analyzer version, classpath, commit, budget settings, limit reasons, and triage decision.

### 11.1. When a Warning Vanishes After Changing Settings

A warning can disappear because:

- The analyzer gained extra facts and proved the warning path **infeasible**.
- New settings changed scope/exclusions so the method is **no longer analyzed**.
- The job timed out/truncated and the UI displays only completed findings.
- Library models/call graph changed, causing the rule not to follow the same data path.
- Prioritization skipped the warning path in this run.

Therefore, compare both **analysis status** and warning counts, never warning counts alone.

### 11.2. Evaluating False Positives

In `correlatedDivision`: if the analyzer warns of division by zero from interval `y-x ∈ [0,2]`, we can prove each branch always has denominator 1. This is a **false positive if the warning genuinely rested solely on the impossible 0 case** in that program version.

When insufficient depth prevents seeing a guard inside a callee, a nullness warning can also stem from missing information. However, do not label it a false positive merely because “the helper probably checked it”; inspect the helper body/contract, throw paths, side effects, and aliases.

### 11.3. Evaluating False Negatives

In `LoopBudgetDemo.divideAtFourthElement`, input `{9,8,7,0}` triggers a real error. If a tool fails to warn because it inspected only three iterations and silently dropped the fourth, that is a **missed bug path** due to bounds. If the tool reports `INCOMPLETE` or keeps an unknown state for remaining iterations, it **does not claim safety**; read the result accurately instead of labeling every bounding mechanism a false negative.

## 12. Applying in IDE, Build, and CI

Environments typically have different timing goals:

| Environment | Common Purpose | Configuration Orientation | What to Monitor |
| --- | --- | --- | --- |
| **IDE** | Near real-time feedback while coding | Small scope, caches, incremental analysis, summaries where fit | Which rules run fast/locally; what was not scanned |
| **Build/pull request** | Catch bugs before merging | Changed scope + required dependencies, controlled budgets | New warnings, scan completion status, build duration |
| **Periodic/deep CI** | Broader interprocedural or security assessment | Larger scope, targeted context/solver budgets; longer runs when needed | Skipped code, timeouts, path/call target counts, coverage reports |

These are **design orientations**, not a guarantee that every Java tool exposes identical settings. For instance, SpotBugs analyzes bytecode whereas Error Prone runs during source compilation; interprocedural support, depth limits, and supported rules differ. Consult documentation for the **exact tool and version** rather than assuming universal flags across the ecosystem.

### 12.1. Practical Rollout Process

**Step 1 — Pin down reproduction context.** Record JDK, toolchain, commit, artifacts, and matching dependency versions. A warning seen only in CI may simply come from a classpath differing from the IDE.

**Step 2 — Tiered scanning.** Maintain a fast check tier supporting developers; run deep scans periodically or on high-risk components if supported. Never use fast checks as an excuse to overlook critical security bugs.

**Step 3 — Define job success criteria.** Jobs must clearly surface when analysis was incomplete, hit resource caps, or excluded code. A pipeline relying solely on “0 warnings” easily misses incomplete scans.

**Step 4 — Measure cost and quality.** Track wall time, peak memory, scanned classes/methods, status/bounds, new findings, and verified true/false positive rates. Do not count warnings alone.

**Step 5 — Improve models before raising budgets indefinitely.** Write reliable summaries for helpers, add API contracts, clarify guards and sources/sinks, and narrow aliases when justified. A sound model often outperforms a tenfold time increase.

**Step 6 — Re-verify after changes.** Raising budgets can alter reported paths; when updating dependencies, annotations, or summaries, re-run affected rules and store results per revision.

## 13. Verification with Java and JUnit 5

The cases below illustrate **runtime behavior** of the two limit examples; they do not prove any analyzer ran under the hypothetical budgets:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class AnalysisBudgetExamplesTest {
    @Test
    void deepCalleeContainsRealDivisionByZero() {
        assertThrows(ArithmeticException.class,
                () -> DepthBudgetDemo.api(0));
        assertEquals(16, DepthBudgetDemo.api(4));
    }

    @Test
    void fourthIterationContainsRealDivisionByZero() {
        assertThrows(ArithmeticException.class,
                () -> LoopBudgetDemo.divideAtFourthElement(
                        new int[] {9, 8, 7, 0}));
    }

    @Test
    void shortArrayNeverReachesFourthIteration() {
        assertEquals(0, LoopBudgetDemo.divideAtFourthElement(
                new int[] {9, 8, 7}));
    }

    @Test
    void lateLoopBranchCanFinishNormally() {
        assertEquals(20, LoopBudgetDemo.divideAtFourthElement(
                new int[] {9, 8, 7, 5}));
    }
}
```

Within the scope of the illustrative methods, these tests confirm `api(0)` and a zero fourth element **have real error paths**. To evaluate a static analyzer, run the tool itself under varying limits and read its **completion status**; analyzer coverage cannot be inferred from JUnit tests.

### Trial Exercise on a Limit-Supporting Analyzer

1. Analyze `DepthBudgetDemo.api` with call depth smaller than the call chain and record whether the tool still finds `layerThree` through another mechanism.
2. Increase depth and record warnings, processed methods/summaries, and completion status.
3. Try analyzing `LoopBudgetDemo` with a small loop unroll bound; compare with a fixed-point tool if available.
4. If a rule emits a false positive on `correlatedDivision`, compare path-sensitivity/relational-reasoning settings supported by the tool.
5. Draw conclusions from **evidence of each run**, not from assuming every tool defines parameters identically.

## 14. Self-Check

**Question 1.** A scan covers only module `service` without scanning dependencies and has no summaries for out-of-module methods. What limit is this primarily?

**Answer:** **Scope limit**. Bugs traversing dependency callees may not be analyzed thoroughly.

**Question 2.** In `DepthBudgetDemo`, how many call edges lie from `api` to `layerThree`?

**Answer:** **Three**: `api → layerOne`, `layerOne → layerTwo`, `layerTwo → layerThree`. An explorer expanding only two edges from `api` may miss the division without summaries or independent callee scanning.

**Question 3.** On which loop-body entry is the division in `LoopBudgetDemo.divideAtFourthElement` executed?

**Answer:** The **fourth** entry, when `i=3`. The first three entries have `i=0,1,2` and skip the division.

**Question 4.** Ten independent boolean branches have at most how many path combinations if every branch is feasible and unmerged?

**Answer:** `2^10 = 1,024` paths. Active pending states at one instant may differ from completed path count.

**Question 5.** If an analyzer uses sound over-approximation and reports “possible division by zero,” is the bug guaranteed to occur in reality?

**Answer:** No. The model may contain spurious states; a feasible path and concrete counterexample must be checked. Soundness of an over-approximation does not mean every warning is a true positive.

**Question 6.** If a scan times out without printing warnings, can the code be concluded safe?

**Answer:** No. The result must be treated as **incomplete/inconclusive** unless there is an independent valid safety proof within the model and scope.

**Question 7.** Will raising the solver timeout fix a tool using mathematical integers instead of 32-bit `int`?

**Answer:** No. That is a **semantic model bug/precision loss**, requiring proper Java overflow representation; extra solve time does not fix wrong assumptions.

**Question 8.** Why can an analyzer that does not unroll each loop iteration still detect a bug on the fourth iteration?

**Answer:** Using fixed points, joins, widening, and suitable data-flow models, the tool can cover many iterations simultaneously. Unrolling is not the only way to analyze loops.

**Question 9.** A warning disappears when reducing scan scope. Does that prove it was a false positive?

**Answer:** No. It may have disappeared because the method or path to the sink is **no longer analyzed**, not because the path was proved infeasible.

**Question 10.** When trying to reduce false positives from merging two call sites of the same helper, which parameters should be checked besides call depth?

**Answer:** **Context sensitivity** and method summary precision, along with preserving path conditions; call depth only determines how deep along a call chain the analysis goes.

## Key Takeaways

- **Scope**, **depth**, and **state budget** answer three different questions: what code is inspected, how far paths are followed, and how many possibilities are tracked.
- **Fewer warnings is not necessarily safer**: it can stem from narrowed scope, timeouts, missing call targets, or genuinely proven facts.
- **Sound over-approximation** can produce false positives; **dropping paths beyond a bound without reporting incompleteness** can miss real bugs.
- **Increasing budgets is a conditional option**, not a substitute for accurate Java, heap, call-graph, or library models.
- When integrating Java analysis into **IDE, build, and CI**, store **scan scope, limits, completion status, artifacts, and path evidence** alongside the warning list; assert only what the results genuinely prove.
