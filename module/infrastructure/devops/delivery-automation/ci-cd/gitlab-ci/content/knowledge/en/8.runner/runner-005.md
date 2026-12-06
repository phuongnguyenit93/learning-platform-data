# Untagged Jobs and Runner Job Acceptance Policies

## Objectives

After this lesson, you can explain why a job without `tags` can still run or be held in the `pending` state. You will know how to check the `Run untagged jobs` policy, distinguish job tags from runner tags, and choose the right configuration so jobs are routed to the intended execution environment.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`. A runner is the component that picks up jobs from GitLab and executes commands in a configured environment. Understanding job acceptance policies helps you distribute work to the right runners, avoid jobs waiting indefinitely, and prevent sensitive tasks from landing on unsuitable runners.

## How Are Jobs Without `tags` Handled?

GitLab uses tags to match a job's requirements against a runner's capability to accept work. When a job has no tags, it is called an *untagged job*. Such a job is only picked up by a runner if the runner is eligible for the project and has the **Run untagged jobs** option enabled.

For example, the following job declares no `tags`:

```yaml
stages:
  - test

lint:
  stage: test
  script:
    - npm ci
    - npm run lint
```

GitLab does not arbitrarily assign a runner to the job. It searches for an active runner that can serve the project and allows untagged jobs. If no runner meets these conditions, the job remains in the `pending` state until a suitable runner becomes available or the configuration is adjusted.

## `Run untagged jobs` Is a Runner Policy

Each runner has its own configuration, which includes a list of tags and the **Run untagged jobs** option. This option determines whether the runner accepts jobs that do not declare tags.

| Runner configuration | Untagged job | Tagged job |
| --- | --- | --- |
| Runner has tag `linux`, `Run untagged jobs` disabled | Does not pick up. | Can pick up if all job tags are present in the runner's tags. |
| Runner has tag `linux`, `Run untagged jobs` enabled | Can pick up. | Can pick up if all job tags are present in the runner's tags. |
| Runner has no tags, `Run untagged jobs` enabled | Can pick up. | Cannot satisfy jobs requiring tags. |
| Runner has no tags, `Run untagged jobs` disabled | Does not pick up. | Cannot satisfy jobs requiring tags. |

Tag matching works in one direction: the runner must have all tags requested by the job. The runner may have extra tags. For example, a job requesting `linux` and `docker` is only picked up by a runner that has both tags.

```mermaid
flowchart TD
    A[Job is queued] --> B{Does job have tags?}
    B -->|No| C{Does runner enable Run untagged jobs?}
    B -->|Yes| D{Does runner have all job tags?}
    C -->|Yes| E[Runner is eligible for further checks]
    C -->|No| F[Runner does not pick up job]
    D -->|Yes| E
    D -->|No| F
    E --> G{Is runner active and permitted to run job?}
    G -->|Yes| H[Runner can pick up job]
    G -->|No| F
```

`Run untagged jobs` applies only to jobs without tags. Once a job specifies tags, the runner must match all of those tags; enabling untagged job acceptance does not bypass tag matching.

## Distinguishing Job Tags from Runner Tags

Tags in `.gitlab-ci.yml` describe the type of runner a job needs. Tags assigned to a runner in runner settings describe the environment or capabilities that the runner provides. This is a job routing mechanism, not a software installation mechanism.

For example, a runner with tags `linux` and `docker` can be selected for a job requiring both:

```yaml
build_container:
  stage: build
  tags:
    - linux
    - docker
  script:
    - docker build -t sample-app .
```

The runner must have both `linux` and `docker` in its tag list. If the runner only has the `linux` tag, it does not satisfy this job's requirements. Conversely, a runner with tags `linux`, `docker`, and `amd64` can still pick up the job because it includes both required tags.

The `docker` tag also does not install Docker or guarantee the `docker` command works. The runner's executor and environment must be configured to provide the tools, permissions, and resources the script requires. Tags only help GitLab select runners based on declared labels.

## Combining Tagged and Untagged Jobs

Suppose a project has two runners:

- `runner-general` has tag `linux` and enables **Run untagged jobs**.
- `runner-docker` has tags `linux` and `docker`, and disables **Run untagged jobs**.

The following pipeline has a lint job needing no special environment and a container build job needing Docker:

```yaml
stages:
  - verify
  - build

lint:
  stage: verify
  script:
    - npm ci
    - npm run lint

build_image:
  stage: build
  tags:
    - linux
    - docker
  script:
    - docker build -t sample-app:$CI_COMMIT_SHORT_SHA .
```

The `lint` job is untagged and can be picked up by `runner-general`. `runner-docker` will not pick up this job because `Run untagged jobs` is disabled on it. The `build_image` job requests both `linux` and `docker`, so only `runner-docker` matches the tags in this example.

```mermaid
flowchart LR
    A[lint: untagged] --> B[runner-general: linux, runs untagged]
    C[build_image: linux + docker] --> D[runner-docker: linux + docker]
