# Evaluating Build, JDK, Generated Code, and Extensibility Integration

Selecting a Java static analysis tool is not merely comparing rule counts or checking how many warnings appear in a demo report. A tool may detect many bug patterns yet integrate poorly with Gradle/Maven, clash with the project's JDK, skip generated sources, or lack suitable extension APIs. When that happens, teams either fail to run the tool reliably across the repository or limit it to a tiny slice of the pipeline.

Conversely, a tool that plugs effortlessly into the build yet checks only style or local trivia may fail to address nullness, data flow, bytecode, or security goals. **Smooth integration does not replace analytical power; strong analytical power does not guarantee real-world deployability.**

This lesson belongs to the **Tool Evaluation and Selection** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. Its goal is to establish evidence-based evaluation of build and CI execution, JDK/compiler/source-level/bytecode compatibility, coverage across main/test/generated/dependency code, rule/model extensibility, and stability across upgrades.

**Target outcome:** You can design a proof of concept (PoC), test critical integration conditions, document limitations, and choose tools matched to your project's architecture rather than relying on feature checklists.

## 1. Start from Project Requirements

Before comparing products, specify **which problems the team wants to control**:

| Objective | Evaluation Question |
| --- | --- |
| Correctness | Does it detect null dereferences, equals/hashCode bugs, resource leaks, or API misuse? |
| Data flow | Does it track data across method calls, fields, callbacks, and collections? |
| Security | Does it provide source/sink models for SQL, commands, paths, deserialization, or secrets? |
| Bytecode | Does it inspect classes/JARs from dependencies or compiled outputs? |
| Architecture | Does it enforce dependency directions, layering, and API conventions? |
| Maintainability | Does it offer rules for complexity, duplication, naming, or API design? |
| Developer feedback | Does it deliver fast feedback in IDEs and PRs? |
| Governance | Does it support baselines, suppressions, ownership, reporting, and quality gates? |

One tool does not need to do everything well. You can pair a javac-integrated checker for bug patterns, a bytecode analyzer for JVM-level defects, a source analyzer for structural conventions, and a dedicated SAST tool for taint. Evaluate whether the **combined toolchain meets objectives without excessive operational cost**.

Distinguish four questions:

1. **Can it analyze?** Can rules detect the target defect classes?
2. **Can it run?** Does the tool work with current JDKs, compilers, and build tools?
3. **Does it cover?** Does it scan the right modules, source sets, generated code, and artifacts?
4. **Is it maintainable?** Can the team configure, extend, upgrade, and triage outputs long-term?

A "yes" to the first question never substitutes for the remaining three.

## 2. Distinguish Integration Layers

~~~mermaid
flowchart TD
    S["Java source + generated source"] --> B["Gradle / Maven build"]
    B --> C["Compiler: javac or another compiler"]
    C --> K["Bytecode .class / JAR"]
    S --> SA["Source analyzer"]
    C --> EP["Compiler-integrated checker"]
    K --> BA["Bytecode analyzer"]
    SA --> R["Report aggregation"]
    EP --> R
    BA --> R
    R --> Q["Baseline / triage / quality gate"]
    Q --> CI["PR and release CI"]
~~~

Common layers:

- **Build integration:** plugins or tasks wiring the analyzer into the build lifecycle.
- **Compiler integration:** checkers running inside javac or a compiler phase.
- **Source analysis:** reading Java source/AST, sometimes with type resolution.
- **Bytecode analysis:** inspecting compiled class files or JARs.
- **Rule engine:** executing rules and semantic models.
- **Reporting integration:** exporting SARIF, XML, HTML, or proprietary formats.
- **CI governance:** comparing baselines, posting annotations, enforcing gates, and tracking issues.

When a vendor claims "Gradle support," ask **at which layer**. A tool providing a standalone post-compile Gradle task differs fundamentally from a plugin hooking into each `JavaCompile` task. Both can be useful, yet they differ in inputs, timing, and scope.

## 3. Identify Actual Compilers and Toolchains

One project may involve multiple Java versions simultaneously:

- JDK running the Gradle daemon or Maven process.
- JDK toolchain compiling the source.
- Compiler implementation: javac, ECJ, or another compiler.
- Java source language level.
- Target bytecode/class-file version.
- Runtime JDK executing tests.
- Production runtime JDK.
- JDK required to launch the analyzer or plugin.

Never write a blanket line like "project uses Java 17" and assume every component runs on JDK 17.

For example, a build might run Gradle on JDK 21, compile with a JDK 17 toolchain at source release 17, and execute tests on JDK 21. A javac plugin must match the **actual JDK 17 compiler running compilation**, while a report server may run on another JVM.

| Attribute | Meaning | Question for the Tool |
| --- | --- | --- |
| JDK runtime | JVM and libraries running the analyzer/plugin | Can the tool launch on this JDK? |
| Compiler JDK | javac actually performing compilation | Is the plugin compatible with this compiler API/version? |
| Source level | Java syntax permitted in source files | Does the parser/checker understand this syntax? |
| Target/class-file version | Bytecode version emitted | Can bytecode analyzers read this version? |
| Runtime JDK | JVM executing app/tests | Does the tool model this runtime's APIs accurately? |
| Preview features | Preview features of a specific JDK | Does the tool support parsing/analyzing them? |

## 4. JDK Compatibility Is More Than a Version Number

A tool may parse new Java syntax yet break against a new compiler API. A bytecode analyzer may read a class-file version yet miss semantics of new JDK APIs. Check separately:

1. JDK running the tool.
2. JDK compiling the code.
3. Source release and preview flags.
4. Class-file version read by the analyzer.
5. JDK APIs relied upon by rules/models.
6. Compiler internals or module-access flags required by plugins.
7. Compatibility between tool core and build integration plugins.

### Example with a javac Plugin

Tools hooking directly into javac can depend on compiler APIs or internal structures. Upgrading the JDK can break plugin discovery, module access (`--add-exports`), class loading/linkage, or shift AST/symbol behavior. A plugin might even load cleanly yet silently skip rules.

This is an **integration compatibility issue**. Never work around it by suppressing warnings in source code.

### Example with a Bytecode Analyzer

Bytecode analyzers must parse the exact class-file version, attributes, `invokedynamic`, constant pools, and structures emitted by the project's compiler. Reading the class file does not mean rules understand every new API or runtime behavior.

