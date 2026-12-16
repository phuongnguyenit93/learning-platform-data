# Handling Obsolete Jobs on New Commits While Preserving Essential Evidence

In CI/CD, a branch may receive a new commit while jobs from the previous commit are still running. Results from the older job may no longer represent the branch's latest state, yet its logs, test reports, failures, and dependency states remain valuable for investigation. Cancelling jobs without preserving evidence causes the team to lose data on when a defect appeared. Letting every outdated job run to completion wastes runner capacity and risks ongoing mutations to shared environments.

The right operational approach is to define clearly when a job is superseded by a new commit, halt the job via a controlled procedure, and store evidence under immutable identifiers for commit, run, and attempt. The old job's status must reflect that it was superseded; the new job's results belong to the new commit. Never overwrite old reports with new results, and never let an older job finish late and falsely overwrite the status of current `HEAD`.

Within **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, handling obsolete jobs is part of reliable CI/CD operations. This lesson covers supersession policies, cancellation, artifact collection, resource cleanup, and preserving evidence traceability when new commits arrive.

## 1. Why Can New Commits Make Old Jobs Obsolete?

Pipelines are commonly triggered by pushes, pull request updates, merge queues, or schedules. When a new commit arrives on the same branch or pull request, an earlier pipeline may still be building, running integration tests, or deploying a preview.

For example:

1. Commit A is pushed and spawns Pipeline A.
2. Pipeline A starts integration tests and provisions a dedicated database/container.
3. A developer pushes Commit B to the same pull request.
4. Pipeline B starts against the new source code.
5. Pipeline A keeps running even though its outcome is no longer the latest signal for the pull request.

Pipeline A may consume runners, hold locks, emit messages, or update environments. Nevertheless, A's logs and failures still reflect source state at Commit A. When cancelling A, preserve whatever has already been collected and record the cancellation reason clearly.

## 2. Distinguishing `Superseded`, `Failed`, `Cancelled`, and `Completed`

Do not collapse every job stopped prior to completion into one generic status. These statuses have distinct meanings:

| Status | Meaning | Interpretation |
|---|---|---|
| Completed | Job finished normally | Full results available per workflow |
| Failed | Job ended with errors | Failure requires analysis |
| Cancelled manually | User or operator explicitly cancelled | Record actor and reason |
| Cancelled by timeout | Deadline exceeded | Record timeout phase |
| Superseded by newer commit | A newer commit replaced the old job within the same scope | Old results still belong to old commit |
| Runner lost | Runner disconnected or terminated abruptly | Outcome may be indeterminate |
| Skipped | Workflow conditions prevented execution | No execution attempt |

A superseded job is not necessarily a test failure; it may simply have been cancelled because a newer commit arrived. However, if the job already detected failures prior to cancellation, those failures must still be preserved alongside artifacts and the superseded status.

Never reclassify a test failure as `superseded` merely because a new commit arrived after tests had already failed. Record both the attempt's test outcomes and the supersession event chronologically.

## 3. Scoping Which Jobs May Be Superseded

Not every new commit should cancel every running job. Policies must define a supersession group, typically based on:

- Repository and workflow/pipeline.
- Pull request number or branch/ref.
- Job type, e.g., unit tests, integration tests, preview build.
- Environment or resource pool used by the job.
- Job purpose: fast checks, release, migration, or deployment.

A new commit on pull request 42 may supersede pipelines validating pull request 42. It must never cancel a release tag's publish job or jobs belonging to other pull requests merely because they share the repository.

Distinguish branch refs from commit SHAs. A branch ref is a movable pointer to the current commit; a SHA is the immutable identifier of tested contents. Every job must record the exact SHA checked out and executed.

## 4. Pinning Jobs to Commit SHAs

A job must run on the exact commit that triggered it. Never allow checkout or subsequent scripts to fetch the latest branch `HEAD`, as Job A could accidentally run B's code while reporting results under A.

A workflow should:

1. Record the event payload and triggering commit SHA.
2. Check out that exact SHA.
3. Write the actual repository SHA into run metadata.
4. Tag test reports, logs, and artifact manifests with the SHA.
5. Include the SHA in artifact identity.
6. Verify whether the commit is still the requested revision before publishing branch/PR summary status.

GitHub Actions example:

~~~yaml
steps:
  - name: Checkout triggering commit
    uses: actions/checkout@v4
    with:
      ref: ${{ github.sha }}

  - name: Record source revision
    shell: bash
    run: |
      mkdir -p artifacts
      git rev-parse HEAD > artifacts/commit-sha.txt
      printf 'event_sha=%s\n' "$GITHUB_SHA" \
        >> artifacts/run-metadata.txt
~~~

This example applies to GitHub Actions. On other platforms, use the corresponding commit SHA from event/pipeline metadata. If the workflow checks out a pull request merge commit instead of the head commit, explicitly record that revision type in metadata.

## 5. Choosing an Appropriate Cancellation Policy

There are three main strategies:

| Strategy | How It Works | When Appropriate |
|---|---|---|
| Cancel immediately | Terminates old job as soon as a new commit arrives | Short jobs with no side effects or critical artifacts |
| Graceful cancellation | Stops new steps, collects diagnostics, cleans up, then exits | Integration tests, browser tests, resource-allocating jobs |
| Let finish | Lets the old job finish while marking it no longer latest | Nearly complete jobs, must-keep results, or high cancellation cost |

Strategies can be combined by job type. Fast lint and unit tests can usually cancel early. Integration tests need log collection and cleanup. Migrations, deployments, or operations with side effects must not be cancelled mid-flight unless safe rollback or resume is supported.

Policies must balance three factors: result freshness, runner cost, and evidence value. Do not enable `cancel-in-progress` across an entire workflow without evaluating each job.

## 6. Graceful Cancellation Workflow

An obsolete job can follow an orderly shutdown sequence:

1. Receive the supersession signal and log the event with the superseding commit.
2. Stop accepting new test cases or tasks.
3. Allow the active step to stop at a safe checkpoint.
4. Collect test reports, logs, process state, and dependency diagnostics.
5. Flush log collectors and upload generated artifacts.
6. Clean up resources owned by the old job.
7. Log a cleanup summary and any remaining resources.
8. Shut down processes/workers and mark the job superseded.

Not every job can finish all steps. If the runner is killed or loses network access, final artifacts may not upload. Therefore, stream logs and persist evidence periodically throughout the job instead of waiting until the final step.

## 7. Distinguishing Cancellation Request from Cancellation Completion

Sending a cancel signal does not mean processes and side effects have stopped. Multiple layers are involved:

- The CI server marks the run cancelled.
- The runner receives the stop signal.
- The shell or test process receives `SIGINT`/`SIGTERM`.
- Child processes or containers may still be running.
- In-flight API requests continue executing on servers.
- Asynchronous workers continue consuming messages.
- Cloud resources persist after the runner vanishes.

Record timestamps: `cancel_requested_at`, `cancel_acknowledged_at`, `process_stopped_at`, `cleanup_completed_at`, and `final_status`. If process termination cannot be confirmed, mark the outcome `incomplete`/`lost` and retain resource IDs for recovery.

Never treat a `cancelled` badge in the CI UI as proof that all child processes or external resources have been released.

## 8. Preserving Logs Continuously While Jobs Run

Continuously written logs survive even when a runner stops unexpectedly. Sources that should stream or flush periodically:

- Test runner stdout/stderr.
- Application logs.
- Container logs.
- Browser console and network summaries.
- Required database/broker diagnostics.
- CI step logs and worker lifecycle events.
- Resource usage and health state.

Use a log collector or size-bounded file rotation. Every log line should carry a timestamp and run/commit/worker metadata if possible. Never buffer all logs in memory to write only at job exit.

For logs that might hold secrets, redact before forwarding to storage. Never enable full wire-level debug logging in environments with sensitive data unless masking is verified.

