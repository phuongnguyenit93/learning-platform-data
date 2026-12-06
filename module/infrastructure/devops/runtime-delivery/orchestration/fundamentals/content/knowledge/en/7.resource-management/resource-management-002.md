# Declaring CPU, Memory, and Ephemeral Storage Demands

## 1. Why Must Workloads Declare Resource Demands?

A Pod can only be scheduled onto a node when the cluster has sufficient resources matching the Pod's requirements and other scheduling constraints. Once running, containers continue consuming CPU, memory, and local storage. If workloads do not declare reasonable demands, the scheduler cannot allocate resources accurately; a single container could consume excessive CPU, memory, or disk and impact other workloads on the same node.

In Kubernetes, each container can declare **requests** (resource demands) and **limits** (resource caps) under `resources`. Three resource groups typically matter when running containers:

- **CPU:** processing power that processes need to perform work.
- **Memory:** RAM actively used by processes and related components.
- **Ephemeral storage:** temporary storage capacity on the node, typically including the container's writable layer, logs, and disk-backed local volumes such as `emptyDir`.

Requests and limits serve different purposes. Requests help the scheduler calculate Pod placement feasibility and influence how resources are shared under contention. Limits set usage thresholds for a container or workload according to Kubernetes and node enforcement mechanisms. Declaring these two values is an operational design decision, not merely descriptive metadata.

## 2. How Do Requests and Limits Differ?

`requests` describes the amount of resources a workload requires to be accounted for during scheduling. The scheduler sums Pod requests according to resource rules and compares them with the remaining allocatable resources on nodes. A Pod may fail to schedule if no node satisfies its requests and other constraints.

`limits` sets the maximum usage a container is allowed to consume per resource type. How the system reacts when a limit is reached depends on the resource type:

| Resource | What Requests Are Used For | When Limits Are Reached |
| --- | --- | --- |
| CPU | Calculating Pod placement feasibility; contributing to CPU weight during contention | Container CPU time is restricted via throttling; processes typically continue running more slowly |
| Memory | Calculating Pod placement feasibility and serving as an important basis in certain memory-pressure handling decisions | Container may be OOM-killed by the kernel when exceeding the memory limit; kubelet may restart it depending on restart policy and state |
| Ephemeral storage | Calculating required local storage capacity during scheduling | Kubelet may evict the Pod when tracked usage exceeds the limit or the node runs low on disk space |

Requests are not a hard usage cap. A container can use more than its request if the node has available resources and no limit restricts it. Conversely, setting requests too low can cause the scheduler to pack too many Pods onto a node, increasing contention when real load rises.

Limits do not mean the same thing across all three resource types either. CPU limits typically cause throttling; memory limits can lead to OOM kills; ephemeral-storage limits can lead to eviction. Therefore, you should not interpret limits generically as "the container will never exceed that number in the same way."

## 3. CPU, Memory, and Ephemeral Storage Units

### 3.1. CPU

Kubernetes expresses CPU in cores or millicores:

- `1` CPU equals one core or one vCPU as advertised by the node.
- `500m` equals 0.5 CPU.
- `100m` equals 0.1 CPU.
- `250m` equals 0.25 CPU.

The letter `m` stands for millicore, or one thousandth of a CPU. CPU can be declared as a decimal such as `0.5` or in millicores such as `500m`. Precision finer than `1m` cannot be declared.

For example, an API that needs roughly a quarter core during normal operation can set a request of `250m`. If the workload needs to burst up to one full core, it can set a limit of `1`. Appropriate values must be determined through measurement and load testing; a CPU request does not by itself guarantee a process always receives that exact CPU amount at all times.

### 3.2. Memory

Memory is expressed in bytes with decimal or binary suffixes. Common units:

| Unit | Interpretation |
| --- | --- |
| `1k`, `1M`, `1G` | Decimal system: 1,000, 1,000,000, 1,000,000,000 bytes |
| `1Ki`, `1Mi`, `1Gi` | Binary system: 1,024, 1,048,576, 1,073,741,824 bytes |

In manifests, `256Mi` and `1Gi` are usually easy to read when specifying RAM capacity. Pay close attention to casing and suffixes: `400m` is interpreted as 0.4 bytes in quantity syntax, not 400 megabytes. For memory, use units such as `Mi` or `Gi` to avoid confusion.

A memory request should reflect typical demand and provide a sound basis for the scheduler. A memory limit must be sufficient for reasonable peak usage, including heap, native memory, caches, buffers, and runtime overhead. Setting the limit too low can cause the container to be OOM-killed during load spikes or large operations.

### 3.3. Ephemeral Storage

`ephemeral-storage` describes local temporary storage capacity consumed by containers and Pods on a node. Common consumers include:

- The container's writable filesystem layer (*writable layer*), such as temporary files written by the application inside the container.
- Container logs written by the runtime on the node.
- Contents of disk-backed `emptyDir` volumes.

This resource differs from a PersistentVolumeClaim (PVC). Data in ephemeral storage has a lifecycle tied to the Pod or container and may be lost when the Pod is deleted or recreated. Business data that must survive Pod replacement should be stored in an appropriate data service or persistent volume.

## 4. Declaring Requests and Limits in a Pod

Requests and limits are declared per container in `spec.containers[].resources`. The following example describes an API with CPU, memory, and ephemeral storage demands:

```yaml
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
          image: registry.example.com/orders-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
              ephemeral-storage: 1Gi
            limits:
              cpu: "1"
              memory: 512Mi
              ephemeral-storage: 2Gi
```

With this configuration, the scheduler counts each Pod as requesting 250m CPU, 256Mi memory, and 1Gi ephemeral storage. The container can use more than 250m CPU when resources are available, up to the 1 CPU limit; memory can grow above the request but is capped at 512Mi; ephemeral storage usage is tracked with a 1Gi request and a 2Gi limit.

Because the Deployment has three replicas, the nominal total requests across the three Pods are 750m CPU, 768Mi memory, and 3Gi ephemeral storage, excluding other containers, init containers, Pod overhead, or cluster-level limits. This serves as the baseline for scheduling and capacity planning; actual usage can fluctuate.

### 4.1. Requests and Limits for Multiple Containers

In a Pod with multiple containers running concurrently, the requests of application containers are summed per resource type. Therefore, sidecars must also have appropriate requests and limits. A log agent may use less CPU than the API, but still must be counted toward the Pod's total demand.

Standard init containers run sequentially before application containers. For a Pod using standard init containers, the effective request for each resource type is calculated based on the greater of the sum of concurrent application container requests and the largest request of any single init container; Pod overhead (if any) is added according to Kubernetes rules. Do not sum sequential init container requests as if they run concurrently. Native sidecars have a different lifecycle from standard init containers and follow separate resource calculation rules depending on the Kubernetes version; consult your cluster version's documentation when using them.

### 4.2. When Only One of the Two Values Is Declared

In some configurations, if only a limit is specified without a request, Kubernetes may default the request to the limit for that resource unless an admission policy or another defaulting mechanism intervenes. If only a request is specified, the container may have no hard limit for that resource. A `LimitRange` in the namespace can set default values or min/max bounds for requests and limits.

For predictable configuration, explicitly declare both requests and limits for CPU, memory, and ephemeral storage based on real demand. Also check the namespace's `LimitRange` and `ResourceQuota` if the resulting resource after creation differs from the intended manifest.

## 5. CPU: Allocation Under Contention and Throttling

CPU is a time-shareable resource. When multiple containers need CPU simultaneously, the runtime and kernel distribute execution time based on resource-control mechanisms. A CPU request contributes to determining a container's relative weight under contention; it is not an exclusive number of cores permanently dedicated to it.

CPU limits are typically enforced through quotas. When a container exhausts its quota within a control period, its processes are throttled until the next period. Containers are usually not terminated simply for hitting a CPU limit; instead, processing time increases, requests slow down, and latency can rise.

For example, an API has a request of `250m` and a limit of `500m`. When the node is idle, the container can use more than 250m if CPU is available. When load increases and the container continuously hits the 500m quota, the kernel throttles CPU. If latency rises alongside throttling metrics, the limit may be too low or the application may need processing optimization.

A CPU limit that is too low can cause throttling even when the node still has idle CPU, because the container is not allowed to exceed its quota. A CPU request that is too low can cause the scheduler to pack too many Pods onto the same node and make them compete heavily under high load. Therefore, evaluate requests, limits, actual usage, and application latency together.

## 6. Memory: Limits, OOM, and Node Memory Pressure

Memory cannot be time-shared in the same way as CPU. Processes using RAM must retain their memory pages to keep running. When a container exceeds its memory limit, the kernel may select a process inside the container as an OOM victim and terminate it. Kubernetes typically reports the termination reason as `OOMKilled`; kubelet handles the container according to the Pod's restart policy.

A memory request plays a role in scheduling and memory-pressure handling. A container can use more than its request if the node still has memory, though this makes it more likely to be considered when the node experiences memory pressure. If the node runs low on memory, kubelet may evict Pods according to policy and priority order based on QoS, usage relative to request, and priority. Consequently, a request much lower than actual usage can leave a workload more vulnerable when the node is under pressure.

Two situations must be distinguished:

- **Container exceeds memory limit:** it can be OOM-killed at the container level. Container status may show `reason: OOMKilled`.
- **Node experiences memory pressure:** kubelet may evict Pods to protect the node. An evicted Pod may be recreated on another node by its controller if the cluster has available capacity.

