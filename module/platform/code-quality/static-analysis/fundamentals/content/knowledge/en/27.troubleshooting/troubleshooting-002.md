# Incomplete Results Due to Parse Errors, Missing Dependencies, or Unsupported Versions

A Java static analysis report can look very clean because it has no warnings, yet the reason is sometimes that the analyzer **could not read part of the program**. The parser might not understand the Java syntax in use; the classpath might be missing a library; the compiler or bytecode might exceed the version supported by the tool; or generated sources might not exist yet when the analyzer runs. In such cases, a low or zero finding count **does not prove the source code is safe**.

This lesson belongs to the **Troubleshooting** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. It focuses on recognizing incomplete results caused by parse errors, missing dependencies, and incompatible versions; distinguishing source errors from analysis-environment errors; collecting evidence; fixing the right layer in Gradle/Maven/IDE/CI; and deciding when a run must be marked partial or failed.

**Core principle:** A finding is only meaningful when you know the analyzer processed the right inputs and target scope. **Unable to analyze** is completely different from **analyzed and found no issues**.

## 1. Recognizing Symptoms of Incomplete Results

Common signs:

- The report has unusually few findings after changing JDK or dependencies.
- A module has source changes, yet the count of analyzed classes/methods is 0.
- Logs show `cannot find symbol`, `package ... does not exist`, or `ClassNotFoundException`.
- The parser reports errors at `record`, `sealed`, pattern matching, text blocks, or other newer syntax.
- The analyzer reports an unsupported class-file major version.
- Some files appear in the build yet are missing from the analysis manifest.
- Generated sources do not exist yet when the analyzer starts.
- A task is skipped, times out, or fails, yet the pipeline still produces an empty report.
- The IDE reports type resolution errors while CLI runs fine, or vice versa.
- The report states the scan completed, yet logs show many skipped files or unresolved types.

Some signs do not by themselves prove an analyzer bug. For example, `cannot find symbol` can be a real error in the source. You must determine whether **the error originates from the program, build configuration, environment, or the analyzer itself**.

## 2. Distinguishing Critical States

| State | Meaning | Can We Conclude “No Findings”? |
| --- | --- | --- |
| **Complete** | Analyzer processed the entire committed scope without errors causing significant coverage loss | Yes, within rule/model limits |
| **Partial** | Part of the sources/classes/methods were not analyzed or were analyzed with missing information | No |
| **Failed** | The analysis process did not produce valid results or stopped before finishing | No |
| **Skipped / Not run** | Task/rule/module was not executed | No |
| **Unknown** | Insufficient logs/metadata to confirm completion level | No |

Some products only emit an exit code and a report without an explicit `Partial` status. In that case, the team must infer it from task logs, file counts, skipped paths, unresolved symbols, timeouts, and manifests.

**Do not automatically assign Complete just because the process exited with code 0.** Tools can be configured to ignore certain errors or continue with partial results.

## 3. Classifying Errors Before Fixing

| Category | Typical Symptoms | Layer to Inspect |
| --- | --- | --- |
| Source syntax error | Parser/compiler reports syntax error | Java source and compiler |
| Unsupported language syntax | Parser does not understand syntax valid for the project's source level | Analyzer parser/version and source level |
| Missing dependency | Cannot resolve type/package/class | Build dependencies and classpath/module path |
| Generated source missing | Generated types do not exist at scan time | Task ordering/annotation processing |
| Unsupported JDK/compiler | Plugin fails to load, compiler API/linkage error | JDK runtime, compiler JDK, plugin |
| Unsupported bytecode | Class-file version/attribute unreadable | Bytecode analyzer and input artifact |
| Wrong scope | Module/source set/path excluded from scan | Include/exclude and task configuration |
| Analyzer failure | Internal exception, crash, timeout | Tool version, resource budget, logs |
| Report failure | Scan finished, yet export/merge errored | Reporter, permissions, schema, CI upload |

Do not start by disabling rules or suppressing findings. First identify **what the analyzer failed to read, why, and what the impact scope is**.

## 4. Parse Errors: Invalid Syntax or Unsupported Parser?

A parse error can have two very different causes:

1. **The source is genuinely invalid** according to the project's compiler/source level.
2. **The source is valid for the Java compiler in use, yet the analyzer parser does not support** that syntax yet.

Source example:

~~~java
record UserId(long value) {}
~~~

