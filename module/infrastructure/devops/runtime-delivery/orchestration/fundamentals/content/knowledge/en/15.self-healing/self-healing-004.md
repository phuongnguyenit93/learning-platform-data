# Handling Disconnected Nodes When It Is Unknown Whether the Old Workload Is Still Running

## Why Is Node Disconnection a Dangerous Situation?

In Kubernetes, a Pod is assigned to a specific node, and the kubelet on that node is responsible for creating, monitoring, and terminating containers. When a node loses connectivity with the control plane, the API server no longer receives heartbeats or updated status from the kubelet. However, the control plane being unable to reach a node **does not prove the machine has shut down or that processes inside it have stopped**.

A node might have lost power, suffered an OS crash, or had its container runtime stop. But it could also merely be experiencing a network partition: the kubelet cannot reach the API server while the machine is still running, the application is still handling requests, and volumes are still being accessed. The control plane sees an unresponsive node, while clients or storage systems may still see the old workload.

This is especially critical for stateful workloads or tasks that cannot safely run in duplicate. If Kubernetes creates a replacement Pod on another node while the old process is still running on the isolated node, two processes may accept writes concurrently or execute the same job. For a database, this can cause split-brain and data corruption; for a Job, it can process a transaction twice.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand how Kubernetes detects unresponsive nodes, how taints and tolerations affect eviction, why a replacement Pod does not prove the old process has stopped, and how to coordinate fencing before recovering workloads with duplicate-execution risks.

## Heartbeat and Node Status

The kubelet periodically sends node status and renews a corresponding Lease object in the **kube-node-lease** system namespace. Leases provide a lightweight heartbeat signal so the control plane knows the kubelet is still active. The node controller in the control plane monitors heartbeats alongside node status.

When the heartbeat is not updated within the configured monitoring period, the control plane can transition the node's Ready condition to Unknown. If the kubelet explicitly reports the node is not ready, the condition can be False. Both states indicate the node cannot be treated as a normal place to run workloads, though the causes differ:

- **Ready=False:** the control plane received a status update indicating the node is not ready, for example the kubelet reported resource errors or node conditions.
- **Ready=Unknown:** the control plane has not received recent enough information to determine whether the node is still healthy; loss of communication is one possibility.

The node controller applies corresponding taints such as **node.kubernetes.io/not-ready** or **node.kubernetes.io/unreachable**. A taint with the NoExecute effect can cause Pods without a matching toleration to be evicted after the toleration period. Taints also prevent new workloads from being scheduled onto unsuitable nodes.

~~~mermaid
flowchart TD
    Kubelet[Kubelet on node] -->|Updates Node Status and Lease| API[Kubernetes API]
    API --> NC[Node controller monitors heartbeat]
    NC -->|Normal heartbeat| Ready[Node Ready]
    NC -->|Monitoring timeout exceeded| Unknown[Node Ready Unknown]
    NC -->|Node reports not ready| NotReady[Node Ready False]
    Unknown --> Taint[Apply unreachable taint]
    NotReady --> Taint2[Apply not-ready taint]
    Taint --> Evict[Taint-based eviction per toleration]
    Taint2 --> Evict
    Evict --> Controller[Workload controller reconciliation]
    Controller --> Replacement[Replacement Pod if needed and eligible]
~~~

The diagram illustrates the control flow at a conceptual level. Detection time, eviction rate, tolerations, and cluster policies affect when each step occurs. Most importantly: an unresponsive node status is evidence of lost communication, not definitive proof that all processes on the node have stopped.

You can inspect nodes and Leases with:

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get lease -n kube-node-lease <node-name> -o yaml
kubectl get events -A --sort-by=.lastTimestamp
~~~

The Lease has the same name as the node. The renewTime field helps check the last heartbeat timestamp recorded by the API server. If the node is unresponsive, that data may be stale; cross-check with infrastructure monitoring, the VM console, power management systems, or provider information.

