# Choosing Tools by Target Property and Input Type

A Java project whose build succeeds can still contain `NullPointerException`, SQL injection data paths, resource leaks, or code that is very difficult to maintain. There are many static analysis tools to find such issues, yet **no single tool is automatically best suited for every goal and every type of input**. A convention checker on source code does not replace a bytecode analyzer; a taint analysis tool does not necessarily verify naming rules accurately; and scanning declared libraries for vulnerabilities belongs to a different class of evidence.

For example, if a team only has a compiled `.jar` file without source, an analyzer that directly reads **JVM bytecode** will have an advantage over a tool requiring source code. If the goal is to check naming conventions before compilation, a tool working on **the AST from Java source** is usually more suitable. If you need to know whether data from `HttpServletRequest.getParameter` can flow across multiple methods to `Statement.executeQuery`, you must evaluate **interprocedural taint/dataflow capability and library models**, rather than merely looking at the label "security scanner".

This lesson belongs to the **Java Tools** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. Its focus is **choosing tools by the property to check and the type of input**, connecting the principles of source/bytecode static analysis, CFG, dataflow, abstract interpretation, and bug/security detection rules with practical deployment in **IDE, build, and CI**.

> **Tool selection principle:** Start from the **question to verify**, then determine the **inputs actually available**, the **type of evidence needed**, and the **limits of the engine**. Do not choose a tool just because it has many rules, many green badges, or reports few warnings.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish four input groups: **Java source/AST**, **source with compilation**, **class/JAR bytecode**, and **dependency/SBOM metadata**, as well as cases requiring runtime configuration and library context.
2. Match target properties such as **style, bug pattern, nullability, API contract, resource leak, SQL injection, taint, concurrency, and dependency risk** to the appropriate analysis capability.
3. Accurately describe the typical roles and limits that need verification for **Checkstyle, PMD, SpotBugs, Error Prone, NullAway, Checker Framework, SonarQube, CodeQL, and Semgrep**.
4. Understand why a program that compiles is not necessarily scanned, and why having a dependency on the classpath does not mean the analyzer checked every path inside the dependency.
5. Interpret `0 findings`, `PASS`, `UNKNOWN`, and missing-model/type warnings with scope-accurate conclusions.
6. Design a small experiment to compare **detection quality, FP/FN counts, explainability, coverage, and runtime cost** before selecting a toolset.
7. Build a strategy combining IDE, local build, PR CI, and deep scans as needed without losing critical data boundaries.

## 2. Two Independent Axes: Target Property and Available Input

You cannot choose the right tool without separating two questions:

- **Property**: What do I need to detect or prove?
- **Input/artifact**: Do I have raw Java code, AST, compiled classes, JARs, build configuration, a dependency graph, or only an external artifact?

### 2.1. Commonly Requested Properties

| Property Group | Example Questions | Required Evidence |
| --- | --- | --- |
| **Style / convention** | Do class names, imports, braces, and element order follow conventions? | Source/token/AST structure and style rules |
| **Maintainability** | Is there dead code, high complexity, duplicated structure, or error-prone APIs? | Source AST, CFG, or corresponding heuristics |
| **Correctness / bug pattern** | Are there division by zero, NPE, ignored return values, or API misuse? | Types, control/data flow, bytecode, or compile-time semantics |
| **Nullness / contracts** | Can the receiver be null on any path to its use site? | Types, nullability contracts, flow sensitivity, summaries |
| **Resource lifecycle** | Are streams/connections closed properly on exceptional paths as well? | CFG, resource state, ownership, exceptional paths |
| **Security / taint** | Does untrusted input reach dangerous SQL, shell, path, or HTML sinks? | Source–propagation–sink, sanitizer context, call graph |
| **Concurrency** | Is there misuse of locks, shared state, atomicity, or thread-safety annotations? | Thread, lock, and heap models; may require runtime evidence |
| **Dependency risk** | Does the project use library versions with advisories, license issues, or supply chain risk? | Dependency graph, actual versions, metadata/advisories; usually SCA |

There is no single abstract "Java safety" metric that all rules measure directly. A rule reporting missing braces **does not prove** the software has a vulnerability; a rule finding SQL injection **does not prove** tenant authorization is correct.

### 2.2. Different Types of Inputs

| Input | What information is present? | What is missing or hard to know? |
| --- | --- | --- |
| **Java source `.java`** | Names, expressions, AST, comments, source annotations, code order | Some types/call targets if classpath is missing; ungenerated implementations |
| **Java source + javac/type information** | Resolved types, overloads, symbols, annotations, checked syntax tree | Dynamic runtime implementations, libraries lacking models, deployment configuration |
| **Java bytecode `.class`** | Opcodes, actual post-compilation control flow, descriptors, exception tables, some metadata | Comments/source layout, some non-retained annotations, runtime reflection/native code |
| **JAR + dependency/classpath** | Multiple classes, API signatures, library bytecode if present | Runtime-loaded classes may differ; not every JAR is analyzed directly |
| **Build metadata / lockfile / SBOM** | Dependency coordinates and versions, software components | Insufficient to describe dataflow paths or business logic bugs in source |
| **Runtime configuration / deployment manifest** | Environment options, permissions, and declared execution setup | Cannot infer every runtime state statically from configuration |

**Choosing the wrong input can make a rule appear to work while producing weak evidence.** For example, a nullability checker needs exact overloads and library postconditions, not merely seeing a string containing `.length()`.

### 2.3. Initial Decision Diagram

```mermaid
flowchart TD
    A["Quality goal"] --> B{"Which input type is available?"}
    B -->|"Java source"| C["Source AST / javac / semantic analysis"]
    B -->|"Compiled class / JAR"| D["Bytecode analyzer"]
    B -->|"Dependency graph / SBOM"| E["SCA / dependency policy"]
    B -->|"Both source and build"| F["Combine multiple analyses"]
    C --> G["Evaluate rules, types, CFG, models"]
    D --> G
    F --> G
    E --> H["Match advisories, versions, usage scope"]
    G --> I["Test TP/FP + coverage + runtime"]
    H --> I
    I --> J["Suitable IDE / Build / CI profiles"]
```

The diagram is a **selection framework**, not proof that every tool in a group implements all listed techniques.

## 3. Analysis Architecture: What Kind of Evidence Is Needed?

