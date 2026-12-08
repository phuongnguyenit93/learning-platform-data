# Pod Requests, Limits, and Resource Placement on Alibaba Cloud ACK

> **Chapter:** Kubernetes Deployment and Operations  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Deploying Java/Spring Boot on Alibaba Cloud Container Service for Kubernetes (ACK), combining ECS node pools, VPC, ALB, RDS, OSS, RAM, monitoring, and cost control. This lesson focuses on declaring **CPU, memory, and ephemeral storage**, understanding scheduler Pod placement decisions, selecting suitable nodes, and resolving conflicts among performance, availability, and resource density.

## 1. The Problem: Pods Won't Run Even Though the Cluster Has Idle Machines

A team deploys a Spring Boot `order-service` to ACK. Each Pod specifies:

- `requests.cpu: 1500m` and `requests.memory: 3Gi`.
- `limits.cpu: 2` and `limits.memory: 4Gi`.
- Deployment requests 6 replicas.

In a multi-node cluster, the dashboard shows average CPU utilization of only 20%, yet several Pods remain `Pending` with events `Insufficient cpu` or `Insufficient memory`. The team tries raising the CPU limit to "give it more room to run," but that does not fix the issue.

Root cause: **the scheduler primarily relies on requested resources (*requests*) and available capacity (*allocatable*) per node**, not merely observed instantaneous CPU/RAM usage. Placement is also constrained by node selectors, affinity, taints, volumes, topology, and quotas.

Another Pod starts running but hits `OOMKilled` while processing a large image even though the host still has plenty of RAM: the container reached its **memory limit**. A third Pod runs slowly due to **CPU throttling** when hitting its CPU limit, even though it never restarts.

These three symptoms require three different diagnostic approaches.

**Learning outcomes:** After this lesson, you will be able to:

1. Distinguish `requests` and `limits` for CPU, memory, and ephemeral storage.
2. Explain how the scheduler computes Pod placement feasibility on a node, including app containers, init containers, and overhead.
3. Explain `Pending`, `OOMKilled`, `Evicted`, CPU throttling, and Pod QoS classes.
4. Size requests/limits for Spring Boot with JVM container awareness, heap/native memory, and thread pools.
5. Use node pools, node affinity, taints/tolerations, topology spread constraints, and PDBs to place workloads safely on ACK.
6. Connect HPA, Vertical Pod Autoscaler, Cluster Autoscaler, and enabled node scaling mechanisms.
7. Design labs, measure real metrics, perform preliminary capacity math, and control costs.

**Scope:** Standard Kubernetes principles illustrated in ACK. Add-ons, autoscaling components, resource accounting for newer features, managed node pools, instance types, quotas, and Kubernetes versions **depend on actual cluster configuration, Region, and ACK version**. Do not treat numbers in this lesson as default Alibaba Cloud limits; verify with `kubectl` and the official documentation for your cluster.

## 2. Foundational Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Node** | Machine capable of running Pods, typically ECS or ACK-managed compute | Node pool of ECS instances in a VPC |
| **Pod** | Unit scheduled by the scheduler, containing one or more containers | An `order-service` Pod with app and sidecar |
| **Resource request** | Resource amount used as a scheduling signal and for allocation mechanisms | `cpu: 500m`, `memory: 1Gi` |
| **Resource limit** | Upper bound on a container's resource usage enforced by runtime/kernel | `cpu: "1"`, `memory: 2Gi` |
| **Capacity** | Total resources reported by a node | 4 vCPU, 8 GiB RAM |
| **Allocatable** | Portion of node resources available for scheduling Pods after system reservations | May be less than 4 CPU / 8 GiB |
| **Actual usage** | Resources currently consumed by processes at measurement time | CPU 0.3 core, memory working set 650 MiB |
| **Node pressure** | Condition where a node lacks real resources such as memory, disk, or PIDs | `MemoryPressure`, `DiskPressure` |
| **QoS class** | Pod Quality of Service tier derived from CPU/memory requests and limits | `Guaranteed`, `Burstable`, `BestEffort` |

### 2.1. Requests Are Not Hard-Reserved Physical Slices

`requests.cpu: 500m` means the container asks for the equivalent of **0.5 CPU core** for scheduling; it does not mean the kernel "permanently locks half a CPU" and forbids using more. When the node has spare cycles, the container can use more CPU than requested unless capped by quotas/CPU limits or other scheduling mechanisms.

`requests.memory: 1Gi` is a signal for the scheduler and system capacity checks. It is **not a hard cap**: if the memory limit is `2Gi`, the container can consume above 1 GiB up to the limit depending on node state. Whether it gets OOM-killed or evicted depends on pressure sources, kernel/cgroups, QoS, and priority.

### 2.2. Limits Do Not Change Scheduler Requests

CPU limits govern how much CPU a container can consume under quota enforcement; memory limits define the threshold for enforcement when exceeded. **Raising a limit does not give a Pending Pod room to be scheduled**, unless defaulting/manifest changes also alter its request.

One subtle detail: when **a limit is set without a request**, Kubernetes admission/defaulting may automatically set the request equal to the limit if no other default applies. In that case, raising the limit can **indirectly raise the request** and make the Pod harder to schedule. Always inspect the **post-admission Pod spec**, not just the manifest stored in Git.

## 3. CPU and Memory Units

### 3.1. CPU: `m` Means Millicores

```yaml
resources:
  requests:
    cpu: "250m"    # 0.25 CPU
  limits:
    cpu: "1000m"   # 1 CPU
```

- `1000m = 1 CPU`.
- `500m = 0.5 CPU`.
- `250m = 0.25 CPU`.
- `cpu: "2"` means 2 CPUs.

CPU requests/limits are measured in logical processing units from Kubernetes' perspective. They do not guarantee a dedicated physical core or completely eliminate noisy neighbor effects, CPU topology effects, or runtime overhead.

### 3.2. Memory: `Mi` and `Gi`

```yaml
resources:
  requests:
    memory: "512Mi"
  limits:
    memory: "1Gi"
```

- `1Gi = 1024Mi`; `Mi` and `Gi` are binary units.
- Decimal suffixes `1G` and `1M` are not equal to `1Gi`/`1Mi`.
- Do not write `memory: 1m` when you mean 1 MiB: `m` in quantities means milli-units, vastly different from `Mi`.
- JVM heap is only part of container memory; total actual usage also includes metaspace, thread stacks, native/direct buffers, JIT, libc, agents, and filesystem page cache accounted under cgroup policies.

### 3.3. Ephemeral Storage

Kubernetes can track and limit `ephemeral-storage` for certain local storage managed by kubelet/runtime, typically container writable layers, logs, and disk-backed `emptyDir`. Not every storage type or PV is accounted for the same way.

