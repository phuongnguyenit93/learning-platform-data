# Idempotent Reruns and Preventing Version-Mismatched Status Updates

A Continuous Inspection pipeline can run multiple times for the same change. Reruns happen when a runner disconnects, a developer clicks retry, configuration changes, the target branch updates, or a publish step times out. If every run creates fresh records, overwrites old results, or updates branch status without verifying the code version, the system can generate duplicate reports, show outdated results, or falsely mark a commit as passing.

For safe reruns, design pipelines around two principles:

- **Idempotency:** repeating the same logical operation creates no unintended extra side effects.
- **Version-aware updates:** results update current status only when they still match the exact commit, branch, pull request, and configuration being evaluated.

A run may fail due to infrastructure even when the code has zero defects. Conversely, a Quality Gate may fail even after build and scanner executed cleanly. Keep run status, analysis outcome, and Quality Gate decision distinct while preserving links among them.

## 1. Distinguishing Retry, Rerun, and Starting a New Analysis

These operations are often casually called "reruns," but their goals differ:

| Operation | Meaning | Example |
|---|---|---|
| Retry a step | Re-execute a failed step within the same run or context | Artifact upload hits a network error and retries |
| Rerun pipeline | Create a new execution for the exact same change | Rerun the entire workflow on the same commit SHA |
| Rebuild | Recreate build outputs from pinned code and inputs | Rebuild after a runner interruption |
| Re-analysis | Re-analyze code, possibly with updated scanner, rule profile, or gate | Same commit, updated Quality Profile |
| New commit run | Analyze a new code version | Author pushes a new commit to the pull request |

Retrying a step does not necessarily spawn a new pipeline run. A rerun typically receives a new run ID or attempt number. Re-analysis may use the same commit with a different analysis configuration. A new commit run evaluates different source code and must be treated as a separate evaluation version.

Before rerunning, clarify whether the goal is recovering a failed step, reproducing results for identical inputs, or evaluating a new version. This distinction guides identifier selection and prevents writing results to the wrong state.

## 2. What Is Idempotency?

An operation is idempotent when executing it multiple times with identical logical inputs yields the same final state as executing it once.

Conceptually:

`apply(apply(state, request), request) = apply(state, request)`

For example, "set check status of commit X to Passed" can be idempotent if the system updates a single record bound to commit X. If every call inserts a brand-new check or fires a new notification, that operation is not idempotent.

Idempotency is not the same as determinism:

- **Idempotency** governs the side effects of repeating an operation.
- **Determinism** governs whether identical inputs produce identical computed outputs.

A scanner might yield different results if dependencies, timestamps, external data, or rule versions change. Even so, persisting results remains idempotent when each result binds to its exact inputs and retries do not spawn duplicate records.

### Example of a Non-Idempotent Operation

A report upload step does:

1. Creates a new artifact with a random name.
2. Posts a new comment on the pull request.
3. Sends a team notification.

If the server processed the request but the client timed out before receiving the response, the pipeline may retry. The result is two artifacts, two comments, and two notifications for a single analysis.

### Example of a More Idempotent Design

A safer design can:

- Use a stable identifier key for the analysis result.
- Upsert the record by that key rather than blindly inserting a new record.
- Bind artifacts to the exact commit and configuration.
- Update the same commit check or status record.
- Pass an idempotency key to external APIs where supported.
- Check current state before sending notifications or spawning tasks.

On retry, the system recognizes the identical logical request and avoids duplicating side effects.

## 3. Pinpointing the Analyzed Version

A branch name cannot uniquely identify a code version because branches are moving pointers. Every result must bind to an immutable commit SHA and all inputs affecting the analysis.

A useful set of identifying fields includes:

| Field | Purpose |
|---|---|
| Repository / project ID | Identifies the project |
| Branch | Records branch context, never used as the sole code identifier |
| Commit SHA | Pinpoints the exact code snapshot analyzed |
| Pull request ID | Identifies the merge request if applicable |
| Target/base commit SHA | Identifies the target branch version used to compute PR diff |
| Pipeline run ID | Identifies a specific execution |
| Attempt number | Distinguishes retry attempts within a run if supported |
| Scanner / plugin version | Identifies the tool producing results |
| Quality Profile version | Identifies applied rules and parameters |
| Quality Gate version | Identifies evaluation policy and thresholds |
| Baseline / reference ID | Identifies the reference used to compute new code |
| Input artifact digest | Identifies test reports, coverage reports, and other inputs |

For branch analysis, the baseline or reference branch can shift the new-code scope. For PR analysis, the target commit can shift the diff. Therefore, source branch commit SHA alone is sometimes insufficient to reproduce identical analysis.