`record` is Java syntax supported from Java 16 onward. If the project compiles with an appropriate JDK/source level while the analyzer uses an older parser, the parser may error on this keyword.

Similarly, `sealed` classes, pattern matching, text blocks, switch expressions, or newer language features can cause errors if the analyzer does not support the corresponding source level.

### How to Distinguish

- Compile using the project's exact toolchain.
- Check `source`, `target`, or `--release`.
- Check the parser/analyzer version and supported Java matrix.
- Use a small fixture containing only the syntax being reported as an error.
- Compare the compiler's error with the analyzer's error.
- Check whether the analyzer enables corresponding preview features if the source actually uses a preview feature.

If `javac` also rejects the source, fix the source/build configuration first. If `javac` accepts it while the analyzer rejects it, examine analyzer compatibility.

## 5. Do Not Confuse Source Level with the JDK Running the Analyzer

A project can run the Gradle daemon on JDK 21, compile sources with a JDK 17 toolchain, and run an analyzer plugin on JDK 21. There are at least three distinct conditions:

- **Analyzer runtime JDK:** the JVM launching the tool.
- **Compiler JDK:** `javac`/ECJ processing the source.
- **Source language level:** the set of syntax allowed in source.

An analyzer can run on JDK 21 while its parser only supports source level 17. Conversely, a parser might understand source level 21 while the plugin cannot run on the build's runtime JDK.

Record these versions separately rather than writing a generic “Java 21”.

## 6. Parse Errors Due to Encoding or Input Files

Not every parse error involves new syntax. Other causes include:

- Build and analyzer use different encodings.
- A file contains bytes invalid for the configured encoding.
- Source was truncated or partially written while a generator was running.
- A file was read from a stale temporary directory.
- Line endings or Unicode escapes were processed differently.
- The parser received a template file or non-Java file as Java source.
- Misconfigured source roots caused the analyzer to read the wrong artifact.

For example, a Vietnamese character in a comment or string literal can fail if the compiler and analyzer use different encodings. In Maven, encoding is typically declared via project/build properties; in Gradle, encoding must be configured consistently on compile tasks and on the analyzer if the tool has its own option.

### How to Check

1. Identify the exact file and byte range reported in the error.
2. Check the actual encoding and the declared encoding.
3. Compare the file on disk with the file the analyzer actually read if the tool has a manifest.
4. Check whether the file finished being written by the generator before the scan.
5. Test a small fixture with the same characters/syntax.
6. Do not change repository-wide encoding if only one file has malformed data; find the origin of that file first.

## 7. Parser Recovery Can Produce Incomplete Results Without Halting

Some parsers attempt **error recovery**: upon hitting unrecognized syntax, they create an error node or skip a region to keep reading the file. This helps IDEs because developers still get some diagnostics while typing incomplete code.

However, recovery can lose type resolution in surrounding regions, method CFGs, call graph edges, data-flow facts through the errored expression, and findings requiring full AST understanding and exact source locations.

Example:

~~~java
final class AccountService {
    int balance(Account account) {
        return account.getBalance()
            .transformNewSyntaxHere();
    }
}
~~~

This is merely an illustrative snippet of an expression the parser does not understand. If the parser skips part of the expression, downstream rules may fail to build accurate data flow.

**Do not treat “the parser kept running” as proof the file was fully analyzed.** Check how the analyzer records recovered nodes, parse diagnostics, or skipped methods.

## 8. `cannot find symbol` Can Be Source Error or Missing Classpath

Example:

~~~java
import com.example.payment.Money;

final class InvoiceService {
    Money total(Money subtotal) {
        return subtotal;
    }
}
~~~

If the compiler reports:

~~~text
package com.example.payment does not exist
cannot find symbol: class Money
~~~

Possible causes:
- The dependency containing `Money` is not declared.
- The dependency is only on the runtime classpath, missing from the compile classpath.
- A module dependency is undeclared.
- The build profile containing the dependency is not active.
- The analyzer runs with a different classpath than the compiler.
- Dependency resolution failed or the artifact was not downloaded.
- The source module containing `Money` is not in the reactor/build graph.

It is also possible the class was genuinely deleted or the package/import is wrong. Check an independent build before concluding a missing dependency.

## 9. Compile Classpath, Runtime Classpath, and Analyzer Classpath

These three sets can differ:

| Classpath | Purpose |
| --- | --- |
| Compile classpath | Types required to compile source |
| Runtime/test runtime classpath | Classes required when running the application or tests |
| Analyzer classpath | Dependencies and models the analyzer needs to resolve symbols/data flow |

A tool may use the compile classpath provided by the build or require separate configuration. Some bytecode analysis tools need additional libraries and dependency artifacts to resolve calls.

For example, a dependency declared as `runtimeOnly` while source directly imports a class from it: the compiler cannot resolve it because the class is not on the compile classpath. Conversely, the analyzer might need a model for a library that only appears at runtime.

**Do not blindly put every dependency onto every classpath.** Doing so can mask real configuration errors, cause version conflicts, or cause the analyzer to resolve the wrong overload/type.

## 10. Transitive Dependencies and Version Conflicts

A module may depend on A, and A depends on B. If B is not resolved or a version conflict selects an incompatible version, the analyzer may lack types or read the wrong API.

Common causes:
- Dependency declared in the wrong scope/configuration.
- Version overridden in dependency management.
- An exclusion accidentally dropped a transitive artifact.
- Two versions of the same library appear together.
- Repository credentials or mirror failed.
- Dependency exists only in another profile.
- Gradle variant/attribute resolution picked an unsuitable variant.
- Maven reactor did not build the module containing the dependency.
- Offline mode lacks the needed artifact in cache.

Symptoms can include `NoClassDefFoundError`, `ClassNotFoundException`, `NoSuchMethodError`, `cannot access ...`, types resolving in the IDE but not in CI, or the analyzer and compiler choosing two different versions.

You must inspect the **resolved dependency graph**, not just dependency declaration files.

## 11. Annotation Processors and Unready Generated Sources

Some types are not written directly but generated during the build: mapper implementations, metamodels, builders/adapters, API clients from OpenAPI/schemas, framework registries, and serialization helpers.

If the analyzer runs before annotation processing, it may report missing types or skip generated methods.

~~~mermaid
flowchart TD
    A["Java source + annotations"] --> P["Annotation processing / generator"]
    P --> G["Generated source"]
    A --> C["Compile"]
    G --> C
    C --> B["Bytecode"]
    G --> S["Source analysis"]
    B --> K["Bytecode analysis"]
~~~

Determine whether the analyzer runs on pre-generator source, post-generator source, post-compile bytecode, or both source and bytecode.

Check:
- Is the generated source task a dependency of the analyzer task?
- Does the compiler actually run annotation processors?
- Does the analyzer include generated source directories?
- Is generated source in the right source set/module?
- Is bytecode output freshly generated after the generator?

Do not fix this by excluding every file reporting missing generated types. Fix task ordering or declare the generated sources/classpath properly.

## 12. Unsupported JDK/Compiler

A plugin deeply integrated with `javac` may depend on compiler APIs or internal classes. When changing JDKs, errors can occur before rules run: plugin fails to load, `NoSuchMethodError` or `NoClassDefFoundError`, module access errors, `IllegalAccessError`, classloader conflicts, compiler plugin discovery failure, or disabled checkers.

Separate:
1. The JDK used to run the build.
2. The JDK toolchain used to compile.
3. Compiler implementation/version.
4. Source/target/release.
5. Analyzer/plugin version.
6. JDK versions officially supported by the tool.

If a plugin only supports a certain JDK range, do not assume it works on a newer JDK simply because it starts up on a simple project.

## 13. Unsupported Bytecode Version

Bytecode analyzers read `.class` files or JARs. If classes are compiled with a JDK newer than what the analyzer supports, errors like these can occur:

~~~text
Unsupported class file major version ...
Unsupported class-file version ...
Failed to parse class ...
~~~

This is a bytecode reading error, distinct from a source syntax error.

### Verifying Class-File Version

You can use `javap` from the corresponding JDK:

~~~powershell
javap -verbose -classpath build/classes/java/main com.example.AccountService
~~~

In the output, inspect the class file version section. The command and classpath must point to the exact artifact being scanned by the analyzer.

An analyzer might be able to read a new class-file version yet not fully understand new attributes/instructions. Therefore, check the tool's compatibility matrix rather than merely testing whether the file opens.

## 14. Multi-Release JARs and Module Path

A dependency can be a **multi-release JAR**, containing multiple class implementations for different Java runtimes. An analyzer might read the base entry, read the corresponding versioned entry, read multiple entries if configuration is unclear, or pick the wrong variant due to runtime/release mismatch.

