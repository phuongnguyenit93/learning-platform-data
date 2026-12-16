# Verifying Data Was Actually Analyzed Before Drawing Conclusions

A code analysis run can finish successfully and still fail to inspect the code the team expected. The scanner might miss the source directory, skip files due to exclusion settings, read the wrong branch, miss coverage reports, or fail to map test data back to source files. In those cases, a green CI status or an apparently passing Quality Gate is not enough to conclude code quality is good.

Before reading alerts and metrics, the team must verify that inputs are right, analysis scope is complete, and results match the exact commit. This matters especially when tracking new code in pull requests (PRs), because a report with no data can easily be misread as having no issues. This lesson covers verifying the data chain from checkout to analysis results, spotting missing-data states, and drawing evidence-backed conclusions.

## Distinguishing a successful run from a complete analysis

A pipeline usually involves several steps: fetching code, installing tools, building, running tests, generating reports, running the scanner, uploading results, and evaluating the Quality Gate. Each step has its own status. A scanner command returning exit code zero only proves the process exited cleanly under its own conditions; it does not prove the scanner read every expected file, imported all reports, or analyzed the right new code.

Distinguish four states:

| State | Meaning | How to handle |
|---|---|---|
| **Valid and complete analysis** | Expected project, commit, branch, and file set were processed; required reports were imported cleanly. | Alerts, metrics, and Quality Gate can be interpreted per configuration. |
| **Valid analysis with bounded scope** | Some data types do not apply or parts of code were intentionally excluded and documented. | State boundaries explicitly; draw conclusions only within verified scope. |
| **Missing or absent data** | Files not found, reports not imported, or metrics lack values to compute. | Cannot draw conclusions on those metrics; fix data sources or mark results inconclusive. |
| **Wrong or mismatched data** | Wrong project, branch, commit, stale report, or wrong code scope analyzed. | Do not use results for decisions; fix configuration and re-run on the right revision. |

Keep in mind that **missing data is not zero**. A 0% coverage value might mean code was measured and zero lines ran; or it could mean the coverage report was not found or failed to import. Zero duplication might mean no repeated blocks were found in analyzed scope, yet if the scanner read zero files that number means nothing. Before interpreting a number, verify how the tool produced it.

## Tracing the data chain from commit to results

Analysis results are trustworthy only when every critical link aligns:

```text
Check out exact repository, branch, and commit
                  |
                  v
   Identify source directories and file types
                  |
                  v
     Apply include / exclude configurations
                  |
                  v
      Scanner discovers and analyzes files
                  |
       +----------+-----------+
       |                      |
       v                      v
  Code analysis       Import test / coverage
       |                      |
       +----------+-----------+
                  |
                  v
       Send results to analysis server
                  |
                  v
   Verify project, branch, and commit match
                  |
                  v
     Verify data and Quality Gate evaluation
                  |
                  v
      Interpret and post feedback on PR
```

If one link breaks, downstream metrics may be missing or fail to represent the change under review. Therefore, inspect along the chain rather than opening only the final summary page.

## Confirming the exact repository, branch, and commit

First, verify the scanner is analyzing the right source code:

- **Repository and project:** scanner project identifiers must point to the right repository or component. Avoid mixing up project keys from another environment or module.
- **Commit:** record the checked-out commit hash and compare it with the commit CI is evaluating. If the scanner uploaded results for an earlier commit, reports will not reflect the newest changes.
- **Branch and PR:** verify source branch, target branch, and PR ID are passed accurately. A setup configured to scan only the main branch may not produce PR results as expected.
- **SCM history:** some tools need Git history to determine authors, blame, or new code. Shallow clones or missing history can degrade accuracy.
- **Working directory:** scanner commands must execute in the right workspace or receive the exact base path. Relative paths resolve differently if the pipeline changes directories beforehand.

Specifically for PRs, confirm the target branch used to compute new changes. If the target branch or merge base is wrong, tools may mistake old files for new, skip changes, or miscalculate new-code metrics. When a rebase or target-branch update occurs, analysis results must update accordingly.

## Checking which source files were actually discovered

A scanner can analyze only the files it finds and recognizes. Compare expected scope against actual scope in logs or reports:

1. Identify source directories and languages to analyze. Clearly separate production code, test code, generated code, third-party libraries, and configuration files.
2. Check source-path settings. Declared paths must exist in the workspace when the scanner runs.
3. Inspect include and exclude filters. Broad exclusion patterns can accidentally drop whole directories, packages, or new files.
4. Read logs to check how many files the scanner detected per language and whether warnings mention unsupported files, skipped files, or empty directories.
5. Pick several key files from the PR and confirm they appear in analyzed file lists or result details.
6. Reconcile file counts and types with actual PR changes. Large discrepancies must be explained before drawing conclusions.

No single file count is universally right for every repository. A documentation PR may add zero source files; a code-generating project may intentionally exclude a generated directory. What matters is understanding expected scope, knowing why files were skipped, and recording limitations. If a new source file in a PR is missing without a valid reason, analysis did not meet its goal.

### Common causes of missed files

