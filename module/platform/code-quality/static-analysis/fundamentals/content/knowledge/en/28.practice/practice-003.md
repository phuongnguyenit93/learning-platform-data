# Tracing Reaching Definitions, Liveness, and Constants Across Branches and Loops

## Learning Objectives

Dataflow analysis typically has to answer three distinct questions: **which value could have been assigned most recently before a use**, **which variables might still be used in the future**, and **which expressions are guaranteed to hold a constant value on every path**. These three questions correspond to reaching definitions, liveness analysis, and constant propagation.

These analyses seem simple in straight-line code, yet become interesting when branches and loops are present. At merge points, the analyzer must combine information from multiple predecessors. With loops, information from the end of the body flows back to the start of the loop; the result on one pass can change when the next pass is considered. The analyzer must iterate the transfer function until it reaches a **fixed point**.

This lesson belongs to the **Comprehensive Practice** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. It serves as a workbook for building CFGs, constructing IN/OUT tables, computing GEN/KILL or USE/DEF sets, tracing each iteration of a worklist, and verifying results with Java. The examples are intentionally small so they can be calculated by hand, yet the same principles apply in real compilers, IDEs, and static analyzers.

After this lesson, you will be able to:

- Build simple CFGs for Java with `if`, `else`, `while`, `break`, and merge points.
- Compute reaching definitions using GEN/KILL sets and union at predecessors.
- Compute liveness using USE/DEF sets and union at successors.
- Trace constant propagation across branches with the same or different values.
- Distinguish **may** from **must** analyses, and unknown information from non-constant values.
- Iterate loops to a fixed point and explain why a single pass is insufficient.
- Detect dead stores, definitions that can reach a use, and variables that may be used in the future.
- Understand the limitation of set-based merging: path correlation can be lost when merging branches.
- Verify results using fixtures, data tables, and controlled code changes.

## 1. Three Questions, Three Analyses

Consider the Java snippet:

```java
int price = 100;
int discount = 10;

if (member) {
    discount = 20;
}

int payable = price - discount;
print(payable);
```

At the line computing `payable`, we want to know:

1. **Reaching definitions:** which assignments could provide the values for `price` and `discount`?
2. **Liveness:** before this statement, which variables might still be used later?
3. **Constant propagation:** are `price`, `discount`, or `payable` guaranteed to be constants?

Each analysis maintains a different kind of information:

| Analysis | Information tracked | Typical question |
| --- | --- | --- |
| Reaching definitions | Set of definitions that can reach the current point | Which assignment could the value here come from? |
| Liveness | Set of variables that may be used before being overwritten | If this assignment is removed, could a needed value be lost? |
| Constant propagation | Guaranteed constant value or non-constant state | Can the expression be safely replaced by a constant? |

All three are dataflow analyses on a CFG, yet they differ in propagation direction, join operation, and interpretation of results.

### 1.1. Terms to Distinguish

In this lesson:

- **Definition** is an assignment creating a new value for a variable, e.g., `d1: x = 3`.
- **Use** is a site reading a value, e.g., `print(x)` or `y = x + 1`.
- **Node/block** is a point or block of statements in the CFG.
- **Predecessor** is a node with an edge entering the current node.
- **Successor** is a node with an outgoing edge from the current node.
- **IN[B]** is the information immediately before block B.
- **OUT[B]** is the information immediately after block B.
- **Transfer function** transforms information across a block.
- **Join/merge** combines information at a point where multiple paths meet.
- **Fixed point** is a state where one more update round produces no change in results.

In reaching definitions, a definition is the label of the assignment, not the runtime value. `d1: x=1` and `d2: x=1` are still two different definitions even though both write the value `1`.

## 2. Preparation: Build the CFG Before Computing

Do not start by staring at the whole method and guessing IN/OUT sets. Partition the code into basic blocks and draw control edges.

A basic block has one entry point, one exit point, no branches entering mid-block, and no branches leaving mid-block. In exercises, we often group sequential statements into one block if we do not need per-statement analysis.

Example:

```java
int x = 1;
int y = 2;

if (flag) {
    x = y + 1;
} else {
    y = x + 2;
}

int z = x + y;
```

This can be partitioned into:

- B0: the two initial assignments.
- B1: the `flag` condition.
- B2: then branch, reassigning `x`.
- B3: else branch, reassigning `y`.
- B4: merge point and assignment of `z`.

Diagram:

```mermaid
flowchart TD
    B0["B0: x=1; y=2"] --> B1{"B1: flag?"}
    B1 -->|true| B2["B2: x=y+1"]
    B1 -->|false| B3["B3: y=x+2"]
    B2 --> B4["B4: z=x+y"]
    B3 --> B4
```

### 2.1. Labeling Definitions

Assign a distinct label to each assignment:

```text
d1: x = 1
d2: y = 2
d3: x = y + 1
d4: y = x + 2
d5: z = x + y
```

If the same statement executes multiple times in a loop, we still treat it as **one static definition** that can occur across multiple executions. Reaching definitions tracks definition sites in the program, not new labels per runtime iteration.

### 2.2. Choosing the Right Block Granularity

- If you need to know which definitions reach a specific statement, split the block at that statement.
- If you need USE/DEF for a whole sequential stretch, you can keep it as one block.
- Separate nodes for the loop condition, branch body, update, and merge point so back edges are clearly visible.
- Do not place statements after `return` or `throw` onto an assumed reachable path.

## 3. General Dataflow Framework

Every dataflow problem has five components:

1. **Domain:** kind of information propagated, such as a set of definitions or a set of variables.
2. **Direction:** forward or backward.
3. **Boundary condition:** information at entry/exit.
4. **Join operator:** how information from multiple predecessors/successors is combined.
5. **Transfer function:** how a block transforms information.

| Analysis | Direction | Merge | Goal |
| --- | --- | --- | --- |
| Reaching definitions | Forward | Union at predecessors | Definitions that may reach |
| Liveness | Backward | Union at successors | Variables that may still be live |
| Constant propagation | Forward | Join on constant lattice | Common constant value on all paths |

