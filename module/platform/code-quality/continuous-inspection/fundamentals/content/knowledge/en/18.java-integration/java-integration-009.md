# Aligning Source Paths, Compiled Classes, and Reports in CI

In Java projects, continuous inspection needs to connect multiple kinds of inputs: source code, compiled bytecode classes, dependent libraries, test code, and coverage reports. These inputs typically reside in different directories. If the scanner fails to locate the right source roots, compiled classes, or JaCoCo XML reports, analysis results may miss findings, fail to resolve data types, or display zero coverage even though tests ran.

The issue usually does not lie in an isolated coverage number, but in **paths and relationships among artifacts**. Reports must be generated from the exact commit and exact class files; source paths in reports must map back to the source tree analyzed by the scanner; compiled classes and dependency classpaths must match the source code; and the scanner must run after building, testing, and report generation complete.

This lesson explains how to align Java project layouts in Maven and Gradle, how to generate and import JaCoCo XML, how to configure scanners in CI, multi-module/generated-source scenarios, and how to investigate mismatched paths. Specific directory names and properties may vary by build tool or scanner; always verify against the versions of tools in use.

## 1. Four Artifact Groups to Link Together

A typical Java pipeline needs to distinguish four groups of data:

| Group | Contents | Role in Continuous Inspection |
|---|---|---|
| Source files | Production and test `.java` code | Scanner checks rules, structure, issues, and source line locations |
| Compiled classes | Production and test `.class` bytecode | Java analyzer resolves types, symbols, and dependencies; coverage tool uses bytecode to map execution data |
| Libraries/classpath | Dependency JARs and build classpaths | Helps analyzer understand external types and compilation relationships |
| Reports/artifacts | JaCoCo XML, test reports, and build metadata | Provides coverage and evidence from a specific build/test run |

These groups are interconnected and do not replace one another:

- Having source files without compiled classes can prevent the Java analyzer from resolving needed bytecode or symbols.
- Having `.class` files without a source tree makes it hard for the scanner to link findings and coverage back to reviewable source locations.
- Having JaCoCo XML generated from class files of a different commit can cause coverage mismatches or be ignored.
- Having test reports without a JaCoCo coverage report cannot deduce line/branch coverage from executed test counts.
- Having compiled classes without a dependency classpath can produce unresolved type errors or incomplete analysis.

Treat artifacts as a coherent bundle produced from a single revision and build configuration. CI must ensure they still exist, sit at the right paths, and are passed to the scanner prior to analysis.

## 2. Common Java Source and Output Structures

### Maven

The default layout of a Maven module is typically:

```text
payment-service/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/                 # production source
│   │   └── resources/
│   └── test/
│       ├── java/                 # test source
│       └── resources/
└── target/
    ├── classes/                  # production .class files
    ├── test-classes/             # test .class files
    ├── generated-sources/        # generated production source, if any
    ├── generated-test-sources/   # generated test source, if any
    ├── surefire-reports/         # test execution reports
    └── site/
        └── jacoco/
            └── jacoco.xml        # coverage report if configured
```

Typically:

- `src/main/java` is the production source root.
- `src/test/java` is the test source root.
- `target/classes` holds production bytecode.
- `target/test-classes` holds test bytecode.
- `target/site/jacoco/jacoco.xml` is the common JaCoCo XML report location when using default `jacoco-maven-plugin` configuration.

Maven allows changing source roots, output directories, and plugin configurations. Therefore, do not assume every repository uses these paths; inspect `pom.xml`, the effective POM, and build logs to confirm.

### Gradle

The default layout of a Gradle Java module is typically:

```text
payment-service/
├── build.gradle.kts
├── settings.gradle.kts
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── build/
    ├── classes/
    │   ├── java/main/            # production .class files
    │   └── java/test/            # test .class files
    ├── generated/
    │   └── sources/              # generated sources, if any
    ├── reports/
    │   └── jacoco/
    │       └── test/
    │           └── jacocoTestReport.xml
    └── test-results/
```

