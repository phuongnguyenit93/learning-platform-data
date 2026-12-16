# No Results Due to Empty Input or Unenabled Rules

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we explore static analysis of Java source code and bytecode, from control flow, data flow, and abstract interpretation to rules for detecting bugs and security risks. When integrating tools into the IDE, build, and CI, a confusing situation is **a successful scan run that shows no findings at all**.

An empty result can be completely valid: the scanned scope contains no violations checked by the rules. However, it can also be a sign that the scanner did not receive any files, the task did not actually run, bytecode was not generated yet, the rule was not enabled, the wrong profile was used, findings were filtered/suppressed, or the analysis did not complete.

This lesson belongs to the **Troubleshooting** chapter, titled **“No Results Due to Empty Input or Unenabled Rules”**. We will go from inputs to rule configuration, task execution, logs, reports, and verification with positive fixtures. The goal is to distinguish three states:

- **Analysis completed and detected no violations** within the defined scope.
- **No suitable targets or rules to analyze**, so an empty result does not imply safety.
- **Analysis did not complete or did not run**, so no conclusion can be drawn yet.

**No findings does not mean the code is safe.** Only when you know the scanner read the right inputs, ran the right rules, completed the analysis, and returned a report for the right scope does an empty result carry meaning within the limits of those rules.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **zero findings**, **zero input**, **rule disabled**, **filtered output**, and **incomplete scan**.
2. Verify whether the scanner was actually invoked in Gradle/Maven, the IDE, or CI.
3. Inspect source roots, source sets, generated sources, compiled classes, and the classpath.
4. Identify the actual rule/profile/configuration loaded, instead of only looking at configuration files in the repository.
5. Check rule IDs, enable/disable states, severity thresholds, and applicability conditions.
6. Distinguish findings hidden by suppression, baseline, report filters, or new-code-only mode.
7. Read logs, exit codes, report metadata, and the number of analyzed targets to determine scan completeness.
8. Use positive/negative control fixtures to verify that a rule runs and has detection capability.
9. Handle differences between the IDE, local build, and CI caused by JDK, modules, profiles, or caches.
10. Build a reproducible diagnostic workflow without concluding safety from an empty report.

## 2. Distinguishing “No Results” States

Before modifying configuration, identify exactly what is happening.

| State | What Happened | What Can Be Concluded? |
| --- | --- | --- |
| **Zero findings** | Scanner analyzed sufficient targets/rules and found no violations | No findings within the scope, configuration, and capability that ran |
| **Zero input** | No files/classes were passed into the scanner | Nothing can be concluded about the code |
| **Rule disabled** | The rule was not executed | Nothing can be concluded about the rule's property |
| **Filtered/suppressed** | Findings may exist but were hidden or excluded from the report/gate | Need to inspect raw results and policy |
| **Skipped/incomplete** | Part of the targets/rules were not analyzed or timed out | Conclusion is not yet complete |
| **Execution failure** | The task/process did not run or errored | No valid analysis results exist |
| **Report unavailable** | Analysis may have run, but the report was not written/read properly | Need to check the output path and upload |

### 2.1. An Empty Report Can Form in Many Ways

~~~text
No visible findings
  ├─ Scanner did not execute
  ├─ No eligible files/classes discovered
  ├─ Required bytecode/classpath missing
  ├─ Selected rule is disabled or absent
  ├─ Rule ran and found no matching condition
  ├─ Finding filtered/suppressed/baselined
  ├─ Report generated elsewhere or not uploaded
  └─ Scan stopped before relevant code was analyzed
~~~

These branches have different causes and fixes. Do not start by editing rules or deleting caches before determining which branch occurred.

### 2.2. “Build Succeeded” Does Not Prove the Scanner Ran

A build can succeed even if the analysis task is not bound to the lifecycle, is disabled by a profile, or is not in the task graph. Conversely, the scanner can run and generate a report while the exit code remains 0 because policy does not block warnings.

Verify the **task/process that actually executed**, rather than inferring from the overall build status.

## 3. General Diagnostic Workflow

Use the following sequence to avoid changing multiple variables at once:

1. Identify the run ID, command, revision, tool version, and report path.
2. Verify that the scanner task/plugin/process executed.
3. Verify the number of discovered files/classes and the module/source set scope.
4. Verify bytecode, JDK, and classpath if the rules require them.
5. Verify the loaded config/profile and enabled rule IDs.
6. Check excludes, suppressions, baselines, severity, and report filters.
7. Check parse/resolution errors, timeouts, skipped targets, and completeness.
8. Run a positive control known to produce a finding.
9. Run a negative control known not to produce a finding.
10. Only draw conclusions once raw results, scope, and completion status are confirmed.

