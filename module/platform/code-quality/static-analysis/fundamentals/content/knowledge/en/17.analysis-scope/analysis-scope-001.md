# Identifying Sources, Modules, Source Sets, and Artifacts to Inspect

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we learn how to use static analysis of Java source code and bytecode to study control flow, data flow, abstract interpretation, bug detection, and security risks. A tool can build an accurate CFG, run strong taint analysis, and produce clean reports, yet still **miss bugs** if the buggy code **is not within the scanned scope**.

Therefore, the **Analysis Scope** chapter starts with a critical design question: **which sources, modules, source sets, and artifacts actually need to be inspected, with which dependencies and configurations?**

This lesson distinguishes **analysis targets**, **dependency code providing context** (*analysis classpath*), and **actual code shipped into the product** (*deployed artifacts*). We then build a systematic way to inventory and verify scope for Java using Maven, Gradle, IDEs, and CI, avoiding two extremes: missing risky code and scanning duplicates or wrong inputs that generate excessive noisy warnings.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish the dimensions of analysis scope: **repository, module, source set, artifact type, classpath, build configuration, and rules**.
2. Identify production code, tests, integration tests, generated code, configuration resources, and library code that a tool must inspect.
3. Understand the difference between **source-based analysis** and **bytecode-based analysis** (analyzing compiled classes).
4. Build a **scope matrix** for a multi-module Java project and verify exclusions.
5. Recognize issues in Gradle/Maven: non-default source sets, unbuilt modules, missing classpaths, wrong profiles/variants, and stale artifacts.
6. Distinguish **“a dependency is on the classpath”** from **“a dependency is scanned as a target”**.
7. Verify results in IDEs and CI using evidence of what was analyzed, rather than relying only on a `PASS` status or warning count.

## 2. Analysis Scope Is a Multi-Dimensional Set

“Scan project” should not be interpreted as a simple, all-encompassing action. For Java, the actual scope can be represented as a tuple of choices:

~~~text
AnalysisScope = (
  repository_or_workspace,
  selected_modules,
  selected_source_sets,
  source_files_or_compiled_artifacts,
  compiler/build_configuration,
  analysis_classpath,
  rule_profile_and_severity,
  exclusions_and_generated_code_policy,
  runtime_or_entry_point_assumptions
)
~~~

A result is meaningful only when we understand the **actual values** of the choices above.

| Dimension | Question to answer | Example |
| --- | --- | --- |
| **Repository/workspace** | Was the right checkout/commit scanned? | Pull request branch |
| **Module** | Which modules are included in the job? | `api`, `core`, `batch` |
| **Source set** | Which `main`, `test`, `integrationTest` code is present? | `src/main/java`, `src/test/java` |
| **Artifact** | Does the scanner read `.java`, `.class`, or `.jar`? | `build/classes/java/main` |
| **Classpath** | Are enough types and callee bodies available for analysis? | Internal modules and third-party JARs |
| **Build configuration** | Which JDK, annotation processing, and profile/variant? | Java 21, production profile |
| **Exclusions** | Which files are excluded, by default or by configuration? | Generated stubs, legacy folder |
| **Rules** | Which properties are being checked? | Nullness, injection, style |
| **Environment/entry points** | How does the analyzer assume the app is invoked? | REST controller, queue consumer |

For example, a job scanning **all `.java` files in the `core` module** cannot yet be called “whole application” if REST controllers live in `api`, background jobs live in `batch`, or build-generated classes live in another directory.

### 2.1. Two Sets to Distinguish

~~~text
S = set of components actually inspected by the scanner as targets
D = set of dependencies included to resolve types, calls, and inheritance
~~~

`D` can be very large while `S` remains small. A dependency on the classpath can help an analyzer understand signatures and calls, **but it does not necessarily have every rule applied to it as a target**.

Some tools also analyze libraries to build summaries or track taint through callees; that **does not mean** the scanner will emit style, nullness, or security findings for every line of library code. You must check the policy of **each tool and rule**.

## 3. Start from the Running Product

Suppose a system has the following conceptual structure:

~~~text
repository/
  settings.gradle
  build.gradle
  api/
    src/main/java/...
    src/test/java/...
  domain/
    src/main/java/...
    src/test/java/...
  worker/
    src/main/java/...
    src/test/java/...
  build-tools/
    ...
~~~

Suppose `api` receives HTTP requests, `domain` contains business logic, and `worker` processes queue messages. A scanner that only inspects `api` may miss bugs in `worker` or in `domain` methods called only by the worker.

To identify the right targets, look from the **actual runtime surface**:

