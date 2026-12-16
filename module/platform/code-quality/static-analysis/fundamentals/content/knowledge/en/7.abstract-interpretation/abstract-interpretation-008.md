# Abstract Transfer Functions for Assignments, Operations, and Conditions

In Java static analysis, we usually do not know the exact runtime values of variables. Even so, we can deduce that `count` lies in `[0, 10]`, `user` is definitely not `null`, or `query`'s data **may** come from an untrusted source. This works through **abstract interpretation**: replacing infinitely many concrete states with approximate descriptive states, then simulating the effect of each statement via an **abstract transfer function**.

This lesson belongs to the **Abstract Interpretation** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. The focus is how to construct transfer functions for **Java assignments, arithmetic/logical operations, and conditions**, and then chain those functions along a control-flow graph (CFG). Understanding them clarifies how source/bytecode analyzers detect null dereferences, division by 0, value-range bugs, and security data flows—as well as how to explain false positives when configuring tools in IDEs, builds, or CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **concrete state**, **abstract state**, abstract domains, and the **concretization** function `γ`.
2. Define the transfer function `F#` of assignment `x = e` and compute the effect of addition, subtraction, multiplication, and division in the **interval domain**.
3. Use the **filter/assume function** `assume#` to narrow states on the `true`/`false` edges of `if`, `&&`, and `||`.
4. Hand-trace an analysis across branches, merge states at join points, and understand why loops require a **fixpoint**.
5. Recognize limitations regarding integer overflow, exceptions, side effects, aliasing, and library calls before concluding whether a warning is true or false.

## 1. From Concrete States to Abstract States

A program's **concrete state** can be viewed as a mapping from variables/memory locations to their current values. For instance:

```text
σ1 = { x = 2,  y = 5 }
σ2 = { x = 7,  y = 10 }
σ3 = { x = -1, y = 2 }
```

Without knowing the inputs, a static analyzer cannot pick just one of those states. It stores an **abstract state** `σ#` representing **a set** of concrete states:

```text
σ# = { x ∈ [-1, 7], y ∈ [2, 10] }
```

The notation `[l, u]` denotes all integers from `l` to `u`, inclusive. For example, `x ∈ [-1, 7]` covers the possibilities `x = 2`, `x = 7`, `x = -1`, while potentially also containing values that never appear on any execution path. That is the price of using a compact model.

### 1.1. The Interval Domain and Special Elements

In a simple integer interval domain:

- `[2, 5]` represents the values 2, 3, 4, 5.
- `[0, +∞]` represents non-negative values under the **mathematical integer model**.
- `[-∞, +∞]` is the **unbounded/unknown bounds** state of a variable in that model, commonly denoted `⊤` (*top*).
- `⊥` (*bottom*) represents **no feasible state**; for example, after constraining `x ∈ [1, 3]` with `x > 10`.

In Java, `int` and `long` are bounded types and operations can overflow; the symbol `±∞` here is a **convenient notation of the analysis domain**, not a value Java `int` can store. A sound analyzer must separately handle overflow semantics or bound domains by actual data type.

The **concretization function** `γ` specifies the set of concrete states represented by an abstract value. For example:

\[
\gamma([2,5])=\{2,3,4,5\}.
\]

The ordering `a# ⊑ b#` means `a#` is **at least as precise as** `b#` if every value in `γ(a#)` is in `γ(b#)`. We have:

```text
[2, 3] ⊑ [1, 5] ⊑ [-∞, +∞]
```

Moving up in this ordering usually means **keeping more possibilities and less precise information**.

### 1.2. Abstract Domains Need Not Be Numeric Intervals

