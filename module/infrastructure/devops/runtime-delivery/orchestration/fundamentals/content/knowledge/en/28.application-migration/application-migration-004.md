# Setting Resource Requirements from Metrics and Testing

When moving an application to Kubernetes, the deployment team must determine how much CPU, memory, and ephemeral storage each Pod needs. If declared too low, the application may suffer resource starvation, throttling, OOMKilled terminations, or eviction. If declared too high, the scheduler struggles to place Pods onto nodes, the cluster scales out prematurely, and operating costs rise.

Reliable sizing starts with real workload data and is validated through load testing on configurations close to the target environment. Final numbers must reflect post-migration application behavior, helper containers, and the traffic volume the service must handle.

## 1. Understanding Requests and Limits

Kubernetes uses two primary values for each resource type:

- **Request** is the amount of resources a Pod declares it needs. The scheduler uses requests to decide whether a Pod can be placed on a node. During CPU contention, requests also influence CPU share weights.
- **Limit** is the maximum amount of a bounded resource a container is permitted to consume. Enforcement differs between CPU and memory.

| Resource | What Request Means | What Limit Means |
|---|---|---|
| CPU | Basis for the scheduler to calculate Pod placement capacity and divide CPU during contention | Container can be throttled when hitting the limit |
| Memory | Helps the scheduler calculate Pod placement and influences eviction priority when a node lacks memory | Exceeding the limit can cause processes in the container to be OOMKilled |
| Ephemeral storage | Declares temporary node storage demand for scheduler placement | Exceeding the limit can cause the Pod to be evicted |

CPU is expressed in cores or millicores: 1 CPU equals 1000m, so 250m equals a quarter of a core. Memory typically uses Mi and Gi; 1Gi equals 1024Mi. Distinguish binary units Mi/Gi from MB/GB when comparing metrics from monitoring systems.

A request is not a guarantee that a container exclusively reserves a physical CPU core or RAM region. For CPU, requests affect scheduling and contention sharing; a container can use more than its request if the node has spare capacity and no limit restricts it. For memory, a request is likewise not a hard ceiling: a container may exceed its request, though under node memory pressure Pods using far above their requests may be prioritized for eviction.

CPU limits are enforced via throttling. Too low a limit can increase latency even when the node still has idle CPU. Memory limits are enforced differently: when a container exceeds its limit, the kernel may kill processes to protect the node. Therefore, do not apply the exact same reasoning to CPU and memory.

## 2. Collecting Representative Workload Data

Before choosing numbers, characterize the workload the application must handle. Record at least:

- Normal traffic, peak hours, burst spikes, and load ramp-up rates.
- Requests per second, concurrency, request/response sizes, and read/write ratios.
- Background jobs, batch schedules, cron jobs, queue processing, and long-running tasks.
- Latency targets, error rates, startup times, and recovery times.
- Expected replica counts, scaling boundaries, and headroom when a Pod or node fails.

Measure at both the container and Pod levels. A Pod may include the main application, a service mesh proxy, a logging agent, or other sidecars; measuring only the application container misses resources the Pod actually needs. Also account for init containers, startup spikes, caching, garbage collection, initial data loading, and temporary volumes.

| Metric | Used to Decide |
|---|---|
| CPU usage over time and p50/p90/p95/p99 percentiles | CPU requests and sustained load capacity |
| CPU throttling | Whether CPU limits are slowing down the application |
| Memory working set, RSS, and usage trend over time | Memory requests, memory limits, and memory growth trends |
| OOMKilled events, restarts, and evictions | Inadequate memory or ephemeral storage settings |
| Ephemeral storage, logs, and emptyDir data | Ephemeral storage requests/limits |
| Throughput, p95/p99 latency, error rate | Load per replica while still meeting SLOs |

You can use Metrics Server and `kubectl top` to inspect current usage. This provides a short-term snapshot, not a substitute for historical data. For sizing, retain time-series data in a monitoring system such as Prometheus or a cluster metrics platform to observe peak hours, batch cycles, and traffic surges. Correlate infrastructure metrics with application telemetry to distinguish resource increases caused by traffic, slow queries, cache misses, or code changes.

Data should be collected over a period representative of the operational cycle. A brief test run can miss memory leaks, periodic jobs, cache warm-up, or end-of-day load. If production data is unavailable yet, use staging with realistic data and configuration, then re-verify during staged rollouts.

