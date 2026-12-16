# Relational vs. Non-Relational Analysis

When inspecting Java code, a static analysis tool might know `x ∈ [1, 10]` and `y ∈ [1, 10]`. Yet that information **cannot answer** the question “is `x` always equal to `y`?”. Two variables with the same value range can still hold different values; or they may always be equal because they were computed identically. To tell them apart, the analyzer must decide whether to **track relationships between variables** in its abstract state.

That is the difference between **non-relational analysis** and **relational analysis**. Within the **Analysis Sensitivity** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, this topic explains why an analyzer that already knows individual variable ranges can still emit false warnings for division by zero, infeasible conditions, or array accesses—and why raising precision trades off runtime and memory on source code, bytecode, IDEs, builds, or CI.

This lesson focuses on **relationships between variable values**, while connecting to CFGs, data flow, abstract interpretation, aliasing, Java methods, and security warnings. One should not equate “relational” with every technique containing the word “sensitivity”: value relationships, path sensitivity, context sensitivity, and heap sensitivity are distinct design axes.

## Learning Objectives

After this lesson, you will be able to:

1. Interpret **non-relational domains** and **relational domains** via the concrete state sets they represent.
2. Work through an example by hand where per-variable intervals retain spurious possibilities, whereas relationships `x == y` or `x - y = 1` allow pruning infeasible paths.
3. Distinguish **constant/sign/interval** domains from **equality, difference constraints, octagons, and polyhedra**, and understand each domain's limits.
4. Explain how **assignments**, **conditions**, **joins**, **loops**, and **widening** create, narrow, or lose relationships.
5. Recognize scenarios involving array bounds, Java overflow, aliases, and method calls that require more than two independent intervals.
6. Evaluate false positives and precision costs when configuring analysis tools in IDEs, builds, and CI.

## 1. Non-Relational State and Relational State

### 1.1. Non-Relational Analysis Tracks Each Variable Independently

A typical non-relational domain stores **an independent abstract value per variable**. With an interval domain:

```text
x ∈ [1, 2]
y ∈ [1, 2]
```

This information permits the following combinations:

```text
(x, y) = (1,1), (1,2), (2,1), (2,2)
```

Even if the actual program can only produce `(1,1)` or `(2,2)`, two separate intervals cannot rule out `(1,2)` and `(2,1)`.

**Strength:** relatively cheap to store and compute; suitable for many rules checking bounds of a single variable, such as `x >= 0` or nullable variables. **Weakness:** when comparing **two variables**, spurious combinations can introduce infeasible paths and warnings.

### 1.2. Relational Analysis Tracks Constraints Between Variables

A relational state can additionally record:

```text
1 ≤ x ≤ 2
1 ≤ y ≤ 2
x == y
```

Then the described set of integer pairs shrinks to:

```text
(x, y) = (1,1), (2,2)
```

The relation `x == y` eliminates cases like “`x=1, y=2`” or “`x=2, y=1`”. This property is helpful when code contains `if (x != y)`, `x - y`, or checks that an array index equals length minus one.

**Relational analysis does not have to enumerate every concrete state.** It can use a few inequalities or equations to describe **a large set of states**. Precision depends on **which kinds of relations the domain supports**, not just the label “relational”.

### 1.3. State Sets and Concretization

Write `σ#` for an abstract state and `γ(σ#)` for the set of concrete states it can represent.

For the non-relational interval state:

\[
\gamma(\{x\mapsto[1,2],\,y\mapsto[1,2]\})
=\{(1,1),(1,2),(2,1),(2,2)\}.
\]

For the corresponding relational state:

\[
\gamma(\{1\le x\le2,\;1\le y\le2,\;x=y\})
=\{(1,1),(2,2)\}.
\]

A non-relational **Cartesian product** domain cannot capture dependencies between variable values. Relational domains can express **part** of those dependencies; some relational domains are stronger than others.

**Note on soundness:** an **over-approximating** analysis must contain every state genuinely feasible under the model. Eliminating pairs `(1,2)` and `(2,1)` is valid only when there is **proof** that they cannot occur. Relational domains are designed to retain that proof when transfer functions and joins permit.

## 2. Java Example: Two Variables Always Equal, Yet Intervals Cannot Prove It

The following snippet compiles inside a Java class:

```java
static int equalAfterBranches(boolean firstBranch) {
    int x;
    int y;

    if (firstBranch) {
        x = 1;
        y = 1;
    } else {
        x = 2;
        y = 2;
    }

    if (x != y) {
        throw new IllegalStateException("impossible");
    }
    return x - y;
}
```

**Actual behavior:** in the `true` branch, `(x,y) = (1,1)`; in the `false` branch, `(x,y) = (2,2)`. Hence `x != y` is **always false**, this exception can never be thrown on normal completion to the condition, and the method returns `0`.

