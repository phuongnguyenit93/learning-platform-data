# Relationships Between Project, Repository, Pipeline, Job, and Runner

GitLab CI/CD organizes the automation workflow around five closely related concepts: **project**, **repository**, **pipeline**, **job**, and **runner**. A project is the management space for a product or service; a repository stores source code and change history; a pipeline describes a single run of the CI/CD process; a job is a specific task within that run; and a runner picks up and executes jobs.

By understanding the role of each component, learners can trace a change from the moment it is committed to Git until the source code is tested, packaged, and deployed. This is also the foundation for reading, writing, and troubleshooting `.gitlab-ci.yml` files.

## 1. Overview of the Relationships

The components can be visualized according to the following flow:

```mermaid
flowchart TD
    P[GitLab project] --> R[Git repository]
    P --> C[CI/CD configuration<br/>.gitlab-ci.yml]
    R -->|Commit, push, merge request| T[Pipeline trigger]
    C -->|Defines workflow and jobs| PL[Pipeline instance]
    T --> PL
    PL --> J[Jobs grouped by stages and dependencies]
    J -->|Waits for an eligible runner| RUN[GitLab Runner]
    RUN --> EX[Executor and execution environment]
    EX --> OUT[Logs, status, artifacts]
    OUT --> PL
```

The project is the overall management scope. The repository and CI/CD configuration file provide the source code along with automation rules. When an eligible event occurs, GitLab creates a pipeline according to the configuration. The pipeline contains jobs. Each job is assigned to an eligible runner for execution. Execution results are sent back to GitLab and determine the status of both the job and the entire pipeline.

A project can have many pipelines over time. Each pipeline can contain many jobs, and the same job definition can be executed multiple times across different pipelines. One runner can serve multiple jobs or multiple projects depending on its registration scope and administrative configuration.

## 2. Project and Repository: Management Scope and Source Code Storage

### What Is a Project?

In GitLab, a **project** is the management unit for a product, service, or software component. A project typically contains the main Git repository along with related collaboration and CI/CD features, such as:

- Branches, commits, tags, and source code files in the repository.
- Merge requests for proposing, discussing, and reviewing changes.
- Issues, milestones, and work planning information.
- Pipelines, jobs, logs, and artifacts from CI/CD runs.
- CI/CD settings, environment variables, access permissions, deployment environments, and other configurations.

A project belongs to a user or group namespace. Namespaces help organize ownership and project paths. In this lesson, a project is viewed as the place that brings together the source code, configuration, and development activities of a product.

### What Is a Repository?

A **repository** is where Git stores version-controlled files along with change history. The repository records commits, branches, and tags so the development team can track, compare, combine, or restore changes.

In a typical GitLab project, the main repository contains application source code and related configuration files. The `.gitlab-ci.yml` file usually resides at the root directory of the repository. This file is versioned by Git like any other file, so each commit can carry its own corresponding version of the CI/CD configuration.

### Distinguishing Project and Repository

| Concept | Answers the Question | Example |
|---|---|---|
| Project | Where does the development team manage the product and workflow? | Project `payment-service` on GitLab, containing merge requests, issues, pipelines, and CI/CD settings. |
| Repository | Where are source code and version history stored? | Repository of `payment-service`, containing branches `main`, `feature/refund`, and corresponding commits. |

The repository is an important part of a project, while the project provides a broader management scope. Therefore, when saying "the project's pipeline," we refer to a pipeline managed by GitLab within that project; when saying "a commit in the repository," we refer to a change recorded in Git history.

## 3. Pipeline: A Single Execution of the CI/CD Workflow

A **pipeline** is a workflow run created by GitLab based on the CI/CD configuration. A pipeline is not the `.gitlab-ci.yml` file itself: the YAML file describes how work is organized, whereas a pipeline is a concrete execution instance of that description.

A pipeline can be triggered by many events, for example:

- A developer pushes commits to a branch.
- A merge request is created or updated, if the configuration permits merge request pipelines.
- A preconfigured schedule runs.
- A user manually triggers a pipeline from the GitLab UI, via the API, through a trigger, or from another pipeline.

The triggering event provides context for the pipeline, such as branch, commit, merge request, or pipeline source type. GitLab reads the corresponding CI/CD configuration and evaluates rules to decide whether to create a pipeline as well as which jobs will appear in it.

### Stages and Execution Order

Pipelines typically divide jobs into **stages** to represent major phases of the workflow. A familiar flow is:

1. `verify`: formatting checks, static analysis, and running tests.
2. `build`: compiling or creating the application package.
3. `deploy`: delivering the verified version to the target environment.

By default behavior, stages execute in the order declared. Jobs in the same stage can run in parallel if eligible runners and execution capacity are available. A subsequent stage usually begins only after required jobs in the previous stage complete successfully.

