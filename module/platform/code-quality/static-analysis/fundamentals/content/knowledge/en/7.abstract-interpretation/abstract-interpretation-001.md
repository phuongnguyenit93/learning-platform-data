# Why Program Concrete State Sets Must Be Approximated

## Learning Objectives

Static analysis tries to answer questions such as "is there any execution path that divides by 0?", "can this object be `null` here?", or "can data from a request reach an SQL execution point?" **without running every input and every path**. The core difficulty is that a program's state set is usually too large to enumerate or traverse exactly. **Abstract interpretation** provides a way to represent those state sets with more compact information, sufficient to reason about certain important properties.

After this lesson, you will be able to:

- Describe a **concrete state** and understand why a program's reachable state set quickly becomes enormous.
- Distinguish **concrete semantics** from **abstract state**, and explain approximation and the relationship between them.
- Use the **interval domain** to track integer variables across assignments and `if` branches.
- Understand **over-approximation**, **soundness**, **join**, **transfer function**, and the need to find a **fixed point** in loops.
- Explain why conservative analysis can produce *false positives* and why "no warnings" is only meaningful within the tool's model and assumptions.
- Relate these concepts to `null` checks, untrusted data, and reading Java warnings in IDEs, builds, and CI.

This topic belongs to the **Abstract Interpretation** chapter of the Java source code and bytecode static analysis module. All models below are presented with explicit assumptions; accuracy regarding Java arithmetic semantics, exceptions, and libraries is essential when applying them to real tools.

## 1. What Is a Concrete State?

A **concrete state** records the information needed to determine a program execution step at a point in time. For a Java method, a state may include:

- **Execution location**: the instruction or position in the control-flow graph (CFG) about to execute.
- **Local variables and parameters**: actual values of `int`, `boolean`, object references, etc.
- **Heap**: existing objects, arrays, fields, and reference links.
- **Call context and exceptions**: call stack, values on the operand stack when analyzing bytecode, and exception state if any.
- **Environment/concurrency state**: resources, external interaction information, and other threads if the model needs to consider them.

For simplicity, consider a program without a heap and suppose we are right before a division:

```java
static int quotient(int numerator, int denominator) {
    return numerator / denominator;
}
```

Two different concrete states could be:

```text
s1 = (pc = before division, numerator = 12, denominator = 3)
s2 = (pc = before division, numerator = 12, denominator = 0)
```

In `s1`, the division is valid and returns 4; in `s2`, integer division throws `ArithmeticException`. **Knowing only that "denominator has type int" is not enough to conclude whether the division is safe.**

The set of *reachable concrete states* is the set of states that can arise from valid inputs and modeled execution steps. To detect division-by-zero bugs, ideally we want to know precisely whether any state in this set reaches the division with `denominator == 0`.

### 1.1. States and Paths Are Two Different Things

A **state** is a snapshot at a point in time; an **execution path** is a sequence of states connected by valid transition steps. Two different paths can converge to the same state, or reach the same code location carrying different variable values.

```mermaid
flowchart TD
    A["Entry: denominator can be any int"] --> B{"denominator == 0?"}
    B -->|"True"| C["State: denominator = 0"]
    B -->|"False"| D["State: denominator != 0"]
    C --> E["Risk of ArithmeticException if division executes"]
    D --> F["Integer division valid with respect to denominator"]
```

The CFG describes **the structure of possible control transfers**; the state set supplements **data values at each point**. Static analysis needs to combine both to understand whether an edge is feasible and whether the next operation is safe.

## 2. Why Is Enumerating Every State Impractical?

### 2.1. Explosion by Number of Variables

If there are `n` independent `boolean` variables, their value combinations alone are `2^n`. With 30 boolean variables, there are over **one billion** combinations. Real programs also have integers, strings, arrays, objects, and library state.