### 3.1. Local Rules on the AST

Example:

```java
public class order_service {
    public void work( ) {
        if (true)
            System.out.println("done");
    }
}
```

A style rule can check class naming, formatting, or require braces for `if`. These issues reside directly in source/tokens/AST, requiring no SMT solver or whole-project call graph.

**Suitable tool category:** a source/style checker or formatter/linter with code-structure rules. Do not use it to conclude "there are no NPEs in the entire application".

### 3.2. CFG and Dataflow Analysis

```java
static int count(String input, boolean reset) {
    if (input == null) {
        return 0;
    }
    if (reset) {
        input = null;
    }
    return input.length();
}
```

To detect an NPE at `input.length()`, the detector must understand that `input != null` after the guard, yet it can be reassigned to null. Error path:

```text
input initially != null
AND reset == true
-> input = null
-> input.length() throws NullPointerException
```

A regex searching for `.length()` or a rule that only checks whether a preceding null guard exists is insufficient. A flow- and branch-sensitive analysis or symbolic execution is more appropriate.

### 3.3. Bytecode and Compiler Semantics

```java
static int primitive(Integer value) {
    return value; // Unboxing: can throw NPE if value == null.
}
```

The key point is the **unboxing** from `Integer` to `int`. Analysis from bytecode can observe the operation after the compiler lowers the expression into the corresponding call, while a source analyzer with type information can also understand these semantics.

Never claim "bytecode is always more accurate than source": both have different strengths, and **result quality depends on the rule/engine**. Bytecode can lose comments and source layout, whereas source-only analysis does not always see post-compile generated implementations.

### 3.4. Interprocedural and Taint Analysis

```java
static String normalize(String input) {
    return input == null ? "" : input.strip();
}

static void query(java.sql.Connection conn, String untrusted)
        throws java.sql.SQLException {
    String normalized = normalize(untrusted);
    String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";
    try (java.sql.Statement statement = conn.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

If `untrusted` comes from an external source and `normalize` only handles whitespace, it can still affect SQL syntax. An analyzer aiming to detect this path needs to model the relationship:

```text
source -> argument of normalize
       -> return value derived from argument
       -> SQL string concatenation
       -> Statement.executeQuery(String)
```

You must ask **whether the tool actually tracks flow across methods**, whether it has accurate summaries for `String.strip` and JDBC, and whether it distinguishes `Statement.executeQuery(String)` from values bound via `PreparedStatement`. The label "taint analyzer" alone does not guarantee every interprocedural path or every framework is supported.

## 4. Map of Java Tools by Task Group

This is an **orientation table, not a ranking table**. Specific capabilities, supported Java versions, licenses, IDE/CI integrations, rule packs, and especially interprocedural analysis can vary by **version and deployment mode**.

| Tool | Prominent Input / Integration Point | Typically Suitable Goals | Do Not Assume by Default |
| --- | --- | --- | --- |
| **Checkstyle** | Java source and rule-based token/AST checks | Naming, imports, coding conventions, source structure | Proving NPEs, taint/security, or runtime correctness |
| **PMD** | Primarily Java source with AST and code analysis rules | Code smells, maintainability, some bug patterns and security rules | Every rule has interprocedural dataflow or complete models |
| **SpotBugs** | `.class`/JAR bytecode with auxiliary classpath | Bug patterns in compiled JVM code, API misuse, some null/resource patterns | Comprehensive SQL injection or all-library coverage by default |
| **Error Prone** | Analyzes during `javac` compilation of Java | Compile-time bug checks, Java API misuse, type-aware analysis | Running directly on source-less JARs or being a full taint engine |
| **NullAway** | Nullness checker integrated with Error Prone/javac; requires configuring code scope | Pragmatic nullability on integrated Java source | Proving full runtime nullness when libraries lack contracts |
| **Checker Framework** | Pluggable type-checking on Java source during compilation | Nullness contracts and specialized type qualifiers/checks | Automatically understanding all APIs/annotations without setup |
| **SonarQube** | Sonar scanner/analysis pipeline, Java source + semantic context and compiled classes when required | Mixed rule sets, dashboards, quality profiles, quality gates | Turning on the server automatically scans all source/bytecode |
| **CodeQL** | Extracts program into a database and runs queries | Structural queries and dataflow/taint, security/correctness within supported scope | Reading a standalone JAR replaces the extraction process |
| **Semgrep** | Source-based scanning, pattern rules, and taint modes depending on engine/mode | Specific rules, patterns, dataflow/security checks when supported | Every taint rule is automatically interprocedural/whole-project |
| **SCA tools** | Dependency manifests, resolution graph, SBOM, metadata | Known dependency vulnerabilities, policy/license inventory | Directly detecting NPEs or string-concatenated SQL bugs in app code |

Examples of SCA include dependency/advisory scanners and pipelines generating/reading SBOMs. **SCA complements SAST**; it is not a replacement branch for all code defects.

### 4.1. Why Can't You Just Count Rules?

One analyzer may split a null dereference pattern into separate "definite", "possible", and "return contract" rules; another may use one rule with several evidence types. Thus **1,000 rules are not inherently stronger than 100 rules** without examining coverage of the target properties.

You must evaluate evidence quality per **specific goal** and codebase, rather than measuring value by the number of checkboxes.

## 5. Checkstyle: When the Goal Is Java Source Conventions

### 5.1. Where It Fits

Checkstyle is typically useful when you want to check:

- Names of classes, methods, variables, and constants;
- Imports, braces, layout rules, and certain syntactic structures;
- Consistent conventions across a team;
- Custom rules based on the Java syntax tree representation.

Example:

```java
class Customer_service {
    void Process() {
        System.out.println("ok");
    }
}
```

A convention set may require class names like `CustomerService` and method names like `process`. This is a maintainability policy; it does not prove runtime defects.

### 5.2. Limitations

If the requirement is "the `CustomerService` component cannot dereference null on any path", choosing Checkstyle naming rules does not address that property. A style configuration reporting `PASS` only proves that the enabled style rules are satisfied on the source code in scope.

### 5.3. When to Choose It

When a project wants **fast, low-cost feedback and uniform coding conventions**, Checkstyle can complement a formatter and code review. You must decide which rules are mandatory (e.g., readability structures) and which are mere preferences to avoid unnecessary CI disputes.

## 6. PMD: Code Structure, Maintainability, and Selected Bug Patterns

PMD provides rules on Java source, suitable for issues such as code smells, redundant expressions, duplicated structures, complexity, and error-prone coding patterns.

### 6.1. Dead Assignment Example

```java
static int calculate() {
    int result = 1;
    result = 2;
    return result;
}
```

The first assignment can be a **dead store**: the value `1` is never read before being overwritten. This is a code smell signal or a sign that the developer wrote something unintended. It does not by itself prove business logic is wrong if `2` is the intended value.

### 6.2. Do Not Equate Every PMD Rule with a Dataflow Theorem

Within the same tool, there may be fairly local AST-based rules, rules using additional dataflow information, or pattern-based security rules. You must inspect the **specific rule** to know whether it analyzes heap, exceptions, taint source–sink, or interprocedural flow.

### 6.3. Evaluate Before Enforcing as a Blocker

A legacy project with lots of old code can enable PMD in observation mode, measure actionable findings, and then enforce gates on **new code**. You should not treat every maintainability warning as equal to a critical security flaw.

## 7. SpotBugs: When the Primary Input Is JVM Bytecode

SpotBugs is designed to find bug patterns in **compiled Java bytecode**, rather than simply acting as a source formatter. It requires class files/JARs and an appropriate auxiliary classpath to analyze types and related calls.

### 7.1. Example Bug Visible via Bytecode Semantics

```java
static boolean brokenComparison(String a, String b) {
    return a == b;  // Compares reference identity, not content.
}
```

When the goal is comparing `String` content, `==` may be unintended; a suspicious-equality rule can flag patterns worth reviewing. However, in some code, identity comparison is **intentional**. Reviewers must verify the actual contract rather than treating every warning as a definite bug.

### 7.2. Analyzing JARs Without Original Source Still Needs Context

```text
Input available:
    app-core.jar
    library-a.jar (auxiliary classpath)
    runtime APIs