| Domain | Example abstract value | Used to prove or warn about |
|---|---|---|
| **Interval** | `x ∈ [1, 8]` | Potential division by 0, out of bounds, negative values |
| **Sign** | `NEGATIVE`, `ZERO`, `POSITIVE`, or sets of signs | Sign checks, division, and branches |
| **Nullness** | `NULL`, `NON_NULL`, `MAYBE_NULL` | Dereferences, null checks |
| **Constant propagation** | `CONST(5)`, `UNKNOWN` | Branch optimization, constant conditions |
| **Taint** | `TAINTED`, `UNTAINTED`, `MAYBE_TAINTED` per policy | Untrusted data flow to sinks |

An analyzer can combine multiple domains into a **product domain**: for instance, simultaneously storing `x ∈ [0, 10]` and knowing reference `service` is non-null. However, combining domains independently can lose relationships between variables; e.g., `x = y` yet keeping two separate intervals cannot fully express `x == y`.

## 2. What Is an Abstract Transfer Function?

A concrete statement transforms state `σ` into a new state or causes a control transfer. Let `F` be the **concrete transfer function** of a normally completing operation. The analyzer uses `F#` to produce the abstract state after the operation:

\[
F^{\#}:D^{\#}\longrightarrow D^{\#}.
\]

For conservative **over-approximation**, the semantic safety condition is: every outcome that can actually occur from a state described by `a#` lies inside the outcomes described by `F#(a#)`:

\[
\{F(\sigma)\mid \sigma\in\gamma(a^{\#}),\; F(\sigma)\text{ completes normally}\}
\subseteq \gamma(F^{\#}(a^{\#})).
\]

If an operation can throw an exception, the model must **add exception states and edges**, rather than assuming every path completes normally. Similarly, effects on fields/heap must be preserved in the abstract state.

A good transfer function is typically **monotone**: a less precise input must not spontaneously produce a more precise output in violation of the ordering relation. Monotonicity supports solving data-flow equations and computing fixed points in loops.

### 2.1. Three Kinds of Operations to Distinguish Clearly

| Source operation | Abstract input | Desired result |
|---|---|---|
| **Assignment** `x = e` | Variable environment and memory state before assignment | Evaluate `e`, then update the storage of `x` if RHS completes |
| **Operations** `e1 + e2`, `e1 < e2`, `e1 / e2` | Abstract values of operands, Java types, and evaluation effects | Approximate result value; possibly accompanied by abnormal states |
| **Condition** `if (c)` | Incoming state and logical structure of `c` | Two separate states on `true` and `false` edges, narrowed by the condition |

In many frameworks, "expression evaluation" and "state transition" are implemented together because a Java expression like `x++` or `obj.update()` has **side effects**. Separating them into value and effect parts here aids understanding, but those effects must not be dropped during implementation.

## 3. Transfer Function for Assignment

For a local variable `x` and side-effect-free/exception-free expression `e`, the simple transfer function is:

\[
F^{\#}_{x=e}(\sigma^{\#})=
\sigma^{\#}[x\mapsto\operatorname{eval}^{\#}(e,\sigma^{\#})].
\]

That means computing the abstract value of the right-hand side, then **replacing** the abstract value of `x` in the environment; other variables stay unchanged. `eval#` is the expression evaluator for the chosen domain.

```java
int x = input;
int y = x + 2;
x = 0;
```

Suppose `input ∈ [1, 4]` and no overflow occurs:

| Step | `x` | `y` | Transfer |
|---|---|---|---|
| Before code | No valid local value to read yet | Undeclared | Input constraint `input ∈ [1, 4]` |
| `int x = input` | `[1, 4]` | Undeclared | Create/update symbol `x` |
| `int y = x + 2` | `[1, 4]` | `[3, 6]` | `eval#(x + 2) = [3, 6]` |
| `x = 0` | `[0, 0]` | `[3, 6]` | Reassign `x`; `y` keeps previously computed value |

At the last step, `y` does not automatically change when `x` changes: two `int` local variables hold assigned **values**, with no live reference link between `y` and the historical expression `x + 2`.

### 3.1. Strong Updates and Weak Updates

A **strong update** replaces the old state of a location that is definitely written. For example, `x = 0` on a uniquely identified local `x` replaces the old interval with `[0, 0]`.

A **weak update** is typically used when a write may affect **one of several heap locations** due to aliasing: instead of overwriting info for all potentially written locations, the analyzer keeps the join of old and new info for each potentially affected location.

```java
static class Box { int value; }

static void store(Box a, Box b, boolean chooseA) {
    Box target = chooseA ? a : b;
    target.value = 0;
}
```

If `a` and `b` can point to different objects and the tool does not know for sure which object `target` is, it **must not conclude** both `a.value` and `b.value` are definitely 0 after the assignment. Alias/heap models must keep valid possibilities; how strong or weak updates are depends on the precision of *points-to analysis*.

### 3.2. Evaluate the Right-Hand Side Before Assigning

```java
int result = 42;
result = 10 / divisor;
```

If `divisor == 0`, integer division throws `ArithmeticException` **before** the assignment to `result` completes. The state along the exception edge still has `result == 42`, although side effects already performed while evaluating the right-hand side may still persist. On the normal path, the transfer function can update `result` with the quotient.

An analyzer that naively executes `result ← eval#(10 / divisor)` without splitting off the exception edge can be wrong in both value analysis and control flow.

## 4. Transfer Functions for Arithmetic Operations

In the **interval domain**, we compute with bounds to cover all results. The formulas below use mathematical integers and assume the actual operation **does not overflow** the Java type considered.

Given `X = [a, b]`, `Y = [c, d]`:

\[
X+Y=[a+c,\;b+d].
\]

\[
X-Y=[a-d,\;b-c].
\]

For multiplication, take the min and max of the **four endpoint products**:

\[
X\times Y=\left[\min(ac,ad,bc,bd),\;\max(ac,ad,bc,bd)\right].
\]

Hand-computed example:

```text
x ∈ [-3, 6]
y ∈ [2, 4]

x + y ∈ [-1, 10]
x - y ∈ [-7, 4]
x * y ∈ [-12, 24]
```

Formulas for independent intervals can **lose relational information**. If `x ∈ [1, 10]`, `x - x` in reality always equals 0, yet independent interval subtraction yields `[-9, 9]`. Constant/symbolic analysis or a *relational domain* can prove this more precisely.

### 4.1. Division and Exception Paths

For Java integer division `x / y`, one must check **whether the denominator can be 0**:

- If `0 ∉ Y`, an interval enclosing the integer quotients under truncation toward 0 can be computed.
- If `0 ∈ Y`, the **`ArithmeticException` exception path** must be considered for `y == 0`, alongside the normal path for `y != 0`.
- One must not take a mathematical interval division lacking definition at 0 and conclude the program has no exception.

```java
static int quotient(int numerator, int denominator) {
    if (denominator == 0) {
        return 0;
    }
    return numerator / denominator;
}
```

At `return numerator / denominator`, the remaining branch of `if` guarantees `denominator != 0` (assuming the local variable is unmodified), so **division by 0** specifically is eliminated. Even so, integer division `Integer.MIN_VALUE / -1` is a Java special case: the result overflows and equals `Integer.MIN_VALUE`, without throwing an exception purely for overflow. Interval analysis must align with these semantics to draw tight conclusions.

### 4.2. Java Overflow Directly Affects Soundness

```java
int x = Integer.MAX_VALUE;
int y = x + 1; // y == Integer.MIN_VALUE due to int overflow.
```

A naive interval transfer `[MAX_VALUE, MAX_VALUE] + [1, 1]` returning `[MAX_VALUE+1, MAX_VALUE+1]` over mathematical integers **no longer describes Java `int` values**. An analyzer can:

1. Use an integer domain over **32/64-bit bit-vectors** with matching modulo arithmetic.
2. Split wrapped intervals (*wrapped intervals*) or use a more precise representation.
3. When precision is insufficient, **widen** the result to an interval covering every `int` value that could occur.

Similarly, `double`/`float` have `NaN`, infinities, and rounding rules, differing from integer operations. One cannot apply one interval formula to all types and treat it as a complete Java model.

### 4.3. Method Calls Are Not Pure Operations by Default

`String.length()` can be modeled as a non-negative integer if the receiver is non-null; yet with a null receiver, it can throw `NullPointerException`. An arbitrary getter call may mutate state, return a different value on each call, or throw an exception. When library source/bytecode is unavailable, the analyzer needs a summary or conservative approximation, and must not assume a call is a side-effect-free mathematical operation merely because its name suggests it.

## 5. Transfer Function for Conditions: `assume#`

A condition does not only create two paths; it also **supplies new information** about variable values on each edge. Analyzers typically use a function:

\[
\operatorname{assume}^{\#}(\sigma^{\#},c,\text{true/false}).
\]

This function **filters** the incoming state to keep values matching condition `c` on the corresponding edge. If no feasible value remains, the result is `⊥`.

Example `x ∈ [-4, 8]` and condition `x > 0`:

```text
             [x > 0?]
              /    \
           true    false
             |        |
     x ∈ [1, 8]   x ∈ [-4, 0]
```

For an `int` variable and constant `k`, simple filters are:

| Condition | True edge (with `x ∈ [l, u]`) | False edge |
|---|---|---|
| `x < k` | `[l, min(u, k-1)]` | `[max(l, k), u]` |
| `x <= k` | `[l, min(u, k)]` | `[max(l, k+1), u]` |
| `x > k` | `[max(l, k+1), u]` | `[l, min(u, k)]` |
| `x >= k` | `[max(l, k), u]` | `[l, min(u, k-1)]` |
| `x == k` | `[k, k]` if `k` is in interval | Interval may stay unchanged if removing an interior point |

Empty intervals become `⊥`; the bound formulas are mathematical, so machine-type boundaries must be checked when implementing (`k ± 1` can exceed `int` limits). For condition `x != k`, a single interval domain **cannot always represent removing one point from the middle of an interval**, e.g., `[0, 10] \ {5}`. Higher precision can use a union-of-intervals domain, value-set domain, or auxiliary disequality constraints.

### 5.1. Keep True and False Edges Separate

```java
static int positivePart(int x) {
    if (x > 0) {
        return x;
    }
    return 0;
}
```

If the input is `x ∈ [-5, 9]`, the `true` edge has `x ∈ [1, 9]` and the `false` edge has `x ∈ [-5, 0]`. The overall method output belongs to `[0, 9]`. Ignoring the condition and passing the original input interval into both branches yields a less precise result, causing false negative-value warnings.

### 5.2. `&&`, `||`, and Evaluation Order

Consider:

```java
static boolean safe(String text) {
    return text != null && text.length() > 3;
}
```

`&&` evaluates its right-hand side **only when** the left-hand side is `true`. A nullness analysis computes:

```text
Before condition: text = MAYBE_NULL

text != null:
  true  -> text = NON_NULL -> evaluate text.length() > 3
  false -> text = NULL     -> result false, length() NOT called
```

Therefore, an NPE warning for `length()` based solely on `text` possibly being null at the **start of the condition** is unfounded: the state to inspect is on the **edge that actually reaches the call**.

For `a || b`, the right-hand side is evaluated only when `a` is false. For instance, `text == null || text.isBlank()` is safe when `text == null` because `isBlank()` runs only on the `text != null` path. Conversely, `text != null || text.isBlank()` can throw an NPE when `text` is null.

Filters on `&&`/`||` must respect **side effects and exceptions** of each operand. One must not evaluate the right-hand side first or assume it always executes. For `&` and `|` on `boolean`, both operands are evaluated when the left-hand side completes normally, so the CFG differs from `&&`/`||`.

### 5.3. Multi-Variable Conditions Can Lose Information in Intervals

```java
if (x < y) {
    // x is definitely less than y on this path.
}
```

When storing only independent `x ∈ [0, 10]`, `y ∈ [0, 10]`, a pure interval domain cannot express the full relation `x < y`. A filtering algorithm may tighten bounds partially, yet much relational information is still lost. Domains like **difference-bound matrices, octagons**, or **polyhedra** can track relationships between variables more accurately, at the cost of resources. **Choosing an abstract domain is a trade-off between cost and proving power.**

## 6. Hand-Tracing Across Assignments, Arithmetic, and Conditions

Look at the following Java method:

```java
static int compute(int input) {
    int value = input + 2;         // A: assignment and addition
    int result;

    if (value > 0) {              // B: two-edge filter
        result = value * 2;       // C: multiplication
    } else {
        result = -value;          // D: negation
    }

    return result;                // J: merge point
}
```

Suppose from an input contract or an earlier check, the analyzer knows `input ∈ [-3, 6]`. This interval is small enough that the arithmetic below **cannot cause `int` overflow**.

```text
                    [input ∈ [-3, 6]]
                            |
                 [value = input + 2]
                            |
                       value ∈ [-1, 8]
                            |
                     [value > 0?]
                        /       \
                      true     false
                       |         |
            value ∈ [1, 8]   value ∈ [-1, 0]
                       |         |
           [result=value*2]   [result=-value]
                       |         |
             result ∈ [2,16]  result ∈ [0,1]
                       \         /
                        [J: join]
                            |
                      result ∈ [0,16]
```

Step by step:

| Step | Abstract transfer | Result |
|---|---|---|
| A | `eval#(input + 2)` | `value ∈ [-1, 8]` |
| B.true | `assume#(value > 0, true)` | `value ∈ [1, 8]` |
| B.false | `assume#(value > 0, false)` | `value ∈ [-1, 0]` |
| C | Interval multiply `[1, 8] × [2, 2]` | `result ∈ [2, 16]` |
| D | Negate interval `[-1, 0]` | `result ∈ [0, 1]` |
| J | `join#([2,16], [0,1])` | `result ∈ [0,16]` |

In the interval domain, `join#` usually uses the **convex hull** (smallest enclosing interval):

\[
[a,b]\sqcup[c,d]=[\min(a,c),\max(b,d)].
\]

In this example, the bound `[0,16]` safely describes the output set (potentially including numbers not actually attained). Without filtering at `value > 0`, the two branches could yield `[-2,16]` and `[-8,1]`, merging into `[-8,16]`. Reasoning without condition semantics prevents the analyzer from **proving the result is always non-negative**, even though the source code guarantees it.

**Key point:** an `if` does not merely select a block. It is an **information transfer function on edges**, giving operations inside each branch more accurate inputs.

## 7. From Individual Statements to the Whole CFG

In a larger method, analysis needs to propagate state across **basic blocks** and merge where multiple paths arrive. With `IN[B]` as the incoming state to block `B`, `OUT[B]` as the outgoing state, and `F#_B` as the composite transfer of statements in the block:

\[
OUT[B]=F_B^{\#}(IN[B]).
\]

At a merge point:

\[
IN[B]=\bigsqcup_{P\in pred(B)}OUT[P].
\]

The symbol `⊔` is **join in the abstract domain**, not necessarily plain set union. For intervals, join is the interval hull; for nullness, join of `NULL` and `NON_NULL` is `MAYBE_NULL`. Conditional edges must apply `assume#` **before** transferring state to the corresponding successor.

### 7.1. Nullness Is Another Example of the Same Principle

We can use a nullness domain consisting of:

```text
                 MAYBE_NULL (⊤)
                  /        \
                NULL      NON_NULL
                  \        /
                    ⊥
```

`NULL` and `NON_NULL` are incomparable in precision, yet both sit below `MAYBE_NULL`. Each statement transforms state:

- `String name = null;` produces `name = NULL`.
- `name = "ready";` transitions to `name = NON_NULL` if assignment completes.
- `name = unknownMethod();` may produce `MAYBE_NULL` if a return contract is missing.
- The true edge of `name != null` narrows to `NON_NULL`; the false edge narrows to `NULL`.
- If two paths carrying `NULL` and `NON_NULL` merge, the result is `MAYBE_NULL`.

Analysis operates on **symbols and memory locations**: parameter `name` and field `this.name` share a spelling yet are not the same variable. Checking the parameter does not guarantee the field is non-null; calling a getter twice also does not automatically guarantee it returns the same object both times.

### 7.2. Source, Bytecode, and IR Representations

| Program level | What do transfer functions observe? | What must be preserved accurately |
|---|---|---|
| **AST + semantic model** | Assignments, operators, operand order, guard syntax, symbols | Declarations, types, implicit effects like unboxing and short-circuiting |
| **JVM bytecode** | `iload`, `istore`, `iadd`, `imul`, `idiv`, `if*`, `invoke*`, `getfield`, `putfield`... | Operand stack, local slots, handlers, and implicit exceptions |
| **CFG/IR/SSA** | Assignments to value versions, calls, branches, `phi`, heap reads/writes | True/false/exception edges, def–use, joins, and interprocedural summaries |

Once the compiler lowers source to bytecode, short-circuit expressions typically appear as **conditional jumps**, no longer as a single instruction named `&&`. Bytecode tools must construct a CFG and apply transfer functions to stack instructions or normalized IR. Both approaches must preserve **evaluation order, types, and exception paths**.

In SSA, a `phi` at a merge point describes a value coming from whichever branch was taken; `phi` **is not a JVM opcode**. If two branches have `result1 ∈ [2,16]` and `result2 ∈ [0,1]`, the transfer function for `result3 = phi(result1, result2)` typically joins the two intervals into `[0,16]`.

## 8. Loops, Fixed Points, and Widening

CFGs with loops contain back edges, so the state at the loop start depends on results of previous iterations. Analyzers typically iterate the equations until they **no longer change** (*fixpoint*).

```java
static int countToLimit(int limit) {
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

If `limit = 100` is known, loop-head states can expand step by step as `[0,0]`, `[0,1]`, `[0,2]`... depending on the algorithm. Analyzing every value sequentially can be costly, especially when bounds are large or unknown. **Widening** (`▽`) accelerates convergence by quickly expanding intervals—for example, from `[0,1]` then `[0,2]` jumping to `[0,+∞]` under a simple widening policy.

Widening speeds things up yet can lose information such as `i <= 100`. A **narrowing** phase, or widening using selected thresholds, can recover part of the precision. Distinguish:

- **Convergence:** the algorithm terminates with a valid solution to the abstract equation system.
- **Precision:** whether that solution is tight enough to prove the desired property.
- **Soundness:** the abstract state still covers every concrete behavior in the analysis model, even when imprecise.

### 8.1. Conditions Can Be Infeasible

If analysis infers `i ∈ [0, 5]` and reaches the true edge of `i > 10`, `assume#` gives `⊥`, so that edge **has no feasible execution state** under current assumptions. Pruning infeasible paths helps reduce false positives. However, an edge must not be deleted just because one **thinks** the condition cannot hold without valid evidence from states/summaries.

## 9. Exceptions, Side Effects, and Heap: Why Simple Transfers Are Not Enough

Example:

```java
static int attempts;

static int parseLength(String raw) {
    attempts++;
    String cleaned = raw.trim();
    return cleaned.length();
}
```

If `raw == null`, `attempts++` already incremented before `raw.trim()` threw `NullPointerException` (assuming no concurrent interference and earlier operations completed). State propagated along the **exception edge** must include the increment to `attempts`, whereas local `cleaned` **has not been assigned** from the failed call. If a compiler/analyzer ignores abnormal paths, resource, nullness, or memory-state reasoning can be wrong.

Cases to watch out for:

1. **Short-circuiting:** `x != null && x.length() > 0` evaluates `length()` only on the `x != null` edge.
2. **Assignment whose RHS throws an exception:** the target variable does not receive a new value when the RHS fails to complete, yet side effects of the RHS prior to throwing can still persist.
3. **Calls without bodies:** missing classpath, method summaries, or framework models force the analyzer to widen states for return values and anything potentially mutated.
4. **Fields and aliasing:** assigning `obj.value = 0` is not equivalent to assigning local `value = 0`; other references may point to the same object.
5. **Concurrency:** fields shared across threads can change after a guard without synchronization; single-threaded reasoning does not automatically prove thread safety.

A tool may choose to **ignore certain effects or exception types** to reduce cost; users must know the model scope before treating warning outputs as definitive proof.

## 10. Connection to Bug Detection, Security, and False Positives

### 10.1. Division-by-Zero Example

```java
static int safeRatio(int total, int count) {
    if (count == 0) {
        return 0;
    }
    return total / count;
}
```

An analyzer that computes `count != 0` at the division after the `return` branch will rule out the division-by-0 bug. If its domain is a **single interval** and the input is `count ∈ [-5,5]`, the condition `count != 0` produces a disjoint set `[-5,-1] ∪ [1,5]` that cannot be represented by a single interval. A lossy filter may retain `[-5,5]` and **still warn about potential division by 0** despite the valid guard: that is a false positive caused by an insufficiently expressive abstract domain, not a bug in Java rules. A union-of-intervals domain or an auxiliary fact `count ≠ 0` can resolve it.

### 10.2. Taint Example and Sanitizer Transfer Functions

```java
static void handle(String untrusted, boolean useFixed) {
    String value = untrusted;

    if (useFixed) {
        value = "fixed";
    }

    sensitiveSink(value);
}
```

`sensitiveSink` is an illustrative API; risk depends on the concrete sink. If `untrusted` is marked `TAINTED`, the assignment transfer on the `useFixed` branch can produce `UNTAINTED`, while the other branch stays `TAINTED`. At join, the result is `MAYBE_TAINTED`, so a may-taint rule can warn that untrusted data has a path to the sink.

To prove data has been cleaned, one must model **the exact sanitizer contract**, including cases where it throws exceptions or cleans only certain data types. Treating every function named `sanitize` as definitely safe is an unwarranted transfer function that can cause security false negatives.

### 10.3. Inspecting a Warning Based on Paths

| Warning | Transfer or assumption to check | Possible cause of false positive |
|---|---|---|
| Possible null dereference | Was `assume#(x != null)` applied to the right edge? | Missed guard or lost variable identity |
| Possible division by zero | Can the domain represent `x != 0`? | Single interval cannot hold a hole at 0 |
| Array index out of bounds | Did `i >= 0 && i < array.length` filter and keep index–length relation? | Non-relational domain loses constraint between `i` and `array.length` |
| Potential taint at sink | Are source, sanitizer, sink, and branch joins modeled accurately? | Missing path info, policy, or library summary |
| Resource may leak | Are open/close functions, exceptions, and ownership modeled? | Unrecognized `try-with-resources` or resource handoff contract |

Practical warning triage workflow:

1. **Locate the warning operation:** which source statement, bytecode, or IR instruction? Which Java types and symbols are involved?
2. **Identify the domain:** does the analyzer track intervals, nullness, signs, constants, taint, or a combination? Can that domain express the crucial constraint?
3. **Trace transfer functions:** which assignments update state, which operations can overflow/throw, which guards filter true/false edges?
4. **Check joins and loops:** was an infeasible branch retained; did widening expand intervals excessively?
5. **Check external contracts:** are classpath, method summaries, nullable annotations, aliasing, exceptions, and IDE/build/CI configurations consistent?
6. **Verify feasibility:** if a real buggy path remains, prioritize fixing; if only an infeasible path due to approximation remains, record evidence to improve rules/configuration or suppress with justification.

**A "may be null" warning does not prove a bug definitely occurs.** On the other hand, having no warnings does not automatically prove code is safe: the analyzer may skip effects, bug categories, or libraries outside its supported scope.

## 11. Practice Checking Analyzer Reasoning

You can use three small code snippets to cross-check Java tools in your IDE and during build/CI runs. Not every tool supports every problem; check each rule's explanation.

**Scenario A — Guard makes null error impossible on the read branch:**

```java
static int length(String s) {
    if (s == null) return 0;
    return s.length();
}
```

**Scenario B — Range needs to exclude 0 yet is hard to represent with a single interval:**

```java
static int divide(int n, int d) {
    if (d == 0) return 0;
    return n / d;
}
```

**Scenario C — Integer can overflow:**

```java
static int next(int n) {
    return n + 1;
}
// With n = Integer.MAX_VALUE, result is Integer.MIN_VALUE.
```

When comparing results, note the rule ID, JDK version, dependencies/classpath, whether source or bytecode was scanned, analyzer version, and severity config. A rule may not analyze intervals or overflow even though these snippets still illustrate Java semantics. What matters is understanding **the evidence the transfer function actually provides**, rather than merely comparing warning counts.

## 12. Self-Check Exercises

### Exercise 1 — Assignment and Addition

Given `x ∈ [3, 8]`, `y ∈ [-1, 2]`, execute `z = x + y; x = 0;` sequentially. Compute the intervals of `z` and `x` after both assignments, assuming no overflow. Why does the second assignment not change `z`?

### Exercise 2 — Filtering by Condition

Given `n ∈ [-6, 9]` at `if (n >= 4)`. Compute the state of `n` on the true and false edges. If the true branch returns `n - 4`, what interval does the result lie in?

### Exercise 3 — Joining Across Two Branches

Given:

```java
static int classify(int v) {
    int r;
    if (v < 0) {
        r = 1;
    } else {
        r = 10;
    }
    return r;
}
```

At `return`, what interval does a **single-interval domain** compute for `r`? Why can that interval contain values the program never returns?

### Exercise 4 — Inability to Express `!=`

If `d ∈ [-2, 2]`, why can `if (d != 0) return 12 / d;` cause an analyzer using only intervals to still warn about division by 0, even though `return` runs only when `d != 0`?

### Exercise 5 — Exceptions and Side Effects

Consider:

```java
static int counter;

static int compute(int denominator) {
    counter++;
    return 10 / denominator;
}
```

If `denominator == 0`, what state is carried along the exception edge? Can `counter++` be treated as not having happened?

### Suggested Answers

- **Exercise 1:** `z ∈ [2, 10]`; after `x = 0`, `x ∈ [0, 0]`. `z` is a local that received the earlier addition result and is not dynamically linked to `x`.
- **Exercise 2:** true: `n ∈ [4, 9]`; false: `n ∈ [-6, 3]`; the result `n - 4` on the true branch lies in `[0, 5]`.
- **Exercise 3:** `r ∈ [1, 10]`. The interval domain includes 2, 3, ..., 9, even though the program only returns 1 or 10; a value-set domain `{1, 10}` can be more precise.
- **Exercise 4:** `d != 0` yields `{-2,-1,1,2}`; a single interval enclosing this set is still `[-2,2]`, containing 0. A stronger domain or an auxiliary fact `d ≠ 0` is needed.
- **Exercise 5:** `counter` already incremented before division threw `ArithmeticException`; the exception edge must carry the post-increment state. An exception does not automatically roll back side effects that already occurred.

**Remember:** abstract transfer functions answer **"after this operation, which states can still occur?"**. Assignments update storage locations, arithmetic produces approximate values matching Java types, and conditions narrow state sets on each edge. When propagating transfer functions through a CFG, `join` merges paths while loops require computing fixed points. Understanding these steps precisely is foundational for evaluating Java static analysis warning quality, especially for nullness, arithmetic, taint, and false positives.
