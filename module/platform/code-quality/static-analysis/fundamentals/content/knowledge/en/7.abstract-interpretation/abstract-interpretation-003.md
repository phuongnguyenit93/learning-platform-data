# Value Abstraction by Sign: Negative, Zero, Positive

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, static analysis of Java source code and bytecode uses representations such as control-flow graphs (CFGs), data flow, and **abstract interpretation** to reason about bugs, security risks, and program behavior. Tools cannot enumerate every value of every variable across every run. One solution is to retain only the properties needed for the question being checked.

For example, when wanting to know whether a denominator **can be 0**, we often do not need to know whether it is `-25`, `0`, or `371`; we only need to distinguish **negative**, **zero**, and **positive**. This style of analysis is called **sign abstraction** or **sign analysis**.

Within the **Abstract Interpretation** chapter, this lesson builds the sign domain, state merge/filter operations, rules for propagating information through operations and conditions, CFG-based algorithms, and specific limitations when applied to Java `int`/`long`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Represent integer value sets using signs `-`, `0`, `+` and their combinations.
2. Explain **concrete domain**, **abstract domain**, **abstraction** `α`, **concretization** `γ`, ordering relations, and `join`.
3. Propagate signs across assignments, `if` branches, CFG merge points, and loops to a fixed point.
4. Use the sign domain to eliminate unreachable branches or determine when a denominator can be 0.
5. Identify sign inferences that are **unsafe under Java integer overflow**, division, aliasing, or out-of-scope data.
6. Evaluate warnings from Java analysis tools in IDEs, builds, and CI, including *false positive* and *false negative* possibilities.

## 2. Why Is Keeping Only Signs Useful?

Consider the method:

```java
static String describe(int balance) {
    if (balance < 0) {
        return "debt";
    }
    if (balance == 0) {
        return "settled";
    }
    return "credit";
}
```

To reason about return paths, the analyzer does not need to know whether `balance = -900` or `balance = -1`. Negative values take the first branch; `0` takes the second branch; positive values take the final path.

We define the sign function for integers:

```text
sign(x) = -   if x < 0
sign(x) = 0   if x = 0
sign(x) = +   if x > 0
```

If the input is an arbitrary `int`, all three signs are initially possible. After the condition `balance < 0`:

- The **true** branch keeps only sign `-`.
- The **false** branch keeps only signs `0` or `+`.
- On the false branch, `balance == 0` further separates `0` from `+`.

Thus, sign analysis helps **narrow the value set along each control path**. The result does not give exact numbers, yet is enough to prove certain conditions true or false.

## 3. Concrete Domain and Abstract Domain

### 3.1. Concrete Values

For Java's `int` type, the concrete value set is:

```text
Int32 = {-2147483648, ..., -1, 0, 1, ..., 2147483647}
```

When examining values reachable at a point in a program, we can model the concrete state using **a subset** of `Int32`, such as `{-2, 0, 7}`. Storing exact value sets for complex programs is usually too costly.

### 3.2. An Eight-Element Sign Domain

Let the base set of signs be:

```text
Σ = {NEG, ZERO, POS}
```

Choose the abstract domain as the **set of all subsets** of the three signs, `A = P(Σ)`. This domain has **8 elements**:

| Symbol | Sign set | Meaning |
| --- | --- | --- |
| `⊥` | `{}` | No concrete value reaches the point under consideration |
| `NEG` | `{-}` | Negative values only |
| `ZERO` | `{0}` | Value 0 only |
| `POS` | `{+}` | Positive values only |
| `NONPOS` | `{-, 0}` | Non-positive, `x <= 0` |
| `NONNEG` | `{0, +}` | Non-negative, `x >= 0` |
| `NONZERO` | `{-, +}` | Not equal to 0 |
| `⊤` | `{-, 0, +}` | No sign excluded |

The names `NEG`, `NONPOS`, `TOP` are **notational labels in this lesson**, not Java keywords or a mandatory tool format. Some literature uses only a five-element constant-sign domain `⊥, -, 0, +, ⊤`; here we choose **eight elements** because it expresses important conditions such as `x != 0` and `x >= 0`.

Do not confuse:

- **`⊥` — bottom:** an **unreachable** path or state; no concrete values.
- **`⊤` — top:** value may carry **any sign**; insufficient information to narrow.
- **`ZERO`:** value is definitely **0**; completely different from `⊥`.

