# Auto-Canceling Stale Pipelines and Preventing Duplicate Builds for the Same Change

In a repository with rapid consecutive commits, a pipeline for an older commit may still be building or testing when a newer commit is pushed. Continuing to run all pipelines forces runners to process obsolete work, increases queue times, and wastes CI/CD compute costs. Pushing to a branch that has an open merge request can also trigger both a branch pipeline and a merge request pipeline for the exact same commit.

GitLab provides two sets of controls for this: **auto-canceling obsolete pipelines/jobs** and **controlling pipeline creation sources to avoid duplicate pipelines**. `workflow:auto_cancel` combined with `interruptible` stops obsolete work safely; `workflow:rules` selects the right pipeline type to create. For requests originating from APIs or external systems, caller-side idempotency is also needed. These mechanisms serve different goals and should be designed together.

## 1. Stale Pipelines and Duplicate Pipelines Are Two Distinct Problems

| Situation | Example | Primary mitigation |
|---|---|---|
| Stale pipeline | Commit `A` is running tests when newer commit `B` is pushed to the same branch. | Auto-cancel redundant pipelines and `interruptible`. |
| Duplicate source pipelines | Pushing to a branch with an open MR triggers both a branch pipeline and an MR pipeline for the same commit. | `workflow:rules` and `CI_OPEN_MERGE_REQUESTS`. |
| Repeated pipeline creation requests | A webhook/API caller times out and retries POST, creating two pipelines for one business request. | Caller-side idempotency/deduplication, correlation ID, and persisting pipeline IDs. |
| Concurrent deployment jobs | Two pipelines deploy to `production` simultaneously. | `resource_group`, target-side locks, and release version checks. |

Canceling old pipelines does not prevent a new pipeline from being created twice. Conversely, eliminating duplicate branch/MR pipelines does not stop an old pipeline when a new commit arrives. Choose the right mechanism for each root cause.

## 2. Enabling Auto-Cancel for Stale Pipelines

GitLab includes an **Auto-cancel redundant pipelines** option in a project's CI/CD settings. When a new pipeline is created for the same branch, GitLab can automatically cancel older running pipelines that are no longer needed.

You can also configure pipeline-level behavior using `workflow:auto_cancel`:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible
```

`on_new_commit` controls how older pipelines are handled when a new commit arrives. Common modes:

| Value | Behavior |
|---|---|
| `conservative` | Auto-cancels an older pipeline only if no non-interruptible job has started running yet. This is the default behavior in GitLab configurations that support this option. |
| `interruptible` | Cancels running jobs marked `interruptible: true` even if a non-interruptible job has already started; non-interruptible jobs continue running. |
| `none` | Never auto-cancels older pipelines on new commits. |

This setting applies to pipelines created under the workflow. UI labels and locations vary by GitLab version; verify your instance version and the project's Auto-cancel redundant pipelines setting.

`workflow:auto_cancel` fields depend on your GitLab version. If an instance does not recognize this syntax or CI Lint reports an error, check documentation for your exact version and project settings before rolling it out broadly; do not assume newer configuration works on older GitLab Self-Managed versions.

## 3. Marking Jobs as Interruptible with `interruptible`

`interruptible` defines whether a job can be canceled when GitLab auto-cancels a redundant pipeline. The default is `false`, meaning the job is treated as non-interruptible.

Example:

```yaml
lint:
  stage: test
  interruptible: true
  script:
    - ./ci/lint.sh

unit_tests:
  stage: test
  interruptible: true
  script:
    - ./ci/unit-test.sh

publish_release:
  stage: release
  interruptible: false
  script:
    - ./ci/publish-release.sh
