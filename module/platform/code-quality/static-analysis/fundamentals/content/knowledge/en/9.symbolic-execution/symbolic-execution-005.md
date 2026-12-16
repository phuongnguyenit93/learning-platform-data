# Satisfiable, Unsatisfiable, or Unknown Results

## Learning Objectives

In **symbolic execution**, a tool does not need to immediately pick a concrete value for every input. Instead, it represents inputs using **symbolic variables**, traverses program branches, and accumulates constraints describing when a path can occur. These constraints are typically sent to a **SAT/SMT** solver to ask whether any input values satisfy them.

Three outcomes are particularly important:

- **Satisfiable — `SAT`**: there exists at least one value assignment making the constraints in the query true.
- **Unsatisfiable — `UNSAT`**: there exists no assignment satisfying all constraints of the query simultaneously.
- **Unknown — `UNKNOWN`**: the solver could not reach a SAT or UNSAT conclusion for that query.

After this lesson, you will be able to read these three outcomes in the proper **context of paths, properties, and Java semantic models**, without confusing `SAT` with "the program is correct" or `UNSAT` with "the entire application is bug-free." You will also know how to derive counterexamples, recognize model limits, and use results for testing and handling warnings in the IDE, build, and CI.

This lesson belongs to the **Symbolic Execution** chapter of the Java source code and bytecode static analysis module. The focus is on the meaning of constraint-solving outcomes; this is foundational knowledge for analyzing arithmetic errors, `null` references, security conditions, and other properties.

## 1. From an Execution Path to a Logic Formula

Consider the Java function:

```java
static int unitsPerBox(int units, int boxes) {
    if (boxes < 0) {
        throw new IllegalArgumentException("negative boxes");
    }
    return units / boxes;
}
```

The function compiles cleanly yet still risks division by 0. If run directly, a single input case such as `(units = 12, boxes = 3)` checks only one scenario. Symbolic execution sets:

```text
units = U
boxes = B
```

Here `U` and `B` are **symbolic** values carrying the Java `int` domain. The tool tracks two branches:

| Path | Path condition (denoted `PC`) | Behavior |
| --- | --- | --- |
| Exception-throwing branch | `B < 0` | Throws `IllegalArgumentException` |
| Branch continuing to division | `B >= 0` | Evaluates `U / B` |

To check for **division-by-0 risk** on the continuing branch, the tool must solve:

```text
PC ∧ error_condition
(B >= 0) ∧ (B == 0)
```

This query is **satisfiable** with `B = 0`. Thus, we found the input condition to reach division with denominator 0; `U` can be any `int` value.

What to remember is that **a SAT or UNSAT result always belongs to a specific formula**, not an absolute label attached to the entire method.

### 1.1. Components of a Symbolic State

A symbolic execution state typically carries:

- **Instruction location** (*program counter*): the statement or bytecode instruction about to be analyzed.
- **Symbolic environment**: mapping from variables/slots to constants, symbolic variables, or expressions like `B + 1`.
- **Path condition `PC`**: set of constraints that must hold together to follow the chosen branches.
- **Heap, array, and exception state**: model of objects and operations required for the property under inspection.

For example, if the code has `int adjusted = boxes + 1;`, the tool can store `adjusted = B + 1` instead of picking a concrete value. Upon encountering `if (adjusted == 0)`, it adds the corresponding condition for the true branch.

### 1.2. Path Tree

```mermaid
flowchart TD
    E["Entry: units = U, boxes = B"] --> C{"boxes < 0 ?"}
    C -->|"True: B < 0"| T["Throw IllegalArgumentException"]
    C -->|"False: B >= 0"| D{"Can B == 0 hold?"}
    D -->|"SAT"| W["Counterexample: B = 0"]
    D -->|"UNSAT"| S["No input causes division by 0 on this path"]
    D -->|"UNKNOWN"| U["Inconclusive; handle limits"]
```

The diagram shows the flow of **querying the solver**. With the current code, the query at node D receives SAT. After changing the guard to `boxes <= 0`, that exact query becomes UNSAT on the normal path.

