# Controlled Workload Migration While Honoring Disruption Limits

During node maintenance, node pool replacement, OS upgrades, or workload migration to new infrastructure, Kubernetes must stop Pods in the old location and create replacement Pods in a suitable new location. This process is commonly called draining and rescheduling. It is not live migration: the old Pod is terminated according to the Kubernetes lifecycle, the controller creates a new Pod, and the application must tolerate the transition period, including dropped connections or retried work.

Safe migration requires coordinating three factors: **remaining serving capacity**, **voluntary disruption limits**, and **ability to restart workloads in the new location**. PodDisruptionBudgets (PDBs) help limit how many Pods can be disrupted via the Eviction API; the scheduler needs enough capacity and matching topology to place replacement Pods; and applications need graceful shutdown and recovery capability. Running a drain command without verifying these conditions can cause a service to lose quorum, lack endpoints, or suffer prolonged outage.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to know how to prepare a node for maintenance, migrate workloads step by step, read PDBs, verify capacity and storage, handle un-evictable Pods, and return the node to the cluster after maintenance completes.

## 1. What Does Moving a Pod in Kubernetes Actually Mean?

A Pod is the unit of deployment and scheduling. When a Pod is evicted from a node, Kubernetes does not transfer its exact process state and memory to another node. For workloads managed by a Deployment, ReplicaSet, StatefulSet, or Job, the controller creates a replacement Pod according to desired state. The new Pod may have a different UID and IP; volumes are reattached depending on the storage backend's capabilities.

A drain typically consists of these actions:

1. Prevent the scheduler from placing new Pods on the node by marking the node unschedulable.
2. Request eviction of eligible Pods on the node.
3. The API server checks admission and PDBs if eviction goes through the Eviction API.
4. Kubelet terminates the Pod according to its termination grace period.
5. The controller detects missing replicas and creates replacement Pods.
6. The scheduler finds another node satisfying requests, affinity, taints, topology, and storage constraints.
7. The new Pod starts, passes readiness, and its endpoint is put back into service.

~~~mermaid
flowchart TD
    A["Select node for maintenance"] --> B["Cordon node"]
    B --> C["Check PDB and capacity"]
    C --> D["Drain: Eviction API"]
    D --> E{"PDB allows?"}
    E -->|"No"| F["Stop, restore health, or adjust plan"]
    F --> C
    E -->|"Yes"| G["Old Pod graceful termination"]
    G --> H["Controller creates replacement Pod"]
    H --> I["Scheduler picks suitable node"]
    I --> J{"Capacity and storage available?"}
    J -->|"No"| K["Pod Pending; resolve capacity/constraint"]
    J -->|"Yes"| L["New Pod Ready"]
    L --> M["Verify SLO and replicas"]
    M --> N["Maintain node"]
    N --> O["Uncordon after verification"]
~~~

The result is that the workload restarts on another node if possible. Applications may drop open connections, need to retry requests, or recover in-progress tasks. Therefore, drain should be treated as a controlled disruption event, not a transparent migration operation.

## 2. Cordon, Drain, and Uncordon

Three operations commonly used during node maintenance:

| Operation | Effect | When to Use |
|---|---|---|
| Cordon | Marks the node unschedulable, preventing new Pods from being scheduled onto it. | Preparing for maintenance or stopping acceptance of new workloads. |
| Drain | Evicts eligible Pods from the node, usually through the Eviction API. | Moving workloads off a node prior to maintenance. |
| Uncordon | Allows the scheduler to place new Pods onto the node again. | After maintenance and verifying the node operates normally. |

### 2.1. Cordon Does Not Move Running Pods

The `cordon` command only changes the node's schedulable status. Running Pods remain in place and continue operating. New Pods created by controllers will not be placed on that node by the scheduler, except in special cases such as Pods specifying the node directly or workloads with custom scheduling behavior.

~~~bash
kubectl cordon worker-03
kubectl get nodes
~~~

After cordoning, the node typically shows `SchedulingDisabled`. This does not mean the node is powered off or Pods have stopped.

### 2.2. Drain Performs Eviction

The `drain` command marks the node unschedulable and then requests eviction of movable Pods. For example:

~~~bash
kubectl drain worker-03 \
  --ignore-daemonsets \
  --timeout=10m
