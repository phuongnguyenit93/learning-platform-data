# Testing Resource Limits and Application Behavior Under Resource Starvation

In a Kubernetes cluster, multiple workloads share node CPU, memory, storage, and host resources. A container may run smoothly under low load yet slow down, get `OOMKilled`, or be evicted when traffic rises or a node faces resource contention. Without well-chosen requests and limits, one workload can consume most of a node's resources and degrade neighboring workloads.

Testing resource limits verifies three things: the scheduler has accurate information to place workloads on suitable nodes; the runtime caps consumption appropriately; and the application degrades gracefully when throttled, low on memory, out of disk space, or short on capacity. The goal is not merely forcing a container to hit its limit, but measuring end-to-end system behavior before, during, and after resource constraint.

## 1. What Do Requests and Limits Control?

Kubernetes uses per-container `resources.requests` and `resources.limits` to guide scheduling and constrain runtime resource usage.

| Declaration | Primary Effect | What It Does Not Mean |
| --- | --- | --- |
| CPU request | Scheduler uses this to account for Pod CPU needs; runtime uses requests in relative CPU share allocation | That physical CPU is exclusively reserved at full speed in all situations |
| CPU limit | Caps how much CPU a container can use per period; typically enforced via Linux cgroups quota | That the container will be killed upon exceeding the limit |
| Memory request | Scheduler uses this for Pod placement; affects QoS and node memory-pressure decisions | That the container is always guaranteed that exact physical memory at runtime |
| Memory limit | Cgroup memory cap for the container; exceeding it can trigger an OOM kill | That the whole Pod cannot exceed combined limits if multiple containers exist |
| Ephemeral-storage request | Scheduler uses this to account for temporary node storage needed by the Pod | That isolated disk space is pre-allocated exclusively for the Pod |
| Ephemeral-storage limit | Kubelet monitors temporary storage usage and may evict the Pod if exceeded | That every write on the node is blocked synchronously like a memory cgroup |

CPU is measured in cores: `1` equals one logical CPU in Kubernetes units, `500m` equals half a CPU, and `100m` equals one-tenth of a CPU. Memory is commonly declared in bytes with binary suffixes such as `Mi` or `Gi`; `128Mi` is 128 mebibytes.

Example:

~~~yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
  limits:
    cpu: "1"
    memory: "512Mi"
~~~

In this example, the scheduler accounts for 250 millicores and 256 MiB of memory for the container. At runtime, the container can burst CPU above its request if the node has spare capacity up to its 1 CPU limit; memory can grow up to the 512 MiB limit before risking an OOM kill.

## 2. CPU Scarcity: Throttling and Latency

CPU is a time-sliced, compressible resource. When containers declare low CPU requests, the scheduler may pack many workloads onto one node based on summed requests versus allocatable CPU. Under load spikes, containers contend for physical CPU.

If a container defines a CPU limit, cgroup quota restricts CPU time per period. When quota runs out before the next period starts, processes are throttled and wait. The container usually stays `Running`; visible symptoms are falling throughput, rising latency, and growing queues.

### Signs of CPU Throttling

- CPU usage hovers near the limit during peak load.
- Throttled CPU periods or throttled-time ratio climbs.
- Request latency rises even though the process has not crashed.
- Queues or in-flight request counts grow.
- Liveness probes may time out if the app does not get CPU slices fast enough.
- Autoscalers may add replicas if metrics and policies are configured appropriately, though scaling takes time.

CPU request is not a hard cap. If a node has spare CPU, a container can consume above its request up to its limit—or up to available host CPU if no limit is set. However, never rely on spare CPU to meet SLOs, since co-located workloads can increase load at any time.

### Operational Differences Between CPU Requests and Limits

