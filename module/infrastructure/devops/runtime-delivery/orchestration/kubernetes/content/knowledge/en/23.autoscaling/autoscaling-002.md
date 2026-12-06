# HorizontalPodAutoscaler and Conditions for a Scalable Workload

A sales service on Kubernetes receives a sharp increase in requests at the start of a campaign. The Deployment currently has two Pods, and each Pod is using about 90% CPU relative to its configured CPU **request**. The operations team wants Kubernetes to increase replicas automatically instead of manually running `kubectl scale`. The **HorizontalPodAutoscaler (HPA)** resource can monitor metrics and adjust the `scale` of a workload, but only when **there is a working metrics pipeline**, the application **can safely run multiple replicas**, and **the scheduler/cluster has the capacity to run additional Pods**.

HPA is a **horizontal scaling** mechanism: it increases or decreases the number of **replicas**, and does not automatically increase CPU or RAM for an already running container. HPA **does not guarantee** that an application designed for one Pod will become safe when running five Pods: session state, write locks, databases, queue processing order, slow startup, and open connections remain application architecture concerns.

This lesson belongs to the **Autoscaling** chapter of the Kubernetes module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. The overall goal of the module is to master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and to practice deploying, updating, monitoring, and troubleshooting workloads based on **desired state** and **safe operations**. In this lesson, we focus directly on **HorizontalPodAutoscaler and the conditions required for a workload to truly scale effectively**.

**After completing this lesson, you will be able to:**

- Distinguish HPA from Vertical Pod Autoscaler (VPA), node autoscalers, and scale-to-zero mechanisms.
- Explain how data from metrics-server/Resource Metrics API, custom metrics adapters, and external metrics adapters is used by HPA.
- Write an `autoscaling/v2` HPA for a Deployment and read `scaleTargetRef`, `minReplicas`, `maxReplicas`, `metrics`, and `behavior`.
- Calculate recommended replicas from the ratio of observed metric to target value, and understand the effects of tolerance, missing metrics, and unready Pods.
- Distinguish **CPU utilization relative to requests** from CPU limits and actual CPU usage.
- Identify the conditions for an application to scale: stateless or externalized state, idempotency, concurrency safety, proper readiness, graceful termination, and dependency capacity.
- Explain why HPA might recommend five replicas while the Deployment still has only two Pods Running.
- Design stabilization windows and scale-up/scale-down policies, and coordinate HPA with rollouts, PDBs, topology scheduling, cluster node autoscaling, and GitOps.
- Practice a lab in an isolated namespace: create a Deployment/Service and HPA, generate moderate load, observe replica counts, and clean up.
- Diagnose the `AbleToScale`, `ScalingActive`, and `ScalingLimited` conditions, `FailedGetResourceMetric` errors, and conflicts with other humans or automation controlling `replicas`.

> **Key takeaway:** **HPA can only decide the desired Pod count from metrics**. It does not create nodes, automatically fix resource requests, resolve database bottlenecks, replicate data/sessions, or guarantee that every new Pod is ready to receive traffic.

## 1. Where does HPA sit in Kubernetes?

~~~mermaid
flowchart LR
    LOAD["Traffic / queue / CPU demand"] --> APP["Pod workload"]
    APP --> METRICS["Resource metrics / custom / external metrics"]
    METRICS --> HPA["HPA controller in kube-controller-manager"]
    HPA --> SCALE["Scale subresource of Deployment/StatefulSet"]
    SCALE --> WORK["Workload controller creates/deletes Pods"]
    WORK --> SCHED["Scheduler finds suitable node"]
    SCHED --> READY["Pod starts, becomes Ready, joins Service endpoints"]
    READY -.->|"Metrics continue to be measured"| METRICS
~~~

HPA operates as a **desired-state control loop**:

1. Reads `spec.scaleTargetRef` to identify which workload/controller to adjust.
2. Reads the current replica count and corresponding metrics.
3. Compares actual metrics against targets and computes the recommended replica count.
4. Applies min/max bounds, tolerance, and scale-up/scale-down policies.
5. Writes the desired replica count through the workload's **`scale` subresource**.
6. The Deployment/StatefulSet controller creates or deletes Pods to converge toward the desired state.
7. Scheduler/kubelet/Service bring new Pods into service once scheduled and Ready.
8. HPA continues polling metrics periodically; it is not a one-time operation.

`Service` is not "scaled" by HPA; the Service remains a stable access point, while EndpointSlice changes as the number of Ready Pods changes. **HPA does not automatically guarantee even traffic distribution**; keep-alive, session affinity, topology policy, Gateway, and readiness state can skew traffic.

### 1.1. Four mechanisms that are often confused

| Mechanism | What changes? | Decision source | What it does not do automatically |
| --- | --- | --- | --- |
| **HPA** | Replica count of a workload supporting `scale` | CPU/memory/custom/external metrics and HPA policy | Increase node capacity or per-Pod resource requests |
| **VPA** | Recommends/updates requests/limits per configuration and VPA mechanism | Resource usage history/behavior | Guarantee an increase in replicas; often requires Pod update/recreate |
| **Node autoscaler** (Cluster Autoscaler or equivalent provisioner) | Number/types of nodes | Unschedulable Pods and node pool policies | Directly set HPA targets or increase application replicas |
| **Event-driven scaler** (e.g., KEDA, if installed) | Scales workloads based on events/metrics; may create/manage HPA | Queues, streams, external triggers | Replace concurrency, idempotency, and data consistency requirements |

HPA v2 uses **resource**, **container resource**, **pods**, **object**, and **external metrics** when supported by adapters/backends. These are different ways to **measure demand**, not types of storage or Pod architectures.

### 1.2. Which workloads can be a scale target?

HPA references a workload API object that exposes a **`scale` subresource**, most commonly:

- **Deployment:** suitable for many stateless HTTP/gRPC services and workers that can be safely replicated.
- **StatefulSet:** can be scaled via HPA from an API perspective, but each replica has identity/PVCs and data-safety requirements; evaluate carefully beforehand.
- **Custom resources supporting `scale`:** depends on whether the CRD/controller declares and implements the subresource properly.

HPA **is not the normal way to increase DaemonSet Pods**: a DaemonSet manages Pod count across eligible nodes. Jobs/CronJobs use `parallelism`/`completions` or spawn jobs from schedules/queues with their own semantics; do not treat HPA as the default solution for every controller type.

## 2. HPA autoscaling/v2: key fields

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-hpa
  namespace: hpa-conditions-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 1
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
~~~

| Field | Meaning | Common mistake |
| --- | --- | --- |
| `scaleTargetRef.apiVersion/kind/name` | Identifies the workload in the same namespace that has a scale subresource | Pointing to the wrong Deployment or a resource that does not support scaling |
| `minReplicas` | Lower bound HPA uses for replica count | Thinking HPA supports 0 replicas by default |
| `maxReplicas` | Upper bound HPA can request | Thinking every recommended Pod immediately has a node to run on |
| `metrics[]` | One or more metric sources and targets | Missing metrics adapter or non-existent metric |
| `type: Resource` | CPU/memory resource metric evaluated across Pods | Confusing CPU utilization with `limits.cpu` |
| `target.type: Utilization` | Percentage of consumption relative to **requests** | Omitting `resources.requests.cpu` and expecting CPU HPA to work |
| `behavior` | Stabilization and rate policies for scale-up/scale-down | Expecting HPA to react instantaneously without oscillation |

`minReplicas` and `maxReplicas` **bound HPA's decisions**, not node count or an availability guarantee. With `maxReplicas: 5`, HPA will not try to set `spec.replicas=12` even if metrics are much higher; however, five Pods can still remain Pending if the cluster lacks resources.

### 2.1. HPA is a separate resource from Deployment

A Deployment in the same namespace:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: hpa-conditions-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: registry.k8s.io/hpa-example
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 200m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
~~~

This is an **example image** used in HPA documentation; in real deployments, verify the image/registry and approval policies, and ideally pin digests via a release pipeline. The resource requests/limits in the example are for the lab, not a general production configuration. HPA writes `replicas` through the Scale API of `web`.

### 2.2. Use autoscaling/v2 instead of relying only on legacy fields

`autoscaling/v2` supports multiple metric sources and `behavior`. Older guides may use `autoscaling/v1` with `targetCPUUtilizationPercentage` directly under the HPA spec. When writing new manifests, prefer `autoscaling/v2` on clusters supporting that API version and declare clearly:

~~~yaml
metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 60
~~~

Do not place `targetCPUUtilizationPercentage` under `autoscaling/v2.spec` as if it were an equivalent field.

## 3. Metrics pipeline: from Pod measurements to HPA

