# Resource Limits and Preventing Long-Running Occupation by Jobs

A runner is where workflows execute scripts, tests, builds, security scans, and deployments. A job can consume CPU, memory, disk space, process counts, network connections, and execution time. Without limits, a faulty task, infinite loop, or malicious input can occupy a runner indefinitely, congest CI/CD queues, inflate costs, or impact other jobs. On self-hosted runners, the impact can also spill over onto host servers, internal services, and shared workloads.

Resource limits are part of the trust boundary. Every job needs sufficient resources to finish its objective while remaining bounded by explicit ceilings, time limits, and termination mechanisms. Setting a single timeout alone does not solve everything: child processes can keep running, temporary files can fill disks, multiple jobs can run concurrently, or one task can continually spawn new jobs. Limits across CPU, memory, disk, processes, network, concurrency, time, quotas, and cleanup must be combined.

This lesson explains how to design resource limits for runners and jobs, how to prevent long-running resource occupation, how to observe warning signs, and how to verify resources are released once a job ends.

## 1. Objectives of Runner Resource Protection

A sound resource policy must achieve these goals:

- A single job cannot exhaust all host CPU, memory, disk, or process table capacity.
- Jobs have a maximum duration and are terminated upon exceeding limits.
- Child processes, containers, and background tasks do not outlive the job lifecycle unless permitted.
- Untrusted jobs are isolated from runners and high-privilege workloads.
- Multiple repositories or teams cannot generate unbounded load on shared runner pools.
- Failed or canceled tasks leave behind no temporary files, containers, volumes, processes, or network resources.
- The system provides sufficient metrics and logs to pinpoint which job caused contention.
- Legitimate tasks can be safely retried after timeouts or cancellations.

These objectives must be enforced across multiple layers. Workflows set timeouts and concurrency; the runner or container runtime enforces resource limits; the OS and orchestrator isolate processes; the CI/CD platform manages quotas and queues; and monitoring detects anomalies.

Do not rely solely on workflow authors to self-limit resources. A workflow can be edited or run code from pull requests. Hard limits must be enforced at the runner, container, or scheduler layer where jobs cannot escalate privileges to disable them.

## 2. Classification of Resources Requiring Limits

| Resource | How it gets exhausted | Consequences |
|---|---|---|
| CPU | Loops, excessive parallel compilation, unbounded fuzzing | Other jobs slow down; runner becomes unresponsive |
| Memory | Large builds, leaking tests, unbounded data processing | OOM kills; runner or co-located services affected |
| Disk | Workspaces, dependencies, logs, image layers, caches, artifacts | Out-of-space build failures; system services disrupted |
| Inodes | Creating massive numbers of small files or directories | Unable to create new files despite free byte capacity |
| Processes/PIDs | Fork bombs, unstopped workers, orphaned child processes | PID exhaustion; runner cannot spawn new processes |
| Network | Unbounded downloads/uploads, tight retry loops, long-lived connections | Bandwidth saturation, connection exhaustion, or internal service impact |
| Time | Hung jobs, infinite waits, unbounded retries | Runner occupation and growing queue backlogs |
| Concurrency | Many simultaneous jobs, workflows continuously triggering jobs | Pool overload and rising costs |
| GPUs or specialized hardware | Jobs holding devices or over-allocating tasks | Starvation for other workloads |
| Logs and artifacts | Continuous stdout flooding, generating huge artifacts | Higher storage costs, slower UIs, and transfer bottlenecks |

Consider both instantaneous and cumulative consumption. One job using high CPU briefly may be legitimate; hundreds doing so concurrently can saturate the pool. One small temporary file is harmless, whereas thousands of uncleaned runs can fill disks over days.

## 3. Defining Resource Budgets per Job Type

Do not apply the same configuration to every workload. Linting, unit tests, container builds, integration tests, fuzzing, and deployments have different profiles.

Profiles can be structured by task type:

| Profile | Tasks | Limits requiring attention |
|---|---|---|
| Lightweight | Linting, formatting, metadata checks | Low CPU and duration; small memory and disk |
| Unit test | Fast tests, logic checks | Moderate CPU/memory; timeouts per suite |
| Build | Compiling, packaging, image creation | Higher CPU/memory; capped disk and caches |
| Integration test | Supporting services, databases, browsers | Memory, PIDs, network, duration, and container cleanup |
| Security scan | SAST, SCA, secret scanning, image scanning | CPU/memory/disk and input size limits |
| Fuzzing | Generating and executing many test cases | Time, CPU, memory, corpus size, and worker count |
| Release/publish | Signing and uploading artifacts | Network, scratch disk, time; concurrency per release |
| Deploy | Updating target environments | Timeouts, retry counts, concurrency per service/environment |

