# Distinguishing Container Restarts From Pod Deletion or Controller Replacement

## 1. Why Must You Distinguish These Two Types of Changes?

In Kubernetes, operations engineers frequently see alerts like `RESTARTS=3`, `CrashLoopBackOff`, or an old Pod disappearing while a differently named Pod takes its place. From the application's perspective these look similar—the process had to start again—yet **their mechanics and diagnostics are completely different**:

- **Container restart:** the kubelet starts a *new container instance inside the same Pod object*. The Pod identity (`metadata.uid`) remains unchanged while the container ID changes; the `restartCount` counter usually increments.
- **Pod deletion and replacement:** the old Pod object enters termination and is deleted; a controller like a ReplicaSet creates a **new Pod object with a new UID** to keep satisfying desired replicas. The new Pod's restart counter does not carry over from the old Pod.
- **Deployment rollout:** updating `spec.template` causes the Deployment controller to create new ReplicaSets/Pods. This is **Pod replacement toward a new desired configuration**, even when triggered by `kubectl rollout restart`.

Distinguishing them properly answers two different questions: "**Why did the process inside this Pod have to restart?**" versus "**Why was this Pod terminated and replaced by another Pod?**"

This lesson belongs to the **Health and Lifecycle** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. This knowledge supports deploying, updating, monitoring, and troubleshooting Pods, Deployments, and Services on a cluster under desired state, while connecting to scheduling, networking, storage, RBAC, and autoscaling.

After this lesson, you will be able to:

1. Use Pod UID, Pod name, container ID, `restartCount`, Pod phase, conditions, and owner references to identify each event accurately.
2. Explain how `restartPolicy`, process errors, liveness/startup probes, and OOM trigger container restarts.
3. Explain how ReplicaSets replace Pods after deletions, node evictions, or Pod failures, and distinguish that from rolling updates and `rollout restart`.
4. Inspect Events, previous statuses, current/previous logs, and log retention limits with `kubectl`.
5. Reproduce both **same-Pod-UID restart** and **new-Pod-UID replacement** safely on a lab cluster.
6. Design monitoring that avoids lumping container restarts, Pod churn, and rollouts into one ambiguous "app restarts" metric.

> **Practice boundaries:** This lab intentionally triggers a probe failure and deletes a Deployment-managed Pod. Run only in a verified test namespace and context. Never execute these disruptive steps against production workloads.

## 2. Three-Layer Model: Deployment, Pod, and Container Instance

An application running via a Deployment spans three control layers:

```mermaid
flowchart TB
    D["Deployment: replicas=1, Pod template"] --> R["ReplicaSet: ensures 1 matching Pod"]
    R --> P1["Pod P1, UID=uid-p1"]
    P1 --> C1["Container instance C1"]
    P1 --> C2["Container instance C2 after restart"]
    R -. "Pod P1 deleted; ReplicaSet creates replacement" .-> P2["Pod P2, UID=uid-p2"]
    P2 --> C3["Container instance C3"]
```

Key relationships to keep in mind:

| Layer | Key Fields / Identifiers | Managed By | When Does It Change? |
| --- | --- | --- | --- |
| **Deployment** | `metadata.uid`, `metadata.generation`, `spec.replicas`, `spec.template` | Deployment controller | Desired config updates, scaling, rollouts |
| **ReplicaSet** | `metadata.uid`, `spec.replicas`, `ownerReferences` | Deployment/ReplicaSet controller | Created or adjusted to maintain Pods for a template revision |
| **Pod** | `metadata.name`, `metadata.uid`, `metadata.creationTimestamp`, `metadata.deletionTimestamp` | API server, controllers, and kubelet by role | When a Pod object is created, deleted, or marked terminating |
| **Container instance** | `status.containerStatuses[].containerID`, `restartCount`, `state`, `lastState` | Node kubelet / container runtime | When a container starts, exits, or is recreated by kubelet |
| **App inside container** | PID, exit code, health endpoints, logs | Application process | Startup, crash, deadlock, completion, or stop signal |

A Pod can host multiple containers. Each container tracks its own `restartCount` in `status.containerStatuses[]`; init containers and native sidecars track status in `status.initContainerStatuses[]`. Do not treat the sum of counters as a native Kubernetes "Pod restarts" metric.

### 2.1. UID Is the Reliable Key for Pod Identity

Pods have two easily confused identifiers:

- `metadata.name` is the display name in a namespace. Deployments/ReplicaSets usually append random suffixes; StatefulSets typically reuse stable ordinal names like `db-0` across replacements.
- `metadata.uid` uniquely identifies **one object creation**. When a Pod is deleted and recreated, a new UID is issued even if the name looks identical.