An unconstrained `int x` parameter entering a method usually starts at `⊤`, **not `⊥`**.

### 3.3. Abstraction and Concretization

The **concretization** function `γ` maps a sign set to the matching `int` values:

```text
γ({NEG})            = all ints < 0
γ({ZERO})           = {0}
γ({POS})            = all ints > 0
γ({NEG, POS})       = all ints != 0
γ({NEG, ZERO, POS}) = Int32
γ({})               = {}
```

The **abstraction** function `α` maps a concrete value set to the signs present:

```text
α({-8, -1, 0, 12}) = {NEG, ZERO, POS}
α({-3, -2})        = {NEG}
α({0, 17})         = {ZERO, POS}
α({})              = {}
```

We care about **sound coverage**: the set of concrete outcomes that can occur must lie inside `γ` of the abstract result. Allowing **extra possibilities** that do not actually happen may cause redundant warnings; erroneously dropping a real possibility makes the analyzer miss bugs.

## 4. Information Order, Join, and Meet

With the chosen domain, use the **set inclusion** order relation:

```text
a ⊑ b   if and only if   a ⊆ b
```

For example, `{POS} ⊑ {ZERO, POS} ⊑ {NEG, ZERO, POS}`. A larger right-hand side means the description covers **more possibilities** and is generally **less precise**.

### 4.1. Join When Two Flows Merge

The **join** (`⊔`) operation is the union of sign sets:

```text
a ⊔ b = a ∪ b
```

| Two states reaching the same point | Join | Meaning |
| --- | --- | --- |
| `NEG`, `NEG` | `NEG` | Both paths are negative |
| `NEG`, `ZERO` | `NONPOS` | May be negative or 0 |
| `ZERO`, `POS` | `NONNEG` | Cannot be negative |
| `NEG`, `POS` | `NONZERO` | Cannot be 0 |
| `NONZERO`, `ZERO` | `⊤` | May have all three signs |
| `⊥`, `POS` | `POS` | Unreachable path adds no possibilities |

A common mistake is **picking one branch's state** instead of merging both. For instance, if one branch assigns `x = -3` and the other assigns `x = 4`, then at the merge point `x ∈ {NEG, POS}`. Concluding `x > 0` always holds would be unsafe.

### 4.2. Meet When Filtering by Condition

The **meet** (`⊓`) operation of this domain is sign-set intersection:

```text
a ⊓ b = a ∩ b
```

For example, if `x ∈ NONZERO` and execution enters branch `x > 0`:

```text
{NEG, POS} ∩ {POS} = {POS}
```

If `x ∈ NONPOS` and execution enters branch `x > 0`:

```text
{NEG, ZERO} ∩ {POS} = {} = ⊥
```

That branch is **infeasible in the model**, because no value remains that satisfies both pieces of information. For complex conditions, correlated operands, and side effects, narrowing may require stronger analysis than a simple intersection.

### 4.3. Order Diagram of the Sign Domain

```mermaid
flowchart BT
    BOT["⊥ = {}"]
    N["{NEG}"]
    Z["{ZERO}"]
    P["{POS}"]
    NZ["{NEG, ZERO}"]
    NP["{NEG, POS}"]
    ZP["{ZERO, POS}"]
    TOP["⊤ = {NEG, ZERO, POS}"]
    BOT --> N
    BOT --> Z
    BOT --> P
    N --> NZ
    N --> NP
    Z --> NZ
    Z --> ZP
    P --> NP
    P --> ZP
    NZ --> TOP
    NP --> TOP
    ZP --> TOP
```

Arrows indicate the relation from **fewer possibilities** to **more possibilities**, not the runtime control flow of the program.

## 5. Transfer Functions: Assignments and Computation

An abstract state at a program point can record:

```text
σ = { x -> NONZERO, y -> ZERO, z -> ⊤ }
```

A `transfer function` computes the state after a statement from the state before it:

```text
OUT = transfer(statement, IN)
```

Examples of inferences that are **always valid for Java `int`** on normal execution flow:

| Java | Pre-statement assumption | Post-statement conclusion |
| --- | --- | --- |
| `int x = 0;` | Any | `x = ZERO` |
| `int x = -7;` | Any | `x = NEG` |
| `int x = 14;` | Any | `x = POS` |
| `y = x;` | `x = NONZERO` | `y = NONZERO` |
| `y = x + 0;` | `x = NONPOS` | `y = NONPOS` |
| `y = x * 0;` | `x` is an `int` | `y = ZERO` after computation completes |
| `y = x - x;` | Two reads of the same local `int`, unmodified in between | `y = ZERO`, if analyzer recognizes the relation |
| `y = -x;` | `x = POS` | `y = NEG` |

In the rule `x - x`, if an analyzer simply applies subtraction of **two independent signs**, it may return a result broader than `ZERO`. Recognizing the same value in both operands is a precision enhancement, **not present by default in every tool**.

### 5.1. Sign Table for Multiplication Without Overflow

Over mathematical integers, or for Java operations **proven not to overflow**, multiplication has the table:

| `×` | `NEG` | `ZERO` | `POS` |
| --- | --- | --- | --- |
| **`NEG`** | `POS` | `ZERO` | `NEG` |
| **`ZERO`** | `ZERO` | `ZERO` | `ZERO` |
| **`POS`** | `NEG` | `ZERO` | `POS` |

For multi-element sign sets, apply the operation to each pair of signs and union the results. For example, without overflow:

```text
NONPOS × POS
= ({NEG, ZERO} × {POS})
= {NEG, ZERO}
= NONPOS
```

**The table above is not safe to use verbatim for every Java `int`/`long` multiplication.** Overflow can flip the sign or produce 0 even when both operands are nonzero. Section 6 analyzes this limitation.

### 5.2. Addition Requires Considering Both Sign and Magnitude

If working over mathematical integers without overflow:

- `POS + POS → POS`.
- `NEG + NEG → NEG`.
- `ZERO + s → s`.
- `POS + NEG → {NEG, ZERO, POS}`, because relative magnitudes are unknown.

For example, `5 + (-2) = 3`, `5 + (-5) = 0`, `5 + (-8) = -3`. Knowing only **sign** is not enough to distinguish the three cases.

When using Java `int`, overflow also breaks rules like "same sign preserves sign". Hence, an analyzer faithful to Java semantics must **widen the result set** or combine a value-range domain to prove absence of overflow before concluding.

## 6. Java Semantics: Overflow, Integer Division, and Math.abs

This is an important boundary between sign examples over mathematical arithmetic and analyzing real Java code.

### 6.1. Integer Overflow Can Flip Signs

```java
int a = Integer.MAX_VALUE; // positive
int b = a + 1;             // Integer.MIN_VALUE: negative

int c = 65_536;            // positive
int d = c * c;             // 0 in 32-bit int
```

Therefore:

- **`POS + POS` is not always `POS`** for `int`; it can yield a negative number.
- **`POS * POS` is not always `POS`**; the example above yields `ZERO`, and other values can yield `NEG`.
- Operations on `long` must also consider 64-bit overflow.

Without magnitude information, a simple yet **safe** transfer function can return `⊤` for `+` or `*` operations at risk of overflow. This sacrifices precision but does not erroneously exclude actual signs. More precise tools can combine **interval analysis**, overflow checks, or constant values to narrow the result.

Conversely, `x + 0` always preserves the `int` value and `x * 0` is always 0 after evaluation; no information needs to be lost in those cases.

### 6.2. Negation Also Has Exceptions

```java
int min = Integer.MIN_VALUE; // -2147483648
int negated = -min;          // still Integer.MIN_VALUE
int absolute = Math.abs(min); // still negative
```

Because `-Integer.MIN_VALUE` cannot be represented as a positive `int`, negation overflows and the result remains negative. Therefore:

- `-POS → NEG` is safe for `int`.
- `-ZERO → ZERO` is safe.
- `-NEG` must allow **`POS` or `NEG`** unless `Integer.MIN_VALUE` has been excluded.
- `Math.abs(x)` **must not be assumed always `NONNEG`** for arbitrary `int`/`long`.

A tool warning about `Math.abs(Integer.MIN_VALUE) < 0` is not necessarily a false alarm; this is a Java quirk that must be modeled accurately.

### 6.3. Integer Division: Result Can Be 0 Even When Both Operands Are Nonzero

```java
int x = 1;
int y = 2;
int z = x / y; // z = 0
```

