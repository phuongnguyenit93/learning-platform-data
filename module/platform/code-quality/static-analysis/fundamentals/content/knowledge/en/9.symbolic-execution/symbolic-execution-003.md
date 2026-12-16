# Splitting State at Branches and Accumulating Constraints

## Learning Objectives

When running a Java method with a concrete input, the program takes one branch of each `if` statement at a time. **Symbolic execution** replaces unknown input values with symbols, then tracks **multiple feasible paths** and the conditions required to follow each branch. Whenever a branch is encountered, the analyzer can fork new states with **path constraints**. A constraint solver helps determine which paths can occur, which are contradictory, and which input values reproduce a bug.

In the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, this technique connects the control-flow graph (CFG), data flow, Java semantics, bug reasoning, and security. It also helps read warnings, distinguish real bugs from *false positives*, and understand why a Java rule in an IDE, build, or CI may consume significant resources.

After this lesson, you will be able to:

1. Describe a symbolic state and the roles of **symbolic expressions** and **path conditions**.
2. Split state across `if` branches, update constraints on true/false branches, and detect infeasible branches.
3. Trace a Java example from symbolic inputs to a **division-by-zero** warning, then find concrete inputs to reproduce it.
4. Distinguish **SAT**, **UNSAT**, **UNKNOWN**, or timeout query results; never equate an unresolved result with a safe path.
5. Explain the difference between **path splitting** and **state merging**, as well as limits imposed by loops, function calls, the heap, and Java integer semantics.
6. Use accumulated constraints to evaluate static analysis warnings with sound evidence.

## 1. What Does a Symbolic State Consist Of?

For a Java method, a simplified model of symbolic execution state can be written as:

```text
State = (pc, σ, PC)

pc : current statement or instruction location
σ  : environment mapping variables -> symbolic expressions
PC : path condition, the condition required to reach this location
```

In practice, tools may also track the heap, call stack, objects, exceptions, threads, library state, resource limits, and symbolic memory. We start with the three-component model to clarify the mechanism.

For example, for a method taking two parameters `int x` and `boolean enabled`:

```text
Inputs: x = X, enabled = E
σ = { x ↦ X, enabled ↦ E }
PC = true
```

`X` is a **symbolic value of Java type int**; `E` is a **symbolic value of type boolean**. `PC = true` means no conditions have yet been accumulated to restrict inputs. Upon encountering `if (x > 0)`, the analyzer can create:

```text
True branch:  PC_then = PC ∧ (X > 0)
False branch: PC_else = PC ∧ (X <= 0)
```

The two states may point to different subsequent lines. This does not mean a single real run executes both branches simultaneously; the analyzer is exploring different **possible runs**.

| Term | Meaning | Example |
| --- | --- | --- |
| **Symbolic input** | An unassigned input value | `X`, `E` |
| **Symbolic store** | Expressions of variables in terms of inputs | `sum ↦ X + 2` |
| **Path condition (PC)** | Conjunction of conditions from chosen branches | `E ∧ X > 5` |
| **Fork / split** | Generate states corresponding to the two outcomes of a condition | `PC ∧ g` and `PC ∧ ¬g` |
| **Constraint solving** | Check whether an input satisfies the PC and error condition | `X = 5` |
| **Path pruning** | Discard states whose PC is contradictory with no satisfying input | `X > 5 ∧ X = 5` |

## 2. Java Example: An Unreachable Branch and a Real Bug at a Boundary Value

Consider the following method. The branch inside `if (x > base)` is intentionally written to illustrate an **infeasible** path:

```java
public final class SymbolicScore {
    public static int score(int x, boolean premium) {
        int base = premium ? 5 : 10;

        if (x > base) {
            if (x == base) {
                return -1; // No input can reach this.
            }
            return 100 / (x - base);
        }

        return 100 / (base - x);
    }
}
```

There are two different issues to check:

- **Infeasible branch:** if `x > base` is already known, the subsequent condition `x == base` cannot be true.
- **Real division-by-zero bug:** the final branch allows `x == base` because the entry condition to that branch is `x <= base`; when equal, `base - x = 0`.

Static analysis needs to prove both facts accurately, instead of merely seeing division syntax and issuing a generic warning.

### 2.1. Starting with Symbols

