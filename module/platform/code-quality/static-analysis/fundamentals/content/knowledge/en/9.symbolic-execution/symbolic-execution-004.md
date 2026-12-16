# Checking Path Feasibility with Constraint Solvers

A Control-Flow Graph (**CFG**) shows what control transitions can appear in a program. However, **having edges in a CFG does not mean every sequence of edges can be executed with a set of input data**. Two branches may require contradictory conditions, such as the same number being both greater than `10` and less than `5`. If a static analysis tool treats that edge sequence as a real execution path, it can emit **false positive** warnings.

**Symbolic execution** partially solves this problem by using symbolic expressions in place of unknown input values, accumulating branch conditions into a **path condition**, and asking a **constraint solver** (typically an SMT solver) whether an input exists that satisfies all conditions.

This lesson belongs to the **Symbolic Execution** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The ability to determine path feasibility supports rules detecting division by `0`, out-of-bounds access, `null` dereferences, and certain dangerous data flows. It also helps explain why Java tools analyzing source code or bytecode can provide bug witnesses, suppress false alarms, or hit limits when running in the IDE, build, and CI.

## 1. A Path on the CFG Differs from a Feasible Execution Path

Consider the Java program:

~~~java
static int inspect(int x) {
    if (x > 10) {
        if (x < 5) {
            return 100 / (x - 3);
        }
    }
    return 0;
}
~~~

The CFG of the two `if` statements can depict the path:

~~~mermaid
flowchart TD
    E([Entry]) --> D1{"x > 10?"}
    D1 -->|true| D2{"x < 5?"}
    D1 -->|false| R0["return 0"]
    D2 -->|true| R1["return 100 / (x - 3)"]
    D2 -->|false| R0
    R1 --> X([Exit])
    R0 --> X
~~~

In terms of **graph connectivity**, there is a path `Entry → D1(true) → D2(true) → R1`. Yet to execute this path, `x` must simultaneously satisfy:

~~~text
x > 10
x < 5
~~~

No Java integer satisfies both conditions. That path is **infeasible**. If a check relies solely on the CFG and reports a division risk at `R1` without examining branch conditions, the report can be misleading.

Conversely, a path may exist and satisfy constraints yet occur only for special inputs. The solver helps locate such inputs instead of guessing manually.

### Three Concepts to Distinguish

| Concept | Question | Example |
| --- | --- | --- |
| **CFG path** | Can nodes be connected using the constructed edges? | `D1(true) → D2(true)` is an edge sequence in the diagram. |
| **Feasible path** | Is there a valid input and execution state that traverses this exact edge sequence? | `x > 10 ∧ x < 5` is infeasible. |
| **Feasible bug** | Is there a feasible path reaching buggy behavior under Java semantics? | Requires both reaching the division and denominator equal to `0`. |

Path conditions provide evidence for the second question. To answer the third, the tool must also model the **error-triggering condition**, such as a `0` denominator, a `null` receiver, or an out-of-bounds array index.

## 2. Symbolic State and Path Condition

A simple symbolic execution state can be written as:

~~~text
State = (location, environment, pathCondition)
~~~

- **location**: current node or instruction in the CFG/IR.
- **environment** (symbolic environment): mapping from program variables to expressions over symbolic inputs.
- **pathCondition**, abbreviated **PC**: logical expression comprising constraints that must hold to reach the current location along chosen branches.

Suppose input `x` is unknown. We assign symbol `X` to the value of `x` at method entry:

~~~text
Initial environment:
    x ↦ X

Initial PC:
    true
~~~

When traversing `if (x > 10)`:

- Taking the **true** edge: add `X > 10` to PC.
- Taking the **false** edge: add `X <= 10` to PC.

If the true edge of the first condition is taken and then the true edge of `if (x < 5)` is taken, PC becomes:

~~~text
PC = (X > 10) AND (X < 5)
~~~

**The solver does not run the Java program.** It checks the logical formula constructed from the program. Therefore, the correctness of the result depends on how accurately the tool encoded Java instructions and conditions.

