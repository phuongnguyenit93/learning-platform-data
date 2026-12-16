# Time and Depth Limits and Their Impact on Detection Capability

## 1. Why Must a Symbolic Executor Have Limits?

In **symbolic execution**, instead of running a program with only one concrete input set, a tool represents inputs with **symbolic variables** and traces multiple possible branches. At each branch, it accumulates a **path condition (PC)**; a constraint solver, typically SAT/SMT, checks whether that path can be satisfied. As a result, the tool can find inputs leading to division by `0`, `null` dereference, array index out of bounds, or a sensitive data flow.

However, the number of paths can grow very quickly. Every `if`, loop, polymorphic call, exception, or new input can expand the search space. Even a single constraint-solving call can take substantial time. Therefore, tools typically set **limits on time, step count, path depth, call depth, state count, and solver resources**. These limits allow analysis to finish within acceptable durations for an IDE, build, or CI, yet they directly impact **bug detection**.

This lesson belongs to the **Symbolic Execution** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. When learning static analysis of Java source code and bytecode, keep two things in mind:

1. **Finding no bugs in a bounded analysis pass does not prove the program safe.** A bug may lie in an unexamined branch or depth.
2. **Not every incomplete result can be equated with a real bug.** A solver returning `UNKNOWN`, missing library models, or analysis ending due to timeout must be distinguished from an executable counterexample.

**Learning objectives:** recognize types of budgets, understand why deep bugs are missed, accurately read `SAT`/`UNSAT`/`UNKNOWN` statuses, evaluate time-versus-coverage trade-offs, and choose how to investigate Java warnings in the IDE, build, and CI.

## 2. Reviewing Symbolic Execution State

Consider the Java method:

```java
static int classify(int amount) {
    if (amount < 0) {
        return -1;
    }
    if (amount > 100) {
        return 1;
    }
    return 0;
}
```

Instead of assigning `amount = 17` right away, the tool can symbolize the input as `a₀` and explore states:

| Execution path | Path condition | Satisfiable? | Example input |
| --- | --- | --- | --- |
| `return -1` | `a₀ < 0` | Yes (`SAT`) | `-5` |
| `return 1` | `a₀ >= 0 ∧ a₀ > 100` | Yes (`SAT`) | `120` |
| `return 0` | `a₀ >= 0 ∧ a₀ <= 100` | Yes (`SAT`) | `17` |

A **symbolic state** can include:

- **Program counter:** the CFG node or bytecode instruction currently under inspection.
- **Symbolic environment:** mapping from variables, fields, and array elements to symbolic expressions, e.g., `result = a₀ + 1`.
- **Path condition `PC`:** conjunction of constraints along the chosen path.
- **Heap / stack state:** objects, aliasing, call frames, potentially `null` values.
- **Consumed budget:** branch count, step count, depth, elapsed time, or solver query count.

Conceptual diagram:

```mermaid
flowchart TD
    A["Entry: amount = a₀, PC = true"] --> B{"a₀ < 0?"}
    B -- "True" --> C["PC: a₀ < 0; return -1"]
    B -- "False" --> D{"a₀ > 100?"}
    D -- "True" --> E["PC: a₀ >= 0 ∧ a₀ > 100; return 1"]
    D -- "False" --> F["PC: 0 <= a₀ <= 100; return 0"]
```

Choosing true/false edges creates **candidate paths**. The solver checks whether PC is satisfiable; if `UNSAT`, the tool can drop the path. If `SAT`, there is a value model satisfying the represented constraints. A `SAT` value **does not automatically prove** all runtime behavior was modeled accurately, especially when native code, I/O, concurrency, or incompletely simulated library calls are involved.

### 2.1. Three Outcome Types of a Solver Query

| Outcome | Exact meaning | Permissible conclusion |
| --- | --- | --- |
| **`SAT`** | The formula in the model has at least one solution. | A solution exists for **the constraint model**; cross-check Java semantics to validate the bug. |
| **`UNSAT`** | The formula in the model has no solution. | The path can be discarded **if the model is faithful and assumptions hold**. |
| **`UNKNOWN` / timeout** | The solver confirmed neither SAT nor UNSAT within processing bounds. | **Must not** be treated as UNSAT, nor claimed that a bug definitely exists. |

Some tools also return *canceled*, *resource exhausted*, or solver error statuses. These must be recorded as **inconclusive**, never folded into a "safe" result.

## 3. Why Does Execution Path Count Explode?

### 3.1. Independent Branches Create Exponential Combinations

Suppose there are `k` `if` branches with independent conditions, each having two feasible outcomes. Considering all combinations, the number of paths through `k` branches can reach:

\[
P(k) = 2^k.
\]

