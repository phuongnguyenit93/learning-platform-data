# `interruptible` and canceling obsolete jobs

This lesson belongs to the **Status and Controls** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides hands-on GitLab CI/CD pipeline design with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

When a branch receives multiple commits in quick succession, an older commit's pipeline may still be waiting for a runner or running tests while a newer pipeline has already been created. Continuing to process all older pipelines can waste resources and slow down feedback for the latest commit. GitLab provides a mechanism to automatically cancel redundant pipelines and the `interruptible` attribute to determine which jobs can be canceled safely.

Not every job should be canceled. Builds and tests can usually stop once superseded by a newer commit. A job deploying to production, running migrations, or performing operations with external side effects may need to finish or handle state before stopping. This lesson helps classify jobs, configure auto-cancel modes, and protect steps that must not be interrupted arbitrarily.

## 1. Why cancel obsolete jobs?

Suppose a developer pushes three commits in a row to the same branch. Each commit creates a pipeline:

```text
Branch feature/search

Commit A  ── Pipeline A: build ── test ───────────────
Commit B       ── Pipeline B: build ── test ─────────
Commit C            ── Pipeline C: build ── test ────
                                               latest
```

Once pipeline C is checking the latest commit, pipelines A and B may no longer be valuable for the merge decision. Leaving them running can:

- Occupy runners and make the newer pipeline wait.
- Download dependencies, start services, or run time-consuming tests whose results will no longer be used.
- Produce artifacts from old commits that confuse operators.
- Perform unintended operations if older jobs have publish or deploy permissions.

GitLab can automatically cancel older pipelines on the same branch when a new pipeline is created, if the auto-cancel redundant pipelines feature is enabled and policy allows it. The `interruptible` attribute identifies which jobs can be stopped during that process.

It is crucial to distinguish **replaceable work** from **impactful work that needs protection**. A new pipeline can supersede old build/test results, but an ongoing release operation should not always be interrupted.

## 2. The job `interruptible` attribute

`interruptible` is a job attribute in `.gitlab-ci.yml`:

- `interruptible: true`: the job can be automatically canceled by GitLab when its pipeline becomes redundant under the auto-cancel policy.
- `interruptible: false`: the job is not automatically canceled by the interruptible auto-cancel mechanism. This is also the default state if omitted.

Example:

```yaml
unit-tests:
  stage: test
  interruptible: true
  script:
    - ./scripts/test-unit.sh

deploy-production:
  stage: deploy
  interruptible: false
  script:
    - ./scripts/deploy-production.sh
```

Unit tests from an old commit can stop when a newer pipeline replaces them. The production deployment job is marked non-interruptible to avoid being auto-canceled while performing a release operation.

### `interruptible` does not enable auto-cancel by itself

Simply setting `interruptible: true` does not mean a job will automatically stop on a new commit. You must enable and configure auto-cancel redundant pipelines in the project settings or via `workflow:auto_cancel:on_new_commit`. When no auto-cancel policy applies, this attribute does not trigger cancellations on its own.

### Default value and configuration scope

If omitted, a job defaults to `interruptible: false`. You can set a default across multiple jobs using `default`:

```yaml
default:
  interruptible: true

stages:
  - build
  - test
  - deploy

build-app:
  stage: build
  script:
    - ./scripts/build.sh

test-app:
  stage: test
  script:
    - ./scripts/test.sh

deploy-production:
  stage: deploy
  interruptible: false
  script:
    - ./scripts/deploy.sh
```

With this configuration, regular jobs inherit `interruptible: true`; the deploy job overrides it to `false`. Only use a global default when most jobs in the pipeline are genuinely safe to stop. If there are many job types with differing impacts, explicit declarations help reviewers see the policy directly on each job.

## 3. Three modes of `workflow:auto_cancel:on_new_commit`

GitLab lets you choose how older pipelines are handled on a new commit to the same branch via `workflow:auto_cancel:on_new_commit`. The three main values are `conservative`, `interruptible`, and `none`.

| Mode | Behavior | When suitable |
| --- | --- | --- |
| `conservative` | Only auto-cancels the old pipeline if no non-interruptible job has started running yet | When you want to protect the entire pipeline once a critical step has begun |
| `interruptible` | Cancels jobs with `interruptible: true`; `false` jobs continue running | When you want to stop replaceable work while still letting critical steps finish |
| `none` | Does not auto-cancel old pipelines when a new commit arrives | When pipelines must retain every run or have separate control workflows |

