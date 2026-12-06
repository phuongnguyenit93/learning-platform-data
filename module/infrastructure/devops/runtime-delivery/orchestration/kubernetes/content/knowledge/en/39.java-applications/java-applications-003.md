# Impact of CPU, Threading, and Startup Time on Choosing Requests and Limits

When deploying a Java application on Kubernetes, setting `resources.requests.cpu: 250m` or `resources.limits.cpu: "1"` changes far more than a number in a manifest. **CPU request** influences Pod schedulability and CPU sharing weights when a node experiences contention; **CPU limit** enforces a kernel-level usage ceiling that can cause *CPU throttling*. Meanwhile, the JVM automatically selects GC/JIT thread counts and Java libraries may size thread pools based on the CPU count they observe. Those choices directly affect throughput, p95/p99 latency, and *cold start* duration.

This lesson is part of the **Java Applications** chapter in the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. The module covers Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling, emphasizing **desired state** and **safe operations**. Here, we use scheduler, cgroup, JVM, and readiness models to make evidence-based request/limit choices, test scalability, and diagnose Java workloads under load—rather than copying a fixed CPU configuration across every app.

## 1. Two Different Decisions: Request and Limit

Kubernetes declares resources **per container** in a Pod under `spec.containers[].resources`. For CPU, `1000m` (millicpu) equals **1 CPU** in Kubernetes compute representation; `500m` represents half a CPU in terms of average usage capacity. It does not necessarily map to a fixed physical core or an exclusively pinned CPU.

| Attribute | Primary mechanism | Does NOT mean |
| --- | --- | --- |
| `requests.cpu` | Scheduler sums requests to check whether a node has enough **unrequested allocatable CPU**; at runtime, requests influence CPU share weights under contention | That CPU is always reserved idle at the request level; that the container is capped at the request; or that physical cores are dedicated in every setup |
| `limits.cpu` | Container CPU usage over time is capped by cgroup quota (typically via CFS bandwidth control) | That the container always receives full limit CPU; that Java thread count is capped; or that low latency is guaranteed |
| No `limits.cpu` set | No container-level quota ceiling, though still bounded by real node CPU and cgroup/sharing mechanisms | That the container gets infinite CPU or cannot affect other Pods |
| No `requests.cpu` set | Scheduler may account for zero CPU request from the container spec; admission/LimitRange may inject defaults | That the workload gets sensible CPU or that HPA can always compute utilization |

Example:

```yaml
resources:
  requests:
    cpu: "750m"
    memory: "512Mi"
  limits:
    cpu: "2"
    memory: "1Gi"
```

This snippet belongs under **a container** in a Pod template, not a complete manifest. The scheduler counts **0.75 CPU** when placing the Pod; when CPU is available, the container may burst **up to about 2 CPUs** under its quota limit despite a 0.75 request. If nodes are already packed with Pods whose requests fill allocatable capacity, a Pod can stay `Pending` even when live node CPU utilization looks low. That is expected behavior: the scheduler plans primarily on **requests vs. allocatable capacity**, not instantaneous utilization alone.

### Illustrating CPU Time and Throttling

Suppose a container has `limits.cpu: 500m` and multiple threads want CPU simultaneously. Intuitively, the quota allows the container to consume on average about **0.5 CPU-seconds per 1 second of wall-clock time**. Quotas are typically enforced over small scheduling periods, so a container can burn through its allowance early in a period and be suspended for the remainder. Incoming requests then **wait** even if the node has idle CPU capacity.

```mermaid
flowchart LR
    A[Many concurrent HTTP requests] --> B[Java worker threads]
    B --> C[JVM/JIT/GC also need CPU]
    C --> D{Cgroup CPU quota remaining?}
    D -->|Yes| E[Threads keep running]
    D -->|No| F[CPU throttling, wait for next quota period]
    F --> G[Response latency rises, queues build up]
    E --> H[Processing completes]
```

A CPU ceiling does not directly force the JVM to "create fewer threads". A process can have hundreds of threads with only a subset *runnable* and competing for CPU. Having more runnable threads than available CPU causes contention, context switching, and queuing; a low quota amplifies this effect. In particular, **p99 latency** can degrade well before average CPU utilization looks alarming.

### An Exception to Know: CPU Manager

In clusters using **CPU Manager `static` policy**, containers in a `Guaranteed` QoS Pod requesting an appropriate **integer CPU count** may be assigned exclusive CPUs subject to kubelet conditions. This is a specialized configuration for CPU-sensitive workloads and should not be inferred from a standalone `requests.cpu: "1"`. For a Pod to achieve `Guaranteed` QoS, every container must specify both requests and limits for **both CPU and memory**, with requests equal to limits for each. CPU pinning, NUMA, and topology must then be verified against actual node policy rather than assumed as default behavior for Java Deployments.

## 2. Why Is Java Especially Sensitive to Container-Visible CPU?