To establish initial budgets:

1. Measure consumption of legitimate jobs across multiple representative runs.
2. Determine typical and peak usage.
3. Add reasonable headroom for normal variance.
4. Set hard limits above observed peaks yet below thresholds impacting the runner.
5. Test with the new limits and monitor timeouts, OOMs, throttling, or disk errors.
6. Adjust based on data; do not raise limits simply for one unexplained anomalous run.

Budgets require owners and review schedules. When builds change significantly or dependencies grow substantially, re-evaluate. Never leave build profiles with unlimited resources merely because compilation is occasionally slow.

## 4. Limiting CPU and Controlling Parallelism

CPU can be consumed by loops, compilation, parallel tests, scanners, or child processes. Distinguish hard CPU limits from relative weights:

- **CPU quota/limit:** caps CPU capacity a process group may consume within a time window. Upon hitting the ceiling, processes are throttled.
- **CPU shares/weight:** determines relative priority when multiple groups contend for CPU; does not necessarily impose an absolute ceiling.
- **CPU affinity:** pins processes to a subset of CPUs; useful for certain workloads, though not a substitute for quotas.
- **Worker/concurrency limit:** caps the number of threads or processes a tool spawns itself.

A job running a compiler with workers matching total host CPUs can bog down the runner, especially when multiple jobs share it. Configure parallelism according to the assigned budget rather than letting tools auto-detect all host CPUs.

Measures:

- Set CPU quotas at the container or cgroup level.
- Set CPU requests/weights so the scheduler allocates fairly.
- Cap worker counts of compilers, test runners, and scanners.
- Avoid running multiple CPU-bound steps in parallel within one job unnecessarily.
- Monitor CPU throttling, run queues, and wait times.
- Use dedicated pools for heavy or long-running tasks.
- Limit concurrent heavy jobs on the same host.

CPU throttling can push legitimate jobs past timeouts. When this occurs frequently, review overall budgets and concurrency rather than simply raising timeouts indefinitely.

## 5. Limiting Memory and Preventing OOM

Memory must be tightly bounded because one job can impact the entire runner on shared hosts. Common causes include memory leaks, loading huge files into RAM, unbounded archive extraction, excessive parallel tests, or lingering child processes.

Measures:

- Set memory limits on containers or cgroups.
- Set appropriate requests so the scheduler avoids packing too many workloads onto one node.
- Cap worker counts and batch sizes in tests/builds.
- Cap sizes of input files, archives, and test datasets.
- Monitor memory peaks, OOM kills, swap, and memory growth rates.
- Avoid allocating buffers sized directly from unvalidated user or artifact inputs.
- Ensure OOM-killed processes do not leave background workloads or ambiguous deployment states.

An OOM kill can terminate a job abruptly. Retain metadata on the job, container, and timestamp to diagnose root causes. Do not automatically retry an OOM-killed job indefinitely, as each attempt can keep consuming resources and compounding load.

Example Kubernetes Job with requests and limits:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: ci-check
spec:
  activeDeadlineSeconds: 1800
  backoffLimit: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: verify
          image: ci-runner-image
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
              ephemeral-storage: "2Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
              ephemeral-storage: "6Gi"
~~~

This is an illustrative configuration. Tune values to the workload and node capacity. Requests guide scheduler placement; limits enforce resource ceilings via Kubernetes and runtime mechanisms. Monitor OOMKilled events, evictions, and node conditions.

## 6. Limiting Disk, Inodes, and Temporary Capacity

Runners accumulate data across workspaces, dependency caches, container layers, test reports, logs, artifacts, and temporary directories. Running out of space breaks jobs and disrupts OS services.

Limit:

- Workspace size per job.
- Ephemeral storage for containers or pods.
- Cache sizes and retention durations.
- Log and artifact sizes.
- Image layer and build cache footprints.
- Inode counts or file counts where filesystems support quotas.
- Temporary directory and test dataset sizes.

Measures:

1. Use dedicated per-job workspaces and delete them upon completion.
2. Cap artifact sizes and upload only required files.
3. Use caches with explicit keys and retention; do not store entire workspaces.
4. Set build cache quotas and purge caches per policy.
5. Check archive sizes before extraction.
6. Detect archives with extreme compression ratios or excessive entry counts.
7. Monitor both byte usage and inode usage.
8. Set alert thresholds before volumes near full capacity.
9. Prevent unbounded verbose logging or test output.
10. Use ephemeral volumes and destroy them after jobs when data need not persist.