- Which components are deployed in production?
- Which JARs, images, or packages are produced?
- Which modules contain entry points: web controllers, CLI, scheduled jobs, listeners, queue consumers, plugins?
- Which modules are internal libraries called by those entry points?
- Is there generated code, annotation processors, or code in custom source sets?
- Are there different artifact versions or deployment profiles?

**Do not infer scope simply by counting folders.** A directory may just be examples or build tooling; a small module may contain the most critical sensitive data processing.

### 3.1. Deciding Scope by Rule Objective

| Objective | Targets to consider |
| --- | --- |
| Runtime bugs in production code | Production modules, call paths, and actually executed artifacts |
| Unit test quality | Test source sets and appropriate test fixtures |
| Interprocedural SQL injection / SSRF | Entry points, services, repositories, dependency summaries, and call graph |
| Resource leaks | Resource open/close paths in main, worker, and libraries |
| Module architecture violations | All modules and relevant dependency edges |
| Bugs in generated code | Generated classes/sources if present at runtime or affecting logic |
| Checking vulnerable dependencies | Usually requires a separate dependency/SBOM inventory, **distinct** from source-level static analysis |

A source scanning tool **is not automatically** a CVE checker for dependencies. Conversely, dependency scanning **does not prove** that the application's Java logic has no bugs.

## 4. What Is a Module in a Java Build?

The word **module** has several meanings:

1. **Gradle project/subproject**: a unit with its own build tasks and dependencies.
2. **Maven module**: a member of a reactor, usually declared in a parent `pom.xml`.
3. **Java Platform Module System (JPMS)**: a module declared with `module-info.java`, having `requires`, `exports`, and runtime characteristics.
4. **Business module**: an architectural boundary, not necessarily matching Maven/Gradle 1:1.

To avoid confusion, reports should state **which kind of module** is being inspected. A tool accepting a “module” parameter may only understand Maven reactor modules or Gradle projects, rather than directly understanding JPMS.

### 4.1. Sample Module Inventory

| Build module | Role | Deployed? | Priority for production scan | Why? |
| --- | --- | --- | --- | --- |
| `api` | REST controllers and HTTP validation | Yes | Yes | Entry point receiving external data |
| `domain` | Business logic | Indirectly via apps | Yes | Contains invariants and state handling |
| `worker` | Queue/scheduled jobs | Yes | Yes | Non-HTTP entry point |
| `test-support` | Test helpers | Not directly | Depends on rule | May be needed to analyze tests |
| `build-tools` | Build plugins/scripts | Not production runtime | Separate policy | Can affect supply chain/build |

This is an **example matrix**, not output taken from a real repository. A project may have many more modules or package everything into a single module.

## 5. Source Sets: Source Collections Built Differently

A **source set** is how a build system groups sources and resources for compilation and testing. In the Gradle Java plugin, two common source sets are:

~~~text
src/main/java         -> production Java code
src/main/resources    -> production resources
src/test/java         -> test Java code
src/test/resources    -> test resources
~~~

Other source sets such as `integrationTest`, `functionalTest`, or `testFixtures` may exist, but **not every project has them preconfigured**. When added, their paths, classpaths, and compile/test tasks depend on the build configuration.

### 5.1. Do Not Merge All Source Sets into One Blind Scope

For a rule detecting null dereferences in production code, scanning only `test` can create the impression of many findings while **missing bugs in `main`**.

Conversely, rules about unit test quality must include test source sets; if a scanner only reads `main`, then “0 test issues” says nothing about test code.

**Main and test also have different classpaths.** `test` usually depends on `main` and test dependencies; a scanner using only the `main` compile classpath may fail to resolve JUnit, Mockito, or test helpers.

### 5.2. Example of Java Code Appearing Only in Tests

~~~java
class CheckoutServiceTest {
    @org.junit.jupiter.api.Test
    void parsesDiscount() {
        String value = null;
        // Intentional bug example: exists only in the test source set.
        int length = value.length();
    }
}
~~~

If a tool only scans `src/main/java`, it is **not responsible** for detecting the test bug above. However, the report must explicitly state that the `test` source set is **out of scope**, rather than claiming the entire repository has no null dereferences.

The example requires the JUnit Jupiter dependency to compile; it is intended solely to illustrate **scope**, not recommended unit testing practice.

## 6. Gradle: Identifying Source Sets and Artifacts

For Gradle using the Java plugin, common tasks per project include `compileJava`, `classes`, `compileTestJava`, `testClasses`, `test`, and `jar`, if the corresponding plugin is applied.

A project may have an illustrative configuration:

~~~groovy
plugins {
    id 'java'
}

sourceSets {
    main {
        java {
            srcDirs = ['src/main/java']
        }
    }
    test {
        java {
            srcDirs = ['src/test/java']
        }
    }
}
~~~

