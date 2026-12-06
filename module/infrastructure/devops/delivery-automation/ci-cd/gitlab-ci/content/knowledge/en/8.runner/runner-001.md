# What is a Runner and its Relationship with the Installed GitLab Runner

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. A job is only executed when a suitable runner picks it up. Therefore, to understand where a pipeline runs, why a job stays in the pending state, and how to provision resources safely, it is necessary to distinguish between a runner configured in GitLab and the GitLab Runner program installed on the execution machine.

This lesson explains what a runner, GitLab Runner, and the runner manager component are, and describes how a job travels from GitLab to the execution machine. After this lesson, learners can:

- Distinguish the runner concept in GitLab from the GitLab Runner application installed on a machine.
- Describe the role of the runner manager and executor during job execution.
- Explain project, group, and instance runner scopes.
- Understand how GitLab selects a runner using tags, status, and protection conditions.
- Describe the process of installing, creating, and registering a runner at a conceptual level.
- Read basic runner configuration and relate it to `tags` and `image` in `.gitlab-ci.yml`.
- Recognize operational issues and principles for protecting job execution machines.

## 1. What is a Runner?

In GitLab CI/CD, a runner is the component that receives and executes jobs orchestrated by GitLab. A runner provides the environment and resources to run commands in `script`, such as CPU, memory, operating system, build tools, network connectivity, and required permissions.

A pipeline can contain multiple jobs. GitLab stores the pipeline configuration, determines which jobs need to run, and places those jobs into a queue. A suitable runner picks up the job, executes the commands, and sends logs and status back to GitLab. GitLab displays the results for developers to monitor.

A runner is not a job or a stage. A job describes the work to be done; a stage groups jobs by phase; a runner is where jobs are received and executed.

## 2. Distinguishing a Runner in GitLab from the GitLab Runner Application

These two terms are often used interchangeably in conversation, but they refer to two parts with different roles:

| Component | Where it exists | Role |
| --- | --- | --- |
| Runner record in GitLab | GitLab project, group, or instance | Represents a runner configured and managed in GitLab; holds settings such as scope, tags, status, and job eligibility. |
| GitLab Runner | Server, virtual machine, personal machine, or container environment | Open-source application installed and run as a process/service to connect to GitLab, pick up jobs, and execute them. |
| Runner manager | Machine or environment running a configured GitLab Runner process | Specific running instance that manages polling for jobs and handing them to an executor. A runner can be served by one or more managers depending on deployment architecture. |
| Executor | Component used by GitLab Runner | Determines whether a job runs directly on the host, inside a container, or in another environment. |

You can think of the runner record as the identity and configuration recognized by GitLab; GitLab Runner is the software running on the organization's infrastructure; and the runner manager is a specific process of that software actively connecting and working. When people say briefly "the runner runs the job", they usually mean both the runner configuration and the GitLab Runner process behind it.

GitLab Runner is not GitLab Server. GitLab Server manages repositories, pipelines, permissions, and the job queue. GitLab Runner runs outside GitLab Server or on designated infrastructure, communicating with GitLab over the network to fetch work and send back results.

## 3. How Does a Job Travel from GitLab to the Execution Machine?

The basic processing flow consists of the following steps:

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant Git as GitLab
    participant Runner as GitLab Runner
    participant Exec as Executor / runtime environment
    Dev->>Git: Push commit or create merge request
    Git->>Git: Create pipeline and enqueue job
    Runner->>Git: Poll for pending jobs
    Git-->>Runner: Assign matching job
    Runner->>Exec: Prepare environment and run script
    Exec-->>Runner: Logs, artifacts, and exit code
    Runner->>Git: Send status and results
    Git-->>Dev: Display pipeline status