### Case with Assignments

~~~java
static boolean check(int input) {
    int a = input + 2;
    if (a > 7) {
        return a == 10;
    }
    return false;
}
~~~

With input symbol `N`:

~~~text
input ↦ N
a     ↦ N + 2

Branch a > 7:
    PC = (N + 2 > 7)

Branch return a == 10 returning true:
    PC = (N + 2 > 7) AND (N + 2 == 10)
~~~

The second PC is **satisfiable** with `N = 8`. The variable `a` does not need to be a constant in the analyzer; the expression `N + 2` describes all corresponding values.

When a variable is reassigned, the symbolic environment is updated so subsequent reads use the **new expression**. With an SSA (*Static Single Assignment*) model, different assignments can carry versioned names `a_0`, `a_1`, etc.; the idea remains tracking the relationship between inputs and values at the point under inspection.

## 3. Complete Example: One Infeasible Path and One Real Bug

Use the method:

~~~java
public final class PathDemo {
    public static int evaluate(int x) {
        if (x > 10) {
            if (x < 5) {
                return 100 / (x - 3);  // A: infeasible path
            }
        }

        if (x > 0) {
            int divisor = x - 2;
            if (divisor == 0) {
                return 100 / divisor;  // B: can divide by 0
            }
        }

        return 0;
    }
}
~~~

We analyze the two warning targets **A** and **B** independently.

### 3.1. Path to A

To reach A, both the outer condition `x > 10` and inner condition `x < 5` must be true:

~~~text
PC_A = (X > 10) AND (X < 5)
~~~

The solver reports `UNSAT`: no satisfying input exists. No normal Java execution path passes through both branches to A. Thus, the error at division A **cannot arise via this code path**, regardless of whether some value makes `x - 3 == 0`.

This has direct significance for static analysis tools: once an `UNSAT` proof aligned with semantics and assumptions is obtained, the tool can **prune the infeasible branch** when searching for bugs.

### 3.2. Path to B

To reach B, the program must proceed past the first `if` block, then choose:

~~~text
x > 0
divisor = x - 2
divisor == 0
~~~

Because block A is infeasible, no normal completion path terminates the method before the second condition. The key constraints for B are:

~~~text
PC_B = (X > 0) AND (X - 2 == 0)
~~~

The solver reports `SAT` with a solution:

~~~text
X = 2
~~~

Verifying by tracing the Java code:

1. `x = 2`: `x > 10` is false, skips the first `if` block.
2. `x > 0` is true, enters the second block.
3. `divisor = 2 - 2 = 0`.
4. `divisor == 0` is true.
5. `100 / divisor` is integer division by `0` and throws `ArithmeticException`.

This is a concrete **counterexample** input for the property "the method does not divide by `0`." The tool can use `x = 2` as data to verify or construct a test case.

| Target | Main path condition | Solver result | Interpretation |
| --- | --- | --- | --- |
| A | `X > 10 ∧ X < 5` | **UNSAT** | No input reaches A along the examined path. |
| B | `X > 0 ∧ X - 2 = 0` | **SAT**, e.g. `X = 2` | An input reaches B and causes division by `0`. |

> `SAT` is a result for the **encoded formula**. To determine whether this is a real bug, one must cross-check the solution against Java semantics, environmental conditions, and relevant calls or program state. The example above uses only integers and simple branches, so it can be verified directly.

## 4. What Do SAT/SMT Solvers Answer?

Constraint solvers commonly referenced in symbolic execution:

- **SAT solver** solves whether a Boolean formula is satisfiable.
- **SMT solver** (*Satisfiability Modulo Theories*) extends satisfiability checking with theories such as integers, bit-vectors, arrays, floating-point/reals, or uninterpreted functions, depending on solver support.

Java code contains `int`, `long`, addition, comparisons, arrays, and references. For such expressions, SMT is usually more convenient because each operation does not have to be manually reduced into Boolean variables at the lesson level.

### Three Statuses to Read Accurately

