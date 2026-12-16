# Trade-offs Between Simple Representation Domains and Relational Domains

In **abstract interpretation**, a static analyzer replaces a program's set of possible states with a smaller, computable representation. Choosing that representation determines two important things: **which properties the tool can prove** and **how much time and memory it must spend to prove them**.

For example, if a tool knows `x` lies between 0 and 10 and `y` lies between 1 and 11, can it conclude `y > x`? **Not yet**: two independent intervals also allow the state `x = 10, y = 1`. Yet if the tool also retains the relationship **`y = x + 1`**, the conclusion becomes obvious.

That is the difference between **non-relational domains** and **relational domains**. This is a foundational design choice in static analysis tools for Java source code and bytecode, especially when finding arithmetic bugs, checking boundary conditions, reasoning about data flow, and triaging potential *false positives*.

After this lesson, you will be able to:

1. Explain abstract domains and the meaning of **sound over-approximation**.
2. Distinguish sign, interval, and parity/congruence domains from domains that retain constraints across multiple variables.
3. Read relationships of the form `x - y ≤ c`, `x + y ≤ c`, and general linear constraints.
4. Hand-trace an example at a branch merge point to see how simple domains produce redundant warnings.
5. Choose precision appropriate to analysis cost, loops, Java numeric types, and needs in IDEs, builds, and CI.

## 1. What Information Does an Abstract Domain Retain?

A Java program can run on very many inputs. At a code point, we call the set of all states that can occur the **concrete state set**. Instead of enumerating them, static analysis represents an **abstract state** using signs, numeric intervals, label sets, systems of inequalities, etc.

Consider a concrete state set of two integer variables:

```text
S = { (x=0, y=1), (x=1, y=2) }
```

That same set `S` can be represented at multiple levels:

| Representation | What is retained | States added |
| --- | --- | --- |
| Sign domain | `x ≥ 0`, `y > 0` | Allows `x` and `y` to be many other positive numbers. |
| Interval domain | `x ∈ [0,1]`, `y ∈ [1,2]` | Allows `(x=1,y=1)` even though it is not in `S`. |
| Difference constraints domain | `x ∈ [0,1]` and `y - x = 1` | Preserves a tighter relationship between `x` and `y`. |
| Exact finite set | Only the two pairs in `S` | Adds no states, yet scales poorly to large data. |

**A conservative approximation must cover every real state** in the model considered. If `γ(a)` is the concrete state set described by abstract value `a` (*concretization*), the intuitive requirement is:

\[
S \subseteq \gamma(a).
\]

The interval domain above covers `S` yet includes `(1,1)`. That is a **spurious state** caused by losing correlation information, not real program data.

The more precise a domain is for a given problem, the closer `γ(a)` is to the set of reachable states. However, **more precise does not always mean better**: more complex representations can make scanning a large Java project take excessive time and memory.

> **Scope:** "Soundness" here is understood within the semantic model supported by the analyzer. If a tool ignores overflow, reflection, exceptions, or key library calls, a mathematically very precise domain can still give wrong results about real Java programs.

## 2. Simple Domains: Treating Each Variable Relatively Independently

**Non-relational** domains store information per variable without storing sufficient relationships across variables. States typically look like:

```text
state = {
    x -> property of x,
    y -> property of y,
    z -> property of z
}
```

### 2.1. Sign Domain

The sign domain can distinguish `NEGATIVE`, `ZERO`, `POSITIVE`, along with combinations or unknown states. For example, given:

```java
static long absoluteLike(long value) {
    if (value >= 0) {
        return value;
    }
    return -value;
}
```

A simple sign domain can reason about each branch of `value`. Yet for `long`, `-Long.MIN_VALUE` **remains negative** due to overflow, so a conclusion "the result is always non-negative" based on mathematical integers is invalid for Java. Accurate analysis must model `long` semantics or have a precondition excluding that value.

The sign domain is useful when checking whether a value can be negative, 0, or positive, yet cannot accurately express bounds such as `0 ≤ count ≤ 100`.

### 2.2. Interval Domain

The interval domain attaches a lower bound and an upper bound to each variable:

\[
x \in [l_x,u_x],\qquad y \in [l_y,u_y].
\]

Example:

```java
static int addBonus(int score) {
    if (score < 0 || score > 100) {
        throw new IllegalArgumentException("invalid score");
    }
    return score + 5;
}
```

On the normal execution branch after the check, one can infer `score ∈ [0,100]` and result in `[5,105]`. This kind of information fits the interval domain very well. Because the input bounds are small, this addition also does not overflow `int`.

