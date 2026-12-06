# Collecting Logs, Metrics, Traces, and JVM Diagnostic Evidence with Appropriate Permissions

A Java application can show Pod status `Running` while users experience timeouts, rising latency, or failed requests. Kubernetes supplies evidence about **containers, nodes, scheduling, and Pod lifecycles**; the JVM supplies evidence about **heap, garbage collection (GC), threads, CPU, and native memory**; and logs, metrics, and distributed traces tie technical signals back to **real requests**. Reliable diagnostics combine all three rather than jumping to conclusions from a single CPU chart or one exception line.

This lesson belongs to the **Java Applications** chapter in **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Within the context of orchestrating Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, we practice gathering cluster evidence following **desired state and safe operations**. Examples reference a `catalog` app in namespace `shop`, container `app`, Spring Boot/Micrometer, and modern HotSpot JVMs; always verify tools, endpoints, and metric names against your actual image and runtime.

After this lesson, you will be able to:

- Distinguish logs, metrics, traces, and JVM diagnostics, and assemble an incident timeline.
- Read Pods/Deployments/Events and retrieve live or pre-restart container logs without mutating workloads.
- Combine JVM, container, and app metrics to distinguish GC pressure, CPU throttling, heap/native memory issues, thread exhaustion, and downstream bottlenecks.
- Correlate requests across trace/span IDs while understanding sampling, context loss, and tracing limits for CPU/heap analysis.
- Select JVM tools (`jcmd`, thread dumps, JFR, heap dumps) based on risk level and runtime constraints.
- Design least-privilege RBAC, sanitize sensitive data in logs/dumps, and preserve reproducible evidence.

## 1. Four Signal Types Answer Four Different Questions

| Source | Primary Question | Typical Evidence | Limitations |
| --- | --- | --- | --- |
| **Logs** | At a specific moment, what did the app or controller report? | Exceptions, timeouts, business actions, Pod events | Can lack context, suffer sampling/truncation, or contain sensitive data |
| **Metrics** | What are the scale and trend of the problem? | p95 latency, error rate, GC pauses, heap used, CPU throttling | Aggregates cannot identify a specific failing request or stack trace |
| **Traces** | Which services and dependencies did a request traverse, and where was time spent? | API -> HTTP client -> DB spans, status/errors, trace IDs | Not recorded for all requests by default; does not replace CPU profilers or heap analysis |
| **JVM diagnostics** | What is happening inside the JVM process? | Thread dumps, JFR, heap dumps, native-memory summaries | Can add overhead, expose Secrets/PII, and require elevated privileges |

```text
Client -> Ingress/Gateway -> Service -> Pod catalog (JVM)
                                      |
                         +------------+-------------+
                         |            |             |
                      Logs         Metrics       Traces
                         |            |             |
                         +------------+-------------+
                                      |
                             Suspect inside JVM?
                                      |
                          Thread dump / JFR / heap
                                      |
                             Explain root cause
```

For example, p99 latency jumping from 150 ms to 2 seconds might come from GC pauses, an exhausted DB connection pool, upstream errors, or node CPU throttling. A `Read timed out` log alone does not prove the database is at fault; traces and pool metrics pinpoint the source. Similarly, a huge heap dump cannot directly explain DNS failures or missing Service endpoints.

**Priority rule:** start with existing, non-invasive signals; escalate to live JVM diagnostics only once your hypothesis is specific. Never request `exec` access merely to read logs or metrics.

## 2. Pre-Incident Prep: Identity, Time, and Collection Paths

During an incident, anchor every piece of evidence to **cluster, namespace, workload, image, Pod UID, container, node, and time window**. Pod names change after rolling updates; a brand-new Pod with the same app label is not the Java process that failed earlier.

```bash
# Read-only commands; substitute cluster context and namespace for your environment.
kubectl config current-context
kubectl -n shop get deployment catalog -o wide
kubectl -n shop get pods -l app=catalog -o wide
kubectl -n shop get pods -l app=catalog \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase
kubectl -n shop get events --sort-by=.lastTimestamp
```

`app=catalog` is an assumed label; inspect actual Deployment/Service selectors to avoid mixing canary Pods or other workloads. With multiple replicas, record **which specific Pod** is affected rather than assuming the first Pod's logs represent the fleet.

| Information to capture | Why it matters |
| --- | --- |
| Start/end timestamps in UTC | Aligns logs, metrics, traces, and events across systems in different time zones |
| Git revision, image digest, rollout time | Determines whether errors started after a change or pre-dated it |
| Pod UID, container ID, restart count | Prevents mixing logs from old/new containers or similarly named Pods |
| Node, zone, CPU/memory requests/limits | Correlates failures with pressure, scheduling, and node contention |
| Trace ID or request/correlation ID | Links hops along a request path when propagation is enabled |
| Downstream health | DB, cache, queue, DNS, or Service endpoints may bottleneck outside the JVM |