## Taints and Tolerations Determine Eviction Timing

A taint is an attribute attached to a node to restrict Pods from being scheduled onto or continuing to run on the node. A toleration on a Pod indicates that the Pod accepts a specific taint. A toleration does not force a Pod to run on that node; it only allows the Pod to bypass the corresponding taint restriction.

Two common effects:

- **NoSchedule:** the scheduler will not place new Pods on the node unless the Pod has a matching toleration. Running Pods are not evicted solely because of this taint.
- **NoExecute:** Pods without a matching toleration can be evicted from the node; Pods with a toleration specifying tolerationSeconds are allowed to remain for the specified duration.

For not-ready or unreachable taints, Kubernetes typically automatically adds default tolerations with a 300-second duration to normal Pods when the DefaultTolerationSeconds admission plugin is enabled and no other configuration overrides it. Actual values depend on the version, control plane configuration, and tolerations declared in the Pod. Pods managed by a DaemonSet typically have indefinite not-ready/unreachable tolerations so agents can remain on nodes in these situations.

You can declare the toleration duration explicitly:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-worker
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-worker
  template:
    metadata:
      labels:
        app: catalog-worker
    spec:
      tolerations:
        - key: node.kubernetes.io/not-ready
          operator: Exists
          effect: NoExecute
          tolerationSeconds: 300
        - key: node.kubernetes.io/unreachable
          operator: Exists
          effect: NoExecute
          tolerationSeconds: 300
      containers:
        - name: worker
          image: registry.example.com/shop/catalog-worker:v1.2.0
~~~

This example allows the Pod to tolerate the two taints for up to 300 seconds before being evicted via taint-based eviction. It does not prove the old process has stopped after 300 seconds. When a node is merely network-partitioned, containers can continue running past this timeout.

Increasing tolerationSeconds helps avoid premature eviction in flaky network environments, but lengthens the time before workloads are replaced. Reducing the toleration duration helps controllers create replacement Pods sooner, but can increase duplicate-execution risk if the old node is still active. No single value fits every workload.

## What Happens to Pods When a Node Is Unresponsive?

A Pod already assigned to a node remains bound to that node. The scheduler does not simply move an existing Pod object to another node. A controller can create a new Pod when the old Pod is deleted or no longer meets the desired state, but behavior depends on the workload type and object state in the API.

Several developments may occur:

1. The node stops sending heartbeats; the control plane marks the node not ready or indeterminate.
2. The node controller applies not-ready or unreachable taints.
3. Pods with tolerations continue existing for the allowed period; Pods without tolerations or whose tolerations have expired can be evicted.
4. Once the old Pod is deleted from the API, the Deployment, ReplicaSet, StatefulSet, or Job controller can create a replacement Pod according to desired state and controller-specific rules.
5. The new Pod is scheduled onto another node if eligible.
6. If the old node is still running and has not been fenced, the old process may continue performing work while the replacement Pod has already started.

A Pod in the **Terminating** state also does not prove the process has stopped. When the kubelet is unreachable, the control plane cannot receive confirmation that containers have exited. Deleting a Pod object from the API cannot itself deliver a stop signal to a disconnected machine.

### Distinguishing Deployment, Job, and StatefulSet

| Workload Type | Behavior When Pod Is Deleted/Evicted | Risks to Consider |
| --- | --- | --- |
| Deployment / ReplicaSet | Controller tries to maintain desired replica count with new Pods | Old process may keep running and handle duplicate requests while node is isolated |
| Job | Job controller may create another Pod to complete the desired runs per policy | A task with side effects may run concurrently or execute twice |
| StatefulSet | Controller maintains Pod identity and ordering; replacing a Pod with the same ordinal requires handling old Pod state | Two processes with the same identity or accessing the same data can cause inconsistency |
| DaemonSet | Pods usually have special tolerations to remain on unavailable nodes | Agent may still exist on the node; check the actual node before assuming the agent has stopped |

