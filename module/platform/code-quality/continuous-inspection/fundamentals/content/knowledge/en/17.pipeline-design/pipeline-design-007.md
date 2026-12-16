# Binding Results to the Right Commit, Branch, and Run

In continuous code quality inspection, an analysis result is meaningful only when you know precisely which source code produced it and which CI run executed it. If a scanner analyzes an old commit while CI attaches its status to a new commit, or if a rerun overwrites another run's results, a pull request (PR) can display inaccurate status. Teams will also struggle to investigate why issues, coverage, duplication, complexity, or the quality gate changed.

The foundational principle is **using the commit SHA to identify the immutable code revision, using branch names and PR metadata to describe context, and using run/task IDs to trace processing**. These details must flow end-to-end from checkout, build, tests, scanner, artifacts, and the analysis server down to PR status checks.

In the **Continuous Inspection Fundamentals** module, pipelines must ensure every quality result binds to the exact source revision, reference/target branch, baseline, profile, and run. This lets teams distinguish source code changes from configuration changes, avoid applying stale results to new commits, and make merge decisions backed by accurate evidence.

## 1. Why Bind Results to the Exact Revision?

A pipeline produces many artifacts: build artifacts, test reports, coverage reports, scanner analyses, server tasks, and quality gate statuses. Each item may be generated in a different job or at a different time. Without shared identifiers, systems easily mismatch data.

For example, a PR receives two consecutive commits:

```text
Commit A: 7f3a91c  -- CI build/test/analysis starts
Commit B: c82d440  -- developer pushes additional changes
```

Commit A's pipeline runs slowly. Commit B's pipeline finishes first and passes the quality gate. Later, pipeline A finishes. If the integration binds results only by branch name `feature/payment`, A's status can overwrite B's newer status. The PR then shows results that no longer represent the current source code.

Binding to the exact revision ensures you can:

- Identify which commit was built and tested.
- Ensure the coverage report belongs to the exact source analyzed by the scanner.
- Associate issues and measures with the right branch/PR context.
- Wait for and read the exact analysis task on the server.
- Prevent stale results from overwriting newer statuses.
- Reproduce a run during troubleshooting or audits.
- Separate source code changes from baseline, rule, profile, or scanner changes.

## 2. Identifiers to Distinguish

Do not overload a single identifier for every concept. Each identifier answers a different question.

| Identifier | Question Answered | Characteristics |
|---|---|---|
| Commit SHA | Which exact source code was analyzed? | Immutable revision identifier in the repository |
| Branch name | Which line of development does the revision belong to? | Mutable pointer that moves as new commits arrive |
| PR/MR ID | Which review request is being evaluated? | Review request identifier in the SCM platform |
| Source/head SHA | What is the tip commit of the PR branch? | Changes whenever the PR is updated |
| Target/base SHA | Which version of the target branch is the PR targeting? | Can change when the target branch advances |
| Pipeline/run ID | Which specific CI execution produced the data? | Unique per platform or project |
| Attempt/retry number | Which retry attempt of the workflow is this? | Distinguishes retries from the initial execution |
| Job ID | Which specific job created the artifact or report? | Helpful in multi-job pipelines |
| Analysis task ID | Which analysis request is the server processing? | Used to query terminal results |
| Artifact ID/digest | Which exact output file was passed between jobs? | Helps verify provenance and integrity |

The commit SHA is the primary identifier for source revision. Branch names and PR IDs add context. Run IDs and task IDs trace execution. Never substitute a branch name for a commit SHA because a branch can move to another commit while the pipeline is running.

### 2.1. Commit SHA and Branch Name Are Not the Same

A branch like `feature/payment` is a moving pointer. With each new commit, the same branch name points to a new revision. While a pipeline runs, the branch may have advanced by one or more commits.

Example:

```text
feature/payment -> 7f3a91c   (when pipeline A checks out)
feature/payment -> c82d440   (after a new commit is pushed)
```