The interval domain is very useful for detecting divisions that could take a 0 denominator, checking indices against fixed bounds, or bounding arithmetic results. However, it has a fundamental limitation: two variables can have **accurate individual intervals** while the relationship between them is lost.

### 2.3. Parity and Congruence Domains

The parity domain records a variable as `EVEN`, `ODD`, or unknown. The **congruence domain** is more general, for example:

\[
x \equiv 2 \pmod{4}.
\]

This domain can prove that a check `x % 2 == 0` always holds in certain contexts—something an interval domain `x ∈ [0,100]` cannot prove.

**Key takeaway:** "simple" does not mean "useless". A simple domain *well-matched to the property being checked* can outperform an expensive relational domain that does not track the right kind of information.

## 3. When Relationships Between Variables Must Be Retained

**Relational domains** describe constraints involving two or more variables simultaneously. Instead of knowing only `x ∈ [0,10]` and `y ∈ [1,11]`, the tool can record `y - x = 1`.

### 3.1. Difference-Bound Matrices (DBM)

The **difference-bound** domain represents inequalities of the form:

\[
x_i - x_j \leq c
\]

where `c` is a constant. Two inequalities:

\[
y-x \leq 1,\qquad x-y \leq -1
\]

together are equivalent to `y = x+1`. By introducing a dummy zero variable, this domain can also express unary bounds such as `x ≤ 10` or `x ≥ 0`.

The name **DBM** comes from storing difference bounds in a matrix. Operations like transitive *closure* deduce indirect bounds; for instance, from `x-y ≤ 3` and `y-z ≤ 2` one deduces `x-z ≤ 5`.

### 3.2. Octagon Domain

The **octagon** domain represents constraints of the form:

\[
\pm x_i \pm x_j \leq c.
\]

It expresses difference constraints like `x-y ≤ 3`, and adds sums such as `x+y ≤ 10` or `-x-y ≤ -5`. It can therefore be useful when the sum of two variables must stay within a limit.

Octagons can express more relationships than intervals and difference bounds, yet **do not** represent arbitrary systems of linear inequalities exactly.

### 3.3. Convex Polyhedra Domain

The **convex polyhedra** domain can store systems of linear inequalities:

\[
a_1x_1+a_2x_2+\cdots+a_nx_n\leq c.
\]

For instance:

\[
2x+3y\leq 30,\qquad x\geq0,\qquad y\geq0.
\]

It is more flexible than intervals, DBMs, and octagons for linear constraints. However, intersection, convex hull, variable projection, and widening can become very expensive as the number of variables or constraints grows. Convex polyhedra also cannot accurately describe a **non-convex union** of state sets without additional representations.

### 3.4. Expressiveness Is Not an Absolute Dominance Order

| Property needed | Interval | DBM | Octagon | Convex Polyhedra |
| --- | --- | --- | --- | --- |
| `0 ≤ x ≤ 10` | Yes | Yes | Yes | Yes |
| `y = x + 1` | Not directly | Yes | Yes | Yes |
| `x + y ≤ 10` | Not directly | Not in general | Yes | Yes |
| `2x + 3y ≤ 30` | Not directly | Not in general | Not in general | Yes |
| `x % 2 == 0` | Not in general | Not in general | Not in general | Not in general |
| Nonlinear relation `z=x*y` with varying `x,y` | Not exact in general | Not exact in general | Not exact in general | Not exact in general |

"Not directly" does not mean a tool cannot **infer bounds indirectly** from individual variables in easy cases. For example, `x ∈ [0,1]` and `y ∈ [5,6]` already suffices to prove `y > x` without storing a relation. The table compares **exact expressiveness of each domain family**, not absolute limits of every analyzer using them.

## 4. Running Example: Information Lost at a Branch Merge Point

Consider the Java method below:

```java
static int chooseAndCheck(boolean chooseFirst) {
    int x;
    int y;

    if (chooseFirst) {
        x = 0;
        y = 1;
    } else {
        x = 1;
        y = 2;
    }

    if (y <= x) {
        throw new IllegalStateException("unexpected order");
    }
    return y;
}
```

On both branches, **`y = x + 1`**; hence the condition `y <= x` is never true in this program. Let us see what happens when an analyzer uses two different domains.

### 4.1. Paths and the Merge Point