~~~

The `ignore-daemonsets` flag allows drain to skip Pods managed by DaemonSets. These Pods typically remain on the node until the node is shut down or the DaemonSet controller changes desired state; drain does not delete them.

Drain can be blocked by PDBs, Pods not managed by a controller, local data, volumes, or termination times. When drain does not finish, read the messages and identify which Pod is blocking it rather than defaulting to `force` to bypass all checks.

### 2.3. Uncordon After Maintenance

After the node is patched, rebooted, or reconfigured, check Node Ready, kubelet, container runtime, CNI, CSI, and essential DaemonSets before letting the scheduler use it again.

~~~bash
kubectl get node worker-03
kubectl describe node worker-03
kubectl uncordon worker-03
kubectl get pods -A -o wide
~~~

Uncordon only re-enables scheduling. It does not automatically restore deleted Pods if the controller no longer has desired replicas or the workload cannot be scheduled due to constraints.

## 3. What Does a PodDisruptionBudget Protect?

A PodDisruptionBudget (PDB) sets a voluntary disruption limit for a group of Pods selected by a label selector. It is commonly used to protect workloads during operations like node drains or tools calling the Eviction API.

A PDB specifies how many Pods can be disrupted at once while maintaining a defined level of availability. Two common ways to declare it:

- **minAvailable:** minimum number of Pods that must remain available after an eviction.
- **maxUnavailable:** maximum number of Pods that can be unavailable due to disruption in the selected group.

Choose only one of these two fields per PDB. Values can be integers or percentages. With percentages, Kubernetes rounds according to API rules to compute Pod counts; verify actual results when replica counts are small.

### 3.1. minAvailable Example

An API has four replicas and needs at least three Pods available during maintenance:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api-pdb
  namespace: production
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: checkout-api
~~~

If all four Pods are healthy and available, the PDB typically permits one voluntary disruption at a time. After one Pod is evicted, the controller creates a replacement Pod. The PDB allows the next disruption only after available Pods have recovered enough to meet the budget.

A PDB does not guarantee that the new Pod will be Ready immediately. If the replacement Pod stays Pending due to insufficient capacity or startup errors, the PDB may continue blocking drains of other nodes.

### 3.2. maxUnavailable Example

With six replicas, you can allow at most one Pod unavailable in the group:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: worker-pdb
  namespace: batch
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: invoice-worker
~~~

If the goal is to allow up to 20% of replicas to be disrupted, you can use `maxUnavailable: 20%`. Note that percentages are calculated against the current replica count and rounded per API rules; for small Pod groups, a percentage may equate to one Pod or differ from expectations.

### 3.3. A PDB Is Not the Desired Replica Count

Deployments or StatefulSets declare desired replicas. A PDB describes acceptable voluntary disruption. The two configurations are related but do not replace each other.

For example, a Deployment has three replicas and a PDB with `minAvailable` 3. The PDB does not make the Deployment create a fourth replica; it may block all voluntary evictions until available Pods exceed or satisfy the budget under the current state. If exactly three Pods are available, draining a node hosting one Pod in the group can be blocked.

To maintain a node while keeping three Pods serving, you may need to temporarily scale replicas up to four, wait for the new Pod to become Ready, and then drain. Account for capacity for the extra replica and verify they are distributed across different nodes/failure domains.

### 3.4. PDBs Only Protect Voluntary Disruptions via the Eviction API

PDBs are primarily enforced when a client uses the Eviction API, such as `kubectl drain`. They cannot prevent all types of disruption:

- Node crashes, power loss, or abrupt disconnects.
- Kernel panics or hardware failures.
- Pods deleted directly via standard DELETE operations.
- Certain administrative actions or controllers that bypass the Eviction API.
- Deployments or StatefulSets performing rolling updates according to their own controller strategies.

Deployment rolling updates are controlled by `maxSurge` and `maxUnavailable` in the Deployment strategy. PDBs do not replace those fields and are not a Deployment/StatefulSet rollout control mechanism.

### 3.5. Selectors Must Match the Right Workload

A PDB only counts Pods selected by its label selector. If the selector does not match, the PDB may fail to protect the intended workload. With `policy/v1`, an empty selector can select all Pods in the namespace; avoid unintentional empty selectors.

