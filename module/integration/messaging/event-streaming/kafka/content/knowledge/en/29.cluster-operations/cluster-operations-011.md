# Deploying on Kubernetes: Stable Identity, Storage, and Node Placement

## Lesson Objectives

Kafka is a stateful system: each broker manages partition replicas and writes data to disk logs; in KRaft, nodes also store the cluster metadata log. When running on Kubernetes, pods can be rescheduled or replaced, worker nodes can undergo maintenance, and storage can be provisioned in a specific availability zone. Treating Kafka like a stateless Deployment can cause data loss, unintended node identity changes, or placement of multiple replicas in the same failure domain.

This lesson explains how to deploy Kafka on Kubernetes using the Strimzi Operator in KRaft mode. The focus is on distinguishing Kafka node IDs from pod ordinals, keeping persistent volumes attached to the right nodes, organizing broker/controller node pools, and spreading pods and partition replicas across Kubernetes nodes and availability zones.

After this lesson, learners will be able to:

- Explain why Kafka requires stable node identities and persistent storage.
- Distinguish Kafka cluster ID, node ID, pod name, pool name, PVC, and PV.
- Understand the role of `KafkaNodePool` in Strimzi KRaft.
- Choose appropriate `persistent-claim`, JBOD, and `StorageClass` configurations.
- Ensure PVCs are preserved across pod restarts or rescheduling.
- Spread broker/controller pods across nodes and availability zones.
- Combine Kubernetes topology spread with Kafka rack awareness.
- Design controller quorums and broker pools with clear failure domains.
- Plan scaling, broker replacement, storage migration, and rolling updates.
- Check readiness, PVC binding, replica health, and KRaft metadata before and after changes.

## 1. Why Does Kafka Need Stable Identity and Storage?

A Kafka broker is not merely a stateless request-serving process. It owns partition replicas, stores log segments, participates in replication, and holds a node identity within the cluster. In KRaft, nodes can also hold controller roles and store the metadata log.

If a pod is deleted and recreated, Kubernetes may schedule the new pod on a different worker node. This is normal behavior. What matters is that Kafka starts up with the exact identity and data of that node, or is replaced through a controlled procedure.

~~~mermaid
flowchart TB
    K["Kafka cluster"] --> N1["Broker node 0"]
    K --> N2["Broker node 1"]
    K --> N3["Broker node 2"]
    N1 --> P1["Pod / broker-0"]
    N2 --> P2["Pod / broker-1"]
    N3 --> P3["Pod / broker-2"]
    P1 --> V1["PVC / PV 0"]
    P2 --> V2["PVC / PV 1"]
    P3 --> V3["PVC / PV 2"]
    V1 --> D1["Partition logs"]
    V2 --> D2["Partition logs"]
    V3 --> D3["Partition logs"]
~~~

Kubernetes manages pod lifecycles and volume attachments. Kafka manages node identity, partition leadership, replicas, and metadata. An operator like Strimzi coordinates those two layers to deploy and reconcile the cluster.

### 1.1. Stateless pods and Kafka brokers differ

For stateless applications, if a pod is deleted, a new pod starts from its image and retrieves state from an external database or service. For a Kafka broker, partition data normally resides on the broker's local volume. If a new pod starts with an empty volume while still treated as the old broker, the cluster must rebuild replicas from remaining brokers, consuming network, disk, and time.

Persistent volumes allow data to outlive individual pod lifecycles. However, the volume is only part of identity: the broker also needs matching cluster metadata, node ID, log directories, and compatible configuration.

### 1.2. Two sets of identities to distinguish

| Identifier | Meaning | Lifecycle |
|---|---|---|
| Kafka cluster ID | Identifier of the logical Kafka cluster | Stable across the cluster lifecycle |
| Kafka node ID | Identifier of a broker/controller node in the cluster | Must remain stable when restarting with the same identity |
| Pod name/ordinal | Workload instance identifier in Kubernetes | Managed by operator/controller |
| Node pool name | Group of Kafka nodes sharing roles and configuration | Long-lived; renaming is usually a migration |
| PVC name | Storage claim attached to a node/volume | Must be preserved when data retention is required |
| PV identity | Actual persistent volume provisioned by the storage system | Lives per reclaim policy and storage lifecycle |

Never assume a pod ordinal always equals the Kafka node ID. With Strimzi `KafkaNodePool`, node IDs are managed cluster-wide and may not be contiguous within a pool. Inspect `nodeIds` in the `KafkaNodePool` status rather than inferring from pod names.

## 2. Kubernetes Workload Identity and Kafka Node Identity

### 2.1. StatefulSet in Kubernetes

A StatefulSet provides stable pod identities via ordinals, network identities, and volume claim templates. For example, pods named:

~~~text
orders-kafka-0
orders-kafka-1
orders-kafka-2
~~~

When pod `orders-kafka-1` is recreated, the StatefulSet can recreate the same ordinal and reattach the corresponding PVC if the PVC/PV still exists and can attach on the new node.

