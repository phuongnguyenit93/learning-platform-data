# Distinguishing Source-Reading Tools, Bytecode-Reading Tools, and Tools Requiring a Classpath

In Java projects, quality verification tools do not always analyze the same kind of input. Some tools directly read `.java` files to check syntax, structure, and conventions. Some tools analyze `.class` files after compilation to find control flow, API usage, or bug patterns at the bytecode level. Some tools additionally require a classpath to resolve types, methods, annotations, and external dependencies. If a pipeline passes only source code without the bytecode or classpath required by an analyzer, results may be inaccurate, skip rules, or fail with configuration errors.

To integrate continuous inspection properly, it is necessary to understand which data a tool reads, which build environment it needs, and which artifacts its results depend on. This lesson belongs to **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, guiding how to distinguish source analysis, bytecode analysis, and classpath-dependent analysis; choose tools by goal; and configure inputs across IDE, commit, pull request (PR), and CI.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish source code, AST, bytecode, class files, classpath, and module-path.
- Explain how source-reading tools work and their limitations.
- Explain how bytecode-reading tools work and their limitations.
- Recognize tools that require a classpath to resolve types and dependencies.
- Distinguish the classpath as supporting analysis input from a code representation itself.
- Choose the appropriate analyzer type for the inspection goal and pipeline stage.
- Configure source roots, generated sources, compiled outputs, dependency JARs, and a compatible JDK.
- Investigate missing classpath errors, stale bytecode, wrong Java versions, and incomplete analysis results.

## 2. Three Concepts to Keep Separate

Three concepts are often mentioned together but describe different aspects:

1. **Source code or bytecode** is the form of data that the tool reads and analyzes.
2. **Classpath/module-path** is the environment that helps the compiler or analyzer find classes, libraries, and modules needed to understand references.
3. **Syntactic vs. semantic analysis** describes the analyzer's level of understanding of the program.

A tool can read source code and still need a classpath to resolve types. A tool that reads bytecode may need an additional classpath to fully understand referenced classes. Therefore, "source tools", "bytecode tools", and "classpath tools" should not be treated as three mutually exclusive groups.

### Source Code

Source code consists of the `.java` files written by developers. An analyzer can tokenize, parse into an abstract syntax tree (AST), and check structure, expressions, annotations, and some semantic rules.

### Bytecode

Bytecode consists of instructions in `.class` files produced by the compiler from source code. The JVM executes bytecode. Analyzers reading bytecode can inspect instructions, control flow, data flow, and how the program uses APIs after compilation.

### Classpath and Module-Path

The classpath is the list of directories containing compiled classes and JAR files used by the Java compiler/runtime or analyzer to locate types and dependencies. With the Java Platform Module System (JPMS), the module-path defines modules and corresponding module boundaries. The two mechanisms are related but cannot replace each other in every project.

## 3. Source Analysis — Tools Reading Source Code

A source analyzer reads `.java` files directly. Typically, the tool parses source into an AST or another syntactic representation and then runs rules over that structure.

### What Do These Tools Typically Check?

- Naming conventions, formatting, imports, and file structure.
- Conditionals, loops, expressions, and declaration styles.
- Code smell patterns identifiable from the AST.
- Certain potential bugs based on structure or simple flow analysis.
- Rules for annotations, modifiers, visibility, and framework conventions.
- Architecture rules if package/module configuration and dependency models are added.

### Tool Examples

| Tool | Typical Integration Characteristics | Notes |
|---|---|---|
| **Checkstyle** | Analyzes source structure to check coding conventions and style. | Typically does not require a compile classpath for basic style rules. Needs matching language and syntax version configuration. |
| **PMD** | Parses source into an AST and checks rules for potential bugs, code smells, design, and style. | Some type-resolution capabilities of PMD require an auxiliary classpath; do not assume all rules need only source. |
| **Error Prone** | Runs during Java compilation and analyzes the AST along with type information provided by the compiler. | Needs a javac/build environment and proper dependency resolution; it is not a standalone source-only linter. |
| **SonarJava** | Analyzes source and uses bytecode/classpath information for many semantic checks. | Configure compiled binaries and dependencies when required by the analyzer; pure source parsing may not be sufficient. |

Exact capabilities and requirements depend on tool versions, rules, and integration methods. The table above describes common usage, not a guarantee that every rule takes the same input.

