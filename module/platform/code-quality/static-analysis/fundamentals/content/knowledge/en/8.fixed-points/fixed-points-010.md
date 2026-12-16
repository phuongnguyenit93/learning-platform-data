# Simulating Several Update Rounds on a Small CFG

> **Context:** This lesson belongs to the **Fixed Points** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module introduces static analysis of Java source code and bytecode, from control flow, data flow, and abstract interpretation to bug and security detection, reading warnings, identifying false positives, and tool integration into IDEs, builds, and CI. This lesson focuses on one specific skill: **computing by hand several rounds of information propagation across a control-flow graph (CFG), observing when states stop changing, and understanding why that is a fixed point**.

## Learning Objectives

After this lesson, you can:

1. Convert a short Java loop into a CFG with entry edges, a *back edge*, and an exit edge.
2. Distinguish **program runtime iterations** from **static analyzer update rounds**.
3. Identify the abstract domain, bottom element `⊥`, join operator `⊔`, `IN/OUT` states, and each node's transfer function.
4. Compute by hand at least three consecutive update rounds on a CFG and identify the **stabilized** state.
5. Understand fixed-point equations, the **least fixed point**, and the effect of the *worklist* algorithm.
6. Know when **widening** is needed, why using widening can make warnings less precise, and how to check conditions to reduce false positives.
7. Connect this process to Java data-flow analyses such as nullability, variable initialization, range analysis, and security.

## 1. What Is a Fixed Point in Program Analysis?

When reading a loop-free snippet, many tools can propagate information sequentially from start to finish: the output of an earlier block becomes the input of the next block. However, **a loop creates a back edge**. The state at the loop header depends on both the data entering for the first time and the data leaving the loop body and returning.

Calling `X` the information held at a location and `F` the information update induced by all control paths, we seek a state satisfying:

\[
F(X^*) = X^*
\]

`X*` is a **fixed point**: applying another update round leaves the result unchanged.

For analyses aimed at collecting all possible states, the goal is usually the **least fixed point under the analysis domain's information order**. "Least" here means representing **fewer behaviors while still covering the required real behaviors**, not the arithmetically smallest variable value.

> **Note:** A program executing a loop twice does not mean the analyzer only needs two CFG update rounds. Update count is work done by the analysis algorithm, depending on the abstract domain, traversal order, merging method, and worklist schedule.

### Basic components

| Component | Meaning when computing by hand |
| --- | --- |
| **CFG** | Graph of statement blocks with edges showing traversable control paths |
| **Analysis state** | Values/properties the tool currently considers possible at a node |
| **Transfer function** | How statements update info, e.g., `x++` turns each value `v` into `v+1` |
| **Join operator** | Combines info from edges entering a node |
| **Bottom element `⊥`** | No states known to reach that site yet; not the numeric value 0 |
| **Back edge** | Edge carrying info after the loop body back to the loop condition |
| **Fixed point** | State unchanged after applying further transfers and joins |

## 2. Java Example: A Loop Incrementing Only from 0 to 2

Consider the method:

```java
static int countToTwo() {
    int x = 0;
    while (x < 2) {
        x++;
    }
    return x;
}
```

At runtime, the method increments `x` from 0 to 1 and then 2, after which `x < 2` is false; the returned value is **`2`**.

Yet static analysis must find a way to represent **all reachable states** at each location without assuming in advance how many times a statement ran. We will simulate computation on the CFG and deduce the result from information-transfer rules.

### 2.1. Splitting into four blocks

- **E – Entry:** executes `x = 0`.
- **H – Header:** checks `x < 2`, taking the true branch into the body or the false branch out of the loop.
- **B – Body:** executes `x++` and returns to `H`.
- **R – Return:** reads and returns `x` on the exit branch.

```mermaid
flowchart TD
    E["E: x = 0"] --> H{"H: x < 2 ?"}
    H -->|"true"| B["B: x = x + 1"]
    B -->|"back edge"| H
    H -->|"false"| R["R: return x"]
```

**Core point:** `H` has **two predecessors**: one from `E` and one from `B`. Computing information once in source-line order would miss values that arise when the loop iterates back.

### 2.2. Choosing a simple data domain to simulate