Consequently, dashboards aggregating solely by **Pod name** can miss StatefulSet replacements. When tracking lifecycle events, record **cluster + namespace + Pod UID + container name/container ID + timestamp**.

### 2.2. Illustrating One Application Across Three Moments

IDs below are **illustrative labels**, not values from a real cluster.

| Time | Pod Name | Pod UID | Container ID | Restart Count |
| --- | --- | --- | --- | ---: |
| T0: app runs initially | `web-abc` | `pod-uid-1` | `container-101` | 0 |
| T1: process crashes, kubelet restarts | `web-abc` | `pod-uid-1` | `container-102` | 1 |
| T2: old Pod deleted, ReplicaSet replaces it | `web-def` | `pod-uid-2` | `container-201` | 0 |

T0 → T1 is a **container restart in the same Pod**. T1 → T2 is a **Pod replacement**. A changed Pod name is not required for replacement; **UID change** is the decisive signal.

## 3. Pod Phase, Container States, and the STATUS Column Differ

A Pod's `status.phase` comes from values like `Pending`, `Running`, `Succeeded`, `Failed`, or `Unknown`. Yet the `STATUS` column printed by `kubectl get pods` is a synthesized summary of container state, waiting reasons, or termination reasons, and does not always equal `status.phase`.

| Observed Value | Information Layer | How to Read It |
| --- | --- | --- |
| `status.phase: Running` | Pod phase | Pod is bound to a node; at least one container is running, starting, or restarting depending on state |
| `state.waiting.reason: CrashLoopBackOff` | Container state/reason | Kubelet is delaying next restart due to repeated failures; **not a Pod phase** |
| `state.waiting.reason: ImagePullBackOff` | Container state/reason | Kubelet cannot pull the image; container may have **never started**, meaning restart count isn't rising |
| `state.terminated.reason: Error` | Container state/reason | A container run exited with failure |
| `lastState.terminated.reason: OOMKilled` | Previous container state | Previous container instance was killed due to OOM |
| `metadata.deletionTimestamp` populated | Pod metadata | Pod received a deletion request; `kubectl` typically shows `Terminating` |
| `status.reason: Evicted` and phase Failed | Pod status | Kubelet evicted the Pod, commonly due to node resource pressure |
| `Ready=False` | Pod condition | Pod fails readiness criteria; may be readiness probe failure **with zero restarts** |

**Separate three diagnostic questions:**

1. **Does the Pod object still exist, and what is its current UID?** Check `metadata` and `ownerReferences`.
2. **What state is the current container in?** Check `status.containerStatuses[].state` and `lastState`.
3. **Is the Pod ready to accept traffic?** Check `status.conditions`, per-container readiness, Service/EndpointSlice, and health checks.

Never assume a Pod "restarted" simply because a line in a summary `STATUS` table changed.

## 4. When Does the Kubelet Restart a Container in the Same Pod?

The kubelet monitors containers on its node via the container runtime. When a container exits, the kubelet decides whether to create another container instance **inside the same Pod** based on the restart policy and container type.

### 4.1. `spec.restartPolicy` Rules

| Value | Basic Behavior | Typical Workloads |
| --- | --- | --- |
| `Always` | Attempts to restart app containers whenever they exit, regardless of exit code | Deployment, StatefulSet, DaemonSet; also the Pod default |
| `OnFailure` | Restarts app containers when they exit with error (non-zero exit code) | Some Jobs / task Pods |
| `Never` | Does not restart terminated app containers inside that Pod | Jobs / tasks preserving per-run Pod outcomes |

A Deployment requires `restartPolicy: Always` in its Pod template. Jobs normally use `OnFailure` or `Never`, and the Job controller can create new Pods for retries per configuration; do not apply Deployment restart policy assumptions to Jobs.

**Exception to note:** Native sidecars declared in `initContainers[]` with their own `restartPolicy: Always` follow distinct lifecycle rules from regular app containers. The table above covers standard application containers.

### 4.2. Common Causes of Container Restarts