Pipeline A must still report results for `7f3a91c`; it must never re-read the branch head and attribute A's results to `c82d440`. Capture the checked-out commit SHA at startup and propagate that value across all jobs.

### 2.2. PR ID Does Not Replace Source SHA

A PR can accumulate many commits over time. The PR ID tells you which review request is being updated, but it does not identify the exact code snapshot of a given run.

Every pipeline run must record the PR ID alongside the source/head SHA and target/base SHA. When the PR receives a new commit, old results still belong to that PR historically, but they no longer represent the new head.

### 2.3. Run ID and Analysis Task ID Also Differ

One pipeline run can contain multiple jobs, where one job runs the scanner and creates an analysis task. One run may trigger multiple analyses across different modules or languages. Conversely, a task can continue processing on the server after the scanner job ends.

Therefore, record the mapping between run ID, job ID, analysis task ID, and commit SHA. Never assume run ID equals task ID or that each pipeline has only a single task.

## 3. Identifying the Exact Commit Across Pipeline Types

Which SHA to use depends on the CI event type and how the platform checks out code. In PR pipelines, source may be checked out directly from the head branch or from a temporary merge ref.

### 3.1. Branch Push Pipelines

For push events, the event's commit SHA is normally the revision to build, test, and analyze. Pull the SHA from the CI event/context and verify `git rev-parse HEAD` matches that SHA.

Do not read the branch head at a later moment to substitute for the event SHA. If someone pushes again while the pipeline is queued for a runner, the branch head will have moved.

### 3.2. Pull Request Pipelines: Head Commit vs. Merge Commit

Some platforms run PR pipelines on the source branch's head commit. Others create a synthetic merge ref or merged-result commit to test the outcome of merging source with the current target branch.

These two modes answer different questions:

- **Head analysis:** quality of the code at the PR source commit.
- **Merge-result analysis:** build/test/analysis of the projected state after merging the PR with the target branch at execution time.

When using a temporary merge commit, store the merge SHA, source/head SHA, and target/base SHA. When displaying results, clarify whether the check evaluated the head or the merge result. Never bind a merge-commit analysis task to the head SHA unless the system explicitly supports that mapping.

### 3.3. GitHub Actions Example

In `pull_request` workflows, `GITHUB_SHA` typically represents the synthetic merge commit generated for the PR; the actual PR head SHA comes from the event payload. Check the event type and checkout ref before deciding which SHA serves as the analysis revision.

Illustrative example of capturing metadata:

```yaml
steps:
  - name: Checkout event revision
    uses: actions/checkout@v4
    with:
      ref: ${{ github.sha }}
      fetch-depth: 0

  - name: Capture source identity
    shell: bash
    run: |
      echo "CHECKED_OUT_SHA=$(git rev-parse HEAD)" >> "$GITHUB_ENV"
      echo "EVENT_SHA=${GITHUB_SHA}" >> "$GITHUB_ENV"
      echo "PR_NUMBER=${{ github.event.pull_request.number }}" >> "$GITHUB_ENV"
      echo "PR_HEAD_SHA=${{ github.event.pull_request.head.sha }}" >> "$GITHUB_ENV"
      echo "PR_BASE_SHA=${{ github.event.pull_request.base.sha }}" >> "$GITHUB_ENV"
```

This example targets GitHub Actions and must be adapted to the event type. If the workflow runs on `push` instead of `pull_request`, fields under `github.event.pull_request.*` will not exist. Verify `CHECKED_OUT_SHA` matches the expected revision.

### 3.4. GitLab CI Example

GitLab provides variables such as `CI_COMMIT_SHA`, `CI_COMMIT_REF_NAME`, `CI_PIPELINE_ID`, `CI_JOB_ID`, plus merge request metadata in MR contexts. The pipeline mode (branch, detached merge request, or merged results) determines which revision is checked out.

Example saving metadata as an artifact:

```yaml
capture-analysis-context:
  script:
    - echo "checked_out_sha=$(git rev-parse HEAD)" > analysis-context.txt
    - echo "event_sha=$CI_COMMIT_SHA" >> analysis-context.txt
    - echo "branch=$CI_COMMIT_REF_NAME" >> analysis-context.txt
    - echo "pipeline_id=$CI_PIPELINE_ID" >> analysis-context.txt
    - echo "job_id=$CI_JOB_ID" >> analysis-context.txt
    - echo "mr_iid=${CI_MERGE_REQUEST_IID:-}" >> analysis-context.txt
    - echo "mr_source_branch=${CI_MERGE_REQUEST_SOURCE_BRANCH_NAME:-}" >> analysis-context.txt
    - echo "mr_target_branch=${CI_MERGE_REQUEST_TARGET_BRANCH_NAME:-}" >> analysis-context.txt
  artifacts:
    paths:
      - analysis-context.txt
```

This is an illustrative example. Verify which variables exist in your specific pipeline type and do not assume `CI_COMMIT_SHA` is always the source branch's head SHA across all MR modes.

## 4. Recording Target Branch and Baseline Metadata

For PRs, both source SHA and target SHA matter. The target branch can receive new commits while a PR remains open, shifting the merge base and new-code scope even though the source SHA did not change.

Minimum metadata to record:

- Repository/project key.
- Source branch and source/head SHA.
- Target branch and target/base SHA.
- Actual checked-out analysis revision.
- Merge-result SHA if the pipeline uses a merge ref.
- Merge base if required by tools or workflow.
- New-code definition and reference branch used.

### 4.1. Why Store the Target SHA?

Recording only the target branch name is insufficient to reproduce results. `main` may have advanced after the pipeline started. Recording the target SHA pinpoints which version of the target branch was used to create the merge result or compute diffs.

### 4.2. Baselines Can Shift Between Runs

If the reference branch updates or the project changes its new-code definition, the set of code classified as new can change. When new issues, coverage, or duplication shift while the source SHA stays unchanged, inspect target SHA, merge base, reference branch, and baseline configuration before concluding code improved or degraded.

## 5. Linking Build, Test, and Coverage Reports to the Same Commit

A scanner can produce trustworthy results only if source code, binaries, test reports, and coverage reports belong to the same revision or have a verified mapping.

A multi-job pipeline can structure data as follows:

```text
Pipeline run 5812
  commit: c82d440...
  branch: feature/payment
  PR: 142
  |
  +-- build job 9101
  |     -> artifact: app-build-c82d440
  |
  +-- unit-test job 9102
  |     -> coverage-unit-c82d440.xml
  |     -> junit-unit-c82d440.xml
  |
  +-- integration-test job 9103
        -> coverage-it-c82d440.xml
        -> junit-it-c82d440.xml
  |
  +-- aggregate/scanner job 9104
        -> merged-coverage-c82d440.xml
        -> analysis task: AQ-7781
```

Names and IDs here are illustrative. The key is that every artifact ties back to the commit and run that created it.

### 5.1. Verifying Metadata Before Merging Artifacts

Before merging coverage or ingesting reports, the aggregation step should verify:

- All mandatory artifacts are present.
- Commit SHA in metadata matches the analysis revision.
- Modules and test suites are accurately identified.
- Reports were not pulled from an older pipeline run.
- Source paths map cleanly to the current checkout.
- Tool versions and coverage definitions are compatible.

If a report lacks metadata or mismatches the revision, halt aggregation or flag incomplete data per policy. Never merge reports merely because filenames match.

### 5.2. Traceable Artifact Naming

Artifact names can include project/module, commit prefix, run ID, and report type. For example:

```text
order-service-c82d440-run5812-unit-coverage.xml
order-service-c82d440-run5812-integration-coverage.xml
order-service-c82d440-run5812-test-results.xml
```

Filenames aid observability but do not replace embedded metadata. Better yet, store a JSON/YAML manifest alongside artifacts containing full commit SHA, job ID, run ID, module, report type, and tool version. Never place tokens, passwords, or secrets in manifests.

