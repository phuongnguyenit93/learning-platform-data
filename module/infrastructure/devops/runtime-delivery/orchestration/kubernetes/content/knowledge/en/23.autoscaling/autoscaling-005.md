# Custom Metrics, External Metrics, and Adapter Requirements

## 1. Problem: HPA is created, yet metrics remain "unknown"

A payment processing application runs as a `Deployment` with three Pods. The team wants to automatically increase replicas when HTTP traffic rises or when the work queue accumulates unprocessed messages. They create a `HorizontalPodAutoscaler` (HPA) referencing `http_requests_per_second` or `queue_messages_ready` and see the API server report `created`. However, `kubectl get hpa` displays `<unknown>` under `TARGETS`, and `kubectl describe hpa` states it cannot fetch the metric.

The root cause may **not lie in the Deployment or the HPA formula**: Kubernetes does not natively know business metrics or queue telemetry. HPA requires the **appropriate Metrics API**, an **adapter** that translates Kubernetes queries into monitoring/data-source queries, and real metric data with valid units, labels, access permissions, and freshness.

This lesson belongs to the **Autoscaling** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pods, Deployments, Services, networking, scheduling, and RBAC to autoscaling, monitoring, and safe workload operations based on desired state.

### After this lesson, you will be able to

1. Distinguish **resource metrics**, **custom metrics**, and **external metrics** when HPA evaluates load.
2. Identify the three API groups: `metrics.k8s.io`, `custom.metrics.k8s.io`, and `external.metrics.k8s.io`.
3. Explain why **metrics-server does not automatically provide custom/external metrics** and what dependencies an adapter requires.
4. Write an `autoscaling/v2` HPA using `Pods`, `Object`, or `External` metrics and understand `Value`/`AverageValue`.
5. Compute recommended replicas and handle multiple metrics, tolerance thresholds, min/max bounds, and scaling behavior.
6. Read HPA status, Events, APIServices, adapters, and metric sources to troubleshoot `FailedGetPodsMetric`, `FailedGetObjectMetric`, or `FailedGetExternalMetric`.
7. Design metrics with proper scope, selectors, units, and freshness to avoid erroneous autoscaling or runaway cost.
8. Perform a **read-only** lab on existing APIs and a bounded-replica HPA lab **only when the metric/adapter is preconfigured**.
9. Draw the boundaries between HPA, node autoscalers, Vertical Pod Autoscaler (VPA), and event-driven systems such as KEDA.

> **Safety:** Do not install metrics adapters, KEDA, Prometheus, APIServices, or alter cluster-level RBAC in this lab. Do not run load benchmarks against real applications, do not modify production HPA/VPA, and do not create queues/cloud resources just to "watch scaling happen." Some metric names below are **illustrative** and do not imply your cluster publishes them. Only apply an HPA when the adapter and metric truly exist, are authorized, and have clear replica/cost limits.

## 2. HPA recap: a controller that adjusts replicas from load signals

### 2.1. What does HPA observe and write?

A `HorizontalPodAutoscaler` is a Kubernetes controller that continuously:

1. Reads `scaleTargetRef` pointing to a workload supporting the **scale subresource**, such as a `Deployment` or `StatefulSet`.
2. Queries the metrics requested in `spec.metrics[]` through Kubernetes metrics APIs.
3. Computes recommended replicas from current values and targets.
4. Enforces `minReplicas`, `maxReplicas`, tolerance, and `spec.behavior`.
5. Updates the workload's **scale subresource** if needed.
6. Records `status.currentMetrics`, `desiredReplicas`, `currentReplicas`, conditions, and Events.

```mermaid
flowchart LR
    SRC["Application / Queue / Monitoring"] --> AD["Adapter / Metrics provider"]
    AD --> API["Kubernetes Metrics API"]
    HPA["HPA controller"] -->|"GET metrics"| API
    HPA -->|"UPDATE /scale"| DEP["Deployment / StatefulSet"]
    DEP --> POD["Pod replicas"]
    SCH["Scheduler / Nodes"] --> POD
    POD -. "emit / influence metrics" .-> SRC
```

HPA does not create Pods directly and **does not add nodes**. After HPA updates desired replicas, the Deployment/StatefulSet controller manages Pods; the scheduler must find suitable nodes. If the cluster lacks CPU, memory, storage, or nodes, new Pods may sit `Pending` even when HPA computed everything properly.

### 2.2. Prerequisites before any metric

- The target workload exists in the right namespace, exposes a `/scale` subresource, and HPA has permission to update scale.
- `minReplicas` and `maxReplicas` are sensible and cannot drive load/cost over budget.
- Pod templates declare resource requests/limits fitting the workload and scheduler; **custom/external metrics do not replace** setting resource requests.
- The adapter and metric source are healthy, fresh, correctly scoped to the workload, and readable.
- Observability covers replicas, request latency, queue age/backlog, app errors, and cost.

**HPA scaling accurately does not guarantee a healthy system.** Scaling replicas can still overload backend databases, queue consumers, connection pools, or external APIs.

## 3. Three metric families: resource, custom, and external

| Metric family | What is the metric bound to? | Typical Metrics API | Examples |
| --- | --- | --- | --- |
| **Resource** | CPU/memory of a Pod or container | `metrics.k8s.io` via metrics-server (in common deployments) | CPU utilization 70%, memory `averageValue` 600Mi |
| **Custom** | A Kubernetes object (`Pods` or `Object`) | `custom.metrics.k8s.io` | HTTP requests/s per Pod; QPS attached to a Service |
| **External** | A signal not tied directly to a Kubernetes object | `external.metrics.k8s.io` | Queue ready message count; external batch/backlog length |

All three types can coexist inside **one HPA** if adapters support them and the metric semantics are well designed.

### 3.1. Resource metrics

`Resource` metrics typically target `cpu` or `memory` on the workload's Pods. For CPU utilization, HPA compares against Pod **CPU requests**; missing or misconfigured requests break target calculation. `kubectl top pods` reads resource metrics via `metrics.k8s.io` when metrics-server is present.

**Limitation:** `kubectl top` succeeding proves resource metrics work—it **does not** prove `custom.metrics.k8s.io` or `external.metrics.k8s.io` are functional.

### 3.2. Custom metrics

Custom metrics reflect application- or service-specific telemetry queried **against an in-cluster Kubernetes resource**:

- `Pods` metric: associated with Pods; HPA evaluates it across target Pods.
- `Object` metric: associated with a specific object such as a `Service`, `Ingress`, or other adapter-supported resource.

Examples:

- `http_requests_per_second` per frontend Pod.
- `inflight_requests` on a Service.
- `active_sessions` linked by an adapter to a Kubernetes object.

"Custom" does not automatically mean Prometheus; it simply describes the **Kubernetes API structure and object association**. The backing source can be Prometheus, an APM platform, or another pipeline as long as the adapter translates it properly.

### 3.3. External metrics

External metrics describe signals not bound to a specific Pod or Service resource, such as:

- `queue_messages_ready` of a job queue.
- `pending_jobs` from a system outside the cluster.
- Backlog depth of a stream/partition group.
- Event count awaiting processing from an external event source.

