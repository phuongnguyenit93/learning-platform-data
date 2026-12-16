# Partial Orders and Information Lattices at an Intuitive Level

## 1. Why Do Static Analysis Tools Need an "Information Lattice"?

Consider the following Java code:

```java
static int length(String text, boolean preferDefault) {
    String value = text;
    if (preferDefault) {
        value = "unknown";
    }
    return value.length();
}
```

If `preferDefault` is true, `value` is a non-`null` string. If `preferDefault` is false, `value` still takes the input `text`, which can be `null`. Without running the program on all inputs, we can see that `value.length()` **carries a risk** of throwing `NullPointerException`.

But how must a tool store this information? It cannot remember every possible Java string. Instead, it can record:

- `NULL`: definitely `null`;
- `NON_NULL`: definitely not `null`;
- `MAYBE_NULL`: may be `null` or not `null`;
- `BOTTOM`: no execution state reaches the point under consideration.

From such a small set, the tool must know **which information is more precise**, **how to merge two paths**, and **how to update information after an assignment or condition**. The mathematical structure answering those questions is a **partial order** and a **lattice**.

The lesson **"Partial Orders and Information Lattices at an Intuitive Level"** belongs to the **Abstract Interpretation** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** course. This knowledge connects Java source/bytecode analysis, CFGs, data flow, abstract interpretation, and bug/security detection rules. It also helps you read warnings in context, distinguish false positives, and integrate analysis results into IDEs, builds, and CI with sound reasoning.

After this lesson, you will be able to:

1. Read the notation `a ⊑ b` and explain why **fewer possibilities usually means higher precision** in an abstract domain.
2. Recognize two **incomparable** elements in a partial order.
3. Identify `join`, `meet`, `top`, and `bottom` from a lattice diagram.
4. Compute states at branch merge points in a Java CFG using `join`.
5. Understand the role of lattices in iterative data-flow algorithms converging to a **fixed point**.
6. Explain how the choice of abstract domain affects the precision of null, array-bounds, overflow, and untrusted-data warnings.

## 2. What Does "More Information" Mean?

Imagine a variable `name` at a line of code. An analysis might know:

| Assertion | Concrete values still permitted | Information level |
| --- | --- | --- |
| `name == null` | Only `null` | Specific, precise |
| `name != null` | All references other than `null` | Specific about nullness, content unknown |
| Nullness unknown | Both `null` and non-`null` references | Less precise |
| Path cannot reach here | No values at all | Unreachable state |

We establish the **direction of notation** in this lesson:

> `a ⊑ b` means **a is at least as precise as b**, or in terms of value sets: every concrete state permitted by `a` is also permitted by `b`.

For example: `NULL ⊑ MAYBE_NULL` and `NON_NULL ⊑ MAYBE_NULL`. Both specific assertions are **stronger** (exclude more possibilities) than "maybe null".

Not all literature uses the same name for this ordering direction. Some texts call this direction *precision order*, while others call it *information order*. Therefore, when reading documentation or tool source code, **check the symbol's definition**, rather than relying solely on the phrase "greater/less".

### Intuitive Set-Based Model

Suppose we only care about two kinds of values: `null` and `not-null`. Tentatively denote:

```text
γ(BOTTOM)     = ∅
γ(NULL)       = {null}
γ(NON_NULL)   = {all references other than null}
γ(MAYBE_NULL) = {null} ∪ {all references other than null}
```

The symbol `γ` (gamma) is called **concretization**: which concrete states an abstract state represents. When `γ(a) ⊆ γ(b)`, we say `a ⊑ b`. This is a simple construction useful for checking intuition about **precision**.

Key point: `NULL` and `NON_NULL` **are incomparable**. `NULL` is not "more precise" than `NON_NULL`, nor vice versa; they describe two disjoint sets of values. Both are more precise than `MAYBE_NULL`.

## 3. What Is a Partial Order?

