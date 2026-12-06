# Job Timeout, Out of Memory, Disk Full, or Unexpected Cancellation

## Objectives

After this lesson, you can classify jobs failing due to timeouts, memory exhaustion, storage exhaustion, or cancellation; collect evidence at the right runner/executor layer; and select remedies without hiding errors or losing investigative data. You will learn how to configure timeouts with buffer for cleanup steps, monitor memory and disk, inspect container/pod status, and handle auto-cancel and controlled retries.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. A halted job is not always caused by a faulty script. The cause may lie in time limits, memory limits, runner disk space, Kubernetes eviction, a disconnected runner, or pipeline auto-cancellation policies.

## Classifying Symptoms Before Fixing

First, record the job status, start/end timestamps, final trace message, runner and executor, pipeline source, commit SHA, and recent changes. Distinguish four main categories:

| Category | Common symptoms | Where to check first |
| --- | --- | --- |
| Timeout | Job runs until time limit; log reports execution timeout or a command never finishes. | Job/project timeout, Runner maximum timeout, script, and child processes. |
| Out of memory (OOM) | Process shows `Killed`, exit code 137, container/pod status `OOMKilled`, or kernel logs OOM. | Docker/Kubernetes memory limits, host memory, and process consumption. |
| Disk full | `No space left on device`, unable to create files, cache/artifact upload fails, or container runtime cannot write layers. | Filesystems and inodes on runner/node, workspace, Docker storage, and ephemeral storage. |
| Unexpected cancellation | Job status is `canceled`, log is cut off, or runner/pod stops before completion. | User or automation canceling job, auto-cancel, runner shutdown, pod eviction, and infrastructure events. |

Do not conclude OOM from exit code 137 alone: that code generally corresponds to SIGKILL, yet a process can be killed for other reasons as well. Likewise, a `canceled` job does not prove the runner failed; the pipeline may have been intentionally canceled by a user or GitLab policy.

## Timeouts Have Multiple Layers

GitLab CI/CD and runners enforce several related limits:

- **Project/job timeout:** execution time limit configured on the project or overridden on the job via the `timeout` keyword if supported by your GitLab version.
- **Runner maximum timeout:** upper bound a runner allows a job to use, configured in runner settings or `config.toml` depending on version.
- **Script timeout:** duration allocated to the job's script section; configurable via `RUNNER_SCRIPT_TIMEOUT` on supported Runner versions.
- **After-script timeout:** duration allocated to `after_script`; configurable via `RUNNER_AFTER_SCRIPT_TIMEOUT`.
- **Per-command timeout:** tools like `curl`, package managers, test runners, or the `timeout` command may have their own limits.

The effective timeout is constrained by GitLab and runner settings. Setting `timeout` in YAML higher than the project or runner limit will not let the job run longer. Check actual instance settings before changing values.

Example setting a timeout for a long test job while reserving time for cleanup:

```yaml
integration_tests:
  stage: test
  timeout: 50m
  variables:
    RUNNER_SCRIPT_TIMEOUT: 42m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 5m
  script:
    - timeout --signal=TERM --kill-after=20s 35m ./ci/run-integration-tests.sh
  after_script:
    - ./ci/collect-test-diagnostics.sh
```

In this example, job timeout is 50 minutes, `script` has its own limit, and `after_script` has a window to collect diagnostics. The `timeout` command inside `script` adds another protection layer around the test process; it does not replace GitLab's job timeout. Ensure total `script`, `after_script`, and overhead still fit within the job limit.

`after_script` runs in a separate shell context and does not share all environment changes from `script`. Write diagnostics to a path inside the workspace accessible to both sections. If the runner or host is killed abruptly, there is no guarantee `after_script` will run.

## Investigating Job Timeouts

When a job hits a timeout, determine whether it is:

1. Waiting on a network request or DNS.
2. Waiting on a package registry, container registry, or object storage.
3. Running tests/builds whose duration scales with input size.
4. Deadlocked or waiting on an unexited child process.
5. Waiting for a lock, resource group, or auxiliary service.
6. Uploading an oversized artifact or bottlenecked on the network.

Cross-check trace timestamps against when each step started. Do not simply raise the timeout if the cause is a request without a timeout or an infinitely hanging process.

Example adding timeouts to a network request:

```sh
curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 30 \
  https://packages.example.internal/health
```

For test suites, measure durations per test group, worker count, and setup/teardown time. If duration jumped suddenly, compare commits, dependencies, cache hit/miss, runner load, and test services.

