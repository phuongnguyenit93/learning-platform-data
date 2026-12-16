# Top Element, Bottom Element, and Domain-Dependent Meaning

In **abstract interpretation**, a static analyzer does not need to run Java on every concrete input. Instead, it groups many real states into an **abstract value** to reason about control paths and data flow. Two commonly seen symbols are the **top element** (`⊤`, *top*) and the **bottom element** (`⊥`, *bottom*). They are easy to misunderstand if remembered merely as "top = unknown" and "bottom = nonexistent" without specifying the **analysis domain** and **ordering relation** in use.

This lesson belongs to the **Abstract Interpretation** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. In Java practice, nullness, sign, interval, and taint domains form the basis for tools to emit warnings on `NullPointerException`, division by 0, data bounds, or untrusted data sources. Understanding `⊤`/`⊥` accurately helps read warnings, distinguish false positives from real bugs, and understand how analysis tools integrate into IDEs, builds, and CI.

After the lesson, you will be able to:
- State the meaning of `⊤` and `⊥` based on the abstract ordering and the concrete state sets they represent.
- Compute *join* and *meet* in nullness, sign, and several other domains.
- Explain why `⊥` at the start of a path usually indicates **no feasible state**, yet in another representation can have a different interpretation.
- Analyze Java examples with conditional branches, loops, integer arithmetic, and source–sink paths using abstract states.
- Identify warnings caused by precision loss, library/framework assumptions, and tool limitations.

## 1. From Concrete State Sets to Abstract Values

Consider a Java parameter `String name`. Before inputs are known, `name` can be `null` or a non-`null` `String` reference. Static analysis typically does not enumerate every possible string, but uses a few labels:

- `NULL`: definitely a `null` reference.
- `NON_NULL`: definitely a non-`null` reference.
- `MAYBE_NULL`: may be `null`, may be non-`null`.
- `UNREACHABLE`: no concrete runtime state reaches the point under consideration.

We call the set of real states that a label represents its **concretization**. Using `γ`:

\[
\gamma(\mathrm{NULL})=\{\mathrm{null}\}
\]

\[
\gamma(\mathrm{NON\_NULL})=\{\text{all non-null String references}\}
\]

\[
\gamma(\mathrm{MAYBE\_NULL})=\gamma(\mathrm{NULL})\cup\gamma(\mathrm{NON\_NULL})
\]

\[
\gamma(\mathrm{UNREACHABLE})=\varnothing
\]

This is a **simplified model** for a single reference variable; real analyzers may track object identity, object fields, exception paths, dynamic types, and much other state.

The key idea is **coverage of possible states**. A label is called "less precise" if it represents **more possibilities**. `MAYBE_NULL` covers both `NULL` and `NON_NULL`, so it does not allow concluding the variable is definitely safe to dereference.

### Information Order, Notation `⊑`

For domains used to **approximate possible behaviors** (*may analysis*), we commonly define:

\[
a \sqsubseteq b \quad \text{when} \quad \gamma(a) \subseteq \gamma(b)
\]

Read as "`a` covers no more possibilities than `b`" or "`a` is at least as precise as `b`". For instance:

\[
\bot\sqsubseteq\mathrm{NULL}\sqsubseteq\top
\quad\text{and}\quad
\bot\sqsubseteq\mathrm{NON\_NULL}\sqsubseteq\top
\]

Meanwhile, `NULL` and `NON_NULL` **are incomparable** in this order: neither set contains the other.

Note: the symbol `⊑` and reading "higher means less precise" reflect the **ordering choice used in this lesson**. Some literature or domains use the reverse order or emphasize facts that must hold (*must analysis*); in such cases, do not carry this intuition over verbatim without checking the definition.

## 2. What Are Top `⊤` and Bottom `⊥`?

In a partially ordered set `(D, \sqsubseteq)`:

- **Top** `⊤` is the greatest element: for all `x ∈ D`, `x ⊑ ⊤`.
- **Bottom** `⊥` is the least element: for all `x ∈ D`, `⊥ ⊑ x`.
- If both exist, they are **unique** in the chosen order structure.

