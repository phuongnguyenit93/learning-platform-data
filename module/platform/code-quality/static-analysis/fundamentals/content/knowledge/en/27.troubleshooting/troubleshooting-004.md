# Differences Between IDE, Local Machine, and CI

> **Context:** This lesson belongs to the **Troubleshooting** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module helps you understand static analysis of Java source code and bytecode, from control flow, data flow, and abstract interpretation to bug detection and security risks; it also develops skills in reading warnings, identifying false positives, and integrating analyzers into builds, IDEs, and CI. This lesson guides you through investigating when the same source change yields different results in the IDE, on a local machine, and in CI.

**Core principle:** Three environments can only be compared when we know they analyzed **the same revision, the same artifacts or source sets, the same dependency graph, the same tools/rules/models/configs, and equivalent scope**. Looking at the same Git commit does not guarantee those conditions. One side might use a stale index, a different JDK, outdated generated sources, different dependencies, a different rule profile, a different cache, or only run an incremental scan.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Recognize common causes for the IDE, local build, and CI reporting different findings.
2. Distinguish differences due to source/revision, toolchain, dependencies, project model, configuration, cache, scope, and report processing.
3. Collect sufficient provenance to reproduce an analysis run.
4. Check the JDK running the analyzer, Java compiler toolchain, source/target/release, and actual classfiles.
5. Verify classpath, module path, generated sources, annotation processors, and build profiles.
6. Distinguish IDE incremental diagnostics from build scans and CI full/release scans.
7. Investigate false positives, false negatives, unknowns, skipped modules, and stale findings.
8. Use Maven/Gradle and Git commands to cross-check environments in a controlled way.
9. Build a triage workflow from symptom to root cause, with post-fix verification.
10. Design CI and developer workflows to reduce drift, preserve report provenance, and avoid declaring “clean” when scans are incomplete.

## 2. Symptoms to Classify First

When someone says “the IDE flags an error yet CI does not” or “my machine is clean, CI fails”, first record the exact symptom.

| Symptom | Example | Cause Group to Check |
| --- | --- | --- |
| IDE has finding, local/CI does not | IDE underlines NPE | IDE index, inspection profile, source set, stale workspace |
| Local has finding, CI does not | Local machine flags SQL injection | Different config/rules, CI excludes module, report importer |
| CI has finding, IDE does not | PR fails due to resource leak | CI full scan, IDE incremental or missing dependency/model |
| Local and CI differ in count | 12 vs 7 findings | Scope, baseline, deduplication, rule version |
| Same finding yet different line | IDE line 42, CI line 47 | Generated source, source mapping, different checkout |
| CI passes yet report missing | Green dashboard, skipped module | Incomplete scan, task did not run, stale report |
| Results change across runs | Appears and disappears | Cache, snapshot dependencies, nondeterminism, concurrency |
| Build succeeds yet analyzer fails | Compile passes, static scan errors | Scanner runtime, parser, classfile, plugin/config |

Do not rush to label FP or FN. First determine **whether the two results actually refer to the same inputs and the same scope**.

### 2.1. Distinguishing Three Types of Outcomes

- **Different findings:** the scanner actually produced different sets of warnings.
- **Different analysis coverage:** one environment failed to read or analyze part of the input.
- **Different presentation/policy:** raw findings are equivalent, yet the IDE, report server, baseline, or quality gate displays differently.

These three cases require different investigation approaches. For example, a dashboard not showing an issue may be due to baseline suppression even though the raw scanner report still contains the finding.

## 3. Comparison Model: Same Inputs and Same Semantics

An analysis run can be expressed as:

\[
Result = Analyze(Input, Tool, Rules, Models, Config, Environment, Scope)
\]

Where:

- **Input:** source, bytecode, generated sources, and artifacts;
- **Tool:** analyzer engine, plugin, parser, and integration;
- **Rules:** rule pack, query pack, enabled rules, and parameters;
- **Models:** source/sink/sanitizer, nullness, ownership, and library summaries;
- **Config:** build profiles, exclusions, suppressions, baseline, and budgets;
- **Environment:** JDK, OS, locale, environment variables, and runner;
- **Scope:** modules, source sets, classpath, entry points, and analysis mode.

If any component changes, results can legitimately change. Thus the first question is not “which tool is wrong?” but **“where do the inputs and conditions of the two runs differ?”**

### 3.1. Minimum Provenance Matrix

For each run, record:

| Field | Example |
| --- | --- |
| Run ID | ci-4821 or local-2026-12-14-a |
| Git revision | Commit SHA |
| Working tree | Clean/dirty and list of changes |
| Artifact | JAR/WAR digest if scanning bytecode |
| JDK runtime | JDK launching build/analyzer |
| Compiler toolchain | JDK/compiler actually compiling source |
| Java target | `--release`, source/target, or classfile version |
| Build | Maven/Gradle version, wrapper, and profiles |
| Dependencies | Resolved versions/digests, classpath/module path |
| Generated code | Processor version/options and output identity |
| Analyzer | Engine, plugin, and integration version |
| Rules/models | Rule pack, enabled rules, custom models |
| Config | Config digest, exclusions, suppressions, baseline |
| Analysis mode | IDE/incremental/full/deep, cache state |
| Scope | Modules, source sets, files/classes |
| Completeness | Parsed, skipped, unresolved, timeout, unknown |
| Report | Format/schema, output path, importer version |