| Data in a simple model | Possible configurations |
| --- | --- |
| 10 boolean variables | 1,024 |
| 20 boolean variables | 1,048,576 |
| 30 boolean variables | 1,073,741,824 |
| One Java `int` variable | 2³² values |
| Two independent `int` variables | 2⁶⁴ value pairs |

This count **does not assert that every configuration is reachable**; it shows the space an exact analysis might have to distinguish in the worst case. Knowing exactly which configurations are actually reachable is itself a hard problem.

### 2.2. Branches, Loops, and Heap Make the Problem Larger

A method with many conditions can create a huge number of path combinations. Loops return to the same program point with different values; dynamically allocated data structures create additional objects and reference relationships.

```java
static int accumulate(int[] values) {
    int sum = 0;
    for (int value : values) {
        if (value > 0) {
            sum += value;
        }
    }
    return sum;
}
```

To predict `sum` exactly, we would have to know the array length, every element, branch conditions, iteration count, and `int` overflow rules. A few test runs may produce correct results for selected arrays but do not represent all arrays that could be passed in.

Programs with dynamic allocation and unbounded inputs can also be modeled with an unbounded state space. For general programs in a sufficiently expressive computation model, no algorithm exists that decides every behavioral property exactly; for example, the general halting problem is undecidable. In practice, even when resource limits make the state space finite, exhaustive traversal is still usually infeasible.

### 2.3. Testing Samples; Static Analysis Needs to Describe Sets

Testing executes the program with specific cases. Static analysis aims to draw conclusions about **many inputs or many paths at once**. It must choose a representation that is:

1. **Compact** enough to compute within acceptable time and memory.
2. Able to retain the information needed for the **property being checked**.
3. Equipped with a way to propagate information across statements, branches, and loops.
4. Able to justify the reliability of its conclusions based on stated assumptions.

That is the motivation for **approximating concrete state sets**.

## 3. From Concrete Sets to Abstract States

Suppose at a program point, the actually possible values of variable `count` belong to the set:

```text
S = {1, 4, 7}
```

We could store all three elements exactly. But for sets with millions of values, storing elements individually is inefficient. The **interval domain** replaces the whole set with an interval:

```text
alpha(S) = [1, 7]
```

The interval `[1, 7]` also describes the values 2, 3, 5, and 6 even though they **do not belong to S**. This is the cost of compressing information: we retain the minimum/maximum bounds but lose the detail "only 1, 4, 7".

### 3.1. Concrete Domain and Abstract Domain

- **Concrete domain**: represents the actual state sets of interest, usually modeled as sets of states, denoted `P(States)`.
- **Abstract domain**: represents state sets using compact elements: integer intervals, `NULL/NON_NULL/MAYBE_NULL` states, sets of numeric signs, untrusted data sources, etc.
- **Abstraction `α`**: maps a concrete set to an abstract description.
- **Concretization `γ`**: interprets an abstract element as the **set of states it represents**.

For the integer interval domain:

```text
alpha({1, 4, 7}) = [1, 7]
gamma([1, 7])   = {1, 2, 3, 4, 5, 6, 7}
```

We have:

```text
S ⊆ gamma(alpha(S))
```

That is, **every real value is preserved in the abstract description**, though extra spurious values may appear. This is the intuition behind **over-approximation**.

### 3.2. One Abstract State Can Describe Many Concrete States

| Abstract domain | Abstract element | Real values represented | Lost information |
| --- | --- | --- | --- |
| **Interval** | `[2, 8]` | All integers from 2 to 8 | Unknown which specific values are actually reachable |
| **Sign** | `POSITIVE` | Positive values | Exact value and upper bound unknown |
| **Nullness** | `MAYBE_NULL` | `null` or a non-`null` reference | Unknown which branch or which object |
| **Constant** | `CONST(5)` | Exactly the value 5 | No information lost about that value |
| **Taint** | `MAY_BE_TAINTED` | Value may originate from an untrusted source | Source, path, or exact sanitization may not be known |

