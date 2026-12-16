# Drawing a CFG for a Java Method and Mapping It Back to Source Code

## Learning Objectives

In Java static analysis, **reading a program as a sequential list of lines** is usually not enough: some statements run only when a condition holds, some are skipped by `continue` or `break`, loops jump back to conditions, and some paths terminate via exceptions. A **control-flow graph** (*CFG*) represents those possible control transfers.

Within the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, the CFG is a foundation for data-flow analysis, abstract interpretation, evaluating bug/security warnings, and mapping Java source or bytecode analysis results back to lines to fix in IDEs, builds, and CI.

After this lesson, you will be able to:

1. Explain nodes, edges, *basic blocks*, entry, normal exit, exceptional exit, and loop back edges in a CFG.
2. **Draw a CFG for a Java method** containing branches, `for`, `continue`, `break`, `throw`, and `return`.
3. Point out which Java line each CFG node corresponds to, even when one source line contains multiple control activities.
4. Trace a CFG with concrete inputs and distinguish a graph path from a truly feasible path.
5. Recognize how `&&`/`||`, exceptions, `try`/`catch`/`finally`, and differences between source-level and bytecode-level CFGs are handled.
6. Use a CFG to investigate static analysis warnings and evaluate test evidence.

## 1. What Does a CFG Represent?

A CFG is a **directed graph** `G = (V, E)`:

- `V` is the set of **nodes**: depending on the representation, a node can be a statement, a bytecode instruction, or a *basic block* of multiple consecutive instructions.
- `E` is the set of **directed edges**: `A → B` means that after executing the code corresponding to `A`, control **can** transfer to `B`.
- **Entry** is the starting point of the method body. **Normal exit** represents normal completion (via `return` or reaching the end of a `void` method); **exceptional exit** represents an exception escaping the method.
- **Conditional edges** are typically labeled `true`/`false`; a **back edge** points back to the repetition point when a loop returns to check its condition.

A **basic block** has exactly one entry at the beginning and one exit at the end with respect to modeled control edges: upon entering the block, internal instructions execute sequentially without branches jumping into the middle or exiting before the last instruction. The last instruction may be a branch, a call capable of exiting abnormally, `return`, or `throw`, depending on CFG granularity.

| Concept | In the CFG | Question the Reader Answers |
| --- | --- | --- |
| `if` branch | A decision point with `true`/`false` edges | Which path is chosen when the condition changes? |
| `for`/`while` loop | Loop condition, body, and back edge | Which statements can execute multiple times? |
| `continue` | Edge to the next check; for `for`, usually via the **update step** | Where is the rest of the current iteration skipped? |
| `break` | Edge leaving the loop or corresponding labeled `switch` | Which statement runs after exiting that construct? |
| `return` | Edge to normal exit | Which path finishes the method successfully? |
| `throw` uncaught in the method | Edge to exceptional exit | Which path terminates abnormally? |
| `catch`/`finally` | Exception-handling edges and cleanup execution paths | What still runs when the `try` body throws or leaves the block? |

**A CFG describes possible control transfers**, and does not directly report variable values. Determining whether an edge is truly feasible for a specific input requires combining branch conditions, program state, and **data-flow analysis**. A conservative approximate CFG can contain edges that cannot be traversed in practice.

## 2. Running Java Method Used Throughout the Lesson

Consider a method summing array elements until encountering a value exceeding `limit`. Negative values are skipped. If the array is `null`, the method throws an exception.

Labels `L01`–`L19` are **line numbers for mapping to diagrams**, written as comments so the example stays valid Java. If you save the code verbatim into a file without prepending lines, the labels match the line positions in the file.

```java
public final class CartAnalyzer {                         // L01
    static int sumUntilLimit(int[] values, int limit) {   // L02
        if (values == null) {                             // L03
            throw new IllegalArgumentException("values");// L04
        }                                                 // L05
        int sum = 0;                                      // L06
        for (int i = 0; i < values.length; i++) {         // L07
            int value = values[i];                        // L08
            if (value < 0) {                              // L09
                continue;                                 // L10
            }                                             // L11
            if (value > limit) {                          // L12
                break;                                    // L13
            }                                             // L14
            sum += value;                                 // L15
        }                                                 // L16
        return sum;                                       // L17
    }                                                     // L18
}                                                         // L19
```

We want to answer three questions:

- **Which path leads to `throw`?** When `values == null` at `L03`.
- **When does `L15` execute?** Only after fetching an array element with `value >= 0` and `value <= limit`.
- **Where do `continue` and `break` go?** `continue` at `L10` goes to the `for` loop's `i++` step, then checks the loop condition; `break` at `L13` goes directly to `return sum` after the loop.

## 3. Splitting Statements into Nodes and Basic Blocks

### 3.1. Identifying Where Control Can Change Direction

Reading the source lines top to bottom, mark:

1. **Entry:** start of method `sumUntilLimit`.
2. **`L03`:** condition `values == null`, with true and false branches.
3. **`L04`:** `throw` terminates the current execution path with an exception.
4. **`L06` and initialization part of `L07`:** assign `sum = 0`, `i = 0`.
5. **Check part of `L07`:** `i < values.length` decides whether to enter the loop body or exit the loop.
6. **`L08`–`L09`:** fetch element and check for negative value.
7. **`L10`:** `continue` skips remaining body statements, transferring to the **update part of `L07`**.
8. **`L12`–`L13`:** threshold check; `break` exits the loop and transfers to `L17`.
9. **`L15`:** add to `sum`; then proceed to the `for` loop's `i` increment.
10. **`L17`:** return `sum` and complete normally.

Notice line `L07` carries **three distinct actions** of the `for` construct: initializing `i = 0`, checking `i < values.length`, and updating `i++`. They must be represented at **different control-flow positions** even though they sit on the same source line.

### 3.2. Source-Level CFG Node Table

We use the blocks below. This is **one valid block partitioning for explanation**, not a mandatory name/format of any Java tool.

| Node | Source Line | Action | Next Nodes |
| --- | --- | --- | --- |
| `Entry` | Before `L03` | Enter method | `B1` |
| `B1` | `L03` | `values == null`? | True → `B2`; false → `B3` |
| `B2` | `L04` | `throw IllegalArgumentException` | `ExitException` |
| `B3` | `L06`, init of `L07` | `sum = 0; i = 0` | `B4` |
| `B4` | Check of `L07` | `i < values.length`? | True → `B5`; false → `B10` |
| `B5` | `L08` | `value = values[i]` | `B6` |
| `B6` | `L09`–`L10` | `value < 0`? | True (`continue`) → `B9`; false → `B7` |
| `B7` | `L12`–`L13` | `value > limit`? | True (`break`) → `B10`; false → `B8` |
| `B8` | `L15` | `sum += value` | `B9` |
| `B9` | Update of `L07` | `i++` | `B4` |
| `B10` | `L17` | `return sum` | `ExitNormal` |
| `ExitNormal` | After `return` | Normal completion | None |
| `ExitException` | After `throw` | Abnormal completion | None |

In this graph, the **explicit** exception path at `L04` is shown separately. Other exception/resource failures from libraries or the environment might require extra edges depending on analysis scope; we omit them in this illustrative CFG for clarity.

## 4. Drawing the Complete CFG for the Method

```mermaid
flowchart TD
    E([Entry]) --> B1{"B1 · L03: values == null?"}
    B1 -- "True" --> B2["B2 · L04: throw IllegalArgumentException"]
    B2 --> EX([ExitException])
    B1 -- "False" --> B3["B3 · L06, L07: sum = 0; i = 0"]
    B3 --> B4{"B4 · L07: i < values.length?"}
    B4 -- "False: end of array" --> B10["B10 · L17: return sum"]
    B4 -- "True: element remains" --> B5["B5 · L08: value = values[i]"]
    B5 --> B6{"B6 · L09: value < 0?"}
    B6 -- "True: continue (L10)" --> B9["B9 · L07: i++"]
    B6 -- "False" --> B7{"B7 · L12: value > limit?"}
    B7 -- "True: break (L13)" --> B10
    B7 -- "False" --> B8["B8 · L15: sum += value"]
    B8 --> B9
    B9 -- "Repeat" --> B4
    B10 --> NX([ExitNormal])
```

Following the arrows in the graph:

1. If the array is `null`, follow `Entry → B1 → B2 → ExitException`. Loop blocks and `return` do not execute.
2. If the array is non-`null`, pass through `B3` to initialize. From `B4`, each iteration continues only if the index is still within array bounds.
3. If the element is negative, path `B6 → B9 → B4` is a **`continue`**, bypassing `B7` and `B8` for that iteration.
4. If the element exceeds `limit`, path `B7 → B10 → ExitNormal` is a **`break`**. It skips `B9` because the loop has terminated.
5. If the element is non-negative and within limit, path `B7 → B8 → B9 → B4` accumulates and returns to check the loop condition.
6. When the condition at `B4` is false, path `B4 → B10 → ExitNormal` returns the total.

