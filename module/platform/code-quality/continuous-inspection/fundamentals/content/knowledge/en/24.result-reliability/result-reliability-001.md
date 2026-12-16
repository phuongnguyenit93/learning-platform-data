# Defining Conditions for Two Analyses to Be Comparable

Code quality inspection results are only meaningful when readers understand which code, within what scope, and by what method they were produced. When a dashboard shows coverage increasing, duplication decreasing, or issue counts changing, the team needs to know whether that change comes from the source code or because the tool, rules, baseline, input reports, or analysis scope changed. If two analyses use different conditions yet are placed side by side as the same measurement, the team may draw wrong conclusions about quality.

To compare two analyses, you must first determine the question to be answered. If you want to verify scanner stability, re-analyze the same commit with the same configuration and input data. If you want to evaluate the impact of a PR, compare different commits using the same method and the same metric definitions. If you want to observe long-term trends, you need to keep the baseline, scope, rule profile, and calculation method stable, or clearly record any methodological changes.

A result can be compared at the level of **exact reproducibility**, **equivalent comparability**, or **trend reference only**. The comparison level must be stated explicitly rather than assuming every number on the dashboard is equivalent.

## Distinguishing Repeatability, Reproducibility, and Comparability

These three concepts are related but not synonymous:

- **Repeatability:** Does re-running the analysis by the same team, in the same environment, and under the same conditions produce consistent results?
- **Reproducibility:** Can another person or environment recreate the results when using the same revision, configuration, tool versions, and input data?
- **Comparability:** Do two results share the same measurement semantics to compare differences or trends?

For example, the same commit is scanned twice with the same scanner, but the second run downloads a different dependency because versions were not locked. The two runs no longer share the same input conditions, so they cannot be used to conclude that the scanner lacks stability. Another case: two different commits are scanned with the same scanner version, the same profile, and the same scope; they can be compared to evaluate the impact of code changes, even though the results do not need to be identical.

| Goal | Core condition | Conclusion that can be drawn |
|---|---|---|
| Check repeatability | Same commit, configuration, tools, environment, and input data | Stability level across runs |
| Reproduce results | Provide complete provenance and required inputs in another environment | Ability to recreate results or explain discrepancies |
| Compare two commits | Equivalent measurement method, scope, baseline, and metric definitions | Quality changes associated with the revision |
| Compare long-term trends | Stable measurement rules across periods or recorded methodological break points | Trends over time with explicitly stated limitations |

A single successful run should not be used as the sole evidence of repeatability. Controlled re-runs and comparisons of appropriate outputs are needed, while distinguishing code-driven differences from environment-driven differences.

## Defining the Question and Comparison Scope Upfront

Before placing two reports side by side, write down the exact question to be answered. The question determines which conditions must match and which factors are allowed to vary.

Common questions include:

- Does the scanner produce stable results when re-running the same commit?
- Does the new PR increase or decrease new code coverage?
- Does a refactoring reduce duplication in the modified module?
- Does upgrading the analyzer version detect additional issues or only change how metrics are measured?
- Are the quality gates of two branches using the same policy?
- How has the repository's quality status changed this quarter compared to last quarter?

Next, specify:

1. The subject being compared: repository, project, module, branch, PR, or the entire system.
2. The two specific revisions or two analysis runs.
3. The metrics to compare and the definition of each metric.
4. The conditions that must remain unchanged.
5. Which differences are acceptable and need to be noted.
6. The permitted level of conclusion: exact, equivalent, or reference-only.

If the question is not defined, the scope is often chosen based on whatever dashboard happens to be available. This easily leads to comparing repository-wide issue counts with new-code issue counts, or comparing coverage across two different sets of files.

## Conditions to Keep Stable

Not every attribute has to be identical in every comparison. However, factors that directly affect metric semantics must be identical or normalized, explained, and marked.

### 1. Repository and Revision

Each report must identify the repository/project and the full commit SHA of the code actually analyzed. A branch name is not enough because a branch can be rebased, force-pushed, or updated by new commits.

For PR analysis, the relevant revisions should be recorded:

- Head commit of the source branch.
- Base commit of the target branch.
- Merge base used to determine the changed portion.
- Synthetic merge commit if CI analyzes the merged branch result.
- Analyzed revision actually read by the scanner.