No single domain is best for every problem. To check **division by 0**, an interval or sign domain may suffice. To check **array bounds**, we need to track bounds and their relationship with array length. To find **SQL injection**, we need to model data sources, propagation, sanitizers, and query execution sinks rather than just integer intervals.

### 3.3. Top, Bottom, and Precision Levels

In an abstract domain, there are usually special elements:

- **`⊤` (*top*)**: describes all possible values/states in the universe under consideration; meaning **virtually nothing useful is known**.
- **`⊥` (*bottom*)**: describes the empty set; meaning **no feasible state** according to the model.
- **Precision order**: description A is more precise than B if `γ(A) ⊆ γ(B)`.

In the `int` interval domain, `[3, 3]` is more precise than `[1, 7]`. A model of `int` may set `⊤ = [Integer.MIN_VALUE, Integer.MAX_VALUE]`; a mathematical integer model may use `[-∞, +∞]`. **Do not use mathematical integer operations to make claims about Java `int` if overflow rules are ignored.**

### 3.4. Abstracting Entire Multi-Variable States

A state with two variables can be approximated by two separate intervals:

```text
Concrete states: {(x=1, y=2), (x=2, y=4)}
Per-variable approximation: x ∈ [1, 2], y ∈ [2, 4]
```

This approximation also includes `(x=1, y=4)`, which did not appear in the original set. The relationship `y = 2*x` has been lost. This is a limitation of **non-relational domains** such as independent intervals per variable.

A **relational domain** can store constraints like `y = 2*x` or `x < y`, but is usually more computationally expensive. The question to ask is: "Does the property being checked require preserving relationships between variables?".

## 4. Soundness: Over-Approximating So No State Is Missed

An analysis is called **sound with respect to a specified semantics and property** if the abstract description does not omit concrete behaviors it claims to cover.

Intuition:

```text
Actual reachable state set  ⊆  Set described by the abstract element
             S              ⊆               gamma(A)
```

If `γ(A)` **contains no** bad state, then `S` cannot contain any bad state either. Conversely, if `γ(A)` **does contain** a bad state, we **cannot yet be sure** that bad state is actually reachable: it may be an artifact of approximation.

For example, if the interval of the denominator at a division is `[1, 100]`, we can rule out division by 0 under the computed interval model. If the interval is `[-1, 1]`, 0 lies inside it so further inspection is needed; we cannot conclude a bug definitely occurs.

### 4.1. Transfer Functions Must Cover Actual Results

Each statement has a way of transforming state. Notation:

- `F`: concrete transfer, applying the statement to a concrete state set.
- `F#`: abstract transfer, applying the statement to an element of the abstract domain.

The soundness condition is commonly written as:

```text
F(gamma(A)) ⊆ gamma(F#(A))
```

This means every concrete result that can arise from states represented by `A` must be covered by `F#(A)`. An abstract transfer is allowed to be **broader**, but must not **drop** real results it is supposed to preserve.

Example with **non-overflowing** arithmetic addition:

```text
x ∈ [2, 4]
y ∈ [10, 12]
z = x + y
=> z ∈ [12, 16]
```

The interval `[12, 16]` includes all possible sums. However, if this is Java `int` addition and the two operands can overflow, we cannot simply take the mathematical bounds and treat them as a sound approximation. The tool must model modulo 2³² arithmetic, split cases, or use a sufficiently wide over-approximated result.

### 4.2. Under-Approximation Serves a Different Purpose

**Under-approximation** tries to keep **only states known to be feasible**; it may omit other states. This approach is useful when trying to find **a reproducible bug**, for example symbolic execution finding a concrete path and inputs satisfying the conditions.

| Approach | Relation to real state set | Conclusions that can be drawn |
| --- | --- | --- |
| **Sound over-approximation** | Analyzed set **encloses all** real states within the model | If no bad state is in the over-approximated set, absence of that bug class can be concluded **under assumptions** |
| **Under-approximation** | Analyzed set is only **a subset** of real states | If a confirmed-feasible bad state exists, **existence** of a bug can be proven; finding none does not prove safety |
| **Heuristic without soundness guarantee** | No guaranteed inclusion | May report useful bugs but may also miss them; check tool documentation and configuration |

