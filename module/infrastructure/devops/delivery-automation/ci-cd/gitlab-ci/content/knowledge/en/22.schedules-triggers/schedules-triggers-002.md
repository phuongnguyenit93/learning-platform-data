# Cron Schedules, Timezones, and Scheduled Pipeline Ownership

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Not every automation task starts from a commit or merge request. Tasks such as periodic dependency checks, data synchronization, test environment cleanup, and report generation often need to run on a schedule.

GitLab pipeline schedules allow pipelines to be created using cron expressions. For a schedule to run reliably, designers must understand the five cron fields, the timezone attached to the schedule, execution timing limits, and the schedule owner's permissions. This lesson focuses on creating predictable schedules, transferring ownership, and inspecting periodic pipelines.

After this lesson, learners will be able to:

- Distinguish scheduled pipelines from pipelines triggered by pushes, merge requests, or the API.
- Read and write five-field cron expressions.
- Select an appropriate timezone, understand the UTC default, and avoid local-time mistakes.
- Explain why a pipeline may start later than the cron timestamp.
- Identify the permissions and responsibilities of a schedule owner.
- Transfer ownership when the schedule creator leaves the project or becomes inactive.
- Use `CI_PIPELINE_SOURCE == "schedule"` to select appropriate jobs.
- Manage inputs, variables, target refs, and execution history.

## 1. What is a scheduled pipeline?

A scheduled pipeline is a pipeline created by GitLab on a time-based schedule, independent of source code activity. It is well suited for recurring tasks even when the repository receives no new commits, such as:

- Nightly dependency or license scanning.
- Running integration tests during off-peak hours.
- Synchronizing data or refreshing search indexes.
- Cleaning up temporary resources and running periodic environment checks.
- Generating quality, performance, or system health reports.
- Checking expiring certificates, endpoints, or configurations.

Scheduled pipelines are not defined using a cron block inside `.gitlab-ci.yml`. Schedules are created in the project under **Build > Pipeline schedules** or via the API. The `.gitlab-ci.yml` file determines which jobs run when a pipeline has the `schedule` source.

Distinguishing pipeline sources:

| Source | `CI_PIPELINE_SOURCE` value | Example |
| --- | --- | --- |
| Push | `push` | Developer pushes a commit or tag. |
| Merge request | `merge_request_event` | An MR is created or updated. |
| Scheduled pipeline | `schedule` | The schedule's cron time is reached. |
| Web/manual pipeline | `web` | A user selects Run pipeline in the UI. |
| Pipeline trigger token | `trigger` | An external system calls the trigger endpoint. |
| Downstream multi-project | `pipeline` | Another project triggers the pipeline. |

This distinction prevents periodic maintenance jobs from running in every push or MR pipeline.

## 2. Creating a pipeline schedule in the GitLab UI

To create a schedule, a user needs the Developer, Maintainer, or Owner role in the project and a verified primary email address. If the schedule runs on a protected branch, the creator needs permission to merge into that branch.

Creation steps:

1. Open the GitLab project.
2. Select **Build > Pipeline schedules**.
3. Select **New schedule**.
4. Enter a recognizable description, such as `Nightly dependency audit`.
5. Choose a cron pattern or a preset interval.
6. Select the timezone for the schedule.
7. Select the target branch or tag.
8. Configure inputs or variables if the pipeline requires parameters.
9. Save the schedule and verify the next run time.

A schedule should have a description indicating its purpose, cadence, and responsible owner/team. A name like `Nightly dependency audit - main` is much easier to operate than a generic name like `Schedule 1`.

## 3. Cron expression structure

GitLab uses five-field cron expressions separated by spaces:

```text
┌──────────── minute (0-59)
│ ┌────────── hour (0-23)
│ │ ┌──────── day of month (1-31)
│ │ │ ┌────── month (1-12)
│ │ │ │ ┌──── day of week (0-6, Sunday to Saturday)
│ │ │ │ │
* * * * *
```

| Field | Values | Example |
| --- | --- | --- |
| Minute | `0-59` | `15` means the 15th minute. |
| Hour | `0-23` | `2` means 02:00. |
| Day of month | `1-31` | `1` means the first day of the month. |
| Month | `1-12` | `6` means June. |
| Day of week | `0-6` | `1` is Monday, `5` is Friday. |

Commonly used symbols:

- `*`: every value in that field.
- `,`: list multiple values, e.g., `1,15`.
- `-`: specify a range, e.g., `1-5`.
- `/`: step interval, e.g., `*/15` means every 15 units in that field.

Examples of reading cron expressions:

| Expression | Schedule |
| --- | --- |
| `0 * * * *` | At the top of every hour. |
| `15 3 * * *` | Daily at 03:15. |
| `0 2 * * 1-5` | At 02:00, Monday through Friday. |
| `30 6 * * 5` | Every Friday at 06:30. |
| `0 0 1 * *` | At 00:00 on the first day of each month. |
| `0 3 1,15 * *` | At 03:00 on the 1st and 15th of each month. |
| `*/15 * * * *` | Every 15 minutes, if the instance allows that frequency. |

GitLab uses the `fugit` library to parse cron expressions and supports some extended syntax such as `1#2` (the second Monday of the month). External cron testers may not support all of GitLab's extended syntax; verify using the schedule UI and the displayed next run time.

## 4. Choosing a cron cadence based on operational needs

Do not pick an interval just because the cron expression is easy to write. Determine how fresh the data needs to be, the cost of running the pipeline, and the impact if a run is delayed.

Examples:

```text
# Run dependency audit daily at 02:15
15 2 * * *

# Run integration tests Monday through Friday at 01:30
30 1 * * 1-5

# Generate weekly report on Mondays at 07:00
0 7 * * 1

# Clean up test environment on the first of each month at 04:00
0 4 1 * *
```

For heavy workloads, consider running during off-peak hours and staggering multiple schedules to avoid load spikes. If many projects all run at `0 * * * *`, a burst of pipelines may be queued simultaneously. You can stagger start minutes—such as `5 * * * *`, `15 * * * *`, and `25 * * * *`—to reduce concurrent load spikes.

Do not schedule runs every minute if the task does not require high freshness. Pipelines consume runners, generate many artifacts, and put load on GitLab or target systems.

## 5. Schedule timezone

Timezone is a property of the pipeline schedule. If unspecified, the default timezone is UTC. Schedule creators should explicitly choose a timezone so the cron expression reflects the intended business hours.

For example, a task that needs to run at 02:00 Vietnam time can be configured as:

```text
Cron: 0 2 * * *
Timezone: Asia/Ho_Chi_Minh
Target ref: main
```

`Asia/Ho_Chi_Minh` is the IANA timezone for Vietnam (UTC+07:00, with no current daylight saving time). Thus, this schedule is interpreted as 02:00 Vietnam time. If UTC is chosen instead of `Asia/Ho_Chi_Minh`, cron `0 2 * * *` runs at 02:00 UTC, which corresponds to 09:00 in Vietnam.

Key points to remember:

- A user's profile timezone does not automatically override the timezone stored on the schedule.
- The schedule's default timezone is UTC if no other timezone is selected.
- The GitLab API stores the timezone in the `cron_timezone` attribute.
- You can use GitLab-supported timezone names such as `Asia/Ho_Chi_Minh`, `Asia/Tokyo`, or `America/New_York`.
- When a schedule serves users in a region with daylight saving time (DST), the corresponding UTC time may shift seasonally.

For timezones with DST, check execution times around clock-change days. Some local hours may not exist or may repeat when clocks shift. If strict absolute timing is required, consider a UTC schedule and convert time within the task, or avoid scheduling during the DST transition window.

## 6. Cron does not guarantee exact-minute pipeline start times

Cron defines when a schedule becomes eligible for processing. It does not guarantee that jobs start to the exact second or that the pipeline finishes on time.

GitLab uses an internal background process called the pipeline schedule worker to find and enqueue due schedules. The worker does not run continuously; its frequency depends on instance configuration. On GitLab Self-Managed, administrators can configure `pipeline_schedule_worker_cron`. GitLab.com also enforces its own frequency limits.

When many schedules fall due at once or the system is busy, a pipeline may start several minutes late, or even later depending on load and batch processing. Therefore:

- Do not use scheduled pipelines as a real-time or hard real-time mechanism.
- If a task must finish before a deadline, schedule it early enough and include a completion check.
- Do not assume `*/1 * * * *` will run strictly every minute on every GitLab instance.
- Check the maximum frequency limit enforced by your instance.
- Monitor queue time and the actual pipeline start time.

On GitLab Self-Managed, administrators can adjust the schedule worker frequency in GitLab settings. Regular project users cannot bypass instance limits simply by entering a denser cron expression.

