# Connecting Orchestration to Distributed Systems Problems: Partial Failures and Disconnections

A Kubernetes cluster is a distributed system: the control plane, nodes, container runtimes, networking, storage, and applications run across different processes and machines. They coordinate by exchanging messages over a network and maintain separate pieces of state. Consequently, a cluster can encounter situations where one component keeps running while another has failed or become unreachable.

This is a **partial failure**. A node losing connectivity to the API server is not necessarily powered off; a Pod can keep running even though the control plane stops receiving heartbeats; the API server may temporarily be unable to persist state while existing containers continue serving. Under such conditions, observed state across different viewpoints can diverge temporarily.

Understanding this behavior helps operators interpret cluster state accurately, design safe rollouts and self-healing, handle discovery and storage during disconnections, and avoid having two replicas simultaneously write to the same data during a network partition.

## 1. An Orchestration Cluster Is a Distributed System

In a cluster, no single process directly sees and controls every action on every node. Each component handles one slice of responsibility and exchanges state via APIs or specialized protocols.

| Component | Role in the Distributed System | During Disconnection or Failure |
| --- | --- | --- |
| API server | Gateway for reading and updating Kubernetes objects | Clients, controllers, or kubelets cannot read/write state via API during outages |
| etcd | Durable state store for the control plane | Losing quorum prevents state-mutating operations from continuing safely |
| Scheduler | Picks nodes for unscheduled Pods | New Pods wait if the scheduler or API server is unavailable |
| Workload controller | Reconciles actual state against desired state | Creating, replacing, or updating workloads may slow down or pause |
| Kubelet | Executes and monitors Pods on a node | Local Pods may keep running, but status and control commands fall out of sync with control plane |
| Container runtime | Manages containers and processes on a node | Existing containers may keep running; creating or restarting containers fails if runtime fails |
| CNI and network data plane | Provisions Pod networking and forwards traffic | Some Pods or nodes may be unreachable even while Pods remain `Running` |
| CSI and storage backend | Provisions, attaches, and manages volumes | Pods may stall on mount, detach, or attach; data may become inaccessible |

These components operate asynchronously. A controller reads state at one moment, computes an action, and sends a request via the API server. Meanwhile, the node or application may already have changed. Messages can also arrive late, get retried, or be dropped.

Therefore, state shown in the API is reported and aggregated information from components, not an absolute instantaneous measurement of every process in the cluster.

## 2. Partial Failure vs. Total System Failure

**Total system failure** occurs when the entire system or service loses the ability to perform its primary function. **Partial failure** occurs when only some components, network links, or functions are affected. The rest may keep running and sometimes still serve a subset of requests.

Examples in a cluster:

- A worker node loses power: Pods on that node stop running, while other nodes and the control plane can continue operating.
- A worker node stays up but loses network connectivity to the control plane: applications on that node may continue serving local traffic, while kubelet cannot send heartbeats or receive API server updates.
- A network link between two zones fails: Pods within the same zone still communicate, while cross-zone traffic fails or sees high latency.
- A registry becomes unreachable: running containers keep serving, while new Pods or restarts requiring image pulls fail to start.
- Storage experiences an outage: processes may remain alive while volume reads/writes hang or fail.
- The API server cannot write to etcd due to quorum loss: the control plane cannot persist durable state updates; workloads running on nodes may continue if node-local dependencies remain available.

A localized fault can cascade into a wider outage. For example, a brief database outage causes readiness probes on many Pods to fail; the Service removes those Pods from endpoints; traffic concentrates onto the remaining Pods; the remaining Pods overload and also turn unready. This is why you must assess both the initial failure blast radius and cascading effects.

## 3. Network Disconnections and Uncertainty in Failure Detection

A **network partition** occurs when one group of components cannot exchange messages with another group, while each group may still be running. Causes include router errors, firewalls, CNI issues, broken cables, routing misconfigurations, DNS failures, or link outages.

A core principle of distributed systems is that when no response arrives, the sender generally cannot immediately conclude the peer is dead. The process may have exited, the host may be down, packets may be dropped, the network may be partitioned, or the response may just be delayed. A timeout sets a wait limit, not definitive proof of the root cause.

Kubernetes uses heartbeats and timers to detect nodes that stop reporting status. Kubelet updates Node status and renews its Lease object in the `kube-node-lease` namespace. The Node controller watches these updates; when no heartbeat arrives within the configured window, the node can be marked `Unknown` or `NotReady` and tainted with `node.kubernetes.io/unreachable` or `node.kubernetes.io/not-ready`.

