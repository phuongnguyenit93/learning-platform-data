# Basic Worklist Algorithm

## 1. Why Does Static Analysis Need a Worklist Algorithm?

When inspecting a Java method, a static analysis tool must propagate information across statements and branches. For instance, before `value.length()` it needs to know whether `value` can be `null`; before `array[index]` it needs to know whether the index is valid. With straight-line programs, statements can be read sequentially. Yet upon encountering `if`, `switch`, and especially **loops**, the state at one point can depend on the analysis result at that very same point from a previous round.

The **worklist algorithm** is a way to compute information at nodes of a **Control-Flow Graph (CFG)**: start at the entry point, propagate states along edges, record changes, and **re-analyze only affected nodes**. It is commonly used to find a **fixed point** of a system of data-flow analysis equations.

This lesson belongs to the **Fixed Points** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. Worklists help implement analyses such as *reaching definitions*, *liveness*, constant propagation, nullability, value intervals, and analyses underlying rules that detect bugs or security risks in Java. Understanding the algorithm helps you read warnings, identify false positives, and understand how an analyzer runs inside an IDE, build, or CI.

**Goal:** after this lesson, you can explain `IN`/`OUT`, `join`, `transfer`, worklist, and fixed point; hand-trace several analysis iterations on a small CFG; distinguish *convergence* from *absolute precision*; and recognize when `widening` is needed.

## 2. Components Needed Before Running a Worklist

### 2.1. CFG: control-flow nodes and edges

Each CFG **node** can represent a single statement or a **basic block** (a sequence of statements with one entry and one exit in normal control flow). **Edges** indicate where control can transfer from one node to another. Branches create two or more edges; loops create back edges.

```java
static int choose(int x, boolean enabled) {
    int result = x;
    if (enabled) {
        result = 10;
    }
    return result;
}
```

```mermaid
flowchart TD
    A["B0: result = x"] --> B{"B1: enabled?"}
    B -- "true" --> C["B2: result = 10"]
    B -- "false" --> D["B3: branch merge"]
    C --> D
    D --> E["B4: return result"]
```

To analyze the values that can reach `return`, states from the `true` and `false` branches must be **merged** at `B3`. CFG processing order may differ from source-text order, especially with loops.

### 2.2. States and abstract domains

An **abstract state** describes information the tool knows at a program point. For example:

| Analysis type | Example state | Meaning |
| --- | --- | --- |
| Nullability | `value = NonNull`, `other = MaybeNull` | `value` is definitely not `null`; `null` cannot be ruled out for `other`. |
| Value interval | `index ∈ [0, 9]` | Every actual runtime value of `index` is covered by this interval. |
| Reaching definitions | `x ← {d0, d1}` | Two assignment sites `d0`, `d1` may be the most recent definition of `x` along paths reaching here. |
| Liveness | `{x, y}` | Current values of `x`, `y` may still be read before being overwritten. |

The **abstract domain** specifies valid states, precision ordering, and required operations. This lesson uses an over-approximating model: information must cover **every genuinely feasible case** within its assumptions, even if it includes extra cases that do not occur.

### 2.3. `⊥`, `⊤`, `join`, and ordering `⊑`

Write `a ⊑ b` when `a` is **at least as precise as** `b` (the set of concrete states represented by `a` is a subset of that represented by `b`).

- **`⊥` (*bottom*)**: no states represented; typically initializes a node that has not received incoming path information yet.
- **`⊤` (*top*)**: no useful constraint within the considered domain; for example, a reference variable can be `null` or non-`null`.
- **`a ⊔ b` (*join*)**: approximates combining information from two paths, with precision **no higher than** either input (`a ⊑ a ⊔ b`, `b ⊑ a ⊔ b`).

Example with the **nullness domain**:

```text
Null ⊔ NonNull = MaybeNull
NonNull ⊔ NonNull = NonNull
⊥ ⊔ Null = Null
```

Example with the **interval domain** over mathematical integers:

```text
[1, 3] ⊔ [7, 9] = [1, 9]
[0, 4] ⊔ [2, 6] = [0, 6]
⊥ ⊔ [2, 2] = [2, 2]
```

`join` can **lose precision**: the true value set `{1, 2, 3, 7, 8, 9}` is replaced by `[1, 9]`, which includes `4`, `5`, `6`. This explains one source of false positives, though it does not mean `join` is allowed to drop true values.

