# Distinguishing Process Restarts, Workload Replacement, and Rescheduling to Another Node

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, self-healing is the ability of Kubernetes and applications to react to failures and bring workloads back to their desired state. However, "restarting," "creating a replacement Pod," and "moving to another node" are three actions at different layers. Confusing them easily leads to wrong expectations about recovery time, data state, and service availability.

When a process inside a container exits, the kubelet can restart the container within the same Pod. When a Pod is deleted or lost, a controller such as a ReplicaSet or StatefulSet can create a new Pod to make up the replica count. An unscheduled new Pod will be assigned an eligible node by the scheduler; if the old node is no longer available, the Pod can be placed on another node. Kubernetes does not move memory and running processes from one node to another like a typical live-migration mechanism.

## 1. Three Levels of Recovery

| Action | Primary Component | What Is Recreated? | Pod Identity | When Does It Usually Happen? |
|---|---|---|---|---|
| Container restart | Kubelet and container runtime | Process/container inside the Pod | Keeps the same Pod UID; container gets a new container ID | Process exits, liveness probe fails, or runtime needs to restart the container |
| Pod/workload replacement | Workload controller such as ReplicaSet, StatefulSet, or Job controller | New Pod object from template or desired state | New Pod UID; name may be new or reused depending on the controller | Pod deleted, evicted, node lost, or replica count below desired |
| Placing Pod on another node | Scheduler coordinating with controller and kubelet | Unscheduled Pod is bound to a feasible node | New Pod has a new UID; nodeName may differ | Old Pod no longer exists/is released and cluster has another node meeting constraints |

These three actions can happen sequentially, though not always together. If a container crashes inside an existing Pod, the kubelet can restart the container without the controller creating a new Pod. If a Pod is deleted, the controller creates another Pod; the scheduler may place it on the same node or a different node. Only when the old node is unsuitable or unavailable does placement on another node become necessary.

~~~~mermaid
flowchart TD
    A[Failure detected] --> B{Pod object still exists?}
    B -->|Yes| C{Does container need restart?}
    C -->|Yes| D[Kubelet restarts container inside Pod]
    C -->|No| E[Pod keeps running or waits for recovery condition]
    B -->|No| F{Is there a controller maintaining workload?}
    F -->|No| G[No automatic replacement Pod]
    F -->|Yes| H[Controller creates new Pod per desired state]
    H --> I[New Pod has no node assigned]
    I --> J[Scheduler filters and selects node]
    J --> K[Kubelet on target node creates Pod sandbox and containers]
~~~~

## 2. Restarting a Container Within the Same Pod

A container restart is an action at the container level. The Pod object still exists with the same UID and usually keeps its Pod IP, volume mounts, and node placement. The container runtime creates a new container instance, so the container ID changes; the restart count is reflected in the container status.

The kubelet can restart a container in these situations:

- The process exits with a non-zero exit code or exits in a way handled by the restart policy.
- The liveness probe fails consecutively beyond the failure threshold.
- The startup probe fails beyond the threshold during initialization.
- The runtime or container environment encounters an error requiring container recreation.

The Pod's restart policy defines how container termination is handled:

| restartPolicy | General Behavior |
|---|---|
| Always | Kubelet restarts the container when it terminates, regardless of exit code; this is the default Pod value and the policy commonly used for Deployment/StatefulSet |
| OnFailure | Restarts the container when it terminates with an error |
| Never | Does not automatically restart terminated containers |

For workloads managed by a Deployment or StatefulSet, the Pod template typically must use restartPolicy Always. Jobs typically use OnFailure or Never depending on how task retries are designed.

A restart does not delete the Pod object. In-memory process data is lost; data in the container's writable layer may no longer exist after the container instance is replaced. Volumes attached to the Pod such as emptyDir persist across container restarts while the Pod remains alive. PersistentVolumes remain mounted per the Pod lifecycle and driver, unless another event detaches the volume.

A restart does not move the Pod to another node. The kubelet continues managing the Pod on the assigned node. If the node is no longer available, the kubelet cannot perform restarts on that node; Pod- and node-level recovery mechanisms are then required.

## 3. Liveness Probes and Process Restarts

A liveness probe tells the kubelet whether the process is still functioning according to internal criteria. When the probe fails consecutively past the failure threshold, the kubelet terminates the container. Then restartPolicy determines whether the container is restarted.

Liveness is suited for detecting deadlocks or unrecoverable internal states. It should not fail simply because an external database or API is temporarily unreachable; if all Pods restart simultaneously during a shared dependency outage, the system can fall into a restart storm.

