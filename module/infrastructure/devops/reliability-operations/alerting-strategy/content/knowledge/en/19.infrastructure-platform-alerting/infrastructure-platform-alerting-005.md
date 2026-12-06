# Distinguishing Planned Restarts from Repeated Process Crashes

A process restart does not automatically indicate a service incident. During new version rollouts, configuration changes, node maintenance, or cluster scaling, the platform may intentionally replace or restart workloads. Conversely, a process that repeatedly exits and gets restarted by a supervisor or orchestrator may signal application crashes, memory exhaustion, dependency failures, or failing health checks.

Alerting solely on restart counts floods on-call engineers with unnecessary notifications during normal deployments. Ignoring all restarts during maintenance windows can mask genuine failures. You must combine process signals with deployment events, orchestration state, user impact, and recovery time to establish the true context.

This lesson belongs to the **Infrastructure and Platform** chapter of the **DEVOPS_ALERTING_STRATEGY** module. The module teaches how to design actionable operational alerts from service health, SLOs, and user impact; tune thresholds; reduce noise with grouping and inhibition; route to on-call teams; build runbooks; and test alert pipelines. Distinguishing planned restarts from repeated crashes ensures alerts reflect real platform behavior and guide on-call engineers to the right action.

## 1. Distinguishing Types of Restarts

Before setting alert thresholds, differentiate three events commonly lumped together as a "restart":

| Event | What Happens | Common Indicators |
|---|---|---|
| Process restart | A process exits and is relaunched by a supervisor within the same execution environment | PID changes, restart counter increments, short uptime |
| Instance or container replacement | The orchestrator creates a new instance and terminates the old one | Pod/container ID or instance name changes; workload rollout occurs |
| Machine or node reboot | The OS or virtual machine reboots, affecting multiple workloads | Boot ID changes, node transitions `NotReady` then `Ready`, multiple services disrupted together |

These categories are related but not equivalent. For example, a rolling deployment typically creates new Pods and terminates old Pods; that is planned instance replacement, not necessarily a container inside the old Pod crashing. A container failing its liveness probe may be restarted inside the same Pod. A node reboot can cause many Pods to be evicted or recreated.

Therefore, verify exactly what a metric counts: process launches, container restarts, new Pod creations, or node reboots. Never sum counters with different meanings into a single threshold.

## 2. Identifying Planned Restarts

A planned restart is an action belonging to a scheduled change or operational procedure with a defined scope, timing, and owner. Common scenarios include:

- **Rolling deployment:** replacing application versions across batches of instances to maintain serving capacity.
- **Configuration or secret change:** recreating workloads to load updated configuration.
- **Platform maintenance:** upgrading the kernel, runtime, Kubernetes node, hypervisor, or OS.
- **Node drain and migration:** scheduler moving workloads to other nodes before node maintenance.
- **Scale-in or autoscaling:** removing instances per policy as demand drops, provided the application supports graceful shutdown.
- **Scheduled restart:** an approved operational task restarting a service during a defined window.
- **Self-healing instance replacement:** the platform proactively provisions a replacement after detecting an unhealthy host or instance. This action is automated, yet the initial failure still requires triage; never assume every self-healing action is routine maintenance.

A restart can be classified as planned when verifiable context confirms:

1. A corresponding change, deployment, maintenance window, or orchestration event exists.
2. Service, environment, workload, and instance scope match the plan.
3. The restart timing falls within the announced window.
4. Replaced instance count and rollout pace stay within approved limits.
5. New instances become Ready/healthy within the expected timeframe.
6. Serving capacity and user SLIs stay within acceptable bounds.
7. The change completes without unplanned restart loops.

A single "deployment started" log message is not enough to classify all subsequent restarts as normal. A rollout can introduce a bad configuration that makes every new container crash. Monitor rollout progress, new instance state, and service health throughout the change.

## 3. Identifying Repeated Process Crashes

Repeated crashes happen when a process exits abnormally or cannot remain healthy, prompting a supervisor, container runtime, or orchestrator to relaunch it. Key warning signs include:

- Restart counters rising continuously within a short window.
- Very short instance lifetimes; processes exit right after becoming Ready.
- Repeated `CrashLoopBackOff`, `Error`, `OOMKilled`, or equivalent states.
- Abnormal exit codes or termination reasons, especially repeating the same pattern.
- Continuous liveness probe failures triggering restarts.
- Application starts up but cannot reach databases, brokers, secret stores, or dependencies.
- Resources climbing rapidly to limits, such as memory hitting cgroup limits or file descriptors running out.
- A group of instances failing together after a change, or an instance continuing to restart after a rollout finishes.
- Users experiencing concurrent spikes in 5xx errors, timeouts, latency, or failed transactions.

Common root-cause categories:

| Cause Category | Examples | Evidence to Look For |
|---|---|---|
| Application bug | Panic, unhandled exception, startup failure | Stack trace, last logs before exit, exit status |
| Resources | OOM, CPU starvation, exhausted file descriptors or disk full | Memory working set, limits, kernel/runtime events, node resources |
| Dependencies | Database refusing connections, DNS errors, broker unavailable | Timeouts, connection errors, dependency metrics |
| Health checks | Overly sensitive liveness probe, wrong check endpoint, overly short timeout | Probe events, endpoint latency, probe config |
| Config or secrets | Wrong environment variable, expired secret, missing permissions | Config revision, secret version, startup logs |
| Platform | Runtime bug, node pressure, unstable storage or network | Node conditions, runtime logs, platform events |

Do not conclude root cause from exit code alone. For instance, code 137 usually reflects `SIGKILL` and can indicate an OOM kill, yet it can also come from an explicit external kill signal. Code 143 usually indicates `SIGTERM` and appears during controlled shutdowns, though you still need to check who sent the signal and why. Exit code 0 can indicate normal job completion, or a design flaw if a long-running service exits cleanly and gets restarted endlessly by its restart policy.

### 3.1. Distinguishing Readiness, Liveness, and Startup Probes

In Kubernetes, the three probes serve distinct purposes:

- **Readiness probe** indicates whether a container is ready to receive traffic. Readiness failures remove the Pod from serving endpoints; they do not restart the container by themselves.
- **Liveness probe** checks whether a process is alive and able to keep running. Enough liveness failures cause kubelet to restart the container.
- **Startup probe** gives slow-starting applications time to initialize. When configured, liveness and readiness checks do not run until the startup probe succeeds.

If readiness keeps failing, users can be impacted even if restart counts do not rise. If a liveness probe tests a flaky dependency, the application may enter mass restarts even though the process itself is alive. Inspect probe events, application logs, and each probe's intent before raising thresholds or disabling checks.

## 4. Gathering Context Before Classifying

A complete signal set should answer: which process restarted, why did it restart, what events happened concurrently, and are users affected?

### 4.1. Process and Container Signals

Collect at minimum:

- Restart counter and timestamp of the latest restart.
- Process/container uptime before each exit.
- Exit code, termination reason, and signal if available.
- PID, container ID, Pod UID, or instance ID to separate process restarts from instance replacements.
- Current state: `Running`, `Ready`, `NotReady`, `Waiting`, `Terminated`, or equivalent.
- Failed startup count and backoff duration.
- CPU, memory, throttling, memory limit, disk, and file descriptors.
- Current logs and logs from the previous run.

For short-lived workloads like batch jobs, exiting upon completion is expected behavior. Know whether the workload is a daemon/service, a continuous worker, or a bounded job.

### 4.2. Platform and Change Events

Correlate restart timing with:

- Deployments, rollouts, rollbacks, and image tags.
- Changes to configs, secrets, feature flags, or environment variables.
- Maintenance schedules, node drains, node reboots, and autoscaling.
- Scheduler, container runtime, kubelet, or systemd events.
- Changes to resource limits, probes, restart policies, or affinity.
- Changes in dependencies, network, DNS, storage, and access permissions.

Use a single synchronized timeline. Clock skew between nodes, log collectors, and alerting systems can make events appear to happen before or after their actual causes.

### 4.3. Health and User Impact Signals

Place restarts alongside relevant SLIs:

- Availability and transaction success rate.
- Error rate, timeouts, and percentile latency.
- Ready instances vs. desired replicas.
- Traffic and remaining processing capacity during rollouts.
- Queue lag, consumer lag, and oldest backlogged task age.
- Dependency error rate and saturation.

A single process restart may have zero user impact if enough replicas remain and traffic shifts safely. Conversely, a single restart in a critical single-point component can cause a full outage. Severity must reflect real impact and redundancy, not raw restart count alone.

## 5. Triage and Classification Workflow

Follow this order to avoid premature conclusions:

1. **Identify the subject:** did a process, container, Pod, instance, or node restart? Note service, environment, namespace, and workload.
2. **Check schedules:** look for a deployment/change ID, maintenance window, autoscaling event, or node operation matching the time and scope.
3. **Inspect termination cause:** examine termination reason, exit code, signal, previous logs, probe events, and pre-restart resource usage.
4. **Correlate timelines:** compare restarts against deployments, config changes, dependency faults, node events, and SLIs.
5. **Assess impact:** check Ready replicas, traffic, availability, error rate, latency, and backlog.
6. **Classify:** verified planned restart; abnormal restart; or insufficient evidence.
7. **Act:** for planned restarts, monitor progress and impact; for repeated crashes, investigate via runbook, mitigate impact, and notify the right team.
8. **Verify post-mitigation:** confirm restart rates return to baseline, instances stabilize, rollouts complete, and SLIs recover.

