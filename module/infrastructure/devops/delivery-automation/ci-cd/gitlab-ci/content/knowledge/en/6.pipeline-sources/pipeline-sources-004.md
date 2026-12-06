# Scheduled Pipelines and Owner Identity Context

## Objectives

After this lesson, you can create a pipeline that runs on a schedule using cron, configure jobs to run only when the trigger source is `schedule`, and identify the user identity GitLab uses as the execution permission context. You will also learn how to verify schedules, troubleshoot when a schedule stops running, and manage configuration variables safely.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`. In addition to pipelines created on push or merge request events, GitLab supports pipeline schedules to automatically run periodic checks, generate reports, or perform maintenance tasks.

## What is a pipeline schedule?

A pipeline schedule is a recurring pipeline run configured in a GitLab project. Instead of waiting for a new commit, GitLab uses a cron expression and a selected timezone to determine when to create a pipeline. A schedule is tied to a target branch or tag and can include its own variables.

Examples of cron expressions:

| Expression | Expected schedule |
| --- | --- |
| `0 2 * * *` | Every day at 02:00. |
| `0 2 * * 1-5` | Monday through Friday at 02:00. |
| `30 6 * * 1` | Every Monday at 06:30. |
| `0 0 1 * *` | First day of every month at 00:00. |

A standard cron expression consists of five fields in order: minute, hour, day of month, month, and day of week. Choose an explicit timezone in the schedule configuration and verify the next run time displayed by GitLab. The timezone directly affects when the pipeline is created; do not assume cron hours correspond to your local machine's time.

Pipeline schedules are useful for tasks that do not need to wait for source code changes, such as running nightly regression tests, periodic dependency scans, generating reports, or checking system health.

## Creating a schedule in GitLab

In the project, open **Build > Pipeline schedules** and create a new schedule. Depending on the GitLab version, the menu item may appear as **CI/CD > Schedules**. Configure the key settings:

1. **Description:** give it a clear name, such as `Nightly regression tests`.
2. **Interval pattern:** enter a cron expression, such as `0 2 * * 1-5`.
3. **Cron timezone:** select the desired timezone and check the next run time.
4. **Target branch or tag:** select the ref the pipeline will use. The schedule runs on this ref, so ensure the ref contains the intended version of `.gitlab-ci.yml`.
5. **Inputs or Variables:** pass required configuration values if the project uses them.
6. **Owner:** the user who initially creates the schedule becomes the schedule owner. Confirm that this account has the necessary permissions on the project and target ref.

Save the schedule and verify its status and next run time. You can also run the schedule manually from the UI to test the configuration without waiting for the next cron trigger.

## Identifying the pipeline source with `CI_PIPELINE_SOURCE`

GitLab provides the predefined variable `CI_PIPELINE_SOURCE` to indicate how a pipeline was created. For a pipeline schedule, the value of this variable is `schedule`. Other common values include `push`, `merge_request_event`, `web`, `api`, `trigger`, and `parent_pipeline`.

You can use this variable in `workflow: rules` to decide which sources are allowed to create pipelines, and in per-job `rules` to decide which jobs appear in the pipeline.

The following example allows pipelines to be created from pushes and schedules while separating scheduled check jobs from commit check jobs:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never

stages:
  - verify
  - report

scheduled_audit:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - echo "Source: $CI_PIPELINE_SOURCE"
    - echo "Schedule owner context: $GITLAB_USER_LOGIN"
    - npm ci
    - npm run audit

push_tests:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
  script:
    - npm ci
    - npm test

scheduled_report:
  stage: report
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - echo "Generate scheduled report"
```

In this example:

- `workflow: rules` controls whether pipelines are created for `schedule` or `push` sources. The trailing `when: never` rule excludes unlisted sources.
- `scheduled_audit` and `scheduled_report` appear only in pipelines where `CI_PIPELINE_SOURCE` is `schedule`.
- `push_tests` appears only in pipelines created from pushes.
- `GITLAB_USER_LOGIN` helps observe the account associated with the run in the log. Do not rely on a single log line as the sole basis for access decisions; check the schedule owner and project membership permissions.

If `workflow: rules` does not permit the `schedule` source, GitLab will not create the scheduled pipeline. If pipeline creation is allowed but a job's `rules` do not match, that job will not be added to the pipeline. When investigating a schedule, check both layers of conditions.

## How does the schedule owner's identity affect execution?

An important aspect of pipeline schedules is that each schedule has an **owner**. The pipeline runs under the permissions of the schedule owner. This person may differ from the author of the latest commit, the person viewing the pipeline, or anyone currently logged into the UI when the pipeline runs.

For example, a Maintainer creates a nightly schedule on the `main` branch. Later, a Developer pushes a new commit to `main`. When the scheduled run time arrives, the pipeline uses the configuration at the target ref and the permission context of the schedule owner; it does not automatically switch to running under the permissions of the developer who pushed the latest commit.

The owner context matters when a pipeline needs to access permission-controlled resources, such as protected refs, protected CI/CD variables, or protected deployment environments. If the owner lacks appropriate permissions, a job may fail to access resources or a deployment action may be rejected. Exact permissions also depend on the project and environment protection settings.

