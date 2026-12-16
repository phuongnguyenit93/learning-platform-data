# Why General Program Analysis Must Accept Approximations or Bounds

## 1. Core Question: Why Not Write an Analyzer That Is Always Right and Always Complete?

In a Java project, we want static analysis tools to answer questions like: "Can any input throw a `NullPointerException`?", "Are all array indices valid?", "Does untrusted data reach a dynamic SQL query?", or "Is there a non-terminating execution path?". Ideally, a tool would be **automatic, always terminating, never raise false alarms, and never miss a bug**. Yet for general programs, those demands cannot all be satisfied simultaneously for every non-trivial behavioral property.

Consequently, practical tools must make **deliberate trade-offs**: approximating reachable state sets, bounding path counts and analysis depth, using library contracts, or committing only to detect certain bug classes within a defined scope. The lesson **Why General Program Analysis Must Accept Approximations or Bounds** belongs to the **Guarantees and Limits** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Understanding these trade-offs helps interpret warnings from Java source and bytecode analyzers, evaluate false positives/false negatives, and use results when integrating tools into IDEs, builds, and CI.

**Objective:** After this lesson, you can explain the origins of theoretical and practical limits; distinguish *soundness*, *completeness*, and *precision* by goal; recognize over/under-approximations, unknown results, resource bounds, and how to assess the guarantee level of a report.

A high-level view:

```mermaid
flowchart TD
    A["Java program and property to check"] --> B{"Can every behavior be checked exactly?"}
    B -- "No in the general case" --> C["Choose model and scope"]
    C --> D["Over-approximate to prioritize not missing defects"]
    C --> E["Bounded exploration to prioritize bug evidence"]
    C --> F["Bounded analysis with unknown results"]
    D --> G["Warnings may be spurious"]
    E --> H["Other defects may remain unseen"]
    F --> I["Must state coverage and assumptions clearly"]
```

## 2. Theoretical Limit: The Halting Problem and General Behavioral Properties

### 2.1. The Halting Problem

For programming models expressive enough to represent general computation, there is no algorithm that can **always terminate and correctly decide** whether an arbitrary program on an arbitrary input halts. This is the classic undecidability result of the halting problem.

Imagine an analyzer that could, in finite time and without ever erring, determine **whether a specific buggy line is executed** for every general Java program. We could construct a program that executes that buggy line **only after an arbitrary computation finishes**. The analyzer would then indirectly decide whether that arbitrary computation halts — contradicting undecidability. This argument applies to program models with unbounded computation capacity in the theoretical sense; finite physical JVM resources or restricted program subclasses can make certain concrete problems decidable.

Illustration in Java-like pseudocode:

```java
static void target() {
    simulateArbitraryComputation(); // May halt or run forever
    String text = null;
    System.out.println(text.length()); // Reached only if prior computation terminates normally
}
```

`simulateArbitraryComputation()` is a **hypothetical function representing an arbitrary computation**, not a built-in Java call. Ignoring secondary failures like out-of-memory/exceptions and considering the standard stated model, deciding whether `text.length()` is reachable tells us whether the preceding computation terminates. Hence, no general rule can be expected to always decide reachability accurately for every line of code.

### 2.2. Not Every Question About Code Is Undecidable

The conclusion above does **not** mean every analysis is impossible. Many finite or bounded questions have exact algorithms:

- Checking Java syntax, name/type resolution per language rules, and compile-time reachability rules defined by Java.
- Checking whether a path exists from entry to a node in a **constructed finite CFG**, if asking purely about graph edge connectivity rather than actual runtime feasibility.
- Computing a finite bitset analysis such as **reaching definitions** on a known CFG via a worklist algorithm, under the semantics and scope of that bitset problem.
- Exhaustively checking a **clearly bounded finite state space**, such as unrolling loops up to `k` iterations in a sufficiently small model.

However, **"having traversed the entire CFG" is not synonymous with "having examined every Java run."** A CFG represents control-flow possibilities; branch conditions, heap state, side effects, loop counts, and runtime-loaded classes determine actual feasibility.

### 2.3. Properties and Scope Must Be Stated Explicitly

The phrase “the tool proved the code safe” is too broad. A more meaningful verification statement is: **"Across the modeled entry points, classes, libraries, and input assumptions, the analysis proved there is no dereference of a potentially `null` reference at locations covered by rule R."**

One cannot take a **nullness** result to infer the program has no **SQL injection**, no **data races**, no **native bugs**, or will **never hang**. Different properties require different models and types of proof.

## 3. Soundness, Completeness, and Precision Must Match the Question Asked

### 3.1. When the Goal Is Not Missing Possible Bugs

Suppose set `B` contains **all genuinely feasible bugs** of a defined class and scope; the tool reports set `R` of suspected locations/paths. Under a **may-analysis** (analyzing what *may* happen), we typically want:

```text
No missed bugs in scope:       B ⊆ R    (when compared by the same reporting unit)
No false alarms:               R ⊆ B
Neither misses nor false alarms: R = B
```

For practical comparison, the **unit** must match: `B` and `R` must both be defect sites, site–context pairs, or identically defined events; one must not directly compare a set of *execution paths* with a set of *warning messages*. If an over-approximate algorithm is sound for the target defect, it finds every defect possibility in the **model**, yet may also flag cases that do not occur: those are **false positives**.

### 3.2. “Sound” Can Be Used in Two Directions

In program analysis theory, **soundness** always accompanies a **guaranteed proposition**:

| Analysis Goal | Form of Sound Guarantee | Remaining Risk |
|---|---|---|
| **Proving safety** | When the analyzer concludes `SAFE`, the safety property holds within model scope. | Many safe cases may receive `UNKNOWN` or warnings because they could not be proven. |
| **Proving a bug via witness** | When the analyzer concludes `BUG` with a verified witness, the bug can genuinely occur. | Many other bugs may remain unfound. |
| **Over-approximate may-analysis** | Every reachable runtime state is covered by the abstract state. | May generate false alarms when approximation includes impossible states. |