A Headless Service provides stable DNS for StatefulSet pods. `PersistentVolumeClaim` objects created from `volumeClaimTemplates` typically include the StatefulSet name and ordinal.

### 2.2. Strimzi manages Kafka pods via an operator

Do not create a parallel StatefulSet manually to manage brokers owned by Strimzi. In current Strimzi versions, `KafkaNodePool` is managed using `StrimziPodSet` and the Cluster Operator; the operator creates pods, services, secrets, config maps, and PVCs per node pool.

With Strimzi, pod and PVC names follow conventions based on cluster, pool, and pod/node index. For example:

~~~text
Pod: my-cluster-brokers-0
PVC: data-my-cluster-brokers-0
~~~

Exact names depend on cluster name, node pool, and storage type. With JBOD, the PVC name also includes the volume ID.

Key points to remember:

- `StrimziPodSet`/Cluster Operator owns Kafka pod lifecycles.
- `KafkaNodePool` describes node count, roles, storage, and pod templates.
- The `Kafka` resource describes cluster-wide and shared broker configuration.
- PVCs are storage resources bound to Kafka nodes.
- Never manually edit pods, PVCs, or configs managed by the operator unless the action is part of a Strimzi-supported workflow.

### 2.3. Node IDs allocated by Strimzi

Node IDs are assigned sequentially across the Kafka cluster per operator rules. When a cluster has multiple node pools, node IDs within a single pool are not necessarily contiguous. When scaling up or down, the operator picks node IDs per default policy or ID-management annotations supported by the running Strimzi version.

`KafkaNodePool` status includes a `nodeIds` field listing the IDs currently used by that pool. Check this field before:

- Adding or removing brokers.
- Moving nodes between pools.
- Changing broker/controller roles.
- Moving partition replicas.
- Updating monitoring or automation referencing node IDs.

Never reuse a node ID for a process using another node's data directory. Never manually modify `node.id` in operator-generated config files.

### 2.4. KRaft cluster identity

KRaft uses cluster ID and node ID to identify nodes participating in the cluster. Each node holds a metadata log; the controller quorum uses the metadata log to synchronize topics, partitions, brokers, replicas, and cluster state.

When a node restarts with its existing PVC and identity, it can resume from existing metadata/data. If a volume is lost and the node is recreated with empty storage, the operator/Kafka must initialize the node per supported workflows and replicas must recover from the cluster. Never manually run storage formatting commands or alter the cluster ID on a running cluster.

## 3. KRaft Node Pools: Brokers and Controllers

In KRaft, each node holds one or more roles:

- Broker: handles produce/fetch, stores partition replicas, and serves clients.
- Controller: participates in the quorum managing cluster metadata.
- Dual-role: performs both broker and controller duties.

Strimzi uses the `Kafka` resource combined with `KafkaNodePool` resources to define a KRaft cluster. A node pool specifies name, replica count, roles, storage, resource requests/limits, and pod scheduling templates.

### 3.1. Separating controller and broker pools

In production, separating a controller-only pool and a broker-only pool isolates control plane resources from data plane resources:

~~~mermaid
flowchart TB
    subgraph C["Controller pool"]
        C0["Controller 0"]
        C1["Controller 1"]
        C2["Controller 2"]
    end
    subgraph B["Broker pool"]
        B0["Broker 0"]
        B1["Broker 1"]
        B2["Broker 2"]
    end
    C0 <--> C1
    C1 <--> C2
    C2 <--> C0
    B0 <--> B1
    B1 <--> B2
    B2 <--> B0
    C0 -. "KRaft metadata quorum" .-> B0
    C1 -. "metadata replication" .-> B1
    C2 -. "metadata replication" .-> B2
~~~

Three controller nodes are commonly used to form a quorum tolerating one node failure. The controller quorum requires enough nodes to preserve majority; two controllers cannot maintain quorum if one node fails.

The broker pool can contain more nodes than the controller pool because data plane traffic and partition replica storage grow with workload. Controllers do not need to scale proportionally with brokers.

### 3.2. The controller quorum is a sensitive component

Controller scaling capabilities depend on Kafka version, quorum mode, and operator version. Strimzi enforces specific restrictions on controller node pools; current version documentation may require a static quorum and disallow scaling or changing roles of controller pools the way broker-only pools can.

In Strimzi 1.3.0, operator documentation describes using static controller quorums for KRaft deployments; consequently, controller node pools cannot be scaled the same way broker-only pools are scaled. This is a limitation of the operator/quorum mode in that release, not a universal rule for all Kafka distributions or future versions.

Before changing controller replicas, roles, or node pools:

- Verify the actual Kafka version and Strimzi version.
- Verify the controller quorum mode.
- Read scaling/migration limits for that exact operator version.
- Check quorum health and controller membership.
- Never delete multiple controller pods/PVCs simultaneously.

Do not apply broker-only pool scaling procedures to controller pools.

