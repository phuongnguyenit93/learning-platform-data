# How Static Analysis Complements the Compiler, Testing, and Code Review

## Learning Objectives

After this lesson, you can:

- Distinguish what the **compiler**, **static analysis tools**, **testing**, and **code review** can conclude about the same piece of code.
- Explain why control-flow, data-flow, and security-rule analysis can find bugs even when Java code compiles cleanly and existing tests pass.
- Read a warning, verify the fault-inducing path, evaluate *false positives*, and integrate analysis results into the IDE, build, CI, and review workflow.

In code quality engineering, these four activities are **complementary layers of evidence**. None of them alone guarantees a program is correct or secure. Static analysis is especially valuable because it inspects source code or bytecode **without running the program on real inputs**; as a result, it can expose paths that the test suite has never triggered.

## 1. Each Layer Answers a Different Question

| Activity | Primary Question | How Evidence Is Produced | Strengths | Typical Limitations |
| --- | --- | --- | --- | --- |
| **Compilation** (`javac`) | Is the program valid according to syntax and language/type rules? | Parses syntax, checks types, names, access modifiers, and some control-flow constraints. | Catches errors blocking bytecode generation; clear verdicts on language rules. | Code that compiles can still throw `NullPointerException`, leak data, or fail business logic. |
| **Dedicated static analysis** (SpotBugs, PMD, SonarJava, FindSecBugs...) | What bug patterns, dangerous data flows, or abnormal states might occur? | Traverses source/bytecode; builds control flow, data flow, infers states, and matches rules. | Explores many paths without preparing inputs and runtime environments for each path. | Depends on models and configuration; can emit false alarms or miss bugs. |
| **Testing** (JUnit, integration, end-to-end...) | Given these specific inputs and environment, does the system produce expected outcomes? | Executes the program and compares results, state, or side effects against assertions. | Confirms real behavior, runtime interactions, and observable business requirements. | Covers only the scenarios, data, and environments executed or generated. |
| **Code review** | Does the change match intent, maintainability, architecture, security, and business domain? | Humans read the diff, design context, requirements, tests, and accompanying warnings. | Catches wrong requirements, poor design decisions, and contextual risks. | Demands attention; easily misses repetitive errors, rare branches, and long data paths. |

One distinction to make: **the compiler itself also performs some static analysis**. In this lesson, "static analysis" mainly refers to additional tools beyond the minimal checks of `javac`. This is a distinction by **intended usage**, not two completely separate techniques.

For instance, `javac` rejects assigning a `String` to an `int` variable, but normally does not prove every object dereference is non-`null`. Dedicated static analysis tools can track `null` state across branches. Testing reproduces bugs with concrete inputs, while reviewers decide whether a fix matches business behavior.

## 2. What Does a Static Analysis Tool See?

For Java, tools can read **source code** (e.g., an abstract syntax tree, AST) or **bytecode** in `.class` files. Bytecode analysis typically runs after compilation; source-based analysis may run before or after compilation depending on the tool.

```mermaid
flowchart TD
    A[Java code change] --> B[Compiler checks syntax and types]
    A --> C[Static analysis on source code]
    B --> D[.class bytecode]
    D --> E[Static analysis on bytecode]
    D --> F[Execute unit and integration tests]
    C --> G[List of findings]
    E --> G
    F --> H[Test results and coverage]
    G --> I[Triage, fix, and verify]
    H --> I
    I --> J[Code review with business context]
```

To go beyond syntax, analyzers typically combine the following techniques:

1. **Control-flow graph (CFG):** splits a method into basic blocks and connects `if` branches, loops, `return`, and exceptions. The CFG lets the tool ask: "Is there any path to this statement when condition X holds?".
2. **Data-flow analysis:** propagates facts across CFG blocks, such as "this variable may be `null`", "has the resource been closed?", or "this value came from external input". Facts are typically merged where multiple branches converge.
3. **Abstract interpretation:** instead of computing every concrete value, the tool uses approximate states like `NULL` / `NON_NULL` / `UNKNOWN`, or "unsanitized input". This makes analysis tractable, though it may lose precision.
4. **Detection rules:** match inferred states against dangerous operations, such as calling a method on a potentially `null` object, using untrusted data to build a SQL query, or opening a resource without closing it. Some rules only detect syntax patterns; others require tracing across multiple functions.

Analysis information can be limited by reflection, dynamic class loading, native code, unmodeled libraries, custom configurations, or overly complex paths. Hence, "no warnings" does not mean "no bugs."

## 3. Example: Compiles Cleanly, Tests Pass, Yet Has a `null` Bug

Suppose a service checks the `X-Token` header from a request converted into a `Map<String, String>`:

```java
import java.util.Map;

final class Auth {
    static boolean hasToken(Map<String, String> headers) {
        String token = headers.get("X-Token");
        if (token == null) {
            return !token.isBlank(); // Bug: token is definitely null here
        }
        return !token.isBlank();
    }
}
```

**Compiler:** valid for Java 11 or later. `token` has type `String`, `isBlank()` exists, and all branches return `boolean`. Type validity does not equal runtime safety.