## 2. What Is SAT: At Least One Model Satisfies the Constraints

A formula `Φ` is **SAT** when there exists an assignment to its variables such that `Φ` evaluates to true:

```text
SAT(Φ)  ⇔  there exists an assignment M: M satisfies Φ
```

The solver can typically return a **model**: values of variables, arrays, functions, or expressions sufficient to satisfy the constraints, depending on solver capabilities and configuration.

Examples:

```text
Φ = (x >= 0) ∧ (x < 5) ∧ (x == 3)
Result: SAT
One solution: x = 3
```

A query does not necessarily have only one solution:

```text
Φ = (x > 0) ∧ (x < 5)
Result: SAT
Integer solutions: x = 1, 2, 3, 4
```

The solver only needs to prove **at least one solution exists**; it is not required to enumerate every solution.

### 2.1. SAT of an Error Condition Can Yield a Counterexample

Returning to `unitsPerBox`: if we send `B >= 0 ∧ B == 0`, the solver finds `B = 0`. We can write a regression test to confirm the bug:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class BoxTest {
    @Test
    void zeroBoxesCausesArithmeticException() {
        assertThrows(ArithmeticException.class,
                () -> unitsPerBox(12, 0));
    }

    static int unitsPerBox(int units, int boxes) {
        if (boxes < 0) {
            throw new IllegalArgumentException("negative boxes");
        }
        return units / boxes;
    }
}
```

The test here **reproduces the bug of the initial version**, not the final expected behavior. After updating the guard to `boxes <= 0`, the test should be updated to expect behavior matching the contract, such as `IllegalArgumentException` for `boxes = 0`.

### 2.2. SAT Does Not Always Mean a Real Runtime Bug

Two statements must be distinguished:

1. **The encoded constraints are SAT**: a solution exists in the **logical model being solved**.
2. **The application has a real reproducible bug**: that solution corresponds to valid inputs, a feasible runtime path, and sufficiently accurate Java/library modeling.

If a model over-approximates too broadly, fails to handle aliasing, exceptions, string APIs, or environmental conditions accurately, the solver's solution may represent an **infeasible path** on a real JVM. In that case, the warning may be a *false positive*.

In the division-by-0 case just shown, `boxes = 0` is a real Java input and the path is very simple, so verification is straightforward. With multiple interprocedural calls or network data, the model must be evaluated more carefully.

### 2.3. SAT in Property Checking Can Be a Good or Bad Signal

If we ask `PC ∧ badCondition` and get SAT, there is a **potential violating path**. Yet if we ask `PC ∧ desiredCondition`, SAT only says there is **at least one path meeting the desired condition**; it does **not** prove all paths are good.

For instance, `x >= 0` is SAT, but that does not prove every `int` input is non-negative. **Read the query first, read the result second.**

## 3. What Is UNSAT: No Solution Satisfies All Constraints

A formula `Φ` is **UNSAT** when no assignment makes all constraints simultaneously true:

```text
UNSAT(Φ)  ⇔  there exists no M: M satisfies Φ
```

Example:

```text
Φ = (x > 10) ∧ (x < 5)
Result: UNSAT
```

No integer is both greater than 10 and less than 5.

### 3.1. Fixing the Guard and Proving No Division by 0 on the Normal Path

```java
static int unitsPerBox(int units, int boxes) {
    if (boxes <= 0) {
        throw new IllegalArgumentException("boxes must be positive");
    }
    return units / boxes;
}
```

The path to the division has condition `B > 0`. The query for division by 0 is:

```text
PC ∧ badCondition
(B > 0) ∧ (B == 0)
Result: UNSAT
```

Under Java integer semantics and the path assumptions above, we conclude: **no input reaches this division along normal control flow with `boxes == 0`**.

However, do not over-interpret:

- UNSAT only proves **no solution exists for the encoded formula**.
- It does not automatically prove **integer division yields business-correct results**, such as rounding rules, quantity limits, or access permissions.
- It does not prove the entire application is safe if other methods or paths **have not been analyzed**.
- If the model omits exceptions, libraries, or critical branches, the conclusion holds only **within that model's scope**.

### 3.2. UNSAT of One Path Does Not Mean UNSAT of the Whole Program

Suppose there are two branches, each leading to a division. The first path has `PC₁`, the second has `PC₂`. To look for **any** path causing division by 0, one must check:

```text
(PC₁ ∧ bad₁) ∨ (PC₂ ∧ bad₂)
```

Or solve each path separately and aggregate completely. If the first branch is UNSAT while the second is SAT, the program still has a buggy path.

**Concluding "no bugs of type X" is justified only when all relevant paths/states have been covered completely and soundly**, not after a single UNSAT query.

### 3.3. Verification Pattern: Finding a Counterexample to an Assertion

Let `P` be the condition to reach a check point and `Q` be the property that must hold there. The verification query is typically:

```text
P ∧ ¬Q
```

Interpretation:

| Result of `P ∧ ¬Q` | Valid meaning |
| --- | --- |
| **SAT** | A model state exists violating `Q`; check whether that solution can be reproduced on the program |
| **UNSAT** | No state violates `Q` within the **modeled** scope `P`; if coverage and semantics are sound, `Q` can be proven within that scope |
| **UNKNOWN** | Cannot yet conclude whether a violating state exists from this query |

This is the most important table when reading symbolic execution tools used for bug finding.

## 4. What Is UNKNOWN: The Solver Has Not Reached a Conclusion

**UNKNOWN** does not mean a formula is "half true, half false." In classical logic, a concrete formula either has a solution or does not. `UNKNOWN` is a **status of the solving process**: the solver or tool could not determine the answer given its capabilities, time budget, or supported theories.

Common causes:

- **Timeout** or running out of CPU/memory budget.
- **Unsupported or partially supported theory/operation**: e.g., the tool only handles part of string modeling, nonlinear real arithmetic, or external functions.
- **Heuristic/algorithmic limitations** on a hard class of formulas.
- **Excessive complexity** when constraints span many branches, loops, arrays, or objects.
- **Analysis limits in the enclosing tool**: sometimes the executor marks *incomplete*, *timeout*, or *unknown* because it cannot construct/traverse more paths, even though the solver returned SAT/UNSAT on submitted queries.

Note the last point carefully: **solver UNKNOWN** and **incomplete path coverage by the symbolic executor** are two distinct situations, even if a UI displays them similarly.

### 4.1. Hypothetical Example

```text
Query: very large constraints using a hard theory
Solver runs up to 2-second limit
Result: UNKNOWN (reason: timeout)
```

**Do not infer** that "no buggy input was found so there is no bug." The accurate status is "inconclusive."

A similar query might yield SAT or UNSAT if changing the solver, granting more budget, or building a more efficient model. Improving solving conditions **does not automatically guarantee** the result will change: some problem classes cannot be solved in general by a complete decision procedure.

### 4.2. How Should UNKNOWN Be Handled?

1. Inspect the **reason** if provided by the solver: timeout, unsupported operation, resource exhaustion, etc.
2. Confirm the query genuinely represents the property being checked.
3. Reduce scope: one method, shorter paths, justified input assumptions.
4. Consider increasing budget or switching to an appropriate strategy/solver.
5. If unsolvable, explicitly mark **unproven**; do not place that path in the "safe" group.
6. Supplement with tests, runtime observability, and code review proportional to risk, without describing them as an equivalent formal proof.

Some solvers permit retrieving partial information in certain UNKNOWN cases, yet **one must never assume `get-model` after UNKNOWN always returns a valid solution**.

## 5. SAT/UNSAT/UNKNOWN Are Query Results, Not Application-Wide Statuses

The following table summarizes common misconceptions:

| Statement | True or false? | Appropriate understanding |
| --- | --- | --- |
| "Solver returns SAT means the program is correct." | **False** | SAT only indicates the queried formula has a solution |
| "Solver returns SAT on an error condition means a runtime bug exists." | **Not necessarily** | Must verify the counterexample, scope, assumptions, and model fidelity |
| "Solver returns UNSAT on `PC ∧ bad` means the error cannot occur on that path." | **Conditionally true** | Under the encoded semantics, the error cannot occur on that path |
| "One UNSAT branch means the whole program is safe." | **False** | Other relevant branches/paths must be covered |
| "UNKNOWN means the program is unsafe." | **False** | Not enough information to conclude either safe or unsafe |
| "UNKNOWN means no bugs were found." | **Not a safety conclusion** | Could reflect insufficient resources, missing models, or incomplete analysis |
| "All executed queries were UNSAT, so the entire program is safe." | **Not necessarily** | Must prove the queries cover all behaviors that need checking |
| "A feasible SAT with a reproducing input is more valuable than a speculative warning." | **Often true when bug-hunting** | Enables creating regression tests and verifying fixes |

A quality report should state **query type, path, assumptions, result, and coverage status**, rather than printing only the three words SAT/UNSAT/UNKNOWN.

## 6. Step-by-Step Symbolic Path Calculation on Java

Consider the method:

```java
static int discountPerItem(int totalDiscount, int itemCount) {
    if (itemCount < 0) {
        throw new IllegalArgumentException("negative itemCount");
    }

    int adjustedCount = itemCount + 1;

    if (adjustedCount == 1) {
        return 0;
    }

    return totalDiscount / (adjustedCount - 1);
}
```

Set:

```text
totalDiscount = T
itemCount     = N
```

To focus on formulas, we treat Java `int` with accurate semantics for these expressions—specifically, addition and subtraction use 32-bit signed semantics. They must not be silently replaced by unbounded mathematical integers.

### 6.1. First Branch

```text
N < 0
```

If true, the method throws `IllegalArgumentException` before any division.

### 6.2. Path Continuing Past the Guard

```text
PC₁: N >= 0
adjustedCount = N + 1   (Java int operation)
```

For `N == Integer.MAX_VALUE`, `int` addition overflows, so `adjustedCount` becomes `Integer.MIN_VALUE`. This detail must be present in a bit-vector model.

### 6.3. Early Return Branch

```text
PC₂: N >= 0 ∧ (adjustedCount == 1)
```

With `N = 0`, `adjustedCount = 1` and the function returns 0. The query `PC₂ ∧ (N == 0)` is SAT.

### 6.4. Branch Reaching Division

```text
PC₃: N >= 0 ∧ (adjustedCount != 1)
denominator = adjustedCount - 1  (Java int operation)
bad: denominator == 0
```

Because addition and subtraction are inverses modulo 2³², `(N + 1) - 1 == N` on `int`; the condition `denominator == 0` forces `N == 0`. Yet `N == 0` makes `adjustedCount == 1` and enters the early-return branch, contradicting `PC₃`.

Therefore:

```text
PC₃ ∧ bad
= (N >= 0) ∧ (N + 1 != 1) ∧ ((N + 1) - 1 == 0)
= UNSAT under 32-bit bit-vector arithmetic
```

**Accurate conclusion:** there is no path from entry to **this division** with denominator 0 under the encoded control flow and semantics. This does not prove the total discount is distributed correctly per business requirements.

### 6.5. Illustrative Branch Tree

```mermaid
flowchart TD
    A["N is symbolic int"] --> B{"N < 0?"}
    B -->|"Yes"| E1["Exception: IllegalArgumentException"]
    B -->|"No"| C["adjusted = N + 1 (int)"]
    C --> D{"adjusted == 1?"}
    D -->|"Yes"| R0["return 0"]
    D -->|"No"| Q["Check adjusted - 1 == 0"]
    Q --> U["UNSAT on path to division"]
