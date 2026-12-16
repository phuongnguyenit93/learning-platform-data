# Running Several Worklist Iterations to a Fixed Point on a CFG

## Practice Objectives

Static analysis typically propagates information across the basic blocks of a **Control Flow Graph (CFG)**. A block can receive data from multiple predecessors; if there is a loop, information from the end of the loop returns to the start of the loop. Therefore, the analyzer must repeatedly compute the IN and OUT states for nodes until no state changes anymore.

A common technique is the **worklist algorithm**: keep a queue of nodes that need recomputation, take one node at a time, evaluate its transfer function, and enqueue its successors if the node's OUT changed. When the queue is empty and all dataflow equations are stable, we have reached a **fixed point**.

This practice lesson belongs to the **Comprehensive Practice** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. We will manually solve a **reaching definitions** problem on a CFG with a loop, record each removal of a node from the worklist, update IN/OUT sets, and verify why the final result is a fixed point. This is a small problem, yet it demonstrates the exact mechanism used by many dataflow analyses on source and bytecode.

After this lesson, you will be able to:

1. Read a CFG and identify predecessors, successors, and back edges.
2. Identify the data domain, lattice, join operator, and boundary condition.
3. Write IN/OUT and GEN/KILL equations for reaching definitions.
4. Compute each worklist iteration without updating in the wrong order or omitting successors.
5. Determine the stopping condition and verify that the result is a fixed point.
6. Explain why worklist order affects iteration count yet does not alter the fixed-point solution under appropriate conditions.
7. Relate the computation to nullness, constant propagation, taint analysis, and real Java analyzers.

## 1. The Problem: Which Definitions Can Reach a Statement?

**Reaching definitions** answers the question:

> At a given program point, which assignments could be the most recent assignment to a variable along at least one path reaching that point?

Example:

```java
int value = 10;       // d1
if (condition) {
    value = 20;       // d2
}
use(value);
```

At the `use` statement, both `d1` and `d2` can reach:

- If `condition` is false, `d1` is the most recent definition.
- If `condition` is true, `d2` is the most recent definition.

This is a **may analysis**: a definition is kept if it can arrive from at least one predecessor. When multiple paths merge, we use set union as the join.

Reaching definitions does not compute concrete variable values. Nor does it prove every path is feasible. It simply propagates assignment identities across the CFG according to the chosen transfer function.

## 2. Java Program Used in This Lesson

Consider a method with a loop:

```java
void calculate() {
    int x = 0;                 // d1
    int y = 0;                 // d2

    while (shouldContinue()) {
        x = x + y;             // d3
        y = y + 1;             // d4
    }

    consume(x, y);             // use
}
```

Assume `shouldContinue()` can return true or false on each check and does not modify `x` or `y`. The loop can execute zero or more times. The `consume` method only reads the two variables.

We do not analyze the condition value or constant propagation in this lesson. The goal is purely to determine which definitions can reach each node.

### 2.1. Naming the Nodes

| Node | Content | GEN | KILL |
| --- | --- | --- | --- |
| N1 | `x = 0` (`d1`) | {d1} | {d3} |
| N2 | `y = 0` (`d2`) | {d2} | {d4} |
| N3 | Check `shouldContinue()` | ∅ | ∅ |
| N4 | `x = x + y` (`d3`) | {d3} | {d1} |
| N5 | `y = y + 1` (`d4`) | {d4} | {d2} |
| N6 | `consume(x, y)` | ∅ | ∅ |

Universe of definitions:

\[
D = \{d1,d2,d3,d4\}
\]

Where:

- `d1` defines `x` at the start of the method.
- `d2` defines `y` at the start of the method.
- `d3` redefines `x` in the loop body.
- `d4` redefines `y` in the loop body.

KILL of a definition consists of other definitions of **the same variable** across the entire program. For instance, `d3` writes `x`, so it kills `d1`, which also writes `x`; it does not kill `d2` or `d4`, because those two definitions write `y`.

### 2.2. CFG

<text color="secondary" size="sm">The arrow returning from N5 to N3 is the loop back edge.</text>

