# Cross-Checking Capabilities, Versions, and Limits Before Practical Adoption

> **Scope:** This lesson belongs to the **Java Tools** chapter, **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explores Java static analysis from source and bytecode, CFG, dataflow, and abstract interpretation to bug and security detection, while guiding warning reading, false-positive differentiation, and IDE, build, and CI integration. This lesson's topic is **verifying whether a tool genuinely fits the target properties, Java versions, and deployment environment of a project before broad adoption**.

Marketing claims like "supports Java", "detects SQL injection", "interprocedural scanning", or "Gradle integration" **are not enough to decide to adopt a tool in production**. The person in charge must know **which version**, **which rules**, **which inputs**, **which libraries**, **how the tool behaves when info is missing**, and **whether it can be verified on the real codebase**.

**Guiding principle:** Do not pick a tool for its product name; do not dismiss a tool over a single missed example; verify **specific claims, accompanying conditions, and experimental evidence** on the exact artifacts.

## 1. Learning Objectives

After this lesson, learners can:

1. Build a **requirements–capability–version–limits matrix** for one or more Java analysis tools.
2. Distinguish version layers: **JDK running the tool**, **Java source level**, **JVM classfile target**, **JDK running the app**, **plugins**, **analysis engine**, **rule packs**, **library models**, and **CI integration**.
3. Verify the analyzer's real inputs: source AST, compiler symbols, `.class`/JAR, dependency graph, source mappings, and metadata.
4. Evaluate capability per **rule/property**: style, bug patterns, nullness, resource lifecycle, taint, security, concurrency, and dependency risk.
5. Identify limits tied to classpath, libraries, generated code, reflection, virtual dispatch, exceptions, heap/aliasing, call-depth bounds, and timeouts.
6. Design a **pilot with positive, negative, interprocedural, and unsupported-version cases**, recording TP/FP/FN and incomplete status.
7. Architect integration for IDE, Maven/Gradle, PR CI, full scans, and release gates with pinned versions and traceable data.
8. Make adoption, compensating-control, or rejection decisions based on evidence and residual risk.

## 2. Four Axes of a Tool Adoption Decision

A selection decision can be expressed as a four-way product:

```text
Requirement  ×  Analyzer capability  ×  Supported environment  ×  Evidence
    |                 |                         |                    |
What to prove?  What can the rule do?    Which version runs it?  Did pilot pass?
```

A tool may install cleanly yet **fail to detect desired defects**. A rule may be valuable yet **fail to run on newer bytecode**. An engine may support Java yet **fail to analyze the project's actual libraries or frameworks**.

### 2.1. Preliminary Decision Matrix

| Axis | Verification Question | Appropriate Evidence |
| --- | --- | --- |
| **Property** | Which violations must be caught? | Rule/spec, real bug examples, acceptance criteria |
| **Input** | Do we have source, classes, JARs, build graph, or SBOM? | Build outputs, file types, scanner input declaration |
| **Version** | Which JDK, classfile, engine, plugin, rule, model versions? | Compatibility matrices, release notes, pinned dependencies |
| **Semantics** | Does it track CFG, exceptions, aliases, call graph, taint? | Rule docs, traces, verification test suite |
| **Context** | Can it resolve dependencies, frameworks, generated code? | Complete classpath, logs, source/sink models |
| **Limits** | What happens on unknown/timeout/unsupported? | Status logs, budget configs, documentation |
| **Operations** | Can IDE/build/CI produce repeatable results? | Pilot pipeline, artifact hashes, reports |
| **Risk** | Which defects can still slip past? | FN cases, exclusions, monitoring, compensating controls |

**Do not select using a single aggregate score** before checking mandatory requirements. A fast tool with many rules that cannot read your classfiles cannot satisfy your goal regardless of a high "usability" score.

## 3. Separate Target Properties from Product Names

Each problem category demands different evidence:

| Need | Analysis Usually Required | Examples of Info to Verify |
| --- | --- | --- |
| Style/naming/imports | Token/source AST | Rules matching coding standards |
| Bug patterns | Source semantics or bytecode/CFG | Specific patterns and detection conditions |
| Nullability | Flow + type/annotation contracts | Guards, unboxing, null returns, aliases |
| Resource leaks | State machine/CFG + exception flows | Stream/connection ownership, closing on throw |
| Taint/SQL/XSS | Source→propagation→sink | Interprocedural flow, library models, sanitizer contexts |
| Business authorization | Domain/API contracts and security review | Principal, tenant, object ownership, policy |
| Concurrency | Heap/thread/happens-before or specialized rules | How far multithreading is modeled |
| Dependency risk | SCA/SBOM and advisories | Actually packaged components/versions, advisory coverage |
| API contracts | Types, annotations, pre/postconditions | Caller/callee, package and dependency versions |

SAST **does not automatically replace** authorization reviews, unit tests, integration tests, or SCA. No SQL injection rule can infer tenant permissions are right.

### 3.1. Example Verifiable Criteria Instead of Vague Goals

**Vague goal:**

> "Use the best Java security tool."

**Verifiable goal:**

> "With the project's Java/JDK version and full classpath, the tool must trace data from an HTTP request through at least two methods, one object field, and a repository helper to a dynamic SQL execution API; distinguish dangerous string concatenation from bound parameters; and any path dropped due to limits must surface as incomplete or be documented under limitations."

The second goal still does not promise the tool catches **all** SQL injection, yet is clear enough to design a pilot.

## 4. Three Java Input Types and What They Lack

### 4.1. Source Code Analysis

Primary input `.java`; can use tokens/AST and symbol/type info if integrated with the compiler.

**Usually fits:** style, code smells, syntactic rules, nullness contracts, many security or dataflow checks when sufficient semantics exist.

**Verify:** which source levels does the parser support? Is classpath needed? Does it understand type bindings, annotations, generated sources, and overloads? Does it see code produced during annotation processing?

### 4.2. Bytecode Analysis

Primary input `.class`/JARs and dependencies; can build CFGs from opcodes, exception tables, descriptors, and method references.

**Usually fits:** selected bug patterns, API misuse, CFG/nullness analysis, resource lifecycle per implemented rules.

**Verify:** classfile major version, support for `invokedynamic`, exception handling, multi-release JARs, source line mapping, and classpath. Bytecode analyzers do not automatically see source-comment or formatting style rules.

### 4.3. Dependency Metadata Analysis

Inputs like dependency graphs, lockfiles, SBOMs, or JAR metadata matched against advisories/licenses/policies.

**Usually fits:** published dependency vulnerabilities or component policies.

**Cannot automatically infer:** a dependency having an advisory means the app is definitely exploitable; or a clean source/bytecode scan means dependencies are clean. These are complementary evidence types.

### 4.4. Hybrid Does Not Mean "Covers Everything" By Default

A single product may offer source parsers, bytecode engines, AST rules, dataflow, and dashboards. Ask:

- Which representation does the active rule run on?
- Which modules/classfiles are actually supplied?
- Are some rules enabled only in another edition/profile?
- Does zero findings mean **no issue**, **rule disabled**, or **unsupported input**?

## 5. Multi-Version Model: Do Not Lump Everything into "Java Version"

A project may involve:

```text
JDK running Maven/Gradle
  ≠ JDK toolchain compiling the app
  ≠ javac --release target
  ≠ JVM running production app
  ≠ JVM needed to launch analyzer/plugin
  ≠ bytecode version readable by analyzer
```

These versions **are related yet not identical**. Alongside them sit versions of the analyzer, plugins, rule packs, and library models.

### 5.1. Multi-Layer Version Checklist

