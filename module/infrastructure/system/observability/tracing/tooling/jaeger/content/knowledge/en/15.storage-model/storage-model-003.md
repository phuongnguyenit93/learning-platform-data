# In-Memory Storage: Capacity Limits and Data Lifecycle

Jaeger v2 can store traces directly in process memory using **memory storage**. This approach is convenient for learning, local development, demos, or running integration tests because no separate storage management system needs to be deployed. In return, data resides solely in the RAM of the Jaeger process, is bounded by a configured trace limit, and is lost when the process stops or restarts.

Memory storage suits environments with ephemeral data where losing traces is acceptable. It provides no data durability, no data sharing across replicas, and no guarantee of retaining traces for a fixed duration. When the limit is exceeded, storage must evict old traces to accept new data. Thus, a trace sent successfully may no longer remain in memory after the system ingests many additional traces.

An essential point to understand is that **a trace-count limit is neither an exact byte limit nor a time-based retention**. A small trace and a trace with thousands of spans, many events, and attributes can consume vastly different amounts of RAM. How long a trace remains queryable depends on ingest rate, trace size, and memory pressure at that time.

## How Does Memory Storage Work?

In Jaeger v2, storage is declared via the Jaeger Storage Extension. The trace pipeline writes spans to the named backend; the Jaeger Query Extension references the same backend to read traces and serve the UI/API.

~~~mermaid
flowchart TD
    A["Application / OpenTelemetry SDK"] -->|"OTLP"| B["Jaeger v2 receiver"]
    B --> C["Traces pipeline"]
    C --> D["Jaeger storage exporter"]
    D --> E[("Memory storage in RAM")]
    E --> F["Jaeger Query Extension"]
    F --> G["Jaeger UI / Query API"]
    H["max_traces limit"] -. "Controls capacity" .-> E
    I["Process restart / crash"] -. "Clears data in RAM" .-> E
~~~

Memory storage keeps traces in the memory of the running process. Query reads data from that exact backend. If the process restarts, a fresh memory region is initialized and old traces are not recovered from disk.

Key properties:

- **Process-local**: data resides only in the memory of the process hosting memory storage.
- **Volatile**: restarts, crashes, OOM kills, or Pod replacements lose all data.
- **Bounded**: the number of retained traces is capped by `max_traces`.
- **No replication**: different processes/Pods do not automatically share the same memory space.
- **No time-based retention**: the capacity limit governs retention, not a guaranteed TTL.

## Configuring Memory Storage in Jaeger v2

Example Jaeger v2 configuration using a memory backend with a 100,000-trace limit:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: local_memory

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
~~~

In this configuration:

| Component | Role |
| --- | --- |
| `jaeger_storage` | Initializes the storage extension and backends |
| `local_memory` | Name assigned to the memory backend in configuration |
| `memory.max_traces` | Limits the number of traces the backend retains |
| `jaeger_storage_exporter` | Writes traces from the pipeline to the designated backend |
| `jaeger_query.storage.traces` | Selects the backend the Query Extension uses to read traces |
| `service.extensions` | Enables the storage and query extensions in the process |
| `service.pipelines.traces` | Receives OTLP and routes traces to the storage exporter |

The backend name in the exporter and Query Extension must point to the same storage configuration. If the exporter writes to `local_memory` while query reads a different backend, traces will not appear in the UI even though the ingest pipeline continues working.

`max_traces` limits trace count, not span count. One trace can contain many spans and consume far more space than a typical trace. The value `100000` in the example is for illustration only; choose a limit based on allocated RAM, actual trace sizes, and test traffic. Do not copy a large number into a low-memory environment.

## Capacity Limits: Trace Count Does Not Equal Byte Count

Memory storage caps the number of traces it keeps. However, actual RAM usage also depends on the structure of each trace:

- Number of spans in the trace and parent-child relationships.
- Number and size of span attributes.
- Number of events, links, and exception metadata.
- Repeated resource attributes or data held in internal structures.
- Object, map, slice, and runtime allocator overhead.
- Auxiliary memory for queries and other components in the same process.