```mermaid
flowchart TD
    A["Entry"] --> B{"chooseFirst?"}
    B -->|true| C["x = 0; y = 1"]
    B -->|false| D["x = 1; y = 2"]
    C --> E["Join: check y <= x"]
    D --> E
    E -->|true| F["throw IllegalStateException"]
    E -->|false| G["return y"]
```

The concrete state set at the merge point is:

```text
S = { (x = 0, y = 1), (x = 1, y = 2) }
```

### 4.2. Computing with the Non-Relational Interval Domain

Each branch holds simple constants:

| Location | Interval of `x` | Interval of `y` |
| --- | --- | --- |
| End of `chooseFirst == true` branch | `[0,0]` | `[1,1]` |
| End of `chooseFirst == false` branch | `[1,1]` | `[2,2]` |
| After **join** | `[0,1]` | `[1,2]` |

In the interval domain, join is computed **per variable**:

\[
[a,b]\sqcup[c,d]=[\min(a,c),\max(b,d)].
\]

The result `x ∈ [0,1], y ∈ [1,2]` also permits the spurious pair `(x=1,y=1)`. This pair makes `y <= x` true. Therefore, a simple interval analysis is insufficient to prove the `throw` branch unreachable.

If a tool warns "may enter error branch" solely because of that spurious state, it may be a **false positive caused by losing correlation at join**. That warning does not assert real Java will execute that branch.

### 4.3. Computing with the Relational DBM Domain

On both branches:

\[
y-x=1.
\]

That is, both constraints `y - x ≤ 1` and `x - y ≤ -1` hold. When merging the two states, a suitable DBM can still retain:

```text
x in [0, 1]
y in [1, 2]
y - x <= 1
x - y <= -1
```

The last two inequalities guarantee `y-x=1`. The error branch condition `y<=x` is equivalent to `y-x<=0`, contradicting `y-x=1`. Hence the relational analyzer can prove:

```text
IN[throw-branch] = unreachable
```

In this example, the DBM domain is strong enough to eliminate a spurious path that the interval domain had to retain. A general polyhedra domain is unnecessary when the target property involves only **differences between two variables**.

### 4.4. Same Structure, Different Relationship

If the two branches assign:

```java
if (chooseFirst) {
    x = 0;
    y = 10;
} else {
    x = 10;
    y = 0;
}
```

The shared relationship is `x + y = 10`. Intervals get `x,y ∈ [0,10]`; pure difference-form DBMs cannot retain that sum equality in general; **octagons** or **convex polyhedra** can.

Conversely, if two branches produce the two points `(0,0)` and `(2,2)`, a convex polyhedron can preserve `x=y` yet will still include `(1,1)` in its convex hull. To preserve discreteness `x∈{0,2}`, a different kind of information is needed (e.g., finite sets, congruences, or path splitting). **Relational domains do not automatically preserve every detail of the branches.**

## 5. Computational Cost and Precision

In practice, the strongest domain is rarely used across an entire program. Cost grows with **the number of tracked variables, CFG edges, loop iterations, call complexity, and the abstract domain**.

| Domain | Information represented | Typical cost | Risk of precision loss |
| --- | --- | --- | --- |
| Per-variable sign / nullability | A few labels per variable | Small, easy to propagate | Stores no arithmetic relations; may merge states early |
| Interval | Two bounds per variable | Often near-linear in variable count for storage and basic ops | Loses inter-variable correlation; multiplication/division and complex branches can be coarse |
| Congruence | Residue-class descriptions | Usually fairly compact in common domains | Does not retain full bounds and other relations |
| DBM / difference-bound | Bounds on `x_i-x_j` | Memory typically `O(n²)`; matrix closure typically `O(n³)` | Cannot express sums and arbitrary linear coefficients |
| Octagon | Bounds on `±x_i±x_j` | Matrix typically `O(n²)`; closure typically `O(n³)` | Cannot express all linear constraints |
| Convex polyhedra | General linear inequality systems | Can be very expensive; some ops grow exponentially in worst case | Does not accurately express nonlinearity, congruences, non-convex unions |

Here `n` is the number of arithmetic variables included in the relational domain. Cost figures are **typical characterizations**, not guarantees for any specific library or operation. For example, an implementation may use sparse matrices, variable packing/partitioning, caching, cutoff limits, or compute closure lazily; whole-project analysis also incurs call-graph, heap, and merge costs.

### 5.1. Why Can Adding One Variable Be Expensive?

With intervals, adding variable `z` usually adds only two bounds for `z`. With DBMs, adding `z` also introduces possible relationships between `z` and **every already-tracked variable**. As variable count grows, the number of pairs and inference volume grow rapidly.

