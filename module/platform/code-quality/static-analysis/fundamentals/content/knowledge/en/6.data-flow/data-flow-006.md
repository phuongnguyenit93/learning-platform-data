# Constant Propagation and Possible Value Sets

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we learn how to statically analyze Java source code and bytecode using control-flow graphs (CFGs), data-flow analysis, and abstract interpretation to detect bugs, security risks, and code quality issues. A key question is: **at a given statement, which values can a variable hold?**

If a tool proves `x` always equals `5`, it can precompute `x + 3 = 8` or eliminate an impossible branch. If the tool only knows `x` belongs to `{0, 5}`, a sound conclusion must preserve **both possibilities**; it must not arbitrarily pick one value. From this problem emerge two closely related techniques:

- **Constant propagation:** determines whether a variable or expression **definitely** equals a single constant value at each program point.
- **Possible-value analysis / value-set analysis:** approximates the **set of values** a variable can hold, preserving multiple possibilities instead of just one constant.

This lesson in the **Data Flow** chapter explains abstract domains, transfer functions, information merging, loops, precision limits, and practical application in Java analysis across IDEs, builds, and CI.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish knowing **definitely equal to one constant** from knowing **may belong to a set of values**.
2. Compute constant propagation across assignments, expressions, branches, and join points in a CFG.
3. Explain the `UNREACHABLE / CONST(c) / UNKNOWN` domain, the `join` operation, and the meaning of a fixed point.
4. Construct examples with finite value sets, and recognize when intervals, symbolic domains, or other abstractions are needed.
5. Use analysis results to evaluate path feasibility, division-by-zero errors, array out-of-bounds, and input-related warnings.
6. Identify sources of **false positives** and **false negatives** when tools handle Java, bytecode, objects, libraries, and control flow.

## 2. Why Analyze Values Instead of Just Reading Statements?

Consider the Java method:

```java
static int calculate(boolean discounted) {
    int price = 100;
    int fee;

    if (discounted) {
        fee = 10;
    } else {
        fee = 10;
    }

    int total = price + fee;
    return total;
}
```

A human reader can conclude `total` is always `110`, regardless of `discounted`. A tool can also infer this **without executing the method**: both branches assign `fee = 10`, then `price + fee = 100 + 10`.

Change the `else` branch to `fee = 20`:

```java
static int calculate(boolean discounted) {
    int price = 100;
    int fee;

    if (discounted) {
        fee = 10;
    } else {
        fee = 20;
    }

    return price + fee;
}
```

Now `fee` is **not a single constant** at `return`. Two valid conclusions at different levels of granularity are:

- Constant propagation: `price = 100`, `fee = UNKNOWN`, result `UNKNOWN`.
- Value-set analysis: `price ∈ {100}`, `fee ∈ {10, 20}`, result `∈ {110, 120}`.

The `UNKNOWN` information in the constant-propagation domain does not mean the program runs with arbitrary values; it only indicates that **this analysis domain cannot represent a single constant**. A richer domain can safely represent both values.

## 3. CFG, State, and Transfer Functions

Data-flow analysis operates on a **control-flow graph** (CFG): each edge represents how the program **may** transition between statements or blocks. At each point, the analyzer maintains an **abstract state** mapping variable/value names to known facts.

For example, after:

```java
int a = 4;
int b = a + 2;
```

the state can be written:

```text
{ a -> CONST(4), b -> CONST(6) }
```

After reassigning `a = 9`, the new state is `{ a -> CONST(9), b -> CONST(6) }`. A **flow-sensitive** analysis distinguishes states before and after assignments, avoiding the mistake of assuming `b` changes automatically when `a` is reassigned. In Java, primitive `int` variables are passed by value.

A **transfer function** describes the effect of a block/statement on the state:

```text
state_out = transfer(statement, state_in)
```

Examples:

| Statement | Before statement | After statement |
| --- | --- | --- |
| `x = 4;` | `x = UNKNOWN` | `x = CONST(4)` |
| `y = x + 3;` | `x = CONST(4)` | `y = CONST(7)` |
| `x = externalInput();` | `x = CONST(4)` | `x = UNKNOWN` if no call model is present |
| `z = y * 2;` | `y = CONST(7)` | `z = CONST(14)` |
| `y = z - 14;` | `z = CONST(14)` | `y = CONST(0)` |