~~~mermaid
flowchart TD
    A["No findings visible"] --> B{"Did scanner/task execute?"}
    B -->|No| C["Fix task, plugin, profile, or CI invocation"]
    B -->|Yes| D{"Are there eligible files/classes?"}
    D -->|No| E["Check source roots, modules, bytecode, includes"]
    D -->|Yes| F{"Is the target rule enabled?"}
    F -->|No| G["Fix ruleset/profile and verify loaded config"]
    F -->|Yes| H{"Are there filters, suppressions, or baseline?"}
    H -->|Yes| I["Inspect raw findings and policy"]
    H -->|No| J{"Did scan complete without errors?"}
    I --> J
    J -->|No| K["Handle parse, resolution, timeout, or report issues"]
    J -->|Yes| L["Run positive control and verify oracle"]
    L --> M{"Was positive control detected?"}
    M -->|No| N["Issue in rule/model/configuration or capability"]
    M -->|Yes| O["Zero findings is meaningful within inspected scope"]
~~~

This diagram is a conceptual workflow. Exact status names and log formats depend on the scanner.

## 4. Verifying Whether the Scanner Was Actually Invoked

First, check the **executed command and task**, not just the presence of a plugin in the build file.

### 4.1. Gradle

List relevant tasks:

~~~bash
./gradlew tasks --all
~~~

Preview the task graph before running:

~~~bash
./gradlew <analysisTask> --dry-run
~~~

Run the task with verbose logging:

~~~bash
./gradlew <analysisTask> --info
~~~

`<analysisTask>` is the actual task name created by the plugin/project. There is no single universal name valid for all plugins. Inspect the output to confirm the task is in the execution graph and that the process/tool is launched.

If the build has an aggregate task such as `check`, inspect its task dependencies and execution logs. Completion of an aggregate task does not prove every desired analysis task ran.

### 4.2. Maven

Inspect the effective POM to see the merged plugins/configs/profiles:

~~~bash
mvn help:effective-pom
~~~

Run the configured goal/plugin with debug logging:

~~~bash
mvn -X <configured-goal>
~~~

`<configured-goal>` is the actual goal bound or invoked in the project. Check execution logs, active profiles, and module selection. A plugin declared in `pom.xml` whose goal is never invoked produces no analysis results.

### 4.3. Checking Exit Codes Alongside Logs

An exit code of 0 can mean:

- The task ran with no operational errors.
- There were no blocking findings per policy.
- There were no targets to analyze.
- The task was configured to skip.
- The tool generated a report, but warnings do not fail the build.

You must read the logs and report metadata to know which case applies. An exit code does not replace file counts, rule execution, and completion status.

### 4.4. IDE and CI May Invoke Different Configurations

The IDE may use its own plugin, a different JDK, a different default profile, or only analyze open files. CI may run a full-project task, or it may use a minimal profile or skip modules.

Compare the actual command/task, tool/plugin version, JDK, config files, active profiles, project/module scope, suppressions/baselines, cache, and incremental mode.

## 5. Checking Inputs: Which Files Did the Scanner Find?

One of the most common causes of an empty report is that **files are outside the scanner's scope**.

### 5.1. Distinguishing Source Roots

A Java project may have:

~~~text
src/main/java
src/test/java
src/integrationTest/java
src/generated/java
build/generated/sources/annotationProcessor/java/main
target/generated-sources/annotations
~~~

The scanner might only scan `src/main/java`. If the code to be checked resides in another source set, it will not appear in the report.

Verify source roots in the build and scanner configurations, rather than only checking that the file exists on disk.

### 5.2. Checking Module Selection

A Gradle/Maven command might run only a single module or a selected subset of modules. For example, a build has 12 modules, but the command only analyzes the `api` module.

Record:

~~~text
Expected modules:
  api, domain, worker, ...

Selected modules:
  ...

Analyzed modules:
  ...

Skipped/excluded modules:
  ...
~~~

If the analyzed list does not match the expected list, you must explain the discrepancy before treating the report as complete.

### 5.3. Include/Exclude Patterns

A configuration might only select:

~~~text
**/src/main/java/**/*.java
~~~

Whereas the actual code resides in:

~~~text
**/src/integrationTest/java/**/*.java
~~~

Or a package might be excluded by a broad pattern. Check include/exclude rules in both the build plugin and scanner config. A misapplied exclude pattern can drop an entire directory without causing a syntax error.

