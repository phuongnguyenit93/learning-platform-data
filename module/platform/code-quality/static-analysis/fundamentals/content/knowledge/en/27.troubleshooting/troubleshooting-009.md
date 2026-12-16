# Collecting Logs, Source Lists, and Effective Configuration

When a Java static analysis tool yields anomalous results, the first question is often “which rule is wrong?” or “which snippet triggered the warning?”. However, without knowing which files the analyzer actually ran on, which classpath it used, which ruleset it loaded, and how it terminated, any conclusion about findings can be wrong. An empty report can be a clean result, or it can stem from a source set omitted from the task, a disabled rule, parser errors, missing classpath, or the analyzer stopping mid-run.

The first step of troubleshooting is to **freeze evidence of the run**, and then collect three cross-checkable groups of data:

1. **Execution logs:** command, tasks, timestamps, exit codes, warnings, errors, timeouts, and completion status.
2. **Actual source list:** modules, source sets, selected files, excluded files, generated sources, and analyzed artifacts.
3. **Effective configuration:** final values after merging build scripts, plugins, profiles, properties, environment, rulesets, includes/excludes, and suppressions.

This lesson belongs to the **Troubleshooting** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. This runbook applies to analyzers running on Java source or bytecode, in the IDE, Maven/Gradle, and CI.

> **Investigation principle:** Record what ran, on which inputs, with what configuration, and in what state it terminated. Do not infer “no bugs” solely from a report with zero findings.

## Learning Objectives

After this lesson, you will be able to:

1. Collect complete logs without losing analyzer exit codes or outputs.
2. Identify modules, source sets, files, and artifacts actually within the analysis scope.
3. Distinguish declared configuration from the final configuration used by plugins/tasks.
4. Record tool versions, JDK, build wrappers, classpath, rulesets, and influential properties.
5. Diagnose empty reports, unexpected surges/drops in findings, wrong locations, and skipped tasks.
6. Distinguish code bugs, analyzer bugs, configuration errors, missing scope, and execution incompleteness.
7. Build a reproducible evidence bundle without leaking secrets.
8. Standardize investigation workflows across IDE, local builds, and CI.

## 1. Three Evidence Groups That Must Be Collected Together

| Group | Question | Example |
|---|---|---|
| **Execution logs** | Which task ran, succeeded or failed, and where did it stop? | Command, task path, stdout/stderr, exit code, duration |
| **Source list** | Which files/artifacts did the analyzer actually process? | Modules, source sets, includes/excludes, class files, generated sources |
| **Effective configuration** | Which rules and parameters did the analyzer ultimately receive? | Plugin version, ruleset, properties, classpath, suppressions |

These three groups are linked. Logs show the task was invoked; the source list shows what the task processed; effective configuration explains why the task processed that exact scope right or wrong.

### 1.1. Why Keeping Only the Report Is Insufficient

Reports typically focus on findings. They may omit excluded files, disabled rules, parser warnings, incomplete classpaths, skipped tasks, timeouts/cancellations, final property values, or cache details. An empty report lacking this data is insufficient to certify a clean scan.

## 2. Freeze the Run Before Investigating

Before trying config edits or re-runs, save details of the run that produced the issue:

- Commit SHA and working tree status.
- Branch or pull request ID.
- Start/end timestamps and timezone.
- Full command and working directory.
- Tool, plugin, JDK, and build-wrapper versions.
- CI job/run ID if running in a pipeline.
- Original report, original logs, and checksums if needed.
- Exit code, task status, and completion status.
- Cache mode or incremental run details.

Do not upgrade the analyzer, refresh baselines, or alter rulesets before preserving original evidence. Changing multiple things at once makes it hard to pinpoint the cause of discrepancies.

### 2.1. Record Exact Commit and Artifacts

For source analysis, the commit SHA identifies file contents. For bytecode analysis, also record analyzed artifacts and build provenance. A stale class file in cache may not match current source.

If analyzing a JAR, record artifact path, SHA-256 or equivalent checksum, build commit/ID, JDK/compiler version, target bytecode version, and dependencies/classpath used during analysis.

## 3. Collecting Verifiable Logs

A useful log should reveal **inputs, execution steps, warnings, errors, and final termination state**. Avoid copying only the last few lines because the root error often lies earlier.