A readiness probe has a different effect: when it fails, the Pod is marked not Ready to stop receiving normal traffic, but the container is not restarted. A startup probe protects the initialization phase; if startup fails beyond the threshold, the kubelet terminates the container.

~~~~yaml
containers:
  - name: api
    image: ghcr.io/example/api:1.0.0
    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
~~~~

In this example, startup has a longer budget for initialization attempts. Readiness removes the Pod from traffic when it cannot serve yet; liveness only requests a restart when the process state genuinely cannot make progress.

## 4. Controllers Replace Pods to Maintain Desired State

Kubernetes operates on a declarative desired-state model. Operators declare the replica count, image, and configuration; controllers continuously compare actual state with desired state and create or delete resources to close the gap.

For example, a Deployment requests three replicas. If one Pod is deleted, the ReplicaSet detects only two matching Pods remain and creates a new Pod. The new Pod has a different UID and is created from the Deployment's Pod template. It may be placed on the old node if that node is still available and meets constraints, or on another node if the scheduler selects one.

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/payments-api:2.0.0
          ports:
            - name: http
              containerPort: 8080
~~~~

If a Pod is deleted via the API, the ReplicaSet creates another Pod to maintain three replicas. If only a standalone Pod was created directly with kind Pod without a Deployment/ReplicaSet/StatefulSet behind it, Kubernetes does not automatically create a replacement Pod when that Pod is deleted.

Controllers only maintain objects and counts according to their rules. They cannot guarantee that the application inside processes requests correctly, that data is uncorrupted, or that external dependencies are ready. A new Pod can be created yet remain Pending, ImagePullBackOff, ContainerCreating, or NotReady.

## 5. Pod Replacement Differs from Container Restart

When a container restarts, the Pod UID and most Pod configurations stay unchanged. When a controller replaces a Pod, a new Pod object is created from the template and gets a new UID. With a Deployment, the Pod name usually differs because the ReplicaSet creates the Pod with a new suffix. With a StatefulSet, the new Pod may reuse the old ordinal name such as database-0, but with a new UID.

| Attribute | Container Restart | Pod Replacement |
|---|---|---|
| Pod UID | Unchanged | Changes |
| Container ID | Changes | Changes |
| Node placement | Keeps assigned node | Scheduler may select a new node |
| Pod IP | Usually preserved within the same Pod sandbox | Usually reallocated and may differ |
| Process memory | Lost | Lost |
| emptyDir | Usually retained while the Pod exists | New Pod gets a new temporary volume |
| PVC | Continues mounted to the Pod | Can be remounted if claim, topology, and access mode allow |
| Does controller need to create a new Pod? | No | Yes, if workload is managed by a controller |

Do not rely on Pod IP or container ID as persistent identifiers. Clients should access workloads via Service/DNS; stateful applications must use identity and volumes under an appropriate model.

## 6. Placing a New Pod on Another Node: What Does the Scheduler Do?

The scheduler only schedules Pods that have not yet been assigned a node. It filters out nodes that do not meet requirements, scores feasible nodes, and binds the Pod to the selected node. The scheduler does not take a running process and migrate its memory to another node.

When the old Pod has been deleted or a controller creates a replacement Pod, the new Pod has no node assigned. The scheduler can select another node based on:

- Available CPU and memory requests.
- Node selector, required node affinity, and taints/tolerations.
- Pod affinity/anti-affinity and topology spread constraints.
- Volume, zone, and storage topology constraints.
- Host ports, devices, or extended resources requested by the Pod.
- Scheduling policies and priority scores.

If no node meets the criteria, the Pod stays Pending with a FailedScheduling event. The mere existence of another node does not mean the Pod can definitely run there; the target node must satisfy all constraints.

~~~~mermaid
flowchart TD
    A[Controller creates replacement Pod] --> B[Pod has no nodeName]
    B --> C[Scheduler Filter]
    C --> D{Feasible node exists?}
    D -->|No| E[Pod Pending / FailedScheduling]
    D -->|Yes| F[Scheduler Score and select node]
    F --> G[Bind Pod to node]
    G --> H[Kubelet creates sandbox, mounts volumes, runs containers]
    H --> I[Startup and readiness probes]
    I --> J{Pod Ready?}
    J -->|Yes| K[Service adds endpoint to serving pool]
    J -->|No| L[Pod exists but does not receive traffic yet]