## 6. Linking the Scanner to the Server-Side Analysis Task

In many systems, the scanner creates an analysis package and sends it to the server. The server processes asynchronously, persists measures/issues, and computes the quality gate. The pipeline must correlate the scanner's response with the exact task ID.

Conceptual flow:

```mermaid
sequenceDiagram
    participant CI as CI runner
    participant SC as Scanner
    participant SV as Analysis server
    participant SCM as PR status/checks
    CI->>CI: Checkout commit SHA
    CI->>SC: Source + build/test/coverage metadata
    SC->>SV: Submit analysis package
    SV-->>SC: Accepted + task ID
    SC-->>CI: Exit status + task ID
    CI->>SV: Wait/query using exact task ID
    SV-->>CI: Processing complete + gate result
    CI->>SCM: Publish result for exact commit/PR
```

Do not simply check the scanner exit code and finish the pipeline if the quality gate is a merge requirement. Upload accepted does not mean server processing is done.

### 6.1. Storing Task ID Alongside Run and Commit

After the scanner returns a task ID, record the relationship:

```text
repository       = commerce/order-service
commit_sha       = c82d440...
source_branch    = feature/payment
target_branch    = main
pull_request     = 142
pipeline_run_id  = 5812
scanner_job_id   = 9104
analysis_task_id = AQ-7781
```

This is an example manifest. The wait step must query `AQ-7781` from run 5812—never ambiguously query the latest task for the project or branch.

### 6.2. Do Not Fetch "Latest Analysis" Instead of the Current Task

If multiple pipelines analyze the same project concurrently, the "latest analysis" could belong to a different commit or branch. Querying the latest result is safe only when the API explicitly filters by project, branch, PR, and revision, or when the system guarantees single-execution serialization.

Prefer the task ID returned directly by that scanner submission. If the tool does not expose a task ID, use official correlation mechanisms such as analysis ID, build ID, or commit-scoped status per product documentation.

## 7. Handling Retries, Reruns, and Concurrent Pipelines

Pipelines can rerun due to runner errors, timeouts, or user-triggered reruns. Multiple runs may target the exact same commit while having distinct run IDs and attempt numbers.

### 7.1. Distinguishing Retries from New Commits

- **Retry same commit:** source SHA stays identical; run ID/attempt changes.
- **New commit:** source SHA changes; a fresh build/test/analysis must run for the new revision.
- **Job rerun:** a single job re-executes within the same workflow or run context; artifacts may be regenerated.

Never attach artifacts from a retry onto a different commit. If a retry generates new reports, replace old ones only when metadata confirms identical revision and scope.

### 7.2. Idempotency and Duplicate Uploads

When a runner loses connection after the server received an analysis package, the job may retry and resend. Without idempotency or task deduplication, multiple tasks can be created for the same source/run.

Use a request ID or idempotency key if supported by the API; otherwise, record all task IDs and clarify which task is selected as authoritative. Never delete task history to hide duplicate uploads.

### 7.3. Two Pipelines for the Same PR Running in Parallel

Suppose commits A and B of the same PR are analyzed concurrently. Pipeline B finishes first; pipeline A finishes later. A's results must stay bound to A. Never allow an older job to update a "latest head" check or dashboard as if it belonged to B.

Some SCM platforms attach checks directly to commit SHAs, automatically binding each result to its exact revision. If your team maintains an aggregated PR-level status, verify that the current head SHA matches the result's SHA before updating. If they differ, keep the old result for that older revision rather than letting it represent the new head.

### 7.4. Avoiding Race Conditions When Updating Status

A safe sequence:

1. Capture source SHA and PR head SHA when the pipeline starts.
2. Store task ID and run/attempt ID.
3. Wait for that exact task to complete.
4. Before updating an aggregated PR status, read the current head SHA.
5. If the head SHA changed, do not attach the old result to the new head.
6. Attach the check to the analyzed commit SHA and preserve run history.

Do not rely on completion time alone to pick the latest result. An older task can easily finish after a newer one.

