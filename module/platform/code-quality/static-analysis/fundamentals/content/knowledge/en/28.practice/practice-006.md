# Writing Path Conditions and Checking a Counterexample

## Practice Objectives

In this lesson, you will go from a branching Java snippet to a runnable counterexample. Upon completion, you will be able to:

- Read a control-flow graph (CFG) and identify the path leading to the statement under inspection.
- Write a **path condition** by combining branch conditions, negated conditions, and input constraints.
- Update symbolic state when variables are reassigned, when arithmetic occurs, and when method calls return.
- Negate an invariant property to search for a violating path.
- Distinguish **feasible**, **infeasible**, and **unknown** paths.
- Find an input model satisfying the path condition while violating the property, then verify that model in Java.
- Recognize when integer arithmetic, aliasing, exceptions, or environment assumptions alter semantics.
- Fix the bug and add a regression test preserving the counterexample.

This lesson belongs to the **Comprehensive Practice** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module covers static analysis of Java source code and bytecode, from control flow, data flow, and abstract interpretation to bug detection and security risks, while building skills in reading warnings, spotting false positives, and integrating tools into builds, IDEs, and CI.

> **Lesson Goal:** Do not stop at "there seems to be a bug". Document the **path**, **path condition**, **violated property**, **concrete input values**, and **reproducible evidence**. That constitutes a checkable counterexample.

## 1. The Problem: Percentage Can Be Negative Despite Valid Inputs

Consider a Java function computing the percentage of completed work:

```java
public final class Progress {
    public static int percentage(int completed, int total) {
        if (total <= 0) {
            return 0;
        }

        if (completed < 0 || completed > total) {
            throw new IllegalArgumentException("Invalid progress");
        }

        return completed * 100 / total;
    }
}
```

The author already checked:

- `total` must be greater than 0.
- `completed` must lie between 0 and `total`.

Hence, a reader might expect the result to lie between **0 and 100**. We express the property to guarantee:

\[
0 \le percentage(completed,total) \le 100
\]

However, input validation alone does not prove the calculation cannot overflow. In Java, multiplying two `int` values uses `int` arithmetic; if the mathematical product falls outside the representable range, the value wraps under 32-bit arithmetic.

An input can satisfy all input checks while the multiplication still overflows. The task is to find such an input using a path condition.

## 2. From Java Statements to a Control-Flow Graph

A CFG represents basic blocks and control edges between them. For the function above, we can simplify it to:

```text
             [Entry]
                |
                v
          [total <= 0 ?]
             /       \
          true       false
           |           |
           v           v
      [return 0] [completed < 0
                   || completed > total ?]
                     /          \
                  true          false
                   |              |
                   v              v
              [throw]       [multiply/divide]
                                  |
                                  v
                               [return]
```

There are three main control paths:

1. `total <= 0`: returns 0.
2. `total > 0` and the second input condition is true: throws an exception.
3. `total > 0` and the second input condition is false: performs multiply/divide and returns.

If we want to verify the property of the normal return value, the third path is the one to focus on. The other two paths do not execute the calculation in question.

### Basic Blocks and Branch Edges

- **Basic block**: a sequence of instructions with one entry and one exit, with no internal branches.
- **Edge**: a control transition from one block to the next.
- **Branch condition**: an expression deciding which edge is taken.
- **Path**: a sequence of edges from entry to a point in the program.

CFGs usually do not contain full variable values. To know which paths can execute, an analyzer must combine the CFG with **symbolic state** and **path conditions**.

## 3. What Is a Path Condition?

A path condition (PC) is a logical formula describing the input conditions that must hold for a specific path to execute.

For the normal return path in our example:

1. We do not enter the `total <= 0` branch, so we need `total > 0`.
2. We do not enter the exception branch, so `completed < 0 OR completed > total` must be false.

Negation of OR:

\[
\neg(A \lor B) = \neg A \land \neg B
\]

Therefore:

\[
\begin{aligned}
PC_{return} &=
 \neg(total \le 0) \\
 &\land \neg(completed < 0 \lor completed > total) \\
 &= total > 0 \\
 &\land completed \ge 0 \\
 &\land completed \le total
\end{aligned}
\]

