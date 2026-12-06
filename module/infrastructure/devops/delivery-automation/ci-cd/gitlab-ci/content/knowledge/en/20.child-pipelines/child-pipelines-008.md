# Managing cancellations, retries, and partial failures in pipeline chains

Hierarchical pipelines break a large CI/CD workflow into a parent pipeline and multiple child pipelines by application, service, or task group. While this organization makes configurations easier to manage, it introduces operational scenarios: one child pipeline may fail while another has already succeeded; a user might cancel the parent pipeline while child pipelines are still running; a job may need retrying after a runner outage; or a retry might repeat an action that already produced external side effects.

This lesson belongs to the **Child Pipelines** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on managing cancellations, retries, and partial failures across parent-child pipeline chains while ensuring release status accurately reflects real outcomes.

## Objectives

After this lesson, you will be able to:

- Explain how trigger job status and child pipeline status affect the parent pipeline.
- Choose `strategy: mirror` or `strategy: depend` to wait for and receive child pipeline results.
- Cancel parent/child pipelines and understand the impact on running jobs.
- Configure automatic cancellation of redundant pipelines using `interruptible` and `workflow:auto_cancel`.
- Retry jobs after recoverable infrastructure failures without blindly retrying product defects.
- Handle multiple child pipelines when only a subset fails.
- Design deployment steps to be safe against retries, cancellations, and concurrency.
- Investigate inconsistent states across trigger jobs, parent pipelines, and child pipelines.

## 1. Statuses in a parent-child pipeline chain

In GitLab, a parent job uses `trigger` to create a child pipeline. This job is commonly called a *trigger job* or *bridge job*. Parent and child pipelines maintain their own statuses, while the trigger job's status can link the two pipelines.

Example of a parent pipeline creating two child pipelines for two services:

```text
Parent pipeline
  ├── trigger_api  ─────> Child pipeline: API
  └── trigger_web  ─────> Child pipeline: Web
```

Each child pipeline has its own jobs, stages, runners, and artifacts. The parent pipeline orchestrates creating child pipelines and can wait for their results before proceeding to subsequent steps.

Common statuses:

| Component | Status | Meaning |
| --- | --- | --- |
| Trigger job | Pending/running | Waiting for bridge processing or creating the downstream pipeline |
| Trigger job | Success | Trigger job finished; without a waiting strategy configured, this may only mean the child pipeline was created |
| Trigger job | Failed | Downstream creation failed or downstream failure propagated to the trigger job |
| Trigger job | Canceled | Trigger job or downstream was canceled in a way reflected back to the bridge |
| Child pipeline | Running | Jobs inside the child pipeline are executing |
| Child pipeline | Failed | A mandatory job failed or the pipeline could not complete successfully |
| Parent pipeline | Failed | A mandatory parent job, including a trigger job waiting on a child, failed |

The critical distinction is between **creating a child pipeline** and **a child pipeline completing successfully**. Without configuring a waiting strategy, the trigger job can finish right after the child pipeline is created; the parent pipeline will not automatically reflect failures occurring later in the child pipeline.

## 2. Using `strategy` to receive child pipeline results

In a trigger job, `trigger:strategy` determines whether the trigger job waits for the downstream pipeline and how downstream status propagates back to the parent.

### Without declaring strategy

```yaml
trigger_api:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
```

Without a waiting strategy, the trigger job typically succeeds as soon as the child pipeline is created. The parent pipeline can advance to the next stage while the child pipeline is still running. This suits cases where the parent only launches asynchronous work and does not need to base decisions in the same flow on the child's outcome.

If the parent must block publishing or deployment until the child pipeline finishes, choose an appropriate waiting strategy.

### `strategy: mirror`

```yaml
trigger_api:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: mirror
```

`mirror` waits for the downstream pipeline to complete and mirrors its status onto the trigger job. The trigger job assumes the corresponding status of the child pipeline, ensuring subsequent parent stages proceed only after the child pipeline ends.