### 5.4. File Extensions and Generated Sources

A source-based tool may only accept `.java`; a bytecode-based tool needs `.class`; another tool needs both source and bytecode to map locations.

Generated sources might be produced after the scanner task runs. If task dependencies do not require generation beforehand, the scanner can see **0 generated files** even though the build eventually creates them.

Check task ordering and generator outputs. Do not assume generated code is scanned automatically.

## 6. Checking Bytecode, Compilation, and Classpath

Some Java analyzers operate on source; some operate on bytecode; some require both. Missing bytecode is a frequent cause when rules produce no results or skip classes.

### 6.1. Source-Based Analysis

Source-based analyzers typically need accurate source roots, a Java source level/parser supporting the syntax, encoding/imports, symbol/type resolution, and the dependency classpath if rules need to understand APIs.

Without matching source files, the target count can be 0.

### 6.2. Bytecode-Based Analysis

Bytecode analyzers typically require compiled classes or JARs:

~~~text
build/classes/java/main
build/classes/java/test
target/classes
target/test-classes
~~~

These paths are examples; actual build outputs depend on plugins and configuration. If the scanner runs before compilation, the class directory might not exist yet or might contain stale bytecode. Ensure the analysis task depends on the right compile task and uses artifacts from the **same revision**.

### 6.3. Checking Classpath and Dependencies

A missing classpath can prevent the analyzer from resolving callees, annotations, framework types, or method models. Some tools halt the scan; others continue with an unknown/unresolved state.

Check whether dependencies were resolved, whether versions match the lockfile, whether the classpath/module path was passed to the scanner, whether generated classes are on the classpath, and whether dependency JARs have a compatible bytecode version.

**Being unable to resolve a method does not mean that method has no data flow.**

### 6.4. JDK and Java Source Level

An older scanner/parser might not understand constructs of the Java version used by the project. For example, source code contains `record`, pattern matching, or switch expressions, but the parser does not support them. The scanner might drop the file, report a parse error, or fail to build a complete AST.

Record explicitly:

~~~text
JDK runtime:
Java source level:
Compiler --release / target:
Class file version:
Scanner supported language level:
~~~

Do not change the source level just to silence scanner errors if doing so alters how the real build behaves. Use a scanner version that supports the right toolchain.

## 7. Checking Whether the Rule Is Enabled

After confirming inputs exist, check whether the **specific rule ID** is configured to run.

A tool may have hundreds of rules, while the current profile enables only a subset. Having the plugin installed does not mean every rule is active.

### 7.1. Distinguishing Rule Existence from Rule Execution

| State | Meaning |
| --- | --- |
| Rule exists in tool | The engine knows about that rule |
| Rule exists in config | There is a reference to or configuration for the rule |
| Rule enabled | The profile instructs the rule to run |
| Rule executed | The scanner actually evaluated the rule on targets |
| Rule produced finding | A violation satisfied the rule condition |
| Finding visible | The report was not filtered/suppressed |

These steps are distinct. Simply checking that a configuration file mentions the rule name is not enough to prove the rule ran.

### 7.2. Checking the Exact Rule ID

Rule IDs can be case-sensitive, namespaced, or change between versions. Obtain the ID from the documentation/logs/reports of the **exact version** being run.

Conceptual example:

~~~text
Rule family: nullness
Rule ID: possible-null-dereference
Profile: security-and-correctness
Expected state: enabled
~~~

Do not look for a similar-looking rule name and assume it checks the same property.

### 7.3. Severity Is Not Enablement Status

A rule may be enabled but have low severity or only produce informational findings. A quality gate that only blocks High severity and above might not fail the build even though the rule detected an issue.

Distinguish detection enable/disable, severity mapping, confidence threshold, build failure threshold, and report display filters.

Not seeing a build failure does not mean the rule did not run.

## 8. Checking Actual Configuration and Profile

A valid config file in the repository does not guarantee the scanner loaded that file.

Configuration sources can come from build plugin configuration, a ruleset file in the repository, CLI arguments, environment variables, IDE workspace settings, CI variables, an organization/server profile, or the tool's default configuration.

### 8.1. Illustrative Checkstyle Configuration

A minimal Checkstyle ruleset can declare a check inside `TreeWalker`:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <module name="TreeWalker">
        <module name="UnusedImports"/>
    </module>
</module>
~~~

This example illustrates a source-level check. It does not enable all bug/security rules and does not replace taint analysis. If the scanner runs Checkstyle with a ruleset containing only `UnusedImports`, you should not expect it to report SQL injection or nullness like a SAST/data-flow engine.