Therefore, when creating schedules for critical tasks:

- Use an account with appropriate permissions and maintained membership in the project.
- Choose the correct target branch or tag; if the ref is protected, verify that the owner satisfies that ref's permission policy.
- For deployment jobs, verify permission to deploy to protected environments and any related approval rules.
- Monitor owner and schedule status after personnel or access changes.

If the owner is blocked or loses access to the project, the schedule may become inactive or stop running as expected. In that case, a project Maintainer or Owner needs to review the schedule and take ownership (**Take ownership**) if appropriate under internal policy. After transferring ownership, re-verify permissions on the ref, protected variables, and target environments because the execution permission context has changed.

## Schedule configuration variables

A schedule can carry its own variables to alter pipeline behavior without modifying `.gitlab-ci.yml`. For instance, you can create an `AUDIT_SCOPE` variable with value `dependencies` for a dependency-scanning job, or `REPORT_FORMAT` with value `json` to choose the report format.

```yaml
scheduled_audit:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - echo "Audit scope: $AUDIT_SCOPE"
    - npm ci
    - npm run audit -- --scope "$AUDIT_SCOPE"
```

Declare `AUDIT_SCOPE` in the schedule's Variables section. This allows the same pipeline configuration to run different audit scopes per schedule. Name variables clearly, document them, and provide appropriate default values if the job can be run from multiple sources.

Do not store tokens, passwords, or access keys as plain-text values in a schedule. Use CI/CD variables at the project or group level with appropriate protection attributes such as masked/hidden and protected. Grant secret access only to jobs that genuinely need them; protected variables are only available when the pipeline runs on a protected ref as configured in GitLab.

## Distinguishing schedules from other trigger sources

| Source | `CI_PIPELINE_SOURCE` | When typically used? |
| --- | --- | --- |
| Push | `push` | Verify changes after commits are pushed to a branch or tag. |
| Merge request | `merge_request_event` | Verify changes within the merge request workflow. |
| Schedule | `schedule` | Run periodically via cron, even without new commits. |
| Web | `web` | A user manually creates a pipeline from the GitLab UI. |
| API | `api` | A system or script calls the API to create a pipeline. |
| Trigger token | `trigger` | A pipeline is triggered using a trigger token. |

Do not assume every pipeline running on `main` is a push pipeline. The same branch can receive pipelines from pushes, schedules, web, or API. If a job should run only on a schedule, check `CI_PIPELINE_SOURCE` rather than checking the branch name alone.

## Investigating when a schedule does not run

When the expected time passes and no pipeline appears, check in order:

1. **Schedule is active:** confirm the schedule is not paused and the scheduled run time has arrived.
2. **Cron and timezone:** verify the five cron fields, timezone, and the next run time displayed by GitLab.
3. **Target ref:** confirm the branch/tag still exists and contains the expected `.gitlab-ci.yml` configuration.
4. **Owner:** confirm the schedule owner account is active, still has project access, and holds the required permissions on the target ref.
5. **Workflow rules:** confirm `workflow: rules` permits `CI_PIPELINE_SOURCE == "schedule"`.
6. **Job rules:** confirm the intended jobs have rules matching the `schedule` source.
7. **Runners and logs:** if the pipeline was created but jobs stay `pending`, check runners, tags, and runner status; if jobs `failed`, read the logs to identify the error.

| Symptom | What to check |
| --- | --- |
| No new pipeline created | Check whether the schedule is active, cron/timezone, owner, target ref, and `workflow: rules`. |
| Pipeline exists but periodic job is missing | Check whether job `rules` compare against `schedule` properly. |
| Job cannot access protected variable | Check whether the pipeline ref is protected and the variable has the right project/group scope. |
| Deploy job rejected | Check owner/permission context, protected environment, deploy permissions, and approval rules. |
| Pipeline created but job is `pending` | Check whether runners are active and match the job's tags. |
| Schedule stopped after membership change | Check whether the owner is still a project member and transfer ownership if needed. |

## Hands-on exercise

1. Create a daily schedule on a test branch, select an explicit timezone, and set the description to `Daily audit`.
2. Add a `scheduled_audit` job with the rule `if: '$CI_PIPELINE_SOURCE == "schedule"'` and have the job print the pipeline source and audit scope.
3. Add a `push_tests` job that runs only when the source is `push`; commit and push changes to observe the two pipeline types having different sets of jobs.
4. Add the `AUDIT_SCOPE` variable to the schedule, run the schedule manually, and verify the job receives the correct value.
5. Open the schedule details to confirm the owner. Verify the owner has the required permissions on the target branch and understand the impact if the owner's permissions change.
6. Temporarily pause and then re-enable the schedule to observe the schedule status and next run time.

Upon completion, you can organize periodic tasks using GitLab CI/CD and control pipeline sources with rules. Treat the schedule owner as part of the operational configuration: that account's permissions determine which resources the pipeline can use, so keep an appropriate owner assigned and re-verify whenever access permissions change.