A Pod selected by multiple PDBs can cause evictions to be rejected due to ambiguous budgets. Design non-overlapping selectors and verify the actual list of matched Pods before maintenance.

### 3.6. Unhealthy Pods and unhealthyPodEvictionPolicy

If a Pod is already unhealthy or not Ready, a PDB can block draining depending on budget status and policy. On clusters supporting the `unhealthyPodEvictionPolicy` field, you can consider `AlwaysAllow` to permit evicting unhealthy Pods; the default `IfHealthyBudget` behaves more conservatively.

Do not change policies merely to let drain pass. Determine whether an unhealthy Pod is the last remaining copy, holds data, or is actively recovering. Check the Kubernetes version and API semantics before using this field.

## 4. Reading PDB Status Before Draining

Before maintenance, inspect PDBs and available Pod counts:

~~~bash
kubectl get pdb -A
kubectl describe pdb checkout-api-pdb -n production
kubectl get pods -n production -l app=checkout-api
~~~

Status fields to watch (viewable via `kubectl describe pdb` or API status):

| Field | Meaning |
|---|---|
| DISRUPTIONS ALLOWED | Number of voluntary evictions currently permitted by the budget. |
| CURRENT / currentHealthy | Number of Pods currently healthy in the PDB group. |
| DESIRED / desiredHealthy | Number of healthy Pods required under the current policy. |
| MIN AVAILABLE | Configured `minAvailable` threshold, if that field is used. |
| EXPECTED PODS / expectedPods | Expected number of Pods belonging to the group selected by the PDB. |

If `disruptionsAllowed` is 0, the next eviction may be blocked. This can happen because the workload is short on Ready replicas, the PDB is too strict, the selector is wrong, or replacement Pods have not recovered yet.

A PDB is not a queue that guarantees eviction will automatically finish after a delay. When the budget has no room, restore availability, add replicas/capacity, or adjust the maintenance plan.

## 5. Capacity Must Be Sufficient to Place Replacement Pods

PDBs allow disruption based on availability; the scheduler needs resources and valid placement to run replacement Pods. Both conditions must be met simultaneously.

When draining a node, the requests of migrated Pods must be absorbed by the remaining nodes. Calculate capacity using Node Allocatable and total scheduled requests, not merely instantaneous CPU usage.

A capacity checklist:

- Remaining allocatable CPU and memory on other nodes.
- Requests of drained Pods plus requests of existing workloads.
- DaemonSets and system workloads on remaining nodes.
- HPA `maxReplicas`, Deployment `maxSurge`, and Job parallelism.
- Taints/tolerations, `nodeSelector`, and node affinity.
- Pod anti-affinity and topology spread constraints.
- GPUs, ephemeral storage, and specialized devices.
- Namespace `ResourceQuota` and `LimitRange`.
- PVC topology, volume attach limits, and CSI capacity.
- Whether the autoscaler can add nodes in the right node pool and how long that takes.

### 5.1. Capacity Before and After Drain Example

A cluster has four nodes, each with 8 allocatable CPUs. Total capacity is 32 CPUs. Current workloads request 24 CPUs, distributed fairly evenly. One node needing maintenance runs workloads requesting 6 CPUs in total.

The three remaining nodes have a total of 6 unrequested allocatable CPUs. In aggregate, this barely fits the 6 CPU requests needing rescheduling, leaving zero headroom. If the workload to migrate is a single Pod requesting 6 CPUs, no single node has 6 free CPUs individually because each node only has about 2 CPUs free; that Pod will stay Pending even though total free cluster capacity is 6 CPUs. If the workload consists of several small Pods, they can be distributed if affinity, topology, and other constraints allow.

| Metric | Before Drain | After Removing One Node |
|---|---:|---:|
| Nodes | 4 | 3 |
| Allocatable CPU | 32 CPU | 24 CPU |
| Current total requests | 24 CPU | 18 CPU still running on other nodes |
| Requests needing reschedule | 6 CPU on maintenance node | Must add 6 CPU onto three remaining nodes |
| Available request capacity | 8 CPU cluster-wide | Must verify per-node distribution and constraints |

Total capacity after draining is 24 CPUs, with 18 CPU requests already on the three remaining nodes and 6 CPUs needing placement. In total, the workload barely fits with no headroom for surge or load spikes. Pods larger than per-node free capacity, additional DaemonSets, or restrictive affinity/zone spread can leave Pods Pending even when aggregate math looks sufficient.

