# Responding to Process Crashes and Continuous Restart Loops

An application can run stably for months and then suddenly exit right at startup. The supervision mechanism automatically restarts the process to preserve availability, yet the next startup fails again. On Kubernetes, this condition may appear as **CrashLoopBackOff**; on traditional hosts, a systemd service may repeatedly cycle between *failed*, *activating*, and *restarting*. The consequence is not just an alert: requests may fail, latency may spike, healthy replicas may become overloaded, queues may accumulate, or business data may be processed multiple times.

**The goal of the response is not to immediately reset the restart count to 0.** The goal is to **assess user impact, collect evidence on why the process terminated, mitigate safely, verify true recovery, and prevent recurrence**. Deleting pods, scaling up replicas, or restarting en masse before understanding the cause can destroy critical logs and make the incident worse.

This lesson is part of the **Application Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, a program that builds service incident management capabilities from detection, severity classification, Incident Command organization, investigation, mitigation, and recovery verification, alongside practicing emergency communication, blameless postmortems, runbook improvements, and drills. It focuses on **process crashes, container termination, restart storms, and crash loops** in Kubernetes applications, containers, and hosts running a process supervisor. The timelines, thresholds, and commands below are learning examples; production procedures and permissions must follow organizational policy.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **process crash**, **process exit**, **container restart**, **CrashLoopBackOff**, **Not Ready**, and restarts caused by probes or orchestration.
2. Investigate application errors, OOM, OS signals, configuration, secrets, dependencies, migrations, probes, and resource limits.
3. Collect status, exit codes, Last State, previous-run logs, events, metrics, and change timelines without destroying evidence.
4. Organize Incident Command and select mitigations with an **owner, scope, approval, guardrails, rollback, and checkpoint**.
5. Verify recovery using process state, capacity, service telemetry, **and business journeys**, not merely by checking whether pods are Running.
6. Practice handling crash loops, startup failures, OOM, dependency outages, communication, and blameless postmortems.

## 1. Crash, Restart, and Backoff Are Not the Same

| Concept | Nature | What to Inspect |
| --- | --- | --- |
| **Process crash** | The process terminates abnormally due to an exception, signal, or runtime error. | Stack trace, stderr, signal, exit code, coredump if authorized. |
| **Normal process exit** | The process finishes its work or receives a valid stop command. | Workload type; a completed Job differs from a long-running service. |
| **Container restart** | The container is relaunched according to restart policy and desired state. | Restart count, termination reason, timestamp, policy. |
| **Crash loop** | The process starts and repeatedly terminates without reaching a stable state. | Lifetime of each run, repeated errors, consequences. |
| **CrashLoopBackOff** | Kubernetes is waiting before the next restart because consecutive runs keep failing. | Waiting reason, Last State, events, previous logs. |
| **Not Ready** | The instance does not meet readiness probe conditions to receive traffic. | Did the pod/container actually terminate? |
| **Liveness failure** | Kubelet determines the container fails the configured liveness condition and may restart it. | Probe events, timeouts, startup, system load. |
| **ImagePullBackOff** | The image could not be pulled successfully; the app has not run and crashed yet. | Registry, image tag/digest, pull permissions, events. |
| **CreateContainerConfigError** | Configuration required to create the container is invalid or missing. | Secret, ConfigMap, volume, runtime error message. |

**CrashLoopBackOff is a symptom of the restart mechanism, not the root cause.** A Deployment expecting a long-running process can restart even if the process exits with code 0, whereas a Job finishing with code 0 is completely normal. You must understand the workload type and lifecycle expectations before declaring an error.

### A Typical Loop Pattern

1. The controller/kubelet creates the container and launches the entrypoint.
2. The application loads configuration, opens connections, warms caches, and starts the server.
3. An exception, OOM, kill, or probe failure causes the container to terminate.
4. The runtime records the terminated state and reason/exitCode; the restart mechanism attempts to relaunch it.
5. Because the fault persists, the cycle repeats; backoff increases the wait interval.
6. Ready capacity drops; traffic may shift to healthy replicas or the entire service may go down.

The backoff duration does not reflect business severity. One crashing replica while five others remain healthy is very different from all three replicas of a single-region service crashing simultaneously.

## 2. Assessing Impact and Classifying the Incident

Do not use restart count or the number of CrashLoopBackOff pods alone to set SEV. Impact level must be based on **customer and service signals**, following the organization's SEV/SLO matrix.

### Seven Initial Questions

1. Which services and flows are affected: login, checkout, search, reporting, or background workers?
2. How many replicas are desired, and how many are **Ready**? Are failing pods concentrated in one version, zone, or node?
3. How have HTTP/gRPC error rates, timeouts, p95/p99 latency, and successful request counts changed?
4. Are workers/queues experiencing lag, retries, dead-lettering, or incomplete jobs?
5. Are there signs of duplicate processing, data divergence, ambiguous payments, or security risk?
6. When did the incident start, and does it coincide with a release, ConfigMap/Secret change, resource limit change, probe change, node change, or dependency outage?
7. Do surviving replicas have sufficient capacity and margin if traffic continues to grow?

| Scenario | Potential Impact | Priority Direction |
| --- | --- | --- |
| 1/10 replicas restarting, service stable, no verified user impact. | May be an error to monitor, not necessarily a major incident. | Collect evidence, compare replicas, check blast-radius expansion risk. |
| Single-replica service, process dies before becoming Ready. | Complete loss of serving capability. | Declare incident per policy and establish a coordination channel. |
| All pods of the new release crash; some old-release pods remain healthy. | Potential capacity loss or errors on new traffic slice. | Consider preserving stable version, controlled pause/rollback. |
| Restart storm accompanied by memory pressure and HPA continuously scaling out. | May amplify dependency overload and node pressure. | Check memory, quotas, and load before scaling further. |
| Worker crashes after DB write but before ack. | Risk of duplicate data even if API appears healthy. | Prioritize idempotency verification, engage Data/Business Owner. |

**Application incidents are not measured solely by HTTP 5xx.** In a payment system, a single duplicate data write can be far more severe than many failed requests that can be safely retried.

## 3. Map of Possible Causes

~~~mermaid
flowchart TD
    A["Process dying or restarting continuously"] --> B{"Did it actually start and then exit?"}
    B -- "No" --> C["Image, command, mount, config, permission, scheduling"]
    B -- "Yes" --> D["Last State + previous logs + events"]
    D --> E{"Prominent signal"}
    E -- "Stack trace, abort, segfault" --> F["Code, runtime, native library"]
    E -- "OOM, signal kill" --> G["Memory limit, node pressure, signal source"]
    E -- "Probe failures" --> H["Startup/liveness, latency, health endpoint"]
    E -- "Connection/config error" --> I["DB, DNS, TLS, secret, schema, filesystem"]
    E -- "Unclear" --> J["Host/runtime logs, recent change, correlation"]
    C --> K["TL synthesizes hypotheses and counter-evidence"]
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L["IC coordinates mitigation with authority, guardrails, checkpoint"]
    L --> M["Verify process + service + business behavior"]