A Java application consumes CPU from many sources beyond request business logic:

| Activity source | When does it consume CPU? | Sizing impact |
| --- | --- | --- |
| HTTP/request processing | JSON parse/serialize, validation, encoding, business logic, templating | Scales with load, concurrency, and payload size |
| Garbage collection (GC) | Reclaiming memory, scanning objects, concurrent/parallel GC work | Can create CPU bursts and increase pauses or latency under tight quotas |
| JIT compiler | Profiling and compiling hot methods during warm-up | Elevated CPU during startup or shifting traffic patterns |
| Class loading/framework init | Class scanning, dependency injection, proxy generation, reflection | CPU spikes at startup, affecting startup/readiness probes |
| Thread pools | Executors, servlet workers, Kafka consumers, schedulers, ForkJoinPool, Netty event loops | Too many simultaneously runnable threads can exceed real CPU capacity |
| TLS/compression/crypto | Handshakes, compression/decompression, signing/verification | Adds CPU overhead at the transport layer even for simple business logic |
| Logging and serialization | Formatting messages, writing logs, tracing | Can consume unexpected CPU, especially during incidents |

### `Runtime.availableProcessors()` and JVM Container Awareness

Modern JDKs implement **container awareness** to read cgroup limits and CPU sets when determining available processors for the JVM. The value returned by `Runtime.getRuntime().availableProcessors()` can influence:

- The number of GC or JIT compiler threads chosen by JVM ergonomics.
- Default sizing for executors, `ForkJoinPool.commonPool`, parallel streams, or library event-loop/worker pools.
- Auto-configured CPU-scaled settings in frameworks, web servers, database clients, and job schedulers.

**Do not assume** every JDK 8/11/17/21 or JVM distribution applies the same algorithm for CPU limits, CPU requests, cgroup v1/v2, and cpusets. Container support evolved across JDK releases and updates; older JDKs may see host CPUs rather than container resources, while newer ones may derive counts from different cgroup constraints. Verify the **actual JDK build inside the running image**, not just the major version number.

```java
public final class CpuView {
    public static void main(String[] args) {
        int processors = Runtime.getRuntime().availableProcessors();
        System.out.println("JVM availableProcessors=" + processors);
        System.out.println("ForkJoin common parallelism="
            + java.util.concurrent.ForkJoinPool.getCommonPoolParallelism());
    }
}
```

This Java snippet is illustrative: `availableProcessors()` is a value the JVM uses for internal decisions—it is **not a CPU utilization metric**, nor does it prove the application can sustain that much CPU without throttling.

To inspect container awareness in a running JVM, use tools supported by your image/JDK:

```bash
# In a container with java on a JDK supporting this flag:
java -XshowSettings:system -version

# On a JDK image with jcmd and permission to attach to the Java process:
jcmd 1 VM.info
jcmd 1 VM.flags
```

`jcmd` is typically **absent in JRE/distroless images**, and the JVM PID is not always `1`. `-XshowSettings:system` is also version-dependent; if unavailable, use alternative observability signals. Do not attach debuggers or trigger CPU-heavy JVM diagnostics during live production overload without assessing the impact.

### Should You Set `-XX:ActiveProcessorCount`?

Some HotSpot JVMs support `-XX:ActiveProcessorCount=N` to **override the processor count the JVM uses for internal ergonomics**, for example:

```bash
# Illustrative when measured and ergonomics tuning is genuinely needed.
java -XX:ActiveProcessorCount=2 -jar app.jar
```

This flag **does not increase cgroup quota**. With `limits.cpu: 500m`, forcing the JVM to see 2 processors does not grant 2 CPUs; it may prompt GC/JIT or libraries to spawn extra concurrency and worsen contention. Conversely, forcing it too low can restrict parallelism even when headroom exists. Use it only after real measurement, verifying JDK flag support, and checking libraries that might ignore JVM values.

## 3. Threads, Concurrency, and CPU: Do Not Count Threads to Pick Limits

Thread count **does not equal** required CPUs. A JVM with 200 threads may consume only 100m CPU if most threads wait on network I/O; a JVM with 8 runnable threads can saturate 8 CPUs doing continuous numerical computation. When sizing, distinguish:

| Concept | Measurement question | Example |
| --- | --- | --- |
| **Total threads** | How many threads exist in the JVM? | 250 threads including scheduler, GC, HTTP, and waiting threads |
| **Runnable threads** | How many threads need CPU at the same moment? | 12 runnable threads competing for a 2-CPU quota |
| **Blocked/waiting threads** | Are threads waiting on locks, sockets, databases, or queues? | 180 threads awaiting DB responses |
| **Concurrency** | How many requests/tasks are in flight? | 100 concurrent HTTP requests |
| **Throughput** | How many work units complete per second? | 800 requests/second |
| **Latency** | What are p50/p95/p99 and queue wait times? | p99 climbs to 2 seconds under load |

