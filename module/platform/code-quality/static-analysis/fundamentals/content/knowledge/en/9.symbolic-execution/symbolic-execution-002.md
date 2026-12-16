# Symbolic State and Path Conditions

**Symbolic execution** is a program analysis technique that assigns **symbolic expressions** to input variables instead of always assigning a concrete value. Upon encountering assignments, the program updates these expressions; upon encountering branches, the analyzer accumulates a **path condition** (often written `PC`). Each path yields a set of constraints describing **the inputs that cause the program to follow that path**.

In static analysis of Java source code and bytecode, the two concepts of **symbolic state** and **path condition** are foundational for understanding why a tool can find a path causing `NullPointerException`, detect unreachable branches, generate test inputs, or explain warnings. They also help learners understand why analysis can be slow, miss paths, or report false positives when library models or Java semantics are incomplete.

After this lesson, you will be able to:

1. Distinguish between **concrete values**, **symbolic expressions**, **symbolic environments**, and **path conditions**.
2. Describe how symbolic execution updates state across assignments, expressions, and `if/else` branches.
3. Manually trace branches of a Java method and identify feasible or contradictory constraints.
4. Understand the role of **SAT/SMT solvers**, and the outcomes `SAT`, `UNSAT`, and `UNKNOWN`.
5. Recognize the impact of overflow, exceptions, references, the heap, loops, and function calls on soundness and precision.
6. Read execution paths in warnings and choose practical ways to apply them in the IDE, build, and CI.

## 1. How Do Concrete Values Differ from Symbolic Expressions?

When running regular Java with `x = 3`, the operation `x + 2` returns the concrete value `5`. In symbolic execution, we set input `x = X`, where `X` is a **symbol representing an undetermined input value**. The operation produces the expression `X + 2`, without needing to choose a specific `X`.

| Operation | Concrete execution | Symbolic execution |
| --- | --- | --- |
| Read parameter `x` | `3` | `X` |
| Compute `x + 2` | `5` | `X + 2` |
| Check `x > 0` | `true` | Condition `X > 0` |
| Assign `y = x * 2` | `y = 6` | `y = 2 * X` |
| Access `y` on a later line | `6` | Expression `2 * X` |

A symbol like `X` does not necessarily represent an unbounded mathematical integer: if `x` has Java type `int`, an accurate symbolic executor must evaluate expressions over **signed 32-bit bitvectors** or an equivalent model of `int`. This is especially important when checking overflow, bit shifts, and type casts.

**Do not conflate these three concepts:**

- **Symbolic expression:** a formula representing a value, e.g., `X + 2`.
- **Symbolic state:** all information the engine stores to continue simulating the program, not just a single expression.
- **Path condition:** a formula constraining the input values that caused control flow to pass through the branches under consideration.

## 2. What Components Make Up a Symbolic State?

An illustrative model can be written as:

\[
\mathcal{S} = \langle pc,\ \sigma,\ H,\ \Phi,\ K \rangle
\]

Where:

| Component | Content | Example |
| --- | --- | --- |
| `pc` – program counter | Current statement or block under analysis | Standing before `if (x > 0)` |
| `σ` – symbolic environment/store | Mapping from local variables/parameters to symbolic expressions | `x ↦ X, y ↦ X + 2` |
| `H` – heap/memory | Abstract state of objects, arrays, fields, or references | `H[r].balance ↦ B` |
| `Φ` – path condition | Constraints of the current path | `X > 0 ∧ X < 10` |
| `K` – continuation/control state | Execution continuation context: call stack, exception handlers, etc. | Returning to caller after a call |

This is **an explanatory model**, not a mandatory data format for all symbolic executors. Some tools fold the heap into the environment, store `Φ` as SMT expressions, use SSA form, or analyze only within a single method. When studying examples that involve only `int` and no objects, we often omit `H` and `K` to focus on `(pc, σ, Φ)`.

### Invariant to Maintain at Every State

For an engine aiming for conservative soundness, each symbolic state must describe the corresponding concrete runs. If a real path is omitted due to incomplete modeling or incorrect conditions, a warning gap can become a **false negative**. If the state covers impossible scenarios, the tool can produce **false positives**.