This is the **path condition**, not proof that the return value is right. It only describes the input domain reaching the percentage calculation statement.

### Rules for Combining Conditions

| Construct | Condition on the chosen branch |
|---|---|
| `if (c)` entering `then` | `PC AND c` |
| `if (c)` entering `else` | `PC AND NOT c` |
| `if (a && b)` entering `then` | `PC AND a AND b` |
| `if (a || b)` entering `then` | `PC AND (a OR b)` |
| Early return | Conditions traversed before `return` |
| Throwing exception | PC of the path reaching `throw` |
| `else if (b)` after `if (a)` | `PC AND NOT a AND b` |

The condition of a path is the conjunction (AND) of all selected branches. Each time an `else` branch is taken, we conjoin the negation of that branch expression.

## 4. Writing the Path Condition Step by Step

We use the symbols:

- `c`: value of `completed` at function entry.
- `t`: value of `total` at function entry.
- `PC0 = true`: before any branch, all inputs are permitted.

| Step | Statement / branch | Added condition | Path condition |
|---|---|---|---|
| 0 | Entry | None | `true` |
| 1 | `if (total <= 0)` take false | `t > 0` | `t > 0` |
| 2 | `if (completed < 0 OR completed > total)` take false | `c >= 0 AND c <= t` | `t > 0 AND c >= 0 AND c <= t` |
| 3 | Compute `c * 100 / t` | No new branch | PC unchanged |
| 4 | Return | No new branch | `t > 0 AND 0 <= c <= t` |

We can write concisely:

\[
PC = t > 0 \land 0 \le c \land c \le t
\]

### Checking Whether Conditions Contradict

For instance, if a path simultaneously requires:

\[
t > 0 \land t \le 0
\]

then that path cannot happen. The solver returns UNSAT for that path condition.

By contrast, `t > 0 AND 0 <= c <= t` has many solutions, so this PC alone is feasible. Yet **feasible does not mean buggy**. We still must conjoin it with the negation of the property.

## 5. From the Property to Guarantee to the Bug-Finding Condition

We want to verify:

\[
P(c,t): 0 \le result \le 100
\]

One way to find a counterexample is to find an input satisfying:

\[
PC \land \neg P(c,t)
\]

Because:

\[
\neg(0 \le result \le 100)
\equiv result < 0 \lor result > 100
\]

The bug-finding condition becomes:

\[
\boxed{
PC \land (result < 0 \lor result > 100)
}
\]

If the solver finds a solution, that is a **candidate counterexample**. If the solver proves UNSAT in the chosen model, there is no counterexample in that model/scope. If the solver returns UNKNOWN or times out, we remain inconclusive.

### Do Not Forget the Definition of `result`

In the program:

```java
int result = completed * 100 / total;
```

The expression `completed * 100` is computed as `int`, and then dividing by `total` is also `int` integer division.

If we model `result` using unbounded mathematical integers, we inadvertently alter Java semantics and may miss the overflow. This is critical when translating code to SMT or symbolic execution.

## 6. Java Integers: Multiplication Wraps Around

A Java `int` is a 32-bit signed integer with range:

\[
-2^{31} \le x \le 2^{31}-1
\]

Maximum value:

\[
2^{31}-1 = 2,147,483,647
\]

Meanwhile, with:

- `completed = 30,000,000`
- `total = 50,000,000`

we get:

\[
completed \times 100 = 3,000,000,000
\]

This mathematical value exceeds `Integer.MAX_VALUE`. `int` multiplication in Java wraps into the 32-bit range:

\[
3,000,000,000 - 2^{32}
= -1,294,967,296
\]

Then:

\[
-1,294,967,296 / 50,000,000 = -25
\]

Java integer division truncates toward 0, so the result is `-25`.

The inputs still satisfy:

\[
50,000,000 > 0
\]

\[
0 \le 30,000,000 \le 50,000,000
\]

Yet the result `-25` violates the property `0 <= result <= 100`.