Not every tool provides all fields. Explicitly note which fields are absent instead of guessing.

## 4. Collecting Evidence Before Changing the Environment

A common investigative mistake is immediately clearing caches, upgrading JDK, reimporting the IDE, and editing config all at once. Afterward results change, yet the root cause remains unknown.

Before fixing, save:
- Finding ID/rule ID, message, location, and trace;
- Screenshots or IDE inspection details if needed;
- Raw reports from local and CI;
- CI logs around the analyzer task;
- Commit SHA and working tree status;
- Tool/rule/config versions;
- List of scanned modules/source sets;
- Skipped/unresolved/timeout messages;
- Cache hit/miss and baseline/suppression state.

**Preserve old reports before re-running.** Deleting caches or overwriting reports immediately can destroy comparison evidence.

### 4.1. Do Not Only Screenshot the Dashboard

Dashboards may merge duplicates, show only new findings, hide suppressed/baselined findings, show a previous scan's results, not have imported the latest report yet, or display only one project/module.

Raw reports and execution logs are required evidence to know what results the scanner actually produced.

## 5. Checking Source Revision and Working Tree

Two machines on the same branch name do not imply identical source. Branches may point to different commits; local may have uncommitted changes; CI may check out a merge commit or pull request commit.

Reference Git commands:

```text
git rev-parse HEAD
git status --short
git diff --stat
git diff
git branch --show-current
git log -1 --oneline
```

Interpretation:
- `git rev-parse HEAD`: identifies the current commit;
- `git status --short`: detects modified/untracked files;
- `git diff`: inspects uncommitted changes;
- `git log -1`: checks the latest commit.

In CI, inspect the checkout strategy: branch commit, merge commit, or synthetic revision. For pull requests, source may include target branch changes at job runtime.

### 5.1. Generated Files Can Make Actual Source Differ

If local has uncommitted generated sources or CI regenerates them with a different processor version, two runs can read different code despite matching Git SHAs.

Record clearly:
- Are generated sources committed?
- Which task creates them?
- Processor version/options;
- Input schemas/configs;
- Is output cleaned/regenerated?
- Does the analyzer run before or after the generation task?

## 6. Analyzer JDK and Compile JDK Can Differ

Java projects typically involve multiple JDK concepts:
1. JDK running the IDE;
2. JDK running Maven/Gradle;
3. Java toolchain used for compiling;
4. Java target/source compatibility;
5. JDK used to run the application;
6. JDK runtime supported by the analyzer.

These can all differ. `java -version` in a terminal is not necessarily the JDK used by the IDE or Gradle daemon.

### 6.1. Basic Check Commands

```text
java -version
javac -version
mvn -version
./mvnw -version
./gradlew --version
```

On Windows, wrappers are usually invoked as `mvnw.cmd` or `gradlew.bat`. Use the repository's wrapper to minimize build tool version drift.

### 6.2. Java Target Does Not Equal Build Runtime JDK

Example:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

The build may run on JDK 21 while compiling with release 17. Analyzer source mode, bytecode mode, and IDE language level must be compatible with the actual target.

In Gradle, a Java toolchain can select a compiler different from the JDK running Gradle:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

This is an illustrative configuration. Inspect the real configuration and toolchain resolution logs rather than inferring the compiler solely from `java -version`.

### 6.3. Why Can Different JDKs Change Findings?

- Parsers support different syntax;
- Compilers emit different bytecode;
- Platform API classes differ;
- Preview features or `--release` differ;
- Annotation processors run on different JDKs;
- Analyzers use the classpath of a different JDK;
- Rules rely on API contracts that change across Java versions.

If the IDE uses language level 21 while CI compiles with release 17, an inspection may interpret syntax differently or recognize different APIs.

## 7. Maven and Gradle: Checking the Actual Build Model

The IDE may automatically import the Maven/Gradle project model. If sync is incomplete or import fails, the IDE may use a stale classpath or wrong source roots.

### 7.1. Maven

Check:

```text
./mvnw -version
./mvnw help:active-profiles
./mvnw help:effective-pom
./mvnw -q -DskipTests dependency:tree
./mvnw clean verify
```

Depending on the repository, `mvnw.cmd` can be used on Windows.

Points to compare:
- Maven wrapper version;
- Active profiles;
- Effective POM;
- Dependency tree;
- Plugin versions and executions;
- Compiler release/source/target;
- Multi-module reactor selection;
- Analyzer goal and lifecycle phase.

A plugin that only runs in a `quality` profile may not run when local uses the default profile. Conversely, an IDE plugin may enable inspections absent from the Maven build.

