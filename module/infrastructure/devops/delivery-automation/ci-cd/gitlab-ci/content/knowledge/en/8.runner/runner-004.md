# Runner Tags for Routing Jobs to Matching Execution Capabilities

GitLab Runner executes the jobs declared in `.gitlab-ci.yml`. A project can have multiple Runners with different environments and capabilities: Linux or Windows, Docker or Shell executor, different CPU architectures, or specially installed tools. For GitLab to assign a job to an appropriate Runner, you attach tags to Runners and declare the required tags in the job.

A tag is a label used to select eligible Runners for a job. When designing pipelines, you need to understand how GitLab matches tags, how untagged jobs are handled, how to set default tags, and how to diagnose jobs waiting because no matching Runner is available.

## 1. Role of Runner Tags

A Runner is the agent that picks up jobs from GitLab and executes commands in `script` using its configured executor. The executor determines the runtime environment, such as Shell, Docker, or Kubernetes. Tags help GitLab select which of the available Runners are permitted to pick up a specific job.

A Runner's tags are configured in GitLab's Runner management settings. A job's tags are declared in `.gitlab-ci.yml` using the `tags` keyword:

~~~yaml
build-linux:
  stage: build
  tags:
    - linux
    - docker
  script:
    - echo "Build on a Linux Docker runner"
~~~

The `build-linux` job requires a Runner that has both `linux` and `docker` tags. GitLab considers only Runners satisfying the tag requirements and other availability conditions as candidates to pick up the job.

Tags do not automatically install software, change the executor, or create new capabilities on a Runner. If you attach the `docker` tag to a Runner using the Shell executor, GitLab will still run the job using the configured Shell executor. Administrators must apply labels that accurately reflect the real environment and keep that environment consistent.

## 2. Tag Matching Rules

GitLab requires a Runner to have **all** tags listed in the job. A Runner may have additional tags that the job does not request.

For example, a job declares:

~~~yaml
tags:
  - linux
  - docker
  - amd64
~~~

The following Runners are evaluated as follows:

| Tags on Runner | Eligible? | Reason |
| --- | --- | --- |
| `linux`, `docker`, `amd64` | Yes | Has all three tags required by the job. |
| `linux`, `docker`, `amd64`, `fast` | Yes | Has all required tags; extra tags do not cause issues. |
| `linux`, `docker` | No | Missing the `amd64` tag. |
| `linux`, `amd64` | No | Missing the `docker` tag. |
| `windows`, `docker`, `amd64` | No | Missing the `linux` tag. |

Tags are matched by exact name and are case-sensitive. For instance, `Linux` and `linux` are two distinct tags. Standardize lowercase naming, hyphenation, and a tag catalog across the project to avoid hard-to-spot discrepancies.

~~~mermaid
flowchart TD
    A[Job requires linux + docker + amd64] --> B{Does Runner have all three tags?}
    B -->|Yes| C[Runner is eligible by tags]
    B -->|No| D[Runner does not pick up this job]
    C --> E{Is Runner active and allowed to pick up job?}
    E -->|Yes| F[Runner can pick up job]
    E -->|No| G[Job continues waiting for another matching Runner]
~~~

Tag matching is only one condition for selecting a Runner; it does not guarantee the job will run immediately. The Runner must also be active, not paused, have an available execution slot, and be permitted to pick up jobs from the project or group. Protected runner policies and access permissions may also restrict job pickup.

## 3. Routing Jobs to Different Environments

A pipeline can contain jobs that need different runtime environments. For example, a project needs to build on Linux Docker and run compatibility tests on Windows:

~~~yaml
stages:
  - build
  - test

build-linux:
  stage: build
  tags:
    - linux
    - docker
    - amd64
  script:
    - echo "Build application on Linux"

test-windows:
  stage: test
  tags:
    - windows
    - powershell
    - amd64
  script:
    - Write-Output "Run compatibility tests on Windows"
~~~

Administrators must ensure at least one matching Runner exists for every tag combination requested by jobs. If only Linux Runners are available, `test-windows` cannot execute until a matching Windows Runner is provided or the job configuration is adjusted to match an available environment.