Clocks across nodes, JVMs, collectors, and observability backends must stay synchronized; use timezone-aware timestamps (prefer UTC in evidence) and account for scrape intervals and log ingestion lag. For an incident starting at 10:00, inspect windows both before and after, alongside rollouts, node drains, and autoscaling events.

### 2.1. Keeping a Traceable Incident Record

A minimal diagnostic record should capture: incident ID, cluster/namespace, UTC window, release/image, Pod/container, SLO symptoms, metric queries, representative trace IDs, filtered logs, hypotheses, test outcomes, temporary permissions used, and remediation decisions. Never attach raw Secrets or unredacted sensitive dumps to tickets.

## 3. Collecting Logs: Application, Pre-Restart Container, and Kubernetes Events

### 3.1. Java Applications Should Log to stdout/stderr

In Kubernetes, containerized apps write logs to **stdout/stderr** so the container runtime, kubelet, and log collectors can read them. Avoid logging solely to container-local files that vanish on Pod replacement, fill ephemeral storage, or miss collection. In Java, use SLF4J/Logback/Log4j2 or equivalent with standardized formats and levels per environment.

Example useful JSON log stripped of personal data:

```json
{
  "timestamp": "2026-11-29T03:15:22.481Z",
  "level": "WARN",
  "service": "catalog",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "operation": "getCatalog",
  "dependency": "inventory-service",
  "duration_ms": 1500,
  "error_type": "UpstreamTimeout",
  "message": "Request to dependency exceeded deadline"
}
```

`trace_id` and `span_id` follow W3C format as examples; they are useful only when tracing/logging propagation is wired up. In Java, populate **MDC** or logging context via OpenTelemetry instrumentation or framework hooks. Ensure context propagates across executors, `CompletableFuture`, reactive pipelines, and message consumers—otherwise async logs drop IDs or inherit stale request IDs from pooled threads.

Log useful fields like service, operation, error type, duration, dependency, and error code; never log tokens, cookies, Authorization headers, passwords, raw request bodies with PII, or full domain objects. Attach stack traces to **structured log events** rather than emitting thousands of duplicate lines that drown out signals and inflate storage costs.

### 3.2. Safe `kubectl logs` Commands to Start

```bash
# List and pick the right Pod before reading logs.
kubectl -n shop get pods -l app=catalog -o wide

# catalog-xxxxx is a placeholder; replace with the real Pod name.
kubectl -n shop logs pod/catalog-xxxxx -c app \
  --since=30m --tail=500 --timestamps

# If container restarted in the same Pod: prior container logs, if retained.
kubectl -n shop logs pod/catalog-xxxxx -c app \
  --previous --timestamps --tail=500

kubectl -n shop describe pod catalog-xxxxx
kubectl -n shop get events --sort-by=.lastTimestamp
```

`--previous` only reads logs from the **prior container instance** in that Pod if the runtime/kubelet still holds them; it cannot recover logs from deleted Pods or rotated files. `kubectl logs` fetches node/runtime logs, not long-term archives. For incidents hours or days old, query centralized logging by Pod UID and container ID.

`kubectl describe pod` surfaces **Events, last termination reason, exit code, resource requests/limits, probes, and node**; review carefully as metadata/events can contain private details. Do not post raw outputs publicly without redacting sensitive content.

### 3.3. Distinguishing Java Exceptions from Container Lifecycle Failures

| Symptom | Likely Meaning | What Else to Check |
| --- | --- | --- |
| Stack trace `java.lang.OutOfMemoryError` | JVM failed to allocate a specific memory pool | OOME subtype, heap/metaspace/direct memory, JVM flags, GC, native memory |
| Pod `lastState.terminated.reason=OOMKilled` | Container killed for exceeding cgroup memory limit or OOM rules | Memory limits, usage, node pressure, container events; may exit before printing OOME |
| Exit code 137 | Process killed by SIGKILL; **not proof of OOM alone** | Reason, events, admin actions, node/runtime |
| `CrashLoopBackOff` | Kubernetes backing off repeated container restarts | `--previous` logs, liveness/startup probes, JVM config, dependencies |
| `ImagePullBackOff` | Cannot pull image | Registry, digest/tag, credentials, network; not a JVM bug |
| Pod `Pending` | Not yet scheduled or initialized | Scheduling events, quotas, node affinity, volumes |

Specifically, **`OOMKilled` does not guarantee a Java heap dump**: when the kernel kills the container for breaching its memory limit, the JVM rarely has time to run `OutOfMemoryError` handlers. Inspect container memory and native JVM regions, not just heap histograms.

## 4. Reading Metrics Across Three Layers: User, JVM, and Container

Metrics require **units, timestamps, low-cardinality labels, and secure scrape/export paths**. Separate application metrics (HTTP/DB/queues), JVM process metrics (heap/GC/threads), and cgroup/node metrics (CPU/memory/throttling/evictions).

