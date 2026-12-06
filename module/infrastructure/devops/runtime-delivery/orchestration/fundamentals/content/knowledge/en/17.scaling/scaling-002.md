# Selecting Metrics That Reflect Real Application Demand

Autoscaling only helps an application respond properly when the signal used for scaling reflects real demand. High CPU may show that an application is busy processing, but not every workload consumes CPU proportionally to incoming requests. A worker may use almost no CPU while thousands of messages pile up in a queue; an API may be constrained by connection counts or a database; a batch-processing application may need to scale based on backlog length and oldest wait time.

Therefore, do not choose a metric simply because it is easy to collect. Start with the question: what is making users or jobs wait, and will adding a replica help relieve that bottleneck? CPU, memory, request rate, concurrency, queue depth, queue age, and latency reflect different aspects of system behavior. Choosing the right signal helps HorizontalPodAutoscaler (HPA) scale replicas up or down with load, while Cluster Autoscaler or node provisioning ensures the cluster has enough machines to run the new Pods.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to connect metrics with workload characteristics, define meaningful targets, configure HPA, and verify the metrics pipeline to avoid scaling too late, oscillating continuously, or adding replicas without improving serving capacity.

## 1. Start From Bottlenecks and Load Behavior

A good metric must have a clear relationship with processing demand or service quality. Before choosing a metric, answer these questions:

1. What kind of work does the workload process: HTTP requests, messages, jobs, long-lived connections, or batches?
2. Which resource or limit is slowing work down?
3. When adding one more Pod, which portion of the load is shared with the new Pod?
4. Is the metric measurable per Pod, or only as a system-wide total?
5. Is the metric available quickly, stably, and reliably enough to drive autoscaling?
6. When the workload scales up, can downstream dependencies handle additional connections or requests?

For example:

- A compute-heavy API typically shows CPU usage correlated with request load.
- An API waiting on a database may have low CPU but high latency and a full connection pool.
- A message-reading worker may be governed by queue depth, processing rate per Pod, and oldest message age.
- A WebSocket server may need to track concurrent connections rather than request rate alone.
- An application processing large files may be limited by memory, disk I/O, or processing time per file.

The metric should capture something that a new replica can actually improve. If latency increases because the database is out of connections or throughput is limited by a single write lock, adding API Pods may overload the dependency further.

## 2. Commonly Used Metric Categories

| Metric | What does it reflect? | Which workloads does it fit? | Points for caution |
|---|---|---|---|
| CPU utilization | CPU usage relative to request or target value. | CPU-bound APIs, compute workers. | Does not detect load waiting on I/O or queues well. |
| Memory usage | Memory currently in use. | Workloads whose footprint grows with sessions or processed data. | Memory does not drop immediately when load drops; scaling on memory may hold replicas too long or scale up late. |
| Request rate (RPS) | Incoming requests per unit of time. | HTTP/gRPC services whose requests can be distributed across replicas. | Must know capacity per Pod; high RPS does not always mean high CPU. |
| In-flight requests / concurrency | Number of requests or tasks being processed simultaneously. | APIs, async workers, connection-holding servers. | Must distinguish actively processed requests from queued or stalled requests. |
| Queue depth | Number of pending jobs/messages. | Message consumers, task workers, batch pipelines. | A large queue may be caused by failing workers or unprocessable messages; adding Pods may not fix it. |
| Queue age / oldest message age | How long the oldest work item has been waiting. | Queues with SLAs or deadlines. | A service quality signal; may react slower than queue depth. |
| Throughput | Completed work items per unit of time. | Workers, stream processors, batch jobs. | Throughput measures completed work; looking only at throughput can hide a growing backlog. |
| Latency / response time | Time for a request or job to complete. | APIs and pipelines with clear SLOs. | Often a lagging signal affected by dependencies, retries, and queues. |
| Custom business metric | Sessions, pending tasks, transactions to process, specialized resource usage. | Workloads with specific needs. | Requires clear definitions, adapters, units, and data quality. |

A workload can use multiple metrics simultaneously. HPA computes a replica recommendation for each metric and chooses the highest value among valid recommendations. This combination is useful when CPU and queues reflect different load patterns, though inaccurate or missing metrics can still make scaling results unpredictable.

## 3. CPU: Suitable When Load Consumes CPU

CPU is a common choice because Metrics Server and HPA support resource metrics natively. CPU utilization is typically calculated relative to the container/Pod CPU request.