```

Lint and unit tests can safely restart from scratch on a new commit, making them good fits for `interruptible: true`. Publishing a release has side effects and may already be writing to a registry, so it should be non-interruptible or run only on protected tags under a dedicated release workflow.

Do not mechanically mark every job as interruptible. Before allowing cancellation, ask: if stopped mid-flight, could this job leave behind inconsistent state, locked resources, a partial migration, or a broken release?

### Choosing Values by Job Type

| Job type | Typical suitable value | Reason |
|---|---|---|
| Lint, unit tests, static analysis | `true` | Safe to rerun on a new commit; typically produces no lasting side effects. |
| Temporary build artifacts | `true` if workspace/artifacts can be discarded and rebuilt | Newer pipeline can rebuild from newer source. |
| Integration tests with ephemeral environments | `true` if teardown is safe | Ensure canceled jobs still clean up resources or resources expire automatically. |
| Safely repeatable staging deploy | Depends on design; often `true` if idempotent with guards | Mid-flight cancellation must support status detection and recovery. |
| Database migrations, release publishing, artifact signing | Usually `false` | Side effects need to complete or be handled in a controlled manner. |
| Production deploy | Usually `false`, paired with protected environments and release workflows | Prevents a new commit from abruptly cutting off production operations. |

`interruptible: false` is not a lock against stale deployments. Under `on_new_commit: interruptible`, a non-interruptible job in an older pipeline can still keep running. Therefore, deploy jobs still need commit-freshness checks, protected release refs, or target-side orchestration controls.

## 4. `conservative` vs. `interruptible` in Practice

Suppose a pipeline has three sequential jobs: `lint`, `deploy_preview`, and `integration_test`.

```yaml
stages:
  - lint
  - deploy
  - test

lint:
  stage: lint
  interruptible: true
  script:
    - ./ci/lint.sh

deploy_preview:
  stage: deploy
  interruptible: false
  script:
    - ./ci/deploy-preview.sh

integration_test:
  stage: test
  interruptible: true
  script:
    - ./ci/integration-test.sh
```

If an older pipeline has already started `deploy_preview` when a new commit arrives:

- With `on_new_commit: conservative`, the older pipeline is not auto-canceled because an `interruptible: false` job has already started.
- With `on_new_commit: interruptible`, running interruptible jobs can be canceled; `deploy_preview` continues because it is marked `false`.
- With `on_new_commit: none`, GitLab does not auto-cancel the older pipeline on new commits.

This shows that `interruptible` is a per-job safety policy, not a guarantee that only one pipeline exists. If you need older pipelines stopped completely, make side-effect jobs safely interruptible or handle cancellation at the deploy/orchestrator layer.

## 5. Canceling Remaining Jobs When a Pipeline Fails

GitLab can automatically cancel remaining jobs once a job causes the pipeline to fail via `workflow:auto_cancel:on_job_failure`:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible
    on_job_failure: all
```

`on_job_failure: all` tells GitLab to cancel remaining jobs when a job fails according to the feature's rules. This saves resources when a mandatory check fails and costly downstream jobs no longer add value. `none` disables auto-cancellation on failure.

Do not enable full cancellation if your pipeline relies on post-failure log collection, reporting, or cleanup jobs. You can use `when: always` for appropriate report/cleanup jobs, though you should verify exact behavior on your GitLab version and design dependencies so cleanup jobs are not unintentionally dropped.

`on_job_failure` does not replace `allow_failure`. A job with `allow_failure: true` will not mark the pipeline failed in the way policy gates expect. For mandatory checks, keep `allow_failure: false`.

## 6. Avoiding Simultaneous Branch and Merge Request Pipelines

Pushing a change to a branch with an open merge request can trigger two pipelines:

1. A branch pipeline with `CI_PIPELINE_SOURCE == "push"`.
2. A merge request pipeline with `CI_PIPELINE_SOURCE == "merge_request_event"`.

Both pipelines can run identical lint/test suites on the same commit, doubling time and compute spend. If your team uses MR pipelines as the primary validation flow once an MR exists, use `workflow:rules` to suppress duplicate branch pipelines.

Example configuration:

```yaml
workflow:
  rules:
    # Allow merge request pipelines.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # When a branch already has an open MR, skip the branch push pipeline.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Allow branch pipelines when no MR is open yet.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

    # Allow tag release pipelines.
    - if: '$CI_COMMIT_TAG'

    - when: never
```

