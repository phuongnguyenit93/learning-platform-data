# Evaluating Startup, Shutdown, and Replacement Order of Stateful Groups

A stateful application group typically consists of multiple interdependent processes. For example, a database cluster may have a node that initializes data, a node holding the primary role, and replicas that follow. Components need stable identity, per-member attached volumes, and proper startup or shutdown procedures to prevent data loss or two processes concurrently writing to the same state.

Kubernetes StatefulSet provides stable Pod identity, controllable creation/deletion ordering, and per-ordinal volume claims. However, StatefulSet ordering only orchestrates Pod lifecycles according to declared rules. It does not inherently understand primary/replica roles, create quorum, guarantee data is synchronized, or replace database failover mechanisms.

To properly evaluate startup, shutdown, and replacement order, examine three layers simultaneously: **Kubernetes orchestration mechanisms**, **how the application joins/leaves the cluster**, and **the storage data lifecycle**.

## 1. Why Does Lifecycle Ordering Matter?

For stateless applications, a new Pod can typically start serving requests as soon as configuration and network connectivity are ready. For stateful applications, each member may hold a portion of data or have a distinct role. Starting out of order can cause dependent members to connect to an unready node; stopping out of order can break quorum or sever connections during incomplete transactions.

Consider a three-member database cluster:

- `db-0` initializes the cluster or serves the initial coordination role.
- `db-1` and `db-2` join the cluster and synchronize data from existing members.
- Clients only send writes to the member holding the primary or leader role.

When creating a new cluster, the application may require one member to initialize first before others join. When stopping the cluster, clients and workers should be stopped first, followed by replicas, and finally the primary according to database procedures. When replacing a failed Pod, the application must determine which data the new member is using, whether it needs to catch up logs, and when it is allowed to receive traffic.

Kubernetes can control when the next Pod is created, but the application must provide accurate readiness signals and handle graceful shutdown.

## 2. StatefulSet Provides Stable Identity

### 2.1. Ordinals and Pod Names

StatefulSet assigns each Pod an ordinal starting at `0`. With a StatefulSet named `db` having three replicas, the Pods are typically named:

```text
db-0
db-1
db-2
```

The ordinal is part of the Pod's identity. When Pod `db-1` is deleted and recreated, the replacement Pod retains the name `db-1` and ordinal `1`, even though the new Pod's UID differs from the old Pod's UID. Thus, the application can bind member roles or configurations to a stable identity.

Stable identity does not mean the Pod always stays on the same node. The scheduler may place the replacement Pod onto a different node if constraints and resources allow. The Pod's IP address can also change; applications should use DNS/service discovery rather than hardcoding IPs.

### 2.2. Headless Service and Stable DNS

StatefulSet usually references a headless Service via `spec.serviceName`. A headless Service does not allocate a virtual ClusterIP; DNS can return Pod endpoint addresses. A Pod can be reached by a name like:

```text
db-0.db-peer.data.svc.cluster.local
db-1.db-peer.data.svc.cluster.local
db-2.db-peer.data.svc.cluster.local
```

The exact name depends on the StatefulSet name, governing Service, namespace, and cluster domain. The application uses this DNS identity to locate members, while EndpointSlice and DNS update based on endpoint status.

### 2.3. Dedicated Volume Claim per Pod

`volumeClaimTemplates` allows StatefulSet to create a separate PersistentVolumeClaim for each ordinal. For example, `db-0` gets its own claim, `db-1` gets its own claim, and `db-2` gets its own claim. When a Pod is replaced, the corresponding claim can be reattached so the new Pod continues using that ordinal's data.

This differs from a temporary directory inside a container. Data in a container's writable layer is typically lost when the container is recreated; a PVC can persist independently of the Pod lifecycle according to storage policies.

## 3. OrderedReady and Parallel Determine Pod Creation/Deletion Order

StatefulSet has a `podManagementPolicy` field with two main values:

| Policy | Pod Creation | Scale Down | Characteristics |
| --- | --- | --- | --- |
| `OrderedReady` | Creates sequentially in ascending ordinal order; waits for the preceding Pod to be Running and Ready before creating the next | Deletes in descending ordinal order; waits for higher-ordinal Pods to terminate before continuing | Suitable when the application needs ordered startup and shutdown |
| `Parallel` | Can create required Pods concurrently without waiting for each Pod to become Ready in sequence | Can terminate scaled-down Pods concurrently | Suitable when the application self-manages cluster join/leave and does not need Pod ordering |

`OrderedReady` is the default value. It is helpful when members have clear dependencies, though it can block creation or updates if one Pod fails to reach Ready. `Parallel` shortens scaling time, but the application must tolerate members starting or stopping nearly simultaneously.

`podManagementPolicy` adjusts Pod management behavior during scaling; it does not replace `updateStrategy`. When updating the template via `RollingUpdate`, StatefulSet still applies the descending ordinal update sequence and waits for updated Pods to become Ready, even when `podManagementPolicy` is `Parallel`.

Condensed example:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: db
spec:
  serviceName: db-peer
  replicas: 3
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: db
  template:
    metadata:
      labels:
        app: db
    spec:
      containers:
        - name: database
          image: example/database:1.0
          ports:
            - name: peer
              containerPort: 7000
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 20Gi
```

This configuration illustrates StatefulSet structure. You need the `db-peer` Service, an appropriate StorageClass, and a database image implementing initialization, cluster join, health checks, and shutdown. This YAML alone does not create replication or configure a database cluster.

## 4. Evaluating Startup Order

### 4.1. Sequence with OrderedReady

Suppose a StatefulSet has three replicas and uses `OrderedReady`:

1. The controller creates `db-0`.
2. Kubernetes waits for `db-0` to reach Running and Ready state.
3. Once `db-0` is Ready, the controller creates `db-1`.
4. Once `db-1` is Ready, the controller creates `db-2`.
5. The group is considered ready by Pod status once required conditions are met.

The Ready state must reflect that the member can genuinely participate in serving its role. If the readiness probe only checks whether the process is alive, `db-1` could be marked Ready before finishing data synchronization. StatefulSet would then create `db-2` prematurely before the application is functionally ready.

### 4.2. Startup Probes and Readiness Probes

Startup probes give applications with long startup times room to initialize. While a startup probe has not yet succeeded, kubelet does not apply liveness/readiness checks in the usual way. Readiness probes indicate whether a Pod can receive traffic or join a backend group.

For databases or distributed systems, readiness may need to check:

- The process has started and loaded configuration.
- The volume is mounted and required data has been opened.
- The member has connected to required peers.
- Recovery or data synchronization has met minimum thresholds.
- The member's current role is appropriate for receiving the corresponding traffic type.

Do not make readiness depend on every external service in a way that marks all Pods NotReady when a non-essential dependency fails. Probes must accurately reflect the serving contract and have appropriate timeout, period, and failure threshold settings.

### 4.3. OrderedReady Can Block Scale Up

If `db-1` starts but fails to become Ready, a StatefulSet with `OrderedReady` will not proceed to create `db-2` in the normal sequence. This prevents cascading startups when a prior member is unready, but it can also stall rollouts or scale-ups.

When encountering this situation, inspect Pod `db-1`, events, logs, volume attach/mount, peer DNS, readiness probes, and recovery status. Repeatedly increasing replicas or deleting Pods usually does not solve the root cause.

### 4.4. When to Choose Parallel?

`Parallel` is suitable if the application has bootstrap and membership mechanisms independent of ordinal order, can start multiple members simultaneously, and handles election/quorum itself. It is also useful when Pods are independent stateful workers, each holding its own shard or partition, and the application manages data distribution.

Parallel does not mean Pods will become ready simultaneously or be placed on the same node. The scheduler still places each Pod according to resources, affinity, topology, volumes, and other policies. Parallel only removes StatefulSet's Pod ordering constraint.

## 5. Evaluating Shutdown Order

### 5.1. OrderedReady Scales Down in Reverse Order

With three Pods `db-0`, `db-1`, `db-2`, scaling down from three replicas to one under `OrderedReady` causes the controller to terminate `db-2` first, wait for it to finish terminating, and then terminate `db-1`. `db-0` continues running.

Reverse ordering typically suits ordinal-based groups where later members may depend on earlier ones. However, the application still needs its own cluster-leave procedure: the replica must stop accepting writes, finish or cancel work, close peer connections, and notify remaining members before exiting.

### 5.2. Graceful Termination

When a Pod is requested to terminate, Kubernetes starts the `terminationGracePeriodSeconds` timer (typically 30 seconds by default unless configured otherwise). Kubelet runs the `preStop` hook if present, then sends a termination signal to the container's main process, usually `SIGTERM`. When the grace period expires, processes that have not exited may be forcefully killed with `SIGKILL`.

Stateful applications should handle shutdown in steps:

1. Stop accepting new requests or tasks.
2. Withdraw from service discovery or mark themselves as no longer receiving traffic if required by the architecture.
3. Complete in-flight transactions or roll back per application rules.
4. Send cluster-leave notifications, step down as leader, or transfer roles if necessary.
5. Flush required data and logs, close connections, and release locks.
6. Exit before the grace period expires.

Example configuration:

```yaml
spec:
  terminationGracePeriodSeconds: 90
  containers:
    - name: database
      image: example/database:1.0
      lifecycle:
        preStop:
          exec:
            command: ["/app/bin/prepare-shutdown"]