```

Testing a few cases by hand confirms intuition:

| `N` | `adjustedCount` | Branch | Does division occur with denominator 0? |
| --- | --- | --- | --- |
| -1 | Not computed | Throws exception immediately | No |
| 0 | 1 | Returns 0 | No |
| 1 | 2 | Divides by 1 | No |
| 5 | 6 | Divides by 5 | No |
| `Integer.MAX_VALUE` | `Integer.MIN_VALUE` due to `int` overflow | Divides by `Integer.MAX_VALUE` | No |

This example shows that **UNSAT can still hold even when overflow must be modeled**, yet the conclusion must derive from real Java semantics rather than algebraic manipulation on unbounded integers alone.

## 7. What Formulas Do SAT/SMT Solvers Typically Solve?

Classical **SAT** solves the satisfiability of propositional formulas. **SMT** (*Satisfiability Modulo Theories*) expands expressiveness with theories such as:

- **Bit-vectors**: fixed-width integers, suitable for modeling `int` and `long` at the bit level.
- **Integer/real arithmetic**: mathematical integers or reals, which must be chosen carefully when modeling Java.
- **Arrays**: describing array reads/writes logically.
- **Strings**, **uninterpreted functions**, and other data structures: capability and completeness depend on the solver.

For Java, choosing the right theory is critical. `int` is 32-bit signed, `long` is 64-bit signed; floating-point numbers follow IEEE 754 semantics with `NaN` and `Infinity`. Using unbounded integers to model an `int` expression can invalidate conclusions when overflow occurs.

### 7.1. SMT-LIB Example Illustrating SAT

The snippet below describes `boxes` as a 32-bit bit-vector, checking whether a non-negative value equal to 0 exists:

```lisp
(set-logic QF_BV)
(declare-const boxes (_ BitVec 32))
(assert (bvsge boxes (_ bv0 32)))
(assert (= boxes (_ bv0 32)))
(check-sat)
```

Expected result: **`sat`** with `boxes = 0`.

### 7.2. SMT-LIB Example Illustrating UNSAT

Change the condition to `boxes > 0`:

```lisp
(set-logic QF_BV)
(declare-const boxes (_ BitVec 32))
(assert (bvsgt boxes (_ bv0 32)))
(assert (= boxes (_ bv0 32)))
(check-sat)
```

Expected result: **`unsat`** because bit-vector `boxes` cannot simultaneously be greater than 0 and equal to 0.

Both snippets are **standalone query examples**. They illustrate logical solver outputs, and do not indicate that a solver was run or that any specific Java project was analyzed.

### 7.3. Models and Unsat Cores

When a query is SAT, solvers typically support retrieving a model if enabled and supported by the environment. A model can supply **candidate inputs for tests**.

When UNSAT, some solvers support an **unsat core**: a subset of labeled or designated constraints participating in the contradiction. This helps explain why a path is infeasible, though not every solver or configuration returns the same kind of proof.

With UNKNOWN, one must not automatically treat a tentative model or unsat core as solid proof, unless the tool provides specific documented guarantees.

## 8. Loops and Path Explosion: SAT/UNSAT Alone Does Not Mean Everything Is Done

Symbolic execution can **fork** two states upon encountering an `if`. With `n` independent conditions, the number of path combinations can reach `2^n`. Loops also create paths for varying iteration counts, so the number of cases to examine can become very large.

```java
static int sumUntil(int[] values, int stopAt) {
    int sum = 0;
    for (int i = 0; i < values.length; i++) {
        if (i == stopAt) {
            break;
        }
        sum += values[i];
    }
    return sum;
}
```

To analyze paths accurately, a tool may have to consider array size, stopping index, element values, iteration count, `int` overflow possibilities, and exception cases such as `values == null`.

### 8.1. Reasons Analysis Does Not Cover Everything

- Limits on loop **unroll** counts or recursion depth.
- Limits on path count, time, or memory.
- **Heap/aliasing** models too complex; array, string, or reflection data exceeding capabilities.
- Library calls or native methods not fully modeled.
- Analysis only considering certain entry points or narrow input assumptions.

Even when **every query sent** to the solver receives SAT/UNSAT, the symbolic executor may still **leave paths unexplored**. Therefore, always separate two fields:

1. **Query status:** SAT, UNSAT, or UNKNOWN.
2. **Analysis coverage status:** whether traversal finished completely within the stated scope/limits.

If unexplored paths could contain bugs, do not report "program proven completely safe."

### 8.2. Bounded Symbolic Execution

Some techniques examine at most `k` iterations or call depth. If every violation query within that bound is UNSAT, one can only conclude **no violations found within the explored scope up to bound k**, unless there is an additional proof that the bound already covers all relevant behaviors.

A SAT counterexample within bound k, once confirmed against real semantics, remains valid evidence of a bug. Conversely, the absence of counterexamples when capped by depth **is not proof** of the absence of bugs beyond the bound.

### 8.3. Combining Abstract Interpretation and Symbolic Execution

Abstract interpretation typically **merges** states using domains like intervals/nullness/taint. Symbolic execution usually keeps path conditions more explicit and asks a solver to check feasibility. The two techniques are not mutually exclusive: an analyzer can use value intervals to prune infeasible branches, use SMT on critical paths, and aggregate results across the CFG.

The trade-off is **precision, coverage, speed, and resource cost**; practical tools typically select a configuration suited to their goal rather than verifying all Java behaviors in full generality.

## 9. How to Read Warnings and Distinguish False Positives / False Negatives

A report may say "Possible division by zero," "Null dereference," "Potential SQL injection," or "Assertion violation." The SMT result is only part of the story.

| Situation | How should it be understood? | Action |
| --- | --- | --- |
| `PC ∧ bad` returns SAT with concrete input model | There is a **candidate counterexample** in the model | Reproduce on Java, check API/input domain, write regression test |
| `PC ∧ bad` returns UNSAT | No violating solution on the examined path and formula | Check coverage, assumptions, and model before making broader claims |
| Solver returns UNKNOWN | Query could not be resolved | Inspect reason, shrink scope or change strategy, record inconclusive status |
| A path is marked **unexplored** | That path was not fully checked | Do not infer from other paths' results that it is safe |
| SAT model does not reproduce on JVM | May be due to overly broad model, infeasible path, or different environment | Check assumptions, aliasing, overflow, libraries, missing constraints |
| No warning due to missing source/sink or rule | Tool may miss bugs | Check analysis configuration and add testing/review |

### 9.1. Security Example: Input Flowing to an SQL Sink

```java
String user = request.getParameter("user");
String sql = "SELECT id FROM accounts WHERE username='" + user + "'";
Statement st = connection.createStatement();
ResultSet rows = st.executeQuery(sql);
```

A security analyzer can trace untrusted input to an SQL execution command. If the tool encodes branch conditions and finds SAT for a source → sink path, that indicates a **feasible data path in the model**, without automatically proving every payload will succeed.

Appropriate mitigation is **parameterization**:

```java
String sql = "SELECT id FROM accounts WHERE username = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, user);
    try (ResultSet rows = ps.executeQuery()) {
        // Process results.
    }
}
```

Symbolic analysis does not replace properly defining **sources, sinks, sanitizers, library models, and security requirements**. A tool lacking models can produce results that look "clean" while still missing dangerous paths.

### 9.2. False Positives Are Not Necessarily Due to a Wrong Solver Answer

Solvers usually answer accurately for the **received formula** within the logic fragments they support and solve successfully. False alarms can arise because **the formula does not capture enough of the program's semantics**, e.g., the tool assumes a `null` value is possible even though a contract guarantees otherwise elsewhere. When investigating, distinguish encoding/modeling errors from solver algorithm failures.

### 9.3. False Negatives Are Not Necessarily Due to the Solver Missing SAT

If the symbolic executor **never generates a query** for a branch, the solver has no opportunity to detect a bug on that branch. Path bounds, library modeling, and analysis scope issues can cause false negatives even when the solver solves every submitted query accurately.

Do not judge the quality of an analysis system solely from the three labels SAT/UNSAT/UNKNOWN while ignoring **how formulas are generated and the level of coverage**.

## 10. Integrating into Java Workflows: IDE, Build, CI, and Testing

Not every Java linter/analyzer runs SMT or symbolic execution. For example, a Checkstyle style rule may inspect only the AST; other tools use CFG, data flow, or symbolic-execution-style components. Choose the right tool based on **property type** and documented capabilities, not on the assumption that "every static analyzer has a solver."

### 10.1. Workflow Upon Receiving a Counterexample

1. **Read the rule and property:** what bug is the tool checking? Does the query have the form `PC ∧ ¬Q`?
2. **Check status and scope:** SAT/UNSAT/UNKNOWN; did analysis complete all relevant paths?
3. **Inspect the model:** translate symbolic values into valid Java inputs; pay attention to `int`/`long`, `null`, strings, arrays, and environment conditions.
4. **Reproduce the bug:** write an appropriate unit/integration test; do not treat an unverified model as empirical proof.
5. **Fix the root cause:** fix the guard, contract, arithmetic operation, or risky API; avoid merely suppressing the warning.
6. **Rerun analysis and tests:** verify the old counterexample is no longer feasible in the model and actual behavior meets requirements.
7. **Review and CI:** record the rationale if a false positive must be suppressed, and never turn UNKNOWN into PASS.

### 10.2. A Division-by-0 Fix and Regression Test

Fixed version:

```java
static int unitsPerBox(int units, int boxes) {
    if (boxes <= 0) {
        throw new IllegalArgumentException("boxes must be positive");
    }
    return units / boxes;
}
```

JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class UnitsPerBoxTest {
    @Test
    void rejectsZeroBoxes() {
        assertThrows(IllegalArgumentException.class,
                () -> unitsPerBox(12, 0));
    }

    @Test
    void calculatesValidRatio() {
        assertEquals(4, unitsPerBox(12, 3));
    }

    private static int unitsPerBox(int units, int boxes) {
        if (boxes <= 0) {
            throw new IllegalArgumentException("boxes must be positive");
        }
        return units / boxes;
    }
}
```