Symbolic states commonly store two parts separately:

```text
Symbolic environment σ:
    x -> X
    y -> X + 2

Path condition Φ:
    X > 0 AND X < 10
```

The two parts have different roles. `σ(y) = X + 2` tells how to **compute** `y` from inputs; `Φ` tells which inputs **can reach** the current location.

## 3. How State Updates Across Statements

Each statement type produces a **symbolic transition**. We examine simple local variables first.

### 3.1. Assignment

```java
static int twicePlusOne(int x) {
    int y = x * 2;
    y = y + 1;
    return y;
}
```

Assume input `x` is assigned symbol `X`, with initial condition `Φ = true`.

| Step | Environment `σ` | Condition `Φ` |
| --- | --- | --- |
| Method entry | `x ↦ X` | `true` |
| `y = x * 2` | `x ↦ X, y ↦ 2X` | `true` |
| `y = y + 1` | `x ↦ X, y ↦ 2X + 1` | `true` |
| `return y` | Return value: `2X + 1` | `true` |

There are no branches, so the path condition does not change. For type `int`, multiplication and addition must follow 32-bit overflow semantics; `2X + 1` is a simplified mathematical notation for the bitvector expression.

When reassigning, we must **use the old value on the right-hand side before updating the target variable**:

```java
int a = input;  // σ(a) = A
a = a + 3;     // new σ(a) = A + 3
a = a * 2;     // new σ(a) = 2 * (A + 3)
```

In SSA/IR, successive values can be named `a0`, `a1`, `a2`. However, SSA is a **representation form**, whereas symbolic execution is the **process of evaluating expressions and constraints** over those values.

### 3.2. Conditions and Path Splitting

When encountering:

```java
if (x > 0) {
    positive();
} else {
    nonPositive();
}
```

and `σ(x) = X`, the engine can create two states:

```text
True branch:
    Φ_true = Φ_parent AND (X > 0)

False branch:
    Φ_false = Φ_parent AND (X <= 0)
```

The condition on the false branch is the **negation** of the original condition under the semantics being used. For types like `double`, the negation of `x > 0.0` cannot simply be interpreted as "only `x <= 0.0`" if `NaN` is ignored: `NaN` also makes `x > 0.0` false.

### 3.3. Known Conditions Can Make a New Branch Infeasible

Suppose `Φ` already contains `X > 0` and the next statement checks `X <= 0`. On the true branch, the tool obtains:

\[
\Phi' = (X > 0) \land (X \leq 0).
\]

This condition is **unsatisfiable** (`UNSAT`) for the same integer value `X`. The engine can prune the branch from further exploration.

**Core difference from syntax scanning:** the tool does not merely see another `if` statement; it uses **accumulated constraints** to prove the branch is unreachable.

## 4. End-to-End Example: Building a Path Table for a Java Method

We use `long` for the difference between two `int` parameters to avoid overflow during subtraction:

```java
static int compareAndLabel(int x, int y) {
    long difference = (long) y - x;

    if (x < 0) {
        return -1;
    }

    if (difference > 0) {
        return 1;
    }

    return 0;
}
```

Assume symbolic inputs `X` and `Y`, both in the `int` value domain. Since two `int` values lie in `[-2^31, 2^31 - 1]`, the difference `(long)Y - X` always fits within `long`; subtraction here **does not overflow**.

Initially:

```text
σ(x) = X
σ(y) = Y
Φ = true
```

After assigning `difference`:

```text
σ(difference) = (long)Y - X
Φ remains true
```

### 4.1. Branch Graph

```mermaid
flowchart TD
    A["Entry: difference = (long)y - x"] --> B{"x < 0 ?"}
    B -->|true| C["P1: return -1"]
    B -->|false| D{"difference > 0 ?"}
    D -->|true| E["P2: return 1"]
    D -->|false| F["P3: return 0"]
```

### 4.2. State and Path Condition Table