**PoC requirement:** compile and analyze fixtures exercising representative syntax, types, and bytecode for both the lowest and highest Java versions the project supports.

## 5. javac and ECJ Are Not Interchangeable by Default

Some tools attach to javac as compiler plugins; some source analyzers use independent parsers; IDEs may run Eclipse Compiler for Java (ECJ) or custom engines.

| Environment | What to Verify |
| --- | --- |
| javac | Compiler plugins, compiler args, module access, and version |
| ECJ | Does the tool support ECJ, or only standalone source parsing? |
| IDE compiler | Do diagnostics come from the same analyzer and rule profile as CI? |
| Forked compiler | Are plugins/dependencies forwarded into the forked process? |
| In-process compiler | Are classloaders and compiler APIs compatible? |

If a tool requires javac's `-Xplugin:...`, never assume it runs natively under ECJ. You might still run the tool via a separate source-analysis task, provided you verify **whether that mechanism preserves rule coverage**.

## 6. Gradle: Evaluating Integration Depth

Gradle can invoke analyzers in several ways:

- A plugin registers standalone analysis tasks.
- A plugin configures each `JavaCompile` task.
- An analyzer runs post-compile on class output directories.
- An analyzer scans configured source sets.
- Analysis tasks wire into `check` or custom lifecycle tasks.
- A plugin invokes an external analysis service.

A plugin claiming "Gradle support" may expose only one task; verify which phase it runs in, what inputs it consumes, and whether CI invokes it automatically.

### Evaluation Questions

1. Which Gradle versions does the plugin support?
2. Is it compatible with Gradle configuration cache and build cache?
3. Do tasks declare inputs/outputs accurately for incremental builds?
4. Can main, test, and generated code be configured independently?
5. Does it work with multi-project builds and convention plugins?
6. Does it run cleanly under the active daemon and toolchain?
7. Can it execute offline or via internal dependency mirrors?
8. Are dedicated tasks provided to export raw reports and enforce quality gates?

### Illustrative Config Example

~~~groovy
plugins {
    id 'java'
    id 'com.example.static-analysis' version 'PLUGIN_VERSION'
}

staticAnalysis {
    // PSEUDOCONFIG: DSL names illustrate intent only.
    toolVersion = 'ANALYZER_VERSION'
    sourceSets = ['main', 'test']
    failOnHighRiskFindings = true
}
~~~

This is **pseudoconfig**, not a real Gradle plugin. Replace it with the actual documented plugin and DSL of the chosen tool.

### Verifying the Task Graph

~~~powershell
.\gradlew.bat tasks
.\gradlew.bat check --dry-run
.\gradlew.bat clean check --info
~~~

These commands reveal tasks and execution order. However, `--dry-run` does not prove the analyzer processed sources; run the build and inspect logs/reports for expected rule findings.

On large builds, test a clean build, an immediate no-change re-run, a single-file edit build, a dependency/generated-source edit build, and a CI run on the exact toolchain.

## 7. Maven: Checking Lifecycle and Module Reactor

Maven plugins bind to phases like `validate`, `compile`, `test-compile`, or `verify`; the right phase depends on whether the analyzer needs source or bytecode.

| Phase | Potentially Suitable For | What to Verify |
| --- | --- | --- |
| validate | Config checks or source-level metadata checks | Are compiler symbols/classpaths needed yet? |
| compile | javac-bound checkers or source compilation | Does the analyzer run inside compiler invocation? |
| test-compile | Analyzing test sources | Are test-appropriate rules enabled? |
| verify | Scanning bytecode/artifacts or enforcing quality gates | Which artifacts and modules are scanned? |

### Illustrative POM Example

~~~xml
<plugin>
  <groupId>com.example</groupId>
  <artifactId>static-analysis-maven-plugin</artifactId>
  <version>PLUGIN_VERSION</version>
  <executions>
    <execution>
      <id>analyze-java</id>
      <phase>verify</phase>
      <goals>
        <goal>analyze</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <failOnHighRisk>true</failOnHighRisk>
    <reportFormat>sarif</reportFormat>
  </configuration>
</plugin>
~~~

This too is **pseudoconfig**. Take plugin coordinates, goals, and configuration keys from actual tool documentation.

### Maven Reactor and Modules

Check whether a parent POM pins plugin versions; whether the plugin is merely declared in `pluginManagement` or actively bound; whether every module executes the goal or only the parent; how `-pl` or `-am` alters scope; which profiles toggle the analyzer; and whether aggregated reports preserve module paths.

Aggregated reports must retain **module identity**, since two modules can each have a `UserService.java` representing distinct files.

## 8. Reproducible Builds and Dependency Resolution

Analysis tools are part of your build supply chain. If analyzer or dependency versions float, two runs on unchanged source can diverge.

Pin:

- Analyzer core version.
- Gradle/Maven integration plugin version.
- Rule packs and custom rule artifacts.
- JDK/toolchain.
- Dependency versions and lockfiles.
- Annotation processor versions.
- External models and configuration files.
- Code-generator tool versions.
- Report schema/versions where applicable.

Avoid floating versions like `latest` in critical pipelines unless upgrades are strictly gated.

### Why Does Reproducibility Matter?

Upgrading an analyzer can enable new rules, adjust matchers, shift default severities, fix bugs, or alter fingerprints. Without recorded versions, teams mistake **tool changes** for **code regressions**.

## 9. Annotation Processors and Source Generation Order

Java builds often use annotation processors to generate sources or metadata—mapper implementations, metamodels, builders, serialization adapters, framework registries, and API clients from schemas.

An analyzer must execute **after generated sources exist** if it needs to scan them. Running too early misses ungenerated files. Bytecode analyzers require compilation to finish so artifacts reflect up-to-date generated code.

~~~mermaid
flowchart TD
    A["Handwritten Java + annotations"] --> P["Annotation processing"]
    P --> G["Generated Java source"]
    G --> C["Compile generated + handwritten source"]
    A --> C
    C --> B["Bytecode output"]
    G --> S["Source analysis (if configured)"]
    B --> K["Bytecode analysis (if configured)"]
~~~

Test all three input types: handwritten sources; sources generated during the same build; and bytecode compiled from both.

