# Distinguishing Unreachable Code from Infeasible Paths

## 1. Problem Statement: A Line May Appear in Code Yet Never Run

In Java static analysis, **control flow** describes which statements the program can move from and to. Tools typically model this as a **Control-Flow Graph (CFG)**. From the CFG, we can ask two closely related but non-identical questions:

1. **Is a block reachable?** Does a path exist in the CFG from the start point to that block?
2. **Is a specific path feasible?** Does there exist an input and execution state satisfying all conditions so that the program actually follows that path?

This is the topic of **Distinguishing Unreachable Code from Infeasible Paths** in the **Control Flow** chapter, part of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. Distinguishing these two concepts helps interpret *unreachable code*, *dead code*, *possible null dereference*, and security warnings accurately, and explains why data-flow analysis, abstract interpretation, and Java tools in IDEs, builds, and CI may yield different results.

After this lesson, you will be able to:

- Identify unreachable blocks using CFG traversal.
- Recognize a path with complete CFG edges but contradictory conditions.
- Distinguish the Java compiler's reachability checks from value-based feasibility proofs.
- Explain the role of **path conditions**, **path-sensitive analysis**, and abstract approximation.
- Read warnings involving `if`, loops, exceptions, and method calls without prematurely labeling them false positives.

## 2. Precise Definitions and Scope

### 2.1. Unreachable Code

**In the structural CFG sense:** a block is **unreachable** if **no path exists in the CFG** from the entry node to that block. For example, after an unconditional `return` statement, if no control edge leads to the next statement, that next block is unreachable.

**In the runtime semantic sense:** a statement is unreachable/unexecutable if **no valid execution** ever reaches that statement. A block may *have a path in the CFG* and yet never execute because every path to it has contradictory conditions.

Therefore, when a tool reports *unreachable*, check whether it means **no graph edge**, **unsatisfiable program conditions**, or the **Java compiler's reachability rules**. These three usages are related but not fully equivalent.

### 2.2. Infeasible Paths

An **infeasible path** is a sequence of edges represented by the CFG for which **no valid input/state** causes the program to traverse the entire sequence. Causes can include contradictory branch conditions, loop invariants, type constraints, input constraints, or the effect of a call.

Example:

```java
static void inspect(int score) {
    if (score > 90) {
        if (score < 0) {
            System.out.println("Cannot appear");
        }
    }
}
```

If each `if` is treated as two **true/false** edges, the CFG still has an edge sequence going through both true branches. However, the condition for that sequence is `score > 90 && score < 0`, which no `int` value can satisfy. Thus, **the path is infeasible**; the `println` statement is also **semantically unreachable**, even though a connection exists in the preliminary CFG.

### 2.3. Do Not Confuse with *Dead Store* and Redundant Code

```java
static int example() {
    int count = 1; // This assignment executes
    count = 2;     // Overwritten before the first read occurs
    return count;
}
```

`count = 1` is an example of a **dead store** (the written value does not contribute to any subsequent read), yet **the assignment statement still runs**. Redundant code, dead values under *liveness*, and unreachable code are not the same concept.

## 3. Reading Reachability on a Control-Flow Graph

Consider the method:

```java
static int absolute(int n) {
    if (n >= 0) {
        return n;
    }
    return -n;
}
```

A conceptual CFG:

```mermaid
flowchart TD
    E["Entry"] --> C{"n >= 0?"}
    C -- "True" --> R1["return n"]
    C -- "False" --> R2["return -n"]
    R1 --> X["Exit"]
    R2 --> X
```

**Reachability on a CFG** is a graph problem: starting from `Entry`, traverse all available edges (DFS/BFS or equivalent propagation). An unvisited node is one with no structural path from entry. At this stage, we do not yet need to prove actual values of `n`.

If the CFG has already been pruned of infeasible edges by a condition analysis, reachability results become stronger; however, **graph traversal** and **proving edges infeasible** remain two conceptually distinct steps.

### 3.1. Example with No Continuation Edge

```java
static int alwaysReturns() {
    return 7;
    // System.out.println("After return"); // If uncommented: compile error
}
```

Normal execution leaves the method right at `return 7`; there is no control edge from `return` to the statement below. The commented line, if turned into a statement, is rejected by `javac` as an *unreachable statement*.

Similarly, an unconditional `throw` terminates normal flow; `break` and `continue` transfer control to valid targets inside loop constructs, which can leave statements following them in the same block with no incoming path.