`mirror` is supported starting in GitLab 18.2. It is the preferred choice when your organization's GitLab version supports it because it reflects downstream status more accurately, including scenarios where a manual job is blocking the pipeline.

### `strategy: depend`

```yaml
trigger_api:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: depend
```

`depend` also waits for the downstream pipeline to finish before marking the trigger job successful or failed. It is an older mechanism. GitLab discourages using `depend` for new configurations when `mirror` is available, because how certain manual job states and downstream states are handled may not be reflected as accurately as expected.

### Comparison

| Configuration | Does parent wait for child? | Does child result affect trigger job? | When to use |
| --- | --- | --- | --- |
| No strategy | Does not wait for child completion | Not based on child's final outcome | Only launching downstream asynchronously |
| `strategy: depend` | Yes | Yes, with limitations on certain manual states | Compatibility with older configurations |
| `strategy: mirror` | Yes | Yes, mirrors downstream status | Preferred choice on GitLab 18.2+ |

Check your GitLab instance version before using `mirror`. If the instance does not support it yet, use `depend` and test manual job behavior carefully, or design workflows compatible with the running version.

## 3. Canceling parent and child pipelines

When a user cancels a parent pipeline in the GitLab UI or via API, running parent jobs are instructed to stop. In a parent-child relationship, canceling the parent pipeline also cancels child pipelines in that chain. Runners take time to handle stop signals; a hung process or unresponsive executor may not terminate immediately.

When a child pipeline is canceled directly, downstream status is reflected back to the trigger job if the trigger job is waiting with `strategy: mirror` or `depend`. If the parent does not wait on the child, the trigger job may have already finished earlier and will no longer reflect a subsequent cancellation.

Before canceling, determine:

- Which pipeline is running: parent, child, or an independent pipeline.
- Which child pipelines belong to the selected parent.
- Whether deployment jobs or external write operations are currently running.
- Whether jobs are marked `interruptible`.
- Whether canceling could leave half-finished deployments or temporary resources needing cleanup.

Canceling a pipeline is not a rollback. If a job already updated an external system before receiving the stop signal, that operation may already have taken effect. A dedicated rollback or reconciliation procedure is required to return the system to the desired state.

## 4. Safe job cancellation with `interruptible`

`interruptible` specifies whether a job can be canceled when GitLab auto-cancels redundant pipelines in certain scenarios, such as a new commit arriving on the same ref when auto-cancel configuration permits it.

Test/lint jobs typically suit `interruptible: true`:

```yaml
unit_tests:
  stage: test
  interruptible: true
  script:
    - ./ci/run-tests.sh
```

Deploy jobs may require `interruptible: false` to avoid being automatically stopped mid-way through updating an environment:

```yaml
deploy_staging:
  stage: deploy
  interruptible: false
  environment:
    name: staging
  script:
    - ./ci/deploy-staging.sh
```

`interruptible: false` does not prevent authorized users from manually canceling a pipeline; it primarily governs redundant pipeline auto-cancellation behavior. If a deployment is manually canceled, verify the target system's state afterward.

Set `interruptible: true` only when a job can stop safely or be re-run without corrupting data. Jobs generating temporary reports or running tests are usually suitable. Jobs publishing packages, migrating databases, or updating production require careful assessment.

## 5. Auto-canceling redundant pipelines on new commits

When developers push multiple commits in quick succession, an older pipeline may still be running even though a newer pipeline has been created. GitLab supports `workflow:auto_cancel:on_new_commit` to manage this situation.

Example:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - test
  - child
  - deploy

fast_tests:
  stage: test
  interruptible: true
  script:
    - ./ci/test-fast.sh

deploy_staging:
  stage: deploy
  interruptible: false
  script:
    - ./ci/deploy-staging.sh