| Configuration | Observable Behavior |
| --- | --- |
| Low request, high limit | Schedules easily onto busy nodes; bursts CPU when idle capacity exists, but contends heavily under node load |
| High request, high limit | Scheduler reserves more accounting capacity; better placement protection, though reduces room for other Pods |
| Request equal to limit | CPU is accounted at the higher level during scheduling with matching quota; does not guarantee dedicated physical cores |
| Request set, no limit | Scheduler still accounts for needs; container can burst above request using spare CPU and contend with neighbors |
| No request set | Scheduler treats CPU need as minimal or applies LimitRange defaults; prone to overcommit if namespace lacks defaults |

There is no universal rule that CPU limit must equal request. For certain latency-sensitive services, teams may set realistic requests and omit CPU limits to avoid throttling—paired with capacity planning and node protection. In shared multi-tenant clusters, CPU limits may be needed to contain noisy neighbors.

## 3. Memory Scarcity: `OOMKilled` and Node `MemoryPressure`

Memory differs from CPU because a process cannot simply "wait for the next period" once it exhausts allowed memory. When a container exceeds its memory limit, the kernel may select a process in that cgroup for OOM kill. Kubernetes typically records termination reason `OOMKilled`; the container may then restart according to the Pod's `restartPolicy`.

A Pod can remain in `Running` phase after a container is `OOMKilled` and restarted. Checking only `kubectl get pods` can hide the issue; inspect restart count, last termination state, and events.

### Memory Request Is Not an Absolute Reservation

The scheduler uses memory requests to decide whether a Pod fits on a node. When workloads actually consume more than requested, the node can enter `MemoryPressure`, prompting kubelet to evict Pods to protect node stability.

If a container has no memory limit, it can consume far more memory than anticipated and push the node into memory exhaustion. When multiple containers exceed their requests simultaneously, node pressure can disrupt many workloads—even ones not solely responsible for the shortfall.

### Distinguishing `OOMKilled` from `Evicted`

| Status / Signal | Common Cause | Scope |
| --- | --- | --- |
| Container reason `OOMKilled` | Container exceeded its cgroup memory limit or was picked by kernel OOM killer in that context | Container/cgroup; container may restart within the same Pod |
| Pod reason `Evicted` | Kubelet eviction manager reclaimed node resources after crossing pressure thresholds | Pod terminated; controller may create a replacement Pod on another node |
| Node `MemoryPressure=True` | Node free memory fell below kubelet thresholds | Can affect multiple Pods on the node |
| Container `CrashLoopBackOff` | Container repeatedly exits and restarts with backoff; root cause may be OOM or app crash | Container restart state, not the root cause |

Never diagnose OOM solely from `CrashLoopBackOff`. Inspect `lastState.terminated.reason`, exit code, events, and previous container logs.

## 4. QoS Classes and Eviction

Kubernetes assigns each Pod a Quality of Service (QoS) class: `Guaranteed`, `Burstable`, or `BestEffort`, derived from CPU and memory requests/limits across all containers in the Pod.

| QoS Class | General Condition | Characteristics |
| --- | --- | --- |
| `Guaranteed` | Every container declares both CPU and memory requests and limits, with request equal to limit for each | Highest accounting assurance among QoS classes; still vulnerable to node failures or other constraints |
| `Burstable` | Does not qualify for Guaranteed, but at least one container declares a CPU or memory request or limit | Has requests for scheduler accounting; actual usage may fluctuate |
| `BestEffort` | No container declares any CPU or memory request or limit | Zero declared CPU/memory needs; most exposed when nodes face resource shortage |

QoS is not the sole eviction order. During node-pressure eviction, kubelet ranks Pods primarily by whether usage exceeds requests, then by Priority (lower priority ranked earlier), and then by relative usage above requests (greater overage ranked earlier when prior factors tie). `BestEffort` workloads are commonly affected because they have no requests; however, do not predict exact eviction order from QoS alone.

### Priority and Preemption Differ from Node-Pressure Eviction

`PriorityClass` lets the scheduler prioritize critical Pods. When no node has enough capacity, the scheduler may preempt lower-priority Pods to make room for higher-priority Pods if policy allows. That is a scheduling behavior.

