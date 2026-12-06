# Distinguishing In-Place Container Restarts from Replacement Pod Creation

In Kubernetes, when an application encounters a failure, two different actions are often loosely called a "restart": kubelet restarting a container inside the existing Pod, or a controller creating a new Pod to replace the old Pod. These two actions differ in Pod identity, temporary data lifecycle, network address, eligible nodes, and how the system maintains the desired replica count.

An **in-place restart** usually means the container is recreated inside the same Pod. The Pod keeps its UID and identity; the container receives a new container ID and its restart counter increments. **Creating a replacement Pod** means the old Pod terminates or is deleted, and a controller creates a new Pod object. The new Pod has a different UID, may receive a different IP and node, and has its own ephemeral storage lifecycle.

Properly distinguishing these two mechanisms helps operators choose the right remediation, know which data survives, read Kubernetes signals accurately, and avoid unexpected disruptions. This is foundational knowledge when learning workload lifecycles, self-healing, rollouts, and scheduling in the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module.

## 1. Two types of actions at two different levels

Kubernetes manages workloads through multiple objects. A Pod is the smallest schedulable unit; a Pod can contain one or more containers running on the same node and sharing resources such as the network namespace and volumes. Kubelet on the node manages container lifecycles inside the Pod. Controllers in the control plane manage the count and lifecycle of Pods according to workload type.

Therefore, separate two questions:

- **Does a container inside the Pod need to run again?** This is a container-level decision, typically carried out by kubelet based on the restart policy or liveness/startup probe results.
- **Is the Pod still viable to exist?** If a Pod is deleted, evicted, finished, or needs replacement during a rollout, the workload controller can create a new Pod to satisfy desired state.

~~~mermaid
flowchart TD
    A["Container encounters error or probe fails"] --> B{"Is the Pod kept?"}
    B -->|"Yes"| C["Kubelet restarts container"]
    C --> D["Pod retains same UID"]
    B -->|"No: Pod deleted / terminated / replaced"| E["Controller observes missing Pod"]
    E --> F["Create new Pod object"]
    F --> G["New Pod gets new UID"]
    G --> H["Scheduler and kubelet place workload on node"]
~~~

An accurate way to phrase this is: Kubernetes normally restarts **containers inside a Pod**, whereas when a Pod must be replaced, a controller creates a **new Pod object**. A Pod is not "restarted in place" in the same sense as a container.

## 2. In-place container restarts

### 2.1. How it works

Kubelet monitors containers inside a Pod. When a container's process exits, kubelet checks the Pod's `restartPolicy` to decide whether to restart the container. For workloads managed by a Deployment, the Pod's `restartPolicy` must be `Always`; this is also the default for regular Pods.

If policy permits, kubelet asks the container runtime to create a new container from the same Pod spec. The new container receives a new container ID. The Pod object remains the same object, so:

- The Pod's UID does not change.
- Pod name and namespace do not change.
- The Pod IP typically stays the same across that container restart.
- The node assigned to the Pod does not change.
- The container's restart counter increments.
- The container receives a new writable layer; data stored solely in the old container's private filesystem is not considered durable.

The container runtime may need to recreate the process and container environment, but that does not mean creating a new Pod object. The network namespace and volumes attached to the Pod follow the Pod lifecycle, not the lifecycle of a single container run.

### 2.2. What does restartPolicy decide?

The **spec.restartPolicy** field belongs to the Pod spec and has three values:

| Value | Behavior when container terminates |
|---|---|
| **Always** | Kubelet always attempts to restart the container, regardless of exit code. This is the default for Pods and required for Pods managed by Deployments, ReplicaSets, StatefulSets, and DaemonSets. |
| **OnFailure** | Kubelet restarts the container when it exits with a nonzero exit code. |
| **Never** | Kubelet does not restart the container after it terminates. |

For Jobs, `restartPolicy` is typically set to `OnFailure` or `Never` depending on how retries should be handled. `OnFailure` lets kubelet restart the container inside the same Pod when it exits with an error. `Never` lets the container exit; when the Pod fails, the Job controller can create another Pod per `backoffLimit`. With `OnFailure`, Jobs also count container restarts when evaluating retry limits. Thus, container `restartCount` and retried Pod count are two distinct signals to read together.

