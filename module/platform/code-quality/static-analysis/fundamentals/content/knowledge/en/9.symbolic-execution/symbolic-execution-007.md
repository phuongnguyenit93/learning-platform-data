# Path Explosion with Many Branches or Loops

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we explore how static analysis tools for Java source code and bytecode reason about **control flow, data flow, abstract interpretation**, and rules for detecting bugs or security risks. **Symbolic execution** is a key technique: instead of running a program with only one concrete input, the tool computes over **symbolic expressions** representing many inputs and records the conditions needed to follow each branch.

This technique can find inputs causing division by 0, out-of-bounds array access, `null` errors, or reaching a dangerous site. However, real programs have many branches, loops, method calls, and exceptions. If a tool simply forks state for every choice, **the number of paths can grow exponentially**, exhausting time or memory before analysis finishes.

This lesson in the **Symbolic Execution** chapter explains **path explosion**, how to estimate and recognize it in Java, why some paths are infeasible, and how to bound or merge paths while understanding the impact on precision.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **symbolic state**, **path condition** (PC), **branching**, and the role of an SMT constraint solver.
2. Calculate potential choice sequences across multiple independent branches; distinguish CFG paths from **feasible** paths.
3. Analyze why loops, branches inside loops, recursion, exceptions, and interprocedural calls expand the search space dramatically.
4. Construct and inspect a Java example containing feasible paths, infeasible paths, and a path leading to a bug.
5. Compare **depth limits, iteration bounds, state merging, method summaries, solver pruning, and abstract interpretation**.
6. Read analysis results recognizing that **finding no bugs within a given budget** differs from **proving safety for all paths**.

## 2. What Does Symbolic Execution Track?

Consider the Java method:

```java
static int normalize(int x) {
    if (x > 10) {
        return x - 10;
    }
    return x + 1;
}
```

If run concretely with `x = 12`, the result is `2`; with `x = 3`, the result is `4`. With **symbolic execution**, we treat the input parameter as a symbolic variable `X`, whose exact value is unknown:

```text
Entry:
  symbolic input: x = X
  path condition: true

Branch 1 (x > 10):
  path condition: X > 10
  return value: X - 10

Branch 2 (x <= 10):
  path condition: X <= 10
  return value: X + 1
```

A symbolic state typically contains:

| Component | Meaning |
| --- | --- |
| **Program counter / execution location** | Next instruction or basic block in the CFG |
| **Symbolic store** | Mapping from variables to symbolic expressions, e.g., `total = X + 5` |
| **Path condition (PC)** | Logical formula inputs must satisfy to reach the state |
| **Heap / alias state** | Objects, fields, arrays, and reference relations when analyzing heap-based Java |
| **Call stack / context** | Call context, parameters, return values, and exceptions |
| **Additional analysis info** | Depth limits, traces, solver status, warnings already found |

Upon encountering condition `c`, the tool can create two states:

```text
PC_true  = PC ∧ c
PC_false = PC ∧ ¬c
```

For each state, a constraint solver can check whether `PC` is **satisfiable** (SAT). If `UNSAT`, no input matches the modeled formula, so that path can be discarded. If `SAT`, the solver can yield an **input model** as a witness. If `UNKNOWN` or timed out, the path must not be automatically treated as infeasible.

**Note:** A SAT solution guarantees feasibility only under the **model** passed to the solver. Reflection, native code, dependencies, aliasing, configuration, or incompletely modeled exceptions can cause conclusions to diverge from whole-application behavior.

## 3. Why Do Many Branches Cause Exponential Growth?

Suppose there are `n` independent binary decisions, and every combination of choices is feasible. The number of choice sequences is:

```text
P(n) = 2^n
```

| Independent binary conditions `n` | Choice sequences `2^n` |
| ---: | ---: |
| 1 | 2 |
| 3 | 8 |
| 5 | 32 |
| 10 | 1,024 |
| 15 | 32,768 |
| 20 | 1,048,576 |
| 30 | 1,073,741,824 |

