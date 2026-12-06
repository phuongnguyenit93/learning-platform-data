# Online, Paused, Pending Statuses and Why a Job Has No Runner

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides learners in designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

When a job has been created but sits in the `pending` state for a long time, the cause is usually that GitLab has not found a suitable GitLab Runner or the runner cannot accept additional work yet. To troubleshoot accurately, distinguish runner connection statuses from job statuses: `online` and `offline` describe whether the runner has contacted GitLab recently; `paused` indicates whether the runner is temporarily stopped from picking up jobs; and `pending` is the state of a job waiting to be executed.

After this lesson, learners can read runner and job statuses, inspect job-to-runner matching conditions, explain why an online runner may still not pick up a job, and follow a diagnostic workflow covering tags, scope, protected settings, untagged job acceptance, concurrency, and connectivity.

## 1. Distinguishing Runner Status from Job Status

GitLab displays runner details and job statuses in different places. Do not treat these labels as statuses of the same kind.

| Status/attribute | Applies to | Meaning | Common impact |
| --- | --- | --- | --- |
| `online` | Runner | Runner has contacted GitLab recently | Can pick up jobs if other conditions match and capacity remains |
| `offline` | Runner | GitLab has not received recent contact from the runner | Runner usually cannot pick up new jobs until connectivity is restored |
| `paused` | Runner | Runner has been temporarily stopped by an administrator from accepting jobs | Even if the process stays online, no new jobs are assigned to the runner |
| `pending` | Job | Job is ready to run and waiting for a runner to pick it up | Check matching runners, status, and processing capacity |
| `running` | Job | A runner has picked up the job and is executing it | Check logs, executor, and scripts if the job is not progressing |
| `failed` | Job | Job finished with an error | Read logs to identify environment setup or command execution failures |

`paused` is an administrative attribute independent of connection health. A runner can still communicate with GitLab while paused. Conversely, an unpaused runner can go offline if the host shuts down, the Runner service stops, or network connectivity fails.

`pending` belongs to the job, not the runner machine. The job is ready to execute but has not been picked up by a runner yet. If a job is still waiting on an earlier stage or `needs` to finish, that is a pipeline dependency condition; inspect the pipeline graph and related job statuses before concluding that runners are missing. When a job does not appear in the pipeline at all, check job creation rules such as `workflow:rules` and `rules`; that is also different from an existing job stuck in pending.

## 2. How Does GitLab Find a Runner for a Job?

GitLab Runner typically initiates contact with GitLab to poll for work. GitLab selects a ready job and assigns it only to a runner that satisfies the job's requirements. The runner picks up the job, asks its executor to prepare the environment, runs the script, and reports status and results back to GitLab.

```mermaid
flowchart TD
    A[Pipeline creates job] --> B{Is job ready to run?}
    B -- No --> C[Wait for stage or needs]
    C --> B
    B -- Yes --> D[Job pending, waiting for runner]
    D --> E[Runner contacts GitLab and requests job]
    E --> F{Is runner active and permitted?}
    F -- No --> G[Job remains pending]
    G --> E
    F -- Yes --> H{Do tags, ref, and scope match?}
    H -- No --> G
    H -- Yes --> I{Are slots and resources available?}
    I -- No --> G
    I -- Yes --> J[GitLab assigns job to runner]
    J --> K[Executor prepares environment]
    K --> L[Job running]
    L --> M[Runner sends results to GitLab]
```

An online runner only proves that the runner has contacted GitLab recently. GitLab must still check usage scope, tags, protected conditions, untagged job settings, and capacity to accept work. Therefore, "online" does not mean "able to run every job".

## 3. Online and Offline Statuses

### Online

A runner is considered online when GitLab has received recent communication from it. Runners periodically poll GitLab for jobs and send active heartbeats. If a runner is online and properly configured, it can pick up matching jobs.

However, online does not guarantee the runner is idle. The runner may have exhausted its concurrent job slots, lack executor resources, or lack the tags/scope needed for the waiting job. Online status also does not prove every internal executor component is healthy; issues with the Docker daemon, Kubernetes API, or runtime environment may only surface once the runner picks up a job.

