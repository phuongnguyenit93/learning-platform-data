# Distinguishing Scheduling Requests from Runtime Execution Limits

When declaring resources for a container, Kubernetes typically uses two sets of values: **requests** and **limits**. These two sets are related but solve different problems. Requests describe the amount of resources a workload asks for so the scheduler can evaluate whether a node has enough capacity to accept the Pod. Limits set the resource usage cap enforced by the execution environment while the container runs.

If requests are set too high, a Pod may remain Pending even when nodes still have idle resources. If requests are set too low, the scheduler may pack too many Pods onto the same node and increase the risk of resource contention. If limits are set too low, containers may experience CPU throttling or OOM kills even when the application needs additional resources during traffic spikes.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand how a cluster schedules workloads, maintains desired state, and self-heals upon failure. Distinguishing requests from limits helps explain scheduling decisions, runtime CPU and memory behavior, quality of service, autoscaling, and states such as Pending, throttling, or OOMKilled.

## 1. Requests and Limits Answer Two Different Questions

A **resource request** is the amount of resources a container asks for. The scheduler uses requests to calculate whether a node has enough available resources for the Pod. Requests are also used by other mechanisms, such as the Horizontal Pod Autoscaler when computing percentage-based utilization, as a reference baseline.

A **resource limit** is the maximum resource threshold a container is allowed to consume under the enforcement mechanism for that resource type. Kubelet and the container runtime configure the corresponding limits on the node. CPU and memory limits behave differently because the two resources have different characteristics.

| Aspect | Requests | Limits |
|---|---|---|
| Question | How many resources does the workload need to be scheduled? | What is the maximum the workload is allowed to use while running? |
| Primary consumer | Scheduler and controllers/autoscalers that reference requests | Kubelet, runtime, and kernel enforcement mechanisms |
| Meaning for CPU | Basis for committed resource accounting and CPU share weight under contention | Sets a CPU ceiling; container may be throttled when exceeding it |
| Meaning for memory | Basis for Pod placement feasibility and one factor in node-pressure handling | Sets a memory cap; exceeding it can lead to an OOM kill |
| Is it actual usage? | No | No |
| Is it a dedicated hardware guarantee? | Not a dedicated physical partition; it is a demand counted against the node's budget | Does not guarantee the container will always be supplied resources up to that threshold |

Requests and limits do not replace each other. A container can have a 500m CPU request and a 1 CPU limit: the scheduler counts 500m when placing the Pod, while the runtime allows the container to use up to 1 CPU under CPU-limiting mechanisms.

## 2. How Does the Scheduler Use Requests?

When choosing a node, the scheduler compares the Pod's requests against the node's remaining allocatable resources. A simplified view:

~~~text
Remaining allocatable resources
  = node allocatable
  - sum of requests counted for Pods already assigned to the node

A Pod fits resource-wise only when:
  effective Pod requests <= remaining allocatable resources
~~~

This is a scheduling calculation based on requests, not a measurement of CPU or memory currently being consumed at that moment. A node may have low current CPU usage yet still refuse additional Pods because total requests have already consumed its allocatable budget. Conversely, a node may have higher actual CPU usage than total requests because containers are permitted to use extra CPU when resources remain available.

For example, a node has 4 allocatable CPUs. Pods already counted by the scheduler total 3 CPU in requests. A new Pod requests 1.5 CPU. The Pod does not fit that node under the request calculation, even if the current CPU graph shows the node is only using 2 CPU.

### Allocatable Differs from Capacity

A node reports both capacity and allocatable:

- **Capacity** is the total resources the node possesses.
- **Allocatable** is the amount of resources available to Pods after reserving portions for the system and node management components according to configuration.

The scheduler uses allocatable as its scheduling baseline. Therefore, do not take the total CPU/RAM listed in machine specs and assume all of it can be allocated to workloads.

### Effective Pod Requests