This is an operational conclusion based on missing signals over a time window. It indicates the control plane cannot confirm node health—not that every process on that node has stopped.

### Scenario: Worker Loses Connectivity to the Control Plane

Suppose Pod `api-0` runs on worker A. Worker A loses its network path to the API server while retaining power, a working runtime, and reachability for some clients over another network path.

1. Kubelet cannot renew its Lease or update Node status.
2. The control plane receives no heartbeat within the failure-detection window and marks the node unready.
3. Pods on the node may be considered unavailable. After grace periods and according to applicable tolerations/policies, controllers may delete or replace workload-managed Pods.
4. The ReplicaSet can create a replacement Pod; the scheduler selects worker B and kubelet on B starts the new Pod.
5. Meanwhile, the old `api-0` on worker A can remain running if the node is powered on and the runtime did not stop the container. If the application still reaches some dependencies or clients, the old instance can keep processing requests.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant C as Control plane
    participant R as ReplicaSet controller
    participant S as Scheduler
    participant B as Worker B
    A->>C: Renew Node Lease / heartbeat
    Note over A,C: Network path is partitioned
    A--xC: Heartbeat and status updates fail to arrive
    Note over A: Old Pod may still be running
    C->>C: Mark node unready after timeout
    C->>R: Pod determined unavailable
    R->>C: Create replacement Pod
    C->>S: New Pod unscheduled
    S->>C: Bind new Pod to worker B
    C->>B: Kubelet receives new Pod
    Note over A,B: Two application processes may run simultaneously
