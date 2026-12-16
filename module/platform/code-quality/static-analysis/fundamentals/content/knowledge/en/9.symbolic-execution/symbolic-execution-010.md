# Distinguishing Inferred Inputs from Execution-Confirmed Defects

In **symbolic execution**, a static analysis tool can replace concrete inputs with **symbolic variables**, follow program branches, and produce **path constraints**. An SMT/SAT solver can find a set of values satisfying those constraints. Yet there is a critical difference: **an input inferred by the solver** is a *candidate capable of triggering behavior under the analysis model*; **an execution-confirmed defect** has evidence that the actual program ran with a specific input, version, and environment and exhibited the behavior under inspection.

This lesson belongs to the **Symbolic Execution** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The goal is to use Java source/bytecode analysis results accurately: understand the control flow and data flow leading to a warning, evaluate tool assumptions, detect false positives, and turn bug candidates into reliable tests in the IDE, build, or CI.

After this lesson, you will be able to:

- Distinguish **path condition**, **constraint-satisfying model**, **test input**, and **defect observation evidence**.
- Explain the meanings of **SAT**, **UNSAT**, and **UNKNOWN** results within model scope and solving limits.
- Walk step by step through a Java example with an input inferred from constraints, then confirm it with JUnit.
- Recognize when mathematical models, environment/frameworks, call paths, or analysis depth prevent an inferred input from triggering a real bug.
- Classify results with justification: candidate, reproducible, non-reproducible, or insufficient evidence.

## 1. Four Things That Must Be Distinguished

| Concept | What do you have in hand? | Permissible conclusion |
| --- | --- | --- |
| **Symbolic path** | Sequence of branches and expressions showing conditions required to follow that path | The path **may be feasible in the model** if constraints have a solution |
| **Solver model** | A value assignment to symbolic variables satisfying the formula sent to the solver, e.g., `count = 1` | This is a **candidate input**, not yet proof the application actually ran that path |
| **Verification execution** (*replay / concrete execution*) | Build, input data, environment, logs/traces, and real run output | Establishes **what the application exhibited** under test conditions |
| **Confirmed defect** | Reproducible behavior **plus** grounds showing that behavior violates a contract, requirement, or safety property | Evidence of a **defect within test scope**; impact/security severity still requires separate assessment |

A test that actually throws an exception is **evidence that the exception occurred**. However, it does not automatically prove a bug: some APIs intentionally throw `IllegalArgumentException` upon invalid input. To call it a **defect**, observed behavior must be checked against the **expected specification**.

Conversely, the solver reporting `SAT` and generating an input does not mean the target program was executed. The solver only proved that **the modeled constraints** have a solution under the chosen mathematical or bit-vector semantics.

## 2. Where Does Symbolic Execution Reason From?

Suppose a method accepts `int amount` and `int count`. In normal execution, Java runs with concrete values, e.g., `amount = 12`, `count = 3`. In symbolic execution, the analyzer uses unknown symbols `A`, `C` to represent inputs.

A **symbolic state** can hold:

- **Control location:** statement/bytecode under inspection, current call path.
- **Symbolic environment:** Java variables mapped to expressions over `A`, `C`, or fresh symbolic values.
- **Path condition** `PC`: formula that must hold to traverse the chosen branch sequence.
- **Heap/alias state (if any):** references, fields, array elements, objects, and pointer relations.
- **Exception or outcome info:** normal state, error-throwing path, conditions reaching a sink.

At the start of an unconstrained method, one usually sets:

\[
PC_0 = \mathrm{true}
\]

Upon reaching `if (count >= 0)`, one path gets `C \ge 0`; the other gets `C < 0`. The tool can send each path's formula to the solver to see whether it is **feasible in the model**.

