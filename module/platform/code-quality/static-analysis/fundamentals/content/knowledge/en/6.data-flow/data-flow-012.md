# Tracing Data Flow Through Assignment, Branching, and Loop Examples

The same Java variable can be assigned multiple times; each `if` branch can lead to a different value; and a `while` loop can execute an assignment zero times, once, or many times. When a developer asks "which values can reach this line?", a static analysis tool must examine **every control path that can lead to the point of use** and how statements transform state along each path.

This lesson belongs to the **Data Flow** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. Through concrete Java examples, we will trace **variable definitions to their uses** (*reaching definitions*), **nullness states**, and **branch merging and iterating to a fixed point in loops**. This skill is foundational for explaining bug warnings, security risks, and false positives from Java analysis tools in the IDE, build, and CI.

## 1. What Information Does Data-Flow Tracing Track?

Within a method, data-flow analysis typically computes **facts** before and after each statement or basic block. A "fact" can be a set of assignments, whether a reference may/cannot be `null`, a set of variables still used in the future, or markers of untrusted data.

Two different questions can share **the same CFG**:

- **Reaching definitions:** which assignments can supply a variable's value at the point of interest?
- **Nullness:** is the variable definitely non-`null`, definitely `null`, or possibly either?

For example:

~~~java
String name = input;      // D0: defines name
name = "guest";           // D1: redefines name
System.out.println(name); // U: point of use
~~~

At `U`, assignment `D1` has replaced (*killed*) `D0`, so **only `D1` reaches U** along normal flow. Nullness analysis also infers `name` is definitely non-`null` because the string literal `"guest"` is a non-null reference.

If you only know which lines mention variable names without tracking execution order and branches, you could wrongly conclude `D0` is still a current value source.

### Computation Structure

~~~mermaid
flowchart TD
    A["Java source / bytecode"] --> B["CFG: nodes and edges"]
    B --> C["IN state before each node"]
    C --> D["Statement transfer function"]
    D --> E["OUT state after each node"]
    E --> F{"Multiple paths or back edges?"}
    F -->|Yes| G["Merge states and re-evaluate nodes"]
    G --> C
    F -->|No / stabilized| H["Facts at use sites"]
    H --> I["Inspection rules and findings"]
~~~

This diagram is conceptual; the back loop represents re-analyzing **when state changes**, not the actual program executing source code along this graph.

For a forward analysis:

~~~text
IN[B]  = MERGE(OUT[P] for predecessors P of B)
OUT[B] = TRANSFER_B(IN[B])
~~~

- `IN[B]`: facts that hold or may hold before block `B`.
- `OUT[B]`: facts after processing block `B`.
- `TRANSFER_B`: rule describing how statements in the block transform facts.
- `MERGE`: operator combining facts when multiple edges enter the same node.

At Entry, the tool needs a dedicated initial state; how other nodes are initialized depends on the fact domain and algorithm. The formulas above describe a **framework** and do not mandate that every analysis uses the exact same merge operation.

## 2. Assignment Example: When Does an Old Assignment Lose Effect?

Consider:

~~~java
static int shippingCost(boolean express) {
    int fee = 10;     // D0
    fee = fee + 5;    // D1
    return fee;       // U
}
~~~

In order:

1. After `D0`, `fee` comes from `D0` and has value `10`.
2. On the RHS `fee + 5` of `D1`, the value **read** still comes from `D0`.
3. After `D1` completes, `fee` is redefined by `D1` and has value `15`.
4. At `return fee`, the reaching definitions set of `fee` is `{D1}`.

Note: parameter `express` does not affect the result in this snippet; that does not change how `fee`'s definitions are analyzed.

| Program point | Reaching definitions of `fee` | Concrete value if computing constants |
| --- | --- | --- |
| Before `D0` | No relevant local definition yet | None yet |
| After `D0` | `{D0}` | `10` |
| Reading RHS `fee + 5` in `D1` | `{D0}` | `10` |
| After `D1` | `{D1}` | `15` |
| At `U` | `{D1}` | `15` |

**Reaching definitions** and **constant propagation** are two different analyses: `{D1}` tells you the **definition location**, whereas `15` is the inferred **value**. Knowing an assignment location does not mean you always know the value.

### GEN and KILL of an Assignment

A reaching definitions model commonly uses:

~~~text
OUT[B] = GEN[B] ∪ (IN[B] \ KILL[B])
~~~

Suppose `B` is a block containing only `fee = fee + 5`:

- `GEN[B] = {D1}`: the block generates new definition `D1`.
- `KILL[B]`: earlier definitions of the same variable `fee` that are overwritten.
- The result after `B` is `{D1}`, even though `fee` previously came from `D0`.

For multi-statement blocks, `GEN` contains definitions generated **that still reach the end of the block**, not simply every assignment appearing inside the block.

## 3. Branching Example: Same Use Point, Multiple Value Sources

Consider a method where both branches assign `fee`:

~~~java
static int shippingCost(boolean express) {
    int fee = 10;    // D0
    if (express) {
        fee = 25;    // D1
    } else {
        fee = 5;     // D2
    }
    return fee;      // U
}
~~~

~~~mermaid
flowchart TD
    E([Entry]) --> B0["D0: fee = 10"]
    B0 --> Q{"express?"}
    Q -->|true| B1["D1: fee = 25"]
    Q -->|false| B2["D2: fee = 5"]
    B1 --> J["J: join two branches"]
    B2 --> J
    J --> U["U: return fee"]
    U --> X([Exit])
~~~

Tracing to point `U`:

| Path | Definition before `U` | Value of `fee` |
| --- | --- | --- |
| `express == true` | `D1` | `25` |
| `express == false` | `D2` | `5` |
| Merged paths | `{D1, D2}` | `5` or `25` |

`D0` **does not** reach `U` because regardless of which branch is taken, a new assignment to `fee` occurs. This is an important result: **an assignment appearing in source code does not mean that definition can still reach the point of use**.

### Try Removing the Else Branch

~~~java
static int shippingCost(boolean express) {
    int fee = 10;   // D0
    if (express) {
        fee = 25;   // D1
    }
    return fee;     // U
}
~~~

Now the `express == false` branch goes straight from `D0` to `U`, so `IN[U] = {D0, D1}`. A small change to the CFG produces a completely different reaching definitions set.

### Merge Operator of a May Analysis

Reaching definitions is a classic example of **may analysis**: an assignment appears in the result set if it can reach the use along **at least one path**. Hence, at branch join nodes, we typically use **set union**:

~~~text
IN[J] = OUT[true_branch] ∪ OUT[false_branch]
~~~

Yet for a property that **must hold on every path** (*must analysis*), the merge operator may be **intersection** or an equivalent operator for the chosen domain. For instance, "variable definitely assigned" requires inspecting every predecessor, not just one branch. Do not mechanically apply reaching definitions' union to every problem.

## 4. A Complete Example: Assignment, Conditionals, and Loops Together

We want to select the last non-`null` name in a list. If the list is empty or contains only `null` values, return a default name. The Java code below intentionally uses an explicit `while` loop to make tracing easy:

~~~java
import java.util.List;
import java.util.Objects;

public final class NameSelector {
    public static String lastValid(List<String> names) {
        Objects.requireNonNull(names, "names");
        String chosen = "unknown";     // D0: initializes chosen
        int index = 0;                 // I0: initializes index

        while (index < names.size()) {
            String candidate = names.get(index);
            if (candidate != null) {
                chosen = candidate;    // D1: redefines chosen
            }
            index++;                   // I1: redefines index
        }

        return chosen.trim();          // U: uses chosen
    }
}
~~~

**Assumptions to keep tracing clear:** consider normal completion paths, `names` is not concurrently modified during iteration, and `names.get(index)` may return `null` without throwing exceptions on valid accesses. Exceptions and concurrent modifications require separate modeling for full analysis.

### 4.1. Building the CFG

~~~mermaid
flowchart TD
    E([Entry]) --> PRE["Check names non-null"]
    PRE --> D0["D0: chosen = unknown; I0: index = 0"]
    D0 --> H{"H: index < names.size()?"}
    H -->|false| U["U: return chosen.trim()"]
    H -->|true| C["C: candidate = names.get(index)"]
    C --> Q{"Q: candidate != null?"}
    Q -->|true| D1["D1: chosen = candidate"]
    Q -->|false| S["Keep chosen unchanged"]
    D1 --> INC["I1: index++"]
    S --> INC
    INC --> H
    U --> X([Normal exit])