In this example, we use **sets of possible integer values** of `x` at each block. This is a simple powerset domain for learning update mechanics; practical tools typically use compact representations because value sets can be huge.

Notation:

```text
{0}       : x may be 0
{0, 1}    : x may be 0 or 1
{0, 1, 2} : x may be 0, 1, or 2
∅         : no value/state can reach this location yet
```

In this domain:

- **`⊥ = ∅`**.
- **Join is set union:** `{0} ⊔ {1} = {0,1}`.
- **Transfer through `x++`:** `Inc(S) = {v+1 | v ∈ S}`.
- **True-branch filter:** `True(S) = {v ∈ S | v < 2}`.
- **False-branch filter:** `False(S) = {v ∈ S | v ≥ 2}`.

Set `∅` differs from `{0}`: `∅` represents no reachable state, whereas `{0}` is a reachable state with value 0.

Because execution starts at `0` and increments only when `x < 2`, real values reachable at the loop header stay within `{0,1,2}`. We do not need to model `int` overflow in this specific example: before `x++`, `x` can only be 0 or 1.

## 3. Writing the Equation Before Updating

Let `H` be the set of values of `x` **immediately before evaluating the loop condition**. Two sources bring values to `H`:

1. The path from `E`, supplying `{0}`.
2. The returning path from `B`, supplying values obtained after incrementing values that entered the true branch.

Therefore:

\[
H = \{0\} \cup \{v+1 \mid v \in H,\ v < 2\}
\]

Calling the right-hand operator `F`, we have:

\[
F(S) = \{0\} \cup \{v+1 \mid v \in S,\ v < 2\}
\]

And we want to find:

\[
H^* = F(H^*)
\]

This is the fixed-point equation for data at the header. It simultaneously captures the **initial value**, **branching condition**, and **back edge**.

The exit path to `R` is computed separately:

\[
R = \{v \in H \mid v \ge 2\}
\]

**Do not forget edge filtering:** pushing every value of `H` into body `B` without checking `x < 2` would model impossible increments.

## 4. Simulating Four Update Rounds at the Header

Start from bottom `H₀ = ∅`. On each round, use the previous round's state to compute the new state:

\[
H_{k+1} = F(H_k)
\]

### Round 0: no information collected yet

```text
H₀ = ∅

True(H₀)  = ∅
Inc(∅)    = ∅
False(H₀) = ∅
```

This is the **starting state of the calculation**, not a post-execution program state. Value `0` will be introduced by the initialization edge in the first update step.

### Round 1: receiving value from Entry

```text
H₁ = {0} ∪ Inc(True(H₀))
   = {0} ∪ ∅
   = {0}
```

At the header, we now know `x = 0`. Since `0 < 2`, the true branch can enter the loop body:

```text
True(H₁)  = {0}
Inc({0})  = {1}
False(H₁) = ∅
```

Value `1` from body `B` will be sent back to `H` in the next update round.

### Round 2: receiving value from one back-edge pass

```text
H₂ = {0} ∪ Inc(True(H₁))
   = {0} ∪ {1}
   = {0,1}
```

At the header there are now two possible states. Both `0` and `1` satisfy `x < 2`:

```text
True(H₂)  = {0,1}
Inc({0,1}) = {1,2}
False(H₂) = ∅
```

The loop body produced an additional possibility `x = 2` on return. That value is not yet in `H₂`; it will enter `H₃`.

### Round 3: adding value 2 and finding the exit path

```text
H₃ = {0} ∪ Inc(True(H₂))
   = {0} ∪ {1,2}
   = {0,1,2}
```

Checking the condition against the three values:

```text
True(H₃)   = {0,1}
Inc({0,1}) = {1,2}

False(H₃)  = {2}
```

Value `2` does **not** return to the loop body, because `2 < 2` is false. It takes the `false` edge to `return x`.

### Round 4: checking whether stabilized

```text
H₄ = {0} ∪ Inc(True(H₃))
   = {0} ∪ {1,2}
   = {0,1,2}

H₄ = H₃
```

The result does not change. Since all new information from the back edge has been merged, we have a **fixed point**:

\[
H^* = \{0,1,2\}
\]

For the exit branch:

\[
R^* = \{2\}
\]

The analyzer has deduced that the method's return value is **`2`** in this model.