A source analyzer may read handwritten files yet miss generated directories. A bytecode analyzer sees generated classes in build outputs yet may lack source paths. Both modes carry distinct trade-offs.

**Do not confuse annotation processors with analyzer plugins.** Some analyzers attach to the compiler; some run as separate plugins; some artifacts sit on processor paths without themselves being standard annotation processors.

## 10. Evaluating Generated Code by Where It Executes

Generated code is awkward to edit directly because subsequent builds overwrite it. Still, **generated code can execute in production**.

| Generated Code Type | How to Evaluate |
| --- | --- |
| Pure DTOs/accessors | Style rules may be relaxed if generators enforce fixed structure |
| API clients | Inspect network, input, authentication, and serialization handling |
| ORM/query code | Inspect SQL, transactions, and resource handling |
| Auto-generated test fixtures | Retain appropriate secret/resource/reliability rules |
| Compile-time-only sources | Assess distinct scope and runtime exposure |
| Classes packaged in production JARs | Maintain required correctness/security coverage |

Example:

~~~java
// Generated API client — illustrative example.
final class GeneratedClient {
    String endpoint(String resource) {
        return "/api/" + resource;
    }
}
~~~

String concatenation alone does not confirm path traversal or SSRF. Verify where `resource` originates, whether contracts encode/validate it, whether endpoints hit live requests, whether host/path allowlists exist, and whether the class ships in production artifacts.

**Never exclude all generated sources from security analysis merely because output files are not hand-edited.** Valid findings can be fixed via schemas, templates, generator upgrades, or wrappers/validation at safe boundaries.

## 11. Distinguishing Source Scans from Bytecode Scans

| Criterion | Source Analyzer | Bytecode Analyzer |
| --- | --- | --- |
| Input | Java source/AST | `.class`, JAR, or bytecode |
| Finding location | File, line, expression | Class, method, instruction; mappable to source |
| Generated code | Requires configured source paths | Sees compiled classes in artifacts |
| External dependencies | May need source/models | Can inspect dependency bytecode if supplied |
| Compiler specifics | Parser/type resolution | Class-file version and bytecode semantics |
| Source repairability | Direct source context | Usually requires mapping back to source |
| Execution timing | Before or during compile | After compile |

Neither is universally superior. For source bug patterns, source analysis yields rapid feedback. For compiled classes/JARs, bytecode analysis inspects actual built artifacts. Security programs often benefit from combining both.

If a source analyzer excludes `build/generated/**` while generated classes still land in `build/classes/java/main`, bytecode scans can still cover them. Conversely, if a bytecode analyzer scans only one module, classes generated in another module may still be missed.

Always document **which artifacts were scanned**, rather than stating generically that "generated code is supported."

## 12. Main, Test, and Generated Sources May Need Separate Profiles

A good tool targets modules and source sets precisely. Separate profiles should reflect actual risk:

- Main: correctness, security, nullness, resources, API contracts.
- Test: keep resource/secret/reliability checks; tune rules unsuitable for intentionally negative test fixtures.
- Generated: relax style rules impractical to edit in output; retain runtime/security checks when classes ship.

Never adopt blanket defaults like "tests = skip" or "generated = skip."

~~~java
@Test
void rejectsNullInput() {
    assertThrows(IllegalArgumentException.class,
        () -> parser.parse(null));
}
~~~

Here `null` is an intentional input testing a contract. A contract warning at that call site may be an expected diagnostic. Yet a test leaking resources or logging real credentials remains a real issue.

Check whether the tool supports includes/excludes per module/source set; separate profiles for test/generated code; rule-level overrides instead of whole-folder exclusions; counts of excluded files/classes; and scanning bytecode of generated runtime classes.

## 13. Custom Rules: Extensibility Operates at Multiple Levels

| Level | Extension Mechanism | Example |
| --- | --- | --- |
| Configuration | Enable/disable rules, thresholds, includes/excludes | Selecting severity |
| Rule parameters | Customizing API or package lists | Forbidden API lists |
| Annotations/contracts | Supplying nullness, ownership, taint metadata | Marking sources/sinks |
| External models | Describing library semantics | Sanitizers or method summaries |
| Custom rule API | Writing dedicated checkers | Banning internal API calls |
| Report integration | Mapping rules, severities, owners | SARIF/CI dashboards |
| Fix/rewrite API | Generating code actions or recipes | Migrating deprecated APIs |

Not every team needs custom rule code. If needs are limited to naming/style or API allowlists, built-in configuration suffices. If you must analyze custom contracts or data flows through internal frameworks, **models or custom checkers** become critical.

## 14. Evaluating Extension APIs: Stability and Maintenance Cost

A strong custom rule API answers:

- Are official docs and examples available?
- Is the API public/supported or tied to internals?
- Is there a versioning/compatibility policy?
- Is a test harness provided?
- Does it expose AST, types, symbols, and source positions?
- Does it provide CFG/data-flow utilities or require building them from scratch?
- Can sources/sinks/summaries be declared cleanly?
- Can rules emit diagnostics and suggested fixes?
- Does it work across all project JDK/compiler versions?
- Can custom rules be debugged and profiled?

Some plugins tap javac internals for deep visibility. That brings power at the cost of pricier JDK upgrades. When custom rules depend on internal classes, teams must budget **porting and regression-testing effort** for every toolchain upgrade.

Do not ask only "can we write a rule?" Ask **"how long will this rule survive, and who maintains it when JDK or analyzer versions change?"**

## 15. Symbol-Based Custom Rule Example

Suppose a project has this API:

~~~java
final class AuditLog {
    static void writeRaw(String value) {
        // Internal logging implementation.
    }
}

final class PaymentService {
    byte[] protect(byte[] payload) {
        AuditLog.writeRaw("payment payload");
        return payload;
    }
}
~~~

The team wants to restrict direct calls to `AuditLog.writeRaw`, requiring a redacting wrapper instead.

A custom checker can:
1. Locate method invocations in the AST.
2. Resolve the symbol to confirm it is specifically `AuditLog.writeRaw`.
3. Inspect module/package or annotation context.
4. Emit a diagnostic at the call site.
5. Suggest the approved wrapper if mapping is clear.

**Matching by method name alone is insufficient**: unrelated classes may define identically named methods. Symbol resolution prevents false matches.

