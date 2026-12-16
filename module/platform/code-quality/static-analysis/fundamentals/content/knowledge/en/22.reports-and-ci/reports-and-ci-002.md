# Choosing Timing Before or After Compilation Based on Input Requirements

In the **Reports and CI** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, a key decision when introducing Java static analysis into a project is **at which point in the build process to run each analysis**.

The answer **does not depend solely on wanting early warnings**, but primarily on **the form of input the tool actually requires**. A rule checking formatting or AST structure can run on source code before `.class` files are generated. A checker needing compiler symbols, type information, or annotation-processing context may need to integrate with the **compilation stage**. A JVM bytecode analyzer needs compiled `.class` files or JARs, so it cannot run fully before that input is produced.

A wrong timing choice can lead to three kinds of untrustworthy results:

- **Cannot run:** invoking a bytecode analyzer before `.class` files exist.
- **Runs with missing evidence:** analyzing ungenerated sources or missing classpath/symbol resolution breaks call/data-flow edges.
- **False sense of safety:** CI displays `0 findings` because a task was skipped, read stale inputs, or scanned only a subset—not because the program was proven safe.

This lesson explains how to choose timing **before, during, or after compilation** based on ASTs, compiler APIs, bytecode, generated sources, classpaths, annotation processing, and module scope. Examples relate to Java, Gradle/Maven, IDE/build/CI, bug/nullness/taint detection, and report interpretation.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **pre-compilation**, **compiler-integrated**, and **post-compilation static analysis**.
2. List a rule's input requirements: raw source, parsed AST, symbol/type resolution, compiler state, `.class`, JAR, dependency bytecode, source maps, or call graph.
3. Choose the right execution timing for style, API misuse, nullness, data flow, resource ownership, and bytecode-based bug detection.
4. Understand the role of **source generation**, **annotation processors**, **compilation outputs**, test classes, and dependencies in task ordering.
5. Explain why **compiler success**, **analysis success**, **quality gate PASS**, and **property proven safe** are four distinct conclusions.
6. Design a CI reporting flow so analysis results are always tied to the **exact versioned artifact produced**.
7. Triage false positives/false negatives caused by wrong timing, missing inputs, or stale bytecode.
8. Design tests that distinguish pre-compilation source rules from post-compilation bytecode rules.

## 2. Three Execution Stages to Distinguish

You can visualize the path of Java code as:

~~~mermaid
flowchart TD
    A["Java source files / generated source inputs"] --> B["Generate sources, if any"]
    B --> C["Source parsing / AST-based checks"]
    C --> D["javac front end: types and symbols"]
    D --> E["Compiler-integrated checks and annotation processing"]
    E --> F["Emit JVM .class"]
    F --> G["Bytecode-based checks"]
    G --> H["Package / JAR and artifact checks"]
    H --> I["Normalize findings and apply CI policy"]
~~~

This is a **conceptual diagram**, not a rigid order applicable to every compiler/tool. Source generation can happen before the compiler or **inside annotation processing**; a source checker can run multiple times, and an analyzer reading JARs may need the packaging step rather than only `classes`.

| Stage | Primary inputs | Need bytecode built first? | Example properties/tool groups |
|---|---|---|---|
| **Pre-compile** (*before compilation*) | `.java` text, AST, config, sometimes dependency symbols | Not necessarily | Style rules, source structure, import conventions, certain PMD/Checkstyle rules depending on config |
| **Compiler-integrated** (*during compilation*) | Compiler AST, symbols, types, annotation processor rounds | Actively being built by compiler | `javac -Xlint`, compiler-integrated checkers, Error Prone when using an appropriate plugin/config |
| **Post-compile** (*after compilation*) | `.class`, JAR, class hierarchy, method descriptors, dependency bytecode | Yes, for the analyzed classes | Rules based on JVM bytecode, such as SpotBugs checks |
| **Hybrid** (*combined*) | Source + bytecode + summaries + library models | Per component | Security analysis with interprocedural taint, source-mapping analysis, and report review |

**Do not classify a tool once for all rules/versions.** One tool ecosystem may support multiple frontends, and the same kind of check—such as nullness—can be built using AST + types or bytecode data flow.

## 3. “Pre-Compile” Does Not Always Mean Reading Plain Text

Some tasks work solely from source code and syntactic structure:

~~~java
class Example {
    void f() {
        int count=1;
    }
}
~~~

A formatting rule can detect spacing around `=` from source tokens without creating bytecode.

Yet many “source-based” rules still need to:

- Parse Java grammar matching the language level;
- Access the AST and symbol-name information;
- Resolve imports, overloads, and generic types;
- See dependency signatures on the classpath;
- Know which methods are overridden;
- Read source annotations if the rule depends on annotations.

Example:

~~~java
service.execute(value);
~~~

Looking only at the text `execute` **is not enough** to know whether this is a security-sensitive API, because many classes can declare a method with the same name. A serious source checker may need a compiler semantic model to resolve the type of `service`.

### 3.1. An AST can be built before `.class` exists

A compiler frontend or standalone parser builds an AST from source code; it does not require the program bytecode of the file itself to exist yet. However, **full symbol resolution** may depend on dependency class files and generated sources.

Therefore, separate two questions:

1. **Does the analyzer need bytecode of the code being analyzed?**
2. **Does the analyzer need signatures/bytecode of dependencies to understand types/calls?**

A source checker may answer **no** to the first question but **yes** to the second.

### 3.2. Source-only checks can run before the compiler succeeds

A Java file with valid syntax but type-checking errors can still have its structure analyzed by a parser. Some tools can also report style issues when compilation has not succeeded.

However, do not claim that **every source analyzer runs reliably on code that does not compile**. Rules requiring type binding may lose precision or fail when compilation errors exist.

## 4. “During Compilation” Is a Distinct Stage

The `javac` compiler does not merely read text and emit `.class` in one step. It parses syntax, enters declarations, resolves types, performs semantic checks, optionally runs annotation processors, and finally emits bytecode.

Compiler warnings example:

~~~java
import java.util.ArrayList;
import java.util.List;

final class WarningExample {
    static void show() {
        List raw = new ArrayList();
        raw.add("a value");
    }
}
~~~

Run:

