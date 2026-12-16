# Precision Increases Alongside Time and Memory Cost

Java static analysis must answer hard questions: “Can this value be `null`?”, “Can request data flow into a SQL query?”, “Does another call mutate this object field?”, or “Can a buggy branch actually execute?”. To answer more accurately, an analyzer can distinguish **statement order**, **different execution paths**, **calling contexts**, **objects on the heap**, and **relationships between variables**. Yet the more distinctions it preserves, the more **states, processing time, and memory** the tool requires.

The topic **“Precision Increases Alongside Time and Memory Cost”** belongs to the **Analysis Sensitivity** chapter of the source and bytecode static analysis module. This lesson explains why *false positive* warnings occur due to lost information, when raising sensitivity helps, why one cannot always turn on the “strongest” setting, and how to balance requirements in **IDEs, builds, and CI**. Examples use Java, though the principles apply to many other static analyzers.

> **Core idea:** To have less ambiguity, a tool typically must distinguish more states. However, “increasing sensitivity” does not guarantee every warning disappears, every outcome becomes more accurate in a real implementation, or runtime always scales by the same factor.

After this lesson, you should be able to:

1. Distinguish **precision**, **soundness**, and **coverage** of an analysis run.
2. Describe the **flow-, path-, context-, object-, field-**, and **heap-sensitivity** dimensions along with abstract value domains.
3. Work through Java examples by hand where a coarse analysis over-warns yet a more sensitive analysis prunes the spurious path.
4. Explain why state counts, contexts, heap relations, or solver queries increase cost.
5. Select sensitivity according to the property under check, project scale, feedback goals, and resource budgets.
6. Read warnings and benchmark reports without confusing **seeing no warnings** with **having proved safety**.

## 1. What Does “Precision” Mean Here?

In static analysis, we usually do not compute the exact set of all concrete program states; instead we use an **abstract representation**. Suppose `C(p)` is the set of concrete states reachable at point `p`, and `A(p)` is the abstract state inferred by the tool. If `γ` is the concretization function mapping an abstract state to a set of concrete states, a sound over-approximation must satisfy:

\[
C(p) \subseteq \gamma(A(p)).
\]

That means real states must fall inside the range described by the tool. The tool may over-describe **extra** states that cannot happen: this is a source of *false positives* when checking a dangerous condition.

If two analyses yield `A_1(p)` and `A_2(p)`, the second is **more precise at that point** when:

\[
C(p) \subseteq \gamma(A_2(p)) \subseteq \gamma(A_1(p)).
\]

Here `A_2` rules out extra spurious possibilities while retaining all real states. However, two abstract domains can be **incomparable**: one domain tracks numeric bounds, another tracks parity. Do not assume every “advanced” setting produces subsets of every older setting.

| Concept | Question to Answer | Do Not Confuse With |
| --- | --- | --- |
| **Precision** | How many cases can the analysis distinguish / how many spurious possibilities can it eliminate? | Lines of code or rules scanned |
| **Soundness** | Does the model cover all real behaviors within its committed scope? | Producing zero false positives |
| **Coverage** | Which modules, methods, paths, or behavior classes were examined? | Precision of individual findings |
| **False positive** | A warning is emitted, yet the error does not occur under the examined contract/execution | Any warning that is hard to reproduce |
| **False negative** | A real bug exists within target scope, yet the tool fails to warn | Only happening when analysis runs slowly |
| **Cost** | CPU, time, memory, state counts, I/O/cache volume | Final warning count |

**Key relationship:** If two analyses are both sound for the same property and model, a more precise one **can** eliminate more false positives. Yet if tools use timeouts, path limits, incomplete library models, or differing heuristics, real-world results do not necessarily follow this simple ordering.

## 2. Why Does Increasing Sensitivity Usually Increase Cost?

Each time an extra case is distinguished, the tool needs storage for that information and mechanisms to propagate it to relevant points. Those cases arise from multiple sources:

- **Program points:** the same variable can hold different states before/after each statement.
- **Control branches:** `if`, `switch`, `try/catch` conditions spawn distinct paths.
- **Calls:** the same method is called with different arguments, receivers, and preconditions.
- **Heap and aliases:** a field like `box.value` may belong to multiple objects or be written through multiple references.
- **Value domains:** intervals, congruences, inter-variable relations, symbolic expressions, or taint paths vary in size.

Intuitive diagram:

```mermaid
flowchart TD
    A["Many paths, callers, objects, variables"] --> B["Want less ambiguity"]
    B --> C["Keep separate states/contexts/constraints"]
    C --> D["More records and analysis operations"]
    D --> E["CPU, memory, time, solver queries"]
    E --> F["Must set budgets and be selective"]
    F --> G["Can reduce false positives on relevant rules"]
```

**There is no single universal cost number for any technique.** Two analyzers both labeled “context-sensitive” may use different context keys, caches, summaries, and heap models, leading to vastly different resource consumption.

## 3. Flow Sensitivity: Distinguishing State Before and After a Statement

**Flow-sensitive analysis** stores and propagates information in control-flow order (CFG). **Flow-insensitive analysis** typically aggregates possibilities over a scope without fully distinguishing positions before/after statements.

```java
static int result() {
    int x = 0;        // d1
    x = 7;            // d2
    return 100 / x;   // u1
}
```

At `u1`, `x` is definitely `7`; the division does not divide by zero. A **flow-insensitive** value-set analysis may record `x ∈ {0,7}` for the method and warn of a potential zero denominator. A **flow-sensitive** analysis records:

| Point | Fact About `x` | Meaning |
| --- | --- | --- |
| After `d1` | `x = 0` | `d1` is the active assignment |
| After `d2` | `x = 7` | `d2` overwrites `d1` |
| Before `u1` | `x = 7` | Denominator is non-zero |

**Note:** This illustrates how *a simple flow-insensitive analysis can lose information*. Not every flow-insensitive tool will necessarily warn; they may have dedicated techniques to recognize constants or assignment patterns.

### 3.1. Where Does the Cost Come From?

A flow-sensitive analyzer typically needs `IN/OUT` states for many blocks/statements, **joins** at branch merges, and iteration to a **fixed point** when loops exist. In a naive model, memory scales with **program points × state size**; propagation cost also depends on CFG edges and update counts.

Flow-insensitive analysis can store a single shared state for a whole method or program, reducing information locations, though it tends to merge overwritten values.

### 3.2. Flow-Sensitive Does Not Mean Path-Sensitive

Even when tracking statement order accurately, an analyzer can still **merge states after an `if`** and forget correlations between conditions. That belongs to **path sensitivity**, a different dimension from flow sensitivity.

## 4. Path Sensitivity: Keeping Correlation Across Branches

**Path-sensitive analysis** separates paths using conditional constraints. **Path-insensitive analysis** typically merges information when branches reconverge, potentially creating value combinations that cannot occur on any real run.

### 4.1. Example of NPE Warning from Correlation Loss

```java
static int guardedLength(boolean enabled) {
    String text = null;

    if (enabled) {
        text = "ready";
    }

    if (enabled) {
        return text.length();
    }
    return 0;
}
```

Assume `enabled` is not modified between the two `if`s. On the path entering `text.length()`, the second condition requires `enabled == true`; thus the first branch already assigned `"ready"` to `text`. **There is no NPE from `text == null`** at that call.

A flow-sensitive nullability analysis that does not retain correlation might do:

```text
After first if:
    text = MAYBE_NULL

At start of second if:
    without recording relation between text and enabled
    text remains MAYBE_NULL

At text.length():
    possible NPE warning
```

A path-sensitive analysis keeps them separate:

| Path | Path Condition | State of `text` | Reaches `length()`? |
| --- | --- | --- | --- |
| `P1` | `enabled == true` | `NON_NULL` | Yes, null-safe |
| `P2` | `enabled == false` | `NULL` | No, returns `0` |

In this model, `enabled == true ∧ enabled == false` is **infeasible**; path sensitivity or a sufficiently strong relational domain eliminates the spurious combination.

### 4.2. Cost: Path Count Can Grow Exponentially

With `n` independent Boolean conditions, each with two feasible branches, combinations can reach:

\[
N_{\text{paths}} = 2^n.
\]

| Independent Branches | Potential Combinations |
| ---: | ---: |
| 5 | 32 |
| 10 | 1,024 |
| 15 | 32,768 |
| 20 | 1,048,576 |

This is a **worst case**, not a claim that every 20-branch method spawns over a million states. Solvers can prune infeasible paths; state merging, path summarization, and depth budgets can cut state counts. Yet those techniques have their own costs or trade away some information.

### 4.3. Does Path Sensitivity Necessarily Require an SMT Solver?

**No.** A tool can store separate branch states using simple conditions (like `x != null`) for refinement without SMT. SAT/SMT solvers are helpful when checking complex formulas, numerical relations, or long paths, yet are not mandatory for every path-sensitive analysis.

When a solver returns `UNKNOWN` or exhausts its budget, a path must not be treated as `UNSAT` merely because the engine failed to find a witness.

