# Relationship Between Symbolic Execution, Data Flow, and Abstract Interpretation

## 1. Three Perspectives on the Same Program

Consider a Java function that appears to contain a division by zero:

```java
static int evaluate(boolean first) {
    int x = first ? 1 : 3;
    if (x == 2) {
        return 10 / (x - 2);
    }
    return x;
}
```

The expression `10 / (x - 2)` is dangerous if `x == 2`. However, in this program `x` only takes **1 or 3**, so the dangerous branch **cannot execute**. Why can one static analysis tool prove this, while another tool may still issue a warning to inspect?

There are three complementary perspectives:

- **Data-flow analysis** places states at nodes of the control-flow graph (CFG), propagates information across statements, and merges information where branches meet.
- **Abstract interpretation** provides the mathematical framework to represent many concrete states with one abstract state, defining information ordering, the `join` operator, transfer functions, and how to reach a fixed point.
- **Symbolic execution** replaces concrete inputs with symbolic variables, follows execution paths, and maintains **path conditions**; a constraint solver can check whether a path is feasible or find input values that expose a bug.

These three concepts are **not three strictly isolated technology boxes**. Data-flow analysis is often designed atop abstract interpretation; symbolic execution can also use abstract domains, state merging, or data-flow analysis to reduce cost. In theory, there are ways of framing symbolic execution as a form of abstract or parameterized program interpretation. The useful distinction for learners is **the unit of information and the program exploration strategy**.

This topic belongs to the **Symbolic Execution** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module studies static analysis of source code and bytecode, CFGs, data flow, abstract interpretation, bug detection and security risks, warning triage, false positives, and integrating Java tools in the IDE, build, and CI. This lesson focuses on **relationships** so you understand how a warning is formed and why precision varies.

**After this lesson, you will be able to:**

1. Describe symbolic inputs, symbolic stores, path conditions, and solver queries `SAT`/`UNSAT`/`UNKNOWN`.
2. Construct a CFG and `IN`/`OUT` table for a simple data-flow analysis.
3. Explain how interval or nullness domains perform `join` and why correlations between values can be lost.
4. Trace the same example using symbolic execution and abstract domains, comparing conclusions.
5. Recognize the difference between feasibility in a **model** and bugs reproducible on a real Java/JVM.
6. Explain the trade-off between path-based exploration and fixed-point convergence, and apply it to triage warnings in projects.

## 2. Definitions and Quick Comparison

| Aspect | Data-flow analysis | Abstract interpretation | Symbolic execution |
| --- | --- | --- | --- |
| Central question | "What facts hold at a program point?" | "How to represent/approximate and propagate facts soundly?" | "Is this path feasible, and for what inputs?" |
| Common representation | `IN[n]`, `OUT[n]` at CFG nodes | Abstract domain elements, `⊑`, `⊔`, transfer functions | Symbolic expressions, path conditions, path states |
| At branches | Propagate along relevant edges; merge at joins | Specifies sound join and filtering operations | Splits paths with two different sets of conditions |
| With loops | Worklist iteration until stable state | Fixed-point solving, possibly with widening | Explores iterations; needs bounds or generalization |
| Common strengths | Computes states efficiently across many nodes | Guarantees coverage when properly designed, scalable | Preserves path constraints, finds illustrative inputs |
| Common limits | Depends on abstract domain and join strategy | Overly coarse approximation can produce false positives | Path explosion, solver complexity, and environment modeling |

**Distinguishing methods and implementations:** abstract interpretation is a broad semantic framework, while data-flow is a specific class of problems and algorithms. Symbolic execution can run on source, AST, or an IR/bytecode depending on the tool; one cannot infer solely from an analyzer's name whether it uses SMT.

## 3. Concrete State, Abstract State, and Symbolic State

A **concrete state** at a program location can be described by:

```text
S = (pc, rho, H)
pc  : control location
rho : values of local variables and parameters
H   : objects, fields, and arrays on the heap
```

For the run `evaluate(true)`, `first = true` and `x = 1`; for `evaluate(false)`, `x = 3`. A concrete execution traverses only **one path** corresponding to the supplied input.

In **abstract data-flow analysis**, at the point after `x = first ? 1 : 3`, a tool might record:

```text
x ∈ [1,3]
```