For example, two workloads both holding 20,000 traces can consume very different amounts of RAM. A workload with short traces, a few spans, and minimal attributes can be much lighter than one with large fan-outs, hundreds of spans per trace, and long exception stack traces.

Therefore, `max_traces` is not an absolute RAM limiter. If some traces are very large, the process can still exceed its memory limit before reaching the maximum trace count.

### Estimating the Data Window

Suppose storage keeps at most \(N\) traces and the system ingests an average of \(R\) traces per second. If traces arrive steadily and storage continuously evicts old traces once full, the retention window can be roughly approximated as:

\[
\text{Trace retention window (seconds)} \approx \frac{N}{R}
\]

For example, with 50,000 traces and a rate of 1,000 traces/second:

\[
\frac{50,000}{1,000} = 50\text{ seconds}
\]

This is only an estimate to visualize turnover rate. Reality may differ due to traces completing over time, traffic bursts, sampling, late-arriving traces, and individual trace sizes. Do not use this calculation as a retention commitment or SLA.

### Choosing max_traces

Choose the limit based on three inputs:

1. **Available RAM** after subtracting memory needed for the runtime, query, exporter, and OS.
2. **Actual trace size**, measured using representative workloads rather than trivial traces.
3. **Trace rate**, including peak hours and burst periods.

Increasing `max_traces` can let more traces stay around longer, but increases the chance of consuming excessive RAM. Lowering the limit shortens trace lifespan and may prevent operators from opening traces in time after spotting an issue.

## Lifecycle of a Trace in Memory Storage

A trace in memory storage typically goes through these states:

1. The application creates spans and sends them via OTLP.
2. The Jaeger receiver accepts spans and the traces pipeline forwards data to the storage exporter.
3. Memory storage stores or updates the trace by trace ID.
4. The Query Extension can read the trace while data remains in memory.
5. When storage is full, old traces are evicted to make room for new traces.
6. When the process stops or restarts, all traces in that process's memory disappear.

~~~mermaid
stateDiagram-v2
    [*] --> Received: OTLP span accepted
    Received --> Stored: storage exporter writes
    Stored --> Queryable: query reads trace
    Queryable --> Evicted: capacity reached
    Stored --> Evicted: capacity reached
    Queryable --> LostOnRestart: process restart / crash
    Stored --> LostOnRestart: process restart / crash
    Evicted --> [*]
    LostOnRestart --> [*]
~~~

### Eviction When Reaching the Limit

When the number of held traces hits the limit, storage must free space for new data by dropping old traces. Consequently:

- New traces may appear in the UI while old traces are gone.
- A trace that was just found can disappear after a heavy ingest burst.
- Trace retention duration varies with the incoming trace rate.
- You cannot make memory storage keep a specific trace longer simply by widening the time range in the UI.

Capacity-based eviction differs from TTL. TTL removes data by age or configured expiration; `max_traces` bounds the number of simultaneously stored traces. If traces must be kept for at least several hours or days, memory storage is not the right choice.

### Restarts, Crashes, and Rolling Updates

Memory storage does not write traces to disk for post-restart recovery. All of the following events wipe data in the process:

- Deliberate restarts after configuration changes.
- Process crashes or OOM kills.
- Container recreation.
- Kubernetes Pod rescheduling or replacement.
- Rolling updates replacing old Pods with new Pods.

A readiness probe only indicates the process is ready to accept traffic per probe conditions; it does not prove prior data was preserved. After a rolling update, the new Pod may operate normally with completely empty storage memory.

## Memory Storage in Multi-Replica Deployments

Each Jaeger process has its own memory storage. If running multiple Pods:

~~~mermaid
flowchart TD
    A["OTLP clients"] --> B["Load balancer"]
    B --> P1["Jaeger Pod A"]
    B --> P2["Jaeger Pod B"]
    P1 --> M1[("RAM A: trace set A")]
    P2 --> M2[("RAM B: trace set B")]
    U["Jaeger UI / Query"] --> P1
    U --> P2
~~~

Pod A and Pod B do not share trace sets. If a span is sent to Pod A while a query is routed to Pod B, the query may fail to find the trace. Results can vary depending on which Pod the load balancer picks, producing intermittent hit-or-miss behavior.

