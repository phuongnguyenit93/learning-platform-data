# Preparing Replacement Capacity Before Scaling Down a Cluster

## Why Prepare Capacity Before Removing Nodes?

Scaling down a Kubernetes cluster is typically done to reduce costs, replace aging nodes, change node pools, or conclude a maintenance cycle. However, when a node is removed from the cluster, Pods running on that node must be migrated, recreated, or terminated according to workload policies. If the cluster no longer has sufficient capacity to absorb these Pods, they can enter Pending, reduce available replicas, or disrupt services.

A node may be running numerous Pods with significant CPU and memory requests. Removing the node eliminates that allocatable capacity even if CPU utilization at the time of inspection is low. The scheduler places Pods based on requests and placement constraints, not merely on CPU/memory usage observed on a dashboard. Therefore, seeing low CPU usage on a node does not mean Pods on that node can be moved to the remaining nodes.

Preparing replacement capacity means verifying beforehand that workloads can be placed on the remaining nodes or newly provisioned ready nodes. Capacity must match per resource type, availability zone, node pool, taint, affinity, topology, storage, and quota. At the same time, migration must respect PodDisruptionBudgets (PDBs), graceful shutdown durations, and data integrity.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to plan safe cluster scale-downs, add capacity before draining nodes, check scheduler conditions, handle PDBs and storage, and verify workload stability before removing nodes from infrastructure.

## Scaling Down a Cluster Differs From Deleting a Virtual Machine

A cluster has multiple state layers that must be coordinated:

- **Workload controllers:** Deployments, StatefulSets, DaemonSets, and Jobs manage Pod lifecycles toward their respective goals.
- **Scheduler:** selects suitable nodes for new Pods based on requests and scheduling constraints.
- **Node controller and kubelet:** monitor node health, containers, and Pod termination.
- **Eviction API:** handles voluntary Pod relocation and enforces PDBs.
- **Cluster Autoscaler or node pool autoscaler:** adjusts node counts based on demand and workload relocatability.
- **Cloud or physical infrastructure:** provisions, powers off, and deletes the actual machines.

Deleting a virtual machine or instance before migrating workloads can abruptly kill Pods, leaving kubelet unable to terminate processes cleanly and applications without a chance to close connections or flush data. The safe workflow is usually to prepare capacity, stop the node from receiving new workloads, evict Pods in a controlled manner, verify workloads have been replaced, and only then scale down the node pool or decommission the machine.

~~~mermaid
flowchart TD
    Plan[Inventory workloads and capacity] --> Add[Add replacement capacity]
    Add --> Ready{New nodes Ready and schedulable?}
    Ready -->|No| Wait[Resolve provisioning, CNI, CSI, or quota]
    Wait --> Ready
    Ready --> Check[Check PDB and scheduling constraints]
    Check --> Cordon[Cordon target node]
    Cordon --> Drain[Drain via Eviction API]
    Drain --> Moved{Pods migrated?}
    Moved -->|No| Resolve[Resolve PDB, storage, or capacity]
    Resolve --> Drain
    Moved -->|Yes| Verify[Verify replacement Pods and service health]
    Verify --> Healthy{Workloads stable?}
    Healthy -->|No| Recover[Keep old node, restore capacity]
    Healthy -->|Yes| ScaleIn[Scale down node pool / remove node]
    ScaleIn --> Observe[Observe cluster after scale-in]
~~~

The decision point is not merely whether the drain command returns success. You must confirm replacement Pods have been scheduled, reached Ready, and the system still meets SLOs before deleting the node from infrastructure.

## Calculating Capacity by Requests and Scheduling Conditions

### Allocatable Is the Budget the Scheduler Uses

Each node has hardware capacity and **allocatable** capacity remaining after reserving resources for the operating system, kubelet, and Kubernetes components. The scheduler places Pods by comparing Pod requests against remaining available resources on a node.

When planning, check:

- total CPU requests of Pods needing relocation;
- total memory requests;
- ephemeral storage requests if used by workloads;
- GPUs or extended resources;
- maximum Pod count and Pod IP capacity;
- requests of DaemonSets that will run on new nodes;
- capacity needed to handle increased load during maintenance;
- namespace quotas and node pool limits.

The following commands show capacity and allocated requests per node:

~~~bash
kubectl describe node <node-name>
kubectl get nodes -o wide
kubectl top nodes
kubectl top pods -A
~~~

In the output of `describe node`, the Allocatable section represents the resource budget the node can grant to Pods; Allocated resources shows total declared requests/limits. `kubectl top` displays observed utilization at sampling time. These two datasets answer different questions: the scheduler relies on requests, while usage helps assess actual consumption and headroom.

### Estimating Required Replacement Capacity

An initial planning method is to sum the requests of all Pods needing relocation on the target node, then add headroom for DaemonSets, workload traffic spikes, and Pods spawned during maintenance.

For example, node `worker-07` is running:

| Resource | Requests on Node to Remove | Assumed Reserve Headroom | Estimated Replacement Need |
| --- | ---: | ---: | ---: |
| CPU | 6.5 cores | 1.5 cores | 8 cores |
| Memory | 18 GiB | 4 GiB | 22 GiB |
| Ephemeral storage | 20 GiB | 5 GiB | 25 GiB |

This is an aggregate calculation example. You cannot simply sum cluster-wide resources and conclude there is enough capacity. The scheduler must find a specific node suitable for each Pod. A Pod needing 6 CPUs cannot run if each node only has 3 free CPUs, even if total free CPU across the cluster is 12 cores.

Calculate per node group and per failure domain. A Pod requiring a GPU needs a GPU; a Pod with a `nodeSelector` needs a node carrying the matching label; a Pod with a zone-bound volume needs a node in the zone supported by the volume. Spare capacity in a different node group does not necessarily substitute for the capacity being removed.

### N+1 Redundancy and Node Loss Tolerance

A cluster may aim to survive losing one node without core services running short of replicas. This is the N+1 capacity redundancy model: after removing one node, the remaining nodes still have enough room for required Pods.

Test the scenario of losing the largest node or most critical node pool, not just removing the smallest node. For nodes with GPUs, local storage, or numerous critical Pods, the replacement capacity needed can be substantially higher.

For multi-zone clusters, do not ensure only aggregate capacity. If workloads must run across three zones, each zone needs suitable capacity and nodes to survive losing a zone or node pool. Topology spread and volume topology can prevent Pods from shifting to another zone that has free space even when total resources look sufficient.

## New Nodes Must Be Ready Before Migrating Workloads

Node provisioning takes time. After an instance is created, the node still needs to register with the cluster, transition to Ready, start CNI, CSI, kube-proxy or the equivalent dataplane component, pull images, and run DaemonSets.

Before draining the old node, verify replacement nodes:

~~~bash
kubectl get nodes -o wide
kubectl describe node <replacement-node>
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -A
~~~

Verify these conditions:

- The node has `Ready=True` and no abnormal pressure conditions.
- The node has the required labels, taints, zone, instance type, and resources.
- CNI assigns Pod IPs and network policies function.
- CSI can attach/mount required volumes.
- DaemonSets such as networking, storage, monitoring, and security agents are running.
- The node pool has enough Pod capacity and has not hit Pod count limits.
- Image registries and pull secrets work.
- No quotas or admission policies block replacement Pods from being created.

A node in the Ready state whose critical DaemonSets are not up yet or which cannot mount storage may still be unable to serve the target workloads. Verify based on the types of Pods being migrated.

## Identifying Workloads Dependent on the Target Node

Before cordoning, list Pods on the node and identify managing controllers, criticality, resources, volumes, PDBs, and scheduling constraints.

~~~bash
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get pdb -A
kubectl get pvc -A
kubectl describe node <node-name>
~~~

For each Pod, identify:

- whether it belongs to a Deployment, ReplicaSet, StatefulSet, Job, DaemonSet, or has no controller;
- how many Ready replicas exist on other nodes;
- which PDB selects the Pod;
- whether the Pod uses `emptyDir`, `hostPath`, local PersistentVolumes, or PVCs;
- whether it has `nodeSelector`, node affinity, taints/tolerations, or topology spread;
- whether the Pod requires GPUs, hugepages, device plugins, or special resources;
- whether it has annotations preventing Cluster Autoscaler from evicting it;
- whether the application can gracefully shut down and restart safely.

