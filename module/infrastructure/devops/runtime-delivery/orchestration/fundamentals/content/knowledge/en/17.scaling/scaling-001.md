# Distinguishing Horizontal Scaling, Vertical Scaling, and Node Scaling

## 1. Why Is It Necessary to Distinguish Scaling Approaches?

When traffic increases or a workload needs more resources, a Kubernetes cluster can be scaled in several ways. We can increase the number of Pods to share the load, increase CPU and memory for each Pod, or add worker nodes so the cluster has more capacity to run workloads. These three actions are related, but they address different limits.

Three core concepts:

- **Horizontal scaling:** increasing or decreasing the number of application instances, usually the number of Pods. Multiple replicas process work concurrently to increase total serving capacity.
- **Vertical scaling:** increasing or decreasing the resources allocated to a Pod/container, usually CPU and memory requests/limits. Each replica can process larger tasks or have more resources.
- **Node scaling (node/cluster scaling):** adding or removing worker nodes to increase or decrease the total capacity of the cluster. New nodes provide places to schedule Pods; they do not automatically create additional application replicas.

A service may need all three. For example, when requests increase, Horizontal Pod Autoscaler (HPA) increases the number of Pods; if the new Pods do not have nodes to run on, Cluster Autoscaler or a node provisioning tool adds worker nodes. If each Pod runs short of memory because the size of processed data grows, the operations team can adjust resources vertically.

## 2. Viewing All Three Scaling Layers in One Architecture

```mermaid
flowchart TB
    U[Traffic / workload increases] --> H[Horizontal scaling\nIncrease Pod replicas]
    H --> P[New Pods need to be scheduled]
    P --> Q{Do nodes have enough capacity?}
    Q -- Yes --> R[Scheduler places Pods on existing nodes]
    Q -- No --> N[Node scaling\nAdd worker nodes]
    N --> R
    U --> V[Vertical scaling\nAdjust CPU / memory per Pod]
    V --> W[Pods have larger processing capacity\nor more appropriate allocation]
    R --> S[Service distributes traffic to Ready replicas]
    W --> S
```

The diagram illustrates common relationships. Vertical scaling may require recreating Pods or resizing resources depending on cluster capabilities; node scaling takes time for machine provisioning and node initialization. In practice, these mechanisms can run in parallel, but they must be configured to avoid overscaling or continuous oscillation.

## 3. Horizontal Scaling: Increasing or Decreasing the Number of Pods

### 3.1. How It Works

For stateless applications, each replica is usually interchangeable. When the replica count increases, Kubernetes creates additional Pods from the same Pod template. Service and EndpointSlice update the backend set so traffic can be sent to the newly Ready Pods.

Horizontal scaling is appropriate when:

- Requests or tasks can be divided into independent units.
- The application is stateless, or state is stored in a shared/external system.
- Total capacity scales relatively with the number of replicas.
- Traffic or queue messages can be distributed across multiple replicas.

Horizontal scaling does not always produce linear performance gains. If all replicas depend on a single database, a global lock, an external API with a low quota, or a saturated shared storage system, adding Pods may only increase contention and load on the dependency.

### 3.2. Manual Scaling

You can change the replica count of a Deployment using the command:

```bash
# Scale the workload up to 5 replicas
kubectl scale deployment/orders-api --replicas=5 -n production

# Check scaling progress
kubectl get deployment orders-api -n production
kubectl get pods -l app=orders-api -n production -o wide
```

This changes the replica count at the moment of the operation. If the manifest or GitOps system continues to declare `replicas: 3`, a subsequent sync may revert the replica count back to three. In a GitOps-managed environment, update the configuration source according to the team's workflow or delegate replica control to an autoscaler by design.

### 3.3. Horizontal Pod Autoscaler

HPA automatically adjusts the replica count of a workload such as a Deployment or StatefulSet based on metrics. HPA can use:

- **Resource metrics:** Pod/container CPU or memory, usually provided via Metrics Server.
- **Custom metrics:** metrics provided by the application or monitoring system, such as pending requests or messages in a queue.
- **External metrics:** metrics outside Kubernetes, such as queue length in a message broker service or pending tasks in a SaaS system.