### 8.2. Overridden Profile Configuration

Some systems have a precedence order among CLI, project config, and server profiles. For example, the local file enables a rule, but CI passes a different profile; actual results follow the CI profile.

Inspect startup logs to find:

- Loaded config path.
- Profile name and version.
- Rule count/enabled count.
- CLI overrides.
- Environment-specific overrides.
- Warnings about invalid configs or non-existent rules.

### 8.3. Checking Config Parsing

A config file might exist yet contain errors or reference wrong rules. The scanner might stop immediately, skip the invalid rule, fall back to default config, or continue while logging a warning.

Look for logs such as `unknown rule`, `invalid configuration`, `cannot load ruleset`, `profile not found`, or tool-equivalent messages. Do not assume the default profile is the intended profile.

## 9. Rule Ran but Conditions Were Not Met

Even when a rule is enabled and inputs exist, the rule may still produce no findings because the detection condition did not occur.

For example, an SQL injection rule requires an untrusted source to reach an SQL sink along an unsanitized path. A method containing only a constant SQL string does not satisfy that property.

### 9.1. Checking Sources, Propagation, and Sinks

For taint rules, verify:

- Is the source recognized?
- Is data tracked through assignments/returns/fields?
- Does the call graph include the callee?
- Is the sink API modeled correctly?
- Is a sanitizer/validator being recognized too broadly?
- Is there a guard/path condition eliminating the path?
- Is necessary context/alias sensitivity present?

An unmodeled source or unrecognized sink can keep a rule silent even when the code has risk.

### 9.2. Nullness Rules Require State at the Exact Program Point

~~~java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

This is a case where NPE should not be reported at the dereference if the analyzer understands the guard.

Conversely:

~~~java
static int unsafeLength(String value) {
    int length = value.length();
    if (value == null) {
        return 0;
    }
    return length;
}
~~~

The guard comes after the dereference; an appropriate rule must consider the dangerous path before the guard. These two patterns are useful positive/negative controls.

### 9.3. Do Not Relax Conditions to Force Warnings

If a rule does not report on a fixture, do not immediately alter ground truth or disable guards in real code. Verify inputs, scope, rules, models, and the oracle first. The goal is to understand the root cause, not to generate warnings at all costs.

## 10. Suppression, Baseline, and Report Filters

Findings can be generated during analysis yet not appear in the report the developer is viewing.

### 10.1. Suppression

Common forms:

- Annotation suppression.
- Comment suppression.
- File/package/module suppression.
- Server-side issue status.
- Rule-specific exclusion.
- Organization policy.

Check suppression at the finding location, parent scopes, and the config used in CI. Suppressions can be inherited from a package or module, not just on the line of code.

### 10.2. Baseline

A baseline can hide pre-existing findings and only show new findings. If all current findings are in the baseline, the incremental report can be empty even though raw analysis found many issues.

Verify the baseline file/version, the revision used to create the baseline, matching/fingerprint policy, findings marked existing/accepted, and `new code only` mode.

A baseline does not prove old findings have been fixed.

### 10.3. Severity/Confidence Filters

A report displaying only High/Critical may omit Medium/Low findings. The rule can still run and produce lower-level results.

Check minimum severity, confidence threshold, category filters, file/path filters, new-code filters, maximum findings/report limits, and active UI filters.

### 10.4. Report Output and Report View Differ

The scanner might write a raw report to one path while the IDE/CI displays another report or a filtered version. Verify the report path, timestamp, revision, and run ID. Do not conclude raw findings equal 0 solely from a dashboard screen.

## 11. Checking Parse, Resolution, and Completeness

The scanner can process part of the code while skipping files due to the parser or resolver.

### 11.1. Signs to Look For in Logs

Depending on the tool, look for equivalent messages:

~~~text
No source files found
No classes to analyze
0 files included
Skipping analysis task
Rule disabled
Unknown rule ID
Unable to load ruleset
Parse error
Unsupported class file version
Missing classpath entry
Unresolved method/type
Analysis timed out
Partial analysis
Report generation skipped
~~~

These strings are only search examples; exact messages depend on the tool/version.

### 11.2. Parse Errors Can Drop Files

An unparseable file may be skipped or cause the task to fail. Looking only at finding counts without checking file parse errors can cause an empty report to be misinterpreted.

Count discovered files, files parsed successfully, parse failures, files skipped, classes loaded, unresolved symbols, and rules executed.