### Summary table

| Round `k` | `Hₖ` at header | `true` branch: `x < 2` | After `x++` | `false` branch to return |
| --- | --- | --- | --- | --- |
| 0 | `∅` | `∅` | `∅` | `∅` |
| 1 | `{0}` | `{0}` | `{1}` | `∅` |
| 2 | `{0,1}` | `{0,1}` | `{1,2}` | `∅` |
| 3 | `{0,1,2}` | `{0,1}` | `{1,2}` | `{2}` |
| 4 | `{0,1,2}` | `{0,1}` | `{1,2}` | `{2}` |

Reading rows 3 and 4: the set at the header grew no further, so no more propagation is needed. States on the `true` edge, back edge, and exit edge have also stabilized.

> **Do not confuse:** Although the table has four update rounds `H₁…H₄`, the actual program executes the loop body only twice. "Round" in the table is a computation step of the static analyzer, not the number of `while` iterations at runtime.

## 5. Why Is This the Least Fixed Point?

There may exist more than one set satisfying `F(S) = S`. For instance, with `F` defined in Section 3, `{0,1,2,9}` is **not** a fixed point because after filtering and incrementing, 9 is not regenerated. However, larger fixed points could exist if the domain and transfers allowed self-sustaining extra states.

In the model under consideration, starting from **`⊥ = ∅`** and iterating a **monotone** transfer yields the ascending chain:

```text
∅ ⊆ {0} ⊆ {0,1} ⊆ {0,1,2}
```

Set `{0,1,2}` is the smallest set containing initial value `0` and **closed** under the rule "if `v < 2`, return with `v+1`." No extra value is needed to explain feasible behavior.

To check this directly:

```text
F({0,1,2})
= {0} ∪ {v+1 | v ∈ {0,1,2}, v < 2}
= {0} ∪ {1,2}
= {0,1,2}
```

Hence `{0,1,2}` is indeed a fixed point. It also contains every required value: `0` generates `1`, `1` generates `2`. Removing any of those three elements ceases to be a closed solution of the equation.

On the finite subset domain of `{0,1,2}`, monotone updates from bottom terminate. In general analysis with infinite domains or unbounded ascending state chains, this process may fail to terminate without acceleration techniques.

## 6. From One Equation to Analyzing All CFG Nodes

In Section 4 we collapsed the CFG's behavior into a single function `F` at the header for ease of calculation. A practical tool typically maintains information at **multiple nodes or edges**.

Standard notation:

- `IN[B]`: state entering block `B`.
- `OUT[B]`: state after executing `B`'s statements.
- `Pred(B)`: blocks with an edge leading into `B`.
- `transfer_B`: transfer function of block `B`.

For forward analysis and a suitable join operator:

\[
IN[B] = \bigsqcup_{P \in Pred(B)} OUT[P]
\]

\[
OUT[B] = transfer_B(IN[B])
\]

When conditional branches exist, states sent along different edges must be **filtered by the guard**. A separate transfer function per edge can be used instead of a single shared `OUT[B]`.

In `countToTwo`:

| Block / edge | Transfer function for value sets |
| --- | --- |
| `E`: `x = 0` | Produces `{0}` |
| `H → B` (condition true) | Keeps `v < 2` |
| `B`: `x++` | Turns each `v` into `v+1` |
| `B → H` | Sends post-`B` set back to header |
| `H → R` (condition false) | Keeps `v ≥ 2` |
| `R`: `return x` | Reads values on exit edge |

Specifically, **join at the header** is not adding values or taking an average. It combines **possibilities**. For set domains, join is union. For intervals, join is the smallest interval enclosing both. For nullability, joining `Null` and `NonNull` usually gives `MaybeNull`.

### How should unreachable nodes be handled?

If an edge cannot occur, its state is `⊥`. When computing join:

```text
{0} ⊔ ∅ = {0}
```

This expresses that an unreachable path **adds no** new possibilities. Never confuse `⊥` with "variable equals 0": in the first example, `{0}` is a feasible state, whereas `∅` means no state.

## 7. Worklist Algorithm: Updating Only Where Changes Occur

The table in Section 4 used **synchronous rounds** at the header: `Hₖ₊₁` computed from `Hₖ`. That is easy to learn, yet real analyzers typically use a **worklist** to avoid rescanning unchanged parts.