Adding just one independent condition can **double** the number of paths to examine under full splitting. Thus, execution time is not merely proportional to lines of code or number of `if` statements.

### 3.1. Java Example with Three Independent Branches

```java
static int price(int amount, boolean vip, boolean express, boolean holiday) {
    int result = amount;
    if (vip) {
        result -= 5;
    }
    if (express) {
        result += 10;
    }
    if (holiday) {
        result -= 2;
    }
    return result;
}
```

With three `boolean` parameters that can independently take true/false, there are **8 combinations**:

| `vip` | `express` | `holiday` | Return expression |
| --- | --- | --- | --- |
| false | false | false | `amount` |
| false | false | true | `amount - 2` |
| false | true | false | `amount + 10` |
| false | true | true | `amount + 8` |
| true | false | false | `amount - 5` |
| true | false | true | `amount - 7` |
| true | true | false | `amount + 5` |
| true | true | true | `amount + 3` |

These are **eight feasible control paths** across the three conditions, even though two different combinations could occasionally yield the same arithmetic result in other programs. Do not confuse **number of paths** with **number of distinct return values**.

### 3.2. Diagram with Two Branches

```mermaid
flowchart TD
    E["Entry"] --> A{"A?"}
    A -->|true| AT["A=true"]
    A -->|false| AF["A=false"]
    AT --> BT{"B?"}
    AF --> BF{"B?"}
    BT -->|true| TT["A=true, B=true"]
    BT -->|false| TF["A=true, B=false"]
    BF -->|true| FT["A=false, B=true"]
    BF -->|false| FF["A=false, B=false"]
```

Two consecutive `if` statements may appear in the **CFG** as two condition nodes with a merge point before the second statement, yet when keeping **separate state per path**, the state tree doubles at each branch. The diagram shows the **symbolic state tree**, not that real source code creates two copies of statement `B`.

## 4. CFG Paths Are Not Necessarily Feasible Paths

Doubling at every branch is only a **growth bound under the assumption that every choice is feasible and kept separate**. Conditions may depend on each other.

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

The path to `return true` has condition:

```text
PC = (X > 10) ∧ (X < 0)
```

This formula is **UNSAT** on Java `int`; no `X` is both greater than 10 and less than 0. An analyzer checking PC can prune this path immediately. Looking only at the CFG without checking constraints might treat that path as possible.

### 4.1. Branch Count and Interdependent Constraints

```java
static int classify(int x) {
    int category = 0;
    if (x > 0) {
        category = 1;
    }
    if (x < 0) {
        category = -1;
    }
    return category;
}
```

The two conditions `x > 0` and `x < 0` cannot be true simultaneously. Of the four syntactic true/false combinations, **true/true** is infeasible; the remaining three correspond to positive, negative, and zero values.

**Consequence:** The formula `2^n` is an estimate of combinations when there are `n` binary choices. It does **not** always equal the number of actually executable paths: feasibility, branch structure, exceptions, and early exits change the count.

### 4.2. SMT Pruning and Its Cost

Testing feasibility with a solver can dramatically reduce state counts. Yet each `SAT/UNSAT` query also consumes resources, especially with:

- Bit-vector arithmetic, division, shifts, and `int`/`long` overflow.
- Arrays, strings, objects, the heap, and alias relations.
- Large formulas from sequential branches and multiple method calls.
- Constraints from external libraries or approximately modeled methods.

There is no guarantee SAT checking will be fast on every path. Implementations typically trade off **eager checking to prune early** against **accumulated overhead of many queries**.

## 5. How Do Loops Create Path Explosion?

Loops are harder than chains of `if`s in two ways: **the iteration count can vary**, and **branches may appear inside each iteration**.

### 5.1. Unknown Iteration Count

```java
static int countPositive(int[] values) {
    int count = 0;
    for (int value : values) {
        if (value > 0) {
            count++;
        }
    }
    return count;
}
```

Suppose the array has a fixed length `k`, and each element can independently be positive or non-positive. If the analyzer **splits every branch on every iteration**, there will be up to `2^k` choice sequences of `value > 0` (and every combination can be realized by element values).