In tool documentation, *sound* and *complete* are sometimes used under different conventions (e.g., sound bug reports vs. sound safety proofs). Therefore, **do not infer from the label alone that a tool “misses nothing” or “never falsely warns.”** Read the exact proposition the tool guarantees.

### 3.3. Practical Result Matrix

| Tool Result | Bug Actually Exists | No Bug Actually Exists |
|---|---|---|
| **Reports defect** | True positive | False positive |
| **Does not report defect** | False negative | True negative |

This table is meaningful only after defining **testing scope, defect type, configuration, and what counts as a report**. Many analyzers also produce **`UNKNOWN`/`INCOMPLETE`**; do not lump those into “does not report defect” and conclude true negative.

### 3.4. Precision Differs from Correctness

**Approximation precision** indicates how well an analyzer distinguishes different states. The interval `[0, 10]` is less precise than `{0, 2, 10}` if the other values cannot occur; yet it can still be a **sound over-approximation**. An algorithm picking a coarse domain is not necessarily **unsound**; it may simply produce more warnings. Conversely, an ultra-sharp model that drops a real path can be **unsound** for proving safety.

## 4. Two Core Strategies: Over-Approximation and Under-Approximation

### 4.1. Concrete State Set and Analysis Output

Let `Reach` be the set of states reachable in the modeled program. Because determining `Reach` exactly is usually intractable, a tool may compute an alternative representation:

```text
Over-approximation:   Reach ⊆ ApproxAbove
Under-approximation:  ApproxBelow ⊆ Reach

                         ApproxAbove
                       /             \
                 Reach (real)         spurious states
                       
                 ApproxBelow ⊆ Reach
```

This is a relation **on state sets**; not every analyzer stores concrete state sets explicitly. It may use intervals, nullness, bitsets, logic formulas, method summaries, or other abstract domains.

### 4.2. Over-Approximation

The goal is **not to lose any real state** within the analysis scope. If all real states are covered, and the approximation **does not intersect the error condition**, we can prove that bug does not occur within the model scope.

```text
Reach ⊆ ApproxAbove
ApproxAbove ∩ Bad = ∅
-----------------------
Reach ∩ Bad = ∅
```

If `ApproxAbove ∩ Bad` is **non-empty**, a bug does not necessarily exist: the intersection may lie solely in **spurious states** introduced by approximation. In that case, the warning should be read as *potential issue* or *not proved safe* depending on tool terminology, not proof of a failing execution.

### 4.3. Under-Approximation

The goal is to find **paths/evidence guaranteed to lie within real behavior**. For example, a tool discovers input `x = 0` reaching `100 / x`. If the input and path are confirmed on the program, that is proof of a real bug, even though other paths remain unexplored.

```text
VerifiedWitnesses ⊆ Reach
VerifiedWitnesses ∩ Bad ≠ ∅
--------------------------
Reach ∩ Bad ≠ ∅
```

However, **finding no witness** does not imply `Reach ∩ Bad = ∅`. Bounded exploration, fuzzing, or limited symbolic execution may leave defects unvisited. Even an `SAT` result from a symbolic model only proves **the model formula is satisfiable**; Java semantics and environmental assumptions must be validated before treating it as a real witness.

### 4.4. A System Can Combine Both

Modern analyzers can use **over-approximation** to quickly eliminate paths guaranteed safe, then use **symbolic execution, SMT, or testing** to find witnesses and verify warnings. If verification is inconclusive, the tool can retain `POTENTIAL` or `UNKNOWN`. That is not a contradiction: the techniques supply **different kinds of evidence**.

| Strategy | Supports Safety Conclusion? | Supports Bug Conclusion? |
|---|---|---|
| Sound over-approx, disjoint from `Bad` | Yes, within model scope | Intersecting `Bad` is only a possibility, insufficient as proof |
| Under-approx with real witness | Does not prove absence of all bugs | Yes, for the verified path and defect |
| Bounded exploration, states remaining | Cannot conclude global safety | May already have witnesses for some bugs |
| Exact analysis on finite model, fully explored | Yes, for that property and model | Yes, if a buggy path is found |

## 5. Why Approximation Produces False Positives: Java Example with Variable Correlation

Consider the method:

```java
static int readWhenEnabled(boolean enabled) {
    String text;
    int mode;

    if (enabled) {
        text = "ready";
        mode = 1;
    } else {
        text = null;
        mode = 0;
    }

    if (mode == 1) {
        return text.length();
    }
    return 0;
}
```

In every real run, if `mode == 1` then `enabled == true`, and `text` has been assigned `"ready"`. When `enabled == false`, `text == null` but `mode == 0`, so `text.length()` **never executes**.

An analyzer that **does not preserve correlation between the two variables** may join the two branches into:

```text
text = MaybeNull
mode = [0, 1]
```

When filtering by `mode == 1`, it narrows `mode = [1, 1]`, yet **does not automatically deduce `text != null`**. The combination `mode == 1 && text == null` lies inside the approximation yet **outside the real runtime state set** of the method. Therefore, an NPE warning at `text.length()` may be a **false positive**.

```mermaid
flowchart TD
    A["Entry: enabled unknown"] --> B{"enabled?"}
    B -- "true" --> C["text = NonNull; mode = 1"]
    B -- "false" --> D["text = Null; mode = 0"]
    C --> E["Join: text = MaybeNull; mode = [0,1]"]
    D --> E
    E --> F{"mode == 1?"}
    F -- "true, in coarse model" --> G["text.length(): may be warned"]
    F -- "false" --> H["return 0"]
```

The diagram shows the **coarse analyzer state**; it does not prove a real path to `text.length()` with `text == null` exists. Path-sensitive analysis, *trace partitioning*, or relational domains can preserve the constraint `mode == 1 ⇒ text != null`, thereby eliminating the warning. In return, the analysis must track more state.