```java
static void check(int state) {
    if (state < 0) {
        throw new IllegalArgumentException("negative");
        // System.out.println("Cannot reach"); // Error if uncommented
    }
}
```

A complete CFG must account for the **exceptional exit path** of `throw` and calls that may throw exceptions. Having no normal continuation edge **does not mean** the whole program immediately halts: the exception can be caught by a caller layer.

### 3.2. The CFG Shows Possible Edges, Not Necessarily Executable Paths

```mermaid
flowchart TD
    E["Entry"] --> A{"score > 90?"}
    A -- "False" --> X["Exit"]
    A -- "True" --> B{"score < 0?"}
    B -- "False" --> X
    B -- "True" --> C["println"]
    C --> X
```

In this CFG, there is a path `Entry → (score > 90: true) → (score < 0: true) → println`. On the **unconstrained graph**, `println` is a reachable node. Yet after combining the conditions of the two edges, we can prove **that path cannot be taken by any actual Java run**.

## 4. Path Feasibility: Accumulating Conditions

To examine a path through branches, we form the **path condition (PC)** by conjoining the constraints required by each edge.

For the `inspect(score)` example:

| Step | Chosen Edge | Path Condition After Step |
| --- | --- | --- |
| Start | Enter method | `true` |
| 1 | `score > 90` is true | `score > 90` |
| 2 | `score < 0` is true | `score > 90 && score < 0` |
| Conclusion | Reaches `println` | **Unsatisfiable** (*UNSAT*) |

A **SAT** (*satisfiable*) PC means there is at least one value assignment to modeled variables satisfying the constraints; **UNSAT** means there is none. Moving from formula satisfiability to an **actual program run** also requires that the model faithfully reflects operator semantics, state mutations, exceptions, environment, and input conditions. SAT in an approximate model may only indicate a **seemingly feasible** path.

### 4.1. Example of Feasible Paths

```java
static String category(int age) {
    if (age >= 18) {
        if (age < 65) {
            return "Adult";
        }
        return "Senior";
    }
    return "Minor";
}
```

The path to `"Adult"` has condition `age >= 18 && age < 65`; many values satisfy it, such as `age = 30`, so this path is **feasible**. The path to `"Senior"` has condition `age >= 18 && age >= 65` and is also feasible. The path to `"Minor"` has condition `age < 18`, feasible with `age = 10`.

### 4.2. Example of Contradictory Conditions Even Without Nested `if`s

```java
static void review(int amount) {
    if (amount < 0) {
        return;
    }

    if (amount < 0) {
        System.out.println("This branch cannot run");
    }
}
```

The `return` branch eliminates all continuing paths with `amount < 0`. Upon reaching the second `if`, we already know `amount >= 0`, so the `amount < 0` branch is infeasible. A syntactic rule comparing two `if` lines in isolation might miss this without tracking **the path from the start of the method**.

## 5. Comparison Table of Common Concepts

| Concept | Practical Definition | Signs | Typical Proof Method |
| --- | --- | --- | --- |
| **CFG-unreachable** | No edge path from entry to the node | Code after unconditional `return` | CFG traversal over valid edges |
| **Infeasible path** | CFG path exists, yet every real state violates at least one path condition | `x > 90` then `x < 0` on the same path | Condition analysis, abstract interpretation, SAT/SMT |
| **Semantically unreachable node** | No valid execution reaches the node | All CFG paths to the node are infeasible | Proving all incoming paths are ruled out |
| **Dead store / dead value** | Assignment executes, yet written value is never meaningfully used | `a = 1; a = 2; use(a);` | Liveness, reaching definitions, def-use |
| **Constant condition or redundant branch** | Branch is always true or always false under analysis assumptions | `if (x == x)` with `x` an unchanged `int` in expression | Simplification combined with language semantics |

**Terminology note:** many tools use *dead code* as a broad label for code that never runs, unused values, or ineffective branches; read the **rule ID, message, and execution trace** to see which kind the tool is reporting.

## 6. Reachability in the Java Compiler vs. Semantic Reachability

The Java Language Specification defines **statement reachability** rules to catch certain compile-time errors. These are structural rules checked at compile time; they are **not** a solver for all conditions that can arise at runtime.

Example:

```java
static int unreachableStatement() {
    return 1;
    // return 2; // If uncommented, javac reports unreachable statement
}
```

