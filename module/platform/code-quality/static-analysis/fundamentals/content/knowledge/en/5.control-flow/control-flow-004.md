# Representing Loops, Back Edges, `break`, and `continue`

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we learn how to perform static analysis on Java source code and bytecode to detect bugs, security risks, and code quality issues. A core part of that work is understanding the **control-flow graph** (*CFG*): the tool needs to know, after a given statement, **which statements the program can transfer to next**.

Loops introduce **cycles** into the CFG; `break` and `continue` create control transfers that differ from sequential paths. If these edges are constructed incorrectly, a tool can reach wrong conclusions about whether a line is reachable, variable values at a point, resource-closing paths, or unchecked data.

This lesson in the **Control Flow** chapter focuses on how to represent `while`, `do-while`, `for`, `for-each`, **back edges**, `break`, `continue`, and their impact on Java analysis.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Point out **basic blocks**, condition-check nodes, loop entry/exit edges, and back edges of a CFG.
2. Draw accurate CFGs for the four common Java loop forms.
3. Determine the exact target of `break` and `continue`, including cases with **labels** and nested loops.
4. Distinguish **cycle-forming edges**, **back edges under dominance**, and **actually feasible execution paths**.
5. Explain why data-flow analysis must iterate to a fixed point, how loops affect warnings, and how to verify a result from IDE/build/CI.

## 2. Components of a CFG with Loops

A CFG is a directed graph `G = (V, E)`: each node is typically an instruction or a **basic block** (a block of instructions executed sequentially in the model), and each edge represents a possible **control transfer** from one node to another.

A conditional loop typically contains:

| Component | Role |
| --- | --- |
| **Entry / preheader** | Path leading into the loop, sometimes containing initialization instructions |
| **Header (H)** | Entry point of the loop, usually checking the condition or gathering incoming flows |
| **Body (B)** | Blocks executed during one iteration |
| **Latch (L)** | Final block on a path returning to the header; a loop can have multiple latches |
| **Back edge** | Edge returning to the header under a specific graph-analysis criterion |
| **Exit / follow block (X)** | Where control goes when exiting the loop normally or via `break` |

**Not every loop has a single dedicated block for each role.** The compiler, IR, and CFG granularity determine how blocks are split. For example, the condition and update can sit in separate blocks; multiple `continue` branches may jump to different points before the header.

Visualize the simple skeleton of `while`:

```mermaid
flowchart TD
    E["Entry"] --> H{"H: condition?"}
    H -->|true| B["B: loop body"]
    B -->|"back"| H
    H -->|false| X["X: after loop"]
```

Because the path `H → B → H` exists, the CFG has a **cycle**. Representing cycles is necessary: the same statement can execute 0, 1, or many times when the program runs.

## 3. Running Java Example: `for`, `break`, and `continue`

Consider a method summing **positive odd values** until encountering a negative element:

```java
static int sumOddUntilNegative(int[] values) {
    int sum = 0;

    for (int i = 0; i < values.length; i++) {
        int value = values[i];

        if (value < 0) {
            break;
        }
        if (value % 2 == 0) {
            continue;
        }

        sum += value;
    }

    return sum;
}
```

Assume `values` is non-`null`. Meaning of the branches:

- Negative element: **`break`** terminates the loop; subsequent elements are not inspected.
- Non-negative even element: **`continue`** skips adding in the current iteration, then executes `i++` before checking the loop condition for the next iteration.
- Positive odd element: adds to `sum`, executes `i++`, then checks the condition.
- `i >= values.length`: the `for` condition is false, exiting the loop normally.

### 3.1. Simplified CFG of the Example

```mermaid
flowchart TD
    E["E: sum = 0; i = 0"] --> H{"H: i < values.length?"}
    H -->|false| X["X: return sum"]
    H -->|true| R["R: value = values[i]"]
    R --> N{"N: value < 0?"}
    N -->|"true: break"| X
    N -->|false| C{"C: value % 2 == 0?"}
    C -->|"true: continue"| U["U: i++"]
    C -->|false| A["A: sum += value"]
    A --> U
    U -->|"back edge"| H
```