For a method with 5 arithmetic variables, relational analysis may be quite affordable. Yet putting all object fields, parameters, temporaries, and aliases across many methods into one constraint system can push time and state-management complexity beyond what continuous IDE checking can tolerate.

### 5.2. Precision Must Be Measured Against the Property to Prove

A polyhedra domain strong on linear inequalities still does not know `x` is even unless paired with a congruence domain. A very simple interval domain suffices to prove `denominator∈[1,10]`, hence no division by 0.

Start from the **rule's query**:

- Checking `arrayIndex < arrayLength` often benefits from keeping *index–length* relationships, especially when both change together.
- Checking `x != null` needs a nullability domain and heap/call models; arithmetic polyhedra do not solve it by themselves.
- Checking `x % 2 == 0` requires congruence information or equivalent analysis.
- Checking `price + shipping <= budget` may need a domain retaining sums when individual intervals are insufficient.
- Data paths from HTTP requests to SQL require source/propagation/sink models and usually taint analysis; upgrading from intervals to octagons will not detect injection.

## 6. Trade-offs Also Come from Join, Loops, and Widening

That a relational domain **can express** a constraint does not guarantee the algorithm **preserves** it at every step. Precision is also affected by branch merging, domain widening, calls, and path-sensitivity choices.

### 6.1. Join and Convexity

For intervals, join is the smallest enclosing interval containing the two input intervals. For convex polyhedra, join usually uses the **convex hull** of the two polyhedra. When the real result set is non-convex, the convex hull must include intermediate points.

```text
Branch A: (x=0, y=0)
Branch B: (x=2, y=2)

Convex hull also contains (x=1, y=1), though this is a state from neither branch A nor B.
```

To retain "A **or** B", an analyzer may need a **disjunctive domain** (unions of states), or to keep branches separate longer. That increases state count; in the worst case, path count can grow exponentially.

### 6.2. Widening in Loops

```java
static long countUp(long upper) {
    long x = 0;
    while (x < upper) {
        x++;
    }
    return x;
}
```

An interval analysis assuming unbounded mathematical arithmetic might see growing approximations `[0,0]`, `[0,1]`, `[0,2]`, ... at the loop head. To avoid infinite iteration on unbounded domains, the tool can use **widening** to push the upper bound to `+∞` (or a larger approximation) and afterward use **narrowing** or loop conditions to refine if the algorithm supports it.

In this particular example, `x` starts at 0 and increments only when `x < upper` with `upper` within `long` range, so the loop **does not cause `long` overflow**; when `upper <= 0`, the loop does not run. Still, coarse widening can discard the finite bound before the analyzer uses the termination condition to refine. For other loops lacking tight bounds checks, overflow must still be checked before applying mathematical-integer reasoning to `long`.

Relational domains also need convergence mechanisms and commonly **lose some constraints due to widening**. Upgrading the domain therefore does not guarantee every warning will vanish.

### 6.3. Path Sensitivity and Call Context

**Path sensitivity** and **context sensitivity** are choices orthogonal to numeric domain families. An engine using intervals yet keeping two branches separate can prove some properties that a relational engine merging branches early cannot prove.

Similarly, if a method receives `x` from multiple callers with different contracts, even a DBM domain can lose information if call contexts are merged too early.

Effective precision is the product of **domain + control-flow model + path sensitivity + call/heap model + convergence algorithm**.

## 7. Semantic Caveats Specific to Java

Many relational domains are presented over **mathematical** integers or reals. Java has semantics that must be accounted for:

| Java feature | Consequence for analysis conclusions |
| --- | --- |
| `int`, `long` overflow | `x + 1 > x` is not always true; `Integer.MAX_VALUE + 1` becomes `Integer.MIN_VALUE`. |
| Numeric casts | Casting `long` to `int` can drop bits; linear relations before the cast may no longer hold. |
| `float`/`double` | Have `NaN`, `±Infinity`, signed zero, and rounding errors; standard real-number reasoning is not automatically valid. |
| Library calls | A call may have side effects, exceptions, or unmodeled contracts. |
| References and aliasing | `a.value` and `b.value` may refer to the same location if `a == b`; relations between *local variables* are not enough for the heap. |
| Concurrency | Other threads can mutate shared state; relations inferred in a sequential model need extra assumptions. |
| Exceptions and short-circuiting | CFG/IR must preserve control edges, `finally`, and evaluation order. |

