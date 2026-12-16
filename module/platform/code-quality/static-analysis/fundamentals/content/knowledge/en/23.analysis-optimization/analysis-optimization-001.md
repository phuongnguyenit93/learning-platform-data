# The Cost of File Count, Rule Count, Graphs, and State Domains

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we study static analysis of Java source code and bytecode, control flow, data flow, abstract interpretation, and rules for detecting bugs and security risks. When integrating tools into the **IDE, build, and CI**, a practical challenge arises: **how do we preserve bug-detection value as a project grows in file count, rule count, graph size, and the number of states to analyze?**

This lesson belongs to the **Analysis Optimization** chapter, titled **“The Cost of File Count, Rule Count, Graphs, and State Domains”**, and builds a component-by-component cost model. A Checkstyle naming check may only need an AST; a nullness analysis needs a CFG and a fixpoint loop; and interprocedural taint analysis may require a call graph, alias/heap modeling, summaries, and contexts.

**There is no universal formula `time = file count × rule count`.** An analyzer can share the AST and CFG across dozens of rules, yet adding a single symbolic execution rule can cause costs to spike sharply. Proper optimization must measure **actual work performed** and verify **result completeness**, rather than merely trying to reduce the number of warnings on a dashboard.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish the costs of **inputs**, **rules**, **graphs**, **fixpoint**, **symbolic states**, and **solvers**.
2. Explain the meanings of `F`, `L`, `R`, `V`, `E`, `H`, `I`, `K`, and `M` along with their required assumptions.
3. Understand why a single BFS/DFS traversal may take `O(V+E)` whereas data-flow analysis must process each vertex multiple times.
4. Distinguish between **number of abstract domain elements**, **ascending chain height**, **size of a single state**, and **number of states retained**.
5. Identify path explosion, call graph cost, context sensitivity, points-to analysis, and SMT solver overhead.
6. Propose optimization techniques such as **widening, worklist ordering, summaries, caching, incremental analysis, and parallelization**.
7. Design performance benchmarks and coverage checks so that timeouts, skipped modules, or disabled rules are never mistaken for “good results.”
8. Interpret IDE/build/CI metrics and explain trade-offs among speed, precision, false positives, and false negatives.

## 2. Scope Must Be Clear Before Measuring Cost

A claim that “the scanner runs in 30 seconds” must be accompanied by an answer to: **what was scanned and with which rules?**

~~~text
Job A:
  200 Java source files
  10 naming/whitespace/import checks
  main source set
  source AST only

Job B:
  200 Java source files + compiled bytecode
  10 style checks + 15 bug/security rules
  call graph + heap propagation + interprocedural taint
  main + worker + custom source sets
  dependency summaries
~~~

Both jobs have the same number of `.java` files, yet their **workload and checked properties differ**. Job B can cost much more due to resolution, CFG construction, solver queries, and state propagation.

We also need to separate:

- **Target:** files/classes to which the scanner applies rules as the subject of inspection.
- **Classpath/dependency context:** libraries used for type resolution or callee modeling.
- **Deployed artifacts:** code that is actually packaged, loaded, and executed.
- **Report:** results displayed after filtering, baselining, or suppression.

A JAR on the classpath **does not mean** the scanner applies every rule to every class in that JAR. A dashboard with fewer warnings also **does not prove** the engine ran more or less work if filtering happens only at the presentation layer.

## 3. Quantities That Describe Cost

| Symbol | Quantity | Example |
| --- | --- | --- |
| `F` | Number of source files/artifacts processed | 800 `.java` files or selected `.class` files |
| `L` | Total input size to parse | Tokens/bytes/characters; LOC is an imperfect proxy |
| `R` | Number of enabled rules/checks | 40 rules |
| `V` | Number of vertices in the considered graph | CFG instructions or basic blocks |
| `E` | Number of edges in the considered graph | CFG/call/def-use/heap edges |
| `K` | Number of analysis contexts | Call contexts or object contexts |
| `H` | Ascending chain height of the state domain | Number of strictly increasing levels in the lattice |
| `I` | Number of worklist/transfer processings | A program point may be processed multiple times |
| `S` | Number of live symbolic/path states | Depends on path sensitivity |
| `M` | Peak memory | AST, IR, graph, states, caches, solver |

**Important:** `V` and `E` must be tied to **a clearly specified graph**. Vertices in a call graph are methods/call sites; vertices in a CFG are basic blocks or instructions. `K` does not equal the number of methods, and `H` does not equal the number of domain elements.

### 3.1. Total Time Breakdown

An explanatory model:

~~~text
T_total =
    T_setup
  + T_read_parse
  + T_symbol_resolution
  + T_graph_construction
  + T_rule_evaluation
  + T_fixpoint_solver
  + T_reporting
  + T_build_integration
~~~

This is **not** a perfectly independent expression for every engine. Some tools build graphs lazily while evaluating rules; others run analyses in parallel and share intermediate representations.

For memory, we must consider structures that stay live simultaneously:

~~~text
Live AST/IR
+ graph indices and edges
+ abstract states per program point
+ interprocedural summaries
+ solver contexts
+ caches and report buffers
+ runtime/GC overhead
~~~

Peak memory must be **measured**, rather than taking a theoretical sum of every structure and assuming they all coexist at the same time.

## 4. File Count and Total Source Size

