# Rules Changing Names, Defaults, or Matching Behavior After Upgrades

## 1. Why Can Analyzer Upgrades Change Results?

After upgrading a Java static analysis tool or rule pack, teams may observe unexpected changes:

- Rule IDs or display names change, causing the dashboard to treat old findings as new findings.
- A previously disabled rule becomes enabled by default under a new preset/default.
- Default severity, thresholds, or parameters change.
- The exact same Java snippet previously had no warning and now has a finding; or an old finding vanishes.
- A warning moves from source location to sink location, gets a longer call path, or receives a different fingerprint.
- Old baselines/suppressions stop matching because rule IDs, keys, or location normalization changed.
- CI builds fail even though the IDE still shows previous results.

These changes are not necessarily analyzer bugs. A new version may fix bugs, add support for newer Java syntax, improve symbol resolution, add source/sink models, or change defaults to increase coverage. However, an upgrade can also introduce regressions, miss findings, alter policy, or cause old configurations to be interpreted differently.

The lesson **Rules Changing Names, Defaults, or Matching Behavior After Upgrades** belongs to the **Troubleshooting** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It guides you through investigating rule changes after analyzer/rule pack upgrades: verifying exact versions and configurations, distinguishing renames from semantic changes, comparing old/new reports on identical source, inspecting AST/type/CFG/data-flow behavior, migrating baselines and suppressions, and rolling out migrations cleanly across IDE, build, and CI.

After this lesson, you will be able to:

- Recognize types of changes to rule IDs, rule names, defaults, severities, and matching semantics.
- Perform a reproducible A/B comparison between two versions.
- Distinguish code regressions, configuration drift, dependency/classpath drift, and analyzer behavior changes.
- Analyze new/missing findings using source locations, resolved symbols, CFGs, taint paths, and library models.
- Migrate baselines/suppressions verifiably without masking new bugs.
- Write regression fixtures and roll out new rule packs safely.

> **Investigation principle:** hold the source revision and build conditions constant, changing only one variable at a time. If you upgrade JDK, change classpath, edit config, and upgrade the analyzer simultaneously, you will not know which change caused the different output.

## 2. Recognize Symptoms Before Editing Configuration

Describe the exact incident accurately. Saying “there are more warnings after the upgrade” is insufficient to locate the cause.

| Symptom | Possible Cause Group | Evidence to Collect |
| --- | --- | --- |
| Rule ID changed yet location and content match | Rename/migration or rule split/merge | Release notes, rule catalog, old/new fingerprints |
| Many rules appear for the first time | Default activation, preset changed, config failed to load | Effective config, enabled-rule list, scan logs |
| Severity increased/decreased | Default severity or mapping policy changed | Before/after rule metadata, project overrides |
| New finding on identical code | Expanded matching, new model, new false positive, or real bug | A/B reports, code path, resolved types |
| Old finding disappeared | Rule disabled/retired, threshold raised, narrowed matching, incomplete scan | Rule execution report, config diff, completeness |
| Finding location changed | Source mapping, parser/AST update, fingerprint algorithm | Source revision, location mapping, raw report |
| Suppression stopped working | ID/key/annotation syntax or scope changed | Suppression config, migration map, diagnostics |
| IDE and CI differ | Different versions, JDK, classpath, config/profile, or cache | Toolchain manifest and effective configuration |

### 2.1. Classifying New and Disappeared Findings

Do not rush to call a new finding a code bug or a vanished finding fixed. Results can change because:

- A rule previously did not run and is now enabled.
- The same rule's new matcher recognizes additional overloads or subtypes.
- A new library model marks an API as a source/sink.
- Old symbol resolution failed to resolve a method, while the new version resolves it.
- A rule expanded scope from intraprocedural to interprocedural.
- A new parser handles syntax the old version skipped.
- Default thresholds or severities changed.

### 2.2. Determining Impact Scope

Before rolling back or disabling rules, answer:

1. Did only one rule change or many rules in the same pack?
2. Only one module or every project?
3. Only source analysis or did bytecode analysis change too?
4. Only one JDK/source level or all?
5. Only the IDE or build/CI as well?
6. Only new findings or also baselines, suppressions, and gates?

A narrow scope speeds up isolation: for instance, one SQL rule changing due to a JDBC model, versus all findings changing because the build classpath is no longer loaded.

## 3. Freeze the Environment Before Comparing

A reliable comparison requires two runs with identical inputs, varying only the variable under investigation. Save manifests for both old and new versions.

| Group | What to Record |
| --- | --- |
| Source | Commit SHA, dirty state, submodules, and generated sources |
| Analyzer | Engine version, plugin version, rule pack version |
| Rule config | Config file, preset/profile, enabled rules, parameters, overrides |
| Runtime | Analyzer runtime JDK, OS/container image, memory and time budgets |
| Compile | Java source/release level, compiler flags, annotation processors |
| Build | Maven/Gradle wrapper, tasks, profiles, and generated-code phase |
| Dependencies | Resolved classpath/module path, JAR checksums or lock state |
| Models | Framework, source/sink, sanitizer, nullness, and method summaries |
| Scope | Modules, source roots, test/generated/vendor exclusions, entry points |
| Output | Raw report, normalized report, baseline, suppressions, and severity mapping |

### 3.1. Keep Source Revision Immutable

Pick a buildable commit. If generated sources exist, generate them with the same build task and save artifacts or checksums. Never compare an old report on commit A with a new report on commit B and conclude rule behavior changed.

### 3.2. Keep Classpath and Bytecode Consistent

Source analyzers need symbol resolution; bytecode analyzers need accurate class files and dependency metadata. If a dependency disappears or changes version, the analyzer may:

- Fail to resolve overloads.
- Pick a different target set for interface dispatch.
- Fail to load a framework model.
- Mark method returns as unknown.
- Fail to recognize source/sink wrappers.

A classpath change can look like a rule matching change. Verify dependency resolution before tuning rules.

### 3.3. Save Effective Configuration, Not Just Config Files

A config file can inherit presets, project defaults, command-line overrides, and environment variables. Identical files on disk do not prove identical **effective configs**. If the tool supports dumping effective configuration or the list of actually executed rules, save that output alongside the report.