This is **illustrative Groovy DSL**, not an assertion about a given project's configuration. A build may use Kotlin DSL, have multiple source directories, mix Java/Kotlin, or perform code generation.

### 6.1. Custom Source Sets Must Be Declared and Verified

Example configuration of an `integrationTest` source set (abbreviated):

~~~groovy
plugins {
    id 'java'
}

sourceSets {
    integrationTest {
        java.srcDir 'src/integrationTest/java'
        resources.srcDir 'src/integrationTest/resources'
        compileClasspath += sourceSets.main.output
        runtimeClasspath += output + compileClasspath
    }
}

configurations {
    integrationTestImplementation.extendsFrom testImplementation
    integrationTestRuntimeOnly.extendsFrom testRuntimeOnly
}
~~~

This is only a **configuration skeleton** for source paths and dependencies. Creating the task to run integration tests and ensuring proper wiring with the Gradle version/plugins in use requires additional configuration. Do not assume that merely declaring `sourceSets.integrationTest` causes every scanner to automatically scan it.

An analyzer using a Gradle plugin may select source sets based on that plugin's integration; a standalone scanner may need explicit **source directories and classpaths** for this source set.

### 6.2. Questions to Answer for Gradle

- Which projects are included in the build by `settings.gradle(.kts)`?
- Which projects apply Java, Kotlin JVM, Android, or other plugins?
- Which source sets are defined, including directories and generated sources?
- Which tasks produce compiled classes for each source set?
- Does the scanner get input artifacts from the Gradle task graph or from hardcoded paths?
- Are there `-x`, `onlyIf`, `enabled=false`, incremental cache, or other settings causing part of the build not to run?
- Does the build scan use the right JDK/toolchain and target release?

**Note for learners/workers:** The configuration snippets and illustrative commands below are for learning purposes, **not a requirement to run builds when authoring this lesson**.

## 7. Maven: Modules, Source Roots, and Test Source Roots

Maven has common conventions:

~~~text
src/main/java
src/main/resources
src/test/java
src/test/resources
target/classes
target/test-classes
target/<artifact-id>-<version>.jar
~~~

However, `pom.xml` can override source directories and plugins can add generated sources. Projects using custom plugins, code generation, or special packaging may not strictly follow default paths.

### 7.1. Parent POM and Reactor Modules

~~~xml
<project>
    <!-- This is an illustrative XML snippet; a real POM has additional metadata. -->
    <modules>
        <module>api</module>
        <module>domain</module>
        <module>worker</module>
    </modules>
</project>
~~~

Modules listed in the parent can participate in the Maven reactor, but invoking Maven with `-pl` may build only **the selected subset of modules**. A scan report saying “Maven completed” does not prove that modules excluded by `-pl` were analyzed.

### 7.2. Source Roots Are Not Identical to Directories Containing `.java` Files

A code-generation plugin can register `target/generated-sources/...` as a **compile source root**. If a scanner obtains its source list from the Maven project model, it can recognize this; if it only globs `src/**/*.java`, it may miss it.

When using Maven, verify:

- Actual `compileSourceRoots` and `testCompileSourceRoots` (not just by looking at folder structure).
- Annotation/protobuf/OpenAPI/gRPC plugins and the lifecycle phases in which they execute.
- Active profiles, `-pl`/`-am`, or other module selection flags.
- Artifacts created by packaging plugins, test-jars, or shaded/boot JARs.
- That the data used by the scanner matches **the actual source roots and outputs after project configuration**.

## 8. Source Code and Bytecode: Different Analysis Targets

There are two common families of approaches:

### 8.1. Source-Based Analyzer

The tool reads `.java` files, ASTs, type symbols, and may construct a CFG/IR from source. It can report:

- Formatting/style and naming.
- Checks based on syntax and control structure.
- Certain nullness, data-flow, or taint rules if types and dependencies are sufficiently resolved.
- Lines of code directly maintained by developers.

What needs checking is whether it supports the JDK source level, annotation processing, generated sources, and the right source root paths.

### 8.2. Bytecode-Based Analyzer

The tool reads `.class` files or certain forms of `.jar` files, then reasons from compiled bytecode. It can see components that **have no `.java` files**, but also has limitations:

- Source comments/formatting information are no longer fully preserved.
- Local variable names and line locations may be missing if debug metadata was not generated.
- Lambdas, compiler-generated bridge methods, synthetic methods, records, or switch statements have bytecode representations that differ from source.
- Some constructs are transformed by the compiler/plugins before the scanner reads them.

For example:

~~~java
static int safeAfterAssignment() {
    int divisor = 0;
    divisor = 5;
    return 100 / divisor;
}
~~~