### 3.1. Forward and Backward

- **Forward:** information flows in execution order, from entry toward exit. Reaching definitions and constant propagation are examples.
- **Backward:** information flows against execution order, from uses/exit back toward earlier statements. Liveness is an example.

Direction of information flow does not mean reading direction in a file. It is determined by the data relationship the analysis computes.

### 3.2. May and Must Analysis

- **May analysis:** a property holds if there is at least one path making it true. Reaching definitions is a may analysis: a definition can reach a node along some path. Liveness is also a may analysis: a variable might be used in the future on at least one path.
- **Must analysis:** a property must be guaranteed on all paths considered. Constant propagation concludes a variable is a constant `c` only when all reachable paths yield the same `c`.

This is an important distinction: reaching definitions and liveness typically use union to preserve all possibilities; constant propagation must lose constant status when branches disagree.

## 4. Reaching Definitions: Definitions and Equations

A definition `d` **reaches** block B if there exists a path from `d` to B along which no other definition overwrites the same variable.

For each block B, define:

- `GEN[B]`: set of definitions generated in B that can still be the most recent definition at the end of B.
- `KILL[B]`: set of other definitions overwritten by an assignment in B.
- `IN[B]`: set of definitions that can reach the start of B.
- `OUT[B]`: set of definitions that can reach the end of B.

Equations:

\[
IN[B] = \bigcup_{P \in pred(B)} OUT[P]
\]

\[
OUT[B] = GEN[B] \cup (IN[B] - KILL[B])
\]

At an entry with no predecessors, set the boundary according to initial definitions to model. In an example where the first assignments lie inside B0, we can set `IN[B0] = ∅`.

### 4.1. How to Compute GEN and KILL in a Block

Suppose a block is:

```java
x = 1;  // d1
y = 2;  // d2
x = 3;  // d3
```

At the end of the block:
- `d1` is no longer the latest definition of `x` because `d3` overwrites `x`.
- `d2` is still the latest definition of `y`.
- `d3` is the final definition of `x`.

Hence:

```text
GEN[B]  = {d2, d3}
KILL[B] = {all other definitions of x or y in the universe}
```

A safe way to compute them is to scan statements in order, updating the latest definition per variable. GEN retains only definitions still active at the end of the block; KILL removes old definitions that were replaced.

### 4.2. Example Block with Two Assignments to the Same Variable

Universe contains `d1: x=10`, `d2: x=20`, `d3: y=5`.

Block B:
```java
x = 1; // d4
x = 2; // d5
y = 3; // d6
```

Result:
- `GEN[B] = {d5,d6}`.
- `KILL[B]` contains `d1,d2` because `d5` writes `x`, and `d3` because `d6` writes `y`; if the universe contains other definitions of `x`/`y`, they are also killed.
- `d4` is not in GEN because `d5` already overwrote it within the same block.

Do not put every assignment in the block into GEN. Only definitions that can still reach past the block are kept.

## 5. Practice 1: Reaching Definitions Across Branches

Consider the code:

```java
int x = 1;        // d1
int y = 2;        // d2

if (flag) {
    x = y + 1;    // d3
} else {
    y = x + 2;    // d4
}

int z = x + y;    // d5
print(z);
```

CFG:

```mermaid
flowchart TD
    B0["B0: d1 x=1; d2 y=2"] --> B1{"B1: flag?"}
    B1 -->|true| B2["B2: d3 x=y+1"]
    B1 -->|false| B3["B3: d4 y=x+2"]
    B2 --> B4["B4: d5 z=x+y; print(z)"]
    B3 --> B4
```

Universe:

\[
D = \{d1,d2,d3,d4,d5\}
\]

Here we only need to track definitions of `x`, `y`, `z`. B1 is a condition and creates no definitions.

### 5.1. Computing GEN/KILL

| Block | GEN | KILL |
| --- | --- | --- |
| B0 | {d1,d2} | {d3,d4} |
| B1 | ∅ | ∅ |
| B2 | {d3} | {d1} |
| B3 | {d4} | {d2} |
| B4 | {d5} | {any older definitions of z} |

If we only care about `x` and `y` at the start of B4, `d5` does not affect them. In the example, B4 only reads `x`/`y` and then creates `z`.

### 5.2. Computing IN/OUT

B0 is the entry:

\[
IN[B0]=\varnothing,\quad OUT[B0]=\{d1,d2\}
\]

B1 receives from B0:

\[
IN[B1]=\{d1,d2\},\quad OUT[B1]=\{d1,d2\}
\]

B2 is the true branch:

\[
IN[B2]=\{d1,d2\}
\]

\[
OUT[B2]=\{d3\}\cup(\{d1,d2\}-\{d1\})=\{d2,d3\}
\]

B3 is the false branch:

\[
IN[B3]=\{d1,d2\}
\]

\[
OUT[B3]=\{d4\}\cup(\{d1,d2\}-\{d2\})=\{d1,d4\}
\]

B4 receives the union from its two predecessors:

\[
IN[B4]=OUT[B2]\cup OUT[B3]
\]

\[
IN[B4]=\{d2,d3\}\cup\{d1,d4\}
=\{d1,d2,d3,d4\}
\]

### 5.3. Interpreting the Result per Variable

At the start of B4:

- Definitions that can reach `x`: `{d1,d3}`.
- Definitions that can reach `y`: `{d2,d4}`.
- `z` has no definition at the start of B4; `d5` is created inside B4.

Do not read `{d1,d2,d3,d4}` as if all four definitions occur together in a single execution. It is the union of definitions reachable along different paths.

### 5.4. Loss of Path Correlation at Join

In this example, if `flag` is true then `x` comes from `d3` and `y` comes from `d2`. If `flag` is false then `x` comes from `d1` and `y` comes from `d4`.

Per-variable reaching definitions sets do not preserve the relationship "when `x` comes from `d3`, `y` comes from `d2`". It stores possibilities separately and merges them. Thus, if a subsequent analysis independently combines these two sets, combinations with no corresponding execution path can appear.