Under the *may*-approximation order above, `⊤` usually represents **all possibilities the domain cannot distinguish further**, while `⊥` represents **no concrete state**. These two interpretations hold strictly only once the domain structure, `γ` function, and ordering have been defined accordingly.

### The Nullness Lattice

A small four-element *lattice*:

```text
                 TOP = MAYBE_NULL
                  /           \
                NULL        NON_NULL
                  \           /
                 BOTTOM = UNREACHABLE
```

You can picture it as a Hasse diagram: edges show coverage relations, with no direct edge between `NULL` and `NON_NULL`. Key properties:

| Value | Concrete state set represented | What can we conclude at the program point? |
| --- | --- | --- |
| `⊥ = UNREACHABLE` | `∅` | No feasible execution path reaches that point **under the analysis model** |
| `NULL` | Only the `null` value | If dereferenced on a path that actually reaches here, there is a certain NPE risk under Java semantics |
| `NON_NULL` | Non-`null` references | Dereferencing will not fail **due to a null receiver**; other errors may still exist |
| `⊤ = MAYBE_NULL` | `null` or non-`null` | Cannot automatically conclude safety; requires a check branch or trusted contract |

**Top is not the "worst business value".** In the nullness domain, it is "may be `null` or non-`null`". By contrast, if an abstract domain has two labels for input trust level, top expresses both trust possibilities. Meaning comes from **the domain**, not from the diagram shape.

**Bottom does not mean `null`, 0, `false`, or a default value.** Those values can be **completely feasible states**. Only `⊥` in the nullness lattice just described means **the empty set of possibilities**.

### Distinguishing Kinds of "Unknown"

When encountering a warning, separate three things:
1. `⊤`: **feasible states exist that the analysis cannot distinguish**, e.g., a variable may be null.
2. `⊥`: **no feasible state exists** at the point under consideration in the model, e.g., a contradictory branch.
3. **Uninitialized / invalid / analysis error:** these are distinct concepts. For example, Java enforces *definite assignment* for local variables; **do not substitute** "unassigned variable" with nullness `⊥` without checking the tool's IR definition.

A particular analysis system may reuse the word "bottom" for *undefined* or adopt a different order. To understand a report, read **the domain's contract** instead of equating every "bottom" label across tools.

## 3. Join and Meet: Two Operations Working with Top and Bottom

If a domain is a lattice, for any two elements `a`, `b` we have:

- **Join** `a ⊔ b`: *least upper bound*, representing the result of **combining possibilities** from two branches for a may analysis.
- **Meet** `a ⊓ b`: *greatest lower bound*, typically representing shared information / narrowing possibilities when applying an additional constraint, if supported by the domain.

For the nullness lattice above:

| Operation | Result | Explanation |
| --- | --- | --- |
| `NULL ⊔ NON_NULL` | `⊤ = MAYBE_NULL` | One branch gives null, the other non-null |
| `NULL ⊔ NULL` | `NULL` | Both branches only have null |
| `NON_NULL ⊔ ⊥` | `NON_NULL` | Unreachable branch adds no possibilities |
| `x ⊔ ⊤` | `⊤` | Merging with all possibilities remains all possibilities |
| `NULL ⊓ NON_NULL` | `⊥` | No value is both null and non-null |
| `x ⊓ ⊤` | `x` | Filtering by a "no extra info" condition leaves unchanged |
| `x ⊓ ⊥` | `⊥` | Cannot additionally satisfy an infeasible condition |

Two useful laws:

\[
x \sqcup \bot = x,\qquad x \sqcup \top = \top
\]

\[
x \sqcap \top = x,\qquad x \sqcap \bot = \bot
\]

Join is central at **CFG merge points** for tracking possibilities. Meet is useful when **filtering state by conditions**, though exact filtering is a **transfer function**: sometimes it reduces possibilities more than a simple meet, or is insufficient to express inter-variable relationships if the domain is too coarse.

## 4. Java Example: Top After Branch Merge and Bottom on Contradictory Branches

Consider:

```java
static int measure(String input, boolean fallback) {
    String value;
    if (fallback) {
        value = "guest";
    } else {
        value = input;
    }

    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Suppose the analysis only knows `input` may be null, and `fallback` is unknown. Steps:

1. At entry, `input`'s state is `⊤ = MAYBE_NULL`.
2. After `fallback == true`, `value` is `NON_NULL` due to string literal `"guest"`.
3. After `fallback == false`, `value` has state `⊤` from receiving `input`.
4. At the merge point: `NON_NULL ⊔ ⊤ = ⊤`. Hence it is **not yet safe** to dereference immediately.
5. The `value == null` branch filters the state to `NULL` and returns early.
6. The path to `value.length()` passes through `value != null`, so `value`'s state is filtered to `NON_NULL`; this call cannot fail due to a null receiver.

An analysis that only pattern-matches "a possibly null variable has a method called on it" without respecting the CFG at steps 5–6 will report a **false positive**.

### When a Path Drops to `⊥`

```java
static void impossible(String value) {
    if (value == null) {
        if (value != null) {
            System.out.println(value.length());
        }
    }
}
```

In the outer branch, `value` is filtered to `NULL`. To enter the inner `value != null` branch, it must simultaneously be `NON_NULL`. The meet is:

\[
\mathrm{NULL}\sqcap\mathrm{NON\_NULL}=\bot
\]

This path is infeasible, and the analyzer can mark the entry state of the inner branch as `⊥`. An accurate path-aware analyzer can skip reporting an NPE on the unreachable statement. In practice, compiler optimizations, expression modeling, and tool precision affect whether infeasible branches are eliminated; one should not assume every analyzer removes them.

### Pitfall: `⊥` at a CFG Point vs. `⊥` of a Single Variable

In whole-program state analysis, an **unreachable state** is usually `⊥` for the **entire environment** at a CFG point. If an implementation represents environments as a map `variable → abstract value`, it must choose a consistent rule for whole-state `⊥`. Do not read `x = ⊥` in one slot and assume every analyzer uses that exact semantics; some designs reserve that symbol for "unassigned", "no data", or a specially typed component.

## 5. Top and Bottom Change Meaning When the Domain Changes

Seeing the same symbol `⊤`, the first question must be: **⊤ of which domain?**

### 5.1. Integer Sign Domain (Sign Analysis)

A sign domain can represent sets of the three signs: negative, zero, positive. With a **subset** model:

\[
S = \{\mathrm{NEG},\mathrm{ZERO},\mathrm{POS}\},\qquad D=\mathcal{P}(S)
\]

The order is **subset inclusion**. Then:

- `⊥ = ∅`: no value is feasible.
- `{NEG}`: value is definitely negative.
- `{ZERO}`: value is definitely 0.
- `{POS}`: value is definitely positive.
- `{NEG, ZERO}`: non-positive value.
- `{ZERO, POS}`: non-negative value.
- `{NEG, POS}`: nonzero, sign unknown.
- `⊤ = {NEG, ZERO, POS}`: value can have **any sign**.

Example:

```java
static int sample(boolean high) {
    int x;
    if (high) {
        x = 9;   // {POS}
    } else {
        x = -2;  // {NEG}
    }
    return x;    // {NEG, POS} after join
}
```

With the subset domain, the join result is `{POS} ∪ {NEG} = {POS, NEG}`, **not yet `⊤`** because the result cannot be 0. However, a **coarser** sign domain with only `NEG`, `ZERO`, `POS`, and `⊤` forces the join to `⊤`. That is **precision loss from domain design**, not because the Java code can return 0.

Do not attach a single meaning "⊤ = all integers" to every numeric domain: in the sign domain, it says **the sign can be anything**, without giving specific values or bounds.

### 5.2. Value Interval Domain (Interval Analysis)

An interval domain expresses `x ∈ [l, u]`. With intervals over mathematical integers:

- `⊥ = ∅`: empty interval, no valid values.
- `[2, 6]`: value belongs to the range 2 through 6.
- `⊤ = [-∞, +∞]`: all mathematical integers in the model.
- `[2, 6] ⊔ [9, 11] = [2, 11]` if join uses the **smallest enclosing interval**.

Example:

```java
int retries = 2;  // [2, 2]
if (enabled) {
    retries = 5;  // [5, 5]
}
// Branch merge point: [2, 5]
```

The interval `[2, 5]` includes 3 and 4, even though the concrete program **can only** produce 2 or 5 here. This is intentional over-approximation to keep the domain small and operations fast.

**Caution with Java `int`:** Java arithmetic has a 32-bit bound and ordinary addition/subtraction can overflow. If an analyzer uses intervals over **mathematical integers** while ignoring wraparound, conclusions about Java addition can be **unsound**. An implementation must model overflow, widen results safely (sometimes to `⊤`), or use a domain suited to finite integers with preconditions guaranteeing no overflow. Hence, `[-∞,+∞]` in a mathematical model and `[Integer.MIN_VALUE,Integer.MAX_VALUE]` in an `int`-value model can both play the role of `⊤` depending on the domain.

### 5.3. Constant Propagation Domain

A sample domain for one variable has the shape:

```text
          TOP = not-a-known-constant
             /   |   \
            0    1    ...    (all concrete constants)
             \   |   /
             BOTTOM