```mermaid
flowchart TD
    N1["N1: d1 — x = 0"] --> N2["N2: d2 — y = 0"]
    N2 --> N3{"N3: shouldContinue()?"}
    N3 -- "true" --> N4["N4: d3 — x = x + y"]
    N4 --> N5["N5: d4 — y = y + 1"]
    N5 --> N3
    N3 -- "false" --> N6["N6: consume(x, y)"]
    N6 --> EXIT["Exit"]
```

Predecessors and successors:

| Node | Pred | Succ |
| --- | --- | --- |
| N1 | ∅ (entry) | {N2} |
| N2 | {N1} | {N3} |
| N3 | {N2, N5} | {N4, N6} |
| N4 | {N3} | {N5} |
| N5 | {N4} | {N3} |
| N6 | {N3} | ∅ |

Key point: N3 has **two predecessors**. When computing `IN[N3]`, we must merge the outputs of both N2 (first entry into the loop) and N5 (return path from the loop body).

## 3. Data Domain and Lattice

For reaching definitions, the abstract value at each node is a subset of `D`.

### 3.1. Domain

\[
L = \mathcal{P}(D)
\]

With four definitions, the domain has \(2^4 = 16\) possible subsets, from the empty set up to all of `D`.

### 3.2. Order and Join

The lattice order is the subset relation:

\[
A \sqsubseteq B \iff A \subseteq B
\]

Join is set union:

\[
A \sqcup B = A \cup B
\]

Bottom is the empty set:

\[
\bot = \varnothing
\]

Top is the full universe:

\[
\top = D = \{d1,d2,d3,d4\}
\]

This is a may analysis: the more definitions that can reach, the larger the abstract set.

### 3.3. Boundary Condition

N1 is the entry node and has no predecessors. We set:

\[
IN[N1] = \varnothing
\]

All IN and OUT sets start as empty. The worklist begins with entry:

```text
IN[N1..N6]  = ∅
OUT[N1..N6] = ∅
Worklist    = [N1]
```

Initializing from entry propagates state to reachable nodes. If a CFG has multiple entry points, all entries must be added to the worklist or a synthetic entry node must be added connecting to them.

## 4. Dataflow Equations

This is a **forward analysis**: information flows along CFG edges from entry toward exit.

### 4.1. IN Equation

For nodes with predecessors:

\[
IN[n] = \bigcup_{p \in Pred(n)} OUT[p]
\]

For entry N1, use boundary condition `IN[N1] = ∅`.

### 4.2. OUT Equation

Transfer function for each node:

\[
OUT[n] = GEN[n] \cup (IN[n] \setminus KILL[n])
\]

Read in order:

1. Take the definitions that can reach before the node.
2. Remove definitions overwritten by assignments in the node.
3. Add definitions generated in the node.

For example, at N4:

\[
OUT[N4] = \{d3\} \cup (IN[N4] \setminus \{d1\})
\]

Because N4 assigns `x`, the old definition `d1` of `x` is killed; `d3` becomes the new definition of `x`.

### 4.3. Properties to Preserve

- Must union OUT of **every** predecessor.
- GEN and KILL are determined by the statement/node and do not change across iterations.
- When `OUT[n]` changes, successors of `n` may need recomputation.
- When `OUT[n]` does not change, there is no need to enqueue successors because their input from this node did not change.

## 5. The Worklist Algorithm

Pseudocode:

```text
for each node n:
    IN[n]  = {}
    OUT[n] = {}

worklist = [ENTRY]

while worklist is not empty:
    n = remove_one(worklist)

    newIN = union(OUT[p] for p in predecessors(n))
    if n is ENTRY:
        newIN = {}

    newOUT = GEN[n] union (newIN minus KILL[n])

    if newIN != IN[n] or newOUT != OUT[n]:
        IN[n] = newIN
        OUT[n] = newOUT

        for each successor s of n:
            if s is not already in worklist:
                add s to worklist
```

We use a FIFO queue and order N3's successors as N4 before N6. An implementation might use a stack, priority queue, or another order; the intermediate processing counts can differ.

In the example, we enqueue successors only when IN or OUT changes. With a deterministic transfer function and unchanged predecessor OUTs, IN does not change either; the condition above writes both explicitly for easy checking.