```yaml
resources:
  requests:
    ephemeral-storage: "1Gi"
  limits:
    ephemeral-storage: "3Gi"
```

In ACK/ECS, pay attention to the node root disk, container runtime directories, logs, and `emptyDir` volumes. If a job writes large temporary files, increasing the memory limit will not fix `ephemeral-storage` exhaustion or `DiskPressure`.

**Node capability limit:** Measuring and enforcing local ephemeral storage depends on filesystem layout and kubelet configuration. Do not assume every mount or `emptyDir` is accurately accounted for on unsupported node layouts.

## 4. Scheduler Flow: Selecting a Node Before the Pod Runs

```mermaid
flowchart TD
    Spec["Deployment / Pod spec\nrequests + affinity + volumes"] --> Admit["API admission\nLimitRange, ResourceQuota, policy"]
    Admit --> Pending["Unassigned Pod"]
    Pending --> Filter["Scheduler filter\nresource/taint/affinity/topology/PV"]
    Filter --> Fits{"Any eligible node?"}
    Fits -->|No| Wait["Pending + Events\ne.g., Insufficient memory"]
    Fits -->|Yes| Score["Scheduler score\nrank eligible nodes"]
    Score --> Bind["Bind Pod to node"]
    Bind --> Kubelet["kubelet creates containers"]
    Kubelet --> Runtime["Container runtime + cgroups"]
    Runtime --> Ready["Startup/readiness/Service routing"]
```

Schedulers run multiple configurable plugins and strategies per cluster. This diagram shows the **general** flow, not an exhaustive list of algorithms or a guarantee of deterministic node selection.

### 4.1. Node Capacity vs. Node Allocatable

Consider an ECS instance with 4 vCPU and 8 GiB RAM. Some resources are reserved for the OS, kubelet, and system components. The node might advertise `allocatable` of only around **3.5 CPU and 7 GiB** in a hypothetical configuration.

```text
Node Capacity:
  cpu:        4
  memory:     8Gi

Node Allocatable (illustrative assumption):
  cpu:        3500m
  memory:     7Gi

Already placed Pods on node:
  sum(requests.cpu):     2600m
  sum(requests.memory):  5Gi

Remaining for scheduling (simplified):
  cpu:        3500m - 2600m = 900m
  memory:     7Gi - 5Gi = 2Gi
```

A Pod requesting `cpu: 1` and `memory: 1Gi` **cannot fit** on this node because its 1000m CPU request exceeds the 900m remaining, even if actual CPU usage is low. Never add up free CPU across multiple nodes to assume a large Pod will fit; a single Pod must satisfy constraints on **one eligible node** unless using higher-level workload distribution.

### 4.2. Preliminary Feasibility Check

For each candidate node, one resource condition can be expressed as:

```text
sum(effective Pod requests already scheduled on node)
+ effective requests of new Pod
<= Node Allocatable
```

In practice, extended resources (such as GPUs), `pods` capacity, ephemeral storage, init containers, Pod overhead, topology, volume affinity, taints, scheduling gates, and other plugins also apply. This resource check is **necessary**, not necessarily **sufficient**, for scheduling.

### 4.3. Do Not Rely on `kubectl top` Alone to Explain Pending Pods

`kubectl top nodes` reports observed usage from Metrics Server, not the scheduler's allocation ledger. When a Pod is Pending:

```bash
kubectl get pods -n shop -o wide
kubectl describe pod <pending-pod-name> -n shop

# Inspect node Capacity, Allocatable, allocated requests, and Events
kubectl describe node <node-name>
```

Read `Events` on the Pod and `Allocated resources` on the node. If Metrics Server is unavailable, `kubectl top` may fail; that does not mean nodes have no resources.

## 5. Computing a Pod's Effective Resource Request

A Pod may contain multiple app containers, init containers, and RuntimeClass overhead. The scheduler does not look solely at the first Java container's requests.

### 5.1. Multiple Concurrent App Containers

Suppose a Pod contains:

| Container | CPU Request | Memory Request |
| --- | ---: | ---: |
| Spring Boot | 500m | 768Mi |
| Log/telemetry sidecar | 100m | 128Mi |
| **Total app containers** | **600m** | **896Mi** |

For concurrent app containers, requests are generally **summed** at the Pod level. If a team forgets sidecar resources, expected replica counts will not match real capacity.

### 5.2. Traditional Init Containers

Traditional init containers run before app containers, typically sequentially. In the basic model, the effective request for each resource is the greater of:

- Sum of all app container requests.
- Maximum request among traditional init containers.

Example:

```text
Sum of app requests:  cpu 600m, memory 896Mi
Init A requests:      cpu 200m, memory 256Mi
Init B requests:      cpu 900m, memory 1Gi

Basic effective request:
  cpu    = max(600m, 900m) = 900m
  memory = max(896Mi, 1Gi) = 1Gi
```

If **native sidecar containers** (restartable init containers) or RuntimeClass Pod overhead are used, effective request calculation must account for overlapping phases and corresponding Kubernetes rules. Do not blindly apply the simple `max` formula to every init/sidecar type across all Kubernetes versions. Inspect the **post-admission and scheduler-evaluated Pod spec** on your ACK version.

### 5.3. Pod Overhead and Runtimes

When a RuntimeClass defines `overhead`, that resource overhead is added to the Pod's effective request. This matters especially for sandboxed runtimes and when calculating Pod density per node. If a Pod requests 600m/896Mi and has non-zero overhead, the scheduler does not treat it as consuming only 600m/896Mi.

### 5.4. Namespace Limits/Quotas Do Not Replace Request Calculation

`ResourceQuota` and `LimitRange` are namespace-level admission mechanisms. They can inject defaults, enforce min/max bounds, or reject Pods **before the scheduler** ever looks for a node. When Pods fail to be created due to quota, investigate `ReplicaSet`/`Deployment` events and API admission—do not look only for Pending Pods, because the Pods may never have been created.

## 6. CPU Requests and CPU Limits: Different Performance Characteristics

### 6.1. CPU Request and CPU Shares

CPU request guides scheduling and sets CPU share weights during contention via cgroup/runtime mechanisms. When a node has spare CPU, a container can burst above its request unless restricted by a CPU limit or other constraints.

A Java container with `requests.cpu: 500m` and `limits.cpu: 1` can use close to 1 CPU under heavy load; however, if it tries to consume 1.5 CPU continuously, CPU quota enforcement can throttle it.

### 6.2. CPU Limit and Throttling

Kubernetes typically enforces CPU limits using CPU CFS bandwidth quotas or equivalent cgroup controls. Once a container consumes its quota within a period, its threads must wait until the next period even if the node has idle CPU.