HPA remains namespaced, while the metric is served via `external.metrics.k8s.io` and usually filtered by a **metric label selector** to avoid pulling data from other queues or tenants.

"External" does not necessarily mean outside the Internet; it means the metric is **not indexed by a Kubernetes object like a custom metric**. Even a metric from an in-cluster Prometheus can be exposed as External by an adapter.

### 3.4. One signal can be modeled in multiple ways

Total HTTP requests/s for a Service can be exposed as:

- An `Object` metric attached to `Service` with `target.averageValue` dividing load per replica.
- A `Pods` metric reporting requests/s per individual Pod.
- An `External` metric representing total traffic for an unattached endpoint.

These three designs produce **different replica math semantics**. Do not choose a metric type just because an adapter exposes it conveniently; choose based on the signal and object you intend to scale.

## 4. Three APIs and the corresponding adapter requirements

### 4.1. Kubernetes Metrics APIs

```mermaid
flowchart TB
    HPA["HPA autoscaling/v2"]
    HPA --> RES["metrics.k8s.io"]
    HPA --> CUSTOM["custom.metrics.k8s.io"]
    HPA --> EXT["external.metrics.k8s.io"]
    RES --> MS["metrics-server"]
    CUSTOM --> CA["Custom Metrics Adapter"]
    EXT --> EA["External Metrics Adapter"]
    CA --> STORE["Monitoring / time series / APM"]
    EA --> QUEUE["Queue / Monitoring / event source"]
    CA -. "can share one provider" .-> EA
```

| API group | Purpose | Common versions | Notes |
| --- | --- | --- | --- |
| `metrics.k8s.io` | Pod/node CPU/memory | `v1beta1` | Commonly served by metrics-server |
| `custom.metrics.k8s.io` | `Pods`/`Object` metrics | `v1beta1` or `v1beta2` depending on adapter | Requires a custom metrics provider |
| `external.metrics.k8s.io` | Metrics not bound to Kubernetes objects | `v1beta1` in many implementations | Requires an external metrics provider |

**Do not hardcode an API version before checking discovery**: adapters may register different versions. An `autoscaling/v2` HPA still talks to whichever metrics API group/version is registered underneath.

### 4.2. What metrics-server can and cannot do

Metrics-server typically scrapes CPU/memory from kubelets and serves `metrics.k8s.io` for resource-metric HPAs and `kubectl top`.

It **is not a full time-series database** and **does not by default**:

- Collect application HTTP requests/s.
- Query message counts in RabbitMQ, Kafka, SQS, or other queues.
- Serve application metrics via `custom.metrics.k8s.io`.
- Serve `external.metrics.k8s.io`.

If an HPA uses a custom metric and only metrics-server is installed, `kubectl top` working **will not fix** custom metric unavailability errors.

### 4.3. What does an adapter do?

A **metrics adapter/provider** turns Kubernetes-style requests into scalable values:

1. Registers and serves the required Kubernetes metrics API version, typically via the API aggregation layer/`APIService`.
2. Accepts queries parameterized by resource, namespace, metric name, and metric selector.
3. Maps them to source queries: Prometheus queries, APM backends, queue APIs, or custom services.
4. Normalizes metric names, units, values, timestamps, and series attributes.
5. Returns `MetricValueList` or `ExternalMetricValueList` matching the API contract.
6. Enforces authorization, TLS, availability, timeouts, and cross-tenant isolation.

**An adapter cannot invent data out of thin air.** If the app is not instrumented, exporters fail to scrape, Prometheus lacks the series, or queue APIs deny access, a healthy `APIService` still returns "no metrics."

### 4.4. Common implementation approaches

| Ecosystem | Common usage | What to verify |
| --- | --- | --- |
| Prometheus Adapter | Translates Prometheus series into custom/external metrics | Adapter rules, `seriesQuery`, name mapping, `metricsQuery`, labels, freshness |
| Managed monitoring adapter | Exposes cloud monitoring/APM metrics to Kubernetes APIs | Namespace/tenant mapping, IAM, quotas, API latency |
| Custom adapter | Self-built custom/external metrics provider | API conformance, TLS, RBAC, rate limits, HA, ownership |
| KEDA | Event-driven scaling via `ScaledObject`/`ScaledJob` and trigger-backed metrics adapter | KEDA operator, triggers/credentials, generated HPA, bounds/version |
| Metrics-server | CPU/memory resource metrics | Does not replace custom/external providers |

**KEDA does not automatically serve arbitrary custom metrics with the same adapter**. KEDA runs its own operator/adapter exposing metrics for configured scalers; verify its version and trigger types. Also avoid installing another provider when the cluster already runs a platform-managed adapter.

## 5. Custom metric type `Pods`: average load per Pod

### 5.1. Model

An app has 3 replicas, and an adapter returns HTTP requests/s for each Pod:

| Pod | Metric `http_requests_per_second` |
| --- | ---: |
| `api-demo-aaa` | 25 |
| `api-demo-bbb` | 35 |
| `api-demo-ccc` | 30 |
| **Average** | **30** |

If HPA sets `target.averageValue: "20"`, the current/target ratio is `30/20 = 1.5`. Under the basic ratio formula:

```text
desiredReplicas = ceil(currentReplicas * currentAverage / targetAverage)
                = ceil(3 * 30 / 20)
                = ceil(4.5) = 5
```

This is an illustrative calculation **before** tolerance, missing metrics, `minReplicas`/`maxReplicas`, and behavior policies.

### 5.2. `Pods` metric HPA manifest

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-demo-hpa
  namespace: apps
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api-demo
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Pods
      pods:
        metric:
          name: http_requests_per_second
        target:
          type: AverageValue
          averageValue: "20"
```

This is an **illustrative manifest**; do not apply unless `apps/Deployment/api-demo` exists and an adapter serves `http_requests_per_second` for its Pods.

Meaning:

- `scaleTargetRef` points to the workload whose replicas change.
- `metrics[].type: Pods` selects Pod-bound custom metrics.
- `pods.metric.name` must match the **metric published by the adapter**.
- `target.type: AverageValue` targets an **average per Pod**.
- `averageValue: "20"` uses the metric's unit (here requests/s); Kubernetes has no intrinsic knowledge of business units.
- HPA tries to keep load near 20 requests/s/Pod within 2–8 replicas.

### 5.3. A metric selector filters metric labels, not Pod labels

```yaml
metrics:
  - type: Pods
    pods:
      metric:
        name: http_requests_per_second
        selector:
          matchLabels:
            route: checkout
      target:
        type: AverageValue
        averageValue: "15"