| Layer | Common Metrics / Signals | Valid Conclusions & Pitfalls |
| --- | --- | --- |
| User / API | RPS, error rate, p95/p99 latency, request timeouts | Measures user impact; does not pinpoint JVM vs. DB |
| JVM heap | `jvm_memory_used_bytes{area="heap"}`, `jvm_memory_max_bytes` if exposed | Rising heap usage; check post-GC occupancy, allocation rate, and pools (`max` may be undefined for some areas) |
| JVM GC | `jvm_gc_pause_seconds_count`, `_sum`, histograms if exported | Pause frequency and total duration; examine p99 pauses and throughput |
| JVM threads | `jvm_threads_live_threads`, thread states, executor/pool queues | Suspect thread exhaustion or blocking; confirm with thread dumps |
| JVM/process CPU | `process_cpu_usage` or equivalent | Process CPU; compare against container CPU quota/usage |
| Container CPU | CPU usage rate, `container_cpu_cfs_throttled_periods_total` (if exported) | Reveals contention/throttling; do not assume JVM code is the bottleneck |
| Container memory | `container_memory_working_set_bytes`, RSS/cgroup usage | Shows total memory above heap from native/direct/metaspace/stacks |
| Kubernetes | Pod restarts, OOMKilled, Pod Ready, node pressure | Separates lifecycle, rollout, and infrastructure failures |

Exact metric names depend on Micrometer/Prometheus registry, OpenTelemetry Java instrumentation, exporters, and versions. Never assume every metric above exists with identical labels in your cluster. Start from the catalog exported by your collector and write queries matching real series.

### 4.1. Spring Boot, Micrometer, and Metric Endpoints

In Spring Boot, Micrometer exports metrics via Actuator when an appropriate registry dependency is installed. **Illustrative** configuration:

```yaml
# application.yml for Spring Boot app with Actuator + Prometheus registry
management:
  server:
    port: 9001
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
```

Endpoints like `/actuator/prometheus` and `/actuator/health/readiness` work only when dependencies, Spring Boot version, and settings match. Moving management endpoints off the public HTTP port lowers accidental exposure, yet **a separate port alone is not security**. Enforce `NetworkPolicy` where supported, proper Service/ServiceMonitors, authentication, or restricted scraping—never expose metrics/diagnostic endpoints on public Ingresses. Never expose `env`, `heapdump`, `threaddump`, or sensitive actuators publicly just for troubleshooting.

Example PromQL queries assuming matching Micrometer Prometheus metrics:

```promql
# Average request rate by status, depending on actual app labels
sum by (status) (rate(http_server_requests_seconds_count{application="catalog"}[5m]))

# Rate of cumulative GC pause time (pause seconds per wall-clock second)
sum(rate(jvm_gc_pause_seconds_sum{application="catalog"}[5m]))

# Heap used per Pod (verify area/pod labels in your collector)
sum by (pod) (jvm_memory_used_bytes{application="catalog",area="heap"})
```

Lines starting with `#` inside the code block are explanatory comments, not literal PromQL across all UIs. Confirm real labels (`application`/`pod` may instead be `job`, `service`, `instance`, or `k8s_pod_name`). To compute p95/p99 latency with `histogram_quantile`, **enable and verify histogram buckets** (`_bucket`)—timers/counters do not automatically emit buckets everywhere.

### 4.2. `kubectl top` and Historical Monitoring Data

```bash
kubectl -n shop top pod --containers
kubectl top nodes
kubectl -n shop get hpa
kubectl -n shop describe hpa
```

`kubectl top` relies on Metrics Server and API permissions. It returns a **point-in-time snapshot** for operations and autoscaling—not GC profiles, JFR data, or full cgroup history. For brief CPU/memory spikes, use a time-series store with fine granularity and retention aligned with logs and traces. If `kubectl top` fails, never conclude the Pod uses zero resources; verify the metrics pipeline and permissions.

### 4.3. Read Metrics Against Hypotheses, Not Fixed Thresholds

If latency rises alongside total GC pause time and post-GC heap stays high, suspect memory pressure/GC. If latency rises while GC is calm yet CPU throttling climbs, inspect CPU limits and node load. If both CPU and GC look fine while traces wait 1.5 seconds on a DB span, look at connection pools and downstreams. Adjusting `-Xmx` or adding replicas without identifying the bottleneck can make things worse.

## 5. Distributed Tracing for Java Applications

A trace follows a request across **spans** carrying start/end timestamps, attributes, and causal links. Example:

```text
Trace 4bf92f... (request GET /catalog/42)
  |
  +-- Gateway /catalog/42                 1800 ms
      |
      +-- catalog HTTP handler            1750 ms
          |
          +-- inventory HTTP client       1500 ms
          |
          +-- mapping/serialization         35 ms
```