| Path | Decisions along the path | Path condition `Φ` | Return value | Example input |
| --- | --- | --- | --- | --- |
| `P1` | `x < 0` true | `X < 0` | `-1` | `x=-2, y=9` |
| `P2` | `x < 0` false, `difference > 0` true | `X ≥ 0 ∧ Y-X > 0` | `1` | `x=2, y=5` |
| `P3` | Both conditions false | `X ≥ 0 ∧ Y-X ≤ 0` | `0` | `x=3, y=1` |

These are the necessary and sufficient conditions to follow each path in an **illustrative model with no side effects or other exceptions**. They also show why a symbolic state must keep **both the environment** and **the condition**: `difference` is stored simply as `Y-X`, yet the meaning of the expression at the second branch also depends on `X ≥ 0` from the prior branch.

### 4.3. A Contradictory Path

Now add a nested condition:

```java
static boolean impossible(int x) {
    if (x > 0) {
        if (x <= 0) {
            return true; // Unreachable branch.
        }
    }
    return false;
}
```

To reach `return true`, both `X > 0` and `X <= 0` are required. The solver can return `UNSAT`, indicating that the path has no satisfying input. A contradictory condition differs from a rare branch: a rare branch still has concrete witnesses, whereas an infeasible branch has none in the model.

## 5. Path Conditions and SAT/SMT Solvers

A **constraint solver** checks whether a formula has any satisfying inputs. Symbolic execution commonly uses an **SMT solver** (*Satisfiability Modulo Theories*), because path conditions can involve integers, bitvectors, arrays, references, or other theories, not just simple Boolean variables.

| Solver result | Meaning | Appropriate action |
| --- | --- | --- |
| `SAT` | Found an assignment to symbols satisfying the formula in the model | Can take the **model/counterexample** as a test input if the model is sufficiently realistic |
| `UNSAT` | No assignment satisfies the formula under the encoded theories and constraints | Can prune this path in the model |
| `UNKNOWN` | Solver could not determine (e.g., timeout, theory not fully supported) | **Do not** treat as `UNSAT` or a proof of safety |

Examples:

```text
Constraint A:
    X >= 0 AND X < 3
    SAT: X = 0, 1, or 2

Constraint B:
    X > 10 AND X < 0
    UNSAT

Constraint C:
    X >= 0 AND Y > X
    SAT: X = 0, Y = 1
```

**Important:** `SAT` for an under-modeled formula **does not automatically prove a real bug**. For example, if a tool treats a library call as returning an arbitrary value even though the real library contract forbids it, the solver can find an input for a **spurious path**. Conversely, `UNSAT` is only trustworthy if constraints and semantics were encoded accurately, including data types and call effects.

### 5.1. Relationship Between Verification Goals and Solver Queries

To ask whether an error can occur at location `L`, an engine typically combines:

\[
\Phi_{\mathrm{reach}(L)} \land \Phi_{\mathrm{error}(L)}.
\]

If the result is `SAT`, there is an input state **in the model** that reaches `L` and satisfies the error condition. If `UNSAT` and the model covers all relevant real paths, that error condition **does not occur** at `L`. If `UNKNOWN` or not enough paths were explored, no conclusion can be drawn.

Example with division:

```java
static int ratio(int numerator, int denominator) {
    if (denominator == 0) {
        return 0;
    }
    return numerator / denominator;
}
```

To reach the division, `Φ` contains `denominator != 0`. The query for `ArithmeticException` due to division by zero is:

```text
(D != 0) AND (D == 0)
```

This query is `UNSAT`. Note that Java integer division also has the case `Integer.MIN_VALUE / -1`, whose behavior is specified by Java and **does not throw division by zero**; that case is a different issue from the query under consideration.

### 5.2. Path Conditions and Counterexamples

If the query is `SAT`, a model can yield concrete inputs. The analyzer can turn those values into tests, but one must ensure the inputs are **valid under application preconditions** and that environmental states like databases/files are set up appropriately.

Do not interpret every "possible path" as a trace immediately reproducible by a simple unit test: the program may depend on networking, time, heap state, multithreading, or unmodeled native code.

## 6. Example of Finding a NullPointerException Using Symbolic State

Consider the method:

```java
static int lengthAfterClear(String text, boolean clear) {
    if (text == null) {
        return 0;
    }
    if (clear) {
        text = null;
    }
    return text.length();
}
```