```

`metric.selector.matchLabels.route` filters **metric series/labels exposed by the adapter**. It **does not modify** `Deployment.spec.selector` or select Pods labeled `route=checkout`.

Ensure per-Pod series map consistently to Pod identity, the `route` label exists on the metric, and the adapter supports label selectors. Mismatched labels or mappings can yield empty results, unexpected series, or metrics unrepresentative of the workload.

### 5.4. Requirements for `Pods` metrics

- Metrics must exist for the **target Pods** with matching names and scopes.
- Values should express load over a stable window, not a monotonically increasing cumulative counter.
- For requests/s, Prometheus backends usually compute a **rate**, rather than exposing raw `http_requests_total`.
- Mapping between Pod label/UID and metric series must stay consistent across Pod replacements during rollouts.
- Adapters must return fresh timestamps/values and expire deleted Pods' series.
- Account for how HPA handles missing metrics on brand-new or unready Pods before designing aggressive scale-downs.

## 6. Custom metric type `Object`: a signal attached to a resource

### 6.1. When to use an `Object` metric

Instead of per-Pod requests/s, a telemetry source may expose **total traffic** for a `Service` named `checkout`. An `Object` HPA points to the Kubernetes object representing the measured entity.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-object-hpa
  namespace: apps
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Object
      object:
        describedObject:
          apiVersion: v1
          kind: Service
          name: checkout
        metric:
          name: total_requests_per_second
        target:
          type: AverageValue
          averageValue: "40"
```

**Requirements:** Service `apps/checkout` and Deployment `apps/checkout` must exist; the adapter must expose `total_requests_per_second` as a **custom Object metric on that Service**. Creating the Service alone does not create the metric.

### 6.2. `Value` vs. `AverageValue` on `Object`

- With `type: Value`, HPA compares the **object's total value** against the target and scales proportionally from current replicas.
- With `type: AverageValue`, HPA divides the total signal across current replicas to target a **per-replica load budget**.

Suppose 3 replicas, total Service requests/s is 240, target `AverageValue: "40"`:

```text
desiredReplicas ≈ ceil(total_requests_per_second / target_per_replica)
                = ceil(240 / 40) = 6
```

Using `Value: "120"` with the same 240 signal at 3 replicas gives:

```text
desiredReplicas ≈ ceil(3 * 240 / 120) = 6
```

Both happen to give the same number here, yet **their target semantics differ**. Choose `AverageValue` when you want a **per-replica** load budget. Never use an un-reset cumulative counter to represent instantaneous throughput.

### 6.3. Note that `describedObject` does not have to be the scale target

`describedObject` is **the object being measured** (such as a `Service`). `scaleTargetRef` is **the workload whose replicas change** (usually a `Deployment`). They play distinct roles and must reside in compatible API scopes/namespaces.

An object-metric adapter may require explicit mappings for specific resources like `Service` or `Ingress`. Do not assume every adapter supports every Kubernetes kind just because the `Object` API exists.

## 7. External metrics: pending work in external systems

### 7.1. A queue backlog example

A worker group pulls messages from queue `checkout`. Metric `queue_messages_ready` reports **120** waiting messages. Each worker is expected to handle a backlog share of roughly **25 messages** at measurement time, suggesting:

```text
desiredReplicas = ceil(totalQueueDepth / targetAveragePerReplica)
                = ceil(120 / 25)
                = 5
```

This is a basic External `AverageValue` example. Real target sizing must consider per-worker throughput, **message age**, processing SLOs, downstream limits, ack/retry behavior, and how the metric is scraped.

### 7.2. External metric HPA manifest

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-queue-hpa
  namespace: apps
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-worker
  minReplicas: 1
  maxReplicas: 12
  metrics:
    - type: External
      external:
        metric:
          name: queue_messages_ready
          selector:
            matchLabels:
              queue: checkout
        target:
          type: AverageValue
          averageValue: "25"
```

Illustrative manifest only: `apps/Deployment/checkout-worker` must exist alongside an **external metrics adapter** returning `queue_messages_ready` for selector `queue=checkout`. The queue name in the selector is a metric label **produced/normalized by the adapter**, not a direct validation against the cloud broker.

### 7.3. External `Value` and `AverageValue`

| Target | Meaning | Illustrative calculation |
| --- | --- | --- |
| `Value` | Compares the **total** metric value against a total target and scales relative to current replicas | 3 replicas; metric 120; target 100 ⇒ `ceil(3×120/100)=4` |
| `AverageValue` | Average load target **per replica** when the metric represents total pending work | Metric 120; target 25/replica ⇒ `ceil(120/25)=5` |

For queue depth, `AverageValue` is intuitive when targeting "each worker should face ~N queued messages." That **does not automatically hold** for rates, latency percentiles, or metrics that do not divide linearly across workers.

### 7.4. When queue depth alone is not enough

A queue of 120 messages is trivial if workers process 1,000 messages/s, yet severe if each message takes 5 minutes. Also evaluate:

- Arrival rate vs. processing rate; message age and SLA/SLO.
- Pod startup time and broker connection initialization.
- Lease/visibility timeouts, ack/nack, retries/dead-letter queues.
- Partition/concurrency caps; 20 replicas cannot help if a topic has only 4 partitions.
- Whether downstream databases/APIs can handle many concurrent workers.
- How much HPA lags behind traffic bursts, and whether buffer capacity is needed.
- How scale-down avoids interrupting in-flight jobs.

HPA understands metrics and targets, not queue semantics. Pair it with termination grace periods, graceful shutdown, readiness, idempotency, and backpressure.

## 8. KEDA and event-driven scaling systems

### 8.1. Why does KEDA frequently appear in external-metrics discussions?

KEDA is an event-driven autoscaling system supporting triggers from queues, streams, databases, monitoring backends, and other services. Depending on architecture/version, the KEDA operator creates/manages an HPA and runs a metrics adapter serving the external metrics that HPA reads.

Logical model:

```mermaid
flowchart LR
    TRIGGER["Queue / Event source"] --> SCALER["KEDA Scaler"]
    SO["ScaledObject (if KEDA is installed)"] --> OP["KEDA Operator"]
    OP --> HPA["HPA managed by KEDA"]
    HPA --> API["External Metrics API"]
    SCALER --> API
    HPA --> DEP["Deployment / scaleTarget"]