~~~bash
javac -Xlint:rawtypes -Xlint:unchecked WarningExample.java
~~~

Without suppression, the compiler can warn about **raw types** and **unchecked operations**. This check runs **during compilation**, not as a separate post-compile scanner.

### 4.1. Compiler plugins and annotation processors differ

- **Compiler plugin/checker** can access ASTs, types, or compiler internals at the appropriate phase. For example, Error Prone relies on integration with `javac`; how it is enabled depends on the tool/JDK/build plugin.
- **Annotation processor** uses Java's annotation processing APIs, can validate certain declarations, and **generates sources/classes/resources**. Do not assume an annotation processor can access every CFG or every expression like a compiler plugin.
- **Compiler diagnostics** are errors/warnings emitted by the compiler during type-checking and code generation phases.

All three can appear in compile logs, yet their **program visibility and the kinds of information available differ**.

### 4.2. A checker must sit in the right compiler phase

If a rule needs symbol resolution but runs too early, it may not yet know the overload/method target. If a task runs after compilation yet reads un-updated source, it may report against a version mismatched with the artifact.

Key takeaway: **timing is part of the data dependency**, not just being “left or right” of the `compileJava` node in a pipeline.

## 5. Post-Compilation: Inspecting JVM Bytecode

After `javac`, Java classes are represented as `.class` files; programs are often packaged into JAR/WAR or other artifacts. A post-compilation analyzer can read:

- Method and field descriptors;
- Bytecode instructions and operand stack;
- Local variable slots and control-flow edges;
- Exception tables;
- Class hierarchy and invocations (`invokevirtual`, `invokeinterface`, `invokestatic`, `invokespecial`, `invokedynamic`);
- Annotation metadata with appropriate retention;
- Line number tables if the compiler emitted debug info.

Such a tool can build a CFG/IR to check nullness, resource handling, or API misuse. It may need **dependency JARs** to understand the call hierarchy, even if it can still handle some local rules solely from target classes.

### 5.1. Successful compilation is necessary, not sufficient

Without `.class` files for modified sources, a bytecode analyzer **cannot fully analyze those changes**. Yet having `.class` files is still insufficient if:

- The classpath is incomplete;
- The JAR scan uses the wrong dependency version;
- The analyzer ignores needed generated/test classes;
- The bytecode is newer than the tool's parser supports;
- The tool skips classes due to exclusions/suppressions;
- Reflection/native/framework effects are unmodeled.

**Successful compilation does not prove the absence of logic or security bugs.** The compiler primarily enforces syntax and Java-checked type/semantic constraints, not all runtime properties.

## 6. Decision Table by Input Requirements

Before choosing task order, ask **what data the rule needs**:

| Required data | Source of data | Feasible timing | Things to watch |
|---|---|---|---|
| Raw source tokens | `.java` | Pre-compile | Does generated code exist yet? |
| Parsed AST | Parser/compiler frontend | Pre-compile or during compile | Java language level |
| AST + symbols/types | Type resolver/compiler | Pre-compile with proper classpath or during compile | Missing dependencies break resolution |
| Annotation declarations | Source AST/compiler APIs | Pre/during compile | Annotation retention, generated declarations |
| Annotation processor outputs | Output of processor rounds | During/after compilation step | Files do not exist yet in earlier check steps |
| `.class` | `javac`/compiler | After successful compilation | Stale outputs, target JDK |
| JAR artifact | Packaging task | After package | What is inside the JAR, shaded/relocated classes? |
| Test class files | `compileTestJava` | After test compilation | Test-only classpath/source sets |
| Call graph + library bytecode | Target classes + dependencies | Usually post-compile or hybrid | Reflection, DI, missing implementations |
| Source-to-sink trace | Source models, CFG/call graph, summaries | Depends on engine/frontend | Do not assume post-compile or pre-compile by default |
| Source mapping | AST locations or bytecode debug metadata | Depends on frontend | Debug line numbers may be absent |
| Baseline + normalized report | Findings emitted by scanner | After scanner and before gate | Matching/suppression policy |

A rule “needing library return info” **does not automatically require bytecode of the project being compiled** if reliable summaries exist. Conversely, a bytecode-based rule may require the project's classes even when the source looks easy to read by eye.

## 7. Build Graph Is an Input Dependency Graph, Not Just a Command Sequence

Suppose a project has source generation, Java compilation, and two kinds of scanners:

~~~mermaid
flowchart TD
    G["generateSources"] --> S["sourceAnalysis"]
    G --> C["compileJava"]
    D["resolveDependencies"] --> C
    D --> S
    C --> B["bytecodeAnalysis"]
    B --> R["collectFindings"]
    S --> R
    R --> Q["qualityGate"]
~~~

An edge `A → B` here means B **depends on data or completion of** A. It does not necessarily force A and B to run sequentially if no dependency exists between them; the build system can parallelize independent tasks.

Declaring proper dependencies prevents:

- Bytecode tasks running before `.class` files appear;
- Source checkers missing newly generated sources;
- Analyzers reading outputs from a previous build;
- Quality gates running before reports are ready;
- Packaging using an unscanned artifact or scanning a different artifact;
- A skipped task still letting the gate be marked PASS.

### 7.1. Dependency differs from `mustRunAfter`

In Gradle, a **dependency** is an execution/input relationship: if one task needs another task's output, it must declare the appropriate dependency via the API/plugin. Merely ordering execution does not ensure the input-producing task actually runs.

Do not arbitrarily attach `finalizedBy` or `mustRunAfter` and assume the scanner is guaranteed to have class files. Verify task wiring and input types for each specific plugin.

## 8. A Java Example: Source and Bytecode of the Same Program

Create `CompilationTimingDemo.java`:

~~~java
public final class CompilationTimingDemo {
    private static String normalize(String input) {
        if (input == null) {
            return "";
        }
        return input.trim();
    }

    private static int length(String input) {
        String normalized = normalize(input);
        return normalized.length();
    }

    public static void main(String[] args) {
        System.out.println(length(null));
        System.out.println(length("  Java  "));
    }
}
~~~

You can execute in order:

~~~bash
# 1. Source exists -> source-based checks can begin.
# 2. Compile to produce class file.
javac -g CompilationTimingDemo.java

# 3. Inspect generated bytecode structure.
javap -c -p CompilationTimingDemo