```

`90` seconds is merely an example. Measure actual shutdown times and verify whether the hook is idempotent. Both `preStop` and waiting on TERM consume the grace period; a hook that runs too long can leave the process without enough time to finish shutting down.

### 5.3. Scale Down Differs from Deleting the StatefulSet

When scaling down a StatefulSet, `OrderedReady` enforces Pod termination in descending ordinal order. However, directly deleting the StatefulSet object does not guarantee Pods will be terminated in that exact order.

If you need to stop the group in a safe order, scale `replicas` down to `0`, wait for Pods to terminate per the defined workflow, verify the application has stopped cleanly, and only then delete the StatefulSet. Do not assume `kubectl delete statefulset` automatically performs an ordered shutdown for the entire group.

### 5.4. PDB Does Not Replace Shutdown Procedures

PodDisruptionBudgets limit certain voluntary disruptions via the eviction API. A PDB is not an application-level ordered shutdown mechanism, does not block all direct Pod deletions, and does not protect against node failures or unexpected crashes. Scaling a StatefulSet should also not rely on a PDB as a guarantee that members will stop according to business rules.

## 6. Evaluating Pod Replacement

### 6.1. Replacement Pod Keeps Ordinal but Gets a New UID

When `db-1` is deleted, the StatefulSet controller recreates a Pod named `db-1` if the desired replica count still includes this ordinal. The new Pod has a new UID and may be scheduled onto another node. Stable ordinal identity and DNS help peers recognize the member, while the UID distinguishes the two lifetimes of the Pod object.

### 6.2. The Corresponding PVC Can Be Reused

With `volumeClaimTemplates`, the replacement Pod typically reuses the PVC created for that ordinal. This allows the database to resume recovery from data on the volume. However, a successful mount does not mean data is consistent or the database can serve immediately. The application may need to replay logs, verify checksums, sync with the leader, or complete recovery.

The storage backend, CSI driver, and access mode govern how volumes detach/attach. `ReadWriteOnce` typically allows a volume to be mounted read-write on one node; it does not strictly mean only a single Pod can access the volume in all situations. `ReadWriteOncePod` restricts mounting to a single Pod where supported by Kubernetes/CSI. Regardless of access mode, the application still needs concurrent write protection and proper fencing.

### 6.3. Caution with Force Deletion and Node Partitions

If an old node loses connectivity to the control plane, the Pod may still be running on that node while the API server receives no status updates. Force-deleting the Pod object can cause StatefulSet to create a new Pod with the same ordinal on another node. If the old process is still active and the volume has not been safely fenced/detached, there is a risk of two processes writing concurrently or causing split-brain.

Before force-deleting a stateful Pod, verify the old node is powered off or fenced at the infrastructure layer, the volume is no longer being written by the old process, and the backend supports safe attachment. Never use force deletion as a default fix when a Pod is `Unknown` or a node is `NotReady`.

### 6.4. PVC Retention and PV Reclaim Policy Are Two Different Layers

StatefulSet can declare `persistentVolumeClaimRetentionPolicy` with `whenDeleted` and `whenScaled` options set to `Retain` or `Delete` (availability depends on Kubernetes version). The default is typically `Retain`, meaning PVCs are kept when the StatefulSet is deleted or scaled down per policy.

PVs also have their own reclaim policy, usually `Retain` or `Delete`, determining how backend storage is handled after a PVC is deleted and the PV is released. These two policies are not the same:

- StatefulSet PVC retention policy determines whether the PVC is deleted during certain StatefulSet operations.
- PV reclaim policy determines what happens to the underlying storage resource once the claim is released.

Before scaling down or deleting a StatefulSet, verify which PVCs still exist, what data must be kept, backup procedures, and how claims will be reused when scaling back up.

## 7. StatefulSet Does Not Automatically Manage Replication and Quorum

StatefulSet manages Pod identity and lifecycle. It does not automatically know which member is primary, replica, leader, or follower. Nor does it perform consensus, leader election, log synchronization, split-brain prevention, or transaction guarantees.

In a database cluster, these mechanisms are typically managed by the database engine, an operator, or a specialized orchestration system. An operator can observe database state and take appropriate actions such as bootstrapping, promoting a replica, or replacing a member. Clearly identify which component is the source of truth for roles and which only executes Pod lifecycles.

### 7.1. Quorum and Member Count

Some distributed systems use quorum to decide whether writes can continue or a leader can be elected. With a simple majority quorum model, a cluster of `N` members requires at least `floor(N/2) + 1` members for a majority. For example, a three-member cluster needs two; a five-member cluster needs three.

This is a general model, not a rule for every database. Some systems have witnesses, voting members, data members, or custom quorum mechanisms. Reducing replicas or stopping multiple Pods at once can break quorum even if Kubernetes can create new Pods afterward.

### 7.2. Readiness Must Reflect Member State

If every Pod is Ready as soon as the process opens a port, a Service may send traffic to a replica that has not caught up or a non-leader node. The application may need multiple readiness endpoints or separate Services for primary and replicas. Leader determination may be handled by an operator, proxy, or the database's service discovery mechanism.

Readiness probes should reflect the ability to serve the type of request published by the endpoint. If a replica is only used for reads after replication lag is within threshold, readiness for the read endpoint must evaluate replication state. Do not mark a member ready for writes just because a TCP port is open.

## 8. Rolling Updates for Stateful Groups

StatefulSet supports `RollingUpdate` and `OnDelete` update strategies.

### 8.1. RollingUpdate

With `RollingUpdate`, StatefulSet updates Pods in descending ordinal order, typically starting from the highest ordinal. The controller waits for the updated Pod to reach Running and Ready before proceeding to the next Pod. This produces a controlled replacement sequence.

The default order may fit some database clusters, but it does not automatically guarantee data compatibility safety. If the new version changes the replication protocol or introduces a schema incompatible with the old version, a rolling update can render the cluster unable to communicate.

### 8.2. Partition

`rollingUpdate.partition` limits which ordinals are updated. For example, in a five-replica StatefulSet with partition set to `3`, Pods with ordinals `3` and above are updated when the template changes, while `db-0`, `db-1`, and `db-2` stay on the old version. Lowering the partition step by step gradually extends the rollout to lower ordinals.

Partition is useful for ordinal-based canaries or controlled deployments. It does not automatically verify database compatibility, data, or quorum; operators must check cluster health before lowering the partition further.

### 8.3. OnDelete

With `OnDelete`, changing the Pod template does not automatically replace existing Pods. A Pod is only recreated using the new template after it is deleted. This allows an operator or human operator to control the exact timing of replacing each member, though it requires manual or specialized rollout and verification procedures.

## 9. Designing Ordering for a Three-Member Database Cluster

Suppose a database cluster uses three ordinals `db-0`, `db-1`, `db-2`, with one leader and two followers. The exact sequence depends on the database, but an evaluation plan can be structured as follows:

| Phase | Orchestration Action | Application Condition to Confirm |
| --- | --- | --- |
| Bootstrap | Create `db-0` first under OrderedReady | `db-0` initializes system data and is ready to accept members |
| Join | Create `db-1`, then `db-2` | Each follower connects to peers, syncs, and achieves appropriate readiness |
| Serving | Maintain desired replicas | Quorum/leader stable, endpoints only publish eligible members |
| Scale down | Terminate highest ordinal first | Member leaves cluster safely, quorum remains intact |
| Pod replacement | Recreate same ordinal and use matching PVC | Recovery/catch-up completes before accepting traffic |
| Cluster shutdown | Stop clients, scale to 0 in order | Transactions finish, roles step down, and data is flushed |
| Restart | Create members in sequence or per supported app policy | Members recover data, elect leader, and confirm quorum |

Do not treat `db-0` as always being the leader just because it has the lowest ordinal. The leader can change after a failover. If the application binds roles to ordinals, role-update and fencing mechanisms are required to prevent two leaders from accepting writes concurrently.

## 10. Lifecycle and Replacement Diagram

```mermaid
flowchart TD
    A[StatefulSet declares replicas and policy] --> B[Controller creates Pods by ordinal]
    B --> C[Pod starts, mounts PVC, and recovers data]
    C --> D{Readiness met?}
    D -->|Not yet| E[Remain unready; investigate bootstrap/recovery]
    E --> D
    D -->|Yes| F[Create next ordinal or serve]
    F --> G{Scale down, update, or Pod failure?}
    G -->|Scale down| H[Terminate in descending ordinal order]
    G -->|Update| I[Replace Pod via RollingUpdate or OnDelete]
    G -->|Pod lost| J[Controller creates Pod with same ordinal]
    I --> K[Graceful shutdown and replace Pod]
    J --> K
    K --> L[Mount corresponding PVC and recover]
    L --> D
    H --> M[Group remains at desired replica count]