| Independent branches `k` | Maximum combinations `2^k` |
| ---: | ---: |
| 5 | 32 |
| 10 | 1,024 |
| 15 | 32,768 |
| 20 | 1,048,576 |

These numbers are **combinatorial upper bounds assuming both branches are feasible and kept distinct**; not every program with `k` `if` statements actually produces `2^k` states. Interdependent conditions can make many combinations `UNSAT`; **state merging** can merge states at control-flow join points; a bounding policy may skip many paths.

Small example:

```java
static int flags(boolean a, boolean b, boolean c) {
    int score = 0;
    if (a) score += 1;
    if (b) score += 2;
    if (c) score += 4;
    return score;
}
```

If `a`, `b`, and `c` are independent variables, there are eight input combinations. Scaling up to 20 independent variables, exploring each combination sequentially can become expensive even though every single statement is trivial.

### 3.2. Loops Add Many Branching Possibilities

```java
static int countPositive(int[] numbers) {
    int count = 0;
    for (int number : numbers) {
        if (number > 0) {
            count++;
        }
    }
    return count;
}
```

If the array has `n` unconstrained-sign elements, the `number > 0` choices alone can create up to `2^n` branch combinations. If `n` is also unknown, the tool must have a strategy for loop counts or array lengths to avoid unbounded search expansion.

A loop does not need to be infinite: even a loop with a large bound can cause cost explosion. In particular, **a path through a bug** may require dozens or thousands of iterations before appearing.

### 3.3. Cost Growth Sources Beyond `if` and Loops

- **Polymorphic calls:** a call through an interface can resolve to multiple implementations; the wider the call graph, the more analysis branches.
- **Recursion:** each call level adds a stack frame and may open new branches.
- **Exceptions:** a call may return normally or throw modeled exception types; `try/catch/finally` adds CFG edges.
- **Heap, aliasing, and arrays:** the tool must examine multiple configurations of objects, fields, and elements.
- **Complex arithmetic constraints:** queries with nonlinear arithmetic, bit-vectors, symbolic arrays, or strings can take long solving times.
- **Libraries and frameworks:** reflection, dynamic proxies, callbacks, and environment inputs make targets and states hard to determine.

Hence, **branch count**, **state count**, and **solver time** are distinct quantities; cost cannot be predicted from lines of code alone.

## 4. Commonly Configured Limit Types

| Limit type | Common unit | What does it block? | Bug detection risk |
| --- | --- | --- | --- |
| **Total analysis time** | Seconds/minutes per file, method, job | Stops or drops remaining work when time runs out. | Unexplored paths are missed. |
| **Per-query solver timeout** | Milliseconds/seconds per query | Cancels PC checks that take too long. | Cannot classify `SAT`/`UNSAT`; path may be skipped. |
| **Path depth** | Number of edges, nodes, steps, or branches | Stops expanding when state goes too deep. | Bugs after many steps are missed. |
| **Loop unroll bound** | Iterations per loop/path | Does not examine iterations beyond the threshold. | Bugs appearing only past the threshold are missed. |
| **Call depth** | Nested call frames | Restricts expanding call chains and recursion. | Bugs deep inside helper chains may not be seen. |
| **State/path budget** | States generated or stored | Prunes branches to prevent memory exhaustion. | Traversal order strongly affects which paths get seen. |
| **Memory / PC size** | MB/GB, constraint count | Restricts state data and solver queries. | Must merge, approximate, or cancel part of the analysis. |
| **Interprocedural limit** | Methods/call contexts | Limits tracing across multiple functions. | Misses data flows to sinks or bugs inside libraries. |

**Note:** names and counting conventions have **no universal standard** across tools. "Depth = 20" may mean 20 CFG edges, 20 taken branches, 20 bytecode steps, or 20 loop unroll levels depending on implementation. Do not copy a threshold from one tool to another without reading the exact definition of that option.

### 4.1. Difference Between Global Timeout and Solver Timeout

**Global timeout** limits total time spent checking a unit of work or an entire job. It may terminate after exploring part of the states. **Solver timeout** applies individually to a query such as `PC ∧ can error occur?`. If the solver returns `UNKNOWN`, the tool may continue other paths depending on its strategy, yet the current query **has not been concluded safe**.

For example, a method with 1,000 fast queries can still exceed total time. Conversely, a very short method can exhaust nearly the entire budget due to **one hard query**. Therefore, merely increasing global analysis time does not always fix solver bottlenecks.

### 4.2. Hard Timeouts and Post-Timeout Policies

When budget runs out, a tool may:

1. **Stop and report incomplete results**, preserving previously proven bugs.
2. **Mark the state `UNKNOWN`** and reschedule it with another budget or priority.
3. **Conservatively approximate**, e.g., widening state to `⊤` in an abstract domain so dangerous possibilities are not lost; this can increase false positives.
4. **Drop or truncate paths**, running faster yet potentially increasing false negatives.

