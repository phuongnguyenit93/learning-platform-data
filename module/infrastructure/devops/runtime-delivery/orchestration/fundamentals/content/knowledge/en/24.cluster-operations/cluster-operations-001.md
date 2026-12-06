# Adding, Draining, and Replacing Nodes While Maintaining Applications

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, a node is where Kubernetes schedules Pods and provides CPU, memory, storage, networking, and the container runtime. When a cluster needs to increase capacity, perform OS maintenance, upgrade kubelet, or replace a faulty machine, operators must add, drain, or replace nodes while keeping enough Pods ready to serve traffic.

Node operations are not merely increasing or decreasing the number of machines in a node pool. You must check capacity in the remaining failure domains, replica distribution, PodDisruptionBudgets (PDBs), storage topology, stateful workloads, DaemonSets, and graceful shutdown duration. A common workflow is to provision new nodes, verify node readiness, cordon the old node, drain Pods according to disruption policies, verify the application, and only then deprovision the node.

## 1. Role of a Node in the Cluster

A Kubernetes Node is a physical or virtual machine participating in the cluster. A node typically runs:

- kubelet: registers the node, receives assigned Pods, and manages container lifecycles.
- Container runtime: pulls images, creates sandboxes, and runs containers.
- CNI plugin: configures networking for Pods.
- CSI components: connects storage when workloads require volumes.
- Kube-proxy or an equivalent dataplane component: implements Service traffic routing depending on cluster configuration.
- System DaemonSets: log agents, metrics agents, network agents, storage agents, and node security agents.

A node reports status through conditions such as Ready, MemoryPressure, DiskPressure, PIDPressure, and NetworkUnavailable. A Ready node only indicates that kubelet and basic conditions are satisfied; it does not prove that every workload on the node has sufficient capacity or healthy dependencies.

## 2. Distinguishing Add Node, Cordon, Drain, and Deprovision

| Operation | Effect | Workload Impact |
|---|---|---|
| Add/provision | Creates a new machine and joins the node to the cluster | Increases capacity after the node becomes Ready and is used by the scheduler |
| Cordon | Marks the node as unschedulable | Existing Pods continue running; new Pods are not scheduled onto the node |
| Drain | Evicts eligible Pods from the node via the API | Controllers create replacement Pods on other nodes if capacity is available |
| Deprovision | Shuts down/deletes the machine in infrastructure or scales down the node pool | The node leaves the cluster; workloads must be migrated or recovered |
| Delete Node object | Deletes the Node object from the Kubernetes API | Does not automatically delete the VM/physical machine at the cloud provider |

Cordon does not move Pods. Drain performs cordon and eviction; you must check PodDisruptionBudgets and workload status. Deleting the Node object also does not replace the step of deprovisioning the machine in infrastructure.

## 3. Planning Before Replacing a Node

Before performing maintenance or replacing a machine, identify:

- The node to replace, its node pool, zone/rack, and the workloads running on it.
- Current capacity and remaining capacity after losing the node.
- Ready/Available replicas, topology spread, and anti-affinity.
- The PDB for each affected workload.
- PVCs, PVs, local storage, volume attachments, and StorageClass topology.
- DaemonSets, static Pods, and workloads using hostPath/host namespaces.
- Startup time, image pull time, readiness, and graceful termination duration.
- Quotas, autoscaler limits, Pod IPs, and cloud provider resource limits.
- Backup/replication and quorum for databases or stateful workloads.
- SLO targets, maintenance window, and rollback plan.

Do not start draining merely because a node is old or has an alert. First, prove that the cluster has enough capacity to reschedule workloads and that dependencies can continue serving traffic.

## 4. Calculating Capacity After Removing a Node

The scheduler places Pods based on requests and scheduling constraints. If a node has 8 allocatable CPUs and 32 GiB of allocatable memory, the Pods on the node might currently consume less, yet their total requests already occupy most of the capacity.

For example, a cluster has three nodes with equivalent allocatable capacity:

| Node | Allocatable CPU | Scheduled CPU Requests | Allocatable Memory | Scheduled Memory Requests |
|---|---:|---:|---:|---:|
| node-a | 8 CPU | 6 CPU | 32 GiB | 24 GiB |
| node-b | 8 CPU | 5 CPU | 32 GiB | 20 GiB |
| node-c | 8 CPU | 5 CPU | 32 GiB | 20 GiB |

