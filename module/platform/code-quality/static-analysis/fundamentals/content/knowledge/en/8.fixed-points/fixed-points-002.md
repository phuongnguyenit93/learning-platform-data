# What Is a Fixed Point in a System of Data-Flow Equations?

## Learning Objectives

When a program contains loops, the analysis result at the loop header depends on values **fed back from the end of the loop**. Accurate analysis cannot be done by simply stepping through each line of code once: one computation step can produce new information, and that information changes the results of blocks that were already analyzed earlier. A **fixed point** is a state where re-solving the data-flow equations no longer changes the results.

After this lesson, you can:

- Explain why `IN[B]` and `OUT[B]` equations depend on each other when the control-flow graph (CFG) contains cycles.
- State the concepts of **fixed point**, **least fixed point**, and the role of ordering on an abstract domain.
- Compute by hand the iterations of **reaching definitions** on a Java loop.
- Distinguish forward and backward analyses, and understand the principles of the **worklist** algorithm and convergence conditions.
- Explain when **widening** is needed, why convergence does not mean absolute precision, and how to connect results to security and code-quality warnings.

This lesson belongs to the **Fixed Points** chapter of the Java source and bytecode static analysis module. The examples aim to clarify the iteration and convergence mechanics of *data-flow analysis*, without requiring you to build a complete compiler.

## 1. Why Is a Single-Pass Analysis Insufficient?

Consider the Java code:

```java
static int countUp(int limit) {
    int count = 0;                 // d0: first definition
    while (count < limit) {
        count = count + 1;         // u1: reads old count; d1: new definition
    }
    return count;                  // u2: reads count
}
```

Suppose we want to know **which assignments can produce the value read** at `return count`.

- If `limit <= 0`, the loop does not run, and `return count` reads the value from **d0**.
- If `limit > 0`, the loop can run, and the final read takes the value from **d1** in some iteration.
- At the `count < limit` condition, `count` may come from d0 upon initial entry or from d1 when returning from the loop body.

A single scan from the start of the method can discover d0 and then encounter d1, but it must **go back to the loop condition** to update the information brought by d1. Nested loops can cause information to propagate across multiple cycles before stabilizing.

Note: d1 is **one static definition site**, even though that statement may execute many times. Reaching definitions keyed by statement location sets does not create a fresh d1 label for each runtime execution.

### 1.1. CFG of the example

For readability, split the code into four basic blocks:

```mermaid
flowchart TD
    E([Entry]) --> B1["B1: count = 0 (d0)"]
    B1 --> B2{"B2: count < limit?"}
    B2 -->|True| B3["B3: count = count + 1 (u1, d1)"]
    B3 -->|Back edge| B2
    B2 -->|False| B4["B4: return count (u2)"]
    B4 --> X([Exit])
```

At **B2**, information arrives from both **B1** and **B3**. Yet the information at B3 itself depends on information from B2. This is a **cyclic dependency**: a block's output feeds back as input to itself along CFG edges.

This dependency system cannot be solved by evaluating once in source-line order; it requires an **iterative mechanism until stabilization**.

## 2. Data-Flow Equations Form a Dependency System

Let:

- `IN[B]`: analysis information **immediately before** block B.
- `OUT[B]`: analysis information **immediately after** block B.
- `Pred(B)`: set of **predecessor blocks** with a CFG edge entering B.
- `Succ(B)`: set of **successor blocks** with a CFG edge leaving B.
- `F_B`: **transfer function** describing the effect of the statements in B.
- `⊔`: **join** operator, combining information arriving from multiple paths.

In a **forward analysis** of the "may happen" (*may analysis*) kind, the general form is:

```text
IN[B]  = join(OUT[P] for all P in Pred(B))
OUT[B] = F_B(IN[B])
```

The equations state that information at the start of each block is determined by preceding blocks; information at the end of a block is determined by applying the statements inside the block to that input description.

### 2.1. An assignment can generate and kill definitions

In **reaching definitions**, each piece of information is a **set of definition-site labels**, such as `{d0, d1}`. For block B:

- `GEN[B]`: definitions in B that can reach the **end of B** without being overwritten by another definition in B.
- `KILL[B]`: older definitions of variables that B reassigns, which therefore cannot continue past the end of B.
- `OUT[B] = GEN[B] ∪ (IN[B] − KILL[B])`.
- `IN[B] = ⋃ OUT[P]` over all predecessors P.