### 5.2. Cluster Autoscaler Is Not an Instant Solution

Cluster Autoscaler or a node provisioning controller can add nodes when Pods are Pending due to resource shortages and a suitable node group exists. This takes time to provision VMs, bootstrap nodes, install CNI/CSI, and register the node.

Do not begin draining under the assumption that new nodes will appear instantaneously. If maintenance has a deadline, have spare capacity ready before draining or plan load migration in small groups. Check Pending Pods and events to see whether the autoscaler recognizes the demand.

## 6. Graceful Termination and Disruption Time Limits

When a Pod is evicted, Kubernetes starts the termination process. The control plane updates endpoints and kubelet handles the Pod lifecycle; endpoint changes propagate asynchronously to proxies and the dataplane. The application must stop accepting new requests, finish or checkpoint active work, and exit before the termination grace period expires.

Key fields:

- **terminationGracePeriodSeconds:** total time allowed for Pod termination before containers are forcibly stopped.
- **preStop:** lifecycle hook running before kubelet sends the process termination signal; hook duration counts toward the grace period.
- **SIGTERM:** signal applications typically receive to begin graceful shutdown.
- **SIGKILL:** sent when the grace period expires and containers have not exited.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: example/checkout-api:3.2.0
          lifecycle:
            preStop:
              httpGet:
                path: /drain
                port: 8080
~~~

The `/drain` endpoint is logic implemented by the application. It can switch the server into a state refusing new requests or ask a proxy to close connections per policy. Kubernetes does not inherently understand what this endpoint means.

Check the longest request duration, gRPC streams, WebSockets, message processing, and data flushing. If tasks can run longer than the grace period, you need checkpoints, retries, or a safe work handoff mechanism. A PDB does not protect open requests from being interrupted when a Pod terminates.

## 7. Stateful Workloads and Persistent Storage

Migrating stateless Pods is generally easier than StatefulSets because new Pods can start and fetch state from external services. Stateful workloads may attach PVCs, preserve ordinal identities, and depend on volume topology.

Before draining a node hosting a StatefulSet, verify:

- Which PVCs the Pod has and which zone/node the PVs reside in.
- Whether the StorageClass uses `volumeBindingMode: WaitForFirstConsumer`.
- Whether the CSI driver supports detaching/attaching to another node.
- Whether the volume has fixed node affinity or zone affinity.
- Whether the application uses replication/quorum and data is synchronized.
- Whether disrupting the Pod will break quorum or lose the leader.
- Whether tested backups and recovery procedures exist.

### 7.1. Volume Topology Can Prevent Rescheduling

A local PV or a volume available only in a single zone can prevent a replacement Pod from running on another node. The Pod will stay Pending even if the PDB permits eviction and the cluster has spare CPU/memory.

With a local PersistentVolume, data is tied to a specific node. Drain can make the Pod leave the node, yet the PV remains bound to the old node; the scheduler cannot automatically copy data to a new node. You need replication/backup solutions or dedicated maintenance plans for those workloads.

With cloud block volumes, a volume can reattach to another node in the same zone if CSI and the backend support it. If that zone is unavailable or attach limits are reached, the Pod may wait a long time.

### 7.2. StatefulSets and Quorum

For database clusters or consensus systems, the Ready Pod count is not the only criterion. Confirm quorum, leader status, replication lag, and failover capability before evicting a member.

For example, a three-member system requires a quorum of two. If two members are drained simultaneously or one member has already failed, evicting one more member can cause the system to lose quorum. A PDB with `minAvailable` 2 can help limit voluntary disruptions to one at a time, but it does not replace checking database health and topology.

Maintain one member at a time according to the application runbook, waiting for the replacement member to sync and rejoin quorum before proceeding to the next member.

## 8. DaemonSets, Static Pods, and Unmanaged Pods

Not every Pod on a node is drained the same way.

