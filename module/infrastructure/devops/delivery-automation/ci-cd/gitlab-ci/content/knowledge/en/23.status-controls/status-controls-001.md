# when: on_success, on_failure, always and scope of effect

A pipeline does not only need to know which commands to run, but must also decide when a job is allowed to run. A testing job should normally run only after the preparation step succeeds. A failure notification job needs to run when a previous stage fails. A log aggregation or cleanup job may need to run whether the pipeline is succeeding or failing.

GitLab CI/CD provides the `when` keyword to control job execution conditions. Three common values are `on_success`, `on_failure`, and `always`. They have meaning at the job level, while GitLab also has other `when` attributes inside `rules`, `workflow:rules`, and `artifacts`. These attributes have their own scopes; using them in the wrong place can cause the pipeline to run differently from what was intended.

This lesson belongs to the hands-on module on designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through to building, testing, packaging, and deployment. In the Status and Controls chapter, you will determine job execution conditions based on the status of previous stages, combine `when` with `rules`, `allow_failure`, and `needs`, and distinguish job execution conditions from artifact upload and pipeline creation conditions.

## Learning Objectives

After this lesson, you will be able to:

- Explain the default `when: on_success` behavior.
- Distinguish `on_success`, `on_failure`, and `always` at the job level.
- Identify why an error-handling job must be placed in a stage after the job that can fail.
- Explain the effect of `allow_failure` on triggering `on_failure` jobs.
- Combine `when` with `rules` and understand rule evaluation order.
- Distinguish job-level `when` from `artifacts:when` and `workflow:rules:when`.
- Recognize how `needs` changes dependency order and when a job can start.
- Design pipelines with failure notifications, result collection, and post-test processing.

## What does job-level when control?

At the job level, `when` specifies the condition for GitLab to schedule a job for execution based on the pipeline status and dependent jobs. If not declared, GitLab defaults to `on_success`.

| Value | Execution condition | Common purpose |
|---|---|---|
| `on_success` | Runs when jobs in previous stages complete successfully or are allowed to fail | Normal-flow build, test, deploy |
| `on_failure` | Runs when at least one job in a previous stage fails in a way that causes the pipeline to fail | Failure notifications, diagnostic collection, incident handling |
| `always` | Runs regardless of the success or failure status of jobs in previous stages | Result aggregation, final reports, tasks that must run after both branches |

`when` does not replace `script`, does not decide the commands inside a job, and does not itself alter the success/failure result of the job. It only controls the execution condition. A job with `when: always` can still fail if its commands return an error exit code.

## on_success — the default flow

`on_success` is the default value for a job. The job only runs when jobs in previous stages have completed without errors that fail the pipeline. A job with `allow_failure: true` can fail, yet GitLab treats that failure as acceptable when evaluating conditions for subsequent stages.

Example pipeline consisting of prepare, test, and build:

~~~yaml
stages:
  - prepare
  - test
  - build

install_dependencies:
  stage: prepare
  script:
    - npm ci

unit_test:
  stage: test
  script:
    - npm test
  when: on_success

build_application:
  stage: build
  script:
    - npm run build
~~~

In the example, `unit_test` runs only after the `prepare` stage succeeds. `build_application` uses the default `on_success` behavior, so it runs only when the previous stage meets the success condition. You can omit the `when: on_success` line in `unit_test` without changing the behavior.

This is the appropriate organization for interdependent steps: if dependencies cannot be installed, tests do not run; if mandatory tests fail, the application is not built and released.

## on_failure — running when a previous stage fails

`on_failure` is for jobs that need to handle a failure that occurred in an earlier stage. For example, a pipeline can send a notification to the development team when testing fails:

~~~yaml
stages:
  - test
  - notify

unit_test:
  stage: test
  script:
    - ./ci/run-tests.sh

notify_test_failure:
  stage: notify
  when: on_failure
  script:
    - ./ci/send-failure-notification.sh
~~~

If `unit_test` fails in a way that fails the pipeline, the `notify_test_failure` job runs in the subsequent stage. If the test succeeds, the failure notification job does not run.

The key point is that `on_failure` evaluates jobs in previous stages, not jobs running in parallel within the same stage. If you place the failure notification job in the same stage as the test job, a test failure in the same stage is not a failure of a previous stage with respect to the notification job. Therefore, place the error-handling job in a later stage.