### 3.1. Resource metrics and metrics-server

Common CPU/memory HPAs use the **Resource Metrics API** `metrics.k8s.io`. A component such as **metrics-server** collects metrics from kubelets and exposes the metrics API via the aggregation layer so the HPA controller can read them.

~~~mermaid
flowchart LR
    K["Kubelet / container resource stats"] --> MS["metrics-server"]
    MS --> API["metrics.k8s.io API"]
    API --> H["HPA controller"]
    C["Custom metrics adapter"] --> CA["custom.metrics.k8s.io"]
    E["External metrics adapter"] --> EA["external.metrics.k8s.io"]
    CA --> H
    EA --> H
~~~

**metrics-server is generally not a long-term monitoring system** and does not natively provide Prometheus application metrics. `kubectl top pods` also queries the Resource Metrics API; it is useful for quick observation, not a replacement for monitoring/tracing.

Read-only preflight:

~~~bash
kubectl get apiservices | grep metrics.k8s.io
kubectl top nodes
kubectl top pods -A
~~~

In PowerShell, replace `grep` with `Select-String`, or run `kubectl get --raw /apis/metrics.k8s.io/v1beta1/pods` if permitted. Some RBAC roles only allow viewing metrics within a namespace and cannot run `top pods -A`. `kubectl top` showing no data yet can also happen because a Pod was just created, the API has not converged, or metrics-server/certificates/networking failed.

### 3.2. Custom metrics and external metrics

**Custom metrics** can be requests/second per Pod or metrics attached to a Kubernetes object, served via **custom.metrics.k8s.io** by an adapter. **External metrics** such as queue length or event ingestion rate come from external systems via **external.metrics.k8s.io** or a corresponding operator.

| Metric source | Typical API | Example metric | Prerequisites |
| --- | --- | --- | --- |
| `Resource` | `metrics.k8s.io` | Pod CPU/memory | metrics-server/Resource Metrics API |
| `ContainerResource` | `metrics.k8s.io` | CPU/memory of a specific app container | HPA/cluster supports the type and container has valid requests |
| `Pods` | `custom.metrics.k8s.io` | HTTP requests/sec per Pod | Custom metrics adapter |
| `Object` | `custom.metrics.k8s.io` | Metric attached to a Service/Ingress or other object | Adapter and matching object selector/mapping |
| `External` | `external.metrics.k8s.io` | Queue backlog/stream lag | External adapter and access permissions to the metric source |

`kubectl top` showing CPU does not mean HPA can automatically read `http_requests_total` from Prometheus. Application metrics require an adapter/collector, API permissions, and matching mapping configuration.

### 3.3. What should you measure to truly reflect serving capacity?

CPU is a reasonable signal when workload throughput scales roughly linearly with CPU. However:

- An API mostly **waiting on a database/network** may have low CPU even while p95 latency is very high.
- A worker reading a **message queue** may have a growing backlog while CPU fluctuates with I/O.
- A cache or JVM may have high memory usage, which does not mean adding Pods will fix a leak or pressure.
- A stateful leader handles all writes while followers sit idle: low average CPU across Pods can hide a leader bottleneck.
- A Pod holding many HTTP/2 connections through a sticky load balancer: rising average CPU does not directly reflect the ability to redistribute existing sessions.

Therefore, metric selection must connect **request throughput, queue latency/lag, concurrency, p95/p99 latency, and the primary bottleneck**. Setting an HPA target before measuring single-Pod capacity easily leads to heavy scaling with no SLO improvement.

## 4. Replica recommendation formula

HPA is based on the ratio between the current metric value and the target value:

\[
\text{desiredReplicas}
=\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}
{\text{desiredMetricValue}}
\right\rceil
\]

This is the core formula for a valid metric, **before** adjustments for missing data, Pod readiness, tolerance, stabilization/rate policies, and min/max bounds. Do not compute this manually and expect `status.desiredReplicas` to match at the exact same second.

### 4.1. CPU example

Suppose a Deployment has 3 Pods and:

~~~text
Each Pod request.cpu = 200m
Actual average CPU = 150m per Pod
=> Average utilization = 150m / 200m = 75%

HPA target averageUtilization = 50%
Current replicas = 3
Raw desired = ceil(3 × 75 / 50) = ceil(4.5) = 5
~~~

HPA may recommend **5 Pods** after applying other rules. It does not add `CPU request` to existing Pods; it only asks the workload to increase its Pod count.

### 4.2. CPU utilization is based on request, not limit

~~~yaml
resources:
  requests:
    cpu: 200m
  limits:
    cpu: 500m
~~~

If the container uses **100 millicores (100m)**, utilization relative to request is:

~~~text
100m / 200m × 100% = 50%
~~~

It is **not** `100m/500m=20%` based on the limit. If the container uses 300m with a 200m request, utilization can reach **150%**; CPU usage exceeding request is not necessarily blocked as long as cluster scheduling/CPU limits/quotas allow it. `limits.cpu` affects CPU throttling, not the default denominator of utilization targets.

### 4.3. Requests are required for relevant containers

If the HPA metric is Pod resource CPU utilization, the relevant containers need appropriate `resources.requests.cpu`. For Pods/containers missing a CPU request, HPA may fail to compute CPU utilization and report a metric error. Sidecars added by an injector are a common place where this is missed.

An option on supported versions is the **ContainerResource metric** to target the CPU of a **specific application container** instead of aggregating at the Pod level. That does not automatically solve metrics pipeline issues or ensure sidecar capacity is properly sized.

### 4.4. Tolerance dampens small fluctuations

Suppose target=50% and current metric=52%:

~~~text
ratio = 52/50 = 1.04
~~~

With the commonly used controller tolerance of around **10%**, this 4% deviation may not trigger scaling. Clusters can have specific controller flags/features that adjust tolerance; do not hardcode an assumption of "10% on every cluster" into SLOs. Tolerance differs from stabilization window: tolerance ignores small deviations, while stabilization filters scale decisions over time.

### 4.5. Each metric produces its own recommendation

If an HPA has both a CPU target and a memory target:

~~~text
Current replicas: 3
CPU recommendation:    5
Memory recommendation: 4
HPA picks the highest recommendation: 5
~~~

HPA normally picks the **largest recommended replica count** among computable metrics, then applies limits/policies. It does not average `(5+4)/2`. If one metric errors and the remaining metrics only recommend **scaling down**, HPA may **skip downscaling** due to incomplete information; however, if another valid metric recommends scaling up, it may still scale up. This is intentional conservatism, not necessarily a bug.

## 5. Missing metrics, Pod readiness, and startup CPU

### 5.1. Metric freshness is not synchronized with Pod state

Metrics-server collects periodically; HPA runs its own reconcile loop, and newly started Pods take time to appear in the metrics pipeline. A `Ready=True` Pod does not guarantee a CPU sample already exists. Conversely, a sample just read may reflect workload state prior to a rollout/scaling event.

Do not deploy HPA expecting "CPU spikes at 10:00:00, and at exactly 10:00:01 a new Pod is created." The HPA controller has a configurable sync period (commonly defaulting to about **15 seconds**), metrics-server has a scrape cadence, and scheduling/boot/readiness take additional time.

### 5.2. Missing metrics are handled conservatively

To avoid over-scaling or scaling down prematurely, HPA adjusts calculations when some metrics are missing:

- When **scaling down**, Pods missing metrics may be assumed to have relatively high consumption to limit replica reductions.
- When **scaling up**, Pods missing metrics may be assumed to have low consumption to avoid overly aggressive scale-ups.
- For CPU, unready Pods or Pods that just became Ready may be treated specially during startup.

This is a high-level summary of algorithm behavior. `status.currentMetrics` and internal calculation values **do not necessarily expose these adjustment assumptions**. Read controller docs/flags if exact reasoning is required.

### 5.3. Readiness probes decide when a Pod joins serving

A Pod may be `Running` and consuming CPU to load caches/JIT/compilation without being able to serve requests yet. A readiness probe keeps the Service from sending traffic to the Pod before it is ready, and readiness status also plays a role in how HPA handles certain startup CPU metrics.

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
startupProbe:
  httpGet:
    path: /started
    port: http
  periodSeconds: 5
  failureThreshold: 24
~~~

This is an **illustrative snippet**; only use it when the app exposes these two endpoints and has a named port `http`. A startup probe only prevents liveness/readiness probes from acting too early during startup; **it does not by itself prove the app is ready to serve real data**. Readiness must verify necessary dependencies and reflect the ability to accept new requests.

### 5.4. CPU initialization period and initial readiness delay