These are **possible strategies**, not a promise that every analyzer implements all four. When using a tool on a project, check its logs and documentation to see whether timeouts are logged, affect exit codes, or silently end partially.

## 5. Depth Limits Can Hide a Completely Feasible Bug

### 5.1. Bug Appearing After Many Loop Steps

```java
static void validate(int[] values) {
    if (values == null || values.length < 9) {
        return;
    }

    for (int i = 0; i < values.length; i++) {
        if (i == 8 && values[i] == 0) {
            int result = 100 / values[i]; // ArithmeticException
            System.out.println(result);
        }
    }
}
```

This is a **genuinely feasible** bug. Pick `values = new int[9]` (elements default to `0`): on the iteration where `i == 8`, the condition `values[i] == 0` is true, and `100 / 0` throws `ArithmeticException`.

If a tool unrolls the loop at most **8 iterations**, counting from `i == 0` to `i == 7`, it has not reached the **9th** iteration where `i == 8`. Not detecting division by `0` during that check **does not prove the code safe**. One must also confirm the exact meaning of the bound: some tools count loop body unrollings, while others count back-edges or symbolic steps.

| Loop-body unroll budget (counting from first iteration) | States inspected | Can hit `i == 8` bug? |
| --- | --- | --- |
| 1 iteration | `i = 0` | No |
| 4 iterations | `i = 0, 1, 2, 3` | No |
| 8 iterations | `i = 0, ..., 7` | No |
| 9 iterations | `i = 0, ..., 8` | Yes, if the path with `values[8] == 0` is explored and the model is accurate enough |

Unrolling to the 9th iteration **only creates the opportunity to detect the bug**; detection still depends on the solver, state counts, search order, and the path not being cut by another budget.

### 5.2. Branch Depth Differs from Loop Depth

```java
static int nested(int x, int y, int z) {
    if (x > 0) {
        if (y > 0) {
            if (z == 0) {
                return 100 / z; // Bug in deeply nested branch
            }
        }
    }
    return 0;
}
```

A bug exists for inputs `x = 1`, `y = 1`, `z = 0`. If the analyzer stops after two **branch decisions** from entry, it has not yet reached the third condition. If "depth" is measured in bytecode instructions rather than branch decisions, the same structure hits the threshold at a different point.

The path condition to the bug is:

```text
PC = (x > 0) ∧ (y > 0) ∧ (z == 0)
```

This PC is `SAT`, so missing the bug is not because **the path is infeasible** but because **the path was not explored deeply enough**. This is a central distinction when evaluating false negatives.

### 5.3. Call Depth Interrupts Interprocedural Analysis

```java
class Pipeline {
    static int begin(int input) {
        return parse(input);
    }

    static int parse(int input) {
        return normalize(input);
    }

    static int normalize(int input) {
        return invert(input);
    }

    static int invert(int input) {
        return 10 / input; // May divide by 0
    }
}
```

Analyzing from entry `begin(0)` must trace through calls down to `invert(0)` to see the bug. If the **call-depth limit** cuts off at `parse` or `normalize`, and the tool has no suitable *summary* of the downstream methods, the bug may be missed. However, if the tool already analyzed `invert` separately or has a summary "denominator equal to `0` causes an error," it **can** still detect the issue without expanding the entire call chain. Call depth is a limit of an **exploration strategy**, not an absolute measure of all detection capabilities.

Recursion is even harder:

```java
static int recurse(int n) {
    if (n <= 0) {
        return 1 / n;
    }
    return recurse(n - 1);
}
```

With `n = 5`, after enough calls, the program reaches `n = 0` and throws `ArithmeticException`. If the tool expands only two levels of recursion and lacks an appropriate summary, it may not reach the base case. Another analyzer might deduce the decrement rule on `n` or summarize the function without deep unrolling. Comparing two tools solely by a `max_call_depth` number is insufficient.

## 6. Which Path First: Depth, Breadth, and Risk Prioritization

When budget is finite, **exploration order** decides which paths are inspected before the tool stops. Common strategies:

| Strategy | Principle | Benefits | Limitations |
| --- | --- | --- | --- |
| **Depth-first search (DFS)** | Goes deep down one branch first. | Can hit deep bugs early if the right branch is chosen. | Can burn budget inside a loop or long path. |
| **Breadth-first search (BFS)** | Examines shallow states first. | Broadly explores short paths. | State count at large depths can blow up memory. |
| **New-path / coverage-guided priority** | Prioritizes states reaching unexplored edges or code regions. | Increases testing diversity within the same budget. | Coverage does not equal sufficient bug detection; needs good heuristics. |
| **Target-directed priority** | Focuses on divisions, dereferences, security sinks, etc. | Can find targeted bugs faster. | Risks missing non-prioritized bug classes. |
| **Randomized / seeded exploration** | Varies branch selection order or initial inputs. | Multiple runs can complement each other's paths. | Repeatability depends on seeds and environment. |