Idea:

1. Set every node's state to `⊥`.
2. Push initial info from `Entry` onto the queue.
3. Pop an item and merge it into the target node's state.
4. If the state **did not change**, do not propagate further from that node.
5. If the state **changed**, apply transfer and forward results along outgoing edges.
6. Continue until the queue is empty.

Pseudocode:

```text
for each node:
    state[node] = BOTTOM

worklist.push((ENTRY, initialState))

while worklist is not empty:
    (node, incoming) = worklist.pop()
    updated = join(state[node], incoming)

    if updated == state[node]:
        continue

    state[node] = updated

    for each edge from node to successor:
        outgoing = edgeTransfer(edge, transfer(node, updated))
        worklist.push((successor, outgoing))

return state
```

This is a **conceptual description**, not a generic framework handling all CFG kinds, exceptions, and abstract domains. For forward problems, it highlights the decisive rule: **a node triggers downstream work only when new info genuinely changes its state**.

### A worklist can process the same node multiple times

An update trace might look like:

```text
E sends {0}      → H changes from ∅ to {0}
H true branch    → B receives {0}
B sends {1}      → H changes to {0,1}
H true branch    → B receives {0,1}
B sends {1,2}    → H changes to {0,1,2}
H false branch   → R receives {2}
B sends again    → H unchanged: no need to continue
```

Exact ordering depends on how the queue is structured (FIFO, LIFO, CFG traversal order...) and how the tool stores edge states. **Different schedules may take different step counts yet still converge to the same least fixed point** when the domain and transfers satisfy computation criteria and no result-altering heuristics are used.

For large graphs, scheduling by **strongly connected components (SCCs)** can reduce redundant updates inside loops. However, that is an implementation optimization; to understand the lesson, simply grasp "only propagate on change."

## 8. Changing Representation Domains: Same CFG, Different Results and Costs

In `countToTwo`, we used **exact value sets** for illustration. When analyzing an `int` variable with many values or an unbounded loop, storing every individual number can consume too much memory.

A commonly used domain is **number intervals** (*interval domain*).

### 8.1. Join in the interval domain

We represent `{0,1}` as interval `[0,1]` and `{0,1,2}` as `[0,2]`. In this example, values are contiguous so intervals introduce no extra values.

| Round | Value set at `H` | Corresponding interval |
| --- | --- | --- |
| 0 | `∅` | `⊥` |
| 1 | `{0}` | `[0,0]` |
| 2 | `{0,1}` | `[0,1]` |
| 3 | `{0,1,2}` | `[0,2]` |
| 4 | `{0,1,2}` | `[0,2]` (stable) |

For an interval `[a,b]`, simple transfers are:

```text
Guard x < 2  : intersect [a,b] with (-∞,1]
Guard x >= 2 : intersect [a,b] with [2,+∞)
x++          : [a,b] → [a+1,b+1], provided no overflow occurs
Join         : hull([a,b], [c,d]) = [min(a,c), max(b,d)]
```

The **overflow** condition is crucial: mathematical integer interval formulas do not automatically hold for 32-bit Java `int`. A tool aiming for soundness must model overflow, bound input domains, or return results covering all runtime values.

In `countToTwo`, the guard ensures `x++` runs only when `x ∈ {0,1}`, so no overflow occurs and the formulas above are valid.

### 8.2. An information-losing join

Consider another example:

```java
static int divideByOneOrMinusOne(boolean choice) {
    int d;
    if (choice) {
        d = 1;
    } else {
        d = -1;
    }
    return 10 / d;
}
```

The true set right before division is `{-1,1}`, so **there is no division-by-0 path**.

Yet join in the interval domain gives:

```text
[-1,-1] ⊔ [1,1] = [-1,1]
```

Interval `[-1,1]` includes an extraneous `0`. A tool tracking only intervals may report `POSSIBLE_DIVISION_BY_ZERO` even though the code has no such buggy path. This is a **false positive from approximation**, not a conclusion that Java actually uses `d = 0`.

Lesson: **a fixed point in an abstract domain can be stable yet still contain extraneous information**. "Converged" does not mean "accurately described every behavior."

## 9. Why Does Iterating from Bottom Not Always Finish Quickly?