## 5. Context Sensitivity: Same Method, Different Callers

**Context-sensitive analysis** distinguishes **calling contexts** when analyzing the same method. **Context-insensitive analysis** may use a single aggregated summary/state for multiple calls with very different inputs.

```java
static String chooseLabel(boolean useDefault) {
    return useDefault ? "guest" : null;
}

static int knownSafe() {
    String s = chooseLabel(true);  // C1
    return s.length();
}

static int knownUnsafe() {
    String s = chooseLabel(false); // C2
    return s.length();            // NPE if call completes normally
}
```

Under method semantics, `chooseLabel(true)` returns a non-null string, whereas `chooseLabel(false)` returns null. A coarse summary:

```text
chooseLabel(boolean):
    return = MAYBE_NULL
```

can cause the tool to **over-warn at `knownSafe`**, even though the warning at `knownUnsafe` is valid.

Context-sensitive analysis can maintain two sets of facts:

```text
Context C1:
    argument useDefault = true
    return = NON_NULL

Context C2:
    argument useDefault = false
    return = NULL
```

However, **context sensitivity is not the only way** to solve this: a **relational** summary like `useDefault == true ⇒ return != null` can be reused across contexts while remaining accurate. When choosing a method, ask *which dimension of information is actually lost*, rather than just looking at technique names.

### 5.1. Common Context Keys

| Strategy | Distinguishes Based On | Often Useful For |
| --- | --- | --- |
| Call-site sensitivity / `k`-CFA | Sequence of up to `k` prior call sites | Same function called from multiple places |
| Object sensitivity | Receiver or chain of receiver objects | Object-oriented Java apps with many instances |
| Type sensitivity | Receiver/context types | Pruning virtual targets when types help |
| Value/context specialization | Parameter conditions or properties | Calls with varying input contracts |

These approaches can be combined; names and implementations vary by analyzer.

### 5.2. Why Does Context Count Grow Quickly?

If each call level has up to `c` distinct call sites and sequences of length `k` are distinguished, potential context keys in the worst case can **grow exponentially in `c` to the power `k`** (an `O(c^k)` intuition, not a universal runtime formula).

Each context may carry its own input state, result, summary, call targets, and heap info. With many callers, the same method must be re-analyzed or stored in multiple versions.

**Limitation:** Separating by call site does not automatically split two executions of **the same call site** inside a loop; with recursion, context strings also require caps or abstraction mechanisms.

## 6. Object Sensitivity, Heap, and Aliases: Distinguishing Instances

In Java, data does not live only in local variables. A write `a.value = 3` can affect every reference aliasing `a`. If the analyzer collapses multiple instances into **one abstract object**, it can lose the distinction between them.

```java
final class Holder {
    String value;
    Holder(String value) { this.value = value; }
}

static Holder fresh(String text) {
    return new Holder(text); // Allocation site S1
}

static int check() {
    Holder safe = fresh("ok");
    Holder other = fresh(null);
    return safe.value.length();
}
```

Each call to `fresh` creates a new instance, so `safe.value` is `"ok"` and `length()` does not throw an NPE from a null receiver. Yet a heap analysis using only **allocation site S1** without context may produce:

```text
PT(safe)  = {H_S1}
PT(other) = {H_S1}

H_S1.value = MAYBE_NULL
```

The null fact from `other` merges with `safe`'s facts. An NPE warning at `safe.value.length()` can be a **false positive due to heap conflation**.

### 6.1. Precision-Raising Dimensions

- **Object sensitivity:** distinguishes certain calls/behaviors by receiver or receiver chain.
- **Context-sensitive allocation analysis:** creates distinct representatives for an allocation site across different calling contexts, when supported.
- **Recency abstraction:** separates the most recently allocated object from older objects at the same site under specific conditions.
- **Uniqueness/escape analysis:** proves an object is uniquely owned or unescaped to permit stronger updates.
- **Field sensitivity:** keeps separate properties for `H.value`, `H.id` instead of merging all fields.

**Distinction:** Object sensitivity and allocation-site heap sensitivity are related yet **not synonymous**. Merely toggling a context-sensitive mode may not separate every heap instance; inspect how the analyzer defines object keys and allocation-site abstractions.

### 6.2. Strong Update and Weak Update

If the tool proves a write affects **exactly one concrete location** (a singleton concrete object under required assumptions), it can perform a **strong update**, replacing old field facts with new ones. When `H_S1` represents **multiple instances**, writes typically require a **weak update**, retaining both old and new possibilities because not every instance is written.