```

The diagram depicts the general control loop. Data recovery, leader election, and quorum verification reside in the application/database or operator.

## 11. Diagnosing Stuck Ordering or Unsafe Replacements

### 11.1. Subsequent Ordinal Pod Is Not Created

Check whether the preceding ordinal Pod is Running and Ready, then inspect:

```bash
kubectl get statefulset -n <namespace>
kubectl get pods -n <namespace> -o wide
kubectl describe statefulset <statefulset-name> -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

If the preceding Pod is not Ready, check startup/readiness probes, bootstrap logs, peer DNS, Secrets/configuration, PVCs, and volume mounts. Do not rush to change `podManagementPolicy` to Parallel just to bypass the bottleneck; doing so can start multiple members before data or quorum is ready.

### 11.2. Replacement Pod Stuck Pending

Check scheduler events, resource requests, node affinity, taints/tolerations, topology spread, and PVC/PV status. For volumes with topology or access mode restrictions, a new node might not be able to attach the volume. Verify the old Pod has truly stopped and the storage backend permits attachment before force-deleting.

### 11.3. Pod Running but Not Ready

Check recovery logs, replication status, lag, peer discovery, and current role. A Pod can be Running yet not ready to serve. Readiness must reflect application conditions, not merely process existence.

### 11.4. Slow Scale Down