The scheduler does not simply add a single request field. Pod resources are computed across the containers in the Pod, including rules for init containers and related components. With standard init containers, the effective resource request is determined by the sum of concurrent application container requests and the largest init container request, plus Pod overhead if the RuntimeClass declares overhead. Native sidecars and newer features can make the detailed calculation more complex.

When investigating an unschedulable Pod, inspect requests at each container, init container, and Pod overhead if present. Do not visually sum only the application containers and conclude the scheduler miscalculated.

## 3. CPU Requests and CPU Limits

CPU is a time-shareable resource. If a container needs more CPU than its request, it can still use idle CPU on the node provided no limit blocks it and capacity is available. When multiple containers contend for CPU, requests contribute to determining their relative CPU weights.

### CPU Units

- 1 CPU equals one core or one vCPU as Kubernetes represents CPU resources.
- 1000m equals 1 CPU.
- 500m equals half a CPU.
- 100m equals one-tenth of a CPU.

Example declaration:

~~~yaml
resources:
  requests:
    cpu: 500m
  limits:
    cpu: "1"
~~~

The container requests 0.5 CPU for scheduler placement calculations and is allowed to use up to 1 CPU. If the workload occasionally needs 800m and the node has available CPU, the container can use that extra capacity.

### A CPU Request Is Not a CPU Ceiling

If you set only a CPU request without a CPU limit, the container is not capped at the request value. It can consume more than its request when the node has free CPU. When multiple containers compete, the request influences the relative weight the kernel uses to divide CPU time.

Thus, a low request does not mean the container can only run at that rate. It means the scheduler counts a lower demand and the container has a lower relative weight during CPU contention.

### CPU Limits Are Enforced via Throttling

CPU limits are typically implemented through the cgroup quota/period mechanism. When a container consumes its entire quota within a period, its processes can be throttled until the next period. CPU is not permanently "cut off"; processes are restricted in how much execution time they get during those intervals.

CPU throttling can increase latency, reduce throughput, and make processing times fluctuate, especially for latency-sensitive workloads or workloads with sudden traffic bursts. A container with a low CPU limit can be throttled even when the node still has idle CPU, because the limit applies per container.

Do not choose a CPU limit simply by multiplying the request by a fixed factor. Measure actual load, p95/p99 latency, throttling levels, and resource-sharing goals. For some services requiring consistent latency, operations teams may consider setting only requests and relying on namespace policies/quotas to control aggregate resources; this decision must be weighed against the risk of one container consuming excessive CPU.

## 4. Memory Requests and Memory Limits

Memory differs from CPU in that it cannot be time-sliced in the same manner as CPU. When a process holds memory pages, the system cannot simply pause it to lend its memory capacity to another process and resume it like CPU.

### Memory Requests Are a Scheduling Basis

The scheduler uses memory requests to evaluate whether a node has enough budget for a Pod. A memory request is not an amount of RAM isolated and locked exclusively for the container. A container can use less or more than its request if limits and node conditions allow.

When a node experiences memory pressure, kubelet may have to evict Pods. Requests, usage relative to requests, QoS class, and Pod Priority are factors involved in eviction ordering. Thus, setting a request too low can make a workload more vulnerable when the node runs low on memory.

### Memory Limits Are Enforced via the OOM Mechanism

A memory limit sets the memory ceiling a container is allowed to use. The kernel tracks usage per cgroup; when the limit is exceeded, processes in the container may be terminated by the kernel OOM killer. Kubernetes typically records the container status as OOMKilled. If `restartPolicy` permits, kubelet may restart the container according to policy.

Memory is not throttled the way CPU is. Upon hitting the limit, the application risks being killed rather than merely running slower. If an application's memory grows with load, caches, or large data processing, a limit that is too low can cause OOMKilled and CrashLoopBackOff.

### Request Lower Than Limit

A common configuration sets the memory request lower than the memory limit:

~~~yaml
resources:
  requests:
    memory: 512Mi
  limits:
    memory: 1Gi
~~~