<badge color="success">Concrete Counterexample</badge>

```text
completed = 30_000_000
total     = 50_000_000
path      = total > 0
            AND completed >= 0
            AND completed <= total
result    = -25
violation = result < 0
```

This shows that correct input-boundary validation can still miss arithmetic defects in the function body.

## 7. Verifying the Counterexample in Java

Do not stop at the solver model. Run the concrete values on the actual implementation:

```java
public final class ProgressDemo {
    public static int percentage(int completed, int total) {
        if (total <= 0) {
            return 0;
        }
        if (completed < 0 || completed > total) {
            throw new IllegalArgumentException("Invalid progress");
        }
        return completed * 100 / total;
    }

    public static void main(String[] args) {
        int completed = 30_000_000;
        int total = 50_000_000;

        int result = percentage(completed, total);
        System.out.println(result);
    }
}
```

Expected output from the buggy implementation:

```text
-25
```

### Distinguishing a Witness from an Exploit

A counterexample proves that:

- There exist concrete inputs satisfying the path condition.
- The program executes along the stated path.
- The chosen property is violated.

It **does not by itself prove** that an external user can control those values in production. To conclude exploitability, you must inspect sources/trust boundaries, pre-call validation, authorization, and deployment context.

## 8. How Solvers Represent Signed Integers

SMT solvers typically have two different ways to model integers:

| Model | Semantics | Directly suitable for Java `int`? |
|---|---|---|
| Mathematical integer (`Int`) | No overflow, unbounded domain | No, if operations can overflow |
| 32-bit bit-vector (`BitVec 32`) | Arithmetic on exactly 32 bits | Better fit for Java `int` |

With bit-vectors, multiplication can be expressed with `bvmul`; signed comparisons use signed comparison ops; signed division uses signed division with matching semantics.

Illustrative **SMT-LIB example** for 32-bit variables:

```lisp
(declare-const completed (_ BitVec 32))
(declare-const total (_ BitVec 32))

; Select the normal return path.
(assert (bvsgt total #x00000000))
(assert (bvsge completed #x00000000))
(assert (bvsle completed total))

; result = completed * 100 / total under 32-bit arithmetic.
(define-fun result () (_ BitVec 32)
  (bvsdiv
    (bvmul completed #x00000064)
    total))

; Find counterexample: negative result or > 100 under signed order.
(assert
  (or
    (bvslt result #x00000000)
    (bvsgt result #x00000064)))

(check-sat)
(get-model)
```

This is an illustrative model, not a complete harness for all Java bytecode. Verify that the solver supports the right operators and division/overflow rules; also add conditions for exceptions, input types, and external calls.

### Why Can Using Mathematical Integers Be Wrong?

If we write `result = 100*c/t` over mathematical integers, with `0 <= c <= t` and `t > 0`, we get `0 <= result <= 100`. This model misses the overflow of `c * 100`.

This is a **false negative caused by an arithmetic model/abstraction mismatch**. An analyzer may deliberately use mathematical integers for certain analyses, but then it must preserve soundness or check overflow separately.

## 9. Symbolic State: How Does Path Condition Change When Variables Change?

The path condition describes conditions on the path; symbolic state describes the symbolic values of variables at the current point.

Example:

```java
int x = input;
if (x > 10) {
    x = x - 3;
}
if (x < 0) {
    report();
}
```

At start:

\[
state_0: x_0 = input
\]

Entering the first branch:

\[
PC_1: input > 10
\]

After the assignment:

\[
state_1: x_1 = input - 3
\]

To enter the second branch:

\[
PC_2: input > 10 \land input - 3 < 0
\]

This condition is equivalent to:

\[
input > 10 \land input < 3
\]

No value satisfies it, so the path calling `report()` is **infeasible**.

### Use Variable Versioning (SSA) to Avoid Confusion

When a variable is reassigned, you can assign versioned names:

- `x0`: initial value.
- `x1`: value after assignment.
- `x2`: value after next assignment.

This makes clear which value each constraint refers to. Many compiler/analyzer IRs use SSA form or an equivalent representation to simplify data flow.

