# Incremental Analysis and Conditions Requiring a Full Scan

Continuous Inspection needs to deliver feedback fast enough for developers to fix issues during commits and pull requests, while maintaining reliability when evaluating the entire system. Scanning the entire repository after every change can consume significant time and resources; analyzing only the edited lines risks missing issues that depend on other files, modules, or data flows elsewhere.

**Incremental analysis** reduces duration by focusing on changed code and impacted components. **Full analysis** inspects the entire configured scope to catch issues requiring broader context and to confirm overall status.

These two approaches complement each other. The pipeline needs to know when incremental results can be trusted, what data is reused, which changes invalidate caches or baselines, and which conditions mandate a full scan. If you only optimize speed without verifying dependency scope, reports may arrive fast yet miss findings.

## 1. What Are Incremental Analysis and Full Analysis?

### Incremental Analysis

Incremental analysis processes only part of the scope instead of recomputing everything. The portion to process may include:

- Newly added files.
- Modified files.
- Deleted or renamed files.
- Modules dependent on changed components.
- Findings or metrics affected by the change.
- Intermediate cached results that are no longer valid.

Tools can use SCM diffs, dependency graphs, module graphs, build metadata, or prior analysis data to determine what needs processing. Actual scope depends on the product and rule types.

### Full Analysis

Full analysis runs inspection across the entire configured code scope, typically encompassing all eligible files and components in the project or branch. It can:

- Regenerate overall results.
- Detect issues requiring cross-file or project-wide context.
- Refresh baselines and metrics data per the tool's mechanism.
- Verify results reused across multiple runs.
- Detect the impact of configuration or analyzer version changes.

A full scan does not necessarily re-run every build and test task; it may perform a full scan of only the inspection part. Distinguish full source analysis from a full pipeline, since builds, tests, coverage collection, and scanners may have separate schedules.

### Comparing the Two Approaches

| Criterion | Incremental Analysis | Full Analysis |
|---|---|---|
| Scope | Changed portions and determined dependent scope | Entire configured scope |
| Duration | Usually faster for small changes | Usually more time- and resource-intensive |
| Context | Depends on baseline data and impact analysis capability | Broader context within a single analysis pass |
| Result reuse | Often uses caches or prior results | Can recompute and verify global results |
| Best suited for | Fast feedback on commits/PRs | Branch validation, releases, nightly scans, and foundational changes |
| Primary risk | Missing impacts outside selected parts or using stale caches | High cost, longer feedback time |
| Control requirements | Must prove impact scope and cache validity | Must ensure full scope and inputs are included in analysis |

Not every scanner implements incremental mode the same way. Some tools only filter findings by changed lines; others re-analyze changed files and dependencies; some platforms use New Code only for display or gating while still performing broad server-side analysis. Understand your product's exact mechanism before interpreting results.

## 2. Why Incremental Analysis Makes Pipelines Faster

A large repository may contain thousands of files, many modules, and many rules. A small pull request edits only a few files. Performing the entire analysis from scratch on every push can increase CI duration and delay feedback.

Incremental analysis can cut cost by:

- Analyzing only changed files when rules permit.
- Rebuilding only affected modules.
- Reusing still-valid parse results or symbol indexes.
- Reusing dependency metadata and build caches.
- Focusing finding reviews on New Code.
- Running certain heavy rules only when relevant changes occur.
- Avoiding re-emitting all legacy findings on every PR.

For example, a change editing only documentation content does not need a full re-run of source static analysis. A change in a pricing module may require analyzing that module and its dependents without necessarily re-scanning independent services.

However, decisions to skip part of analysis must be grounded in impact potential. Never assume "an unchanged file cannot have a new finding," because that file may depend on an API, configuration, or library modified elsewhere.

## 3. Distinguishing Changed Files from Impacted Files

This distinction is critical when designing incremental analysis.

- **Changed files:** files whose content, path, or status changed in the diff.
- **Impacted files/components:** files or components that may be affected by the change, even though they were not directly modified.

Example:

~~~text
OrderController.java  (changed)
        |
        v
PricingService.java   (not changed, but called by controller)
        |
        v
TaxPolicy.java        (not changed, affects calculation)
~~~