# 4. Run the program to cross-check some behaviors.
java CompilationTimingDemo
~~~

Expected program output:

~~~text
0
4
~~~

### 8.1. Before compilation, what can be checked?

A source rule can read the AST to see:

- `normalize` checks `input == null` before calling `trim()`;
- `length` calls `normalize` and then `normalized.length()`;
- Method `main` calls `length(null)` and `length("  Java  ")`;
- Style/structural/API rules based on syntax.

However, to assert that every path in `normalize` returns non-null, the analyzer needs **control-flow analysis**, not just searching for the string `"return"` in the file.

### 8.2. After compilation, what can be checked?

The `javap -c -p` command shows instructions, branches, method calls, and returns. A bytecode analyzer can construct the corresponding CFG and reason:

~~~text
normalize:
    if input == null -> return empty string
    else -> input.trim() -> return

length:
    call normalize
    call String.length on returned reference
~~~

Source line information may be supported by debug metadata; some local variable names and original syntactic structures are no longer intact in bytecode.

### 8.3. There is no single “best time” for every rule

For formatting, reading source can be easier and cheaper. For JVM instruction patterns, bytecode is more suitable. For an interprocedural bug, quality depends on **call graphs, summaries, abstractions, and completeness**, not just execution timing.

## 9. Generated Code: The Frequently Overlooked Piece

A project may generate Java sources via:

- OpenAPI/GraphQL/protocol generators;
- Annotation processors;
- ORM/serialization adapters;
- Custom API clients or code generation;
- Build plugins generating wrappers and DTOs.

Example:

~~~text
src/main/java/
build/generated/sources/
build/classes/java/main/
~~~

If a source checker runs **before the source-generating task**, generated files do not yet exist in the input. If a rule must evaluate generated code, it must run **after generation** or during the compiler stage once the corresponding declarations have been generated.

Conversely, some projects **intentionally exclude generated code from style checks** because the code is controlled by a generator. That can be reasonable, provided scope is documented and not mistakenly applied to bug/security checks that need to assess runtime behavior of generated classes.

### 9.1. Annotation processing runs in compiler rounds

An annotation processor can emit sources in one round, and the compiler processes those generated declarations in the next round. Therefore, claiming “all generated sources exist before `compileJava`” is false for many pipelines using annotation processors.

Proper practice depends on the model:

- If the generator is a separate task: source checkers can depend on the generator task.
- If the generator is an annotation processor: understand how the tool observes rounds and generated sources.
- If a checker only reads `src/main/java`: even though the compiler generates code, the checker still misses it.
- If a post-compile scanner reads all `.class` files: it can see generated classes, though source mapping/retention may differ.

## 10. Compilation Errors: Fail Fast and Analysis Results

When compilation fails, distinguish these cases:

| Analysis type | Can run when `javac` fails? | Things to watch |
|---|---|---|
| Format/text/style | Many tools can run | Parser may still require valid syntax |
| Source AST-only | Possible if parser accepts source | Insufficient for proving rules needing types |
| Source type-aware | May fail to complete or lose precision | Missing symbols/compile errors |
| Compiler-integrated | May have emitted some diagnostics | No guarantee rules ran across all phases |
| Bytecode of new code | Cannot guarantee since new output failed | Stale bytecode may remain |
| JAR scan | Feasible only if corresponding JAR already exists | Beware stale JAR from previous build |

### 10.1. Build failure does not mean no reporting needed

If compilation fails, a CI pipeline can still report **style findings** and **compile errors** independently. However, it must not claim a bytecode security scan of the current commit succeeded if no fresh `.class` files exist.

An honest report might look like:

~~~text
Source checks: COMPLETE
Java compilation: FAILED
Bytecode checks: NOT_RUN_MISSING_INPUT
Overall analysis: INCOMPLETE
Quality gate: FAIL (compilation failure)
~~~

This differs completely from:

~~~text
Java compilation: FAILED
Bytecode findings: 0
Quality gate: PASS
~~~

The `0 findings` line in the latter case may simply mean the scanner **never ran**, not that the program has no defects.
## 11. Avoiding Analyzing Stale Bytecode (*Stale Artifacts*)

Suppose a developer edits `PaymentService.java` to fix a bug, but before recompiling, a post-compile task scans `build/classes/java/main/PaymentService.class` from the previous build. The report may:

- Continue showing the old bug even though the source was fixed;
- Miss a new bug added in the source;
- Point to inaccurate line numbers;
- Produce baselines/fingerprints mismatched with the commit under test.

**A scanner succeeding does not prove its input is the latest version.** It only proves it processed whatever bytes were supplied.

### 11.1. Verification questions

1. Which **exact commit/source tree** produced the `.class` files?
2. Did the compiler task just finish or get skipped via cache? If cached, does the cache key accurately reflect dependencies, compiler options, and generated code?
3. Is the scanner reading the **right output directory** for the target source set?
4. Are there leftover class files from deleted/renamed classes?
5. Does the analyzed module JAR match the JAR that will be deployed?
6. Does the report record the artifact version/digest for traceability?

A properly configured build system can use task inputs/outputs and caching to avoid unnecessary recompilation. **There is no need to disable caching blindly.** What matters is **proving that dependency/caching rules guarantee input–output correspondence**.

### 11.2. Deleting old outputs is a diagnostic, not an architecture

If you suspect stale cache or outputs, a single clean build can help test it. Yet if the pipeline works correctly only when cleaned every time, investigate **task dependencies, incremental inputs, and artifact provenance**, as those determine long-term reliability.

Do not run broad deletions outside the workspace, and never let `clean` mask a configuration bug without a regression test.

## 12. Gradle Ordering: Depend on Outputs Rather Than Task Names

In a Gradle Java project, familiar tasks typically include:

~~~text
compileJava
classes
compileTestJava
testClasses
test
check
build
jar
~~~

Actual relationships depend on plugins and source sets. A source-based check like Checkstyle may have its own task, whereas a bytecode checker like SpotBugs needs class files for the corresponding source set.

### 12.1. Task wiring concept

~~~text
generateSources (if any)
  -> compileJava
      -> classes
          -> bytecodeAnalysisMain

generateSources
  -> sourceAnalysisMain