### 3.1. Minimum Information in Logs

| Field | What to Record |
|---|---|
| Run identity | CI job ID or run identifier |
| Command | Full command, wrapper, and task |
| Working directory | Execution directory |
| Tool identity | Analyzer/plugin/version |
| Runtime | JDK vendor/version, JVM args |
| Start/end | Timestamps and duration |
| Scope summary | Module/source set/file counts if available |
| Diagnostics | Warnings, errors, unresolved symbols, parser issues |
| Termination | Exit code, success/failure/cancel/timeout |
| Report | Report path, timestamp, size, and format |
| Completeness | Completed/skipped/timed out/failed units |

### 3.2. Abbreviated Log Example

```text
[2026-12-14T09:20:11Z] build=ci-1842 commit=abc1234
[INFO] Gradle wrapper: recorded-version
[INFO] JVM: JDK 17, vendor recorded
[INFO] Task: :billing:staticAnalysisMain
[INFO] Analyzer: ExampleAnalyzer 4.2
[INFO] Ruleset: config/static-analysis/rules.xml
[INFO] Source files discovered: 418
[WARN] Unresolved type: com.example.PluginHandler
[WARN] Source file skipped: generated/LegacyAdapter.java
[INFO] Findings written: 7
[INFO] Report: build/reports/static-analysis/main.sarif
[INFO] Task finished with exit code 0
[INFO] Analysis completeness: PARTIAL
```

Exit code 0 alone is not enough to conclude a fully successful scan. The log above shows the analyzer wrote a report yet completeness is `PARTIAL` due to an unresolved type and a skipped file.

### 3.3. Keep stdout, stderr, and Exit Code Separate When Needed

Some CLIs write findings to stdout, diagnostics to stderr, and use exit codes to indicate policy failures. Some wrappers merge both streams. During investigation, retain raw outputs when possible and record how the shell/CI captures them.

Do not check only for the string “BUILD SUCCESSFUL”. A build can succeed even if the analyzer task is not bound to the lifecycle or no report was generated.

## 4. Maven: Re-Running with Appropriate Logging

With Maven, the project wrapper pins the Maven version. Example:

```bash
./mvnw -version
./mvnw -pl billing -am -DskipTests=false verify
```

If plugin debugging is needed, use the verbose/debug mode matching your Maven and plugin versions:

```bash
./mvnw -pl billing -am -X verify
```

Debug logs can be huge and may contain internal paths, properties, or sensitive info. Before sharing externally, review and redact secret data. Use debug mode only within the needed scope.

### 4.1. Verify the Goal Actually Ran

Check:

- Is the plugin declared in the module being built?
- Does the goal have a lifecycle binding?
- Is the profile containing the plugin activated?
- Is a skip property active?
- Does the multi-module selector include the target module?
- Does the goal run on the production source set or only tests?
- Does the report have a fresh timestamp from the current run?

If `verify` succeeds yet the analyzer goal does not appear in logs, the plugin may not be bound to the lifecycle or the profile may be inactive.

## 5. Gradle: Identifying Executed Tasks

With the Gradle wrapper:

```bash
./gradlew --version
./gradlew :billing:tasks --all
./gradlew :billing:staticAnalysisMain --info
```

The task name above is an example; use the real task of your plugin and project. When debugging is needed:

```bash
./gradlew :billing:staticAnalysisMain --debug
```

Check:

- Does the task exist at the right project path?
- Is the task disabled, skipped, or `NO-SOURCE`?
- Do task dependencies run compile/generated source beforehand?
- Do task inputs match the right source set?
- Are configuration cache or build cache returning stale outputs?
- Is the task conditioned on properties/profiles?
- Does the report path match the right module?

### 5.1. Distinguishing Task Success from Analyzer Completion

A Gradle task can finish successfully while the analyzer processes only part of its inputs. Read both task outcome and diagnostics/completion summaries provided by the plugin or wrapper.

If the plugin does not publish explicit completeness, build an independent verification step for expected modules, source sets, and report files.

## 6. IDE: Collecting Configuration Used by the IDE

