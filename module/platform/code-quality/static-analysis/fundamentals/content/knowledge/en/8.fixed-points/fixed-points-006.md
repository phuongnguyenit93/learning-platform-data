# Updating Affected Nodes Instead of Recomputing Every Node

## 1. The Problem: Does a Small Change Require Rescanning the Whole Graph?

In Java static analysis, a tool typically builds a **control-flow graph** (*CFG*), then propagates abstract states along its edges. For instance, the tool needs to know at each line of code whether variable `name` is definitely non-`null` or still potentially `null`. When loops appear, information can return to a node multiple times, so results cannot be computed in a single top-to-bottom pass.

The familiar solution is the **worklist algorithm**: maintain a list of nodes that need computing or recomputing. When a node's result changes, add nodes **that depend on that result** to the worklist. When the result does not change, there is no need to continue propagating information from that node. This is the idea of **"updating affected nodes instead of recomputing every node."**

Example:

```java
static int price(boolean discount) {
    int amount;
    if (discount) {
        amount = 80;
    } else {
        amount = 100;
    }
    return amount + 5;
}
```

The two branches produce two pieces of information about `amount`. The merge point after `if/else` must combine them. If information on the `discount == true` branch changes, the merge point and subsequent nodes using `amount` must be re-evaluated. The `else` branch need not rerun if its data and structure are unchanged.

This lesson belongs to the **Fixed Points** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. It focuses on computing analysis results for Java source code/bytecode using CFGs, data flow, and abstract interpretation; understanding warnings and false positives; and applying sound information-propagation mechanisms in IDEs, builds, and CI. The most important takeaway is distinguishing two situations:

1. **During a single analysis run on a fixed CFG:** enqueue only nodes needing updates into the worklist until reaching a fixed point.
2. **After source code or configuration changes between two analysis runs:** determine which old results remain valid, *invalidate* dependent parts, and recompute the exact affected scope. This is harder because stale information may need to be **removed**, not merely added to.

After this lesson, you can draw a CFG, write data-flow equations, simulate a worklist, show how it stops once states stabilize, handle loops, and explain when reusing prior results is safe.

## 2. Three Core Components: Graph, State, and Transfer Function

A *forward data-flow analysis* problem can be described by:

| Component | Role | Example |
| --- | --- | --- |
| Node `n` | A basic block or program point | Block `amount = 80` |
| Edge `p → n` | Possible control-flow transfer from `p` to `n` | True edge of `if` |
| `IN[n]` | Abstract information before node `n` | `amount ∈ [80,100]` |
| `OUT[n]` | Abstract information after node `n` | `amount ∈ [85,105]` after addition, depending on location |
| `F_n` | Transfer function describing the node's effect | `amount = 80` sets `amount`'s interval to `[80,80]` |
| `join` (denoted `⊔`) | Combines information from paths that can reach the same node | `[80,80] ⊔ [100,100] = [80,100]` |

An **abstract state** can come from the nullness domain (`NULL`, `NON_NULL`, `MAYBE_NULL`), integer interval domain, constant domain, taint, unclosed resource sets, or a product of multiple domains. A practical analyzer may track hundreds of variables and objects, yet the equations remain similar.

### Forward analysis equations

For a single-entry CFG, we can write:

```text
IN[entry] = initialState
IN[n]     = join(OUT[p] for all p in Pred(n)), n != entry
OUT[n]    = F_n(IN[n])
```

`Pred(n)` is the set of nodes immediately preceding `n`; `Succ(n)` is the set immediately following `n`. When true/false branches must be distinguished, replace `OUT[p]` with the state passing across **edge** `p → n`:

```text
IN[n] = join(EdgeTransfer(p,n,OUT[p]) for all p in Pred(n))
```

For example, after `if (value != null)`, the true edge can narrow `value` from `MAYBE_NULL` to `NON_NULL`, while the false edge narrows it to `NULL`. Splitting true/false edges itself carries information that should not be lost.