Note that this checker detects **API usage**; it does not prove arguments hold secrets. If the goal is tracking sensitive data from sources to log sinks, you need taint analysis/models. A simple custom AST rule is not automatically a taint engine.

## 16. Extending via Source/Sink Models

~~~yaml
# PSEUDOCONFIG — illustrates model intent only.
sources:
  - method: "HttpRequest.getParameter"
    returns: "UNTRUSTED"

sinks:
  - method: "java.sql.Statement.executeQuery"
    argument: 0
    category: "SQL"

sanitizers:
  - method: "ProjectSqlPolicy.validateValue"
    appliesTo: "SQL_VALUE"
~~~

This is not a product-specific schema. Inspect the real model language, method signatures, overload resolution, and **sanitizer context**.

A method named `validateValue` is not universally safe across all sinks. Sanitizers must match sink contexts; HTML escaping does not parameterize SQL, and string trimming does not stop SQL injection.

Criteria for evaluating model APIs:
- Matches by full method signature/symbol or name only?
- Supports overloads, inheritance, and generics?
- Distinguishes arguments, return values, and receivers?
- Models propagation through fields/collections/callbacks?
- Includes a test harness for positive/negative flows?
- Supports versioning and source provenance?
- Can model changes be code-reviewed like source?

## 17. Fix Generation Is a Separate Criterion

A tool can excel at detection without offering autofixes. That is no flaw when rules demand domain judgment.

When assessing extensibility, separate:
- **Detection API:** creates findings.
- **Explanation API:** supplies traces and context.
- **Fix API:** proposes candidate edits.
- **Validation:** checks patch safety and semantics.
- **Workflow:** preview, apply, undo, audit.

For example, SQL injection rules may be best served by showing source → sink traces and recommending parameterized queries. If queries use dynamic identifiers, naive autofixes can break code or remain unsafe. Never score tools by autofix quantity without judging semantic safety.

## 18. Report Formats and CI Integration

Check whether the tool exports raw findings with stable rule IDs; file/module/line and logical locations; severity and confidence where available; related locations or data-flow traces; fingerprints/baseline states if supported; suppression metadata; tool version and run metadata; completeness, skipped files, and timeout details; and machine-readable formats like SARIF, XML, or JSON.

SARIF 2.1.0 is a widely used interchange format. Yet **supporting SARIF export does not guarantee** stable fingerprints across versions, exported code flows, matching identities across source and bytecode findings, automated baseline diffs, or full property support in CI viewers.

Always inspect **raw reports** during a PoC to verify which fields are actually populated.

## 19. Quality Gates Must Reflect Objectives

A tool may support:
- Failing on new high-severity findings.
- Failing when total findings exceed thresholds.
- Failing when analysis fails to complete.
- Report-only mode during rollout.
- Baselines to avoid blocking on legacy debt.
- Separate gates for main, test, and generated code.
- Gates scoped by rule category or owner.

Never treat "build passed" as proof the analyzer ran thoroughly. A plugin can be skipped via profiles or properties. Inspect task execution logs and raw reports.

| Scenario | Can Findings Exist? | Can the Build Pass? |
| --- | --- | --- |
| Rule runs, warning non-blocking | Yes | Yes |
| Rule disabled | No findings from that rule | Yes |
| File out of scope | Unassessed | Yes |
| Rule runs and emits ERROR | Yes | May fail |
| Analyzer times out, fail-open policy | Incomplete results | May pass |
| Analyzer times out, fail-closed policy | Incomplete results | May fail |

Fail-open vs fail-closed policies must match project risk and operational maturity. For critical security gates, silently ignoring analyzer crashes is usually unacceptable.

## 20. Performance and Repository Scalability

A PoC on a single class reveals little about monorepo behavior. Measure cold and warm runs; full and incremental scans; per-module timings; peak memory/CPU; cache hit/miss and invalidation volume; actual files/classes/methods analyzed; report generation duration; upload overhead; parallel build performance; and impact on developer feedback loops.

Practical questions:
1. Does the analyzer support multi-module and parallel execution?
2. Can caches be shared safely across jobs?
3. When two jobs share a workspace, are there race conditions?
4. Do incremental runs accurately match full-scan state?
5. Does one huge module exhaust JVM heap?
6. Can scope be constrained without dropping vital rules?
7. Does changing a callee invalidate interprocedural dependents?
8. Can quick checks be separated from deep scans?

**Never optimize simply by excluding generated or legacy code.** Measure costs and verify which rules lose coverage before shrinking scope.

## 21. Pipeline Security and Privacy

Static analysis outputs can expose source snippets, repository paths, module/class names, internal endpoints/schemas, data-flow traces, and vulnerability details.

When evaluating SaaS tools or centralized servers, verify:
- Does source leave the build environment?
- Is on-prem/self-hosted execution available?
- Who can read reports and source snippets?
- How long is data retained?
- Are retention and deletion policies supported?
- How are upload tokens/credentials managed?
- Where do plugins download executables/dependencies?
- Are checksums/signatures or dependency verification enforced?
- Are audit logs and access controls provided?

These are evaluation criteria, not reasons to assume one deployment model is automatically safer than another. Inspect **agreements, architecture, and actual configurations**.

## 22. Developer Experience and IDE Integration

A tool that shines in CI can still deliver a poor IDE experience. Test:
- Do findings appear on exact files/lines?
- Are quick navigation and rule docs available?
- Do IDE and CI share analyzer versions and rule profiles?
- Are compiler diagnostics distinct from IDE inspections?
- Is incremental in-editor analysis supported?
- Are traces clear enough to guide fixes?
- Are suppressions visible and reviewable?
- Does it work offline or behind proxies?
- Does it degrade typing latency noticeably?
- When files are edited, do findings update/clear accurately?

Deep security scans need not run on every keystroke. Tier feedback: fast checks in IDE, deeper checks in CI—while explicitly documenting **where IDE coverage differs from CI coverage**.

## 23. Designing a PoC That Differentiates Tools

A strong PoC uses more than a few clean files. Build a fixture project containing:
1. Null dereference within one method and via helpers.
2. Resource leaks on early returns and exception paths.
3. SQL injection from HTTP sources to JDBC sinks.
4. Generic collection mismatches.
5. API misuse and contract annotations.
6. Test fixtures intentionally triggering errors.
7. Generated sources compiled into `main`.
8. Generated sources used only in `test`.
9. A dependency JAR containing bytecode to inspect.
10. A custom rule targeting an internal API.
11. A source set/module intentionally excluded.
12. Safe cases that must stay quiet to measure false positives.