### 11.3. Timeouts and Partial Analysis

A solver or interprocedural analysis may time out before completing. Some tools still output a report with the portion already processed.

Check global timeouts, per-file/per-method timeouts, solver query timeouts, loop/path/context limits, truncated path/state counts, and completion flags.

**A partial report is not evidence that unanalyzed parts are free of bugs.**

## 12. Reading Scan Metrics to Confirm Inputs

If the tool outputs a scan summary, record these numbers:

~~~text
Run ID:
Revision:
Expected source files/classes:
Discovered files/classes:
Successfully parsed/analyzed:
Skipped:
Parse errors:
Unresolved types/methods:
Enabled rules:
Executed rules:
Findings before filters:
Findings after filters:
Timeouts/truncations:
Completion status:
Report path:
~~~

If the scanner does not provide these metrics, use logs/debug output or build metadata to verify the equivalents. Explicitly mark which fields are unavailable instead of filling in 0.

### 12.1. An Example of Metric Analysis

~~~text
Expected Java files:       240
Discovered Java files:       0
Parsed files:                0
Rules enabled:              35
Findings:                    0
Task status:            SUCCESS
~~~

Conclusion: **zero input**, not a clean scan. Check source roots, include patterns, module selection, or task invocation.

Another example:

~~~text
Expected Java files:       240
Discovered Java files:     240
Parsed files:              240
Rules enabled:               0
Findings:                    0
Task status:            SUCCESS
~~~

Conclusion: inputs exist, but no rules are enabled. Check profile/ruleset/config precedence.

## 13. Using Positive Controls to Verify Rules

A **positive control** is a fixture known to contain a violation that must produce a finding when the scanner, rule, and scope are configured properly.

Direct NPE example:

~~~java
final class NullPositiveControl {
    static int run() {
        String value = null;
        return value.length(); // EXPECT: null-dereference finding
    }
}
~~~

If the scanner does not report it, check in order:

1. Is the fixture inside the source set/target?
2. Does the file parse/compile?
3. Is the nullness rule enabled/executed?
4. Does the rule profile filter out the category/severity?
5. Is the finding suppressed/baselined?
6. Does the rule support this type of analysis?
7. Do logs show resolution errors/timeouts?
8. Does the oracle match the rule ID/location of the running version?

### 13.1. Positive Controls Must Be Within Supported Scope

If a tool only analyzes bytecode, compile the fixture and provide the class output. If a rule requires a source model for HTTP, the fixture must use an entry point or properly configured model. Do not use a fixture outside documented capabilities and then conclude the tool is broken.

### 13.2. Positive Controls Do Not Replace Benchmarks

A simple fixture verifies the rule's execution path, but it does not prove good recall across the whole project. You also need a regression corpus and properly labeled benchmarks.

## 14. Using Negative Controls to Detect Overly Broad Rules

A negative control is a fixture verified to have no violation of the property under test.

Null guard example:

~~~java
final class NullNegativeControl {
    static int run(String value) {
        if (value == null) {
            return 0;
        }
        return value.length(); // EXPECT: no null-dereference finding
    }
}
~~~

If the rule reports it, check whether the finding is a false positive caused by an unrecognized guard, another rule reporting on the same line, a misunderstood contract/annotation, the fixture actually having side effects/aliases changing the assumption, or the oracle mismatching findings.

### 14.1. Positive/Negative Pairs Help Distinguish Causes

~~~java
static int unsafe(String value) {
    return value.length();
}

static int safe(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

A rule that reports neither may be disabled or lack capability. A rule that reports both may be too coarse or fail to understand guards. A rule that reports only `unsafe` is the expected behavior within the scope of this example.

## 15. Creating Taint Fixtures to Test Source/Sink Models

Positive SQL injection control:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlPositiveControl {
    static void run(Statement statement, String requestName)
            throws SQLException {
        String query =
                "SELECT id FROM users WHERE name = '" + requestName + "'";
        statement.executeQuery(query);
    }
}
~~~

Assume `requestName` is a modeled untrusted source.

Negative control using value binding:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class SqlNegativeControl {
    static void run(Connection connection, String requestName)
            throws SQLException {
        String query = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement =
                     connection.prepareStatement(query)) {
            statement.setString(1, requestName);
            statement.executeQuery();
        }
    }
}
~~~

If neither reports, check source/sink models, rule activation, and task scope. If both report, check the sanitizer/parameter-binding model and rule semantics.

### 15.1. Wrong Models Can Produce Empty Results