| Trigger | Typical Evidence | Interpretation |
| --- | --- | --- |
| Main process exits with error | Non-zero `lastState.terminated.exitCode`, previous logs | Under `Always` / `OnFailure`, kubelet creates a new instance |
| Process exits 0 while Pod uses `Always` | `lastState.terminated.exitCode: 0` | Kubelet still restarts the app container; exit 0 does not keep it stopped |
| `livenessProbe` fails past threshold | `Unhealthy` and `Killing` Events, rising `restartCount` | Kubelet stops container and restarts per policy |
| `startupProbe` fails past threshold | Probe failures and container termination | Container failed startup phase; kubelet may restart |
| OOM kill | `lastState.terminated.reason: OOMKilled`, memory metrics/events | Container killed for memory limit/pressure; inspect limits, usage, and node |
| Signal sent by another process or operator | Exit code/signal/logs depending on case | Kubelet may restart per policy while Pod stays active |
| Node/container runtime failure | Node/kubelet events and system logs | Can cause container restarts or Pod replacement; check further evidence |

**Readiness probes are a crucial exception:** When a readiness probe fails, the kubelet marks the container/Pod `NotReady` and Services stop sending new traffic to unready endpoints. **Readiness failure alone never makes the kubelet restart a container.**

### 4.3. CrashLoopBackOff Is a Backoff Mechanism

If a container keeps exiting shortly after start, the kubelet extends wait times between restarts to avoid tight crash loops. `CrashLoopBackOff` is the **current waiting reason**, not a Pod phase or root cause.

Causes include bad commands, missing config files, write permission errors, OOM, overly strict probes, or unready dependencies. Inspect `lastState`, events, and previous container logs to see **why the prior run exited**.

Backoff durations vary by Kubernetes version/configuration and may reset after a sustained period of healthy uptime. Do not build alerts on brief status strings alone while ignoring Pod age, restart counts, and real error rates.

### 4.4. What Survives vs. What Is Lost on a Container Restart?

When the kubelet replaces a container instance within the same Pod:

- **Pod UID, namespace, and normally the assigned node remain unchanged.** An already-scheduled Pod is not live-migrated to another node by the scheduler.
- **Container ID, process/PID, and the container's writable layer change.** Data written solely to the previous container's writable filesystem is not durable.
- **Pod-scoped volumes**, such as `emptyDir`, persist across **same-Pod** container restarts. `emptyDir` is lost only when the Pod itself is deleted or evicted.
- **PVCs** are separate storage objects with independent lifecycles: data may persist across Pod replacements depending on reclaim policy, volume type, mount mode, and access permissions—verify instead of assuming from the PVC name alone.
- Pod IP usually stays steady across container restarts, yet Pod replacement can assign a new IP. Apps should connect via Services/DNS rather than pinning Pod IPs.

## 5. When Is a Pod Deleted and Replaced by Another Pod?

A Pod is Kubernetes's unit of lifecycle. Once a Pod object is deleted, it is **never "resurrected" with its old UID**. If managed by a controller, the controller reconciles actual state against desired state and creates a new Pod when replicas fall short.

### 5.1. ReplicaSet Maintaining Desired Replica Count

Suppose a Deployment has `spec.replicas: 2`. Its ReplicaSet ensures two matching Pods exist:

```mermaid
sequenceDiagram
    participant U as Operator
    participant API as API server
    participant RS as ReplicaSet controller
    participant K as Kubelet
    U->>API: Delete Pod P1
    API-->>K: Pod P1 gets deletionTimestamp
    K->>K: Stop containers and terminate Pod P1
    RS->>API: Observes eligible Pods < 2
    RS->>API: Create Pod P3 from Pod template
    API-->>U: Pod P3 has a new UID
```

These operations occur asynchronously: the ReplicaSet may begin creating a replacement **before the old Pod fully disappears**, depending on Pod state and how the controller counts replicas. Never assume exact handoff timing from the diagram alone.

A **naked Pod** created directly via `kubectl run` or a standalone `kind: Pod` manifest without an owning controller **will not reappear** after deletion. Always check `metadata.ownerReferences` before expecting a Pod to be auto-replaced.

### 5.2. Situations Leading to Pod Replacement

| Scenario | What Happens to Old Pod? | Who Creates Next Pod? | Why Different From Container Restart? |
| --- | --- | --- | --- |
| `kubectl delete pod` on a ReplicaSet-managed Pod | Gets `deletionTimestamp`, then deleted | ReplicaSet controller | New Pod gets a new UID; does not inherit restart count |
| `kubectl rollout restart deployment` | Deployment updates Pod template; old Pods replaced per rollout strategy | Deployment/ReplicaSet | **Rollout of new Pods**, not in-place kubelet container restart |
| Image/config changed in `spec.template` | Old ReplicaSet/Pods gradually replaced by new template | Deployment/ReplicaSet | New revision/ReplicaSet, new Pod UIDs |
| Changing `spec.replicas` or HPA scaling | Adds or removes Pods | Corresponding controller | Pod count tracks desired state, not container crashes |
| Pod evicted under node pressure | Pod may turn Failed with `reason: Evicted` | Workload controller if replica still needed | Old Pod is not restarted on another node with the same UID |
| Node fails/disconnects long enough | Old Pod marked unusable and replaced per controller/node policies | Controller after detection/taint handling | Check node conditions/taints/timestamps, not just Pod name |
| Job fails with `restartPolicy: Never` | Failed Pod stays; Job spawns new Pod if retries remain | Job controller | Counts toward retries/`backoffLimit` and Job status, not container restarts |
| StatefulSet replaces Pod `db-0` | Replacement Pod may share the **same name** `db-0` | StatefulSet controller | **UID still changes** even though name stays identical |