| Version Layer | What to Verify | What Can Happen If Wrong |
| --- | --- | --- |
| Source language level | Java syntax supported by parser/`javac` | Parse errors or skipped syntax |
| Compiler/JDK toolchain | JDK vendor/version, flags, processors | Different bytecode, different API lookup |
| Target bytecode | Classfile major version and `--release` | Analyzer/JVM cannot read or load |
| Build JDK | Which JDK Maven/Gradle and plugins run on | Plugin init failure, task does not run |
| Analyzer JDK | Minimum runtime of engine/CLI/server | Scanner fails to launch |
| Production JDK | Actual JVM, class loading, library APIs | Runtime behavior/APIs differ from scan |
| Analyzer engine | Analysis version, bug fixes, supported syntax | False negatives, false positives, parse errors |
| Rule pack/profile | Which rules exist/enabled/disabled | Property goes unchecked even though tool ran |
| Library/source/sink models | Which framework/API versions are modeled | Broken taint traces, wrong null/ownership |
| Maven/Gradle/IDE plugin | Wrappers/engine glue, build versions | Scan does not run or gets wrong inputs |
| CI runner/container | OS, env, cache, permissions, Java runtime | Unreproducible results, incomplete scans |
| Report schema/API | SARIF/XML/JSON and server API versions | Missing fields or import errors |

**Note:** A Maven or Gradle plugin may **bundle one engine**, invoke another engine, or download rule packs separately. Never treat the plugin version as the engine version unless docs confirm it.

### 5.2. Toolchain Inspection Examples

The commands below are **illustrative commands to run in an appropriate project environment**, not executed while authoring this lesson:

```text
java -version
javac -version
mvn -version
./gradlew -version          # Unix-like shell
gradlew.bat -version        # Windows
```

`java -version` reflects the executable found in the invoking shell's environment. It does not prove Gradle used that same JDK to compile, since projects may configure **Java Toolchains**. Nor does it prove the production JVM matches local.

### 5.3. Inspecting the Analyzed Classfiles

Example:

```text
javap -verbose -classpath target/classes com.example.OrderService
```

Output can show `major version` and classfile details. To inspect instructions:

```text
javap -c -p -classpath target/classes com.example.OrderService
```

If a scanner logs "unsupported class version", the parser failing to read the class can prevent rules from running on that code. **Zero findings does not mean safe.**

### 5.4. Role of `--release`

On JDKs supporting this flag, `javac --release N` constrains source syntax, target classfile version, and platform APIs to release N within compiler-supported bounds.

Setting only `-target N` on a newer JDK **does not automatically** ensure every used API exists on the target Java runtime. That is why compatibility testing must separate **syntax, bytecode, and library APIs**.

## 6. Commonly Compared Tool Groups

The table below reflects **common product orientations**, not a current version-support matrix. **Verify all capabilities via docs for your exact version and real rules before deciding.**

| Tool / Group | Common Analysis Approach | Inputs / Environment to Check | What Not to Assume |
| --- | --- | --- | --- |
| **Checkstyle** | Source style/conventions | Java source, check config, parser | Guaranteed detection of runtime bugs |
| **PMD** | Source AST, code smells, and Java rules | Language level, ruleset, type resolution when needed | Every PMD rule has whole-program dataflow |
| **SpotBugs** | JVM bytecode bug patterns | Classes/JARs, classpath, detector version | Has source or catches all security flaws |
| **Error Prone** | Bug checks tied to Java compilation | `javac`, compiler integration, JDK/build | Works from JARs alone without source |
| **NullAway** | Compiler/annotation-driven nullness checking | Source, annotation policy, compiler/plugin support | `@NonNull` enforces runtime checks automatically |
| **Checker Framework** | Type qualifiers and pluggable type checking | Source/compile integration, checker, JDK | All checkers share goals and annotations |
| **SonarQube/Sonar analyzers** | Rules, analyses, and quality gates per product | Server/CLI/plugins, language analyzers, profiles | Green gate means all Java bugs vanished |
| **CodeQL** | Queries over extracted code databases | Java extraction, build, query packs, models | Every taint query uses identical sources/sinks |
| **Semgrep** | Pattern and rule/dataflow analysis modes | Parser, rule semantics, product/edition | One structural match equals proven exploit |
| **SCA tools** | Components and known advisories | Artifacts/SBOM/dependency graph, advisory DB | Directly analyzes all Java flows like SAST |

### 6.1. What Belongs in a Comparison Profile?

For **each tool** being piloted, record:

```text
Product and edition:
Exact analyzer/engine version:
Rule ID, rule pack and configuration:
Plugin/CLI version:
Required runtime/JDK:
Supported Java source and classfile versions:
Input: source / compiler AST / .class / JAR / build extraction / SBOM:
Required dependencies, classpath and models:
Relevant libraries/framework versions:
Output formats and CI integration:
Limits and timeout behavior:
Documented unsupported cases:
Date checked + official source/version:
Pilot evidence (TP, FP, FN, incomplete, time, memory):
```

You do not need every field for a simple style checker, yet every **constraint affecting conclusions** must be documented explicitly.

### 6.2. Avoid Rigid Advice Based on One Version Number

For example, "supports Java 21" might refer to:

- Parser accepts Java 21 grammar;
- Engine reads classfiles compiled for Java 21;
- Plugin can **run on JDK 21**;
- Rule pack understands certain new semantics;
- JDK 21 is the **minimum** runtime to launch the scanner.

These five meanings are not equivalent. An app may build on a newer JDK while targeting older bytecode; or an engine may require a newer JDK to run while still analyzing only a smaller classfile set. Demand a **product-, version-, and feature-specific compatibility matrix**.

## 7. Verification Sources: Ranking Evidence

A review should not rest on marketing posts or old blogs. Gather sources in priority order:

1. **Version-specific official documentation** for config, Java support, rule IDs, unsupported cases.
2. **Release notes/changelogs** confirming when a parser, integration, or model bug was fixed.
3. **Rule documentation** specifying detection predicates, exceptions, and remediation.
4. **Compatibility matrices** for engine, plugin, JDK, Maven/Gradle, IDE, and OS.
5. **Relevant issue trackers/changelogs** for unaddressed limits; distinguish open issues from confirmed behavior.
6. **Pilot on the project's own artifacts** using the exact versions and config planned for deployment.
7. **Secondary evidence** like blogs, talks, community discussions; useful for hypotheses, not replacing docs and experiments.

### 7.1. Read Documentation with a Repeatable Checklist of Questions

For every "supported" claim:

- **Which target?** Source, bytecode, JAR, rule, framework, or UI?
- **From which version?** Minimum version or release branch?
- **What limits?** Reflection, native, dynamic dispatch, generated code, path budget?
- **What happens when unsupported?** Parse error, skip, unknown, or silent?
- **Does it differ by edition/license or profile?**
- **Does documentation still apply to the deployed version?**

A feature existing on a roadmap or in the latest release **does not prove** the version pinned in CI has it.

### 7.2. Example of Recording an Evidence Entry

```text
Claim: rule follows taint through JDBC wrapper
Evidence type: official rule/model documentation + local test
Version: analyzer X.Y, pack P.Q, Java target N
Source: <URL / document version>
Supported boundary: wrapper call when implementation is in analyzed classpath
Limitations: unmodeled reflection is unknown
Test: tainted input -> wrapper -> Statement.executeQuery
Observed: finding with trace; safe bind case not reported
Reviewer/date: <fill actual>
```

Keep **claim**, **source**, **version**, and **experiment** together so upgrades can re-verify them cleanly.

## 8. From "Supported" to "Proven Working"