~~~~

## 7. What Happens When a Node Fails?

When a node loses connectivity to the control plane or the kubelet stops reporting status, the control plane can mark the node NotReady or Unknown. The node controller can add taints such as node.kubernetes.io/not-ready or node.kubernetes.io/unreachable. Pods with matching tolerations can remain for a certain duration; once the toleration expires and eviction conditions are met, Pods can be deleted/evicted from the node so controllers can create replacement Pods.

Kubernetes often automatically adds 300-second tolerations for not-ready and unreachable taints if a Pod does not declare different tolerations. Actual values can vary depending on configuration, version, and controller. Therefore, recovery after a node failure does not necessarily happen the moment a node loses its heartbeat; there may be a waiting window to avoid reacting to a brief network blip.

General flow:

1. The node fails to send heartbeats or status on time.
2. The control plane marks the node unavailable/unreachable.
3. Taints are applied and Pod tolerations are accounted for.
4. After the waiting window and eviction process, the old Pod is cleared from the node per control plane state.
5. The workload controller detects missing replicas and creates replacement Pods.
6. The scheduler finds another feasible node; the target node's kubelet creates the Pod and mounts volumes if possible.
7. Startup/readiness determines when the new Pod can serve traffic.

This is a multi-step process depending on API state, node controller, eviction, workload controller, scheduler, storage, and networking. If the old node is merely partitioned while its processes are still running, caution is required before creating a new replica for a stateful workload.

## 8. No Default Live Migration for Pods

Pods are not moved directly by Kubernetes from node A to node B along with RAM, process state, and open TCP connections. When a workload needs to run on another node, the system typically terminates or loses the old Pod, creates a new Pod, and reinitializes the application from its image, configuration, volumes, and persistent state.

This has several implications:

- In-flight requests may be interrupted; clients need safe retries.
- Open TCP connections, WebSockets, or gRPC streams may be closed.
- Process memory and data stored only in the writable layer may be lost.
- The application must recover state from a database, log, checkpoint, or PVC.
- The new Pod needs time for scheduling, image pull, volume attach/mount, and startup.

Some virtualization platforms offer live migration for virtual machines, but that is a hypervisor/VM-layer mechanism and not the default behavior of a Kubernetes Pod. If an application needs to hand off running tasks, checkpoint/resume or application-level handoff mechanisms must be designed.

## 9. Which Workload Controllers Can Create Replacement Pods?

| Controller | Workload Maintenance Behavior |
|---|---|
| Deployment/ReplicaSet | Maintains Pod replica count per template; replaces deleted Pods to reach desired replicas |
| StatefulSet | Maintains Pods with stable ordinals and identities; replacement Pod can reuse the ordinal name and corresponding PVC |
| DaemonSet | Ensures matching Pods run on selected nodes; when a new node joins, the controller can create a Pod on that node |
| Job | Creates Pods to complete the required number of successful runs per completions and retry policy |
| CronJob | Creates Jobs on a schedule; not a continuous service Pod replacement mechanism |
| Standalone Pod | Has no higher-level controller to create a new Pod when deleted |

Container restarts and Job retries are also not identical. The kubelet can restart containers within the same Pod according to restartPolicy; the Job controller can create another Pod when a Pod fails according to backoffLimit and Job policy. You must determine which layer is responsible for retries to avoid duplicate job execution.

## 10. Self-Healing Does Not Fix Every Type of Failure

Kubernetes can detect and replace certain failed resources, but it cannot infer how to fix every application or data bug.

Kubernetes can usually:

- Restart a container when the process exits or liveness/startup probes fail.
- Create a new Pod when a controller sees replicas below desired state.
- Place a new Pod on a feasible node when the Pod needs to be rescheduled.
- Remove unready endpoints from normal serving pools.
- Recreate Pods managed by DaemonSet/StatefulSet/Deployment per desired state.

Kubernetes does not automatically guarantee:

- Restoring deleted data or repairing a corrupted database.
- Fixing bugs that cause a process to crash immediately after every restart.
- Adding nodes if the cluster has no autoscaler or infrastructure lacks capacity.
- Transferring RAM and open connections to a new Pod.
- Ensuring a new Pod can mount a volume if the storage backend fails or topology is incompatible.
- Preventing split-brain in stateful applications if the application lacks quorum/fencing.
- Recovering external dependencies such as DNS, databases, partner APIs, or cloud services.

Self-healing must be paired with observability, backups, capacity planning, retry/idempotency, quorum, and operational procedures.