Under OrderedReady, the controller waits for the higher-ordinal Pod to terminate before continuing. If a Pod is stuck terminating, inspect `preStop`, signal handling, finalizers, grace period duration, volume detachment, and application state. If the application needs a longer shutdown window, adjust the grace period based on real measurements and ensure active transactions are not cut off.

## 12. Common Design Mistakes

- **Treating an ordinal as a fixed database role.** Ordinals provide stable identity, not a guarantee that the member is always the leader or primary.
- **Readiness checks only a port.** A Pod may open a port without having caught up on data or being eligible for writes.
- **Using Parallel when the app does not support concurrent bootstrap.** Multiple members may start at once and contend over initialization or quorum.
- **Using OrderedReady when readiness is never reached.** Scale-up and rolling updates stall at an ordinal.
- **Deleting StatefulSet directly when ordered shutdown is needed.** Deleting the object does not guarantee ordered Pod termination; scale to 0 and wait for completion first.
- **Force-deleting a Pod on a disconnected node.** The old process may still be running and writing, causing split-brain or data corruption.
- **Assuming PVCs are always deleted with Pods.** PVC retention and PV reclaim are separate policies; verify whether data will be retained or deleted.
- **Assuming StatefulSet provides replication.** StatefulSet manages Pods and identity; the database/operator must manage synchronization, quorum, leader election, and failover.
- **Using a PDB as a guarantee against all stops.** PDBs only govern certain voluntary evictions and do not replace shutdown protocols.