### Offline

A runner shows offline when GitLab has not received contact from the runner within a threshold determined by GitLab's status mechanism. Common causes include:

- The VM, server, or pod running the Runner has stopped.
- The GitLab Runner service or process stopped, hung, or failed to start.
- The runner cannot reach GitLab due to DNS, firewall, proxy, TLS, or network routing issues.
- The GitLab URL or Runner connection configuration is no longer valid.
- The runner credential is invalid or the runner is no longer authorized to communicate.
- The host is overloaded, preventing the Runner from sending requests or heartbeats on time.

While offline, a runner cannot pick up new jobs over that connection. Check the runner host, service, logs, and GitLab reachability before changing tags or pipelines.

### Interpreting Status Carefully

Online/offline status is inferred from the last contact time; the UI may lag behind the machine's actual state. Timeout thresholds and displayed labels can vary across GitLab versions. When verifying, cross-check the last contact timestamp with Runner process logs and service status on the host.

## 4. Paused: Runner Temporarily Stopped from Accepting Jobs

Administrators can pause a runner from the runner management UI. Common reasons include machine maintenance, configuration changes, incident investigation, or preventing new jobs during a window.

When a runner is paused:

- GitLab does not assign new jobs to that runner.
- The runner may still contact GitLab and appear online.
- Jobs already picked up before pausing may continue depending on timing and execution state; pausing primarily blocks new work.
- Pending jobs need another eligible runner or must wait until the runner is resumed.

To let the runner accept jobs again, an authorized user opens the runner page and chooses resume/unpause per the UI of the GitLab version in use. Before resuming, confirm the machine and executor are ready and tags and permissions are accurate—especially if the runner handles deployments or secrets.

Do not pause a runner to troubleshoot a pending job without understanding the impact on other pipelines sharing that runner. If a runner is shared across multiple projects, pausing it can increase queue wait times across all of them.

## 5. Why Does a Job Stay Pending Even with an Online Runner?

GitLab must find a runner that is active, permitted to serve the project, and meets the job's requirements. Below are common reasons a job has not been picked up.

### Runner Scope Does Not Include the Project

Runners can be managed at the project, group, or instance level:

- **Project runner** is assigned to specific projects.
- **Group runner** can serve projects within the group per configuration and usage permissions.
- **Instance runner** is managed at the GitLab instance level; the project must be permitted to use this runner type per instance/project settings.

An online runner in another project does not automatically serve the current project. Check whether the runner is enabled or assigned to the project, whether the group includes the project, or whether instance runners are allowed. For runners restricted to specific projects, confirm the job is running in one of those projects.

### Job Tags Do Not Match the Runner

If a job declares `tags`, the runner must have all requested tags. This is set inclusion matching: a job requesting `linux` and `docker` requires a runner with both tags. A runner with only `linux` will not pick up that job.

```yaml
build-linux:
  stage: build
  tags:
    - linux
    - docker
  script:
    - ./build.sh
```

A runner with tags `linux`, `docker`, and `amd64` can pick up the job above; a runner with only `linux` and `amd64` cannot. Having extra tags on a runner causes no issue as long as it includes every tag requested by the job.

Tags describe the capabilities or environment type a job needs, such as `linux`, `windows`, `docker`, `gpu`, or `deploy`. Tags do not install tools automatically. Administrators must ensure the machine and executor actually provide the corresponding capability.

### Job Has No Tags and Runner Rejects Untagged Jobs

If a job declares no `tags`, the runner must be configured to allow untagged jobs (`Run untagged jobs`). If this option is disabled, a runner can be online yet ignore untagged jobs.

Example untagged job:

```yaml
quick-check:
  stage: test
  script:
    - ./scripts/quick-check.sh
```

Check the runner's run untagged option. If the job needs a specific environment, a clearer approach is declaring explicit tags and assigning the same tags to runners with the right capability.

### Protected Runner Does Not Match the Ref

A runner marked protected only picks up jobs from protected branches or protected tags per GitLab policy. If a pipeline runs on an unprotected branch, a protected runner will not pick up the job even when the runner is online and tags match.