Analysis target:
    app-core.jar classes

Expected output:
    bug-pattern findings tied to classes/methods/bytecode
```

Original Java source is not required to check many bytecode bug patterns. However, missing debug metadata can make source line locations less accurate; missing libraries make type/call-target resolution difficult; and some dynamic paths are hard to analyze.

### 7.3. SpotBugs Is Not a Complete Taint/SCA Solution by Itself

There are security detectors and plugins in the ecosystem, such as rules in the **FindSecBugs** ecosystem, but capability scope depends on the rule and configuration. You must not interpret "SpotBugs ran clean" as "proven free of SQL injection or known vulnerable libraries".

### 7.4. When to Choose It

Choose SpotBugs when the codebase has **compiled classes/JARs**, when you want to find bug patterns on artifacts, or when you want to complement source-based tools with a bytecode perspective. Check JDK/bytecode compatibility and plugin versions before enforcing a gate.

## 8. Error Prone, NullAway, and Checker Framework: Compile-Time Analysis

### 8.1. Error Prone: Bug Checks with javac Semantics

Error Prone plugs into the `javac` compilation step, using type information and syntax trees already processed by the compiler to check Java bug patterns. Typical strengths are **immediate feedback during build** and strong semantic information for API-misuse rules.

```java
static boolean sameName(String a, String b) {
    return a == b; // May be wrong if content comparison was intended.
}
```

A bug checker can suggest how to compare `String` according to contract, but code context must be examined. The same `==` expression is not always wrong when the goal is comparing **identity**.

**Selection limitation:** You cannot feed only a compiled JAR into a `javac` plugin and expect it to re-analyze missing source bodies. Proper build integration, compiler options, and compatible Java/JDK versions are required.

### 8.2. NullAway: Choose for Pragmatic Nullability Control

NullAway is commonly used as a nullness checker integrated with Error Prone. The project must specify the covered source scope and corresponding nullness conventions/annotations.

```java
static int unsafeLength(String value) {
    return value.length();
}
```

If callers can pass null, this is a risk. However, a nullness checker only gives useful conclusions when it knows **parameter contracts** (nullable vs non-null), callers, and library models. Do not assume every `String` parameter is non-null in ordinary Java.

### 8.3. Checker Framework: Explicit Type Contracts

The Checker Framework supports **pluggable type systems** on Java, including qualifiers to check nullness and other properties depending on the chosen/configured checker.

Conceptual contract example:

```java
// Illustration: annotation names depend on the configured checker.
@NonNull String normalize(@Nullable String raw);
```

**Do not copy this annotation into a project without determining its package and semantics.** It illustrates a postcondition `return != null` given a potentially null input. To guarantee it, the method body and call sites must be proven to obey the contract checked by the compiler/analyzer.

### 8.4. Decision Comparison Across the Three Tools

| Need | Selection Direction |
| --- | --- |
| Catch common bug patterns immediately when `javac` runs | Consider Error Prone |
| Add a nullness policy on an annotated/configured Java source scope | Consider NullAway |
| Need expressive type contracts or specific qualifier systems | Consider Checker Framework and the appropriate checker |
| Only have compiled JARs without source/build | Choose bytecode analysis instead of treating compile-time checkers as a direct solution |

**This does not mean you must use all of them simultaneously.** Checkers can overlap in warnings; evaluate configuration effort, precision, annotation burden, and build compatibility.

## 9. SonarQube: Quality Management Platform and Rule Profiles

SonarQube typically acts as a **centralized system** for receiving analysis results, managing issues, rule profiles, quality gates, and quality over time. Java code analysis is performed by the corresponding scanner/analyzer; **the server/dashboard does not automatically analyze a directory without an appropriate job**.

### 9.1. Inputs to Verify

In a Java project, semantic analysis capabilities may require **compiled classes, dependencies/classpath**, and build information, depending on the edition/product/setup. You must inspect which files are scanned, source/test classification, and warnings about missing binaries or classpath.

### 9.2. A Quality Gate Is Not an Absolute Proof

```text
Example gate:
    no new high-impact findings in configured new-code scope
    AND required scanner job passed