This can make type resolution or findings differ.

The Java Module System also creates differences between classpath and module path:
- Module not `requires`-ed.
- Package not `exports`-ed.
- Different readability/accessibility.
- Analyzer running outside module context.
- Module descriptor ignored or mishandled.

When encountering `module not found`, `package is not visible`, or access errors, inspect the **module path, module graph, and compiler flags** rather than just adding JARs to the classpath.

## 15. Preview Features and Source Release Must Be Consistent

Some Java language features are released as previews in a JDK version. The build may need corresponding preview flags and matching compiler/runtime versions.

If source uses a preview feature:
- Record the exact JDK version.
- Check compiler preview flags.
- Check runtime/test flags if running that code.
- Verify the parser/analyzer supports the preview feature of that exact release.
- Do not assume the parser supports a preview feature just because it supports the next Java release.

When a tool reports a parse error on preview syntax, check build flags first before concluding the tool lacks support.

## 16. Errors Appearing Only in IDE or Only in CI

| Symptom | Possibilities to Check |
| --- | --- |
| IDE resolves, CI reports missing type | IDE uses different classpath/index; CI lacks dependency/profile |
| CI passes, IDE reports parse error | IDE language level/parser differs |
| CLI scans fully, IDE misses findings | IDE scans only open files or uses stale index |
| IDE has findings, CLI does not | Rule profile, JDK, scope, or suppression differs |
| Developer machine passes, CI fails | Different JDK/build tool/dependency cache |
| CI report empty after fast build | Analyzer task skipped or stale cached output |

Do not compare by looking only at warning lines. Collect the **effective configuration** in both environments: JDK, source level, classpath, rule profile, source roots, generated paths, and analyzer version.

## 17. Gradle: Collecting Evidence on Tasks and Dependencies

The commands below are common starting points; task/configuration names must be adjusted to the project.

~~~powershell
# Check Gradle/JVM currently in use.
.\gradlew.bat --version

# List relevant tasks.
.\gradlew.bat tasks --all

# Inspect compile dependencies of a module.
.\gradlew.bat :app:dependencies --configuration compileClasspath

# Inspect test compile dependencies.
.\gradlew.bat :app:dependencies --configuration testCompileClasspath

# Run analysis/build task with verbose logs.
.\gradlew.bat :app:clean :app:check --info --stacktrace
~~~

If using toolchains, check the `java.toolchain` configuration and `JavaCompile` tasks. For analyzers with dedicated tasks, confirm that task actually runs and receives the right sources/classpath.

You can use `dependencyInsight` to see why a version was selected:

~~~powershell
.\gradlew.bat :app:dependencyInsight --dependency jackson-databind --configuration compileClasspath
~~~

Dependency/module names in the example are illustrative. Substitute the actual missing or conflicting artifact.

**Do not treat `tasks --all` or `--dry-run` as proof the analyzer analyzed sources.** They only help understand the task graph; you must run the actual task and check logs/reports.

## 18. Maven: Checking Effective Configuration and Dependency Tree

~~~powershell
# Maven version and the JDK Maven is using.
mvn -version

# Project dependency graph.
mvn -pl app dependency:tree

# Effective POM after merging parents/profiles.
mvn -pl app help:effective-pom

# Build module and dependent modules in reactor.
mvn -pl app -am clean verify -DskipTests
~~~

The last command is only an illustrative build; if an analyzer goal is bound to the lifecycle, it may run according to configuration. Do not assume `verify` always invokes every analyzer.

Check compiler plugin and `release/source/target`; active profiles; annotation processor paths; dependency scopes; parent POM/pluginManagement; reactor modules; plugin executions; properties used to skip analyzers; and the JDK actually running Maven.

If the error occurs in only one module, use `-pl` to isolate while keeping dependent modules with `-am` when appropriate.

## 19. Dependency Resolution Failures Due to Repository or Environment

A dependency can be declared properly yet fail to download:
- Repository unreachable.
- Expired credentials.
- Misconfigured proxy/TLS.
- Artifact deleted or repository mirror out of sync.
- Offline mode enabled.
- Local cache contains stale metadata.
- Version or classifier does not exist.

In this case, do not add a random JAR to the classpath to “get past it”. Verify artifact coordinates and version, selected repository, original resolution error, credentials/proxy per project policy, checksum and artifact source, and whether the lockfile/dependency management needs updating.