This is **abstract evaluation**: performing operations on what is known about values rather than running with concrete data from all executions.

## 4. Abstract Domain of Constant Propagation

A classic domain for each integer value consists of:

1. **`⊥` — UNREACHABLE:** no feasible execution path reaches that point in the model yet (or initial unreached state, depending on algorithm design).
2. **`CONST(c)`:** every **considered** execution reaching this point has a value equal to constant `c`.
3. **`⊤` — UNKNOWN / NOT_A_CONSTANT:** cannot prove a single constant; the value may vary.

For `int`, `c` is a concrete Java `int` value. The symbols `⊥` and `⊤` carry **abstract domain** meanings, not Java `null` or Java keywords.

### 4.1. Precision Ordering and the `join` Operator

Under the commonly used information ordering:

```text
             UNKNOWN (⊤)
            /     |     \
       CONST(0) CONST(1) CONST(2) ... CONST(c)
            \     |     /
          UNREACHABLE (⊥)
```

Each `CONST(c)` is more precise than `UNKNOWN`; `⊥` represents no reachable value. Different `CONST(c)` values are **incomparable** under this ordering.

When two control flows merge, use `join` to retain all possibilities:

| Join operation | Result | Explanation |
| --- | --- | --- |
| `⊥ ⊔ CONST(5)` | `CONST(5)` | Unreachable path adds no possibilities |
| `CONST(5) ⊔ CONST(5)` | `CONST(5)` | Same value on both paths |
| `CONST(5) ⊔ CONST(7)` | `⊤` | No longer a single constant |
| `CONST(5) ⊔ ⊤` | `⊤` | Flow with unknown value can yield multiple possibilities |
| `⊤ ⊔ ⊤` | `⊤` | Adds no specific information |

When analyzing a variable that may hold any value from method input, **initialize it to `⊤`**, not `⊥`. `⊥` is reserved for unreachable paths or unvisited states by analysis convention. Confusing the two symbols can produce wrong conclusions, such as treating an unknown variable as impossible.

### 4.2. Operations on Constants

Common sound rules:

```text
CONST(a) + CONST(b) -> CONST(javaIntAdd(a, b))
CONST(a) * CONST(b) -> CONST(javaIntMultiply(a, b))
CONST(a) + UNKNOWN  -> UNKNOWN        (in the basic domain)
```

When reasoning about Java `int`, arithmetic must use **exact Java semantics**, including 32-bit integer overflow. For example:

```java
int x = Integer.MAX_VALUE;
int y = x + 1;
```

The Java `int` result of `y` is `Integer.MIN_VALUE` because addition wraps around under 32-bit two's complement arithmetic. An analyzer computing with unbounded mathematical integers and concluding `y = 2147483648` would **fail to reflect actual Java `int` values**.

For division, if the denominator is definitely 0, integer division throws `ArithmeticException`; you must not fabricate `CONST(result)` as if normal execution continues. For `float`/`double`, handle `NaN`, infinity, `-0.0`, and floating-point semantics rather than blindly applying integer rules.

## 5. Constant Propagation Across Branches and Join Points

Returning to the example where `fee` equals 10 on both branches:

```mermaid
flowchart TD
    E["price = 100"] --> C{"discounted?"}
    C -->|true| T["fee = 10"]
    C -->|false| F["fee = 10"]
    T --> J["join: fee = CONST(10)"]
    F --> J
    J --> R["total = 110; return total"]
```

Step by step:

1. At `E`: `price = CONST(100)`.
2. At `T`: `fee = CONST(10)`; at `F`: `fee = CONST(10)`.
3. At `J`: `CONST(10) ⊔ CONST(10) = CONST(10)`.
4. At `R`: `total = CONST(110)`.

If `F` assigns `fee = 20`, the result at `J` is `UNKNOWN` in the constant-propagation domain. The contrast is clear:

| Two paths reaching a point | Constant propagation | Value set |
| --- | --- | --- |
| `x = 3`, `x = 3` | `CONST(3)` | `{3}` |
| `x = 3`, `x = 8` | `UNKNOWN` | `{3, 8}` |
| `x = 3`, other path unreachable | `CONST(3)` | `{3}` |
| `x = 3`, other path from arbitrary data | `UNKNOWN` | Wide / unknown value set |

### 5.1. Branch Edges and State Filtering