With a StatefulSet, force-deleting a Pod on an unresponsive node is particularly sensitive. If the API object is deleted immediately and the controller creates a Pod with the same identity on another node, the old process may still be active. Kubernetes cannot verify that the old process has stopped simply by deleting an object. Confirm the node is shut down or fenced before force-deleting stateful Pods.

## Network Partitions and Split-Brain Risk

Loss of connectivity between a node and the control plane can be one-way or affect only certain network paths. For example:

- The kubelet cannot reach the API server, yet the application still reaches clients.
- The node can still access the storage backend while the control plane cannot reach the node.
- The node can communicate with some database replicas, but not others.
- The node is isolated from the cluster network, yet still has a route to external systems.

For stateless workloads, two replicas handling requests concurrently may be acceptable if the system is designed for multiple replicas, uses idempotency, and holds no critical local write state. For a database primary, singleton coordinator, or workload holding exclusive write rights, running two copies simultaneously can cause split-brain.

For example, a database primary on node A loses connectivity to the control plane, yet still accepts writes from some clients. An operator or data management system may decide to promote the replica on node B to primary. If node A has not been blocked from writing, two primaries can accept transactions concurrently. Having two Ready Pods or a successfully running new Pod does not resolve data conflicts.

~~~mermaid
flowchart TD
    subgraph CP["Control plane"]
        API[API server / controllers]
    end
    subgraph A["Node A network-partitioned"]
        Old[Old primary may still be running]
        OldStore[(Volume / data path)]
    end
    subgraph B["Node B still connected"]
        New[Replica promoted to new primary]
        NewStore[(Volume / data path)]
    end
    API -.->|Unreachable| Old
    API -->|Orchestrates failover| New
    Old -->|May still accept writes| OldStore
    New -->|Accepts new writes| NewStore
~~~

This is an example of the risk, not the inevitable outcome of every cluster. Replication protocols, quorum, storage fencing, and network architecture determine whether a system prevents two primaries.

## Fencing: Proving the Old Workload Can No Longer Mutate State

**Fencing** is the act of preventing an old node or process from continuing to access critical resources before allowing a replacement workload to operate. The goal is to turn the assumption "the node is probably dead" into verifiable proof that the old node can no longer perform dangerous operations.

Depending on the infrastructure, fencing methods include:

- **Power fencing:** powering off or resetting a physical machine via BMC/IPMI, or a virtual machine via hypervisor/cloud control plane APIs; verifying power-off state.
- **Storage fencing:** revoking volume access, detaching, or locking write paths from the old node using mechanisms supported by the storage backend. You must verify the operation took effect, not merely that a detach request was sent.
- **Network fencing:** blocking the old node from clients, replicas, storage, and critical write paths using independent network devices or systems.
- **Fencing token / epoch:** the data system or write-accepting service requires a token of a newer generation; any operations from an old primary carrying an old token are rejected.
- **Quorum and leader election:** the data system requires sufficient members to grant new leadership and rejects nodes no longer in the quorum. Verify that the actual protocol prevents stale leaders from continuing to write.

A distributed lock or lease alone may be insufficient if an old process pauses for a long time, loses connectivity to the lock service, yet still reaches the database or storage. A fencing token is effective when the target resource checks the epoch and rejects commands from an older holder. For databases, use HA/failover mechanisms supported by the database and operator; do not build promotion logic based solely on Pod state.

### Why RWO Does Not Replace Fencing

PersistentVolume access mode ReadWriteOnce (RWO) describes a volume that can be mounted read-write by one node at a time as supported by the driver. It is not a mechanism that proves the old process has stopped, does not guarantee all backends enforce fencing identically, and does not replace database-layer locks or quorum.

