# Tying All Evidence to the Exact Code Version and Configuration

Code quality assessment results are meaningful only when the team knows precisely which code version and which configuration produced them. A coverage report, a warning list, or a quality gate status standing alone does not suffice to prove the quality of a pull request (PR). Whenever source code, test suites, rules, quality profiles, tool versions, or CI conditions change, analysis results can also change.

Therefore, each inspection run must produce an evidence set traceable back to the exact commit, CI run, and configuration used. This linkage helps reviewers verify PR results, helps teams compare quality over time, and helps reproduce an issue when investigation or remediation is needed.

## 1. Why Must Evidence Be Tied to Code Version and Configuration?

Imagine a PR passes the quality gate in the morning. In the afternoon, a member updates the quality profile to enable extra rules, or CI re-runs on a new commit after the PR is rebased. New results can differ from old results even though code changes are tiny. If reports fail to explicitly state code version and configuration, the team cannot easily answer which result belongs to which evaluation.

Two main factor groups determine results:

- **Code and testing inputs:** analyzed commit, PR contents, source files, build config, dependencies, tests, and relevant test data.
- **Analysis configuration:** tool, analyzer, or plugin versions, enabled rules, quality profile, quality gate, analysis parameters, and how new code scope is determined.

Analysis results can be described as follows:

\[
\text{Result} = f(\text{code version},\ \text{build/test inputs},\ \text{analysis config},\ \text{environment})
\]

This is a conceptual model: identical source code with changed configuration can yield different warnings or scores; identical configuration with changed commits can also alter results. Consequently, do not tie a report solely to a branch name or PR title because those names can continue pointing to different versions.

### Situations that easily lose evidence provenance

- A PR is updated or rebased after CI ran, yet reviewers still inspect old reports.
- The default branch moves, changing the comparison scope or new code baseline.
- Rules or quality profiles are updated between two analysis runs.
- Scanner, language plugin, or runtime versions change without reports recording it.
- Pipeline re-runs on the same commit while using different environment variables, dependencies, or build commands.
- A coverage report was produced by a different test run than the stored code analysis run.

These situations can cause teams to compare non-equivalent results or make decisions based on outdated evidence.

## 2. Identifying the Identity of an Evaluation Run

A quality evaluation run should have an identifier clear enough to distinguish it from other runs. Teams can combine the CI system's run ID with commit and configuration details.

| Component | Information to record | Role |
|---|---|---|
| Repository | Repository name or identifier | Identifies the source hosting the code |
| Analyzed commit | Full commit SHA | Pinpoints exact code contents at analysis time |
| PR and branches | PR number, source branch, target branch | Places changes in the right review context |
| Base commit | Commit SHA of base or baseline used | Defines comparison scope |
| CI run | Run ID, workflow, or pipeline | Links report to a specific execution |
| Tools | Name and version of scanner, analyzer, plugins | Explains tool-induced differences |
| Rules and profile | Identifier or version of rule set, quality profile | Defines criteria for detecting issues |
| Quality gate | Name, version, or record of gate conditions | Defines pass or fail criteria |
| Build and tests | Executed commands, outcomes, runtime versions, and relevant dependencies | Identifies inputs producing testing evidence |
| Environment | Image or runner, OS, and key parameters | Aids reproducing environment-driven differences |
| Timestamps | Start and end times | Places results on the exact timeline |

Commit SHA is the critical anchor because it identifies a specific code state. A branch name like `feature/payment` can be updated many times, so storing only the branch name will not identify which code was checked. For PRs, store both the analyzed source branch commit and the base commit used to calculate diffs or new code.

Not every project needs to store every environmental detail. Record factors capable of affecting builds, tests, or analysis results; keep minimum identifying details so reviewers can trace back and operators can reproduce when needed.

## 3. Tying Multiple Evidence Types to the Same Run

In continuous inspection workflows, multiple evidence types are generated across different steps. They must be linked to the same commit and CI run or maintain explicit provenance relationships.

### Test and coverage results