For I/O-bound services, open connection counts can be high while CPU remains low. For CPU-bound workloads like encryption, heavy parsing, image processing, or batch transforms, adding threads once CPU is saturated usually **fails to increase throughput** and often worsens latency.

### Thread Pools Must Match the Workload Type

- **Servlet thread pools** (Tomcat/Jetty): too many workers doing CPU-bound tasks increase CPU contention; too few workers build queues even when CPU is idle. Measure CPU, queue depth, active threads, and latencies together.
- **Netty/event loops or reactive stacks:** fewer event-loop threads do not mean lower concurrency. Blocking an event loop with JDBC/blocking calls or long CPU work can stall many requests; offload blocking/CPU work to dedicated executors.
- **Executors and `CompletableFuture`:** default pools may derive from `availableProcessors` or library defaults, so do not assume all tasks share one pool safely.
- **Java virtual threads:** allow representing high I/O concurrency with lower thread overhead where suitable, yet **do not create extra CPU**; CPU-bound tasks still compete for real CPU and can trigger throttling.
- **GC/compiler threads:** chosen by the JVM or configured via flags. Cutting GC/JIT threads is rarely the first fix for an undersized CPU request; identify the cause via metrics and profiling first.

```mermaid
flowchart TD
    A[p99 rises as concurrent requests increase] --> B{CPU usage and throttling high?}
    B -->|Yes| C[Measure CPU request, limit, runnable threads, GC/JIT]
    C --> D[Test increasing CPU headroom or reducing CPU work]
    B -->|No| E[Measure queues, thread pools, locks, downstream latency]
    E --> F[Test concurrency tuning or fix dependency]
    D --> G[Re-run load test for throughput and p95/p99]
    F --> G
```

Do not automatically raise `maxThreads` from 200 to 1000 when p99 degrades. If CPU throttling is the cause, more threads expand queues and in-flight work. If a DB connection pool or lock is the bottleneck, raising the CPU limit may yield zero improvement.

## 4. Java Startup Time Is a Distinct CPU Load Profile

Java applications often have an **uneven** CPU profile over time. Right after a container starts, JVM/classloader/framework initialization, JIT compilation, dependency injection, connection setup, TLS handshakes, cache warming, and sometimes schema checks can converge before the first request arrives. This phase reacts differently to CPU requests/limits than steady-state traffic.

| Phase | Source of CPU/time consumption | Risk with poor request/limit choices |
| --- | --- | --- |
| Image pull and sandbox creation | Runtime, registry, volumes, CNI | Not all of this time is JVM CPU; startup probe does not begin until the container starts |
| JVM boot, class loading | JVM init, class loading, framework scanning | Low quota or node CPU contention slows startup |
| Warm-up/JIT | Compiling hot paths, caches, initial traffic | CPU bursts get throttled; initial latency spikes even after Pod reports Ready |
| Dependency connections | DB migrations, DNS, auth, secret stores | Slow due to I/O, network, or dependencies; adding CPU may not help |
| Steady state | Request handling, GC, background jobs | Size requests/limits from representative load, not startup spikes alone |
| Scale-out or rolling update | Multiple new Pods starting together | Concurrent cold starts compete for CPU; PDB/surge/capacity can stretch rollouts |

For example, a Pod might average `350m` normally yet need nearly `1.5` CPUs during **the first 10-30 seconds** for class loading and JIT. Setting a `500m` limit based solely on steady-state CPU can prolong cold starts considerably. Setting a `100m` request helps scheduling yet does not guarantee fast startup on a crowded node. Conversely, setting a `2` CPU request for every Pod just for a short startup burst makes scheduling harder and inflates idle costs.

### Startup Probe, Readiness Probe, and Liveness Probe

The three probes serve distinct purposes:

- **`startupProbe`**: gives slow-starting apps a window to finish initialization; when configured, liveness and readiness checks **do not begin** until the startup probe succeeds. If the startup probe exceeds its failure threshold, the container can be restarted.
- **`readinessProbe`**: governs when the Pod is eligible to receive Service traffic (via standard EndpointSlice mechanisms). Report Ready only when the application can handle requests per its service contract.
- **`livenessProbe`**: detects processes stuck in an unrecoverable state requiring a restart. Overly aggressive liveness checks during JVM startup, GC pauses, or CPU throttling can trigger a **restart loop**, slowing recovery.

Example paths for a Spring Boot app with **Spring Boot Actuator and Kubernetes probes configured**: `/actuator/health/liveness` and `/actuator/health/readiness`. If the app does not enable those endpoints or uses a separate management port, update the path/port; do not copy this YAML verbatim assuming every Java service exposes those URLs.

```yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

This snippet sits under **a container**. `periodSeconds: 5` and `failureThreshold: 36` give roughly **180 seconds of startup allowance** as an estimate; actual timing depends on probe scheduling, timeouts, and other factors. This does **not** cover image pull or scheduling time before the container starts. Readiness should not depend excessively on an external service if doing so forces every Pod `NotReady` during brief downstream blips; design health checks around service semantics rather than copying framework defaults blindly.

### Cold Starts Directly Affect RollingUpdate and Autoscaling

During a Deployment rolling update with `maxSurge`, multiple Pods may cold start simultaneously. The scheduler must place new Pods using **requests**, while nodes need real CPU for startup bursts. If new Pods stay NotReady, rollouts stall; if liveness kills Pods prematurely, controllers recreate them endlessly without reaching Available. With HPA scale-out, newly created Pods also need startup time before taking load.

For Java, capacity testing solely at steady state misses the highest risks during **new releases, node failure recovery, or sudden traffic spikes**. Test both single cold starts and multiple concurrent Pod startups on nodes carrying representative background load.

## 5. Evidence-Based Method for Choosing CPU Requests and Limits

No single CPU setting fits every Spring Boot, Quarkus, Micronaut, or Java batch app. Good sizing requires data on **load, concurrency, latency, throttling, startup, and node capacity**. A recommended workflow:

### Step 1 — Define Objectives and Load Patterns

Classify the workload: latency-sensitive HTTP, message consumer, CPU-bound batch, short Job, or I/O-heavy service. Document targets for p95/p99 response time, throughput, SLOs, and time-to-Ready after deploy. Test loads should reflect real payload sizes, request distributions, bursts, database calls, TLS, logging, GC, and environment settings.

Example for `order-api`:

| Metric | Assumed measurement in representative load test |
| --- | ---: |
| Average CPU per Pod at target load | `350m` |
| p95 CPU per Pod over chosen window | `650m` |
| Cold-start/JIT burst CPU | ~`1.6` CPUs during certain phases |
| Target p99 latency | No more than `300ms` under test load |
| Target time-to-Ready | No more than `90s` under defined conditions |

These numbers **only illustrate the method** and are not universal Java benchmarks. CPU p95 depends on the sampling window (15s, 1m, 5m) and replica count; looking only at 5-minute averages hides short bursts and throttling.

### Step 2 — Choose Requests from Steady State and Scheduling Pressure

In the example above, you might **initially test** `requests.cpu: 750m` to cover observed p95 plus slight headroom. Then assess node packing, HPA behavior, and contention when multiple Pods run under load. This is **not a universal `request = p95 + 15%` formula**. If replica counts fluctuate widely, nodes are small, or response times must stay tightly bounded, you may need higher requests, adjusted replica counts, or Pod spread changes rather than tweaking a single number.

The scheduler compares total requests of scheduled Pods against **node allocatable**. If each Pod asks for `750m`, four Pods consume `3` CPUs of request capacity before accounting for DaemonSets and other workloads. Yet when all four cold start simultaneously needing ~`1.6` CPUs each, instantaneous demand can **exceed total requests** and contend on the node. Test worst-case capacity, especially when a node autoscaler cannot provision nodes instantaneously.

### Step 3 — Decide Whether to Set a CPU Limit

Three options to evaluate under **cluster policy**:

| Option | Benefit | Cost / Risk |
| --- | --- | --- |
| Realistic request, **no CPU limit** | Allows the JVM to use idle node CPU for bursts and faster JIT/GC; can eliminate throttling | Can impact co-located workloads when nodes are saturated; requires accurate requests, capacity, monitoring, and policy alignment |
| Realistic request, limit higher than request | Caps maximum CPU a Pod can claim; leaves burst headroom when unthrottled | If bursts exceed the limit, p99 spikes, slow startups, and queuing can still occur |
| Request equals limit | Clear, simple CPU ceiling to manage | Prone to throttling whenever bursts exceed the cap; `Guaranteed` QoS also requires matching memory and every container |

In this example, you could start by testing `requests.cpu: 750m`, `limits.cpu: "2"`, and compare against a variant with **no CPU limit** under identical load and node capacity. With `350m` average, `1.6` CPU burst, and limit `2`, headroom looks reasonable; nevertheless, re-measure **throttling, p99 latency, GC, startup time, and impact on neighboring Pods**. Do not pick CPU ceilings via a fixed 2x/3x multiple of requests.

**Policies can intervene:** namespace `LimitRange` objects may inject default requests/limits, and `ResourceQuota` may require declarations or cap totals. After applying manifests, inspect the **actual Pod spec** to verify admission did not mutate your intended values.

### Step 4 — Evaluate Variants with Load Tests and Canaries

Run at least these scenarios using the same image, dataset, and JVM version:

1. Steady-state load at normal and target peak levels: throughput, CPU usage, p95/p99, GC pauses, memory, active threads, queue depth.
2. Short traffic bursts: instantaneous CPU, throttled periods, latency variance, errors, and retries.
3. Single-Pod and multi-Pod concurrent cold starts: `containerStarted` to `Ready`, CPU/JIT/GC, probe success.
4. Node contention: run alongside other CPU-consuming Pods matching production conditions, not on an empty node.
5. HPA scale-out and rolling updates: time for new replicas to become Ready, PDB, maxSurge, scheduling, SLOs.
6. Pod failure/eviction: can remaining Pods absorb load, and do replacements recover within budget?

### Step 5 — Optimize Requests, Replicas, Pools, and Code Together

If p99 violates SLOs, identify the bottleneck before throwing more resources at it. You may need to reduce per-request CPU work, cache effectively, fix N+1 queries, switch serialization, resolve lock contention, or tune pools. Adding replicas increases aggregate CPU capacity but multiplies JVMs, memory, DB connections, and cold starts. **Adding replicas does not increase a single Pod's CPU quota**, and a connection-limited downstream can become the next bottleneck.

## 6. Example Java Deployment and HPA Together

The manifest below is a **complete resource sizing example** for an HTTP `order-api` in an existing `shop` namespace. Replace the image, ports, health paths, and resources with measured values; do not deploy directly to production as-is. Probes assume Actuator Kubernetes health probes as described earlier.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
  labels:
    app: order-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: order-api
          image: registry.example.invalid/order-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "750m"
              memory: "512Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: shop
spec:
  selector:
    app: order-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

`registry.example.invalid` is a placeholder to avoid pointing at a real image. The container image still needs the concrete JVM/app, working readiness probe, and Spring Boot health group config. **Memory requests/limits** are included for illustration because Java also uses heap, metaspace, thread stacks, and native buffers; an undersized memory limit triggers OOMKilled, a failure mode **distinct from CPU throttling**. Size memory from actual workload measurements rather than deriving it from CPU requests.

Example HPA based on **CPU utilization**:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-api
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-api
  minReplicas: 3
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

HPA overrides the Deployment's `spec.replicas`. When using HPA, prevent GitOps pipelines from continually forcing `replicas: 3` back without a proper field-ownership policy. `metrics-server` or a compatible metrics pipeline must be running for HPA to read data. Target CPU utilization is calculated **against the Pod/container CPU request**, not the limit: with a `750m` request, a `70%` target corresponds to roughly `525m` average CPU per Pod before HPA control adjustments. Requests set too low cause premature scaling; requests set too high delay scaling or leave Pods Pending due to insufficient capacity.

**Cold starts and HPA:** HPA has specific logic for missing metrics and unready Pods; initialization windows and CPU metric handling depend on controller configuration. Never assume startup CPU bursts will immediately scale out replicas, nor rely on HPA to rescue an app with misconfigured startup/liveness probes. For earlier scaling on business load, consider RPS, queue depth, or custom/external metrics via a reliable metrics pipeline paired with clean startup behavior.

## 7. Observing CPU, Throttling, and Startup Duration

`kubectl top` is a useful initial check when Metrics Server is installed, yet it cannot explain short-lived latency spikes or CPU throttling. Combine container, JVM, and business metrics.

```bash
# Inspect status and resources accepted by the API server.
kubectl -n shop get deployment order-api -o yaml
kubectl -n shop get pods -l app=order-api -o wide
kubectl -n shop describe pods -l app=order-api
kubectl -n shop top pods --containers
kubectl -n shop get hpa
kubectl -n shop describe hpa order-api
kubectl -n shop get events --sort-by=.lastTimestamp