### 2.1. CFG-Based Analysis

```text
                 [firstBranch?]
                  /          \
                true         false
                 |             |
           [x=1; y=1]     [x=2; y=2]
                 |             |
                 +------+------+
                        |
                    [J: join]
                        |
                    [x != y?]
                    /       \
                  true      false
                   |           |
                 [throw]   [return x-y]
```

At `J`, the analyzer must merge information from both branches. If it keeps only two intervals:

| Point | `x` | `y` | What Is Known |
|---|---|---|---|
| After `true` branch | `[1,1]` | `[1,1]` | `x == y` |
| After `false` branch | `[2,2]` | `[2,2]` | `x == y` |
| After **non-relational** join | `[1,2]` | `[1,2]` | **Cannot prove** `x == y` from two independent intervals |
| After join **preserving equality** | `[1,2]` | `[1,2]` | **Still preserves** `x == y` |

If computing `x - y` via independent interval subtraction:

\[
[1,2]-[1,2]=[-1,1].
\]

The interval `[-1,1]` includes outcomes `-1` and `1` that **never occur** in this code. An analyzer using only those intervals may treat the `x != y` branch as feasible and retain the `throw` edge. If the tool reports “possible exception” or fails to prune the dead branch, that can be a **false positive due to losing correlation at join**.

If the invariant `x=y` is preserved, the analyzer deduces:

\[
x-y=0\quad\Rightarrow\quad (x\ne y)=\text{false}.
\]

Therefore, the exception-throwing branch can be eliminated.

### 2.2. Do Not Assume Every Interval-Based Tool Always Warns Falsely

A tool may keep **two separate path states**, apply constant propagation, symbolic execution, SSA/def–use, or a dedicated rule recognizing both branches assign equal values. Those techniques **can also prove the condition infeasible** without necessarily using a general polyhedra domain.

The accurate conclusion is: **a state consisting solely of two independent intervals at the merge point does not contain sufficient proof that `x==y`**. Precision of the **whole tool** depends on the other techniques it combines.

## 3. Comparing Abstract Domains

In abstract interpretation, the **domain** determines what information is retained and which operations can be interpreted accurately. The following names denote common domain families, without implying every tool uses one of them verbatim.

| Abstract Domain | Example Stored Facts | Inter-Variable Relations? | Typical Use Cases |
|---|---|---|---|
| **Constant propagation** | `x = 5` or `UNKNOWN` | Usually no, if storing constants per variable | Constant conditions, dead branches |
| **Sign** | `x < 0`, `x = 0`, `x > 0`, or sign combinations | No in independent per-variable representation | Sign checks, zero denominators |
| **Interval** | `x ∈ [0,10]` | No in a pure interval product | Bounds checks, negative numbers, approximate overflow |
| **Congruence** per variable | `x ≡ 0 (mod 2)` | Usually no if variables are independent | Parity, divisibility |
| **Equality / symbolic facts** | `x = y`, `z = x + 1` depending on system | Yes, for supported relation forms | Preserving copy relations, derived values |
| **Difference-Bound Matrices (DBM)** | `x - y ≤ 3` | Yes: two-variable difference relations | Difference bounds, ordering relations |
| **Octagon** | `±x ± y ≤ c` | Yes: two-variable sums or differences with ±1 coefficients | Bounds on `x+y`, `x-y`, signs |
| **Convex polyhedra** | `2x + 3y ≤ 20` | Yes: general linear inequalities | Complex linear invariants |

### 3.1. Difference-Bound Domain (Difference Constraints / DBM)

A DBM domain maintains constraints of the form:

\[
x-y\le c.
\]

An equality `x-y=1` is represented by **two inequalities**:

\[
x-y\le1\qquad\text{and}\qquad y-x\le-1.
\]

DBMs are well suited for proving `x<y` or `x=y+1` when operations and types permit. However, a standard DBM cannot directly express `x+y=10` because that constraint involves the **sum** of two variables.

### 3.2. Octagon Domain

The octagon domain stores inequalities of the form:

\[
\pm x\pm y\le c.
\]

It can retain `x+y=10` via upper and lower bounds on the sum, or retain `x-y≤3`. However, it does not directly represent arbitrary relations like `2x+3y≤20`; such linear constraints require a more general domain or an approximation.

### 3.3. Polyhedra Domain

Convex polyhedra can retain systems of linear inequalities:

\[
a_1x_1+a_2x_2+\cdots+a_nx_n\le c.
\]

Higher expressiveness typically entails more expensive joins, variable elimination, emptiness checks, and widening. Moreover, **convex** means the domain can include extra points lying in the convex hull between real states. A relational domain **does not automatically mean absolute precision**, especially over machine integers, disjoint branches, aliases, or nonlinear expressions.

### 3.4. A Join Loses Different Information Across Domains