### 2.4. Transfer function

A **transfer function** describes a node's effect on the state. For example:

```java
int count = 3;       // After assignment: count = [3, 3]
count = count + 2;   // If int does not overflow: count = [5, 5]
```

With nullness analysis:

```java
String text = null;       // text = Null
text = "ready";           // text = NonNull
```

On **conditional edges**, transfer can **filter state (branch refinement)**:

```java
if (text == null) {
    // text = Null on the true edge
} else {
    // text = NonNull on the false edge
}
```

In a simple model, each basic block has one `transfer`; when branch constraints must be tracked, a separate transfer can be placed on **each edge**. A practical Java analyzer must also handle exceptions, call side effects, and integer overflow semantics.

## 3. What Is a Fixed Point?

A **fixed point** is a state where further applications of the analyzer's update steps **no longer change the result**. In programs with loops, the state at the loop header is formed by both incoming paths from outside and the back edge from the loop body.

Illustrated via the equation system of a **forward analysis**:

\[
IN[n] = \bigsqcup_{p \in Pred(n)} OUT[p]
\]

\[
OUT[n] = F_n(IN[n])
\]

Where `Pred(n)` is the predecessor set of node `n` and `F_n` is the node's transfer function. At **entry**, initial state must be supplied as a dedicated source; it must not be accidentally overwritten with `⊥` when no predecessors exist. With conditional edges, a more general formula uses `F_(p→n)` and merges **edge-filtered states**.

At a fixed point, re-solving the equations in this manner creates no new information. This does **not** mean every concrete value has been computed exactly: a fixed point of the interval domain can still contain infeasible states.

### 3.1. Why is visiting each node exactly once usually not enough?

```java
static int accumulate(int n) {
    int total = 0;
    while (n > 0) {
        total += n;
        n--;
    }
    return total;
}
```

The return path from the `while` body can bring new information to the loop condition, which then affects the loop-exit path. If each node is visited only once, the state at `return` may lack possibilities generated by later iterations.

```mermaid
flowchart TD
    A["B0: total = 0"] --> B{"B1: n > 0?"}
    B -- "true" --> C["B2: total += n; n--"]
    C --> B
    B -- "false" --> D["B3: return total"]
```

**Worklist** solves this by placing `B1` back onto the queue whenever `B2` supplies a new state. Updates can repeat multiple times until no changes remain to propagate.

## 4. Forward Worklist Algorithm: Step by Step

Treat `state[n]` as the state **entering node `n`**. Given a constructed CFG and initial state `initial`, the basic algorithm is:

```text
for each node n:
    state[n] = ⊥

state[Entry] = initial
worklist = [Entry]

while worklist is not empty:
    n = worklist.pop()

    for each successor s of n:
        # Effect of n and condition on edge n -> s
        candidate = transferEdge(n, s, state[n])

        # Merge info with paths reaching s previously
        merged = join(state[s], candidate)

        if merged != state[s]:
            state[s] = merged
            worklist.push(s)   # can avoid duplicate s in queue
```

This is **pseudocode for edge-propagating forward analysis**. `transferEdge` covers effects inside the node and edge constraints. The pseudocode treats `Entry` as a synthetic node with no incoming back edges and `initial` as holding input information; tools with multiple entry points or exception models need corresponding initialization rules.

Steps to remember:

1. **Initialize:** every unreached node starts at `⊥`; `Entry` receives `initial`.
2. **Pop a task:** pick a node whose incoming state just changed (or is awaiting initial processing).
3. **Compute effect:** apply transfer and conditions on each outgoing edge.
4. **Join:** merge the new result with the state stored at the target node.
5. **Re-enqueue only when needed:** if the target state changed, push that node onto the worklist.
6. **Stop:** an empty list means no pending changes remain to propagate; a fixed point with respect to the active update rules has been reached.

**Important:** worklist is a **scheduling and propagation mechanism**. It does not decide what states represent, prove paths feasible, or guarantee a warning is true; result quality comes from the **abstract domain, transfers, join, and Java model**.

### 4.1. Why is `if merged != state[s]` a cost-saving point?

Visiting an edge does not always change the target's information. For example:

```text
state[s]  = [0, 10]
candidate = [3, 5]
join      = [0, 10]   # unchanged
```

When unchanged, rerunning nodes after `s` will yield no new information in a standard monotone propagation algorithm. Conversely, if `candidate = [8, 20]`, join produces `[0, 20]`, so `s` must be queued to propagate the newly added information.