~~~

### Application/Runtime Causes

Unhandled exceptions at startup, panics, import errors, assertions, native library segmentation faults, the process explicitly calling exit on invalid configuration, or faulty shutdown handlers upon receiving termination signals.

### Configuration and Deployment Causes

Wrong image entrypoint; missing libraries, files, execute permissions, or wrong working directory; missing env/secrets; incorrect volume mounts; incompatible new config; feature flags enabling buggy code paths; migrations altering schema or message formats.

### Resource Causes

Memory limit set too low, traffic spikes or heap leaks, excessive concurrency, CPU throttling causing probe timeouts, file descriptor or thread exhaustion, ephemeral storage exhaustion, node memory pressure, or eviction. **Not all resource pressure is OOM.**

### Dependency and Platform Causes

DB/queue/cache/DNS/identity provider failures causing fail-fast behavior; connection storms when all pods start together; probes confusing a "slow dependency" with a "process that must be killed"; external interference from rollouts, node drains, administrative commands, or restart policies.

## 4. Organizing Response in the First Few Minutes

For service-impacting incidents, the **Incident Commander (IC)** must maintain the shared objective and decision cadence. The Technical Lead (TL) synthesizes technical findings; investigation tracks must have clear owners so responders do not simultaneously delete pods or alter configuration.

| Role | Responsibilities |
| --- | --- |
| **IC** | Declare incident/SEV, impact, objective, role assignment, checkpoints, escalations, status, and coordinated comms. |
| **TL** | Gather facts from tracks, test hypotheses, select options, stop conditions, and recovery DoD. |
| **App Lead** | Previous logs, stack traces, code paths, release/feature/config diffs, rollback compatibility. |
| **Platform/SRE Lead** | Pod state, events, probes, node/cgroup resources, rollouts, ready capacity. |
| **Dependency/Data Owner** | DB/queue health, schema, transaction data, retries, correctness, and risk authority. |
| **Operator** | Preflight, readback, authorized production changes, recording change IDs and outcomes. |
| **Communications Lead** | Status updates for Support/customers/leadership, update cadence, approved messaging. |
| **Scribe/Task Tracker** | Timeline, decision log, evidence links, owners, blockers, approvals, checkpoints. |

In a small team, operational roles can be combined, but **independent approval authority must never be self-merged** when policy requires separation. Whenever data or security risks are suspected, engage the proper specialists and escalation paths.

### Illustrative First-10-Minutes Framework

| Relative Time | Required Actions | Outputs |
| --- | --- | --- |
| T+0–3 | Verify errors, ready capacity, and scope; declare incident per policy. | IC, provisional SEV, metric sources. |
| T+3–6 | Assign App/Platform/Dependency tracks to gather evidence in parallel. | Owners, questions, links, checkpoint. |
| T+6–10 | Correlate Last State, previous logs, events, and recent changes. | Sourced hypotheses, risks, mitigation options. |
| T+10 onward | Seek approver, run preflight, and execute within authority if a safe action exists. | Decision log, guardrails, monitoring, and Comms. |

Timings are illustrative; high-SEV incidents may require a faster cadence, while complex data changes require dedicated safety gates. Do not treat T+10 as "permission to push a change regardless of evidence."

## 5. Principles of Evidence Collection Before Intervention

Crash loops produce many short-lived process runs. Restarting or deleting pods prematurely can wipe out previous-run crash logs, Last State details, or error states needed for reproduction. **Prioritize snapshotting volatile information first.**

1. **Impact:** service, region, version, ready/desired replicas, error rate, and start time.
2. **Termination:** State, Last State, reason, exitCode, startedAt, finishedAt, restartCount.
3. **Previous logs:** fatal exceptions, stack traces, config/dependency errors right before exit.
4. **Orchestrator/events:** liveness failures, OOM, BackOff, evicted, failed mount, scheduler/node events.
5. **Resource/telemetry:** memory peak, heap/RSS, CPU throttling, disk pressure, connection pools, queue lag.
6. **Change timeline:** image digest/revision, ConfigMap/Secret, probes, resource limits, migrations, feature flags.
7. **User signals:** synthetic transactions, tickets, and authorized transaction state checks.

Do not copy credentials, session cookies, payment data, tokens, or core dump contents into broadly accessible incident channels. Use links to access-controlled logging sources and timestamped summaries.

## 6. Observing Crash Loops in Kubernetes

The commands below are **read-only query examples** in an environment where context and permissions are confirmed; substitute the exact placeholders. Do not treat them as a complete production runbook.

### 6.1. Confirm Context, Workloads, and Replicas

~~~bash
kubectl config current-context
kubectl get deployments -n <namespace>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
kubectl get replicasets -n <namespace>
~~~

Check ready/desired counts, version labels, nodes, zones, and which container is failing. A Deployment showing three desired replicas does not automatically mean all three are serving traffic.

### 6.2. Inspect Previous Termination and Events

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Pay attention to current State, Last State, exit code, reason, timestamps, restartCount, and Ready/ContainersReady conditions. In a multi-container pod, only a sidecar might be failing; specify the exact container.

### 6.3. Read Current and Previous Container Logs

~~~bash
# Current logs.
kubectl logs <pod-name> -n <namespace> -c <container-name> \
  --timestamps --tail=200

# Previous container logs when still retained.
kubectl logs <pod-name> -n <namespace> -c <container-name> \
  --previous --timestamps --tail=200
~~~

**--previous** often surfaces the fatal log right before the process died; however, it is not always available due to log rotation, pod replacement, or lack of a prior instance. In that case, use central logging, tracing, or authorized runtime logs.

### 6.4. Correlate Rollouts and Resources

~~~bash
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>
kubectl top pods -n <namespace>
kubectl get hpa -n <namespace>
~~~

Metrics Server may not be deployed or may only show current samples, missing the memory spike right when the process died. A low snapshot **does not disprove OOM** if Last State records OOMKilled; historical telemetry and node/cgroup signals are required.

### 6.5. Single-Pod Report Template

