# Execution Model: GitLab Orchestrates, Runner Picks Up and Runs Jobs

This lesson belongs to module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. The module guides learners through hands-on GitLab CI/CD pipeline design with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caching, secrets, merge requests, and release environments to automate a safe software delivery workflow.

To understand how a pipeline runs, two roles must be distinguished: **GitLab orchestrates the pipeline lifecycle and decides which jobs are eligible to run; GitLab Runner picks up assigned jobs and executes commands in the environment provided by an executor.** Runners typically initiate outbound connections to GitLab to request work. GitLab responds with an eligible job when the runner satisfies that job's conditions.

After this lesson, learners can describe the path of a job from pipeline creation until results return to GitLab, explain how GitLab matches jobs with runners, distinguish runners from executors, and identify common reasons why a job remains in the `pending` state.

## 1. Components in the Model

### GitLab: The Orchestrator

GitLab receives pipeline trigger events, reads the `.gitlab-ci.yml` configuration, determines which jobs are created, and decides when they are eligible to execute. Depending on configuration, a pipeline can be triggered by pushes, merge requests, schedules, triggers, or manual actions.

GitLab manages dependencies between jobs. In pipelines using `stages`, stages are processed in order and jobs in a later stage usually wait for the preceding stage to complete. With `needs`, a job can start once its declared dependent jobs complete, rather than waiting for the entire previous stage. Attributes such as `rules`, legacy `only/except` in older configurations, `when`, and dependency statuses determine whether a job is created or can start.

When a job is ready but no runner has picked it up yet, GitLab keeps the job in the `pending` state. GitLab continues tracking status, results, duration, and dependencies to update the pipeline and unlock downstream jobs.

### GitLab Runner: The Agent That Picks Up and Executes Jobs

GitLab Runner is a program running on a physical server, virtual machine, personal computer, or container/Kubernetes infrastructure. The runner authenticates with GitLab, continuously requests work, and receives a job when assigned by GitLab. The runner performs the steps needed to prepare source code, restore cache, download input artifacts, execute scripts, upload results, and report status back to GitLab.

The runner does not independently decide the entire pipeline order nor generate jobs from `.gitlab-ci.yml` on its own. It executes jobs that GitLab has created and assigned. Therefore, having an active runner does not guarantee every job can run: that runner must also fall within an authorized scope, satisfy tags and protection conditions, and have available processing capacity.

A single machine can run one or more runner processes/workers depending on installation. A single runner can handle multiple concurrent jobs if configured limits and resources allow. Self-managed runners typically make outbound network connections to GitLab; GitLab does not need to open inbound connections to the runner host to push commands directly in the standard polling model.

### Executor: The Job Runtime Environment

A runner uses an **executor** to create or select the execution environment. The executor determines where scripts run, where source code is placed, and how the environment is prepared and cleaned up. Common executors include:

| Executor | How It Runs | Considerations |
| --- | --- | --- |
| Shell | Runs commands directly on the machine where Runner is installed | Simple, but jobs can see resources and filesystems accessible to the OS user account |
| Docker | Runs jobs inside containers | Easy to standardize environments per image; still requires securing the Docker daemon, mount permissions, and privileged settings |
| Kubernetes | Creates pods to run jobs inside a cluster | Fits container orchestration infrastructure; requires proper permissions, namespaces, resource limits, and pod cleanup |
| SSH | Runs jobs on a remote target machine over SSH | Depends on connectivity and permissions on the remote host; requires careful management of keys and target environments |

The runner manages job pickup and execution lifecycle control; the executor handles providing the appropriate environment. A GitLab Runner can be configured with different executors depending on deployment needs.

## 2. Path of a Job

The diagram below describes the common flow of a job in a pipeline. Detailed steps may vary slightly by executor and project configuration.

```mermaid
flowchart TD
    A[Push, merge request, or trigger] --> B[GitLab reads .gitlab-ci.yml]
    B --> C[GitLab creates pipeline and determines jobs]
    C --> D{Is job eligible to run?}
    D -- Not yet --> E[Wait for conditions or dependent jobs]
    E --> D
    D -- Yes --> F[Job in pending state]
    F --> G[Runner requests job from GitLab]
    G --> H{Is Runner eligible?}
    H -- No --> I[GitLab keeps job pending]
    I --> G
    H -- Yes --> J[GitLab assigns job to Runner]
    J --> K[Executor prepares environment]
    K --> L[Checkout source code, cache, and input artifacts]
    L --> M[Run before_script and script]
    M --> N[Run after_script, upload artifacts/cache, and clean up]
    N --> O[Runner reports results to GitLab]
    O --> P[GitLab updates pipeline and dependent jobs]
```

### Step 1: GitLab Creates the Pipeline and Determines Jobs

The trigger event prompts GitLab to read the CI/CD configuration of the corresponding ref. GitLab evaluates pipeline and job creation conditions and constructs the dependency graph. A job may not be created if it does not match `rules`; or it may be created yet not ready to run because it still depends on another job or is waiting for manual action.