Every fixture needs an **expected outcome**. Not every tool is expected to catch every case; record which rules support which cases and documented gaps.

| Scenario | What to Verify |
| --- | --- |
| Main Java source | Rules and finding locations |
| Test source | Rule profile and expected diagnostics |
| Generated main source | Is it analyzed and mapped back to source? |
| Generated bytecode | Is it scanned inside artifacts? |
| Dependency JAR | Does the tool scan it or rely only on models? |
| Custom rule | Can it be built and unit-tested? |
| Lowest supported JDK | Compiles and analyzes cleanly? |
| Highest supported JDK | Compiler/plugin/API compatible? |
| Gradle/Maven CI | Tasks execute and gates trigger? |
| Incremental rebuild | Findings added/cleared properly? |
| Report export | Raw fields and provenance complete? |

## 24. Testing JDK Compatibility with a Matrix

Do not randomly test whatever JDK happens to be installed. Define the **project-supported matrix** upfront.

| Dimension | Config A | Config B | Config C |
| --- | --- | --- | --- |
| Build JDK | `<JDK-A>` | `<JDK-B>` | `<JDK-C>` |
| Compiler JDK | `<JDK-A>` | `<JDK-B>` | `<JDK-C>` |
| Source release | `<release-A>` | `<release-B>` | `<release-C>` |
| Target bytecode | `<target-A>` | `<target-B>` | `<target-C>` |
| Analyzer runtime | `<runtime-A>` | `<runtime-B>` | `<runtime-C>` |
| Analyzer version | `<version>` | `<version>` | `<version>` |
| Result | Pass/Fail/Unsupported | Pass/Fail/Unsupported | Pass/Fail/Unsupported |

Placeholders are not recommended Java versions; populate with actual toolchain targets.

A "Pass" cell requires evidence:
- Build tasks invoke the right compiler.
- Analyzer plugins load properly.
- Positive fixtures emit expected findings.
- Negative fixtures emit no unwanted findings.
- Generated sources and dependencies resolve.
- Reports are generated and readable.
- Logs show no silent skips or timeouts.

Cleanly compiling a project with zero errors **does not prove the rule engine ran**.

## 25. Testing Generated Code via Source and Bytecode

~~~java
// Generated file — simulated example.
final class GeneratedQuery {
    static String queryFor(String value) {
        return "SELECT id FROM users WHERE name = '" + value + "'";
    }
}
~~~

Evaluate:
1. Does the source analyzer see the file after generation finishes?
2. If annotated `@Generated`, how does the tool treat that marker?
3. Can style rules be excluded while keeping security rules active?
4. Does the bytecode analyzer scan the class compiled into main output?
5. Do findings map back to generated sources and generator owners?
6. When templates/generators change, does the build regenerate sources before scanning?
7. Are duplicate source+bytecode scans avoided, or is provenance kept clear?

You cannot conclude SQL injection from that snippet alone without knowing where `value` originates and how queries execute. PoC fixtures must pair **source and sink models** to test taint rules.

When generated code contains real defects, fix the schema, template, or generator version, wrap/validate at boundaries, or apply narrow owner/expiry-tracked suppressions. Never blanket-exclude all generated runtime code merely to keep reports clean.

## 26. Testing Custom Rule Capability with a Small Experiment

Suppose the project bans direct calls to `LegacyCrypto.encrypt` because a key-rotation wrapper is mandatory.

~~~java
final class LegacyCrypto {
    static byte[] encrypt(byte[] input) {
        return input;
    }
}

final class PaymentService {
    byte[] protect(byte[] payload) {
        return LegacyCrypto.encrypt(payload);
    }
}
~~~

A minimal custom rule should:
- Resolve the exact `LegacyCrypto.encrypt` symbol.
- Emit a diagnostic at the call site.
- Ignore identically named methods on other classes.
- Include positive and negative fixtures.
- Suggest the replacement wrapper if unambiguous, or link guidelines.
- Pass tests across supported JDK/compiler versions.

**This is an architecture/API-usage rule**, not a proof of cryptographic safety. Assessing algorithms, key management, or crypto misuse requires specialized rules/models.

Record costs:
- Custom code lines and development time.
- Debugging difficulty.
- Dependence on internal APIs.
- Porting effort for new JDK/analyzer versions.
- Packaging/distribution across Gradle/Maven/IDE/CI.
- Standalone fixture testability.
- Maintenance ownership.

A powerful extension API tied to volatile compiler internals can cost more to maintain than it returns.

## 27. Evaluating Source/Sink Models

~~~yaml
# PSEUDOCONFIG — illustrates model intent only.
sources:
  - method: "HttpRequest.getParameter"
    returns: "UNTRUSTED"

sinks:
  - method: "java.sql.Statement.executeQuery"
    argument: 0
    category: "SQL"

sanitizers:
  - method: "ProjectSqlPolicy.validateValue"
    appliesTo: "SQL_VALUE"
~~~

This is not a product-specific schema. Inspect the real model language, method signatures, overload resolution, and **sanitizer context**.

A method named `validateValue` is not universally safe across all sinks. Sanitizers must match sink contexts; HTML escaping does not parameterize SQL, and string trimming does not stop SQL injection.

Criteria for evaluating model APIs:
- Matches by full method signature/symbol or name only?
- Supports overloads, inheritance, and generics?
- Distinguishes arguments, return values, and receivers?
- Models propagation through fields/collections/callbacks?
- Includes a test harness for positive/negative flows?
- Supports versioning and source provenance?
- Can model changes be code-reviewed like source?

## 28. Report Formats and CI Integration

Check whether the tool exports raw findings with stable rule IDs; file/module/line and logical locations; severity and confidence where available; related locations or data-flow traces; fingerprints/baseline states if supported; suppression metadata; tool version and run metadata; completeness, skipped files, and timeout details; and machine-readable formats like SARIF, XML, or JSON.