If a parser visits each token a finite number of times, a model close to **`O(L)`** in total tokens `L` can be used for a single pass of reading and building syntax trees, **under appropriate assumptions about the parser and how input is measured**.

This is not a guarantee for every Java parser, because error recovery, new syntax, symbol resolution, caching strategy, and filesystem behavior can add overhead.

### 4.1. `F` and `L` Are Not Synonymous

| Scenario | File count | Total tokens | Observation |
| --- | ---: | ---: | --- |
| A | 1,000 | 100,000 | Many small parse units, file-opening overhead |
| B | 100 | 500,000 | Fewer files but large code volume |
| C | 200 | 100,000 | May still have very complex CFG/heap |

Numbers are illustrative only. If parsing cost is driven mainly by tokens, B can be heavier than A even though B has fewer files. Conversely, A can be affected by per-compilation-unit initialization overhead and I/O.

### 4.2. Source Sets and Generated Code

A Gradle/Maven Java project may have:

~~~text
src/main/java
src/test/java
src/integrationTest/java        (if registered)
build/generated/sources/...
target/generated-sources/...
build/classes/java/main
target/classes
~~~

Not all paths are scanned automatically by every scanner. Checkstyle typically analyzes `.java` files; a bytecode analyzer analyzes `.class` files or JARs; a taint analyzer also needs a call graph and library summaries.

**Excluding generated code from a style scan may be reasonable**, but excluding generated classes from a security analyzer's context can break data-flow paths and cause false negatives. Optimize appropriately for the **tool, target, and property**.

## 5. Rule Count and Marginal Cost

If `R` rules are independent and each scans all `L` tokens once at constant cost per token, the simple model is:

~~~text
T_rules = O(R × L)
~~~

This model **does not apply by default** because:

1. A parser can build the AST once for all rules.
2. A single tree walker can dispatch events to multiple checks in the same pass.
3. Multiple data-flow rules can share CFGs, points-to results, or method summaries.
4. A single rule can require many fixpoint iterations or very expensive SMT queries.

### 5.1. Rules Differ in the Nature of Their Work

| Category | Primary data | Cost to watch |
| --- | --- | --- |
| Checkstyle naming/import/spacing | Text and AST | Local traversal |
| Class organization/architecture checks | Symbol/call/dependency graph | May require cross-file analysis |
| Local nullness | CFG + lattice | Number of worklist iterations |
| Interprocedural taint | Call graph, source/sink, heap | Contexts and propagation |
| Resource leak | CFG with exceptional edges | State + ownership |
| Symbolic execution | Path conditions + solver | Path count and per-query difficulty |

A rule comparing every pair among `C` classes can take nearly `O(C²)` in a naive implementation, even though it is only **one rule**. Conversely, enabling an additional naming check that shares an AST may add very little time.

### 5.2. Example of Shared Cost

Suppose:

~~~text
Parse + construct shared IR = 80 s
10 simple rules combined   = 10 s
Total                      = 90 s
~~~

If 10 equivalent rules are added and each adds only 1 second while keeping the shared part unchanged, the total becomes:

~~~text
80 + 20 = 100 s
~~~

Not 180 seconds. However, adding a taint rule that requires building new graphs and contexts means **the sharing assumption above no longer holds**.

## 6. Program Graphs and `V/E` Cost

Common graphs include:

- **CFG:** basic blocks/instructions and control edges.
- **Call graph:** methods/call sites and possible callees.
- **Def-use/data-flow graph:** where values are defined and used.
- **Points-to/heap graph:** references and abstract objects.
- **Interprocedural supergraph:** method CFGs connected via call/return edges.

With an adjacency list, **a single BFS or DFS traversal** has typical cost:

~~~text
Time:   O(V + E)
Memory: O(V + E) for graph representation
~~~

This is the cost of **a single traversal**, not the cost of the entire analyzer.

### 6.1. Vertices/Edges Differ from Execution Paths

~~~java
static int score(boolean a, boolean b, boolean c) {
    int result = 0;
    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;
    return result;
}
~~~

Three independent conditions create up to `2^3 = 8` combinations. A CFG can **share** blocks at merge points without containing eight copies of the method. A symbolic executor tracking each path separately may explore each combination individually.

Therefore, measure separately:

~~~text
Graph vertices and edges
Feasible execution paths
Live symbolic states
Worklist processing count
~~~

### 6.2. Exceptional Edges Are Also Behavior

~~~java
static int firstByte(java.nio.file.Path file)
        throws java.io.IOException {

    try (java.io.InputStream stream =
                 java.nio.file.Files.newInputStream(file)) {
        return stream.read();
    }
}
~~~

A resource-leak rule must consider normal return, exceptional exit, and cleanup. Dropping exception edges may reduce CFG construction cost, **but loses real bug paths**. That cannot be treated as an optimization that preserves guarantees.

## 7. Fixpoint: Why Is the Same Vertex Processed Multiple Times?

A forward data-flow problem is typically written as:

~~~text
IN[n]  = JOIN(OUT[p] for p in predecessors(n))
OUT[n] = TRANSFER[n](IN[n])
~~~

A worklist algorithm uses the idea:

~~~text
worklist := initial points
while worklist not empty:
    n := pop(worklist)
    in_new := join(states of predecessors)
    out_new := transfer(n, in_new)
    if out_new changed:
        store out_new
        enqueue affected successors