If the backend cannot confirm detachment from the old node, forcing a volume onto a new node can create concurrent write risks or corrupt the filesystem. ReadWriteOncePod (RWOP) restricts read-write volume access to a single Pod when supported by the driver, but CSI and backend behavior during node partitions still needs verification. Never treat an access mode as a standalone fencing solution.

## Procedure When You Do Not Know Whether the Old Node Is Still Running

When a node is unresponsive, separate infrastructure recovery from allowing the replacement workload to accept writes. A cautious procedure can follow these steps.

### 1. Determine Scope and Node Status

Collect node conditions, Lease, taints, Pods on the node, events, and monitoring signals. Identify which workloads are stateless, which are stateful, and which execute non-idempotent side effects.

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get lease -n kube-node-lease <node-name> -o yaml
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get events -A --sort-by=.lastTimestamp
~~~

Do not deduce that a node is powered off merely from Ready=Unknown or unresponsive Pods. Cross-check with the VM console, BMC, cloud provider, hypervisor, network, and storage systems.

### 2. Prevent New Workloads from Being Placed on Unreliable Nodes

The node controller typically applies taints when it detects a node is unavailable. Operators can check taints and scheduling status. If the node is still reachable and needs planned maintenance, you can cordon it to stop new Pods from being scheduled:

~~~bash
kubectl cordon <node-name>
kubectl describe node <node-name>
~~~

Cordon only marks the node unschedulable for new Pods; it does not stop running containers, isolate networking, or fence the node. On an already disconnected node, the command may not change actual state. Never treat cordon as a measure to block old processes.

### 3. Verify Processes and Choose a Fencing Method

Contact the infrastructure team or provider to confirm whether the machine is still active. For stateful workloads, identify the resources the old process can write to: volumes, database endpoints, message brokers, object stores, or external services.

Select appropriate fencing and confirm completion. For example, power fencing requires confirming the machine is powered off; storage fencing requires confirming the backend revoked write permissions for the old node; fencing tokens require confirming the write target rejects old epochs.

If you have not proven the old node is prevented from mutating state, do not promote a new replica or force-run another copy with the same exclusive write permissions.

### 4. Delete Pods or Create Replacements Only After Risk Assessment

For stateless workloads, controllers can create replacement replicas per eviction policy after old Pods are deleted. Still review side effects, in-flight tasks, and duplicate retry possibilities.

For StatefulSets, database primaries, singleton workers, or non-idempotent Jobs, confirm fencing and data state before deleting old Pods or allowing replacements to perform writes. Force delete skips waiting for kubelet termination confirmation:

~~~bash
kubectl delete pod <pod-name> -n <namespace> --grace-period=0 --force
~~~

This command only deletes the object from the API server immediately; it does not power off the machine and does not guarantee processes on a disconnected node have stopped. Use it only when there is evidence the old node cannot continue running or has been fenced per approved procedures.

### 5. Recover the Node and Verify Workloads

After networking, OS, kubelet, and runtime are restored, check node conditions, Lease, taints, old Pods, and volume attachments. If the node was manually cordoned and is eligible to receive workloads again, you can uncordon it:

~~~bash
kubectl uncordon <node-name>
kubectl get nodes -o wide
kubectl describe node <node-name>
~~~

Do not uncordon simply because the API server sees the node back. Confirm the node is stable, runtime and CNI/CSI are functional, data has no conflicting write states, and workloads are permitted to run on the node.

Finally, verify replacement Pods are Ready, Services have proper endpoints, databases have one valid primary, replication has caught up, and business data is consistent. Record detection, fencing, eviction, failover, and recovery times to improve runbooks.

## Does PodDisruptionBudget Prevent This Situation?

A PodDisruptionBudget (PDB) sets minimum availability or maximum disruption limits for a Pod group during supported voluntary eviction operations, such as controlled node drains. PDBs are useful during planned maintenance to avoid taking down too many healthy replicas simultaneously.