~~~text
02:11 ICT | Namespace: payments | Deployment: checkout-api | r42
Impact: 2/3 r42 replicas Not Ready, checkout 5xx at 18%.
Pod A: restartCount=7, Last State reason=OOMKilled, exitCode=137.
Pod B: restartCount=5, Last State reason=Error, exitCode=1.
Evidence: pod describe [link], previous logs [link], memory graph [link].
Unknown: whether both pods share the same failure mechanism.
Owner: App TL analyzing logs; Platform checking limits/pressure.
Checkpoint: 02:20 ICT. No production changes yet.
~~~

**Do not force two different exit reasons into the same root cause** without correlating telemetry and code paths.

## 7. Exit Codes and Signals: Clues Only

| Code or Reason | Common Interpretation | Next Checks |
| --- | --- | --- |
| **0** | Process exited normally by convention. | Is the workload a Job or long-running service? Did it intentionally exit early? |
| **1** | General program error. | Previous logs, stack trace, config/startup. |
| **2** | Often CLI/argument usage error depending on program. | Stderr and entrypoint documentation. |
| **126/127** | Often command not executable / command not found via shell. | Path, executable permissions, image. |
| **134** | Commonly suggests SIGABRT per 128+signal convention. | Native assertions, runtime logs, authorized core dump. |
| **137** | Commonly corresponds to SIGKILL (128+9), **not exclusively OOM**. | OOMKilled reason, cgroup, node, kill source, memory trend. |
| **139** | Commonly corresponds to SIGSEGV (128+11). | Native extensions, ABI, core dump, library versions. |
| **143** | Commonly corresponds to SIGTERM (128+15). | Shutdown/rollout, liveness failure, grace period. |
| **OOMKilled** | Runtime recorded container termination by OOM killer. | Limits, peak memory, working set, node pressure, load. |
| **Error/Completed** | Runtime termination state representation. | Must read exit code and logs; do not conclude from the name alone. |

These codes are **common conventions** and can vary by runtime or application exit logic. Conclusions require combining **exit/termination reason + logs + events + metrics + change timeline**.

### Why Exit 137 Does Not Guarantee a "Memory Leak"

137 typically indicates SIGKILL; OOM is a common cause when the reason is OOMKilled, but you still must prove **why memory was exceeded**. It could be a traffic spike, a large batch, cache warmup, an under-provisioned limit, node pressure, or a leak. Calling it a leak requires RSS/heap trend data, profiling, or controlled reproduction.

## 8. Startup, Liveness, and Readiness Probes

| Probe | Purpose | When Failing |
| --- | --- | --- |
| **Startup** | Determines whether the app has passed startup initialization before further checks. | Consecutive failures past threshold can restart the container; liveness/readiness stay inactive until startup passes. |
| **Liveness** | Determines whether the container must be restarted to recover. | Kubelet may restart the container after configured failures. |
| **Readiness** | Determines whether the pod is safe to receive traffic. | Typically removes the endpoint from traffic routing, **does not directly restart**. |

### Common Anti-Pattern

A health endpoint tightly coupled to the database is used as **liveness**. When the DB slows down temporarily, all app instances fail liveness and restart simultaneously; each startup opens new connections, overloading the DB further. Where appropriate, critical dependencies belong in **readiness** rather than liveness, while liveness reflects the process's ability to remain alive/healthy.

### Illustrative Configuration — Do Not Copy Blindly

~~~yaml
containers:
  - name: checkout-api
    image: registry.example/checkout:r42
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
~~~

The startup window in this example is roughly based on **24 checks × 5 seconds** per configuration; actual elapsed time also depends on timeouts and probe scheduling. Thresholds must be chosen from cold-start distributions, hang risks, and SLO targets. Never disable liveness indefinitely just to turn dashboards green.

### Steps to Determine Whether Probes Are Causing Restarts

1. Do events show **Unhealthy / Liveness probe failed / Killing** near the termination timestamp?
2. Did the process log a fatal exception before being killed, or only startup logs followed by SIGTERM?
3. Are actual startup time, warmup, and GC pauses longer than the probe window?
4. Are CPU throttling, thread starvation, or blocking dependencies causing the health endpoint to time out?
5. Is `startupProbe` properly configured for slow-starting applications?
6. If a change is needed, are canary scope, approval, readback, guardrails, and a re-evaluation checkpoint in place?

## 9. OOM and Resource Pressure

OOM can occur when an app hits its cgroup memory limit or when a node runs out of memory. Kubernetes `OOMKilled` is a reliable signal to inspect resources, but **it does not by itself distinguish a low limit, a spike, cache warmup, or a leak**.

### Evidence Bundle

- Memory requests/limits, peak/working-set memory, heap/native memory, and RSS.
- Node pressure, evictions, and cgroup kill records if system access permits.
- Request rate, payload size, batch size, connection pools, and concurrency.
- Restart cadence: OOM immediately at startup or after a certain volume of requests?
- Version changes, cache configuration, or limit changes; differences between failing and healthy pods.

| Possibility | Manifestation | Action to Evaluate |
| --- | --- | --- |
| Memory limit lower than startup requires. | Crashes right during warmup; old version also near limit. | Memory profiling, node capacity, adjust limits per policy. |
| Cumulative memory leak. | RSS/heap grows steadily without returning to baseline. | Isolate code path, safe rollback, profile and fix. |
| Burst/concurrency. | OOM coincides with traffic spikes or large batches. | Rate limiting, backpressure, controlled concurrency/batch reduction. |
| Node pressure. | Multiple workloads on the same node are affected. | Platform evaluates capacity/scheduling, not just container limits. |
| Connection/cache storm. | Many replicas starting together spike memory/DB load. | Pace startup/retries, pools, and rollout rate. |

**Increasing memory limits or scaling replicas is not a default cure.** It can mask a bug briefly, overload nodes, or amplify database pressure. Real capacity and blast radius must be understood before approval.

## 10. Dependency Failures and Restart Storms

An app may follow a startup sequence: load config → connect to DB → warm cache → open HTTP server. If DB/DNS/Secrets fail, the app might exit with code 1 immediately at startup. Meanwhile, the restart mechanism retries shortly after, and multiple replicas opening connections together cause a **thundering herd**.

### Three Cases to Distinguish

1. **Dependency genuinely degraded:** DB/queue/cache/DNS/TLS is unresponsive, and its own dashboards show errors.
2. **App misconfigured:** wrong endpoint, credentials, certificate, network policy, or secret/version.
3. **App intolerant of brief faults:** startup fails fast on transient timeouts due to missing bounded retries, backoff, or graceful degradation.

### Mitigation Directions