```

A `PASS` gate means **the configured policy was satisfied**; it does not mean:

- Every Java method/bytecode and dependency was checked;
- Every possible security rule was enabled;
- Pre-baseline issues disappeared;
- Runtime permissions, secrets, or authorization are guaranteed correct.

### 9.3. When to Choose It

When a team needs **centralized management of multiple rules and quality gates in CI**, long-term issue tracking, and module profiles. Supplementary tools may still be needed for goals where the current analyzer/rule set lacks precision or coverage.

## 10. CodeQL: When Questions Require Queries and Deep Dataflow

CodeQL represents program data in a **database** to query structural properties, call relationships, and dataflow/taint paths according to supported queries and libraries. For Java, creating the database usually involves an **extraction** process of the project/build.

### 10.1. Example Suitable Question

> "Is there any path from a request parameter through a service/mapper to a place constructing a SQL string via concatenation before calling `Statement.executeQuery(String)`?"

This question requires:

```text
source modeling
    + call graph / method summaries
    + taint propagation
    + SQL sink semantics
    + branch and validation handling
    -> path evidence / alert
```

A CodeQL query with suitable dataflow/taint libraries and models **can** check this kind of property. That does not mean every CodeQL query performs taint analysis or that every framework is pre-modeled.

### 10.2. Prerequisites Before Trusting Results

- The database extracts the **exact source/build revision** and modules to inspect;
- Dependencies, JDK target, and important generated code have sufficient context;
- The query suite includes the target rules;
- Source/sink/sanitizer models match the API/version;
- Extraction errors, timeouts, or unmodeled paths are not ignored.

### 10.3. When Is This Choice Valuable?

When requirements involve **complex interprocedural flows**, customizable queries, or meaningful path explanations for reviewing security risks. You must weigh database creation and analysis costs against scope; for a simple naming rule, this may not be the most economical solution.

## 11. Semgrep: When Easily Authored and Deployed Source Rules Are Needed

Semgrep fits many scenarios wanting **source code patterns** to find dangerous API usage, framework-specific patterns, or dataflows supported by the version's engine/mode.

### 11.1. Pattern Rules and Taint Rules Are Two Different Layers

For example, a local pattern can find calls to:

```java
Runtime.getRuntime().exec(command);
```

However, **merely detecting an `exec` call is not enough** to conclude command injection. You need to know whether `command` comes from an untrusted source, how the command is constructed, API overloads, and runtime conditions.

A taint rule can inspect sources, propagation, and sinks rather than only API names, but **interprocedural scope, cross-file reach, and framework context** depend on the engine, configuration, and product; they cannot be assumed automatically.

### 11.2. When to Choose It

When a team wants to author rules for **internal or framework-specific APIs**, scan source quickly on PRs, and maintain test cases verifying FP/TP. For proving properties across many virtual calls and complex heaps, run a real pilot to verify whether the analysis mode in use meets the need.

## 12. SCA: When the Target Is Dependencies, Not Source Bugs

Suppose application-written code has no SQL injection warnings, yet the artifact runs with a dependency that has a security advisory for the version in use.

These are two different questions:

1. **SAST:** In the scanned code paths and rules, are there defect patterns or dangerous flows?
2. **SCA:** Are dependencies and their versions in the set of components known to have advisories, risks, or licenses of concern?

Example inputs:

```text
Source-based analyzer:
    src/main/java, target/classes, relevant classpath

Dependency analysis:
    resolved dependency graph
    Maven POM / Gradle metadata
    lockfile and/or SBOM (if available)
    advisory sources
```

A `pom.xml` or build file declaring versions does not necessarily reflect the final **full runtime dependency graph** when transitive dependencies, shading, optional dependencies, or overrides are involved. You must inspect resolved versions and released artifacts.

An SCA finding that "a dependency version has an advisory" **does not automatically prove an exploitable path actually reaches it in the application**; conversely, `0 SCA alerts` does not prove application code has no NPE/authorization bugs. The two evidence sources complement each other.

## 13. Practical Scenario 1: Only JARs, No Java Source

### 13.1. Problem Statement

A team is tasked with checking `billing-core.jar` and several dependency JARs, without a source repository or complete build scripts. Goals:

- Find runtime bug patterns visible from bytecode;
- Identify dependency versions and related advisories;
- Provide honest conclusions about what cannot be checked.

### 13.2. Selection Direction

| Item | Approach |
| --- | --- |
| Correctness/bug patterns on class files | Use a bytecode tool such as SpotBugs if it can read the target bytecode |
| Resolving calls and class hierarchy | Add appropriate auxiliary classpath/JDK |
| Dependency known-vulnerability inventory | SCA/SBOM or available actual metadata |
| Source-level style/naming | Do not treat source-only style tools as the primary choice without source |
| Complex dataflow | Only claim when the tool/rule is known to support it via bytecode and required models |

### 13.3. Limitations That Must Be Written into the Report

```text
Targets analyzed: billing-core.jar classes
Supporting context: selected dependencies and JDK
Unavailable: original source, build-level generated-source provenance
Known limits: runtime configuration, reflection/plugin loading,
              native components, unknown library effects
```

You must not infer "the application is 100% safe" just because a bytecode bug-pattern suite reports `0 high findings`. Source-style checking goals may be **impossible to perform** when original source is missing.

## 14. Practical Scenario 2: Java REST API with Source and CI

### 14.1. Problem Statement

A customer-handling service uses Java, JDBC, an HTTP framework, and many generator-produced mappers. Goals:

1. Consistent source conventions;
2. No obvious NPEs in production code;
3. Reduce SQL injection and secret leakage via logs;
4. Do not leave connections/streams unclosed;
5. Inventory dependencies with advisories;
6. Enforce gates on PRs and run periodic deep scans.

### 14.2. Do Not Choose Just One Tool Because of an "All-in-One" Label

An **example** combination, not a mandatory configuration:

| Need | Tool Group to Pilot | How to Verify |
| --- | --- | --- |
| Style/imports/naming | Checkstyle or suitable style configuration | Clear violation samples, low debate |
| Maintainability/API smells | PMD/corresponding Sonar rules | Review false positives against code samples |
| Compile-time Java bug checks | Error Prone | Check javac integration and JDK target |
| Nullness contracts | NullAway/Checker Framework or nullability analyzer with models | Positive/negative null tests, caller obligations |
| Bytecode bug patterns | SpotBugs | Ensure class files and auxiliary classpath are present |
| SQL taint/security | CodeQL/Semgrep/Sonar security rules or another engine supporting the goal | Test source → generated mapper → JDBC sink path |
| Known-vulnerable dependencies | SCA/SBOM/advisory pipeline | Cross-check resolved runtime artifacts |

You do not need to run all tools on every PR. You can pick the smallest set that is **sufficient for your goals and operable**, then add more if evidence gaps appear.

### 14.3. Dataflow Through Generated Code

```mermaid
flowchart TD
    A["HTTP parameter<br/>untrusted source"] --> B["Controller"]
    B --> C["Application service"]
    C --> D["Generated mapper"]
    D --> E["Repository/SQL construction"]
    E --> F["JDBC Statement or PreparedStatement"]
    G["Library models + call graph"] -. "explains behavior" .-> D
    G -. "JDBC source/sink semantics" .-> F