| `k` elements | Possible true/false sequences |
| ---: | ---: |
| 0 | 1 (loop body never runs) |
| 1 | 2 |
| 4 | 16 |
| 10 | 1,024 |
| 20 | 1,048,576 |

In reality, different paths can yield **the same `count`**. With `k=20`, there are only 21 distinct count results `0..20`, despite over one million true/false sequences. This is a strong motivation for **state merging** when the verification goal permits.

If array length `k` is unbounded in the model, the number of path sequences across **all possible `k`** has no general finite bound. Practical analyzers must halt expansion using budgets, invariants, summaries, or equivalent techniques.

### 5.2. Loops Without Inner Branches Still Pose Challenges

```java
static int repeat(int n) {
    int x = 0;
    while (x < n) {
        x++;
    }
    return x;
}
```

A path must evaluate the loop condition on every iteration. For different `n` values, the program can traverse the back-edge different numbers of times. If an analyzer performs **loop unrolling** iteration by iteration, it creates multiple path representations according to unroll count, even with no independent `if` inside the body.

For `n <= 0`, the body does not execute; for `n = 3`, the body runs three times. One cannot infer all behavior by unrolling only one or two iterations. If a tool stops at limit `K` iterations, it must clearly note that **paths beyond `K` are uncovered** or use a sufficiently strong invariant/summary.

### 5.3. `break`, `continue`, and Exit Conditions

```java
static int firstLargeIndex(int[] values) {
    for (int i = 0; i < values.length; i++) {
        if (values[i] < 0) {
            continue;
        }
        if (values[i] > 100) {
            return i;
        }
    }
    return -1;
}
```

At a single element, there are three semantic paths: negative leads to `continue`; non-negative and greater than 100 leads to `return`; the rest continue to the end of the body. Conditions `values[i] < 0` and `values[i] > 100` **cannot both be true**, so not every combination of the two `if`s is feasible. The `return` path ends the method and skips subsequent iterations.

To evaluate accurately, the analyzer must model the **control transfer target** of `continue` as the `for` loop's `i++` update step, and `return` as method exit. An inaccurate CFG model produces spurious paths or misses real paths.

### 5.4. Cycles in the CFG and Infinitely Many Paths

For a CFG with a cycle that can repeat arbitrarily, the set of **finite paths with differing iteration counts** can be infinite when considering all iterations abstractly. That does **not** mean a concrete run must be infinite, nor does it mean the tool must run forever: the tool must use convergence strategies or exploration bounds.

## 6. Recursion, Polymorphic Calls, and Exceptions Also Multiply Paths

Path explosion does not come solely from `if` and `while`:

| Source | How it increases state count | Conditions to consider |
| --- | --- | --- |
| **Recursion** | Each recursion level adds context and new branches | Depth, termination condition, summaries |
| **Dynamic dispatch** | One call site has multiple `interface` implementations / overrides | Classpath, points-to, receiver type |
| **Reflection / DI** | Call targets depend on configuration or runtime | Framework models and entry points |
| **Exceptions** | Operations may continue normally or jump to handlers/exit paths | `try`/`catch`/`finally`, resource cleanup |
| **Heap interaction** | Aliasing, fields, and arrays create multiple state possibilities | Index constraints, heap modeling |
| **Concurrency** | Interleavings of operations create many execution schedules | Thread interleavings, happens-before |

For example, a method with two possible interface implementations, each containing a branch, can increase the contexts to examine. Yet **possibilities must not be multiplied mechanically** if types, conditions, and states are mutually exclusive.

In Java, calls such as `Method.invoke`, `CompletableFuture` callbacks, proxies, JNI, and library code can make the call graph and heap state imprecise. A good constraint solver cannot by itself repair flaws in the **program model**.

## 7. Two Kinds of Cost Growth: Path Count and Constraint Hardness

Analysis time is not simply:

```text
time ≈ path count × fixed time
```

