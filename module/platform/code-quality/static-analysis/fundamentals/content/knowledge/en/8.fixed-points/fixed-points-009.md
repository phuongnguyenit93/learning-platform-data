# Distinguishing Fixed-Point Convergence from Exact Execution Coverage

A static analysis tool may announce that computation over a control-flow graph (CFG) has **reached a fixed point**: analysis states no longer change across iterations of the algorithm. That shows **the equation-solving process has stabilized**, yet **does not mean the tool found every exact execution of the Java program**.

This lesson belongs to the **Fixed Points** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It bridges control flow, data flow, and **abstract interpretation** with the bug and security warnings we see in IDEs, builds, and CI. When analyzing source code or bytecode, we must recognize that *reaching a fixed point*, *soundness under a model*, and *precision* are **three related yet distinct concepts**.

## Learning Objectives

After this lesson, you can:

1. Explain why a CFG with loops leads to a system of equations requiring a fixed-point algorithm.
2. Distinguish **actually reachable states**, **abstract results**, **fixed points**, and **post-fixpoints**.
3. Compute analysis iterations by hand on the interval domain; recognize the effects of `join`, `widening`, and `narrowing`.
4. Prove with examples that a **converged** algorithm can still produce an **overly broad** result and generate false positives.
5. Evaluate assumptions about exception paths, aliasing, libraries, and concurrency before trusting an "analysis complete" claim.
6. Read Java warnings according to **may/must** semantics and path evidence in IDEs, builds, or CI.

## 1. Why Do Loops Lead to a Fixed-Point Problem?

A statement inside a loop can execute multiple times, and the state before a later iteration depends on the state after an earlier iteration. The analyzer does not necessarily try every iteration count; it computes a **set of states that may appear at CFG points**.

Example:

```java
static int countToThree() {
    int i = 0;
    while (i < 3) {
        i++;
    }
    return i;
}
```

At each evaluation of `i < 3`, `i` takes values `0`, `1`, `2`, and then `3`. When `i == 3`, the program exits the loop and returns `3`.

Simplified CFG:

```text
           [entry: i = 0]
                   |
                   v
             [H: i < 3 ?] <-----+
               /       \       |
             true      false   |
              |          |     |
          [B: i++]  [return i] |
              |                |
              +----------------+
                  back edge
```

In the diagram, the **back edge** runs from `B` to `H`; the `false` branch of `H` goes to `return i`. The arrows show **control paths**, not concrete variable values. To determine values, the tool needs data-flow analysis on the CFG.

When loop bounds are unknown or conditions depend on external data, enumerating concrete iteration counts may be infeasible. **Fixed-point computation** finds a stable state describing what can happen at the start of each iteration.

### 1.1. The data-flow equation problem

Let `H` be the set of states at the **loop header**. One reasoning step must consider:

- The initial state after assignment `i = 0`.
- States passing through branch `i < 3`, executing `i++`, and returning to the header.

Written mathematically with concrete state sets:

\[
F(H)=Init\ \cup\ Post_{\mathrm{back}}(H).
\]

Where `Init` is the set of states entering the loop for the first time and `Post_back(H)` are states returning across the back edge after passing the check and loop body. The smallest reachable state set satisfying the equation is:

\[
H^*=\mu H.\,F(H),
\]

where `μ` denotes the **least fixed point** under set inclusion.

In the example above, tracking only `i`'s value at `H`:

\[
H^*=\{0,1,2,3\}.
\]

Specifically, `0` yields `1`; `1` yields `2`; `2` yields `3`; `3` produces no returning value because `i < 3` is false. State `3` still belongs to `H` because the condition must be checked one last time to exit the loop.

**Note:** this is a set of **values at one CFG point**, not a set of "complete execution traces." Set `{0,1,2,3}` does not record chronological order, how many times a statement ran, other side effects, or full execution traces.

## 2. Two Kinds of Semantics: Concrete and Abstract

With state-set-based analysis, we can distinguish:

| Entity | What does it represent? | Example at loop header `H` |
|---|---|---|
| **A concrete execution** | One sequence of runtime steps with concrete inputs and trace | `i=0 → 1 → 2 → 3` |
| **Collecting semantics** | The set of states **genuinely reachable** at each point under program semantics and considered inputs | `{0,1,2,3}` at `H` |
| **Abstract state** | A compact representation of a state set; may include unreachable states | Interval `[0,3]` or `[0,+∞]` |
| **Stabilized result** | Analysis values that stop changing under the active algorithm | Interval `[0,+∞]` may remain stable though overly broad |

Exact state sets at every CFG point still **differ from the list of all execution traces**: standard collecting semantics gathers reachable states and typically drops order, frequency, or temporal relationships among states from different runs.

### 2.1. Abstract domains and concretization functions

To avoid storing many values, a tool can use the **interval domain**:

- `[0,0]`: can only be `0`.
- `[0,3]`: can be any integer from `0` to `3`.
- `[0,+∞]`: unknown upper bound in the mathematical integer interval model.
- `⊥`: no feasible state; `⊤`: completely unknown.

The concretization function `γ` maps an abstract element to the set of values it covers:

\[
\gamma([0,3])=\{0,1,2,3\}.
\]

If the result at the loop header is `[0,+∞]`, it **includes** values that can actually occur at runtime, yet also includes `4`, `100`, and other numbers that never appear at `H` in this program.

For Java `int`, `+∞` is merely an analysis-domain symbol; actual values remain bounded by `int` and Java overflow rules. In `countToThree`, actual values are small and no overflow occurs.

### 2.2. Soundness does not mean an exact description

If `Reach(P)` is the set of states actually able to reach point `P` and `A(P)` is the abstract result, a goal of **sound over-approximating** analysis is:

\[
Reach(P)\ \subseteq\ \gamma(A(P)).
\]

That means **missing no real state** under the modeled semantics and assumptions. This condition permits `γ(A(P))` to be larger than `Reach(P)`.

- If `A(H)=[0,3]`, it describes the **exact set of values of `i` alone at `H`** in the example.
- If `A(H)=[0,+∞]`, it can still be **sound** yet **imprecise**.
- If `A(H)=[0,2]`, it is **unsound** because it drops state `i=3` on the final check.

**Soundness is a coverage relation with real behavior; precision is closeness to real behavior.** One cannot infer exact results simply because the algorithm terminated or reported no bugs.

## 3. How Do Fixed Points and Post-Fixpoints Differ?

Let `F#` be the abstract transfer function across loop edges, covering initial loop entry and the back edge. If `I#` represents the state at the loop header, then:

**Fixed point:**

\[
F^\#(I^\#)=I^\#.
\]

**Post-fixpoint under inclusion order:**

\[
F^\#(I^\#)\sqsubseteq I^\#.
\]

Notation `a# ⊑ b#` means `γ(a#)` is included in `γ(b#)` under the chosen abstract order. A post-fixpoint says that one more reasoning step **introduces no state outside what is already covered**. It is used to establish an **inductive invariant** for a loop.

Intuitively, proving `I#` is a safe invariant at the loop header requires:

1. **Initialization:** the initial loop-entry state lies in `I#`.
2. **Consecution (preservation):** if a state in `I#` traverses one valid loop iteration, the returning state also lies in `I#`.

With sound abstract transfer functions, those conditions allow concluding every state actually reaching the loop header is covered by the model. This does not require `I#` to be the **least invariant** or an **exact description**.

### 3.1. A broad result is still a valid invariant

Revisit `countToThree`. If we choose:

\[
I^\#=[0,+\infty],
\]

then `i=0` belongs to this interval. For any state in the interval satisfying `i<3`, the value after `i++` lies in `[1,3]`. Adding initial state `[0,0]` yields:

\[
F^\#([0,+\infty])=[0,3]\ \sqsubseteq\ [0,+\infty].
\]

Thus `[0,+∞]` is a **sound post-fixpoint** of this interval transfer, though **not an equality fixed point of `F#`** since `[0,3] ≠ [0,+∞]`.

This explains a common point of confusion: a solver using **widening** can stabilize at a sufficiently safe **post-fixpoint**; a "converged" message does not necessarily mean it solved the original equation exactly at the least solution.