For example, a container has a CPU request of 500m. If average CPU usage is 350m, utilization is roughly 70% of the request. When HPA sets a target of 60%, the controller recommends adding replicas if average utilization exceeds the target.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 2
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
~~~

### 3.1. CPU Requests Affect the Calculation

With an `averageUtilization` target, the request acts as the denominator in the calculation. If the request is declared too high relative to actual demand, utilization appears artificially low and HPA scales slowly. If the request is too low, utilization easily exceeds the target even when the workload does not actually need extra replicas.

For example, with the same 400m usage:

| CPU request | Usage | Utilization |
|---:|---:|---:|
| 500m | 400m | 80% |
| 1 CPU | 400m | 40% |
| 2 CPU | 400m | 20% |

Therefore, choosing CPU requests and HPA targets must be evaluated together. Requests must reflect representative container demand; targets must be validated with load testing and latency/throughput observation.

If a container lacks an appropriate CPU request, HPA may not be able to compute utilization for that Pod. For Pods with sidecars, a `Resource` metric reflects combined CPU across containers at the Pod level. If you only want to scale based on the application container, use a `ContainerResource` metric when supported by your Kubernetes version.

### 3.2. CPU Utilization Is Not Always Equal to Load

Low CPU can occur when:

- Requests are waiting on databases, storage, or external APIs.
- Workers are waiting for new messages.
- The server has reached connection or thread pool limits.
- A lock or shared resource forces requests to queue up.
- The application is throttled or blocked; low CPU usage does not imply useful spare processing capacity.

High CPU also does not always mean more replicas are needed. It can come from a buggy loop, memory pressure causing heavy GC, or a single heavy request that cannot be split across multiple Pods.

Use CPU as the primary metric when CPU usage rises along with request load and adding replicas genuinely increases total processing capacity.

## 4. Memory: Tracking Footprint and Memory Limits

Memory usage is useful when sessions, caches, or processed data increase the memory footprint with load. However, memory behaves differently from CPU:

- Memory may be retained as cache after requests finish.
- Garbage collectors do not necessarily return memory to the OS immediately.
- A new Pod also needs memory for startup and cache warming.
- Scaling down does not necessarily free memory immediately while Pods remain running.
- Exceeding the memory limit can lead to `OOMKilled`; HPA does not replace setting proper requests and limits.

HPA supports the memory resource metric. You can use `averageUtilization` relative to requests or `averageValue` for absolute average usage:

~~~yaml
metrics:
  - type: Resource
    resource:
      name: memory
      target:
        type: AverageValue
        averageValue: 700Mi
~~~

For example, a 700Mi target means HPA aims for an average memory usage per Pod around that value. A memory metric works well when memory genuinely grows with workload/session count and adding Pods partitions the footprint. If memory consists of long-lived caches, HPA may not scale down after load drops.

Do not use a memory metric alone to work around a memory leak. When every Pod grows in memory over time regardless of load, HPA may keep adding Pods and rapidly consume cluster memory. Detect leaks, set limits, monitor working sets, and fix the application.

## 5. Request Rate, Concurrency, and Throughput

Application-layer metrics often reflect demand more directly than CPU when workloads are constrained by I/O, connections, or wait times.

### 5.1. Request Rate

Request rate measures incoming requests per unit of time, usually requests per second (RPS). It fits stateless APIs when:

- Requests can be distributed across multiple replicas.
- Each replica has a relatively stable serving capacity.
- Total RPS or per-Pod RPS can be measured.
- Downstream backends have capacity as replica count increases.

If each Pod can reliably handle 100 RPS at the target latency, a total load of 500 RPS suggests roughly five Pods before accounting for headroom and load imbalance. Do not set the target right at the limit; leave margin for bursts, rollouts, and uneven Pod distribution.

Total RPS can be fed into HPA via `Object` or `External` metrics; per-Pod RPS can use `Pods` metrics if the adapter exposes per-Pod measurements. Choose the metric type based on where the metric is attached, not merely its name.

### 5.2. In-Flight Requests and Concurrency

Concurrency measures how many requests or tasks are actively being processed at the same time. This can be a strong signal for async servers, I/O-bound APIs, or systems with per-Pod concurrency limits.

For example, one Pod can sustain around 80 in-flight requests while staying within SLO latency. If average concurrency rises to 120, HPA can add replicas to spread incoming requests.

Measure the right state:

- In-flight: requests received and actively being processed.
- Pending: requests waiting for a worker or connection.
- Open connections: total open connections, which may include many idle connections.
- Active streams: streams currently transferring data.
- Queue depth: unprocessed work items.

Do not substitute total open connections for concurrency if most connections are idle. With HTTP/2, one connection can carry multiple streams; with WebSockets, a connection can stay open long-term without generating continuous CPU load.

### 5.3. Throughput and Per-Replica Capacity

Throughput measures requests/jobs completed per unit of time. It helps assess actual capacity, but must be viewed alongside demand and backlog.

If throughput rises when adding replicas, scaling is working. If throughput does not rise despite more replicas, the bottleneck may lie in a database, lock, storage, or dependency. HPA cannot fix a bottleneck outside the scaled workload.

Do not use low throughput alone as a scale-up signal: throughput can be low because no work is arriving, or because the system is stalled. Combine it with queue depth, arrival rate, and errors/latency.

## 6. Queue Depth and Queue Age for Workers

For message-processing workers, CPU often does not fully reflect demand. A worker may wait on messages or be I/O-bound; the queue is where unprocessed demand is clearly visible.

Two commonly used metrics:

- **Queue depth:** number of messages/jobs waiting to be processed.
- **Queue age:** how long the oldest message/job has been waiting.

For example, a queue holds 900 messages and each Pod can process 30 messages within a defined target window. HPA can increase Pods based on the target average backlog. However, clearly define whether the metric represents total queue messages or messages per consumer.

Example HPA using an External metric for total pending messages:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: invoice-worker
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: invoice-worker
  minReplicas: 2
  maxReplicas: 30
  metrics:
    - type: External
      external:
        metric:
          name: queue_messages_ready
          selector:
            matchLabels:
              queue: invoices
        target:
          type: AverageValue
          averageValue: "30"
~~~

With `AverageValue`, HPA interprets the target as the desired average metric value per Pod. If total queue depth is 900 and the target is 30 messages/Pod, the metric-recommended replica count is approximately 30, before applying min/max limits and other control rules. This is an illustrative example; the adapter must expose the `queue_messages_ready` metric with the matching selector.

### 6.1. Queue Depth Can Cause Overscaling

High queue depth does not always mean more workers are needed:

- Messages are repeatedly failing or poison messages cannot be processed.
- Workers are blocked by a non-scalable dependency.
- The consumer group lost access permissions or is not receiving messages.
- The queue contains delayed or scheduled messages not yet due for processing.
- Throughput is limited by database write capacity.
- The metric includes messages not meant for this worker type.

If adding workers does not speed up queue draining, increasing replicas only increases connections and retries against dependencies. Observe arrival rate, completion rate, retry/dead-letter counts, and queue age alongside queue depth.

### 6.2. Queue Age Reflects SLAs

Queue depth may drop while older messages remain stuck due to uneven distribution or a stalled message group. Queue age helps identify work that has waited too long.

You can use queue age as a secondary metric or an SLO alert. When using it as an autoscaling metric, check update latency and how the adapter exposes values. Some systems report the age of the single oldest message; this metric can fluctuate sharply and does not scale linearly with replica count.

## 7. Latency: An Important Signal That Often Arrives Late

Latency (P95/P99 response time) reflects user experience. When latency breaches the SLO, additional capacity may be needed. However, latency is typically the result of multiple factors:

- Full queues and thread pools.
- CPU throttling or node contention.
- Slow databases, DNS, or networks.
- Retries increasing total completion time.
- Certain requests with unusually large payloads or long processing times.

If you scale solely on latency, the system may react only after users are already impacted. Latency may also fail to drop when adding Pods if the bottleneck is a database or external service.

A sound approach:

- Track P50/P95/P99 as quality indicators and alerts.
- Use concurrency, request rate, or queue depth as earlier control signals if they correlate with latency.
- Use latency as a supplementary metric once you have verified that scaling out reduces latency.
- Break down latency by endpoint, operation, or dependency to pinpoint the true bottleneck.

Do not set a single shared latency target across all requests if endpoints have different characteristics. Cache-reading APIs and database-writing APIs can have very different SLOs and per-Pod capacities.

## 8. Which Metric Types Does HPA Support?

The `autoscaling/v2` API provides these main metric types:

| HPA metric type | Where is the metric sourced? | Example |
|---|---|---|
| Resource | Pod-level CPU/memory resource metrics. | Average Pod CPU utilization. |
| ContainerResource | CPU/memory of a specific container within a Pod. | CPU of the `api` container, excluding sidecars from calculation. |
| Pods | Custom metric attached to each Pod. | Average active requests per Pod. |
| Object | Metric attached to a specific Kubernetes object. | Request rate of an Ingress or metric of a Service/object. |
| External | Metric outside Kubernetes objects. | Total queue depth, backlog from a message broker, or metric from an external system. |

Custom and external metric types generally require a metrics adapter implementing the corresponding API. Metrics Server primarily provides resource metrics like CPU and memory; it does not automatically supply application or queue metrics.

### 8.1. Resource and ContainerResource

Use `Resource` when calculating CPU/memory at the Pod level. Use `ContainerResource` when sidecars have distinct usage patterns and only the application container reflects the serving capacity to scale.

Example:

~~~yaml
metrics:
  - type: ContainerResource
    containerResource:
      name: cpu
      container: api
      target:
        type: Utilization
        averageUtilization: 65
~~~

If you rename the container in the Pod template, update the container name in the HPA. If the container metric lacks an appropriate request, utilization cannot be calculated.

### 8.2. Pods Metric

A `Pods` metric works well when each Pod has its own measurement, such as active requests on a Pod. HPA compares the average across Pods with an `AverageValue` target.

~~~yaml
metrics:
  - type: Pods
    pods:
      metric:
        name: active_requests
      target:
        type: AverageValue
        averageValue: "80"
~~~

The adapter must return metrics per Pod. If metrics are missing or stale, HPA may not produce the expected recommendations; inspect the custom metrics API and HPA status.

### 8.3. Object and External Metrics

An `Object` metric is tied to a specific Kubernetes object. An `External` metric comes from an external system and does not need to be attached to a Kubernetes object. Both can use `Value` or `AverageValue` depending on metric semantics and how you want to calculate the target.

For example, total request rate of an Ingress can be an `Object` metric; total backlog from a message broker can be an `External` metric. Verify whether the adapter returns a total value or a per-Pod normalized value. Choosing the wrong target type can cause HPA to scale more or less than intended.

## 9. How Does HPA Calculate Replica Counts?

For utilization or per-Pod average metrics, the general formula is:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}{\text{targetMetricValue}}
\right\rceil
\]

For example, with four replicas, 90% average CPU utilization, and a 60% target:

\[
\left\lceil 4 \times \frac{90}{60} \right\rceil = 6
\]

HPA computes a recommendation of approximately six replicas before applying limits, tolerance, behavior, and other conditions. For `Object`/`External` metrics with `Value`, the calculation depends on target semantics and the current metric; do not apply the per-Pod average formula mechanically to every metric.

If an HPA declares multiple metrics, the controller calculates a recommendation from each metric and generally picks the largest replica count among valid results. This allows one high signal to trigger scale-up even if other metrics remain low. Failing or missing metrics can block scale-down; monitor HPA status rather than assuming all metrics are read cleanly.

## 10. Choosing Targets Based on Capacity and SLOs

A target is not an arbitrary number. It should come from load testing and the service quality you need to maintain.

A practical workflow:

1. Run the workload at a fixed replica count across multiple load levels.
2. Measure throughput, latency, error rate, CPU, memory, and queue/concurrency.
3. Identify the point where latency or error rate starts rising rapidly.
4. Choose a target below the saturation point to preserve headroom.
5. Test burst loads and scale-up times.
6. Verify dependencies can handle the connection count at `maxReplicas`.
7. Test scale-down to observe cache warmup and connection churn.
8. Repeat whenever images, requests, runtimes, or architecture change.

Example API test results:

| Replicas | Total RPS | RPS/Pod | P95 latency | CPU/Pod | Error rate |
|---:|---:|---:|---:|---:|---:|
| 2 | 180 | 90 | 180 ms | 45% | 0.1% |
| 3 | 270 | 90 | 210 ms | 48% | 0.1% |
| 4 | 360 | 90 | 240 ms | 52% | 0.2% |
| 5 | 450 | 90 | 420 ms | 75% | 1.2% |
| 6 | 540 | 90 | 700 ms | 90% | 3.5% |

This illustrative table shows capacity around 90 RPS/Pod under test conditions, but latency and errors climb sharply starting at five replicas because another dependency or bottleneck may have saturated. If scaling continues without addressing that bottleneck, adding Pods will not improve the SLO.

Targets should include headroom. If saturation is around 90 RPS/Pod, start by testing a 60–70 RPS/Pod target, then re-verify against realistic traffic and rapid scaling capability.