### 7.2. Gradle

Check:

```text
./gradlew --version
./gradlew tasks --all
./gradlew dependencies
./gradlew buildEnvironment
./gradlew clean check --info
```

On Windows, use `gradlew.bat`.

Points to compare:
- Wrapper/Gradle version;
- Plugin resolution;
- Applied plugins and task graph;
- Active properties/variants;
- Java toolchain;
- Source sets;
- Dependency configurations;
- Analyzer task inputs/outputs;
- `UP-TO-DATE`, `FROM-CACHE`, `SKIPPED`, and task execution.

`tasks --all` shows that a task exists, yet does not prove it executed in a run. Check the task graph and actual logs.

### 7.3. Build Tasks and IDE Inspections Are Different Execution Paths

The IDE may invoke the analyzer engine directly, use the imported project model, or use its own inspection engine. Build plugins may analyze bytecode after compilation. The two execution paths can have:
- Different rule sets;
- Different scopes;
- Different classpaths;
- Different caches;
- Different severity mappings;
- Different report formats.

Explicitly record task/inspection names and tool versions for each path.

## 8. Classpath, Module Path, and Dependency Resolution

Missing dependencies or resolving wrong versions can alter type resolution, call graphs, and method summaries.

### 8.1. Differences to Check

- Direct/transitive dependency versions;
- Dependency exclusions;
- Maven profiles or Gradle variants;
- Dependency substitutions/constraints;
- Snapshot/changing modules;
- Local repository differing from remote repository;
- Duplicate classes across multiple JARs;
- Classpath order;
- Module path and module descriptors;
- Test/runtime/compile classpaths;
- Internal JARs built from different sources.

### 8.2. Same Coordinates Do Not Always Mean Same Bytes

An internal artifact may be republished under the same version, or a snapshot may change. If local uses an old JAR while CI resolves a new JAR, findings can differ.

When deep investigation is needed, record:
- Resolved coordinates;
- Artifact file path;
- SHA-256 digest;
- Repository source;
- Timestamp/version metadata;
- Ordered classpath/module path if the resolver is order-dependent.

### 8.3. Missing Dependencies Are Not Proof of Safe Code

Caller example:

```java
static int displayLength(NameProvider provider) {
    return provider.displayName().length();
}
```

If the `NameProvider` implementation or method summary cannot be resolved, the analyzer may not know whether the return value can be null. Do not interpret “no warning” as “non-null proven”.

Results must reflect unresolved calls, unknown states, or coverage gaps depending on the tool.

## 9. Generated Sources and Annotation Processors

The IDE may generate or index generated sources at a different time than the build. Annotation processors can read annotations, schemas, config files, and options to generate code.

### 9.1. Causes of Divergence

- IDE has not run annotation processing yet;
- Generated source folder is not marked as a source root;
- Processor version differs between local and CI;
- Processor options differ;
- Schemas/configs changed;
- CI clean build generates fresh output while local uses stale output;
- Analyzer runs before the generation task;
- Generated code is excluded in one environment.

### 9.2. Checking in the Right Order

1. Identify the task creating sources/classes;
2. Check processor version and options;
3. Verify generated output exists;
4. Compare output digests/contents across environments;
5. Verify the analyzer runs after generation;
6. Check whether generated sources belong to the scan scope.

Do not compare finding line numbers before confirming identical generated outputs.

### 9.3. Generated Accessor Example

Suppose a processor generates a getter:

```java
final class CustomerRecord {
    // Processor generates:
    // String getDisplayName()
}
```

If the IDE has a generated source index while the CI scanner reads only pre-generation sources, dataflow through the getter may be modeled differently. One side sees the method body; the other sees only a symbol or external summary.

## 10. Analyzer Configuration and Rule Profiles

A common cause is environments enabling different rules.

### 10.1. Components to Compare

- Analyzer engine version;
- IDE plugin/build plugin version;
- Rule pack/query pack version;
- Enabled/disabled rule IDs;
- Rule parameters;
- Severity mapping;
- Source/sink/sanitizer models;
- Nullness/ownership annotations;
- Custom library summaries;
- Exclusions/include filters;
- Suppressions;
- Baseline;
- Timeout/path-depth/memory budgets.

### 10.2. Config Files Can Be Overridden

A repository config can be overridden by IDE user settings, environment variables, Maven profiles, Gradle properties, CI variables, command-line flags, or organization/server policies.

Record the **effective configuration** if provided by the tool, not just the config file path.

### 10.3. Same Rule ID Can Have Different Semantics

Two rule pack versions can change source/sink definitions, sanitizer models, path sensitivity, severity, fingerprinting, or false-positive handling.

Therefore version both the engine and rules/models. “Same rule ID” does not guarantee the same predicate.

## 11. IDE: Project Model, Index, and Incremental Analysis

IDEs prioritize fast feedback while developers type. To achieve this, they usually maintain indexes, symbol caches, and incremental analysis states.