- Verify dependency health and recovery headroom; do not just restart the app.
- Throttle concurrency, request/connection retries, and rollouts per runbook.
- Consider degraded/read-only mode when **pre-designed and authorized**.
- Explicitly document business impact, especially for non-idempotent retries.
- Post-incident, add exponential backoff + jitter, deadlines, circuit breakers, readiness separation, and observability.

**Never blindly increase retries or replay payment queues indefinitely.** Each attempt may trigger side effects; the Data/Payments Owner must confirm idempotency and safety criteria.

## 11. Crashes After a Release or Configuration Change

Errors appearing right after a release are an important temporal correlation, but **correlation does not prove root cause**.

| Change Group | Possible Symptoms | Checks |
| --- | --- | --- |
| Image/runtime/library | Entrypoint errors, native segfaults, missing libraries. | Digest/revision, startup logs, runtime/ABI. |
| ConfigMap/Secret/env | Missing keys, invalid credentials, mount permission errors. | Revision, scope, access permissions, events. |
| Probes | Liveness restarts during warmup or overload. | Events and startup/health endpoint durations. |
| Resource requests/limits | OOM, throttling, eviction. | Limit diffs, node quotas, traffic baseline. |
| Feature flags | New code path crashes when enabled. | Flag/cohort correlation and authorized kill switch. |
| Schema/message migration | Startup failure or data-incompatible rollback. | DBA compatibility, event formats, side effects. |
| Network/dependency | Connection refused, DNS/TLS, identity provider errors. | Connectivity path, dependency logs, change timeline. |

### Checks Before Proposing a Rollback

- Compare new vs. old version pods in the same region and under comparable load.
- Verify whether migrations or data written by the **new version** cannot be understood by the old version.
- Check counter-evidence: are old pods also failing? Did a dependency change independently?
- Consider feature flags, keeping healthy replicas, or isolating scope before rolling back if lower risk.
- Record approvals and who holds authority to accept data risk.
- Do not let two groups simultaneously roll back and shift traffic without an integrated plan.

## 12. Investigating systemd-Managed Processes

Not all services run on Kubernetes. On VMs or bare metal, systemd has its own restart and rate-limiting mechanisms. The observation commands below must be run on the exact host with authorized permissions per policy.

~~~bash
systemctl status <service-name> --no-pager
systemctl show <service-name> -p Restart -p NRestarts \
  -p ExecMainCode -p ExecMainStatus -p ActiveState -p SubState
journalctl -u <service-name> --since "2026-12-01 02:00:00" \
  --until "2026-12-01 03:00:00" --no-pager
~~~

Inspect restart count/policy, exit status or signal, journal entries prior to crash, `StartLimitBurst`/`StartLimitIntervalSec`, systemd dependencies, permissions, working directory, and host resources. If authorized to inspect coredumps, store them in a secured location because memory dumps can contain tokens, personal data, or secrets.

Systemd restarts and Kubernetes CrashLoopBackOff are different mechanisms, yet the general workflow remains **impact → termination mechanism → evidence → authorized option → user verification**.

## 13. Triage Decision Tree