A PDB cannot keep a powered-off node running, cannot prove an old process has stopped, and is not a fencing mechanism. A node failure is an involuntary disruption; a PDB does not guarantee protection against node failures or split-brain. Therefore, PDBs complement availability design, but do not replace fencing, replication, and safe failover procedures.

## Designing Workloads to Tolerate Duplicate Execution Scenarios

Beyond Kubernetes orchestration, applications and data systems should have mechanisms to reduce harm if an old process continues running:

- **Idempotency key:** a request or task is identified by a stable key; repeated processing creates no extra business side effects.
- **Unique constraints or deduplication:** the data store rejects duplicate records or transactions based on business identifiers.
- **Leases and leader election:** identifies one entity allowed to coordinate work; must be combined with fencing to prevent an old leader from acting after losing ownership.
- **Fencing token/epoch:** each new leader gets a higher generation; write-accepting services reject old tokens.
- **Quorum replication:** only allows promotion when quorum and database consistency rules are satisfied.
- **Controlled at-least-once processing:** consumers accept the possibility of message redelivery and design idempotent handlers.
- **Separating read and write permissions:** only one primary or writer is granted write access; read replicas must not automatically become writers without going through the promotion procedure.

No single pattern fits every database or message broker. Use the HA mechanism supported by the product, test how it handles network partitions, and rehearse scenarios where the old primary cannot reach the control plane yet still accesses storage.

## Practice Scenario and Completion Criteria

Suppose a PostgreSQL StatefulSet has its primary on node worker-a and a replica on worker-b. Node worker-a stops sending heartbeats, and the operations team does not yet know whether the machine is powered off or merely lost connectivity to the control plane.

A practice procedure should check:

1. Determine whether worker-a shows Ready=Unknown or False, its latest Lease renewal time, and current taints.
2. List related Pods, PVCs, Services, and endpoints; verify whether the primary Pod is still recorded in the API.
3. Check from the infrastructure system whether worker-a is still running and can access storage.
4. If the node is still running but network-partitioned, perform fencing using the mechanism designed for the database before promoting the replica.
5. After fencing is confirmed, use the operator or database HA procedure to promote the replica and handle the old Pod according to product guidance.
6. Verify only one primary accepts writes, replication is stable, PVCs are attached properly, and the application accesses data normally.
7. Restore the old node to the cluster after checking runtime, storage, and data state.

### Completion Criteria

- Evidence exists of the old node's power state or fencing.
- No two processes simultaneously hold exclusive write rights.
- The replacement Pod is scheduled and reaches Ready.
- Volumes are attached to the right node with no signs of unsafe concurrent writes.
- The database or data system reports a valid topology, stable replication, and no split-brain.
- The application passes post-failover business checks.
- Events, logs, and handling timelines are saved for post-incident review.

## Operational Principles

- Treat Ready=Unknown as lost information about the node, not proof the node is powered off.
- Use heartbeats, Leases, Node conditions, taints, and events to understand failure detection progress.
- Read actual Pod tolerations; default durations can vary by cluster configuration and workload type.
- Understand that eviction and force delete act on API objects and do not directly prove old processes have stopped.
- For StatefulSets, database primaries, singleton workers, and Jobs with side effects, verify fencing before replacing or promoting.
- Do not treat cordon, PDB, or ReadWriteOnce as fencing mechanisms.
- Use power, storage, network, or application-level fencing suitable for your infrastructure.
- Design idempotency, quorum, and fencing tokens to reduce duplicate-processing risks.
- After recovery, verify both Kubernetes state and application-layer data consistency.

Kubernetes can detect unresponsive nodes, apply taints, evict Pods per tolerations, and create replacement workloads per desired state. However, the control plane cannot definitively deduce that old processes have stopped solely from lost heartbeats. Whenever there is a risk of two processes performing exclusive operations concurrently, fencing and data verification must precede allowing the replacement to become active. This is a critical condition for self-healing without turning a node incident into a data incident.