## 9. Artifacts Must Have Immutable Identities

Never store artifacts solely under a branch name or `latest` path. Branches move to newer commits, and subsequent uploads can overwrite older evidence.

An artifact identity should include:

- Repository/project ID.
- Workflow/pipeline name and run ID.
- Commit SHA.
- Pull request or branch/ref.
- Job name and matrix dimensions if applicable.
- Attempt number.
- Artifact type and creation timestamp.

Example:

~~~text
ci-evidence/
  repository-A/
    pull-42/
      commit-8f31a2c/
        run-18420/
          integration-linux/
            attempt-1/
              run-metadata.json
              test-report.xml
              application.log
              dependency-state.json
              cleanup-summary.json
              artifact-manifest.json
~~~

If the same commit is rerun, `run ID` and `attempt` still distinguish separate executions. Never merge artifacts from two runs merely because their SHAs match.

## 10. Evidence-Linking Manifests

Each job should generate a manifest listing artifacts, origin, timestamps, checksums if needed, and upload status.

Example:

~~~json
{
  "repository": "repository-A",
  "ref": "refs/pull/42/merge",
  "commit_sha": "8f31a2c",
  "run_id": "18420",
  "job": "integration-linux",
  "attempt": 1,
  "status": "SUPERSEDED",
  "superseded_by": "b72c9e1",
  "cancel_reason": "NEWER_COMMIT",
  "artifacts": [
    {
      "name": "test-report.xml",
      "path": "integration/test-report.xml",
      "captured": true,
      "uploaded": true
    },
    {
      "name": "application.log",
      "path": "logs/application.log",
      "captured": true,
      "uploaded": true
    }
  ]
}
~~~

Manifests show investigators which artifacts truly exist and which were uncaptured or failed to upload. Never record dummy paths or mark `uploaded: true` before storage confirmation.

If artifacts live across multiple stores, manifests can reference object keys or artifact IDs. Avoid storing URLs with temporary credentials; use IDs or access-controlled internal paths.

CI concurrency mechanisms typically know which run was cancelled, yet do not automatically supply the superseding commit's SHA to the old process. If an exact `superseded_by` field is needed, an event handler or controller must record the link between the old run ID and the new SHA before or alongside issuing cancellation. Without an authoritative source, record `superseding_sha` as `unknown` and correlate afterward from event history; never infer it by reading branch `HEAD`, as newer commits may already have arrived.

## 11. Storing Test Outcomes and Cancellation Separately

A job may produce partial test results before being superseded. Store per-test execution outcomes separately from the aggregate job status.

Example:

| Test | Attempt Result | Job End State |
|---|---|---|
| TC-LOGIN-001 | Passed | Completed |
| TC-ORDER-014 | Failed | Failure recorded |
| TC-PAYMENT-006 | Not started | Did not run |
| TC-ASYNC-021 | Running at cancel | Interrupted |
| Overall job | Superseded | Replaced by newer commit |

Never turn unstarted tests into `failed`. Never convert tests that already failed into `skipped` merely because the job was later cancelled. In-flight tests need an `interrupted`/`cancelled` or `incomplete` status along with last checkpoint info.

If a framework writes a single XML report only at the end, attach an event listener or reporter that flushes per-test results as each test finishes so results are not lost on cancellation.

## 12. Cancelling Old Jobs Without Losing New Results

The commit SHA must key verification results. Commit A's results attach strictly to A. When Commit B arrives, CI may mark A superseded relative to current branch/PR state, without mutating A's historical records.

Before updating aggregate status:

1. Read the SHA the pipeline was created for.
2. Read the current SHA of the branch/PR or latest event.
3. If the SHAs differ, do not publish A as the latest result.
4. Keep A's check/run record bound to SHA A.
5. Record `superseded_by = SHA B`.
6. Let Pipeline B publish independent results for SHA B.