**Very common drawing mistake:** drawing the `continue` edge straight to the start of the loop body (`B5`). For a `for` loop, `continue` typically jumps to the **update expression** (`i++`) before checking the condition for the next iteration. Omitting `B9` from this path mismodels the loop and can fabricate an infinite loop inconsistent with the code.

## 5. Checking the CFG with a Concrete Execution

Consider the call:

```java
int result = CartAnalyzer.sumUntilLimit(
        new int[] {2, -1, 3, 9, 1}, 5);
System.out.println(result); // 5
```

| Iteration | `i` on Body Entry | `value` | Conditions / Path | `sum` After Iteration |
| ---: | ---: | ---: | --- | ---: |
| 1 | 0 | 2 | `B6` false, `B7` false → `B8` adds 2 → `B9` | 2 |
| 2 | 1 | -1 | `B6` true → `continue` → `B9` | 2 |
| 3 | 2 | 3 | `B6` false, `B7` false → `B8` adds 3 → `B9` | 5 |
| 4 | 3 | 9 | `B6` false, `B7` true → `break` → `B10` | 5 |

The element at index 4 (`1`) **is not read**, because the loop already terminated via `break` on the previous iteration.

Checking additional inputs:

| Input | Notable Path | Result |
| --- | --- | --- |
| `null`, `5` | `B1 → B2` | Throws `IllegalArgumentException` |
| Empty array `[]`, `5` | `B3 → B4` false → `B10` | `0` |
| `[ -2, -3 ]`, `5` | Twice `B6 → B9`, then `B4` false | `0` |
| `[ 2, 3 ]`, `5` | Twice `B8`, then `B4` false | `5` |
| `[ 2, 9, 1 ]`, `5` | Once `B8`, then `B7` true → `B10` | `2` |

The paths in the table represent **behavior determined by reasoning on concrete inputs**. Running tests and recording results provides additional observed runtime evidence. The CFG also represents many other **possible** paths for different inputs.

## 6. Mapping Each Edge to Data Conditions

The CFG shows a path `B6 → B7`; data-flow analysis adds that this edge is traversed only when **`value >= 0`**. Similarly:

| Edge | Condition to Traverse | What Can Be Inferred at Target Node |
| --- | --- | --- |
| `B1 → B3` | `values != null` | `values.length` can be read barring out-of-model effects |
| `B4 → B5` | `i < values.length` | Combined with `i` initialized to 0 and incremented each iteration: `0 <= i < values.length` |
| `B6 → B7` | `value >= 0` | Current element is non-negative |
| `B7 → B8` | `value <= limit` | Combined with prior edge: `0 <= value <= limit` |
| `B7 → B10` | `value > limit` | Stops via `break`, does not add this element |
| `B4 → B10` | `i >= values.length` | Stops after traversing the whole array |

At `B5`, we can prove the array index is valid along normal paths, thanks to the loop condition and how `i` is updated. However, **one must not infer `sum` is always non-negative** merely because added values are non-negative: `sum` has Java type `int`, and addition can **overflow**. Example:

```java
int actual = CartAnalyzer.sumUntilLimit(
        new int[] {1_500_000_000, 1_500_000_000}, Integer.MAX_VALUE);
System.out.println(actual); // -1294967296: int overflowed
```

This is why **CFG and data-flow analysis must be combined with Java semantics**. The CFG only keeps paths; an analyzer using a proper `int` arithmetic domain, or checking earlier to exclude overflow, reasons accurately about `sum`.

### Dominators and Guard Conditions

Node `D` **dominates** node `N` if every path from Entry to `N` passes through `D`. In the CFG above, `B1` dominates `B4`: before starting the loop, every path passes through the `values == null` check. Since the `null` branch at `B1` ends with `throw`, **every normal path reaching `B4` has chosen the `values != null` branch**.

When reading a `Possible null dereference` warning at `values.length`, ask whether the analyzer knows this relationship. If it fails to see that the `null` branch cannot reach `B4`, it may report a false positive; if it ignores another actually existing error path, it may miss an issue.

## 7. Distinguishing CFG Paths from Feasible Paths

A **syntactic path** is an edge sequence existing in the CFG; a **feasible path** is an edge sequence that at least one valid input/state can produce during execution. Not every combination of branches is feasible.

Example:

```java
static boolean impossible(int x) {
    if (x > 10) {
        if (x < 0) {
            return true;
        }
    }
    return false;
}
```