Conversely, the compiler generally **accepts** branches with contradictory conditions that do not fall under the simple reachability prohibitions:

```java
static int allowedButImpossible(int x) {
    if (x > 0 && x < 0) {
        return 99; // Cannot execute, yet javac can still compile it
    }
    return x;
}
```

A useful exception when studying language rules:

```java
static void conditionalCompilationExample() {
    if (false) {
        System.out.println("This branch does not run");
    }
}
```

Java **allows** the `if (false) { ... }` form in valid code, even when that branch does not execute, to support compile-time conditional-compilation idioms. Meanwhile, a direct `while (false)` body typically violates Java's reachability rules and causes a compile error. Thus, **never infer that every semantically unreachable statement is rejected by `javac`**.

In addition, the compiler/JIT may eliminate or optimize away non-executing branches in machine code, yet code being optimized away **does not automatically equate** to a source-level warning. When analyzing bytecode from `.class` files, traces of some source constructs may no longer exist; source maps, debug info, and compiler versions can also affect mapping warnings back to original lines.

## 7. Infeasible Paths That Require Tracking Relationships Between Variables

Many infeasible paths do not show up obviously as two directly opposing comparisons. Consider:

```java
static void correlated(boolean enabled) {
    int mode = 0;
    if (enabled) {
        mode = 1;
    }
    if (enabled && mode == 0) {
        System.out.println("Cannot run");
    }
}
```

When `enabled` is `true`, `mode` changes to `1`; when `enabled` is `false`, the left side of `&&` fails. There is no case where `enabled && mode == 0` is true. Even so, a tool tracking **the value set of `mode`** as `{0, 1}` and **the value set of `enabled`** as `{false, true}` separately may fail to see the correlation between them.

In a **path-insensitive** analysis, merging branch states too early can fabricate value combinations that never occur in a single run. **Path-sensitive** analysis retains key path conditions to rule out that combination, at the trade-off of higher computational cost.

### 7.1. Illustration of State Merging

| Path Through `if (enabled)` | State Immediately After Branch | Condition `enabled && mode == 0` |
| --- | --- | --- |
| `enabled == true` | `enabled=true`, `mode=1` | False because `mode != 0` |
| `enabled == false` | `enabled=false`, `mode=0` | False because `enabled == false` |
| Independent per-variable merge | `enabled ∈ {false,true}`, `mode ∈ {0,1}` | Can imagine `true, 0` even though not a real state |

This shows why **pure CFG reachability is not enough** to decide whether a branch warning is truly feasible.

## 8. Do Not Prune Paths Using Arithmetic That Violates Java Semantics

Proving a path infeasible requires **accurately modeling language semantics**, rather than just using math over unbounded integers.

### 8.1. Integer Overflow Breaks Seemingly Obvious Reasoning

```java
static boolean greaterAfterIncrement(int x) {
    return x + 1 > x;
}
```

If `x` were treated as an unbounded mathematical integer, one might conclude `x + 1 > x` is **always true**. However, Java's `int` is signed 32-bit, and normal `int` addition overflows in two's complement representation. When `x == Integer.MAX_VALUE`, `x + 1` becomes `Integer.MIN_VALUE`, so the expression returns `false`.

```java
System.out.println(greaterAfterIncrement(10));                 // true
System.out.println(greaterAfterIncrement(Integer.MAX_VALUE));  // false
```

Thus, the path through the **false** edge of `if (x + 1 > x)` is still **feasible**. A solver using unbounded integers without modeling overflow could falsely conclude that branch is unreachable. When overflow detection is needed, Java provides operations like `Math.addExact`, which throws `ArithmeticException` instead of silently wrapping around.

### 8.2. Reference Types, `null`, and Side Effects

```java
static boolean hasValue(String s) {
    return s != null && !s.isEmpty();
}
```

If `s == null`, the `&&` operator short-circuits: the right side does not run, so **the path calling `s.isEmpty()` with `s == null` is infeasible**. However, replacing `&&` with boolean `&` causes the right side to always evaluate and potentially throw `NullPointerException`.

Similarly, do not infer that two calls to a method return the same result just because their ASTs match:

```java
static void check(java.util.concurrent.atomic.AtomicInteger counter) {
    if (counter.getAndIncrement() == 0) {
        if (counter.getAndIncrement() == 1) {
            System.out.println("Two reads receive two different values");
        }
    }
}
```

