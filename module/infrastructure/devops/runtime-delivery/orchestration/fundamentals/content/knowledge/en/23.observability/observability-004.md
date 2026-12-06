# Observing Scheduling Latency, Startup Duration, and Restart Counts

A successfully created Pod does not mean the application is ready to serve. A Pod may wait for the scheduler to pick a node, wait for an autoscaler to provision a new node, wait for image pulls, mount volumes, run init containers, or complete application initialization. Once running, containers can also restart repeatedly due to process errors, memory exhaustion, or misconfigured health checks.

To diagnose accurately, track three distinct timing and status groups separately:

- **Scheduling latency:** from when the Pod is recorded by the API server until the scheduler assigns it to a node.
- **Startup duration:** from when the Pod is created or scheduled until containers and the application reach a ready state.
- **Restart count:** the number of times a container within the same Pod has restarted, along with reasons and timestamps.

These milestones separate capacity/scheduler issues from image, storage, init container, application configuration, or runtime errors. Looking only at high-level states like `Pending`, `Running`, or `Ready` causes teams to troubleshoot the wrong layer and miss the root cause.

## 1. Pod Lifecycle and Key Milestones to Measure

A Pod passes through several steps before serving traffic. Steps may overlap or vary in fine-grained order depending on the workload, but the sequence below provides a structured way to organize observation:

~~~mermaid
flowchart TD
    A[Pod object created] --> B[Admission and API persistence]
    B --> C[Scheduler searches for suitable node]
    C -->|No suitable node yet| D[Pending / FailedScheduling]
    D --> E[Adjust capacity or constraints]
    E --> C
    C --> F[PodScheduled and bound to node]
    F --> G[Volume attach/mount, sandbox, and network]
    G --> H[Image pull and container preparation]
    H --> I[Run init containers]
    I --> J[Start application containers]
    J --> K[Startup/readiness probes]
    K -->|Not ready yet| K
    K -->|Ready achieved| L[Service can route traffic]
    J --> M[Container exits or fails]
    M --> N[Restart per restartPolicy or Job controller]
    N --> J
~~~

Key milestones in Pod status:

| Milestone | Data source | Meaning |
| --- | --- | --- |
| Pod creation | `.metadata.creationTimestamp` | API server has persisted the Pod object |
| Pod scheduled | Condition `PodScheduled=True`, `lastTransitionTime` | Scheduler assigned the Pod to a node |
| Node assignment | `.spec.nodeName` | Selected node |
| Pod start time | `.status.startTime` | Pod lifecycle start milestone in status |
| Container started | `.status.containerStatuses[].state.running.startedAt` | Current container started running |
| Container restart | `.status.containerStatuses[].restartCount` | Number of times the container has restarted in this Pod |
| Last termination | `.status.containerStatuses[].lastState.terminated` | Outcome of the most recent termination |
| Containers ready | Condition `ContainersReady=True` | Required containers are Ready |
| Pod ready | Condition `Ready=True`, `lastTransitionTime` | Pod meets Ready criteria, including readiness gates if configured |

Init containers have their own status in `.status.initContainerStatuses[]`. Do not inspect only `containerStatuses` if the workload uses init containers or native init-style sidecars.

### 1.1. Distinguishing Pod Status from Container Status

Pod phase is typically `Pending`, `Running`, `Succeeded`, `Failed`, or `Unknown`. This is a coarse status that does not fully capture startup progress.

Examples:

- A `Pending` Pod may be waiting on the scheduler, PVC, image, or node; read conditions and Events.
- A `Running` Pod may still not be `Ready` because its readiness probe has not succeeded yet.
- A `Running` Pod may hold a container in `CrashLoopBackOff` waiting for its next restart attempt.
- A `Succeeded` Pod is usually the normal outcome of a completed Job.
- A `Failed` Pod may stem from container exit, eviction, or deadline; inspect reason and exit code.

`CrashLoopBackOff` is a waiting state with backoff following failed container exits, not the root cause. The root cause usually resides in logs, `lastState.terminated`, events, or node signals.