At the source level, an analyzer may read both assignments. At the bytecode level, the compiler may keep, eliminate, or optimize parts depending on configuration and semantics; the key point is to **analyze the actual artifact being run or the one appropriate for the inspection question**, rather than blindly comparing line numbers between source and bytecode.

### 8.3. Do Not Assume Scanning Source Equals Scanning JARs

Some issues exist only in the packaged artifact, such as missing classes in a package, dependency version differences, or instrumented bytecode. Conversely, many style/source-level rules cannot run fully on compiled classes.

Therefore, **multiple kinds of tools** may be needed: source static analysis, bytecode analysis, dependency analysis, and post-packaging artifact inspection. Each has its own **scope and questions**.

## 9. The Inspected Artifact Must Be the Right Artifact

In Java, a product can be packaged as:

- `.class` files in a build directory.
- **Regular JAR** containing a module's classes and resources.
- **Executable/fat/uber JAR** containing or nesting dependencies.
- **WAR** for servlet environments.
- **JMOD** or a custom runtime image.
- Container image with app JARs and runtime.
- Dynamically loaded plugin JARs.

One bytecode scanner may only read `build/classes/java/main`; another may read JARs directly; another tool may not support **nested JARs** inside an executable package.

### 9.1. “Scanning a JAR” Does Not Necessarily Scan All Dependencies Inside It

For example, an executable JAR with the conceptual structure:

~~~text
application.jar
  application classes/...
  nested libraries/...
  resources/...
~~~

If an analyzer only opens `.class` files at the outer layer, it may **not automatically scan** the nested libraries inside, nor build a complete call graph through them.

If dependency code needs to be analyzed, verify that the scanner knows the **actual JAR paths** and supports the framework's packaging structure. Do not put a JAR filename into configuration and assume every class at every nesting layer is read.

### 9.2. Multi-Release JARs and Bytecode Versions

A JAR can contain runtime-versioned classes (a multi-release JAR), such as version-specific entries under `META-INF/versions`. Analysis based on one JDK version or selecting only base classes can differ from runtime behavior on another JDK.

When scope includes a multi-release JAR, determine:

- Whether the artifact is actually declared as multi-release.
- What the target runtime Java version is.
- Whether the analyzer selects classes by version or scans all variants.
- Whether the report records the relevant runtime configuration.

In addition, an analyzer that does not support a newer class file format may skip classes or fail. You must inspect **warning logs and analyzed class counts**, not only job status.

## 10. Classpath: Type-Resolution Context Is Different from Scan Targets

For Java analysis, the classpath/module path is typically used to determine:

- Receiver types and invoked methods.
- Inheritance hierarchy and overloading/overriding.
- Which classes can be instantiated and dynamic dispatch targets.
- Annotations/contracts on dependencies.
- Callees to follow during interprocedural analysis.

Some bytecode analyzers also use the classpath to locate library code and build summaries. However, **being on the classpath does not mean a file will receive findings for every rule**.

### 10.1. Example of a Missing Dependency

~~~java
interface PriceApi {
    int calculateTotal(int amount);
}

static int finalPrice(PriceApi api, int amount) {
    return api.calculateTotal(amount);
}
~~~

If the implementation resides in an unresolved JAR, the analyzer may see only the interface, without knowing branch conditions, side effects, exceptions, or the concrete computation of `calculateTotal`.

A tool may:

- Use contracts/annotations if already available.
- Use a conservative unknown summary.
- Limit analysis at the call site.
- Report an error or incomplete-classpath warning.

Each approach provides a different level of assurance. **A zero-warning result** in a call graph with missing targets does not prove the implementation code is bug-free.

### 10.2. Types of Dependencies to Check

| Group | Example | Question |
| --- | --- | --- |
| Production compile | Libraries imported by main code | Sufficient to resolve types? |
| Production runtime | Drivers, runtime implementations | Are dynamic targets present? |
| Test compile/runtime | JUnit, Mockito, test helpers | Does the test scan have enough classpath? |
| Annotation processor | Processors generating classes/sources | Has generated code been created and scanned? |
| Plugin/reflective | Dynamically loaded modules or proxies | Are external models/entry-point configs needed? |
| JDK modules | Java SE classes for the runtime | Are JDK and module path right? |

In particular, **compile dependencies** and **runtime dependencies** do not necessarily match. If an implementation exists only at runtime, interprocedural analysis may not see it when using only the compile classpath.

## 11. Generated Code and Annotation Processing

Generated code can come from:

- Annotation processors and mapper generators.
- Lombok or class-structure transformation tools.
- OpenAPI clients, protobuf/gRPC.
- Schema/codegen build steps.
- Frameworks creating proxies or runtime bytecode.