### 11.1. Causes of IDE Drift

- Project not fully synced/imported;
- Misidentified modules/source roots;
- Dependency download incomplete;
- Generated sources not refreshed;
- IDE using a different JDK/language level;
- Inspection profile differing from team profile;
- File in unsaved state;
- Uncommitted local changes;
- Stale index/cache;
- Analyzer running incrementally with a narrow scope;
- Inspection disabled or severity changed.

### 11.2. Checks Before Invalidating IDE Caches

- Confirm files are saved;
- Confirm project sync succeeded;
- Confirm modules/source roots;
- Check JDK and language level;
- Check dependencies resolved;
- Check generated sources;
- Inspect inspection/rule profiles;
- Run the corresponding build task from terminal for a baseline.

Only invalidate/rebuild IDE indexes per IDE instructions after saving evidence and identifying an index issue. Do not use this action as the first step for every mismatch.

### 11.3. An IDE Warning Does Not Prove CI Has the Same Rule

An IDE inspection may be a different rule with a similar name. Obtain the rule ID, description, and plugin version. If no corresponding rule ID exists in CI, this may be a product/inspection difference rather than a scanner “miss”.

## 12. Local and CI: Different Build Environments

CI usually runs in a clean container/runner with a fresh workspace, separate cache restoration, and distinct environment variables. A developer's machine can have a different local repository, daemon, IDE state, and credentials.

### 12.1. Environment Variables and Profiles

Variables that can affect execution:
- Build profiles;
- Feature flags;
- Source generation;
- Dependency repositories;
- Analyzer server endpoints;
- Rule/model paths;
- Timeouts/budgets;
- Locale/timezone;
- Proxy/certificate configuration.

Do not log secrets. Record only variable names, presence/absence, non-sensitive values, or safe versions/identifiers.

### 12.2. OS and Filesystem

Windows/macOS/Linux can differ in:
- Path separators and case sensitivity;
- File permissions;
- Symlink behavior;
- Line endings;
- Locale;
- Native parsers/dependencies;
- Shell quoting;
- Path mapping in reports.

For example, `Config.java` and `config.java` can collide between case-sensitive and case-insensitive filesystems. One build may resolve differently.

### 12.3. CI Checkout and Workspace

Check:
- Checkout commit/merge ref;
- Submodules;
- Sparse checkout;
- LFS files;
- Restored generated artifacts;
- Dirty workspace left from a previous job;
- Concurrent jobs sharing cache/workspace;
- Whether the scanned artifact is the exact artifact published/deployed.

## 13. Cache and Incremental Scans

Caches can exist at multiple layers:
- IDE index/cache;
- Compiler/incremental build state;
- Maven/Gradle build cache;
- Analyzer intermediate cache;
- Finding/report cache;
- Remote cache;
- Server-side issue database.

### 13.1. Stale Caches Cause Two Types of Drift

- **False negative:** callee changed yet stale caller summary was reused;
- **False positive:** code was fixed yet old finding/report is still displayed.

### 13.2. Why Does `clean` Not Clear Every Cache?

`clean` may delete project build outputs, yet it does not necessarily clear user-level build caches, Maven local repositories, analyzer caches, IDE indexes, remote caches, server-side issue databases, or key-restored CI caches.

Identify the cache layer before deleting. Save run IDs, keys, artifact digests, and old reports as evidence.

### 13.3. Comparing Incremental with Full Scans

To investigate:
1. Keep the same sources/artifacts;
2. Keep the same tools/rules/models/configs;
3. Record cache state explicitly;
4. Run incrementally;
5. Run full or bypass cache via supported mechanisms;
6. Compare raw findings, traces, completeness, and skipped counts.

If full and incremental differ, inspect dependency invalidation, generated outputs, global call graphs, and model changes.

## 14. Baseline, Suppression, and Report Importer

Raw scanner findings may match while dashboards or CI gates differ.

### 14.1. Baseline and Suppression

A finding may be suppressed in the IDE, recorded in a baseline, marked existing, excluded by path filters, hidden by server policy, or merged with another issue.

Record raw, suppressed, existing/baselined, and new findings separately.

### 14.2. Report Importer

A report may fail to import due to:
- Unsupported schema/version;
- Wrong path mapping;
- Artifact/job ID mismatch;
- Empty or truncated file;
- Import step did not run;
- Dashboard reading the wrong project/branch;
- Report generated after the gate was evaluated;
- Different duplicate fingerprint mapping.

Check the raw report before concluding the scanner failed to detect.

### 14.3. Exit Codes and Gate Status

A passing build might only mean the analyzer task did not run, was skipped, the gate only blocks certain severities, existing findings were baselined, report import failed without failing the build, or partial scans are not configured to fail closed.

Read task execution, analyzer status, and gate policy together.

## 15. Different Finding Locations: Line Mapping and Artifact Identity

A finding with the same semantics may appear on different lines due to different source revisions, different generated code, different compiler/debug metadata, formatters/refactors, source-to-bytecode mapping, path normalization, file copies/symlinks, or report importer path mis-mapping.