The scheduler counts 512Mi when placing the Pod. The container can use more than 512Mi if needed, up to the 1Gi limit. If the node experiences memory pressure before the container hits its limit, the Pod can still be evicted by kubelet's decision.

Therefore, "the container has not hit its memory limit" does not mean "the Pod will definitely not be evicted." A limit is a container-level threshold; eviction due to node pressure is a broader node-protection mechanism.

## 5. Ephemeral Storage and Extended Resources

In addition to CPU and memory, Kubernetes allows declaring requests/limits for ephemeral-storage. This resource relates to local temporary storage on the node, such as the container's writable layer, container logs, and data in certain temporary volumes like `emptyDir` backed by the node's filesystem.

Example:

~~~yaml
resources:
  requests:
    ephemeral-storage: 1Gi
  limits:
    ephemeral-storage: 2Gi
~~~

Kubelet can track ephemeral storage usage and evict a Pod when usage exceeds the threshold or when the node experiences disk pressure. This mechanism differs from CPU throttling and memory OOM. With `emptyDir` using `medium: Memory`, data is stored in memory and counted toward memory usage rather than disk ephemeral storage.

Extended resources such as GPUs are advertised by nodes or device plugins. The scheduler only places a Pod on a node that has the corresponding resource available. For extended resources, overcommit like CPU is typically not possible; if both request and limit are declared, they must be equal. Some device resources are declared via limits and the request is inferred according to API rules.

## 6. QoS Class: How Kubernetes Categorizes Pods by Requests and Limits

Kubernetes assigns a Quality of Service (QoS) class to a Pod based on the CPU/memory requests and limits of its containers:

| QoS Class | General Condition | Characteristics |
|---|---|---|
| Guaranteed | All containers have CPU and memory requests equal to limits, and all required fields are set | Stronger resource assurance; higher priority than BestEffort in certain OOM/eviction scenarios |
| Burstable | The Pod has at least one request or limit but does not satisfy Guaranteed criteria | Can use extra resources within allowed limits; protection level depends on configuration and node pressure |
| BestEffort | No container declares any CPU or memory request/limit | No request budget; typically the most vulnerable group when a node is under pressure |

QoS class is not a score of application quality. It is a classification Kubernetes uses for resource management and certain decisions when a node is under pressure.

Guaranteed does not mean a Pod is always guaranteed to run error-free or never be OOM-killed. If a container hits its memory limit, it can still be OOMKilled. Nor does QoS replace Pod Priority, eviction policies, requests, limits, or application design.

## 7. Example Resource Declaration for a Workload

Suppose an API runs three replicas. Each replica normally needs around 400m CPU and 600Mi memory, but during peak hours may need up to 1 CPU and 1Gi memory. The operations team sets requests so the scheduler places Pods based on baseline demand, while limits cap maximum usage based on load testing.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example/orders-api:3.2
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 400m
              memory: 600Mi
            limits:
              cpu: "1"
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
~~~

With three replicas, the scheduler counts total requests of roughly 1.2 CPU and 1800Mi memory for the three application containers, aside from factors like init containers, Pod overhead, and other resources. Declared total limits are up to 3 CPU and 3Gi memory if all three containers hit their ceilings simultaneously; this is not an amount of resources pre-reserved for the Deployment.

If each Pod typically uses 700m CPU while its request is only 400m, the scheduler may place more Pods than appropriate for real load. If those Pods spike together, they may contend for CPU or put memory pressure on the node. Conversely, if requests are much higher than demand, the scheduler may waste allocatable capacity and fail to place other Pods.

The values in this example only illustrate declaration syntax. In real systems, measure load, examine distributions over time, inspect p95/p99 latency, and evaluate behavior during load spikes or node loss.

## 8. Requests, Limits, and Autoscaling

### Horizontal Pod Autoscaler Uses Requests as the Denominator

The Horizontal Pod Autoscaler (HPA) can adjust replica counts based on CPU or memory utilization. For percentage-based utilization metrics, usage is compared against the corresponding requests.

