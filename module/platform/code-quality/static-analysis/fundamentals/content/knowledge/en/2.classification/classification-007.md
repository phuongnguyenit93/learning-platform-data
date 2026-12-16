# Style, Correctness, Performance, Security, and Architecture Checks

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, static analysis inspects Java source code and bytecode without needing to execute every input scenario. Tools can parse syntax, build control-flow graphs (CFGs), track data flow, apply abstract interpretation, or match patterns and rules. However, **"static analysis" is not a single defect category**: the same analysis technique can serve very different goals.

This lesson in the **Classification** chapter divides inspection rules into five common categories: **code style, correctness, performance, security, and architecture**. This classification helps developers select tools, prioritize findings, read warnings, recognize false positives, and place checks appropriately in the IDE, build, and CI.

## 1. What Are We Classifying By?

Classify a rule by the **quality attribute it aims to protect**, rather than merely by tool name or internal technique. One tool can contain multiple rule categories; one real issue can also sit at the intersection of two or more categories.

| Check category | Primary question | Example signals | Remediation goal |
| --- | --- | --- | --- |
| **Style** | Does the code follow expression and formatting conventions? | Non-conforming variable names, inconsistent formatting, unused imports | Reduce reading, editing, and review cost, and maintain consistency |
| **Correctness** | Does the code risk producing wrong results or unexpected failures? | Potentially null dereference, unreachable branch, API misuse, resource leak | Prevent bugs and runtime failures |
| **Performance** | Does the implementation risk unreasonable CPU/memory/resource usage? | Redundant repeated computation, repeated object allocation, high-cost operation patterns | Identify optimization candidates and verify via measurement |
| **Security** | Could untrusted data or access controls lead to dangerous behavior? | SQL injection, command injection, hardcoded secrets, unsuitable crypto APIs | Reduce exploitability and vulnerability impact |
| **Architecture** | Do dependencies across system parts obey the intended design? | Reverse layer dependencies, package cycles, modules accessing internal APIs | Preserve boundaries, dependency direction, and evolvability |

For example, a rule detecting SQL queries built by concatenating HTTP data can be categorized as **security** due to injection risk. A rule detecting string concatenation inside a loop can be categorized as **performance** if it focuses on allocation overhead. Both observe string concatenation, yet protect **two different attributes**.

### Two Axes That Should Not Be Conflated

Classification by goal above is **relatively independent** of:

1. **Input format:** Java source code, AST, Java bytecode, dependency graph, configuration, or build outputs.
2. **Analysis technique:** syntactic pattern matching, type analysis, CFG, data-flow/taint analysis, abstract interpretation, call graph, package/module relationship analysis.

For example, null-bug detection can use control flow and data flow; SQL injection detection requires tracking untrusted sources to dangerous sinks; checking module dependency direction can rely on import graphs or bytecode. **Not every rule needs interprocedural analysis**: a class-naming rule only needs syntax, whereas tracing data across multiple methods demands a more complex model.

## 2. Style Category (Style and Conventions)

**Goal:** consistent, readable, and maintainable code. Style warnings are normally comments on how code is written and do not by default prove a bug.

Common topics include class/method naming, line length, whitespace, import ordering, brace placement, constant declarations, complexity thresholds, or code organization conventions. Some rules like "method too long" sit near the boundary between **style**, **maintainability**, and **code smells**: they highlight maintenance risk without proving runtime results are wrong.

Java example:

```java
class user_service {
    int Get_total(int A,int B){return A+B;}
}
```

Under a common Java convention, this can be written more clearly as:

```java
class UserService {
    int getTotal(int first, int second) {
        return first + second;
    }
}
```

Both snippets perform the same operation for `int` inputs; renaming and reformatting unify conventions. **Style does not replace overflow checks**: adding `int`s in both snippets can still overflow under Java semantics.

**How to handle:** auto-format when a stable formatter is available, apply shared conventions project-wide, and avoid conflicting formatters. Style rules are more subjective than correctness rules; weigh their value to the team.

## 3. Correctness Category (Correctness and Bug Patterns)

**Goal:** detect program behavior that may violate API contracts, type assumptions, or execution conditions. Correctness rules commonly check for:

- Potential `NullPointerException`, invalid casts, or contradictory logic branches.
- Misused `equals`/`hashCode`, comparing strings with `==`, wrong variable scopes or conditions.
- Resources like `InputStream`, `Connection`, and `Lock` not being properly released.
- Concurrency hazards such as unsafe shared access or locks not released on exceptions.
- API misuse or ignored return values when an API requires handling them.