Do not disable checksum verification or switch to untrusted repositories just to make the analyzer run.

## 20. When the Analyzer Lacks Dependencies While the Compiler Succeeds

This often happens when the analyzer has its own classpath or needs external models beyond the compiler.

Examples:
- Build compiles source successfully.
- Analyzer reports failing to resolve a framework library.
- Interprocedural rules cannot follow calls into the framework.
- Some findings are tagged `unknown` or lack method summaries.

Check whether the plugin receives the compile classpath, test compile classpath, runtime dependencies if rules require them, module path, generated classes, external annotation/model libraries, and source roots/source jars when the tool needs source mapping.

Some analyzers intentionally use **stubs/models** instead of reading all dependency bytecode. In that case, verify the model covers the APIs/semantics needed by the rules. Adding every JAR is not always the right solution.

## 21. Unknown Types and Degraded Abstract Analysis

When missing types or method bodies, an analyzer may substitute abstract values such as `unknown`, top value, or a default summary. Depending on the algorithm, this can produce extra conservative warnings, skip analysis paths, fail to determine nullness/taint, lose call graph edges, assign low finding confidence, or mark methods as unanalyzed.

Do not assume `unknown` is always safe or always dangerous. Check tool semantics and specific logs/reports.

For example, if the analyzer does not understand a wrapper:

~~~java
final class InputWrapper {
    static String value(javax.servlet.http.HttpServletRequest request) {
        return request.getParameter("name");
    }
}
~~~

If the source model does not declare this method as an untrusted source, the taint engine may not start tracing. This is a **model coverage gap**, different from a parser error or missing JAR.

## 22. Distinguishing Analyzer Errors from Source Errors

| Question | If the Answer Is “Yes” |
| --- | --- |
| Does the build compiler reject the source? | Investigate source/compiler configuration |
| Compiler passes yet analyzer parser fails? | Investigate parser/source-level support |
| Is the type on the build classpath? | If not, fix dependency; if yes, compare analyzer classpath |
| Did generated sources exist before scan? | If not, fix task ordering |
| Does analyzer support JDK/class-file version? | If not, upgrade tool or use a supported toolchain |
| Did the task actually run? | If not, fix build/CI activation |
| Are files/methods skipped or unresolved? | Determine coverage gap and impact |
| Report has raw findings yet UI is empty? | Investigate filters/baseline/reporting |

A real parse error can be a bug in the source. However, if only the analyzer fails to understand a valid feature, do not modify source by lowering the language level just to work around the parser unless that is an intentional compatibility decision.

## 23. Ordered Triage Workflow

When a report is incomplete:

1. **Preserve evidence:** raw report, logs, exit code, tool/JDK versions, commit.
2. **Determine scope:** modules, source sets, generated paths, bytecode artifacts.
3. **Check task:** did the analyzer actually run?
4. **Check compiler:** did the build compile successfully with the right toolchain?
5. **Classify parse:** invalid syntax, wrong encoding, or unsupported parser?
6. **Check dependencies:** compile classpath, analyzer classpath, module path, and resolved versions.
7. **Check generated sources:** did generators/annotation processors run before the analyzer?
8. **Check versions:** analyzer runtime, compiler JDK, source level, class-file version.
9. **Measure completeness:** files/classes/methods analyzed, skipped, unresolved, timeouts.
10. **Fix one cause at a time:** avoid changing multiple variables, which obscures root cause.
11. **Re-run fixtures and affected modules.**
12. **Re-run the required scope and verify the report is complete.**

Do not start by increasing heap, deleting caches, or disabling rules without evidence that the cause lies there.

## 24. Creating a Minimal Reproduction

A small project helps separate parser, classpath, and plugin errors from repository complexity.

### Parse Fixture

~~~java
record AccountId(long value) {}

final class AccountLookup {
    AccountId id(long value) {
        return new AccountId(value);
    }
}
~~~

Run the compiler with the project's supported source level, the current analyzer version, a version with corresponding support if available, and the same JDK/toolchain/flags.

### Dependency Fixture

Split into two modules:
- `model-lib` containing the imported class.
- `service-app` using that class.

Run the analyzer with and without the corresponding dependency to confirm the unresolved type error.

### Generated Source Fixture

Create a small annotation processor/generator producing a class, then run the analyzer before the generator, after the generator, and compare scope/reports.