compileJava
  -> compileTestJava
      -> testBytecodeAnalysis (if scanning test classes)

sourceAnalysisMain + bytecodeAnalysisMain
  -> collectReports
      -> qualityGate
~~~

The diagram shows **illustrative wiring**, not standard task names of a specific plugin. Many Gradle plugins already declare appropriate relationships; do not add dependencies blindly and create dependency cycles.

### 12.2. Illustrative Gradle Kotlin DSL aggregator example

If the respective plugins have created tasks with the names below, an aggregator can be organized:

~~~kotlin
// build.gradle.kts (task dependency concept, not a complete configuration)
tasks.register("codeQualityReport") {
    dependsOn("checkstyleMain", "spotbugsMain")
}
~~~

**Important condition:** `checkstyleMain` and `spotbugsMain` exist only if the corresponding plugins and source sets create them. Check actual task names and wiring in the real project. `spotbugsMain` must use class files compiled at the right version; `checkstyleMain` needs the right source tree and configuration. An aggregator that merely invokes two tasks **does not automatically merge their reports into one format**: a separate step is needed to collect/normalize if a unified report is desired.

### 12.3. `check`, `build`, and quality gates

In Java Gradle projects, `check` is normally the lifecycle task for verification, while `build` normally depends on compile/assemble/check per plugins. However, **some plugins attach their analysis tasks to `check`, while others require extra configuration**.

For trustworthy CI, verify:

- The pipeline command actually invokes the analysis task;
- The task is not unintentionally excluded/skipped;
- Build failure from findings is configured per policy;
- Reports are written even when a checker fails if the pipeline needs full collection;
- When a task reports failure, the pipeline does not turn into PASS due to `continue-on-error`.

## 13. Maven Ordering: Using Lifecycle Phases Deliberately

Maven has phases in the default lifecycle, for example:

~~~text
validate
generate-sources
process-sources
compile
process-classes
generate-test-sources
process-test-sources
test-compile
test
package
verify
~~~

This is the **lifecycle order when phases run up to the given milestone**; goals bound to phases can vary depending on packaging, plugins, and configuration.

### 13.1. How to reason about timing

- Rules needing ungenerated source: running before `generate-sources` lacks input; move after generation.
- Rules using compiler symbols: attach to a compiler-aware frontend rather than placing any plugin in `validate` and assuming types are ready.
- Rules using `.class`: require `compile` to complete for the main code under check.
- Rules checking test bytecode: require `test-compile` to complete.
- Tools needing a packaged JAR: require `package` or equivalent output.
- Quality gates aggregating multiple report types: usually fit in a phase after scanners produce reports, such as a verification step, depending on the specific plugins.

### 13.2. Right phase does not replace plugin configuration

A Maven plugin running at `verify` can still:

- Scan the wrong folder;
- Skip generated classes;
- Miss dependency JARs;
- Emit no report due to misconfiguration;
- Scan only main code while policy requires test code.

**The right lifecycle milestone is only necessary** for the tool to get inputs; it does not guarantee correct input types, classpath, and scope.

## 14. Production Classes, Test Classes, and Source Sets

A project may have:

~~~text
src/main/java/
src/test/java/
build/classes/java/main/
build/classes/java/test/
target/classes/
target/test-classes/
~~~

The `build/...` paths usually belong to Gradle and `target/...` usually belong to Maven, though they can be customized.

### 14.1. How should main and test code be scanned?

| Property | Main code | Test code | Notes |
|---|---|---|---|
| Java style/conventions | Usually enabled | Can use a separate ruleset | Tests have distinct structures |
| Nullness/API misuse | Very useful | Useful | Test code also has bugs |
| Resource leaks | Useful | Useful | Tests can leak files/sockets |
| Security taint | Critical for production entry points | Depends on policy | Test-only sinks differ from production exposure |
| Generated bytecode | Depends on runtime scope | Depends on need | Can affect the program even if source is auto-generated |
| Test coverage | Needs test run/instrumentation | Needs tests | Not synonymous with static analysis |

Do not merge test-classpath results into the production call graph while ignoring differences in dependencies/providers. Also do not scan only `main` and declare “all Java in the repository was checked”.

### 14.2. The right source set matters

Suppose a post-compile checker receives only `build/classes/java/main`. It **does not automatically see** `build/classes/java/test`. If a test helper has a resource leak, the checker cannot detect it when test bytecode is out of scope.

Some IDEs inspect only open files and the project index, making scope narrower than a build scan. Scope must be stated explicitly in the report.

## 15. Libraries: Binaries, Sources, Signatures, and Summaries

A Java compiler needs signatures/types from dependencies. An analyzer may need more information to answer a property.

| What the analyzer has | Example information | Risk when insufficient |
|---|---|---|
| Library source | Method bodies, annotations, return paths | Deep analysis possible if engine supports it |
| Bytecode JAR | JVM instructions, method/field descriptors | Bytecode model and call graph must be accurate |
| Signatures | Method names/parameter/return types | Insufficient for nullness/heap effects |
| Method summaries | Input→return relations, side effects, sanitizers | Wrong summary can cause false negatives |
| No dependency | Unresolved symbols | Untrustworthy warnings or analysis failure |

### 15.1. An unknown library method example

~~~java
String token = ExternalSdk.fetchToken();
System.out.println(token.length());
~~~

Knowing only the `String` return type, the analyzer cannot conclude the return is non-null. A conservative nullness checker may assign `MAYBE_NULL` and report a potential finding.

Analyzing post-compile without dependency bodies/summaries still lacks evidence. Running **later does not automatically resolve** an unmodeled library boundary.

### 15.2. Source-retention annotations

An annotation retained only in source may not exist in `.class` files. If a rule needs that annotation, a source/compiler frontend may have an advantage over a bytecode-only frontend, unless the tool uses external contracts/models.

Conversely, a rule specifically concerned with runtime bytecode may prefer analyzing the actual `.class` files built after annotation processors/transformers have run.

## 16. Timing and Impact on False Positives / False Negatives

Wrong timing can affect results in several ways:

| Misalignment | Potential consequence | How to verify |
|---|---|---|
| Source checker before generated source | Misses generated methods/calls | Compare against source generation outputs |
| Type-aware checker missing classpath | Fails to resolve APIs, overloads, overrides | Check unresolved symbols/diagnostics |
| Bytecode checker before compile | Missing input or uses stale classes | Check compile task and timestamps/artifact provenance |
| Analyzer reads stale JAR version | Reports fixed bugs or misses new ones | Compare dependency locks/digests |
| Source checker inspects only test or main | Misses the other scope | Record explicit source sets |
| Compiler checker disabled by build flags | Missing expected warnings | Check compiler options and tool execution |
| Generated code broadly excluded | Misses runtime issues in generated classes | Review exclusions by rule kind |
| Taint tool lacks JDBC summary | Misses source-to-sink | Verify API/source/sink models |
| Bytecode lacks line debug metadata | Findings hard to map back to source | Check compilation debug flags |
| Rule runs on code failing type-check | May increase false positives from unknown types | Check whether rule requires semantic resolution |

Do not assume **all false warnings** stem from running early, or **all missed bugs** stem from running late. Accuracy also depends on CFG, path sensitivity, heap abstraction, call graphs, and API summaries.

## 17. Security Case: Cross-Module Source-to-Sink

Suppose an application has this structure:

~~~text
web/
    Controller.handle(requestName)

service/
    NameService.normalize(rawName)

persistence/
    UserRepository.query(name)

JDBC library/
    Statement.executeQuery(sql)
~~~

Illustrative code:

~~~java
// In the web layer, requestName is assumed to be HTTP input.
void handle(Connection db, String requestName) throws SQLException {
    service.search(db, requestName);
}

// In the service layer:
void search(Connection db, String rawName) throws SQLException {
    if (rawName != null) {
        repository.query(db, rawName.trim());
    }
}

// In the persistence layer:
void query(Connection db, String name) throws SQLException {
    String sql =
        "SELECT id FROM users WHERE name = '" + name + "'";
    try (Statement st = db.createStatement()) {
        st.executeQuery(sql);
    }
}
~~~

These are **three illustrative snippets from different layers**, not a single standalone compilable file. A security analyzer needs:

1. Source model: the request parameter is actually externally controlled;
2. Cross-module call graph: web→service→persistence;
3. Data flow: actual/formal parameters, `trim()` return, and SQL concatenation;
4. Sink model: `Statement.executeQuery(String)` with the SQL text argument;
5. Appropriate API/heap summaries, if applicable;
6. A feasible CFG path.

### 17.1. Pre-compile or post-compile for this case?

**Cannot be decided merely from the label “taint analysis”.**

- A source-based engine with full compiler symbols, method bodies, and models can run on source **without needing bytecode for each main class**.
- A bytecode-based engine may need `.class` files from all modules and dependency JARs post-compile.
- A hybrid engine may use bytecode to build the call graph and source locations to present the trace.

Choose timing by reading the **engine's input contract**. If the engine analyzes only the `web` module, it can miss the `persistence` sink even post-compile. If it analyzes only `persistence` without knowing the HTTP source, it can miss the origin path as well.

### 17.2. Fixing properly versus hiding findings

For **SQL values**, use a prepared statement:

~~~java
void query(Connection db, String name) throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement ps = db.prepareStatement(sql)) {
        ps.setString(1, name);
        ps.executeQuery();
    }
}
~~~

Binding separates **data values** from SQL syntax at the placeholder position. If the rule still flags raw SQL injection after this change, check the sink model or another genuinely dangerous path—do not suppress the entire rule.

## 18. Source Compilation and Bytecode Analysis May Not Be 1–1

A single source construct can be transformed by the compiler into multiple instructions:

- `try-with-resources` expands into cleanup/exception-handling paths;
- `switch` becomes lookup/table switches or equivalent forms;
- Lambdas/method references compile into `invokedynamic`-related mechanisms;
- String concatenation produces bytecode depending on language/runtime/compiler;
- Generic types undergo erasure and may introduce bridge methods;
- Inner/nested classes emit extra class files and metadata;
- Annotation processing generates methods/classes absent from the original source.

Therefore, two checkers testing “resource leak” at the AST and bytecode levels may see **different representations**. Neither checker is necessarily wrong solely because warning/trace locations differ; compare the **property, modeled program, and execution paths**.

### 18.1. Debug info and source mapping

`javac -g` can emit extra debug information so bytecode/`javap` analysis aids code mapping. Never assume every production class retains local variable names or full source mappings.

When a report has only class/method descriptors, keep the bytecode location or exact mapping metadata. Do not fabricate line numbers to make a trace look verified.

## 19. Collecting Reports: Where to Run, Where to Aggregate?

A pipeline can let source scanners and the compiler run independently **once their inputs are ready**. Yet report aggregation must wait until **both analyses have finished or reported an inability to run**.

~~~mermaid
flowchart TD
    S["Source scan"] --> A["Source report + execution status"]
    C["Compile"] --> B["Bytecode scan"]
    B --> D["Bytecode report + execution status"]
    A --> N["Normalize findings"]
    D --> N
    N --> G["Policy / baseline / suppression / gate"]
    G --> R["CI outcome + scope manifest"]
~~~

Fields that should be recorded:

- Tool name/version and rule/config versions;
- Input type: `source/AST`, `compiler integration`, `class/JAR`;
- Modules/source sets/classes actually scanned;
- Commit/build artifact and JDK/compiler target;
- Scanner status: completed, failed, skipped, timeout, partial;
- Finding identity/rule/severity/location/trace;
- Baseline/suppression/waiver policy and reference milestone;
- Parts not checked;
- Gate outcome and reason.

A structured report like SARIF can support exchanging findings across systems if the tool outputs it, yet **SARIF does not by itself prove results are correct or complete**. When merging scanners, avoid duplicating or mis-merging distinct findings.

## 20. Run Early for Feedback, Run Late for Artifact Verification

A sound strategy often splits into two layers:

**Fast feedback layer:**

- Source formatting/AST rules in IDE or pre-commit;
- Compiler diagnostics during local developer builds;
- Filtering issues easy to fix immediately;
- Never claiming full-project coverage when scanning only edited files.

**More complete verification layer:**

- Build/compile using the exact toolchain and dependencies;
- Bytecode/JAR analysis once corresponding outputs are ready;
- Interprocedural rules or security scanning requiring broad artifacts;
- Report aggregation, baseline comparison, and quality gate;
- Recording incomplete status if inputs are missing or timeouts occur.