Test results must indicate the tested commit, executed command or job, pass/fail status, and related reports. Coverage reports must clearly state which test suite produced them and which code version they apply to.

If coverage is produced in job A while quality analysis runs in job B, the team needs to know whether both jobs used the exact same commit and build contents. When tests ran on an old commit while the scanner analyzed a new commit, do not present the two outcomes as describing the same version.

Coverage must also carry measurement method. Line coverage, branch coverage, and other coverage types offer different perspectives. When changing tools or coverage collection configs, record the change to avoid interpreting discrepancies as real code improvement or regression.

### Warnings and static analysis results

Each warning should carry enough detail to locate the position and rule that triggered it, such as:

- Rule identifier and brief issue description.
- File path, line location, or affected component in the analyzed commit.
- Severity and issue type per tool configuration.
- Status: new, pre-existing, fixed, or exempted.
- Applied analyzer version and quality profile.

File paths and line numbers can shift as code is edited. Therefore, warnings must tie to commit SHA and rule ID; line numbers serve only as reference positions in that version. When carrying warnings across to a new commit, re-verify position and status rather than assuming warnings remain identical.

### Duplication and complexity

Duplication and complexity reports must clearly record code scope, commit, and tool version generating the metrics. If a report stores only an overall percentage, the team may struggle to identify which duplicated block or complex function shifted the metric.

Where possible, retain granular data by file, module, or component so reviewers pinpoint which change introduced the issue. Also record exclusion policies for auto-generated or special code if those policies affect metric calculation.

### Quality gate

Gate results must accompany evaluated conditions and corresponding input data. A `PASSED` or `FAILED` status without gate, configuration, and commit details is hard to verify later.

For example, if the gate requires zero new critical bugs and new code coverage meeting the project threshold, evidence should show:

- Evaluated commit and new code scope.
- Gate identifier or record of gate conditions.
- Issue counts by severity and handling status.
- Coverage value along with coverage type used.
- Analysis timestamp and CI run ID.

When gates or profiles change, save the new configuration and effective timestamp. That way, the team can explain why the same commit was evaluated differently at two points in time.

## 4. Recording Verifiable Analysis Configuration

A configuration name alone may be insufficient to reproduce results. For example, a profile named `Default Quality Profile` may have had its rule contents updated. Recording only the profile name leaves readers unsure which rule version was used.

Depending on the tool, teams can record one or more of the following identifiers:

- Configuration version managed in the repository or configuration management system.
- Commit SHA of scanner, build, test, or pipeline config files.
- Versions of scanner, analyzers, language plugins, and runtimes.
- Snapshots or exports of rule, quality profile, and quality gate configurations at analysis time.
- Hashes of config files or artifacts to detect content changes.
- Dependency versions or lockfiles used to build and test code.

If the tool manages rules/profiles in an external service outside the repository, provide access to historical records or configuration snapshots. A tag like `latest` does not yield stable evidence because referenced content can change while the pipeline remains unchanged.

### Example of an evidence record

The JSON snippet below illustrates a minimal record. Values are sample data only; projects must substitute actual details from their systems.

```json
{
  "repository": "shop-service",
  "pull_request": 184,
  "source_commit": "8f31c4a2d5e6b7a90123456789abcdef01234567",
  "base_commit": "71aa902bc3d4e5f67890123456789abcdef012345",
  "ci": {
    "run_id": "build-5821",
    "workflow_revision": "c41b8d7"
  },
  "analysis": {
    "scanner_version": "5.4.0",
    "profile_revision": "quality-profile-v12",
    "gate_revision": "gate-v4"
  },
  "tests": {
    "status": "passed",
    "coverage_report": "artifacts/coverage.xml"
  },
  "quality_gate": {
    "status": "passed",
    "new_critical_issues": 0,
    "new_code_coverage_percent": 86.5
  },
  "completed_at": "2026-12-13T09:30:00Z"
}
```

In real implementations, ensure artifact paths remain accessible within retention windows, commit values are genuine SHAs, and version fields reflect configurations that actually ran. Do not write an intended config value into reports if the pipeline actually executed a different configuration.

