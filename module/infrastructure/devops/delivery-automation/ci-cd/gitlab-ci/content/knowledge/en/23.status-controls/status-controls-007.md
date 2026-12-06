# Delayed jobs with `when: delayed` and `start_in`

In CI/CD pipelines, certain tasks must start after a waiting period: waiting for a canary system to stabilize, giving users time to inspect a staging environment, or delaying a rollout step to observe metrics before continuing. GitLab supports delayed jobs with `when: delayed` combined with `start_in`. The job is placed into a waiting state for the configured duration and becomes eligible to run only after the wait expires.

This lesson belongs to the **Status and Controls** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches how to design GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also need to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on delaying when a job starts, controlling pipeline flow, and applying delays in deployment workflows.

## Objectives

After this lesson, you will be able to:

- Explain the delayed state and when the `start_in` countdown begins.
- Declare `when: delayed` and `start_in` in `.gitlab-ci.yml`.
- Distinguish delayed jobs from `sleep`, manual jobs, and scheduled pipelines.
- Understand how a delayed job affects subsequent stages and jobs depending on it via `needs`.
- Combine delayed jobs appropriately with `rules`, `allow_failure`, `interruptible`, and `resource_group`.
- Use delays for canary observation or pre-rollout wait windows.
- Investigate jobs whose delay has elapsed but remain pending, canceled, or failed.

## 1. What is a delayed job?

A delayed job is a job that GitLab puts into a waiting state for a specified duration before transitioning it to a state eligible for runner execution. The configuration requires two keys:

- `when: delayed`: tells GitLab the job should be delayed.
- `start_in`: specifies the waiting duration before the job is allowed to start.

Example:

```yaml
wait_before_deploy:
  stage: deploy
  script:
    - echo "The delay has elapsed. Continue deployment checks."
  when: delayed
  start_in: 10 minutes
```

When the job becomes eligible to run, GitLab displays the `delayed` state and counts down the wait duration. Once the time expires, the job transitions to `pending` to wait for a suitable runner to pick it up. No runner needs to hold a `sleep` process during the wait; GitLab manages when the job enters the queue.

A delayed job is appropriate when a pipeline needs time to elapse before running the next step, such as observing a canary or waiting for an external service to settle.

## 2. Specifying wait duration with `start_in`

`start_in` accepts a duration string. Common units include:

| Value | Meaning |
| --- | --- |
| `30 seconds` | Wait 30 seconds |
| `5 minutes` | Wait 5 minutes |
| `1 hour` | Wait 1 hour |
| `2 days` | Wait 2 days |
| `1 week` | Wait 1 week |

The value must be a valid duration accepted by GitLab, between 1 second and 1 week. In documentation and examples, use clear number-and-unit forms like `10 minutes` and avoid ambiguous strings.

Example delaying a post-deploy check:

```yaml
post_deploy_check:
  stage: verify
  script:
    - ./ci/check-service-health.sh
  when: delayed
  start_in: 5 minutes
```

The wait timer starts when the job becomes eligible to run, typically after jobs in the previous stage finish or prerequisites declared via `needs` complete. If the job is still blocked by a dependency, the delay timer does not bypass that dependency.

Only after the wait duration ends is the job placed in the runner queue. If no suitable runner is available, the job may remain in `pending` state after the countdown finishes.

## 3. How delayed jobs affect pipeline flow

A delayed job is still a job in the pipeline with its own status. When the job belongs to a stage, a standard pipeline must wait for that job to complete before moving to the next stage.

Example:

```yaml
stages:
  - build
  - deploy
  - verify
  - report

build_app:
  stage: build
  script:
    - ./ci/build.sh

deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy-staging.sh

wait_and_verify:
  stage: verify
  script:
    - ./ci/check-staging.sh
  when: delayed
  start_in: 15 minutes

publish_result:
  stage: report
  script:
    - ./ci/publish-verification-result.sh
```

In the example, `wait_and_verify` starts only after the `deploy` stage finishes and the 15-minute wait elapses. The `verify` stage is not complete until mandatory jobs in that stage finish; therefore `publish_result` cannot proceed as if the entire previous stage finished before the delayed job ends.