# Timestamps help correlate startup logs with probe/rollout states.
kubectl -n shop logs deployment/order-api --timestamps --since=30m
kubectl -n shop rollout status deployment/order-api --timeout=120s
```

`get ... -o yaml` output can expose sensitive environment variables or metadata, so avoid pasting raw outputs into public tickets. `rollout status` can time out due to unready Pods, PDBs, scheduling, volumes, or application bugs; a timeout alone does not prove a CPU limit is at fault.

### Prometheus and Cgroups: Reading the Right Metrics

If your pipeline collects cAdvisor/kubelet metrics, examine the following (exact labels and availability depend on stack/version):

| Metric | Meaning | Interpretation notes |
| --- | --- | --- |
| `container_cpu_usage_seconds_total` | Cumulative CPU time consumed by the container | Apply `rate()` for CPU consumption rate; do not compare raw counters against requests |
| `container_cpu_cfs_periods_total` | Number of CPU quota periods recorded | May be absent or differ across cgroup/exporter versions; verify your stack |
| `container_cpu_cfs_throttled_periods_total` | Number of periods experiencing throttling | Throttled period ratio is **not** the percentage of lost CPU time |
| `container_cpu_cfs_throttled_seconds_total` | Cumulative throttled time as collected by exporter | Does not map 1:1 to per-request latency or missing CPU-seconds |
| JVM metrics (GC, threads, CPU, uptime) | GC frequency/pauses, thread count, process CPU, warm-up | Metric names depend on Micrometer/JMX/OpenTelemetry and export config |
| HTTP/queue metrics | p95/p99 latency, RPS, active requests, queue wait/depth | Correlate with CPU and downstreams to isolate causes |

Illustrative PromQL examples **assuming matching series exist in your stack**:

```promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="shop",container="order-api"}[5m])
)
```

The output represents average **CPUs** consumed over a 5-minute window: `0.75` approximates `750m` CPU. For 5-10 second bursts, a 5-minute window smooths peaks; pair with shorter windows, tracing, and latency histograms to catch spikes.

```promql
sum by (pod) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="shop",container="order-api"}[5m])
)
/
clamp_min(
  sum by (pod) (
    rate(container_cpu_cfs_periods_total{
      namespace="shop",container="order-api"}[5m])
  ),
  1e-9
)
```

This is the **ratio of throttled periods**, not CPU utilization, and does not directly measure milliseconds lost per request. Multi-threaded containers can accumulate throttled time in ways that do not match wall-clock intuition. On cgroup v2, CPU quota and stats can be inspected via `cpu.max` and `cpu.stat` (e.g., `nr_periods`, `nr_throttled`) at the container's real cgroup path; exact paths vary by runtime/cgroup namespace and node permissions. Never infer quotas from a guessed cgroup path.

### Tracking Startup as an Independent SLI

Define startup duration from **container Started** to **Pod Ready**, and also track Pod creation to Ready if you want to capture scheduling, image pull, mounts, and networking. These two durations measure different things and have different bottlenecks. From application logs, mark JVM main entry, framework initialization completion, migrations, readiness activation, and first request handled.

Example Pod status inspection:

```bash
kubectl -n shop get pods -l app=order-api \
  -o custom-columns=NAME:.metadata.name,PHASE:.status.phase,START:.status.startTime,NODE:.spec.nodeName