Two paths produce `(x,y)=(0,10)` and `(10,0)`:

- **Interval:** `x∈[0,10]` and `y∈[0,10]`, losing the relation.
- **Simple difference DBM:** may retain difference bounds, yet cannot directly express `x+y=10`.
- **Octagon:** can precisely preserve `x+y=10` as sum constraints plus auxiliary bounds.
- **Polyhedra:** can also preserve `x+y=10`, though the convex hull includes intermediate points; if the program only allows the two endpoints, the result remains an approximation.

A branch may be **infeasible** based on a sum constraint yet still **feasible under a DBM model**. Domain selection should be driven by the **property to prove**, not simply whether a domain is labeled relational.

## 4. Transfer Functions for Assignments: Creating and Destroying Relations

An analysis tool steps through program operations via **abstract transfer functions**. A relational domain must update not only the target variable's value, but also **any constraints involving it**.

### 4.1. Assignment `y = x`

Suppose before the assignment:

```text
x ∈ [2, 5]
y ∈ [100, 200]
```

After `y = x`:

- An interval analysis knows `x∈[2,5]` and updates `y∈[2,5]`.
- A relational domain can additionally record `y = x`.

For two local `int` variables with no intervening writes between reads, the fact `y=x` is **stronger evidence** than two matching intervals. If `x` changes later, the relation must be **dropped or updated** depending on the operation.

### 4.2. Assignment `x = y + 1`

If `y∈[0,10]`, over **mathematical integers** assuming no machine-type overflow:

```text
y ∈ [0,10]
x = y + 1

Non-relational:
    y ∈ [0,10]
    x ∈ [1,11]

Relational:
    y ∈ [0,10]
    x ∈ [1,11]
    x - y = 1
```

Upon encountering condition `x <= y`:

- Two intervals allow spurious pairs such as `x=1, y=10`, so they **cannot prove** the condition always false.
- Relation `x-y=1` implies `x>y`, so the `x<=y` edge is **infeasible**.

Java example with a guard so the conclusion is not broken by overflow:

```java
static int positiveGap(int n) {
    if (n < 0 || n > 10) {
        return -1;
    }

    int y = n;
    int x = y + 1;

    if (x <= y) {
        throw new IllegalStateException("unreachable for n in [0,10]");
    }
    return x - y; // 1
}
```

On the path past the guard, `n∈[0,10]`, so `y+1` lies in `[1,11]` and does not overflow `int`. With a suitable relational model, `x-y=1` is an invariant sufficient to prune the exception branch. An analyzer can reach the same conclusion via symbolic substitution rather than a full DBM.

### 4.3. Reassigning a Variable Must Invalidate Old Constraints

```java
static boolean afterUpdate(int n) {
    int x = n;
    int y = x;

    x = x + 1;

    return x == y;
}
```

Right after `y = x`, the two variables are equal. Yet `x = x + 1` makes the new value of `x` differ from `y` for Java `int` (even when addition overflows, new `x` does not equal old `x` for adding 1 modulo `2^32`). The analyzer **must not keep the stale fact `x=y`** and deduce `true`.

A sound relational transfer function must transform the fact into `x = y + 1` under machine-integer semantics, or if the domain cannot handle it, **drop the stale fact** to preserve an over-approximation. When assigning to a well-defined local, the local can be updated strongly; with heap writes across aliases, greater caution is needed (Section 9).

## 5. Conditions Are Opportunities to Narrow Relations

A CFG condition creates two edges. The analyzer applies `assume#` or a filter operator to retain matching states on each edge.

```java
static int compare(int x, int y) {
    if (x < y) {
        return y - x;
    }
    return 0;
}
```

On the `true` edge of `x<y`, `x-y≤-1` holds for `int` when understanding the relation on the values read at the guard. This indicates `y-x` is **mathematically** positive, yet caution is needed because Java `int` subtraction can still overflow if the operands sit at opposite extremes. Do not directly convert a mathematical conclusion into “`return y-x` is definitely positive” without guaranteeing no overflow.

### 5.1. Non-Relational Filtering Only Tightens Individual Bounds

Suppose `x∈[0,10]`, `y∈[0,10]`, and we are on the `x<y` branch. Interval filtering can deduce:

```text
x ∈ [0,9]
y ∈ [1,10]
```

This is a **useful narrowing**, yet the interval state still contains pairs like `x=9, y=1`, violating `x<y`. A relational domain can additionally retain:

```text
x - y <= -1
```

and carry it to subsequent statements unless a write or join invalidates it.

### 5.2. Short-Circuiting Must Be Modeled Properly

```java
static boolean safe(String text) {
    return text != null && text.length() > 0;
}
```