Set:

```text
X : symbolic 32-bit signed int
P : symbolic boolean

σ₀ = { x ↦ X, premium ↦ P }
PC₀ = true
```

The expression `premium ? 5 : 10` can be represented by a tool using a selection function `ite(P, 5, 10)` (*if-then-else*), or split into two states. To clearly see the fork mechanism, we **choose splitting**:

| State after selection | Value of `base` in `σ` | `PC` |
| --- | --- | --- |
| `S₁` — premium | `base = 5` | `P` |
| `S₂` — standard | `base = 10` | `¬P` |

Each state represents an **input class**. Both are feasible because Java can receive `premium = true` or `premium = false`.

### 2.2. Splitting at Condition `x > base`

From `S₁`, when checking `X > 5`:

```text
S₁T: PC = P ∧ (X > 5)       // true branch
S₁F: PC = P ∧ (X <= 5)      // false branch
```

From `S₂`, when checking `X > 10`:

```text
S₂T: PC = ¬P ∧ (X > 10)
S₂F: PC = ¬P ∧ (X <= 10)
```

Thus, after two conditions, **four states** are under consideration. This illustrates how quickly the path count can grow when multiple conditions are explored.

Note: the `false` branch of `x > base` is `x <= base`, **which includes equality**. Changing `<=` to `<` in the reasoning would miss the division-by-zero bug at the boundary.

### 2.3. Nested Condition Becomes UNSAT

In `S₁T`, `X > 5` already holds. When symbolic execution enters `if (x == base)`, it splits further:

```text
S₁T_then:
    PC = P ∧ (X > 5) ∧ (X == 5)      // UNSAT

S₁T_else:
    PC = P ∧ (X > 5) ∧ (X != 5)      // SAT
```

Since a value cannot be both greater than 5 and equal to 5, the solver concludes **UNSAT** (*unsatisfiable*). The state at `return -1` is **pruned**, meaning it needs no further analysis.

Similarly for the standard branch:

```text
¬P ∧ (X > 10) ∧ (X == 10)           // UNSAT
```

This is an example showing that symbolic execution **does not merely follow CFG edges**; it also checks whether conditions along the entire path can be **simultaneously** true.

### 2.4. Querying for Division by Zero

On the two `x > base` branches, the denominator `x - base` is strictly greater than 0 and does not overflow because a small positive constant is subtracted from an `int` larger than that constant. Therefore, there is no division by zero on these paths.

On the `false` branch, the denominator is `base - x`. The analyzer checks for errors by testing **path condition AND denominator-equals-zero condition**.

For premium:

```text
PC = P ∧ (X <= 5)
Bad = (5 - X == 0)

Query:
P ∧ (X <= 5) ∧ (5 - X == 0)

Result: SAT
Example model: P = true, X = 5
```

For standard users:

```text
PC = ¬P ∧ (X <= 10)
Bad = (10 - X == 0)

Query:
¬P ∧ (X <= 10) ∧ (10 - X == 0)

Result: SAT
Example model: P = false, X = 10
```

The two **SAT** results provide two pairs of inputs that can be tested directly:

```java
SymbolicScore.score(5, true);   // ArithmeticException: / by zero
SymbolicScore.score(10, false); // ArithmeticException: / by zero
```

We have found **feasible error paths**. This is stronger evidence than "the tool saw the denominator might be 0" because it can be reproduced with concrete inputs, assuming the code is compiled and executed exactly as shown.

## 3. Viewing the Whole Process on the CFG

```mermaid
flowchart TD
    E([Entry: X, P]) --> B{"premium?"}
    B -- "true; PC=P" --> P5["base=5"]
    B -- "false; PC=¬P" --> P10["base=10"]
    P5 --> C5{"X > 5?"}
    P10 --> C10{"X > 10?"}
    C5 -- "true" --> Q5{"X == 5?"}
    C10 -- "true" --> Q10{"X == 10?"}
    Q5 -- "true: UNSAT" --> U5["Prune"]
    Q10 -- "true: UNSAT" --> U10["Prune"]
    Q5 -- "false" --> A5["100 / (X - 5), denominator != 0"]
    Q10 -- "false" --> A10["100 / (X - 10), denominator != 0"]
    C5 -- "false: X <= 5" --> D5["100 / (5 - X)"]
    C10 -- "false: X <= 10" --> D10["100 / (10 - X)"]
    D5 --> V5{"X == 5?"}
    D10 --> V10{"X == 10?"}
    V5 -- "SAT" --> F5["Divide by 0: X=5"]
    V10 -- "SAT" --> F10["Divide by 0: X=10"]
    V5 -- "X < 5" --> N5["Return normally"]
    V10 -- "X < 10" --> N10["Return normally"]
    A5 --> N([Normal exit])
    A10 --> N
    N5 --> N
    N10 --> N
    F5 --> EX([Exceptional exit])
    F10 --> EX
```