A relation `⊑` on a set `D` is called a **partial order** if it satisfies three properties:

1. **Reflexivity:** `a ⊑ a`. Every element has the same precision as itself.
2. **Antisymmetry:** if `a ⊑ b` and `b ⊑ a`, then `a = b`.
3. **Transitivity:** if `a ⊑ b` and `b ⊑ c`, then `a ⊑ c`.

It is **partial** because there can exist two elements `a, b` where both `a ⊑ b` and `b ⊑ a` are false. Only when every pair is comparable is it a **total order**.

Example of the set-inclusion order (`⊆`):

```text
{1} ⊆ {1,2}
{2} ⊆ {1,2}

{1} and {2}: neither set contains the other.
```

**A common counterexample:** saying "state A is more severe than state B" is not enough to define an ordering for static analysis. Warning severity is a measure of **impact or priority**; the abstract order here describes **which values a state can represent**, not bug severity.

## 4. Lattice: Combining Information and Finding Common Ground

A partial order is called a **lattice** if for every pair `a, b` there exist:

- **Least upper bound** (`join`), denoted `a ⊔ b`.
- **Greatest lower bound** (`meet`), denoted `a ⊓ b`.

In words:

| Operation | Question | Common use in static analysis |
| --- | --- | --- |
| `join(a,b) = a ⊔ b` | "What is the **most precise safe common description** covering both a and b?" | Merging paths at CFG nodes |
| `meet(a,b) = a ⊓ b` | "What is the most precise description still compatible with **both** constraints a and b?" | Combining/filtering constraints |
| `top = ⊤` | "When nothing useful is known, which description covers **all** possibilities?" | Unknown value in the analysis domain |
| `bottom = ⊥` | "No concrete state?" | Infeasible path or unreachable point |

**Do not think of `join` as addition, and do not think of `meet` as always plain set intersection.** They are determined by the order of the **abstract domain in use**. On full power-set domains, join is indeed set union and meet is set intersection; on numeric interval domains, join may have to widen to the *smallest enclosing interval*.

### Hasse Diagram for the Nullness Domain

```text
                 ⊤ = MAYBE_NULL
                   /       \
                  /         \
               NULL       NON_NULL
                  \         /
                   \       /
                       ⊥
```

Convention in the diagram: **higher up means a wider concrete state set and less precise information**. Edges represent direct ordering relationships; transitive relationships follow from them.

Two examples to memorize:

```text
NULL ⊔ NON_NULL = MAYBE_NULL
NULL ⊓ NON_NULL = ⊥
```

At the merge point of two branches, where one branch guarantees null and the other guarantees non-null, we can only conclude **maybe null**. If a state is simultaneously required to be "definitely null" and "definitely non-null", the set of possibilities is empty, i.e., `⊥`.

### Join Table of the Nullness Domain

| `⊔` | `⊥` | `NULL` | `NON_NULL` | `MAYBE_NULL` |
| --- | --- | --- | --- | --- |
| `⊥` | `⊥` | `NULL` | `NON_NULL` | `MAYBE_NULL` |
| `NULL` | `NULL` | `NULL` | `MAYBE_NULL` | `MAYBE_NULL` |
| `NON_NULL` | `NON_NULL` | `MAYBE_NULL` | `NON_NULL` | `MAYBE_NULL` |
| `MAYBE_NULL` | `MAYBE_NULL` | `MAYBE_NULL` | `MAYBE_NULL` | `MAYBE_NULL` |

The corresponding meet table has:

```text
a ⊓ ⊤ = a
a ⊓ ⊥ = ⊥
NULL ⊓ NON_NULL = ⊥
NULL ⊓ MAYBE_NULL = NULL
NON_NULL ⊓ MAYBE_NULL = NON_NULL
```

These lattice operations are **commutative**, **associative**, **idempotent** (e.g., `a ⊔ a = a`), and **absorptive** (`a ⊔ (a ⊓ b) = a`). These are useful properties ensuring merges do not depend arbitrarily on the traversal order of predecessors.