Node-pressure eviction is an action taken by kubelet on a node to free resources when pressure thresholds are crossed. The two mechanisms have different triggers and goals. PodDisruptionBudgets primarily protect against voluntary disruptions via the Eviction API; never treat a PDB as protection against node-pressure eviction or node failures.

## 5. Ephemeral Storage, Inode, and PID Pressure

CPU and memory are not the only node resources to test.

### Ephemeral Storage

Pods consume temporary disk space for writable container layers, container logs, and `emptyDir` volumes (unless memory-backed). When the node filesystem or image filesystem runs low on space, kubelet can set `DiskPressure=True` and evict Pods.

Declaring requests and limits:

~~~yaml
resources:
  requests:
    ephemeral-storage: "1Gi"
  limits:
    ephemeral-storage: "2Gi"
~~~

`emptyDir.sizeLimit` caps an individual temporary volume:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 512Mi
~~~

Exact enforcement and accounting depend on filesystem layout, kubelet configuration, and volume type. `emptyDir.medium: Memory` uses memory-backed `tmpfs` and counts against the Pod's memory usage; do not treat it as disk quota.

### Inode Pressure

A filesystem can have plenty of free bytes yet run out of inodes if an application creates millions of tiny files. New file writes fail even though `df -h` shows available space. Monitor inode usage and file counts, not bytes alone.

### PID Pressure

A workload spawning excessive processes or threads can exhaust node PID limits. Kubelet can report `PIDPressure=True`; once cgroup or node PID limits are hit, creating new processes fails and the workload or node can become unstable. Kubernetes does not expose a standard PID request/limit field under `resources` like CPU and memory; per-Pod process caps are typically configured at the kubelet/runtime level, such as `podPidsLimit`, alongside host PID limits. Do not assume PID pressure is handled identically to memory/disk eviction; verify node settings and actual runtime behavior. Applications must bound worker/thread pools, child processes, and concurrency.

## 6. Declaring Resources for Workloads and Namespaces

### Deployment with Requests, Limits, and Probes

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: commerce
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
          image: example.com/commerce/checkout-api:1.2.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
              ephemeral-storage: "256Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
              ephemeral-storage: "1Gi"
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
~~~

Values in this example are starting points for testing, not universal defaults for every API. Measure real usage under normal and peak load, then adjust.

### ResourceQuota Limiting Total Namespace Resources

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: commerce-budget
  namespace: commerce
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    requests.ephemeral-storage: 20Gi
    limits.ephemeral-storage: 40Gi
    pods: "40"
~~~

`ResourceQuota` caps aggregate requests/limits or object counts within a namespace. If quota is exhausted, the API server can reject Pod or workload creation/updates with a quota-exceeded error. This is an admission rejection, distinct from a running container being OOMKilled or evicted by a node.

### LimitRange Setting Container Defaults and Bounds

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: commerce
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "128Mi"
      default:
        cpu: "500m"
        memory: "512Mi"
      min:
        cpu: "50m"
        memory: "64Mi"
      max:
        cpu: "2"
        memory: "2Gi"
~~~

`LimitRange` applies default requests/limits and validates min/max bounds. When `LimitRange` injects defaults, a Pod receives resource settings not explicitly written in its manifest. Inspect objects post-admission to see mutated values.

`ResourceQuota` and `LimitRange` aid multi-team governance, but overly tight caps can stall scheduling or block rollouts. Account for rolling-update surge replicas and batch workloads.

## 7. How Should Applications Respond Under Resource Scarcity?

Container-level limits only cap consumption. Applications must protect themselves so resource shortages do not cascade into system-wide outages.

### Under CPU Throttling

- Bound concurrency to the number of workers that can genuinely execute efficiently.
- Use bounded queues; never queue requests indefinitely.
- Enforce timeouts and deadlines on internal calls.
- Return controlled overload responses when queues fill, such as HTTP 429 or 503 per contract.
- Prioritize critical requests and shed secondary tasks when needed.
- Monitor latency and throttling ratios rather than average CPU utilization alone.

