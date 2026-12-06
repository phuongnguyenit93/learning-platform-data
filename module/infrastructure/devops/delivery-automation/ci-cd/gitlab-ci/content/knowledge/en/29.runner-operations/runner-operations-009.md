# Recovering from Runner Loss and Handling Stuck Jobs

GitLab Runner is the component that executes CI/CD jobs. When a runner host loses connectivity, its service stops, an executor fails, or no matching runner remains available, jobs can sit pending indefinitely, enter ambiguous states, or fail mid-execution. Proper recovery requires identifying which runner manager is affected, checking each job's current state, determining whether the root cause sits in GitLab, networking, the executor, or the host, and only then restoring the runner and deciding whether to retry jobs.

In the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, runners link `.gitlab-ci.yml` definitions to the execution environments for building, testing, packaging, and deploying. Losing a runner does not mean the entire pipeline's data is lost; however, a job running on a lost host usually cannot resume from where it stopped. Retried jobs normally restart from the beginning, so scripts must be idempotent and important artifacts must be saved upon completion.

## 1. Distinguishing Runner, Runner Manager, Executor, and Job

These components interact closely yet have distinct lifecycles:

| Component | Role | Failure Example |
|---|---|---|
| GitLab project/group/instance runner | Runner object assigned to a project, group, or instance, with tags and usage policies. | Runner paused, locked to another project, or disallowed on protected jobs. |
| Runner manager | A running GitLab Runner process connecting to GitLab to accept jobs; each manager can run on its own host or pod. | Service stopped, host lost network, process crashed. |
| Executor | How the manager creates job execution environments. | Docker daemon failed, Kubernetes API unreachable, shell workspace out of disk. |
| Job | A single execution of pipeline scripts inside an executor. | Job pending, running while runner disconnected, timed out, or failed. |

One runner object can be backed by one or multiple runner managers. Thus, when the UI shows a runner offline, check which specific manager lost its heartbeat. Another manager under the same runner may still accept new jobs, though it will not take over active job processes on a lost host.

## 2. Recognizing Job States and Signs of Runner Failure

The term **stuck job** typically describes an operational symptom: a job sits pending because no matching or available runner can be found. It is not necessarily a distinct job state across every GitLab version.

| State/Symptom | Common Meaning | First Check |
|---|---|---|
| `pending` for an extended period | Job is waiting for a runner or execution slot. | Runner online status, tags, protected settings, project assignment, and concurrency. |
| UI displays stuck warning | No eligible runner exists or matching runners are unavailable. | Tags, paused/offline state, run untagged, runner scope, and project permissions. |
| `running` with frozen logs | Job was assigned, but the runner manager/executor may have disconnected or hung. | Runner service, host, executor, networking, and job timeout. |
| Prolonged `canceling` | GitLab requested cancellation, yet the runner has not acknowledged or the executor has not stopped the process. | Runner connectivity, remaining processes/containers/pods, and timeout. |
| `failed` with runner/system error | Job failed due to runner, executor, API, or execution environment issues. | Job trace and runner logs around the failure timestamp. |
| `waiting_for_resource` | Job is waiting for a locked resource, typically a `resource_group`. | Whichever job holds the resource group and queue order. |
| Runner `offline` | Runner manager stopped sending heartbeats or cannot reach GitLab. | Service/process, DNS, TLS, proxy, and outbound connectivity. |
| Runner `paused` | Runner is configured not to accept new jobs. | Project/group runner settings and maintenance schedules. |

Do not immediately hit retry when seeing pending jobs. If the cause is a tag mismatch or paused runner, repeated retries just pile up more waiting jobs and clutter the queue.

## 3. General Recovery Runbook

Follow this sequence to avoid canceling healthy jobs or wiping out diagnostic evidence:

1. Identify the project, pipeline ID, job ID, runner ID/description, and when the issue began.
2. Classify the job: pending/stuck, running with stale logs, canceling, failed, or waiting for resource.
3. Check the runner state in GitLab and its corresponding manager on the host.
4. Inspect networking, host resources, and executor; save needed logs before restarting.
5. Restore the service/host or provision a replacement runner manager if the host is permanently lost.
6. Verify the runner connects and executes a simple diagnostic job.
7. Handle older jobs: wait, cancel, or retry based on actual execution state and script side effects.
8. Monitor queues, job failures, and resources once the runner resumes service.

