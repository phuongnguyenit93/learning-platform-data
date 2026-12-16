# Conservative Approximation and Its Relationship to Possible Behaviors

> **Context:** This lesson belongs to the **Abstract Interpretation** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explores principles of static analysis for Java source code and bytecode: control-flow graphs, data flow, abstract interpretation, bug-detection rules, and security risks—while learning how to read warnings, identify false positives, and integrate tools into IDEs, builds, and CI. This lesson focuses on the foundational question: **If a tool does not execute a program on every input, why can it still draw conservative conclusions about behaviors that may occur?**

## Learning Objectives

After this lesson, you will be able to:

1. Explain **concrete semantics**, possible state/path sets, and why all states of a general program cannot be enumerated.
2. Distinguish **over-approximation** (enclosing more broadly) from **under-approximation** (retaining only a subset) of real behaviors.
3. Write and interpret the inclusion relation between the concrete state set and the state set represented by abstract analysis.
4. Work through a simple example with the **interval domain**, **join**, and division-by-0 checking in Java.
5. Explain **soundness**, *false positives*, *false negatives*, and the assumptions that bound a theoretical guarantee.
6. Identify the roles of **transfer functions**, **fixpoints**, **widening**, and path sensitivity when building data-flow analyses.
7. Evaluate a warning in IDEs/builds/CI by asking: "Which real path leads to the bug, and what did the tool approximate?"

## 1. What Is the Set of Possible Behaviors?

A Java program transforms **state** during execution. At a code location, a state may contain:

- The current instruction position and call stack;
- Values of local variables, parameters, and fields;
- Objects and reference links on the heap;
- Resource states (open/closed) and propagating exceptions;
- Data and events from the environment, if modeled.

A **concrete state** is a complete state at the semantic level used to describe program behavior. Running once with a concrete input generates a sequence of concrete states, or a **trace**.

Example:

```java
static int priceWithFee(boolean premium) {
    int base = premium ? 120 : 100;
    return base + 10;
}
```

Considering only the value of `base` right before `return`, the set of possible values is:

```text
ConcreteValues(base) = {100, 120}
```

Key point: this set speaks about **all inputs consistent with the assumption** that `premium` is a boolean value, not merely a single run with `premium=true`.

For general programs, we usually cannot write down the entire state set exactly: large input spaces, linked objects, branches, loops, recursion, unbounded runtimes, or interactive environments make the state count enormous. Some behavioral questions cannot even be decided completely by a terminating algorithm for arbitrary programs.

Therefore, static analysis typically seeks a **simpler representation that still carries the needed information**.

### 1.1. Distinguishing "Possible States" from "Observed States"

| Concept | Meaning |
| --- | --- |
| **State observed in a test** | Occurred in one or a few runs with selected data |
| **Reachable concrete state** | Has a valid execution path from an initial state reaching it |
| **Abstract state** | A description representing many concrete states |
| **State considered possible by the tool** | May include real states *and* extra states from approximation |

An analysis tool does not need to call `priceWithFee(true)` and `priceWithFee(false)` to describe the result set. It can track relationships across branches in code.

## 2. Why Is Conservative Approximation Needed?

Suppose a system warns about division by 0 at a Java line. To **avoid missing** an input that actually triggers the bug under the chosen model, the tool must cover all real values the denominator can take at that line.

It may maintain a value set **larger than the real set**, as long as every real value remains represented. This is **over-approximation**:

```text
Real behavior set   ⊆   Behavior set permitted by the abstract model
```

Notation at a program location `p`:

- `Reach(p)`: the set of states **actually reachable** at `p`.
- `A(p)`: the abstract state computed by the tool at `p`.
- `γ(A(p))` (*concretization*): the set of concrete states represented by `A(p)`.

A conservative coverage condition is:

\[
\operatorname{Reach}(p) \subseteq \gamma(A(p))
\]

Read: **every concrete state actually reachable at `p` lies in the set permitted by the abstract description**. This inclusion direction is the core of over-approximation.

It is not required that every state in `γ(A(p))` actually occurs. That excess portion is a frequent source of false alarms.

### 2.1. Set Diagram