The two directions serve different questions. This lesson focuses on **over-approximation** because it is the basis of conservative data-flow analyses such as interval and nullness.

## 5. Hand-Tracing the Interval Domain Through a Java Method

Consider a simple requirement: the denominator must be positive, and invalid values return 0 instead of performing division.

```java
static int safeDivide(int numerator, int denominator) {
    if (denominator <= 0) {
        return 0;
    }
    return numerator / denominator;
}
```

Suppose we perform **intraprocedural** analysis and want to prove the property:

> On every normal execution path reaching `numerator / denominator`, `denominator != 0`.

### 5.1. State at Points in the CFG

```mermaid
flowchart TD
    A["Entry: denominator ∈ [MIN_INT, MAX_INT]"] --> B{"denominator <= 0?"}
    B -->|"True"| C["Branch 1: denominator ∈ [MIN_INT, 0]"]
    C --> D["return 0"]
    B -->|"False"| E["Branch 2: denominator ∈ [1, MAX_INT]"]
    E --> F["numerator / denominator"]
    F --> G["return result"]
```

At entry, any `int` can be passed as the parameter. When taking the **false** edge of `denominator <= 0`, the tool refines the interval to `[1, Integer.MAX_VALUE]`. This is **path refinement**: using condition information to eliminate states that cannot follow that edge.

| Program point | Interval of `denominator` | Can it be 0? |
| --- | --- | --- |
| Method entry | `[Integer.MIN_VALUE, Integer.MAX_VALUE]` | Yes |
| Inside branch `denominator <= 0` | `[Integer.MIN_VALUE, 0]` | Yes, but the branch returns 0 |
| On the false edge of the condition | `[1, Integer.MAX_VALUE]` | No |
| Immediately before division | `[1, Integer.MAX_VALUE]` | **No** |

Therefore, with an accurate model of the CFG and condition, the analyzer can **prove no division by 0 at this division**, even though the initial input is completely unconstrained.

### 5.2. Proving One Property Does Not Prove Everything

The conclusion above concerns only **the denominator being nonzero**. It does not prove the division meets all business requirements, nor does it evaluate rounding, fairness of the division, or access conditions.

In Java, `int` division has a special case `Integer.MIN_VALUE / -1`, which produces `Integer.MIN_VALUE` according to Java integer rules and does not throw `ArithmeticException` on overflow. The method in the example never reaches the division with a negative denominator, so that case does not occur here. This illustrates why mathematical models and machine semantics must be distinguished.

### 5.3. What If the Condition Is Slightly Wrong?

```java
static int maybeUnsafeDivide(int numerator, int denominator) {
    if (denominator < 0) {
        return 0;
    }
    return numerator / denominator;
}
```

After the false edge of `denominator < 0`, the interval is `[0, Integer.MAX_VALUE]`. The value 0 is not excluded, so the analyzer has a reason to warn.

This warning is a **reproducible bug**: `maybeUnsafeDivide(10, 0)` reaches the division with denominator 0. Adding a unit test for this input helps confirm the behavior and then fix the condition to `<= 0` if that matches the contract.

## 6. Why Does Approximation Sometimes Warn Falsely?

Suppose a method ensures the denominator only takes **-1 or 1**:

```java
static int reciprocalSign(boolean negative) {
    int divisor;
    if (negative) {
        divisor = -1;
    } else {
        divisor = 1;
    }
    return 100 / divisor;
}
```

At `return`, the **concrete** value set of `divisor` is:

```text
S = {-1, 1}
```

If an analyzer stores only the minimum and maximum bounds, after merging the two branches it obtains:

```text
alpha({-1, 1}) = [-1, 1]
```