Do not check free bytes alone. A runner may have gigabytes free yet exhaust inodes by creating millions of tiny files. Monitor both limits wherever supported by the filesystem.

## 7. Limiting Process Counts and Preventing Fork Bombs

A job can spawn excessive processes or leave background child processes running. This can exhaust PIDs, increase context switching, or prevent the runner from starting new steps.

Measures:

- Set PID limits on containers/cgroups.
- Limit process counts or equivalent Windows Job Objects.
- Deny untrusted jobs host admin privileges or container escape permissions.
- Monitor process counts and process trees per job.
- Terminate the entire process group or container when the job finishes.
- Do not kill only the parent shell process; verify child processes have terminated.
- Restrict permissions to create namespaces or alter cgroups unless necessary.
- Use ephemeral runners for low-trust workloads.

PID limits cap process counts but do not substitute for isolation. If multiple jobs share a user or namespace, ensure one job cannot manipulate another job's processes.

On Windows, use Job Objects to group processes, apply resource limits, and configure terminating the entire group when a job stops. Verify the runner agent genuinely attaches all child processes to the Job Object; if processes can escape the group, limits will not cover everything.

## 8. Limiting Networking and Service Access

Jobs can saturate bandwidth via massive downloads/uploads, excessive connections, or continuous retries. For runners inside internal networks, a compromised job can also scan or hit unrelated services.

Controls must combine resource limits and network policies:

- Restrict egress by required domains, IP ranges, or services.
- Use proxies or gateways with rate limiting and auditing where appropriate.
- Set timeouts for connections, DNS lookups, downloads, and uploads.
- Cap download and upload sizes.
- Configure retries with backoff and maximum attempt counts.
- Limit concurrent connections to registries and internal services.
- Block untrusted runners from accessing metadata endpoints or management networks unless required.
- Apply network namespaces or network policies per runner pool.
- Monitor bandwidth, connection counts, DNS errors, and request rates.

Never open the entire internal network just so a job can fetch dependencies. Identify required endpoints, use approved mirrors or registries, and block out-of-scope access. For jobs handling pull requests from forks, scrutinize egress closely since code could attempt exfiltration.

## 9. Enforcing Multi-Layer Timeouts

Timeouts prevent jobs from hanging indefinitely or occupying runners too long. A single overall workflow timeout is insufficient if one step can hang, one command can retry forever, or a container can keep running after the job finishes.

Set distinct limits:

| Layer | Objective |
|---|---|
| Queue deadline | Caps how long a job waits for a runner before expiring or alerting |
| Job timeout | Caps total job execution duration |
| Step timeout | Caps commands or steps prone to hanging |
| Network timeout | Caps connect, read, and write durations |
| Test timeout | Caps suites or individual test cases |
| Build timeout | Caps compilation, packaging, and image builds |
| Deployment timeout | Caps rollouts and health check waits |
| Cleanup timeout | Caps resource teardown time after stopping |
| Cancellation grace period | Gives processes brief time to exit cleanly before forced kill |

Timeouts must reflect normal execution times plus headroom. Setting them too short breaks valid work; setting them too long delays detecting hung jobs. Track runtime percentiles and separate queue wait times from execution times to diagnose bottlenecks accurately.

Example workflow-level job timeout configuration:

~~~yaml
jobs:
  verify:
    timeout-minutes: 30
    steps:
      - name: Unit tests
        timeout-minutes: 15
        run: ./scripts/test.sh
~~~

Step-level timeout syntax and support depend on the CI/CD platform. If the platform lacks per-step timeouts, wrap commands using OS or utility timeouts and ensure termination signals propagate to the entire process tree.

## 10. Proper Job Cancellation and Child Process Cleanup

When a job times out or an operator cancels a workflow, the runner must stop all associated tasks. Killing only the parent shell can leave child processes, containers, test services, or downloads running.

A solid termination sequence includes:

1. Sending a graceful shutdown signal to the process or process group.
2. Allowing a short grace period for processes to close files, flush state, and release locks.
3. Force-killing remaining processes after the grace period.
4. Stopping containers and sidecars spawned by the job.
5. Revoking job credentials and sessions if supported by the platform.
6. Deleting workspaces, temporary files, and volumes per policy.
7. Confirming the process tree and resources are gone.
8. Recording cleanup outcome and cancellation reason.