A capability must be tested at three levels:

| Level | Question | Evidence |
| --- | --- | --- |
| **Installs/runs** | Do engine/plugin start and pipeline execute? | Version output, exit status, logs |
| **Analyzes right inputs** | Does scanner read right source/classes and resolve dependencies? | File/module counts, classpath, generated code, skips |
| **Detects target property** | Do rules distinguish real bugs from safe cases? | Positive/negative tests, traces, TP/FP/FN |

**Successful installation is not proof detectors work.** Even when a scan finishes error-free, rules may be off, wrong directories scanned, or framework models missing.

### 8.1. Minimum Three-Run Sequence

1. **Smoke test:** scanner runs, reports version, picks up target module, emits report.
2. **Positive test:** code containing a real violation of the rule; expect detection or explained unknown status.
3. **Negative test:** code obeying the property; expect silence or understanding why a spurious alert fires.

Then expand to **call chains**, **aliases/heap**, **exceptional paths**, **dependencies**, and **version limits**.

## 9. Pilot 1: Null Dereference, Proper Guards, and Real Defects

Minimal Java example:

```java
final class NullPilot {
    static int unsafe(String value, boolean reset) {
        if (value == null) {
            return 0;
        }
        if (reset) {
            value = null;
        }
        return value.length();
    }

    static int safe(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

### 9.1. Constructing a Witness for the Buggy Case

Call:

```java
NullPilot.unsafe("hello", true);
```

Execution path:

```text
value != null
-> passes first guard
-> reset == true
-> value = null
-> value.length()
-> NullPointerException
```

This is a **positive case** for a null-dereference rule. A scanner staying silent could result from disabled rule, parser/classpath failure, insufficient sensitivity, analysis bounds, or a detector bug. Never jump to "product doesn't detect NPE" before verifying inputs and configuration.

### 9.2. Negative Case

In `safe`, if `value==null` it returns before dereferencing; reaching `length()` guarantees `value!=null`. An alert here is likely a false positive of the rule/model (assuming matching source/bytecode and no external side effects).

### 9.3. What to Record in the Pilot

```text
Case: NULL-1
Property: possible NullPointerException at String.length()
Expected: unsafe -> finding, safe -> no finding
Input: source or bytecode? exact artifact:
Analyzer/rule version:
Actual result:
Source line / bytecode mapping:
Reason for discrepancy:
Status: TP / FP / FN / inconclusive
```

**Never rely on finding count alone.** A rule emitting 2 findings pointing to wrong lines without traces creates a very different triage cost than one emitting 1 accurate alert.

## 10. Pilot 2: Interprocedural Taint and SQL Sinks

Suppose untrusted request input passes through a helper:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class SqlPilot {
    static String buildQuery(String userInput) {
        return "SELECT id FROM users WHERE name = '" + userInput + "'";
    }

    static void unsafe(Connection connection, String nameFromHttp)
            throws SQLException {
        String sql = buildQuery(nameFromHttp);
        try (Statement stmt = connection.createStatement();
             ResultSet rows = stmt.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getInt(1));
            }
        }
    }
}
```

**Important:** A taint checker cannot deduce `nameFromHttp` is an HTTP source from variable naming alone unless rules/configs/test harnesses mark it as a source or real callers use an HTTP source API. The pilot must supply a **defined source**.

### 10.1. Positive Case with Full Source

You can use an adapter method using the Servlet API (requiring corresponding dependency):

```java
static void handleRequest(
        jakarta.servlet.http.HttpServletRequest request,
        java.sql.Connection connection)
        throws java.sql.SQLException {
    String name = request.getParameter("name");
    SqlPilot.unsafe(connection, name);
}
```

Expected taint trace:

```text
HttpServletRequest.getParameter  [source]
-> name
-> SqlPilot.unsafe(name)
-> SqlPilot.buildQuery(userInput)
-> string concatenation
-> Statement.executeQuery(sql)  [sink]
```

If the piloted rule or edition does not model Servlet sources/JDBC sinks, missing a warning cannot yet be blamed on interprocedural sensitivity. It may be a **missing source/sink model**, a distinct flaw.

### 10.2. Negative Case Using Parameter Binding

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeSqlPilot {
    static void safe(Connection connection, String nameFromHttp)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, nameFromHttp);
            try (ResultSet rows = stmt.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getInt(1));
                }
            }
        }
    }
}
```

`nameFromHttp` remains untrusted, yet acts as a **bound value** rather than concatenating into SQL syntax. Within value-position SQL injection scope, the analyzer should distinguish this path from `Statement.executeQuery(sql)` holding directly concatenated strings.

**Scope limit of conclusion:** `PreparedStatement` does not prove authorization, tenant isolation, or business rules; nor does it let placeholders replace table/column names the way values work.

### 10.3. Extending the Pilot to Real Frameworks

If the project uses repository wrappers, ORMs, generated mappers, or reactive APIs:

- Use the project's **exact real APIs** in positive/negative tests;
- Verify wrappers have summaries or analyzed bytecode;
- Test data passing through object fields, collections, callbacks;
- Document unsupported APIs and custom-model capabilities;
- Never treat plain JDBC results as proof all wrappers/frameworks are supported.

## 11. Pilot 3: Resource Lifecycle and Exceptional Paths

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourcePilot {
    static String unsafe(Path file) throws IOException {
        BufferedReader reader = Files.newBufferedReader(file);
        return reader.readLine();
    }

    static String safe(Path file) throws IOException {
        try (BufferedReader reader = Files.newBufferedReader(file)) {
            return reader.readLine();
        }
    }
}
```

In `unsafe`, the resource is created yet neither closed inside the method nor transferred to the caller. Under this ownership contract, both normal completion and `readLine()` throwing can leave the resource unclosed.

In `safe`, try-with-resources closes the reader on both normal exit and exception exit (per Java semantics, close exceptions may be suppressed). Resource-leak detectors need models of:

- Resource-creating factories;
- Open/closed resource states;
- Normal and exceptional exits;
- Resource ownership;
- Libraries implementing `AutoCloseable`/`Closeable`.

### 11.1. Avoid Fixing Findings Against the Wrong Contract

```java
static String firstLine(BufferedReader borrowed) throws IOException {
    return borrowed.readLine();
}
```

If the contract says the caller owns `borrowed`, the callee **must not close** the reader. A rule demanding immediate close inside the callee misunderstands ownership; pilots should include this case to spot false positives/policy mismatches.

## 12. Pilot 4: False Positives from Lost Path Correlation

```java
final class BranchPilot {
    static int safe(boolean enabled) {
        String value = null;
        if (enabled) {
            value = "ok";
        }
        if (enabled) {
            return value.length();
        }
        return 0;
    }

    static int unsafe(boolean enabled) {
        String value = null;
        if (enabled) {
            value = "ok";
        }
        return value.length();
    }
}
```

In `safe`, `enabled` does not change between the two `if` statements. Every path reaching `value.length()` has `value=="ok"`; reporting an NPE there is a false positive for this program.

In `unsafe(false)`, `value==null` and an NPE genuinely occurs.

A path-insensitive analysis may merge `value∈{null,non-null}` before the second `if` and warn spuriously on `safe`. Contrasting these two cases lets you measure:

- Does the rule only match local patterns or use a CFG?
- How much path condition does it retain?
- Is there a real witness or only a "may" state?
- Does it explain the FP cause clearly enough for reviewers to judge?

### 12.1. Do Not Demand Unrealistic Perfection