Let the input reference be symbol `R` and the input flag be `C`. The path to `text.length()` must pass the first check, so it has `R != null`.

| Point on path | Relevant symbolic environment | Path condition |
| --- | --- | --- |
| Entry | `text ↦ R, clear ↦ C` | `true` |
| Past `text != null` branch | `text ↦ R` | `R != null` |
| After `clear == true` branch | `text ↦ null` | `R != null ∧ C` |
| At `text.length()` on that path | Receiver `text = null` | `R != null ∧ C` |

The error query for this path is:

```text
(R != null) AND (C == true) AND (text_at_call == null)
```

It is `SAT`. Choose `text = "abc"`, `clear = true`: the first check does not return, the second branch assigns `null`, and then `text.length()` throws `NullPointerException`. This is an example with a **concrete input witness**.

The path `clear == false` preserves receiver `R != null`, so that specific path has no NPE at the call. A proper warning should show which branches and assignments cause the value to become `null`, rather than only underlining the `length()` call.

### Fixing According to Business Contract

If `clear` means returning the length of an empty string, one can write:

```java
static int lengthAfterClear(String text, boolean clear) {
    if (clear || text == null) {
        return 0;
    }
    return text.length();
}
```

The condition `clear || text == null` uses short-circuit evaluation: `text` is only checked when needed. On the path reaching `length()`, the analysis has `clear == false ∧ text != null`, eliminating this NPE path.

**Not every bug should return `0`.** Some systems need to throw `IllegalArgumentException` or use a different result type. Symbolic state explains the buggy path; the fix must adhere to the API contract.

## 7. When Objects, Arrays, Exceptions, and Function Calls Are Involved

The examples above used simple numeric variables. For real Java, symbolic state must model **objects on the heap**, potentially aliased references, and exceptions.

### 7.1. References and the Heap

```java
static int update(Box first, Box second) {
    first.value = 10;
    second.value = 20;
    return first.value;
}
```

Assume `Box` has a field `int value`. If `first` and `second` point to the same object, the return value can be `20`; if different, `10`. An accurate symbolic executor must consider reference constraints:

```text
Branch A: first == second  -> return 20
Branch B: first != second  -> return 10
```

There is also the possibility `first == null` or `second == null` leading to NPE at the respective write, unless contracts exclude those cases. Simply storing environment `first ↦ R1, second ↦ R2` without tracking the heap and alias relations will be insufficient.

### 7.2. Arrays and Index Constraints

```java
static int readAt(int[] values, int index) {
    return values[index];
}
```

The query "is the array read safe?" requires at least:

```text
values != null
0 <= index
index < values.length
```

An error path can arise from `values == null` or an out-of-bounds index. The symbolic executor must know `length`, array access operations, and Java's error-checking order. If a symbolic array has an unknown size, its length and element contents need suitable representation, such as via SMT's theory of arrays or an abstract model.

### 7.3. Exceptions Create Additional Control Edges

```java
static String firstLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    String result = reader.readLine();
    reader.close();
    return result;
}
```

`reader.readLine()` can throw `IOException`, preventing `reader.close()` from running. An analyzer that ignores exception edges may **miss a resource leak path**. If `try-with-resources` is used, cleanup semantics must be modeled on both normal return paths and exception paths.

Path conditions sometimes include constraints ensuring a call **returns normally** rather than throwing an exception. An engine may choose to explore both error and normal branches, or use API summaries to bound possibilities.

### 7.4. Calls and Library Contracts

```java
static int length(String input) {
    String normalized = normalize(input);
    return normalized.length();
}
```

If the tool cannot see the body of `normalize`, it may:

- Use a **contract** guaranteeing the return value is non-null if reliable evidence exists.
- Perform interprocedural analysis into `normalize`'s body or use a *function summary*.
- Treat the result as potentially null when information is insufficient, producing a warning to inspect.

**Do not assume safety solely from the name `normalize`.** Similarly, a `@NonNull` annotation only adds value to the analysis if the checker understands the convention, contracts are properly established, and results are verified appropriately.

## 8. Path Explosion: Why Can't Every Path Be Explored?