### 3.4. Check Scan Completeness

Record parser errors, unsupported syntax, unresolved symbols/calls, skipped modules, disabled rules, timeouts, depth limits, and solver `UNKNOWN` states. Findings disappearing when rules do not run or files are skipped is not proof that matching improved.

## 4. Rule IDs and Display Names Can Change in Multiple Ways

Rule IDs are technical identifiers typically used by baselines, suppressions, dashboards, and CI policies. Rule names are display labels for users. These two can change independently.

### 4.1. Pure Rename

A rule can change its ID due to namespace standardization, vendor prefix changes, or moving to a new catalog. If the semantic contract remains identical, migration can be a one-to-one mapping:

```text
old: JAVA.NULL.DEREFERENCE
new: java.null-dereference
relation: rename
semantic_change: none
```

This is an illustrative example only. Never infer a rename solely because two names look similar; require release notes, migration guides, or confirmation from the vendor/maintainer.

### 4.2. One Old Rule Split into Multiple New Rules

For example, a general `INJECTION` rule is split into:

- SQL injection.
- Command injection.
- LDAP injection.
- Template injection.

An old finding may map to one of several new rules depending on sink/context. Mapping is no longer one-to-one; inspect individual findings and preserve historical links.

### 4.3. Multiple Old Rules Merged

Two old rules may be replaced by a single new rule with a unified detector. When merging:

- Multiple old IDs may point to one new ID.
- Severity or metadata may be normalized.
- Fingerprints may change.
- Old suppressions may be broader or narrower than the new policy.

Do not copy all suppressions to the new rule without reviewing scope; you might accidentally suppress cases not covered by the old rule.

### 4.4. Rule Retired or Replaced

If a rule is retired, determine:

- Was the rule removed as unnecessary or replaced by another rule?
- Does the replacement rule share the same property and scope?
- Are old findings kept in history or closed?
- Does the old baseline need migration or just archiving?
- Do CI gates still reference the retired ID?

A retired rule does not mean the issue it detected disappeared from the code.

### 4.5. Building a Migration Map with Relations and Confidence

| Old ID | New ID | Relation | How to Handle |
| --- | --- | --- | --- |
| `OLD_NULL` | `JAVA_NULL_DEREFERENCE` | Rename | Can map if contract unchanged |
| `OLD_INJECTION` | `SQL_TAINT`, `CMD_TAINT` | Split | Review individual findings/paths |
| `OLD_RESOURCE_A`, `OLD_RESOURCE_B` | `RESOURCE_LIFECYCLE` | Merge | Dedup and verify root cause |
| `OLD_API` | — | Retired | Check replacement or archive |

This is an example table. Real migration maps require verified sources, applicable versions, confidence, and reviewers. When uncertain, mark `MANUAL_REVIEW` instead of guessing.

## 5. Defaults and Rule Configuration Changing

An upgrade can preserve rule IDs while changing behavior because defaults or presets changed. This is often missed when teams only inspect config file diffs.

### 5.1. Default Rule Activation

A rule previously `off` may turn `on` in a new preset; a rule group may move from optional to recommended. As a result, many findings appear even though code did not change.

Check:

- Is the rule ID in the before and after enabled-rule lists?
- Did the default preset/profile change?
- Was a new rule pack automatically added as a dependency?
- Is the old config still recognized under the right path/name?
- Did a config parse error cause the tool to fall back to defaults?

### 5.2. Default Severity

A rule may change its default from Medium to High or from Warning to Error. This affects CI gates even when finding counts stay constant. Distinguish:

- Severity defined by the rule pack.
- Severity overridden by the project.
- Severity mapped to dashboard/CI.
- Priority computed by the organization based on exposure and impact.

Do not treat an increased severity as proof the detector is more accurate. It is a classification/prioritization change until reviewed separately.

### 5.3. Default Thresholds and Confidence

Changed thresholds can raise or lower finding counts. If the tool uses confidence scores, verify score calibration and threshold meaning in the new version. Do not assume `0.8` means the same confidence across two versions if the vendor changed how it is computed.

### 5.4. Scope and Exclusion Defaults

A new preset might include test sources, generated code, test fixtures, or additional framework entry points. Conversely, a module might be excluded from default scans. This changes both finding counts and the coverage denominator.

### 5.5. Analysis Depth Defaults

Tools may adjust limits on:

- Call depth or interprocedural scope.
- Number of contexts/points-to targets.
- Path sensitivity.
- Solver time budgets.
- Loop widening or iteration budgets.
- Maximum findings per rule/file.

Greater depth can find more source-to-sink paths while increasing runtime and potentially adding conservative findings. Smaller budgets can make results incomplete. Inspect scan diagnostics rather than just counting reports.

### 5.6. Declaring Configurations Explicitly After Understanding Migration

Instead of relying on defaults, teams can declare critical policies explicitly in version-controlled config. Illustrative schema example:

```yaml
analysis:
  java_release: 17
  include_tests: false
  include_generated: true
  fail_on_incomplete: true

rules:
  JAVA_NULL_DEREFERENCE:
    enabled: true
    severity: high
  JAVA_SQL_TAINT:
    enabled: true
    severity: critical
    analysis_scope: interprocedural
```

These keys are **pseudo-configuration**, not the syntax of any specific analyzer. Use the official schema/CLI of the deployed tool. The purpose is to keep policies explicit, reviewable, and less reliant on hidden defaults.

## 6. Matching Changes: From Text to Semantic Analysis

A rule can retain its ID yet change its matcher. Then the exact same code snippet can be recognized differently because the analyzer understands syntax, types, or data flow better (or wrongly).

### 6.1. Text/Token Matchers

A text/token-based rule may look for markers, method names, or simple patterns. New versions can change:

- Whitespace, comment, or Unicode normalization.
- Handling of string literals and escaped characters.
- Tokenization of new syntax.
- Recognition of imports/static imports or qualified names.

If a rule forbids a marker string in files, text matching may be the right contract. If a rule forbids **actual API calls**, text matching can flag comments/strings or miss aliases/different formatting. Check the property claimed by the rule rather than assuming a newer matcher is always better.

### 6.2. AST/Parser Changes