For utilization-based CPU metrics, HPA compares average CPU usage against the CPU request. For example, if a Pod has a CPU request of 500m and average usage is 250m, utilization is approximately 50%. If the target is 70%, HPA may increase or decrease replicas depending on the aggregated data and control algorithm.

General formula for desired replicas:

\[
R_{desired} = \left\lceil R_{current} \times \frac{M_{current}}{M_{target}} \right\rceil
\]

Where \(M_{current}\) is the current metric, \(M_{target}\) is the target metric, and \(R\) is the number of replicas. The formula gives an intuitive understanding; HPA also applies tolerance, min/max limits, metric status, scaling behavior, and rules for handling unready Pods.

### 3.4. CPU-Based HPA Example

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
        - type: Pods
          value: 4
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
      selectPolicy: Max
```

The example sets a minimum of three and a maximum of twelve replicas. HPA monitors average CPU utilization with a 70% target. When load increases, the policy allows rapid scale-up according to the larger of the two selected limits; when load drops, a 300-second stabilization window prevents scaling down immediately after a brief low-metric period. These values are examples and must be tuned to traffic patterns and SLOs.

HPA does not create nodes. It only modifies the scale subresource of the target workload. If the scheduler cannot find nodes with enough capacity for new Pods, the Pods may remain in the Pending state until suitable resources become available.

### 3.5. Choosing the Right Metric

CPU utilization works well for workloads where CPU consumption grows with load. However, not every service increases CPU usage when overloaded. A worker may sit idle waiting on a queue with low CPU usage even as backlog grows. An API may be bottlenecked by database connections or external service latency.

The metric should reflect what actually drives the need to scale:

| Workload type | Useful metrics | Notes |
| --- | --- | --- |
| Request-serving API | Request rate, concurrency, CPU, latency, or in-flight requests | Latency is usually an SLO indicator; avoid scaling solely on a noisy metric |
| Queue worker | Queue length, message age, unacked/pending messages | Also consider processing speed per replica and broker consumer limits |
| Stream consumer | Consumer lag, partition assignment, throughput | Replica count may be capped by the number of partitions |
| Batch worker | Pending jobs, expected completion time | Limit concurrency and ensure tasks are safe to retry |
| Cache/read service | Request rate, cache hit ratio, CPU, network | Adding replicas may increase pressure on the backend cache or data source |

Do not use latency as the sole metric without identifying the root cause. Increased latency due to a failing database will not necessarily be resolved by adding API Pods.

## 4. Vertical Scaling: Changing Resources Per Pod

### 4.1. What Do Requests and Limits Determine?

Vertical scaling usually modifies CPU and memory in a container's `resources.requests` and `resources.limits`:

- **Request** is the demand used by the scheduler to determine whether a Pod can be placed on a node. For CPU, request also helps determine relative weight when containers compete for CPU.
- **Limit** is the enforced usage ceiling per resource type. A CPU limit can cause throttling; a memory limit can lead to an OOM kill if the container exceeds the threshold.

For example, increasing memory request from 512Mi to 1Gi tells the scheduler that the Pod requires more memory. Increasing CPU limit from 500m to 1 CPU allows the container a higher CPU quota. Changing requests does not automatically increase the number of Pods, and changing limits does not give a node more capacity.

### 4.2. When Should You Scale Vertically?

Vertical scaling is appropriate when:

- A single replica needs more memory to process a large dataset or cache.
- The application is not easily split into multiple replicas.
- Adding Pods does not help because the work must run inside one large process.
- The workload experiences CPU throttling or OOM kills because requests/limits are too low.
- Over-allocation needs to be reduced after measuring actual usage.

For example, a report processor may only be able to process one large file in a single process. Adding more replicas does not split the file if the application does not support partitioning; increasing memory per Pod may be a better fit.

### 4.3. Limits of Vertical Scaling

A Pod can only be scheduled onto a node that satisfies its total requests and scheduling constraints. Increasing requests too much can leave a Pod Pending because no single node has enough allocatable resources, even if free resources summed across multiple nodes seem sufficient. This is resource fragmentation.

Changing CPU/memory on a running Pod may require recreating the Pod, depending on the tool and the in-place resize capabilities of the Kubernetes version, runtime, and resource type. VPA in `Recreate` mode may replace Pods to apply new requests. Some clusters support in-place resource updates under specific conditions; do not assume every workload can resize without disruption.

Memory cannot be flexibly compressed like CPU quota. If usage exceeds the memory limit, the container may be OOM killed. Lowering memory request/limit while the application is actively using a lot of memory can increase OOM or eviction risk.

## 5. Vertical Pod Autoscaler

Vertical Pod Autoscaler (VPA) is a Kubernetes add-on that analyzes usage history and provides CPU/memory request recommendations. Depending on `resourcePolicy` and `controlledValues` settings, VPA can manage requests only or both requests and limits.

Common components:

- **Recommender:** computes recommended resource levels from historical metrics.
- **Updater:** identifies Pods that need to be updated according to policy.
- **Admission controller:** adjusts requests based on recommendations when new Pods are created.

VPA can display fields such as `target`, `lowerBound`, `upperBound`, and `uncappedTarget`. These are recommendations, not guarantees that the workload will meet its SLO at all load levels.

### 5.1. Recommendation-Only VPA Example

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: orders-api
  namespace: production
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  updatePolicy:
    updateMode: "Off"
```

