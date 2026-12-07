# Kubernetes Explorer and Troubleshooting Restarts, Pending, and OOMKilled

Kubernetes Explorer lets you start from an affected workload, locate the exact pod/container, and correlate its status with metrics, logs, traces, and Kubernetes events. Its value lies in tying those pieces of evidence together for the same object and timeframe.

Three common symptoms are container restarts, Pending pods, and containers terminating with `OOMKilled`. They belong to different state layers and can appear sequentially in a single incident. This lesson explains how to classify, investigate, and verify root causes before changing the system.

## 1. Start with Service Impact

Before filtering pod states, record the operational symptom you need to resolve:

- Ready replica count dropped.
- Deployment fails to finish rolling out.
- Request errors or latency increased.
- Jobs fail to run on schedule.
- Queue backlog grew.
- A group of nodes or a namespace is impacted.

A pod restarting once after several days and a pod restarting continuously over five minutes carry different urgency. A pod Pending briefly during scale-up differs from prolonged Pending starving serving capacity.

Record clearly:

| Info | Example |
|---|---|
| Cluster | learning-staging |
| Namespace | payments |
| Workload | checkout |
| Incident window | Before, during, and after rollout |
| Target container | Specific `app` or sidecar |
| Version/image | Version showing symptoms |
| Impact | Ready replicas dropped and latency rose |

Do not start by deleting pods just to turn status indicators green. A temporarily healthy replacement pod can erase evidence without fixing the cause.

## 2. Ensure Explorer Has the Right Data

Kubernetes Explorer displays resources and context collected by the system. Resource inventory, events, metrics, logs, and traces must each be verified separately.

In standard Agent deployments, check cluster name, Agent/Cluster Agent health, and Orchestrator Explorer settings. Operator fragment example:

```yaml
spec:
  global:
    clusterName: learning-staging
  features:
    orchestratorExplorer:
      enabled: true
```

With the Agent chart:

```yaml
datadog:
  clusterName: learning-staging
  orchestratorExplorer:
    enabled: true
```

