# Branch Join Operations and Information Loss

## Learning Objectives

A Java method can split into multiple branches and later reconverge at the same point in the control-flow graph (CFG). At that convergence point, the static analyzer must **merge information from incoming paths** to continue reasoning without tracking every individual execution separately. This operation is typically called a **join**. Joining lets analysis scale to large programs, though in many abstract domains it also loses precision.

In the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, this is foundational for understanding data-flow analysis, abstract interpretation, detecting bugs involving integers, nulls, and untrusted data, and triaging warnings in the IDE, build, or CI.

After this lesson, learners will be able to:

1. Identify branch join points on a CFG and explain why analyzers need to join.
2. Compute the join of two states in **constant**, **interval**, **nullness**, and **taint** domains at an introductory level.
3. Distinguish the set of values that can truly occur from an abstract state that **over-approximates** that set.
4. Give examples of losing variable correlations when an analysis is path-insensitive or does not track relations between variables.
5. Distinguish an ordinary join from SSA's `φ` and loop `widening`.
6. Use pre- and post-join states to investigate *false positive* warnings or missed bugs.

## 1. From Control Flow to Join Points

Consider a simple Java method:

```java
public final class JoinDemo {
    static int points(boolean premium) {
        int result;
        if (premium) {
            result = 0;
        } else {
            result = 10;
        }

        if (result == 5) {
            return -1; // No input ever reaches here.
        }
        return result;
    }
}
```

The two concrete paths are:

| Input | Branch executed | `result` leaving branch | Return value |
| --- | --- | ---: | ---: |
| `premium == true` | Assigns `result = 0` | 0 | 0 |
| `premium == false` | Assigns `result = 10` | 10 | 10 |

The `if (result == 5)` check appears in source code yet **cannot be true** for any value of `premium`. Even so, a static analysis tool using a simple approximation model may lack enough precision to prove that branch infeasible.

Simplified CFG:

```mermaid
flowchart TD
    E([Entry]) --> C{"premium?"}
    C -- "true" --> T["T: result = 0"]
    C -- "false" --> F["F: result = 10"]
    T --> J(("J: join point"))
    F --> J
    J --> Q{"result == 5?"}
    Q -- "true, though infeasible" --> R1["return -1"]
    Q -- "false" --> R2["return result"]
    R1 --> X([Exit])
    R2 --> X
```

Node `J` has **two incoming edges**. A forward data-flow analyzer must represent the state at `J` so that it covers states from both `T` and `F`.

**Key point:** join merges **analysis information**, not a runtime Java instruction combining two values. Any real execution traverses only **one** branch; no run averages `0` and `10`.

## 2. Concrete Result Sets vs. Abstract Representations

In the example above, considering only variable `result` at `J`, the concrete value set is:

```text
C = {0, 10}
```

An exact analysis could store this set. However, an `int` variable's value set can grow very large; with many variables, branches, and loops, tracking every concrete state is generally infeasible. Analyzers use **abstract domains** to describe many values at once.

Three representation examples:

| Representation domain | State of branch `T` | State of branch `F` | Result at `J` | Information lost |
| --- | --- | --- | --- | --- |
| Exact value set | `{0}` | `{10}` | `{0, 10}` | No loss of possibilities for `result` itself |
| Interval domain | `[0, 0]` | `[10, 10]` | `[0, 10]` | No longer knows values 1 through 9 are impossible |
| Constant propagation | `Const(0)` | `Const(10)` | `Unknown` | No longer knows either concrete value |

In the interval domain, `[0, 10]` means **the analyzer permits any integer from 0 to 10**. It is a safe covering set for `{0, 10}`, yet includes `5`. Therefore at `result == 5`, an interval-based analyzer may have to keep the `true` edge even though it is infeasible in the actual program.

Do not call an analysis state a *false positive* solely because it lost information: a **rule must actually emit a wrong warning**. For instance, a "suspicious path" rule might flag `return -1` as reachable; once verified infeasible, that warning is a false positive.

### 2.1. Join Is the Smallest Cover Representable in the Active Domain

Denote `a ⊔ b` as the join of two abstract states `a` and `b`. If `γ(a)` is the set of concrete states represented by `a`, a **sound** join must satisfy:

```text
γ(a ⊔ b) ⊇ γ(a) ∪ γ(b)
```

In the interval domain:

```text
[0, 0] ⊔ [10, 10] = [0, 10]
```

This is the **smallest interval** containing both input intervals, or their *convex hull* on the integer line. It is not addition:

```text
Join([0, 0], [10, 10]) = [0, 10]
Not: 0 + 10 = 10
Not: (0 + 10) / 2 = 5
```

