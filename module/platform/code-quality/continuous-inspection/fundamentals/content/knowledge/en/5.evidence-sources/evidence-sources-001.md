# Source Code, Bytecode, and Metadata Required for Java Analysis

Java code quality analysis requires more information than just a list of `.java` files. Source code shows what developers wrote; bytecode shows what classes and methods the compiler produced from that code; and project metadata shows which module the files belong to, which Java version is used, which libraries are depended on, and how the project is built. When these information sources are complete and match the same version of the code, the analysis tool can understand data types, method calls, inheritance relationships, and compilation context more accurately.

If bytecode or the classpath is missing, the tool may fail to resolve types and methods. If metadata is incorrect, the tool may misidentify source roots, skip modules, or analyze using a different Java configuration than the actual build configuration. In that case, results may miss warnings, produce inaccurate warnings, or fail to provide enough data to evaluate quality. Therefore, the pipeline needs to generate and pass the right source code, bytecode, and metadata before running the analysis step.

## Three Evidence Groups and Their Roles

### Source code: where tools identify issues

Java source code typically resides in `.java` files. This is the input for tools to read program structure, code line locations, expressions, statements, comments, and how developers organize classes or methods.

From source code, tools can inspect issues such as:

- Naming, formatting, and class/method structure.
- Complex conditional branches, overly long methods, or unclear responsibilities.
- Handling of exceptions, resources, and null values.
- API usage patterns that risk causing bugs or creating security vulnerabilities.
- Duplicated code blocks and hard-to-maintain constructs.

To read source code properly, the tool needs to know which files are production code, which are test code, which are auto-generated, and which directories belong to each module. A single repository can contain Java code, Kotlin, build scripts, resources, tests, and generated code; it cannot be assumed that every file in the repository is source code for the same program.

### Bytecode: compilation output for understanding semantics

The Java compiler translates source code into bytecode, typically stored in `.class` files. Bytecode describes classes, fields, methods, calls, data types, and instructions that the Java Virtual Machine (JVM) can execute. A class file also contains the constant pool, descriptors, and other attributes; depending on compilation settings, it can include information mapping instruction positions to source lines.

Bytecode helps the analyzer understand the program after compilation. When analyzing a method call, for example, the tool needs to know the actual type, method signature, and the class defining that method. The source code of a single file may not be enough to resolve this information, especially when the project has multiple modules, inheritance, generics, overloads, or external dependencies.

Bytecode is typically generated in the build output directory:

| Build tool | Common production bytecode | Common test bytecode |
|---|---|---|
| Maven | `target/classes` | `target/test-classes` |
| Gradle | `build/classes/java/main` | `build/classes/java/test` |

Paths may differ when a project customizes source sets, build directories, modules, or tasks. These are common examples, not mandatory conventions for every repository.

Bytecode does not replace source code. Tools typically need both: source code to locate and evaluate content, and bytecode to resolve semantics based on compilation results. An outdated `.class` file does not represent the latest source code if the source changed after the last build.

### Metadata: describing how code is organized and compiled

Metadata is information describing the project and build environment so that tools correctly understand the relationship between source, bytecode, and dependencies. Metadata typically comes from build configuration files, scanner configuration, and pipeline outputs.

Important information includes:

- **Module structure:** root module, submodules, dependency relationships, and output directories for each module.
- **Java version:** JDK used for compilation, Java language level, and target bytecode version, such as `--release` or toolchain configuration.
- **Source root and test root:** production code directories, test directories, and generated code directories.
- **Classpath or module path:** JAR files and modules required to resolve referenced types, classes, and methods.
- **Compilation configuration:** annotation processors, compiler plugins, compiler options, and code generation configuration.
- **Encoding:** how source content is decoded, typically standardized at UTF-8 across the project.
- **Testing and coverage information:** test locations, test reports, and coverage reports if the process needs to measure these metrics.
- **Version control information:** commits, branches, and SCM data required to tie analysis results to specific changes.