### Advantages

- Easy to link findings to the exact line and source structure a developer is editing.
- Can run early before a full build completes, if rules do not require semantic resolution.
- Well suited for style, naming, AST patterns, and certain automated code review rules.
- Easy to integrate into IDEs or pre-commit hooks for fast feedback.

### Limitations

- An AST without full type resolution may not know which method overload is called or which type is inherited.
- Rules depending on frameworks, inheritance, annotation processing, or external APIs may need additional metadata.
- Uncompilable source code can prevent some semantic analyses from running.
- Auto-generated code, source mappings, or newer Java syntax may need separate configuration.

Source analysis fits when the goal is checking code structure and conventions. When rules need actual types or post-compile behavior, check whether the tool requires a classpath or bytecode.

## 4. Bytecode Analysis — Tools Reading Bytecode

A bytecode analyzer reads `.class` files or compiled JVM artifacts. It works with instructions and structures produced by the compiler and can analyze control flow and data flow at the bytecode level.

### What Do These Tools Typically Check?

- Instructions and execution order.
- Data flow, nullable values, and object usage.
- Paths through conditionals, exception handlers, and method calls.
- Bug patterns hard to detect from source syntax alone.
- Bytecode-level API usage and certain compatibility issues.
- Bytecode coverage when running tests and collecting instrumentation.

### Tool Examples

| Tool | Primary Input | Purpose |
|---|---|---|
| **SpotBugs** | Java class files/compiled outputs; may need an auxiliary classpath. | Finds bug patterns via bytecode analysis, such as certain null, resource, and concurrency issues. |
| **JaCoCo** | Class files and execution data from tests/instrumentation. | Measures bytecode-based coverage, then maps results back to source when appropriate information exists. It is a coverage measurement tool, not a general static bug analyzer. |
| **Soot** | Bytecode or intermediate representations supported by the framework. | Java/JVM program analysis and transformation framework, usable for control-flow/data-flow and static analysis research. |

### Advantages

- Analyzes the program after the compiler has resolved many language constructs.
- Can detect bug patterns at the instruction or control-flow level that source rules cannot easily express.
- Not fully dependent on how source code is formatted or line-wrapped.
- Useful when analyzing the actual artifact that the JVM will load.

### Limitations

- Requires a successful build and class files of the right version.
- Bytecode-level findings can be hard to map directly to source if debug information or source mapping is missing.
- The compiler may generate synthetic methods, bridge methods, lambda implementations, or structures differing from original source.
- Results depend on target bytecode, compiler, and transformation steps such as shading or instrumentation.
- Analyzers may need an additional classpath to understand referenced types and dependencies.

Bytecode analysis typically fits after the build. If a pipeline runs scanners on source only without producing compiled outputs, rules requiring class files will lack sufficient data.

## 5. Classpath — Environment for Resolving Types and Dependencies

The classpath is not a third form of code. It is a set of locations where the compiler or analyzer looks up required classes and resources.

The classpath may include:

- Project class output directories, e.g., `build/classes/java/main` or `target/classes`.
- Third-party libraries as JARs.
- Outputs of internal modules that the current module depends on.
- Test libraries when analyzing test sources or test bytecode.
- Generated classes or annotation processor outputs.

With the Java module system, the module-path supplies packaged modules or module directories. Some analyzers and build tools need both classpath and module-path or equivalent configuration provided by the build system.

### Why Do Analyzers Need a Classpath?

Suppose source contains:

```java
import com.example.payment.PaymentClient;

class CheckoutService {
    private final PaymentClient client;

    CheckoutService(PaymentClient client) {
        this.client = client;
    }
}
```

A parser can recognize the name `PaymentClient` as a type used in the source. However, to resolve that type accurately and know its superclass, interfaces, method overloads, annotations, or contracts, the analyzer must locate the class definition in project outputs or dependency JARs. Without a classpath, the analyzer may report unresolved symbols, skip rules, or produce less accurate results.

### Types of Resolution Commonly Dependent on Classpath

- Determining the actual type of expressions and variables.
- Resolving overloads, overrides, and method invocations.
- Identifying inheritance hierarchies and interface implementations.
- Reading library annotations and metadata.
- Tracking data flow across external APIs.
- Analyzing dependencies between modules and packages.
- Checking usage patterns of specific frameworks or libraries.