### Under Near-Exhausted Memory

- Bound cache sizes and enforce eviction policies.
- Limit request body sizes, batch sizes, page sizes, and in-memory result counts.
- Use streaming or chunked processing instead of loading entire payloads into memory.
- Cap concurrent requests and active workers.
- Release buffers, large objects, and connections properly at lifecycle boundaries.
- Avoid retries that retain multiple payload copies or amplify memory pressure.

### Under Overloaded Queues or Dependencies

- Apply backpressure so producers slow down when consumers fall behind.
- Cap queue depth and message retention time.
- Trip circuit breakers when a dependency repeatedly times out or errors.
- Use bulkheads so one slow dependency cannot exhaust all threads or connection pools.
- Offload secondary work to asynchronous processing where semantics allow.
- Maintain dead-letter queues and bounded retry policies for failing messages.

### Under Temporary Storage Exhaustion

- Cap upload file sizes and configure log rotation.
- Delete temporary files by TTL and upon task completion.
- Stream uploads/downloads and avoid redundant temporary copies.
- Bound small-file counts and watch inode consumption.
- Write durable data to storage designed for persistence, never using the container writable layer as long-term storage.

## 8. Readiness, Liveness, and Startup Probes Under Resource Pressure

During CPU throttling or node memory shortages, probes can time out even when the app is not deadlocked. Overly tight probes can trigger restart loops:

1. CPU throttling slows event-loop responsiveness.
2. Liveness probe times out.
3. Kubelet restarts the container.
4. Application startup adds fresh CPU/memory pressure.
5. Remaining replicas absorb shifted traffic and overload in turn.

Readiness is appropriate for temporarily removing overloaded Pods from traffic. Liveness should only detect unrecoverable process states requiring restart. Startup probes shield slow startups so liveness and readiness do not run prematurely.

Never inflate probe timeouts endlessly to hide resource starvation. Measure response times under normal and stressed load, then choose thresholds with safety margin. Keep probe endpoints lightweight—avoid heavy database queries or large memory allocations on each probe check.

## 9. What Autoscaling Can Help With and Cannot Solve

Horizontal Pod Autoscaler (HPA) adjusts replica counts from observed metrics. For CPU utilization expressed as a percentage of request, CPU requests must be declared so HPA can calculate utilization. Without requests, utilization metrics may be undefined for that container.

HPA helps when:

- Increasing load distributes cleanly across replicas.
- Downstream dependencies still have capacity.
- The scheduler has node capacity or Cluster Autoscaler can expand node pools.
- The application is stateless or shares state safely across replicas.

HPA alone cannot solve:

- A single request requiring more memory than the container limit.
- An already saturated database or message broker.
- CPU throttling when nodes have zero spare CPU and the cluster cannot add nodes.
- Stateful workloads that cannot scale horizontally.
- Unbounded queues lacking backpressure or suffering retry storms.
- Exhausted namespace quotas or node-pool limits.

As HPA adds replicas, total resource requests rise. If `ResourceQuota` or cluster capacity runs out, new Pods stay `Pending`. Test namespace limits, node allocatable capacity, and dependency capacity together.

Vertical Pod Autoscaler (VPA) can recommend or adjust requests/limits depending on mode and configuration; updates may require Pod restarts. Avoid running VPA and HPA concurrently on the same CPU/memory metrics in conflicting ways. Understand metric sources and ownership for every autoscaler.

## 10. Designing a Resource Test Matrix

A sound test plan states hypotheses, load profiles, bounds, observed signals, and stop conditions.