Here, each `getAndIncrement()` reads and mutates state. Analysis must account for **evaluation order** and **side effects**; it must not simplify two calls into one constant variable. With data shared across threads, the Java memory model, synchronization, and assumptions about concurrent interference must also be considered.

## 9. Loops: A Node May Be CFG-Reachable Yet Never Reached on Any Iteration

Loops create **back edges** in the CFG. Because a block can be considered after 0, 1, or more iterations, proving a branch inside a loop infeasible typically requires a **loop invariant**.

```java
static void scan(int[] values) {
    if (values == null) {
        throw new IllegalArgumentException("values must not be null");
    }

    for (int i = 0; i < values.length; i++) {
        if (i < 0) {
            System.out.println("Cannot run in this loop");
        }
        System.out.println(values[i]);
    }
}
```

Before entering the body of each `for` iteration, the loop condition is `i < values.length`. Since `i` starts at `0`, increments by `1` each iteration, and array length is non-negative and at most `Integer.MAX_VALUE`, we can prove **`0 <= i < values.length`** whenever entering the loop body. Hence, the `if (i < 0)` branch is infeasible. This conclusion also depends on `i` not being unexpectedly modified in the loop body; in the example above, it is only modified by the `for` step.

The structural graph still has an edge to the `if` branch, because a basic CFG does not automatically record the invariant `i >= 0`:

```mermaid
flowchart TD
    A["i = 0"] --> B{"i < values.length?"}
    B -- "False" --> X["Exit loop"]
    B -- "True" --> C{"i < 0?"}
    C -- "True" --> D["println: cannot run"]
    C -- "False" --> E["println values[i]"]
    D --> E
    E --> F["i++"]
    F --> B
```

### 9.1. Careful with Exit Paths and Infinite Loops

```java
static void maybeLoop(boolean stop) {
    while (!stop) {
        // Does not modify stop in this method.
    }
    System.out.println("Exited loop");
}
```

If `stop == false` upon entering the method and there are no relevant state changes, the loop has no exit path in this sequential execution model. Yet if `stop == true`, the loop body does not execute and `println` runs. Thus **`println` is still reachable for a valid input**. When analyzing global state or variables modifiable by other threads, assumptions must be stated clearly before pruning the loop-exit edge.

A conclusion like “this path is infeasible **given input condition X**” differs from “this node cannot run **for any valid input**.” Tools may support context-sensitive *path pruning* or need input contracts to draw stronger conclusions.

### 9.2. Why Cannot Every Loop Iteration Be Enumerated?

When `n` is unknown:

```java
static int countDown(int n) {
    int steps = 0;
    while (n > 0) {
        n--;
        steps++;
    }
    return steps;
}
```

The iteration count depends on `n`; adding branches inside the loop increases the number of execution paths. Tools typically compute **fixed-point state** using data-flow analysis or **abstract interpretation** (e.g., interval domains, sign domains negative/zero/positive). Techniques like *widening* ensure the algorithm converges to a finite stable state, at the cost of losing precision and potentially retaining paths that do not actually occur.

## 10. Exceptions, `finally`, and Method Calls Change the CFG

### 10.1. Not Every Edge Is a Normal Path

```java
static int parseOrZero(String value) {
    try {
        return Integer.parseInt(value);
    } catch (NumberFormatException ex) {
        return 0;
    }
}
```

The call `Integer.parseInt(value)` can return a number or throw `NumberFormatException`. A complete CFG must include both **normal edges** and **exceptional edges** to the `catch` block. If an analysis keeps only the successful-call edge, it may mistakenly deem the path to `catch` unreachable.

With `try/finally`, the `finally` block typically executes when control leaves `try` via `return`, `throw`, or another control transfer (excluding special cases like abrupt JVM termination). This makes the CFG more complex than plain `if/else`; a statement in `finally` may run even though it does not sit on a direct normal continuation path from the preceding statement.

### 10.2. Method Contracts Can Prune Paths

```java
import java.util.Objects;

static int lengthAfterCheck(String text) {
    Objects.requireNonNull(text, "text");
    return text.length();
}
```

On the **normal continuation path** after `Objects.requireNonNull`, `text` is guaranteed non-`null`; a path where `text.length()` receives `text == null` is infeasible. If `text == null`, an exception was already thrown from `requireNonNull` and normal flow did not continue. The analyzer must understand or be supplied a model of `requireNonNull` to use this consequence.