## 10. Short-Circuiting: `&&` and `||` Create Multiple Small Paths

Java evaluates `&&` and `||` with short-circuiting:

- For `a && b`, if `a` is false then `b` is not evaluated.
- For `a || b`, if `a` is true then `b` is not evaluated.

Example:

```java
if (user != null && user.isActive()) {
    return user.name().trim();
}
```

The path into the `if` body has:

\[
PC = user \ne null \land user.isActive() = true
\]

However, that **does not prove** `user.name()` is non-null. If `name()` can return null, `trim()` can still throw `NullPointerException`.

A counterexample for NPE at `trim()` must satisfy:

\[
user \ne null
\land user.isActive()
\land user.name() = null
\]

The last condition is valid only if the contract/model of `name()` permits null. If the analyzer does not know the contract, the result may be may-flow or unknown.

### Writing the `else` Branch of Short-Circuit Operators

For `if (a && b)`:

- Then: `a AND b`.
- Else: `NOT a OR (a AND NOT b)`.

For `if (a || b)`:

- Then: `a OR (NOT a AND b)`.
- Else: `NOT a AND NOT b`.

When only logical truth matters and `b` has no side effects, these simplify to `a AND b`, `NOT a OR NOT b`, `a OR b`, `NOT a AND NOT b`. When `b` has side effects or throws exceptions, evaluation order must be preserved in the CFG.

## 11. `else if`, Early Return, and Exception Paths

Example:

```java
static String label(int score) {
    if (score < 0) {
        throw new IllegalArgumentException();
    } else if (score < 50) {
        return "LOW";
    } else if (score < 80) {
        return "MEDIUM";
    }
    return "HIGH";
}
```

Path condition for each outcome:

| Outcome | Path condition |
|---|---|
| Throw | `score < 0` |
| LOW | `score >= 0 AND score < 50` |
| MEDIUM | `score >= 0 AND score >= 50 AND score < 80` |
| HIGH | `score >= 0 AND score >= 50 AND score >= 80` |

Simplified:

- LOW: `0 <= score < 50`.
- MEDIUM: `50 <= score < 80`.
- HIGH: `score >= 80`.

If you need to prove the result is non-null, you must check return branches and exceptions according to the property under test. Do not ignore the `throw` branch if the property requires "no exceptions" rather than just "return value lies in range".

## 12. Loops: Path Conditions Can Grow Infinitely

For a loop:

```java
int i = 0;
while (i < limit) {
    i++;
}
```

A concrete execution can traverse the loop body 0, 1, 2, or more times. The path condition after `k` iterations has the form:

\[
limit > 0 \land \text{loop conditions held on previous steps}
\]

For loops without a clear bound, the number of paths can be infinite. Analyzers typically use bounded loop unrolling, invariants, abstract interpretation with join/widening, path/depth-bounded symbolic execution, or SMT solving combined with summaries/induction.

A result "no counterexample found within 2 unrolls" **does not prove** there is no counterexample after 3 iterations or for arbitrary iteration counts.

### Off-by-One Bug Example

```java
static int lastIndex(int size) {
    int i = 0;
    while (i <= size) {
        i++;
    }
    return i - 1;
}
```

If the goal is a valid index of an array of `size` elements, the valid range is `0` to `size - 1`. Yet when `size = 0`, the loop runs once and returns `0`, which is not a valid index. The input condition and invariant must clarify `size >= 0`, and the loop likely needs `i < size`.

## 13. Feasible and Infeasible Paths

A sequence of branches in a CFG can exist structurally yet be impossible for any input.

Example:

```java
if (x > 10) {
    if (x < 5) {
        dangerous();
    }
}
```

Path condition:

\[
PC = x > 10 \land x < 5
\]

The PC is contradictory, so the path to `dangerous()` is infeasible.

### Three Solver Outcomes

| Result | Meaning | How to handle |
|---|---|---|
| **SAT** | At least one model satisfies constraints | Verify witness and semantics |
| **UNSAT** | No model in the encoding used | Path is infeasible in the model |
| **UNKNOWN/TIMEOUT** | Solver could not decide | Keep state undetermined; do not treat as safe |