```

- `⊥`: no concrete state reaches the point under consideration (in this may-domain version).
- `CONST(7)`: variable is always 7.
- `CONST(8)`: variable is always 8.
- `⊤`: cannot assert a single constant value.

`CONST(7) ⊔ CONST(7) = CONST(7)`, whereas `CONST(7) ⊔ CONST(8) = ⊤`.

Here `⊤` **is not a "very large value"**; it is the label "no known single constant". Other constant-propagation models may have distinct *uninitialized*, *nonconstant*, or *overdefined* states and define `⊥` differently. Label names have meaning only within that domain's contract.

### 5.4. Taint Domain (Trusted / Untrusted Data)

To analyze security risks, we can use an illustrative domain:

\[
D=\mathcal{P}(\{\mathrm{TRUSTED},\mathrm{TAINTED}\})
\]

| Element | Meaning in the illustrative model |
| --- | --- |
| `⊥ = ∅` | No feasible execution flow reaches here |
| `{TRUSTED}` | Only values classified as trusted under the model |
| `{TAINTED}` | Only values from tainted sources |
| `⊤ = {TRUSTED, TAINTED}` | May be trusted, may be tainted |

**Top does not mean "definitely malicious"**: it is the state where taint has not been ruled out. Under a cautious security policy, `⊤` may need a warning when reaching a sink; however, conclusions about **exploitability** still depend on the data, sanitizers, sink, and actual path.

Meanwhile, many taint tools use a Boolean domain or a set of "taint kinds" with a different order; in some domains `⊤` might be named "tainted" to represent the highest merged state. One cannot assert an engine's abstract values without knowing that engine's domain definition and state transitions.

### Quick Comparison Table

| Described may-analysis domain | `⊥` | Example intermediate elements | `⊤` |
| --- | --- | --- | --- |
| Nullness | Unreachable | `NULL`, `NON_NULL` | May be null or non-null |
| Sign (powerset) | No feasible sign | `{POS}`, `{NEG,ZERO}` | `{NEG,ZERO,POS}` |
| Interval | Empty interval | `[2,5]` | Entire number domain considered |
| Constant | No feasible state | `CONST(7)` | No single constant determined |
| Two-state taint | No feasible path | `{TRUSTED}`, `{TAINTED}` | Trusted or tainted |

**Do not merge** top values from different domains into a single generic "unknown value" without checking what kind of information each represents.

## 6. Product of Multiple Domains: One State Has Many Facets

A practical analyzer may track **nullness**, **numeric intervals**, **taint**, and **reachability** at the same time. In a simple combination via **Cartesian product domain**, information at a location can be recorded as:

```text
VariableState:
  nullness = NON_NULL
  taint    = {TAINTED}
  type     = java.lang.String
