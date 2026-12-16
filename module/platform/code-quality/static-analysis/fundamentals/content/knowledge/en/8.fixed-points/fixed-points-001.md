# Why Loops Force Analysis Results to Be Iteratively Updated

A Java method can contain a `for`, `while`, or `do/while` loop. A human reading the code knows that the loop body can run multiple times, but a static analysis tool usually does not execute the program against every possible input dataset. Instead, the tool builds a **control-flow graph (CFG)**, assigns analysis states to nodes, and propagates information along feasible edges.

With loops, an important property arises: **the state at the loop header depends on the state after the loop body, while the state after the loop body in turn depends on the state at the loop header**. That is a cyclic dependency, meaning a single pass from the beginning to the end of the source code is usually insufficient. The analyzer must update states iteratively until it reaches a **fixed point** or a stable approximate result according to the chosen algorithm.

This lesson belongs to the **Fixed Points** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The goal is to build an intuitive understanding of **why** iteration is necessary, practice computing a few Java analysis rounds by hand, distinguish the number of analysis iterations from the number of runtime loop iterations, and see the connection to abstract interpretation, bug warnings, false positives, and Java tooling in IDEs, builds, and CI.

## 1. The Problem Begins with a CFG Back Edge

Consider the following Java method:

~~~java
static void report(boolean[] flags) {
    int score = 0;                      // D0
    int i = 0;

    while (i < flags.length) {
        if (flags[i]) {
            score = 1;                  // D1
        }
        System.out.println(score);      // U_in
        i++;
    }

    System.out.println(score);          // U_out
}
~~~

`D0` and `D1` are **two definition sites (assignments)** of the variable `score`. `U_in` is the read site inside the loop, and `U_out` is the read site after the loop. Assume `flags` is non-null and array accesses complete normally; exception edges will be discussed separately later.

A simplified CFG:

~~~mermaid
flowchart TD
    E([Entry]) --> P["P: score = 0; i = 0"]
    P --> H{"H: i < flags.length?"}
    H -->|true| Q{"Q: flags[i]?"}
    Q -->|true| D1["D1: score = 1"]
    Q -->|false| SKIP["Keep score unchanged"]
    D1 --> UIN["U_in: println(score)"]
    SKIP --> UIN
    UIN --> INC["i++"]
    INC --> H
    H -->|false| UOUT["U_out: println(score)"]
    UOUT --> X([Exit])
~~~

The edge **`INC → H`** is a **back edge**. The loop header `H` receives state from **two places**:

1. From `P`, before any loop iteration has run.
2. From `INC`, after the loop body has been evaluated and may have reassigned `score`.

If data is propagated through `P → H → Q → INC` only once without feeding information from `INC` back to `H`, the tool may miss the effect of `D1` in subsequent iterations.

## 2. Using Reaching Definitions to See the Need for Updates

**Reaching definitions** is an analysis that answers the question: *which assignments may be the last definition of a variable when control reaches a use site?*

In this example, we only track definitions of `score`:

- `D0`: `score = 0` before the loop.
- `D1`: `score = 1` inside the `if` branch.
- The result set is a subset of `{D0, D1}`.

For an assignment to `score`, the analyzer **generates** the new definition (*GEN*) and **kills** old definitions of that same variable (*KILL*).

~~~text
OUT[B] = GEN[B] ∪ (IN[B] \ KILL[B])
IN[B]  = union of OUT of predecessors of B
~~~

This is the formula for a form of **may-reaching-definitions**. The union `∪` means that as long as **at least one path** brings a definition to a node, that definition is included in the result set. For other problems, especially `must` analyses, the merge operation may differ.

### First pass: knowing the pre-loop definition

After `P`, the definition set of `score` is:

~~~text
OUT[P] = {D0}
~~~

Before accounting for the back edge's effect, we temporarily have:

~~~text
IN[H] = {D0}
~~~

On the `flags[i] == true` branch, statement `D1` overwrites the existing definition:

~~~text
OUT[D1] = {D1}
~~~

On the `flags[i] == false` branch, there is no assignment to `score`:

~~~text
OUT[SKIP] = {D0}
~~~

When merging the two branches before `U_in`, we take the union:

~~~text
IN[U_in] = {D1} ∪ {D0} = {D0, D1}
~~~

After `println(score)` and `i++`, there is no new assignment to `score`. Therefore, the state coming back from `INC` is `{D0, D1}`.

**Observation:** `H` initially knew only `{D0}`, but the back edge brought `{D0, D1}`. The incoming state of `H` **must be recomputed**.

### Next pass: feeding definitions from the loop body back to the header

This time the loop header merges both the edge from `P` and the edge from `INC`:

~~~text
IN[H] = OUT[P] ∪ OUT[INC]
      = {D0} ∪ {D0, D1}
      = {D0, D1}
~~~

When propagating this state forward through `Q`:

- The true branch executes `D1`, so it still yields `{D1}`.
- The false branch keeps `{D0, D1}` unchanged.
- The merge node yields `{D0, D1}`.
- The back edge still produces `{D0, D1}`.

No new information is added. We have reached a **fixed point** in this reaching definitions domain.

| Analysis stage | Fact at loop header `H` | Fact returning from end of body | Need to update `H`? |
| --- | --- | --- | --- |
| Initialized from `P` | `{D0}` | Not yet computed | Yes |
| Propagated through body first time | `{D0}` | `{D0, D1}` | Yes: add `D1` |
| Re-propagated after update | `{D0, D1}` | `{D0, D1}` | No: already stable |

The table describes **the tool's equation-solving passes**, not a claim that the Java program actually executes the loop twice.

### Facts at the two use sites

Upon reaching the fixed point, the definition set at both `U_in` and `U_out` can be `{D0, D1}`.

| Concrete input | What happens at Java runtime | Definition that may provide value at `U_out` |
| --- | --- | --- |
| `[]` | Loop body does not run | `D0` |
| `[false, false]` | `D1` is never assigned | `D0` |
| `[true]` | `D1` executes | `D1` |
| `[false, true]` | `D1` executes on a later iteration | `D1` |

Static analysis combines these possibilities into `{D0, D1}` without having to execute every possible `flags` array.

A subtle point: `D1` may execute multiple times during **a single program run**, but in reaching definitions keyed by **assignment site**, it remains the same single definition `D1`. The result set does not record iteration counts or which iteration was the last.

## 3. Why Is One Pass Usually Enough for an Acyclic CFG?

In an **acyclic CFG**, we can process nodes in **topological order**: each node is processed after information from all of its predecessors is ready. For a forward analysis with suitable transfer functions, a single pass in that order suffices to propagate information to downstream nodes.

~~~mermaid
flowchart LR
    A["Entry"] --> B{"if?"}
    B --> C["True branch"]
    B --> D["False branch"]
    C --> E["Merge"]
    D --> E
    E --> F["Exit"]
~~~

With a `while` loop, there is no topological ordering covering all nodes in the cycle such that **every predecessor is always processed before the node**. At `H`, predecessor `INC` is only computed after passing through `H`; therefore, it is **impossible to simultaneously** place `H` before `INC` and `INC` before `H` in topological order.

This property leads to a cyclic system of equations:

~~~text
IN[H] = OUT[P] ∪ OUT[INC]
OUT[INC] = F_body(IN[H])
~~~

Substituting one into the other:

~~~text
IN[H] = OUT[P] ∪ F_body(IN[H])
~~~

Here `F_body` is the combined effect of the loop body, including branches and assignments. To find a value of `IN[H]` that satisfies the equation, the analyzer needs to **solve for a fixed point** rather than reading each statement just once.

Not every implementation iterates in the exact manner described above; some algorithms can solve special structures directly or use summaries. What they share is that they must account for **every effect that can flow back to the loop header**, according to the analysis objective.

## 4. Fixed Point: What Does "No Longer Changes" Mean?

Let `S` be the set of analysis states across nodes and `F` be the global transformation that recomputes states from the CFG. A **fixed point** `S*` satisfies:

~~~text
F(S*) = S*
~~~

This means that running another update step with the same transfer functions and merge operator leaves the facts **unchanged**.

In the example above, once `IN[H]` is `{D0, D1}`, traversing the loop body again cannot generate any definition other than `D0` and `D1`. The result is stable.

### A fixed point is not the state of a single runtime pass

Three concepts must be kept distinct:

1. **Actual runtime iterations:** a `flags` array may hold millions of elements, causing the program to execute the loop body millions of times.
2. **Analysis update iterations:** the tool reprocesses a node when its input facts change. The reaching definitions example needs only a few updates.
3. **Fixed point:** a stable result in the **chosen abstract domain**, covering the analyzed possibilities under the algorithm's assumptions.

You cannot infer the number of Java loop iterations from the number of worklist steps. Nor can you conclude that "finding a fixed point" means every concrete value, every alias, or every exception path has been distinguished accurately.

### Why do we usually want the least fixed point?

In a may-analysis framework computing sets of definitions that can reach a point, a minimal solution under set inclusion helps avoid introducing definitions unsupported by the program.

If fact sets are ordered by `⊆`, initialized with the empty set at points without information yet, and propagated from boundary conditions, monotonic iteration usually moves toward the **least fixed point** of the modeled equation system.

For example, if a definition `D2` is never created in the CFG, we do not want to arbitrarily add `D2` to the reaching definitions set just because it does not contradict the equations. The least fixed point retains just enough information from the modeled paths and generators.

**Note:** how `bottom/top` are initialized and what "least" means depend on the order defined for the fact domain. A `must` analysis may use set intersection and a different ordering direction. Do not mechanically apply "initialize everywhere with the empty set, merge with union" to every problem.

## 5. The Worklist Algorithm: Re-evaluating Only Affected Nodes

A tool does not need to unconditionally re-scan the entire CFG after every change. The **worklist algorithm** maintains a list of nodes to process; when a node's `OUT` changes, its affected successors are placed onto the list.

Illustrative pseudocode for a forward analysis:

~~~text
Initialize IN/OUT according to data domain and boundary conditions
Place nodes to inspect into worklist (starting from Entry)

while worklist is not empty:
    B = take a node or basic block from worklist

    if B is Entry:
        newIN = Entry_boundary_condition
    else:
        newIN = MERGE(OUT[P] for predecessors P of B)

    newOUT = TRANSFER(B, newIN)

    if newIN or newOUT differs from saved state:
        update state of B
        add potentially affected successors to worklist

Return stabilized IN/OUT
~~~

This is a **conceptual framework**, which must be adapted for backward analyses, reachability, domain invariants, exception nodes, and specific initialization rules. A tool may enqueue successors only when `OUT` changes, or use another update strategy with the same effect.

A typical execution flow:

~~~mermaid
flowchart TD
    A["Pop node B from worklist"] --> B["Compute IN[B] from predecessors"]
    B --> C["Compute OUT[B] via transfer"]
    C --> D{"Facts changed?"}
    D -->|Yes| E["Save facts; re-enqueue successors"]
    D -->|No| F["No need to propagate updates"]
    E --> G{"Worklist still has nodes?"}
    F --> G
    G -->|Yes| A
    G -->|No| H([Stop: stable state])
~~~

### Does processing order matter?

The order in which nodes are popped from the worklist affects **update count and performance**, although in a monotone, well-converging framework solving the same equation system, the intended fixed-point result does not depend on any valid order.

Some common strategies:

- Prioritize **reverse postorder** for many forward analyses.
- Process **strongly connected components (SCCs)** or loop regions to focus computation inside cycles.
- Re-enqueue a node only when facts change to avoid redundant work.

Ordering optimizations do not replace merging and iterating to stability. For CFGs with many nested loops, choosing a good processing order can significantly reduce the number of propagations.

## 6. Second Example: Value Intervals Growing Across Rounds

Reaching definitions has a **finite set of assignment sites**, so it usually converges quickly. Numerical value analysis clarifies why a single pass still lacks information.

~~~java
static int countToThree() {
    int i = 0;
    while (i < 3) {
        i++;
    }
    return i;
}
~~~

We use **interval analysis** to track the value interval of `i` at loop header `H`. The illustration considers normal control flow; because `i` only runs from `0` to `3`, Java integer overflow does not occur.

| Update round at `H` | Known value interval of `i` at header | New information from back edge |
| --- | --- | --- |
| From Entry | `[0,0]` | None yet |
| After first analysis round | `[0,1]` | `i = 1` |
| After second analysis round | `[0,2]` | `i = 2` |
| After third analysis round | `[0,3]` | `i = 3` |
| Further check | `[0,3]` | Does not change interval |