For Deployments, you cannot set `restartPolicy` to `OnFailure` or `Never` in the Pod template. Deployments use `Always` to keep applications running continuously. If a container exits, kubelet attempts to restart it inside the current Pod.

### 2.3. Common situations leading to container restarts

A container may be restarted when:

- The process exits and `restartPolicy` allows restarting.
- A liveness probe fails consecutively beyond the configured threshold; kubelet terminates the container and restarts it per `restartPolicy`.
- A startup probe fails consecutively beyond the configured threshold; kubelet terminates the container and restarts it per `restartPolicy`.
- The container is `OOMKilled` due to exceeding memory limits or node memory pressure, depending on the situation and policy.

Readiness probes serve a different role. When a readiness probe fails, the Pod is marked unready to receive traffic through corresponding Services. That result alone does not cause kubelet to restart the container.

Summary table:

| Signal or event | Typical action | Automatically creates a new Pod? |
|---|---|---|
| Process exits, `restartPolicy` is `Always` | Kubelet restarts the container inside the Pod. | No. |
| Liveness probe fails past threshold | Kubelet restarts the container. | No. |
| Startup probe fails past threshold | Kubelet restarts the container. | No. |
| Readiness probe fails | Pod is not considered Ready; traffic-serving endpoints update. | No. |
| Container `OOMKilled` in Deployment-managed Pod | Kubelet typically restarts the container under `Always`. | Usually no; the same Pod can remain. |
| Pod deleted from API | Workload controller may create another Pod to maintain desired state. | Yes, if a controller and matching policy exist. |
| Pod evicted or terminated | Controller may create a replacement Pod to maintain the workload. | Yes, if the workload is managed by a controller. |

### 2.4. Backoff on repeated restarts

If a container repeatedly exits right after startup, kubelet increases the wait delay between restarts to avoid rapid restart loops. Operators commonly observe **CrashLoopBackOff** in the STATUS column of `kubectl` output.

`CrashLoopBackOff` is neither a Pod phase nor a new restart policy. It is a waiting/backoff state displayed when a container fails repeatedly and kubelet delays the next attempt.

When encountering this state, check:

- Exit code and termination reason of the previous container.
- Logs from the previous run using the `--previous` flag.
- Whether liveness/startup probes are configured too strictly.
- Environment variables, Secrets, ConfigMaps, file permissions, and startup arguments.
- Memory/CPU limits and `OOMKilled` events.
- Dependencies required by the application during startup.

Common commands:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl logs <pod-name> -n production -c api --previous
kubectl get pod <pod-name> -n production -o wide
~~~

Normal logs may show only the current run. When a container has restarted, `--previous` retrieves logs from the prior container instance if the runtime still retains them.

## 3. Creating replacement Pods

### 3.1. How it works

A Pod object has its own lifecycle and cannot be reused like a container process. When an old Pod is deleted or no longer meets the workload controller's requirements, the controller compares actual Pod count against desired state. If replicas are missing, the controller creates a new Pod object from the workload's Pod template.

A replacement Pod has these traits:

- Different UID from the old Pod.
- Different Pod name from the old Pod for Deployments/ReplicaSets; StatefulSets may reuse the ordinal name, but the UID is still different.
- May be assigned by the scheduler to a different node.
- May receive a different Pod IP.
- New containers have new container IDs and new writable layers.
- Data in ephemeral filesystems belonging to the old Pod is lost once the old Pod terminates and is cleaned up.
- Persistent volumes can be reattached if the volume type, access mode, CSI driver, and storage state permit.

For a Deployment, the ReplicaSet controller keeps the Pod count aligned with desired replicas. If a Pod is deleted, the ReplicaSet detects the missing replica and creates a new Pod. The Deployment controller coordinates ReplicaSets during template updates.

### 3.2. Which controller creates replacement Pods?

Whether replacement Pods are created depends on the controller managing the workload:

| Workload | How Pods are maintained or created |
|---|---|
| Deployment | Manages ReplicaSets; ReplicaSets maintain replica counts and create new Pods when short. Suits stateless apps or workloads running interchangeable replicas. |
| ReplicaSet | Maintains Pod count per `replicas` and `selector`. Usually managed directly by a Deployment. |
| StatefulSet | Maintains Pods by ordinal and stable identity; replacement Pods may reuse ordinal names but are new Pod objects. |
| DaemonSet | Ensures a Pod runs on matching nodes per configuration; Pods may be recreated when nodes or Pod specs change. |
| Job | Creates Pods to fulfill task completions; may create retry Pods per `backoffLimit` and retry policy. |
| CronJob | Creates Jobs on a schedule; each Job manages Pods for that run. |
| Standalone Pod | No higher-level controller maintains the Pod. When deleted or terminated, Kubernetes does not recreate it simply because it existed before. |

This distinction matters: deleting a Pod managed by a Deployment typically yields a new Pod, whereas deleting a standalone Pod does not cause Kubernetes to recreate it automatically.

### 3.3. Replacement Pods do not always appear immediately

Controllers must observe changes and perform reconciliation. This process can be delayed by:

- The old Pod still being in the `Terminating` phase.
- Nodes lacking sufficient CPU or memory to schedule the new Pod.
- Node selectors, affinity, or taints/tolerations finding no eligible node.
- Unprovisioned PVCs or volumes unable to attach/mount yet.
- Admission policies rejecting the Pod.
- Namespace resource quotas or limits.
- A disconnected node where the Pod's not-ready/unreachable toleration period has not expired.

If a node loses connectivity, Kubernetes may leave Pods in `Unknown` or `Terminating` for a period before taking further action. For controller-managed Pods, replacement must also avoid creating multiple instances simultaneously writing to single-node storage or performing the same work unintentionally. Especially with StatefulSets and single-node attached volumes, ensure the old node has genuinely stopped using the volume before attaching it to another node.

Therefore, do not assume a controller is broken simply because a new Pod does not appear instantly. Inspect events, node status, scheduling conditions, and volume state.

## 4. Direct comparison of the two mechanisms

| Criterion | In-place container restart in same Pod | Creating a replacement Pod |
|---|---|---|
| Recreated object | Container | Pod object and its containers |
| Pod UID | Preserved | Changes |
| Pod name | Preserved | Usually changes for Deployments; StatefulSets may reuse ordinal names |
| Container ID | Changes | Changes |
| Restart count | Increments on current Pod's container status | New Pod starts its own counter |
| Pod IP | Usually preserved | May change |
| Node | Keeps assigned node | May be another node |
| Container writable layer | Recreated; data in old layer lost | New layer; old data lost |
| emptyDir | Persists across container restarts in the same Pod | Not carried over to the new Pod |
| PersistentVolume | Remains attached to Pod for current lifecycle | May reattach per storage configuration and capability |
| Required controller | Kubelet manages restarts per `restartPolicy`/probes | Requires a workload controller to maintain replacement Pods |
| Examples | Liveness probe fails, process exits with `restartPolicy: Always` | Pod deleted in Deployment, rollout creates new Pod |

Key storage takeaway: container restarts do not delete volumes attached to the Pod, though the container's private filesystem is recreated. When a Pod is replaced, Pod-scoped volumes end with the old Pod's lifecycle; persistent volumes can be reattached to the new Pod if the storage system supports it and attach/detach completes.

## 5. Example: observing container restarts and Pod replacement

Suppose a Deployment manages two API replicas. Its Pod template uses the `catalog-api` image and defines a liveness probe. Initially, the cluster has two Pods:

~~~bash
kubectl get pods -n production \
  -l app=catalog-api \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,PHASE:.status.phase,RESTARTS:.status.containerStatuses[*].restartCount,NODE:.spec.nodeName
~~~

Illustrative initial output:

~~~text
NAME                         UID        PHASE    RESTARTS   NODE
catalog-api-7b9d6f8c9d-a1b2c  uid-111   Running  0          node-a
catalog-api-7b9d6f8c9d-d3e4f  uid-222   Running  0          node-b
~~~

### 5.1. Scenario A: in-place container restart

Suppose the process in the first Pod hangs and its liveness probe exceeds the failure threshold. Kubelet restarts the container.

Afterward, the operator may observe:

~~~text
NAME                         UID        PHASE    RESTARTS   NODE
catalog-api-7b9d6f8c9d-a1b2c uid-111   Running  1          node-a
catalog-api-7b9d6f8c9d-d3e4f uid-222   Running  0          node-b
~~~