Not every rule needs a classpath. A rule checking whitespace or variable naming can run with source alone. A rule needing to know which method is called or which type is inherited usually needs semantic information.

## 6. Classpath and Module-Path in Java

### Classpath

Traditional classpaths locate classes and resources via a list of directories/JARs. When using `javac`, this can be specified with `-classpath` or `-cp`:

```sh
javac -cp "lib/payment-api.jar;lib/common.jar" -d build/classes src/main/java/com/example/CheckoutService.java
```

The example above uses the Windows separator `;`. On Linux/macOS, classpaths typically use `:`. In a build tool, let Maven or Gradle manage the classpath rather than manually concatenating strings.

### Module-Path

JPMS uses the module-path to locate named modules. The compiler can take `--module-path` and related module options:

```sh
javac --module-path "mods;lib" -d out --module-source-path src <source-files>
```

This is an illustrative command; replace `<source-files>` with the list of source files matching the module structure and shell in use. The `;` separator in the example is for Windows; Linux/macOS typically use `:`. The analyzer must support JPMS and receive the proper module graph. Do not arbitrarily replace module-path with classpath, as doing so can lose the semantics of `module-info.java`, readability, and exports.

### When a Project Uses Both

A project may have a classpath for traditional dependencies and a module-path for named modules. Build tools usually handle most of this configuration. When integrating a standalone analyzer, check its documentation to see how to pass module-path, classpath, and compiled outputs.

## 7. Source-Only, Bytecode, and Hybrid Tools

In practice, many tools do not fit neatly into a single bucket. They can be categorized by primary input and required supplementary information:

| Integration Style | Primary Input | Build Needed? | May Need Classpath? | Typical Examples |
|---|---|---|---|---|
| **Source-oriented** | `.java`, source roots, and parser configuration. | Not necessarily for syntax/style rules. | Possibly, if rules need type resolution. | Checkstyle; PMD for source-based rules. |
| **Compiler-integrated** | Source together with the compiler model. | Yes, because it runs inside or alongside compilation. | Yes, compiler needs dependencies for type resolution. | Error Prone. |
| **Bytecode-oriented** | `.class`, compiled outputs, or JARs. | Yes. | Possibly, to resolve referenced classes. | SpotBugs; Soot. |
| **Hybrid source + semantic/bytecode** | Source, compiled binaries, and dependency metadata. | Usually yes. | Usually yes. | SonarJava in configurations requiring Java binaries. |
| **Runtime instrumentation/coverage** | Bytecode to instrument and execution data from tests. | Yes. | Needs corresponding class files; dependencies depend on runtime environment. | JaCoCo. |

Key takeaway: the classpath is an input that may be required across multiple integration styles. Do not infer that a source-reading tool never needs a classpath or that a bytecode-reading tool automatically understands all dependencies.

## 8. Choosing Tools by Inspection Goal

| Goal | Suitable Tool Type | Reason |
|---|---|---|
| Formatting, naming, import ordering | Source-oriented | Source structure is enough to check. |
| AST patterns and simple code smells | Source-oriented | Rules operate directly on syntactic structure. |
| Type-, overload-, or inheritance-dependent bugs | Compiler-integrated or source analyzer with semantic resolution | Needs actual types and symbol relationships. |
| Bug patterns in bytecode/control flow | Bytecode-oriented | Analyzer inspects post-compile representation. |
| Unit/integration test coverage | Runtime instrumentation/coverage | Needs to record executed statements/branches. |
| API/framework and dependency checks | Hybrid or analyzer with classpath | Needs to understand library metadata and types. |
| Module/package architecture checks | Source/dependency graph or bytecode, depending on tool | Needs package structure and dependency relationships. |

A pipeline can combine multiple tool types. Source linting runs early for fast feedback; compiler-integrated checks run with the build; bytecode analyzers run after compilation; coverage runs during tests; and the quality gate aggregates the final reports.

## 9. Example Analysis Flow in a Java Project

Suppose a Java service uses Maven or Gradle and has main sources, test sources, dependency JARs, and generated code.