```mermaid
flowchart TD
    A[Symbolic inputs A and C] --> B{if condition}
    B -->|True branch| C[Add condition to PC]
    B -->|False branch| D[Add negation to PC]
    C --> E[Solve constraints]
    D --> E
    E --> F{Result}
    F -->|SAT| G[Candidate input]
    F -->|UNSAT| H[Eliminate path in model]
    F -->|UNKNOWN| I[Inconclusive]
    G --> J[Replay on real build]
    J --> K[Observe and compare against spec]
```

**Not every analyzer solves every path.** Tools can limit branch counts, call depth, loop counts, solver time, or check only certain properties. Hence "no input found" can reflect **search bounds**, not proof that the program has no defects.

## 3. Java Example: Solver Finds an Input Leading to Division by 0

Consider an intentionally flawed method:

```java
final class Pricing {
    static int costPerRemainingItem(int total, int items) {
        if (total < 0 || items < 0) {
            throw new IllegalArgumentException("negative input");
        }

        int remaining = items - 1;
        return total / remaining;
    }
}
```

Suppose the business requirement is: **the function must explicitly handle all non-negative inputs**, never unexpectedly throwing `ArithmeticException` when remaining items equal 0. The method checked for negative numbers, yet failed to handle `items == 1` before dividing.

### 3.1. Replacing Parameters with Symbols

Set `T` as the symbolic value for `total` and `N` for `items`. Initially:

\[
PC = \mathrm{true}
\]

To reach the division via normal flow, `total < 0 || items < 0` must be **false**:

\[
PC_1 = (T \ge 0) \land (N \ge 0)
\]

After `remaining = items - 1`, the symbolic value of `remaining` is:

\[
R = N - 1
\]

Integer division `total / remaining` throws `ArithmeticException` due to **zero denominator** if:

\[
R = 0
\]

Thus the path to the division-by-0 event has constraint:

\[
PC_{\mathrm{error}} =
(T \ge 0) \land (N \ge 0) \land (N-1=0)
\]

### 3.2. Solver Returns a Solution

The formula above is satisfiable, for example:

```text
SAT
total = 12
items = 1
remaining = 0
```

Value `12` is simply one choice made by the solver for `T`; any non-negative `total` fits this constraint. The **bug-deciding** value is `items == 1`.

At this point, we have a **candidate counterexample**: if method reachability and execution semantics match the model, running Java with `(12, 1)` reaches division by 0. We **do not yet have** evidence that the application ever executed that call.

### 3.3. Explainable Trace

| Step | Candidate state/condition | Outcome in model |
| --- | --- | --- |
| Enter method | `T = 12, N = 1` | Inputs match `int` type |
| Guard | `T >= 0 && N >= 0` | Does not throw `IllegalArgumentException` |
| Compute `remaining` | `N - 1 = 0` | Denominator becomes 0 |
| `total / remaining` | `12 / 0` | Under Java integer division semantics, throws `ArithmeticException` |

A good SAST report should show the reader **division location**, **constraint chain**, and **suggested input**. Writing only "possible division by zero" without a path makes verification harder.

## 4. Confirming by Running Java and JUnit