| Scenario | Test Stimulus | Signals to Observe | Expected Outcome |
| --- | --- | --- | --- |
| CPU saturation | Ramp request rate or run controlled CPU workload | CPU usage, throttling, latency, queue depth | Throughput degrades predictably; app sheds load before collapsing |
| CPU limit too low | Set limit below peak requirement | Throttling periods, p95/p99 latency | Identify exact limit threshold where SLO fails |
| Memory exceeds limit | Allocate memory past limit in an isolated test Pod | Working set, `OOMKilled`, restart count | OOM caught cleanly; workload does not crash the node |
| Node `MemoryPressure` | Generate controlled memory load on a test node to threshold | Node conditions, eviction events, Pod priority | Kubelet protects the node and prioritizes critical Pods per policy |
| Ephemeral storage near full | Write temporary files within test bounds | Filesystem bytes, inodes, `DiskPressure`, `Evicted` | App handles write errors cleanly and cleans temp data |
| PID pressure | Spawn bounded processes/threads | PID usage, `PIDPressure`, fork errors | App bounds workers/processes and surfaces warnings |
| Namespace quota exhausted | Create workloads up to `ResourceQuota` | Admission errors, quota usage, `Pending` Pods | New creation rejected clearly; existing workloads remain observable |
| HPA scale-out | Step up traffic load | Desired/current replicas, `Pending` Pods, node capacity | Replicas scale within bounds without overloading dependencies |
| Recovery | Remove load or delete test workloads | Recovery time, restarts, queue drain, error rate | App returns to baseline without unbounded backlog |

### Measurable Success Criteria

- p95/p99 latency does not violate agreed SLOs longer than allowed.
- Error rate and shed-request counts remain within defined bounds.
- Zero OOMs or evictions occur outside the targeted test workload.
- Critical replicas stay Ready and nodes remain healthy.
- Queue depth stays bounded and backlogs drain once load drops.
- Recovery time meets internal RTO.
- Zero data loss or duplicate processing outside accepted semantics.

## 11. Running CPU and Memory Tests in a Test Namespace

Create a dedicated namespace to enforce quotas and isolate real workloads:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: resource-lab
~~~

Apply a `ResourceQuota` to the namespace:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lab-budget
  namespace: resource-lab
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 3Gi
    requests.ephemeral-storage: 512Mi
    limits.ephemeral-storage: 1Gi
    pods: "10"
~~~

### Testing CPU Throttling

Create a test Pod with a low CPU limit running a tight compute loop:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: cpu-pressure
  namespace: resource-lab
spec:
  restartPolicy: Never
  containers:
    - name: burn
      image: python:3.12-alpine
      command:
        - python
        - -c
        - "while True: pass"
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "200m"
          memory: "128Mi"
~~~

Observe CPU usage and throttling. You can scale test Pod count or drive HTTP load tests to assess impact on real services. Never scale unboundedly; stop once defined stop criteria are reached.

### Testing OOM in an Isolated Pod

The example below allocates roughly 256 MiB inside a container with a 128 MiB memory limit. The container should be `OOMKilled`. Run only in a test namespace and test node pool:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-pressure
  namespace: resource-lab
spec:
  restartPolicy: Never
  containers:
    - name: allocate
      image: python:3.12-alpine
      command:
        - python
        - -c
        - "import time; data = bytearray(256 * 1024 * 1024); print(len(data)); time.sleep(300)"
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "128Mi"
~~~

After running, check termination reason, exit code, events, and restart count. Exact outcomes can vary slightly by kernel, runtime, and process overhead; the objective is verifying OOM behavior inside a constrained container, not triggering node-wide `MemoryPressure`.

### Testing Ephemeral-Storage Eviction

The following Pod writes roughly 160 MiB into its writable layer against a 64 MiB limit. Kubelet tracks ephemeral storage usage and may evict the Pod upon detecting the overage. Detection is not necessarily instantaneous; behavior depends on local storage monitoring and node filesystem layout.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: disk-pressure
  namespace: resource-lab
spec:
  restartPolicy: Never
  containers:
    - name: writer
      image: busybox:1.36
      command:
        - sh
        - -c
        - "dd if=/dev/zero of=/tmp/payload.bin bs=1M count=160; sleep 300"
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
          ephemeral-storage: "16Mi"
        limits:
          cpu: "200m"
          memory: "64Mi"
          ephemeral-storage: "64Mi"