Symptoms:

- Sudden spikes in API p95/p99 latency as traffic increases.
- Requests waiting in executors or thread pools even when node CPU is not saturated.
- JVM garbage collection, JIT, or worker threads competing for quota.
- Observed CPU usage hovering near the limit while throttling metrics climb.

**Not every application needs the same CPU limit policy.** Some systems set CPU requests for scheduler capacity management while omitting CPU limits to permit bursting, though that requires controlling noisy neighbors, namespace policies, quotas, and observability. Never remove CPU limits across the board without evaluating node resilience, SLAs, and governance rules.

### 6.3. CPU Sizing Example

A Spring Boot service handles 100 requests/second, consuming roughly 300m CPU/Pod steady-state and 700m CPU/Pod at peak. An initial configuration **for testing only**:

```yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "1000m"
```

Questions to evaluate:

- Does `500m` accurately reflect guaranteed scheduling needs?
- Does `1000m` cause throttling during peak bursts?
- Should you scale replicas/HPA instead of increasing CPU per Pod?
- Do node types and costs fit the replica count and availability zones?

Do not size based on average CPU alone; inspect p95/p99 utilization, burst concurrency, and latency SLOs.

## 7. Memory Requests/Limits: Unlike CPU

Exceeding a CPU limit typically causes throttling; exceeding a memory limit can trigger a kernel/cgroup **OOM kill**, restarting the container per `restartPolicy`. In Kubernetes, the Pod may show `OOMKilled`, a corresponding exit code, and an increasing restart count.

### 7.1. When Does OOMKilled Occur?

Consider a Java process with:

```text
JVM heap peak:           650Mi
Metaspace, JIT, native:  160Mi
Direct buffers:          220Mi
Thread stacks/other:      90Mi
--------------------------------
Approximate total:      1120Mi
Container memory limit: 1024Mi
```

Even with `-Xmx` at only 650Mi, the process can exceed a 1Gi container limit due to native allocations and other regions. This breakdown is illustrative, not exact kernel/kubelet cgroup memory accounting for every container.

### 7.2. Memory Requests and Eviction

If a node experiences `MemoryPressure` because actual memory usage of Pods and the system exceeds capacity, kubelet can **evict** Pods based on usage above request, priority, pressure levels, and other criteria. Pod QoS influences eviction order, but no QoS class guarantees "immortality."

Setting memory requests too low lets the scheduler overpack nodes and increases node pressure risk; setting them too high leaves Pods Pending and lowers utilization. Setting memory limits too low causes OOM kills, while setting them too high or omitting them creates node-level risk when multiple Pods grow simultaneously.

### 7.3. Do Not Use Memory Limits to "Fix" Memory Leaks

If heap or native memory grows continuously due to a leak or unbounded queue, raising the limit only delays the crash and exposes the node to heavier pressure. Profile heap, GC, thread counts, direct buffers, off-heap memory, and file cache; fix the application or adjust resources based on evidence.

## 8. Java/Spring Boot Container Awareness and Heap Sizing

Modern JVMs detect many container/cgroup limits on supported versions, though exact behavior depends on **JDK vendor/version, cgroup v1/v2, and runtime flags**.

A Pod with a `1536Mi` memory limit should not allocate all `1536Mi` to the JVM heap. Spring Boot also needs memory for:

- Metaspace, code cache/JIT.
- Native memory, direct NIO buffers.
- Stacks for HTTP threads, async executors, and client pools.
- Instrumentation/observability agents.
- TLS, compression, internal caches, and memory-mapped files.
- Additional memory counted under kernel/cgroup accounting.

Example `JAVA_TOOL_OPTIONS`:

```yaml
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-XX:MaxRAMPercentage=65.0 -XX:InitialRAMPercentage=20.0"
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "1"
    memory: "1536Mi"
```

With a 1536Mi limit and `MaxRAMPercentage=65.0`, theoretical max heap is roughly 998Mi assuming the JVM detects the container limit as expected. The remaining headroom is **not guaranteed sufficient** for native memory: test under peak load and measure container working set/RSS alongside JVM metrics.

### 8.1. Inspecting the Live JVM Inside a Container

```bash
# Exec into a lab Pod (replace with actual Pod/container names)
kubectl exec -n shop <pod-name> -c app -- java -version

# When the image includes the java binary and supports this flag:
kubectl exec -n shop <pod-name> -c app -- \
  java -XX:+PrintFlagsFinal -version
```

You can inspect `MaxHeapSize` and container/JVM flags per JDK, though never assume production images include a shell or full diagnostic tools. Prefer JFR, Micrometer/Actuator, JMX, or safely designed monitoring agents; never attach privileged debuggers to production Pods just to inspect heap.

### 8.2. Threads and CPU Quotas

If code sizes thread pools using `Runtime.getRuntime().availableProcessors()`, the reported processor count can be affected by CPU quotas, cpusets, and JDK version. Test with your real configuration. For Spring Boot:

- Explicitly bound HTTP worker pools and queues.
- Size JDBC connection pools (e.g., HikariCP) based on workload and RDS capacity.
- Avoid spawning hundreds of threads just because an ECS node has many vCPUs when the Pod has a small CPU limit.
- Set timeouts and circuit breakers for downstream calls, especially OSS/RDS.
- Monitor GC pauses and CPU throttling alongside latency.

### 8.3. OOMKilled vs. Java OutOfMemoryError

| Symptom | Common Source | Evidence |
| --- | --- | --- |
| `java.lang.OutOfMemoryError: Java heap space` | Insufficient JVM heap or leak | Java exception, heap metrics, possibly heap dump |
| `OOMKilled` / exit 137 | Container killed by kernel/cgroup for memory or similar kill needing verification | `kubectl describe pod`, terminated reason, node events |
| `Evicted` due to memory pressure | Kubelet evicted Pod under node pressure | Pod status/events, node conditions |
| High CPU / rising latency | CPU-bound work, locks, GC, or throttling | App traces + CPU/throttling metrics |
| `CrashLoopBackOff` | Backoff after repeated restarts; caused by app config, OOM, or probe failures | `kubectl logs --previous`, `describe` |

Exit code 137 alone does not prove OOM in every case; check `reason` and events. Overly aggressive readiness/liveness/startup probes can also restart a Pod via liveness failure before it ever reaches its memory limit.

## 9. QoS: Guaranteed, Burstable, and BestEffort

Kubernetes assigns each Pod a QoS class based on the CPU and memory requests/limits of its containers per system rules.