This is the **path-insensitivity** of simple set-merging analysis. Preserving correlation requires path-sensitive analysis, predicate abstraction, symbolic execution, or a richer model; cost usually rises significantly.

## 6. Practice 2: Reaching Definitions Across a Loop

Consider the code:

```java
int x = 0;       // d1
int y = 1;       // d2
int i = 0;       // d3

while (i < n) {
    if (flag) {
        x = y + 1;  // d4
    } else {
        y = x + 2;  // d5
    }
    i = i + 1;      // d6
}

int z = x + y;  // d7
```

Block CFG:

```mermaid
flowchart TD
    B0["B0: d1 x=0; d2 y=1; d3 i=0"] --> H{"H: i<n?"}
    H -->|true| C{"C: flag?"}
    H -->|false| E["E: d7 z=x+y"]
    C -->|true| T["T: d4 x=y+1"]
    C -->|false| F["F: d5 y=x+2"]
    T --> I["I: d6 i=i+1"]
    F --> I
    I -->|back edge| H
```

Universe:

\[
D=\{d1,d2,d3,d4,d5,d6\}
\]

`d7` is in the exit block and is not needed to compute reaching definitions of `x`/`y` at the statement creating `z` itself.

### 6.1. Transfer Functions

| Block | GEN | KILL |
| --- | --- | --- |
| B0 | {d1,d2,d3} | {d4,d5,d6} |
| H | ∅ | ∅ |
| C | ∅ | ∅ |
| T | {d4} | {d1} |
| F | {d5} | {d2} |
| I | {d6} | {d3} |
| E | ∅ | ∅ |

Blocks H and C only check conditions and do not assign variables in this model.

### 6.2. Why Is One Pass Insufficient?

If we only walk from entry to exit once, at H we initially see only `d1, d2, d3`. When evaluating the loop body, `d4, d5`, and `d6` are generated. Those definitions travel via the back edge from I back to H, so H must be updated. When H changes, blocks T/F/I must be recomputed.

This is why loops require iterating the transfer function to a fixed point.

### 6.3. Worklist Iteration Table

For illustration, we scan in the order B0, H, C, T, F, I, E. The table below records OUT of key blocks after each completed pass; a different traversal order may take a different number of passes yet must converge to the same fixed point.

| Pass | IN[H] | OUT[T] | OUT[F] | OUT[I] |
| --- | --- | --- | --- | --- |
| 0: init | ∅ | ∅ | ∅ | ∅ |
| 1 | {d1,d2,d3} | {d2,d3,d4} | {d1,d3,d5} | {d1,d2,d4,d5,d6} |
| 2 | {d1,d2,d3,d4,d5,d6} | {d2,d3,d4,d5,d6} | {d1,d3,d4,d5,d6} | {d1,d2,d4,d5,d6} |
| 3 | {d1,d2,d3,d4,d5,d6} | {d2,d3,d4,d5,d6} | {d1,d3,d4,d5,d6} | {d1,d2,d4,d5,d6} |

In pass 1, `IN[H]` only contains definitions from B0 because the back edge has not yet fed into H during that pass. At the end of the pass, I produces `d4/d5/d6` that can return to H. Pass 2 adds those definitions into `IN[H]`. Pass 3 changes no sets.

### 6.4. Fixed Point and Exit Result

At the fixed point:

\[
IN[H]=\{d1,d2,d3,d4,d5,d6\}
\]

Because H has a false edge to E and no transfer altering the definitions:

\[
IN[E]=\{d1,d2,d3,d4,d5,d6\}
\]

At the statement `z = x + y`:
- `x` can be defined by `d1` or `d4`.
- `y` can be defined by `d2` or `d5`.
- `i` has `d3` or `d6` but is not used at E.

### 6.5. Check Question

If the loop runs only once, `d4` and `d5` cannot execute in the same iteration because they are in mutually exclusive branches. Why then can the fixed point hold both `d4` and `d5` at the exit?

**Answer:** the loop can run multiple iterations. One iteration can take the true branch producing `d4`, and a later iteration can take the false branch producing `d5`. Reaching definitions is a may analysis over all possible paths, so both definitions can reach the exit across different executions.

## 7. Liveness: Definitions and Equations

A variable is **live at a point** if its current value can be read on at least one future path before the variable is overwritten.

If the current value is guaranteed never to be used again before a new assignment, the variable is dead at that point.

For each block B:

- `USE[B]`: variables read in B before being defined within B itself.
- `DEF[B]`: variables defined in B.
- `IN[B]`: variables live immediately before B.
- `OUT[B]`: variables live immediately after B.

Liveness is a backward may analysis:

\[
OUT[B]=\bigcup_{S \in succ(B)} IN[S]
\]

\[
IN[B]=USE[B]\cup(OUT[B]-DEF[B])
\]

### 7.1. Computing USE and DEF

Consider:

```java
x = 10;
y = x + input;
x = 20;
print(y);
```

Scanning top to bottom:
- `x = 10`: `x` is defined.
- `y = x + input`: `x` and `input` are used; `y` is defined.
- `x = 20`: `x` is defined again.
- `print(y)`: `y` is used.

At the block level, a variable belongs in USE if it is read **before its first definition in the block**. Because `x` is assigned before being read in the expression creating `y`, `x` is not in USE of the whole block; `input` is in USE. DEF contains `x` and `y`.

```text
USE[B] = {input}
DEF[B] = {x,y}
```

Note: if you need per-statement analysis, split the block or compute instruction-level liveness. Block-level USE/DEF does not show every internal point.

### 7.2. Why Does Liveness Use Union?

If there are two successors, as long as one future path uses the variable before overwriting it, the current value may still need to be kept. Therefore, OUT is the union of IN from all successors.

For example, after an `if`:
- The true branch uses `left`.
- The false branch uses `right`.

At the point before the condition, both `left` and `right` can be live because each variable is used on one branch.