Typically:

- `src/main/java` is production source.
- `src/test/java` is test source.
- `build/classes/java/main` holds production bytecode.
- `build/classes/java/test` holds test bytecode.
- `build/reports/jacoco/test/jacocoTestReport.xml` is the common XML report location when the `jacocoTestReport` task is enabled.

Gradle source sets, custom tasks, mixed Kotlin/Java sources, or multi-project setups can alter locations. Use actual task outputs instead of guessing directory names.

## 3. Distinguishing Source Roots, Compiled Classes, and Classpath

These three path categories are commonly confused when configuring scanners.

### Source Roots

Source roots are directories containing source code that the scanner must analyze. Example:

```text
src/main/java
src/test/java
```

Typically, production sources and test sources are declared separately so the scanner applies appropriate scope, rules, or metric calculations. Do not put the entire repository into `sonar.sources` while also declaring overlapping test sources, as files may be misclassified or fail with duplicate-scope errors.

### Compiled Classes / Binaries

Compiled classes are directories holding `.class` files after compilation. For Maven this is typically `target/classes`; for Gradle, `build/classes/java/main`. Java analyzers may need these binaries to understand types, methods, annotations, inheritance, and referenced symbols.

In SonarScanner, the commonly used property is `sonar.java.binaries`. It points to the directory holding production bytecode, not the source directory and not the root `target` or `build` directory if `.class` files sit deeper inside.

Test binaries can be declared separately with `sonar.java.test.binaries` when required by the scanner integration mode. Some Maven/Gradle plugins automatically detect class directories and classpaths; configure manually only when needed or when using a scanner mode that does not collect build metadata automatically.

### Libraries / Dependency Classpath

The classpath specifies JARs and class directories on which source code depends. For instance, a project may use Spring, Jackson, JDBC drivers, or another internal module. The Java analyzer needs to know these types to analyze accurately.

With scanners supporting manual configuration, `sonar.java.libraries` can point to dependency JARs; `sonar.java.test.libraries` is for test-only libraries. Do not simply put JARs into `sonar.java.binaries`: project class binaries and external libraries serve different roles.

### Comparison Table

| Purpose | Maven Default | Gradle Default | Common SonarScanner Property |
|---|---|---|---|
| Production source | `src/main/java` | `src/main/java` | `sonar.sources` |
| Test source | `src/test/java` | `src/test/java` | `sonar.tests` |
| Production bytecode | `target/classes` | `build/classes/java/main` | `sonar.java.binaries` |
| Test bytecode | `target/test-classes` | `build/classes/java/test` | `sonar.java.test.binaries` |
| External JARs | Dependency classpath generated by Maven | Dependency classpath generated by Gradle | `sonar.java.libraries` and `sonar.java.test.libraries` |
| JaCoCo XML | `target/site/jacoco/jacoco.xml` | `build/reports/jacoco/test/jacocoTestReport.xml` | `sonar.coverage.jacoco.xmlReportPaths` |

The properties above are examples for SonarScanner. Other tools may use different configuration names, yet still require separating source roots, bytecode, dependency classpaths, and coverage reports.

## 4. Why Does Java Analysis Need Bytecode?

Java analysis is not mere text reading. To understand a method call expression or type reference, the analyzer may need to know the compiled class, which overload was selected, inherited types, annotations, and actual dependencies.

Example:

```java
public class PaymentFacade {
    private final PaymentClient client;

    public PaymentFacade(PaymentClient client) {
        this.client = client;
    }

    public Receipt pay(Order order) {
        return client.charge(order);
    }
}
```

To fully analyze the call `client.charge(order)`, the analyzer needs to understand `PaymentClient`, method signatures, and related types. If binaries or the classpath are missing, the scanner may report unresolved symbols/types, missing bytecode, or degraded analysis.

Bytecode must be produced from the exact source revision the scanner is reading. If the scanner reads new sources while `target/classes` remains from an old build, the analyzer may match sources against mismatched binaries. Run a clean build or ensure outputs are regenerated in the same pipeline from the exact commit.