```

If a rule recognizes the input source yet **cannot track through the mapper**, it may miss the taint path. If the tool does not distinguish `PreparedStatement.setString` as a **bound value** from `Statement.executeQuery(String)` accepting **SQL text**, it may report falsely.

### 14.4. Two Ways of Writing Queries for Two Different Properties

```java
static void unsafe(Connection connection, String raw)
        throws SQLException {
    String sql = "SELECT id FROM customers WHERE name = '" + raw + "'";
    try (Statement stmt = connection.createStatement()) {
        stmt.executeQuery(sql);
    }
}
```

If `raw` is user-controlled, this is a case of taint reaching SQL syntax that must be checked.

```java
static void bound(Connection connection, String raw)
        throws SQLException {
    String sql = "SELECT id FROM customers WHERE name = ?";
    try (PreparedStatement stmt = connection.prepareStatement(sql)) {
        stmt.setString(1, raw);
        stmt.executeQuery();
    }
}
```

In the second example, `raw` is still untrusted, but it is bound at a **SQL value position**, not altering the statement syntax itself. Both methods assume `import java.sql.*` or corresponding imports and are called within a Java class; user authorization issues still have to be checked **separately**.

### 14.5. From Available Data to Execution Pipeline

```text
Java source + compile classpath
    -> source/static rules and javac bug checks

Production classes + runtime classpath
    -> selected bytecode bug-pattern analysis

Full source/build extraction + models
    -> dataflow/taint security analysis

Resolved dependency inventory
    -> SCA/advisory evaluation

All reports + scope + triage
    -> CI quality gate and backlog
```

This is an **evidence organization flow**, not how a single tool works by default.

## 15. Practical Scenario 3: Public Java Library and API Contracts

A Java library is called by many different applications; it may have no HTTP endpoints at all yet must maintain clear contracts.

### 15.1. Questions to Prioritize

- Can callers pass null? Are annotations supported by the checker used?
- Can the return value be null or `Optional.empty()`?
- Does the method throw the documented exceptions?
- Can a mutable object be modified through an alias unexpectedly for the caller?
- Are `equals`/`hashCode` and collection usage consistent?
- Who owns closing resources passed in by the caller?

### 15.2. Example Contract That Is Easy to Model Wrong

```java
static String label(String input, String fallback) {
    return java.util.Optional.ofNullable(input).orElse(fallback);
}
```

If both `input` and `fallback` are null, the result can be null. A model assuming "`Optional.orElse` is always non-null" will create a **false negative** at callers invoking `label(...).length()`.

In this problem, a nullness/contract checker can provide greater value than a rule only looking for HTTP SQL injection because the library lacks those entry points. However, if the SDK has APIs building SQL or shell commands, those risks must still be examined according to actual functionality.

### 15.3. Selecting Tools by Goal, Not Merely Language

| Goal | Options to Evaluate |
| --- | --- |
| API nullness contract checked at compile time | NullAway/Checker Framework or equivalent checker |
| Compile-time bug checks | Error Prone |
| API misuse/bug patterns on distributed artifacts | SpotBugs |
| Public API/source conventions | Appropriate Checkstyle/PMD rules |
| Dependency policy for artifacts | SCA and version inventory |

Do not attach `@NonNull` just to silence a tool; you must prove that the body/implementation actually satisfies the contract. An annotation does not automatically create runtime validation if no framework enforces it.

## 16. Practical Scenario 4: Analyzing Rule Limitations

### 16.1. An NPE Warning Can Be a False Positive

```java
static int safeByCorrelation(boolean enabled) {
    String s = null;
    if (enabled) {
        s = "ok";
    }
    if (enabled) {
        return s.length();
    }
    return 0;
}
```

On the path to `s.length()`, `enabled` is definitely true, so the earlier branch assigned `"ok"`. An analysis that merges states too early may treat `s=MAYBE_NULL` and over-report. This illustrates why a tool having a nullness rule **does not automatically equal** a sound proof for every path.

### 16.2. A Missing Warning Can Be a False Negative

```java
static int afterPlugin(Box box, Plugin plugin) {
    java.util.Objects.requireNonNull(box);
    java.util.Objects.requireNonNull(box.label);
    plugin.update(box);  // Could set box.label = null.
    return box.label.length();
}
```

If the analyzer cannot see the implementation of `Plugin.update` and treats it as a **no-op**, it can miss the NPE. Conversely, if it assumes every plugin can write `label`, a runtime using only plugins that do not write the field may produce spurious warnings.

**Data needed:** runtime callee set, summaries of heap effects, classpath, aliases, and error paths. Choosing a tool based only on "has an NPE rule" skips the hardest part.

### 16.3. Test Corpus Must Include Both TP and FP

| Sample Test | Property | Ideal Expectation Within Committed Scope |
| --- | --- | --- |
| Assign `s=null` then `s.length()` on reachable path | NPE | Detected |
| Guard `if(s==null) return`, then `s.length()` | NPE | No false warning at use site |
| Two branches with correlated condition `enabled` as above | Path precision | No FP if tool commits to preserving correlation |
| `input.strip()` then concatenated directly into SQL | Taint propagation | Preserve source across transformation |
| `PreparedStatement.setString` into fixed placeholder | SQL injection policy | Do not treat bound value as syntax concatenation |
| `Plugin.update` writes `box.label=null` | Heap effects | Do not assume unknown call is harmless |
| Stream unclosed on exceptional path | Resource | Warn when rule models that path |

A rule that does not promise interprocedural analysis does not have to pass interprocedural tests; that result must be recorded as a **capability limit**, not twisted into "safe PASS".

## 17. Maven and Gradle: Same Properties, Different Integration Points

### 17.1. Before Configuring Plugins, Verify Sources

With common Java layout:

```text
src/main/java          production source
src/test/java          test source
build/classes/java/main / target/classes      compiled production classes
build/classes/java/test / target/test-classes test classes
build/generated/... / target/generated-sources/...  generated source
Maven/Gradle dependency resolution graph      library inputs
```

These are **conventions**, not guarantees for every multi-module build. Customized modules may have different source roots or source sets.

### 17.2. Gradle Groovy DSL Example: Enabling Two Source-Rule Groups

```groovy
plugins {
    id 'java'
    id 'checkstyle'
    id 'pmd'
}