### `⊤` Does Not Mean "Bug", `⊥` Does Not Mean "Safe"

`MAYBE_NULL` only says **there is insufficient evidence to rule out null**; a concrete run may be completely safe. `⊥` means **there is no valid execution path reaching the state under consideration** in the model—it does not mean the value is `null`, 0, or that a variable is initialized.

Confusing these easily leads to two mistakes when reading reports: treating every "possible null" warning as a certain bug, or imagining "bottom" is a Java data state observable at runtime.

## 5. Java Problem: Why Is Join Needed After `if/else`?

Create the file `LatticeNullLab.java`:

```java
public final class LatticeNullLab {
    private LatticeNullLab() {}

    static int unsafeLength(boolean flag) {
        String value;
        if (flag) {
            value = null;
        } else {
            value = "ready";
        }
        return value.length();
    }

    static int safeLength(boolean flag) {
        String value;
        if (flag) {
            value = null;
        } else {
            value = "ready";
        }
        if (value == null) {
            return 0;
        }
        return value.length();
    }

    public static void main(String[] args) {
        System.out.println(safeLength(true));   // 0
        System.out.println(safeLength(false));  // 5
        // System.out.println(unsafeLength(true)); // NPE
    }
}
```

Compile and run:

```bash
javac LatticeNullLab.java
java LatticeNullLab
```

Simplified CFG for `unsafeLength`:

```text
               [Entry]
                  |
             [if (flag)]
              /       \
           true       false
             |          |
       [value=null]  [value="ready"]
             \          /
              \        /
               [Join]
                  |
          [value.length()]
                  |
                [Exit]
```

On the true branch, `value` abstracts to `NULL`; on the false branch, to `NON_NULL`. At `Join`, both branches can arrive:

```text
IN(Join).value
    = OUT(True).value ⊔ OUT(False).value
    = NULL ⊔ NON_NULL
    = MAYBE_NULL
```

That is why nullness analysis can warn at `value.length()`. In fact, calling `unsafeLength(true)` triggers `NullPointerException`; calling `unsafeLength(false)` does not.

### Conditions Can Restore Precision

In `safeLength`, after the join, the program executes:

```java
if (value == null) {
    return 0;
}
return value.length();
```

The condition produces two filters:

```text
Before if: value = MAYBE_NULL
  |
  +-- true  (value == null) --> value = NULL --> return 0
  |
  +-- false (value != null) --> value = NON_NULL --> length()
```

The true path already terminated with `return`, so at `length()` only `NON_NULL` remains. **Join loses precision when merging paths; filtering on condition edges can recover part of that precision.**

Do not conclude that seeing `if (value == null)` alone is enough. One must also check which paths reach the use site, whether any reassignment or call modifies the data between the check and the use, and whether the check targets the exact variable/field being read.

## 6. Lattices Are Not Just for Null: Integer Interval Domain

To detect out-of-bounds array indices or division by 0, tools may care about the **interval domain**:

```text
[l, u] = all integer values in the range l <= x <= u
[4, 4] = can only be 4
[0, 9] = can be from 0 to 9
[-∞, +∞] = no useful numeric bounds known
⊥ = empty value set
```

In a simple mathematical integer model, define `[l₁,u₁] ⊑ [l₂,u₂]` when `[l₁,u₁]` is a subset of `[l₂,u₂]`; i.e., `l₂ ≤ l₁` and `u₁ ≤ u₂`.

Examples:

```text
[2,2] ⊑ [0,5] ⊑ [-∞,+∞]

[0,2] and [4,6] are incomparable.
```

In the interval domain consisting of valid intervals and `⊥`:

- `join([1,3],[5,7]) = [1,7]`: the smallest **interval hull** containing both intervals.
- `meet([1,5],[3,8]) = [3,5]`: the intersection.
- `meet([0,2],[5,7]) = ⊥`: two disjoint intervals.
- `join(⊥,[2,6]) = [2,6]`.