This trace points toward `inventory`, though you still check for retries, connection-pool waits, span status, and downstream errors/metrics. Span duration does not equal CPU time; much of it may be I/O wait, mutex contention, or queuing. In async requests, parallel branches mean span durations do not add up linearly.

### 5.1. Instrumenting with OpenTelemetry Java

Apps can instrument via the OpenTelemetry SDK in code or attach the **OpenTelemetry Java agent** to instrument supported frameworks automatically. Illustrative configuration principle (assuming the image already bundles a JDK-compatible agent JAR):

```yaml
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-javaagent:/opt/otel/opentelemetry-javaagent.jar"
  - name: OTEL_SERVICE_NAME
    value: "catalog"
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: "deployment.environment.name=staging,service.version=1.4.2"
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: "http://otel-collector.observability.svc.cluster.local:4317"
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: "grpc"
```

This is **only a Pod `env` snippet**, not a full Deployment manifest. `/opt/otel/opentelemetry-javaagent.jar` must exist in the image or via an approved volume mount, and collector DNS/port/network policies must permit traffic. If `JAVA_TOOL_OPTIONS` already sets JVM flags, **append options rather than overwriting them**. Property names depend on OpenTelemetry version; benchmark overhead and compatibility before production rollout.

### 5.2. Context Propagation, Sampling, and Data Protection

- Use W3C Trace Context (`traceparent`/`tracestate`) across compatible gateways and services. Never assume traces cross message brokers, schedulers, or custom executors without explicit instrumentation.
- In Java, bind trace/span IDs into logging context/MDC per request, ensuring thread-pool reuse never leaks stale IDs onto subsequent requests.
- Tracing usually applies **sampling** to cap cost and data volume. Missing a trace for a request **does not prove the request never happened**; verify with logs and metrics.
- For rare failures, tail-based sampling at collectors can help if infrastructure permits, weighing latency, memory, and retention policies.
- Never place sensitive bodies, access tokens, cookies, or PII-bearing SQL parameters into span attributes. Bound label cardinality on IDs like user/order IDs; prefer safe correlation IDs.

**Traces do not replace a JVM profiler.** If a Java span burns 800 ms of CPU, JFR/profiling reveals the hot methods and allocations; if a span waits on a DB, inspect downstream traces/metrics instead of taking a heap dump.

## 6. Risk-Ordered JVM Diagnostic Workflow

Escalate data collection only after pinpointing the target Pod/container/JVM process and forming a concrete hypothesis. In production, weigh permissions, memory/disk headroom, capture duration, and sensitive-data exposure. `jcmd` ships with the **JDK** and is often absent from minimal JRE or distroless images.

| Risk Level | Tool | When to Use | Risks & Prerequisites |
| --- | --- | --- | --- |
| Low | Existing logs, Events, `kubectl top`, Prometheus, traces | Initial triage, trends, blast radius | Read access can still expose sensitive data; watch retention |
| Low-medium | `jcmd VM.flags`, `GC.heap_info` | Verify live JVM flags and heap snapshot | Requires attach capability, compatible JDK, right PID, and permissions |
| Medium | `jcmd Thread.print -l` | Suspected deadlocks, exhausted worker threads, blocking | Dumps stacks/thread names (sometimes sensitive info); cost scales with thread count |
| Medium | Time-bounded JFR with scoped settings | Diagnose CPU, allocations, GC, locks, I/O over time | Adds overhead and disk usage; JFR files must be secured |
| High | Heap dumps, large class histograms, deep native profiling | Suspected memory leaks/retained objects when other signals fall short | Can pause the app, consume heavy disk/RAM, and capture Secrets/PII |

### 6.1. Identifying the Right JVM/PID Inside a Container

```bash
# Pick a specific Pod after checking the list and Pod UID.
kubectl -n shop get pods -l app=catalog -o wide

# Run only if the image includes jcmd and catalog-xxxxx is the target Pod.
kubectl -n shop exec pod/catalog-xxxxx -c app -- jcmd -l

# Passing 1 below works only if Java actually runs as PID 1.
kubectl -n shop exec pod/catalog-xxxxx -c app -- jcmd 1 VM.flags
kubectl -n shop exec pod/catalog-xxxxx -c app -- jcmd 1 GC.heap_info
```

Never assume Java is always PID 1: entrypoints may wrap shells, init processes, or distinct PID namespaces. `jcmd -l` may also hide processes due to user mismatches, attach limits, or runtime constraints. When PID differs from 1, use the verified PID. `jcmd` typically requires matching the JVM process user/group; if a Pod uses restricted securityContext, **never bypass security by turning on `privileged`**.

### 6.2. Thread Dumps to Spot Waiting States and Deadlocks

```bash
# Assuming Java PID is 1; substitute real Pod name and PID.
kubectl -n shop exec pod/catalog-xxxxx -c app -- \
  jcmd 1 Thread.print -l
```