```

This is a conceptual diagram; not every KEDA trigger uses the exact same metric path or scale-to-zero behavior.

### 8.2. KEDA does not eliminate metrics pipeline requirements

- A properly configured `ScaledObject`/trigger for the data source is required.
- Credentials/IAM/secrets need least-privilege read access to queue metrics.
- Metric names, selectors, values, and targets must align.
- The APIService, adapter, and operator must be healthy and version-compatible.
- Do not create a **separate standalone HPA** targeting the same workload if KEDA already creates and manages an HPA for it; two controllers will fight over `spec.replicas`.
- KEDA scale-from-zero (when supported and configured) is an additional control loop; standard Kubernetes HPA **does not automatically enable scale-to-zero** merely by using External metrics.

### 8.3. When to choose HPA + adapter vs. KEDA

| Scenario | HPA + adapter | KEDA |
| --- | --- | --- |
| Monitoring already exposes clean `Pods`/`Object`/`External` metrics with clear governance | Often simpler | Not required |
| Queue triggers span many out-of-the-box event sources | Requires matching adapter/queries | Convenient built-in scalers |
| Strict limits on adding extra controllers/CRDs | Reuses existing platform adapter | Requires approving operator/CRDs |
| Need scale-to-zero waking up on events | Do not assume default HPA supports it | Evaluate KEDA triggers/activation if approved |
| Platform team already standardized on HPA/adapters | Stick to existing workflow | Add only with clear justification |

**This lab does not recommend installing KEDA**. Learners only need to understand the role of an adapter serving the External Metrics API and operator ownership if an environment uses KEDA.

## 9. How does HPA calculate replicas across multiple metrics?

### 9.1. Basic proportional formula

For metrics expressed as a per-Pod average:

```text
desiredReplicas = ceil(currentReplicas × currentMetric / desiredMetric)
```

Example: 4 replicas, CPU utilization or custom `Pods` metric at 80 against a target of 50:

```text
ceil(4 × 80 / 50) = ceil(6.4) = 7 replicas
```

These calculations exclude tolerance, Pods missing metrics, scaling policies, and replica bounds.

### 9.2. Target types are not interchangeable

| Metric source | Typical target | Use case |
| --- | --- | --- |
| `Resource` CPU | `Utilization.averageUtilization` | CPU usage / CPU request |
| `Pods` custom | `AverageValue.averageValue` | Average metric per Pod |
| `Object` custom | `Value.value` or `AverageValue.averageValue` | Object-bound value, total or divided per replica |
| `External` | `Value.value` or `AverageValue.averageValue` | External aggregate signal outside Kubernetes |

Do not use `Utilization` for queue depth or custom `Pods` metrics, as HPA has no "queue metric request" equivalent to CPU requests.

### 9.3. Multiple metrics: pick the largest recommendation

When HPA declares multiple entries in `spec.metrics[]`, it computes a recommendation per metric and chooses the **largest replica count** per controller logic, before bounds/behavior.

Example:

- Custom requests/s recommends 5 replicas.
- External queue backlog recommends 7 replicas.
- Resource CPU recommends 4 replicas.

The baseline result is **7**, then min/max, rate limits, and stabilization apply.

**Missing metric caveat:** If one metric fails to evaluate while remaining metrics suggest scaling **down**, HPA may **skip scaling down** to avoid cutting capacity blind. If a valid metric suggests scaling **up**, HPA can still scale up. Never assume a broken metric guarantees normal downscaling on remaining metrics.

### 9.4. Tolerance and scaling behavior

HPA ignores very small fluctuations around the target (controller default tolerance is commonly ~**10%**, depending on version/control-plane config). You can tune behavior:

```yaml
# HPA autoscaling/v2 spec snippet
spec:
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
```

This is a **snippet**, not a complete HPA. Meaning:

- `scaleUp` caps replica additions per time window.
- `scaleDown.stabilizationWindowSeconds` prevents scaling down from brief metric dips.
- `minReplicas`/`maxReplicas` still cap total replicas.
- Defaults and extended features vary by Kubernetes version/configuration; verify against actual HPA objects and controller flags.

### 9.5. Avoid counterproductive feedback loops

A "requests/s per Pod" metric usually drops as Pods are added (assuming even load balancing). However, **total CPU of a fixed batch job** or **backlog growing from consumer retries** can create harmful feedback loops:

- Scale-up opens more concurrent DB connections, triggering timeouts.
- Retries inflate queue backlog; HPA scales up further, causing more retries.
- Rapid scale-down aborts un-ACKed work.
- Latency metrics driven by a slow downstream cannot be cured by adding Pods.

Choose metrics that correlate reliably with processing capacity and validate them with **approved** load tests in staging.

## 10. Designing metrics properly: names, units, freshness, and labels

### 10.1. Counters, gauges, and rates

| Measurement type | Example | Safe usage |
| --- | --- | --- |
| Cumulative counter | `http_requests_total` | Convert to a **rate** over a meaningful window |
| Gauge | `queue_messages_ready` | Can be used directly if representing current backlog |
| Duration/latency | `request_duration_seconds` or histogram | Verify aggregation/percentile and whether scaling helps |
| Derived metric | `requests_per_second` | Verify query, window, units, missing series, and label filters |

Cumulative counters increase monotonically over time. If HPA scales on a raw total, replicas can rise indefinitely even while current QPS drops.

### 10.2. Metrics must be scoped to the right tenant/workload

On external metrics, `metric.selector` can specify:

```yaml
metric:
  name: queue_messages_ready
  selector:
    matchLabels:
      tenant: checkout
      queue: priority
```

Every label must be mapped properly by the adapter. If an adapter ignores selectors or returns the organization-wide queue total, one tenant's HPA could scale on another tenant's traffic—a **correctness and security issue**.

### 10.3. Do not treat a missing metric as zero

"Missing metric data" is not the same as "empty queue." If a scrape fails, an external API times out, or labels drop during a rollout, an adapter might return an error or empty set. Substituting 0 for missing data could trick HPA into scaling down erroneously.

A safe adapter needs explicit policies for:

- Data timestamps and freshness.
- Missing metrics or series.
- `NaN`, negative, or overflow values.
- Duplicate series or multiple queues matching a selector.
- Lag between the data source and the adapter.
- Authentication, rate limits, and connection timeouts.
- Series turnover for newly created or terminated Pods.

### 10.4. Scrape and reconcile intervals

Metrics sampled once a minute may miss a queue spike lasting seconds. Yet polling infinitely fast overloads monitoring, adapters, API aggregation, and brokers.

Evaluate end-to-end latency: source updates metric → exporter/scraper → store/query → adapter → HPA sync → workload replica update → Pod scheduling/startup → load processing. Every stage adds delay. Even "fresh" metrics cannot absorb instantaneous spikes if the app takes 3 minutes to boot.

## 11. Adapter prerequisites: APIService, RBAC, TLS, and backend

### 11.1. Aggregated APIs must actually be served

For adapters using the Kubernetes API aggregation layer, an `APIService` registers the group/version and backing Service. Common APIService names include:

```text
v1beta1.metrics.k8s.io
v1beta1.custom.metrics.k8s.io
v1beta2.custom.metrics.k8s.io
v1beta1.external.metrics.k8s.io
```

**Not all of these need to exist**; check which versions your adapter actually registers. A cluster might serve only one custom metrics version.

If the APIService shows `Available=False` or HTTP requests to the API group fail, HPA cannot read those metrics even when Prometheus or the queue itself is healthy.

### 11.2. What adapter infrastructure requires

| Dependency | Why it matters |
| --- | --- |
| Adapter Pod/Service or provider endpoint | Serves API aggregation requests |
| `APIService.spec.service` and group/version | Routes the API group to the backend endpoint |
| CA bundle / TLS serving certificate | Allows the API aggregator to verify the adapter |
| Authentication/authorization | Prevents unauthorized metric reads across scopes |
| ServiceAccount/RBAC | Lets the adapter inspect Kubernetes resources and query sources properly |
| Prometheus/backend/queue credentials | Reads actual telemetry |
| Mapping/query definitions | Translates metric names, resources/namespaces/labels to series |
| Resource requests/limits and HA | Prevents the adapter from becoming a bottleneck under HPA polling |
| Observability | Tracks health, errors, latency, stale series, APIService availability |

**Never use `insecureSkipTLSVerify` or grant `cluster-admin` as a "quick fix"** for a failing APIService. Fix CAs, certificates, and RBAC per provider documentation.

### 11.3. Metric access is a separate authorization boundary

Kubernetes authorization can restrict reads on `custom.metrics.k8s.io` and `external.metrics.k8s.io`. The adapter also needs read access to the monitoring/broker source and must isolate namespaces/tenants.

Someone with `get pods` **does not automatically have permission** to read all metrics or queue secrets. When `kubectl get --raw` returns `Forbidden`, that is an **RBAC** signal, not proof the metric source is down. Request read access through the platform team instead of granting `cluster-admin`.

### 11.4. Other controllers cannot always reach the adapter

An adapter might run in a system namespace while egress NetworkPolicies or firewalls block it from reaching monitoring. Or the APIService is registered, yet the adapter Service has no Ready endpoints.

Debug across layers:

1. Is the APIService group/version registered?
2. Is the APIService `Available`, with working TLS/Service routing?
3. Are adapter Pods/Services healthy?
4. Does the adapter have permissions and network reachability to the metric backend?
5. Do query mappings/names/selectors return valid data for the resource/namespace?
6. Are values/timestamps fresh and units accurate?
7. Does HPA show the expected metrics and conditions?

## 12. Lab A: inspecting existing metrics APIs and HPAs — read-only

Lab A **creates no** Deployments, HPAs, or monitoring infrastructure. Minimum requirements: a **dev/lab** cluster, `kubectl`, and read access per organizational policy.

### 12.1. Verify context before querying

Commands illustrate context `kind-lab-k8s`; replace with your actual dev/lab context.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes
kubectl --context=kind-lab-k8s auth can-i list apiservices.apiregistration.k8s.io
```