## 4. Hand-Computing a Fixed Point on the Interval Domain

Let `H` be the interval of `i` at the loop header. The interval transfer function, assuming no overflow, is:

\[
F^\#(H)=[0,0]\ \sqcup\ (\operatorname{assume}^\#(H,i<3)+[1,1]).
\]

Where:

- `assume#(H, i<3)` keeps values in `H` satisfying `i<3`.
- `+[1,1]` models the effect of `i++` on values flowing through the body.
- `⊔` is **join** in the interval domain: the smallest interval enclosing both input intervals.

Starting from `H_0=[0,0]`, apply `F#` successively:

| Reasoning round | Interval before step | Interval after `F#` | New value appearing |
|---|---|---|---|
| 1 | `[0,0]` | `[0,1]` | `1` |
| 2 | `[0,1]` | `[0,2]` | `2` |
| 3 | `[0,2]` | `[0,3]` | `3` |
| 4 | `[0,3]` | `[0,3]` | None; stabilized |

At round 4:

\[
F^\#([0,3])=[0,3].
\]

In this finite example, `[0,3]` is **both a fixed point in the interval domain and an exact description of `i`'s values at the header**. That coincidence is a **property of this example**, not a general guarantee for every program.

### 4.1. State after the loop

To reach `return i`, the check `i<3` must be `false`. From header interval `[0,3]`, the filter on the `false` edge narrows to:

\[
[0,3]\cap[3,+\infty]=[3,3].
\]

Thus the analyzer can prove `return i` returns `3`. The post-loop state is **not** automatically equal to the loop-header interval: the **exact exit edge** of the CFG must be accounted for.

## 5. Widening Terminates Early Yet Can Lose Precision

In real loops, the height of an abstract domain may be large or infinite. Applying `join` alone sometimes creates overly long or non-terminating ascending chains. **Widening** (`▽`) intentionally relaxes results to force convergence.

For example, a simple interval widening can observe the upper bound grow from `0` to `1` and open it to `+∞`:

```text
Initial: H0 = [0,0]

Compute F#:
    F#(H0) = [0,1]

Widen:
    H1 = H0 ▽ [0,1] = [0,+∞]

Recompute regular transfer:
    F#(H1) = [0,3]

Check:
    [0,3] ⊑ [0,+∞]  -> covered; can stop at post-fixpoint.
```

Keeping `H=[0,+∞]` and filtering along **exit edge** `i>=3`:

\[
[0,+\infty]\cap[3,+\infty]=[3,+\infty].
\]

The solver may conclude `return i` **can exceed 3**, even though in the real program the method only returns `3`. Thus:

- The analysis has **stabilized**.
- The result still **covers real states**.
- A warning about `i>3` may be a **false positive** caused by widening dropping the upper bound.

### 5.1. Narrowing can recover info, without perfection guarantees

After widening, a **narrowing** step can leverage the original transfer function:

\[
F^\#([0,+\infty])=[0,3].
\]

If the solver selects a suitable safe narrowing step, it can recover `[0,3]` and deduce the return value is `[3,3]`.

However, narrowing cannot always recover lost information. Results depend on the domain, CFG traversal order, widening placement, widening thresholds, narrowing method, and variable correlations. Some tools prioritize speed and stop at a broader post-fixpoint than strictly necessary.

| Concept | Goal | What **must not** be concluded |
|---|---|---|
| `join` | Merges possibilities from branches | Does not prove each possibility is genuinely reachable |
| `widening` | Guarantees or accelerates convergence in needed domains | Does not guarantee best precision |
| `narrowing` | Tightens post-widening results when evidenced | Does not guarantee recovering the exact solution |
| Fixed point | State invariant under `F#` | Does not guarantee equality with collecting semantics |
| Post-fixpoint | State covering one-step result of `F#` | Does not equate to equality with `F#` |
| Sound invariant | Covers all real states at the given point | Does not mean every state in the invariant occurs |

## 6. Reaching a Fixed Point While Still Missing Inter-Variable Relations

Discrepancies do not come solely from widening. Even when a CFG **has no loops**, an overly simple abstract domain can produce a stable yet imprecise result.