```

This means the reference is known to be non-null, yet the data inside may still come from an untrusted source. Being non-null **does not remove taint**; conversely, input validation does not automatically guarantee non-nullness without an appropriate postcondition.

For a product of lattices, join is usually computed **component-wise**:

\[
(a_1,a_2)\sqcup(b_1,b_2)=(a_1\sqcup b_1,\;a_2\sqcup b_2)
\]

However, independent combination can lose **correlations between variables or properties**. For example, `x == y` or "if `x` is null then `flag` is false" cannot be expressed by two independent nullness labels. A *relational domain* or path-sensitive mechanism can retain those constraints at higher cost.

For unreachable CFG states, analysis designs typically have a shared `⊥` for the **entire state**; do not infer from the formal product that "one component `⊥`, other components arbitrary" is always a meaningful feasible state. Practice requires establishing a consistent convention for unreachable.

## 7. Transfer Functions: How the Program Changes Abstract State

The lattice specifies **how states are compared and merged**; a **transfer function** describes how program statements transform information.

Nullness domain examples:

| Statement / condition | State before | State after along matching path |
| --- | --- | --- |
| `s = null;` | Any | `s = NULL` |
| `s = "hello";` | Any | `s = NON_NULL` |
| `s = input;` | `input = MAYBE_NULL` | `s = MAYBE_NULL` |
| True branch of `if (s == null)` | `s = MAYBE_NULL` | `s = NULL` |
| False branch of `if (s == null)` | `s = MAYBE_NULL` | `s = NON_NULL` |
| True branch of `if (s != null)` when `s = NULL` | `s = NULL` | `⊥`: contradictory branch |
| `s.length()` | `s = NON_NULL` | Cannot throw NPE **due to null receiver** |
| `s.length()` | `s = MAYBE_NULL` | Must consider warning and exception branch |

In Java-semantically accurate analysis, evaluation order, short-circuiting, exceptions, and heap mutations also affect transfer functions. For instance, `if (s != null && !s.isEmpty())` reads the receiver at `isEmpty()` only when the left condition is true; an analyzer looking only at AST shape without handling `&&` gets control flow wrong.

### Monotonicity and Soundness

A standard data-flow system requires transfer functions to be **monotone** with respect to the abstract order:

\[
a\sqsubseteq b \implies F(a)\sqsubseteq F(b)
\]

In other words, supplying a broader input must not arbitrarily make the output "more certain" in a way that violates the ordering. For a warning/assertion to be **sound**, the abstraction must cover the concrete behaviors of the statement, including side effects and exception edges considered in the problem.

An approximation can be sound yet **coarse**, because merging many behaviors leads to false positive warnings. Conversely, a model missing cases can reduce warnings yet increase **false negatives**. Soundness is always evaluated **relative to the modeled semantics and scope**, not as a blanket promise that the entire Java application is safe.

## 8. Joins on CFGs, Loops, and Fixed Points

At branch merge points, results from predecessors are combined via join (for forward may-analysis):

\[
IN[B]=\bigsqcup_{P\in pred(B)}OUT[P]
\]

\[
OUT[B]=F_B(IN[B])
\]

With loops, states flowing from the end of the loop back to the loop start must be reconsidered. A **worklist** algorithm typically does:
1. Assign the initial state to the entrypoint; initialize other nodes to `⊥` if computing the solution by propagating upward from bottom.
2. Pick a basic block whose input changed.
3. Apply the transfer function to compute output, then join into successors.
4. Repeat until results stabilize, or use an appropriate convergence technique.

Example:

```java
static int count(int n) {
    int i = 0;
    while (i < n) {
        i = i + 1;
    }
    return i;
}
```

In the interval domain, incrementing `i` around the loop can produce an increasingly wide sequence like `[0,0]`, `[0,1]`, `[0,2]`, ... if the `i < n` constraint is not yet leveraged. When `n` is unknown and the domain contains unbounded intervals, ordinary join iteration may not terminate in finite time.

### Widening and Narrowing

To accelerate/support convergence in domains with infinite ascending chains, some analyzers use **widening** (`▽`). Widening can "jump" from `[0,k]` to `[0,+∞]` when the upper bound keeps increasing. It accepts losing some precision to reach a stable point.

After widening, **narrowing** may be used under suitable conditions to refine the result. Not every analyzer, every domain, or every loop requires widening. In a finite domain such as the four-element nullness lattice, monotone iteration over finitely many CFG points converges without widening.

Important: `⊤` appearing after widening **does not necessarily mean a real variable can take every value**; it may indicate the analyzer lost enough information that it can no longer narrow the set of possibilities within the domain used.

## 9. "May" and "Must": Orderings Can Invert Intuition

So far, all examples mainly used **may-analysis with inclusion order**: moving up indicates **more possible behaviors**, `⊤` is all-encompassing, `⊥` is empty.

In a **must-analysis**, the question differs: "What must hold on **every** path?" Examples are *definitely initialized* or expressions definitely already evaluated on every path. At a branch merge point, we usually take the **intersection** of facts present on all predecessors, rather than the union of facts holding on just one branch.

If the domain is sets of "guaranteed-true properties" and still uses **ordinary set inclusion order**, then:
- Larger sets contain **more guaranteed facts**.
- The empty set expresses **no property guaranteed yet**.
- Intersecting two sets keeps what **both branches guarantee**.

If a text **inverts the order** to fit its solver framework, the labels `⊤`/`⊥` and phrasing of "more/less information" can flip. For example, with sets of facts and **reverse inclusion** order, the top element of that order can be **the empty set**, while bottom is **the set of all facts**. There is no contradiction: **top and bottom are concepts of the ordering**, not immutable names for a business meaning.

A safe question when reading an algorithm is: **"Which relation defines `a ⊑ b`; what are join/meet; what concrete states are represented?"**. Only after answering all three should you deduce the meaning of `⊤` and `⊥`.

## 10. False Positives, False Negatives, and Reading Warnings

### When `⊤` Causes a Warning That May Not Be a Real Bug

```java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Before the condition, `input` may have nullness `⊤`. After the early-return branch, the path to `length()` is `NON_NULL`, so a sufficiently path-sensitive nullness rule will not warn about an NPE there.