Resource lifecycle example:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class ConfigReader {
    String firstLine(Path path) throws IOException {
        BufferedReader reader = Files.newBufferedReader(path);
        return reader.readLine(); // reader is not closed here
    }
}
```

Whether the method succeeds and returns or throws an exception, `reader` is not deterministically closed. An easily verifiable fix:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class ConfigReader {
    String firstLine(Path path) throws IOException {
        try (BufferedReader reader = Files.newBufferedReader(path)) {
            return reader.readLine();
        }
    }
}
```

A rule can detect an "opened without closing" pattern on AST or bytecode, sometimes requiring reasoning across multiple control-flow paths. For APIs with special resource-ownership semantics, the warning may be a **false positive**—for instance, when ownership is transferred to another component responsible for closing. When evaluating, read the API contract and inspect both normal and exception paths.

**How to handle:** prioritize verifying execution paths, type contracts, and reproducible tests. Do not apply blind fixes just to silence warnings: adding `catch (Exception ignored)` can hide bugs and worsen correctness.

## 4. Performance Category

**Goal:** detect code patterns **likely** to incur unnecessary CPU, memory, I/O, or network/database overhead.

A classic example is repeated string concatenation when building a large string:

```java
String joinLines(List<String> lines) {
    String result = "";
    for (String line : lines) {
        result = result + line + "\n";
    }
    return result;
}
```

Because `String` is immutable, concatenating across many loop iterations can allocate intermediate strings and copy data repeatedly; cost grows substantially when total output length is large. A more suitable option here:

```java
String joinLines(List<String> lines) {
    StringBuilder builder = new StringBuilder();
    for (String line : lines) {
        builder.append(line).append('\n');
    }
    return builder.toString();
}
```

This example illustrates the principle, not that every `+` is slow: compilers/JVMs can optimize string concatenation expressions in many cases. Also, the code assumes `lines` is a valid list and preserves the semantics of appending a newline after each element.

Other signal types include compiling `Pattern` repeatedly inside a loop, invoking the same expensive computation multiple times, N+1 queries, repeated file reads, or loading an entire large dataset instead of streaming. Not every tool can deduce the true cost of ORM or network queries from bytecode alone.

**Important limitation:** static detection indicates **performance risk**, not exact runtime measurement. Real cost depends on data size, path hotness, JIT optimizations, GC, and infrastructure. Before changing algorithms or data structures, measure using a benchmark/profiler on representative workloads; compare before and after to avoid misguided optimization.

## 5. Security Category

**Goal:** discover how data, operations, or configuration can violate security properties such as confidentiality, integrity, and access control. Common rules detect untrusted data reaching dangerous **sinks**, unsuitable cryptographic algorithms, sensitive data exposed in logs, or missing authorization checks at critical points.

SQL injection example when `name` comes from a user:

```java
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
try (Statement statement = connection.createStatement();
     ResultSet result = statement.executeQuery(sql)) {
    // Process results
}
```

This allows `name`'s contents to participate in **SQL syntax**. When data is untrusted and not properly handled, this creates injection risk. Use query parameters:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, name);
    try (ResultSet result = statement.executeQuery()) {
        // Process results
    }
}
```

To automatically detect the path from HTTP data to `executeQuery`, a tool may use **taint analysis**:

```text
HTTP request parameter (source)
            |
            v
     Controller / service
            |
            v
   Query-string concatenation
            |
            v
  Statement.executeQuery (sink)