### 3.3. Example KafkaNodePool for controllers

The example below illustrates a three-node controller-only pool using `persistent-claim`:

~~~yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaNodePool
metadata:
  name: controllers
  labels:
    strimzi.io/cluster: my-cluster
spec:
  replicas: 3
  roles:
    - controller
  storage:
    type: persistent-claim
    size: 20Gi
    class: fast-block
    deleteClaim: false
  resources:
    requests:
      cpu: "1"
      memory: 4Gi
    limits:
      cpu: "2"
      memory: 4Gi
~~~

The 20Gi capacity and CPU/memory resources are illustrative only. Size the controller metadata log based on topic/partition count, rate of metadata changes, retention, and Kafka/operator recommendations.

### 3.4. Example KafkaNodePool for brokers

~~~yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaNodePool
metadata:
  name: brokers
  labels:
    strimzi.io/cluster: my-cluster
spec:
  replicas: 3
  roles:
    - broker
  storage:
    type: persistent-claim
    size: 1Ti
    class: fast-block
    deleteClaim: false
  resources:
    requests:
      cpu: "4"
      memory: 16Gi
    limits:
      cpu: "8"
      memory: 16Gi
~~~

This is an illustrative configuration; broker counts and sizes must be calculated from partition count, replication factor, retention, message size, throughput, compaction, and growth forecasts. Do not treat `1Ti` or `4` CPUs as defaults for every cluster.

## 4. Persistent Storage: PVC, PV, and StorageClass

Kafka writes data to log directories. On Kubernetes, persistent storage is typically requested via a `PersistentVolumeClaim` (PVC), which binds to a `PersistentVolume` (PV) provisioned by the storage provisioner.

~~~mermaid
flowchart LR
    K["KafkaNodePool storage"] --> C["PersistentVolumeClaim"]
    C --> S["StorageClass / provisioner"]
    S --> V["PersistentVolume"]
    V --> D["Broker log directory"]
    D --> R["Partition replicas"]
~~~

### 4.1. Ephemeral storage

Ephemeral storage typically relies on `emptyDir`. Data lives only for the pod lifecycle or local node lifecycle depending on volume type. When the pod is replaced, data can be lost.

Ephemeral storage fits labs or workloads that can be fully rebuilt from other replicas. It is unsuitable for production Kafka requiring durable local storage, especially for topics with replication factor 1.

### 4.2. Persistent claim

`persistent-claim` creates a PVC for each Kafka node. When a pod restarts or is rescheduled, the operator/Kubernetes can reattach the existing volume so the node continues using stored data.

Items to verify:

- The `StorageClass` has an appropriate provisioner and topology.
- PVCs are `Bound`.
- PVs have sufficient capacity and matching access modes.
- Volumes can attach on the node/zone where pods are scheduled.
- Disks provide adequate IOPS/throughput.
- Filesystem and block storage types are supported by the operator.
- `reclaimPolicy` and `deleteClaim` match data retention/deletion intent.

Strimzi recommends block storage and officially tests only with block storage per operator documentation. Do not assume all NFS/shared filesystems are suitable for Kafka log directories.

### 4.3. JBOD

JBOD allows a single broker to use multiple volumes. Kafka can place log directories across multiple disks and spread partition replicas across volumes. JBOD is useful when a single volume lacks capacity or when separating storage tiers.

Example:

~~~yaml
storage:
  type: jbod
  volumes:
    - id: 0
      type: persistent-claim
      size: 500Gi
      class: fast-block
    - id: 1
      type: persistent-claim
      size: 500Gi
      class: fast-block
~~~

Volume ID is the identifier of a disk within JBOD. Never change volume IDs already in use. When re-adding a previously deleted volume ID, ensure the old PVC was handled per operator procedure before reusing it.

### 4.4. StorageClass and volume binding

A `StorageClass` describes how PVs are provisioned: disk type, performance tier, encryption, topology, and reclaim behavior depending on the provisioner.

With zonal storage, a volume may only attach within a single availability zone. Setting `volumeBindingMode: WaitForFirstConsumer` lets the scheduler pick a node first, after which the provisioner creates a volume matching the chosen node's topology.

Illustrative `StorageClass` example:

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-block
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
reclaimPolicy: Retain
parameters:
  tier: premium-ssd
~~~

Provisioner names and parameters are placeholders and must be replaced with your actual CSI driver. `WaitForFirstConsumer` does not create rack awareness on its own; it only defers volume provisioning until pod scheduling.

### 4.5. PVC retention and deleteClaim

In Strimzi `PersistentClaimStorage`, `deleteClaim` determines whether the PVC is deleted when the Kafka node is deleted. Current API documentation states the default is `false`; setting `true` means the operator can delete the PVC when the node is deleted per its lifecycle.

For broker data:

- Keep `deleteClaim: false` if PVCs must persist when nodes/pods are replaced per operator workflows.
- Set `true` only when you understand the lifecycle and intend to delete claims.
- Check `reclaimPolicy` on the `StorageClass`/PV.
- `Retain` keeps the PV after claim deletion, though it does not replace backups or recovery workflows.
- `Delete` can cause the storage backend to destroy the volume once the PVC/PV is released.

Never treat `deleteClaim: false` as a backup. PVCs/PVs can still be corrupted, manually deleted, or lost alongside the storage backend.

## 5. Storing the KRaft Metadata Log

KRaft uses an internal metadata log to store cluster configuration changes. Each KRaft node keeps a copy of the metadata log per its role and cluster design. In Strimzi, the metadata log is stored on one volume of the node—by default the volume with the lowest ID in JBOD, unless a volume is designated via the `kraftMetadata` property.

### 5.1. Brokers and controller-only nodes

Broker-only nodes can share a volume for both the metadata log and partition replica data. With JBOD, one volume is chosen for the metadata log while other volumes serve partition data.

Controller-only nodes store only the metadata log. Because the metadata log resides on a single volume, configuring multi-volume JBOD on a controller-only node neither increases metadata log capacity nor improves performance by striping metadata across disks.

### 5.2. Selecting a volume for metadata

Example choosing volume ID 1 for KRaft metadata in JBOD:

~~~yaml
storage:
  type: jbod
  volumes:
    - id: 0
      type: persistent-claim
      size: 500Gi
      class: fast-block
    - id: 1
      type: persistent-claim
      size: 100Gi
      class: fast-block
      kraftMetadata: shared
~~~

Only one volume may be marked `kraftMetadata: shared`. Changing which volume stores metadata can require a rolling update and rebuilding the metadata log at the new location per operator workflow. Never alter this property arbitrarily on a live cluster.

## 6. Placing Pods Across Nodes and Availability Zones

The Kubernetes scheduler decides which worker node runs each pod. Without rules, multiple Kafka pods can land on the same worker node or availability zone. If that node/zone fails, multiple brokers or controllers can be lost together.

Placement objectives:

- Avoid placing broker replicas of the same partition in the same failure domain.
- Avoid placing a majority of the controller quorum on one node or zone.
- Avoid CPU, memory, disk, and network contention with other heavy workloads.
- Ensure pods can be rescheduled during node maintenance.
- Keep volume topology compatible with selected nodes.

### 6.1. Node affinity

Node affinity selects worker nodes by labels, such as zone, disk tier, instance type, or dedicated node pool labels.

Example node affinity requiring a specific disk tier:

~~~yaml
template:
  pod:
    affinity:
      nodeAffinity:
        requiredDuringSchedulingIgnoredDuringExecution:
          nodeSelectorTerms:
            - matchExpressions:
                - key: storage-tier
                  operator: In
                  values:
                    - kafka-ssd
~~~

`requiredDuringSchedulingIgnoredDuringExecution` is a hard scheduling constraint. If no matching node exists, the pod stays `Pending`. For a soft rule, use `preferredDuringSchedulingIgnoredDuringExecution` and tune weights.

### 6.2. Pod anti-affinity

Pod anti-affinity helps avoid scheduling broker pods on the same Kubernetes worker node. Example:

~~~yaml
template:
  pod:
    affinity:
      podAntiAffinity:
        preferredDuringSchedulingIgnoredDuringExecution:
          - weight: 100
            podAffinityTerm:
              topologyKey: kubernetes.io/hostname
              labelSelector:
                matchLabels:
                  strimzi.io/cluster: my-cluster
                  strimzi.io/broker-role: "true"
~~~

A `preferred` rule tries to separate brokers while still letting the scheduler place pods if the cluster is short on nodes. With `required`, each broker needs a distinct matching worker node; if nodes are lacking, brokers cannot schedule.

Anti-affinity on hostname separates pods only across worker nodes. It does not ensure nodes sit in different availability zones.

### 6.3. Topology spread constraints

Topology spread constraints distribute pods evenly across topology domains such as hostnames or zones.

Example spreading broker pods across zones:

~~~yaml
template:
  pod:
    topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            strimzi.io/cluster: my-cluster
            strimzi.io/broker-role: "true"
~~~

`maxSkew: 1` limits the pod count difference across eligible zones per scheduler rules. `DoNotSchedule` prioritizes strict spread but can leave pods `Pending` if a zone lacks capacity. `ScheduleAnyway` allows pods to run when ideal spread is impossible, trading off isolation strength.

Confirm label selectors match the exact pods of the pool being spread. If a selector matches both controllers and brokers together, the scheduler balances total combined pods rather than balancing each role separately.

### 6.4. Dedicated worker nodes

Kafka brokers often need predictable disk/network/CPU performance. You can dedicate worker nodes to Kafka using taints and tolerations paired with node affinity:

~~~bash
kubectl taint nodes worker-kafka-1 dedicated=kafka:NoSchedule
kubectl label nodes worker-kafka-1 workload=kafka
~~~

