# Impact of Analyzer, JDK, and Plugin Versions

A single commit can produce different continuous inspection results even when the source code has not changed. The cause might be an upgraded analyzer version, changes in how the rule engine detects issues, a different JDK or compiler used for the build, updated Maven/Gradle plugins, or a CI action downloading a newer scanner version. When that happens, finding counts, severities, coverage, complexity, or quality gate statuses can change without a developer touching the code.

For results to be trustworthy, teams must control every version participating in the analysis process and record them alongside reports. This lesson falls under **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, guiding you through understanding the impact of analyzers, JDKs, and plugins; building a compatibility matrix; pinning versions; identifying result drift; and upgrading tools in a verifiable, reproducible, and rollback-ready manner.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish the analyzer engine, rule/plugin analyzers, JDK/compiler, build plugins, and CI integration plugins.
- Explain why identical source and commit can yield different results when versions change.
- Distinguish the JDK running the tool from the Java version the project analyzes or targets for bytecode.
- Build a compatibility matrix across analyzer, JDK, build tool, plugins, and language level.
- Pin versions and control dependency/plugin resolution in CI.
- Record sufficient provenance to reproduce an analysis run.
- Identify result drift caused by changes in tools, profiles, baselines, or source scope.
- Upgrade analyzers/plugins in stages and compare before-and-after outcomes.
- Handle rollbacks, stale caches, and discrepancies between IDE, local builds, and CI.

## 2. Versioned Components That Can Affect Results

"Analyzer version" is not always a single number. A Java analysis run can depend on multiple layers of tooling.

| Component | Example | Possible impact |
|---|---|---|
| **Analyzer engine** | Engine analyzing source/bytecode and orchestrating rules. | Parser, data-flow analysis, bug detection, performance, and issue creation. |
| **Language analyzer/plugin** | Plugin analyzing Java or other languages. | Support for new syntax, semantic resolution, rule sets, and source mapping. |
| **Rule/profile version** | Quality profile, ruleset, rule parameters. | Which rules are enabled, thresholds, severities, and trigger conditions. |
| **JDK running analyzer** | JDK used to launch the scanner or plugin. | Tool execution capability, API/runtime compatibility, and parser/compiler APIs. |
| **Project JDK/compiler** | Java toolchain, javac, compiler plugin. | Syntax, type model, generated classes, and produced bytecode. |
| **Source/release/target level** | `--release`, source compatibility, target bytecode. | Accepted syntax, visible APIs, and class-file version. |
| **Build plugin** | Maven/Gradle plugin for analyzer, compiler, or coverage. | Task execution, input scope, classpath, report format, and default options. |
| **Scanner CLI/CI action** | Scanner command line or CI action. | Invoked engine version, passed arguments, upload, and report status. |
| **Server/API version** | Platform managing projects/profiles/reports. | API compatibility, quality profile, gate evaluation, and issue lifecycle. |
| **Auxiliary dependencies/plugins** | Compiler extensions, bytecode libraries, report converters. | Class resolution, parsing, instrumentation, and runtime compatibility. |

A pipeline might use JDK 21 to run Gradle, compile targeting Java 17, run analyzer plugin version A, scanner CLI version B, and server version C. Recording only "Java 17" or "Sonar scanner" is insufficient to reproduce the results.

## 3. Why Upgrading an Analyzer Can Change Findings

Analyzers are software; new versions can change how source and bytecode are understood, improve detectors, or fix bugs in the rule engine itself.

Common changes include:

- **Parser support:** recognizing newer Java syntax or source constructs the parser previously mishandled.
- **Semantic resolution:** more accurately resolving overloads, inheritance, generic types, annotations, or dependencies.
- **Data-flow analysis:** tracking values, nullability, taint, or resource flows across multiple execution paths.
- **Rule logic:** fixing false positives, false negatives, or expanding trigger conditions.
- **New/deprecated rules:** adding rules, renaming IDs, changing categories, or removing old rules.
- **Severity/default parameters:** changing default severity levels or rule thresholds.
- **Source mapping:** improving or altering how findings map to files/lines.
- **Performance and memory:** analyzing more files, or changing timeout/heap behavior.
- **Report schema/API:** changing fields, issue statuses, or report formats.

