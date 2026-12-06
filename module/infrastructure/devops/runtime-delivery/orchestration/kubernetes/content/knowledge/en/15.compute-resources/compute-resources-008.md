# Measuring Real Demand to Size Application Resources

A Kubernetes Pod may run smoothly with tiny CPU and memory settings in a test environment, yet turn sluggish, hit `OOMKilled`, or fail to schedule in production. Conversely, setting `requests` too high makes the cluster look full while workloads barely use resources; careless `limits` can throttle CPU or kill processes upon touching memory caps. **Choosing the right resources is a measurement exercise driven by load and service-level objectives, not guessing a "big enough" pair of numbers.**

In the **Compute Resources** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, this lesson connects scheduling, Pods/Deployments, QoS, autoscaling, monitoring, and troubleshooting under **desired state and safe operations**. The goal is gathering real load evidence, turning metrics into initial `requests`/`limits`, validating them, and iterating rather than copying numbers across apps.

After this lesson, you will be able to:

- Distinguish **actual usage**, **CPU/memory requests**, **CPU/memory limits**, and **node allocatable**.
- Choose appropriate metrics: CPU usage, CPU throttling, memory working set/RSS, OOM, latency, throughput, queue depth, and retry/error rates.
- Design measurements covering startup, baseline load, peak load, sudden bursts, batch runs, and rollouts.
- Estimate resources from **distributions and variance**, incorporating headroom and cluster capacity bounds.
- Understand how resource measurements connect to HPA/VPA, ResourceQuota/LimitRange, scheduling requests, and runtime limits.
- Practice inspecting a Deployment's resources in a lab namespace and adjusting requests safely without generating destructive load.

## 1. Distinguish Four Commonly Confused Numbers

Kubernetes tracks CPU and memory through distinct concepts serving different purposes:

| Concept | Example | Who uses it? | Meaning |
| --- | --- | --- | --- |
| **Actual CPU usage** | `180m` at observation time | Monitoring, HPA, operators | CPU actually consumed by the container over the measurement interval |
| **CPU request** | `250m` | Scheduler and CPU-sharing weight under contention | Declared CPU for Pod placement and sharing weight |
| **CPU limit** | `1000m` | Container runtime/cgroups | Enforced average CPU ceiling per period; throttling can occur |
| **Node allocatable** | e.g., `3900m` on a 4-CPU node | Scheduler | Portion of node resources Kubernetes considers allocatable to Pods |

For memory:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Memory usage** | `300Mi` working set at a point in time | Observational metric; not necessarily an exact measure of non-reclaimable memory |
| **Memory request** | `384Mi` | Budget used by scheduler when placing Pods; factors into relative protection under node memory pressure |
| **Memory limit** | `512Mi` | Container memory ceiling; hitting it when kernel cannot reclaim enough memory can cause OOM kill |
| **Node memory allocatable** | e.g., `7Gi` | Scheduling budget after node-configured system reservations |

**CPU can be shared and time-sliced; memory behaves differently.** Exceeding a CPU limit normally slows execution via throttling, increasing latency without immediately killing the process. Exceeding a memory limit can trigger `OOMKilled`. Setting a memory request does not carve out an exclusive "physically locked RAM block" for that container.

### 1.1. CPU and Memory Units

CPU:

- `1000m = 1` Kubernetes CPU unit, generally corresponding to one logical CPU's capacity.
- `500m = 0.5` CPU; `100m = 0.1` CPU.
- `250m` does not mean "the Pod runs exclusively on 25% of one pinned core": the scheduler places Pods by request, while runtime shares and caps CPU via cgroups/policies.

Memory:

- `Mi` is mebibytes (base 1024); `Gi` is gibibytes.
- `M` and `G` are decimal units, distinct from `Mi`/`Gi`.
- Values such as `400m` for memory do not represent 400 MiB; lowercase `m` is a milli-unit and is easily misused on memory.

Container spec example:

```yaml
resources:
  requests:
    cpu: 250m
    memory: 384Mi
  limits:
    cpu: "1"
    memory: 512Mi
```

This is **not a "good config for every app"**; it merely shows syntax. Never copy example values into production without measuring your real workload.

### 1.2. Other Resource Bottlenecks

CPU and memory are central, yet real workloads also depend on:

- **Ephemeral storage**: logs, writable layers, disk-backed `emptyDir`, buffers, and temp files. Running low on node storage triggers eviction; `ephemeral-storage requests/limits` follow separate mechanics.
- **Network**: bandwidth, connections, retransmits, DNS, latency; CPU/memory requests do not guarantee network bandwidth.
- **Persistent storage**: IOPS/throughput/latency and PVC capacity; low CPU does not rule out storage bottlenecks.
- **GPUs/extended devices**: specialized resources managed via device plugins and scheduler, not inferred from CPU/memory metrics.

Slow application responses can stem from a database or disk I/O rather than **insufficient CPU**. Always correlate resource metrics with end-to-end system signals.

## 2. "Real Demand" Means Meeting SLOs Under Representative Load

Requests and limits cannot be picked from a single `kubectl top` reading when traffic is near zero. First define **what load the application must serve and at what service quality**.

### 2.1. Profile the Workload Before Measuring