**An important precision loss:** `[1,3] ⊔ [5,7] = [1,7]` also includes the value 4 even though 4 appears in neither branch. The interval domain **cannot represent gaps** between two segments; this is a trade-off between analysis cost and precision.

### Java Example with Array Index

```java
static int read(int[] values, boolean chooseFirst) {
    int index;
    if (chooseFirst) {
        index = 0;
    } else {
        index = 4;
    }
    return values[index];
}
```

After the join, a simple interval analysis records `index ∈ [0,4]`. To assert `values[index]` is always valid, it also needs to know `values != null` and `values.length >= 5`. If the array has length 3, the `index = 4` branch causes `ArrayIndexOutOfBoundsException`.

If the program guarantees the actual index lies in `{0,4}`, the interval domain still yields `[0,4]` and includes impossible values 1, 2, 3. Sometimes that merely makes the analysis less precise; sometimes it generates **false positives** in more complex conditions. A finite value-set domain or path-sensitive analysis can keep more detail, at higher resource cost.

### Special Note on Java `int` and `long`

Interval formulas using `-∞` and `+∞` typically illustrate **mathematical integers**. In real Java, `int` is a 32-bit signed integer and `long` is 64-bit signed; addition can **overflow and wrap around**. An interval domain simulating only unbounded arithmetic while ignoring overflow can draw unsound conclusions. Tools must model bit-vector domains, widen conservatively when overflow is possible, or state explicit non-overflow assumptions.

## 7. More Precise Value Sets and Trade-Offs

Another simple abstract domain is **subsets of a finite value set**. Given `U = {0,1,2}`, we have the lattice `P(U)` consisting of all subsets of `U`.

```text
                {0,1,2} = ⊤
          /         |         \
       {0,1}     {0,2}      {1,2}
         | \       / \        / |
         |  \     /   \      /  |
        {0}   {1}     {2}   (inclusion edges)
          \     |      /
                ∅ = ⊥
```

The diagram above is **illustrative**; use the `⊆` rule to verify edges accurately. In the set domain:

```text
join(A,B) = A ∪ B
meet(A,B) = A ∩ B
```

With `A = {0,2}` and `B = {1,2}`:

```text
A ⊔ B = {0,1,2}
A ⊓ B = {2}
```

If switched to the interval domain, `{0,2}` is approximated as `[0,2]`, including 1. Set domains are more precise for finite data, but storing large value sets or all combinations across many variables can be expensive.

**Design lesson:** there is no single lattice that is "best for every bug". The nullness domain fits "can a null dereference occur?", the interval domain fits "can an index be negative/out of bounds?", and the taint domain fits "can untrusted data reach a sink?". Tools often combine multiple domains or run multiple specialized analyzers.

## 8. Combining Multiple Variables: Abstract State of a Program

For two variables `x` and `y`, an analysis can use an environment:

```text
state = {
  x -> [0,5],
  y -> [3,3]
}
```

The order and join of a **direct product (product domain)** can be computed variable-by-variable:

```text
stateA = { x -> [0,2], y -> [4,4] }
stateB = { x -> [5,7], y -> [4,4] }

stateA ⊔ stateB
  = { x -> [0,7], y -> [4,4] }
```

This is easy to implement but can **lose relationships between variables**. Example:

```java
int x, y;
if (flag) {
    x = 0;
    y = 1;
} else {
    x = 1;
    y = 0;
}
// Always x + y == 1, yet per-variable interval domain
// only knows x ∈ [0,1] and y ∈ [0,1].
```

With independent interval information, addition is approximated as `x + y ∈ [0,2]`, no longer knowing it is exactly 1. **Relational domains** such as forms of linear constraints can preserve `x + y = 1` better, at the cost of higher analysis and implementation complexity.