This interval **contains 0**, even though neither branch assigns 0 to `divisor`. If the tool only sees `[-1, 1]` at the division, it cannot prove the denominator is nonzero and may emit a division-by-0 warning. This is a **false positive caused by precision loss at a merge point**.

### 6.1. Join at Merge Points

The **join** operation (denoted `⊔`) combines information from paths. In the interval domain, join is usually the **interval hull**:

```text
[-1, -1] ⊔ [1, 1] = [-1, 1]
```

| Path | Concrete state | Abstract state |
| --- | --- | --- |
| `negative == true` | `divisor = -1` | `[-1, -1]` |
| `negative == false` | `divisor = 1` | `[1, 1]` |
| After the two branches meet | `divisor ∈ {-1, 1}` | `[-1, 1]` |

Join must be wide enough to retain every value reachable from both branches. In the interval domain, introducing 0 is a valid consequence of **compressing a discrete set into a single contiguous interval**.

### 6.2. Ways to Be More Precise

Precision can be improved with the following options:

- **Finite set domain**: keep `{-1, 1}` instead of `[-1, 1]`.
- **Suitably designed sign domain**: distinguish negative, positive, and 0, or represent the union of negative and positive cases.
- **Path-sensitive analysis**: keep the states of the two branches separate up to the use site that needs checking.
- **Relational domain**: store relationships between variables and branch conditions when required by the property.

However, higher precision usually costs more memory, time, and complexity. Practical tools must therefore choose a balance suited to the bug classes they aim to detect.

### 6.3. False Positives Do Not Mean Every Warning Is Wrong

For `reciprocalSign`, we have a clear argument that 0 cannot occur; that is the basis for triaging the warning. But for `maybeUnsafeDivide` earlier, 0 **is actually feasible**. Never suppress a warning just because "the tool uses approximation" or because normal tests are green.

Good practice is to find the **path, conditions, and value set at the use site**, then check them against Java semantics and the method's contract.

## 7. Loops: Why Must We Find a Fixed Point?

An `if` branch creates only a finite number of paths in simple examples. A loop can execute many times, so the state at the **loop header** depends on the state after **previous iterations**.

```java
static long countUp(int limit) {
    if (limit < 0) {
        throw new IllegalArgumentException("limit must be non-negative");
    }

    long i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

We use `long` for `i`; since `limit` is a non-negative `int`, `i` does not exceed `Integer.MAX_VALUE` on valid execution paths of this method, so the increment does not overflow `long`.

### 7.1. State Set at the Loop Header

If `limit = 3`, the concrete values of `i` when checking the condition are:

```text
{0, 1, 2, 3}
```

An interval analysis starts from `[0, 0]`. After propagating through the loop edge and joining with the initial state, the set can grow:

| Analyzer iteration step | Interval of `i` at loop header |
| --- | --- |
| Initialization | `[0, 0]` |
| Update 1 | `[0, 1]` |
| Update 2 | `[0, 2]` |
| Update 3 | `[0, 3]` |
| When no further expansion occurs | `[0, 3]` |

This describes the **loop of the analysis algorithm**, not merely the iteration count of the running application. The analyzer propagates information through the CFG for multiple passes until the state stabilizes.

### 7.2. Fixed Point

If `F#` describes the effect of transferring and merging state around the loop, we seek an element `A` such that:

```text
F#(A) = A
```

A **fixed point** indicates that propagating information one more pass does not change the abstract description. In conservative analysis, the result must cover every reachable state under the model; algorithms typically seek a safe solution or a *post-fixpoint* satisfying the required inclusion relation.

With `limit = 3`, a simple process terminates quickly. But if `limit` can be as large as `Integer.MAX_VALUE`, expanding the interval by 1 each pass is far too expensive. In domains with infinite ascending chains, incremental iteration is not even guaranteed to converge in finitely many steps without additional mechanisms.

### 7.3. Widening and Narrowing