UNSAT has meaning only with respect to **the encoded constraints and semantics**. If the model omits aliasing, reflection, environment, or overflow, the conclusion does not automatically extend to the entire real program.

## 14. From Symbolic Counterexample to Concrete Witness

A symbolic execution engine can keep input variables as symbols:

```text
completed = c
total = t

PC:
  t > 0
  c >= 0
  c <= t

Bad property:
  result < 0 OR result > 100
```

Solver finds a model, e.g.:

```text
c = 30_000_000
t = 50_000_000
```

To turn a model into a trustworthy witness:

1. Check data types: both are Java `int`, not `long`.
2. Check branch conditions: `total > 0`, `completed >= 0`, `completed <= total`.
3. Evaluate every operation under Java semantics, including overflow.
4. Run the exact method with those inputs.
5. Compare output/exception against the stated property.
6. Record commit, JDK, command, and test.

If the model uses values impossible in the real environment (e.g., an input parser always bounds values to `0..1000`), add the environmental constraint and re-solve. If no such constraint exists in the specification, do not assume it exists.

## 15. Fixing the Bug and Proving the Counterexample Is Gone

For the percentage example, we can cast the multiplication to `long` before multiplying:

```java
public final class Progress {
    public static int percentage(int completed, int total) {
        if (total <= 0) {
            return 0;
        }
        if (completed < 0 || completed > total) {
            throw new IllegalArgumentException("Invalid progress");
        }

        long scaled = (long) completed * 100L;
        return (int) (scaled / total);
    }
}
```

With `int` inputs, the maximum product has magnitude around `2.15 × 10^11`, smaller than `Long.MAX_VALUE`. Since `0 <= completed <= total` and `total > 0`, the quotient lies in `0..100`, so casting back to `int` is safe.

Another option is checked multiplication:

```java
long scaled = Math.multiplyExact((long) completed, 100L);
return (int) (scaled / total);
```

Here `Math.multiplyExact` is unnecessary for an `int` range widened to `long`, yet useful when inputs are `long` and multiplication can overflow.

If both inputs are `long`, casting to `long` does not solve all cases. You can use `Math.multiplyExact`, check bounds before multiplying, or use `BigInteger` depending on requirements.

### Re-checking the Path Condition After the Fix

The input path condition is unchanged:

\[
PC = total > 0 \land 0 \le completed \le total
\]

Yet the result expression is now:

\[
result =
 (long(completed) \times 100L) / total
\]

Within `PC`:

\[
0 \le completed \times 100 \le total \times 100
\]

Because `completed` is `int` and widened to `long` before multiplying, the product does not overflow `long`. Integer division with `total > 0` yields a result from 0 to 100.

The counterexample condition:

\[
PC \land (result < 0 \lor result > 100)
\]

no longer has a solution in the modeled data-type semantics. Afterward, regression tests and verification against real input types are still needed.

## 16. Writing a Regression Test Preserving the Counterexample

A JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

final class ProgressTest {
    @Test
    void percentageDoesNotOverflowForLargeValidInputs() {
        assertEquals(
                60,
                Progress.percentage(30_000_000, 50_000_000));
    }

    @Test
    void percentageAcceptsBoundaryValues() {
        assertEquals(0, Progress.percentage(0, 100));
        assertEquals(100, Progress.percentage(100, 100));
    }

    @Test
    void nonPositiveTotalReturnsZero() {
        assertEquals(0, Progress.percentage(0, 0));
        assertEquals(0, Progress.percentage(10, -1));
    }

    @Test
    void rejectsCompletedOutsideRange() {
        assertThrows(
                IllegalArgumentException.class,
                () -> Progress.percentage(-1, 10));
        assertThrows(
                IllegalArgumentException.class,
                () -> Progress.percentage(11, 10));
    }
}
```

The most important test is the concrete input supplied by the counterexample. Boundary tests preserve behavior of other branches so fixing overflow does not inadvertently break validation.

### Property-Based Testing

For the input domain:

\[
total > 0 \land 0 \le completed \le total
\]

the expected property:

\[
0 \le percentage(completed,total) \le 100
\]

Property-based testing can generate many `completed/total` pairs, including large values near `Integer.MAX_VALUE`. Property tests add input breadth; they do not replace saving the discovered witness.

## 17. Writing Path Conditions with Method Calls

Example:

```java
static boolean allowed(User user) {
    return user != null && user.isEnabled();
}

