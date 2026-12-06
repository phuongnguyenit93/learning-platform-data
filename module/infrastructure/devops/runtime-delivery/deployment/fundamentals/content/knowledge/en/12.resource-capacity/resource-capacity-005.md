# Resource Scheduling and Why New Replicas Are Not Running Yet

When deploying or scaling up replicas, defining a Pod or instance in configuration does not mean it will run immediately. The platform must find a suitable node, ensure resources and constraints are satisfied, and then initialize containers. If the cluster lacks CPU, memory, GPUs, or storage; if nodes are restricted by affinity, taints, or topology; or if volumes cannot yet attach, new replicas can remain in a waiting state.

In Kubernetes, the **scheduler** selects a node for an unassigned Pod. The scheduler evaluates resource requirements and placement conditions, filters out unsuitable nodes, and scores the remaining ones. After a Pod is assigned to a node, the kubelet on that node proceeds to pull images, mount volumes, configure networking, and start containers. Therefore, distinguish **scheduling failures** from **post-scheduling startup failures**.

## 1. Lifecycle from new Pod to running container

A new Pod typically passes through these main steps:

1. **Pod creation:** the API server validates the request and admission policies; the Pod is persisted in the cluster if accepted.
2. **Scheduling:** the scheduler finds a node meeting resource requests, selectors, affinity, taints/tolerations, storage, and other constraints.
3. **Node binding:** the Pod is bound to a node; `spec.nodeName` is populated.
4. **Node preparation:** kubelet processes the Pod, the container runtime pulls images, volumes are mounted, and networking is configured.
5. **Container startup:** init containers run first (if any), then application containers are created and started.
6. **Health checks:** startup/readiness/liveness probes govern startup state, traffic eligibility, and restarts per configuration.

```mermaid
flowchart TD
    A[Pod Creation] --> B[Admission and Validation]
    B --> C[Scheduler filters suitable nodes]
    C --> D{Suitable node found?}
    D -->|No| E[Pod Pending / FailedScheduling]
    D -->|Yes| F[Bind Pod to node]
    F --> G[Kubelet, image, volume, and network]
    G --> H[Start containers]
    H --> I[Startup and readiness checks]
    I --> J[Pod ready to serve]
```

`Pending` is a broad phase: a Pod may be waiting for the scheduler or waiting for preparation steps after already being assigned a node. Inspect the `PodScheduled` condition, `nodeName`, and Events to see which stage the Pod is stopped at.

## 2. Requests, limits, and node resources

Kubernetes distinguishes **resource requests** and **resource limits**:

- **Request** is the amount of resources a workload requires to be scheduled. The scheduler uses requests to check whether a node has enough allocatable resources left.
- **Limit** is the maximum amount a container is allowed to use for enforceable resources. A limit does not represent resources reserved by the scheduler.

For CPU, requests drive placement; CPU limits can cause container throttling when usage hits the cap. For memory, a container exceeding its memory limit can be OOM-killed. If memory requests are significantly lower than actual usage, the scheduler may pack too many workloads onto one node, increasing the risk of node pressure and eviction.