Example selecting the `interruptible` mode:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - build
  - test
  - deploy

build-app:
  stage: build
  interruptible: true
  script:
    - ./scripts/build.sh

test-app:
  stage: test
  interruptible: true
  script:
    - ./scripts/test.sh

deploy-production:
  stage: deploy
  interruptible: false
  script:
    - ./scripts/deploy-production.sh
```

When a new pipeline is created, the old pipeline's build/test jobs can be canceled if they are still running and marked interruptible. The non-interruptible deploy job can continue. This mode is useful when saving runner capacity while protecting an impactful step.

### `conservative` mode

```yaml
workflow:
  auto_cancel:
    on_new_commit: conservative
```

In `conservative` mode, GitLab cancels the old pipeline only if no `interruptible: false` job has started. Once a non-interruptible job has started running, the old pipeline is protected from whole-pipeline auto-cancellation. This creates a simple boundary: before the critical step, the pipeline can be superseded; after the critical step begins, the pipeline is allowed to finish.

For example, if build and test are interruptible while deploy is non-interruptible, the old pipeline can be canceled during build/test. Once deploy has started, the old pipeline is not canceled under `conservative` mode.

Note: an `interruptible: false` job that is pending or manual and has not started does not establish this protective boundary. If a new pipeline appears before that job runs, the old pipeline can still be canceled in `conservative` mode.

### `none` mode

```yaml
workflow:
  auto_cancel:
    on_new_commit: none
```

This mode disables auto-cancel triggered by new commits. Older pipelines proceed normally unless canceled by a user or another mechanism. Use this when every pipeline has independent significance, such as pipelines verifying snapshots, benchmarks requiring complete results, or release workflows needing separate control.

`none` mode can increase the number of concurrently running jobs. Combine it with concurrency limits, timeouts, and artifact retention policies to avoid work accumulation.

## 4. Comparing behavior with a timeline

Suppose the old pipeline has three jobs: `build` and `test` are interruptible; `deploy` is non-interruptible. A new pipeline is created while `test` is running.

```mermaid
sequenceDiagram
    participant P1 as Old pipeline
    participant P2 as New pipeline
    participant G as GitLab auto-cancel
    P1->>P1: build (interruptible) finishes
    P1->>P1: test (interruptible) running
    P2->>G: New pipeline created on same branch
    alt on_new_commit = interruptible
        G->>P1: Cancel interruptible test
        Note over P1: Non-interruptible jobs already running continue
    else on_new_commit = conservative
        G->>P1: Cancel pipeline if no non-interruptible job started
    else on_new_commit = none
        G-->>P1: Do not auto-cancel
    end
```

The key difference between `conservative` and `interruptible` appears once the old pipeline has started a non-interruptible job:

- `conservative`: no longer cancels the old pipeline.
- `interruptible`: still cancels interruptible jobs, while non-interruptible jobs continue.
- `none`: does not cancel due to new commits.

Choose based on operational goals. If you want a critical step to protect the rest of the pipeline, `conservative` is straightforward. If you want critical jobs to continue while stopping replaceable ones, `interruptible` is more flexible.

## 5. Classifying jobs before marking them interruptible

Do not choose `interruptible` based solely on runtime. Consider side effects and repeatability of the work.

| Job type | Typical suitable setting | Reason |
| --- | --- | --- |
| Lint, format, static analysis | `true` | Old commit results are superseded by the new commit |
| Unit tests | `true` | No need to finish tests on an obsolete commit when a new commit is about to be checked |
| Temporary build artifacts | `true` | Old binaries do not need to continue if not being released |
| Integration tests with temporary services | `true` if cleanup is safe | Can stop, though leftover temporary databases/containers must be handled |
| E2E tests on review environment | Usually `true` if environment is isolated | Newer pipeline checks newer state; old environment must be cleaned up |
| Stable package publish | Usually `false` after quality gate | Uploading versions or tags can have hard-to-reverse side effects |
| Staging/production deploy | Usually `false` once started | Avoid interrupting mid-change to an environment |
| Database migration | Usually `false` once started | Migrations can alter schemas and require controlled completion/rollback |
| Benchmarks or independent snapshots | Depends on goal | May need to keep per-commit results for comparison |

A job can be marked interruptible if its script is designed to stop safely, leaves no inconsistent state, and produces no irreversible side effects. Conversely, even test jobs may need cleanup handling if they provisioned external resources.

## 6. Designing the boundary between stoppable and protected work

With `conservative`, once a non-interruptible job starts, the old pipeline is protected from auto-cancel. You can leverage this behavior by placing the boundary right before the release step.

Example:

```yaml
workflow:
  auto_cancel:
    on_new_commit: conservative