A new parser may support `record`, pattern matching, switch expressions, text blocks, or newer syntax levels. AST shapes can change: parent/child nodes, expression kinds, or source ranges. This affects:

- Rules matching only an older node type.
- Parent/context constraints.
- Finding locations.
- Autofixes or node-range suppressions.
- Generated sources and syntax recovery when the parser hits errors.

A parser upgrade can legitimately yield more findings because files were previously skipped. Cross-check parser diagnostics and source coverage.

### 6.3. Symbol/Type Resolution Changes

A rule identifying a specific API needs owner, overload, and descriptor. A new version may resolve more accurately:

```java
class AppThread {
    static void sleep(long millis) { }
}

class Worker {
    void pause() throws InterruptedException {
        AppThread.sleep(100);
        Thread.sleep(100);
    }
}
```

A rule forbidding `java.lang.Thread.sleep(long)` should match only the second call by symbol. If the new version starts resolving method owners, findings can change without any source edits. Conversely, a wrong classpath can cause a same-named method to resolve wrongly or become unknown.

### 6.4. CFG and Path Feasibility Changes

Reachability-based rules can change when CFG adds exceptional edges, handles new switches/loops, or improves constant propagation:

```java
static void run() {
    if (false) {
        dangerousOperation();
    }
}
```

A rule forbidding the **presence** of an API may still report; a rule forbidding **reachable calls** may not report. Before concluding a regression, verify whether the rule's contract mentions reachability.

### 6.5. Data-Flow and Taint Propagation Changes

Analyzers can add transfer functions for builders, wrappers, collections, lambdas, fields, or framework callbacks. Example:

```java
static void search(Statement statement, String requestName) throws SQLException {
    StringBuilder sql = new StringBuilder("SELECT id FROM users WHERE name='");
    sql.append(requestName).append("'");
    statement.executeQuery(sql.toString());
}
```

An older version not tracking `StringBuilder` might miss it; the new version can find the taint flow. If the rule mis-models `append` or misunderstands `toString`, it can also produce false positives/negatives. Inspect path evidence and transfer-function support.

### 6.6. Interprocedural, Points-To, and Dynamic Dispatch

Rules can change when call graph/points-to analysis expands:

- New interface implementations added to target sets.
- Dependency injection or proxies modeled.
- Library method summaries updated.
- Reflection/service loaders/plugins resolved differently.
- Context sensitivity increased/decreased.

This affects the number of source-to-sink paths, nullness summaries, and resource ownership. A new finding may be a real previously unmodeled path; a vanished finding may stem from a narrowed target set or reduced budget.

### 6.7. Sanitizer/Source/Sink Model Changes

Security rules depend on API models. For example, the same string can:

- Be treated as a source when read from an HTTP request.
- Pass through helpers/builders.
- Be sanitized for HTML yet remain unsafe for SQL.
- Become a sink when passed to JDBC execution.

A new model can add or remove APIs from source/sink/sanitizer sets. Check model versions and contracts, not just rule IDs. A sanitizer must be judged by **target context**; HTML escaping does not make data safe for SQL.

### 6.8. Distinguishing Semantic Improvements from Regressions

A matcher change is an improvement if:

- New positive fixtures are detected per contract.
- Negative fixtures are not falsely flagged.
- Boundary cases match the oracle.
- Diagnostics/call paths explain the conclusion.
- Completeness does not decrease.

It is a regression if previously committed behavior breaks, negative fixtures start flagging falsely, positive fixtures are missed, locations/paths are wrong, or the tool reports clean when the scan is incomplete.

## 7. A/B Comparison on Identical Code

Do not compare solely by total finding counts. Run both old and new versions on the same snapshot, save raw reports, then normalize and compare layer by layer.

### 7.1. Reproducible A/B Workflow

1. Pin commit, build artifacts, JDK, and dependency lock.
2. Run the old analyzer version with old config; save raw report and diagnostics.
3. Run the new analyzer version on the exact snapshot; keep equivalent config if schema remains compatible.
4. Export effective config and enabled-rule lists for both.
5. Normalize rule IDs using a verified migration map.
6. Deduplicate under the same policy while retaining raw finding references.
7. Compare findings by identity, rule, location, path, severity, and state.
8. Triage samples of new, missing, and changed findings.
9. Run positive/negative regression fixtures.
10. Document conclusions and rollout criteria.

### 7.2. Diff Classification Table

| Diff Group | Meaning | Action Needed |
| --- | --- | --- |
| `UNCHANGED` | Same finding, same semantics | Keep disposition if evidence remains valid |
| `RENAMED` | Rule ID/name changed yet contract equivalent | Map identity and verify migration |
| `NEW` | Finding exists only in new version | Verify rule/default/matcher/path |
| `MISSING` | Finding exists only in old version | Check retired/disabled rule, threshold, scope, and regression |
| `MOVED` | Finding remains yet location/path changed | Compare symbol, AST node, and fingerprint |
| `SEVERITY_CHANGED` | Severity mapping/default changed | Review policy; do not treat as automatic detector change |
| `SPLIT_OR_MERGED` | One old finding became many new ones or vice versa | Review root cause and child paths |
| `UNKNOWN_DIFF` | Insufficient metadata to match | Manual review; do not auto-close |

### 7.3. Compare More Than a Single Number

Record:

- Raw findings by rule/severity.
- Normalized findings after migration map.
- New, missing, moved, split/merged, and unchanged.
- Parser/build errors, unresolved calls, skipped files, and timeouts.
- Positive/negative fixture outcomes.
- Runtime/memory and scan completeness.
- Suppression/baseline match counts.

Total findings dropping can result from real fixes, disabled rules, raised thresholds, reduced scope, or incomplete scans. Decompose before concluding.

### 7.4. Do Not Change Too Many Variables at Once

If upgrading JDK or dependencies alongside the analyzer is unavoidable, run a matrix to isolate causes:

| Run | Analyzer | JDK/Classpath | Config |
| --- | --- | --- | --- |
| A | Old | Old | Old |
| B | New | Old | Old/migrated |
| C | Old | New | Old |
| D | New | New | New |