// Rule config, versions, policies, and appropriate sources must be added
// for a real project before treating this as a complete gate.
```

The plugins above are common choices for source style and static rules, yet **the snippet does not enable** SpotBugs, Error Prone, CodeQL, or SCA. Each other tool requires its own integration step matching the build version.

Tasks like `checkstyleMain`, `checkstyleTest`, or `pmdMain`, `pmdTest` are common names with the corresponding Gradle Java plugin; inspect the actual task graph rather than relying on names when a project has custom source sets.

### 17.3. Maven: Lifecycle Is Not the Full SAST List

```text
mvn test
mvn verify
```

Maven executes configured phases and plugins. A successful `mvn verify` **does not automatically prove** Checkstyle, PMD, SpotBugs, CodeQL, Semgrep, SCA, or NullAway ran.

If using a bytecode scanner, run it **after class files exist** and supply the appropriate auxiliary classpath. If using a `javac`-integrated checker, configure it in the **compile step** and verify compiler/plugin compatibility.

### 17.4. Illustrative Pipeline Structure

```text
1. Resolve dependencies and JDK
2. Generate required production sources
3. Compile production classes
4. Run source / javac / bytecode analyses as configured
5. Compile and run tests
6. Run security dataflow scans or deeper scheduled scans
7. Perform SCA on resolved dependency inventory
8. Import results with tool/rule metadata
9. Triage findings and evaluate quality gate
```

The exact order depends on each analyzer: some run **during compilation**, some need a database build, and some check source before compilation. Thus the pipeline above is a **logical diagram**, not a mandatory task order for every project.

## 18. Criteria for Comparing Tools Before Deciding

Pilot on the project's **actual codebase**, rather than relying only on product landing pages.

### 18.1. Questions About Properties and Evidence

- Does the tool have rules that **actually correspond** to the goal?
- Is the detector an AST pattern, CFG/dataflow, symbolic, taint, type checker, or bytecode pattern?
- Is there an explanation path from source to sink or error state?
- Does it understand exceptional paths, alias/heap, call graph, reflection, and concurrency within the required scope?
- Does it distinguish validators, sanitizers, and context-appropriate value-binding APIs?

### 18.2. Questions About Inputs and Environment

- Does the analyzer require source, classes, JARs, build logs/databases, or a dependency graph?
- Which Java/JDK and bytecode target versions does the project use?
- Are annotation processors and generated sources present at scan time?
- Are test sources, runtime dependencies, and third-party library bodies used as targets or context?
- Does the tool support project-specific frameworks/custom APIs via summaries or rules?

### 18.3. Operational Questions

| Criterion | How to Measure / Question |
| --- | --- |
| **True positives** | Does it detect the set of proven defects? |
| **False positives** | How many alerts have infeasible paths or misunderstood contracts? |
| **False negatives** | Does it miss real bugs in an independent test set? |
| **Runtime** | How long does it take on PRs, full scans, and per-module scans? |
| **Memory/timeout** | Does it run out of RAM, hit path cutoffs, or return unknown silently? |
| **Actionability** | Can reviewers understand the failure path and suggested fix? |
| **IDE/build/CI** | Is integration reproducible and reporting at the right time? |
| **Reporting** | Are rule IDs, source locations, traces, suppressions, SARIF/API, or suitable report exports available? |
| **Versioning** | Are tools, rule packs, models, profiles, and JDK locked for reproducibility? |
| **Governance** | Are licensing, updates, plugin support, and operational costs suitable? |

### 18.4. Do Not Misread Precision and Recall

Given a defect set with ground truth:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

If a pilot verifies 60 findings, of which 45 are true and 15 are spurious, then **precision on that set** is `45/60 = 75%`. Recall cannot yet be computed without knowing the number of real bugs **missed**. Do not claim the tool finds "75% of all project bugs" from precision alone.

### 18.5. Distinguish Severity, Rank, and Confidence Across Tools

A `HIGH` warning in tool A does not automatically equal `Priority 1` in tool B or `Rank 5` in tool C. Some fields describe impact; others represent default rule priority, confidence, or tool-specific ranking scores.

**Preserve source metadata and versions**, then build an internal mapping for your triage process. Do not compare cross-tool rank numbers as if they share one scale.

## 19. Designing Quality Gates When Using Multiple Tools

### 19.1. Three Result Categories That Must Not Be Mixed Carelessly

```text
SCAN STATUS:
    completed / partial / failed / timeout

FINDINGS:
    rule ID, location, impact, evidence, review status

POLICY DECISION:
    pass / block / needs review / waiver
```

A scan with resolution errors and zero findings **is not equivalent to** "the software is proven bug-free". If policy requires scanning the payment module and that module is skipped, the gate should reflect **incomplete coverage** rather than relying solely on warning counts.

### 19.2. Illustrative Quality Gate

```text
Gate PASS only if:
    all required scan jobs completed successfully
    AND required production targets were available
    AND unresolved/timeout policy is satisfied
    AND no new confirmed critical finding remains unhandled
    AND other required findings have review or approved waiver
