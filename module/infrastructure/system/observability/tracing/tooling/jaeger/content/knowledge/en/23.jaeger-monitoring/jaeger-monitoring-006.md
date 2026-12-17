# CPU, Memory, Garbage Collection, and Goroutines of the Jaeger Process

Jaeger v2 is built on the OpenTelemetry Collector and runs in Go. Consequently, monitoring the Jaeger process requires tracking both container/host-level resources and Go runtime behavior simultaneously. Rising CPU may come from ingestion, batching, serialization, the storage exporter, or garbage collection. Rising memory may be caused by spans awaiting processing, queues, caches, large batches, or heap retained after workload drops. A high goroutine count can reflect normal concurrency, yet a continuously rising trend can also signal stuck tasks or resource leaks.

These metrics must be read alongside trace throughput, span count, queue utilization, exporter latency, storage latency, and Pod status. A single CPU or heap number is rarely sufficient to diagnose the root cause. Compare over time, by process role, and against actual load.

## Jaeger v2 and the Go Runtime

Jaeger v2 uses a single binary that can run components such as the OTLP receiver, processors, storage exporter, Query Extension, and other extensions. Depending on deployment topology, one process may handle multiple roles or roles may be split into separate deployments.

Components within the same process share CPU, heap, garbage collector, and goroutine scheduler. For instance, a large ingestion burst can drive up heap and GC while causing the Query Service in the same process to respond more slowly. When resource isolation is needed, ingest and query can be split into separate deployments with appropriate CPU/memory configurations and limits.

~~~mermaid
flowchart TD
    A["OTLP receiver"] --> B["Processors / batch / queue"]
    B --> C["Storage exporter"]
    C --> D[("Trace storage")]
    E["Jaeger Query Extension"] --> D
    F["Go runtime"] --> G["CPU scheduler"]
    F --> H["Heap and garbage collector"]
    F --> I["Goroutines"]
    G -. "executes receiver, processor, exporter, query" .-> A
    H -. "allocates and reclaims objects" .-> B
    I -. "concurrency and I/O" .-> C
~~~

The Go runtime manages:

- **CPU scheduling**: distributes goroutines across OS threads and permitted CPUs.
- **Heap**: memory region holding dynamically allocated objects.
- **Garbage collection (GC)**: finds and reclaims unreferenced objects.
- **Goroutines**: lightweight Go execution units, commonly used for requests, workers, background tasks, and I/O.
- **Stacks**: each goroutine has its own stack, which grows or shrinks as needed.

Beyond the heap, the process also uses stacks, runtime metadata, buffers, memory mappings, native libraries, and other regions. Hence, heap does not equal RSS, and RSS does not equal the container memory limit.

## Measuring CPU at Container and Process Levels

CPU usage indicates the processing time consumed by the process or container. In Kubernetes, observe CPU usage via container metrics, cluster dashboards, or cgroups. Compare against CPU requests/limits and allocated cores.

Ways to interpret observations:

| Observation | Possible meaning | What to correlate |
| --- | --- | --- |
| CPU rises with spans/second | Ingestion load increased | Receiver rate, batch size, exporter throughput |
| High CPU while spans/second is flat | Per-span processing cost increased | Attributes, serialization, sampling, GC |
| CPU hits limit and throttling rises | Container is CPU-capped | CPU limit, throttled time, latency |
| CPU rises alongside GC cycles | GC consumes part of CPU | Heap allocation rate, GC pause/CPU |
| Low CPU while queue lag rises | May be blocked by I/O or backend | Exporter latency, network, storage rejections |
| CPU rises mainly on Query | Heavy queries or slow backend increasing concurrency | Query rate, query latency, storage metrics |

Do not look solely at host CPU percentage. Inside a container, 100% CPU can represent one fully utilized core; percentage display conventions vary across dashboarding systems. Confirm units and normalization relative to CPU limits.

### CPU Throttling

When a container hits its CPU limit, cgroups can throttle the process for part of the quota period. Average CPU usage sometimes fails to reveal that the process is being delayed by throttling. Inspect throttled periods, throttled seconds, and latency as well.

If Jaeger is throttled:

1. Compare CPU usage against CPU limit.
2. Check throttled time and request latency.
3. Identify which component generates the load: ingest, query, exporter, or GC.
4. Test raising the CPU limit in staging or splitting roles to measure impact.
5. Verify throughput and latency after the change.