**Running source scanners early and bytecode scanners late does not mean they must emit the same set of findings.** They normally verify different properties and must be evaluated against their respective input contracts.

## 21. A Timing-Selection Workflow by Question Order

Instead of immediately asking “which phase should tool X run in?”, answer in this order:

~~~mermaid
flowchart TD
    A["What input does the rule need?"] --> B{"Need target JVM bytecode?"}
    B -->|Yes| C{"Need packaged JAR?"}
    C -->|Yes| D["Run after artifact packaging"]
    C -->|No| E["Run after corresponding compile"]
    B -->|No| F{"Need compiler symbols/types?"}
    F -->|Yes| G["During javac or source check with semantic resolution"]
    F -->|No| H["Can run pre-compile"]
    H --> I{"Need generated source?"}
    G --> I
    I -->|Yes| J["After generation or appropriate compiler round"]
    I -->|No| K["Use defined source tree"]
    D --> L["Verify artifact, tool execution, and report"]
    E --> L
    J --> L
    K --> L
~~~

This workflow answers the **earliest feasible timing by input**, without dictating every build dependency. For example, a source scanner that does not need `.class` files may still need outputs from `generateApiClients`. Thus it runs **after source generation, though potentially before `compileJava`**.

### 21.1. Practical checklist before configuring tasks

1. Does the tool read `.java`, AST, compiler state, `.class`, or JAR?
2. To what extent does it need a complete classpath/module path or source path?
3. Does it need compiled generated code?
4. Is the source set `main`, `test`, or both?
5. Does it run per module or require a cross-module call graph?
6. Does the analyzer support the current Java/JVM target version?
7. Which commit, source revision, or artifact is the report bound to?
8. What does the tool return on compilation failure, missing dependencies, or timeout?
9. Does CI policy accept partial results?
10. Which outputs must the gate read to reach a transparent conclusion?

### 21.2. A scenario that changes the decision

When a rule initially checks only naming conventions, a pre-compile scan suffices. Later the team adds a rule detecting dangerous overload calls, which needs type resolution. It is the same source-based engine, yet the **input contract has changed**: adequate symbols/classpath must be supplied, or it must run in a phase where that information is available.

Therefore, do not hard-rule “the entire scanner must run pre-compile” solely because some of its rules read source.

## 22. A CI Report Sample Showing Full Completeness

An illustrative record:

~~~yaml
static_analysis:
  commit: "<actual-commit>"
  jdk: "<actual-jdk>"
  build_artifact: "<actual-artifact-id>"
  scans:
    - name: "source-rules"
      input_kind: "java-source-and-ast"
      scope: "main-source-set"
      dependencies_ready: true
      status: "COMPLETED"
      findings: 4
    - name: "compiler-diagnostics"
      input_kind: "javac-frontend"
      status: "COMPLETED"
      findings: 2
    - name: "bytecode-rules"
      input_kind: "jvm-class-files"
      scope: "main-compiled-classes"
      required_dependency: "compileJava"
      status: "COMPLETED"
      findings: 1
  coverage:
    excluded_modules: []
    unscanned_source_sets: ["test"]
  gate:
    status: "FAIL"
    reason: "New finding exceeds project policy"
  proof_of_total_safety: false
~~~

This uses **hypothetical schema and numbers**, not an official format of a specific scanner or Gradle/Maven plugin. Its goal is to show **each step has its own status** and avoid turning “task did not run” into “0 findings”.

If `compileJava` fails, the bytecode scan entry must switch to a status like `BLOCKED_MISSING_INPUT` rather than silently filling in `findings: 0` and `status: COMPLETED`.

### 22.1. Distinguishing four conclusions

| Conclusion | What it actually signifies |
|---|---|
| **COMPILE PASS** | The compiler finished and emitted outputs per configuration |
| **ANALYSIS COMPLETE** | The analyzer processed the declared input scope |
| **QUALITY GATE PASS** | Findings satisfy threshold/exception policies |
| **PROPERTY PROVEN SAFE** | There is a sound proof for a specific property and assumptions |

These four states do not substitute for one another. For instance, `javac` can compile code containing SQL injection, a scanner can find it, and the quality gate can PASS if the baseline already holds that finding. **None of these steps by themselves proves the query is unexploitable**.

## 23. Troubleshooting Scenarios

### Scenario A — SpotBugs report does not appear

**Observation:** source checks produce results, but the bytecode task sees no `.class` files.

**Investigation:** was the compile task invoked, is the target output directory right, is the source set right, was the tool skipped, are task dependencies properly declared?

**Principled fix:** ensure the scanner receives **fresh, complete class files**; if compile fails, report `NOT_RUN` or `BLOCKED`, do not emit a fake empty report.

### Scenario B — Source checker reports many unresolved symbols

**Observation:** method names and imports fail to resolve; false warnings jump after splitting modules.

**Investigation:** classpath/module path, project references, generated declarations, language level, and build tool integration.

**Fix:** provide proper semantic inputs or move the checker to a stage with compiler symbols. Do not suppress all warnings merely because input setup is wrong.

### Scenario C — Processor-generated source is not checked

**Observation:** production artifact contains auto-generated classes, while the source checker scans only `src/main/java`.

**Investigation:** is source generated in a separate task or annotation processor rounds? Does the source scanner support generated directories/rounds? Does policy require scanning generated code?

**Fix:** if policy requires scanning generated source, wire the right generation stage; if requiring runtime bytecode checks, consider post-compile scanning of generated classes; document intentional exclusions.

### Scenario D — Finding points to stale code

**Observation:** code was fixed yet the old warning persists with shifted line numbers.

**Investigation:** source/JAR version, compiled classes from build cache, duplicate outputs, scanner input path, report artifacts, and VCS revision.

**Fix:** reproduce with a proper build, fix task wiring/caching, and bind reports to the artifact being deployed. **Do not jump to calling the scanner a false positive** when it may accurately be analyzing stale bytecode.

### Scenario E — 0 findings after a compilation error

**Observation:** Java compilation fails, bytecode check does not run, quality gate displays 0 findings.