If a change in `OrderController` alters how `PricingService` is invoked, scanning only `OrderController` may miss contract bugs between components. Depending on rule type, consider call graphs, type information, API contracts, or dependency graphs.

A reliable incremental system must determine an impact scope suited to each analysis type. For local rules, scope may be just a file or symbol. For cross-file rules, related dependencies must be included. For project-wide rules, metrics may need recomputation or broader scanning.

### Examples by Change Type

| Change | Scope That May Need Processing |
|---|---|
| Editing comments or docs | Source analysis may be skipped if files are outside code scope |
| Editing a pure function without changing API | File/symbol and related tests |
| Changing a public method signature | Declaring file, callers, and dependent modules |
| Changing a shared interface or schema | Relevant implementations, callers, and consumers |
| Changing compiler or source-level config | May require rebuild and broad analysis |
| Upgrading a shared dependency | Modules using the dependency and corresponding SCA checks |
| Changing scanner rule profile | Scope affected by new rules; often needs broad re-analysis |
| Changing baseline or New Code Definition | Must recompute new-code scope under the new definition |

These scopes are design guidelines. Tools may resolve dependencies automatically or require the pipeline to supply metadata.

## 4. How Incremental Analysis Determines What to Analyze

A typical workflow includes:

1. Identify the commit being analyzed and the reference commit.
2. Compute the changed file set via SCM diff.
3. Classify added, modified, deleted, renamed, and moved files.
4. Map files to modules or components.
5. Find dependencies and components that could be impacted.
6. Determine which rules and metrics apply to that scope.
7. Check whether caches or prior results remain valid.
8. Run analysis on the selected scope.
9. Merge new results with baseline state per tool rules.
10. Mark results incomplete or require a full scan if full scope cannot be proven.

### Illustrative Pseudocode

~~~text
source_commit = current_commit()
base_commit = analysis_reference()
config_digest = digest(scanner, rules, exclusions, build_settings)

changed = scm_diff(base_commit, source_commit)
affected = dependency_closure(changed)

if cache_is_valid(
    base_commit,
    source_commit,
    config_digest,
    dependency_metadata
):
    results = analyze(affected)
    publish_incremental_result(results)
else:
    results = full_analysis()
    publish_full_result(results)
~~~

This is a conceptual flow, not a standard API across all scanners. A tool may use its own graph or cache; what matters is binding caches to the exact commit, configuration, and dependency metadata.

## 5. Cache Management and Validity Conditions

Caching avoids recomputing existing data, yet is only safe when you know which inputs produced the data. Stale caches can cause a scanner to use parse results, dependency graphs, or rule outcomes that no longer match current code.

A cache key should reflect inputs capable of altering results, such as:

- File commits or content digests.
- Scanner and plugin versions.
- Quality Profile and rule parameters.
- Compiler, runtime, and build tool versions.
- Dependency lockfile or resolved dependency graph.
- Build flags and source level.
- Exclusions/inclusions and file scope.
- Baseline or reference metadata if the cache depends on scope.
- Parser, framework model, or analyzer database versions.

Not every cache requires every field above. Identify the actual dependencies of each cache type and include sufficient inputs in the key or invalidation logic.

### When Must Caches Be Invalidated?

- Files or dependencies that results rely on changed.
- Scanner/plugins were upgraded.
- Rules were enabled, disabled, or had parameters altered.
- Build configuration or compiler version changed.
- Exclusions/inclusions changed.
- The dependency graph no longer aligns with the current lockfile.
- The cache is corrupted or metadata cannot be verified.
- The branch was rebased or its base changed in a way that affects analysis state.

If cache validity cannot be determined, discard the relevant cache and re-analyze. Never treat a cache hit as proof of correctness; it only indicates data was reused under a key.

## 6. Types of Analysis Requiring Broad Context

Some rules are easier to evaluate incrementally than others.