SARIF 2.1.0 is a widely used interchange format. Yet **supporting SARIF export does not guarantee** stable fingerprints across versions, exported code flows, matching identities across source and bytecode findings, automated baseline diffs, or full property support in CI viewers.

Always inspect **raw reports** during a PoC to verify which fields are actually populated.

## 29. Quality Gates Must Reflect Objectives

A tool may fail on new high-severity findings, total findings over thresholds, or incomplete analysis; or run report-only during rollout using baselines for legacy issues and separate gates for main/test/generated code.

Never treat "build passed" as proof the analyzer ran thoroughly. A plugin can be skipped via profiles or properties. Inspect task execution logs and raw reports.

| Scenario | Can Findings Exist? | Can the Build Pass? |
| --- | --- | --- |
| Rule runs, warning non-blocking | Yes | Yes |
| Rule disabled | No findings from that rule | Yes |
| File out of scope | Unassessed | Yes |
| Rule runs and emits ERROR | Yes | May fail |
| Analyzer times out, fail-open policy | Incomplete results | May pass |
| Analyzer times out, fail-closed policy | Incomplete results | May fail |

Fail-open vs fail-closed policies must match project risk and operational maturity. For critical security gates, silently ignoring analyzer crashes is usually unacceptable.

## 30. Performance and Repository Scalability

A PoC on a single class reveals little about monorepo behavior. Measure cold/warm runs; full/incremental scans; per-module timings; peak memory/CPU; cache hit/miss and invalidation volume; actual files/classes/methods analyzed; report generation time; upload overhead; parallel build performance; and developer feedback impact.

Practical questions:
1. Does the analyzer support multi-module and parallel execution?
2. Can caches be shared safely across jobs?
3. When two jobs share a workspace, are there race conditions?
4. Do incremental runs accurately match full-scan state?
5. Does one huge module exhaust JVM heap?
6. Can scope be constrained without dropping vital rules?
7. Does changing a callee invalidate interprocedural dependents?
8. Can quick checks be separated from deep scans?

**Never optimize simply by excluding generated or legacy code.** Measure costs and verify which rules lose coverage before shrinking scope.

## 31. Pipeline Security and Privacy

Static analysis outputs can expose source snippets, repository paths, module/class names, internal endpoints/schemas, data-flow traces, and vulnerability details.

When evaluating SaaS tools or centralized servers, verify:
- Does source leave the build environment?
- Is on-prem/self-hosted execution available?
- Who can read reports and source snippets?
- How long is data retained?
- Are retention and deletion policies supported?
- How are upload tokens/credentials managed?
- Where do plugins download executables/dependencies?
- Are checksums/signatures or dependency verification enforced?
- Are audit logs and access controls provided?

These are evaluation criteria, not reasons to assume one deployment model is automatically safer than another. Inspect **agreements, architecture, and actual configurations**.

## 32. Developer Experience and IDE Integration

A tool that shines in CI can still deliver a poor IDE experience. Test whether findings show exact files/lines; quick navigation and rule docs exist; IDE and CI share analyzer versions/profiles; compiler diagnostics differ cleanly from IDE inspections; incremental editor analysis is supported; traces explain fixes clearly; suppressions are visible and reviewable; offline/proxy modes work; typing latency stays acceptable; and edited files update/clear findings properly.

Deep security scans need not run on every keystroke. Tier feedback: fast checks in IDE, deeper checks in CI—while explicitly documenting **where IDE coverage differs from CI coverage**.

## 33. Selection Matrix Across Tool Categories

| Category | Strengths to Evaluate | Limitation Questions |
| --- | --- | --- |
| Compiler-integrated checker | Compile-time feedback, AST/type/symbol awareness | Does it depend on javac internals? |
| Source analyzer | Source rules, structure, some data flow | Does it resolve types/dependencies deeply? |
| Bytecode analyzer | Inspects real compiled classes/JARs | How good are source mapping and class-file support? |
| SAST/taint platform | Source → propagation → sink, reporting, governance | How are models, coverage, deployment, and cost? |
| Architecture/rule engine | Enforces layering and API conventions | Sufficient semantics and custom rule support? |
| Nullness/type checker | Systematic contracts and nullness | Annotation semantics and migration cost? |

Categories overlap, and a single product may bundle multiple engines. Compare **individual capabilities and execution paths**, not category labels.

## 34. Weighted Evaluation Scorecard

Score on a 1–5 scale:
- 1 = fails to meet.
- 2 = weak fit, heavy workarounds.
- 3 = meets minimum needs.
- 4 = strong fit, PoC verified.
- 5 = strong fit, verified on representative workloads.

| Criterion | Suggested Weight | Score 1–5 | Evidence |
| --- | ---: | ---: | --- |
| Target rule coverage | 20% | — | Fixtures/known defects |
| JDK/compiler compatibility | 15% | — | Version matrix |
| Gradle/Maven integration | 15% | — | Build logs/task graph |
| Main/test/generated coverage | 10% | — | Source/bytecode manifest |
| Custom rules/models | 10% | — | Custom PoC |
| CI/report/baseline | 10% | — | Raw reports/gates |
| Performance/scalability | 10% | — | Representative benchmarks |
| Upgrade/maintenance | 5% | — | Compatibility policy |
| Security/privacy/deployment | 5% | — | Architecture review |

Weights are **starting examples**, not universal standards. For an internal library, extensibility may weigh more; for a security pipeline, source/sink coverage and reporting depth may carry higher weight.

### Never Let Total Score Hide a Hard Constraint

A tool scoring high on average that **fails to run on the mandatory JDK** remains unusable. Define hard constraints before summing scores:
- Mandatory JDK/compiler.
- Mandatory build tool.
- Data must stay on-premises/in-environment.
- Mandatory rule classes.
- Licensing/deployment constraints.
- Multi-module or repository scale.

When a hard constraint fails, mark **disqualified** rather than hiding it behind average scores.

## 35. PoC Needs Pre-Defined Pass/Fail Criteria

~~~text
Required:
  [ ] Runs on supported JDK/compiler matrix
  [ ] Executes from the actual Gradle/Maven build
  [ ] Analyzes required main source sets
  [ ] Handles generated production code as intended
  [ ] Produces expected findings for selected fixtures
  [ ] Does not report selected negative fixtures
  [ ] Exports machine-readable raw findings
  [ ] CI gate behaves as configured
  [ ] Can be reproduced from locked dependencies