## 8. Handling Stale Results and Unknown States

A **stale result** is an outcome that no longer represents the current revision or context. Examples:

- A coverage report from an earlier commit is consumed by a newer commit's scanner job.
- A quality gate from an old task is displayed against the new PR head.
- An older branch pipeline overwrites a newer branch dashboard.
- The server is still processing, yet CI exited and treated upload accepted as pass.
- An artifact from an earlier retry is downloaded due to non-unique artifact naming.

### 8.1. Warning Signs

- Commit SHA inside the report differs from `git rev-parse HEAD`.
- Task ID does not belong to the current run.
- PR head SHA changed after the pipeline started.
- Artifact carries an old timestamp or run ID.
- Gate status was fetched from another branch or project.
- Scanner logs show a report was not found and stale workspace data was reused.

### 8.2. Handling Metadata Mismatches

If commit, branch, run, or task ID mismatches, do not publish the outcome as a valid analysis for the current revision. Retain logs for investigation, regenerate reports from the exact source, and run a fresh scan. If the revision cannot be verified, mark the state unknown or failed per policy; never default to pass.

### 8.3. Cleaning Stale Data

CI workspaces may be reused across runs. Before generating reports, clean or write into a run-scoped artifact directory so the scanner cannot pick up leftover files. For caches, cache only dependencies or safely reusable intermediate data; never treat old coverage reports as data for a new commit.

## 9. Binding Branch and Project Identity in the Scanner

Scanners usually require project key, branch name, and PR metadata so the server files results in the right place. Property names and capabilities vary by product.

Values to specify:

- Stable project/repository key.
- Exact branch name, including prefixes if distinguished by the system.
- Pull request number/ID.
- Source branch and target branch.
- Commit SHA or SCM revision actually analyzed by the scanner.
- New-code reference branch or baseline.

Do not invent custom branch names when the SCM provides official names. Never pass the target branch into the source branch field. For fork PRs, the source repository may differ from the target repository; store both source repository identity and target repository identity if supported.

### 9.1. Branch Analysis vs. PR Analysis

Branch analysis usually updates results for a long-lived branch. PR analysis usually creates results tied to a review request and target branch. Some platforms do not store PR analyses as ordinary branches or apply specific rules for PR decoration.

Use the officially integrated mode. Sending PR metadata into a branch analysis may stop results from appearing on the PR; sending wrong branch metadata may record issues on the wrong branch.

### 9.2. Branch Name Is Not a Baseline SHA

A reference branch name indicates which branch defines new code, whereas that branch's commit SHA captures the baseline state at a point in time. To reproduce comparisons later, record both the branch name and the baseline revision if exposed by the tool.

## 10. Linking the Quality Gate to the Exact PR Check

Once the server finishes the analysis task, CI must publish the quality gate to the exact commit/PR. This involves two parts: fetching the right result from the server and sending status to the right SCM object.

### 10.1. Selecting the Right Gate Result

The gate result must match:

- Project key.
- Analysis task ID.
- Analyzed commit SHA.
- Branch or PR ID.
- Baseline/profile effective during that run.

If the task completes without a gate status, distinguish server processing errors, unconfigured gates, permission errors, or integration read failures. Never convert `unknown` into `passed`.

### 10.2. Publishing Checks by Commit

When the SCM supports commit-bound checks/statuses, use the analyzed commit SHA as the target subject. For PR summaries, inspect the current head SHA before updating aggregated status.

Check names should convey clear meaning—for example, `code-analysis` for scanner completion and `quality-gate` for policy outcome. This helps reviewers separate successful scanner execution from passing the gate.

### 10.3. How New Commits Invalidate Old Results

When a PR receives a new commit, checks from older commits remain in history but must not count as evidence for the new commit. The new pipeline must produce corresponding build/test/analysis and gate statuses. Branch protection should enforce checks on the current head or current merge result per repository policy.

## 11. Preserving Provenance and Artifact Integrity

