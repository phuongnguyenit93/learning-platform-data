# Static Analysis, Dynamic Analysis, and Hybrid Approaches

In source code quality assurance, we can **reason about a program without running it**, **observe the program while it runs**, or **combine both sources of evidence**. These three approaches answer different questions and often complement one another. For Java, the analyzed target can be source code, syntax trees, `.class` bytecode, or application behavior on the JVM.

After this lesson, you will be able to distinguish these approaches based on how they collect evidence; explain why each approach can miss defects or report false alarms; choose how to combine them to detect logic bugs, data-flow defects, and security risks; and integrate appropriate checks into the IDE, build, and CI.

## 1. Distinguishing by How Evidence Is Collected

| Criterion | Static analysis | Dynamic analysis | Hybrid analysis |
| --- | --- | --- | --- |
| Approach | Examines source code, a program model, or bytecode **without executing the target application**. | Executes the application or component under test and observes concrete runs. | Uses static results to guide test execution, or uses runtime data to supplement, confirm, or prioritize static results. |
| Typical inputs | `.java` files, AST, `.class` bytecode, analysis configuration, check rules. | Runnable build, test suite, input data, environment, and monitoring tools. | Static and dynamic inputs, plus mechanisms to correlate findings by code location, execution path, or data source–sink. |
| Evidence produced | Rule-based warnings, possible control-flow paths, approximated data states. | Exceptions, test results, traces, logs, resource usage, or observed responses. | Warnings enriched with reachability information, triggering inputs, actual execution paths, or priority. |
| Strengths | Early checking; can examine many untested branches; well-suited for continuous execution in IDE/CI. | Confirms behavior on a specific environment and input; detects issues dependent on timing, configuration, and runtime interactions. | Expands observation scope and improves evidence quality when well coordinated. |
| Main limitations | Must approximate behavior; may produce false positives or false negatives due to incomplete models. | Only sees cases that are actually executed; depends on data, environment, and coverage. | Requires integration, result correlation, and maintenance effort; still cannot guarantee finding all bugs. |

**Core classification criterion:** whether the tool *executes the application under test to draw conclusions*. An analyzer that reads bytecode and builds a control-flow graph is still **static**. Conversely, running a unit test on the JVM to observe an exception is **dynamic**, even if the unit test consists of only a few lines of code. Static analysis can simulate many states or perform "symbolic execution" within a model; that is not the same as running the real application.

In security, common terms are **SAST** (*Static Application Security Testing*), **DAST** (*Dynamic Application Security Testing*), and **IAST** (*Interactive Application Security Testing*). These are applications of analysis methods to security; the scope of static/dynamic analysis is broader than security testing alone.

## 2. What Does Static Analysis See?

A static analyzer can perform the following steps, depending on the tool type:

1. **Read program structure:** parse syntax, names, types, AST, or bytecode to understand method calls and expressions.
2. **Build control flow (CFG):** represent paths through `if`, `switch`, loops, `return`, `throw`, and exception branches.
3. **Build call relationships and data flow:** inspect how values are assigned, passed through parameters, returned, and transformed. Security analyzers also track **source → propagation → sink** paths for untrusted data (*taint analysis*).
4. **Reason about state:** use abstract domains such as "null/non-null", "positive/negative value", or "validated/unvalidated". *Abstract interpretation* is a theoretical foundation for this approximate reasoning.
5. **Apply rules and emit warnings:** combine line location, risk category, confidence level, and sometimes the path leading to the defect.

Java example:

```java
static int normalizedLength(String input) {
    if (input == null) {
        return input.length(); // NullPointerException if this branch is taken
    }
    return input.trim().length();
}
```

Without running the program, a nullness checker can recognize that in the `input == null` branch, the call `input.length()` dereferences a value that is definitely `null`. The analysis uses **control-flow paths** and **variable state** to reach this conclusion. If you only run `normalizedLength("abc")`, dynamic testing will not enter the faulty branch; only calling `normalizedLength(null)` observes the `NullPointerException`.

Not every static tool is that deep. Syntactic checks may detect simple rules (such as a suspicious API call pattern), whereas interprocedural analysis needs to track values across multiple methods. Reflection, dependency injection, native code, configuration-driven values, and dynamic calls make the problem harder. **Zero warnings** is not proof that a program is completely safe.

In the Java ecosystem, examples of static tools include **SpotBugs** (analyzes bytecode to find bug patterns), **PMD** (checks source code rules), and **Error Prone** (detects bug patterns at compile time). Running a tool *during the build* does not turn it into dynamic analysis: the application program does not need to be executed to find bugs.

## 3. What Does Dynamic Analysis See?