stages:
  - validate
  - release

validate:
  stage: validate
  interruptible: true
  script:
    - ./scripts/lint.sh
    - ./scripts/test.sh

release:
  stage: release
  interruptible: false
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-and-release.sh
```

When `release` starts, the pipeline is protected in `conservative` mode. If a new commit arrives while validation is running, the old pipeline can be canceled. For protected tags, release pipelines typically do not have a subsequent commit on the same branch superseding them in the normal flow, yet marking the job non-interruptible still clearly expresses operational intent.

### Placing a non-interruptible job too early

If a small check job with no side effects runs first and is set to `interruptible: false`, `conservative` mode can no longer cancel the old pipeline once that job starts. This reduces runner savings.

Only place the non-interruptible boundary at the point where the pipeline starts performing work that must be protected. Before that, allow build/test steps to stop when superseded.

### Placing a non-interruptible job too late

If a publish/deploy step with side effects is only protected after starting, examine dependency order and trigger conditions. Ensure critical jobs cannot run prematurely and only receive verified inputs.

## 7. Pipeline example for consecutive commits

The example below uses `interruptible` mode: checks and temporary builds can be stopped, while deploy is protected.

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - build
  - test
  - deploy

build-app:
  stage: build
  interruptible: true
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

unit-tests:
  stage: test
  interruptible: true
  needs:
    - job: build-app
      artifacts: false
  script:
    - ./scripts/test-unit.sh

integration-tests:
  stage: test
  interruptible: true
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./scripts/test-integration.sh dist/

deploy-staging:
  stage: deploy
  interruptible: false
  needs:
    - job: build-app
      artifacts: true
    - job: unit-tests
      artifacts: false
    - job: integration-tests
      artifacts: false
  environment:
    name: staging
  resource_group: staging
  script:
    - ./scripts/deploy-staging.sh dist/
```

The new pipeline can stop the old pipeline's interruptible build/test jobs. If the old pipeline's staging deploy has already started, it is not auto-canceled by `interruptible` mode. `resource_group: staging` serializes jobs sharing the same resource group to prevent two deployments from updating staging simultaneously.

`resource_group` and `interruptible` solve two different problems: `interruptible` decides eligibility for auto-cancel on redundant pipelines; `resource_group` coordinates exclusive access to a shared resource. Do not substitute one attribute for the other.

## 8. `resource_group` does not automatically pick the latest pipeline

If two pipelines both have a staging deploy job, `resource_group` ensures no two jobs hold the resource group at the same time. However, serialization does not automatically mean the newest job always runs first or older jobs are skipped.

To avoid deploying an obsolete commit:

- Use auto-cancel to stop replaceable jobs before they create side effects.
- Check whether the commit/ref is still the version eligible for deployment right before deploying.
- Use `resource_group` to serialize operations targeting the same environment.
- Design idempotent deployments with rollback/compensation mechanisms.
- Consider the resource group's `process_mode` if a specific ordering is needed; check configuration on your GitLab instance.

Example checking the ref before deploying:

```yaml
deploy-staging:
  stage: deploy
  interruptible: false
  resource_group: staging
  script:
    - ./scripts/assert-deployable-commit.sh "$CI_COMMIT_SHA" "$CI_COMMIT_REF_NAME"
    - ./scripts/deploy-staging.sh
```

`assert-deployable-commit.sh` is a project script that must verify the deployable version policy against a trusted data source. Do not rely solely on comparing branch names if the release process uses separate tags or approvals.

## 9. Cleanup when a job is canceled

An interruptible job can be stopped while its script is running. If the script has already created external resources, canceling the process does not guarantee those resources disappear on their own.

Resources to watch out for:

- Temporary databases/schemas/tenants created for integration tests.
- Review apps, Kubernetes namespaces, or container services.
- Locks, leases, or reservations in external systems.
- Temporary files, background processes, or tunnels.
- Cloud resources provisioned during the job.
- Unuploaded artifacts or temporary data on the runner.

### Designing repeatable cleanup

- Name resources with `CI_PIPELINE_ID` or `CI_JOB_ID` to identify ownership.
- Set a TTL/expiration on external resources for automatic reclamation if the job never reaches cleanup.
- Make delete operations idempotent: if the resource is already gone, cleanup still succeeds.
- In shell scripts, use `trap` to handle stop signals where supported by the environment.
- Do not rely solely on `after_script`, because the runner/host may stop abruptly or run out of time for cleanup.
- Monitor and clean up orphaned resources with a scheduled job or dedicated controller.

Shell example illustrating cleanup on termination signals:

```bash
#!/usr/bin/env bash
set -euo pipefail

RESOURCE_NAME="review-${CI_PIPELINE_ID}-${CI_JOB_ID}"

cleanup() {
  ./scripts/delete-review-resource.sh "$RESOURCE_NAME" || true
}

trap cleanup EXIT INT TERM

./scripts/create-review-resource.sh "$RESOURCE_NAME"
./scripts/run-integration-tests.sh "$RESOURCE_NAME"
```

`trap` helps invoke cleanup when the shell receives handled signals, yet cannot guarantee execution if the runner host loses power, the process is force-killed, or the environment is destroyed. A TTL in the resource management system remains essential.

### Cleanup must not expose secrets

Cleanup commands may need tokens to delete resources. Grant only minimal credentials to the job, never print tokens to logs, and never save credential files into artifacts or cache. If the job is canceled, short-lived tokens or resource-scoped permissions reduce the risk of leftover copies.

## 10. Distinguishing auto-cancel from other control mechanisms

| Mechanism | Purpose | Does not replace |
| --- | --- | --- |
| `interruptible` + auto-cancel | Stops old jobs/pipelines when a new pipeline arrives on the same branch per policy | Retry, timeout, or deployment serialization |
| `timeout` | Caps maximum job runtime | Canceling old pipelines immediately upon a new commit |
| `retry` | Re-runs a job on failures matching retry conditions | Canceling jobs that are no longer needed |
| `resource_group` | Limits concurrent jobs using a shared resource | Identifying which job is obsolete |
| `rules` / `workflow:rules` | Decides whether pipelines/jobs are created | Stopping an already-running job just because of a new commit |
| Manual cancel | Authorized user manually cancels a pipeline/job | Automatic auto-cancel policy |

For example, `timeout: 20 minutes` stops hung tests after 20 minutes, but does not stop tests for commit A immediately when commit B is pushed. To cancel obsolete work on a new commit, proper auto-cancel and `interruptible` settings are needed.

## 11. Limitations and considerations

### The new pipeline must belong to an eligible matching branch

Auto-cancel redundant pipelines primarily targets replacing older pipelines when a new pipeline starts on the same branch. It is not a global mechanism for canceling pipelines across different branches or every pipeline in the project. Merge requests, tags, schedules, and manually created pipelines may have different contexts; check actual settings and pipeline types.

### Completed jobs are not rolled back

`interruptible` does not undo a completed job. If an old job already published a package or updated an environment, auto-cancel does not delete the package or roll back the deployment. Separate promotion, retention, rollback, and version-verification processes are required.

### Non-interruptible jobs can still fail

Marking `interruptible: false` does not guarantee the job will succeed or cannot be stopped by any cause. A job can still error, time out, be canceled by an authorized user, or hit a runner outage. The attribute only governs auto-cancel behavior under new-commit policies.

### Pending/manual jobs do not protect pipelines in conservative mode

A non-interruptible job that has not started does not yet establish the conservative protection boundary. Thus, if a pipeline has a waiting manual deploy, a new commit can still cause the old pipeline to be auto-canceled before anyone clicks Play. If your workflow needs to preserve manual jobs for releasing specific commits, use appropriate pipeline/ref policies and check artifact retention; do not rely on `interruptible: false` of an unstarted job.

### Configuration changes do not apply retroactively to all jobs

`interruptible` is determined from the job's configuration in the created pipeline. Editing `.gitlab-ci.yml` in a new commit does not alter attributes of jobs already running in an older pipeline. The older pipeline is governed by the configuration it resolved at creation time.

