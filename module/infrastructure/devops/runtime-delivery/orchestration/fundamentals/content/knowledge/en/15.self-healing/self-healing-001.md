# Identifying Process Failures, Workload Failures, and Node Failures

An application running on Kubernetes can fail at multiple layers. A process inside a container may exit or hang; a Pod may fail to start due to an image, configuration, or volume issue; a node may lose connectivity or run out of resources. These symptoms differ and require different recovery mechanisms. Restarting a container is not the same as creating a new Pod, and creating a new Pod does not mean a broken node has been repaired.

Kubernetes supports **self-healing** through the kubelet, probes, and controllers that continuously reconcile the actual state with the desired state. The kubelet can restart containers; controllers such as ReplicaSet or StatefulSet can create replacement Pods; the control plane can detect unhealthy nodes and handle affected workloads. These mechanisms help the system recover from several common failures, but the outcome still depends on resources, networking, storage, dependencies, and workload configuration.

In the **DevOps Orchestration Fundamentals** module, learners study how a cluster maintains desired state, performs self-healing, and diagnoses failures. This lesson focuses on identifying process failures, workload failures, and execution node failures, then determining which component is responsible for recovery and which conditions can prevent that process from completing.

## Learning Objectives

After this lesson, learners can:

- Distinguish between process/container failures, Pod/workload failures, and node failures.
- Explain the roles of the kubelet, restart policy, probes, and workload controllers in self-healing.
- Describe how Deployment/ReplicaSet, StatefulSet, Job, and DaemonSet react when a Pod fails.
- Explain how a disconnected node is detected and the conditions required for a workload to be recreated on another node.
- Distinguish automatic recovery from operations that require infrastructure or data intervention.
- Use status, Events, and logs to identify the failure layer and verify recovery results.

## 1. Three Failure Layers to Distinguish

Before taking action, identify which component is failing. A symptom such as an unresponsive application can originate from a process, a Pod, a node, or an external dependency.

| Failure Layer | Common Symptoms | Related Recovery Mechanism |
|---|---|---|
| Process/container | Process exit, deadlock, liveness failure, container restart | Kubelet and container runtime restart the container according to the restart policy |
| Pod/workload | Missing Pod, Pod Failed, fewer replicas than desired, Job failure | Controller creates a replacement Pod or retries the task according to policy |
| Node | Node heartbeat lost, NotReady/Unknown, MemoryPressure or DiskPressure | Node controller and kubelet handle node state; workload controller may create replacement Pods; infrastructure may require node repair/replacement |

The layers can cascade sequentially. For example, a disconnected node causes Pods on that node to no longer be confirmed healthy; after the detection and handling period, Pods belonging to a Deployment can be replaced on other nodes. Therefore, diagnostics must examine both workload status and node status.

## 2. Desired State and the Self-Healing Loop

Kubernetes operates on a declarative model. Operators describe the desired state, such as a Deployment requiring three replicas. Controllers observe the actual state and continuously take action to reduce the difference between the two states.

If a Pod is deleted or fails, the ReplicaSet notices that the number of managed Pods is lower than the requested replica count and creates a new Pod. If the new Pod has not yet been assigned a node, the scheduler finds a suitable node. The kubelet on the selected node then prepares the environment and starts the container.

```mermaid
flowchart TD
    A[Desired state: 3 replicas] --> B[Controller observes actual state]
    B --> C{Sufficient eligible Pods?}
    C -->|Sufficient| D[Continue monitoring]
    D --> B
    C -->|Insufficient| E[Create replacement Pod]
    E --> F[Scheduler selects node]
    F --> G[Kubelet and runtime start container]
    G --> H[Probes and status updated]
    H --> B
```

Self-healing is an iterative loop, not a one-time repair command. If the root cause still exists, the controller may keep creating new Pods only for those new Pods to fail again. For example, a non-existent image tag, a missing Secret, or an unmountable volume will not be resolved merely by creating more Pods.

## 3. Process Failures: Restarting a Container Within the Same Pod

When the main process terminates, the container runtime reports the container status to the kubelet. The kubelet handles restarting according to the Pod's `restartPolicy` and container state.