If node-a is removed, node-b and node-c have only 16 allocatable CPUs and 64 GiB of allocatable memory combined. Workloads on node-a need an additional 6 CPU requests and 24 GiB of memory requests; total requests after migration will be 16 CPUs and 64 GiB, excluding DaemonSets, Pod overhead, system reservations, and headroom. In practice, you cannot consider a cluster to have sufficient capacity simply because the arithmetic sum equals allocatable capacity.

Reserve headroom for:

- DaemonSets and system Pods on each node.
- Pod surge during rolling updates or replacement Pods after eviction.
- CPU/memory fluctuations and increased workload traffic.
- A subsequent node failure in the same failure domain.
- Pod IPs, volume attachments, ephemeral storage, and quotas.
- Scheduler constraints that prevent free capacity from being usable on the required node or zone.

## 5. Adding a Node to the Cluster

With managed Kubernetes, the common approach is to increase the desired size of a managed node group or node pool. With a self-managed cluster, you must provision the machine, install the runtime/kubelet, provide bootstrap credentials, and register the node according to the cluster's procedure.

General workflow:

1. Select the node pool, instance type, zone, and capacity matching the workloads.
2. Increase the node count or create a new machine using infrastructure management tools.
3. Wait for the node to register and reach the Ready condition.
4. Verify the kubelet/container runtime version and node allocatable resources.
5. Confirm that CNI, CSI, kube-proxy/dataplane, and system DaemonSets are running.
6. Verify labels, taints, zone/hostname topology, and extended resources.
7. Test scheduling a controlled workload before draining the old node.

Verification commands:

~~~~bash
# View nodes and status
kubectl get nodes -o wide

# View conditions, taints, labels, and allocatable resources
kubectl describe node <new-node>

# View system Pods on the new node
kubectl get pods -A -o wide --field-selector spec.nodeName=<new-node>

# View current capacity and usage if Metrics Server is running
kubectl top node <new-node>
~~~~

A new node in the Ready state that has a NoSchedule taint or lacks a label required by workloads may still fail to receive Pods. Confirm that the scheduler can place the intended workloads before starting to drain the old node.

## 6. Verifying the New Node Is Truly Usable

Do not check only Ready=True. Confirm:

- CNI has assigned a Pod IP and Pods can communicate.
- DNS resolution works from Pods on the node.
- CSI can attach/mount the volumes required by workloads.
- Image registries are reachable and image pulls succeed.
- The node has the expected zone, instance type, architecture, and accelerators.
- Taints/tolerations, node affinity, and topology spread match.
- Required DaemonSets are Ready.
- Allocatable resources are sufficient for Pod requests and system overhead.

You can run a test Pod with a nodeSelector targeting the new node, perform a DNS lookup, connect to an internal service, and mount a test PVC. Delete the test workload after verification.

## 7. Labels and Taints When Managing Node Pools

Labels describe node attributes for the scheduler to select placement, for example:

- node.kubernetes.io/instance-type: instance type.
- topology.kubernetes.io/zone: zone.
- kubernetes.io/hostname: hostname.
- Custom labels for node pools, GPUs, workload classes, or reliability tiers.

Taints prevent Pods without matching tolerations from being scheduled onto a node. Common effects:

- NoSchedule: do not schedule new Pods unless they tolerate the taint.
- PreferNoSchedule: the scheduler tries to avoid the node if other options exist.
- NoExecute: may evict existing Pods that do not tolerate the taint.

Example of a node pool dedicated to batch workloads:

~~~~bash
kubectl label node <node-name> workload-class=batch
kubectl taint node <node-name> workload-class=batch:NoSchedule
~~~~

Batch Pods need the corresponding nodeSelector/affinity and toleration. Taints/tolerations are scheduling tools; they do not replace RBAC, admission policies, or network isolation. Do not add broad tolerations to every Pod because that defeats node pool separation.

## 8. Cordoning a Node Before Draining

The `kubectl cordon` command marks a node as unschedulable so the scheduler stops placing new Pods onto that node:

~~~~bash
kubectl cordon <old-node>
kubectl get node <old-node>
~~~~

The node remains in the Ready state if kubelet is healthy, but the SchedulingDisabled status indicates the node has been cordoned. Running Pods are not stopped and do not automatically move.