### 4.2. The queue is a set of pending tasks

You can use a FIFO queue, LIFO stack, or priority queue. When a node is already in the queue, typically **no duplicate copy** of that node needs to be added: the new state is already saved in `state[n]`; when processed, it will read the latest state. *Enqueue-if-absent* usually saves resources without changing the target solution if the algorithm and transfers remain valid.

Avoid assuming **FIFO is always best**. Traversal order can strongly influence recomputation counts; the fixed-point property depends on monotonicity, the domain, and termination conditions, not on strictly using FIFO.

## 5. Tracing Worklist by Hand with Reaching Definitions

To see the scheduling mechanism clearly without complex arithmetic, we use **reaching definitions** analysis. Consider:

```java
static int lastAssigned(int n) {
    int x = 0;       // d0: first definition of x
    while (n > 0) {
        x = n;       // d1: definition of x inside loop
        n--;
    }
    return x;        // reads x
}
```

For variable `x` alone, state is the **set of definition sites** that may be the most recent assignment before a program point:

```text
Domain: 𝒫({d0, d1}) = {∅, {d0}, {d1}, {d0,d1}}
bottom: ∅
join:   set union (∪)

Effect B0 (x = 0): replaces definition set of x with {d0}
Effect B2 (x = n): replaces definition set of x with {d1}
Effect B1/B3:      keeps definition set of x unchanged
```

A new assignment to `x` **kills** older definitions of `x` on the current path and **generates** the new definition. Definitions of other variables like `n` are omitted here to focus on the worklist mechanism.

Corresponding CFG:

```mermaid
flowchart TD
    B0["B0: x = 0 (d0)"] --> B1{"B1: n > 0?"}
    B1 -- "true" --> B2["B2: x = n (d1); n--"]
    B2 --> B1
    B1 -- "false" --> B3["B3: return x"]
```

### 5.1. Tracking key updates

Assume input `n` is unknown, so in this **reaching-definitions-only** example, both `true` and `false` edges of the loop condition are considered. The table records **major update events**; a row does not necessarily correspond to exactly one processing loop under a specific schedule.

| Event | Processed node / edge | New information | Why continue processing? |
| --- | --- | --- | --- |
| 1 | `B0 → B1` | `IN[B1] = {d0}` | Initializing `x` lets `d0` enter the loop condition. |
| 2 | `B1 → B2` | `IN[B2] = {d0}` | Loop may execute its first iteration. |
| 3 | `B1 → B3` | `IN[B3] = {d0}` | If skipping the loop, `return` sees definition `d0`. |
| 4 | `B2 → B1` | `OUT[B2] = {d1}`; `IN[B1] = {d0,d1}` | Back edge adds possibility `d1`, so **`B1` is re-enqueued into the worklist**. |
| 5 | Reprocess `B1` | `IN[B2]` and `IN[B3]` expand to `{d0,d1}` | Targets from `B1` receive the additional definition from the prior iteration. |
| 6 | Reprocess `B2` | `OUT[B2]` stays `{d1}` | No new change reaches `B1`; this propagation cycle stops. |

At `return x`, the result is:

```text
IN[B3] = {d0, d1}
```

This matches Java: if `n <= 0` initially, `x` keeps the value from `d0`; if `n > 0`, there was at least one assignment at `d1` before exiting the loop. **The analysis result is a set of reachable assignment sites**, not a set of `int` values of `x`: the value from `d1` still depends on `n` at assignment time.

### 5.2. The final pass produces no new information

In this reaching definitions analysis, `B2` always executes `x = n`, so whether it receives `{d0}`, `{d1}`, or `{d0,d1}`, after `B2` the definition set of `x` is still `{d1}`. Once `B1` already holds `{d0,d1}`, joining `{d1}` changes nothing:

```text
IN[B1] = {d0,d1}
candidate from B2 = {d1}
join = {d0,d1} ∪ {d1} = {d0,d1}
```

The worklist empties. This is a **fixed point** of the defined analysis. Because states have at most four elements in this powerset domain, no infinite strict expansion chain can exist.

## 6. Second Example: Edge-Wise Nullness Analysis

In Java applications, worklists are also used with the `null` information domain. Consider:

```java
static int safeLength(String input, boolean replace) {
    String value = input;
    if (replace) {
        value = "guest";
    }
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Without a `@NonNull` contract on `input`, we start with `input = MaybeNull` and `value = MaybeNull` after the assignment. Simple model:

```text
Null       : definitely null
NonNull    : definitely non-null
MaybeNull  : may be null or non-null
⊥          : no execution path reaches that location
```

| CFG point | State of `value` | Explanation |
| --- | --- | --- |
| After `value = input` | `MaybeNull` | Unknown whether `input` is `null`. |
| `replace == true` branch after `value = "guest"` | `NonNull` | String literal is definitely non-`null`. |
| `replace == false` branch | `MaybeNull` | Preserves input value. |
| Branch merge point | `NonNull ⊔ MaybeNull = MaybeNull` | Join must retain `null` possibility from `false` branch. |
| `value == null` true edge | `Null` | Goes to `return 0`; does not reach `value.length()`. |
| `value == null` false edge | `NonNull` | This is the only path reaching `value.length()`. |

At `value.length()`, state `NonNull` has been proven along the example's control edges. A checker that inspects only the `MaybeNull` join result **without filtering subsequent branches** may report a false NPE. Conversely, removing `if (value == null)` altogether makes the path `replace == false && input == null` genuinely cause a `NullPointerException`.

This example shows that **a single join** sometimes loses information, while transfers on subsequent edges can restore enough information to verify a specific point.

## 7. Writing a Simple Java Version to Observe Worklist Yourself

The program below illustrates the exact reaching definitions problem from Section 5. It uses **`EnumSet`** as the definition-set domain solely for `x` and **`ArrayDeque`** as the worklist. Indices `0`, `1`, `2`, `3` correspond to `B0`, `B1`, `B2`, `B3` in the CFG.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.EnumSet;
import java.util.List;

public class WorklistDemo {
    enum Definition { D0, D1 }

    private static final List<List<Integer>> NEXT = List.of(
            List.of(1),    // B0 -> B1
            List.of(2, 3), // B1 -> B2 or B3
            List.of(1),    // B2 -> B1 (back edge)
            List.of()      // B3: exit
    );

    static EnumSet<Definition> transfer(int block, EnumSet<Definition> input) {
        if (block == 0) {
            return EnumSet.of(Definition.D0); // x = 0
        }
        if (block == 2) {
            return EnumSet.of(Definition.D1); // x = n, kill D0
        }
        return input.clone();                  // unchanged at B1/B3
    }

    public static void main(String[] args) {
        List<EnumSet<Definition>> in = new ArrayList<>();
        for (int i = 0; i < NEXT.size(); i++) {
            in.add(EnumSet.noneOf(Definition.class));
        }

        Deque<Integer> queue = new ArrayDeque<>();
        boolean[] queued = new boolean[NEXT.size()];
        queue.addLast(0); // enqueue entry even though initial state is empty
        queued[0] = true;

        while (!queue.isEmpty()) {
            int block = queue.removeFirst();
            queued[block] = false;
            EnumSet<Definition> after = transfer(block, in.get(block));

            for (int successor : NEXT.get(block)) {
                // Join = set union. Update only when a new definition is added.
                if (in.get(successor).addAll(after) && !queued[successor]) {
                    queue.addLast(successor);
                    queued[successor] = true;
                }
            }
        }

        System.out.println(in.get(3)); // [D0, D1]
    }
}
```

Save as `WorklistDemo.java` in a separate Java project to try (JDK 9+ because it uses `List.of`), then run:

```bash
javac WorklistDemo.java
java WorklistDemo
```

This sample intentionally does **not** track the `n > 0` condition, ignores exceptions, and does not distinguish a reachable node with an empty reaching-definitions set from an unreachable node. It is enough to observe **queue + transfer + join + enqueue only on change**. In a real analyzer, use a separate `⊥` state for unreachability when an empty definition set is also a valid reachable state.

### 7.1. Checking the result manually

- Right after `B0`, `x` only has definition `D0`.
- After at least one execution of `B2`, the most recent definition of `x` is `D1`.
- At `B3`, both possibilities must be kept, so the output is `[D0, D1]` (enum display order).
- Rerunning `B2` after receiving `D1` does not alter its output; the worklist loop stops.

Looking at the code, `addAll(after)` both performs **join** and returns **whether a change occurred**. This directly implements the general algorithm's `if merged != state[successor]` check.