You must distinguish:

1. **Generated source with files on disk**: can be scanned as source if the tool supports it.
2. **Generated bytecode after compilation**: may appear only in `.class` files.
3. **Runtime-generated code**: may not exist during static scanning.
4. **Generated files solely for tests**: not runtime targets, though they affect test rules.

### 11.1. Should Generated Code Be Scanned or Excluded?

There is no single universal answer.

**Consider scanning** if generated code is present in the deployed artifact, handles sensitive data, or may contain bugs from misconfigured templates/codegen.

**Consider excluding from certain style rules** if files are automatically regenerated, hard to edit by hand, and warnings are not actionable. However, if you exclude generated code from **all taint analysis**, the tool may lose data-flow paths passing through generated classes.

A good solution usually distinguishes:

- **Is it included in the graph/data-flow/call graph?**
- **Are style findings emitted on lines of generated source?**
- **Is it used as a summary/callee for reasoning?**

Do not use a broad directory exclusion command assuming it only silences formatting warnings.

### 11.2. Annotation Processors Are a Build Step That Must Be Synchronized

If a scanner runs **before** code generation/compilation while expecting generated classes, results may miss targets. If a scanner uses stale outputs from a previous build, there is a risk of analyzing artifacts that **do not correspond to the current commit**.

Build/CI documentation should explicitly specify the dependency ordering of steps: code generation, compilation, verification, packaging, and scanning according to the tool's needs.

## 12. Test Source Sets and Integration Tests: Intentional Scope

Test code is not always deployed, yet it can:

- Contain test quality defects, ineffective assertions, or resource leaks.
- Execute real SQL/filesystem/network operations in integration tests.
- Call production code in ways not directly called by main code.
- Contain accidentally committed secrets/test credentials.
- Provide fixtures or annotations for the analyzer to understand test behavior.

### 12.1. Three Common Policy Options

| Policy | When reasonable | What must not be concluded |
| --- | --- | --- |
| Scan `main` only | Goal is production logic bugs with a limited budget | Must not claim test code was checked |
| Scan `main + test` | Want to check test quality and test code security | Must not confuse test rule results with production coverage |
| Scan integration/functional sources too | Custom source sets actually exist and are used | Must not assume they belong to `test` by default |

If only some modules have integration tests, the scope matrix should record which modules have them and which do not, rather than assuming a uniform source set without checking.

## 13. Full Analysis vs. Changed-Code Analysis

A pipeline may run:

- **Full scan**: all configured targets.
- **Incremental scan**: only changed files/classes or affected dependent components needing re-analysis.
- **Diff-focused reporting**: the scanner may scan broader code but display findings only on new lines/changes.
- **Baseline/suppression**: hides findings that have already been accepted or suppressed.

Do not conflate these four concepts into “scanned enough.”

### 13.1. Example of the Mistake of Viewing Only the Diff

Suppose a PR only changes `UserController`, while a method in `PaymentWorker` already had a vulnerability. If the dashboard only shows findings on **changed lines**, `0 new issues` does not mean the repository has no bugs.

Conversely, an **incremental analyzer with accurate caches/summaries** can still account for interprocedural impacts of a change; you should verify that mechanism rather than assuming every incremental scan is wrong.

### 13.2. Checking Caches and Stale Artifacts

If a scanner reads `build/classes` from a cache, ensure the output corresponds accurately to:

- The commit under inspection.
- The JDK/toolchain.
- Build flags/profile.
- Dependency versions.
- Annotation processors and generated code.
- Compiler and rule configuration.

A “scan completed” report on **stale artifacts** may be completely valid as far as scanner execution goes, yet **target the wrong code**.

## 14. Build a Scope Matrix Before Configuring the Scanner

Suppose a project has three production modules and one custom `integrationTest` source set:

| Component | Main source | Main bytecode | Test source | Integration test | Dependency context |
| --- | --- | --- | --- | --- | --- |
| `api` | Yes | Yes | Yes | Yes if configured | Web/JDK/domain |
| `domain` | Yes | Yes | Yes | None | JDK, business libraries |
| `worker` | Yes | Yes | Yes | Yes if configured | Queue/JDK/domain |
| `test-support` | Not a production target | Depends | Yes | Depends | Test libraries |

Two important columns should be added in a real sheet:

- **Tool/rules used**: e.g., source scanner for style, bytecode scanner for bugs, taint scanner for security.
- **Evidence**: actual source/artifact paths and scanner logs confirming files/classes were read.

Do not fill in “Yes” for integration tests merely because you see a `src/integrationTest` directory; that source set might **not be registered** or might be excluded from tasks.