Do not conclude two findings are different solely because line numbers differ. Compare:
- Rule ID;
- Method/symbol;
- Operation/sink;
- Source/trace;
- Fingerprint;
- Artifact/source digest;
- Relevant code snippet.

Conversely, identical line numbers do not prove identical findings if files/revisions differ.

## 16. Ordered Investigation Workflow

Use this workflow to avoid changing multiple variables at once.

1. **Describe the mismatch:** which environment reported what, rule ID, file/method/location, run ID, and timestamp.
2. **Preserve evidence:** raw reports, logs, commit, working tree, artifact digest, and tool/config metadata.
3. **Compare revisions:** same commit, local changes, merge ref, and generated sources.
4. **Compare toolchains:** analyzer runtime JDK, compiler toolchain, Java target, Maven/Gradle wrapper, and OS.
5. **Compare project models:** active profiles, modules, source sets, dependencies, classpath/module path, and annotation processors.
6. **Compare analyzer configs:** engine, plugin, rule pack, enabled rules, models, exclusions, suppressions, budgets, and mode.
7. **Compare coverage/completeness:** skipped, unresolved, unsupported, timeouts, partial reports, and scanned modules.
8. **Compare caches and report pipelines:** hit/miss, baseline, issue database, importer, and gate policy.
9. **Minimal reproduction:** run a small module/fixture with identical inputs, then vary one variable at a time.
10. **Confirm root cause and fix:** re-run relevant environments and verify raw report, completeness, and gate.

Do not change JDK, rule profile, cache, and source simultaneously. Doing so obscures which change resolved the mismatch.

## 17. Quick Diagnostic Matrix

| Symptom | First Check | Evidence to Look For |
| --- | --- | --- |
| IDE flags, CI does not | Rule ID and inspection profile | IDE inspection vs CI rule IDs |
| Local flags, CI does not | Git dirty state and effective config | Commit, config digest, enabled rules |
| CI reports more | CI scope/full scan and dependency graph | Module list, unresolved calls, traces |
| CI reports unusually few | Task execution and completeness | Skipped tasks/modules, timeouts, report size |
| Line numbers differ | Revision/generated source/path mapping | Source digest, generated output, artifact |
| Results intermittent | Caches, snapshot dependencies, nondeterminism | Cache key, artifact digest, repeated runs |
| IDE loses warnings after sync | Project model/index and rule profile | Sync logs, source roots, JDK |
| Build passes yet dashboard empty | Report generation/import | File existence/size, importer logs |
| Dashboard shows old findings | Baseline/issue database | Latest raw report vs stored issues |
| Only one module diverges | Module-specific profile/dependencies | Effective POM/Gradle task inputs |
| Bytecode mode diverges from source mode | Compiler target and post-processing | Classfile version/digest |
| PR differs from main branch | Merge ref and target commit | Checkout SHA, merge-base |

## 18. Investigation Example: SQL Injection Appears Only in CI

Situation:
- IDE does not report;
- Local Maven scan does not report;
- CI reports SQL injection in repository;
- Trace starts at a request parameter and passes through a service/helper.

### 18.1. Hypotheses

1. CI uses a newer rule pack;
2. Local does not enable the HTTP source model;
3. IDE runs only file-level inspection;
4. Local does not build the service module, lacking the caller;
5. Local uses a stale summary cache;
6. CI scans full multi-module while local scans only one module.

### 18.2. Investigation

- Compare commit and working tree;
- Compare engine/rule/model versions;
- Check HTTP source and JDBC sink models;
- Inspect Maven profiles and module selection;
- Inspect dependency tree/classpath;
- Check local unresolved calls and cache hits;
- Run a local full scan with the same scope;
- Compare traces and raw reports.

If a local full scan with the right rules/models and dependency graph also produces the finding, the original discrepancy was **scope/config/cache**, not a CI bug. If only CI produces the finding due to a new model, verify the model against the API and align configurations uniformly.

## 19. Investigation Example: IDE Reports NPE Yet CI Does Not

Situation:
- IDE underlines `displayName.length()`;
- Local and CI build scans do not report it.

```java
static int displayLength(Map<String, String> values) {
    String displayName = values.get("displayName");
    return displayName.length();
}
```

### 19.1. Hypotheses

- IDE enables built-in nullness inspection;
- CI does not enable the null dereference rule;
- CI uses an annotation/model wrongly treating map values as non-null;
- CI excludes the method/module;
- IDE uses unsaved changes;
- CI scanner analyzes bytecode differing from open source;
- Report importer drops the finding.

### 19.2. Investigation

- Record IDE rule ID and inspection description;
- Verify source is saved and committed;
- Verify `Map.get` contract/model;
- Check CI enabled rule IDs;
- Confirm method/module is in scan scope;
- Inspect raw report before importer;
- Check for suppressions/baselines.

Do not assume either the IDE or CI is right by default. Prove possible null state at dereference using Java API contracts and paths/dataflow.