Session affinity or sticky routing may reduce some misrouted queries in simple tests, but it does not create shared storage, does not protect data across Pod restarts, and does not fully solve multiple services sending spans of the same trace to different replicas. Do not treat sticky routing as an HA or persistence solution.

In Kubernetes, memory storage is usually only suitable for a single Jaeger Pod in learning or demo environments. If you need independent collector/query scaling, multiple replicas, or restart recovery, switch to a persistent storage backend supported by Jaeger v2 and configure processes to share that backend.

### Example Deployment for a Test Environment

A test Deployment can pin a single replica and explicit resource limits:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
spec:
  replicas: 1
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:2
          args: ["--config", "/etc/jaeger/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
            - name: query
              containerPort: 16686
          resources:
            requests:
              memory: 512Mi
            limits:
              memory: 1Gi
~~~

This snippet illustrates Deployment structure; you must add a ConfigMap containing the Jaeger v2 configuration, a Service, volume mounts, and a pinned image version for the environment. Do not use floating image tags in production. `replicas: 1` ensures the memory storage example has one memory space for both ingest and query inside that Pod, though it provides no HA.

A 1 GiB container limit does not mean memory storage is allowed to use the entire 1 GiB. The runtime, query, batching, network buffers, and other components also need RAM. Set `max_traces` conservatively and measure RSS/heap under representative load.

## Distinguishing Memory Storage from Persistent Storage

| Criterion | Memory Storage | Persistent Storage |
| --- | --- | --- |
| Where data is held | RAM of the Jaeger process | External or durable storage backend |
| After restart | Traces in process are lost | Queryable again if backend still holds data |
| Primary limit | `max_traces` and available RAM | Disk capacity, retention, throughput, and backend policy |
| Shared across replicas | No | Yes, if replicas point to the same backend |
| Suitability | Local, demo, test, ephemeral environments | Environments needing investigation history and recoverability |
| Retention | Rotates by capacity; no time guarantee | Usually configured via backend TTL/lifecycle |
| Operations | Simple, few components | Requires backend, backup, capacity, and lifecycle management |

Memory storage gets you started quickly, but cannot meet requirements for retaining traces to investigate incidents hours or days later. If auditability, historical analysis, replica sharing, or restart survival is required, use persistent storage.

## Impact of Sampling and Trace Size

Sampling and memory capacity jointly determine which traces remain visible:

- Head sampling reduces the number of traces entering Jaeger, potentially extending the data window for the same `max_traces` limit.
- Tail sampling can reduce the number of traces sent to storage if Jaeger receives data via a pipeline with a tail sampler ahead of the storage exporter.
- Traces with many spans, events, and attributes consume more RAM than small traces.
- A large trace still counts as just one trace toward the `max_traces` limit, yet can occupy a substantial share of memory.

Do not raise the sampling rate and `max_traces` simultaneously without measuring memory. Change one factor at a time in a test environment, observing RAM usage and how long traces remain queryable.

If the goal is reducing RAM usage, consider:

- Reducing the trace submission rate with appropriate head sampling.
- Trimming unnecessary attributes and large payloads from spans.
- Avoiding logging request/response bodies or sensitive data into spans.
- Limiting span counts and instrumentation depth on overly verbose flows when justified.
- Moving to a persistent backend once retention needs outgrow memory storage.

Do not drop spans arbitrarily just to save memory, as that can break dependency relationships or discard evidence needed for investigations.

## Monitoring Memory Storage Health

When using memory storage, observe both the Jaeger process and the container:

| Metric / Symptom | Meaning | Action |
| --- | --- | --- |
| Continuously rising RSS or heap | Traces or auxiliary structures consume heavy RAM | Compare trace size, `max_traces`, and container limits |
| OOMKilled | Process exceeded memory limit | Reduce load/trace size, adjust capacity, or switch backend |
| Old traces disappear quickly | Ingest rate is high relative to `max_traces` | Estimate data window and increase capacity carefully |
| Trace only exists in one Pod | Each Pod holds independent memory | Use one process for testing or switch to a shared persistent backend |
| Traces lost after rollout | New Pod starts with empty storage | Accept ephemeral nature or use a durable backend |
| Container OOM before hitting `max_traces` | Large trace sizes or other process components using RAM | Reduce trace size, lower max, increase resources, or switch backend |
| Slow queries on multi-span traces | Memory pressure or huge traces burdening query | Reduce load, review trace sizes and query resources |
| Rising GC or sluggish process | Allocation/collection memory pressure | Monitor runtime, trace volume, and capacity settings |

`max_traces` does not replace memory monitoring. Configure Kubernetes memory requests/limits, OOM alerts, and track actual usage. If the process runs other extensions or pipelines in the same process, account for their RAM footprint as well.

## Hands-On Data Lifecycle Verification

You can verify memory storage behavior in a local environment:

1. Start Jaeger v2 with a memory backend and a small `max_traces`, such as 100.
2. Send several requests with known trace IDs.
3. Open the Jaeger UI and confirm the traces are stored and queryable by trace ID.
4. Keep sending many new traces past the limit.
5. Search for the old traces again and observe which traces remain in storage after eviction occurs.
6. Record RSS and trace rate during the test.
7. Restart the Jaeger process.
8. Query the trace IDs recorded before restart and confirm memory storage starts empty.

Expected outcome: traces are queryable while in memory, older traces are evicted when capacity is exceeded, and all data is lost after restart. This test helps distinguish capacity-based eviction from time-based retention.

Do not use a test on a single local process to infer the behavior of a persistent backend or a multi-replica Jaeger cluster.

## When Should You Use Memory Storage?

| Scenario | Recommendation |
| --- | --- |
| Learning Jaeger v2 and trying OTLP | Suitable |
| Short demos without history requirements | Suitable |
| Integration tests querying traces right after requests | Suitable if test is isolated to one process |
| Testing pipelines and instrumentation in CI | Usable; each run should spin up its own environment without relying on old data |
| Local development on a laptop | Suitable with a moderate trace limit |
| Production needing post-restart incident investigation | Not suitable |
| Multiple Jaeger replicas needing shared traces | Not suitable |
| Long-term trace retention, audit, or compliance | Not suitable |
| High traffic or large trace sizes | Use only for bounded testing; prefer a durable backend |

## Common Misconfigurations and Misconceptions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Jaeger receives OTLP but UI shows no traces | Exporter and Query Extension reference two different backends | Use the same storage backend name in both exporter and query |
| Traces disappear after restart | Memory storage is not persistent | Accept ephemeral data or switch to a persistent backend |
| Traces vanish when traffic increases | `max_traces` exceeded and old traces evicted | Recalculate retention window, reduce trace volume, or switch backend |
| Pod A finds trace while Pod B does not | Each Pod holds independent memory | Do not scale multiple replicas with memory storage when shared query is needed |
| Container OOMs despite not reaching `max_traces` | Large trace size or other components using RAM | Reduce trace size, lower max, increase resources, or switch backend |
| Assuming `max_traces` equals one-day retention | Confusing count limit with TTL | Estimate window from ingest rate; use a persistent backend with proper retention |
| Increasing `max_traces` still loses data | Process restart, OOM, or replica routing | Check Pod lifecycle, logs, and ingest/query routing |
| Slow queries on high-span traces | Large traces or insufficient RAM/CPU | Reduce trace size, inspect resources and query load |

## Best Practices

- Use memory storage only for local, demo, test, or environments where trace loss is acceptable.
- Set `max_traces` explicitly and sized to available RAM.
- Remember that `max_traces` counts traces, not exact span counts or byte sizes.
- Measure trace sizes and ingest rates using representative workloads before picking capacity.
- Do not treat a trace-count limit as a TTL or a commitment to retain data for a set period.
- Use a single Jaeger process for simple testing; do not expect multiple Pods to share memory.
- Monitor RSS, heap/GC, OOMKilled events, and how long traces stay queryable.
- Configure the exporter and Query Extension to reference the same backend.
- Avoid putting sensitive data or large payloads into spans.
- Use a persistent backend when history, HA, multi-replica scaling, or restart recovery is needed.
- Check trace IDs after sending, after exceeding the limit, and after a restart to understand the exact data lifecycle.

## References

- [Jaeger v2 – Storage](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [OpenTelemetry – Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [Kubernetes – Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