## 8. When Is a Worklist Guaranteed to Terminate?

A finite worklist **does not automatically guarantee convergence**: even on a CFG with few nodes, the state at a node can still change infinitely many times in the chosen model. To guarantee termination for the basic propagation algorithm, consider these conditions:

1. **Finite CFG** with finitely many analyzed nodes/edges.
2. **Finite-height domain**, or a convergence-forcing mechanism such as *widening*.
3. **Monotone transfers and join** under the abstract ordering: adding input possibilities must not drop a needed output possibility.
4. **Ascending updates under `⊑`**: `state[n]` is replaced only with `state[n] ⊔ candidate` (or a valid conservative expansion).
5. **Fair scheduling**: every node marked changed is eventually processed; no task is starved in the queue forever.

If the domain has finite height, each node can **strictly increase** only finitely many times. Once no further growth occurs, the worklist empties. For a monotone data-flow equation system properly initialized from `⊥`, the algorithm finds the **least fixed point under the precision ordering** satisfying the chosen model's propagation constraints.

That differs from finding **exact runtime states**. For instance, reaching definitions may have fixed point `{d0,d1}` without recording the correlation between `n`'s value and which definition was used on each path.

### 8.1. Finite definition-set domains differ from interval domains

With `k` assignment sites in a program, the definition-set domain is `𝒫(Defs)`, comprising `2^k` sets, yet each state can grow only by adding finitely many definitions. Thus, worklist guarantees convergence without widening.

Conversely, consider intervals over **mathematical integers**:

```text
[0, 0] ⊑ [0, 1] ⊑ [0, 2] ⊑ [0, 3] ⊑ ...
```

This chain can ascend without stopping in an interval domain with `+∞`. For Java `int` variables, the concrete number domain is finite, yet the number of steps can still be far too large to wait for convergence one unit at a time. Therefore **widening** remains valuable for performance and scalability.

### 8.2. Widening: quickly relaxing to a stable approximation

```java
static int countToHundred() {
    int i = 0;
    while (i < 100) {
        i++;
    }
    return i;
}
```

When tracking `i`'s interval at the loop check, results can grow from `[0,0]` through `[0,1]`, `[0,2]`... and eventually to `[0,100]`. For a loop with a large or unknown bound, such iteration can take many steps.

An **illustrative interval widening rule** detects a growing upper bound and replaces it with `+∞`:

```text
Old state:          [0, 0]
New state:          [0, 1]
Widening produces:  [0, +∞]
```

`+∞` is an abstract symbol meaning "no useful upper bound yet," **not a Java `int` value**. Afterward, the analyzer can use condition `i < 100` or **narrowing** to tighten bounds where appropriate. Widening must be designed to still **cover all actual values**; it must not assume `int` cannot overflow in code where overflow is possible.

Widening is typically applied at specific sites like **loop headers**, not necessarily on every edge. Widening too early can lose bounds needed to prove valid array indices; widening too late can make build/CI analysis very slow.

### 8.3. How do fixed point, widening, and narrowing differ?

| Concept | Role | Note |
| --- | --- | --- |
| **Fixed point** | Stable state under the analysis problem's update rules. | Does not equate to the exact concrete state set. |
| **Widening (`▽`)** | Accelerates convergence by relaxing approximations, typically at loops. | May lose bounds and include non-occurring cases. |
| **Narrowing (`△`)** | Attempts to recover some precision after widening. | Not guaranteed to restore all lost information. |
| **Join (`⊔`)** | Merges possibilities from multiple paths. | Must keep all real possibilities, though it can introduce spurious combinations. |

For the reaching definitions problem in Section 5, the domain is finite so **widening is not needed**. This is important for beginners: a worklist works across many domains; *widening is an accompanying technique when needed*, not a mandatory step in every worklist.

## 9. Worklists Also Solve Backward Analyses

The earlier examples all propagated information **forward** from method start to end. Yet **liveness analysis** propagates information **backward**: a variable is currently "live" if its value may still be read later before being overwritten.

```java
static void example() {
    int a = 1;
    int b = 2;
    System.out.println(a);
}
```

The value of `a` is still needed for `println(a)`, whereas the value assigned to `b` is never read. Liveness analysis from method end back to start uses:

\[
OUT[n] = \bigcup_{s \in Succ(n)} IN[s]
\]

\[
IN[n] = USE[n] \cup (OUT[n] \setminus DEF[n])
\]