```java
Holder a = fresh("A");
Holder b = fresh("B");
a.value = "C";
```

In concrete execution, `a.value == "C"` and `b.value == "B"`. If `a` and `b` point to the same abstract *summary object* `H_S1`, strongly overwriting `H_S1.value = "C"` could erase `b`'s real `"B"` value. A sound analysis must preserve all possibilities; that very requirement lowers precision and increases stored values.

## 7. Field Sensitivity: Distinguishing Fields of the Same Object

**Field-sensitive analysis** models each field such as `p.token`, `p.note` separately. **Field-insensitive analysis** may merge data from same-typed fields or the same heap region, depending on abstraction granularity.

```java
final class Record {
    String token;
    String note;
}

static int readToken() {
    Record r = new Record();
    r.token = "ready";
    r.note = null;
    return r.token.length();
}
```

At the call, `r.token != null` while `r.note == null`. An analysis separating the two fields can prove `length()` safe for that receiver. An overly coarse field-insensitive model may merge `null` from `note` into facts about `token`, emitting a spurious warning.

### 7.1. Field Sensitivity Does Not Solve Every Alias

Even when storing `H_S1.token` and `H_S1.note` separately, two distinct instances from the same site can still be merged. Field sensitivity prevents **contamination across fields**, not automatically **contamination across objects**.

### 7.2. Cost with Object Graphs

If the abstract heap has `H` objects and each object has `F` tracked fields, a field-sensitive representation can require roughly `H × F` entries (excluding points-to/reference graph overhead). Field-insensitive can be smaller, yet struggles to separate writes to different fields. This is only an illustration of **state space size**, not a complexity formula for every Java analyzer.

## 8. Value Domains: Simple or Relational Across Variables?

**Sensitivity** is not just splitting states by path or caller. The **expressiveness** of the abstract value domain also governs precision, even though it is a separate design axis from flow/context sensitivity.

### 8.1. Intervals Can Lose Correlation

```java
static boolean impossible(boolean first) {
    int x, y;
    if (first) {
        x = 0;
        y = 1;
    } else {
        x = 1;
        y = 2;
    }
    return y <= x;
}
```

At runtime, the two states at return are `(x=0,y=1)` and `(x=1,y=2)`. Both satisfy `y = x + 1`, so the method always returns `false`.

A **non-relational interval** domain joins the two branches into:

```text
x in [0, 1]
y in [1, 2]
```

It inadvertently permits the spurious state `(x=1,y=1)`, making `y <= x` appear feasible. A **difference-bound** domain can retain `y - x = 1` and rule out that spurious possibility. Yet relational domains must store and compute constraints **across multiple variables**, usually consuming more resources.

### 8.2. Comparing Expressiveness and Cost

| Abstract Domain | Retained Information | Typical Cost / Limits |
| --- | --- | --- |
| Signs, nullability | Small per-variable labels | Very compact; tracks no numeric relations |
| Intervals | Lower/upper bounds per variable | Compact, yet loses correlation |
| Congruences | Parity or residue classes | Useful for modulo; does not retain numeric bounds |
| Difference-bound (DBM) | `x_i - x_j ≤ c` | Matrix typically `O(v²)`; closure typically `O(v³)` |
| Octagons | `±x_i ± x_j ≤ c` | Adds sum/difference relations; higher cost |
| Convex polyhedra | Systems of linear inequalities | Flexible, yet very expensive operations in worst cases |

In the table, `v` is the number of variables included in the relational numerical domain. **A stronger linear-relational domain does not automatically handle taint, nullability, or `int` overflow semantics.** Choose domains according to the properties being checked.

## 9. Changing Sensitivity Can Alter Both the Call Graph and Data-Flow Path Count

Sensitivity dimensions are not wholly independent. A more accurate points-to analysis can yield **fewer virtual call targets**; the interprocedural engine then needs to analyze fewer spurious branches. Thus, raising sensitivity in **one component** can sometimes **reduce** cost or warnings in downstream components.

```java
interface Policy {
    String label();
}

final class SafePolicy implements Policy {
    public String label() { return "ok"; }
}

final class NullPolicy implements Policy {
    public String label() { return null; }
}

static int display(Policy policy) {
    return policy.label().length();
}
```

If the caller proves `policy` is `SafePolicy`, a call graph with accurate targets only needs to inspect `SafePolicy.label()` and avoids an NPE warning on a null return. An overly broad call graph may merge `NullPolicy.label()`, turning the virtual call's `return` into `MAYBE_NULL`.