Every independent `if` can increase the number of paths. If there are `n` independent Boolean branches and the engine splits at each branch, the worst case has up to:

\[
2^n
\]

distinct combinations of paths. Just 20 independent branches can create over a million combinations. Input-dependent loop counts, recursion, dynamic dispatch, or exceptions make the search space even larger.

```java
static int manyOptions(boolean a, boolean b, boolean c) {
    int result = 0;
    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;
    return result;
}
```

Three independent branches generate 8 input combinations; they can return results from 0 to 7. A solver can prune **contradictory** branches, but cannot eliminate feasible paths solely through `SAT` checks.

### 8.1. Techniques for Managing Complexity

| Technique | Idea | Trade-off |
| --- | --- | --- |
| **Depth/step/path limits** | Stop when budget is exceeded | Faster, but can miss unexplored paths |
| **Bounded loop unrolling** | Explore the first few iterations | Can miss bugs occurring only after many iterations |
| **Solver path pruning** | Discard branches with unsatisfiable `Φ` | Pays SMT query overhead; cannot prune feasible branches |
| **State merging** | Merge states at join points, possibly using `ite` expressions | Reduces branch count, but formulas can grow complex and harder to interpret |
| **Function summaries** | Reuse input/output relations of a method | Requires accurate summaries for all relevant contexts |
| **Concolic execution** | Combine concrete execution with symbolic constraints | Good at exploring paths with concrete witnesses, but scope is often limited by executed runs |
| **Abstract interpretation/over-approximation** | Merge many states into conservative information | Expands scalability, but may introduce false positives |

**State merging** is not necessarily equivalent to the coarse `join` of a domain like intervals. An engine may preserve a conditional expression:

```text
x_after = ite(C, 1, 2)
```

where `ite` is symbolic *if-then-else*. This retains some correlation with `C` but can create large expressions when merged repeatedly.

### 8.2. Exploration Limits and Result Claims

If an analyzer checked 100 paths and found no errors, the accurate statement is **no errors found on the explored paths**, not "the program has no errors." For a tool attempting to prove safety, strong claims can only be made when there is a solid basis in **coverage** and **semantic modeling** of all relevant paths.

In particular, a timeout/`UNKNOWN` from the solver does not equate to safety; dropping a path due to budget is likewise not proof that the dropped path cannot occur.

## 9. How Do Java and Bytecode Semantics Affect `Φ`?

A path that looks valid over mathematical integers may not occur under Java semantics, or vice versa. This directly impacts the reliability of warnings.

### 9.1. Integer Overflow

```java
static boolean bigger(int x) {
    int y = x + 1;
    return y > x;
}
```

If `x == Integer.MAX_VALUE`, addition overflows and `y == Integer.MIN_VALUE`, so the function returns `false`. One cannot use constraints over unbounded integers `y = x + 1` and conclude `y > x` holds for every Java `int`.

A solver using **32-bit bitvectors** accurately models overflowing addition. An analyzer using mathematical integers that aims for soundness may have to add non-overflow constraints or conservatively approximate when overflow is possible.

### 9.2. Evaluation Order and Short-Circuiting

```java
static boolean hasText(String text) {
    return text != null && !text.isEmpty();
}
```

On the branch evaluating `text.isEmpty()`, `Φ` already contains `text != null`; the right-hand side of `&&` does not execute when the left-hand side is false. If an intermediate representation inadvertently evaluates both sides, the tool may generate a spurious NPE path.

Similarly, `a || b` only evaluates `b` when `a` is false. The order of calls with side effects must be preserved because it affects the symbolic state before later branches.

### 9.3. Complex Numeric Types and APIs

- **`long`, `int`, `short`, `byte`:** bit widths and type casts affect operations; division by zero and bit shifts have specific rules.
- **`float`/`double`:** `NaN`, `Infinity`, signed zero, and rounding make ordinary algebraic transformations potentially invalid.
- **Strings, collections, regex:** modeling library operations may require string theories or summaries and often makes solving harder.
- **Reflection, native code, multithreading:** call targets and shared state may not be fully modeled.
- **JVM bytecode:** the engine must understand the operand stack, local slots, branches, exception tables, and dispatch; symbolic assignments on bytecode may use IR temporaries instead of source variable names.