### Logical Evaluation Key

An evaluation key can be derived from stable inputs:

`EvaluationKey = hash(project, commit, target, analyzer, profile, gate, baseline, inputs)`

This key is conceptual. Normalize serialization of fields before hashing so identical inputs always yield the same key. Exclude run ID and attempt number from the logical key if the goal is recognizing retries of the same evaluation; store those two fields separately to trace executions.

When the scanner or configuration changes, the evaluation key must change too so new results do not overwrite results produced under old policies.

## 4. Distinguishing Evaluation Key, Run ID, and Attempt

These three identifiers answer distinct questions:

- **Evaluation Key:** "Is this the same logical evaluation on identical inputs?"
- **Run ID:** "Which pipeline execution is this?"
- **Attempt:** "Which retry attempt of that run is this?"

Example:

| Execution | Commit | Configuration | Run ID | Attempt | Evaluation Key |
|---|---|---|---:|---:|---|
| Initial run | `a1b2c3d` | Profile v3, Gate v2 | run-101 | 1 | key-A |
| Upload retry | `a1b2c3d` | Profile v3, Gate v2 | run-101 | 2 | key-A |
| Pipeline rerun | `a1b2c3d` | Profile v3, Gate v2 | run-102 | 1 | key-A |
| Re-analysis | `a1b2c3d` | Profile v4, Gate v2 | run-103 | 1 | key-B |
| New commit | `d4e5f6a` | Profile v4, Gate v2 | run-104 | 1 | key-C |

IDs in this table are illustrative. Retries or reruns on identical inputs can share an Evaluation Key while keeping separate Run IDs/Attempts. Whenever configuration or commit changes, assign a different Evaluation Key.

## 5. Storing Immutable Artifacts and Avoiding Accidental Overwrites

Build, test, coverage, and scanner reports should be stored as artifacts of a specific evaluation. Never let multiple pipeline runs write to a shared path like `reports/latest/` prior to version verification.

Illustrative storage layout:

~~~text
inspection-artifacts/
  order-service/
    a1b2c3d/
      eval-key-A/
        run-101/
          test-report.xml
          coverage.xml
          findings.json
          summary.json
        run-102/
          test-report.xml
          coverage.xml
          findings.json
          summary.json
~~~

Benefits:

- Reports from individual runs remain separately traceable.
- An older run never overwrites artifacts of a newer commit.
- Attempts within the same evaluation can be compared.
- When profiles or scanners change, results stay isolated.
- Reviewers can verify exactly which artifacts fed the Quality Gate decision.

If the system exposes a `latest` link, make it a metadata pointer updated conditionally after version checks—never an unconditionally overwritten report file.

### Checking Content on Re-upload

If the same Evaluation Key is uploaded again:

- If digest and content match, treat it as a valid idempotent retry.
- If content differs, identify which input changed or whether the scanner is non-deterministic.
- Never silently overwrite an old artifact with different contents while keeping the same evaluation identity.
- If differences are meaningful, create a new evaluation with accurate input metadata.

## 6. Preventing Older Pipelines from Overwriting Newer Status

This is a common race condition when multiple runs for the same branch or pull request execute concurrently.

Suppose:

1. Commit A is pushed and pipeline A begins.
2. Commit B is pushed afterward and pipeline B begins.
3. Pipeline B finishes first and updates branch status to Passed for commit B.
4. Pipeline A finishes later and updates branch status to Failed for commit A.

If the system simply records "whichever finished most recently," A's outdated result overwrites B's newer result. The branch then displays status that no longer matches current HEAD.

### Pre-Update Verification Principle

Before updating current branch status, verify the analyzed commit is still the branch's HEAD:

`publish only if analyzed_commit == current_branch_head`

For pull requests, verify both source commit and target/base commit still match the evaluated version. If either changed, retain the old result historically without promoting it as current PR status.

### Race Condition Illustration

~~~text
Time       ───────────────────────────────────────────────>

Push commit A ── Run A starts ───────────────── Run A ends
                    |
Push commit B ──────└─ Run B starts ── Run B ends
                                        |
Branch HEAD: A ──────────────────────── B ────────────────
Current result:                         B / Passed

Run A finishes later:
- Keep A's result in history.
- Mark A as stale/superseded if applicable.
- Do not revert current branch status from B back to A.
~~~

Never rely on completion time alone to pick the latest result. An older job can run longer than a newer one. Compare commit SHAs or branch generations/versions instead.

## 7. Using Compare-and-Set or Generations for Conditional Updates