## 6. Tracing Each Dequeue from the Worklist

Set shorthand:

- `12` means `{d1,d2}`.
- `23` means `{d2,d3}`.
- `34` means `{d3,d4}`.
- `234` means `{d2,d3,d4}`.
- `1234` means `{d1,d2,d3,d4}`.
- A dash `-` means the empty set.

These shorthands are only abbreviations; they are not numeric subtraction.

### 6.1. Initial State

```text
IN  = [-, -, -, -, -, -]
OUT = [-, -, -, -, -, -]
W   = [N1]
```

### 6.2. Progression Table

| Step | Popped node | New IN | Compute OUT | New OUT | Worklist after step |
| ---: | --- | --- | --- | --- | --- |
| 1 | N1 | - | {d1} ∪ (- \ {d3}) | 1 | [N2] |
| 2 | N2 | 1 | {d2} ∪ (1 \ {d4}) | 12 | [N3] |
| 3 | N3 | 12 ∪ - | ∅ ∪ (12 \ ∅) | 12 | [N4,N6] |
| 4 | N4 | 12 | {d3} ∪ (12 \ {d1}) | 23 | [N6,N5] |
| 5 | N6 | 12 | ∅ ∪ (12 \ ∅) | 12 | [N5] |
| 6 | N5 | 23 | {d4} ∪ (23 \ {d2}) | 34 | [N3] |
| 7 | N3 | 12 ∪ 34 | ∅ ∪ (1234 \ ∅) | 1234 | [N4,N6] |
| 8 | N4 | 1234 | {d3} ∪ (1234 \ {d1}) | 234 | [N6,N5] |
| 9 | N6 | 1234 | ∅ ∪ (1234 \ ∅) | 1234 | [N5] |
| 10 | N5 | 234 | {d4} ∪ (234 \ {d2}) | 34 | [] |

Let us walk through the key steps to avoid mistakes.

### 6.3. Step 1 — N1 Generates `d1`

N1 is the entry:

\[
IN[N1] = \varnothing
\]

N1 executes `x = 0`, hence:

\[
OUT[N1] = \{d1\} \cup (\varnothing \setminus \{d3\})
        = \{d1\}
\]

`OUT[N1]` changed from empty to `{d1}`. Enqueue successor N2.

Worklist:

```text
[N2]
```

### 6.4. Step 2 — N2 Generates `d2`

N2 has predecessor N1:

\[
IN[N2] = OUT[N1] = \{d1\}
\]

N2 assigns `y`, generating `d2` and killing old definition `d4` of `y`:

\[
OUT[N2] = \{d2\} \cup (\{d1\} \setminus \{d4\})
        = \{d1,d2\}
\]

Enqueue N3.

```text
[N3]
```

### 6.5. Step 3 — First Evaluation of N3

N3 has two predecessors, N2 and N5:

\[
IN[N3] = OUT[N2] \cup OUT[N5]
\]

At this moment N5 has not yet been processed, so `OUT[N5] = ∅`:

\[
IN[N3] = \{d1,d2\} \cup \varnothing
        = \{d1,d2\}
\]

N3 only checks a condition and defines no variables:

\[
OUT[N3] = IN[N3] = \{d1,d2\}
\]

Enqueue both successors in order N4, N6:

```text
[N4, N6]
```

### 6.6. Step 4 — N4 Overwrites the Definition of `x`

N4 receives:

\[
IN[N4] = OUT[N3] = \{d1,d2\}
\]

The node executes `x = x + y`. It generates `d3` and kills `d1`:

\[
OUT[N4] = \{d3\} \cup
          (\{d1,d2\} \setminus \{d1\})
        = \{d2,d3\}
\]

Enqueue N5. Because N6 is waiting, the worklist is:

```text
[N6, N5]
```

### 6.7. Step 5 — N6 Receives the Initial Exit Path

N6 has predecessor N3:

\[
IN[N6] = OUT[N3] = \{d1,d2\}
\]

The node only uses variables and neither generates nor kills definitions:

\[
OUT[N6] = \{d1,d2\}
\]