```

GitLab Runner typically initiates outbound connections to GitLab to poll for and pick up jobs. This model allows runners to reside inside internal networks without requiring GitLab Server to open inbound connections to each runner machine. The execution machine still needs outbound network connectivity to GitLab and to any registries, package repositories, or services used by the job.

A runner only picks up a job when the matching conditions are satisfied. GitLab evaluates runner scope, tags, active status, whether it accepts untagged jobs, and constraints such as protected runners. If no suitable runner is available, the job waits in the queue in the pending state.

## 4. Runner Scopes: Project, Group, and Instance

GitLab supports managing runners at multiple scopes. The scope determines which projects can use the runner:

| Scope | Projects that can use it | Suitable use cases |
| --- | --- | --- |
| Project runner | The project assigned to that runner | A single project needs dedicated environment, tools, or deployment permissions. |
| Group runner | Projects within the permitted group | Multiple projects in the same team share a common toolchain or build infrastructure. |
| Instance runner | Projects across the GitLab instance per administrative policy | Organization provides shared CI/CD capacity across multiple groups. |

Shared runners help reduce operational overhead and scale easily, but access control is needed because jobs can execute code supplied by repositories. For sensitive work such as production deployment, internal network access, or privileged credentials, limit which projects can use the runner and apply appropriate protections.

A broad scope does not mean a runner automatically picks up every job. Tags, status, untagged job settings, and protection rules still restrict which jobs the runner receives.

## 5. Tags Help GitLab Select a Runner

A runner can be assigned one or more tags, such as `linux`, `docker`, `windows`, `gpu`, or `deploy-staging`. A job can declare tags in `.gitlab-ci.yml`:

```yaml
build_linux:
  stage: build
  tags:
    - linux
    - docker
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
```

In this example, a runner must have both `linux` and `docker` tags to match the job. Tag matching is a logical AND: if a job requires multiple tags, the runner must have all of them. Tags are routing labels; they do not install software, do not create a Docker executor, and do not guarantee the runner has sufficient CPU or memory.

A runner can be configured to accept jobs without tags (run untagged). If a job has no tags and the runner has this option disabled, the runner will not pick up that job. Conversely, if a job has tags that the runner does not fully have, the runner will not pick up the job either.

Name tags based on actual capabilities and intended purpose. For example, `linux-docker` can describe a runner pool using Linux and Docker; `deploy-production` can designate a production deployment runner pool with restricted permissions. Avoid adding tags arbitrarily just to clear a pending job, as that can route the job to the wrong environment.

## 6. Executor Determines Where a Job Runs

GitLab Runner supports multiple executors. The executor is a key configuration because it determines the isolation level and environment available to scripts.

| Executor | Execution method | Characteristics and notes |
| --- | --- | --- |
| Shell | Runs commands directly on the machine where GitLab Runner is installed | Easy to set up, uses tools installed on the host; jobs can affect the same host filesystem and resources. |
| Docker | Runs jobs inside a container from a selected image | More reproducible environment; tools depend on the image. Requires Docker Engine and proper permission configuration. |
| Kubernetes | Creates pods to run jobs in a cluster | Suitable for scaling on demand; requires configuring cluster access permissions, namespaces, and resources. |
| Other executors | Runs on other supported environments or platforms | Chosen based on infrastructure, isolation needs, and organizational operational requirements. |

With the Shell executor, the `image` field in a job does not create a container and does not change the host operating system. With the Docker executor, `image` determines the container environment used by the job:

```yaml
test:
  stage: test
  image: node:22-alpine
  tags:
    - linux
    - docker
  script:
    - node --version
    - npm ci
    - npm test
```

This job requires a runner that uses the Docker executor and has the matching tags. If the actual runner uses the Shell executor, `image: node:22-alpine` does not automatically install Node.js on that machine.

## 7. Installing and Registering GitLab Runner

For a machine to pick up jobs, both the GitLab Runner application and a runner record configured in GitLab are required. The general workflow is:

1. **Choose infrastructure:** identify the Linux or Windows machine, VM, container host, or Kubernetes cluster that will execute jobs.
2. **Install GitLab Runner:** install the application matching the OS and architecture, then run it as a managed service or process.
3. **Create the runner in GitLab:** choose project, group, or instance scope as needed and configure tags, job acceptance settings, and required constraints.
4. **Obtain the runner authentication token:** GitLab provides the credential used to link the GitLab Runner application to the runner record.
5. **Register/configure the runner:** provide the GitLab URL, token, and executor; configure default image or environment parameters if needed.
6. **Start and verify:** ensure the GitLab Runner service is running, can connect to GitLab, and appears in the appropriate state on the runner management page.
7. **Test with a sample job:** create a small job with matching tags, print tool versions, and confirm the runner picks up, executes, and reports results for the job.

GitLab has transitioned to the runner authentication token model for the modern runner creation workflow. Do not confuse the runner authentication token with the legacy registration token. The token is sensitive information: provide it only to runner administrators, store it in protected configuration, and do not commit it to repositories, logs, or artifacts.

## 8. Configuring GitLab Runner on the Machine

The GitLab Runner application typically stores its configuration in a `config.toml` file. The exact path depends on the installation method and operating system. Example configuration for a runner using the Docker executor:

```toml
concurrent = 4