A minimal reproduction should keep the **same tool versions and flags** as the real failure. If the fixture works while the repo fails, compare effective classpath, task graph, modules, and generated source manifest.

## 25. Verifying Results After Fixing

A re-run is only considered reliable when:
- The parser no longer has errors dropping target sources.
- Dependency/type resolution is sufficient for relevant rules.
- JDK/compiler/source level/class-file version are within the support matrix.
- Generated sources/bytecode are ready.
- The task ran on the right scope.
- There are no significant skipped/timeout/unresolved items, or they have been evaluated.
- The report was exported and read successfully.
- A positive fixture still produces the expected finding.
- A negative fixture produces no false findings.
- Old findings are updated/resolved properly after the root cause is fixed.

**Do not only check that the finding count went back up.** Verify the exact files/methods/rules that previously went unanalyzed.

## 26. Incomplete Runs and Quality Gates

A CI pipeline must clearly decide how to handle cases where the analyzer cannot complete.

| Policy | Behavior | Risk |
| --- | --- | --- |
| Fail-open | Build still passes, yet report must record incomplete and raise alert/escalation | May release uninspected code |
| Fail-closed | Build fails if analyzer does not complete as required | May block releases due to infra/tool failures |
| Scoped fallback | Run another analyzer or full scan on supported scope | Can be time-consuming and requires result mapping |
| Manual approval | Responsible person evaluates time-bounded exception | Requires clear owner and evidence |

For critical security rules, a partial report should not be displayed as a clean scan. If policy allows fail-open for availability, record the **coverage gap**, approver, and remediation deadline.

### Distinguishing Exit Codes

- Exit code 0 may only mean the task detected no build-blocking errors.
- Non-zero exit codes can come from findings, build errors, parser errors, or report errors.
- Some tools have dedicated codes for timeouts or incomplete scans.
- CI wrappers can mask the original exit code.

Read tool logs and task outcomes, not just the green/red status of the pipeline.

## 27. Cache Is Not a Fix for Dependency/Version Mismatch

Clearing cache can sometimes help if the analyzer holds stale state, yet:
- It does not add missing dependencies.
- It does not make the parser understand new syntax.
- It does not upgrade class-file support.
- It does not fix task ordering.
- It does not resolve JDK/compiler API incompatibility.

If cache corruption is suspected, use a clean/reset mechanism **supported by the tool**, within an isolated workspace or cache namespace. Save logs and cache identity before resetting if investigation is needed.

Do not arbitrarily delete machine-wide caches or dependency repositories; doing so can destroy evidence and create further resolution errors.

## 28. Prevention with Compatibility Matrices and Fixtures

A team maintaining analyzers long-term should maintain:
- A matrix of JDK runtime/compiler/source level/bytecode.
- A matrix of Gradle/Maven and plugin versions.
- Positive/negative parser fixtures.
- Dependency resolution fixtures.
- Generated-source ordering tests.
- Bytecode fixtures at supported class-file versions.
- Custom model/rule fixtures.
- Tests for incomplete scans and CI gates.
- Verification after every JDK/analyzer/build tool upgrade.

When upgrading versions, change one controllable variable at a time:
1. Keep JDK, upgrade analyzer.
2. Keep analyzer, upgrade JDK.
3. Check build plugin/version.
4. Check dependencies/models.
5. Compare raw reports and coverage.

If multiple components must be upgraded together, create an experimental baseline and clearly record changed variables.

## 29. Case Study: Empty Report After Upgrading Java

A module upgraded its source level, added `record`, and used a new JDK toolchain. CI stayed green, yet the report dropped from hundreds of findings to near 0.

### Investigation

1. The build compiled successfully with the new toolchain.
2. Analyzer logs showed parse errors at `record`.
3. Several methods were recorded as skipped.
4. The analyzer version used a parser older than the source level.
5. The report exporter still generated a valid file with a low finding count.

### Conclusion

This is not evidence that the code became clean. The analyzer failed to fully process the source. The report must be marked **partial** or **unsupported**, and must not be used as a clean baseline.

### Remediation

- Upgrade the analyzer to a version supporting the source level.
- If no compatible version exists yet, use a supported toolchain/source profile as a temporary workaround with impact assessment.
- Retain other security checks that can run independently if they genuinely cover the artifact.
- Add a fixture with `record` to compatibility tests.
- Re-enable the quality gate only after confirming parse coverage and expected findings.