| QoS | Typical Condition | Operational Meaning |
| --- | --- | --- |
| **Guaranteed** | Every required container specifies both CPU and memory requests/limits, with request equal to limit | Higher priority in certain OOM/eviction decisions, though not immortal |
| **Burstable** | At least one CPU/memory request or limit is set, without meeting `Guaranteed` | Has baseline requests and room to burst per config |
| **BestEffort** | No container specifies any CPU/memory request or limit | Highest risk of eviction/OOM under node resource contention |

Nuances exist for init/native sidecars and Pod-level resources depending on version; check the actual class with:

```bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{.status.qosClass}{"\n"}'
```

### 9.1. Guaranteed Example

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "500m"
    memory: "1Gi"
```

If **all** containers follow this pattern, the Pod can achieve `Guaranteed`. The trade-off is that setting CPU limit equal to request removes CPU burst headroom; QoS alone should not force strict CPU limits.

### 9.2. Burstable Example

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

This is a common choice for APIs with variable load. However, memory requests must still reflect realistic usage so nodes are not overpacked.

### 9.3. QoS Does Not Replace PriorityClass

`PriorityClass` governs scheduling, preemption, and some pressure-handling decisions; QoS is derived from resource requests/limits. Do not mistake a `Guaranteed` Pod for having the authority to preempt other Pods. In production, assign high priority only with clear justification, because preemption can disrupt other services.

## 10. Sample Deployment YAML for Spring Boot on ACK

This is a **reference** manifest; adjust the image registry, security context, Actuator paths, replica count, probes, ResourceQuota, and node environment before production use.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: shop
spec:
  replicas: 3
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
        component: api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: registry.example.com/shop/order-service:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
              name: http
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=65.0"
            - name: SPRING_PROFILES_ACTIVE
              value: "prod"
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
              ephemeral-storage: "512Mi"
            limits:
              cpu: "1"
              memory: "1536Mi"
              ephemeral-storage: "2Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            failureThreshold: 30
            periodSeconds: 5
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

**Important conditions:**

- The `shop` namespace must exist.
- Image `registry.example.com/...` is a placeholder; in ACK, use ACR or an approved registry plus credentials if private.
- Spring Boot must include Actuator and `management.endpoint.health.probes.enabled=true` (or version-appropriate equivalent).
- The app must actually listen on port 8080; if using a separate management port, update probes accordingly.
- `startupProbe` reduces the risk of liveness killing a slow-starting JVM, though it will not cure actual startup bugs.
- `maxSurge: 1` requires cluster headroom for **one extra Pod** during rollouts; otherwise the rollout may stall.
- `maxUnavailable: 0` prioritizes keeping existing replicas during a rolling update, though it does not guarantee absolute availability during node failures or app errors.
- The `requests` and `limits` shown are **exercise values**, not universal recommendations for every service.
- Review production security policies, service account/RAM workload identity, and secret delivery separately; never put RDS passwords in manifests.

### 10.1. Spring Boot Properties for Graceful Shutdown and Probes

```properties
server.port=8080
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=45s
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
```

Graceful shutdown complements resource placement: during scale-in or node drain, the Pod receives `SIGTERM`, readiness stops incoming traffic, and the application finishes in-flight requests/jobs appropriately. `terminationGracePeriodSeconds` must cover all shutdown steps, including `preStop` if configured. It **does not** reduce memory or CPU requests.

## 11. LimitRange and ResourceQuota in a Namespace

A platform team managing `dev`, `staging`, and `prod` namespaces can enforce admission rules so workloads do not omit resources or let one team monopolize the cluster.

### 11.1. LimitRange

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: defaults-and-bounds
  namespace: shop
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "256Mi"
      default:
        cpu: "500m"
        memory: "512Mi"
      min:
        cpu: "50m"
        memory: "64Mi"
      max:
        cpu: "4"
        memory: "8Gi"
```

This example sets defaults and bounds **per container**. A Pod omitting `resources` can receive defaults during admission; inspect the actual Pod spec. In production, too-low defaults cause OOMs while too-high defaults cause Pending Pods. Do not assume LimitRange fixes poorly sized manifests without profiling.

### 11.2. ResourceQuota

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: shop-compute-budget
  namespace: shop
spec:
  hard:
    requests.cpu: "12"
    requests.memory: "24Gi"
    limits.cpu: "24"
    limits.memory: "48Gi"
    pods: "40"
```

Quota caps **total requested/limited resources** in the namespace, not your real Alibaba Cloud bill or instantaneous CPU usage. A Deployment attempting to add replicas can be blocked by quota even when nodes have spare capacity. During a `maxSurge: 1` rollout, the quota must accommodate the surge Pod.

### 11.3. Distinguishing the Limit Layers

| Symptom | Check First |
| --- | --- |
| Deployment reports unable to create Pods | Events: quota/LimitRange/admission |
| Pod created but Pending | Scheduling events, node allocatable, affinity/taints/PV |
| Pod Running but app slow | CPU throttling, JVM, network/RDS |
| Pod OOMKilled | Memory limit / heap / native usage |
| Pod Evicted | Node pressure, local ephemeral storage, memory |
| Pod restarted by health probe | Probe path/timing/startup dependencies |
| Replicas increased but nodes did not | Cluster Autoscaler/scaler config, node pool capacity/quota |

## 12. Placing Pods by Node Pool and Compute Type on ACK

ACK supports **node pools** (typically associated with ECS instance types, Zones, images, OS, and capacity settings). A memory-intensive Java service may fit a memory-optimized pool, while a CPU-heavy batch worker fits a compute-optimized pool.

However, Pods **do not automatically land on the right pool simply because it exists**. Compatible labels/selectors, affinity, taints/tolerations, and scheduler constraints must be configured.

### 12.1. Node Labels and `nodeSelector`

Suppose the platform team applies an approved label `workload-tier=java-api` to target nodes:

```yaml
spec:
  template:
    spec:
      nodeSelector:
        workload-tier: java-api
```

This **filters nodes**; it does not add capacity if the pool is full. Do not rely on self-applied Pod labels to enforce tenant security boundaries; isolation requires NodeRestriction/admission, RBAC, and organizational policies.

### 12.2. Node Affinity

Node affinity supports richer expressions:

```yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: workload-tier
              operator: In
              values: ["java-api"]
```

`preferred...` is only a **preference**; the scheduler may pick another node if needed. To strictly exclude other pools, use `requiredDuringSchedulingIgnoredDuringExecution` or `nodeSelector`, keeping in mind hard constraints can leave Pods Pending when the pool runs out of room.

### 12.3. Taints and Tolerations

Node has a taint:

```text
dedicated=java-api:NoSchedule
```

A Pod must have a matching toleration to be scheduled on that node:

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: java-api
    effect: NoSchedule
```