The right-hand side of `&&` executes only if `text != null`. Nullness is a property on a single reference, yet **the relationship between the condition and the state at the call site** determines whether a null dereference occurs. An analyzer does not necessarily need polyhedra to prove this guard: flow/path-sensitive nullness suffices.

Conversely, `text == null && text.length() > 0` is unsafe when `text` is null. Do not treat every condition containing `!= null` or `== null` as proof of safety without checking **which edge leads to the call**.

### 5.3. Relations Must Bind to the Exact Object and Moment in Time

```java
static boolean safeOnce(java.util.function.Supplier<String> supplier) {
    String value = supplier.get();
    return value != null && value.length() > 0;
}

static boolean riskyTwice(java.util.function.Supplier<String> supplier) {
    return supplier.get() != null && supplier.get().length() > 0;
}
```

In `safeOnce`, the guard and dereference use **the same local `value`**. In `riskyTwice`, `get()` can return two different values, including null on the second call. Two calls must not be treated as the same value merely because of **the same method syntax**. Sound relational analysis must distinguish each call's result and all relevant side effects.

## 6. Joins, Disjoint Branches, and Losing Relations

In a CFG, two paths can merge at a block. The `join#` operator must retain **coverage** of all branch states, yet need not be capable of representing an **exact union**.

### 6.1. Relations Can Be Preserved Across Two Branches

With the `equalAfterBranches` example:

```text
True branch:   (x,y) = (1,1)
False branch:  (x,y) = (2,2)

Interval join:
    x ∈ [1,2], y ∈ [1,2]
    // Loses x == y.

Relational join preserving equality:
    1 ≤ x ≤ 2, 1 ≤ y ≤ 2, x = y
    // Proves x != y is always false.
```

Both branches share the invariant `x=y`, so a relational join supporting equality can preserve that shared invariant.

### 6.2. Relations Can Also Be Lost at a Join

```java
static int choose(boolean flag) {
    int x;
    int y;
    if (flag) {
        x = 0;
        y = 10;
    } else {
        x = 10;
        y = 0;
    }
    return x + y;
}
```

In both branches, `x+y=10` and the return value is `10`.

- Interval join: `x∈[0,10]`, `y∈[0,10]` → computes `x+y∈[0,20]`.
- Octagon/polyhedra can preserve `x+y=10` → deduces result `10`.
- Yet even convex polyhedra still include **intermediate points** along the line segment `x+y=10` that this code never produces: the conclusion about the sum is exact, while other conclusions about individual values may be imprecise.

For **disjoint or non-convex** relations, a convex domain may fail to prove every property. **Disjunctive/path-sensitive** analysis can keep both states separate to avoid information loss, at the risk of rapid path-count growth.

## 7. Loops: Relational Invariants, Fixed Points, and Widening

When a loop updates multiple variables in lockstep, the **relation between them** can be the strongest invariant for verifying safety, even when each individual variable spans a wide interval.

```java
static int loopTogether() {
    int x = 0;
    int y = 0;

    while (x < 10) {
        x++;
        y++;
    }

    if (x != y) {
        throw new AssertionError("same increments");
    }
    return y; // 10
}
```

In this loop:

1. Initially `x=y=0`.
2. If `x=y` before the loop body, both `x` and `y` increment by 1, so after the loop body `x=y` still holds.
3. Guard `x<10` ensures the loop runs 10 times with small values, without overflow.
4. Along the exit edge, `x=y=10`.

### 7.1. What Does a Non-Relational Analysis See?

With intervals, a solver may reach a state close to:

```text
At loop head:
    x ∈ [0,10]
    y ∈ [0,10]

At exit edge x >= 10:
    x = 10
    y ∈ [0,10]   // If the relation x == y was lost.
```

Once states are merged, two intervals cannot conclude `y=10` or that `x!=y` is infeasible. This is a **precision limit**, not evidence that the solver failed to converge.

### 7.2. Relational Analysis Preserves the Invariant

If the domain stores `x-y=0` and the transfer functions for `x++`, `y++` preserve the relation across **the entire loop body**, it can prove:

```text
Invariant at loop head: x == y, 0 <= x <= 10

Exit: x >= 10
Deduce: x = 10 and y = 10
```

Note that **at the point between the two increments** inside the loop body, `x` has incremented while `y` has not, so `x==y` **temporarily ceases to hold**. The invariant holds **at the loop head** after both increments complete, not at every single instruction of the program.

### 7.3. Widening Can Also Destroy Relations

Even a solver using a strong relational domain that applies aggressive **widening** at the loop head can drop `x-y=0` to guarantee convergence. Subsequent **narrowing** may recover part of the information, yet is not guaranteed to restore all lost relations.

Hence, a “relational” label does not guarantee every multi-variable warning vanishes. One must examine **transfer, join, widening, narrowing, application sites, and invariant-tracking policies**.

## 8. Array Bounds and Lengths: Real-World Scenarios in Java