Having no successors, the worklist stays:

```text
[N5]
```

`d1` and `d2` can reach N6 because the loop condition can be false on the very first check.

### 6.8. Step 6 — N5 Generates `d4` and Discovers the Back Edge

N5 receives:

\[
IN[N5] = OUT[N4] = \{d2,d3\}
\]

The node executes `y = y + 1`, generating `d4` and killing `d2`:

\[
OUT[N5] = \{d4\} \cup
          (\{d2,d3\} \setminus \{d2\})
        = \{d3,d4\}
\]

N5's successor is N3. This is the first time `OUT[N5]` has data, so N3 must be recomputed:

```text
[N3]
```

### 6.9. Step 7 — N3 Merges Entry Path and Back Edge

This step demonstrates the role of the worklist most clearly.

N3 must pull data from both:

- N2: initial loop-entry path, `OUT[N2] = {d1,d2}`.
- N5: return path from loop body, `OUT[N5] = {d3,d4}`.

Therefore:

\[
IN[N3] = \{d1,d2\} \cup \{d3,d4\}
        = \{d1,d2,d3,d4\}
\]

N3 has no GEN/KILL:

\[
OUT[N3] = \{d1,d2,d3,d4\}
\]

`OUT[N3]` grew compared to the previous pass, so both N4 and N6 need recomputation:

```text
[N4,N6]
```

### 6.10. Step 8 — N4 Recomputes with Data from the Previous Iteration

This time N4 receives all definitions:

\[
IN[N4] = \{d1,d2,d3,d4\}
\]

It still kills `d1` and generates `d3`:

\[
OUT[N4] =
\{d3\} \cup
(\{d1,d2,d3,d4\} \setminus \{d1\})
= \{d2,d3,d4\}
\]

`OUT[N4]` changes from `{d2,d3}` to `{d2,d3,d4}`. Enqueue N5; N6 is still waiting:

```text
[N6,N5]
```

Note that `d4` is preserved across N4 because N4 writes only `x`; it does not write `y`.

### 6.11. Step 9 — Final Update of N6

N6 receives:

\[
IN[N6] = OUT[N3] = \{d1,d2,d3,d4\}
\]

The node only uses variables, so:

\[
OUT[N6] = \{d1,d2,d3,d4\}
\]

Remaining worklist:

```text
[N5]
```

### 6.12. Step 10 — N5 Does Not Change

N5 receives:

\[
IN[N5] = OUT[N4] = \{d2,d3,d4\}
\]

Applying transfer:

\[
OUT[N5] =
\{d4\} \cup
(\{d2,d3,d4\} \setminus \{d2\})
= \{d3,d4\}
\]

This is already the `OUT[N5]` obtained in Step 6. There is no change, so N3 is not enqueued. The worklist is empty:

```text
[]
```

The algorithm terminates.

## 7. Fixed-Point Result

Final IN and OUT sets:

| Node | Final IN | Final OUT |
| --- | --- | --- |
| N1 | ∅ | {d1} |
| N2 | {d1} | {d1,d2} |
| N3 | {d1,d2,d3,d4} | {d1,d2,d3,d4} |
| N4 | {d1,d2,d3,d4} | {d2,d3,d4} |
| N5 | {d2,d3,d4} | {d3,d4} |
| N6 | {d1,d2,d3,d4} | {d1,d2,d3,d4} |

### 7.1. Interpretation by Variable at the Use Site

At N6, the statement `consume(x, y)`:

| Variable | Reaching definitions | Reason |
| --- | --- | --- |
| `x` | d1, d3 | Can exit before the loop or after at least one body execution |
| `y` | d2, d4 | Can exit before the loop or after at least one body execution |

The set `IN[N6]` contains all four definitions because it is the union of definitions for both variables. When interpreting, always remember `d1, d3` define `x`; `d2, d4` define `y`.

### 7.2. Why Is This a Fixed Point?

Verify the equations at every node:

- N1: `IN = ∅`, `OUT = {d1}` matches boundary and transfer.
- N2: `IN = OUT[N1] = {d1}`, `OUT = {d1,d2}`.
- N3: `IN = OUT[N2] ∪ OUT[N5] = {d1,d2} ∪ {d3,d4} = D`, `OUT = D`.
- N4: `IN = OUT[N3] = D`, `OUT = {d3} ∪ (D \ {d1}) = {d2,d3,d4}`.
- N5: `IN = OUT[N4] = {d2,d3,d4}`, `OUT = {d4} ∪ (IN \ {d2}) = {d3,d4}`.
- N6: `IN = OUT[N3] = D`, `OUT = D`.

Every equation is satisfied. No node remains to recompute, so this state is the fixed point of this dataflow equation system.

## 8. Why Must a Node Re-run When Its Predecessor Changes?

A common implementation bug is evaluating each node exactly once in source order. In a CFG with a loop, that order does not guarantee predecessors already hold their final states.

In our example:

- The first time N3 is computed, `OUT[N5]` is still empty.
- Afterward N5 produces `d4`.
- Back edge N5 → N3 changes `IN[N3]`.
- N3 changes OUT, causing N4 and N6 to change.
- N4 changes OUT, so N5 must be checked again.

If successors are not enqueued after OUT changes, the analyzer retains stale results:

```text
IN[N3] = {d1,d2}
OUT[N3] = {d1,d2}
IN[N6] = {d1,d2}
```

That result misses `d3, d4` from loop iterations and fails to satisfy the equation at N3.

**The worklist is not just a way to order computations. It is the mechanism ensuring every affected dependency gets recomputed.**

## 9. Checking Monotonicity and Termination Conditions

### 9.1. Monotone Transfer Function

For reaching definitions:

\[
f_n(X) = GEN[n] \cup (X \setminus KILL[n])
\]

If:

\[
A \subseteq B
\]

then:

\[
f_n(A) \subseteq f_n(B)
\]

Because removing the same KILL set from two sets under inclusion preserves inclusion, and then taking the union with fixed GEN preserves it as well.

Join by union is also monotone. Thus, updates starting from bottom in this may-analysis problem only add information and never discard valid information already propagated to a node.

### 9.2. Finite Lattice

The universe has only four definitions, so each `OUT[n]` is one of 16 subsets. With a finite CFG and monotone transfers, iteration converges after finitely many information increases.

In this lesson no widening is needed because the reaching definitions domain is finite. Domains such as intervals can have infinite ascending chains; in those cases an analyzer may require widening or another convergence strategy.

### 9.3. Exact Stopping Condition

The stopping condition is not:

- Having visited every node once.
- Having run a fixed number of rounds.
- Seeing no new findings in one scan.
- The build command returning exit code 0.

The stopping condition of a worklist is:

1. The worklist is empty.
2. Every node has been recomputed after the last change of any predecessor.
3. All IN and OUT equations are stable.

If iteration limits or timeouts trigger before reaching this condition, the result must be treated as partial/unknown per analyzer policy, rather than claiming a fixed point.

## 10. Does Worklist Order Change the Result?

We used FIFO starting from entry. Another implementation might:

- Use a stack (LIFO).
- Prioritize reverse postorder for forward analysis.
- Use a priority queue ordered by loop depth.
- Start with all reachable nodes.

These choices can vary how many times nodes are processed. If N5 is processed before N3 has data, a node may be computed an extra time; with a better order, some intermediate updates are avoided.

Given the same CFG, boundary conditions, domain, and monotone transfer functions on a suitable lattice, a fair worklist schedule (one that does not starve a node needing processing) converges to the same least fixed point when starting from bottom under standard iteration.

Do not compare the speed of two analyzers merely by dequeue counts on a small CFG. Real analyzers also incur costs for parsing, call graphs, heap abstraction, summaries, caching, solvers, and reporting.

## 11. From Reaching Definitions to Other Analyses

The worklist skeleton remains the same; what changes primarily are domain, join, and transfer function.

| Analysis | Abstract value | Common join | Transfer example |
| --- | --- | --- | --- |
| Reaching definitions | Set of definition IDs | Union | GEN/KILL |
| Live variables | Set of variables still needed | Union | USE/KILL |
| Constant propagation | UNDEF, constant, NAC | Constant compare/merge | Assign constant or evaluate expression |
| Nullness | NULL, NON_NULL, MAYBE_NULL | State merge | Assignment, null check |
| Taint | Untrusted data labels | Union/merge labels | Source, propagation, sanitizer, sink |
| Interval | Range [min,max] | Hull/join | Arithmetic and guards |