Configuration example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:2.1.0
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
```

In this example, each Pod requests 0.5 CPU and 512 MiB memory for scheduling. Three replicas request a total of 1.5 CPU and 1.5 GiB memory, excluding Pod overhead, init containers, or other workloads in the cluster. Each container's limits are not automatically reserved by the scheduler.

A node reports both `capacity` and `allocatable`. `capacity` is the total resources reported by the node; `allocatable` is the portion available for Pods after reserving space for the OS and node management components. The scheduler evaluates allocated requests against `allocatable`, alongside other constraints. Thus, seeing low CPU or memory usage on a dashboard is not enough to conclude a node can accept new Pods.

## 3. How does the scheduler filter and score nodes?

Scheduling can be understood in two steps:

**Filtering** eliminates nodes that fail mandatory requirements. For example, a node lacks requested CPU, lacks a required GPU, mismatches `nodeSelector`, lacks a toleration for a taint, fails volume constraints, or has reached its max Pod limit.

**Scoring** ranks the remaining feasible nodes using configured criteria and plugins. The scheduler may weigh resource allocation balance, topology, affinity, or balancing policies. The highest-scoring node is chosen among feasible candidates.

This means a cluster with 20 total free CPUs may still fail to schedule a Pod requesting 8 CPUs if no single node has 8 unrequested allocatable CPUs available. Resource fragmentation across nodes can leave aggregate capacity looking plentiful while offering no valid placement.

## 4. Placement constraints that often leave Pods without a node

Beyond resources, a Pod may require nodes to satisfy placement constraints:

- **Node selector:** restricts the Pod to nodes carrying specific labels, such as `kubernetes.io/arch: arm64`.
- **Node affinity:** expresses mandatory or preferred conditions on node labels. `requiredDuringSchedulingIgnoredDuringExecution` is mandatory during scheduling; `preferred...` is only a preference.
- **Taints and tolerations:** a taint prevents Pods without a matching toleration from being scheduled onto a node. A toleration permits the Pod to accept the taint, but does not guarantee the Pod will land on that node.
- **Pod affinity/anti-affinity:** requires Pods to colocate with or avoid other Pods based on labels and topology.
- **Topology spread constraints:** limits skew in Pod distribution across zones, regions, or nodes by topology key.
- **Host ports:** two Pods cannot bind conflicting host ports on the same node.
- **Node conditions and schedulable status:** `NotReady`, cordoned, or tainted nodes can be excluded from placement.
- **Max Pods per node:** a node can hit its maximum Pod count even when CPU and memory remain free.

For example, a Pod requires `zone: zone-a`, but the only node in that zone has exhausted its memory request capacity. Nodes in `zone-b` with abundant resources remain ineligible because they violate the mandatory constraint. Removing affinity might let the Pod run, but it could also violate latency, data residency, or fault-tolerance requirements; confirm the constraint's purpose before relaxing it.

## 5. Storage and volume binding can block scheduling

Pods using a PersistentVolumeClaim (PVC) may need a matching volume before the scheduler picks a node. Influencing factors include:

- The PVC is not yet bound to a PersistentVolume.
- The StorageClass requires a provisioner that is down or unable to create the volume.
- The volume can only attach in a specific zone or node group.
- The node has hit its volume attach limit, or the volume does not support the requested access mode.
- A volume is currently attached in a mode that forbids multi-node simultaneous mounting.
- Storage capacity, topology, or access permissions do not match requirements.

For topology-aware volumes, the scheduler and storage controller must coordinate to place the Pod on a node that can access the volume. If a Pod cannot run due to a PVC, simply adding CPU or memory to the cluster will not fix the root cause.

Before modifying storage, inspect PVC/PV status, StorageClass, Pod events, and eligible nodes/zones for volume attachment. Do not delete PVCs or PVs to troubleshoot without verifying reclaim policies and potential data loss.

## 6. Special resources: GPUs, ephemeral storage, and Pod overhead

Not every workload requests only CPU and memory. Some Pods require specialized resources or conditions:

- **GPUs/accelerators:** Pods must request the appropriate extended resource, and nodes must have the hardware, drivers, and device plugin configured. A node physically equipped with a GPU whose resource is not advertised to Kubernetes still cannot satisfy the request.
- **Ephemeral storage:** container images, writable layers, logs, and `emptyDir` consume local disk space. Requests/limits for ephemeral storage help the scheduler and kubelet manage part of this demand.
- **HugePages:** workloads needing large memory pages must match the HugePages size and capacity advertised by the node.
- **Pod overhead:** runtime classes or sandbox configurations can add overhead onto a Pod's resource requirements.
- **Init containers:** init containers may have different requests than application containers; the scheduler must evaluate the maximum effective request per resource across init and regular execution phases, plus any overhead. Thus, a Pod may not fit even when application container requests alone look small.

For example, an ML Pod requests `nvidia.com/gpu: 1`. If the node pool has no GPUs or the device plugin is not advertising the resource, the Pod will not schedule onto a node just because CPU and memory are free.

## 7. Priority, preemption, and making room for critical Pods

Pods can declare a `PriorityClass` to express relative importance. When no node fits due to resource shortages, the scheduler can consider **preemption**: terminating lower-priority Pods to free space for a higher-priority Pod if doing so yields a feasible node.

Preemption is not free capacity:

- Preempted Pods may need to be recreated, disrupting other workloads.
- Preemption cannot resolve unsatisfied node selectors, taints, topology rules, or storage constraints.
- A high-priority Pod can still remain `Pending` if no node fits even after considering preemption.
- PDBs may be considered by the scheduler when selecting victims, though this is not an absolute guarantee that no Pod will ever be disrupted.

Reserve priority classes for workloads that genuinely require precedence. Setting every Pod to high priority defeats prioritization and can cause background workloads to be preempted continuously.

## 8. Distinguishing unscheduled Pods from failing containers

The `Pending` Pod phase alone does not explain the cause. Check whether the Pod has been assigned to a node:

| Symptom | Likely problem stage | Investigation path |
|---|---|---|
| `PodScheduled=False`, reason `Unschedulable` | Scheduler cannot find a suitable node | Inspect `FailedScheduling` events, requests, and placement constraints |
| `nodeName` assigned, `ContainerCreating` | Pod scheduled, currently preparing on node | Check image pulls, volume mounts, CNI/network, and kubelet events |
| `ImagePullBackOff` or `ErrImagePull` | Failed to pull container image | Check image name/tag/digest, registry, network, and `imagePullSecret` |
| `CreateContainerConfigError` | Invalid container config or missing reference | Check ConfigMaps, Secrets, command, volumes, and env variables |
| Init container incomplete | Initialization step has not finished | Check init container logs and status |
| `CrashLoopBackOff` | Container started, repeatedly exits and restarts | Check previous logs, exit codes, probes, config, and resource limits |
| `OOMKilled` | Container exceeded memory limit or node under memory pressure | Compare memory usage, limit, request, and application logs |

If a Pod has a node assigned but fails image pull, adding nodes will not necessarily fix it. If a Pod has no node due to `Insufficient cpu`, fixing `imagePullSecret` will not help the scheduler find placement.

## 9. Reading Events and status to pinpoint causes

When a new replica fails to run, start from the exact Pod and check its latest events. Common read-only diagnostic commands:

```bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl describe nodes
kubectl get pvc -n <namespace>
kubectl get resourcequota -n <namespace>
```

`kubectl describe pod` usually lists `Events` at the bottom, such as `FailedScheduling` citing `Insufficient cpu`, `Insufficient memory`, mismatched node selectors, or untolerated taints. For Pods already assigned to a node, events may reveal volume mount errors, image pull failures, or sandbox creation issues.

To check workload resource requests and limits, inspect the Deployment/StatefulSet/Job manifest and container spec. `kubectl top nodes` or `kubectl top pods` shows current usage when Metrics Server is installed; these figures help capacity planning but do not replace checking requests allocated by the scheduler.

## 10. Namespace-level ResourceQuota and LimitRange

A namespace can define a `ResourceQuota` to cap total requests, limits, Pod counts, PVCs, or other objects. When exceeded, the API server typically rejects creating or updating the relevant objects. This differs from a Pod existing while the scheduler fails to find a node.

A `LimitRange` can enforce default requests/limits, min/max bounds, or request-to-limit ratios on containers/Pods. Invalid configurations can be rejected at admission; overly large defaults can inflate effective requests and hinder scheduling.

When replicas fail to appear, check both Deployment status and Pod creation events. If the Deployment reports `FailedCreate` or events mention `exceeded quota`, resolve the quota or `LimitRange` with the namespace owner. Adding node capacity will not fix a request rejected at admission.

## 11. Autoscaling does not provide instant capacity

When Pods are `Pending` due to resource shortages, a cluster autoscaler can request new nodes if a matching node group is configured and Pods can fit onto the new node type. However, scaling has latency: the cloud provider provisions a VM, the node boots, bootstraps, joins the cluster, pulls images, and completes volume/network setup.

The autoscaler cannot solve every `Pending` Pod:

- No node group provides the required resource type, such as GPUs or a specific CPU architecture.
- Pods have selectors/affinity requiring a label or zone absent from any node group.
- Taints/tolerations or topology constraints still make new nodes ineligible.
- Node group max size or cloud quotas have been reached.
- Scheduling blocks from PVCs, host ports, or other constraints are not resolved by adding nodes.
- Requests exceed the largest provisionable node size.

HPA scales replicas based on workload metrics, while the cluster autoscaler adjusts node counts to accommodate unschedulable Pods within configured bounds. If HPA scales replicas faster than the node pool can expand, `Pending` Pods can accumulate temporarily. Monitor both layers and align scale thresholds with workload startup time.

## 12. Example: new replicas Pending due to insufficient CPU

Suppose `orders-api` runs 4 replicas. Each Pod requests `750m` CPU and 512 MiB memory. HPA raises desired replicas to 8 as traffic grows, but current nodes lack enough CPU request capacity for 4 more Pods.

Events on the new Pods show `0/5 nodes are available: 3 Insufficient cpu, 2 node(s) didn't match Pod's node affinity`. Two distinct issues exist:

- Three nodes lack enough CPU request capacity.
- The other two nodes are excluded due to mismatched affinity.

Operations should inspect workload requests, per-node allocatable and allocated requests, and confirm whether the affinity rule is truly required. If affinity enforces zone or hardware constraints, do not remove it just to make Pods run. If an eligible node group can scale, check the autoscaler and cloud quotas. Once new nodes become ready, watch Pods get bound, containers start, and readiness pass.

This example also illustrates that cluster-wide free CPU is not enough to conclude Pods can schedule. Each individual node must satisfy both resource and placement requirements.

## 13. Remediation by root cause

| Cause | Appropriate action |
|---|---|
| `Insufficient cpu` or `Insufficient memory` | Verify requests, trim waste, optimize workload, or add matching node capacity |
| Requests much higher than real usage | Measure representative load and tune requests; do not under-request merely to bypass the scheduler |
| Node selector/affinity too restrictive | Confirm placement requirement; fix labels or relax constraints if architecture allows |
| Untolerated taint | Verify whether the workload is permitted on that node; add tolerations only when appropriate |
| Topology spread/anti-affinity unsatisfied | Check node/zone count and distribution; adjust constraints intentionally |
| PVC unbound or volume fails to attach | Check StorageClass, PV/PVC, provisioner, topology, and attach limits |
| GPU/extended resource unavailable | Check node pool, device plugin, drivers, and resource name/quantity |
| `ResourceQuota` exceeded | Adjust quota or requests with namespace owner; check `LimitRange` defaults |
| `ImagePullBackOff` | Fix image reference, registry credentials, `imagePullSecret`, or network path |
| `ContainerCreating` stuck on volume/CNI | Inspect kubelet events, CSI, CNI, and node conditions |
| `CrashLoopBackOff`/`OOMKilled` | Investigate logs, exit code, probes, and memory limits; fix runtime cause |
| Autoscaler not adding nodes | Check node group, max size, cloud quota, node template, and scale-up conditions |

Do not treat every case by adding replicas or adding nodes. First determine whether the Pod is blocked at admission, scheduling, node preparation, or runtime; then act at the proper layer.

## 14. Pre-rollout capacity and scheduling checklist

Before scaling replicas or releasing a new workload, verify:

- [ ] CPU/memory requests and limits are grounded in representative measurements or benchmarks.
- [ ] Total requests include new replicas, init containers, and Pod overhead.
- [ ] Node `allocatable` has enough room on at least one eligible node, not just cluster aggregate totals.
- [ ] Node selectors, affinity/anti-affinity, taints/tolerations, and topology spread are checked.
- [ ] Pod limits, host ports, GPUs, and extended resources are verified if applicable.
- [ ] PVCs, StorageClass, and volume topology satisfy placement requirements.
- [ ] `ResourceQuota` and `LimitRange` allow creating the workload with expected requests.
- [ ] Node pools/autoscalers have matching node types and quota headroom to expand.
- [ ] Images, registry credentials, ConfigMaps, and Secrets are ready for startup.
- [ ] `PodScheduled`, `FailedScheduling`, container state, and readiness are monitored after rollout.
- [ ] Scale-up, node bootstrap, image pull, and warm-up times are factored into the release plan.
- [ ] Capacity headroom prevents the rollout from overloading existing replicas.

## 15. Common pitfalls

- **Seeing low CPU usage and assuming a node has room:** the scheduler compares allocated requests against `allocatable`, not just instantaneous usage.
- **Summing free resources cluster-wide:** a Pod needs one specific node meeting all criteria, not small CPU fragments pooled across multiple nodes.
- **Treating requests and limits as identical:** requests govern placement; limits enforce runtime usage per resource type.
- **Setting requests too low just to schedule Pods:** causes overcommit, throttling, OOM, and evictions once running.
- **Arbitrarily removing affinity or tolerations:** can place workloads in the wrong zone, wrong hardware, or dedicated nodes.
- **Adding nodes to fix image pull or PVC errors:** expanding compute capacity will not resolve startup or storage errors.
- **Confusing `ResourceQuota` with the scheduler:** quotas can reject Pod creation before scheduling ever begins.
- **Assuming autoscalers react instantaneously:** nodes take time to provision, bootstrap, and join the cluster.
- **Ignoring Events:** missing direct root-cause messages like `FailedScheduling`, `FailedMount`, or `ImagePullBackOff`.
- **Checking only Deployment status:** desired replicas can exceed created Pods or ready Pods.

When new replicas fail to run, trace the lifecycle from admission, scheduling, and node preparation to container runtime. Compare resource requests against each node's `allocatable` capacity and inspect all placement, storage, quota constraints, and node conditions. Diagnosing the exact stage restores capacity without relaxing critical operational requirements or introducing new post-startup risks.