Distinguish thread states: `RUNNABLE` can mean actively burning CPU or waiting on native OS I/O depending on platform; `BLOCKED` indicates monitor contention; `WAITING`/`TIMED_WAITING` is normal for idle pooled workers. One dump rarely proves whether waiting is normal or stuck—take **multiple samples at controlled intervals** and cross-check executor/DB pool metrics and traces. Never assume every `WAITING` thread is deadlocked.

Thread dumps can reveal thread names, stack frames, and library-logged parameters; classify and scrub before sharing. Across multiple replicas, sample **a Pod experiencing failing requests or queued work**, rather than dumping all Pods simultaneously and stressing the cluster.

### 6.3. Java Flight Recorder (JFR): Bounded-Window Capture

On HotSpot/JDKs supporting JFR where diagnostics are approved, record a short window:

```bash
# Only on an authorized debug Pod, with Java PID verified as 1.
kubectl -n shop exec pod/catalog-xxxxx -c app -- \
  jcmd 1 JFR.start name=incident settings=profile \
  duration=60s filename=/tmp/catalog-incident.jfr

# Check recording state (while process remains alive).
kubectl -n shop exec pod/catalog-xxxxx -c app -- \
  jcmd 1 JFR.check
```

`settings=profile` captures extra events and incurs more overhead than lighter JFR templates. Check JDK version, free disk, `ephemeral-storage` quota, capture duration, and permissions beforehand. Copy the file only after recording finishes; if the app is already severely overloaded, profiling can worsen symptoms.

To retrieve the file to an **authorized diagnostic vault** when `tar` and read access exist in the container:

```bash
kubectl -n shop cp catalog-xxxxx:/tmp/catalog-incident.jfr \
  ./catalog-incident.jfr -c app
```

`kubectl cp` requires `tar` (or compatible tooling) and file read rights inside the container, so it often fails on distroless images. JFR recordings can contain method names, stacks, endpoints, and operational secrets; never upload to public services or attach to open tickets. After securing the copy, clean up the temp file per runbook without destroying needed evidence.

### 6.4. Heap Dumps and Native Memory Tracking: Only When Genuinely Needed

```bash
# Example HIGH-RISK operation: requires approval and capacity checks.
kubectl -n shop exec pod/catalog-xxxxx -c app -- \
  jcmd 1 GC.heap_dump /tmp/catalog-heap.hprof

# Native Memory Tracking reports data only if enabled at JVM startup.
kubectl -n shop exec pod/catalog-xxxxx -c app -- \
  jcmd 1 VM.native_memory summary
```

Heap dumps trigger heavy JVM operations that can freeze the app and produce **massive files** filled with tokens, user data, caches, sessions, and SQL parameters. Never capture heap dumps automatically on busy production Pods. Check first: the dump can match live heap size; does `emptyDir`/root filesystem have space? Do CPU and latency have headroom? Are standby Pods serving traffic? Should you redirect traffic away or reproduce in canary/staging instead? Live vs. all-object dump flags vary by JVM; check your JDK docs.

`VM.native_memory summary` works only if **Native Memory Tracking (NMT)** was enabled at JVM launch (e.g., `-XX:NativeMemoryTracking=summary` on supported HotSpot builds). NMT adds overhead and usually requires a **JVM restart** via controlled rollout; never edit production `JAVA_TOOL_OPTIONS` impulsively for ad-hoc diagnostics. If heap is low while container memory climbs, inspect direct buffers, metaspace, thread stacks, code cache, JNI/native libraries, and page cache—NMT does not track every OS allocation identically.

### 6.5. Images Without JDK Tools: Safe Alternatives

JRE or distroless images frequently omit `sh`, `ps`, `jcmd`, and `tar`. Do not bloat production Deployments by permanently shipping full debug JDKs. Policy-compliant options include:

- Collect pre-instrumented metrics, traces, and bounded JFR **exposed safely by the app** before replacing Pods.
- Reproduce in canary/staging with a debug-enabled image under matching config and safe traffic, recognizing staging never proves production conditions 100%.
- Use an **ephemeral debug container** when the cluster supports it, you hold `pods/ephemeralcontainers` permissions, admission/security policies permit it, target process namespaces are shareable, and an approved debug image exists. Attaching to the target JVM still depends on namespaces, UIDs/permissions, and JDK compatibility; ephemeral containers do not automatically inherit target container files or bypass restrictions.
- For severe incidents, coordinate with SRE/security under incident runbooks rather than disabling seccomp, enabling `privileged`, or copying Secrets out.

Illustrative command **for reference only—never run without approval**:

```bash
kubectl -n shop debug -it pod/catalog-xxxxx \
  --target=app --image=eclipse-temurin:21-jdk -- /bin/sh
```

This mutates the Pod spec by adding an ephemeral container (not read-only). Verify image, tag, CPU architecture, and runtime support, knowing JVM attach may still fail. Ephemeral containers persist in the Pod spec until the Pod is deleted; review cluster security and audit policies before use.