Run B vs A isolates most analyzer changes; C vs A detects environment drift; D is the final target setup. If the full matrix cannot run, explicitly document unisolated factors and confidence in conclusions.

## 8. Investigating New Findings After an Upgrade

A new finding may be a newly detected true positive, a new false positive, a newly enabled default rule, or a classpath/config error. Follow the evidence.

### 8.1. Check Whether the Rule Was Actually Newly Enabled

- Compare enabled-rule lists and presets.
- Check whether the rule ID has alias/retired mappings.
- Check config files loaded in IDE and CI.
- Check severity/threshold overrides.
- Check whether the rule ran multiple times due to module duplication.

If only activation changed, findings may reflect a new policy rather than matching changes.

### 8.2. Verify the Property of the Finding

For NPE, check receiver nullness at dereference, CFG guards, and assignments. For SQL injection, check source, propagation, context-specific sanitizers, and JDBC sink. For resource leaks, check ownership, close contracts, and exceptional paths.

Do not conclude based on variable names, method names, or a single line detached from the call path.

### 8.3. Reading New Diagnostics in Order

1. Rule ID and rule description.
2. Source/sink location or highlighted AST node.
3. Call path/data-flow path.
4. Path conditions and branch constraints if available.
5. Resolved method/owner/descriptor.
6. Source/sink/sanitizer models and assumptions.
7. Analyzer warnings about unresolved targets or incomplete analysis.

If the new version provides more detailed paths, use that evidence to verify rather than only comparing highlight locations.

### 8.4. When Should It Be Confirmed as a True Positive?

When code and assumptions prove the property is violated, such as untrusted input actually reaching SQL execution without proper parameterization. Mark the finding confirmed and assess deployment risk. Appearing only after an upgrade does not make it less true.

### 8.5. When Should It Be Confirmed as a False Positive?

Only with evidence matching the contract: infeasible path, misidentified symbol/API, source cannot come from an untrusted entry point in scope, context-appropriate sanitizer, or target unreachable per verified deployment. Record rationale and any model gaps.

### 8.6. When Information Is Insufficient

If dependencies are unresolved, reflection targets unknown, framework callbacks unmodeled, or the path solver returns `UNKNOWN`, keep status unknown/incomplete. Do not suppress to clean up reports before having evidence.

## 9. Investigating Old Findings Disappearing After an Upgrade

A finding vanishing from the new report is one of the riskiest scenarios. The bug might be fixed, or the rule might be disabled, scope narrowed, matcher missed it, or scan incomplete.

### 9.1. Check Rules and Scope Before Reading Code

- Was the old rule ID retired or replaced?
- Is the new rule enabled in the current preset?
- Did severity/thresholds filter the finding out of the report?
- Are the file/module still in source roots?
- Did test/generated/vendor exclusions change?
- Do rule execution logs confirm the rule ran on that file?
- Were there parser errors, timeouts, missing dependencies, or unsupported bytecode?

If the rule did not run or the file was skipped, the right status is **no analysis result for that scope**, not resolved finding.

### 9.2. Check Matching and Models

If the rule still ran and the file parsed:

1. Compare AST nodes and resolved methods/types before/after.
2. Check source/sink/sanitizer models.
3. Compare CFG edges, branch feasibility, and exception flows.
4. Check whether data-flow facts/taint paths were truncated.
5. Check interprocedural target sets, summaries, and analysis budgets.

A new matcher can be right when eliminating a false positive, or wrong when dropping a real path. Use known positive fixtures to distinguish.

### 9.3. Do Not Auto-Close Issues When Findings Disappear

To transition to `RESOLVED`, require evidence:

- Code was fixed or the property is no longer violated by an intentional change.
- Replacement rule has an equivalent or verified contract.
- Full scan over relevant scope.
- Positive controls remain detected.
- No new suppression/exclusion hides the finding.
- Related sinks/callers have been checked.

If a rule retired without an equivalent replacement, retain historical issues and move them to a manual review process.

## 10. Baselines, Fingerprints, and Suppressions After Rules Change

Rule migrations often affect how tools identify findings. Relying solely on rule ID + line number can cause baselines to generate floods of new issues or hide old ones.

### 10.1. Fingerprints Can Change Even When Root Cause Does Not

Fingerprints may depend on:

- Rule ID or rule family.
- File path, symbol, method descriptor, and source range.
- Sink/source location.
- Call path or data-flow path.
- AST node kind and normalized code fragment.
- Analyzer-specific hash/version.

After an upgrade, changed parsers/source mappings or rule IDs can yield new fingerprints for the same root cause. Conversely, two distinct findings may collapse if fingerprints are too broad.

### 10.2. Safe Baseline Matching Workflow

1. Preserve original old and new raw reports.
2. Apply a verified migration map for rule identities.
3. Match by stable symbol/path/location context where possible.
4. Classify as `UNCHANGED`, `RENAMED`, `MOVED`, `SPLIT_OR_MERGED`, `NEW`, `MISSING`, or `UNKNOWN_DIFF`.
5. Review low-confidence matches.
6. Retain `old finding ID → new finding ID` links.
7. Update the baseline only after approval.

### 10.3. Do Not Batch-Migrate Suppressions on Rule Splits

If an old rule splits into SQL injection and command injection, old suppressions must not be copied unconditionally to both new rules. An exception meant only for an SQL path could accidentally suppress command execution cases. Map individually by finding, source/sink, and scope.

### 10.4. Suppressions Need Scope, Rationale, and Expiry

Each suppression/waiver should include:

- New rule ID and specific location/issue.
- Evidence-based rationale.
- Owner/reviewer and creation date.
- Bounded scope (module, method, path, or deployment profile).
- Expiry/review date.
- Conditions for removing the suppression.

If rule behavior changed substantially, old suppressions must be re-reviewed. An annotation or pattern suppression may match more broadly after AST/parser changes.

### 10.5. Baselines Are Not Suppressions

Baselines compare current findings against an old snapshot; suppressions instruct the analyzer to ignore or downgrade warnings per policy. Do not use suppressions to clear all old findings just because baseline migration is hard. Keep raw findings auditable to catch regressions.

## 11. Migrating Configurations After an Upgrade

When rule IDs, defaults, or schemas change, perform a controlled migration rather than tweaking config until the pipeline turns green.