Raising the CPU limit does not fix a slow backend, lock contention, or congested queues. Identify where CPU is consumed before changing resources.

## Measuring Memory: Heap, RSS, and Memory Limits

When investigating memory, distinguish these layers:

| Metric | Interpretation |
| --- | --- |
| Heap allocated / heap alloc | Heap memory currently used by allocated objects |
| Heap in-use | Heap spans the runtime considers in use |
| Heap sys / heap reserved | Heap memory the runtime obtained from the OS |
| Stack in-use | Stack memory currently used by goroutines |
| RSS / working set | Resident memory of the process/container in RAM |
| Container memory usage | Container memory accounted by cgroup/runtime |
| Container memory limit | Hard limit enforced by cgroup/container runtime |

Heap can drop after GC while RSS does not immediately drop because the Go runtime may retain memory pages for reuse. This is not automatically a memory leak. Conversely, RSS growing while heap remains stable can stem from stacks, native allocations, mmap, or regions not reflected in heap metrics.

### Reading Trends Instead of a Single Sample

Examine heap after GC cycles and compare across multiple load phases:

- Heap grows as traffic rises then stabilizes: can be normal behavior.
- Post-GC heap rises continuously even with steady traffic: may indicate retained object references, unbounded caches, or backlogs.
- Heap fluctuates widely with frequent GC: high allocation rate or volatile batches/queues.
- RSS grows while post-GC heap stays flat: check stacks, native memory, mmap, and runtime memory retention.
- RSS approaches container limit: OOMKill risk, even if heap has not hit a limit.

In Jaeger, common memory consumers include:

- Spans sitting inside receivers, batch processors, or exporter queues.
- Queues growing when the storage backend slows down.
- Large batches or span payloads with many attributes/events.
- Caches and index metadata inside backend clients.
- Concurrent queries spanning many traces or wide time ranges.
- Stuck goroutines holding references to requests, batches, or buffers.
- Objects retained by data structures, high-cardinality metric labels, or caches.

## Garbage Collection in Go

Go uses a concurrent garbage collector to reclaim unreferenced objects. GC automates heap management yet still consumes CPU and can introduce brief pauses. GC frequency and work depend on allocation rate, heap size, GC target, and memory limit.

Key concepts to monitor:

- **Allocation rate**: rate of new object allocations, usually expressed in bytes/second.
- **Heap live**: live objects remaining after GC completes.
- **GC cycle count**: number of GC cycles executed.
- **GC pause**: duration the runtime pauses certain operations to perform GC work.
- **GC CPU cost**: CPU consumed by the runtime for GC.

Low GC pauses do not mean GC is free. Concurrent GC still consumes CPU and can reduce request-handling capacity when allocation rates are high.

### Signs of GC Pressure

| Signal | Interpretation |
| --- | --- |
| GC cycle count rising rapidly | Heap is allocated quickly or heap target is small |
| High allocation rate | Many objects/buffers created per request or batch |
| Rising live heap after GC | More objects remain referenced |
| GC CPU rising while throughput stays flat | Runtime spends more CPU reclaiming memory |
| Pauses rising alongside latency | GC or memory pressure may contribute to latency |
| Low heap yet high RSS | Check non-heap memory and runtime retention |

Do not conclude GC is the sole root cause purely from a high GC count. Cross-check CPU profiles, allocation profiles, heap profiles, request rates, and storage latency.

## Tuning GOGC and GOMEMLIMIT

Go provides environment variables to tune GC behavior and memory limits:

- **GOGC** adjusts the heap growth target between GC cycles. Lower values generally trigger GC more frequently and curb heap growth; higher values reduce GC frequency while allowing the heap to grow larger.
- **GOMEMLIMIT** sets a soft memory limit for Go runtime-managed memory. The runtime can run GC more aggressively to try to stay within the limit.

Example environment variable settings:

~~~yaml
env:
  - name: GOGC
    value: "100"
  - name: GOMEMLIMIT
    value: "1800MiB"
~~~

This is a Kubernetes Pod env syntax example, not a universal recommendation for every Jaeger deployment. Choose values based on actual memory limits, RSS baseline, heap profiles, and peak load.

### GOMEMLIMIT Is Not the Container Memory Limit