Tests do not prove every input is safe; conversely, an UNSAT with appropriate coverage does not replace tests verifying **business behavior** such as exception type, error message, or rounding method.

### 10.3. Maven, IDE, and CI

With Maven:

```bash
mvn -B clean verify
```

This command only runs plugins and goals bound to the lifecycle; it **does not automatically enable symbolic execution, an SMT solver, PMD, or SpotBugs**. If using a tool that reads Java bytecode, compilation must run first. If running an SMT-based analyzer in CI, configure resources, timeouts, behavior on UNKNOWN, and reporting storage appropriate for the project.

A prudent CI policy can distinguish:

- **Confirmed SAT counterexample:** treat as a defect to fix before merge according to risk severity.
- **UNSAT for a property within a proven scope:** document scope, assumptions, and analyzer version clearly.
- **UNKNOWN / incomplete coverage:** warn as "inconclusive" and decide on extra checks; never treat as proof of safety by default.

There is no need to force every UNKNOWN to fail every build; blocking thresholds are a **risk-based quality policy decision**, yet reporting must be transparent rather than equating UNKNOWN with PASS.

## 11. Practice Exercises

### Exercise 1 — SAT: Finding a Bug-Triggering Input

```java
static int divide(int a, int b) {
    if (b < 0) {
        return 0;
    }
    return a / b;
}
```