```

This is a simplified model. The analyzer needs to identify **sources**, **sinks**, data-propagation steps, and sanitization operations where appropriate. If data passes through reflection, frameworks, out-of-scope code, or unmodeled APIs, **false negatives** can occur. Conversely, if the tool fails to understand how a value was safely handled, it can emit **false positives**.

**Note:** `PreparedStatement` parameterizes **values**; dynamically constructed table and column names still require separate design safeguards, such as an allowlist of valid identifiers. Parameterized queries also do not solve authorization bugs on their own: a user may execute a valid SQL query yet still access unauthorized data.

**How to handle:** evaluate exploitability along the data path, asset exposure, and defensive controls. Use security testing, authorization review, and configuration checks to complement static findings.

## 6. Architecture Category (Architecture and Dependency Rules)

**Goal:** govern dependency relationships and design boundaries across a system, such as:

- API/controller layers must not access the persistence layer directly and must go through services per project convention.
- The `domain` module must not depend on `infrastructure`.
- Packages or modules must not form dependency cycles.
- Only designated areas may use internal APIs, specific frameworks, or marked classes.
- Each bounded context has permitted reference boundaries.

Example of an intentional structure:

```text
com.example.api         --> com.example.service
com.example.service     --> com.example.domain
com.example.persistence --> com.example.domain
```

If a class in `com.example.domain` imports `com.example.persistence.SqlUserRepository`, the "domain does not depend on persistence" boundary is broken. The code may **compile and run correctly** while still violating design, making testing harder and increasing coupling on change.

An architecture rule can be expressed as a check:

```text
RULE: No class in ..domain.. may depend on ..persistence..
INPUT: class/package dependency graph of compiled Java classes
FAIL WHEN: an edge from domain to persistence is found
```

This is **rule pseudocode**, not the configuration syntax of any specific tool. In Java, you can use **ArchUnit** in tests to verify class/package dependencies, or use **jdeps** to inspect bytecode/module dependencies and apply custom rules. Data derived from imports, bytecode, and static calls may not fully capture dynamic links via reflection or runtime configuration.

**How to handle:** compare against architecture diagrams and real design decisions. If the architectural change is valid, deliberately update the rules and design docs; otherwise, fix the dependency direction or introduce an appropriate abstraction. Avoid adding permanent suppressions simply because structural refactoring is inconvenient.

## 7. Why Can One Warning Belong to Multiple Categories?

The five categories are **lenses for prioritization and remediation**, not mutually exclusive boxes.

| Example | Typical primary category | Related categories | What to verify |
| --- | --- | --- | --- |
| Concatenating user input into an SQL string | Security | Correctness | Data source, query construction, access controls |
| Not closing a database connection | Correctness | Performance/reliability | Open/close paths and connection pool exhaustion risk |
| Long method with many branches | Style/maintainability | Correctness | Whether complexity hides real logic defects |
| Domain layer directly calling a database adapter | Architecture | Maintainability, testability | Whether dependency direction violates agreed principles |
| $O(n^2)$ processing algorithm on a hot call path | Performance | Availability | Input size, call frequency, CPU/latency measurements |
| Using an unsafe crypto library or API | Security | Correctness | Context, algorithm, key and data management |

Consequently, **severity cannot be inferred from category alone**. A style error can sometimes block a merge for violating team standards, while a performance suggestion may be deferred if it only affects a rarely executed path. Conversely, an easily exploitable security flaw may demand immediate action even if only a few lines of code are involved.

Do not equate:

- **Category:** which quality attribute the issue pertains to.
- **Severity/impact:** how bad the consequences could be in the current context.
- **Confidence:** how strong the tool's evidence is and how likely the warning is true.
- **Priority:** when the team decides to fix it, based on risk, scope, cost, and release requirements.

## 8. Java Tools and Placing Them in the Workflow

The tools below illustrate **common areas of focus**, not the full feature set or detection guarantees of each tool:

| Tool / approach | Common usage scope | Common input / integration points |
| --- | --- | --- |
| **Checkstyle**, formatters | Java formatting conventions and style | Source code, IDE, Maven/Gradle, CI |
| **PMD** | Many code-quality rules, bug patterns, and some performance hints | Source code, build, CI |
| **SpotBugs** | Bug patterns and corresponding extension rules | Compiled `.class` bytecode, build, CI |
| **Error Prone** | Java bug patterns detectable during compilation | Java compiler/build |
| **SonarJava/SonarQube** | Configurable quality and security rules, reporting, and quality gates | Project analysis, CI, and results dashboard |
| **CodeQL/Semgrep** | Queries or rules, including data-flow checks for supported vulnerability classes | Source/code database, CI, change review |
| **ArchUnit**, **jdeps** | Testing dependency boundaries / inspecting Java dependency relationships | Test code/bytecode or JDK tool |

In practice, a project might use a **formatter and Checkstyle** for fast feedback, **SpotBugs or Error Prone** for bug patterns, a security rule suite for data flow, and **ArchUnit** for layering rules. Exact integration depends on the build ecosystem and tool version; consult the documentation for the version in use before configuring.

### Integration Suggestions Along the Feedback Loop

1. **While typing in the IDE:** run formatter, inspections, and fast rules to fix simple issues before committing.
2. **During local build/test:** enforce style rules, bug patterns, and fast architecture rules consistently with CI.
3. **On pull requests:** run analysis on the exact commit with all relevant modules; attach results with file paths, rule IDs, severities, evidence, and job status.
4. **In deep or scheduled CI:** run cross-module security analysis, dependency checks, and expensive rule sets; manage legacy backlog with an explicit baseline.
5. **When assessing performance:** prioritize profilers/benchmarks to verify impact on representative workloads after receiving static hints.

A conceptual pipeline:

```text
Java Source
   |
   +--> Formatter / style checks ------------------+
   |                                               |
   +--> Compile --> Bytecode --> bug patterns ------+--> Report / gate --> Review
   |                     |                         |
   |                     +--> architecture rules ---+
   |
   +--> Security rules / data-flow checks ----------+
   |
   +--> Tests and performance evidence -------------+
