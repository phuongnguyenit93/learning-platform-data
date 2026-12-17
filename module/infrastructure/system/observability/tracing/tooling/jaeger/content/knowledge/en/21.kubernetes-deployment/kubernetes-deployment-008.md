# CPU and Memory Limits, OOM Risk, and Throughput Throttling

## Objectives

When running Jaeger v2 on Kubernetes, resource requests and limits directly impact the ability to ingest OTLP, process spans, consume from Kafka, write to storage, and serve queries. A Pod may remain `Running` while experiencing CPU throttling that increases latency, or get `OOMKilled` when memory exceeds its cgroup limit. Both situations can cause consumer lag, queue backlogs, export errors, and trace gaps.

Jaeger v2 is commonly deployed across Collector, Ingester, and Query roles. Collector ingests traces via OpenTelemetry/OTLP and pushes data into the pipeline; Ingester reads from Kafka if buffering is used and writes to storage; Query reads from storage and returns results to the UI/API. Each role has a distinct resource profile. Combining multiple roles in one process or Pod makes workloads contend for the same CPU and memory, so you must understand which components run inside the container before setting limits.

After this lesson, you will be able to:

- Distinguish CPU/memory requests and limits in Kubernetes.
- Recognize CPU throttling, `OOMKilled`, and eviction due to node pressure.
- Explain memory consumption sources in Collector, Ingester, and Query.
- Set resource budgets according to workload and actual traffic levels.
- Place `memory_limiter` at the right position in the OpenTelemetry traces pipeline.
- Tune batching, queues, and concurrency to prevent unbounded memory growth.
- Scale Collector/Ingester/Query without exceeding partition or storage limits.
- Diagnose dropped traces, growing lag, or slow Queries caused by resource constraints.

## Requests and Limits in Kubernetes

Kubernetes manages CPU and memory per container. If a Pod contains multiple containers (such as Jaeger plus a sidecar), the Pod's total requests/limits equal the sum across its containers.

| Property | CPU | Memory |
|---|---|---|
| `requests` | CPU amount used by the scheduler for placement and relative CPU shares | Memory reserved on the node by the scheduler |
| `limits` | Maximum CPU quota; container may be throttled when exceeded | Hard limit; exceeding it may trigger the kernel OOM killer to terminate the process |
| When resources are scarce | CPU is shared/throttled depending on quota and node load | Container may be `OOMKilled` or Pod evicted under node pressure |

CPU request is not a ceiling. If a container requests `500m` with no limit, it can use more than half a core when spare CPU exists on the node. A CPU limit of `1` restricts the container to roughly one core on average per quota period; the process is not killed, just throttled when exhausting its quota.

Memory request is also not a usage ceiling. A container with a `1Gi` request and `2Gi` limit can consume nearly 2 GiB before OOM kill, yet the scheduler only counts the request when placing Pods onto nodes. If many Pods grow in memory simultaneously, the node can suffer memory pressure before individual containers hit their limits.

### CPU and Memory Units

- `1` CPU equals one vCPU/core in Kubernetes notation.
- `500m` is 500 millicores, equivalent to half a CPU.
- `100m` is one-tenth of a CPU.
- `Mi` is mebibytes; `Gi` is gibibytes.
- `1Gi` equals `1024Mi`; `1G` is a decimal unit and is not equivalent to `1Gi`.

In manifests, write `memory: 1Gi` rather than `memory: 1G` when binary units are intended. Never specify CPU or memory values without units when units are expected.

## CPU Throttling and Impact on Throughput

CPU limits are enforced by Kubernetes via Linux cgroups quotas. When a container exhausts its quota within a period, threads may be paused until the next period. This is called CPU throttling.

CPU throttling can happen even when the node has idle CPU, because the container hits its individual quota. Typical consequences for Jaeger include:

- Collector processes OTLP slower, growing batch processor and exporter queues.
- Kafka producers publish slower, filling Collector queues and increasing retries.
- Ingester decodes/converts spans slower, increasing consumer lag and slowing offset commits.
- Storage exporter lacks CPU to encode bulk requests or parse responses.
- Query serializes results, constructs trace trees, and serves large responses more slowly.
- Health/readiness probes can time out if configured too tightly relative to the CPU budget.