~~~

Here:

- `D0` and `D1` are the two **definition sites** of `chosen`.
- `H` is the **loop header**, receiving flow from initialization and the back edge.
- `Q` creates two branches: the true branch reassigns `chosen`, while the false branch keeps it unchanged.
- `U` lies **after the loop**, reachable immediately (empty list) or after multiple iterations.

The pure control graph allows many paths. Data-flow analysis answers **which definitions** and **which states** remain feasible at `U`.

### 4.2. Tracking Reaching Definitions of `chosen`

In this example, we track only **variable `chosen`**; definitions of `index` and `candidate` are handled separately if needed.

| Point | Reaching definitions of `chosen` | Explanation |
| --- | --- | --- |
| After `D0`, before first iteration | `{D0}` | Only assigned `"unknown"` so far |
| After `D1` on `candidate != null` branch | `{D1}` | Branch assignment overwrites prior value source |
| After `candidate == null` branch | Keeps set from branch entry | No new assignment to `chosen` |
| Returning to `H` | Can be `{D0, D1}` across all iterations | Loop may never have reassigned or reassigned at least once |
| At `U` after loop | `{D0, D1}` | No valid name keeps `D0`; a valid name makes the last source an execution of `D1` |

**One definition `D1` can execute many times**, yet in reaching definitions it remains **one statement location**. The set `{D0, D1}` does not tell how many valid elements existed, nor which iteration assigned the final value.

Inspecting concrete execution traces:

| Input list | Sequence of `chosen` values per element | Result |
| --- | --- | --- |
| `[]` | No iterations; keeps `"unknown"` | `"unknown"` |
| `[null, null]` | `"unknown" → "unknown" → "unknown"` | `"unknown"` |
| `[" Mai ", null]` | `"unknown" → " Mai " → " Mai "` | `"Mai"` |
| `["An", "Binh"]` | `"unknown" → "An" → "Binh"` | `"Binh"` |

These are **concrete execution traces**. Static analysis must compute a result covering the corresponding possibilities without running the program on every list.

### 4.3. Tracking Nullness on the Same CFG

Now replace `{D0, D1}` facts with the `NULL / NON_NULL / MAYBE_NULL` domain. Reasoning at each point:

| Program point | `chosen` | `candidate` | Basis |
| --- | --- | --- | --- |
| After `chosen = "unknown"` | `NON_NULL` | Undeclared in current iteration | String literal is non-null |
| After `candidate = names.get(index)` | `NON_NULL` | `MAYBE_NULL` | `List<String>` element may be null |
| `candidate != null` true branch | `NON_NULL` | `NON_NULL` | Branch condition refines `candidate` |
| After `chosen = candidate` | `NON_NULL` | `NON_NULL` | Assigned only from checked `candidate` |
| `candidate != null` false branch | `NON_NULL` | `NULL` | `chosen` is unchanged |
| After branch join, before `index++` | `NON_NULL` | Path-dependent | Both branches keep `chosen` non-null |
| At `U: chosen.trim()` | `NON_NULL` | No longer used | Non-null property holds across all iterations |

Therefore, under normal flow and the stated assumptions, `chosen.trim()` **has no null dereference risk**. Even though reaching definitions shows the value can originate from two assignments, nullness shows **both sources are safe for the checked property**.

The two analyses answer different questions. You cannot infer nullness solely from the number of elements in a reaching definitions set.

### 4.4. Change One Line and Observe the Impact

Suppose we change the branch to:

~~~java
if (candidate == null) {
    chosen = candidate; // D1: assigns the null value itself
}
~~~

When the list contains `null`, `chosen` can become `null` and then be used after the loop. At the branch join point, nullness info must merge:

~~~text
Branch assigning chosen = candidate:   NULL
Branch keeping chosen unchanged:     NON_NULL or MAYBE_NULL
Merged result must cover:            MAYBE_NULL
~~~

Upon reaching `chosen.trim()`, a dereference-checking rule can emit a **justified** warning: the path `candidate == null → chosen = null → exit loop → trim()` can happen.

In subsequent iterations, `chosen` may stay `null` or be reassigned; asserting safety at `U` requires considering all iterations and exit conditions. That is precisely why state must be computed over the **entire CFG**, including back edges.