As intervals widen, proving a property that depends on discrete values becomes harder. Even so, widening coverage remains useful: it captures all real possibilities without enumerating every element.

### 2.2. Abstract Ordering and the Meaning of "Information"

In the interval domain, `[0, 0]` is **more precise than** `[0, 10]` because it represents fewer values; `[0, 10]` is more precise than `[-∞, +∞]`. We can write:

```text
[0, 0] ⊑ [0, 10] ⊑ ⊤
```

- `⊑` means "less covering than or equal / more precise than or equal" in this abstract ordering.
- `⊤` (*top*) represents all values permitted by the domain.
- `⊥` (*bottom*) typically represents an **unreachable** state or empty set of states.

Join selects the **least upper bound** in that abstract ordering. Each domain has its own representation and ordering relation; no single join formula applies verbatim to every analysis.

## 3. Join in Data-Flow Equations

For a CFG of *basic blocks*, a common forward data-flow equation form is:

```text
IN[B]  =  ⊔ OUT[P]       for predecessors P of B
OUT[B] =  F_B(IN[B])
```

Where:

- `IN[B]` is the analysis state at the **start** of block `B`.
- `OUT[P]` is the state at the **end** of predecessor block `P`.
- `F_B` (*transfer function*) models the effect of statements in `B`.
- `⊔` merges facts from incoming edges. When an analysis filters states by edge conditions, states must be filtered **before joining** at the target node.

Applying this to `JoinDemo.points`:

```text
OUT[T]: result = Const(0)
OUT[F]: result = Const(10)
IN[J] = OUT[T] ⊔ OUT[F]
```

The result depends on the domain:

- Constant propagation domain: `IN[J].result = Unknown`.
- Interval domain: `IN[J].result = [0, 10]`.
- Expressive discrete value-set domain: `IN[J].result = {0, 10}`.

Backward data-flow analysis also has join points, except information propagates against CFG edge directions. Never apply the equations above mechanically to every algorithm; flow direction and state semantics must be established first.

### 3.1. Join in "May" and "Must" Analyses

The name join can sometimes cause confusion because some algorithms use **set union** while others use **set intersection**:

| Typical analysis | Question at convergence point | Typical set operation |
| --- | --- | --- |
| *Reaching definitions* | Which definitions can arrive from **at least one** predecessor? | **Union** of definition sets |
| *Available expressions* | Which expressions hold along **all** paths? | **Intersection** of expression sets |
| *Definitely assigned* | Which variables are guaranteed assigned on **every** incoming path? | **Intersection** of guaranteed properties |
| Interval domain | Which interval covers all values from the branches? | **Smallest enclosing interval** |

There is no contradiction here: join is defined by the **information ordering of the corresponding domain**. For "must" domains, the ordering typically reverses subset inclusion. So do not memorize "join is always set union"; first determine whether the property is **may** or **must**.

## 4. Joining Constants, Intervals, Nullness, and Taint

### 4.1. Constant Propagation Domain

A variable's value domain can be described simply:

```text
⊥                 : no feasible path
Const(c)          : definitely holds value c
Unknown (⊤ / NAC) : cannot prove a single constant
```

Basic join rules:

```text
⊥ ⊔ Const(3)         = Const(3)
Const(3) ⊔ Const(3)   = Const(3)
Const(3) ⊔ Const(7)   = Unknown
Unknown ⊔ Const(3)    = Unknown
```

Example:

```java
int port;
if (useDefault) {
    port = 8080;
} else {
    port = 8080;
}
// Here, port remains Const(8080).
```

**Joining does not necessarily lose information.** If both branches yield the same constant, the analyzer preserves the constant. When one branch is infeasible, joining with `⊥` does not broaden the result either.

### 4.2. Interval Domain

Given non-empty `I₁ = [a, b]` and `I₂ = [c, d]`:

```text
I₁ ⊔ I₂ = [min(a, c), max(b, d)]
```

Examples:

```text
[1, 3] ⊔ [8, 9] = [1, 9]
[-4, -1] ⊔ [2, 5] = [-4, 5]
```

In the second example, the resulting interval includes `0` even though **neither initial interval contained 0**. If `100 / x` follows the join point, an analyzer using only intervals may report a possible division by zero. Verify whether the value can actually reach that point before concluding.

**Java-specific note:** `int` and `long` have fixed-width overflow. Transfer arithmetic must accurately model Java types, or warnings can already be wrong before joining. Mathematical integer intervals over `ℤ` do not automatically model all Java additions/multiplications accurately.

### 4.3. Nullness Domain

A simple nullness domain:

```text
NULL       : definitely null
NON_NULL   : definitely non-null
MAYBE_NULL : may be null or non-null
```

When two branches differ:

```text
NULL ⊔ NON_NULL = MAYBE_NULL
NON_NULL ⊔ NON_NULL = NON_NULL
```

```java
String message;
if (hasMessage) {
    message = "ready"; // NON_NULL
} else {
    message = null;    // NULL
}
// Here, message = MAYBE_NULL.
// message.length(); will genuinely fail if hasMessage == false.
```

In this example, a null dereference warning after the join is **justified** unless guarded afterward. Information loss after join does not mean every emitted warning is a false positive.

### 4.4. Taint Domain for Security Analysis

Taint analysis tracks data originating from untrusted sources (*sources*) along paths to sensitive operations (*sinks*). In a simple may-taint model:

```text
CLEAN ⊔ TAINTED = MAY_BE_TAINTED
```

At a join point, a value may be marked tainted if **at least one path** brings untrusted data there. This helps avoid missing attack paths, though it can create spurious warnings when execution reaching the sink actually uses only the clean branch. Accurately identifying sources, sanitizers, and sinks remains a prerequisite before assessing result quality.

## 5. Information Loss Is Not Limited to Single-Variable Values

An analyzer can track each variable accurately in isolation yet still **lose relationships between variables** upon joining.

### 5.1. Nullness and Guard Flag Example

```java
static int safeLength(boolean enabled) {
    String text;
    boolean canRead;

    if (enabled) {
        text = "ok";
        canRead = true;
    } else {
        text = null;
        canRead = false;
    }

    if (canRead) {
        return text.length();
    }
    return 0;
}
```

Inspect each branch:

| Branch | `canRead` | `text` | Actual outcome |
| --- | --- | --- | --- |
| `enabled == true` | `true` | `"ok"`, non-null | Calls `length()` and returns 2 |
| `enabled == false` | `false` | `null` | Does not call `length()`, returns 0 |

The program **never dereferences null** on these paths. The key invariant is:

```text
canRead == true  ⇒  text != null
```

Yet if the analyzer tracks **each variable independently**, at the join point it may only retain:

```text
canRead ∈ {true, false}
text ∈ {null, non-null}
```

Taking the Cartesian product of two independent domains permits the combination **`canRead = true` and `text = null`**, even though that combination never arises on any branch. Upon reaching `if (canRead)`, the tool filters only the flag's value, while `text`'s nullness can remain `MAYBE_NULL`. A warning at `text.length()` in that case can be a **false positive due to lost correlation**.

The difference:

- **Storing per-variable possibilities separately** fails to preserve valid combinations among them.
- **Storing paired states** such as `{(true, NON_NULL), (false, NULL)}` preserves the relation here.
- **Path-sensitive analysis**, relational analyses, or constraint reasoning can prove `canRead ⇒ text != null` and eliminate the warning.

Real analyzers can recover part of this information through post-join conditions, e.g., via *refinement* or provenance-based value correlation. Success depends on the domain and algorithm; not every tool handles this pattern.

### 5.2. Arithmetic Relation Example

```java
static boolean hasMismatch(boolean flag) {
    int x;
    int y;
    if (flag) {
        x = 1;
        y = 2;
    } else {
        x = 3;
        y = 4;
    }
    return y - x != 1; // Always false.
}
```

The two concrete states are `(x=1, y=2)` and `(x=3, y=4)`. Both satisfy `y - x = 1`. However, independent intervals after the join become `x ∈ [1,3]`, `y ∈ [2,4]`. Subtracting intervals yields:

```text
y - x ∈ [2 - 3, 4 - 1] = [-1, 3]
```

This interval contains many results other than 1. **The lost information is the relation `y = x + 1`**, not merely discrete values. Relational domains such as linear constraints can preserve that invariant, at the trade-off of higher analysis cost.

## 6. Distinguishing Join from SSA `φ`

In **Static Single Assignment (SSA)** representation, each variable has one assignment; when two branches create different versions of a variable, a **φ-function** (*phi*) represents selecting the version corresponding to the incoming control edge:

```text
if (premium):
    result₁ = 0
else:
    result₂ = 10

result₃ = φ(result₁, result₂)
```

`φ` means: **at runtime**, `result₃` receives `result₁` or `result₂` depending on the actual predecessor taken. It **does not average** both values and is not synonymous with interval join.

When an analyzer computes the abstract value of `result₃`, it can execute:

```text
Abstract(result₃) = Abstract(result₁) ⊔ Abstract(result₂)
```