### 5.1. Do Not Confuse False Positives with Dead Stores

```java
static int overwritten() {
    int x = 1;
    x = 2;
    return x;
}
```

In this example, `x = 1` **is executed**, yet the written value is overwritten before being used: this is a *dead store*, not an infeasible path. Analysis must identify the right **property**: liveness differs from reachability; a dead-store warning is not a false positive simply because the assignment still executes.

### 5.2. An Existing CFG Path Is Not Necessarily Feasible

```java
static void unreachableByCondition(int value) {
    if (value > 100) {
        if (value < 0) {
            System.out.println("impossible");
        }
    }
}
```

The basic CFG has two true edges leading to `println`, yet the path condition `value > 100 && value < 0` **cannot be satisfied** for the same `int` value. An analysis traversing only CFG edges may say the block is graph-reachable; a value-aware analysis can prove the path **infeasible**. Understanding both conclusion levels explains why one tool reports “unreachable condition” while another does not.

## 6. Abstract Interpretation: Bounding Value Domains for Tractability

Instead of retaining every concrete value, **abstract interpretation** uses an **abstract domain** to summarize them. For instance, an `int` variable is represented by an **interval**, and a reference by `Null`, `NonNull`, or `MaybeNull`.

### 6.1. Intervals Lose Precision in a Controlled Way

```java
static int choose(boolean flag) {
    int x = flag ? 2 : 8;
    return x;
}
```

The actual value of `x` belongs only to `{2, 8}`. After join, a simple interval domain represents `x ∈ [2, 8]`, **covering `5`** even though `5` cannot be returned. If `if (x == 5)` follows, this interval domain cannot by itself prove the branch infeasible. A discrete set domain `{2, 8}` is more precise yet can consume far more memory and processing cost on large programs.

Abstract domain operations must preserve over-approximation. For example, over **mathematical integers**:

```text
[1, 3] ⊔ [8, 10] = [1, 10]
[0, 10] ∩ [4, 20] = [4, 10]
```

`⊔` is the **join** operation enclosing two value sets. When filtering by a condition, intersection can **narrow** the state. Using a cheaper domain typically loses more inter-variable correlations; using a more sophisticated domain does not guarantee effectiveness for every bug type.

### 6.2. Java `int` Is Not Unbounded Mathematical Integers

```java
static boolean grows(int x) {
    return x + 1 > x;
}
```

If `x` is treated as a mathematical integer, the comparison is always true. Yet for `x == Integer.MAX_VALUE`, Java `int` addition overflows to `Integer.MIN_VALUE` and the expression returns `false`. A model **wrong about overflow** may wrongly prune the `false` branch, causing **missed bugs**, even when operations over the abstract domain look exact.

Therefore, soundness must consider **real Java/JVM semantics**: integer width, casts, division operators, null, evaluation order, exceptions, and relevant runtime characteristics. One cannot take a proof over unbounded integers and automatically extend conclusions to all Java `int` expressions.

### 6.3. From Loops to Fixed Points