## 3. Process for Determining Requests and Limits

### Step 1: Establish a Baseline

Measure the application in its current environment and record input load alongside resource metrics. If migrating from a VM to containers, separate application usage from OS agents or processes that will not move into the container. Then identify new components introduced on Kubernetes, such as sidecar proxies, security agents, or exporters.

Do not mechanically divide a VM's total CPU/RAM by replica count. A VM may host multiple services, carry separate headroom, or have different cache settings than a container. Convert based on the actual load each instance processes.

### Step 2: Test at Target Load

Use scenarios covering critical operating states:

1. Steady load at normal levels.
2. Peak load sustained long enough to observe memory and latency.
3. Rapid load ramps or bursts to test spike absorption.
4. Soak testing to detect memory leaks, growing queues, or performance degradation.
5. Cold starts, rollouts, and scale-outs to measure initialization overhead.
6. Losing a Pod or node to confirm remaining replicas maintain SLOs.

Keep application version, test data, connection limits, and node configuration constant across comparisons. Whenever a factor changes, record it to avoid misattributing causes.

### Step 3: Choose CPU Requests

Use CPU consumption at target load as a foundation. One starting approach is taking p95 CPU usage per Pod under representative load and multiplying by a headroom factor. A factor of 1.15–1.30 can serve as an initial example, adjusted for load variability, SLOs, and test results.

Reference formula:

**CPU request = p95 CPU usage at target load × headroom factor**

Do not use p50 as the sole benchmark because it can fall well below peak-hour demand. Nor must you set requests to an instantaneous spike if that spike is brief and does not affect SLOs. Check load distribution and verify Pods still meet latency targets under CPU contention.

CPU limits require separate consideration. If set too close to requests, containers may be throttled during bursts. You can leave CPU limits unset if operational policy permits and the cluster is managed with requests and proper capacity controls. If setting a limit, load-test and monitor throttling and latency before finalizing.

### Step 4: Choose Memory Requests and Limits

Memory is harder to elasticize safely than CPU because exceeding a memory limit can trigger OOMKilled. Monitor working set and RSS across target load, cache warm-up, garbage collection, large data processing, and startup.

You can use p95 working set as a starting point for memory requests, plus a buffer reflecting variability. Memory limits must be high enough to hold valid peak usage observed in testing, plus headroom for startup, caching, and runtime behavior. Do not apply one fixed multiplier to every application; JVM services, native binaries, image-processing workers, and cache-heavy workloads have different memory profiles.

If memory requests equal limits for all containers, and corresponding CPU conditions are also met, a Pod can achieve the Guaranteed QoS class. If requests are lower than limits, the Pod typically falls under Burstable. Pods without CPU or memory requests/limits fall under BestEffort. QoS affects eviction behavior under node resource pressure, so understand the implications before changing values.

### Step 5: Calculate Ephemeral Storage

Measure writes to container writable layers, logs, and node-backed `emptyDir` volumes. Set appropriate requests and limits if the workload writes temporary files, downloads artifacts, unpacks data, or generates heavy logs. For `emptyDir`, you can set `sizeLimit` to prevent a job from exhausting node disk space. Persistent volume capacity should be sized separately according to long-term storage needs; do not lump it into ephemeral storage.

### Step 6: Calculate Replica Count and Cluster Budget

From load tests, determine the sustainable throughput a single Pod can serve while meeting SLOs. Estimate Pods needed for peak load:

**Required replicas = round up (peak throughput / sustainable throughput per Pod)**

Then add redundancy for Pod or node loss, scale-out time, and rollouts. Do not design total capacity to barely cover peak load when every replica is healthy.

A workload's resource budget is calculated from total requests across concurrently running Pods. When calculating node capacity, use allocatable rather than total capacity, and reserve space for the OS, kubelet, DaemonSets, ingress, monitoring, and other workloads. Account for extra Pods created temporarily during rolling updates (`maxSurge`) and HPA `maxReplicas`. The scheduler places Pods using requests; thus total limits exceeding allocatable does not automatically prevent scheduling, though high overcommit increases contention and OOM risk under simultaneous load spikes.

## 4. API Sizing Example

Suppose load testing at target traffic yields the following per-Pod measurements:

| Metric | Measured Result |
|---|---:|
| CPU p50 | 280m |
| CPU p95 | 420m |
| CPU p99 | 610m |
| Memory working set p95 | 620Mi |
| Valid peak memory working set | 820Mi |
| Sustainable throughput within SLO | 100 requests/second |