| Cause | Observable signs | How to verify |
|---|---|---|
| Wrong source directory | Scanner reports zero files or abnormally low counts. | Check working directory and source paths after checkout. |
| Overly broad exclude pattern | Entire packages or new directories vanish from results. | Re-read exclusion rules and test against a specific file path. |
| Wrong extension or language | File exists in workspace yet is absent from analysis. | Check language support and file-recognition settings. |
| Incomplete checkout | File does not exist when scanner runs. | Inspect checkout step, submodules, sparse checkout, and downloaded artifacts. |
| Scanner ran in wrong directory | Logs show unexpected workspace or base directory. | Check current working directory and paths passed to the scanner. |
| Intentionally excluded file | Logs note file belongs to generated code, vendor, or tests. | Confirm exclusion policy and ensure the file is truly outside measured scope. |

Excluding generated code or third-party libraries is often sensible to reduce noise, but configuration must be deliberate. Do not exclude an entire directory simply because a few files inside trigger hard-to-handle warnings. When scope changes, assess impacts on metrics and comparability with previous runs.

## Verifying test and coverage reports

Code analysis and test-result ingestion are related yet distinct data streams. A scanner can read source code cleanly while failing to find test or coverage reports. Static analysis warnings may remain valid then, yet no conclusions about test coverage can be drawn from missing data.

To verify test data:

- Check whether test steps actually ran and completed on the same commit.
- Confirm the test tool produced reports in a format the scanner supports.
- Verify report paths in configuration and actual file locations after tests finish. Relative paths usually depend on the working directory of the import step.
- If the pipeline passes artifacts across jobs, confirm the analysis job downloaded the exact artifact from the current run.
- Read import logs for file-not-found messages, unreadable formats, unmapped source paths, or skipped data.
- Inspect a few tested files to confirm coverage data attached properly to source files.

A coverage report created from a different commit or file set skews results. Check timestamps, build IDs, and linked commits. If the tool reports no report found, do not interpret missing coverage as 0% or assume coverage criteria passed.

Also distinguish **test execution reports** from **coverage reports**. Test execution reports show which tests ran, passed, or failed; coverage reports show which code executed during tests. One report can exist while the other is missing. Verify each separately if the Quality Gate or process requires both.

## Verifying new-code data and SCM metadata

When gates focus on new code, SCM data and change-scope detection directly determine results. Check:

- Do the PR branch and target branch match review requirements?
- Does the scanner have enough history or merge base to identify changes?
- Is the analyzed commit the latest commit on the PR?
- Are modified, added, and renamed files detected accurately?
- Does the new-code definition setting (such as since previous release or a chosen period) match team policy?
- Do logs warn about missing blame, unresolved branches, or inability to compute new-code scope?

If the tool cannot identify new code, gate conditions based on new code will not evaluate as intended. Never infer "zero new issues" just from a summary showing zero new issues. Confirm the tool recognized the changed file set and applied the right new-code definition.

Baselines also need clear understanding. A baseline serves as the reference comparing existing technical debt against new changes; it does not replace input data and does not guarantee accurate analysis scope. If the baseline or reference branch is misconfigured, new-code numbers can be understated or inflated.

## Reading metrics when data may be missing

Every metric depends on specific input data. Verify before interpreting:

| Metric | Required input data | Verification question |
|---|---|---|
| Issue count by rule | Analyzed source files and enabled rules. | Were any files analyzed? Do rules apply to that language? |
| Coverage | Valid coverage report matching the commit and mapped to sources. | Was the report found and imported cleanly? Did source files receive data? |
| Duplication | Source code recognized and processed by duplication rules. | Were enough files in scope to compare? Were file types excluded? |
| Complexity | Parsed source structure for the respective language. | Do expected files and functions appear in results? |
| New code | Branch, commit, SCM metadata, and new-code scope definition. | Did the tool detect the right diff and target branch? |
| Test execution | Test run result report. | Was the report imported and reflective of the current run? |

Do not collapse every metric into "quality passed." An analysis run may hold enough data to assess issues and complexity while lacking coverage. In that case, conclude separately: static analysis ran over verified files; coverage lacks sufficient data to evaluate. Phrasing conclusions this way preserves valid findings while spotlighting gaps.

## Example: Quality Gate passed yet coverage has no data

Suppose a PR adds 12 source files and 8 test files. Build and tests both report success. The scanner finishes, the analysis page shows zero new issues, and the Quality Gate is green. However, no coverage report appears in results.

Inspecting logs, the team discovers the test job writes reports to `artifacts/coverage`, whereas the scanner job only downloads `reports/coverage`. Because the jobs run independently, files never arrive in the scanner's workspace. Failing to import reports, the system has no coverage data for the PR.

The accurate conclusion here is: build and tests ran cleanly per their logs; static analysis results apply only within verified file scope; PR coverage is unconfirmed. A green Quality Gate must be read alongside the conditions actually evaluated and the team's mandatory coverage policy. If coverage is mandatory, the PR is not ready to merge until reports are transferred and imported properly.