## 13. Practice Exercises

### Exercise 1: Observing OrderedReady

Create a test StatefulSet with three replicas and `podManagementPolicy: OrderedReady`. Observe Pod creation order, Ready states, and ordinals. Temporarily make one Pod fail readiness in a lab namespace and observe whether the controller proceeds to create subsequent ordinals.

Answer: Which Pod is created first? What condition allows creating the next Pod? Why can a faulty readiness probe block the whole group?

### Exercise 2: Comparing Parallel

Create another lab StatefulSet with `podManagementPolicy: Parallel`. Observe Pods being created close together in time and compare with OrderedReady. Do not use an application with critical data for this experiment.

Answer: Which component is responsible for ensuring Pods initialize safely without ordering? When is Parallel appropriate?

### Exercise 3: Observing Scale Down and PVCs

Scale a StatefulSet down from three replicas to one, tracking Pod termination order and remaining PVCs. Inspect the StatefulSet's retention policy and the PV reclaim policy in the lab environment.

Answer: Which PVCs remain? What happens when scaling back up? Why verify data before reusing a claim?

### Exercise 4: Designing a Shutdown Protocol

Diagram the shutdown sequence for an application comprising APIs, workers, a database primary, and database replicas. Mark where requests stop being accepted, transactions complete, leadership steps down, data flushes, and connections close. Compare that sequence with StatefulSet ordinal order.

Answer: Which steps can StatefulSet orchestrate? Which steps must be performed by the application or operator?

## 14. Pre-Operation Evaluation Checklist

- [ ] Have you identified which identity an ordinal represents and how DNS stability works?
- [ ] Does each Pod have a dedicated PVC and appropriate retention/reclaim policies?
- [ ] Does the application require a startup or shutdown order?
- [ ] Does `OrderedReady` or `Parallel` match the bootstrap and membership protocol?
- [ ] Does readiness reflect cluster participation capability, replication catch-up, and traffic eligibility?
- [ ] Does the startup probe allow enough time for data recovery?
- [ ] Does the application handle SIGTERM, preStop, and a sufficiently long grace period?
- [ ] Does scaling down preserve quorum and avoid stopping the leader accidentally?
- [ ] Can a replacement Pod mount the right PVC, and are recovery/fencing procedures in place?
- [ ] Do you understand the differences between scale down, deleting a StatefulSet, RollingUpdate, and OnDelete?
- [ ] Have backup/restore, failover, and node partition scenarios been tested?
- [ ] Are responsibilities clearly defined among StatefulSet, operator, and database engine?

Learners master this topic when they can predict Pod creation, termination, and replacement order under `podManagementPolicy`; evaluate the impact of readiness, graceful termination, PVCs, and volume attachments; and identify responsibilities belonging to the database/operator such as replication, quorum, leader election, and recovery. This is the foundation for operating stateful groups safely in a cluster.