DaemonSet-managed Pods have their own lifecycle. The `drain` command usually requires the `ignore-daemonsets` option because these Pods are not evicted like regular Pods; they remain on the node until the node is removed. Static Pods managed by kubelet are also not handled like regular Pods via the API.

Pods not managed by a controller must be reviewed separately. Drain may refuse to delete them without an appropriate `force` option. Do not use `force` merely to make the command succeed; first determine whether the Pod holds data or critical processes and create a transition plan.

## PodDisruptionBudgets Protect Availability During Eviction

A PodDisruptionBudget (PDB) sets voluntary disruption limits for a group of Pods. When draining a node via the Eviction API, Kubernetes checks the PDB before accepting an eviction.

Example of a Deployment with three replicas and a PDB requiring at least two Pods always healthy:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: commerce-prod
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
      containers:
        - name: api
          image: registry.example.com/commerce/checkout-api:v2.4.0
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api-budget
  namespace: commerce-prod
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout-api
~~~

The PDB allows at most one healthy Pod to undergo voluntary disruption under current conditions. If one Pod is already not Ready and only two healthy Pods remain, evicting another Pod may be blocked until the system recovers or the budget changes.

You can use `maxUnavailable` instead of `minAvailable`:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: worker-budget
  namespace: analytics
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: batch-worker
~~~

Do not declare both `minAvailable` and `maxUnavailable` in the same PDB. Choose the expression suited to your replica scale and availability goals.

### PDBs Do Not Create Capacity and Do Not Protect Against All Failures

A PDB only controls certain voluntary disruptions through the Eviction API. It does not create replacement nodes, guarantee the scheduler will successfully place Pods, or prevent involuntary node failures. If a node suddenly loses power, a PDB cannot keep Pods alive on that node.

Nor is a PDB a way to guarantee an application is HA. If all three replicas sit on the same node, losing that node can take out all three even though the PDB specifies `minAvailable` two. Combine replicas, topology spread/anti-affinity, per-zone capacity, and readiness.

When drain is blocked by a PDB:

1. Halt the scale-in operation and keep the old node.
2. Check PDB `currentHealthy`, `desiredHealthy`, and `disruptionsAllowed`.
3. Inspect unready Pods and their root causes.
4. If the application needs more replicas, increase replicas or adjust HPA `minReplicas` through agreed procedures.
5. Wait for additional Pods to become Ready on other nodes.
6. Continue eviction only once the disruption budget permits.

Do not use options that bypass the Eviction API to override PDBs in standard procedures. A clear operational decision is required if disruptions exceeding the budget must be accepted.

## Scheduling Constraints Can Prevent Pods From Moving

Even when total CPU and memory have surplus, Pods can remain Pending due to placement constraints.

| Constraint | Why Pods Cannot Move | What to Prepare |
| --- | --- | --- |
| `nodeSelector` / required node affinity | New nodes lack matching labels | Add nodes in the proper pool with managed labels |
| Taints and tolerations | Pod does not tolerate the replacement node's taint | Choose a suitable node pool or intentionally adjust tolerations |
| Topology spread | No nodes left in required zone/domain or `maxSkew` disallows placement | Add capacity in the right zone and verify topology |
| Pod anti-affinity | Pod cannot share a node or domain with another Pod | Ensure enough nodes/failure domains to spread across |
| GPU/extended resource | New node lacks the device or device plugin is not Ready | Add nodes of the right type and verify plugins |
| Pod count / IP limit | Node ran out of Pod slots or subnet ran out of IPs | Expand nodes/subnets or adjust network design |
| PVC topology | Volume can attach only in a specific zone or node | Add nodes in the matching topology, check CSI |
| Namespace quota | Insufficient quota to create replacement Pods | Adjust quota via governance processes |
| Admission policy | New Pod rejected due to policy or configuration | Review admission errors and fix manifests accordingly |

For workloads spanning multiple zones, topology spread can keep replicas balanced:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: commerce-prod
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
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: api
          image: registry.example.com/commerce/checkout-api:v2.4.0
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
~~~

This constraint requires relatively balanced Pod distribution across zones. If one zone has no nodes or capacity, Pods can stay Pending instead of piling into other zones. This is intentional behavior to preserve distribution, meaning operators must prepare capacity in the necessary zones.

## Storage and Local Data Must Be Handled Separately