If using a DAG with `needs`, a job depending on a delayed job must wait for the delayed job to finish. Unrelated jobs may run earlier if their dependencies and stages permit. Express dependencies clearly so packaging or deployment does not accidentally proceed ahead of a mandatory observation step.

## 4. Distinguishing delays from `sleep`, manual jobs, and schedules

Three timing-control approaches are often confused:

| Mechanism | Who/what controls timing? | Is a runner occupied while waiting? | Suitable use case |
| --- | --- | --- | --- |
| `when: delayed` + `start_in` | GitLab waits for the duration then queues the job | No runner process is held just to wait | Fixed wait window within the same pipeline |
| `sleep 10m` inside `script` | The job script itself waits | Yes, the job is running and holding runner resources | Short pause inside an already-started operation |
| `when: manual` | Authorized user clicks Play | No, while the job awaits action | Requiring human approval or decision |
| Scheduled pipeline | GitLab-configured schedule triggers a pipeline | Does not hold a runner before scheduled time | Running pipelines at fixed hours/days |

Example of `sleep`:

```yaml
wait_inside_job:
  script:
    - sleep 600
    - ./ci/check-service-health.sh
```

During `sleep`, the job has already been picked up by a runner and is consuming execution resources. If the goal is simply to wait 10 minutes before starting a job, a delayed job is much more suitable.

A manual job requires a person to decide when to run; a delayed job automatically becomes eligible after the configured duration. Scheduled pipelines fit wall-clock times and recurring schedules, whereas `start_in` is a relative duration inside an already-running pipeline.

## 5. Delayed jobs can be started early

Authorized users can actively run a delayed job before the countdown finishes using the Play action in the GitLab UI. This is useful when an operator has already confirmed the awaited condition is met and wants to proceed early.

However, clicking Play early skips the remaining wait time. If the delay is meant for canary observation, cache stabilization, or collecting metrics over a minimum window, establish a verification process before allowing early execution.

Do not treat a delayed job as an approval mechanism. The job will run automatically once the timer expires without anyone confirming. If your workflow requires an accountable person to approve, use a manual job or deployment approval instead.

## 6. Combining delayed jobs with `rules`

`rules` decides whether the job is created in the pipeline. `when: delayed` and `start_in` define how the job executes once included in the pipeline.

Example creating a delayed verification job only on the default branch:

```yaml
delayed_production_check:
  stage: verify
  script:
    - ./ci/check-production-health.sh
  start_in: 10 minutes
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: delayed
```

In this configuration, `rules` filters pipelines/branches and selects `delayed` behavior for the matching rule. `start_in` remains declared at the job level. Do not place `start_in` as an attribute inside individual rules. Validate the configuration with your instance's CI Lint.

When multiple conditions are needed, use `rules:if`, `changes`, or predefined variables to decide whether the job appears. Check pipeline sources such as push, merge request, tag, and schedule so the delayed job is neither mistakenly created nor omitted in release pipelines.

## 7. Controlling failures with `allow_failure`

A delayed job can be mandatory or optional. If the job is a quality or deployment gate, explicitly declare `allow_failure: false`:

```yaml
verify_after_delay:
  stage: verify
  script:
    - ./ci/check-release-health.sh
  when: delayed
  start_in: 10 minutes
  allow_failure: false
```

If the check fails, the pipeline cannot continue along the success path. If the job is an optional observation step, `allow_failure: true` can be used, provided downstream steps can safely continue without its result.

Do not set `allow_failure: true` on a mandatory delayed health check just to prevent blocking the pipeline. Doing so can let the pipeline succeed even when the post-wait verification failed.

## 8. Using delays in progressive delivery

An application can be rolled out in stages: deploy a portion of traffic to a canary, observe metrics, and then expand the rollout. A delayed job creates an automatic waiting window before running the next evaluation step.

Example:

```yaml
stages:
  - build
  - canary
  - observe
  - rollout

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

deploy_canary:
  stage: canary
  script:
    - ./ci/deploy-canary.sh dist/
  environment:
    name: production/canary

observe_canary:
  stage: observe
  script:
    - ./ci/check-canary-metrics.sh --window 15m
  when: delayed
  start_in: 15 minutes
  allow_failure: false

rollout_full:
  stage: rollout
  script:
    - ./ci/promote-canary-to-full.sh
  environment:
    name: production
```

Execution flow:

1. `build_app` produces the application output.
2. `deploy_canary` deploys the new version to a portion of traffic.
3. After the canary stage finishes, `observe_canary` waits 15 minutes.
4. The job queries metrics across the observation window and returns an exit code.
5. Only if that check succeeds does the `rollout` stage proceed to expand the release.

`check-canary-metrics.sh` must query real metrics, compare against agreed thresholds, and return a non-zero exit code on violation. Waiting 15 minutes without actually checking health does not constitute a quality gate.

In multi-service systems, clearly define the metrics to monitor, such as error rate, latency, saturation, crash rate, or business KPIs. Define thresholds and measurement windows so decisions are not based on short or noisy data samples.

## 9. Combining `needs` to express dependencies

When a pipeline uses a DAG, `needs` specifies which jobs must finish before the current job starts. If a job depends on a delayed job, it waits for both the delay duration and the execution result of the delayed job.

Example:

```yaml
observe_canary:
  stage: observe
  script:
    - ./ci/check-canary-metrics.sh
  when: delayed
  start_in: 10 minutes

promote_release:
  stage: rollout
  needs:
    - job: observe_canary
      artifacts: false
  script:
    - ./ci/promote-release.sh
```

`promote_release` does not need to download artifacts from `observe_canary`, yet must wait for that job to complete. If the delayed job fails and is mandatory, the promote job does not run along the success path.

If the later job needs files from the earlier job, declare artifacts appropriately and set `artifacts: true`. Do not use `needs:optional` for a mandatory delayed quality gate; if the dependency can be absent, the pipeline risks proceeding without the required check.

## 10. Delayed jobs and `interruptible`

A newer pipeline can render an older pipeline redundant. Jobs currently in the delayed state should also be considered in the auto-cancel policy.

Example of a delayed check that can be canceled on a new commit:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

wait_for_review_window:
  stage: verify
  script:
    - ./ci/check-preview.sh
  when: delayed
  start_in: 20 minutes
  interruptible: true
```

For branch verification pipelines, an old delayed job may no longer be needed once a contributor pushes a new commit. `interruptible: true` allows GitLab to cancel the job according to the corresponding auto-cancel policy.

For mandatory delayed deployments, consider `interruptible: false` if automatic cancellation could disrupt the workflow. However, this attribute does not stop authorized users from manually canceling the pipeline; it mainly governs auto-cancel. Every deployment operation still needs recovery mechanisms if stopped.

## 11. Avoiding conflicts between delays and parallel deployments

If multiple pipelines can deploy to the same environment, delayed jobs can expire at the same time and enter the queue together. To prevent two concurrent deployments from modifying one environment, use `resource_group`:

```yaml
deploy_after_window:
  stage: deploy
  resource_group: production
  script:
    - ./ci/deploy-release.sh
  when: delayed
  start_in: 10 minutes
  interruptible: false
```

`resource_group` serializes jobs sharing the same resource group. The job must still check the environment's current state before deploying, because another pipeline might have released a newer version while this job was waiting.

A delayed job does not lock the environment during its countdown merely by having `resource_group`; resource locking is tied to job execution per the runner/resource group mechanism. Verify job ordering and concurrency on your actual instance if the workflow requires strict serialization prior to the delay window.

## 12. Delayed jobs do not replace approvals

An automatic wait window is only suitable when the decision to run a job can be based on elapsed time. If a human needs to evaluate metrics, review release notes, or accept risk, use a manual job or deployment approval.

Example of manual approval:

```yaml
approve_production:
  stage: deploy
  script:
    - ./ci/deploy-production.sh
  when: manual
  allow_failure: false
  environment:
    name: production