The UID remains `uid-111`, and Pod name and node are unchanged, while the restart count incremented. This indicates the container was recreated inside the same Pod.

### 5.2. Scenario B: Pod deleted and controller creates replacement Pod

Suppose the operator deletes the first Pod to demonstrate the ReplicaSet mechanism:

~~~bash
kubectl delete pod catalog-api-7b9d6f8c9d-a1b2c -n production
kubectl get pods -n production -l app=catalog-api -w
~~~

The ReplicaSet detects that actual Pods are below desired replicas and creates a new Pod. Illustrative output:

~~~text
NAME                         UID        PHASE    RESTARTS   NODE
catalog-api-7b9d6f8c9d-d3e4f uid-222   Running  0          node-b
catalog-api-6c8b7d9f5a-k5m6n uid-333   Running  0          node-c
~~~

The new Pod has UID `uid-333` and a different name; the scheduler may assign it to `node-c`. Its restart counter starts from zero. The old Pod and old container were not transformed into the new Pod.

The delete command in this example mutates the cluster. Perform it only in lab environments or when authorized by operational procedures. In production, verify availability, disruption budgets, remaining replica capacity, and user session impact before deleting a Pod.

## 6. Observing via UID, owner references, and container status

Do not rely solely on Pod name to conclude whether a Pod was recreated. Some workloads, notably StatefulSets, can create a new Pod with the same ordinal name as an old one. The UID uniquely identifies a Pod object across that object's lifetime.

Quickly view UID, node, IP, and restart counts:

~~~bash
kubectl get pods -n production \
  -l app=catalog-api \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,IP:.status.podIP,RESTARTS:.status.containerStatuses[*].restartCount
~~~

Inspect owner references to identify the controller managing a Pod:

~~~bash
kubectl get pod <pod-name> -n production \
  -o jsonpath='{.metadata.ownerReferences[*].kind}{" "}{.metadata.ownerReferences[*].name}{"\n"}'
~~~

For a Deployment, the Pod's direct owner reference is typically a ReplicaSet. That ReplicaSet in turn has an owner reference pointing to the Deployment. This chain identifies which workload owns the Pod and which ReplicaSet created it.

Inspect container statuses and termination reasons:

~~~bash
kubectl get pod <pod-name> -n production \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restartCount="}{.restartCount}{" ready="}{.ready}{" state="}{.state}{" lastState="}{.lastState}{"\n"}{end}'
~~~

Useful fields:

- **restartCount:** number of times the container has restarted in the Pod.
- **state:** current state such as running, waiting, or terminated.
- **lastState:** previous run state, potentially containing `reason`, `exitCode`, and timestamps.
- **ready:** whether the container is marked ready.
- **imageID:** image reported as used by the runtime.

During a container restart, the Pod UID stays unchanged while `restartCount` typically increments. During Pod replacement, the UID changes and the new Pod's `restartCount` starts over. Even when a new Pod shares the old Pod's name, UID distinguishes the two objects.

## 7. Impact on data and application state

### 7.1. Container filesystem

Containers have their own writable layer. Across container restarts, the old container's layer is not durable storage. Files written only in the writable layer can be lost when the container is recreated.

If data must survive container restarts or Pod replacement, place it in a volume or external storage system according to the application design. Do not rely on the container's writable filesystem for recoverable data.

### 7.2. emptyDir

An **emptyDir** volume is created when the Pod is assigned to a node and lasts for the Pod's lifecycle. Containers in the same Pod can share `emptyDir` as configured by their mounts.

- Container restarts inside the same Pod: `emptyDir` persists.
- Pod deleted and new Pod created: the old Pod's `emptyDir` is deleted with the old Pod's lifecycle; the new Pod receives an empty `emptyDir`.

This is useful for temporary data shared across containers in a Pod, such as intermediate files between an init container and the application. Never use `emptyDir` for data that must persist after Pod replacement.

### 7.3. PersistentVolume and PersistentVolumeClaim

A `PersistentVolumeClaim` (PVC) represents a storage request; a `PersistentVolume` (PV) is the storage resource provisioned or managed for that request. If a new Pod references the same PVC, the volume may reattach depending on access mode, topology, CSI driver, and attach/detach status.