**A toleration is not a nodeSelector.** It merely allows the Pod to tolerate the taint; the Pod can still be scheduled onto untainted nodes unless restricted by a selector/affinity. Dedicating a node pool to Java APIs typically requires **both** a taint protecting the pool and a selector/affinity steering the workload.

### 12.4. Caution with Zone and Instance-Type Labels

Do not hardcode a specific instance type into general labs or manifests if a Region/Zone does not offer it. In real deployments, inspect standard Kubernetes node labels and ACK/node-pool labels. Use stable platform-managed labels; manual edits on an Auto Scaling node can be lost when the node is replaced.

## 13. Topology Spread and Multi-Zone Availability

Sufficient CPU/RAM is not enough if all Pods land on a single node or Zone. One infrastructure failure could take down the entire API.

### 13.1. Spreading Replicas Across Hostnames

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: order-service
```

With `ScheduleAnyway`, the scheduler prefers balance while allowing skew when necessary. Switching to `DoNotSchedule` enforces stricter distribution, but Pods may remain Pending if nodes/Zones lack slots. Choose based on HA targets and actual capacity.

### 13.2. Multi-Zone Spread

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: order-service
```

This requires candidate nodes to carry the Zone label. On ACK, confirm node pools exist in the desired Zones, ALB/backends/networking are reachable, and RDS/OSS support operational requirements. Declaring topology spread alone does not make ACK spin up a node in a Zone that has no capacity.

### 13.3. Anti-Affinity and PDB

Pod anti-affinity can prevent two replicas from sharing a node. `PodDisruptionBudget (PDB)` helps constrain **voluntary disruptions** via the Eviction API, such as during node drains or maintenance.

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-service-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: order-service
```

With 3 replicas, a PDB of `minAvailable: 2` seeks to keep at least 2 Pods available during compliant voluntary evictions. **PDB does not protect against node crashes, OOM kills, or involuntary disruptions outside the Eviction API.** If the third Pod is Pending due to insufficient resources, the PDB may block maintenance/drains—plan for this behavior.

## 14. Requests/Limits and Autoscaling

Different autoscaling layers solve different problems:

```mermaid
flowchart TD
    Load["Traffic/queue load"] --> HPA["HPA: adjusts replicas"]
    Metrics["CPU or custom metrics"] --> HPA
    HPA --> Pods["New replica Pods"]
    Pods --> Fit{"Nodes have enough allocatable?"}
    Fit -->|Yes| Scheduled["Pod Scheduled"]
    Fit -->|No| Pending["Unschedulable Pods"]
    Pending --> NodeScaler["Cluster/node autoscaler\nif installed and configured"]
    NodeScaler --> ECS["Provision ECS/node capacity"]
    ECS --> Fit
    VPA["VPA/recommendations if installed"] --> Requests["Adjust/suggest requests"]
    Requests --> Pods
```

This is a conceptual flow. ACK offers various node autoscaling mechanisms depending on cluster type, add-ons, and configuration. Do not assume HPA, VPA, or Cluster Autoscaler are always preinstalled or operate identically.

### 14.1. HPA CPU Utilization Uses CPU Request as the Denominator

An HPA configured with `averageUtilization` for CPU typically computes the ratio of container CPU usage to container CPU request per the HPA algorithm.

Example:

- App requests `500m` CPU.
- App actually uses `350m` CPU.
- Observed CPU utilization is roughly `350/500 = 70%`.

If requests are set too low, HPA sees inflated utilization even at low load. If requests are set too high, the same usage yields low utilization and HPA may fail to scale out when needed.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-service-hpa
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-service
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

HPA requires a working metrics pipeline, typically Metrics Server for CPU metrics; omitting CPU requests on relevant containers makes utilization undefined and causes HPA errors. Inspect `kubectl describe hpa`, metrics, and handling of new/unready Pods rather than treating the simplified ratio as the complete HPA algorithm.

### 14.2. VPA (Vertical Pod Autoscaler)

VPA can recommend or automatically adjust requests depending on deployment mode. Some update modes require recreating Pods; in-place resource resizing depends on Kubernetes version, feature gates, and controller support. Never casually enable VPA auto-update alongside CPU-based HPA when both react to CPU usage; evaluate control-loop conflicts first.

For Java, VPA memory recommendations reflect observed working sets, but you must still evaluate OOM risk, heap ratio, native memory, and high-water marks. Do not assume VPA knows your SLA or RDS connection budget.

### 14.3. Node Autoscaler and "Real Room" on ECS

Pending Pods caused by requests exceeding node allocatable can trigger node autoscaling if configured to watch unschedulable Pods and matching node pools exist. However, the autoscaler may fail to provision nodes when:

- Zone ECS quota or stock is exhausted.
- The node pool has reached its max size.
- Label/taint/instance-type constraints match no pool.
- A single Pod requests more than any allowed node type provides.
- RAM permissions, vSwitches, subnet IPs, or other infrastructure prerequisites are missing.
- The Pod is unschedulable for a reason adding nodes cannot fix (such as a PVC topology conflict).

Raising HPA `maxReplicas` will not help if there is no underlying capacity or compatible node pool configuration.

## 15. Calculating Pod Density and Cost on ECS Node Pools

Preliminary math: node allocatable is 3.5 CPU and 7 GiB RAM. Each `order-service` Pod has a 500m/1Gi app request and a 100m/128Mi sidecar request, with no larger init container or significant overhead.

```text
Effective request per Pod:
  cpu    = 500m + 100m = 600m
  memory = 1024Mi + 128Mi = 1152Mi

Assumed Node Allocatable:
  cpu    = 3500m
  memory = 7168Mi

Pods limited by CPU alone:    floor(3500 / 600) = 5
Pods limited by memory alone: floor(7168 / 1152) = 6

Tighter constraint: min(5, 6) = 5 Pods/node
```

**This excludes** DaemonSets, other Pods, init sidecars, Pod overhead, ephemeral storage, `pods` capacity, OS overhead, placement constraints, Zones, PDBs, rollout surge, and headroom. In production, significant DaemonSets running on the node consume scheduled Pod requests and must be subtracted accordingly.

### 15.1. Cost Is More Than Just One ECS Price

```text
Approximate operational cost =
    node count × ECS price by instance type/lifecycle
  + system/data disks and snapshots
  + ALB / NAT / EIP / network traffic
  + logging/metrics/ACR/image storage
  + downstream RDS/OSS services and add-ons