| Response | Meaning for the queried formula | Action for tool/reader |
| --- | --- | --- |
| **SAT** | At least one variable assignment satisfies the formula | Extract the *model* if available, cross-check the path, and reproduce the bug. |
| **UNSAT** | No assignment satisfies the formula under the encoded theories and assumptions | Can prune the corresponding path **within the scope of the model**. |
| **UNKNOWN** | Solver could not determine SAT or UNSAT for this query | Must not be treated as proof of infeasibility; proceed cautiously or try another strategy. |

`UNKNOWN` can result from time/resource limits, overly complex formulas, or solver capabilities. Some interfaces also distinguish **timeout**, query errors, or incomplete solver responses. None of these are synonymous with `UNSAT`.

**A solver returning SAT does not mean every corresponding path is buggy.** If a query only checks the PC of a branch, it only confirms that the branch can be reached. To conclude risk at an instruction, one must add the **error condition** and model that instruction's behavior.

## 5. SMT-LIB Example for Conditions on Java int

For Java `int`, integers are **32-bit signed** and addition/subtraction/multiplication have 32-bit overflow rules. An appropriate encoding uses **32-bit bit-vectors**, rather than defaulting to unbounded mathematical integers.

SMT-LIB snippet illustrating query B (`x > 0` and `x - 2 == 0`):

