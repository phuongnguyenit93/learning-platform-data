# Maintaining Runners Without Unplanned Work Disruptions

This lesson belongs to the **Runner Operations** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides learners in designing GitLab CI/CD pipelines with .gitlab-ci.yml, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery securely.

GitLab Runner provides pipeline execution capacity. When a Runner requires upgrades, OS patching, certificate replacement, executor configuration changes, or host maintenance, stopping the service abruptly can fail running jobs, waste build time, and create queue backlogs. Safe maintenance requires knowing which projects the Runner serves, what jobs are currently running, whether spare capacity is sufficient, and how to stop the Runner from accepting new jobs before touching the machine.

The core workflow is **plan → verify spare capacity → pause accepting new jobs → drain running jobs → perform maintenance → verify → resume → monitor**. The goal is to control exactly when new jobs stop arriving and minimize pipeline impact.

After this lesson, you will be able to:

- Inventory Runners, consuming projects, and dependent jobs prior to maintenance.
- Distinguish pausing a Runner, draining jobs, and stopping the Runner process.
- Check queues, active jobs, and replacement Runner capacity.
- Gracefully stop GitLab Runner so active jobs finish cleanly.
- Maintain Runners using Docker, Kubernetes, or Shell executors.
- Perform version upgrades, config edits, certificate updates, and storage cleanup under control.
- Verify the Runner after maintenance and restore job intake step by step.
- Prepare rollbacks and maintenance notices to prevent unexpected disruptions.

## 1. Activities That Can Disrupt Pipelines

A Runner may require maintenance for many reasons:

| Activity | Risk If Executed While the Runner Is Actively Accepting Jobs |
|---|---|
| Upgrading GitLab Runner | The process may be stopped or restarted mid-job. |
| Patching OS or rebooting host | Containers, shell processes, and running jobs on the machine may be terminated. |
| Upgrading Docker/container runtime | The executor may fail to launch new containers; active containers may be affected. |
| Upgrading Kubernetes nodes or cluster | Job pods may be evicted, rescheduled, or interrupted. |
| Editing config.toml | Invalid settings or changes to executor, concurrency, or paths may break jobs. |
| Rotating CA/TLS certificates | The Runner may lose connectivity to GitLab, registries, or internal services. |
| Cleaning disk/cache/container images | Workspaces, layers, or data used by active jobs may be deleted. |
| Rotating Runner tokens or re-registering | The Runner may lose authentication or create duplicate identities during cutover. |

A single maintenance action can affect numerous projects when a Runner is shared at the group or instance level. Therefore, before modifying any host, determine usage scope and owners of dependent pipelines.

### Three States to Distinguish

- **Paused:** GitLab stops assigning new jobs to that Runner. The Runner still exists and can be resumed after maintenance.
- **Draining:** The Runner accepts no new jobs and waits for already-accepted jobs to finish.
- **Stopped:** The GitLab Runner process or service has terminated; the machine executes no new jobs.

Pausing is a scheduling state in GitLab. Draining is an operational phase waiting for active jobs to finish. Stopping is an action on the Runner host. Simply pausing does not mean the Runner process has stopped, and abruptly stopping is not a substitute for draining.

## 2. Inventory Before Scheduling Maintenance

Before touching a Runner, gather details on the Runner and its dependencies:

- Runner ID, description, scope (project, group, or instance), and status.
- Projects/groups using the Runner.
- Tags, protected status, untagged job allowance, and executor.
- Concurrent job counts, concurrency settings, and resource limits.
- Associated host, VM, Kubernetes namespace/cluster, or autoscaling group.
- GitLab Runner version, OS, Docker/container runtime, and config.
- Paths for config.toml, certificates, caches, build directories, and data needing backup.
- Long-running jobs such as integration tests, deployments, releases, or manual jobs.
- Whether backup Runners share matching tags, CPU architecture, networking, permissions, and capacity.

Runner scope dictates maintenance blast radius. Pausing a group Runner shared by multiple projects halts new job intake from that Runner across all of them. An instance Runner can serve even more groups and projects. Always verify scope before pausing.

### Capturing a Pre-Maintenance Baseline