This diagram illustrates both **program control edges** and **analysis queries at the division point**. The two nodes `X == 5?` / `X == 10?` after the division in the `false` branch are **error conditions added by the analyzer to check the denominator**, not actual `if` statements in the source code.

This distinguishes a **program CFG** from a **symbolic state graph**: a CFG may have one block, while the analyzer splits that block into multiple states carrying different `PC`s. The diagram combines both kinds of information for illustration.

### Summary Table of Paths

| Input condition | Denominator of actual division | Analysis result |
| --- | --- | --- |
| `P ∧ X > 5` | `X - 5 >= 1` | No division by 0 |
| `P ∧ X == 5` | `5 - X = 0` | **Real bug** |
| `P ∧ X < 5` | `5 - X != 0` | No division by 0 |
| `¬P ∧ X > 10` | `X - 10 >= 1` | No division by 0 |
| `¬P ∧ X == 10` | `10 - X = 0` | **Real bug** |
| `¬P ∧ X < 10` | `10 - X != 0` | No division by 0 |

In Java, `int` is 32 bits wide. For very small `X`, `5 - X` or `10 - X` can **overflow**, so one cannot assume the denominator is positive solely from `X < base`. Nevertheless, it is still **not equal to 0** when `X < base` within the `int` range in this example. The conclusion regarding **division by 0** remains valid; however, the quotient value can be affected by Java semantics.

## 4. How Does Constraint Accumulation Work?

Path conditions are formed by combining branch conditions along a path, typically in the form:

```text
PC₀ = true
PC₁ = PC₀ ∧ g₁
PC₂ = PC₁ ∧ ¬g₂
PC₃ = PC₂ ∧ g₃
...
```

For an `if (guard)` branch:

```text
fork(state, guard):
    trueState.PC  := state.PC ∧ guard
    falseState.PC := state.PC ∧ ¬guard
    keep states with feasible PC
```

**Updating on assignment:** When the program executes `y = x + 2`, the analyzer sets the symbolic expression of `y` to `X + 2` (with the appropriate Java type). Upon encountering `if (y == 4)`, the branch condition becomes equivalent to `X + 2 == 4`, assuming no other changes.

**Updating on reassignment:** The tool must distinguish the **old value** and the **new value**. An SSA-style versioning can be used:

```java
int y = x + 2;
y = y * 2;
if (y == 8) {
    // ...
}
```

One representation:

```text
y₁ = X + 2
y₂ = y₁ * 2
True branch: PC ∧ (y₂ == 8)
```

For normal non-overflowing inputs, the condition above suggests `X == 2`; with Java integers that can overflow, the results of multiplication and addition must be modeled as **32-bit bit-vectors**, so there can be **more solutions** than reasoning over mathematical integers suggests. One should let the solver solve under accurate Java semantics rather than arbitrarily simplifying with transformations over unbounded integers.

## 5. From Path Condition to SAT, UNSAT, and UNKNOWN

Many symbolic execution tools use an **SMT solver** (*Satisfiability Modulo Theories*) to solve conditions involving booleans, arithmetic, bit-vectors, arrays, and supported structures.

| Result | Accurate meaning | Appropriate action |
| --- | --- | --- |
| **SAT** | An assignment exists satisfying the formula **under the declared model** | Extract a solution (*model*), convert to input, and reproduce/verify |
| **UNSAT** | No assignment satisfies the formula **under the declared model** | Prune the infeasible path |
| **UNKNOWN** | Solver could not confirm SAT or UNSAT, e.g., due to theory or resource limits | Preserve uncertainty; do not claim safety |
| **Timeout / canceled** | No reliable conclusion for the query | Record the limit, try another configuration, or inspect manually |