```

ECS instance families have different CPU-to-RAM ratios; a memory-heavy workload on compute-optimized nodes leaves CPU idle while remaining RAM-bound. Optimize **combined CPU and memory packing density**, not just cheapest cost per vCPU.

### 15.2. Headroom for Rolling Updates and Node Failures

If production needs 6 replicas and the node pool fits exactly 6 Pods by requests, a `maxSurge: 1` rolling update requires extra capacity. If a node fails in a completely full cluster, Pods from that node cannot be immediately rescheduled.

Budget headroom for:

- Rolling updates and rollbacks.
- Loss of a node or Zone per SLA.
- HPA scale-out before new nodes become ready.
- System DaemonSets and monitoring.
- Sudden memory spikes and local disk pressure.
- Capacity shifts when changing instance types or upgrading JDKs.

## 16. Monitoring Requests, Limits, Usage, and Throttling at the Right Layer

| Layer | Metric/Evidence | Interpretation |
| --- | --- | --- |
| Node | `capacity`, `allocatable`, allocated requests | Does the node still have scheduling room? |
| Pod events | `FailedScheduling`, `Insufficient cpu/memory` | Why is the Pod Pending? |
| Container CPU | Usage cores, throttled periods/seconds | Is CPU quota increasing latency? |
| Container memory | Working set, RSS, max usage, OOM events | Is memory dangerously close to the limit? |
| Node pressure | `MemoryPressure`, `DiskPressure`, `PIDPressure` | Is the node running out of physical resources? |
| Pod lifecycle | Restarts, `OOMKilled`, `Evicted`, probe failures | Why did the container stop? |
| JVM | Heap/non-heap, GC pauses, thread count, direct buffers | Adjust heap, threads, fix leaks, or resize resources? |
| Application | HTTP p95/p99, request rate, error rate | Did resource changes improve the SLO? |
| Autoscaling | HPA desired/current, node autoscaler events | Are control loops reacting properly? |
| Cost | Node-hours, disks, network, logs | Is over-allocation driving unnecessary spend? |

In ACK, you can integrate **CloudMonitor**, **Managed Service for Prometheus**, or other observability tools depending on your plan and add-ons. Never assume all Prometheus metrics are collected out of the box; verify scrape configs, permissions, retention, and monitoring bills.

### 16.1. Inspection Commands

```bash
# Current resources and status
kubectl get deploy,pods -n shop -o wide
kubectl describe deploy order-service -n shop
kubectl get pod <pod-name> -n shop -o yaml

# Scheduling and node allocatable
kubectl describe pod <pod-name> -n shop
kubectl get nodes -o wide
kubectl describe node <node-name>

# Usage if Metrics Server is available
kubectl top pods -n shop --containers
kubectl top nodes

# HPA (if deployed)
kubectl get hpa -n shop
kubectl describe hpa order-service-hpa -n shop

# Logs, including previous run if the container restarted
kubectl logs -n shop <pod-name> -c app --tail=100
kubectl logs -n shop <pod-name> -c app --previous --tail=100
```

Never use `kubectl edit` to modify production directly without GitOps/IaC tracking. Verify `kubectl` context and namespace before making any change to avoid editing the wrong cluster.

## 17. Common Errors and Diagnostic Workflows

### 17.1. Pod Pending: `FailedScheduling`

**Symptom:** `kubectl describe pod` reports `0/X nodes are available: Insufficient memory`.

Check:

1. Actual effective Pod requests post-admission, including sidecars, init containers, and overhead.
2. Node `allocatable` and total requests of already-scheduled Pods.
3. Whether any nodes match node selector/affinity/taints/topology/PVs.
4. Node pool min/max, ECS quotas, subnet IPs, and Zone capacity.
5. Whether namespace quota rejected Pods prior to scheduling.
6. Whether a single Pod requests more than the largest node's capacity.

**Do not raise limits to fix this**, and do not drop requests unrealistically low just to force scheduling when real memory is insufficient.

### 17.2. `OOMKilled` or `CrashLoopBackOff`

**Symptom:** Container restarts with reason `OOMKilled`.

Check:

- Memory limit and peak memory usage.
- JVM `-Xmx` / `MaxRAMPercentage`; native memory and direct buffers.
- Thread pools, caches, file upload buffering, and memory leaks.
- Probe/lifecycle events and node pressure.
- Whether any sidecar container was also OOM-killed.

Remediation may involve raising the limit **alongside adjusting the request and node capacity**, or fixing the app to lower peak memory. Raising limits while keeping requests too low increases memory overcommit and node eviction risk.

### 17.3. CPU Throttling and Slow APIs

**Symptom:** Pod Running, CPU usage pinned near limit, p95 rising while overall node CPU is not full.

Check throttling metrics, Java GC/JIT, thread pools, CPU-bound work, and downstream latency. You can increase the CPU limit, adjust requests, add replicas, or consider removing CPU limits if platform policies permit. Do not blame CPU for all latency: RDS, OSS, or networking may be the real bottleneck.

### 17.4. Evicted Due to Ephemeral Storage

**Symptom:** Pod evicted with `ephemeral-storage` or `DiskPressure` messages.

Check the container writable layer, container logs, `emptyDir` disk usage, image/runtime cleanup, and the node root disk. Set appropriate ephemeral requests/limits, bound log volume, move persistent data to PVs/OSS, and expand node disks via proper procedures. Never treat `emptyDir` as durable storage for business data.

### 17.5. Deployment Fails to Create Pods Due to Quota

If ReplicaSet events show `exceeded quota` or LimitRange errors, fix the namespace quota/policy or sizing through proper channels—do not scale up the node pool. Idle nodes will not bypass admission quotas.

### 17.6. New Node Appears Yet Pod Remains Pending

Inspect the new node's labels/taints, Zone, `allocatable`, CNI/IPs, storage topology, and `FailedScheduling` events. If the new node belongs to an ineligible pool, the scheduler will not place the Pod there even though it is idle.

### 17.7. Decision Tree

```mermaid
flowchart TD
    A["Pod/app has an issue"] --> B{"Was the Pod created?"}
    B -->|No| Quota["Admission/Quota/LimitRange"]
    B -->|Yes| C{"Is Pod Pending?"}
    C -->|Yes| Schedule["Describe events\nrequests/taints/affinity/PV"]
    C -->|No| D{"Restart/OOM/Evicted?"}
    D -->|Yes| Runtime["Container status + events\nmemory/ephemeral/probes"]
    D -->|No| E{"High latency?"}
    E -->|Yes| Metrics["CPU throttling/JVM/downstream"]
    E -->|No| Ready["Check probes/Service/ALB"]
    Schedule --> Node["Node allocatable / ACK scaling"]
    Runtime --> Fix["Fix resources or application"]
    Metrics --> Fix