Rule order is critical. The `merge_request_event` rule must be evaluated before the rule excluding branch pipelines. The exclusion rule includes `CI_PIPELINE_SOURCE == "push"` so it drops only push-triggered branch pipelines; scheduled, API, or trigger pipelines on a branch with an open MR remain governed by their own rules. `CI_OPEN_MERGE_REQUESTS` indicates associated open MRs, while `CI_COMMIT_BRANCH` scopes the rule to branch pipelines.

For GitLab to create MR pipelines, the root `.gitlab-ci.yml` must contain rules matching `CI_PIPELINE_SOURCE == "merge_request_event"`. After adding workflow rules, test MR pipelines, branch push pipelines, tag pipelines, and any other sources your project uses.

## 7. Explicitly Selecting Pipeline Sources

`workflow:rules` decides whether a pipeline is created; `job rules` decide which jobs appear inside a created pipeline. You can explicitly whitelist allowed sources:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && !$CI_OPEN_MERGE_REQUESTS'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - when: never
```

This example permits MR pipelines, branch pushes without open MRs, tag pushes, schedules, and downstream multi-project pipelines. If your project uses web, API, or trigger pipelines, add those sources deliberately. Avoid appending a broad `when: always` fallback at the end, as it can spawn pipelines for unintended sources.

| `CI_PIPELINE_SOURCE` | Source | Common decision |
|---|---|---|
| `push` | Branch or tag push | Allow specific branches/tags conditionally. |
| `merge_request_event` | Merge request pipeline or merge train | Allow if MR pipelines are the primary check flow. |
| `schedule` | Scheduled pipeline | Allow for periodic maintenance or scans. |
| `web` | Manual UI trigger | Allow when operationally needed. |
| `api` | Pipelines API | Verify caller permissions and parameters. |
| `trigger` | Pipeline trigger token | Allow only for defined integrations. |
| `pipeline` | Multi-project downstream pipeline | Use when triggered intentionally by another project. |
| `parent_pipeline` | Child pipeline within the same project | Allow when parent-child pipelines are configured. |

Do not accidentally block scheduled, API, or downstream pipelines just to reduce duplicates. Explicitly document which pipeline sources are valid for the project.

## 8. Be Careful with Job-Level `rules`

`workflow:rules` governs only pipeline creation. A valid pipeline can still run duplicate or unwanted jobs if job-level rules are inconsistent.

Example job running on both pushes and MRs:

```yaml
unit_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/unit-test.sh
```

If `workflow` suppresses branch pipelines when an MR exists, this job runs only in the chosen pipeline. However, if another job uses `when: always` or overly broad rules, it can still show up in pipeline types your team did not intend.

Guidelines:

- Use `workflow:rules` as the central policy for pipeline sources.
- Use job `rules` to control execution conditions by source, ref, path, or variables.
- Rules are evaluated top-to-bottom; GitLab applies the first match.
- Avoid mixing legacy `only/except` with `rules` in the same pipeline unless you fully understand their interaction.
- Avoid ending job rules with `when: always` unless the job should run on every pipeline source.
- Standardize source conventions across lint/test/build jobs so jobs do not pick conflicting pipeline types.

## 9. Preventing Duplicate Pipelines from APIs, Webhooks, or External Systems

`workflow:rules` cannot stop an external caller from sending two pipeline-creation requests. For instance, a webhook may retry after a timeout, or a scheduler may resend a POST request because it missed the response even though GitLab already created the pipeline.

Design callers to be idempotent:

1. Generate a unique `correlation_id` for each business request.
2. Persist request state before calling GitLab.
3. Pass the correlation ID into the pipeline as a non-sensitive input/variable.
4. Upon receiving HTTP 201, store the returned pipeline ID and URL.
5. If a request times out, query by request/correlation ID before issuing another POST.
6. Use locks or unique constraints in the orchestrator so two pipelines cannot be spawned for one request.
7. When retries are necessary, bound retry attempts and apply backoff.

Do not assume pipeline-creation endpoints provide built-in idempotency keys across all versions. If a caller receives no response, the pipeline may already have been created; immediately resending POST can spawn a second pipeline.

Do not deduplicate solely by commit SHA in every case. The same commit might legitimately require MR validation, a release tag pipeline, a scheduled security scan, or a downstream pipeline for different purposes. Deduplication keys should combine business dimensions such as project, ref, SHA, source, pipeline purpose, and correlation ID.

## 10. Using `resource_group` to Prevent Concurrent Deployments

`resource_group` prevents jobs sharing the same group name from running concurrently within the same project. Example:

```yaml
deploy_staging:
  stage: deploy
  resource_group: staging
  script:
    - ./ci/deploy.sh staging