For example, if a container has a 500m CPU request and is using 250m, utilization is 50% of the request. If the request is omitted, HPA cannot normally calculate request-based utilization for that container; the utilization metric may have no value for making scaling decisions.

Limits are not the denominator for CPU utilization in HPA. Therefore, changing a request can alter the utilization ratio seen by HPA even if actual CPU consumption does not change.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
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
          averageUtilization: 65
~~~

HPA requires Metrics Server or an appropriate metrics source for resource metrics. If metrics are unavailable, requests are undeclared, or the workload lacks sufficiently reliable data, HPA may not scale as expected. When investigating, inspect the HPA's status and Events rather than looking only at replica counts.

### Cluster Autoscaling Relies on Unschedulable Pods

The Cluster Autoscaler can scale up a node group when Pods are Pending due to insufficient resources and could be scheduled if an appropriate node were added. It relies on Pod requests and scheduling constraints. If requests are too high or hard constraints are incompatible with the node group, scaling up may not resolve the Pending state.

### Vertical Pod Autoscaler

The Vertical Pod Autoscaler (VPA), when deployed, can recommend or adjust requests/limits based on observed usage. How changes are applied can impact the Pod lifecycle because some modes require recreating Pods to update resources. VPA must be coordinated with HPA, especially when both adjust based on CPU/memory.

## 9. Namespace LimitRange and ResourceQuota

Administrators can use a LimitRange to set defaults or min/max bounds for container and Pod resources in a namespace. For example, a LimitRange can populate default requests/limits when a manifest leaves them out.

A ResourceQuota limits the total amount of resources or number of objects consumed within a namespace. When total requests or limits hit the quota, creating new Pods can be rejected right at admission.

The two mechanisms serve distinct roles:

| Mechanism | Purpose | Example |
|---|---|---|
| LimitRange | Defines defaults and resource bounds per container/Pod | Container must have a minimum memory request; if omitted, use the default |
| ResourceQuota | Caps total consumption or requests within a namespace | Total CPU requests cannot exceed 20 cores |

When a Pod cannot be created due to quota, API server events or messages usually indicate which quota was exceeded. When a Pod is created but remains Pending at the scheduler, compare resource requests against node allocatable capacity. Do not confuse these two cases.

## 10. Choosing Requests and Limits with Evidence

Do not set requests and limits by intuition or copy a single template across every application. A practical workflow can include:

1. **Measure representative load.** Collect CPU, memory, ephemeral storage, request rate, throughput, and latency under both normal load and peak hours.
2. **Determine requests.** Choose requests reflecting the resources needed for stable scheduling. For CPU, examine sustained usage and performance targets; for memory, examine working set and reasonable peaks based on application behavior.
3. **Determine limits.** Evaluate the consequences of CPU throttling or reaching memory caps. Set memory limits with enough headroom for peak load while still protecting the node.
4. **Check total replica load.** Sum requests across replicas, init containers, Pod overhead, and other workloads on nodes.
5. **Verify autoscaling.** Ensure HPA has appropriate requests and utilization targets that reflect serving capacity.
6. **Test under contention.** Verify CPU throttling, OOM, eviction, latency, and resilience during node loss.
7. **Tune with data.** Monitor post-deployment trends and update resources when load profiles shift.

Key considerations:

- Low CPU requests can increase Pod density but also lower CPU share weight under contention.
- Low CPU limits can cause throttling and increase latency.
- Memory requests lower than real demand cause the scheduler to underestimate occupancy and can increase risk under node pressure.
- Memory limits lower than legitimate peak usage can cause OOMKilled.
- Omitting limits does not mean unlimited resources; containers remain bound by node capacity, quotas, eviction, and other policies.
- Setting request equal to limit for every workload creates Guaranteed QoS, but can reduce resource utilization efficiency and flexibility.

## 11. Diagnosing Issues Related to Requests and Limits

### Pod Pending Due to Insufficient Resources

~~~bash
kubectl describe pod <pod-name>
kubectl get nodes
kubectl describe node <node-name>
~~~