Check:

- Whether the runner is marked protected.
- Whether the pipeline's branch or tag is protected in the project.
- Whether the job genuinely needs to run on a runner with access to sensitive resources.

Do not remove the protected flag just to make a job run. If a job needs to run on an unprotected branch, reassess its access requirements and use a runner with an appropriate privilege scope.

### Runner Has Reached Its Concurrency Limit

A runner can be online while all of its execution slots are occupied. GitLab must wait for a running job to finish before assigning a new one.

GitLab Runner has several related configuration parameters:

| Parameter | Scope | Meaning |
| --- | --- | --- |
| `concurrent` | Entire Runner process | Limits the total number of jobs executed simultaneously by the process |
| `limit` | A runner entry in `config.toml` | Limits concurrent jobs for that specific runner entry; `0` typically means no separate limit at this level |
| `request_concurrency` | Job polling requests | Limits concurrent requests used to poll GitLab for work; affects polling speed, not execution slots |

For example, if a process sets `concurrent = 4`, total concurrent jobs across the process cannot exceed four even if multiple runner entries exist underneath. If each runner entry also sets `limit`, that limit must also be respected.

Increasing concurrency can reduce queue wait times but increases CPU, RAM, disk, network, and executor load. Base settings on actual host resources, job duration, and Docker/Kubernetes/autoscaler scalability. Avoid raising limits arbitrarily when the host is already resource-constrained.

A low `request_concurrency` can slow down how quickly a Runner picks up new jobs in certain polling/long-polling setups. This parameter governs polling requests and does not replace `concurrent` or `limit`.

### Runner Cannot Create the Execution Environment

If a runner picks up a job, the job typically transitions to `running` before failing during executor initialization, image pull, pod creation, or workspace preparation. This differs from a job staying pending because no runner picked it up.

When a job transitions to `running` and fails very early, read the logs for errors such as an inactive Docker daemon, unreachable Kubernetes API, missing permissions, out-of-resource errors, or image pull failures. Inspect both Runner logs and executor infrastructure logs to find the root cause.

## 6. Pending Job Diagnostic Workflow

Check in sequence to narrow down from basic eligibility to infrastructure issues:

1. **Confirm the job is ready to run.** If the job does not appear, check `workflow:rules` and `rules`. If the job is waiting on a stage or `needs`, inspect dependency statuses; an unready job is not a case of a runner failing to pick up work.
2. **Read the job status message.** The job or pipeline page usually displays a message indicating the job is waiting for a runner or no matching runner exists. Note the job name, tags, ref, and project.
3. **Verify the runner is permitted to serve the project.** Confirm the runner belongs to the right project/group/instance and the project is allowed to use it.
4. **Check runner status.** If offline, inspect the service and connectivity. If paused, resume when ready. If online, proceed to check remaining conditions.
5. **Compare tags.** All tags on the job must exist on the runner. For untagged jobs, check the run untagged option.
6. **Check protected status.** Compare the runner's protected setting with the pipeline's branch/tag.
7. **Check capacity and concurrency.** Inspect running jobs, `concurrent`/`limit` settings, host resources, and polling behavior.
8. **Check logs and connectivity.** If the runner is not communicating, check URL, DNS, proxy, firewall, TLS, authentication, and process logs.

```mermaid
flowchart TD
    A[Job pending] --> B{Is job created and are dependencies ready?}
    B -- No --> C[Check rules, stages, and needs]
    B -- Yes --> D{Is there a runner in scope?}
    D -- No --> E[Enable/assign matching runner]
    D -- Yes --> F{Is runner online and not paused?}
    F -- No --> G[Check service, network, or resume runner]
    F -- Yes --> H{Do tags, untagged, and protected match?}
    H -- No --> I[Adjust configuration in a controlled way]
    H -- Yes --> J{Are slots and resources available?}
    J -- No --> K[Wait for slot or adjust capacity]
    J -- Yes --> L[Check polling, logs, and executor]
```

## 7. Checking the Runner on the Host Machine

When you have administrative access to the runner machine, inspect service status and logs directly on the host. Depending on deployment, Runner may run as an OS service, container, or pod.