### Job timeout vs. command timeout

GNU `timeout` normally returns exit code 124 when a command exceeds its deadline; if the command is killed after the grace period, the exit code may differ depending on termination. That is the status of a command inside the job. GitLab job timeout is the overall limit managed by the platform/runner. Clearly record the timeout layer in logs to avoid confusion.

Do not automatically retry every timed-out job. If the timeout stems from a test suite exceeding capacity or a hanging endpoint, retrying can burn extra runner minutes without fixing the cause. Retry only infrastructure failures identified as transient and ensure the operation is safe to rerun.

## Investigating Out of Memory

OOM happens when a process or container exceeds its allocated memory limit, or the host runs out of memory and the kernel must terminate processes. Limit sources can be:

- Docker container memory limit.
- Kubernetes pod/container memory limit.
- Cgroup limit on the runner host.
- Physical RAM or swap of the runner machine.
- Multiple concurrent jobs contending for the same resources.

### Common symptoms

- Log stops abruptly during a build/test step and shows `Killed`.
- Exit code 137 or process receives SIGKILL.
- Docker container reports `OOMKilled=true`.
- Kubernetes pod shows `lastState.terminated.reason: OOMKilled` or exit code 137.
- Kernel log records `Out of memory` or `Killed process`.

Exit code 137 is a signal to investigate, not sufficient proof to conclude OOM. Inspect container state, cgroup counters, pod events, and kernel logs when permitted.

### Checking the Docker executor

On a Docker runner host, an administrator can inspect a terminated container:

```sh
docker inspect <container_id> --format '{{.State.OOMKilled}} {{.State.ExitCode}}'
docker stats --no-stream
journalctl -k --since '30 minutes ago' | grep -Ei 'oom|killed process'
```

Replace `<container_id>` with the relevant container ID. The runner may have cleaned up the container after the job; if so, enable appropriate observability or inspect daemon/kernel logs from the incident window. Do not leave container retention enabled indefinitely just for debugging, as it increases disk usage and risks leftover data exposure.

The Docker executor can apply CPU/memory limits via runner settings such as `memory`, `memory_swap`, or CPU limits, depending on version and configuration. Increase limits only when the host has spare capacity and the workload genuinely needs it; setting limits too high for multiple concurrent jobs can OOM the host.

### Checking the Kubernetes executor

With the Kubernetes executor, check pod status and events:

```sh
kubectl describe pod <job-pod> -n <runner-namespace>
kubectl get pod <job-pod> -n <runner-namespace> -o wide
kubectl get pod <job-pod> -n <runner-namespace> -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'
```

Inspect `resources.requests` and `resources.limits` of build/helper/service containers, namespace quotas, and node memory pressure. A pod can be OOMKilled in the build container while the helper container shows a different state; inspect each container's status individually.

Do not raise memory limits mechanically. If a job has a memory leak, increasing the limit only delays failure and increases cost. Measure peak memory, profile heaps, and cap parallel workers first.

### Reducing memory pressure

- Reduce the number of parallel build/test processes.
- Shard test suites with reasonable concurrency limits.
- Set JVM or runtime heap limits proportional to the container's memory limit.
- Avoid holding entire large artifacts or test datasets in RAM.
- Use streaming instead of reading whole files into memory.
- Check for memory leaks and uncollected child processes.
- Provision runner sizes matched to workloads and avoid packing heavy jobs on the same host.

For example, with Java, `-Xmx` must be lower than the container's memory limit to leave room for metaspace, thread stacks, direct buffers, and auxiliary processes. If the container limit is 4 GiB, setting a 4 GiB heap can still cause the container to OOM.

## Investigating Disk Full

Disk full can occur across several different filesystems: runner workspace, Docker image/layer storage, cache directory, temporary directory, Kubernetes node ephemeral storage, or service volumes. Identify the exact filesystem before deleting data.

### Checking space and inodes

On a Linux runner host:

```sh
df -h
df -i
du -xhd1 /var/lib/gitlab-runner 2>/dev/null | sort -h
du -xhd1 /var/lib/docker 2>/dev/null | sort -h
```

`df -h` checks block space; `df -i` checks inodes. A filesystem can have many GB free yet run out of inodes due to millions of small files. `du` helps locate large directories, yet does not reveal deleted files still held open by a process.

Check for deleted files still held by processes:

```sh
sudo lsof +L1
```

If a log file is deleted while a daemon still holds its file descriptor, space is not freed until the process closes the file or restarts per procedure.