Merge fragments into existing config; do not replace credentials or workload settings. Current docs note Explorer is enabled by default in many Operator/Helm setups, though verifying effective config remains essential. [Kubernetes Explorer](https://docs.datadoghq.com/containers/monitoring/kubernetes_explorer/).

### Events Require the Proper Collection Path

Operator fragment example:

```yaml
spec:
  features:
    eventCollection:
      collectKubernetesEvents: true
```

With the chart and Cluster Agent:

```yaml
datadog:
  collectEvents: true
clusterAgent:
  enabled: true
  rbac:
    create: true
```

Verify actual permissions according to how your platform manages RBAC. Do not place these keys into the wrong schema or deploy another Agent just to enable events. [Kubernetes event collection](https://docs.datadoghq.com/containers/kubernetes/configuration/#enable-kubernetes-event-collection).

If Explorer shows the pod yet its Logs tab is empty, log collection may be disabled or not collecting that source. That differs from the pod never having emitted logs.

## 3. Using Explorer to Narrow Scope

In Kubernetes Explorer:

1. Select the resource type to inspect, usually starting from Pods or workloads.
2. Filter by cluster and namespace.
3. Narrow by workload, labels, or live tags.
4. Group by node, workload, or version to spot common patterns.
5. Select the pod/container to investigate.
6. Correlate state with Events, Metrics, and Logs.

Explorer provides resource tables, a cluster map, and detail panels offering YAML, events, and linked telemetry when collected. [Explorer usage](https://docs.datadoghq.com/containers/monitoring/kubernetes_explorer/#usage).

Filter example using existing metadata:

```text
kube_cluster_name:learning-staging kube_namespace:payments
label#app:checkout
```

Do not assume every cluster uses the exact tags or labels in the example. Pick available facets and verify the result list.

### Grouping to Isolate Incident Scope

| Observed Pattern | Initial Hypothesis |
|---|---|
| Only new version fails | Rollout image/config change |
| Multiple workloads fail on one node | Node issue or shared resource contention |
| Only `app` container fails, proxy healthy | Focus on application |
| Only init container fails | Main application may never have started |
| Multiple pods Pending with same scheduling reason | Capacity limits or placement constraints |

This selects an investigation direction. Detailed evidence is still needed before concluding root cause.

## 4. Distinguish Pod Phase, Container State, and Reason

Do not read every word in a `Status` column as the same Kubernetes API field.

| Concept | Example | Meaning |
|---|---|---|
| Pod phase | Pending, Running, Succeeded, Failed | High-level pod lifecycle summary |
| Pod condition | PodScheduled, Ready | Specific condition status |
| Container state | Waiting, Running, Terminated | Current container state |
| Waiting reason | CrashLoopBackOff, ImagePullBackOff | Reason it is waiting |
| Termination reason | OOMKilled, Error, Completed | Reason the container terminated |
| Last state | Prior termination | Context before the container restarted |
| Restart count | Container restart tally | Historical count within observed lifecycle |

Kubernetes defines pod phase as a high-level summary, not complete state. `CrashLoopBackOff` or `Terminating` can appear in `kubectl`'s Status column without being a pod phase. [Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

### One Status Snapshot Can Carry Multiple Clues

Condensed example:

```yaml
status:
  phase: Running
  containerStatuses:
    - name: app
      ready: false
      restartCount: 5
      state:
        running:
          startedAt: "2026-11-29T02:16:00Z"
      lastState:
        terminated:
          reason: OOMKilled
          exitCode: 137
          finishedAt: "2026-11-29T02:15:55Z"
```

At this moment:

- The Pod phase is Running.
- Container `app` is running again.
- The container is not Ready yet.
- The prior run ended with reason `OOMKilled`.
- Restart count signals historical restarts worth investigating.

Do not filter exclusively for "container currently Terminated" and conclude no prior OOM occurred. The container may already have restarted and be running again.

## 5. Record Identity Before Opening Many Views

An identity set should include:

```text
cluster
namespace
pod name
pod UID
container name
container ID or lifecycle if available
node
owner workload
image/version
observation timestamp
```

Pod name is not always enough to link long-lived history. Controllers create new pods; a StatefulSet can reuse the same name across a different lifetime. UID distinguishes objects.

### Restart Differs from Pod Replacement

| Phenomenon | What Happens |
|---|---|
| Container restarts inside pod | Pod UID stays same; container gets a new lifecycle |
| Deployment creates replacement pod | New pod object/UID created |
| Rollout creates new ReplicaSet | Pod group and version change |
| Node lost and workload recreated | Check both node events and owner |

Restart count does not count every time a Deployment created a new pod. If an old pod was replaced, seeing `0` on the new pod does not mean the workload never failed.

Events, logs, and metrics each have their own retention/resolution. Gather early evidence while the object and prior run remain accessible.

## 6. A Unified Decision Tree

```mermaid
flowchart TD
    A[Workload unhealthy] --> B{Pod assigned to a node?}
    B -- No --> C[PodScheduled and FailedScheduling]
    B -- Yes --> D{Container started?}
    D -- No --> E[Image, volume, Secret, init container]
    D -- Yes --> F{Restarted or terminated?}
    F -- Yes --> G[Last state, reason, exit code, previous logs]
    F -- No --> H[Readiness, dependencies, and performance]
    G --> I{OOMKilled?}
    I -- Yes --> J[Memory usage/limit, runtime, and node]
    I -- No --> K[Application, probes, config, or node events]
```

This decision tree stops you from hunting application logs when the app container never started, or raising memory when the actual cause is a misconfigured liveness probe.

In Explorer, inspect the exact container. A multi-container pod may surface summary status from a different container than the app you are examining.

## 7. Restart Branch: Identify Which Container and When

Start with:

1. Container name.
2. Restart count and when it rose.
3. Current state and last state.
4. Termination reason, exit code, started/finished times.
5. Events in the same window.
6. Logs from current and previous runs.
7. Workload changes near the onset time.

### Causes to Separate

| Evidence | Investigation Path |
|---|---|
| Error, non-zero exit code | Application exited or startup failure |
| OOMKilled | Memory branch |
| Events mention liveness/startup probe failed | Health checks and startup duration |
| Completed then restarted | Entrypoint and workload restartPolicy |
| Multiple pods on same node disconnected | Node or runtime |
| Only new version fails | Image, dependencies, configuration |
| Init container looping | Preconditions before app runs |

`CrashLoopBackOff` describes the backoff mechanism when a container fails repeatedly. It is not a root-cause name. Trace back to the termination record and logs to learn why the container exited.

### Reading Restart Count Over Time

A count of `20` right now does not tell you all 20 happened in the last five minutes. Inspect the delta over a window while keeping matching identity.

Do not sum cumulative count samples of the same container over time and call the result "new restarts." Repeatedly observing a cumulative counter double-counts.

If a tool shows increments over a window, check how it handles resets, new pods, and missing data.

## 8. Previous Run Logs Matter More Than Current Logs

Commands below are examples for reading environments you are authorized to manage. Replace names with your identified pod/container.

```bash
kubectl logs checkout-example -n payments -c app --since=15m
kubectl logs checkout-example -n payments -c app --previous --timestamps=true
```

`--previous` requests logs from the container instance prior to restart, if still available. It is not an archive of every historical lifetime. [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/).

If the Pod has an init container, specify its exact name:

```bash
kubectl logs checkout-example -n payments -c init-config --timestamps=true
```

Kubernetes tracks init container statuses and log access separately. [Debug init containers](https://kubernetes.io/docs/tasks/debug/debug-application/debug-init-containers/).

### What to Look For

- Exceptions or config errors right before exit.
- Unreadable files/Secrets/dependencies.
- Wrong port, command, or arguments.
- Warm-up duration.
- Shutdown caused by signals or health checks.
- Actual build/version identifier.

Startup logs from the new run may simply show normal startup. They do not explain the previous crash.

Do not expect an OOM kill to always leave a final exception in logs. The process can be killed before flushing buffers.

## 9. Probes: Readiness Does Not Have the Same Impact as Liveness

| Probe | Question | When Failing per Config |
|---|---|---|
| Readiness | Ready to receive traffic? | Affects whether considered Ready |
| Liveness | Should container be restarted? | Can trigger a restart |
| Startup | Has startup completed? | Protects startup phase per config; can trigger restart on failure |

Kubernetes separates probe roles. When a startup probe is used, liveness/readiness wait for startup success per kubelet mechanics. [Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

For instance, an app takes roughly 70 seconds to warm up, yet liveness begins too early and keeps failing. Events may show the kubelet restarting the container before initialization finishes.

Before tuning probes, confirm:

- Endpoint and port are right.
- Timeout and failureThreshold match observed behavior.
- The probe does not depend on an external service that causes cascading restarts across many pods.
- CPU throttling or startup load is slowing responses.
- Readiness failures are not being mistaken for restart causes.

Do not disable all probes just to turn pods "green." Preserve health-checking intent and tune to real application behavior.

## 10. Pending Branch: First Check Whether Scheduled or Not

Pending covers both pre-scheduling time and post-scheduling container setup steps like pulling images. Do not conclude every Pending pod is short on CPU. [Pod API: phase](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/).

### Not Yet Assigned to a Node

Check `PodScheduled` condition, node assignment, and `FailedScheduling` events.

| Common Reason | What to Cross-Check |
|---|---|
| Insufficient cpu/memory | Requests, allocatable, and placed workloads |
| Node selector/affinity mismatch | Node labels and constraints |
| Untolerated taints | Taints and intended tolerations |
| Pod anti-affinity/topology constraints | Can placement constraints actually be satisfied? |
| Volume binding or topology | PVC, storage class, zone |
| Host port or other limits | Exact resource/constraint reported by scheduler |

Scheduler messages are more concrete evidence than seeing low cluster-wide average CPU. [Debug running pods: Pending example](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/).

### Assigned to Node Yet Container Has Not Started

Check waiting reasons and events:

- `ImagePullBackOff` or `ErrImagePull`.
- Prolonged `ContainerCreating`.
- Volume mount/attach.
- Missing Secret or ConfigMap key.
- Init container incomplete.
- Runtime/network setup errors.

In this sub-branch, adding nodes will not fix a misspelled image name or a missing Secret.

## 11. Requests and Usage Answer Different Questions in Scheduling

Suppose a node has 4 allocatable CPUs. Existing requests total 3.5 CPUs. A new pod requests 1 CPU, while current usage is only 0.8 CPU.

```text
By requests:
3.5 + 1 = 4.5 CPU > 4 allocatable CPU

By instantaneous usage:
only 0.8 CPU currently used
```

Currently idle CPU does not automatically fit the new pod against request constraints. Kubernetes evaluates requests when making placement decisions. [Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

This is an arithmetic illustration, not advice to lower requests down to a single-point usage reading.

### Choose Action Based on Evidence

- If requests far exceed measured needs, evaluate right-sizing.
- If the workload truly needs that capacity, check pool capacity/node pools.
- If constraints are wrong, fix them at the workload's management source.
- If volume topology mismatches, address storage/placement.
- If an autoscaler is not responding, inspect its events and limits.

Do not remove taints or affinity cluster-wide just to get one pod scheduled. Those constraints often protect real operational boundaries.

After changes, confirm the pod is scheduled, starts, and turns Ready—do not stop merely because `FailedScheduling` events stopped incrementing.

## 12. OOMKilled Branch: Read Termination Record and Memory Scope

Kubernetes can record `reason: OOMKilled` in current terminated state or `lastState.terminated` after a restart. Memory labs show containers killed and restarted, leaving current status back in `Running`. [Assign memory resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/).

Confirm:

1. Which container was terminated.
2. Termination timestamp.
3. Reason and exit code.
4. Effective memory limit at that time.
5. Memory usage prior to the event.
6. Node memory pressure/events.
7. Runtime behavior and application load.

Exit code 137 appears when a process receives SIGKILL, yet that code alone does not prove OOM. Use the reason and OS/Kubernetes evidence to corroborate.

### Non-Uniform Measurements

| Measurement | Purpose |
|---|---|
| Container memory usage | Accounting within container boundary |
| Working set/RSS | Memory perspectives per metric source |
| Heap used/max | Memory managed by the runtime |
| Native/direct buffers/threads | Allocations outside heap |
| Node available memory | Node-wide context |
| Memory events/termination | Proof an event occurred |

An unfull JVM heap can still coincide with container OOM if off-heap footprint or other accounting creates pressure. Available host RAM also does not override a container memory limit.

Do not treat a heap graph as representing all process/container memory.

## 13. Not Seeing a Memory Spike Does Not Rule Out OOM

Suppose a container has a 1 GiB limit. The last sample recorded 850 MiB, then the container was OOM killed and restarted. The next sample from the new process is only 250 MiB.

A spike could have occurred between sampling intervals or final samples never flushed before termination. Graphs do not have to visibly touch 1 GiB.

Cross-check:

- Termination timestamp.
- Metric interval/rollup.
- Old vs. new container lifetimes.
- Node OOM/events evidence.
- Logs/runtime metrics before termination.
- Changes in concurrency, payload, or batch size.

### Do Not Assume a Leak from One Event

Possible causes include:

- Actual memory leak.
- Large batch or payload.
- Higher concurrency.
- Cache/warm-up.
- Runtime heap and container limit lacking headroom.
- Growing native memory or buffers.
- Node pressure or shared contention.

Raising the limit can mitigate impact when appropriate, yet consider node capacity, requests, and total replicas. Re-measure not only restart counts, but footprint and service health.

## 14. OOMKilled Differs from Evicted

Kubelet can evict pods when a node faces memory, disk, or inode pressure. This is node-pressure eviction, distinct from a single container being OOM killed within its cgroup limit. [Node-pressure eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/).

| Symptom | Analysis Direction |
|---|---|
| Container last termination `OOMKilled` | Container/process, limit, and node OOM context |
| Pod reason `Evicted` with memory message | Node pressure and workload placement |
| `Evicted` with disk/inode pressure | Storage/node filesystem |
| Multiple workloads on same node affected | Node resources or node health |
| Only new app fails | App version/config/load |

These mechanisms can share context, yet must not be lumped into a single cause simply because both reduce ready replicas.

Do not conclude every `OOMKilled` is a heap leak, or every eviction can be fixed by raising container memory limits.

## 15. Use YAML History for Changes, Not as a Status Timeline

Explorer includes YAML definition history within supported features/versions. Docs describe seven days of history from Agent 7.44 with approximate change timestamps, excluding status-only updates from that definition history. [Explorer information panel](https://docs.datadoghq.com/containers/monitoring/kubernetes_explorer/#information-panel).

Therefore, use history to compare:

- Image or version.
- Requests/limits.
- Command/args.
- Environment references.
- Probe settings.
- Affinity, tolerations, volumes.
- Labels and annotations affecting instrumentation.

Do not use it as a full log of every restart or Ready transition. Events, metrics, and container status cover that.

If an app fails right after a rollout, time correlation is a starting point. Prove which change triggered the failure mode rather than assuming every incident near a deploy is caused by new code.

## 16. Additional Read Commands for Cluster Cross-Checking

Examples below use mock names to swap with your identified resources:

```bash
kubectl get pod checkout-example -n payments -o wide
kubectl describe pod checkout-example -n payments
kubectl get deployment checkout -n payments
kubectl get replicasets -n payments -l app=checkout
```

To read status fields instead of dumping full manifests:

```bash
kubectl get pod checkout-example -n payments -o jsonpath='{.metadata.uid}{"\n"}{.status.phase}{"\n"}{range .status.containerStatuses[*]}{.name}{"\t"}{.restartCount}{"\t"}{.state}{"\t"}{.lastState}{"\n"}{end}'
```

For events, narrow by object when you have the UID:

```bash
kubectl get events -n payments --field-selector involvedObject.uid="<POD_UID>" --sort-by=.metadata.creationTimestamp
```

Replace the UID placeholder with the real UID. Events can be grouped into repeated records with counts; event creation timestamp ordering does not replace reading timestamps and counts inside the event.

If node inspection is needed:

```bash
kubectl describe node "<NODE_NAME>"
```

Commands only show currently retained data. Do not assume historical events or logs persist forever after resources are deleted.

When sharing output, redact command arguments, literal environments, or sensitive details. A scheduling failure does not require sending pod credentials to support.

## 17. Metrics Help Track Trends, Yet Require Exact Semantics

Datadog Kubernetes State Metrics Core provides metrics for restarts, readiness, running/waiting/terminated states, and current state reasons. For example, `kubernetes_state.container.restarts` tracks container restarts; status-report metrics distinguish waiting and terminated. [Kubernetes State Metrics Core](https://docs.datadoghq.com/integrations/kubernetes_state_core/).

The kubelet integration also provides metrics such as `kubernetes.containers.restarts` and related state data. [Kubelet integration](https://docs.datadoghq.com/integrations/kubelet/).

### Choose Signals by Question

| Question | Suitable Signal |
|---|---|
| Did the container restart recently? | Count increase by identity/window |
| How many containers are currently waiting? | Scoped state metric |
| Is the workload short on Ready replicas? | Workload/pod readiness |
| Were there OOMs in a time range? | Termination history/events and retained data |
| Why is Pending prolonged? | Conditions, events, and scheduling context |
| Are users impacted? | Errors, latency, throughput, queues |

Do not substitute "currently terminated with reason OOMKilled" for "all OOMs that happened over the past hour." A container may have restarted and changed current-state metrics.

Do not enable multiple metric sources simultaneously and sum them if they measure the same restart count on the same container.

### Actionable Alerts

Monitor design needs scope, grouping, window, missing-data behavior, and impact threshold. One cluster-wide aggregate alert can hide a small workload crashing continuously.

Do not attach every pod UID to long-lived metrics when only workload trends are needed. Keep drill-down capability for investigation while managing cardinality purposefully.

## 18. Building a Timeline to Test Hypotheses

Illustrative hypothetical timeline:

| Time | Evidence |
|---|---|
| 02:00 | New Deployment version starts |
| 02:03 | App container starts |
| 02:04 | Memory climbs during first batch |
| 02:05 | Last termination records OOMKilled |
| 02:05–02:07 | Restart count rises, Ready replicas drop |
| 02:06 | Service errors/queue grow |
| 02:10 | Controlled canary config tested |
| After test | Compare memory, restarts, and impact |

Every row needs a source: YAML change, status, event, log, metric, or trace. Separate observations from inferences.

A strong hypothesis reads:

```text
Hypothesis:
The new version processes more concurrent batches,
pushing container footprint past current allocation limits.

Evidence needed:
- Change in concurrency or batch behavior.
- Memory growth correlating with load/batch.
- OOM termination in the same lifetime.
- Outcome of testing lower concurrency or adjusted allocation.
```

Do not put two rising graphs side by side and call it causation.

## 19. Case Study: Rollout Stalled by Two Different Failure Branches

Deployment `checkout` requires 6 replicas. After a rollout, the team sees 3 Ready, 2 Pending, and 1 container restarting continuously.

### Investigating Pending

Two pods lack nodes. Events report insufficient memory against requests. This is the scheduling branch; because the app has not started, absent application logs are expected.

The team checks requests and node pool capacity, while checking whether the rollout strategy created extra surge pods.

### Investigating Restarts

The pod ran on a node; `app` `lastState` records `OOMKilled`. Memory climbed before failure while processing batches; the sidecar shows no similar pattern.

This is a separate branch from Pending. Adding nodes may place the two Pending pods, yet does not prove it fixes the `app` container's memory behavior.

### Verification Plan

1. Preserve identity and timeline evidence.
2. Quantify service impact.
3. Address placement capacity with the platform owner.
4. Test tuning or fixing the memory-growth source on a canary.
5. Evaluate Ready count, restarts, memory, and service behavior.
6. Expand only after explaining both branches.

A "stalled" rollout state can be the sum of multiple causes, not a single bug affecting every pod.

## 20. Choosing Actions and Completion Criteria

| Corroborated Cause | Action to Consider | Verification Criterion |
|---|---|---|
| Wrong config/entrypoint | Fix config or artifact | Container runs and handles work |
| Misconfigured probe | Tune to real startup/behavior | No false restarts, accurate readiness |
| Insufficient placement space for requests | Right-size or add suitable capacity | Pod schedules and system stabilizes |
| Image/registry error | Fix image/pull configuration | Container starts with right image |
| Load memory exceeds boundary | Fix allocation/concurrency or limits | No OOM under representative load |
| Node pressure | Address pressure source and placement | Node/workloads recover |
| Dependency breaks startup | Fix dependency or startup logic | Startup and serving stabilize |

Actions must follow environment permissions and workflows. Especially for StatefulSets, jobs, or stateful data, deleting pods is not a substitute for lifecycle analysis.

After fixing, verify across a full cycle capable of reproducing the bug: warm-up, batch, peak, or rollout. One minute of `Running` does not prove an incident appearing after 30 minutes is solved.

## 21. Practice Exercise

You receive three pods from the same workload:

| Pod | Observation |
|---|---|
| A | Running, Ready false, restart count climbing |
| B | Pending, no node assigned |
| C | Running after restart, lastState OOMKilled |

Tasks:

1. Identify cluster, namespace, UID, container, and node/owner.
2. For A, gather `lastState`, events, and previous logs.
3. For B, read `PodScheduled` and scheduler messages.
4. For C, compare memory limit, usage, runtime, and node pressure.
5. Build a timeline within one unified time window.
6. State at least two hypotheses for each branch.
7. Identify missing data and how to verify it.
8. Select one canary action along with rollback criteria.
9. Define completion via workload health and service impact.

You do not need to trigger real OOMs or disrupt production to learn. Use sample states and isolated labs with clear boundaries.

A strong outcome is an evidence set connecting Kubernetes state to container lifecycles, resource boundaries, and application behavior. Each conclusion should clearly state what was observed, what was inferred, and which verification confirms the root cause.