With `needs`, a job can declare direct dependencies on other jobs to create a DAG (directed acyclic graph) execution flow. This allows certain jobs to start earlier without waiting for the entire previous stage to finish. When using `needs`, dependencies should be designed clearly so the pipeline remains easy to understand and does not consume outputs that are not yet ready.

### How Is a Pipeline Created?

Two groups of rules are often confused:

- `workflow: rules` decides whether a pipeline is created for an event at all.
- Job-level `rules` decides whether a job is included in the created pipeline, based on context such as pipeline type, branch, or file changes.

For example, a configuration might create pipelines only for the main branch and merge requests; inside the pipeline, a deployment job might appear only when the commit belongs to a release branch. Consequently, not seeing a pipeline and having a pipeline that is missing a job are two different situations that must be checked at two different rule levels.

## 4. Job: A Unit of Work in a Pipeline

A **job** is a unit of work that GitLab schedules and assigns to a runner for execution. A job typically contains commands in `script` and may additionally declare stage, image, tags, variables, execution conditions, timeouts, artifacts, or dependencies.

Examples of jobs in an application development workflow:

- `lint`: checks formatting rules and source code quality.
- `unit_tests`: runs unit tests.
- `build_app`: compiles or builds the output directory.
- `publish_image`: packages and pushes an image to a registry.
- `deploy_staging`: deploys the version to a testing environment.

Each job has its own status such as `pending`, `running`, `success`, `failed`, `canceled`, or `skipped`. The pipeline aggregates job results and dependency rules to reflect overall status. A failed job can cause the pipeline to fail and prevent dependent jobs from continuing, unless the configuration defines appropriate error-handling rules.

### How Does a Job Use a Runner?

When a job is ready to run, GitLab places the job into a queue. An active runner that has permission to accept jobs and meets the job's conditions can pick up that work. Jobs are not statically bound to a specific machine in the YAML file; GitLab selects an eligible runner at scheduling time.

Several attributes commonly affect how a job is executed:

- `script`: the commands the runner must execute.
- `stage`: the work group and default ordering in the pipeline.
- `image`: the container environment used to run the job with an image-supporting executor such as Docker or Kubernetes.
- `tags`: labels used to match jobs with runners; a runner must have all tags declared on the job.
- `artifacts`: job outputs to retain for download or passing to downstream work.
- `cache`: reusable data across runs to reduce dependency download or setup time.
- `needs`: the jobs on which the current job directly depends.

Artifacts and cache serve two different purposes. Artifacts preserve results produced by a job, such as a `dist/` directory, test reports, or installation packages. Cache speeds up execution by reusing regenerable data, such as a dependency download directory. Cache should not be relied upon as the sole storage for mandatory pipeline outputs.

## 5. Runner: The Job Execution Component

**GitLab Runner** is an application running on a physical server, virtual machine, personal machine, or container infrastructure to receive and execute jobs from GitLab. A runner is registered with GitLab and communicates with GitLab to pick up work, send logs, report status, and upload configured outputs.

The runner is the execution component. It does not define the pipeline, does not decide what tests to run, and does not replace the repository. Those decisions come from the CI/CD configuration, pipeline context, and job definitions. The runner provides the compute capacity and environment required to execute job commands.

### Runner Scopes

GitLab supports common runner scopes:

- **Instance runner**: administered at the GitLab instance level and can serve multiple projects according to instance policy.
- **Group runner**: associated with a group and usable by eligible projects within that group.
- **Project runner**: associated with a specific project.

Runner scopes help organize execution capacity, access permissions, and isolation levels across teams or projects. Administrators need to choose scopes that match security requirements, cost, and infrastructure sharing needs.

### Executor and Execution Environment

A runner uses an **executor** to determine where and how a job runs. Common executors include:

| Executor | How It Executes | Use Case |
|---|---|---|
| Shell | Runs commands directly in the operating system environment of the runner host machine. | Jobs requiring tools preinstalled on the machine or a tightly controlled internal environment. |
| Docker | Runs jobs in containers based on a configured image. | When consistent, easily reproducible environments across jobs are needed. |
| Kubernetes | Creates workloads/pods to execute jobs on Kubernetes. | When CI infrastructure needs flexible scaling on a Kubernetes cluster. |

The executor affects the environment, isolation approach, and options a job can use. For instance, the `image` attribute on a job is supported by executors like Docker and Kubernetes; the Shell executor runs directly on the host machine and therefore does not create container environments from `image` in that way.

### Tags and Job Pickup Conditions

A job can declare `tags` to require a runner with corresponding tags. For example, a job with tag `docker-linux` can only be picked up by a runner configured with the matching tag. Tags help route work to runners with the desired operating system, tools, or capabilities.