## 2. Defining Time Intervals

Consistent timing definitions make it possible to compare workloads and pinpoint which phase consumes the most time.

### 2.1. Scheduling Latency

For a single Pod:

~~~text
scheduling_latency =
    PodScheduled.lastTransitionTime - metadata.creationTimestamp
~~~

This interval includes time spent in the scheduler queue and time needed for a suitable node to become available. If Cluster Autoscaler has to provision a new node, instance launch and node registration time can be included in this window. Therefore, high scheduling latency alone does not prove the scheduler itself is slow.

To isolate the cause, also inspect:

- Pod creation timestamp and `FailedScheduling` events.
- When the autoscaler triggered scale-up.
- When the new node was created and transitioned to Ready.
- When the scheduler bound the Pod to the node.
- CPU/memory, taint, affinity, topology, and PVC constraints.

### 2.2. Startup Duration

There is no single startup definition that fits every system. Always specify which interval is being measured:

| Metric | Formula | Used to evaluate |
| --- | --- | --- |
| Pod scheduling latency | `PodScheduled time − Pod creation time` | Ability to find a suitable node |
| Pod-to-container-start | `Container startedAt − Pod creation time` | Time from Pod creation until container runs |
| Scheduled-to-container-start | `Container startedAt − PodScheduled time` | Post-bind steps: volume, sandbox, image, init |
| Pod readiness latency | `Ready condition time − Pod creation time` | Time until Pod can receive traffic |
| Scheduled-to-ready | `Ready condition time − PodScheduled time` | Preparation duration after scheduling |
| Application startup | Self-instrumented app milestone to serving requests | Internal process initialization time |

For multi-container Pods, specify which container serves as the reference milestone. If an application container only becomes ready after a sidecar proxy, Pod readiness may be governed by both.

`Ready=True` does not guarantee every business dependency is healthy. It reflects the readiness contract declared by the application. Design probes to reflect actual serving capability.

### 2.3. Restart Count and Restart Rate

`restartCount` is a counter of container restarts within the lifetime of a single Pod object. It is not the cumulative restart total across all Pods of a workload.

Example:

- A Pod has a container restart 5 times and is then deleted.
- The ReplicaSet creates a replacement Pod.
- The new Pod starts with `restartCount` at 0.

Reading only the current Pod's restart count can miss the history of prior Pods. To observe by Deployment or Job, link Pods via owner references to ReplicaSet/Job and store metrics, events, and logs centrally.

Restart rate is the number of restarts over a time window, typically queried with `increase()` on a kube-state-metrics counter. Track both absolute counts and per-Pod/replica rates to distinguish one repeatedly failing Pod from widespread failures across replicas.

## 3. Reading Pod Status Directly

### 3.1. Viewing Pods, Nodes, and Overall Status

~~~bash
kubectl get pods -n <namespace> -o wide
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
~~~

In the output, examine:

- `creationTimestamp` and `startTime`.
- `spec.nodeName`.
- Conditions: `PodScheduled`, `Initialized`, `ContainersReady`, `Ready`.
- `containerStatuses` and `initContainerStatuses`.
- `state`, `lastState`, `restartCount`, `ready`, `imageID`.
- Events at the bottom of `describe` output.

### 3.2. Extracting Milestones with JSON and jq

The example below prints Pod creation, scheduling, Ready timestamps, assigned node, and status/restarts for each application container:

~~~bash
kubectl get pod <pod-name> -n <namespace> -o json | jq -r '
  .metadata.creationTimestamp as $created |
  (.status.conditions[]? |
    select(.type == "PodScheduled" and .status == "True") |
    .lastTransitionTime) as $scheduled |
  (.status.conditions[]? |
    select(.type == "Ready" and .status == "True") |
    .lastTransitionTime) as $ready |
  "created=\($created)",
  "scheduled=\($scheduled // "not-scheduled")",
  "ready=\($ready // "not-ready")",
  "node=\(.spec.nodeName // "unassigned")",
  (.status.containerStatuses[]? |
    "container=\(.name) restarts=\(.restartCount) ready=\(.ready) state=\(.state) lastState=\(.lastState)")