The three main restart policy values:

- `Always`: restarts the container whenever it terminates, regardless of exit code. This is the policy commonly used for Pods managed by Deployment, ReplicaSet, and StatefulSet.
- `OnFailure`: restarts the container when it terminates with a non-`0` exit code. Commonly used with Jobs that need to retry failed tasks.
- `Never`: does not restart the container within the same Pod after it terminates.

The restart policy applies to the containers in the Pod; it is not an independent policy per application container. When a container is restarted, the Pod object can still retain the same UID and name, while the restart count increases. Therefore, a container restart does not mean a new Pod was created.

### CrashLoopBackOff

If a container repeatedly starts and exits, the kubelet continues retrying with an increasing delay (backoff). `CrashLoopBackOff` is a container waiting state indicating that restarts are being delayed after repeated failures; it is not a separate Pod phase.

Common causes include:

- The application exits due to configuration errors or missing environment variables.
- Incorrect command/arguments or a missing binary.
- The container is OOMKilled due to exceeding its memory limit or the node running out of memory.
- The liveness probe fails repeatedly.
- The application cannot reach a required dependency and exits on its own.

When a restart loop occurs, examine logs from the previous run, the exit code, `lastState`, and Events. Increasing restart counts or deleting the Pod without fixing the root cause may only destroy diagnostic evidence.

### Role of the Liveness Probe

A process may still be running but deadlocked or no longer making progress. A liveness probe helps the kubelet detect conditions where restarting is considered the appropriate recovery action. When the probe fails consecutively up to the threshold, the kubelet terminates the container; the runtime starts it again according to the restart policy.

Liveness should check internal health that can be resolved by a restart. If liveness depends on an external database or API, a dependency outage can cause all replicas to restart simultaneously and worsen the incident. Readiness to receive traffic should be expressed via a readiness probe; long startup times should be protected by a startup probe.

## 4. Pod and Workload Failures: Controllers Create Replacement Replicas

When a Pod is deleted, marked Failed, or no longer exists, recovery depends on the controller that owns the workload.

### Deployment and ReplicaSet

A Deployment manages a ReplicaSet; the ReplicaSet maintains the declared number of Pods. If a Pod is deleted or fails, the ReplicaSet can create a new Pod to make up the count. The replacement Pod has a new name and UID, but is created from the ReplicaSet's Pod template.

Example of a Deployment requesting three replicas:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
```

If a Pod in the group is deleted, the ReplicaSet creates a replacement Pod to move back toward three replicas. The new Pod still has to go through scheduling, image pulling, volume mounting, and application startup; the controller does not guarantee the new Pod is immediately Ready.

### StatefulSet

A StatefulSet manages Pods with stable ordinal identities, such as `database-0`, `database-1`. When a Pod is deleted, the StatefulSet can recreate the Pod with the same ordinal and reattach the corresponding claim according to configuration. This preserves stable identity and storage binding, but does not automatically guarantee that the database has recovered data or is replicating properly.

With a StatefulSet, you must consider startup/shutdown ordering, volume topology, attach/detach behavior, and the stateful application's own recovery mechanisms. Do not delete or create database Pods arbitrarily without understanding quorum state, replication, and failover procedures.

### Job and Run-to-Completion Tasks

A Job manages Pods that perform finite work. If a Pod fails, the Job controller can create retry Pods according to the configured `backoffLimit` and `restartPolicy`. For tasks with side effects, the program must be idempotent or have progress tracking so that a retry does not create duplicate data or corrupt state.

### DaemonSet

A DaemonSet ensures Pods run on eligible nodes based on selectors and affinity. If a DaemonSet Pod is deleted on a still-active node, the controller can create a replacement Pod on that node. If a node fails, the DaemonSet does not move that node's Pod to become an extra replica on another node just to increase the total Pod count; when a new eligible node joins, the DaemonSet creates a Pod on the new node.

## 5. Node Failures: Detection, Isolation, and Replacement Workload Creation

A node can lose power, lose network connectivity, have its kubelet stop, have its runtime hang, or have an unresponsive operating system. The control plane needs to detect nodes that are no longer sending heartbeats or status updates.

General process:

1. The kubelet sends heartbeats and updates node status using the cluster's mechanism.
2. If the control plane does not receive updates within the configured timeout, the node can transition to `NotReady` or `Unknown`.
3. The node controller updates conditions and applies corresponding taints such as `node.kubernetes.io/not-ready` or `node.kubernetes.io/unreachable`.
4. Pods with matching tolerations can continue to exist for the configured duration; afterward, Pods may be evicted or deleted according to node handling rules.
5. For workloads with a controller maintaining replicas, the controller can create replacement Pods. The scheduler finds nodes that still meet the criteria and have sufficient resources to place the new Pods.
6. The kubelet on the target node starts the Pod; depending on the backend, volumes may need to detach from the old node before attaching to the new node.

```mermaid
flowchart TD
    A[Node loses heartbeat] --> B[Control plane detects NotReady/Unknown]
    B --> C[Node controller updates condition and taints]
    C --> D[Wait for toleration/eviction policy to handle Pods]
    D --> E[Workload controller creates replacement Pod]
    E --> F[Scheduler selects available node]
    F --> G[Kubelet prepares volumes and starts container]
    G --> H[Probes confirm Ready]