## 7. Scheduled pipeline owner

The user who creates a pipeline schedule becomes the schedule owner. The pipeline runs with the owner's permissions, not automatically with the permissions of the commit author or the last person who edited `.gitlab-ci.yml`.

The owner's permissions affect the ability to:

- Run pipelines on protected branches or protected tags.
- Access protected environments according to granted permissions.
- Use the CI/CD job token with its corresponding permission scope.
- Perform deployments or access resources that jobs are permitted to use.

Requirements to create a schedule:

- Have the Developer, Maintainer, or Owner role in the project.
- Have a verified primary email address.
- If targeting a protected branch, the owner needs permission to merge into that branch.

Because the pipeline runs with the owner's permissions, schedules should not be created by a personal account with higher privileges than the task needs. Use an owner aligned with operational responsibility, restrict permissions, and ensure a handover process exists when personnel change.

## 8. When the owner becomes inactive or leaves the project

If the owner is blocked or removed from the project, the schedule may become `Inactive` and stop running. This is a common reason an active schedule suddenly stops after a team member leaves.

A handover process should include:

1. Inventory active schedules and identify the current owner.
2. Identify the team or individual who will take over responsibility.
3. Verify the recipient's permissions, especially for protected branches and protected environments.
4. Have a Maintainer or Owner select **Take ownership** on the schedule.
5. Verify the new owner, active status, and next run time.
6. Manually test-run the schedule or monitor the next scheduled run.
7. Review related CI/CD variables, permissions, and audit trails.

Users with the Maintainer or Owner role in the project can take ownership of a schedule. After taking ownership, the schedule runs with the new owner's permissions. Handover can therefore change access to protected resources; verify permissions before re-enabling the schedule.

In the UI, this action is under **Build > Pipeline schedules > Take ownership**. The API also supports the `POST /projects/:id/pipeline_schedules/:pipeline_schedule_id/take_ownership` endpoint.

## 9. Selecting the target branch or tag

Each schedule runs pipelines against a specific target ref. The ref can be a branch or a tag. For periodic maintenance or checks, it is usually best to choose a stable branch such as `main`.

Example:

```text
Description: Nightly dependency audit
Cron: 15 2 * * 1-5
Timezone: Asia/Ho_Chi_Minh
Target ref: main
```

Keep in mind:

- A schedule on a branch runs the configuration and source code of that ref at the time the pipeline is created.
- If the branch advances, the next run uses the latest commit on that branch.
- A schedule on a tag stays pinned to that tag ref, which suits tasks that verify a released version.
- Protected branches/tags require the owner to have corresponding permissions.
- If the branch is deleted or renamed, the schedule may fail to create pipelines as expected.

For production tasks, avoid targeting an experimental branch or a mutable tag without a clear management process.

## 10. Selecting jobs to run in a scheduled pipeline

In `.gitlab-ci.yml`, use `CI_PIPELINE_SOURCE` to restrict jobs to schedules:

```yaml
stages:
  - audit
  - report

nightly_dependency_audit:
  stage: audit
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - ./ci/dependency-audit.sh

publish_audit_report:
  stage: report
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  needs:
    - nightly_dependency_audit
  script:
    - ./ci/publish-audit-report.sh
```

`rules` are evaluated when the pipeline is created. If a schedule needs to run a job but pipeline-level `workflow:rules` exclude `CI_PIPELINE_SOURCE == "schedule"`, the pipeline will not be created. Always inspect both pipeline-level `workflow:rules` and individual job `rules`.

If a job needs to run for both schedules and the default branch, you can declare multiple rules:

```yaml
smoke_test:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./ci/smoke-test.sh
```

Write specific conditions and check rule order to avoid accidentally running periodic jobs in every pipeline type.

## 11. Schedule variables and pipeline inputs

A schedule can pass configuration data into a pipeline in two main ways: CI/CD variables and pipeline inputs.

### Schedule variables

Variables configured on a schedule exist only in pipelines triggered by that schedule. They have high precedence in variable resolution and can override variables of the same name declared in `.gitlab-ci.yml`, the project, or the group.

Example:

```yaml
scheduled_report:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - ./ci/report.sh "$REPORT_SCOPE"
```

The schedule can define `REPORT_SCOPE=all` to choose the report scope. Avoid variable names that collide with predefined variables like `CI_COMMIT_SHA`, because overriding system variables can cause unpredictable pipeline behavior.