```

## 18. Practice Lab: Measuring, Tuning, and Verifying in ACK

**Objective:** Understand how requests and limits differ, why Pods go Pending, how to diagnose OOM/throttling, and how to verify placement. Run labs only in **authorized namespaces and clusters** with budget caps. Never induce resource pressure, OOMs, or node drains in production.

### 18.1. Preparation

- An Alibaba Cloud ACK cluster with a valid `kubectl` context and a dedicated `shop` lab namespace.
- A node pool with clear min/max bounds; verify quotas, Region, Zone, and ECS/node costs.
- A controlled Java/Spring Boot demo image with Actuator or test application.
- Metrics Server/Prometheus if measuring usage and throttling.
- Least-privilege Role/RBAC; learners do not need `cluster-admin` unless required.

Record the baseline:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get resourcequota,limitrange -n shop
kubectl get pods -A -o wide
```

### 18.2. Create a Deployment with Explicit Resources

Use the YAML from Section 10 after updating image, namespace, and readiness. Apply via your lab's GitOps/IaC workflow or command:

```bash
kubectl apply -f order-service-deployment.yaml
kubectl rollout status deployment/order-service -n shop
kubectl get pods -n shop -o wide
kubectl describe deployment order-service -n shop
```

Inspect the post-admission Pod YAML to confirm requests/limits match expectations; if LimitRange injected defaults, note any differences from the source manifest.

### 18.3. Test Scheduling with Oversized Requests

In the lab namespace, create an isolated Pod requesting more than any node's allocatable capacity (never do this in production):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: request-too-large-lab
  namespace: shop
spec:
  containers:
    - name: idle
      image: registry.example.com/lab/pause:1.0
      resources:
        requests:
          cpu: "100"
          memory: "200Gi"
        limits:
          cpu: "100"
          memory: "200Gi"