### 6.1. Illustrating How Search Order Affects Visible Bugs

```mermaid
flowchart TD
    A["Entry"] --> B{"Condition A?"}
    B -- "True" --> C["Long branch: loop with many states"]
    C --> D["Many subsequent branch decisions"]
    B -- "False" --> E{"Condition B?"}
    E -- "True" --> F["Conditional division by 0"]
    E -- "False" --> G["Safe return"]
```

If DFS always chooses the `A == true` branch first, it may exhaust its budget in the long branch without **ever examining** the buggy `A == false, B == true` branch. Another strategy might discover the shallow bug sooner. No single strategy is optimal for every program: when the bug lies deep inside a long branch, BFS priority may instead delay the critical path.

### 6.2. Distinguishing Coverage from Safety Proofs

A report may say "reached 95% of code blocks" yet still fail to explore a rare bug-triggering condition in the remaining 5%. Even at a reached line, only certain **input states** were examined. Therefore:

- **Statement coverage:** fraction of statements/nodes reached per the tool's definition.
- **Branch coverage:** fraction of branch edges or outcomes explored.
- **Path coverage:** fraction of paths explored within a **bounded and specified path scope**; with unbounded loops, the full path set can be infinite.
- **Bug reachability:** whether evidence exists of a feasible path reaching an error condition.

These metrics **do not substitute for one another**. "100% statement coverage" can still miss bugs depending on specific combinations of conditions, heap data, or states occurring only after multiple loop iterations.

### 6.3. Pruning UNSAT-Conditioned Branches Saves Resources

```java
static void impossible(int n) {
    if (n > 100) {
        if (n < 0) {
            System.out.println("Cannot run");
        }
    }
}
```

The PC at the print branch is `n > 100 ∧ n < 0`, which is unsatisfiable. If the solver proves `UNSAT`, the tool can discard the branch and allocate budget to other paths. **Pruning branches based on UNSAT proofs** differs from **dropping branches due to timeouts**: the former has semantic justification, while the latter is an exploration limit.

## 7. Solver Timeouts and the `UNKNOWN` Problem

Symbolic execution uses solvers for many purposes: determining branch feasibility, proving a bug can happen, finding sample values, or eliminating contradictory paths. A query can contain complex arithmetic, arrays, and bit-vectors.

```java
static boolean check(int a, int b, int c) {
    long expression = (long) a * b + c;
    return expression == 123456789L;
}
```

The expression involves multiplication and mixed numeric types. Depending on the model, the solver must handle bit-vector multiplication and signed type conversions. One should not assume a query is always hard just because it multiplies; actual cost depends on formula structure, extra constraints, and solver strategies. Yet this illustrates that **constraint hardness** does not scale solely with lines of code.

### 7.1. Investigation Outcomes Under Different Termination Statuses

| Status | What can be reported? | What must not be inferred? |
| --- | --- | --- |
| `SAT` with confirmed witness | Candidate path exists; bug can be reproduced if the model is faithful. | Do not assume all similar bugs were found. |
| `UNSAT` of PC combined with error condition | Error path/condition proven impossible **under the model**. | Does not apply to other unexamined paths. |
| `UNKNOWN` | Solver was inconclusive. | Must not be treated as "no bugs." |
| Solver timeout | Query exceeded time or resource thresholds. | Must not be treated as `UNSAT`. |
| Global timeout | Unprocessed states remained when analysis stopped. | Must not be treated as complete verification. |

**Report-reading rule:** a `0 bugs` field only counts **reported** bugs; it does not by itself describe unexamined paths or unsolved queries. For a complete assessment, check metrics such as explored states, truncated states, termination reason, and solver statuses if provided by the tool.

### 7.2. Why Simplifying Formulas Helps Save Budget

Suppose at a location condition `x == 0` holds, and next the branch `x > 5` is checked. Given the known PC, the new condition becomes `x == 0 ∧ x > 5`, easily recognized as unsatisfiable. Many analyzers combine **constant propagation, interval analysis, nullness analysis, and simplification** with symbolic execution to prune obvious branches before invoking an expensive SMT solver.

Combining techniques can speed up execution, yet results remain accurate only if simplifications respect **Java semantics**, such as `int` overflow, unboxing, exceptions, short-circuit `&&`, and calls with side effects.

### 7.3. Do Not Use Wrong Algebraic Conclusions to Prune Java Branches