Do not simply add replicas when CPU throttling stems from an overly low limit. If every replica is throttled, adding replicas can increase aggregate demand and pressure brokers/storage without fixing per-Pod CPU starvation.

### When Should You Set a CPU Limit?

CPU limits isolate workloads and protect nodes from runaway CPU consumption. However, overly low limits cause periodic throttling and unpredictable latency. For latency-sensitive observability workloads, many organizations set explicit CPU requests and either leave sufficient headroom in limits or enforce quotas at the node/namespace level per platform policy.

No single CPU limit fits every role. Collector handles OTLP bursts and encoding/exporting; Ingester handles decoding, batching, and storage clients; Query handles searching, JSON serialization, and trace visualization. Measure each role under realistic traffic before choosing requests/limits.

## Memory Limits, OOMKilled, and Node Pressure

A memory limit is a hard cap at the container level. If memory usage exceeds cgroup allocation capacity, the kernel may select a process in the cgroup to OOM-kill. Kubernetes then typically reports container termination reason `OOMKilled` and restarts the container if allowed by the restart policy.

OOM does not come solely from the Go heap. Container memory can include:

- Process heap and live objects.
- Goroutine/thread stacks.
- OTLP/gRPC, Kafka fetch, and producer buffers.
- Batch processors, exporter queues, and retry backlogs.
- Storage clients, bulk request/response payloads, and compression buffers.
- Caches, index metadata, `mmap`, and native allocations.
- Sidecars or other processes sharing the container (if the image runs multiple processes).

### OOMKilled vs. Eviction

| Condition | Cause | Typical Indicators |
|---|---|---|
| Container `OOMKilled` | Container exceeded memory cgroup limit or triggered kernel OOM kill | `lastState.terminated.reason: OOMKilled`, exit code typically 137 |
| Pod `Evicted` | Node experienced memory/disk/PID pressure and kubelet evicted the Pod | Pod phase `Failed`, reason `Evicted`, events citing node pressure |
| Process exited | Application called exit or crashed from another error | Termination reason may be `Error`, logs show panic/fatal |
| Liveness probe restart | Repeated probe failures caused kubelet to restart the container | Events show `Liveness probe failed`; not necessarily OOM |

Exit code 137 usually corresponds to SIGKILL, which alone is not proof of OOM. Check termination reasons, Pod events, node events, and logs prior to container restart. If node pressure caused eviction, raising the container memory limit may not help; inspect node-wide capacity and requests.

### QoS Classes and Eviction

Kubernetes assigns each Pod a QoS class based on the requests/limits of all its containers:

- **Guaranteed:** every container has equal CPU and memory requests and limits with valid values.
- **Burstable:** at least one request/limit is set without meeting Guaranteed criteria.
- **BestEffort:** no CPU/memory requests or limits are declared on any container.

When a node runs short of resources, QoS class and usage relative to requests influence eviction order and OOM scores. BestEffort has the highest eviction risk; Burstable may be evicted when exceeding requests; Guaranteed has stronger protection though it is not immune to node-level OOM in all scenarios. Do not force every workload into Guaranteed solely to alter eviction order if doing so prevents scheduling or wastes resources.

## Memory Consumption Sources by Jaeger Role

### Collector

Collector handles many concurrent OTLP requests. Memory grows with in-flight span count, attribute/event sizes, batch sizes, exporter queues, retries, and network buffers. With a Kafka exporter, producer queues and pre-Kafka batches also consume memory. When writing directly to storage, storage exporter queues and bulk buffers consume substantial memory.

During traffic spikes, memory can climb rapidly before CPU peaks. Large batches reduce per-request overhead while holding more spans in memory and increasing flush latency. Oversized queues can turn a brief outage into memory exhaustion if backpressure is absent.

### Ingester

Ingester reads records from Kafka, decodes OTLP, converts spans, and writes to storage. Memory depends on consumed partition count, fetch size, in-flight record count, storage exporter queues/batchers, and bulk write sizes.

When using `wait_for_result` to hold offsets until storage writes complete, consumed partition count affects how many records can simultaneously wait in the batcher. Increasing partitions increases concurrency and batcher occupancy, raising memory requirements. Adding Ingester replicas cannot exceed the consumer group's partition count.