| Pod Type | Behavior During Drain | Notes |
|---|---|---|
| Deployment/ReplicaSet | Typically evicted; controller creates replacement Pod. | Check replicas and PDBs. |
| StatefulSet | Can be evicted; controller recreates matching ordinal. | Check PVCs, quorum, and topology. |
| Job/CronJob | Pod can be evicted and Job controller may create a replacement depending on state. | Check idempotency, retries, and deadlines. |
| DaemonSet | Skipped by drain when `ignore-daemonsets` is used; Pod remains bound to node. | Do not use drain to delete DaemonSet Pods like normal workloads. |
| Static/mirror Pod | Managed by kubelet via node manifests; cannot be handled like normal Pods via the API. | Requires separate manifest/node management. |
| Pod without a controller | No controller recreates it after deletion. | Drain usually requires `force`; confirm before deleting. |

### 8.1. DaemonSets

DaemonSets ensure Pods run on matching nodes, such as CNI, log agents, or node monitoring. Drain typically needs the `ignore-daemonsets` flag to skip these Pods. They stay on the node and stop when the node shuts down or when DaemonSet/node policies change.

Do not omit DaemonSets from capacity planning. When a new node joins, DaemonSets can launch system Pods and consume CPU/memory before application workloads are scheduled.

### 8.2. Unmanaged Pods

Pods created directly without an owner controller will not automatically reappear after being evicted or deleted. `kubectl drain` typically refuses to handle these Pods unless `force` is used.

Use `force` only after verifying the owner, data, and recreatability. If a Pod holds unique state or uncheckpointed work, deleting it can lose data or progress.

### 8.3. emptyDir and Local Data

Drain may reject Pods using `emptyDir` unless permission to delete the data is explicitly confirmed. The `delete-emptydir-data` flag lets drain proceed and accepts that `emptyDir` data is lost when the Pod is deleted.

Do not use this flag if the application stores data in `emptyDir` that must be preserved without checkpoints or another copy. Data in the writable container layer is also not preserved when a Pod is recreated.

## 9. Drain Flags and Risks

Common flags:

| Flag | Meaning | Usage |
|---|---|---|
| `ignore-daemonsets` | Skips Pods managed by DaemonSets. | Standard when draining regular nodes. |
| `delete-emptydir-data` | Accepts deletion of `emptyDir` data on drained Pods. | Use only when temporary data can be lost. |
| `force` | Allows handling Pods without a managing controller or certain cases drain normally rejects. | Use only after verifying owner and recoverability. |
| `grace-period` | Overrides graceful termination time for drained Pods. | Avoid setting lower than the time the app needs to shut down. |
| `timeout` | Limits total time drain waits to complete. | Prevents hanging indefinitely; timeout does not mean Pods were drained. |
| `disable-eviction` | Uses delete instead of the Eviction API, bypassing PDBs. | Do not use in normal maintenance workflows. |

Example drain accepting `emptyDir` loss:

~~~bash
kubectl drain worker-03 \
  --ignore-daemonsets \
  --delete-emptydir-data \
  --timeout=15m
~~~

The `disable-eviction` flag bypasses PDBs and can cause disruptions exceeding the budget. Do not use it to overcome a PDB blocking drain without a break-glass decision, blast radius assessment, and owner notification.

Do not add `force` or `delete-emptydir-data` out of habit. Read the drain output to pinpoint the exact Pod blocking progress and pick flags matching data and policy requirements.

## 10. Safe Node Maintenance Workflow

A production maintenance workflow should include preflight checks, node-by-node draining, workload verification, and node completion.

### Phase A: Preflight

1. Identify the node, maintenance reason, expected duration, and responsible person.
2. List Pods running on the node and each Pod's owner.
3. Inspect PDBs, `disruptionsAllowed`, current/desired counts, and Ready replicas.
4. Check capacity on remaining nodes and autoscaling capability.
5. Inspect PVCs/PVs, local storage, topology, and volume attachments.
6. Confirm database/quorum and replication status.
7. Check current alerts, error rates, latency, and SLOs.
8. Pause or adjust CronJobs/batch jobs that might spike load during maintenance if needed.

Inspection commands:

~~~bash
kubectl get node worker-03
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
kubectl get pdb -A
kubectl get pods -n production -l app=checkout-api
kubectl get pvc -A
kubectl get pv
kubectl describe node worker-03
~~~

### Phase B: Cordon and Drain

Cordon the node to stop new Pods from being scheduled onto it. Then drain per plan while watching PDBs, Pod terminations, Pending Pods, and endpoint availability.