GOMEMLIMIT is a soft limit for the Go runtime, not a hard cgroup limit. The process can still exceed the container memory limit due to stacks, native memory, mmap, runtime overhead, or components outside Go heap management. Setting GOMEMLIMIT equal to the entire container limit may leave insufficient headroom for other memory regions.

A conservative starting point is setting GOMEMLIMIT below the container limit, leaving headroom for stacks, buffers, runtime metadata, and load fluctuations. Exact ratios must be measured in your live environment rather than treated as a fixed percentage rule.

### When to Tune GOGC?

If allocation rate is high and GC consumes substantial CPU, increasing GOGC can lower GC frequency while allowing the runtime to hold a larger heap. Try this only when the container has memory headroom.

If heap approaches the limit with high OOM risk, lowering GOGC triggers GC earlier at the expense of higher CPU cost. Check whether memory is held by live objects or queues before lowering GOGC; GC cannot reclaim still-referenced objects.

Do not change GOGC and GOMEMLIMIT simultaneously in a single test if you need to isolate impact. Change one variable, measure throughput/latency/heap/GC, and then decide the next step.

## Goroutines: Process Concurrency

Goroutines are lightweight execution units managed by the Go runtime. Jaeger and the OpenTelemetry Collector use goroutines for receiving requests, processing batches, sending data, retrying, querying backends, background maintenance, and more.

A high goroutine count is not necessarily an error. A process handling many concurrent connections legitimately needs many goroutines. What matters is the trend, stabilization after load subsides, and the stack state of those goroutines.

### Anomalous Patterns

- Goroutines increase steadily over time even when request rate is flat.
- Goroutine count does not drop after a traffic burst ends.
- Many goroutines wait on the same channel, mutex, or network operation.
- Goroutines remain blocked for long durations inside retries or exporter calls.
- Goroutines grow alongside heap and RSS.

Possible causes include:

- Consumers/workers failing to exit when requests or contexts are canceled.
- Slow backends causing many tasks to wait on I/O.
- Unbounded queues or excessive concurrency.
- Retries lacking proper timeouts/backoff.
- Deadlocks or lock contention.
- Goroutine leaks in extension or custom processor code.

### Goroutine Counts Must Be Read with Stacks

The goroutine count metric shows total goroutines, not what they are doing. When counts rise abnormally, capture a goroutine profile grouped by stack trace. If thousands of goroutines wait on a network read function, the backend or connection pool may be congested. If many goroutines wait on the same channel/mutex, inspect synchronization and backpressure.

Do not apply one universal goroutine threshold across all deployments. Baselines depend on connection counts, ingest rates, query concurrency, batch sizes, and enabled components.

## Internal Metrics and Observation Endpoints

Because Jaeger v2 is built on the OpenTelemetry Collector, it can expose process internal telemetry through configured metrics readers/exporters. Specific metrics and names depend on the Jaeger version, Collector version, telemetry configuration, and distribution.

When designing dashboards, look for these signal groups:

| Group | Required signals | Questions answered |
| --- | --- | --- |
| Process | CPU, RSS/working set, uptime, restarts | Is the process overloaded or restarting? |
| Go runtime | Heap, allocations, GC count/pause/CPU, goroutine count | Where is the runtime experiencing pressure? |
| Pipeline | Accepted/refused spans, batch size, queue size, dropped items | At which stage is data held or dropped? |
| Exporter | Send latency, failures, retries | Is the backend slowing down the pipeline? |
| Query | Request rate, latency, errors | Are queries competing for resources with ingest? |
| Container | CPU throttling, memory limit, OOMKilled | Is Kubernetes/cgroup constraining the process? |

Go runtime metric names can differ across builds. Some distributions emit metrics following OpenTelemetry semantic conventions, while others use custom prefixes or enable only a default metric subset. Before creating alerts, inspect Jaeger's live metrics endpoint and confirm metric names, units, types, and labels.

### Checking the Metrics Endpoint

If Jaeger is configured to expose Prometheus metrics on an internal port, inspect it from an authorized environment:

~~~bash
curl --fail --silent http://jaeger:8888/metrics
~~~

Address and port in the example must match your deployment's telemetry configuration. Never expose metrics endpoints publicly; restrict access using NetworkPolicies, internal listeners, or monitoring gateways.

When reading metrics:

- Use counter rates instead of raw counter totals to observe growth rates.
- Use gauges to observe point-in-time values at scrape time.
- For histograms, inspect quantiles or appropriate buckets to spot tail latency.
- Keep label cardinality low; never add trace IDs or request IDs to metric labels.

## Profiling with Go pprof

Metrics reveal overall symptoms. Profiling identifies which functions or call paths consume CPU, allocate heap, or hold goroutines. The OpenTelemetry Collector includes a `pprof` extension in distributions that bundle that component. Your Jaeger v2 binary must be built with the corresponding extension for the config to work.

Example extension configuration:

~~~yaml
extensions:
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [pprof]
~~~

This is an illustrative config; merge `pprof` into your service's existing extensions list rather than overwriting other extensions. Bind to loopback so access is restricted to the same Pod/host or a controlled tunnel. Never bind `pprof` to all interfaces on untrusted networks because profiles can expose stacks, function names, and sensitive in-memory data.

### CPU Profile

Capture a 30-second CPU profile:

~~~bash
curl --fail --output cpu.pprof \
  "http://127.0.0.1:1777/debug/pprof/profile?seconds=30"
~~~

Analyze with the Go tool:

~~~bash
go tool pprof cpu.pprof
~~~

In pprof interactive mode, use `top` to inspect hot CPU functions and `web` if graph rendering tools are installed. Profiles must be captured while anomalous load is reproduced; profiling an idle system may hide bottlenecks.

### Heap Profile

Capture a heap profile:

~~~bash
curl --fail --output heap.pprof \
  "http://127.0.0.1:1777/debug/pprof/heap"
~~~

Analyze:

~~~bash
go tool pprof heap.pprof
~~~

Heap profiles identify live allocations and call stacks creating objects. Comparing multiple profiles over time reveals growing object types or call paths. A single profile is not enough to prove a memory leak.

### Goroutine Profile

Capture goroutine stacks:

~~~bash
curl --fail --output goroutine.txt \
  "http://127.0.0.1:1777/debug/pprof/goroutine?debug=2"
~~~

Inspect and group repeated stacks. Look for goroutines waiting on channels, mutexes, timers, network reads, or exporter calls for extended durations. Cross-check with process logs and internal traces if available.

### Block and Mutex Profiles

Block profiles detect time goroutines spend waiting on synchronization; mutex profiles detect lock contention. These profiles may require configuring sampling fractions and add overhead. Enable high sampling rates only during controlled investigations, then restore normal settings.

## Combining Metrics and Profiles for Diagnosis

An effective investigation workflow:

1. Identify when CPU, memory, or goroutines first became anomalous.
2. Correlate ingest rate, query rate, queue size, and exporter latency.
3. Check container throttling, RSS, memory limit, and restart/OOM events.
4. Inspect heap and allocation rates before and after GC.
5. Capture a CPU profile if CPU is high.
6. Capture a heap profile if live heap is growing.
7. Capture a goroutine profile if goroutine counts rise or tasks stall.
8. Compare against a normal period with equivalent workload.
9. Apply one controlled change and re-measure the same metric set.

### Example: High CPU and Rising GC

Suppose CPU rises alongside spans/second, GC count climbs rapidly, and exporter latency remains low. Ingestion is likely allocating many objects or serialization/batching is consuming CPU.

Where to check:

- Compare allocation rate against span rate.
- Check batch sizes and average attribute/event counts.
- Capture a CPU profile to locate hot encoding, transform, or allocation functions.
- Check whether post-GC live heap is growing or merely fluctuating with traffic.
- Test reducing payload/batch sizes or increasing CPU in staging and re-measure.

### Example: Rising RSS and Pod OOMKilled

If RSS approaches the memory limit and the Pod restarts with reason `OOMKilled`:

- Check post-GC live heap.
- Check whether queues and batches are growing due to slow storage.
- Check goroutine counts and profiles to see which tasks hold objects.
- Compare RSS against heap to isolate off-heap memory.
- Compare GOMEMLIMIT with the container limit and headroom.
- Check whether the `memory_limiter` processor is configured and placed properly.

Do not simply raise the memory limit without identifying what holds memory. If queues are growing because the backend cannot keep up, raising limits only delays the OOM.

### Example: Goroutines Rising While CPU Is Low

Low CPU paired with rising goroutines commonly suggests many tasks waiting on I/O, channels, mutexes, or retries rather than doing continuous compute.