If analysis A uses the head commit while analysis B uses the synthetic merge commit, it must be understood that the two results represent two different code states. They should not be compared directly without noting this difference.

### 2. Source and Module Scope

Two analyses must cover the same set of repositories, modules, directories, languages, and file types if an overall comparison is intended. Record:

- List of analyzed modules.
- Included and excluded files.
- Rules for identifying source, test, and generated code.
- Whether build output, vendor, or dependency directories are scanned.
- Which languages are recognized and which are unsupported.
- Any modules skipped due to build failure or missing metadata.

If run A analyzes 12 modules but run B only analyzes 10 modules, a drop in issue count may simply be due to a narrowed scope. The report must be marked as partial or scope changed, and not treated as a quality improvement.

### 3. Baseline and New Code Definition

The baseline defines the reference point used to distinguish new code from old code. Two analyses must use the same baseline definition when comparing new code metrics.

Record:

- Target branch or baseline reference.
- Merge base or revision used for comparison.
- New code definition: by date, version, branch, or change range.
- When and why the baseline was updated.
- SCM/blame configuration needed to assign issues.

If the baseline changes between two runs, new issue counts or new code coverage can change even when the source code has not changed. In that case, you must re-analyze against the old/new baseline or mark a break point in the data series.

### 4. Tools, Versions, and Plugins

Versions of the scanner, analyzer, server, language plugins, and supporting components can affect rules, parsers, fingerprinting algorithms, and metrics. A new version may fix false positives, add rules, or change calculations.

Record:

- Scanner name and version.
- Server or analysis service version.
- Language plugin/analyzer versions.
- Parser/compiler integration version.
- API or report schema version.
- Report converter tool version, if applicable.

Do not compare issue counts between two analyzer versions as if the methodology were unchanged. If an upgrade is needed, run the old and new versions in parallel on the same commit to measure the impact before joining new results into a trend dashboard.

### 5. Quality Profile and Rule Set

The quality profile determines which rules are enabled, their priority levels, and sometimes rule parameters. Two reports can only compare finding counts under the same taxonomy if the profiles are equivalent.

Record:

- Profile ID and version or configuration revision.
- Enabled rule IDs.
- Rules added, disabled, or with modified parameters.
- Severity mapping.
- Custom rules and related plugins.
- Exceptions, suppressions, and false-positive statuses.

If the profile changes, finding counts may increase due to newly enabled rules or decrease due to disabled rules. That is a change in analysis policy, not necessarily a change in code quality.

### 6. Quality Gate and Metric Thresholds

A quality gate is a policy for evaluating results, not source data. When comparing pass/fail status, keep the same gate, conditions, thresholds, and missing-data handling.

For example, gate A requires at least 80% new code coverage, whereas gate B requires 85%. A PR passing gate A but failing gate B does not mean code quality degraded; the policy changed.

Record the gate ID/version, thresholds, metric scope, mandatory conditions, and handling for pending/error/N/A states.

### 7. Build, Compiler, and Dependencies

Some analyzers require bytecode, a compile database, symbol resolution, or a dependency graph. If the build changes, analysis results may differ even when the source code is unchanged.

Record:

- Build tool and version.
- Compiler/runtime and target language level.
- Build flags, profiles, and build tags.
- Dependency lockfile or resolved dependency graph.
- Compile output and classpath/compile database.
- Build status of each module.
- How generated source and code transformations are handled.

If dependencies are not locked, two runs on the same commit may resolve different versions. In that case, save the lockfile or resolved dependency snapshot to know the actual inputs.

### 8. Test and Coverage Inputs

Coverage is a metric that depends on test execution and input reports. To compare coverage, ensure:

- The same test suite or semantically equivalent test set.
- The same test configuration, profile, and execution conditions.
- The same coverage tool and version.
- The same definition of line, branch, or condition coverage.
- The report is generated from the exact commit and matching bytecode/source.
- Accurate source path mapping.
- No stale report is unintentionally reused.
- The report is complete, valid, and not missing modules.

If a run fails to produce a report, do not treat coverage as 0 or automatically convert it to N/A. The status must be missing/error per convention, because no measurement exists to compare.