### 14.1. Decision Flowchart

~~~mermaid
flowchart TD
    A["Identify product and properties to check"]
    B["List deployed modules and entry points"]
    C["List source sets and post-build artifacts"]
    D{"Does scanner read source or bytecode?"}
    E["Source: source roots, language level, generated code"]
    F["Bytecode: class directories/JARs, JDK target"]
    G["Add classpath, dependency models, and call targets"]
    H["Apply rules/exclusions matching scope"]
    I["Read logs: actual modules/files/classes analyzed"]
    J{"Is scope complete and aligned with goal?"}
    K["Clearly report scope and limitations"]
    L["Fix task/config/artifact and re-verify"]
    A --> B --> C --> D
    D -->|Source| E
    D -->|Bytecode| F
    E --> G
    F --> G
    G --> H --> I --> J
    J -->|Yes| K
    J -->|No| L --> I
~~~

The diagram illustrates the **scope verification sequence**; it does not assert that every tool shares the same input form or tasks.

## 15. Gradle/Maven Configuration Check Workflow (Illustrative)

The following commands are **operational suggestions for learners working on real projects**, not commands that were run or required to be run while authoring this lesson.

### 15.1. Checking Gradle

~~~bash
# Illustrative commands on Unix/macOS with Gradle Wrapper:
./gradlew projects
./gradlew :api:tasks --all
./gradlew :api:classes
./gradlew :api:testClasses
~~~

Meaning:

1. `projects` helps identify the list of projects included by Gradle.
2. `:api:tasks --all` shows the project's tasks, helping identify tasks related to source sets and scanners.
3. `classes` and `testClasses` can produce the required compiled outputs if the Java plugin is applied.
4. You must inspect **actual logs** and source set/dependency configurations, because a task existing does not prove the scanner read the right artifacts.

On Windows, use the corresponding wrapper script if the project provides one. A multi-module build may have project names other than `api`; adjust paths accordingly.

### 15.2. Checking Maven

~~~bash
# Illustrative commands; a real Maven project must have an appropriate POM and dependencies:
mvn test-compile
mvn -pl api -am test-compile
~~~

`test-compile` runs through the Maven lifecycle phases needed to compile main and test code; `-pl api -am` selects the `api` module and its related reactor modules as resolved by Maven.

**Warning:** This is **not** a static analysis scan. Successful compilation only shows that compiled inputs can exist; to prove sufficient scanning, you must inspect the task goal/plugin and analyzer logs.

### 15.3. Do Not Hardcode Paths When the Build Has Variants

A pipeline pointing only to:

~~~text
build/classes/java/main
~~~

may miss other outputs due to Kotlin, generated classes, test source sets, multi-project builds, or customized build directories. If an official plugin can obtain source sets/compilations from the build model, prefer that integration; even then, **verify the selected targets**.

## 16. A Scope-Loss Scenario Causing a False Negative

Suppose the code is:

~~~java
// Inside the worker module
final class ReportWorker {
    static String exportName(String userInput) {
        return userInput;
    }

    void export(java.sql.Statement statement, String userInput)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM reports WHERE owner = '" +
                exportName(userInput) + "'";

        try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                // Process report.
            }
        }
    }
}
~~~

If `userInput` can come from an untrusted message, the concatenated SQL string can lead to injection. Suppose the scanner only runs on the `api` module, so code in `worker` is **not treated as a target**.

When the dashboard reports:

~~~text
Analysis status: completed
Selected module: api
Security findings: 0
~~~

the only valid conclusion is that **no security findings were detected within the selected scope**, not “the application has no SQL injection.”

### 16.1. Expanding Modules Alone Is Not Enough—Data Flow Must Also Connect

After adding `worker` to targets, the analyzer still needs to recognize:

- The entry point receiving messages from the queue.
- Tainted input reaching `exportName` and then SQL.
- `Statement.executeQuery` as the relevant sink.
- The call `exportName` on the call graph and appropriate taint propagation.

In other words, **having enough files does not guarantee a sufficient analysis model**, yet **missing files definitely limits what the scanner can conclude**.

### 16.2. Fixing the Example with SQL Parameters

~~~java
void exportSafely(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    final String sql = "SELECT * FROM reports WHERE owner = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, userInput);

        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                // Process report.
            }
        }
    }
}
~~~

Fixing with `PreparedStatement` separates values from SQL syntax; however, the scan process must still **cover the `worker` module** to catch other defects. Never use a single bug fix as a reason to skip scope verification.

## 17. Reading Scanner Output: Completed ≠ Complete

An illustrative report:

~~~text
Scan: SUCCESS
Requested modules: api, domain, worker
Analyzed modules: api, domain
Source sets analyzed: main
Bytecode target: target/classes
Third-party classpath: incomplete
Rules enabled: nullness, SQL injection, style
Findings displayed: 0
~~~

The job may succeed in the sense of **no fatal execution error**, yet have the following issues:

1. `worker` was requested but is missing from the analyzed modules list.
2. `test`/`integrationTest` source sets are out of scope.
3. The classpath is incomplete, which can cause missing call targets.
4. `target/classes` is a common Maven path; for Gradle projects, the output path may differ.
5. Displayed finding counts may be altered by baselines, exclusions, or severity filters.

**Missing scope should be treated as a separate alertable condition**, not turned into a seemingly trustworthy “0 warnings.”

### 17.1. Signals to Look for in Logs

| Signal | What to clarify |
| --- | --- |
| `X files analyzed` | How does X compare to the target file inventory? |
| `Y classes analyzed` | Does it match compiled output from the current build? |
| `Skipped source root` | Which module/source set does the root belong to? |
| `Unable to resolve class` | Which dependency or module path is missing? |
| `Unsupported class file version` | Is the JDK target supported by the tool? |
| `Generated sources excluded` | Does it only suppress style findings or drop data-flow altogether? |
| `Scan skipped / timeout` | Were rule results completed? |
| `Only changed files reported` | Is that a scan limit or only a UI display filter? |

Do not blindly treat **larger file counts** as the goal: a scan might read many dependencies while still skipping a critical production module. **Scanning the right targets** matters more than raw counts.

## 18. Creating a “Scope Manifest” to Reproduce the Analysis

A trustworthy technical report should include a summary table/manifest:

~~~text
Commit/revision:      <verified commit>
Build configuration:  <verified profile/variant>
Java toolchain:       <verified JDK and target>
Selected modules:     api, domain, worker
Source sets:          main; tests separately if applicable
Source roots:         <resolved roots from build model>
Bytecode inputs:      <compiled outputs or exact JARs>
Classpath:            <dependency resolution summary>
Generated code:       <include/exclude policy>
Rules:                <rule profile and severity>
Exclusions:           <documented exact paths/patterns>
Scan mode:            full / incremental / diff-reporting
Status:               completed / partial / failed / skipped
Counts:               expected vs analyzed modules/files/classes
Unknowns:             <unresolved targets, missing models>
~~~

This is a **documentation template**, not a configuration format for any specific tool. Its purpose is to let others answer: **“What did this scan actually inspect?”**

### 18.1. Setting Scope Acceptance Criteria

Reasonable internal criteria examples:

- All **deployed production modules** must appear in the scanner's confirmed module list.
- Source roots of target source sets are resolved from the build model, not solely guessed via globs.
- Bytecode inputs were generated from the **same commit, dependencies, and JDK** as the scan.
- The classpath has no unresolved errors **critical to the active rules**.
- Excluded parts and unanalyzed parts are explicitly listed.
- A job must not be declared “fully verified” when the scanner reports `partial`, `skip`, or timeout.

These criteria are **process recommendations**, not universal standards applied rigidly to every scanner. Pattern-only tools still need to state rule limitations accurately.

## 19. Exclusion Choices That Need Careful Review

### 19.1. Excluding Tests

Reasonable when the goal is explicitly runtime production code only. However, it must record **tests are out of scope**. A separate job can handle test-specific rules.

### 19.2. Excluding Generated Sources

This can reduce noisy, hard-to-fix style warnings, but you must verify whether it drops taint, nullness, or call-graph paths between generated and handwritten classes.

### 19.3. Excluding Third-Party Libraries

It is usually reasonable **not to emit style findings** on code you do not own. However, library code may still need to be on the classpath or represented as method summaries to track interprocedural behavior.

### 19.4. Excluding “legacy” Folders

Dangerous if the folder is still part of a production artifact or has reachable entry points. You must verify the build graph and runtime packaging, rather than inferring from the name `legacy`.

### 19.5. Scanning Only Changed Files

Useful as a way to prioritize review, but you must distinguish **displaying only new findings** from **analyzing only changed files**. The latter can miss interprocedural dependency paths if the tool lacks accurate incremental mechanisms.

## 20. Practice Exercises with Answers

### Exercise A — Main or Test?

A project has:

~~~text
src/main/java/com/example/Service.java
src/test/java/com/example/ServiceTest.java
~~~

The scanner only scans `src/main/java` and finds no bugs.

**Question:** Can we conclude test code has no null dereferences?

**Answer:** No. `src/test/java` is out of scope. We can only say no bugs were found under the active rules/configuration in the scanned `main` portion.

### Exercise B — Dependency on the Classpath