Pods using PVCs may need volumes detached from the old node and attached to the new node. Relocation time and feasibility depend on access mode, CSI driver, storage backend, and topology. With `ReadWriteOnce` volumes, a volume is typically mounted read-write by one node at a time; detaching/attaching can take time and requires special handling if the old node is unresponsive.

Cases to watch:

- **emptyDir:** data lives for the Pod lifecycle; when the Pod is evicted, contents are lost.
- **hostPath:** data lives on the node filesystem; Pods moving to another node do not carry this data.
- **Local PersistentVolume:** the volume is bound to a specific node via node affinity; Pods usually cannot move to another node without a data migration plan.
- **Network PersistentVolume:** can attach on another node if the driver, access mode, zone, and backend allow.
- **StatefulSet volume:** Pod identity and PVCs are typically preserved across Pod recreations, but attach/detach and data recoverability must be verified.

Before draining, identify which data is disposable and which must be backed up or migrated. Do not use the option to delete `emptyDir` data if the application stores checkpoints or files needed for recovery there.

With local PVs, migrate or replicate data before removing the node. If the workload lacks a safe data copy, you may need to keep the node or move the workload to a different storage architecture before scaling down.

## Graceful Shutdown Helps Workloads Leave Nodes Safely

When a Pod is evicted, Kubernetes requests containers to terminate within a grace period. Kubelet sends a stop signal (typically SIGTERM), runs lifecycle hooks if configured, and after the deadline forcibly terminates remaining processes.

Applications should:

- stop accepting new requests when termination begins;
- drop out of readiness or stop receiving traffic;
- finish in-flight requests within the time limit;
- close database and message broker connections;
- commit or return messages according to system semantics;
- flush necessary logs/metrics;
- write checkpoints for long-running tasks if possible;
- exit before `terminationGracePeriodSeconds`.

Example Pod template setting termination time for an API:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: api
      image: registry.example.com/commerce/checkout-api:v2.4.0
      lifecycle:
        preStop:
          exec:
            command:
              - /bin/sh
              - -c
              - sleep 5
~~~

This example only illustrates a short wait hook to coordinate with the application's or ingress's traffic-draining mechanism. `sleep` does not drain connections by itself; the application still needs to handle SIGTERM and close requests properly. Hook duration also consumes part of the total termination grace period.

For workers processing messages or long batches, ensure processes can finish, checkpoint, or safely return work when stopped. Otherwise, draining can cause duplicate processing or lost work even after the replacement Pod starts running.

## Safe Node Scale-Down Workflow

### Step 1: Inventory and Identify the Target Node

Identify the node to remove, running workloads, resource requests, PDBs, storage, node pool, and zone.

~~~bash
kubectl get nodes -o wide
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get pdb -A
kubectl get pvc -A
kubectl describe node <node-name>
~~~

Record Ready replica counts, HPA min/max, running Jobs, and singleton workloads. If the node hosts a unique workload or unmovable local volume, do not proceed with scale-in yet.

### Step 2: Prepare Replacement Capacity

You can use existing spare capacity or expand the node pool beforehand. For planned maintenance, increasing the node pool or min/desired capacity before draining avoids waiting for the autoscaler to react after Pods have already been evicted.

Verify new nodes are Ready with the right zone, labels, taints, and resources. Ensure CNI/CSI, DaemonSets, and image pulls work. Verify quotas and scheduling constraints for the Pods to be moved.

### Step 3: Check PDBs and Workload Recoverability

Check PDB `disruptionsAllowed`, healthy replica counts, and Pod distribution across nodes/zones. If a PDB blocks eviction, address the root cause by recovering unready Pods or scaling replicas in a controlled manner.

For Deployments with HPA, adjust replica counts via HPA `minReplicas` or your organization's autoscaling management mechanism. Avoid manual scale commands conflicting with HPA.

### Step 4: Cordon the Target Node

Cordoning marks the node unschedulable so the scheduler will not place new Pods onto it:

~~~bash
kubectl cordon <node-name>
kubectl get nodes
~~~

Cordoning does not stop running Pods or free capacity. It is the step that prevents new workloads from being scheduled onto the node while preparing relocation.

### Step 5: Drain via the Eviction API

Execute drain to evict standard Pods while respecting PDBs:

~~~bash
kubectl drain <node-name> --ignore-daemonsets --timeout=10m
~~~