Cordoning creates an observation window before eviction. Check whether workloads create new Pods on that node via another controller or manual action; Pods with special tolerations may still exhibit different scheduling behavior depending on cluster configuration.

## 9. Draining a Node via the Eviction API

Drain requests Kubernetes to evict eligible Pods from the node. The Eviction API can honor PodDisruptionBudgets to limit the number of Pods experiencing voluntary disruption.

~~~~bash
kubectl drain <old-node> \
  --ignore-daemonsets \
  --timeout=10m
~~~~

The `--ignore-daemonsets` flag is necessary because drain does not automatically delete Pods managed by DaemonSets; the DaemonSet controller is responsible for maintaining Pods on eligible nodes. Drain may pause or be blocked if a PDB disallows eviction, Pods are not managed by a controller, or other conditions are not met.

Do not add `--delete-emptydir-data` mechanically. This flag confirms permission to delete Pods that have data in `emptyDir`; temporary local data will be lost when the Pod is deleted. Use it only after confirming the data can be recreated or does not need to be preserved.

Do not use `--force` to bypass warnings about Pods not managed by a controller without fully understanding the consequences. Unmanaged Pods may not be recreated after eviction.

## 10. PodDisruptionBudget Protects Available Pod Count

A PDB sets a limit on voluntary disruptions via the Eviction API, such as node draining:

~~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout-api
~~~~

With three Ready replicas, `minAvailable` set to 2 allows at most one Pod to undergo voluntary disruption at a time if other conditions are met. If the workload only has two Ready Pods left, draining may be blocked until more Pods become Ready or the policy is changed after a risk assessment.

You can use `maxUnavailable` instead of `minAvailable`. Choose one of the two fields based on how you express the target; do not declare both at the same time. PDBs do not control Deployment rolling updates; rollouts use `maxSurge` and `maxUnavailable` in the Deployment strategy.

PDBs do not protect against node crashes or all involuntary failures. If a node is suddenly lost, the Pod count can drop below the PDB threshold. PDBs also do not guarantee that replacement Pods will be scheduled successfully; the cluster still needs capacity.

## 11. Why Can Drain Be Blocked?

Common causes:

- The PDB disallows further disruption because the Ready Pod count is already at the minimum.
- The node still has Pods not managed by a Deployment, ReplicaSet, StatefulSet, or Job.
- A Pod uses local storage/emptyDir and drain requires confirmation of data loss.
- A Pod has finalizers or takes a long time to shut down.
- Other nodes lack CPU/memory or do not satisfy affinity/tolerations.
- A PVC cannot attach to a target node or the volume is topology-restricted.
- The namespace quota is insufficient to create replacement Pods.
- New Pods fail to become Ready due to image, probe, secret, or dependency errors.

Do not resolve this by bypassing all checks. Identify the Pod type and why eviction is blocked, then choose the appropriate action: add capacity, scale replicas, address the PDB, migrate data, or schedule downtime for workloads that cannot be safely moved.

## 12. Distributing Replicas So Node Failure Does Not Cause Service Outage

If all replicas reside on the same node, draining or losing that node can cause the service to lose all capacity. Distribute Pods across hostnames and zones according to availability goals.

Topology spread example:

~~~~yaml
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
~~~~

The hostname constraint attempts to distribute Pods evenly across nodes; the zone constraint encourages distribution across zones. `DoNotSchedule` enforces strict distribution but can leave Pods Pending when suitable nodes are unavailable. `ScheduleAnyway` prefers balance while still allowing scheduling when the skew cannot be satisfied.

Topology spread only controls placement. It does not provision nodes, guarantee capacity in another zone, or replace PDBs or load testing after a node loss.

## 13. Replacing Nodes Using the Add-Before-Remove Workflow

When replacing an old node with a new one, the safe approach is usually add-before-remove:

1. Provision a new node in the appropriate node pool/failure domain.
2. Verify that the node is Ready and CNI/CSI and DaemonSets are operating.
3. Verify capacity and test workload scheduling.
4. Cordon the old node to stop receiving new Pods.
5. Drain the old node, monitoring PDBs and Pod replacements.
6. Confirm new Pods are Ready/Available and Services have valid endpoints.
7. Check metrics, latency, error rates, and dependencies.
8. Deprovision the old machine via the node group/cloud provider or infrastructure system.
9. Confirm the Node object is deleted automatically or remove it per platform procedures.
10. Monitor the cluster after the change and update inventory.