| Question | Examples to record |
| --- | --- |
| Primary role? | Stateless HTTP API, queue worker, batch Job, cache, JVM service |
| SLO? | Target p95 HTTP latency, acceptable error rate |
| Baseline load? | Requests/sec or messages/sec during off-peak hours |
| Peak load? | Daily rush hours, promotions, month-end, backfills |
| Bursts? | Sudden multi-fold spikes and recovery intervals |
| Startup? | Time to load config, JIT, warm caches, connect DB, become Ready |
| Concurrency? | Open connections, worker/thread counts, batch sizes |
| Deployment? | Replica count, HPA, rolling updates, maxSurge, maxUnavailable |
| Dependencies? | Databases, message brokers, filesystems, third-party services |
| Platform? | Node architecture, OS, cgroups, kernel, runtime, CNI/CSI, quotas |

An **idle API Pod** using 15m CPU does not prove a 50m request suffices under traffic. A queue worker using 700m CPU during a backlog does not necessarily need a 700m CPU request if the true bottleneck is a downstream API.

### 2.2. Measure Across Multiple Windows

Collect data across:

1. **Cold start:** process launch, cache/JIT initialization, valid migrations before Ready.
2. **Steady state:** typical traffic sustained long enough for memory/cache/GC to stabilize.
3. **Peak:** real peak hours and controlled load tests.
4. **Burst:** brief spikes, measuring both CPU throttling and latency rather than average CPU alone.
5. **Failure/degradation:** slow DBs, retry storms, node contention, or network lag in test environments.
6. **Rollout/scale:** multiple Pods starting simultaneously, HPA scale-out, cold caches.

For applications with weekly/monthly cycles or batch schedules, observe **at least one window representative of that cycle**; never extrapolate production sizing from a few minutes in staging. Tag metrics with release/image digests to compare across code or runtime changes.

## 3. Metrics to Collect

### 3.1. CPU Metrics

| Metric/observation | Interpretation | Pitfall |
| --- | --- | --- |
| CPU usage over time | CPU consumption rate, typically from CPU-seconds counters | Long-window averages hide short spikes |
| Per-Pod/container CPU p50/p95/p99 | Demand distribution across chosen windows | "p95 CPU" is not automatically optimal for every SLO |
| CPU throttling periods/time | Container capped when requesting more CPU under limit/cgroup | Low usage may reflect throttling rather than low demand |
| CPU saturation/run queue | Are processes waiting on CPU? | Hard to infer without node/runtime metrics |
| Latency/throughput/errors | User-facing impact of CPU behavior | Higher latency can originate in other dependencies |
| GC/JIT, thread pools, event-loop lag | Runtime-specific behavior | Multithreaded processes differ from single-threaded ones |

CPU is best measured as the **rate of consumed CPU-time counters**, not raw cumulative counter values. For instance, consuming an average of 0.2 CPU-seconds per wall-clock second equates to roughly `200m`.

### 3.2. Memory Metrics

| Metric | Practical meaning | Interpretation limit |
| --- | --- | --- |
| `container_memory_working_set_bytes` | Estimate of active memory, excluding some reclaimable cache | Not a strict definition of "absolute minimum non-reclaimable memory" |
| RSS / anonymous memory | Process-bound memory; useful for spotting leaks | Excludes various caches/page memory depending on accounting |
| Container memory usage / cgroup stats | Total cgroup-accounted memory | May include caches; analyze by metric source |
| `OOMKilled` and exit code 137 when applicable | Signal of kernel/kubelet kill for memory or related termination | Exit code 137 alone **does not prove** OOM |
| GC heap/non-heap, runtime metrics | Especially vital for JVM/.NET/Node.js/Go | Heap cap differs from cgroup memory limit |
| Post-load and post-GC memory usage | Reveals cache retention/leaks or non-returning growth | Looking only at p95 can miss lethal spikes |

**Memory sizing must focus on peaks and upward drift over time.** If an app typically sits at 280Mi yet climbs to 490Mi before GC, a 400Mi limit causes OOM despite a "280Mi average."

### 3.3. Never Ignore Business and Application Metrics

If raising a CPU limit from 300m to 700m leaves p95 latency poor and DB wait high, the gain may be negligible. Combine:

- **Traffic:** requests/second, message throughput, worker count, backlog depth.
- **Quality:** p95/p99 latency, timeouts, 5xx errors, retry rates.
- **Dependencies:** DB pool waits, query latency, disk I/O, network latency.
- **Availability:** Ready Pods, restarts, `OOMKilled`, evictions, scheduling failures.
- **Cost/capacity:** total CPU/memory requests and node count required.

These also serve as baseline signals for HPA or non-CPU autoscaling.

## 4. Where to Get Data and How Reliable Is It?

### 4.1. `kubectl top` for Quick Checks

```bash
# Requires Metrics Server or a compatible metrics.k8s.io API
kubectl top nodes
kubectl -n compute-sizing-lab top pods
kubectl -n compute-sizing-lab top pod --containers
```

`kubectl top` typically displays CPU in millicores and memory in Mi. It gives a **near-current usage snapshot**, not historical time series or "full-day CPU peaks." Values depend on the metrics pipeline and scrape interval and may differ slightly from OS/runtime tools.

If it returns `Metrics API not available` or `error: Metrics API not available`, **it does not mean apps use zero CPU/memory**. The cluster may lack Metrics Server, the pipeline may not be ready, or RBAC denies access. Do not install cluster-wide add-ons on shared clusters without authorization.