deploy_production:
  stage: deploy
  resource_group: production
  script:
    - ./ci/deploy.sh production
```

Two production deploy jobs from different pipelines will queue under the resource group rather than run simultaneously. However, `resource_group` **does not prevent pipelines from being created**, does not merge two pipelines, and does not guarantee the newest job always runs first.

GitLab supports queue process modes for resource groups, such as `unordered`, `oldest_first`, `newest_first`, and `newest_ready_first`. Process mode is configured on the resource group via API, not simply by setting `resource_group` in YAML. When using `newest_first` or `newest_ready_first`, deploy scripts must be idempotent and check versions/commits so an older job cannot overwrite a newer state.

If deployments come from sources outside GitLab as well, add locks or concurrency controls on the target system; resource groups coordinate GitLab jobs only within their supported scope.

## 11. Preventing Old Pipelines from Deploying After New Ones

A dangerous scenario occurs when an older pipeline has an `interruptible: false` deploy job, so it keeps running even after a newer commit is pushed. If the newer pipeline deploys first or later, the older version can overwrite the newer version.

Mitigations:

- Deploy to production only from protected tags/releases, not automatically on every branch push.
- Use `resource_group` to serialize deployments to the same environment.
- Before applying a release, verify that the current ref/commit is still an authorized deployment version.
- Use immutable manifests/image digests and track release sequences/versions.
- Make deploy scripts idempotent; reject deployment if the release sequence is older than what is currently running.
- If a job is canceled mid-flight, include a state-reconciliation step on the next run.

Example script-level guard (exact API endpoints and auth depend on your instance):

```bash
CURRENT_SHA="$(./ci/get-deployed-source-sha.sh production)"
if ./ci/is-release-older.sh "$CI_COMMIT_SHA" "$CURRENT_SHA"; then
  echo "Refusing to deploy an older commit"
  exit 1
fi

./ci/deploy-by-digest.sh "$IMAGE_REF"
```

`is-release-older.sh` must compare using a release sequence or defined commit ancestry; commit SHAs cannot be compared lexicographically. For active branches, you can query the branch's current commit via the GitLab API and verify it still equals `CI_COMMIT_SHA` right before deploying. For production, protected release tags and approval workflows are generally easier to govern.

## 12. Combined Example Configuration

The example below enables MR pipelines, keeps branch pipelines only when no MR exists, auto-cancels obsolete checks, and keeps production deployment inside a controlled release flow:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible
    on_job_failure: all
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_TAG'
    - when: never

stages:
  - verify
  - build
  - deploy

lint:
  stage: verify
  interruptible: true
  script:
    - ./ci/lint.sh

unit_tests:
  stage: verify
  interruptible: true
  script:
    - ./ci/unit-test.sh

build:
  stage: build
  interruptible: true
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

deploy_preview:
  stage: deploy
  interruptible: true
  resource_group: preview
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/deploy-preview.sh dist/

deploy_production:
  stage: deploy
  interruptible: false
  resource_group: production
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - ./ci/deploy-production.sh dist/
```

This is an illustrative configuration. In a real project, verify:

- The root `.gitlab-ci.yml` includes the MR rule to generate merge request pipelines.
- `on_new_commit: interruptible` is supported by your GitLab instance version.
- Jobs marked interruptible leave no unrecoverable side effects.
- `deploy_preview` can be canceled safely or includes cleanup/reconciliation.
- Production deploys run only on protected tags and protected environments; non-interruptible jobs are not mistaken for stale-deployment protection.
- Artifacts are produced by the build job and passed properly via `needs` if used; the example can add `needs` matching the actual DAG.
- `on_job_failure: all` does not break required reporting or cleanup jobs.