Cost per path can vary widely. One path may be discarded instantly upon seeing `X > 5 ∧ X < 0`. Another path has complex formulas with bit-vectors, arrays, strings, or many interprocedural conditions requiring substantial solver time.

There are two common sources of increased load:

1. **Growth in state count:** many `if`s, many dispatch choices, loop/recursion depth.
2. **Growth in constraint size and hardness:** longer path conditions, nested expressions, many memory and alias constraints.

Consequently, merging paths can reduce state count while producing **larger formulas** at the merge point; fewer branches do not guarantee shorter solver time in all cases.

## 8. Ways to Control Path Explosion

No single technique solves every program. The following methods are often **combined**, depending on the analysis question and confidence requirements.

### 8.1. Constraint Pruning

After adding condition `c`, check:

```text
SAT(PC ∧ c)?
SAT(PC ∧ ¬c)?
```

An **UNSAT** branch can be discarded. When the solver returns **UNKNOWN** or times out, that path has not been proven infeasible; the tool should retain it or mark it unresolved under a safe policy rather than silently dropping it.

For example, `X > 10 ∧ X < 0` is pruned, avoiding wasted work on subsequent statements. Pruning is effective when many conditions are logically related.

### 8.2. State Merging at Join Points

Consider:

```java
static int adjustment(boolean vip, int base) {
    int x;
    if (vip) {
        x = base - 5;
    } else {
        x = base + 10;
    }
    return x * 2;
}
```

If keeping two paths:

```text
Path 1: PC = VIP;  x = BASE - 5
Path 2: PC = ¬VIP; x = BASE + 10
```

After the merge point, a merging technique can represent:

```text
PC = true
x  = ite(VIP, BASE - 5, BASE + 10)
return = 2 * x
```

`ite(condition, thenValue, elseValue)` is an **if-then-else expression in logic/IR**, not a Java call. Merging should preserve necessary conditions and data relations; simply dropping conditions and setting `x = UNKNOWN` may be sound as an over-approximation yet loses precision.

**Trade-off:** reduces state count, though `ite` expressions can nest deeply and make solver formulas harder to handle. Blindly merging states with differing heap or side effects can also create impossible combinations and cause false positives.

### 8.3. Bounding Loop Unrolling and Depth

An illustrative configuration:

```text
maxLoopUnroll = 8
maxCallDepth  = 12
maxStates     = 10000
solverTimeout = 5s/query
```

These are only **example values**, not parameters of a specific Java tool.

Bounding keeps budgets under control, yet does not automatically prove the program safe beyond the bounds. If an analyzer unrolls a loop at most 8 times and stops, a bug appearing only on the 9th iteration may be missed.

Importantly, reporting must distinguish:

- **Explored paths with no errors:** conclusion within covered portion.
- **Paths cut by limits:** **incomplete analysis** status.
- **Paths proven infeasible:** `UNSAT` evidence in the model.

### 8.4. Method and Loop Summaries / Invariants

Instead of expanding every iteration and call site, an analyzer can compute a **summary**:

```text
Method summary:
  Preconditions: n >= 0
  Postconditions: result >= 0
```

or a **loop invariant** such as:

```text
0 <= i && i <= values.length
```

If a summary/invariant is proven or is a sound over-approximation under the model, the tool can reason about many iterations **without enumerating each path**. The trade-off is having to construct and verify summaries, and an overly weak invariant can cause false alarms.

One must not automatically treat a user-declared assumption as **proven** if the tool lacks a mechanism to verify that contract.

### 8.5. Abstract Interpretation and Abstract Domains

Instead of keeping a separate symbolic state for every path, **abstract interpretation** can merge states into a domain such as:

- **Sign:** negative / zero / positive.
- **Interval:** range `[min, max]`.
- **Nullness:** `NULL`, `NONNULL`, `MAYBE_NULL`.
- **Value set:** small set of possible values.
- **Taint:** data potentially originating from untrusted sources.

For instance, the loop counting positive elements can be analyzed using an invariant `0 <= count <= k` (when `k` is a known array length), instead of splitting `2^k` choice sequences. Domains and transfer functions must be designed accurately for Java `int` semantics; overflowing addition must not be ignored if doing so makes conclusions unsound.