A model might accidentally mark a source API as trusted, a sink as safe, or all values as sanitized. Inspect the loaded models and versions; do not just look at model files in the repository while ignoring profile/runtime overrides.

## 16. Testing Rule Config with a Single Rule

When suspecting a large ruleset is misconfigured, create a **minimal test configuration** enabling only the single rule to verify, on a small fixture.

Workflow:

1. Use a verified positive fixture.
2. Create a minimal config using the official syntax of the exact tool.
3. Enable only the rule ID under test.
4. Run the exact scanner task on the fixture.
5. Confirm logs indicate the rule was loaded and executed.
6. Inspect the raw report and primary location.
7. Add a negative control.
8. After confirmation, move the configuration back into the project profile and check precedence.

A minimal configuration helps isolate faults, but it does not prove the production profile loads the same config. The final step must verify the **effective configuration**.

## 17. Cache and Incremental Mode Can Yield Stale Results

Some scanners reuse ASTs, bytecode indexes, method summaries, or finding caches. If cache keys/invalidation are incorrect, results can become stale.

When suspecting cache issues:

- Compare an incremental run against a full scan on the same revision.
- Check cache metadata/version.
- Verify whether dependency/rule/model changes invalidate properly.
- Inspect cache hit/miss logs and invalidated files.
- Perform a run without the scanner cache using a mechanism supported by the tool.

Do not arbitrarily delete the entire build cache or project directory before saving logs; that can destroy reproduction evidence. Prefer **scoped and reversible** cache operations.

## 18. Differences Between IDE, Local Build, and CI

If the IDE shows findings while CI does not, or vice versa, compare these variables:

| Variable | IDE | Local Build | CI |
| --- | --- | --- | --- |
| JDK | May use IDE-selected JDK | Shell JDK | Runner JDK |
| Source roots | Project model | Build config | CI build/profile |
| Rule profile | Workspace/server | Local file | CI variable/server |
| Scanner version | IDE plugin | Build plugin | Pinned plugin/image |
| Classpath | IDE index | Resolved dependencies | CI-resolved dependencies |
| Suppression | Editor/project | Build config | Server policy |
| Scope | Open file/project | Module command | CI matrix/module selection |
| Cache | IDE index | Local cache | Remote/fresh runner |

### 18.1. Checking Effective Configuration in All Three Places

Do not just compare config file names. Compare **values after merging/overriding** and rule versions. If the tool has a command to dump effective config, use it. Otherwise, collect startup logs and task debug output.

### 18.2. Checking Case-Sensitive Paths

Linux-based CI runners can be case-sensitive in paths, whereas a local Windows environment is not. A source root or config path with wrong casing may work locally yet fail to be found in CI.

### 18.3. Do Not Modify Code to Compensate for Wrong Scanner Config

If CI fails to scan a module due to a wrong source root, moving files or adding suppression annotations does not solve the root cause. Restore the right scope/config first; then address real findings.

## 19. Empty Report: Checking Output and UI

Sometimes the scanner runs and produces a raw report, yet users do not see it because of the report path, format, or upload step.

Check:

- Was the report file created?
- Does the timestamp match the current run?
- Do the revision/run ID match?
- Is the file 0 bytes or does it simply contain no findings?
- Was the CI artifact uploaded?
- Is the dashboard reading the right project/branch?
- Does the UI have category/severity/new-code filters?
- Is there pagination or a finding count limit?
- Do the raw report and normalized report differ?

### 19.1. Distinguishing an Empty File from an Empty Result

- **No report file:** the task may not have run, or the output path is wrong.
- **0-byte report file:** there may be a write error, process termination, or the tool failed to produce content.
- **Valid report with 0 diagnostics:** may be a clean scan or zero input/rule.
- **Report has diagnostics but UI is empty:** may be an upload, mapping, branch, or filter issue.

Open the raw artifact if permitted and cross-check metadata, rather than looking solely at the dashboard.

## 20. Common Issues and How to Handle Them