'
~~~

This command requires `jq`; fields may be absent if the Pod has not reached the corresponding phase. For workloads with init containers, also inspect `.status.initContainerStatuses[]`.

### 3.3. Viewing Most Recent Termination State

~~~bash
kubectl get pod <pod-name> -n <namespace> -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" reason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" finished="}{.lastState.terminated.finishedAt}{"\n"}{end}'
~~~

Fields to inspect:

- `reason`: e.g., `OOMKilled`, `Error`, `Completed`.
- `exitCode`: process exit code.
- `finishedAt`: timestamp of the most recent container termination.
- `message`: additional information if provided by the runtime.
- `startedAt`: when the current container run started.

`lastState` stores only the most recent termination. To retain full history, continuously collect logs and events before old records are overwritten or the Pod is deleted.

## 4. Events Explain Why Pods Wait

Kubernetes Events typically provide helpful step-by-step clues:

| Common event/reason | Possible meaning |
| --- | --- |
| `FailedScheduling` | No suitable node: insufficient CPU/memory, taint, affinity, topology, or volume constraint |
| `Scheduled` | Pod has been assigned to a node |
| `FailedAttachVolume` / `FailedMount` | Volume failed to attach/mount or storage config is wrong |
| `Pulling` / `Pulled` | Pulling image or image pull succeeded |
| `Failed` / `ErrImagePull` / `ImagePullBackOff` | Unable to fetch image; registry/auth/tag/network issue |
| `Created` / `Started` | Container was created or started |
| `Unhealthy` | Startup/readiness/liveness probe failed |
| `BackOff` | Runtime is backing off before the next restart attempt |
| `Killing` | Kubelet requested container termination |
| `Evicted` | Pod was evicted, usually due to node pressure or policy |

Fetch Events by namespace:

~~~bash
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp

kubectl get events -n <namespace> \
  --field-selector involvedObject.name=<pod-name> \
  --sort-by=.metadata.creationTimestamp
~~~

Events have short retention and may be aggregated. They are not a long-term audit store. If investigations require looking back hours or days, forward Events to a centralized system using an event exporter or collector.

## 5. Observing Scheduling Latency

### 5.1. Common Causes

**Insufficient requested resources:** the scheduler evaluates requests, not just current CPU/memory usage. A node with low CPU usage whose allocatable capacity is exhausted by requests may still reject new Pods.

**Taints and tolerations:** a Pod lacking a matching toleration will not be placed on a tainted node.

**Node affinity/selector:** mismatched labels shrink the pool of eligible nodes.

**Pod affinity/anti-affinity:** co-location or anti-co-location constraints can leave zero suitable nodes.

**Topology spread:** distribution requirements across zones/hostnames can block scheduling in one failure domain despite spare cluster capacity elsewhere.

**PVC and volume topology:** unbound volumes, slow attachments, or zone-restricted availability.

**Quota/admission:** a Pod can be rejected before persistence; this does not generate scheduling latency because no Pod object exists. Distinguish object creation failures from Pending Pods after creation.

**Autoscaler:** a Pending Pod may trigger Cluster Autoscaler scale-up, but provisioning, booting, registering, and starting DaemonSets on a new node takes time.

### 5.2. Questions When a Pod Is Pending

1. Was the Pod object created, or was the request rejected by admission/quota?
2. Is `PodScheduled` `False` or missing?
3. Which resource/constraint does the `FailedScheduling` event cite?
4. Would any node qualify if a specific constraint were relaxed?
5. Does Cluster Autoscaler recognize the unschedulable Pod and have a matching node group?
6. Is the new node Ready, and have DaemonSets finished starting?
7. Is the PVC Bound and attachable to the selected node/zone?
8. Is the Pod blocked by namespace quota or policy?

### 5.3. Commands to Check Node Capacity and Scheduler Events

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl top nodes
kubectl get pvc -n <namespace>
kubectl describe pvc <pvc-name> -n <namespace>
~~~