No tool is guaranteed zero FPs across all Java programs. Conservative analyzers may accept spurious warnings to avoid missing real bugs. What matters is evaluating **FP rate, triage cost, assurance bounds, and handling via models/guards/narrow suppressions**, rather than dismissing a tool over one tricky case.

## 13. Pilot 5: Newer Bytecode, Generated Code, and Incomplete Scans

### 13.1. Same Code, Two Different Input Sources

Suppose source has a null guard yet `target/classes` was built from an older version missing the guard. The bytecode scanner flags NPE; the IDE displays updated source showing no bug path.

This can be a **source–bytecode mismatch**. Before labeling FP:

1. Check Git commit and working tree status;
2. Confirm the scanner read the exact class/JAR;
3. Use `javap` to check whether bytecode contains the guard;
4. Rebuild in a controlled workspace if needed;
5. Compare artifact hashes between scan and release.

A true alert on stale binaries **does not become a false positive** simply because newer source changed.

### 13.2. Generated Code and Annotation Processing

Source tools can miss generator-produced sources/classes if builds or extractors do not run properly; conversely, bytecode checkers may see synthetic methods lacking readable source lines.

Pilots should ask:

- Are generated classes compiled into the real artifact?
- Does the scanner inspect them or keep them as context?
- Do rules merely suppress reports on generated code or drop dataflow entirely?
- Can findings trace back to generator/model sources?

Never exclude generated code from **all security rules** merely to eliminate style warnings.

### 13.3. Unsupported Classfiles Must Be Reported as a Limit

If an analyzer cannot read classfiles emitted by your target JDK, results must explicitly record **no coverage for that part**. Never count "0 findings on skipped classes" as a true negative.

This limit becomes critical when upgrading the JDK ahead of analyzer/plugin upgrades.

## 14. Compatibility Matrix to Build Before Project Adoption

Docs may say "supports Java", yet real projects carry multiple variants:

```text
Module A: Java 17, Maven, Spring framework
Module B: Java 21, Gradle, bytecode enhancer
Library C: Java 11 target, JAR-only distribution
CI runner: separate JDK to launch the scanner
Production: one or more JVMs/class loaders
```

A matrix must be filled with **verified values**, not merely platform names.

### 14.1. Pre-Pilot Matrix Template

| Component | Source/Target | Build or Runtime | What Must Be Verified |
| --- | --- | --- | --- |
| `web-api` | Java source + expected classfile target | Maven | Parser supports source level; Servlet/Spring dependencies resolve |
| `domain-core` | Java source, annotations | Gradle | Type checker uses right JDK/toolchain; annotation contracts |
| `data-access` | Java bytecode + JARs | JDBC dependencies | Resource/taint rules and JDBC models |
| `generated-mapper` | Processor-generated source/classes | Annotation processing | Generation runs before scan; not dropped from call graph |
| `third-party.jar` | Source-less bytecode | Runtime classpath | Can scanner read that JAR and classfile version? |
| `analysis-cli` | Outside app | Scanner runtime | Which JDK/OS/architecture does CLI require? |
| `CI-report` | Tool-specific SARIF/XML/JSON | CI platform | Schema, import, exit code, partial scans |
| `production` | Final JAR/image | JVM and class loaders | Does scanned artifact match deployed build? |

This table **describes what to verify**, not a claim any specific engine supports every cell.

### 14.2. A Per-Rule Matrix Matters Even More

Within a product supporting Java, capability can differ rule by rule:

| Hypothetical Rule | Required Capability | Positive Test | Negative Test |
| --- | --- | --- | --- |
| `JAVA_NULL` | CFG, null state, exceptions | Reassign null then dereference | Guard eliminates null |
| `JAVA_DIV0` | Arithmetic semantics, paths | Zero denominator on feasible path | Branches ±1 never equal 0 |
| `JAVA_RESOURCE` | Ownership, normal/exceptional flow | Create reader without closing | Try-with-resources |
| `JAVA_SQL_TAINT` | HTTP source, propagation, JDBC sink | Concatenate user input into SQL text | `PreparedStatement` bound value |
| `JAVA_SECRET_LOG` | Secret source, logging sink | Log sensitive token | No secret logged / proper redaction |
| `JAVA_STYLE` | Source AST | Naming convention violation | Compliant names |

A release "supporting Java X" may suffice for style rules yet fall short for a taint rule requiring newer framework/library models.

## 15. The Build Environment Is Part of the Experiment

### 15.1. Maven: Does the Plugin Run in the Lifecycle?

A Maven project may run:

```text
mvn clean verify
```

Yet this command **does not automatically invoke every static analyzer named in a tutorial**. Only plugins/goals/executions explicitly configured or invoked run.

Confirm:

1. Which phase is the plugin bound to, or is it invoked by standalone goal?
2. Does the scanner read `target/classes`, source, or final JAR?
3. Do `compile`/`test-compile` precede scans requiring bytecode?
4. Do Maven profiles toggle scans per environment?
5. Are both aggregator and child modules processed?
6. Does configuration pass classpath, dependencies, and annotations?
7. Do analyzer-error exit codes differ from finding-detected exit codes?
8. Are reports archived as auditable artifacts?

Never write "Maven verify passed ⇒ security scan passed" without logs proving the scanner ran and finished.

### 15.2. Gradle: Task Graph, Cache, and Java Toolchains

In Gradle, a task may run directly or as a dependency of `check`; caching/incrementality may reuse valid outputs.

Inspect:

- Are plugins/tasks applied and present in the task graph?
- Does `check` depend on the intended analysis tasks?
- Does the scan task run **after tasks generating required inputs**?
- Are main/test/generated source sets declared properly?
- Which versions are the compiler toolchain and Gradle daemon JVM?
- Do task cache keys cover inputs like rule configs, analyzer versions, and classpath?
- What does `SKIPPED`/`UP-TO-DATE` mean for the expected report?

Reference commands:

```text
./gradlew tasks --all
./gradlew check
./gradlew --version
```

These commands are **for practicing in learners' own projects**, not actions executed here. Never assume a specific analysis plugin is automatically wired into `check`.

### 15.3. Source Scanners Do Not Always Need a Full Build

A source-only style checker can run right in the IDE without `javac` succeeding. Conversely, compiler-integrated checkers need the compile pipeline. Bytecode analyzers usually need prebuilt classfiles.

**Never impose one build command across all tool types.** Proper workflows begin with the exact input type of the rule.

## 16. Provenance Evidence: Scan the Exact Thing That Ships

Three artifacts must align:

```text
Source revision C
  -- compiler, toolchain, dependencies -->
Final artifact H
  -- analyzer/rules/profile on H -->
Analysis result A
  -- promotion by artifact identity -->
Deployed artifact H
```

A bytecode scanner inspecting stale `target/classes` may report findings mismatched with fresh source. A source scanner running on the latest commit may report clean even if the deployed container carries an old JAR.

### 16.1. Minimum Provenance Record

```text
Git revision and dirty/clean status:
Build ID and timestamp:
Java compiler/toolchain and target:
Resolved dependencies and generated code inputs:
Source/bytecode scan targets:
Scanner, engine, plugin, rule pack, model versions:
Scan config fingerprint:
Final JAR/WAR and SHA-256:
Container image digest (if used):
Result status: completed / incomplete / failed:
Skipped files/classes and unknown calls:
Findings and suppression/baseline snapshot:
```

Hashes prove **byte identity**, not code safety. Two identically named JARs can differ in contents; two JARs with different hashes may differ only in metadata while sharing logic. Determining which classes the app loads at runtime also involves runtime class loading.