## 11. Readiness, Liveness, and Startup During Recovery

Probes govern how Kubernetes reacts to container status:

- Startup fails beyond threshold: kubelet terminates container; restart policy handles the next start.
- Liveness fails beyond threshold: kubelet terminates container to restart it.
- Readiness fails: container keeps running, but the Pod is not Ready and its endpoint is not used for normal traffic.

Do not use readiness as a restart signal. If a Pod cannot serve because the database is under maintenance, readiness can turn false to stop traffic; liveness should still pass if the process is functioning properly and can recover once the database returns.

When a new Pod is created, a startup probe can protect a long data recovery or initialization phase. Only after startup succeeds do readiness and liveness begin. Readiness should turn true only after the application is truly ready to serve; it should not return Ready just because the port is open if the application is still replaying logs or joining quorum.

## 12. Impact of Volumes When a Pod Moves Nodes

For Pods using emptyDir, data is tied to the Pod and node; a new Pod does not inherit the old emptyDir contents. With a PVC, a new Pod can remount the persistent volume if the driver, access mode, topology, and backend allow it.

Points to check:

- **ReadWriteOnce (RWO):** the volume is typically mounted read-write on one node at a time; this does not necessarily restrict it to a single Pod if Pods are on the same node and the driver supports it. When moving nodes, the volume may need to detach from the old node before attaching to the new node.
- **ReadWriteMany (RWX):** the backend supports mounting read-write from multiple nodes; the filesystem or application still must handle concurrency and locking.
- **ReadOnlyMany (ROX):** the volume can be mounted read-only on multiple nodes if supported by the driver.
- **ReadWriteOncePod (RWOP):** restricts the volume to being mounted read-write by a single Pod in the cluster depending on CSI and Kubernetes version support.

If the old node is unresponsive, the detach operation may be delayed or require the storage provider's fencing procedure. Do not force-attach the same block volume to a new node when the old node may still be writing; two nodes writing concurrently to a filesystem that does not support multi-writer can corrupt data.

For PVs with zone topology, the scheduler must select a node in a region that can access the volume. If nodes only remain in another zone, the Pod may stay Pending even with plenty of CPU and memory. Pod self-healing cannot physically move data to another zone unless the storage system has corresponding replication or failover capabilities.

## 13. StatefulSet: Stable Identity Does Not Automatically Guarantee Data

StatefulSet is suitable for workloads requiring ordinals, network identity, and dedicated PVCs. If Pod database-1 is lost, the StatefulSet controller can create a new Pod database-1. The new Pod gets a new UID, but keeps a stable name/ordinal and typically references the corresponding PVC.

Reusing the PVC helps the application recover data, but does not prove data consistency. The database must replay logs, verify replication status, participate in elections, or perform recovery according to its protocol. If the old volume is still attached to a failed node, confirm detach/fencing before starting a new writer.

A StatefulSet also does not automatically replace consensus mechanisms. If a three-member cluster has only one reachable member left, creating a fourth Pod or restarting a member will not necessarily restore quorum. You must follow the database's membership and recovery procedures.

## 14. PDBs and Disruption Types

A PodDisruptionBudget (PDB) limits the number of available Pods that can be disrupted by certain voluntary disruption operations using the Eviction API, such as kubectl drain. PDBs help enable controlled node maintenance, but do not prevent all incidents:

- Node crashes or power outages are involuntary disruptions.
- Node-pressure evictions by the kubelet are not blocked by PDBs.
- Process errors and liveness restarts are not evictions protected by PDBs.
- Directly deleting Pods via operations that bypass the Eviction API may not respect PDBs.

Example PDB for a three-replica service:

~~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: payments-api
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: payments-api
~~~~

This PDB requires keeping at least two Pods available for supported evictions. It does not create new replicas, add capacity, or guarantee the remaining two Pods are on two independent nodes. Combine PDBs with topology spread, anti-affinity, and an appropriate replica count.

## 15. Spreading Replicas So One Node Failure Does Not Take Down the Entire Service

If all replicas sit on the same node, a node failure can take down the entire workload's serving capacity. Topology spread constraints can be used to distribute Pods across nodes or zones:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: payments-api
      containers:
        - name: api
          image: ghcr.io/example/payments-api:2.0.0
~~~~

With three replicas and enough nodes, the constraint above tries to spread Pods evenly by hostname. If no eligible node exists, a Pod can remain Pending due to DoNotSchedule. Choose whenUnsatisfiable according to availability and capacity requirements; strict spreading can prevent scheduling when the cluster lacks nodes.