If you lack permission to list APIServices, do not escalate privileges. Run whatever discovery commands are permitted or ask the platform team which providers are deployed.

### 12.2. Discovery: resource metrics vs. custom/external

```bash
kubectl --context=kind-lab-k8s get apiservices
kubectl --context=kind-lab-k8s get --raw /apis/metrics.k8s.io
kubectl --context=kind-lab-k8s get --raw /apis/custom.metrics.k8s.io
kubectl --context=kind-lab-k8s get --raw /apis/external.metrics.k8s.io
```

Depending on the cluster, one or more commands may return `NotFound`, `Forbidden`, or API unavailable. These are **diagnostic facts**, not a reason to create new APIServices just to get output.

Note the published groups/versions; never assume `v1beta2` for custom or `v1beta1` for external without checking discovery.

### 12.3. Inspect registered APIServices

```bash
kubectl --context=kind-lab-k8s \
  get apiservices -o wide
kubectl --context=kind-lab-k8s \
  describe apiservice APISERVICE_NAME
```

Replace `APISERVICE_NAME` with an **actual** name from the list—for example `v1beta2.custom.metrics.k8s.io` or `v1beta1.external.metrics.k8s.io`. Check:

- `spec.group`/`version`.
- `spec.service.namespace/name`.
- `status.conditions[Available]` and `reason/message`.
- API aggregator certificate or Service endpoint errors if `Available` is False.
- Controller/adapter owner per organizational docs.

`APIService Available=True` only confirms API aggregation connectivity; it **does not prove a specific metric name or series exists**.

### 12.4. Are resource metrics working?

```bash
kubectl --context=kind-lab-k8s top nodes
kubectl --context=kind-lab-k8s top pods -A
```

If `kubectl top` succeeds, `metrics.k8s.io` is serving CPU/memory. That is only a **resource metrics check**. Do not report "custom/external OK" without querying the other two APIs.

### 12.5. Inspect existing HPAs in authorized namespaces

```bash
kubectl --context=kind-lab-k8s get hpa -A
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get hpa HPA_NAME -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  describe hpa HPA_NAME
```

Only substitute `APP_NAMESPACE/HPA_NAME` for objects you are authorized to read. Observe:

- `spec.metrics[].type`: `Resource`, `ContainerResource`, `Pods`, `Object`, or `External`?
- Does `status.currentMetrics[]` contain values and metric names?
- `status.conditions[]`: `AbleToScale`, `ScalingActive`, `ScalingLimited` and `reason`/`message`.
- `status.currentReplicas`, `desiredReplicas`, and `lastScaleTime`.
- Do `Events` report metric fetch errors, scaling caps, or target issues?

Do not assume every HPA has the same conditions or that all versions/controllers emit identical reasons/messages.

### 12.6. Recording table

| Check level | Observed value | Scoped conclusion |
| --- | --- | --- |
| Metrics-server/resource API | API group, `kubectl top` | Whether CPU/memory are available |
| Custom metrics API | Group/version and APIService health | Whether a custom metrics endpoint exists |
| External metrics API | Group/version and APIService health | Whether an external metrics endpoint exists |
| Adapter backend | Provider/version/config owner | Whether specific metrics can be queried |
| HPA status | Type, current/target, conditions | Whether HPA reads metrics and decides scale |
| Workload status | Replicas/Pods Ready/Pending | Whether new replicas can actually run |
| Application SLO | Latency/errors/queue age | Whether scaling replicas actually helps |

**Lab A is complete** when you can distinguish "API registered" from "valid metric name/labels/timestamp exists" and "HPA actually scales effectively."

## 13. Lab B: querying an **existing metric** via the API — read-only

Lab B requires the platform team to confirm at least one real custom or external metric and read permissions in the lab namespace. **Never assume** the illustrative metric names below exist on your cluster.

### 13.1. Querying a Custom `Pods` metric (example)

Suppose an adapter serves:

- API version `custom.metrics.k8s.io/v1beta2`.
- Metric name `http_requests_per_second`.
- Namespace `autoscaling-metrics-lab`.
- Real Pods emitting metric series.

**Sample command—use only when all conditions above hold:**

```bash
kubectl --context=kind-lab-k8s get --raw \
  '/apis/custom.metrics.k8s.io/v1beta2/namespaces/autoscaling-metrics-lab/pods/*/http_requests_per_second'
```

A successful response returns a `MetricValueList` whose `items[]` contain `describedObject`, `metricName`, `timestamp`, and `value` per the API version. If it returns `404/NotFound`:

- Does that API version exist?
- Do the namespace and Pods exist?
- Is the metric name exposed exactly like that by the adapter?
- Are resource series mappings/labels accurate?
- Is the adapter filtering out stale metrics?

**Never conclude "the adapter is broken" from querying an imaginary metric name.**

### 13.2. Querying an External metric (example)

Suppose `v1beta1.external.metrics.k8s.io` exists and `queue_messages_ready` is exposed by the adapter in the test namespace:

```bash
kubectl --context=kind-lab-k8s get --raw \
  '/apis/external.metrics.k8s.io/v1beta1/namespaces/autoscaling-metrics-lab/queue_messages_ready?labelSelector=queue%3Dcheckout'
```

`queue%3Dcheckout` is the URL-encoded label selector `queue=checkout`. Replace metric name, namespace, and label selector with approved values.

The response may be an `ExternalMetricValueList`. Inspect **series/labels, value, and timestamp** to ensure you are not accidentally reading another queue. If you get `403`, check external metrics API permissions rather than granting cluster-wide access.

### 13.3. Inspect metric data, not just HTTP 200

Checklist:

1. Response `kind/apiVersion` matches the API.
2. `items[]` contains expected non-empty entries.
3. Resource (custom) or metric labels (external) match the intended workload/queue.
4. Timestamp is fresh enough for the load-change rate and platform criteria.
5. `value` has the right units: requests/s vs. cumulative counter; queue depth vs. message rate.
6. Series counts/aggregation order do not double-count total load.
7. After a Pod rollout, mappings do not stick to deleted Pods' series.
8. No secrets/credentials are printed when capturing evidence.

**HPA cannot fix a wrong query.** Fix the metrics pipeline/adapter mapping before enabling scaling.

## 14. Lab C (optional): replica-capped HPA on a test Deployment

**Proceed only if** your dev/lab cluster has a healthy adapter, a real approved metric from the platform team, and permissions to create Deployments/HPAs in a dedicated namespace. This lab **does not create a metric source**; in particular, plain nginx below **does not emit `http_requests_per_second`**. Without a matching metric, **do not apply HPA**; use Labs A/B and the calculation exercises in sections 5–9 instead.

### 14.1. Preflight and namespace

Example context `kind-lab-k8s`; replace with your actual lab cluster:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get nodes
kubectl --context=kind-lab-k8s get apiservices
kubectl --context=kind-lab-k8s auth can-i create namespaces
```

Only if the namespace does not exist yet and is dedicated to you:

```bash
kubectl --context=kind-lab-k8s create namespace autoscaling-metrics-lab
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  auth can-i create deployments
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  auth can-i create horizontalpodautoscalers.autoscaling
```

If the namespace already exists, stop and verify owner/resources. Never apply manifests into a namespace holding someone else's workloads or HPAs.

### 14.2. Create a lightweight target Deployment

Save `metric-demo-deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: metric-demo
  namespace: autoscaling-metrics-lab
  labels:
    app: metric-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: metric-demo
  template:
    metadata:
      labels:
        app: metric-demo
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
```

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f metric-demo-deployment.yaml
kubectl --context=kind-lab-k8s apply \
  -f metric-demo-deployment.yaml
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  rollout status deployment/metric-demo --timeout=180s
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  get deployments,pods -o wide --show-labels
```

**Important:** the Deployment only provides a safe scale target with stable Pod labels; it **has no custom metric exporter**. A `Pods` HPA on an HTTP metric only works if platform lab monitoring/adapters are preconfigured to emit real metrics for these Pods. Never enable scaling on fake series.

### 14.3. Choose *one* confirmed metric

The following two options are **mutually exclusive alternatives**—do not apply both at once and **never create two HPAs competing over one Deployment**.

**Option A — Existing Custom `Pods` metric:** Save `metric-demo-hpa-custom.yaml` and **substitute the metric name/target from Lab B**:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: metric-demo-hpa
  namespace: autoscaling-metrics-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: metric-demo
  minReplicas: 1
  maxReplicas: 3
  metrics:
    - type: Pods
      pods:
        metric:
          name: REPLACE_WITH_PUBLISHED_PODS_METRIC
        target:
          type: AverageValue
          averageValue: "20"
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

Use only when the adapter publishes a **real custom `Pods` metric for `metric-demo` Pods**, with matching units and an approved target of `20`. Do not leave placeholders unreplaced.

**Option B — Existing External metric:** Save `metric-demo-hpa-external.yaml` and substitute the real metric/selector/target:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: metric-demo-hpa
  namespace: autoscaling-metrics-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: metric-demo
  minReplicas: 1
  maxReplicas: 3
  metrics:
    - type: External
      external:
        metric:
          name: REPLACE_WITH_PUBLISHED_EXTERNAL_METRIC
          selector:
            matchLabels:
              queue: REPLACE_WITH_APPROVED_TEST_QUEUE
        target:
          type: AverageValue
          averageValue: "25"
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

**Option B only simulates scale decisions**. Nginx is not a queue consumer; do not use this result to claim queues were drained or throughput rose. Use an **approved test queue/metric**—never reference a production queue label just to watch replicas grow.

### 14.4. Confirm the metric before applying HPA

Creating the target Deployment is **not enough**. Before HPA:

1. Verify the adapter API group/version and `APIService Available`.
2. Query the exact metric by resource/namespace/selector as in section 13.
3. Confirm the metric returns **series with fresh timestamps** for the lab Pods, or the External metric returns the approved test source.
4. Check `Value`/`AverageValue` target, units, and min/max replicas.
5. Confirm no other HPA, KEDA `ScaledObject`, or VPA controls the target.
6. Ensure quota/resource budget accommodates up to 3 replicas.

If any prerequisite fails: **stop and do not apply HPA**; do not alter adapters or cluster RBAC to force the lab through.

### 14.5. Apply HPA and inspect status

Pick **only one** of the two files above, for example Option A:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f metric-demo-hpa-custom.yaml
kubectl --context=kind-lab-k8s apply \
  -f metric-demo-hpa-custom.yaml

kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  get hpa metric-demo-hpa -o wide
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  describe hpa metric-demo-hpa
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  get hpa metric-demo-hpa -o yaml
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  get deployment metric-demo -o wide
```

If choosing B, update the filename in **both apply commands**; do not apply A and then apply B to "compare" while the controller is running.

Expected when the metrics pipeline is healthy:

- `status.currentMetrics` lists the requested metric type/name.
- Conditions generally show `ScalingActive=True` when the metric is valid and the target is scalable; reasons vary by controller.
- `currentReplicas`, `desiredReplicas`, and target replicas stay within `1..3`.
- The Deployment controller creates Pods matching `spec.replicas` written by HPA.

**There is no guarantee replicas will change** if current metrics are near target, unchanging, capped, or stabilized. This lab checks the **pipeline and decision loop**, without requiring synthetic load.

### 14.6. Bounds of conclusions

| Observation | What you can conclude | What you cannot conclude yet |
| --- | --- | --- |
| HPA object created | API accepted the manifest | Whether the adapter actually has metrics |
| Metrics API returns fresh data | Adapter can serve that specific query | Whether HPA uses the right type/selector |
| HPA `ScalingActive=True` | HPA evaluates the metric in current scope | Whether new Pods are Ready or app SLOs are met |
| HPA `desiredReplicas=3` | HPA recommends 3 replicas within bounds | Whether nodes have capacity or queues are draining |
| Deployment has 3 Ready Pods | Workload scale-out works | Whether load balances evenly or downstreams are healthy |
| HPA `<unknown>` | Summary lacks sufficient data | Exact root cause before reading `describe`/events |

## 15. Diagnosing custom/external metric failures

### 15.1. Top-down troubleshooting flow

1. **Right context, namespace, HPA?** Check `scaleTargetRef` and `spec.metrics[]`.
2. **Is the target scalable?** Valid `/scale` on Deployment/StatefulSet/CRD, controllers, and RBAC.
3. **What do HPA conditions say?** `ScalingActive`, `AbleToScale`, `ScalingLimited`, `reason`/`message`, and Events.
4. **Does the Metrics API group/version exist?** Resource vs. custom/external; check discovery and APIService.
5. **Are APIService `Available` and the adapter healthy?** Service endpoints, TLS/CA, RBAC, adapter Pods/namespace.
6. **Are metric name/resource/selector right?** Compare HPA `spec.metrics` against adapter rules and source labels.
7. **Does real metric data exist?** Values, units, timestamps, duplicates, stale/missing series.
8. **Do HPA queries and manual queries share the same scope?** Namespace, Pod identities, resource names, metric selectors.
9. **If HPA scaled, why are Pods not Ready?** Quotas, requests, scheduling, images, storage, readiness, CNI.
10. **After fixing, re-verify:** Metrics API, HPA current metrics/conditions, replicas, application SLO, cost.

### 15.2. Primary diagnostic commands

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get hpa HPA_NAME -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  describe hpa HPA_NAME
kubectl --context=kind-lab-k8s \
  get apiservices -o wide
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get deployments,pods -o wide
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get events --sort-by=.metadata.creationTimestamp
```