Record metrics to compare after maintenance completes:

| Metric | Purpose |
|---|---|
| Active running jobs | Know how many jobs must drain. |
| Pending jobs by tag | Identify queues likely to grow once paused. |
| Median/p95 pending duration | Spot overloaded backup Runners. |
| Recent job failure/cancel rate | Establish a baseline to distinguish pre-existing issues from maintenance regressions. |
| CPU, RAM, disk, and network | Assess machine health before and after. |
| Runner contact/online status | Confirm GitLab connectivity. |
| Artifact/cache upload/download health | Catch helper or storage regressions post-maintenance. |

Do not look solely at total job counts. A Runner might handle specialized jobs with unique tags; if no other Runner carries those tags, matching jobs will sit pending immediately once the Runner is paused.

## 3. Verifying Spare Capacity

If standby Runners exist, verify they can genuinely take over the jobs of the Runner entering maintenance.

Verify:

1. Backup Runners are online and not paused.
2. Tags satisfy all job requirements.
3. The Runner is assigned to the right projects/groups.
4. Protected status matches pipeline protected branches/tags.
5. CPU architecture, OS, and executor are compatible.
6. Network access and permissions reach required registries, package repositories, and services.
7. CPU, RAM, disk, concurrency, and quotas have headroom for additional jobs.
8. Secrets access complies with policy without sharing credentials across unintended boundaries.

Example job with specific tags:

~~~yaml
build_release:
  stage: build
  tags:
    - linux-amd64
    - release-builder
  script:
    - ./ci/build-release.sh
~~~

The backup Runner must carry all required tags. A Runner tagged only with linux-amd64 will not pick up jobs requiring both linux-amd64 and release-builder.

### Calculating Added Load

Suppose Runner A typically runs 4 concurrent jobs while Runner B is currently running 3 jobs. If Runner B has a max concurrency of 6, B has at most 3 free slots before even accounting for per-job CPU/RAM. Shifting all of Runner A's workload onto B can grow queues or overload the machine.

Never evaluate capacity by slot count alone. If image build jobs each need 4 CPUs and 6 GiB RAM, a Runner with 3 open slots but only 4 allocatable CPUs cannot absorb three such jobs.

If no replacement Runner exists, announce expected queue delays in advance. For deadline-sensitive jobs or major releases, schedule maintenance outside peak hours or provision a standby Runner beforehand.

## 4. Pausing the Runner to Stop Accepting New Jobs

GitLab provides pause/resume controls for Runners. When paused, the Runner stops picking up new jobs from assigned projects and can be resumed once maintenance completes. Pausing does not delete the Runner or alter local registration config.

For project Runners, users with project Maintainer permissions or administrators can manage the Runner at:

1. Open the project.
2. Go to **Settings → CI/CD**.
3. Expand **Runners**.
4. Locate the Runner under Assigned project runners.
5. Select **Pause from accepting jobs**.

For group Runners, open the group and go to **Build → Runners**. Pausing a group Runner affects all projects and subgroups using it. For instance Runners, the setting resides under **Admin → CI/CD → Runners** and requires administrator access.

After pausing:

- Verify the Runner's status in GitLab.
- Watch pending jobs and verify backup Runners pick them up if available.
- Track remaining active jobs on the machine entering maintenance.
- Do not begin upgrading or rebooting immediately just because GitLab shows Paused.

Pausing stops GitLab from dispatching new jobs, but jobs already in flight must be tracked separately. Wait for them to complete or handle them according to your announced plan.

## 5. Draining Active Jobs

Draining is the phase of waiting for the Runner to finish jobs already picked up before stopping the service or modifying the host.

### Draining Procedure

1. Pause the Runner in GitLab.
2. Open the list of running jobs and identify those executing on that Runner.
3. Flag long-running jobs, deploy jobs, service-dependent jobs, or jobs awaiting manual steps.
4. Watch logs and job states until completion.
5. Confirm zero active jobs remain on the Runner.
6. Verify no child processes or pending artifact/cache uploads remain in progress.
7. Proceed to stopping the service only after drain conditions are met.