```

Main modes:

| Value | General behavior |
| --- | --- |
| `conservative` | Default mode in many configurations: cancels the old pipeline only if no non-interruptible job has started running yet |
| `interruptible` | Cancels interruptible jobs of the old pipeline when a new pipeline arrives; non-interruptible jobs can continue |
| `none` | Disables auto-cancellation on new commits |

If child pipelines have their own configurations, verify auto-cancel behavior across both parent and child for your GitLab version. Do not assume a single `interruptible: true` job automatically cancels every child pipeline in all configurations.

## 6. Canceling remaining jobs after a failure

A pipeline can continue running other jobs after one job fails, depending on stages, `needs`, `when`, `allow_failure`, and pipeline settings. For resource-intensive pipelines with parallel branches, you may want to stop running jobs once a mandatory failure guarantees the final result cannot succeed.

GitLab supports `workflow:auto_cancel:on_job_failure` on versions with this feature:

```yaml
workflow:
  auto_cancel:
    on_job_failure: all
```

`all` instructs GitLab to cancel running jobs in the pipeline when a job fails. `none` can be used to disable this auto-cancel behavior. Verify your GitLab version and test in a sandbox project before enabling it, especially for pipelines with cleanup jobs, artifact uploads, or steps with side effects.

Auto-cancellation on job failure does not replace error handling inside scripts. If a job already created temporary resources or started an external operation, appropriate cleanup/rollback mechanisms are needed. A canceled job may not execute the rest of its `script`; do not rely on a cleanup command at the end of a script as the sole mechanism.

## 7. Retrying jobs on recoverable errors

Retrying re-runs a job after it fails. This is useful for transient infrastructure errors, such as runner failures or brief GitLab API connectivity interruptions. Retries do not fix logic bugs in code, deterministic test failures, or misconfigurations.

Example retrying up to twice when a runner hits a system failure:

```yaml
integration_tests:
  stage: test
  script:
    - ./ci/integration-tests.sh
  retry:
    max: 2
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
```

`max: 2` is the maximum number of retries after the first run. `when` limits which failure types are retried. Failure reason names must be supported by your running GitLab version.

Do not configure broad retries for all `script_failure` events when scripts can fail due to tests or application bugs. Re-running does not change the root cause; it wastes resources and can mask flaky failures.

### Choosing which failures to retry

| Failure group | Auto-retry? | Reason |
| --- | --- | --- |
| Runner system failure | Usually suitable | Runners or executors can experience transient outages |
| Infrastructure stuck/timeout | Potentially suitable after root-cause check | May result from overloaded runners or temporary scheduler stalls |
| Transient API/network failure | Potentially suitable if operation is safe | External services may recover |
| Unit test assertion failure | Usually no | Typically a product or test bug |
| Compile error or invalid YAML | No | Code/configuration must be fixed |
| Security/quality gate failure | Do not auto-retry to bypass findings | Findings must be remediated or formally excepted |
| Deployment failure after partial writes | Only if operation is idempotent and controlled | Retries can produce duplicate side effects |

## 8. Retrying jobs inside a child pipeline

Jobs in a child pipeline can declare `retry` just like standard jobs:

```yaml
# services/api/.gitlab-ci.yml
stages:
  - test

api_tests:
  stage: test
  script:
    - ./ci/test-api.sh
  retry:
    max: 2
    when:
      - runner_system_failure