## 5. Designing Pipelines to Preserve Proper Linkage

Pipelines should generate a shared identifier for the run and pass it across jobs producing evidence. Exact organization depends on the CI platform, yet a general flow may include these steps:

1. **Lock inputs:** identify repository, source commit, base commit, PR, and pipeline configuration version.
2. **Build code:** use locked dependencies or resolved versions; save build status and key environment details.
3. **Run tests:** execute test suites on the locked commit, exporting test results and coverage as artifacts.
4. **Analyze quality:** run scanner with defined version and configuration; produce warning, duplication, complexity, and quality gate reports.
5. **Link results:** attach CI run ID, commit SHA, and config metadata to reports or a shared manifest.
6. **Store artifacts:** save required reports and logs in storage with proper access control, retention, and traceability.
7. **Publish status:** update the PR with status from the exact run and commit; if the PR receives a new commit, old statuses must be identifiable as belonging to the prior version.

Evidence flow diagram:

```mermaid
flowchart TD
    A[Lock commit and base commit] --> B[Build code with defined dependencies]
    B --> C[Run tests and generate coverage]
    B --> D[Static analysis by profile and rules]
    C --> E[Collect test and coverage reports]
    D --> F[Collect warnings and quality metrics]
    E --> G[Link to CI run and commit SHA]
    F --> G
    G --> H[Evaluate quality gate]
    H --> I[Store artifacts and metadata]
    I --> J[Update PR status]
```

If tests and analysis run in parallel, both jobs must still use the same locked commit. Do not let each job independently pull the latest state of the branch because the branch may update while the pipeline is running. If the CI system creates multiple jobs or retries, a shared manifest should preserve relationships among jobs and artifacts belonging to the same evaluation.

## 6. Handling New Commits, Retries, and Configuration Changes

### When a PR receives a new commit

Each new commit needs its own evaluation result. Reports from prior commits remain useful for tracing, yet do not represent the latest PR state. Reviewers should check that the commit SHA on the report matches the commit proposed for merge.

If a PR is rebased or the base branch updates, diff scope can change. In that case, re-run checks dependent on the base commit, especially new code analysis and baseline-related quality gate conditions.

### When CI re-runs

Retrying the same commit can generate a new CI run. Store a separate run ID while retaining the link to the identical commit. If results differ, inspect environment, dependencies, test data, test randomness, and tool versions before selecting which result to publish.

If the pipeline re-runs only one job, state clearly which job created the new artifact and whether it used the same inputs as remaining jobs. Do not combine a coverage report from one run with an analysis report from another run without verifying both describe compatible code states and configurations.

### When rules, profiles, or gates change

Analysis config changes can alter warning counts, severities, or gate statuses even without commit changes. Teams should record:

- Old and new configurations or version identifiers of each.
- Timestamp of the change and when the new configuration took effect.
- Change rationale, affected project scope, and accountable owner.
- Re-analysis results if before-and-after comparisons are needed.

When comparing quality trends across weeks or releases, annotate configuration change milestones. Otherwise, a surge in warnings may be misinterpreted as declining code quality when the actual cause was enabling extra rules in the profile.

## 7. Comparing Quality Over Time Without Distorting Conclusions

To judge whether quality is improving or degrading, teams must compare results on equivalent bases. At minimum, identify code version, code scope, metric calculation, and analysis configuration of each milestone.

| When comparing | What to verify | Risk if skipped |
|---|---|---|
| Coverage across two commits | Same coverage type, code scope, and test execution method | Rising percentage could stem from changed measurement or scope |
| Duplication across two analyses | Same exclusion policy and same file scope | Metric could drop due to ignoring a file group |
| Complexity across releases | Same tool, analyzer version, and aggregation unit | Calculation differences may be mistaken for quality shifts |
| Warning counts | Same rules, profile, or documented config changes | New rules can raise warning counts even on unchanged code |
| Quality gate status | Same gate conditions and same new code definition | Two pass/fail statuses may not share the same standard |

If configurations changed substantially, re-running analysis on a reference commit using the new configuration may be needed to establish a comparison point. If re-running is impossible, document limitations and avoid overly strong quantitative claims.