### 4.2. Prometheus, cAdvisor, Kubelet, and Other Observability Tools

When a proper metrics stack exists, slice by **Pod, container, namespace, node, and release** with history. Example PromQL queries:

```promql
# Average CPU cores used by container nginx over 5 minutes
rate(container_cpu_usage_seconds_total{
  namespace="compute-sizing-lab",
  container="nginx"
}[5m])
```

```promql
# Working set bytes for container nginx
container_memory_working_set_bytes{
  namespace="compute-sizing-lab",
  container="nginx"
}
```

```promql
# Peak working set over 1 hour per metric series
max_over_time(container_memory_working_set_bytes{
  namespace="compute-sizing-lab",
  container="nginx"
}[1h])
```

```promql
# Ratio of CPU periods throttled, if these cgroup metrics are collected
rate(container_cpu_cfs_throttled_periods_total{
  namespace="compute-sizing-lab",
  container="nginx"
}[5m])
/
rate(container_cpu_cfs_periods_total{
  namespace="compute-sizing-lab",
  container="nginx"
}[5m])
```

**Not every cluster exposes these exact metrics or labels.** Kubelet versions, cgroup v1/v2, CRI, scrape pipelines, cardinality limits, and exporters can alter names/labels or omit metrics. Adapt queries to your stack and guard against divide-by-zero or missing series. A high throttled ratio must be read **alongside latency, CPU usage, and true demand**, never in isolation.

### 4.3. Using Logs and Events to Diagnose Bounds

```bash
kubectl -n compute-sizing-lab get pods -o wide
kubectl -n compute-sizing-lab describe deployment sizing-web
kubectl -n compute-sizing-lab get events \
  --sort-by=.metadata.creationTimestamp
```

In `describe pod`, inspect live requests/limits, scheduling events, `OOMKilled`, `Evicted`, or restarting containers. Recent CPU/memory metrics alone rarely explain an incident from yesterday; you need logs and retention-backed observability.

## 5. Designing Measurements Before Picking Requests and Limits

A structured measurement cycle can follow seven steps.

### Step 1 — Lock Down Baseline and Acceptance Criteria

Record:

- Image digest, Java/JVM/Node/Go runtime version, and GC/worker pool settings.
- Current container CPU/memory requests/limits, replica count, and node types.
- Target SLOs, typical/peak loads, error budgets, and downstream limits.
- Confounding factors: concurrent rollouts, CPU contention, cold caches, DB pool exhaustion, throttling.

Never compare two runs where one ran two replicas on an idle node and the other ran one replica on a saturated node without noting the difference.

### Step 2 — Build a Realistic Load Mix

Request mixes should reflect **real endpoint ratios and payload sizes**, not endless `GET /health` calls. For batch jobs, mimic realistic data volumes and queue depths. Avoid generating billable transactions or real emails during load tests.

### Step 3 — Collect Per-Pod and Per-Container Data

Track CPU/memory per container, Ready Pods, restarts/OOMs, throughput, latency, errors, and dependencies. If Pods include sidecars/agents, never measure only the app container while ignoring sidecars and overhead at the Pod/node level.

### Step 4 — Step Up Load Incrementally

Example:

```text
Idle / baseline → 25% target → 50% → 75% → 100% target
                                → controlled burst above target if permitted
```

Hold each step long enough for GC, caches, connection pools, and queues to settle. Abort tests upon hitting agreed safety guardrails (errors, latency, DB saturation, CPU/memory/node pressure). Never "load test until production crashes."

### Step 5 — Record Peaks and Recovery Times

Capture **CPU usage**, **throttling**, **memory peaks**, **OOMs**, **p95/p99 latency**, **queue backlogs**, and behavior as load returns to baseline. For memory, capture startup spikes and large-payload handling, not only post-warmup distributions.

### Step 6 — Test Candidate Configurations

Apply candidate requests/limits, deploy a fresh test revision (updating the Pod template), rerun the **identical workload**, and compare SLOs. Do not raise requests reflexively simply because usage frequently approaches the request: CPU requests are not hard caps; check latency, contention, and HPA behavior.

### Step 7 — Re-Verify After Release

Metrics shift under live traffic, different node placements, and new code releases. Resource sizing is therefore a **continuous loop: measure → decide → deploy → verify → refine**, not a one-time task.

## 6. Estimating CPU Requests From Measured Data

Suppose a stateless API runs two replicas on identical node types. Under representative load, each container yields these illustrative metrics:

| Per-container metric | Hypothetical observation |
| --- | ---: |
| 1-minute window median CPU | 90m |
| 1-minute window p95 CPU | 180m |
| 1-minute window p99 CPU | 350m |
| Brief peak observed in test | 470m |
| p95 latency at target throughput | 110 ms |
| CPU throttling under load | Present when limit is low |

A **candidate configuration to validate**, not a mandatory formula:

```yaml
resources:
  requests:
    cpu: 250m
  limits:
    cpu: "1"
```

Rationale for testing `250m`: it sits slightly above the 1-minute p95 CPU with margin, without reserving capacity for every tiny transient spike. Still, this configuration is only sound if tests confirm SLOs hold and scaling works as traffic grows.

**Ask yourself:**