Provenance records which source, tool, and process produced an artifact. For quality reports, provenance confirms that coverage/test reports and analysis packages were not mixed up or swapped.

A manifest might contain:

```json
{
  "repository": "commerce/order-service",
  "commit_sha": "c82d440-full-commit-sha",
  "source_branch": "feature/payment",
  "target_branch": "main",
  "pull_request_id": "142",
  "pipeline_run_id": "5812",
  "run_attempt": "2",
  "job_id": "9104",
  "artifact_type": "coverage-aggregate",
  "tool_version": "coverage-tool-version",
  "created_at": "2026-12-13T10:00:00Z"
}
```

This is an illustrative structure. Populate actual values from CI and tools, not guessed manual entries.

### 11.1. Verifying Digests During Artifact Transfers

In multi-job pipelines or partially trusted environments, store the artifact's SHA-256 digest and re-verify it upon download. A digest does not prove semantic correctness, but it detects unexpected file corruption or tampering during transfer.

### 11.2. Never Put Secrets in Metadata

Manifests and logs must never contain scanner tokens, SCM access tokens, passwords, private keys, or secret environment variables. Record only necessary identifiers and references to secret stores if configuration tracing is required.

### 11.3. Forks and External Code

For PRs from forks, do not assume the pipeline can access target repository secrets. Follow CI security policies: avoid executing untrusted code with status-write permissions or excessive access to sensitive data. Separate unprivileged build/test jobs from least-privilege status-publishing jobs.

## 12. Example Pipeline Preserving Identity End-to-End

The pseudocode below illustrates propagating identity across steps:

```yaml
steps:
  - name: Checkout
    run: checkout_event_revision

  - name: Capture identity
    run: |
      SOURCE_SHA = git rev-parse HEAD
      SOURCE_BRANCH = event.source_branch
      TARGET_BRANCH = event.target_branch
      PR_ID = event.pull_request_id
      RUN_ID = ci.pipeline_id
      ATTEMPT = ci.run_attempt
      write_context_manifest

  - name: Build and test
    run: build_and_test
    outputs:
      - build_artifact
      - test_reports
      - coverage_reports

  - name: Validate artifacts
    run: |
      assert_all_artifacts_match(SOURCE_SHA, RUN_ID)
      assert_source_paths_match_checkout

  - name: Run scanner
    run: submit_analysis(SOURCE_SHA, SOURCE_BRANCH, TARGET_BRANCH, PR_ID)
    outputs:
      - ANALYSIS_TASK_ID

  - name: Wait for analysis
    run: wait_for_task(ANALYSIS_TASK_ID)

  - name: Publish quality gate
    run: |
      result = get_gate_result(ANALYSIS_TASK_ID)
      assert result.commit_sha == SOURCE_SHA
      publish_check(commit=SOURCE_SHA, result=result)
```

This is pseudocode, not runnable syntax for any specific CI system. Use official APIs, expressions, and output-passing mechanisms of your deployed platform.

## 13. Investigating Results Bound to the Wrong Commit or Branch

When a PR shows anomalous results, inspect in order:

1. Verify the commit SHA the pipeline received from the event.
2. Check `git rev-parse HEAD` inside the runner.
3. Compare source/head SHA, target/base SHA, and merge SHA if used.
4. Check branch name and PR/MR ID passed to the scanner.
5. Confirm build/test/coverage artifacts belong to the same run and commit.
6. Check scanner logs, task ID, and project key.
7. Confirm the server task was awaited and gate status was fetched from that exact task.
8. Check the current PR head SHA before publishing aggregated status.
9. Check for pipeline retries or stale overlapping pipelines.
10. Inspect the workspace for stale reports or misdownloaded artifacts.

Do not manually override issue statuses or quality gates to match a PR. First pinpoint whether the mismatch originated in checkout, artifacts, scanner metadata, server task handling, or publishing.

## 14. Common Errors and Remedies