| Symptom | Possible Cause | First Check |
| --- | --- | --- |
| Task success, 0 files | Wrong source roots/includes | File discovery and source sets |
| Source exists, 0 classes | Not compiled yet or wrong output path | Task dependency/compiled output |
| Files exist, 0 enabled rules | Empty profile/ruleset | Effective config/rule count |
| Rule in config but not running | Wrong ID/version mismatch/override | Startup log and rule execution |
| Local has warnings, CI does not | Different JDK/profile/scope | Effective config and task graph |
| Raw report has findings, UI does not | Filter/upload/branch mapping | Raw vs displayed report |
| Old findings disappeared | Baseline/new-code/suppression | Baseline match and suppression |
| Security rule not reporting | Missing source/sink model | Entry point, propagation, sink |
| Some files skipped | Parse/unsupported syntax | Parse errors/language level |
| Unusually fast scan | Empty input, task skipped, timeout | Files analyzed/completeness |
| No findings after incremental run | Wrong cache/invalidation | Compare full scan at same revision |
| Green build despite rule warnings | Gate threshold not blocking | Severity/quality gate |
| CI cannot find config | Path/casing/working directory | Resolved config path |
| Report belongs to old revision | Stale artifact | Commit/run ID/timestamp |

## 21. Minimal Reproduction Workflow

When an issue is hard to reproduce, create a small sample in a test fixture or experimental workspace **following the project's workflow**:

1. One compilable Java file.
2. One clear bug the rule must detect.
3. One corresponding safe case.
4. One minimal config enabling the exact rule.
5. One clear source root/bytecode target.
6. One deterministic scanner command.
7. One dedicated report output path.
8. Logs and metadata recording tool/JDK/version.

Do not place experimental fixtures inside production modules just to force CI warnings. Use a dedicated source set or official harness to avoid polluting the baseline and project quality metrics.

### 21.1. If the Minimal Fixture Works

When the positive fixture reports properly while the real project has no findings, the issue likely lies in scope/project configuration, source/sink/library models, build task ordering, baseline/filters, or path complexity/capabilities.

When the positive fixture also fails to report, focus on rule enablement, config loading, tool/version support, scanner execution, and rule implementation/capability.

### 21.2. If the Minimal Fixture Does Not Compile

Resolve fixture/toolchain errors first. A parser error provides no evidence regarding nullness/taint capability. If the goal is to test parser compatibility, use a dedicated oracle for parse errors.

## 22. When Should Zero Findings Be Considered a Valid Result?

Only after confirming:

- The scanner task/process executed.
- The revision and tool version are correct.
- Expected scope and analyzed scope match.
- Source/bytecode/classpath are valid.
- Required rules were enabled and executed.
- There are no unexpected suppressions/filters/baselines.
- No parse/resolution/timeout/truncation affected targets.
- The raw report was generated and tied to the right run.
- Positive controls for the rules/profile passed.
- The conclusion is strictly limited to the **checked properties and scope**.

Even when all conditions are met, the appropriate conclusion remains:

> No findings were detected by the executed rules/profile within the analyzed scope and revision.

Do not overgeneralize to “the project has no bugs” or “there are no security vulnerabilities”.

## 23. Recording Evidence Before Modifying Configuration

A useful troubleshooting ticket should capture:

~~~text
Symptom:
  No findings in current report

Repository revision:
Build command and task:
Scanner/plugin version:
JDK/source level:
Active profile/rule IDs:
Expected and analyzed source roots:
Expected and analyzed files/classes:
Classpath/dependency snapshot:
Raw report path and timestamp:
Filters/suppressions/baseline:
Parse/resolution/timeout logs:
Completion status:
Positive-control result:
Negative-control result:
Root cause:
Corrective change:
Verification after change:
~~~

Merely writing “scanner does not work” or “no warnings” makes it hard for the next person to reproduce and can lead to repeating unnecessary actions.

## 24. Practice Exercises with Answers

### Exercise A — Task Success with 0 Files

Logs state:

~~~text
Task completed successfully
Discovered files: 0
Analyzed files: 0
Findings: 0
~~~

**Question:** Can we conclude the project is clean?

**Answer:** No. This is zero input. Check source roots, include patterns, module selection, and task invocation.

### Exercise B — Files Exist but Rule Count Is 0

~~~text
Discovered files: 180
Parsed files: 180
Enabled rules: 0
Findings: 0
~~~

**Answer:** Rules are not enabled or the profile contains no rules. Check effective config and active profile.

### Exercise C — Green Build Despite Warnings Not Appearing

The scanner runs, yet the gate only fails on Critical while the rule produces Medium findings.

**Answer:** The rule may have run. The green build is due to the failure threshold, not a disabled rule. Open the raw report and check severity policy.

### Exercise D — Local Reports, CI Does Not

Local uses JDK 17 and the security profile; CI uses the fast profile and only scans the `api` module.

**Answer:** This is configuration/scope drift. Compare effective profile, JDK, task graph, and analyzed modules before comparing finding counts.

### Exercise E — Rule Name in Config but Not Executing