```java
static boolean alwaysIncreases(int x) {
    return x + 1 > x;
}
```

Over mathematical integers, `x + 1 > x` is always true. In Java, with `x == Integer.MAX_VALUE`, `int` addition overflows and the expression returns `false`. If an analyzer prunes the `false` branch using unbounded integer algebra, it **wrongly eliminates a feasible path**, creating false negative risk. Bit-vector solvers or appropriate transfer rules must accurately reflect operations of the used type.

## 8. Consequences of Limits on False Negatives and False Positives

Two kinds of discrepancies are commonly discussed:

- **False negative (missed bug):** a real bug exists within expected scope yet the tool does not warn. For example: a bug occurring only after the 9th iteration, while the tool unrolls only 8 iterations with no additional proof method.
- **False positive (false alarm):** the tool warns of a bug that cannot occur under the real program and assumptions. For example: after merging states, it imagines a value combination produced by no execution path.

Resource limits can push in either direction, depending on the analyzer's policy:

| Policy when hitting a limit | Possible impact |
| --- | --- |
| Drop paths exceeding the limit | Cuts cost yet may **miss bugs** on those paths. |
| Replace unknown results with `⊤` in an over-approximating model | Retains potential risks yet may increase **false positives**. |
| Stop and emit an incomplete report | Clearly separates existing findings from unverified regions; needs follow-up action. |
| Increase budget without changing search order | May open more paths, yet does not guarantee finding all bugs or achieving best efficiency. |
| Prioritize one sink/risk category | Improves detection of prioritized bugs, may reduce coverage of others. |

**Scope is essential:** if a tool only targets bugs belonging to a specific rule set, bugs outside that set cannot be called false negatives of nonexistent rules. When evaluating quality, specify **bug class, analysis entry points, input environment, budget, and tool guarantees**.

## 9. Security Scenario: SQL Injection Path Hidden by Limits

Consider Java code illustrating multi-step user input validation:

```java
import java.sql.SQLException;
import java.sql.Statement;

class SearchService {
    static void entry(Statement statement, String userInput, int role)
            throws SQLException {
        if (role > 0) {
            validate(statement, userInput);
        }
    }

    static void validate(Statement statement, String userInput)
            throws SQLException {
        if (statement != null && userInput != null) {
            query(statement, userInput);
        }
    }

    static void query(Statement statement, String userInput)
            throws SQLException {
        // Unsafe pattern: concatenating input into SQL query.
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + userInput + "'");
    }
}
```

Suppose `userInput` receives untrusted external data. The path reaching the sensitive call is:

```text
entry
  -> role > 0
  -> validate
  -> statement != null && userInput != null
  -> query
  -> Statement.executeQuery(concatenated SQL string)
```

The condition **`role > 0` does not sanitize** dangerous data in `userInput`, and `userInput != null` only checks reference non-nullness without making it a safe SQL string. If the analyzer stops after `validate()` due to a low `max_call_depth` and lacks interprocedural summaries, it may miss the sink in `query()` even though the execution path is real.

A taint analysis combined with symbolic execution may need to:

1. Identify the **source**: `userInput` is an untrusted string under the input contract.
2. Track the value across calls `entry` → `validate` → `query`.
3. Prove the PC of `role > 0`, `statement != null`, `userInput != null` is satisfiable.
4. Identify the **sink**: `java.sql.Statement.executeQuery` receiving SQL built from direct concatenation.
5. Distinguish that the risk stems from **dynamic SQL concatenation**, not every `executeQuery` call; with JDBC, **parameterization** is the appropriate mitigation when passing values.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void safeQuery(Connection connection, String userInput)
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

**Lesson learned:** a taint path can be missed because of a **depth budget** or **missing call models**; increasing `max_call_depth` only helps in the first case and will not necessarily fix the second. Moreover, symbolic execution does not automatically label every input as tainted; many tools require corresponding source/sink definitions or security rules.

## 10. Testing Limits with a Runnable Counterexample

To distinguish the hypothesis "bug hidden by depth limit" from "infeasible path," one can construct a **witness** directly from the path condition. Reduced example failing after 9 iterations:

```java
public class DeepBugDemo {
    static void check(int[] values) {
        if (values == null || values.length < 9) {
            return;
        }
        for (int i = 0; i < values.length; i++) {
            if (i == 8 && values[i] == 0) {
                System.out.println(100 / values[i]);
            }
        }
    }

    public static void main(String[] args) {
        check(new int[9]);
    }
}
```

Running with the JDK in a separate test project:

```bash
javac DeepBugDemo.java
java DeepBugDemo
```

With input `new int[9]`, this example reaches division by `0`; `ArithmeticException` is thrown along the `i == 8` path. This is **evidence that an error path exists** for the code version above. If the analyzer does not report it, investigate budget, array support, loop conditions, entry points, and rule configuration; do not blame depth immediately without reading logs.