```text
Abstract description:   [---------------------------------------]
Real states:                      [-------------]
Spurious states:        [---------]             [------------]

What must be kept: every real state is covered by the abstract description.
What may be lost: knowing precisely which extra states cannot occur.
```

"Conservative" should not be misunderstood as "always concluding there is a bug". An analysis can produce many precise conclusions. Conservatism describes **the direction of approximation and coverage guarantee**, not the warning count on a given program.

### 2.2. Two Opposite Kinds of Questions

Suppose `Bad(p)` is the set of error states at location `p`.

**Safety question:** "Can we prove **no** error state reaches `p`?"

If the analysis has a conservative over-approximation and:

\[
\gamma(A(p)) \cap \operatorname{Bad}(p) = \varnothing
\]

then `Reach(p)` also does not intersect `Bad(p)`. We can conclude **no error of the modeled kind exists at `p`**, within the analysis's assumptions.

**Bug-finding question:** "Does the abstract description contain an error state?"

If:

\[
\gamma(A(p)) \cap \operatorname{Bad}(p) \neq \varnothing
\]

that is **not enough to assert a real bug**. The error state intersecting the model may be a spurious state that is unreachable. The tool needs further analysis, path evidence, or to report "possible bug".

Summary table:

| Relation to error state set | Valid conclusion if model covers accurately |
| --- | --- |
| Disjoint | Can **prove safety** for the property considered |
| Overlapping | **Unknown**: may be a real bug, or may be a false positive |
| Valid concrete error path found | **Concrete evidence** of a bug in that model |
| No error path found in some tests | **Insufficient** to prove no error path exists |

## 3. Central Example: A Division-by-0 Warning When Division by 0 Is Impossible

Consider Java:

```java
static int safeDivide(boolean positive) {
    int divisor;
    if (positive) {
        divisor = 1;
    } else {
        divisor = -1;
    }
    return 10 / divisor;
}
```

We know exactly:

- If `positive == true`, then `divisor == 1`, result `10`.
- If `positive == false`, then `divisor == -1`, result `-10`.
- **No boolean input** makes `divisor == 0`.

The real value set of `divisor` immediately before the division is:

```text
ConcreteValues(divisor) = {-1, 1}
```

### 3.1. The Interval Abstract Domain

Instead of storing every individual value, an analysis uses an **interval** `[lower, upper]` to represent all integers between the two bounds.

| Real value set | Enclosing abstract interval | Extra value? |
| --- | --- | --- |
| `{1}` | `[1, 1]` | No |
| `{-1}` | `[-1, -1]` | No |
| `{-1, 1}` | `[-1, 1]` | **Yes: 0** |
| `{3, 4, 5}` | `[3, 5]` | No |
| `{3, 5}` | `[3, 5]` | Yes: 4 |

`[-1, 1]` contains three integers `-1, 0, 1`, whereas the real program only produces `-1` or `1`.

### 3.2. Merging States at Branch Joins

```mermaid
flowchart TD
    A["Entry: positive may be true or false"] --> B{"positive?"}
    B -->|"true"| C["divisor = 1; interval [1,1]"]
    B -->|"false"| D["divisor = -1; interval [-1,-1]"]
    C --> E["Join: interval [-1,1]"]
    D --> E
    E --> F["10 / divisor: does interval contain 0?"]
    F --> G["May warn about division by 0"]
```

States of the two branches are **joined** to continue analyzing at the `return` line. In the interval domain, join usually takes the smallest interval covering both inputs:

```text
[1, 1] ⊔ [-1, -1] = [-1, 1]
```

At the division, because `0` lies in `[-1,1]`, a simple interval analyzer **cannot refute** the division-by-0 risk. It may emit a warning. That warning is a **false positive** with respect to the method's concrete execution paths.

Key point: this is not necessarily a "logic bug" in the tool. With the interval domain, the conservative warning appears **faithfully according to the abstract information the tool retains**.

### 3.3. How to Reduce Redundant Warnings?

Precision can be improved in different ways:

1. **Keep discrete value sets:** replace `[-1,1]` with `{-1,1}`, immediately knowing `0` is absent.
2. **Keep two path states separate:** do not join before the division; analyze each branch with `[1,1]` and `[-1,-1]`.
3. **Use an abstract domain expressing "nonzero":** e.g., a `DefinitelyNonZero` property alongside intervals.
4. **Add condition analysis:** deduce that the branches assigned fixed values with no intervening assignments.

These options carry **costs**: storing many value sets/paths, complicating transfer functions, and scaling poorly with loops, heap, and interprocedural calls.

There is no single abstract domain optimal for every rule type.

## 4. Concrete Semantics, Abstract Domains, and Transfer Functions

**Abstract interpretation** studies how to compute program properties over a domain simpler than concrete semantics while maintaining a formalizable relationship between the two domains.

### 4.1. Three Components to Understand

1. **Concrete domain:** real state sets or real value sets that can occur.
2. **Abstract domain:** compact descriptions, e.g., intervals, nullability, sign of a number, resource state, or "tainted" level.
3. **Representation relation:** which concrete states an abstract element represents.

In the interval domain, **concretization** `γ` can be understood as:

```text
γ([2, 4]) = {2, 3, 4}
γ([-1, 1]) = {-1, 0, 1}
γ(⊥) = ∅
```

The symbol `⊥` (*bottom*) represents **no state** in the domain considered. A `⊤` (*top*) element usually represents **all possible values in the domain considered**, such as the entire `int` value range if analyzing a Java `int` variable.

An **abstraction** `α` maps a concrete set to an abstract description:

```text
α({2, 4}) = [2, 4]
α({-1, 1}) = [-1, 1]
```

For non-contiguous sets, `γ(α(S))` typically contains more elements than `S`:

\[
S \subseteq \gamma(\alpha(S))
\]

This is the essence of **trading detail for a simpler representation**. In the standard interval domain, `α` typically picks the smallest interval containing the entire concrete set.

### 4.2. Transfer Functions

At the concrete level, a statement transforms state:

```java
int x = 4;
x = x + 2;
```

The interval domain also needs a corresponding transformation:

```text
Before statement: x ∈ [4, 4]
After statement:  x ∈ [6, 6]
```

If initially `x ∈ [1,3]` and `x = x + 2` executes, under non-overflowing mathematical integer addition we have:

```text
[1,3] + [2,2] = [3,5]
```

**An abstract transfer function must cover all concrete results** of the modeled operation. Conceptual notation for a single-step transition:

\[
F(\gamma(a)) \subseteq \gamma(F^\#(a))
\]

where `F` is the transfer on concrete state sets and `F#` is the abstract transfer.

This condition says the concrete result of every state described by `a` must lie in the concretization of the abstract result `F#(a)`.

### 4.3. Watch Out for Java Integers and Overflow

The interval addition example `[1,3] + [2,2] = [3,5]` is only accurate when there is no overflow. Java `int` uses 32-bit signed integers and addition has wrap-around overflow semantics.

```java
int largest = Integer.MAX_VALUE;
int wrapped = largest + 1;

System.out.println(wrapped); // -2147483648
```

If an analyzer takes the mathematical interval `[2147483647, 2147483647]`, adds 1 to get `[2147483648, 2147483648]`, and **does not** model overflow, it has dropped the actual result `Integer.MIN_VALUE`. The transfer is **no longer conservative** with respect to Java semantics.

A sound analysis must do one of the appropriate steps:

- Accurately model Java addition/overflow on the chosen domain;
- Use a wider result, such as `⊤`, when precision is insufficient;
- Or prove preconditions excluding overflow before applying non-overflowing interval arithmetic.

This explains why soundness guarantees **always depend on the modeled semantics and assumptions**.

## 5. Branch Analysis: Filtering State While Preserving Coverage

Before an `if` statement, a tool might only know `x ∈ [-10,10]`. After the condition `x > 0`, on the **true branch**, we can narrow:

```text
Before if:    x ∈ [-10, 10]
Branch x > 0: x ∈ [1, 10]
Branch x <= 0: x ∈ [-10, 0]
```

For Java `int`, these are valid intervals. The ability to **filter states using conditions** lets analysis learn more even without running the program.

Example:

```java
static int checkedDivision(int divisor) {
    if (divisor == 0) {
        return 0;
    }
    return 10 / divisor;
}
```

At the division line, a sufficiently precise analysis can deduce `divisor != 0` because the `divisor == 0` branch returned. If storing only integer intervals in a single domain, `!= 0` is hard to represent exactly when the initial interval straddles 0. The analyzer may:

- Track an additional **nonzero** attribute;
- Split the interval into two disjoint intervals;
- Maintain separate states per branch;
- Or accept a broader representation and potentially emit a redundant warning.

**Domain selection directly determines which conclusions can be proven.**

### 5.1. Losing Correlation Between Variables

A valid Java example:

```java
static int lengthOrZero(boolean present) {
    String value = null;

    if (present) {
        value = "ready";
    }

    if (present) {
        return value.length();
    }
    return 0;
}
```

In reality there are only two cases:

| `present` | `value` before second `if` | Result |
| --- | --- | --- |
| `true` | `"ready"` (non-`null`) | Returns `5` |
| `false` | `null` | Returns `0` |

An analysis that independently keeps two attributes at the join point can remember that `present` may be true/false and `value` may be `null`/non-`null`. It **loses the relationship**:

```text
present == true  ⇒  value != null
```

When entering the second branch with `present == true`, if the tool does not preserve that correlation, it may still think `value == null` and report a null dereference. This is an example of a **false positive due to product-domain approximation**, not evidence the program actually has a buggy path.

Techniques like *relational analysis*, *path sensitivity*, or preserving conditions across branches can eliminate this warning. In return, they increase complexity and computational cost.

## 6. Over-Approximation Is Not Under-Approximation

The two directions of approximation serve different goals.

### 6.1. Over-Approximation: Covering Every Real State

If `C` is the real state set and `O` is the over-approximating set:

\[
C \subseteq O
\]

Such an analysis is useful for **proving absence of bugs**: if no state in `O` violates the property, then no state in `C` violates the property.

In return, `O` may contain extra states, leading to **false-alarm potential** when used to find bugs.

### 6.2. Under-Approximation: Recording Only Confirmed Real States/Paths

If `U` is an under-approximating set whose elements are verified actually reachable:

\[
U \subseteq C
\]

An error state in `U` is **proof a bug exists**. For example, a test that actually calls `unsafeDivide(0)` and observes `ArithmeticException` provides a concrete execution path.

Yet if `U` contains no error, we **cannot** conclude all behaviors in `C` are safe: a buggy path may lie outside the selected runs.

| Goal | Sound over-approximation | Under-approximation with valid witness |
| --- | --- | --- |
| Prove *absence* of bugs of the modeled kind | Possible, if abstract set does not intersect error states | Insufficient |
| Prove *presence* of a bug | Non-empty intersection only suggests a potential bug | Yes, if the witness is truly feasible and violates the property |
| Typical risk | Redundant warnings from spurious states/paths | Missing unobserved paths |
| Example techniques | Abstract interpretation with interval domain | Concrete test cases, symbolic execution finding verified witnesses |

**Note:** Symbolic execution, model checking, and modern bug finders have many variants; not every version of those techniques is strictly "under-approximation". The table describes **the role of concrete path witnesses** versus **conservative coverage**, rather than pinning a rigid label onto an entire tool family.

## 7. Soundness, Completeness, and False-Alarm Potential

### 7.1. Soundness for the Analyzed Property

In this context, an analyzer that is *sound* in the **coverage** sense guarantees that every real behavior lies in its abstract model, **for the defined program scope, semantics, and assumptions**.

When a model is sound and finds no error states in the represented set, a safety conclusion has a solid basis. When it finds a **potentially** faulty state in the abstract set, it may still be a false positive because that set is wider than reality.

However, avoid absolute claims:

- Does the model cover all implicit exceptions from Java calls?
- Are `int` operations handled with overflow matching JVM semantics?
- Is anything missing for reflection, dynamic class loading, native code, external state, or multithreaded interactions?
- Does the tool bound depth or skip external libraries?
- Is soundness promised for an **entire bug class** or only for a specific rule set, program subset, and set of assumptions?

If a kind of behavior is not modeled, theoretical guarantees **do not automatically extend** to that behavior.

### 7.2. Completeness Is Something Else

In literature, *complete* can be defined differently depending on the goal:

- For a checker, "no false alarms" may be interpreted as every warning corresponding to a real issue.
- For a proof system, completeness may refer to proving all true propositions within a logic.
- For bug finding, authors may contrast finding all bugs against reporting accurately.

Because usages differ, when evaluating a tool ask **what it promises not to miss, not to falsely flag, or within which scope safety conclusions hold**. Do not rely solely on a single word "sound" or "complete" in marketing materials.

### 7.3. False Positives and False Negatives Are Asymmetric

| Outcome | Meaning |
| --- | --- |
| **True positive** | Warning corresponds to a real issue under the stated criteria |
| **False positive** | Warning emitted, yet the triggering condition is infeasible or the judgment is wrong under criteria |
| **False negative** | Real issue exists yet the tool fails to detect it |
| **True negative** | No issue exists and the tool does not warn |

For a **sound over-approximation checking a defined safety property**, missing a real error state violates the coverage guarantee. Yet practical scanners may apply heuristics, time budgets, simplified models, or check only a subset of rules. Therefore, **no warnings in a real tool does not by itself prove software has no bugs**.

## 8. Fixpoints: Handling Repeated Paths

Loops allow information to flow back to the head of a block. Data-flow analysis needs to find a stable state under the relevant transfer functions, commonly called a **fixpoint**.

Example:

```java
static int countToHundred() {
    int count = 0;
    while (count < 100) {
        count++;
    }
    return count;
}
```

On Java execution paths, `count` takes values from 0 to 100 and returns 100. To analyze the state at the loop head, we must consider both:

1. The state from initial entry: `count = 0`;
2. The state from the back edge of the loop body.

Diagram:

```mermaid
flowchart TD
    A["count = 0"] --> B{"count < 100?"}
    B -->|"true"| C["count = count + 1"]
    C --> B
    B -->|"false"| D["return count"]
```

### 8.1. Iteratively Updating Information

In the interval domain, a simple computation can be pictured as:

```text
Initially known:    count ∈ [0,0]
With backedge:      count ∈ [0,1]
Next pass:          count ∈ [0,2]
...
Eventually:         count ∈ [0,100]
```

This is an intuitive illustration of information propagation passes, **not a mandatory trace of every algorithm**. An analyzer may use different transfers, traversal orders, or acceleration methods.

For loops increasing without bound, the interval domain can generate an endlessly ascending chain:

```text
[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ ...
```

An algorithm that merely iterates waiting for stability may fail to terminate in an interval domain with infinite bounds unless controlled.

### 8.2. Widening: Accelerating to Guarantee Convergence

**Widening** is an intentional enlargement used to quickly obtain a sufficiently broad interval instead of adding values one at a time.

Illustrative example:

```text
Old state: [0,0]
New state: [0,1]
Widening:  [0,+∞]
```

`[0,+∞]` is much less precise yet covers values from 0 upward. For rules checking array indices, lengths, or value ranges, such expansion can cause the tool to report risks that a more precise analysis would eliminate.

Some methods use **narrowing** after stabilization to tighten results based on loop conditions. Update order, thresholds, and widening design determine precision.

Widening must be designed to **still cover real states**; if it cuts off feasible states, the analysis is no longer conservative.

## 9. Conservatism Across Property Types: Nulls, Value Intervals, and Taint

Java tools usually do not use a single abstract domain for every question.

### 9.1. Nullability

Simple abstract domain:

| Element | Meaning |
| --- | --- |
| `⊥` / `Unreachable` | No valid path reaches the point under consideration |
| `Null` | Definitely `null` |
| `NonNull` | Definitely not `null` |
| `MaybeNull` | May be `null` or not `null` |

At join:

```text
Null ⊔ NonNull = MaybeNull
```

Consider:

```java
static int maybeLength(String value, boolean useDefault) {
    String selected;
    if (useDefault) {
        selected = "default";
    } else {
        selected = value;
    }
    return selected.length();
}
```

- Branch `useDefault == true`: `selected` is definitely `NonNull`.
- Branch `useDefault == false`: `selected` depends on `value`, may be `Null`.
- After join: `selected` may be `MaybeNull`.

This warning is **likely a real bug**: calling `maybeLength(null, false)` throws `NullPointerException`. Unlike `safeDivide`, we can exhibit a **concrete input** reaching the error state.

### 9.2. Range / Interval Analysis

For arrays:

```java
static int firstTwoSum(int[] values) {
    return values[0] + values[1];
}
```

Without length and nullability info, the analyzer must consider the possibilities:

- `values == null` → `NullPointerException`;
- `values.length == 0` or `1` → possible `ArrayIndexOutOfBoundsException`;
- `values.length >= 2` → both indices valid; `int` addition can still overflow.

A sufficiently precise analyzer can leverage input checks:

```java
static int firstTwoSum(int[] values) {
    if (values == null || values.length < 2) {
        throw new IllegalArgumentException("At least two values required");
    }
    return values[0] + values[1];
}
```

On the path to the accesses, the two checks establish `values != null` and `length >= 2`; the analysis can prove safety regarding **null and indices**. That does not prove the addition cannot overflow.

### 9.3. Taint Analysis and Data Sources–Sinks

For security, abstract states can describe whether a value comes from an **untrusted source** and can reach a **sensitive sink**.

```java
static String buildQuery(String userName) {
    return "SELECT id FROM users WHERE name = '" + userName + "'";
}
```

If `userName` originates from an HTTP request, a taint analyzer can propagate `Untrusted` through string concatenation to an SQL query executed elsewhere. Sound analysis within its model usually needs to be conservative about unknown calls, data, and propagation paths.

Yet warnings can be redundant if:

- The value has been processed by a sanitizer **appropriate for that exact context** which the tool has not modeled;
- The path to the sink is actually infeasible;
- The API labeled as a sink does not execute SQL the way the tool assumes.

Conversely, **suppressing** a warning just because "we escaped it" can be wrong: for SQL, the safe choice is usually **parameterized queries** rather than string concatenation. Taint evaluation must rely on API context and data-flow evidence.

## 10. Why Do Two Tools Report Differently on the Same Source Code?

An analysis result depends on **which properties and representations are chosen**. Look at:

| Design decision | What is preserved? | Typical trade-off |
| --- | --- | --- |
| **Path-insensitive** | States merged at join points | Faster, can introduce spurious paths |
| **Path-sensitive** | Conditions and states of separate paths | More precise in some cases, prone to path explosion |
| **Non-relational domain** | Intervals/nullability per individual variable | Easy to compute, loses inter-variable correlation |
| **Relational domain** | Relations like `x < y` or `flag ⇒ value != null` | More resource-intensive, requires complex algorithms |
| **Intraprocedural** | Flow within one method | Misses contracts across multiple methods |
| **Interprocedural** | Summaries/flow across calls | Requires call graph and library models |
| **Context-insensitive** | Merges multiple call contexts of the same method | Faster, may mix states of different callers |
| **Context-sensitive** | Distinguishes some call contexts | Increases memory/time cost |
| **Time/depth limits** | Faster and more predictable results | May reduce coverage or report unknown, depending on policy |

Therefore, differing warnings do not by themselves prove either tool "wrong". One must examine **the goal, model assumptions, guarantee level, and specific rules**.

With Java bytecode, there are also challenges around reflection, dynamic dispatch, exception edges, native calls, and concurrency. An overly optimistic model can miss real paths, while an overly broad model can produce many false positives.

### 10.1. Control-Flow Graphs with Exception Edges

```java
static int parseOrDefault(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException error) {
        return 0;
    }
}
```

If only the normal return path of `parseInt` is modeled, the tool misses the exception edge leading to `catch`. Sound analysis for the method's return state needs to model this path and relevant exceptions within scope.

Some analyses aim only to prove properties on normal paths; that must be stated explicitly. One should not take a guarantee for an **exception-excluding** model and apply it to the entire Java runtime.

## 11. Reading a Warning as a Conditional Hypothesis

Suppose the IDE reports:

```text
Rule: POSSIBLE_DIVISION_BY_ZERO
Location: Calculator.java:18
Abstract state: divisor ∈ [-1,1]
Reason: interval includes zero after branch merge
```

This is an illustrative example, not the default format of a specific product.

Good handling steps:

1. **Read the exact warning site:** which operation/dereference is considered dangerous?
2. **Find the source of state:** on which branches and through which methods is the variable assigned?
3. **Look for a concrete path:** is there any input making the denominator 0 before the division?
4. **Separate real values from spurious values:** `[-1,1]` may contain 0 purely from merging `{-1,1}`.
5. **Read the rule's assumptions:** does the tool track paths, exception types, overflow, or inter-variable relationships?
6. **Fix or verify:** if a valid witness exists, fix the logic and add tests; if the error path is infeasible, check whether the invariant can be made explicit or record a scoped suppression rationale.
7. **Rerun analysis:** verify the corresponding warning changes in IDE, build, and CI.

### 11.1. True Warning: Finding a Witness

```java
static int unsafeDivide(int divisor) {
    return 10 / divisor;
}
```

With `divisor == 0`, integer division throws `ArithmeticException`. This is a **real bug path** if the input contract does not forbid 0. Analysis may give a concrete witness or a value description sufficient for a developer to reproduce it.

We can fix it per contract:

```java
static int checkedDivide(int divisor) {
    if (divisor == 0) {
        throw new IllegalArgumentException("divisor must be nonzero");
    }
    return 10 / divisor;
}
```

The new code still throws an exception on input 0, yet it is an **intentional exception enforcing the contract**; a division-by-0 rule in the method body can prove it does not occur on the remaining path. Whether `IllegalArgumentException` is an acceptable outcome depends on the API.

### 11.2. False Warning: Finding an Excluding Invariant

Returning to `safeDivide`, we have:

```text
positive == true  ⇒ divisor == 1
positive == false ⇒ divisor == -1
therefore divisor != 0 on every path to the division
```

This is a **concrete path argument** sufficient to verify the division-by-0 warning is a false positive in the example. One should not simply say "probably fine" or suppress because warnings are annoying.

### 11.3. When Must Safety NOT Be Concluded?

You cannot yet conclude "no bugs" if:

- Only a few tests have been run without hitting errors;
- The abstract interval still contains dangerous values and feasibility has not been checked;
- An input value contract exists only in documentation and is neither enforced nor guaranteed;
- Call paths through frameworks, libraries, or reflection remain unmodeled;
- A rule analyzed only a subset of paths, yet the reader applies the conclusion to the entire program.

## 12. Integrating Abstract Interpretation into Java Work

Developers rarely write an interval analyzer or widening algorithm themselves. What is essential is **accurately reading the conclusions returned by tools built on abstract interpretation**.

| Stage | Results to watch | How to handle |
| --- | --- | --- |
| **IDE** | Null dereferences, always-true/false conditions, array accesses, arithmetic operators | Inspect paths and inferred value domains; fix near detection site |
| **Maven/Gradle build** | Source/bytecode rules, dubious code, resource bugs | Check analyzed module scope and dependencies |
| **PR / CI** | New issues, warning count changes, risky paths | Triage by impact and confidence, maintain proper baseline |
| **Deep analysis** | Interprocedural data flow, taint, value relationships, complex false positives | Reconstruct witnesses or prove invariants; improve config/models |

Java tools may use different algorithms. Checkstyle mainly focuses on conventions and structure, SpotBugs relies on bytecode and bug patterns, PMD has many source-checking rules, while other SAST/data-flow tools track paths, data, and abstract states more deeply. **Do not assume every product promises soundness or executes the exact same algorithm.**

A useful CI practice is requiring critical warnings to carry **location, triggering condition, path evidence if available, and triage rationale**. For recurring false positives, prefer clarifying contracts/conditions in code or library models before turning off an entire rule.

## 13. Self-Check Exercises

### Exercise 1 — Approximating with Intervals

A variable `x` has the real value set:

```text
C = {2, 4, 8}
```

Write the smallest interval covering `C`. Which extra values does that interval contain if `x` is an `int`? If the analyzer needs to know whether `x == 5` can happen, what conclusion is justified from the interval alone?

### Exercise 2 — Division by Zero

```java
static int compute(boolean first) {
    int d = first ? 2 : -2;
    return 100 / d;
}
```

Write the real value set of `d`, the post-join interval, and explain why an analyzer using only the interval domain can report a redundant warning.

### Exercise 3 — Soundness

Given `Reach(p) = {1, 3}` and `γ(A(p)) = {1, 2, 3, 4}`. Is the approximation conservative in the coverage direction? If the error set is `Bad(p) = {2}`, can we prove a real bug exists merely because `γ(A(p))` intersects `Bad(p)`?

### Exercise 4 — Widening

An analyzer is repeatedly updating:

```text
[0,0] -> [0,1] -> [0,2] -> [0,3] -> ...
```

Why use widening? What are the advantage and disadvantage of widening to `[0,+∞]`?

### Exercise 5 — Identifying Lost Information

```java
static String choose(boolean enabled) {
    String result = null;
    if (enabled) {
        result = "on";
    }
    if (enabled) {
        return result.toUpperCase();
    }
    return "off";
}
```

Which condition between `enabled` and `result` must be preserved to eliminate the warning that `result` may be `null`?

### Exercise 6 — Over-Approximation vs. Bug Witness

Compare two findings:

- (A) Interval analysis infers `divisor ∈ [-1,1]` at the division.
- (B) A runnable test confirms `divisor == 0` at the division and catches `ArithmeticException`.

Which finding is a **possible risk** and which is **concrete error-path evidence**? Can finding A be used to assert the program definitely has a real bug?

### Suggested Answers

- **Exercise 1:** Smallest interval is `[2,8]`. Extra values are `3, 5, 6, 7`. From the interval alone, `x == 5` cannot be ruled out even though it is not in the concrete set.
- **Exercise 2:** `C = {-2, 2}`; join in the interval domain gives `[-2,2]`, containing `0` even though no real path assigns `0`. A division-by-0 warning may be a false positive.
- **Exercise 3:** Yes, because `{1,3} ⊆ {1,2,3,4}`. A real bug cannot be concluded: `2` lies only in the approximation, not in the real set.
- **Exercise 4:** Widening helps reach a stable state quickly in domains with long/infinite ascending chains. `[0,+∞]` covers safely yet loses upper-bound info, potentially causing extra warnings.
- **Exercise 5:** Must preserve `enabled == true ⇒ result != null`. Keeping variables independent and joining into `MaybeNull` can cause an analyzer to warn falsely on the guarded branch.
- **Exercise 6:** A only says the model **has not ruled out** a bug; B is an actual witness. A real bug cannot be inferred from A without checking feasibility.

## 14. Key Takeaways

- **The real behavior set** comprises all states/paths possible under the considered semantics and inputs; tests observe only a subset of it.
- **Conservative over-approximation** ensures: `Reach(p) ⊆ γ(A(p))`. The model may cover states that do not actually occur.
- If a sound abstract set **contains no error states**, safety can be concluded for the modeled property; if it **contains error states**, further checking is needed because it could be a false positive.
- **The abstract domain and join** determine which information is lost. An interval `[-1,1]` cannot retain the fact "only `-1` or `1`", so it can emit a false division-by-0 warning.
- **Transfer functions** must respect real Java semantics, including overflow, exceptions, branches, and calls; omitting real paths breaks coverage guarantees.
- **Fixpoints and widening** allow loop analysis to terminate at finite cost, usually trading away precision.
- **Soundness always has scope and assumptions**. When triaging in IDEs/builds/CI, inspect concrete paths, conditions, abstract states, and what data the tool has or lacks.

**Glossary:** concrete semantics, collecting semantics, reachable states, abstract interpretation, abstract domain, concretization, abstraction, over-approximation, under-approximation, join, transfer function, soundness, completeness, false positive, false negative, interval domain, path sensitivity, fixpoint, widening, narrowing.

**Foundational reference:** Patrick Cousot and Radhia Cousot, *Abstract Interpretation: A Unified Lattice Model for Static Analysis of Programs by Construction or Approximation of Fixpoints* (1977); Java semantic concepts in the *Java Language Specification*. The diagrams, transfer functions, and warnings illustrated in this lesson are intended to explain principles, not represent guaranteed outputs of any specific tool.