### 11.1. Read Migration Guides and Target Schemas

Verify:

- Deprecated, renamed, or removed config keys.
- Defaults for omitted keys.
- Precedence among global, project, module, and command line.
- Rule IDs/aliases and rule pack dependencies.
- Severity names/levels and exit-code mapping.
- Suppression syntax, annotation targets, and baseline formats.
- New options related to parsers, classpath, depth, or timeouts.

If an old config goes unrecognized, the tool may fall back to a default preset while still running successfully. Check warnings and effective configs, not just exit codes.

### 11.2. Migrate by Change Group

| Group | Action Needed |
| --- | --- |
| Rule ID/name | Use sourced migration map; review rename/split/merge/retire |
| Enabled defaults | Declare mandatory rules explicitly; verify enabled-rule list |
| Severity | Maintain project policy via explicit overrides after review |
| Parameters | Map names/types/ranges; check new defaults and validation errors |
| Scope/exclusions | Compare modules, generated/test roots, and entry points |
| Analysis depth | Measure runtime/completeness and verify positive controls |
| Suppressions | Migrate per issue, bound scope and expiry |
| Baseline | Normalize fingerprints, keep old/new ID mappings |

### 11.3. Avoid Hybrid Configs Mixing Two Schemas

A config file containing both old and new keys can cause:

- Tool silently ignoring old keys without errors.
- Old keys overriding new keys by precedence.
- Invalid values falling back to defaults.
- Two rule aliases activating together, causing duplicates.

After migrating, remove retired keys per guidance, validate config using official commands/schemas, and save effective config. Do not keep two sources governing the same policy without good reason.

### 11.4. Version Pinning and Locks

Pin analyzer engines and rule packs independently if the ecosystem supports it. Record versions in build files/lockfiles or tool manifests; avoid dynamic version ranges in production CI. For transitive plugins, record resolved versions rather than only direct declarations.

Version pinning enables reproducibility, yet does not replace security updates. Schedule upgrades, run A/B comparisons, and review release notes periodically.

## 12. Ordered Troubleshooting Workflow

When detecting rule behavior changes after an upgrade, use this checklist to avoid acting at the wrong layer.

### Step 1 — Confirm Reproducibility

- Choose a fixed commit.
- Re-run the exact command and build profile.
- Confirm IDE/CI use the exact versions.
- Save raw logs and reports.

If not reproducible, inspect caches, daemons, workspace state, generated artifacts, and environment variables.

### Step 2 — Verify Loaded Tool/Rule Pack/Config

- Check engine, plugin, and rule pack versions.
- Export effective config.
- Confirm rule ID is enabled and check execution counts.
- Search for warnings about deprecated/unknown config keys.
- Check selected presets and profiles.

### Step 3 — Compare Scope and Dependencies

- Modules/source roots/generated files.
- JDK/source level/bytecode targets.
- Classpath/module path and dependency versions.
- Framework profiles, entry points, and library models.
- Parser errors, unresolved calls, and timeouts.

### Step 4 — Verify Type of Rule Change

Classify as rename, split, merge, retired, default activation, severity/threshold, scope, matcher, or analysis depth. Use migration guides/release notes and rule metadata as evidence.

### Step 5 — Build a Minimal Fixture

Create one positive, one negative, and at least one boundary case demonstrating the property. Run the same fixture on old and new versions. If the change involves interprocedural analysis, include caller/callee; if it involves type resolution, include same-named classes or overloads.

### Step 6 — Check Regressions and False Positives

Evaluate each diff:

- New finding: TP, FP, or unknown?
- Missing finding: real fix, disabled rule, or new FN?
- Moved finding: same root cause or different location/path?
- Severity change: metadata or detector behavior?
- Suppression mismatch: migration error or policy change?

### Step 7 — Migrate and Review

Change configs/baselines/suppressions only after knowing the root cause. Save mappings, rationale, owner, approvals, and rollback plans.

### Step 8 — Roll Out and Observe

Pilot on one module or non-blocking pipeline first; then expand. Monitor findings by rule, FP/FN fixtures, incomplete scans, runtime, baseline matching, and CI failures.

## 7. A/B Comparison on Identical Code

Do not compare solely by total finding counts. Run both old and new versions on the same snapshot, save raw reports, then normalize and compare layer by layer.

### 7.1. Reproducible A/B Workflow

1. Pin commit, build artifacts, JDK, and dependency lock.
2. Run the old analyzer version with old config; save raw report and diagnostics.
3. Run the new analyzer version on the exact snapshot; keep equivalent config if schema remains compatible.
4. Export effective config and enabled-rule lists for both.
5. Normalize rule IDs using a verified migration map.
6. Deduplicate under the same policy while retaining raw finding references.
7. Compare findings by identity, rule, location, path, severity, and state.
8. Triage samples of new, missing, and changed findings.
9. Run positive/negative regression fixtures.
10. Document conclusions and rollout criteria.

### 7.2. Diff Classification Table

| Diff Group | Meaning | Action Needed |
| --- | --- | --- |
| `UNCHANGED` | Same finding, same semantics | Keep disposition if evidence remains valid |
| `RENAMED` | Rule ID/name changed yet contract equivalent | Map identity and verify migration |
| `NEW` | Finding exists only in new version | Verify rule/default/matcher/path |
| `MISSING` | Finding exists only in old version | Check retired/disabled rule, threshold, scope, and regression |
| `MOVED` | Finding remains yet location/path changed | Compare symbol, AST node, and fingerprint |
| `SEVERITY_CHANGED` | Severity mapping/default changed | Review policy; do not treat as automatic detector change |
| `SPLIT_OR_MERGED` | One old finding became many new ones or vice versa | Review root cause and child paths |
| `UNKNOWN_DIFF` | Insufficient metadata to match | Manual review; do not auto-close |

### 7.3. Compare More Than a Single Number

Record:

- Raw findings by rule/severity.
- Normalized findings after migration map.
- New, missing, moved, split/merged, and unchanged.
- Parser/build errors, unresolved calls, skipped files, and timeouts.
- Positive/negative fixture outcomes.
- Runtime/memory and scan completeness.
- Suppression/baseline match counts.