When a bytecode-based tool reports a bug, the warning location can be mapped back to a source line if metadata is available. However, **the underlined location** is not the whole proof; one must inspect the constraints and sequence of steps that make the error path feasible.

## 10. Comparing Symbolic Execution with Data-Flow Analysis and Abstract Interpretation

| Aspect | Typical data-flow / abstract interpretation | Path-based symbolic execution |
| --- | --- | --- |
| Unit of information | Abstract state at a CFG point, usually merged | Environment of symbolic expressions + path condition per path |
| At branches | Refine and join according to the chosen domain | Often splits into `Φ ∧ cond` and `Φ ∧ ¬cond` |
| Values | Intervals, nullability, definition sets, taint labels, etc. | Formulas over inputs, heap, and path state |
| Loops | Iterate to a fixed point, possibly with widening | Explore paths, often requiring unroll bounds or summaries/invariants |
| Strengths | Scales to many code points, provides conservative conclusions when modeled accurately | Explains error paths and generates verifiable input witnesses |
| Challenges | Joins lose correlation, producing false alarms | Path explosion and hard/unsupported SMT problems |

The boundary between the two approaches is **not absolute**. Many engines combine symbolic execution with abstract interpretation, state merging, summaries, or SAT/SMT to balance scale and precision. An analyzer can use a symbolic environment while still merging multiple paths via abstract information.

Pay attention to the difference between **paths structurally possible in the CFG** and **paths satisfying data constraints**. The CFG shows structural control splits; `Φ` and the solver allow eliminating combinations of conditions that cannot hold simultaneously.

## 11. Reading Warnings and Using Them in IDE, Build, and CI

When a tool reports a path-based bug, instead of looking only at the final line, read the entire **evidence path**:

1. **Input source:** Which symbol represents the parameter, API result, or untrusted data?
2. **Assignments and transformations:** At which statements does the symbolic expression change?
3. **Path conditions:** Which branches must hold simultaneously to reach the error?
4. **Error site:** What is the failing condition (null receiver, division by zero, array index out of bounds, unclosed resource, tainted data reaching a sink)?
5. **Feasibility:** Did the solver return `SAT`, `UNSAT`, or `UNKNOWN`? Is the input witness valid under contracts?
6. **Model completeness:** Were overflow, exceptions, aliasing, library calls, or environment omitted?
7. **Action:** Fix the root cause, run tests, and re-analyze; suppress with justification once a false positive is verified.

### Example Evaluating Two Warnings

| Warning | Evidence to look for | Sound conclusion |
| --- | --- | --- |
| "`text.length()` may throw NPE" | Does the path reaching it still allow `text == null`; where is the assignment; is `Φ` `SAT`? | Can be confirmed with witness `text="a", clear=true` in the example above. |
| "Branch inside `x > 0` and `x <= 0` can run" | Do both conditions constrain **the same value `X`** without being overwritten or changed in between? | Query is `UNSAT`; warning that the branch is feasible is unfounded in this model. |

In the IDE, some tools run method-bounded analysis for fast feedback. In build/CI, more time budget can be allocated for interprocedural, dependency, bytecode, or security path analysis. Check the actual configuration: **`mvn verify` or `gradlew check` does not automatically enable every symbolic execution analyzer**; the relevant plugins/tasks must be configured.

If a project has many warnings, prioritize issues with **clear paths, satisfiable conditions, high impact, and reproducibility**. But do not absolutize `SAT`: a model is only useful when the contracts and semantics used by the solver match the real program.

## 12. Self-Practice Exercises with Answers

### Exercise 1. Updating Symbolic Environment

```java
static int calculate(int x) {
    int a = x + 2;
    int b = a * 3;
    return b - a;
}
```

**Question:** With input symbol `X` and `Φ=true`, what is the symbolic environment of `a` and `b` before `return`? What is the return expression?

**Answer:** `σ(a) = X + 2`; `σ(b) = 3(X + 2)`; the result is `3(X+2)-(X+2) = 2(X+2)` in mathematical notation. For Java `int`, expressions are computed as 32-bit bitvectors; this algebraic equivalence still holds modulo `2^32` for the given expression.