If two jobs finish nearly simultaneously, use compare-and-set or revision checks before updating a `latest` pointer. Never use a single mutable variable writable by every job, as an older job finishing late can overwrite the newer job's status.

## 13. Concurrency Example in GitHub Actions

GitHub Actions supports `concurrency` groups to limit runs/jobs within the same group. The example below applies at job level so stale integration jobs on the same pull request or ref can be superseded:

~~~yaml
jobs:
  integration:
    runs-on: ubuntu-latest
    concurrency:
      group: integration-${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
      cancel-in-progress: true

    steps:
      - name: Checkout triggering commit
        uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}

      - name: Run integration tests
        run: ./mvnw verify

      - name: Collect diagnostics
        if: ${{ always() }}
        run: ./scripts/collect-test-diagnostics.sh

      - name: Upload attempt evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: integration-${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}
          path: artifacts/
          if-no-files-found: warn
          retention-days: 14
~~~

Adapt this example to your actual workflow. Groups must distinguish workflows and branch/PR scopes; overly broad groups can inadvertently cancel unrelated jobs. Never apply this policy to deploy/release jobs whose side effects cannot be safely aborted.

`concurrency` groups coordinate pending/running runs only. Fields like `status=SUPERSEDED`, `superseded_by`, and `cancel_reason` in the illustrative manifest must be populated by an event handler/controller or orchestration step authorized to read the new commit event; they do not materialize automatically inside the old job's context merely from `cancel-in-progress`.

`always()` asks the collection/upload steps to attempt running after prior outcomes, yet does not guarantee uploads succeed if the runner is killed, loses connectivity, or is terminated immediately by the platform. Test cancellation behavior on your CI provider and maintain log streaming/remote evidence to minimize data loss.

## 14. When Not to Enable `cancel-in-progress`?

Certain jobs must finish or require bespoke shutdown workflows:

- Deployments actively shifting traffic or updating multiple resources.
- Database migrations with open transactions or schema changes.
- Packaging/signing jobs required for audit retention.
- Tests running on exclusive hardware or devices needing specialized shutdown commands.
- Jobs with irreversible external side effects.
- Jobs producing release/tag or compliance evidence.
- Jobs nearly finished whose rerun cost exceeds waiting.

In these cases, let the old job finish while marking it no longer `latest`, or require explicit checkpoints/compensation before stopping. Base the decision on operational safety and evidence value.

Never assume every new commit takes priority over an active release pipeline. Define scope and priority per workflow type.

## 15. Preserving Evidence When a Job Is Cancelled Mid-Run

Final artifacts may not exist if a job is cancelled mid-test. Reduce data loss via:

- Writing logs to disk and flushing periodically.
- Uploading intermediate reports after each suite or shard.
- Streaming logs to a collector external to the runner.
- Writing checkpoint metadata upon finishing each phase.
- Recording resource IDs immediately after allocation.
- Using a sidecar/agent to collect logs independently of the test process if supported.
- Updating a progressive manifest and finalizing it at stop time.

Each checkpoint should record `captured_at` and `phase`. If artifacts are partial, the manifest must indicate `partial=true` or `capture_status=INCOMPLETE`. Never present partial artifacts as complete reports.

For large suites, split by shard or suite so each slice writes independent artifacts. On cancellation, completed shards still preserve their evidence.

## 16. Finalizer Jobs and Always-Run Steps

A workflow may use a finalizer step to gather artifacts, record final statuses, and clean up after tests finish. This step should:

1. Run after test steps under platform-appropriate conditions.
2. Collect existing reports and logs.
3. Snapshot dependency states prior to teardown.
4. Record the cancellation reason and superseding SHA.
5. Clean up run-owned resources.
6. Upload artifacts and manifest.
7. Record finalizer status separately.

Do not run cleanup before diagnostics if cleanup deletes containers, queues, or databases needed for investigation. Never let finalizer errors overwrite the original test failure or cancellation reason; store them as separate results.

If the platform kills the whole job immediately, an in-job finalizer may never run. Rely on external collectors, artifact streaming, or an independent recovery job keyed off run metadata.