**Abstract analysis does not automatically replace symbolic execution completely:** it is often cheaper on certain problem classes yet can lose variable correlations or path conditions, causing false positives. Many tools combine both.

### 8.6. Path Prioritization and Budgeted Search

Strategies such as DFS, BFS, coverage-guided search, or prioritizing paths to dangerous APIs help **find bugs sooner** within a finite budget. For example, prioritizing paths containing unchecked division or SQL queries receiving untrusted data.

Changing traversal order **creates no guarantee of full exploration**. If the budget runs out midway, unexamined paths remain unverified.

### 8.7. Merging Equivalent or Subsumed States (Subsumption)

If an already-analyzed state **subsumes** the possibilities of a new state at the same location and necessary context, the new state can be dropped to avoid redundant work. However, deciding "subsumption" requires checking PC, heap, aliasing, and properties under verification; merely matching source line numbers does not make two states equivalent.

## 9. Comparing the Strategies

| Approach | How does it reduce load? | What is the trade-off? |
| --- | --- | --- |
| **SMT pruning** | Drops paths proven `UNSAT` | Solver query cost; `UNKNOWN` needs careful handling |
| **State merging / `ite`** | Reduces state count at join points | Larger expressions, potentially higher solver cost |
| **Unroll/depth bounds** | Caps path count and time | Can miss bugs beyond the bound |
| **Summaries / invariants** | Represents many calls/iterations with one conclusion | Must build, check, and accept summary precision limits |
| **Abstract interpretation** | Merges values/paths into finite or converging domains | Broad approximations can cause false alarms |
| **Search prioritization** | Focuses budget on useful paths first | Does not prove coverage of all paths |
| **Subsumption** | Drops states covered by another state | Subsumption checks can be costly or overly conservative |

Choose strategies by goal: **quickly finding a bug with a witnessing input** differs from **proving the absence of a bug class within a modeled scope**.

## 10. Comprehensive Example: Path Leading to a Late-Iteration Bug

```java
static int lookup(int[] values, int position) {
    int index = 0;

    while (index < position) {
        index++;
    }

    return values[index];
}
```

Assume `values != null` and `position >= 0`. The loop terminates when `index == position` if no overflow occurs on the examined path; since `position` is a non-negative `int` and starts at 0, this case does not require incrementing past `Integer.MAX_VALUE`. Even so, **array access can still go out of bounds** if `position >= values.length`.

### 10.1. Path to the Bug

A path with `position = 9`, `values.length = 4` traverses the loop body 9 times and reaches `values[9]`, throwing `ArrayIndexOutOfBoundsException`.

If an analyzer caps unrolling at 8 iterations **without a summary/invariant**, it may fail to explore this path. A result of "no out-of-bounds found" under bound 8 **does not** prove safety.

### 10.2. An Invariant Avoiding Iteration-by-Iteration Unrolling

From initialization `index = 0` and incrementing by one per iteration, the tool can discover or use an appropriate invariant:

```text
0 <= index
index <= position
```

On the normal exit path from condition `index < position`, combining `index <= position` with `index >= position` yields `index == position`. The array access analysis then reduces to the question:

```text
0 <= position < values.length ?
```

Without a contract guaranteeing `position < values.length`, an out-of-bounds risk remains. This invariant enables checking **every iteration** without enumerating them individually, provided it is proven and implemented accurately.

### 10.3. Fix at the Input Contract Level

```java
static int lookupChecked(int[] values, int position) {
    if (values == null) {
        throw new IllegalArgumentException("values must not be null");
    }
    if (position < 0 || position >= values.length) {
        throw new IndexOutOfBoundsException("position: " + position);
    }
    return values[position];
}
```

In this example, the loop performs no work other than incrementing the index; accessing directly after checks expresses the contract clearly. This is an illustrative scenario, **not a general rule** that every loop can be replaced by indexing or that an analyzer can always discover the necessary invariant.