~~~

Run only on a test node pool and confirm kubelet measures local ephemeral storage for the cluster's filesystem layout. If the node lacks corresponding accounting support, limits may not enforce as expected; continue monitoring disk space, inodes, and node `DiskPressure`.

### Observing Results

~~~bash
kubectl get pods -n resource-lab -o wide
kubectl describe pod memory-pressure -n resource-lab
kubectl get events -n resource-lab --sort-by=.metadata.creationTimestamp
kubectl top pod -n resource-lab
kubectl top node
kubectl describe node <node-name>
kubectl get resourcequota,limitrange -n resource-lab
~~~

`kubectl top` requires Metrics Server or a compatible metrics source. It reports snapshot usage and does not replace historical metrics for analyzing throttling, peak memory, or p99 latency.

After recording results, clean up test workloads and the namespace if no longer needed:

~~~bash
kubectl delete pod cpu-pressure memory-pressure disk-pressure -n resource-lab --ignore-not-found
kubectl delete namespace resource-lab
~~~

## 12. Monitoring Metrics and Logs

Combine container, Pod, node, and application metrics.

| Layer | Metric/Signal | Meaning |
| --- | --- | --- |
| Container CPU | CPU usage, throttled periods, throttled seconds | Separates genuine CPU shortage from limit-induced throttling |
| Container memory | Working set, RSS, memory limit, OOM count | Detects creeping memory growth and headroom before limit |
| Pod | Restart count, last termination reason, phase, Ready condition | Surfaces OOM, `CrashLoopBackOff`, `Pending`, or `Evicted` |
| Node | Allocatable CPU/memory, `MemoryPressure`, `DiskPressure`, `PIDPressure` | Identifies node-level contention |
| Storage | Ephemeral bytes, inode usage, container log size | Catches filesystem pressure before writes fail |
| Scheduler | `Pending` Pods, scheduling failures, insufficient CPU/memory | Identifies requests exceeding capacity or unsatisfied constraints |
| Application | p50/p95/p99 latency, error rate, throughput, queue depth, worker saturation | Measures real user impact |
| Autoscaling | HPA desired/current replicas, metric availability, scaling events | Checks whether scaling responds accurately and timely |

Common Prometheus metrics may include:

- `container_cpu_usage_seconds_total`
- `container_cpu_cfs_throttled_periods_total`
- `container_cpu_cfs_periods_total`
- `container_memory_working_set_bytes`
- `kube_pod_container_status_restarts_total`
- `kube_pod_container_status_last_terminated_reason`
- `kube_pod_status_reason`
- `kube_node_status_condition`

Exact metric names and availability depend on cAdvisor, kubelet, kube-state-metrics, container runtime, cgroup version, and Prometheus configuration. Do not assume every metric exists on every cluster.

### Alerts Should Target Symptoms and Trends

- Sustained high CPU throttling ratio paired with rising p95/p99 latency.
- Memory working set approaching the limit and climbing continuously.
- Abnormal spikes in `OOMKilled` or restart counts.
- Prolonged node `MemoryPressure`/`DiskPressure`/`PIDPressure`.
- Pods stuck `Pending` due to insufficient resources.
- Ephemeral storage or inodes nearing eviction thresholds.
- HPA failing to scale despite load growth, or new replicas stuck `Pending`.
- Steadily growing queue depth with drain times exceeding targets.

High CPU utilization alone is not necessarily an incident if throughput and latency meet SLOs. Similarly, high memory usage steady below the limit can be normal caching behavior. Correlate multiple signals with workload context.

## 13. Analyzing Results and Tuning Resources

After each test, compare requests/limits against usage under normal load, peak load, and dependency failures.

### When CPU Throttling Breaks SLOs

