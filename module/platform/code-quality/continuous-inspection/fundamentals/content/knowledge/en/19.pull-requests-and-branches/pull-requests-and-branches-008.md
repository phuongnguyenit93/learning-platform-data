# Never Use Results from Old Commits to Judge New Changes

In a continuous code quality inspection workflow, every build, test, coverage, scanner, and quality gate result only proves what was checked at a specific code revision and configuration. When a pull request (PR) receives new commits, the version under review has changed. Results from the prior commit retain historical value, but do not automatically prove the new commit builds, passes tests, or passes the quality gate.

The principle to uphold is that **check status must be bound to the exact commit under review**. When a PR receives a new commit, CI must regenerate or re-verify mandatory outcomes for the new revision. Caches or artifacts may be reused only when the system proves inputs are completely compatible and still produces evidence tied to the current revision; never carry over an old pass status onto a new commit merely because it belongs to the same PR or branch name.

In the **Continuous Inspection Fundamentals** module, this principle safeguards the trustworthiness of rules, quality profiles, quality gates, and measures such as coverage, duplication, and complexity. It lets reviewers know precisely which changes were verified, prevents stale results from falsely turning a PR green, and anchors merge decisions on evidence from the current source revision.

## 1. Check results always belong to a specific code version

A single CI run typically produces multiple outputs:

- Build outputs and compiled artifacts.
- Unit tests, integration tests, and test reports.
- Coverage reports and execution data.
- Scanner findings, issues, and measures.
- Server-side analysis tasks.
- Quality gate verdicts and PR check statuses.

These outputs can only be interpreted when you know the source revision, branch/PR context, configuration, and run that generated them. A pass result is not a permanent badge valid across a PR's entire lifespan.

### 1.1. Example of a PR receiving a new commit

Suppose PR `#142` has two updates:

```text
Run A
  PR: #142
  commit: 7f3a91c
  build: PASS
  tests: PASS
  scanner: COMPLETE
  quality gate: PASS

Developer later pushes a new commit

Run B
  PR: #142
  commit: c82d440
  build: PENDING
  tests: PENDING
  scanner: PENDING
  quality gate: PENDING
```

The outcome of `7f3a91c` proves revision A passed those checks at runtime. It does not prove `c82d440` passes them. The PR is still `#142`, yet the head SHA has changed.

If the new commit edits payment logic, adds conditional branches, or alters dependencies, old tests cannot validate the new behavior. Even if the new commit edits only one small file, the team must still apply check policy to the new revision.

### 1.2. Same PR does not mean same source

A PR ID identifies a review request. Over a PR's lifecycle, it can hold many commits, get rebased, merge the target branch, or be force-pushed. Therefore:

- PR ID identifies the review thread.
- Commit SHA identifies the source revision.
- Pipeline/run ID identifies the execution instance.
- Analysis task ID identifies the server processing job.

Never substitute PR ID or branch name for commit SHA when deciding which results represent the current source.

## 2. Distinguishing old commits, new commits, and reruns

Not every new run involves new source code. Distinguish three scenarios:

| Scenario | Source SHA | Run/attempt | Interpretation |
|---|---|---|---|
| New commit pushed | Changes | Usually a new run | Must check the new revision |
| Rerun of same commit | Unchanged | Changes | Can generate fresh evidence for the same source, but must record new run/attempt |
| Job retry | Usually unchanged | Job attempt changes | Use artifacts only when matching exact revision and scope |

### 2.1. New commit

When the source SHA changes, previous builds/tests/analyses are no longer valid results for the current revision. The new pipeline must check out the exact SHA, produce or validate inputs, and run mandatory checks.

### 2.2. Rerun of the same commit

If the source SHA is unchanged and configuration, dependencies, environment, and related inputs are also unchanged, prior run results can be useful for comparison. However, if a rerun was triggered to re-verify after runner errors, server outages, or missing data, re-execute affected steps and store the new run/task ID.

Rerunning the same SHA does not automatically make old outputs belong to the new run. Explicitly record which run a check references and why anything was reused.

### 2.3. Retrying a job

Retrying can regenerate artifacts or reports. Before using them, check commit SHA, run ID, attempt, job ID, module, and report type. Never combine reports from old and new attempts without confirming they belong to the same source and measurement scope.

## 3. Why must new commits be re-checked?

A new commit can affect many parts of the pipeline, even when the diff looks small.

### 3.1. Build output can change

Modifying source, dependencies, compiler flags, generated sources, or build configurations can alter bytecode and artifacts. Old artifacts do not prove the new commit compiles cleanly.