The team chooses a CPU headroom factor of 1.25 and a memory request factor of 1.20 to begin the next test round:

- CPU request: 420m × 1.25 = 525m; rounded up in configuration to 600m.
- Memory request: 620Mi × 1.20 = 744Mi; chosen as 768Mi.
- Memory limit: valid peak 820Mi plus ~20% headroom is roughly 984Mi; chosen as 1Gi and re-tested under soak load.
- If peak load is 240 requests/second, at least 3 Pods are required based on measured throughput. To maintain full capacity if one Pod is lost, set a minimum of 4 healthy Pods in this scenario.

This is a starting configuration based on hypothetical figures, not a default for every API. If subsequent tests reveal continuously rising memory, high CPU throttling, or latency breaching SLOs, adjust values and rerun the scenario.

Deployment example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: app
          image: registry.example.com/orders-api:1.0 # Replace with the application's published image
          resources:
            requests:
              cpu: "600m"
              memory: "768Mi"
              ephemeral-storage: "1Gi"
            limits:
              memory: "1Gi"
              ephemeral-storage: "2Gi"
```

CPU-based HPA example:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 4
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

HPA calculates CPU utilization as the ratio of usage to CPU request. Consequently, requests directly affect scaling thresholds: too high a request can report lower utilization than the service actually experiences; too low a request can trigger premature HPA scaling. Declare CPU requests for all relevant containers in the Pod or consider `ContainerResource` metrics to track the application container specifically. HPA also requires a working metrics pipeline, and `maxReplicas` must fit within cluster capacity.

## 5. Post-Deployment Verification

After applying configuration, check actual Pod and node status:

```bash
kubectl top pods -n production --containers
kubectl describe pod <pod-name> -n production
kubectl get hpa -n production
kubectl describe node <node-name>
kubectl get events -n production --sort-by=.lastTimestamp
```

Combine these outputs with historical dashboards. A single `kubectl top` run shows usage only at the moment of observation; review time-series graphs across the full test run to identify peaks, trends, and correlations with latency.

| Symptom | Interpretation and Action |
|---|---|
| Increasing CPU throttling and rising latency | Inspect CPU limits, requests, and CPU required for actual load |
| Low CPU yet Pods stay Pending | Check total requests, allocatable capacity, taints/tolerations, affinity, and node Pod limits |
| OOMKilled or memory-related restarts | Inspect memory limits, working set, heap, cache, and memory growth over time |
| Pod evicted due to ephemeral storage | Check logs, writable layer, `emptyDir`, and node disk space |
| HPA not scaling as expected | Check metrics, CPU requests, target utilization, min/max replicas, and HPA events |
| Rollout leaves Pods Pending or impacts existing load | Recalculate capacity for `maxSurge`, readiness, and available replicas |
| Nodes frequently hit MemoryPressure or DiskPressure | Check total requests/limits, other workloads, and system reservations |

Consider sizing satisfactory only when the service maintains SLOs under target load and peak scenarios, incurs no unexpected OOMKilled or eviction events, keeps CPU throttling within acceptable bounds, schedules reliably, and scales accurately under HPA as load changes. After rollout, continue observing production in stages; production telemetry will refine staging assumptions.

## 6. Common Mistakes

- Copying requests/limits from another application despite differences in runtime, traffic patterns, and memory behavior.
- Picking requests based on averages, leaving configuration under-provisioned during peak hours.
- Setting CPU limits too low and then blaming latency on networking or databases without checking throttling.
- Setting memory limits right next to normal usage, ignoring startup, caching, GC, or large-payload processing.
- Measuring only the application container and forgetting sidecars, init containers, logs, and temporary storage.
- Using metrics from a brief benchmark to represent long operational cycles.
- Calculating total resources from current replicas while ignoring HPA `maxReplicas`, rolling updates, and node-failure headroom.
- Changing requests without re-evaluating HPA, since changing requests also alters CPU utilization calculations.

Sizing is an iterative cycle of measuring, estimating, testing, and tuning. Any change in application version, runtime, sidecars, traffic profile, data, or node configuration can shift resource demand. Keep records of metrics, test scenarios, and the rationale behind each request/limit choice so the next migration or capacity increase can be compared and adjusted on solid evidence.