The interval `[1,3]` covers both 1 and 3, yet also permits 2, even though 2 never actually occurs. This is a **sound yet imprecise approximation**, if the analysis domain knows only contiguous intervals.

In **symbolic execution**, input `first` can be replaced by a Boolean symbol `p`; `x`'s value is recorded as:

```text
x = ite(p, 1, 3)
```

`ite` is the "if-then-else" expression of constraint logic, not a Java method. If splitting into two paths, the system can keep:

```text
Path 1: PC = p;       x = 1
Path 2: PC = not(p);  x = 3
```

**Relationship:** both approaches describe **multiple runs** without executing one input at a time. The crucial difference is whether state represents possibilities as a **merged abstract domain** or as **path conditions that can be queried by a solver**.

## 4. Symbolic Execution Step by Step

For hand-tracing, we can describe a symbolic execution state as:

```text
K = (pc, sigma, Hs, PC)

pc    : instruction location under inspection
sigma : mapping from variables to symbolic expressions
Hs    : symbolic heap model, if objects/arrays are present
PC    : path condition
```

If ignoring the heap, `(pc, sigma, PC)` suffices. At the start of `evaluate`:

```text
sigma(first) = p
PC = true
```

Upon encountering `x = first ? 1 : 3`, an executor can keep `ite(p,1,3)` or split into two paths. We choose **path splitting** for clarity:

| Step | Path A | Path B |
| --- | --- | --- |
| Input | `PC = true`, `first = p` | `PC = true`, `first = p` |
| After `?:` operator | `PC = p`, `x = 1` | `PC = ¬p`, `x = 3` |
| Taking `x == 2` branch | Add `1 == 2` | Add `3 == 2` |
| Feasibility check | `p ∧ (1 == 2)`: unsatisfiable | `¬p ∧ (3 == 2)`: unsatisfiable |
| Conclusion | Cannot enter division branch | Cannot enter division branch |

At the combined conditional expression level:

```text
PC_error = (ite(p,1,3) == 2)
```

No Boolean value of `p` makes `PC_error` true. If the solver verifies the full constraint, the result is `UNSAT`. From this, **the path into the division can be ruled out** within the model under consideration.

### Solver Results Must Be Interpreted Accurately

| Result | Meaning regarding the constraint query | Can we conclude "real bug"? |
| --- | --- | --- |
| **SAT** | An assignment exists satisfying the encoded constraints | Not necessarily; must verify against Java model and reproduce when possible |
| **UNSAT** | No solution exists under the encoded logic/assumptions | Eliminates the path **within that model**; must ensure complete encoding |
| **UNKNOWN** | Solver could not determine SAT or UNSAT | Must not be treated as safe or definitely buggy |

When SAT, a **model** can supply concrete input values to construct tests. When UNSAT, the safety conclusion holds only within the scope of paths, data types, library functions, and environmental assumptions that the executor modeled accurately.

## 5. The Same Example via CFG and Data-Flow Analysis

The CFG for `evaluate` can be drawn as:

```text
           B0: entry
               |
               v
        B1: if (first)
           /           \
        true          false
         v              v
     B2: x = 1      B3: x = 3
         \              /
          \            /
         B4: if (x == 2)
              /       \
           true       false
             |           |
    B5: 10/(x - 2)    B6: return x
             \           /
                   B7: exit
```

With **interval analysis**:

```text
OUT[B2].x = [1,1]
OUT[B3].x = [3,3]

IN[B4].x = [1,1] ⊔ [3,3] = [1,3]
```

The interval domain cannot retain the discrete set `{1,3}`: `[1,3]` also contains 2. If the `x == 2` edge filter merely intersects the interval with `[2,2]`, the true branch still looks feasible:

```text
[1,3] ∩ [2,2] = [2,2]
```

At `B5`, division by `x - 2` may be flagged as division by zero. An analyzer **using only an interval domain at the join point** may issue a warning even though this path cannot run. This illustrates a **potential false positive from precision loss at a join**, not a claim that any specific tool will definitely warn here.

If a tool tracks **constant sets** `{1,3}` or keeps paths separate past `B4`, the `x == 2` condition yields the empty set. Both data-flow analysis with richer domains and symbolic execution can eliminate this branch.

**Do not equate "data-flow" with "always imprecise."** Differences arise from data domains, path sensitivity, branching behavior, and combined analyses, not merely algorithm labels.