| Symptom | Possible Cause | Verification Steps |
|---|---|---|
| New PR displays old commit's gate | Results bound by branch/PR instead of SHA, or old job overwrote | Compare task ID, commit SHA, and PR head SHA |
| Scanner reports unusually low coverage | Report belongs to another commit or wrong source mapping | Check manifest, report path, and checkout SHA |
| Gate published before server finished | CI treated upload accepted as complete | Poll task ID until terminal state |
| Results appear on wrong branch | Wrong branch/PR metadata supplied | Compare event payload with scanner properties |
| PR analysis missing | Used branch mode instead of PR mode or missing PR metadata | Inspect SCM integration settings |
| Artifact pulled from previous run | Non-unique artifact name or stale workspace files | Include run ID/SHA and validate manifest |
| Two pipelines on same PR overwrite each other | Race condition updating PR summary | Bind checks to SHA and verify current head before updating |
| Retries spawn multiple analysis tasks | Duplicate upload after timeout | Record task ID; use idempotency if supported |
| Shallow clone skews new code | Missing target ref or merge base | Inspect fetch depth and branch history |
| Gate passes while current build fails | Gate fetched from another task/revision or unsynced parallel jobs | Verify commit SHA on every check and merge policy |
| Unable to trace who produced report | Missing run/job/artifact metadata | Add manifest and correlation IDs |

## 15. Pre-Publish Checklist for Analysis Results

- [ ] Exact commit SHA captured immediately after checkout.
- [ ] Runner SHA verified to match event revision.
- [ ] Branch name used as metadata, never as a substitute for commit SHA.
- [ ] PR/MR ID, source/head SHA, and target/base SHA stored separately.
- [ ] If using merge results, merge SHA and source/target SHAs recorded.
- [ ] Reference branch and baseline explicitly identified.
- [ ] Run ID, attempt number, and job ID recorded.
- [ ] Build artifacts, test reports, and coverage reports belong to the same commit/run.
- [ ] Artifacts verified for metadata and source mapping before aggregation.
- [ ] Scanner submission task/correlation ID captured and stored.
- [ ] CI waits for the exact analysis task to reach a terminal state.
- [ ] Quality gate fetched for the exact project, branch/PR, task, and commit.
- [ ] Current head SHA checked before updating PR summary.
- [ ] Older pipelines cannot overwrite status representing a newer commit.
- [ ] Retries/reruns distinguished from new commits without mixing artifacts.
- [ ] Workspace never reuses stale reports or wrong-revision caches.
- [ ] Manifests exclude tokens, passwords, and secrets.
- [ ] Pending/unknown/failed states are never treated as pass.

## 16. Terms to Remember

| Term | Meaning |
|---|---|
| Commit SHA | Immutable identifier for a specific source code revision |
| Branch name | Development branch name, which moves to newer commits over time |
| Source/head SHA | Tip commit of the PR's source branch |
| Target/base SHA | Target branch commit at a specific point in time |
| Merge commit/ref | Temporary or projected revision combining source and target for testing |
| PR/MR ID | Identifier of a review request on the SCM platform |
| Pipeline/run ID | Identifier of a CI execution |
| Run attempt | Retry/rerun count of a workflow or pipeline |
| Job ID | Identifier of a specific job inside a pipeline |
| Analysis task ID | Identifier of an analysis task accepted by the server |
| Artifact provenance | Metadata tracing source, tool, and run that produced an artifact |
| Stale result | Outdated result no longer representing the current revision/context |
| Idempotency | Property where repeating an operation causes no unintended duplicate effects |
| Correlation ID | Identifier linking steps belonging to the same workflow |
| Baseline | Reference point used to determine new code and comparison scope |

Binding results to the exact commit, branch, and run is essential for trustworthy continuous inspection. Commit SHAs identify source code; branch and PR metadata identify context; run/job/task IDs trace execution; manifests tie reports and artifacts to the same revision. When CI verifies metadata before merging, waits for the exact server task, handles retries and concurrent pipelines properly, and publishes checks per commit, teams eliminate stale results and can rely on the quality gate as accurate evidence for review and merge decisions.