Therefore, new findings appearing after an analyzer upgrade do not necessarily mean the code just deteriorated. The tool may have recognized pre-existing issues. Conversely, disappearing findings do not automatically prove an issue was fixed; the rule may have changed, been disabled, or lost analysis capability.

### Example

An older analyzer version failed to resolve a generic API in an internal library and missed a dangerous data-flow path. After upgrading the Java plugin, the semantic model improved and the finding appeared on the same commit. This is a change in detection capability, not a regression from recent source edits.

## 4. JDK Plays Multiple Distinct Roles

A common source of confusion is calling everything "Java version". At least four factors must be separated.

| Factor | Question | Example |
|---|---|---|
| **JDK running build/analyzer** | Which JVM launches Maven, Gradle, scanner, or plugin? | Gradle daemon runs on JDK 21. |
| **Compiler/toolchain** | Which compiler compiles the source? | Gradle Java toolchain selects javac 17. |
| **Source/release level** | Which syntax/APIs is the source allowed to use? | `options.release = 17`. |
| **Target bytecode/runtime** | Which JVM do generated class files run on? | Bytecode compatible with Java 17. |

These values may be identical or different depending on build design. For example, Gradle runs on JDK 21 while using a JDK 17 toolchain to compile. The analyzer plugin may run in the build process's JVM, or a standalone scanner may be launched with another JDK. Consult toolchain and plugin documentation to determine precisely which process uses which JDK.

### How Does JDK Affect Results?

- Newer compilers can parse new syntax or change diagnostics.
- `--release` determines the API surface the source is permitted to use.
- Bytecode version changes may exceed an older analyzer's reading capability.
- Different JDK APIs and class libraries can affect semantic resolution.
- Annotation processors or compiler extensions may produce different outputs.
- Analyzers depending on compiler APIs may require a specific JDK range.
- Different test runtimes can alter coverage and test results.

An analyzer that runs on a new JDK does not automatically mean it analyzes legacy target projects accurately. Likewise, a successful compiler build does not guarantee the bytecode analyzer in use supports that class-file version.

## 5. Build Plugins and CI Plugins Also Affect Results

Plugins connect the analyzer to the build or CI. They decide which tasks run, when they run, what inputs are passed, and how reports are emitted.

### Maven/Gradle Plugins

Build plugins can change:

- Source roots and test source roots passed to the analyzer.
- Main/test compiled outputs and classpath.
- Task order and dependencies in the lifecycle.
- Rule configurations, exclusions, and default parameters.
- Report formats, report paths, and violation handling.
- How the build fails on findings.
- How the scanner receives branch/PR metadata.

A plugin upgrade can fix configuration bugs or alter default behavior even if the analyzer engine does not change. Therefore, pinning only the analyzer engine while neglecting the build plugin does not ensure stable results.

### CI Actions, Scanner Wrappers, and Containers

A CI action or wrapper may download a scanner version by default, select a JDK runtime, append arguments, or alter credential passing. If a workflow uses a mutable tag, the same commit can run a different action at two different times.

For containers, tags like `latest` can point to newer images. Pinning immutable digests or versions where supported by the platform identifies the exact image executed. For CI actions, pin versions or immutable commit references per organizational policy.

### Server-Side Analysis

Some systems perform portions of analysis on the server. In that case, both the scanner client and server-side analyzer/plugins can influence results. Record both client version and server/plugin versions, as well as quality profile and gate policy revisions.

## 6. Compatibility Matrix

Before upgrading, build a matrix specifying which version combinations have been tested and supported.

Example structure:

| Component | Selected version | Compatible with | How to verify |
|---|---|---|---|
| Build JDK | 21.x | Gradle/Maven and plugins supported on this JDK. | Build in standard CI image. |
| Java compiler toolchain | 17.x | Project source/release target. | Check toolchain and compile outputs. |
| Analyzer engine | X.Y.Z | Server, language plugins, and scanner client. | Compatibility docs and sample repository test. |
| Java analyzer plugin | A.B.C | Analyzer engine and language level. | Plugin compatibility notes and test corpus. |
| Maven/Gradle plugin | M.N | Build tool version and build JDK. | Build task graph and reports. |
| Scanner CLI/CI action | P.Q | Server/API and runtime JDK. | Integration test in pipeline. |
| Quality profile | revision R | Rule IDs, parameters, and analyzer version. | Export/record profile revision. |

The version symbols here are placeholders, not specific version recommendations. A real matrix must be derived from each product's compatibility documentation and your repository's configuration.

### A Matrix Is More Than a Version Table

For each combination, record its status:

- **Supported:** vendor announces support.
- **Validated:** organization tested on representative repositories with evidence.
- **Blocked:** known conflicts or bugs exist.
- **Unknown:** insufficient evidence.

Do not treat "installs successfully" as "compatible". A plugin might launch yet omit certain source sets or emit reports in the wrong schema.

## 7. Pinning Versions for Reproducibility

Version pinning means declaring explicit versions instead of letting tools pick the latest version or an uncontrolled range.

Items to pin or lock:

- Build JDK image and Java toolchain.
- Maven/Gradle wrapper and plugin versions.
- Analyzer engine and language analyzer plugins.
- Scanner CLI, CI action, or container image digest.
- Compiler plugins, annotation processors, and coverage plugins.
- Quality profile, ruleset, parameters, and exclusions.
- Dependency versions or lockfiles when affecting the classpath.

### Maven Example

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <checkstyle.version>10.XX.Y</checkstyle.version>
    <pmd.version>7.XX.Y</pmd.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.XX.Y</version>
            <configuration>
                <release>${maven.compiler.release}</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The `XX.Y` values are illustrative placeholders, not versions to copy into a build. In real projects, substitute concrete tested versions. Manage versions in one centralized place, such as a parent POM or internal version catalog.

### Gradle Example

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}