A condition-sensitive analysis can use `if (x == 4)` to **filter** values on the `true` and `false` branches. Given `x ∈ {4, 7}` before the condition:

- `true` branch: `x ∈ {4}`.
- `false` branch: `x ∈ {7}`.

If an analysis works strictly at the block level and **does not use conditions to narrow the domain**, it may keep `x ∈ {4, 7}` on both branches, producing spurious paths. This narrowing capability depends on the tool's technique and sensitivity level, and is not automatically present in every analyzer.

## 6. Possible Value Sets: A Richer Domain

Constant propagation records **a single value** or `UNKNOWN`. **Value-set analysis** can keep a finite set of values:

```text
V(x) = {1, 4, 9}
V(y) = {0, 2}
V(x + y) ⊆ {1, 3, 4, 6, 9, 11}
```

For independent operands and addition without extra constraints, the analyzer can compute the set by combining all pairs:

```text
addSets(A, B) = { javaIntAdd(a, b) | a ∈ A, b ∈ B }
```

In this example, the six-element set is the Cartesian combination. However, if `x` and `y` are **correlated**, not every pair is feasible. Computing the Cartesian product still produces a safe **over-approximation** of possible values, though it may include values that never occur.

### 6.1. Set Domain, Union, and Size Bounds

In theory, one could use `P(Int32)` (subsets of Java `int` values). Because `int` has far too many values, storing every subset precisely is impractical.

A pragmatic domain typically retains sets up to size `K`:

```text
VALUES({2, 4})
VALUES({1, 3, 5})
TOP_VALUES (too broad / unknown)
BOTTOM_VALUES (no reachable state)
```

Example with `K = 3`:

```text
{1, 2} union {2, 3} = {1, 2, 3}
{1, 2, 3} union {4} = TOP_VALUES
```

This is an **abstraction policy**; it does not mean the variable suddenly takes every value when a fourth value appears. `TOP_VALUES` indicates the domain **has lost granularity**. Widening to `TOP` bounds cost and aids convergence, at the expense of potential extra warnings.

### 6.2. Value Sets vs. Intervals

Given `x ∈ {-5, 5}`:

- **Finite set:** `{-5, 5}` — definitely knows `x != 0`.
- **Interval:** `[-5, 5]` — includes 0 even though it does not actually occur.
- **Constant propagation:** `UNKNOWN` — cannot retain a single constant.

When checking `10 / x`, an interval analyzer might warn "denominator may be 0"; that could be a **false positive** when only `-5` or `5` is possible. A finite value-set domain can eliminate that warning in this example.

Conversely, for a variable ranging from 0 to 1000000, the representation `[0, 1000000]` is vastly more compact than enumerating one million and one values. **No single abstract domain is best for every problem.**

| Domain | Example information | Strengths | Typical limitations |
| --- | --- | --- | --- |
| Constants | `CONST(7)` or `UNKNOWN` | Cheap, simple, strong for folding expressions | Loses precision when more than one value exists |
| Finite sets | `{2, 4, 8}` | Keeps exact discrete possibilities | Set size can blow up |
| Intervals | `[0, 100]` | Compact for contiguous ranges | Loses "holes" in the set, e.g., missing 0 |
| Signs | `NEGATIVE`, `ZERO`, `POSITIVE` | Fits simple sign checks | No concrete numeric bounds |
| Nullness | `NULL`, `NONNULL`, `MAYBE_NULL` | Useful for Java references | Does not represent detailed values |
| Relational/constraints | `x < y`, `x == y + 1` | Preserves dependencies among variables | High cost, hard to scale |

## 7. Propagation Algorithm on the CFG and Fixed Points

For each basic block `B`, we compute states before and after:

```text
IN[B]  = JOIN(OUT[P] for all predecessors P of B)
OUT[B] = TRANSFER_B(IN[B])
```

`JOIN` merges information across **paths that can reach B**. In forward may-analysis, joining must keep all possibilities, e.g., `CONST(3) ⊔ CONST(7) = UNKNOWN`; in value-set domains, it is typically set union followed by abstraction.

Example **worklist** algorithm:

```text
Initialize state at entry from parameters and known preconditions.
Mark other blocks as unreachable (BOTTOM).
Add entry to worklist.

while worklist is not empty:
    B = pop a block
    new_in = JOIN(OUT of feasible predecessors)
    new_out = TRANSFER_B(new_in)
    if new_out differs from OUT[B]:
        OUT[B] = new_out
        add successors of B to worklist

When worklist is empty: result has stabilized in the active domain.
```