Setting a memory limit should be based on peak usage under load conditions, not just average usage. For runtimes with a heap, factor in native memory, thread stacks, direct buffers, caches, and non-heap memory. If you set the memory limit equal only to the heap size, the application can be OOM-killed before the heap reaches its threshold.

## 7. Ephemeral Storage and Temporary Volumes

### 7.1. What Counts Toward Ephemeral Storage

Node ephemeral storage is typically consumed by three main sources:

1. **Writable layer:** files created or modified by the application inside the container's writable filesystem.
2. **Container logs:** logs written by the container to stdout/stderr and stored on the node by the runtime.
3. **Disk-backed `emptyDir`:** temporary data shared among containers within the same Pod and stored on the node's filesystem.

If an application writes large temporary files, logs are not rotated, or an agent fails to delete processed files, node disk usage can grow rapidly. When a node runs low on disk space, kubelet may mark `DiskPressure` and evict Pods. If a Pod or container exceeds its configured ephemeral-storage limit, kubelet can also evict the Pod under node measurement mechanisms.

Tracking ephemeral storage depends on filesystem configuration and how kubelet measures usage on the node. If a node uses an unsupported filesystem layout or metrics are incomplete, usage may not be reflected as expected. Therefore, inspect how the cluster configures the image filesystem, node filesystem, and logging.

### 7.2. Using `emptyDir` for Temporary Data

`emptyDir` creates a temporary storage area tied to the Pod's lifecycle. Containers can mount that same volume to exchange files. For example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 2Gi
  containers:
    - name: worker
      image: registry.example.com/report-worker:1.0.0
      volumeMounts:
        - name: scratch
          mountPath: /work
      resources:
        requests:
          cpu: 500m
          memory: 512Mi
          ephemeral-storage: 1Gi
        limits:
          cpu: "1"
          memory: 1Gi
          ephemeral-storage: 3Gi
```

`sizeLimit: 2Gi` sets a capacity limit for the `emptyDir` volume. It is not a storage request reserved by the scheduler. The `ephemeral-storage: 1Gi` request helps the scheduler account for the Pod's temporary storage needs; `ephemeral-storage: 3Gi` is the container limit for `worker` in this example. Kubelet tracks local usage for containers and the Pod; if usage exceeds the configured limit, the Pod may be evicted. For multi-container Pods, consider each container's requests/limits and the Pod's total usage. Volume and resource limits should be designed consistently so workloads are not evicted before finishing tasks.

`emptyDir` persists across container restarts within the Pod, but is deleted when the Pod is removed from the node. It is suitable for caches, intermediate files, temporary data exchange, or scratch space. Do not use `emptyDir` to store data that must survive Pod replacement.

### 7.3. Memory-Backed `emptyDir` vs. Disk Ephemeral Storage

You can set `emptyDir.medium: Memory` to use tmpfs:

```yaml
volumes:
  - name: memory-scratch
    emptyDir:
      medium: Memory
      sizeLimit: 256Mi
```

A memory-backed volume resides in RAM, and data written to it counts toward the memory usage of the container writing the data—not disk ephemeral storage like the default `emptyDir`. If an application writes large amounts of data to tmpfs, it can quickly hit its memory limit or contribute to node memory pressure. `sizeLimit` bounds the volume size, but does not replace declaring appropriate memory requests/limits.

## 8. QoS Classes and Impact Under Node Resource Scarcity

Kubernetes classifies Pods into three Quality of Service (QoS) classes based on CPU and memory requests and limits:

| QoS Class | General Condition | Operational Meaning |
| --- | --- | --- |
| `Guaranteed` | Every container has CPU and memory requests and limits; request equals limit for each resource | Stronger resource assurance; generally prioritized for protection during node pressure |
| `Burstable` | The Pod has at least one request or limit but does not meet Guaranteed criteria | Can use more than its request when resources exist, but is more exposed than Guaranteed under certain pressure scenarios |
| `BestEffort` | No container declares any CPU or memory request/limit | No CPU/memory requests declared; usually the group most likely to be evicted first when a node runs low on resources |

QoS class is determined from CPU and memory; `ephemeral-storage` does not determine the QoS class. A Pod with ephemeral-storage requests/limits but no CPU or memory declarations can still be `BestEffort`.

QoS class is not a guarantee that a `Guaranteed` Pod will never be evicted or OOM-killed. Nodes can still fail, processes can still exceed their memory limits, and kubelet may still need to protect system resources. QoS is a signal in management and eviction mechanisms, not an absolute availability guarantee.

## 9. How to Determine Appropriate Requests and Limits

You should not choose requests and limits simply by copying another workload's configuration. A practical workflow can include:

1. **Measure baseline:** run the application with representative data and traffic; collect CPU, memory, writable layer size, logs, and `emptyDir` usage.
2. **Measure under elevated load:** perform load testing, recording peak usage, ramp-up times, batch spikes, and background tasks.
3. **Set requests:** choose levels that reflect normal scheduling demand and avoid excessive overcommit on nodes.
4. **Set limits:** choose thresholds that protect the node and other workloads while giving the application enough room to operate at expected load.
5. **Verify threshold behavior:** observe CPU throttling, OOMKilled, evictions, DiskPressure, and application latency.
6. **Adjust over time:** update values as application versions, traffic, or data characteristics evolve.

For APIs, memory tends to be steadier per replica but can grow with concurrent requests. CPU usually scales with throughput and processing complexity. Ephemeral storage can grow with log volume, file uploads, caches, or temporary reports. These patterns must be measured rather than assuming a single value fits every environment.

## 10. Diagnosing Improper Resource Declarations

Common commands:

```bash
# View Pods and overall status
kubectl get pods -o wide