```text
IN[B]  = ⋃ OUT[P]                     (P ∈ Pred(B))
OUT[B] = GEN[B] ∪ (IN[B] − KILL[B])
```

This is a **may analysis**, so it uses **set union `∪`**: a definition is considered able to reach B if there exists at least one modeled path bringing it there without being overwritten.

For the `countUp` method:

| Block | `GEN` (for variable `count`) | `KILL` (for variable `count`) | Meaning |
| --- | --- | --- | --- |
| B1 | `{d0}` | `{d1}` | Assigning `count = 0` makes d0 the current definition |
| B2 | `∅` | `∅` | Only reads `count` to check the condition |
| B3 | `{d1}` | `{d0}` | Reads old value then assigns new value d1 |
| B4 | `∅` | `∅` | Only reads `count` to return |

The `GEN/KILL` sets in this table consider only the **two definitions d0 and d1** of variable `count`. With multiple variables, the global universe also includes parameter definitions and other variables.

### 2.2. Concrete equations of the CFG

With B1 entered from `Entry` and an empty analysis boundary for local definitions of `count`:

```text
OUT[B1] = {d0}

IN[B2]  = OUT[B1] ∪ OUT[B3]
OUT[B2] = IN[B2]                // B2 does not assign count

IN[B3]  = OUT[B2]
OUT[B3] = {d1}                 // d1 overwrites d0

IN[B4]  = OUT[B2]
OUT[B4] = IN[B4]                // B4 only reads and returns
```

Substituting the formulas into each other:

```text
IN[B2] = {d0} ∪ {d1} = {d0, d1}
```

This is the **final solution** in this simple example. However, for large CFGs or complex transfer functions, manual algebraic substitution is not always feasible. The analyzer solves the equation system with a general iterative algorithm.

## 3. Fixed Point: Result Unchanged After Recomputation

Given an analysis state transformation `F`, a **fixed point** is a value `X` satisfying:

```text
F(X) = X
```

For a system of data-flow equations across multiple blocks, `X` is not necessarily a single number or single set; it can be a **vector containing all IN/OUT sets** across every block:

```text
X = (IN[B1], OUT[B1], IN[B2], OUT[B2], ...)
```

The function `F` takes the current result vector, recomputes the equations by propagating and merging information, and produces a new vector. When all equations are satisfied with no changes, a fixed point is reached.

### 3.1. An analysis fixed point is not a quiescent runtime state

These are two different ideas:

- **The running program** may keep looping, incrementing variables, mutating the heap, or handling requests forever.
- **The static analysis algorithm** reaches a fixed point when the **abstract description of possibilities** has stabilized after passes over the CFG.

For example, `countUp` can loop millions of times; reaching definitions still only needs the two labels d0 and d1 to describe which assignment sites can reach, so the algorithm can converge very quickly.

### 3.2. Why do we specify "least fixed point"?

In a system of equations over an ordered domain, **there may be multiple fixed points**. We typically want the **least fixed point** (**LFP**) with respect to the information ordering of the chosen domain.

In reaching definitions:

- The domain is subsets of the finite definition set `D`, denoted `P(D)`.
- The ordering is **set inclusion**: `A ⊆ B`.
- `⊥ = ∅` is the least element: initially no definitions are known to reach.
- Join is **set union** `A ∪ B`.

Because all transfer functions in reaching definitions are designed to be **monotone**, starting from `⊥` and iteratively propagating information according to the rules gradually approaches the least solution, provided the domain's and schedule's convergence conditions hold.

Why is "least" useful? For instance, assigning `{d0, d1}` to **every block** is an overly broad description that might satisfy certain inclusion constraints while creating many unrealistic def-use paths. LFP strives to retain **only those definitions actually derivable** from the equations on the given CFG model and boundary values.

**Note:** "least" here is according to the **abstract domain ordering**, which does not necessarily mean "an exact description of concrete executions." A fixed point can still include infeasible paths if transfer/join operators approximate too broadly.

## 4. Hand-Tracing Iterations to the Fixed Point

Let us reuse the four blocks B1–B4. For illustration, initialize information about d0, d1 at all blocks to `∅`, then update sequentially B1 → B2 → B3 → B4. When returning to B2, the update from B3 will propagate to B4.

### 4.1. First round: only d0 propagates to the condition