~~~

The pseudocode above only illustrates the mechanism, not a complete implementation. A loop/cycle can send new information back to an earlier point, causing a node to be reprocessed.

### 7.1. Cost Is Not Just `O(V+E)`

An approximate expression:

~~~text
T_dataflow ≈ number of worklist processings
             × average cost of join/transfer
~~~

Even when `V/E` remain constant, the number of state changes can grow if the abstract domain is finer, there are more loops, or the processing order is unfavorable.

### 7.2. Lattice Height and Update Bound

Assume the domain has finite strictly ascending chains, transfer/join are monotonic, the algorithm updates only in the ascending direction, and the worklist is processed fairly. If `H` is the number of elements in the longest ascending chain, a state at a program point **cannot strictly ascend more than `H-1` times** under that model.

However, the number of **worklist pops** can be larger due to no-op visits, multiple predecessors/edges, or auxiliary computation costs. Do not treat `H` as the full complexity bound for every solver.

### 7.3. Many Elements Do Not Mean Many Ascending Steps

A conceptual constant-propagation domain:

~~~text
          TOP (unknown)
         /  |  \
    CONST 0 ... CONST n
         \  |  /
          BOTTOM
~~~

Although there are very many representable constants, an ascending chain at one point has the form:

~~~text
BOTTOM -> CONST(k) -> TOP
~~~

Thus, **number of domain elements** and **ascending chain height** are two distinct quantities. Convergence iterations are not always proportional to the number of possible values.

## 8. State Domains: Precision Traded for Cost

Static analysis does not necessarily store every runtime value. It uses an **abstract domain** to represent information relevant to the property being checked.

| Domain | Example states | Suited for | Cost and limitations |
| --- | --- | --- | --- |
| **Nullness** | `NULL`, `NONNULL`, `MAYBE_NULL` | NPE risk | Does not track numeric values |
| **Sign** | Negative, zero, positive | Integer sign | Does not know exact value |
| **Constant** | `CONST(5)` or `TOP` | Constant propagation | Loses info after joining distinct constants |
| **Interval** | `[-2,10]` | Bounds, division by zero | May lose variable correlations |
| **Congruence** | Even, odd, or residue classes | Certain arithmetic properties | Does not replace all invariants |
| **Relational** | `x-y<=3`, `x==y` | Multi-variable relationships | Higher representation/operation cost |
| **Path-sensitive** | Separate states per path | Branch conditions | Risk of state explosion |
| **Symbolic constraints** | `x>0 AND y==x+1` | Path feasibility proofs | Solver can consume heavy resources |

A nullness checker may suffice with a small domain. An array-bounds checker may need numeric intervals. A checker depending on a relationship between two variables may require a relational domain.

### 8.1. Example of Losing Correlation at a Join Point

~~~java
static int divide(boolean flag) {
    int x;
    int y;

    if (flag) {
        x = 1;
        y = 0;
    } else {
        x = 0;
        y = 1;
    }

    return 100 / (x + y);
}
~~~

Two real paths:

| `flag` | `x` | `y` | `x+y` |
| --- | ---: | ---: | ---: |
| true | 1 | 0 | 1 |
| false | 0 | 1 | 1 |

A non-relational interval analyzer may merge:

~~~text
x ∈ [0,1]
y ∈ [0,1]
x+y ∈ [0,2]
~~~

It may warn about division by 0 because it introduces the spurious combination `(x=0,y=0)`. A relational domain or keeping the two paths separate can prove `x+y==1`, reducing false positives; in return, the state count or join/transfer cost increases.

### 8.2. Number of Combinations vs. Representation

Suppose there are `n` variables, each with `d` possibilities. If enumerating every independent combination:

~~~text
number of combinations = d^n
~~~

With 10 boolean flags:

~~~text
2^10 = 1,024
~~~

Yet a state vector or a logical formula can **describe many combinations in a single object**. An analyzer does not necessarily instantiate 1,024 state objects.

We must distinguish:

1. Number of reachable runtime states.
2. Number of elements in the abstract domain.
3. Number of **state objects** stored at a program point.
4. Size of each object and complexity of operations on it.

One relational state may use more RAM/CPU than ten small interval states, or vice versa depending on representation. Do not equate “fewer states” with “cheaper.”

## 9. Infinite Domains, Widening, and Narrowing

An interval domain over mathematical integers can have an infinite ascending chain:

~~~text
[0,0] -> [0,1] -> [0,2] -> [0,3] -> ...
~~~

If analysis at a loop header keeps expanding the interval, standard fixpoint iteration may not terminate in finitely many steps.

**Widening** accelerates convergence by extrapolating the abstract state, for example raising an upper bound to `+infinity`.