### 9. Execution Environment

The environment can affect builds, tests, and scanners. Factors to record depending on impact level include:

- Runner operating system and architecture.
- JDK, Node, Python, .NET SDK, or runtime.
- Locale, timezone, and encoding.
- Non-sensitive configuration variables.
- Container image and digest.
- Proxy, certificate, and connection configuration.
- Resource limits, timeouts, and concurrency.
- External services or time-dependent test fixtures.

It is not necessary to force all environments to be identical if the analysis does not depend on them. However, factors that can affect results must be recorded, while avoiding storing secrets in manifests.

### 10. Completion Status and Data Quality

Two reports can only have their metrics compared if both analyses completed across the required scope and input data is valid. Before comparing, check:

- Did the scanner complete or error out?
- Were any modules skipped?
- Are the reports complete and readable?
- Are there warnings about missing SCM history or bytecode?
- Were there analysis limits or timeouts?
- Was stale data re-imported?
- Did any exceptions alter the scope or results?

A partial analysis should not be placed alongside a complete analysis without warning. If a partial result must be used for investigation, mark it clearly and restrict the conclusions.

## Comparison Condition Matrix

The table below helps teams determine which conditions must match and which can vary depending on the goal.

| Condition | Same commit to check stability | Different commits to compare changes | Long-term trends |
|---|---|---|---|
| Repository/project | Keep identical | Keep same subject | Keep identical or clearly note structural changes |
| Commit SHA | Must be identical | Allowed to differ; must record in full | Varies over time |
| Scope/module | Must be identical | Keep equivalent or normalize | Keep stable, record changes |
| Baseline/new code | Keep identical | Same definition | Same definition or mark break points |
| Scanner/analyzer version | Keep identical | Should keep identical | Record versions and evaluate upon upgrade |
| Rule/profile | Keep identical | Keep identical | Keep stable or run side-by-side comparison when changed |
| Quality gate | Keep identical if comparing pass/fail | Keep identical if comparing pass/fail | Record threshold change history |
| Build/compiler/dependencies | Keep identical or lock inputs | Keep equivalent | Record versions and changes |
| Test/coverage method | Keep identical | Keep identical | Keep definitions and report provenance |
| Environment | Fix affecting factors | Normalize affecting factors | Record impactful changes |
| Completion/scope status | Both must be complete | Both must be complete | Exclude or mark partial/error |

This matrix is a decision-making framework, not a requirement that every field be strictly identical. What matters is knowing which variables affect the measurement and disclosing differences before interpreting results.

## Three Conclusion Levels When Comparing

To avoid over-concluding, each pair of analysis runs can be labeled with a comparability level.

### Level A — Directly Reproducible

Two analyses use the same commit, scope, tool versions, profile, baseline, build inputs, reports, and affecting environment. If results differ, the team has grounds to investigate non-determinism, service state, or unstable data.

This level is suitable for verifying whether the scanner produces repeatable results or confirming that a pipeline bug has been fixed.

### Level B — Equivalently Comparable

Two analyses use different commits, but the measurement method, scope, profile, baseline rules, metric definitions, and data sources are equivalent. This level is commonly used to evaluate PR impact or quality trends across versions.

Conclusions should be tied to the changed code and corresponding metrics. If the repository adds modules or changes architecture, normalize by scope or compare at the module level.

### Level C — Trend Reference Only

One or more measurement factors have changed, such as scanner version, profile, scope, or metric calculation. The data can be used to raise questions or observe general trends, but the entire delta should not be attributed to code quality.

If methodological changes are significant, create a time-series break point and establish a new baseline. Two tool versions can be run in parallel on the same commit to estimate the difference attributable to the tool.

| Level | Condition | Presentation |
|---|---|---|
| A — Reproducible | Same revision and analysis conditions | Compare results directly across runs |
| B — Comparable | Different revisions but equivalent method and scope | Compare metric and finding changes by commit |
| C — Trend only | Unnormalized methodological/scope differences exist | Note limitations; do not attribute full delta to code |

## Defining Metrics Before Comparing

Even with the same metric name, two systems may calculate it differently. Explicitly document the formula, numerator, denominator, unit, scope, and handling for missing data.

### Coverage