### 16.2. Reference Commands for Identifying Artifacts

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\target\app.jar'
```

```text
jar --list --file target/app.jar
```

Path `target/app.jar` is only an example. For JARs with **multi-release entries**, verify which class version the target JVM selects and whether the scanner handles it properly.

### 16.3. Source Lines Are Metadata, Not Version Proofs

`LineNumberTable` and `SourceFile` inside `.class` place warnings on source lines. When bytecode and source come from different builds, line numbers can point to another statement or comment.

Proper triage checks actual classfiles, `javap -l/-c` when needed, and source revisions. Never rush to suppress an NPE alert merely because current source "already has a guard".

## 17. Separating Support Level from Accuracy

A tool may list a `SQL_INJECTION` rule while still carrying limits:

- Does it recognize Servlet sources or only one API family?
- Does it trace through object fields, arrays, `List`, `Map`, lambdas/callbacks?
- Does it build call graphs for dynamic interface implementations?
- Does it distinguish SQL value placeholders from SQL identifiers?
- Does it model context-dependent sanitizers/validators?
- Does it mark unresolved external calls unknown?
- Does it handle `throw` paths and `try-with-resources`?
- Does it impose path, call-depth, or solver budgets?

**"Has the rule" is necessary, not sufficient for predicting codebase effectiveness.**

### 17.1. Test Real Code, Not Only Synthetic Examples

A good pilot has two layers:

**Minimal layer:** tiny Java snippets confirming engine/rules run and return basic right answers.

**Integration layer:** data paths extracted from real project code (sanitized if shared externally), passing through wrappers, dependency injection, generated mappers, and real APIs.

If a tool passes plain Java examples yet misses internal wrappers, the right conclusion is an **integration/modeling gap**, not necessarily that the engine lacks interprocedural analysis.

### 17.2. Testing Negative Cases Is Mandatory

Running only real bugs measures partial **recall**, not false-positive cost. For SQL, include both:

- Input concatenated into `Statement.executeQuery`;
- Parameters bound via `PreparedStatement`;
- Identifier allowlisting;
- Sources unreachable at sinks due to path conditions;
- Wrappers with safe contracts lacking analyzer models.

A tool flagging every case as injection may be unusable in code reviews even if it finds all positive cases.

## 18. Soundness, Completeness, and Unknown Before Deciding

A static analysis can approximate a program's state set. For a **sound** over-approximation within a model:

\[
Reach(p) \subseteq \gamma(A(p))
\]

where `Reach(p)` denotes real reachable states at location `p` under assumptions, and `γ(A(p))` denotes states represented by the abstract state.

- If the abstract state **excludes** all property-violating states, safety can be proved **within the model**.
- If the abstract state **contains** potential violations, alerts may be real bugs or false positives from spurious states.
- If analysis is **incomplete**, lacks source/dependencies, or hits unsupported syntax, yield `unknown/incomplete` or mark unassured regions explicitly.

### 18.1. Read "Sound" by the Product's Definition

Some literature uses "sound" for guaranteeing no modeled behaviors are missed; some contexts mean every confirmed alert has a valid witness. Never read one buzzword and infer "never any FP" or "never any FN".

Read claims by asking:

> Which rule, over which language features and dependencies, under which assumptions, when the scan completes, gives `SAFE`/`POSSIBLE_ERROR` what logical meaning?

### 18.2. Three-State Table

| Conceptual Result | Permitted Meaning | Do Not Infer |
| --- | --- | --- |
| **Proved safe under model** | Property proved within stated model and scope | Entire application has zero bugs |
| **Possible issue** | Violating path not ruled out | Every warning has a definite exploit |
| **Unknown/incomplete** | No conclusion for relevant code | Zero findings means safe |

A tool may lack these labels in its UI. Evaluators must know how the engine encodes status via **exit codes, logs, skipped counts, warning fields, and server status**.

## 19. Java Limits Commonly Overlooked in Introductory Docs

### 19.1. Reflection, Proxies, and Dynamic Class Loading

```java
static Object createPlugin(String name)
        throws ReflectiveOperationException {
    Class<?> klass = Class.forName(name);
    return klass.getDeclaredConstructor().newInstance();
}
```

If class names come from runtime configuration, call graphs cannot discover all implementations from direct calls alone. Scanners may support certain reflection patterns with known constants, yet **never assume** all cases resolve.

Ask:

- Does the scanner use open-world or closed-world assumptions?
- When targets are unknown, does it preserve unknown effects or stay silent?
- Can plugin lists or framework configs be supplied?

### 19.2. Dynamic Dispatch and Dependency Injection

```java
interface NameProvider {
    String read();
}

static int length(NameProvider provider) {
    return provider.read().length();
}
```

NPE alerts depend on **`NameProvider` implementations**, assumptions about `provider`, and whether `read` contracts allow `null`. Missing an implementation or trusting wrong annotations diverges from runtime.

### 19.3. Native Code and External Services

JNI/native calls and network services execute outside Java bytecode. Summaries of returns/side effects are **assumptions**; verify them so unknown returns are not assumed non-null or unconditionally safe.

### 19.4. Concurrency and the Java Memory Model

```java
final class Shared {
    static String current = "ready";
    static int length() {
        return current.length();
    }
    static void clear() {
        current = null;
    }
}
```

Single-threaded analysis may ignore interleavings when two threads call `length` and `clear`. A local nullness rule is not proof of thread safety. Check **concurrency model limits** if the project uses async, thread pools, shared state, or virtual threads.

### 19.5. Multi-Release JARs, JPMS, and Multiple JVM Languages

Applications may contain:

- Multi-release JARs: multiple class versions in one artifact;
- Java module system (JPMS) with module path vs. classpath;
- Bytecode from Kotlin/Scala or instrumented code;
- Classes generated at runtime.

"Supports JVM bytecode" does not guarantee understanding **source semantics of every JVM language**, custom metadata, or the exact multi-release JAR entry selected by the target JVM.

### 19.6. Generated Code and Post-Compile Transformations

Annotation processors, proxy generation, bytecode weaving, ORM enhancement, and coverage instrumentation can add methods or alter control flow.

Determine whether the scanner reads:

- Hand-written source;
- Post-processor generated source;
- Classes immediately after `javac`;
- Final packaged/modified classes;
- Or only pre-transformation source?

No single scan point fits every rule. Source checks in IDE and bytecode checks on release artifacts can complement each other.

## 20. Measuring FP, FN, and Triage Cost in a Pilot

Given a property-labeled case set:

- `TP`: finding matching a real violation;
- `FP`: finding on a non-violating case;
- `FN`: real violation missed by findings;
- `TN`: non-violating case with no finding.

Define the **counting unit**: issue, vulnerability, call site, or test case. One bug can trigger multiple findings; without normalizing, comparisons fail.

\[
Precision = \frac{TP}{TP+FP}
\]

\[
Recall = \frac{TP}{TP+FN}
\]

### 20.1. Hypothetical Pilot Measurement Example

In a pilot set of **20 verified true positive cases and 30 verified negative cases**, one setup yields:

```text
TP = 16
FP = 6
FN = 4
TN = 24