~~~bash
kubectl cordon worker-03

kubectl drain worker-03 \
  --ignore-daemonsets \
  --timeout=15m
~~~

If drain is blocked:

- Read the Pod and PDB preventing eviction.
- Check Pod readiness and whether the controller can create replacement Pods.
- Verify other nodes still have capacity.
- Restore health or temporarily scale replicas up if appropriate.
- Halt the operation if continuing could break availability/quorum.
- Do not bypass PDBs just to finish maintenance faster.

### Phase C: Verify the Drained Node

~~~bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
kubectl get pdb -A
kubectl get pods -n production -l app=checkout-api
kubectl get events -A --sort-by=.lastTimestamp
~~~

Confirm application Pods have left the node or only expected DaemonSet/static Pods remain. Check that replacement Pods on other nodes are Ready, Services have endpoints, and SLOs are stable.

If replacement Pods are Pending, do not shut down the node or proceed to drain other nodes. Investigate `FailedScheduling`, volume attachments, quotas, and topology.

### Phase D: Maintain and Uncordon

Once drain completes, perform upgrades or repairs on the node per the infrastructure runbook. When the node returns:

1. Check that the node is Ready and kubelet version matches expectations.
2. Check CNI, CSI, runtime, kube-proxy, or dataplane.
3. Check DaemonSets and system Pods.
4. Confirm no abnormal conditions like MemoryPressure or DiskPressure exist.
5. Uncordon the node if it is cleared to accept workloads.
6. Monitor newly scheduled Pods and cluster metrics.

~~~bash
kubectl get node worker-03
kubectl describe node worker-03
kubectl uncordon worker-03
kubectl get pods -A -o wide
~~~

Do not uncordon an unhealthy node merely to reduce the unschedulable node count. If the node needs isolation, keep it cordoned and handle it per the incident process.

## 11. Migrating Workloads to a New Node Pool or Infrastructure

Sometimes the goal is not merely maintaining one node, but migrating workloads from an old node pool to a new one—for example, changing instance types, separating batch from online workloads, or moving to another zone.

The process requires updating placement policies:

- Labels on the new node pool.
- Taints/tolerations if workload isolation is needed.
- Node affinity or `nodeSelector` in Pod templates.
- Topology spread and anti-affinity.
- StorageClass, volume topology, and CSI capabilities.
- Resource requests suited to the new node type.
- Cluster Autoscaler/node group capacity and cloud quotas.

Do not cordon/drain the entire old node pool before verifying that workloads can run on the new node pool. If Pod templates still require labels existing only on old nodes, replacement Pods will stay Pending after drain.

A safe strategy is to open the new node pool, test scheduling with a portion of replicas or a canary workload, gradually shift workloads, and then drain the old node pool one node or small group at a time.

## 12. Limiting Concurrent Node Drains

Even when each PDB allows one disruption, draining multiple nodes simultaneously can sharply reduce total available Pods. PDBs apply per Pod group; multiple independent PDBs do not necessarily protect shared dependencies or the entire application.

For example, an API has three replicas with PDB `minAvailable` 2, and a worker has five replicas with PDB `minAvailable` 4. If two nodes are drained at once, both groups may lose a Pod simultaneously. Each PDB remains satisfied, yet a shared database or cache may absorb concentrated load on the remaining Pods.

Set concurrency limits for maintenance:

- One node per failure domain at a time, if the goal is surviving node failures.
- Do not simultaneously drain multiple members of the same StatefulSet/quorum.
- Monitor total available Pods and SLOs, not only individual PDBs.
- Wait for replacement Pods to become Ready and workloads to stabilize before continuing.
- Account for ongoing rollouts, HPA scale-downs, and unplanned incidents.
- Coordinate across teams to avoid two maintenance workflows running in parallel.

A PDB is not a cluster-wide maintenance coordinator. A maintenance schedule or controller may need to cap concurrent nodes and enforce zone ordering.