Cleanup must run on success, failure, timeout, and cancellation paths. However, cleanup inside a shell trap is not guaranteed to run if the host loses power, the agent is killed, or processes hit OOM. Therefore, run an independent garbage collector or cleanup task at the runner/orchestrator layer to catch orphaned resources.

Never run broad kill commands by process name on shared runners, as they may kill other active jobs. Tag processes and containers with job ID, cgroup, namespace, or Job Object so termination targets only the intended scope.

## 11. Limiting Concurrency and Preventing Queue Overload

Even valid workflows can overload the platform if too many jobs launch simultaneously. Concurrency must be capped at multiple levels:

- Per repository: prevent one project from consuming the entire pool.
- Per branch or workflow: prevent duplicate runs on the same change.
- Per service/environment: prevent two simultaneous deployments.
- Per team or tenant: ensure fair capacity sharing.
- Per runner pool: cap total heavy or untrusted jobs.
- Platform-wide: reserve enough capacity for critical and operational tasks.

Use queues with running-job caps, pending-job caps, and priority policies. When quotas are exceeded, the system should queue, reject gracefully, or report clear reasons rather than letting runners overload.

Conceptual concurrency configuration example:

~~~yaml
concurrency:
  group: repository-workflow-ref
  cancel-in-progress: true
~~~

This illustrates keeping only one active run per lock group and canceling older runs when newer ones arrive. Do not apply `cancel-in-progress` to every workflow: releases, migrations, or deployments may need to reach a safe stopping point before replacement. Choose concurrency keys purposefully and ensure tasks can cancel safely.

## 12. Quotas, Fairness, and Abuse Prevention

Quotas allocate capacity and prevent one repository or user from monopolizing runner pools. Applicable controls include:

- Maximum concurrent jobs per repository or team.
- Maximum pending jobs.
- Total CPU/memory allowed per tenant.
- Runner-minute or cost caps per billing cycle.
- Workflow run rate limits within a time window.
- Rate limits on manual triggers and workflow-dispatch APIs.
- Size limits on artifacts, logs, caches, and uploaded data.
- Dedicated priority for release or incident-response pipelines.

Fairness does not mean every job holds equal priority. Classify critical workloads, experimental workloads, and untrusted workloads. Still, prevent any group from exhausting total capacity by spawning many tiny jobs or continuously retrying.

When enforcing quotas, provide an approved, expiring exception mechanism. Do not grant permanent bypasses to teams routinely hitting quotas; instead, evaluate resource needs and adjust architectures or pool sizing.

## 13. Segregating Runner Pools by Trust Level and Workload Profile

A single runner pool serving every job type creates noisy neighbors and propagation risks. Split pools by trust level and operational profile:

| Pool | Workload | Controls |
|---|---|---|
| Untrusted PR | Pull requests from forks or unreviewed code | Ephemeral runners, no secrets, restricted networking, low quotas |
| General CI | Linting, unit tests, ordinary builds | Per-job quotas, concurrency, and cleanup |
| Heavy build | Large compilations, container builds, heavy security scans | Sized hosts, CPU/memory/disk limits, dedicated queues |
| Release | Signing and publishing artifacts | Protected workflows only, dedicated credentials, heightened auditing |
| Deployment | Staging/production deployments | Environment-scoped networking and identities, approvals, per-service concurrency |

Never let untrusted jobs share hosts or users with jobs holding signing, publishing, or deployment privileges without sufficiently strong isolation boundaries. Ephemeral runners reduce residue, yet still require resource caps while active.

Over-fragmenting dedicated pools can hurt utilization. Monitor utilization and queue depths to size pools appropriately while preserving trust boundaries and resource limits.

## 14. Bounding Inputs That Can Trigger Abnormal Load

Some tasks consume huge resources due to abnormal inputs. Examples:

- Archives with extreme compression ratios or millions of entries.
- Repositories with massive histories or deeply nested submodules.
- Dependency scripts spawning unbounded processes or downloads.
- Tests generating unbounded random data.
- Scanners analyzing oversized files or complex formats.
- Artifact uploads lacking size caps.
- Log floods producing gigabytes of output.
- Retry loops hammering APIs continuously.

Measures:

- Enforce size caps on requests, files, archives, and artifacts.
- Check entry counts before archive extraction.
- Apply timeouts and resource limits to data-processing steps.
- Cap retry counts and enforce backoff.
- Limit worker counts and recursion depths.
- Check out only needed history when checking requirements allow.
- Use registries/mirrors with caching and rate limiting.
- Cap log output and keep only diagnostic essentials.
- Block unnecessary input formats or sources.