Java `int` division truncates toward 0. Thus `POS / POS` can be in `{ZERO, POS}` and `NEG / POS` can be in `{NEG, ZERO}` **when the denominator is nonzero**. The case `Integer.MIN_VALUE / -1` produces `Integer.MIN_VALUE`, not a positive number as in mathematical integer division.

If the denominator can be 0, the analyzer needs to consider the **path throwing `ArithmeticException`**. It must not assign a sign to the result on the division-by-0 path and continue as if a division succeeded.

**Scope:** The sign rules here are for integer types. For `float`/`double`, there are also `NaN`, infinities, and **`-0.0`**; sound analysis requires separate domains and rules rather than directly applying the three-sign integer domain.

## 7. Filtering Signs by `if` Conditions

Suppose before a condition, the analyzer knows `x = ⊤` (all three signs possible). For an expression directly comparing **an `int` against 0**, we can filter:

| Condition | True branch | False branch |
| --- | --- | --- |
| `x < 0` | `NEG` | `NONNEG` |
| `x <= 0` | `NONPOS` | `POS` |
| `x == 0` | `ZERO` | `NONZERO` |
| `x != 0` | `NONZERO` | `ZERO` |
| `x > 0` | `POS` | `NONPOS` |
| `x >= 0` | `NONNEG` | `NEG` |

If `x = NONZERO` is already known, branching on `x < 0` intersects with the corresponding sign set:

```text
true  : {NEG, POS} ∩ {NEG}       = {NEG}
false : {NEG, POS} ∩ {ZERO, POS} = {POS}
```

On each branch, information about `x` becomes more precise. This is **edge refinement** or **path-sensitive analysis** at the level of simple conditions.

When a condition contains compound expressions like `x + 1 > 0`, overflow must be considered; it cannot be mechanically rewritten to `x >= 0` for all Java `int` values.

## 8. Complete Example: Propagating Signs Through a CFG

Consider the method:

```java
static int nonNegative(int amount) {
    int result;

    if (amount > 0) {
        result = amount;
    } else {
        result = 0;
    }

    if (result < 0) {
        throw new IllegalStateException("unreachable");
    }
    return result;
}
```

The input `amount` is an arbitrary `int`, initially `amount = ⊤`.

```mermaid
flowchart TD
    E["Entry: amount = TOP"] --> C{"amount > 0?"}
    C -->|true: amount = POS| T["result = POS"]
    C -->|false: amount = NONPOS| F["result = ZERO"]
    T --> J["Join: result = NONNEG"]
    F --> J
    J --> G{"result < 0?"}
    G -->|"true: NONNEG ∩ NEG = ⊥"| U["Unreachable branch"]
    G -->|"false"| R["return result"]
```

Step by step:

1. **Entry:** `amount = {NEG, ZERO, POS}`.
2. **Branch `amount > 0`:** only `POS` remains. Since `result = amount`, `result = POS`.
3. **Branch `amount <= 0`:** `amount = NONPOS`, but `result` is assigned constant 0, so `result = ZERO`.
4. **Join:** `POS ⊔ ZERO = NONNEG`.
5. **Condition `result < 0`:** `NONNEG ⊓ NEG = ⊥`, so the path to `throw` **cannot happen** in the model.
6. **Return:** `result` belongs to `NONNEG`, meaning 0 or a positive number is returned.

Notice: the analyzer **does not need to know the exact value** of `amount`; sign information alone suffices to prove the exception-throwing branch unreachable.

### 8.1. A Small Change Alters the Conclusion

If `result = amount;` is replaced with:

```java
result = amount + 1;
```

then inferring `POS + POS → POS` from mathematical arithmetic can be **wrong for Java `int`**: when `amount = Integer.MAX_VALUE`, `amount + 1` is negative. A conservative analyzer must allow negative sign in the result unless there is evidence bounding the value.

Thus, the conclusion that the `throw` branch is unreachable in the original example relies on **direct assignment**, not an unchecked overflow-ignoring addition rule.

## 9. Loops and Fixed-Point Iteration

A loop creates a **back edge** in the CFG. The state at the header must merge both the value from before the loop and the value from previous iterations.

```java
static int marker(boolean repeat) {
    int state = 0;
    while (repeat && state == 0) {
        state = 1;
    }
    return state;
}
```

Without knowing whether `repeat` is true or false, we can deduce that the result `state` **can only be 0 or positive**.

A **forward analysis** can compute as follows:

| Stage | State of `state` at header | Reason |
| --- | --- | --- |
| Before loop | `ZERO` | `state = 0` |
| After one pass through body | `ZERO ⊔ POS = NONNEG` | Body sets `state = 1` and returns to header |
| Next analysis pass | `NONNEG` | Joining `POS` again changes nothing |
| After loop | `NONNEG` (conservative) | May skip body, or enter once |

The result `NONNEG` is already a **fixed point** for sign information at the header: re-analyzing produces no new signs. In fact, for this snippet one could prove the result lies in `{0,1}`, but the sign domain does not retain specific magnitudes.

### 9.1. Data-Flow Equations

For a block `B` in the CFG:

```text
IN[B]  = JOIN(OUT[P] for all predecessors P that can reach B)
OUT[B] = transfer_B(IN[B])
```

If the analysis refines by condition on each edge, the equation for `IN[B]` joins the **filtered states of the incoming edges**.

A simple worklist algorithm:

```text
Initialize parameters at entry from known assumptions (default TOP).
Initialize unvisited blocks to BOTTOM.
Add entry to worklist.

while worklist is not empty:
    B = pop a block
    compute IN[B] from predecessor edges
    compute OUT[B] using transfer function
    if OUT[B] changed:
        update OUT[B]
        add affected successor blocks to worklist

Terminate when no state changes.
```

With the finite subset domain of three signs, strictly ascending chains are at most a few steps long, so **monotone** transfer functions on a finite domain allow the algorithm to converge without widening. This differs from unbounded interval domains, where algorithms may need **widening** to guarantee termination.

### 9.2. Loop Invariants from Sign Information

In the `marker` example, `state = NONNEG` at the header is an **abstract invariant**: every concrete state reachable at the header is covered by `ZERO` or `POS`.

Such an invariant helps eliminate a `state < 0` branch. However, it **does not prove** that loops terminate in general programs; proving termination requires information about conditions, progress, calls, and side effects. In this specific example, one can argue directly that the body sets `state = 1`, so `state == 0` becomes false on the next check if no other side effect modifies `state`.

## 10. Applications: Division by Zero and Path Checking

### 10.1. Unchecked Denominator

```java
static int divide(int numerator, int denominator) {
    return numerator / denominator;
}
```

Initially `denominator = ⊤`, which includes `ZERO`. Sign analysis can report a **potential division by 0**; it does not claim every call fails. Paths with `denominator == 0` throw `ArithmeticException`.

### 10.2. Condition Excluding Zero

```java
static int divideSafely(int numerator, int denominator) {
    if (denominator == 0) {
        return 0;
    }
    return numerator / denominator;
}
```

After the `denominator == 0` branch returns, the path to the division has only `denominator = NONZERO`. For Java `int`, a nonzero denominator eliminates `ArithmeticException` from division by 0; division still has the special overflow rule at `Integer.MIN_VALUE / -1`, for which Java returns `Integer.MIN_VALUE`.

**Distinguish clearly**:

- **`denominator ∈ NONZERO`**: proven nonzero under the current model and assumptions.
- **`denominator ∈ ⊤`**: may be 0; safety not yet proven.
- **`denominator ∈ ZERO`**: definitely 0 on the path under inspection; integer division will throw if executed.

### 10.3. Knowing Non-Negative Is Still Insufficient for Array Bounds

```java
static int read(int[] values, int index) {
    if (index < 0) {
        return -1;
    }
    return values[index];
}
```

At `values[index]`, the sign domain indicates `index = NONNEG`. Yet `index` can still be **greater than or equal to `values.length`**, and `values` can be `null`. Sign analysis only answers questions about **sign**, which is not enough to prove array access safe; interval/relational domains and nullness information are also needed.

## 11. Limitations: Precision and Sources of False Alarms

### 11.1. Signs Do Not Retain Magnitude

Both `1` and `2_000_000` have sign `POS`, even though their significance when comparing thresholds or multiplying differs greatly. Given `x ∈ POS`, `x > 100` can be true or false; the sign domain cannot prove one branch definitely taken.

### 11.2. Signs Do Not Retain Relationships Between Two Variables

```java
static int cancel(int x) {
    int y = x;
    return x - y;
}
```

The result is always 0. Yet if an analyzer stores the signs of `x` and `y` **independently**, subtracting two `⊤` values can yield `⊤`. Recognizing assignments, equality relationships, or correlated analysis is needed to conclude `ZERO`.