`kubectl top` shows near-real-time usage, not the requests/allocatable accounting used by the scheduler. Read the Allocated resources section in `describe node` and compare requests against allocatable.

## 6. Observing Startup Duration

After a Pod is scheduled, several steps can still slow down startup.

### 6.1. Image Pull

Large images, distant registries, missing node caches, or rate limits can prolong the delay before the container starts. Watch `Pulling`, `Pulled`, `ErrImagePull`, and `ImagePullBackOff` events.

Checkpoints:

- Image size and layer count.
- Registry latency, throttling, and authentication.
- Whether the image tag exists and uses an immutable digest.
- Whether nodes hold cached layers.
- Whether `imagePullPolicy` matches the release strategy.

Avoid mutable tags in production when exact version reproducibility is required. Pinning digests confirms which exact image ran.

### 6.2. Volume Attach and Mount

Pods using PVCs may wait on CSI attach/mount, volume provisioning, or data sync. Inspect PVC/PV, StorageClass, CSI controller/node plugins, and `FailedMount`/`FailedAttachVolume` events.

For topology-aware volumes, the scheduler-selected node must match the volume's zone and location. Aggregate cluster capacity does not guarantee a volume can attach to every node.

### 6.3. Init Containers

Init containers run before application containers and execute sequentially. An init container waiting on migrations, data downloads, or dependencies extends Pod startup duration.

Track each init container's status, logs, and `restartCount`. If an init container fails, the application container has not started yet; lengthening application readiness delays will not fix the underlying cause.

### 6.4. Application Initialization

Once the container starts, the application may need to:

- Read configuration and Secrets.
- Initialize connection pools.
- Run migrations or schema checks.
- Warm caches/models/data.
- Register with service discovery.
- Start workers and open listening ports.

Instrument internal milestones such as `process_started`, `config_loaded`, `dependencies_connected`, `server_listening`, and `ready`. This separates slow container runtimes from slow application initialization.

### 6.5. Startup, Readiness, and Liveness Probes

| Probe | Question | On failure |
| --- | --- | --- |
| Startup | Has the application finished its startup phase? | Kubelet keeps waiting up to the configured limit; once exceeded, restarts the container |
| Readiness | Is the container ready to receive traffic? | Pod is marked not Ready and excluded from Service endpoints |
| Liveness | Does the process need a restart to recover? | Kubelet restarts the container |

A startup probe prevents slow-starting applications from being prematurely killed by liveness probes. Readiness should reflect core serving capability. Liveness should not depend on an external shared service if restarting the Pod cannot fix that dependency; if every Pod fails liveness simultaneously during a database outage, a restart storm can result.

Example configuration:

~~~yaml
containers:
  - name: api
    image: example/api:1.2.0
    startupProbe:
      httpGet:
        path: /startupz
        port: 8080
      periodSeconds: 5
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /readyz
        port: 8080
      periodSeconds: 5
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /livez
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
~~~

Values are examples. Choose `failureThreshold`, `periodSeconds`, `timeoutSeconds`, and `initialDelaySeconds` based on actual startup time, avoiding overly short settings that trigger restart loops or overly long settings that delay failure detection.

## 7. Observing Restart Counts and Causes

### 7.1. Common Causes

| Symptom | Possible cause | Evidence to inspect |
| --- | --- | --- |
| `OOMKilled` | Container exceeded memory limit or node lacked memory | `lastState.terminated`, memory working set, limit, and node memory pressure |
| Non-zero exit code | Application exited with an error | Current and previous logs, exit code, application metrics |
| `CrashLoopBackOff` | Container repeatedly exits, runtime applies backoff | Last termination reason, exit code, pre-restart logs, probe events |
| `Unhealthy` followed by restart | Liveness/startup probe failed | Probe path, timeout, threshold, app startup, and node latency |
| `Evicted` | Node pressure or eviction policy | Node conditions, ephemeral storage, memory/disk pressure, and events |
| `ImagePullBackOff` | Registry, credentials, tag, or network | Events, image reference, `imagePullSecret`, and registry status |
| `CreateContainerConfigError` | Invalid ConfigMap/Secret/env/volume reference | Pod events and spec references |
| Init container restart | Init script/dependency error or not ready yet | Init container logs/status and dependency events |