### 10.1. Real Counterexamples and Solver Models

A solver can return solutions for the symbolic variables of **the model**. To prove a bug reproduces in real Java, map those solutions into input data, set up corresponding heap and environment state, and **validate the execution path**. This is especially important if the model omits:

- Overflow or casts across `int`/`long`/`char`.
- `null`, autounboxing, or aliasing between references.
- Exceptions prior to the sink location.
- Call side effects, I/O data, or framework state.
- Concurrency conditions and race conditions.

Conversely, **failing to find a witness within allowed time** is not proof that every formula is `UNSAT`. Only a valid `UNSAT` conclusion or an equivalent invariant/proof eliminates paths within the proven model scope.

## 11. Tuning Budgets in IDE, Build, and CI

### 11.1. Differing Goals Across Environments

| Environment | Primary need | Budget policy to consider |
| --- | --- | --- |
| **IDE** | Fast feedback while developers edit code. | Short budget, prioritize method/file being edited, clearly show incomplete results. |
| **Local build** | Catch notable bugs before committing or creating artifacts. | Analysis fitting build time, reuse cacheable results. |
| **Pull request CI** | Block change-related bugs and maintain predictable turnaround. | Incremental analysis and clear baseline, bounded budget, separate timeout warnings. |
| **Scheduled deep scan** | Find deep bugs or rare paths across broader scope. | Larger budget, prioritize coverage, save logs and compare against prior runs. |

These are **workflow design guidelines**, not an option set supported by every tool. A tool may lack per-method budgets, incremental analysis, or symbolic path coverage output. Before configuring, read the exact options and limitations of the analyzer version in use.

### 11.2. How to Increase Limits Purposefully

Suppose a scan yields: no bugs found, yet **20% of states were truncated by loop bound**, while solver time remained low. In that case, there is justification to try **increasing the loop bound** on the relevant methods. If most time was spent in **SMT timeouts**, increasing the loop bound can worsen results; check expression simplification, solver settings, or library models first.

A systematic tuning workflow can follow this order:

1. **Define the goal:** which bug class, code area, and inputs/call paths are targeted?
2. **Read termination status:** did the scan finish normally, hit timeout, memory limit, or user cancel?
3. **Inspect truncation causes:** path depth, loop bound, call depth, state count, or solver unknown?
4. **Change one key parameter:** increase the corresponding budget while holding environment and other rules constant for comparison.
5. **Measure changed outcomes:** new states, new bugs with witnesses, elapsed time, memory, and timeout rate.
6. **Record reproducible config:** JDK, classpath, analyzer version, rule set, seed (if any), budget, and entry points.
7. **Set CI policy:** distinguish jobs *failed due to confirmed bugs* from *incomplete due to budget exhaustion*, rather than accidentally treating both as "no bugs."

Avoid setting all limits to huge values simultaneously: path counts can grow exponentially; greater depth can sometimes **reduce** overall coverage by burning all time in one region of the program.

### 11.3. What Should an Analysis Report Contain?

A **self-constructed illustrative** example, not output from a specific product:

```text
Analysis target: OrderService.validate
Termination: INCOMPLETE (global time budget reached)
Explored states: 12,480
Pruned unsatisfiable states: 4,210
Cut by depth limit: 310
Unresolved solver queries: 8
Confirmed findings: 1
```

Such a report is better than simply saying `1 finding`, because it reveals **unverified regions**. Clearly distinguish:

- **Pruned UNSAT:** paths eliminated due to contradictory constraints, assuming an accurate model.
- **Cut by depth limit:** paths not fully explored due to budget policy.
- **Unresolved solver query:** no SAT/UNSAT conclusion.
- **Confirmed finding:** the tool or workflow obtained sufficient evidence under defined criteria; the meaning of "confirmed" depends on how the tool validates witnesses.

### 11.4. Higher Coverage Does Not Mean Every Risk Drops

A scan increasing from 70% to 90% branch coverage may explore additional code areas, yet the buggy path may still lie among the unchecked ones. If post-branch path counts grow exponentially, line coverage may approach completion while **state-combination** coverage remains very low. Thus, when assessing security, prioritize noteworthy **source–sink paths** and specific error conditions rather than optimizing overall percentages alone.

## 12. Ways to Reduce Cost While Preserving Crucial Information

### 12.1. Proven Path Pruning Over Arbitrary Truncation

If a PC is proven `UNSAT`, dropping the path loses no real behavior under the model. For example, `x > 0 ∧ x < 0` has no solution for any `int` value. Conversely, dropping a path solely because it sits at index 1,001 in the queue is **budget truncation** and must be recorded as an unchecked region.