kubectl -n shop get pod <pod-name> \
  -o jsonpath='{.status.containerStatuses[0].state}{"\n"}{.status.conditions}{"\n"}'
```

`<pod-name>` is a placeholder. `status.startTime` is not when the JVM started running; for exact timing, check container state timestamps, readiness transitions (via events/telemetry), and app logs. If startup varies erratically, separate *image pull delay*, scheduling delay, CPU throttling, JIT warm-up, DB migrations, and probe timeouts.

## 8. How Do CPU Limits Affect GC, JIT, and Tail Latency?

### When GC/JIT Need CPU Alongside Request Threads

When the JVM runs GC or JIT compilation while requests are executing, everything shares the container's CPU budget. If the container hits its quota ceiling, work queues up, raising response times even at constant requests/second. With concurrent GC, background threads also need CPU to keep pace with allocation rates; CPU starvation can degrade collection efficiency and worsen pauses/pressure. That is why you should track **GC pauses, allocation rate, CPU throttling, and p99 latency** together rather than just `heap_used`.

**Do not confuse two failures:** `OOMKilled` is the kernel terminating a container for memory limits/pressure under specific rules; `CPU throttling` normally only slows CPU work rather than directly killing the container. However, if sustained throttling causes probes to time out, kubelet **may restart the container via liveness/startup failure**, mimicking an application crash. Watch for this indirect link in `describe pod` and Events.

### Why Can Low Average CPU Still Produce High p99?

Example: 5-minute average CPU usage is `0.4` CPU against a `0.5` limit, yet a 2-second burst demands 2 CPUs. During the burst, quota forces work to wait; the remaining 4+ minutes are quiet, pulling the average down. Requests arriving during the burst still suffer large latency. Therefore, **low average CPU does not rule out throttling**, especially across long sampling windows. Conversely, throttling alone is not always the sole cause of high p99; correlate timestamps against queues, downstreams, GC, and traces.

To verify, run an **A/B test** with identical load and replicas: hold `requests.cpu` constant, raise or remove `limits.cpu` per node policy, and compare p99, throughput, throttled periods, GC, and startup time. If metrics improve noticeably without harming co-located Pods, the low CPU ceiling was a real bottleneck. Otherwise, investigate thread contention, I/O, or dependencies instead of blindly raising limits.

## 9. Interaction with Scheduler, HPA, PDB, and Safe Operations

Java CPU choices do not operate independently of the orchestrator:

| Kubernetes component | Relationship to Java CPU sizing | What to verify |
| --- | --- | --- |
| **Scheduler** | Places Pods by requests; excessive requests leave Pods Pending despite idle node CPU | `FailedScheduling`, node allocatable, Pod requests, taints/affinity/topology |
| **HPA** | Computes CPU utilization against requests via metrics/controller | Current requests, target utilization, startup CPU, scaling events |
| **Cluster Autoscaler / Karpenter or node scaling** | Pods Pending on requests/capacity can trigger node provisioning by design | Node provisioning time, IP/zone/capacity, cloud quotas, node pool limits |
| **PDB and drain** | During node maintenance, replacement Pods must turn Ready before disruption budgets recover | Healthy replicas, cold-start duration, readiness, scheduling |
| **Deployment RollingUpdate** | `maxSurge` can trigger multiple simultaneous JVM cold starts; `maxUnavailable` affects availability | Node/CPU headroom, rollout status, new Pod throttling |
| **LimitRange/ResourceQuota** | Can inject defaults or reject Pods outside resource policies | Effective resource spec post-admission, quotas/LimitRanges, Events |

Even with `maxUnavailable: 0`, rollouts slow down if new Pods cold start sluggishly. A PDB protecting replicas can also stall `kubectl drain` if replacement Pods get throttled and fail to become Ready. Raising `limits.cpu` alone will not fix everything if **physical node CPU** cannot handle multiple Pods booting concurrently.

### Requests, HPA, and Capacity Must Be Evaluated Together

Suppose an HPA targets 70% with a `750m` Pod request; when Pods average `650m`, utilization is ~87%, prompting HPA to add replicas if allowed. Yet each new replica asks the scheduler for `750m` and goes through a cold start. If the cluster is nearly full and node autoscaling takes several minutes, live traffic piles onto existing Pods while new Pods remain Pending. Capacity planning must account for **time-to-capacity**, not just `maxReplicas`.

For latency-sensitive workloads aiming to protect p99 against sudden spikes, you may need a higher `minReplicas`, node headroom, tuned HPA behavior, or earlier scaling signals. Keeping idle Pods carries cost; balance choices against SLOs, traffic patterns, and budget rather than guesswork.

## 10. Practical Scenarios

### Scenario A — Slow Java Startup After Lowering CPU Limit

**Context:** A Spring Boot service normally reaches Ready in 25 seconds. After cutting `limits.cpu` from `2` down to `500m`, Pods take over 120 seconds to become Ready. Steady-state `kubectl top` still reads ~`300m`, yet rollouts time out and containers occasionally restart.

**Analysis:** Startup triggers a class-loading/JIT/initialization burst well above `500m`, hitting quota throttling and stretching boot time. Aggressive probes may kill the JVM before it finishes. Steady-state CPU after Ready **does not reflect** cold-start demand.

**Action:** Compare startup timelines, throttling metrics, JVM/GC logs, and probe events. Test raising or removing the CPU limit per policy, ensure request/headroom capacity, and tune `startupProbe` from real measurements. Then test multiple concurrent Pod startups, not just one Pod on an empty node.

### Scenario B — Many Threads Yet Low CPU

**Context:** A Java service has over 400 threads, rising p99, and growing request queues. CPU sits near `200m` under a `2` CPU limit with minimal throttling. Thread dumps show many threads waiting in `SocketRead` or on locks.

**Analysis:** The bottleneck likely lies in the database, network, external APIs, connection pools, or lock contention; high thread count **does not prove CPU starvation**. Raising CPU limits will probably not reduce latency.

**Action:** Analyze thread states, connection pools, downstream traces, queue metrics, and connection counts. Fix dependencies, timeouts/retries, or pool sizing based on evidence. Re-run load tests afterward, increasing CPU only if a CPU bottleneck is measured.

### Scenario C — Undersized Request Causes HPA Scale-Out and Node Overload

**Context:** A Deployment has `requests.cpu: 100m`, `limits.cpu: "2"`, and an HPA target of 70%. Each Pod normally uses `400m`. HPA sees high utilization and scales replicas rapidly; the scheduler packs many Pods onto nodes thanks to the tiny request, causing CPU contention and poor p99 under load.

**Analysis:** Requests fail to reflect steady-state demand, breaking scheduling and scaling assumptions. HPA adding Pods does not conjure physical CPU; when many high-limit Pods burst together on a node, aggregate demand exceeds node capacity.

**Action:** Measure CPU under representative load, set grounded requests, review node allocatable capacity and autoscaling, adjust HPA targets accordingly, and test scale-out including cold starts. Monitor scheduling impact and cost after changes.

### Scenario D — Liveness Timeouts Caused by Throttling, Not a Dead JVM

**Context:** During traffic spikes, Pods repeatedly report `Unhealthy` due to liveness probe timeouts and restart. The JVM logs no prior exceptions; charts show quota throttling spiking in the exact same window.

**Analysis:** When CPU is throttled, the app responds slowly to probes, causing kubelet to misread liveness. Restarts wipe warm caches and JIT state, worsening cold starts and creating a failure loop.

**Action:** Verify probe targets and timeouts, inspect CPU/GC/JFR metrics, keep downstream dependencies out of liveness, provide sufficient CPU headroom, and configure `startupProbe`. Test under realistic load and confirm readiness gates traffic until the app is ready.

### Scenario E — `availableProcessors()` Differs Between Two JDK Images

**Context:** Under the same Deployment (`requests.cpu: 750m`, `limits.cpu: "2"`), an older JDK image spawns more compiler/worker threads than a newer JDK image; GC and startup behavior diverge despite unchanged CPU quotas.

**Analysis:** JVM container awareness and ergonomics evolve across JDK releases and builds; libraries may also scale default thread counts from `availableProcessors()`. Differences do not automatically indicate a kubelet or HPA defect.

**Action:** Record exact JDK vendors/builds, read container metrics, `availableProcessors`, JVM flags, and thread counts. Test both under identical images/traffic, and decide whether to tune pools or `ActiveProcessorCount` based on data. Do not force processor counts above quota to "compensate for CPU".

## 11. Pre-Production Checklist

| Item | Passing criterion |
| --- | --- |
| Load profiles | Representative load tests cover steady state, peak/bursts, concurrency, and cold starts |
| CPU request | Matches CPU usage, node contention risk, scheduler needs, and scale-out behavior |
| CPU limit | Deliberate rationale for setting or omitting; p99/GC/startup tested under real throttling |
| JVM | Exact JDK vendor/build, container awareness, `availableProcessors`, GC/JIT, and worker-pool settings recorded |
| Probes | `startupProbe`, `readinessProbe`, `livenessProbe` reflect service contract without restart loops |
| Memory | Heap/native/thread stacks/GC sized independently to avoid OOM, never inferred from CPU |
| HPA | CPU utilization target understood relative to request; metrics pipeline and scaling behavior verified |
| Node capacity | Headroom exists for surge, canaries, node maintenance, and concurrent cold starts |
| Orchestration | RollingUpdate/PDB/topology, Service readiness, and scheduling meet SLOs |
| Observability | CPU usage, throttling, p95/p99, GC, threads, startup duration, and app errors tracked |
| Change control | Baseline, manifest revisions, canary, rollback plan, and owner on SLO regression |

### Misconceptions to Avoid

- **"A `500m` CPU request guarantees `500m` of idle CPU."** Requests drive scheduling and CPU share weights under contention, not fixed physical core ownership.
- **"A CPU limit of 1 means the JVM only runs one thread."** The JVM can have many threads; quota only caps aggregate CPU time consumed.
- **"Average CPU is `300m`, so a `300m` limit is enough."** Bursts, GC/JIT, and cold starts briefly require much higher CPU.
- **"Omitting a CPU limit lets a Pod use unlimited CPU."** Pods remain constrained by physical node CPU, contention, and resource policies.
- **"Enlarging the thread pool boosts throughput."** If CPU-bound or throttled, extra threads often worsen latency.
- **"Raising the CPU limit cures every p99 spike."** Queues, locks, I/O, DBs, GC, and networking may be the real bottleneck.
- **"Pod Running means ready to serve requests."** Readiness, EndpointSlice, and application state determine serving ability.
- **"An HPA target of 70% means 70% of the CPU limit."** For CPU resource utilization metrics, the denominator is the request.
- **"All JDKs read cgroups the same way."** Always verify the JVM build and version, especially across image upgrades.

### Self-Check Questions

1. How do `requests.cpu: 750m` and `limits.cpu: "2"` affect scheduling versus actual runtime CPU time differently?
2. Why can a Java container with low average CPU usage still suffer high p99 latency due to throttling?
3. What is the difference between total threads, runnable threads, and the CPU count usable by the JVM?
4. Which JVM/framework defaults depend on `Runtime.availableProcessors()`, and why should you verify the JDK build?
5. When a Java Pod starts slowly, how do you separate image pull, scheduling, JVM/JIT, DB, and probe delays?
6. What does `startupProbe` protect, and why can an overly strict `livenessProbe` trigger a restart loop?
7. With an HPA CPU utilization target of 70% and a `750m` request, what average CPU usage roughly matches the target?
8. Why can increasing CPU requests leave a Pod Pending even when nodes show spare instantaneous CPU?
9. When should you test removing a CPU limit, and which noisy-neighbor risks must you monitor?
10. For a Java Deployment experiencing concurrent Pod cold starts during rolling updates, why is steady-state load testing insufficient?

### Official References

- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, scheduling, and CPU throttling.
- [Kubernetes — CPU Management Policies](https://kubernetes.io/docs/tasks/administer-cluster/cpu-management-policies/): CPU Manager, static policy, and exclusive CPU conditions.
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): how probes affect container/Pod lifecycles.
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): request-based CPU utilization and handling unready Pods.
- [Kubernetes — Assign CPU Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/): experimenting with requests/limits and observing CPU.
- [OpenJDK — JEP 8146115: Improve Docker Container Detection and Resource Configuration Usage](https://openjdk.org/jeps/8146115): background on HotSpot container awareness.
- [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): concurrency characteristics of virtual threads without adding CPU capacity.
- [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes): Actuator liveness and readiness for Kubernetes.