## 11. Metrics Pipeline: Data Freshness and Reliability

HPA does not measure everything inside the application directly. It reads metrics through APIs:

- Resource metrics API for CPU/memory, usually served by Metrics Server.
- Custom metrics API for metrics tied to Kubernetes objects or Pods.
- External metrics API for metrics outside cluster objects.

For custom/external metrics, a metrics adapter translates data from Prometheus, message brokers, cloud monitoring, or other systems into an API that HPA can read.

Verify:

- Are the metric name and label selectors accurate?
- Are units and semantics consistent?
- Are timestamps sufficiently fresh?
- Is the adapter healthy and returning complete data?
- Are there missing series while new Pods have not yet emitted metrics?
- Are metrics scraped slowly or aggregated incorrectly?
- Are namespaces, queues, tenants, and workloads properly distinguished?

Metrics delayed by several minutes can cause HPA to scale after load has already shifted. Metrics missing some Pods can skew the average. High-cardinality metrics or unstable labels can overload the adapter and monitoring backend.

When inspecting HPA:

~~~bash
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production
kubectl get --raw /apis/metrics.k8s.io/v1beta1/namespaces/production/pods
~~~

For custom/external metrics, API paths depend on the registered adapter. Inspect APIServices and API discovery to see which API groups are served:

~~~bash
kubectl get apiservices
kubectl api-versions
~~~

`kubectl describe hpa` typically shows current metrics, targets, desired replicas, and events. If values show `unknown`, check the metrics API, adapter, metric name, selectors, and required requests/limits.

## 12. Scaling Behavior to Avoid Oscillation

Even with the right metric, HPA can scale too fast or oscillate when load fluctuates continuously. The `behavior` field in HPA v2 allows tuning scale-up and scale-down rates.

Example:

~~~yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    policies:
      - type: Percent
        value: 100
        periodSeconds: 60
      - type: Pods
        value: 4
        periodSeconds: 60
    selectPolicy: Max
  scaleDown:
    stabilizationWindowSeconds: 300
    policies:
      - type: Percent
        value: 25
        periodSeconds: 60
    selectPolicy: Max
~~~

In this example:

- Scale-up can add up to the selected policy maximum; `Max` picks the larger allowance among the policies.
- Scale-down uses a 300-second stabilization window to avoid dropping replicas as soon as metrics dip.
- The 25% policy caps the reduction rate per 60-second window according to HPA policy evaluation.

Choose behavior based on load ramp rates and Pod startup times. Slow-starting workloads may need earlier scale-up or larger headroom. Queue workers may scale down slowly to avoid leaving backlog behind or causing consumer churn.

## 13. Coordinating HPA With Requests, VPA, and Cluster Autoscaler

HPA adjusts workload replica counts. Cluster Autoscaler or a node provisioning controller adjusts node counts when Pods cannot be scheduled due to lack of capacity. VPA can adjust container requests/limits depending on deployment mode.

The three mechanisms address three distinct problems:

| Mechanism | Changes | When useful |
|---|---|---|
| HPA | Number of Pod replicas | Processing demand rises/falls with load. |
| VPA | Pod CPU/memory requests/limits | Per-Pod resource needs change with workload profile. |
| Cluster Autoscaler | Number of nodes in a node group | Pods are Pending because the cluster lacks node capacity. |

When HPA CPU utilization relies on requests, VPA changing requests can alter utilization even if actual CPU usage does not change. Therefore, choose compatible VPA and HPA modes; avoid letting both control the same dimension in ways that cause oscillation.

When HPA increases replicas, new Pods may stay Pending if nodes lack CPU, memory, GPUs, storage topology, or quotas. Cluster Autoscaler can only scale out if a matching node group exists and adding nodes satisfies the constraints. Pod autoscaling does not mean node capacity appears instantaneously.

## 14. Metric Selection Workflow by Workload Type

| Workload type | Starting metric | Supplementary metrics | Verification questions |
|---|---|---|---|
| CPU-bound API | CPU utilization or CPU per request | RPS, P95/P99, in-flight | Does rising CPU track request load and latency? |
| I/O-bound API | In-flight requests or concurrency | RPS, pool wait, latency | Can requests be distributed to new replicas? |
| Message worker | Queue depth / messages ready | Queue age, arrival rate, completion rate | Do new workers reduce the backlog? |
| Stream processor | Consumer lag / partition lag | Throughput, processing latency | Are there enough partitions to distribute load to new consumers? |
| WebSocket service | Active connections or active streams | CPU, memory, message rate | Are connections evenly distributed and bounded per Pod? |
| Batch job | Pending jobs or backlog age | Job duration, worker utilization | Can jobs run in parallel with concurrency limits? |
| Memory-heavy service | Memory working set or session count | OOMs, GC, latency | Does memory grow with load or due to caching/leaks? |
| Database | Usually scaled via dedicated mechanisms | Connections, IOPS, replication lag | Can it scale horizontally safely under database semantics? |