- **B1:** assigns `count = 0` → `OUT[B1] = {d0}`.
- **B2:** receives `{d0}` from B1; B3 has no result yet, so `IN[B2] = {d0}`.
- **B3:** receives `{d0}`, reads `count`, then assigns d1 → `OUT[B3] = {d1}`.
- **B4:** receives current information `{d0}` from B2 → `IN[B4] = {d0}`.

Right after round 1, B3 already has `{d1}`, but **B2 has not been recomputed** with the data sent back by B3. We cannot stop yet.

### 4.2. Next round: d1 returns to the loop header

- B2 receives `OUT[B1] ∪ OUT[B3] = {d0} ∪ {d1} = {d0, d1}`.
- B2 passes that entire set to both the loop-body branch and the exit branch.
- B3 still assigns d1, so `OUT[B3]` remains `{d1}`.
- B4 receives `{d0, d1}` from B2; information at the `return` statement is updated.

### 4.3. Subsequent round: no more new information

Recomputing B2:

```text
IN[B2] = OUT[B1] ∪ OUT[B3]
       = {d0} ∪ {d1}
       = {d0, d1}
```

This set **does not differ from the previous round**. No block changes its `IN/OUT` upon re-solving, so the system reaches a fixed point.

| Block and quantity | After round 1 | After round 2 | After round 3 |
| --- | --- | --- | --- |
| `OUT[B1]` | `{d0}` | `{d0}` | `{d0}` |
| `IN[B2]` | `{d0}` | `{d0, d1}` | `{d0, d1}` |
| `OUT[B2]` | `{d0}` | `{d0, d1}` | `{d0, d1}` |
| `OUT[B3]` | `{d1}` | `{d1}` | `{d1}` |
| `IN[B4]` | `{d0}` | `{d0, d1}` | `{d0, d1}` |

The iteration count here depends on the **traversal order** chosen for illustration. An algorithm with a different priority may reach the same solution in a different number of rounds; the essential thing is **no further changes**, not the exact iteration number.

### 4.4. Interpreting the solution

```text
IN[B4] = {d0, d1}
```

This means that at `return count`, the definition supplying the value can be d0 **or** d1, depending on the execution path. It does **not** mean both assignments simultaneously supply the returned value in a single call.

Distinguish between:

- **May reach the read site (may-reach):** a definition exists on at least one modeled path.
- **Must always hold (must):** a fact true on all relevant paths, typically requiring a meet operator and different boundary conditions.
- **Actual integer value:** to know what `count` equals, we must add interval/constant/relational analysis with `limit`; reaching definitions knows only **assignment sites**, not exact values.

## 5. Information Lattices Explain Iteration

More generally, data-flow analysis operates over a **domain with an information ordering**. For the definition set `D = {d0, d1}`, the elements are:

```text
∅, {d0}, {d1}, {d0, d1}
```

This can be visualized as a **lattice**:

```mermaid
flowchart TD
    T["{d0, d1}"]
    A["{d0}"]
    B["{d1}"]
    O["∅"]
    O --> A
    O --> B
    A --> T
    B --> T
```

Edges in this diagram represent **inclusion ordering** (not CFG edges). `{d0}` and `{d1}` are incomparable by inclusion, yet both lie below `{d0, d1}`.

### 5.1. Key components

| Component | Meaning in reaching definitions | Role during iterative solving |
| --- | --- | --- |
| **Domain `L`** | `P(D)`: sets of definitions | Space of possible results |
| **Order `⊑`** | `A ⊆ B` | New information typically expands the reachable set |
| **Bottom `⊥`** | `∅` | Initial state for blocks with no reaching info yet |
| **Join `⊔`** | `A ∪ B` | Combines definitions from multiple predecessors |
| **Transfer `F_B`** | `GEN[B] ∪ (X − KILL[B])` | Describes effect of assignments in B |
| **Monotonicity** | `A ⊆ B ⇒ F_B(A) ⊆ F_B(B)` | Larger input does not unexpectedly shrink output |
| **Fixed point** | Every `IN/OUT` satisfies equations again | Point where the algorithm can stop |

**Monotonicity** does not mean "every value increases forever." It states that **transfer functions preserve the information ordering**; when supplied with a broader input, the output must not violate this ordering.

### 5.2. Why do finite analyses usually converge?

If `D` has `n` definition labels, `P(D)` has `2^n` elements, but the **maximum length of a strictly ascending chain** is at most `n + 1` elements: you cannot keep adding new labels forever to a finite set.