An `on_failure` job can also be used to collect information or invoke a recovery procedure. Limit the impact of the script and ensure it can run safely when part of the system is already in a failed state.

## always — running whether the previous stage succeeds or fails

`always` allows a job to run regardless of the outcome of jobs in previous stages. For example, after tests finish, the team wants to generate a summary of results in all cases:

~~~yaml
stages:
  - test
  - report

integration_test:
  stage: test
  script:
    - ./ci/run-integration-tests.sh

collect_test_summary:
  stage: report
  when: always
  script:
    - ./ci/create-test-summary.sh
~~~

Whether `integration_test` succeeds or fails, `collect_test_summary` is still scheduled to run as long as the pipeline remains active and other conditions permit. This is a suitable choice for summary reports, log collection, or post-test tasks that do not depend on the pass/fail result.

`always` does not mean the job is guaranteed to run in every situation. The job can still not run if the pipeline is canceled, the job is excluded from the pipeline by `rules`, the pipeline fails to be created, no Runner picks up the job, or another dependency condition is not met. `always` also does not recover a lost Runner or a stopped environment.

Do not use `always` for a production deployment step if that step is only allowed to run after tests succeed. In that case, use `on_success` or an appropriate rule condition.

## Comparing behavior across states

Suppose a pipeline has one testing job in the `test` stage, followed by three jobs in the `follow_up` stage. The table below describes the execution conditions according to the test job status:

| Test stage result | on_success job | on_failure job | always job |
|---|---|---|---|
| All jobs succeed | Runs | Does not run | Runs |
| A job fails and fails the pipeline | Does not run | Runs | Runs |
| A job fails with `allow_failure: true` | Runs | Does not run because the failure is accepted | Runs |
| Pipeline is canceled before follow-up jobs start | Not guaranteed to run | Not guaranteed to run | Not guaranteed to run |

This table assumes the job is added to the pipeline and no other conditions such as `rules`, `needs`, manual, or Runner restrictions prevent execution.

## Effect of allow_failure

`allow_failure` determines whether a job's failure causes the pipeline to be considered failed. By default, an allowed failure (`allow_failure: true`) is treated as a success when evaluating conditions for subsequent jobs.

Example:

~~~yaml
stages:
  - test
  - notify
  - build

experimental_test:
  stage: test
  allow_failure: true
  script:
    - ./ci/run-experimental-tests.sh

notify_failure:
  stage: notify
  when: on_failure
  script:
    - ./ci/notify-pipeline-failure.sh

build_application:
  stage: build
  script:
    - ./ci/build.sh
~~~

If `experimental_test` fails while `allow_failure: true` is set, the pipeline can still proceed to `build_application`; the `notify_failure` job is not triggered solely because of that allowed failure. This is useful for experimental tests or quality warnings that are not yet release-blocking conditions.

If another job in a previous stage fails without being allowed to fail, `notify_failure` can still run. Treat `allow_failure` as part of your quality policy: which failures only need to be recorded, and which failures must block the downstream flow.

## Combining when with rules

`rules` decides whether a job is added to the pipeline and can set `when` for the job when a rule matches. GitLab evaluates rules from top to bottom and uses the first matching rule. `when` inside a rule can override the job-level `when` value.

Example of sending failure notifications only on the default branch:

~~~yaml
notify_default_branch_failure:
  stage: notify
  script:
    - ./ci/notify-failure.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: on_failure
    - when: never
~~~

In the example:

1. If the pipeline runs on the default branch, the first rule matches and the job is configured to run when a previous stage fails.
2. If the branch is not the default branch, the second rule matches and `when: never` excludes the job from the pipeline.
3. If no rule matches, the job is not added to the pipeline.

Do not confuse `when: never` with a job that gets run and then skipped inside a script. The job is excluded from the pipeline at the configuration evaluation step.

### Job-level when and rules:when

When a job has both job-level `when` and `rules`, check the first matching rule. If that rule declares `when`, that value is used for the matched case and overrides the job-level `when`. If the rule does not declare `when`, the job behavior is determined by the default configuration or the applicable job-level value.

Example:

~~~yaml
cleanup:
  stage: cleanup
  when: always
  script:
    - ./ci/cleanup-workspace.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
~~~

The job is only added to pipelines on the default branch; when added, it retains the job-level `always` behavior. On other branches, the `never` rule excludes the job from the pipeline. If you want different execution conditions per branch, declare `when` explicitly in each rule so readers can inspect it easily.