```java
static int equalByConstruction(int input) {
    int x = input;
    int y = x;

    if (x != y) {
        throw new IllegalStateException("Unreachable in this method");
    }

    return x;
}
```

On every normal execution of this snippet, `x` and `y` always hold the same value at `if`. The exception branch `x != y` is **infeasible**.

Suppose an analyzer maintains only **independent intervals** per variable and knows `input ∈ [0,10]`:

```text
After x = input:
    x ∈ [0,10]

After y = x:
    x ∈ [0,10]
    y ∈ [0,10]

At if (x != y):
    Non-relational interval domain does not record x == y.
    May still keep the true edge feasible.
```

The result can **stabilize after a single propagation pass** because there is no back edge. Yet the analyzer may warn that the exception-throwing path is reachable. This is a **false positive due to lost correlation** between two variables.

A **relational domain** or equality/SSA reasoning can remember `x == y` and prune the false branch. This demonstrates that **fast convergence, no widening, and no loops** are still **insufficient** to guarantee exact precision.

### 6.1. Precision is always relative to a specific property

The example above highlights two different questions:

- **"What is the value interval of `x`?"** Interval `[0,10]` can be exact under the input assumption.
- **"Does `x == y` always hold?"** Two independent `[0,10]` intervals **lack the relational information needed** to answer definitely.

Precision is not a binary property "whole analyzer right or wrong." An analyzer may be precise enough for nullness yet not for two-variable correlations, or exact for small numeric intervals while widening on aliasing/heap and library calls.

## 7. Distinguishing Three Claims When Reading Results

### 7.1. "The algorithm terminated"

The solver has no blocks left to process or results satisfy its stability criterion. This is information about **the computation process**. With widening, the result is typically a post-fixpoint; with standard transfers and true convergence, it can be a fixed point of the abstract equation system.

One cannot infer from this statement that the analysis read every dependency right, tracked every alias, or proved every execution path safe.

### 7.2. "The result is sound under the model"

Transfer functions, merges, and input assumptions are constructed so that actual behaviors within the **supported model** lie within the abstract behavior set. This is information about **not missing behaviors** (for over-approximating analysis).

A sound result can have **false positives**. Conversely, an analysis that stabilizes cleanly while **omitting crucial exception edges** without valid assumptions can still be **unsound** despite converging.

### 7.3. "The result is exact"

For a specific property and location, the model contains no spurious possibilities that differ from the real program. This is a **stronger** requirement than the analysis terminating and stronger than soundness.

Example:

| Scenario | Stabilized? | Over-approx sound? | Exact for property? |
|---|---|---|---|
| Loop `countToThree` infers `return i ∈ [3,3]` | Yes | Yes, under model | Yes for return value |
| Widening keeps `return i ∈ [3,+∞]` | Yes | Yes, under model | No; contains infeasible return values |
| Stores independent intervals for `x` and `y`, keeps `x != y` branch | Yes | Possibly | No for branch reachability |
| Drops an exception edge and deems handler unreachable | Possibly | **Not guaranteed** | Unfounded conclusion |

One must ask **"exact with respect to what?"**: variable value sets, branch reachability, nullability, taint flow, closed resources, or all event sequences? A domain can be exact for one question yet very coarse for another.

## 8. May, Must, and the Practical Meaning of Warnings

At location `P`, **may** asks whether there exists a feasible execution path making a property hold, while **must** asks whether the property holds on **all** paths reaching `P`.

In sound over-approximating analysis:

- `MAY_NULL(x)` may be retained when the abstract state still contains the possibility `x=null`. That **does not prove** the program has a real null path, because that possibility may stem from coarse approximation.
- `MUST_NON_NULL(x)` is proven when all values permitted by the abstract state are non-null. When the model is sound and assumptions hold, we have safety proof for that dereference.
- `MAY_TAINTED(value)` at a sink signals a need to inspect untrusted data flow, without proving by itself that the sink is definitely exploitable.
- If an analyzer cannot represent `x != 0` inside a single interval `[-5,5]`, it may retain a division-by-zero risk after a valid guard. Terminated reasoning can still produce false alarms.