Metadata helps the tool reconstruct the build context. Having only `.java` and `.class` files while missing dependencies or module information can still leave semantic analysis incomplete.

## How Do Bytecode and Classpath Work Together?

The classpath is the list of directories and libraries that the compiler or analysis tool uses to find required classes. For a Java project, it typically includes bytecode of internal modules and external dependency libraries. For projects using the Java module system, the module path can also participate in resolution.

For example, class `OrderService` calls `TaxCalculator` located in module `billing` and uses `BigDecimal` along with an external library. To analyze accurately, the tool needs to know:

1. The source of `OrderService` to locate the call and its position in code.
2. The bytecode of the module containing `TaxCalculator` to resolve internal types and method signatures.
3. The JAR library with the matching version to resolve external classes.
4. Metadata about modules and dependencies to know those inputs belong to the same build configuration.

If a dependency is missing, the tool may mark types as unresolvable. If the classpath points to a different library version than the one used during the build, analysis results may not reflect the actual program behavior.

| Input | Question it helps answer |
|---|---|
| `.java` source | What statements did the developer write and on which line is the issue? |
| Module `.class` bytecode | Which internal classes and methods were actually compiled? |
| Dependency JAR / module path | Where are external types and methods defined? |
| Build metadata | Do those files and libraries belong to the same module, Java version, and build configuration? |

Therefore, the classpath is not just a list of libraries needed for a successful build. It is also part of the semantic context for Java analysis.

## Distinguishing Production Code and Test Code Inputs

Many projects have at least two source groups: production code and test code. They have different analysis goals and are typically compiled into different directories.

| Group | Example source root | Common output | Purpose |
|---|---|---|---|
| Production code | `src/main/java` | `target/classes` or `build/classes/java/main` | Analyze deployed logic and measure production code quality |
| Test code | `src/test/java` | `target/test-classes` or `build/classes/java/test` | Analyze test quality, identify tests, and link tests to production code |
| Generated code | Directory created by generators or annotation processors | Depends on build tool and source set configuration | Identify separately to avoid confusing generated output with manually maintained code |

Do not merge all source roots into one group if the tool needs to distinguish source and tests. If tests are misidentified as production code, coverage and metrics on new code can be misinterpreted. If tests are not recognized, the tool may also fail to apply rules or measurements intended for tests.

Test bytecode may also be needed to analyze references and structures within tests. If a project has test sources but has not run the test compilation step, the test binaries directory may not exist yet. The pipeline needs to make explicit when tests have not been built instead of assuming sufficient inputs exist.

## Java Version Metadata and Compiler Configuration

A project might run the scanner with one JDK while compiling sources with a different Java language level. These two versions serve different roles:

- **JDK used to run the tool:** execution environment for the scanner or analyzer; must meet a version supported by the tool.
- **JDK or toolchain used to build:** compiler that produces bytecode for the project.
- **Language level / release:** syntax version and APIs that source code is allowed to use.
- **Target bytecode:** class format version produced by the compiler.

For example, a CI machine may run a newer JDK while the project still compiles with `--release` targeting a lower Java version for deployment environment compatibility. The analysis tool needs to understand that release configuration rather than inferring solely from the JDK running the scanner.

If metadata mismatches, issues may occur such as:

- The analyzer cannot read classes due to an unsupported bytecode version.
- An API is treated as valid even though it does not exist in the target Java version.
- Newer syntax is misinterpreted because the configured language level is too low.
- Analysis results are inconsistent between developer machines and CI.

Declare the Java toolchain, source compatibility, or release explicitly in the build script. Do not rely on the machine's default JDK because environments across developers and runners can differ.

## Annotation Processors and Auto-Generated Code

Java can generate code during compilation via annotation processors or generators. For example, an annotation processing library may generate builder classes, mappers, or metadata for the compiler to use. Generated files may reside in a separate build directory and only appear after running the corresponding task.

If the scanner runs before the generate-sources or compile step, it may fail to find types referenced by the source code. As a result, symbol resolution errors or incomplete program analysis may occur.

When configuring the pipeline, determine:

- Which task creates auto-generated source code?
- Which directory does generated code reside in, and which source set is it registered to?
- Which version do generators and annotation processors use?
- Which output directory is generated bytecode placed in?
- Should generated code undergo static analysis, coverage, or duplication checks, or be handled under a separate policy?

Do not exclude an entire generated directory simply because its name contains `generated`. Some projects place manually maintained source code in such directories. Inspect the actual structure and distinguish generated output files from team-managed templates or generators.

## Additional Evidence Beyond Source and Bytecode

Source, bytecode, and build metadata are foundational for Java analysis. A quality inspection process may need additional evidence to compute metrics and correlate results with changes.

### Coverage reports

A coverage report is typically generated by a coverage tool after running tests, such as XML format from JaCoCo. The report indicates which lines or branches of code were executed during the tests that ran. It is supplementary data for measuring coverage, not a replacement for bytecode or source.

For results to be meaningful, the coverage report must be generated from the exact code version, match the compiled source and classes, and reside at a path the scanner can read. If tests fail before exporting the report, or the report was generated from an old commit, the figures cannot be used to validate current changes.

### Test execution reports

A test report shows which tests ran and which passed, failed, or were skipped. It helps the team distinguish low coverage due to missing tests from low coverage due to tests failing to execute. Test reports and coverage reports serve different purposes; a passing test report does not by itself indicate code coverage level.

### SCM data

Commit information and change history help attach warnings to code lines, change authors, and the definition of new code according to project configuration. If CI checks out the repository in shallow mode or lacks SCM metadata, blame information or change-based analysis may be incomplete.

### Dependency information

The list of resolved dependencies and versions helps reconstruct the classpath and govern external components. For supply-chain security evaluation, the team may also need a dependency graph or component scan results. These data supplement source and bytecode analysis and should not be treated as the same type of evidence.

## Build and Analysis Sequence in CI

Java analysis should run after the pipeline has generated the required inputs. A typical flow looks like this:

```mermaid
flowchart TD
    A[Checkout exact commit] --> B[Read module and dependency configuration]
    B --> C[Generate sources if any]
    C --> D[Compile production code]
    D --> E[Compile and run tests]
    E --> F[Generate bytecode and test reports]
    F --> G[Collect source, classes, classpath, and metadata]
    G --> H[Run Java analysis]
    H --> I[Read issues, coverage, and quality gate]
    I --> J[Link results to commit or PR]
```

Some projects may run analysis before or after tests depending on tools and how reports are collected. However, before the analyzer needs bytecode, the corresponding compilation task must finish; before importing coverage, the report must be generated successfully.

### Maven example

In a standard Maven structure, production code is compiled into `target/classes`, and tests are compiled into `target/test-classes`. The `pom.xml` file describes modules, dependencies, compiler plugins, Java release, and build plugins.

The workflow can be separated into build and analysis:

```bash
./mvnw -B clean verify
./mvnw -B sonar:sonar
```

The first command cleans old outputs, compiles, and runs test steps in the lifecycle up to `verify`. The next command runs analysis on the newly created build output. Actual invocation depends on installed plugins, CI configuration, and tool versions.

### Gradle example

With the default Java plugin, Gradle typically places production bytecode at `build/classes/java/main` and test bytecode at `build/classes/java/test`. `build.gradle` or `build.gradle.kts` describes source sets, dependencies, Java toolchain, compiler options, and tasks.

Example workflow:

```bash
./gradlew clean test
./gradlew sonar
```

The first build command generates classes and runs tests. The subsequent analysis step uses outputs in the same workspace. If the project uses custom source sets or tasks, ensure tasks that generate bytecode and reports run before the analysis task in the proper order.

### Scanner configuration example using bytecode paths

When using a standalone scanner instead of direct Maven or Gradle integration, the team may need to declare source, test, and output directories explicitly. With SonarScanner-style Java configuration, a single-module project might have common properties like:

```properties
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.java.binaries=target/classes
sonar.java.test.binaries=target/test-classes
```