If a tool only attaches `MAYBE_NULL` per variable without filtering by branch, it may warn even though the actual path is safe. This is **precision loss** in the model, not necessarily a product defect.

### When an Assumption Turns `⊤` into an Incorrectly Safe State

```java
static int risky(String input) {
    return input.length();
}
```

If the parameter comes from outside without a strong contract, starting at `MAYBE_NULL` is appropriate. An analyzer that assumes every `String` parameter is non-null or every validation annotation is always enforced at runtime may miss the NPE path. Fewer warnings does not mean more accurate analysis; **warranted evidence** is needed for filtering operations.

### When `⊥` Is Merely the Result of Missing Paths in the Model

A tool that does not model framework callbacks, reflection, dependency injection, or external callers may mark a method as **unreachable** from the current entrypoint set (`⊥` at entry). That means "unreachable **in the constructed call graph**", not proof that the method can never run in the real application.

Security warnings depending on **source–sink** tracking require modeling data sources such as requests and framework dispatch paths. Accidentally omitting an entrypoint can create a spurious `⊥` state that causes the tool to **miss** a vulnerability. Therefore, absence of warnings must be read relative to entrypoint scope, dependencies, and enabled rules.

### Checklist for Reading Domain Results

| Question | Why it is needed |
| --- | --- |
| Which domain is applied: nullness, sign, interval, constant, taint, or product? | Determine the meaning of each label |
| What is the ordering relation `⊑`? | Correctly identify top, bottom, join, and meet |
| Does `⊥` mean "unreachable" or a separate uninitialized/undefined label? | Avoid confusing an abstract state with a runtime value |
| How are method entry/variable states initialized? | Know completeness of entrypoints and assumptions |
| Does the analyzer distinguish branches, aliasing, exceptions, overflow, or interprocedural calls? | Understand causes of precision loss |
| Did Top arise from unknown input, join, or widening? | Read the source of lost information accurately |
| Which preconditions allow a definite conclusion, and which are only "may"? | Triage warnings without conflating them with proven bugs |
| Is there a test/trace/counterexample confirming the path? | Validate conclusions and adjust models |