**Task:** write `PC` at the division and the division-by-0 error query. What is the reasonable SAT/UNSAT/UNKNOWN result? State an input.

**Suggested answer:** `PC = (b >= 0)`; query `(b >= 0) ∧ (b == 0)` is **SAT**. Choose `a = 10, b = 0` to reproduce `ArithmeticException`.

### Exercise 2 — UNSAT: Guard Eliminating the Error State

```java
static int divide(int a, int b) {
    if (b == 0) {
        throw new IllegalArgumentException();
    }
    return a / b;
}
```

**Task:** formulate the division-by-0 query at `return`.

**Suggested answer:** `PC = (b != 0)`, so `(b != 0) ∧ (b == 0)` is **UNSAT**. This conclusion applies to the division and stated condition; it does not guarantee the division formula meets all business requirements.

### Exercise 3 — Does SAT Prove All Paths Are Good?

Suppose `(score >= 0) ∧ (score <= 100)` yields SAT.

**Task:** can we conclude that every call's `int score` lies in the range 0–100?

**Answer hint:** no. SAT only proves there **exists** a value satisfying the formula, such as `score = 50`. To prove every call satisfies the range, appropriate preconditions are needed and the **negated property** query must be solved across all relevant paths.

### Exercise 4 — UNKNOWN on Timeout