IDE results can differ from local builds or CI because the IDE uses a different JDK, Project SDK differs from module SDK, project model is stale, IDE plugin has its own ruleset, inspection profile differs from CI, or the IDE analyzes only the current file/module.

When comparing IDE and CI, record:

1. IDE and plugin versions.
2. Project SDK and module SDK.
3. Build tool JVM.
4. Imported project model and last refresh time.
5. Inspection profile/ruleset.
6. Modules/files being analyzed.
7. Results after sync/reimport.

Do not conclude the analyzer is unstable solely because IDE and CI differ if they use different scopes or configurations.

## 7. Building the Actual Source List

This is the most critical part when reports are empty or finding counts shift unexpectedly. Build an **expected source inventory** and an **actual source inventory** and cross-check them.

The expected inventory can be built from the build model, module descriptors, source sets, source roots, and artifact outputs. The actual inventory comes from task inputs, analyzer diagnostics, file manifests, or report metadata if supported by the tool.

### 7.1. Source Types to Distinguish

| Type | Example | Question |
|---|---|---|
| Production source | `src/main/java` | Is it scanned completely? |
| Test source | `src/test/java` | Which rules apply? |
| Integration test | `src/integrationTest/java` | Is there a dedicated task? |
| Generated source | Annotation processor output | Must source or bytecode be scanned? |
| Kotlin/Scala source | Other JVM languages | Does the Java analyzer support them? |
| Compiled classes | `build/classes/java/main` | Do they match the commit/build? |
| Dependency bytecode | JARs on classpath | Are versions right? |
| Vendor/generated artifact | Packaged code | Is it within policy? |

### 7.2. Source Manifest Example

```text
module,sourceSet,expected,observed,status
billing,main,src/main/java,418 files,COMPLETE
billing,test,src/test/java,126 files,OUT_OF_SCOPE
billing,integrationTest,src/integrationTest/java,0 files,NOT_CONFIGURED
billing,generated,build/generated/...,14 files,SKIPPED
```

This is an illustrative manifest. Statuses `OUT_OF_SCOPE`, `NOT_CONFIGURED`, and `SKIPPED` must have documented reasons and sign-off. Do not treat them as `COMPLETE`.

### 7.3. Comparing File Counts Is Not Enough

Two runs both reporting 418 files can still analyze two different sets of files. Compare paths or manifest hashes, not just counts. If source roots shift or include patterns narrow, total file counts might stay equal while contents changed.

## 8. Distinguishing Source Analysis and Bytecode Analysis

Source analyzers typically need source roots, parser level, symbol resolution, and sometimes compiler models. Bytecode analyzers need class files/JARs, target versions, and dependency hierarchies.

When debugging, determine explicitly:

- Does the analyzer take `.java`, `.class`, `.jar`, or both?
- From which commit was the bytecode built?
- Do debug line tables exist?
- Are dependency JARs the right versions?
- Is the classpath missing implementations or APIs?
- Were generated sources compiled into the artifact?
- Are there multi-release JARs or incompatible bytecode versions?

A report pointing to wrong lines may result from source mapping or artifact mismatch, not necessarily a rule bug.

## 9. Collecting Declared Configuration and Effective Configuration

**Declared configuration** is what we see in build scripts, XML, YAML, or properties. **Effective configuration** is the set of values actually used by plugins/tasks after merging all configuration sources.

Sources may include analyzer defaults, plugin defaults, build scripts/POMs, shared convention plugins or parent POMs, environment profiles, command-line properties, environment variables, ruleset files, custom rule properties, IDE inspection profiles, and CI wrappers/task adapters.

When two sources set the same property, precedence depends on the plugin/tool. Do not guess the order; consult documentation for that version or inspect actual configuration logs.

### 9.1. What Should Effective Configuration Record?

- Analyzer name/version and plugin name/version.
- JDK and language/parser level.
- Ruleset or query pack along with checksum.
- Enabled/disabled rule IDs.
- Severity/priority mapping.
- Include/exclude patterns.
- Source roots and entry points.
- Classpath/module path.
- Source/sink/sanitizer/taint models.
- Annotation/nullness/ownership models.
- Suppressions and baselines.
- Timeouts, memory, and worker/concurrency options.
- Report format/path.
- Incremental/cache settings.

### 9.2. Effective Config Manifest Example