[[runners]]
  name = "linux-docker-runner"
  url = "https://gitlab.example.com"
  token = "glrt-REDACTED"
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    volumes = ["/cache"]
```

Meaning of key settings:

- `concurrent`: limits the total number of jobs that can run concurrently across the GitLab Runner process per this configuration.
- `[[runners]]`: declares a runner managed by the application.
- `name`: name used by administrators to identify the runner.
- `url`: GitLab address that the runner connects to.
- `token`: runner authentication token; redacted in the example above and not a usable token.
- `executor`: execution environment type, here Docker.
- `image`: default image used if a job does not specify its own image.
- `privileged`: controls container privileged mode; enable only when explicitly required and after risk assessment.
- `volumes`: volumes mounted into containers, such as a cache directory.

This is an illustrative configuration, not a complete file to copy to every machine. Values such as URL, volume paths, resource limits, network policies, and access permissions must be adapted to your infrastructure. Never put real tokens in examples, public documentation, or source control systems.

## 9. Observing Status and Troubleshooting Runner Issues

The runner management page in GitLab helps administrators see a runner's scope, tags, whether it is active or paused, and whether it is picking up eligible jobs. Display labels may vary across GitLab versions, but common operational symptoms include:

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Job stays in pending state | No matching runner, runner offline, or runner busy. | Check runner scope, status, tags, and concurrency limits. |
| Runner does not pick up tagged job | Runner is missing one of the tags requested by the job. | Compare all tags of the job and the runner. |
| Untagged job is not picked up | Runner does not have run untagged jobs enabled. | Check the run untagged option and consider assigning explicit tags to the job. |
| Job needing protected runner is not picked up | Ref or runner does not meet protection conditions. | Check protected branch/tag, protected runner, and pipeline permissions. |
| Job fails before running script | Executor failed to initialize, missing image, or permission error. | Inspect runner logs, Docker/Kubernetes logs, and executor configuration. |
| Job runs slowly or queues up for a long time | Insufficient CPU/memory capacity or concurrency set too low. | Monitor host load, concurrent job count, and queue wait time. |
| Runner cannot connect to GitLab | DNS, network, proxy, TLS, or invalid token. | Check service logs, URL, outbound connectivity, and authentication credentials. |

When investigating a pending job, check the runner before modifying the script. A job that has not been picked up by a runner has not executed any command in `script`; issues at this stage usually lie in scope, tags, status, or connectivity.

## 10. Protecting Runners and Execution Environments

A runner executes repository code. Therefore, anyone with permission to modify `.gitlab-ci.yml` or script contents can make the runner execute commands within the permissions granted to that runner. Treat a runner as execution infrastructure with a security boundary.

Several important principles:

- Use dedicated or narrowly scoped runners for deployment jobs, internal network access, and tasks requiring privileged credentials.
- Enable protected runners and protect appropriate branches/tags when jobs may only run from controlled code.
- Do not run untrusted jobs on a shared Shell executor machine that holds sensitive data or permissions.
- Restrict permissions of the GitLab Runner service account; do not grant host administrator privileges unless required by the job.
- With the Docker executor, avoid enabling privileged mode unless truly necessary; control access to the Docker socket and mounted volumes.
- Do not leave tokens, SSH keys, or passwords in repositories, public images, logs, or artifacts.
- Keep GitLab Runner and execution images up to date; monitor vulnerabilities in the OS and installed tools.
- Monitor resources, cap concurrent jobs, and clean up workspaces appropriately.

For jobs from merge requests originating from untrusted branches or forks, carefully review which runners are allowed to pick up jobs and which secrets may be exposed in the environment. Runners shared across multiple teams should have clear isolation and access control policies.

## 11. Example Connecting a Runner to a Pipeline

Suppose an organization has a Linux runner using the Docker executor with tags `linux` and `docker`. A `.gitlab-ci.yml` file can target that runner as follows:

```yaml
stages:
  - verify
  - build

lint:
  stage: verify
  tags:
    - linux
    - docker
  image: node:22-alpine
  script:
    - npm ci
    - npm run lint

build:
  stage: build
  tags:
    - linux
    - docker
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
```

When the pipeline is created, GitLab looks for runners within the project's scope that satisfy the conditions. A runner with both tags becomes a candidate. The GitLab Runner installed on the machine polls for jobs, picks up the job when selected, uses the Docker executor to create a container from the Node.js image, runs the commands, and reports status and artifacts back to GitLab.

If you change the job's tags to `windows`, the Linux runner in the example is no longer eligible. If you remove the tags while the runner does not allow untagged jobs, the job may stay pending even though the runner is online. If the runner uses the Shell executor, `image` does not create a Node.js container; the host machine itself must have Node.js and npm installed.

## 12. When to Use Dedicated Runners vs. Shared Runners?

Shared runners are suitable for standard build and test jobs when the execution environment is standardized and no special permissions are needed. They help utilize resources efficiently and reduce administrative effort.

Dedicated runners are suitable when a project needs a specialized toolchain, specific hardware, connectivity to internal systems, compliance requirements, or restricted deployment permissions. For instance, a production deployment job can be routed exclusively to a protected runner inside the deployment network and restricted to protected refs.

Runner selection should be based on job type, source code trustworthiness, access permissions, and resource requirements. The higher the privileges a runner holds, the more tightly its allowed projects and triggerable users should be restricted.

## 13. Principles for Stable Runner Operations

- Distinguish between the runner record in GitLab, the GitLab Runner installed on the machine, and the connected runner manager.
- Choose project, group, or instance scope appropriate for the intended users.
- Use tags that describe actual capabilities and verify untagged job acceptance settings.
- Select the executor based on isolation needs, scalability, and required tools.
- Keep the runner authentication token secure and manage its credential lifecycle per organizational policy.
- Monitor status, logs, concurrency, and resources to resolve pending or slow jobs.
- Limit permissions and isolate runners used for sensitive workloads.
- Run a test pipeline to confirm the runner actually picks up the right jobs and reports results back to GitLab.

By understanding the relationship between the runner record, GitLab Runner application, runner manager, and executor, developers can identify which infrastructure a job will run on, why a job is or is not picked up, and what configuration is required to operate pipelines safely and reliably.