### Retaining Required Debug Information

Some tools need metadata inside class files to map bytecode back to source, especially filenames and line numbers. Avoid compiler configurations that strip all debug information if analyzers or coverage tools need line mapping. With `javac`, debug flags and compiler plugin settings affect metadata written into class files.

If using obfuscation, bytecode transformation, or instrumenting plugins, verify processing order and mapping files. The scanner should analyze class files corresponding to source code, not bytecode transformed in ways that break links to source code.

## 5. What Data Does JaCoCo Use to Build Coverage Reports?

JaCoCo typically uses a Java agent to collect execution data while tests run. Execution data is written to a file such as `jacoco.exec`. Afterward, the report task combines execution data with compiled classes and source information to generate XML/HTML reports.

General workflow:

```mermaid
flowchart TD
    A[Java source and test source] --> B[Compile]
    B --> C[Production/test .class]
    C --> D[Tests run with JaCoCo agent]
    D --> E[jacoco.exec execution data]
    C --> F[JaCoCo report task]
    E --> F
    G[Source roots] --> F
    F --> H[JaCoCo XML/HTML report]
    H --> I[Scanner imports coverage]
    A --> I
    C --> I
    I --> J[Coverage metrics and Quality Gate]
```

Inputs that must align:

- Execution data must be produced from tests running against corresponding class files.
- The report task must use the exact compiled classes.
- Source roots must correspond to the sources of those classes.
- The XML report must be generated before scanner import.
- The scanner must analyze matching sources and binaries from the same revision.

JaCoCo XML is an aggregated coverage report; it neither runs tests nor generates execution data on its own. Simply copying an old XML file into the workspace lets the scanner import a report, yet metrics will not reflect the current commit.

## 6. Aligning Paths in JaCoCo XML

JaCoCo XML typically organizes data by package, source file, and class. Illustrative report excerpt:

```xml
<package name="com/example/payment">
  <sourcefile name="PaymentService.java">
    <line nr="42" mi="0" ci="5" mb="1" cb="1"/>
  </sourcefile>
</package>
```

In the example:

- The package path is `com/example/payment`.
- The source file is `PaymentService.java`.
- `nr` is the line number in source.
- `mi`/`ci` indicate missed/covered instructions.
- `mb`/`cb` indicate missed/covered branches per JaCoCo format.

The scanner must match the package/source file in the report against the module's source tree. For example, the actual source file may live at:

```text
payment-service/src/main/java/com/example/payment/PaymentService.java
```

If the scanner analyzes only `billing-service/src/main/java` or the report was generated from another module, the file may fail to map. A report can be syntactically valid XML yet contribute no coverage to the right source file.

When investigating, verify in sequence:

1. Does the package in XML match the Java source package declaration?
2. Does `sourcefile` match the filename in the source tree?
3. Is the module's source root recognized by the scanner?
4. Was the report generated from class files of the exact commit?
5. Do scanner logs report that the report file was loaded and how many files had coverage matched?

Do not edit package or sourcefile names in XML via string replacement to force the scanner to accept a report. Fix build/source mapping or module configuration so data has proper provenance.

## 7. Configuring JaCoCo with Maven

A common Maven setup uses `jacoco-maven-plugin` to attach the agent to tests and generate an XML report in the `verify` phase. Abbreviated example:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.jacoco</groupId>
      <artifactId>jacoco-maven-plugin</artifactId>
      <version>YOUR_PINNED_VERSION</version>
      <executions>
        <execution>
          <goals>
            <goal>prepare-agent</goal>
          </goals>
        </execution>
        <execution>
          <id>report</id>
          <phase>verify</phase>
          <goals>
            <goal>report</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Replace `YOUR_PINNED_VERSION` with a plugin version approved and pinned by the project in the build. Ensure Surefire/Failsafe does not overwrite `argLine` in a way that drops the JaCoCo agent argument. If tests are forked into separate JVMs, the agent must be attached to the JVM actually running tests.