```yaml
run:
  id: "ci-1842"
  commit: "abc1234"
  status: "PARTIAL"
runtime:
  jdk: "17"
  buildTool: "Gradle wrapper"
analyzer:
  name: "ExampleAnalyzer"
  version: "4.2"
  rulesetHash: "sha256:example"
  enabledRuleGroups:
    - "nullness"
    - "taint"
    - "resource"
scope:
  modules:
    - "billing"
  sourceSets:
    - "main"
  include:
    - "src/main/java/**"
  exclude:
    - "**/generated/**"
classpath:
  resolution: "PARTIAL"
  unresolvedTypes:
    - "com.example.PluginHandler"
execution:
  timeoutSeconds: 900
  workerCount: 2
report:
  format: "SARIF"
  path: "build/reports/static-analysis/main.sarif"
```

This is an **internal illustrative schema**, not a standard schema of any analyzer. Manifests must not contain tokens, passwords, private keys, or secret CI values.

## 10. Checking Rulesets and Actually Enabled Rules

A ruleset file may exist yet fail to load; a profile may override it; a property may disable rules; rule IDs may change across versions.

When checking:

- Confirm the ruleset path in logs/tasks.
- Check the file hash to verify the right revision.
- Record enabled/disabled rule lists if the tool can export them.
- Verify whether profiles/command lines override configs.
- Check whether custom rules loaded.
- Check whether suppressions/exclusions affect findings.
- Compare against a sentinel fixture containing a known violation.

### 10.1. Sentinel Fixtures

A sentinel fixture is a small code snippet with a violation the rule must detect. If the project scan reports zero findings yet the sentinel also goes undetected, the rule may not be running or config may have changed.

Sentinels should be tied to a rule ID and tool version, have clear expected results, run under the same task/config as the project, not be excluded or baselined, and be reviewed when upgrading analyzers/rulesets.

Do not rely solely on a sentinel to prove the entire project was scanned; it only confirms part of the pipeline.

## 11. Checking Includes, Excludes, and Suppressions

These patterns are frequently responsible for sudden drops in reports.

Example:

```text
include: src/main/java/**
exclude: **/generated/**
exclude: **/legacy/**
```

Verify which directory patterns are evaluated relative to, what `**` means in that tool, and how include/exclude precedence works. A pattern intended only to drop generated code can match more broadly than expected.

### 11.1. Checking Suppressions

Collect suppression annotations in source, suppression comments, XML/config exclusions, baseline entries, rule/category suppressions, and suppressions applied by the tool server/dashboard.

Do not put raw secret values into evidence bundles. To prove a property is present, record the property name and redacted status without recording credentials.

### 11.2. Comparing Counts Before and After Config Changes

If findings drop sharply, check in order:

1. Are modules/source sets still running?
2. Did the file manifest change?
3. Did the rule inventory shrink?
4. Did includes/excludes change?
5. Did suppressions/baselines widen?
6. Did classpath/parse status change?
7. Did tool versions or rule semantics change?

A lower finding count is not sole proof that code improved.

## 12. Checking Classpath and Symbol Resolution

A missing classpath can leave the analyzer unaware of interface implementations, annotations, framework callbacks, or method contracts.

Common signs:

- Unresolved types or methods.
- Truncated call graphs.
- Frequent unknown summaries.
- Taint paths breaking at boundaries.
- Nullness/ownership annotations unread.
- Rules run yet semantic coverage drops.

Collect compile classpath and runtime classpath if they differ, module path, dependency resolution reports, generated class directories, JDK platform classes, dependency locks/versions, custom stubs/library models, and unresolved symbols along with their containing modules.

Do not blindly add all runtime dependencies to the classpath without checking; wrong classpaths or version conflicts can also distort results.

## 13. Diagnosing Empty Reports

When a report has zero findings, proceed in order:

1. Was the report freshly generated in the current run?
2. Was the analyzer task actually invoked?
3. Was the task skipped/disabled/`NO-SOURCE`?
4. Does the source manifest contain expected production files?
5. Does the rule inventory include the target rules?
6. Was the sentinel fixture detected?
7. Did parsing and symbol resolution have errors?
8. Are excludes/suppressions/baselines hiding findings?
9. Did the analyzer finish, or time out/cancel?
10. Was the report read from the right path and commit?