### 3.2. Test behavior can change

A single new conditional line can introduce an untested branch. Modifying a shared helper can affect other modules. Tests passing on the prior commit do not confirm tests pass on the next commit.

### 3.3. Coverage reports must reflect new source

Coverage reports contain file, line, branch, and execution data. When source changes, report-to-code line mappings may break. Using stale reports can yield inaccurate coverage percentages or cause scanners to drop mismatched data.

### 3.4. Scanner findings and measures can change

A new commit can add issues, resolve issues, or alter complexity, duplication, or code positions. Scanners must analyze the new revision under the appropriate profile/rules and baseline.

### 3.5. Quality gates must evaluate the right task

Quality gates are computed from a specific analysis result. Pulling the gate from an old analysis task can display pass on the PR even though the new task has not finished or never ran.

## 4. Bind checks to commit SHA rather than branch alone

A branch name is a movable pointer. For instance, `feature/payment` points to `7f3a91c` today and moves to `c82d440` after a push. An older pipeline may finish after a newer pipeline. Updating status by branch name alone allows old results to overwrite new ones.

### 4.1. Revision-bound checks

If the SCM platform supports commit-bound checks/statuses, publish results to the exact SHA that the pipeline checked out and analyzed. When a PR gets a new head SHA, required checks must appear for that new SHA.

### 4.2. Verify head SHA before updating PR summaries

Some integrations post an aggregate status at the PR level. Before updating, read the PR's current head SHA and compare it against the result's SHA:

```text
analysis_result.commit_sha = 7f3a91c
current_pr.head_sha         = c82d440

If the two values differ:
  - store the result for commit 7f3a91c in history;
  - do not use it as the status for head c82d440;
  - wait for or trigger analysis for c82d440.
```

This is conceptual logic. When implementing, use official SCM APIs to read the head SHA and post checks bound to the exact revision.

### 4.3. Required status checks

Branch protection or merge rules should enforce required checks on the current head/merge result per repository policy. Never treat a green check from an older commit as sufficient simply because it resides in the same PR.

## 5. PR pipelines may analyze head commit or merge result

Some platforms run pipelines on the source/head commit; others generate a merge ref or merged-result commit combining the PR with the target branch at runtime.

The two approaches mean different things:

- **Head analysis:** verifies the PR's source revision.
- **Merge-result analysis:** verifies the expected state after combining source with the target branch.

If using merge results, record source/head SHA, target/base SHA, and merge SHA. When the target branch updates, the merge result can change even without new commits on the source branch. Outcomes of an old merge result do not automatically carry over to a new merge result.

### 5.1. Target branch updates while PR is open

Suppose PR head stays `c82d440`, while `main` receives commit `e51b702`. If CI generates a new merge result, the merge SHA and tested code differ from the prior run. Teams must re-run policy-required checks on the new merge result.

### 5.2. Rebases and force-pushes

Rebasing or force-pushing creates new commit SHAs even when logical changes remain similar. Old results still belong to the prior revision. After history is rewritten, CI must verify the new revision and never attach old results to the new SHA merely because diffs look similar.

## 6. Never blindly reuse test reports and coverage reports

Test results and coverage reports are artifacts tied to exact inputs. Generating a report from commit A and feeding it to commit B's scanner produces inaccurate outcomes.

Before reusing an artifact, verify:

- Source SHA and matching tree contents.
- Build configuration and dependency lock state.
- Compiler/JDK and coverage tool versions.
- Relevant test suites, test configuration, and environment.
- Source path mappings and module scope.
- Baseline/new-code definition if the report feeds new-code measures.
- Artifact provenance, run ID, and attempt.

If compatibility cannot be proven, generate fresh reports for the current commit.

### 6.1. Dependency caching differs from test results

Dependency caches or build caches can be reused when caching keys capture complete inputs. For example, Gradle's build cache can reuse task outputs if task inputs/outputs are accurately declared and cache keys represent all inputs.

This differs from copying `tests: PASS` or `quality-gate: PASS` statuses from an old commit. Caching speeds up execution; final evidence must still be established for the current revision and the pipeline must validate task output compatibility.

### 6.2. Leftover reports in the workspace

Runners may reuse workspaces. If reports from an earlier commit remain in `build/reports`, the scanner might read stale data when new reports are not produced. Therefore:

- Write reports into build-tool-managed output directories.
- Declare task inputs/outputs accurately.
- Clean or isolate reports before generating fresh data when needed.
- Verify timestamps, run metadata, and commit SHAs.
- Halt the pipeline if mandatory reports are missing or mismatched.

Never treat file existence as proof that a file belongs to the current run.

## 7. Scanners and quality gates must target the exact analysis task

In many platforms, the scanner uploads an analysis bundle to the server and receives a task ID. The server processes asynchronously before computing issues, measures, and the quality gate.

Pipelines must preserve the chain:

```text
commit SHA -> pipeline run -> scanner job -> analysis task -> gate result
```

Example:

```text
Commit B: c82d440
Pipeline run: 5812
Scanner job: 9104
Analysis task: AQ-7781
Gate result: FAILED
```

When querying the gate, use the task ID returned by the scanner submission for commit B. Do not vaguely query "latest analysis" by project, as another branch or pipeline could have created a newer task.

### 7.1. Upload accepted is not gate passed

A scanner may finish once the server accepts the payload. CI must wait for the exact task to reach a terminal state before fetching the gate verdict. While the server is still processing, status must remain pending. If no result arrives, hold unknown/failed per policy; never auto-convert to pass.

### 7.2. Old task finishes late

Pipeline A for an older commit may take longer than pipeline B for a newer commit. When A completes after B, the integration must not use completion timestamp to treat A as latest. It must compare commit SHA and run/task identity.

### 7.3. One PR with multiple analysis tasks

A PR may have separate tasks for multiple modules, branch mode, PR mode, or retries. Determine which tasks belong to the current revision and required scope. If a quality gate aggregates across modules, publish pass only once all mandatory tasks finish and match properly.

## 8. Handling concurrent pipelines and race conditions

Race conditions arise when multiple pipelines concurrently update PR statuses or write artifacts into a shared workspace.

Example:

```mermaid
sequenceDiagram
    participant PR as Pull Request
    participant A as Pipeline commit A
    participant B as Pipeline commit B
    participant SCM as SCM checks
    PR->>A: Push commit A
    PR->>B: Push commit B
    B->>SCM: Publish checks for B (PASS)
    A->>SCM: Publish late result for A (FAIL)
    Note over SCM: Check A must attach to SHA A,
    Note over SCM: never overwrite head B status
```

### 8.1. Isolate workspaces and artifacts

Each run should have an isolated workspace or output path when pipelines execute concurrently. Artifact names should include commit prefixes, run IDs, or attempts so jobs never download files from another run.

### 8.2. Check before publishing

Before posting PR summaries or aggregate statuses:

1. Read the analyzed commit SHA.
2. Read the PR's current head SHA.
3. If they do not match, do not apply old results to the current head.
4. Publish checks onto the exact SHA if the platform allows.
5. Keep old task records in history for auditing.

### 8.3. Cancel obsolete pipelines on new commits

Some platforms allow auto-canceling older pipelines when new commits arrive on the same branch/PR. This saves compute and limits late updates. However, cancellation does not replace SHA binding: the old pipeline might have already submitted a server task before being canceled.

If the server task continues running, prevent late callbacks or polling from updating the new PR head. Use correlation IDs and check SHAs prior to publishing.

## 9. GitHub Actions configuration example

The simplified example below illustrates running checks on PR events and capturing the source SHA in outputs. Adapt to your PR workflow type and scanner integration:

```yaml
name: code-quality

on:
  pull_request:
    branches: [main]

concurrency:
  group: quality-pr-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout event revision
        uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}
          fetch-depth: 0

      - name: Capture revision
        id: revision
        shell: bash
        run: |
          echo "checked_out_sha=$(git rev-parse HEAD)" >> "$GITHUB_OUTPUT"
          echo "event_sha=${GITHUB_SHA}" >> "$GITHUB_OUTPUT"
          echo "head_sha=${{ github.event.pull_request.head.sha }}" >> "$GITHUB_OUTPUT"

      - name: Build and test current revision
        run: ./gradlew clean test

      - name: Generate current coverage report
        run: ./gradlew jacocoTestReport

      - name: Run analysis for current revision
        run: ./gradlew sonar
```

This is an illustrative example, not a complete workflow for every SonarScanner/PR mode. When invoking `sonar`, ensure the task graph depends on tests and reports; avoid running `clean test`, `jacocoTestReport`, and `sonar` in configurations that wipe reports between steps. For PR merge refs, know which revision `github.sha` represents and record the PR head SHA separately.

`cancel-in-progress` cancels earlier runs in the same concurrency group, yet tasks already sent to the server may still finish. Integrations must continue guarding with commit SHA and task ID.