One implementation pattern is compare-and-set (CAS): update a record only if its current value still equals the value the job originally read.

Illustrative pseudocode:

~~~text
result_commit = commit_analyzed

published = publish_if_branch_head_matches(
    branch = branch,
    expected_head = result_commit,
    new_result = result
)

if not published:
    save_result_as_historical(result)
    mark_run_as_superseded()
~~~

The `publish_if_branch_head_matches` operation must check current HEAD and update the result atomically, or use an equivalent commit-bound API. Reading HEAD first and updating a separate record afterward still leaves a race window. For pull requests, the equivalent operation must validate both source SHA and target SHA atomically.

Implementation techniques include:

- Database transactions with `WHERE head_sha = expected_sha`.
- Compare-and-swap on the status record.
- Generation counters incremented whenever the branch head moves.
- Branch/PR-scoped locks paired with fencing tokens so old jobs cannot write after newer jobs.

CAS reduces the need for long-lived locks. When locks are used, handle expired locks while old jobs keep running; fencing tokens or generations prevent stale writers from updating after lock ownership transfers.

## 8. Separating Run, Analysis, and Quality Gate States

Never collapse every result into one status field. Distinguish at minimum:

| Status Type | Examples | Meaning |
|---|---|---|
| Pipeline run | Queued, Running, Succeeded, Failed, Canceled | Did the execution finish? |
| Analysis | Pending, Completed, Error, Superseded | Did the analysis produce valid results? |
| Quality Gate | Passed, Failed, Not Evaluated | Did results satisfy quality policy? |
| Commit/PR check | Pending, Success, Failure | Status published for the exact commit/PR revision |
| Artifact publication | Not Started, Uploaded, Verified, Failed | Were reports persisted and verified? |

For example, a pipeline may be Succeeded because build, tests, and scanner finished, while Quality Gate is Failed due to low coverage. These are two different outcomes.

Conversely, a pipeline may be Failed because the runner lost connectivity before the scanner finished; in that case, Quality Gate is Not Evaluated—never record it as Passed or Failed based on missing metrics.

Separating statuses lets you retry the exact right step and avoid misreporting results. An artifact upload failure may not require rerunning the entire test suite; a Quality Gate Failed from real findings should never be blindly retried like an infrastructure outage.

## 9. Designing a Safe Status Publishing Step

Publishing results typically carries side effects: updating commit checks, setting branch status, commenting on PRs, or sending notifications. These actions need deduplication keys and version checks.

Suggested workflow:

1. Read Evaluation Key, Run ID, commit SHA, and result configuration.
2. Verify artifacts were uploaded and digests match.
3. Determine which commit the branch/PR currently points to.
4. Confirm results belong to the right source/target commits and policy version.
5. Persist analysis results by Evaluation Key using an upsert.
6. Update the commit check tied to the exact SHA.
7. Update the current status pointer of the branch/PR only if the commit is still latest.
8. Record old results as historical or superseded if the version changed.
9. Send notifications using an idempotency key to prevent duplicates.

### Never Update Status Based Only on Branch Name

A branch like `feature/order-search` may point to commit A when the job starts and commit B when it finishes. Publishing purely by branch name lets job A overwrite B's status with A's results.

Always bind results to the commit SHA. Branch names provide context; commit SHAs identify code revisions.

## 10. Handling Retries After Timeouts or Network Errors

Timeouts create ambiguity: the server may have processed the request even though the response never reached the client. Resending without an idempotency key risks repeating side effects.

A safe handling pattern:

- Generate a deterministic idempotency key for the publish action, e.g., from Evaluation Key and artifact/check type.
- Send the same key on retries.
- If the server already processed that key, it returns the recorded outcome or acknowledges the prior operation.
- If unprocessed, execute once.
- Store the response or receipt so the pipeline can verify it.

If an external API lacks idempotency keys, look up by natural key, use upserts, or check state before creating. Note that "check-then-create" is unsafe under concurrent writers without unique constraints or transactions.

### Bounded Retries

Retries should define:

- Maximum attempt count.
- Exponential backoff and jitter to avoid thundering-herd retries.
- Separation between retryable and non-retryable errors.
- Explicit timeouts.
- Logs containing run ID, attempt, and idempotency key.
- Abort conditions when inputs turn stale or policy changes.

Do not infinitely retry a Quality Gate Failed caused by real code issues. Retries suit transient glitches like network timeouts, service unavailability, or runner interruptions.

## 11. Classifying Steps by Repeatability

Not every pipeline step has the same safety profile when repeated.