### 13.1. Empty Report Classification Matrix

| Evidence | Tentative Conclusion |
|---|---|
| Task did not run | Pipeline/configuration gap |
| Task `NO-SOURCE` while source exists | Wrong source-set wiring or task inputs |
| Rule disabled | Ruleset/configuration gap |
| Parser errors | Incomplete analysis |
| Timeout/OOM/cancel | Incomplete execution |
| Sentinel not detected | Rule/task/configuration needs investigation |
| Full scope, rules ran, completion complete | Possibly zero findings within verified scope |

Only the final row supports concluding “no findings within the analyzed scope”. It still does not prove the program is bug-free.

## 14. Diagnosing Unexpected Surges or Drops in Finding Counts

When finding counts change dramatically between two commits/runs, compare source diffs, tool/plugin versions, JDK/compiler versions, ruleset hashes and rule inventories, module/source-set manifests, classpath/dependency resolution, includes/excludes/suppressions/baselines, cache/incremental modes, timeouts/completion, and report schema/normalizer versions.

### 14.1. Example

Run A has 240 findings. Run B has 92 findings. Same commit, yet Run B added an exclude pattern for a legacy package and ran only the `gateway` module. The appropriate conclusion is **scope/config changed**, not that code eliminated 148 bugs.

Conversely, if source changed, rulesets stayed constant, scope remained complete, and 12 findings disappeared where code was fixed, that can be assessed as an improvement after verification.

## 15. Diagnosing Findings Pointing to Wrong Files or Lines

For source analyzers, check whether paths are relative to repository root, whether source files belong to the analyzed commit, whether encoding/newlines shifted offsets, whether generated sources map back properly, and whether the IDE opens the right workspace.

For bytecode analyzers, check from which source commit artifacts were built, whether classes have debug line tables, whether obfuscation/shading/bytecode transformations exist, which source roots the report uses to resolve locations, and whether dependency classes are confused with in-module classes.

If locations shift while rules/traces look right, preserve raw bytecode locations and source mappings for investigation. Do not manually edit line numbers in reports.

## 16. Collecting Data Safely: Redact Secrets While Keeping Diagnostic Value

Build logs can contain access tokens or credentials in URLs, sensitive environment variables, internal hostnames/paths, usernames, source snippets with confidential data, or command lines containing passwords.

Before sending logs externally:

1. Preserve timestamps, tasks, tool versions, rule IDs, and error classes.
2. Redact secret values, tokens, passwords, and private keys.
3. Retain property names if needed for diagnosis.
4. Use consistent placeholders such as `[REDACTED_TOKEN]`.
5. Avoid replacing every string with `[REDACTED]`, which destroys cross-referencing.
6. Retain originals under internal access controls if policy permits.
7. Never upload sensitive artifacts/reports to public spaces.

Redaction must be consistent so you can tell two logs refer to the same property or endpoint without exposing real values.

## 17. Creating an Evidence Bundle for Troubleshooting

A clean bundle can include:

```text
evidence/
  run/
    run-summary.txt
    command.txt
    environment-redacted.txt
  logs/
    build.log
    analyzer.log
  scope/
    expected-sources.csv
    observed-sources.csv
    module-task-status.csv
  config/
    effective-config-redacted.yml
    ruleset.xml
    ruleset.sha256
  reports/
    raw-report.sarif
    report-metadata.txt
  provenance/
    commit.txt
    dependency-resolution.txt
    artifact-checksums.txt
```

Not every analyzer can export every one of these files. Record `UNAVAILABLE` with a reason rather than fabricating data. Store only necessary information and follow organizational retention/access policies.

### 17.1. Sample Run Summary

```text
Run ID: ci-1842
Commit: abc1234
Build: Gradle wrapper / recorded version
JDK: 17
Analyzer: ExampleAnalyzer 4.2
Ruleset hash: sha256:example
Expected modules: api, gateway, billing
Observed modules: api, gateway, billing
Expected source sets: main
Observed source sets: main
Expected files: 1,240
Analyzed files: 1,238
Skipped files: 2
Unresolved types: 1
Timed out units: 0
Report status: PARTIAL
Exit code: 0
Conclusion: INCOMPLETE; investigate two skipped files and unresolved type.
```