- Capture a goroutine profile.
- Group stacks by waiting function.
- Check exporter timeouts, connection pools, and backend response times.
- Check queue capacity, retry policies, and context cancellation.
- Check whether goroutines drop after the backend recovers or traffic stops.

## Memory Limiter and Queue Bounds

The OpenTelemetry Collector provides a `memory_limiter` processor in distributions that support that component. The processor checks memory usage and can refuse data when the process exceeds configured thresholds to reduce OOM risk. It does not replace container limits, queue bounds, or capacity planning.

Example:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1800
    spike_limit_mib: 300

  batch:
    timeout: 5s
    send_batch_size: 512

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

Values are illustrative for a container whose memory limit exceeds these thresholds with appropriate headroom. Place `memory_limiter` early in the pipeline so it protects downstream processors. Component configuration must match your Collector/Jaeger version and storage exporter.

`memory_limiter` can create backpressure or refuse telemetry. Monitor refused spans and exporter errors to distinguish process protection from data loss. Pair it with bounded queues, retries, and persistent queues when durability is required; never size queues unboundedly because queues also consume memory.

## Splitting Roles to Control Resources

If a single Jaeger process receives OTLP, batches spans, writes storage, and serves the Query API, those roles compete for CPU, heap, and goroutines. When ingest traffic spikes, Query latency can degrade even while storage remains healthy.

Deployments can be separated:

| Role | Primary load | Priority metrics |
| --- | --- | --- |
| Collector/ingest | Receiver, processors, exporter, queue | CPU, allocation rate, queue, exporter latency |
| Query | Trace search, service/operation lookup | CPU, heap, goroutines, query latency |
| Storage backend | Indexing/writes/reads | CPU, memory, disk, shard/compaction, request latency |

Splitting roles allows dedicated CPU/memory requests/limits and independent scaling by load profile. However, it increases the number of deployments, endpoints, and configs to manage. Split roles only when metrics reveal contention or independent scaling is required.

## Operational Alerts and Thresholds

Do not apply one fixed threshold to every environment. Establish baselines per role and workload, then alert on both magnitude and sustained duration.

Commonly useful alerts:

- CPU near limit or sustained throttling.
- RSS/working set approaching the container memory limit.
- Increasing OOMKilled events or restart counts.
- Post-GC live heap rising continuously across multiple cycles.
- GC CPU or pauses rising concurrently with latency.
- Goroutine counts failing to return to baseline after bursts.
- High queue utilization, rising refused spans, or rising dropped spans.
- Exporter latency/retries rising alongside consumer backlog.
- Query latency rising while ingest rate stays constant.

Combine conditions—such as memory above 85% of limit for 10 minutes alongside OOM risk and queue growth—rather than alerting on a single brief sample. Percentages and durations must be tuned to your baseline and SLO targets.

## Best Practices

- Monitor CPU, throttling, RSS, heap, GC, and goroutines alongside pipeline metrics.
- Distinguish heap from RSS and container memory limits.
- Read post-GC heap to separate allocation bursts from growing live objects.
- Monitor allocation rate and GC CPU, not just GC pauses.
- Inspect goroutine profiles whenever goroutine counts grow over time.
- Check queues, batches, and exporter latency before concluding a memory leak.
- Tune GOGC and GOMEMLIMIT carefully; leave headroom below container memory limits.
- Size `memory_limiter` and queue capacities within your memory budget.
- Restrict `pprof` to administrative networks, preferring loopback/tunnels, and disable or restrict access after investigation.
- Capture profiles during incidents and compare against an equivalent baseline.
- Split ingest and query when there is evidence of resource contention.
- Set CPU/memory requests and limits based on measured load rather than defaults alone.
- Test ingest bursts, storage outages, query load, and Pod restarts in staging.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Deployment and configuration](https://www.jaegertracing.io/docs/2.23/deployment/)
- [OpenTelemetry Collector – Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry Collector – Memory limiter processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/memorylimiterprocessor)
- [Go – A Guide to the Go Garbage Collector](https://go.dev/doc/gc-guide)
- [Go runtime – Environment variables](https://pkg.go.dev/runtime#hdr-Environment_Variables)
- [Go pprof package](https://pkg.go.dev/net/http/pprof)
- [Kubernetes – Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