A purely structural CFG can still contain a path where **both conditions are true**. Yet no single `int x` is both greater than 10 and less than 0; that path is **infeasible**. **Path-sensitive analysis** can prune it by propagating conditions from earlier nodes to later ones.

With loops, the number of syntactic paths can be huge or infinite if back edges are allowed arbitrarily many times. Static analysis usually uses a **fixed point**, state **joins**, and sometimes **widening** to reason over all iterations without enumerating every path. Approximation can produce infeasible warnings, which is one source of false positives.

## 8. When Java Has `&&`, `||`, `?:`, and `switch`

Do not always collapse a whole condition line into a single atomic node. Java evaluates `&&` and `||` with **short-circuiting**, left to right: there are branches where the second operand is not evaluated.

```java
static int lengthIfEnabled(String text, boolean enabled) {
    if (enabled && text != null) {
        return text.length();
    }
    return 0;
}
```

The CFG needs to show:

```mermaid
flowchart TD
    A([Entry]) --> B{"enabled?"}
    B -- "false" --> R0["return 0"]
    B -- "true" --> C{"text != null?"}
    C -- "false" --> R0
    C -- "true" --> R1["return text.length()"]
    R0 --> X([ExitNormal])
    R1 --> X
```

If `enabled` is `false`, `text != null` is not evaluated. Only if it is `true` and `text` is non-`null` is the path to `text.length()` feasible. Reading these branches helps the analyzer prove `length()` is safe from `null` risk in this example.

Similarly, `a || b` skips `b` when `a` is true; the conditional operator `condition ? x : y` evaluates only one of `x` or `y`. With `switch`, there can be multiple edges per `case` label, a `default` branch, terminations via `break`, and **fall-through** cases in classic statement-form `switch`. With `switch` expressions and `yield`, value production must be modeled instead of assuming every `case` falls into the next arm.

## 9. Exceptional Edges, `try`/`catch`/`finally`, and CFG Granularity

### 9.1. Normal Edges Alone Do Not Describe All Outcomes

A method call can return normally or throw an exception; an operation like integer division can also throw `ArithmeticException` when the denominator is 0. The analyzer must decide which **exceptional edges** to add from instructions that can raise exceptions. A normal-edge-only CFG is insufficient when rules check exception errors or resource closing.

```java
static int parseOrZero(String raw) {
    try {
        return Integer.parseInt(raw);
    } catch (NumberFormatException e) {
        return 0;
    }
}
```

In this example:

- If `parseInt` returns normally, the `try` path leads to `return` of the parsed result.
- If `parseInt` throws `NumberFormatException`, an exceptional edge enters `catch`, then returns `0`.
- If an exception or error **not caught by this `catch`** occurs, it exits the method along an abnormal path; a complete model depends on the exception set considered by the analyzer.

### 9.2. `finally` Is Part of Control Flow

```java
static int withCleanup(boolean fail) {
    try {
        if (fail) {
            throw new IllegalStateException("failed");
        }
        return 1;
    } finally {
        System.out.println("cleanup");
    }
}
```

Under normal execution, the `finally` block runs **both before returning 1 and before the exception escapes**. If `finally` itself completes abnormally, it can alter the method's exit outcome; this rule must be considered when building the CFG. Also account for `try-with-resources` operations lowered by the compiler into resource-closing and exception-handling logic.

**Guideline:** draw explicit control edges first, then add exceptional edges appropriate to the analysis scope. You do not need to include every possible JVM exception in an introductory diagram, yet you must note explicitly if they are omitted.

## 10. Comparing Source-Level CFG with Bytecode-Level CFG

At the source level, we have readable nodes like `if`, `for`, `continue`, and `break`. When compiling, the Java compiler turns them into instructions such as **conditional jumps, unconditional jumps, variable loads/stores, method calls, `ireturn`, and `athrow`**.

```mermaid
flowchart LR
    SRC["Java source: L03, L07, L09, L12..."] --> COMP["Java compiler"]
    COMP --> BC["Bytecode: offsets, if*, goto, iinc, ireturn, athrow..."]
    BC --> CFG["Bytecode CFG: basic blocks by jump targets"]
    BC --> META["LineNumberTable + SourceFile (if present)"]
    CFG --> MAP["Map warning location"]
    META --> MAP
    MAP --> SRC
```

You can use these commands in a Java project with the example code to inspect the actual representation:

```bash
javac -g:lines,source,vars CartAnalyzer.java
javap -c -l -p CartAnalyzer
```

With `javap -c`, inspect instruction offsets and jump targets; with `javap -l`, inspect the line-number table (and local variables if present). **Do not assume bytecode offsets are Java line numbers**:

- A single line like `L07` can generate instructions for three distinct CFG positions: initialization, condition, and update.
- `continue` and `break` can become `goto` instructions to different addresses.
- Compiler transformations can add blocks, rearrange branch layout, or merge operations.
- `LineNumberTable` maps `start_pc` values to line numbers, yet is not always a one-to-one mapping.
- `SourceFile` usually gives the source filename; matching the source path also depends on package, source root, artifact version, and build.

Thus, a bytecode-level CFG can look different from a source-level diagram while still equivalently describing the necessary control paths. When investigating a warning from a bytecode analyzer such as SpotBugs, match **the exact class file from the scanned build** against the source at the same revision, rather than merely looking at the file open in your IDE. Source-based tools like Error Prone have a different starting point and location-mapping mechanism.

## 11. Using a CFG to Explain Static Analyzer Warnings

Suppose a tool reports `Possible null dereference` at `values.length` on `L07`. A grounded reading is:

1. **Identify the sink:** the dereference site is reading `values.length` in `B4`.
2. **Find predecessors:** paths to `B4` start from `B1 → B3`, or loop back via `B9`.
3. **Check the guard branch:** from `B1`, if `values == null` execution goes to `B2 → ExitException`; only the `values != null` branch reaches `B3` and `B4`.
4. **Assess whether data changes:** in this example, `values` is a local parameter and is not reassigned; code in the loop does not set it to `null` either.
5. **Conclude under the model:** on normal paths to `B4`, `values` is non-`null`. A warning at this spot could be a **false positive** if the tool missed the branch relationship; yet a report lacking full context might also refer to another bug, so inspect the actual rule and path.

Another warning could appear at `L15`: **integer overflow**. The false edges of `B6` and `B7` guarantee the added element is non-negative and at most `limit`, yet do not prove adding it to `sum` cannot overflow. Here we need value-range analysis across multiple loop iterations, not just reachability to `B8`.

| Warning Scenario | CFG Portion to Inspect | Additional Info Needed |
| --- | --- | --- |
| Null dereference | Edges from guard to usage site | Does the non-`null` condition hold on all paths? |
| Divide by zero / overflow | Check branches and loops before the operation | Java integer domain, intermediate operations, input constraints |
| Resource leak | All paths exiting the method, including exceptions | Resource open/close points and `finally`/`try-with-resources` |
| Dead/unreachable code | Node reachability from Entry | Constants, contradictory conditions, compiler, and specific rule |
| Taint flow | Paths from data source to sink, including through calls | Interprocedural data flow, sanitizers, and branch conditions |

## 12. CFG and Testing: What Does Coverage Prove?

The graph aids test case design:

- **Node/statement coverage:** every required node or line ran at least once.
- **Branch/edge coverage:** every required branch or edge ran, such as both `B6 → B9` and `B6 → B7`.
- **Path coverage:** paths executed; with loops, the number of paths can be infinite over arbitrary iteration counts, so usually a representative path set is tested.

For `CartAnalyzer`, cases like `null`, `[]`, an all-negative array, an array with valid numbers, and an array with an element exceeding `limit` exercise key branches. However, **100% branch coverage does not prove zero bugs**: very large values can still cause `sum += value` to overflow; testing also proves only the executions observed and measured.