```mermaid
flowchart TD
    A[Checkout source and build config] --> B[Resolve dependencies]
    B --> C[Source analysis]
    B --> D[Compile main/test]
    D --> E[Compiled class files]
    E --> F[Bytecode analysis]
    E --> G[Run tests + coverage instrumentation]
    G --> H[Coverage report]
    C --> I[Collect findings]
    F --> I
    H --> J[Validate reports]
    I --> J
    J --> K[Quality gate]
```

In this flow:

- Source analysis can run before compilation if rules do not require type resolution.
- Compiler-integrated checks run during compilation and use the build's dependency graph.
- Bytecode analysis requires freshly produced class files.
- Coverage needs to instrument class files and collect execution data from tests.
- The quality gate waits for required reports, validates metadata, and applies policy.

If a source analyzer requires a classpath, that step must also wait for dependency resolution or corresponding build metadata. Do not force all tools to run at the same moment if their input requirements differ.

## 10. Configuring Source Roots and Generated Sources

Analyzers need to know which source code is maintained by the team and which code is auto-generated.

Common source roots in a Java project:

- `src/main/java`: production sources.
- `src/test/java`: test sources.
- Generated source directories produced by annotation processors or plugins.
- Separate source sets per module or build profile.

If the analyzer misses generated sources that need inspection, results may be incomplete. If all generated code is counted in reports without a policy, findings may be noisy. The team must clearly define:

- Which sources belong to the quality gate scope.
- Whether test sources have separate profiles/rules.
- Whether generated sources need analysis or only generator/template checks.
- Whether build output directories were accidentally included in source roots.
- Which exclusions are allowed and who approves them.

Do not exclude all generated code or test code simply to reduce finding counts without understanding the impact.

## 11. Configuring Compiled Outputs and Correct Classpath

Bytecode analyzers and semantic analyzers need the exact compiled outputs of the current source revision.

### Outputs to Identify

- Main classes, typically in `target/classes` for Maven or `build/classes/java/main` for Gradle.
- Test classes, typically in `target/test-classes` or `build/classes/java/test`.
- Compiled outputs of internal modules.
- Dependency JARs at the exact resolved versions from lock/version constraints.
- Generated classes and annotation processor outputs if present.
- Module-path or classpath corresponding to the target under analysis.

The paths above are common examples and may differ when a project customizes build directories or uses other plugins.

### Do Not Use Stale Bytecode

A dangerous error occurs when a scanner reads class files from a previous build while source code has changed. The report may then be attached to a new commit while actually analyzing an old artifact. Success criteria should verify:

- The build completed on the commit under analysis.
- Class files were created in the same run or share a matching build identity.
- No stale outputs remain from an old build directory.
- The analyzer receives the right module outputs and dependency versions.
- Reports store the commit SHA, build ID, or equivalent metadata.

A clean build helps investigate stale artifacts, though cleaning every time is not strictly necessary if caches are managed and verified properly.

## 12. Maven and Gradle: Letting the Build Tool Supply the Environment

Maven and Gradle already know source sets, dependencies, compile tasks, and output directories. When possible, use build-tool-integrated plugins or tasks to avoid assembling classpaths manually.

### Maven

In Maven, key information typically comes from:

- `pom.xml` and dependency management.
- Maven compiler plugin along with `release`/source-target configuration.
- Main/test source roots.
- Outputs `target/classes` and `target/test-classes`.
- Generated sources and annotation processor configuration.
- Build profiles active in CI.

Some analyzer plugins have goals bound to the lifecycle or obtain the classpath from the Maven project model. Use the right goal and configuration for the chosen plugin version; do not assume a standalone invocation automatically receives the full Maven model.

### Gradle

In Gradle, key information typically comes from:

- `plugins`, `dependencies`, and dependency configurations.
- Java toolchain and `options.release` or source compatibility.
- `sourceSets` for main, test, and generated sources.
- `compileJava`, `compileTestJava`, and output directories.
- Module configuration if using JPMS.
- The task graph to ensure the analyzer runs after required tasks.

Gradle plugins can often derive the classpath from source sets or task dependencies. Check the task graph and plugin documentation to confirm the analyzer truly waits for compiled outputs rather than merely running because the task is declared in the build file.

### General Principles

- Pin plugin and analyzer versions.
- Use the build tool's dependency resolution.
- Let the analyzer receive the proper source sets and compiled outputs.
- Do not assemble a classpath by scanning all JARs on a developer's machine.
- Record profiles, build variants, and JDKs used in CI.