Optional / differentiators:
  [ ] Custom rule or model can be maintained
  [ ] IDE integration is acceptable
  [ ] Incremental mode is reliable
  [ ] Fix suggestions are useful
  [ ] Performance fits the target budget
~~~

Not every project requires custom rules or autofixes. However, **mandatory criteria must be locked upfront** to avoid bending standards after seeing a vendor demo.

## 36. Rollout After Tool Selection

A rollout plan can follow these steps:

1. **Inventory:** list modules, JDKs, build tools, source sets, generated code.
2. **Pilot:** select a representative module with main/test/generated code.
3. **Baseline:** collect raw findings and classify legacy debt.
4. **Tune:** tune rule profiles, models, and controlled suppressions.
5. **Developer workflow:** connect IDEs and rule documentation.
6. **PR CI:** gate high-signal rules first.
7. **Expand:** roll out to additional modules; verify multi-module interactions.
8. **Generated code:** establish coverage and ownership.
9. **Custom rules:** write only well-justified, well-tested rules.
10. **Governance:** manage versions, exceptions, reports, and upgrade schedules.

Every critical rule/model needs an owner responsible for semantics, updates when internal APIs evolve, FP triage, analyzer upgrades, custom rule maintenance, and JDK compatibility tracking.

A powerful tool without an owner slowly degrades into a disabled build step.

## 37. Planned Tool and JDK Upgrades

Every upgrade can shift compiler compatibility, rule sets/default severities, fingerprints/report schemas, custom rule APIs, generated-source handling, performance/memory, autofix behavior, and suppression handling.

Upgrade workflow:
1. Read release notes and compatibility matrices.
2. Run PoC fixtures on the new version.
3. Diff raw findings and rule IDs.
4. Test custom rules/models.
5. Run the JDK matrix.
6. Inspect the Gradle/Maven task graph.
7. Verify generated source and bytecode handling.
8. Run performance benchmarks.
9. Perform controlled baseline/migration updates.
10. Roll out in CI before tightening gates.

Avoid upgrading JDK and analyzer versions simultaneously when isolating why findings changed. If simultaneous upgrades are unavoidable, insert an intermediate comparison step to isolate variables.

## 38. Diagnosing Integration Failures

| Symptom | Possible Cause | Needed Evidence |
| --- | --- | --- |
| Plugin not found | Wrong plugin classpath/activation | Compiler invocation and dependency resolution |
| Module access errors | Incompatible JDK/compiler internal API | Stack traces, JDK and plugin versions |
| Generated sources unseen | Analyzer ran before generator or bad include paths | Task graph and generated-source manifest |
| Bytecode findings missing | Wrong output directory or class-file version | Artifact list and analyzer logs |
| IDE/CI mismatch | Different compilers, profiles, JDKs, or scopes | Effective configs in both places |
| Unexpectedly slow build | Full scan, cache misses, parallelism, report upload | Per-task/module timings |
| Green CI with empty report | Skipped plugin, rules OFF, or empty scope | Raw logs, enabled rules, scan completion |
| Findings spike post-upgrade | Rules/models/fingerprints shifted | Version diffs and migration notes |
| Custom rule silent | Service registration/classloader/API mismatch | Plugin loading and rule discovery logs |
| Duplicate module reports | Missing path normalization or module identity | Raw artifact URIs and module metadata |

Never fix the wrong layer:
- Plugin fails to load: fix integration, never suppress code.
- Generated source unscanned: fix task ordering/scope.
- Rule misses framework: add models or checkers.
- Bad finding: triage rule/model and add regression fixture.
- Build timeouts: measure budgets/scope and optimize from evidence.

## 39. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Having a Gradle plugin means full build integration | Verify tasks, lifecycles, source sets, caches, and CI |
| Project uses Java 17 so every tool just needs Java 17 | Runtime JDK, compiler JDK, source level, and target bytecode can differ |
| Parsing new syntax means the javac plugin is compatible | Parser support and compiler plugin API compatibility differ |
| Clean builds always run full static analysis | Analyzers maintain separate tasks/caches/modes |
| Generated code isn't handwritten so it can be ignored | Generated classes still execute in production |
| Bytecode scans automatically know where generated sources live | Source mappings may be missing or inaccurate |
| Sitting on annotation processor path proves a tool is a processor | Classpath placement does not define the extension mechanism |
| Lower-level custom rule APIs are always better | Internal APIs inflate JDK upgrade and maintenance costs |
| SARIF output means complete CI integration | Inspect populated fields, fingerprints, traces, and baseline handling |
| More autofixes mean a better tool | Semantic safety and validation outweigh fix counts |
| High scorecard score guarantees suitability | Hard constraints can disqualify a tool outright |
| Testing one tiny project is enough | Workloads must cover multi-module, generated code, and dependencies |
| Zero findings means zero bugs | Rules/scope/models may be missing or analyzer never ran |
| Upgrading JDK and analyzer together saves time | Hard to isolate causes when findings shift |
| One tool must do everything | A complementary toolset with clear roles often works better |

## 40. Self-Check Exercises with Answers

### Exercise 1. Multiple Java Versions

Gradle runs on JDK 21, the compile toolchain uses JDK 17, and target bytecode is Java 17.

**Question:** When evaluating a javac plugin, which JDK must be checked?

**Answer:** Primarily the compiler JDK actually running javac (JDK 17 here), alongside any runtime JDK requirements of the plugin/build process. Never check only the daemon JDK.

### Exercise 2. Source Level and Runtime

Source release is 17, yet the application runs on JDK 21.

**Question:** What must a bytecode analyzer verify?

**Answer:** Actual class-file version, API/runtime assumptions, and ability to read emitted bytecode—plus whether the analyzer models JDK 21 runtime APIs used by the app.

### Exercise 3. ECJ

A tool requires `-Xplugin:ErrorProne`.

**Question:** Can we assume it works with ECJ?

**Answer:** No. Verify compiler support; another source-analysis integration might work if offered, but verify coverage explicitly.

### Exercise 4. Gradle Plugin Present

The build configures an analyzer plugin, yet reports are empty.

**Question:** What conclusion is valid?

**Answer:** You cannot conclude the code is clean. Inspect the task graph, plugin activation, source scope, enabled rules, logs, and a positive fixture expected to trigger findings.

