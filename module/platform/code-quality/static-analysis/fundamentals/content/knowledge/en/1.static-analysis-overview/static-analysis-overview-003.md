# Distinguishing Source Code, Possible Behaviors, and Observed Behaviors

## Learning Objectives

When reading a snippet of Java, we often jump too quickly from "there is a division in the code" to "the program will divide by 0" or "the program ran fine in testing, so there are no bugs." Both conclusions lack information. In static analysis, we must separate three layers:

1. **Source code**: how the program is written, including statements, expressions, conditional branches, data types, function calls, and written contracts.
2. **Possible behaviors**: the outcomes and event sequences the program *can* produce when executed with inputs, states, and environments within the scope under consideration.
3. **Observed behaviors**: what was actually recorded in a specific set of runs, such as through tests, a debugger, logs, traces, and system monitoring.

After this lesson, learners can explain why a static analysis warning does not mean a bug is guaranteed to occur, why passing tests do not prove all cases are safe, and how to cross-check warnings against execution paths and runtime evidence.

## 1. Three Distinct Layers of Information

| Perspective | Question to Answer | Typical Evidence | Limitations |
| --- | --- | --- | --- |
| **Source code** | How is the program *written*? | `.java` files, AST structure, `if` conditions, API calls, annotations | The code text itself does not reveal which inputs appeared at runtime. |
| **Possible behaviors** | Given valid inputs, configurations, and environments, what *can* the program do? | Control-flow analysis, data-flow analysis, path constraints, library models | The state space is huge; tools often must approximate and make assumptions. |
| **Observed behaviors** | In the measured runs, what *actually happened*? | Test results, logs, stack traces, metrics, profilers, distributed traces | Reflects only the runs executed and what the system managed to record. |

A Java file may contain a buggy branch that was never traversed during tests. Conversely, a simple-looking Java line can lead to multiple outcomes as real data, library exceptions, I/O, or thread scheduling vary.

**Key distinction:** "The line of code exists" is not enough to assert "a path to the line is feasible"; "a feasible path exists" is not enough to assert "the bug has occurred"; and "no bug has been observed yet" is not enough to assert "the bug cannot occur."

## 2. Java Example: Same Source Code, Many Possibilities, Few Observations

Suppose a function computes a metric based on the number of active users:

```java
public final class RateCalculator {
    public static int calculateRate(int activeUsers, boolean trial) {
        if (activeUsers < 0) {
            throw new IllegalArgumentException("activeUsers must be >= 0");
        }

        int denominator = trial ? activeUsers - 1 : activeUsers;
        return 100 / denominator;
    }
}
```

### 2.1. What Can Be Read Directly from the Code

- `activeUsers < 0` leads to an `IllegalArgumentException`.
- The variable `denominator` depends on both `activeUsers` and `trial`.
- Integer division `100 / denominator` can throw `ArithmeticException` when the denominator is 0.
- The function does not yet have a separate check for `denominator == 0`.

These points describe Java structure and semantics. To determine the exact fault condition, further reasoning across branches is needed.

### 2.2. Possible Behaviors

For reachable calls to this function without additional input constraints, the following cases are all feasible:

| Call | Denominator Value | Possible Behavior |
| --- | ---: | --- |
| `calculateRate(10, false)` | `10` | Returns `10`. |
| `calculateRate(1, true)` | `0` | Throws `ArithmeticException: / by zero`. |
| `calculateRate(0, false)` | `0` | Throws `ArithmeticException: / by zero`. |
| `calculateRate(0, true)` | `-1` | Returns `-100`, which may violate business rules despite no exception. |
| `calculateRate(-1, false)` | Not computed | Throws `IllegalArgumentException` in the first branch. |

From the two branches computing the denominator, we pinpoint the exact division-by-zero condition within the function:

```text
trial == true  and activeUsers == 1
or
trial == false and activeUsers == 0
```

This is a **potentially fault-inducing condition**, not proof that a user has encountered the bug. If callers always guarantee `activeUsers >= 2`, both division-by-zero paths may be excluded from that operational scope; however, you must verify that the constraint is genuinely enforced at every entry point.

### 2.3. What Has Been Observed

Suppose the test suite only has:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class RateCalculatorTest {
    @Test
    void normalRate() {
        assertEquals(10, RateCalculator.calculateRate(10, false));
    }
}
```

This run proves that **in that test environment**, with `(10, false)`, the function returns `10`. It did not exercise `trial == true`, did not exercise `activeUsers == 0`, and does not rule out the possibilities in the table above.

Similarly, if production logs only record calls with `activeUsers >= 10`, we only know that **logged** events look like that. You must consider log coverage, sampling, observation window, and unlogged calls before inferring anything about the entire system.

## 3. From Syntax to Execution Paths

Static analysis does not run every dataset one by one. Tools build models from source code or bytecode, then reason about values and paths.

```mermaid
flowchart TD
    S["Source code / bytecode"] --> CFG["Control flow: branches, loops, exceptions"]
    S --> DFG["Data flow: where values travel from and to"]
    CFG --> A["Static analysis model"]
    DFG --> A
    A --> W["Conclusions / warnings about possible behaviors"]
    S --> R["Program executed with concrete data and environment"]
    R --> O["Tests, logs, traces: observed behaviors"]
    W -. "Cross-check, reproduce, and verify" .-> O