## 6. How Does Abstract Interpretation Explain the Join Operator?

An **abstract domain** groups many concrete states into computable descriptions. For example, the nullness domain:

```text
                 MAYBE_NULL = ⊤
                    /    \
                 NULL   NON_NULL
                    \    /
                      ⊥
```

We use relation `a ⊑ b` in the sense that **a is at least as precise as b**: the set of concrete states permitted by `a` is a subset of those permitted by `b`. Then:

```text
NULL ⊔ NON_NULL = MAYBE_NULL
NULL ⊓ NON_NULL = ⊥
```

`⊔` (*join*) gives the least imprecise common description that still covers both paths. `⊓` (*meet*) describes the intersection of two constraints in the domain. `⊥` means **no reachable state in the model**, not Java `null`.

### Java Code for Nullness

```java
static int guardedLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

A data-flow analysis can start with `input = MAYBE_NULL` and transition as follows:

| Location | State of `input` |
| --- | --- |
| Method entry | `MAYBE_NULL` |
| True edge of `input == null` | `NULL` |
| False edge of `input == null` | `NON_NULL` |
| Path to `input.length()` | Only from false edge: `NON_NULL` |

With symbolic execution, calling the input `r`:

```text
Path returning 0:       PC = (r == null)
Path calling length():  PC = (r != null)
```

To check `NullPointerException` on the second path, evaluate:

```text
PC_NPE = (r != null) ∧ (r == null)
       = UNSAT