```

Important point: Kubernetes does not "live-migrate" a running process from the old node to a new node. It handles the old Pod according to node state and creates a new Pod from the workload declaration. In-memory data from the old process is not automatically transferred. Persistent data can only be reattached if the storage backend, access mode, topology, and detach/attach process allow it.

Node recovery has latency. The control plane needs time to detect the failure, wait out toleration/eviction policies, create a replacement Pod, find a suitable node, and prepare images/volumes/networking. Therefore, fast recovery requires sufficient replicas, headroom, distribution across multiple nodes/zones, and fault-tolerant dependencies.

## 6. Node Pressure and Eviction

A node does not have to lose connectivity to impact workloads. When memory or disk is nearly exhausted, the kubelet can detect resource pressure and perform eviction to protect the node.

Common conditions:

- `MemoryPressure`: available memory drops below the pressure threshold.
- `DiskPressure`: filesystem capacity, image filesystem capacity, or inodes are under pressure.
- `PIDPressure`: available process IDs on the node are under pressure.

The kubelet can evict Pods based on priority, usage relative to requests, and eviction criteria. An evicted Pod due to node pressure can be recreated by its controller on another node if it can be scheduled. However, if the cluster lacks capacity or all nodes experience the same pressure, the new Pod may remain Pending or be evicted again.

Eviction is a node-protection mechanism, not a way to increase capacity. You must address root causes such as memory leaks, uncontrolled log growth, insufficient ephemeral storage, misconfigured requests, or lack of node capacity.

## 7. Impact of Storage and Topology on Self-Healing

For stateless workloads, a replacement Pod can usually run on any node that satisfies scheduling conditions. For workloads using PersistentVolumes, recovery is more complex:

- A volume may only attach to one node at a time depending on access mode/backend.
- A volume may be bound to a specific zone, restricting the Pod to run only on nodes in that same topology.
- The backend may need time to detach from the old node before attaching to the new node.
- Some filesystems or databases require recovery after an abrupt process termination.
- If the volume or storage controller fails, creating a new Pod will not recover the data.

For databases, Kubernetes self-healing primarily recovers processes and Pods according to declarations. Data consistency, quorum, replication, and failover must be managed by the application or database system. A StatefulSet does not automatically turn a single database into an HA system.

Topology spread constraints, pod anti-affinity, and multiple replicas across different zones help reduce the risk that a single node/zone failure wipes out all copies. However, overly strict distribution constraints can prevent a replacement Pod from finding an eligible node. Availability requirements must be balanced with practical scheduling feasibility.

## 8. PodDisruptionBudget and Limits of Disruption Protection

A PodDisruptionBudget (PDB) sets a limit on the number of Pods that can be disrupted simultaneously by certain voluntary operations using the Eviction API, such as `kubectl drain`. PDBs help protect availability during node maintenance.

A PDB cannot prevent involuntary failures such as node power loss, kernel crashes, or network partitions. Nor does it replace the rollout strategy of a Deployment/StatefulSet; workload controllers use their own update strategy configurations. Thus, a PDB supports controlled maintenance, but is not a guarantee that replicas will always remain available during unexpected failures.

Example of a PDB keeping at least two Pods ready:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: catalog-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: catalog
```