Step-by-step explanation:

1. Initially `i = 0`, so at `H` we have `[0,0]`.
2. On the **true** `i < 3` edge, the first body pass increments `i` to `1`; merging with entry `0` yields `[0,1]`.
3. Re-evaluating `H`, the true branch allows `i` up to `2`; the interval widens to `[0,2]`.
4. Continuing allows `i` up to `3`; the interval becomes `[0,3]`.
5. In state `[0,3]`, the true condition edge refines `i` to `[0,2]`; after `i++` it becomes `[1,3]`; merging with `[0,0]` still gives `[0,3]`, meaning it has stabilized.

On the **false condition edge** (loop exit), `i >= 3`. Intersecting with `[0,3]` yields `i = 3`. Therefore, an interval analyzer that is sufficiently precise for this example can deduce that `return i` returns `3`.

In a graph without back edges, keeping `[0,0]` from the first step would miss states `1`, `2`, and `3` that arise after loop iterations.

### When the loop takes more values

If the condition is `i < limit` with unknown `limit`, the interval domain may have to represent many values, including possibilities involving Java integer overflow if there are no safety constraints. More precise analysis comes with higher cost; therefore, tools typically select domains and convergence strategies suited to project scale.

## 7. Conditions for Iteration to Converge and the Role of Widening

A fixed-point analysis typically consists of:

- **Abstract domain**: sets of facts, value intervals, nullness states, taint source sets, etc.
- **Ordering relation**: which state represents fewer or more possibilities.
- **Transfer and merge functions**: how statements and CFG edges transform/combine states.
- **Boundary conditions**: input information at method entry or exit nodes.
- **Convergence criterion**: when recomputation no longer changes state, or after an allowed approximation step.

### Finite domain case

For reaching definitions on a finite method, every fact set is a subset of a finite number of definition sites. If updates are monotonic (e.g., expanding a may-set via union), the number of times a new fact can be added is finite. Under standard assumptions about monotonic transfer functions, the iterative algorithm reaches a fixed point.

### Long or infinite ascending chains case

The mathematical integer interval domain can contain the chain:

~~~text
[0,0] -> [0,1] -> [0,2] -> [0,3] -> ...
~~~

For loops with large bounds or no inferable bound, incrementing one unit at a time can be impractical. With an unbounded mathematical number domain, ascending chains do not even have a fixed finite length.

**Widening** is a deliberate expansion operator used to force convergence, for example abstracting a continuously growing upper bound to `+∞`:

~~~text
[0,0] -> [0,1] -> [0,+∞]
~~~

This is an **intuitive illustration** of widening, not a mandatory output of one specific algorithm. For Java `int`, practical computation must also account for finite integer semantics and overflow; an interval with mathematical `+∞` can serve as a conservative approximation, provided the domain and transfer operators are designed properly for `int`.

After widening, a tool may apply **narrowing** to reduce coarseness where appropriate. The core point is: widening usually helps the analysis terminate faster, but it can lose precision and produce extra warnings that require review.

### "Convergence" does not mean "zero false positives"

A converged analysis may still report `MAYBE_NULL` at a point where the value is actually always non-null, because the domain merged away relationships between variables. Convergence only states that **the model's equations have stabilized**; precision also depends on the domain, CFG, branch conditions, aliasing, library models, and other assumptions.

## 8. Backward Analyses Also Encounter Cycles

The previous examples are **forward analyses**: state flows along edges from Entry to downstream nodes. For **backward analyses** such as *liveness* (whether a variable will still be used later), dependencies point in the reverse direction:

~~~text
OUT[B] = MERGE(IN[S] for successors S of B)
IN[B]  = TRANSFER_BACKWARD(B, OUT[B])
~~~

Consider:

~~~java
static void printAccumulated(int n) {
    int sum = 0;
    int k = 0;
    while (k < n) {
        sum += k;
        k++;
    }
    System.out.println(sum);
}
~~~

At `println(sum)`, the value of `sum` needs to be read. The fact "`sum` may still be used" propagates **backward** to the loop condition and loop body. Because of the back edge in the CFG, liveness at a point inside the loop can depend on uses in **later loop iterations**, not just on lines appearing later in textual source order.