| Step Category | Examples | Rerun Strategy |
|---|---|---|
| Pure/read-only | Checkout specific commit, parse reports, compute summary from immutable artifacts | Typically safe to repeat given fixed inputs |
| Build/test | Compile and run tests | Repeatable, provided dependencies, seeds, time, and external services are controlled |
| Artifact write | Upload reports | Use stable keys, digests, and rules forbidding overwriting differing content |
| State update | Update check or branch status | Upsert/CAS and verify commit before writing |
| Notification | PR comments, chat/email alerts | Deduplicate via keys or update existing comments |
| External side effect | Create release, deploy, migrate, file tickets | Require idempotency tokens, state checks, and dedicated recovery |

Read-only steps are much easier to retry than resource-creating or notification steps. When designing a pipeline, list side effects per job and design deduplication for each.

### Builds and Tests Can Be Non-Deterministic

Even on the same commit, test outcomes can vary due to timestamps, random seeds, execution order, external services, or shared state. To keep results comparable:

- Pin runtime, compiler, scanner, and dependency versions.
- Use lockfiles or properly keyed dependency caches.
- Log random seeds when supported by test frameworks.
- Isolate data and resources between runs.
- Avoid relying on wall-clock time or uncontrolled external services.
- Record runner image and environment versions.

If inputs differ, do not treat two runs as identical evaluations merely because they share a commit SHA.

## 12. Caches Are Neither Baselines Nor Analysis Results

Caches speed up pipelines by reusing dependencies or intermediate artifacts. Cache keys must include every input that alters cached contents, such as:

- OS or runner image.
- Runtime/compiler version.
- Lockfile or dependency manifest.
- Scanner version.
- Build config or profile affecting cache contents.

Avoid overly broad cache keys that serve artifacts built from stale dependencies or configurations. Never treat a cache hit as proof that a new analysis completed.

Result artifacts must bind to a separate evaluation identity. Caches can be purged or refreshed without altering historical analysis records.

## 13. Conceptual Pipeline Example with Version Checks

The pseudocode below illustrates the execution flow, not syntax for a specific CI system:

~~~text
on commit or pull_request:
    source_sha = immutable_commit_sha()
    target_sha = target_commit_sha_if_pr()
    config_digest = digest(scanner, profile, gate, baseline, exclusions)
    input_digest = digest(test_report, coverage_report, build_metadata)

    evaluation_key = hash(
        repository,
        source_sha,
        target_sha,
        config_digest,
        input_digest
    )

    run_id = new_execution_id()

    checkout_exact(source_sha)
    build_and_test()
    generate_reports()
    run_inspection()

    store_immutable_artifacts(
        evaluation_key,
        run_id,
        source_sha,
        reports
    )

    verify_artifacts()

    if pull_request:
        published = publish_if_pull_request_refs_match(
            pull_request_id,
            expected_source_sha = source_sha,
            expected_target_sha = target_sha,
            result = evaluation_key
        )
    else:
        published = publish_if_branch_head_matches(
            branch,
            expected_head = source_sha,
            result = evaluation_key
        )

    if not published:
        mark_result_superseded()
        keep_result_as_historical()
~~~

Key steps include checking out the exact SHA, folding configs and inputs into evaluation identity, storing isolated artifacts, and using an atomic publish operation that verifies PR source/target SHAs or branch HEAD before updating current status.

In real implementations, also guard against branch changes between checking and publishing via transactions, CAS, or commit-bound APIs. Checking only at job startup is insufficient.

## 14. Handling Concurrent Pipelines

Multiple runs may execute concurrently for:

- Multiple commits on the same branch.
- Multiple updates to the same pull request.
- A branch analysis and a PR analysis.
- One run using an old profile and another using a new profile.
- A retry of the same evaluation while the previous attempt is still running.

Core principles:

1. Separate per-run history from current branch/PR state.
2. Key evaluation records by evaluation identity to avoid duplicates.
3. Use CAS or generations to stop older writers from overwriting newer ones.
4. Never rely solely on timestamps for ordering when runner clocks can drift.
5. Use concurrency cancellation only when old runs are provably unneeded; job cancellation does not replace stale-result checks.
6. Retain artifacts of completed runs for auditing, even after they are no longer current.

When using locks, scope them to the branch or PR rather than the entire repository. Prevent deadlocks and handle workers crashing while holding locks.

## 15. Testing Idempotency with Concrete Scenarios

Before deploying a pipeline, test these scenarios:

| Scenario | Expected Outcome |
|---|---|
| Upload the same report twice | No duplicate logical artifact or overwrite with differing content |
| Publish the same evaluation twice | One logical result, with individual executions traceable |
| Retry after timeout when server received request | No duplicate comments, tickets, or notifications |
| Older run A finishes after newer run B | A does not overwrite B's current status |
| PR source SHA changes mid-job | Old result stored historically without updating current check for new SHA |
| Target branch changes mid-job | PR result marked stale or requires re-analysis against new base |
| Quality Profile changes on same commit | New evaluation identity created |
| Scanner version changes | New result kept separate from old result for controlled comparison |
| Runner cancelled after saving artifacts but before publish | Retry can resume publishing from verified artifacts |
| Gate Failed while pipeline finished | Run Succeeded, gate Failed; not retried as infrastructure error |

Concurrency tests should simulate two runs completing in reverse order of their start times. This reliably exposes stale-update bugs.

## 16. Observing and Tracing Runs

Logs and metadata should answer:

- Which run is processing which commit?
- Which attempt number is this?
- Which Evaluation Key is used?
- Which scanner, profile, gate, and baseline versions applied?
- Where are artifacts stored and do digests match?
- What was the branch/PR state at publish time?
- Why was the result published, skipped, or marked superseded?
- Did retries duplicate any side effects?

Useful log fields:

| Field | Purpose |
|---|---|
| repository_id | Project identification |
| branch / pull_request_id | CI context |
| source_sha / target_sha | Code version evaluated |
| run_id / attempt | Execution traceability |
| evaluation_key | Logical evaluation identification |
| config_digest | Configuration identification |
| artifact_digest | Report content verification |
| publish_decision | Published, skipped, stale, or superseded |
| idempotency_key | Side-effect traceability |

Never write secrets, tokens, or sensitive data into logs just to improve traceability. Use sanitized IDs and link to access-controlled storage.

## 17. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using branch name as result identifier | Old job writes status for new commit | Bind results to commit SHA and verify HEAD |
| Every run writes to `latest/` | Artifacts get overwritten or mixed across commits | Store immutable artifacts keyed by evaluation/run identity |
| Every retry posts a new comment | Pull request fills with identical comments | Upsert or deduplicate comments |
| Conflating run ID and evaluation key | Hard to separate retries from fresh evaluations | Store logical identity and execution identity separately |
| Picking latest result by timestamp | Late-finishing old run wins | Compare SHA or branch generation |
| Treating pipeline success as Quality Gate pass | Misreports code quality status | Separate run state and gate state |
| Retrying all errors | Infinite duplication of findings or external actions | Separate transient errors from logic/policy failures |
| Unpinned scanner/profile | Unexplained score shifts on identical commits | Record versions and config digests |
| Non-atomic check-HEAD-then-write | Branch advances between the two steps | Use CAS, transactions, or commit-bound APIs |
| Discarding artifacts of stale runs | Loss of historical evidence | Keep old results without updating current state |

## 18. Checklist for Safe Reruns

- [ ] Retry, rerun, rebuild, re-analysis, and new-commit runs are clearly distinguished.
- [ ] Every evaluation binds to repository, commit SHA, and target/base SHA for PRs.
- [ ] Scanner, profile, gate, baseline, scope, and input reports are identified.
- [ ] Evaluation Key is separated from Run ID and Attempt.
- [ ] Artifacts are stored immutably with digests for verification.
- [ ] Uploads, publishes, comments, and notifications use idempotency/deduplication.
- [ ] Branch status updates only when the analyzed commit is still current HEAD.
- [ ] PR status checks both source SHA and target SHA.
- [ ] Status updates use CAS, transactions, or equivalent atomic mechanisms.
- [ ] Older runs are archived historically and marked stale/superseded when appropriate.
- [ ] Pipeline run, analysis, Quality Gate, and artifact publication maintain separate states.
- [ ] Retries are bounded with backoff and error classification.
- [ ] Builds/tests have stable inputs; cache keys include appropriate versions and dependencies.
- [ ] Out-of-order completion and post-timeout retries are explicitly tested.
- [ ] Logs trace runs, evaluations, configs, artifacts, and publish decisions without leaking secrets.

## Conclusion

Safe reruns require pipelines to recognize identical logical evaluations, store results under immutable versions, and prevent old jobs from overwriting status for newer commits. Evaluation Keys identify logical inputs; Run IDs and Attempts trace individual executions; commit SHAs, target SHAs, and analysis configs pinpoint the evaluated version.

By combining idempotency keys, immutable artifacts, upserts, compare-and-set, and publish-time HEAD verification, retries can execute cleanly without duplicating side effects or misattributing statuses. Separating pipeline, analysis, and Quality Gate states helps teams distinguish infrastructure issues from quality problems while preserving traceable history across every run.