### Exercise 2. Writing Conditions for Three Paths

```java
static int select(int x) {
    if (x < 0) return -1;
    if (x == 0) return 0;
    return 1;
}
```

**Question:** Write `Φ` at the three `return` points.

**Answer:** `P1: X < 0`; `P2: X ≥ 0 ∧ X == 0` (simplifies to `X == 0`); `P3: X ≥ 0 ∧ X != 0` (simplifies to `X > 0`). The three paths cover all `int` values without overlapping.

### Exercise 3. Unreachable Branch

```java
static boolean unreachable(int n) {
    if (n >= 10) {
        if (n < 5) return true;
    }
    return false;
}
```

**Question:** What is the solver query to reach `return true` and what is the result?

**Answer:** `N ≥ 10 ∧ N < 5`, which is `UNSAT` for Java `int`. No input can reach `return true` if `n` does not change between the two conditions.

### Exercise 4. Witness Causing NPE

```java
static int broken(String text, boolean reset) {
    if (text == null) return 0;
    if (reset) text = null;
    return text.length();
}
```

**Question:** Find an input that causes NPE and write `Φ` for that path.

**Answer:** `text = "hi", reset = true`. `Φ = (R != null) ∧ (C == true)`; after assigning `text = null`, the receiver at the call is `null`. This is a feasible path.

### Exercise 5. Path Count and Exploration Limits

A function has 8 independent `if` branches, each of which can be true or false.

**Question:** What is the maximum number of decision combinations? If an engine stops after exploring 20 paths and finds no bugs, does that prove the function is safe?

**Answer:** There can be `2^8 = 256` combinations. Exploring 20 paths does not prove the remaining 236 paths are safe. One must know the coverage level, whether branches were eliminated via `UNSAT`, and the soundness of the model.

### Exercise 6. Overflow Breaking Symbolic Conclusions

```java
static boolean increasing(int x) {
    return x + 1 > x;
}
```

**Question:** Does using unbounded mathematical integers yield a valid conclusion for all Java `int` values? What input is a counterexample?

**Answer:** No. `x = Integer.MAX_VALUE` causes `x+1` to overflow to `Integer.MIN_VALUE`, returning `false`. The solver must consider 32-bit bitvectors or conditions that exclude overflow.

### Exercise 7. Aliasing and Heap State

```java
static int read(Box a, Box b) {
    a.value = 1;
    b.value = 2;
    return a.value;
}
```

**Question:** Assuming `a` and `b` are non-null, which constraints distinguish the two return values?

**Answer:** `a == b` leads to value `2`; `a != b` leads to value `1`. Tracking only local variables without representing the heap and aliasing is insufficient.

## 13. Key Points to Remember

1. **Symbolic state** includes program location, mapping from variables to symbolic expressions, path condition, and potentially the heap, call stack, and exception state.
2. **Path condition** is the accumulation of constraints along chosen branches; when forking an `if` branch, the two sides receive `Φ∧cond` and `Φ∧¬cond`.
3. **Solvers** check `SAT/UNSAT/UNKNOWN`. `UNSAT` prunes a path in the model; `SAT` can yield a witness, though this still depends on the model and contracts.
4. **Assignments** update the symbolic environment, without necessarily changing `Φ`; **branches** typically add constraints.
5. **Path explosion** makes exploring all paths infeasible in large programs; bounding, state merging, summaries, or combining with abstract interpretation all involve trade-offs.
6. **Java is not unbounded mathematical integers**: overflow, exceptions, heap/aliasing, libraries, and short-circuiting can alter paths and values.
7. When reading warnings, trace **input → expression → path condition → error query** before concluding whether it is a real bug or a false positive.

**Conclusion:** Symbolic state explains **what the program currently knows** about values; path condition explains **which inputs can reach the current code point**. Together with a solver and a sufficiently accurate model of Java semantics, these two components allow static analysis to go beyond syntactic pattern matching to find error paths with witnesses. However, applying them effectively in the IDE, build, and CI always requires balancing coverage, constraint-solving cost, and model trustworthiness.