```mermaid
flowchart TD
    A["Job pending or not updating"] --> B{"What state is the job in?"}
    B -->|"Pending / stuck"| C["Check runner eligibility, tags, pause, and capacity"]
    B -->|"Running / canceling"| D["Check manager, host, and executor"]
    B -->|"Failed"| E["Read job trace and runner logs"]
    C --> F{"Suitable runner online?"}
    F -->|"No"| G["Restore or register runner manager"]
    F -->|"Yes"| H["Check slots, queue, and job config"]
    D --> I{"Host/process still alive?"}
    I -->|"Yes"| J["Restore service/executor"]
    I -->|"No"| G
    E --> K["Determine transient vs. script error"]
    G --> L["Verify runner and run diagnostic job"]
    J --> L
    H --> L
    K --> M["Fix root cause before deciding to retry"]
    L --> N["Inspect old jobs and side effects"]
    M --> N
    N --> O["Cancel/retry with control and monitor"]
```

## 4. Gathering Evidence Before Changing the Runner

In GitLab, open **Build > Jobs** or the affected pipeline to record:

- Project, pipeline ID, job ID, and commit SHA.
- Job name, stage, required tags, and `timeout`.
- Runner description/ID listed on the job.
- Timestamp of the last log update.
- Job trace, error message, and final state.
- Whether the job uses `resource_group`, `needs`, `retry`, or `interruptible`.
- Whether the job produces side effects such as image publishing, deployments, migrations, or external resource creation.

Under **Settings > CI/CD > Runners**, inspect runners assigned to the project/group, manager states, tags, paused, protected, locked, and untagged settings. Menu names may vary slightly by GitLab version.

Never share runner authentication tokens, `CI_JOB_TOKEN`, deploy tokens, or secrets in tickets or logs. Before sending logs elsewhere, strip authorization headers, URLs containing tokens, environment variables, and sensitive values.

## 5. Checking a Runner Manager on Linux

If GitLab Runner is installed as a Linux system service, inspect the service and logs:

```bash
sudo gitlab-runner status
sudo gitlab-runner list
sudo gitlab-runner verify
sudo systemctl status gitlab-runner
sudo journalctl -u gitlab-runner --since "30 minutes ago" --no-pager
```

What each checks:

- `status` shows whether the runner service is running on the host.
- `list` displays runners configured locally in `config.toml`.
- `verify` tests whether registered runners can reach GitLab; it does not prove executors or jobs are healthy.
- `systemctl status` and `journalctl` reveal process exits, configuration errors, TLS/network failures, and restart timestamps.

Once logs are saved and you confirm the manager process is stuck or stopped, restart the service:

```bash
sudo systemctl restart gitlab-runner
sudo systemctl status gitlab-runner
sudo gitlab-runner verify
```

Restarting the manager can interrupt jobs currently supervised by the manager/executor depending on executor and shutdown behavior. Before restarting, check active jobs and assess interruption safety. Do not restart repeatedly in a loop without finding the root cause, as that causes repeated job failures.

## 6. Checking a Dockerized Runner

When the runner manager runs inside a Docker container:

```bash
docker ps -a --filter name=gitlab-runner
docker logs --since 30m gitlab-runner
docker inspect gitlab-runner
docker stats --no-stream gitlab-runner
```

Check:

- Whether the container is running or stuck in a restart loop.
- Whether mounts for `config.toml` and the runner system ID remain intact.
- Whether the Docker daemon is healthy and reachable by the runner manager.
- Whether disk, inodes, or Docker storage are exhausted.
- Whether container networking resolves and connects to the GitLab coordinator.

Only after saving logs and confirming the manager container is unhealthy, consider:

```bash
docker restart gitlab-runner
docker logs --since 5m gitlab-runner
```

Restarting the container restarts only the runner manager container; it does not recover a lost build container or resume a job from where it left off. Inspect leftover build containers and clean them up per executor policy before deleting.

## 7. Checking a Runner on Windows

For GitLab Runner installed as a Windows service, open PowerShell with appropriate privileges:

```powershell
Get-Service -Name gitlab-runner
Get-WinEvent -LogName Application -MaxEvents 100 |
  Where-Object { $_.ProviderName -match 'gitlab-runner' } |
  Select-Object TimeCreated, LevelDisplayName, Message
```

Once the service is confirmed stopped or faulted and logs are captured:

```powershell
Restart-Service -Name gitlab-runner
Get-Service -Name gitlab-runner
gitlab-runner.exe verify
```

Verify the service account, permissions on build directories, proxy variables, certificate store, and executor access. A service running under a different account than an interactive login may see different environment variables or network drives.

## 8. Determining Runner Offline vs. No Matching Runner

An online runner can still skip jobs when configuration rules do not match. Verify one by one:

| Setting | Verification Question |
|---|---|
| Tags | Which tags does the job require? Does the runner carry all of them? |
| Run untagged jobs | The job has no tags; is the runner allowed to accept untagged jobs? |
| Protected runner | Does the job run on a protected branch/tag eligible to use this runner? |
| Paused | Is the runner paused? |
| Project/group assignment | Is the runner assigned to the pipeline's project/group? |
| Locked runner | Is the runner locked to another project or scope? |
| Shared/group/project runner | Has the project enabled the corresponding runner tier? |
| Runner version | Is the runner version compatible with the GitLab instance and executor? |
| Capacity | Are all slots/concurrency currently occupied? |

If a runner is online with mismatched tags, update runner tags or job tags per agreed policy. Never add production tags to an untrusted runner merely to clear pending jobs.

## 9. Checking Concurrency and Processing Capacity

Jobs can sit pending on an online runner when slots are full or the host is overloaded. Relevant settings typically include:

- `concurrent`: maximum jobs a single GitLab Runner process handles concurrently across all its runner entries.
- `limit`: maximum concurrent jobs for a specific runner entry.
- `request_concurrency`: number of concurrent requests the runner sends to GitLab to poll for jobs.
- Executor CPU, memory, disk, inodes, network, and quotas.

Abbreviated `config.toml` example:

```toml
concurrent = 4
check_interval = 3
shutdown_timeout = 30

[[runners]]
  name = "linux-docker-build"
  url = "https://gitlab.example.com"
  token = "glrt-REDACTED"
  executor = "docker"
  limit = 2
  request_concurrency = 2

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    volumes = ["/cache"]
```

This is an illustrative configuration; never copy sample tokens or put real tokens in docs or logs. `concurrent = 4` limits the process total, while `limit = 2` caps this individual entry. Raising these numbers without measuring CPU/memory/disk can slow jobs down or exhaust executor resources.

When queues grow, verify whether the runner is genuinely busy or failing to pick up jobs. Raising concurrency helps only when the host and executor have spare headroom; if the machine is maxed out, add runner managers/workers or autoscaling instead of overloading one host.

## 10. Checking Networking and GitLab Coordinator Connectivity

The runner manager requires outbound connectivity to the GitLab instance at the configured URL. Common issues:

- DNS fails to resolve the GitLab hostname.
- Firewalls or proxies block HTTPS or WebSockets/long polling per instance configuration.
- Internal CA certificates are missing on the host or inside containers.
- Proxy environment variables are not passed to the service.
- System clock skew breaks TLS verification or token validation.
- The GitLab instance or reverse proxy is returning errors or rate limiting requests.

Test DNS and HTTPS directly from the runner environment, not just an admin workstation:

```bash
getent hosts gitlab.example.com
curl --fail --silent --show-error --head https://gitlab.example.com/
timedatectl status
```

If an internal CA is used, install it using methods supported by GitLab Runner and the OS. Never work around failures by disabling TLS verification or skipping certificate checks. Coordinate with network admins on proxy and firewall rules if the runner cannot reach required endpoints.

## 11. Checking Executors and Host Resources

### Docker Executor

Check the Docker daemon, build containers, image pulls, storage driver, networking, and socket permissions. Errors like `Cannot connect to the Docker daemon`, image pull timeouts, or `no space left on device` point to executor/host issues rather than pipeline YAML.

### Kubernetes Executor

Check the namespace, service account, RBAC, quotas, node capacity, and job Pods. Pods may remain pending due to insufficient CPU/memory, image pull errors, unmountable PVCs, or admission policy rejections.

Example diagnostic commands (replace `gitlab-runner` with the actual namespace configured for your Kubernetes executor):

```bash
kubectl get pods -n gitlab-runner
kubectl describe pod <job-pod> -n gitlab-runner
kubectl get events -n gitlab-runner --sort-by=.lastTimestamp
```