This is **pseudocode**: real implementations must handle entry state, edge conditions, and traversal scheduling carefully. More precise analyses can keep states **per edge** to filter on `if` conditions, rather than keeping only one merged state per block.

### 7.1. Loops Require Multi-Pass Analysis

```java
static int countToThree() {
    int n = 0;
    while (n < 3) {
        n++;
    }
    return n;
}
```

At the loop header, `n` can equal `0`, `1`, `2`, `3` across iterations; when `n < 3` becomes false, it returns `3`.

- **Basic constant propagation:** at the header, info from `n = 0` meets info from the back edge; once multiple distinct values arrive, it becomes `UNKNOWN` and cannot prove the return value is 3.
- **Bounded value sets with condition filtering:** can successively track `{0}`, `{0,1}`, `{0,1,2}`, `{0,1,2,3}`, then on the `false` edge of `n < 3` infer `n = 3`.
- **Interval domain:** can infer useful bounds if analysis and condition filtering are precise enough, though results depend on the algorithm and widening rules.

Information at the header is affected by **both the initial entry path and the back edge**. Traversing the CFG once without re-evaluating when states change can miss values generated on later iterations.

### 7.2. Why Must Convergence Be Guaranteed?

The loop:

```java
int n = 0;
while (moreWork()) {
    n++;
}
```

can cause `n`'s value set to grow with every iteration. With size-bounded finite sets, the analyzer can lift to `TOP` once the threshold is exceeded. With interval domains lacking explicit finite bounds, algorithms may use **widening** to reach a fixed point in finite time.

A **fixed point** is a state where re-applying the data-flow equations no longer changes the abstract result. It is a fixed point **in the analysis domain**, not a claim that the actual program has stopped looping.

## 8. Distinguishing Constant Propagation from Compiler Constant Folding

Two concepts often appear together yet are not identical:

- **Constant folding:** precomputing an expression whose operands are already known, e.g., `3 * 4` into `12`.
- **Constant propagation:** propagating constant values of variables across statements and control paths, thereby creating opportunities for constant folding.

Example:

```java
int rate = 4;
int base = rate * 3;
int tax = base + 2;
```

Propagation establishes `rate = 4`, enabling `base = 12` and then `tax = 14`. However, **static analysis for warnings** and **compiler optimization** have different goals: an analyzer may leave code intact and merely use the facts to prove a branch unreachable; a compiler may transform the program if semantics are preserved.

Java also defines **compile-time constant expressions** and **constant variables** in the language specification. Not every value an analyzer proves constant at a point is a *constant expression* treated specially by the Java compiler. For instance, a parameter inferred to be 5 along a specific call path does not automatically become a `static final` declaration or compile-time constant.

## 9. Precision Analysis: Path Sensitivity and Variable Correlations

Even value-set analysis can produce values that **never actually occur** if it merges correlated states:

```java
static int correlated(boolean flag) {
    int x;
    int y;
    if (flag) {
        x = 1;
        y = 10;
    } else {
        x = 2;
        y = 20;
    }
    return x + y;
}
```

True return values belong strictly to `{11, 22}`. Yet if we only store **independent per-variable sets** at the join point:

```text
x ∈ {1, 2}
y ∈ {10, 20}
```

then cross-combining addition can infer `{11, 12, 21, 22}`. Both `12` and `21` are **spurious possibilities** created by losing the correlation between `x` and `y`. This is a safe **over-approximation** of possible values, but it can cause false positives.

Preserving `(x, y) ∈ {(1,10), (2,20)}` requires correlated state representation, path-sensitive analysis, or a **relational abstract domain**. These options generally cost more.

### 9.1. Feasible Edges Differ from Edges Drawn on a CFG

```java
int x = 4;
if (x == 9) {
    dangerousOperation();
}
```

Constant propagation infers `4 == 9` is always false and can prune the branch in the model. When a tool fails to propagate `x`, that branch may remain in the CFG and generate warnings on an **infeasible path**.

Conversely, if an analyzer **falsely claims** a constant due to missing side-effect models or alias mistakes, it can prune away real buggy paths. Therefore, preserving all possible values (*sound over-approximation* under stated assumptions) matters when using results to suppress warnings or certify safety.