With default configuration, the XML report typically resides at:

```text
target/site/jacoco/jacoco.xml
```

Run build, test, report, and scanner in sequence:

```bash
mvn clean verify sonar:sonar
```

The command above is only an example when the project has Maven scanner and JaCoCo configured appropriately. If the scanner runs in a separate job, save and transfer sources, compiled classes, dependency metadata, and XML reports from the build job to the analysis job; transferring only the XML is insufficient for Java analysis.

### Configuring the Scanner CLI for a Maven Project

When using a scanner mode requiring manual declaration, a properties file might look like:

```properties
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.java.binaries=target/classes
sonar.java.test.binaries=target/test-classes
sonar.java.libraries=path/to/dependency-jars/*.jar
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

This is an illustrative configuration for a single module. Dependency paths must reflect the project's actual classpath; do not copy `path/to/dependency-jars` verbatim into real configurations. When using the Maven scanner plugin, most source, binary, and classpath details can be read directly from the Maven model and need not be declared redundantly.

## 8. Configuring JaCoCo with Gradle

With Gradle, enable the JaCoCo plugin and ensure the report task runs after tests. Kotlin DSL example for a Java module:

```kotlin
plugins {
    java
    jacoco
}

tasks.test {
    useJUnitPlatform()
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}
```

After running:

```bash
./gradlew clean test jacocoTestReport
```

The XML report is typically created at:

```text
build/reports/jacoco/test/jacocoTestReport.xml
```

If the project uses multiple test tasks, separate integration tests, or custom source sets, generate reports for the right tasks and execution data. Enabling `jacocoTestReport` does not automatically guarantee all test suites are counted; inspect `executionData` and class directories used by the report task.

### Configuring the Scanner CLI for a Gradle Project

Example paths in a single module:

```properties
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.java.binaries=build/classes/java/main
sonar.java.test.binaries=build/classes/java/test
sonar.coverage.jacoco.xmlReportPaths=build/reports/jacoco/test/jacocoTestReport.xml
```

Gradle plugins integrating with SonarScanner can gather source sets, class directories, and classpaths from the Gradle model. When using that integration, prefer plugin configuration and inspect the task graph to avoid manual declarations that mismatch actual outputs.

## 9. Multi-Module: Preserving Module and Report Boundaries

In a Maven reactor or Gradle multi-project build, each module can have separate source roots, binaries, and JaCoCo reports. A simple root-level setting like `target/classes` may apply only to the root module while real class files reside in submodules.

Maven example:

```text
payment-platform/
├── pom.xml
├── payment-domain/
│   ├── src/main/java/
│   ├── src/test/java/
│   └── target/
│       ├── classes/
│       └── site/jacoco/jacoco.xml
├── payment-api/
│   ├── src/main/java/
│   ├── src/test/java/
│   └── target/
│       ├── classes/
│       └── site/jacoco/jacoco.xml
└── payment-app/
    ├── src/main/java/
    └── target/classes/