Run summaries must separate expected, discovered, analyzed, and skipped counts. Do not rely on a single `fileCount` field.

## 18. Step-by-Step Investigation Workflow

### Step 1 — Identify the Symptom

Describe what is anomalous: empty report, finding spike, failed task, wrong finding location, IDE differing from CI, or incomplete scan. Record run ID and commit.

### Step 2 — Save Original Evidence

Copy logs, raw reports, commands, exit codes, task statuses, and timestamps before changing configuration.

### Step 3 — Verify Tasks

Check whether tasks ran, on the right modules, lifecycle, and profiles. Distinguish `success`, `skipped`, `no-source`, `failed`, and `cancelled`.

### Step 4 — Cross-Check Source Inventories

Compare expected modules/source sets/file lists with observed lists. Find missing files, excluded packages, and unprocessed generated sources.

### Step 5 — Export Effective Configuration

Record analyzer/plugin/JDK versions, ruleset hash, enabled rules, includes/excludes, classpath, suppressions, baseline, and execution options.

### Step 6 — Check Completeness

Check parser errors, unresolved symbols, timeouts, OOMs, skipped units, and report generation. If incomplete, resolve completeness before evaluating detection.

### Step 7 — Form a Hypothesis and Test One Change

Pick one evidence-backed cause. Change one variable at a time, record config diffs, and re-run on the same commit if possible.

### Step 8 — Compare Results

Compare reports, source manifests, rule inventories, and completion. Confirm whether findings changed due to code, config, tool version, or environment.

### Step 9 — Document Conclusion and Actions

Record root cause, evidence, impact scope, owner, fix, and verification method. If evidence is insufficient, leave status as `NEEDS_INVESTIGATION` or `INCOMPLETE`.

## 19. Common Troubleshooting Mistakes

| Wrong Practice | Why It Is Wrong | Right Practice |
|---|---|---|
| Sending only the last 20 lines of logs | Loses root errors and context | Save full logs, extract relevant regions |
| Empty report means clean | Task/rule/scope may not have run | Verify tasks, sources, rules, and completion |
| Comparing only file counts | Two sets of files can differ | Compare manifests/path lists or hashes |
| Reading only build scripts | Misses overridden values | Collect effective config |
| Running debug and sharing raw logs | Can leak secrets | Redact before sharing |
| Refreshing baseline immediately | May absorb new findings or mask scope loss | Save raw reports and adjudicate |
| Changing multiple configs at once | Cannot tell which change altered results | Change one variable, re-run controlled |
| Treating exit code 0 as complete | Tools can succeed partially | Check diagnostics/completion |
| Using old cached reports | Results do not belong to current commit | Check timestamps, hashes, and task inputs |
| Excluding packages to cut noise | May drop production code | Assess risk and approve scope |

## 20. Symptom-Based Checklists

### Empty Report

- [ ] Analyzer task appears in logs.
- [ ] Task not unexpectedly disabled/skipped/`NO-SOURCE`.
- [ ] Modules and source sets are right.
- [ ] Expected source files discovered.
- [ ] Ruleset loaded and required rules enabled.
- [ ] Sentinel fixture detected.
- [ ] No parser/classpath errors affecting coverage.
- [ ] Excludes, suppressions, and baseline checked.
- [ ] Run marked complete.

### Unexpected Surge/Drop in Findings

- [ ] Same commit or source diff clearly recorded.
- [ ] Tool/plugin/JDK versions cross-checked.
- [ ] Ruleset hash and enabled rules match or differences explained.
- [ ] Source manifests and module scopes compared.
- [ ] Classpath and dependency resolution compared.
- [ ] Suppressions, baselines, and includes/excludes compared.
- [ ] Cache/incremental modes and completion cross-checked.

### Wrong Finding Location

- [ ] Source and artifacts belong to the same commit.
- [ ] URIs/paths resolve properly to the repository.
- [ ] Debug line tables/source mappings checked.
- [ ] Generated/obfuscated/transformed code identified.
- [ ] IDE workspace and report paths are right.

### CI Differs from Local or IDE