**Caution on evictions and node failures:** Pod replacement can be delayed by volume detach/attach, node taints, topology constraints, and cluster capacity. Never assume two Pods run cleanly concurrently during replacement.

### 5.3. A Command Named "restart" Does Not Just Restart Containers

`kubectl rollout restart deployment/<name>` modifies the **Deployment's Pod template**, typically by updating a restart timestamp annotation. The Deployment controller creates/scales a ReplicaSet to roll out new Pods per its update strategy. Every new Pod receives a fresh UID and new container instances.

Conversely, when a liveness probe triggers a kubelet restart **inside an existing Pod**, the Deployment does not modify `spec.template`, and the ReplicaSet sees the desired Pod count is still met.

Therefore:

- **Container restart:** watch `status.containerStatuses[].restartCount` under the **same Pod UID**.
- **Rollout restart:** watch Deployment generation/revision, new ReplicaSet, and changing Pod UIDs.
- **Deleted Pod recreated by controller:** watch old Pod deletion and a new Pod under the **same ReplicaSet** if template did not change.

## 6. Investigation: Comparing UID, Container ID, and Previous Status

First confirm you are targeting the right cluster and namespace. Commands below use `<NAMESPACE>` and `<POD>` as placeholders: substitute real names before running; never include literal angle brackets.

```bash
kubectl config current-context
kubectl get pods -n <NAMESPACE> -o wide
kubectl get pod <POD> -n <NAMESPACE> -o yaml
kubectl describe pod <POD> -n <NAMESPACE>
```

### 6.1. Key Fields in Pod YAML

| Field Path | Investigative Meaning |
| --- | --- |
| `metadata.uid` | Primary key separating in-place restarts from replacements |
| `metadata.creationTimestamp` | When the Pod was created; anchors incident timelines |
| `metadata.deletionTimestamp` | Whether a delete/termination request is in progress |
| `metadata.ownerReferences` | Whether Pod belongs to a ReplicaSet/Job/StatefulSet; trace up to controller |
| `spec.nodeName` | Assigned node; correlate with node failures or evictions |
| `spec.restartPolicy` | Whether kubelet may restart containers on exit |
| `status.phase` / `status.reason` | Current Pod lifecycle stage and reason |
| `status.conditions` | `PodScheduled`, `Initialized`, `ContainersReady`, `Ready`, and extra conditions |
| `status.containerStatuses[].containerID` | Current instance ID; changes whenever a container is recreated |
| `status.containerStatuses[].restartCount` | Recorded restarts for this container in the **current Pod** |
| `status.containerStatuses[].state` | Container currently `running`, `waiting`, or `terminated` |
| `status.containerStatuses[].lastState` | Previous termination details, if still stored in status |

Use JSONPath to extract selected fields:

```bash
kubectl -n <NAMESPACE> get pod <POD> \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}'
```