```

If the job fails due to a runner system failure, GitLab retries it per the policy. When retries finish, the child pipeline's status is re-evaluated based on job results and remaining mandatory conditions.

Operators can also manually retry a failed job from the GitLab UI if authorized. Retrying one job re-runs only the selected job; it does not automatically re-run preceding successful jobs. If the job relies on artifacts from an earlier job that have already expired or become unavailable, retrying may fail due to missing inputs. In that case, re-run the artifact-producing job or recreate the child pipeline following proper procedures.

After retrying a job in a child pipeline, check:

- Whether the new job ran on the right commit and configuration.
- Whether input artifacts/reports are still available and belong to the right pipeline.
- Whether the parent trigger job reflected the updated downstream status.
- Whether the parent pipeline needs to resume/retry the bridge job or launch a new pipeline given the current state.

Do not assume every parent state recovers identically after retrying a job in a child; verify bridge job and parent pipeline behavior on your actual GitLab version.

## 9. Retrying trigger jobs and recreating child pipelines

A trigger job differs from a standard test job. It creates a downstream pipeline. When retrying a trigger/bridge job, GitLab may create a brand-new downstream pipeline rather than merely resuming the old child pipeline. Therefore, before retrying a bridge job, inspect the existing child pipeline and any side effects that already occurred.

Parent example:

```yaml
trigger_api:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: mirror
```

If the child pipeline already ran a deploy or publish job before failing, retrying the bridge job can launch a new downstream run. Before doing so, determine:

1. Which job the previous child pipeline reached.
2. Whether artifacts/packages were already published.
3. Whether target systems were partially updated.
4. Whether a new run might repeat migrations, releases, or write operations.
5. Whether rollback or state cleanup is needed before re-running.

When the failure is isolated to a single test job in the child pipeline, retrying that specific job usually consumes fewer resources than recreating the entire child pipeline. When the failure stems from configuration or input issues affecting the entire child pipeline, launching a new pipeline after fixing the root cause may be more appropriate.

## 10. Handling partial failures across multiple child pipelines

A parent pipeline can launch multiple child pipelines in parallel. One service's tests might pass while another's fail. Define which children are mandatory and which can fail without blocking the entire release.

Example:

```yaml
stages:
  - child
  - release

api_pipeline:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: mirror
  allow_failure: false

docs_pipeline:
  stage: child
  trigger:
    include:
      - local: docs/.gitlab-ci.yml
    strategy: mirror
  allow_failure: true

release_bundle:
  stage: release
  script:
    - ./ci/package-release.sh
```

In this example:

- `api_pipeline` is a mandatory child pipeline. If it fails, the trigger job fails and the release does not run.
- `docs_pipeline` is an optional child pipeline. `allow_failure: true` lets the parent proceed even if this child fails.
- `release_bundle` sits in a later stage so it waits for trigger jobs in the `child` stage to finish; failures on the optional bridge are permitted via `allow_failure`.

Set `allow_failure: true` only for genuinely optional child pipelines. If tests, scans, or security checks are mandatory conditions, never turn the bridge job optional just to let the parent pipeline turn green when a child fails.

### Partial failure decision table

| Child outcome | Role | Parent handling |
| --- | --- | --- |
| Child succeeds | Mandatory | Allow subsequent stages to proceed |
| Child fails | Mandatory | Parent fails; halt release/deployment |
| Child fails | Optional | Can proceed if bridge job has `allow_failure: true` and risk is accepted |
| Child canceled | Mandatory | Treat as incomplete; do not release |
| Child canceled | Optional | Proceed only if workflow allows ignoring that result |
| Child not created | Mandatory | Trigger job fails or gate must detect missing pipeline |

Do not simply count how many child pipelines succeeded. Inspect each child by its role and mandatory criteria. For example, a passing API pipeline cannot compensate for a failing mandatory security scan.

## 11. Distinguishing allowed job failures from pipeline failures

Inside a child pipeline, a job with `allow_failure: true` can fail without failing the child pipeline under normal rules. In that case, the child pipeline can finish with success and the trigger job mirrors a successful status.

Example of an optional warning job:

```yaml
non_blocking_lint:
  stage: quality
  script:
    - ./ci/experimental-lint.sh
  allow_failure: true
```

This suits experimental checks or non-blocking warnings. Do not apply it to tests, security gates, or release checks that the organization requires to pass.

Note that `allow_failure` can be set on the trigger job in the parent or on a job inside the child. The two placements mean different things:

- `allow_failure` inside the child applies to that job and affects how the child pipeline aggregates its status.
- `allow_failure` on the trigger job determines whether the parent accepts failure of the downstream bridge.

Place it accurately according to policy. Do not use `allow_failure` on a bridge to hide a mandatory child pipeline failure.

## 12. Manual jobs in child pipelines and waiting states

A child pipeline can contain manual jobs, such as a staging deployment or release approval step. With `strategy: mirror`, the trigger job reflects downstream status, including waiting for a manual job if it is blocking. The parent pipeline can remain in a waiting state until the manual job is executed or the pipeline is canceled.

Example:

```yaml
deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy-staging.sh
  when: manual
  allow_failure: false