## 7. JVM Memory and CPU Inside Container Limits

In Kubernetes, CPU/memory `requests` drive scheduling while `limits` govern cgroup enforcement. Modern Java detects container limits by default, though exact behavior depends on JDK/vendor/flags. Checking `-Xmx` alone is insufficient: RSS/container memory also includes metaspace, JIT code cache, thread stacks, direct buffers, JNI, and non-heap overhead.

```yaml
# Illustrative resources/env snippet inside an app container.
resources:
  requests:
    cpu: 300m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 768Mi
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-XX:MaxRAMPercentage=60.0"
```

On HotSpot builds supporting `MaxRAMPercentage`, this targets a max heap around **60% of JVM-visible memory**, without guaranteeing exact `768Mi x 60%` behavior in every environment. It neither caps native memory nor overrides the cgroup memory limit. Headroom for metaspace, stacks, direct buffers, agents, and native libraries must be measured; 60% is an example, **not a universal recommendation**.

| Symptom | Question to Distinguish | Stronger Evidence Than a Snapshot |
| --- | --- | --- |
| `OOMKilled` despite low heap used | Direct/native memory, high thread count, spikes, or sidecar containers? | Cgroup usage/RSS, `lastState`, JVM flags, NMT if enabled, pre-kill timeline |
| `OutOfMemoryError: Java heap space` | Heap cap too small or abnormal object retention? | Post-GC heap, allocation rate, GC pauses, authorized class histogram/heap dump |
| `OutOfMemoryError: Metaspace` | Classloaders/metaspace leaking across deploys/plugins? | Metaspace metrics, class loading counts, targeted dumps/JFR |
| Latency rises with CPU throttling | CPU limit too low or CPU-bound code? | Throttled periods, CPU usage/limit, JFR/profile, p95/p99 |
| Many threads yet low CPU | Threads blocked on locks, sockets, DB pools, or queues? | Multiple thread dumps, executor metrics, dependency spans |
| Long GC pauses | High allocation/retention or poorly suited heap/collector? | Pause time series, post-GC heap, CPU headroom, JFR GC events |

### 7.1. Prevent Liveness Probes from Worsening Overload

With slow Java boots or GC pauses, overly aggressive liveness probes trigger restart loops and shrink serving replicas. Use `startupProbe` for boot windows, `readinessProbe` for traffic gating, and `livenessProbe` strictly for unrecoverable hangs. Never wire shared downstream failures into liveness or a shared DB hiccup can restart the whole fleet.

## 8. Appropriate Permissions: Viewing Evidence vs. Mutating Processes

**Least privilege** in Kubernetes means granting only the specific verbs, resources, and namespaces required—never handing out `cluster-admin` just to inspect stack traces. Reading logs needs `get pods/log`, whereas `kubectl exec`, `kubectl debug`, and `port-forward` carry higher risk by exposing container filesystems, Secrets/env, or process state.

| Need | Typical Kubernetes Permission | Risk |
| --- | --- | --- |
| View Pods/Deployments/ReplicaSets/Events | `get/list/watch` on target resources | Exposes metadata, annotations, infrastructure layout |
| Read container logs | `get` on `pods/log` | Logs may leak PII, tokens, or sensitive stack details |
| Execute commands in Pods | `create` on `pods/exec` | Can read files, env/mounted Secrets, or alter process state |
| Attach ephemeral debug containers | `update` on `pods/ephemeralcontainers` plus read rights | Mutates Pod, introduces debug images, shares process namespace |
| Port-forward to Pod endpoints | `create` on `pods/portforward` (plus Pod read rights) | Bypasses standard ingress/auth controls; reaches internal ports |
| Read Metrics API | Access on `metrics.k8s.io` per cluster config | Reveals activity and resource profiles of co-located workloads |