Example queries:

```text
X > 5 ∧ X == 5                => UNSAT
X <= 5 ∧ 5-X == 0            => SAT, one solution X=5
X >= 6 ∧ X <= 10             => SAT, e.g. X=6
X > 5 ∧ X < 5                => UNSAT
```

**Do not confuse SAT with "a bug occurred in production."** SAT only proves that **the tool's model** has an input satisfying the formula. For Java code with no external dependencies like `SymbolicScore`, we can call it directly with the solution to verify. For programs using databases, networks, reflection, native code, or complex environments, the solution may rely on unrealized assumptions.

### 5.1. Simulating a Solver Query

You do not need to know SMT-LIB syntax to understand queries. The equivalent reasoning is:

```text
Path to sink:            P == true and X <= 5
Error condition at sink: 5 - X == 0

Ask: is there any pair (P, X) satisfying both simultaneously?
Answer: yes, (true, 5).
```

If a tool outputs a condition chain (*path trace*), check every constraint from start to sink. Many false alarms stem from failing to preserve a relationship established in an earlier branch.

## 6. Short-Circuit Branch Evaluation in Java

Java evaluates `&&` and `||` with **short-circuiting** from left to right. The analyzer must respect this, especially when the right-hand expression performs a dereference or a call with side effects.

Example:

```java
static int lengthWhenEnabled(String text, boolean enabled) {
    if (enabled && text != null) {
        return text.length();
    }
    return 0;
}
```

Let `E` be a symbolic boolean and `S` be a symbolic reference:

| Path | Accumulated constraints | Behavior |
| --- | --- | --- |
| `E == false` | `¬E` | Does not evaluate `text != null`, returns 0 |
| `E == true`, `S == null` | `E ∧ (S == null)` | Returns 0 |
| `E == true`, `S != null` | `E ∧ (S != null)` | Calls `length()` |

On the path reaching `text.length()`, the constraint `S != null` is already present. If an analyzer reports `Possible NullPointerException` solely because the variable can be null at method entry without retaining the constraint from `if`, the warning may be a false positive. Check reassignments or side effects along the actual path before concluding.

With `a || b`, the right-hand side is evaluated only if `a` is false. With `condition ? left : right`, only one branch expression is executed, even if a tool represents the result via `ite` without creating two separate states at every step.

## 7. How Does State Splitting Differ from State Merging?

**Path-based symbolic execution** typically keeps separate `(pc, σ, PC)` tuples for branches. This preserves correlations between conditions and values.

**Abstract interpretation** may merge (*join*) states at the same CFG point to reduce cost. A practical system may combine both, using **state merging** or **if-then-else expressions** to avoid multiplying paths.

Example:

```java
int y;
if (flag) {
    y = 1;
} else {
    y = 2;
}
if (flag && y == 2) {
    throw new AssertionError("unreachable");
}
```

| Representation | Information at join point | Can it prove the error branch infeasible? |
| --- | --- | --- |
| Two separate states | `F ∧ y=1` or `¬F ∧ y=2` | **Yes**, if conditions are kept accurately enough |
| Merging using conditional expression | `y = ite(F,1,2)` | **Yes**, if the solver handles the relation between `F` and `y` |
| Independent interval domain | `F` unknown, `y∈[1,2]` | **Possibly not**, because the correlation between `F` and `y` is lost |

With an independent interval domain, a spurious state `(F=true, y=2)` can appear after the join. It may lead to a false warning at `throw`, whereas a symbolic model preserving correlation recognizes that `F ∧ ite(F,1,2)=2` is UNSAT.

Not every symbolic analysis keeps all paths separate forever. **Controlled merging** is an important technique to reduce cost; its effectiveness and precision depend on formula representation, the solver, and the analysis budget.

## 8. Why Can the Number of States Explode?

With `n` independent boolean branches, where each branch is feasible and not merged, the number of path combinations can reach `2^n`. For example, 10 independent conditions can generate 1,024 paths; 20 conditions can generate 1,048,576 paths.

```java
static int manyChoices(
        boolean a, boolean b, boolean c, boolean d) {
    int count = 0;
    if (a) count++;
    if (b) count++;
    if (c) count++;
    if (d) count++;
    return count;
}
```