Coverage may be line coverage, branch coverage, condition coverage, or another metric. A figure of 82% is insufficient without knowing which coverage type it is and which file scope it covers.

For example:

- Run A: 820 covered lines out of 1,000 executable lines.
- Run B: 850 covered lines out of 1,000 executable lines.

If the definition and scope are identical, coverage increased from 82% to 85%, an increase of **3 percentage points**. Do not phrase it as a 3% increase if you mean the absolute difference on the percentage scale.

If Run B excludes generated code from the denominator while Run A does not, the two values are not equivalent even though both reports say "line coverage".

### Duplication

Duplication may be measured by duplicated lines, duplicated blocks, token thresholds, or density. Record:

- Rules for identifying duplicate blocks.
- Minimum number of lines or tokens.
- File types considered.
- Exclusions for generated code, tests, or configuration files.
- Denominator used to calculate density.

Do not compare duplication ratios if one run scans test code as well and the other scans only production code.

### Complexity

Complexity may be Cyclomatic Complexity, Cognitive Complexity, branch count, count of functions exceeding a threshold, or complexity distribution per module. Specify the metric and aggregation method.

For example, the average complexity across all functions may decrease simply because many simple functions were added, while the most critical function remains complex. When evaluating, examine the distribution, count of functions exceeding thresholds, and hotspots, not just a single average value.

### Issue Count and Severity

Issue counts can change because rules are added/disabled, fingerprints are updated, severity mappings change, or the analysis scope differs. When comparing, keep the taxonomy and counting rules consistent. Separate:

- Newly detected issues.
- Open issues seen again.
- Resolved and verified issues.
- Reopened issues.
- Issues excluded from scope or lacking sufficient data to evaluate.

Do not treat a report's finding count as the number of independent debt items if multiple findings share the same root cause or overlap across tools.

### Remediation Effort and Technical Debt

Tool-estimated effort can change when rules, analyzer versions, or estimation models change. If comparing debt effort is necessary, maintain the same calculation method or run a side-by-side comparison of both versions on the same issue set. Do not interpret estimated effort as actual time spent.

## Controlling Baseline and New Code

New code is commonly used to enforce quality gates on recent changes. However, new code metrics are only comparable if the baseline is defined consistently.

Common baseline types:

- **Reference branch:** compares against a reference branch such as main.
- **Previous version:** compares against a prior release version.
- **Date-based:** considers code added or modified after a specific timestamp.
- **PR diff:** considers only changes within the pull request relative to the merge base.

Each approach answers a different question. Do not compare new code coverage based on PR diff with new code coverage based on a date cutoff without clearly noting the difference.

### When the Baseline Needs to Change

The baseline may be updated when starting a new release, changing branching strategies, or migrating a legacy project to new code rules. When changing:

1. Record the old baseline and the new baseline.
2. Record the reason, approver, and effective time.
3. Identify which metrics and findings are affected.
4. If possible, re-run analysis on the same commit under both baselines.
5. Mark the break point on the dashboard.
6. Do not delete issue history or treat changing the baseline as debt remediation.

If the old baseline cannot be re-run, explicitly state that the data series before and after are not fully equivalent.

## Handling Changes in Tool Version or Rule Profile

Upgrading analyzers is necessary to receive patches, support new languages, and improve accuracy. However, a new version can alter parsers, rules, severities, fingerprints, or metrics. Updating directly and comparing numbers as if nothing changed can cause dashboards to display artificial fluctuations.

### Running in Parallel to Measure Impact

One controlled approach is running the old and new versions on the same commit, same scope, and same input reports. Then classify:

- Findings present only in the old version.
- Findings present only in the new version.
- Findings present in both but with changed severity.
- Findings with the same meaning but changed fingerprint.
- Metrics changed due to algorithm or counting rules.
- Modules/files newly supported or dropped.

Comparison results tell the team which portion of the change comes from the analyzer. A transition period can be used to review new findings before enforcing them in the gate.

### Rule Profile Changes

When adding or disabling rules, save the profile revision and the list of changed rules. If code quality must be compared over time, run both the old and new profiles on the same revision to estimate the impact. Avoid changing the profile and baseline simultaneously unless necessary, as it makes it hard to determine which factor caused the delta.