Where `USE[n]` are variables read before being defined at the node, and `DEF[n]` are variables assigned, making old values no longer needed.

Instead of pushing **successors** onto the queue when `OUT` changes, backward analysis typically pushes **predecessors** onto the worklist when `IN` changes. The overall mechanism remains: **pop a node, run transfer, join with neighbors, re-enqueue if changed**.

| Analysis | Primary propagation direction | Example properties |
| --- | --- | --- |
| Forward | Predecessors → current node → successors | Reaching definitions, nullness, value intervals, some taint flows |
| Backward | Successors → current node → predecessors | Liveness, needed-value computations, some precondition analyses |

Nothing forces an analyzer to use only one direction. A practical Java tool can combine forward/backward analyses or use an **outer loop** to coordinate results across multiple analyses.

## 10. Implementation Decisions Affecting Performance and Precision

### 10.1. Traversal order and loop handling

For forward analysis, processing nodes roughly in **predecessor-before-successor graph order** helps useful states propagate far in a single pass. A common choice is **reverse postorder (RPO)** on the CFG; backward analysis can use an appropriate reversed order.

With loops, back edges still cause some nodes to be recomputed. Using RPO, priority queues, or processing by **strongly connected components (SCCs)** can reduce transfer invocations in many cases. That is a **scheduling optimization**, not a change to Java semantics or inference rules.

### 10.2. Avoid missing subtle updates

A common implementation bug is re-enqueuing a node only when the state's **type** changes, while missing changes in **content**:

```text
old: {d0}
new: {d0, d1}
```

Both are `Set<Definition>`, yet `d1` was added, so it must be propagated. With intervals, `[0, 10]` and `[0, 20]` are both `Interval` yet differ in upper bound. **Change comparison must rely on abstract-state semantics**, not merely object type or pointer identity.

If states are mutable objects, mutating `state[s]` in place and comparing references can fail to detect changes. Use immutable states or update in a way that clearly distinguishes `old` and `merged`.

### 10.3. Do not forget abnormal branches

```java
static int parse(String input) {
    try {
        return Integer.parseInt(input);
    } catch (NumberFormatException e) {
        return 0;
    }
}
```

A complete CFG has an **exception edge** from the `parseInt` call to the `catch` branch (under matching exception-type conditions). Scheduling only normal return edges prevents the worklist from propagating info to `catch`, potentially falsely concluding `return 0` is dead code. Edges from `finally`, `throw`, `break`, and `continue` must likewise reflect the analyzed control flow.

### 10.4. Intraprocedural vs. whole-program worklist

An analyzer can run an **intraprocedural** worklist over each method's CFG using *summaries* for calls. **Interprocedural** analysis can also maintain a worklist of methods or call contexts affected when information passing across the call graph changes.

With **polymorphic calls**, determining which implementations may be invoked directly affects the edge set of interprocedural analysis. If the call graph model is overly broad, states from multiple implementations get joined and create false positives; if feasible implementations are missed, the analysis may miss bugs.

### 10.5. Solver scope and limits

For large Java projects, analysis time depends on CFG node count, edge count, state size, transfer/join cost, node re-enqueue counts, and call-context counts. Too expensive a rule may be capped by time, state count, or analysis iteration limits.

When a solver stops due to a **resource limit** rather than an empty worklist, **the result must not be called converged**. A tool may promote states to `⊤`, report incomplete results, or apply heuristics; exact behavior depends on the tool and affects warning meaning.

## 11. Connecting Worklist to Warnings and False Positives

The worklist transports information defined by an analyzer. If the domain is too coarse or join drops inter-variable relations, the result **can still converge cleanly under the model** without capturing a true program guarantee.

### 11.1. Converged fixed point still falsely reporting NPE

```java
static int lengthWhenEnabled(boolean enabled) {
    String name;
    int mode;

    if (enabled) {
        name = "active";
        mode = 1;
    } else {
        name = null;
        mode = 0;
    }

    if (mode == 1) {
        return name.length();
    }
    return 0;
}
```

On every execution reaching `name.length()`, `mode == 1` happens only when `enabled` is true, so `name = "active"` and no NPE exists there. However, if an analyzer uses a **nullness domain for `name`** and an **interval domain for `mode`** and merges the two branches independently, it can get:

```text
name = MaybeNull
mode = [0, 1]
```