Pods need a toleration to schedule onto tainted nodes and node affinity to select the matching label. Taints do not automatically evict already-running pods; appropriate rollout/scheduling is needed.

Dedicated nodes reduce noisy-neighbor effects at the cost of reduced scheduling flexibility during capacity shortages. Keep spare nodes available so pods can reschedule when a worker fails.

## 7. Kafka Rack Awareness and Kubernetes Topology

Kubernetes placement and Kafka rack awareness are two separate layers:

- Kubernetes topology spread/affinity decides which worker node/zone runs each pod.
- Kafka rack awareness tells each broker its rack/zone so Kafka distributes partition replicas across distinct racks.

Configuring only one of the two is insufficient for zone-level fault tolerance.

### 7.1. Configuring rack awareness via node labels

Strimzi can read a Kubernetes worker node's topology label and configure `broker.rack` for each broker:

~~~yaml
spec:
  kafka:
    rack:
      type: topology-label
      topologyKey: topology.kubernetes.io/zone
~~~

When `broker.rack` is configured, Kafka attempts to spread partition replicas across as many racks as possible. With `topologyKey` set to zone, the rack corresponds to the worker node's availability zone.

Rack awareness does not place pods across zones by itself. Combine it with `topologySpreadConstraints` or affinity so broker pods are actually scheduled across zones.

### 7.2. Three-zone example

Suppose a cluster spans three availability zones:

~~~text
zone-a: broker-0, controller-0
zone-b: broker-1, controller-1
zone-c: broker-2, controller-2
~~~

With topic replication factor 3 and rack awareness, Kafka can place three replicas of a partition across three separate zones if broker counts/racks and assignment capacity allow.

There is no guarantee every partition always has one replica per zone if:

- Fewer than three racks/zones are available.
- One zone lacks brokers or brokers lack capacity.
- Replication factor exceeds available racks.
- Existing replica assignments have not been rebalanced after topology changes.
- `broker.rack` does not reflect actual failure domains.

After updating placement/rack configs, inspect partition assignments and use appropriate reassignment tools if needed.

## 8. PodDisruptionBudget and Rolling Operations

A `PodDisruptionBudget` (PDB) limits how many pods can experience voluntary disruptions simultaneously during operations such as node drains. A PDB does not prevent node failures, process crashes, or involuntary disruptions.

For Kafka:

- The controller quorum must retain majority during maintenance.
- Broker availability depends on replica placement, ISR, and `min.insync.replicas`.
- PDBs do not replace replication factors or rack awareness.
- Operators may manage PDBs on their own; inspect existing resources before creating overlapping or conflicting PDBs.

### 8.1. Before draining a worker node

1. Check which broker/controller pods run on the node.
2. Check KRaft quorum and controller health.
3. Check partition leaders, ISR, and under-replicated partitions.
4. Confirm replicas of the same partition are not concentrated on the node/zone being drained.
5. Check PDBs and capacity on remaining worker nodes.
6. Drain one node at a time; never drain multiple failure domains concurrently.
7. Wait for pod rescheduling, volume attachment, and Kafka node recovery.
8. Confirm ISR/leaders and controller quorum return to normal before continuing.

### 8.2. Rolling updates

The operator can perform rolling updates when broker configs, images, certificates, or storage change. During a rolling update:

- Nodes restart one by one per operator order and policy.
- Replica leaders may transfer to other brokers.
- Clients may see brief retries/latency spikes.
- The controller quorum must retain majority.
- Brokers need enough replicas/ISR to meet `min.insync.replicas`.

Never restart all broker pods simultaneously. Rely on operator reconciliation and observe each node's status.

## 9. Storage Expansion and Migration

### 9.1. Increasing persistent volume capacity

If the `StorageClass`/CSI driver supports volume expansion, you can increase `persistent-claim` size via the operator workflow. Kubernetes does not support standard PVC shrinking.

After changing storage size:

- Check that the `StorageClass` has `allowVolumeExpansion`.
- Confirm the CSI driver and backend support resizing.
- Monitor PVC conditions and PV capacity.
- Wait for filesystem expansion to finish.
- Watch for operator rolling restarts if required by your deployed version.
- Verify broker log directories see the new capacity.

Never edit PV capacity directly or delete PVCs to force a resize.

### 9.2. Changing StorageClass

In Strimzi 1.3.0, the `storage` property of a `KafkaNodePool` cannot be updated in place. To change a broker-only pool's `StorageClass` or storage layout, the standard procedure is:

1. Create a new broker-only node pool with the new `StorageClass`.
2. Wait for new pods and PVCs to become `Bound`/`Ready`.
3. Confirm the new brokers joined the cluster.
4. Use Cruise Control or partition reassignment workflows to move replicas off old brokers.
5. Wait for reassignment to finish and ISR to stabilize.
6. Delete the old node pool per operator procedure.
7. Check old PVCs/PVs and reclaim policies before cleanup.