## 8. Practice 3: Liveness Across Branches and Dead Store Detection

Consider the code:

```java
int total = 0;       // d0
if (flag) {
    total = left;   // d1
} else {
    total = right;  // d2
}
print(total);
```

CFG:

```mermaid
flowchart TD
    B0["B0: total=0"] --> C{"C: flag?"}
    C -->|true| T["T: total=left"]
    C -->|false| F["F: total=right"]
    T --> J["J: print(total)"]
    F --> J
```

### 8.1. USE and DEF

| Block | USE | DEF |
| --- | --- | --- |
| B0 | ∅ | {total} |
| C | {flag} | ∅ |
| T | {left} | {total} |
| F | {right} | {total} |
| J | {total} | ∅ |

### 8.2. Computing Backward from Exit

At J:

\[
OUT[J]=\varnothing,\quad IN[J]=\{total\}
\]

At T:

\[
OUT[T]=IN[J]=\{total\}
\]

\[
IN[T]=\{left\}\cup(\{total\}-\{total\})=\{left\}
\]

At F:

\[
OUT[F]=\{total\}
\]

\[
IN[F]=\{right\}
\]

At C:

\[
OUT[C]=IN[T]\cup IN[F]=\{left,right\}
\]

\[
IN[C]=\{flag,left,right\}
\]

At B0:

\[
OUT[B0]=IN[C]=\{flag,left,right\}
\]

\[
IN[B0]=\varnothing\cup(\{flag,left,right\}-\{total\})
=\{flag,left,right\}
\]

### 8.3. Dead Store Conclusion

The assignment `total = 0` in B0 is overwritten on both branches before `total` is read in J. The value `0` does not reach any use. Thus, it is a dead store and can be removed if there are no other side effects.

An assignment is not dead merely because the variable is reassigned later. It is dead only if the value just produced cannot be read on any path before being overwritten.

## 9. Practice 4: Liveness Across a Loop

Consider the code:

```java
int i = 0;
int total = 0;

while (i < n) {
    if (flag) {
        total = total + a;
    } else {
        total = total + b;
    }
    i = i + 1;
}

print(total);
```

CFG:

```mermaid
flowchart TD
    B0["B0: i=0; total=0"] --> H{"H: i<n?"}
    H -->|true| C{"C: flag?"}
    H -->|false| E["E: print(total)"]
    C -->|true| T["T: total=total+a"]
    C -->|false| F["F: total=total+b"]
    T --> I["I: i=i+1"]
    F --> I
    I -->|back edge| H
```

### 9.1. USE/DEF per Block

| Block | USE | DEF |
| --- | --- | --- |
| B0 | ∅ | {i,total} |
| H | {i,n} | ∅ |
| C | {flag} | ∅ |
| T | {total,a} | {total} |
| F | {total,b} | {total} |
| I | {i} | {i} |
| E | {total} | ∅ |

In T, `total` is read before being written again so it is in USE. Similarly in F. In I, `i` is read to compute the new value before being written, so `i` is in USE.

### 9.2. Computing from Exit

At E:

\[
IN[E]=\{total\},\quad OUT[E]=\varnothing
\]

At I:

\[
OUT[I]=IN[H]
\]

\[
IN[I]=\{i\}\cup(IN[H]-\{i\})
\]

At T:

\[
OUT[T]=IN[I]
\]

\[
IN[T]=\{total,a\}\cup(OUT[T]-\{total\})
\]

At F:

\[
OUT[F]=IN[I]
\]

\[
IN[F]=\{total,b\}\cup(OUT[F]-\{total\})
\]

At C:

\[
OUT[C]=IN[T]\cup IN[F]
\]

\[
IN[C]=\{flag\}\cup OUT[C]
\]

At H:

\[
OUT[H]=IN[C]\cup IN[E]
\]

\[
IN[H]=\{i,n\}\cup OUT[H]
\]

The equations have cyclic dependencies H → C → T/F → I → H. Iteration is required until the sets stabilize.

### 9.3. Fixed Point

Fixed-point result:

| Block | IN | OUT |
| --- | --- | --- |
| E | {total} | ∅ |
| I | {i,n,flag,total,a,b} | {n,flag,total,a,b} |
| T | {i,n,flag,total,a,b} | {i,n,flag,total,a,b} |
| F | {i,n,flag,total,a,b} | {i,n,flag,total,a,b} |
| C | {i,n,flag,total,a,b} | {i,n,flag,total,a,b} |
| H | {i,n,flag,total,a,b} | {i,n,flag,total,a,b} |
| B0 | {n,flag,a,b} | {i,total,n,flag,a,b} |

At B0, `i` and `total` are not live **before** the block because B0 assigns both before reading them. After B0, however, they are live because the loop needs them. `a, b, flag, n` are live from before because they may be used inside the loop.

### 9.4. Check Question

Why are both `a` and `b` live at the start of the loop even though each iteration runs only one branch?

**Answer:** liveness is a may analysis. There is a path using `a` and another path using `b`. When joining successors at the branch, both are kept in the live set.

## 10. Constant Propagation: Value Domain and Join

Constant propagation tracks whether a variable is guaranteed to equal a constant at a point.

A simple lattice per variable:

| State | Meaning |
| --- | --- |
| UNDEF | Bottom: no reachable path has supplied information yet or node not yet processed; does not represent an unknown runtime value on a reachable path |
| CONST(c) | Every reachable path considered yields the same constant `c` |
| NAC | Not A Constant: cannot conclude a single constant |

Here, `UNDEF` is the bottom state of the analysis: no reachable path has supplied information yet (for instance, predecessor not yet processed or node unreachable). It does not mean Java permits reading an uninitialized local variable, nor should it represent an unknown value on a reachable path. For input parameters or runtime values not proven constant, use `NAC`. The Java compiler still enforces definite assignment; examples in this lesson always initialize locals before use.

### 10.1. Join at a Branch

Join rules:

```text
UNDEF ⊔ CONST(c) = CONST(c)
CONST(c) ⊔ CONST(c) = CONST(c)
CONST(c1) ⊔ CONST(c2) = NAC       if c1 != c2
NAC ⊔ any state = NAC
```

Meaning:
- One predecessor is unreachable or still at bottom UNDEF, and the other reachable branch gives constant 5: keep 5.
- Both branches give 5: keep 5.
- One branch gives 5, the other gives 7: no longer one common constant.
- One reachable branch has an unknown value (NAC): the result cannot be proven constant across all paths.

Some references use TOP, BOTTOM, NONCONST, or other lattice notations. Understand the semantics before comparing notations.

### 10.2. Transfer Function for Assignments

If a block has:

```java
x = 5;
```

then the state of `x` after the block is `CONST(5)`.

If:

```java
x = y + 2;
```

- If `y` is `CONST(3)`, `x` becomes `CONST(5)`.
- If the operation can throw an exception or overflow under the semantics being modeled, the analyzer must handle it properly.
- If `y` is `NAC`, `x` typically becomes `NAC`.
- If `y` is `UNDEF` because no reachable path has provided info yet, the result remains at bottom until a reachable predecessor is processed; if `y` is `NAC` on a reachable path, `x` cannot be concluded constant.

For `x = input`, if `input` is not proven constant then `x` becomes `NAC`.

### 10.3. Merge at Join Points

Unlike reaching definitions, constant propagation does not merge by keeping every value like a list of constants. It needs to answer "is there a single constant that holds on all paths?"

Example:

```java
int x;
if (flag) {
    x = 10;
} else {
    x = 10;
}
print(x);
```

At the join: `CONST(10) ⊔ CONST(10) = CONST(10)`. `x` can be replaced with `10` if nothing else changes semantics.

If the else branch assigns `20`, the join is `NAC` and `x` cannot be replaced with `10`.

## 11. Practice 5: Constants Across Branches with the Same Value

Code:

```java
int limit = 10;
int step;

if (fastMode) {
    step = 2;
} else {
    step = 2;
}

int result = limit + step;
print(result);
```

### 11.1. Labeling Blocks

- B0: `limit=10`.
- C: `fastMode` condition.
- T: `step=2`.
- F: `step=2`.
- J: `result=limit+step`.

### 11.2. Tracing Abstract State

Before the branch:
```text
limit = CONST(10)
step  = UNDEF
```

After T:
```text
limit = CONST(10)
step  = CONST(2)
```

After F:
```text
limit = CONST(10)
step  = CONST(2)
```

At J:

\[
step = CONST(2)\sqcup CONST(2)=CONST(2)
\]

`limit` was not written in the branches so it stays `CONST(10)`.

Transfer at J:
\[
result = 10 + 2 = CONST(12)
\]

Hence `result` can be constant-folded to `12` if there are no side effects or other semantic conditions.

### 11.3. Variant: Two Different Branches

Change the else branch to `step = 3`.

At J:
\[
CONST(2)\sqcup CONST(3)=NAC
\]

`step` is no longer a single constant. `result` also cannot be concluded constant from this information alone.

### 11.4. Variant: Only One Branch Assigns

```java
int step = 2;
if (fastMode) {
    step = 2;
}
int result = step + 10;
```

Both true and false paths yield `step=2`; the state remains `CONST(2)`. A new definition with the same value does not destroy constantness.

## 12. Constant Propagation Across Loops

A loop can cause a constant to lose its constant status because a variable changes across iterations.

```java
int x = 0;

while (running) {
    x = 1;
}

print(x);
```

At entry before the loop, `x` is `CONST(0)`. In the loop body, `x` is assigned `CONST(1)`. At the header, merging the initial entry path and the back edge gives:

\[
CONST(0)\sqcup CONST(1)=NAC
\]

After the loop, there are two possibilities:
- Loop runs 0 times: `x` stays `0`.
- Loop runs at least 1 time: `x` equals `1`.

Therefore, `x` is not a single constant after the loop.

### 12.1. Incrementing Loop Example

```java
int i = 0;
while (i < 3) {
    i = i + 1;
}
print(i);
```

A simple constant propagation:
- Entry: `i=CONST(0)`.
- After body with input 0: `i=CONST(1)`.
- Join at header between 0 and 1: `NAC`.
- When input is `NAC`, expression `i+1` is also `NAC`.
- State remains `NAC` on subsequent passes.

A simple analysis does not automatically deduce `i=3` just because the condition is `i<3`. Accurately inferring loop bounds requires interval/range analysis, symbolic execution, or stronger reasoning. Basic constant propagation only tracks single constants.

### 12.2. Loop-Invariant Constants

```java
int limit = 100;
int i = 0;

while (i < limit) {
    i++;
}
```

If `limit` is not reassigned, constant propagation can keep `limit=100` through the loop. `i` is no longer constant once the loop can execute.

Do not equate "a variable unchanged in the loop" with "every expression in the loop is constant". One variable can be invariant while another changes every iteration.

## 13. Placing the Three Analyses Side by Side

Consider:

```java
int x = 4;          // d1
int y = 0;          // d2

if (flag) {
    x = 8;          // d3
}

int z = x + y;      // d4
print(z);
```

At `z = x + y`:

| Analysis | Result | Interpretation |
| --- | --- | --- |
| Reaching definitions of `x` | {d1,d3} | `x` can come from initial assignment or true branch |
| Reaching definitions of `y` | {d2} | `y` only comes from initial assignment |
| Liveness before assignment `z` | {x,y} | `x` and `y` are used immediately in the expression |
| Constant of `x` | NAC | Can be 4 or 8 |
| Constant of `y` | CONST(0) | All paths keep `y=0` |
| Constant of `z` after assignment | NAC | `x` is not constant, so the sum is not constant |

Note that liveness of `z` after the assignment depends on whether there is a subsequent use. In the example, `print(z)` makes `z` live immediately after `d4`.

### 13.1. From Reaching Definitions to Liveness