1. If multiple Pods land on the same node, does CPU contention degrade p95/p99 latency?
2. Is HPA enabled? Under CPU utilization mode, requests directly change the denominator.
3. Is the app latency-sensitive or does GC/JIT need CPU burst headroom?
4. Does CPU limit throttling hit before reaching target throughput?
5. Does the cluster have enough allocatable CPU for minimum replicas plus rollout surge?

No rule like "CPU request = average CPU usage × 2" fits every workload. Some apps prioritize packing efficiency and horizontal scaling, while others need highly stable per-Pod latency.

### 6.1. CPU Request Is a Scheduler Budget, Not a Hard Cap

If a container declares `requests.cpu: 250m` with **no CPU limit**, it can consume above 250m whenever the node has spare CPU. With `limits.cpu: 1000m`, the runtime enforces roughly 1 CPU across CFS/cgroup periods; multithreaded apps can still hit throttling when bursting.

During CPU contention on a node, requests influence relative CPU allocation shares; containers with higher requests receive larger weights, though exact throughput is never guaranteed.

### 6.2. When to Consider Omitting CPU Limits

For latency-sensitive workloads, CPU limits can slow brief bursts even when nodes have spare capacity. Some organizations allow setting a **CPU request without a CPU limit**, paired with quotas, node isolation, monitoring, and autoscaling.

This is **not universally safe across every environment**: check ResourceQuota/LimitRange rules, noisy-neighbor risk, and node resource distribution. Base decisions on throttling data and SLOs rather than asserting "always set limits" or "always omit limits."

## 7. Estimating Memory Request/Limit and Avoiding OOMKilled

Suppose a batch service container yields these illustrative measurements:

| Metric | Hypothetical value |
| --- | ---: |
| Steady working set | 220–280Mi |
| p95 working set | 310Mi |
| Peak on startup / large payloads | 360Mi |
| Post-GC / cache eviction drop | Drops back around 250Mi |
| Memory grows with concurrent requests | Yes |

An initial candidate to test:

```yaml
resources:
  requests:
    memory: 384Mi
  limits:
    memory: 512Mi
```

`384Mi` sits slightly above the observed `360Mi` peak, and the `512Mi` limit adds margin. **This is still insufficient proof** if production peaks run higher, memory leaks emerge after several days, or cgroup memory usage exceeds working set.

### 7.1. Why Memory Sizing Differs From CPU Sizing

**CPU scarcity slows things down temporarily; memory scarcity can kill the process.** Memory sizing therefore requires:

- Inspecting **high peaks**, not only median/p95.
- Leaving buffer for variations in concurrent requests, payload sizes, and caches.
- Accounting for runtime heap, thread stacks, native allocations, memory-mapped files, and page cache.
- Tracking growth trends across uptime to catch memory leaks.
- Keeping requests/limits aligned with node memory capacity and namespace policies.

For JVMs, never assume "a 400Mi Java heap means a 400Mi memory limit suffices": heap is only part of cgroup memory, alongside metaspace, JIT, direct buffers, thread stacks, and native libraries. Size the heap inside the container memory budget, test under GC pressure, and measure real RSS/working set.

### 7.2. `OOMKilled` Differs From `Evicted`

| Scenario | Where it happens | Signal |
| --- | --- | --- |
| Exceeding container memory limit | cgroup/runtime/kernel | `Last State: Terminated` with `Reason: OOMKilled` when reported |
| Node low on memory and kubelet must reclaim | Node pressure/eviction manager | Pod may be `Evicted`; Events reflect memory pressure |
| Process exits due to exception | Inside application | App exit code/logs; not necessarily OOM |
| Container terminated for rollout/liveness | Kubelet/controller lifecycle | Events, `lastState`; exit code alone is inconclusive |

**Exit code 137 alone does not confirm `OOMKilled`**: it can simply indicate `SIGKILL` for another reason. Verify with `Reason`, Events, memory metrics, and runtime details.

### 7.3. QoS Class and Eviction Risk

In the standard container-level resource model:

- **`Guaranteed`**: all containers declare equal CPU/memory requests and limits per resource matching Kubernetes criteria.
- **`BestEffort`**: no eligible CPU/memory requests/limits declared.
- **`Burstable`**: everything else.

QoS shapes priority when nodes run short on memory, yet **it is no shield against OOM** if a container breaches its own memory limit. In clusters supporting newer Pod-level resource features, check exact version rules and schemas.

Never set an artificially tight memory limit just to force a "pretty" QoS class. Prioritize real demand and OOM/eviction alerts.

## 8. The Scheduler Checks Requests, Not Simply "Free CPU" Directly

When placing a Pod, the scheduler evaluates nodes using resource requests and scheduling constraints. It **does not simply read `kubectl top node` and pick whichever node shows the lowest CPU usage**.

Illustrative node:

| Item | CPU | Memory |
| --- | ---: | ---: |
| Node capacity | 4 CPU | 8Gi |
| Node allocatable (after reserves) | 3900m | 7Gi |
| Requests of already-placed Pods | 3400m | 6Gi |
| Remaining arithmetic request budget | 500m | 1Gi |

A new Pod with `requests.cpu: 700m` will not satisfy CPU requests on this node, **even if monitoring shows current CPU usage at only 500m**. Conversely, a Pod requesting 100m can schedule even if other Pods' actual CPU usage spikes right afterward at runtime.