```java
static int countUp(int limit) {
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

To analyze all loop iterations, a tool typically solves data-flow equations on the CFG via a **worklist**: take node input state, apply transfer function, join states from predecessors, re-enqueue successor nodes if the result changes. It stops when updates **no longer change the result** in the chosen domain.

Over mathematical integer intervals, chains can grow like `[0,0]`, `[0,1]`, `[0,2]`, ... with no finite stopping point unless bounded. **Widening** relaxes the approximation to force convergence, e.g., under an illustrative rule:

```text
Before widening: [0,0]
After one step:  [0,1]
Widening:        [0,+∞]  // upper bound unknown in abstract domain
```

`+∞` is a symbol of the abstract representation, **not a Java `int` value**. *Narrowing* can help tighten the approximation somewhat after widening. Using widening does not mean the result is the most precise state set; it prioritizes reaching a stable result without dropping real possibilities when properly designed.

### 6.4. Convergence Does Not Prove Absence of All Bugs

A worklist algorithm can reach a **fixed point** of a very coarse abstract domain. For instance, `text = MaybeNull` stops changing yet remains insufficient to decide whether a dereference on a specific path is safe. **Converged** means solved stably within **the model and domain used**, not having achieved complete knowledge of runtime behavior.

## 7. Practical Costs: Path Explosion and Solver Difficulty

### 7.1. Path Count Can Grow Exponentially

```java
static int score(boolean a, boolean b, boolean c) {
    int result = 0;
    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;
    return result;
}
```

Three independent conditions create eight path combinations if every choice is kept separate. In general, with `k` independent boolean conditions where both edges are feasible, combinations can reach **`2^k`**. Twenty such branches have up to **1,048,576** combinations. Loops, recursion, exceptions, polymorphic dispatch, and heap data increase state counts further.

This is why **total path sensitivity** can be very expensive. A tool must choose between keeping many states (reducing false alarms) and merging/bounding them (faster, yet potentially losing information).

### 7.2. SMT Is Not a Magic Wand Solving Every Query in Fixed Time

A **SAT/SMT** solver can check the feasibility of path conditions. Yet formulas over bit-vectors, arrays, strings, multiplication, symbolic heaps, and combined theories vary in difficulty. Some queries with very few lines still take long; some long queries simplify quickly. A solver can return `SAT`, `UNSAT`, or **`UNKNOWN`/timeout** (depending on solver and theory).

| Result | True Meaning | Must Not Be Inferred |
| --- | --- | --- |
| `SAT` | Formula in the model has a solution; candidate model/witness obtainable. | Does not automatically prove a real JVM execution path if the model is incomplete. |
| `UNSAT` | Formula has no solution in the model. | Does not imply all other paths are safe. |
| `UNKNOWN` | Satisfiability could not be classified. | Must not be arbitrarily treated as `UNSAT` or `SAT`. |
| Global timeout | Search did not finish within budget. | Must not be interpreted as having explored all behaviors. |

Different tools may handle `UNKNOWN` differently: continue with conservative approximation, drop the path, or report incomplete analysis. That **policy** determines false positive/false negative risk, not merely the name symbolic execution.

### 7.3. Understanding Coverage Numbers Correctly

**Statement coverage** shows which statements/nodes were visited within the measured scope; **branch coverage** measures branch edges/decisions; **path coverage** concerns choice sequences, usually finitely defined only with path bounds. A tool may report 100% statement coverage while still failing to test rare bug-triggering state combinations. For unbounded loops, one should not describe “100% of paths checked” without an alternative proof/summary replacing path enumeration.

## 8. Resource Limits: A Bounded Result Is Not Always a Complete Proof

Tools must allocate time, memory, and solver capacity. A **budget** can bound various quantities:

| Limit | Typical Meaning | Scenarios That May Be Missed |
|---|---|---|
| **Wall-clock timeout** | Stop analysis after a duration. | Any states still queued at cutoff. |
| **Loop unrolling** | Unroll loop body at most `k` times per path. | Bugs occurring only at iteration `k+1` or deeper. |
| **Path/step depth** | Stop expansion after a number of branches, instructions, or CFG steps. | Bugs lying after long chains of conditions. |
| **Call depth** | Bound call depth, including recursive calls. | Bugs in unvisited callees or deep recursion. |
| **State count** | Limit distinct states stored/explored. | Lower-priority branches skipped. |
| **Solver timeout** | Limit time for a single SAT/SMT query. | Paths left undecided between SAT and UNSAT. |
| **Memory budget** | Limit expressions/heap/path history retained. | States must be merged or exploration stopped early. |
| **Interprocedural budget** | Limit call contexts, targets, or analyzed methods. | Data flows across long call chains or complex polymorphism. |

Parameter names and counting units lack a universal standard. `depth=10` could mean ten bytecode instructions, ten CFG edges, ten branch conditions, or ten loop unrollings — **depending on the tool**. Do not assume one configuration number means the same thing across analyzers.

### 8.1. A Real Bug Appearing Only on the Ninth Iteration

```java
static void check(int[] data) {
    if (data == null || data.length < 9) {
        return;
    }

    for (int i = 0; i < data.length; i++) {
        if (i == 8 && data[i] == 0) {
            System.out.println(100 / data[i]);
        }
    }
}
```

The input `new int[9]` creates a nine-element array, defaulting all to `0`. Execution goes through `i = 0,1,...,8`; at `i = 8`, the condition holds and division throws `ArithmeticException`. If an analyzer **only unrolls eight loop body iterations**, from `i = 0` to `i = 7`, and lacks a sufficiently strong loop invariant/summary, it can **miss the real bug**. The tool's silence then does not mean the buggy path is `UNSAT`.

| Loop Body Iterations Explored | `i` Values Examined | Buggy Line Reached? |
| ---: | --- | --- |
| 1 | `0` | Not yet |
| 4 | `0..3` | Not yet |
| 8 | `0..7` | Not yet |
| 9 | `0..8` | Opportunity to check the bug, if other limits allow |

An analyzer with invariant inference or interval analysis coupled with symbolic execution **can** find the bug without unrolling each iteration individually. Thus, budget alone is not a complete measure of tool capability; inspect **how loops are handled**.

### 8.2. Difference Between Stopping Upon Completion and Stopping Due to Budget Exhaustion

```text
Case A: worklist = empty, all constraints in the model have stabilized
Case B: worklist still has 2,000 states, global timeout

Case A: converged / finished computation under the model and algorithm
Case B: incomplete, remaining states must not be assumed safe
```

Even **Case A** only guarantees properties supported by the model and domain; an empty worklist under a coarse approximation does not mean all security bugs are proven absent. **Case B** must carry *partial/unknown/incomplete* status; it must not be silently turned into “passed/no defects” when the workflow requires complete evidence.

### 8.3. Proofs Within Bounded Scope Remain Useful

Suppose a tool proves no division-by-`0` error occurs across **all paths with at most 10 loop iterations** in a method. That is a potentially valuable conclusion for scope **`k <= 10`**, though not a proof for arbitrary iteration counts. If the application has a contract of **array length at most 10**, and that contract is thoroughly validated in the model, the bounded conclusion may suffice for the real problem. The scope constraint is a **precondition** that must be stated explicitly, not a condition to hide.

## 9. Java/JVM Model Boundaries: Missing Information Does Not Mean No Behavior

### 9.1. Reflection, Dynamic Class Loading, and Runtime-Discovered Code

```java
static Object create(String name) throws ReflectiveOperationException {
    return Class.forName(name).getDeclaredConstructor().newInstance();
}
```

When `name` is known only at runtime, the analyzer cannot reliably enumerate the full target class set. **Custom `ClassLoader`s**, `ServiceLoader`, plugin JARs, or dependency injection configs can cause code outside the classes supplied to the analysis to execute.

With a **closed-world** analysis, the tool may assume all relevant classes are already known. If actual runtime loads out-of-scope plugins, safety conclusions built on that assumption **do not apply to the whole deployment**. An open-world or *unknown target* model can be more conservative yet also generates more candidate paths and warnings.

### 9.2. Java Native/JNI and Code Outside Bytecode

```java
class Session {
    String token = "ready";
}

class Bridge {
    static native void update(Session session);

    static int length(Session session) {
        if (session == null || session.token == null) {
            return 0;
        }
        update(session);
        return session.token.length();
    }
}
```

If the native implementation can set `session.token = null` via JNI, the final `length()` call can throw NPE. A model treating `update` as a **no-op** will miss the buggy path. Conversely, a conservative model assuming native code can modify many fields will retain the NPE possibility even if the actual implementation never touches `token`, leading to possible false alarms.

**Do not infer from a `native` signature that the function has no side effects.** Via JNI, native code can manipulate Java objects, call back into Java, perform I/O, or modify state outside the JVM. Java bytecode analysis does not inherently see the C/C++ body of the call. A credible **method summary** can help, but must correspond to the library version and scope it describes.

### 9.3. Polymorphic Calls and Missing Classpath

```java
interface Source {
    String read();
}