```

Node detection timings, taints, evictions, and tolerations depend on cluster and Pod configuration. Certain workloads carry custom tolerations; for instance, Pods created by DaemonSets often tolerate unready-node taints. Never infer failover timing from a single assumed default timeout.

### Why Can Two Replicas Run Simultaneously?

The control plane must restore the declared Pod count. Yet during a network partition, the control plane has no direct way to kill the old process on node A. It can only update cluster state and spawn a new Pod on another node. Consequently, in some scenarios, both the old instance and the replacement can run concurrently.

For stateless services, two replicas serving at once is usually acceptable if the application handles requests independently and avoids duplicate side effects. For stateful workloads, two replicas both believing they own the data can cause concurrent writes, lost updates, or data corruption. This is the **split-brain** problem.

## 4. Control Plane and Data Plane Can Degrade Independently

When analyzing incidents, separate cluster management capability from traffic forwarding and workload execution.

| Situation | Control Plane | Data Plane / Workload | Common Consequence |
| --- | --- | --- | --- |
| API server temporarily unreachable by clients | Clients cannot submit management commands via API | Existing Pods may continue running and serving | Unable to create or update resources during outage |
| Scheduler stopped | Cannot schedule new Pods | Running Pods can still serve | New Pods wait in unscheduled state |
| One worker disconnected from control plane | Node and Pod status lags or flips unready | Containers on that worker may keep running | Replacement Pod may appear while old Pod is still alive |
| CNI or Pod network routing fails | Control plane may remain healthy | Some Pod-to-Pod or Pod-to-Service traffic breaks | Pods show `Running` while application cannot communicate |
| etcd loses quorum | API server cannot reliably execute state writes | Existing workloads on healthy nodes can continue | Administration, scheduling, and reconciliation are restricted |

Kubernetes' control plane uses etcd to persist cluster state. etcd relies on quorum: enough members must participate in consensus to accept changes. If etcd loses quorum, the API server cannot commit new state updates; recovery typically requires restoring quorum. This does not automatically kill running containers, yet it impairs cluster control and observability.

Conversely, the control plane can be healthy while the data plane network fails. Here, `kubectl get pods` may show Pods as `Running` while users cannot reach the application. Pod status, application status, and client connectivity are distinct signals.

## 5. Reconciliation Aids Recovery, Not Application Fault Tolerance

Kubernetes controllers run loops reconciling desired state against observed state. When drift appears and the control plane can process updates, controllers work to restore declared state. During API or network disruptions, actions are delayed and retried later.

Reconciliation has key characteristics:

- **Asynchronous:** there is no guarantee every component sees changes at the same time. A new Pod may exist in the API before the scheduler assigns a node.
- **Retryable:** an update request can fail transiently and be retried. Components must tolerate observing the same state repeatedly.
- **Desired-state oriented:** controllers keep adjusting, yet cannot fix underlying causes such as a broken router, unreachable registry, failed volume, or incompatible application code.
- **Dependent on observability signals:** `Ready` status, Node Leases, events, and metrics carry different latencies and scopes. No single signal describes full system health.

For example, a Deployment declares three replicas. If a Pod is deleted while the API server works, the ReplicaSet creates a replacement Pod. However, if remaining nodes are out of CPU, the scheduler cannot place it. If the image registry is unreachable, kubelet cannot pull the image. If CNI fails, containers may start without network service. A controller creating a Pod does not mean the service has recovered.

### Readiness and Liveness in a Distributed Environment

Readiness probes let Kubernetes stop sending new traffic to unready Pods through corresponding endpoints. They are useful when an application is still starting up or has lost a dependency needed to serve requests.

Liveness probes decide when kubelet should restart a container. If a liveness probe checks an external dependency such as a remote database, a network or database outage can cause fleets of healthy application processes to restart simultaneously. This adds load and prolongs outages.

Use readiness to represent traffic-serving ability; use liveness only to detect an unrecoverable process state that requires a restart. Startup probes protect slow-starting apps from premature liveness checks. Probe thresholds, timeouts, and intervals must account for normal latency as well as load spikes.

## 6. Discovery and Networking: Endpoints Can Lag Behind Pod Status

A Service provides a stable address for a group of Pods. EndpointSlices store matching endpoint addresses and readiness states; cluster networking components update forwarding rules based on those changes. DNS typically maps Service names to service addresses for clients.

When a Pod is replaced or readiness changes, several updates occur: the Pod reports status, the control plane updates EndpointSlices, node data planes apply rules, and clients or resolvers may still hold DNS caches. These steps do not necessarily finish together.

Thus, for a brief window:

- Clients may hold cached addresses or open connections to an old Pod.
- An EndpointSlice may have updated while a node's data plane has not applied it yet.
- A Pod is `Ready` while a specific network path is broken.
- DNS resolves successfully while TCP connections or application requests still fail.

Discovery answers "where is the service?"; it does not guarantee the network path is healthy or that the application will process requests successfully. Client applications still need timeouts, connection error handling, and reconnection logic.

## 7. Storage and the Risk of Split-Brain

For stateful workloads, creating a replacement Pod is more complex than spawning a stateless replica. A PersistentVolume may be tied to a specific zone or node; CSI must perform attach, mount, and detach operations per volume type. If an old node loses communication without actually powering off, the storage system may not confirm the volume has been released.

A new Pod may have to wait for the volume to detach from the old node before attaching to the new node. This protects data integrity on certain storage types. Never force-attach a single-writer volume to two nodes simultaneously, as two processes could corrupt the filesystem or application data.

Distinguish these mechanisms:

| Mechanism | What It Solves | Limitation to Remember |
| --- | --- | --- |
| StatefulSet | Stable Pod identity, creation/deletion ordering, and binding to stable volumes | Does not guarantee a single application writer or synchronized data |
| PersistentVolume and CSI | Provisions and attaches storage per storage backend policy | Does not prevent an isolated old node from writing during every partition |
| Readiness | Stops routing new traffic to unready Pods | Does not stop an old process isolated from the control plane |
| Lease or leader election | Helps peers coordinate leadership selection | An expired lease does not automatically block the old leader from writing to external systems |
| Fencing token or storage-layer locking | Prevents an old owner from writing after ownership transfers to a new owner | Must be properly supported by both application and storage system |

To prevent split-brain, stateful applications generally require a mechanism guaranteeing a single writer. One approach is a **fencing token**: each ownership grant carries a monotonically increasing generation number; the storage backend or write receiver rejects older tokens. Even if an old process stays alive, it cannot write after ownership transfers.

Quorum is also widely used in distributed databases to decide which partition may continue accepting writes. One side of a partition loses write eligibility when it lacks quorum. This is a deliberate trade-off to protect data consistency.

## 8. Designing Applications to Withstand Partial Failures

Orchestration can restart Pods, replace nodes, or adjust endpoints, yet applications must still handle communication faults. Practical guidelines:

1. **Set timeouts on every network call.** Never wait indefinitely on an unresponsive service. Base timeouts on latency budgets and end-to-end request deadlines.
2. **Retry with control.** Use exponential backoff and jitter so clients do not retry in lockstep. Cap retry counts and total retry duration; never retry endlessly.
3. **Design idempotent operations.** If a request may have succeeded while its response was lost, resending must not produce duplicate side effects. Use request IDs or idempotency keys for writes.
4. **Distinguish transient from permanent errors.** Timeouts or unavailable errors can be retried; authentication failures, invalid input, or misconfigurations must be handled differently.
5. **Contain failure propagation.** Circuit breakers, bulkheads, and concurrency limits prevent a failing dependency from exhausting all application resources.
6. **Handle reconnection safely.** After network recovery, clients may need to re-establish connections, re-authenticate, and resync state. Never assume old sockets or sessions remain valid.
7. **Protect writes on stateful workloads.** Use quorum, time-bounded locks with fencing, or storage consistency mechanisms; do not rely solely on an old Pod being marked `NotReady`.
8. **Support graceful shutdown.** Handle `SIGTERM`, finish or reject in-flight/new requests, close connections, and flush data within the allotted grace period.

These principles complement Kubernetes retries and reconciliation. Both sides must retry safely: controllers retry driving the cluster toward desired state, while applications retry communicating with dependencies.

## 9. Diagnosing Partial Failures in a Cluster

When a workload fails, determine the affected scope: a single Pod, a node, a network zone, a dependency, or the entire control plane. Then cross-check Kubernetes status against actual connectivity.

| Symptom | Possibilities to Examine | How to Check |
| --- | --- | --- |
| Node turns `NotReady` or `Unknown` | Node powered off, kubelet failing, or network to control plane interrupted | `kubectl describe node <node>`; inspect Node Lease in `kube-node-lease` and kubelet logs if node is reachable |
| Old Pod still running while replacement appears | Control plane lost contact with old node, yet process did not stop | Compare node, UID, creation time; verify old node and data access before allowing two replicas to write |
| Pod `Running` yet Service unreachable | Readiness, EndpointSlice, CNI, routing, NetworkPolicy, or application | Check `kubectl get pods -o wide`, `kubectl get endpointslices`, app logs, and test connectivity from multiple locations |
| New Pod stuck waiting to attach or mount volume | Volume still attached to old node, CSI error, or topology constraint | Check PVC/PV, Pod events, VolumeAttachments, and CSI logs |
| Cannot create or update resources | API server, etcd, authentication, or network path to control plane | Verify API reachability, events, and control plane health via appropriate admin tools |
| Containers restart en masse when a dependency slows | Liveness probe overly coupled to external service or timeout too short | Check probes, restart counts, app logs, and dependency latency |

A starting set of commands:

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl get lease -n kube-node-lease
kubectl get endpointslices -A
kubectl get pvc,pv
kubectl describe pod <pod-name>
```