If you deprovision before draining, workloads can be lost abruptly and volumes may require recovery. If you only delete the Node object without deprovisioning the VM, costs and the old machine may persist outside the cluster.

## 14. Draining and DaemonSet-Managed Workloads

DaemonSets typically run one Pod on each eligible node, such as CNI agents, log collectors, or node monitoring agents. Draining requires the `--ignore-daemonsets` flag because these Pods are managed per node and are not migrated the way Deployment Pods are.

When a node is removed, the DaemonSet controller maintains Pods on the remaining eligible nodes. Before deprovisioning a node, confirm that critical DaemonSets are running on the new node. If CNI or CSI DaemonSets are not Ready, application Pods may fail to configure networking or mount volumes properly.

Static Pods are managed by kubelet from manifests on the node and typically have mirror Pods in the API. They are not migrated by a Deployment controller. Self-managed control plane nodes require separate procedures to maintain static Pods and control plane components.

## 15. Stateful Workloads and PersistentVolumes

Stateful workloads require special planning because Pods can be bound to PVCs/PVs, identities, and node-local data.

- PVCs/PVs may be restricted by zone or topology.
- `ReadWriteOnce` volumes are typically mounted read-write on only one node at a time depending on driver semantics.
- After the old Pod terminates, CSI must detach the volume from the old node and attach it to the new node.
- If the old node loses connectivity, the volume may still be considered attached; force-detaching at the wrong time can cause corruption.
- Local PersistentVolumes bind data to a specific node and do not automatically migrate to another node.
- Databases must preserve replication, quorum, and member replacement ordering.

Before draining stateful workloads:

1. Check backups, snapshots, and replication lag.
2. Confirm the target node is within the topology supported by the volume.
3. Check database member/quorum status.
4. Stop or step down the leader according to the operator/database guide.
5. Evict one Pod at a time in the supported order.
6. Wait for detach/attach and Pod Ready.
7. Verify data, replication, and quorum before proceeding to the next member.

Do not force-delete Pods or detach volumes merely to finish draining faster. If a node suffers a hard failure, follow the recovery procedure of the CSI driver and storage provider.

## 16. StatefulSets and Quorum

A StatefulSet maintains stable ordinals and identities. When a Pod is evicted, the controller can recreate the Pod with the same ordinal on another node if storage and scheduling permit. For quorum-based databases, replacing a member can affect read/write availability or leader election.

For example, a database group with three voters typically needs two votes for a majority. If two members are drained simultaneously, the system can lose quorum. A PDB can reduce the risk of voluntary eviction, but its selector must be configured correctly and it does not replace understanding quorum mechanics.

Perform maintenance one member at a time, wait for replication to stabilize, and then continue. Follow the operator and database documentation for rolling restarts, membership changes, failover, and recovery.

## 17. emptyDir, hostPath, and Local Data

`emptyDir` lives for the lifecycle of a Pod. When drain evicts a Pod and it is recreated on another node, `emptyDir` data from the old Pod is not transferred to the new Pod.

`hostPath` points to the node's filesystem. If the Pod is recreated on a different node, that path might not exist or might contain different data. Local PVs have node affinity and cannot be treated as shared storage.

Before draining, inspect volumes:

~~~~bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get pvc -n <namespace>
kubectl get pv
~~~~

If local data must be preserved, back it up or migrate it according to application procedures before eviction. The `delete-emptydir-data` flag is an acknowledgment of accepting temporary data loss, not a data recovery option.

## 18. Node Autoscalers and Scale-Down

Cluster Autoscaler or a provider's node autoscaling can add nodes when Pods are Pending due to insufficient capacity and a suitable node group exists. When nodes are underutilized, the autoscaler may propose a scale-down by cordoning/draining the node and moving Pods.

Scale-down can be blocked by:

- A PDB disallowing eviction.
- Pods with local storage or annotations preventing disruption under autoscaler policy.
- Pods not managed by a controller.
- Node affinity or taints preventing Pods from moving to other nodes.
- Lack of a suitable node group or insufficient remaining capacity.
- Volume topology and attachments preventing migration.

An autoscaler does not replace a maintenance plan. If capacity must be maintained immediately when a node fails, you need headroom or standby nodes; provisioning new nodes incurs latency.