### Checking Docker storage

```sh
docker system df
docker image ls
docker container ls -a
```

Docker layers, old images, leftover containers, and build cache can consume disk. Before cleaning up, verify whether the runner is executing other jobs and which images/layers are in use.

Never run `docker system prune -a --volumes` indiscriminately on a shared runner. That command can delete images, caches, and volumes needed by other jobs or workloads. Run cleanup according to policy, during low-load windows, and within verified scope.

### Checking Kubernetes ephemeral storage

A pod can be evicted when a node runs low on ephemeral storage or exceeds container limits. Check pod events, node conditions (`DiskPressure`), ephemeral storage requests/limits, and `emptyDir`/container writable layer sizes.

```sh
kubectl describe pod <job-pod> -n <runner-namespace>
kubectl describe node <node-name>
```

If a pod is `Evicted` due to `DiskPressure`, adding CPU/memory will not solve it. Inspect the node filesystem, image cache, logs, `emptyDir`, and ephemeral storage quotas.

### Reducing disk usage in pipelines

- Restrict files saved in `artifacts:paths`; do not upload the entire workspace when only `dist/` and reports are needed.
- Set `expire_in` according to debugging, promotion, and rollback needs.
- Clean up temporary files upon completion, but do not delete them before artifacts are uploaded.
- Scope cache paths and use stable keys tied to lockfiles.
- Avoid creating duplicate archives or dependencies across consecutive jobs.
- Use lean images and strip package caches inside image builds where appropriate.
- Schedule registry and runner cache cleanup per policy.

Example trimming artifacts:

```yaml
build:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
      - reports/junit.xml
    expire_in: 7 days
```

Do not shorten retention of release packages or mandatory evidence merely to solve a short-term quota issue. Identify what data is consuming storage and its owner before deleting.

## Investigating Unexpected Job Cancellations

A job can be canceled from multiple sources:

- A user clicks Cancel job or Cancel pipeline.
- A newer pipeline auto-cancels an older pipeline per project/workflow policy.
- A job or pipeline is canceled by API or automation.
- A runner restarts, a host shuts down, or an autoscaler reclaims the machine.
- A Kubernetes pod is evicted, a node disconnects, or a node is deleted.
- A job is canceled when the pipeline halts due to another job failing per policy.

Before retrying, inspect pipeline status, audit/event logs if available, newer commits, runner service logs, and pod/node events. If the cancellation was intentional, rerunning the job could trigger duplicate deployments or publishes.

### `interruptible` and auto-cancel

`interruptible` specifies whether a job may be canceled during pipeline auto-cancel scenarios per GitLab policy. Use it for work that can be rerun safely such as linting, unit tests, or temporary builds. For jobs with hard-to-reverse side effects such as deploys, migrations, or release publishing, ensure the job is not auto-canceled mid-operation.

```yaml
unit_tests:
  stage: test
  interruptible: true
  script:
    - ./ci/unit-tests.sh

deploy_production:
  stage: deploy
  interruptible: false
  environment:
    name: production
  script:
    - ./ci/deploy.sh production
```

`interruptible: false` does not stop authorized users from canceling manually or prevent infrastructure failures. It affects only auto-cancel behavior in scenarios supported by GitLab. Inspect `workflow:auto_cancel` and project settings to understand the effective policy.

### Designing jobs that can stop safely

For jobs that may be canceled:

- Use idempotent operations or operations resumable from recorded state.
- Record pre/post side-effect state in the target system.
- Use locks like `resource_group` when multiple jobs can touch the same environment.
- Design deployments around immutable release IDs/digests, not mutable tags.
- Have rollback or reconciliation mechanisms if a job is stopped partway through.
- Do not rely completely on `after_script` to undo side effects; it may not run if a runner disappears abruptly.

`resource_group` serializes jobs using the same resource; it does not prevent pipelines from being created, does not replace idempotency, and does not automatically recover half-finished operations.

## Collecting Diagnostics When a Job Fails

You can use `after_script` and `artifacts:when: always` to preserve diagnostic info in common failures:

```yaml
diagnostic_build:
  stage: test
  timeout: 30m
  variables:
    RUNNER_SCRIPT_TIMEOUT: 24m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 4m
  script:
    - mkdir -p diagnostics
    - ./ci/run-tests.sh
  after_script:
    - mkdir -p diagnostics
    - date -u +%Y-%m-%dT%H:%M:%SZ > diagnostics/collected-at.txt
    - df -h > diagnostics/disk.txt || true
    - df -i > diagnostics/inodes.txt || true
    - free -h > diagnostics/memory.txt || true
  artifacts:
    when: always
    paths:
      - diagnostics/
    expire_in: 7 days
```