```

Common options:

- **Per-module reports:** each module generates its own XML report; the scanner analyzes each module with its own source/binary/report paths.
- **Aggregate report:** use the build tool/plugin's aggregate report mechanism to combine coverage across modules into one report, if supported by structure and tools.
- **Module-aware analysis:** use Maven/Gradle scanner integration to read the project model instead of configuring one shared source root and binary path across the repository.

When using JaCoCo aggregate reports in Maven, `report-aggregate` usually needs to be configured in an appropriate module, ensuring the aggregating module depends on the modules to include. With Gradle, use an aggregation plugin suited to the Gradle version and test suites. Exact configuration depends on build topology; never merge XML files via text concatenation.

### Rules to Avoid Miscounting Coverage

- Each source file must map to the right module and package.
- Do not import the same report multiple times for the same scope.
- Do not supply an aggregate report alongside individual module reports if the scanner will double-count.
- Test sources and production sources must be classified accurately.
- Baselines and commits must be consistent across modules within an analysis run.
- If a module has no tests or no executable code, distinguish `0%` from `N/A` per report and policy.

## 10. Generated Sources and Annotation Processors

Java builds can generate sources during compilation, such as from annotation processors, code generators, or schema compilers. Common locations:

- Maven: `target/generated-sources/annotations` or subdirectories inside `target/generated-sources`.
- Gradle: `build/generated/sources/annotationProcessor/java/main` or directories configured by generator tasks.

Generated sources must be handled intentionally:

- If auto-generated code needs analysis, declare the proper source root and ensure it is generated before the scanner runs.
- If you do not want to analyze generated code, configure narrow exclusions with rationale; do not exclude an entire module containing handwritten code.
- Binaries must include classes required for the analyzer to understand production code.
- Coverage reports must use the exact class files built from sources and generated sources of the same revision.
- Do not add the same generated directory to source roots multiple times.

With libraries like Lombok, annotation processors can alter bytecode structure relative to handwritten source. Use supported compilers/plugins and keep configurations compatible with the analyzer. If the scanner reports unresolved types or cannot map lines, verify annotation processing ran before analysis and bytecode was generated properly.

## 11. CI Must Run in the Right Order and Preserve Artifacts

A safe pipeline order for a Java project typically is:

1. Check out the exact commit and fetch sufficient SCM metadata required by the scanner.
2. Restore appropriate dependency caches, without reusing stale compiled outputs of unclear provenance.
3. Clean and compile production/test sources.
4. Run tests with the JaCoCo agent or corresponding coverage mechanism.
5. Generate the JaCoCo XML report once execution data is written.
6. Run the scanner on the exact source roots, binaries, classpaths, and reports.
7. Wait for analysis/Quality Gate completion and publish status tied to the commit.

```mermaid
flowchart TD
    A[Checkout commit] --> B[Resolve dependencies]
    B --> C[Clean and compile Java]
    C --> D[Production/test class files]
    D --> E[Run tests with JaCoCo agent]
    E --> F[Execution data]
    D --> G[Generate JaCoCo XML]
    F --> G
    H[Source roots and dependency classpath] --> I[Java scanner]
    D --> I
    G --> I
    I --> J[Findings and coverage import]
    J --> K[Quality Gate]
```

If build and scanner run in two separate jobs/containers, transfer all required artifacts:

- Source checkout or source artifact at the exact commit.
- Production and test compiled classes if needed by the scanner.
- Dependency/classpath metadata or required JARs.
- JaCoCo XML reports.
- Scanner configuration and commit/branch/PR metadata.

Preserve relative directory structure or update configuration consistently when downloading artifacts. Do not generate reports in workspace A and run the scanner in workspace B with different source paths without checking mapping. On Linux CI runners, paths are case-sensitive; paths that work on Windows can fail on Linux if folder or package casing is wrong.

## 12. Relative Paths, Base Directory, and Workspace

A path such as `target/classes` or `build/reports/jacoco/test/jacocoTestReport.xml` is typically resolved relative to the project/module base directory used by the scanner. In multi-module builds, base directories may differ between the root project and individual modules.

Before running the scanner, verify:

- What is the CI job's working directory?
- Is the scanner project base directory the repository root or a submodule?
- Which base directory are source paths and report paths relative to?
- Do files exist at the exact paths when the scanner runs?
- Is the workspace mounted or checked out at a different path than in the build job?
- Are there casing or path separator differences between local and CI?

In properties, relative paths are usually more portable across workspaces than absolute paths. If absolute paths are used, ensure the scanner runs in the same environment/path or configuration is updated after artifacts are downloaded. Never put personal machine paths such as `C:\Users\...` into shared CI configuration.

### Pre-Scanner File Checks

A simple verification step can confirm essential artifacts exist:

```bash
test -d target/classes
test -d target/test-classes
test -f target/site/jacoco/jacoco.xml
```

This is only an example for a default Maven module. For Gradle or custom outputs, substitute the exact verified paths. Checking existence alone does not prove valid content; inspect timestamps, commit/build metadata, test logs, and report generation logs.

## 13. Maven Scanner Configuration Example in CI

A conceptual pipeline can execute:

```yaml
steps:
  - name: Checkout
    run: checkout_repository_at_requested_commit

  - name: Build, test and coverage
    run: mvn clean verify

  - name: Verify analysis inputs
    run: |
      test -d target/classes
      test -f target/site/jacoco/jacoco.xml

  - name: Static analysis
    run: mvn sonar:sonar