## 10. GitLab CI example

GitLab can use `workflow:auto_cancel` or `interruptible` to stop older pipelines per project config. Even so, each job must still record `CI_COMMIT_SHA`, `CI_PIPELINE_ID`, `CI_JOB_ID`, and MR metadata when present.

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

quality:
  interruptible: true
  script:
    - test "$(git rev-parse HEAD)" = "$CI_COMMIT_SHA"
    - ./gradlew clean test jacocoTestReport sonar
  artifacts:
    when: always
    paths:
      - build/reports/jacoco/
    expire_in: 7 days
```

Verify this configuration example against your GitLab version and pipeline type. In multi-project Gradle builds, reports may live inside each subproject's build directory. `when: always` only preserves artifacts after the job; it does not make reports valid if the generating task failed or never ran.

## 11. When can results be reused?

The default rule is never to use an old commit's result to judge a new commit. Some systems can reuse task outputs or caches by input, yet must satisfy strict requirements.

Technical output reuse may be considered if:

- Caching uses keys derived from complete source inputs and build configuration.
- Dependencies, compiler, JDK, plugins, and relevant environment match.
- Outputs are verified via provenance/digest and mapped to the exact source.
- The tool marks the task up-to-date or a cache hit via supported mechanisms.
- The pipeline still produces official checks/results bound to the current revision.

Never reuse old pass/fail statuses simply because two commits appear similar, share a branch, share a PR, or touch the same file list.

### 11.1. Documentation-only changes

Teams may configure policies to skip heavy jobs when commits change only documentation. That is pipeline optimization, not borrowing old results and pretending checks ran. When skipping is allowed, checks must explicitly display `skipped` or equivalent status, and merge policy must govern handling. For required checks, skip only when repository policy permits and skip conditions are automatically verified.

### 11.2. Comment-only or formatting changes

A small diff does not automatically guarantee zero impact. Formatting can alter source mappings, annotations, or generated code; comments can affect configuration if placed in special files. Path filters or skip rules must be controlled, reviewed, and properly scoped.

## 12. Baselines and profiles must also be considered

Even when the source SHA is unchanged, outcomes can shift if target branch, reference branch, new-code definition, quality profile, rule parameters, or analyzer version changes.

When comparing two results, cross-check:

- Source/head SHA.
- Target/base SHA and merge SHA if present.
- Reference branch and merge base.
- Project version/new-code definition.
- Quality profile and rule revision.
- Scanner/analyzer/plugin versions.
- Exclusions and source scope.
- Coverage/test reports and build configuration.

If the baseline or profile changes, re-run analysis under the updated configuration and record the transition point. Never conclude an issue was fixed merely because it stopped counting as new code after a baseline shift.

## 13. Merge policies must rely on checks of the current revision

A PR may require several conditions:

| Check | Evidence needed for current revision |
|---|---|
| Build | Successful build on head/merge result per policy |
| Unit tests | Mandatory test suites executed or valid outcomes for revision |
| Integration tests | Tests and integration environment completed per required scope |
| Coverage | Report matches source revision and successfully imported by scanner |
| Scanner | Analysis task for current revision completed |
| Quality gate | Gate result fetched from the exact analysis task/branch/PR/revision |
| Review approval | Approvals apply to current changes per SCM rules |

### 13.1. Pending, skipped, and unknown are not pass

If a new commit was just pushed, checks may be pending. If the scanner has not uploaded reports, the server is still processing, or status is unknown, do not treat it as pass. If a job was skipped per policy, require explicit status and justification.

### 13.2. Build pass and gate pass are separate checks

A passing build on the new commit does not prove the quality gate passes. Likewise, an old commit's gate pass does not prove the new build succeeds. Merge policy should enforce mandatory checks individually.

### 13.3. Merge queues and merged-result checks

If a repository uses a merge queue, the system can build a synthetic revision to verify before merging. Results from the earlier source head do not replace checks on the merge-group revision. When the queue updates due to target branch changes, re-run or re-verify checks on the new merge result per platform policy.

## 14. Workflow when a PR receives a new commit

When a PR updates, a safe workflow can follow:

1. Receive push/PR update event and capture the new source/head SHA.
2. Identify target/base SHA and pipeline type (head or merge result).
3. Create a new run or appropriate attempt bound to the current SHA.
4. Check out the exact revision and verify `git rev-parse HEAD`.
5. Build and run mandatory tests on that revision.
6. Generate fresh test/coverage reports or reuse outputs verified by cache provenance.
7. Run the scanner with the exact project, branch/PR, and baseline.
8. Record the analysis task ID and wait for server processing to finish.
9. Fetch the quality gate from the exact task.
10. Publish checks bound to the analyzed SHA.
11. Before updating the PR summary, verify once more that head SHA has not changed.
12. Keep old commit outcomes in history without treating them as evidence for the new head.

If the PR receives another commit while the pipeline runs, the running pipeline continues binding its results to the SHA it checked out. A new pipeline handles the new revision; never relabel the source of an in-flight run.

## 15. Troubleshooting misapplied old results

| Symptom | Possible cause | How to check |
|---|---|---|
| New PR head still shows old green checks | Checks bound at PR/branch level instead of SHA | Compare check commit SHA against current PR head |
| Scanner reports stale coverage | Leftover workspace report or wrong artifact downloaded | Check report manifest, run ID, and source SHA |
| Gate status unchanged after new commit | New pipeline did not trigger or integration queried old task | Check event triggers, analysis task ID, and commit metadata |
| Old pipeline finishes after new one and overwrites status | Race condition when publishing PR summary | Verify SHA before publish and bind checks by revision |
| Build/test did not re-run | Cache/task up-to-date or misconfigured workflow skip | Check input keys, task graph, and skip policy |
| Rerun created multiple analysis tasks | Upload retried after timeout or missing correlation | Log every task ID and pick the exact task for current attempt |
| PR merge result changed yet check stayed green | Target branch updated, new merge SHA unchecked | Compare source, target, and merge SHAs |
| Pending check treated as pass | Integration mishandles unknown states | Enforce fail-closed for required checks per policy |
| Old commit published after force-push | Old pipeline did not verify current head | Check SHA before publishing PR-level status |
| Report mismatches source despite same branch | Branch moved after artifact creation | Use commit SHA and artifact provenance instead of branch name |

When investigating, start with the checked-out source SHA and the SHA represented by the SCM check. Then trace run ID, artifacts, scanner task, and gate verdict. Never manually edit issue/gate statuses to mask a pipeline binding to the wrong revision.

## 16. Checklist before allowing a merge

- [ ] Current PR head SHA has been identified.
- [ ] Every required check is tied to the exact head or merge-result revision per policy.
- [ ] Build and tests do not borrow pass statuses from old commits.
- [ ] Coverage/test reports belong to the current source and build.
- [ ] Artifacts are verified for run ID, attempt, and provenance.
- [ ] Scanner ran for the new revision in the exact branch/PR context.
- [ ] Analysis task ID is recorded and quality gate comes from that exact task.
- [ ] Target SHA, merge SHA, and baseline are updated when needed.
- [ ] Older pipelines cannot overwrite the new head's status.
- [ ] Retries/reruns are distinguished from new commits.
- [ ] Caches reuse outputs only when inputs/provenance match.
- [ ] Workspace holds no leftover reports imported by mistake.
- [ ] Pending, skipped, or unknown states follow explicit policy.
- [ ] Merge queue/merged-result revisions have dedicated checks if required by repository.
- [ ] PR summary updates only after verifying head SHA still matches.

## 17. Key terms to remember

| Term | Meaning |
|---|---|
| Source revision | Specific source code version under verification |
| Commit SHA | Immutable commit identifier in the repository |
| PR head SHA | Latest commit on the PR's source branch at a point in time |
| Target/base SHA | Target branch commit used as a foundation |
| Merge-result SHA | Revision combining source and target for testing |
| Stale result | Old result no longer representing the current revision |
| Pipeline run/attempt | Execution instance and retry attempt of a workflow |
| Analysis task ID | Server-side identifier for an analysis task |
| Artifact provenance | Metadata tracing the source and run that produced an artifact |
| Cache hit | Output reused via input-based caching mechanism |
| Required status check | Check that must pass before merging |
| Race condition | Situation where pipelines update statuses out of intended order |
| Merge queue | Mechanism queuing and verifying revisions prior to integration |

Results from an old commit serve as historical evidence for that commit, not a free pass for new changes. Whenever the PR head, target, or merge result changes, CI must inspect the exact revision, bind artifacts and analysis tasks to the matching SHA/run, and publish status for that exact commit. Caching can accelerate execution when inputs are verified, yet build, test, scanner, and quality gate statuses must reflect valid evidence from the revision under review. This ensures quality gates truly protect branches and teams can rely on merge decisions.