```

Not every tool has to run in this exact sequence: some work on source and AST, some need classpath or compiled bytecode, and some run directly inside the compiler. **Checking whether a job succeeded or was skipped** is just as important as reading the warning count.

### Reading and Triaging a Finding

Suppose CI reports:

```text
Rule: resource-not-closed
File: ConfigReader.java
Location: method firstLine
Category: correctness
Severity: medium (per project profile)
Evidence: opened reader may exit without close
```

Instead of looking only at the `medium` label, check:

1. **Which attribute does the rule protect?** Here it is closing resources properly across their lifecycle—the correctness category.
2. **Which execution path creates the risk?** Can it exit via `return` or an exception before `close`?
3. **What are the conditions and assumptions?** Is there ownership transfer or automatic closing elsewhere?
4. **What is the real impact?** Is the call frequent, and is the resource scarce?
5. **How to fix and verify?** Apply `try-with-resources`, re-run the rule, and run appropriate tests.

For other findings, the questions shift: security checks source → sink paths and exploitability; performance checks benchmarks; architecture compares against design boundaries. There is no single "fix all warnings" recipe applicable across every category.

## 9. Limitations of Classification and Tool Output

Static analysis is an important source of evidence, but it does not cover all system behavior:

- **False positive:** the tool warns of a risk, yet in actual context that path cannot occur, or the property is still preserved.
- **False negative:** a real defect exists, yet the rule is disabled, scope is incomplete, the model fails to recognize it, or the tool does not support that defect class.
- **Configuration sensitivity:** suppressions, rule profiles, severity thresholds, JDK versions, classpath, and module scope can all alter results.
- **Runtime blind spots:** live traffic, production data, external-service exceptions, JIT optimizations, and deployment authorization models may not be fully visible in static analysis.
- **Architectural quality is not purely mechanical:** a tool can prove a dependency edge violates a written rule; whether that rule itself suits business needs still requires a designer's judgment.

Even when all categories report **0 findings**, the accurate conclusion is "no warnings reported **within the checked scope and configuration**." That is not a certification that the application has no bugs, performance risks, or vulnerabilities. Supplement it with code review, unit/integration tests, security testing, performance measurement, and architecture review based on requirements.

## 10. Classification and Prioritization Exercises

Assign each scenario to a **primary category**, note secondary categories if needed, and select the evidence to verify before deciding on a fix:

1. A Java class is named `order_service` in a project following PascalCase conventions.
2. An `InputStream` is opened in a method and left unclosed on an early `return` path.
3. A loop processing hundreds of thousands of items uses repeated `String` concatenation.
4. An HTTP parameter is concatenated into an SQL statement executed via `Statement`.
5. The domain layer directly imports a JDBC implementation class in the infrastructure layer, violating project rules.
6. A method uses `==` to compare the contents of two `String` objects.
7. The pipeline reports "0 findings," yet the security check job was skipped because a module failed to compile.

**Reference answers:**

| Scenario | Primary category | What to verify |
| --- | --- | --- |
| 1 | Style | Naming convention and applicability scope |
| 2 | Correctness | Resource ownership and closing paths, including on exceptions |
| 3 | Performance | Data size, allocation cost, benchmark results |
| 4 | Security | Data source, path to sink, parameterization, and permissions |
| 5 | Architecture | Design boundaries, dependency graph, and architectural decisions |
| 6 | Correctness | Intent of reference vs. value comparison; contract-based tests |
| 7 | Not a valid "clean" finding | Job status, analyzed artifacts, and skip reason; fix build and re-run |

Scenario 2 can affect performance/availability if resources are exhausted; scenario 4 can also cause correctness bugs; scenario 7 is a **verification-pipeline reliability issue** and must not be treated as "no security bugs."

## 11. Summary

- **Style** protects consistency; **correctness** finds bugs; **performance** flags cost risks; **security** finds exploit paths/risks; **architecture** protects dependency boundaries.
- **Rule category, analysis technique, severity, and confidence are distinct concepts.**
- The same tool can support multiple categories; the same code snippet can trigger warnings across multiple categories.
- Fixes should follow **the evidence appropriate to the risk type**: tests for correctness, benchmarks for performance, source–sink inspection for security, and dependency graphs for architecture.
- When integrating Java tools into **IDE, build, and CI**, verify scope, versions, rule profiles, job status, and hidden/suppressed findings; **0 warnings does not mean 0 bugs**.