## 10. Java-Specific Considerations

### 10.1. Local Variables, Fields, and Aliases

Simple local `int` variables are easier to analyze than object fields:

```java
final class Holder {
    int value;
}

static int readAfterUpdate(Holder a, Holder b) {
    a.value = 7;
    return b.value;
}
```

If `a == b`, the return value is 7. If `a != b`, the result is the current value of `b.value`, which may differ from 7. An analysis looking solely at variable names without **alias/points-to analysis** cannot infer this accurately.

With fields, arrays, collections, `volatile`, or objects shared across threads, values also depend on heap state, synchronization, and out-of-scope calls. An analyzer may have to **forget constants** at points with unmodeled heap mutations to avoid wrong conclusions.

### 10.2. Method Calls and Interprocedural Analysis

```java
static int twice(int x) {
    return x * 2;
}

static int caller() {
    return twice(6);
}
```

Interprocedural analysis can infer `caller() = 12` when knowing `twice`'s semantics. An **intraprocedural** analysis may treat `twice(6)` as `UNKNOWN` if it lacks a **method summary**.

With interface dispatch, reflection, native methods, dependency injection, or unmodeled libraries, knowing possible return values is harder. Conclusions are trustworthy only within the **class scope, classpath, entry points, and assumptions** used by the tool.

### 10.3. Exceptions and Non-Normal Continuation Branches

```java
static int divide(int denominator) {
    int numerator = 10;
    return numerator / denominator;
}
```

If `denominator = 0`, integer division throws `ArithmeticException` instead of returning a value. When analyzing with a CFG containing **normal/exceptional** edges, the value at `return` comes only from non-throwing paths. Do not assign a constant result to the divide-by-zero path.

Similarly, `try`/`catch`/`finally`, `break`, `continue`, and `return` affect which states reach each block. Ignoring exception flow can break both correctness and security analyses.

### 10.4. Data External to the Program

```java
String region = System.getenv("APP_REGION");
```

The value of `region` depends on runtime configuration. Seeing the variable name `region` or one value during a test run **does not prove the value is constant across all environments**. An analysis might use value sets from verified deployment config, or keep `UNKNOWN` without justification.

## 11. Applications to Bug and Security Detection

### 11.1. Division by Zero

```java
static int ratio(boolean useDefault) {
    int denominator = useDefault ? 2 : 0;
    return 100 / denominator;
}
```

The value set of `denominator` is `{0, 2}`. There is a path causing `ArithmeticException` when `useDefault == false`. Basic constant propagation only gets `UNKNOWN`; value-set analysis reveals **0 is a concrete possibility**.

### 11.2. Array Indexing

```java
static int choose(int[] values, boolean pickSecond) {
    int index = pickSecond ? 1 : 3;
    return values[index];
}
```

Knowing `index ∈ {1, 3}` is part of the evidence. To conclude the access is safe, we also need `values != null` and `values.length > 3`. The value set of `index` alone **does not prove** the access is valid. For instance, on a two-element array, the `index = 3` branch causes `ArrayIndexOutOfBoundsException`.

### 11.3. Taint Analysis and Path Selection to Sinks

```java
static void execute(java.sql.Statement st, String userInput, boolean safeMode)
        throws java.sql.SQLException {
    String sql;
    if (safeMode) {
        sql = "SELECT id FROM users";
    } else {
        sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    }
    st.executeQuery(sql);
}
```

Constant/value-set propagation can help identify fixed values and feasible branches. However, **taint analysis** answers a different question: can untrusted data from `userInput` reach the sensitive sink `executeQuery`? On the `safeMode == false` branch, the SQL string is concatenated with input and poses a SQL injection risk.

Therefore, **never equate "non-constant output" with "tainted output"**. A non-constant value can be safe, while a constant value can be a misconfiguration or hardcoded secret. Constant, value-set, taint, and nullness domains are often combined, each guarding a distinct property.

The fix for input values passed into SQL is using **`PreparedStatement` and parameterizing values**, while also checking access controls and handling cases needing dynamic SQL identifier validation.

## 12. Reading Java Analysis Warnings in IDE, Build, and CI

Hypothetical report example:

```text
Rule: possible-division-by-zero
Location: OrderCalculator.java:42
Expression: amount / divisor
Abstract values of divisor: {0, 2}
Path: branch useDefault=false -> divisor=0 -> division
Analysis: completed for module checkout
```