Volume persistence does not mean instant reattachment in all scenarios or that data is backed up. Some volumes have node or zone constraints. A `ReadWriteOnce` volume does not permit simultaneous read-write mounts on multiple nodes in the common sense of that access mode. Inspect the storage type and actual driver behavior.

StatefulSets often create PVCs from `volumeClaimTemplates` and bind claims to ordinals. When an ordinal Pod is recreated, its claim can be retained so the new Pod reuses the data. Clarify PVC and PV deletion policies before modifying or deleting a StatefulSet.

### 7.4. In-memory sessions and state

If an application stores sessions or critical state in container memory, both container restarts and Pod replacement wipe that in-memory state. When a subsequent request is routed to another replica, the application may not find the session.

For multi-replica applications, shared state is normally stored in a database, cache, or shared session store. If using sticky sessions, understand that stickiness only affects routing and does not preserve in-memory data across restarts or replacements.

### 7.5. In-flight work

When a container restarts or a Pod is replaced, active requests can be interrupted. Applications must support graceful shutdown, sensible timeouts, and job recovery mechanisms.

For queue workers, design ack/nack, visibility timeouts, retries, and idempotency so a job can be redelivered without duplicate side effects. Kubernetes manages process lifecycles; transactional correctness remains the responsibility of the application and queuing system.

## 8. When to restart a container vs. replace a Pod

The choice depends on the failure mode and recovery goal.

| Situation | Typically appropriate action | Why |
|---|---|---|
| Process is deadlocked while Pod and node remain healthy | A properly designed liveness probe can trigger a container restart. | Reinitializing the process inside the same Pod can recover without changing Pod identity. |
| App fails startup due to misconfiguration | Investigate root cause first; plain restarts simply repeat the error. | The new container still uses the same configuration and image. |
| Need to roll out a new image or Pod template | Replace Pods via a Deployment rollout. | New Pods are created from the updated template and may run on other nodes. |
| Need to update env vars sourced from Secret/ConfigMap | Perform a rollout if the app reads config only at startup; if reload is supported, follow that design. | Restarting a container or Pod only helps if the app reloads config. |
| Node has issues or workload must move to another node | Cordon/drain the node per procedure and let the controller create replacement Pods. | Restarting a container inside the same Pod does not move the Pod to another node. |
| Container repeatedly `OOMKilled` | Investigate memory usage, requests/limits, and leaks; adjust config or app. | Repeated restarts do not solve insufficient memory. |
| Pod needs a controlled rollout update | Use controller rollout and monitor availability. | Manages replacement according to the Deployment strategy. |
| Standalone Pod deleted | Recreate the manifest or use an appropriate controller. | Without a controller, no automatic replacement Pod is created. |

### 8.1. Container restarts do not update configuration or images

If you edit an image in a Deployment, the Deployment controller creates a new ReplicaSet and replaces Pods per the rollout strategy. Containers in old Pods do not automatically swap images just because a registry tag was updated.

If you only update a ConfigMap or Secret, behavior depends on how the application consumes configuration. Environment variables captured at container startup do not update when the ConfigMap/Secret changes. Volume mounts can have their contents updated by Kubernetes, though the application must re-read or reload them. Certain mount forms such as `subPath` behave differently for updates. Design explicit rollout or reload workflows rather than assuming kubelet automatically restarts containers on every configuration edit.

### 8.2. Using rollout restart properly

The command:

~~~bash
kubectl rollout restart deployment/catalog-api -n production
~~~

instructs the controller to initiate a rollout by updating Pod template metadata. The Deployment creates a new ReplicaSet and replaces Pods according to its rollout strategy. This is a Pod replacement process, not kubelet restarting containers in place.

Monitor progress:

~~~bash
kubectl rollout status deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production
~~~

Before running in production, verify replicas, readiness probes, `PodDisruptionBudget`, cluster capacity, and dependency health. If readiness is misconfigured or two versions cannot run side by side safely, a rollout can degrade availability.

## 9. Common misconceptions