### Metric Series Break Points

If a new method makes metrics non-equivalent, mark the date/analysis run where the method changed. Dashboards can display two phases with change annotations rather than connecting a misleading continuous trend line.

## Checking Input Data Before Comparing

Input reports are part of the measurement. Before comparing, verify:

- The build succeeded and produced the correct bytecode/compile database.
- The test suite ran with the expected scope.
- Coverage reports were generated from the commit being analyzed.
- Reports match the supported schema and version.
- Source path mappings match the checkout.
- The dependency graph/lockfile corresponds to the revision.
- SCM history is sufficient to determine blame and merge base if needed.
- No stale artifacts from the workspace or cache were unintentionally reused.
- No modules were skipped or timed out without being flagged.

If one analysis lacks a coverage report, coverage cannot be compared against a complete run. If the scanner cannot read bytecode, issue counts may be incomplete. If a report is reused from a previous commit, metrics may not reflect current code.

### Report Provenance

Each report should store metadata about its origin:

| Field | Meaning |
|---|---|
| Report type | Test, coverage, dependency, scanner result, or build metadata |
| Source revision | Commit SHA that generated the report |
| Generator/tool version | Version of the tool that generated the report |
| Input scope | Modules, files, or test suites measured |
| Created at | Timestamp when the report was generated |
| Artifact ID/checksum | Identifier and integrity check if needed |
| Status | Complete, partial, missing, invalid |

Provenance helps determine whether a report belongs to the exact analysis run. The mere existence of a report file does not prove it is valid or generated from the current commit.

## Evaluating Analysis Run Completion Level

Before comparing, classify the run status:

| Status | Meaning | Should it be used to compare metrics? |
|---|---|---|
| Complete | Required steps and scope completed, data valid | Yes, if other conditions are equivalent |
| Partial | Some modules, files, or steps did not complete | Use only for verified portions and state limitations |
| Failed | Scanner/build or required step failed | Do not use as a complete result |
| Canceled | Run was canceled before completion | No |
| Missing input | Required report or data is missing | No, for metrics depending on that input |
| Invalid report | Report has invalid schema, corruption, or wrong mapping | No, for metrics depending on that report |

Quality gate Error differs from Failed in common semantics: Failed can mean the analysis completed but quality conditions were not met; Error can mean evaluation could not occur because the scanner or input failed. Specific systems may use different status names, so read the platform's semantics.

Do not include partial numbers in complete totals without marking them. If operational reporting is needed, display both while separating status and scope.

## Comparing Results Using a Consistent Process

A practical process may include:

1. Select two analysis runs and define the comparison goal.
2. Confirm the same repository/project and identify commits/revisions.
3. Compare scope, modules, and analyzed files.
4. Compare baseline, merge base, and new code definition.
5. Compare tool versions, plugins, profile, rule set, and quality gate.
6. Verify build, dependencies, tests, and coverage inputs.
7. Confirm both runs are complete and reports are valid.
8. Confirm metrics share the same definitions, units, and denominators.
9. Classify differing conditions and decide level A/B/C.
10. Calculate deltas and inspect specific findings, not just totals.
11. Note methodological changes and conclusion limitations.
12. Save comparison results so others can verify them.

~~~mermaid
flowchart TD
    A[Select two analysis runs] --> B[Define question and metrics]
    B --> C[Compare revision and scope]
    C --> D[Compare baseline, tools, profile, and gate]
    D --> E[Verify build, test, and report inputs]
    E --> F{Both runs complete and data valid?}
    F -->|No| G[Mark partial/error, limit or stop comparison]
    F -->|Yes| H{Methods and metrics equivalent?}
    H -->|Yes| I[Compare directly or equivalently]
    H -->|No| J[Run side-by-side comparison, normalize, or mark trend only]
    I --> K[Analyze deltas and specific findings]
    J --> K
    K --> L[Save conclusions and provenance]
~~~

The final result should state the verified conditions, remaining differences, compared metrics, and confidence level. Do not output only a delta table without provenance information.

## Example 1: Same Commit but Two Scans Yield Different Results

Commit a91f... was scanned twice on the same day. Run A reported 42 issues, while Run B reported 39 issues. Before concluding the scanner is unstable, the team inspects metadata:

| Condition | Run A | Run B |
|---|---|---|
| Commit | a91f... | a91f... |
| Scanner | 5.2 | 5.2 |
| Profile | Java-default-v3 | Java-default-v3 |
| Scope | 8 modules | 8 modules |
| Build | Complete | Complete |
| Dependency | Lockfile version 12 | Lockfile version 12 |
| Report | Complete | Complete |
| Environment | Runner image X | Runner image X |

Main conditions match, yet results differ. The team proceeds to inspect scanner logs, server state, cached data, and whether any rules have time-dependent factors. Run B may have received updated advisory data from a dependency service; if so, the external data source is an unlocked input variable. The right conclusion is to check the feed/version of advisory data, rather than immediately concluding the scanner has a random bug.

If all inputs are identical and there are no time dependencies, the remaining discrepancy is evidence to investigate repeatability.

## Example 2: Coverage Increases but Scope Changed

The dashboard shows coverage rising from 74% to 89%. However, upon inspection:

- Run A analyzed 10 modules.
- Run B analyzed only 7 modules because three modules failed to build.
- Run B excluded generated source from scope.
- Run A used line coverage, whereas Run B displayed branch coverage that had been mislabeled.

The two values cannot be compared directly. The team must restore full analysis, unify metrics and scope, and then re-run. Until equivalent results are available, the dashboard must mark the new data as partial/invalid for coverage comparison.

## Example 3: Analyzer Version Upgrade Increases Issue Count

A project upgrades its analyzer from 4.8 to 5.0. Code smells increase from 120 to 157 on the same commit. The team runs both versions on the same revision and equivalent profile, and finds:

- 120 issues exist in both versions.
- 25 issues are detected only by the new version due to new rules.
- 8 issues changed fingerprints after the identification algorithm was fixed.
- 4 old issues no longer appear because false positives were fixed in rules.

The increased issue count does not mean the code just got worse. This is a change in detection coverage and analyzer behavior. The team needs to classify new findings, map fingerprints where possible, and record a version break point before continuing the trend series.

## Example 4: Comparing Two PRs with a Consistent Baseline

Two PRs both modify the order-service module and are analyzed with the same scanner version, profile, test suite, and new code definition. PR A has 84% new code coverage and 1.2% duplication; PR B has 88% coverage and 0.7% duplication.

If both reports are complete and use the same methodology, metrics can be compared as supporting evidence during review. However, do not conclude PR B is comprehensively better from these two numbers alone. You must inspect complexity, issue severity, business logic, test assertions, and change scope. Metrics support decisions rather than replacing engineering judgment.

## Recording Comparison Condition Profiles

To avoid guessing later, each analysis run should have a manifest or metadata sufficient to verify equivalence. A conceptual structure like the following can be stored:

~~~yaml
analysis:
  id: AN-2026-0042
  status: complete
  analyzed_revision: a91f0123456789abcdef0123456789abcdef0123
  repository: commerce-platform
  scope:
    modules:
      - order-service
      - payment-service
    exclusions_version: scope-v3
  scm:
    branch: main
    baseline_revision: 7b1200abcdef1234567890abcdef1234567890ab
    new_code_definition: reference-branch
  tools:
    scanner: 5.2.1
    java_analyzer: 3.8.0
    profile: java-default-v3
    profile_revision: 19
    quality_gate: new-code-gate-v2
  build:
    tool: Maven
    version: 3.9.9
    jdk: 21
    lockfile_or_dependency_snapshot: dependency-snapshot-12
  tests:
    framework: JUnit
    suite: required-ci-suite-v4
    coverage_tool: JaCoCo
    coverage_report: target/site/jacoco/jacoco.xml
    coverage_report_status: complete
  environment:
    runner_image: ci-java21-v5
    architecture: x86_64
  comparison:
    method_version: quality-comparison-v1
    comparability: B
~~~

This is a reference structure. Organizations may use JSON, a database, or platform metadata. Do not write secrets, tokens, or personal data into manifests. Identifiers should point to artifacts/provenance accessible according to permissions.

## Dashboards Should Display Conditions and Methodological Break Points

Dashboards should not merely plot coverage lines or issue counts. They need to help readers know whether results remain equivalent.