`Off` lets you observe recommendations without automatically updating Pods. VPA and its corresponding CRDs must be installed before applying this manifest. After evaluating representative data, operators can update manifests or choose an appropriate automatic update mode.

### 5.2. Update Modes

| `updateMode` | General behavior |
| --- | --- |
| `Off` | Provides recommendations only; does not automatically update Pod requests |
| `Initial` | Applies recommendations only when new Pods are created |
| `Recreate` | Can delete and recreate Pods to apply new resources |
| `InPlaceOrRecreate` | Prefers in-place resize if supported by the cluster; otherwise may recreate Pods |

Supported capabilities and mode names depend on the VPA/Kubernetes version. Check the documentation for the installed version, especially when using in-place resize. If VPA recreates Pods, account for replicas, readiness, PodDisruptionBudgets, rollouts, and capacity to avoid reducing service availability.

## 6. Node Scaling: Increasing Cluster Capacity

### 6.1. What Is Node Scaling?

Node scaling in this section focuses on changing the number of worker nodes or nodes in a node pool. Adding nodes gives the cluster more CPU, memory, local storage, and network capacity for the scheduler to place Pods. Removing nodes requires Pods on those nodes to be moved or terminated via drain/eviction procedures, with controllers recreating them elsewhere if desired state requires. Changing the machine size of individual nodes (for example, switching to an instance with more CPU/RAM) is a form of vertical scaling at the infrastructure layer; that usually requires replacing nodes or node pools depending on provider capabilities and is not the same as adding more nodes.

Node scaling is typically performed by the cloud provider, managed node groups, Cluster Autoscaler, or provisioning tools such as Karpenter. Specific configuration depends on the platform; the Kubernetes API has no single standard resource to describe every node pool across all cloud providers.

### 6.2. Cluster Autoscaler

Cluster Autoscaler typically watches for Pods that cannot be scheduled due to insufficient resources or node constraints. If a suitable node group exists and policy permits, it requests the infrastructure to provision additional nodes. Once a new node joins the cluster and becomes Ready, the scheduler can place Pending Pods onto it.

Cluster Autoscaler does not simply add nodes because average cluster CPU usage is high. The key signal is usually Pods that the scheduler cannot place on existing nodes due to requests or scheduling constraints. Therefore, requests set too low can prevent the cluster from recognizing a capacity shortage, while requests set too high can cause more nodes to be provisioned than necessary.

Cluster Autoscaler can also remove nodes when eligible nodes are considered underutilized and the Pods on them can be moved to other nodes. Scale-down is affected by PDBs, Pods with local storage, DaemonSets, node affinity, topology, taints, node group limits, and other protective conditions.

### 6.3. Node Pools and Machine Types

Not every Pod can run on every node. A cluster can have multiple node pools with different machine types and characteristics:

- General-purpose CPU nodes for standard APIs and workers.
- Memory-optimized nodes for caches or RAM-intensive workloads.
- GPU nodes for machine learning or accelerated processing workloads.
- Nodes with local SSDs or high network throughput for specialized workloads.
- Zonal nodes to satisfy topology and storage requirements.

Node selectors, node affinity, taints/tolerations, and topology spread constraints help place Pods on the right node group. If Cluster Autoscaler does not have a node group satisfying those constraints, Pods may remain Pending even if the cluster can add nodes in another group.

### 6.4. Node Scale-Down Requires Caution

When scaling down nodes, the autoscaler typically must identify movable Pods, request eviction, and wait for Pods to be recreated on other nodes. Pods using local storage, single-replica workloads, overly strict PDBs, or incompatible affinity can block scale-down.

Node scale-down should not be treated as simply deleting a machine. Ensure that:

- Pods have controllers managing them so they are recreated if evicted.
- Remaining nodes have enough capacity.
- PDBs allow voluntary disruptions.
- Stateful workloads have proper detach/attach procedures and data protection.
- Graceful termination completes before the node is removed.
- DaemonSets and system workloads are accounted for in remaining capacity.

## 7. Comparing the Three Scaling Approaches

| Criterion | Horizontal scaling | Vertical scaling | Node scaling |
| --- | --- | --- | --- |
| Primary change | Number of Pod replicas | CPU/memory per Pod | Number of worker nodes or node pool size |
| Commonly controlled target | Deployment/StatefulSet | Container/Pod resources | Infrastructure node group |
| Common automation mechanism | HPA | VPA | Cluster Autoscaler/node provisioner |
| Condition for effectiveness | Load can be split across replicas | A single replica needs more resources | Cluster lacks room to place Pods or needs different capacity |
| Common limits | Shared dependencies, partition or concurrency limits | Node size, quotas, fragmentation, and restarts | Node provisioning time, cloud quotas, failure domains, and cost |
| Effect on scale-up | Creates more Pods, increases total requests | Pods require more resources | Adds capacity for the scheduler to place Pods |
| Effect on scale-down | Terminates excess Pods | Lowers requests/limits or resizes Pods | Drains and deletes nodes |
| Main risks | Extra load on dependencies, cold starts | Pending Pods, OOMs, or disruption on recreate | Evictions, capacity shortages, or slow node provisioning |

## 8. Coordinating HPA, VPA, and Cluster Autoscaler

The three mechanisms can form a reaction chain:

1. Traffic increases, causing CPU usage or queue backlog to rise.
2. HPA increases the Deployment's replica count.
3. The scheduler tries to place the new Pods on existing nodes.
4. If no node has enough requests and satisfies constraints, Pods stay Pending.
5. Cluster Autoscaler or a node provisioner requests suitable additional nodes.
6. New nodes become Ready, and the scheduler places Pods onto them.
7. Pods complete startup and readiness; Service adds endpoints to the ready backend set.

VPA can provide recommendations to adjust CPU/memory requests per Pod in this chain. However, if VPA changes requests while HPA simultaneously scales on CPU utilization, the two mechanisms can interfere with each other.

### 8.1. HPA and VPA Controlling CPU Together

HPA's CPU utilization is usually calculated relative to CPU requests. If VPA changes CPU requests, the same absolute CPU usage produces a different utilization percentage. For example, a container using 400m CPU:

- With a 500m request, utilization is 80%.
- With a 1 CPU request, utilization is 40%.

If HPA targets 70%, changing the request can cause HPA to decrease or increase replicas even though the application's absolute CPU consumption has not changed. Therefore, clearly define which mechanism manages replica count and which manages per-Pod resources.

A common deployment pattern is:

- HPA controls replica count using CPU or business metrics.
- VPA runs in `Off` mode to recommend requests, which operators then review and apply.
- Or use automatic VPA only for workloads where HPA is not controlling the same resource metric, following version compatibility guidelines.

### 8.2. HPA and Cluster Autoscaler Complement Each Other

HPA decides how many Pods are needed. Cluster Autoscaler decides whether more nodes are needed to place those Pods. If HPA increases replicas but requests do not reflect actual demand, Cluster Autoscaler may fail to scale out on time or may over-provision.