## 13. When Drain Is Blocked or Workloads Fail to Recover

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Eviction rejected by PDB | `disruptionsAllowed` is 0 or Ready Pod count is low. | Check PDB, restore health, or scale replicas/capacity in a controlled way. |
| Replacement Pod Pending | Insufficient CPU/memory, quota, taints, affinity, or topology. | Read `FailedScheduling` events and inspect node pools. |
| PVC fails to attach | Zone-bound volume, attach limit, or CSI error. | Check PV topology, CSI events, and storage backend. |
| Drain waits a long time | Slow Pod termination, `preStop`, or long grace period. | Check logs, shutdown behavior, and open requests. |
| Pod has no owner | Manually created Pod with no recreating controller. | Identify owner and data; do not force before having a plan. |
| Drain reports emptyDir | Pod has temporary data in `emptyDir`. | Confirm data can be discarded or checkpointed before using deletion flag. |
| DaemonSet Pods remain on node | Drain skips DaemonSets. | Expected behavior; verify DaemonSets before shutting down the node. |
| StatefulSet fails to start elsewhere | Local PV or incompatible volume topology. | Use dedicated storage/database recovery or replication procedures. |
| Node stays SchedulingDisabled | Drain/cordon marked the node unschedulable. | Uncordon after maintenance and node checks complete. |

When drain fails midway, the node typically remains unschedulable. Do not assume a failed command means no Pods were evicted. Recheck the Pod list, PDBs, and node conditions before retrying or uncordoning.

## 14. Real-World Scenario: Upgrading an API Node Pool

A production API has six replicas distributed across three zones, two Pods per zone. Its PDB sets `minAvailable` to 5. The platform team needs to upgrade a node pool of six workers.

Safe plan:

1. Verify all six Pods are Ready and properly distributed two per zone.
2. Check that PDB `disruptionsAllowed` is currently 1.
3. Verify zones have capacity for new Pods and HPA is not scaling down.
4. Drain one node hosting one API Pod.
5. Wait for the replacement Pod to be scheduled and become Ready; check EndpointSlices and API latency.
6. Confirm PDB returns to `disruptionsAllowed` 1.
7. Proceed to the next node, avoiding concurrent drains of multiple nodes in the same zone.
8. After each zone, confirm the remaining two replicas or new replicas are distributed properly and SLOs are stable.
9. Finish upgrading, inspect nodes, and uncordon.
10. Reconcile replica counts, PDBs, error rates, and latency after maintenance.

If a replacement Pod stays Pending due to zone capacity, stop at the current node. Increase capacity or adjust the placement plan before continuing. Do not lower `minAvailable` just to let the drain command pass without service owner approval and an availability assessment.

## 15. Useful Inspection Commands

~~~bash
# View nodes and schedulable status
kubectl get nodes

# View Pods on the node needing maintenance
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03

# View PDBs cluster-wide
kubectl get pdb -A

# View PDB details
kubectl describe pdb checkout-api-pdb -n production

# View Pod owner and conditions
kubectl describe pod <pod-name> -n production

# View Pending Pods and scheduling events
kubectl get pods -A --field-selector=status.phase=Pending
kubectl get events -A --sort-by=.lastTimestamp

# View PVs/PVCs and StorageClasses
kubectl get pv
kubectl get pvc -A
kubectl get storageclass

# View Deployment/StatefulSet replicas
kubectl get deployment,statefulset -A

# View DaemonSets in the node pool
kubectl get daemonsets -A

# View node pressure and allocatable resources
kubectl describe node worker-03

# Mark node to stop accepting new Pods
kubectl cordon worker-03

# Drain node, skipping DaemonSets
kubectl drain worker-03 --ignore-daemonsets --timeout=15m

# Re-enable scheduling after maintenance
kubectl uncordon worker-03
~~~

When running commands in production, substitute the actual node, namespace, and selectors for your environment. Cordon/drain/uncordon operations should be recorded in the organization's change log or operations system.

## 16. Common Misconceptions