```

This pattern helps you partition workloads by execution requirements. General-purpose jobs can use shared runners allowed to take untagged jobs; jobs needing Docker, GPUs, specific CPU architectures, or deployment environments should declare explicit tags and use appropriately managed runners.

## What Other Conditions Must a Runner Satisfy?

Matching tags and untagged policies is only part of runner selection. The runner must also be permitted to serve the project and be in a state able to accept work.

| Condition | Meaning during GitLab runner selection |
| --- | --- |
| Runner scope | Project runners serve only assigned projects; group runners serve projects in the group's scope; instance runners depend on instance policies and permissions. |
| Active status | Runner must be enabled, online, and not paused. Offline or paused runners do not pick up new jobs. |
| Tags | If the job has tags, the runner must have all requested tags. |
| Run untagged jobs | If the job has no tags, the runner must enable this option. |
| Protected runner | Runners marked protected only pick up jobs on protected refs per GitLab rules. |
| Execution capability | Executor, tool versions, system permissions, and runner resources must satisfy the script's requirements. |

Project runners, group runners, and instance runners have different scopes. A runner existing in the system is not guaranteed to be permitted to run jobs for the current project. Verify whether the runner is available to the project before investigating tags in depth.

A runner may be eligible yet busy or at its concurrency limit. In that case, the job must wait until a runner slot frees up. If the runner uses a different executor than the job expects, the script may still fail after the job is picked up.

## Enabling or Disabling Untagged Job Acceptance

In a project, open **Settings > CI/CD > Runners** (menu names or locations may vary by GitLab version). Locate the runner assigned to the project and open its edit configuration. Check the following fields:

- **Tags:** list of tags the runner uses to match job tags.
- **Run untagged jobs:** enable if the runner is allowed to accept jobs that do not declare `tags`.
- **Protected:** enable if the runner should only execute jobs on protected refs per project policy.
- **Paused/Active:** confirm the runner is active and not paused.

For group or instance runners, settings are managed at the corresponding scope and may be controlled by a Maintainer, Owner, or administrator. If you do not have permission to edit runner settings, ask the runner administrator to check the job acceptance policy and sharing scope.

Avoid enabling `Run untagged jobs` broadly on runners with access to sensitive environments. Untagged jobs can be dispatched to such a runner if it is within the project's scope and eligible. Use tags to route tasks requiring special environments, and restrict runners and secrets according to project/ref trust levels.

## When a Job Is in the `pending` State

If a job has no tags and is in the `pending` state, check in this order:

1. **Is the job truly untagged?** Check the effective job configuration after `default:tags` or `extends` inheritance is applied. A job that appears to have no `tags` in its own block may still inherit tags from shared configuration.
2. **Is the runner available to the project?** Check whether the runner belongs to a project, group, or instance and whether that scope covers the current project.
3. **Is Run untagged jobs enabled?** If all available runners disable this option, no runner will pick up an untagged job.
4. **Is the runner active?** Check that the runner is online, active, and not paused.
5. **Do protected settings match?** If the runner only runs jobs on protected refs, check whether the pipeline's branch or tag satisfies that condition.
6. **Does the runner have free slots?** Check concurrency and active jobs on the runner.

For tagged jobs, verify that all tags of the job are present on at least one eligible runner. Do not confuse enabling `Run untagged jobs` with allowing a runner to ignore a job's tags.

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Untagged job stays `pending` | No runner has `Run untagged jobs` enabled. | Enable the option on an appropriate runner or intentionally assign tags to the job. |
| Tagged job is not picked up | Runner lacks one or more tags required by the job. | Align tag lists or update job tag requirements to match the target environment. |
| Runner visible in project but does not pick up job | Runner is paused/offline, outside project scope, or out of slots. | Check status, sharing scope, and concurrency. |
| Job runs on an unintended runner | Multiple runners are eligible for the same untagged job. | Use explicit tags to constrain execution placement or adjust untagged policies. |
| Job starts but commands fail | Executor or runner environment lacks required tools or permissions. | Inspect image, executor, dependencies, and system permissions in job logs. |

## Hands-On Exercise

1. Create a `simple_check` job without declaring tags and observe which runner picks up the job.
2. Check the **Run untagged jobs** option on available runners; disable it on a test runner and observe that the job may stay `pending` if no other eligible runner remains.
3. Re-enable the option on a general-purpose runner permitted for the project and rerun the pipeline.
4. Create a `build_image` job with tags `linux` and `docker`; confirm that only a runner with both tags satisfies the job.
5. Try removing one tag from the runner or job in the test environment to observe the routing outcome.
6. Inspect job logs and runner details to verify that the actual executor provides the tools required by the script.

Upon completion, you can determine why an untagged job is picked up or waiting, and configure runners according to actual execution requirements. The `Run untagged jobs` policy, runner scope, tags, and active status must be evaluated together so pipelines run reliably and use the right environment.