## 17. Cleaning Up Resources Owned by Old Jobs

Old jobs can leave behind containers, database namespaces, queues, subscriptions, cloud resources, files, or locks. Label/tag every resource with `run ID`, `commit SHA`, and `owner`.

Cleanup must delete only resources owned by the old job. Never match by project name or shared branch prefix if a newer job uses the same environment.

Procedure:

- Stop allocating new resources.
- Wait for active tasks to stop or reach a checkpoint.
- Collect diagnostics.
- Close consumers, connections, and subscriptions of the run.
- Delete resources by run ID or run namespace.
- Verify deletion state.
- Log remaining resources and cleanup errors.
- Set TTLs or hand off to a janitor if the runner cannot complete cleanup.

With Docker Compose, use a run-ID project name. With databases, use isolated schemas/tenants. With caches, use distinct prefixes. With cloud resources, attach owner and expiration tags. Never run global reset commands on shared environments.

## 18. Preventing Old Jobs from Overwriting the New Commit's Environment

Two jobs can overlap while cancellation is in progress. If both deploy previews to the same URL or write to the same database, the old job may finish its update after the new job.

Safeguards:

- Provision preview environments per PR or commit.
- Namespace resources per run.
- Attach generation/version numbers to updates.
- Verify the current SHA before publishing.
- Use leases or fencing tokens on shared resources.
- Allow only the single owning job to update `latest` pointers.
- Clean up by resource ID rather than shared names.

If a preview URL must stay stable per pull request, put updates behind a version-aware controller. The controller accepts updates only from the current revision; late completions from old jobs are rejected once generation numbers no longer match.

## 19. Preserving Completed Test Results Before Cancellation

Test reports can be recorded per test or per suite. When cancellation occurs:

- Preserve pass/fail outcomes of completed tests.
- Mark in-flight tests as `interrupted` or `incomplete`.
- Mark unstarted tests as `not started`/`skipped due to cancellation`.
- Record counts of executed, unstarted, and interrupted tests.
- Link every test result to commit SHA, run ID, and worker.
- Never auto-retry interrupted tests if the prior attempt left uncertain side effects.

If the framework writes XML only at completion, use a listener or reporter that flushes results per test. Build an aggregate manifest from received events. Never assume tests missing from the report passed.

## 20. Separating Old Commit Evidence from New Commit Evidence

When Commit B supersedes A, the two evidence sets answer different questions:

- A shows how far code at SHA A was tested before being superseded.
- B shows whether code at SHA B passed CI criteria.

Never mix logs, reports, or test results across two SHAs. You can present an aggregate view showing both runs, provided every artifact retains its source identity.

If B only updates a README, the team may still reuse select results from A under cache or test-impact policies. However, reused results must cite SHA A as their source and state a valid rationale; never pretend a fresh test ran on B.

## 21. Caches and Reusable Results

Caching build dependencies or test results saves time on new commits. Distinguish input caches from output evidence:

- Dependency caches are reusable when keys include lockfile/toolchain and compatibility factors.
- Build caches require keys covering compiler, flags, dependencies, and relevant source inputs.
- Test result caches must establish which tests are unaffected by the change.
- Failure artifacts from an old run are not caches substituting for new tests.
- Reused results must record source commit and cache key.

Never key caches solely by branch name if branches can alter dependencies or configuration. Use immutable keys and controlled fallbacks. Never reuse test results from an older SHA without dependency-graph proof that the test is unaffected.

## 22. Artifact Security and Retention

Logs and reports from old jobs may hold tokens, cookies, personal data, internal endpoints, or sensitive payloads. Retaining evidence does not mean keeping it indefinitely or exposing it broadly.

Define:

- Which artifacts are required for investigation and audits.
- Retention periods by run type and data sensitivity.
- Pre-upload redaction.
- Access controls by repository/project/team.
- Encryption at rest and in transit per platform policy.
- Expiration deletion procedures.
- Manifest flags showing whether artifacts expired or failed to upload.