For small finite sets, ascending chains of information can change only finitely many times. Yet mathematical integer interval analysis can generate chains with no finite upper bound.

Simulating a loop that can increment many times:

```java
static int advance(int limit) {
    int x = 0;
    while (x < limit) {
        x++;
    }
    return x;
}
```

If `limit` is unknown beforehand, the tool may need to represent large intervals or very many states. Treating `x` as a mathematical integer without enough bound constraints, naive updates can generate the chain:

```text
[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ [0,3] ⊑ ...
```

With Java `int`, the concrete value space is finite yet huge; furthermore, `x++` can overflow unless proven not to. Thus, one should not take mathematical-integer intuition and ignore Java semantics when verifying an analyzer's soundness.

### 9.1. Widening: accepting detail loss to converge

**Widening** is controlled expansion that helps an information chain reach a stable state in finitely many steps in domains with long or infinite ascending chains.

Conceptual example on mathematical integer intervals:

```text
Old state : [0,0]
New state : [0,1]
Widening  : [0,+∞]
```

Interval `[0,+∞]` covers every non-negative value of `x` yet is less precise than `[0,1]`. It can make it harder for the tool to prove upper bounds, such as "index is always less than array length."

**Widening is not the normal update in the `countToTwo` table.** In that small problem, the three values `0,1,2` sufficed to converge exactly. Widening becomes necessary when analyses on large domains cannot wait to step one unit at a time.

### 9.2. Narrowing: trying to tighten back after widening

After widening yields a sufficiently covering result, some algorithms perform additional **narrowing** rounds to exploit conditions and shrink extraneous parts.

For instance, knowing `x ≥ 0` and branch condition `x < 2`, values entering the loop body can narrow to `[0,1]`, even if the pre-filter state was `[0,+∞]`. After safe increment, the back-edge result lies in `[1,2]`.

For analyses with widening, it is important to inspect the **final state after all updates/accelerations**, rather than assuming every widening yields the same false-positive rate. Results depend on widening thresholds, traversal order, filtering conditions, narrowing techniques, and the abstract domain.

## 10. Monotonicity, Soundness, and Convergence Conditions

These three concepts are related yet distinct:

| Concept | Question | Example in lesson |
| --- | --- | --- |
| **Monotonicity** | When input represents more states, does output ever represent fewer in violation of ordering rules? | `S ⊆ T` implies `F(S) ⊆ F(T)` for `countToTwo`'s transfer |
| **Sound over-approximation** | Does every concrete state lie within the set represented by the analysis? | The set at `H` must contain all values reachable at loop header |
| **Convergence** | After finitely many updates, does the algorithm stop at a stable state? | `H₃ = H₄ = {0,1,2}` |

A monotone transfer on a finite domain updated from bottom with join converges in finitely many steps. Yet **monotonicity alone does not guarantee computation loops terminate on every infinite domain**. Widening is designed to address this in many frameworks.

In static analysis design, one must consider simultaneously:

- **Domain:** can it express the property to prove?
- **Transfer function:** does it accurately cover Java statement semantics, both arithmetic and exceptions?
- **Join:** does it preserve all states from predecessor branches?
- **Iteration strategy:** does it reach a stable state within resource limits?
- **Assumptions:** to what extent are reflection, libraries, concurrency, and external environments modeled?

A stable state **missing real paths** is no safety proof. A sound state that is overly broad can produce many false warnings.

## 11. Connecting to Common Java Analysis Types

Static analysis users do not need to compute every fixed point by hand, yet understanding update tables helps interpret warnings accurately.

### 11.1. Nullability analysis across loops

```java
static int lastLength(String[] values) {
    String last = null;
    for (String value : values) {
        last = value;
    }
    return last.length();
}
```

`last` starts as `null`. If the array is empty, the loop body **does not execute**; `last.length()` throws `NullPointerException`. Even when the array is non-empty, the final element may be `null`.

A nullability analysis may use the domain:

| State | Meaning |
| --- | --- |
| `Null` | Definitely `null` |
| `NonNull` | Definitely non-`null` |
| `MaybeNull` | May be `null` or non-`null` |
| `⊥` | No reachable state |