**Widening** allows jumping from a growing approximation to a broader one to speed up or guarantee convergence.

Conceptual example:

```text
[0, 0]  ->  [0, 1]  ->  [0, 2]  -> ...
After widening this may become [0, +∞] in the mathematical integer domain
```

This **preserves safety in the over-approximating direction** but can lose useful upper bounds. To recover part of the precision, an analyzer can apply **narrowing**, reusing branch conditions or program constraints after convergence.

Note that `+∞` in the example is notation for an **abstract mathematical integer domain**. A Java analyzer must respect bit widths and overflow rules of `int`/`long`. Do not infer directly that all Java operations behave over unbounded integers.

## 8. Other Abstract Domains Solve the Same Kind of Problem

Integer intervals are an easy example to compute by hand. In real Java analysis tools, we encounter several other kinds of abstract states:

### 8.1. Nullness

```java
static int lengthOrZero(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

At entry, `text` may carry state `MAYBE_NULL`. The `text == null` branch returns early; on the continuing branch, the state is refined to `NON_NULL`. The tool can rule out an NPE at `text.length()` under the usual assumptions of this snippet.

| Point | Abstract nullness of `text` |
| --- | --- |
| Before `if` | `MAYBE_NULL` |
| Condition true branch | `NULL` |
| Condition false branch | `NON_NULL` |
| At `text.length()` | `NON_NULL` |

There is no need to enumerate every `String` object that might be passed in: for the property **NPE due to reference `text`**, knowing null vs. non-null suffices.

### 8.2. Taint Analysis

```java
String email = request.getParameter("email");
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
```

To check for SQL injection, the tool does not need to know **every concrete email string**; it can mark `email` as `UNTRUSTED`, propagate that state through string concatenation, and check whether the value reaching `executeQuery` can alter the query structure.

A typical fix:

```java
String sql = "SELECT id FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    try (ResultSet rows = statement.executeQuery()) {
        // Process data...
    }
}
```

This illustrates **abstraction tailored to the property of interest**: when reasoning about trust boundaries, tracking sources and sinks matters more than integer intervals. However, the analyzer must accurately model sources, sinks, library APIs, and parameterization; a configuration missing models can miss data paths.

### 8.3. Combining Multiple Domains

An analyzer may need to track **nullness**, **value intervals**, and **taint** simultaneously. For example, in a Java controller:

- Is `request` non-`null`?
- Is `quantity` within a valid range?
- Is `userInput` passed separately as an SQL parameter value?

Combining domains increases expressiveness, but also increases cost and requires accurate modeling of interactions between them. Different tools choose different rule sets, analysis depths, and approximation strategies.

## 9. Reading Warnings Through the Lens of Approximation

Abstract analysis helps explain why a warning says **"possibly"** or **"may"** instead of confirming a certain bug:

| Hypothetical warning | Abstract state that could trigger it | Question to check |
| --- | --- | --- |
| `Possible division by zero` | Denominator interval contains 0 | Can 0 actually lie on a feasible path to the division? |
| `Possible null dereference` | Reference is marked `MAYBE_NULL` | Is there a guard or non-null contract on **every path** to the use site? |
| `Potential SQL injection` | `UNTRUSTED` value may reach an SQL sink | Are source, propagation path, parameterization, and library models accurate? |
| `Array index may be out of bounds` | Index interval may exceed array bounds | Does the tool know the relationship between `index` and `array.length`? |
| `Dead code / unreachable branch` | Model has no states left at branch (`⊥`) | Do the reasoning assumptions match the current runtime and configuration? |

### 9.1. How to Confirm a Warning

1. **Identify the property being checked.** For example, "denominator is nonzero" is different from "division result is business-valid".
2. **Locate the warning site and paths.** Inspect which guards, assignments, calls, and branches deliver data there.
3. **See what the tool knew.** Does the rule track data flow? Is it interprocedural? Does it handle reflection, exceptions, or aliasing?
4. **Check the abstract domain against concrete cases.** If the interval contains 0, try constructing a real input bringing 0 to the division; if none can be constructed, identify the invariant excluding it.
5. **Fix the root cause if it is a real bug.** When appropriate, add regression tests and rerun the analyzer.
6. **If it is a false positive, record evidence.** Suppress only narrowly with justification; do not disable an entire rule category just to make CI green.

### 9.2. Why Do False Positives and False Negatives Occur?

**False positives** can occur when over-approximation introduces spurious states: such as interval `[-1, 1]` containing 0 even though the real set is only `{-1, 1}`. This is an acceptable consequence of an analysis that is sound yet insufficiently precise.

**False negatives** occur when a real bug exists that the tool fails to detect. This may happen because rules do not cover that bug pattern, analysis paths are truncated, library models are missing, or due to reflection, native code, concurrency, or an invalid assumption. One cannot infer from "uses abstract interpretation" that **every practical analyzer** is sound for every bug class under all circumstances.

Results must be interpreted within their specific scope: a tool may be sound for one group of statements/properties while having no equivalent guarantee for other features.

## 10. How Approximation Affects Performance and Precision

| Design choice | What benefit increases? | What is the trade-off? |
| --- | --- | --- |
| Independent intervals per variable | Compact memory, fast propagation | Loses relational information and discrete value sets |
| Keeping branches separate (*path-sensitive*) | Fewer erroneous merges, reduces some false positives | More states/paths to store, prone to branch explosion |
| Interprocedural analysis | Tracks data across calls, improves cross-method bug finding | Time-consuming; requires function summaries and library models |
| Relational domain | Proves constraints between variables | More complex abstract operations |
| Early widening | Faster convergence on loops | May lose useful bounds, causing extra warnings |
| Narrowing/refinement via guards | Can recover some precision | Extra computation passes, does not always recover enough info |
| Bounded heuristic analysis | Fast feedback on large codebases | May miss bugs or lack soundness guarantees |

**There is no optimal configuration for every situation.** For example, style checks in an IDE should respond very quickly; interprocedural security checks in CI can accept higher cost; proving critical safety properties may require precise models and strict control of assumptions.

## 11. Application in Java IDEs, Builds, and CI

From a tool user's perspective, abstraction happens **inside** the analyzer; developers need to understand it to read results:

- **IDE:** prioritize warnings with clear paths; verify whether guards truly exclude dangerous values before calling APIs.
- **Build:** the compiler performs some static checks per Java rules; source/bytecode analysis plugins may use different data domains. Bytecode analysis tools must run after `.class` files exist.
- **CI:** configure appropriate rules, priority levels, and blocking conditions; when new warnings appear, provide rule ID, location, data source, and assumptions if the tool supports them.
- **Code review:** verify business intent, analyze false positives along real paths, and ensure fixes not only silence warnings but preserve correct behavior.

Example in a Maven project:

```bash
mvn -B clean verify
```

This command **does not automatically enable every analyzer**: plugins and goals must be configured in the appropriate build lifecycle phases. Tools such as SpotBugs, PMD, or SonarJava have rules and precision depending on version, plugins, configuration, and analysis capabilities; do not assume every tool shares the same abstract domain or soundness guarantees.

Combining **static analysis + testing + code review** usually provides stronger evidence than relying on a single source alone. Static analysis explores many possibilities under its model; testing confirms behavior on real runs; reviewers check against contracts and business risks.

## 12. Self-Check Exercises

### Exercise 1 — Constructing an Approximating Interval

At a code point, variable `attempts` can take concrete values `{0, 2, 4, 9}`.

**Question:** What is the smallest interval enclosing this entire set? Which extra values does it contain?

**Suggested answer:** `[0, 9]`; it additionally contains `1, 3, 5, 6, 7, 8`. These are spurious states introduced by approximating with a single contiguous interval.

### Exercise 2 — Proving No Division by Zero

```java
static int divide(int total, int count) {
    if (count == 0) {
        throw new IllegalArgumentException();
    }
    return total / count;
}
```

**Question:** If the guard is analyzed accurately, does `count`'s domain at the division contain 0? If a single interval is used, how might precision be lost?

**Suggested answer:** On normal paths reaching the division, `count != 0`, so 0 is infeasible. However, an interval domain **cannot represent exactly** the set `[MIN_INT, -1] ∪ [1, MAX_INT]` with a single interval; when merged into `[MIN_INT, MAX_INT]`, it contains 0 again, leading to a false warning if the tool does not retain guard/path information. A disjoint-interval set domain or path-sensitive analysis can address this.

### Exercise 3 — Distinguishing Soundness and Precision

An analyzer determines the denominator at a division belongs to `[-1, 1]`. In reality, the denominator can only be `-1` or `1`.

**Question:** Can the analyzer's result be sound? Why might it still produce a false positive?

**Suggested answer:** It can be sound because the real set `{-1, 1}` lies entirely within `[-1, 1]`. A warning appears because the approximation additionally contains 0, even though 0 is unreachable.

### Exercise 4 — Widening on Loops

An interval analysis expands `i` as `[0,0]`, `[0,1]`, `[0,2]`, ... across updates, while the termination bound may be very large.

**Question:** What does widening help with, and what is the trade-off?

**Suggested answer:** Widening accelerates/guarantees convergence by jumping to a wider interval, but it can lose upper bounds, leading to less precise reasoning. Narrowing or guard-based refinement can recover part of the information.

### Exercise 5 — Choosing a Domain for a Property

A development team needs to check three risks: (a) division by 0, (b) `null` dereference, (c) HTTP data concatenated directly into SQL.

**Question:** Which abstract domain is most suitable to start with for each risk?

**Suggested answer:** (a) interval/sign to see whether 0 can occur; (b) nullness to know `NULL/NON_NULL/MAYBE_NULL`; (c) taint tracking sources, propagation, and sinks. Each domain serves its own property; complex cases may require combining multiple domains and interprocedural analysis.

### Exercise 6 — What Does "No Warnings" Mean?

A tool reports no SQL injection, yet the project uses reflection to invoke a library constructing SQL queries that the analyzer does not model.

**Question:** Can we conclude the application has no SQL injection?

**Suggested answer:** No. Validity of the conclusion depends on analysis scope and API models. You must inspect the library, ensure query parameterization, and add appropriate tests. "Found no dangerous path" is different from "proved no dangerous path exists".

## 13. Key Takeaways

1. **Concrete state sets** contain the values and paths a program can actually reach; their size is usually too large to store and traverse directly.
2. **Abstract states** compress many concrete states into compact descriptions such as intervals, signs, nullness, or taint; they retain information useful for a chosen property.
3. **Over-approximation** encloses all real states within the model's scope. If the over-approximated set contains no error state, absence of that error class can be proven under assumptions; if it contains an error state, feasibility must be checked.
4. **Join** merges information at convergence points; **transfer functions** propagate states across instructions; **fixed points** solve loops; **widening** speeds convergence at the potential cost of precision.
5. **False positives** can arise from spurious states introduced by approximation. **False negatives** can arise from uncovered rules, implementation limits, or unmodeled behavior; soundness is not a default label for every tool.
6. **Actual Java semantics** (`int` overflow, exceptions, heap, callbacks, concurrency, etc.) must be respected when drawing conclusions; do not use a proof over mathematical integers to automatically guarantee machine program behavior.
7. When reading a warning, ask: **Which abstract domain is being used? Is the dangerous value actually reachable? What assumptions does the conclusion rely on?**

What makes abstract interpretation useful is not the ability to replay every execution, but the ability to **group vast numbers of executions into a computable description that is meaningful for the property under inspection**. Understanding the trade-off between **coverage** and **precision** is foundational for designing, using, and evaluating Java static analysis tools rigorously.