A solver times out when checking a path to `list.get(index)`.

**Task:** should we report "no out-of-bounds bug" or "inconclusive"? What can be done next?

**Suggested answer:** report **inconclusive**. Inspect the timeout cause, reduce scope/depth, increase budget reasonably, add length/index constraints, or use another tool; in parallel, write tests for boundary cases. Never convert UNKNOWN into UNSAT.

### Exercise 5 — Overflow and Logical Modeling

```java
static boolean isPositiveAfterAdd(int x) {
    int y = x + 1;
    return y > 0;
}
```

**Task:** why can modeling `x + 1` with unbounded mathematical integers fail when searching for counterexample inputs?

**Suggested answer:** Java `int` addition can overflow. For `x = Integer.MAX_VALUE`, `y = Integer.MIN_VALUE` and the method returns `false`. An unbounded model would yield `y = 2_147_483_648`, violating Java semantics. 32-bit bit-vectors or equivalent overflow modeling is required.

### Exercise 6 — Distinguishing Solver Completion from Executor Coverage

A tool solved 500 queries: 499 UNSAT, 1 SAT unrelated to the checked property, yet it stopped after traversing only part of the paths due to a 100-step limit.

**Task:** can we claim there are no property violations across the whole program?

**Suggested answer:** no. Results of submitted queries say nothing definitive about unexplored paths. One must report **limited scope**, and if possible, expand analysis or use supplementary invariants/proofs.