Here, the blocks `E`, `H`, `R`, `N`, `C`, `U`, `A`, `X` are **illustrative labels**, not fixed block names used by every analyzer.

Key takeaways from the diagram:

1. Edge `N → X` represents **`break`**, bypassing `U`, so `i++` of the `for` loop is not executed once `break` is taken.
2. Edge `C → U` represents **`continue`**; it skips `A` but **does not skip `i++`**.
3. Edge `U → H` is the canonical back edge, closing the loop cycle.
4. Edge `H → X` is the **normal exit** path when the condition is false.

### 3.2. Checking Against an Execution Trace

With `values = {4, 3, 2, -1, 7}`:

| `i` | `value` | Branch Taken | `sum` After Iteration | Next Step |
| ---: | ---: | --- | ---: | --- |
| 0 | 4 | `continue` because even | 0 | `i++`, check `H` |
| 1 | 3 | Add `3` | 3 | `i++`, check `H` |
| 2 | 2 | `continue` because even | 3 | `i++`, check `H` |
| 3 | -1 | `break` | 3 | Go straight to `return sum` |
| 4 | 7 | Not reached | — | — |

The returned result is **3**. A properly constructed CFG must allow the corresponding path; it can also contain **other paths** for different input arrays.

## 4. Representing Each Java Loop Form

### 4.1. `while`: Pre-Test, Body Can Run 0 Times

```java
int i = 0;
while (i < limit) {
    process(i);
    i++;
}
```

Normal paths:

```text
Entry → i = 0 → H: i < limit?
                ├─ false → Exit
                └─ true  → Body: process(i); i++
                                      │
                                      └────→ H
```

In the text diagram, the actual back path goes from `i++` back to **H**. If `limit <= 0`, the body never runs. If the body contains `continue`, its target is **the condition-check point H** (excluding mandatory cleanup steps such as `finally`).

### 4.2. `do-while`: Body Runs Before the Check

```java
int attempts = 0;
do {
    attempts++;
} while (attempts < 3);
```

```mermaid
flowchart TD
    E["Entry"] --> B["B: attempts++"]
    B --> H{"H: attempts < 3?"}
    H -->|true| B
    H -->|false| X["Exit"]
```

When control enters the loop, **the body executes at least once**, unless an abrupt control transfer occurs inside the body before reaching the condition. `continue` in `do-while` transfers to **the condition check at the end**, not directly back to the top of the body.

### 4.3. `for`: Dedicated Update Step

```java
for (int i = 0; i < limit; i++) {
    process(i);
}
```

The normal path is:

```text
Initialization → H: condition?
                 ├─ false → Exit
                 └─ true  → Body → Update → H
```

**The target of `continue` is the `Update` section** (if present), followed by the condition check. This is the most common mistake when rewriting a `for` loop as a `while` loop.

A `for (;;)` loop can omit initialization, condition, and update. Without a condition, the loop's normal-flow model has no `false` edge to exit; only `break`, `return`, `throw`, or similar effects can transfer control out (if present).

### 4.4. Enhanced `for` / `for-each`

```java
for (String name : names) {
    if (name.isBlank()) {
        continue;
    }
    consume(name);
}
```

In terms of control flow, there is a **check for next element** step, a **fetch element** step, and the body. For `Iterable`, the compiler can use `Iterator.hasNext()` and `Iterator.next()`; for arrays, it can use an index. `continue` transfers to obtaining the next iteration. The type of `names` and compilation details affect bytecode structure; if `names == null`, for instance, it can throw `NullPointerException` before iterating.

### 4.5. Control-Transfer Target Table

| Loop Form | On Start | Where Does `continue` Go? | Where Does `break` Go? |
| --- | --- | --- | --- |
| `while (condition)` | Check `condition` | Check `condition` | After loop |
| `do { ... } while (condition)` | Execute body | Check `condition` at end | After loop |
| `for (init; condition; update)` | `init`, then `condition` | `update`, then `condition` | After loop, skipping `update` |
| `for (T x : iterable)` | Prepare iterable/array | Prepare/check next element | After loop |