**Existing tests:** a test using only `Map.of("X-Token", "abc")` will pass. It provides no evidence for the missing-header case. High coverage on other lines also does not guarantee the dangerous branch was tested.

**Static analysis:** on the `if (token == null)` branch, the abstract state of `token` is `NULL`; calling `token.isBlank()` requires an object. A dereference-detection rule can report `NullPointerException` on that exact branch. This gives the developer a concrete path to verify.

**Reviewer:** beyond confirming the NPE risk, the reviewer should ask: "When the token is missing, should it return `false`, throw an authentication error, or follow a different policy?". The tool does not automatically know `Auth`'s business contract.

If the specification says "a missing token or whitespace-only token is invalid," fix it as follows:

```java
static boolean hasToken(Map<String, String> headers) {
    String token = headers.get("X-Token");
    return token != null && !token.isBlank();
}
```

Then add regression tests using JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

class AuthTest {
    @Test
    void missingTokenIsRejected() {
        assertFalse(Auth.hasToken(Map.of()));
    }

    @Test
    void blankTokenIsRejected() {
        assertFalse(Auth.hasToken(Map.of("X-Token", "   ")));
    }

    @Test
    void presentTokenIsAccepted() {
        assertTrue(Auth.hasToken(Map.of("X-Token", "abc")));
    }
}
```

This is the key collaboration: **static analysis highlights the risky branch → human confirms requirements → code is updated → tests prove expected behavior → re-run analysis to confirm warning is gone**. Silencing the warning without adding tests misses the chance to prevent regression.

## 4. Security Example: Static Analysis Traces Data Across Multiple Steps

Another bug occurs when untrusted data is concatenated into a SQL statement:

```java
// email originates from a user-supplied HTTP parameter.
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
try (Statement statement = connection.createStatement();
     ResultSet rows = statement.executeQuery(sql)) {
    // Read results...
}
```

The code may **compile**, tests with ordinary emails may **pass**, and even reviewers may skim past string concatenation. A security analyzer capable of *taint* tracking looks for the relationship:

| Element | In the Example | Meaning to the Analyzer |
| --- | --- | --- |
| **Source** | HTTP parameter `email` | Externally controlled, untrusted data. |
| **Propagation** | `email` concatenated into `sql` | "Untrusted" status propagates to the query string. |
| **Sink** | `statement.executeQuery(sql)` | Query is executed; SQL structure can be influenced by input data. |
| **Mitigation** | Parameterizing the query | Separates SQL structure from user-supplied values. |

Fix using `PreparedStatement` with placeholders:

```java
String sql = "SELECT id FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    try (ResultSet rows = statement.executeQuery()) {
        // Read results...
    }
}
```

Merely passing an already-concatenated SQL string to `prepareStatement(sql)` does **not** fix the issue; input values must be passed separately via `setString` or an appropriate parameter setter. Likewise, whether a security tool detects this flow depends on library models, analysis scope, and whether it sees both the HTTP source and the SQL execution sink.

Post-fix tests should verify query behavior with special data and data-access permissions per business requirements. Static analysis gives clues about dangerous paths; integration tests verify functionality against real drivers and databases or equivalent test environments.

## 5. What Does Static Analysis Help Code Review Focus On?

When machine rules consistently check `null` dereferences, error-prone APIs, unclosed resources, or sensitive data patterns, reviewers no longer rely on memory to spot every repetitive mistake. Review time can go toward questions machines struggle to answer:

- Does the change satisfy API contracts, user permissions, and business logic?
- Are error handling, empty data, and race conditions aligned with system behavior?
- Are trust boundaries between web, service, and database components clear?
- Does a new warning point to a real bug, or is it bounded by the analysis model?

A warning may include **rule**, **location**, **severity**, **confidence**, **data-flow path**, and **remediation guidance**. Field names/definitions vary by tool; in particular, severity is not the probability that a bug will definitely occur.

Handle warnings in this order:

1. **Read the specific rule and location.** Understand the condition the tool considers risky, not just the `High` or `Critical` label.
2. **Reconstruct the path.** For data-flow warnings, find the source, each transformation, branch conditions, and the sink. For NPE warnings, check how the value can become `null`.
3. **Cross-check contracts and runtime environment.** Is input validated earlier? Are there annotations, invariants, sanitizers, permissions, or infeasible branches unknown to the tool?
4. **Triage with justification.** Fix confirmed bugs; add tests or observability if evidence is insufficient; if a *false positive*, document the exact reason and proof.
5. **Fix at the root cause and verify.** Add regression tests where appropriate, re-run the tool, and check impact on other functionality.

A **false positive** is when the tool warns, yet the fault-inducing path or state is actually infeasible under valid conditions. For example, an analyzer does not know that `validateAndNormalize()` always rejects invalid values, so it still flags data entering `executeQuery` as dangerous. Do not guess it is a false positive just because "the system runs fine": point to the invariant or test proving it, and verify the control measure is truly safe.

A **false negative** is a bug that exists but goes undetected by the analyzer. This may happen because rules do not cover the bug pattern, libraries are unmodeled, reflection is used, or the tool bounds analysis depth. **Ignored warnings** also differ from false negatives: the tool flagged the risk, but the process did not address it. Thus, do not use zero warnings as a security certificate.

When forced to suppress a verified false warning, suppress at the smallest scope (a single line, method, or warning identifier), state the specific reason, and review periodically. Globally suppressing an entire bug category just to turn CI green can hide real findings later.

## 6. Where Should Static Analysis Sit in the Java Lifecycle?

A team can place check layers in a feedback chain from fast to slow:

| Stage | Activity | Feedback Goal |
| --- | --- | --- |
| **While typing in the IDE** | IDE type checks and source rules that run instantaneously | Flag bugs on the spot, enabling fixes before committing. |
| **Before commit / in pull requests** | Compilation, unit tests, source or bytecode analyzers on changed code | Catch new issues early, giving authors exact locations and fix direction. |
| **Build/CI** | Run automated tests and analyzers configured in Maven/Gradle | Consistent results between local machines and CI; clear quality thresholds. |
| **Review and merge** | Reviewers inspect diffs alongside analysis reports and test results | Evaluate correctness, system impact, and warning triage. |
| **Periodically** | Upgrade rule sets, review baselines and legacy warnings | Prevent warning debt from accumulating or missing new rules. |

In the Java ecosystem, examples play different roles:

- **Checkstyle:** primarily supports code style and structure rules; do not treat style results as security proof.
- **PMD / SonarJava:** provide many quality rules and bug-pattern detection on source code; data-flow capabilities depend on rules, versions, and configuration.
- **SpotBugs:** analyzes Java bytecode to find bug patterns; requires compiling classes before analysis.
- **FindSecBugs:** extends SpotBugs with security rules; requires adding the corresponding plugin and checking framework support.

Example with a Maven project: configure the analysis plugin in `pom.xml` and bind the right goal to the build lifecycle. CI can then invoke:

```bash
mvn -B clean verify
```

This command **does not automatically enable every static analysis tool**: only plugins and goals declared/bound in `pom.xml` run during the lifecycle. For bytecode tools like SpotBugs, ensure the `compile` step finishes before the analysis step. Gradle projects apply the same principle when configuring tasks and dependencies; IDEs should share the core rule set with CI to minimize result discrepancies.

A pragmatic CI policy may include:

1. **Block new bugs of agreed risk levels**, especially guaranteed crashes or confirmed critical security issues.
2. **Separate new warnings from legacy debt** using a baseline with owners and a paydown plan; do not turn the baseline into a permanent ignore list.
3. **Keep results traceable** with file paths, line numbers, rule IDs, and detection paths; reviewers need to see why CI failed.
4. **Have a documented exception process:** verified false positives can be suppressed with justification and narrow scope.
5. **Measure real effectiveness:** fix quality, recurring bugs, rule usefulness, and feedback latency; do not chase low warning counts at all costs.

If using multiple analyzers, rules may report duplicates. Teams should standardize priority levels and deduplicate when aggregating, avoiding counting one defect as multiple separate issues.

## 7. Practice Scenarios: Using the Right Check Layer

Match each scenario with the **most suitable** detection or verification layer, then review the explanation:

| Scenario | Layer to Prioritize | Why? |
| --- | --- | --- |
| Assigning a `String` to an `int` variable. | **Compiler** | This is a language-defined type error; `javac` must reject it. |
| A method dereferences a potentially `null` variable in a rare branch. | **Static analysis**, then **regression testing** | Flow analysis points to the risky branch; tests with matching inputs confirm post-fix behavior. |
| The system calculates shipping fees incorrectly against a new policy. | **Code review with business requirements** and **testing** | Machines only know "correct" if requirements are encoded into rules/tests; reviewers check against policy. |
| HTTP data enters a SQL query via string concatenation. | **Security static analysis**, then **integration testing** | Taint analysis traces source and sink; tests verify query logic after parameterization. |
| A feature fails only when two requests update data concurrently. | **Concurrency/integration testing**, combined with review and relevant rules | Actual interleavings may need reproduction; static analysis helps but does not automatically catch all race conditions. |

### Self-Check Questions

1. Why does "`mvn test` passes" not prove the code has no SQL injection vulnerability?
2. When a dereference warning appears, what branching conditions must be checked before suppressing?
3. Why can bytecode analysis rules not run on uncompiled Java classes?

**Answer hints:** (1) The test suite executes only designed paths and data; attack inputs may be missing. (2) Determine whether the variable can truly be `null` at the dereference point, and verify invariants and preceding guards. (3) Bytecode tools require `.class` files as input, so compilation is a prerequisite.

## Takeaways When Applying

Static analysis detects **potential risks from program structure and flow**; compilation confirms language validity; testing confirms **behavior on executed cases**; review applies **human context** to decide proper design and requirements. An effective workflow connects these four outputs into a loop: **detect → understand path → fix root cause → add test evidence → evaluate in review → re-check in CI**. That combination reduces defects and security risks far better than relying on a single tool alone.