Replace `<job-pod>` with the real Pod name. Do not delete Pods or namespaces before capturing events/logs and verifying whether GitLab has already marked the job finished.

### Shell Executor

The Shell executor runs scripts directly on the host. Check the service user, file permissions, shell/PATH, toolchains, and workspaces. Never share a Shell runner across jobs with different trust levels; stale workspaces can expose leftover files or data from earlier runs.

### Disk, Memory, and Processes

Check filesystem usage, inodes, memory, hung processes, stale containers/pods, and runaway logs. Clean data according to runner policies; never wipe entire build/cache directories while active jobs are using them.

## 12. Recovering When a Runner Host Is Completely Lost

If a VM or host is corrupted or deleted, the runner manager on it cannot self-heal. Follow these steps:

1. Confirm the host is truly gone and no processes/jobs remain running elsewhere.
2. Record the runner ID, project/group scope, tags, protected/locked flags, and executor prior to replacement.
3. Provision a clean runner manager host/VM/container from a controlled image or config.
4. Install a compatible GitLab Runner version and needed executor.
5. Register the runner manager with an appropriate runner authentication token or restore configuration per internal procedure.
6. Generate a unique system ID for the new manager; never clone one system ID across multiple managers.
7. Reapply tags, protected flags, scope, concurrency, and executor settings in the proper management locations.
8. Run `gitlab-runner verify`, confirm the runner appears online, and run a diagnostic job without side effects.
9. Allow production queues onto the new runner only after verifying capacity.
10. Clean up the old/stale runner manager entry in GitLab once certain the old host cannot return.

Example registering a manager with a runner authentication token issued by GitLab:

```bash
sudo gitlab-runner register \
  --url "https://gitlab.example.com" \
  --token "$RUNNER_AUTH_TOKEN"
```

The command may prompt for the executor and required parameters depending on version. Modern runner authentication tokens typically carry the `glrt-` prefix; retrieve the token from runner management and store it in a secret store. Never use legacy registration tokens if the instance uses the runner authentication token workflow. Never paste tokens into shell history or logs.

If the old host only lost network connectivity temporarily, do not immediately create a new runner. Having both the old and new managers active simultaneously creates duplicate capacity or confusing management state. Verify whether the old host can return before replacing it.

## 13. Handling Pending or Stuck Jobs

Pending jobs generally require fixing job pickup conditions:

1. Open the job to inspect the "no matching runner" message or required tags.
2. Check that a runner is online, unpaused, and assigned to the project.
3. Match job tags against runner tags.
4. Check protected runner/ref alignment and `run untagged` settings.
5. Check concurrency, `limit`, queues, and executor capacity.
6. Fix the configuration mismatch or restore the runner.
7. Wait for the job to schedule; cancel/retry only if the job has terminated or policy requires a fresh attempt.

Do not cancel pending jobs just to "clear" the queue before identifying why no runner claimed them. Preserve pipeline/job IDs to correlate once runners recover.

## 14. Handling Running Jobs When a Runner Is Lost

Running jobs on a lost host will stop updating logs. GitLab does not checkpoint shell processes, containers, or workspaces to migrate jobs onto another runner. Another runner manager can only accept new jobs; it cannot take over an in-flight process.

Procedure:

1. Confirm the runner manager/host is genuinely dead rather than experiencing delayed log streaming.
2. Check the executor to see whether the job's container/Pod/process is still running.
3. If the job is still running on a live host, restore connectivity or wait for completion; avoid launching a duplicate attempt in parallel.
4. If the host is lost and the job cannot finish, cancel the job via UI/API as needed to unblock the pipeline.
5. If a job stays in `canceling`, wait a reasonable interval for runner acknowledgment; if the runner cannot return, monitor timeouts and final state.
6. Inspect side effects before retrying: was a package published, a deployment partially applied, or a migration executed?
7. Retry the job from scratch only once scripts are safe to rerun or external state has been reconciled.

Retrying a job starts a fresh execution from the beginning rather than resuming from the last command. Long-running tasks needing resumability must persist checkpoints externally or split work into smaller jobs passing versioned artifacts/checkpoints.

## 15. Using Cancel, Retry, and Timeout Properly