## 11. Java Pitfalls in Symbolic Execution

### 11.1. Bit-Vector Arithmetic and Overflow

```java
static boolean overflow(int x) {
    return x > 0 && x + 1 < 0;
}
```

This path is **feasible** when `x = Integer.MAX_VALUE`: `x + 1` overflows to `Integer.MIN_VALUE`, which is negative. If the solver models `int` as unbounded mathematical integers, it may wrongly conclude the condition is `UNSAT`.

Therefore, when verifying Java `int`/`long` types, the analyzer must model **32/64-bit arithmetic**, or add assumptions proving operations do not overflow. Similar care is needed for division, shifts, casts, and comparisons.

### 11.2. Null, Heap, and Arrays

```java
static int sumFirst(int[] values) {
    return values[0] + 1;
}
```

There are at least two kinds of input-dependent error paths: `values == null` causes `NullPointerException`; `values.length == 0` causes `ArrayIndexOutOfBoundsException`. Reference and array-length constraints must be represented, not just integer formulas.

### 11.3. Exceptions and Cleanup

`try`/`catch`/`finally` can open additional normal and exceptional paths. `break`, `continue`, and `return` may still have to pass through the corresponding `finally` block. If a symbolic executor does not model these edges accurately, it can both **miss resource release bugs** and fabricate nonexistent paths.

### 11.4. Libraries, Native Code, Reflection, and Frameworks

A method called through an interface can have multiple implementations. Reflection, dependency injection, and proxies can create call targets determined only by runtime configuration. If an analyzer lacks the classpath or library models, two risks arise:

- **Under-approximation:** some real behaviors are omitted → can cause **false negatives**.
- **Over-approximation:** spurious behaviors are added to cover unknowns → can cause **false positives**.

One should not conclude "solver returned SAT/UNSAT" is full proof when the **call graph or method semantics** themselves are incomplete.

## 12. From Path Explosion to Reading Warnings

Suppose an illustrative report states:

```text
Rule: possible-array-index-error
Method: lookup
Path condition: position >= values.length && position >= 0
Witness: position=9, values.length=4
Exploration status: 5000 states visited
Loop unroll limit: 12
Some paths: truncated by budget
```

A reviewer should ask:

1. **Is the path condition satisfiable?** Does the witness match Java semantics, nullness, array length, and preconditions?
2. **Is the path from input to error complete?** Check the CFG, branches, calls, and relevant exception paths.
3. **Which paths were eliminated, and why?** Evidenced `UNSAT` differs from truncation due to `maxStates`, timeout, or unroll limits.
4. **Does the report describe scope adequately?** Right commit, module, classpath, bytecode, rule profile, and job status?
5. **If a witness is found:** reproduce via test with matching inputs and fix the check or handling logic.
6. **If no findings:** check limits, suppressions, baselines, or incomplete analysis before declaring the code safe.

A report with a trustworthy witness can help fix a bug even if not every path was traversed. Conversely, a "0 warnings" report under truncated exploration is insufficient to prove unexamined paths safe.

### 12.1. Distinguishing Four Conclusions

| Situation | Reasonable conclusion |
| --- | --- |
| **Found SAT error path and reproduced** | Concrete evidence of buggy behavior within input scope |
| **Path eliminated due to UNSAT** | Path is infeasible under the solved formula/model |
| **No bugs found, exploration bounded** | No bugs seen in examined portion; **not fully covered** |
| **Completed check for property with defined model and assumptions** | Can draw conclusions within that property and those assumptions, not a guarantee against all system bugs |

## 13. Practice: Counting Paths and Writing Path Conditions

### Exercise A — Three Independent Branches

```java
static int choose(boolean a, boolean b, boolean c) {
    int score = 0;
    if (a) score += 1;
    if (b) score += 2;
    if (c) score += 4;
    return score;
}
```

**Question:** How many feasible control paths exist through the branches? How many distinct return values are there? List the values.