This explains why on the same code snippet, two tools can emit different warnings even though both perform data-flow analysis: they may choose different **abstract domains, branch sensitivity, and relational models**.

## 9. State Transitions Must Be Monotone

To use a lattice in a data-flow algorithm, we define a **transfer function** for each statement or basic block:

```text
OUT[n] = F_n(IN[n])
```

Example local assignment `value = "ok"` in the nullness domain:

```text
F_assign(state)[value] = NON_NULL
```

For `value = other`, with no side effects, we copy `other`'s abstract state to `value`. For condition `if (value == null)`, the true/false edges can filter:

```text
F_true(NULL)       = NULL
F_true(NON_NULL)   = ⊥
F_true(MAYBE_NULL) = NULL

F_false(NULL)       = ⊥
F_false(NON_NULL)   = NON_NULL
F_false(MAYBE_NULL) = NON_NULL
```

An important requirement is **monotonicity**:

```text
If a ⊑ b then F(a) ⊑ F(b).
```

In other words, if input `b` is less precise than `a`, the transfer must not produce an output at `b` that is more precise than `a`'s output in a way that violates the ordering relation. In standard monotone data-flow designs, this helps the algorithm converge to a fixed point of the equations being solved.

**Monotonicity does not automatically guarantee soundness.** A transfer function must also safely model the concrete semantics of the statement: every concrete state that can appear after the statement must lie in the concretization of the abstract result. If alias writes, side-effecting calls, or overflow are ignored, a function can still be monotone while yielding unsound results.

### Relationship Between `α` and `γ`

In abstract interpretation, one commonly distinguishes:

- `γ(a)`: the set of concrete states represented by abstract element `a`.
- `α(C)`: the appropriate abstract element to describe concrete state set `C`.

Examples:

```text
α({null})                         = NULL
α({a non-null object})            = NON_NULL
α({null, a non-null object})      = MAYBE_NULL
α(∅)                              = ⊥
```

In a standard theoretical setup, the two mappings can form a **Galois connection** with the relation:

```text
α(C) ⊑ a   if and only if   C ⊆ γ(a)
```

No proof of this formula is needed in an introductory lesson, yet it clarifies the core idea: **abstraction must cover what can occur**, rather than arbitrarily dropping a case simply because a tool has not observed it.

## 10. Fixed Points: Why Must Analysis Iterate?

In a CFG, information at the start of a block is merged from its predecessors:

```text
IN[entry] = abstract(initialStates)
IN[n]     = ⨆ OUT[p] over edges p -> n
OUT[n]    = F_n(IN[n])
```

In acyclic branches, one can usually traverse the CFG in topological order to compute results. But with **loops**, one predecessor of the header can be a **back edge** from the loop body. The header's state depends on the result of a previous iteration. Hence we usually iterate until:

```text
IN_new[n] == IN_old[n] for all nodes (in the abstract domain)
```

When results stop changing, we have reached a **fixed point** of the equation system being solved.

### `while` Example with the Interval Domain

```java
static int countToLimit(int limit) {
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

Consider `limit` as an arbitrary `int` input. Because `i` starts at 0, the loop only increments `i` when `i < limit`, and `limit` is at most `Integer.MAX_VALUE`, it never wraps into negative values from overflow in this specific example. However, a simple interval analyzer may initially see the states:

```text
From entry to header:  i = [0,0]
After some iterations: i = [0,1]
Then:                  i = [0,2]
Then:                  i = [0,3]
...
```

If finite bounds are ignored and an interval domain over mathematical integers with arbitrary bounds is used, this chain **does not stabilize in a fixed number of passes** without an effective upper bound. In Java `int`, the real value set is finite, yet the huge number of possibilities makes waiting to step through all of them impractical.

### Widening: Deliberately Enlarging to Converge

To avoid iterating too long in domains with infinite or very long ascending chains, analysis can use **widening**, denoted `▽`, to accelerate reaching a stable approximation.

A simple interval widening may keep lower bound 0 and raise the upper bound from 1, 2, 3... to `+∞`:

```text
[0,0] ⊔ [0,1] = [0,1]
[0,1] ▽ [0,2] = [0,+∞]    (example widening rule)
```

The result `[0,+∞]` may include many more values than actually occur, yet it safely covers non-negative values. Some algorithms subsequently apply **narrowing** or loop condition information to tighten the approximation while preserving soundness.

Widening **is not** ordinary join: it can jump to a much less precise element to guarantee iteration terminates. Choosing when to widen, sets of *thresholds*, traversal order, and guard precision are engineering decisions affecting both performance and warning volume.

### Visual Diagram

```text
Entry / initial state
         |
         v
     Loop header <---------------+
         |                       |
        join                     |
         |                       |
         v                       |
     Body transfer --------------+
         |
         v
   Iterate until stable
     (possibly widening)
         |
         v
    Use result at exit