Reaching definitions tells which assignments can supply values. Liveness tells whether the current value may still be used. Combining both helps identify dead stores:
- A definition that reaches no use may be dead.
- A variable that is not live after an assignment may make that assignment unnecessary.
- However, an assignment may have side effects in its RHS; do not delete an expression if it calls a method/I/O or can throw an exception.

Example:
```java
int x = compute();
x = 10;
print(x);
```

The value from `compute()` is unused, yet calling `compute()` may have side effects or throw an exception. You can only remove the entire statement if you prove the RHS has no observable effects and removing it does not alter semantics.

### 13.2. From Constant Propagation to Optimization

If a variable is constant:
```java
int width = 4;
int area = width * 5;
```

the analyzer/compiler can deduce `area=20`. Yet optimization is safe only if:
- The value is genuinely constant on all paths.
- The operation preserves Java semantics.
- Side effects/exceptions are not skipped.
- Observable behavior under the contract is unchanged.

## 14. Worklist Algorithm: How the Analyzer Converges

A common implementation is a worklist. There is no need to rescan every block indefinitely; only enqueue successors or predecessors when information changes.

### 14.1. Forward Analysis

General skeleton for reaching definitions:

```text
initialize IN[B], OUT[B] for every block
set entry boundary
worklist = all reachable blocks

while worklist is not empty:
    remove B
    newIN  = join OUT[P] for each predecessor P
    newOUT = transfer(B, newIN)

    if newIN or newOUT changed:
        IN[B]  = newIN
        OUT[B] = newOUT
        add successors(B) to worklist
```

For reaching definitions, join is union and transfer is `GEN ∪ (IN - KILL)`.

### 14.2. Backward Analysis

Skeleton for liveness:

```text
initialize IN[B], OUT[B] for every block
set exit boundary
worklist = all reachable blocks

while worklist is not empty:
    remove B
    newOUT = join IN[S] for each successor S
    newIN  = USE[B] union (newOUT - DEF[B])

    if newIN or newOUT changed:
        IN[B]  = newIN
        OUT[B] = newOUT
        add predecessors(B) to worklist
```

### 14.3. Constant Propagation

Constant propagation uses a domain/lattice rather than pure set union:

```text
initialize abstract state for each block
set entry state from parameters and initial assignments
worklist = reachable blocks

while worklist is not empty:
    remove B
    newIN = latticeJoin OUT[P] for each predecessor P
    newOUT = evaluateAssignments(B, newIN)

    if state changed:
        store newIN and newOUT
        add successors(B) to worklist
```

Once a state moves from `CONST(c)` to `NAC`, the analyzer must not revert to treating it as constant on later iterations if the lattice/transfer is designed to be monotone.

### 14.4. Why Does the Algorithm Terminate?

In finite examples:
- Reaching definitions has finitely many definition labels.
- Liveness has finitely many variables.
- Constant propagation with constants bounded by those in the program has a finite domain if each variable has only generated constant abstract values plus UNDEF/NAC.

Monotone transfer functions on a finite lattice with a worklist updating only on state changes ensure convergence. If a domain has infinite intervals or symbolic values, the analyzer may need widening, iteration caps, or another convergence strategy.

## 15. Constructing Tables by Hand Without Missing Steps

When doing exercises:

1. Write the code and mark every definition/use.
2. Partition basic blocks at conditions, branches, loop headers, back edges, and exits.
3. Draw all edges, especially edges returning to the loop header.
4. Choose the universe/domain.
5. Compute GEN/KILL or USE/DEF for each block.
6. Record boundary conditions.
7. Write IN/OUT equations.
8. Iterate in a clear order; log each pass that changes.
9. Stop when all IN/OUT sets stop changing.
10. Interpret results per variable/statement rather than just copying sets.

### 15.1. Reaching Definitions Table Template

| Block | Pred | GEN | KILL | IN | OUT |
| --- | --- | --- | --- | --- | --- |
| B0 | ∅ | ... | ... | ... | ... |
| B1 | B0, I | ... | ... | ... | ... |
| B2 | B1 | ... | ... | ... | ... |
| B3 | B1 | ... | ... | ... | ... |
| I | B2, B3 | ... | ... | ... | ... |

### 15.2. Liveness Table Template

| Block | Succ | USE | DEF | OUT | IN |
| --- | --- | --- | --- | --- | --- |
| E | ∅ | ... | ... | ... | ... |
| I | H | ... | ... | ... | ... |
| T | I | ... | ... | ... | ... |
| F | I | ... | ... | ... | ... |
| H | C,E | ... | ... | ... | ... |

For liveness, it is usually convenient to compute backward from exit to entry.

### 15.3. Constant Propagation Table Template

| Block | IN state | Transfer | OUT state | Changed from previous pass? |
| --- | --- | --- | --- | --- |
| Entry | ... | ... | ... | ... |
| Header | ... | ... | ... | ... |
| Then | ... | ... | ... | ... |
| Else | ... | ... | ... | ... |
| Join | ... | ... | ... | ... |

Record states per variable, e.g. `{x=CONST(5), y=NAC}`. Do not mix `UNDEF` with `null`: `null` is a valid Java value that can be modeled separately as a constant null.

## 16. Common Calculation Mistakes

| Mistake | Why it is wrong | How to check |
| --- | --- | --- |
| Computing only one pass for a loop | Ignores back edge | Check predecessors/successors after each pass |
| GEN contains every assignment in the block | Later assignment can kill earlier assignment | Scan statements in order |
| KILL contains only definitions inside the block | Must remove old definitions of the same variable elsewhere | Use the CFG-wide universe |
| Liveness uses only variables read inside the block | Must include uses in successors | Apply backward equations |
| USE contains a variable assigned before being read | Old value is not read inside the block | Compute USE in statement order |
| Merging constants 5 and 7 as "either 5 or 7" and optimizing as 5 | No longer a single constant | Join into NAC |
| Confusing UNDEF with an uninitialized Java local variable | UNDEF is an analysis state | Check Java definite assignment separately |
| Omitting the loop false/exit edge | Misses zero-iteration or loop termination path | Draw both edges from condition |
| Ignoring branch condition use | Condition variable may be live | Include predicate USE in the block |
| Treating every combination of reaching definitions as feasible | Join loses path correlation | Check path correlation |
| Deleting a dead assignment with RHS side effects | Dead value does not mean pure expression | Check calls, I/O, and exceptions |
| Stopping when the table "looks fine" | Another block may still change | Compare consecutive IN/OUT values strictly |