Precision = 16 / (16 + 6) ≈ 72.7%
Recall = 16 / (16 + 4) = 80%
False-positive rate = 6 / (6 + 24) = 20%
```

These numbers hold only for **this pilot set and tested config**. They do not prove the engine achieves identical precision/recall in production.

If you only review 22 findings (16 TP, 6 FP) with **no ground truth on missed bugs**, you can compute precision of the reviewed set, **never recall**.

### 20.2. Cost Is Not Just Scanner Minutes

Measure:

- Scan duration and memory;
- Run-to-run stability;
- FP rate and triage time;
- Finding reproducibility;
- Source-to-sink trace quality;
- Incomplete, timeout, and skipped-module counts;
- Effort to write/maintain custom models;
- Infrastructure and licensing costs, if any;
- Effort handling rule-update churn;
- Integration fit into existing review workflows.

A fast tool emitting hundreds of cryptic FPs can cost more overall than a slower tool providing crisp traces. Conversely, an accurate engine failing CI time budgets needs an appropriate operational cadence.

## 21. Comparing Two Candidates: Constraint Problem Over Universal Ranking

Suppose a team hypothetically evaluates **Tool A** and **Tool B**. These are **not** real products or real benchmark results.

| Criterion in Pilot | Tool A | Tool B |
| --- | --- | --- |
| Primary input | Bytecode classes/JAR | Java source + build extraction |
| Needed NPE rule | Present and tested | Present and tested |
| SQL taint across project wrapper | Missing summary; status unknown | Trace observed in pilot |
| Target Java classfile version | Readable | Bytecode unused in this mode |
| CI runtime | 2 minutes in pilot | 9 minutes in pilot |
| Verified FPs on negative cases | 2 | 1 |
| Report trace for SQL | Incomplete | Complete on samples |
| Runs on JAR-only without source | Yes in tested mode | No supporting evidence |
| Incomplete/timeout | Status field present | Needs further verification |
| Rule set / license | Pending approval | Pending approval |

### 21.1. Decisions for Two Different Needs

**Need 1:** A third party sends a source-less JAR requiring API-misuse/bug-pattern checks. Tool A is the stronger candidate to pilot further if rules/coverage meet needs.

**Need 2:** A multi-module backend needs SQL source→sink tracking across wrappers. Tool B has stronger direct pilot evidence, **provided** versions, classpath, CI, and real source/sink models hold.

You cannot declare Tool B "better overall"; the candidates solve different problems. One organization can use both at different check layers.

### 21.2. Disqualifying Criteria vs. Optimization Criteria

Separate:

**Must-have requirements:**

- Reads real inputs;
- Supports Java target across scope;
- Runs in permitted environment;
- Core rules work with needed libraries/frameworks;
- Never silently treats failed modules as clean scans;
- Preserves provenance and auditable reports.

**Trade-off criteria:**

- Runtime and memory;
- FP counts in non-critical rules;
- UI polish;
- IDE/PR integration style;
- Learning curve for rules, models, and maintenance.

A fast tool **failing must-haves** must not be picked merely for a high aggregate score.

## 22. Tiered Deployment Model

A pragmatic roadmap:

```mermaid
flowchart TD
    A["Lock target properties and threat model"] --> B["Inventory source/bytecode/dependency inputs"]
    B --> C["Check version-exact compatibility"]
    C --> D["Pilot positive/negative/incomplete"]
    D --> E{"Meets must-haves?"}
    E -->|"No"| F["Fix models/configs or switch candidate"]
    F --> D
    E -->|"Yes"| G["Pin toolchain, rules, configs"]
    G --> H["IDE / local build integration"]
    H --> I["PR checks + deep scans"]
    I --> J["Release gate on exact artifact"]
    J --> K["Monitor FP/FN, upgrades, rollbacks"]
```

### 22.1. IDE: Fast Feedback and Right Scope

In IDEs, prioritize lightweight rules, clear bugs, actionable feedback, and sync versions/configs with builds where possible. An IDE plugin running a different engine or config than CI produces inconsistent results.

**Verify:** Does the IDE plugin use the right project JDK? Scan generated sources? Apply server profiles? What does "no issues in IDE" mean compared to full CI scans?

### 22.2. Local Build: Combining Compiler and Analyzers

Some checkers integrate into the compiler; others scan source or post-compile bytecode. Order tasks properly and keep full classpath. Never treat build success as proof an unconfigured plugin ran.

### 22.3. PR CI: Quality and Speed

Some rules fit every PR, whereas heavy interprocedural scans fit scheduled or pre-release full runs. If quick scans inspect only changed files, account for the risk of **new callers exposing bugs in unchanged callees**.

### 22.4. Release: Locking Artifacts and Incomplete Conditions

When critical security rules demand deep scans, require:

- Scan completed on the exact artifact/revision;
- No required modules skipped;
- Unknowns/timeouts handled per policy;
- Blocking-level findings reviewed or validly waived;
- Promoted artifact matches scanned artifact (compare digests).

### 22.5. Post-Deployment: Monitoring Metadata to Retain

Changes in engine/rules/models/JDK can shift finding counts **even with unchanged source**. Record versions and scopes to distinguish:

- New bugs from code edits;
- New rules or changed rule semantics;
- Updated library models;
- Expanded or narrowed coverage;
- Changed baseline/fingerprints;
- Previously incomplete code now analyzed fully.

## 23. Quality Gates: Separate Tool Outputs from Policy Decisions

A scan involves at least three layers:

```text
SCAN STATUS:
    complete / partial / failed / unsupported / timeout

FINDINGS:
    rule, location, evidence, severity/confidence, review status

POLICY DECISION:
    pass / block / needs review / waiver