The HPA controller has flags for CPU metrics during Pod startup, commonly `--horizontal-pod-autoscaler-cpu-initialization-period` (commonly defaulting to about **5 minutes**) and `--horizontal-pod-autoscaler-initial-readiness-delay` (commonly defaulting to about **30 seconds**). They help handle startup CPU spikes and unstable initial readiness.

They are **not** a rule that "all Pods wait 5 minutes before autoscaling," nor do they replace application readiness. Actual values depend on cluster administration; in managed Kubernetes you may not be able to modify these flags.

### 5.5. Pod Ready and endpoint availability differ from HPA desired replicas

~~~text
HPA desiredReplicas: 6
Deployment spec.replicas: 6
Deployment status.replicas: 4
Deployment readyReplicas: 2
Service Ready endpoints: 2
~~~

There can be delays in Pod creation/scheduling/image pull/CSI mount/readiness, or controllers may not have converged yet. **Users only benefit from added capacity when new Pods are Ready and traffic is routed to valid endpoints**. Therefore, monitor desired, current, ready, pending, and traffic/latency—not just `kubectl get hpa`.

## 6. Condition 1 — The workload can replicate without corrupting data

**HPA can increase the Pod count of any workload implementing the Scale API, but it cannot verify whether the application is scale-safe.** A workload scales well when adding replicas provides independent processing capacity without breaking business invariants.

### 6.1. Stateless or externalized state

An HTTP API storing sessions in Pod A's local RAM will fail when the next request lands on Pod B. Increasing replicas with HPA increases the chance of switching Pods if the load balancer is not sticky. Use a **shared session store**, properly verified stateless signed tokens, or controlled session replication.

~~~text
RISKY PATTERN
Client → Service → Pod A: creates session in RAM
Client → Service → Pod B: no session → 401 / session lost

SAFER SCALE-SAFE PATTERN
Client → Service → Pod A or Pod B
                 ↘ shared session store/database
~~~

`Service.spec.sessionAffinity: ClientIP` only provides source-IP routing affinity, which can be broken by NAT/proxies, Pod restarts, scale-downs, or controller reloads; **it does not replace durable session storage**.

### 6.2. Do not rely on the local filesystem for shared data

If a Pod writes reports to `/tmp` or `emptyDir` and assumes another Pod can read them, adding replicas will not synchronize that data. An RWO PVC can restrict mounting to a single node; an RWX PVC shared by multiple Pods **does not automatically make concurrent writes safe**.

Options depend on the workload:

- Shared data: a database, object storage, or shared state store with schemas, transactions, and backups.
- Per-replica data: StatefulSet/`volumeClaimTemplates`, a replication protocol, and consistent routing.
- Temporary files: ephemeral storage is fine when results are reproducible or do not need sharing.
- Multi-writer files: require proper locking, transactions, or append semantics—not merely mounting RWX.

### 6.3. Idempotency for workers and retries

Queue consumers often increase throughput when adding Pods, but a message can be reprocessed on Pod crash, ack timeout, or scale-down. Workers need:

1. **Idempotent processing** or idempotency keys so repeated operations do not duplicate writes.
2. Acknowledgement/commit only after side effects succeed.
3. Retry/backoff and a dead-letter queue for poison messages.
4. Safe partition/lease ownership handoff as replicas scale up/down.
5. Graceful SIGTERM handling to stop accepting new jobs and finish or release in-flight jobs.
6. Mechanisms to prevent invalid concurrent processing for data with ordering requirements.

For example, if an order is charged twice whenever a Job retries, adding Pods only makes incidents happen faster. **A shrinking queue backlog** does not mean data is correct if consumers lack idempotency.

### 6.4. Do not blindly replicate singletons and leaders

Applications running internal cron jobs, executing schema migrations, or holding in-memory leadership may execute the same action simultaneously when HPA adds Pods. Separate singleton schedulers from HTTP servers, use leader election with fencing/leases, locks, or Jobs/CronJobs with proper semantics; do not expect HPA to understand business logic.

A StatefulSet has ordinal ordering and distinct persistent identity/PVCs; it can still be autoscaled when **the protocol/application supports adding and removing members**. For example, database clusters typically require join/leave orchestration, quorum, and sharding/replication—not just `replicas++`.

### 6.5. A new replica must actually add capacity

Adding Pods only improves throughput if Pods work relatively independently and **dependencies are not already the bottleneck**.

~~~text
Client requests
       |
   2 → 8 API Pods
       |
  Database max_connections = 100
  Database CPU ≈ 100%
       |
  More API Pods → more connections, contention, and timeouts
~~~

HPA can "pour fuel on the fire" when every Pod is blocked on the database. Connection pooling, rate limiting, caching, queue backpressure, query tuning, and downstream capacity planning are required. Do not use CPU HPA to fix downstream saturation that is independent of frontend CPU.

## 7. Condition 2 — Pods have resource requests and reliable measurement

### 7.1. Resource requests feed both the Scheduler and HPA

~~~yaml
resources:
  requests:
    cpu: 200m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 128Mi
~~~

- **Scheduler** uses requests to find nodes with enough remaining allocatable capacity as declared.
- **HPA CPU utilization** compares CPU usage against `requests.cpu`.
- **HPA memory utilization** compares memory usage against `requests.memory` if you choose memory Utilization.
- **Limits** can trigger CPU throttling or OOM kills, but are not the target denominator.

If requests are too **low** relative to normal usage, HPA sees high utilization and may scale too aggressively; the scheduler may overpack Pods onto a node and cause resource contention. If requests are too **high**, the scheduler cannot place enough Pods, and utilization appears lower even when the application lacks practical throughput/capacity.

### 7.2. Correlate CPU metrics with request latency

Suppose a container has a 200m CPU request, 150m CPU usage, and 75% utilization. You could reduce CPU usage via caching or offloading I/O without changing request throughput; HPA would then reduce replicas if it only tracks CPU. Verify **metric ↔ SLO correlation** under realistic load.

CPU throttling from a low limit can cap observed CPU, preventing throughput from scaling as expected. Do not raise `limits.cpu` arbitrarily on a shared cluster without checking resource quotas, cost, and node capacity.

### 7.3. Be especially cautious with memory metrics

Memory can grow due to page cache, JVM heap preallocation, or apps retaining caches after load drops. HPA on memory utilization can **scale up without fixing a memory leak**, then scale down slowly or never scale down. Memory scaling fits when the metric reflects per-Pod sessions or in-memory work under a validated capacity model.

HPA **does not increase the memory of an existing Pod**. If a single process needs a larger heap, you need VPA or reconfigured requests/limits with a controlled rollout—not just more Pods.

### 7.4. Sidecars, init containers, and container resource metrics

Service meshes, telemetry agents, or security proxies can consume significant CPU inside a Pod. With Pod-level Resource CPU, HPA evaluates Pod-level metrics and relevant requests, so a sidecar can shift metrics even when app business load has not changed.

On versions supporting `ContainerResource`, you can measure a single container specifically:

~~~yaml
metrics:
  - type: ContainerResource
    containerResource:
      name: cpu
      container: app
      target:
        type: Utilization
        averageUtilization: 60
~~~

This snippet only illustrates the `autoscaling/v2` HPA fields; Pods must contain a container named `app` with a valid CPU request, and the cluster must support the metric type. Do not assume measuring only the `app` container removes the sidecar's CPU demand when planning **node capacity**.

### 7.5. The metrics pipeline is also a failure domain

An unavailable metrics-server, unreachable kubelet metrics, API aggregation errors, invalid TLS credentials, or slow adapter responses can prevent HPA from computing targets. HPA status/events must be monitored as part of application SLOs, especially when a system relies on autoscaling to handle peaks.

An old `lastScaleTime` alone does not prove HPA is broken: if metrics stay within tolerance or stabilization, not scaling is normal. Combine `currentMetrics`, conditions, and actual Deployment state.

## 8. Condition 3 — Readiness, graceful shutdown, and startup time

### 8.1. Scale-up is a multi-step pipeline, not instantaneous

~~~text
Metric rises
  → Metrics pipeline captures new sample
  → HPA controller reconciles
  → HPA updates Deployment scale
  → ReplicaSet creates new Pod
  → Scheduler finds node (may wait for node autoscaler)
  → Image pull, volume mount, init/startup
  → Readiness=True
  → EndpointSlice/Service/Gateway updates
  → New requests actually reach the new Pod
~~~

The **effective autoscaling response time** is the sum of these delays. For an app with a 90-second startup, HPA cannot prevent latency spikes in the first 5 seconds of a flash sale using a CPU target alone. Buffer capacity, pre-warming, scheduled scaling, or queue-based smoothing are needed where appropriate.

### 8.2. Proper readiness avoids scaling into errors