This explains why not every job written in the configuration file appears in every pipeline. A runner can only pick up a job that already exists and is currently eligible for execution.

### Step 2: Runner Requests Work

The runner uses configured credentials to send requests to GitLab. The polling mechanism lets the Runner ask GitLab whether an eligible job is available. With long polling, the request can be held open for a period so GitLab responds when work arrives, reducing frequent repeated requests.

GitLab checks the conditions of both the job and the runner. If no suitable runner has been found yet, the job stays in the `pending` state; a Runner cannot unilaterally claim a job simply because it sees the pipeline.

### Step 3: GitLab Matches the Job with a Runner

A runner only receives a job when it satisfies the relevant conditions. Common conditions to check include:

- **Runner scope:** a project, group, or instance runner must be enabled and authorized to serve the project containing the job.
- **Tags:** every tag declared in the job's `tags` must exist in the runner's tag list. For example, a job requiring `linux` and `docker` needs a runner that has both tags.
- **Untagged jobs:** the runner must be configured to allow picking up untagged jobs (`run untagged`).
- **Protected runner:** if a runner is marked as protected, it only picks up jobs from protected refs according to GitLab's rules.
- **Status and capacity:** the runner must be active, not paused or disabled, and have free slots within configured concurrency limits.

For example, a runner with tags `linux`, `docker`, `amd64` can satisfy a job requiring `linux` and `docker`. A runner with only the `linux` tag does not satisfy this job. Tags represent the type of environment or capability a job needs; they do not automatically install software or create that environment. Administrators must configure the runner host and executor so that tags accurately reflect actual capabilities.

### Step 4: Runner Prepares the Environment

After receiving a job, the Runner instructs the executor to prepare the environment. Depending on the executor, this may be a working directory on the host, a container, or a pod. The Runner prepares source code according to the job's checkout strategy, restores cache if available, and downloads artifacts from declared dependent jobs.

Cache and artifacts serve different purposes. Cache typically helps reuse data such as downloaded libraries to shorten subsequent runs; artifacts are job outputs stored for download or transfer to other jobs. Whether a job downloads specific artifacts depends on the pipeline's dependency and artifact configuration.

### Step 5: Runner Executes Job Commands

The Runner executes script sections according to the job lifecycle order. In standard configuration, `before_script` runs before the commands in `script`; `after_script` runs in the phase after `script`. Afterward, the Runner handles uploading configured artifacts/cache and cleaning up executor resources.

For example, the configuration below requires a runner having both `linux` and `docker` tags:

```yaml
build-app:
  stage: build
  tags:
    - linux
    - docker
  image: node:22
  before_script:
    - npm ci
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
```

GitLab creates the `build-app` job when pipeline conditions allow. An eligible runner picks up the job, the Docker executor prepares the environment using the image, and the Runner executes the commands. The `dist/` directory is declared as an artifact so GitLab retains the job's output. Whether the job actually runs also depends on the runner having a working Docker executor and being able to pull the image as well as access required resources.

### Step 6: Runner Sends Results Back to GitLab

When execution steps finish, the Runner sends status and result details back to GitLab. A job can end as `success`, `failed`, or `canceled`. GitLab updates the pipeline UI, records logs and artifacts, and evaluates downstream dependent jobs. If the job fails, downstream jobs are handled according to their dependencies and corresponding `when` policies.

The Runner releases the execution environment in the manner supported by the executor. For ephemeral environments, such as a job-specific container or pod, cleanup avoids leaving unnecessary resources behind. With the Shell executor, directories and resources on the host server must be managed carefully because the environment typically persists beyond a single job.

## 3. Runner Scopes and Selection

GitLab supports multiple runner scopes to organize execution capacity:

- **Project runner** serves a specific project. This fits when a project needs a dedicated environment or restricted access permissions.
- **Group runner** can serve projects within a group according to enabled settings and permissions. This allows sharing infrastructure across multiple projects under the same group.
- **Instance runner** is administered at the GitLab instance level and can serve projects permitted to use this runner type.

A project can have multiple runners with different capabilities. For example, a Linux runner using Docker can handle routine builds and tests; a dedicated runner with access to deployment environments should only pick up explicitly restricted jobs. Runner selection is the combined result of permitted scope, tags, protected flag, status, and remaining capacity.

Example job configuration:

```yaml
test-linux:
  stage: test
  tags: [linux, docker]
  script:
    - ./run-tests.sh

deploy-production:
  stage: deploy
  tags: [production-deploy]
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./deploy-production.sh
```

The test job requires a runner having both `linux` and `docker` tags. The deployment job requires the `production-deploy` tag and is only created when the default branch condition matches. To restrict deployment privileges, administrators can use protected runners and protected CI/CD variables matching protected refs. Tags only help select a runner; tags themselves are not a security authorization mechanism. Actual access control must be established via runner scope, protected runners, protected variables, project permissions, and infrastructure configuration.