Total findings dropping can result from real fixes, disabled rules, raised thresholds, reduced scope, or incomplete scans. Decompose before concluding.

### 7.4. Do Not Change Too Many Variables at Once

If upgrading JDK or dependencies alongside the analyzer is unavoidable, run a matrix to isolate causes:

| Run | Analyzer | JDK/Classpath | Config |
| --- | --- | --- | --- |
| A | Old | Old | Old |
| B | New | Old | Old/migrated |
| C | Old | New | Old |
| D | New | New | New |

Run B vs A isolates most analyzer changes; C vs A detects environment drift; D is the final target setup. If the full matrix cannot run, explicitly document unisolated factors and confidence in conclusions.

## 8. Investigating New Findings After an Upgrade

A new finding may be a newly detected true positive, a new false positive, a newly enabled default rule, or a classpath/config error. Follow the evidence.

### 8.1. Check Whether the Rule Was Actually Newly Enabled

- Compare enabled-rule lists and presets.
- Check whether the rule ID has alias/retired mappings.
- Check config files loaded in IDE and CI.
- Check severity/threshold overrides.
- Check whether the rule ran multiple times due to module duplication.

If only activation changed, findings may reflect a new policy rather than matching changes.

### 8.2. Verify the Property of the Finding

For NPE, check receiver nullness at dereference, CFG guards, and assignments. For SQL injection, check source, propagation, context-specific sanitizers, and JDBC sink. For resource leaks, check ownership, close contracts, and exceptional paths.

Do not conclude based on variable names, method names, or a single line detached from the call path.

### 8.3. Reading New Diagnostics in Order

1. Rule ID and rule description.
2. Source/sink location or highlighted AST node.
3. Call path/data-flow path.
4. Path conditions and branch constraints if available.
5. Resolved method/owner/descriptor.
6. Source/sink/sanitizer models and assumptions.
7. Analyzer warnings about unresolved targets or incomplete analysis.

If the new version provides more detailed paths, use that evidence to verify rather than only comparing highlight locations.

### 8.4. When Should It Be Confirmed as a True Positive?

When code and assumptions prove the property is violated, such as untrusted input actually reaching SQL execution without proper parameterization. Mark the finding confirmed and assess deployment risk. Appearing only after an upgrade does not make it less true.

### 8.5. When Should It Be Confirmed as a False Positive?

Only with evidence matching the contract: infeasible path, misidentified symbol/API, source cannot come from an untrusted entry point in scope, context-appropriate sanitizer, or target unreachable per verified deployment. Record rationale and any model gaps.

### 8.6. When Information Is Insufficient

If dependencies are unresolved, reflection targets unknown, framework callbacks unmodeled, or the path solver returns `UNKNOWN`, keep status unknown/incomplete. Do not suppress to clean up reports before having evidence.
## 13. Three Real-World Scenarios and How to Isolate Them

### 13.1. Rule ID Changed, Finding Count Roughly Unchanged

A project upgrades its rule pack. The dashboard shows 120 new findings and 120 old findings gone. Locations, methods, and messages look very similar.

**Investigation:**

1. Read release notes and rule catalog.
2. Determine whether the old ID has an alias/new ID.
3. Compare rule contract, severity, source/sink, and matcher.
4. Run a set of old fixtures to verify behavior.
5. Build a one-to-one migration map only when semantics are equivalent.
6. Match old/new findings by stable symbol/path, keeping historical links.

**Likely conclusion:** pure rename. In that case migrate baselines/suppressions rather than creating 120 new action items. However, if the new rule changed properties or scope, review instead of auto-mapping.

### 13.2. SQL Injection Findings Increase After Model Adds `StringBuilder` Support

Before the upgrade, the tool did not track `StringBuilder.append`; after the upgrade, many new source-to-sink paths appear.

```java
static void find(Statement statement, String requestName) throws SQLException {
    StringBuilder sql = new StringBuilder("SELECT id FROM users WHERE name='");
    sql.append(requestName).append("'");
    statement.executeQuery(sql.toString());
}
```

**Investigation:**

- Confirm `requestName` is marked as an untrusted source.
- Check whether the taint path flows through `append` and `toString`.
- Confirm the sink is a resolved JDBC execution method.
- Check for placeholders/parameter binding or context-appropriate sanitizers.
- Run a positive fixture with `StringBuilder` and a negative fixture with a parameterized query.

**Likely conclusion:** semantic coverage expanded and new findings are true positives. This is an improvement if positive/negative fixtures behave properly, not a regression merely because warning counts rose.

### 13.3. Finding Vanishes After Upgrade While Scan Reports Fewer Modules

Before the upgrade, 18 modules were scanned; after the upgrade the report shows only 14 modules. An old security finding disappeared.

**Investigation:**

- Compare module lists, build profiles, and source roots.
- Check whether an old config key was renamed, causing module includes to stop loading.
- Check build plugin execution in each module.
- Confirm rule execution counts and file coverage.
- Re-run on missing modules with proper config.

**Likely conclusion:** configuration migration shrunk scope. The finding is not resolved; the new scan is incomplete relative to expected scope.

### 13.4. IDE and CI Use Two Different Rule Packs

The IDE displays a new rule ID while CI still uses the old ID. A developer dismisses the finding in the IDE, yet the PR still fails in CI.

**Investigation:**

- Check plugin/engine/rule pack versions in the IDE.
- Check resolved dependencies and config in CI.
- Check profiles, JDK, and caches.
- Compare effective configs, suppression stores, and baseline versions.
- Align versions via a shared tool manifest if supported by the ecosystem.

Do not ask developers to create new suppressions until both environments share the same rule semantics and policy.

### 13.5. Quick Decision Table

| Observed Evidence | Tentative Conclusion | Next Step |
| --- | --- | --- |
| Old ID gone, new ID appears on same path | Likely rename | Verify contract/migration map |
| New finding in old code, rule newly enabled | Default/preset changed | Review policy and enabled list |
| New finding has longer path, new propagator | Semantic coverage changed | Inspect taint/summary models and fixtures |
| Missing finding alongside skipped module | Scope/build regression | Fix config/build and re-scan |
| Finding gone and positive fixture also lost | Risk of FN regression | Block rollout, file analyzer issue |
| Severity changed while finding/path unchanged | Metadata/policy change | Review CI gate and severity mapping |
| Old suppression stops matching after rename | Migration gap | Map per finding, do not blanket suppress |