If storage slows down, queues fill and consumer lag rises. When queues are bounded, backpressure slows the receiver—this is intentional behavior to avoid unbounded memory growth. Never remove queue limits solely to make a lag dashboard look smaller.

### Query

Query handles trace searches, Trace ID lookups, and auxiliary APIs. Queries spanning wide time ranges, high limits, or traces with huge span counts build large responses and object graphs in memory. Concurrent Search requests also elevate heap and CPU usage.

Query rarely shares the same resource profile as Collector. Increasing Collector resources will not fix Query OOMs; measure and size them independently. Capping query limits, lookback windows, response sizes, and concurrency can be more effective than endlessly raising memory limits.

## Setting Resource Requests/Limits by Role

The examples below only illustrate how to declare resources. These numbers are not universal sizing defaults for every Jaeger deployment; substitute measurements from your own cluster.

### Collector Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-collector
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jaeger-collector
  template:
    metadata:
      labels:
        app: jaeger-collector
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/config.yaml"]
          resources:
            requests:
              cpu: "500m"
              memory: "768Mi"
            limits:
              cpu: "2"
              memory: "1536Mi"
```

Collector needs enough CPU for ingest peaks and enough memory for in-flight batches/queues. If OTLP traffic has sharp bursts, consider adding replicas, tuning batches, and sizing exporter queues rather than merely raising memory limits.

### Ingester Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-ingester
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jaeger-ingester
  template:
    metadata:
      labels:
        app: jaeger-ingester
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/ingester.yaml"]
          resources:
            requests:
              cpu: "1"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "2Gi"
```

Ingester needs CPU for decoding and storage writes, and memory for Kafka fetches and exporter batches. Replica count must align with partition count and storage write capacity. If storage is the bottleneck, over-scaling Ingester can overload storage further.