## 16. Eviction, Drain, and Node Failure Differ

| Scenario | Who Initiates? | Goal | Does PDB Apply? |
|---|---|---|---|
| Liveness restart | Kubelet | Restart an unhealthy container | No |
| Pod deleted and replaced by controller | API/controller | Bring replicas back to desired state | Direct deletion does not inherently go through PDB |
| Node-pressure eviction | Kubelet | Free resources to protect the node | No |
| kubectl drain | Operator via Eviction API | Controlled node maintenance | Yes, per Eviction API rules |
| Node loses connectivity | Node/control plane controllers | Detect failed node and handle Pods after thresholds/tolerations | Does not protect against node failure |

Draining a node proactively marks the node unschedulable and evicts Pods procedurally. If a PDB forbids eviction, the drain can be blocked or forced to wait. A node failure gives no opportunity to wait for graceful application shutdown on the node; the control plane must handle the unreachable node state and avoid creating new replicas too early when the old node might merely be partitioned.

## 17. Force Delete and the Risk of Two Instances Running Simultaneously

When a node is unresponsive, deleting a Pod with force delete can remove the API object without confirming the old process has stopped on the node. The controller can then create a replacement Pod. If the old node is actually still running while network-isolated, two instances can coexist.

For stateless workloads, this situation can cause duplicate requests or repeated job processing. For databases or workloads writing to volumes, the risk is greater: two writers can operate on the data or storage concurrently. Fencing, leases/epochs, single-writer mechanisms, and safe storage detach procedures are required before force-deleting.

Force delete is not a standard way to speed up self-healing. Before using it, verify the node has shut down or the old process can no longer write, and understand the consequences for volumes and data.

## 18. HPA and Cluster Autoscaler Do Not Replace Self-Healing

The Horizontal Pod Autoscaler adjusts replica counts based on metrics and scaling targets. It does not fix a crash-looping Pod, recover data, or move processes to another node. The Deployment controller remains responsible for maintaining replicas; HPA changes the desired replica count.

Cluster Autoscaler or node provisioning mechanisms can add nodes when Pods are Pending due to lack of capacity and the cluster is configured to support it. It does not guarantee every Pending Pod will be resolved: affinity constraints, quotas, zones, storage topology, or instance types may lack suitable nodes.

Infrastructure provider node auto-repair can replace faulty nodes, but that is an infrastructure-layer mechanism. Kubernetes still needs workload controllers, the scheduler, storage, and networking operational for new Pods to recover.

## 19. Monitoring the Self-Healing Process

To know whether a workload has truly recovered, monitor objects, containers, and serving capability:

| Signal | What to Verify |
|---|---|
| Pod UID and restartCount | Was it a container restart or was the Pod replaced? |
| Container ID and Last State | Why did the process terminate? Was there OOMKilled or probe failure? |
| Pod phase and conditions | Is the Pod Pending, Running, Ready, or Failed? |
| NodeName | Which node was the new Pod placed on? |
| Events | Are there FailedScheduling, FailedMount, FailedAttachVolume, eviction, or image pull errors? |
| Desired/current/ready replicas | Has the controller created enough Pods and how many can serve? |
| EndpointSlice | Has the new Pod been published as a Ready endpoint? |
| Volume attachment | Has the volume detached from the old node and attached/mounted on the new node? |
| Application metrics | Have error rates, latency, and throughput returned to normal? |

Seeing a Pod in Running state is not enough to conclude the service has recovered. The Pod might not be Ready, the application might not have joined quorum, or the Service might not yet have appropriate endpoints.

## 20. Inspection Commands at Each Layer

~~~~bash
# View Pods, nodes, IPs, and restart counts
kubectl get pods -l app=payments-api -o wide

# View UID, nodeName, and container states
kubectl get pod <pod-name> -o yaml

# View restart reason, probes, and Events
kubectl describe pod <pod-name>

# View current container logs
kubectl logs <pod-name> -c api

# View previous run logs after container restart
kubectl logs <pod-name> -c api --previous

# View desired/current/ready replicas
kubectl get deployment payments-api
kubectl get replicasets -l app=payments-api

# View node status
kubectl get nodes -o wide
kubectl describe node <node-name>

# View Service endpoints
kubectl get endpointslice \
  -l kubernetes.io/service-name=payments-api -o yaml

# View related PVCs and PVs
kubectl get pvc -A
kubectl get pv