For library methods without source code, virtual calls through interfaces, or code using reflection, the tool might not know exact return values, modified state, or exception types. Conservative approximation of calls avoids missing bugs, yet can **retain paths that are infeasible in reality** and generate false positives.

### 10.3. Do Not Mis-Infer from a Variable That Can Be Mutated

```java
class Account {
    boolean active;

    void refresh() {
        // Might update active.
    }

    void process() {
        if (active) {
            refresh();
            if (!active) {
                System.out.println("Can happen if refresh changes active");
            }
        }
    }
}
```

The expression `active` appears in two places, yet a method in between **can modify the field**. Ignoring side effects and concluding `active && !active` is a contradiction would be incorrect for this program. We must track **values at each program point**, aliasing relationships, and calls that can mutate state.

## 11. Analysis Levels and How Infeasible Paths Are Eliminated

Not every tool proves feasibility the same way. There is a spectrum from cheap and coarse to expensive and precise:

| Approach | Key Capability | Typical Limitation |
| --- | --- | --- |
| **CFG traversal** | Detects nodes with no graph path from entry. | Cannot rule out paths with contradictory conditions if edges still exist. |
| **Constant propagation** | Knows when a variable holds a fixed value, pruning constant-condition branches. | Limited for relationships between variables and input-driven data. |
| **Interval analysis** | Maintains bounds such as `x ∈ [0, 10]`, ruling out `x < 0`. | Can lose relations like `x == y` or correlations among variables. |
| **Relational abstract domain** | Tracks certain multi-variable constraints, such as `x < y`. | Higher computational cost; precision depends on the abstract domain. |
| **Symbolic execution / path-sensitive analysis** | Accumulates branch conditions, optionally calling SAT/SMT to prove UNSAT. | Path explosion; difficult with loops, heap, libraries, or external environment. |
| **Interprocedural analysis** | Traces across calls, return conditions, and side effects. | Cost and precision depend on call graph and dependency models. |

For example, an interval domain suffices to conclude `x ∈ [20, 30]` makes branch `x < 10` infeasible. Yet in the `enabled && mode == 0` example above, preserving the **correlation** between `enabled` and `mode` or symbolic branching may be needed to eliminate `enabled = true, mode = 0`.

### 11.1. What Can SAT/SMT Prove?

A satisfiability solver takes a **constraint formula**; if it returns `UNSAT` for a formula faithfully modeling a path, that path is infeasible. If it returns `SAT`, the solver can yield a value assignment proving the **formula** satisfiable. However, whether that model forms an actual concrete run still depends on whether the program model is complete.

Issues that can make a model inaccurate or incomplete include:

- Using mathematical integers instead of **32/64-bit bit-vectors** with Java overflow.
- Ignoring **evaluation order**, short-circuit `&&`/`||`, or side effects.
- Failing to model **exceptions**, `finally`, `null`, aliasing, and heap mutations.
- Ignoring **polymorphic calls**, callbacks, reflection, concurrency, or external dependencies.
- Assuming input was validated without a corresponding contract or proof.

When a tool fails to prove `UNSAT`, one cannot immediately conclude the path is **truly feasible**. That path may simply be **uneliminated** within the limits of the analyzer.

### 11.2. Implications for False Positives and False Negatives

Suppose a tool warns on an array access or method call along a path in the CFG:

- If that path is actually infeasible yet retained by the tool, a **false positive** can occur.
- If the tool wrongly prunes a feasible path due to false assumptions, it can **miss a bug** (*false negative*).
- If the path is feasible only under a rare configuration/input, the warning may still be valid even if not yet reproduced by standard tests.

The goal is not to prune as many paths as possible at any cost; a trustworthy tool should make clear its **proof boundaries** and modeling assumptions.

## 12. Security Scenario: Does a Path to SQL Injection Actually Exist?

Taint analysis typically attaches warnings to a **path from a source to a sensitive sink**. If that path is infeasible, stitching its statements into a warning trace can create a false positive.

Consider the following Java example (written to illustrate reasoning, **not a query pattern to use in real applications**):

```java
import java.sql.SQLException;
import java.sql.Statement;

static void findUser(String userInput, int accessLevel, Statement statement)
        throws SQLException {
    if (accessLevel <= 0) {
        return;
    }

    // Reachable only when accessLevel > 0.
    if (accessLevel < 0) {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + userInput + "'");
    }
}
```