Large inputs are not necessarily malicious; they may reflect legitimate project growth. Base limits on real needs and offer a controlled quota-increase path when projects present valid justification.

## 15. Cleaning Workspaces, Caches, Containers, and Orphaned Resources

Cleanup is part of resource policy, not a post-build afterthought. Know which resources jobs create and who owns reclaiming them.

Checklist of items to inspect:

- Workspaces and checkout directories.
- Temporary files, credential files, and sockets.
- Containers, pods, sidecars, and network namespaces.
- Volumes, mounts, loop devices, and disk images.
- Processes, process groups, and background services.
- Caches and build caches.
- Unpublished temporary artifacts.
- Ports, lock files, and test resources.
- Credentials, session tokens, and runner registrations.
- Logs or dumps subject to retention limits.

Attach labels or job ID metadata to resources so cleanup identifies true ownership. Unowned resources or resources belonging to completed jobs must be handled by TTL. For production resources or data meant to persist, apply separate policies rather than deleting solely by age.

Periodic garbage collectors should support dry-run observation before deletion, log targeted objects, and bound scope. Never run broad cleanup commands that could disrupt active jobs.

## 16. Observing and Detecting Long-Running Resource Occupation

Combine metrics across host, runner, container, job, and workflow layers to identify load sources.

| Metric | Meaning | Signs requiring review |
|---|---|---|
| CPU usage/throttling | CPU consumption and throttling duration | A job constantly hits quota or multiple jobs contend for CPU |
| Memory peak/OOM | Memory peak and OOM events | Steadily climbing memory, repeated OOMs |
| Disk/inode usage | Byte capacity and inode counts | Workspaces/caches growing without shrinking |
| PID/process count | Processes per job | Abnormal process spikes or failure to drop after cancellation |
| Network bytes/connections | Bandwidth and connection counts | Huge uploads/downloads, retries, or long-lived connections |
| Job duration | Execution time | Exceeds normal percentiles or runs long without progress |
| Queue wait | Time waiting for a runner | Queues growing even while valid job volume stays flat |
| Cancellation latency | Time from cancel request to termination | Processes continue living after cancellation |
| Runner utilization | Pool saturation | One pool stays full or a host exhibits skewed load |
| Orphan resources | Containers/files/volumes without active jobs | Resources persist after runs finish |

Set alerts on both thresholds and trends. A heavy build job may legitimately consume high CPU while making steady progress; correlate CPU with duration, progress logs, and process state. A hung job may consume little CPU while holding locks, network sockets, or a runner slot. Do not alert on CPU alone.

## 17. Handling Hung or Limit-Exceeding Jobs

When a job breaches timeouts or quotas, follow a consistent procedure:

1. Record job ID, repository, actor, trigger, runner, start time, and current resource consumption.
2. Determine whether the job is performing non-interruptible operations, especially for deployments and migrations.
3. Issue cancellation or timeout signals per the platform mechanism.
4. Wait a bounded grace period for processes to terminate safely.
5. Kill surviving process trees, containers, or pods.
6. Revoke credentials and sessions as supported by the system.
7. Clean workspaces, volumes, and temporary caches.
8. Confirm the runner returns to ready state and resources are released.
9. Record the cause: timeout, quota, OOM, disk full, network stall, or cancellation.
10. Decide whether retries are permitted or whether the workflow/input must be fixed first.

Never automatically retry jobs killed for quota violations without a retry cap. Retries can create feedback loops worsening load. For deployments or migrations, inspect target system state before re-running to avoid duplicate execution.

## 18. Example Runner Limit Configurations

### 18.1 Docker Container

A runner or job container can have CPU, memory, and PIDs capped:

~~~bash
docker run --rm \
  --cpus=2 \
  --memory=4g \
  --memory-swap=4g \
  --pids-limit=256 \
  --network=ci-job-network \
  ci-runner-image
~~~

Values are illustrative. Size CPU and memory to the workload profile; set PID limits high enough for legitimate tools yet low enough to stop runaway process spawning. Use an isolated network with egress policies. Verify the container runtime and host actually enforce these caps, and clean up containers and volumes when jobs finish.

### 18.2 Kubernetes Job

Kubernetes allows configuring requests, limits, active deadlines, and retry limits. The memory section showed resource fields; additional fields can include:

~~~yaml
spec:
  activeDeadlineSeconds: 1800
  backoffLimit: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: verify
          image: ci-runner-image
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
~~~

Set a deadline across the entire Job to stop unbounded workloads. For CronJobs, use an appropriate `concurrencyPolicy` to prevent overlapping periodic runs. Verify pods terminate, temporary volumes are reclaimed, and no orphaned processes or resources remain.

### 18.3 Workflow Timeouts and Concurrency

A CI workflow can enforce job timeouts and concurrency limits per repository/ref. Choose cancellation policies based on task nature. Code checks can usually cancel older runs on new commits; releases, deployments, and migrations require safe termination and state verification before re-running.

Configuration example:

~~~yaml
jobs:
  test:
    timeout-minutes: 30
    steps:
      - name: Run tests
        timeout-minutes: 20
        run: ./scripts/test.sh

concurrency:
  group: ci-checks
  cancel-in-progress: true
~~~

This is a conceptual example; exact syntax and concurrency scoping depend on the platform. Real lock groups should include appropriate repository, workflow, and ref identifiers. Never share a single group across tasks that must not cancel one another.

## 19. Common Mistakes

- **Setting only a total timeout:** child processes or containers keep running after the job ends.
- **Using only CPU shares:** provides no absolute ceiling when a job must be throttled.
- **Omitting memory limits:** a single job can trigger OOM across the entire host.
- **Tracking only byte capacity:** overlooks inodes and file counts.
- **Omitting PID limits:** scripts can spawn excessive processes.
- **Sharing runners for untrusted code and releases:** increases noisy-neighbor and cross-access risks.
- **Infinite retries:** worsens incidents or resource exhaustion.
- **Killing only the parent shell without stopping the process tree:** leaves background processes and orphaned resources.
- **Running cleanup only on success:** misses failures, timeouts, cancellations, and agent disconnects.
- **Misconfiguring concurrency:** accidentally cancels releases or permits simultaneous deployments.
- **Leaving logs and artifacts uncapped:** causes unexpected disk usage and storage costs.
- **Failing to measure queue wait and cancellation latency:** hides where runners bottleneck.
- **Allowing jobs to raise their own limits:** bypasses resource policies at the workflow layer.
- **Skipping verification after changing limits:** legitimate jobs suffer continuous OOMs or timeouts.

## 20. Completion Criteria for a Runner Resource Protection Cycle

A runner pool or workflow can be considered resource-controlled when:

1. Every job type has a defined resource profile and owner.
2. CPU, memory, disk, inodes, and PIDs are capped at the runner/container/orchestrator layer.
3. Network usage and input sizes are bounded to requirements.
4. Jobs, steps, network calls, and cleanup have appropriate timeouts.
5. Concurrency and quotas are enforced per repository, team, pool, and environment.
6. Untrusted workloads are isolated from high-privilege runners.
7. Cancellation terminates the entire process tree and reclaims resources.
8. Cleanup handles success, failure, timeout, cancellation, and agent failure.
9. Metrics cover resource usage, queues, OOMs, throttling, disk, PIDs, and orphaned resources.
10. Retries are bounded and avoid repeating unsafe operations.
11. Tests prove limit-exceeding jobs are stopped without disrupting other jobs.
12. Processes exist to review exceptions and tune quotas using evidence.

Where hard limits cannot yet be enforced at a given layer, document the gap, impact scope, and compensating controls. Never treat monitoring alerts as a substitute for enforced limits when a single job can exhaust resources before operators react.

## 21. Frameworks and Reference Documentation

The following references support designing resource limits and operating runners:

- **Docker documentation – Resource constraints:** limiting container CPU, memory, and resources.
- **Kubernetes documentation – Resource Management for Pods and Containers:** requests, limits, and resource management.
- **Kubernetes documentation – Jobs and CronJobs:** deadlines, retries, and periodic scheduling policies.
- **GitHub Actions documentation – Workflow syntax:** timeouts, concurrency, and workflow limits.
- **Linux cgroup documentation:** process resource control mechanisms.
- **NIST SP 800-53 Rev. 5:** controls for capacity, availability, auditing, and system protection.
- **OWASP CI/CD Security Cheat Sheet:** risks and protections for runners, pipelines, and workloads.

Limit syntax and behavior depend on OS, container runtime, orchestrator, and CI/CD provider. Consult documentation for the exact versions in use, verify limits at the execution layer, and test timeout, OOM, cancellation, and cleanup paths. The objective is keeping every job within its permitted budget and ensuring runners return to a clean state upon completion.