Array-bounds rules must prove constraints between an **index** and the **array length**. This is a scenario where keeping relations often yields clear value.

```java
static int lastOrDefault(int[] values) {
    if (values == null || values.length == 0) {
        return -1;
    }

    int length = values.length;
    int index = length - 1;

    return values[index];
}
```

This snippet is safe for any array:

- If `values == null`, `||` skips reading `values.length` and returns `-1`.
- If `values.length == 0`, returns `-1`.
- On the remaining path, `values != null` and `length >= 1`.
- `index = length - 1` so `0 <= index < length`; array access is valid.
- Java array length is non-negative and `length >= 1`, so subtracting 1 does not overflow.

### 8.1. Why Keeping Separate Intervals May Not Suffice

If the analyzer knows only `length∈[1,MAX]` and computes `index∈[0,MAX-1]`, two independent intervals **do not capture the constraint `index = length - 1`**. They still admit spurious pairs such as `length=1, index=100`. Thus `index < length` may remain unprovable using two plain intervals.

A relational domain with `index - length = -1` solves the problem directly. An analyzer using SSA/symbolic substitution or specialized bounds rules can also prove it without implementing general polyhedra.

### 8.2. Heap Mutations Can Invalidate Guards

In the example above, `values` is an unreassigned local, and **the length of a Java array object is immutable** once created. Those guarantees make reasoning about `length` valid for the accessed object.

Yet with a getter returning different arrays or a reassignable field holding an array, e.g.:

```java
static boolean hasLast(java.util.function.Supplier<int[]> source) {
    int[] first = source.get();
    if (first == null || first.length == 0) {
        return false;
    }

    int[] second = source.get();
    return second[first.length - 1] > 0;
}
```

The condition on `first.length` cannot be applied to `second`: the second `source.get()` call may return null or a shorter array. **Relations must be bound to the exact object**, not merely two syntactic occurrences of `source.get()`. This is where relational value analysis must integrate alias/points-to and call modeling.

## 9. Value Relations Differ from Alias Relations and Other Sensitivities

“Tracking relationships between variables” can refer to two distinct categories:

- **Numerical/logical relations:** `x=y`, `x-y≤3`, `index < length`, `validated ⇒ inputIsSafe`.
- **Reference and heap relations:** `a`, `b` may point to the same object; `a.value` and `b.value` are linked via aliasing.

A numerical domain like DBM **does not inherently understand Java object identity**, `null` references, field mutations, or dynamic dispatch. Conversely, points-to analysis knows which objects may alias yet does not automatically prove `index = length - 1`.

### 9.1. Analysis Axes Are Not Identical

| Design Axis | Question | Example |
|---|---|---|
| **Relational vs. non-relational** | Are constraints **between variables/values** retained? | `x-y=1` vs. only `x∈[1,11], y∈[0,10]` |
| **Flow-sensitive vs. flow-insensitive** | Is state distinguished **before/after each statement**? | `x=0; x=5;` at two points |
| **Path-sensitive vs. path-insensitive** | Are condition facts and/or branches kept **separate**? | `if(flag)` creates two state sets |
| **Context-sensitive vs. context-insensitive** | Is the same callee distinguished across **calling contexts**? | `parse` called with trusted vs. untrusted data |
| **Field/heap-sensitive** | Are fields, objects, and heap locations distinguished? | `a.value` vs. `b.value` |
| **Object-/allocation-sensitive** | Are allocation sites or object contexts distinguished? | Two instances of the same class, different creation sites |

An analyzer can be **flow-sensitive yet non-relational**, updating each variable's interval at every program point without keeping `x=y`. A **path-sensitive** analyzer can keep two separate states after an `if`, thereby temporarily preserving some relations disjunctively without using a general relational numerical domain.

### 9.2. Relations Can Also Be Logical Conditions

Example:

```java
static void guarded(String input, boolean shouldValidate) {
    boolean accepted = !shouldValidate || isValid(input);

    if (shouldValidate && accepted) {
        consume(input);
    }
}
```

The methods `isValid` and `consume` are hypothetical APIs. From the Boolean syntax one can deduce that when `shouldValidate==true` and `accepted==true`, the call `isValid(input)` **returned true** (assuming normal completion). This is a **logical relation across variables and call results**.

Yet that **does not by itself prove** the input is safe: only if `isValid`'s contract genuinely enforces the exact policy required by `consume` can that relation be used in security analysis. An arithmetic DBM domain does not directly handle validator contracts; **predicate abstraction**, method summaries, symbolic/path reasoning, or a suitable taint analyzer is needed.

## 10. Relations Across Method Boundaries

In real Java programs, variables that need to be related may live in different **caller** and **callee** methods.