A **fixed point** is reached when recomputing the equations changes no further states (under the domain's comparison rules):

```text
new_IN[n]  = old_IN[n]
new_OUT[n] = old_OUT[n]
for all considered nodes
```

This is a stable state of *the analysis*, not a claim that Java variable values never change at runtime.

## 3. Two-Branch CFG Example: Which Nodes Actually Depend on Which?

Consider an easy-to-hand-trace version of the opening example:

```java
static int price(boolean discount) {
    int amount;
    if (discount) {
        amount = 80;
    } else {
        amount = 100;
    }
    int total = amount + 5;
    return total;
}
```

Simplified CFG:

```text
       B0: entry
           |
           v
   B1: if (discount)
       /           \
    true           false
      v              v
 B2: amount=80   B3: amount=100
      \              /
       \            /
           v      v
     B4: total=amount+5
              |
              v
       B5: return total
              |
              v
           B6: exit
```

In an **illustrative** integer interval domain (ignoring overflow for now since values here are small):

| Node | Info after node | Why? |
| --- | --- | --- |
| `B2` | `amount = [80,80]` | Constant assignment |
| `B3` | `amount = [100,100]` | Constant assignment |
| `IN[B4]` | `amount = [80,100]` | Joins info from `B2` and `B3` |
| `OUT[B4]` | `total = [85,105]` | Adds 5 to `amount`'s interval |
| `B5` | `total = [85,105]` | Propagates value to return statement |

The actual value of `total` in a concrete run can only be 85 or 105. The conservative interval domain includes values 86 through 104 because it **cannot represent gaps** between discrete values.

Suppose `amount = 80` in `B2` alone is changed to `amount = 90`:

```text
Before: B2 [80,80]  -> B4 [80,100] -> total [85,105]
After:  B2 [90,90]  -> B4 [90,100] -> total [95,105]
```

`B3` still yields `[100,100]`; the transfer function at `B3` has not changed. In this simple model, only `B2`, `B4`, `B5`, and the exit node (if reporting depends on the result) need re-evaluation. There is no reason to re-analyze all other blocks just to confirm their states still match old values—**provided** assumptions, edge sets, and dependencies have been verified unchanged.

This is the central idea of **change-driven scheduling**.

## 4. Worklist: A Queue of Nodes Needing Processing

A worklist is a **set of unresolved tasks**, typically implemented with a queue, deque, priority queue, or deduplicated set-queue structure. We do not need to scan every node on every whole-graph iteration.

A pedagogical algorithm for forward analysis on a fixed graph:

```text
for each reachable node n:
    IN[n]  = BOTTOM
    OUT[n] = BOTTOM

worklist = [entry]

while worklist is not empty:
    n = pop a node from worklist

    if n is entry:
        nextIn = initialState
    else:
        nextIn = JOIN(EdgeTransfer(p,n,OUT[p])
                      for all p in Pred(n))

    nextOut = F_n(nextIn)

    IN[n] = nextIn

    if nextOut differs from OUT[n]:
        OUT[n] = nextOut
        for each s in Succ(n):
            add s to worklist if not already present
```

**Reading step by step:**

1. Initialize abstract states at nodes from the bottom element (`BOTTOM`) per the bottom-up **may-analysis** model used here. This is not a universal initialization formula for every must-analysis.
2. Pick a waiting node. Recompute `IN[n]` from **all current predecessors**, then compute `OUT[n]` via the transfer function.
3. If `OUT[n]` did not change, successors do not need to rerun **on account of this node**: they receive no new information from `n`.
4. If `OUT[n]` changed, enqueue successors. A successor already waiting only needs one entry in the worklist.
5. Repeat until the worklist is empty. If all dependencies and transfer functions are modeled properly, no equations remain needing updates.

With conditional branches, `EdgeTransfer` can produce two different results on two edges leaving the same node. Comparing only `OUT[n]` assumes `EdgeTransfer` is a **deterministic function of `OUT[n]` and unchanging configuration**; when CFG, edge conditions, or rules change, dependent nodes/edges must be marked dirty and recomputed.

### "Enqueued" does not mean "state already changed"

A node is enqueued because its result **might** change. When executed, `join` may yield the exact same old state: in that case, propagation stops there. For instance, if both branches already produced `MAYBE_NULL`, changing one branch from `NULL` to `MAYBE_NULL` can leave the join result at `MAYBE_NULL`. The tool can stop propagating right at the merge point.

Conversely, **not enqueuing** a node requires justification: every input it depends on is unchanged or dependencies were properly updated. Never skip a node merely because it sits far away from an edited line of code.

## 5. Tracing Worklist with a Hand Walkthrough

Suppose each block in `price` is a node, the worklist uses FIFO, and duplicates are avoided. Start with `[B0]`:

| Step | Popped from worklist | Key new state | Nodes added to queue |
| --- | --- | --- | --- |
| 1 | `B0` | Creates initial state | `B1` |
| 2 | `B1` | Propagates conditions across two edges | `B2, B3` |
| 3 | `B2` | `amount = [80,80]` | `B4` |
| 4 | `B3` | `amount = [100,100]` | `B4` already waiting, not duplicated |
| 5 | `B4` | Joins to `[80,100]`, `total = [85,105]` | `B5` |
| 6 | `B5` | Propagates return info | `B6` |
| 7 | `B6` | Exit state updated | No successors |

This trace depends on **queue order** and basic-block partitioning. With a LIFO stack, `B4` might be processed before `B3`; at first `IN[B4]` receives data only from `B2`, and then `B3`'s update forces `B4` to rerun. Both schedules are valid if change notification and stopping conditions are sound.

**What to compare is the final fixed point**, not how many times each node ran under a particular schedule. Effective schedules aim to reduce redundant re-evaluations caused by inputs arriving from multiple predecessors at different times.

### Why not recompute all nodes every round?

A simple approach is:

```text
repeat:
    changed = false
    for n in all nodes:
        recompute IN[n], OUT[n]
        if changed: changed = true
until not changed
```

This is conceptually valid under suitable conditions, yet many **unrelated** nodes get recomputed on every round. A worklist visits only pending nodes and propagates results when changes occur. In graphs with many loosely coupled branches, this often saves substantial computation.

Still, a worklist is **not guaranteed to be faster in every case**: a dense graph with tightly coupled cycles can repeatedly trigger many nodes. Queue overhead, processing order, and abstract domain size also matter.

## 6. Loops: Why Must a Node Return to the Worklist?

Consider Java:

```java
static int countThree() {
    int i = 0;
    while (i < 3) {
        i++;
    }
    return i;
}
```

Simplified CFG:

```text
   L0: i = 0
       |
       v
   L1: i < 3 ? <-----------+
      /     \             |
   true    false          |
     |        |           |
     v        v           |
   L2: i++   L3: return i |
     |                    |
     +--------------------+
```

Header `L1` receives information from `L0` and from back edge `L2 → L1`. On the first pass, it may know only `i = 0`. After evaluating the loop body, `i` can also be 1; next 2 and 3. Hence **`L1` must be re-enqueued into the worklist** whenever values arriving from the back edge change.

With the interval domain and `true`/`false` edge filtering, a valid illustrative sequence is:

| Header update | Interval of `i` at `L1` | Value entering body on true edge | Data returning from `L2` |
| --- | --- | --- | --- |
| Initial | `[0,0]` | `[0,0]` | `[1,1]` |
| Next | `[0,1]` | `[0,1]` | `[1,2]` |
| Next | `[0,2]` | `[0,2]` | `[1,3]` |
| Stable | `[0,3]` | `[0,2]` | `[1,3]` |

At exit point `L3`, the false edge of `i < 3` leaves `i = [3,3]`. The actual result is 3.

Update order may differ from the table depending on the worklist schedule; the invariant to verify is that the final state covers all paths and does not change upon reapplying transfer functions.

### Does every loop require running forever?

No. If the abstract domain has **finite height** and suitable transfer functions, the ascending chain of updates under the lattice order stops in finitely many steps. However, intervals over mathematical integers with unbounded limits can produce the chain:

```text
[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ [0,3] ⊑ ...
```

To avoid non-convergence or excessive rounds, tools can apply **widening**:

```text
[0,1] ▽ [0,2] = [0,+∞]   (example interval widening rule)
```

Widening can lose precision yet reaches a conservative stable state. Afterward, *narrowing* or loop conditions can improve the approximation. An algorithm with widening typically finds a **safe stable approximation (post-fixpoint)**; it does not necessarily find the **least fixed point** of the original equation system.

## 7. Correctness: When Is a Worklist Allowed to Stop?

The stopping criterion is not "visited every node once." It is **no further changes need propagating to dependent nodes**.

Suppose a may-analysis orders `a ⊑ b` as "a is at least as precise as b," with `⊥` representing no execution paths. Key assumptions:

1. **Monotone transfer functions:** if `a ⊑ b`, then `F_n(a) ⊑ F_n(b)`. Lost precision in inputs must not turn into overly strong claims in outputs.
2. **Valid join:** when multiple paths reach the same point, the result must cover states from all those paths.
3. **Fair scheduling:** triggered nodes must get a chance to run; no work item is starved forever.
4. **Convergence:** finite-height domain or widening/stopping strategies guaranteeing a stable approximation.
5. **Complete graph and modeled dependencies:** all relevant edges and side effects are represented; if an exception edge or data flow through an alias is missing, a correct queue still cannot rescue a flawed model.

For monotone analyses properly initialized from `⊥`, valid join, and fair processing, the worklist reaches the **least fixed point under the precision order** on a suitable finite domain. For some **must-analyses**, equations use intersection under a concrete representation and initial values/order direction may invert; do not mechanically copy `BOTTOM` initialization from this example to every problem.

**Soundness** (missing no behaviors within model scope) is a **different** requirement from algorithm convergence: a program can converge cleanly yet still be wrong if `F_n` omits call side effects, heap aliasing, Java integer overflow, or exception handling.

### Spotting worklist implementation bugs

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Queue empty yet successor state is stale | Forgot to enqueue after predecessor `OUT` changed | Check invariant across every edge |
| Loop analysis gets stuck | Domain has long/infinite ascending chains, missing widening | Trace header state across iterations |
| Bug occurs only when changing traversal order | Wrong transfer/join, queue drops nodes, non-monotone assumption | Run different orders and verify against equations |
| Resource usage spikes unusually | Duplicate enqueues, recomputing unchanged states, overly large domain | Count pops vs. times `OUT` actually changed |
| Unconservative results | Missing a successor, alias, exception edge, or call target | Compare graph against feasible execution paths |

An effective debugging step is printing **popped node, old/new IN, old/new OUT, and added successors** on a small CFG. Debug logging should be removed from normal pipelines or gated cleanly.

## 8. Optimizing Processing Order While Preserving Results

Worklists have several variants:

| Strategy | How it works | Pros / cons |
| --- | --- | --- |
| FIFO queue | Processes in arrival order | Easy to understand and verify; may evaluate joins early |
| LIFO stack | Prioritizes recently added work | Simple; recomputation count depends on graph shape |
| Reverse postorder (RPO) | Prioritizes nodes close to forward CFG direction | Often helpful for forward analysis, especially outside loops |
| Priority by loop depth / SCC | Focuses on strongly connected components | Helpful when multiple loops depend on each other |
| Deduplicated worklist | Each node has at most one pending entry at a time | Reduces redundant pops |

A **strongly connected component (SCC)** is a node set where every node can reach every other node in the set; loops form non-trivial SCCs. Analyzing each SCC and propagating results downstream often separates cyclic regions from linear regions that have already stabilized.

**Reverse postorder is not magic.** With loops, nodes may still need revisiting. Choosing a strategy should rely on empirical profiling: transfer call counts, state-change counts, and total time, rather than picking by algorithm name alone.

If a tool uses **backward analysis**, priority ordering must flip accordingly to match the dependency direction.

## 9. Backward Analysis: Updating Predecessors Instead of Successors

Not all data-flow analyses flow from entry to exit. For example, **liveness** asks which variables may still be used before being overwritten, so it is typically solved from uses back toward definitions.

With variable sets:

```text
OUT[n] = union(IN[s] for all s in Succ(n))
IN[n]  = USE[n] union (OUT[n] minus DEF[n])
```

Example:

```java
int count = 1;
int total = count + 5;
System.out.println(total);
```

At `System.out.println(total)`, `total` is **used**, so liveness propagates demand for `total` backward to `total = count + 5`. That assignment in turn needs `count`, so demand flows further back to `count = 1`.

Thus, when a node's `IN[n]` changes in backward analysis, **predecessors** depending on it must be pushed onto the worklist. The rule "always enqueue successors" holds only for the forward direction in the earlier examples.

| Analysis direction | State propagates along | When source result changes, trigger |
| --- | --- | --- |
| Forward, e.g., nullness/constant propagation | `OUT[p] → IN[n]` on edge `p → n` | **Successors** |
| Backward, e.g., liveness | `IN[s] → OUT[n]` along reverse edges | **Predecessors** |

Whenever saying "affected node," always ask **who reads whose result**, rather than looking at CFG edges in one fixed direction.

## 10. Single Worklist Solve and Incremental Analysis After Edits Are Two Different Problems

The algorithm in Section 4 solves a **fixed equation system**, starting with no node results. If source code changes, equations, graphs, dependencies, and even entire types/symbols can change. Reusing old states unchecked can produce wrong results.

Consider a branch edit:

```text
Old version:
  B2: amount = 80   -> [80,80]
  B3: amount = 100  -> [100,100]
  B4: join          -> [80,100]

New version:
  B2: amount = 90   -> [90,90]
  B3: amount = 100  -> [100,100]
  B4: join          -> [90,100]
```

If we merely compute `old_IN[B4] ⊔ new_OUT[B2]`:

```text
[80,100] ⊔ [90,90] = [80,100]   // Retains obsolete possibility 80
```

This is **conservative yet imprecise**; we failed to discard data from the old version. A more accurate way is **recomputing `IN[B4]` from currently valid predecessor inputs**:

```text
new_IN[B4] = new_OUT[B2] ⊔ new_OUT[B3]
           = [90,90] ⊔ [100,100]
           = [90,100]
```

Moreover, if a branch is deleted, a check becomes stricter, or a call path disappears, old results can contain **possibilities that no longer exist**. If a warning is no longer valid yet the tool retains stale data it cannot clear, users encounter **false positives from stale caches**.

### Controlled incremental recomputation workflow

A general design can follow:

1. **Identify changes:** which methods, blocks, CFG edges, symbols, types, calls, dependencies, or rule configurations changed.
2. **Remap unchanged parts:** retain old nodes and results only when their identity/semantics are verified to still match.
3. **Mark dirty:** nodes whose transfer functions or inputs changed, plus direct dependents, including callers if interprocedural.
4. **Invalidate when necessary:** clear states no longer valid, especially when removing a prior data source or edge.
5. **Recompute from current data:** apply join across all current predecessors and propagate in dependency direction; for loops, recompute the entire affected region if keeping old state is unsafe.
6. **Verify termination:** all affected equations stabilized; results are tied to the exact commit and configuration.

**Important:** this is a design model, not a promise that every IDE or Java analyzer implements incremental analysis in these exact six steps. A tool may choose to re-analyze an entire method, SCC, module, or whole project to guarantee correctness.

### Why are SCC cycles especially tricky when deleting information?

In a loop, header state receives data from **the loop region itself**. If a possibility previously entered the loop and disappears after an edit, stale values can self-propagate across the back edge, preventing pure `join` from removing them. Therefore, a conservative strategy is **resetting the state of the affected SCC and re-solving the SCC from current external inputs**, then propagating changes downstream.

This differs from a worklist in a single fixed analysis run, where updates usually only **ascend** under lattice order from `⊥`. During incremental code edits, the new true state can be **narrower or broader** than the old result; updates cannot be assumed always ascending.

## 11. Dependencies Are Not Just CFG Edges

Within a Java method, CFG edges show control transfers, yet analysis results also depend on:

- **Def-use chains:** an earlier assignment modifies data read at another node.
- **Heap aliasing:** `a.field = ...` can affect reading `b.field` if `a` and `b` may point to the same object.
- **Method calls:** a callee may return different values, mutate mutable parameters or static fields, or throw exceptions.
- **Polymorphism and call graph:** changing subclasses, interfaces, or classpath can add/remove target methods of a call.
- **Generated code, annotation processors, and types:** symbol/type resolution changes can alter downstream results across many rules.
- **Analysis configuration:** tool version, rule set, library models, path sensitivity, and security policies.

Example:

```java
class Counter {
    int value;
}

static void increase(Counter c) {
    c.value++;
}

static int read(Counter a, Counter b) {
    increase(a);
    return b.value;
}
```

If `a` and `b` can be **the same object**, changing the effect of `increase` can change `b.value` without any direct assignment to variable `b`. An incremental analyzer relying purely on "which variable name was written on the edited line" can miss dependencies through aliasing.

Hence, **an accurate dependency graph** matters just as much as the queue algorithm. Whenever information is insufficient to safely bound the affected region, re-analyzing a broader scope is a sensible choice.

## 12. Impact on Warning Quality

In static analysis systems, speed is valuable because IDEs need feedback while typing, local builds need feedback after edits, and CI needs checks on pull requests. Yet **reusing wrong results can be worse than running slowly**.

| Scenario | Possible impact | How to read / verify |
| --- | --- | --- |
| A new null check makes a risky path infeasible | Old warning should be revisited | Recompute CFG and branch-refined states |
| Added a call mutating a field via alias | May introduce new nullness/range issues | Check side effects, call graph, aliasing |
| Deleted a branch yet cache retains results from it | Extra warning, false positive from stale state | Invalidate results from removed predecessors |
| Added a branch reaching a security sink | May create a new taint path | Update CFG, sources, propagations, and sinks |
| Upgraded library / annotation processor version | Symbols and call targets may differ | Check classpath/generated code and analysis scope |
| Different rule sets between IDE and CI | Warnings may mismatch | Compare versions, config, thresholds, and baselines |

A **false positive** is a warning that does not reflect a feasible bug under verified context; a **false negative** is a real bug within the target scope missed by the tool. Beyond inherent approximation limits (such as interval domain merging two branches into `[80,100]`), flawed incremental mechanics can introduce both error types.

A warning should be evaluated by **path, state at the risky location, triggering conditions, and actual evidence**. Never suppress solely because "I edited that code"; confirm the warning applies to the current code version and was scanned with the right configuration.

## 13. Integrating into IDEs, Builds, and CI: Where Worklist Adds Value

| Environment | Operational goal | Things to watch |
| --- | --- | --- |
| **IDE** | Fast feedback after small code edits | May run incremental analysis, but caches must invalidate properly when dependencies change |
| **Local build** | Reproducible results before opening a PR | Use consistent JDK, plugins, rule set, classpath; know when full analysis is needed |
| **CI** | Tie reports to exact commits and protect shared branches | Key caches by version/config, store results, distinguish new code from baseline |

Popular Java tools have different traits: SpotBugs analyzes compiled bytecode, PMD analyzes source/AST by rules, Error Prone runs during Java compilation, while platforms like SonarQube aggregate warnings and apply quality gates. **Do not assume** a given tool uses the exact worklist algorithm described here: internal implementations vary by version and rule.

In pipelines, code edits can alter bytecode or call graphs; comparing reports across two runs requires recording **commit, JDK, analyzer version, rule set, source/test scope, dependencies**, and cache state. A clean full build on the same commit/config can serve as a **baseline reference** when suspecting stale incremental reports.

**Blocking only new warnings** is a code-quality policy (baseline/differential analysis); it does not automatically mean scanning only modified blocks. To tell which warnings are *new*, tools often still need to understand older code, related call paths, or a trustworthy baseline.

## 14. Practice: Observing and Optimizing a Worklist

### Exercise A — Hand-trace a diamond graph

Redraw CFG `B0–B6` from Section 3 and fill in a table:

1. `Pred` and `Succ` of each node.
2. `OUT[B2]`, `OUT[B3]`, `IN[B4]`, and the `total` interval after `B4`.
3. Enqueue/dequeue order under FIFO with a deduplication set.
4. If `B2` changes to `amount = 90`, list the nodes needing review and nodes whose old results can stay, stating the **assumptions** allowing reuse.

**Cross-check:** `IN[B4].amount = [80,100]` in the old version; `[90,100]` in the new version. `B3` is unchanged if its transfer function, CFG, and input dependencies are all unchanged.

### Exercise B — Two worklist schedules, one fixed point

On the same CFG, simulate:

- FIFO: `B2` and `B3` processed before `B4`.
- LIFO or an order causing `B4` to run after `B2` but before `B3`.

Record how many times `B4` must be processed, when `OUT[B4]` changes, and the final result. Explain why differing work counts **do not mean** the final analysis result differs.

### Exercise C — Loops and fixed point

For `countThree`:

1. Identify the back edge and header predecessors.
2. Write out an update sequence for `i`'s interval at the header.
3. Explain why `L1` must be re-enqueued when state from `L2` changes.
4. Check the final state on the false edge and explain the `return i` result.
5. Try replacing the condition with `i < limit` where `limit` is a parameter, and explain why update-chain length or widening needs may change.

### Exercise D — Reusing stale results after code edits

Suppose `B2` changes from 80 to 90 while the analyzer still stores `old_IN[B4] = [80,100]`. Compute both expressions:

```text
Inaccurate:
old[B4] ⊔ new[B2]

Accurate recomputation from current inputs:
new[B2] ⊔ unchanged[B3]
```

Describe how to handle **completely deleting** edge `B3 → B4`. Then extend your answer to when `B4` is a loop header and stale state can cycle back.

**Cross-check:** information from a deleted predecessor must never remain. For loops with affected SCCs, resetting and re-solving that region may be required.

### Exercise E — Forward vs. backward analysis

With snippet:

```java
int count = 1;
int total = count + 5;
System.out.println(total);
```

Explain why:

- Constant propagation from `count = 1` flows **toward use sites**.
- Liveness from `System.out.println(total)` flows **backward toward definitions**.
- A generic worklist cannot hardcode "enqueue successors" for every analysis.

### Exercise F — Inspecting a warning and checking reproducibility

Pick a **real** warning produced by your project's Java analysis tool. Record the rule ID, location, commit, and trigger conditions; inspect the path and related states. If IDE and CI produce differing results, compare JDK, classpath, config, caches, and tool versions before concluding.

If no warnings exist in your current example, note that explicitly; **do not fabricate fake data** to illustrate "the tool warned." You may compare incremental analysis output against a clean full analysis to check consistency when the tool supports it.

### Self-evaluation rubric

| Criterion | Completed when |
| --- | --- |
| Scope identification | Know predecessors/successors and the analysis dependency direction |
| Join computation | Accurately recompute `IN[B4]` from all valid predecessor data |
| Worklist | Simulate enqueuing when results change and stopping when stable |
| Loops | Explain header recomputation rounds and widening's role when needed |
| Incremental updates | Distinguish single-run updates from source edits between runs |
| Precision | Identify risk of stale results causing false alarms or missed bugs |
| Project application | Tie analysis outputs to exact commit, tool, and configuration |

## 15. Misconceptions to Avoid

1. **"A worklist only needs to run each node once."** False for loops or late-arriving predecessors: a node may need multiple evaluations.
2. **"An enqueued node is guaranteed to change its result."** No: `join` can yield the exact previous state.
3. **"Just propagate new state by joining with the old cache."** Wrong when stale information must be **narrowed or removed** after editing/deleting paths.
4. **"Editing one line only requires analyzing that exact line."** Calls, aliases, types, CFG, and dependencies can propagate far.
5. **"A faster rule is more accurate."** Speed and precision are separate criteria.
6. **"An empty worklist always means the analysis is sound."** It only means the modeled equations stabilized; the model may omit real behaviors.
7. **"Traversal order decides right vs. wrong conclusions."** Given a valid monotone solver and convergence conditions, order affects only iteration counts; widening policies can affect approximation precision.
8. **"Backward analysis also just enqueues successors."** It normally propagates along reverse edges, so predecessors must be enqueued.
9. **"A new-warning baseline means scanning only edited lines."** A baseline is a result-comparison policy; the analysis scope can be much wider.
10. **"Zero warnings after an incremental scan guarantees safety."** Results still depend on coverage, rules, config, and cache invalidation.

## 16. End-of-Lesson Self-Check Questions

1. In `IN[n] = ⊔ OUT[p]`, what set does `p` range over? Why must all predecessors be included instead of only the predecessor that just changed?
2. If a node's `OUT` is unchanged after processing, why can we skip enqueuing its successors?
3. What is the difference between **processing a node** and **changing a node's OUT**?
4. On a diamond CFG, why can we combine two branches at `B4` without recomputing `B3` after editing only `B2`, if other assumptions hold?
5. When does edge `L2 → L1` cause header `L1` to be reprocessed in the loop example?
6. For an interval domain that can grow forever, what problem does widening solve, and what does it sacrifice in return?
7. Why must results from a deleted predecessor stop participating in joins at merge points?
8. After editing code inside an SCC, why can a strategy that only adds info via join retain possibilities that no longer occur?
9. How does node-triggering in liveness analysis differ from forward nullness analysis?
10. If SpotBugs/PMD/Error Prone in the build and IDE warnings disagree, which configuration or dependency differences must be verified first?

**Remember:** In a system of data-flow equations, **only changes that can affect dependent nodes' results need to be propagated**. Worklists exploit this rule to solve to a fixed point without rescanning every node on every update. When **the program itself changes**, dependency detection, stale-state invalidation, and region recomputation must be added; getting those steps right delivers Java static analysis results that are both fast and reliable for IDEs, builds, and CI.