Do not apply one HPA template to every workload. A stateless API, a consumer group, and a database scale differently. In particular, databases may require sharding, replication, partitioning, or vertical scaling; simply adding database Pods does not automatically increase safe write capacity.

## 15. Example Combining CPU and Queue Metrics

An invoice-processing worker has two load patterns:

- High CPU when rendering PDFs.
- Growing queue backlog when incoming invoices exceed processing speed.

HPA can be configured to use both CPU and an External queue metric:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: invoice-worker
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: invoice-worker
  minReplicas: 2
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
    - type: External
      external:
        metric:
          name: queue_messages_ready
          selector:
            matchLabels:
              queue: invoices
        target:
          type: AverageValue
          averageValue: "25"
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
        - type: Pods
          value: 5
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

HPA calculates recommendations from both CPU and the queue, then selects the result requesting more replicas. This allows scaling on either high CPU or a large backlog. However, before applying this, verify:

- The external metrics adapter provides the metric with the exact selector.
- Queue depth excludes delayed/dead-letter messages if they are not part of immediate processing backlog.
- Databases and object storage can handle the maximum worker count.
- Each Pod has appropriate requests and limits.
- Queue partitions or consumer concurrency support scaling up to 30 Pods.
- Scale-down does not lose in-progress work; consumers must ack/retry safely.

## 16. Common Pitfalls When Choosing Metrics

- **Using only CPU for I/O-bound workloads:** CPU stays low while queues or connection pools fill up.
- **Using memory to scale a memory leak:** Pod count grows while each Pod still leaks memory over time.
- **Using latency as the sole signal:** reacts after SLOs are already breached and may mis-scale when a dependency slows down.
- **Using total queue depth without understanding targets:** `Value` and `AverageValue` targets have different semantics.
- **Setting targets on ideal averages:** ignores bursts, P95/P99, Pod startup, and node provisioning time.
- **Ignoring sidecars:** Pod-level CPU can be skewed by sidecars relative to the application container signal.
- **Ignoring `maxReplicas`:** HPA can push client connections past database or external API limits.
- **Neglecting metric freshness:** adapters returning stale data cause HPA to react at the wrong time.
- **Scaling on throughput alone:** low throughput may reflect zero demand or a bottleneck; evaluate arrival rate and backlog.
- **Scaling up and down too fast:** causes Pod churn, cold caches, reconnect storms, and replica oscillation.
- **Confusing HPA with Cluster Autoscaler:** adding Pods does not create nodes or resolve quotas and topology constraints.

## 17. Self-Check Questions

1. Why does CPU utilization fail to fully reflect demand for a worker waiting on messages?
2. How is HPA CPU utilization calculated based on requests?
3. When should `ContainerResource` be used instead of a `Resource` metric?
4. Distinguish request rate, in-flight concurrency, queue depth, and throughput.
5. Why can queue age provide information that queue depth does not show?
6. How do HPA's `Resource`, `ContainerResource`, `Pods`, `Object`, and `External` metrics differ?
7. Why can a latency metric react too late or cause scaling that fails to fix the bottleneck?
8. When HPA uses multiple metrics, why can one metric drive a higher recommended replica count than another?
9. How can VPA changing CPU requests affect HPA CPU utilization?
10. Why must `maxReplicas` be checked against dependency connection limits and capacity?
11. When a metric reports `unknown`, which components should you inspect?
12. How do you verify that adding replicas actually reduces queue/latency rather than merely shifting load onto the backend?

Choosing autoscaling metrics means choosing a signal representing demand that a new replica can actually handle. CPU fits compute-heavy workloads; concurrency and request rate fit request-serving services; queue depth and queue age fit workers; memory is useful when footprint scales with load; latency is a quality indicator to monitor and should only drive scaling once causality is verified. With clear metric semantics, load-tested targets, a fresh pipeline, and well-tuned behavior, HPA can scale workloads to match real demand without amplifying system bottlenecks.