To turn a **candidate** into an **observed event**, run the **exact implementation** with the corresponding input. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class PricingTest {
    @Test
    void reproducesArithmeticExceptionForOneItem() {
        assertThrows(
                ArithmeticException.class,
                () -> Pricing.costPerRemainingItem(12, 1));
    }
}
```

If the test runs **against the `Pricing` code above**, it confirms that `costPerRemainingItem(12, 1)` genuinely throws `ArithmeticException`. In Java, dividing two integers with denominator 0 triggers this exception. This is **concrete dynamic evidence**, independent of the fact that a solver previously inferred `(12,1)`.

Keep three questions separate:

1. **Is the behavior reproducible?** For the code above, the test proves `ArithmeticException` occurred.
2. **Does it violate requirements?** This can only be called a defect if the contract of `costPerRemainingItem` requires handling `items == 1` differently.
3. **What is the actual impact?** Does any real request or call path pass this value to the method? Is the exception caught at a higher layer? Does it cause disruption, data leakage, or merely reject valid input?

If requirements specify `items > 1`, the method should **enforce a clear precondition**, e.g.:

```java
static int costPerRemainingItem(int total, int items) {
    if (total < 0 || items <= 1) {
        throw new IllegalArgumentException(
                "total must be nonnegative and items must be above one");
    }
    return total / (items - 1);
}
```

Then `items == 1` is **intentionally** rejected, and tests should assert `IllegalArgumentException` per the new contract. If business logic must **allow** `items == 1`, the solution must define the meaning of the result when zero items remain; one cannot pick a return value arbitrarily without understanding requirements.

### Minimum Evidence Package When Confirming

- Commit or build hash, JDK version, and execution configuration.
- Input values used, including how invoked via API, test, or caller.
- Runnable test/harness; if needed, seed data and environment setup steps.
- Exception/stack trace or failing assertion, plus exact traversed code location.
- Violated contract or invariant, and contextual impact classification.

An `assertThrows(...)` assertion used in a **reproduction test** intentionally **expects the exception**, so a "green" test does not mean the program has no bugs. It only shows the behavior occurred as the test described. To verify a **fix**, a test representing the expected post-fix behavior and appropriate boundary cases is required.

## 5. SAT, UNSAT, UNKNOWN Are Not Equivalent to Three Bug Severity Levels

When a solver receives a constraint formula, it can return:

| Result | Meaning within the solver problem scope | What not to infer |
| --- | --- | --- |
| **SAT** (*satisfiable*) | At least one assignment satisfies the encoded constraints | The real program ran, the bug reproduced, or a vulnerability is exploitable |
| **UNSAT** (*unsatisfiable*) | No solution exists for **the formula sent to the solver** under chosen semantics | No bugs exist across all paths, inputs, versions, and environments |
| **UNKNOWN** | Solver proved neither SAT nor UNSAT under current capability/limits | Path is definitely safe or definitely buggy |

Example constraint:

\[
(x > 5) \land (x < 0)
\]

is **UNSAT** for ordinary integers. It cannot describe a value `x` satisfying both conditions. Yet if a tool inspects only paths up to depth 10 branches and reports no counterexamples, that **is not equivalent** to the solver proving all paths are bug-free.

A **SAT** result must also be checked against the **solution space**: a solver may output symbolic values outside the Java type domain if the model lacks type bounds, or values valid only under library stubs. If the solver returns a model involving objects, strings, or the heap, reconstructing it as runtime input can be harder than printing a number.

### Distinguishing Conclusions by Scope

- **"SAT for path P"**: path P has a solution in the modeled formula.
- **"Path P executed in unit test"**: dynamic evidence followed P on a specific build/test.
- **"No error path found"**: the tool may have exhausted its search budget or lacked models.
- **"UNSAT of all error paths within a fully modeled scope"**: can support stronger guarantees, provided scope, assumptions, semantics, and proof limits are stated explicitly.

Do not use a blanket **"proven safe"** if in fact there are only a few UNSAT results for branches the tool happened to explore.

## 6. Java Semantics Can Make Inferred Inputs Wrong If the Model Is Inaccurate

A major risk in symbolic execution is accurately solving the **wrong formula**. The tool may have encoded an operation or API differently from real Java runtime behavior.

### 6.1. `int` Overflow: Mathematical Integers Differ from 32-Bit Bit-Vectors

Consider:

```java
static boolean wrapsAround(int x) {
    return x + 1 <= x;
}
```

If `x` is treated as an **unbounded mathematical integer**, `x + 1 <= x` is **UNSAT**. Yet Java `int` is 32-bit signed and normal addition overflows under Java semantics. With:

```java
wrapsAround(Integer.MAX_VALUE); // true
```

`Integer.MAX_VALUE + 1` becomes `Integer.MIN_VALUE`; the condition is `true`. Therefore, symbolic execution aiming to recognize this path accurately must model **fixed-width Java integers**, e.g., using **32-bit bit-vectors with signed comparisons**, or an equivalent overflow-aware encoding.

This is where an oversimplified model can cause **false negatives** (missing real paths). Conversely, a mathematical model allowing values above `Integer.MAX_VALUE` as an `int` input can generate a "candidate" that cannot be passed directly into a Java program.

### 6.2. Integer Division, Floating-Point, and Exceptions

- For Java integers, division by 0 throws `ArithmeticException`.
- For IEEE 754 `float`/`double` division, dividing by 0 typically yields `Infinity`, `-Infinity`, or `NaN` depending on operands, **without** throwing `ArithmeticException` like integer division.
- Integer `/` truncates toward 0; for `Integer.MIN_VALUE / -1`, the `int` result is `Integer.MIN_VALUE` under defined overflow semantics.

If the solver uses real division or mathematical integers without accurately encoding `int`, it can infer wrong branch conditions and results. When reading a warning, ask **how operators and types were modeled**.

### 6.3. Null, Exceptions, and Assignment Timing

```java
static int firstCharLength(String input) {
    int length = input.length();
    return length;
}
```

If `input == null`, `length()` throws `NullPointerException` and assigning to `length` **never completes**. A model assuming every call returns normally may continue along a nonexistent path, or miss the exception path.

For calls with side effects, the analyzer must also preserve evaluation order, heap updates, and how exceptions transfer control through `catch`/`finally`. If real bugs must be verified, the test harness must also recreate the exact exception scenario and execution flow.

### 6.4. Strings, Arrays, Aliasing, and Environment

Constraints on `String` may require models of characters, Unicode, length, and standard APIs; constraints on arrays must account for `length`, indices, and reference relations. Objects created via reflection, or data from network, databases, or frameworks, may lack complete models.

A solver reporting SAT for string comparisons may reflect only a **replacement model** of the library. If runtime uses a different library or version, inferred values may fail to trigger the target branch.

## 7. A Model-Feasible Path Is Not Necessarily an Application Path

Consider a helper:

```java
static int getAt(int[] values, int index) {
    return values[index];
}
```

If analyzing the method in isolation and treating both `values` and `index` as free inputs, the analyzer may infer:
- `values` is an array of length 2;
- `index = 2`;
- Reading `values[2]` causes `ArrayIndexOutOfBoundsException` if executed.

This is a valid candidate under **Java's array contract**. Yet in the application, the sole caller may already validate `0 <= index && index < values.length` before calling the helper. In that case, the input pair above **cannot pass through the proven caller**, even though it triggers a bug when calling the helper directly.

Two scopes must be separated:

1. **Bug capability of the method itself with free parameters.**
2. **Reachability of the bug from a specified application entrypoint**, with real contracts and configuration.

If a helper is public to multiple callers, "current callers always check" may not protect future callers. Conversely, application-level warnings must examine **the actual entrypoint** before assigning priority.

### Reasons Candidate Inputs Fail to Reproduce

| Cause | Example | How to verify |
| --- | --- | --- |
| **Missing caller constraints** | API already checks array length prior to call | Trace call graph and precondition contracts |
| **Wrong arithmetic/type model** | Solver uses unbounded integers instead of Java `int` | Check bit-width, signedness, conversions, and overflow |
| **Overly broad library stub** | Model allows method to return null despite different API postcondition | Compare against library summary and real version |
| **Missing heap/alias state** | Two variables reference the same object yet are treated as independent | Inspect object graph and side effects |
| **Unmodeled framework** | Handler is invoked only via validation or proxy | Reproduce through corresponding framework environment |
| **Different build or config** | Test runs different code or feature flags | Record commit, dependencies, JDK, config, and deployment path |
| **Unconstructible environment state** | Requires specific DB state or permissions | Use fixtures/controlled test environments |
| **Search limits** | Insufficient loop unrolling/call depth or truncated paths | Check engine limits and expand inspection as needed |

**Failure to reproduce** does not automatically prove a warning is a false positive. The test may lack setup steps, use wrong data, run in a different environment, or have timing dependencies. Set status to **unverified** if decisive evidence is still missing.

## 8. From Candidate Input to Confirmation: A Repeatable Workflow

When an engine returns a sample input, a useful workflow is:

1. **Identify the finding to inspect:** e.g., "division with denominator 0 at line X" or "index out of bounds."
2. **Record constraints and path:** which branches are true/false, which symbolic variables map to which parameters, what assumptions the model makes.
3. **Construct real inputs:** convert the model into `int`, `String`, objects, requests, or fixtures of exact types and valid preconditions.
4. **Run on a specific build:** prefer a small unit test when sufficient; use an integration test when behavior depends on frameworks, DB, or infrastructure.
5. **Confirm the path:** combine assertions, stack traces, logs, traces, or instrumentation if needed to verify the exact statements executed.
6. **Check against requirements:** is the exception expected behavior, or a violation of correctness and safety?
7. **Save regression case and fix root cause:** tests must express expected behavior; after fixing, rerun tests and static analysis.

```mermaid
flowchart TD
    A[SAT: model satisfies constraints] --> B[Convert to input/harness]
    B --> C[Run Java on specific build]
    C --> D{Path and event reproduced?}
    D -->|Yes| E[Compare against spec and impact]
    D -->|No| F[Check model, callers, environment]
    E --> G{Violates contract?}
    G -->|Yes| H[Confirm defect, save regression test]
    G -->|No| I[Valid behavior per contract]
    F --> J[Keep unverified or adjust model]