### 8.1. Node Allocatable Differs From Capacity

`Capacity` is the hardware/logical resource reported by the node. `Allocatable` is the slice left for Pods after kubelet and system reservations per configuration. Real capacity planning must also include:

- DaemonSet Pods on every node (e.g., logging/monitoring/CNI/CSI).
- CPU/memory overhead of sidecars and Pod sandboxes when applicable.
- Init container requests using effective request rules (not blindly summing every sequential init container with concurrent app containers).
- Pod overhead via RuntimeClass if configured.
- Node affinity, taints, topology spread, anti-affinity, PV topology, pod-count caps, and quotas.
- `maxSurge`/`maxUnavailable` during Deployment rolling updates, which temporarily raise replica counts above steady state.

**Simple multiplication** `2 replicas × per-container request` is only a starting point. With multi-container/init Pods, compute the true effective request evaluated by the scheduler.

### 8.2. Overly High Requests Have a Cost

- The scheduler reports `Insufficient cpu` / `Insufficient memory` and Pods stay `Pending`.
- Node autoscalers may add nodes, raising infrastructure cost despite low actual CPU usage.
- Rollouts stall with no room for surge Pods.
- CPU-utilization HPA reacts differently when requests shift.

Yet **overly low requests** are not free either: the scheduler packs too many Pods per node, causing CPU contention or memory pressure as traffic climbs. Aim to **predict demand accurately for SLOs and variance**, not force every request down to idle usage.

## 9. How HPA, VPA, and ResourceQuota Interact With Sizing

### 9.1. HPA CPU Utilization Uses Request as Denominator

For **CPU utilization** HPA, utilization is normally computed from CPU usage divided by the CPU request of relevant containers/Pods. Example:

```text
Measured CPU usage = 200m
CPU request        = 250m
CPU utilization    = 80% of request

If CPU request changes to 500m while workload/usage stays unchanged:
CPU utilization    = 40% of request
```

Changing requests can therefore **alter HPA scaling even when traffic is constant**. HPA also applies tolerances, stabilization windows, replica math, and handling of missing/unready Pods; never predict exact replicas from a single division alone.

**Before raising requests to resolve Pending Pods, check whether HPA** uses CPU utilization and adjust targets or verify scaling behavior accordingly.

### 9.2. VPA Suggests Sizing From History

When installed and configured, **Vertical Pod Autoscaler (VPA)** observes usage and recommends container requests; depending on mode, it can also update requests by recreating Pods or via cluster-supported in-place resizing.

VPA **is not built into every cluster** and must be installed and authorized by administrators. Historical recommendations can miss rare events, upcoming traffic shifts, or SLO requirements. Never treat a recommended number as "absolute truth" without validation.

When CPU/memory HPA runs alongside VPA updating the same resources, the two control loops can collide. Design compatible scaling metrics or run VPA in recommendation-only mode for review rather than enabling unattended auto-resizing on sensitive workloads.

### 9.3. LimitRange, ResourceQuota, and Namespace Policies

- **LimitRange** sets default/min/max requests/limits per container/Pod in a namespace, injecting values even when manifests omit `resources`.
- **ResourceQuota** caps total requests/limits, object counts, or other resources within a namespace.
- Admission policies can reject workloads missing compliant resource declarations.

```bash
kubectl -n compute-sizing-lab get limitranges
kubectl -n compute-sizing-lab get resourcequotas
kubectl -n compute-sizing-lab describe resourcequota
```

Running `describe resourcequota` in a namespace without a ResourceQuota simply reports no resources found; that is not a sizing failure. **Always read the live Pod's API-stored resources**, not only the source manifest, to spot policy defaults or mutations.

## 10. Safe Practice: Inspect a Deployment and Adjust Requests Safely

This lab deploys a 2-replica nginx Deployment and Service in an isolated namespace, then inspects requests, limits, scheduling, and CPU/memory usage if Metrics Server is present. **Do not generate heavy load, induce OOM, or exhaust node resources.** This lab teaches the inspection workflow; idle nginx data cannot size a real production app.

**Prerequisites:** a learning cluster, `kubectl` with the right context, permissions to create namespaces/Deployments/Services/Pods and read Events/logs, and nodes able to pull `nginx:stable-alpine`. Clusters enforcing Pod Security Restricted block root containers or port 80; in that case use an unprivileged image/manifest matching policy rather than disabling cluster security.

### 10.1. Create the Lab Namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace compute-sizing-lab
kubectl auth can-i create deployments.apps -n compute-sizing-lab
kubectl auth can-i create services -n compute-sizing-lab
kubectl auth can-i list pods -n compute-sizing-lab
```

If the namespace already exists or belongs to others, pick an authorized private lab name and update it consistently in commands. Never apply test resources to production namespaces.

### 10.2. Save Manifest `sizing-web.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sizing-web
  labels:
    app: sizing-web
spec:
  replicas: 2
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: sizing-web
  template:
    metadata:
      labels:
        app: sizing-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 15
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: sizing-web
spec:
  type: ClusterIP
  selector:
    app: sizing-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Explanation:**