dependencies {
    // Pin analyzer and plugin versions in the approved version catalog.
}
```

This snippet illustrates pinning the Java toolchain and release level. Plugin versions should be declared explicitly in `plugins` or a version catalog rather than floating via dynamic versions. Actual configuration also depends on your Gradle version and how build logic is organized in the repository.

### Avoiding Dynamic Versions and Floating Tags

Forms such as `latest`, `+`, broad version ranges, or mutable image tags can cause CI to adopt new tools without an upgrade PR. If the organization allows dynamic resolution, enforce locking, cache invalidation, and logging of the actual resolved versions.

## 8. Lockfiles, Dependency Resolution, and Caching

Pinning plugins is insufficient if the dependency graph can still change. Analyzers may depend on parser libraries, bytecode readers, compiler extensions, or report converters. Build tools can resolve different transitive versions if unlocked.

Follow these practices:

- Use dependency locking or dependency constraints where appropriate.
- Control allowed repositories and plugin repositories.
- Record the resolved dependency graph in CI when needed for investigation.
- Do not reuse old caches after analyzer/plugin/JDK changes without verifying cache keys.
- Include tool versions, lockfile hashes, and platforms in cache keys when they affect outputs.
- Verify artifact checksums/signatures according to ecosystem capabilities.
- Do not fetch plugins or analyzer binaries from unapproved sources.

Caches accelerate runs but should never become the source of truth for versions. When upgrading, clear or segregate caches appropriately to eliminate the chance of the scanner continuing to use stale JARs or class files.

## 9. Result Drift — Results Changing Without Source Changes

Result drift is a change in analysis results across runs that cannot be explained by source changes alone. It can stem from toolchain, profile, baseline, scope, dependencies, or environment.

### Types of Drift

| Drift type | Symptom | Possible cause |
|---|---|---|
| **Finding drift** | Findings appear, disappear, or shift location. | Rule engine, language plugin, parser, semantic analysis, or suppressions changed. |
| **Severity drift** | Same finding, different severity. | Severity mapping, rule metadata, or profile revision changed. |
| **Metric drift** | Coverage, duplication, or complexity changes. | Metric implementation, compiler output, source scope, exclusions, or test execution changed. |
| **Gate drift** | Same report, different pass/fail outcome. | Gate policy, thresholds, new-code baseline, or server configuration changed. |
| **Build drift** | Different build/test outputs on identical source. | JDK/compiler, dependency resolution, plugins, OS image, or environment changed. |
| **Report drift** | Different schema, issue counts, or metadata. | Scanner/API version, report converter, or server-side processing changed. |

### Distinguishing Drift from Actual Changes

When results differ, check in order:

1. Are commit SHA and source tree truly identical?
2. Are JDK, compiler, and source/release/target levels identical?
3. Are analyzer engine, language plugins, and scanner client identical?
4. Are build plugins, dependency graph, and classpath identical?
5. Are quality profile, rule parameters, exclusions, and baseline identical?
6. Did server, gate policy, or report schema change?
7. Did cache, runner image, locale, timezone, or environment differ?

Only after verifying these factors should you conclude that source changes caused the quality change.

## 10. Recording Provenance for Every Analysis Run

Provenance is origin information indicating which code, tools, and configurations produced a report.

An analysis record should store:

- Repository identity and commit SHA.
- Branch/PR ID, target branch, and merge base if applicable.
- CI run ID, job ID, attempt, and timestamp.
- Build runtime JDK, JDK/compiler toolchain, and Java release/target.
- OS/runner image version or digest.
- Maven/Gradle wrapper version and build plugin versions.
- Analyzer engine, language plugin, and scanner CLI/action versions.
- Quality profile/ruleset revision, rule parameters, and exclusions.
- Dependency lockfile hash or resolved dependency summary.
- Source scope, compiled output identity, and baseline.
- Report schema/version, analysis ID, and gate policy revision.

Not every report needs to display all metadata at the top of the page. It can be stored in an artifact manifest or metadata record and linked for investigations. However, the information must exist and be retrievable.

### Example Analysis Manifest

```yaml
analysis:
  repository: orders-service
  commit: 7a91c2d
  branch: feature/new-pricing
  run_id: ci-4821
  jdk_runtime: 21.0.x
  java_toolchain: 17.0.x
  java_release: 17
  build_tool: gradle-wrapper-8.x
  analyzer_engine: analyzer-x.y.z
  java_plugin: java-plugin-a.b.c
  scanner_cli: scanner-p.q.r
  quality_profile_revision: qp-2026-04
  gate_policy_revision: gate-12
  dependency_lock_hash: sha256:...