| Analysis Type | Examples | Typical Context Needed |
|---|---|---|
| Local syntactic rules | Unused variables, formatting, simple patterns | File or symbol |
| Control-flow rules | Conditional branches, null state, unreachable code | Function and control-flow graph |
| Cross-file rules | API misuse, caller/callee contracts | Call graph, types, and dependencies |
| Dataflow / taint analysis | Data from source to SQL/command/file sink | Data flows across multiple functions or modules |
| Dependency/SCA | Vulnerabilities in libraries | Manifests, lockfiles, resolved dependency graph, and advisory database |
| Duplication | Duplicate blocks across files | Multiple files within scope |
| Complexity | Function/module complexity | Code units and metric aggregation rules |
| Architecture rules | Dependency cycles, layering violations | Module graph or entire repository |
| License/compliance | Dependency licenses | Dependency graph and project-wide policy |

A tool may support incremental execution for some rule categories while requiring full analysis for others. Do not flip incremental mode on as a blanket flag without knowing what each rule group guarantees.

### Dataflow and Taint Analysis

For instance, one file receives data from a request and another executes SQL. Scanning only the sink file without updating source models or the call graph may prevent the scanner from seeing the complete path. When a source, sanitizer, helper, or sink changes, the analysis scope must include connected nodes.

If a tool cannot compute the dependency closure reliably, rely on scheduled full scans or run them on high-risk changes.

## 7. File Deletions, Renames, and Moves

Incremental pipelines often focus on modified or added files, yet deleted and renamed files also affect results.

Handle:

- **File added:** bring the file into analysis scope.
- **File modified:** re-analyze content and dependent components.
- **File deleted:** remove old findings bound to that file from current state after verification.
- **File renamed/moved:** check whether the tool recognizes the same file or treats it as a deletion plus addition.
- **Directory moved:** update module mappings, exclusions, and ownership.
- **Generated file changes:** verify whether the file is in scope or regenerated from another source.

If a file is deleted yet old findings persist as active issues, reports will list issues that no longer exist. Conversely, if a file is renamed without preserving identity, old findings may be flagged as new or lose history. Check your tool's issue-tracking and SCM rename-detection mechanisms.

## 8. How Branches, Merge-Base, and Baselines Affect Incremental Analysis

Incremental analysis usually needs a reference point to compute diffs. In PRs, this may rely on merge-base or target commit; in branch analysis, it may be previous version, specific analysis, number of days, or reference branch.

If the reference point changes, the changed-file set or New Code may shift even if the source commit did not change.

Scenarios to examine:

- The source branch was rebased.
- The target branch advanced.
- The merge-base changed.
- The PR switched target branches.
- The reference branch was renamed or deleted.
- The New Code Definition was updated.
- The baseline analysis no longer exists or mismatches the project.

In these cases, prior incremental results may no longer represent the true scope. Recompute diffs and assess whether cached/dependency metadata can be reused.

### Example

~~~text
T1:
main:    A---B---C
feature:     B---D---E

T2:
main:    A---B---C---F---G
feature:     B---D---E
~~~

Source HEAD is still E, yet the target moved from C to G. Merge results, diff context, or analysis scope may need updating. The pipeline should not reuse old incremental results without verifying target SHA and merge-base per PR policy.

## 9. When Is a Full Scan Mandatory?

A full scan should run whenever changes or events undermine the trustworthiness of incremental results.

Common triggers:

| Condition | Why a Full Scan or Broad Re-Index Is Needed |
|---|---|
| First analysis | No reliable baseline or cache exists yet |
| Scanner/parser upgrade | Analysis behavior or data model may change |
| Broad Quality Profile or rule parameter changes | Existing files may gain or lose findings |
| Build config/compiler/source-level changes | Code interpretation and dependencies may change |
| Major dependency lockfile or graph changes | Affects many modules and SCA |
| Exclusions/inclusions changed | Analyzed data scope changed |
| Baseline/New Code Definition changed | New-code set must be recomputed |
| Module graph or shared interface changes | Impact may extend beyond changed files |
| Invalid or corrupted cache | Cannot guarantee reused data |
| Incomplete or errored incremental result | Lacks evidence for the full scope under evaluation |
| Before major releases or audits | Must confirm full-scope status per policy |
| Scheduled cadence | Cross-check incremental results and catch drift |

"Full scan" here can mean full source analysis, full dependency analysis, or full metric recomputation depending on the trigger. A scanner upgrade does not necessarily require re-running every test, yet it may require re-indexing all source code. The pipeline should specify which kind of full work is needed instead of using an indiscriminate "run everything" step.