Metadata and failure summaries can be retained longer than raw logs. When artifacts expire under retention, retain existence records, manifest checksums where allowed, and `expired` status so history stays intact.

## 23. Investigating a Superseded Old Job

When analyzing a job cancelled due to a new commit:

1. Identify repository, branch/PR, workflow, and run ID.
2. Verify the SHA checked out by the old job.
3. Identify the new SHA that superseded it.
4. Check `cancel_requested` and cancellation acknowledgement timestamps.
5. Inspect which tests completed, failed, or were interrupted.
6. Open the artifact manifest and inspect `captured`/`uploaded`/`partial` flags.
7. Cross-reference CI logs, test runner logs, and dependency logs.
8. Check for leftover resources and inspect the cleanup summary.
9. Distinguish failures occurring before cancellation from cancellation interruptions.
10. Link defects or follow-up items to the exact attempt.

If artifacts are missing, note which collector did not run or failed to upload. Never conclude a job had zero defects simply because the final report was never generated.

## 24. Checking Races Between New Commits and Completing Jobs

A common race condition: Job A finishes right as Commit B is pushed. CI receives both events nearly simultaneously.

Define rules to determine the latest revision from an authoritative source rather than completion timestamps alone. Before updating PR/branch status or deployment pointers:

- Compare the job's SHA against the current SHA.
- Check whether the run was superseded/cancelled.
- Use conditional/versioned updates if multiple jobs write to the same summary.
- Record results under the immutable SHA even when it is no longer latest.
- Never allow an old job to overwrite the `latest` pointer after a newer job.

Finishing later does not make an older commit newer. Revision identity must govern status-update authority.

## 25. Testing Supersession Policies

Cancellation policies should be tested as part of CI infrastructure. Create a test workflow with back-to-back commits or two jobs sharing a concurrency group.

Scenarios:

- New commit arrives while the old job is still queued.
- New commit arrives while tests are running.
- New commit arrives during artifact upload.
- Old job finishes right as the new commit arrives.
- Runner loses connection during cancellation.
- Cleanup fails or leaves resources behind.
- Two jobs try to update the `latest` status simultaneously.
- Two different pull requests run the same workflow.
- A release job and a PR job run concurrently.
- The old job has test failures before being superseded.

Verify that only scoped jobs cancel, unrelated jobs keep running, old artifacts are never overwritten, statuses map to exact SHAs, and old-job resources are cleaned up or recorded.

## 26. Operational Metrics to Track

| Metric | Meaning |
|---|---|
| Superseded job count | Number of jobs replaced by newer commits |
| Cancellation latency | Time from cancel request to process stopped |
| Graceful cancellation rate | Share of jobs completing diagnostics/cleanup before exiting |
| Evidence completeness | Share of jobs having all mandatory artifacts |
| Artifact upload failure rate | Rate of failed uploads or missing files |
| Orphan resource count | Resources remaining after cancellation |
| Wasted runner time | Runner time spent on obsolete jobs |
| Stale status update count | Attempts by old jobs to overwrite `latest` results |
| Cancellation cleanup duration | Time spent cleaning up old-job resources |

Define denominators clearly. For instance, evidence completeness can be computed over jobs that started execution; jobs superseded before runner assignment need no test reports. Slice by workflow, job type, runner pool, and pipeline stage to spot whether cancellation triggers too early or too late.

## 27. Common Mistakes

**Cancelling entire workflows by overly broad branch names:** unrelated jobs get killed. Scope concurrency groups by workflow and specific PR/ref.

**Checking out branch `HEAD` instead of event SHA:** jobs run new code while reporting under an old commit. Pin checkouts to immutable revisions.

**Saving artifacts only in the final step:** runner kills wipe all logs. Stream logs and upload checkpoints during execution.

**Using a `latest` artifact path:** new jobs overwrite old evidence. Key artifacts by SHA, run ID, and attempt.