The `ignore-daemonsets` option lets drain continue even if the node has DaemonSet-managed Pods; DaemonSet Pods are not drained like normal workloads. If Pods use `emptyDir`, the command may require operators to explicitly confirm data deletion before continuing. Use `delete-emptydir-data` only after verifying that data is disposable:

~~~bash
kubectl drain <node-name> --ignore-daemonsets --delete-emptydir-data --timeout=10m
~~~

Do not add `force` or `disable-eviction` just to make the command go through. `force` can allow deleting Pods not managed by controllers; `disable-eviction` bypasses the PDB mechanism. Those actions require separate evaluation and operational approval when truly necessary.

Drain may evict some Pods and then get blocked on another Pod due to a PDB or storage. The process is not an atomic transaction. When the command is blocked, inspect which Pods have moved, keep the old node, and resolve the cause before continuing.

### Step 6: Verify Replacement Pods and Service Health

After draining, check Pods on the old node, new Pods on other nodes, readiness, endpoints, and application errors:

~~~bash
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get events -A --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

Verify:

- No Pods remain on the target node except DaemonSets or static Pods as designed.
- Replacement Pods have been scheduled onto suitable nodes.
- Ready/Available replicas meet targets.
- Service EndpointSlices have healthy Ready backends.
- Stateful workloads have attached volumes and recovered data.
- Jobs/workers did not lose work or produce duplicate side effects.
- Error rates, latency, and saturation show no abnormal spikes.
- Remaining capacity is still enough to handle load and a subsequent failure.

Drain returning success only indicates that the Pods needing draining were handled off the node under the command's parameters; it does not automatically prove every replacement Pod is Ready or the service is healthy.

### Step 7: Remove the Node From the Node Pool or Infrastructure

Only after confirming workload stability should you decrease the node pool's desired size or use a provider-supported decommissioning mechanism. With Cluster Autoscaler, let the autoscaler remove the node under its scale-down policy after confirming Pods can move. With managed node pools, use the provider's API or upgrade/scale workflow to keep instance state and Kubernetes Node objects synchronized.

Do not delete the Node object from the API while the actual machine is still running and connected to the cluster. With physical machines, decommission after draining, then delete the Node object per infrastructure procedures.

### Step 8: Observe After Scale-In

Monitor at least long enough to catch issues:

- new Pending Pods or restarts;
- PDB `disruptionsAllowed`;
- Deployment/StatefulSet available replicas;
- HPA current/desired replicas;
- node utilization and pressure;
- PVC attach/mount;
- Service latency/errors;
- queue depth and Job completions;
- logs from scheduler, kubelet, CNI/CSI, and workloads.

If insufficient capacity or application errors appear, add nodes back and address workloads before continuing scale-down.

## Cluster Autoscaler and Node Pool Autoscaling

Cluster Autoscaler typically adds nodes when Pending Pods cannot be scheduled due to resource shortages or lack of suitable nodes. It can remove nodes when they are unneeded and Pods on them can be relocated to other nodes without violating conditions evaluated by the autoscaler.

However, you should not assume Cluster Autoscaler will pre-provision replacement capacity before a manual drain. It usually reacts to unschedulable Pods; waiting until after eviction to add nodes can prolong maintenance and leave Pods Pending during provisioning.

For planned scale-in:

- expand the node pool beforehand or ensure spare headroom exists;
- check min/max node counts and cloud provider quotas;
- keep capacity in the right zones and node types;
- verify Cluster Autoscaler is not capped by max node group size or cloud quotas;
- check `safe-to-evict` annotations and conditions that block node scale-down;
- use the autoscaler's scale-down mechanism rather than reducing VM counts directly when an autoscaler manages the node pool.

Certain annotations such as `cluster-autoscaler.kubernetes.io/safe-to-evict` can affect how Cluster Autoscaler evaluates Pods for scale-down. Behavior and support depend on version, configuration, and provider. Do not apply `safe-to-evict=false` broadly, as it can prevent nodes from ever scaling down; use it only for workloads that genuinely must stay put.

If a node pool uses autoscaling, set the min size high enough to protect baseline capacity, DaemonSet/system overhead, and HA requirements. Min size should not be based solely on average load; factor in node or zone loss scenarios and node scaling speed during provisioning.