Pending jobs are not active jobs. While a Runner is paused, new jobs may sit pending waiting for other Runners. Monitor the queue separately to gauge user impact.

### Setting a Drain Deadline

Some jobs can run for hours or pause at manual actions. Before the maintenance window, define a drain timeout and handling rules:

- Jobs finishing before the deadline: proceed with maintenance.
- Jobs unlikely to finish in time: coordinate with owners to move or re-run them on another Runner.
- Hung jobs: confirm whether canceling is safe; never kill processes arbitrarily.
- Active deploy/release jobs: coordinate with application owners before canceling.

If a job must be canceled, record the pipeline/job ID and reason so owners know which jobs must be re-run after maintenance.

## 6. Stopping GitLab Runner Gracefully

When GitLab Runner executes via its run command on Linux, sending SIGQUIT tells the Runner to stop accepting new builds and exit after currently running builds complete. SIGTERM or SIGINT tells it to abort running builds and exit sooner; do not use them instead of a graceful shutdown when active jobs must be preserved.

GitLab Runner documentation specifies:

| Signal | Behavior |
|---|---|
| SIGQUIT | Stop accepting new builds; wait for active builds to complete, then exit. |
| SIGTERM/SIGINT | Abort active builds and exit early. |
| SIGHUP | Reload Runner configuration in the running process. |

Send the signal strictly to the main Runner process. With Shell or Docker executors, never use pkill or killall for graceful shutdown, as they can hit child processes handling artifacts or caches and cause those steps to fail.

### Using SIGQUIT Directly

When managing the process directly, find the main Runner PID from service status or startup logs, then run:

~~~sh
sudo kill -SIGQUIT <MAIN_RUNNER_PID>
~~~

Do not substitute a child PID for MAIN_RUNNER_PID or run killall across all gitlab-runner processes. Verify the exact PID before signaling.

### Configuring systemd for Graceful Stop

When GitLab Runner is managed by systemd, the unit must send SIGQUIT and wait long enough for jobs to finish. An illustrative drop-in configuration:

~~~ini
[Service]
KillMode=mixed
TimeoutStopSec=7200
KillSignal=SIGQUIT
~~~

Save the configuration at:

~~~text
/etc/systemd/system/gitlab-runner.service.d/kill.conf
~~~

Then reload systemd:

~~~sh
sudo systemctl daemon-reload
~~~

TimeoutStopSec=7200 waits up to two hours in this example. Pick a limit matching maximum job durations and operational policy. Once the timeout expires, systemd terminates remaining processes, which can fail running jobs.

Once the Runner is drained and the service is properly configured, run:

~~~sh
sudo systemctl stop gitlab-runner.service
sudo systemctl status gitlab-runner.service
~~~

Do not assume every GitLab Runner installation already uses SIGQUIT. Verify the unit file and actual behavior prior to your maintenance window. If the service manager defaults to SIGTERM, stopping the service can abort running jobs.

## 7. Maintenance by Executor Type

The Runner manager and executors have separate lifecycles. Stopping the Runner service disrupts job orchestration; stopping the Docker daemon, Kubernetes nodes, or host directly impacts running workloads.

### Docker Executor

Before upgrading Docker Engine or rebooting the host:

- Pause the Runner and drain active jobs.
- Confirm zero job containers remain running.
- Back up config.toml and required Docker certificates/configs.
- Inspect disk usage for image layers, volumes, and build directories.
- Upgrade Docker and Runner in a pre-tested order.
- Restart services and confirm the Runner successfully launches a test container.

Never run blanket Docker resource cleanup while jobs are running. In particular, avoid running docker system prune --all --volumes as routine cleanup on shared Runner hosts, as it can delete images, volumes, or caches needed by other jobs.

### Kubernetes Executor

With the Kubernetes executor, distinguish the Runner manager from job pods. The Runner manager talks to GitLab and creates pods; job pods execute builds and tests.

Before upgrading nodes or maintaining the cluster:

1. Pause the Runner to halt new job intake.
2. Drain jobs and confirm existing job pods have finished.
3. Inspect namespaces, quotas, service accounts, and RBAC.
4. When upgrading the Runner manager deployment, use a rolling strategy with a termination grace period long enough for graceful shutdown.
5. During node maintenance, inspect PodDisruptionBudgets, eviction policies, and active job pods.
6. Never delete running job pods just to vacate a node; coordinate with owners or wait for completion.
7. Afterward, verify the Runner manager creates pods and helper/service containers function.

If a job pod gets evicted during node maintenance, the job may fail and require a retry. Pausing the Runner manager does not protect previously created job pods from node draining.

### Shell Executor

The Shell executor runs scripts directly on the host. Consequently, OS maintenance, reboots, or directory cleanup require extra caution:

- Pause and drain all jobs on the host.
- Check for child processes, test services, and leftover background processes.
- Never delete build directories or caches before confirming jobs have finished.
- Back up configs and custom-installed tools.
- Patch OS, reboot, and verify the job execution user's permissions.
- Verify PATH, toolchains, shells, disk mounts, and networking after boot.

The Shell executor shares the host environment with jobs. Never use such hosts for untrusted code if credentials or system data accessible to jobs exist on the machine.

## 8. Maintaining Configuration, Certificates, and Credentials

### Modifying config.toml

Before editing config:

1. Locate the active config and exact file path.
2. Back up the file preserving permissions and ownership.
3. Draft a clear diff of intended field changes.
4. Review tags, executor, concurrency, timeouts, resource limits, volumes, and networking.
5. Confirm values match the installed Runner version.
6. Reload with SIGHUP if the change supports hot reload; otherwise, pause, drain, and restart per procedure.
7. Inspect logs after reload/restart and verify the Runner remains online.

Example backup prior to editing:

~~~sh
sudo cp -p /etc/gitlab-runner/config.toml \
  /etc/gitlab-runner/config.toml.backup
~~~

Never copy configs containing tokens or secrets into tickets, logs, or public repositories. Protect backup files like credentials.

### Rotating CA/TLS Certificates

When replacing CAs or certificates for GitLab, registries, or internal services:

- Identify every endpoint using the certificate.
- Inspect expiration dates, issuers, and current chains.
- Install the new trust chain before removing the old CA if running an overlap window.
- Test connectivity from the exact Runner manager host.
- Test source cloning, image pulling, and artifact uploads afterward.
- Restart only if required by configuration or TLS libraries.
- Keep a valid rollback certificate available during the transition.

A Runner may appear online in GitLab yet still fail image pulls or artifact uploads if different endpoints rely on separate CAs.

### Rotating Runner Authentication Tokens

There is no need to rotate tokens simply for routine maintenance. Rotate only on security schedules, suspected compromise, or registration workflow changes. When migrating to a new Runner:

1. Create the new Runner with matching scope and tags through administrative workflows.
2. Configure and verify the new Runner before shifting workloads.
3. Route a test job to the new Runner and verify permissions.
4. Pause the old Runner and drain remaining jobs.
5. After confirming no projects or jobs still depend on it, delete or unregister the old Runner per procedure.
6. Revoke the old token once unused and update the change log.

Never send tokens over chat, commit them to files, or print them in terminal logs. Tokens authorize Runner connectivity to GitLab and must be guarded as secrets.

## 9. Reclaiming Disk Space Without Breaking Jobs

Runners accumulate build directories, caches, container images, volumes, logs, and temporary files. Disk cleanup is routine maintenance, yet easily breaks active jobs if performed while workloads run.

### Before Cleaning Up

- Pause the Runner and drain active jobs.
- Identify full filesystems with df -h and large directories using appropriate tools.
- Distinguish build workspaces, caches, local artifacts, Docker layers, and logs.
- Review active retention and cleanup policies.
- Back up any data needed for investigations or audits.

Example Linux disk checks:

~~~sh
df -h
sudo du -xhd1 /var/lib/gitlab-runner 2>/dev/null
sudo du -xhd1 /var/lib/docker 2>/dev/null
~~~

Actual paths depend on config.toml, the Runner service user, and the executor. Do not run deletions using example paths before verifying exact directories on the host.

### Policy-Driven Cleanup