### Distinguishing new code quality from existing code

Many teams use baselines to track new code without demanding legacy code meet new standards immediately. In such cases, evidence must state clearly which commit is the baseline, which timestamp or rule defines new code, and which scope enters new code coverage or duplication calculations.

If the baseline changes, record rationale and effective milestone. Otherwise, the same PR could be evaluated against two different new code scopes. Legacy warnings can still matter, especially when new changes touch the same area, yet they must be distinguished clearly from warnings introduced by the current commit.

## 8. Storing, Accessing, and Ensuring Evidence Integrity

Evidence is useful only when authorized viewers can access it and verify it has not been replaced or detached from its original context. Teams should define storage locations, access permissions, and retention periods for artifacts such as:

- Test, coverage, and static analysis reports.
- CI job logs needed for failure investigation.
- Manifests linking commits, CI runs, and configuration versions.
- Snapshots or exports of rules, profiles, gates, and tool details.
- Review decisions, exceptions, and risk acceptance rationales.

CI artifact stores or project-managed storage systems can be used. Set proper write permissions to prevent published reports from being overwritten out-of-process; if supported by the system, store artifact hashes to detect whether content was altered. Hashes detect content modifications, though they do not by themselves prove who created the artifact without metadata and access controls.

Retention windows must balance review needs, incident investigation, internal audits, and storage costs. Reports serving only rapid feedback may have shorter retention than release records or evidence tied to high-risk changes. Whichever policy is chosen, the team must know which artifacts are retained, for how long, and how to retrieve them.

Do not place secrets, tokens, personal data, or sensitive content into logs and manifests. Store only metadata required for reproduction and verification; credentials must be managed via CI secret mechanisms.

## 9. Using Evidence for Traceable Review Decisions

When reviewing a PR, reviewers should evaluate both changed code and evidence attached to those changes. A review workflow can proceed in order:

1. Confirm commit SHA on reports matches the latest commit of the PR.
2. Check the base commit or baseline used to define new code scope.
3. Confirm tests and coverage were generated from the exact code version.
4. Check scanner version, profile, rules, and quality gate.
5. Inspect new warnings, impact severity, code locations, and handling.
6. Assess duplication, complexity, and coverage within the changed scope.
7. Read exceptions, risk acceptance rationales, and owners.
8. Record the review decision with links to the corresponding CI run or artifacts.

If evidence is missing or mismatches the commit, the team needs to regenerate results for the right version before relying on them to approve changes. If a gate condition is waived, the decision should state rationale, scope, deadline, or review conditions per project process.

For example: a PR reports 88% new code coverage and a passing quality gate. When the reviewer checks, the coverage report belongs to a commit before the PR was updated, whereas the gate belongs to the new commit. Those two states cannot be combined as evidence for the same version. The pipeline needs to re-run tests and analysis on the new commit, then publish reports under the same CI run ID or linked manifest.

## 10. Evidence Traceability Checklist

- [ ] Reports record repository and full commit SHA analyzed.
- [ ] PR, source branch, target branch, and base commit or baseline are identified.
- [ ] CI run ID and workflow/pipeline version are stored.
- [ ] Scanner, analyzer, plugin, and critical runtime versions are recorded.
- [ ] Rules, quality profile, quality gate, and related configs have identifiers or snapshots.
- [ ] Tests, coverage, and quality analysis use the same code version or have explained provenance.
- [ ] Duplication, complexity, and warnings trace back to corresponding files, rules, and commits.
- [ ] Retries, rebases, and new commits generate distinct results without letting old reports look current.
- [ ] Artifacts and logs are stored with proper access control, retention, and integrity verification.
- [ ] Review decisions and exceptions include rationale, owner, and links to evidence.

Tying evidence to the exact code version and configuration makes evaluation results verifiable, comparable, and reproducible. When commits, CI runs, analysis configs, and artifacts are explicitly linked, teams have a more reliable basis for triaging warnings, evaluating quality gates, and improving code quality over time.