```

**Both methods prove the same property using two different representations.** Abstract interpretation supplies `NON_NULL` at the use site, while symbolic execution proves the `r == null` path cannot simultaneously enter the use site.

### When Does Join Lose Information?

Suppose across two branches:

```java
int x, y;
if (flag) {
    x = 0; y = 1;
} else {
    x = 1; y = 0;
}
// Here: x + y always equals 1.
```

Non-relational interval analysis yields `x ∈ [0,1]` and `y ∈ [0,1]`, computing `x + y ∈ [0,2]`; the relation `x + y == 1` is lost. An executor retaining path conditions or a **relational domain** can preserve that invariant.

However, tracking many relations consumes memory and time; one cannot assume higher precision is always suitable for every project.

## 7. Data-Flow Equations and Fixed Points

For forward analysis on a CFG:

```text
IN[entry] = initialState
IN[n]     = ⨆ EdgeTransfer(p,n,OUT[p]), over all p in Pred(n)
OUT[n]    = Transfer(n, IN[n])
```

`EdgeTransfer` models information along true/false edges and corresponding conditions. Nodes with multiple predecessors receive the `join` of relevant results.

For an acyclic CFG, a suitable traversal order usually suffices to compute states. With loops, however:

```java
static int countUp(int limit) {
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

The loop header receives state from entry **and** from the loop body's back-edge. Analysis must iterate:

```text
IN[header] <- join(initialValue, OUT[body])
OUT[body]  <- transferBody(filterTrue(IN[header]))
... repeat until unchanged
```

The **worklist** algorithm reprocesses only nodes affected when results change. When equations stabilize, that is called a **fixed point** or a suitable stable approximation, depending on analysis design.

### Widening and Long Loops

In the mathematical integer interval domain:

```text
[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ [0,3] ⊑ ...
```

Chains can grow infinitely if the domain is unbounded. **Widening** broadens states, e.g., to `[0,+∞]`, bringing analysis to a stable approximation in finitely many steps. In exchange, the domain may lose the ability to prove tight bounds and produce extra warnings to inspect.

Symbolic execution handles loops differently: it can generate paths representing 0, 1, 2, ... iterations, then apply unroll limits, stopping conditions, loop invariants, summaries, or hybrid strategies. Because path counts can grow rapidly, executors cannot always explore individual paths indefinitely.

**Key point:** data-flow analysis + abstract interpretation tend toward **merging and convergence**, whereas classical symbolic execution tends toward **retaining paths and constraints**. In modern tools, both approaches can be combined.

## 8. Path Explosion: The Price of Keeping Paths Separate

A method with `n` independent Boolean branches can have up to `2^n` path combinations, even though each branch has only two choices. With 20 independent branches, the theoretical combination count is:

```text
2^20 = 1,048,576 paths
```

Not all are feasible; conditions can contradict or execution can exit early. Yet **path explosion** remains one of the biggest limitations of symbolic execution.

### Common Strategies

| Strategy | Effect | Trade-off |
| --- | --- | --- |
| **Prune infeasible paths** | Query solver early, drop `UNSAT` paths | Solver call cost; `UNKNOWN` must be handled conservatively |
| **Path merging** | Merge states at the same control location using conditional expressions | Expressions can become complex and hard to solve |
| **Loop bound / bounded exploration** | Explore only finitely many iterations | May miss bugs occurring beyond the bound |
| **Function summaries** | Reuse effects/contracts of a method | Quality depends on summary precision |
| **Abstract states / subsumption** | Recognize covered states, avoid redundant exploration | Can lose path-specific information |
| **Concolic execution** | Combine concrete runs with symbolic constraints to find new inputs | Still depends on coverage and path models |
| **CEGAR / refinement** | Start with coarse abstraction, check counterexamples, enrich domain | Multiple analysis rounds, requires suitable refinement mechanisms |

**Path merging** is an important bridge between approaches: instead of keeping two separate states `x = 1` and `x = 3`, one can use `x = ite(p,1,3)` at the join point. This avoids doubling states while creating a larger symbolic expression. Replacing it with interval `[1,3]` saves even more at the expense of set-value precision.

No single strategy fits every scenario. Tools for IDE feedback typically prioritize latency, whereas deep pre-release scans can be given larger resource budgets.

## 9. Which Java and JVM Semantics Must Be Encoded Accurately?

A `SAT`/`UNSAT` proof is trustworthy only if the formula accurately models the program under inspection. This is especially critical for Java:

| Java/JVM property | What must be modeled | If omitted |
| --- | --- | --- |
| `int`, `long`, and overflow | Fixed-width integers, sign, shifts, and overflow rules | Erroneous reasoning if unbounded mathematical integers are used |
| Division by 0 | Distinguish integer vs. floating-point division and exception rules | Missed or spurious warnings |
| `null` and reference casts | Dereference checks, `instanceof`, casts, runtime types | Errors on NPE or `ClassCastException` |
| Arrays | Length, indices, aliasing, and runtime element types | Missed index bugs or `ArrayStoreException` |
| Heap and aliasing | Multiple references can point to the same object | Wrong merges or missed side effects |
| Exceptions | `throw`/`catch`/`finally` edges and pre-throw state | Missed execution paths |
| Overloading and overriding | Compile-time resolved signature vs. runtime dynamic dispatch target | Following the wrong method |
| Libraries, native code, reflection | Behavioral models and possible call targets | Incomplete results |
| Multithreading | Java Memory Model, locks, data races | A single sequential trace cannot cover all interleavings |

### Example Where Unbounded Integer Math Cannot Be Applied Blindly

```java
int x = Integer.MAX_VALUE;
int y = x + 1;
System.out.println(y); // -2147483648
```

For Java `int`, addition overflows with 32-bit semantics. A solver using mathematical integers and concluding `y > x` would be wrong for the real program. Tools can use **32-bit bit-vector** theory or perform overflow-aware abstractions.

For `double`, `float`, `NaN`, and infinities, the analyzer must also respect IEEE 754/JVM semantics; laws of mathematical real numbers must not be applied blindly. For `String`, the heap, and library APIs, model quality determines both proving power and feasibility of generated tests.

### SAT Results Require Reproduction

Suppose the solver returns input `x = 2` for a division. That is a **candidate counterexample**; verify that the path truly reaches the division in Java code with that input, violates no API preconditions, traverses no impossible branches, and uses accurate type/overflow modeling. A counterexample from a coarse abstract model may be a **spurious counterexample**.

## 10. Connections to Bug Detection and Security

### 10.1. Null Dereference

- Data-flow determines `NULL`, `NON_NULL`, or `MAYBE_NULL` at each point.
- Abstract interpretation defines state meanings, joins, and filters at `if` branches.
- Symbolic execution tests paths reaching a dereference while satisfying `receiver == null`.

A notable warning arises when **a path to dereference with a null receiver is feasible**. Knowing only `MAYBE_NULL` is not yet conclusive proof that a bug exists; if a solver solves the constraints and a reproducing test exists, confidence is typically higher.

### 10.2. Array Indices and Division

```java
static int read(int[] values, int index) {
    return values[index];
}
```

Error conditions can be `values == null`, `index < 0`, or `index >= values.length`. A symbolic executor seeks path conditions leading to these cases; an interval analysis tracks ranges of `index` and `values.length` to decide whether bounds can be violated. If correlation between the two values is lost, interval analysis can over-warn.

### 10.3. Taint, Sources, Sanitizers, and Sinks

Illustrative JDBC example:

```java
static void unsafeQuery(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    try (java.sql.Statement statement = connection.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

If `userInput` comes from an untrusted source, **taint analysis** (a form of data-flow analysis) can mark the data `TAINTED` and track it to `Statement.executeQuery`. Symbolic execution can add path conditions to ask whether a sink can be reached with dangerous-pattern inputs; some techniques also synthesize strings passing input validation checks.

However, symbolic execution **does not inherently know** whether a sanitizer is safe for every context. Systems still require source/sink models, escape/encoding semantics, real APIs, and security policies.

The appropriate solution for **SQL data values** is parameterized queries:

```java
static void safeQuery(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (java.sql.PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (java.sql.ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                System.out.println(results.getInt("id"));
            }
        }
    }
}
```

Practical analysis also needs to inspect input sources, access permissions, dynamic queries, and non-parameterizable parts such as table/column names. Safety must not be concluded merely because a tool reports no risk under its active model.

## 11. From Warnings to Evidence: Do Not Confuse Three Confidence Levels

Suppose an analyzer warns "possible division by zero" or "possible null dereference":

| Evidence level | What do we actually know? | Appropriate response |
| --- | --- | --- |
| Only risky abstract state | Current domain **cannot rule out** the bug | Look for paths and extra constraints |
| Symbolic `SAT` path | A solution exists in the path's **model** | Check preconditions, types, environment; try reproducing |
| Concrete input and reproducing test | Error path exists in test environment | Prioritize fixing; assess real impact |

With `UNSAT`, identify **precisely which query** was UNSAT. "One error path is infeasible" does not mean all other error paths are infeasible. With `UNKNOWN`, do not turn it into "no bugs." With paths skipped due to resource limits, do not treat them as proven safe.

### Where Can False Positives Come From?

1. Overly coarse abstract domain: `{1,3}` widened to `[1,3]`, introducing spurious value 2.
2. Lost variable correlation: knowing individual intervals of `x` and `y` while forgetting invariant `x + y == 1`.
3. Inaccurate library models, especially sanitizer, builder, parser, and contract-checking methods.
4. Insufficient path tracking or wrong assumptions about branch reachability.
5. Missing classpath and bytecode needed to resolve names, types, aliases, or call targets.

### Where Can False Negatives Come From?

1. Skipping a path due to depth, path budget, or timeout limits.
2. Omitting reflection, native calls, callbacks, polymorphism, or side effects through aliases.
3. Treating an external method as "mutates nothing" even though it modifies the heap or can throw exceptions.
4. Misencoding overflow, concurrency, or runtime type semantics.
5. Rule disabled, file/module outside scan scope, or findings filtered out.

A method can be **sound for a well-defined property class and model**, yet real tool implementations have scopes, limits, and assumptions. Thus one cannot say "symbolic execution is always more precise" or "abstract interpretation always misses fewer bugs" without specifying the exact problem.

## 12. Hybrid Model: Fast Filtering, Deep Verification

A common conceptual architecture:

```text
Java source code / bytecode
         |
         v
   AST / IR and CFG
         |
         v