- [ ] JDK and JVM args match or differences explained.
- [ ] Build wrapper/plugin versions match.
- [ ] Environment variables/profiles recorded.
- [ ] Classpath/dependency locks match.
- [ ] Rulesets and inspection profiles cross-checked.
- [ ] Task and source-set scopes equivalent.
- [ ] Caches and working directories checked.

## 21. Java Example: Logs Finish Normally Yet Results Are Incomplete

A wrapper may run an analyzer process and receive exit code 0, while the report indicates some files were not analyzed. Wrapper-calling systems must track process results and analysis completeness separately.

```java
enum AnalysisState {
    COMPLETE,
    PARTIAL,
    FAILED,
    CANCELLED
}

record AnalysisResult(
        int exitCode,
        AnalysisState state,
        int expectedUnits,
        int analyzedUnits,
        int skippedUnits,
        String reportPath) {

    boolean canBeTreatedAsClean() {
        return exitCode == 0
                && state == AnalysisState.COMPLETE
                && expectedUnits == analyzedUnits
                && skippedUnits == 0;
    }
}
```

This is an illustrative Java model, not an analyzer API. Some projects allow skipped units with valid reasons; in that case clean criteria must follow inventory policy rather than always requiring `skippedUnits == 0`.

### 21.1. Why Are Two Results Needed?

- **Process result:** did the process run and exit according to protocol?
- **Analysis result:** were mandatory units analyzed completely?

Process success does not imply analysis completeness. Conversely, a policy gate may return a non-zero exit code due to findings even when analysis completed. These two dimensions must be reported separately.

## 22. Troubleshooting Report Template

An investigation report can use this structure:

```text
Symptom:
  CI report has zero findings while IDE reports nullness warnings.

Run:
  ID, commit, timestamp, command, working directory

Runtime:
  JDK, OS/container, build wrapper, analyzer/plugin versions

Expected scope:
  modules, source sets, file inventory, required rule groups

Observed scope:
  discovered/analyzed/skipped files, task outcomes

Effective configuration:
  ruleset hash, enabled rules, include/exclude, classpath,
  suppressions, baseline, timeout and worker settings

Diagnostics:
  parser errors, unresolved symbols, warnings, exceptions

Reports:
  raw report path/hash, metadata, generation timestamp

Conclusion:
  ROOT_CAUSE / INCOMPLETE / NEEDS_INVESTIGATION

Evidence:
  exact log lines, manifest entries, config values

Next action:
  owner, change, rerun command, expected verification
```

Conclusions should be specific: e.g., “the `billing` module was omitted by the task because the CI profile was inactive”, rather than “Gradle has an issue”. If unproven, explicitly record hypotheses and verification steps.

## 23. Self-Check Exercises

### Exercise 1 — Empty Report

CI creates an empty report, exit code 0. Logs show task `NO-SOURCE`, while the repository has Java production files. Which evidence must be collected before calling the scan clean?

### Exercise 2 — Missing Logs

A developer sends only the last 15 lines of logs, without command or exit code. List missing items and why they are needed.

### Exercise 3 — Source Inventory

Two runs both report 500 files, yet one includes module `billing` and the other includes module `gateway`. Why are file counts insufficient for comparison?

### Exercise 4 — Effective Configuration

The ruleset in the repository enables taint rules, yet CI does not report SQL injection. List sources that can override or prevent the rule from running.

### Exercise 5 — Classpath

The analyzer reports unresolved interface implementations and traces stop at boundaries. Which classpath data needs checking?

### Exercise 6 — Source/Bytecode Mismatch

Findings point to wrong lines after upgrading a build plugin. How do you distinguish source mapping bugs from artifacts built from another commit?

### Exercise 7 — Local Differs from CI

Local reports 8 findings, CI reports 0. Create a table of configs/runtime/scope to compare.

### Exercise 8 — Sudden Drop in Findings

Findings drop from 300 to 90 after a PR touching only build config. Outline the investigation order to determine if this is scope loss.

### Exercise 9 — Sentinel Fixture

A sentinel taint fixture goes undetected. What does this prove, and what does it not prove?

### Exercise 10 — Sensitive Logs

Debug logs contain tokens on the command line and internal hosts. Which redaction preserves diagnostic value without leaking secrets?

### Exercise 11 — Incomplete Analysis