```

At every step, **widening the set of possibilities** prevents missing real states, though overly broad approximation can make many operations appear riskier than they really are.

## 11. From Lattices to Taint Analysis and Security

A security rule needs to know whether a value from an untrusted *source* can reach a sensitive operation (*sink*). A minimal abstract domain can use four states:

```text
                  MAYBE_TAINTED (⊤)
                    /          \
                 CLEAN        TAINTED
                    \          /
                        ⊥
```

- `CLEAN`: data is definitely not marked tainted under the model used.
- `TAINTED`: definitely carries taint under the model.
- `MAYBE_TAINTED`: may be clean or tainted.
- `⊥`: no state at the point under consideration.

When one branch takes safe constant data and the other takes a string from an HTTP request, join can produce `MAYBE_TAINTED`. If that value is used directly to concatenate SQL, the tool must examine injection risk.

Data-flow illustration:

```text
Branch A: "admin"            -> CLEAN
                                   \
                                    join -> MAYBE_TAINTED -> SQL sink
                                   /
Branch B: request parameter  -> TAINTED
```

**Note on taint semantics:** many tools use a two-level domain "no taint seen / possibly tainted" rather than distinguishing definite `TAINTED` from `MAYBE_TAINTED`. State names, merging rules, and warning policies depend on tool design. Here the four-element diagram serves only to clarify order relations and join.

A value that has passed through a sanitizer **can only be considered clean for the sink type/context that the sanitizer actually protects**. For instance, HTML escaping does not replace parameterized SQL queries. The lattice structure helps track information; **it does not itself prove** a sanitization function is correct.

## 12. How Do Lattices Relate to False Alarms?

When static analysis emits a warning, there is usually an abstract state at the line of code where the risk **has not been ruled out**. There are two distinct interpretations:

1. **Real bug:** a valid input/execution path exists bringing the program to erroneous behavior.
2. **Insufficient analysis precision:** the abstract domain contains some impossible states, so the tool warns even though the buggy execution path is infeasible in the real program.

Example:

```java
static int onlyOdd(boolean flag) {
    int x = flag ? 1 : 3;
    if (x == 2) {
        return 100 / (x - 2); // This branch cannot occur
    }
    return x;
}
```

A coarse interval analysis may get `x ∈ [1,3]` after the selection, which includes 2. If it uses only intervals and does not adequately leverage conditional constraints, the tool may think `x == 2` is feasible and warn about division by 0. This is **an example where a false positive can arise**, not a promise that any particular tool will warn.

A value-set domain `{1,3}` can rule out 2 immediately; an analysis capable of proving path infeasibility can also eliminate the warning. The difference does not necessarily lie in a tool being "right" or "wrong" about Java; it can lie in **how information is approximated**.

Conversely, a **false negative** is a real bug that is not warned about. In theory, an analysis that is **sound for a specified bug class and model**, if implemented correctly and covering all relevant behaviors, will not miss bugs within that guarantee's scope. In practical applications, tools may bound call depth, libraries, reflection, native code, concurrency, rule configuration, or environmental assumptions; therefore "no warnings" must never be equated with "no bugs".

### When Reading Java Warnings, Ask

| Question | Purpose |
| --- | --- |
| Which property is the analysis tracking? | Nullness, numeric interval, taint, resource lifecycle... |
| At the sink, which possibilities remain for the tool? | `NULL`/`MAYBE_NULL`, interval contains 0, taint can reach sink... |
| Which paths merged before the warning? | Determine whether a join lost information |
| Are there assumptions/constraints the tool does not know? | Contracts, annotations, caller checks, business invariants |
| Is there aliasing or side effects? | Avoid wrong conclusions when fields/arrays are mutated via another reference |
| Can it be reproduced? | Test boundary inputs, compare CFGs, read rule ID |
| Is configuration complete enough? | JDK, classpath, bytecode, generated code, rule version |

If the cause has not been proven, record **needs investigation**. Only conclude **false positive** and suppress when there is concrete evidence of path infeasibility or sufficiently strong protection in the real context.

## 13. Practical Application in IDEs, Builds, and CI

Different Java tools choose different abstract domains and implementations:

| Tool / tool group | Typical information and analysis timing | What to inspect when reading warnings |
| --- | --- | --- |
| **Error Prone** | Checks Java code during compilation using compiler info | Types, paths the rule actually understands, checker configuration |
| **PMD** | Many rules on AST/source code; depth depends on rule and type resolution capability | Rule ID, version, ruleset, classpath, name resolution capability |
| **SpotBugs** | Analyzes bytecode after compilation, with some data-flow analyses | Compiled classes, dependencies, bug pattern types, analysis scope |
| **Aggregating platforms like SonarQube** | Rule reporting, issue tracking, and quality gates | Analyzer version, configuration, baseline, and new-code policy |

**Do not assume** every tool uses the same four-state lattice as the lesson example. Many tools use more complex domains or apply purely syntactic rules without solving a whole-program fixed-point problem.

In the IDE, inspect the warning location and leading branches to fix issues early. In builds, use consistent commands and pin plugin/JDK versions. In CI, retain reports and separate **new warnings** from the baseline so legacy debt is not conflated with the impact of a pull request.

When changing tool versions or rulesets, warning counts can shift purely due to **different abstract domains, join/widening strategies, library models, or configurations**, not necessarily because source quality changed. Therefore evaluation reports should record scan conditions and explain triage decisions.

## 14. Hand-Computation Practice

### Exercise A — Partial Order and Nullness

Using the lattice in Section 4, answer:

1. Is `NULL ⊑ NON_NULL` true? Why?
2. Compute `NULL ⊔ NON_NULL` and `NULL ⊓ NON_NULL`.
3. Compute `NON_NULL ⊔ ⊥` and `MAYBE_NULL ⊓ NON_NULL`.
4. Why does `⊤` not mean a variable is **definitely null**?

**Check:** (1) false because the two sets are disjoint; (2) respectively `MAYBE_NULL` and `⊥`; (3) respectively `NON_NULL` and `NON_NULL`; (4) `⊤` describes both null and non-null.

### Exercise B — Tracing the Java Example by Path

With `LatticeNullLab`, do the following:

1. Predict the output of `safeLength(true)` and `safeLength(false)`.
2. Uncomment `unsafeLength(true)` to observe `NullPointerException`.
3. Draw the CFG and label nullness on each branch and at the join point.
4. Replace `value = null` with `value = "x"` and recompute the join; explain how the warning changes.

**Check:** originally the join point in `unsafeLength` is `MAYBE_NULL`. After changing both branches to non-null strings, the join is `NON_NULL`.

### Exercise C — Computing Interval Join/Meet

Without tools first, compute:

| Operation | Result to find |
| --- | --- |
| `[0,2] ⊔ [4,5]` | Smallest interval enclosing both |
| `[0,4] ⊓ [3,6]` | Intersection |
| `[0,1] ⊓ [3,4]` | Empty intersection |
| `[-∞,+∞] ⊓ [5,9]` | Constrained interval |

**Check:** respectively `[0,5]`, `[3,4]`, `⊥`, and `[5,9]`. Name a value included in the first join result even though it appeared in neither initial interval.

### Exercise D — Tracing a Loop Fixed Point

For `countToLimit` in Section 10:

1. Identify the inputs to the loop header from entry and from the back edge.
2. Write out the first few approximation steps of `i` looking only at loop increments.
3. Explain why widening may be needed in an interval domain with unbounded limits.
4. State why `[0,+∞]` is a conservative approximation yet can lose useful information.

### Exercise E — Evaluating a Warning in a Project

Pick a real Java warning appearing in your IDE/build/CI related to nullness, division by 0, array bounds, or taint. Record the tool name and version, rule ID, commit, and relevant path. Sketch the **information domain** the tool might have used at the warning site; state clearly that this is **the learner's inferred model**, not claiming internal implementation details without documentation.

Give one of three evidence-backed conclusions: **true positive**, **false positive**, or **needs investigation**. If the tool misses a sample bug, document the actual limitation rather than fabricating a false warning.

## 15. Misconceptions to Avoid

1. **"A partial order can always compare every pair."** No: `NULL` and `NON_NULL` are two incomparable elements.
2. **"Higher in the lattice means more precise."** Under the `a ⊑ b` convention in this lesson, moving up means **covering more possibilities** and usually **less precise**.
3. **"Join picks either branch arbitrarily."** Join must be safe for **all branches that can reach the merge point**.
4. **"Meet of two different states is always bottom."** Only when they share no common information in the domain; e.g., `[0,5] ⊓ [3,8] = [3,5]`.
5. **"Top is a definite bug, bottom is the null value."** Both are semantically wrong.
6. **"The interval domain represents every set of numbers exactly."** No: joining two disjoint intervals can introduce new values.
7. **"Monotonicity guarantees soundness."** Monotonicity supports fixed-point convergence; soundness also requires accurately modeling concrete behavior.
8. **"Widening is join and loses no information."** Widening can expand beyond join to converge quickly, trading away precision.
9. **"No warnings means the code is safe."** Results depend on enabled rules, scan scope, and analyzer assumptions.

## 16. End-of-Lesson Self-Check Questions

1. In the nullness domain, why are `NULL` and `NON_NULL` at the same height? Can we say one state is "safer" based solely on the lattice order?
2. For `a ⊑ b`, use the concretization set `γ` to explain the direction **more precise → less precise**.
3. If one branch knows `x ∈ [1,3]` and the other knows `x ∈ [5,7]`, what is the join result? What is its weakness?
4. Why can nullness analysis know `value` is `NON_NULL` at `return value.length()` in `safeLength` even though earlier it was `MAYBE_NULL`?
5. Why does an analysis keeping only per-variable intervals struggle to prove `x + y == 1` in the two-branch example?
6. Distinguish **join at a merge point**, **meet when combining constraints**, and **widening at a loop** in one sentence each.
7. What must hold about transfer function `F` for iteration on a lattice to be meaningful, and why is that condition insufficient by itself to guarantee soundness?
8. Give one scenario where a false positive can arise from join losing information, and one tool limitation that can lead to a false negative.
9. Why can warning counts change when switching from Java source to bytecode or upgrading an analyzer even if business logic did not change?

**Remember:** A **partial order** answers "which piece of information is at least as precise as another?", while a **lattice** supports **join** to merge possibilities and **meet** to combine constraints. Built upon lattices, static analysis constructs **monotone transfer functions**, solves data-flow equations to a **fixed point**, and uses **widening** when needed to converge. This is how many analyzers reason about Java programs without running every input—and also the source of trade-offs among **safety, precision, and cost** that warning readers must understand.
