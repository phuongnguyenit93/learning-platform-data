# Monotonicity and Convergence Conditions in an Appropriate Domain

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we use static analysis of Java source code and bytecode to find bugs, security risks, rule violations, and execution paths needing inspection. Many analyses must propagate information over a **control-flow graph** (CFG). When a CFG contains loops, information at the loop header depends on results from previous iterations. Therefore, tools typically have to solve a **system of data-flow equations** by updating states repeatedly.

For this process to produce meaningful results and terminate in finite time, two foundational ideas are:

- **Monotonicity** of transfer functions, join functions, and the global operator: adding input information along the abstract order does not cause output to move backward in that order.
- **Convergence conditions** of the state sequence: the abstract domain, initialization, update schedule, and acceleration techniques must ensure the algorithm reaches a stable state, called a **fixed point** or an appropriate **post-fixpoint**.

This lesson in the **Fixed Points** chapter explains in detail the relationship among abstract domains, lattices, transfer functions, the worklist algorithm, ascending chains, **finite height**, the **ascending chain condition**, **widening**, and Java analysis outcomes.

## 1. Learning Objectives

After this lesson, you can:

1. Define fixed point, pre-fixpoint, and post-fixpoint, and distinguish an **analysis** fixed point from **program termination**.
2. Describe an ordered abstract domain, `⊥`, `⊤`, the `join` operator, and the condition for an update sequence to be monotonically increasing.
3. Check whether a transfer function is **monotone** under the chosen abstract order.
4. Explain why monotone functions on a finite-height domain allow solving data-flow systems by iterating until stability.
5. Recognize **infinite domain** cases where standard iteration fails to terminate, and know when **widening**, value bounds, or a different domain is needed.
6. Trace several Java loop analysis steps by hand and read tool outputs in IDEs, builds, and CI without confusing `UNKNOWN`, `UNREACHABLE`, or incomplete analysis states.

## 2. What Is a Fixed Point?

Suppose `F` is the information-updating operator of an analysis and `X` is the state holding information across program points. A **fixed point** is a state `X*` satisfying:

```text
F(X*) = X*
```

Put simply, applying the analysis rules one more time **does not change the result**.

For example, in a set domain, the operator:

```text
F(S) = {a} ∪ S
```

gives:

```text
S0 = {}
S1 = {a}
S2 = {a}
```

Thus `{a}` is a fixed point. If you chose `S0 = {a,b}`, it is also a fixed point of the operator above, yet it contains possibility `b` unsubstantiated by the initial input. That is why many analyses seek the **least fixed point** under a chosen ordering rather than picking just any fixed point.

### 2.1. Pre-fixpoint and post-fixpoint

With the abstract ordering `⊑` understood as "describes no more possibilities than," we use the terms:

| Name | Condition | Intuition |
| --- | --- | --- |
| **Fixed point** | `F(X) = X` | Update leaves state unchanged |
| **Pre-fixpoint** | `F(X) ⊑ X` | State `X` is already broad enough to cover results produced by `F` |
| **Post-fixpoint** | `X ⊑ F(X)` | Applying `F` may still add possibilities |

**Terminology note:** Some references use the term *post-fixpoint* for `F(X) ⊑ X`, following a different phrasing convention for "post." In this lesson, to avoid ambiguity from naming conventions, we **always state the inequality explicitly**. In particular, for forward over-approximating analyses, a safe stable result typically requires a stable state `X` such that **`F(X) ⊑ X`**; this is the condition that loses none of the possibilities that updates can generate.

## 3. Abstract Domains and Information Ordering

### 3.1. A lattice is the foundation of merging

Static analysis does not store every concrete state. It groups them into **abstract states**, for example:

- `NULL`, `NONNULL`, `MAYBE_NULL` for nullability;
- `NEG`, `ZERO`, `POS`, and sign sets for integer values;
- `CONST(5)` or `UNKNOWN` for constant propagation;
- `{d1, d2}` for sets of variable definitions reaching a point (*reaching definitions*);
- `[min, max]` for value intervals.