~~~smt
(set-logic QF_BV)
(declare-fun x () (_ BitVec 32))
(assert (bvsgt x #x00000000))
(assert (= (bvsub x #x00000002) #x00000000))
(check-sat)
(get-model)
~~~

- `(_ BitVec 32)` represents a 32-bit vector.
- `bvsgt` is **signed greater-than** comparison.
- `bvsub` is bit-vector subtraction.
- `#x00000002` is a 32-bit bit-vector constant with value `2`.

A satisfying model is `x = #x00000002` (corresponding to `2`). In SMT-LIB, `get-model` is only valid when the solver is in a state supporting model retrieval; the snippet above illustrates the query, **not output from running a solver within this lesson**.

Path A can be encoded as:

~~~smt
(set-logic QF_BV)
(declare-fun x () (_ BitVec 32))
(assert (bvsgt x #x0000000a))
(assert (bvslt x #x00000005))
(check-sat)
~~~

This formula is unsatisfiable because `x` cannot simultaneously be greater than `10` and less than `5` under signed comparison.

### Why Must We Pay Close Attention to Exact Java Types?

~~~java
static boolean overflowExample(int x) {
    int next = x + 1;
    return x == Integer.MAX_VALUE && next < 0;
}
~~~

In Java, if `x = 2147483647` (`Integer.MAX_VALUE`), then `x + 1` overflows to `-2147483648` (`Integer.MIN_VALUE`). The expression returns `true`.

If a tool encodes `x + 1` as **unbounded** mathematical integer addition, it may wrongly conclude that `next < 0` is impossible when `x` equals the maximum value. Modeling overflow inaccurately can lead to **spurious UNSAT** and miss an actually feasible path.

Other Java details also need accurate modeling: integer division and remainder (including division by `0`), casts, bit shifts, `null` values, arrays, expression evaluation order, and calls with side effects.

## 6. How Does the Solver Handle Branches, Assignments, and Paths?

A conceptual symbolic executor can work as follows:

~~~text
worklist = { state at Entry, PC = true }

while worklist is non-empty and analysis budget remains:
    state = pick a state
    instruction = instruction at current location

    if instruction is an assignment:
        update variable's symbolic expression
        advance state to next instruction

    if instruction is a condition C:
        truePC  = state.PC AND symbolic(C)
        falsePC = state.PC AND NOT symbolic(C)

        for each branch:
            ask solver whether branch PC is feasible
            if SAT: add branch state to worklist
            if UNSAT: no need to explore that branch
            if UNKNOWN: apply conservative policy

    if instruction has bug risk:
        ask solver whether PC AND error_condition is satisfiable
        if SAT: extract model as candidate counterexample

    if instruction ends path:
        record result or appropriate trace
~~~

This is **educational pseudocode** and does not yet include the heap, exceptions, multithreading, dynamic calls, loop bounds, recovery from `UNKNOWN`, or handling every JVM instruction.

### How Are Paths Formed?

~~~mermaid
flowchart TD
    EN["Entry: PC = true"] --> C1{"Condition C1?"}
    C1 -->|"true: PC ∧ C1"| T["True branch state"]
    C1 -->|"false: PC ∧ ¬C1"| F["False branch state"]
    T --> ST{"Solver: SAT?"}
    F --> SF{"Solver: SAT?"}
    ST -->|SAT| ET["Continue true branch"]
    ST -->|UNSAT| PT["Prune branch"]
    SF -->|SAT| EF["Continue false branch"]
    SF -->|UNSAT| PF["Prune branch"]
~~~

If PC is no longer satisfiable after adding a condition, there is no need to spend budget exploring deeper along that path. This is called **path pruning** (discarding infeasible paths). However, the number of remaining paths can still be large.

### Query Optimizations

Practical analyzers may:

- Maintain solver state incrementally (*incremental solving*) instead of rebuilding all constraints at each branch.
- Use `push`/`pop` to add and retract assumptions while exploring branches.
- Cache duplicate query results or simplify expressions before invoking the solver.
- Use value range, nullness, or data-flow information to rule out some branches without calling the full solver.
- Merge or summarize states where different paths rejoin.

These choices balance **precision** against **time and memory**; no single algorithm suits every program.

## 7. Checking Whether a Path Has an Exception or Null Dereference

For division:

~~~java
int quotient = numerator / denominator;
~~~

A typical error condition is:

~~~text
PC AND (denominator == 0)
~~~

For Java `int`/`long`, dividing by `0` throws `ArithmeticException`. If `PC ∧ denominator == 0` is **SAT**, the solver can supply an input leading to the risky division, assuming all prior steps were modeled accurately.

For a method call:

~~~java
String cleaned = input.trim();
~~~

The dereference error condition can be modeled as:

~~~text
PC AND (input == null)
~~~

Yet ruling out the error path requires considering **branch conditions** as well. For example:

~~~java
if (input == null) {
    return "";
}
return input.trim();
~~~

To reach `trim()` via normal flow, we must take the `false` branch of `input == null`, so:

~~~text
PC_at_trim = (input != null)
Check_NPE  = (input != null) AND (input == null)
Result     = UNSAT
~~~

This error path is infeasible. The tool can refrain from issuing an NPE warning at `trim()` if its model scope is sufficient to prove this.

### Short-Circuit Condition Evaluation

~~~java
if (input != null && input.length() > 3) {
    process(input);
}
~~~

Java only invokes `input.length()` when `input != null` is true. If an analyzer ignores the **short-circuit** rule of `&&` and evaluates both sides unconditionally, it may hallucinate an NPE path that never actually happens.

To check `input.length()` in isolation, PC must already contain `input != null`. Adding error condition `input == null` then yields an unsatisfiable formula.

For `||`, the right-hand side is evaluated only if the left-hand side is false. Accuracy of the CFG model and constraint expressions is just as important as the solver's solving power.

## 8. Limits When Checking Real Java Programs

Constraint queries over a few integer variables as in the examples are usually straightforward. Real programs contain harder constructs:

| Construct | Challenge for symbolic executors |
| --- | --- |
| **Loops** | Can generate infinitely many paths or ever-longer state chains without bounds/summaries. |
| **Interprocedural calls** | Require analyzing callee bodies, summaries, or appropriate assumptions about call effects. |
| **Heap and aliasing** | Multiple references may point to the same object; updating one field affects aliased paths. |
| **Arrays and collections** | Need models for indices, lengths, bounds, contents, and sometimes library contracts. |
| **Strings and regex** | Constraints on concatenation, lengths, and pattern matching can be complex. |
| **Reflection, native code, I/O** | Behavior is hard to deduce solely from available code; may require summaries or assumptions. |
| **Multithreading** | Must consider interleavings, shared state mutations, synchronization, and concurrency hazards. |
| **Exceptions** | Must model throw/catch edges, `finally`, and resource cleanup. |

Some tools choose **branch limits**, **depth limits**, **time limits**, or loop *unroll* counts. When a limit is hit, they may stop exploring the path or use approximations; in that case **finding no bugs does not prove bugs do not exist**.

### Path Explosion

If there are `n` independent `if` statements, each with two choices, a rough count gives up to about `2` to the power `n` branch combinations. Not all combinations are feasible; the solver can prune many paths, yet the remaining count can still be large.

For example, with `20` independent Boolean branches, there can be over one million combinations. An analyzer visiting each path separately struggles to meet interactive IDE latency or CI build times.

Mitigation strategies include early infeasible-path pruning, sharing conditions, method/loop summaries, state merging, heuristics prioritizing paths to suspicious locations, and combining with **abstract interpretation**. Each strategy trades off coverage and precision.

### SAT Under a Simplified Model Is Not Necessarily a Real Bug

Suppose a tool does not know an API returns a **guaranteed non-null** value. It may model the result as an arbitrary reference and find a solution `result == null`. That is a solution of the **model lacking a contract**, not necessarily an input that can produce that result in reality.

When evaluating a finding, inspect **assumptions about libraries, annotations, frameworks, and environment state**. The solver only verifies the input formula; it does not verify that the formula faithfully describes the real world.

## 9. Feasible Paths and False Positives / False Negatives

Solver-based path checking often reduces **false positives** caused by combining contradictory branches. Still, results must be read within the examined scope:

- **UNSAT** with accurately encoded PC and error condition: refutes **that specific error path**. It does not prove all other paths safe.
- **SAT** with PC and error condition: yields a **bug-triggering input candidate** in the model. Check reproducibility and assumptions about libraries/system.
- **UNKNOWN / timeout**: inconclusive regarding feasibility. Must not be silently turned into "safe."
- **No reports**: may be because no error paths remain, or because the tool did not explore fully, lacked models, hit resource limits, or did not have the rule enabled.

A **false positive** is a reported error that cannot occur in the real context. A **false negative** is a real bug that goes unreported. An analyzer striving to be *sound* within stated assumptions may report conservatively when the solver is uncertain; this typically increases the warnings requiring triage.

Conversely, if a tool treats unexplored paths as nonexistent, it can miss bugs. Therefore, distinguish **failing to prove feasible** from **having proven infeasible**.

## 10. From Solver to Diagnostic Results in IDE, Build, and CI

When analyzing Java source code, a tool may convert AST to CFG/IR and build path formulas. When analyzing `.class` bytecode, it uses JVM instructions, jump edges, and exception handler tables to construct corresponding states. Both can integrate a solver, yet differ in source-line mapping, type information, library contracts, and modeling detail.

A practical finding typically needs:

1. **Error location**: file, line, method, or bytecode offset.
2. **Rule**: e.g., potential division by `0` or `null` dereference.
3. **Path evidence**: chosen branches and relevant values/relations.
4. **Witness** if available: e.g., `x = 2` leading to division by `0`.
5. **Scope limits**: assumptions on parameters, libraries, environment, and analysis scope.

An illustrative report for the `PathDemo.evaluate` example:

~~~text
PathDemo.evaluate(int)
Finding: Possible division by zero
Location: return 100 / divisor
Path: x > 0 -> divisor = x - 2 -> divisor == 0
Constraint result: SAT
Example input: x = 2
Impact: java.lang.ArithmeticException
~~~

This is an **illustrative format**, not verbatim output from a specific tool. Not every analyzer provides models or path traces in its UI.

In the IDE, developers inspect the path trace and fix the logic; in build/CI, teams may choose which rules block builds, track new findings, and document justified suppressions. Warnings between environments can differ if JDK versions, classpaths, plugins, rule sets, analysis budgets, or library models differ.

## 11. Practical Workflow to Verify a Warning

When seeing a warning like "possible division by `0`" or "possible `null` dereference":

1. **Identify the trigger point**: which division, call, array access, or security sink is flagged?
2. **List conditions needed to reach it**: from CFG/trace, record `true/false` branches in order.
3. **Substitute assignments with symbolic relations**: e.g., `divisor = x - 2`; pay attention to numeric types and overflow.
4. **Add the error condition**: `divisor == 0` or `receiver == null`.
5. **Classify the result**: SAT with model, UNSAT for that specific path, or UNKNOWN if inconclusive.
6. **Verify under Java semantics**: check whether calls can throw exceptions, short-circuiting, contracts, aliasing, and external data.
7. **Fix the root cause and rerun**: check all paths that can reach the sink. If a false alarm, document the reason clearly and suppress selectively per project process.

Avoid modifying code solely to silence the tool. If division can actually receive `0`, determine the business semantics for that case (return an error, default value, reject input, or another rule), then update the code accordingly.

## 12. Exercises with Answers

### Exercise 1: contradictory path

~~~java
if (x > 7) {
    if (x < 3) {
        fail();
    }
}
~~~

**Question:** Does any `int x` reach `fail()`?

**Answer:** No. `PC = (x > 7) ∧ (x < 3)` is `UNSAT`. The path in the CFG is infeasible.

### Exercise 2: finding a witness

~~~java
if (x >= 0 && x < 3) {
    if (x == 2) {
        report();
    }
}
~~~

**Question:** Can `report()` execute? Give a solution.

**Answer:** Yes. `x = 2` satisfies `x >= 0`, `x < 3`, and `x == 2`, so PC is `SAT`.

### Exercise 3: value inferred from assignment

~~~java
int divisor = x - 4;
if (x > 0 && divisor == 0) {
    return 10 / divisor;
}
~~~

**Question:** Which input leads to division by `0`?

**Answer:** `x = 4`. From `divisor = x - 4` and `divisor == 0` it follows that `x = 4`; `x > 0` also holds. Division by `0` lies on a feasible path.

### Exercise 4: short-circuit condition

~~~java
if (name != null && name.length() > 0) {
    use(name);
}
~~~

**Question:** Must we consider `name.length()` being called when `name == null`?

**Answer:** No. Java evaluates `&&` with short-circuiting; the right-hand side is called only after `name != null` is established. Constraints requiring both reaching `length()` and `name == null` are unsatisfiable.

### Exercise 5: difference between mathematical integers and Java int

~~~java
int next = x + 1;
if (x == Integer.MAX_VALUE && next < 0) {
    warning();
}
~~~

**Question:** How might a solver modeling `int` as unbounded integers reach a wrong conclusion?

**Answer:** It might think `next` is always greater than `0` when `x` is a large positive number, and report `UNSAT`. With Java `int` overflow, `x = Integer.MAX_VALUE` makes `next = Integer.MIN_VALUE`, so the path is **SAT**. Appropriate 32-bit semantics must be encoded.

### Exercise 6: solver returns UNKNOWN

**Question:** If the solver times out and returns `UNKNOWN` for a path to a sink, can it be ignored because "no solution was found"?

**Answer:** No. `UNKNOWN` confirms neither satisfiability nor unsatisfiability. The tool must choose a policy suited to coverage goals: record uncertainty, apply complementary analysis, or emit a conservative warning.

## 13. Key Takeaways

**The CFG shows which paths are structurally connectable; PC describes conditions to actually traverse that path; the solver checks whether those conditions are satisfiable.** In symbolic execution, assignments update symbolic expressions, branches add constraints, and error conditions are checked together with PC. `UNSAT` refutes a path in the model, `SAT` supplies a candidate witness, while `UNKNOWN` yields no conclusion.

Path feasibility checking helps reduce false alarms in Java static analysis and aids in finding bug-inducing inputs. To apply it properly, one must preserve data-type semantics (especially `int` overflow), handle calls/exceptions, inspect solver limits, and understand that **weaknesses in the model cannot be automatically fixed by the solver**. This forms the foundation for evidence-based finding evaluation in the IDE, build, and CI.
