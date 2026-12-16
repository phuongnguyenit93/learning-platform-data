# Limitations of a Zero-Findings Result

Within **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, we examine how static analysis tools inspect Java source code or bytecode using rules, control-flow graphs, data flow, and approximations of program behavior. A **"zero findings"** result is a useful signal, but it must be interpreted strictly within the scope and assumptions of that analysis run.

## Learning Objectives

After this lesson, you can:

- Explain accurately what was checked when a tool reports zero warnings.
- Distinguish between **no issues detected**, **no issues exist**, and **analysis incomplete**.
- Identify causes of **false negatives** (bugs exist but the tool does not warn), especially in Java code involving frameworks, reflection, and complex data flows.
- Read results in the IDE, build, or CI alongside evidence of scope, configuration, and completion status.
- Combine static analysis with review and testing to reach grounded conclusions.

## 1. What Does "Zero Warnings" Actually Mean?

Static analysis inspects a program representation **without running the program with all real inputs**. Depending on the tool, that representation may be Java source code, an abstract syntax tree (AST), control flow (CFG), data flow, bytecode, or a model built from them.

A "0 warnings" report should be understood as:

> Within the **analyzed files and components**, given the **tool version, rule set, configuration, display thresholds, models, and assumptions** of that run, the tool **emitted no remaining displayed warnings**.

This is a statement about the **tool's observed output**, not proof that the system is bug-free.

For example, a Checkstyle run reporting zero formatting violations does not justify concluding the application has no SQL injection. A SpotBugs run with zero findings also does not automatically guarantee business requirements, authorization, or correctness of all execution flows. Each tool and each rule evaluates only the properties it supports.

| Scenario | Reasonable Conclusion | Unjustified Conclusion |
| --- | --- | --- |
| Analysis succeeded, 0 warnings across enabled rule set | No warnings reported for the **evaluated scope** | The entire application is completely secure |
| 0 warnings after filtering for high severity only | No remaining **displayed** warnings at the chosen severity | No warnings exist at other severities |
| Scanned only one module and saw 0 warnings | That module had no findings from this scan | Other modules, dependencies, and services are clean |
| Job skipped, analysis errored, or no report produced | **No reliable result to interpret** | The tool verified the code has no bugs |

**Interpretation rule:** A negative result is only meaningful when you know precisely **what was analyzed, how it was analyzed, and whether the analysis completed**.

## 2. Why Can Bugs Still Exist Despite Zero Warnings?

### 2.1. Scan Scope Does Not Cover All Relevant Code

In multi-module Java projects, CI may analyze only one module, branch, or set of changed files. Generated code, test-directory code, third-party library bytecode, or unbuilt artifacts may fall outside scope. Source-scanning tools do not necessarily share the same scope as bytecode-scanning tools.

Imagine an application with two modules, `web` and `core`. The analysis job runs only on `core` and reports 0 warnings. That result **says nothing** about endpoints in `web`, which receive HTTP data and build database queries.

**What to check:** module list, include/exclude paths, source sets, analyzed class list, input artifacts, classpath, and count of files or classes actually processed.

### 2.2. Rules May Be Disabled or Warnings Filtered Out

A tool only detects patterns enabled and supported in its rule set. Rules may be turned off, gated by confidence thresholds, restricted by severity, filtered by a baseline to show only new bugs, or suppressed via annotations, comments, or configuration. The post-filter report can read 0 while raw results still contain findings.

For example, if CI blocks only `HIGH` severity bugs, the absence of `HIGH` bugs does not mean there are no `MEDIUM` bugs or warnings excluded from the summary view.

**What to check:** rule profile, disabled rules, warning thresholds, baselines, suppression files, pre-/post-filter finding counts, and configuration changes between runs.

### 2.3. Control-Flow and Data-Flow Models Are Approximations

To check a program without exercising every runtime scenario, tools construct models such as:

- **Control-flow graph (CFG):** represents branches, loops, and potential paths through the program.
- **Data-flow analysis:** tracks values or their properties across assignments, function calls, and branches.
- **Abstract interpretation:** uses abstract value domains, such as "maybe null," "cannot be null," or "unknown," instead of computing every concrete value.

Models have bounds on time, memory, and precision. An analyzer may merge states at join points, limit call or loop depth, fail to distinguish calling contexts completely, or lack relational information between variables. Under certain designs and rules, these approximations produce **false positives**; under other choices or limits, the tool can **miss bugs**.