The table describes **normal control transfers**. When `try`/`finally` or exceptions are involved, the full CFG must add the corresponding steps.

## 5. Back Edges and Natural Loops

In CFG analysis, **a back edge must not be defined merely as “an arrow drawn pointing upward on the screen.”** The geometric position of a node has no semantic meaning.

### 5.1. Dominance Relation

In a CFG with an entry, node `D` **dominates** node `N` when **every path from entry to N passes through D**. Every reachable node dominates itself.

In a CFG with standard structured loops, an edge `L → H` is called a **back edge under the dominator criterion** when:

- `H` is the target of the edge.
- `H` dominates `L`.

In the `sumOddUntilNegative` CFG example, `H` dominates `U`: to reach `U`, every path from entry must pass through `H`. Thus `U → H` is a back edge.

**Terminology note:** In DFS traversal, there is also an edge type called a *back edge* based on ancestor relationships in the DFS tree. The two definitions serve different purposes; when studying natural-loop identification algorithms, clarify whether the **dominator** criterion is being used.

### 5.2. Natural Loops

Given a back edge `L → H`, the corresponding **natural loop** consists of:

1. `H` and `L`.
2. Nodes that can reach `L` backward along predecessor edges **without passing through H**.

A simple collection algorithm can be used:

```text
loop = {H, L}
worklist = [L]
while worklist is not empty:
    n = pop a node from worklist
    for each predecessor p of n:
        if p is not in loop:
            add p to loop
            if p != H: add p to worklist
```

In the example CFG, the loop contains `H`, `R`, `N`, `C`, `A`, `U` (given the current edges and block partitioning). `E` is pre-loop initialization; `X` is the exit target and does not belong to this natural loop.

### 5.3. Not Every Loop-Related Edge Is a Back Edge

- Edge `H → R` enters **the body** when the condition is true.
- Edge `C → U` from `continue` goes to the update step; it belongs to the loop's paths, yet is **not** the back edge `U → H`.
- Edge `N → X` from `break` exits the loop.
- Edge `U → H` closes the cycle and is a back edge under the dominator criterion.

A loop can have multiple back edges; *irreducible* CFGs or complex bytecode might not decompose cleanly into simple natural loops. For normally structured Java source code, the header/dominator concept remains very useful.

## 6. `break`: Exiting the Enclosing Construct

An **unlabeled** `break` inside a loop terminates the **nearest enclosing loop**, then resumes at the statement after that loop. Inside a `switch`, an unlabeled `break` terminates the nearest matching `switch`; it does not always exit an enclosing outer loop.

### 6.1. Two Nested Loops

```java
static int firstRowContainingZero(int[][] grid) {
    int foundRow = -1;

    outer:
    for (int row = 0; row < grid.length; row++) {
        for (int col = 0; col < grid[row].length; col++) {
            if (grid[row][col] == 0) {
                foundRow = row;
                break outer;
            }
        }
    }

    return foundRow;
}
```

Assume `grid` and accessed rows are non-`null`. Upon encountering `0`, **`break outer`** exits **both loops** because the `outer` label is attached to the outer loop. Changing it to `break;` terminates only the `col` loop; the `row` loop can still continue with the next row.

A label-aware CFG must represent an edge from the block containing `break outer` to **the block after the outer loop**, without routing to the update of `row` or `col`. If there are `finally` blocks that must execute upon exit, they lie along this control-transfer path.

### 6.2. `break` in `switch` Differs from `break` in a Loop

```java
for (int code : codes) {
    switch (code) {
        case 0:
            break; // Only terminates this switch.
        default:
            handle(code);
    }
    afterSwitch();
}
```

When `code == 0`, `afterSwitch()` **still runs**. Drawing a `break` edge from `case 0` out of the entire `for` loop would make the CFG wrong. The example uses a traditional `switch` statement; `switch` expressions have their own value-yielding semantics.