**Treating `cancelled` as `failed`:** skews test metrics. Record cancellation reasons separately and preserve observed test outcomes.

**Treating `cancelled` as zero failures:** ignores tests that failed before cancellation. Save per-test results and timestamps.

**Treating `always()` as an absolute guarantee:** lost or killed runners can still drop uploads. Combine external collectors with log streaming.

**Cleaning up shared resources:** old jobs delete resources used by new jobs. Give every run its own namespace and owner tags.

**Old jobs updating `latest` status late:** old SHA results mask new SHA results. Verify SHAs and use conditional updates.

**Cancelling deploys/migrations mid-side-effect:** leaves environments half-modified. Design checkpoints, rollbacks, or let-finish policies.

**Deleting old artifacts immediately on new commits:** loses evidence for defects and audits. Apply policy-based retention.

**Ignoring cancellation races:** jobs can finish right when new commits arrive. Validate revisions before publishing.

## 28. Checklist for Handling Old Jobs on New Commits

**When Receiving a New Commit**

- [ ] Identify repository, workflow, branch/PR, and new commit SHA.
- [ ] Locate old jobs in the exact supersession group.
- [ ] Check whether the job type permits cancellation or requires let-finish.
- [ ] Record `superseded_by` and cancellation reason.
- [ ] Stop scheduling new tasks for the old job.
- [ ] Keep the new job bound to the new SHA.

**During Cancellation**

- [ ] Send controlled stop signals.
- [ ] Wait for checkpoints or cancellation acknowledgements within a timeout.
- [ ] Collect completed test outcomes and in-flight test statuses.
- [ ] Flush logs and build the artifact manifest.
- [ ] Upload retainable reports/logs/diagnostics.
- [ ] Clean up resources owned by the old run.
- [ ] Log remaining resources if cleanup does not finish.

**After Cancellation**

- [ ] Mark the old job `superseded`/`cancelled` with reason.
- [ ] Store artifacts keyed by commit SHA/run ID/attempt.
- [ ] Verify no artifacts were overwritten.
- [ ] Verify old jobs did not overwrite the new commit's `latest` status.
- [ ] Check for leftover resources, locks, processes, and subscriptions.
- [ ] Confirm the new pipeline runs on the exact new SHA.

**Periodically**

- [ ] Monitor cancellation latency and wasted runner time.
- [ ] Audit evidence completeness and upload failures.
- [ ] Audit orphan resources and stale status updates.
- [ ] Test cancellation race scenarios.
- [ ] Review concurrency groups and exceptions for releases/deployments.
- [ ] Audit retention, redaction, and artifact access permissions.

## 29. Operational Principles

Handling old jobs on new commits while preserving necessary evidence requires upholding these principles:

1. **Immutable revisions:** every job checks out and records the exact commit SHA that triggered it.
2. **Scoped supersession:** cancel old jobs only within the defined workflow/ref/resource group.
3. **Controlled cancellation:** stop new tasks, collect diagnostics, clean up, and exit cleanly when possible.
4. **Continuous evidence capture:** logs, reports, and checkpoints must not rely solely on a final step.
5. **Distinct artifact identities:** commit SHA, run ID, job, and attempt differentiate each evidence bundle.
6. **Unmixed statuses:** `superseded`, `failed`, `cancelled`, and `runner lost` carry distinct meanings.
7. **No overwrites by old jobs:** validate revisions and use conditional updates for `latest` statuses.
8. **Owner-scoped cleanup:** delete only resources created by the old run and record IDs of any leftovers.
9. **Controlled retention:** redact, restrict access, and retain artifacts per policy.
10. **Verified cancellation:** verify processes, resources, and artifacts after jobs stop.

When a new commit arrives, the old pipeline can stop consuming resources while the old commit's history stays intact. Every evidence bundle must identify the exact revision and attempt that created it; new commit results are recorded separately. That way, CI/CD prioritizes current state while keeping enough data to investigate failures, control cleanup, and trace job cancellation decisions.