- **"Restarting a Pod keeps the same Pod object."** In practice, what is commonly called restarting a Pod means deleting it and letting a controller create a new object. The new Pod has a different UID. Only a container restart happens inside the same Pod.
- **"CrashLoopBackOff means the Pod has been recreated."** `CrashLoopBackOff` typically reflects kubelet backing off between container startup attempts inside the same Pod.
- **"A failing readiness probe restarts the container."** Readiness affects only traffic eligibility. Only liveness and startup probes cause kubelet to restart containers when failure thresholds are exceeded.
- **"A new Pod is always created immediately."** Scheduling, quotas, node health, storage attach, and admission policies can delay creation.
- **"A new Pod with the same name as the old Pod is the same Pod."** StatefulSets can reuse ordinal names; compare UIDs.
- **"PersistentVolume means all data survives."** Volumes must be properly configured and supported; writable filesystems, `emptyDir`, in-memory sessions, and unflushed data have different lifecycles.
- **"Deleting a Pod is always safe because Deployment creates another one."** The controller can create a replacement Pod, yet the application may still drop requests, duplicate work, or lose ephemeral state.
- **"An increasing restart count proves the Pod was replaced."** An increasing restart count usually shows container restarts inside the current Pod; to confirm replacement, check UID and owner references.

## 10. Quick diagnostic workflow

When receiving a report that a "Pod restarted," determine exactly what happened before acting:

1. **Record Pod identity.** Capture name, UID, namespace, node, and creation timestamp.
2. **Check restart count.** If `restartCount` increased on the same UID, the container most likely restarted in place.
3. **Read `lastState` and events.** Look for `OOMKilled`, exit codes, probe failures, evictions, node conditions, or termination reasons.
4. **Inspect owner references.** Identify whether the Pod belongs to a Deployment/ReplicaSet, StatefulSet, DaemonSet, or Job.
5. **Cross-check ReplicaSet and replica count.** Check whether the controller created a replacement Pod or if a rollout is underway.
6. **Check node and storage.** If the new Pod is `Pending` or `ContainerCreating`, check scheduling events, PVCs, and volume mounts.
7. **Assess application impact.** Determine whether requests or jobs were interrupted, whether temporary state was lost, and whether duplicate processing could occur.

Useful commands:

~~~bash
# View Pod, UID, node, IP, and restart count
kubectl get pods -n production -o wide

# View events and container termination reasons
kubectl describe pod <pod-name> -n production

# View logs from the container's previous run
kubectl logs <pod-name> -n production -c api --previous

# View the controller managing the Pod
kubectl get pod <pod-name> -n production \
  -o jsonpath='{.metadata.ownerReferences[*].kind}{" "}{.metadata.ownerReferences[*].name}{"\n"}'

# View Deployment rollout status
kubectl rollout status deployment/catalog-api -n production

# View ReplicaSets and Pod counts per revision
kubectl get replicasets -n production -l app=catalog-api -o wide
~~~

When investigating, compare current state with pre-incident state if available. If the old Pod has been deleted and is no longer in the API, the old UID may survive only in events, centralized logs, or observability systems. Centralized logging and event collection make investigations much easier.

## 11. Self-check questions

1. Does a container restart under `restartPolicy: Always` change the Pod's UID? Why?
2. When a liveness probe fails past its threshold, which component initiates the container restart?
3. How does a failing readiness probe affect traffic, and why does it not mean the container is restarted?
4. Why can a new Pod share the same name as an old Pod while having a different UID?
5. How do data lifecycles in the writable layer, `emptyDir`, and `PersistentVolume` differ during a container restart vs. Pod replacement?
6. Why is a deleted standalone Pod not automatically recreated, whereas a Deployment-managed Pod usually gets a replacement?
7. When a new Pod stays `Pending` after an old Pod is evicted, which groups of causes should be checked?
8. What type of change does `kubectl rollout restart` perform on a Deployment, and how does it differ from kubelet restarting a container?

In-place container restarts are a process recovery mechanism scoped to a single Pod. Replacement Pod creation is a workload recovery mechanism at the Pod-object level, typically performed by controllers to maintain desired state or roll out a new template. UID, `restartCount`, `ownerReferences`, node, Pod IP, and volume status provide the evidence to distinguish the two cases. Understanding this boundary helps operators pick the right action, predict impact on data and active requests, and diagnose cluster workload lifecycles accurately.