## 13. Java Version, Compiler, and Target Bytecode

A project may use a newer JDK to build while targeting lower bytecode or runtime versions. Analyzers need to know both the syntax level and the actual target.

Concepts to distinguish:

| Component | Meaning | Impact on Analysis |
|---|---|---|
| **JDK running the build** | The JDK actually running Maven/Gradle/javac. | Affects the compiler, tool APIs, and plugin capability to run. |
| **Source/release level** | Syntax/APIs source code is allowed to use per compile configuration. | Parsers and semantic checks must understand the language level. |
| **Target bytecode** | The class file version generated. | Bytecode analyzers must support the class file version. |
| **Runtime target** | The JVM on which the application must run. | Compatibility checks need to verify APIs and behavior absent in the target runtime. |
| **Analyzer runtime requirement** | The JDK that the analyzer/plugin itself needs to run. | May differ from the application's target JDK. |

For example, source code might use Java 21 syntax while a build produces lower target bytecode under an appropriate configuration. An older parser analyzer may not understand new syntax; an older bytecode analyzer may fail to read newer class file versions. Conversely, running an analyzer on a newer JDK does not mean it automatically verifies compatibility with an older runtime.

## 14. Annotation Processing and Generated Bytecode

Some projects use annotation processors to generate sources or classes during compilation. For example, a processor might generate builders, metamodels, mappers, or data access code.

Things to verify:

- Does the source analyzer run before or after the generated-source task?
- Are generated sources included in the source roots passed to the analyzer?
- Does the bytecode analyzer read class files after annotation processing completes?
- Does the classpath include the processor and required dependencies?
- Do IDE and CI share the same processor configuration?
- Is generated code included in metrics or excluded according to policy?

If an analyzer runs before generated types are produced, it may report unresolved symbols or skip checks. If stale outputs are used, reports may not match current source. Set task dependencies accurately and verify logs.

## 15. Analyzing Main Sources and Test Sources

Main code and test code serve different purposes and may therefore require separate source sets and classpaths.

| Scope | Sources | Typically Required Classpath | Goal |
|---|---|---|---|
| **Main** | `src/main/java` and generated main sources. | Main compile classpath and main outputs. | Check production code, APIs, security, and maintainability. |
| **Test** | `src/test/java` and generated test sources. | Test compile classpath, main outputs, and test dependencies. | Check test quality, assertions, resources, and test-specific smells. |
| **Integration test** | Separate integration test source set if split. | Main outputs, integration dependencies, and test runtime. | Check contracts/integration with services or databases. |

If analyzing only main sources while taking coverage reports from unit and integration tests, ensure source mappings and class files match. Do not use the test classpath in place of the main classpath or vice versa without understanding the impact.

## 16. Common Errors from Missing or Incorrect Classpaths

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| `Cannot resolve symbol` or unresolved type | Missing dependency JAR, module output, or wrong source set. | Check compile classpath and module dependencies. |
| Analyzer reports missing method/field | Different dependency version in use or incomplete classpath. | Compare dependency trees and CI resolved versions. |
| Many unrelated findings after build changes | Analyzer cannot resolve types or framework metadata. | Read scanner logs, inspect auxiliary classpath and source roots. |
| No findings despite known source issues | Analyzer does not receive sources or module outputs; rules disabled. | Check file count, profile, and scan scope. |
| Bytecode version unsupported | Analyzer is too old for the target class file version. | Upgrade analyzer/plugin or adjust build target per compatibility policy. |
| Report does not match new code | Stale class files or artifacts from another run. | Check clean/build tasks, commit SHA, and artifact identity. |
| Errors appear only in CI | IDE and CI use different JDKs, profiles, dependencies, or source sets. | Compare toolchains, task graphs, environments, and resolved dependencies. |
| JPMS errors | Analyzer receives only classpath or lacks module-path. | Check JPMS support and module graph configuration. |

Do not fix unresolved symbol errors by adding every JAR on the machine to the classpath. That approach can mask version conflicts, pull unrelated dependencies into analysis, or cause differences between developers and CI.

## 17. Integrating into IDE, Commit, PR, and CI

Each checkpoint can use the analyzer type suited to the available time and data.