This is a data migration, not just a YAML edit. Account for network bandwidth, disk capacity, throttling, and catch-up duration.

### 9.3. Adding or removing JBOD volumes

When adding/removing volumes:

- Keep existing volume IDs stable.
- Identify which partition replicas reside on which volumes.
- Use appropriate reassignment/intra-broker disk balancing tools.
- Remove a volume only after all needed data has been moved off it.
- Check the metadata volume if a volume is designated for KRaft metadata.

Never delete a PVC for a volume still holding needed log segments.

## 10. Scaling Brokers and Node Pools

### 10.1. Scaling up a broker-only pool

Adding brokers does not automatically redistribute partition replicas optimally. New nodes join the cluster but initially hold few or zero partition replicas.

Procedure:

1. Increase `replicas` on the broker-only `KafkaNodePool` per operator-supported workflow.
2. Wait for pods/PVCs/volumes to become ready.
3. Check the assigned node IDs in `KafkaNodePool` status.
4. Confirm brokers register in the cluster.
5. Plan partition replica reassignments.
6. Monitor network, disk I/O, replication lag, and ISR.
7. Check leader/replica distribution after reassignment.

### 10.2. Scaling down a broker-only pool

Do not simply reduce `replicas` and expect the operator to migrate data automatically. Before removing brokers:

- Choose which brokers to remove.
- Move partition replicas off those brokers via Cruise Control or a reassignment plan.
- Wait for reassignment to complete.
- Verify ISR and partition availability.
- Verify dependencies referencing node IDs.
- Only then scale down the node pool per operator workflow.

Node IDs of brokers holding partition replicas can change during broker replacement or reassignment. Update automation, monitoring, and inventories that depend on node IDs.

### 10.3. Node IDs across multiple pools

Suppose a cluster has one controller pool and two broker pools:

~~~text
controllers: node IDs [0, 1, 2]
brokers-a:   node IDs [3, 4, 5]
brokers-b:   node IDs [6, 7, 8]
~~~

This is only an example. When scaling or removing nodes, IDs can have gaps and become non-contiguous within pools. Never write automation assuming `node ID = pool ordinal` or that IDs increase strictly by pod order.

Strimzi supports node ID management annotations in certain advanced operations. Use them only after verifying exact syntax and operator version support; by default let the operator manage IDs.

## 11. Recovering Pods, Nodes, and Storage

### 11.1. Pod restarts while PVC remains

This is a common scenario:

1. Kubernetes recreates the pod.
2. The existing PVC attaches to an eligible worker node.
3. The Kafka process starts with its existing node identity and log data.
4. The broker checks logs/metadata and recovers state.
5. Replicas catch up and ISR is restored.

Monitor volume attachment time, broker startup, log recovery, and replica catch-up. A `Running` pod does not mean the broker is ready to serve all partitions yet.

### 11.2. Worker node lost while volume can reattach

With network block storage supporting multi-node failover per policy, a PVC can attach to another worker node once detached from the failed node. Failover time depends on the cloud/storage provider.

Never force-attach the same volume read-write to two broker processes simultaneously. Doing so can corrupt log data.

### 11.3. PVC or PV unavailable

Check:

- Pod events and PVC events.
- PV phase, reclaim policy, and node/zone affinity.
- StorageClass/provisioner/CSI controller.
- `VolumeAttachment` objects and detach state.
- Disk full, I/O errors, and filesystem errors.
- Broker logs for log directory failures.

Prioritize recovering the original volume and data whenever possible. Never delete a PVC to resolve a mount error before understanding the data impact.

### 11.4. Broker loses storage completely

If storage is unrecoverable:

1. Identify affected partition replicas.
2. Confirm remaining replicas hold full data and ISR.
3. Check `min.insync.replicas` and availability of each partition.
4. Follow the operator-supported broker replacement workflow.
5. Initialize the replacement node with proper identity/storage per procedure.
6. Reassign or replicate partition data from healthy brokers.
7. Monitor under-replicated partitions and disk/network load.

If a topic has replication factor 1 and a broker loses its volume, no other replica exists to recover data. This is why ephemeral storage must not be used for durable data and RF=1 must not be used for critical production topics.

### 11.5. Controller storage failure

Controller-only nodes store the KRaft metadata log. Losing one controller can be tolerated by the quorum while majority remains healthy. Losing majority prevents normal metadata operations and can impair cluster administration.

Never delete controller PVCs simultaneously. Recover one node at a time per version-specific Kafka/Strimzi guidance, verifying metadata log replication and quorum health before continuing.

## 12. Combined Configuration: Broker Placement and Rack Awareness

The example below illustrates only the key sections of the `Kafka` custom resource and broker node pool. Listeners, TLS, authentication, resource sizing, and other settings must be added per environment.

### 12.1. Kafka resource

~~~yaml
apiVersion: kafka.strimzi.io/v1
kind: Kafka
metadata:
  name: my-cluster