### 12.2. Combining Abstract Interpretation with Symbolic Execution

A **value range** analysis can quickly infer `index ∈ [0, 5]`; **nullness** can show a receiver is definitely non-`null`; constant propagation can simplify conditions. This allows the tool to reduce solver queries or constraints to solve. However, if merging approximations loses variable correlations, they can retain spurious states and cause false positives.

**Soundness warning:** when the goal is not missing bugs, approximations used to prune branches must be strong enough to guarantee pruned paths truly cannot happen. Never take a coarse model and infer `UNSAT` in contradiction to Java semantics.

### 12.3. State Merging

```java
static int select(boolean enabled, int x) {
    int result;
    if (enabled) {
        result = x + 1;
    } else {
        result = x - 1;
    }
    return result;
}
```

Both paths can be merged at `return`, e.g., representing the result as the conditional expression `enabled ? x + 1 : x - 1`. Merging reduces state count, yet can make **PCs and expressions more complex**, making solving harder or losing correlations if coarse approximations are used. Thus state merging is a **trade-off**, not an always-beneficial optimization.

### 12.4. Call Summaries, Invariants, and Target-Directed Checking

Instead of re-expanding an entire method body many times, an analyzer can use a **method summary** such as "`null` input throws an exception; normal return produces a `NonNull` result." For loops, **loop invariants** can describe preserved states, reducing the need to unroll every iteration. For security checks, **target-directed search** focuses on paths to sinks.

Each technique relies on specific assumptions: summaries may omit side effects, invariants may be too weak, and target prioritization may miss other bug categories. Therefore, **how information and analysis scope are managed** matters just as much as budget numbers.

## 13. Practice Reasoning About Budgets and Detection Capability

The exercises below require only reasoning on paper. Identify **which path has the bug**, **which limit may block the path**, and **what can be concluded** when analysis is incomplete.

### Exercise 1 — Counting Independent Paths

A method has 6 consecutive `if` statements. Each condition is an independent boolean input and both branches can execute. If the analysis stores every branch combination separately, what is the maximum number of paths through all 6 conditions? If states are merged after each `if`, must the actual state count still remain that high?

### Exercise 2 — Bug After the Sixth Iteration

```java
static void risky(int[] data) {
    if (data == null || data.length < 6) return;

    for (int i = 0; i < data.length; i++) {
        if (i == 5 && data[i] == 0) {
            System.out.println(1 / data[i]);
        }
    }
}
```

A tool unrolls only **5 loop-body iterations**, starting from `i = 0`. Can it find the bug via pure unrolling? Give an input that triggers the bug. At least how many iterations must be analyzed to reach the buggy branch?

### Exercise 3 — Depth Limit and Actually Feasible Path

```java
static int nested(int a, int b) {
    if (a > 0) {
        if (b == 0) {
            return 10 / b;
        }
    }
    return 0;
}
```

What is the PC reaching the division? If the tool stops after **one branch decision** with no errors reported, is that sufficient evidence to say the division is safe?

### Exercise 4 — Distinguishing `UNSAT` from `UNKNOWN`

A solver returns `UNSAT` for PC `x > 10 ∧ x < 0`, yet returns `UNKNOWN` due to timeout for another PC involving operations on symbolic arrays. Can both paths be discarded? Explain.

### Exercise 5 — Changing Search Strategy

A CFG has a left branch containing a very long loop and a right branch containing a division-by-`0` bug after two decisions. If DFS always picks left with a short budget, the bug may not be seen. What can switching to BFS improve? Why does it still not guarantee every bug will appear?

### Exercise 6 — Overflow Bug Wrongly Eliminated

```java
static boolean validate(int value) {
    return value + 1 > value;
}
```

A tool uses mathematical integer addition and concludes the `false`-returning branch is `UNSAT`. Is that conclusion right for Java `int`? Give a witness.

### Exercise 7 — Difference Between Complete Scan and Timed-Out Scan

Two scans both report `0 findings`. Scan **A** inspected all states within the configured scope with no unsolved queries; scan **B** terminated due to global timeout with 200 unprocessed states. Can the same safety claim be made for both? Does scan A prove the application has no security bugs at all?

### Exercise 8 — Tuning the Right Budget

In symbolic execution scan logs, most paths were unrolled deeply enough, yet many SMT queries ended in `UNKNOWN` due to timeout. Should we increase `loop_unroll_bound` immediately, or investigate solver time and formula hardness? Name at least two metrics to record for comparing scans before and after tuning.

### Exercise 9 — Interprocedural Taint Flow

```java
import java.sql.Statement;
import java.sql.SQLException;

static void dispatch(Statement s, String input) throws SQLException {
    next(s, input);
}

static void next(Statement s, String input) throws SQLException {
    s.executeQuery("SELECT * FROM users WHERE id = '" + input + "'");
}
```