If runtime can genuinely pass `NullPolicy`, keeping both targets is **right**; branches must not be deleted merely to lower warnings. The goal is eliminating **infeasible targets** per type/points-to evidence, not discarding inconvenient targets.

### Cost Does Not Always Grow Monotonically

Increasing precision can add states at one stage yet **prune** many unrealistic paths at another. Therefore, “higher sensitivity is costlier” is a **common trend and trade-off**, not a universal law across all programs and tools.

## 10. Summary Table of Analysis Dimensions and Consequences

| Dimension | Less Sensitive | More Sensitive | Source of Added Cost | Cases That Benefit |
| --- | --- | --- | --- | --- |
| **Flow** | Merges state regardless of order | Separates by CFG point | Storing `IN/OUT` and dataflow iteration | Overwritten variables, post-assignment checks |
| **Path** | Merges branches early | Retains separate conditions/paths | Path counts, states, solver | Pruning contradictory branches / spurious NPEs |
| **Context** | One shared summary | Distinguishes callers/call strings | Multiple summaries, states, caches | Methods returning results dependent on args/callers |
| **Object** | Merges by site/type | Distinguishes by receiver/context | More heap objects/contexts | Factories, polymorphism, aliases |
| **Field** | Merges field data | Separates each field | Number of abstract heap slots | Null/taint on specific fields |
| **Value domain** | Signs/intervals | Relational domains or formulas | Constraints, matrices, SMT | Inter-variable invariants |
| **Call graph** | Many spurious targets | Filters targets by type/points-to | Sharper target and heap analysis | Dynamic dispatch in Java |

Dimensions can be combined in many ways. For example, a **flow-sensitive, context-insensitive, field-sensitive** analyzer is entirely plausible; “sensitive” is not a global `true/false` flag.

## 11. Widening, Joins, and Analysis Budgets

An analysis configuration is not governed solely by initial sensitivity levels. During execution, tools must also merge branches, handle loops, and respect resource budgets.

### 11.1. Joins Lose Information

Suppose the left branch has `x = 2` and the right branch has `x = 5`. An interval domain joins them to `x ∈ [2,5]`, admitting `3` and `4` even though neither occurs there. A finite-set domain `{2,5}` preserves detail yet can grow large when encountering many values.

### 11.2. Widening Helps Convergence yet Can Lower Precision

```java
static int increment(int limit) {
    int x = 0;
    while (x < limit && x < 100) {
        x++;
    }
    return x;
}
```

In this snippet, `x` starts at 0 and increments only while below 100, so normal completion never overflows `int`. An interval analysis might take many steps stepping `[0,0]`, `[0,1]`, `[0,2]` ... per iteration. **Widening** can jump the bound quickly to abstract infinity; a refinement step (*narrowing*) or exploiting loop guards can recover useful bounds, depending on the algorithm.

Merely increasing path sensitivity does not eliminate losses from widening. If the engine sets a small iteration limit, the same domain can still yield coarser results under tighter budgets.

### 11.3. Timeouts and Path Cutting Can Affect Soundness

| Handling on Budget Exhaustion | Soundness Consequence |
| --- | --- |
| Return conservative **Unknown / top** state | May increase false positives yet preserves coverage if designed soundly |
| Retain summary “callee may have unknown effects” | Conservative regarding heap and return values |
| Explicitly state **“inconclusive”** | Honest about analysis limits |
| Silently drop unexplored paths and claim **“safe”** | Can cause false negatives with no proof basis |

Therefore, when comparing two configurations, inspect **timeouts, pruned/cut paths, exception edges, and library models**. A stronger configuration that fails to finish may produce worse reports than a simpler configuration that completes its scope.

## 12. Choosing Configurations by Property Under Check

The right starting point is not “turn on every sensitivity option,” but “what must this rule distinguish to prove a bug or eliminate a false warning?”.

| Check Question | Crucial Information | Which Sensitivity Might Help? |
| --- | --- | --- |
| Can a value overwritten before division still be 0? | Definition and use order | Flow sensitivity |
| Two `if`s use the same condition; is an NPE feasible? | Path correlation | Path sensitivity or condition-preserving domain |
| Does a helper return non-null when a flag is `true`? | Parameter–result relation | Relational summary or context sensitivity |
| Are two objects from one factory merged? | Instance identity and aliases | Context-sensitive allocation, recency, uniqueness |
| Does updating `record.note` affect `record.token`? | Field separation | Field sensitivity |
| Does `index < length` still hold after updates? | Inter-variable relations | Relational domains, invariants, path refinement |
| Does request data flow through helpers into SQL? | Source, propagation, sink, call graph | Interprocedural taint, API summaries, heap/alias |
| Does `close()` run even when throwing exceptions? | CFG exceptional edges, resource state | Flow/exception-sensitive resource analysis |