```

This manual job waits for an authorized user to click Play. With `allow_failure: false`, it is a blocking step. A workflow can combine delayed observation followed by manual approval:

```yaml
observe_canary:
  stage: observe
  script:
    - ./ci/check-canary-metrics.sh
  when: delayed
  start_in: 15 minutes
  allow_failure: false

approve_rollout:
  stage: rollout
  script:
    - ./ci/promote-release.sh
  when: manual
  allow_failure: false
```

Here, the pipeline automatically waits and verifies the canary first, then stops to wait for the operator's decision. Using only a delayed job would cause the pipeline to proceed automatically when the timer expires with no manual approval step.

## 13. Common errors when using `when: delayed`

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Job does not enter delayed state | Missing `when: delayed`, `start_in` misplaced, or another rule excluded the job | Inspect merged YAML and CI Lint |
| Pipeline waits longer than expected | Countdown only starts once the job is eligible; prior stage or `needs` is still pending | Check prerequisites and when the job transitioned to delayed |
| Countdown finishes yet job stays pending | No matching runner, runner is paused, or concurrency is full | Check runner tags, runner status, and queue |
| Job runs immediately upon creation | Actual configuration did not apply `when: delayed` or delay was bypassed by misconfiguration | Inspect job YAML after merging rules/includes |
| Next stage does not run | Delayed job is a mandatory job in the prior stage and has not finished | Wait for job, trigger early in a controlled way, or adjust dependencies as needed |
| Pipeline stays green even though delayed check failed | Job has `allow_failure: true` or check did not return a non-zero exit code | Set `allow_failure: false` and verify script policy |
| Job gets canceled on a new commit | `interruptible` and auto-cancel allow cancellation | Adjust policy or make the job safe to cancel |
| Rollout proceeds before sufficient observation | Delayed job is not a prerequisite of rollout or was skipped | Use mandatory stage/`needs` and inspect rules |
| Two pipelines deploy to the same environment | Missing serialization or environment state not checked | Use `resource_group` and verify current release |

## 14. Process for designing and testing delayed jobs

Before introducing a delayed job into a release pipeline, follow these steps:

1. Identify the reason for waiting: observation window, service stabilization, or spacing between two actions.
2. Choose a duration grounded in system characteristics and metrics to observe.
3. Set `when: delayed` and `start_in` at the job level.
4. Define prerequisites using stages or `needs`.
5. Decide whether the job is mandatory or optional with `allow_failure`.
6. Decide whether the job can be auto-canceled with `interruptible`.
7. If operating on a shared environment, consider `resource_group`.
8. Validate configuration with CI Lint and merged YAML.
9. Run tests to verify the delayed state, transition to pending, and failure behavior.
10. Test pipeline cancellation, new commits, and unavailable runners to observe actual states.

When testing, use short durations in a sandbox project. Then verify the job does not occupy a runner while waiting, the pipeline does not advance past a mandatory gate, and subsequent jobs run only once conditions are met.

## Completion Checklist

- [ ] Can declare `when: delayed` together with `start_in`.
- [ ] Understand that the countdown starts when the job becomes eligible to run.
- [ ] Distinguish the delayed state from the pending state after the timer expires.
- [ ] Understand how a delayed job affects stages and `needs`.
- [ ] Distinguish delayed jobs from `sleep`, manual jobs, and scheduled pipelines.
- [ ] Know that authorized users can start a delayed job early and understand the implications.
- [ ] Use `rules` to select appropriate pipelines and place the delay at the job level.
- [ ] Set `allow_failure: false` for mandatory delayed gates.
- [ ] Combine delays with canary observation and real metric checks.
- [ ] Evaluate `interruptible`, `resource_group`, and cancel/deploy risks.
- [ ] Validate the job with CI Lint and test pending, failure, and cancel scenarios.

When used in the right place, a delayed job lets a pipeline create a controlled waiting window before a subsequent action without holding a runner just to run `sleep`. The key requirement is that the delayed job sits properly in the dependency flow and performs real verification before the pipeline proceeds.