`CrashLoopBackOff` is a waiting reason, whereas `OOMKilled` is typically a termination reason. Both signals can appear on the same Pod with distinct meanings.

### 7.2. Viewing Logs from Previous Runs

~~~bash
kubectl logs <pod-name> -n <namespace> \
  -c <container-name> --previous

kubectl logs <pod-name> -n <namespace> \
  -c <container-name> --timestamps
~~~

The `--previous` flag retrieves logs from the prior container instance within the same Pod if still retained by the runtime. If the Pod has been deleted and recreated, those logs must be stored centrally to be retrieved.

### 7.3. Restart Count Does Not Replace Workload Status

A Pod with a high restart count that is currently Ready may reflect a recovered glitch or a brief recurring failure. A brand-new Pod with a restart count of 0 could still belong to a workload replacing Pods nonstop due to rollouts, evictions, or node failures.

Monitor simultaneously:

- Restart count per container.
- Pod creation rate and Pod deletion rate.
- ReplicaSet/Job owner.
- Ready/available replicas.
- Container waiting/terminated reasons.
- Node conditions and eviction events.

For Deployments, distinguish container restarts inside a Pod from the Deployment creating new Pods during rollouts or ReplicaSet replacements. For Jobs, distinguish restarts within the same Pod (`restartPolicy: OnFailure`) from new attempts where the Job controller spawns another Pod (`restartPolicy: Never`).

## 8. Collecting Metrics with kube-state-metrics and Prometheus

The Kubernetes API stores desired and observed state. kube-state-metrics converts numerous object/status fields into Prometheus metrics; Prometheus scrapes those metrics for queries, dashboards, and alerts.

Commonly useful metrics include:

| Metric | Purpose |
| --- | --- |
| `kube_pod_created` | Pod creation timestamp |
| `kube_pod_status_scheduled` | Whether the Pod has been scheduled |
| `kube_pod_status_scheduled_time` | Timestamp when the Pod was scheduled, if exposed by your version/config |
| `kube_pod_start_time` | Pod start timestamp from status |
| `kube_pod_status_ready` | Pod Ready condition |
| `kube_pod_container_status_restarts_total` | Container restart counter |
| `kube_pod_container_status_waiting_reason` | Reason a container is waiting |
| `kube_pod_container_status_last_terminated_reason` | Reason for the most recent termination |
| `kube_pod_container_status_last_terminated_timestamp` | Timestamp of the most recent termination, if exposed |

Metric names, labels, and stability status can change across kube-state-metrics versions. Inspect the `/metrics` endpoint and documentation for your running version before writing dashboards or alerts.

### 8.1. Computing Scheduling Latency from Timestamp Metrics

If kube-state-metrics exposes both `kube_pod_created` and `kube_pod_status_scheduled_time`, you can inspect the timestamp difference for Pods still being scraped:

~~~promql
kube_pod_status_scheduled_time
  - on (namespace, pod, uid)
    kube_pod_created
~~~

The result is seconds from Pod creation to scheduling. This measures Pods currently present in metrics; it does not automatically build historical histograms. To compute p50/p95 over time, record durations into a histogram via an event processor, telemetry collector, or appropriate instrumentation.

### 8.2. Finding Pods Unscheduled for Too Long

If `kube_pod_status_scheduled` is exposed with a `condition` label, you can filter unscheduled Pods. Exact selector syntax depends on version:

~~~promql
kube_pod_status_scheduled{condition="false"} == 1
~~~

To alert on Pod age, join with `kube_pod_created` on `namespace`, `pod`, and `uid`, then filter Pods older than your threshold. Do not apply the same threshold to every workload type; batch jobs, scale-from-zero workloads, and latency-sensitive services have different profiles.

### 8.3. Tracking Restarts Over a Time Window