```

Step names and scanner commands only illustrate sequence. Configure plugins, tokens, server URLs, and permissions in the CI secret store per organizational policy; never write tokens directly into YAML files or logs. If the Maven scanner goal is already bound into the build command, avoid running analysis twice on the same commit without reason.

With Gradle, a similar sequence can be:

```yaml
steps:
  - name: Checkout
    run: checkout_repository_at_requested_commit

  - name: Build, test and coverage
    run: ./gradlew clean test jacocoTestReport

  - name: Verify analysis inputs
    run: |
      test -d build/classes/java/main
      test -f build/reports/jacoco/test/jacocoTestReport.xml

  - name: Static analysis
    run: ./gradlew sonar
```

Scanner task names depend on the configured Gradle plugin. If the project uses the scanner CLI, invoke the corresponding CLI command once build outputs are ready.

## 14. Diagnosing When the Scanner Misses Sources, Binaries, or Reports

| Symptom | Possible Cause | Verification and Resolution |
|---|---|---|
| Java analysis reports missing binaries | Not compiled yet or `sonar.java.binaries` points to wrong path | Run build before scanner; verify directory has `.class` files; fix binary path |
| Unresolved type/symbol | Missing dependency classpath, module binaries, or generated classes | Check compile classpath, `sonar.java.libraries`, module dependencies, and annotation processing |
| Coverage is 0 despite tests passing | XML not generated/imported, wrong report path, or report fails to map sources | Check JaCoCo task, XML existence, import logs, package/sourcefile, and source roots |
| Scanner reports report not found | Relative path mismatches base directory or report in another job | Print working directory, check paths before scanner, and download artifacts to expected locations |
| Some modules have coverage, others do not | Missing report/module mapping or aggregate report omits modules | Check source roots, execution data, class directories, and aggregate config |
| Findings appear on wrong lines or fail to link source | Sources and binaries from different commits; line metadata stripped | Clean build, check commit, and verify compiler debug information |
| Generated code creates many unintended findings | Generated sources unintentionally placed in scope | Check source roots/exclusions and generation ordering before analysis |
| Report is valid yet coverage unchanged | Empty execution data, tests did not hit classes, or report used different classes | Check JaCoCo agent, test JVM, class IDs, and compile/report timing |
| Linux CI fails while local Windows works | Casing mismatch, absolute paths, or different workspace layout | Use relative paths, check uppercase/lowercase, and verify job working directory |
| Coverage drops sharply after config change | Scope, exclusions, source mapping, or scanner version changed | Compare file lists and denominators before/after; record config version |

### Reading Logs in Order

When investigating, do not start by changing Quality Gate thresholds. Check in sequence:

1. Did the build compile the right modules successfully?
2. Did tests actually run, and was the JaCoCo agent attached to the test JVM?
3. Was execution data written?
4. Was the XML report generated after tests, and does it contain package/sourcefile data?
5. Did the scanner find the report at the right base directory?
6. Do source roots and binaries match packages/files in the report?
7. Do scanner logs confirm the report was imported and coverage files were matched?
8. Are commit SHA, branch, baseline, and scanner version accurate?

If a step is missing, keep coverage results in an unevaluated or error state per policy. Never treat an unimported report as 100% coverage or zero findings.

## 15. Checking Consistency Between Source, Classes, and Reports

Before accepting analysis results, ensure three conditions:

**Same revision:** sources, compiled classes, and JaCoCo reports are produced from the same commit. Do not use old `target/classes` or `build/classes` after sources changed.

**Same module mapping:** packages and source files in reports map to the source root of the exact module. In multi-module builds, do not import module A's report into module B's source tree.

**Same build configuration:** JDK, compiler options, annotation processors, test tasks, exclusions, and scanner settings are recorded. Changing these factors can change metrics even when source diffs are small.

A useful management practice is attaching metadata to CI artifacts:

```yaml
analysis_inputs:
  commit_sha: "<commit-sha>"
  build_tool: maven
  java_version: "<jdk-version>"
  module: payment-service
  source_roots:
    - src/main/java
    - src/test/java
  production_binaries: target/classes
  test_binaries: target/test-classes
  coverage_report: target/site/jacoco/jacoco.xml
  scanner_version: "<scanner-version>"