## 17. Self-Practice A — Reaching Definitions Without a Loop

Given the code:

```java
int a = 1;      // d1
int b = 2;      // d2

if (condition) {
    a = 3;      // d3
    b = a + 1;  // d4
} else {
    a = 4;      // d5
}

int c = a + b;  // d6
```

**Tasks:**
1. Draw a CFG with entry, condition, then, else, and join blocks.
2. List the universe D.
3. Compute GEN/KILL for each block.
4. Compute IN/OUT at the join.
5. List reaching definitions of `a` and `b` before `d6`.

**Answer:**

- `D={d1,d2,d3,d4,d5}`.
- Entry generates `d1,d2`.
- Then generates `d3` for `a` and `d4` for `b`; because `d4` reads `a` after `d3`, `d3` is the active definition of `a` in the then branch.
- Else generates `d5` for `a`, while `b` still comes from `d2`.
- At join, `IN={d2,d3,d4,d5}`.
- Reaching definitions of `a`: `{d3,d5}`.
- Reaching definitions of `b`: `{d2,d4}`.

`d1` is killed on both branches because `a` is reassigned on each branch. `d2` can still reach through the else branch.

## 18. Self-Practice B — Reaching Definitions With a Loop

Given the code:

```java
int value = 0;       // d1
int index = 0;       // d2

while (index < size) {
    if (replace) {
        value = index;  // d3
    }
    index = index + 1;  // d4
}

consume(value);
```

**Tasks:**
1. Draw loop header, branch, body, increment, exit.
2. Write GEN/KILL.
3. Compute IN at the loop header over at least two passes.
4. Identify definitions that can reach `consume(value)`.

**Answer:**

Universe `{d1,d2,d3,d4}`.

- Entry generates `{d1,d2}`.
- True branch generates `d3` and kills `d1`.
- False branch does not define `value`.
- Increment generates `d4` and kills `d2`.
- Back edge feeds `d3/d4` back to the header.

Fixed point at the header can contain `{d1,d2,d3,d4}`. At exit, definitions of `value` can be `{d1,d3}`: the loop may run zero times or never take the `replace` branch, and there is also a path taking the `replace` branch. Definitions of `index` are irrelevant to `consume(value)`.

## 19. Self-Practice C — Liveness and Dead Store

Given the code:

```java
int cache = loadCache();
int answer = 0;

if (useRemote) {
    answer = remoteValue;
} else {
    answer = cache;
}

send(answer);
```

**Tasks:**
1. Compute USE/DEF for each block.
2. Determine whether `cache` is live at the start of the `if`.
3. Determine whether assignment `answer=0` is a dead store.
4. Can `cache = loadCache()` be deleted?

**Answer:**

- `cache` is used on the else branch, so it is live before the `if`.
- `answer=0` is overwritten on both branches before `send`, so the value `0` is a dead store.
- You cannot automatically conclude deleting `cache=loadCache()` is safe. `loadCache()` may have side effects or throw an exception; liveness only proves `cache`'s value is used on the else branch, whereas removing the call depends on RHS semantics.

## 20. Self-Practice D — Liveness Across a Loop

Given the code:

```java
int i = 0;
int checksum = 0;

while (i < count) {
    checksum += data[i];
    i++;
}

write(checksum);
```

**Tasks:**
1. Identify USE/DEF of header, body, increment, and exit.
2. Compute IN/OUT at the header.
3. Explain why `data` and `count` are live before the loop.
4. Explain why `i` and `checksum` are not live before the initialization block.

**Answer:**

- Header uses `i` and `count`.
- Body uses `checksum`, `data`, and `i`; body defines `checksum`.
- Increment uses `i` and defines `i`.
- Exit uses `checksum`.
- Fixed point at header retains `{i,count,checksum,data}`.
- Before the initialization block, `i` and `checksum` are not live because they are assigned before their first use; `data`/`count` stay live because they are used in the loop.

## 21. Self-Practice E — Constant Propagation Across Branches

Given the code:

```java
int base = 40;
int offset;

if (premium) {
    offset = 2;
} else {
    offset = 2;
}

int result = base + offset;
```

**Task:** determine the state at join and the value of `result`.

**Answer:**

- Before branch: `base=CONST(40)`, `offset=UNDEF`.
- Both branches assign `offset=CONST(2)`.
- Join preserves `offset=CONST(2)`.
- `result=CONST(42)`.

If the else branch is changed to `offset=3`, `offset` and `result` become `NAC`.

## 22. Self-Practice F — Constant Propagation Across a Loop

Given the code:

```java
int retry = 0;

while (shouldRetry) {
    retry = retry + 1;
}

log(retry);
```

**Tasks:**
1. State of `retry` at entry.
2. State after body when input is `CONST(0)`.
3. Join at the loop header.
4. Can a simple constant propagation analyzer conclude what `retry` equals after the loop?

**Answer:**

- Entry: `retry=CONST(0)`.
- After body on first pass: `retry=CONST(1)`.
- Header join: `CONST(0) ⊔ CONST(1) = NAC`.
- When body input is `NAC`, `retry+1` is also `NAC`.
- After the loop it could be `0` or a positive number; basic constant propagation does not infer a single constant.

## 23. Comprehensive Exercise G — Three Analyses on the Same CFG

Given the code:

```java
int x = 5;        // d1
int y = 1;        // d2
int i = 0;        // d3

while (i < n) {
    if (flag) {
        x = 5;    // d4
    } else {
        y = 2;    // d5
    }
    i++;          // d6
}

int result = x + y;
print(result);
```