**API example:** A call `String.length()` is null-safe only if the receiver is non-null. To prove this, the tool needs **the value at the exact call site**; separating extra callers or objects helps only if information was lost along those axes.

### 12.1. Differences Between IDE, Build, and CI

| Context | Operational Goal | Usually Sensible Balance |
| --- | --- | --- |
| **IDE** | Fast feedback while typing/editing code | Local or per-method analyses, simple nullability, caching, and incremental updates |
| **Build** | Consistent checks before packaging/testing | Core rules enabled with full classpath and bytecode; reuse summaries |
| **CI / pull request** | Reduce change risk without slowing pipeline excessively | Diff-scoped analysis, prioritize new/high-severity bugs, record time/memory metrics |
| **Deep security scan** | Find complex interprocedural paths and aliases | Larger budget for taint, path/context, solver; disclose uncovered scope |

These are organizational strategies, **not claims** that a specific tool supports every mode. `mvn verify` and `gradlew check` run only the plugins/tasks actually configured; to change sensitivity, consult the options offered by your chosen analyzer.

## 13. Measuring Trade-offs Verifiably

To know whether a more sensitive setting is worth its cost, compare on **the same source code, same rules, same environment**, and same analysis inputs. A useful benchmark can track:

1. **Runtime:** total scan duration and core analysis time, accounting for warm/cold caches.
2. **Memory:** peak usage, number of stored states/contexts/summaries if reported.
3. **Warning counts:** broken down by rule and severity, not just totals.
4. **Warning quality:** sample and verify true positives/false positives with clear criteria.
5. **Missed bugs:** if a known-bug corpus exists, verify whether the setting catches them.
6. **Coverage:** methods, modules, paths, and call sites actually processed; timeouts and skips.
7. **Reproducibility:** run under identical versions, classpath, JVM, ruleset, and equivalent hardware/resources.

### 13.1. *Hypothetical* Benchmark Table Example

The following numbers are **strictly illustrative of how to evaluate**, not empirical measurements or figures from any product:

| Configuration | Time | Peak RAM | Warnings | Confirmed False Warnings in Sample |
| --- | ---: | ---: | ---: | ---: |
| A – flow-sensitive, coarse heap | 40 seconds | 0.8 GB | 120 | 30/50 |
| B – adds selective context-sensitive | 95 seconds | 1.5 GB | 90 | 15/50 |
| C – adds deep path-sensitive | 310 seconds | 3.8 GB | 75 | 10/50 |

If the 50-warning sample **was not sampled under the same methodology**, one should not conclude configuration C has an exact 20% false-positive rate across the entire project. Fewer warnings do not automatically prove C misses fewer bugs either. One must identify **which warnings disappeared**, why they disappeared, and which parts timed out.

### 13.2. A Sound A/B Experiment

1. Select several methods with verified warnings, including both real bugs and false positives.
2. Record code revision, classpath, analyzer version, and baseline settings.
3. Change **only one sensitivity dimension** or one intentional setting group.
4. Measure time, RAM, coverage, and compare warnings individually by location/evidence trace.
5. Check whether vanished warnings disappeared due to **pruning infeasible paths** or **omissions/timeouts**.
6. Expand project-wide only when precision gains on key rules outweigh operational cost.

In CI, scan results must be **reproducible**. A bug blocked today that vanishes tomorrow due to uncontrolled config drift undermines pipeline trust.

## 14. Ways to Cut Cost While Preserving Precision Where Needed

Analyzers rarely choose between “very coarse” and “very precise” across all code. Several hybrid strategies exist:

### 14.1. Demand-Driven Analysis

Deeply analyze only the code/relations needed for a **specific query**. When checking `result.length()`, the tool can work backward from `result`'s source and related assignments, instead of building full heap relations for the whole program.

Pros: shrinks work scope. Limits: if the query depends broadly on calls/heap, the explored slice can still grow large.

### 14.2. Incremental Analysis and Caching

When only part of the code changes, the analyzer can reuse summaries/CFGs/points-to for unaffected parts and recompute affected dependencies. This is especially helpful in IDEs and PR-based CI.

**Risk:** caches must be invalidated when classpath, types, callees, rule configs, or library models change; stale summaries can yield wrong results.

### 14.3. Selective Refinement and Counterexample-Guided Refinement