**Investigation:** does the pipeline treat `SKIPPED` as success? Does the scanner task track execution status? Does `continue-on-error` mask compile failures?

**Fix:** separate build errors from analysis results and block or mark incomplete per policy. Zero findings when a scan never ran cannot be cited as safety evidence.

### Scenario F — Source report and bytecode report differ

**Observation:** one tool says a method with `try-with-resources` is safe; another reports a potential resource leak.

**Investigation:** are they checking the same resource lifecycle property, using the same bytecode/version, modeling exceptional returns and close operations, and using full library contracts?

**Fix:** compare **semantics and evidence**. Do not assume post-compile is more accurate just because it runs later; nor assume the source analyzer is wrong because Java source differs from JVM representation.

## 24. Testing Pipelines with *Negative* and *Positive* Cases

A reliable way to test execution order is using test fixtures with clear expectations:

| Test case | What to prove | Expected outcome |
|---|---|---|
| Source style issue in `.java` | Source scanner is invoked and sees fresh source | Style finding emitted |
| Bytecode-detectable bug in main code | Fresh `.class` files are supplied to scanner | Corresponding finding if rule supported |
| Bug fixed after initial compile | Scanner does not use stale class files | Old finding disappears after proper build |
| Compile fails after source change | Pipeline does not use old bytecode as new result | Bytecode scan BLOCKED/INCOMPLETE |
| Generated source contains target pattern | Source generation ordering is right | Rule sees generated source if policy requires |
| Type-aware rule uses dependency method | Classpath/symbol resolution is complete | No spurious unresolved symbols |
| Test source contains bug | Test scanner receives test classes | Finding emitted if test scan enabled |
| Cross-module taint | Source/sink/call data flow is covered | Potential trace if engine config supports it |
| Tool timeout | Pipeline does not treat 0 results as 0 errors | UNKNOWN/PARTIAL recorded |
| Finding exists in baseline | Gate distinguishes existing vs new | Not miscounted as a new finding |

**Not every test fixture will be flagged by every tool.** Write tests based on the specific tool's rules and versions, and keep expectations accurate to the properties the analyzer claims to support.

### 24.1. Evaluating false positives/false negatives

Finding counts are meaningful only against labeled tests:

- **False positive:** tool warns when the property is not violated in the fixture.
- **False negative:** tool misses a violation the rule is expected to detect within test scope.
- **Missing-input failure:** scanner did not run or read the wrong artifact; this is a pipeline failure, not a rule result.
- **Unknown:** analyzer lacked information or exhausted budget; not a confirmed negative finding.

Sometimes two tools have different policies for **prioritizing may-warnings**. Check whether they share property definitions, assumptions, and classpaths before comparing precision.

## 25. Practice Exercises

### Exercise 1 — Source style rule

A checker needs only spacing around operators in `.java`. Must it compile to `.class` first? What is the minimal input?

### Exercise 2 — Type-aware checker

A rule wants to distinguish `java.sql.Statement.executeQuery(String)` from a custom `executeQuery` method written by the team.

**Question:** Why are source tokens insufficient? Can it run before the compiler?

### Exercise 3 — SpotBugs before compile

CI runs a bytecode checker before `compileJava` and reports no classes.

**Question:** Should it record `0 findings / PASS`? What ordering fix is needed?

### Exercise 4 — Generated source

Task `generateClient` emits `GeneratedApi.java`, but the source analyzer runs before the generator.

**Question:** If policy requires scanning generated source, what dependency/order change is needed?

### Exercise 5 — Annotation processor

An annotation processor generates `AdapterImpl` during `javac` processing. Before `compileJava`, this file does not exist.

**Question:** Why cannot a pre-compile source scanner be assumed to scan it? What are the options?

### Exercise 6 — Compiler diagnostics

You need to enable `javac` warnings for raw/unchecked types.

**Question:** Is this pre-, during-, or post-compilation? Why?

### Exercise 7 — Main vs tests

The bytecode scanner receives `build/classes/java/main` but not `build/classes/java/test`.

**Question:** What kinds of findings are missed? Which compile dependency is needed for test scanning?

### Exercise 8 — Maven phase

A plugin needs the complete JAR artifact, yet is bound to `validate`.

**Question:** Why is the input not ready? What later milestone is needed?

### Exercise 9 — Stale bytecode

A developer fixes a nullness bug in source, yet the scanner still scans a JAR built from an older commit.

**Question:** Can the warning be dismissed as an analyzer false positive? What must be checked?

### Exercise 10 — Build cache

A compiler task gets a cache hit, and the artifact digest matches current sources/dependencies and compiler options.

**Question:** Is a clean build mandatory for valid results? Which condition matters more?

### Exercise 11 — Cross-module taint

HTTP input is read in `web`, and the JDBC sink is in `persistence`. The analyzer scans only `web`.

**Question:** Is running the analyzer post-compile by itself enough to detect SQL injection? Which models/scope are required?

### Exercise 12 — Source vs bytecode annotations

A nullness annotation has `SOURCE` retention, while the scanner reads only `.class`.

**Question:** Can the scanner be expected to see that annotation? What are possible fixes?

### Exercise 13 — Quality gate

The pipeline reports `COMPILE PASS`, `SOURCE ANALYSIS COMPLETE`, `BYTECODE ANALYSIS SKIPPED`, yet `QUALITY GATE PASS`.

**Question:** Can this be called complete verification? What status should be recorded?

### Exercise 14 — Missing source mapping

A bytecode report has only class, method descriptor, and instruction offset, with no line numbers.

**Question:** Can you write in an exact source line yourself to conclude? What must be verified?

### Exercise 15 — Choosing a strategy

The project requires fast style detection while typing, compiler warnings during builds, and accurate bytecode scanning post-compile.

**Question:** Design the three corresponding steps, stating primary inputs and outputs.

### Exercise 16 — Baseline and skipped scanner

CI has a baseline of 80 findings. On a new run, the bytecode analyzer times out and the system reports “0 new findings”.

**Question:** Can you conclude the code introduced no new defects? What status belongs in the report?

### Exercise 17 — Rule lacking sufficient evidence

A pre-compile source checker reports `MAYBE_NULL` because dependency signatures are unresolved; a post-compile bytecode checker reports nothing.