## Distinguishing job when from artifacts:when

This is one of the easiest points to confuse. Job-level `when` decides whether the job runs or not. `artifacts:when` decides when the Runner uploads regular artifacts after the job finishes.

| Location | Scope | Example |
|---|---|---|
| Job `when` | Job execution condition | `when: on_failure` |
| `rules:when` | Job execution condition in a matched rule | `when: always` inside a rule |
| `artifacts:when` | Upload condition for regular artifacts | `artifacts: when: always` |
| `workflow:rules:when` | Pipeline creation condition | `workflow: rules: - when: always` |

For example, a test job always runs in the normal flow, but logs need to be kept when tests fail:

~~~yaml
unit_test:
  stage: test
  script:
    - mkdir -p reports
    - ./ci/run-tests.sh > reports/test.log 2>&1
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 1 week
~~~

Here there is no job-level `when: always`. The test job still follows the default `on_success` execution condition. `artifacts:when: always` only instructs the Runner to upload the `reports/` directory after the job runs, even if the script returns an error. This attribute does not make the job run after a previous stage fails.

For reports declared with `artifacts:reports`, GitLab uploads the report regardless of whether the job succeeds or fails, provided the Runner can complete the upload step. If you also want to download the report file directly as a regular artifact, declare the path in `artifacts:paths` as well.

## Distinguishing from workflow:rules

`workflow:rules` decides whether the pipeline itself is created. It is evaluated before GitLab creates the jobs. This is a higher control level than job-level `when`.

Example:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: always
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: always
    - when: never
~~~

The pipeline is only created for merge request events or the default branch. `workflow:rules:when` uses options like `always` and `never`; it does not use `on_success` or `on_failure` to react to job status, because the pipeline has not run any jobs at that point.

If the workflow excludes the pipeline, no job inside the pipeline is executed, including jobs with `when: always`.

## Stages and the scope of when

In a default stage-based pipeline, jobs in the same stage usually run in parallel. The next stage starts only after jobs in the previous stage finish according to the pipeline's status rules.

Because `on_failure` evaluates failures in previous stages, an error-handling job should be in a stage after the job that can fail:

~~~yaml
stages:
  - test
  - diagnostics
  - release

test_application:
  stage: test
  script:
    - ./ci/test.sh

collect_diagnostics:
  stage: diagnostics
  when: on_failure
  script:
    - ./ci/collect-diagnostics.sh

release_application:
  stage: release
  script:
    - ./ci/release.sh
~~~

If the test fails, the diagnostics job can run in the next stage; release uses the default `on_success`, so it does not run once the pipeline has failed. If the test succeeds, diagnostics does not run and release can proceed.

Do not place the diagnostics job in the same stage as the test if the intent is to react to test failures. Jobs in the same stage are not considered previous-stage jobs for each other.

## Combining when with needs

`needs` creates direct dependencies between jobs and allows the pipeline to run as a graph instead of waiting for the entire previous stage to finish. A job can start as soon as its declared dependencies finish, even while other jobs in earlier stages are still running.

Example:

~~~yaml
stages:
  - build
  - test
  - report

build_app:
  stage: build
  script:
    - ./ci/build.sh

unit_test:
  stage: test
  needs:
    - build_app
  script:
    - ./ci/unit-test.sh

collect_report:
  stage: report
  needs:
    - unit_test
  when: always
  script:
    - ./ci/collect-report.sh
~~~

Here `needs` specifies which job must finish before the dependent job. `when` continues to express the job's status condition. When using a DAG, do not infer start times solely from stage names; read the `needs` list, `when`, and `allow_failure` together.

In particular, if a dependent job can fail, test the pipeline behavior for all cases: dependency succeeding, failing, and allowed to fail. For critical pipelines, test the DAG configuration on the target GitLab instance before adopting it in the release process.

## Pipeline pattern: testing, failure notification, and final reporting

The example below combines the three values for three different purposes:

~~~yaml
stages:
  - prepare
  - test
  - notify
  - report
  - deploy

prepare:
  stage: prepare
  script:
    - ./ci/prepare.sh

test:
  stage: test
  script:
    - mkdir -p reports
    - ./ci/test.sh
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 1 week

notify_failure:
  stage: notify
  when: on_failure
  script:
    - ./ci/notify-failure.sh

create_summary:
  stage: report
  when: always
  script:
    - ./ci/create-summary.sh