```java
static int addOne(int n) {
    return n + 1;
}

static boolean compareFromCaller(int input) {
    if (input < 0 || input > 10) {
        return false;
    }

    int bigger = addOne(input);
    return bigger > input;
}
```

If the analyzer knows `input∈[0,10]` at the call site and the interprocedural summary retains the relation:

```text
addOne(n):
    return = n + 1   (on normal path, assuming no overflow)

Caller:
    bigger = input + 1
    bigger - input = 1
    bigger > input = true
```

then it can prove `compareFromCaller` returns true on the path past the guard.

If the summary only states `addOne` returns an unknown `int`, the variable–return relation is lost. If the analyzer returns `[1,11]` without keeping `bigger=input+1`, the comparison `bigger>input` still cannot be proved from the two intervals.

This shows that **precision of relational summaries** and **context sensitivity** are related yet distinct issues. A relational summary applied in an overly broad input context may still fail to prove a property; conversely, inlining or symbolic evaluation can recover relations within a small method.

### 10.1. Dynamic Dispatch Can Widen Summaries

If `service.transform(input)` has multiple implementations in the call graph, the abstract outcome may need to join effects from multiple callees. One implementation returns `input+1`, another returns `input-1`: inspecting the interface type alone cannot establish an increasing relation.

Points-to analysis and context sensitivity help narrow the target set. Guards in the caller and exception edges of callees still need to be modeled. Keeping relations between variables while **selecting the wrong callees** is not enough for sound analysis.

## 11. Java Conditions: Overflow, Floating-Point, and Exceptions

Mathematical relations may not hold when applied mechanically to all Java types.

### 11.1. Overflow Can Break Inequalities

```java
static boolean greaterAfterIncrement(int n) {
    int x = n + 1;
    return x > n;
}
```

With `n == Integer.MAX_VALUE`, `x == Integer.MIN_VALUE` due to `int` overflow, so the method returns `false`. A domain enforcing `x=n+1` over **unbounded mathematical integers** and concluding `x>n` for all `int` is **unsound**.

To remain sound, the analyzer must:

- Use **bit-vector** semantics matching Java `int`/`long`;
- Or prove no overflow occurs within the input domain;
- Or widen the result to a set covering all possible values.

In `positiveGap` in Section 4, the guard `n∈[0,10]` is why deducing `x=y+1` is sound.

### 11.2. Floating-Point Numbers Differ from Integers

```java
static boolean sameBySubtraction(double x) {
    return x - x == 0.0;
}
```

With `x == Double.NaN` or `x` infinite, `x-x` yields `NaN` and comparing with `0.0` returns `false`. An algebraic identity `x-x=0` that always holds over **mathematical reals** does not always hold for Java `double`.

Besides `NaN` and infinities, rounding errors and `-0.0` must also be considered. If an analyzer tracks real-number relations and uses them to prove `double` behavior while ignoring these cases, its conclusions can be wrong.

### 11.3. Exceptions Split Paths and Affect Assignments

```java
static int compute(int numerator, int denominator) {
    int result = 7;
    result = numerator / denominator;
    return result;
}
```

If `denominator==0`, integer division throws `ArithmeticException` **before** the assignment to `result` completes. On the exception path, `result` still holds `7` if no other side effects occurred; on the normal path, `result` receives the quotient.

A relational analysis must handle **normal/exception edges accurately**, preserving prior state when the RHS does not complete and never asserting constraints on a result that was never produced. For method calls, side effects before an exception can also mutate the heap.

## 12. Connection to Bug and Security Warnings

Not every rule needs a relational domain. Yet when a warning depends on **correlation across multiple variables or values**, an overly independent model often creates noise.

| Warning | Useful Relation | What Can Happen Without Relations |
|---|---|---|
| Possible unreachable branch | `x == y` after paired branch assignments | Keeps infeasible `x != y` branch |
| Array index out of bounds | `index = length - 1` and `length > 0` | Cannot prove `index < length` |
| Division by zero | `denominator = numerator - numerator`, or guard constraints | Cannot deduce constant 0 or non-zero denominator from wide intervals alone |
| Inconsistent comparison | `x = y+1` with no overflow | Treats `x <= y` as feasible |
| Taint propagation | Source–value–validator/sanitizer result relations | Merges clean/dirty data across branches and reports infeasible risks |
| Resource/state checks | Two references or two logical states linked by contract | Misses that an operation on a shared object affects a subsequent call |

**For security**, do not treat high false-positive rates as a reason to turn off all taint rules. A malicious data path only needs to be feasible **once** to pose a risk. When suspecting a false warning, inspect **the data path and feasible conditions**, not merely whether the analyzer uses a non-relational domain.

### 12.1. Relational Facts and May/Must Analysis

At `P`, “`x` **may** equal `y`” is a **may** fact. “`x` **definitely** equals `y` on every path to `P`” is a **must** fact.