An **ordered domain** `(L, ⊑)` lets us express which state describes fewer or more possibilities. When every pair of states has a **least upper bound** (`join`, denoted `⊔`) and a **greatest lower bound** (`meet`, denoted `⊓`), the domain is a **lattice**.

In a *may* analysis (finding what **can** happen), a natural definition uses set union:

```text
L = P({a, b, c})
A ⊑ B   ⇔   A ⊆ B
A ⊔ B   =   A ∪ B
⊥       =   {}
⊤       =   {a, b, c}
```

A good `join` must retain enough information from all paths. If the first path has `{a}` and the second has `{b}`, the result is `{a,b}`; keeping only `{a}` would lose the possibility from the second path.

### 3.2. Order, bottom, and top depend on the problem

| Concept | Meaning in a may-analysis set domain |
| --- | --- |
| `A ⊑ B` | `A` is a subset of `B` |
| `⊥` | No possibilities/scenarios included yet |
| `⊤` | All possibilities in the considered universe |
| `A ⊔ B` | Merge possibilities of two paths via union |
| `A ⊓ B` | Keep intersection when suitable for filtering |

However, **not every analysis uses this exact ordering and merge operator**. For example, a *must* analysis of properties holding on **all paths** typically merges information at join points using **set intersection**, and may initialize in another direction. When checking monotonicity, you must first fix the **domain, ordering, and equations** of the analysis.

### 3.3. Finite height and ascending chains

An **ascending chain** with respect to `⊑` is:

```text
X0 ⊑ X1 ⊑ X2 ⊑ ...
```

For domain `P({a,b,c})`, a chain could be:

```text
{} ⊂ {a} ⊂ {a,b} ⊂ {a,b,c}
```

Elements cannot be added forever: the domain has only finitely many **strict** ascending steps. A domain has **finite height** when the length of every strictly ascending chain is bounded by a common finite number.

A broader concept is the **ascending chain condition (ACC)**: there exists no infinite strictly ascending chain. ACC suffices for each concrete ascending chain to stabilize, even without a single common finite upper bound on the length of all chains.

This condition relates directly to whether the equation-solving iteration loop can terminate.

## 4. Monotonicity of Transfer Functions

A function `f: L → L` is called **monotone** if:

```text
For all X, Y ∈ L:
    X ⊑ Y  ⇒  f(X) ⊑ f(Y)
```

That is, when the input already includes **more possibilities**, the output must not discard possibilities that a narrower input could produce.

### 4.1. Valid example: GEN/KILL in reaching definitions

In **reaching definitions** analysis, a block can create new definitions (`GEN`) and overwrite old definitions (`KILL`). Transfer function:

```text
f(S) = GEN ∪ (S \ KILL)
```

With fixed `GEN` and `KILL` for the block under consideration, this function is **monotone**:

- If `S1 ⊆ S2`, then `S1 \ KILL ⊆ S2 \ KILL`.
- Unioning the same `GEN` on both sides preserves inclusion.
- Therefore `f(S1) ⊆ f(S2)`.

Example:

```text
GEN  = {d3}
KILL = {d1, d2}
S1   = {d1}
S2   = {d1, d4}     (S1 ⊆ S2)

f(S1) = {d3}
f(S2) = {d3, d4}   (f(S1) ⊆ f(S2))
```

This is a check of **monotonicity under set ordering**, not checking method names or whether numeric values in Java "monotonically increase."

### 4.2. Invalid example: set complement operator

Over domain `P({a})`, consider:

```text
g(S) = {a} \ S
```

Because `{} ⊆ {a}` yet `g({}) = {a}` is **not** a subset of `g({a}) = {}`, `g` is **not monotone**.

Iterating from `{}` yields:

```text
{} → {a} → {} → {a} → ...
```

The algorithm does not converge. This is a mathematical example of a non-monotone operator; it is **not a valid state transition model to apply arbitrarily to Java statements**. It illustrates why having a finite domain alone is insufficient if updates can oscillate.

### 4.3. Distinguishing a "monotone function" from "increasing program values"

```java
int x = 10;
x = x - 3;
```

The concrete value of `x` **decreases**, yet constant-subtraction transfer can still be **monotone in the domain of value sets**:

```text
f(S) = { JavaIntSubtract(v, 3) | v ∈ S }
```