Dynamic analysis executes a specific version of the application and records what happens. Evidence can come from:

- **Unit/integration tests:** incorrect output, failed assertions, exceptions, or behavior differing from expectations.
- **Coverage-instrumented tests:** identify which lines, branches, or methods were executed; in Java, JUnit and JaCoCo can be used.
- **Profiling and tracing:** execution time, memory allocation, deadlocks, actual queries, and calls; JVM Flight Recorder (JFR) is an example.
- **Fuzz testing:** runs many automatically generated or mutated inputs to find crashes, data-handling bugs, and abnormal behaviors.
- **Dynamic security testing:** sends requests to a running application to observe responses, such as DAST on an API or web application.

The advantage of dynamic evidence is **concreteness**: "with input X, version Y, configuration Z, the application threw exception E." However, a successful run does not prove that other inputs will succeed. High coverage increases observability, yet 100% line coverage still does **not** equate to testing every combination of data, thread interleaving, or system state.

Some defects mainly surface at runtime, such as race conditions, long-running resource leaks, load-dependent latency, or discrepancies between staging and production configurations. Conversely, a test suite may miss rare paths, endpoints requiring special permissions, or branches depending on an input value that was never generated.

## 4. The Same Defect: Static and Dynamic Perspectives

Consider the following Java method (assuming `request` is an HTTP request and `db` is a database connection):

```java
static boolean userExists(HttpServletRequest request, Connection db)
        throws SQLException {
    String username = request.getParameter("username");
    String sql = "SELECT 1 FROM users WHERE username = '" + username + "'";

    try (Statement stmt = db.createStatement();
         ResultSet rs = stmt.executeQuery(sql)) {
        return rs.next();
    }
}
```

**Static analysis:** the tool tracks untrusted data from `request.getParameter` (**source**) through string concatenation (**propagation**) to `Statement.executeQuery` (**sink**). A SAST rule can warn about **SQL injection** risk even without a database or test request. Accuracy still depends on the tool's ability to recognize frameworks, helper methods, and sanitization measures.

**Dynamic analysis:** a tester runs the application against a test database, sends different `username` values, and observes the queries or results. A test input containing quotes and SQL operators can show that the input altered the query structure. However, if tests only send normal usernames, or the endpoint is never exercised in tests, the vulnerability may not surface. When testing, only use authorized environments and data.

**Fixing the root cause:** pass values using a parameterized query instead of concatenating user data into SQL syntax:

```java
static boolean userExists(HttpServletRequest request, Connection db)
        throws SQLException {
    String username = request.getParameter("username");
    String sql = "SELECT 1 FROM users WHERE username = ?";

    try (PreparedStatement stmt = db.prepareStatement(sql)) {
        stmt.setString(1, username);
        try (ResultSet rs = stmt.executeQuery()) {
            return rs.next();
        }
    }
}
```

`PreparedStatement` with the `?` placeholder separates the data value from the SQL statement structure at the parameter position. After fixing, you should **re-run static analysis** to verify the source–sink path and **run dynamic tests** for both valid names and special inputs to confirm behavior. This parameter only replaces **values**, not table or column names directly.

## 5. Practical Combination Patterns

"Hybrid" does not mean merely installing two tools side by side. A combination is valuable when one source of evidence **guides or supplements** the other.

| Combination pattern | How it works | Value delivered |
| --- | --- | --- |
| **Static-guided dynamic** | SAST detects a suspicious source–sink path; add integration tests or fuzz cases targeting the relevant endpoint. | Focuses verification effort on risky paths and under-tested branches. |
| **Dynamic-supplemented static** | Traces/coverage record actual methods and paths executed; correlate them with the call graph and warning locations. | Shows which warnings are observed at runtime, aiding prioritization and investigation. |
| **Interactive analysis at runtime (IAST)** | Attaches instrumentation to the application to track data flow and sensitive calls during actual requests/tests. | Captures runtime context near the fault origin; detection capability depends on the executed flows. |
| **Concolic testing** (*concrete + symbolic*) | Runs the program with concrete inputs and uses symbolic path constraints to find inputs for other branches. | Can explore additional branches compared to manual test data selection. |

IAST is often grouped near hybrid techniques because it observes runtime execution and can use data-flow modeling to identify defects; specific mechanisms vary by product. **Running SAST and JUnit independently in the same CI** is a pipeline that has both static and dynamic checks; it only becomes hybrid analysis in the strict sense when results are used together to guide or confirm findings.

Example of a feedback cycle:

```mermaid
flowchart TD
    A[Java source code] --> B[SAST: rules and data flow]
    A --> C[Build and run tests]
    B --> D[Warnings and suspicious paths]
    C --> E[Test results, traces, coverage]
    D --> F[Correlate and prioritize]
    E --> F
    F --> G[Add tests or fix code]
    G --> A
```

You must not infer that a path **absent from a trace** is definitely unreachable: existing tests might simply not have triggered it yet. Conversely, a trace showing a path was executed does not automatically prove a vulnerability is exploitable; you still need to check failure conditions and real impact.

## 6. False Positives, False Negatives, and Limits of Evidence

- **False positive:** the tool warns about a risk, but under the system's actual assumptions and conditions, the stated risk does not exist. Example: the analyzer does not understand a data validation method and continues treating the data as dangerous.
- **False negative:** a real defect exists, but the tool fails to detect it. Example: a static analyzer cannot track a path through reflection, or a dynamic test suite never calls the endpoint containing the defect.
- **True positive:** the warning accurately identifies a defect/risk; severity and exploitability still need to be assessed in context.

Some analyzers try to explore possible paths broadly, which can increase the number of warnings requiring review. Others prioritize precision or speed and may skip complex paths. Analysis depth, library models, rule configuration, and time budgets all affect results. For dynamic analysis, a large number of tests lacking critical inputs can still create a **false sense of security**.

When reading a warning, ask in order: **(1)** what behavior is the rule alleging, **(2)** which path carries data to the fault point, **(3)** is there a check branch or data sanitization step the analyzer missed, **(4)** can that path be triggered in the application context, and **(5)** is there a test or runtime observation that can verify it. For security warnings, distinguish **reachability**, **exploitability**, and **impact**; these three factors are not identical.

Do not silently disable all warnings just because you found one false positive. Record the classification rationale, scope of applicability, and verification method; whenever possible, prefer fixing the root cause or tuning the rule/model. If suppression is necessary, scope it to the specific location and write a brief explanation so future reviewers can reassess it.

## 7. Applying This to the Java Development Workflow

A practical workflow can be divided by stage:

1. **While writing code in the IDE:** enable fast static diagnostics such as type errors, nullness, API rules, and quick-fix warnings. Early feedback prevents accumulating simple bugs.
2. **During build / pull request checks:** compile and run source or bytecode analyzers (e.g., PMD, Error Prone, SpotBugs). Inspect new changes and surface the location, rule, and confidence level of findings.
3. **In CI testing:** run unit/integration tests, boundary-input tests, and collect coverage/traces where appropriate. For web applications, supplement with DAST in a safely configured test environment.
4. **When triaging results:** link warnings with tests, code changes, and runtime evidence; prioritize high-impact issues, feasible execution paths, or untrusted data reaching sensitive APIs.
5. **Before blocking merge:** clearly define blocking thresholds (e.g., newly confirmed critical issues), how false positives are handled, and baselines for legacy issues. This keeps results stable and actionable.

Not every tool fits every stage. Deep whole-project analysis can take longer than IDE diagnostics; fuzzing or DAST requires a running service and test data; profiling is typically best used in an environment that reproduces load. The goal is to use **static analysis to detect early and broaden the paths examined**, **dynamic analysis to confirm observable behavior**, and **hybrid workflows to investigate, prioritize, and fill coverage gaps**.

### Distinguishing from Related Activities

- **Manual code review** may use static reasoning, but is not necessarily an automated static analysis tool.
- **Dependency/SCA checking** finds libraries and versions with known vulnerabilities; this is a complementary verification layer. Reading a dependency list does not automatically make it DAST or IAST.
- **Code coverage** measures which parts of the code were executed during specific test runs; coverage by itself neither detects defects nor proves code is bug-free.
- **Compiler warnings** are a form of static detection, whereas **a test failing after running the program** is dynamic evidence.

## 8. Self-Check

**Scenario A.** SpotBugs reads compiled `.class` files and flags a spot where a variable could be dereferenced while `null`. Which approach is used?

**Scenario B.** A JUnit test calls a method with `null`, observes a `NullPointerException`, and fails. Which approach is used?

**Scenario C.** A team uses taint analysis results to select endpoints to fuzz; fuzzing finds a crashing input and the team attaches that result to the initial warning. Which approach does this workflow use?

**Answers:** A is **static** (reads bytecode without running the application); B is **dynamic** (observes a concrete execution); C is **hybrid** (static analysis guides dynamic testing, and runtime results verify the finding). The fuzzing step itself in C remains a **dynamic** technique.

**Takeaway:** Classify an approach by its **source of evidence**, not by the tool name or which CI stage runs it. Every analysis conclusion is always tied to specific assumptions, inspected scope, and a certain level of confidence.