1. Two replicas let you observe requests across two Pods and how the Deployment controller maintains count.
2. Each container sets `requests.cpu: 50m`, `requests.memory: 64Mi` as initial scheduler budget, with higher CPU/memory limits.
3. `readinessProbe` checks that nginx serves the default page before marking Ready.
4. `livenessProbe` checks basic nginx responsiveness without external database dependencies.
5. `Service` matches the Pod template labels via selector; it generates no load on its own.

Resource numbers are purely illustrative for reading/editing config, **not recommendations for every web server**. Image tags can drift; production should pin reviewed digests.

### 10.3. Apply and Inspect Pods/Deployment

```bash
kubectl -n compute-sizing-lab apply --dry-run=server -f sizing-web.yaml
kubectl -n compute-sizing-lab apply -f sizing-web.yaml
kubectl -n compute-sizing-lab rollout status deployment/sizing-web --timeout=180s

kubectl -n compute-sizing-lab get deployment,replicaset,pods -o wide
kubectl -n compute-sizing-lab describe deployment sizing-web
kubectl -n compute-sizing-lab get pods -l app=sizing-web -o wide
```

In a fresh namespace on a cluster with capacity, the Deployment creates one ReplicaSet and two Pods. If `rollout status` times out, check Events, scheduling, image pulls, and readiness before analyzing sizing.

### 10.4. Inspect Actual Stored Resources

```bash
# Request/limit in Deployment Pod template
kubectl -n compute-sizing-lab get deployment sizing-web \
  -o jsonpath='{.spec.template.spec.containers[0].resources}{"\n"}'

# Live Pods may reflect admission defaults or mutations
kubectl -n compute-sizing-lab get pods -l app=sizing-web -o yaml

# Total requests and allocation state on nodes (if permitted)
kubectl describe nodes
```

Pay close attention to `Allocated resources` and `Allocatable` in `describe nodes`. Reading nodes requires node permissions; if `Forbidden`, rely on Pod/Deployment data without requesting `cluster-admin` to continue the lab.

### 10.5. Measure Instantaneous Usage if Metrics Server Exists

```bash
kubectl top nodes
kubectl -n compute-sizing-lab top pod -l app=sizing-web --containers
```

Compare requests/limits against observed usage. Hypothetical example:

```text
POD                            CONTAINER   CPU(cores)   MEMORY(bytes)
sizing-web-xxxxx-aaa           nginx       2m           8Mi
sizing-web-xxxxx-bbb           nginx       1m           9Mi
```

**This merely illustrates idle nginx.** It does not prove a 2m CPU request or 10Mi memory request works under traffic. If `kubectl top` returns no data, do not install unauthorized add-ons; you can still inspect requests/limits and Events.

### 10.6. Send a Few Harmless Requests

Open local access to the Service:

```bash
kubectl -n compute-sizing-lab port-forward service/sizing-web 8080:80
```

In **another terminal** (e.g., Bash with `curl`), send a bounded batch of requests:

```bash
curl -fsS http://127.0.0.1:8080/ > /dev/null

# Only 20 requests, 1 second apart; not a stress test
for i in $(seq 1 20); do
  curl -fsS http://127.0.0.1:8080/ > /dev/null
  sleep 1
done
```

On PowerShell instead of Bash, adapt loop syntax and output redirection accordingly. Stop `port-forward` with `Ctrl+C` afterward. With light traffic, CPU metrics may stay tiny; that is expected. **Never treat 20 requests as a capacity benchmark.** Real performance tests require proper load generators, representative data, and abort thresholds.

### 10.7. Update CPU/Memory Requests and Observe Rollout

In the lab namespace, update to candidate requests:

```bash
kubectl -n compute-sizing-lab set resources deployment/sizing-web \
  --containers=nginx \
  --requests=cpu=100m,memory=96Mi \
  --limits=cpu=500m,memory=192Mi

kubectl -n compute-sizing-lab rollout status deployment/sizing-web --timeout=180s
kubectl -n compute-sizing-lab rollout history deployment/sizing-web

kubectl -n compute-sizing-lab get deployment sizing-web \
  -o jsonpath='{.spec.template.spec.containers[0].resources}{"\n"}'
kubectl -n compute-sizing-lab get pods -l app=sizing-web -o wide
```

Modifying `resources` in the Pod template updates the template, so the Deployment rolls out new Pods. **Raising requests does not automatically increase CPU usage**: without more load, nginx may remain at 1–2m. Yet the scheduler now budgets `100m/96Mi` per new Pod, requiring more request capacity from the cluster.

In production, apply changes through GitOps/managed manifests rather than ad-hoc edits that cause Git-to-cluster drift. If a rollout fails, inspect Pod Events and consider rolling back:

```bash
# Use only if you need to roll back the lab change
kubectl -n compute-sizing-lab rollout undo deployment/sizing-web
kubectl -n compute-sizing-lab rollout status deployment/sizing-web --timeout=180s
```

### 10.8. Cleanup

```bash
kubectl -n compute-sizing-lab delete -f sizing-web.yaml
```

Delete the namespace only if you created it yourself and verified it holds no other users' resources or data:

```bash
kubectl delete namespace compute-sizing-lab
```

## 11. Sizing for Multiple Replicas and Rollouts

Suppose a production app needs **4 replicas**, each single-container Pod using candidate requests:

```yaml
requests:
  cpu: 250m
  memory: 384Mi
```