For service-based GitLab Runner installations, useful CLI commands include:

```bash
gitlab-runner status
gitlab-runner list
gitlab-runner verify
```

- `status` checks the Runner service state per the supported installation method.
- `list` displays runners registered in the local configuration; do not share tokens or secrets when posting output.
- `verify` checks whether registered runners can communicate with GitLab. A passing verify result does not replace checking whether the service process is running and polling jobs.

For container or Kubernetes deployments, inspect container/pod status, Runner logs, connectivity to GitLab, and executor services. Do not print the full `config.toml` or environment variables if they may expose runner authentication tokens, passwords, or secrets.

If a Runner is offline due to networking, check DNS resolution, GitLab URL reachability, proxy settings, firewalls, and TLS certificates in order. If the Runner is online yet jobs stay pending, prioritize checking tags, scope, protected status, run untagged, and concurrency before diving deep into network debugging.

## 8. Symptom and Cause Reference Table

| Observed symptom | Likely cause | First step to take |
| --- | --- | --- |
| Runner offline | Service stopped or unable to reach GitLab | Check host, service, network, and Runner logs |
| Runner online but paused | Runner was administratively paused | Confirm reason for pause, then resume if safe |
| Runner online, tagged job stays pending | Tags mismatch, scope mismatch, or protected mismatch | Compare tags, project scope, and protected ref status |
| Runner online, untagged job stays pending | Runner does not accept untagged jobs | Check run untagged setting or declare tags on the job |
| Runner online, many jobs pending together | Out of slots or execution resources | Check `concurrent`, `limit`, CPU/RAM, and executor |
| Runner online, intermittent pending delays | Polling/long polling, request concurrency, or runner contention | Inspect Runner logs and polling configuration |
| Job turns running then fails immediately | Executor failed to initialize or lacks resources/permissions | Read job logs, Runner logs, and executor logs |
| Job missing from pipeline | `rules` or `workflow:rules` did not create the job | Check pipeline/job creation conditions |

## 9. Configuration Example and Practical Scenarios

Suppose a project has a dedicated runner running Linux with Docker, tagged `linux` and `docker`. The runner is not marked protected and allows untagged jobs. The following job configuration explicitly requires both tags:

```yaml
stages:
  - build

build-container:
  stage: build
  tags:
    - linux
    - docker
  image: alpine:3.21
  script:
    - echo "Build on runner $CI_RUNNER_DESCRIPTION"
```

If the job stays pending, evaluate by scenario:

- Runner online, not paused, project allowed to use runner, and all tags present: GitLab can assign the job if a slot is free.
- Runner online but has only the `linux` tag: ineligible because the job requires both `linux` and `docker`.
- Runner online, all tags present, but paused: will not pick up new jobs until resumed.
- Runner online, all tags present, not paused, but `concurrent` is full: job must wait for a slot.
- Runner offline: inspect service and networking before modifying job configuration.

These scenarios show that connection status is only one part of scheduling decisions. Whether a job is picked up depends simultaneously on runner access rights, matching rules, and execution capacity at the moment GitLab dispatches work.

## 10. Operational Reminders

- `online`/`offline` describe communication between runner and GitLab; `paused` stops a runner from taking new jobs; `pending` is the state of a waiting job.
- An online runner can still fail to pick up a job due to wrong scope, missing tags, disabled untagged jobs, protected mismatch, or full slots.
- A job requires all tags it declares; a runner may carry additional tags beyond those.
- `concurrent` and `limit` cap running jobs; `request_concurrency` controls job polling requests.
- Missing jobs typically trace back to `rules`/`workflow`; pending jobs trace to dependencies or runners; jobs that start running and fail early typically require checking the executor and script.
- When troubleshooting, only change configuration for a clear reason and preserve security boundaries for protected runners, secrets, and deployment environments.

By reading statuses accurately and tracing job-to-runner matching conditions, operators can tell whether a job is waiting its turn, lacks an eligible runner, or faces an infrastructure capacity bottleneck. This enables controlled pipeline recovery without weakening runner permissions as a temporary workaround.