```

This is an illustrative schema. Do not treat placeholder values as real evidence; actual manifests must be generated automatically from the execution environment, not typed from memory.

## 11. Controlled Upgrades of Analyzers and Plugins

Tool upgrades are necessary to gain support for new language features, fix bugs, improve detectors, and patch vulnerabilities. Yet upgrades can also alter findings and gates. Treat them as technical changes requiring review and evidence.

### Reference Upgrade Process

1. **Identify rationale:** need new JDK support, bug fix, security patch, or rule improvements?
2. **Check compatibility:** read release notes, supported JDK/build tools, and breaking changes.
3. **Select a representative repository:** containing diverse sources, tests, generated code, and module dependencies.
4. **Run old baseline:** save reports, metrics, duration, and metadata on a fixed commit.
5. **Upgrade one layer at a time:** e.g., scanner plugin first, then analyzer engine or JDK; avoid changing everything at once.
6. **Run on identical source:** analyze the exact same commit with old and new versions to separate tool drift from source changes.
7. **Compare results:** new/disappeared findings, severities, false positives, coverage, runtime, and report schema.
8. **Triage deltas:** verify new findings, rule changes, and compatibility issues.
9. **Update policies:** adjust profiles/gates with review and clear rationale.
10. **Rollout:** apply to a pilot team or test branch before broader adoption.
11. **Monitor and rollback:** retain previous versions and recoverable configurations during rollout.

### Upgrading Components One at a Time

If JDK, Maven/Gradle, analyzer, profile, and scanner action are upgraded simultaneously, pinpointing the cause of changed results becomes difficult. Limit the number of variables changed per batch. For changes that must move together, document dependencies and test them as a single compatibility set.

## 12. Golden Corpus and Regression Testing for Analyzers

A golden corpus is a small collection of source/projects with known cases to verify analyzer behavior across upgrades.

This set can include:

- Code samples guaranteed to violate a rule.
- Similar code samples that should not trigger alerts (false-positive guards).
- Cases using new Java syntax.
- Generics, inheritance, annotation processing, and key framework APIs.
- Important bytecode/module-path or dependency patterns.
- Generated sources and source exclusions.
- Samples with suppressions/accepted findings.

After upgrading versions, run the analyzer on the same corpus and compare:

- Which findings must appear and which must not appear.
- Rule ID, severity, message, and source location.
- Missing class/parser warnings.
- Execution time, memory, and stability.
- Report format and metadata.

A golden corpus does not replace scanning real repositories. It helps catch regressions or unexpected behavior changes in the analyzer itself prior to broad rollout.

## 13. Assessing Impact on Quality Gates

An analyzer upgrade can fail a gate even with unchanged source because of new findings, changed severities, or altered metric calculations. Never automatically lower gate thresholds just to make the pipeline green again.

Before modifying the gate:

- Determine whether new findings are genuine issues or detector changes.
- Verify rules are enabled per the intended profile.
- Check the new code baseline and merge base.
- Evaluate impact/security risk and false positives.
- Determine whether gate policy needs adjusting or remediation is required.
- Record approvals and rationale if accepting exceptions.
- Retain gate result history before and after the upgrade.

### Separating Tool-Introduced Findings from Source-Introduced Findings

Run both analyzer versions on the same commit and compare reports. If a finding appears only in the new version, tag it "introduced by analyzer upgrade" during triage for verification. Do not blame it on the PR just opened, nor ignore it: it could be a pre-existing issue that the old tool missed.

After verification, the team decides whether to fix it, log a debt item, tune rules, or mark it as a false positive. Moving findings into the legacy baseline requires clear policy so risks are not lost sight of.

## 14. Maintaining Consistency Across IDE, Local, and CI

Developers may run IDE plugins that update slower than CI or vice versa. Some IDEs run analyzer engines locally; some connect to servers to sync profiles; CI may use the scanner CLI and server-side plugins.

To reduce discrepancies:

- Publish supported IDE plugin versions.
- Sync quality profiles/rule parameters if the product supports it.
- Keep JDK, language level, classpath, and build model compatible.
- Use the same source scope and exclusions where possible.
- Clearly indicate which rules are enforced only in CI.
- Bind CI results to the exact commit SHA and analysis ID.
- When IDE and CI differ, compare versions/provenance before changing code or suppressing findings.

IDEs can prioritize lightweight rule sets for fast feedback. CI can run full scans and quality gates. Both environments need not run identical rule counts, but shared rules should have published mappings and semantics.

## 15. Investigating Compatibility Errors

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Analyzer fails to start after JDK upgrade | Analyzer/plugin does not support the new JDK runtime or needs module opens/legacy APIs. | Check supported JDKs, stack traces, and plugin compatibility. |
| `Unsupported class file major version` | Bytecode is newer than parser/analyzer capability. | Check compiler target and upgrade analyzer/bytecode library accordingly. |
| Findings spike suddenly | New rules, better semantic analysis, or changed profile/source scope. | Compare rule/profile revisions and run old/new versions on the same SHA. |
| Findings vanish en masse | Plugin failed to load, empty source scope, rules disabled, or parser failed. | Check file/class counts, logs, enabled rules, and report completeness. |
| IDE and CI produce different results | Different plugin/analyzer/JDK/profile/baseline. | Collect provenance from both and compare layer by layer. |
| Maven/Gradle task does not run | Plugin execution or task dependency changed. | Inspect effective POM/task graph and CI logs. |
| Report fails to upload or parse | Incompatible scanner/server API or report schema. | Check client/server versions, schema, and upload logs. |
| Coverage changes without test changes | JaCoCo/plugin/JDK/class mapping or source scope changed. | Compare tool versions, class files, test execution data, and exclusions. |
| Pipeline slows down or memory increases | New analyzer adds semantic/data-flow analysis or heap settings changed. | Profile step by step, heap, file count, and analyzer profile. |
| Gate differs despite identical findings | Thresholds, new-code baseline, or gate policy revision changed. | Compare policies, baselines, metric definitions, and actual values. |

### Do Not Troubleshoot by Changing Multiple Variables Simultaneously

When encountering incompatibility, collect logs and provenance, reproduce on a fixed commit, and swap one component at a time. Downgrading the JDK, changing plugins, and tweaking profiles simultaneously may get the pipeline running again, but leaves the root cause unexplained.

## 16. Rollbacks and Managing Previous Versions

Rollbacks should be prepared before rollout, not improvised when pipelines block across teams.

A rollback plan should specify:

- Prior analyzer/plugin/JDK versions and where configuration is stored.
- Old build images or container digests still available.
- Restorable quality profile/ruleset revisions.
- Dependency locks and scanner action references.
- How to clear caches or create a new cache namespace.
- How to re-run reports on current commits.
- Owner authorized to decide on rollback and when rollback ends.

Rollbacks should not delete verified findings or lose reports from the new version. Retain both results to continue investigation. If an older version has security vulnerabilities or lacks mandatory JDK support, rollback should only be an approved temporary measure.

## 17. Reports and Dashboards Must Display Versions

Reports should show which tools and policies generated the results. At a minimum, the analysis detail page needs:

- Commit SHA, branch/PR, and analysis ID.
- Analyzer engine and language plugin versions.
- JDK runtime and Java toolchain/release level.
- Maven/Gradle wrapper and relevant plugin versions.
- Scanner client/CI action/container version.
- Quality profile/ruleset and gate policy revisions.
- Baseline, source scope, and exclusions.
- Analysis duration, runner image, and report schema.

Trend dashboards should annotate dates of analyzer, JDK, or profile upgrades. When metrics jump suddenly, readers can check whether it reflects genuine improvement or a measurement change.

### Example Tool Release Note

```text
Analysis toolchain update — 2026-12-13
- Analyzer engine: old A.B -> new C.D
- Java plugin: old E.F -> new G.H
- Build JDK: 17 -> 21 (project release remains 17)
- Gradle plugin: unchanged
- Quality profile: revision qp-2026-04 unchanged
- Validation: same commit scanned with both toolchains
- Result: 4 new findings reviewed; 1 confirmed, 3 false positives
```

Versions and numbers in this example only illustrate how to write a change note. Real reports must pull data from the pipeline and confirmed triage decisions.

## 18. End-to-End Example: Upgrading Analyzer in a Java Project

A team runs Java 17, Gradle wrapper, and an older analyzer version. The team wants to upgrade the analyzer to support new syntax and improve detectors.

### Before Upgrade

- Pin commit `a1b2c3d` as the baseline.
- Save findings, coverage, complexity, gate status, and pipeline duration.
- Record build JDK, Java toolchain, Gradle plugin, and scanner versions.
- Save quality profile revision and dependency lock hash.

### During Testing

- Create a dedicated upgrade branch.
- Change only the analyzer engine and Java language plugin; keep JDK, build plugins, and profile unchanged if compatibility allows.
- Run old/new analyzers on the same commit.
- Compare finding IDs, severities, source locations, runtime, and report completeness.
- Triage new findings, disappeared findings, and missing class warnings.

### After Testing

- If results are reliable, update pinned versions and write a change note.
- If confirmed new findings exist, create appropriate remediation or debt items.
- If mass false positives occur, investigate rules and consider time-bounded configuration adjustments.
- If report/API incompatibility occurs, keep rollout in the test environment and fix integration first.
- After merging, monitor pipeline duration, gate failures, and developer feedback.

By keeping the commit fixed and changing one tooling layer, the team can clearly explain that result differences came from the analyzer upgrade.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Recording only Java version without separate JDK/toolchain/runtime. | Cannot reproduce build and analysis environment. | Record build JDK, compiler toolchain, release, and target bytecode. |
| Using floating `latest` scanner/plugin versions. | Same commit yields different results over time. | Pin versions or immutable digests. |
| Upgrading analyzer, JDK, and build plugin simultaneously. | Hard to pinpoint source of result drift. | Swap one layer at a time or document mandatory dependency sets. |
| Assuming new findings post-upgrade are new PR bugs. | Misattributed root cause and remediation priority. | Compare old/new on the same SHA. |
| Assuming disappeared findings mean issues are fixed. | Could be disabled rules or missing analyzer inputs. | Check rules/profile, source scope, and report completeness. |
| Not recording profile/baseline revisions. | Gate drift is hard to explain. | Version policies and record provenance. |
| Keeping stale caches after tool upgrade. | Risk of using old JARs/class files or outputs. | Update cache keys and verify artifact identity. |
| Checking only that the tool launches. | Plugin may run yet skip modules or rules. | Check file/class counts, report schema, and golden corpus. |
| Rolling back by deleting new reports. | Loses evidence for investigating changes. | Retain both old and new reports, log rollback decision. |
| Upgrading without notifying developers. | PRs may encounter unexpected new findings. | Announce changes, rationale, effective date, and handling steps. |

## 20. Version Reliability Checklist

### Versions and Compatibility

- [ ] Analyzer engine and language plugins have explicit versions.
- [ ] JDK running build/analyzer is distinguished from compiler toolchain and target.
- [ ] Java source/release level and class-file version are explicitly recorded.
- [ ] Maven/Gradle wrapper, build plugins, and CI actions are pinned.
- [ ] Server/API, scanner client, and report schema are compatible.
- [ ] Quality profile, ruleset, parameters, and gate policy have revisions.
- [ ] Dependency resolution and caching are controlled.

### Reproducibility and Provenance

- [ ] Each report is bound to repository, commit SHA, branch/PR, and run ID.
- [ ] Metadata includes analyzer/plugin/JDK/build tool versions.
- [ ] Baseline, source scope, exclusions, and dependency identity are present.
- [ ] Same commit can be re-run with the recorded toolchain.
- [ ] Old and new reports can be cross-checked during upgrades.

### Upgrade and Drift Management

- [ ] Upgrade rationale and compatibility matrix exist.
- [ ] Pre-upgrade baseline exists on a fixed commit.
- [ ] Tested on representative repositories/golden corpus.
- [ ] Findings, severities, metrics, gate, and performance compared.
- [ ] New/disappeared findings triaged prior to rollout.
- [ ] Rollout plan, owner, change note, and rollback plan exist.
- [ ] Dashboard marks timestamps of tool/profile changes.

The reliability of continuous inspection depends on controlling the versions of the entire toolchain, not just a single scanner. Analyzers, JDKs, compilers, build plugins, CI actions, profiles, and dependencies can all change how code is analyzed or how gates are evaluated. When versions are pinned, compatibility is verified, provenance is saved, and upgrades are compared on the same commit, teams can distinguish real quality changes from tool-induced result drift while reproducing and explaining quality decisions.