spec:
  kafka:
    rack:
      type: topology-label
      topologyKey: topology.kubernetes.io/zone
    config:
      default.replication.factor: 3
      min.insync.replicas: 2
  # Add listeners, authorization, logging, and other cluster sections.
~~~

### 12.2. Broker node pool with zone spread

~~~yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaNodePool
metadata:
  name: brokers
  labels:
    strimzi.io/cluster: my-cluster
spec:
  replicas: 3
  roles:
    - broker
  storage:
    type: persistent-claim
    size: 1Ti
    class: fast-block
    deleteClaim: false
  template:
    pod:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              strimzi.io/cluster: my-cluster
              strimzi.io/broker-role: "true"
      affinity:
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                topologyKey: kubernetes.io/hostname
                labelSelector:
                  matchLabels:
                    strimzi.io/cluster: my-cluster
                    strimzi.io/broker-role: "true"
~~~

Selectors/labels must be checked against pods actually created by your operator version. If actual labels differ, selectors may not match and topology rules will have no effect.

### 12.3. Inspecting node pools and pods

~~~bash
kubectl get kafkanodepool
kubectl describe kafkanodepool brokers
kubectl get pods -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pvc
kubectl get pv
kubectl get storageclass
~~~

Cross-check:

- `KafkaNodePool` status: roles, replicas, `nodeIds`, and conditions.
- Pod: node, zone, readiness, restart count, and events.
- PVC: `Bound` status, capacity, storage class, and volume.
- PV: `claimRef`, node affinity, and reclaim policy.
- Broker: node ID, rack ID, listeners, and partition assignments.

## 13. Inspecting Partition Replica Distribution

Kubernetes tells you which node/zone a broker pod runs on. Kafka tells you which brokers hold partition replicas and leaders. Both layers must be checked.

### 13.1. Listing topic partition assignments

~~~bash
kafka-topics.sh \
  --bootstrap-server my-cluster-kafka-bootstrap:9092 \
  --describe \
  --topic orders
~~~

Output shows leader, replicas, and ISR per partition. Map broker IDs to their corresponding racks/zones.

### 13.2. Checking under-replicated partitions

Use broker metrics or administrative tools to monitor under-replicated partitions. After rolling updates, node restarts, or reassignments, proceed with the next change only once replica health returns to expectations.

### 13.3. Rack-aware reassignment

Rack awareness governs how Kafka picks replica placement, yet pre-existing partition replicas may not be rebalanced automatically after updating rack configuration. Use Cruise Control `RackAwareGoal` or an appropriate reassignment plan to rebalance.

Do not run large reassignments concurrently with rolling restarts or storage migrations without evaluating network/disk capacity.

## 14. Readiness, Liveness, and Graceful Shutdown

Kubernetes probes check processes/containers, whereas Kafka health also requires broker/controller state and replication checks.

### 14.1. Readiness

Readiness should reflect that the node has started and can serve traffic per operator-supported criteria. Never write a custom probe checking only a TCP port and conclude the entire cluster is healthy.

### 14.2. Liveness

Liveness detects hung processes. If timeouts are too short, GC pauses or slow I/O can cause Kubernetes to restart brokers unnecessarily, triggering extra recovery and rebalances.

### 14.3. Graceful shutdown

During node drains or rollouts:

- Give brokers time to shut down cleanly.
- Avoid `kill -9` or force-deleting pods unless necessary.
- Monitor leader movement and ISR.
- Ensure the controller quorum keeps majority.
- Never delete PVCs as part of a routine restart.

## 15. Common Design Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Using a stateless Deployment for brokers without identity/storage management | Pod replacement can lose log data | Use operator/stateful workloads with persistent storage |
| Confusing pod ordinal with node ID | Automation targets wrong broker | Read `KafkaNodePool` status `nodeIds` |
| Using ephemeral storage for production data | Local replicas lost when pod/node is lost | Use persistent block storage |
| Deleting a PVC when only a pod restart was needed | Loses broker data | Restart pods via operator; preserve claims |
| Placing all brokers in one zone | Single zone failure wipes multiple replicas | Combine topology spread and rack awareness |
| Configuring rack awareness alone | Pods can still cluster in one zone | Pair with Kubernetes scheduling rules |
| Using `required` anti-affinity with too few worker nodes | Pods stay `Pending`, unable to recover | Size node capacity or use `preferred` |
| Scaling controller pool like a broker pool | Can break KRaft quorum | Follow controller quorum constraints |
| Scaling down brokers before moving replicas | Partitions lose replicas or availability | Reassign first, scale down after |
| Changing `StorageClass` directly on a node pool | Operator/API rejects it or storage does not migrate | Create a new broker-only pool and migrate data |
| Removing a JBOD volume still holding data | Loses partition log segments | Reassign data before removing the volume |
| Checking only pod `Running` status | Misses unhealthy ISR/quorum | Check Kafka metadata and replication health |

## 16. Production Readiness Checklist