In addition to tags, eligibility to pick up a job also depends on runner scope, active status, whether the runner is configured to run untagged jobs, concurrency limits, and protected runner policies for protected branches or tags. Therefore, an online runner may still not be eligible to execute a specific job.

## 6. Example: A Commit Flowing Through a Pipeline

Suppose project `web-store` stores a Node.js application in its Git repository. The team wants to check the source code first and then build the application. The `.gitlab-ci.yml` file can declare:

```yaml
stages:
  - verify
  - build

lint:
  stage: verify
  image: node:22-alpine
  tags:
    - docker-linux
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: verify
  image: node:22-alpine
  tags:
    - docker-linux
  script:
    - npm ci
    - npm test

build_app:
  stage: build
  image: node:22-alpine
  tags:
    - docker-linux
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

This example assumes the repository has `package-lock.json`, the `lint`, `test`, and `build` scripts are declared in `package.json`, and the project has a runner using a Docker-compatible executor with the `docker-linux` tag. The tag in the example must be replaced with the actual tag configured for the environment's runners.

When a developer pushes a commit to a branch and that event is configured to allow pipeline creation, processing proceeds as follows:

1. **Project and repository**: the new commit is stored in the repository belonging to project `web-store`. The `.gitlab-ci.yml` file at that commit version provides the CI/CD configuration.
2. **Pipeline**: GitLab creates a pipeline for the push event and evaluates the configuration to determine which jobs need to run.
3. **Jobs and stages**: the pipeline has two jobs (`lint` and `unit_tests`) in the `verify` stage, and `build_app` in the `build` stage. The two verification jobs can run concurrently if enough runners are available.
4. **Runner**: each job is placed in the queue. An eligible runner matching the scope, tags, and other policies picks up the job and uses its executor to create the runtime environment.
5. **Results**: the runner executes the commands and sends logs and status back to GitLab. If the jobs in the `verify` stage succeed, `build_app` can run. The `dist/` directory is stored as an artifact of the build job with a one-week retention period.

Through this example, we can see that a project is not equivalent to a pipeline. A project persists long-term to manage a product; the repository stores many source code versions; each eligible event can create a new pipeline; the pipeline creates jobs; and runners execute each job under eligible conditions.

## 7. Identifying Issues by Component

When a pipeline does not behave as expected, identify which layer the issue occurs at:

| Symptom | Component to Check | What to Inspect |
|---|---|---|
| Code pushed but no pipeline appears | Project, repository, and pipeline creation rules | Check `.gitlab-ci.yml` in the commit, configuration syntax, trigger events, and `workflow: rules`. |
| Pipeline exists but a job is missing | Job configuration | Check `rules`, `only/except` in legacy configs, branch or file-change conditions, and dependencies. |
| Job stays pending for a long time | Runner and scheduling conditions | Check whether the runner is online, in the right scope, has matching tags, is allowed to pick up the job, and has available execution capacity. |
| Job transitions to failed | Job contents and executor environment | Read logs to identify failing commands, dependencies, images, access permissions, CI/CD variables, or external services. |
| Build job succeeds but downstream job lacks output files | Artifacts and job relationships | Check `artifacts.paths`, retention period, `needs`, or artifact download configuration of the receiving job. |

Categorizing by the right component speeds up isolation. For example, a `pending` job usually indicates that GitLab has not found an eligible runner; editing `script` commands will not solve that root cause. Conversely, when a runner has already picked up the job and logs show that a test command failed, review the source code, dependencies, or execution environment.

## 8. Common Misconceptions

- **Confusing project with repository**: the repository stores source code and Git history; the project also manages collaboration activities, configuration, and CI/CD results.
- **Confusing `.gitlab-ci.yml` with a pipeline**: YAML is the workflow description; a pipeline is a single run generated from that description.
- **Confusing stage with job**: a stage is a group or phase of the workflow; a job is a specific unit of work executed.
- **Confusing runner with executor**: the runner is the application that picks up and coordinates job execution; the executor is the mechanism/environment the runner uses to run the job.
- **Assuming one pipeline uses only one runner**: different jobs can be executed by different runners as long as they satisfy conditions and have available capacity.
- **Assuming an online runner can always pick up any job**: a runner must also satisfy scope, tags, protected policies, and resource limits.

## 9. Key Takeaways

Read the chain of relationships in order: **the project manages the repository and CI/CD configuration; the repository stores commits that trigger events; the configuration and event create a pipeline; the pipeline organizes jobs; runners pick up and execute jobs using executors; results are sent back to GitLab**. When reading a real pipeline, identify the project and commit first, locate `.gitlab-ci.yml`, see which jobs the pipeline creates, and then check the eligible runner for each job. This approach helps understand both the automation flow and where to inspect when errors occur.