With monotone transfer functions, set union, and updates that only grow sets under `⊆`, each result variable can change only finitely many times. Therefore, a properly organized iterative algorithm terminates.

This **does not say** the analyzed program itself terminates at runtime, nor does it mean the analysis algorithm is cheap: the number of blocks, definitions, set sizes, and edges can still be large.

## 6. The Worklist Algorithm Replaces Scanning the Whole Graph

A practical analyzer does not necessarily scan **every block** on every iteration. The **worklist algorithm** keeps track of blocks that need recomputation when a predecessor changes information.

Simple pseudocode for forward reaching definitions analysis:

```text
for each block B:
    IN[B]  = ∅
    OUT[B] = ∅

worklist = all reachable blocks considered (Entry prioritized)

while worklist is not empty:
    B = pop a block from worklist

    incoming = union(OUT[P] for each predecessor P of B)
    if B is Entry:
        incoming = merge(incoming, boundaryInformation)

    newOut = GEN[B] union (incoming - KILL[B])

    if incoming != IN[B] or newOut != OUT[B]:
        IN[B] = incoming
        OUT[B] = newOut
        if newOut changed:
            add successors of B to worklist
```

This is **intentional pseudocode**, not a complete optimized implementation. In practice, initialization, method-entry information, unreachable-block handling, queue structure, and change detection must match the analysis direction and each framework's conventions.

**Key point:** a block is recomputed **when its input may have changed**. When no blocks remain to be processed, the result is stable under the update rules.

### 6.1. What effect does the scheduling order have?

- **Forward analysis:** processing from entry roughly along CFG direction, such as reverse postorder, generally helps information spread quickly to downstream blocks.
- **Backward analysis:** typically prioritizes reverse direction so information about reads near the end of the method flows backward to earlier blocks.
- **Loops:** regardless of schedule, back edges can still put already-processed blocks back onto the worklist.

If equations are monotone over a finite domain, boundary values are preserved properly, and all needed updates are processed fairly, different schedules converge to the **same LFP**, though iteration counts and costs may differ.

### 6.2. An "empty worklist" does not automatically mean the analysis is right

Results also depend on:

- Whether the CFG includes all relevant control edges, including exceptions.
- Whether transfer functions accurately model statements/bytecode, aliasing, and APIs.
- Whether merging and initialization match a *may* or *must* question.
- Whether the algorithm drops a change or omits a successor when pushing blocks to the worklist.

An implementation bug in the analyzer can cause the worklist to become empty **too early**. Therefore, one must understand and verify the algorithm's invariants, rather than treating the stopping criterion alone as proof of analysis trustworthiness.

## 7. Backward Analyses Also Need Fixed Points

Not every problem propagates information from entry to exit. For example, **live variable analysis** asks:

> At a given point, can the current value of a variable still be read along some continuing path before being reassigned?

This is a **backward analysis**. With:

- `USE[B]`: variables read in B **before** being defined in B.
- `DEF[B]`: variables defined in B.
- `IN[B]`, `OUT[B]`: sets of live variables at the entry/exit of B.

Basic equations:

```text
OUT[B] = ⋃ IN[S]                       (S ∈ Succ(B))
IN[B]  = USE[B] ∪ (OUT[B] − DEF[B])
```

The analysis propagates information from **successors back to predecessors**, so in a CFG with loops, cyclic dependencies also arise and require iteration to a fixed point.

### 7.1. Example: an assignment overwritten before use

```java
static int compute(boolean enabled) {
    int result = 1;       // d0
    if (enabled) {
        result = 2;       // d1
    } else {
        result = 3;       // d2
    }
    return result;        // u0
}
```

Both branches overwrite `result` before `return`. No normal path uses the value from d0; this is an example of a **dead store** for a local variable. Liveness analysis goes **backward** from `return`, sees that the value from d1/d2 is read, while the old value created by d0 is not live before entering the overwriting branches.

If the `else` branch were removed, the value from d0 **would still be needed** on the `enabled == false` path; a dead-store conclusion would then be wrong. That is why someone inspecting warnings must examine all paths, not just a single overwriting statement in the source code.

### 7.2. Different problems using similar notation with different meanings