**"Possibly" does not mean "definitely."** And **"no warnings" does not automatically mean "proven safe"**: some rules have narrow scopes, time caps, configuration dependencies, or incomplete library models.

### 8.1. Example of a warning from an over-widened loop

```java
static int score() {
    int i = 0;
    while (i < 3) {
        i++;
    }

    if (i > 3) {
        throw new IllegalStateException("unexpected");
    }
    return i;
}
```

Under Java semantics of this code and with no external force mutating local `i`, `i > 3` is **false on every run**. An interval analysis stopping at `i ∈ [3,+∞]` after the loop may **fail to rule out the branch** and warn of a possible `IllegalStateException`. To evaluate whether it is a false positive, check whether the tool uses widening, exit-condition refinement, narrowing, or properties stronger than plain intervals.

One should not solve this by silencing all loop warnings: a loop with unconstrained inputs and a different termination condition can genuinely drive a variable outside expected bounds.

## 9. A CFG Fixed Point Is Not Yet a Full Model of Java

A CFG built from AST or bytecode must preserve the right edge types and execution effects. In Java, the following factors easily make results look "stable" yet lack justification:

### 9.1. Exception edges

```java
static int attempts;

static void process(String raw) {
    try {
        attempts++;
        String normalized = raw.trim();
        use(normalized);
    } catch (NullPointerException ex) {
        report(attempts);
    }
}
```

`use` and `report` are illustrative APIs. If `raw == null` and incrementing `attempts` completes, `trim()` throws `NullPointerException`; the handler sees the **incremented value of `attempts`**. An analyzer constructing only normal edges can reach a fixed point on a **path-incomplete CFG** and draw wrong conclusions about the handler.

Other exceptions can arise from array accesses, unboxing, integer division, library calls, and `try-with-resources`. Exception edges must be modeled suitably for the analysis objective; simplifications must be treated as **limitations of the proof**.

### 9.2. Heap, aliasing, and interprocedural calls

```java
static final class Box {
    int value;
}

static void reset(Box left, Box right, boolean flag) {
    Box target = flag ? left : right;
    target.value = 0;
}
```

If `left` and `right` can be the same or different objects, the analyzer needs a **points-to/alias** model to deduce which field is modified. A stable equation system mistakenly assuming only `left.value` gets written risks missing real states.

For libraries lacking source/bytecode or dynamically generated code, *method summaries* approximate return values, side effects, and exceptions. If a summary falsely assumes a getter is always pure or a sanitizer always succeeds, the algorithm still terminates yet security conclusions are unsound relative to actual behavior.

### 9.3. Concurrency and the Java Memory Model

Statement order in one thread is insufficient to describe interactions across multiple threads. If a shared field can be mutated by another thread, one thread seeing `field != null` does not automatically guarantee the field remains non-null at a later read without proper synchronization.

An analysis designed solely for **single-threaded semantics** can converge accurately under that model without proving anything about concurrent executions. Reasoning about thread safety requires models aligned with the Java Memory Model, *happens-before* relations, and synchronization.

## 10. Formalizing the Algorithm: Worklist and Invariant Verification

A data-flow solver on a CFG usually maintains abstract states `IN[B]` and `OUT[B]` per block. Block transfer gives `OUT[B]`, while merge-point results take `join` from predecessors and apply edge conditions:

\[
OUT[B]=F_B^\#(IN[B]).
\]

\[
IN[B]=\bigsqcup_{P\in pred(B)}
    \operatorname{edgeAssume}^\#(OUT[P],P\to B).
\]

This is an **illustrative** form for forward analysis. Handling entry, unreachable blocks, exceptions, and call summaries depends on the actual model. For backward analysis, data direction and equations flip.

Worklist pseudocode:

```text
Initialize entry state from input assumptions.
Initialize unreached blocks to ⊥.
Push entry into worklist.

while worklist is not empty:
    pop block B
    nextOut = transfer#(B, IN[B])
    for each edge B -> S:
        candidate = assume#(nextOut, edge condition)
        merged = join#(IN[S], candidate)
        if selected widening point:
            merged = widen#(IN[S], merged)
        if merged differs from IN[S]:
            IN[S] = merged
            push S into worklist

Verify final state preserves every modeled edge.
May run narrowing if algorithm supports it.
```