Run first with a coarse domain; when an important warning appears, inspect the **evidence path**. If the path is spurious due to a lost correlation, raise precision only at relevant points (add path predicates, separate objects, add numeric constraints).

One family of techniques is called **CEGAR** (*Counterexample-Guided Abstraction Refinement*): iterating between an abstract model and checking counterexamples to refine when a counterexample is spurious. CEGAR is no magic wand: it requires termination criteria, path-checking mechanisms, and cost bounds.

### 14.4. Summaries and Partitioning

- Use **method summaries** instead of re-analyzing full bodies at every caller.
- Partition heap/variable groups so relations are stored only for related variables.
- Use trustworthy library models and API contracts to avoid expanding unnecessary parts.
- Allow dropping abstraction levels under budget while keeping conservative states or reporting incompleteness.

### 14.5. Combining Fast Scanning with Deep Verification

A pipeline can operate as follows:

```mermaid
flowchart TD
    A["Fast scan: basic rules and dataflow"] --> B{"Important warning?"}
    B -->|No| C["Report results with scope and limits"]
    B -->|Yes| D["Trace source/bug path"]
    D --> E["Refine path/context/heap or query SMT"]
    E --> F{"Error path feasible in model?"}
    F -->|Yes| G["Prioritize verification and fix"]
    F -->|No| H["Record false positive or improve rule"]
    F -->|Unknown| I["Report insufficient evidence/timeout"]
```

The goal is **focusing resources on decision points**, not forcing every method in the project to pay the highest cost. If the tool supports reporting paths, preserve evidence so reviewers understand why warnings were promoted or demoted.

## 15. Common Misconceptions

| Claim | Problem | Accurate Understanding |
| --- | --- | --- |
| “Turning on every sensitivity guarantees zero false positives.” | Joins, widening, unmodeled APIs, solver unknowns remain. | Sensitivity eliminates **certain** sources of imprecision; evaluate per rule. |
| “Running longer means more sound.” | Soundness is a property of the model and algorithm, not duration. | Check semantic guarantees and how unanalyzed paths are handled. |
| “An abstract singleton points-to guarantees one instance.” | One allocation site can summarize many runtime objects. | Uniqueness/must-target is needed for strong updates. |
| “Context-sensitive automatically solves aliases.” | Multiple objects can still merge within the same context. | Check heap abstraction and call graph too. |
| “Path-sensitive requires SMT.” | Conditions can be tracked with simpler domains. | Solvers are just one technique to strengthen reasoning. |
| “Zero warnings after timeout means safe.” | Could be due to unhandled paths or dropped results. | Record unknown status, coverage, and budget. |
| “Fewer warnings prove higher quality.” | Warnings can drop due to lost coverage or disabled rules. | Compare verified true/false positives and missed bugs. |
| “Strong relational domains solve every Java issue.” | Does not automatically handle null, taint, heap, reflection, overflow. | Pick domains matching the property and language semantics. |

## 16. Practice Exercises and Answers

### Exercise 1. Recognizing Flow Sensitivity Benefits

```java
static int f() {
    int n = 0;
    n = 4;
    return 12 / n;
}
```

**Question:** At the division, what does a flow-sensitive analyzer know? Why might a model storing only a method-wide value set over-warn?

**Answer:** `n == 4` at the exact division point; there is no division-by-zero path. A flow-insensitive model like `n ∈ {0,4}` can keep `0` even though the second assignment always precedes `return`, producing a spurious error possibility.

### Exercise 2. Correlation Between Two `if`s

```java
static int size(boolean ok) {
    String s = null;
    if (ok) s = "A";
    if (ok) return s.length();
    return 0;
}
```

**Question:** Is an NPE warning at `s.length()` accurate or a potential false positive? What information must be preserved?

**Answer:** In the given code, there is no NPE from `s` being null at `length()`, because `ok == true` on the second branch forces the first branch to have assigned the string. An analysis whose join loses the `ok ↔ s` correlation may over-warn. Path sensitivity or a domain representing this relation rules out the spurious path.

### Exercise 3. Context Sensitivity and Relational Summaries

```java
static String label(boolean enabled) {
    return enabled ? "yes" : null;
}

static int caller() {
    return label(true).length();
}
```

**Question:** Why can summary `return=MAYBE_NULL` create a spurious warning? What are two improvement paths?

**Answer:** The summary merges `enabled == true` and `false` paths, losing information. One can (1) use context/value-sensitive analysis for `label(true)`; or (2) keep a relational summary `enabled ⇒ return != null`. Both deduce the caller's result is non-null.