```

This is a **conceptual model**, not native format for any specific product.

### 23.1. A Green Gate Can Mean Several Things

```text
Scan: completed
Findings: 42 existing, 0 new high
Policy: pass if no new high issue
Gate: PASS
```

Accurate conclusion: **No new High issues were reported under current scope, config, and baseline causing the gate to fail**.

Wrong conclusion: **The entire Java program has no bugs left**.

If the scanner covered only one module or lacked a source/sink model, the quality gate must reflect those bounds.

### 23.2. Hazard of Lowering Noise by Disabling Rules

When a rule emits FPs, a better path is usually verifying and refining models or adding narrow evidence-backed suppressions. Disabling a security rule cleans up dashboards while raising FN risk.

Decision table:

| Situation | Preferred Action |
| --- | --- |
| Real bug, policy applies | Fix code, add tests, re-scan |
| Proven technical FP | Improve rule/model or suppress narrowly |
| Rule violates coding standard | Adjust policy/ruleset with rationale |
| Real issue temporarily accepted | Waiver with owner, expiration, compensating controls |
| Missing classpath/unsupported/timeout | Record incomplete and fix analysis; never assume safe |
| Duplicate finding from multiple scanners | Group when reporting while retaining sources/rules/versions |

## 24. Upgrade Planning Without Silently Shifting Guarantees

When a new JDK or analyzer arrives, do not upgrade based solely on "compatible in summary table".

### 24.1. Before Upgrading

1. Archive current tool and rule/model versions;
2. Archive reviewed baselines and configs;
3. Archive pilot suite with verified TP/FP/FN cases;
4. Archive artifact and dependency snapshots;
5. Read release notes for parser, semantics, bug fixes, rule removals;
6. Confirm new JDK/CI plugin runtime requirements.

### 24.2. Upgrade in an Isolated Branch

- Run on the **exact same source/artifacts** where possible;
- Diff findings per rule and path, not merely totals;
- Log newly appearing, vanishing, or re-leveled findings;
- Verify real bug cases **are not missed**;
- Test newer compiler/JDK/classfile cases;
- Check timeouts, memory, and source line mappings;
- Review suppression and baseline matching.

### 24.3. After Upgrading

- Update runbooks and CI images;
- Pin the new version instead of tracking floating latest tags;
- Tag reports with config/engine/model versions;
- Keep rollback options if scanners fail on critical paths;
- Schedule re-checks whenever core dependencies/frameworks upgrade.

**Never claim "issue count dropped so the new version is better"** until knowing whether rules were removed, FPs fixed, or scan scope shrank.

## 25. Synthesis Case Study: Three Assumptions That Mislead Decisions

A team plans static analysis for a Java backend using HTTP controllers, ORM/JDBC, generated mappers, Maven, and CI.

The team states three claims:

> A. "The product homepage says Java support, so the parser definitely handles the newest classfiles."

> B. "Maven plugin setup is done and `mvn verify` is green, so all security rules ran."

> C. "The scanner found no SQL injection in mappers, so that dataflow is proven safe."

All three statements lack qualifying conditions.

### 25.1. Addressing A

Check the exact matrix for:

- Scanner runtime JDK;
- Source syntax level;
- Classfile parser support;
- Rule semantic support;
- Edition/plugin version;
- Unsupported status on encountered bytecode.

### 25.2. Addressing B

Inspect plugin executions, Maven profiles, build lifecycle, report outputs, exit codes, classpath, generated sources/bytecode, and rule sets. A plugin declared in config **does not guarantee goals ran at the intended phase**.

### 25.3. Addressing C

Place a positive case sending HTTP data into the mapper, tracing through service/repository to SQL sink; inspect library models. If mappers are excluded or unresolved, results must be marked **insufficient data**. If real code uses parameter binding, it may be safe **specifically for SQL injection policy**, without implying authorization exists.

### 25.4. What Should the Post-Pilot Report Say?

A defensible conclusion:

> "On the recorded engine version, over tested artifacts and classpath, nullability and SQL injection rules were enabled. Positive/negative test suites produced the listed results. One helper group lacks models, so these results cannot prove SQL paths through those helpers safe. Recommend adding models and re-running before promoting security rules to release gates."

An unsupported conclusion:

> "This tool fully supports Java and has zero false negatives because the dashboard is green."

## 26. Checklist Before Accepting a Tool into Practice

### A. Technical Requirements and Evidence

- [ ] Specific properties, rule IDs, and violation semantics defined?
- [ ] Positive and negative cases exist for each target property?
- [ ] Confirmed whether inputs are source, bytecode, JAR, or dependency metadata?
- [ ] Tested across methods/fields/collections/framework wrappers where needed?
- [ ] Relevant exception, null, overflow, or threading cases tested?
- [ ] Severities, confidence, and "possible" read accurately per rule docs?
- [ ] Traces, witnesses, or analysis explanations clear enough for reviewers?
- [ ] Absence of findings not equated with proof of safety?

### B. Versions and Compatibility

- [ ] Source level and Java classfile target exact?
- [ ] JDKs for build execution, compiler toolchain, scanner, and production recorded separately?
- [ ] Engine, plugins, rulesets, library models, and CI integration recorded exactly?
- [ ] Compatibility matrix verified for current versions and source archived?
- [ ] Generated code, multi-release JARs, module paths, and post-compile transforms examined?
- [ ] Dependencies and classpath resolved cleanly?
- [ ] Unsupported classfiles cause explicit fail/skip notifications?
- [ ] Differences across editions/licenses checked for rules/configs?

### C. Limits and Scope

- [ ] Documented limits reviewed for reflection, native, dynamic dispatch, callbacks, aliasing, concurrency?
- [ ] Known how the tool treats unresolved calls, unknown values, and timeouts?
- [ ] Incomplete/skipped classes/modules reported with gate consequences?
- [ ] Generated/test/legacy exclusions do not accidentally drop security-sensitive code?
- [ ] Source/sink/sanitizer models match actual frameworks and contexts?
- [ ] Cross-module flows needed by business logic analyzed?
- [ ] Path/context/field sensitivity sufficient and within cost budget?
- [ ] Soundness/completeness read within rule scope, not overgeneralized?

### D. Operations, Reporting, and Decisions

- [ ] Build tasks actually run scanners and supply the right artifacts?
- [ ] IDE/local/CI share rule configs or document differences explicitly?
- [ ] Scanned artifacts trace back to commits, toolchains, dependencies, and digests?
- [ ] Pilot measured precision, recall where ground truth allows, runtime, and triage cost?
- [ ] Gate-failing rules chosen by risk and reliability?
- [ ] Baselines, suppressions, and accepted risks have owners and review policies?
- [ ] Pre-release deep/full scans scheduled when needed?
- [ ] Upgrade and rollback procedures include control tests?
- [ ] Adoption decision states **what remains unassured**?

## 27. Practice Exercises

### Exercise 1 — One Name "Java", Four Versions

A team writes: "Java 21". Yet they omit whether that is the JDK running Gradle, target bytecode, production JVM, or scanner runtime. Identify the missing facts and how each affects scanning differently.

### Exercise 2 — JAR Only

A team receives a vendor JAR without source. They want to pilot API-misuse/nullability bug patterns. Which **analyzer type** should they start with? Should they also inspect classpath and classfile version? Why is a source style checker not the first choice?

### Exercise 3 — Rule Named "SQL Injection"

A product lists a SQL injection rule, yet a pilot routing a Servlet source through service/repository to JDBC stays silent. List at least four possibilities before concluding the product cannot detect SQL injection.

### Exercise 4 — Null Dereference After Guard

```java
static int length(String s, boolean reset) {
    if (s == null) {
        return 0;
    }
    if (reset) {
        s = null;
    }
    return s.length();
}
```

Construct a bug-triggering input. If a rule stays silent despite successful scanning, which config/semantic facts must be checked?

### Exercise 5 — Safe SQL Values

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (java.sql.PreparedStatement ps = c.prepareStatement(sql)) {
    ps.setString(1, nameFromRequest);
    ps.executeQuery();
}
```

Explain why `nameFromRequest` remains untrusted yet is not concatenated into SQL syntax. Does this prove authorization is right?

### Exercise 6 — Testing New Source, Scanning Stale Binary

An IDE test passes because a null guard was just added, yet the bytecode scanner reports an NPE in `target/classes`. Outline a verification workflow aligning source↔bytecode before labeling FP.

### Exercise 7 — Resource Ownership

A helper receives a `BufferedReader` from its caller to read one line without closing it. The analyzer reports a leak. If the contract says the caller owns the reader, should you add try-with-resources inside the helper? Why?

### Exercise 8 — Precision Is Not Recall

A pilot yields 22 triaged alerts: 16 TP, 6 FP. Yet the team does not know how many real bugs were missed. Can precision be computed? Can recall be computed?

### Exercise 9 — Semantics of `--release`

Why does `javac -target 17` on a newer compiler not necessarily restrict platform APIs the way `javac --release 17` does? How does this affect scanner and runtime decisions?

### Exercise 10 — Unknown Call

An external library lacks bytecode/models; the analyzer assumes return is `NonNull` and skips reporting NPE at `result.length()`. What is the risk? How should a conservative policy or unknown state be represented?

### Exercise 11 — Green Maven Build

CI runs `mvn verify` successfully, yet no scanner logs/goals or reports appear. Can we record "static security scan completed"? What must be checked?

### Exercise 12 — Multi-Release JAR

A JAR contains base `Foo.class` and `META-INF/versions/17/Foo.class`, with multi-release enabled in the manifest. The analyzer reads only the base class while the app runs on a runtime selecting entry 17. Can the report cover all running `Foo` behavior?

### Exercise 13 — Reflection and Proxies

A framework creates implementations via runtime reflection/proxies. The engine only sees direct classes in source. Can it still prove all interprocedural paths through proxies? What should be asked about assumptions and unknowns?

### Exercise 14 — One Codebase, Two Tools