Four independent conditions have 16 boolean input combinations. The path count **does not necessarily** equal `2^n` if conditions depend on one another or some paths are pruned; loops and recursion can make the path count very large, or even unbounded if no bound is imposed.

Common management techniques:

- **Solver pruning:** immediately drop paths with contradictory `PC`; e.g., `X > 5 ∧ X == 5`.
- **State merging:** merge two branches and retain conditional expressions when appropriate.
- **Path depth / loop / recursion bounds:** reduce cost, though bugs beyond the bound may be missed.
- **Path prioritization:** prioritize paths near sinks, uncovered paths, or error-prone paths.
- **Summaries and library models:** avoid re-expanding entire method bodies during interprocedural analysis.
- **Concolic execution:** combine concrete input runs with collecting and negating path conditions to discover other paths.

A tool returning a clean report after hitting a path limit **does not prove there are no remaining bugs**. One must know the analyzed boundary and which states went unexplored.

## 9. Java Peculiarities That Must Be Respected When Accumulating Constraints

### 9.1. `int`, `long`, and Bit-Vector Operations

Java `int` is 32-bit signed, `long` is 64-bit signed. Addition/subtraction/multiplication can **wrap around**. Integer division truncates toward 0; integer division by 0 throws `ArithmeticException`. If a tool interprets `int` as unbounded mathematical integers, some SAT/UNSAT queries can be wrong.

Example:

```java
static boolean overflowCase(int x) {
    return x + 1 < x;
}
```

With Java `int`:

```text
X = Integer.MAX_VALUE
X + 1 = Integer.MIN_VALUE
X + 1 < X  is true
```

If `X` is treated as an unbounded mathematical integer, `X + 1 < X` would be deemed UNSAT, missing a real path. Hence, representations and solvers must use **Java-type-accurate semantics** for rules that need to evaluate overflow.

### 9.2. Null, Object References, and the Heap

When a condition is `if (obj != null)`, the true branch state receives `obj ≠ null`. If `obj.field` is accessed next, the analysis must also model the object and that field. Two references can point to **the same object**, causing a write via one variable to change the value read via the other (*aliasing*).

Example:

```java
static int readAfterUpdate(Box first, Box second) {
    first.value = 7;
    return second.value;
}

static final class Box {
    int value;
}
```

If `first` and `second` point to the same non-null object, the result is 7; if different objects, the result depends on `second.value`. If either reference is null, the access can throw `NullPointerException`. Symbolic execution aiming for accurate reasoning must consider alias constraints, heap state, and exception paths.

### 9.3. Arrays, Indices, and Exceptions

For `values[i]`, a tool may need to split paths:

```text
values == null                 -> NullPointerException
values != null ∧ i < 0         -> ArrayIndexOutOfBoundsException
values != null ∧ i >= length  -> ArrayIndexOutOfBoundsException
values != null ∧ 0 <= i < length -> read element
```

These constraints apply only if the corresponding expression is actually executed. With short-circuit conditions, one side may be skipped. In code with state mutations, Java's evaluation order also needs to be modeled.

### 9.4. Function Calls, Frameworks, and Environment

Upon encountering a call, a tool may **step into the called method** (interprocedural symbolic execution), use a summary/contract, or treat the result as a fresh symbol. Overly broad models can cause false alarms; ignoring real side effects of a function can miss bugs.

Reflection, dynamic dispatch, dependency injection, I/O, databases, native methods, concurrency, and complex strings/regexes are sources of difficulty. A SAT result for a model missing environmental constraints may not translate into a reproducible run. Therefore, one must know what the tool is assuming.

## 10. Reading Warnings: From Symbolic Path to Counterexample

Suppose a tool analyzing `SymbolicScore.score` reports:

```text
Rule: Possible division by zero
Method: score(int, boolean)
Sink: return 100 / (base - x)
Path:
  premium = true
  base = 5
  !(x > base)        i.e. x <= 5
  base - x = 0
Model: x = 5, premium = true
```

A reviewer can match **each constraint against each statement**:

1. `premium = true` leads to `base = 5`.
2. `x = 5` makes `x > base` false; the program enters the final branch.
3. `base - x = 0`; Java throws `ArithmeticException` on integer division by 0.
4. A reproducing test confirms the behavior of the corresponding build.

Conversely, if it reports that `return -1` can be executed, ask whether the tool retained `X > base` when checking `X == base`. The formula requiring both conditions to hold simultaneously is UNSAT in this program. Any warning about reaching that branch, if emitted, would be a false positive upon checking the code and assumptions.

### Distinguishing Three Types of Conclusions

| Conclusion | What evidence is required? | What not to infer |
| --- | --- | --- |
| Path is **feasible in the model** | SAT and a model satisfying `PC` | Already occurred in production |
| Path is **infeasible in the model** | UNSAT with an accurate model in the analyzed scope | All other error paths are infeasible |
| Inconclusive | UNKNOWN/timeout, exhausted bound, missing dependency | Path is safe or definitely buggy |

### Test Verifying Boundary Values

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class SymbolicScoreTest {
    @Test
    void boundaryInputsDivideByZero() {
        assertThrows(ArithmeticException.class,
                () -> SymbolicScore.score(5, true));
        assertThrows(ArithmeticException.class,
                () -> SymbolicScore.score(10, false));
    }

    @Test
    void nearbyInputsAreSafe() {
        assertEquals(100, SymbolicScore.score(6, true));
        assertEquals(100, SymbolicScore.score(4, true));
        assertEquals(100, SymbolicScore.score(11, false));
        assertEquals(100, SymbolicScore.score(9, false));
    }
}
```

These tests illustrate how to **turn a SAT model into reproducible cases**. They are not proof that an actual tool ran symbolic execution: in this lesson, queries and SAT/UNSAT results are **reasoned from the illustrative snippet**, while actual analyzer output depends on implementation, rules, and configuration.

## 11. One Bug Fix and Its Impact on Constraints

If the business contract requires accepting only `x` different from `base`, a boundary check can be added before dividing:

```java
public static int scoreChecked(int x, boolean premium) {
    int base = premium ? 5 : 10;
    if (x == base) {
        throw new IllegalArgumentException("x must differ from base");
    }
    if (x > base) {
        return 100 / (x - base);
    }
    return 100 / (base - x);
}
```

Paths to the division now carry constraint `X != base`. The query `PC ∧ denominator == 0` becomes UNSAT for each path executing division under the `int` semantics of the example. Analysis still needs to account for overflow when deriving **other** properties such as the exact sign and value of the denominator.

This is **an API contract choice**, because `x == base` now intentionally throws `IllegalArgumentException` instead of `ArithmeticException`. If business logic needs a default result or another formula, it must be fixed according to the corresponding business rules. One should not alter code merely to silence the tool.

## 12. Practical Workflow When Investigating Branches and Path Conditions

1. **Select the right code and artifact.** Identify the method, Git revision, JDK, source/bytecode, and dependencies the analyzer is inspecting.
2. **Mark branches on the CFG.** Include `if`, `switch`, ternary operators, `&&`/`||`, loops, `return`, and exception edges.
3. **Symbolize inputs.** Note Java types, value ranges, nullness, array lengths, and input contract assumptions.
4. **Track symbolic variables.** Each assignment creates a new expression or updates the store; keep track of old and new values upon reassignment.
5. **Split branches and update PC.** For condition `g`, consider `PC ∧ g` and `PC ∧ ¬g`; drop paths proven UNSAT.
6. **At the sink, set the error condition.** Division by 0: `denominator == 0`; null dereference: `reference == null`; bad index: `i < 0 ∨ i >= length`.
7. **Check SAT/UNSAT/UNKNOWN.** If SAT, extract the solution and reproduce. If UNSAT, check model assumptions before considering the path eliminated. If unresolved, explicitly note it as inconclusive.
8. **Evaluate limits.** Did it hit a loop bound, call depth limit, timeout, skipped library, concurrency, or state merging?
9. **Decide based on evidence.** Fix feasible bugs; if proven a false warning, record the contradicting condition and consider annotations/models/refactoring or justified suppression.
10. **Integrate into the development workflow.** Record rule ID, path trace, input model, build revision, analyzer version, and boundary tests in review/CI so others can verify.

In the IDE, tools often prioritize fast feedback; in build/CI or scheduled deep scans, more time budget can be allocated for depth and solver queries. The degree of symbolic execution support and ability to export path traces **depend on each tool, version, and rule**, rather than being a default feature of every Java static analyzer.

## 13. Common Misconceptions

| Misconception | Why is it wrong? | Accurate interpretation |
| --- | --- | --- |
| "Branch splitting means Java executes both branches." | A single run chooses one branch based on runtime conditions. | The analyzer explores different input classes. |
| "Simply having a CFG edge means the path is feasible." | Accumulated conditions may contradict each other. | Check `PC` via reasoning or a solver. |
| "SAT proves a bug already happened." | SAT is about the model and constraints. | Take the model, reproduce, and examine the environment. |
| "UNSAT for one branch means the whole method is safe." | Only a single formula was refuted. | Other branches and bug types must still be checked. |
| "Timeout equals UNSAT." | There is no proof of unsatisfiability. | Keep unknown status and report the limit. |
| "`int` behaves like mathematical integers." | Java `int` has 32-bit overflow. | Use bit-vectors / accurate Java semantics. |
| "No warnings means no bugs." | Tools may bound paths or lack models or rules. | A clean report is meaningful only within the analysis scope. |
| "Every analyzer keeps paths separate." | Many tools merge states to reduce cost. | Inspect the tool's path sensitivity and join/summary mechanism. |

## 14. Self-Check

**Question 1.** Given `PC = X >= 0` and branch `if (X < 0)`, what is the path condition of the true branch? Is it feasible?

**Answer:** `X >= 0 ∧ X < 0`, which is UNSAT. The false branch has `X >= 0 ∧ X >= 0` and is feasible.

**Question 2.** With `premium=true`, what condition leads to the final branch in `SymbolicScore.score`?

**Answer:** `P ∧ X <= 5` because `base=5` and `X > 5` must be false.

**Question 3.** Give concrete inputs that make `score` throw `ArithmeticException`.

**Answer:** `score(5, true)` or `score(10, false)`. They make `base-x=0` in the final branch.

**Question 4.** Why is `X > 5 ∧ X == 5` UNSAT? What does this indicate about `return -1`?

**Answer:** A number cannot be both greater than 5 and equal to 5. For the `base=5` branch, `return -1` is unreachable. Similar reasoning applies for `base=10`.

**Question 5.** If the solver returns UNKNOWN for an error condition, can the warning be treated as a false positive?

**Answer:** No. UNKNOWN means satisfiability could not be determined under the current budget/model; further analysis is needed or uncertainty must be retained.

**Question 6.** Why can analyzing Java's `x + 1 < x` not default to unbounded mathematical integers?

**Answer:** Java `int` is bounded to 32 bits; for `x=Integer.MAX_VALUE`, addition wraps around to `Integer.MIN_VALUE` and the comparison is true. An unbounded integer model would miss this path.

**Question 7.** Upon encountering `enabled && text != null`, if `enabled=false`, what constraint is accumulated and is the right-hand side evaluated?

**Answer:** The state adds `enabled=false`; `text != null` is not evaluated because `&&` short-circuits.

**Question 8.** Why can merging `(flag=true,y=1)` and `(flag=false,y=2)` into `y∈[1,2]` cause false warnings?

**Answer:** An independent interval model loses the correlation between `flag` and `y`. It may admit the spurious combination `flag=true,y=2`, whereas path-splitting analysis or `ite(flag,1,2)` preserves that correlation.

## Key Takeaways

- **Each branch adds a constraint** `PC ∧ guard` or `PC ∧ ¬guard`; unsatisfiable states are discarded when UNSAT is proven.
- **Symbolic expressions** track variable values in terms of initial inputs; assignments and calls can mutate state.
- **SAT on an error condition** yields a feasible input **in the model**; reproduce it on real Java. **UNSAT** eliminates that path, while **UNKNOWN/timeout** is inconclusive.
- **Path splitting preserves correlated conditions**, but can make state counts grow rapidly; state merging, pruning, and search bounds are engineering trade-offs.
- **To properly evaluate Java warnings**, one must examine the CFG, `int`/`long` semantics, null/heap, analysis limits, and execution conditions before deciding between a real bug and a false positive.