~~~mermaid
flowchart TD
    A["Restart/crash alert"] --> B["Assess user impact and Ready capacity"]
    B --> C{"Did container run and then exit?"}
    C -- "No" --> D["Image/config/mount/permission/events"]
    C -- "Yes" --> E["Last State, previous logs, events"]
    E --> F{"Primary signal"}
    F -- "OOM / memory" --> G["Limits, peak, node pressure"]
    F -- "Probe" --> H["Startup, liveness, readiness, load"]
    F -- "Exception/config" --> I["Code, secret, schema, dependency"]
    F -- "Signal/unclear" --> J["Supervisor, rollout, host, runtime"]
    D --> K["Compare revisions, hypotheses, blast radius"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L{"Authorized and safe mitigation available?"}
    L -- "No" --> M["Escalate blocker, gather more evidence"]
    L -- "Yes" --> N["Approval, preflight, canary/guardrails, Operator"]
    N --> O["Measure restarts, Ready, errors, business success"]
    O --> P{"Recovery criteria met?"}
    P -- "No" --> K
    P -- "Yes" --> Q["IC updates status, Comms, postmortem"]
~~~

**What is the termination mechanism?** Did the process exit itself, get killed, or never start? **Which hypothesis has evidence?** Do logs, events, and changes align? **Is there a way to reduce impact before knowing root cause while preserving authority and safety?** These three questions keep triage focused and prevent random restarting.

## 14. Evidence-Based Mitigation Instead of Reflexive Restarts

| Possible Cause | Option to Evaluate | Conditions and Risks |
| --- | --- | --- |
| New release crashes; old version stays healthy. | Pause rollout expansion; keep stable replicas, evaluate rollback/canary. | Schema/data compatibility, load capacity, approval. |
| Wrong config/secret. | Restore valid configuration via controlled change. | Secret permissions, rotation timing, log sensitivity. |
| OOM from burst or low limit. | Reduce concurrency/batch size, rate limit, evaluate resource limits. | Node quota, memory peak, dependency impact; do not raise infinitely. |
| Liveness killing slow-starting app. | Evaluate `startupProbe` or realistic thresholds. | Do not lose hung-process detection; preserve readiness. |
| Dependency down. | Restore dependency, bound retries, throttle connections, authorized degraded mode. | Avoid connection storms, request/transaction idempotency. |
| Native segfault. | Isolate problematic image/library, roll back if safe. | Runtime/ABI, data written by new version, coredump security. |
| Worker crashes after partial operation. | Limit work intake, check idempotency and checkpoints before retrying. | Risk of duplicate/corrupt data; requires Data/Business Owner. |
| Node-specific pressure. | Platform checks node health and reschedule/capacity strategy. | Avoid shifting load into a zone with no headroom. |
| Insufficient evidence. | Gather more facts, keep scope stable, execute pre-authorized step if applicable. | Do not restart/delete/scale en masse to test luck. |

An option may **mitigate** user impact without fixing root cause. For instance, shedding traffic helps healthy replicas serve better while the startup bug remains. The IC must record temporary status and assign an owner for continued investigation.

### Four Questions Before Accepting a Mitigation

1. **By what mechanism does it reduce user impact?** Is there supporting data?
2. **What are the blast radius and data risks?** Can it be rolled back or fallen back?
3. **Who holds approval and execution authority?** Is an independent reviewer required?
4. **When and by which metrics will it be verified?** What triggers stopping expansion?

## 15. Approval and Change Execution During an Incident

Actions such as pausing a rollout, rolling back, modifying memory limits, changing probes, scaling replicas, or toggling feature flags **can all alter production**. Follow the emergency change policy or pre-authorized runbook; do not assume high SEV grants automatic authority.

### Minimum Preflight

- **Context:** exact cluster, namespace, environment, region, deployment, image version, and target.
- **Rationale:** which incident, what impact reduction goal, which evidence links.
- **Scope:** how many replicas, customers, traffic paths, and related dependencies.
- **Data safety:** schema, message format, sessions, transactions, jobs, and rollback feasibility.
- **Authority:** IC coordinating, TL assessing technically, authorized approver, Operator executing.
- **Guardrails:** stop signals, blast-radius limits, fallback, and before-and-after observation.
- **Checkpoint:** who reports results, timestamp, recovery criteria, and Comms schedule.

### Readback Example

~~~text
IC: Goal is to reduce checkout errors without increasing duplicate transactions.
TL: I propose pausing r42 expansion and evaluating disabling flag F in region A.
DBA: Insufficient evidence to confirm r41 rollback is safe with schema v3.
IC: Logging rollback blocker; seeking authorized mitigation option.
Approver: CH-052 approved solely for flag F in region A.
Operator: I verified context and target as region-a/flag F;
          no changes to region-b; will halt expansion if transaction errors rise.
Scribe: Recorded approval, scope, operator, and checkpoint at 02:35 ICT.
~~~

### Examples of State-Mutating Commands — DO NOT Run Blindly from the Lesson

~~~bash
# These are examples of production CHANGES, not safe read-only observations.
kubectl rollout pause deployment/<deployment-name> -n <namespace>
kubectl rollout undo deployment/<deployment-name> -n <namespace>
kubectl scale deployment/<deployment-name> --replicas=<number> -n <namespace>
~~~

**Pausing does not fix already-crashed pods; scaling does not cure OOM; rolling back is not automatically safe if schema changed.** These commands may only be used within process with clear scope, approver, operator, backup plan, and checkpoints.

### When the Approver Is Unresponsive

Record the blocker, escalate to the backup approver per escalation policy, and evaluate **pre-authorized** actions if conditions fit. Never treat "sent a message," "nobody objected," or "IC agreed" as independent approval when policy requires one.

## 16. Verifying Recovery: Pod Running Is Not Recovery

After a change, a pod may become Running and Ready while business flows still fail. Evaluate **four layers**:

1. **Process/container:** restarts stop climbing abnormally, no new exit loops, runtime stable over an appropriate observation window.
2. **Orchestration/capacity:** Ready replicas meet demand, versions and rollout match target, workloads are not continually replaced due to faults, nodes and dependencies retain headroom.
3. **Service telemetry:** error rates, p95/p99 latency, throughput, saturation, latency, and dependency metrics align with SLO/baseline.
4. **User/business:** synthetic login/checkout, transaction success, queue lag, backlog, pending transaction states, Support tickets.

| Signal | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Container Running | The process is running at the moment of inspection. | It will stay alive or handle traffic successfully. |
| Pod Ready | Readiness passes at the time observed. | All transactions and customers have recovered. |
| RestartCount flat for a few minutes | No new restarts recorded in a short window. | It will not recur during cache warmup or traffic peak. |
| Error rate drops | One symptom has partially improved. | Queues/background processing and older data are accurate. |
| Synthetic checkout passes | A specific test path completed. | All pre-incident transactions are reconciled. |
| Rollback tool reports success | The deployment action finished. | The bug is resolved or data is compatible. |

**Observation windows** must match application characteristics: traffic waves, cache warmup, batches/cron jobs, GC, autoscaling, and SLOs. No single 5-minute or 30-minute rule fits every system.

### Illustrative Incident States

- **Investigating:** gathering facts and options.
- **Mitigating:** applying or testing an impact-reduction measure.
- **Monitoring:** symptoms improved, verifying and watching for recurrence risk.
- **Recovered/Resolved:** per organizational definition, after sufficient evidence and backlog items have owners.

An ambiguous transaction must not be dropped from records merely because the app started running again. The IC/Service Owner must document the handling plan and post-incident owner.

## 17. Communicating During an Ongoing Restart Storm

Users do not need every pod name; they need to know **which service is affected, current handling status, and the next update time**. The Communications Lead obtains facts from the TL/Service Owner, cross-checks with the IC, and follows the approval process.

### Initial Notification Template

~~~text
[INC-052] 02:15 ICT — Investigating
We are observing that some checkout transactions are failing to complete
in region A. The response team is verifying scope and evaluating safe
mitigation options.
We do not yet have a confirmed root cause or reliable recovery ETA.
Next update: 02:30 ICT, or earlier if significant changes occur.
~~~

### Post-Mitigation Before Verification Completes

~~~text
[INC-052] 02:30 ICT — Recovering
A mitigation measure has been deployed within a controlled scope.
Error rates have improved, while the team continues verifying checkout
functionality and earlier transactions with uncertain status.
We have not yet confirmed full recovery across all transactions.
Next update: 02:45 ICT.
~~~

### Technical/Support Channel Update Template

~~~text
02:32 ICT | checkout-api r42 continuously restarting in region-a.
Verified: ready replicas dropped and 5xx rose in the same window.
Evaluating: OOM and startup cache; root cause not yet concluded.
Change/mitigation: [ID, status, scope, owner] under current approval.
Do not instruct customers to retry payments until Payments checks
whether transactions were already recorded.
IC A | TL B | Comms F | checkpoint: 02:40 ICT.
~~~

**The next update time is not a recovery ETA.** Never announce that a fault is due to code, DB, or the presence/absence of a leak solely because one group floated a hypothesis. When personal/financial data is involved, coordinate with Security/Privacy/Legal/Payments per authority.

## 18. End-to-End Scenario: Checkout Enters CrashLoopBackOff After Release

*Hypothetical learning scenario. Metrics, times, and changes are not a production runbook.*

### Context

An e-commerce system runs three `checkout-api` replicas in `region-a`. At **02:02 ICT**, release `r42` enables new promotion cache warmup code. At **02:07**, two `r42` pods begin restarting consecutively and 5xx rises from **0.2% to 21%**. One `r41` replica remains Ready. Support receives reports of incomplete transactions; there is no evidence confirming data loss or duplicate writes yet.

IC A declares a provisional SEV-2 incident per hypothetical policy. App TL B, Platform Lead C, DBA D, Operator E, Comms F, and Payments Owner G take assigned tracks.

### Parallel Investigation and Evidence

| Track | Question | Initial Evidence | Unknowns |
| --- | --- | --- | --- |
| **App** | At which phase is the process dying? | Previous logs show crashes during promotion cache warmup. | Code bug or input/data scale? |
| **Platform** | Was it OOM or probe kill? | One pod `OOMKilled`/137; memory hit limit before exit. | Startup spike, low limit, or leak? |
| **DB/Cache** | Are dependencies, schema, and rollback safe? | DB relatively healthy; cache misses rose after rollout. | Is `r41` compatible with new data? |
| **Payments/Support** | Which transactions failed; what is true payment state? | Checkout errors rose; some transactions need reconciliation. | Have any duplicates occurred? |

### Coordination Timeline

| Time ICT | Event | Decision/Control |
| --- | --- | --- |
| **02:08** | IC opens incident, defines impact and roles. | Goal: cut errors without corrupting data; shared channel. |
| **02:11** | App pulls previous logs; Platform pulls Last State/events. | Do not delete pods or restart en masse. |
| **02:15** | TL sees `r42` cache warmup is heavier; memory spike correlates. | Log sourced hypothesis; do not conclude root cause yet. |
| **02:18** | DBA warns rollback may be schema-incompatible; Payments fears retry duplicates. | Keep blocker; no unconditional rollback/replay. |
| **02:21** | TL proposes disabling warmup flag limited to `region-a`. | Decision brief, options, guardrails, approval. |
| **02:24** | Approver authorizes flag change only in region A; Operator readback. | Do not alter DB or region B. |
| **02:27** | Operator executes per ticket and monitors. | No concurrent scale/traffic switch to avoid noise. |
| **02:33** | Pods stabilize, 5xx drops to 0.9%, backlog remains high. | Conditional Monitoring; do not declare resolved yet. |
| **02:45** | Synthetic checkout passes; Payments checks transaction success. | Business verification; backlog tickets assigned owners. |
| **03:05** | No abnormal restarts observed over traffic window. | IC evaluates status against DoD and policy. |

### If New Evidence Contradicts the Hypothesis

Suppose the old version also begins OOMing as traffic rises. The team must reopen hypotheses: cache might not be the sole cause; node pressure or large workload inputs may be affecting both versions. The IC/TL must not treat disabling the flag as "proving root cause" simply because metrics improved.

### What Must Be Verified Before Closing

- Ready capacity and restart rates remain stable under real traffic.
- No ongoing connection storms or cache warmup overloading dependencies.
- Transaction success and latency meet acceptable SLO levels.
- Pending or duplicate-risk transactions have an owner and reconciliation schedule.
- Documentation and follow-up tasks suffice to prevent reintroducing the buggy code right after the incident.

## 19. Scenario 2: Liveness Probe Restarts a Slow-Starting App

A reporting service needs **90 seconds of cold start** to load data. After deploy, the liveness probe begins too early and repeatedly times out; the container is restarted before startup finishes.

**Signals:** Events show `Liveness probe failed` and `Killing`, logs stop after warmup messages with no fatal exception, and Ready is never reached.

Handling approach:
1. Compare process start timestamps against probe failure timestamps.
2. Check endpoint latency, CPU throttling, GC pauses, and dependency blocking.
3. Evaluate a `startupProbe` or liveness thresholds grounded in cold-start distribution.
4. Keep readiness in its proper role so unready pods receive no traffic.
5. Test configuration in a limited scope under approval, observing both cold start and peak load.
6. Ensure liveness still catches genuinely hung processes rather than disabling it permanently.

Properly tuned probes eliminate false restarts, but **do not replace startup optimization** if the app genuinely cannot serve within acceptable thresholds.

## 20. Scenario 3: Dependency Outage Causes Connection Storm

The DB temporarily runs out of connections. The API is coded to **exit immediately when the first connection fails**. Dozens of replicas restart simultaneously, each opening multiple connections, slowing DB recovery.

| Evidence | Possible Meaning | Needs Clarification |
| --- | --- | --- |
| Previous logs record connection timeout. | Startup failed at the dependency step. | Is DB down or is app endpoint/config wrong? |
| Connection count spikes with restart cadence. | Restart storm may be amplifying load. | Pool size, backoff, jitter, concurrency. |
| Node pressure is unremarkable. | No sign yet of node-level kill. | Still check probes/OOM/signals to rule out. |
| Old app version had gentler retries. | New startup behavior may worsen the situation. | Compatibility, rollout history, load-shedding options. |

Mitigation prioritizes verifying DB health, throttling connections/retries via authorized controls, preserving healthy replicas, and preventing side effects. Post-incident improvements cover bounded retries, jitter, readiness separation, circuit breakers, and dependency failure testing.

## 21. Scenario 4: Worker Restart Causes Duplicate Data Processing

A worker receives a message, writes a transaction, and then crashes **before ack**. The queue redelivers the message; a new worker reruns the write logic, potentially creating duplicate records or transactions.

Here, **process crash is not the only risk**. You must:
1. Determine message acknowledgement semantics and idempotency keys.
2. Collect worker logs, queue offsets, and transaction state with proper authorization.
3. Avoid infinite retries/replays before understanding side effects.
4. Engage the Data/Payments Owner and risk approver if needed.
5. When throttling/pausing consumption, assess backlog, SLA, and safe resumption.
6. Verify business correctness, not merely that workers stopped crashing.

In event-driven systems, **zero restart count does not prove zero duplicates**; conversely, even a single crash can leave state requiring reconciliation.

## 22. Illustrative Incident Record and Decision Log

~~~yaml
# Illustrative example, NOT a production configuration.
incident_id: "INC-2026-052"
service: "checkout-api"
chapter: "Application Incidents"
severity: "Provisional SEV-2 per policy"
state: "mitigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T02:08:00+07:00"
incident_commander: "A"
technical_lead: "B"
platform_lead: "C"
operator: "E"
communications_lead: "F"
business_verifier: "G"
impact:
  - "Checkout 5xx rose to 21% in region A"
  - "Some transactions require reconciliation"
confirmed:
  - "2 r42 pods Not Ready, restartCount increasing"
  - "One pod Last State OOMKilled, exitCode=137"
hypotheses:
  - "r42 cache warmup increases memory peak; unverified"
  - "Memory limit/config changed; not yet ruled out"
unknown:
  - "Root cause"
  - "Final state of older transactions"
actions:
  - "B: previous logs and release diff, checkpoint 02:20"
  - "C: memory, limits, node pressure, checkpoint 02:20"
  - "G: transaction success/backlog, checkpoint 02:40"
decision:
  id: "DEC-07"
  proposal: "Disable warmup flag in region-a only"
  approval: "PENDING per emergency change policy"
  guardrails:
    - "Do not replay queue or change region-b"
    - "Halt expansion if transaction errors rise"
next_checkpoint: "2026-12-01T02:25:00+07:00"
next_stakeholder_update: "2026-12-01T02:30:00+07:00"
evidence:
  - "previous logs / pod events / memory dashboard [restricted links]"
~~~

**`approval: PENDING` means a change requiring approval is not yet permitted to execute.** Once approved, record a new event with approver, scope, timestamp, Operator, and result; do not rewrite history to make it look pre-approved.

### Timeline Separating Observations, Inferences, and Decisions

| Time ICT | Type | Record | Owner/Source |
| --- | --- | --- | --- |
| 02:07 | Observation | 5xx rose, 2/3 replicas Not Ready. | Dashboard, Platform. |
| 02:10 | Evidence | Pod OOMKilled; memory leak not yet proven. | Pod status, metrics. |
| 02:15 | Hypothesis | Cache warmup may be causing a peak. | App logs, traces. |
| 02:21 | Proposal | Disable flag F scoped to region A. | TL, approval pending. |
| 02:24 | Valid Decision | Approver authorizes CH-052 for specific scope. | Change ticket. |
| 02:27 | Execution | Operator runs within scope, records readback. | Change log. |
| 02:33 | Interim Result | 5xx dropped, backlog not yet cleared. | Metrics and Payments. |
| 03:05 | Verification | Restarts stable and new transactions meet DoD. | TL/Service Owner. |

## 23. Field Practice Checklist

### Detection and Triage

- [ ] Distinguished CrashLoopBackOff from Pending/ImagePullBackOff and normal Job Completed.
- [ ] Assigned IC, TL, owners, and concrete checkpoints.
- [ ] Recorded Ready/desired replicas, region/version scope, and user impact.
- [ ] Recorded error onset time and timeline of recent changes.
- [ ] Assessed data, queue, retry, and Security risks, not only HTTP.
- [ ] Avoided deleting/restarting all pods before collecting evidence.

### Investigation

- [ ] Saved current/Last State, restart count, reason, exit code, timestamps.
- [ ] Read previous logs if retained, events, and runtime/supervisor logs.
- [ ] Checked liveness/readiness/startup probes and their impact.
- [ ] Correlated memory limits, peaks, CPU, node pressure, and dependency health.
- [ ] Compared failing revisions/pods/nodes against healthy ones.
- [ ] Documented hypotheses with sources, owners, counter-evidence, and checkpoints.
- [ ] Prevented exposure of credentials, personal data, or sensitive memory contents.

### Mitigation

- [ ] Stated objective, blast radius, risks, fallback, and stop conditions.
- [ ] Evaluated rollback compatibility for schemas and messages where relevant.
- [ ] Obtained authorized approver sign-off or verified a pre-approved runbook truly applies.
- [ ] Operator read back exact cluster, namespace, version, resource, and scope.
- [ ] Ensured no conflicting concurrent changes on the same dependency.
- [ ] Established before-and-after metrics, checkpoints, and Comms ownership.

### Recovery and Handoff

- [ ] Restarts remained stable over a traffic-appropriate window.
- [ ] Ready capacity, latency/errors, dependencies, and saturation met required levels.
- [ ] Synthetic/real user journeys, transaction success, queue lag, or worker DoD verified.
- [ ] Backlog items have clear owners, deadlines, and communication plans.
- [ ] Incident not closed merely because rollout tool reported success.
- [ ] Timeline, decision log, and postmortem have sufficient facts.

## 24. Common Pitfalls

| Pitfall | Consequence | Better Practice |
| --- | --- | --- |
| Treating CrashLoopBackOff as root cause. | Fixing the wrong layer of the problem. | Inspect Last State, previous logs, events, metrics. |
| Immediately deleting/restarting pods to test. | Loses evidence, repeats load, obscures attribution. | Snapshot first and act via an approved plan. |
| Assuming exit 137 always means memory leak. | Pointless memory bumps, misses node/signal causes. | Check OOMKilled and peak/heap trends. |
| Scaling when a dependency is bottlenecked. | Worsens connection storms. | Verify dependencies and bound retries/concurrency. |
| Disabling liveness permanently to clear alerts. | Loses detection of hung processes. | Configure startup/liveness/readiness appropriately. |
| Blindly rolling back after release. | May break new schema/data compatibility. | Verify compatibility and approval authority. |
| Skipping previous logs. | Loses the stack trace from when the process died. | Retrieve prior run logs / central logging. |
| Confusing Not Ready with a crash. | Unnecessary restarts. | Separate probe state from process termination. |
| IC self-approving every change. | Exceeds authority and weakens controls. | Separate coordination, technical review, approval, execution. |
| Marking resolved because pods are Running. | Customers and queues are still failing. | Verify both business journeys and capacity. |
| Comms announcing root cause from a hypothesis. | Misleads stakeholders. | Separate facts from hypotheses and get message approval. |
| Blaming developers over a fatal log line. | Fails to fix systemic conditions. | Postmortem on guardrails, rollouts, tests, runbooks. |

## 25. Exercises and Drills

### Exercise A — Crash or Not Ready?

A pod is Running with `restartCount=0`, yet readiness fails; the Service sends it no traffic. Should this be called CrashLoopBackOff? Name three checks to run.

*Hint:* No. Inspect the readiness endpoint, dependencies and latency, events/Conditions, and capacity of remaining replicas. Do not restart en masse without cause.

### Exercise B — Exit 137 and OOM

A pod shows reason `OOMKilled` and `exitCode` 137 as traffic climbs. Pre-release heap was already near limit, and nodes have low headroom. Formulate hypotheses for burst, limit, leak, or node pressure, along with the evidence to gather.

*Hint:* Memory peak/history, heap/RSS, traffic/payloads, requests/limits, node events, and version differences. Do not treat raising the limit as the conclusion.

### Exercise C — Misconfigured Probe

An app requires 100 seconds for cold start; liveness starts too early and restarts it before startup finishes. Propose a solution and the risks to monitor.

*Hint:* `startupProbe` or liveness thresholds grounded in cold-start distribution, keeping readiness accurate, checking CPU/dependencies and hung processes, and limited-scope rollout.

### Exercise D — DB Outage and Connection Storm

The database goes down for two minutes; every app fails fast and restarts together. As IC and TL, how do you assign teams and avoid amplifying load?

*Hint:* Gather dependency health, logs, and connection counts; bound retries/concurrency within authority, do not blindly add replicas; Comms reports sourced impact.

### Exercise E — Incompatible Rollback

Release `r42` crashes, but a migration already wrote v3 event schemas that `r41` may not parse. The IC wants an immediate rollback. What should the App TL say and propose?

*Hint:* State the blocker with concrete evidence, verification conditions, and narrower mitigations like a feature flag; DBA/Data Owner assesses and the authorized approver decides.

### Exercise F — Worker Crash and Duplicate Transactions

A worker commits a transaction and crashes before ack. The queue redelivers the message. Should you replay the entire backlog quickly?

*Hint:* Not yet. Verify idempotency keys, transaction status, acknowledgement semantics, Data Owner sign-off, and approval; verify business correctness before retrying.

### Exercise G — systemd Restart Loop

systemd reports `failed` then `restarting`, and the journal logs exit 1 after loading new config. List five facts to collect before altering the configuration.

*Hint:* Status/NRestarts/ExecMainStatus, journal, config revision, permissions/mounts, dependencies, user impact, timeline, and change authority.

### Exercise H — 30-Minute Game Day

Assign roles: IC, App TL, Platform/SRE, DBA, Operator, Comms, Scribe, and Payments Owner. Facilitator injects sequentially:

1. Minute 0: checkout 5xx increases, restarts increase.
2. Minute 4: two `r42` pods enter CrashLoopBackOff; `r41` remains Ready.
3. Minute 7: previous logs fail during cache warmup.
4. Minute 10: one pod is `OOMKilled`, another exits 1.
5. Minute 13: DBA warns rollback carries schema risk.
6. Minute 16: TL proposes disabling the flag, but approver has not responded.
7. Minute 19: Operator notices context targets the wrong region.
8. Minute 22: limited-scope approval arrives; team simulates the change.
9. Minute 25: 5xx drops, but backlog and pending transactions remain high.
10. Minute 30: IC finalizes status, backlog owners, Comms schedule, and postmortem actions.

Observers evaluate: distinguishing symptoms from root cause; capturing evidence before changes; owners for every workstream; approval and target readback; avoiding conflicting changes; business monitoring; truthful updates; runbook actions with owners and deadlines.

## 26. Preventing Recurrence

### Application and Resilience

- Design startup with clear errors and safe logging that never leaks secrets.
- Use bounded retries, backoff/jitter, deadlines, and circuit breakers for dependencies.
- Separate startup, readiness, and liveness by purpose; do not use liveness to mirror every downstream failure.
- Implement graceful shutdown for requests and workers, ensuring proper ack/idempotency semantics.
- Bound concurrency, batch sizes, caches, pools, and resources based on real profiles.

### Deployment and Configuration

- Use canary/rolling rollouts with Ready and user-success criteria, halting when guardrails trip.
- Test cold starts, probes, OOM peaks, and slow-dependency scenarios.
- Maintain backwards/forwards compatibility for DB schemas and messages during rollbacks.
- Validate images, env vars, Secret/ConfigMap keys, mount permissions, and endpoints pre-release.
- Pre-test narrow-scope mitigations with rollback plans and owners.

### Observability and Alerting

| Signal | Used to Detect | Notes |
| --- | --- | --- |
| Restart count/rate | Abnormal restart cycles. | Segment by container, version, rollout time. |
| Ready/desired replicas | Traffic-serving capacity loss. | Do not equate Deployment desired with usable capacity. |
| OOMKilled/memory peak | Resource limits, pressure. | Requires historical data prior to process death. |
| Liveness/readiness events | Bad probes or unready apps. | The two probe types have different consequences. |
| HTTP/gRPC errors, p95/p99 | User-facing symptoms. | Read alongside traffic, region, version. |
| Queue lag/retry/dead-letter | Asynchronous job impact. | Measure data correctness, not just throughput. |
| Deployment/config timeline | Correlating incidents with changes. | Correlation alone does not prove root cause. |
| Synthetic transactions/business success | True recovery verification. | Use authorized, safe test data. |

A good alert includes an owner, contact route, service/version/region, metric source, and read-only triage hints, rather than simply paging "container restarting" without context.

## 27. Blameless Postmortems and Runbook Improvements

A strong postmortem asks **why a fault escalated into a restart storm, why impact mitigation took time, and which tools or processes need improvement**, rather than stopping at a single line of crashing code.

### Postmortem Questions

1. Which signal proved the termination mechanism: exception, OOM, probe, signal, or dependency?
2. Why did staging, canary, or cold-start tests miss this scenario?
3. Were Ready capacity and user impact measured early, or only restartCount?
4. Did automatic restarts overload dependencies further or cause data side effects?
5. Were requests/limits and probes chosen from measured data or legacy assumptions?
6. Did any action wipe previous logs or coredumps before investigation?
7. Did approval or access blockers delay mitigation?
8. Was rollback checked for schema/event compatibility?
9. Were Comms and resolved status based on real business flows and sourced data?
10. Were the incident record and handoff clear enough for the next shift to understand active changes?

### Sample Improvement Actions

| Finding | Action | Verification |
| --- | --- | --- |
| Previous logs lost when pod replaced. | Log-capture runbook and authorized central logging. | Game day retrieves fatal message from prior crash loop. |
| Startup probe too short. | Test cold-start distribution and tune probe. | Drill slow warmup and truly hung process. |
| OOM during traffic bursts. | Memory profiling, concurrency/batch bounds. | Load test measuring peaks and node pressure. |
| Fail-fast startup creates DB connection storm. | Bounded retries, jitter, and connection caps. | Chaos test DB timeouts in an authorized environment. |
| Rollback incompatible with schema. | Compatibility gate before emergency rollback. | Game day where old version fails to parse new messages. |
| Operator nearly ran against wrong context. | Context preflight, readback, and scope checks. | Drill prevents execution against wrong target. |
| Worker processed duplicate transactions. | Idempotency/ack tests and business reconciliation. | Crash injection before/after ack point. |
| HTTP green while backlog remained high. | Business recovery DoD and Payments owner. | Game day with healthy API but queued backlog. |

Every action needs an **owner, deadline, completion criteria, and retest**. A blameless postmortem does not erase accountability; it shifts focus from personal judgment to system design, runbooks, permissions, and controls that help the next responder make safer decisions.

## Key Takeaways

**CrashLoopBackOff or continuous process restarts are symptoms, not root causes, and do not by themselves indicate user impact.** Start with **ready capacity, service errors, and business journeys**; collect **Last State, exit codes, previous logs, events, metrics, and change timelines** before intervening. Distinguish exceptions, OOM, probes, dependencies, configuration, and orchestration behavior. Never assume exit 137 is definitely a memory leak or that pod Running means recovered. The IC holds the objective and decision cadence; TL/SMEs provide evidence and options; authorized approvers decide; Operators execute with guardrails; Comms reports verified facts. Close the response loop with **process stability, sufficient capacity, recovered SLOs, accurate transactions, and owned backlog**, then learn from systemic causes through a blameless postmortem.