| Action | When to Use | Considerations |
|---|---|---|
| Wait for runner recovery | Job is pending and runner will return shortly, or job is still running on a live host. | Watch queue age and job timeout. |
| Cancel | Running/canceling job cannot finish or old attempt must stop before retrying. | Canceling does not guarantee cleanup scripts run if the host is lost. |
| Retry | Job failed/canceled and transient infrastructure cause is resolved. | Reruns from the start; verify idempotency and side effects. |
| Increase timeout | Legitimate work requires more time than current limit allows. | Never raise timeouts to mask hung runners or networks. |
| Decrease timeout | Hung jobs should fail faster without needing long runtimes. | Leave enough margin for normal runs plus cleanup. |

Example bounded retry configuration for infrastructure failures:

```yaml
integration_tests:
  stage: test
  timeout: 30m
  retry:
    max: 1
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
  script:
    - ./ci/integration-tests.sh
```

This retries only once. Verify supported failure reasons for your active GitLab version. Do not add `script_failure` to automatic retries for deterministic code/test bugs needing developer fixes; retrying deterministic failures wastes resources and hides root causes.

## 16. Designing Recoverable and Safely Rerunnable Jobs

Because runners can fail mid-job, jobs with side effects must be inspectable and safe to retry:

- Pin immutable image/package digests or release IDs instead of mutable tags.
- Record completed stages in durable storage for long multi-phase jobs.
- Pass idempotency keys to APIs that create resources, releases, or deployments.
- Before creating a resource, check whether it already exists and belongs to the current attempt.
- Use `resource_group` on GitLab jobs updating the same environment; enforce target-side locks when multiple controllers exist.
- Break large jobs into smaller steps passing checksummed, versioned artifacts/checkpoints.
- Set finite `timeout` values and emit periodic progress logs to tell slow jobs apart from hung jobs.
- Enforce TTLs or garbage collection on test resources in case `after_script` never runs.

Do not rely solely on `after_script` for resource cleanup. If the host or runner process disappears, cleanup scripts will not run. Implement TTLs in ephemeral environments or an independent cleanup job/scheduler to reclaim orphaned resources.

## 17. Standby Runner Managers and Autoscaling

Running multiple runner managers improves availability for claiming new jobs when one host goes offline. Options include:

- Multiple managers sharing one runner object under GitLab's supported model.
- Runner managers on ephemeral VMs/instances autoscaled by queue depth.
- Kubernetes executor spinning up an isolated Pod per job.
- Runner pools separated by workload and trust boundary: build, test, release, deploy.

However, runner manager HA primarily protects **intake of new jobs**. It does not automatically fail over an actively running job from a dead host onto another host. In-flight jobs still depend on timeouts, cancellation, retries, or application-level checkpoints.

When running multiple managers:

- Never share writable working directories across managers.
- Ensure each manager has a distinct system ID.
- Manage tokens and configs through secret management.
- Tune concurrency to each host's physical capacity.
- Separate production runner pools from untrusted pools.
- Monitor offline managers, stale managers, and revoked runner tokens.
- Test single-manager failure in staging before relying on it in production.

## 18. Handling Jobs Stuck on Resource Groups or Executor Queues

Not every long-pending job indicates runner loss. Jobs can sit in `waiting_for_resource` because another job holds a `resource_group`, or wait because executor Pods/VMs have not provisioned yet.

Check:

- Which job currently holds the resource group and whether it is running abnormally long.
- Whether the resource group's process mode forces newer jobs to wait behind older ones.
- Whether the runner manager has free slots while the executor fails to launch containers/Pods.
- Whether the Kubernetes namespace has sufficient quotas, node capacity, and valid PVCs.
- Whether the autoscaler is waiting on cloud capacity or hitting API permission errors.

Never alter a resource group's process mode or cancel the job holding it without understanding its side effects. For deployments, prioritize correctness and release ordering over clearing queues by blind cancellation.

## 19. Protecting Data and State After an Incident

After losing a runner, determine which data was persisted externally versus what existed only on the host:

| Data | Typical Storage | After Host Loss |
|---|---|---|
| Job trace/log | GitLab job trace | Usually retains log chunks uploaded before disconnection. |
| Artifacts | GitLab artifact storage after upload completes | Available only if uploaded; files remaining in workspace are lost. |
| Cache | Cache backend / local runner cache | Retained or lost depending on backend; cache is regenerable. |
| Workspace | Executor filesystem/container | Typically lost along with the host/container. |
| Deployment state | Target Kubernetes/cloud/service | Must be inspected directly in the target system. |
| Release metadata | Registry, GitLab releases, or metadata store | Verify digests/versions and publish timestamps. |