This example collects diagnostics inside the job container. `free -h` may reflect container or host view depending on runtime; it does not replace cgroup/container metrics. These commands also cannot diagnose fully if the runner host is already out of disk or the container was killed before `after_script` ran.

Never put `env`, `.env`, credential files, raw request headers, or secrets into diagnostics. On shared runners, memory/disk data might expose details about other workloads; collect only information permitted within job scope.

To investigate on the host, runner administrators or monitoring need to gather Docker daemon logs, kernel OOM logs, filesystem metrics, and Kubernetes events. Do not grant privileged access to jobs merely so jobs can read host logs themselves.

## Controlled Retries and Recovery

Retries are appropriate only when the cause is transient and the operation can be rerun safely. Before configuring retry:

1. Classify the failure as script/application, runner system, network, timeout, OOM, or cancellation.
2. Determine whether the job has side effects.
3. Verify whether the job is idempotent and safe to resume.
4. Cap retry attempts and apply them only to matching failure types.
5. Record the attempt number to avoid masking recurring errors.

Example retrying once only for runner infrastructure failures:

```yaml
build:
  stage: build
  retry:
    max: 1
    when:
      - runner_system_failure
  script:
    - ./ci/build.sh
```

Do not retry OOM or disk full before addressing capacity; subsequent attempts will likely hit the same error. Do not retry deployments without knowing whether the previous attempt partially completed.

## Quick Decision Table

| Log or status | Evidence to look for | First remediation step |
| --- | --- | --- |
| `Job execution took longer than...` | Job/project/runner timeout and per-command durations. | Find slow or hanging step; set timeout at the right layer and add request deadlines. |
| Exit code `124` | Command wrapped by GNU `timeout`. | Identify the command exceeding its limit; review timeout and progress. |
| Exit code `137` or `Killed` | Docker `OOMKilled`, cgroup memory events, kernel logs, or pod state. | Confirm OOM before raising memory; reduce concurrency or fix memory usage. |
| `No space left on device` | `df -h`, `df -i`, Docker storage, workspace, and ephemeral storage. | Identify full filesystem; clean up by proper owner or increase capacity. |
| Pod `Evicted` | Pod/node events, `DiskPressure`, memory pressure, and resource limits. | Address node resources or pod requests/limits per root cause. |
| Job `canceled` right after a new commit | Auto-cancel policy and newer pipeline. | Confirm intended behavior; adjust `interruptible`/auto-cancel if needed. |
| Job stops when runner restarts | Runner service logs, host events, autoscaler, or node lifecycle. | Stabilize runner/host and design jobs to be safe to rerun. |
| Job canceled while deploy is running | Audit/event logs, deployment state, and lock/resource group. | Check target system state before retrying or rolling back. |

## Practice Exercises

1. Create a test job with a short timeout in a sandbox project; observe the timeout message and distinguish job timeout from command timeout.
2. Add `RUNNER_SCRIPT_TIMEOUT` and `RUNNER_AFTER_SCRIPT_TIMEOUT`; confirm diagnostics have time to run when the script times out normally.
3. Run a memory-heavy workload in a test container with a low limit; observe the exit code and verify `OOMKilled` or cgroup evidence.
4. Create many temporary files in a test workspace to observe block space and inodes; clean up the directory afterward.
5. On a test Docker runner, inspect `docker system df` and identify images/layers/cache eligible for cleanup per policy.
6. With a test Kubernetes executor, inspect pod events and distinguish `OOMKilled` from eviction due to `DiskPressure`.
7. Enable auto-cancel for redundant pipelines in a sandbox project; mark test jobs `interruptible` and keep deploy jobs non-interruptible.
8. Simulate a job canceled mid-way through an operation with side effects; verify detection of partial state and recovery.
9. Retry only a safely repeatable runner system failure; compare against retrying unresolved OOM/disk-full errors.
10. Write a runbook covering symptoms, evidence to collect, runner/infrastructure owner, and safety preconditions before retrying.

When finished, you can distinguish timeouts, OOM, disk exhaustion, and cancellations using evidence from jobs, runners, and executors. Diagnosing the right layer, scoping retries, and designing safe cleanup/recovery keep pipelines stable without hiding errors or causing duplicate side effects.