The analyzer process exits with code 0 yet completion status is `PARTIAL` and one rule group timed out. Which status should the gate return? Why?

### Exercise 12 — Evidence Bundle

Propose the minimum files in an evidence bundle so another reviewer can reproduce the run.

### Suggested Answers

- **Exercise 1:** Task path/outcome, profile, source roots, observed file manifest, rule inventory, effective config, parser diagnostics, report timestamp, and completeness. `NO-SOURCE` means the task did not process expected inputs.
- **Exercise 2:** Command, working directory, commit, build/tool/JDK versions, full logs, stdout/stderr, exit code, task status, report path, and timestamp. These identify the exact run and root error.
- **Exercise 3:** Equal counts do not imply identical file sets. Compare module/path lists or manifest hashes.
- **Exercise 4:** CI profiles, command-line properties, environment, parent POM/convention plugins, ruleset overrides, disabled rules, plugin versions, suppressions, task wiring, and source scope.
- **Exercise 5:** Compile/runtime classpath, module path, dependency versions, generated classes, JDK platform classes, custom stubs/models, and unresolved symbols.
- **Exercise 6:** Compare source commit, build ID, artifact checksums, debug line tables, compiler/build plugin versions, and source mappings.
- **Exercise 7:** JDK/JVM args, wrapper/plugin/tool versions, commit, classpath, ruleset, profiles/env, modules/source sets, includes/excludes, caches, and completion.
- **Exercise 8:** Check tasks/modules, source manifest, enabled rules, includes/excludes, suppressions/baseline, classpath, parser status, and completion; compare before/after raw reports.
- **Exercise 9:** Shows the fixture's execution path/config is not working as expected. Does not prove the entire analyzer is broken or all rules are wrong.
- **Exercise 10:** Replace secret values with consistent placeholders while preserving property names, timestamps, tasks, errors, and tool versions; store originals under internal access controls if policy permits.
- **Exercise 11:** `INCOMPLETE`, not `PASS`. Process exit 0 does not substitute for analysis completion.
- **Exercise 12:** Run summary, command, full logs, expected/observed source manifest, redacted effective config, ruleset/hash, raw report, commit, and dependency/artifact provenance.

## 24. Final Checklist Before Concluding Root Cause

- [ ] Saved original evidence before making changes.
- [ ] Recorded commit, run ID, timestamp, and command.
- [ ] Confirmed the analyzer/task actually ran.
- [ ] Collected stdout, stderr, exit code, and task outcomes.
- [ ] Built expected and observed source inventories.
- [ ] Identified source analysis vs bytecode analysis.
- [ ] Recorded analyzer/plugin/JDK/build-wrapper versions.
- [ ] Collected effective ruleset, enabled rules, and config hashes.
- [ ] Checked includes/excludes, suppressions, and baselines.
- [ ] Checked classpath, unresolved symbols, and generated code.
- [ ] Checked timeouts, OOMs, cancellations, parser errors, and skipped units.
- [ ] Verified the report belongs to the right commit/run.
- [ ] Redacted secrets before sharing.
- [ ] Classified root cause or explicitly noted undetermined parts.
- [ ] Assigned owner, next actions, and verification commands.
- [ ] Concluded clean only once scope and execution completeness were verified.

## 25. Summary

Static analysis troubleshooting starts with verifiable evidence. **Execution logs** show what tasks did and how they ended; **source lists** pinpoint exactly which parts of the program were processed; **effective configuration** reveals which rules, classpaths, and scopes the analyzer used. Missing any of these three groups allows reports to mislead.

Preserve the original run, compare expected against observed inventories, inspect configuration after merging all overrides, and only then vary one variable at a time. Distinguish process success from analysis completeness; distinguish zero findings from unexecuted scans; distinguish faulty source mappings from artifact mismatches. Evidence bundles must be sufficient for another person to reproduce while redacting secrets.

When a team follows the same runbook, empty reports, unusual finding shifts, unresolved symbols, wrong source mappings, and IDE/local/CI discrepancies will be investigated in the same disciplined order. Final conclusions can be **code bugs, analyzer bugs, configuration errors, missing scope, or incomplete runs**; each conclusion requires evidence and a concrete next action.