## 19. Node Version Maintenance and Upgrades

OS, kernel, kubelet, or container runtime upgrades are typically performed by node pool and in waves:

1. Check the Kubernetes version skew policy and runtime/CNI/CSI compatibility.
2. Create or upgrade the new node pool according to the platform strategy.
3. Verify new nodes are Ready and system DaemonSets are compatible.
4. Cordon/drain old nodes one at a time or in small batches.
5. Observe workloads, PDBs, storage, and error rates.
6. Proceed to the next batch once the system is stable.
7. Remove old nodes and update inventory.

Managed Kubernetes may provide surge capacity or rolling node upgrades. Parameters like `maxUnavailable`/`maxSurge` and drain behavior vary by provider; read the documentation for the specific node pool in use. Do not assume control plane upgrades and node pool upgrades happen as a single simultaneous operation.

## 20. Graceful Shutdown and Drain Duration

When a Pod is evicted, Kubernetes requests the Pod to terminate and applies `terminationGracePeriodSeconds`. The application can receive SIGTERM, run its `preStop` hook, stop accepting new traffic, and finish in-flight requests.

To reduce errors during node replacement:

- Readiness must turn false when the application begins draining.
- Proxies/load balancers need time to update endpoints.
- HTTP servers must stop accepting new requests and finish active ones.
- Workers must stop pulling new jobs and finish or release leases.
- Consumers must ack messages only after successful processing and allow incomplete messages to be retried.
- The application must exit before the grace period expires or have a recovery path if killed.

Node drain duration depends on the slowest Pod, PDBs, eviction, volumes, and scheduling. Set an operational timeout that is sufficiently long and monitor progress rather than terminating the machine on a hard timer without checking Pod status.

## 21. Controlled Node Replacement Workflow

~~~~mermaid
flowchart TD
    A[Assess SLO, PDB, storage, and capacity] --> B[Add new node]
    B --> C{Node Ready and system agents healthy?}
    C -->|No| D[Investigate new node, keep old node]
    D --> B
    C -->|Yes| E[Verify placement and capacity]
    E --> F[Cordon old node]
    F --> G[Drain via Eviction API]
    G --> H{Pods migrated and Ready?}
    H -->|No| I[Investigate PDB, scheduling, volume]
    I --> G
    H -->|Yes| J[Verify SLO and endpoints]
    J --> K[Deprovision old node]
    K --> L[Monitor cluster after replacement]
~~~~

If new node verification fails, keep the old node and halt the procedure. If drain is blocked, do not delete the machine to force progress; resolve the root cause and re-evaluate availability impact.

## 22. Common Operational Commands

~~~~bash
# View nodes and scheduling status
kubectl get nodes
kubectl describe node <node-name>

# Prevent scheduler from placing new Pods on the node
kubectl cordon <node-name>

# Move Pods via the Eviction API
kubectl drain <node-name> --ignore-daemonsets --timeout=10m

# View PDBs and remaining allowed disruptions
kubectl get pdb -A
kubectl describe pdb <pdb-name> -n <namespace>

# View which Pods are running on a node
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>

# View PVCs/PVs and topology
kubectl get pvc -A
kubectl get pv
kubectl describe pvc <pvc-name> -n <namespace>

# View workloads and endpoints after draining
kubectl get deployments,statefulsets -A
kubectl get endpointslices -A

# Allow node to receive new Pods if maintenance is canceled
kubectl uncordon <node-name>
~~~~

`kubectl uncordon` only allows the scheduler to place new Pods onto the node again; it does not automatically restore Pods that were drained. Workload controllers must create replacement Pods according to desired state.

## 23. Scenario: Drain Blocked by PDB

An API has three replicas and a PDB with `minAvailable` equal to 2. One Pod is NotReady due to a dependency failure, leaving only two Available Pods. When draining the node hosting one of these two Pods, the Eviction API may reject the request because it would drop the available Pod count below two.

How to handle:

1. Check `kubectl describe pdb` and the `disruptionsAllowed` count.
2. Identify why the replica is not Ready.
3. Recover the Pod or scale up replicas if the cluster has capacity.
4. Wait for the new Pod to become Ready/Available.
5. Retry the drain once the PDB permits it.