If `A ⊆ B`, certainly `f(A) ⊆ f(B)`. Monotonicity of an **analysis** does not mean every **program** variable must increase.

## 5. Monotonicity of the Entire Equation System

In *forward data-flow analysis*, for each basic block `B`:

```text
IN[B]  = JOIN(OUT[P] of predecessors P of B)
OUT[B] = TRANSFER_B(IN[B])
```

At entry there is also initialization/precondition information; in branch-sensitive analysis, state flowing across each edge can be **filtered** before entering `JOIN`.

We can group all `IN[B]`, `OUT[B]` states of a finite CFG into one vector `X`. The equation system corresponds to a global operator `F(X)`. When:

1. Each `TRANSFER_B` is monotone in the chosen domain.
2. `JOIN` is compatible with the ordering and monotone in each argument.
3. Condition filters and any other state connectors are also monotone.

then the global operator `F` is **monotone** in the product order over block states.

**Monotonicity is a property of the entire system**, not just a single addition or rule. If components handling aliasing, libraries, or branch refinement use a non-order-preserving function, the global result can lose monotonicity.

## 6. Why Does Monotonicity Plus a Finite Domain Lead to Convergence?

Suppose `F: L → L` is monotone and `L` has least element `⊥`. Consider Kleene-style iteration from bottom:

```text
X0 = ⊥
X1 = F(X0)
X2 = F(X1)
...
```

Since `⊥ ⊑ F(⊥)`, we have `X0 ⊑ X1`. By monotonicity:

```text
X0 ⊑ X1  ⇒  F(X0) ⊑ F(X1)  ⇒  X1 ⊑ X2
```

Repeating that argument yields:

```text
X0 ⊑ X1 ⊑ X2 ⊑ ...
```

If the **domain has finite height** (or satisfies ACC for the chain considered), the chain cannot strictly ascend forever. At some step `k`:

```text
Xk = X(k+1) = F(Xk)
```

Thus `Xk` is a **fixed point**. Because we started from `⊥` and `F` is monotone, the resulting fixed point does not exceed any other fixed point; it is the **least fixed point** under `⊑`.

### 6.1. Is a "finite domain" alone enough?

If updates are **not** monotone or the algorithm arbitrarily replaces results with smaller states, oscillation can still happen on a finite domain. For example, the set-complement operator in Section 4 cycles forever between two states.

If states grow monotonically yet the domain allows **infinite ascending chains**, we still might not stop after finitely many steps. Thus, one must examine **both the functions and the domain**, alongside algorithm design.

### 6.2. General theory: Tarski and Kleene

- **Knaster–Tarski theorem:** A monotone function on a **complete lattice** has a set of fixed points forming a complete lattice; hence least and greatest fixed points exist. This theorem **does not by itself guarantee** a computer can find a fixed point in finitely many steps.
- **Kleene iteration:** On a domain with suitable conditions, such as chain-continuous functions (*Scott-continuous*) or finite height, iterating from `⊥` constructs the least fixed point via ascending approximations. On infinite domains, **monotonicity alone** does not guarantee the chain `X0, X1, ...` reaches a fixed point in finitely many steps.

In practical Java analyzer engineering, what matters more is recognizing **which domains guarantee termination** and **when widening or computation bounds are needed**.

## 7. Java Example: Reasoning Across a Loop with Value Sets

Consider:

```java
static int finishAtThree() {
    int n = 0;

    while (n < 3) {
        n++;
    }

    return 12 / n;
}
```

Goal: know whether `n` can be 0 at the division. For this code, the program always exits the loop at `n = 3`; integer division returns `4`.

### 7.1. Simplified CFG

```mermaid
flowchart TD
    E["E: n = 0"] --> H{"H: n < 3?"}
    H -->|true| B["B: n++"]
    B -->|back edge| H
    H -->|false| X["X: return 12 / n"]
```

Block `H` receives data from both `E` and the back edge `B → H`. With a single pass, we see only the initial `n = 0`; values after looping are not yet considered.

### 7.2. Finite value-set analysis

Use a **small integer-set** domain for this specific example, together with condition filtering `n < 3`. At the header:

| Update round | Values arriving from `E` | Values returning from `B` to `H` | Header set after join |
| --- | --- | --- | --- |
| Initial | `{0}` | None yet, `{}` | `{0}` |
| Round 1 | `{0}` | `{1}` | `{0, 1}` |
| Round 2 | `{0}` | `{1, 2}` | `{0, 1, 2}` |
| Round 3 | `{0}` | `{1, 2, 3}` | `{0, 1, 2, 3}` |
| Next round | `{0}` | Still `{1, 2, 3}` | Unchanged: **fixed point** |

Filtering details: on edge `H → B`, only `n < 3` are incremented, namely `{0,1,2}`. Operation `n++` gives `{1,2,3}`; value `3` does **not** enter the body again because the condition is false. On edge `H → X`, filtering `n >= 3` from header set `{0,1,2,3}` leaves `{3}`; hence the division uses divisor **3**, not 0.

Here we chose a domain and filter precise enough to represent occurring states. A simpler analyzer without condition filtering, or with a low set-size cap, could retain a broader result and emit a division-by-zero warning even though the real program has no such path.

### 7.3. Sign domain gives weaker conclusions that remain useful

If keeping only signs `NEG/ZERO/POS`, the header may merge `ZERO` from initialization with `POS` from the body into `NONNEG`. On edge `n >= 3`, a properly designed filter can narrow to `POS`, also proving a non-zero divisor.

However, the sign domain alone cannot deduce **exact n = 3**, nor necessarily filter `n >= 3` if rules only support comparisons against 0. Therefore, **convergence ability** and **precision of conclusions** are distinct properties.

## 8. The Worklist Algorithm and Practical Stopping Conditions

It is unnecessary to rescan the entire CFG after every change. A **worklist** algorithm marks only affected blocks for recomputation:

```text
Given finite CFG, domain L, monotone join and transfers.
Initialize IN/OUT of unreached blocks to BOTTOM.
Assign initial entry information per parameters/preconditions.
Add entry and blocks needing processing to worklist.

while worklist is not empty:
    B = take a block
    new_in = JOIN(info on predecessor edges of B,
                  plus initial state if B is entry)
    new_out = TRANSFER_B(new_in)

    if new_in or new_out changes B's state:
        update IN[B], OUT[B]
        add affected successor blocks to worklist

Terminate when worklist is empty and all equations are stable.
```

This is **pseudocode**, not a specific tool's implementation. A practical solver needs explicit rules for entry states, edge filtering, state storage, and processing order.

To guarantee termination and the desired result when using asynchronous update schedules, we need:

1. **Finite CFG/tracked variable states**, or abstraction into finitely many analysis locations.
2. **Suitable domain:** ACC/finite height or guaranteed acceleration policies.
3. **Monotone updates** under the chosen order; the solver does not silently drop information that must be preserved.
4. **Fair scheduling:** every affected block gets re-evaluated and is never starved forever.
5. **Exact stopping criterion:** no further state changes; `UNKNOWN` must not be confused with "everything handled cleanly."

Under these conditions, the worklist algorithm reaches a fixed point of the equation system without enumerating every concrete execution path of the program.

### 8.1. Update order affects performance, not correctness

For the same may-analysis problem with monotone transfers and a valid solver, processing blocks in different orders can raise or lower iteration counts. On CFGs with loops, an order aligned with control-flow direction or organized by **strongly connected components (SCCs)** often avoids redundant updates.

However, **changing processing order must never drop edges or skip new states**. If a pipeline caps iteration count and announces "analyzed clean," termination due to **budget exhaustion** must be distinguished from **convergence**.

## 9. Infinite Domains: Monotone Functions Can Still Loop Forever

Consider the **mathematical integer interval** domain of the form `[l, u]`, where `l` and `u` can be `-∞`, `+∞`. In interval analysis:

```text
X0 = [0, 0]
X1 = [0, 1]
X2 = [0, 2]
X3 = [0, 3]
...
```

Under value-set inclusion ordering, this chain grows indefinitely. No finite step count guarantees stabilization **without additional bounds or acceleration**.

An illustrative Java snippet:

```java
static int countToMillion() {
    int i = 0;
    while (i < 1_000_000) {
        i++;
    }
    return i;
}
```

The actual program runs finitely many iterations without overflowing `int`. Yet an interval analysis **not fully exploiting branch conditions**, or updating one round at a time, could raise the upper bound from 0 to 1,000,000 before stabilizing. With a very large threshold, analysis cost becomes impractical.

**Java note:** `int` holds only 32-bit numbers, so the concrete state set is finite. That does not make an algorithm stepping value-by-value fast: the step count can be huge. Meanwhile, an interval domain with infinite endpoints abstracts many values and can contain mathematically infinite ascending chains by definition.

## 10. Widening: Trading Precision to Guarantee Convergence

**Widening** (`▽`) combines an old state and a new state in a way that jumps quickly to a sufficiently broad approximation. It is used when `join` alone lacks an efficient termination guarantee.

For mathematical integer intervals, a basic widening operator is:

```text
[l1, u1] ▽ [l2, u2] = [l, u]

l = l1    if l2 >= l1; otherwise l = -∞
u = u1    if u2 <= u1; otherwise u = +∞
```

Applying this to:

```text
[0, 0] ▽ [0, 1] = [0, +∞]
```

instead of continuing:

```text
[0, 0] → [0, 1] → [0, 2] → ...
```

This operation **covers** both old and new values, while expanding to values that do not necessarily occur. It is an **over-approximation**. In real Java analysis, 32/64-bit integer domains must be handled properly; overflowing arithmetic must not be modeled as mathematical integers if that loses signs or genuine bug paths.

### 10.1. What conditions must widening satisfy?

An appropriate widening for a may-analysis ordered by `⊑` generally needs:

- Input coverage: `x ⊑ x ▽ y` and `y ⊑ x ▽ y`.
- For valid update sequences, iteration with widening at selected locations must **stabilize in finitely many steps**.
- Never discard concrete states that can occur; over-expanding is an acceptable precision trade-off, but it must not break soundness.

**Widening is not necessarily a monotone operator in each argument.** Therefore, when applying widening, you cannot take the convergence proof of monotone Kleene iteration on a finite lattice verbatim and assume it applies identically. Convergence guarantees come from **widening properties, placement sites, and the iteration strategy**.

### 10.2. Choosing widening points

Typically, tools apply widening at **loop headers** or cycle-cutting points in the CFG rather than at every block. Doing so helps:

- Prevent returning value chains from growing indefinitely.
- Keep results at non-cyclic blocks relatively precise.
- Reduce information lost from excessive expansion.

Applying widening too early can quickly collapse results to `[-∞, +∞]`, causing many false positives. Applying it too rarely or in the wrong places can miss runtime budgets.

### 10.3. Narrowing after widening

After finding a sufficiently wide stable approximation, some analyzers apply **narrowing** to tighten results using actual program conditions. For example, filter `i < 1_000_000` can lower bounds inside the loop body after widening to `[0, +∞]`.

Narrowing also requires stopping rules and coverage preservation; it must never shrink the domain below feasible behaviors. There is no guarantee every narrowing algorithm recovers the tightest interval, nor do all tools support it.

## 11. Distinguishing Three Kinds of "Stopping"

| Concept | Question | Example |
| --- | --- | --- |
| **Program termination** | Does Java code finish executing for the given input/state? | `while (i < 3) i++` stops if `i` starts validly |
| **Solver convergence** | Has the analysis algorithm reached a fixed point or safe stable consequence? | Worklist has no affected blocks left |
| **Job/analysis interruption** | Did the tool stop due to timeout, OOM, parser error, or skipping? | CI job timed out without emitting a complete report |

In particular, a program may **not terminate** while the solver still converges:

```java
static void loopForever() {
    while (true) {
        // Empty body.
    }
}
```

The CFG has a cycle, yet a sign or reaching-definitions analysis over a finite domain can reach a fixed point rapidly. That **does not prove the program will exit**; code termination requires separate reasoning.

Conversely, a program that always terminates **does not guarantee** that a poorly designed solver or an infinite domain without widening will finish quickly.

## 12. Soundness of Conclusions and Convergence