The same principle applies to pairs of values from two branches depending on the same condition: merging per-variable information separately can generate impossible combinations, causing *false positives*.

### 11.3. Heap, Aliasing, and Method Calls

```java
final class Counter {
    int value;
}

static int readAfterChange(Counter a, Counter b) {
    a.value = 0;
    return b.value;
}
```

If `a == b`, the return value is 0. If `a != b`, we do not yet know the sign of `b.value` without further information. Field analysis requires **alias/points-to** models, heap state, and call side effects.

With dependency injection, reflection, native code, unmodeled libraries, or incomplete classpath information, a tool may not know how a call changes values. To maintain sound coverage, the analyzer must **widen state** when values might have changed, rather than mistakenly retaining the old sign.

### 11.4. Exceptions and Concurrency

If an expression throws an exception, the normal path to subsequent statements is no longer taken. Java CFGs must account for relevant exception edges. For variables shared across threads, sign information also depends on memory visibility and synchronization; single-threaded reasoning alone may not suffice to assert whole-program invariants.

### 11.5. False Positives and False Negatives

| Case | Mechanism | How to verify |
| --- | --- | --- |
| **False positive** | Sign domain `⊤` still contains `ZERO` even though other constraints exclude 0 | Check guards, constant values, interval domain, and variable relationships |
| **False positive** | Mutually exclusive branches are merged, producing spurious combinations | Check path conditions and variable dependencies |
| **False negative** | Transfer function uses mathematical sign table but ignores Java overflow | Check `int`/`long`, `Math.abs`, integer division, and boundary values |
| **False negative** | Analysis misses modules, exception paths, or side effects via dynamic calls | Check coverage, bytecode, classpath, and library models |
| **Inconclusive** | Rule disabled, reports filtered, job skipped or errored | Check scan status and configuration before concluding |

**A result of 0 warnings is not proof that a program has no bugs.** It only says the tool reported no findings under the rules, scope, and assumptions applied in the completed analysis run.

## 12. Comparing the Sign Domain with Other Abstract Domains

| Domain | Example representation | Questions answered well | What cannot be inferred |
| --- | --- | --- | --- |
| **Sign** | `NEG`, `ZERO`, `NONZERO` | Can it be 0? Can it be negative? | Exact value? Does it exceed array length? |
| **Constant propagation** | `CONST(7)`, `UNKNOWN` | Definitely equal to a single value? | When variable is in `{3,7}`, cannot represent both |
| **Finite value set** | `{0, 2, 5}` | Which discrete values are possible? | Hard to keep large or infinite sets |
| **Interval** | `[-10, 20]` | Lower/upper bounds and threshold conditions | "Holes" between values |
| **Nullness** | `NULL`, `NONNULL`, `MAYBE_NULL` | Can reference be null? | Numeric values and arithmetic relationships |
| **Taint** | `TAINTED`, `CLEAN` | Can untrusted data reach a sink? | Whether a tainted variable is negative/positive |
| **Relational domain** | `x < y`, `x == y` | Constraints across multiple variables | May cost more analysis resources |

Domains can be **combined**. For example, to prove a division safe, the sign domain may suffice if it proves the denominator is `NONZERO`; to prove a loop counter stays within array bounds, intervals or index–length relationships are needed as well.

## 13. Reading a Practical Warning in IDE, Build, and CI

Suppose a Java analysis tool emits an illustrative report:

```text
Rule: possible-division-by-zero
File: BillingService.java
Expression: amount / rate
Abstract state at call site: rate = {NEG, ZERO, POS}
Finding: denominator may be zero
Analysis: completed; module=checkout
```

To interpret it soundly:

1. **Identify the rule:** This is a **possible** division-by-0 warning; the tool has not claimed the division definitely fails.
2. **Trace how the value is produced:** Where is `rate` assigned, is there any `rate != 0` guard before the division, and are there back edges modifying state?
3. **Read the abstract domain:** `{NEG, ZERO, POS}` may reflect a genuinely unconstrained input or precision lost by merging branches.
4. **Check Java semantics:** Does the division use `int`, `long`, `float`, or `double`? For floating-point numbers, division by 0 has different semantics from integer division.
5. **Check the model:** Are callers, callees, classpath, bytecode, reflection, shared variables, and exception paths sufficiently modeled?
6. **Verify against reality:** Write tests for `rate = 0` and paths through guards; fix the input contract or check logic if a buggy path is found.
7. **Verify the pipeline:** Check the right commit, rule profile, suppressions, baseline, number of scanned files, and CI job completion status before saying "clean".