## 5. Why Do Loops Require Multi-Pass Analysis?

At loop header `H`, two inputs arrive:

1. **Edge from initialization:** `chosen` is defined by `D0`.
2. **Edge from end of loop body:** `chosen` may be defined by `D0` or `D1`.

Because the loop header depends on the end of the body, and the end of the body depends on the header, we must solve the data-flow equation system. A `worklist` loop repeats until state stops changing.

Illustrative progression of **reaching definitions specifically for `chosen`**:

| Analysis pass | Fact at start of `H` | Fact flowing back from loop body | New fact at `H` |
| --- | --- | --- | --- |
| Initialization | `{D0}` from Entry | Not yet computed | `{D0}` |
| Update 1 | `{D0}` | `{D0, D1}` (branch skipping `D1` or taking `D1`) | `{D0, D1}` |
| Update 2 | `{D0, D1}` | `{D0, D1}` | `{D0, D1}` (stabilized) |

The definition set at `H` reaches a **fixed point**: running another update pass produces no new facts. This is a fixed point in the **abstract domain of definition-site sets**, not a conclusion that the Java loop executes only twice.

~~~text
IN[H] = OUT[init] ∪ OUT[loop_body]
OUT[D1] = {D1}                 // D1 kills old definitions of chosen
OUT[skip_branch] = IN[skip_branch]
~~~

In finite reaching definitions, definition sites are finite and monotonic transfer/merge functions allow the worklist algorithm to converge. For domains that can grow indefinitely, such as numeric intervals, tools may need **widening** to converge.

### A Loop May Execute Zero Times

At `H`, if `names.size() == 0`, the `false` branch goes straight to `U`; `D1` never executed. This explains why `D0` **cannot be excluded** from the reaching definitions set at `U` merely because assignment `D1` appears inside the loop body.

Even when the list is non-empty, `candidate != null` can be false on every iteration. Thus a path still reaches `U` with value source `D0`.

### A Loop May Execute Many Times

If multiple non-null names appear, `D1` can run multiple times. Assignment-site reaching definitions neither counts iterations nor records the last index. Proving "the final assignment takes the valid element at the largest index" requires tracking relations among `index`, `candidate`, iteration order, and loop invariants.

Precision depends on **the state domain and path sensitivity**, not solely on CFG structure.

## 6. Illustrating Numeric Value Analysis Through a `while` Loop

Besides definition sets, we can track **value intervals** (*interval analysis*) of numeric variables.

~~~java
static int countToThree() {
    int i = 0;
    while (i < 3) {
        i++;
    }
    return i;
}
~~~

Concrete runtime states at the `i < 3` check are `i = 0`, `1`, `2`, and `3`. An interval analyzer can compute approximations:

| Loop-header update step | Interval of `i` at header (covering analyzed iterations) |
| --- | --- |
| Initially, only from `i = 0` | `[0, 0]` |
| After one loop pass | `[0, 1]` |
| After another loop pass | `[0, 2]` |
| Once all iterations covered | `[0, 3]` |
| Re-checked under `i < 3` | `[0, 3]`, stabilized for this example |

On the **true** condition edge, the analyzer can refine `i ∈ [0, 2]`; after `i++`, `i ∈ [1, 3]`; joining with `[0, 0]` from initialization gives `[0, 3]`. On the **false** condition edge, intersecting `i ≥ 3` with `[0, 3]` yields `i = 3`, which is the value at `return`.

In this small example, exact results are reached without widening. For loops incrementing without a clear bound or with huge iteration counts, interval expansion may not stabilize within acceptable steps; tools apply suitable convergence strategies.

**Note on Java integers:** interval interpretation must respect types and overflow. The snippet above only counts from `0` to `3` so no overflow occurs; never blindly apply mathematical integer reasoning to arbitrary `int` loops.

## 7. Branches, Joins, and Path Conditions Govern Precision

A path on the CFG can be graph-connected yet **infeasible** due to variable values. Consider:

~~~java
static int lengthIfPresent(String input) {
    boolean present = input != null;
    if (present) {
        return input.length();
    }
    return 0;
}
~~~

On the `present == true` branch, `input` is definitely non-`null`. A sufficiently precise analyzer tracking `present ↔ (input != null)` will not report an NPE at `input.length()`.