static String displayName(User user) {
    if (allowed(user)) {
        return user.getName().trim();
    }
    return "unknown";
}
```

If the analyzer has the body of `allowed`, it can inline or build a summary:

\[
allowed(user) = (user \ne null) \land user.isEnabled()
\]

The path entering `trim()` has:

\[
PC = user \ne null \land user.isEnabled()
\]

Yet we still need the condition:

\[
user.getName() \ne null
\]

to avoid NPE at `trim()`.

Without the body/summary of `allowed`, the analyzer might only know a boolean result unlinked from `user != null`. The path could then be over-approximated. Proper models/contracts increase precision.

### Interprocedural Summary

A method summary can describe:

- Preconditions before the call.
- Postconditions after return.
- Return value and its relationship to parameters.
- Side effects on fields/heap.
- Exceptions that may be thrown.

A wrong or stale summary can leave a path condition missing constraints or adding spurious ones. When investigating, verify that the summary matches the method body and dependency revision.

## 18. Aliasing and Heap State: Two Variables Can Point to the Same Object

Example:

```java
final class Box {
    String value;
}

static int length(Box first, Box second) {
    first.value = "ready";
    if (second.value == null) {
        return 0;
    }
    return second.value.length();
}
```

If `first` and `second` alias the same object, assigning `first.value = "ready"` affects `second.value`. If they do not alias, `second.value` may still be null.

The path condition for `second.value == null` depends on:

- Whether `first == second`.
- Heap state before/after the assignment.
- Initial value of `second.value`.

An analyzer that ignores aliasing can fabricate infeasible paths or miss real ones. When writing PCs for the heap, record **object identity and field state**, not just variable names.

## 19. Environmental Conditions and Input Validation

Example:

```java
int port = Integer.parseInt(config.get("port"));
if (port < 1 || port > 65535) {
    throw new IllegalArgumentException();
}
connect(port);
```

The path reaching `connect(port)` has:

\[
1 \le port \le 65535
\]

However, if `config.get("port")` can be null or an unparseable string, there are exception paths before the check branch.

If `config` is guaranteed by an external schema, that is an **environment assumption**. To eliminate the exception path, the analyzer needs a model/contract or evidence of validation in callers.

Do not add constraints like "`port` is always valid" merely because operational docs say so if the analyzed code path neither enforces nor verifies that assumption.

## 20. From a Finding to a Good Counterexample Report

A readable, reproducible report should contain:

| Field | Content |
|---|---|
| Rule/property | Property being violated |
| Entry point | Function/entry path |
| Source/input | Input variables and data sources |
| Path | Chosen branches |
| Path condition | Full logical formula |
| Symbolic state | Variable values at failure point |
| Counterexample | Concrete value assignment |
| Semantics | Data types, overflow, null, exception, alias |
| Sink/failure point | Statement or expression causing the defect |
| Expected vs actual | Expected property and actual result |
| Reproduction | Test/command to re-run |
| Limits | Assumptions, models, and unchecked parts |

### Report Template

```text
Property:
  0 <= percentage(completed, total) <= 100

Path:
  total <= 0                         -> false
  completed < 0 OR completed > total -> false
  return completed * 100 / total

Path condition:
  total > 0
  completed >= 0
  completed <= total

Counterexample:
  completed = 30_000_000
  total = 50_000_000

Java int evaluation:
  completed * 100 = -1_294_967_296 after 32-bit wrap
  result = -25

Violation:
  result < 0

Reproduction:
  Progress.percentage(30_000_000, 50_000_000)