| Checkpoint | Suitable Analyzers | Goal |
|---|---|---|
| **IDE while coding** | Source parser/linter; compiler checks when possible. | Fast feedback on syntax, style, and obvious bugs. |
| **Pre-commit** | Source lint and fast checks. | Prevent easy-to-fix errors before committing. |
| **Local build** | Compiler-integrated analysis and tests. | Verify type resolution, compilation, and behavior. |
| **PR CI** | Source analysis, compile checks, bytecode analysis, and coverage as needed. | Evaluate source and artifacts of the exact commit. |
| **Main branch/full scan** | Full analyzer suite with complete classpath/module graph. | Track overall quality and technical debt. |

A reference pipeline:

```mermaid
flowchart TD
    A[Checkout commit] --> B[Resolve dependencies and JDK]
    B --> C[Source lint without semantic resolution]
    B --> D[Compile + annotation processing]
    D --> E[Class files and module outputs]
    E --> F[Bytecode/semantic analysis]
    E --> G[Tests + coverage instrumentation]
    C --> H[Collect reports]
    F --> H
    G --> H
    H --> I[Validate revision and completeness]
    I --> J[Quality gate]
    J --> K[PR status]
```

Source linting can run in parallel with dependency resolution if rules do not need a classpath. Semantic source analysis and bytecode analysis must wait for the right inputs. Coverage must run tests against class files built from the current commit. The gate must wait for verified reports and metadata.

## 18. Input Contracts for Each Tool Category

| Tool Category | Common Required Inputs | Outputs to Check |
|---|---|---|
| Source parser/linter | Source roots, Java language level, rule profile, encoding, and exclusions. | Analyzed files, syntax/parser errors, findings, and tool version. |
| Source semantic analyzer | Source roots, JDK model, classpath/module-path, generated sources, and build metadata. | Resolved symbols, findings, unresolved dependencies, and scan scope. |
| Compiler-integrated analyzer | Source, compiler/JDK, build options, dependency graph, and processor config. | Compile status, diagnostics, findings, and compiler version. |
| Bytecode analyzer | Compiled class files, target class version, auxiliary classpath, and module outputs if needed. | Analyzed class files, findings, and warnings about missing classes. |
| Coverage tool | Compiled classes, test execution data, source mapping, and test scope. | Coverage report, class/source mapping, and execution metadata. |

Success criteria should confirm that the analyzer received sufficient inputs. A scanner command returning exit code 0 while skipping modules due to missing class files should not be considered a complete analysis.

## 19. Examples of Checking Configuration with Java Commands

### Identifying the JDK in Use

```sh
java -version
javac -version
```

These two commands show which runtime/compiler the shell finds. In CI, verify the exact JDK that the build task actually uses; Gradle toolchains or Maven toolchains may select a JDK different from the default `JAVA_HOME`.

### Inspecting a Class File

```sh
javap -verbose -classpath target/classes com.example.CheckoutService
```

`javap` can display class, method, and bytecode information. Paths and class names must match actual build outputs. With Gradle, replace `target/classes` with the corresponding output directory.

### Viewing Maven Dependencies

```sh
mvn dependency:tree
```

This command helps inspect the resolved dependency graph. With Gradle, use the dependency insight task or dependencies report for the relevant configuration. Check the proper main/test configurations and build profiles.

These commands support investigation; they do not replace analyzer configuration. After verifying, ensure the scanner uses the exact dependencies/toolchain resolved by the build tool.

## 20. Example: Why a Source Analyzer Needs a Classpath

Suppose a rule needs to detect unsafe API calls on the `PaymentClient` library. Source contains the call:

```java
client.execute(request);
```

If the parser knows only syntax, it sees a method invocation named `execute`. However, many different types may have a method with the same name. To determine that the call actually targets `com.vendor.payment.PaymentClient.execute`, the analyzer must resolve the type of `client` and locate the method definition in the dependency JAR.

When the classpath is missing or contains the wrong version:

- The analyzer may not know which method is called.
- Rules recognizing specific APIs may fail to fire.
- The analyzer may report unresolved symbols or lose accuracy.
- Developers and CI may get different results if dependency resolution differs.

Therefore, a source-reading tool may still require a classpath. The label "source analyzer" describes the primary input representation, not a guarantee that it needs only `.java` files.