With a finite-height domain, monotone functions, and suitable initialization/schedule, iteration without widening can converge. With domains having infinite ascending chains, widening forces termination. **When verifying results**, the key guarantee is that **all initial states and all valid transitions in the model are covered**, not merely that a worklist emptied.

### 10.1. Checking a candidate invariant

Once a candidate interval `I#` is obtained for a loop header, check:

1. **Entry:** does the state entering the first time belong to `γ(I#)`?
2. **Back edge:** if a state in `γ(I#)` satisfies the guard and executes the body, does the result belong to `γ(I#)`?
3. **Exit:** what does the state along the exit edge, after condition filtering, allow concluding?
4. **Unmodeled effects:** could any exception, alias, overflow, or call omit an actual transition step?

For instance, `I#=[0,+∞]` for `countToThree` satisfies both entry and back edge, making it a valid yet broad invariant. `I#=[0,2]` fails the back edge because `i=2` can increment to `3` and return to the header, so it is **not a safe invariant**.

## 11. Reading Warnings and Comparing Results Across IDEs, Builds, and CI

Java analyzers can choose different representations and domains:

| Analysis tier | Information used to build equations | Impact on fixed point |
|---|---|---|
| **Source code and AST** | `if`, `while`, expressions, symbols, types, annotations | Accurately identifies guards and assignments; can build CFG directly from source |
| **JVM bytecode** | Conditional jumps, local slots, stack, `invoke*`, `getfield`/`putfield`, exception table | Builds CFG from compiled instructions; needs implicit exception and dependency models |
| **IR/SSA** | Basic blocks, def–use, `phi`, memory reads/writes, call graph | Makes transfers and joins explicit; still depends on abstract domain and call precision |
| **IDE** | Analyzes current source and editor/project settings | May run fast rules with depth caps or different data than build |
| **Build/CI** | Source sets, classpath, `.class`/`.jar` artifacts, rulesets, analysis budget | May emit different warnings when versions, dependencies, or analysis limits differ |

To investigate a warning, clarify:

1. **Warning placement:** is the value at the loop header, loop end, or after the exit edge? Do not use the header interval at `H` directly for `return` while forgetting exit conditions.
2. **Property to prove:** may-null, must-non-null, index bounds, taint, resource, or branch reachability?
3. **Abstract state:** does the analyzer use plain intervals, constants, nullness, aliases, path conditions, or a relational domain?
4. **Convergence algorithm:** is widening/narrowing used, at which blocks, and is the result a fixed point or post-fixpoint?
5. **Modeled paths:** are true/false, short-circuiting, return, exceptions, loops, dynamic dispatch, and library effects complete enough?
6. **Environment assumptions:** do JDK, classpath, generated code, Java version, annotations, rule versions, and IDE/build/CI configs align?
7. **Actual evidence:** is there a feasible input and path causing the bug? Is there a stronger invariant proof that rules out that path?

When a warning appears due to an over-widened result, consider **writing clearer guards, providing contracts via annotations, improving library models, tuning analyzer settings**, or justified suppression. If a genuinely feasible buggy path exists, fix the logic. Never label a finding a false positive solely because "it passed manual test runs."

## 12. Practice: One Program, Multiple Levels of Conclusion

Use this small snippet to test your reasoning:

```java
static int loopWithResult() {
    int n = 0;
    while (n < 3) {
        n++;
    }
    if (n != 3) {
        throw new AssertionError("Unexpected n");
    }
    return n;
}
```

It can be analyzed in three ways:

- **Exact model of `n`:** `n` at header belongs to `{0,1,2,3}`; after the loop, `n=3`; the exception-throwing branch cannot happen.
- **Interval domain without widening:** across iterations, header reaches `[0,3]`; after exit edge, `[3,3]`; the exception branch can be ruled out.
- **Interval domain with early widening:** header may retain `[0,+∞]`; after exit edge, `[3,+∞]`; the analyzer lacks data to eliminate `n != 3` and may emit a warning.