### An `int` Overflow Counterexample

```java
static boolean isGreater(int x) {
    int y = x + 1;
    return y > x;
}
```

If `x == Integer.MAX_VALUE`, `y == Integer.MIN_VALUE` and the result is `false`. An analyzer storing `y-x=1` over mathematical integers while ignoring overflow will wrongly conclude the result is always `true`.

When guarded:

```java
static boolean isGreaterWhenSafe(int x) {
    if (x == Integer.MAX_VALUE) {
        throw new IllegalArgumentException("overflow would occur");
    }
    int y = x + 1;
    return y > x;
}
```

On paths that **complete normally**, the addition does not overflow and `y > x` holds. The guard condition is part of the **contract** to analyze; a relational domain's ability to hold a mathematical equality does not replace this check.

For `float` or `double`, comparisons must also account for `NaN`: inequalities like `x <= y` can all be false when an operand is `NaN`. Hence one must not assume rules of real-number intervals apply intact to every Java type.

## 8. Choosing Domains in a Practical Analyzer

An analyzer's goal is to be **precise enough to emit useful warnings at acceptable cost**. An effective strategy is often:

1. **Identify the property and warning source.** Does the rule check range bounds, two-variable relations, total budget, modulo conditions, or sensitive data?
2. **Use the cheapest domain capable of expressing the property.** Start with nullability, sign, interval, congruence, or small state sets if sufficient.
3. **Upgrade only where relationships are needed.** For example, keep `index < length` constraints around array traversal logic, rather than putting every project variable into a global polyhedron.
4. **Partition related variables.** Weakly interacting variables can be analyzed separately; be careful not to miss cross-partition correlations.
5. **Bound cost.** Set time/memory budgets or constraint limits, choose suitable widening, and fall back to conservative state when budget runs out rather than claiming safety.
6. **Measure on real code.** Compare confirmed warnings, false positives, scan time, memory usage, and missed real bugs.

### 8.1. Combining Multiple Domains

A **product** of domains can hold information from multiple viewpoints. Example:

```text
Intervals:    x in [0, 100]
Congruences:  x is even
```

Both facts are stored; a **reduced product** also exchanges information between domains to eliminate infeasible states. For instance, if the interval narrows to `[3,3]` while the congruence domain requires `x` even, the analyzer can conclude the state is unreachable if reduction is implemented appropriately.

Similarly, intervals + DBMs can combine unary bounds and difference relations. However, combining domains does not guarantee low cost; it can add reduction steps and complicate merges.

### 8.2. Tiered Analysis Across IDE, Build, and CI

| Execution stage | Typical reasonable balance |
| --- | --- |
| **IDE** | Syntax, type, nullability, and simple-domain checks for fast feedback; local relational analysis when cheap. |
| **Build** | Method-level dataflow or compiled bytecode analysis with full classpath and API contracts. |
| **CI / pull request** | Can allocate more budget to critical rules and relational analysis on changed code; use evidence to decide which warnings block integration. |
| **Deep scan** | Increase scope, path/context sensitivity, and relational domains where required, with timeout handling strategies. |

These configurations are **design suggestions**, not claims that any particular Java tool uses DBMs, octagons, or polyhedra out of the box. Some tools use symbolic execution, SMT, SSA, custom domains, or heuristics. Check actual tool documentation and configuration; running `mvn verify` or `gradlew check` only triggers plugins/tasks wired into the build.

## 9. Reading Warnings Based on What Information Was Lost

When a tool reports that a dangerous branch **may** execute, trace:

- **Per-variable values:** which interval/null flag/taint does the tool know at the use site?
- **Inter-variable relationships:** is there an invariant like `y=x+1`, `index<size`, or `sum=price+shipping` that the domain does not store?
- **Branch merge points:** did a join create value pairs that never occur together?
- **Loops:** did widening drop useful bounds or constraints?
- **Java semantics:** does the conclusion assume no overflow, no exceptions, or no heap mutation?
- **Evidence from real code:** can the bug be reproduced with valid inputs, or is the reported branch provably infeasible under the contract?

If a warning is a false positive due to missing correlation, good options may include **providing contracts/invariants**, restructuring code to make invariants explicit, using a more suitable checker, or suppressing **only that specific warning** with justification. Do not alter valid logic solely to silence a warning.

Conversely, **no warnings** is also not proof of safety when an engine has limits on numeric types, calls, bytecode, interprocedural analysis, or library models. Stronger domains improve only part of the problem.

## 10. Exercises and Solutions