```

This classification preserves the distinction between **potential finding**, **observed behavior**, and **defect evaluation**. It gives development and security teams common ground without equating every SAT with a real vulnerability.

## 9. How Do Symbolic Execution, Testing, and Concolic Testing Differ?

| Method | How are inputs/paths selected? | Typical evidence |
| --- | --- | --- |
| **Symbolic execution** | Symbolize inputs, accumulate constraints, solve formulas to explore reachable paths | Path constraints, SAT/UNSAT, models, and candidate counterexamples |
| **Concrete unit/integration test** | Concrete test data, setup, and defined oracle | Behavior of a real build in a runtime environment |
| **Fuzzing** | Generate/mutate many inputs, potentially guided by coverage feedback | Crashes, assertion failures, or behavior-triggering data |
| **Concolic execution** (*concrete + symbolic*) | Run with concrete inputs while tracking symbolic conditions; use solver to generate inputs for next path | Real traces combined with constraints and newly generated inputs |

A concolic tool **may** already have run the real program on some inputs; yet a **new input** it just inferred via the solver still cannot be called "confirmed" until it is executed and observed. Classify by **evidence per finding**, not merely by the tool's label.

Symbolic execution can also use execution models at the bytecode or mathematical expression level, differing from running the JVM directly on original code. A result having "gone through a symbolic engine" is not automatically runtime evidence unless the engine performed verifiable concrete replay.

## 10. Path Explosion, Loops, and Verification Limits

Every `if` can split symbolic state into two paths. With `n` independent conditions, potential paths can grow exponentially up to roughly `2^n`. Loops and recursion can create unbounded numbers of paths if iteration counts are not capped.

To finish, tools can:

- Limit loop unroll counts or recursion depth.
- Stop exploring paths with **UNSAT** PCs.
- Merge states, summarize methods, or use abstract interpretation to cut path counts.
- Prioritize paths near risk points or uncovered paths.
- Set solver timeouts, memory limits, and path budgets.
- Use heuristics or partial tracing when library models are too complex.

These choices affect **the inspected scope**. For example, a bug appearing only after 11 iterations will not be found if the engine cuts off at 10 without a compensating reasoning method.

**Finding no counterexamples within search bounds** should be reported accurately as such. Similarly, a counterexample under an overly broad model can be a false positive. To raise confidence, understand both **exploration limits** and **model fidelity**.

## 11. Security Candidates Need an Additional Exploitability Assessment

In SAST, symbolic execution can help identify a **source–sink path**: data from a request or file flowing to a sensitive function through assignments, conditional branches, and calls. The solver can provide an input satisfying conditions to reach the sink.

However, a security warning must separate:

1. **Reachability:** can that path execute from a real application entrypoint?
2. **Feasibility:** do branch conditions have a solution under Java and environmental semantics?
3. **Controllability:** does an external actor actually control the data source to the required degree?
4. **Sink semantics:** how does the sensitive API handle input; is there proper parameterization, encoding, or guarding?
5. **Impact:** if executed, what happens to system privileges, data, or availability?

For example, **being able to reach `Statement.executeQuery(sql)`** does not automatically prove SQL injection. One must prove input data alters **query structure** along a feasible path; using `PreparedStatement` with value parameters behaves differently from SQL string concatenation. Conversely, a test merely confirming a normal request returns HTTP 200 does not prove malicious data paths do not exist.

When verifying security warnings, reproduce in an authorized test environment with appropriate test data. "Running a request" is behavioral evidence; "successful exploitation with impact" requires additional supporting context.

## 12. Reading Warnings from IDE, Build, and CI by Evidence Layer

A report might read:

> Potential divide-by-zero at `Pricing.costPerRemainingItem`. Candidate model: `total=12`, `items=1`. Path: `items>=0`, `remaining=items-1`, `remaining==0`.

From this warning, a reviewer should ask:

| Question | Evidence to look for |
| --- | --- |
| Was the input **inferred** or **executed**? | `solver model`/`candidate` fields vs. `replay` logs and test results |
| Which branches make up the path? | `PC`, branch locations, source–bytecode mapping |
| Does the operation model match Java? | `int`/`long`, overflow, exceptions, nullness, API summaries |
| Is the call path reachable in the app? | Entry points, callers, frameworks, validation, and configuration |
| Does it reproduce on the exact build? | JUnit/integration test, inputs, JDK, dependencies, stack trace |
| Does behavior violate requirements? | API contracts, invariants, and error-handling policies |
| If not reproduced, what is missing? | Fixtures, environment conditions, aliasing, timing, search budget |

In the **IDE**, candidate inputs and paths help developers write branch-targeted tests. In **build or CI**, validated witnesses can be rerun, regression tests preserved, and verification results used to prioritize new warnings.

Java tools like Error Prone, PMD, SpotBugs, and specialized security engines have **different analysis capabilities**; do not assume all their warnings come from solvers or provide witness inputs. A tool using only syntactic patterns does not necessarily have path constraints; a symbolic engine can return models; an integrated pipeline may run real tests after finding a model. **The nature of the evidence comes from the process actually executed**, not from a tool's brand name.

### Proposed Triage Statuses

| Status | Labeling criteria |
| --- | --- |
| **Model candidate** | Symbolic path and/or SAT model exists, replay not yet run |
| **Behavior reproduced** | Test/log/trace proves the event occurred on the specified build |
| **Defect confirmed** | Behavior reproduced and verified to violate requirements or safety properties |
| **Not reproduced, investigating** | Replay has not observed the event; environment or model mismatch not ruled out |
| **Justified false positive** | Evidence shows reported path is infeasible or tool model mismatches system within evaluated scope |
| **Out of scope / unknown** | Missing entrypoint, data, analysis time, or required model |

Avoid labeling "false positive" just because one test failed to trigger the bug. Also avoid labeling "confirmed defect" just because a solver found a solution without real evidence and contract verification.

## 13. Writing an Auditable Verification Record

When using symbolic execution results to process a warning, briefly record a dossier:

```text
Finding: Potential ArithmeticException - integer division by zero
Code: Pricing.costPerRemainingItem(int total, int items)
Path condition: total >= 0 && items >= 0 && items - 1 == 0
Solver result: SAT
Candidate input: total = 12, items = 1
Modeled semantics: Java signed 32-bit int
Initial status: CANDIDATE