## Situations Where You Should Stop Scale-In

Stop the operation and restore capacity if you encounter any of these situations:

- Replacement Pods stay Pending due to resource shortages or placement constraints.
- PDBs disallow eviction and healthy replica counts are low.
- New nodes are not Ready or CNI/CSI are not functioning.
- PVCs fail to detach/attach or volumes are zone-restricted.
- The node holds local PVs, `hostPath`, or unmigrated data.
- Singleton Pods or non-idempotent Jobs lack a recovery plan.
- HPA has hit `maxReplicas` or namespace quota blocks creating more Pods.
- Service error rates/latency increase after draining.
- The node still runs essential system workloads or observability/security agents that have not been replaced.
- The cloud provider is out of quota or cannot provision replacement instance types.

If maintenance is canceled before the node is deleted, you can uncordon to let the scheduler place new workloads onto the node:

~~~bash
kubectl uncordon <node-name>
kubectl get nodes -o wide
~~~

Uncordon does not automatically move relocated Pods back to the node; it only allows the node to accept new Pods. Re-verify status and capacity after reopening scheduling.

## Practice: Scaling Down a Node Pool From Four Nodes to Three

Suppose a cluster has four worker nodes in the same node pool. The operations team wants to remove `worker-04` to cut costs. This node runs several Deployment Pods, a worker Job, and a Pod using a PVC.

Execution:

1. List Pods on `worker-04`, identifying controllers, requests, PDBs, volumes, and node affinity.
2. Check whether the remaining nodes have enough allocatable capacity for the Pods needing relocation.
3. If capacity is short, temporarily expand the node pool or add a replacement node in the right zone.
4. Wait for any new node to become Ready and CNI/CSI and DaemonSets to operate.
5. Check PDBs, replica health, HPA, quotas, and volume states.
6. Cordon `worker-04` to prevent new Pods from being scheduled onto it.
7. Drain via the Eviction API; handle PDBs or `emptyDir` according to evaluated procedures.
8. Monitor replacement Pods until Ready; verify PVCs are mounted and the Job continues safely.
9. Check service endpoints, latency, error rates, node pressure, and remaining capacity.
10. Scale the node pool from four down to three using the supported infrastructure management mechanism.
11. Monitor the cluster after scale-in and confirm the autoscaler does not spin up a node again due to insufficient capacity.

Completion criteria:

- `worker-04` has been cordoned and drained successfully.
- No application Pods needing retention remain on the target node.
- Replacement Pods reached Ready and workloads meet desired replica counts.
- PDBs were not violated; services still meet SLOs.
- PVCs and data are properly attached/recovered.
- The node pool retains enough capacity by requests and placement constraints.
- The cluster has no unexpected Pending Pods, node pressure, or new CNI/CSI errors.
- Infrastructure has reduced the node count to the target and Kubernetes Node objects are synchronized.

## Operational Principles

- Calculate replacement capacity by requests, allocatable resources, and scheduling constraints; do not look only at CPU/memory usage.
- Prepare new nodes and wait for Ready before draining old nodes during planned maintenance.
- Ensure capacity is in the right zone, node pool, GPU class, and storage topology.
- Check workloads, PDBs, HPA, quotas, local storage, and DaemonSets before cordoning.
- Use cordon to stop new Pods and drain via the Eviction API to honor PDBs.
- Do not use `force` or `disable-eviction` as a default approach.
- Verify replacement Pods are Ready, volumes are mounted, and services are healthy before removing nodes from infrastructure.
- Design graceful shutdown, checkpointing, and idempotency into applications.
- Coordinate Cluster Autoscaler with node pool autoscaling; do not decrease VM counts directly when an autoscaler manages the pool.
- Stop scale-in and add capacity if Pods stay Pending, PDBs block eviction, or storage cannot migrate.
- Monitor workloads, nodes, storage, and SLOs after scaling down the cluster.

Safe cluster scale-down begins by proving workloads have somewhere else to run. Capacity must match the right resource types, right zones, and all scheduling constraints; PDBs protect voluntary disruption limits; drain gives workloads a chance to terminate and be recreated; and post-drain checks confirm the service is genuinely stable. Only when those conditions are met should the operations team scale down the node pool or remove nodes from infrastructure.