- Prefer built-in cleanup mechanisms of the executor and Runner.
- Delete old workspaces only after confirming no running job owns them.
- Manage Docker images/layers by retention; never delete shared volumes arbitrarily.
- Keep essential caches or accept controlled cache misses after cleanup.
- Configure log rotation and retention limits.
- Monitor disk usage once the Runner resumes accepting jobs.

Cache misses typically slow jobs down but must never break build correctness. If a job succeeds only with a pre-existing cache, revisit the build and dependency setup.

## 10. Controlled GitLab Runner Upgrades

Runner upgrades must maintain compatibility with the GitLab version, executor, OS, and pipeline features in use.

### Before Upgrading

1. Read release notes for both target and current versions.
2. Check compatibility notes and deprecated or renamed config keys.
3. Confirm whether the Runner uses a package, binary, container image, or Helm chart.
4. Prepare the rollback path to the prior version.
5. Back up config.toml, certificates, systemd drop-ins, and deployment manifests.
6. Verify standby Runners or schedule a maintenance window.
7. Pause and drain the Runner.

### Performing the Upgrade

- Stop the process via graceful shutdown.
- Install the new version or swap the image/container per organizational deployment practices.
- Preserve existing config, system ID state, and file permissions.
- Start the Runner.
- Verify the version and service status.
- Check startup logs, GitLab connection, and Runner status.
- Run a smoke test job without production privileges.

Example post-start checks:

~~~sh
gitlab-runner --version
gitlab-runner status
gitlab-runner verify
~~~

gitlab-runner verify confirms whether registered Runners can connect to GitLab. A passing verify result does not prove the executor, Docker daemon, Kubernetes RBAC, cache, or artifacts work; a smoke test job is required to validate those paths.

### Minimal Smoke Test

A test pipeline can confirm:

- The Runner picks up jobs from the expected project/ref.
- Source checkout succeeds.
- Images and services pull or start.
- Simple scripts execute.
- Artifacts upload and download.
- Caching works if jobs use cache.
- Jobs reach dependency mirrors or registries per granted permissions.
- The Runner does not log secrets.

Use test jobs suitable for the environment; never run smoke tests with production deployment permissions without operational approval.

## 11. Resuming and Monitoring After Maintenance

Resume job intake only after the Runner is healthy and smoke tests pass.

1. Confirm the Runner appears online in GitLab.
2. Verify tags, protected status, scope, and executor match prior settings.
3. Confirm the service/manager shows no restart loops or authentication errors.
4. Resume the Runner in GitLab.
5. Watch initial jobs across each critical workload category.
6. Compare pending times, job durations, failure rates, and resources against baseline.
7. Verify artifact/cache handling, registries, service containers, and deployment jobs if handled by this Runner.
8. Close the maintenance window only once queues stabilize and related errors stay absent.

If the Runner is shared across multiple projects, notify project owners upon completion and verify specialized tags have resumed processing jobs.

## 12. Rolling Back Failed Maintenance

If the Runner stays offline or smoke tests fail, do not resume normal workloads right away. Leave the Runner paused while diagnosing the failure.

| Issue | Recovery Action |
|---|---|
| Runner fails to start | Check service logs, file permissions, config, and system ID; restore backup config if needed. |
| Runner online but verify fails | Check GitLab URL, DNS, proxy, TLS chain, firewall, and authentication token. |
| Jobs fail to launch containers | Check Docker/container runtime, executor config, image pulls, and socket permissions. |
| Kubernetes job pods fail to create | Check namespace, RBAC, quotas, scheduler, and service account. |
| Jobs hit OOM or disk full | Check resource limits, ephemeral storage, workspaces, and node disk space. |
| Artifact/cache uploads fail | Check helper image, object storage, certificates, and networking. |
| New version introduces bugs | Gracefully stop Runner, revert to prior package/image version, and verify config compatibility. |
| New certificate untrusted | Restore the last known valid trust chain and test the specific endpoint. |

Rollback means more than reinstalling a binary. Restore configurations, certificates, service environment variables, and executor dependencies if any of those changed as well.

## 13. Sample Maintenance Window Runbook