Line continuation `\` is for Bash; in PowerShell, place the command on one line or use PowerShell continuation syntax. In multi-container Pods, `[0]` grabs only the first element; **inspect container names** to pick the right entry. JSONPath fields may print blank if the container hasn't started yet.

### 6.2. Reading the Right Logs and Events

```bash
kubectl -n <NAMESPACE> logs pod/<POD> -c <CONTAINER> --tail=100
kubectl -n <NAMESPACE> logs pod/<POD> -c <CONTAINER> --previous --tail=100
kubectl -n <NAMESPACE> get events --sort-by=.metadata.creationTimestamp
kubectl -n <NAMESPACE> describe pod <POD>
```

- `logs --previous` fetches only the **prior container instance** within a still-existing Pod while the node/runtime retains logs. It **cannot** fetch logs from an already-deleted old Pod by querying the new Pod's name.
- `kubectl describe` combines status, retained Events, and restart reasons; great for separating probe failures, OOM, and image pulls.
- Kubernetes Events have limited retention; for short-lived Pods replaced rapidly, **centralized logs, audit logs, and UID-tagged metrics** are necessary to reconstruct history.
- Never paste secrets/tokens from configs or logs into tickets. When sharing evidence, include Pod UID, namespace, error type, timestamps, and relevant status fields.

### 6.3. Tracing Controllers and Rollouts

If a Pod is owned by a `ReplicaSet`, inspect both the ReplicaSet and its owning Deployment:

```bash
kubectl -n <NAMESPACE> get rs -o wide
kubectl -n <NAMESPACE> describe rs <REPLICASET>
kubectl -n <NAMESPACE> get deployments -o wide
kubectl -n <NAMESPACE> rollout history deployment/<DEPLOYMENT>
kubectl -n <NAMESPACE> describe deployment <DEPLOYMENT>
```

Obtain `<REPLICASET>` and `<DEPLOYMENT>` from `ownerReferences` and confirmed ownership. If owned by a Job or StatefulSet, inspect that controller type rather than assuming everything uses Deployments.

## 7. Lab: Triggering a Container Restart Inside the Same Pod

This lab deliberately fails a **liveness probe** on a test Pod and watches the kubelet launch a new container instance while **Pod UID stays identical**.

### 7.1. Prepare Cluster and Namespace

Use a kubeconfig pointing to a lab cluster with permissions to create namespaces and Deployments and enough resources to pull BusyBox. Examples assume context `kind-lab-k8s`; replace with your **actual test cluster context** and verify endpoint and namespace before changing anything:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace pod-restart-lab
```

If `pod-restart-lab` already exists, verify ownership and existing resources before reusing. Never overwrite a namespace serving someone else's work.

### 7.2. Create Deployment With Controllable Health Marker

Save `restart-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lifecycle-demo
  namespace: pod-restart-lab
  labels:
    app: lifecycle-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lifecycle-demo
  template:
    metadata:
      labels:
        app: lifecycle-demo
    spec:
      terminationGracePeriodSeconds: 10
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              touch /tmp/healthy
              echo "worker started"
              while true; do
                echo "heartbeat"
                sleep 5
              done
          resources:
            requests:
              cpu: "20m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /tmp/healthy"]
            periodSeconds: 3
            failureThreshold: 1
          livenessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /tmp/healthy"]
            initialDelaySeconds: 5
            periodSeconds: 5
            failureThreshold: 3
```

This creates only the Deployment inside the declared namespace; no Service is needed since the focus is **tracking Pods/containers**, not HTTP routing.

How the experiment works:

- Every newly launched **container instance** creates `/tmp/healthy` in its writable filesystem.
- While the file exists, both readiness and liveness probes succeed.
- Deleting the file inside the container fails readiness, then liveness. Once liveness fails past threshold, the kubelet stops the container and spawns a new instance per Pod `restartPolicy: Always`.
- The fresh instance recreates `/tmp/healthy`, allowing the Pod to return to Ready. This reproduces a *container restart* without editing the Deployment spec.

Apply on the lab cluster:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f restart-lab.yaml
kubectl --context=kind-lab-k8s apply -f restart-lab.yaml
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  rollout status deployment/lifecycle-demo --timeout=180s
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get deployment,replicaset,pods -l app=lifecycle-demo
```

`--dry-run=server` validates via the API server and admission without saving objects; it does not prove the image pulls or the Pod becomes healthy. If the namespace has not been created yet, server-side dry-run for namespaced objects will fail.

### 7.3. Take a Snapshot Before Removing the Health Marker

Retrieve the actual Pod name:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pods -l app=lifecycle-demo -o wide
```

In subsequent commands, replace `POD_NAME` with the **full Pod name** observed. Note **UID, containerID, and restartCount** in your study notes for comparison:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pod POD_NAME \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl --context=kind-lab-k8s -n pod-restart-lab describe pod POD_NAME
```

Normally `restartCount` starts at 0 after clean startup. If it is already > 0 from prior image/probe glitches, you can still proceed—just record the **pre-test baseline** instead of assuming 0.

### 7.4. Trigger a Controlled Liveness Failure

Only in the lab namespace, remove the probe marker file:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  exec pod/POD_NAME -c worker -- rm -f /tmp/healthy
```

In another terminal, watch changes:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pod POD_NAME --watch
```

Stop watching with Ctrl+C once you have observed enough. Wait a few configured probe periods, then inspect:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pod POD_NAME \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}{.status.containerStatuses[0].lastState.terminated.reason}{"\n"}'
kubectl --context=kind-lab-k8s -n pod-restart-lab describe pod POD_NAME
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  logs pod/POD_NAME -c worker --previous --tail=30
```