To evaluate the result:

1. **Read the rule and evidence:** did the tool prove the denominator can be 0, or simply fail to prove it non-zero? Those are two different conclusions.
2. **Inspect join points:** which branch does 0 come from? Did `join` merge info from paths that cannot occur together?
3. **Check loops and side effects:** are there assignments or calls losing constantness before reaching the division?
4. **Check Java assumptions:** `int`/`long` or floating-point? Are there exceptions, aliases, reflection, native code, or unmodeled runtime sources?
5. **Verify scan scope:** right commit, module, classpath, rules, severity filters, baseline, and job status?
6. **Verify and fix root cause:** write a test representing the suspect branch, fix the guard or input contract, and re-run analysis.

Two interpretation pitfalls to avoid:

- **False positive:** the abstract domain is too broad, permitting a value/path that cannot occur in the real program.
- **False negative:** unscanned code, missing library models, paths pruned by false assumptions, or a rule that does not cover the real bug pattern.

A **"0 warnings"** message only means no findings were reported within the **scope, configuration, and assumptions** of that completed analysis run; it does not prove all runtime values were examined accurately.

## 13. Practice: Computing Constants and Value Sets by Hand

Consider the Java snippet:

```java
static int total(boolean vip, boolean rush) {
    int base = 40;
    int bonus;

    if (vip) {
        bonus = 5;
    } else {
        bonus = 10;
    }

    int amount = base + bonus;
    if (rush) {
        amount += 2;
    }
    return amount;
}
```

**Questions:**

1. After `base = 40`, what does the constant-propagation domain store?
2. Immediately after `if (vip)`, what is the constant domain for `bonus`? What is the value-set domain for `bonus`?
3. Before `if (rush)`, what values can `amount` take?
4. After the `if (rush)` join point, what can the return value set be? What does basic constant propagation conclude?
5. If an analyzer only knows the interval `[45, 52]`, could it report a possibility of `amount == 48` even if that value is unreal?
6. Suppose there is a constraint `rush == vip`; does merging independent sets create spurious values?

**Answers and Explanations:**

1. `base = CONST(40)`.
2. `bonus = UNKNOWN` in the constant domain; `bonus ∈ {5, 10}` in the value-set domain.
3. `amount ∈ {45, 50}`.
4. If `rush == false`, values are `{45, 50}`; if `rush == true`, values are `{47, 52}`. Combined: **`{45, 47, 50, 52}`**. Basic constant propagation records `UNKNOWN`.
5. Yes. The interval `[45, 52]` contains 48 whereas the exact set in question 4 does not; this is a spurious possibility from abstraction.
6. Yes. With `rush == vip`, only two combinations occur: `vip=true, rush=true → 47` and `vip=false, rush=false → 50`. The exact set is **`{47, 50}`**, smaller than the set in question 4.

### Extended Loop Exercise

```java
static int repeat() {
    int x = 0;
    for (int i = 0; i < 2; i++) {
        x += 3;
    }
    return x;
}
```

Draw the CFG with points **init → condition → body → update → condition → exit**, then record `x`'s value set at the **header** after considering all iterations: `{0, 3, 6}`. With proper filtering on `i >= 2` and tracking the correlation between `i` and `x`, the return value can be proven to be **6**. Basic constant propagation merging multiple values at the header loses that information. This illustrates how **domain precision and path conditions** govern conclusions.

## 14. Key Takeaways

- **Constant propagation** confirms a single value at a program point; **possible value sets** retain multiple possibilities, e.g., `{2, 8}`.
- The constant domain has `⊥` (unreachable), `CONST(c)` (definitely equals `c`), and `⊤` (no single constant determined); `join` merges information across paths.
- The CFG and **transfer functions** determine pre/post-statement states; a **worklist** iterates through loops to a **fixed point**.
- Value sets, intervals, nullness, taint, and relational domains retain different kinds of facts; choose a domain matching the check's question and cost limits.
- To avoid wrong conclusions on Java, account for **`int` overflow, exceptions, aliases/heap, interprocedural calls, libraries, and runtime configuration**.
- When reading warnings in IDE/build/CI, verify **possible values, paths, scope, and analyzer assumptions**; a warning can be a false positive, while zero warnings does not prove zero bugs.