## 13. Testing Cancel and Duplicate Behavior Before Rollout

Do not simply read YAML and assume GitLab will create exactly one pipeline. Test representative scenarios on a sandbox project or a branch with no production side effects.

| Scenario | Expected outcome |
|---|---|
| Push commit A, then push commit B while tests run | Interruptible jobs in pipeline A are canceled per policy; pipeline B runs. |
| Push commit B after a non-interruptible job started under `conservative` | Pipeline A is not fully auto-canceled. |
| Push commit B with `on_new_commit: interruptible` | Interruptible jobs in A are canceled; non-interruptible job continues. |
| Push to a branch with an open MR | Only the MR pipeline runs if workflow is configured as in the example. |
| Push to a branch without an open MR | Branch pipeline runs. |
| Push a protected Git tag | Tag pipeline runs and can create release jobs. |
| Trigger a scheduled run | Runs only if workflow allows the `schedule` source. |
| Webhook resends the same correlation ID | Caller locates the processed request and does not spawn a duplicate pipeline. |
| Two pipelines deploy to production | Resource group queues jobs; deploy script verifies release version before mutating state. |
| Mandatory job fails | Remaining jobs are canceled if `on_job_failure: all` applies; properly designed reports/cleanup still run. |

Inspect the pipeline graph, job statuses, `CI_PIPELINE_SOURCE`, commit SHAs, cancellation reasons, and deployment history. Do not measure success solely by fewer pipelines; necessary MR pipelines, scheduled scans, and release pipelines must still run.

## 14. Common Mistakes

| Symptom | Common cause | Fix |
|---|---|---|
| Old pipelines keep running after a new push | Auto-cancel is disabled, `on_new_commit: none`, or a non-interruptible job already started under conservative mode. | Check project settings, workflow config, and `interruptible`. |
| Test jobs get canceled mid-run | Jobs are marked interruptible and a new pipeline was created. | Use only for safely repeatable jobs; ensure test environments are cleaned up. |
| Old deploy continues after a new commit | Deploy job with `interruptible: false` is not canceled. | Use protected release flows, resource groups, and release-version guards. |
| Every push spawns two pipelines | Both branch and MR pipelines are permitted. | Use `workflow:rules` with `CI_OPEN_MERGE_REQUESTS`. |
| MR pipelines disappear after adding workflow | `merge_request_event` rule is missing or blocked by an earlier rule. | Check workflow rule ordering and root `.gitlab-ci.yml`. |
| Tag/schedule/API pipelines disappear | Workflow permits only branch/MR sources. | Add explicit rules for valid sources. |
| Webhook retries spawn duplicate pipelines | Caller resends POST after timeout without checking prior requests. | Implement correlation IDs, locks, and caller-side deduplication. |
| Resource group still creates multiple pipelines | Resource groups serialize jobs, not pipeline creation. | Combine with workflow rules or caller-side idempotency. |
| Cleanup jobs do not run after failure | `on_job_failure: all` cancels remaining jobs. | Design dedicated cleanup and verify GitLab version behavior; use external cleanup if needed. |

## 15. Key Takeaways

Auto-canceling stale pipelines and preventing duplicate pipelines require two layers of configuration. `workflow:auto_cancel:on_new_commit` paired with `interruptible` safely halts older repeatable jobs; `workflow:rules` picks the right pipeline type—typically preferring MR pipelines when a branch has an open merge request and suppressing duplicate branch pipelines. For API/webhook triggers, use correlation IDs and caller-side idempotency because POST retries can create duplicate pipelines. `resource_group` serializes deployments yet does not stop pipelines from being created. Jobs with side effects—such as publishing, migrations, and production deployments—need dedicated rules, release-version checks, and recovery mechanisms so older commits never overwrite newer versions.