For example, HPA creates four more Pods, each requesting 1 CPU. If existing nodes lack sufficient allocatable CPU, the new Pods stay Pending and Cluster Autoscaler can add nodes. If the request is set to only 10m even though the application typically needs 500m, the scheduler may pack too many Pods onto old nodes; no nodes are added even though actual CPU is saturated.

### 8.3. Concurrent Scaling Can Cause Oscillation

If HPA scales quickly, VPA increases requests, the node autoscaler adds nodes slowly, and HPA scales replicas back down before new nodes become Ready, the cluster may waste resources or oscillate. Tune stabilization windows, scale policies, min/max replicas, node provisioning limits, and startup times appropriately.

## 9. Factors Determining Scaling Speed and Safety

### 9.1. Startup Time and Readiness

New Pods do not immediately provide serving capacity upon creation. They still have to be scheduled, pull images, start processes, load configuration, warm caches, and pass readiness probes. If startup takes a long time, HPA needs to react earlier or maintain enough minimum replicas to absorb bursts.

Readiness probes must reflect the ability to handle traffic. Do not mark a Pod Ready in Service simply because the process opened a port if the application is still loading data or connecting to dependencies.

### 9.2. Scale-Down and Graceful Shutdown

When reducing replicas, Pods selected for termination need time to finish in-flight requests, stop accepting new work, commit data, and close connections. Configure `terminationGracePeriodSeconds`, `preStop` hooks, and application graceful shutdown logic to match real processing times.

For workers, stop pulling new messages before exiting and finish or return in-progress messages. For APIs, handle connection draining so load balancers do not continue sending requests to terminating Pods.

### 9.3. PDBs and Maintainability

PodDisruptionBudgets limit certain voluntary disruptions via the Eviction API. A PDB can affect node drains or node scale-down; it does not protect against all unexpected failures such as a node crash. PDBs must match replica counts and SLOs; an overly restrictive PDB can prevent nodes from being drained.

### 9.4. Requests, Limits, and Quotas

Requests govern scheduling feasibility and form the basis for some autoscaling metrics. Limits affect how containers use resources at runtime. Namespace ResourceQuotas, LimitRanges, node allocatable resources, and infrastructure quotas can block scaling even when HPA wants to add replicas.

## 10. Choosing a Scaling Strategy by Workload

| Workload type | Usually suitable strategy | Rationale and notes |
| --- | --- | --- |
| Stateless Web/API | HPA + node autoscaling | Scale replicas by requests/CPU; verify database and connection pools |
| Queue worker | HPA on queue length or message age + node autoscaling | Add consumers as backlog grows; limit concurrency and control retries |
| In-memory cache | HPA or VPA depending on architecture | Horizontal replicas can shard/distribute cache; vertical scaling increases cache per Pod within memory limits |
| Large batch job | VPA or larger nodes; add workers if tasks can be partitioned | A single job may need high memory/CPU; control concurrent jobs |
| Stateful database | Usually scale vertically first; scale horizontally via database replication/sharding mechanisms | Adding replicas does not automatically shard data or ensure consistency |
| GPU workload | GPU node pool + scheduling constraints; scale Pods by queue | Requires matching GPU type and quota; Pods cannot run on regular CPU nodes |
| DaemonSet | Node scaling determines Pod count per node | Adding nodes spawns additional DaemonSet Pods; replicas do not scale independently like a Deployment |

There is no single optimal strategy for every workload. Decisions must be based on load divisibility, state characteristics, bottlenecks, SLOs, startup time, and infrastructure limits.

## 11. Workflow for Designing and Validating Autoscaling

An applicable workflow:

1. **Identify the bottleneck:** Is CPU, memory, queue, network, storage, or a dependency limiting throughput?
2. **Define objectives:** Latency/error SLOs, queue processing time, throughput, or batch completion time.
3. **Measure the baseline:** Per-container usage, requests/limits, replicas, node capacity, startup time, and business metrics.
4. **Choose scaling layers:** Add Pods, increase per-Pod resources, or add nodes; decide whether multiple layers must work together.
5. **Set min/max and headroom:** Ensure minimum replicas, cost limits, and node pool capacity.
6. **Configure metrics and behavior:** Choose metrics correlated with the bottleneck; tune stabilization and scale policies.
7. **Test scale-up:** Measure HPA reaction time, node Ready time, Pod startup, and when endpoints join Service.
8. **Test scale-down:** Confirm scale-down does not drop requests, messages, or data.
9. **Observe and tune:** Check Pending Pods, throttling, OOMs, queue age, PDBs, node utilization, and SLOs.
10. **Document limits:** Cloud quotas, max nodes, partition limits, connection pools, and cost.

## 12. Observing Scaling State in Practice

```bash
# View HPA and current metrics
kubectl get hpa -n production
kubectl describe hpa orders-api -n production

# View Deployment replica counts
kubectl get deployment orders-api -n production

# Check if new Pods are Pending
kubectl get pods -n production -l app=orders-api -o wide
kubectl describe pod <pod-name> -n production

# View current CPU/memory (requires Metrics Server)
kubectl top pods -n production -l app=orders-api --containers
kubectl top nodes

# View node resources and placed requests
kubectl describe node <node-name>

# View scheduling and autoscaling events
kubectl get events -A --sort-by=.metadata.creationTimestamp

# View rollout status and ready replicas
kubectl rollout status deployment/orders-api -n production
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-api
```

For HPA using custom/external metrics, check the API aggregation layer and the corresponding adapter. For Cluster Autoscaler, check autoscaler logs and events or the provider's node pool interface; not every cluster grants users direct access to this component.

## 13. Common Scaling Errors

| Error | Consequence | Remediation |
| --- | --- | --- |
| HPA missing CPU requests | Cannot compute CPU utilization as intended | Declare container requests and verify metrics |
| HPA adds Pods but Pods stay Pending | Insufficient node capacity or scheduling constraints | Check events, requests, node pools, quotas, and Cluster Autoscaler |
| HPA does not react when queue grows | Using CPU metric that does not reflect backlog | Use custom/external metrics like queue length or message age |
| Adding Pods overloads the database | Shared dependency is the bottleneck | Limit concurrency, connection pools, add caching, or scale dependency |
| VPA increases requests causing HPA to scale down | HPA utilization shifts as requests change | Separate control ownership, use VPA Off, or use an appropriate metric |
| Large Pod cannot be scheduled | No node has enough resources or fragmentation occurs | Choose a larger node pool, adjust requests, or split the workload |
| New nodes come up slowly | Pods stay Pending long after autoscaler requests nodes | Maintain headroom, suitable min nodes, and optimize images/startup |
| Scale-down causes request errors | Missing graceful shutdown or connection draining | Use preStop hooks, termination grace periods, and proper readiness |
| Nodes fail to scale down | PDB, local storage, affinity, or unmovable Pods | Check why the autoscaler cannot drain/evict |
| Continuous up/down oscillation | Noisy metrics, overly sensitive thresholds, or missing stabilization | Tune targets, stabilization windows, and policies |

## 14. Self-Check Questions

1. What does horizontal scaling change? When is it suitable for stateless applications?
2. How does vertical scaling differ from changing replica counts?
3. What does node scaling provide to the scheduler, and why does it not automatically create application replicas?
4. How does HPA use CPU requests when calculating CPU utilization?
5. Why can HPA increase replicas while new Pods remain Pending?
6. How does VPA `Off` differ from `Recreate`?
7. Why can HPA and VPA controlling CPU at the same time interfere with each other?
8. What signal does Cluster Autoscaler typically rely on to scale up nodes?
9. How do PDBs and graceful shutdown affect scale-down?
10. What metric should a queue worker use if CPU is low while backlog is growing?

Horizontal scaling increases the number of replicas to distribute work; vertical scaling increases resources per replica; node scaling increases infrastructure capacity to run workloads. HPA, VPA, and Cluster Autoscaler solve different parts of the problem. When metrics accurately reflect the bottleneck, requests match reality, and scaling mechanisms coordinate within well-defined bounds, the cluster can adapt to changing load while preserving SLOs and controlling costs.