An app may be `Running` right after start while still loading a model or cache before it can serve. A readiness probe returning `200` too early causes the Service to send requests to an unready Pod; HPA adding more Pods increases the error rate.

Design principles:

- Use a startup probe for slow boot sequences.
- Readiness reflects ability to serve traffic, not merely that the process is alive.
- Keep liveness independent to avoid restart storms during temporary downstream failures.
- Handle SIGTERM gracefully to stop accepting new requests/jobs and drain in-flight work.
- Set `terminationGracePeriodSeconds` to accommodate request timeouts and message processing.

`Deployment.spec.minReadySeconds` helps determine when a Pod counts as **Available** for rollouts; it **does not by itself delay Service endpoint traffic** once a Pod becomes Ready. To withhold traffic, readiness must accurately signal readiness.

### 8.3. Scale-down is risky for open connections

HPA can reduce `spec.replicas`, and the Deployment controller picks Pods to terminate according to its semantics. HTTP keep-alive connections, WebSocket/gRPC streams, or active jobs can be dropped if the app does not shut down gracefully.

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: app
      image: example.invalid/app:placeholder
      # The app must handle SIGTERM/draining itself; this example line does not do that automatically.
~~~

**Do not apply snippets containing placeholder images.** Before downscaling in production, verify Pod termination hooks, idle/in-flight timeouts, Service endpoint propagation, load balancer draining, and worker ack/lease semantics.

### 8.4. PodDisruptionBudget does not block every kind of downscale

`PodDisruptionBudget` regulates certain voluntary evictions via the **Eviction API**, such as node drains. **A PDB is not a barrier guaranteeing that HPA or the Deployment controller cannot reduce replicas**, nor does it provide absolute protection during node crashes.

For availability, combine `minReplicas`, Deployment update strategy, PDBs for node maintenance, topology spread, application draining, and failover testing. Do not treat a PDB as a second `minReplicas` for HPA.

## 9. Condition 4 — The cluster has room for more Pods

### 9.1. HPA decides replicas; the Scheduler decides placement

Suppose HPA wants to scale from 3 to 8 Pods, but the cluster only has enough CPU left for one Pod. HPA may set desired=8 while multiple Pods sit `Pending`:

~~~text
HPA desiredReplicas: 8
Deployment spec.replicas: 8
Pods Ready: 4
Pods Pending: 4
Pod events: FailedScheduling / Insufficient cpu
~~~

This is not necessarily an HPA bug. The scheduler could not find nodes with compatible CPU/memory, taints/tolerations, node affinity, topology spread, or volume topology.

### 9.2. Node autoscaling depends on mechanisms and infrastructure

If Cluster Autoscaler or an equivalent node provisioner is present, Pending Pods due to missing capacity can trigger node pool expansion. However:

- The node group may have hit its max size or cloud quota.
- No instance type matches the Pod's requests/affinity.
- Taints/tolerations and topology policies prevent scheduling.
- New nodes boot slowly, or image/CSI/CNI daemons are not yet ready.
- Node pool scale-out may be blocked by cloud permissions or instance availability.

HPA **does not install** a node autoscaler. Even when one exists, factor in total time from metric change to Pod Ready and the cost of idle nodes.

### 9.3. ResourceQuota, LimitRange, and affinity constraints

A namespace may have a `ResourceQuota` limiting `pods`, `requests.cpu`, or `limits.cpu`; ReplicaSet can be rejected when creating new Pods even though HPA increased replicas. `LimitRange` can enforce default requests/limits or valid configurations.

~~~bash
kubectl -n <NAMESPACE> get resourcequotas,limitranges
kubectl -n <NAMESPACE> describe resourcequota
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Do not raise production quotas just to let HPA reach `maxReplicas`; evaluate budgets, tenant priorities, and cluster capacity first.

### 9.4. Topology spread and maxSurge during rollouts

A Deployment with `replicas=5` and `maxSurge=1` can have **six Pods** during a rollout even when HPA `maxReplicas=5`, because surge Pods are created by the Deployment strategy. HPA `maxReplicas` caps desired workload scale and **does not directly cap temporary rollout Pods**.

If the scheduler cannot place the surge Pod, the rollout stalls. Account for spare capacity covering both autoscaling and image updates, and monitor `readyReplicas` rather than only `desiredReplicas`.

## 10. HPA behavior: scaling fast without constant oscillation

An overly sensitive HPA can continuously add and remove replicas as CPU fluctuates, causing image pulls, dropped connections, cold caches, and extra cost. `spec.behavior` lets you bound change rates and stabilization per direction.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
        - type: Pods
          value: 1
          periodSeconds: 60
~~~

**Directional intent, not exact timing guarantees:**

- Scale-up has no stabilization delay in this example, but still depends on metrics/sync/tolerance/capacity.
- `scaleUp.selectPolicy: Max` selects whichever declared policy allows the larger change, suited for scaling out quickly within limits.
- `scaleDown.stabilizationWindowSeconds: 300` evaluates recommendations over roughly a five-minute window, avoiding sudden drops after short spikes.
- `scaleDown.selectPolicy: Min` selects the more conservative reduction among the configured policies.
- `periodSeconds` defines the rate-policy time window, **not an interval at which HPA is guaranteed to call the API every 60 seconds**.

### 10.1. What is a stabilization window?

Suppose CPU drops sharply from needing 8 Pods to needing only 2 Pods, but traffic might surge again one minute later. Without stabilization, HPA scales down quickly and then back up, causing **flapping**. Downscale stabilization retains higher recommendations from the preceding observation window according to controller rules.

Increasing the window reduces disruption risk but keeps idle Pods running longer, increasing cost. For spiky traffic, use load-test data and SLO costs to tune rather than applying a single static configuration to all services.

### 10.2. Do not confuse policies with min/max

`minReplicas` and `maxReplicas` are replica bounds; `behavior` limits the **rate** of change. If metrics recommend 30 Pods and `maxReplicas=10`, HPA will not scale to 30 even if the `scaleUp` policy allows rapid increases.

### 10.3. Defaults and versions

Default HPA scaleUp/scaleDown behaviors may be set by the Kubernetes controller when `behavior` is omitted. For example, default downscale stabilization is commonly around **300 seconds**. When designing SLOs and upgrading clusters, check documentation for your actual Kubernetes version and `kube-controller-manager` rather than relying on defaults remembered from an older release.

## 11. Coordinating HPA with GitOps, kubectl scale, and VPA

### 11.1. Avoid two controllers writing `spec.replicas`

HPA updates workload `replicas` through the `scale` API. If GitOps or a script repeatedly re-applies a Deployment manifest with `spec.replicas: 2` while HPA is driving `2→6`, the two sides can **fight over desired state**:

~~~text
GitOps applies replicas=2
       ↓
HPA scales replicas=6
       ↓
GitOps reconciles back to replicas=2
       ↓
HPA scales up again...
~~~

Where HPA owns replica count, configure GitOps **not to continuously force `replicas`** unintentionally, using the field ownership or ignore-differences mechanism appropriate to your tool. Do not delete HPA just because a manual `kubectl scale` "did not stick."

### 11.2. `kubectl scale` is a temporary change while HPA is active

~~~bash
kubectl -n <NAMESPACE> scale deployment/<NAME> --replicas=5
~~~

If HPA still manages the Deployment, it can overwrite that value on the next reconcile. For a lasting capacity policy change, update HPA's min/max/metric/behavior through your change process; do not rely on a manual scale without clear ownership.

### 11.3. HPA and VPA need a unified strategy

VPA can adjust `requests.cpu`/memory requests while HPA CPU utilization uses **requests as its denominator**. If both controllers use CPU/memory for separate decisions, they can create unpredictable interactions. One common pattern is HPA on **custom/external metrics** (such as RPS/queue) while VPA manages resource requests under controlled policies; still, verify version compatibility and rollout behavior.

Do not assume VPA is present just because HPA works; VPA is usually a separate add-on. If an app runtime has fixed memory limits, VPA updating requests without compatible limits may not prevent OOMs.

### 11.4. KEDA and operators managing HPA

With event-driven autoscaling operators like KEDA, the operator may **create and own the HPA**. If you edit that HPA manually or create another HPA targeting the same Deployment, controller ownership conflicts easily occur. Modify the **operator's source configuration** through your workflow rather than fighting over an auto-generated HPA.

### 11.5. Scale-to-zero is not the default for CPU HPA

Traditional HPA usually uses `minReplicas ≥ 1` when using CPU/memory resource metrics. HPA has no universal built-in mechanism to wake an app from 0 replicas based solely on CPU of **non-existent** Pods. Some features/extensions support `min=0` with external/object metrics under specific conditions, but this should not be treated as guaranteed for every HPA on every cluster.