## 11. Bringing This Knowledge into Java IDEs, Builds, and CI

In IDEs, nullness or constant-propagation analyses can show immediately that a variable transitions from `MAYBE_NULL` to `NON_NULL` after a check. When seeing a warning, inspect **the conditional path** first, then decide whether adding annotations or suppressions makes sense.

At build time, source/bytecode analyzers such as Error Prone, PMD, SpotBugs, or specialized SAST engines have **varying levels of support for abstract domains and data-flow analysis**. Do not assume all of them share the four-valued nullness lattice, or that all implement widening and taint analysis. Lattice ideas may be core to an engine, or only surface indirectly through warning types and path reasoning.

In CI, record:
- Java, analyzer, rule, and library-model versions.
- Scope of source/bytecode, modules, entrypoints, dependencies, and framework configurations included in analysis.
- Warning severity, confidence, and relevant paths.
- Baseline of existing issues, false-positive verification results, and tests for reproduced bug paths.
- Documentation of changes to analysis depth or time limits if they affect precision.

The best reading flow goes from **abstract value kind** to **state transitions**, **path conditions**, and **concrete evidence**. Do not block a merge just because you see the word "TOP", nor delete a warning just because of "BOTTOM": these are **mathematical symbols with domain-dependent semantics**.

## 12. Self-Check: Reasoning About Top/Bottom by Domain

**Question 1.** In the four-element nullness lattice, compute `NULL ⊔ NON_NULL` and `NULL ⊓ NON_NULL`. What do the two results indicate?

**Question 2.** In the subset sign domain `{NEG,ZERO,POS}`, what is the join of `{NEG}` and `{POS}`? Why is it not necessarily `⊤`?

**Question 3.** In the interval domain, what is the join of `[1,3]` and `[7,9]`? Does the joined interval show that 4, 5, or 6 ever occurred in a concrete run?

**Question 4.** A Spring entrypoint is not recognized by the call graph and the analyzer records `⊥`. Is there enough basis to conclude the HTTP route never executes?

**Question 5.** A tool sees a variable in state `MAYBE_NULL` before `if (value == null) return;`, yet still warns about an NPE at `value.length()` afterward. Name a possible cause related to domain precision or the CFG.

**Question 6.** In the domain "sets of definitely true facts", do join/meet and top/bottom keep the exact same interpretation as in a may-analysis ordered by possibility inclusion? Point out what must be checked.

### Suggested Answers

1. `NULL ⊔ NON_NULL = MAYBE_NULL = ⊤`, because combining both possibilities may be null or non-null. `NULL ⊓ NON_NULL = ⊥`, because no reference is simultaneously null and non-null.
2. `{NEG, POS}`. The subset domain can still express "nonzero"; only a coarser sign domain lacking that set would have to round up to `⊤`.
3. `[1,9]`. No: 4–6 are values **introduced by over-approximation**, not evidence of an actual run.
4. No. `⊥` reflects unreachability **in the current model**; the entrypoint may be missed due to proxies, reflection, or framework callbacks.
5. The analyzer might not refine branches accurately enough, ignore the return edge, lose information after a join, or use a purely per-variable rather than path-sensitive model. Inspect the warning explanation, configuration, and actual CFG.
6. One cannot infer from symbol names alone. You must check **the ordering on facts**, the merge operation at branches, and the concrete meaning of each element; must-analysis may take **intersection of guarantees**, and texts may use reverse order.

**Remember:** `⊤` is the **greatest element under the defined order**, and `⊥` is the **least element**. In *may* domains ordered by state inclusion, they typically represent **all possibilities** and **no feasible state** respectively; however, concrete labels like `MAYBE_NULL`, `{NEG,ZERO,POS}`, or `[-∞,+∞]` depend entirely on the domain. Reliable Java static analysis requires understanding the lattice, transfer functions, CFG, library/framework assumptions, and the degree of approximation behind each warning.