### Pipeline inputs

Starting in GitLab 17.11, schedules support configuring inputs declared via `spec:inputs`; this feature became generally available in GitLab 18.1. Inputs are better suited for pipeline configuration parameters because they allow declaring types, defaults, and valid options.

Example in `.gitlab-ci.yml`:

```yaml
spec:
  inputs:
    report_scope:
      type: string
      options:
        - changed
        - all
      default: changed
---

scheduled_report:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - ./ci/report.sh "$[[ inputs.report_scope ]]"
```

When creating the schedule, the user can set the `report_scope` input to `all` or `changed`. Each schedule can configure up to 20 inputs. The input values are applied each time the schedule triggers a pipeline.

Prefer inputs for pipeline control parameters when supported by your GitLab instance. Use CI/CD variables when environment-variable mechanics or legacy integrations require them; do not store passwords, tokens, or private keys in schedule variables.

## 12. Running a schedule manually and permission differences

Users with appropriate permissions can click **Run** next to a schedule to trigger a pipeline immediately without waiting for the next cron slot. This manual run does not alter the next scheduled run time.

Important note: when a user clicks Run to execute a schedule immediately, the pipeline runs with that user's permissions rather than the schedule owner's permissions. Consequently, the same schedule may behave differently between scheduled runs and manual runs if the two users have different permissions.

When investigating discrepancies, check:

- Whether the pipeline was created automatically by cron or triggered via the Run button.
- Who the schedule owner was at execution time.
- Who clicked Run if the pipeline was triggered manually.
- The executing user's protected branch, protected environment, and job token permissions.

Do not treat a successful manual Run as proof that the schedule owner also has sufficient permissions for the next scheduled run.

## 13. Managing schedules via the API

GitLab provides the Pipeline Schedules API to inventory, create, update, trigger, disable, and transfer ownership.

Key endpoints:

| Action | Method and endpoint |
| --- | --- |
| List project schedules | `GET /projects/:id/pipeline_schedules` |
| Get a single schedule | `GET /projects/:id/pipeline_schedules/:schedule_id` |
| Create a schedule | `POST /projects/:id/pipeline_schedules` |
| Update a schedule | `PUT /projects/:id/pipeline_schedules/:schedule_id` |
| Take ownership | `POST /projects/:id/pipeline_schedules/:schedule_id/take_ownership` |
| Delete a schedule | `DELETE /projects/:id/pipeline_schedules/:schedule_id` |
| List pipelines created by a schedule | `GET /projects/:id/pipeline_schedules/:schedule_id/pipelines` |

Example creating a schedule via the API:

```bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules" \
  --form "description=Nightly dependency audit" \
  --form "ref=main" \
  --form "cron=15 2 * * 1-5" \
  --form "cron_timezone=Asia/Ho_Chi_Minh" \
  --form "active=true"
```

The token must be stored securely in a secret store or protected environment variable; do not commit tokens to the repository or print them to logs. The API accepts `cron_timezone` using GitLab-supported timezone names and defaults to UTC if omitted.

You can use `glab schedule create` or `glab schedule update` to manage schedules from the terminal. Verify your GitLab CLI version and target project before automating these operations.

## 14. Monitoring history and verifying schedules

After creating a schedule, do not just look at its Active status. Verify that actual pipelines are created and the expected jobs run.

Verification steps:

1. Open **Build > Pipeline schedules** and verify description, cron, timezone, target ref, owner, and Active status.
2. Check the next run timestamp (`Next run`).
3. Inspect the list of pipelines created by the schedule.
4. Open the most recent pipeline and confirm `CI_PIPELINE_SOURCE` is `schedule`.
5. Verify the pipeline's commit SHA and ref.
6. Check which jobs were included or skipped by `rules`.
7. Check runner queue times, job logs, artifacts, and error messages.
8. Set up alerts if the schedule fails to create a pipeline within the expected window.

The API can return `active`, `cron`, `cron_timezone`, `next_run_at`, `last_pipeline`, and `owner`. The endpoint listing pipelines created by a schedule can be filtered by status such as `pending`, `running`, `success`, `failed`, or `canceled`.