When scale-to-zero is truly needed, evaluate event-driven autoscalers/queue activation, HTTP proxy activation, startup latency, and cold-start tolerance. The system needs a **demand signal independent of Pods scaled to 0**.

## 12. Custom/External metrics: scaling on actual work to process

### 12.1. When is CPU not a good signal?

A queue worker may use little CPU while waiting on a database. If backlog grows from 100 to 10,000 messages, a CPU-target HPA may not scale because average CPU stays low. **Queue depth, consumer lag, or tasks each Pod can process within an SLO window** may be more appropriate.

Example targeting 20 messages per Pod:

~~~text
Current backlog: 180 messages
Target: 20 messages / Pod
Approximate Pods needed: ceil(180 / 20) = 9
~~~

That is a rough capacity model; reality includes arrival rate, per-worker processing rate, retry rate, concurrency, partition count, and downstream limits. A message taking 100 ms differs from one taking two hours; **queue depth alone is insufficient** for SLO design if processing time varies widely.

### 12.2. External metric example

~~~yaml
# HPA autoscaling/v2 spec snippet; apply only if an adapter serves this exact metric name.
metrics:
  - type: External
    external:
      metric:
        name: example_queue_depth
        selector:
          matchLabels:
            queue: orders
      target:
        type: AverageValue
        averageValue: "20"
~~~

**Do not apply this example on a cluster without an adapter**, as `example_queue_depth` is an illustrative name, not a built-in metric. `AverageValue` divides the total metric value across Pods when computing recommendations; `Value` has different semantics. Know the metric's scope, adapter read permissions, and data freshness.

### 12.3. Delayed metrics can cause out-of-phase scaling

Custom/external metrics can lag due to exporter scrapes, aggregation windows, adapter caches, or backend metric services. If HPA uses data from three minutes ago while traffic spikes for a few seconds, scaling often misses the spike. Conversely, right after a backlog drains, stale metrics may keep replicas high too long. Measure data freshness and add early-warning or scheduled capacity for predictable peaks.

### 12.4. Do not run unbounded traffic generators in production

Load tests must have **ramp-up, bounded request rate/duration, rollback, and downstream monitoring**. HPA can scale up many Pods, increasing DB connections, egress cost, or cloud node counts. Never hit production/Internet endpoints just to "watch HPA work," and never embed real credentials in load scripts.

## 13. Lab: from a Deployment to an HPA with CPU metrics

This lab uses an isolated namespace **`hpa-conditions-lab`**: one web Deployment using a Kubernetes demo image, one ClusterIP Service, one HPA capped at **1–4 Pods**, and one load-generator Pod with a **bounded runtime**. Do not expose NodePort/LoadBalancer, do not modify control-plane flags, and do not install metrics-server/cluster autoscalers on behalf of the platform.

**Safety requirements:** run only on an authorized test cluster with enough CPU/Pod quota for up to four web Pods plus the load generator. Even though HPA is capped at four replicas, an active node autoscaler could still add nodes and incur cost; check budget/capacity first. Never run load-generating workloads in production namespaces.

### 13.1. Preflight: context, metrics API, and permissions

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get --raw /apis/metrics.k8s.io/v1beta1/nodes
kubectl top nodes
~~~

Expected result: the cluster serves `metrics.k8s.io`, has Ready nodes, and has available resources. If you receive:

~~~text
error: Metrics API not available
~~~

or `kubectl top` returns no data after waiting for convergence, **do not apply HPA expecting CPU-metric scaling to work**. Check with the platform owner about metrics-server/aggregation API and access permissions; do not install add-ons with cluster-admin on a shared cluster.

Some clusters restrict node metrics via RBAC even when namespace-scoped Pod metrics work; in that case, use `kubectl top pods -n <NAMESPACE>` after creating Pods and ask the owner to verify the pipeline.

### 13.2. Create an isolated namespace

~~~bash
kubectl create namespace hpa-conditions-lab
kubectl -n hpa-conditions-lab get resourcequotas,limitranges
~~~

If the namespace already exists or contains someone else's resources, **do not delete or overwrite them**. Pick an authorized test namespace per organizational policy and update the namespace in the sample manifests.

### 13.3. Create the Deployment and Service

Save `web-workload.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: hpa-conditions-lab
  labels:
    app: web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.k8s.io/hpa-example
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          resources:
            requests:
              cpu: 200m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          terminationMessagePolicy: FallbackToLogsOnError
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: hpa-conditions-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

This is a demo image for learning, not a production app or supply-chain-vetted image. If the registry is blocked, request an approved mirror image **that performs CPU work per request** before concluding HPA is broken.

~~~bash
kubectl apply -f web-workload.yaml
kubectl -n hpa-conditions-lab rollout status deployment/web --timeout=180s
kubectl -n hpa-conditions-lab get deployment,service,pods -o wide
kubectl -n hpa-conditions-lab top pods
~~~

If `kubectl top pods` has no metrics immediately after Pod Ready, wait a few metrics collection cycles. Check Events and the metrics API before deploying the generator; a successful image pull does not guarantee the metrics pipeline is ready.

### 13.4. Apply the autoscaling/v2 HPA

Save `web-hpa.yaml`:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-hpa
  namespace: hpa-conditions-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 1
  maxReplicas: 4
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 120
~~~

In this example, `maxReplicas: 4` caps the replica count HPA recommends; `scaleUp` caps the increase rate per window, and `scaleDown` retains higher recommendations for roughly 120 seconds for easier observation. These are **lab settings**, not default production values.

~~~bash
kubectl apply -f web-hpa.yaml
kubectl -n hpa-conditions-lab get hpa
kubectl -n hpa-conditions-lab describe hpa web-hpa
kubectl -n hpa-conditions-lab get hpa web-hpa -o yaml
~~~

Before metrics arrive, `TARGETS` may show `<unknown>/50%`. That does not mean the HPA YAML is wrong; check `conditions`/Events to see whether it is waiting for samples, missing CPU requests, or facing an unavailable metrics API.

### 13.5. Time-bounded load generator

Save `loadgen.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: loadgen
  namespace: hpa-conditions-lab
  labels:
    app: loadgen
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: loadgen
      image: docker.io/library/busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Sending HTTP requests to Service web; stopping after 180 seconds."
          timeout 180 sh -c '
            while :; do
              wget -T 3 -qO- http://web:80/ >/dev/null || true
              sleep 0.1
            done
          '
          echo "Load generator finished."
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

**Load limits:** a single Pod sending sequential requests with a 0.1-second sleep between requests, terminated by `timeout 180` and `restartPolicy: Never`. Still, total request rate depends on network latency/response time; very small environments may still experience noticeable load. On strictly constrained clusters, lower the duration/rate and obtain owner approval first.

~~~bash
kubectl apply -f loadgen.yaml
kubectl -n hpa-conditions-lab get pod loadgen -o wide
kubectl -n hpa-conditions-lab logs pod/loadgen
~~~

The Pod should transition to `Succeeded` after the timeout. With `restartPolicy: Never`, it will not restart indefinitely. If image/PodSecurity/NetworkPolicy blocks the Pod, check Events; **do not relax NetworkPolicies or escalate cluster privileges** just to generate load.

### 13.6. Observe HPA, Deployment, and Pods under load

In another terminal (or run repeatedly):

~~~bash
kubectl -n hpa-conditions-lab get hpa web-hpa -w
~~~

Observe in a separate terminal:

~~~bash
kubectl -n hpa-conditions-lab get deployment web -o wide
kubectl -n hpa-conditions-lab get pods -o wide
kubectl -n hpa-conditions-lab top pods
kubectl -n hpa-conditions-lab describe hpa web-hpa
kubectl -n hpa-conditions-lab get endpointslices \
  -l kubernetes.io/service-name=web -o wide
~~~

**Conditional expectation:** if the load drives CPU utilization above the threshold and the metrics pipeline is healthy, HPA may recommend scaling up to four replicas according to the rate policy. However, **scaling all the way to four is not guaranteed**: hardware, request latency, load generator speed, throttling, metric freshness, and behavior may keep CPU from staying above target long enough.

Watch simultaneously:

~~~text
HPA:          TARGETS, MINPODS, MAXPODS, REPLICAS
Deployment:   spec.replicas, status.replicas, readyReplicas
Pods:         Running / Pending / ContainerCreating, Ready condition
Endpoints:    How many Ready backends the Service has
Metrics:      Current CPU usage/requests per Pod
~~~

If HPA increases replicas but Pods stay Pending, investigate scheduling/quotas. If HPA scales up and Pods are Ready but throughput does not improve, check the load generator, metric-to-request correlation, and load balancing/backends.