If only two Pods are Ready, a drain operation can be blocked because no additional Pod can be disrupted while maintaining `minAvailable: 2`. You need headroom and a plan to replace Pods beforehand or increase replicas so maintenance can proceed.

## 9. Conditions for Successful Self-Healing

Self-healing requires multiple components working together. A controller can create a new Pod, but the Pod will only run when the conditions below are met.

| Condition | If Not Met | Example Checks |
|---|---|---|
| Control plane/API server operational | Controllers cannot observe or record new state | API server health, Events, controller status |
| Nodes have remaining capacity | Replacement Pod stays Pending | `Insufficient cpu/memory`, node Allocatable and requests |
| Image is accessible | Pod fails to start due to pull error | Image tag/digest, registry, imagePullSecret |
| Valid ConfigMap/Secret | Container cannot be created or application exits | Pod Events, keys, and namespace |
| Network/CNI operational | Pod sandbox or service connectivity fails | CNI logs, Pod IP, DNS, and network policy |
| Storage ready | Pod cannot mount volume or database fails to start | PVC/PV, attach/mount Events, and CSI logs |
| Appropriate probes | Pod is excluded from traffic or wrongly restarted | Startup/readiness/liveness events and endpoint semantics |
| Resilient dependencies | New Pod runs but application still cannot serve | Database, queue, DNS, external API, and circuit breaker |

If the node controller detects a failure but no node has enough resources left, the replacement Pod cannot run. Cluster Autoscaler can add nodes if configured and permitted by infrastructure; this mechanism is a separate scaling layer, not a built-in function of every workload controller.

## 10. Example: Observing a Self-Healing Pod

Suppose the `catalog` Deployment requires three replicas. Check the initial state:

```bash
kubectl get deployment catalog
kubectl get replicasets -l app=catalog
kubectl get pods -l app=catalog -o wide
```

Delete one Pod to observe the controller creating a replacement Pod in a lab environment:

```bash
kubectl delete pod <pod-name>
kubectl get pods -l app=catalog -w
```

The ReplicaSet will detect the missing replica and create a new Pod. The new Pod has a different name and a new UID. Observe the startup progress, the selected node, and the Ready state.

To inspect the controller and events:

```bash
kubectl describe deployment catalog
kubectl describe replicaset <replicaset-name>
kubectl describe pod <new-pod-name>
kubectl get events --sort-by=.lastTimestamp
```

This example simulates losing one Pod, not a node failure. In a production environment, do not delete Pods arbitrarily to test recovery without a controlled impact plan.

## 11. Diagnostic Workflow by Failure Layer

When a workload is not working, find the last stage that succeeded and the next layer that is blocked.

1. **Check the workload controller:** Does the Deployment/StatefulSet/Job declare the right replicas or completions? Did the controller create a replacement Pod?
2. **Check the Pod:** Is the Pod Pending, Running, Failed, or Terminating? Has the Pod been assigned a node? What is the Ready condition?
3. **Check the container:** Restart count, `lastState`, exit code, OOMKilled, probe failures, and logs from the previous run.
4. **Check the node:** Ready condition, MemoryPressure, DiskPressure, PIDPressure, capacity, and kubelet Events.
5. **Check dependencies:** Registry, ConfigMap, Secret, PVC, CNI, DNS, and external services.
6. **Check placement eligibility:** Do nodes have enough requests left, and do affinity/taints/topology allow the replacement Pod to run?
7. **Confirm recovery:** Is the new Pod Ready, has EndpointSlice been updated, and is the application serving real requests?

Commonly used commands:

```bash
kubectl get nodes
kubectl describe node <node-name>
kubectl get deployments,statefulsets,daemonsets,jobs -A
kubectl get pods -A -o wide
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c <container-name>
kubectl logs <pod-name> -c <container-name> --previous
kubectl get events -A --sort-by=.lastTimestamp
```

If an old Pod on a disconnected node still exists in the API, do not rush to create a standalone Pod with the same name or force-attach a volume to a new node. Determine the node status, eviction policy, owning controller, and volume state to avoid having two processes write data concurrently or operating outside the controller lifecycle.

## 12. What Kubernetes Does Not Self-Heal

Self-healing has a clear scope. Kubernetes can restart containers or create replacement Pods, but it does not automatically solve all application and infrastructure errors.

- **Logic bugs:** A bug that causes all replicas to return wrong results will persist after a restart.
- **Misconfigurations:** An invalid image, Secret, command, or endpoint will continue causing new Pods to fail.
- **Data loss:** Accidental deletion or corruption requires backup/restore and data recovery procedures.
- **External dependencies:** A broken database, DNS, API provider, or message broker requires its own HA/repair mechanism.
- **Physical node failure:** Kubernetes can mark the node unhealthy and replace Pods, but repairing or replacing the machine is typically handled by the cloud/provider or infrastructure management system.
- **Lack of capacity:** Controllers cannot create new physical resources without an autoscaler or infrastructure scaling operations.
- **Cluster/region-wide failure:** Outages in the control plane or shared storage/network can render all replicas unable to operate simultaneously.

Therefore, HA design must combine multiple replicas, failure domain distribution, capacity headroom, storage backups, dependency redundancy, monitoring, and incident response procedures.

## 13. Common Operational Mistakes

**Confusing container restarts with creating a new Pod.** A container can restart within the same Pod and retain the Pod UID. Check the restart count and Pod metadata to distinguish them.

**Assuming the scheduler moves Pods when a node fails.** The scheduler only assigns unscheduled Pods. Controllers and node handling mechanisms create the conditions for a new Pod to be scheduled; the old process is not live-migrated as-is.

**Only increasing replicas to handle failures.** If all Pods use a bad image, a missing Secret, or a broken dependency, increasing replicas increases the number of failures accordingly.

**Assuming PDB protects against node crashes.** A PDB primarily regulates voluntary disruptions through the Eviction API; involuntary failures can still take down multiple Pods at once.

**Assuming StatefulSet guarantees data safety.** StatefulSet preserves identity and claim bindings, but consistency, replication, and backups are the responsibility of the application/database and storage backend.

**Deleting Pods without checking volumes.** For stateful workloads, improper operations can cause attach conflicts or concurrent write risks. Inspect PV/PVC, node, and CSI status before intervening.

## 14. Self-Healing Design Principles

- **Declare desired state clearly:** Use the appropriate controller such as Deployment, StatefulSet, Job, or DaemonSet.
- **Distinguish restart from replacement:** Probes/restart policy handle containers; workload controllers maintain Pods; the node controller detects failed nodes.
- **Design probes for their intended purpose:** Startup protects initialization, readiness controls traffic reception, and liveness detects failures requiring a restart.
- **Maintain sufficient replicas and headroom:** Allow replacement Pods to be scheduled when a node or workload fails.
- **Distribute across failure domains:** Avoid placing all replicas on the same node or zone.
- **Protect stateful data:** Use appropriate storage, backups, replication, and application recovery procedures.
- **Control voluntary disruptions:** Use PDBs for drains and appropriate rollout strategies for updates.
- **Observe end-to-end:** Monitor nodes, Pods, containers, probes, Events, storage, networking, and dependencies.
- **Practice recovery drills:** Test Pod loss, node loss, dependency failures, and data restoration in controlled environments.

Kubernetes self-heals by keeping workloads close to their desired state: kubelet restarts containers, controllers create replacement Pods, and the control plane reacts when nodes lose connectivity. Understanding whether a failure lies at the process, workload, or node layer helps choose the right inspection mechanism and avoids expecting a single restart to fix every root cause. A system recovers reliably only with adequate capacity, appropriate storage and dependencies, and post-recovery observation and verification procedures.