| Problem | Elements of `IN/OUT` | Propagation direction | Common merge operator |
| --- | --- | --- | --- |
| Reaching definitions | Set of **definition-site labels** that may reach | Forward | Set union from predecessors |
| Live variables | Set of **variable names** that may be read later | Backward | Set union from successors |
| Definite assignment | Info on variables **definitely assigned on all paths** | Forward | Intersection/meet per domain and problem boundary |
| Available expressions | Expressions whose value is computed and not invalidated on all paths | Forward | Typically intersection at join points |

You cannot copy `∅` initialization and union merging verbatim from may-analysis to every must-analysis. For *must* problems, boundary points, initial values for other blocks, and the meet operator must be properly designed so "on all paths" conclusions make sense.

## 8. Why Can There Be More Than One Fixed Point?

Consider a single-variable system over `D = {d0, d1}`:

```text
F(X) = X ∪ {d0}
```

Both `{d0}` and `{d0, d1}` are fixed points:

```text
F({d0})     = {d0}
F({d0, d1}) = {d0, d1}
```

Yet only `{d0}` is the **least fixed point under set inclusion**. If we start from `∅` and iterate:

```text
X0 = ∅
X1 = F(X0) = {d0}
X2 = F(X1) = {d0}
```

We obtain the LFP without arbitrarily adding d1.

### 8.1. Connection to fixed-point theorems

A mathematical foundation of abstract interpretation is the **Knaster–Tarski theorem**: a monotone function on a complete lattice has a least fixed point (and a greatest fixed point). In finite data-flow problems, iterating from bottom with monotone transfer functions can reach the LFP.

However, the **existence** of a fixed point and the **ability to compute it in finitely many steps** are two distinct requirements. With a domain of infinite height and continuously growing value chains, stepping upward from bottom may not terminate in finitely many rounds. This is why **widening** techniques are needed in many abstract interpretation problems.

### 8.2. Is the model's least fixed point guaranteed to equal real behavior?

Not necessarily. For example, a CFG might keep an infeasible edge because the relationship between two variables is unknown. Reaching definitions will propagate information across that edge if it exists in the model. The LFP is then **the most precise solution with respect to those exact equations and chosen domain**, yet it can still be an **approximation** of the set of concrete behaviors.

Distinguish three levels:

1. Actual Java runtime behavior per the language specification and execution environment.
2. Behavior modeled by the tool's CFG and transfer functions.
3. The fixed point of the equation system over the chosen abstract domain.

A warning can diverge from real behavior because level 2 or 3 loses information, even when the fixed-point solver itself operates completely correctly.

## 9. When an Abstract Domain Has Infinite Ascending Chains: Widening

The domain of **definition sets** above is finite, so propagating and taking set unions reaches a fixed point after finitely many changes. However, many analyses of **numerical values** using a **mathematical integer interval** domain can create unbounded ascending chains.

Consider Java code:

```java
static long grow(long limit) {
    long i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

To discuss interval analysis without overflow, consider the input domain **`0 <= limit <= 1_000_000`**, or use a mathematical model with appropriate bounds. At the loop header, the interval for `i` can grow:

```text
[0, 0] → [0, 1] → [0, 2] → [0, 3] → ...
```

If we only raise the upper bound by 1 each iteration, the number of update rounds before reaching a large limit can be excessive. In an **unbounded** mathematical integer domain, such a chain can continue forever.

### 9.1. What does widening do?

**Widening** uses a conservative update to jump quickly to a broader description:

```text
[0, 0] → [0, 1] → (widen) → [0, +∞]
```

This illustrates widening on mathematical integer intervals; `+∞` is an abstract symbol, **not an actual `long` value**. A Java analyzer must respect `long` overflow and actual operation semantics when constructing transfer functions.

Widening helps the algorithm **converge in finite time** when properly designed, though it can lose information such as "`i <= limit`" or other upper bounds, resulting in more conservative warnings.

### 9.2. Narrowing recovers some information

After widening, a **narrowing** phase can reuse loop conditions to refine the description. For example, guard `i < limit` can supply an upper bound on the **branch entering the loop body**, if a suitable relational model exists.

Narrowing is not guaranteed to regain all lost precision. It is a technique to improve an approximation after a sufficiently conservative stable solution has already been obtained.

### 9.3. Fixed point and post-fixpoint

In abstract interpretation, especially with widening, an analyzer often finds a **post-fixpoint** satisfying:

```text
F#(A) ⊑ A
```

That means applying one more round of the abstract transfer function does not push the state set outside description A. An adequately covering post-fixpoint can suffice as a **safe invariant** for a sound analysis, even if it is not the tightest LFP in the domain.

Do not confuse "stopped thanks to widening" with "found the optimal solution." The important guarantee is coverage and the checked property, subject to the model's assumptions.

## 10. From Fixed Points to Nullness and Security Warnings

Practical relevance is not limited to finding reaching assignments. The same iterative computation structure underlies Java quality and security analyses.

### 10.1. Nullness across loops

```java
static String firstNonBlank(String[] values) {
    String selected = null;
    for (String value : values) {
        if (value != null && !value.isBlank()) {
            selected = value;
            break;
        }
    }
    return selected;
}
```

At `return selected`, `selected` can be `null` if no matching element was found, or a non-`null` `String` if one was found. Nullness analysis must merge paths from the loop and early-exit paths; states passing across the back edge must be updated to a fixed point.

If a caller writes:

```java
int length = firstNonBlank(values).length();
```

there is a risk of `NullPointerException` for arrays containing no valid strings (and the case `values == null` must be checked separately). A "possibly null" warning can be a **real bug**, not just analysis noise.

### 10.2. Taint analysis across multiple paths

```java
String query = request.getParameter("query");
String sql = "SELECT id FROM items WHERE name = '" + query + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
```

Taint analysis uses a domain of trust states and propagates it across assignments and string concatenation. In complex control flow, data from multiple branches or loops is merged until stable.

If taint from an HTTP source can reach an SQL execution site via string concatenation, that is a path to inspect for SQL injection risk. A common remediation is using `PreparedStatement` with placeholders and separate parameter binding:

```java
String sql = "SELECT id FROM items WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, query);
    try (ResultSet rows = ps.executeQuery()) {
        // Process results.
    }
}
```

Fixed points **propagate information within the model**, but warning quality also depends on definitions of sources, sinks, sanitizers, aliasing, libraries, and interprocedural analysis capabilities.

### 10.3. A fixed point does not by itself prove a program is bug-free

An analyzer that reaches a fixed point correctly according to its algorithm can still produce:

- **False positives:** the over-approximating model includes infeasible paths.
- **False negatives:** the tool lacks the corresponding rule, hits depth limits, misses dynamic code/reflection, or fails to model an API.
- **Assumption errors:** runtime environment differs from assumptions, annotations are wrong, or arithmetic/exception modeling lacks accuracy.

Thus, "no further change in analysis data" is a criterion to **stop computation**, not a certificate that all system behaviors are correct.

## 11. Reading Analysis Results in Java IDEs, Builds, and CI

When using PMD, SpotBugs, SonarJava, or specialized checkers, developers usually do not see internal `IN/OUT` iteration loops. Still, understanding fixed points helps interpret messages as follows:

| Hypothetical message | What to check | Role of fixed point |
| --- | --- | --- |
| "Value may be null after loop" | Is there a loop exit path where the variable was not assigned a non-null value? | Merges info from all loop and exit paths in the model |
| "Definition may reach use" | Does an assignment on some branch/cycle supply a value to the read? | Propagates definition sets across back edges until stable |
| "Possible division by zero" | On paths reaching division, does the value interval contain 0? | Computes abstract bounds across branches and loops |
| "Potential SQL injection" | Does an untrusted source have a path to a sink? | Propagates taint state across multiple blocks/edges |
| "Analysis reached resource limit" | Did the tool finish computing properly, or lose information due to a cap? | Do not treat a resource-limited result as proof of bug absence |

When investigating a warning, read the **specific path, assumptions, and rule details**. When a tool says "possibly," it may reflect over-approximation, or simply that it lacked enough information to narrow the result.

In a Maven project, you can run the build lifecycle:

```bash
mvn -B clean verify
```

This command only runs plugins/goals that are declared or bound. **It does not automatically enable every analyzer**; bytecode analyzers like SpotBugs also need compiled `.class` files. With Gradle and IDEs, corresponding configuration is needed for consistent results.

A sound workflow is: **compile → static analysis → test boundary inputs → review requirements and warnings → run CI**. If a rule produces many false warnings, review configuration, annotations/contracts, or scoped suppressions with explanations rather than disabling analysis wholesale.

## 12. Self-Check Exercises

### Exercise 1 — Compute LFP on a finite set

Given `D = {a, b, c}` and function:

```text
F(X) = X ∪ {a, c}
X0 = ∅
```

**Task:** compute `X1`, `X2`, and identify the least fixed point.

**Answer:** `X1 = {a, c}`; `X2 = {a, c}`. The least fixed point is `{a, c}`; the set `{a, b, c}` is also a fixed point but broader.

### Exercise 2 — Determine reaching definitions after a loop

```java
static int countUp(int limit) {
    int count = 0;             // d0
    while (count < limit) {
        count = count + 1;     // d1
    }
    return count;              // u
}
```

**Task:** which definitions can reach u, and why must we iterate across the back edge?

**Answer:** d0 if the loop does not run, d1 if the loop runs at least once and exits. d1 is discovered only after analyzing the loop body; it must be propagated back to the condition to merge with d0 and then update the read site in the exit block.

### Exercise 3 — Check the stopping criterion

Suppose an analyzer runs one pass and obtains:

```text
IN[B2] = {d0}
OUT[B3] = {d1}
```

While B3 has a back edge to B2.

**Question:** can it stop yet?

**Answer:** no. B2's equation requires `IN[B2] = OUT[B1] ∪ OUT[B3]`; if `OUT[B1] = {d0}`, then `IN[B2]` must be `{d0, d1}`. The current result does not yet satisfy the equation system.

### Exercise 4 — Distinguish may and must

After an `if/else`, variable `result` is assigned in one branch but not in the other. A may-analysis yields a set containing the definition from the assigned branch.

**Question:** can we conclude `result` is definitely assigned on all paths?

**Answer:** no. "There exists at least one path with a definition" differs from "every path has defined it." You must use definite assignment analysis with appropriate merge operators and boundary conditions. Java also enforces its own compile-time definite assignment rules for local variables.

### Exercise 5 — Widening and precision

An interval analysis of `i` in a loop keeps expanding its upper bound:

```text
[0, 0], [0, 1], [0, 2], ...
```

**Question:** what does widening help with? Why might you subsequently see an "index may be out of bounds" warning even though the code has a guard?

**Answer:** widening accelerates or guarantees convergence by expanding the interval, potentially becoming `[0, +∞]` in the mathematical domain. When bound information is lost, the analyzer may fail to prove the safety condition. Check the guard, analysis domain, and narrowing/relational techniques to triage the warning.

### Exercise 6 — Avoid confusing fixed point with runtime behavior

A Java service has an infinite request-listening loop. The analyzer computes reaching definitions and reaches a fixed point after a few rounds.

**Question:** does that prove the service terminates by itself? Why?

**Answer:** no. A fixed point is the stability of **analysis information** on the CFG, not termination of the loop when the application executes.

### Exercise 7 — Data paths and security

A taint analyzer reached a fixed point and found no path from HTTP input to an SQL sink; however, the application uses reflection to invoke a query-building library that the tool does not model.

**Question:** can we conclude it is safe from SQL injection?

**Answer:** not yet. A fixed point only states that the equations **on the constructed model** have stabilized. Missing sources, sinks, or relationships through reflection can cause false negatives. Inspect the APIs, use parameterized queries, and add appropriate integration tests.

## 13. Key Takeaways

- In data-flow analysis, **`IN/OUT` equations often depend on one another**, especially when the CFG has loops.
- **A fixed point** is a state where recomputing the equation system produces no change: `F(X) = X`. This is a state of the analysis algorithm, not of the running program.
- **Least fixed point (LFP)** is the smallest solution under the abstract domain ordering. For reaching definitions, the domain is definition-label sets, ordering is inclusion, and join is union.
- **Iterative / worklist algorithms** propagate information and re-enqueue blocks whose inputs changed until stable. On a finite lattice with monotone functions and a fair schedule, the process terminates.
- **Forward analyses** like reaching definitions typically take data from predecessors; **backward analyses** like liveness take data from successors. May and must require appropriate merge operators and boundaries.
- For domains with unbounded ascending chains, **widening** helps convergence; **narrowing** may recover partial information. The result after widening can be a post-fixpoint broader than the LFP.
- **Convergence does not mean absolute precision.** Warning quality depends on the CFG, assumptions, library models, abstract domain precision, and checking rules.

When reading or designing a Java static analysis, ask in sequence: **What domain represents the data? How does each block transform information? Which CFG edges create mutual dependencies among blocks? What stable state did iteration reach? What guarantees does the final conclusion have within the model's scope?** These five questions connect fixed-point theory to triaging warnings, avoiding unnecessary false positives, and integrating analysis into IDEs, builds, and CI on solid ground.