**Tasks:**
1. Compute reaching definitions of `x`/`y` at `result`.
2. Compute liveness at the loop header.
3. Compute constant propagation of `x`/`y` after the loop.
4. State what is lost when merging branches.

**Answer:**

Reaching definitions:
- `x`: `{d1,d4}`.
- `y`: `{d2,d5}`.
- `i`: `{d3,d6}` at relevant loop points.

Liveness:
- At the header, `i, n, flag, x, y` can be live because they are used in the condition/branches or across iterations.
- After the loop, `x`/`y` are live because `result` reads both.

Constant propagation:
- `x` is always `5` because both `d1` and `d4` assign `5`; `x` can keep `CONST(5)`.
- `y` can be `1` if the loop does not run/branch does not assign `y`, or `2` if the else branch runs; `y` is `NAC`.
- `result` is `NAC` because `y` is not constant, even though `x` is constant.

Set-merging reaching definitions loses the correlation of which branch `flag` chose across iterations. Constant propagation can still keep `x=5` because every possible definition of `x` writes the same constant `5`.

## 24. Comprehensive Exercise H — Finding Errors in a Solution

A student submits these results:

- Reaching definitions at join is the intersection of the two predecessors.
- Liveness at join is the intersection of the two successors.
- Constant propagation merges `CONST(2)` and `CONST(3)` into "one of the two constants", then replaces the variable with `2`.
- For loops, blocks only need to be evaluated once in source order.

**Task:** point out the four errors and correct them.

**Answer:**

1. Reaching definitions is a may analysis, using union at predecessors.
2. Liveness is also a may analysis, using union at successors.
3. `CONST(2)` joined with `CONST(3)` becomes `NAC`; it cannot be replaced with `2`.
4. Loops have back edges and must iterate to a fixed point; one source-order pass is not enough.

Intersection often appears in certain must analyses, not in the formulas for the two may analyses studied here.

## 25. Verifying Results with Test Fixtures

A dataflow problem should have small fixtures, each testing one specific property:

| Fixture | Expected result |
| --- | --- |
| Sequential assignments to same variable | Latest definition replaces earlier definition |
| Two branches assigning same variable | Reaching set retains both definitions |
| Two branches assigning same constant | Constant propagation preserves constant |
| Two branches assigning different constants | Join becomes NAC |
| Loop with assignment | Back edge changes header IN |
| Assignment overwritten before all uses | Liveness helps detect dead store |
| Use on only one branch | Variable still live before branch |
| Loop can run 0 times | Entry definition can still reach exit |
| RHS with method call | Dead value is insufficient to delete side effects |
| Generated/unreachable block | Do not mix unreachable nodes into reachable results |

### 25.1. Layered Testing

- **CFG test:** nodes and edges are right, including back edges and exit edges.
- **Transfer test:** GEN/KILL or USE/DEF are right per block.
- **Join test:** union/lattice join is right.
- **Iteration test:** worklist converges and does not stop too early.
- **Semantic test:** finding/optimization is interpreted correctly at the source use.
- **Regression test:** code changes do not shift before/after results unexpectedly.

### 25.2. Canary Test for Loops

You can add a simple loop fixture with a definition in the body and assert that the definition reaches the loop header after iteration. If the back edge is removed, the test must fail. This tests CFG construction rather than only the transfer function.

## 26. Checklist for Solving a Dataflow Problem

- [ ] Marked all definitions and uses.
- [ ] Partitioned basic blocks properly at branches, joins, loop headers, and exits.
- [ ] Drew all edges, including back edges and zero-iteration loop paths.
- [ ] Defined the universe/domain.
- [ ] Reaching definitions: GEN contains only definitions still active at end of block.
- [ ] Reaching definitions: KILL contains older definitions of assigned variables.
- [ ] Liveness: USE contains only variables read before being defined in the block.
- [ ] Liveness: DEF contains variables defined in the block.
- [ ] Constant propagation: distinguishes UNDEF, CONST(c), NAC.
- [ ] Used the right merge: union for may analyses, lattice join for constants.
- [ ] Entry/exit boundary conditions explicitly recorded.
- [ ] Iterated worklist until all IN/OUT sets stabilized.
- [ ] Did not treat a branch-merged set as a single execution path.
- [ ] Checked variables/expressions at the exact use sites.
- [ ] Did not delete assignments with RHS side effects based solely on dead values.
- [ ] Included fixtures for branch, loop, zero-iteration, and join.
- [ ] Results recorded with assumptions about reachability and path sensitivity.

## 27. Summary

1. **Reaching definitions is a forward may analysis.** It uses union to find all definitions that can reach a point without being overwritten.
2. **Liveness is a backward may analysis.** It uses USE/DEF and union to keep variables that may be read on at least one future path.
3. **Constant propagation uses a lattice join.** It keeps `CONST(c)` only when all reachable paths agree on one constant; differing values turn state into `NAC`.
4. **Branches create merge points.** Set union preserves possibilities yet can lose correlation across paths.
5. **Loops create back edges.** Transfer functions/worklists must iterate to a fixed point; iteration count depends on traversal order, yet the converged result must remain stable.
6. **GEN/KILL and USE/DEF must be computed in statement order within a block.** A definition overwritten inside the same block is no longer in GEN; a use after a definition inside the block does not necessarily belong to USE.
7. **Dead store is a conclusion about a value, not automatic permission to delete the RHS.** Side effects and exceptions must still be preserved.
8. **Basic constant propagation does not replace interval analysis or symbolic execution.** It cannot automatically deduce all loop bounds or relationships between variables.
9. **Good fixtures test branches, loops, zero-iteration, joins, and back edges.** A single straight-line example is not enough to validate an analyzer.

When solving a problem yourself, ask in order: **Does the CFG have all edges, what is the domain, how does the transfer function transform information, does the merge match the analysis kind, and has the fixed point truly stabilized?** If you can answer those five questions, you can systematically trace reaching definitions, liveness, and constants across branches and loops.