### 13.7. When the generator stops, HPA may scale down slowly

~~~bash
kubectl -n hpa-conditions-lab get pod loadgen -o wide
kubectl -n hpa-conditions-lab logs pod/loadgen --tail=20
kubectl -n hpa-conditions-lab describe hpa web-hpa
kubectl -n hpa-conditions-lab get deployment web -o wide
~~~

Once load stops, CPU drops, but HPA **does not necessarily downscale immediately** due to metrics collection delay, tolerance, and `scaleDown.stabilizationWindowSeconds: 120`. Observe for an appropriate period; do not manually delete app Pods just because the replica count has not dropped after a few seconds.

If the generator has not finished and needs to be stopped early:

~~~bash
kubectl -n hpa-conditions-lab delete pod loadgen --ignore-not-found=true
~~~

### 13.8. Cleanup and avoiding leftover CPU-burning workloads

Before cleanup, verify the namespace name and ensure no important data is present:

~~~bash
kubectl -n hpa-conditions-lab get pods,deployments,services,hpa
kubectl -n hpa-conditions-lab delete pod loadgen --ignore-not-found=true
~~~

If you want to keep the Deployment for further study while stopping autoscaling, delete the lab HPA and set replicas per your workflow:

~~~bash
# Only in the lab namespace, when stopping HPA while keeping the Deployment:
kubectl -n hpa-conditions-lab delete hpa web-hpa
kubectl -n hpa-conditions-lab scale deployment/web --replicas=1
~~~

To clean up the lab completely, only if **you created the namespace yourself and it contains no one else's resources**:

~~~bash
kubectl delete namespace hpa-conditions-lab
~~~

Deleting the namespace deletes all namespaced resources inside it; never run this on a shared namespace. The HPA demo creates no PVCs or LoadBalancers, though if a node autoscaler added nodes under load, node reclamation and cloud costs depend on cluster policies; monitor the provider with appropriate permissions.

## 14. Reading HPA status and conditions properly

### 14.1. Observation commands before making changes

~~~bash
kubectl -n <NAMESPACE> get hpa
kubectl -n <NAMESPACE> describe hpa <HPA_NAME>
kubectl -n <NAMESPACE> get hpa <HPA_NAME> -o yaml
kubectl -n <NAMESPACE> get deployment <TARGET_NAME> -o yaml
kubectl -n <NAMESPACE> get pods -o wide --show-labels
kubectl -n <NAMESPACE> top pods
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Read HPA spec and status separately:

| Field | Interpretation |
| --- | --- |
| `spec.scaleTargetRef` | Workload targeted by HPA |
| `spec.minReplicas/maxReplicas` | Control bounds |
| `spec.metrics` | Metric sources and targets |
| `spec.behavior` | Stabilization/rate policies |
| `status.currentReplicas` | Current replicas observed by HPA |
| `status.desiredReplicas` | HPA target after the latest calculation |
| `status.currentMetrics` | Metrics reported by controller; not necessarily equal to internal adjusted values |
| `status.lastScaleTime` | Last recorded scale change, not the reconcile interval |
| `status.conditions[]` | `AbleToScale`, `ScalingActive`, `ScalingLimited` and `reason`/`message` |

### 14.2. AbleToScale

`AbleToScale` describes whether HPA can access, read/write the scale subresource, and perform scaling decisions per controller logic. `False` and corresponding reasons can appear when the scale target is missing, controller API permissions fail, or scaling conditions are not met. `True` does not guarantee nodes exist for new Pods.

### 14.3. ScalingActive

`ScalingActive` indicates whether HPA can compute metrics/desired replicas for the target. `False` usually points to an unready metrics pipeline/configuration—such as `FailedGetResourceMetric`, adapter errors, or missing CPU requests. Check the **message** for the specific cause.

### 14.4. ScalingLimited

`ScalingLimited=True` usually indicates the recommendation is constrained by min/max bounds or policy normalization—e.g., CPU is very high but `maxReplicas=4`. This can be valid guardrail behavior rather than a controller error. Measure SLOs and capacity to decide whether to raise `maxReplicas`, fix a bottleneck, or provision buffer capacity.

### 14.5. Conditions may lag behind the latest state

Kubernetes controllers reconcile asynchronously. Right after applying an HPA, updating a Deployment image, or changing a metrics adapter, `status` and Events may not be updated yet. Observe over time rather than concluding from one snapshot, while setting clear timeouts/alerts when HPA fails to converge.

## 15. Troubleshooting along the metric → HPA → Pods path

### 15.1. Symptom matrix

| Symptom | Possible cause | Check |
| --- | --- | --- |
| `kubectl top` reports Metrics API unavailable | metrics-server/aggregation/kubelet metrics failure, RBAC | APIService, metrics-server owner, kubelet/network/TLS |
| HPA shows `<unknown>/50%` | No metric samples yet, missing CPU requests, adapter error | `describe hpa`, `top pods`, PodSpec |
| `FailedGetResourceMetric` | Missing CPU/memory metrics or insufficient requests | Container/sidecar requests, Resource Metrics API |
| `FailedComputeMetricsReplicas` | HPA cannot compute required metric | HPA conditions/reasons, adapter responses |
| HPA `AbleToScale=False` | Wrong scale target, permissions, or missing scale subresource | `scaleTargetRef`, target existence, API controller logs |
| HPA `ScalingActive=False` | No valid metric or metric source error | HPA status/`currentMetrics`, metrics API |
| HPA `ScalingLimited=True` | Hitting `minReplicas`/`maxReplicas` or rate policies | HPA spec and `behavior` |
| High CPU but HPA does not scale up | Tolerance, startup CPU, missing samples, `maxReplicas`, wrong target | Requests vs usage, conditions, readiness, limits |
| Low CPU but HPA does not scale down immediately | Downscale stabilization, missing metrics, `minReplicas` | `behavior.scaleDown`, targets, events |
| HPA wants 8 Pods but only 3 are Ready | Pod Pending, image pull/CSI, quotas, startup/readiness | Deployment status, Pod events, scheduler |
| Pod Pending with `Insufficient cpu` | Insufficient node capacity relative to requests | Node allocatable, HPA desired, node autoscaler |
| Pod creation blocked by quota | `ResourceQuota`/`LimitRange` or admission policy | ReplicaSet events, quota usage |
| Fast scaling yet p95 remains bad | DB/queue/lock/network bottleneck or non-scale-safe app | Downstream saturation, tracing, per-Pod throughput |
| HPA oscillates 2↔5 | Noisy metric, misconfigured target/requests, poor behavior tuning | Metric history, tolerance, stabilization |
| Uneven traffic after scaling | Keep-alive, `sessionAffinity`, sticky ingress/Gateway, topology | Per-Pod connections/requests, EndpointSlice |
| HPA increases replicas during rollout and Pods go Pending | `maxSurge`/capacity/scheduling constraints | Deployment strategy, Pod events, cluster resources |
| GitOps and HPA keep changing replicas | Both writing `spec.replicas` | Deployment managed fields, GitOps diff/ignore |
| HPA reverts after `kubectl scale` | HPA owns desired replicas | HPA targets and events |
| CPU utilization too high despite low usage | `requests.cpu` set too small | `kubectl top` vs PodSpec requests |
| CPU usage hits limit and throttles | CPU limits/quotas cap throughput | Cgroup metrics, throttling counters, app latency |
| Sidecar metrics dominate | Pod-level HPA Resource metric instead of app-specific | Per-container requests/usage, `ContainerResource` metric |
| Queue-based HPA does not work | External metrics adapter lacks metric/credentials | External Metrics API, adapter/queue permissions |
| HPA scales up but Jobs duplicate work | Non-idempotent worker or faulty lease/ack | Application logs, queue semantics, transactions |

### 15.2. Layer-by-layer isolation workflow

~~~text
1. Does the metric exist, update, and use the right units?
  ↓
2. Are HPA target, metric type, and scaleTargetRef correct?
  ↓
3. Do all relevant containers have proper CPU requests?
  ↓
4. What is HPA status: ScalingActive / AbleToScale / ScalingLimited?
  ↓
5. Has HPA desired replicas changed?
  ↓
6. Has the workload controller created the full number of Pods?
  ↓
7. Do scheduler / quotas / affinity / node autoscaler allow Pods to run?
  ↓
8. Have Pod startup/readiness and Service endpoints updated?
  ↓
9. Is traffic reaching the new Pods? Did throughput/latency improve?
  ↓
10. Are downstream / storage / sessions / idempotency imposing limits?
~~~