Do not downgrade the source level in production builds just to keep an old analyzer running if doing so conflicts with product requirements.

## 30. Case Study: Missing Classpath Only in CI

The IDE analyzes successfully, yet CI reports an unresolved type for an internal framework.

### Investigation

- The developer machine had the dependency in local cache.
- CI ran offline with a cache lacking the artifact.
- The analyzer task used a different configuration than the compile task.
- The report had several method summaries in an unknown state.

### Conclusion

There were two independent issues: the dependency was not resolved in CI, and the analyzer classpath did not match the compile classpath. The results were incomplete.

### Remediation

- Verify repository/mirror and artifact coordinates.
- Align the exact dependency configuration.
- Check the lockfile and resolved graph.
- Re-run in a clean CI environment.
- Confirm the unresolved type count returns to expected levels.
- Use a positive fixture to prove the relevant rule is active.

Do not manually copy JARs from a developer machine into CI without verifying provenance and version.

## 31. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| An empty report means code has no bugs | The analyzer may have failed to parse or resolve types |
| Exit code 0 means scan complete | Must inspect tool semantics, logs, and coverage |
| `cannot find symbol` is always a source bug | May be missing analyzer classpath or generated source |
| Parser continuing means file was analyzed | Error recovery can drop AST/CFG/data flow |
| JDK runtime and source level are the same | They are separate compatibility dimensions |
| Tool reading class files means full bytecode support | May lack support for new attributes/instructions |
| Adding every JAR to classpath fixes errors | May mask wrong configuration or cause version conflicts |
| Generated source needs no analysis | Generated classes can still run in production |
| `clean` always fixes incomplete results | Does not fix parser/dependency/version mismatches |
| Increasing heap fixes every analyzer failure | Heap only solves certain resource errors |
| Green CI means analyzer ran | Task might be skipped or fail-open |
| Upgrading JDK while keeping analyzer is always safe | Must check source, compiler API, and class-file support |
| Suppressing parse errors is a solution | It hides coverage gaps instead of fixing the cause |
| Analyzer classpath always equals compile classpath | Some tools have separate models/runtime inputs |
| No findings means rules ran | Rules might be disabled or modules out of scope |

## 32. Self-Check Exercises with Answers

### Exercise 1. Old Parser

A project compiles successfully with `record`, yet the analyzer reports a syntax error on this keyword.

**Answer:** Check analyzer parser/source-level support. This may be unsupported syntax rather than invalid source.

### Exercise 2. Genuinely Invalid Source

Both `javac` and the analyzer report a missing `;` in the same file.

**Answer:** Prioritize fixing the source/compiler error. There is no basis yet to blame parser compatibility.

### Exercise 3. Missing Type

The analyzer reports `cannot find symbol: class Money`, yet the class is in a module dependency.

**Answer:** Compare the resolved compile classpath with the analyzer classpath, module path, and dependency version; verify the analyzer task receives the right inputs.

### Exercise 4. Generated Source

A mapper implementation is generated after the analyzer task runs.

**Answer:** Fix task ordering/dependencies or configure the analyzer to run after the generator; verify source and bytecode are scanned.

### Exercise 5. Unsupported Class File

The bytecode analyzer reports `Unsupported class file major version`.

**Answer:** Determine which JDK compiled the class and the analyzer's compatibility matrix; upgrade the tool or use a supported version.

### Exercise 6. IDE and CI Differ

The IDE resolves framework types while CI reports them unresolved.

**Answer:** Compare JDK, active profiles, resolved dependencies, local cache, proxy/repository, and analyzer classpath.

### Exercise 7. Empty Report Yet Task Skipped

The build passes, and the analyzer task has status SKIPPED.

**Answer:** This is not run, not a complete scan. Check task dependencies, skip properties/profiles, and the quality gate.

### Exercise 8. Parser Recovery

The analyzer reports a parse error yet still outputs some findings.

**Answer:** Results may be partial. Inspect affected files/methods, recovered nodes, and coverage before using the report.

### Exercise 9. Runtime JDK Differs from Compiler JDK

Gradle runs on JDK 21 and compiles with JDK 17.

**Answer:** Check plugin runtime on JDK 21 and compiler integration with `javac` 17 separately.

### Exercise 10. Transitive Dependency