Filtering on `mode == 1` narrows the interval to `[1,1]`, without automatically narrowing `name` to `NonNull`. The worklist can finish and report *possible null dereference* because the domain lost the correlation `mode == 1 ⇒ name != null`.

This is a **false positive caused by domain precision**, not by the worklist running too few rounds. Advanced approaches such as *trace partitioning*, *path-sensitive analysis*, or relational domains can preserve distinct branch states at the cost of increased time and memory.

### 11.2. When the model lacks edges, a "safe" conclusion cannot be trusted

```java
interface Source {
    String read();
}

static int report(Source source) {
    String text = source.read();
    return text.length();
}
```

If `source` can be `null`, calling `source.read()` can throw NPE. Even when `source` is non-`null`, the result of `read()` can still be `null` depending on the implementation. An analyzer examining only one implementation returning a non-`null` string may draw an inaccurate conclusion. The worklist cannot discover implementations **missing from the call graph model**; it only propagates states along supplied edges.

This matters for code using dependency injection, plugins, reflection, and library APIs. A static analyzer needs sufficiently conservative models of call targets, exceptions, and side effects, while accepting possible false positives when merging multiple cases.

### 11.3. Application to security data flows

An untrusted-data tracker (*taint analysis*) can also run a worklist. Its state describes which values remain marked **tainted**, propagating across assignments/calls, joining at branches, and continuing through loops. When data can reach a sensitive **sink**, such as an SQL execution call using direct string concatenation, the tool has grounds to warn.

```java
import java.sql.Statement;
import java.sql.SQLException;

static void unsafeQuery(Statement statement, String userInput)
        throws SQLException {
    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

If `userInput` originates from untrusted input, **SQL injection** must be considered. Worklist convergence means the **modeled data-flow set has stabilized**, not that the path from source to sink is always feasible in reality. The analyzer needs path conditions, call models, and safe operations like parameterization via `PreparedStatement` to reduce false alarms and missed bugs.

### 11.4. Checklist for checking a warning in IDE, build, and CI

| Question | Meaning for worklist / fixed point |
| --- | --- |
| Which CFG location does the warning belong to? | Identify the node and which edges can actually reach it. |
| From which paths was the state joined there? | Check for spurious possibilities introduced by branch merging. |
| Is there a guarding condition before the use site? | Check whether `true`/`false` edge transfers were applied. |
| Can the reference be mutated by a method or alias? | Inspect call summaries, heap, and data flows. |
| Did the analysis converge or hit a resource cap? | Distinguish an achieved fixed point from an incomplete result. |
| Are JDK, classpath, annotations, and rules consistent between IDE and CI? | Different input models yield different results and precision. |

**No warnings** is not a guarantee of a bug-free program. **Having a warning** does not prove a triggering input exists either; inspect the execution path and possible information loss in the abstract domain. When confirming a false positive, record evidence of branches, conditions, and contracts before considering code edits or properly scoped suppression.

## 12. Common Pitfalls When Implementing a Worklist

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Processing each node only once | Fails to propagate info from loop back edges | Re-enqueue nodes whenever state changes. |
| Forgetting to enqueue `Entry` | No state gets propagated | Explicitly initialize input state and schedule `Entry`. |
| Initializing all nodes to `⊤` for over-approximating may analysis | Can lose all precision from the start | Use `⊥` for unreached nodes, set proper boundary conditions at entry. |
| Using intersection instead of join at merges in may analysis | Can drop real paths and miss bugs | Clearly specify the domain's lattice and merge operator. |
| No conditional edge transfers | Retains infeasible branches, over-reports | Filter state on true/false branches when supported. |
| Re-scheduling all nodes without checking changes | Useless loops, poor performance | Compare old state with new join result. |
| Comparing mutable state by reference | Fails to detect content changes | Compare by value or use immutable states. |
| Assuming loops always finish in a few iterations | Missing info and wrong conclusions | Use valid convergence conditions or widening when needed. |
| Ignoring overflow, exceptions, aliasing | Approximations can become unsound, missing bugs | Properly model Java semantics and dependencies. |

A helpful diagnostic rule: if a tool **misses a possible behavior**, look for bugs in *CFG edges, transfer, join, or termination conditions*. If a tool **reports an impossible behavior**, inspect whether *the domain is too coarse, join drops correlations, or path constraints are missing*.

## 13. Self-Practice with Worklists and Fixed Points

Try answering before opening the solutions. Assume the analyses below are **forward may analyses** using over-approximating join; consider only the conditions stated in each prompt.

### Exercise 1 — When to enqueue a node?

Current state at `B` is definition set `{d0,d1}`. Predecessor `A` sends `{d1}`. What does `join` return? Does `B` need to be pushed back onto the worklist?

### Exercise 2 — One pass is not enough

```java
static int foo(int n) {
    int x = 0;       // d0
    while (n > 0) {
        x = n;       // d1
        n--;
    }
    return x;
}
```

In reaching definitions of `x`, why must `IN` at the loop header contain both `d0` and `d1` at the fixed point? After `B2` assigns `x = n`, which definitions of `x` does `B2`'s output contain?

### Exercise 3 — Joining two nullness states

One branch gives `reference = NonNull`, another gives `reference = Null`. At the merge point, what is the state? Can we conclude `reference.length()` is safe immediately after the merge point?

### Exercise 4 — Distinguishing convergence from precision

```java
static int pick(boolean flag) {
    int x = flag ? 2 : 9;
    return x;
}
```

After joining in the interval domain, what interval represents `x`? Can `x == 5` occur at runtime? If the worklist is already empty, does this discrepancy still exist?

### Exercise 5 — Forward or backward?

To check whether the current value of variable `b` is used before the next overwrite, which kind of analysis comes to mind? Along edges in which direction does it propagate information?

### Exercise 6 — Does a fixed point guarantee termination?

An interval-analysis loop produces states `[0,0]`, `[0,1]`, `[0,2]`, ... over unbounded mathematical integers. Why might using join alone fail to converge in finitely many steps? Which technique can help?

### Exercise 7 — Spotting a scheduling bug

An implementer wrote the pseudocode:

```text
if type(newState) != type(oldState):
    queue.add(successor)