An analyzer can **converge** yet still be **imprecise** or **unsound** if transfer functions fail to model Java semantics properly.

### 12.1. Convergence does not prove absence of bugs

Example:

```java
static int ratio(int numerator, int divisor) {
    return numerator / divisor;
}
```

A monotone sign analysis on a finite domain can immediately converge to `divisor = {NEG, ZERO, POS}`. That is a **stable** result, yet it **still contains 0**, so you cannot conclude the division is safe.

If the code has a guard:

```java
static int guardedRatio(int numerator, int divisor) {
    if (divisor == 0) {
        return 0;
    }
    return numerator / divisor;
}
```

An analysis with branch filtering can produce `divisor = NONZERO` at the division and rule out integer division by 0. Both analyses converge, yet differ in **domain precision and condition modeling**.

### 12.2. Java semantics affect transfer functions

With Java `int`:

```java
int x = Integer.MAX_VALUE;
int y = x + 1; // y = Integer.MIN_VALUE
```

An arithmetic transfer function using unbounded mathematical integers may deduce the wrong sign for `y`. If a rule relies on that sign to eliminate a division-by-zero path, the result can be a **false negative**. To be sound, an analyzer must properly model 32-bit operations or abstract broadly enough when unknown.

Other sources of complexity include **exceptions, aliasing/heap, concurrency, reflection, interface dispatch, native code, missing dependencies, and runtime configuration**. Even if equations and the solver are monotone, conclusions remain valid only within the scope and assumptions modeled by the tool.

### 12.3. A stabilized algorithm can produce false positives

With widening, information like `i ∈ [0, 1_000_000]` can be widened to `i ∈ [0, +∞]`. An "array index out of bounds" warning may rely on values introduced solely by abstraction rather than occurring under actual inputs. This is a **false positive due to lack of precision**, not a solver malfunction.

## 13. From Java AST/Bytecode to Results in IDEs, Builds, and CI

In practice, the same rule set can be implemented over different representations and analysis domains:

| Component | Role when solving fixed points |
| --- | --- |
| **AST/source** | Provides syntactic structure, assignments, conditions, and warning locations |
| **Bytecode/IR** | Lowers Java operations to an intermediate form, handling jumps and calls |
| **CFG** | Provides blocks/edges, especially loop back edges |
| **Call graph** | Connects information across methods in interprocedural analysis |
| **Abstract domain** | Determines what info is kept: constants, signs, intervals, nullness, taint |
| **Transfer/join/refinement** | Defines equations and propagation rules |
| **Worklist/widening/narrowing** | Determines iteration strategy, speed, and convergence criteria |
| **Rule/reporting** | Interprets final state to emit findings and evidence |

A Java tool can run inside an IDE for fast feedback, in Maven/Gradle bound to the build, or in CI on pull requests. Cost and precision vary across rules; one should not assume from a tool's name that all rules run the same solver type.

When a tool reports something like:

```text
Rule: possible-array-index-error
Method: search
Abstract state: index ∈ [0, +∞]
Widening: applied at loop header
Analysis: completed for module core
```

ask:

1. **Which state is the warning based on?** Is it an actually deduced value set or a broad interval after widening?
2. **Why did the state stabilize?** Finite domain, converged worklist, widening, or a threshold cap?
3. **Were branches and exceptions modeled properly?** Which guards bound the index, and which `break`/`continue` paths affect the result?
4. **Is the scope sufficient?** Are source, bytecode, modules, dependencies, classpath, and JDK version complete?
5. **Did the job genuinely complete?** `COMPLETED` must be distinguished from `SKIPPED`, `TIMED_OUT`, `FAILED`, or filtered results.
6. **What should verify it?** For index errors, use boundary tests and review the relation between `index` and `array.length`; for security, inspect the data path from source to sink.

**0 warnings after a converged analysis** only means no findings were reported under the executed rules and configuration, not proof that every Java state is safe.

## 14. Practice and Self-Check Questions

### Exercise A — Check monotonicity

With `L = P({p,q,r})`, consider:

```text
f(S) = {p} ∪ (S \ {q})
```