The ruleset contains the rule ID; logs report `unknown rule`.

**Answer:** The ID may be invalid or may have changed across versions. Use a rule ID supported by the exact version and confirm startup logs after fixing.

### Exercise F — Findings in Raw Report but Empty Dashboard

**Answer:** Check upload, branch/project mapping, UI filters, report parser, and run ID. Do not change rules since detection already exists in the raw report.

### Exercise G — Security Rule Does Not Report SQL Injection

The fixture connects HTTP input to `Statement.executeQuery`, yet the source was not declared in the model.

**Answer:** The rule may not recognize the source. Configure the appropriate source model/entry point, then run positive and `PreparedStatement` negative controls.

### Exercise H — Bytecode Scanner Runs Before Compile

The scanner logs `No classes to analyze`, even though Java sources are present.

**Answer:** The scanner requires compiled classes. Ensure the task depends on compiling the right source set and uses outputs from the current revision.

### Exercise I — Zero Findings After Scanner Upgrade

The same project had 50 findings before upgrading; after the upgrade the report is empty, and logs indicate the ruleset failed to load.

**Answer:** This is a configuration failure, not an improvement in code quality. Fix ruleset/version compatibility and re-run positive controls.

### Exercise J — Baseline Hides All Findings

The raw report has 32 findings, yet UI new issues equals 0.

**Answer:** All 32 findings may have matched the baseline. They have not been proven resolved. Check the baseline and existing/new statuses.

### Exercise K — Scan Timeout

The scanner analyzed 90/100 files and then timed out; the report has 0 findings.

**Answer:** Incomplete scan. Inspect the 10 unanalyzed files and the timeout; do not conclude clean.

### Exercise L — Positive Control Does Not Report

Fixture `String value = null; return value.length();` creates no finding, even though the file parsed.

**Answer:** Check rule enablement/execution, profile, models, rule capability, suppression, and raw report. If the rule is expected to support local nullness and still does not report in a minimal configuration, create a reproduction and investigate the rule.

### Exercise M — Negative Control Is Flagged

A fixture with a null guard before `value.length()` is still flagged by the scanner.

**Answer:** Check primary location, rule ID, side effects, path sensitivity, and guard refinement. If ground truth is correct, this may be a false positive.

### Exercise N — Empty Incremental Scan, Full Scan Has Findings

**Answer:** Check cache/invalidation and dependency graph. Compare results on the same revision; incremental mode must not drop findings within the target scope.

### Exercise O — Determining the Right Status

A run has valid source files, enabled rules, completed scanner, valid raw report, and passing positive controls. The report has no findings for the module under test.

**Answer:** You can conclude zero findings **within the analyzed module, rule/profile, and revision**. Do not claim the entire project is bug-free.

## 25. Quick Diagnostic Checklist

1. Did the scanner task/process actually run?
2. Are command, revision, tool version, and JDK correct?
3. Are modules/source sets/generated sources correct?
4. Were files/classes discovered and parsed successfully?
5. Was bytecode built from the right revision if required?
6. Are classpath/dependencies/models complete?
7. Is the exact rule ID in the active profile?
8. Do logs confirm the rule was loaded/executed?
9. Do severity/confidence thresholds hide findings?
10. Are suppressions, baselines, and report filters applied?
11. Did parse/resolution/unsupported-version errors appear?
12. Did timeouts, truncations, or skipped targets make the scan incomplete?
13. Does the raw report match the right run/revision and was it uploaded?
14. Does the positive control produce a finding?
15. Does the negative control avoid a finding?
16. Does the incremental result match a reference full scan?
17. After fixing configuration, is evidence saved and reproducible?

## 26. Key Takeaways

- **Zero findings, zero input, rule disabled, filtered output, and incomplete scan are different states.**
- **A successful build does not prove the scanner/task ran**, and exit code 0 does not mean there are no warnings.
- Check inputs from source roots, modules, source sets, and generated files through compiled classes and classpath.
- **A rule existing in the tool/config does not mean the rule was enabled and executed** on targets.
- Check effective profile, config precedence, severity thresholds, suppressions, baselines, and UI/report filters.
- Read logs for parse errors, resolution failures, unsupported bytecode, timeouts, skipped files, and scan completeness.
- Use **positive controls** to prove the detection path works, and **negative controls** to check that rules do not over-report.
- Compare IDE, local build, and CI using actual JDK, scope, rule profiles, models, and versions.
- Only conclude zero findings when the scanner fully analyzed the required scope and results are verified; conclusions are always bounded by the rules and tool capabilities.