Tags can represent various execution capability attributes:

- Operating system: `linux`, `windows`, `macos`.
- Standardized executor or environment: `docker`, `shell`, `kubernetes`.
- Architecture: `amd64`, `arm64`.
- Toolset: `node20`, `java21`, `android-sdk`.
- Operational characteristics: `large-memory`, `gpu`, `fast-io`.

These tags are purely naming conventions. They are meaningful only when the Runner is properly configured and genuinely possesses the corresponding capability. For instance, a `java21` tag does not install JDK 21; an administrator must install or provide JDK 21 in the Runner's image or host environment.

## 4. Untagged Jobs and Runners Accepting Untagged Jobs

A job without a `tags` property is an untagged job. For a Runner to pick up this type of job, the Runner configuration must enable **Run untagged jobs**. If that option is disabled, the Runner will not pick up untagged jobs, even when the Runner is online and idle.

Example:

~~~yaml
quick-check:
  stage: test
  script:
    - echo "Run a job without runner tags"
~~~

The `quick-check` job does not request specific tags. GitLab can assign the job to any eligible Runner allowed to run untagged jobs. If all Runners available to the project have this option disabled, the job may stay in the `pending` state.

When a job specifies tags, the Runner must have all of the job's tags. A Runner lacking the matching tags cannot pick up the job simply because it allows untagged jobs. The Run untagged jobs option applies only to jobs without declared tags.

| Job configuration | Runner configuration | Result |
| --- | --- | --- |
| No `tags` | Run untagged jobs enabled | Runner can pick up the job if other conditions are met. |
| No `tags` | Run untagged jobs disabled | Runner does not pick up that job. |
| Has `tags: [linux]` | Runner has tag `linux` | Runner can pick up the job if other conditions are met. |
| Has `tags: [linux]` | Runner only has tag `docker` | Runner does not pick up that job. |

## 5. Declaring Default Tags for Jobs

If many jobs in a project use the same Runner group, you can declare default tags at the top level using `default: tags`. Jobs that do not declare their own `tags` inherit the default list:

~~~yaml
default:
  tags:
    - linux
    - docker

stages:
  - verify
  - test

lint:
  stage: verify
  script:
    - echo "Lint on the default Linux Docker runner"

unit-tests:
  stage: test
  script:
    - echo "Test on the default Linux Docker runner"

windows-tests:
  stage: test
  tags:
    - windows
    - powershell
  script:
    - Write-Output "Test on Windows"
~~~

In this example, `lint` and `unit-tests` use the default tags `linux` and `docker`. `windows-tests` declares its own `tags` and therefore uses `windows` and `powershell`; this list replaces the default tags rather than appending to them.

`default: tags` reduces configuration repetition, but should only be used when most jobs genuinely run on the same Runner group. For jobs requiring a different environment, declare explicit tags to keep routing clear.

## 6. Combining Tags with Protected Runners

Runner tags help select an execution environment; Runner protection policies restrict which refs or workflows are allowed to use that Runner. For production deployment jobs or tasks handling sensitive resources, you can configure a protected runner so that it only serves protected refs per GitLab policy.

For example, a production deployment job may require dedicated tags:

~~~yaml
deploy-production:
  stage: deploy
  tags:
    - linux
    - production-deploy
  script:
    - ./scripts/deploy-production.sh
~~~

Administrators must configure a Runner with tags `linux` and `production-deploy`, and apply the appropriate protected setting in GitLab. Having matching tags is still not enough if the Runner is restricted by ref, project, or access permissions.

Do not treat tags as a security boundary. Anyone with permission to edit `.gitlab-ci.yml` can change the tags a job requests; therefore, tags do not replace permission controls, protected branches/tags, protected environments, Runner access control, or secret protection. Use the appropriate protection mechanisms to determine who can run sensitive work and on which refs.

## 7. Designing a Maintainable Tag Catalog

A well-designed tag catalog lets pipeline authors choose the right capability without needing to know individual Runners. Name tags by meaningful attribute categories and maintain a consistent list:

| Category | Examples | Purpose |
| --- | --- | --- |
| Operating system | `linux`, `windows` | Select an environment compatible with commands and tools. |
| Executor or environment | `docker`, `shell` | Select a Runner pool configured with the corresponding executor. |
| Architecture | `amd64`, `arm64` | Select a machine or image matching the architecture. |
| Tools | `java21`, `node20` | Select a Runner with the required tool version installed or provided. |
| Resources | `large-memory`, `gpu` | Select a Runner pool with specialized resources. |
| Deployment target | `staging-deploy`, `production-deploy` | Route to a Runner pool dedicated to a release environment. |

Several principles to apply:

- Use names describing capabilities or purpose, not personal names or volatile hostnames.
- Maintain consistent casing and punctuation, such as lowercase with hyphens.
- Create tags only when there is a specific routing need; avoid an overly long, hard-to-maintain list.
- Do not attach a tag to a Runner if the actual environment does not support the described capability.
- Document tag owners and meanings in project or team operational procedures.
- Review job tags when Runners are upgraded, images change, executors switch, or Runners are decommissioned.

Overly generic tags like `build` or `test` usually fail to distinguish environment capabilities. If every Runner carries the same generic tag, jobs can be routed to incompatible environments. Combine sufficiently specific tags, such as `linux`, `docker`, and `arm64`.

## 8. Diagnosing Pending Jobs

When a job is in the `pending` state, GitLab has not yet found an eligible Runner or no matching Runner is ready. For tag routing issues, check in this order:

1. Open the job configuration and note every tag in `tags`.
2. Open Runner management for the project or group and identify which Runners have all of those tags.
3. Verify the Runner is online, not paused, and has available execution slots.
4. Check whether the Runner has access to the project and is restricted by ref or protected status.
5. If the job has no `tags`, check the Runner's Run untagged jobs setting.
6. If using `default: tags`, check whether the job overrides `tags` with its own list.
7. Check spelling, case sensitivity, and extra or missing tags between the job and the Runner.

Common situations:

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Tagged job stays `pending` | No Runner has all required tags | Add the accurate tags to a suitable Runner or adjust job tags to available capabilities. |
| Untagged job stays `pending` | Runners have Run untagged jobs disabled | Enable the option if project policy allows, or declare explicit tags on the job. |
| Job runs on an unexpected environment | Tags are too generic or misapplied to a Runner | Standardize the tag catalog and fix Runner labels to reflect the real environment. |
| Deployment job does not get a Runner | Runner is protected or ref does not satisfy policy | Check protected runner, protected branch/tag, and project permissions. |
| Windows job lands on a Linux Runner | Tags do not accurately reflect the OS or were misassigned | Use explicit OS tags and verify the Runner's environment. |

Messages on the job page usually indicate whether GitLab found no matching Runner or the Runner is not permitted to pick up the job. Combine that message with the actual tag list and Runner configuration to pinpoint the cause.

## 9. Hands-On Exercise

Create two Runner groups in a project or lab environment: one with tags `linux`, `docker`, and `amd64`; the other with tags `windows`, `powershell`, and `amd64`. Declare two jobs `build-linux` and `test-windows`, each requiring its matching tag set. Run the pipeline and verify which Runner picked up each job.

Next, add the `fast` tag to the Linux job without adding it to the Runner. Observe the job staying `pending`, then add the `fast` tag to an eligible Runner and rerun. Try removing one tag from the job's tag list to see that a job with fewer tags can still be picked up by a Runner that satisfies all remaining tags.

Finally, create a job without `tags`. Toggle Run untagged jobs off and on in the lab Runner to observe the difference. Add `default: tags` to the configuration file, then declare separate tags on the Windows job to confirm it uses its own tag list. Document how tags, Runner status, and protected policies jointly affect GitLab's Runner selection.

## References

- [GitLab Docs: Use tags to control which jobs a runner can run](https://docs.gitlab.com/ci/runners/configure_runners/#use-tags-to-control-which-jobs-a-runner-can-run)
- [GitLab Docs: Select a runner for a job](https://docs.gitlab.com/ci/runners/)