### Exercise 7 — Comparing Two Queries on the Same Variable

Given `PC = (count >= 1)`. Consider:

```text
A = PC ∧ (count == 3)
B = PC ∧ (count == 0)
```

**Task:** what results do A and B receive? If the property is "count differs from 0," which query checks for a violation?

**Suggested answer:** A is **SAT** (`count = 3`), B is **UNSAT**. To check for a violation of `count != 0`, one must ask `PC ∧ (count == 0)`, i.e., B. SAT on A is not proof that all inputs are safe.

### Exercise 8 — Counterexample from an Abstract Model

An analyzer reports SAT for a path with `divisor = 0` after merging two branches. In Java you see only:

```java
int divisor = flag ? -1 : 1;
return 100 / divisor;
```

**Task:** why might the tool report this even though runtime never divides by 0? How should it be handled?

**Suggested answer:** if the analyzer used interval `[-1, 1]` without retaining discreteness or branch conditions, the value 0 appears in the **approximation**, not on a real Java path. Check whether the solver queried the exact formula of the two branches or only an approximate model; confirm the path is infeasible, refine the model, or narrowly suppress with an explanation if needed. Do not conclude every SAT is a false positive from this example alone.

## 12. Key Takeaways

1. **SAT/UNSAT/UNKNOWN are outcomes of a logic formula**, not general assessments that "the application is right/wrong."
2. For safety checks, the common query is **`path condition ∧ violation condition`**. **SAT** yields a candidate counterexample; **UNSAT** rules out violations within the model/query; **UNKNOWN** yields no conclusion.
3. **Models from SAT** are useful for building tests, but paths, input constraints, and Java semantics must be verified in a real environment.
4. **UNSAT on one branch** does not prove other branches are safe. Relevant cases must be covered thoroughly, or an appropriate sound invariant/verification must be used.
5. **UNKNOWN is neither PASS nor FAIL**. Timeouts, unsupported logic, and resource limits must be recorded clearly.
6. **Solver results** and **symbolic executor completion** are separate dimensions: even when all submitted queries finish, unexplored paths may remain.
7. When checking Java, **bit-width, overflow, short-circuiting, exceptions, heap, aliasing, and libraries** must be modeled accurately to the extent required by the property; otherwise SAT may be a false warning or an UNSAT may lack justification.
8. Reading results properly proceeds from **property → path → formula → outcome → coverage scope → confirmation via tests/review**.

Mastering these three outcomes helps you distinguish a **feasible counterexample**, a **logically eliminated path**, and an **unresolved problem**. That is the foundational skill for leveraging symbolic execution in Java source/bytecode static analysis without overestimating a tool's guarantees.