These commands show state observed by the API server. If a node is isolated or the API server is unreachable, combine node-local logs, network metrics, CNI/CSI status, and client-side checks. Never conclude networking works solely because a Pod is in phase `Running`.

## 10. Comprehensive Scenario: Network Partition on a Stateful Workload

A two-member database StatefulSet is running. The worker hosting the primary loses connectivity to the control plane while retaining access to its volume and some clients. The control plane marks the node unready; the workload is recreated on another node. If the new member promotes itself to primary while the old member still accepts writes, data risks diverging.

Steps to evaluate in order:

1. Determine whether the old node is truly powered off or merely disconnected from the control plane. Never treat `NotReady` as sole proof that the old process stopped.
2. Verify that the database's leader election or quorum mechanism safely transferred write authority. Without quorum, writes may need to be rejected to protect data.
3. Verify that the volume has been safely released or detached before attaching to the new node per storage backend rules.
4. Use fencing or an equivalent mechanism to prevent the old primary from writing if it comes back.
5. After the network recovers, inspect logs, replication status, and consistency before returning the old node to service.

Kubernetes manages Pod lifecycles and resource attachment through its controllers. Transactional consistency and single-writer guarantees must still be enforced by the database, application, and storage layer.

## Self-Check

**Scenario 1:** A node transitions to `NotReady`, yet users can still reach the application running on that node. Do these two observations contradict each other? Why or why not?

**Scenario 2:** A ReplicaSet creates a replacement Pod on node B after node A loses heartbeats. Why should you check the old Pod on node A before letting both replicas write to the same data?

**Scenario 3:** All Pods are `Running`, yet clients in one network zone cannot reach the Service. Which layers should be inspected?

Suggested answers:

1. No contradiction. `NotReady` means the control plane stopped receiving node signals within the configured threshold; processes and some network paths on that node can remain functional.
2. Node A may simply be partitioned while the old Pod keeps running. Concurrent writes from two replicas can cause split-brain or data corruption; verify ownership, quorum, and fencing.
3. Inspect EndpointSlices and readiness, data plane/CNI, routing and NetworkPolicies, DNS if the Service name fails to resolve, and then connectivity and application logs from that client's zone.

When operating a cluster, treat partial failures and disconnections as normal operating conditions to plan for. Controllers can restore desired state once connectivity returns, yet overall correctness still depends on timeouts, retries, discovery, storage, and how applications protect data while components only see part of the system.