Replace placeholders with existing authorized objects. If a metrics API group is absent, ask the platform team to confirm the provider rather than installing a new adapter on a shared cluster.

### 15.3. Symptom table

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| `kubectl top` works, custom metric stays `<unknown>` | Metrics-server only serves resource metrics | `custom.metrics.k8s.io` discovery/APIService |
| `FailedGetPodsMetric` | Wrong metric name, no per-Pod series, adapter error | Raw custom metrics API query, Pod IDs/labels |
| `FailedGetObjectMetric` | Object metric not published by adapter or wrong object | `describedObject`, namespace/kind/name, API query |
| `FailedGetExternalMetric` | External API/queue query failed or selector mismatch | APIService, adapter logs, `ExternalMetricValueList` |
| `APIService Available=False` | Adapter Service/endpoints, CA/TLS, or network/RBAC issue | `describe apiservice`, provider health |
| APIService `Available=True`, metric `NotFound` | Incorrect mapping/query/name/labels | Adapter rules and source series |
| Metric has values yet HPA does not scale up | Inside tolerance, at `maxReplicas`, or capped by `behavior` | current/target, `ScalingLimited`, policies |
| HPA recommends scaling up yet Pods stay Pending | Insufficient node capacity, quotas, scheduling/PVCs | Deployment/Pod Events, scheduler |
| HPA scales down too fast causing backlog | Metric/target lag, stabilization, or downstream bottleneck | Queue age, lag, `scaleDown` behavior |
| HPA skips scale-down when one metric fails | Multi-metric error and conservative downscale rule | `spec.metrics`, Events, current metrics |
| Cross-tenant metrics mixed together | Bad selector/mapping; adapter fails to filter | Metric labels, queue/namespace ownership |
| Counter grows continuously, replicas climb steadily | Raw cumulative counter used instead of rate | PromQL/query and unit/time window |
| Metric appears frozen | Stale scraper/adapter cache or broken upstream API | Timestamps, source health, retry logs |
| Metrics vanish after Pod rollout | Series keyed by old Pod name/UID | Adapter resource mapping and relabeling |
| HPA and KEDA/another HPA fight over replicas | Two autoscaling controllers on the same target | `get hpa -A`, `ScaledObject` owner, GitOps |
| HPA scales out yet throughput stays flat | DB/queue partitions/downstream bottleneck | SLOs, concurrency, worker logs, external limits |

### 15.4. Be careful interpreting status `reason` strings

Sample status snippet:

```yaml
status:
  conditions:
    - type: AbleToScale
      status: "True"
      reason: SucceededGetScale
      message: "the HPA controller was able to get the target scale"
    - type: ScalingActive
      status: "False"
      reason: FailedGetExternalMetric
      message: "unable to get external metric ..."
```

This is an **illustrative example**, not complete output from a specific cluster. Exact `reason`/`message` values vary by Kubernetes version and failure source; prioritize **reading Events and adapter/source logs** rather than grepping for one fixed reason string.

`status.currentMetrics[]` may be partial or absent when queries fail. `status.desiredReplicas` reflects the current/previous reconcile decision, not proof of a healthy data plane.

## 16. Operational workflow: designing a safe autoscaler

### 16.1. Define a metric contract first

A "metric contract" should document:

| Element | Required details |
| --- | --- |
| Scale target | Namespace/kind/name, workload owner |
| Metric type | `Resource`, `Pods`, `Object`, or `External` |
| API group/version | Adapter provider and APIService |
| Metric name/labels | Name, label selectors, tenant/queue/workload scope |
| Unit & semantics | Gauge/counter rate, requests/s, jobs, messages, seconds |
| Aggregation | Per Pod, total object/queue, sum or average |
| Sampling/freshness | Interval, max metric age, failure behavior |
| Target value | Derived from throughput/capacity/SLOs, not arbitrary |
| Min/max replicas | Node capacity, budgets, and downstream limits |
| Scale behavior | Stabilization/cooldowns, scale-up/down rates |
| Ownership & RBAC | Platform adapter, monitoring, queue credentials |
| Validation | Adapter API query, HPA status, load test/SLOs, rollback |

Never put a metric into an HPA before verifying an **authoritative emitting source**. A descriptive metric name alone does not make the contract valid.

### 16.2. HPA vs. Cluster Autoscaler/Node Autoscaler and VPA

| System | What does it change? | Interactions to consider |
| --- | --- | --- |
| **HPA** | Pod replica count on the scale target | New Pods may go Pending if nodes lack capacity |
| **Node autoscaler / Cluster Autoscaler** | Node capacity from Pending Pods/capacity rules | Node provisioning lag, quotas, disruptions |
| **VPA** | Recommends/adjusts resource requests/limits by mode | Can conflict when modifying CPU/memory alongside Utilization HPA |
| **KEDA** | Event/trigger-driven scaling, usually via a managed HPA | Do not create another standalone HPA competing on the target |
| **Scheduler** | Selects nodes for Pods using requests, taints/affinity, volumes | Does not change Pod replicas |

An HPA using custom/external metrics still needs **accurate resource requests** so Pods can be scheduled. If CPU requests are too low or memory limits trigger OOMs, scaling out will not restore stability.

### 16.3. Securing the metrics pipeline

- Adapters must use valid TLS with Kubernetes API aggregation.
- Never embed queue/monitoring credentials in HPA YAML, chat, logs, or status messages.
- Enforce least-privilege ServiceAccounts/IAM and verify namespace/tenant isolation.
- Scope NetworkPolicies/firewalls so the adapter reaches only authorized sources, never wide-open egress.
- Sanitize metric labels to avoid leaking customer names, account IDs, or sensitive business data.
- Never set `insecureSkipTLSVerify` on APIServices to bypass certificate validation.
- Audit who is permitted to change HPA targets, metric selectors, and min/max bounds.

### 16.4. Rollout and rollback

1. Stand up the metric source in staging and verify values, timestamps, and selectors.
2. Check APIService and adapter health; test raw API queries.
3. Verify the target workload supports `/scale` and has node/quota headroom for `maxReplicas`.
4. Apply HPA with conservative min/max/behavior; never run unapproved production load tests.
5. Watch HPA Events, replicas, Pod readiness, latency/errors/queue age, and cost.
6. If scaling misbehaves, roll back in the **source of truth** (GitOps/Helm) via change control; avoid repeatedly running `kubectl scale` while HPA owns the target.
7. Verify post-rollback: stable replicas, healthy workloads, error-free HPA/adapter metrics, and recovered downstreams.