### Exercise 5. Maven Lifecycle

A plugin appears under `pluginManagement` with no `execution` or explicit goal invocation.

**Question:** Will the analyzer definitely run during `mvn verify`?

**Answer:** No. `pluginManagement` configures versions/settings without binding goals to lifecycle execution.

### Exercise 6. Generated Production Classes

Generated DTOs/clients are packaged into the production JAR.

**Question:** Should all generated code be excluded from security rules?

**Answer:** No. Style rules may be relaxed, while correctness/security coverage should remain because those classes execute in production.

### Exercise 7. Annotation Processors

An analyzer dependency sits inside `annotationProcessorPaths`.

**Question:** Does that prove the analyzer is a JSR 269 processor?

**Answer:** No. Inspect the actual integration mechanism; classpath placement alone does not define the artifact's role.

### Exercise 8. Source and Bytecode

Source scans skip generated sources, while bytecode scans see generated classes in main output.

**Question:** Can we claim generated code is covered?

**Answer:** Only within the scope of the bytecode analyzer and rules actually running on those artifacts. State the exact coverage type rather than claiming all source rules applied.

### Exercise 9. Custom Rule API

A custom checker uses javac internal APIs and works on the current JDK.

**Question:** Which extra costs must be budgeted?

**Answer:** Compatibility and porting during JDK/javac upgrades, regression tests for the checker, module-access flags, and maintenance ownership.

### Exercise 10. Source/Sink Models

A method named `sanitize` is added to the sanitizer model.

**Question:** Can we assume it protects SQL, HTML, and shell simultaneously?

**Answer:** No. Sanitization is context/sink-dependent. Model exact semantics and test source-to-sink flows.

### Exercise 11. SARIF Reports

A tool exports SARIF without `codeFlows` on taint findings.

**Question:** Can we assume full traces are exported?

**Answer:** No. Inspect raw reports and producer documentation; schema support for a field does not guarantee the tool populates it.

### Exercise 12. Scorecard

Tool A achieves the highest total score yet fails to run on the project's mandatory compiler.

**Answer:** If compiler compatibility is a hard constraint, Tool A is ineligible despite its high total score.

### Exercise 13. Build Cache

The second build finishes rapidly and emits no new report.

**Question:** Did the analyzer definitely re-verify sources?

**Answer:** Cannot conclude that. The task may be up-to-date and reusing cached outputs. Inspect task inputs/outputs and how reports are updated.

### Exercise 14. Test Sources

A test intentionally passes `null` to verify an exception, and the analyzer flags a contract violation.

**Question:** Should all rules be disabled on tests?

**Answer:** No. Suppress the expected diagnostic narrowly while retaining rules for resources, secrets, and test reliability.

### Exercise 15. Generated Source Ordering

An analyzer task executes before the annotation processor/generator.

**Question:** Why might findings be missing?

**Answer:** Generated sources did not yet exist when the analyzer ran. Fix task dependencies/ordering or analyze post-compile bytecode if appropriate.

### Exercise 16. Tool Upgrades

Upgrading an analyzer alters rule IDs and finding counts.

**Question:** What must happen before raising quality gates?

**Answer:** Read migration notes, diff raw findings, check rule mappings/severities, custom rules, and fingerprints, and run fixture regressions.

### Exercise 17. Autofix

A tool provides numerous quick fixes without checking preconditions.

**Question:** Is this strong extensibility?

**Answer:** Not necessarily. Evaluate semantic correctness, edit safety, stale-source handling, tests, and validation—not raw quick-fix counts.

### Exercise 18. Multi-Module

Two modules both contain `UserService.java` at identical relative paths.

**Question:** What metadata must the report aggregator preserve?

**Answer:** Module/artifact identity and normalized URIs so two distinct files are never merged.

### Exercise 19. Incremental Analysis

A callee changes nullability while its caller is untouched; incremental reports fail to update.

**Question:** Which capability needs evaluation?

**Answer:** Interprocedural dependency tracking and invalidation, beyond basic incremental compilation.

### Exercise 20. Selecting a Tool Combination

One source tool is strong yet skips dependency bytecode; another scans JARs yet lacks custom taint models.

**Question:** Must the team pick strictly one tool?

**Answer:** No. Tools can be combined by role provided reporting, ownership, deduplication, versioning, and operational costs are managed.

## 41. Selection Decision Template

~~~text
Project requirements:
  Java/JDK matrix:
  Compiler(s):
  Build tool(s):
  Modules/source sets:
  Generated source/artifacts:
  Required bug/security categories:
  Source vs bytecode coverage:
  CI constraints:
  Data residency/security constraints:
  Custom rules/models required:
  Performance budget:

Tool candidate:
  Supported JDK/compiler:
  Gradle/Maven integration:
  Generated code handling:
  Dependency/bytecode support:
  Custom rule/model API:
  Report formats and CI gate:
  IDE workflow:
  Upgrade/maintenance policy:
  PoC evidence:
  Known gaps:
  Estimated operational cost:

Decision:
  Hard constraints passed:
  Required capabilities passed:
  Accepted limitations:
  Complementary tools:
  Owners:
  Upgrade and regression plan:
~~~

This template serves as a **decision record framework**. Anchor every key conclusion to evidence: build logs, fixture outputs, version matrices, raw reports, or benchmarks.

## 42. Key Takeaways

Evaluating a Java static analysis tool demands inspecting **both detection power and operational fit**. Gradle/Maven integration, JDK/compiler compatibility, generated source/bytecode handling, main/test management, report exports, and rule/model extensibility directly govern coverage and CI reliability.

Strong selection starts from explicit requirements, locks hard constraints, and validates via a **PoC with positive/negative fixtures, a JDK matrix, real build tasks, generated code, custom rules, and raw reports**. Separate source analysis from bytecode analysis, compiler plugins from annotation processors, build caches from analyzer caches, and findings from quality gates.

When comparing tools, ask: **"Does it run on our exact JDK/compiler and build; does it scan the code we actually deploy; can our team extend and maintain rules/models; and what evidence proves it?"** A weighted scorecard works only when paired with concrete evidence and hard constraints. The goal is choosing a sustainable toolset that detects bugs, security risks, and regressions reliably across IDE, build, and CI.