- Kafka runs KRaft with clearly designed `KafkaNodePool` roles.
- Kafka cluster ID and node IDs are stably managed by the operator.
- Controller quorum has appropriate node count and placement.
- Broker-only pool has independent capacity and scaling capability.
- Broker data uses persistent block storage.
- `StorageClass` topology, expansion, and reclaim policies are verified.
- PVC `deleteClaim` matches data retention policy.
- KRaft metadata log has an explicitly selected volume when using JBOD.
- Broker pods are spread across worker nodes and availability zones.
- Rack awareness uses topology labels matching actual failure domains.
- Replication factor and `min.insync.replicas` fit broker/zone counts.
- Pod anti-affinity does not prevent cluster rescheduling.
- Taints/tolerations/node affinity do not pin pods to a single node.
- PDBs and rolling updates preserve controller majority and ISR.
- Procedures exist for node drains and storage recovery.
- Procedures exist for broker replacement and partition reassignment.
- Checks verify `nodeIds`, PVCs/PVs, rack IDs, ISR, and under-replicated partitions.
- Backup/recovery plans cover metadata and critical business data.

## 17. Hands-On Exercises

### Exercise 1: Observing identity

1. Deploy a Kafka KRaft cluster via Strimzi with two `KafkaNodePool` resources.
2. List `KafkaNodePool` resources and inspect `status.nodeIds`.
3. List pod names and PVC names.
4. Map node ID, pod name, pool name, and PVC.
5. Explain why pod ordinals must not be assumed equal to node IDs.

### Exercise 2: Testing persistence

1. Produce records to a topic with replication factor 3.
2. Record a broker's PVC/PV.
3. Restart the broker pod via an operator-supported method.
4. Verify the existing PVC reattaches.
5. Check broker log recovery and ISR.

Do not delete PVCs in this exercise.

### Exercise 3: Zone distribution

1. Prepare worker nodes labeled with `topology.kubernetes.io/zone`.
2. Configure `topologySpreadConstraints` on the broker pool.
3. Enable rack awareness using the zone label.
4. Verify broker pods run in distinct zones.
5. Inspect partition replicas with `kafka-topics --describe`.
6. Compare pod placement against replica placement.

### Exercise 4: Draining a worker node

1. Verify controller quorum, ISR, and PDBs.
2. Choose a worker node running a broker.
3. Drain the node per lab plan.
4. Watch pod rescheduling and volume attachment.
5. Verify broker recovery, ISR, and partition leaders.
6. Explain why a PDB does not protect against all node failures.

### Exercise 5: Migrating broker storage

1. Create a new broker-only node pool with a different `StorageClass`.
2. Wait for new brokers to become `Ready`.
3. Create a `KafkaRebalance` `remove-brokers` plan or corresponding reassignment plan.
4. Monitor replica movement and network/disk load.
5. Confirm old brokers retain no needed replicas.
6. Delete the old node pool per operator workflow.

## 18. Self-Check Questions

1. Why does a Kafka broker require a stable identity?
2. How does Kafka cluster ID differ from node ID?
3. Why does a pod ordinal not always equal a Kafka node ID?
4. Which identity properties does a StatefulSet provide?
5. Which component does Strimzi use to manage Kafka pods in current versions?
6. What properties does `KafkaNodePool` describe?
7. Why does a KRaft controller quorum require dedicated placement?
8. How does ephemeral storage differ from `persistent-claim`?
9. How are PVCs, PVs, and `StorageClass` related?
10. How does `deleteClaim` affect PVC lifecycle?
11. What are volume IDs used for in JBOD?
12. Which volume stores the KRaft metadata log?
13. How does topology spread differ from rack awareness?
14. Why can `required` anti-affinity leave pods `Pending`?
15. Why does rack awareness not distribute Kubernetes pods across zones by itself?
16. Why must partition replicas be reassigned before scaling down brokers?
17. What can happen if a broker's PVC is deleted?
18. Which scenarios does a PDB protect against, and which does it not?
19. Why should a controller pool not be scaled like a broker-only pool?
20. Which states must be verified before and after a rolling update?

## References

- [Strimzi 1.3.0 – Deploying and Managing Kafka](https://strimzi.io/docs/operators/1.3.0/deploying)
- [Strimzi 1.3.0 – Configuring Kafka and KafkaNodePool](https://strimzi.io/docs/operators/1.3.0/configuring)
- [Strimzi – Rack awareness and pod scheduling](https://strimzi.io/docs/operators/latest/configuring.html)
- [Kubernetes – StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes – Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes – Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes – Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes – Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)

Deploying Kafka on Kubernetes requires preserving both Kafka identity and storage identity. Persistent PVCs allow data to survive pod lifecycles; node pools manage broker/controller roles; topology spread governs where pods run; rack awareness enables Kafka to spread partition replicas across failure domains. When these four layers are designed together, a cluster can tolerate restarts, rescheduling, and node maintenance with controlled data risk.