Read Events for `FailedScheduling` messages. Compare the Pod's requests against node Allocatable and already-allocated requests. Check CPU, memory, extended resources, maximum Pod count, volume topology, and placement constraints.

### CPU Throttling

Check CPU usage, CPU throttling metrics from cgroups or the monitoring system, and application latency and throughput. If a container frequently hits its quota, check whether the limit is too low, whether the request reflects what is needed during contention, and whether the workload's processing can be optimized.

~~~bash
kubectl top pod <pod-name> --containers
kubectl describe pod <pod-name>
~~~

`kubectl top` shows usage provided by Metrics Server and does not directly report throttling. Confirming throttling requires cgroup metrics or appropriate node observability tools.

### OOMKilled or Memory Pressure

~~~bash
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o yaml
kubectl top pod <pod-name> --containers
kubectl describe node <node-name>
~~~

Check terminated state, `OOMKilled` reason, exit code, restart count, memory usage, memory request/limit, and node Events. Distinguish a container hitting its memory limit from kubelet evicting a Pod due to node pressure; the two causes may require different remedies.

### Pod Evicted Due to Ephemeral Storage

Check Pod and node Events, writable layer usage, container logs, `emptyDir`, and ephemeral-storage request/limit. If the application writes excessive temporary files or logs, control data volume and lifecycle.

### HPA Not Scaling as Expected

~~~bash
kubectl describe hpa orders-api
kubectl get hpa orders-api
kubectl top pods -l app=orders-api
~~~

Check whether metrics are available, whether CPU/memory requests are declared on the relevant containers, which request utilization is being measured against, whether the target is reasonable, and whether the Deployment is capped by `maxReplicas` or quota.

## 12. Common Misconceptions

**"Request is the maximum a container can use."** Request is the basis for scheduling and share weighting. A container can use more than its request if not blocked by a limit and the node has available resources.

**"Limit is a guaranteed amount of resources."** Limit is a maximum ceiling, not a commitment that the container will always receive that amount of resources.

**"CPU limits and memory limits work the same way."** CPU limits can cause throttling; memory limits can lead to OOM kills when exceeded.

**"If a node's current CPU usage is low, the Pod will definitely schedule."** The scheduler evaluates requests against allocatable and allocated Pods, not just instantaneous actual CPU usage.

**"A container exceeding its memory request will be killed immediately."** Exceeding a request does not automatically trigger OOMKilled. The container can keep using memory up to its limit, though it may be more vulnerable when the node experiences memory pressure.

**"HPA uses limits to calculate CPU percentage."** Percentage-based HPA resource utilization uses requests as its baseline. Missing requests can prevent utilization from being computed.

**"Not setting a limit means the workload has no boundaries."** Workloads remain subject to node capacity, quotas, eviction, QoS, and other policies.

## 13. Self-Check

1. A Pod requests 2 CPU, but the node only has 1.5 CPU allocatable left by request accounting. Why can the Pod stay Pending even though actual CPU usage on the node is low?
2. A container has a 500m CPU request and a 1 CPU limit. When the node is idle, can the container use 800m? What happens when it hits its CPU limit quota?
3. A container has a 512Mi memory request and a 1Gi limit. It uses 800Mi while the node undergoes memory pressure. Why can the Pod still be evicted?
4. Why can a memory limit cause OOMKilled while a CPU limit typically causes throttling?
5. An HPA sets a 60% target CPU utilization. If a container lacks a CPU request, what can happen to the utilization calculation?
6. Distinguish LimitRange and ResourceQuota when a Pod cannot be created in a namespace.
7. A Pod is Pending with an insufficient CPU message while nodes show low CPU usage. Which fields will you inspect to determine committed requests and remaining allocatable capacity?

When you understand requests and limits properly, you can design workloads suited to cluster capacity, explain why Pods remain Pending, recognize CPU throttling and OOMKilled, and configure autoscaling and quotas on a sound footing. This forms the foundation for stable Kubernetes resource management and sustaining workload performance.