- **Drain is live migration:** drain terminates old Pods and controllers create new Pods; process memory and connections are not transferred intact.
- **Cordoning stops running Pods:** cordon only prevents scheduling new Pods; it does not evict existing Pods.
- **PDBs protect against all failures:** PDBs mainly regulate voluntary disruptions via the Eviction API, not node crashes or direct deletes.
- **PDBs control Deployment rollouts:** Deployment rolling updates use `maxSurge`/`maxUnavailable`; PDBs do not replace that strategy.
- **PDB minAvailable 1 always allows drain:** if only one Pod is available, eviction can be blocked.
- **Drain works as long as the node pool has aggregate CPU left:** replacement Pods also depend on per-node capacity, affinity, taints, topology, and storage.
- **Drain deletes DaemonSet Pods:** drain usually skips DaemonSets; understand that those Pods remain on the node.
- **Evicted Pods are guaranteed to be recreated:** Pods without controllers can disappear; Jobs and StatefulSets also have deadlines, storage, and specific semantics.
- **emptyDir is preserved when a Pod changes nodes:** `emptyDir` data is lost when the Pod is deleted.
- **PDBs automatically protect quorum:** PDBs do not understand leader status, replication lag, or application quorum.
- **A failed drain means nothing changed:** some Pods may already have been evicted before the command stopped.
- **Uncordon happens automatically after drain:** the node stays unschedulable until explicitly uncordoned.
- **You can drain multiple nodes in parallel because every individual PDB allows it:** multiple independent disruptions can still overload dependencies or the overall system.

## 17. Pre-, During-, and Post-Migration Checklist

### Before Drain

- [ ] Identify the node, reason, duration, and workload owners.
- [ ] Check Pod owners, Ready replicas, and distribution by node/zone.
- [ ] Check PDB selectors, `minAvailable`/`maxUnavailable`, and `disruptionsAllowed`.
- [ ] Verify capacity on remaining nodes.
- [ ] Check active HPAs, rollouts, Jobs, and CronJobs.
- [ ] Check taints, affinity, topology spread, and target node pool.
- [ ] Check PVCs/PVs, local storage, volume attachments, and CSI.
- [ ] Confirm StatefulSet/database quorum, leader, and replication.
- [ ] Confirm graceful shutdown and termination grace period.
- [ ] Agree on concurrency limits for nodes/failure domains drained at once.

### During Drain

- [ ] Cordon the right node.
- [ ] Use the Eviction API via `kubectl drain` per standard procedure.
- [ ] Monitor PDBs and `disruptionsAllowed`.
- [ ] Monitor Pending Pods, scheduling events, and volume attachments.
- [ ] Wait for replacement Pods to become Ready before moving to the next node.
- [ ] Monitor SLOs, endpoints, and dependencies.
- [ ] Halt if availability, quorum, or capacity falls short.
- [ ] Use `force` or bypass eviction only after a break-glass decision.

### After Maintenance

- [ ] Confirm the node is Ready and system DaemonSets are operating.
- [ ] Check CNI, CSI, runtime, and kubelet.
- [ ] Uncordon the node once conditions are met.
- [ ] Check Pod scheduling and replica counts.
- [ ] Confirm PDBs, EndpointSlices, and SLOs are stable.
- [ ] Resume any paused batch schedules or CronJobs.
- [ ] Record results and update runbooks.

## 18. Self-Check Questions

1. How do cordon, drain, and uncordon differ?
2. Why is drain not live migration?
3. What two types of limits do PDB `minAvailable` and `maxUnavailable` express?
4. Why do PDBs not protect against node crashes or direct Pod deletion?
5. How does Deployment `maxUnavailable` differ from PDB `maxUnavailable`?
6. What does `disruptionsAllowed` equal to 0 mean during a drain?
7. Why might temporarily increasing replicas be necessary before draining?
8. What conditions cause replacement Pods to stay Pending even when a PDB permits eviction?
9. Why can a local PV or zone-bound volume prevent a StatefulSet from recovering on another node?
10. How are DaemonSets and static Pods handled during a drain?
11. What guarantees can be lost by using the `delete-emptydir-data` and `force` flags?
12. Why should concurrent node drains be limited even when each individual PDB allows disruption?
13. What types of disruption do graceful termination and `terminationGracePeriodSeconds` help reduce?
14. After maintenance, what must be checked before uncordoning a node?

Controlled workload migration is a coordinated process across eviction, PDBs, scheduling, capacity, storage, and application lifecycles. Cordon prevents new Pods from entering a node; drain requests eviction within disruption limits; controllers and the scheduler create replacement Pods if suitable placement exists; graceful termination lets applications finish work; and uncordon returns the node after verification. By maintaining one node at a time, monitoring PDBs and SLOs, and verifying capacity and data before each step, a cluster can be upgraded or rebalanced while keeping disruption within defined boundaries.