```

**Important:** This manifest is intentionally unschedulable to observe the scheduler, though it may be immediately rejected by ResourceQuota/LimitRange or prompt a node autoscaler to attempt scaling up. Use only when the platform team has capped autoscaling/budgets and approved it; substitute smaller controlled values if needed. `registry.example.com` is a placeholder.

Expected: rejected by admission or Pod Pending/Unschedulable depending on policies. Inspect `kubectl describe pod request-too-large-lab -n shop`, then delete the lab Pod so the autoscaler does not keep reacting.

### 18.4. Test CPU Load and Throttling

Using a CPU-bound test app with bounded QPS and duration, ramp load gradually. Record CPU usage, throttling metrics (if collected), p95/p99 latency, replica count, JVM GC, and API errors. Compare results while adjusting `limits.cpu` within approved bounds.

Never run unbounded infinite loops, prolonged benchmarks, or stress tests on nodes shared with production.

### 18.5. Test Memory Sizing Without Breaking the Node

Prefer analyzing existing memory profiles and running bounded test workloads to observe JVM heap/native headroom; if testing OOM, do so only in an isolated lab namespace/node with stop conditions and budget alerts. You do not have to trigger an actual OOM to understand how `OOMKilled` works.

### 18.6. Multi-Node/Zone Placement

Add a `ScheduleAnyway` topology spread constraint. Observe Pod placement with `kubectl get pods -o wide`, node labels, and node pool distribution. If switching to `DoNotSchedule`, verify the node pool has enough nodes/Zones; record any Pending Pods when constraints cannot be satisfied.

### 18.7. Test HPA

Use the HPA from Section 14 on the lab deployment if metrics are available. Generate controlled load, observe replicas scale above 3, then stop load and observe scale-in. If Pods become Pending due to node shortage, check node autoscaler provisioning times and scheduling status. Never blame HPA when the real bottleneck is node capacity or admission quota.

### 18.8. Acceptance Matrix

| Check | Expected Outcome |
| --- | --- |
| Requests/limits shown on Pod | Post-admission spec matches design |
| 500m CPU request | Interpreted as 0.5 CPU core |
| CPU limit reached | Evidence of throttling/latency measured, no automatic restart by default |
| Memory exceeds limit | Distinguish `OOMKilled` from Java heap OOME and probe restarts |
| Pod Pending | Events clarify whether CPU/RAM or placement constraints blocked it |
| With sidecar and init container | Effective requests computed accurately |
| Node allocatable | Distinguished from total capacity and actual usage |
| LimitRange/Quota | Admission errors distinguished from scheduling errors |
| Node selector/taint | Pods only land on eligible nodes with placement evidence |
| Topology spread | Distributed when feasible; Pending cases explained |
| HPA CPU | Evaluated against requests, not limits |
| Node autoscaling | Reasons why nodes were or were not provisioned documented |
| Java heap/native | Sized with headroom; limit not set equal to max heap |
| Cost | Node/replica/disk/traffic counts and total impact documented |
| Cleanup | Unused lab resources deleted to prevent ongoing charges |

## 19. Principles for Choosing Requests/Limits Based on SLOs and Measurements

A viable production workflow:

1. **Measure the application:** Capture p50/p95/p99 CPU usage, RSS/working set, heap, GC, latency, throughput, peak memory, and requests per Pod under realistic load.
2. **Account for all components:** Include app, sidecars, init containers, and ephemeral files/logs; never ignore overhead.
3. **Set memory requests:** Reflect realistic need and headroom to prevent excessive node overcommit.
4. **Set memory limits:** Leave room for peak heap/native/agents and monitor OOMs; avoid sizing disproportionately large relative to the node.
5. **Set CPU requests:** Reflect guaranteed scheduling needs; if using CPU-based HPA, keep the denominator behavior in mind.
6. **Set CPU limits or omit intentionally:** Base this on throttling behavior, noisy-neighbor risks, and platform policy.
7. **Size node pool capacity:** Use allocatable, DaemonSets, topology/Zones, rollout headroom, and autoscaling limits.
8. **Coordinate HPA/VPA/node autoscaling:** Prevent conflicting control loops and unscalable constraints.
9. **Test rolling updates and node drains:** Verify PDBs, readiness, and zero lost work.
10. **Track costs:** Monitor node-hours, replica counts, resource fragmentation, and ecosystem fees rather than blindly chasing maximum utilization.
11. **Review periodically:** Whenever JDK/Spring Boot versions, traffic mix, container images, or sidecars change, old measurements may no longer hold.

### 19.1. There Is No Universal "Request = 50% of Limit" Ratio

A bursty API, a CPU-bound worker, and a memory-heavy batch job require different profiles. Numbers like `requests.memory: 1Gi` and `limits.memory: 1536Mi` are meaningful only after measurement. Low memory requests are dangerous when workloads run near their limits; low CPU limits hurt Java services that need bursts to protect tail latency.

### 19.2. When Should You Separate Node Pools?

Consider separating pools when:

- Latency-sensitive multi-Zone APIs coexist with delay-tolerant batch workers.
- Apps are heavily memory-optimized vs. CPU-optimized.
- Workloads require GPUs or extended resources.
- Security isolation, taints/labels, or dedicated operations are required.
- Instance types or billing models differ significantly.

The trade-off is managing more pools and potential idle nodes if each pool is too small; monitor resource fragmentation and actual capacity.

## 20. Production Checklist: Requests, Limits, and Placement

- [ ] Every container has appropriate resource settings; LimitRange defaults are reviewed.
- [ ] Requests reflect real measurements, not artificially tiny values just to fit on nodes.
- [ ] Memory limits cover JVM heap + native/off-heap/threads/agents.
- [ ] CPU throttling is monitored before choosing tight CPU limits.
- [ ] Ephemeral storage, logs, and `emptyDir` have budgets, retention, and node disk monitoring.
- [ ] Node allocatable, DaemonSets, and Pod overhead are factored into capacity math.
- [ ] Init containers and sidecars are included in effective requests.
- [ ] Alerts exist for `FailedScheduling`, `OOMKilled`, `Evicted`, probe failures, and restart rates.
- [ ] Namespace quotas and LimitRanges do not stall rollouts.
- [ ] Node selectors/affinity/taints/tolerations match ACK node pools.
- [ ] Pods are distributed across nodes/Zones per SLOs and available capacity.
- [ ] PDBs protect key voluntary disruptions without expecting them to stop node crashes.
- [ ] HPA CPU/memory/custom metrics align with requests and business goals.
- [ ] Node autoscaling has proper min/max, quotas, vSwitch IPs, instance types, and IAM permissions.
- [ ] Rolling updates have headroom for `maxSurge` and failed Pod replacements.
- [ ] Spring Boot readiness/startup/graceful shutdown align with resource constraints.
- [ ] Secrets, RAM workload identity, and RDS/OSS access are secured independently of resource settings.
- [ ] Monitoring and cost attribution break down by namespace, service, node pool, and Region.
- [ ] Rollback procedures exist for resource changes, with post-deploy SLO verification.
- [ ] Load, failure, and scale tests passed in staging without impacting production.

## 21. Self-Check Questions and Capstone Exercise

1. What is the core difference between `requests.cpu` and `limits.cpu`?
2. Why can a Pod remain Pending with `Insufficient cpu` when node CPU usage is only 20%?
3. Why is `requests.memory` not a memory limit?
4. What is the typical difference when exceeding a CPU limit vs. a memory limit?
5. Why can setting `-Xmx=1Gi` inside a container with a 1Gi memory limit trigger `OOMKilled`?
6. How does `Mi` differ from `M` and `m`?
7. Why must sidecar and init container requests be counted?
8. When must `PodOverhead` be added to effective requests?
9. Does `ResourceQuota` reject Pods during admission or scheduling?
10. Why can LimitRange defaulting make a live Pod differ from the manifest in Git?
11. Does the `Guaranteed` QoS class guarantee an app will never be OOM-killed or evicted?
12. How does a `nodeSelector` differ from a toleration?
13. What can happen when using `DoNotSchedule` for multi-Zone spread?
14. Can a PDB prevent a physical node hardware failure?
15. Is an HPA 70% CPU target calculated against request or limit?
16. Why does raising HPA `maxReplicas` not guarantee higher serving capacity?
17. How do you distinguish CPU throttling from RDS latency?
18. When can VPA and HPA conflict with each other?
19. Why is headroom needed for rolling updates and node failures?
20. Why does configuring `ephemeral-storage` not replace PV/OSS storage management?
21. How can a memory-optimized ECS node pool help a memory-heavy Java app?
22. What metrics/evidence prove that tuning requests/limits improved SLOs without blowing the budget?

**Capstone Project:** Design an ACK setup for `order-service` with three components: (a) a Spring Boot API behind ALB, (b) a queue consumer worker, and (c) a telemetry sidecar. The API must serve evenly across 2 Zones, the worker runs long jobs writing to OSS, and RDS stores transactions. Learners must:

1. Define requests/limits for each container based on load-test assumptions (state assumptions explicitly).
2. Calculate effective requests and Pod-per-node density given a node's allocatable resources.
3. Choose node pools for the API and worker, along with labels, taints/tolerations, topology spread, and PDB.
4. Select appropriate HPA scaling signals for the API and worker, explaining why CPU alone is insufficient for the queue worker.
5. Choose a JVM heap ratio, specify native memory headroom, probes, and shutdown behavior.
6. Design dashboards for Pending/OOM/throttling/latency/scaling/cost.
7. Describe a new rollout where `maxSurge` needs an extra Pod, and the scenario where one Zone loses capacity.
8. Document a rollback plan if raising resource specs causes Pending Pods or budget overruns.

**Pass criteria:** Learners explain with concrete numbers that **requests determine scheduling feasibility**, **limits govern runtime enforcement**, **placement constrains eligible nodes**, and **autoscaling requires real underlying capacity**; they also calculate JVM headroom, predict scheduling/OOM/throttling failures, and quantify cost impact.

## 22. Official Documentation to Cross-Check

Before applying configurations to production, verify documentation for your exact Kubernetes/ACK version, Region, and node pools:

- **Kubernetes Resource Management for Pods and Containers:** resource requests/limits, resource quantities, effective Pod requests, init/native sidecars, and Pod overhead.
- **Kubernetes Scheduler / Assigning Pods to Nodes:** Node Allocatable, Pod scheduling, affinity/anti-affinity, taints/tolerations, topology spread.
- **Kubernetes Quality of Service / Node-pressure Eviction:** QoS, memory pressure, ephemeral storage, eviction signals.
- **Kubernetes LimitRange / ResourceQuota:** defaulting, admission rules, and namespace policies.
- **Kubernetes HPA/VPA/Cluster Autoscaler:** metrics, control loops, CPU utilization, updates, and limits.
- **Kubernetes PodDisruptionBudget / Probes / Lifecycle:** voluntary disruptions, startup/readiness/liveness, graceful termination.
- **Alibaba Cloud ACK:** cluster and node pool operations, ECS instance types, Zones, managed node pools, node scaling, and add-on compatibility.
- **Alibaba Cloud CloudMonitor / Managed Service for Prometheus:** metrics availability, dashboards/alerts, retention, and monitoring costs.
- **Alibaba Cloud ECS / VPC / ALB / OSS / RDS:** instance capacity, subnet IP availability, network paths, load balancing, and downstream limits.
- **Spring Boot/Java container guidance:** JVM container memory, GC, Actuator probes, Micrometer, and graceful shutdown.

**Final principle:** *Requests* tell Kubernetes **where a Pod can be placed**; *limits* govern **how much resource a Pod may consume at runtime**; *placement constraints* decide **which nodes are allowed to host the Pod**. Effective ACK optimization balances all three alongside Java performance, high availability, autoscaling, data safety, and cost.