Expected after the kubelet finishes one restart:

1. `metadata.uid` is **unchanged** from step 7.3.
2. `containerID` **changed** because the kubelet created a new container instance.
3. `restartCount` **incremented** from your recorded baseline (typically 0 → 1).
4. Events show readiness/liveness failures and `Killing`; `lastState` records the previous container instance. Specific `reason` may show `Error` or another value depending on runtime/signal.
5. Once restarted and the marker is recreated, the Pod can return to `Ready=True`; recovering does not mean the earlier liveness failure never happened.

**Distinguishing readiness from liveness:** Deleting the marker fails both probes. Readiness can turn the Pod `NotReady` **before** liveness reaches its threshold. Only when liveness fails consecutively past its threshold does the kubelet terminate/restart the container. In production, never configure liveness merely to "fix" transient dependency glitches.

## 8. Lab: Deleting a Pod So ReplicaSet Creates a Replacement

After step 7, keep Deployment `lifecycle-demo` at `replicas: 1`. This next experiment **deletes the Pod object itself** so the ReplicaSet restores desired replicas.

### 8.1. Record Pod UID Before Deleting

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pods -l app=lifecycle-demo -o wide
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pod POD_NAME -o jsonpath='{.metadata.uid}{"\n"}'
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pod POD_NAME -o jsonpath='{.metadata.ownerReferences[0].kind}{" "}{.metadata.ownerReferences[0].name}{"\n"}'
```

The immediate owner should be a ReplicaSet, which itself is owned by Deployment `lifecycle-demo`. If the Pod has no owner or an unexpected owner, **stop the delete experiment and verify the workload**.

### 8.2. Delete Only the Lab Pod

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab delete pod POD_NAME
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  rollout status deployment/lifecycle-demo --timeout=180s
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pods -l app=lifecycle-demo -o wide
```

After controllers and kubelet process the change:

- The old `POD_NAME` Pod may briefly show `Terminating` before vanishing.
- The replacement Pod usually gets a **different name and definitely gets a different UID**.
- The new container starts with `restartCount: 0` if healthy; **`restartCount` does not carry over from the previous Pod**.
- The Deployment still specifies one replica; **no Pod template change is needed** for the ReplicaSet to spawn a replacement.
- Briefly, the new Pod may not be Ready yet; never infer service availability just because `delete` succeeded.

Record the new UID and compare against the old one:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pods -l app=lifecycle-demo \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,RESTARTS:.status.containerStatuses[0].restartCount'
```

This proves **Pod replacement**, even though people colloquially call it "restarting a Pod." On a standalone Pod without a controller, the same delete command would **not** trigger any ReplicaSet to create a replacement.

### 8.3. Further Distinguishing `kubectl rollout restart`

This command deliberately modifies the **lab Deployment's** Pod template to trigger a rolling update:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  rollout restart deployment/lifecycle-demo
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  rollout status deployment/lifecycle-demo --timeout=180s
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get deployments,replicasets,pods -l app=lifecycle-demo
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  rollout history deployment/lifecycle-demo
```

Expect a **new Deployment template revision/ReplicaSet** and a new Pod UID, unlike deleting a single Pod directly (where the old ReplicaSet creates the replacement). `rollout restart` does not instruct the kubelet to restart containers inside the **same** Pod UID.

Both mechanisms cause the application to start fresh, yet they require monitoring different signals: **container restart count** for process faults; **Deployment revision, ReplicaSet, and Pod UID** for replacements/rollouts.

### 8.4. Cleanup