A library compiles on the developer's machine, yet CI selects an older version due to dependency management.

**Answer:** Compare the resolved dependency graph, constraints/lockfiles, and `dependencyInsight` or `dependency:tree`; do not only inspect declarations.

### Exercise 11. Preview Feature

Source uses a preview feature, yet the analyzer does not recognize the syntax.

**Answer:** Check JDK release and preview flags in both compiler and parser/analyzer; preview support is typically tied to the exact release.

### Exercise 12. Module Path

The analyzer reports a package is not visible even though the JAR is on the machine.

**Answer:** Check module descriptors, `requires/exports/readability`, and how the analyzer configures module path; adding the JAR to classpath may not be right.

### Exercise 13. Multi-Release JAR

IDE and CI resolve the same dependency yet analyze different behavior.

**Answer:** Check versioned entries in the multi-release JAR and the runtime/release used to select the implementation.

### Exercise 14. Unknown Summary

The taint analyzer cannot follow flow through a framework method due to a missing model.

**Answer:** This is a model/semantic coverage gap. Add a tested model or document the limitation; do not confuse it with a parser error.

### Exercise 15. Exit Code 0

The analyzer exits with code 0, yet logs record 120 skipped methods.

**Answer:** The scan cannot be called complete if those methods belong to the committed scope. Check skip reasons and policy; the report must reflect incomplete status.

### Exercise 16. NoSuchMethodError

The analyzer plugin starts up yet errors when calling compiler APIs.

**Answer:** Suspect binary/API incompatibility or classloader conflict between plugin and JDK/compiler; check the version matrix and dependency isolation.

### Exercise 17. Manually Adding Dependencies

A developer copies a JAR into a local directory to stop the analyzer from reporting a missing class.

**Answer:** Do not treat this as a sustainable fix. Verify artifact coordinates, trusted source, and version, and bring the dependency into controlled build resolution.

### Exercise 18. Clean Build

After `clean`, the analyzer still gives a parse error on new Java syntax.

**Answer:** Clean does not upgrade the parser. You need a supporting analyzer version or a supported toolchain option with impact assessment.

### Exercise 19. Sudden Drop in Reports

After upgrading JDK, finding counts drop by 95%, while scan logs contain unsupported class warnings.

**Answer:** Mark results incomplete/unsupported, identify unreadable classes, and do not update the baseline as if bugs were fixed.

### Exercise 20. CI Decision

The analyzer lacks a dependency in a security-critical module, yet the pipeline fails open.

**Answer:** Record the coverage gap, owner, artifact/dependency to fix, and deadline. Per risk policy, use fail-closed or controlled manual approval for that module; do not display the scan as clean.

## 33. Quick Reference Workflow

~~~text
1. Preserve raw report, logs, exit code, and toolchain metadata.
2. Identify affected modules/source sets/artifacts.
3. Confirm the analyzer task actually ran.
4. Compare compile results with parser/analyzer results.
5. Classify as syntax, encoding, classpath, generated source, or version.
6. Check JDK runtime, compiler JDK, source level, and class-file version separately.
7. Verify resolved dependencies and analyzer classpath/module path.
8. Check skipped files/methods, unresolved types, and timeouts.
9. Fix one cause at a time, without suppressing to hide errors.
10. Create a minimal reproduction if root cause is unclear.
11. Re-run fixtures and affected modules.
12. Mark complete only after coverage and report are verified.
~~~

## 34. Key Takeaways

A Java static analysis report is only trustworthy when the analyzer **can read the source/bytecode, resolve required dependencies, and supports the corresponding language/compiler version**. Parse errors can stem from invalid source or an old parser; type resolution errors can come from dependencies, classpath, module path, or generated sources; bytecode errors can come from class-file versions exceeding the analyzer's capability.

When results are anomalous, distinguish **Complete, Partial, Failed, Skipped, and Unknown**. Collect raw logs and metadata, identify the right fault layer, inspect JDK runtime/compiler/source level/class-file version separately, and re-run on the same scope with positive/negative fixtures. Do not treat exit code 0, an empty report, or a green build as proof of a complete scan.

In the IDE, build, and CI, the critical question is: **“Which files, classes, and methods were actually analyzed; which parts were skipped or unresolved; and does the tool support the exact language, dependencies, and bytecode the project uses?”**. Answering these questions helps avoid turning a data-starved analysis run into the false conclusion that the code has no bugs.