## 21. Example: Why a Bytecode Analyzer May Still Need a Classpath

SpotBugs reads bytecode of compiled classes to find bug patterns. However, those classes can call methods or inherit types from external dependencies. An auxiliary classpath helps the analyzer locate those related classes during analysis.

If dependencies are missing:

- Some classes cannot be resolved.
- Some detectors may lose type or hierarchy information.
- Reports may contain warnings about missing classes.
- Results may be incomplete depending on rules and program structure.

Thus, input bytecode and an auxiliary classpath are two distinct components that may both be necessary. Read the logs and documentation of the SpotBugs/plugin version in use to assess the impact of missing classes.

## 22. Controlling Consistency Between IDE and CI

Developers may use a different JDK, dependency cache, and IDE model than CI. If unsynchronized, the same source code can produce different results.

Align the following:

- JDK/toolchain used for building and analysis.
- Java source/release level and target bytecode.
- Dependency versions and lock/constraint strategy.
- Source sets, generated sources, and exclusions.
- Analyzer/plugin versions and quality profile.
- Classpath/module-path for main, test, and each module.
- Build variants/profiles and annotation processor configuration.

The IDE can run a fast subset of rules for instant feedback. CI still needs to run the authoritative and more comprehensive configuration. If the two environments cannot be identical, document the differences and do not substitute IDE results for required CI checks.

## 23. Common Misconceptions

| Misconception | Consequence | Remedy |
|---|---|---|
| Thinking no source analyzer needs a classpath. | Semantic rules may lack type info and miss bugs. | Check type resolution requirements for each analyzer/rule. |
| Thinking bytecode analyzers automatically know all dependencies. | Missing classes degrade analysis capability. | Pass auxiliary classpath and module outputs as needed. |
| Using a manually assembled classpath from a developer machine. | CI and local diverge; dependency conflicts are masked. | Use the build tool model and controlled dependency resolution. |
| Scanner reads stale class files. | Report does not represent the current source revision. | Tie build artifacts to commits and verify fresh outputs. |
| Not distinguishing source level from target bytecode. | Parser or analyzer fails to support syntax/class versions. | Declare source/release, target, and analyzer compatibility separately. |
| Ignoring generated sources/annotation processing. | Unresolved types or missing analysis of generated code. | Set task dependencies and source roots properly. |
| Arbitrarily replacing module-path with classpath. | Loses JPMS boundary and readability information. | Configure module-path per build tool/analyzer support. |
| Treating an empty report as no issues. | Source scope may not have been picked up by the analyzer. | Verify file count, class count, exclusions, and scanner logs. |
| Analyzing only main while using mismatched test reports. | Coverage/source mapping is inaccurate. | Clearly separate main/test source sets and classpaths. |

## 24. Java Analysis Tool Integration Checklist

### Identifying Tool Category

- [ ] Know whether the tool reads source, bytecode, or both.
- [ ] Know which rules require semantic resolution or a classpath.
- [ ] Distinguish static analyzers, compiler-integrated checkers, and coverage tools.
- [ ] Verify supported Java versions and class file versions.

### Preparing Inputs

- [ ] Main/test/generated source roots are identified.
- [ ] JDK, source/release level, and target bytecode are documented.
- [ ] Main/test compiled outputs belong to the exact commit.
- [ ] Dependency classpath and module-path are properly supplied by the build tool.
- [ ] Annotation processing completes before steps needing generated classes.
- [ ] Exclusions and analysis scope are published.

### Verifying Results

- [ ] Analyzer version and profile version are recorded.
- [ ] Scanner logs have no unhandled missing class/source or parser warnings.
- [ ] Analyzed file/class counts match expected scope.
- [ ] Reports are tied to the current commit SHA and build ID.
- [ ] Coverage reports map accurately to sources and class files.
- [ ] IDE and CI use compatible configurations, with differences documented.

Source analysis checks structure and rules on developer-written code; bytecode analysis checks the representation generated by the compiler; classpath and module-path provide information for compilers/analyzers to resolve types and dependencies. By properly distinguishing these three aspects, teams can pick suitable tools, supply complete inputs, and avoid incomplete reports in continuous inspection. Trustworthy results must be tied to the exact source revision, build outputs, Java version, and dependency graph.