Minimum total requests for the four app containers alone by multiplication:

```text
CPU:    4 × 250m = 1000m = 1 CPU
Memory: 4 × 384Mi = 1536Mi = 1.5Gi
```

If the Deployment strategy allows `maxSurge: 1`, during rollout the cluster may need to hold **one extra new Pod**, corresponding to:

```text
CPU for 5 app containers:    5 × 250m = 1250m
Memory for 5 app containers: 5 × 384Mi = 1920Mi
```

This is purely the app subtotal **before** adding sidecars, init containers, Pod overhead, DaemonSets, kube/system reserved, quotas, and topology constraints. It does not prove one node holds that exact amount or that all Pods land on a single node.

### 11.1. Aggregate Peaks Do Not Always Equal the Sum of Individual Peaks

If four replicas serve relatively independent requests, their CPU peaks may not align simultaneously. However, during promotions, synchronized crons/batches, or cold caches after rollouts, peaks can become **strongly correlated**. Therefore:

- Measure **aggregate CPU/memory over time** alongside per-Pod distributions.
- Check Pod imbalance: one Pod holding more sticky connections or one heavier partition worker.
- Test losing one replica/node to verify the remaining three replicas still meet SLOs.
- Never mechanically multiply per-Pod p95 and assume it equals the aggregate p95 distribution.

### 11.2. HPA, Cluster Autoscaler, and Scale-Out Latency

Adding replicas is never instant: HPA needs metrics, the controller reconciles, the scheduler finds a node, and kubelet starts containers. If Cluster Autoscaler must add a node, provisioning takes even longer. Applications with slow cache warm-up need **spare headroom** to absorb traffic while scaling out.

Right-sized requests also make autoscaling cost-effective: inflated requests reduce bin-packing density per node and inflate bills, while undersized requests risk node pressure during rapid traffic surges. Sizing balances **cost, latency, availability, and risk**.

## 12. Distinguishing Symptoms to Avoid "Treating the Wrong Disease"

| Symptom | Do not jump to this conclusion | Verify instead |
| --- | --- | --- |
| Low CPU usage yet high p95 latency | "Not CPU-bound, so unrelated to resources" | CPU throttling, run queue, I/O wait, DB pool, contention |
| CPU usage near CPU request | "Container is about to be killed" | CPU request is not a hard cap; check actual limit, throttling, and SLO |
| CPU usage hits limit, latency climbs | "Just add more replicas" | Throttling, per-request bottleneck, HPA, load balancing |
| Memory working set usually below limit yet `OOMKilled` | "OOM wasn't about memory" | Spikes between scrapes, RSS/cache, heap/native memory, cgroup OOM |
| Pod Pending and `Insufficient cpu` | "Node CPU usage is too high" | Scheduler compares request vs. allocatable and committed requests |
| Pod Evicted | "Container definitely exceeded its memory limit" | Node-level memory/disk pressure, QoS, eviction Events |
| Job runs slow yet CPU is low | "Raising CPU request will speed it up" | Network/IO/locks/downstream, queue backlog, concurrency |
| Edited requests and HPA scales differently | "HPA is broken" | CPU utilization denominator is request; check stabilization and missing metrics |
| Added nodes yet Pods stay Pending | "Autoscaler failed" | Taints, affinity, quotas, PVC topology, max-node caps |
| `kubectl top` shows no data | "Pods use zero CPU" | Metrics Server/API/RBAC/telemetry unavailable |
| Pod OOMs after image upgrade | "Just raise limit indefinitely" | Memory regression, GC/native leak, payload/concurrency change |
| CPU p95 healthy yet error rate rises | "Resources are fine, unrelated to load" | Burst throttling, dependency saturation, queues, downstream timeouts |

### 12.1. Layered Debugging Command Set

```bash
kubectl config current-context
kubectl -n compute-sizing-lab get deployments,pods -o wide
kubectl -n compute-sizing-lab describe deployment sizing-web
kubectl -n compute-sizing-lab get events \
  --sort-by=.metadata.creationTimestamp

# Resources from template and live Pods
kubectl -n compute-sizing-lab get deployment sizing-web \
  -o jsonpath='{.spec.template.spec.containers[0].resources}{"\n"}'
kubectl -n compute-sizing-lab get pods -l app=sizing-web -o yaml

# If Metrics Server has data and you have permissions:
kubectl -n compute-sizing-lab top pod -l app=sizing-web --containers
```

For a restarting Pod, obtain its name from `get pods`:

```bash
# Replace POD_NAME with the actual Pod name
kubectl -n compute-sizing-lab describe pod POD_NAME
kubectl -n compute-sizing-lab logs POD_NAME -c nginx --previous
```

`--previous` returns data only if a prior container existed and the runtime still retains its logs. Logs alone rarely explain every OOM; prioritize `Last State`, Events, and historical metrics.

### 12.2. Analyzing Three Scenarios

**Scenario A — CPU usage 120m, request 100m, limit 500m.** Usage exceeding request is not an error; the container can utilize spare CPU. Check contention, SLOs, HPA, and quotas before deciding whether to raise the request.

**Scenario B — CPU request 2 CPUs yet Pod stays Pending on a small cluster.** The scheduler needs a node satisfying effective requests and other constraints. If tests show the app only needs 200m at target load, 2 CPUs may be oversized; yet lower requests only after checking peaks, OOM, bursts, and SLO impact. Never force placement by deleting policies.