Suppose `userInput` is untrusted data. In a preliminary CFG, a path still exists from parameter `userInput` to `statement.executeQuery(...)` via the second `if` branch. A simple detector looking only for **SQL string concatenation** combined with an **execution call** might warn. Yet that path has PC:

```text
accessLevel > 0 && accessLevel < 0
```

The formula is `UNSAT`: **in the current program**, there is no `int` value of `accessLevel` that reaches `executeQuery`. The injection path reported at that statement is infeasible and can be classified as a false positive if the tool claims that statement can execute.

Still, direct SQL string concatenation remains an **error-prone pattern** if someone edits the condition to make the branch active. Never rely on a contradictory condition to protect a query. For code that actually executes a query, the proper approach is **parameterization**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void safeFindUser(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

In the second example, `userInput` is supplied via `setString` rather than concatenated into the SQL query structure. Security rules with an accurate JDBC model can distinguish this from dynamic SQL concatenation.

### 12.1. Path-Based Analysis and Security Posture

When reviewing a source-to-sink warning, ask:

1. Does a **CFG edge path** connect the source and sink?
2. Can the **branch conditions** along the path be satisfied simultaneously?
3. Can the variable be **reassigned**, modified by a call, or altered by another thread before use?
4. Do **`try/catch` constructs and exceptions** create additional paths to the sink?
5. Are there **polymorphic calls**, callbacks, or library APIs changing the set of call targets?
6. Are assumptions about authentication, authorization, or sanitization proven by code or reliable contracts?

An authorization branch determined to be **unreachable** does not replace proper security controls on truly feasible query paths. Conversely, merely finding both a source and a sink in one method does not mean data can reach the sink in a single execution.

## 13. Practical Workflow for Evaluating Warnings in Java

When an IDE, build, or CI issues a warning on a line suspected of not running, investigate with a repeatable workflow:

| Step | Action | Evidence to Look For |
| --- | --- | --- |
| 1. Identify scope | Read the rule ID, message, and flagged location. | Is the tool reporting unreachable code, dead store, or a bug along a path? |
| 2. Trace control paths | Identify `if`, `switch`, loops, `return`, `throw`, `catch`, `finally`. | CFG or branches preceding the flagged line. |
| 3. Check graph path | Is there a path from entry to the block in the CFG? | If not, it is structurally unreachable. |
| 4. Write path condition | Combine **true/false** conditions across the entire edge sequence. | PC, variable values, and reassignments. |
| 5. Check full semantics | Check overflow, `null`, side effects, exceptions, polymorphism, concurrency. | Could anything make the PC satisfiable that initial reasoning missed? |
| 6. Check input conditions | Which constraints are proven in the program? | Validation, modeled annotations, API contracts, startup config. |
| 7. Decide | Fix a real bug, remove redundant branch, or provide false-positive evidence. | Reproducible feasible path or proof that all paths are UNSAT. |

For example, if a tool reports *possible null dereference* at `value.length()`:

```java
static int checkedLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

On the path to `value.length()`, the `value == null` branch has already exited the method. Hence the dereference here is safe under the path condition (assuming the parameter is not reassigned before the read). If the tool still warns, verify whether it **understands `return` statements and null checks**. The warning might also actually point to a different spot; verify the full message before suppressing.

### 13.1. A Counterexample Is Proof; Not Finding One Is Not Proof

If you suspect a path is feasible, try finding a **concrete input** making all conditions true together. For `age >= 18 && age < 65`, input `30` is an easily verifiable *witness*. Failing to find one after a few tests does not prove the path has no solution: the state space may be huge or require special conditions.

Asserting a path is **infeasible** requires a tighter argument—for instance, `x > 90 && x < 0` is contradictory across all `int` values, or a solver returns `UNSAT` on a faithful Java model. For paths affected by I/O, concurrency, and closed libraries, statements must be scoped to known assumptions.

### 13.2. From Recognizing False Positives to IDE/Build/CI Configuration

When treating a warning as a false positive:

- Document **the path**, branches, and constraints making that path infeasible.
- Check which **JDK version**, classpath, annotations, library models, and rule settings the analyzer uses; missing context weakens inference.
- Prefer clarifying code, invariants, or input contracts if ambiguous; only suppress by **specific rule and narrow scope** when justified.
- For security warnings, also inspect the **call graph** and sources/sinks, because interprocedural analysis can create conservative edges when polymorphic targets are unknown.
- Keep analysis configurations and versions consistent across IDE, build, and CI so results remain comparable.

In practice, tools like SonarJava, SpotBugs, or other checkers have different rule sets, control-flow models, and proof strategies. Do not assume they all run symbolic execution or prove unreachability to the same degree.

## 14. Scenario-Based Self-Check

Before looking at the answers, decide for yourself: **CFG-unreachable block**, **existing path that is infeasible**, **dead store**, or **actually feasible path**.

### Exercise 1 — Code After `return`

```java
static int fixed() {
    return 42;
    // System.out.println("later");
}
```

If `println` is uncommented, will Java compile? Explain using control edges.

### Exercise 2 — Contradictory Conditions

```java
static void nested(int x) {
    if (x >= 10) {
        if (x < 5) {
            System.out.println("X");
        }
    }
}
```

Does a preliminary CFG have a path to `println`? Is that path feasible? Write the PC.

### Exercise 3 — Dead Value Whose Statement Still Runs

```java
static int overwritten() {
    int n = 10;
    n = 20;
    return n;
}
```

Which assignment writes an unused value? Is any statement unreachable?

### Exercise 4 — Integer Overflow

```java
static boolean alwaysTrue(int x) {
    return x + 1 > x;
}
```

Does the function always return `true`? Give an input proving the `false` path is feasible.

### Exercise 5 — Relationship Between Branches and Variables

```java
static void correlated(boolean flag) {
    int status = 1;
    if (flag) {
        status = 2;
    }
    if (flag && status == 1) {
        System.out.println("unexpected");
    }
}
```

Why is tracking only `{1, 2}` for `status` and `{true, false}` for `flag` separately insufficient to prune the path to `println`?

### Exercise 6 — Path Through a Throwing Call

```java
static int parse(String input) {
    try {
        return Integer.parseInt(input);
    } catch (NumberFormatException ex) {
        return -1;
    }
}
```

Is there a feasible path to `catch`? Give an example input and explain why a CFG modeling only normal return edges lacks essential information.

### Exercise 7 — Loops and Invariants

```java
static void loop(int[] data) {
    for (int i = 0; i < data.length; i++) {
        if (i < 0) {
            System.out.println("negative index");
        }
    }
}
```

Assuming `data != null`, is the `i < 0` branch feasible? What issue does `data == null` cause, and does it make the `i < 0` branch feasible?

<details>
<summary>Answers and Explanations</summary>

1. `javac` reports *unreachable statement* if uncommented. `return` exits the method immediately, and there is no normal control edge to `println`.
2. A preliminary CFG has a path through two true edges to `println`, but PC `x >= 10 && x < 5` is UNSAT. This is an **infeasible path**; the print node is semantically unreachable.
3. The assignment `n = 10` executes, yet `10` is overwritten before being used; this is a **dead store**. Both assignments still have paths from entry.
4. Not always true. With `x = Integer.MAX_VALUE`, `int` addition overflows to `Integer.MIN_VALUE`, so the expression returns `false`. That path is feasible under Java semantics.
5. If `flag` is true then `status == 2`; if `flag` is false then the left side of `&&` is false. An analyzer merging each variable independently can imagine the impossible combination `flag = true, status = 1`, so relations or path-sensitive analysis are needed.
6. Yes. For example, `input = "abc"` causes `Integer.parseInt` to throw `NumberFormatException`, transferring control to `catch` and returning `-1`. A CFG omitting exceptional edges misses a valid path.
7. With `data != null`, inside every valid loop iteration, `i >= 0`; the `i < 0` branch is infeasible. If `data == null`, evaluating `data.length` throws `NullPointerException` before entering the loop body; it creates no path to the `i < 0` branch.

</details>

## 15. Key Points to Remember

**No CFG path to a node** is a conclusion about **graph structure**. **A CFG path exists whose path condition cannot be satisfied** is a conclusion about **feasibility**. A node is semantically unreachable when **every path capable of reaching it is infeasible**; whereas a *dead store* can execute normally while its written value goes unused.

To interpret Java static analysis warnings accurately, systematically build the CFG, form path conditions, consider integer and reference semantics, track loops/exceptions/calls, and evaluate SAT or UNSAT evidence. The better a tool understands value relationships, the better it can filter false positives—yet every conclusion still depends on analysis scope and assumptions. That approach forms a solid, evidence-based foundation for working with warnings in IDEs, builds, and CI.