static int measure(Source source) {
    return source.read().length();
}
```

If `source == null`, dereferencing at `source.read()` throws NPE. If `source` is non-`null`, safety of `length()` also depends on whether the `read()` implementation can return `null`. A call graph containing only one `NonNull`-returning implementation may **miss** another implementation returning `null`, if the second is present at runtime.

Conversely, if the tool retains every possible implementation on the classpath while deployment only permits a single target, it may over-warn. **Interprocedural analysis** must balance call-graph conservatism with evidence about receivers, entry points, and deployment configuration.

### 9.4. Library Models, Exceptions, and Side Effects

```java
static int safeAfterCheck(String input) {
    String checked = java.util.Objects.requireNonNull(input);
    return checked.length();
}
```

On the normal continuation path after `Objects.requireNonNull`, `checked` is non-`null`; if `input == null`, the call already threw an exception. An analyzer with an accurate library model can rule out NPE at `checked.length()`. An analyzer unaware of `requireNonNull`'s contract may warn falsely.

Yet one should not generalize that every call of the same signature returns non-`null`. For arbitrary libraries, framework code, or native code, information on **nullness, heap mutation, exceptions, and callbacks** can be a severe source of imprecision.

## 10. Multi-Threading and Environment: Real Behavior Exceeds a Single Sequential CFG

An analysis examining only **one sequential thread** may rely on invariants that fail when state is shared. For example:

```java
class SharedState {
    volatile String current = "ready";

    int length() {
        if (current != null) {
            return current.length();
        }
        return 0;
    }

    void clear() {
        current = null;
    }
}
```

In this code, the two reads of `current` are two reads of a **`volatile` field**, and another thread can call `clear()` **between the two reads**. The first read sees `"ready"`, so the condition passes; the second read sees `null`, and `current.length()` throws NPE. `volatile` provides visibility/memory-ordering guarantees, yet **does not turn a check-then-use sequence into an atomic operation**.

One way to eliminate the race window in this example is to read a **snapshot** into a local variable:

```java
int length() {
    String snapshot = current;
    return snapshot == null ? 0 : snapshot.length();
}
```

With the local variable `snapshot`, another thread can modify the `current` field, but cannot alter the reference value already copied into the local. Because `String` objects are immutable, calling `length` on the non-`null` snapshot is NPE-safe in this example. This fix **does not automatically solve all concurrency issues** involving other mutable fields or multi-variable invariants.

Models using only intraprocedural CFGs without modeling thread interleavings can miss races or make overly strong nullness conclusions. Conversely, detailed concurrency analysis must consider many interleavings and memory orderings, creating further **state explosion**. Guarantees about concurrency require explicitly stating assumptions such as the thread model, synchronization, and external interactions.

## 11. Security Analysis: Limits of the Source–Sink Model

Consider an SQL query receiving input data:

```java
import java.sql.SQLException;
import java.sql.Statement;