~~~promql
sum by (namespace, pod, container) (
  increase(kube_pod_container_status_restarts_total[15m])
)
~~~

This query estimates restart increases over 15 minutes per container. You can aggregate by namespace or workload after joining owner labels from kube-state-metrics. If a Pod is replaced, the series tied to its old UID ends; keep sufficient history to observe both old and new Pods.

### 8.4. Finding Containers in CrashLoopBackOff

~~~promql
kube_pod_container_status_waiting_reason{
  reason="CrashLoopBackOff"
} == 1
~~~

This is a current-state signal. Combine with restart increases, last termination reason, Pod owner, and logs to scope the issue. Do not alert on a single isolated restart if the application has valid self-recovery behavior.

### 8.5. Using Histograms for Startup Duration

For accurate percentiles, record each Pod/workload startup as an observation:

~~~text
pod_scheduling_duration_seconds
pod_scheduled_to_container_start_seconds
pod_creation_to_ready_seconds
application_initialization_duration_seconds
~~~

These metrics can be emitted by a collector watching Pod conditions/statuses or by application instrumentation. Use histograms with bounded-cardinality labels such as `cluster`, `namespace`, `workload`, `container`, `node_pool`, and `result`. Do not add `pod_uid`, request ID, or timestamps to long-lived histogram labels, as every value creates a new time series.

Example p95 query from a histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, namespace, workload) (
    rate(pod_creation_to_ready_seconds_bucket[15m])
  )
)
~~~

Replace illustrative metric names with actual collector metrics. If the collector does not emit histograms, you cannot compute reliable p95 values from a point-in-time timestamp gauge alone.

## 9. Correlating Pods with Deployments, Nodes, and Releases

A Pod should not be analyzed in isolation when searching for workload-level root causes.

Link Pods with:

- Owner references: ReplicaSet, Deployment, StatefulSet, DaemonSet, or Job.
- Workload namespace, labels, and annotations.
- Node name, zone, node pool, and node conditions.
- Image name/digest, application version, and rollout revision.
- PVC/PV, StorageClass, and CSI events.
- HPA desired/current replicas and scaling timestamps.
- Cluster Autoscaler scale-up/scale-down events.
- Application logs, traces, and business metrics.

For instance, if all new Pods of a Deployment show high scheduled-to-container-start times on one node pool, focus on image pulls, CNI, CSI, or node initialization in that pool. If startup time rises only for one image version, inspect dependency, migration, or initialization changes in the application.

During rollouts, compare Pods of old and new revisions. Do not merge restart counts of old Pods into container restart counts of new Pods without preserving UID/owner mappings.

## 10. Dashboards and Alerting

A helpful dashboard should be structured in layers:

### 10.1. Workload Overview

- Desired, updated, ready, and available replicas.
- Counts of Pending, Running, Ready, and Failed Pods.
- Pod creation/deletion rate.
- Rollout duration and time to achieve available replicas.

### 10.2. Scheduling

- Scheduling latency p50/p95/p99 by workload.
- Unscheduled Pod count and age of Pending Pods.
- `FailedScheduling` events by reason.
- Node allocatable versus allocated requests.
- Node provisioning duration and node Ready time.
- PVC pending/attach/mount duration.

### 10.3. Startup

- Pod creation-to-container-start duration.
- Scheduled-to-container-start duration.
- Pod creation-to-Ready duration.
- Image pull duration and registry errors.
- Init container duration/failures.
- Application initialization duration.
- Startup/readiness probe failure counts.

### 10.4. Restarts

- Restart count and restart rate by container/workload.
- Pods in `CrashLoopBackOff`.
- `OOMKilled` and `Evicted` counts.
- Last termination reason and exit code.
- Pod replacement rate and ReplicaSet revision count.

### 10.5. Alerting

Example alert groups to consider:

| Alert | Suggested condition | Response |
| --- | --- | --- |
| Slow Pod scheduling | Critical Pod unscheduled beyond SLO time threshold | Check `FailedScheduling`, quotas, node pools, topology, and PVCs |
| Startup duration spike | p95 creation-to-Ready exceeds baseline/SLO over multiple windows | Compare image, init, probes, volumes, and nodes |
| Restart spike | Restart rate rises across multiple replicas or one container loops | Inspect logs, termination reason, OOM, and rollouts |
| Sustained CrashLoopBackOff | Waiting reason persists across multiple scrapes | Check previous logs, config, dependencies, and probes |
| Node pressure | Memory/Disk/PID pressure or rising evictions | Check node capacity, image filesystem, and workload requests |

Thresholds must be rooted in workload SLOs and baselines. Alerts should require a sustained duration to filter noise from a single slow Pod startup, without delaying detection excessively for critical workloads.

## 11. Symptom-Based Diagnosis

| Symptom | First suspect layer | Next evidence |
| --- | --- | --- |
| Pod Pending, no node assigned | Scheduler/capacity/constraints | `FailedScheduling`, requests, taints, affinity, quota |
| Pod Pending during CA scale-up | Node provisioning | Autoscaler events, cloud instance, node registration, DaemonSet |
| Pod scheduled but not started | Kubelet/runtime/storage/network/image | `FailedMount`, image pull, sandbox/CNI, node conditions |
| Init container running long | Init logic/dependency | Init logs, restart count, external service latency |
| Container starts fast, Ready is slow | App startup/probe/dependency | Startup milestones, readiness logs, dependency calls |
| Ready then repeatedly restarts | Runtime/application/probe | `lastState`, exit code, `OOMKilled`, liveness events |
| Low restart count, Pods replaced constantly | Controller/rollout/eviction | Owner references, ReplicaSet revision, deletion reason, node events |
| Multiple workloads starting slowly | Shared infrastructure | Registry, DNS, CNI, CSI, node pool, control plane |

### 11.1. Runbook for Pending Pods

1. Confirm the Pod object exists and record its creation timestamp.
2. Check the `PodScheduled` condition.
3. Read `FailedScheduling` events and identify the specific constraint.
4. Compare requests against node allocatable capacity, quotas, and topology.
5. Check autoscaler/node groups if nodes are lacking.
6. Check PVCs and volume topology.
7. After fixing the cause, verify the Pod schedules and re-measure latency.

### 11.2. Runbook for Slow Startup

1. Gather creation, scheduled, container started, and Ready timestamps.
2. Determine where the largest delay sits: pre-scheduling or post-scheduling.
3. Read events in chronological order.
4. Check image pulls, volume mounts, init containers, and CNI.
5. Inspect startup/readiness probe failures.
6. Cross-reference application initialization logs/traces.
7. Compare against Pods of the same workload on other nodes or image versions.

### 11.3. Runbook for Rising Restarts

1. Identify the container and Pod UID experiencing restarts.
2. Read `restartCount`, `lastState.terminated.reason`, exit code, and `finishedAt`.
3. Fetch logs using `kubectl logs --previous`.
4. Check for OOM, CPU throttling, node pressure, and evictions.
5. Inspect probe configurations and dependency latency.
6. Compare restart timestamps with rollouts/config changes.
7. Confirm restart rate drops after remediation and Pods stay Ready stably.

## 12. Common Pitfalls in Interpreting Metrics

- **Treating Pending as equivalent to a slow scheduler.** A Pod may be waiting on quota, PVCs, or new nodes; read events and conditions.
- **Using container start time as Pod Ready time.** The application still needs to initialize and pass readiness probes.
- **Treating Ready timestamp as guaranteed user reachability.** EndpointSlice and proxy/network propagation add their own latency.
- **Treating Running as Ready.** A Running Pod whose container is not yet ready still cannot receive Service traffic.
- **Treating CrashLoopBackOff as the root cause.** It is a backoff state; check termination reasons and logs for the underlying cause.
- **Treating restartCount as total workload history.** The counter belongs to one container in one Pod object; a new Pod resets to zero.
- **Confusing Pod replacement with container restarts.** Rollouts, evictions, and node failures create new Pods whose `restartCount` starts at 0.
- **Looking only at current logs.** Use `--previous` and centralized logging to recover logs from prior runs.
- **Relying on Events long after an incident.** Events have short retention; export them if longer history is needed.
- **Using `kubectl top` to conclude scheduler capacity remains.** The scheduler uses requests and allocatable capacity, not just current usage.
- **Computing historical percentiles from timestamp gauges.** For reliable p95/p99, record durations as histograms.
- **Adding Pod UID as a long-term metric label.** Cardinality grows rapidly; keep UIDs in logs/traces or event stores.
- **Alerting on every isolated restart.** Single restarts often self-heal; alert on rates, severity, and workload impact.
- **Liveness probes calling external dependencies.** A dependency outage can trigger simultaneous restarts across all Pods and amplify the incident.