Never assume a failed job left zero side effects. For example, an image push may finish right before the runner drops before reporting final status, or a deployment may apply while final logs fail to reach GitLab. Before retrying a publish or deploy job, inspect the registry and target environment to avoid duplicate releases or actions.

## 20. Monitoring and Alerting for Early Detection

Track metrics across runner managers, runner pools, and projects:

- Online/offline runner manager counts and offline duration.
- Pending/stuck job counts and age of the oldest pending job.
- Queue wait time (pending to running latency).
- Job failures broken down by runner, executor, and failure reason.
- Job retry, cancellation, and timeout rates.
- CPU, memory, disk, inodes, networking, and lingering containers/Pods.
- Active concurrency versus `concurrent`/`limit`.
- Connection errors to the GitLab coordinator, DNS, TLS, proxies, and executor APIs.
- Cache hit/miss rates and artifact/dependency transfer times.

Alert when a production runner pool has zero online managers, pending age breaches SLOs, disks approach capacity, or runner system failures spike. Include runner ID/description, project, job ID, and log links in alerts—never tokens or secrets.

## 21. Common Troubleshooting Reference

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Job pending reporting no matching runner | Tags, protected settings, runner scope, or runner paused. | Compare job tags and runner config; never assign production runners to untrusted jobs. |
| Runner offline in GitLab | Service stopped, host lost network, or manager cannot reach coordinator. | Check service/logs, DNS/TLS/proxy, and outbound connectivity. |
| Runner online yet jobs do not run | Concurrency full, runner blocks untagged jobs, or project disabled runner. | Check `concurrent`, `limit`, tags, and runner assignment. |
| Job running while trace stops updating | Manager/executor hung or host lost. | Check processes, containers/Pods, and timeout; cancel/retry after checking side effects. |
| Job stuck in canceling | Runner never received cancel signal or executor failed to stop process. | Restore connectivity, check active processes, and wait through timeout cleanly. |
| `gitlab-runner verify` fails | Invalid token/URL, runner deleted/revoked, or network/TLS error. | Verify config and token scope; re-register only when needed and approved. |
| Docker executor fails to create container | Docker daemon, permissions, storage, or registry error. | Inspect daemon logs, socket permissions, disk, and image pull. |
| Kubernetes executor leaves Pod pending | Insufficient capacity, quotas, RBAC, PVC, or image pull secret. | Run `describe pod` and inspect events, quotas, nodes, and service account. |
| Repeated job timeouts | Genuinely slow job, overloaded runner, deadlock, or network issue. | Compare against normal duration, logs, resources, and timeout policy. |
| Retry creates duplicate publish/deploy | Non-idempotent script or side effect completed before runner died. | Check target releases/digests and enforce idempotency keys/guards. |

## 22. Runner Loss Recovery Checklist

- Record project, pipeline ID, job ID, runner ID, and incident timestamp.
- Distinguish an offline runner from a paused runner or pending job lacking a matching runner.
- Check the runner manager status on the exact host.
- Save logs before restarting or replacing the host.
- Check networking, TLS, proxy, disk, memory, and executor health.
- Confirm tags, protected flags, runner scope, and concurrency.
- If the host is lost, provision a new manager with a distinct system ID and securely managed token.
- Run `gitlab-runner verify` and a diagnostic job before resuming critical workloads.
- Check whether older jobs remain running or left unrecorded side effects.
- Cancel/retry under control; remember retries restart from the beginning.
- Verify artifacts, image digests, deployments, and migrations in target systems.
- Monitor pending queues and failure rates post-recovery.
- Clean up stale runner managers and leftover executor resources once confirmed safe.

## 23. Key Takeaways

Runner recovery begins by distinguishing the runner object, runner manager, executor, and job. Pending or stuck jobs usually point to runner eligibility, tags, protected settings, and capacity; running jobs with frozen logs point to the manager, host, and executor. `gitlab-runner verify` tests registration connectivity but does not prove active jobs are healthy. When a host is completely lost, provision and verify a new runner manager before accepting jobs—never expect another manager to resume in-flight jobs. Cancel and retry decisions must account for real state and side effects because retries start from scratch. Designing idempotent jobs, finite timeouts, durable checkpoints/artifacts, standby runner managers, and monitoring enables pipelines to recover smoothly from runner outages.