## 20. Investigation Example: CI Does Not Report Because Analyzer Task Was Skipped

Gradle logs may show task `staticAnalysis` in state `SKIPPED` or `UP-TO-DATE`/`FROM-CACHE`.

You must distinguish:
- Task absent from task graph;
- Task skipped by condition;
- Task output deemed up-to-date;
- Output restored from cache;
- Analyzer actually ran yet found nothing.

Inspect the task graph, input/output declarations, `--info` logs, output file identity, and scan metadata. If the task did not run and has no valid output for the current revision, the gate must not treat an old report as a new scan.

## 21. Creating a Reproducible Control Run

A control run should have a simple manifest:

```text
run_id:
git_commit:
working_tree_clean:
artifact_sha256:
jdk_runtime:
compiler_toolchain:
java_release:
build_tool_version:
active_profiles:
resolved_dependency_manifest:
analyzer_version:
rule_pack_version:
model_version:
config_digest:
enabled_rules:
exclusions:
analysis_scope:
analysis_mode:
cache_state:
scan_status:
modules_total:
modules_analyzed:
modules_skipped:
unresolved_calls:
timeouts:
report_path:
report_digest:
```

The manifest can be YAML/JSON in a CI artifact or scan system metadata. Do not store secrets/tokens in manifests.

### 21.1. Re-Runs Must Keep Inputs Stable

When comparing local and CI:
- Use the same commit;
- Resolve dependencies deterministically;
- Use the same build profiles;
- Use the same generated outputs or generation inputs;
- Use the same engine/rules/models;
- Use the same scope;
- Record cache state explicitly;
- Allow enough time to complete and retain reports.

If a variable cannot be kept identical, document the difference and explain its impact.

## 22. Standardizing Developer Workflows

To reduce recurring mismatches, organizations should have a standard command/entry point shared by developers and CI.

### 22.1. Using Wrappers and Repository-Managed Configs

- Commit Maven/Gradle wrappers;
- Pin plugin/analyzer versions;
- Keep configs/rule profiles versioned alongside code;
- Declare Java toolchains;
- Version custom models;
- Define generated source tasks clearly;
- Provide an easy-to-invoke local task;
- Export reports with consistent schema/provenance.

### 22.2. IDE Using the Same Rule Policy

If the IDE supports importing/sharing inspection profiles, use team-managed configurations. Otherwise, document IDE-only rules, build/CI-only rules, severity mappings, and when local results serve only as incremental feedback.

### 22.3. One Standard Task for Local and CI

Illustrative examples:

```text
./mvnw verify
./gradlew check
```

The standard command must match the repository's actual build. Do not assume every analyzer runs during `verify` or `check`; verify tasks/goals and logs.

### 22.4. PR and Release Can Have Different Scopes

PRs may run incremental/affected modules for fast feedback; releases may run full/deep scans on the final artifact. Document the differences and avoid directly comparing finding counts without accounting for scope.

## 23. When Should You Invalidate Caches or Reimport the IDE?

Only do so after specifically identifying or suspecting cache/project model as the cause.

### 23.1. When to Reimport/Sync the Project

- Dependency tree changed;
- Build profiles/toolchain changed;
- Source roots/module structure changed;
- Generated source roots changed;
- IDE project model mismatches the build.

### 23.2. When to Invalidate Analysis Caches

- Analyzer/rule/model version changed;
- Dependency artifact/classpath changed;
- Generated source changed;
- Cache key lacks a semantic input;
- Incremental and full scans differ;
- Evidence of stale summaries/findings exists.

### 23.3. After Invalidating

- Re-run on the exact scope;
- Record cache bypass/cold run;
- Compare raw reports and completeness;
- Verify new/old findings;
- Keep before/after evidence.

Invalidating caches cannot fix a wrong rule profile, missing source model, excluded scope, or buggy report importer.

## 24. Safety Rules When Handling Mismatches

- Do not treat “0 findings” as clean if the scan is incomplete.
- Do not lump unknown/skipped into TN.
- Do not delete raw reports before preserving evidence.
- Do not change multiple environment variables in a single trial.
- Do not use different baselines to compare tools/environments.
- Do not put secrets in logs or manifests.
- Do not ignore unresolved calls if a security flow passes through them.
- Do not treat an IDE inspection and a CI rule as the same rule without matching IDs/semantics.
- Do not treat local dependency cache as proof dependencies match CI.
- Do not gate releases with old reports or mismatched artifact digests.

## 25. Practice Exercises

### Exercise 1 — IDE Reports, CI Does Not

The IDE detects a possible NPE at `map.get(key).length()`, while CI has no finding. List six hypotheses and the verification order.

### Exercise 2 — Local Reports, CI Does Not

Local has an SQL injection finding, CI does not. The local working tree has an uncommitted config file. Why is this an important fact? What should be compared?

### Exercise 3 — Different JDKs