Yet a domain that **does not store relationships between two variables** may record separately:

~~~text
input   = MAYBE_NULL
present = TRUE_OR_FALSE
~~~

After taking the `present == true` branch, if the tool fails to link that fact to `input`, `input` remains modeled as `MAYBE_NULL`. The result is a potential **false positive**.

In the `lastValid` example, complex relational tracking is unnecessary: `chosen = candidate` sits directly inside the `candidate != null` branch. Even so, if a tool merges states too early or skips condition refinement, it can still over-report.

Common sensitivity levels:

| Analysis mode | What info it retains | Trade-off |
| --- | --- | --- |
| Path-insensitive | Shared facts at a node | Faster, may over-report |
| Branch-sensitive | Refines facts on `true`/`false` edges | More accurate for condition checks |
| Path-sensitive | Keeps some conditions per execution path | State count grows easily |
| Context-sensitive | Distinguishes calling contexts of the same method | Adds interprocedural analysis cost |
| Object/alias-sensitive | Distinguishes objects or reference aliasing | Requires heap and points-to models |

More detailed models are not always better: tools must balance cost, coverage, and precision on real projects.

## 8. Comparing Three Kinds of Questions on the Same Example

Reusing `lastValid`:

| Analysis | Fact at `return chosen.trim()` | What can be concluded |
| --- | --- | --- |
| **Reaching definitions (may)** | `{D0, D1}` | `chosen`'s value can come from initialization or loop assignment |
| **Nullness** | `NON_NULL` | Receiver `chosen` is non-null under the stated assumptions |
| **Constant propagation** | `UNKNOWN` or equivalent abstract value | Exact returned string is unknown from signature and arbitrary input |
| **Liveness (backward)** | `chosen` live before `trim()` | Current value of `chosen` is still read at `U` |
| **Taint analysis**, if applicable | Depends on whether `names` data is marked and branch `D1` is taken | Result may be influenced by external data if a non-null element is picked |

A taint analysis needs definitions of **sources**, **propagation rules**, and **sinks** to speak about security risk. That a string can come from `names` does not automatically imply SQL injection: only when data reaches a sensitive operation unsafely and matching rules are configured is a warning warranted.

### Reaching Definitions Does Not Replace Resource Checking

If a variable holds a resource such as `InputStream`, knowing which assignment reaches `return` does not tell whether the resource was closed. You must also track `OPEN/CLOSED/MAYBE_OPEN` states, `throw` paths, `close()` calls, and potentially aliases.

In Java code, this is especially important with `try-with-resources`, loops with `break`/`continue`, or calls that can throw exceptions.

## 9. From Java Source to Bytecode: What Affects Results?

A tool checking `.java` files can build an AST and then a CFG. A tool analyzing `.class` files builds a CFG from JVM instructions, jump targets, and exception handler info. Both can apply similar fact domains yet differ in:

- **Unit of definition:** one source assignment may lower into multiple bytecode operations; local variables may map to slots or IR/SSA values.
- **Type and call info:** bytecode retains JVM types and method references; generics, debug metadata, and source details may live in extra attributes or be stripped.
- **Exceptions:** list accesses and library calls can have abnormal exit edges; normal-path-only analysis has narrower conclusions.
- **Library models:** missing models for `List.get`, nullness annotations, or framework methods can reduce inference precision.
- **Warning mapping:** source line/column info helps IDEs highlight the exact use site; bytecode may lack fine-grained source locations without suitable metadata.

In `lastValid`, concluding "`chosen` is non-null when calling `trim()`" pertains to normal execution paths of the shown method. It does not mean every caller or concurrent `List` state has been analyzed.

## 10. How to Verify a Data-Flow Warning Yourself in IDE or CI

Suppose the IDE warns at a line using a variable. Workflow for reading results:

1. **Identify the use:** which statement reads the variable or passes data to a sink?
2. **Identify definition sites:** all assignments that can reach the use, including before loops and in `else` branches.
3. **Draw or trace the CFG:** find branch joins, loop headers, back edges, `break`, `continue`, `return`, and exception edges if applicable.
4. **Track `IN/OUT` facts:** after each assignment, how did the value/state change? At join points, does merging retain all possibilities?
5. **Check whether loops reached stability:** assignments inside loops may execute 0 times or many times; do not mistake the first pass for full behavior.
6. **Check feasibility of the failing path:** can the suspect state reach the use along one control path, or is it an artifact of overly coarse merging?
7. **Fix and verify:** change logic to eliminate the risk, re-run analysis and tests; if it is a false positive, record clear evidence before selectively suppressing.