```

This is a **pseudopolicy**, not native syntax for SonarQube, Gradle, GitHub Actions, or another system. It must be translated into concrete configurations and workflows.

### 19.3. Baselines for Rolling Out in Legacy Codebases

A legacy project may have thousands of warnings. Approach:

1. Store a baseline tied to a specific revision/tool/rule version.
2. Triage old high-impact issues; do not blindly accept everything.
3. Block **new defects** of required classes while keeping an owned legacy backlog.
4. Re-examine the baseline when upgrading tools, changing rule IDs/models, or altering scope.
5. Maintain deep scans to catch impacts across legacy code that diff-only scans might miss.

### 19.4. Suppression and Waiver Differ

- **Proven false positive:** fix the model/rule, or suppress **narrowly** with evidence.
- **Temporarily accepted real risk:** waiver with owner, approver, conditions, expiration, and compensating controls.
- **Inapplicable rule:** exclude by scope with reviewed justification.
- **Insufficient analysis:** record unknown/incomplete; do not label FP just to turn the gate green.

## 20. Roadmap for Selecting a Minimal Meaningful Toolset

A multi-step rollout:

```mermaid
flowchart TD
    A["Define quality/security goals"] --> B["Inventory source, bytecode, dependency inputs"]
    B --> C["Select rule/tool candidates by property"]
    C --> D["Pilot: TP, FP, FN, scope, cost"]
    D --> E{"Is evidence sufficient?"}
    E -->|"No"| F["Fix classpath, models, rules, or switch tool"]
    F --> D
    E -->|"Yes"| G["Design profiles: IDE / Build / CI / Deep"]
    G --> H["Gate + baseline + triage ownership"]
    H --> I["Manage versions and measure effectiveness"]
    I --> C
```

### Step 1. Lock 3–5 Key Goals

For example, in a database-backed backend: prevent injection, reduce impactful NPEs, ensure resource closure, monitor dependencies with known advisories, and keep code reviews clear.

### Step 2. Identify Which Inputs Are Actually Available

Do not assume source exists when only a JAR is provided. Do not assume all generated implementations live inside `src/main/java`.

### Step 3. Pick Few Tools Covering the Necessary Evidence Types

A project may only need one source checker, one bytecode/compile-time correctness checker, one security dataflow tool for critical paths, and SCA; there is no fixed count required for every organization.

### Step 4. Test with Known Positive/Negative Examples

Include true NPE cases, guard-protected NPE FP cases, concatenated vs bound SQL, resource leaks on exceptional paths, and version-resolved dependencies. Check whether reports provide sufficient traces, not just alert colors.

### Step 5. Choose Cadence by Cost

Lightweight rules in IDE/PR; RAM-heavy or interprocedural rules on mainline/nightly/release if aligned with risk requirements. Critical risks must not be neglected simply because deep scans run outside PRs.

### Step 6. Maintain Reproducibility

Lock or record versions of Java, tools, rule packs, classpath, models, profiles, and application revisions. When results change, determine whether it came from code changes or check changes.

## 21. Practice Exercises with Answers

### Exercise 1. Bytecode Only

A team receives a compiled JAR file with no source. They want to find bug patterns like API misuse and some null/resource cases.

**Question:** Which tool should they pilot first, and what additional input is needed?

**Answer:** Pilot a **bytecode analyzer** such as SpotBugs with the target classes/JAR and appropriate dependency/JDK classpath. A source-only style checker is not the first choice without source. Inspect specific rules and coverage; do not infer from a bytecode `PASS` result that overall security is proven.

### Exercise 2. Naming and Import Conventions

A Java team wants consistent class naming, imports, and brace conventions on PRs.

**Question:** Is it necessary to run symbolic execution or whole-project taint analysis?

**Answer:** Not for that goal. Checkstyle or an equivalent source/style tool can be used. AST structural rules are more direct, lighter, and easier to explain. If the project also has other security goals, add appropriate tools rather than assuming a style checker suffices.

### Exercise 3. Java Source with JDK but Missing Dependencies

An analyzer reports `unresolved class` for a service client and then emits zero findings.

**Question:** Should this be treated as evidence that the application is safe?

**Answer:** No. Missing classpath/type resolution can break dataflow paths and call graphs or create false positives. Add the dependencies/versions and re-run, or report incomplete scope per policy.

### Exercise 4. Nullness Annotation

A library declares `@NonNull` on a method return, yet an implementation returns `null`.

**Question:** Why is choosing a checker that simply trusts annotations insufficient?

**Answer:** An annotation is a **contract**; if the implementation violates it and there is no runtime check, callers can still hit NPEs. Conformance, call graphs, and versions must be checked. Blindly trusting a wrong contract can cause false negatives.

### Exercise 5. SQL Taint Across a Mapper

HTTP input flows through controller → generated mapper → repository and is concatenated directly into SQL text.

**Question:** What must be tested when selecting a security tool?

**Answer:** Test source/sink modeling, capability to analyze through methods and generated mappers, taint propagation, JDBC API semantics, and unresolved classes/paths. If a tool only flags local method invocations without tracking flow, do not treat it as equivalent to interprocedural taint analysis.

### Exercise 6. PreparedStatement and False Warnings

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, untrustedName);
    ps.executeQuery();
}
```

**Question:** If a rule warns "untrusted input is concatenated into SQL syntax", what should be checked?

**Answer:** In this example, the SQL text is fixed with a placeholder and `untrustedName` is **bound at a value position**, not concatenated into syntax. The rule/SQL sink model may be wrong. That still does not prove access control or business validation is correct.

### Exercise 7. Green Maven Verify

A project runs `mvn verify` successfully, yet there are no scanner logs and no verified static analysis plugin configuration.

**Question:** Can you report "all static analysis ran"?

**Answer:** No. The lifecycle only runs configured goals/plugins; inspect executions, logs, inputs, rule profiles, and exit status. Build success is not proof that SAST/SCA completed.

### Exercise 8. Compiler-Integrated vs Bytecode

One team wants to catch API misuse bugs **right when compiling Java source**, while another group only receives release JARs.

**Question:** Why shouldn't the same tool/input be forced on both groups?

**Answer:** The compiling team can evaluate Error Prone or a javac-based checker to leverage type information and early detection. The JAR group should use a bytecode-reading tool; without source, a compiler plugin cannot re-analyze source bodies. The two results can complement each other rather than fully replacing one another.

### Exercise 9. Dependency Advisory and NPE

SCA reports an advisory on a JAR; SpotBugs reports zero NPEs in the app.

**Question:** Do the two results contradict each other?

**Answer:** No. SCA evaluates components/versions and known advisories; SpotBugs checks bytecode bug patterns. Having no NPE findings does not refute the advisory, and an advisory does not prove an NPE exists in application code.

### Exercise 10. Capability of a Semgrep Rule

A rule only matches `Runtime.getRuntime().exec(...)` in source and reports "command injection".