```

This is illustrative metadata for artifact traceability; it is not mandatory scanner configuration. Do not record secrets in metadata. Store actual values in a way suited to the CI system and artifact store.

## 16. Connecting to Quality Gates and New Code

Quality Gates can check coverage on new code, but only when reports are imported properly and the baseline accurately identifies new code. In a Java project, renaming packages, moving source roots, refactoring, or changing module structures can alter path mapping.

When new code coverage changes unexpectedly:

- Confirm the PR's source diff and target commit.
- Check whether new/moved files were detected accurately.
- Cross-check packages and sourcefiles in JaCoCo XML.
- Verify the report was created from the right compiled classes.
- Check exclusions and generated sources.
- Compare scanner/profile versions and baseline configuration.

Do not lower coverage thresholds to work around a mapping error. Fix paths, build tasks, or artifact flow so metrics reflect the code intended to be measured. If data is incomplete, the gate must show `Not evaluated`, `Unknown`, or an equivalent status instead of `Passed`.

## 17. Java CI Integration Checklist

- [ ] Production and test source roots are accurately defined.
- [ ] Production/test compiled classes are created from the exact commit.
- [ ] Java analyzer receives the right binaries and dependency classpath.
- [ ] Annotation processing and generated sources run before the scanner when needed.
- [ ] JaCoCo agent is attached to the JVM running tests.
- [ ] Execution data is written and JaCoCo XML is generated after tests.
- [ ] XML reports are created from matching class files and source roots.
- [ ] Scanner imports the right report paths relative to the module's base directory.
- [ ] Multi-module reports neither omit nor double-count modules.
- [ ] CI workspace preserves sources, binaries, libraries, and reports if build/scan run in separate jobs.
- [ ] Paths work on the CI operating system, including casing.
- [ ] Sources, binaries, reports, baselines, and scanner versions are tied to the exact commit.
- [ ] Logs confirm reports were imported and coverage was mapped.
- [ ] Quality Gate does not treat missing data or import failures as Passed.

## 18. Practical Guidelines

- Separate source roots, compiled binaries, dependency classpaths, and coverage reports.
- Use actual Maven/Gradle outputs instead of assuming every project follows default layouts.
- Compile and run tests before the scanner analyzes Java code.
- Generate JaCoCo XML from matching execution data, class files, and sources of the same revision.
- Ensure packages/sourcefiles in XML map back to the source tree of the right module.
- For multi-module builds, choose explicitly configured per-module or aggregate reports and avoid duplicate imports.
- Handle generated sources intentionally without duplicating source roots or applying overly broad exclusions.
- Preserve sources, binaries, libraries, and reports when build and analysis run in different jobs.
- Check base directories, workspaces, and path casing in the actual CI environment.
- Investigate paths and artifacts before changing coverage thresholds or Quality Gates.

Accurate Java integration requires sources, bytecode, classpaths, and coverage reports to describe the same traceable build. When paths are aligned per module, JaCoCo XML is generated and imported at the right time, and the scanner has sufficient binaries and dependencies, continuous inspection can deliver trustworthy findings and metrics for the Quality Gate to evaluate commits or PRs.