When IDE and CI results differ, check classpath, JDK version, source/bytecode artifacts, tool versions, rulesets, and library models. **Zero findings** also does not prove a program is definitely bug-free: coverage depends on assumptions, paths, and analysis rules.

## 11. Common Reasoning Pitfalls to Avoid

| Misconception | Proper check |
| --- | --- |
| "There is an assignment in `if`, so the variable definitely receives that value." | Check whether the `false` branch can bypass the assignment. |
| "Variable is assigned inside a loop, so initial value cannot reach method end." | The loop might execute 0 times or the assigning branch may not be taken. |
| "Definition set has two elements means the variable has exactly two values." | Definition sets only track **assignment sites**; each site can produce many values. |
| "An edge exists in the CFG means that path can execute." | Data conditions can make a sequence of edges infeasible. |
| "Join is always set union." | Merging depends on domain and *may/must* kind; nullness has its own operator. |
| "Worklist ran two passes means the Java loop runs twice." | **Analyzer** fact-computation passes differ from **program** runtime iterations. |
| "Nullness proved non-null means all values are known." | Non-null only answers one narrow property. |
| "No warnings means no bugs." | The tool may lack paths, models, or corresponding rules. |

## 12. Self-Check Exercises with Answers

### Exercise 1: Assignment After Branching

~~~java
int x = 1;        // D0
if (flag) {
    x = 2;        // D1
}
x = 3;            // D2
print(x);         // U
~~~

**Question:** What are the reaching definitions of `x` at `U`?

**Answer:** `{D2}`. Both `D0` and `D1` are overwritten by `D2` on every path to `U`. The concrete value at `U` is `3`.

### Exercise 2: Assignments in Both Branches

~~~java
String s = null;  // D0
if (flag) {
    s = "A";      // D1
} else {
    s = "B";      // D2
}
s.length();
~~~

**Question:** Is there a null dereference risk at the end?

**Answer:** Under normal flow, no. Although `s` starts as `null`, both branches assign non-null literals. At the use point, reaching definitions is `{D1, D2}` and nullness is `NON_NULL`.

### Exercise 3: Loop That May Not Execute

~~~java
int result = 7;   // D0
while (n > 0) {
    result = 9;    // D1
    n--;
}
print(result);
~~~

**Question:** Can `D0` reach `print`? Why?

**Answer:** Yes. If `n <= 0` initially, the loop never runs and `result` stays `7`. If `n > 0`, `D1` can reach `print`. The reaching definitions set at the use is `{D0, D1}` under normal input assumptions.

### Exercise 4: Assignment in One Branch Inside a Loop

~~~java
String last = "none";   // D0
for (String item : items) {
    if (item != null) {
        last = item;    // D1
    }
}
return last.trim();
~~~

**Question:** What are two independent conclusions at `return`?

**Answer:** Reaching definitions can be `{D0, D1}` because the loop may never assign a new value. Nullness of `last` remains `NON_NULL` because `D0` is a string literal and `D1` only runs when `item != null`. Assumes normal completion flow and `items` suitable for iteration.

### Exercise 5: How Long Must the Analysis Iterate?

**Question:** If the fact set at the loop header is `{D0, D1}` and another recomputation pass still produces `{D0, D1}`, does the analyzer now know how many times the Java loop executes?

**Answer:** No. It has only reached a **fixed point** in the active definition-set domain. The conclusion is that the analysis has no new facts left to propagate, not that it knows the actual iteration count.

## 13. Key Takeaways

**Assignments** create new definitions and can eliminate old ones. **Branching** causes multiple definition sets or states to meet at join points. **Loops** carry facts across back edges, forcing analysis to recompute until a fixed point or apply suitable convergence mechanisms.

By tracking both **definition provenance** and **value properties** on the CFG, we can explain why an assignment still affects—or no longer affects—a point of use, why a dereference can be safe, and why tools can emit spurious warnings. This is the core practical skill for reading Java static analysis results and verifying bug and security rules in the IDE, build, and CI.