An analyzer runs on `api` and places `vendor-sdk.jar` on the classpath to resolve types. The report lists only target files in `api`.

**Question:** Can we say every method in `vendor-sdk.jar` was scanned for style/security bugs?

**Answer:** No. The classpath may only support types, dispatch, or method summaries. To verify whether the library was scanned as a target, check analyzer documentation and logs to confirm vendor classes were scanned and which rules were applied.

### Exercise C — Generated Code

A plugin generates `target/generated-sources/mapper/...` and registers it as a compile source root. The scanner uses a glob matching only `src/main/java/**/*.java`.

**Question:** What risk arises?

**Answer:** The scanner may omit generated code even though it is compiled into the application. Check whether generated code affects the properties under inspection and include appropriate sources/bytecode/summaries. Do not drop generated code from data-flow solely to reduce style warnings.

### Exercise D — Maven Module Selection

A parent POM has `api`, `domain`, and `worker`. The pipeline invokes Maven selecting only `api`, and the scanner reports success.

**Question:** Is this enough to prove the entire reactor was scanned?

**Answer:** No. Inspect Maven's module selection and the analyzed modules list in logs. A build/scan on `api` does not implicitly cover `domain` or `worker` as targets even if their dependencies can be resolved.

### Exercise E — Bytecode from a Previous Build

The scanner reads `build/classes/java/main`, but the job did not run compilation after checking out a new commit.

**Question:** Why is `Scan SUCCESS` untrustworthy?

**Answer:** The scanner may inspect stale class files that do not correspond to the current commit. Verify that artifacts were generated from the right revision, JDK, dependencies, profile, and generated code, and that the scan uses the right outputs.

### Exercise F — Custom Integration Tests

A project has `src/integrationTest/java`, but the Java plugin only declares `main` and `test` source sets.

**Question:** Can we assert that integration tests are compiled/scanned?

**Answer:** No. The existence of a directory does not prove a source set is registered. Check the build configuration, tasks, and scanner input paths; you may need to register the custom source set and an appropriate scan job.

### Exercise G — Executable JAR with Nested JARs

A bytecode analyzer receives an executable JAR containing nested libraries. It reports only 250 classes read, even though the build includes many dependencies inside.

**Question:** Can we conclude all dependencies were analyzed?

**Answer:** No. You must know whether the scanner supports nested JARs/classpaths and whether it scans libraries as targets or only uses them as context. The outer-layer class count alone does not prove all contents were inspected.

### Exercise H — Diff Reporting

A dashboard shows `0 new issues` for a PR, while the repository already has 200 existing warnings.

**Question:** Does that mean the repository is safe?

**Answer:** No. `0 new issues` is baseline/diff-reporting information; it does not mean `0 total issues`, let alone prove there are no bugs beyond the rules' capabilities. Check scope and filtering.

### Exercise I — Building a Matrix for a Realistic Scenario

A project consists of a web API, a batch importer, and a shared library. The API handles requests, the importer reads CSV files from partners, and the shared library executes SQL queries.

**Task:** Build a matrix with the three modules; mark production source/code, tests, runtime artifacts, dependencies, and entry points. Determine whether the scanner needs to track **request → service → SQL** and **CSV → importer → shared library → SQL**. Write a reporting statement reflecting the scope actually verified.

**Suggested Answer:** The web API, importer, and shared library are all involved in security data-flow; the importer is an independent entry point. If only the API is scanned without considering the importer, you must not claim CSV paths were verified. For each module, verify compilation outputs, classpaths, and applied tools/rules.

## 21. Key Takeaways

- **Analysis scope is a tuple of choices**, not just a folder: repository/commit, modules, source sets, source/bytecode artifacts, classpath, build variants, rules, exclusions, and entry points.
- **Target code differs from classpath code.** Dependencies used to resolve types are not automatically scanned by every rule; yet missing dependencies can make interprocedural analysis unreliable.
- **Main, test, integration test, and generated code** have distinct scopes. An existing folder may not be built; a packaged code path may not match the scanner's glob.
- **Source analysis and bytecode analysis** read different artifacts and properties. Align inputs with the inspection objective and the artifact actually deployed.
- **Multi-module Gradle/Maven builds, nested JARs, multi-release JARs, JDK/toolchains, profiles, and caches** can all create discrepancies between “written code” and “scanned code.”
- **Scan completed or 0 warnings does not prove complete scope.** Reconcile the expected target inventory against the modules/files/classes actually recorded by the scanner.
- Across **IDEs, builds, and CI**, explicitly record a scope manifest, unanalyzed parts, enabled rules, and modeling limits; state conclusions matching only those verified properties and that scope.