## 14. Rolling Out a New Rule Pack Safely

An upgrade should pass through an evaluation phase before becoming a repository-wide merge blocker.

### 14.1. Pre-Upgrade Preparation

- Pin current analyzer and rule pack versions.
- Save raw report, effective config, baseline, and suppression inventory.
- Run key positive/negative/boundary fixtures.
- Record scan completeness, runtime, and current gate outcomes.
- Identify owners responsible for migration and rollback.

### 14.2. Trial Run in Observation Mode

Run the new version on a branch or non-blocking CI job. Collect:

- New/missing/moved findings by rule.
- Rule activation/default/severity changes.
- False-positive/unknown samples.
- Positive controls and regression fixtures.
- Runtime, memory, timeouts, and scan completeness.
- Baseline/suppression migration mismatches.

Proceed to the next stage only once major changes have dispositions.

### 14.3. Migration Approval

Migration review should involve:

| Person/Group | Responsibility |
| --- | --- |
| Rule/analyzer owner | Verify rule semantics, release notes, and migration map |
| Security/code quality reviewer | Verify TP/FP, severity, and risk |
| Build/DevEx owner | Verify JDK, classpath, build/CI integration |
| Module owner | Verify entry points, framework context, and ownership |
| Baseline maintainer | Review fingerprints, suppressions, and historical links |

Not every organization needs five separate roles; what matters is that these responsibilities are performed and recorded.

### 14.4. Rollout by Rule/Module Group

- Start with rules having stable contracts and strong fixtures.
- Expand to security rules with new models/taint paths after review.
- Monitor modules with specialized parsers or dependencies separately.
- Enable gates only after scan completeness and positive controls pass.
- Keep scheduled/release full scans running while PR gates roll out.

### 14.5. Conditional Rollback

If the new version drops positive fixtures, creates mass false findings, causes incomplete scans, or destabilizes CI:

1. Stop rolling out the new rule pack in the affected scope.
2. Preserve raw reports and diagnostics from both versions.
3. Re-pin the old version or disable only the identified changed parts per policy.
4. Do not delete new findings; store them for later review.
5. Create a regression reproduction and report to maintainers/vendors.
6. Retry only when a fix/migration guide and proof fixture exist.

Rollback restores control; it does not prove the new version is wrong in every case. If the new version detected real bugs, keep those findings in the risk/backlog even when temporarily reverting the analyzer.

### 14.6. Upgrade Completion Criteria

An upgrade can be considered complete when:

- Engine/rule pack/config versions are pinned and recorded.
- Rule renames/splits/merges/retirements have migration dispositions.
- Default activations, severities, thresholds, and scope are reviewed.
- Positive/negative/boundary fixtures pass under the new contract.
- Baseline/suppression links are migrated or manually reviewed.
- CI/IDE/build use consistent configuration within committed scope.
- No critical scan gaps/unknowns are hidden.
- Owners know how to handle new findings and how to roll back.
## 15. Self-Check Exercises: Investigating Rule Changes After Upgrades

For each scenario, identify the **cause group**, **evidence to collect**, **fixtures/checks to run**, and **next decision**. Do not conclude solely from finding counts.

### Exercise 1 — Rule ID Changed, Finding Unchanged

After an upgrade, 80 old findings vanish and 80 new findings appear at the same methods/sinks. Can all of them be auto-mapped? What must be verified?

### Exercise 2 — Default Activation

Finding counts double while raw code and rule IDs stay unchanged. Release notes say the new preset enables additional security rules. Is this a semantic matching regression or a policy/config change? Which evidence must be preserved?

### Exercise 3 — Severity Changed

Findings keep their locations and paths, yet severity increases from Medium to High. Do precision/recall change automatically? Which policies may be affected?

### Exercise 4 — New AST Parser

A file using `record`/pattern matching was previously skipped by the parser; after the upgrade it has findings. Should those findings be treated as false positives just because they appeared after upgrading? What must be checked?

### Exercise 5 — Same-Named API

A rule forbids `java.lang.Thread.sleep`, yet the new version also flags `AppThread.sleep`. Which information must be checked to confirm a symbol resolution regression?

### Exercise 6 — Taint Through `StringBuilder`

The SQL injection rule previously missed input concatenated via `StringBuilder`; the new version flags it. Give a positive fixture, negative fixture, and path evidence to inspect.

### Exercise 7 — Finding Vanished

An old SQL injection finding is gone after an upgrade. Rule execution logs show the rule stayed enabled, yet the module containing the file was skipped due to unsupported source level. Can the issue be closed?

### Exercise 8 — Classpath Drift

IDE and CI use the same analyzer version yet produce different reports. CI failed to resolve a JAR that the IDE has. Why does this affect matching? What should be compared?

### Exercise 9 — Rule Split

An old `INJECTION` rule was replaced by `SQL_TAINT` and `CMD_TAINT`. An old suppression applied to a method calling `Runtime.exec`. Can the suppression be copied to both new rules?

### Exercise 10 — Rule Merge

Two resource leak rules were merged. The baseline creates duplicate findings. What must be normalized before deduplicating?

### Exercise 11 — Threshold Raised

Findings drop 60% after an upgrade; default threshold rose from 0.6 to 0.85. Can we conclude precision increased? What must be measured to know recall?

### Exercise 12 — Severity Gate

Finding counts do not change, yet CI starts failing because default severity changed from Warning to Error. Is this a detector change or a gate/policy change? How should it be handled?

### Exercise 13 — Suppression Mismatch

Old annotation suppressions stop applying after an AST upgrade. Should you add a package-wide wildcard suppression to turn CI green? What are the risks?

### Exercise 14 — Positive Fixture Lost

After an upgrade, a positive SQL injection fixture has no finding while the rule stays enabled and the scan completes. How should this be classified and what must happen before rollout?

### Exercise 15 — Negative Fixture Starts Flagging