Detection capability therefore varies by rule: some rules inspect only syntactic patterns on a single line, while others must trace values across multiple methods and modules.

### 2.4. Dynamic Behavior and Runtime Environment Are Incompletely Modeled

Java uses many mechanisms that make determining execution paths and data flow harder:

- Reflection such as `Class.forName`, `Method.invoke`, and objects instantiated from runtime-configured class names.
- Dependency injection, proxies, AOP, service loaders, or framework handler registration.
- Native code via JNI, scripts, external libraries, or calls to other systems.
- Environment configuration, environment variables, permissions, database contents, and resources present at deployment.
- Dynamic dispatch and call targets that cannot be determined statically from input artifacts.

These mechanisms are **not bugs by themselves**. They reduce our ability to claim that the call graph, data sources, and sensitive sinks seen by the tool are complete.

### 2.5. Analysis Run Failed or Was Skipped

A CI job can still display an overall green check if the scan step has `continue-on-error`, ran on an empty file set, hit parser errors, encountered incompatible bytecode versions, or failed to emit a report. Seeing no warnings in logs **does not prove** the scan succeeded.

Distinguish three statuses:

| Status | Meaning | Action |
| --- | --- | --- |
| **COMPLETED, 0 findings** | Analysis finished and reported no findings within defined scope | Review coverage, configuration, and residual risk |
| **COMPLETED, has findings** | Tool reported potential issues needing triage | Inspect warnings and handle by impact |
| **SKIPPED / FAILED / INCOMPLETE** | No valid or complete analysis result | Fix pipeline or inputs, then re-run |

## 3. Two Java Examples Showing the Gaps of a "Clean" Result

### Example A — Security Bug an Analyzer Can Miss

Suppose a method receives a user name via a controller and builds SQL using string concatenation:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