# View recent events
kubectl get events -A --sort-by=.lastTimestamp
~~~~

To distinguish a restart from a replacement, compare Pod UIDs before and after the incident. If the UID stays the same while restartCount increases and container ID changes, it is typically a container restart. If the UID changes, the controller created a new Pod object. To know whether the Pod moved nodes, compare spec.nodeName between the old Pod and the new Pod.

## 21. Workflow for Investigating a Self-Healing Incident

1. **Determine the scope:** One container, one Pod, one node, or multiple replicas failing together?
2. **Check identity:** Did the Pod UID change; did restartCount increase or did the controller create a new Pod?
3. **Find the initial cause:** Process exit, liveness/startup probe, OOM, node pressure, node unreachable, or deletion operation?
4. **Check the controller:** Are desired replicas maintained; did ReplicaSet/StatefulSet create a replacement Pod?
5. **Check scheduling:** Which node was the new Pod bound to; if Pending, read FailedScheduling and check resources/affinity/taints/volumes.
6. **Check storage/network:** Is the volume attached/mounted; are Pod IP, DNS, Service, and NetworkPolicy working?
7. **Check readiness:** Is the new Pod Ready and present in EndpointSlice?
8. **Verify business behavior:** Are real requests, latency, error rate, queues, and data normal?
9. **Check duplicate-instance risk:** Especially when the old node was partitioned or force delete was used; verify fencing and write permissions.

Do not simply increase replicas or repeatedly delete Pods if the root cause is a bad image, wrong secret, unmountable volume, or application crashing immediately on startup. Those actions may create more Pods without returning the workload to a healthy state.

## 22. Scenario: Container Crashes While Pod Remains

A Deployment has three replicas. The container process in Pod A exits with a non-zero exit code. The kubelet records the terminated state and applies restartPolicy Always. A new container is created inside the same Pod; the Pod UID stays unchanged, and restartCount increases. Once the container finishes starting and readiness succeeds, the Pod resumes receiving traffic.

In this scenario, the controller does not need to create a new Pod because three Pod objects still exist. The scheduler does not participate because the Pod is already assigned to a node. If the cause is a bug making the process exit immediately, the container can enter CrashLoopBackOff; you must fix the application or configuration cause rather than expecting restarts to fix it automatically.

## 23. Scenario: Node Lost and Pod Placed on Another Node

A Deployment has three replicas across three nodes. Node A loses power. The control plane receives no heartbeat, marks the node unavailable, and processes taints/tolerations according to configuration. Once the old Pod is cleared from managed state, the ReplicaSet creates a replacement Pod. The scheduler selects node B, which has sufficient resources and satisfies affinity. Node B's kubelet pulls the image, creates the sandbox, mounts volumes, and runs the container. The readiness probe succeeds only after the API finishes initializing.

During the wait window, the number of Ready replicas can drop to two. If there is no capacity on nodes B/C, the new Pod remains Pending. If the Pod uses a PVC tied to zone A, volume topology can prevent the Pod from running on a node in another zone. If storage supports cross-zone replication/failover, it must be executed according to backend policy.

## 24. Key Takeaways

- Container restarts occur inside the same Pod; Pod UID usually stays unchanged, container ID changes, and restartCount increases.
- Readiness failures only remove the Pod from normal traffic; liveness/startup failures exceeding thresholds can cause the kubelet to restart the container.
- Controllers such as ReplicaSet/StatefulSet create replacement Pods to maintain desired state; the new Pod gets a new UID.
- An unscheduled new Pod will be assigned a suitable node by the scheduler; the scheduler does not live-migrate running processes.
- Node failures can require detection, tainting, toleration, and eviction time before a replacement Pod is created.
- Standalone Pods without a workload controller are not automatically recreated after deletion.
- PVCs can be remounted on another node if access mode, topology, CSI, and backend allow; emptyDir does not carry data to a new Pod.
- PDBs help limit voluntary evictions via the Eviction API, and do not prevent node failures, liveness restarts, or node-pressure evictions.
- HPA changes replica counts; Cluster Autoscaler adds nodes when configured; neither replaces controller self-healing or backups.
- A Running Pod does not mean the workload has recovered; verify Ready status, EndpointSlice, storage, networking, and business metrics.

By accurately distinguishing container restarts, Pod replacement, and scheduling a new Pod onto another node, operators can pinpoint which component is recovering, estimate downtime, and protect data during process crashes, Pod deletions, or node failures.