Assume `input` is untrusted and `s != null`. If the analyzer performs only intraprocedural analysis at `dispatch` and lacks a summary for `next`, why can the SQL injection warning be missed? Is that automatically a timeout fault?

<details>
<summary>Answers and explanations</summary>

1. There are at most `2^6 = 64` branch combinations if all conditions are independent and all paths are kept separate. State merging can reduce stored state count; 64 states do not necessarily remain after merging.
2. With a 5-iteration budget, only `i = 0,1,2,3,4` are examined, not reaching `i = 5` via pure unrolling. Input `new int[6]` with all elements `0` hits `ArithmeticException` at `i = 5`. At least **6 loop-body iterations** must be unrolled, provided other budgets do not block the path and the model recognizes division by `0`.
3. PC is `a > 0 ∧ b == 0`, satisfied with `a = 1`, `b = 0`. Stopping before the second condition can miss the bug; no warning does not prove safety.
4. The first path can be discarded if PC and model are accurate, since `UNSAT` proves no solution exists. For `UNKNOWN`, it is unknown whether a solution exists, so **it must not be treated as `UNSAT`**; record the unverified region or handle under a conservative policy.
5. BFS can reach the shallow right branch earlier in this example. Yet if breadth grows too large or a bug lies deep in a branch, BFS can also exhaust its budget before detecting it; search order does not replace a safety proof.
6. Incorrect. With `value = Integer.MAX_VALUE`, `int` addition wraps around to `Integer.MIN_VALUE`, so the result is `false`. An `UNSAT` conclusion that ignores overflow is wrong for Java.
7. They cannot be stated equivalently. Scan B clearly has unprocessed states; scan A only completed **within the chosen analysis scope and model**, which does not prove all security bugs are absent. Missing rules, external environments, or incomplete models can still cause misses.
8. Investigate solver timeouts and formula complexity first; increasing loop bounds can add further load. Useful metrics to record include **number of `UNKNOWN` queries**, **timeout rate**, **total/max solver time**, **completed states**, **new bugs with witnesses**, and **peak memory** for comparison.
9. Because the sensitive sink `Statement.executeQuery` is inside `next`, an analysis that does not step into it and lacks a summary may not see source flowing to sink. The cause is **interprocedural scope/modeling**, not necessarily timeout; increasing time alone will not fix missing call graphs and summaries.

</details>

## 14. Checklist When Reading a Java Static Analysis Report

Before concluding a warning is true/false or trusting that a code region is safe, ask yourself:

| Check question | Why ask? |
| --- | --- |
| **Where did analysis start?** | A bug may appear only when called from an unselected entry point. |
| **Which limits did the tool apply?** | Different budgets can cut off different path categories. |
| **How does it measure depth?** | Branches, instructions, CFG steps, loop iterations, and call levels are not identical. |
| **Did the scan finish normally or time out?** | Incomplete results must not be presented as a complete check. |
| **Were there `UNKNOWN` solver statuses?** | Unsolved queries cannot be treated as proven safe. |
| **Were call targets or libraries unmodeled?** | Depth limits differ from missing call graphs and summaries. |
| **Does the warning have a feasible PC and witness?** | Distinguishes evidenced bugs from paths that remain only conservative possibilities. |
| **Were Java overflow, null, and exceptions considered?** | A wrong semantic model can erroneously prune feasible paths. |
| **What type of coverage metric is reported?** | Statement/branch/path coverage measure different aspects. |
| **Are IDE/build/CI configs consistent?** | Differing JDK versions, classpaths, rules, and budgets yield different reports. |

A clear investigation note for a serious finding is: **"Path X has PC Y; solver returned status Z; witness W has/has not been validated; paths A/B were cut by limit K."** This phrasing is much better than a generic "scanner clean" label when it is unclear what was actually checked.

## 15. Conclusion

**Time**, **path depth**, **loop unroll count**, **call depth**, **state count**, and **solver timeouts** are distinct limits. They make symbolic execution cost-feasible, yet also make **not detecting a bug** far different from **proving no bugs exist**. A path truncated due to budget exhaustion does not equal an `UNSAT` path; an `UNKNOWN` query is likewise not a safe outcome.

When needing to improve detection capability, first identify **the target bug and the cause of omission**, then inspect search order, loop/call bounds, library models, solver hardness, and opportunities for state simplification. Combining symbolic execution with CFGs, data flow, and abstract interpretation helps spend budgets more effectively, while always respecting Java semantics. Making incomplete analysis statuses transparent and validating witnesses helps evaluate warnings accurately, avoiding both false positives and false negatives when using tools in the IDE, build, and CI.