At the merge point before the loop condition, `Null` from initialization and `MaybeNull` from the body can join to `MaybeNull`. After convergence, a `POSSIBLE_NULL_DEREFERENCE` warning is grounded: **real inputs exist**, such as an empty array.

If the contract calls for returning 0 when there is no non-null element, a clear way to write it is:

```java
static int lastLength(String[] values) {
    if (values == null) {
        return 0;
    }
    String last = null;
    for (String value : values) {
        last = value;
    }
    return last == null ? 0 : last.length();
}
```

Returning `0` is a **business decision of the example**, not the only possible fix. The key point is that the final condition guards the dereference across all exit paths.

### 11.2. Initialized and definitely non-`null` are two different properties

```java
static String selectedName(boolean enabled) {
    String result = null;
    if (enabled) {
        result = "ready";
    }
    return result;
}
```

Variable `result` is **definitely assigned** from the beginning because it received `null`. Yet at `return`, the result can be `null` or `"ready"`.

Definite assignment (**must** style) and nullability (often **may**-possibility model) use different merge operators. Do not equate "already holds a value" with "value is safe to dereference."

### 11.3. Taint analysis across loops

Suppose an application collects strings from an external source and concatenates them multiple times:

```java
static String joinInputs(java.util.List<String> userInputs) {
    String result = "";
    for (String part : userInputs) {
        result = result + part;
    }
    return result;
}
```

If `part` can be untrusted data, the `Tainted` property can propagate across string concatenation. Loops require propagating the property across the back edge until the state at the loop header stabilizes.

A simple taint domain can be the powerset of `{Trusted, Tainted}`; join is set union and `result` becomes `Tainted` when concatenated with `Tainted` data per defined taint policy. Still, actual outcomes depend on how the tool handles `null`, sanitization functions, and sinks. **Being tainted does not automatically mean a vulnerability is exploitable.**

### 11.4. Path analysis in Java bytecode

A bytecode analyzer can construct a CFG from JVM instructions, conditional jumps, table switches, and exception tables. An exception edge from a call can change the state at a handler and then propagate onward across the CFG. Fixed-point algorithms apply in principle, while transfer functions must reflect bytecode semantics, stack/locals, method calls, and modeled exception edges.

Hence, the same "propagate information until stable" problem appears in both source and bytecode analysis, though representations and rule kinds differ.

## 12. How to Check a Fixed-Point-Based Warning

Suppose a tool reports:

```text
Rule: POSSIBLE_DIVISION_BY_ZERO
Location: Calculator.java:42
State at division: denominator in [-1, 1]
Path: branches join before division
```

This is an illustrative output format. To evaluate it:

1. **Identify the CFG node and incoming paths:** How many branches and back edges reach the division?
2. **Check the domain used:** Does the tool store individual values, intervals, signs, branch conditions, or inter-variable relations?
3. **Inspect joins:** Did value `0` arise from a real code assignment or simply because interval `[-1,1]` includes it?
4. **Check loop stabilization:** Did the warning take a final state or an intermediate state during calculation?
5. **Look for a concrete input:** Can a valid path be constructed with a zero divisor?
6. **Fix the root cause if buggy:** Add guards, precondition constraints, or fix arithmetic.
7. **If a false positive:** Document the invariant/path ruling out the bug; consider improving code clarity or analysis modeling before suppressing.
8. **Rerun IDE/build/CI:** Verify the warning and tests protecting the risky path.

**Do not assume the tool "trial-ran the loop" because it reports state approximations after a few rounds.** The analyzer is merely computing abstract constraints or state sets, independent of runtime iteration counts.

## 13. Hand-Calculation Practice Exercises

### Exercise 1 — Complete the next two rounds

Given the equation:

\[
H_{k+1} = \{0\} \cup \{v+1 \mid v \in H_k,\ v < 3\}
\]

with `H₀ = ∅`. Compute `H₁` through `H₅`, and state when it stabilizes. This loop corresponds to `int x=0; while (x<3) x++;`.

### Exercise 2 — Re-reading the main table

In `countToTwo`, why is `H₂={0,1}` rather than `{0,1,2}`? When does `2` appear on the `false` edge going to `return x`? In an asynchronous worklist algorithm, must the *queue-processing step count* match the round count in the table?