A negative fixture using `PreparedStatement` parameter binding starts getting flagged for SQL injection. Which model/matcher causes must be checked?

### Exercise 16 — Fingerprint Changed

A finding has the same rule semantics and sink, yet line number, AST node range, and fingerprint changed. Should it be treated as a new issue? What should baseline matching rely on?

### Exercise 17 — IDE/CI Version Drift

IDE upgraded the rule pack while CI has not. A developer dismisses a finding in the IDE, yet CI still fails. How do you synchronize and handle existing suppressions?

### Exercise 18 — Retired Config Key

The tool still runs successfully yet logs report an unrecognized config key; many rules revert to defaults. Why is exit code 0 insufficient? What needs checking?

### Exercise 19 — Rollback

A new rule pack loses some positive controls and creates many false positives. Can you roll back immediately and delete the new findings? Which data must be retained?

### Exercise 20 — Upgrade Plan

Write a minimal checklist to upgrade an analyzer/rule pack on a Java monorepo with multiple modules, generated code, framework callbacks, and bytecode analysis. State criteria for enabling the gate.

<details>
<summary>Answers and Explanations</summary>

1. Not yet. It may be a rename, yet release notes/migration map, contract, severity, source/sink, path, and fixtures are needed. Map one-to-one only when semantics match; retain old/new finding links.
2. This is a **policy/config change** due to default/preset activation. Save release notes, enabled-rule lists, effective config, and finding counts per rule; then triage newly enabled rules.
3. Precision/recall do not change automatically because only severity metadata changed; if thresholds/gating changed, the predicted positive set may change. CI exit policies, dashboards, and priorities are affected.
4. No. Expanded parser coverage can uncover previously unanalyzed code. Inspect AST nodes, symbols/types, positive/negative fixtures, and diagnostics; mark FP only with evidence.
5. Inspect resolved owner, method descriptor, imports, classpath, and symbol binding. The rule should match only `java.lang.Thread.sleep`; add a fixture with a same-named class and verify resolved symbols.
6. Positive: HTTP input through `StringBuilder` to `Statement.executeQuery`. Negative: fixed query template and parameter binding on the same `PreparedStatement`. Inspect source, `append`/`toString` propagation, sink symbol, and path conditions.
7. No. The module was skipped so results are **INCOMPLETE**; keep the issue, add parser/source-level support, and re-scan.
8. Classpath governs type resolution, overloads, interface targets, and library models. Compare resolved dependencies/checksums, JDK, build profiles, source roots, and effective configs.
9. No. Rule splits require mapping per finding/property. A suppression for `Runtime.exec` must not be widened to SQL; keep scope, rationale, and expiry.
10. Normalize old/new rule IDs, root cause, resource identity, ownership contract, source location/path, and counting unit; preserve raw child findings to verify each resource.
11. No. Raising thresholds can cut findings by dropping low-confidence candidates; precision may or may not rise, while recall may drop. Run labeled fixtures/benchmarks at both thresholds and compute TP/FP/FN.
12. This is a **gate/policy change** if findings/paths stay unchanged. Review severity mapping and exit-code policy; make explicit override decisions rather than disabling the detector just for a green build.
13. No. Wildcards can suppress new findings or other rules. Determine the new annotation target/syntax, migrate per specific issue, keep owner/rationale/expiry, and run positive controls.
14. Risk of **false negative/regression**. Halt rollout, preserve reports, reproduce the fixture, compare matcher/model/CFG/taint paths, check release notes, and notify maintainers; do not update the baseline as if fixed.
15. Check `PreparedStatement` object identity, SQL template, setter, and execute sharing the same statement; check source/sink models, parameter binding semantics, and alias/points-to. Negative fixtures must be kept as regression tests.
16. Not automatically. Match by stable symbol/method descriptor, sink/source, call path/root cause, and migration map; location is only one signal. Review low-confidence matches and preserve history.
17. Synchronize engine/rule pack/config manifests, JDK, and classpath. Use identical rule IDs/effective configs; migrate suppressions per issue and do not treat IDE dismissals as FP without triage.
18. Exit code 0 only tells you the process finished successfully, not that the config was understood. Check unknown/deprecated key warnings, effective config, enabled-rule lists, defaults, and scan completeness.
19. You can roll back per policy to restore stability, yet do not delete new findings. Save raw reports, logs, manifests, config diffs, fixture results, and migration maps; triage new findings to keep true positives in the backlog.
20. Pin versions; freeze revision/JDK/build/classpath; save effective config and raw baseline; read migration guides; check rule renames/splits/merges/defaults/severities/scope; run A/B; verify parsers/models/CFG/data flow; run positive/negative/boundary fixtures; migrate suppressions/baselines with approval; run non-blocking pilot; enable gate once completeness, positive controls, diagnostics, and policy criteria pass.

</details>

## 16. Summary: Upgrades Must Preserve Rule Meaning

After an analyzer upgrade, rule IDs, display names, defaults, severities, thresholds, scope, AST/type matching, CFG, data-flow models, and baseline fingerprints can all change. Those changes may be pure renames, expanded semantic coverage, bug fixes, policy changes, or regressions. **You cannot distinguish them solely by total finding counts.**

Hold source revision and build inputs constant, save effective configuration, verify rule execution and scan completeness, and run an A/B comparison between versions. Normalize old/new rule identities using a sourced migration map; classify findings into unchanged, renamed, new, missing, moved, split/merged, and unknown. Use positive/negative/boundary fixtures to verify matching semantics, especially when changes affect symbol resolution, reachability, taint propagation, or framework models.

Baselines and suppressions require controlled migration. Do not automatically close vanished findings, do not batch-copy suppressions when rules split, and do not treat unknown/incomplete as clean. If a new rule detects real bugs, keep issues in the backlog even if a temporary rollback is needed. If an old rule is retired, verify that any replacement covers the same property and scope before archiving.

A safe upgrade has version pinning, provenance, regression fixtures, owners, approvals, phased rollout, and a rollback plan. Enable gates only after configs/effective rule sets are clear, positive controls still trigger, negative fixtures do not falsely trigger, scope is complete, and new findings can be triaged. **The goal is not keeping warning counts constant; the goal is upholding each rule's detection commitment across every upgrade.**