If evidence is insufficient to classify, mark the state as **undetermined**. Alerts should specify which context is missing—such as no matching change ID or missing termination reason. Never automatically downgrade severity simply because a restart happened near a deployment time.

## 6. Designing Context-Aware Alerts

### 6.1. Do Not Apply One Restart Threshold to Every Workload

A worker might restart once per config update; an API might tolerate near-zero restarts outside rollouts; a batch job might launch every hour. Tune thresholds to workload type, change cadence, redundancy level, and SLOs.

Combine multiple conditions:

- Restart count increasing within a short window.
- Current state waiting, crashing, or not Ready.
- Repeated short uptimes or growing backoff.
- Ready replica ratio below target.
- Degrading SLIs or error budget burn rate.
- Absence of a valid change event matching service, workload, and timestamp.

An alert built solely on a restart counter may work as an informational signal, while paging on-call should require evidence of sustained failure or service impact.

### 6.2. Example Prometheus Queries for Kubernetes

The metrics below typically come from `kube-state-metrics`. Exact metric names, labels, and scrape behavior depend on versions and config, so verify against real data before deploying rules.

Detect container restarts increasing over 10 minutes:

~~~promql
sum by (namespace, pod, container) (
  increase(kube_pod_container_status_restarts_total[10m])
) > 2
~~~

Detect containers in `CrashLoopBackOff`:

~~~promql
kube_pod_container_status_waiting_reason{
  reason="CrashLoopBackOff"
} == 1
~~~

Detect `OOMKilled` termination reason:

~~~promql
kube_pod_container_status_last_terminated_reason{
  reason="OOMKilled"
} == 1
~~~

These are example signal conditions, not complete production rules for every cluster. In real deployments, scope to relevant namespaces/workloads, exclude short-lived jobs, add an appropriate `for` duration, attach owner/service labels, and combine with replica availability or SLIs. Never apply `increase(...) > 2` as a universal default across all services.

### 6.3. Tiering Alert Severity

Organize alerts into three tiers:

| Tier | Typical Condition | Action |
|---|---|---|
| Informational | Restarts align with registered rollout/maintenance, service remains healthy | Log event, monitor rollout |
| Warning | Abnormal restart increase or unready instances without clear user impact | Notify workload owner, inspect logs and events |
| Page | Sustained crash loop, replica shortage, or user SLIs breaching/threatening SLOs | Wake on-call, mitigate impact, and run runbook |

For example, a container restarting twice during a rolling update might only need logging if replicas remain sufficient and SLIs are normal. Those same two restarts on a single-replica service accompanied by rising 5xx errors may demand immediate paging. Alert levels must reflect service risk.

### 6.4. Alert Labels and Notification Content

Useful labels include:

- `service`, `environment`, `namespace`, `workload`.
- `owner` or responsible on-call team.
- `severity` and signal type such as `restart`, `crashloop`, `oom`.
- `change_id` or `maintenance_id` if the event is registered.

Descriptions should contain:

- Affected workload and instance names.
- Restart count and measurement window.
- Latest restart time, termination reason, and exit code if present.
- Ready vs. desired replica status.
- Matching change event or explicit note that none was found.
- Links to dashboards, logs, events, and runbooks.
- First diagnostic action to take.

Example alert payload:

~~~text
Title: Abnormal restarts on payment-worker
Service: payment
Workload: payment-worker
Environment: production
Restarts: 4 in 10 minutes
Last termination reason: OOMKilled
Matching Change ID: none found
Impact: consumer lag rising, pending confirmation transactions increasing
Action: check memory limit, previous run logs, and queue lag
Runbook: link to payment-worker runbook
~~~

## 7. Reducing Noise Without Hiding Real Failures

Grouping, inhibition, and silences give on-call teams contextualized alerts, provided they are tightly scoped to the right events.

**Grouping:** group restart alerts belonging to the same workload or rollout so each Pod does not trigger a separate notification. Retain instance details and termination reasons inside the group payload so on-call sees the full scope.

**Inhibition:** suppress or lower instance-level alerts when a service-level alert already explains the same incident and the recipient has complete context. Never inhibit an independent OOM alert simply because a deployment alert is firing; the two can have distinct causes.

**Silence:** apply only to a specific service/workload/environment, with a change ID, owner, and expiration timestamp. Never silence an entire namespace or cluster just because one node group is undergoing maintenance.

During planned restart windows, keep alerts protecting user impact, SLOs, replica shortages, and stalled rollouts active. If restarts exceed expected counts, outlast the window, fail to yield Ready instances, or degrade SLIs, abnormal alerts must still fire even while the maintenance window is open.

Once the change finishes, confirm silences expired or were removed properly. Temporary exceptions need an owner and review date; never let an operational workaround become permanent masking.

## 8. Practical Examples

### 8.1. Planned Rolling Deployment