**Answer:** There are `2^3 = 8` paths if the three parameters are independent. Weights `1, 2, 4` produce eight distinct values `0..7`. Here path count and distinct outcome count are both 8, though that is **not true for every program**.

### Exercise B — Infeasible Branch

```java
static boolean contradictory(int x) {
    if (x >= 5) {
        if (x <= 2) {
            return true;
        }
    }
    return false;
}
```

**Question:** Write the PC of the `return true` path. Is it `SAT` or `UNSAT`?

**Answer:** `PC = (X >= 5) ∧ (X <= 2)` is `UNSAT`. No integer `X` satisfies both, so the `return true` path is infeasible under the Java `int` model.

### Exercise C — Branch Inside a Loop

```java
static int positives(int[] a) {
    int result = 0;
    for (int i = 0; i < a.length; i++) {
        if (a[i] > 0) result++;
    }
    return result;
}
```

**Question:** For an array of exact length `5`, how many choice sequences exist at the `if` and how many distinct `result` values? Assume the array is non-null and each element can independently be negative/0/positive.

**Answer:** `2^5 = 32` feasible true/false sequences, yet `result` can only belong to `{0,1,2,3,4,5}` — six values. Appropriate state merging can compress many paths into compact information.

### Exercise D — Bug on Iteration Beyond the Bound

```java
static int dangerous(int[] a, int n) {
    int i = 0;
    while (i < n) {
        i++;
    }
    return a[i];
}
```

**Question:** If `a.length = 3` and `n = 9`, where does the error occur? Can a symbolic executor unrolling at most 8 iterations conclude safety?

**Answer:** After nine iterations, `i = 9`, accessing `a[9]` throws `ArrayIndexOutOfBoundsException`. Without a sufficiently strong invariant/summary, unrolling only eight iterations is **insufficient** to verify this path; safety cannot be concluded.

### Exercise E — Feasibility with Overflow

```java
static boolean check(int x) {
    return x > 0 && x + 1 < 0;
}
```

**Question:** Is the condition feasible with Java `int`? Why might a solver using unbounded integers answer wrongly?

**Answer:** Yes. With `x = Integer.MAX_VALUE`, `x + 1` overflows to `Integer.MIN_VALUE`. Unbounded mathematical integers do not overflow, so the corresponding formula would be `UNSAT`; accurate 32-bit `int` semantics must be modeled when checking Java.

### Exercise F — Choosing a Strategy

A tool running on a Java method with branches inside a loop warns of a potential issue after the loop, yet the solver has already explored several thousand states and is nearly out of time. You need to check the risk of an array index exceeding `length`.

**Suggested approach:** Prioritize finding an **invariant** relating index and length, merge states if needed constraints are preserved, and use interval/relational analysis to evaluate boundary conditions. Bounding or prioritizing error paths can find a witness sooner, yet **uncovered portions** must be marked if stopping due to budget. Cutting time by treating `UNKNOWN` results as `UNSAT` creates a risk of **false negatives**.

## 14. Knowledge Check and Takeaways

- With `n` independent binary branches and all combinations feasible, the number of choice sequences is **`2^n`**; interdependent conditions, early exits, and solver constraints can make the feasible path count smaller.
- Loops introduce varying iteration counts and inner choice sequences; if iteration counts are unbounded, there is no general finite bound on paths to enumerate.
- **Path condition** is the formula describing a path's inputs; `SAT` can give a witness, `UNSAT` enables pruning, while `UNKNOWN` is **not** proof of infeasibility.
- **State merging, SMT pruning, invariants/summaries, abstract interpretation, and search heuristics** reduce load in different ways; **unroll/depth bounding** controls budgets yet can miss deeper paths.
- Merging paths can reduce state count yet produce larger formulas; fewer paths do **not necessarily** mean shorter solver time.
- Java analysis conclusions must accurately account for **bit-vector overflow, heap, arrays, exceptions, dynamic calls, and library scope**.
- **No warnings in explored portions** differs from **proving property safety within the model**. When reading results in the **IDE, build, and CI**, always check completion status, exploration bounds, rule configuration, and model assumptions.