Tool A runs on JARs and catches bug patterns; Tool B reads source and catches naming rules. A misses naming issues; B misses bytecode API misuse. Is there a contradiction? Describe how to combine them in IDE/CI.

### Exercise 15 — Rule Update Cuts Findings by 30%

After upgrading the engine, issue counts drop 30% with unchanged source and artifacts. Can we conclude 30% of bugs were fixed? Which comparison reports should be run?

### Exercise 16 — Choosing Deep Scans

A taint analyzer gives strong traces yet takes 18 minutes on full builds. PR budgets allow 4 minutes. Propose a strategy giving fast feedback without mistaking quick scans for full safety checks.

### Exercise 17 — Measuring Sample Results

A pilot reports TP=16, FP=6, FN=4, TN=24. Calculate precision, recall, and false-positive rate. Can these figures generalize to every Java codebase?

### Exercise 18 — Evaluating Product Selection

Tool A analyzes JARs in 2 minutes yet lacks SQL wrapper models; Tool B analyzes source + build in 9 minutes and catches SQL flows through wrappers. For a JAR-only API-misuse project, which direction? For a backend tracking SQL taint, which direction? What conditions still need verification?

### Exercise 19 — Green Gate with Skipped Modules

A scanner emits 0 new High issues, yet logs show 2 critical modules skipped due to unsupported classfiles. What should the release report conclude? Should release be failed/held, and based on which conditions?

### Exercise 20 — Tool Profile

Create a minimal profile template for a scanner targeting Java 17/21, Maven/Gradle, and CI. List at least ten fields to save so someone can re-evaluate a year later.

## 28. Suggested Answers and Reasoning

- **Exercise 1:** Separate source language, compiler toolchain, bytecode target, build JVM, scanner JVM, and production JVM. Launching the scanner differs from parser bytecode support; build JVM can also differ from Gradle Java toolchains.
- **Exercise 2:** Pilot a bytecode analyzer accepting classes/JARs, along with dependencies/classpath, and verify parser support for the classfile major version. Source style checkers cannot re-read compiled bodies without source.
- **Exercise 3:** The rule may be disabled; source API undeclared; JDBC sink or framework wrapper lacks models; call graph/classpath unresolved; module excluded; analysis timed out; different edition/version. Inspect logs and positive/negative samples.
- **Exercise 4:** `s="abc", reset=true` triggers NPE. Verify scanned files/classes, active rules, CFG/flow sensitivity, Java version, skipped-class logs, and any source mismatch.
- **Exercise 5:** Data is bound as a value under a fixed SQL template, not concatenated into query text. That does not prove access permissions, tenant isolation, or business validation.
- **Exercise 6:** Compare commit, dirty working tree, classfile path, build ID, `javap`, artifact digest, and release artifact. Confirm FP only once source/binary align and the bug path is genuinely infeasible.
- **Exercise 7:** Do not auto-close a borrowed resource; the caller owns it per contract. Fix ownership modeling and address warning/contract properly rather than breaking caller usage by closing the reader.
- **Exercise 8:** Precision = `16/22≈72.7%`. Recall cannot be computed without knowing FN; never guess from total findings.
- **Exercise 9:** `--release` also restricts platform APIs to the target within compiler support; `-target` alone primarily controls classfile version. Ensure the scanner understands artifacts and the target JVM can execute used APIs.
- **Exercise 10:** Assuming unmodeled returns are always non-null risks false negatives. Conservative models should retain `MaybeNull/Unknown` or flag incomplete scope per published guarantees.
- **Exercise 11:** No. Verify real plugin executions, goals, phases, profiles, logs, targets, reports, and exit status. `verify` does not automatically run all analyzers.
- **Exercise 12:** Insufficient. You must know whether the scanner selects entries by target JVM like runtime; scanning base alone does not represent entry 17.
- **Exercise 13:** Cannot assume so. Inspect call-graph models for reflection/proxies, open-vs-closed-world assumptions, missing targets, models, and unknown states.
- **Exercise 14:** No contradiction: each tool checks a different property and input. Run source style checks in IDE/PR and bytecode correctness checks post-build.
- **Exercise 15:** No. Rules may have been edited, removed, models changed, FPs reduced, source mapping/matching shifted, or scope changed. Diff findings/rules, TP/FP/FN cases, skips/timeouts, and version logs.
- **Exercise 16:** Run quick checks in IDE/PR; schedule deep taint scans by risk, mainline, or pre-release per policy; preserve reports and incomplete/unknown tracking; never call quick gates total assurance.
- **Exercise 17:** Precision `16/22≈72.7%`; recall `16/20=80%`; FPR `6/30=20%`. These measure only the pilot set and verified labels, not universal rates for all projects.
- **Exercise 18:** For JAR-only API misuse, Tool A has suitable inputs to pilot further. For SQL taint through wrappers, Tool B shows stronger pilot evidence. Still verify version support, completeness, false positives/negatives, licenses, runtime, and release gates.
- **Exercise 19:** Report 0 new High **within processed scope**, alongside 2 unanalyzed critical modules. If release policy requires checking those modules, hold/fail or require an approved waiver with compensating controls; never assume safe.
- **Exercise 20:** At least: app commit, artifact digest, build/scanner/runtime JDKs, Java source/target, scanner engine version, plugin, rule pack/profile, custom models, full classpath/dependency snapshot, exclusions, timeouts, scan completeness, report schema, CI job ID, reviewer, and version-specific compatibility doc sources.

## 29. Summary

- **Match the right property to the right input**: style from source/AST, bug patterns and selected analyses from bytecode/compile-time semantics, taint via source→sink, and dependency risk via SCA.
- **"Supports Java" is an unqualified claim.** Separate scanner JDK, compiler JDK, Java source level, classfile target, production JDK, and engine/plugin/rule/model versions.
- **A feature existing does not prove rules work in your project.** Test positive, negative, interprocedural, and incomplete cases on real frameworks/artifacts.
- **Reading engine limits is mandatory**: missing dependencies, reflection, proxies, library summaries, heap aliasing, exceptions, concurrency, generated code, and timeouts all affect FP/FN.
- **A scanner launching cleanly does not mean required rules ran.** Check logs, module counts, classpath, execution status, and versioned reports.
- **Zero findings is not absolute proof of safety.** Results depend on properties, scope, assumptions, and completion status.
- **Measure pilots via TP/FP/FN, trace quality, coverage, and triage cost**, not warning counts or runtime alone. Compute recall only with FN/ground-truth data.
- **Integrate tools across IDE, build, PR CI, and release in tiers**; scan final artifacts and preserve digests/provenance when reporting on deployed builds.
- **Tool upgrades require re-running control suites** and reviewing changed rules/semantics/models rather than assuming fewer issues mean fixed bugs.
- **Tool adoption decisions are conditional and must be revisited** when Java, dependencies, CI, threat models, or business needs change.

**Glossary:** tool capability matrix, compatibility matrix, Java source level, classfile major version, compiler toolchain, `--release`, analysis engine, plugin, rule pack, source/sink model, source AST, bytecode, interprocedural analysis, soundness, false positive, false negative, precision, recall, incomplete/unknown, build provenance, artifact digest, quality gate, baseline, suppression, pilot, regression suite.

**Reference guidance:** Verify syntax, compiler, and classfile behavior against the *Java Language Specification*, *Java Virtual Machine Specification*, and `javac`/`javap` docs for your target JDK. For every product, rely on **official docs, compatibility matrices, release notes, and rule descriptions for the exact deployed version**, verified by piloting on your actual codebase. Rule names and Tool A/Tool B figures in this lesson are **instructional examples only**, not capability promises, benchmark numbers, or current supported versions for any product.