## 4. Processing Capacity and Concurrency

A runner does not necessarily run only one job at a time. GitLab Runner has limits controlling how many jobs can be processed concurrently. In `config.toml`, three commonly encountered parameters are:

- `concurrent`: limits the total number of jobs that can run concurrently across the Runner process.
- `limit`: limits the number of concurrent jobs for a specific runner configuration.
- `request_concurrency`: limits the number of concurrent requests used to ask GitLab for jobs.

Increasing concurrent jobs can shorten pipeline wait times, but also increases CPU, RAM, disk space, and bandwidth demand. If the executor creates containers or pods, the underlying infrastructure must also have enough resources to start and run them. Therefore, concurrency settings must be based on actual host capacity and job characteristics; setting limits too high can cause multiple jobs to slow down or fail due to resource exhaustion.

When many jobs are pending, check both the number of eligible runners and concurrency limits. An online runner that has reached its limit cannot pick up more jobs yet. Similarly, setting `request_concurrency` too low can slow down how quickly a runner discovers new jobs under certain polling configurations.

## 5. Security Boundaries When Running Jobs

Jobs execute commands provided by the repository and pipeline configuration. Consequently, anyone who can modify scripts executed on a runner can affect the resources accessible to that runner. Risk levels depend on the executor, OS user account, container/pod privileges, network, filesystem, and credentials injected into the job.

Key principles to apply:

1. Grant runners access only to necessary projects and resources. Separate runners dedicated to building/testing from runners authorized to deploy to production.
2. Use protected runners and protected variables for work permitted only on protected branches or tags. Strictly control pipelines from forks and untrusted merge requests before allowing them to run on runners holding secrets.
3. Do not enable privileged mode or mount sensitive host directories unless the job truly requires it. With the Shell executor, restrict permissions of the OS account running Runner and avoid sharing hosts with sensitive data.
4. Do not write secrets into scripts, artifacts, or logs. Use CI/CD variables with appropriate scopes and permissions; masking values in logs is a supporting layer, not a substitute for access control.
5. Keep GitLab Runner and execution images updated, restrict network access, and clean up the environment after jobs.

Executors establish operational boundaries, but do not automatically guarantee job security. Standard containers still share the host kernel; Docker privileged configurations or mounting the Docker socket can significantly expand job privileges. Kubernetes also requires restricting service accounts, pod permissions, and secret access. Treat the runner as part of the trust boundary within the CI/CD system.

## 6. Diagnosing Jobs That Do Not Execute

When a job stays in the `pending` state for a long time, check in the following order:

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| No matching runner | Project has no runners enabled or runner is outside serving scope | Check runners assigned to the project, group, or instance and usage permissions |
| Job has tags but runner does not pick it up | Missing at least one required tag | Compare all job `tags` against the runner's tags |
| Job has no tags yet remains pending | Runner does not allow picking up untagged jobs | Check the runner's `run untagged` option |
| Job runs on a protected ref but runner does not pick it up | Protected status or ref condition mismatch | Check the runner's protected flag and branch/tag protection status |
| Runner does not appear online or stops picking up work | Runner is paused, authentication failed, network lost, or unreachable from GitLab | Check runner status, process logs, token, and network connectivity |
| Runner is online yet job still waits | Concurrency limit reached or insufficient resources | Check `concurrent`, `limit`, `request_concurrency`, and host resources |
| Job started running but failed during setup | Issue with executor, image, permissions, checkout, or connectivity to dependent services | Read job logs and Runner logs at the environment preparation step |

Distinguish a `pending` job from a job that transitioned to `running` and failed. `pending` usually points to runner matching conditions or capacity limits. Once a job has started running, job logs typically show whether the error occurred during checkout, executor initialization, image pulling, dependency downloading, or script execution.

## 7. Common Misconceptions

- **"The Runner reads `.gitlab-ci.yml` itself and decides the next job."** GitLab reads and orchestrates the pipeline; the Runner picks up jobs assigned by GitLab.
- **"If a runner is online, any job can run."** Jobs must also match scope, tags, protected status, and capacity limits.
- **"Tags are a security mechanism."** Tags are criteria for matching jobs to runners. To restrict privileges, configure scopes, protected runners, protected variables, and infrastructure permissions.
- **"The Docker executor guarantees complete job isolation."** Containers have boundaries but still depend on the host kernel and host configuration; privileged mode and sensitive mounts can break isolation expectations.
- **"Artifacts and cache are the same."** Artifacts store job outputs for downstream use or download; cache primarily reuses data to speed up runs.

When reading pipeline logs, trace three questions: **Has GitLab created the job and allowed it to run? Which runner is eligible to pick up the job? Up to which step did the executor prepare and execute the job?** Separating these three questions helps isolate failures faster and clarifies responsibilities between GitLab, the Runner, and execution infrastructure.