**Both interval analyses may have converged.** They differ in precision, not in how many times Java actually runs. Running a test and seeing 3 returned observes only one case; reasoning about **all executions** requires invariants or suitable proof methods.

## 13. Self-Check Exercises

### Exercise 1 — Fixed point in a small loop

```java
static int twice() {
    int k = 0;
    while (k < 2) {
        k++;
    }
    return k;
}
```

Write the value set of `k` at the loop header, the tightest exact interval, and the interval after the exit edge. Is `[0,+∞]` a sound invariant at the header?

### Exercise 2 — Stable yet imprecise

For `countToThree`, an analyzer uses widening and stabilizes at `H=[0,+∞]`. Why is that result sound yet able to generate a false positive at `if (i>3)`?

### Exercise 3 — Checking candidate invariants

For `countToThree`, check `I1=[0,2]` and `I2=[0,3]` in turn. Which interval contains the entry state? Which is preserved across the back edge? Which is a valid inductive invariant?

### Exercise 4 — Imprecise even without loops

In `equalByConstruction`, why can an analyzer storing only `x∈[0,10]` and `y∈[0,10]` fail to prune `x!=y`? What kind of information needs to be added?

### Exercise 5 — Algorithm stops yet misses paths

An analyzer stabilizes cleanly on a CFG lacking exception edges from `raw.trim()`. Why can we not take solver convergence as proof that `catch (NullPointerException e)` cannot execute?

### Exercise 6 — Distinguishing statements

Evaluate the following statements as true or false and explain:

1. "When an analysis reaches a fixed point, every reported state occurs during Java runtime."
2. "A sound over-approximating invariant can contain states that never happen."
3. "If an analyzer reports zero NPE warnings, the program definitely cannot throw any NPE."
4. "Narrowing can improve precision yet is not guaranteed to recover all lost information."

### Solution Hints

- **Exercise 1:** Header value set is `{0,1,2}`, corresponding interval `[0,2]`; after exit edge `[2,2]`. `[0,+∞]` covers entry and all returning states so it can be a sound invariant, though wide.
- **Exercise 2:** `[0,+∞]` contains `{0,1,2,3}` at the header so it misses no real states. After the exit edge the analyzer may retain `[3,+∞]`, containing non-occurring value `4`; a warning from that spurious possibility is a false positive.
- **Exercise 3:** Both contain entry `0`, yet `I1` is not preserved because `2` can step through the body to `3` and return. `I2` is a valid and exact inductive invariant for `i`'s values at the header.
- **Exercise 4:** Two independent intervals do not store `x==y`. Relational domains, equality facts, SSA/def–use tracking, or sufficiently strong path reasoning can help.
- **Exercise 5:** `trim()` can throw NPE and transfer to the handler, carrying side effects from before the throw. A CFG missing edges builds an **incomplete-behavior model**; stability within that model proves nothing for the real program.
- **Exercise 6:** (1) False: a fixed point does not guarantee every abstract possibility is feasible. (2) True: over-approximations can be wide. (3) False: depends on rules, classpath, exception models, soundness, and scan scope. (4) True: tightening depends on domain and algorithm.

## 14. Summary of Concepts

| Question | Matching concept |
|---|---|
| "Has the solver stopped?" | **Convergence / fixed point / post-fixpoint** |
| "Are all real states covered?" | **Soundness**, with explicitly stated model assumptions and scope |
| "How many spurious possibilities remain?" | **Precision** |
| "Does the property hold on at least one or all paths?" | **May / must** |
| "Does the abstract state stay stable after one iteration?" | Check `F#(I#) ⊑ I#` or `F#(I#)=I#` |
| "Can we conclude every Java run is safe?" | Needs a **sound model**, provable property, and verification of all relevant assumptions |

**Point to remember:** *reaching a fixed point* only says computation has stabilized under the analyzer's equations and algorithm. A **sound invariant** can include states that do not actually happen; an equation system **missing execution paths** can stabilize yet yield false conclusions. To evaluate Java static analysis warnings, inspect **the CFG site, abstract domain, transfers, edge conditions, widening/narrowing, and model scope**. Only with that evidence can you tell whether a warning is a genuine risk, a false positive, or simply something the tool could not prove.