1. Check whether throttling ratio and latency correlate over time.
2. Check whether CPU requests are too low, causing the scheduler to overpack nodes.
3. Check whether CPU limits are too tight for required bursts.
4. Optimize algorithms, concurrency, and queues before blindly raising limits.
5. Test higher requests/limits or removing CPU limits in a controlled environment and re-measure.
6. Confirm the node pool has enough allocatable CPU when multiple replicas scale together.

### On `OOMKilled`

1. Confirm the reason in `lastState.terminated`.
2. Compare working set, heap, caches, request concurrency, and memory limit.
3. Hunt for memory leaks or unbounded allocations.
4. Reduce batch sizes, cache caps, or concurrency.
5. Adjust requests/limits based on measurements and node capacity.
6. Run longer soak tests to confirm memory does not climb steadily over time.

### On `Evicted`

1. Inspect Pod reason, events, and Node conditions.
2. Identify whether memory, disk, inode, or PID pressure triggered eviction.
3. Compare usage against requests, `PriorityClass`, and co-located Pods on the node.
4. Identify which Pod generated pressure and whether the node has adequate spare capacity.
5. Fix resource requests/limits, clean up storage, cap processes, or expand the node pool.
6. Verify replacement Pods schedule cleanly and no data was corrupted.

Do not bump requests across every Pod mechanically. Excessively high requests make scheduling harder, cause `Pending` Pods, and inflate node costs. Excessively low requests invite overcommit and pressure. Base tuning on observed telemetry and workload classification.

## 14. Phased Testing Workflow

A repeatable workflow:

1. **Formulate a hypothesis:** e.g., a 200m CPU limit pushes p99 above 500 ms at 100 RPS.
2. **Record baseline:** replica count, node capacity, requests/limits, latency, throughput, error rate, and queue depth.
3. **Contain blast radius:** use dedicated namespaces, quotas, node pools, and test workloads.
4. **Step up load:** start low, step up incrementally, and hold each step long enough for metrics to settle.
5. **Inject controlled faults:** CPU throttling, memory allocation, bounded disk fill, or scripted replica/node capacity reduction.
6. **Observe:** record container, node, scheduler, application metrics, and events.
7. **Stop on criteria:** halt upon hitting error thresholds, node pressure, or safety bounds.
8. **Recover:** delete test workloads, drop load, wait for queues to drain, and confirm node conditions return to normal.
9. **Compare:** evaluate results against SLOs, RTO, and the initial hypothesis.
10. **Update configuration:** tune requests/limits, concurrency, autoscaling, and alerts, then retest.

### Load Testing vs. Resource Starvation Testing

- Load tests increase application traffic to measure real serving capacity.
- Stress tests intentionally consume a resource to probe limits.
- Soak tests sustain load over extended windows to catch memory leaks, file descriptor leaks, or creeping backlogs.
- Fault injection induces controlled failures such as test-Pod OOMs, staging node drains, or reduced capacity.

Never rely on a single stress test to declare a workload production-ready. Combine representative traffic, sufficient test duration, and recovery verification.

## 15. Protecting the Cluster During Tests

Resource starvation tests can disrupt neighboring nodes and workloads if blast radius is uncontained. Before testing:

- Use staging or a dedicated test node pool.
- Apply `ResourceQuota` and `LimitRange` to the test namespace.
- Cap maximum Pods, CPU, memory, and ephemeral storage.
- Enforce timeouts and automatic cleanup of test workloads.
- Never run OOM or disk exhaustion tests on nodes hosting the sole replica of a critical service.
- Watch node conditions and abort immediately if pressure leaks outside the test namespace.
- Ensure spare replicas and capacity exist for recovery.
- Never test writes/deletes against production volumes.

PodDisruptionBudgets do not isolate stress tests or stop all forms of node pressure. Quotas also do not bound every node-level resource completely; continue monitoring CPU, memory, disk, inodes, and PIDs at the node level.

## 16. Common Misconceptions