Abstract data-flow analysis
  (nullness, range, taint...)
         |
         v
Uneliminated risky locations
         |
         v
Symbolic execution on relevant regions/paths
         |
         v
     Constraint solver
      /      |       \
    SAT    UNSAT    UNKNOWN
     |       |         |
  Verify  Eliminate  Inconclusive
  w/ test path in    / needs further
           model       analysis
```

This is an **illustrative architecture**, not a claim that common Java tools all use this exact pipeline. Combination can also run in reverse: symbolic execution finds tricky states, abstracts them to merge, or uses CEGAR to refine an analysis after seeing a spurious counterexample.

Once you understand hybrid models, these terms become easy to connect:

- **Path sensitivity:** whether different branch paths are kept distinct.
- **Flow sensitivity:** whether states before and after an assignment are distinguished.
- **Context sensitivity:** whether the same method called from different callers/contexts is distinguished.
- **Field/heap sensitivity:** whether fields/objects and alias relations are distinguished.
- **Interprocedural analysis:** whether information is propagated across methods.

A tool may be flow-sensitive yet path-insensitive; another may track paths within one method while using coarse summaries for libraries. These differences directly shape warning quality.

## 13. Compilable and Runnable Comprehensive Java Example

Create `SymbolicAnalysisLab.java`:

```java
public final class SymbolicAnalysisLab {
    private SymbolicAnalysisLab() {}