A valid warning sometimes requires fixing with a value-checking condition; when a warning is a false positive, record clear **evidence of the path/condition** and the suppression rationale if suppressed, rather than disabling rules broadly.

## 14. Self-Check Practice

### Exercise A — Merging Signs Across Two Branches

```java
static int choose(boolean flag) {
    int value;
    if (flag) {
        value = -8;
    } else {
        value = 5;
    }
    return value;
}
```

**Questions:**

1. On the two branches, what sign does `value` have?
2. At the merge point right before `return`, what is the sign domain value?
3. Can we assert `value != 0`?

**Answer:** The true branch is `NEG`, the false branch is `POS`. Join yields `NONZERO = {NEG, POS}`. Because both branches assign nonzero values and no subsequent modification occurs, `value != 0` can be asserted in this method.

### Exercise B — Condition Filtering and Unreachable Paths

```java
static int guarded(int x) {
    if (x <= 0) {
        return 0;
    }
    if (x < 0) {
        return -1;
    }
    return x;
}
```

**Question:** What is the sign of `x` at the `x < 0` check? Does the `return -1` branch execute?

**Answer:** Passing `x <= 0` without returning means `x = POS`. Intersecting `POS ⊓ NEG = ⊥`, so the `return -1` branch is unreachable. The method returns 0 when `x <= 0`, and returns `x` when `x > 0`.

### Exercise C — Java Overflow Trap

```java
static int square(int x) {
    return x * x;
}
```

**Question:** If `x = POS`, can we assert the result of `square(x)` is `POS`? Give a counterexample.

**Answer:** No. For `x = 65_536`, `int` multiplication gives 0 due to overflow: `65_536 * 65_536 == 0` under Java `int` semantics. For other values, the square can also be negative after overflow. The rule `POS × POS → POS` applies only when overflow has been ruled out.

### Exercise D — Checking Division by Zero

```java
static int ratio(int numerator, int divisor) {
    if (divisor != 0) {
        return numerator / divisor;
    }
    return 0;
}
```

**Question:** On the path `numerator / divisor`, what sign domain value does `divisor` have? Can the integer division-by-0 warning be eliminated?

**Answer:** The true branch of `divisor != 0` filters `divisor` from `⊤` to `NONZERO`. Within this method, since `divisor` is not modified between the check and the division, the division-by-0 risk on that path can be ruled out.

### Exercise E — Fixed Point

```java
static int marker(boolean active) {
    int mark = 0;
    while (active && mark == 0) {
        mark = 7;
    }
    return mark;
}
```

**Question:** Compute the sign state of `mark` at the header after joining the loop entry and back edge; state the result once the state stabilizes.

**Answer:** The incoming state is `ZERO`. After a pass through the body, `mark = 7` gives `POS`. Join at the header is `ZERO ⊔ POS = NONNEG`. The next analysis pass keeps `NONNEG`, reaching a fixed point. Actual values of `mark` in this example belong to `{0, 7}`, though the sign domain only expresses `{ZERO, POS}`.

## 15. Takeaways

- The **sign domain** replaces integer value sets with eight combinations of the three signs `NEG`, `ZERO`, `POS`, including `⊥` (unreachable) and `⊤` (unknown sign).
- **`join` is sign-set union**, used at control-flow merge points; **`meet` is intersection**, supporting condition filtering. Paths with empty state `⊥` are infeasible in the model.
- Analysis traverses the **CFG**, applies **transfer functions**, and iterates over **back edges** to a **fixed point**; the finite sign domain requires no widening when transfer functions are monotone.
- **Java arithmetic requires modeling overflow**: `POS + POS` and `POS * POS` are not automatically `POS`; `-Integer.MIN_VALUE` and `Math.abs(Integer.MIN_VALUE)` remain negative.
- The sign domain is useful for questions like **"can it be 0 / negative / positive?"**, but insufficient for arbitrary thresholds, array bounds, inter-variable relationships, or security data paths.
- When inspecting warnings in **IDEs, builds, and CI**, check the path, rule, Java semantics, classpath, and analysis scope before confirming a bug or marking a false positive.