- **Low CPU limits cause containers to be `OOMKilled`:** False. CPU limits cause throttling; OOM relates to memory pressure.
- **CPU request reserves dedicated physical CPU cores:** False. The scheduler uses requests for placement; physical CPU remains shared.
- **Memory request sets the runtime memory cap:** False. Memory limit sets the container cgroup cap; request primarily drives scheduling and QoS.
- **A `Running` Pod has no resource problems:** False. Containers may have restarted repeatedly or be heavily throttled.
- **`CrashLoopBackOff` always means OOM:** False. Check termination reason, exit code, logs, and events.
- **`OOMKilled` and `Evicted` are the same error:** False. `OOMKilled` usually means a container exceeded its memory cgroup limit; `Evicted` means kubelet removed the Pod from a pressured node.
- **`Guaranteed` Pods are never evicted:** False. Node failures, severe pressure, and other conditions can still affect them.
- **PDBs prevent every Pod eviction:** False. PDBs govern voluntary disruptions and do not stop node failures or node-pressure evictions.
- **HPA always fixes CPU/memory shortages:** False. Scaling requires valid metrics, API availability, scheduler capacity, and downstream dependency headroom.
- **Raising limits always fixes a slow application:** False. Bottlenecks may lie in code, locks, I/O, databases, networking, or concurrency.
- **Nodes with free disk bytes cannot hit `DiskPressure`:** False. Inodes can exhaust before byte capacity does.
- **`ResourceQuota` caps instantaneous CPU consumption across a namespace:** False. Quotas primarily bound aggregate requests/limits and object counts; runtime enforcement happens in cgroups/kubelet.

## Self-Check

**Scenario 1:** A container has a 100m CPU request and 200m limit. Under load, CPU usage hits 200m, p99 latency climbs, and the container does not restart. What is the likely cause, and which metrics should you inspect?

**Scenario 2:** A Pod has a 256Mi memory request and 512Mi limit. Its container restarts with reason `OOMKilled`. What causes and inspection steps apply?

**Scenario 3:** A node reports `MemoryPressure=True` and a Pod is `Evicted` even though its container stayed below its memory limit. Why can this happen?

**Scenario 4:** A `BestEffort` Pod and a `Burstable` Pod share a node. Can you conclude with certainty that the `BestEffort` Pod will always be evicted first? What other factors apply?

**Scenario 5:** HPA scales from 3 to 10 replicas, yet several Pods remain `Pending` due to insufficient memory. Why does throughput fail to increase?

**Scenario 6:** A filesystem has 20% free disk space, yet the application fails to create new files. What metric beyond disk bytes should you check?

**Scenario 7:** Liveness probes start timing out as CPU throttling climbs. Why might simply raising `failureThreshold` fail to fix the root cause?

Suggested answers:

1. CPU quota may be causing throttling. Inspect CPU usage, throttled periods/seconds, throttling ratio, p95/p99 latency, and queue depth.
2. Inspect `lastState.terminated.reason`, exit code, events, working set, heap/cache usage, concurrency, and memory limit. Look for allocation spikes or leaks; reduce batch sizes/concurrency or adjust sizing from measurements.
3. The node may run short on aggregate memory even while individual containers stay under their limits. Kubelet's eviction manager evaluates node pressure alongside usage vs. requests, Priority, and relative overage.
4. No—not from QoS alone. Usage relative to requests, Pod Priority, node pressure conditions, and eviction thresholds all matter.
5. The scheduler cannot find nodes with enough allocatable memory for the requests; new replicas never run, so serving capacity does not grow. Add node capacity, trim requests sensibly, or shed load.
6. Inspect inode usage, file counts, filesystem mounts, and temporary storage limits.
7. Liveness timeouts may stem from CPU starvation or heavy probe endpoints; raising thresholds only delays restarts. Address throttling, concurrency, probe cost, and capacity.

Testing resource limits must verify both container caps and how applications and the cluster behave when limits are reached. A good outcome is a workload that sheds load or recovers cleanly, stable nodes, protected data, and SLO metrics returning to baseline after testing concludes.