**Scenario C — Memory request 256Mi, limit 300Mi; typical usage 230Mi yet `OOMKilled` at end of day.** A batch/JVM/native memory spike or leak missed by brief snapshots may be occurring. Collect time-series metrics, reproduce the workload, measure peaks, set limits with headroom, and investigate memory growth instead of endlessly raising limits.

## 13. Recommended Process for Resource Decisions

A resource review record should capture evidence and decisions:

| Item | Example record |
| --- | --- |
| Workload/release | `checkout-api`, image digest, and prod-like staging env |
| SLO | Approved p95 latency and error budget |
| Test load | Steady, peak, burst, requests/s, replica count |
| Measured metrics | CPU rate, throttling, memory peaks, OOM, queues, latency |
| Prior configuration | Per-container CPU/mem requests and limits |
| Proposed configuration | Candidate requests/limits with rationale |
| Scheduler impact | Total requests, node allocatable, surge, quotas |
| Autoscaling | HPA/VPA policies, impact of request changes |
| Verification checks | SLOs met, no abnormal OOMs/restarts, clean rollout |
| Recovery plan | Manifest revert, `rollout undo`, or prior release |

### 13.1. Pre-Production Review Checklist

1. **Representative load:** never size from idle Pods, one metric snapshot, or a laptop.
2. **Distribution data:** CPU p50/p95/p99 and bursts; memory peaks/trends and runtime stats.
3. **SLO data:** throughput, latency, errors, queue/backlog, dependency health.
4. **Separate request from limit:** never assume request caps CPU or memory limit is merely advisory.
5. **Check QoS/eviction:** memory limits, headroom, node pressure, and OOM history.
6. **Account for Pod and cluster:** multi-container, init, DaemonSets, quotas, node allocatable, and rollout surge.
7. **Coordinate HPA/VPA:** adjust utilization denominators and verify scaling behavior.
8. **Track non-CPU/memory resources:** disk/ephemeral storage, network, volume IOPS, devices.
9. **Controlled rollout:** change Pod templates via GitOps/CI, monitor rollout, metrics, and rollback path.
10. **Schedule re-reviews:** after major releases, node-type changes, traffic growth, or throttling/OOM incidents.
11. **Respect security policies:** never delete ResourceQuota/LimitRange or run stress tests on production to "measure numbers."
12. **Document uncertainty:** sample sizes, measurement windows, rare peaks, and test limitations.

## 14. Self-Check Questions

1. How does CPU request differ from CPU usage and CPU limit? Can CPU usage exceed the request?
2. Why might the scheduler reject a Pod requesting `700m` even when `kubectl top node` shows low CPU usage?
3. Why does a memory request not prevent a container from being `OOMKilled` when exceeding its memory limit?
4. What fraction of a CPU is `250m`? How does `Mi` differ from `M`?
5. When sizing an API, why is testing only `/health` insufficient?
6. Which metrics help separate CPU-limit throttling from database-induced app slowness?
7. Why is p95 memory working set insufficient to pick a limit for apps with GC spikes or large batches?
8. How do `OOMKilled` and `Evicted` differ in trigger conditions and Kubernetes evidence?
9. How does HPA CPU utilization change if usage remains 200m while CPU request rises from 250m to 500m?
10. Is VPA available on every cluster? When should you be cautious combining VPA with HPA?
11. Why can raising requests increase cluster costs even though actual usage does not change?
12. With 4 replicas each requesting `250m` CPU and `384Mi` RAM, estimate total main-container requests. What changes during a rollout with `maxSurge: 1`?
13. Why does raising a CPU limit not guarantee better latency if the system is bottlenecked on I/O or downstream APIs?
14. How do you ensure a resource change causes no SLO regression when production traffic differs from staging?

**Answer hints:** (1) Request is scheduling/sharing budget; usage is actual measurement; limit is runtime cap; usage can exceed request. (2) Scheduler compares requests against allocatable and assigned requests, not instantaneous usage. (3) Exceeding memory limit can OOM despite high requests. (4) 0.25 CPU; Mi is binary, M is decimal. (5) Traffic, payloads, code paths, and dependencies differ. (6) CPU throttling, usage, latency, DB/queue wait. (7) Rare peaks, native memory, and drift can exceed p95. (8) OOM is container/cgroup-level, eviction is node pressure; check Reason/Events. (9) From 80% down to 40% of request. (10) No; requires installation and aligned metrics/policies to avoid conflicting control loops. (11) Fewer Pods pack per node; autoscaler may provision more nodes. (12) 1000m CPU, 1536Mi RAM for 4 containers; 5 containers may need 1250m/1920Mi before overhead. (13) The bottleneck is not CPU. (14) Re-measure under representative load, controlled rollout, canaries/metrics, and keep a rollback plan.

**Key Takeaways:** **Never pick CPU/memory requests and limits solely from "current usage."** Start with **workload + SLOs**, measure **CPU/throttling, memory peaks/OOM, and performance under load**, then select **requests for scheduling and limits for runtime**, verify effects on **replicas/HPA/node capacity/rollouts**, and keep observing post-release. Good sizing is a **continuous data-driven workflow**, not a fixed set of numbers copied across every app.