After fixing the artifact path, the team re-runs the pipeline and checks import logs, files receiving coverage data, and final metrics. Fixing the path resolves the missing-data root cause; it does not automatically guarantee coverage meets the threshold. The team must still inspect new numbers and review untested branches.

Another example: the scanner reports analysis succeeded yet discovered 0 source files. If the repository is expected to contain hundreds of files, stop interpreting results and check source directories, checkout, filters, and project keys. "0 issues" from a run that read no code is not evidence of clean code.

## Adding verification steps into CI

Pipelines can organize observable and independently verifiable steps. The snippet below is pseudocode; replace with commands and artifact mechanisms of your CI platform:

```yaml
pull_request:
  steps:
    - run: checkout-source-and-required-history
    - run: build
    - run: run-tests-and-export-reports
    - run: verify-expected-source-files-exist
    - run: verify-test-and-coverage-artifacts-exist
    - run: run-code-quality-analysis
    - run: verify-analysis-project-branch-and-commit
    - run: verify-source-files-were-analysed
    - run: verify-required-reports-were-imported
    - run: evaluate-quality-gate
```

These `verify-*` steps need not be separate tools. They can be script checks, pipeline conditions, artifact assertions, or log checks supported by the scanner. The goal is turning missing data into a visible, actionable state.

Checks worth automating include:

- Fail if mandatory source directories are missing or empty in a project expected to have source code.
- Compare analyzed file counts with expected scope or PR diffs; require explanation when variance exceeds a reasonable threshold.
- Fail or mark results invalid if mandatory reports are missing, unreadable, or mismatched by commit.
- Verify project, branch, PR, and commit in result metadata.
- Confirm the Quality Gate evaluated mandatory conditions rather than reading only an overall status.

Not every project requires identical conditions. A documentation-only PR may not need new coverage; a multi-language repository may need per-module verification. Verification rules should reflect project scope and team policy without turning expected numbers into arbitrary rigid figures.

## Workflow when data is invalid

When spotting missing or wrong data, work through these steps in order:

1. **Isolate the data type:** source files, test reports, coverage, SCM metadata, or project/branch/commit IDs.
2. **Locate the first broken link:** checkout, build, tests, artifact export, artifact download, scanner discovery, report import, or server-side processing.
3. **Verify with evidence:** inspect real paths, logs, file counts, commit hashes, and report import messages. Avoid changing multiple settings simultaneously, which obscures the cause.
4. **Fix at the source:** adjust paths, job order, artifacts, includes/excludes, or SCM settings per the confirmed cause.
5. **Re-run on the exact target revision:** ensure new results attach to the right commit and PR.
6. **Re-verify data:** inspect analyzed files, imported reports, populated metrics, and gate evaluation of mandatory conditions.
7. **Document limits or exceptions:** if a data type does not apply, record rationale, scope, and approver per team workflow.

If the cause lies in CI infrastructure, separate it from product code bugs. Pipelines may need retries when an analysis service transiently fails, yet retries never replace data checks. If a subsequent run still misses files or reports, status must remain inconclusive.

## Checklist before concluding quality

Before accepting PR analysis results, reviewers or CI maintainers can verify:

- [ ] Exact repository, project, source branch, target branch, and commit are under evaluation.
- [ ] Workspace holds required source code and SCM history.
- [ ] Source directories, languages, and include/exclude filters match expected scope.
- [ ] New or critical PR files actually appear inside analysis scope.
- [ ] All excluded files have fitting, documented reasons.
- [ ] Tests ran on the exact commit and execution status is confirmed.
- [ ] Mandatory coverage reports exist, imported cleanly, and mapped to source files.
- [ ] Test execution reports imported if workflow requires them.
- [ ] Tool detected new-code scope and reference branch accurately.
- [ ] Logs show no unresolved errors or warnings about skipped files or unreadable reports.
- [ ] Quality Gate evaluated mandatory conditions using valid data.

Checklists do not replace reading logs and reports. They help reviewers ask the right questions and preserve evidence for decisions. For small changes, some items may not apply; note that explicitly rather than skipping silently.

## Accountability and evidence-based improvement

PR authors must describe change scope and how it was tested. CI maintainers are responsible for ensuring checkout, builds, artifacts, and scanners operate properly. Quality Profile and Quality Gate owners must know which data inputs are required and which conditions are evaluated. Reviewers confirm results accurately reflect changes before approving.

Teams should track data-reliability signals: counts of scanner runs finding zero files, missing coverage report incidents, pipeline reruns caused by artifact failures, SCM metadata warnings, and abnormal gaps between changed files and analyzed files. These metrics show whether quality measurement itself is trustworthy. Monitoring only issue counts and coverage without watching input data quality allows configuration flaws to persist unnoticed.

When results lack sufficient data, state clearly what was verified, what remains inconclusive, and what next step supplies missing evidence. This avoids two traps: treating missing data as zero issues, or discarding an entire run when part of the analysis remains valid. Only once the right code, right scope, right reports, and right commit are verified does the team have solid grounds to use alerts, coverage, duplication, complexity, and Quality Gates for code quality decisions.