```

In the `calculateRate` example:

- **Control flow** identifies paths through `if`, the conditional operator `trial ? ... : ...`, and `return`. A throwing branch terminates that path.
- **Data flow** shows that `denominator` receives values from `activeUsers` or `activeUsers - 1` and flows into `/`.
- **Interval analysis** can infer after the check that `activeUsers >= 0`, but this fact **does not yet** guarantee a non-zero denominator.
- **Abstract interpretation** simulates statement effects over approximate value domains (e.g., numeric intervals, nullability, resource states) instead of enumerating every concrete value.
- **Path-sensitive analysis** preserves relationships among `trial`, `activeUsers`, and `denominator`, pinpointing the fault path more precisely. Path-insensitive analysis may merge states and generate additional infeasible warnings.

A branch appearing in code is not necessarily feasible. For instance, `if (x > 10 && x < 0)` has two conditions that cannot hold simultaneously for the same `int x`. Path-feasibility checking separates branches **present in syntax** from branches **capable of executing**.

## 4. Relationship Between Possibilities and Observations

Let:

- `B`: the set of behaviors that *can* actually happen according to program semantics and the defined input/environment scope.
- `O`: the set of behaviors recorded in runs within that scope.
- `A`: the set of behaviors a static analyzer considers possible, if the tool represents behaviors in a way that permits set comparison.

When observation is faithful and the tool performs a **sound over-approximation** for the property under consideration, the expected relationship is:

```text
O ⊆ B ⊆ A
```

This has two consequences:

1. If a behavior is not in `O`, it can still be in `B`: not observed does not mean impossible.
2. If a behavior is in `A` but not in `B`, the warning may be a **false positive**: the tool modeled a possibility that is unreachable in reality.

The relation `B ⊆ A` **is not a guarantee of every static analysis product**. Practical tools may skip libraries, use heuristics, limit depth, make wrong assumptions, or intentionally trade off completeness to reduce noise. In that case, **false negatives** can occur: bugs that can happen go unreported. *Soundness* must always specify which property, semantics, and assumptions it applies to.

Conversely, some techniques find a small subset of possible behaviors (under-approximation), such as discovering a path with a concrete input. They provide strong evidence for a reproducible bug, but do not cover all remaining behaviors.

**Note on `O`:** logs and telemetry usually record only *a subset* of execution traces. An event missing from logs may be due to missing instrumentation or sampling, rather than proving it never occurred. When using `O` to reason, state clearly "observed through which channel."

## 5. Why Can the Three Layers Differ?

### Inputs and Business Constraints

The same function can receive data from REST APIs, batch jobs, and internal calls. Validation on one API does not prove all entry points validate inputs. Contracts like "`activeUsers` is always positive" are only useful if properly enforced, verified, or modeled.

### State and Environment

Outcomes can change depending on configuration, feature flags, dependency versions, database contents, permissions, operating system, time, network, and I/O exceptions. Analysis that ignores these factors may underestimate real behavior or predict extra behaviors that do not happen under a specific configuration.

### Concurrency and Dynamic Code

Thread scheduling, race conditions, reflection, dynamic class loading, native methods, and dependency injection can complicate call models or state. A test passing 1,000 times still does not guarantee every interleaving was hit. A static analyzer may also not fully model dynamic operations.

### Differences Between Source and Bytecode

Java source is input to the compiler; the JVM executes bytecode and loaded libraries. The compiler can generate synthetic code for lambdas, `try-with-resources`, `switch` operations, or use bytecode generated by other tools. Therefore:

- **Source analysis** leverages statement structure, types, and source locations; it can spot issues early in the IDE or at compile time.
- **Bytecode analysis** sees compiled classes, including many compiler-generated paths; results depend on the actual artifacts and dependencies fed into the analysis.
- **Runtime observation** records behavior from the running build, configuration, data, and JVM at that moment.

For instance, Error Prone works during Java compilation, while SpotBugs analyzes bytecode. Although operating at different layers, both still reason statically; analyzing `.class` files does not automatically turn results into "observed behavior."

## 6. Properly Understanding Warnings, False Positives, and False Negatives

Suppose a tool reports on `return 100 / denominator;`:

> Possible division by zero.

The right interpretation is: **given the tool's data, rules, and assumptions, a zero denominator is possible**. Do not automatically translate this into "production already crashed" or "100% of users will hit this error."

Three cases to distinguish:

| Outcome | Example | How to Handle |
| --- | --- | --- |
| **True positive** | Valid input `(1, true)` leads to division by 0; analyzer warns accurately. | Fix the condition, contract, or error handling; add a regression test. |
| **False positive** | Analyzer warns at a call, but constraints enforced on *every* path to the call ensure a non-zero denominator. | Prove the invariant/path, improve annotations or models; suppress only with clear rationale and scope. |
| **False negative** | A feasible error path exists, but the analyzer does not warn because it misses data flow through reflection/libraries or due to analysis limits. | Strengthen testing, review, and rule configuration; do not treat a clean report as absolute proof. |

Sometimes the definition of "valid input" itself is under debate. If a public API can receive `activeUsers = 0`, the bug is a feasible path; if the design specifies user count is always greater than 1, check where that specification is enforced at call sites. Warning evaluation must be anchored to **scope** and **evidence**, not merely the author's intent.

Fixed code can check the condition explicitly before dividing:

```java
public static int calculateRate(int activeUsers, boolean trial) {
    if (activeUsers <= 0) {
        throw new IllegalArgumentException("activeUsers must be positive");
    }
    int denominator = trial ? activeUsers - 1 : activeUsers;
    if (denominator == 0) {
        throw new IllegalArgumentException("denominator must not be zero");
    }
    return 100 / denominator;
}
```

This is an **API contract choice**: invalid cases now receive an explicit message rather than `ArithmeticException`. In a real system, align with business logic on whether to reject, return a default value, or use a different formula; merely preventing an exception does not automatically satisfy product requirements.

## 7. Security Example: Unobserved Data Flow Does Not Mean Safe

Consider a simple JDBC snippet:

```java
static void printMatchingUserIds(
        java.sql.Connection connection, String name
) throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet rs = statement.executeQuery(sql)) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
```

**At the source-code layer:** `name` is concatenated directly into the SQL string. **At the possible-behavior layer:** if `name` receives untrusted data and the call path executes, user input can alter query structure, creating SQL injection risk depending on the DBMS and context. **At the observed layer:** a test using only `"Lan"` and returning accurate results does not prove other values are safe.

A typical **taint analysis** tracks from a *source* (untrusted input) through transformations to a *sink* (`executeQuery`). Tools can emit warnings before an actual incident happens. A common fix is parameterized queries via `PreparedStatement`:

```java
try (java.sql.PreparedStatement statement = connection.prepareStatement(
        "SELECT id FROM users WHERE name = ?")) {
    statement.setString(1, name);
    try (java.sql.ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
```

This example shows static analysis targets **flow- and condition-based risks**; telemetry, security testing, and environment verification help assess feasibility and impact.

## 8. Practical Workflow When Encountering a Java Warning

1. **Read the rule and flagged location.** Identify the issue category: division by 0, null dereference, resource leak, dead code, or dangerous data flow; check whether the source is source-level or bytecode analysis.
2. **Trace values backward.** For a sink like `/` or `executeQuery`, find the values reaching it via assignments, function calls, and parameters.
3. **Reconstruct the path.** Examine branches, exceptions, loops, method dispatch, entry points, and invariants. Ask whether any *feasible* input/environment triggers the reported condition.
4. **Separate tool assumptions from system guarantees.** An annotation, comment, UI-side validation, or test fixture does not necessarily guarantee protection at all call sites.
5. **Cross-check with runtime evidence.** Use unit/integration tests, logs, and traces to find concrete examples. Check coverage, configuration, and build version of observed evidence.
6. **Decide and document rationale.** Fix if there is a feasible risk; if confirmed as a false positive, record the proven path and invariant before selectively suppressing.
7. **Prevent recurrence.** Add boundary tests, run analyzers in IDE/build/CI, monitor new warnings, and re-review when input conditions or dependencies change.

Static analysis, dynamic testing, and production observability answer **complementary questions**. A warning is a grounded hypothesis requiring feasibility inspection; a passing test is evidence for the executed scenario; and an error log is strong evidence that at least one execution encountered a recorded issue.

## 9. Self-Check Comprehension

**Question 1.** A test suite achieves 100% line coverage for `calculateRate`. Does that prove division by 0 is impossible?

**Answer:** No. Line coverage measures whether lines were executed, not whether all value combinations or conditions on every path were tested. Cases `(1, true)` and `(0, false)` must be considered.

**Question 2.** A static analyzer reports `Possible NullPointerException`, yet dashboards have never recorded that exception. Can we conclude it is a false positive?

**Answer:** Not yet. Dashboards may miss data or a rare path may not have occurred yet. You need to inspect the condition bringing null to the access point, constraints at all entry points, and telemetry reliability.

**Question 3.** Is bytecode analysis a form of dynamic testing because bytecode is what the JVM runs?

**Answer:** No. Reading and reasoning over bytecode without executing concrete scenarios is still **static analysis**. Only running the program and measuring events yields observed behavior.

### Remember

- **Source code** shows how the program is represented; semantics and execution conditions are required for deeper reasoning.
- **Possible behaviors** depend on inputs, state, environment, and path feasibility; analyzers typically provide only an approximate model.
- **Observed behaviors** are evidence of measured runs, not an exhaustive list of all possibilities.
- **Static analysis warnings are signals for investigation and prevention**: verify the path, cross-check runtime evidence, and fix according to real system contracts.