### 8.1. Example Read-Only Role for Incident Observers

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: java-observer
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["events.k8s.io"]
    resources: ["events"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: java-observer-binding
  namespace: shop
subjects:
  - kind: Group
    name: platform-java-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: java-observer
  apiGroup: rbac.authorization.k8s.io
```

`platform-java-observers` is an illustrative group; the cluster must authenticate that group from your identity provider. This Role grants **neither** `pods/exec`, `pods/ephemeralcontainers`, nor Secret read access. It covers Pod/log/Event/workload viewing in one namespace—not Nodes, Metrics API, or external observability backends. Log access still requires retention, audit, and data-classification controls.

### 8.2. Elevated Diagnostic Permissions: Separate Roles and Time Bounds

When thread dumps or JFR are genuinely required in production, approved responders can receive `create` on `pods/exec` in the target namespace via a **separate Role**, audited, time-bounded, and revoked post-incident. **Rule snippet only** (never merge into the default observer Role):

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods/exec"]
    verbs: ["create"]
```

Never equate `pods/exec` with "only allowed to run `jcmd`": RBAC cannot restrict shell commands executed inside a container. To constrain commands to specific apps or diagnostic actions, combine tool brokers or controlled collection workflows, admission/security policies, auditing, and isolated namespaces/ServiceAccounts. Log **who, which incident, which Pod UID, when, and why** for every temporary grant.

Verify effective permissions beforehand:

```bash
kubectl auth can-i get pods -n shop
kubectl auth can-i get pods/log -n shop
kubectl auth can-i create pods/exec -n shop
kubectl auth can-i update pods/ephemeralcontainers -n shop
kubectl auth can-i create pods/portforward -n shop
```

`kubectl auth can-i` evaluates Kubernetes API authorization for your current context; backend log/metric/trace permissions, network policies, and filesystem permissions are **independent layers**. Never use impersonation unless authorized and approved. Keep `exec`, debug, and `port-forward` sessions tightly scoped and short-lived.

### 8.3. Auditing and Sensitive Data in Evidence

Logs may hold PII, JFR captures runtime behavior, and heap dumps can hold live tokens and customer records. Apply **data minimization**: capture only the right Pod and time range, strip unnecessary data, encrypt at rest and in transit, restrict downloads, log audits, enforce retention limits, and purge temp files per procedure. Never commit heap dumps to Git or drop them in public chat. If captured diagnostics reveal leaked credentials, follow incident notification and secret rotation procedures immediately.

## 9. Runbook for Investigating Slow or Restarting Java Services

This runbook assumes read access in namespace `shop`; live JVM diagnostic steps require extra permissions and approvals. The goal is **collecting enough evidence to decide**, not collecting everything indiscriminately.

### Step 1 — Establish Impact and Scope

Record UTC timestamps, failing endpoints, error rates, p95/p99 latency, Pod/zone counts, image digest, and rollout/HPA times. If impact is spreading, prioritize stabilizing user traffic via team incident procedures; never let dump collection block mitigation.

### Step 2 — Check Kubernetes Before the JVM

```bash
kubectl config current-context
kubectl -n shop get deployment catalog -o wide
kubectl -n shop get pods -l app=catalog -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop get hpa
kubectl -n shop top pod --containers
```

Check `desired`/`updated`/`availableReplicas`, restarts, termination reasons, node pressure, and CPU/memory requests/limits. `Pending`, `ImagePullBackOff`, failed readiness, and Services without healthy endpoints often explain outages **without touching the JVM**.

### Step 3 — Gather Logs and Correlate with Traces

Inspect live and `--previous` logs on affected Pods, pick representative failing trace IDs, and examine downstream spans alongside app logs in the same window. Check error classes, durations, retry storms, timeouts, and pool exhaustion—avoid blaming root cause on exception names alone. If central logs or trace backends have gaps, document **evidence gaps** instead of assuming zero errors.

### Step 4 — Form and Test Hypotheses Using Metrics

| Hypothesis | Priority Evidence |
| --- | --- |
| Heap/GC driving latency | Post-GC heap, pause time/count, allocation rate, JFR GC events if needed |
| CPU limit throttling | Cgroup CPU usage, throttled periods, CPU limits, latency timeline |
| Pool/thread exhaustion | Active/waiting queues, DB connections, thread states, waiting trace spans |
| Downstream failures | Downstream trace latency/status, retries, connection errors, dependency metrics |
| Probe/restart mismatch | Pod events, startup/liveness failures, `--previous` logs, cold-start times |

If metrics and traces already prove the cause, skip JFR/heap dumps. Otherwise, escalate cleanly per the Section 6 risk table.

### Step 5 — Run Targeted JVM Diagnostics and Preserve Evidence

Confirm Pod UID/PID, JDK/tools, permissions, and resource headroom. Prefer `jcmd VM.flags`/`GC.heap_info` or brief thread dumps; use time-boxed JFR for temporal behavior; reserve heap dumps as high-risk last resorts. Store artifacts in an approved vault with timestamps, hashes, collector identity, rationale, and strict read controls. Document any capture blocks (missing JDK tools or RBAC) instead of bypassing controls.

### Step 6 — Verify Remediation and Close the Incident

After deploying fixes to app code, JVM flags, requests/limits, DB pools, or rollouts, monitor Pod readiness, restart rates, HPA behavior, and **user SLOs** across a meaningful window. Compare before/after logs, metrics, and traces, document changed configs/commits, note rollback decisions, and file observability gaps (missing GC metrics, broken log-trace correlation, or missing safe diagnostic workflows).

## 10. Four Classic Diagnostic Scenarios

### 10.1. Confusing Java `OutOfMemoryError` with Pod `OOMKilled`

A Pod has a `768Mi` limit with JVM heap set near `700Mi`, leaving metaspace, agents, direct buffers, and thread stacks unaccounted for. The Pod restarts with `OOMKilled` even though prior heap charts looked unconcerning. **Reasoning:** cgroup limits bound total memory; JVM heap is only part of it. Inspect `lastState.terminated.reason`, container working set/RSS, JVM flags, peak memory, and pre-restart logs. Rebalance heap and native headroom from measurements and check for unbounded buffers/leaks—**never** blindly raise the memory limit alone. If a dump is needed, reproduce in staging since `OOMKilled` processes rarely write dumps.

### 10.2. Slow API with Low Java CPU and Normal GC

Traces show 1.5 out of 1.8 seconds spent in the `inventory` span while heap/GC metrics look calm. Thread dumps show many threads waiting on sockets or connection pools. **Reasoning:** low CPU does not mean the app is healthy—it can be blocked waiting on downstreams. Inspect pool saturation, timeouts, retries, and dependency errors; enforce timeouts, bulkheads, and backpressure. Letting CPU HPA scale up API Pods while a DB/pool is stuck can worsen the outage.

### 10.3. Moderate CPU Usage Yet Latency Spikes from Throttling

A Pod has a low CPU limit while requests need short CPU bursts. Average CPU looks moderate, yet `container_cpu_cfs_throttled_periods_total` jumps alongside p99 latency. **Reasoning:** CPU quotas clip short bursts and queue threads. Cross-check CPU requests/limits, cgroup metrics, node load, and JFR/profiles; test tuning limits/requests or controlled scaling while watching SLOs. Throttling metrics alone do not prove every latency issue is CPU-bound.

### 10.4. `CrashLoopBackOff` After a Java Rollout

After an image update, new Pods fail liveness before JVM/Spring finishes booting; pre-restart logs show warm-up in progress and `kubectl describe` shows probe failures. **Reasoning:** separate real boot failures from overly impatient probes. Check `startupProbe`, liveness/readiness thresholds, image/ConfigMap/Secret references, memory, and dependencies. Tune probes to real startup timing or roll back if the new build is broken—never delete health checks to mask bugs or alter JVM flags without evidence.

## 11. Checklist and Self-Study Questions

| Question Before Concluding | Required Condition |
| --- | --- |
| Are Pod/container and UTC window identified? | Clear cluster, namespace, Pod UID, image, and time range |
| Checked prior logs after restarts? | Checked `--previous`/central logs, aware of retention limits |
| Do metrics cover app, JVM, and cgroup layers? | Request SLIs, GC/heap/threads, and container CPU/memory where available |
| Do traces follow requests across services? | Trace/span IDs, sampling rate, and instrumentation gaps understood |
| Confirmed the fault is inside the JVM? | Ruled out scheduling, networking, Service endpoints, and downstreams |
| Selected tools by risk level? | Avoided heap dumps when logs/metrics/traces suffice |
| Are collection permissions minimal and approved? | Dedicated read Role; exec/debug only when justified with audit/expiry |
| Is evidence safe to share? | Scrubbed PII/Secrets, encrypted, properly stored with retention |
| Did remediation improve user experience? | Before/after comparison across SLOs, logs, metrics, and traces |

### Practice Questions

1. A Pod reports `OOMKilled` while logs contain no `OutOfMemoryError`. Is this contradictory? Name at least four off-heap memory consumers that count toward container memory.
2. When a Pod has restarted three times, what do `kubectl logs` and `kubectl logs --previous` return, and why is centralized logging essential for older incidents?
3. A trace shows 90% of request time spent waiting on the database. What should you measure before taking a JFR recording or heap dump, and why might adding replicas fail to help?
4. Metrics Server shows low CPU yet request latency spikes. What metrics/evidence separate CPU throttling, GC pauses, and lock contention?
5. `jcmd` is missing in a distroless image. List three alternatives and the permission/security prerequisites for using an ephemeral debug container.
6. How does `get pods/log` differ from `create pods/exec`, and why cannot Kubernetes RBAC guarantee an `exec` user runs only `jcmd`?
7. Before taking a production heap dump, which risks must you evaluate regarding disk space, latency, PII, encryption, and retention?
8. An app log contains a `trace_id`, yet the trace backend finds nothing. Can you conclude the request never occurred? Explain the roles of sampling, collector outages, and context propagation.

### References

- [Kubernetes: Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — container stdout/stderr, logging pipelines, and retention constraints.
- [Kubernetes: Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — Pod diagnostics, `exec`, and ephemeral containers.
- [Kubernetes: Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests/limits, CPU, and memory cgroups.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — permissions on resources and subresources.
- [OpenTelemetry Java Instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/) — Java agent, context propagation, and telemetry.
- [Oracle JDK `jcmd` Reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — thread dumps, JFR, heap, and JDK-supported diagnostic commands.

**Completion criteria:** given a Java incident on Kubernetes, an operator pinpoints the affected Pod and time window, correlates logs, metrics, and traces with container and JVM state, chooses diagnostics proportional to risk, collects evidence with least privilege, and verifies SLO recovery. The goal is **safe, evidence-backed diagnosis**, not running as many debug commands as possible.