Once you confirm the context and namespace belong to this lab with nobody else's resources inside:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespace pod-restart-lab
kubectl --context=kind-lab-k8s delete namespace pod-restart-lab
```

Deleting a namespace deletes **every** namespaced resource inside it, not just the test Deployment. If the namespace is shared, delete only the confirmed demo objects instead of the entire namespace.

## 9. Diagnosing Common Scenarios

| Observation | Initial Classification | What to Collect | Resolution Path |
| --- | --- | --- | --- |
| Pod UID unchanged, `restartCount` increases | Container restart | `state`, `lastState`, `logs --previous`, Events, node health | Fix command/probe/resource limit or app bug |
| Pod UID changed while Deployment spec stayed identical | Pod replacement | `deletionTimestamp`, ownerRefs, ReplicaSet events, node events | Trace Pod deletion, eviction, node failure, or controller reconciliation |
| Multiple Pod UIDs changed after `rollout restart` | Rolling update | Deployment generation/revision, ReplicaSets, annotation timestamps | Verify requested rollout, maxSurge/maxUnavailable, readiness |
| Pod marked `Evicted` | Pod failure/eviction | `status.reason`, kubelet/node conditions, Events | Address node resource pressure, requests/limits, workload policies |
| Repeated `CrashLoopBackOff` on same Pod | Restart with backoff | Previous exit, previous logs, probes, OOM | Fix why process exits; avoid endless manual retries |
| `ImagePullBackOff` | Container never created | Pod events, image/registry, pull secrets | Fix image ref, pull creds, registry network; may have zero restarts |
| Pod `Running` yet `Ready=False`, restarts unchanged | Readiness/Pod condition failure | Container readiness, probes, Service EndpointSlice | Fix readiness condition; do not rashly delete Pod |
| Job creates multiple `Failed` Pods with distinct UIDs | Job retry/replacement | Job `backoffLimit`, `podFailurePolicy` if used, Pod events | Inspect retry policy and per-attempt exit causes |
| StatefulSet `db-0` "came back" with different data | Pod replacement keeping same name | Pod UID, PVC/PV, mounts, storage events | Verify volume identity/persistence and attachment |
| Pod stuck `Terminating` too long | Prolonged termination | Finalizers, preStop, grace period, node/kubelet status | Check hooks/finalizers/volumes; avoid unconditional force-deletes |
| Old Pod logs missing after replacement | Kubernetes log retention limit | Centralized logs, audit events, UID-based metrics | Add off-Pod log/metric history for incident tracing |

### 9.1. Distinguishing Container OOMKilled From Node-Pressure Eviction

**Container OOMKilled:** One container instance is killed over memory limits; with `restartPolicy: Always`, the kubelet usually spawns a fresh instance **inside the same Pod**. Check `lastState.terminated.reason=OOMKilled`, limits, and usage metrics if available.

**Pod-level Eviction:** The kubelet can evict an **entire Pod** when the node faces resource pressure. The old Pod can terminate with `status.reason=Evicted`; a controller then creates a new Pod elsewhere if desired state still requires it. Do not read `exitCode: 137` alone and declare OOM: SIGKILL can arise from multiple causes. Separate Pod/container reasons alongside node events.

### 9.2. Analyzing From Incident Onset

A structured investigation sequence:

1. Record **cluster, namespace, workload, time**, and how the Pod was identified.
2. Record the current **Pod UID**; look up prior UIDs in inventory/metrics/logs if available.
3. If UID is **unchanged**, inspect restart count, lastState, probes, OOM, container logs, and kubelet.
4. If UID **changed**, inspect controller/ReplicaSet revisions and deletion/replacement events; check for rollouts, scaling, evictions, node drains, or Job retries.
5. Check **readiness and availability**: does the Service have ready endpoints, are enough replicas up, and are Pods scheduled?
6. Fix at the **source of truth**: Deployment/StatefulSet/Job manifests, resource limits, probes, scheduling constraints, HPA, or GitOps; avoid manual edits to controller-managed Pods.
7. Verify fixes via rollout/health metrics; retain incident timelines to spot recurring patterns.

## 10. Connections to Scheduling, RBAC, Storage, and Autoscaling

Distinguishing the two lifecycle events prevents many operational misdiagnoses:

| Aspect | Same-Pod Container Restart | Pod Replacement |
| --- | --- | --- |
| Scheduler | Typically **does not** re-pick a node | New Pod must be scheduled onto a node |
| Node and IP | Typically stays on same node; Pod IP usually preserved | May land on a new node with a new Pod IP |
| `emptyDir` | Lives across Pod lifetime; data usually survives | Brand-new `emptyDir`; old Pod data is lost |
| PVC | Existing Pod mounts remain | New Pod must mount/attach per CSI and access modes, potentially taking time |
| Service endpoints | Pod may turn NotReady briefly, then recover | Old Pod endpoint replaced by new Pod endpoint per readiness |
| Deployment controller | Often takes no action since ReplicaSet still has its Pod | Actively creates/manages Pods to match replica count or template |
| HPA | Restarts do not count as "scaling" | Scaling creates/deletes Pod UIDs to track desired replicas |
| RBAC | Kubelet/runtime execute container lifecycle via node mechanics | Users need delete Pod permission manually; controllers act via granted permissions |
| Monitoring | `increase(kube_pod_container_status_restarts_total[...])` or equivalent series counter | Pod creation/deletion events, UID inventory, ReplicaSet/Deployment revisions, availability |

Example Prometheus queries in the table are illustrative: exact metric names and labels depend on kube-state-metrics/your monitoring stack, and **new time series** appear whenever Pod UID changes. When totaling restarts for a workload over time, aggregate across both old and new UID series in that window; never treat the current Pod's restart count as the app's weekly total restarts.

### 10.1. Desired State Explains Why Pods "Grow Back"

In a Deployment, `spec.replicas: 1` means **maintain one matching Pod**, not preserve one Pod UID forever. The ReplicaSet creates a new Pod whenever the old one stops counting toward desired replicas. That is reconciliation working by design.

Manually deleting a Pod to "fix" an error lets the controller restore capacity while **the root cause stays intact** inside the image, config, resource limits, storage, or node environment. Pod deletion should therefore be a deliberate, scoped action, not a reflex for every restart alert.

### 10.2. Do Not Blame Every Pod Churn on Deployment Rollouts

Pods can be replaced even while Deployment `metadata.generation` stays unchanged—e.g., manual deletions, evictions, or node failures. Conversely, editing `spec.replicas` bumps generation without necessarily creating a new ReplicaSet or changing the Pod template. Track **generation/revision, owner references, and Pod UIDs** together to understand why replacements occur.

For StatefulSets, watch UIDs closely: an ordinal name like `db-0` gets reused across replacements while its volume claim stays bound per StatefulSet design. Keeping the same name does **not** mean the container restarted in place.

## 11. Applied Exercises

### Exercise 1 — Classify by Evidence Trail

Given these hypothetical observations:

| Point | Pod UID | Container ID | `restartCount` | Scenario |
| --- | --- | --- | ---: | --- |
| A | `U1` | `C1` | 0 | App running steadily |
| B | `U1` | `C2` | 1 | Liveness probe just failed |
| C | `U2` | `C3` | 0 | Old Pod deleted, ReplicaSet created replacement |
| D | `U3` | `C4` | 0 | After `rollout restart`, a new ReplicaSet appeared |

Explain transitions A→B, B→C, and C→D. For each step, which field proves container restart vs. Pod replacement? Which fields require checking the controller to learn *why*?

### Exercise 2 — Zero `restartCount` Yet App "Restarted" Repeatedly

A dashboard looking only at `kubectl get pods` shows the current Pod has `RESTARTS=0`, yet users report three connection drops in the last hour. Give at least four hypotheses and the evidence to check: rollouts, scaling, evictions, readiness, node/networking, container restarts on a now-deleted Pod, or external issues outside the cluster.

### Exercise 3 — Job vs. Deployment

A Job with `restartPolicy: Never` fails three times, creating three different Pod UIDs. Should any of those Pods show `restartCount=3`? Why? If you switch the Job to `OnFailure`, how might in-Pod container restart behavior differ?

### Exercise 4 — Storage and Recovery

An application writes files to `/tmp` in the writable layer and hits a liveness restart; later, the Deployment Pod is deleted and replaced. Compare outcomes if files were stored in `emptyDir` vs. a PVC. Describe when data must live outside the Pod and how to verify volume mounts.

### Exercise 5 — Alerting Design

Propose two distinct alert groups:

- **Container instability:** rapid container restarts, `CrashLoopBackOff`, OOM, or probe errors.
- **Pod churn / availability:** abnormal new Pod UID turnover, frequent evictions, unscheduled rollbacks/rollouts, Deployment below desired Ready/Available.

Specify which identifying labels to retain and why a single `RESTARTS` threshold cannot replace both groups.

## 12. Operational Conclusion

- **Container restart** replaces the container instance inside the **same Pod UID**, visible via changed `containerID` and rising `restartCount`.
- **Pod replacement** creates a **new Pod UID**, triggered by ReplicaSet reconciliation, rolling updates, evictions, Job retries, or similar events. Pod names may change or stay identical depending on the controller.
- **`CrashLoopBackOff` is a waiting/backoff state**, not a Pod phase or root cause. Inspect `lastState`, previous logs, and Events.
- **Readiness failure does not restart containers.** Liveness/startup failures can trigger restarts; inspect conditions and Service endpoints to gauge traffic impact.
- **`kubectl rollout restart` triggers a Pod template rollout**, unlike in-place kubelet container restarts.
- **Never diagnose from a single signal.** Capture cluster, namespace, UID, container ID, timestamps, owner/controller, node, logs, and desired state to pinpoint the true mechanism.

### References

- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Workload Management / Pods](https://kubernetes.io/docs/concepts/workloads/pods/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/)
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/)
- [kubectl rollout restart](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_restart/)
- [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