Only modify a PDB after assessing the SLO and obtaining appropriate approval. Lowering `minAvailable` to drain faster can leave the service without fault tolerance during maintenance.

## 24. Scenario: Pods Pending After Drain

The old node is cordoned and drained; replacement Pods are created but remain Pending. Common causes:

- Remaining nodes lack sufficient CPU/memory requests.
- The Pod has a nodeSelector/affinity matching only the old node.
- Tolerations or taints do not match.
- Topology spread requires a zone/hostname that currently lacks capacity.
- The PVC is available only in another zone or CSI has not detached the old volume yet.
- Namespace ResourceQuota is exhausted.
- Pod IP or per-node Pod count limit has been reached.

Use `kubectl describe pod` to inspect `FailedScheduling` events, then check node allocatable resources, labels, taints, quotas, and PVCs. If the workload cannot be scheduled, keep the old node if it is still viable and restore capacity before deprovisioning.

## 25. Scenario: Old Node Loses Connectivity Abruptly

When a node becomes NotReady or unreachable, Pods may enter Unknown/Terminating and controllers may create replacement Pods via node failure detection. This is an involuntary disruption; a PDB cannot prevent node loss and does not guarantee avoiding downtime.

For stateful workloads, replacement Pods may fail to start because volumes remain attached to the old node. Do not force-detach before verifying that the old node has stopped writing data; follow the cloud provider/CSI recovery procedure to prevent two nodes from writing to the same volume simultaneously.

Once the node recovers or is confirmed lost, check:

- Node conditions and leases/heartbeats.
- Old Pods, new Pods, and UIDs.
- Volume attachments and CSI events.
- Database replication/quorum.
- EndpointSlices and request error rates.
- Node group/cloud instances to replace the machine and clean up old resources.

## 26. Pre-, During-, and Post-Maintenance Checklist

**Before maintenance**

- Identify the exact node, node pool, and failure domain.
- Verify capacity and headroom after removing the node.
- Check PDBs, Ready/Available replicas, and topology spread.
- Check DaemonSets, static Pods, local storage, PVCs/PVs, and volume attachments.
- Verify backups, replication, and quorum for stateful workloads.
- Add replacement nodes and verify CNI/CSI/DaemonSets.
- Announce the maintenance window and prepare a rollback plan.

**During maintenance**

- Cordon the old node.
- Drain one node at a time or in small batches.
- Monitor PDBs, evictions, Pending Pods, and termination.
- Verify new Pods are Ready/Available and Service endpoints are updated.
- Monitor latency, error rates, saturation, and business SLIs.
- Halt the procedure if capacity or SLOs degrade beyond thresholds.

**After maintenance**

- Deprovision the old machine via the appropriate infrastructure system.
- Confirm the Node object and cloud instance have been cleaned up.
- Verify node count, allocatable resources, DaemonSets, and autoscalers.
- Verify PVCs/PVs, database quorum, and data integrity.
- Check workload distribution and endpoints.
- Update inventory, maintenance records, and runbooks.
- Monitor the cluster over a stabilization period.

## 27. Key Takeaways

- Adding a node increases capacity only once the node is Ready, has CNI/CSI/DaemonSets running, and satisfies scheduling constraints.
- Cordon stops new Pods from being scheduled; drain evicts Pods via the API; deprovision removes the machine in infrastructure.
- Draining requires the `ignore-daemonsets` flag; `emptyDir` data may be lost if Pod deletion is permitted.
- PDBs limit voluntary disruptions but do not protect against node crashes and do not replace capacity planning.
- Replicas should be distributed across nodes/zones using topology spread or anti-affinity to reduce failure domain impact.
- StatefulSets, PVCs, local PVs, and database quorum require dedicated maintenance procedures; never force-detach volumes arbitrarily.
- Autoscalers can add/remove nodes but are subject to quotas, provisioning time, PDBs, and scheduling constraints.
- Safe node replacement typically follows add-before-remove: add new node, verify, cordon/drain old node, verify application, and only then deprovision.
- Pod Running/Ready status, EndpointSlices, latency, and business SLIs must be verified after each drain wave.
- Deleting a Node object does not automatically delete the cloud machine; complete deprovisioning and update inventory.

When adding, draining, and replacing nodes in controlled steps, the cluster maintains sufficient capacity and failure tolerance during maintenance while workloads have time to recover and storage is handled according to its proper lifecycle.