| Phase | Owner | Exit Criteria |
|---|---|---|
| T-1 day | Runner owner notifies affected projects/tags, schedule, and fallback options. | Teams know jobs may queue and plan around deadlines. |
| T-30 min | Operator captures baseline, standby Runners, active jobs, and disk state. | Adequate standby capacity or agreed wait window confirmed. |
| Start | Operator pauses Runner in GitLab. | Runner stops accepting new jobs. |
| Drain | Operator monitors active jobs and waits for completion. | Zero jobs needing preservation remain on the Runner. |
| Maintenance | Operator backs up, upgrades/patches, edits config, or updates certs. | Changes applied with a verified rollback point. |
| Startup | Operator starts service/manager and checks status. | Runner online and verified. |
| Testing | Operator runs smoke test. | Checkout, script, artifacts/cache, and executor pass. |
| Resume | Operator unpauses Runner. | New jobs resume scheduling. |
| Monitor | Runner owner watches queue depth and failure rate. | Metrics return to normal; close maintenance. |

### Pre-Pause Checklist

- [ ] Runner scope and all dependent projects identified.
- [ ] Maintenance window and expected impact communicated.
- [ ] Backup Runners or pending-job handling plan verified.
- [ ] Running jobs and deadline-critical jobs recorded.
- [ ] Config, certificates, and required state backed up.
- [ ] Graceful shutdown mechanism and drain timeout confirmed.
- [ ] Rollback plan and responsible owner ready.

### Pre-Resume Checklist

- [ ] Runner service/manager running stably.
- [ ] Runner online and verified.
- [ ] Tags, scope, protected status, and executor accurate.
- [ ] Smoke test passed.
- [ ] Artifacts/cache and networking functional.
- [ ] No recurring errors in service logs.
- [ ] Project owners notified as needed.

## 14. Self-Check

**Scenario 1:** A Runner has been paused in GitLab. Can the host be rebooted immediately?

Answer: Not yet. Pausing stops new job dispatch, but you must check and drain already-accepted jobs and wait for artifact uploads/downloads to finish before stopping the service or rebooting.

**Scenario 2:** A Linux Runner executes jobs with the Docker executor. An operator sends SIGTERM to stop the service. What can happen?

Answer: SIGTERM/SIGINT tell the Runner to abort active builds. For graceful shutdown, send SIGQUIT to the main Runner process and configure the service manager to send the right signal and wait long enough.

**Scenario 3:** A group Runner is used by 12 projects. What happens when you pause that Runner?

Answer: The Runner stops accepting new jobs from all projects and subgroups using it. Assess blast radius and replacement Runner capacity before pausing.

**Scenario 4:** The Runner is online after an upgrade, yet jobs fail to upload artifacts. What should be checked?

Answer: Check the helper container/image, networking, certificates, and object storage; successful git checkout does not prove the artifact upload path works.

**Scenario 5:** Runner disk is nearly full. Can you run docker system prune --all --volumes while jobs are running to free space?

Answer: No. That command can delete images, volumes, or data currently used by active jobs. Pause, drain, inspect filesystems, and clean up per policy only after confirming zero active workloads.

**Scenario 6:** A new Runner passes verify, yet smoke test jobs fail to create Kubernetes pods. Should you resume the Runner?

Answer: Not yet. Verify only tests Runner-to-GitLab connectivity. Resolve namespace, RBAC, quota, service account, or scheduler issues and re-run the smoke test before resuming.

Safe Runner maintenance is about controlling both job intake and job execution lifecycles. Pausing halts new job dispatch, draining protects in-flight work, graceful shutdown lets processes exit cleanly, and smoke tests prove executors and artifact/cache paths work after changes. With clear inventories, spare capacity, maintenance windows, and rollback plans, teams can upgrade and repair Runners with predictable, controlled impact.

## References

- [GitLab: Manage runners](https://docs.gitlab.com/ci/runners/runners_scope/)
- [GitLab Runner commands and signals](https://docs.gitlab.com/runner/commands/)
- [GitLab Runner system services](https://docs.gitlab.com/runner/configuration/init/)
- [GitLab Runner: Docker executor](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Runner: Kubernetes executor](https://docs.gitlab.com/runner/executors/kubernetes/)
- [GitLab Runner advanced configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