deploy:
  stage: deploy
  when: on_success
  script:
    - ./ci/deploy.sh
~~~

Execution flow:

1. `prepare` runs first; if it fails, regular jobs in later stages do not run.
2. `test` runs if prepare succeeds. Logs in `reports/` are uploaded according to `artifacts:when: always` after the job finishes.
3. If test fails and causes the pipeline to fail, `notify_failure` runs in the subsequent stage.
4. `create_summary` runs regardless of the status of previous stages as long as the pipeline remains active.
5. `deploy` runs only when the pipeline meets the `on_success` condition; mandatory failures in previous stages prevent the deploy step.

In production systems, notification and reporting scripts need to handle cases where files do not exist or the notification service is temporarily unavailable. Do not let secondary collection errors obscure information about the original test failure.

## Common issues and troubleshooting

### Failure notification job does not run

Check whether the job is in a stage after the failing job. Verify that the earlier failure is not marked `allow_failure: true`, that rules add the job to the pipeline, and that the pipeline was not canceled.

### on_failure job is in the same stage as the test job

The job does not react to the failure of a job running in parallel in the same stage. Move the notification or diagnostics job to a subsequent stage.

### always job does not run when the pipeline fails

Check whether the pipeline was canceled, whether the job was excluded by `rules` or `workflow:rules`, whether a Runner picked up the job, and whether `needs` dependencies completed as configured. `always` does not bypass all operational conditions.

### deploy job still runs even when a test fails

Check whether the test has `allow_failure: true`, whether a rule sets `when: always`, and whether deploy properly depends on the test job. For a release step that must pass tests, keep `allow_failure: false` and use the appropriate `on_success` condition.

### Confusing artifacts:when with job when

`artifacts:when: always` only uploads files after the job; it does not make the job run when a previous stage fails. If you need a separate collection job that runs after a failure, create a job in a later stage with job-level `when: on_failure` or `always`.

### Workflow excludes the pipeline

If `workflow:rules` prevents pipeline creation, job-level `when` never gets a chance to apply. Check workflow conditions before investigating individual jobs.

### DAG runs in a different order than the expected stage order

Check `needs` and declared dependencies. A job can start earlier than other jobs in a stage before all stages finish. Define dependencies explicitly and test both success and failure branches.

## Decision workflow for choosing when

When designing a job, answer in order:

1. Should the job run in the normal success flow? Use `on_success` or leave the default.
2. Should the job run only when a previous stage fails? Use `on_failure` and place the job in a subsequent stage.
3. Does the job need to run in both pass and fail cases? Use `always`, provided the pipeline remains active and other conditions permit.
4. Does the job apply only to a specific branch, tag, or pipeline source? Use `rules` to control adding the job; declare `when` inside rules if behavior varies by condition.
5. Do you want to save files after a job instead of running a job? Use `artifacts:when`.
6. Do you want to prevent or allow creating the entire pipeline? Use `workflow:rules`.
7. Does the job have `needs`? Inspect the dependency graph and test the dependency states.
8. Is the previous job's failure allowed? Check `allow_failure` before expecting `on_failure` to be triggered.

## Key Takeaways

- Job-level `when` defaults to `on_success`.
- `on_success` runs in the success flow; `on_failure` reacts to failures in previous stages; `always` runs regardless of the success/failure status of previous stages.
- An `on_failure` job must be in a stage after the job that can fail; jobs in the same stage do not handle each other's failures via this mechanism.
- Failures with `allow_failure: true` are accepted and do not trigger `on_failure` solely because of that failure.
- `rules:when` can override job-level `when` for the matched rule; rules are evaluated in order and stop at the first match.
- `artifacts:when` controls file uploads, not job execution.
- `workflow:rules` controls pipeline creation; `when: always` on a job cannot recreate a pipeline already excluded by workflow rules.
- `needs` changes the dependency graph and when a job can start; review it alongside `when` and `allow_failure`.

## Self-Check Questions

1. If `when` is not declared in a job, what value does GitLab use and what is the execution condition?
2. Why must an `on_failure` job be placed in a stage after the testing job?
3. A test job fails with `allow_failure: true`. Will an `on_failure` job in a subsequent stage run solely because of that failure? Why?
4. How does job-level `when: always` differ from `artifacts:when: always`?
5. How can `workflow:rules` prevent a `when: always` job from running?
6. When adding `needs` to a pipeline, why can't you look only at stage order to predict when a job starts?