class UserRepository {
    void findByName(Connection connection, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = '" + name + "'";
        try (Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

When `name` contains untrusted data from an HTTP request, building the query this way carries **SQL injection risk**. A data-flow analyzer can catch it if it links the HTTP source to `executeQuery` (sink) and has an appropriate rule. However, it may not warn if the controller is out of scope, call relationships are lost, the data source is unrecognized, or the rule is disabled.

Thus, **"no warning on this method" is not proof the query is safe**. The preventive fix is passing values via `PreparedStatement` parameters:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

class UserRepository {
    void findByName(Connection connection, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, name);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong("id"));
                }
            }
        }
    }
}
```

Both snippets illustrate **how to evaluate risk from program structure**; they do not imply any specific tool is guaranteed to catch or miss Example A. For dynamically generated table/column names, value parameterization also does not replace allowlisting SQL identifiers.

### Example B — Execution Target Depends on Runtime Configuration

```java
class JobLauncher {
    void launch() throws Exception {
        String className = System.getenv("JOB_CLASS");
        Class<?> type = Class.forName(className);
        Runnable job = (Runnable) type.getDeclaredConstructor().newInstance();
        job.run();
    }
}
```

The execution path after `job.run()` depends on the value of `JOB_CLASS`, the classpath, and classes present at deployment. When an analyzer does not know which classes may be loaded, it cannot infer all behavior behind the call. This does not prove the snippet has a vulnerability; it highlights an **unverified region from static code**. Uncertainty can be reduced by restricting allowed classes, controlling deployment config, and adding integration tests.

## 4. Tool Correctness: False Negatives, False Positives, and Soundness

When comparing scan output against reality, there are four cases:

| Reality | Tool Warns | Tool Does Not Warn |
| --- | --- | --- |
| Bug of considered kind exists | **True positive** | **False negative** (missed) |
| No bug of considered kind exists | **False positive** | **True negative** |

A "0 warnings" report only tells you the **no warning** column was observed. By itself, it does not reveal how many cases are true negatives versus false negatives. Missed bugs require an independent evaluation source: tests, reviews, labeled benchmarks, or operational evidence.

Two common metrics:

- **Precision = TP / (TP + FP):** among emitted warnings, how many are real bugs.
- **Recall = TP / (TP + FN):** among real bugs within evaluation scope, how many were detected.

Recall cannot be inferred from a single 0-warning run because total real bugs are unknown. If there are no real bugs, recall's denominator is 0 and the metric is undefined; if real bugs exist yet none are detected, recall is 0.

In program analysis theory, an analysis that is **sound with respect to a specified property and semantic model** guarantees it will not miss any violation of that property, provided all assumptions hold and the program is fully covered. That is **not** equivalent to claiming "if any SAST tool reports 0 warnings, the program has no bugs." Practical tools typically restrict scope, approximate libraries and runtime, or accept some incompleteness for performance and usability.

Likewise, a tool with "few false positives" does not necessarily have "few false negatives." Reducing warning counts by disabling rules or relaxing thresholds is not a real improvement in detection capability.

## 5. Reading a "0 Warnings" Report in IDE, Build, and CI

When told a pipeline is "clean," inspect the result in order:

1. **Confirm the job actually ran and completed.** Check exit status, parser/analyzer errors, step logs, and report artifact generation. `SKIPPED` or `FAILED` must not be lumped with `PASSED`.
2. **Confirm the right code version.** Tie results to the commit, branch, JDK version, tool, plugin, and build analyzed.
3. **Confirm scope.** Were all required modules, source sets, classes, include/exclude paths, and artifacts covered? If scanning bytecode, was bytecode compiled cleanly from that commit?
4. **Confirm enabled rules.** Record the rule profile version, severity threshold, and check capabilities needed for the recent change.
5. **Check suppressions, baselines, and filters.** Separate total findings, new findings, hidden findings, and accepted-risk findings.
6. **Identify hard-to-analyze areas.** Calls via frameworks, reflection, external libraries, and data from external systems may require separate review or testing.
7. **Relate to real requirements and risks.** "No warnings" does not answer questions like "can user A view user B's data?" if rules and models do not express that authorization requirement.

A short note template can sit beside CI artifacts:

```text
Commit: <commit-id>
Analyzer / version: <tool-and-version>
Result: COMPLETED
Scope: web, core (Java sources and compiled classes)
Active rule profile: <profile-id>
Reported findings: 0
Filtered / suppressed / baseline findings: <counts>
Analyzer errors and skipped files: <counts>
Known blind spots: reflection-based jobs; external service behavior
Other evidence: unit tests, integration tests, security review
Conclusion: No reported findings within the stated scope and rules.
```

This is a **template of facts to record**, not a mandatory output format of a product. When errors, skipped files, or incomplete scope occur, explicitly document the limits instead of replacing them with "verified safe."

### Combining Multiple Sources of Evidence

Static analysis helps evaluate many execution paths that tests have not reached, yet should still be complemented by:

| Activity | What Evidence Does It Add? |
| --- | --- |
| Unit tests and integration tests | Confirms behavior on chosen inputs, states, and integrations |
| Code review tracing source → processing → sink | Manually checks data paths unmodeled by rules |
| Security testing or controlled fuzzing | Finds abnormal behavior on concrete runtime inputs |
| Dependency and deployment configuration checks | Assesses risks from library versions, config, and environment outside code analysis scope |
| Threat modeling and business-requirement review | Identifies design flaws, authorization gaps, or system risks without corresponding rules |

Each activity also has its own limits. Multiple tools reporting 0 findings do not form absolute proof, but independent evidence increases confidence and pinpoints where deeper checking is needed.

## 6. Practice: Evaluating Three Seemingly "Clean" Reports

**Scenario 1.** In the IDE, you see 0 warnings in a Java file. CI has not run analysis on the module containing that file. Can you conclude the module is safe?

**Scenario 2.** The pipeline reports 0 *new findings* after applying a baseline. The raw report still has 18 legacy findings. How should the result be stated?

**Scenario 3.** Analysis completed across all modules and found 0 issues for the SQL injection rule. One endpoint builds SQL via string concatenation, but data flows through a framework adapter class the tool does not model. What should you do?

**Suggested answers:**

1. Not yet. IDE results apply only to the scope and configuration the IDE actually scanned; run proper analysis for the module and verify coverage.
2. "No **new** findings against the current baseline; 18 existing findings remain." Track and address legacy findings by risk level.
3. Do not rely on the 0 count to approve that code. Inspect the data source and query, switch to parameterized queries where appropriate, add tests, and verify whether the rule can analyze that adapter.

## 7. Key Takeaways

- **0 warnings ≠ 0 bugs**; it is the outcome of a bounded check.
- Know the **code scope, rule set, filter settings, versions, and completion status** before interpreting results.
- A missed warning is a **false negative**; a 0-warning report itself cannot measure false negatives.
- In Java, reflection, frameworks, missing bytecode/library info, and runtime configuration are key sources of limitation to examine.
- A trustworthy technical conclusion is **"no issues detected within the inspected scope,"** accompanied by testing evidence, review, and remaining open risks.