The tool solves the backward equation system using an appropriate worklist strategy. Fundamentally, iterating until a stable state is reached remains necessary whenever facts are cyclically dependent.

## 9. Real-World Loops Have More Control-Flow Paths

When building a CFG for Java, constructs that alter the set of paths must be considered:

| Construct | Impact on CFG and states needing updates |
| --- | --- |
| `while` / `for` / `do-while` | Back edge; condition check sits at different positions |
| `break` | Exit edge out of the targeted loop, not returning to its header |
| `continue` | Jumps to the condition check/update step of the targeted loop |
| Nested loops | Multiple cycles can depend on each other, requiring facts to update across loop headers |
| `return` inside loop | Terminates the method on that path; contributes no facts to the next iteration along that path |
| `throw` and calls that may throw | May have edges to handlers or exceptional exit |
| `try/finally` / `try-with-resources` | Exit paths may pass through cleanup or resource closing; may raise new exceptions |

Example:

~~~java
static int firstPositive(int[] values) {
    for (int value : values) {
        if (value < 0) {
            continue;
        }
        if (value > 0) {
            return value;
        }
    }
    return 0;
}
~~~

`continue` sends control to the next iteration; `return value` exits the method, so it **does not** feed this path's state back to the loop header. If a tool wires edges incorrectly, the fact sets at the loop header or exit node can be wrong.

For resource analysis, exception-throwing paths inside a loop body are especially important. For instance, if a resource is opened on each iteration but fails to close on one branch, the result must cover both normal and exceptional exit paths. A CFG missing the corresponding edges may cause the analyzer to overlook the risk.

## 10. Fixed Points Help Detect Bugs, but Need the Right Domain

### 10.1. A variable can become null after multiple iterations

~~~java
static String select(String[] names) {
    String chosen = "guest";
    for (String name : names) {
        if (name != null) {
            chosen = name;
        }
    }
    return chosen.trim();
}
~~~

At the loop header, `chosen` is `NON_NULL`. On the assignment branch, `name != null`, so `chosen` remains `NON_NULL`; the other branch leaves it unchanged. After propagating across the back edge and merging, the fact remains `NON_NULL`. The analysis reaches a fixed point and shows that `trim()` does not dereference `null` along normally completing paths, assuming `names` is suitable for iteration.

If the condition is changed to `if (name == null) { chosen = name; }`, one loop iteration can produce `chosen = NULL`. This information must propagate across the back edge and reach the `return` statement when the loop finishes. An analyzer that fails to update states may miss the buggy path.

### 10.2. Security rules tracking data across loops

~~~java
String latest = "safe";
for (String item : requestValues) {
    if (item != null) {
        latest = item;
    }
}
sink(latest);
~~~

If `requestValues` is identified as an **untrusted** data source, taint analysis may have to merge:

- Path with no valid elements: `latest` stays from literal `"safe"`.
- Path with valid elements: `latest` may hold data from the external source.
- After the loop: the may-tainted state may flow into `sink`.

To conclude there is a security risk, the tool must also know whether `sink` is actually a sensitive operation, how the data is used, and whether an appropriate guard/sanitizer is present. **Fixed points ensure loop iterations are covered**, while the **source–propagation–sink model** determines the warning content.

### 10.3. False positives caused by merged states

~~~java
static int safeLength(String input) {
    boolean present = input != null;
    if (present) {
        return input.length();
    }
    return 0;
}
~~~

A domain that tracks `present = MAYBE_TRUE_OR_FALSE` and `input = MAYBE_NULL` independently may fail to preserve the relation `present ⇔ (input != null)`. Even after reaching a fixed point, the tool can still warn that `input.length()` is an NPE. This is an example of a **false positive due to missing data correlation**, not due to too few analysis iterations.

Conversely, if a tool omits an exception edge or lacks a library model, it may **miss** a bug. A conservative and *sound* analysis under stated assumptions/properties/scope may over-report while still covering the cases to detect within that scope; one cannot infer from the phrase "fixed point" that the tool guarantees finding every Java bug.

## 11. Recognizing When an Analysis Has Not Reached a Fixed Point