If failure occurs at steps 1–4, focus on metrics/HPA. If HPA changed desired replicas but Pods are Pending, focus on scheduling/capacity. If Pods are all Ready yet throughput does not improve, focus on **the application and dependencies** rather than repeatedly tweaking the CPU target by gut feel.

### 15.3. Debug from requests rather than limits

~~~bash
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT> \
  -o jsonpath='{.spec.template.spec.containers[*].name}{"\n"}{.spec.template.spec.containers[*].resources.requests.cpu}{"\n"}'
kubectl -n <NAMESPACE> top pods
kubectl -n <NAMESPACE> describe hpa <HPA_NAME>
~~~

The JSONPath above prints values in container list order, useful for a quick look but not always clearly aligned per container. For multi-container Pods, inspect `kubectl get deployment -o yaml` to match container names, requests, and sidecar injections. Never assume having `limits.cpu` means a valid CPU request exists for HPA.

### 15.4. Do not delete metrics-server/controllers to reset

If HPA reports metric errors, **do not restart `kube-controller-manager`, delete APIServices, or edit `kube-system`** on a shared cluster. Read events, consult the platform owner about metrics-server/adapters, and verify kubelet/TLS/network errors following approved runbooks.

## 16. Case study 1 — HPA scales up replicas, yet latency stays poor

**Context:** a checkout service has two Pods, CPU utilization is around 90% of requests, HPA target is 60%, `maxReplicas=10`. During peak hours, HPA scales to eight Pods and all become Ready; however, p95 latency degrades from 200 ms to 3 seconds.

Observations:

~~~text
HPA ScalingActive=True
HPA desiredReplicas=8
Deployment readyReplicas=8
Service Ready endpoints=8
CPU utilization dropped from 90% to 45%

Database:
  CPU near 100%
  Connection pool frequently full
  Query latency rising, lock wait time rising

HTTP:
  5xx/timeouts continue increasing even after HPA scaled
~~~

### Analysis

HPA did its job: it increased API Pods and reduced average CPU load per Pod. However, **end-to-end serving capacity is bottlenecked by the database**. Adding API Pods can even increase connection attempts and worsen DB congestion.

Appropriate remediation:

1. Use tracing and DB metrics to locate the true bottleneck rather than looking only at HPA CPU.
2. Cap total connection pools, add backpressure/rate limiting, and optimize locking queries.
3. Consider caching, async queues, and read replicas if workload and data consistency permit.
4. Choose HPA metrics aligned with tier capacity: concurrency/RPS or queue backlog with guardrails, rather than assuming "more CPU Pods is always better."
5. Set `maxReplicas` based on downstream capacity; alert when `ScalingLimited=True` coincides with degraded SLOs.

**Case takeaway:** HPA succeeding does not mean business/SLO goals are met. Scale safety must be measured **across the entire system**.

## 17. Case study 2 — Queue worker scales up and duplicates orders

**Context:** a worker reads messages from a queue. Initially with one Pod, every message is processed sequentially. Engineers add an HPA using external metric `queue_depth` and scale to ten Pods when the backlog rises.

Once, worker A records a payment but crashes before ACKing. The queue redelivers the message to worker B, and the application charges the payment a second time.

### Analysis

HPA did not create duplicate messages; **at-least-once delivery combined with non-idempotent side effects** caused the bug. Scaling to many consumers increases concurrency and exposes race conditions.

Safeguards:

- Use an idempotency key per order/payment ID in a data store supporting uniqueness/transactions.
- Design ACK-after-commit, retries with backoff, and a DLQ for failing messages.
- For data requiring ordering, consider partition keys, consumer groups, and leases/fencing.
- Graceful SIGTERM: stop pulling new messages, finish/ACK or release leases before deadline.
- Scale using backlog + processing lag + **actual single-worker throughput**, not queue depth alone.

**Case takeaway:** before enabling HPA, worker applications must be designed to run multiple instances safely without breaking business correctness.

## 18. Case study 3 — Low CPU metric while Pods lack serving readiness

**Context:** each API Pod takes 70 seconds to load a model and warm caches. HPA raises `spec.replicas` from 2 to 6, but during the first 70 seconds only two Pods are Ready. Users experience 503s and latency spikes.

~~~text
0s:   Traffic increases, 2 Pods Ready
20s:  HPA wants 6 replicas
30s:  Scheduler creates 4 new Pods, starting up
60s:  4 new Pods still Ready=False
95s:  New Pods Ready=True, Service endpoints increase
~~~

**Misconception:** seeing `HPA desiredReplicas=6` and assuming six Pods were serving from the 20-second mark.

Remediation:

1. Measure time from HPA metric trigger to Pod Ready, not just HPA updating Scale.
2. Speed up startup: smaller images, deliberate cache/model preloading, fewer slow init steps.
3. Properly separate startup/liveness/readiness probes so unready Pods do not enter endpoints.
4. Maintain sufficient `minReplicas`/buffer capacity for short peaks, or scheduled pre-scaling for planned campaigns.
5. Add rate limiting/queuing to prevent request avalanches while capacity is still spinning up.
6. Alert when the gap **desiredReplicas – readyReplicas** persists beyond a threshold.

**Case takeaway:** a workload can have "HPA working" yet **fail to scale usable capacity fast enough**. Pod lifecycle optimization and peak forecasting are part of autoscaling design.

## 19. Production HPA design runbook

### Step 1 — Confirm the application is scale-safe

Evaluate session storage, persistent state, file I/O, locks, singleton jobs, idempotency, distributed transactions, schema compatibility, and graceful shutdown. For StatefulSets or stateful workers, have a join/leave/quorum or consumer-ownership runbook before scaling replicas.

### Step 2 — Measure capacity and select metrics

Load test a single Pod under representative traffic: RPS, concurrency, CPU/memory, p95/p99 latency, error rate, DB/queue capacity, and I/O bottlenecks. Choose the metric closest to processing capacity: CPU for CPU-bound apps, queue lag/backlog for workers, custom metrics when the app exposes a better load signal.

### Step 3 — Verify Resource Metrics API/adapters

Measure coverage/freshness, API permissions, and missing-metric behavior. For custom/external metrics, verify adapter metric names, selectors, units, and aggregation windows. Do not wait until a production peak to discover the Metrics API is unavailable.

### Step 4 — Choose appropriate requests/limits

Set CPU/memory requests from actual usage and scheduling capacity. Ensure all relevant containers have requests. Check LimitRanges, quotas, CPU throttling, memory OOMs, and sidecar resource overhead.

### Step 5 — Set min/max and buffer capacity

`minReplicas` should cover availability and short spikes during startup delay; `maxReplicas` must account for node pool capacity, downstream limits, and cloud cost. Build a table of "replicas × resource request per Pod" to understand how much capacity the cluster/node autoscaler will need.

### Step 6 — Design stabilization and rate policies

Balance cost against response smoothness. Fast scale-up only helps if dependencies and node capacity keep up. Fast scale-down can sever WebSockets/long-running jobs; measure drain times and increase `scaleDown` stabilization where needed.

### Step 7 — Coordinate controller ownership

Only one primary source should control `replicas` (HPA or an operator generating HPA). Configure GitOps/Helm/ArgoCD/Flux so they do not continually overwrite this field. With VPA, align metrics and resource ownership to avoid unstable feedback loops.

### Step 8 — Rehearse rollouts, node pressure, and metric failures

Test delayed Metrics APIs, failing readiness probes, slow image pulls, maxed-out node pools, quota ceilings, sudden queue backlogs, and saturated backend databases. Verify discrepancies between HPA desired vs Deployment ready and practice application rollbacks.

### Step 9 — Measure SLOs after adding replicas

Track per-Pod request rate, latency, error rate, traffic skew, session loss, startup delay, HPA conditions, node provisioning latency, and downstream saturation. HPA serves no purpose if `readyReplicas` rises while SLOs remain degraded.

### Step 10 — Maintain a rollback and stop-the-bleeding plan

When scaling causes an incident, have an owned runbook to lower/cap `maxReplicas`, throttle ingress, pause event sources, roll back images, protect DBs, and preserve serving capacity. **Do not rely on `kubectl scale` long-term while HPA writes scale**; update the HPA/operator/GitOps source via change process. Do not blindly disable automation in production without understanding traffic consequences.

### 19.1. Dashboard signals to track