In the interval domain, the result is `[0,10]`; in a discrete value-set domain, it can be `{0,10}`. **SSA expresses merging of names/definitions; join expresses merging of analysis information.** These are two related yet distinct concepts.

Ordinary Java source does not write `φ` directly. Compilers or analyzers construct SSA from ASTs, IRs, or bytecode to perform data-flow analysis more effectively.

## 7. Joins at Loop Headers vs. Widening

Convergence points do not occur only after `if`. A loop header typically receives state from:

1. The **initial entry path** (*preheader*).
2. The **loop-back path** from the body (*back edge*).

Example:

```java
static int countToHundred() {
    int count = 0;
    while (count < 100) {
        count++;
    }
    return count; // 100
}
```

At the loop header, the analyzer must merge initial `count = 0` with values from prior iterations. An interval analysis can update sequentially:

```text
First pass:        count ∈ [0, 0]
After one pass:    count ∈ [0, 1]
After two passes:  count ∈ [0, 2]
...
Finite fixed point for this example: domain before condition can cover [0, 100]
```

This is **iterative analysis to find a fixed point**: information stops changing after applying transfer functions and joins. For other programs and domains, the sequence of approximations may grow for too long or fail to converge in finitely many steps if the domain has infinite ascending chains.

**Widening** is a convergence-acceleration operator: it can intentionally extrapolate further than join to terminate analysis. For instance, from an interval sequence `[0,0]`, `[0,1]`, `[0,2]`, simple interval widening may jump the upper bound to `+∞`, afterward requiring conditional filtering or *narrowing* to tighten bounds when supported by the algorithm.

| Operation | Main purpose | Can it lose precision? |
| --- | --- | --- |
| **Join** | Merge facts across multiple paths in an abstract domain | Yes, if the domain cannot represent the exact union |
| **Widening** | Guarantee/accelerate loop convergence in suitable domains | Yes; typically widens more aggressively than join |
| **Narrowing / refinement** | Tighten approximations after a pass or using new constraints | Can recover part of lost information |

For Java `int`, reasoning about loops must also consider **integer bounds and overflow**. Analyses using mathematical integers while forgetting Java rules can yield unsound conclusions regardless of join or widening.

## 8. When Does Join Not Lose Significant Information?

Having two incoming edges does not guarantee an imprecise warning:

- **Both branches yield the same property:** `NON_NULL ⊔ NON_NULL = NON_NULL`; nothing changes.
- **One branch is unreachable:** `⊥ ⊔ Const(7) = Const(7)`.
- **Sufficiently rich domain:** a value-set domain can retain `{0,10}`, instead of interval `[0,10]`.
- **Branch-condition-aware analysis:** keeps per-path states or adds implications `premium ⇒ result = 0` and `¬premium ⇒ result = 10`.
- **Post-join refinement:** checking `result == 5` via constraint solving or call-path tracing can prove the branch infeasible even if the preceding interval was wide.

The trade-off is **cost**: keeping many distinct states increases path counts, memory usage, and runtime—especially with loops, recursion, virtual calls, reflection, and interprocedural analysis. Analyzers therefore tune sensitivity per rule requirements.

## 9. Practical Impact on Static Analysis Warnings

### 9.1. How Can a False Positive Appear?

In `JoinDemo.points`, the `result == 5` path is infeasible, yet the interval at `J` is `[0,10]`. A rule relying strictly on intervals cannot prune the `true` branch. A warning on that path can be classified a false positive **after** verifying no concrete path reaches it.

In `safeLength`, merging `canRead` and `text` independently can trigger a spurious null dereference warning. Both cases show the root cause is **lost correlation**, not necessarily mis-mapped warning locations.

### 9.2. Real Bugs Can Still Appear After a Join

```java
static int parseLength(boolean external, int suppliedLength) {
    int length;
    if (external) {
        length = suppliedLength;
    } else {
        length = 8;
    }
    return 100 / length;
}
```

If `suppliedLength == 0` and `external == true`, the division genuinely throws `ArithmeticException`. Join analysis may describe `length` as any input value or `8`, yet the division-by-zero warning here is **not** an artifact of precision loss; a concrete failing execution exists.

### 9.3. Does Join Cause False Negatives?

A **sound over-approximation** retains all possible states, so widening from join itself must not drop real buggy paths. It generally increases spurious warnings rather than directly hiding bugs.

However, practical tools can miss bugs due to call-graph limits, missing library models, faulty assumptions, heuristics, early timeouts, or rules tuned to report only at high confidence. That produces **false negatives**. Distinguish the theoretical properties of join in a sound domain from the overall limitations of a real analyzer implementation.

## 10. How to Investigate a Warning Near a Join Point