## 10. Layering Incremental and Full Scans

A practical model uses incremental analysis for fast feedback and full scans for broad verification milestones.

| Timing | Suggested Analysis | Purpose |
|---|---|---|
| Local/IDE | Incremental by file or symbol | Immediate feedback while coding |
| Every commit | Incremental by changed/impacted scope | Early detection of issues in changes |
| Pull request | Incremental PR analysis with appropriate build/tests | Surface findings and gates in review |
| Merge queue | Analysis/integration on the new merge result | Check compatibility with target |
| Main branch after merge | Branch analysis per policy | Update branch status |
| Nightly/weekly | Full analysis or full revalidation | Catch issues outside incremental scope |
| Before release | Full scan under release configuration | Verify entire scope |
| After analyzer/policy changes | Full re-analysis across affected scope | Establish new result baseline |

Not every organization needs nightly full scans. Frequency depends on size, risk, scan runtime, tool incremental capabilities, and audit requirements.

### Hybrid Pipeline Diagram

~~~mermaid
flowchart TD
    A["Commit / PR event"] --> B["Resolve source, target, baseline"]
    B --> C["Check analyzer and cache validity"]
    C --> D{"Can incremental scope be trusted?"}
    D -->|Yes| E["Analyze changed and impacted components"]
    D -->|No| F["Run full analysis"]
    E --> G["Validate result completeness"]
    F --> G
    G --> H{"Complete and current?"}
    H -->|No| I["Mark incomplete/stale; schedule full run"]
    H -->|Yes| J["Publish findings and Quality Gate"]
    I --> K["Full re-analysis"]
    K --> G
~~~

If a tool lacks a completeness evaluation mechanism, the pipeline should apply vendor-documented conditions and limits and verify them in a POC. Never self-label a run "complete" merely because the scanner process exited with code 0.

## 11. Incremental Analysis and Quality Metrics

Not every metric can be computed solely from changed files.

### Coverage

Coverage is typically produced by a test runner or coverage collector and imported into the inspection platform. Incremental analysis may focus on new code or relevant tests, yet reports must distinguish:

- New-code coverage.
- Overall coverage.
- Which commit the report belongs to.
- Which files are missing from the report.
- Which test suites ran.
- Which denominator scope applies.

If only a subset of tests ran, the coverage report may not represent the entire suite. Do not compare incremental coverage directly against full coverage as though their scopes were identical without explicit aggregation rules.

### Duplication

New code can duplicate blocks in unchanged existing files. Consequently, duplication analysis must compare changed code against the rest of the appropriate scope, not just newly modified files against one another.

If files are deleted, renamed, or exclusions change, duplication indexes may need broader updates. Periodic full scans help verify project-wide figures.

### Complexity

Complexity of new or changed functions can be computed locally if the parser has sufficient context. Yet project-wide metrics must aggregate across all functions in scope. Metric definition or parser changes may require full recomputation.

### Findings

New findings can be displayed by changed lines or New Code, while existing findings must remain tracked under issue lifecycle rules. When an incremental result omits an unchanged file, the system must not interpret the absence of a finding in that run as proof that an old finding was fixed.

## 12. Distinguishing "No New Findings" from "Fully Analyzed"

This is one of the most dangerous pitfalls when using incremental analysis.

- **No new findings:** the analyzed scope produced no new findings under the applied rules and config.
- **Analysis complete:** all required scopes and steps processed successfully.
- **No findings in scope:** no findings exist within a specific scope.
- **No data:** no data or report exists to draw a conclusion.
- **Not analyzed:** the component was not analyzed.
- **Stale result:** results belong to an outdated commit or configuration.

A PR with only an incremental result on changed files does not prove the entire repository is clean. A scanner receiving no coverage report cannot conclude coverage is zero or meets thresholds. A file outside the incremental scope was not verified in that run.

Reports and the Quality Gate must clearly reflect completeness status. If required data is missing, status should be Pending, Incomplete, or Error per workflow, never Passed.

## 13. Verifying Consistency Between Incremental and Full Scans

Before trusting incremental mode, compare it against full analysis on the same snapshot and configuration.

A verification procedure:

1. Pick representative commits containing local, cross-file, and dependency changes.
2. Run full analysis and store findings/metrics.
3. Run incremental analysis on the same commit with a fixed baseline.
4. Normalize results by finding identity, rule, component, and location.
5. Compare findings within the scope incremental mode claims to cover.
6. Verify old findings are not deleted merely because a file was skipped.
7. Test file renames/deletions, dependency changes, and configuration changes.
8. Repeat across cache hit, cache miss, and cache invalidation scenarios.
9. Document discrepancies and tool-stated limitations.
10. Enable incremental blocking only once coverage and behavior are verified.

Incremental and full results need not match on all metadata. Timestamps, run IDs, and status fields may differ; what must align is the set of findings and metrics under identical definitions, scope, and conditions.

### Key Test Scenarios

| Scenario | Expected Outcome |
|---|---|
| Editing an isolated file | Only relevant scope is re-analyzed |
| Changing a public interface | Impacted callers/consumers are processed |
| Changing a sanitizer helper | Related source-to-sink paths are re-evaluated |
| Modifying a dependency lockfile | Dependency analysis updates to new graph |
| Deleting a file with findings | Old findings are no longer reported as active issues after verification |
| Renaming a file | Issue identity and history are handled properly |
| Changing rule profile | Related caches/rule results are invalidated |
| Changing exclusions | Scope and metrics are recalculated properly |
| Rebasing a PR | Diff, merge-base, and analysis scope are updated |
| Corrupted cache | Pipeline does not publish incomplete or wrong results |
| Incremental scan fails mid-run | Analysis is not considered complete |
| Full scan differs from incremental | Warning raised, investigated, and rule selects authoritative result |

## 14. Managing State and Publishing Results Safely

Incremental and full scans may run in parallel or finish in different orders. Pipelines must tag results with:

- Repository/project.
- Branch or PR.
- Source commit SHA.
- Target/base SHA and merge-base if applicable.
- Scanner and plugin versions.
- Quality Profile and Quality Gate versions.
- Baseline and New Code Definition.
- Analysis mode: incremental or full.
- Run ID and attempt.
- Cache key or dependency metadata version.
- Completeness status.

An older incremental result must never overwrite current status after a newer commit or newer full scan finishes. Before publishing, verify commit and target refs still match; use conditional updates or commit-bound mechanisms if supported.

If a full scan catches a finding missed by a prior incremental run, investigate whether:

- The finding lay outside incremental scope?
- The dependency closure was incomplete?
- The cache was stale?
- The rule requires global context?
- Baseline or scope changed?
- The scanner errored or lacked data in the incremental run?

Never automatically close a finding just because one incremental run did not return it.

## 15. Measuring Performance and Quality of Incremental Mode

The goal is not only faster scans. Measure both time saved and preserved detection quality.

| Metric | Meaning |
|---|---|
| Incremental analysis duration | Time to analyze changed portions |
| Full analysis duration | Time to scan entire scope |
| PR feedback latency | Time from push to usable results |
| Cache hit rate | Rate of cache reuse |
| Cache invalidation rate | Frequency of cache invalidations |
| Impacted scope size | Number of files/modules pulled in by dependencies |
| Full-scan fallback rate | Rate of runs falling back to full scans |
| Analysis completeness rate | Rate of runs having full required scope and data |
| Finding parity | Consistency of incremental findings vs. full within verified scope |
| Missed finding count | Reference findings missed by incremental mode |
| Resource consumption | CPU, memory, I/O, and storage |
| Stale result rate | Rate of results no longer matching current commit/policy |

### Measuring Speedup

Speedup can be computed simply:

`Speedup = Full analysis duration / Incremental analysis duration`

For example, if full analysis takes 12 minutes and incremental takes 3 minutes, speedup is 4x. Yet this figure is only meaningful when incremental mode analyzed the required scope and met completeness/parity requirements.

Do not optimize speedup by shrinking scope until findings are missed. A fast incremental scan that misses critical findings is not an acceptable performance improvement.

## 16. Example Hybrid Pipeline for Pull Requests

Conceptual workflow:

~~~text
on pull_request:
    source_sha = get_source_sha()
    target_sha = get_target_sha()
    merge_base = calculate_merge_base(target_sha, source_sha)

    config = load_trusted_analysis_config()
    cache_key = build_cache_key(
        scanner_version,
        config.digest,
        dependency_lock_digest,
        build_settings
    )

    changed_files = diff(merge_base, source_sha)
    impacted_scope = resolve_dependencies(changed_files)

    if full_scan_required(
        scanner_changed,
        profile_changed,
        baseline_changed,
        cache_invalid,
        dependency_graph_changed
    ):
        result = full_analysis(source_sha)
    else:
        result = incremental_analysis(
            source_sha,
            impacted_scope,
            cache_key
        )

    if not result.complete:
        result = full_analysis(source_sha)

    save_result_with_commit_and_config(result)

    if source_sha != current_pr_source_sha()
       or target_sha != current_pr_target_sha():
        mark_stale(result)
        do_not_publish_current_status()
    else:
        publish_commit_bound_result(result)
~~~

This is illustrative pseudocode. In real systems, ref checks and publishing must be atomic or commit-bound to prevent branch updates between operations.

If the full scan fallback also fails, the pipeline must report Analysis Error or Incomplete and never publish Quality Gate Passed from incomplete results.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Scanning only changed files for all rule types | Misses cross-file or global issues | Compute impacted scope via dependencies and rule types |
| Treating cache hit as valid result | Uses data generated from old config or dependencies | Complete cache keys/invalidation and verification |
| Ignoring file deletions/renames | Old findings linger or history is lost | Track file lifecycle and issue identity |
| Skipping full scan after profile changes | Old findings are not re-evaluated under new rules | Trigger full re-analysis per policy |
| Using PR diff as every baseline | New Code scope may be wrong | Distinguish merge-base, reference branch, and New Code Definition |
| Treating no findings as scan complete | Reports Passed despite missing data | Check completeness and report status |
| Measuring only duration | Optimizes speed with unknown missed findings | Measure parity, recall, and missed findings |
| Old incremental overwrites new full scan | Current status regresses | Version-aware publishing by commit and analysis identity |
| Comparing incremental vs. full across different commits/configs | Discrepancies cannot be explained | Pin snapshot, policy, and inputs |
| No periodic full scans | Drift and out-of-scope bugs persist long-term | Schedule full validation based on risk |

## 18. Checklist for Deciding Incremental vs. Full Scan

- [ ] Source commit, target commit, merge-base, and diff baseline are identified.
- [ ] Changed files are distinguished from impacted files/components.
- [ ] Dependency graph and module metadata are valid.
- [ ] Rules are classified as local, cross-file, or project-wide scope.
- [ ] Cache keys include inputs affecting results.
- [ ] Caches invalidate when scanner, rules, build config, dependencies, or scope change.
- [ ] File additions, modifications, deletions, renames, and moves are handled properly.
- [ ] Baseline/New Code Definition changes trigger scope recomputation.
- [ ] Full-scan triggers are explicitly defined.
- [ ] Results include completeness status and analysis mode.
- [ ] No findings is distinguished from No data, Not analyzed, and Incomplete.
- [ ] Coverage, duplication, complexity, and findings are computed under the right scope.
- [ ] Incremental mode is benchmarked against full mode on identical commit/config.
- [ ] Scenarios for dependencies, rename/delete, cache invalidation, and rebase are tested.
- [ ] Old results cannot overwrite status for newer commits.
- [ ] Periodic full scans run on schedules or at appropriate release/risk milestones.
- [ ] Speedup, completeness, finding parity, and missed findings are all tracked.

## Conclusion

Incremental analysis shortens feedback loops by processing changed code and impacted components. Full analysis provides broad visibility to verify cross-file rules, dependencies, overall metrics, and configuration changes. To make incremental mode reliable, pipelines must accurately identify changed/impacted scope, manage caches by input, handle deleted/renamed files, and fall back when completeness cannot be proven.

A hybrid model usually fits best: incremental for commits and pull requests, full analysis for branch milestones, schedules, releases, or foundational shifts. Optimization decisions must balance speed with completeness and finding parity. Only once incremental results are verified on the same commit and policy should teams rely on them for Quality Gate blocking.