1. Compute `f({q})` and `f({q,r})`.
2. Do the two inputs satisfy `⊆`? Do the outputs preserve that relation?
3. Prove `f` is monotone for **all** pairs `A ⊆ B`.

**Answer:** `f({q}) = {p}`, `f({q,r}) = {p,r}`. Since `{q} ⊆ {q,r}`, outputs preserve `{p} ⊆ {p,r}`. For any `A ⊆ B`, subtracting `{q}` preserves subset inclusion, and unioning `{p}` also preserves it; hence `f` is monotone.

### Exercise B — Find the least fixed point

On `P({a,b})`, set:

```text
F(S) = {a} ∪ (S ∩ {b})
```

Iterate from `⊥ = {}` until stable. Are there other fixed points?

**Answer:**

```text
S0 = {}
S1 = {a}
S2 = {a}
```

The least fixed point is `{a}`. Set `{a,b}` is also a fixed point since `F({a,b}) = {a,b}`, but it is larger under inclusion order.

### Exercise C — Counterexample to convergence

Consider `G(S) = {a} \ S` on `P({a})`. Start with `S0 = {}`.

**Answer:** `{} → {a} → {} → ...`. The function is not monotone, so direct iteration oscillates. A two-state domain **is not enough** to rescue an update lacking appropriate monotonicity conditions.

### Exercise D — Java loop and convergence

```java
static int check() {
    int k = 0;
    while (k < 2) {
        k++;
    }
    return 8 / k;
}
```

**Question:** Using a finite value-set domain and `k < 2` filtering, find the sets at the header and at the division. Why must the header be revisited?

**Answer:** Header state advances from `{0}` to `{0,1}`, then `{0,1,2}` and stabilizes. On the exit edge `k >= 2`, only `{2}` is kept. Hence division uses divisor `2`, returning `4`. The header is revisited to incorporate values generated from the back edge into the analysis; single-pass analysis would miss `k=1,2`.

### Exercise E — Widening and precision

Suppose interval analysis currently has `X=[0,0]`, and after one round `Y=[0,1]` appears. Using basic widening from Section 10:

1. What interval is `X ▽ Y`?
2. Can we conclude `i < 10` from that interval?
3. Name one kind of evidence that helps narrow the result.

**Answer:** `X ▽ Y = [0,+∞]`. This interval does not prove `i < 10`; it contains values larger than 10. One can use CFG edge guards, interval widening with thresholds, sound narrowing, or problem-specific constraints to narrow.

### Exercise F — Distinguish three concepts

Evaluate the following statements as **true or false**, with explanations:

| Statement | Answer | Reason |
| --- | --- | --- |
| If the solver reaches a fixed point, the Java loop definitely terminates | **False** | Stable analysis state does not prove program termination |
| Monotone transfer function means program numeric variables only increase | **False** | Monotonicity examines the order of **abstract states** |
| Finite domain plus monotone functions helps iteration from bottom converge | **True**, when using an appropriate iterative procedure | An ascending chain cannot have infinitely many strict increases |
| With widening, all results are as precise as possible | **False** | Widening actively expands and can lose precision |
| A converged analysis reporting 0 warnings proves the code is bug-free | **False** | Still depends on Java model, scope, rules, and configuration |

## 15. Key Takeaways

- **Monotonicity** is `X ⊑ Y ⇒ F(X) ⊑ F(Y)`, evaluated in the **abstract ordering**, not the numeric direction of Java variables.
- **A fixed point** satisfies `F(X)=X`. For over-approximating problems, a safe state `X` typically needs **`F(X) ⊑ X`**; understand pre/post-fixpoint naming conventions properly.
- **Monotonicity + ACC/finite-height domain + suitable iteration/schedule** lets a worklist stop at a stable state. On infinite domains, monotonicity alone is **not enough** for finite-step convergence.
- **Widening** helps termination via controlled domain expansion; **narrowing** can improve precision afterward, within its own limits.
- **Solver convergence ≠ program termination ≠ bug-free program.** Verify transfer-function soundness, Java semantics, control paths, and analyzed code scope.
- When reading reports from **IDEs, builds, and CI**, distinguish genuine convergence from errors, timeouts, or skipped steps; interpret warnings and false positives based on abstract domains and rule assumptions.