    static int guardedLength(String input) {
        if (input == null) {
            return 0;
        }
        return input.length();
    }

    static int chosenBranch(boolean first) {
        int x = first ? 1 : 3;
        if (x == 2) {
            return 10 / (x - 2); // Unreachable branch
        }
        return x;
    }

    static int guardedDivision(int x) {
        if (x == 2) {
            return 0;
        }
        return 10 / (x - 2);
    }

    static int riskyDivision(int x) {
        return 10 / (x - 2);
    }

    public static void main(String[] args) {
        System.out.println(guardedLength(null));   // 0
        System.out.println(guardedLength("java")); // 4
        System.out.println(chosenBranch(true));    // 1
        System.out.println(chosenBranch(false));   // 3
        System.out.println(guardedDivision(4));    // 5

        // riskyDivision(2); // Uncomment to observe ArithmeticException
    }
}
```

Compile and run with JDK:

```bash
javac SymbolicAnalysisLab.java
java SymbolicAnalysisLab
```

Output:

```text
0
4
1
3
5
```

To inspect branches and division at the JVM level:

```bash
javac -g SymbolicAnalysisLab.java
javap -c -p SymbolicAnalysisLab
```

`javap` only **displays bytecode**; it does not perform symbolic execution. A bytecode analyzer must build a CFG from JVM instructions and construct its own value/branch models. A source-code analyzer may use an AST or another IR while solving the same underlying problem.

### Formulating Path Conditions for Division

For `riskyDivision`, substitute `x` with 32-bit signed symbol `X`:

```text
divisor = X - 2  (under Java int semantics)
ArithmeticException condition: divisor == 0
```

`X = 2` satisfies the condition, so test `riskyDivision(2)` can be constructed to reproduce.

For `guardedDivision`, the path to division requires:

```text
PC = (X != 2)
error condition = ((X - 2) == 0)
PC_error = (X != 2) ∧ ((X - 2) == 0)
```

Under standard Java `int` semantics, `PC_error` is unsatisfiable: `X - 2` equals 0 modulo 32 bits only when `X` has exact value 2. Hence the guard eliminates division by zero in this example.

For `chosenBranch`, the dangerous condition `ite(p,1,3) == 2` is also unsatisfiable. The difference is that an interval analysis joining both branches might fail to prove this.

## 14. Practice Reasoning Across All Three Methods

### Exercise A — Computing Path Conditions

Given:

```java
static int divide(int x) {
    if (x < 0) {
        return -1;
    }
    if (x == 0) {
        return 0;
    }
    return 20 / x;
}
```

Assign input symbol `X` and write `PC` for all three paths. For the final path, add the `ArithmeticException`-triggering condition `X == 0` and check satisfiability.

**Reference hint:** the final path has `X >= 0 ∧ X != 0`, so `X == 0` produces a contradiction; in this example the division is guarded.

### Exercise B — Computing State at the Join Point

For `chosenBranch`, draw the CFG and compute `IN` at `if (x == 2)` under:

1. **Interval** domain: `[1,1] ⊔ [3,3]`.
2. **Finite value set** domain: `{1} ∪ {3}`.
3. **Symbolic execution**: `x = ite(p,1,3)`.

Identify which domain retains the possibility `x == 2` and why the answer changes by representation.

### Exercise C — Nullness and Path Conditions

For `guardedLength`:

1. Write `MAYBE_NULL` state at entry.
2. Write states on edges `input == null` and `input != null`.
3. Write the condition for `length()` to be called **simultaneously** with `input == null`.
4. Conclude `SAT` or `UNSAT` in the model and explain.

### Exercise D — Finding a Real Counterexample

For `riskyDivision`, determine the input causing failure and run it by uncommenting the corresponding line in `main`. Record the actual exception type. Then compare with `guardedDivision` to see the effect of adding path conditions.

### Exercise E — Trade-Offs in Loops

For `countUp` in Section 7, write execution paths for 0, 1, and 2 iterations (matching inputs), then describe why enumerating all iteration counts runs into trouble. Compare with using intervals and a fixed point at the header. Solving all logic with SMT is not required.

### Exercise F — Reading a Real Warning

Choose **one real warning appearing** in your project's Java tool (such as nullness, division by 0, or taint rules). Record tool name and version, rule ID, location, commit, JDK, and classpath. Then fill out the table:

| Information | What you need to provide |
| --- | --- |
| Warning | Location, rule ID, risky condition |
| CFG | Branches leading to the flagged line |
| Data-flow | Abstract state at the use site |
| Symbolic reasoning | A simulated `PC_error` or explanation why it cannot yet be built |
| Evidence | Reproducing test, contract, or infeasibility proof |
| Conclusion | `true positive`, `false positive`, or `needs investigation` |

Do not invent rule IDs or claim a tool uses symbolic execution merely because it emits a warning. If the tool does not warn on the example, document observed limits and current configuration.

## 15. Misconceptions to Avoid

1. **"Data-flow analysis and abstract interpretation are unrelated methods."** Many data-flow analyses are concrete applications of abstract interpretation.
2. **"Symbolic execution always runs one concrete input at a time."** It uses symbolic variables and conditions to represent many inputs; *concolic* execution specifically combines concrete and symbolic execution.
3. **"Joining two branches always preserves all relations."** Interval domains can lose discrete value sets and relationships across multiple variables.
4. **"SAT automatically proves a real Java bug."** SAT only proves the constraints in the model have a solution; model fidelity and reproducibility must be checked.
5. **"UNSAT on one path means the whole program is safe."** Other paths or unexamined bug classes may still exist.
6. **"UNKNOWN means UNSAT."** UNKNOWN draws no conclusion about feasibility.
7. **"A loop running a few times in symbolic execution means it is fully verified."** Unroll bounds can miss longer paths.
8. **"Using a mathematical integer solver for Java int is always right."** Overflow and 32-bit bit-vectors must be accounted for when semantic equivalence is required.
9. **"Any tool analyzing bytecode performs symbolic execution."** Many tools use rule/data-flow analyses without necessarily invoking SMT solving.
10. **"No warnings means no risk."** Scope, dependencies, enabled rules, path bounds, and models may not cover the bug.

## 16. End-of-Lesson Self-Check Questions

1. What is a path condition and how does it differ from `IN/OUT` states at a CFG node?
2. Why can `[1,1] ⊔ [3,3] = [1,3]` introduce a spurious `x == 2` branch in `evaluate`?
3. Which abstract domain can retain `{1,3}` and rule out `2` better than the interval domain?
4. For `guardedLength`, write the constraint causing null dereference along the path calling `length()`; what is the outcome?
5. When is a `SAT` result insufficient to conclude a bug can be reproduced on the JVM?
6. Distinguish `SAT`, `UNSAT`, and `UNKNOWN` in one sentence each.
7. Why do loops typically cause data-flow to require fixed points while symbolic execution faces path explosion?
8. In what ways can abstract interpretation help symbolic execution mitigate path explosion?
9. Why must Java integer addition/subtraction be encoded using bit-vectors or an appropriate conservative model?
10. When a tool emits a seemingly wrong warning, what data should be gathered before classifying it as a false positive?
11. Why does taint analysis still need context-accurate source/sink and sanitizer models even when paired with symbolic execution?
12. Can an analysis method be simultaneously flow-sensitive yet path-insensitive? Explain briefly.

**Key takeaway:** **Data-flow analysis** propagates facts across the CFG; **abstract interpretation** defines how information approximates, merges, and converges; **symbolic execution** maintains expressions and path conditions to find or rule out concrete executions within a model. When combined thoughtfully, they allow Java static analysis tools both to cover entire programs and to supply deeper evidence for risky locations. When reading warnings, always distinguish **uneliminated risk**, **satisfiable symbolic path**, and **reproduced bug**, while documenting analysis assumptions and limits.