# View requests/limits, container status, events, and error reasons
kubectl describe pod <pod-name>

# View declared resources in the stored manifest
kubectl get pod <pod-name> -o yaml

# View current CPU and memory usage (requires Metrics Server)
kubectl top pod <pod-name> --containers
kubectl top node

# View capacity, allocatable, and requested resources on a node
kubectl describe node <node-name>

# View the latest events in the namespace
kubectl get events --sort-by=.metadata.creationTimestamp
```

Common indicators:

| Indicator | Possible Cause | Inspection Approach |
| --- | --- | --- |
| Pod `Pending`, event `Insufficient cpu` | Total CPU requests no longer fit available nodes | Check `kubectl describe pod`, `kubectl describe node`, reduce requests or add capacity |
| Pod `Pending`, `Insufficient memory` | Nodes lack enough allocatable memory for the request | Check memory requests, node allocatable, and running Pods |
| High CPU throttling, rising latency | CPU limit too low or workload needs optimization | Measure throttling, raise limit appropriately, and profile |
| Container `OOMKilled` | Exceeded memory limit or node OOM event | Check `lastState`, exit reason, memory usage, and logs before restart |
| Pod `Evicted` with disk pressure reason | Node lacks local disk space or Pod uses excessive ephemeral storage | Check logs, writable layer, `emptyDir`, node filesystem, and eviction events |
| Node `DiskPressure` | Images, logs, temporary files, or local volumes consume too much disk | Check image garbage collection, log rotation, temporary file cleanup, and capacity |
| `kubectl top` has no data | Metrics Server not installed or metrics not yet collected | Check metrics components and wait time after Pod startup |

`kubectl top` provides a snapshot of usage at query time, not historical or peak data. To choose reliable requests/limits, monitor metrics over time and across representative load periods.

## 11. Common Configuration Mistakes

- **Omitting requests:** the scheduler lacks a complete basis to account for demand; workloads may contend heavily for resources when nodes are busy.
- **Setting requests too low:** the scheduler may pack too many workloads onto a node; when load increases, CPU and memory contend.
- **Setting CPU limits too low:** processes get throttled, increasing latency even while the node still has free CPU.
- **Setting memory limits close to average usage:** applications easily OOM during bursts, cache growth, or large operations.
- **Using `400m` for memory:** that value equals 0.4 bytes, not 400Mi; use the proper suffix.
- **Ignoring ephemeral storage:** logs and temporary files can fill up the node, causing DiskPressure and eviction.
- **Using `emptyDir` for persistent data:** data is lost when the Pod is removed from the node; use a PVC or appropriate storage service.
- **Using `emptyDir.medium: Memory` without accounting for memory:** tmpfs consumes RAM and can push the container past its memory limit.
- **Setting `sizeLimit` without requests/limits:** a volume size limit does not replace ephemeral-storage or memory requests/limits.

## 12. Self-Check Questions

1. How do requests and limits differ during scheduling and at runtime?
2. Why does a CPU limit typically cause throttling whereas a memory limit can lead to an OOM kill?
3. How many cores does `250m` CPU equal? Why is `400m` not 400Mi of memory?
4. What types of data typically consume ephemeral storage on a node?
5. Does `emptyDir` survive a container restart or Pod deletion?
6. What resource type does `emptyDir.medium: Memory` consume?
7. Which resources determine QoS class? Does ephemeral storage determine QoS?
8. When a Pod is `Pending` with `Insufficient memory`, what information should you inspect?

Well-crafted resource declarations help the scheduler place workloads on appropriate nodes and help kubelet and the kernel control runtime usage. Requests should reflect realistic demand for scheduling; limits should protect the system while still allowing applications to handle expected load. For temporary storage, account for logs, writable layers, and `emptyDir`, and clearly separate temporary data from data requiring persistent storage.