### 11.1. Nullness

A node may receive state:

```text
IN[n] = {x -> NON_NULL}
```

If a predecessor gives `x = NULL`, the join at a merge node can become:

```text
NULL ⊔ NON_NULL = MAYBE_NULL
```

A null-dereference rule uses this state to decide whether to report. When a null check or assignment changes state, successors must be enqueued just as in the reaching definitions example.

### 11.2. Taint Analysis

A source such as a request parameter can create a taint label. As data flows through methods, transfer functions propagate labels; a valid sanitizer can transform labels within a specific context; sinks inspect incoming data.

If a library model changes, transfer functions or method summaries can change, requiring many downstream nodes to be recomputed. Cached summaries must not be reused if input models/versions have changed.

### 11.3. Constant Propagation

If a variable receives two different values on two branches, join can transition its state to `NAC` (not a constant) in the constant propagation domain. If a loop changes a value each iteration, the worklist must propagate state across the back edge until stable or apply appropriate widening/abstraction.

## 12. Common Mistakes When Tracing a Worklist by Hand

| Mistake | Why is it wrong? | How to check |
| --- | --- | --- |
| Forgetting the back-edge predecessor | Drops information from the loop | For each node, list all Preds completely |
| Taking only one predecessor | Loses branches at merges | Compute union/intersection per the analysis |
| Confusing GEN and KILL | Keeps overwritten definitions or removes wrong variable | Explicitly note which variable each definition writes |
| Killing all definitions in a node | Can remove definitions of unrelated variables | KILL contains only competing definitions of the same variable |
| Not enqueuing successors | Downstream states stay stale | Every time OUT changes, check Succ |
| Enqueuing the entire graph every step | May be correct yet wasteful and hides dependencies | Enqueue only affected successors |
| Stopping after one pass | Loop has not converged | Verify equations at every node |
| Treating unknown as empty | Loses unknown information | Distinguish bottom from unknown/top per domain |
| Confusing may and must analysis | Uses wrong join | Ask whether the question is "may" or "must" |
| Comparing sets as ordered strings | Sets are unordered | Compare sets by membership |

### 12.1. Bottom Is Not Unknown

In reaching definitions:

- `∅` means no definition is known to reach under the current state/boundary.
- `D` means all definitions in the universe may reach—the top of the domain.

In other analyzers, unknown may be a distinct abstract value or represented by top. Do not arbitrarily use an empty set to represent "unresolved method"; doing so can drop taint/alias or nullness flows.

## 13. Practice Computing by Hand on a Merge Branch

Before viewing the answer, try a small problem:

```java
int score = 0;       // a
if (premium) {
    score = 10;      // b
} else {
    score = 5;       // c
}
use(score);
```

CFG has entry node A, branches B/C, and merge D.

Universe:

\[
D_f = \{a,b,c\}
\]

GEN/KILL:

| Node | GEN | KILL |
| --- | --- | --- |
| A | {a} | {b,c} |
| B | {b} | {a,c} |
| C | {c} | {a,b} |
| D | ∅ | ∅ |

At merge:

\[
IN[D] = OUT[B] \cup OUT[C]
\]

Since the two branches are independent:

\[
OUT[B] = \{b\}, \quad OUT[C] = \{c\}
\]

Thus:

\[
IN[D] = \{b,c\}
\]

`a` does not reach D because both branches reassign `score`. This example shows that union join retains definitions reachable from at least one predecessor, while KILL applies separately along each branch.

## 14. Guided Exercise: Fill Out the Worklist Yourself

Re-compute the loop example in Section 2 by covering the result table in Section 6. For each dequeue, write:

```text
Step:
Node:
IN from predecessors:
GEN:
KILL:
OUT:
OUT changed?:
Successors enqueued:
Queue after update:
```

Hints:

1. Do not process N3 a second time before N5 creates `d4`.
2. When returning to N3, union `OUT[N2]` and `OUT[N5]`.
3. When N4 receives `d4`, it does not kill `d4`, because N4 only writes `x`.
4. N5 on its final step may be processed yet produce no change in OUT.
5. Stop when the queue is empty, then substitute final results into every equation to verify.

### 14.1. Quick-Check Answer

FIFO worklist from entry yields node sequence:

```text
N1, N2, N3, N4, N6, N5, N3, N4, N6, N5
```

Final OUTs:

```text
N1 = {d1}
N2 = {d1,d2}
N3 = {d1,d2,d3,d4}
N4 = {d2,d3,d4}
N5 = {d3,d4}
N6 = {d1,d2,d3,d4}
```

If your dequeue sequence differs, it is not necessarily wrong: successor ordering, FIFO/LIFO, and worklist initialization can vary. Compare the fixed point and verify every equation rather than comparing only step order.

## 15. Extension Exercises

### Exercise 1 — Add an Assignment in the Loop

Add `x = 100` between N4 and N5, assigning new definition `d5`.

Do the following:

1. Update the universe.
2. Compute KILL of `d5`.
3. Add the node to the CFG.
4. Re-run the worklist.
5. Determine under what condition `d3` can reach N6.

**Suggested Answer:** `d5` writes `x`, so it kills `d1` and `d3`. `d3` can reach N6 only if an exit path occurs after N4 but before the new node, if such a path exists in the CFG. If every path from N4 to exit passes through node `d5`, then `d3` does not reach exit.

### Exercise 2 — Switch to Live Variables

With the same CFG, change the question to: which variables will still be used in the future at each node?

Determine:

- Is this a backward analysis or a forward analysis?
- Is `OUT[n]` computed from successors or predecessors?
- Does join use union or intersection for live-variable may analysis?
- How does the transfer function use USE and DEF?

**Suggested Answer:** Live variables is a backward may analysis:

\[
OUT[n] = \bigcup_{s \in Succ(n)} IN[s]
\]

\[
IN[n] = USE[n] \cup (OUT[n] \setminus DEF[n])
\]

The worklist should enqueue predecessors when a node's IN changes.

### Exercise 3 — Add a Branch

Inside the loop body, replace `x = x + y` with:

```java
if (reset) {
    x = 0;       // d3
} else {
    x = x + y;   // d5
}
```

Create separate nodes for both branches and a merge before N5. Compute reaching definitions at the merge and at the back edge.

**Suggested Answer:** Both branches generate different definitions of the same variable `x`. At the merge, IN is the union of both OUTs; both definitions can reach. With the loop, that union continues propagating across the back edge.

## 16. Checking the Fixed Point with Pseudocode

You can use the pseudocode below to double-check hand-calculated tables:

```text
changed = true

while changed:
    changed = false

    for n in nodes:
        oldIN = IN[n]
        oldOUT = OUT[n]

        if n == ENTRY:
            IN[n] = {}
        else:
            IN[n] = union(OUT[p] for p in Pred[n])

        OUT[n] = GEN[n] union (IN[n] minus KILL[n])

        if IN[n] != oldIN or OUT[n] != oldOUT:
            changed = true
```

This is a simple full-node iteration for verification. It is not an optimal worklist, yet on small CFGs it helps catch mistakes in manual calculations.

Difference:

- **Full sweep:** visits every node on every round, even unaffected nodes.
- **Worklist:** recomputes only nodes enqueued because a relevant predecessor changed.

Both approaches yield the same fixed point if they use the same equations, initialization, and convergent schedules. Worklist is usually cheaper on large/sparse CFGs.

## 17. Checklist for Solving a Worklist Problem

Before computing:

- Draw the CFG and mark entry/exit.
- List all edges, especially back edges.
- Record Pred and Succ for each node.
- Determine forward vs. backward analysis.
- Determine may vs. must analysis.
- Lock down the abstract domain, order, and join.
- Compute GEN/KILL or transfer functions.
- Set boundary conditions and initial states.
- Choose a worklist policy.

While computing:

- Compute IN from the exact predecessors/successors per analysis direction.
- Apply transfer functions in the proper order.
- Compare old and new states.
- Enqueue only affected dependent nodes.
- Avoid skipping nodes already queued in a way that creates unnecessary duplicates.
- Track the queue to avoid losing order.

When stopping:

- Queue is empty.
- No state continues changing.
- Substitute final states into all equations.
- Verify boundary conditions.
- Record abstraction and path feasibility limitations.

## 18. Self-Check Questions

**Question 1.** What question does reaching definitions answer?

**Answer:** Which assignments could be the most recent definition of a variable at a node along at least one path reaching that node.

**Question 2.** Why is reaching definitions a may analysis?

**Answer:** It keeps a definition if that definition can arrive via at least one predecessor; join is usually union.

**Question 3.** How many abstract values are in the example's domain?

**Answer:** There are four definitions, so the powerset domain has 2^4 = 16 subsets.

**Question 4.** Which nodes is `IN[N3]` computed from?

**Answer:** N2 and N5, because both are predecessors of N3; N5 is a back edge.

**Question 5.** Why does `d3` kill `d1` yet not kill `d2`?

**Answer:** Both `d3` and `d1` define `x`; `d2` defines `y`, which is not overwritten by an assignment to `x`.

**Question 6.** When must successors be enqueued?

**Answer:** When the current node's OUT changes and successors may receive a new IN.

**Question 7.** In step 7, why does `IN[N3]` contain all four definitions?

**Answer:** It is the union of `{d1,d2}` from N2 and `{d3,d4}` from N5.

**Question 8.** Why does `OUT[N5]` not change in step 10?

**Answer:** `IN[N5]` is already `{d2,d3,d4}`; transfer kills `d2` and generates `d4`, still yielding `{d3,d4}`.

**Question 9.** Why can `d1` and `d2` reach N6?

**Answer:** The loop can execute zero times, so the false edge from N3 can go directly to N6.

**Question 10.** What does an empty worklist mean?

**Answer:** No nodes remain waiting to be processed; provided every state change enqueued dependents and none were starved, all equations have stabilized.

**Question 11.** Is visiting every node once sufficient for a CFG with a loop?

**Answer:** No. Back edges can bring new information back to already-processed nodes, requiring recomputation.

**Question 12.** Must FIFO and LIFO produce the exact same number of dequeues?

**Answer:** No. Intermediate processing order can differ.

**Question 13.** With suitable monotone lattice and transfers, can a fair worklist schedule converge to the same least fixed point?

**Answer:** Yes, given the same initialization and equation system, provided the algorithm keeps processing every affected node until stable.

**Question 14.** Why does reaching definitions not tell the concrete value of `x` at N6?

**Answer:** The domain stores only definition IDs, not constants or value expressions.

**Question 15.** If timeout occurs before the queue empties, can we report a fixed point?

**Answer:** No. The result is partial/unknown per policy; convergence of the equations has not been proved.

**Question 16.** In which direction does live variables propagate information?

**Answer:** Backward, from successors to predecessors; when IN changes, enqueue predecessors.

**Question 17.** Does `∅` always mean unknown?

**Answer:** No. In reaching definitions, `∅` is bottom/no definitions; unknown must be represented according to the specific domain.

**Question 18.** Why can full-sweep produce the same result yet cost more than a worklist?

**Answer:** Full-sweep recomputes every node on every round; a worklist computes only affected nodes.

## Key Takeaways

- **A worklist iterates transfer functions along CFG dependencies**; when a node's OUT changes, successors may need recomputation.
- For reaching definitions, IN is the union of OUT across all predecessors; `OUT = GEN ∪ (IN − KILL)`.
- **Back edges carry information back to already-processed nodes**; you cannot stop after a single pass in source order.
- A fixed point is reached when the worklist is empty and all IN/OUT equations are satisfied; timeouts or iteration caps are not proof of convergence.
- FIFO/LIFO order affects intermediate processing counts; under suitable lattice/transfer conditions and a fair schedule, the fixed-point solution does not depend on that order.
- The same mechanism is used in nullness, constant propagation, taint, and many source/bytecode analyses; domain, join, and transfer functions determine what the results mean.