Two overlapping intervals do not suffice to prove `must(x=y)`. A relational domain can store `x=y` as a **shared invariant** across multiple paths. However, **may-alias/must-alias** between references is a question of **object identity**; arithmetic relation `x-y=0` does not replace points-to/heap analysis.

In sound over-approximating analysis, an overly broad state may retain `x≠y` even when no such path exists, leading to false positives. Yet missing call models, reflection, or exceptions can cause **false negatives**, no matter how strong the numerical domain is.

## 13. Costs and Practical Choices in IDE, Build, and CI

Maintaining extra constraints is not free. With `n` numeric variables, even a matrix-based DBM requires entries **quadratic in `n`**; normalization/closure operations cost more than updating a single independent interval. General convex polyhedra can be substantially heavier and occasionally blow up in worst cases. Path sensitivity increases the number of states stored when code branches heavily.

A practical strategy is **precision on demand**:

1. Use cheap interval/nullness analysis for many basic rules.
2. Enable local relations where variable comparisons, bounds checks, or guard proofs occur.
3. Expand context/path sensitivity or symbolic reasoning only for data paths needing deep inspection.
4. Combine domains (*reduced product*) to share facts: knowing `x=y` and `x∈[2,5]` narrows `y∈[2,5]`.
5. Enforce time and memory budgets; upon exceeding budget, return **unknown** or conservative results per tool policy instead of claiming “safe”.
6. Periodically review rules, false positives, and versions to balance coverage against the team's capacity to triage warnings.

Product contexts differ: real-time **IDE** tools usually need speed; **build/CI** analyses can accept higher cost for stricter checks. Yet there is no universal law that “IDE is always non-relational, CI is always relational”; check documentation for each rule and specific setting.

### 13.1. Source, Bytecode, and IR Must Align Semantics

| Representation Layer | Key Information | Risks When Reasoning About Relations |
|---|---|---|
| **AST + semantic model** | Symbols, declarations, operators, guards, overloads | Confusing same-named variables in different scopes or missing evaluation order |
| **JVM bytecode** | `iload`, `istore`, `iadd`, `if*`, `invoke*`, field/array opcodes | Failing to preserve overflow, stack, or exceptional edges |
| **CFG** | True/false, loops, joins, returns/throws | Joining states along infeasible branches or losing invariants |
| **SSA/IR** | Value versions, `phi`, def–use, heap operations | Treating `phi` as an independent value detached from branch sources; missing aliases/heap |
| **Method summary** | Parameter–return relations, side effects, exceptions | Forgetting relations across callees or applying summaries of wrong implementations |

When running an analyzer on bytecode, source-level relations can still be recovered from definitions and use–def chains. Conversely, having a rich AST does not automatically ensure the analysis preserves relations across every branch.

## 14. Guide to Investigating a Suspected False Positive Warning

When a tool warns at `if (x != y)`, `array[index]`, or a security sink, trace **where the evidence was lost**:

1. **Locate the program point:** is the warning before or after a join, inside which branch, at a loop head, or after an exit edge?
2. **Write the true condition:** e.g., `x=y` from paired branches, `index=length-1`, or `x=y+1` when no overflow occurs.
3. **Inspect tool state:** does it store only two intervals or also equality/DBM/SSA relations? Is there a path trace illustrating the bug?
4. **Trace each assignment:** where is the relation created, and is it killed when a variable is reassigned or a field mutated?
5. **Inspect joins and loops:** did the join lose the shared condition, did widening drop constraints, or was an infeasible branch kept?
6. **Verify Java semantics:** `int` overflow, `double` NaN, side effects, exceptions, twice-called getters, array identity, concurrency.
7. **Check external sources and call targets:** are dependencies, classpath, reflection, dynamic dispatch, and method summaries complete?
8. **Conclude with evidence:** if the buggy path is genuinely feasible, fix the code. If not, document the invariant/condition excluding the spurious path and consider annotations, settings, or explained suppression.

A useful technique is writing **tests focused on the boundaries** of an invariant, such as `n=0`, `n=10`, `n=Integer.MAX_VALUE` for the add-1 problem. Tests help check hypotheses yet **do not replace proving all paths**. If an analyzer cannot prove an invariant due to domain limits, properly identifying a false positive must rely on program semantics, not just a few trial runs.

## 15. Self-Check Exercises

### Exercise 1 — Cartesian Product and Equality Relations

Suppose two branches produce `(x,y)=(3,3)` and `(5,5)` respectively. At the merge point, what does a non-relational interval domain record? Can it still preserve `x=y`? What fact can a domain with equality relations preserve?

### Exercise 2 — Analyzing `x = y + 1`

Assume `y∈[0,4]` and no overflow is known. After `x=y+1`, compute the intervals of `x` and `y`. Why might `x<=y` appear feasible with two independent intervals yet infeasible when retaining `x-y=1`?