**Question:** What additional evidence is needed to conclude there is a real injection path?

**Answer:** Determine whether the command argument comes from an untrusted source, how the command is constructed, the overload/API, and whether the path to the call is feasible. A dangerous API pattern is a **signal requiring review**, not proof of exploitability.

### Exercise 11. Sonar Quality Gate PASS

The Sonar dashboard shows `PASS` for new code, yet security issues remain in legacy code and one module is excluded.

**Question:** Can you say all security bugs are gone?

**Answer:** No. The gate only evaluates the configured conditions, profile, and new-code scope. Track old issues, excluded modules, rule coverage, and unanalyzed parts.

### Exercise 12. Choosing Tools for a Public Java Library

A library needs nullness contract checks and checks for caller API misuse; it does not directly receive HTTP requests.

**Question:** Which tools/analysis types should be prioritized?

**Answer:** Consider nullness/type contract checkers (e.g., NullAway/Checker Framework when appropriate), compile-time bug checks like Error Prone, and bytecode/API misuse rules. HTTP SQL injection rules need not be the main focus if those sources/sinks are absent, while still checking risks matching real functionality.

### Exercise 13. Precision and Recall

A pilot verifies 80 findings: 60 true and 20 false. The team has no ground-truth set of missed bugs.

**Question:** Which metric can be calculated?

**Answer:** Precision on the verified set is `60/(60+20)=75%`. Recall cannot be computed because `FN` is unknown. If the 80 findings are not representative, do not extrapolate this precision to all rules or all modules.

### Exercise 14. FP from Lost Correlation

```java
static int safe(boolean ok) {
    String text = null;
    if (ok) text = "hello";
    if (ok) return text.length();
    return 0;
}
```

**Question:** If an analyzer reports a possible NPE at `text.length()`, what explains it?

**Answer:** Any path reaching `length()` requires `ok == true`, so the earlier `if` assigned a non-null literal. The finding may be a false positive caused by branch merging/lost correlation. Prove it via CFG and consider the rule's analysis capability rather than disabling all NPE rules.

### Exercise 15. Generated Source and Style Rules

A generator produces thousands of Java classes and triggers many naming warnings. The team wants to exclude all generated classes from every analysis.

**Question:** What is the risk and a better alternative?

**Answer:** Hiding style warnings on generated output can make sense, yet excluding generated code from **dataflow/call graph context** can break null/taint relationships passing through mappers. Exclude style reporting while retaining bodies/summaries for correctness/security as supported by the tool.

### Exercise 16. Fast CI and Deep Scans

An interprocedural taint analyzer is valuable, yet scanning the whole codebase takes too long for every PR.

**Question:** What strategy avoids sacrificing all security?

**Answer:** Run lightweight rules in IDE/PR, run deep analysis per module/risk or on mainline/nightly/release, and cache/use summaries if supported; define when deep scans must complete before release. Document coverage clearly and do not treat green lightweight scans as proof that unanalyzed paths are safe.

## 22. Tool Selection Checklist Before Purchasing or Configuring

1. **Property:** Do we need style, correctness, nullness, taint, resource, concurrency, or dependency risk checks?
2. **Input:** Do we have Java source, compiled bytecode, full classpath, generated sources, build extraction, or only JARs?
3. **Rule relevance:** Do actual rules match the property to protect, or merely share keywords?
4. **Semantics:** Does it distinguish overloads, normal/exceptional paths, nullability, fields/aliases, and dynamic dispatch?
5. **Dataflow depth:** Does it track source–sink across methods, libraries, and generated mappers?
6. **Library models:** Are JDK/framework/API contracts and sanitizer contexts accurate for the versions in use?
7. **Scope:** Which production/test/generated/dependency code acts as targets, context, or exclusions?
8. **Evidence:** Do alerts include locations, traces, model assumptions, and verification steps?
9. **TP/FP/FN:** Is there a positive/negative test suite for the project itself?
10. **Cost:** Do runtime, memory, timeouts, and triage effort fit the cadence?
11. **Tool integration:** Do IDE, compiler, Maven/Gradle, CI, and report exports work for the versions in use?
12. **Dependency risk:** Are SCA/SBOM handled as a complementary evidence source?
13. **Reproducibility:** Are tool/rule/model/JDK/config/application revisions recorded?
14. **Policy:** Do gates, baselines, suppressions, and risk waivers have clear owners and criteria?
15. **Limitations:** Is `PASS` stated accurately within scope, separating timeouts/unknowns/skips?

## 23. Summary

1. **The first selection step is the property to check**, not a product label. Style, runtime correctness, contracts, taint, and dependency advisories are distinct problems.
2. **Inputs determine the means**: source AST, javac/type semantics, class/JAR bytecode, extracted databases, and dependency metadata have different strengths and limits.
3. **Checkstyle and many PMD rules** fit source conventions and code smells; **SpotBugs** focuses on bug patterns in bytecode.
4. **Error Prone, NullAway, and Checker Framework** are candidates when Java source and a compatible compiler environment are available, especially for bug checks and nullness/type contracts.
5. **SonarQube** adds value for managing rules/profiles/quality gates; **CodeQL and Semgrep** can serve security queries/patterns/dataflow depending on specific capabilities, modes, and versions.
6. **SCA** evaluates dependencies/versions/advisories; it does not replace SAST for analyzing nullability, SQL concatenation, or business logic.
7. **Same rule name does not guarantee same precision**: call graph, aliasing, library models, path sensitivity, exceptions, generated code, and timeouts affect FP/FN.
8. **A combined toolset** is usually better than one multipurpose tool misused, but must be piloted on the real codebase to avoid redundant integrations.
9. **IDE/build/CI** require cost-appropriate cadences, complete analysis context for critical paths, and preserved raw metadata when aggregating findings.
10. **A green result is only valid within verified scope**, rule sets, versions, and assumptions; never turn `0 issues` into a guarantee that the whole system is safe.

**Conclusion:** Selecting Java static analysis tools is a problem of **matching the right question to the right data and the right kind of evidence**. Ask "which property do we want to check?", "do we have source, bytecode, or dependency metadata?", and "does the engine understand the critical calls, data paths, and library models?" before choosing and combining tools. That approach uncovers real bugs, reduces false positives, prevents misses due to mis-scoped scans, and builds an explainable, auditable IDE, build, and CI workflow.