When a Java rule reports `Possible null dereference`, `Division by zero`, `Potential SQL injection`, or `Unreachable branch`, step through:

1. **Locate the sink and rule ID.** Check what the message predicts: potentially null value, divide by zero, tainted data, or reachable branch.
2. **Sketch a mini CFG around the report.** Identify predecessors of the flagged block and where branches converge.
3. **Record each branch's state before join.** E.g., `result=0` or `result=10`; `text=NON_NULL, canRead=true` or `text=NULL, canRead=false`.
4. **Identify the domain and merge operator used.** Does the rule track constants, intervals, nullness, taint, path conditions, or variable relations?
5. **Check concrete inputs and paths.** Can you construct inputs satisfying **all** conditions simultaneously along the path to the sink? Account for validation at entry points and interprocedural calls.
6. **Check Java semantics.** Arithmetic constraints must respect overflow, casts, integer division, and exceptions. For references, inspect aliases, side effects, or reassignments.
7. **Cross-check with execution evidence.** Unit/integration tests help confirm a concrete counterexample, though a passing test does not prove no failing path exists.
8. **Make an evidence-based decision.** Fix feasible bugs, improve models/annotations, or refactor code to express invariants clearly; suppress only after explaining why the warning is wrong.

In an IDE, tools may use fast analyses that drop precision early for instant feedback; build/CI pipelines or dedicated security scans may run deeper path-sensitive or interprocedural analyses. These are **tool- and rule-dependent configuration/capability choices**—running longer does not automatically guarantee every analyzer improves precision.

### Refactoring Example to Preserve Guard Conditions

If an API only genuinely dereferences a string in the branch that created it, keeping them close together makes proof easier for both reviewers and analyzers:

```java
static int safeLengthSimplified(boolean enabled) {
    if (enabled) {
        String text = "ok";
        return text.length();
    }
    return 0;
}
```

This snippet preserves `safeLength`'s behavior within the stated scope while eliminating the need to reconstruct `canRead ⇒ text != null` after the branch. **Refactor only when sure contracts and side effects are preserved**; do not restructure code merely to hide warnings without verifying correctness.

## 11. Self-Check Exercises

**Question 1.** Given `if (flag) x = 2; else x = 8;`, what is `x`'s post-join state in the interval domain and in the constant domain?

**Answer:** Interval domain `[2,8]`; constant domain `Unknown` (since the two branches have different constants). The actual value set of `x` is `{2,8}`.

**Question 2.** If both branches assign `x = 5`, does joining lose the constant?

**Answer:** No. `Const(5) ⊔ Const(5) = Const(5)`.

**Question 3.** Why can the interval join `[-4,-1] ⊔ [2,5]` lead to a divide-by-zero warning even though neither initial interval contains 0?

**Answer:** Joining yields `[-4,5]`, which includes 0 even though 0 never occurs on either branch. Without keeping discrete sets or path conditions, the analyzer may fail to rule out a zero denominator.

**Question 4.** In `safeLength`, why can a warning at `text.length()` be a false positive?

**Answer:** Valid states are only `(canRead=true, text=NON_NULL)` and `(canRead=false, text=NULL)`. After independent joins, the analyzer may consider the infeasible combination `(true, NULL)`.

**Question 5.** Can we say "join always equals set union of two datasets"?

**Answer:** No. May-style *reaching definitions* usually uses union; *must* properties can use intersection; intervals use the smallest enclosing interval. The general definition is the least upper bound under the corresponding abstract ordering.

**Question 6.** Does `φ(x₁,x₂)` in SSA evaluate to `[min(x₁,x₂), max(x₁,x₂)]` at runtime?

**Answer:** No. `φ` selects the value from the actual predecessor taken; an analyzer's interval domain *can* use join to approximate `φ`'s abstract result.

**Question 7.** A loop header has two incoming edges; what distinguishes join from widening?

**Answer:** Join merges states within the current domain; widening aggressively broadens results to help iterative analysis converge. Widening usually loses more precision and may be followed by narrowing.

## Takeaways

- **Joins occur at control-flow convergence points**, letting the analyzer carry facts from all predecessors into the next block.
- **Precision depends on the abstract domain:** `{0,10}` may be represented as `[0,10]` or `Unknown`, preventing the tool from ruling out infeasible values.
- **Losing variable correlations** can cause false positives even when individual variables are analyzed reasonably.
- **Join is not identical to SSA φ or widening**; all three serve different purposes.
- **Sound analysis must cover all real behaviors**; warnings should be checked against path constraints, Java semantics, tool capabilities, and concrete inputs before fixing or suppressing.