An API runs with six replicas. The team deploys a new version via rolling update, replacing one Pod at a time. During rollout:

- Old Pods receive shutdown signals and terminate gracefully.
- New Pods launch with the updated image and pass startup/readiness checks.
- Ready replica count dips temporarily yet keeps sufficient serving capacity.
- Old container restart counters do not increment; Pod UIDs change.
- Deployment events and change IDs match timestamp, namespace, and workload.
- Error rate, latency, and transaction success stay within SLO.

Classify this as a planned instance replacement. Record the event and monitor rollout until full Ready replicas are restored. If new Pods fall into `CrashLoopBackOff` or Ready replicas drop below threshold, fire an abnormal alert and halt/roll back per deployment policy.

### 8.2. Repeated Worker Process Crashes

A payment-processing worker runs three replicas. After a config update, two containers begin restarting continuously. Restart count climbs four times in ten minutes, termination reason is `OOMKilled`, memory hits its limit, queue lag rises, and the age of the oldest message keeps climbing.

Even though restarts started immediately after a change event, do not treat them as planned restarts. The change explains the timing, not that the behavior is normal. On-call needs to:

1. Inspect config diffs and memory limits.
2. Read previous-run logs and verify memory usage before termination.
3. Assess remaining capacity of the third replica and queue lag growth rate.
4. Shed load or roll back the config per runbook if appropriate.
5. Monitor restart rate, queue lag, and pending transactions post-mitigation.

The incident is considered recovered only when workers stay stable, backlog drains on schedule, and business SLIs return to acceptable thresholds.

## 9. Runbook for Investigating Repeated Restarts

Runbooks should guide on-call engineers through collecting evidence and mitigating impact step by step. For Kubernetes, common inspection commands are:

~~~bash
# Check Pod status and restart counts
kubectl get pods -n <namespace> -o wide

# Check events, probe failures, and container status
kubectl describe pod <pod-name> -n <namespace>

# View logs from the previous container run
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous

# Check latest events in the namespace
kubectl get events -n <namespace> --sort-by=.lastTimestamp

# Check rollout progress
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
~~~

For services managed by `systemd` on Linux, check status and logs:

~~~bash
systemctl status <service-name>
systemctl show <service-name> -p NRestarts -p Result -p ExecMainCode -p ExecMainStatus
journalctl -u <service-name> --since "30 minutes ago"
~~~

Replace placeholders with real names and use appropriate access privileges. Commands and properties may vary across OS, runtime, and configuration versions. Runbooks should link to dashboards, centralized logs, rollback instructions, and service escalation contacts.

Investigation checklist:

- [ ] Identified the restarted process/container/Pod/instance/node.
- [ ] Identified whether the workload is a long-running service, worker, or finite job.
- [ ] Correlated change IDs, rollouts, maintenance windows, and node events.
- [ ] Collected termination reason, exit code, signal, and previous-run logs.
- [ ] Checked probes, restart policy, resources, and dependencies.
- [ ] Assessed Ready replicas, traffic, SLIs, queue lag, and user impact.
- [ ] Classified as planned restart, abnormal restart, or insufficient evidence.
- [ ] Verified alert routed to the right owner with an accessible runbook.
- [ ] Post-mitigation, confirmed restart rate returned to baseline and temporary silences expired/removed.

## 10. Common Mistakes

**Treating every restart as a failure.** Rolling updates and node maintenance replace instances intentionally. Cross-check change events and rollout state before paging.

**Treating every restart near a deployment as planned.** A release can trigger a crash loop. Check new instance status, termination reasons, and SLIs throughout the rollout.

**Looking only at the restart counter.** Counters do not explain why a process exited, and new Pods may be created instead of old containers restarting. Combine IDs, events, exit reasons, and uptime.

**Equating readiness failures with process restarts.** Readiness failures typically stop traffic routing to a Pod; liveness failures trigger container restarts. Identify the exact probe type.

**Concluding root cause from exit code alone.** Exit codes are clues; cross-check signals, runtime events, kernel logs, and application logs.

**Silencing all alerts during maintenance windows.** You still need to catch SLO burn, replica shortages, stuck rollouts, OOMs, or excessive crash loops.

**Checking only that the process is running again.** A running process might still fail to serve traffic, consume queues, or reach dependencies. Verify user journeys and SLIs.

## 11. Key Principles to Remember

Classify restarts using context and evidence. Planned restarts must match a change or platform event with clear scope, timing, and ownership, followed by recovery on schedule and within SLOs. Repeated crashes typically show up as rising restarts, short uptimes, abnormal termination reasons, probe failures, resource exhaustion, or service impact.

Good alerts combine restart rates with current state, change events, replica availability, and SLIs. Grouping consolidates events from the same wave; inhibition and silences apply narrowly, expire automatically, and never hide user-impact alerts. When evidence is missing, keep status undetermined and continue investigating.