## 12. Diagnosing why an old pipeline was not canceled

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Old pipeline keeps running after new commit | Auto-cancel redundant pipelines is disabled or `on_new_commit: none` | Check project CI/CD settings and `workflow:auto_cancel` |
| Pipeline not canceled in `conservative` mode | An `interruptible: false` job has already started | Check which jobs started and their `interruptible` values |
| Old tests still run in `interruptible` mode | Job is set to `interruptible: false` or new pipeline is not on an eligible matching branch | Check job config, ref, and pipeline type |
| Old deploy still runs | Deploy is set to `interruptible: false` | Expected protective behavior; use resource group and pre-deploy commit checks |
| Old pipeline canceled before manual deploy | Non-interruptible manual job had not started in `conservative` mode | Review pipeline boundaries and policy for retaining release jobs |
| Test resources remain after cancel | Cleanup did not run or external system missed stop signal | Check TTL, cleanup logs, and resources by pipeline/job ID |
| Two deployments still conflict | No resource group used or jobs use different resource group names | Standardize resource group names per environment |
| New job does not supersede old job | New pipeline is on a different branch/ref or blocked by workflow rules | Check pipeline source, ref, and workflow rules |

Investigation workflow:

1. Identify branch/ref and pipeline IDs of the old and new pipelines.
2. Check the project's auto-cancel redundant pipelines setting.
3. Read `workflow:auto_cancel:on_new_commit` in the pipeline configuration.
4. Check which old jobs had started and their `interruptible` values at pipeline creation time.
5. Determine whether the mode is `conservative`, `interruptible`, or `none`.
6. Check whether side effects already occurred before cancellation.
7. Check resource groups, cleanup, and TTLs of external resources.

## 13. Recommended configuration pattern

The following example uses `conservative` mode, makes builds/tests cancelable, and protects deploys. Deploys are also serialized per environment:

```yaml
workflow:
  auto_cancel:
    on_new_commit: conservative

default:
  interruptible: true

stages:
  - validate
  - package
  - deploy

lint-and-test:
  stage: validate
  script:
    - ./scripts/lint.sh
    - ./scripts/test.sh

package-release:
  stage: package
  script:
    - ./scripts/package.sh
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

deploy-staging:
  stage: deploy
  interruptible: false
  resource_group: staging
  needs:
    - job: package-release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  environment:
    name: staging
  script:
    - ./scripts/assert-deployable-commit.sh "$CI_COMMIT_SHA"
    - ./scripts/deploy-staging.sh dist/
```

With this configuration, jobs inherit `interruptible: true`, while staging deploy overrides it to `false`. In `conservative` mode, the old pipeline can be canceled before deploy starts; once deploy starts, the pipeline is protected from auto-cancel on new commits. `resource_group` prevents multiple staging deploy jobs from running concurrently.

Before adopting this, verify that build/test jobs are genuinely safe to interrupt, deploy scripts are safe to re-run, and resource groups are applied consistently across all pipelines deploying to the same environment.

## 14. Checklist before enabling auto-cancel

- Auto-cancel redundant pipelines is enabled or explicitly configured with `workflow:auto_cancel:on_new_commit`.
- `conservative`, `interruptible`, or `none` is chosen to fit operational needs.
- Replaceable builds, lint, and tests are marked `interruptible: true`.
- Publishes, migrations, and deploys with side effects are evaluated separately; critical jobs are typically `interruptible: false`.
- Understand that a non-interruptible job protects the pipeline under `conservative` only after it starts.
- Unstarted manual jobs are not treated as a protective boundary in `conservative` mode.
- Use `resource_group` to serialize operations on shared environments or resources.
- Do not assume `resource_group` automatically drops obsolete jobs or picks the latest commit.
- Scripts have safe cleanup, external resources have TTLs, and delete operations are repeatable.
- Do not use auto-cancel as a rollback mechanism for completed packages/deployments.
- Monitor canceled pipelines/jobs to spot overly broad or overly narrow `interruptible` settings.

`interruptible` helps GitLab distinguish obsolete work that can stop from work that must be protected. When combined properly with auto-cancel mode, non-interruptible boundaries, `resource_group`, and repeatable cleanup, pipelines save runner capacity while avoiding interruption of impactful release operations.