Display:

- Commit SHA or release version.
- Analysis ID and timestamp.
- Scanner/tool version.
- Profile and quality gate revision.
- Baseline/new code definition.
- Scope/module coverage.
- Complete/partial/error status.
- Report input status.
- Metric definition and units.
- Methodological change events.

When tool versions, profiles, or scope change, the dashboard should display a marker or annotation. If metrics are no longer equivalent, split the data series or display two phases. Avoid connecting measurement points with different definitions into a single seamless trend line.

## Common Mistakes When Comparing Two Analyses

- **Comparing only totals:** ignoring revision, scope, profile, and report inputs.
- **Comparing by branch name:** overlooking that the branch now points to a different commit.
- **Not distinguishing head and merge commits:** comparing two different code states.
- **Changing baseline without recording:** new code numbers change even though source code did not.
- **Upgrading analyzer and connecting dashboards directly:** failing to measure the impact of new rules and algorithms.
- **Changing profile at the same time as scanner:** making it hard to identify what caused the delta.
- **Comparing coverage with different definitions:** differing line coverage, branch coverage, or denominators.
- **Ignoring missing reports:** treating unavailable data as 0 or N/A.
- **Ignoring skipped modules:** issue counts drop due to narrowed scope.
- **Using stale reports:** reports not belonging to the commit being analyzed.
- **Not locking dependencies:** same commit but different build inputs.
- **Comparing partial with complete:** drawing wrong conclusions about trends.
- **Looking only at quality gate pass/fail:** gate thresholds may have changed.
- **Not saving provenance:** unable to explain discrepancies months later.
- **Not marking break points:** dashboard creates the impression of a continuous trend even though methodology changed.

## Recommended Operational Conventions

Teams can agree on the following conventions:

1. Every report records repository, analyzed revision, and analysis run ID.
2. Save scope, module list, exclusions, and completion status.
3. Save scanner, analyzer, plugin, profile, rule set, and quality gate versions.
4. Save baseline and new code definitions for relevant metrics.
5. Save build tool, compiler, dependency snapshot, and necessary test/coverage data.
6. Clearly define formulas, units, and scope for each metric.
7. Only compare directly when both runs are complete and methodologies are equivalent.
8. Run side-by-side comparisons when upgrading scanner/profile to measure impact on the same revision.
9. Mark break points when methodology or scope changes significantly.
10. Do not treat missing, invalid, skipped, or partial as valid metric values.
11. Retain manifests and artifacts so others can verify conclusions.
12. Explicitly state comparability levels and limitations in governance reports.

## Checklist Before Concluding Two Results Are Comparable

- [ ] Question and metrics to compare have been defined.
- [ ] Both reports belong to the same repository/project or have clear mapping.
- [ ] Commit SHA and revision type are fully recorded.
- [ ] Scope, modules, file types, and exclusions are equivalent.
- [ ] Baseline and new code definition are kept consistent.
- [ ] Scanner, analyzer, plugins, and report schema are recorded.
- [ ] Quality profile, rule set, and severity mapping are equivalent.
- [ ] Quality gate and thresholds are identical if comparing gate status.
- [ ] Build tool, compiler, dependencies, and compile inputs have been verified.
- [ ] Test suite, coverage tool, metric definitions, and report provenance are equivalent.
- [ ] Environment factors affecting results are controlled or recorded.
- [ ] Both analysis runs are complete across the required scope.
- [ ] No missing, invalid reports or stale artifacts were mistakenly used.
- [ ] Methodological differences have been measured, normalized, or marked.
- [ ] Conclusions explicitly state level A/B/C and interpretation limits.

## Conclusion

Two analyses can only be compared when the team clearly understands the revision, scope, baseline, tools, rule profile, build/test inputs, environment, and completion status of each run. With the same commit and identical conditions, teams check repeatability; with different commits but stable methodology, teams can evaluate quality changes; when methodology or scope changes, results should only be treated as limited trends until normalized. Metric definitions, report provenance, and complete/partial status must be stored alongside results. When upgrading scanners, profiles, or baselines, run side-by-side comparisons on the same revision and mark break points in dashboards. This approach helps teams separate true source code changes from measurement changes, producing reliable and verifiable conclusions.