```

`allow_failure: false` makes the manual job a blocking step. If a manual job has `allow_failure: true`, it can act as an optional step and the child pipeline may be considered successful even if no user runs that step.

`strategy: depend` can handle manual statuses differently from `mirror`; this is one reason GitLab recommends `mirror` when supported. Test pending, play, cancel, and failure scenarios in a sandbox project before applying them to release workflows.

## 13. Retries and side effects: ensuring idempotency

Retries are safest when re-running the same job produces no duplicate side effects. An idempotent operation can be executed multiple times while leaving the final state identical to running it once.

Examples:

- Running unit tests can be retried because they typically do not mutate external systems.
- Building artifacts into a job-specific directory can be re-run if outputs are freshly created and keyed by commit.
- Uploading packages requires version and checksum controls to avoid unwanted package overwrites.
- Deployments must inspect current state, use release IDs/idempotency keys, and support rollback.
- Database migrations must be designed to be safe on re-run; do not auto-retry if migrations can apply partially.

Example using `resource_group` to serialize deployments:

```yaml
deploy_production:
  stage: deploy
  resource_group: production
  interruptible: false
  environment:
    name: production
  script:
    - ./ci/deploy-idempotently.sh "$CI_COMMIT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

`resource_group` prevents multiple jobs from acting on a production resource simultaneously. The deployment script still needs to handle re-runs safely; `resource_group` does not automatically provide rollback or idempotency.

Do not automatically retry a deployment solely because of a timeout without knowing whether the target system received the command. A timeout can happen after the deployment succeeded on the server but before the runner received a response. Query release state before issuing the command again.

## 14. Cleanup when a pipeline is canceled or fails

Child pipelines can create temporary resources such as test namespaces, preview environments, temporary databases, cloud resources, or staging packages. If a pipeline is canceled mid-run, cleanup steps at the end of a script may never execute.

Cleanup design should:

- Be runnable independently after pipeline failure or cancellation.
- Derive resource identifiers from pipeline/job IDs to avoid deleting unrelated resources.
- Have dedicated timeouts and retries suited to cleanup APIs.
- Not require production secrets if resources belong to test environments.
- Log results and raise alerts when cleanup does not finish.
- Include TTLs or periodic garbage collection for orphaned temporary resources.

A cleanup job can use `when: always` within the same pipeline to run after success/failure, yet it still is not guaranteed to run if the pipeline is abruptly canceled, a runner disconnects, or the job was never created. For external resources, maintain an independent cleanup mechanism based on labels/owners/expirations.

## 15. Comprehensive example: mandatory and optional child pipelines

Parent pipeline:

```yaml
stages:
  - validate
  - child
  - release

validate_parent:
  stage: validate
  script:
    - ./ci/validate-root-config.sh

api_child:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: mirror
  allow_failure: false

web_child:
  stage: child
  trigger:
    include:
      - local: services/web/.gitlab-ci.yml
    strategy: mirror
  allow_failure: false

docs_child:
  stage: child
  trigger:
    include:
      - local: docs/.gitlab-ci.yml
    strategy: mirror
  allow_failure: true

release:
  stage: release
  script:
    - ./ci/create-release.sh
  interruptible: false
```

In this example, API and Web are two mandatory child pipelines; Docs is optional. The two mandatory pipelines run in parallel. `release` runs only once both mandatory bridge jobs succeed. Docs can fail without blocking the release per the chosen policy.

API child pipeline:

```yaml
stages:
  - test
  - package

api_tests:
  stage: test
  script:
    - ./ci/test-api.sh
  retry:
    max: 2
    when:
      - runner_system_failure
  interruptible: true

api_package:
  stage: package
  script:
    - ./ci/package-api.sh
  artifacts:
    paths:
      - dist/api/
    expire_in: 1 week
```