```

## 21. Common Mistakes When Writing Path Conditions by Hand

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Forgetting to negate the `else` branch | PC describes the wrong branch | Add `NOT condition` |
| Using OR instead of AND between sequential branches | Path must satisfy every branch traversed | Conjoin conditions with AND |
| Dropping short-circuit conditions | May evaluate an unexecuted expression | Preserve CFG order and evaluation guards |
| Not updating symbolic state after assignment | Uses stale variable value in later statements | Introduce new version or substitute expression |
| Omitting exception edges | Loses throw/NPE/arithmetic exception paths | Model exceptions per analysis goal |
| Treating every CFG path as feasible | Constraints may contradict | Check SAT/UNSAT |
| Using mathematical integers for Java `int` | Misses overflow | Use bit-vectors or check overflow separately |
| Ignoring aliasing | Heap state can be wrong | Track points-to/object identity |
| Treating UNKNOWN as UNSAT | Turns solver limits into false safety claims | Keep state undetermined |
| Trusting the model without re-running | Types or semantics may mismatch | Concrete validation via tests |

## 22. Practice Workflow Applicable to Other Findings

When receiving an analyzer warning:

1. **Lock down the property:** Null must not be dereferenced? Resource must be closed? Untrusted data must not reach sink?
2. **Choose starting point:** Entry point, source, or method containing the branch.
3. **Build minimal CFG:** Keep only blocks relevant to the error path.
4. **Write symbolic state:** Record input values and assignments.
5. **Assemble path condition:** Add each chosen branch condition.
6. **Model semantics:** Integer width, signedness, null, exceptions, aliasing, method summaries.
7. **Negate property:** Form the bug-hunting formula.
8. **Check feasibility:** Solver or logical reasoning.
9. **Extract witness:** Turn model into concrete inputs.
10. **Re-run:** Use a test or harness on the exact code revision.
11. **Classify:** True positive, false positive, incomplete/unknown, or out of scope.
12. **Fix and regression:** Add a test so the witness cannot reappear.

### Questions When No Witness Is Found

- Is the PC self-contradictory?
- Were exception/short-circuit branches omitted?
- Were wrong data types used?
- Is a source/sink or method summary missing?
- Is an environmental constraint overlooked?
- Did the solver return UNSAT or UNKNOWN/TIMEOUT?
- Does the analyzer have depth/path/context limits?

Failing to find a witness can indicate an FP, or it can stem from an incomplete model or inconclusive solver.

## 23. Practice Exercises

For each exercise, write:

1. The path to examine.
2. Path condition.
3. Property to guarantee.
4. Counterexample formula (`PC AND NOT property`).
5. If possible, a concrete witness or reason why it cannot be concluded yet.

### Exercise A — Single Branch

```java
static int absLike(int x) {
    if (x >= 0) {
        return x;
    }
    return -x;
}
```

Check property: result is always non-negative. Write the PC of the `else` branch and find a counterexample if one exists, considering Java `int`.

### Exercise B — Two Sequential Conditions

```java
static int read(int[] values, int index) {
    if (values == null) {
        return -1;
    }
    if (index < 0 || index > values.length) {
        return -1;
    }
    return values[index];
}
```

Write the PC reaching the array access. Identify the missing condition to prevent `ArrayIndexOutOfBoundsException`.

### Exercise C — Short-Circuiting

```java
if (user != null && user.getName() != null) {
    return user.getName().trim();
}
```

Write the PC of the `then` branch. Where can an NPE arise if `getName()` has side effects or returns different values across two calls?

### Exercise D — Contradictory Conditions

```java
if (x > 20) {
    if (x <= 20) {
        sink();
    }
}
```

Write the PC reaching `sink()` and classify SAT/UNSAT.

### Exercise E — Overflow

```java
static int scale(int value) {
    if (value >= 0 && value <= 50_000_000) {
        return value * 100;
    }
    throw new IllegalArgumentException();
}
```

Check property: result is non-negative. Find a valid value causing overflow.

### Exercise F — Division by Zero

```java
static int ratio(int numerator, int denominator) {
    if (denominator < 0) {
        return 0;
    }
    return numerator / denominator;
}
```

Write the PC reaching the division. What condition is missing to prevent `ArithmeticException`?

### Exercise G — Early Return

```java
static String category(int age) {
    if (age < 0) {
        return "INVALID";
    }
    if (age < 18) {
        return "MINOR";
    }
    return "ADULT";
}
```

Write the PCs for the three outcomes and check whether they overlap.

### Exercise H — Aliasing

```java
static String read(Box a, Box b) {
    a.value = "ok";
    if (b.value == null) {
        return "empty";
    }
    return b.value;
}
```

If `a == b`, is the `b.value == null` branch feasible after the assignment? If aliasing is unknown, what should the analyzer represent?

### Exercise I — Loop

```java
static int sum(int n) {
    int total = 0;
    for (int i = 0; i <= n; i++) {
        total += i;
    }
    return total;
}
```

State an appropriate invariant and an overflow risk for `total`. Why does unrolling only a few iterations not prove safety for all `n`?

### Exercise J — Counterexample and Ground Truth

A solver finds a model for a path condition, yet the test harness does not reproduce the finding. List at least five things to check before labeling it a false positive.

### Answers and Explanations

| Exercise | Answer |
|---|---|
| **A** | Else branch has `x < 0`. With `x = Integer.MIN_VALUE`, `-x` remains `Integer.MIN_VALUE` due to overflow, violating non-negativity. |
| **B** | PC to access: `values != null AND index >= 0 AND index <= values.length`. Missing `index < values.length`; when `index == length`, it goes out of bounds. |
| **C** | `then` PC per expression is `user != null AND getName() != null` on the first call. If `getName()` has side effects or is unstable, the second call may be null; store the result in a local and check once. |
| **D** | `x > 20 AND x <= 20`, contradictory hence UNSAT; the path to `sink()` is infeasible under standard integer semantics. |
| **E** | PC is `0 <= value <= 50_000_000`. `value = 30_000_000` makes the mathematical product 3 billion, exceeding `Integer.MAX_VALUE` and wrapping negative. |
| **F** | PC to division is `denominator >= 0`. Missing `denominator != 0`; when `denominator == 0`, it throws `ArithmeticException`. |
| **G** | INVALID: `age < 0`; MINOR: `age >= 0 AND age < 18`; ADULT: `age >= 0 AND age >= 18`. Domains are mutually exclusive and cover all `int` values. |
| **H** | If `a == b`, after assignment `b.value` is `"ok"`, so the null branch is infeasible. If aliasing is unknown, keep both possibilities: may-alias and no-alias, or use points-to abstraction. |
| **I** | Invariant: `i >= 0`, `total = 0 + 1 + ... + (i-1)` before the next check. Sum can overflow `int` for sufficiently large `n`. Finite unrolling does not cover all iteration counts. |
| **J** | Check exact commit/working tree, input types, build artifact, JDK, classpath, source/sink model, solver semantics, path constraints, environment, and whether the test harness executes the right method. Failure to reproduce in a model is insufficient to conclude FP. |

## 24. Checklist Before Submitting a Counterexample

Before reporting, verify:

- [ ] Property to guarantee is written clearly.
- [ ] Correct path in the CFG was selected.
- [ ] Each branch adds its condition in the right direction.
- [ ] Assignments and symbolic state are updated.
- [ ] Short-circuit and exception semantics are preserved.
- [ ] Java arithmetic types are modeled accurately, including overflow.
- [ ] Aliasing, heap, and method summaries are considered when relevant.
- [ ] Solver status is clearly SAT/UNSAT/UNKNOWN.
- [ ] Witness satisfies the entire path condition.
- [ ] Witness runs on the corresponding implementation.
- [ ] Expected and actual are compared against the property.
- [ ] Regression test preserves the witness.
- [ ] Assumptions and limitations are explicitly documented.

**Key Takeaway:** A compelling counterexample is a verifiable chain: **CFG → path condition → negated property → witness → re-execution → regression test**. The path must satisfy all chosen branches; the witness must obey exact Java semantics; and conclusions apply only within the verified model, input, and environment scope.