### Exercise 3 — Choosing the Appropriate Domain

Among the following properties, which can be directly represented by a DBM of the form `x-y≤c`, and which require a domain supporting sums or more complex coefficients?

1. `x-y=4`.
2. `x+y=20`.
3. `2x+3y≤30`.

### Exercise 4 — Preserving Loop Invariants

In `loopTogether` in Section 7, why does `x=y` hold at the **start of each iteration** yet can fail **between the two increment statements**? When might an independent-interval solver falsely flag the `x!=y` branch after the loop?

### Exercise 5 — Array Bounds

In `lastOrDefault`, list the conditions that must hold for `values[index]` to be safe. Which relation between `index` and `length` is lost if the analyzer only tracks independent intervals?

### Exercise 6 — Overflow and Relational Analysis

```java
int x = n + 1;
boolean larger = x > n;
```

Given `n=Integer.MAX_VALUE`, what are `x` and `larger`? Why must mathematical-integer relations not be used to conclude `larger==true` in all cases?

### Exercise 7 — Distinguishing Sensitivity Types

A tool keeps two separate states for each `if` branch yet stores only per-variable intervals inside each state. Can it be called **path-sensitive**? Must it necessarily be a **relational numerical domain**?

### Exercise 8 — Potentially False Warning

A tool reports “possible array index out of bounds” at `values[length - 1]` after guard `values != null && values.length > 0`, where `length = values.length` and `values` is not modified. List at least three things to verify before confirming a false positive, and one way to give the analyzer better information.

### Suggested Answers

- **Exercise 1:** The interval domain stores `x∈[3,5]`, `y∈[3,5]` and can admit the spurious combination `(3,5)`. An equality domain can retain `x=y` since both branches enforce that relation.
- **Exercise 2:** `x∈[1,5]`, `y∈[0,4]`. The intervals admit spurious pairs like `(1,4)`, whereas `x-y=1` implies `x>y` for every real pair.
- **Exercise 3:** (1) DBM represents it using two difference inequalities. (2) A standard difference DBM cannot directly represent sums; octagons can. (3) General linear polyhedra or an equivalently expressive domain is more suitable.
- **Exercise 4:** After `x++` and before `y++`, `x=y+1` temporarily; after both increments, invariant `x=y` is restored. If join/widening only keeps `x,y∈[0,10]` and drops the relation, `x!=y` cannot be pruned.
- **Exercise 5:** Requires `values≠null`, `length=values.length`, `length>0`, and `index=length-1` to deduce `0≤index<values.length`. Separate intervals lose the index–length dependency.
- **Exercise 6:** `x=Integer.MIN_VALUE`, `larger=false`. `int` addition overflows and wraps around, unlike mathematical integers; proving the inequality requires ruling out overflow or modeling bit-vectors.
- **Exercise 7:** It can be path-sensitive because it preserves separate control paths. It does not have to be a relational numerical domain: each state remains a product of per-variable intervals; maintaining disjunctions can improve precision without directly storing algebraic constraints.
- **Exercise 8:** Verify (i) `values` keeps the same non-null reference, (ii) `length` is indeed read from that same array object, (iii) `length-1` does not overflow and the guard rules out empty arrays, (iv) no method/side effect alters variables or data, (v) which relational/SSA/array-length model the rule uses. Using stable locals, adding appropriate annotations/contracts, or improving the bounds model can help the analyzer.

## 16. Summary of Principles

| Question | Accurate Answer |
|---|---|
| If two variables share the same interval, are they definitely equal? | **No**; requires relation `x=y` or equivalent evidence |
| Is a relational domain always exact? | **No**; depends on constraint form, join, widening, and Java semantics |
| What does keeping `x-y=1` achieve? | Proves `x>y` when the arithmetic model is valid |
| Can a DBM directly express `x+y=10`? | Not in standard difference form; octagons/polyhedra can |
| Does path-sensitive imply relational? | **No**; two independent axes that can complement each other |
| Why can a conservative warning be wrong? | Abstract state retains infeasible value pairs or paths |
| Why examine Java bytecode and types? | Overflow, NaN, exceptional edges, aliases, and calls govern true relations |
| When is paying for a stronger domain worthwhile? | When inter-variable relations are essential proof and precision gains justify the cost |

**Key takeaway:** **non-relational** analysis usually knows “where `x` can lie” and “where `y` can lie,” yet not **how they depend on each other**. **Relational** analysis can retain `x=y`, `x-y=1`, or other linear constraints, eliminating infeasible paths and reducing false positives. Even so, precision still depends on CFG, joins, widening, aliases, calls, and Java semantics. When evaluating a static analysis warning, identify **which relation is needed to prove safety**, **whether the analyzer can represent it**, and **whether that relation genuinely holds on all relevant paths**.