```

If `oldState = [0, 8]` and `newState = [0, 30]`, what goes wrong? What is a better update condition?

### Exercise 8 — Determining a guard's effect

```java
static int guarded(String value) {
    if (value == null) return 0;
    return value.length();
}
```

A nullness tool sets `value = MaybeNull` at entry. What must the state be along the path to `value.length()`? If the final result is still `MaybeNull`, which worklist model steps should be checked?

<details>
<summary>Answers and explanations</summary>

1. `{d0,d1} ∪ {d1} = {d0,d1}`, so the state does not change; **no need** to re-enqueue `B`.
2. `d0` reaches the loop header before the first iteration; `d1` reaches the loop header via the back edge after an iteration. `B2` reassigns `x`, killing all prior definitions of `x`, so its output is only `{d1}`.
3. `NonNull ⊔ Null = MaybeNull`. Without a guarding check, the call cannot be concluded safe; `reference` may be `null` on one path.
4. The interval is `[2,9]`, even though concrete values are only `2` or `9`; `5` cannot occur. An empty worklist only shows convergence within the interval domain, **not** elimination of spurious intermediate values.
5. Use **liveness analysis**, typically propagating information **backward** from successors to predecessors.
6. Each step increases the upper bound, potentially forming an infinite ascending chain so the worklist never empties. **Widening** can relax to a stable interval like `[0,+∞]`, followed by narrowing if appropriate.
7. Both states have the same type `Interval` yet differ in upper bound, so the change must be detected. Compare **content/value equivalence of abstract states**, propagating whenever `join` genuinely alters the state.
8. On the false `value == null` edge, `value = NonNull` and only that edge leads to `value.length()`. If this cannot be deduced, inspect conditional-edge transfer/refinement and how incoming paths are combined at the use node.

</details>

## 14. Takeaways When Reading or Writing a Worklist Solver

A worklist rests on four recurring ideas: **node states**, **statement/edge transfer functions**, **joining incoming paths**, and **re-enqueuing work only when results change**. Loops mean a node may need multiple evaluations; a **fixed point** is when re-analyses stop producing new information. Finite-height domains with monotone updates usually guarantee convergence; for domains with long or infinite ascending chains, **widening** may be necessary.

When applied to Java static analysis, branches, exceptions, method calls, integer overflow, `null`, and side effects must be modeled properly. Achieving a fixed point **only confirms the result is stable within the chosen model**; warning reliability also depends on CFG completeness, domain precision, and program assumptions. Understanding this helps properly explain false positives and choose verification and tool configuration strategies in IDEs, builds, and CI.