The IDE runs JDK 21, the Gradle daemon runs JDK 17, and the compiler toolchain targets 17. Which JDKs must be recorded? Can we conclude the analyzer runs JDK 17 from the target?

### Exercise 4 — Java Release

Local Maven uses `--release 17`, CI uses source/target 21. List differences that can affect compilation and analysis.

### Exercise 5 — Missing Dependency

Local scan fails to resolve a service implementation; CI resolves it. Why is no local finding not a TN? Which status should be recorded?

### Exercise 6 — Generated Source

The IDE sees the generated mapper, while CI scan runs before the generation task. Why can results differ? Specify the right task order.

### Exercise 7 — Rule Profile

The IDE has nullness rules enabled, while the CI profile enables only security rules. How do you verify the mismatch without concluding an engine bug?

### Exercise 8 — Stale Cache

A callee changes its return from non-null to nullable; incremental IDE does not update the finding while full CI does. Identify dependencies/invalidation to inspect.

### Exercise 9 — Baseline

Raw CI report has 4 findings, while the dashboard shows only 1 new finding. What can explain the remaining 3 findings? Which metrics should be retained?

### Exercise 10 — Task Skip

CI passes yet logs state the analyzer task was `SKIPPED`. Can this be considered a clean scan? How should the task graph and gate be checked?

### Exercise 11 — Report Importer

The raw report has findings yet the dashboard displays none. List causes in importer/path mapping/schema/project identity.

### Exercise 12 — Different Line Numbers

IDE and CI report the same rule/method yet differ by 5 lines. List at least four causes and how to compare finding identity.

### Exercise 13 — Unstable CI

Running the same commit twice yields different finding counts. How do you inspect caches, snapshot dependencies, generated outputs, concurrency, and budgets?

### Exercise 14 — Windows and Linux

Local Windows does not flag a path issue, while CI Linux does. List filesystem/path semantics differences that may be involved.

### Exercise 15 — Full and Incremental

Incremental scan misses SQL injection while full scan flags it. Write a reproduction plan with identical artifacts and cache bypass.

### Exercise 16 — Stale IDE Index

After a dependency change, the IDE still reports a method does not exist. Terminal build succeeds. Which steps verify project model/index before invalidating caches?

### Exercise 17 — Analyzer Runtime vs Compiler

The build uses JDK 21, compiler toolchain 17, and the analyzer runs inside the daemon 21. Which versions must be recorded and why?

### Exercise 18 — Incomplete Scan

A CI report has 0 findings yet records 3 unresolved calls, 2 skipped modules, and a timeout. Can this result enter the release gate as clean? Explain.

### Exercise 19 — Is Comparing Local/CI Fair?

Local uses analyzer 5.2, while CI uses 5.4 and a different rule pack. Can finding counts be compared? How should a re-run be done?

### Exercise 20 — Write a Mismatch Runbook

Design a runbook for “developer local is clean yet CI reports a critical finding”. Specify evidence to collect, inspection order, FP/FN/unknown criteria, and exit conditions.

## 26. Suggested Answers and Reasoning

- **Exercise 1:** Hypotheses include different rule/profile, source revision/unsaved changes, IDE project model, classpath, cache/index, CI scope/skip, report importer/baseline. Start with rule ID, commit/working tree, enabled rules, scope, and raw report.
- **Exercise 2:** The uncommitted config file may enable rules/models/exclusions or alter build profiles. Record diff, config digest, active profiles, and run the CI-equivalent command on the exact revision.
- **Exercise 3:** Record IDE runtime, Gradle daemon runtime, compiler toolchain, and Java release/target. Target 17 does not prove the analyzer process runs on JDK 17.
- **Exercise 4:** Platform APIs, language features, classfile output, and symbol resolution can differ; source/target is not fully equivalent to `--release` because `--release` binds platform APIs matching the target.
- **Exercise 5:** Call graph/dataflow lacks the implementation, so coverage is incomplete. Mark unresolved/unknown; do not label TN.
- **Exercise 6:** The IDE has generated output while CI scans before generation or lacks the source root. Generation must finish before the analyzer task and outputs must be included in scan scope.
- **Exercise 7:** Cross-check effective config rule IDs/profiles. Different results stem from unenabled rules, not necessarily an engine bug.
- **Exercise 8:** Invalidate callee summary and reverse dependents/caller findings; check IDE incremental dependency graph and whether cache keys contain summary digests.
- **Exercise 9:** Baseline/existing, suppression, duplicate grouping, or project/branch view. Retain `raw=4`, `new=1`, `suppressed/existing=3` along with rule IDs/fingerprints.
- **Exercise 10:** No. Confirm whether the task is in the graph, skip reason, whether output came from the current run, and whether the gate requires a complete scan.
- **Exercise 11:** Unsupported schema, path mapping, branch/project identity, importer did not run, truncated/empty report, artifact/job mismatch, or unrefreshed dashboard. Cross-check raw report and importer logs.
- **Exercise 12:** Different revision, generated source, formatter, source/bytecode mapping, path mapping, line endings, or source maps. Compare rule ID, method, operation, trace, and source/artifact digests.
- **Exercise 13:** Compare artifact/dependency digests, snapshot versions, cache key/hit, generated outputs, runner concurrency, analyzer budgets, nondeterminism, and report importer. Re-run with cache bypass and locked inputs.
- **Exercise 14:** Case sensitivity, path separators, symlinks, canonicalization, drive/UNC paths, permissions, and encoded separators. Determine rule/property and normalize paths per actual semantics.
- **Exercise 15:** Same sources/artifacts, dependencies, engine/rules/models/config/scope; save cache metadata; run full bypass via tool mechanism; compare summaries, traces, completeness, and skipped counts.
- **Exercise 16:** Save files, sync/reimport build model, check dependency resolution, source roots, JDK, profiles, and generated roots. Only invalidate index if evidence indicates a stale index.
- **Exercise 17:** Record daemon/runtime JDK 21, compiler toolchain 17, target 17, analyzer runtime 21, and analyzer support matrix. Each component plays a distinct role.
- **Exercise 18:** No. Timeouts, unresolved calls, and skipped modules make the scan incomplete; policy must fail/unknown or supplement the scan, not mark clean.
- **Exercise 19:** Do not compare directly. Re-run with the same engine/rules/models/config or document the migration explicitly; compare raw findings, normalized IDs, scope, and completeness.
- **Exercise 20:** Collect raw reports/logs/provenance; compare revision, JDK/toolchain, dependencies, generated code, rules/models/config, scope/cache; reproduce with identical inputs; triage TP/FP/unknown using witnesses; fix root cause; re-run local/CI-equivalent and verify complete report/gate.