static void unsafeFind(Statement statement, String userInput)
        throws SQLException {
    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

If `userInput` comes from an **untrusted source**, directly concatenating the value into SQL creates an **SQL injection** risk. A taint analysis tool needs to know what constitutes a source, how data is propagated/assigned, where sinks lie, and whether paths to sinks **are feasible**.

### 11.1. False Negatives from Missing Sources, Sinks, or Call Edges

A tool may fail to report if it:

- Does not recognize `userInput` obtained from network, file, or less-trusted APIs as a **source**.
- Does not model `Statement.executeQuery` as a sink or fails to track string concatenation.
- Encounters **reflection, callbacks, native calls, or polymorphic dispatch** leaving missing edges in the call graph.
- Cuts paths due to depth/time limits without reporting unexamined portions.

Then `0 security findings` does not prove no path to a sink exists; it may reflect **an overly narrow rule or model**.

### 11.2. False Positives from Infeasible Data Paths

```java
static void guardedFind(Statement statement, String userInput, int role)
        throws SQLException {
    if (role <= 0) {
        return;
    }
    if (role < 0) {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + userInput + "'");
    }
}
```

The path to `executeQuery` requires `role > 0 && role < 0`, so it is **infeasible**. A detector relying solely on the presence of a source and sink without checking path conditions may over-warn. However, one should not leave concatenated SQL patterns around as a safety measure: if branch conditions change in the future, the code can become exploitable. Analysis guarantees always apply to the **current code version and current model**.

### 11.3. Fixing at the Root of Risk

With JDBC, comparison values should be passed into a **parameterized query**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

static void safeFind(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement query = connection.prepareStatement(sql)) {
        query.setString(1, userInput);
        try (ResultSet rows = query.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

This pattern separates SQL structure from **data values**. Even so, a security analyzer still requires an appropriate API model to understand `PreparedStatement`. **No NPEs, valid input length, or `null`-checked input does not automatically guarantee absence of SQL injection.**

## 12. How Should `SAFE`, `BUG`, and `UNKNOWN` Results Be Interpreted?

Not every analyzer uses these exact three terms, yet a cautious reasoning rule **separates safety evidence, defect evidence, and inconclusive cases**:

| Result Form | Required Evidence | Reasonable Claim | Unreasonable Claim |
| --- | --- | --- | --- |
| **Proven safe within model scope** | Guaranteed and completed analysis where all over-approximated states exclude the error condition; or equivalent proof | “No defects of class X within scope and assumptions Y.” | “The application has no bugs of any kind.” |
| **Confirmed defect** | Path and input/condition triggering the bug, verified on the accurate model or runtime environment | “Defect X is feasible along path P.” | “Every input triggers defect X.” |
| **Potential defect** | Over-approximation allows intersection with error condition, without verified witness | “Defect X cannot be ruled out; investigation needed.” | “A failing run definitely exists.” |
| **Unknown / incomplete** | Timeout, truncated paths, solver `UNKNOWN`, missing dependencies, or unsupported semantics | “Inconclusive in region Z.” | “No bugs because the tool did not warn.” |

### 12.1. Distinguishing “Proven Bug-Free” from “No Bugs Found Yet”

For example, if an analyzer only **tests 100 inputs** and none throws NPE, it only has evidence that **100 specific runs** did not throw NPE. If an analyzer proves `ref = NonNull` on **every feasible path to the dereference** in a sound over-approximate model, that is a stronger kind of evidence.

Even the latter conclusion must specify **examined entry points, classpath scope, behavior of bodyless libraries, concurrency rules, and heap model**. If assumptions fail in deployment, the proof scope may not cover production behavior.

### 12.2. A Good Scan Report Should Surface Unverified Parts

Illustrative **synthesized** sample output, not real output from a specific tool:

```text
Target: BillingService.processOrder
Rule: NULL_DEREFERENCE
Status: INCOMPLETE

Explored abstract states: 15,420
States pruned by proved UNSAT constraints: 1,080
Paths cut by loop bound: 76
Calls with missing bodies or summaries: 3
SMT queries returning UNKNOWN: 4
Confirmed bugs with witnesses: 1
Potential warnings: 2
```

This information shows the analysis **found at least one confirmed defect** yet **did not finish checking everything** due to truncated paths or unmodeled calls. `INCOMPLETE` does not invalidate confirmed defect witnesses; it only limits what “no bugs seen” means on other paths.

### 12.3. Caution with the Term “Proof” in Tools

A proof may rely on **preconditions** such as `0 <= index < array.length`, `@NonNull` contracts, loop invariants, or a single-threaded model. One must check whether **preconditions were proven from code or merely assumed by the user**. For example, if an API's `@NonNull` annotation is not actually enforced at runtime, an analyzer trusting the annotation may drop `null` paths that the program can still receive.

Thus, **conditional guarantees** must be expressed with those exact conditions. There is no “sound for all Java” claim simply because a report contains the word *proof*.

## 13. Choosing Trade-Offs Suited to IDEs, Builds, and CI

### 13.1. Different Operational Goals

| Environment | Practical Priority | Acceptable Trade-Offs If Disclosed |
| --- | --- | --- |
| **IDE** | Fast feedback, helpful warnings at edited lines | Short budget, incremental analysis, whole project not yet checked. |
| **Local build** | Catch bugs before creating artifacts | Runs more rules than IDE, yet still time-bounded. |
| **Pull request CI** | Block a high-risk issue set, keep turnaround predictable | Clear rule/budget config, may use baselines and changed-file scope. |
| **Periodic deep scan** | Find deep bugs and evaluate more paths/entry points | High CPU/memory cost, may run extra interprocedural analysis or witness verification. |

These are **workflow recommendations**, not default capabilities of every product. Some analyzers only support whole-project analysis, some lack interprocedural taint paths, and some do not report explored state counts. Choose tools based on **rules to check and verifiable guarantee statements**.

### 13.2. Do Not Turn Unknown Results into Passing Results

In CI, at least three logical states can exist:

```text
PROVED_PASS     : a property was proven within the stated scope
CONFIRMED_FAIL  : defect exists matching pipeline-blocking criteria
INCOMPLETE      : cannot decide or analysis did not complete
```

How these map to exit codes or job statuses depends on the tool and team policy. The key is to **record `INCOMPLETE` separately**, not silently fold it into `PROVED_PASS`. If productivity demands letting a pipeline continue when a rule times out, explicitly state that the result **provides no safety evidence** for the unchecked portion.

### 13.3. Adjusting Configuration Based on Root Causes

When a scan is slow or over-warns, identify the root cause before tweaking settings:

1. **Many false positives after join:** check if the domain loses correlation; increase path sensitivity for the relevant region or add reliable contracts.
2. **Many states cut by loop bound:** use invariants, summaries, or targeted loop bound increases.
3. **SMT timeouts:** inspect formula complexity and operation modeling, rather than blindly raising loop depth.
4. **Missing call targets:** fix classpath/module path, providers, framework models, or native summaries before increasing scan time.
5. **Many warnings from unknown calls:** verify side effects; add accurate summaries instead of falsely declaring “no side effects.”
6. **Security warnings lacking evidence:** check sources/sinks, path conditions, and reproducibility; do not suppress the whole rule just to clean up the report.

Change **one group of configuration variables at a time** to compare effects: confirmed bugs, potential results, timeouts, truncated states, time, and memory. Raising all limits at once can cause the analysis to get stuck longer on one hard path without improving coverage of the target area.

### 13.4. Recording Conditions to Reproduce Results

To compare two analysis runs, retain **commit/source version**, JDK version, classpath/module path, analyzer and rule versions, entry points, build type, budgets/timeouts, annotations/contracts, framework config, native library versions, and relevant environment assumptions. Two runs on identical code with different dependencies or JDKs can produce **different call graphs and results**.

## 14. Case Study: Two Analyzers Produce Different Results

Suppose both inspect the same Java snippet:

```java
static int evaluate(boolean accepted) {
    String message;
    int state;

    if (accepted) {
        message = "ok";
        state = 1;
    } else {
        message = null;
        state = 0;
    }

    if (state == 1) {
        return message.length();
    }
    return 0;
}
```

**Analyzer A** tracks each variable independently where the two branches join: `message = MaybeNull`, `state ∈ [0,1]`. It reports *possible null dereference* at `message.length()`. **Analyzer B** preserves the relation `state == 1 ⇒ message = "ok"`, so it does not warn.

### 14.1. Concrete Path Reasoning Before Grading Tools

| Path | `accepted` | `message` | `state` | Enters `message.length()`? |
| --- | --- | --- | --- | --- |
| A1 | `true` | `"ok"` | `1` | Yes, receiver is non-`null`. |
| A2 | `false` | `null` | `0` | No, because `state != 1`. |

No path in this code satisfies `state == 1 && message == null`. Without external calls/effects and with variables assigned only as above, A's warning is a **false positive**. B had sufficient precision to prune the spurious path there.

However, from one example **one cannot conclude B never misses bugs**. B might have depth bounds, lack native models, skip certain rules, or have implementation bugs. Similarly, A over-warning here **does not prove** A is useless: a simpler over-approximate analysis sometimes runs faster and catches risks another analysis misses due to scope limits.

### 14.2. Modifying the Code to Test Trade-offs

Add an assignment after the two branches:

```java
if (state == 1) {
    message = null;
    return message.length(); // Real NPE when accepted == true
}
```

In this new variant, the `accepted == true` path sets `state == 1`, then **explicitly assigns `message = null`** right before `length()`. Whether path-sensitive or not, an analyzer must **update state after an assignment** to avoid missing NPE. If B clings to the old conclusion “message is always NonNull when state==1” and fails to update transfer, that is a **modeling/implementation bug**, not a benefit of path sensitivity.

### 14.3. What If Analyzer C Reports `UNKNOWN`?

Suppose C uses symbolic execution yet hits its **path budget** before handling the `accepted == true` branch. C reports `UNKNOWN` or `INCOMPLETE`. This result is equivalent to neither A (warning of a possible defect) nor B (finding no defect), and provides **no basis to judge whether B is right or wrong** on paths C did not explore. Serious evaluation examines evidence types and scope rather than merely counting warnings.

## 15. Checklist Before Trusting a Static Analysis Conclusion

| Question | Why It Matters |
| --- | --- |
| What specific property is being proven or warned about? | Do not equate NPE with security, concurrency, or termination. |
| Are closed-world, single-threaded, or valid-input assumptions made? | Conclusions only hold when the corresponding assumptions hold. |
| Does the tool use over-approximation, under-approximation, or both? | Determines whether safety or defect existence can be inferred from outputs. |
| Is `SAFE` a proof or merely zero findings? | The two phrases carry different evidential strength. |
| Is there a real witness for `BUG`? | Distinguishes reproducible defects from warnings caused by spurious states. |
| Are there `UNKNOWN`s, timeouts, depth/state limits, or truncated paths? | Unexamined regions cannot automatically be assumed safe. |
| Are dependencies, dynamic classes, and native summaries complete? | Incomplete call graphs can miss buggy paths. |
| Are Java operators, overflow, and exceptions modeled accurately? | Wrong reasoning can falsely prune feasible paths. |
| Were data paths or branch conditions lost at joins? | A common source of false positives in over-approximate analyses. |
| Were results verified on the exact built/deployed version? | Ensures conclusions apply to the real program. |

## 16. Mini Experiment: Real Bug and Spurious Approximated State

The program below contains two cases: a read completely safe on every path in the function, and a genuinely reproducible defect. You can compile it yourself to observe the difference between **path reasoning** and **a concrete run**.

```java
public class ApproximationDemo {
    static int correlated(boolean enabled) {
        String text;
        int status;

        if (enabled) {
            text = "ok";
            status = 1;
        } else {
            text = null;
            status = 0;
        }

        if (status == 1) {
            return text.length();
        }
        return 0;
    }

    static int reallyUnsafe(boolean enabled) {
        String text = "ok";
        if (enabled) {
            text = null;
        }
        return text.length();
    }

    public static void main(String[] args) {
        System.out.println(correlated(true));  // 2
        System.out.println(correlated(false)); // 0

        try {
            System.out.println(reallyUnsafe(true));
        } catch (NullPointerException ex) {
            System.out.println("Caught NullPointerException");
        }
    }
}
```

Save as `ApproximationDemo.java` and run in a dedicated scratch directory:

```bash
javac ApproximationDemo.java
java ApproximationDemo
```

Expected output:

```text
2
0
Caught NullPointerException
```

**Explanation:** `correlated` has two paths, neither combining `status == 1` with `text == null` at the dereference; an NPE warning from independent joining would be a false positive. `reallyUnsafe(true)` sets `text = null` and then calls `text.length()`, providing a concrete witness proving the bug.

Running a few inputs **does not prove general safety** for methods with infinitely many input states. In `correlated`, there is only a `boolean` parameter and no external data dependency, so both cases are easily covered; that is a property of this finite example, not a guarantee repeatable for arbitrary large Java programs.

## 17. Comprehension Exercises

Answer based on property, scope, and evidence type. Do not equate “may have a bug” with “has a bug.”

### Exercise 1 — What Does Undecidability Mean?

Someone argues: “Because the halting problem is undecidable, tools cannot accurately check any Java code.” Is this conclusion true or false? Name at least two subproblems that can be solved accurately within defined scope.

### Exercise 2 — Over-Approximation and False Positives

Suppose the true value set of `x` is `{1, 5}` yet the interval domain describes `x ∈ [1, 5]`. Is branch `if (x == 3)` actually feasible? Why might a simple interval analyzer fail to eliminate that branch after a join?

### Exercise 3 — A Safety Result from an Over-Approximate Domain

Suppose all real runtime states are covered by abstract state `x ∈ [1, 10]`, arithmetic is modeled accurately, and the error condition is `x == 0`. Can we conclude that error never occurs? How far does the conclusion apply?

### Exercise 4 — Bounded Exploration and Proving a Bug

A symbolic executor finds a real input `denominator = 0`, confirming `return 100 / denominator` throws `ArithmeticException`. It has not checked the remaining 80% of paths. What can be asserted? What can be asserted about the unchecked paths?

### Exercise 5 — `int` Overflow and Model Soundness

```java
static boolean test(int value) {
    return value + 1 > value;
}
```

If a solver uses mathematical integers and concludes `test` never returns `false`, is that conclusion true on Java? Give a counterexample value.

### Exercise 6 — Misses Due to Finite Loop Unrolling

```java
static void scan(int[] a) {
    if (a == null || a.length < 9) return;
    for (int i = 0; i < a.length; i++) {
        if (i == 8 && a[i] == 0) {
            System.out.println(1 / a[i]);
        }
    }
}
```

Assuming the analyzer only unrolls eight loop body iterations, has no substitute invariant, and faces no other limits, is it guaranteed to detect the bug? Name a concrete bug-triggering input.

### Exercise 7 — `UNKNOWN` Differs from `UNSAT`

The solver returns `UNSAT` for `x > 10 && x < 0`, yet returns `UNKNOWN` due to timeout for another path containing array constraints. Can both paths be pruned and safety concluded? Why?

### Exercise 8 — Native Calls Can Break Nullness Conclusions

```java
class Record {
    String value = "ok";
}

static native void modify(Record r);

static int size(Record r) {
    if (r == null || r.value == null) return 0;
    modify(r);
    return r.value.length();
}
```

An analyzer treats `modify` as a no-op and concludes the final call is safe. What assumption needs verification? If native code can mutate fields, how can the conclusion fail?

### Exercise 9 — Multi-Threading and Two Field Reads

```java
class Shared {
    volatile String name = "ok";

    int length() {
        if (name != null) return name.length();
        return 0;
    }
}
```

Another thread can assign `name = null` between the two reads. Does `volatile` make check-then-read atomic? What simple fix prevents NPE from the mutated reference?

### Exercise 10 — CI Reports “0 findings” Yet Has Timeouts

A CI run reports zero bugs found while also logging `INCOMPLETE: 58 paths truncated, 6 SMT UNKNOWN`. Can one state “code proven bug-free”? Propose a more accurate status phrasing.

### Exercise 11 — Two Different Warnings Can Both Be Useful

Analyzer A reports NPE in `readWhenEnabled` (Section 5) due to lost correlation. Analyzer B does not report it thanks to path-sensitive analysis, yet B tracks at most 20 branches before stopping. Why can't we conclude B is better than A on **all** methods based on this single example?

### Exercise 12 — Is One Security Rule Enough Evidence?

A query is built with `"SELECT ... '" + userInput + "'"`, and the tool warns of SQL injection risk. Is knowing that enough to prove a real exploit exists? What additional factors must be checked? If `userInput` is confirmed untrusted and the query can execute, what is the right fix in JDBC?

<details>
<summary>Answers and Explanations</summary>

1. **False.** Undecidability applies to general behavioral problems in sufficiently expressive computation models. Checking Java syntax/types, structural reachability on a finite CFG, or computing reaching definitions in a finite bitset domain are problems decided accurately within their respective scopes.
2. The branch is **infeasible** if `x` truly only equals `1` or `5`. Interval `[1, 5]` also includes `3`, so a simple interval analysis lacks sufficient information to prove the condition unsatisfiable.
3. **Yes.** If `Reach ⊆ [1,10]` and model semantics are accurate, no real state has `x == 0`; this is a proof **for the modeled property and scope**, not a proof that the whole program has no other bugs.
4. One can assert **there exists at least one input causing division by `0`** at the verified site. One cannot assert all bugs were found, nor conclude unexamined paths are safe.
5. **False for Java `int`.** With `value = Integer.MAX_VALUE`, `value + 1` overflows to `Integer.MIN_VALUE`, so the expression returns `false`.
6. Not guaranteed to see the bug: eight iterations from `i=0` to `i=7` do not reach `i=8`. Input `new int[9]` triggers the bug on the ninth iteration because all elements default to `0`.
7. No. `UNSAT` permits pruning the corresponding path if the model is accurate. `UNKNOWN` means **undecided**, not proof of unsatisfiability; the second path must be recorded as inconclusive.
8. One must prove native code **does not modify `r.value` or any aliases affecting that field** along the relevant execution path. If native sets `r.value = null`, the final dereference can throw NPE; the no-op assumption is invalid.
9. **No.** `volatile` does not combine two reads into one atomic operation. Taking `String snapshot = name;` and checking and using `snapshot` avoids NPE from another thread mutating the field in between; this solution suits the immutable `String` object in the example.
10. No. State **“No findings reported in the analyzed portion; job incomplete due to 58 truncated paths and 6 unsolved solver queries.”** Investigate and re-scan with appropriate settings.
11. B has fewer false alarms on the **specific example**, yet may miss bugs on deep paths due to its bound. A may over-approximate more broadly, surfacing risks for review while generating more false positives. Measure by **defect class, scope, and evidence**, not alarm counts alone.
12. Not necessarily. One must check whether input is truly untrusted, whether it reaches the sink on a feasible path, whether suitable validation/sanitization exists, and which SQL API is called. When supplying untrusted values to an executable query, use **`PreparedStatement` with placeholders and `setString`** (or appropriate setters) to parameterize values instead of direct concatenation.

</details>

## 18. Summary: Trustworthy Results Have Clear Scope and Evidence

**No general algorithm exists that both always terminates and accurately classifies every non-trivial behavioral property of every program.** In practice, even analyses within decidable problem sets can be prohibitively expensive in time or memory on large systems. Therefore, approximations and resource bounds are foundational design choices, not proof that all tools are low quality.

**Over-approximation** aims to retain all reachable states to assist safety proofs, yet can generate false positives when retaining spurious states. **Under-approximation** helps find buggy paths with verifiable witnesses, yet does not by itself prove unvisited paths safe. A **fixed point** is a stable computational state in the chosen domain; **timeouts, `UNKNOWN`, and truncated paths** are signs that the analysis is inconclusive in the corresponding scope.

For Java, every guarantee also depends on integer semantics, nullness, exceptions, heap, polymorphism, reflection, native code, concurrency, and runtime environment. When reading a warning or scan result in an **IDE, build, and CI**, always ask: **which property, which model, which assumptions, which witnesses/proofs, and which parts were not checked?** Answering those questions is the foundation for deciding to fix real bugs, investigate false positives, or expand analysis scope on solid grounds.