Do not delete a production HPA just to "scale manually" without an operational plan. While HPA manages `spec.replicas`, manual scales get reconciled back.

## 17. Conditional lab cleanup

If you ran Lab C, inspect resources in the namespace first:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  get deployments,hpa,pods,services
kubectl --context=kind-lab-k8s get namespace autoscaling-metrics-lab
```

**Only if** `autoscaling-metrics-lab` was created solely for this exercise, holds no one else's workloads/data, and you are authorized to delete it:

```bash
kubectl --context=kind-lab-k8s delete namespace autoscaling-metrics-lab
```

Deleting the namespace deletes **all namespaced resources** inside it. In a shared namespace, do not delete the namespace; delete only the lab Deployment and HPA after confirming ownership. Namespace cleanup does not delete APIServices, metrics adapters, KEDA, Prometheus, or external queues—none of which were created by this lesson.

If you only did Labs A/B (read-only), **there are no lab resources to clean up**. Never "clean up" pre-existing HPAs or adapter ServiceAccounts/Secrets.

## 18. Scenario exercises

### Exercise 1 — Is metrics-server enough?

`kubectl top pods` returns CPU/memory successfully, yet an HPA using `type: Pods` metric `http_requests_per_second` shows `<unknown>`. Explain why metrics-server is insufficient and which APIs/adapters/sources must be checked.

### Exercise 2 — Choose metric types

Given three signals: Deployment CPU utilization, per-Pod requests/s, and pending messages in an out-of-cluster queue. Choose `Resource`, `Pods`, or `External`, along with the appropriate target type and adapter.

### Exercise 3 — `Pods` `AverageValue` calculation

An HPA has 4 replicas, average metric is 75 requests/s/Pod, and target is 30. Compute `desiredReplicas` using the basic formula, then explain how `maxReplicas=8`, tolerance, and behavior could change the actual outcome.

### Exercise 4 — External `Value` vs. `AverageValue`

Queue depth is 150 and current replicas is 3. Compare recommended replicas when using `External.target.Value=100` versus `AverageValue=30`. Explain "total" targets versus "per-replica" targets.

### Exercise 5 — Service-bound `Object` metric

Service `checkout` has total QPS of 240; HPA targets the Deployment of the same name with `Object AverageValue=40`. What is the basic replica count? Why is `describedObject` not the same thing as `scaleTargetRef`?

### Exercise 6 — Wrong metric label selector

The external adapter exposes `queue_messages_ready{queue="orders"}`, yet HPA filters `queue=payments`. Predict the symptom and remediation. Why won't setting target to 0 fix a mismatched selector?

### Exercise 7 — Counter instead of rate

An adapter returns raw `http_requests_total` growing monotonically instead of requests/s. Why would replicas scale up erroneously? Propose a rate/window query and check units and rollout labels.

### Exercise 8 — Missing metric in a multi-metric HPA

HPA has CPU recommending scale-down from 6 to 4, while an external queue metric returns an error. Is HPA guaranteed to scale down? Why does conservative missing-metric logic matter?

### Exercise 9 — APIService Available, yet no data

`v1beta1.external.metrics.k8s.io` reports `Available=True`, yet raw API queries return empty series. List checks across source, mapping, selector, namespace/tenant, timestamps, and auth.

### Exercise 10 — HPA scales up, yet Pods stay Pending

HPA `desiredReplicas=8`, Deployment has 4 Ready Pods and 4 Pending Pods. Connect resource requests, taints/affinity, scheduler, node autoscaler, CSI/PVC, and quotas. Why won't raising `maxReplicas` to 20 fix this?

### Exercise 11 — KEDA-managed HPA

A cluster runs a KEDA `ScaledObject` generating an HPA for a worker. A developer creates an additional external-metric HPA targeting the same Deployment. Analyze the controller-conflict risk and propose ownership/source-of-truth rules.

### Exercise 12 — SLOs and queue age

Two queues both hold 100 messages. Queue A processes each message in 20ms; Queue B takes 30s per message. Should they share the same `AverageValue` target? How should you measure throughput, backlog age, partition caps, downstream capacity, and graceful shutdown?

### Exercise 13 — Designing an adapter contract

Draft a contract for `queue_messages_ready`: API group/version, metric name, labels, namespace scope, units, metric freshness, auth, failure policy, min/max replicas, SLOs, and owner. Propose negative tests for when the queue/metric is unavailable.

### Exercise 14 — Production runbook

An organization hits `FailedGetExternalMetric` after upgrading a metrics adapter. Write a runbook covering context, HPA spec/status/Events, APIService conditions, adapter Service/TLS/RBAC, metric source/selectors, rollout rollback, and latency/queue-age verification—without using `cluster-admin` or `insecureSkipTLSVerify` as shortcuts.

## 19. Key takeaways and references

- **Resource metrics** (CPU/memory) typically flow through `metrics.k8s.io` and metrics-server; **custom** through `custom.metrics.k8s.io`; **external** through `external.metrics.k8s.io`. Having the resource API does not prove the other two APIs work.
- **Custom metrics** bind to Kubernetes `Pods`/`Object` resources; **external metrics** need not bind to a cluster resource and commonly represent queues/backlogs/event sources.
- **An adapter/provider is mandatory whenever HPA needs metrics beyond resource metrics**; the adapter requires an API group/version, metric source, mappings, TLS/RBAC, and fresh data.
- **`Pods` typically uses `AverageValue`**, while `Object` and `External` support `Value` or `AverageValue`; understand units and total vs. per-replica semantics before setting targets.
- **Multiple metrics** result in choosing the largest scale recommendation, though a failing metric can prevent HPA from scaling down.
- **HPA changes replicas, not nodes**; the scheduler, node autoscaler, CSI/storage, and app readiness remain independent constraints.
- **Never treat `kubectl top`, `APIService Available`, or HPA `created` as proof of end-to-end autoscaling**. Inspect raw metrics, `currentMetrics`, HPA conditions, workload replicas, and SLOs.
- **Metric selectors filter metric series**, and must accurately isolate queues/tenants/workloads to avoid scaling on someone else's data.
- **KEDA** can provide event-driven scaling and external metrics, yet still requires valid data sources, credentials, and controller hygiene; never attach a competing HPA to a KEDA-managed target.
- **Safe operations:** cap min/max replicas, avoid unapproved load or cloud queues, never alter cluster-wide adapters/CRDs/RBAC in labs, and maintain monitoring and rollback plans.

### References

- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)
- [Kubernetes — HorizontalPodAutoscaler API v2](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/horizontal-pod-autoscaler-v2/)
- [Kubernetes — Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/)
- [Kubernetes — Aggregation Layer](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation/)
- [Kubernetes — APIService](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/api-service-v1/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Configure Default CPU Requests and Limits](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/cpu-default-namespace/)
- [Kubernetes — Pod Scheduling](https://kubernetes.io/docs/concepts/scheduling-eviction/)
- [Prometheus Adapter — Kubernetes Metrics APIs](https://github.com/kubernetes-sigs/prometheus-adapter)
- [KEDA — Concepts](https://keda.sh/docs/latest/concepts/)