## 27. Investigation Closure Checklist

### A. Inputs and Environment

- [ ] Commit and working tree verified?
- [ ] Artifact digest/source revision match?
- [ ] JDK runtime, compiler toolchain, and Java target separated?
- [ ] Maven/Gradle wrapper, profiles, and task graph compared?
- [ ] Dependencies/classpath/module path verified?
- [ ] Generated sources and annotation processors inspected?

### B. Analyzer and Scope

- [ ] Engine/plugin/rule pack/model versions match or differences explained?
- [ ] Enabled rules, parameters, and effective configs compared?
- [ ] Exclusions, suppressions, baseline, and budgets checked?
- [ ] IDE inspection matches CI rule ID/semantics?
- [ ] Modules/source sets/bytecode scope cross-checked?
- [ ] Skipped/unresolved/unsupported/timeouts recorded?

### C. Cache and Report

- [ ] Cache layer/key/hit/miss identified?
- [ ] Incremental/full comparison uses identical inputs?
- [ ] Raw reports saved before making changes?
- [ ] Importer/schema/path mapping checked?
- [ ] Existing/suppressed/new findings separated?
- [ ] Report tied to right run, branch, and artifact?

### D. Conclusions

- [ ] Root cause proven with evidence?
- [ ] FP/FN/unknown classified accurately?
- [ ] Incomplete/skipped not treated as clean?
- [ ] Only necessary variables changed to fix?
- [ ] Re-ran and verified results in relevant environments?
- [ ] Runbook/regression tests updated if error can recur?

## 28. Summary

- **IDE, local, and CI can analyze different inputs**, even on the same branch or commit.
- **Comparisons must be grounded in provenance**: revision, artifacts, JDK/compiler, dependencies, generated code, analyzer/rules/models/config, scope, and cache.
- **IDEs typically use their own project models and incremental indexes**; IDE inspections may differ from build/CI rules.
- **A passing build or green dashboard does not prove a complete scan.** Tasks may be skipped, modules unresolved, or report importers broken.
- **Missing dependencies, timeouts, and skipped modules must be surfaced as unknown/incomplete**, never turned into TNs or clean results.
- **Caches, baselines, and report importers are separate layers**; raw findings differ from dashboard-displayed findings.
- **Investigate one variable at a time**: preserve evidence, compare revision/toolchain/build model/config/scope/cache, create a minimal reproduction, and then fix.
- **Standardized runbooks and shared wrappers/configs** make developer and CI results far more reproducible.
- **Sound conclusions rely on root cause and evidence**, not on assuming the IDE is always right or CI is always right.

**Terminology:** IDE inspection, project model, incremental analysis, local build, CI runner, provenance, source revision, artifact digest, JDK runtime, compiler toolchain, Java release, classpath, module path, generated source, annotation processor, rule profile, effective configuration, cache invalidation, baseline, suppression, report importer, incomplete scan, unresolved call, skipped module, false positive, false negative, unknown.

**Reference guidance:** Consult official documentation for the exact versions of your IDE, Maven/Gradle wrapper, and analyzer to verify project import, toolchains, task execution, caching, rule configuration, report formats, and completeness. Use the Java Language Specification, compiler/toolchain documentation, and API contracts to verify semantic differences. Commands and examples in this lesson are investigative templates; adjust them to your project's actual versions and build.