| Category | Metric/signal | Question answered |
| --- | --- | --- |
| Autoscaler | current/desired replicas, min/max | Is HPA requesting scale-up or scale-down? |
| Autoscaler | `AbleToScale`/`ScalingActive`/`ScalingLimited` conditions | Are metrics and the Scale API working, and what limits apply? |
| Workload | spec/status replicas, ready/available replicas | How many Pods are actually serving? |
| Workload | Pending/ContainerCreating/NotReady count | Where is usable capacity blocked? |
| Metrics | CPU usage/requests per container, metric freshness | Is the HPA target reliable? |
| Traffic | RPS, concurrency, p95/p99 latency, 4xx/5xx, retries | Is scaling improving user experience? |
| Dependencies | DB saturation/connections, queue age, cache misses | Is the bottleneck outside Pod replicas? |
| Scheduling | `FailedScheduling`, quotas, node/pool capacity | Do new Pods have room to run? |
| Lifecycle | startup-to-Ready, termination/drain duration | Does scaling react fast enough and downscale safely? |
| Distribution | requests/connections per Pod, endpoint count | Is load balanced reasonably? |
| Cost | Pod CPU/memory requests, node hours, overprovisioning | Is the scaling configuration cost-effective? |

## 20. Self-check questions

**1. Does HPA automatically change a Pod's CPU limit when CPU increases?**  
No. HPA changes the **replica count** of a workload supporting the Scale API. VPA/resource configuration handles requests/limits via a separate mechanism.

**2. Which Resource Metrics API does HPA need for standard CPU scaling?**  
`metrics.k8s.io`, commonly served by metrics-server; `kubectl top` uses this API as well.

**3. CPU utilization is 75% and target is 50% with three replicas; what is the raw desired count?**  
`ceil(3×75/50)=5` before tolerance, missing metrics, rate/stabilization, and min/max.

**4. CPU usage is 100m, request is 200m, limit is 500m. What is the HPA utilization?**  
`100m/200m=50%`, not 20%.

**5. Why can missing `requests.cpu` on a sidecar cause CPU HPA errors?**  
Because there is insufficient information to compute aggregated utilization relative to requests across the relevant containers.

**6. Having metrics-server installed means HPA can immediately use HTTP requests/sec, right?**  
No. HTTP metrics usually require a custom metrics adapter/collector; metrics-server provides CPU/memory resource metrics.

**7. HPA has multiple metrics: CPU recommends 6 and memory recommends 4. Will it average to 5?**  
No. HPA normally picks the **highest recommendation**, then applies bounds and behavior.

**8. One metric errors while another metric recommends scaling down. Will HPA necessarily downscale?**  
No. The controller may block downscaling when metrics are missing to avoid unsafe scale-downs.

**9. HPA desired=8 but Ready Pods=3: is HPA definitely broken?**  
No. Causes can include missing nodes, quotas, Pending Pods, image pulls, readiness, or controller propagation delays.

**10. Why is CPU low while HTTP requests time out during database congestion?**  
The workload is I/O/downstream-bound rather than CPU-bound; adding API replicas may not help and can increase DB connections.

**11. Are sessions stored only in one Pod's RAM scale-safe?**  
Usually not if requests can hit other Pods. Use shared/replicated session state or stateless design; `ClientIP` affinity does not guarantee durable data.

**12. Can a queue worker safely scale solely on rising backlog without idempotency?**  
Unsafe. Messages can be reprocessed; proper idempotency, ACK/leases, and graceful shutdown are required.

**13. What does `behavior.scaleDown.stabilizationWindowSeconds` help with?**  
Keeps downscale decisions conservative based on recent recommendation history, reducing flapping after brief spikes.

**14. Does HPA `maxReplicas: 4` mean the cluster will never have more than four Pods of that Deployment during a rollout?**  
No. Deployment `maxSurge` can temporarily create extra Pods during a rolling update.

**15. Does `minReadySeconds: 30` keep a new Pod out of the Service for 30 seconds after becoming Ready?**  
No. It affects Deployment `Available`/rollouts; Service endpoint readiness relies on Pod `Ready` and related semantics.

**16. HPA scales from 2 to 8, but node CPU is insufficient; which component decides placement?**  
The scheduler, working alongside a node autoscaler if present. HPA neither creates nodes nor bypasses quotas.

**17. Should `kubectl scale deployment/web --replicas=8` be used as a permanent fix while HPA is active?**  
No. HPA can overwrite it on the next reconcile. Update the HPA/GitOps/operator source configuration per owner.

**18. Does standard CPU HPA support scale-to-zero on every cluster?**  
No. CPU from Pods scaled to 0 provides no wake-up signal; scale-to-zero typically requires supported event/external activation mechanisms.

**19. Why might HPA not scale immediately when CPU jumps?**  
Metrics collection/aggregation, HPA sync period, tolerance, startup/readiness adjustments, and behavior rate policies all introduce lag.

**20. When `ScalingLimited=True`, should you immediately increase `maxReplicas`?**  
Not by default. Check why it is limited, scheduling/downstream capacity, SLOs, and cost before relaxing guardrails.

**21. Does scaling replicas with HPA make database transactions safer?**  
No. Data consistency and transactions/idempotency belong to application/backend design.

**22. A Pod's CPU is high, yet all requests are served within SLO. Should you scale immediately?**  
Not necessarily. Targets should reflect capacity headroom, saturation, and reliability/cost goals; a single high CPU reading alone is not proof that scaling is required.

## 21. Checklist and references

| Item to verify | Field/command or principle |
| --- | --- |
| HPA API version | `apiVersion: autoscaling/v2` |
| Workload target | `spec.scaleTargetRef`, supporting Scale API |
| Min/max guardrails | `spec.minReplicas` / `maxReplicas` |
| CPU target | `metrics[].resource.target.averageUtilization` |
| CPU denominator | `containers[].resources.requests.cpu` |
| Resource metrics API | `metrics.k8s.io`/metrics-server |
| Custom metric | `custom.metrics.k8s.io` + adapter |
| External metric | `external.metrics.k8s.io` + adapter |
| Per-container CPU metric | HPA `ContainerResource` when cluster supports it |
| Scale calculation | `ceil(currentReplicas × current/target)` before normalization |
| HPA decisions | `behavior.scaleUp/scaleDown`, stabilization, rate policies |
| HPA conditions | `AbleToScale`, `ScalingActive`, `ScalingLimited` |
| HPA observation | `kubectl get/describe hpa` |
| Usage metrics | `kubectl top pods`, per-container if needed |
| Pod capacity | Scheduler, quotas, taints/affinity, node autoscaler |
| Service availability | Readiness, EndpointSlice, per-Pod traffic |
| Scale-safe sessions | Shared session store or stateless design |
| Safe queue workers | Idempotency, ACK/lease, graceful SIGTERM |
| Stateful scaling | Quorum, replication, `volumeClaimTemplates`, join/leave |
| Rollout behavior | `maxSurge`/`maxUnavailable`, `minReadySeconds`, startup |
| Downscale safety | Grace period, in-flight drain, session/queue state |
| GitOps ownership | Do not overwrite `spec.replicas` unintentionally |
| Production validation | Latency/error SLOs, throughput, downstream saturation |
| Lab cleanup | Isolated namespace; bounded loadgen Pod, delete within scope |

Official references (cross-check against actual cluster version, metrics adapters, and controller flags):

- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — algorithm, CPU/memory/custom metrics, HPA conditions, behavior, and scale policies.
- [Horizontal Pod Autoscaling Walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/) — PHP/Apache example, metrics-server, and load generator.
- [Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/) — Resource Metrics API and metrics-server.
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits, CPU utilization, and scheduling.
- [Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — replicas, rolling updates, `maxSurge`, and readiness.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — readiness, startup/termination, graceful shutdown.
- [Autoscaling Workloads](https://kubernetes.io/docs/concepts/workloads/autoscaling/) — workload autoscaling patterns.
- [StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — stable identity/storage and stateful scaling considerations.
- [Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — PDB, voluntary disruptions, and eviction.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — Pod/CPU/memory limits within a namespace.
- [Kubernetes Metrics Server](https://github.com/kubernetes-sigs/metrics-server) — requirements and capabilities of the Resource Metrics API service.
- [Kubernetes Autoscaler](https://github.com/kubernetes/autoscaler) — node autoscaling and Vertical Pod Autoscaler components.

**Conclusion:** HorizontalPodAutoscaler is a control loop that **adjusts replica counts** from metrics toward a desired state, not a cure-all for every system bottleneck. For HPA to deliver **real capacity**, you simultaneously need **accurate metrics, reasonable CPU/memory requests, a workload safe to replicate, proper readiness and graceful shutdown, sufficient scheduler/node capacity, unblocked downstreams, and clear `replicas` ownership**. Inspect `HPA desiredReplicas`, `Deployment readyReplicas`, EndpointSlice, and application SLOs together. Successful scaling means **requests are served reliably and data stays correct**—not simply seeing more Pods on screen.