The Web child pipeline can follow a similar structure. If `api_tests` fails due to a runner error, GitLab retries it per policy. If tests fail due to an assertion, the job fails and the `api_child` bridge propagates the failure to the parent because it uses `strategy: mirror`; release is blocked.

## 16. Investigation procedure when parent and child statuses diverge

When the parent pipeline displays an unexpected status, check in order:

1. Open the parent pipeline and locate the relevant trigger job.
2. Check whether the trigger job uses `strategy: mirror`, `depend`, or no strategy.
3. Open the child pipeline from the trigger job's downstream link.
4. Identify which job failed, retried, was skipped, awaits manual action, or was canceled.
5. Inspect `allow_failure` on both child jobs and the trigger job.
6. Inspect `rules` to confirm mandatory jobs were actually created in the child pipeline.
7. Determine whether the pipeline was canceled manually, by auto-cancel, by timeout, or by a job failure.
8. Check whether a retry created a new child pipeline or merely retried the old job.
9. Verify side effects that already occurred prior to retrying or re-deploying.
10. Proceed to release only when all mandatory child pipelines achieve a passing status per policy.

Do not conclude the parent succeeded simply because the trigger job is green if the trigger job does not wait for the child to finish. Open the downstream pipeline and inspect its final status.

## 17. Common operational errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Parent succeeds while child fails | Trigger job uses no waiting strategy | Use `strategy: mirror` or handle asynchronous downstream separately |
| Parent waits indefinitely | Child has a blocking manual job or a job is waiting for a runner | Inspect downstream jobs, runners, and manual status |
| Child canceled but parent does not reflect it | Bridge job already finished before child ended or non-waiting strategy used | Check strategy and downstream status |
| Retrying bridge duplicates work | Retrying trigger job creates a new child pipeline | Inspect the old child and side effects before retrying the bridge |
| Test job fails repeatedly | Product/test bug retried as an infrastructure error | Narrow `retry:when`; fix the test root cause |
| Old pipeline still runs after new commit | Auto-cancel disabled or non-interruptible job running | Check `workflow:auto_cancel` and `interruptible` |
| Deployment stopped mid-way | Job canceled or runner disconnected | Check target system state and run reconciliation/rollback |
| Release runs even though optional child failed | Bridge has `allow_failure: true` | Confirm that child is truly optional and risk is accepted |
| Release runs even though mandatory child was never created | `rules` filtered out the job or optional dependency | Ensure mandatory trigger jobs always appear in release pipelines |
| Cleanup incomplete | Pipeline canceled before cleanup job or runner offline | Use independent cleanup and TTLs for temporary resources |

## Completion checklist

- [ ] Distinguish creating a child pipeline from waiting for a child pipeline to complete.
- [ ] Know how to use `strategy: mirror` and understand version constraints; recognize `depend` as legacy.
- [ ] Understand how canceling the parent affects child pipelines in the parent-child chain.
- [ ] Use `interruptible` for jobs that can be stopped safely.
- [ ] Configure `workflow:auto_cancel` per new-commit / job-failure policies.
- [ ] Configure targeted retries for recoverable infrastructure errors.
- [ ] Distinguish retrying a job inside a child from retrying a trigger job that spawns a new child pipeline.
- [ ] Mark mandatory vs. optional child pipelines properly with `allow_failure`.
- [ ] Verify manual jobs and bridge statuses when using child pipelines.
- [ ] Design idempotent deployments, serialized with `resource_group` where needed.
- [ ] Have cleanup/rollback mechanisms for resources created prior to pipeline cancellation.
- [ ] Verify final status of all mandatory child pipelines before release.

When you clearly define which child pipelines are mandatory, which jobs can be retried, and which operations can be safely canceled, hierarchical pipelines handle partial failures gracefully while preserving honest release status and avoiding unintended duplicate side effects.