## 13. Instrumentation and Observation Exercises

### Exercise 1: Measure Scheduling Latency

Create a Deployment in a lab namespace. Record `creationTimestamp`, `PodScheduled.lastTransitionTime`, and the assigned node. Then constrain CPU requests or add a taint in the test environment so the Pod has to wait.

Answer:

- How much did scheduling latency increase?
- Which event explains the wait time?
- Did Cluster Autoscaler participate?

### Exercise 2: Measure Startup Phases

Deploy images of varying sizes alongside an init container with a known runtime. Record Pod create, schedule, container start, and Ready timestamps. Compare Pods on nodes with cached images against fresh nodes.

Answer: Which phase contributes the most to startup duration?

### Exercise 3: Distinguish Restarts from Pod Replacement

Create a lab container that exits after a set delay with `restartPolicy: Always`. Observe `restartCount` and `lastState`. Then delete the Pod so the controller creates a new Pod, and compare UIDs and `restartCount`.

Answer: Why does the new Pod's restart count not reflect the old Pod's restarts?

### Exercise 4: Analyze OOMKilled and CrashLoopBackOff

In the lab namespace, configure a low memory limit on a test workload. Observe reason, exit code, restart count, and previous logs. Then adjust memory requests/limits or application memory usage and verify.

### Exercise 5: Build a Dashboard

Collect kube-state-metrics and build a dashboard covering scheduling, startup, readiness, restarts, and waiting reasons. Generate duration histograms from a collector or instrumentation to inspect p50/p95.

Answer: Which metrics are timestamp gauges, which are counters, and which require histograms?

## 14. Operational Checklist

- [ ] Are Pod creation timestamps and `PodScheduled` transition times collected?
- [ ] Is scheduling latency separated from node provisioning and post-bind startup steps?
- [ ] Are container `startedAt`, init containers, and Pod Ready times tracked?
- [ ] Does startup duration have clearly defined start and end points?
- [ ] Can Pod owner, node, zone, image digest, and rollout revision be correlated?
- [ ] Are Events exported before their retention expires?
- [ ] Are restart counts tracked alongside last termination reason, exit code, and previous logs?
- [ ] Are container restarts distinguished from Pod replacements/rollouts?
- [ ] Are metrics tracked for `OOMKilled`, `CrashLoopBackOff`, `Evicted`, and probe failures?
- [ ] Do kube-state-metrics queries match the installed exporter version?
- [ ] Are durations recorded as histograms when p50/p95/p99 percentiles are needed?
- [ ] Do metric labels maintain bounded cardinality?
- [ ] Are alerts tied to SLOs/baselines and protected against single-restart noise?
- [ ] Do liveness probes avoid depending on shared external dependencies that restarts cannot fix?
- [ ] Are dedicated runbooks available for Pending Pods, slow startups, and rising restarts?
- [ ] Have failure drills been run for scheduler capacity, image pulls, volume mounts, OOM, and probes?

Learners master this topic when they can read Pod conditions/status to compute scheduling latency, break down startup duration into investigable phases, and distinguish container restarts from controller-created Pod replacements. The goal is to use timestamps, Events, metrics, and logs to pinpoint the exact layer causing slowness or restarts, then verify remediation impact at workload and cluster levels.