## 7. `continue`: Ending the Current Iteration and Moving to the Next

`continue` **does not terminate the loop**. It skips the rest of the body for the current iteration and jumps to the next step appropriate for the loop type.

### 7.1. Why Does `continue` in `for` Still Execute the Update?

Consider:

```java
for (int i = 0; i < 5; i++) {
    if (i == 2) {
        continue;
    }
    System.out.println(i);
}
```

Output printed: `0`, `1`, `3`, `4`. At `i == 2`, the `continue` edge goes to **`i++`**, then back to the condition `i < 5`. It does not get stuck at `i == 2`.

### 7.2. Bug When Converting `for` to `while`

The following `while` snippet can loop infinitely:

```java
int i = 0;
while (i < values.length) {
    if (values[i] == 0) {
        continue; // i does not change.
    }
    i++;
}
```

If `values[0] == 0`, the `continue` branch returns to the condition, `i` remains 0, and the condition stays true. That is a cycle **with no progress of the loop-control variable**.

One fix is to update the index **before** a possible `continue`:

```java
int i = 0;
int sum = 0;
while (i < values.length) {
    int value = values[i++];
    if (value == 0) {
        continue;
    }
    sum += value;
}
```

The example assumes `values` is a valid array; the result can overflow `int` for large inputs. Regarding the CFG, incrementing `i` in `values[i++]` occurs **before the `continue` branch**, so every iteration that fetches an element advances the index.

One cannot always conclude a loop terminates merely by seeing `i++`; conditions, overflow, values modified by other threads, and call side effects must all be checked.

### 7.3. Labeled `continue` in Nested Loops

```java
outer:
for (int row = 0; row < grid.length; row++) {
    for (int col = 0; col < grid[row].length; col++) {
        if (grid[row][col] < 0) {
            continue outer;
        }
        total += grid[row][col];
    }
}
```

`continue outer` ends the current `row` iteration, **skips the rest of the `col` loop**, and transfers to the `row++` update step of the outer loop. It does **not** merely start the next `col` iteration.

In Java, the target of a labeled `continue` must be a labeled **loop statement**; `continue` cannot be used to jump to an arbitrary non-loop block.

## 8. Exceptions, `finally`, and Other Exits

A simple CFG only shows `true`/`false` edges and normal control transfers. Java also has **abrupt completion** via `break`, `continue`, `return`, and `throw`.

When `break` or `continue` transfers out of a `try` section with `finally`, Java executes the required `finally` blocks **before completing the control transfer**:

```java
int count = 0;

for (int i = 0; i < 3; i++) {
    try {
        if (i == 1) {
            continue;
        }
        count++;
    } finally {
        System.out.println("cleanup: " + i);
    }
}
```

Along normal execution, `cleanup: 0`, `cleanup: 1`, `cleanup: 2` are all printed, and `count == 2`. `continue` at `i == 1` **does not skip `finally`**. Only after `finally` does the `for` loop's `i++` step occur.

If `finally` itself throws an exception or completes abruptly, the pending `break`/`continue` path can be replaced by that completion. The same rule applies to releasing resources in `try-with-resources`: closing resources when leaving scope must be reflected in the model.

In a detailed CFG, tools can create:

- **Normal** edges for conditions, updates, `break`, and `continue`.
- **Exceptional** edges from instructions that can throw exceptions to handlers or abnormal exit paths.
- Blocks or edges representing `finally`/cleanup.

Missing exceptional edges can lead to wrong conclusions such as “the resource is always closed” or “this instruction definitely executes.”

## 9. How Do Loops Complicate Data-Flow Analysis?

Static analysis often must compute which state **may** or **must** hold at each CFG point. Loops create cycles, so the result at the header depends on both:

1. **Incoming state from before the loop**.
2. **State returning from previous iterations** via back edges.

For a simple **forward analysis**:

```text
IN[H] = JOIN(OUT[preheader], OUT[back-edge sources to H])
OUT[B] = transfer_B(IN[B])
```

`JOIN` depends on the problem type: it may be union for “may happen” facts, or intersection for “must hold on all paths” facts. A **worklist** algorithm revisits affected blocks until state stops changing (*fixed point*).

### 9.1. Example: Values Reachable After Multiple Iterations

```java
int counter = 0;
while (counter < limit) {
    counter++;
}
use(counter);
```

At the header, `counter` can be `0` on the first pass or an incremented value from previous iterations. You cannot analyze the header as if it ran only once. An **interval analysis** may try to infer bounds for `counter`; infinite abstract domains may need techniques like **widening** to guarantee convergence.

A tool aiming to prove **termination** must additionally examine progress conditions, numeric domains, side effects, and computation bounds; having a back edge does not by itself prove the program loops infinitely.

### 9.2. A Loop Can Run 0 Iterations

For pre-test `while` or `for` loops, the state after the loop must account for the path where **the body runs zero times**. Example:

```java
int result = -1;
for (int value : values) {
    result = value;
    break;
}
System.out.println(result);
```

If the array is empty, `result` stays `-1`. If non-empty, `result` is the first element. A sound analysis must preserve both possibilities, unless a precondition proves the array always has elements.

### 9.3. Impact of `break` and `continue` on Analysis Results

| Phenomenon | Consequence for CFG / Data Flow | Example Warning Type |
| --- | --- | --- |
| `break` exits directly | Adds a path to the post-loop block, possibly skipping updates | Variable/resource has unexpected state after loop |
| `continue` skips rest of body | An assignment or check may not run | Value not normalized or checked on all paths |
| `continue` in `for` passes through `update` | Loop progress step still executes | Eliminates false warnings about non-incrementing counter |
| `continue` in `while` skips increment at end of body | Creates cycle that does not change condition | Risk of non-advancing loop |
| Exceptional branch inside body | Can exit before `update` or normal `return` | Unclosed resource, `finally` path, exception handling |
| Multiple back edges / latches | Multiple states returning to header must be merged | Nullness, reaching definitions, taint, and intervals |

Real-world tools can use different ASTs, bytecodes, and intermediate representations (IR); not every rule performs full path-sensitive and heap-state analysis.

## 10. Step-by-Step Guide to Building an Accurate CFG

When encountering code with loops, build the CFG in order:

1. **Identify entry and exit points.** Record both `return` and `throw` where needed.
2. **Partition basic blocks.** Start new blocks at branch conditions, jump targets, or points after instructions that can alter control flow.
3. **Separate the three parts of `for`.** Distinguish `init`, `condition`, `update`; do not connect `continue` directly to `condition` when `update` exists.
4. **Add branch edges.** For `if`, `switch`, loops, and join points.
5. **Resolve `break` and `continue` by target construct.** Check the nearest loop and labels; distinguish `switch`.
6. **Add exceptional/`finally` paths** if analyzing resources, bugs, or security requiring abnormal exits.
7. **Find dominators and back edges.** Identify headers, latches, and natural loops when structural loop analysis is needed.
8. **Test the diagram with a few execution traces.** Use inputs for 0 iterations, multiple iterations, early `break`, `continue`, and nested loops.

A very useful check: **every `break`/`continue` statement must have a target defined accurately per Java**, even if the actual path passes through cleanup steps before reaching the final block.

## 11. Reading Results from Java Analysis Tools

In an IDE, build, or CI, warnings such as “potential infinite loop”, “resource may not be closed”, “unreachable statement”, or “possible null dereference” can depend on how the tool builds its CFG and merges state at the header.

When inspecting a loop-related warning:

- **Check CFG paths:** Is there an update edge from `continue`? Does `break` point properly outside? Are branches after `switch` wired correctly?
- **Check sources and value domains:** Which variables does the exit condition depend on? Can variables change via calls, aliases, shared state, or callbacks?
- **Check scan scope and semantics:** Is the rule analyzing source or bytecode? Are the classpath, library models, `finally`, and exception flows configured properly?
- **Distinguish conclusion types:** A CFG cycle is a necessary condition to model a normal loop; it is **not sufficient** to assert that the program loops infinitely.
- **Verify with tests when appropriate:** Include boundary inputs, empty arrays, early `break`, and `continue` paths; profilers or runtime observations can provide additional evidence for performance.

**False positives** can arise when the analyzer does not know which condition guarantees loop termination or merges infeasible paths. **False negatives** can arise when dynamic call models or exceptional edges are missing, or modules are skipped. A report with **0 warnings** does not by itself prove every path was checked.

## 12. Self-Check Exercises

Consider:

```java
static int countBeforeNegative(int[] values) {
    int count = 0;

    for (int i = 0; i < values.length; i++) {
        if (values[i] < 0) {
            break;
        }
        if (values[i] == 0) {
            continue;
        }
        count++;
    }
    return count;
}
```

Assume `values` is non-`null`.

**Questions:**

1. Assign labels `H`, `B`, `U`, `X` to the condition check `i < values.length`, loop body, `i++`, and `return count`.
2. Draw edges from `break` and from `continue`. Which edge is a back edge if using the dominator criterion?
3. For `values = {0, 2, -1, 5}`, what is the result? Is the value `5` processed?
4. For `values = {}`, does the loop body execute?
5. If converting the code to `while` and placing `i++` at the end of the body, what risk does keeping `continue` as-is introduce?
6. If `try`/`finally` wraps the `values[i]` check, does `continue` skip `finally`?

**Answers and explanations:**

1. `H` checks the condition; `B` contains the two conditional branches and `count++`; `U` is `i++`; `X` is the return statement after the loop.
2. `break → X`; `continue → U`; `U → H` is a back edge in the simplified CFG because `H` dominates `U`.
3. Result **1**: `0` is skipped, `2` increments `count` to 1, `-1` triggers `break`; `5` is not processed.
4. No; the condition `i < 0` is false on the first check.
5. If `continue` precedes `i++`, the index can stall on element `0`, causing a non-advancing loop.
6. No. When control transfers out of the `try` block, the relevant `finally` block executes before continuing the control transfer; if `finally` completes abruptly, the path can change.

### Extension Exercise: Nested Loops

Given:

```java
outer:
for (int r = 0; r < grid.length; r++) {
    for (int c = 0; c < grid[r].length; c++) {
        if (grid[r][c] < 0) {
            continue outer;
        }
        if (grid[r][c] == 0) {
            break;
        }
        use(grid[r][c]);
    }
}
```

Describe the target of the two jump statements:

- `continue outer` goes to **the `r++` update step** of the outer loop, skipping the entire remainder of the current row.
- An unlabeled `break` only exits the `c` loop, then proceeds to **the `r++` update step** of the outer loop.

Although both paths sometimes reach `r++`, **their meanings differ**: `continue outer` directly targets the outer loop, whereas `break` terminates the inner loop. If there were code after the `c` loop still inside the `r` loop body, `break` would run that code while `continue outer` would skip it. If `finally` is present, cleanup paths must also be accounted for before jumping to the target.

## 13. Key Takeaways

- Loops are represented by **a header, a body, back edges, and one or more exit paths**; the body of `while`/`for` may execute zero times.
- In **`for`**, `continue` goes through **the update step**; in **`while`**, it returns to **the condition check**; in **`do-while`**, it goes to **the end-of-loop condition**.
- **`break`** terminates the nearest matching loop or `switch` construct; **labels** can change the control-transfer target in nested loops.
- **Back edges** are typically defined using **dominance**, not diagram layout. `break` and `continue` edges are not automatically back edges.
- Data flow across loops must account for **0 or more iterations**, state returning to the header, exceptions, and `finally`; algorithms typically iterate to a **fixed point**.
- Reading Java loop warnings requires checking jump targets, exit conditions, analysis scope, and actual data before concluding whether a bug exists.