### Exercise 3 — Distinguishing bottom and value 0

Explain the difference between `⊥ = ∅` and `{0}` in the value-set domain. Joining `{0}` with `∅` gives what? Joining `{0}` with `{1}` gives what?

### Exercise 4 — Condition filtering before updating

At the header, we have `H={0,1,2}` for loop `while(x<2) x++;`. If we skip filtering `x<2` and send all of `H` into `x++`, what spurious value is created? Why can this make warnings less precise?

### Exercise 5 — Interval domain join

Two branches give `d=-2` and `d=2` respectively, then code executes `100/d`. Write the real value set, smallest covering interval, and explain whether division by zero should be concluded as actually occurring from the interval alone.

### Exercise 6 — Fixed points and widening

Suppose interval analysis encounters a very long chain `[0,0]`, `[0,1]`, `[0,2]`, ... Why might an algorithm use widening? After widening to `[0,+∞]`, what information can the tool lose? Name one way to improve precision.

### Exercise 7 — Nullability analysis across loops

For `lastLength` in Section 11.1, give an input causing `NullPointerException`. If we only know array elements are `NonNull` yet the array can be empty, is the warning at `last.length()` still justified?

### Solution Hints

- **Exercise 1:** `H₁={0}`, `H₂={0,1}`, `H₃={0,1,2}`, `H₄={0,1,2,3}`, `H₅={0,1,2,3}`. Stabilizes at `H₄=H₅`; exit edge receives only `{3}`.
- **Exercise 2:** `H₂` is computed from `H₁={0}`, so it only adds `1`. Value `2` enters `H₃` and takes the `false` edge in round 3. A worklist may take a different step count due to scheduling yet still finds the same fixed point in this model.
- **Exercise 3:** `∅` means no state is reachable, whereas `{0}` means there is a state with `x=0`. `{0} ⊔ ∅ = {0}`; `{0} ⊔ {1} = {0,1}`.
- **Exercise 4:** Incrementing `2` as well produces spurious `3` on the back edge. Afterward, the analysis may think the loop carries more values, losing the exact conclusion that the method returns `2`.
- **Exercise 5:** Real set `{-2,2}`; interval `[-2,2]` also contains `0`. No real path assigns `0` in the example, so a division-by-0 warning from the interval may be a false positive.
- **Exercise 6:** Widening accelerates convergence at the expense of losing concrete upper bounds. One can use widening thresholds, branch filtering, narrowing, or a more precise domain.
- **Exercise 7:** An empty array leaves `last` as `null`. Even when all elements are non-`null`, an empty array can still trigger the bug because the loop body runs zero times.

## 14. Things to Remember

- A fixed point is a state where **further updates produce no change**: `F(X*) = X*`. For monotone forward analyses from bottom, we usually seek the least fixed point fitting the data-flow equations.
- On CFGs with loops, the header receives information from **Entry** and the **back edge**. Hence join and transfer must be iterated.
- Example `countToTwo` produces `∅ → {0} → {0,1} → {0,1,2}`; when the next step produces no change, the header state has stabilized. The exit branch receives only `{2}`.
- **Do not confuse analysis update counts with runtime loop iterations.** A worklist method may update the same node multiple times and stop when no changes remain.
- Join depends on the **abstract domain**: value sets use union; intervals use interval hull; nullability and taint have their own lattices.
- A stable fixed point **does not mean** absolute precision; approximations and widening can retain extraneous states leading to false positives.
- Analysis correctness depends on the domain, transfers, condition handling, exceptions, overflow, and Java program assumptions.
- Understanding update tables helps read static analysis warnings in IDEs, builds, and CI as **conclusions about reachable states**, then verify them via concrete paths and code contracts.

**Terms:** control-flow graph (CFG), basic block, header, back edge, forward data-flow analysis, transfer function, join, bottom, lattice, IN/OUT, worklist, fixed point, least fixed point, monotonicity, convergence, interval domain, widening, narrowing, false positive.

**Scope note:** Hand calculations in this lesson use a small value-set domain and do not aim to simulate every way a Java analyzer handles heap, concurrency, reflection, or exceptions. Concrete tools may differ in scheduling, domains, and guarantee levels, yet the principle of propagating information to a fixed point underlies many data-flow analyses.