Replay:
  Build: <commit-or-artifact-id>
  JDK: <version-used>
  Test: PricingTest.reproducesArithmeticExceptionForOneItem
  Observed: ArithmeticException at division
  Post-replay status: BEHAVIOR_REPRODUCED

Requirements check:
  Contract: non-negative inputs must be handled explicitly
  Classification: DEFECT_CONFIRMED (per stated contract)
  Action: fix guard/contract, add regression test for boundary items=1
```

Placeholders in angle brackets like `<commit-or-artifact-id>` are **fields to fill in**, not evidence that a real test ran for this lesson. The sample record intentionally separates **solver info**, **replay info**, and **business-requirement judgment**.

When no runtime environment is available, keep the record in `CANDIDATE` status with the formula/path for others to reproduce. When tests exist but specification is missing, one can mark `BEHAVIOR_REPRODUCED` without labeling it a bug yet.

## 14. Self-Check Exercises

**Exercise 1 – SAT or confirmed defect?**

A symbolic executor outputs `x=0` for path `return 100 / x;` and the solver reports SAT. There is no unit test or runtime log. Can we write "the application threw `ArithmeticException`"? What should be done next?

**Exercise 2 – Constraints and witness.**

Given code:

```java
static int lengthAt(int[] values, int index) {
    if (values == null) {
        return -1;
    }
    return values[index];
}
```

Provide a candidate input causing `ArrayIndexOutOfBoundsException`, and state what condition must be checked to know whether that candidate can arrive via an active application API.

**Exercise 3 – Wrong integer model.**

A solver using mathematical integers concludes branch `x + 1 <= x` has no solution. For Java `int`, is that statement always true? Give a counterexample if one exists.

**Exercise 4 – Bounded UNSAT.**

A tool explores at most 5 iterations and finds no null dereference. Can we conclude all runs with more than 5 iterations are safe? Explain.

**Exercise 5 – Green test yet bug exists.**

A JUnit test uses `assertThrows(ArithmeticException.class, () -> Pricing.costPerRemainingItem(12,1))` and passes green. What does that result prove? Why is a specification still needed to call it a bug?

**Exercise 6 – Non-reproducible.**

A solver generates an input for a Spring controller, yet a test calling the method directly with `new` does not see the bug. List two distinct factors to check before classifying it as a false positive.

### Suggested Answers

1. **No.** We only have a candidate in the model. Must run the input on a matching build/harness, confirm path and exception; then check against the contract.
2. Example: `values = new int[]{10, 20}` and `index = 2`. When calling the helper directly, the array is non-null and access exceeds length. To conclude about the application, check whether callers/entrypoints enforce `index < values.length`.
3. **No.** With `x = Integer.MAX_VALUE`, Java `int` overflows upon adding 1 to `Integer.MIN_VALUE`; the condition is `true`.
4. No. Unrolling limits do not cover paths needing more iterations, unless an additional proof or approximation covers them.
5. The test confirms the exception occurred with concrete inputs; it passes green because **the test expects the exception**. Whether it is a bug depends on the contract for handling `items == 1`.
6. Examples: real execution path requires container/proxy/validation or dependency injection; different runtime config/fixtures; wrong entrypoint/route; different build or library version. A single failed reproduction does not suffice to prove the model wrong.

**Key takeaway:** **SAT solver → candidate input in the model. Concrete replay → behavior observed on a specific build and environment. Comparison against specification → defect can be confirmed.** Keeping these three evidence layers distinct lets you leverage symbolic execution in Java static analysis without mistaking models for reality, overlooking assumptions, or rushing to label false positives or exploitable vulnerabilities.