~~~java
static int countUntil(int limit) {
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
~~~

An interval analyzer may apply widening after a few iterations at the loop header. This reduces update count, but can lose invariants such as an upper bound depending on `limit`.

### 9.1. Typical Choices

| Approach | Benefit | Trade-off |
| --- | --- | --- |
| Early widening | Fast convergence | May increase false positives |
| Delayed widening | Preserves precise info longer | More iterations |
| Widening with thresholds | Keeps a few key bounds | Depends on threshold set |
| Narrowing after widening | May recover some precision | Costs extra passes |
| Relational invariant | Retains stronger relationships | More expensive representation and operators |

**Sound widening** must not exclude real states from the approximation. It may introduce spurious cases, not arbitrarily drop bug paths just to run faster.

### 9.2. Java Semantics and Abstract Domains

Java's runtime `int` is 32-bit, finite in value count, and overflows according to JVM rules. Yet a tool may choose an interval domain with `-infinity/+infinity` to reason at an abstract level. That is an **abstract domain decision**, not a claim that runtime `int` is infinite.

An optimization using mathematical integers while ignoring Java overflow must be scrutinized if the checked property depends on overflow.

## 10. Path Explosion: State Count Can Grow Exponentially

Suppose a program has `b` independent binary branches, and a symbolic executor keeps each combination separate:

~~~text
maximum path combinations = 2^b
~~~

Example:

~~~java
static int score(boolean a, boolean b, boolean c, boolean d) {
    int result = 0;
    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;
    if (d) result += 8;
    return result;
}
~~~

Four independent branches create at most `2^4=16` combinations.

**Model conditions:** every branch is actually feasible and the engine does not merge paths. Another analyzer may keep shared state, prune UNSAT paths, or share constraints to lower cost.

### 10.1. Loops and Array Data

~~~java
static int countTrue(boolean[] flags) {
    int count = 0;
    for (boolean flag : flags) {
        if (flag) {
            count++;
        }
    }
    return count;
}
~~~

For an array of `n` arbitrary booleans, there are up to `2^n` true/false combinations. An interval analysis can express `count∈[0,n]` **without enumerating each combination**, though it does not track flag order or every relationship among them.

### 10.2. Unrolling Bounds and False Negatives

~~~java
static int readAt(int[] values, int repetitions) {
    int index = 0;
    for (int i = 0; i < repetitions; i++) {
        index++;
    }
    return values[index];
}
~~~

With `values.length=3` and `repetitions=9`, the final statement reads `values[9]` and throws `ArrayIndexOutOfBoundsException`. If a tool unrolls only 5 iterations and lacks an invariant/summary, the bug may not appear.

Never interpret:

~~~text
Bound reached / path truncated / timeout
~~~

as:

~~~text
All paths safe
~~~

A result with incomplete coverage must report its true status, rather than turning into a trusted `0 warnings`.

## 11. Solver Cost: Query Count Is Not the Whole Story

A symbolic executor may maintain a path condition:

~~~text
PC = (x > 0) AND (y == x + 1) AND (y < 10)
~~~

Then it queries an SMT solver:

~~~text
SAT? UNSAT? UNKNOWN?
~~~

- **SAT:** the constraints are satisfiable under the model used; a witness may exist.
- **UNSAT:** the path is infeasible under the modeled constraints.
- **UNKNOWN:** the solver could not decide within budget.

Cost depends on:

- Number of variables, expression size, and constraint shape.
- Bit-vectors, array theory, string constraints, and heap/reference modeling.
- Nonlinear operations or hard logic fragments.
- Ability to reuse parts of formulas.
- Solver timeouts, caching, and parallelizability.

**A single hard query can dominate total time**, even if the scanner issues only a few queries. Never use query count as the sole proxy for solver cost.

### 11.1. Incremental Solver State

Some engines use push/pop and reuse path-condition prefixes rather than solving from scratch on every branch. This is a reasonable optimization if semantics are preserved, though actual cache hits and solver time still need to be measured.

### 11.2. Java Overflow as an Example of Semantics That Cannot Be Skipped

~~~java
static boolean wraps(int x) {
    return x > 0 && x + 1 < 0;
}
~~~

With `x=Integer.MAX_VALUE`, `x+1` overflows to `Integer.MIN_VALUE` under Java `int`, so the condition can be true. A solver using unbounded mathematical integers without modeling overflow can declare the branch infeasible, **disagreeing with the JVM**.

Speeding up with a model that fails to reflect Java behavior is not a safe option for rules that depend on overflow.

## 12. Interprocedural Analysis: Call Graphs and Contexts

A taint path may traverse:

~~~text
HTTP Controller
  -> Application Service
  -> Vendor Formatter
  -> Repository
  -> JDBC Statement.executeQuery
~~~

The tool needs to know possible call targets from interfaces, virtual dispatch, dependency injection, reflection, or proxies. These factors enlarge the call graph or make resolution harder.

### 12.1. Context-Sensitive vs. Context-Insensitive

~~~java
static String identity(String value) {
    return value;
}

static void use(String requestValue) {
    String fixed = identity("constant");
    String external = identity(requestValue);
    process(fixed);
    process(external);
}
~~~

Here `process` is an illustrative method external to the snippet. With a coarse analysis, data from `requestValue` can bleed into the state of `identity("constant")` and cause a false positive. Retaining **context** or a relational summary such as “return depends on arg0” can improve precision.

A context-sensitive analysis typically maintains up to `K` context facts/states. However, **there is no single formula** for `K`, as it depends on the call graph, sensitivity strategy, recursion, and caching.

### 12.2. Method Summaries Avoid Repeated Analysis

~~~text
Summary identity(arg0):
  return depends on arg0
  heap mutation: none, if verified
  exceptions: under verified model
~~~

Summaries allow reuse across multiple callers without repeatedly expanding the method body. However, an unsubstantiated `return=CLEAN` or `return=NONNULL` summary can miss real bugs.

**Good optimization reuses valid relationships**, rather than labeling something “safe” just to silence warnings.

## 13. Heap, Aliasing, and the Cost of Object Sensitivity

~~~java
final class Holder {
    String value;
}

static void store(Holder holder, String input) {
    holder.value = input;
}

static String load(Holder holder) {
    return holder.value;
}
~~~

If the caller uses the same object for `store` and `load`, data flows through field `value`. If two separate objects with no alias are used, that flow does not exist.

Adjusting sensitivity affects both cost and precision:

| Granularity | Benefit | Trade-off |
| --- | --- | --- |
| Field-insensitive | Fewer heap facts | Merges distinct fields |
| Field-sensitive | Tracks data flow per field | Adds edges/states |
| Object-insensitive | Fewer receiver contexts | Easily conflates distinct objects |
| Object-sensitive | Better instance separation | Increases context/heap state |

Highest sensitivity should not be enabled for every rule; a naming check needs no points-to analysis, whereas taint through collections may strongly require it.

### 13.1. `void` Methods Still Have Side Effects

~~~java
static void addItem(java.util.List<String> items) {
    items.add("new");
}
~~~

Ignoring side effects merely because a callee returns `void` can make an analyzer miss a data flow or mispredict collection sizes. That is **semantic loss**, not a safe optimization.

## 14. Libraries, JARs, and External Models

In Java, a library may provide bytecode without source. A scanner can:

1. Analyze the callee's bytecode.
2. Resolve only signatures and annotations.
3. Use generated or declared method summaries.
4. Apply conservative `UNKNOWN`/havoc modeling.
5. Report missing call targets or unsupported code.

These options have different costs. A JAR on the classpath **does not mean all code inside it is scanned as a target**.

A conceptual model:

~~~text
Target: vendor.Directory.lookup(String)
Return: may be null according to verified API contract
Taint: return may depend on parameter 0
Heap effects: unknown unless evidence supplied
Artifact version: documented and verified
~~~

An evidence-backed model helps the engine avoid expensive dependency reanalysis. Yet an overly narrow model—such as wrongly marking a return nonnull or sanitized—can lead to false negatives.

## 15. Quantitative Example: Finding the True Bottleneck

Suppose a profiler for a Java scan reports **purely illustrative** data:

~~~text
F = 800 files
R = 40 enabled rules
V = 60,000 CFG/IR nodes
E = 85,000 graph edges

Setup + parsing                 12 s
Symbol resolution               10 s
Graph construction              15 s
Syntax/style rules               6 s
Data-flow/fixpoint/solver       52 s
Reporting                        5 s
------------------------------------
Total                          100 s
~~~

Cutting parse time in half from 12 to 6 seconds while keeping everything else fixed:

~~~text
New total = 94 s
Improvement = 6%
~~~

Reducing data-flow/solver time by 20 seconds **while preserving completeness and guarantees** brings the total to 80 seconds, a 20% reduction.

**Profile before optimizing.** The easiest component to change is not necessarily the dominant one.

### 15.1. Keep Conditions Equivalent When Comparing Benchmarks

- Commit/revision, source sets, and modules.
- JDK/compiler flags, dependency/classpath versions.
- Scanner, rule profile, and external models.
- Timeout/solver/path-bound configuration.
- Cold cache or warm cache.
- Comparable CPU/RAM, system load, and worker count.
- Number of analyzed targets and completion status.

A scan that is “faster” because the worker module was excluded **is not an optimization on the same workload**.

## 16. Metrics to Collect

| Category | Metric | Explanation |
| --- | --- | --- |
| Input | File/class count, tokens, JARs, source sets | Was the right scope scanned? |
| Graph | CFG nodes/edges, call targets, SCC count | How large are the structures? |
| State | Abstract states, contexts, worklist pops/updates | Loops and precision |
| Solver | Queries, SAT/UNSAT/UNKNOWN, timeout count | Symbolic bottlenecks |
| CPU | CPU time, utilization, threads | Compute-bound or waiting? |
| Memory | Peak heap/RSS, GC pauses | OOM and contention |
| Cache | Hit/miss, invalidated summaries | Is incremental mode effective? |
| Report | Raw/visible findings, serialization time | Separate detection from display |
| Completeness | Unresolved, skipped, truncated, timed out | Were guarantees preserved? |
| Triage | Confirmed TP/FP, unresolved findings | Does speed come with usefulness? |

A scan with fewer warnings because the solver timed out **is not a more accurate scan**. Measure both completeness and positive controls.

### 16.1. Wall Time and CPU Time Differ

A job using 4 threads for 30 seconds of wall-clock time can consume more than 30 seconds of total CPU time. Increasing parallelism can lower latency while increasing peak memory and GC.

Do not assume linear speedup from worker count alone.

## 17. Caching and Incremental Analysis

In a Java project with many small commits, reanalyzing every AST, CFG, and method summary after each change can be very costly. **Incremental analysis** attempts to retain results for unaffected parts and recompute only what is necessary.

~~~mermaid
flowchart TD
    A["Source, dependency, or rule change"] --> B["Find dependent files, symbols, and summaries"]
    B --> C["Look up AST/CFG/call summary cache"]
    C --> D{"Cache still valid for JDK, classpath, model, and config?"}
    D -->|Yes| E["Reuse valid facts"]
    D -->|No| F["Invalidate and reanalyze affected region"]
    E --> G["Assemble findings and scope metadata"]
    F --> G
    G --> H["Verify completeness and CI gate"]
~~~

The diagram is a conceptual mental model. Actual caching mechanisms depend on each engine.

### 17.1. What Can Be Cached

- Tokenization and AST of source files.
- Symbol index and type resolution.
- Method CFG/IR.
- Call/points-to graph substructures.
- Data-flow method summaries.
- Per-symbol rule results.
- Solver results under compatible contexts.

Cache keys must consider factors **that affect results**: source content, compiler flags, JDK target, dependency versions, external models, rule profile, tool version, and relevant environmental assumptions.

### 17.2. One Change Can Affect Many Callers

~~~java
static String normalize(String value) {
    return value.trim();
}
~~~

If a PR changes the logic or contract of `normalize`, callers in other modules may have different data flows. A scanner that inspects only modified files **without updating caller summaries** can miss real bug paths.

**Sound incremental analysis is not simply “scan changed lines only.”** It must track the dependency/call graph and refresh affected regions.

### 17.3. Incorrect Caching Can Create False Negatives

If SDK version 1 guarantees a nonnull return, whereas version 2 allows null, the `NONNULL` summary from the old version must be invalidated. Reusing a stale cache entry can cause the scanner to miss a null dereference.

## 18. Worklist Ordering, SCCs, and Sparse Propagation

A data-flow solver can process nodes in several orders:

- Reverse postorder (RPO) is often helpful for certain forward analyses.
- Strongly connected components (SCCs) help organize cycle processing.
- Priority worklists prioritize nodes with downstream impact.
- Delta propagation propagates only when the abstract state actually changes.
- Sparse representations avoid processing points irrelevant to the property.

~~~java
static int sumTo(int limit) {
    int sum = 0;
    for (int i = 0; i < limit; i++) {
        sum += i;
    }
    return sum;
}
~~~

With loops, choosing a suitable propagation order can reduce revisits to the loop header.

**No single ordering is always optimal** for every CFG and transfer function; worklist iterations should be measured on real workloads.

### 18.1. Changing Order Differs from Truncating Convergence

If two worklist schedules both converge to the desired fixpoint under the same assumptions, changing the order can reduce runtime without changing the result.

However, setting a cap like “stop after 100 processings” while states are still changing means the analysis **has not converged**. It must report incomplete or use a proven sound alternative mechanism.

## 19. Analysis Sensitivity as a Performance Parameter

| Sensitivity dimension | Reducing sensitivity may help | But may lose |
| --- | --- | --- |
| **Flow sensitivity** | Fewer states per program point | Ordering before/after assignments |
| **Path sensitivity** | Merges multiple branches | Condition correlations |
| **Context sensitivity** | Merges caller contexts | Distinction between call sites |
| **Object sensitivity** | Merges receiver objects | Alias precision |
| **Field sensitivity** | Merges fields | Per-field data flow |
| **Interprocedural depth** | Limits callees to expand | Deep paths |
| **Loop bound** | Reduces state exploration | Bugs after many iterations |
| **Numeric precision** | Uses simple sign/interval | Relational invariants |
| **Solver budget** | Caps query time | Increases UNKNOWN |

We must distinguish:

1. **Conservative over-approximation:** retains all real behaviors while adding spurious states, increasing FPs.
2. **Dropping unexplored paths:** may omit real behaviors, causing FNs.

Do not market both kinds of changes with the same phrase “lower precision for speed” when their guarantee implications differ.

## 20. Tiering Rules Across IDE, Build, and CI

To balance feedback time and deep analysis, tiers can be used:

| Stage | Typical suitable checks | Goal |
| --- | --- | --- |
| **IDE/on-save** | Checkstyle or fast syntax rules | Interactive feedback |
| **Local build** | Style + fast bug checks | Early bug detection |
| **Pull request CI** | Required security/correctness rules, sufficient scope | Block new violations per policy |
| **Nightly/full scan** | Interprocedural/solver-intensive checks | System-wide survey |
| **Release gate** | Mandatory rules and scope for release | Evidence-based risk decision |

A high-impact security rule with reasonable cost may need to run immediately on PRs and **should not wait for nightly by default**.

### 20.1. Real Cost Reduction vs. Simply Reducing Warning Count

- **Disable rule:** may save computation, but loses detection for that issue class.
- **Exclude source:** shrinks targets, risking missing modules or data-flow paths.
- **Filter report:** reduces only displayed findings if post-processed; solver work still runs.
- **Localized suppression:** alters handling of a rule/finding locally without fixing runtime bugs.

Document the mechanism in use; a cleaner dashboard does not mean the engine ran faster or the code is safer.

## 21. Parallelization: CPU and RAM Are Two Separate Budgets

When files or modules are independent, they can be processed concurrently across workers. With a global call graph and shared fixpoint, parallelization is harder due to synchronization, cross-module edges, and state sharing.

Effects:

- Wall-clock latency may decrease.
- Total CPU time may increase due to overhead.
- Peak memory may increase as multiple states/ASTs coexist.
- GC, lock contention, and I/O can become bottlenecks.
- OOM can kill the scanner before completion.

### 21.1. Amdahl's Formula and Assumptions

If the ideally parallelizable fraction of work is `p` and there are `n` workers:

~~~text
Speedup(n) = 1 / ((1 - p) + p/n)
~~~

Suppose `p=0.75` and `n=4`:

~~~text
Speedup = 1 / (0.25 + 0.75/4)
        ≈ 2.29x
~~~

The formula ignores overhead and assumes a fixed workload. Real runs can be slower if RAM is scarce or workers contend for resources.

## 22. Resource Budgets and Scan Completeness

A scanner may bound:

- Total job time or per-method time.
- Solver timeout.
- Loop unrolling and recursion depth.
- Number of path states or contexts.
- Memory/heap.
- Number of findings recorded or displayed.

**Not all limits mean the same thing.**

| Limit | What actually changes | What must be reported |
| --- | --- | --- |
| Show first 100 findings | May only truncate display | Hidden findings exist |
| Stop scan after 100 findings | May skip analyzing the rest | Incomplete |
| Loop unroll 5 | Deeper paths unexplored | Bounded coverage |
| Solver timeout | Queries may return UNKNOWN | SAT/UNSAT unproven |
| OOM or worker killed | Results missing | Scanner failure |
| Missing classpath | Possible callees lost | Unresolved models |
| Exclude production worker | Shrinks scope, may lose sinks | Scope limitations |

A CI gate should check separately:

~~~text
Completeness gate:
  all required modules/source sets/artifacts scanned?
  scanner and selected rules completed?
  no unacceptable unresolved targets or path truncation?

Risk gate:
  any new unwaived findings above risk threshold?
~~~

**0 warnings when a job is skipped does not mean 0 bugs.**

## 23. Process for Finding Bottlenecks and Verifying Optimizations

### Step 1 — Fix Input Data

Record commit, modules, source sets, JDK, compiled outputs, dependencies, external models, rule profile, timeouts, and measurement hardware.

### Step 2 — Collect Baseline Measurements

Collect wall/CPU time, peak RAM, `F/L/R/V/E/K` when available, worklist iterations, solver queries, cache hits, finding counts, and completeness state.

### Step 3 — Isolate the Dominant Component

Ask:

- Is parsing slow because of huge files or generated code?
- Does graph building have many call targets from interfaces/reflection?
- Is the worklist iterating heavily in SCCs/loops?
- Does the solver have a few unusually hard queries?
- Do GC/OOM become bottlenecks when increasing workers?
- Do cache misses spike after a small change?

### Step 4 — State a Measurable Hypothesis

~~~text
Observation:
  repeated analysis of same library method dominates time.

Proposed optimization:
  cache verified method summary by matching dependency/model version.

Expected:
  fewer repeated transfer computations; same required data flows.

Guardrails:
  invalidate upon dependency or rule changes;
  positive controls still trigger;
  scope remains unchanged.
~~~

### Step 5 — Test One Change at a Time

Do not enable caching, shrink loop bounds, and turn off security rules at once and attribute all gains to caching. Changing one variable makes finding diffs explainable.

### Step 6 — Re-measure

Compare under the same commit/toolchain/scope, recording timing, RAM, warning counts, timeouts, UNKNOWNs, and positive/negative control tests.

### Step 7 — Keep or Revert

Accept only if the gain is meaningful, required completeness is preserved, and any precision/false-positive changes are understood and documented.

## 24. Optimizations and Corresponding Pitfalls

| Technique | Cost reduced | Pitfall |
| --- | --- | --- |
| Share AST across checks | Parsing/traversal | AST from wrong source version |
| Cache CFG, IR, summaries | Repeated analysis | Insufficient caller invalidation |
| Dependency-graph incremental | Unaffected code | Scanning changed lines only |
| Sparse def-use propagation | Unnecessary facts/edges | Dropping a real edge |
| SCC/worklist ordering | Redundant visits | Stopping before fixpoint |
| Sound widening | Iteration count | Increased false positives |
| Solver push/pop | Rebuilding constraints | Cache reusing wrong assumptions |
| UNSAT path pruning | Infeasible states | Treating UNKNOWN as UNSAT |
| Staged rule profiles | Immediate unneeded cost | Dropping critical security rules |
| Parallel processing | Wall-clock time | Higher peak memory/OOM |
| External library summaries | Library analysis | Overly narrow model causing FNs |
| Properly exclude out-of-scope sources | Parsing and diagnostics | Losing production flows |
| Reasonable timeout increases | Premature termination | Longer CI duration |

An optimization that preserves a soundness promise must **not drop real runtime behaviors** within the checked property and scope.

## 25. Practice Exercises with Answers

### Exercise A — Files and Tokens

Project A has 1,000 files totaling 100,000 tokens. Project B has 100 files totaling 500,000 tokens.

**Question:** Under a token-linear parsing model, which project has the larger parse work?

**Answer:** B, under the stated assumptions. Per-file/I/O overhead can still alter actual wall-clock order.

### Exercise B — Adding Rules

Shared parser/IR takes 80 seconds; 10 simple rules take 10 seconds. Add 10 similar rules, each taking 1 second and not affecting the shared phase.

**Answer:** Total rises from 90 to **100 seconds**, not 180 seconds.

### Exercise C — Single Graph Traversal

A CFG has 5,000 nodes and 8,000 edges.

**Answer:** One BFS/DFS over an adjacency list costs `O(V+E)`. Global fixpoint solving may still process nodes multiple times.

### Exercise D — Constant Domain

The constant domain has infinitely many or very many `CONST(k)` values, yet ascending chains are only `BOTTOM -> CONST(k) -> TOP`.

**Answer:** Convergence does not iterate over all constants; strict updates are bounded by the ascending chain height.

### Exercise E — 12 Binary Branches

If all combinations are feasible and an executor tracks each path separately:

**Answer:** At most `2^12 = 4,096` combinations.

### Exercise F — Lost Correlation

An interval analyzer warns about division by 0 in `100/(x+y)` when `x,y∈[0,1]`, while real code only has pairs `(1,0)` and `(0,1)`.

**Answer:** Likely an FP due to lost correlation. A relational or path-sensitive domain can exclude the spurious `(0,0)` combination, at higher cost.

### Exercise G — Early Widening

**Answer:** Fewer iterations, but wider abstract intervals that may produce FPs. Sound widening must still retain all real behaviors.

### Exercise H — Wrong Version in Dependency Cache

SDK version 2 allows null, while the scanner keeps a cached `NONNULL` summary from version 1.

**Answer:** Can cause an FN on null dereference. Cache keys/invalidation must account for versions and contracts.

### Exercise I — Fast CI by Dropping a Module

Previously scanning `api, domain, worker` took 180 seconds; scanning only `api` takes 50 seconds.

**Answer:** Does not prove optimization of the same work. Scope shrank, potentially missing sinks and data flows in `worker`.

### Exercise J — UNKNOWN Increases After Lowering Timeout

After lowering solver timeout, the job is 40% faster but has 300 new `UNKNOWN` results.

**Answer:** Guarantees cannot be claimed unchanged. Mark incomplete and investigate impact on findings and positive controls.

### Exercise K — Amdahl

75% of the workload is parallelizable across 4 workers, ignoring overhead.

**Answer:** `1/(0.25+0.75/4) ≈ 2.29x`.

### Exercise L — Right Bottleneck

A 100-second scan spends 12 seconds parsing and 52 seconds in data-flow/solver. Choose between X (halving parse time) or Y (cutting data-flow by 20 seconds while keeping scope).

**Answer:** X saves 6 seconds → 94 seconds total. Y saves 20 seconds → 80 seconds total. Y yields greater benefit assuming other terms remain unchanged.

### Exercise M — Benchmark Design

**Prompt:** To measure the cost of enabling a new taint rule group, what should be held fixed and what should be measured?

**Suggested Answer:**

~~~text
Fix:
  commit, modules/source sets, dependency/classpath,
  JDK, scanner version, CPU/RAM and cache mode.

Change:
  exactly one rule group.

Measure:
  wall/CPU time, peak memory, graph/context/solver metrics,
  findings, timeouts, UNKNOWN and scan coverage.

Accept:
  scope unchanged, positive controls retained,
  observed performance change and finding diffs explained.
~~~

### Exercise N — Developer Triage Cost

Rule A runs fast but generates 3,000 FPs; rule B takes 2 more minutes but finds useful TPs.

**Answer:** Consider **total workflow cost**, including CI latency, triage effort, true-issue detection, and miss risk. CPU time is not the only metric.

## 26. Guarantee-Preserving Optimization Checklist

1. **Correct commit, JDK, classpath, and compiled artifacts?**
2. **Are required modules, source sets, and generated code still scanned?**
3. **Did the rule profile avoid accidentally dropping critical rules?**
4. **Does the CFG retain valid exception and call edges?**
5. **Is the abstract domain expressive enough for the checked property?**
6. **Did the worklist converge, or stop due to a budget?**
7. **Is widening sound with respect to domain semantics?**
8. **Did the cache invalidate on source, dependency, model, and config changes?**
9. **Are there UNKNOWNs, path truncations, or missing callees?**
10. **Were wall time, peak RAM, and dominant phases measured?**
11. **Do positive/negative regression controls still behave as expected?**
12. **Is the CI completeness gate separated from warning counts and the risk gate?**

## 27. Key Takeaways

- **File count `F`, source size `L`, rule count `R`, graph size `V/E`, and state-domain cost are distinct dimensions.** No single linear formula fits every scanner.
- **One graph pass** can be `O(V+E)`, but **data-flow fixpoint** requires multiple processings; cost depends on lattice height, worklist behavior, and join/transfer operations.
- **A large domain does not mean enumerating every value**; chain height differs from state count, while path-sensitive analysis can face `2^b` combinations.
- **Widening, summaries, caching, incremental analysis, and worklist ordering** can cut cost while preserving semantics and proper invalidation. Truncating unexplored paths is a different trade-off.
- **Call graphs, heap aliasing, context sensitivity, and SMT solvers** are often bottlenecks not reflected by lines of code.
- **Parallelization** can reduce wall-clock time while raising RAM/GC; real profiling beats assuming more CPUs are always faster.
- **Measure under identical scope, rules, toolchain, and completion status.** A scan that is faster due to missing modules or timeouts is not an equivalent improvement.
- In **IDE, build, and CI**, optimization must pair with a **completeness gate**, regression controls, and explicit reporting of remaining limits; **0 warnings does not mean 0 bugs**.