**Question:** Which tool is definitely right? What must be compared?

### Exercise 18 — Deployed artifact

A project compiles classes, then a plugin transforms bytecode or packages/shades a JAR.

**Question:** To analyze the exact artifact that will be deployed, what input and timing should you choose? When is scanning `classes` still useful?

## 26. Suggested Solutions

**Exercise 1.** No. Source tokens/AST suffice for a style rule. Verify the parser supports the syntax and input source files are present.

**Exercise 2.** Symbol/receiver-type/overload resolution is required. It can run before `.class` emission if the source analyzer has sufficient type resolution/classpath, or integrate inside the compiler.

**Exercise 3.** No. A scanner missing input must record BLOCKED/NOT_RUN/INCOMPLETE. Post-compile tasks must depend on the appropriate compilation outputs.

**Exercise 4.** The source scan must include the generated directory and depend on completion of `generateClient` if generated files are to be scanned.

**Exercise 5.** Generated sources are created during annotation processing rounds, so they do not exist before compilation. You can use a checker/compiler integration that observes rounds, inspect generated outputs after compilation, or scan generated bytecode.

**Exercise 6.** During compilation; `javac -Xlint` emits compiler diagnostics based on parsing/type-checking and compiler rules.

**Exercise 7.** Any findings in test classes can be missed. Test compilation outputs (typically after `compileTestJava` or `test-compile`) and the corresponding test classpath are required.

**Exercise 8.** `validate` runs before `compile/package`. Bind the goal after the JAR is built, typically after `package` or the milestone matching the actual artifact.

**Exercise 9.** Not yet. The scanner may accurately be reading the old JAR; check commit/digest, task dependencies, output paths, and deployment artifact.

**Exercise 10.** Not mandatory if cache keys and provenance guarantee a matching artifact. Verify inputs/outputs/dependencies/compiler options are exact; a clean build is mainly a check when in doubt.

**Exercise 11.** No. Framework sources, JDBC sinks, actual/formal propagation, cross-module call graphs, dependency/library summaries, and scope covering the relevant modules are all required; post-compile timing does not synthesize these models automatically.

**Exercise 12.** Not by default; SOURCE retention is not preserved as class-file metadata. Analyze source/compiler annotations or supply equivalent external contracts/models.

**Exercise 13.** No. Post-compile scan was skipped; `PASS` reflects only the current pipeline's policy, not completion of all checks. Record INCOMPLETE/BYTECODE_SKIPPED and handle per CI policy.

**Exercise 14.** No. Debug info/source maps or exact instruction mapping are required; never fabricate lines. Retain bytecode locations and require artifact traceability.

**Exercise 15.** IDE/pre-commit source AST/style scan; `javac` with compiler diagnostics at build time; bytecode checker after `compileJava` (or after package if JAR is needed). Each step emits its own findings and status.

**Exercise 16.** No. Timeout is UNKNOWN/PARTIAL; “0 new” is invalid when the scanner did not finish. Baseline matching is meaningful only with complete inputs and scans.

**Exercise 17.** Cannot conclude yet. Compare type resolution, exact caller/callee, source revision, artifact/JDK/classpath, nullness contracts, rule property, call graph, and execution status. One engine may emit a conservative warning while the other misses a path.

**Exercise 18.** To check the post-transformation deployed artifact, analyze the **JAR/class bytes after transformation/packaging** per the tool's input contract. Scanning pre-transformed `classes` remains useful for finding bugs close to source, though it may miss bytecode modified by plugins.

## 27. Checklist Before Bringing Java Static Analysis into CI

1. **Property:** Checking style, AST, compiler diagnostics, nullness, resources, taint, or bytecode behavior?
2. **Inputs:** `.java`, AST, symbols, generated sources, `.class`, test bytecode, or JAR?
3. **Timing:** Are inputs produced before, during, or after compilation?
4. **Dependency graph:** Does the analysis task depend on the right producer task?
5. **Compiler/JDK:** Are the language level and target bytecode supported?
6. **Classpath/module path:** Are signatures and library summaries complete?
7. **Generated code:** Does the tool cover the exact required scope?
8. **Main/test:** Are source sets and entrypoints explicitly selected?
9. **Cross-module:** Are method calls/data flow across projects modeled?
10. **Stale outputs:** Is the report bound to the exact commit/artifact?
11. **Scanner execution:** Completed, skipped, blocked, timed out, or partial?
12. **Warnings:** Are rule IDs, severity, source/bytecode locations, and traces sufficient?
13. **False positives:** Are CFG/path correlations, summaries, and symbol resolution checked?
14. **False negatives:** Are any code regions, JARs, sources, sinks, or classes out of scope?
15. **Baselines/suppressions:** Are they misapplied to new reports?
16. **Gate:** Are compile failures, scan failures, and policy failures separated?
17. **Reproducibility:** Do identical versions/configs/inputs yield equivalent results?
18. **Report wording:** Does it avoid claiming system-wide safety from 0 findings?

## 28. Summary

- **Pre-compile:** suitable when the tool reads source/tokens/AST and all needed sources already exist; many type-aware rules still need symbols/classpath even without target `.class` files.
- **During compile:** suitable for compiler diagnostics, plugins, and checkers relying on type/symbol information or annotation-processing context.
- **Post-compile:** mandatory for analyzers requiring JVM `.class` or JARs. Verify fresh classes and exact artifacts; never use stale outputs.
- **Generated sources** may appear before compile or during annotation processing; scanner ordering must follow the actual code-generation mechanism.
- **Gradle/Maven tasks** must be configured by *inputs and true dependency relationships*, not phase names alone.
- **Main/test modules, dependencies, and classpaths** determine scope, especially for source-to-sink security analysis.
- **Running early** optimizes feedback; **running late** verifies compiled artifacts; **no single stage is best for every rule**.
- **Compile PASS, scan COMPLETE, gate PASS, and SAFE for a property** are distinct conclusions. Missing inputs or timeouts must report incomplete.
- Across **IDE, build, and CI**, store tool versions, input kinds, artifact provenance, exclusions, execution statuses, findings, and policy decisions so reports are auditable.

**Key question:** “To check this property reliably, what exact kind of data does the tool need—and at which point in the build is that data completely produced for the exact program revision under evaluation?”