### Exercise 4. Two Instances from the Same Allocation Site

```java
static Holder create(String s) {
    return new Holder(s);
}

Holder a = create("text");
Holder b = create(null);
```

**Question:** If `PT(a) = PT(b) = {H_S}`, can we assert `a == b` at runtime? What does the analysis need to avoid mixing their fields?

**Answer:** No. Two normal calls to `create` allocate two new instances; sharing an abstract representative only expresses **model-level may-alias**. Context-sensitive allocation, freshness/uniqueness, or an appropriate instance-splitting technique can be used; field sensitivity alone does not separate two objects from the same site.

### Exercise 5. Path Cost

A method has 12 independent Boolean conditions, each with two feasible branches. The analyzer splits paths on all 12 conditions.

**Question:** How many path combinations exist in the worst case? If capped after 100 paths and no bug is seen, has safety been proved?

**Answer:** `2^12 = 4096` combinations. Exploring 100 paths does not prove the remaining paths safe. One must know which paths were excluded via `UNSAT` proof, which were cut, the inspection scope, and how the engine reports `UNKNOWN`/budgets.

### Exercise 6. Choosing the Right Sensitivity Axis

A warning claims `order.note` can alter `order.token` because the analyzer merges facts of all fields on the same object. The system already separates callers well yet still over-warns.

**Question:** Which analysis dimension should be prioritized?

**Answer:** **Field sensitivity**, because the source of information loss is ambiguity between two fields. Increasing call-site context alone does not fix this kind of loss. If multiple instances from the same site still merge, check heap/object sensitivity as well.

### Exercise 7. Benchmark Numbers Alone Are Insufficient

Two configurations analyze the same project: A reports 100 warnings in 30 seconds; B reports 70 warnings in 120 seconds.

**Question:** Is this enough to conclude B is more accurate? What else must be measured?

**Answer:** No. B could have eliminated false positives, or it could have timed out, dropped rules, or missed paths. Keep rules and classpath constant; compare warnings individually, verify true/false positives, check known bugs, coverage, cut path counts, RAM, and reproducibility.

### Exercise 8. Raising Sensitivity While Saving Cost

A Java analyzer scanning an entire project is too slow with SMT enabled on every method. Basic NPE and dataflow rules run fast, and only a few warnings involve complex arithmetic branches.

**Question:** Propose a pipeline organization.

**Answer:** Run basic flow-sensitive/nullability scanning first; for critical warnings or hard-to-prove paths, trigger path refinement/SMT **selectively**. Use caching/summaries, set budgets, and clearly report `UNKNOWN` when incomplete. In CI, measure runtime and RAM, save evidence traces, and increase depth only on rules with verified benefit.

### Exercise 9. Soundness When Facing Unknown Calls

```java
static int afterPlugin(Box a, Plugin plugin) {
    int old = a.value;
    plugin.update(a);
    return a.value - old;
}
```

**Question:** Without code or a contract for `plugin.update`, can `a.value` be assumed unchanged to speed up analysis?

**Answer:** Unfounded. The plugin can write `a.value` through the reference, or throw an exception. A conservative model must retain possible effects on reachable heap (scope depending on alias/summary) or report insufficient information. Assuming `no-op` to save time can cause false negatives.

## 17. Summary

1. **Precision** is the ability to rule out spurious states; **soundness** is the ability to cover real behaviors according to the model. They are related yet not identical.
2. Flow, path, context, object, field, and value domains are **different dimensions**; each addresses a distinct type of information loss.
3. Raising sensitivity usually increases state counts, contexts, relations, and queries, incurring **CPU/RAM cost**. Yet occasionally it also prunes spurious paths or targets and reduces downstream work.
4. **Join** nodes, loops, widening, and budget caps can still degrade precision even when the domain or initial analysis is strong.
5. Do not evaluate configurations solely by **fewer warnings**; evaluate coverage, verified false positives/negatives, runtime, RAM, and timeouts.
6. Choose analysis granularity by **rule and target property**; combine fast scanning, summaries, caching, and on-demand refinement.
7. In real Java, data types, overflow, exceptions, heap/aliases, libraries, and dynamic calls determine the validity of conclusions.

**Conclusion:** A static analyzer can reason more accurately by keeping states separate across flow, paths, callers, objects, and fields, yet the price is usually extra computation and memory. The best configuration is not the one enabling every sensitivity, but the one that is **sound enough, detailed enough, and fast enough** to catch critical bugs, explain warnings reliably, and run predictably in IDEs, builds, and CI.