## 15. Common errors and troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Pipeline runs at the wrong hour | Schedule uses UTC or a timezone that does not match business hours. | Check `cron_timezone`, `Next run`, and UTC/local conversion. |
| Pipeline starts late | Schedule worker, queue, or runners are busy. | Check queue time, instance frequency, and stagger schedules. |
| Schedule becomes Inactive | Owner was blocked or removed from the project. | A Maintainer/Owner takes ownership and verifies permissions. |
| Schedule creates no pipeline | Target ref does not exist, `.gitlab-ci.yml` is invalid, or workflow excludes the schedule source. | Check ref, CI Lint, and `workflow:rules`. |
| Periodic job does not appear | `rules` do not match `CI_PIPELINE_SOURCE == "schedule"`. | Check job rules and pipeline source. |
| Periodic deploy rejected | Schedule owner lacks protected branch/environment permission. | Verify the owner and corresponding merge/deploy permissions. |
| Manual Run succeeds but cron fails | The user who clicked Run has different permissions than the schedule owner. | Check the owner's identity and permissions. |
| Pipeline receives unexpected variable value | A schedule variable collides with and overrides another variable. | Rename the variable or use constrained inputs. |
| Clustered schedules cause overload | Multiple schedules share the same start minute. | Stagger start minutes and monitor runner capacity. |
| Schedule stops after staff departure | Schedule depended on the former owner's permissions. | Transfer ownership before the account is deactivated. |

## 16. Comprehensive example: nightly audit in Vietnam time

Suppose a team needs to run a dependency audit Monday through Friday at 02:15 Vietnam time. The schedule is created with:

```text
Description: Nightly dependency audit
Cron: 15 2 * * 1-5
Timezone: Asia/Ho_Chi_Minh
Target ref: main
Owner: maintainer responsible for CI operations
Input: report_scope = all
```

Jobs in `.gitlab-ci.yml`:

```yaml
stages:
  - audit
  - report

nightly_dependency_audit:
  stage: audit
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - ./ci/dependency-audit.sh --scope all
  artifacts:
    when: always
    paths:
      - reports/dependency-audit.json
    expire_in: 14 days

publish_nightly_report:
  stage: report
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  needs:
    - job: nightly_dependency_audit
      artifacts: true
  script:
    - ./ci/publish-report.sh reports/dependency-audit.json
```

Operational flow:

1. The schedule worker enqueues the pipeline when the schedule falls due.
2. The pipeline is created on ref `main` with source `schedule`.
3. `nightly_dependency_audit` runs because its rule matches.
4. The report is saved as an artifact for investigation if the job fails.
5. `publish_nightly_report` receives the artifact and publishes the result.
6. The owner monitors the latest pipeline and intervenes if the schedule becomes inactive or delayed.

This example assumes the scripts, report path, and runners are already configured. If the report is mandatory for publishing, let a failed audit job halt the pipeline via default behavior; do not use `allow_failure: true` to mask failures.

## 17. Principles for managing cron, timezones, and ownership

- Use five-field cron expressions and double-check how each field reads before saving.
- Choose a timezone explicitly; do not assume the browser display time is the schedule's timezone.
- Use `Asia/Ho_Chi_Minh` for Vietnam-time schedules; check DST if using regions that observe clock changes.
- Understand that the schedule worker and runner queue can delay pipeline start times.
- Choose frequencies based on operational need and GitLab instance limits.
- Choose a stable target branch/tag with appropriate permissions.
- Use `CI_PIPELINE_SOURCE == "schedule"` to scope periodic jobs.
- Prefer pipeline inputs for configuration parameters; do not store secrets in schedule variables.
- Record the responsible owner and team for every schedule.
- Transfer ownership before an owner leaves the project or is deactivated.
- Distinguish the schedule owner's permissions from those of a user clicking Run manually.
- Monitor Next run, last pipeline, queue time, and status history.

A scheduled pipeline is reliable only when its cron expression, timezone, owner permissions, and job conditions are all correct. When these factors are clearly managed, teams can automate recurring tasks, hand over operations safely, and detect drifted or stopped schedules early.

## References

- [GitLab Docs: Scheduled pipelines](https://docs.gitlab.com/ci/pipelines/schedules/)
- [GitLab Docs: Cron syntax](https://docs.gitlab.com/topics/cron/)
- [GitLab Docs: Pipeline schedules API](https://docs.gitlab.com/api/pipeline_schedules/)
- [GitLab Docs: CI/CD limits — maximum scheduled pipeline frequency](https://docs.gitlab.com/administration/cicd/limits/)
- [GitLab Docs: CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