A helpful set of test cases:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CartAnalyzerTest {
    @Test
    void emptyArraySkipsLoop() {
        assertEquals(0, CartAnalyzer.sumUntilLimit(new int[] {}, 5));
    }

    @Test
    void continueAndBreakTakeCorrectEdges() {
        assertEquals(5, CartAnalyzer.sumUntilLimit(
                new int[] {2, -1, 3, 9, 1}, 5));
    }

    @Test
    void nullArrayTakesExceptionalExit() {
        assertThrows(IllegalArgumentException.class,
                () -> CartAnalyzer.sumUntilLimit(null, 5));
    }
}
```

Actual coverage tool results must be checked to see which edges ran; the test cases above only illustrate intent and do not assert a measured coverage percentage.

## 13. Workflow for Drawing and Checking a CFG in Practice

1. **Select the right method and code version.** Ensure source matches the class/commit checked by the analyzer, build, or CI.
2. **Bound entry/exit points.** List `return`s, `throw`s, and locations that can exit the method via exceptions.
3. **Mark branches and loops.** Watch for `if`, `switch`, `?:`, `&&`, `||`, loop types, `break`, `continue`, and exception-handling constructs.
4. **Partition basic blocks.** Split at jump targets, immediately after branching or terminating instructions, and where flows from multiple branches merge.
5. **Add labeled edges.** Each condition must have corresponding outcomes. For `for`, route the `continue` edge through the update step. For `break`, connect to the block after the target loop or `switch`.
6. **Map each block to source lines.** Note separate activities on the same line (like init/test/update in `for`). If viewing bytecode, inspect `LineNumberTable` and watch for compiler-generated code.
7. **Trace at least four path types.** True/false branches, zero-iteration loop, multi-iteration loop, and `break`/`continue`/`throw`/`return` paths.
8. **Overlay facts for warnings.** Propagate branch conditions, value ranges, and null/taint/resource states to the flagged point; verify feasibility and Java-specific rules.
9. **Compare with tests and tool reports.** Use tests, logs, or traces when reproducing; if a report appears in CI, retain rule ID, source line, bytecode/method, artifact version, and data path for review.

### Diagram Self-Review Checklist

| Question | Expectation for This Example |
| --- | --- |
| Does the `values == null` branch reach `return`? | **No**: that path ends with `throw`. |
| When the array is empty, does execution enter `B5`? | **No**: condition `B4` is false on the first check. |
| After `continue`, does `i++` execute? | **Yes**: `B6 → B9 → B4`. |
| After `break`, does `i++` execute? | **No**: `B7 → B10`. |
| Are elements after encountering `value > limit` read? | **No**: the loop has already terminated. |
| Can a single run pass through both `ExitNormal` and `ExitException`? | **No**: the two termination types are mutually exclusive in one call to this method. |
| If `sum` only adds non-negative numbers, must it remain non-negative? | **No**: `int` can overflow. |

## 14. Self-Check

**Question 1.** For an empty array, what is the path from `Entry` to `ExitNormal`?

**Answer:** `Entry → B1 (false) → B3 → B4 (false) → B10 → ExitNormal`. It does not enter `B5` because there are no elements.

**Question 2.** Which node should `continue` at `L10` point to? Why not point straight to `B5`?

**Answer:** Point to `B9` to execute `i++` before checking the condition at `B4`. Pointing straight to `B5` would repeatedly read the same element and misrepresent `for` semantics.

**Question 3.** State the path causing the method to return `2` for `[2, 9, 1]`, `limit = 5`.

**Answer:** First iteration takes `B6 (false) → B7 (false) → B8 → B9`, adding `2`; next iteration takes `B6 (false) → B7 (true) → B10`, exiting the loop via `break` and returning `2` without reading the final `1`.

**Question 4.** Why can the same line `L07` appear at three different positions in the CFG?

**Answer:** The `for` syntax includes an initialization executed once, a condition checked before each iteration, and an update executed after a normal iteration or `continue`. These actions happen at different times.

**Question 5.** If a CFG contains a path through both `x > 10` and `x < 0`, does that prove the execution path is feasible?

**Answer:** No. A structural CFG can represent the edge sequence, yet data constraints prune this path because both conditions cannot be true simultaneously for one `int x`.

**Question 6.** Which node in the illustrative CFG can be checked for a `Possible null dereference` warning at `values.length`?

**Answer:** Check `B1` and paths reaching `B4`. The `values == null` branch goes to `B2` and ends with an exception; only the `values != null` branch reaches `B4`.

**Question 7.** Why should bytecode offsets not be treated as Java line numbers when viewing a bytecode CFG?

**Answer:** Offsets index instructions within the method's bytecode array, whereas source lines come from metadata such as `LineNumberTable`. One Java line can generate multiple instructions and multiple control-flow segments.

## Key Takeaways

- **A CFG represents control-transfer paths** across branches, loops, and exit points, usually at the basic-block level.
- **Drawing `for` accurately requires separating init, test, and update**; `continue` passes through update, whereas `break` goes to the code after the loop.
- **Mapping blocks to source lines** aids warning triage, yet one line can correspond to multiple nodes, especially after compilation to bytecode.
- **CFG differs from value and feasibility analysis:** it must be combined with data flow, Java type semantics, and branch conditions to confirm real bugs or false positives.
- **Tests provide evidence for executed paths**; coverage does not replace reasoning over all inputs. In IDEs, builds, and CI, always match warnings against the exact source and artifact.