### Query Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-query
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: jaeger-query
  template:
    metadata:
      labels:
        app: jaeger-query
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/query.yaml"]
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "2Gi"
```

Query sizing depends on Search concurrency, trace sizes, storage latency, and response payloads. If Query hits OOM on broad searches, tighten `limit`, lookback, or concurrency before endlessly raising memory.

These Deployment examples illustrate resource blocks and role separation. To run them in practice, add volume/config mounts, ports, probes, service accounts, security contexts, labels/selectors, and the matching Jaeger component config. Do not reuse a single config enabling all roles across every Pod if your goal is independent scaling.

## Using memory_limiter in the OpenTelemetry Pipeline

The `memory_limiter` processor reduces the risk of Collector exceeding its memory budget. It monitors process memory usage and temporarily rejects data when exceeding the soft limit; at the hard limit, it can trigger GC and keep rejecting data until memory drops.

In the traces pipeline, place `memory_limiter` first in the processor list to apply backpressure early, before batching and exporter queues:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1200
    spike_limit_mib: 200
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

The example sets `limit_mib` below the container memory limit to leave headroom for runtime overhead, network buffers, and memory unobserved by the processor. `spike_limit_mib` reserves spike headroom; the effective soft limit sits below the hard limit by the spike allowance. Choose values from your actual memory limit and measured peak rather than copying `1200/200` blindly.

`memory_limiter` does not replace the Kubernetes memory limit. Kubernetes remains the final cgroup boundary. The processor only exerts pipeline backpressure; if applications retry, sender retry budgets and buffers still matter. If downstream queues are too large or a component ignores retryable errors, memory can still grow.

### Processor Ordering and Batching

Place the memory limiter before the batch processor. If the batch processor runs first, data is already buffered into batches and occupies memory before the limiter can act. With multiple pipelines, configure the limiter appropriately per pipeline and watch total process memory.

Batch processor settings:

- `timeout`: maximum wait time before flushing a batch.
- `send_batch_size`: threshold triggering a batch send.
- `send_batch_max_size`: hard cap on items per batch if set.

Larger batch sizes improve throughput by reducing request count, at the cost of higher memory usage and latency. If using Jaeger Ingester with Kafka and `wait_for_result`, adhere to Jaeger durability settings; do not insert a Batch Processor into an Ingester pipeline if it marks offsets committed before storage writes complete.

## Queues, Concurrency, and Backpressure

Queues absorb bursts at the cost of memory or disk. Identify whether a queue is sized by request count, item count, or bytes. With variable-sized spans, byte-based queues make memory usage easier to predict than batch-count queues.

Operational principles:

- Size queue capacity for short bursts; do not use queues to mask chronic throughput deficits.
- Prefer persistent queues when data must survive process restarts and the component supports them.
- Use blocking/backpressure when data preservation is critical and upstreams support retries.
- Use controlled rejection/dropping when queues fill if latency demands prioritizing availability; monitor dropped spans.
- Align max batch sizes with memory budgets and storage bulk limits.
- Increase exporter consumers cautiously; excessive concurrent writes can slow storage down.

For Kafka Ingester, partition count determines maximum consumer concurrency in a group. With storage exporter `wait_for_result`, partition count also influences how many records wait concurrently in the batcher. Increasing partitions and concurrency raises in-flight memory; size across brokers, Ingester, and storage together.

## CPU and Memory Autoscaling

Horizontal Pod Autoscaler (HPA) typically computes CPU utilization relative to CPU requests. Thus, omitting CPU requests prevents utilization metrics from calculating properly. HPA CPU targets also do not directly reflect Kafka lag, storage latency, or Query concurrency.

Role-based strategies:

| Role | Useful Scaling Signals | Limits to Remember |
|---|---|---|
| Collector | CPU, OTLP request rate, exporter queue, send failures | Downstream storage/Kafka can be the true bottleneck |
| Ingester | Kafka consumer lag, records/bytes consumed, storage write latency | Useful replicas are capped by partition count |
| Query | CPU, request rate, p95 latency, concurrent searches, memory working set | Storage query capacity and response sizes also bound scaling |

Memory utilization is not always a reliable HPA signal. Processes may retain allocated heap after load subsides, preventing memory-based scale-down. If memory rises due to queue backlogs, address throughput or backpressure instead of merely adding Pods.

For Kafka Ingester, lag metrics/KEDA or custom metrics can drive backlog scaling. Cap `maxReplicas` at no more than meaningful partition counts, and confirm storage can handle extra concurrent writes. For Collector, HPA on CPU or request rate works well when downstream Kafka/storage has sufficient capacity.

## Readiness, Liveness, and Resource Limits

CPU throttling can slow down probes. Overly tight probe timeouts can cause Pods to restart repeatedly even while the process works. Liveness should catch stuck processes; readiness should reflect role-specific traffic readiness. Do not fail liveness merely on transient storage failures if restarting does not aid recovery.

Recommendations:

- Use `startupProbe` if the component needs time to initialize or connect to storage.
- Set `timeoutSeconds` and `failureThreshold` based on latency under node load, not idle state.
- Collector readiness should reflect architectural ability to receive/export; consider shedding traffic when downstream cannot keep up and queues are nearly full.
- For Ingester, readiness should avoid reporting healthy if the consumer stops advancing offsets or the backend cannot write, if measurable by the readiness signal.
- Avoid liveness probes directly testing every external dependency; a storage outage does not mean Jaeger processes need restarting.

## Resource Sizing Workflow

1. **Separate roles:** clarify whether Pods run Collector, Ingester, Query, or combined components.
2. **Establish a baseline:** send representative traffic with production-like span sizes and attributes.
3. **Measure CPU:** record average, p95, peak, and CPU throttled time under normal and peak load.
4. **Measure memory:** track working set, RSS/heap if available, peak, and queue occupancy.
5. **Measure downstream:** Kafka produce/consume rates, consumer lag, and storage write/query latency.
6. **Set requests:** base on steady-state usage so the scheduler places Pods on appropriate nodes.
7. **Set limits:** choose CPU limits with headroom; memory limits must exceed peak with buffer while staying within node capacity.
8. **Add memory limiter:** place below the container memory limit to catch spikes before OOM.
9. **Test bursts and outages:** observe queue growth, backpressure, retries, and recovery.
10. **Verify draining:** confirm components drain backlogs faster than new incoming traffic.
11. **Configure alerts:** CPU throttling, `OOMKilled`, memory working set, queue full, Kafka lag, and storage errors.
12. **Re-evaluate after changes:** Jaeger versions, instrumentation, span attributes, and traffic profiles alter resource usage.

Never size based solely on idle measurements. Use peak and p95 under representative load, plus headroom for bursts, rolling updates, and node scheduling.

## Diagnosing with kubectl and Metrics

### Checking Pod Status and Termination Reason

```bash
kubectl get pods -n observability -o wide
kubectl describe pod jaeger-collector-xxxxx -n observability
kubectl get pod jaeger-collector-xxxxx -n observability \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" reason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" restarts="}{.restartCount}{"\n"}{end}'
```

`describe` shows events, restart counts, requests/limits, and container states. JSONPath quickly reveals the previous termination reason. If `lastState` is empty, the container has had no prior termination.

### Checking Current CPU and Memory

```bash
kubectl top pods -n observability
kubectl top pod jaeger-collector-xxxxx -n observability --containers
```

`kubectl top` requires Metrics Server and shows near-real-time snapshots; it does not replace historical metrics. Use Prometheus/cAdvisor or your metrics platform for trends and peaks.

Useful metrics:

| Metric | Meaning |
|---|---|
| `container_cpu_usage_seconds_total` | Consumed CPU time |
| `container_cpu_cfs_throttled_seconds_total` | CPU time throttled by quota |
| `container_cpu_cfs_throttled_periods_total` | Number of throttled periods |
| `container_memory_working_set_bytes` | Container working set memory |
| `container_memory_rss` | Resident memory per available cgroup metrics |
| `kube_pod_container_status_restarts_total` | Total container restarts |
| `kube_pod_container_status_last_terminated_reason` | Latest termination reason when provided by `kube-state-metrics` |

Metric names may vary across cAdvisor, kubelet, and monitoring stack versions. Filter by namespace, pod, and container labels to isolate the target workload.

### Distinguishing CPU Saturation from Throttling

CPU usage below the limit does not rule out throttling. A container can burn through its quota early in a period and get paused, making average CPU look low. Check throttled period ratios and throttled seconds alongside p95 latency.

If CPU usage is high while throttling is low, the process may be bounded by node contention, locks, I/O, or downstream waits. If throttling is high, raise the CPU limit or remove it per approved policy, then compare latency and throughput.

### Distinguishing OOM from a Memory Leak

A brief memory spike from a large batch differs from steady monotonic growth over time. Compare working set, process heap/GC metrics, queue sizes, and request rates. If memory climbs with queue backlog and drops once drained, it indicates buffering. If memory rises continuously under flat traffic and unchanged queues, investigate retained objects, caches, or leaks.

## Troubleshooting Table

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Collector `OOMKilled` on traffic burst | Oversized batch/queue, missing memory limiter, or low container limit | Reduce batch/queue, set `memory_limiter`, and raise headroom based on measurements |
| Collector CPU throttling, rising OTLP latency | Low CPU limit or excessive concurrency | Measure throttled time, raise CPU budget, or scale Collector |
| Growing Kafka producer queue | Insufficient Collector CPU, slow brokers, or network errors | Check CPU, producer errors, broker throughput, and queue capacity |
| Ingester OOM when storage slows | Accumulated fetches/in-flight records and exporter batches | Lower batch/fetch/concurrency, set queue byte limits, and restore storage |
| Ingester lag grows while CPU stays low | Slow storage writes, paused partitions, or skewed partition assignments | Check storage latency, group assignment, and topic/partition/offset |
| Adding Ingester replicas does not reduce lag | Replicas exceed partition count or storage is saturated | Compare active consumers, partition count, and storage capacity |
| Query OOM on broad Searches | Large lookback/limit, huge traces, or high concurrency | Cap queries, shrink response sizes, and scale Query cautiously |
| Pod `Evicted` without hitting container memory limit | Node memory/disk/PID pressure | Inspect node conditions, requests, and overall node load |
| Continuous Pod restarts via probes | CPU throttling or overly tight probe timeouts | Tune probes and resource budgets; check events |
| Queue fills after storage outage | Outage outlasts queue capacity or slow drain rate | Increase persistent capacity, inspect retries, and verify drain rate |
| Missing traces after OOM | In-memory queue lost on kill or exporter had not confirmed writes | Use persistent buffering/Kafka and appropriate delivery guarantees |

## Guided Practice

### Exercise 1: Observing CPU Throttling

1. Deploy Collector with low CPU request/limit in a test environment.
2. Generate steady OTLP load and gradually increase concurrency.
3. Observe CPU usage, throttled periods, and export latency.
4. Raise the CPU limit or adjust requests per cluster policy.
5. Compare throughput, p95 latency, and throttled time.

### Exercise 2: Creating Controlled Memory Pressure

1. Run Collector with an appropriate memory limit and `memory_limiter` set below the limit.
2. Generate spans with many attributes/events or increase batch sizes in the test environment.
3. Observe memory working set and `memory_limiter` response.
4. Check receiver/exporter errors and sender retries.
5. Verify the container is not `OOMKilled` when the limiter works properly.

### Exercise 3: Ingester Lag and Storage Bottleneck

1. Create a Kafka topic with a known partition count.
2. Run Ingester with an appropriate replica count.
3. Slow down storage writes in the test environment.
4. Observe consumer lag, exporter queues, and memory.
5. Adjust batch/concurrency step by step, changing one variable at a time.
6. Restore storage speed and measure backlog drain time.

### Exercise 4: Distinguishing OOMKilled from Eviction

1. In a test namespace, set a low memory limit to reproduce `OOMKilled`.
2. Inspect `lastState.terminated.reason` and Pod events.
3. Separately observe a node pressure/eviction scenario if a suitable lab environment exists.
4. Compare termination reasons, events, and node conditions.
5. Document how to identify the root cause before changing resource limits.

**Expected outcome:** ability to pinpoint which container/role is constrained, distinguish throttling from OOM/eviction, and adjust resources, queues, or concurrency based on metrics.

## Pre-Production Checklist

- [ ] Collector, Ingester, and Query roles separated or combined resource totals calculated.
- [ ] CPU/memory requests declared for every container.
- [ ] CPU limits provide enough headroom to prevent sustained throttling.
- [ ] Memory limits exceed peak working set with adequate margin.
- [ ] `memory_limiter` placed before batch processors in relevant pipelines.
- [ ] Memory limiter set below the container limit and sized for spikes.
- [ ] Batch sizes, exporter queues, and Kafka fetches bounded by byte/memory budgets.
- [ ] Ingester replicas aligned with Kafka partition counts.
- [ ] Storage has capacity for expected concurrency and bulk sizes.
- [ ] HPA has CPU requests and scaling signals matching actual bottlenecks.
- [ ] Readiness/liveness/startup probes tolerate real load and startup timings.
- [ ] Alerts configured for CPU throttling, memory working set, `OOMKilled`, eviction, and restarts.
- [ ] Alerts configured for exporter queue full, Kafka consumer lag, and storage write failures.
- [ ] Load tests executed in staging for bursts, storage outages, and backlog draining.
- [ ] Verified traces remain searchable after rollouts/restarts with no unexpected data loss.

## Principles to Remember

CPU limits cause throttling when containers hit quota; memory limits are hard caps that can trigger `OOMKilled`. Requests govern scheduling and influence QoS/eviction rather than acting as usage caps. Collector spends memory on OTLP buffers, batches, and exporter queues; Ingester on Kafka fetches, in-flight records, and storage batches; Query on search results and trace graphs. Place `memory_limiter` first in pipelines, bound batches/queues, scale on the right signals, and measure both CPU throttling and memory working set. Distinguish `OOMKilled` from node eviction before adjusting resource limits.

## References

- [Kubernetes Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits, CPU throttling, and memory enforcement.
- [Kubernetes Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — Guaranteed, Burstable, and BestEffort.
- [Kubernetes Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — eviction under node memory, disk, or PID scarcity.
- [OpenTelemetry Collector Memory Limiter Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/memorylimiterprocessor) — soft/hard memory limits and backpressure.
- [OpenTelemetry Collector Batch Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/batchprocessor) — batch timeout and batch sizing.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — component pipelines, processors, exporters, and storage.
- [Jaeger v2 Kafka Storage](https://www.jaegertracing.io/docs/2.23/storage/kafka/) — Ingester, partitions, and storage throughput.