In an analysis implementation or when learning to check IN/OUT tables, the following checklist can be used:

1. **Do facts at the loop header receive values from the back edge?** If not, only the 0- or 1-iteration case may have been analyzed.
2. **After the loop body produces new facts, are affected predecessors/successors re-evaluated?** Information from assignments in the body must flow back to the right loop header.
3. **Do all nodes satisfy the IN/OUT equations?** Would another traversal produce extra definitions, widen intervals, or change other states?
4. **Do initialization and the merge operator match the may/must kind?** A lattice design mistake can produce a stable yet wrong result.
5. **Does the domain guarantee convergence?** If long or infinite ascending chains exist, appropriate bounds or widening are needed.
6. **Are abnormal edges handled?** `break`, `continue`, `return`, `throw`, and exceptions must route to the right targets.

Tools typically do not display every worklist iteration to developers; IDEs and CI mainly show final findings. Understanding fixed-point principles helps you ask the right questions when a warning involves a loop or when investigating discrepancies between tools.

## 12. Self-Check Exercises with Answers

### Exercise 1: definitions before and inside a loop

~~~java
int x = 0;       // D0
while (flag()) {
    x = 1;       // D1
}
print(x);        // U
~~~

**Question:** For may-reaching-definitions, what is the definition set at `U`?

**Answer:** `{D0, D1}`. The loop may not run so `D0` reaches `U`; if it runs at least once and exits, `D1` can also reach `U`. You cannot kill `D0` solely because there is an assignment inside the loop body.

### Exercise 2: why must the loop header be recomputed?

~~~java
int x = 0;           // D0
while (ready()) {
    if (change()) {
        x = 2;       // D1
    }
    use(x);
}
~~~

**Question:** The loop header initially receives `{D0}`. If the loop body returns `{D0,D1}`, what must be done?

**Answer:** Merge `{D0}` and `{D0,D1}` at the loop header, yielding `{D0,D1}`, then recompute dependent nodes. Stop when facts stop updating. Otherwise, subsequent iterations would be analyzed as if `D1` could never run.

### Exercise 3: stabilized value interval

~~~java
int i = 0;
while (i < 2) {
    i++;
}
return i;
~~~

**Question:** What interval does the loop header reach at its fixed point under interval analysis with condition refinement?

**Answer:** `[0,2]`. On the true edge `i < 2`, the interval refines to `[0,1]`; after incrementing, it becomes `[1,2]`; merging with `[0,0]` from Entry still gives `[0,2]`. On the exit branch, `i = 2`.

### Exercise 4: distinguishing two kinds of loops

**Question:** The worklist processes a node three times. Can we conclude that the `while` loop in Java runs three times?

**Answer:** No. The number of analysis iterations depends on processing order, the fact domain, and update propagation; Java runtime iterations depend on input data and execution conditions. A loop running millions of times can still be modeled in just a few worklist iterations.

### Exercise 5: what does widening help with?

**Question:** An interval analysis repeatedly receives `[0,0]`, `[0,1]`, `[0,2]`, ... at the loop header. Why is widening needed?

**Answer:** An ascending chain may be too long or lack a finite bound in the mathematical number domain. Widening creates a sufficiently broad conservative approximation to force convergence, at the possible cost of losing precision.

### Exercise 6: which statement is false?

**Statement:** "If an analysis has reached a fixed point, the resulting warnings definitely contain no false positives."

**Answer:** False. A fixed point proves the state is stable **under the model**, not that the model preserved all data correlations and all execution paths. An overly coarse domain can still over-report.

## 13. Key Takeaways

**Loops create back edges in the CFG**, making the loop header state depend on states generated by the loop body itself. Therefore, data-flow analysis must **propagate, merge, and recompute** facts until the equations stabilize; that is the meaning of a **fixed point**. A worklist avoids re-evaluating unaffected nodes; finite domains usually converge via monotonicity, while domains with long ascending chains may require widening.

When reading a Java warning related to a loop, check **which assignments can reach the use site, which states flow across the back edge, whether branches/exceptions were accounted for, and whether the model is precise enough**. Those questions help distinguish real bugs from approximation warnings and limitations of static analysis tools in IDEs, builds, and CI.