If the analyzer requires external libraries that the scanner cannot retrieve automatically from the build tool, provide the classpath or library list using the syntax of the scanner version in use. Multi-module projects must declare or let the integration plugin collect the exact output directory of each module. Do not copy Maven paths verbatim into a Gradle project or a project with a different layout.

When using Maven or Gradle plugins, the plugin can often obtain much of this information from the build model. Prefer letting the integration plugin collect configuration if supported; only add manual properties when logs show information is missing and exact paths have been verified.

## Common Errors When Evidence Is Missing

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Bytecode not found or compiled classes missing | Compile not run, wrong output directory config, or module not built | Check compile task, output directories, and scanner logs |
| Cannot resolve types or methods | Missing dependency, incomplete classpath, or mismatched JAR version | Compare build dependency graph and classpath against analyzer config |
| Analysis succeeds but modules are missing | Module not built, source root unrecognized, or wrong scope config | Compare module list and analyzed file count with repository |
| Results change unexpectedly after build | Scanner uses stale bytecode or leftover output from previous build | Run clean build and verify timestamp/commit of class files |
| Java syntax not recognized properly | Incorrect language level or release metadata | Check compiler options, toolchain, and scanner configuration |
| Warnings appear in generated code | Unclear source set or generated code policy | Identify generator, output directory, and intended analysis scope |
| No coverage data | Tests not run, report not generated, or wrong report path | Check test task, XML report, and report import logs |
| New code results lack SCM information | Shallow checkout or incomplete repository metadata | Check commit history and how CI checks out code |

Do not handle every error by excluding files or disabling rules. First identify which type of evidence is missing: source, bytecode, dependencies, build metadata, test report, coverage report, or SCM.

## Rules for Keeping Inputs Consistent

To avoid skewed results, the team should apply operational principles:

1. **Same commit:** source, bytecode, test reports, and coverage reports must be generated from the same code version being analyzed.
2. **Build first, analyze after:** ensure generate and compile tasks complete before the analyzer needs to read bytecode.
3. **Do not use stale outputs:** use clean builds when needed to remove leftover class files; do not reuse artifacts of unclear commit origin.
4. **Complete and version-accurate classpath:** dependencies must match the actual build configuration, including inter-module relationships where needed.
5. **Declare Java version explicitly:** standardize toolchain, language level, and target bytecode between development environments and CI.
6. **Separate source and tests:** configure exact source roots, test roots, and output directories for each group.
7. **Track generated code:** run generators at the right time and clearly define which inputs are analyzed.
8. **Inspect logs and scope:** do not treat a successful run as complete if the scanner reports missing classes, dependencies, or modules.
9. **Retain evidence:** keep build logs, commits, configurations, and necessary reports to explain or reproduce results.

## Checklist Before Running Java Analysis

- [ ] Scanner is analyzing the correct commit and branch.
- [ ] Build tool and JDK/toolchain are explicitly configured.
- [ ] Java language level and target bytecode match project configuration.
- [ ] All modules requiring analysis have been built successfully.
- [ ] Production bytecode is present in configured output directories.
- [ ] Test bytecode is present if the analysis process requires test binaries.
- [ ] Classpath or module path contains the exact resolved dependencies.
- [ ] Source roots, test roots, and generated sources are recognized properly.
- [ ] Test reports and coverage reports have been generated if corresponding metrics are needed.
- [ ] Analyzer logs contain no unresolved type resolution errors or unaddressed scope gaps.
- [ ] Results are linked to the commit/PR so reviewers can trace them.

## Conclusion

Reliable Java analysis requires combining source code, bytecode, and build metadata. Source shows code content and locations; bytecode provides compilation results to resolve classes, types, and methods; metadata describes modules, Java version, source sets, classpath, dependencies, and compiler configuration. Test reports, coverage reports, and SCM supplement evidence for metrics and changes. When CI generates all inputs from the same commit, runs the analyzer after the build, and verifies actual scope, the team can reduce analysis errors, avoid missing-data results, and make quality decisions based on proper evidence.