### Exercise 1. Interval or Difference Relation?

```java
int x;
int y;
if (flag) {
    x = 2;
    y = 5;
} else {
    x = 7;
    y = 10;
}
if (y <= x) {
    reportProblem();
}
```

**Questions:** Which intervals does the interval domain infer? Which relation does the DBM domain preserve? Can `reportProblem()` actually execute?

**Solution:** Intervals get `x∈[2,7]` and `y∈[5,10]`, still allowing `x=7,y=5` and failing to prove `y>x`. Both branches have `y-x=3`; DBM can preserve this equality, proving `y<=x` cannot hold. With these assignments and no other effects, `reportProblem()` cannot execute.

### Exercise 2. Picking a Domain Matching the Invariant

For each property below, which domain is the direct fit?

1. `0 <= attempts <= 3`.
2. `end - start <= 50`.
3. `x + y <= 100`.
4. `2*x + 3*y <= 100`.
5. `x % 2 == 0`.

**Solution:** (1) Interval; (2) DBM; (3) Octagon; (4) Polyhedra; (5) Parity/congruence. Stronger domains can express some properties of weaker ones, yet there is no need to pay that cost if a simpler domain already proves the target property.

### Exercise 3. When Convex Polyhedra Still Lose Information

Two branches produce `(x=0,y=0)` or `(x=2,y=2)`.

**Question:** Can a convex polyhedra domain preserve `x=y`? Can it prove `x != 1` from the convex hull alone?

**Solution:** It can preserve `x=y` because every point on the segment connecting the two states satisfies `x=y`. It cannot prove `x!=1` from that convex hull because `(1,1)` lies in the convex hull even though it is not a real state. A discrete, congruence, or branch-splitting domain is needed to retain further detail.

### Exercise 4. Trade-off with Java Overflow

```java
static boolean test(int n) {
    int m = n + 1;
    return m > n;
}
```

**Question:** Can the mathematical constraint `m=n+1` be used to prove the result is always true?

**Solution:** No. When `n == Integer.MAX_VALUE`, addition overflows to `Integer.MIN_VALUE`, so the result is `false`. The analyzer needs a bitvector mathematical model or non-overflow precondition check. A relational domain over unbounded integers without Java type semantics can be unsound for this property.

### Exercise 5. Does a Stronger Domain Solve Every Warning?

An analyzer using intervals frequently misreports on `index < length`. The team switches to DBMs, yet the warning persists when `length` is a mutable field modified through a library call.

**Question:** Why was changing domains not enough?

**Solution:** DBM can keep `index-length<0` **if** the engine knows their values and updates. If `length` changes via aliasing or an unmodeled call, the analyzer must still treat the relation as uncertain. Heap models, call contracts, or ownership/mutation information are also needed.

### Exercise 6. Balancing Cost in CI

A large project has many arithmetic-bounds warnings. Project-wide polyhedra exceeds the scan budget, while intervals run very fast yet report false positives in several index-computing methods.

**Question:** What approach balances precision and cost?

**Solution:** Keep intervals for most rules/variables, enable relational analysis on variable clusters in index/length-related methods, bound variable counts and time, and use widening or conservative fallbacks when needed. Measure useful warnings and resource consumption on real code before expanding scope.

## 11. Summary

1. **Non-relational domains** such as per-variable signs, intervals, and congruences typically have low cost, yet easily lose invariants spanning multiple variables.
2. **Relational domains** store constraints across variables: DBMs for differences, octagons for simple differences/sums, polyhedra for general linear inequality systems.
3. At **join**, intervals can create spurious states by merging bounds independently; relational domains can eliminate some false positives if they retain the relevant invariant.
4. **Being able to express a relation does not guarantee preserving every path**: convex hulls, widening, merged call info, and unsupported nonlinearity can still lose precision.
5. **Cost grows with expressiveness and variable count**. Choose domains based on the property to prove, budget, and tool execution stage.
6. **Java semantics must be accurate:** overflow, casts, floating-point, aliasing, exceptions, and libraries can invalidate conclusions even with a strong mathematical domain.
7. When reading a warning, ask **which inter-variable constraint was lost and why** before modifying code or judging a false positive.

**Conclusion:** There is no single abstract domain optimal for every program and every rule. Simple domains let analysis scale; relational domains enable proving invariants that simple domains miss. The value of a Java static analysis tool lies in choosing an abstraction level **sound enough, precise enough, and fast enough** for the property under inspection across IDE, build, and CI.
