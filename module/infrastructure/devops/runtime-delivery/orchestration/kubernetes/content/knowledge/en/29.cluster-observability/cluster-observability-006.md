# Collecting Traces and Correlating Requests with Pod, Namespace, and Version

## 1. Why do traces need to know the Pod, namespace, and version?

A Kubernetes Service typically distributes requests across multiple Pods. During a Deployment rolling update, Pods of both old and new versions may coexist. If a transaction returns an error or responds slowly, the operational question is not only **"Which services did this request pass through?"** but also:

- **Which specific Pod** handled the request, and in **which namespace**?
- **Which application version** was that Pod running?
- Was the request slow in that Pod's own processing, in a downstream service, in the database, or over the network?
- Does the issue occur only on the new version after rollout, or across all versions?

Metrics help spot trends (e.g., rising p95 latency), logs record specific events, and **distributed tracing** reveals causality and execution duration across steps of **a single request** spanning multiple components. When traces carry Kubernetes metadata, operators can navigate from a *failing request* to the *related workload, Pod, and release*, and then inspect logs, Deployments, rollouts, and cluster conditions.

This lesson belongs to the Kubernetes **Cluster Observability** chapter. Its content connects to deploying, updating, monitoring, and troubleshooting workloads under the **desired state** model, especially when Pods are replaced due to rollouts, scheduling, restarts, or autoscaling.

**Expected outcomes:** understand trace/span structure and context propagation; collect spans via OpenTelemetry; attach `k8s.namespace.name`, `k8s.pod.name`, `k8s.pod.uid`, and `service.version` metadata; query a trace by version and Pod; and recognize common pitfalls, sampling limits, and security requirements.

## 2. Distinguishing trace, span, resource, and log correlation

### 2.1. How do traces and spans describe a request?

A **trace** represents an end-to-end logical execution flow. A trace contains multiple **spans**; each span describes an operation with a start time, end time, name, status, and attached attributes. Spans can have parent and child spans, forming a relationship tree when context is propagated properly.

Example for a `POST /checkout` request:

```text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

POST /checkout               [Ingress / edge]       SERVER    910 ms
└── POST /checkout           [checkout]             SERVER    882 ms
    ├── reserve-stock        [checkout]             CLIENT    115 ms
    │   └── POST /reserve    [inventory]            SERVER    103 ms
    └── charge-payment       [checkout]             CLIENT    730 ms
        └── POST /charge     [payment]              SERVER    715 ms
            └── db.query    [payment]               CLIENT    684 ms
```

The durations in this example are illustrative; total duration does not necessarily equal the sum of child span durations because they may overlap or execute in parallel.

**Trace ID** identifies the entire transaction; **Span ID** identifies a specific operation within that trace. Two spans sharing the same Trace ID can belong to two different services, two Pods, and two namespaces.

| Component | Scope | Example |
| --- | --- | --- |
| Trace ID | Entire distributed request | A checkout call, from ingress to payment |
| Span ID, parent Span ID | Operation hierarchy in the trace | `checkout` calling `payment` |
| Span kind | Role of the operation | `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER`, `INTERNAL` |
| Span attributes | Context of the operation | `http.request.method`, `http.route`, `http.response.status_code` |
| Resource attributes | Telemetry emitter source | `service.name`, `service.version`, `k8s.namespace.name`, `k8s.pod.uid` |
| Span events, status | Event or outcome of the operation | Failure with exception, span status `ERROR` |

Resource attributes describe the entity emitting spans; span attributes describe a single operation of that entity. This distinction matters so `service.version` is not attached per individual request when every span in the process runs the same version.

### 2.2. Why does Kubernetes metadata not appear automatically?

A tracing backend can only search by Pod, namespace, or version if that data was sent with the span or enriched by a Collector from the Kubernetes API. A `trace_id` does not inherently contain a Pod name or version; neither does a Pod automatically emit traces if the workload has not been instrumented.

Expected resource attributes on spans from the `checkout` service:

```text
service.name = checkout
service.version = 1.8.3
deployment.environment.name = production
k8s.namespace.name = shop-prod
k8s.pod.name = checkout-746cb56d6b-v72mt
k8s.pod.uid = 124d52ad-9bf9-4d2a-a7c2-a4c1bc51433a
k8s.deployment.name = checkout
```

**`service.name`** is the OpenTelemetry-level service name; **`k8s.namespace.name`** is the Pod's actual namespace in the cluster; **`service.version`** is the organization-defined application version (typically image version or release version). `service.namespace` in OpenTelemetry, if used, is a logical domain grouping services and is **not automatically equal** to the Kubernetes namespace.

A Pod name can be reused in another context, whereas **Pod UID** identifies one specific Pod lifetime. When a Pod is deleted and recreated, the UID changes. Thus, UID lets you trace a historical trace back to the exact object, while the Deployment name groups Pods belonging to the same workload.

## 3. How does trace context travel across services?

Distributed tracing is only useful when components **propagate trace context** across HTTP/RPC calls or queues. The common HTTP standard is **W3C Trace Context**, consisting of the `traceparent` header and optional `tracestate`.

Example:

```http
POST /checkout HTTP/1.1
Host: shop.example.internal
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

The parts of `traceparent` consist of protocol version, Trace ID, parent Span ID, and *trace flags*. When `checkout` calls `payment`, HTTP client instrumentation needs to inject the current context into the outgoing request; HTTP server instrumentation on `payment` extracts that context and creates a child span.

```mermaid
flowchart LR
    U["User"] --> I["Ingress / API gateway"]
    I --> C["checkout<br/>Pod A, namespace shop-prod<br/>service.version=1.8.3"]
    C --> P["payment<br/>Pod B, namespace payments<br/>service.version=2.4.0"]
    C --> S["inventory<br/>Pod C, namespace stock<br/>service.version=3.1.1"]
    I -. "traceparent" .-> C
    C -. "traceparent" .-> P
    C -. "traceparent" .-> S
```

Each service can run in a different namespace with a different version, yet spans still share the same Trace ID if context is propagated properly.

Situations to watch for:

- **Ingress/mesh:** May create an additional span before the request reaches the application; not every ingress controller creates or forwards traces the same way unless configured.
- **HTTP/RPC clients:** Require instrumentation on both receiving and sending sides, or an appropriate framework mechanism. Creating only server-side spans does not automatically link to downstreams.
- **Queues/message brokers:** Producers must inject context into message headers/properties, and consumers must extract context. Asynchronous workflows may use parent-child span relationships or *span links* depending on semantics.
- **Uninstrumented third parties:** Traces may end at your system's client span; the absence of a downstream server span does not prove the call never happened.
- **`X-Request-ID`:** A useful application/gateway correlation ID, but not a Trace ID by default. If you want to link both IDs, record both in logs and/or appropriate spans.

Do not generate a new root Trace ID at every service when receiving a request that already has valid context; doing so splits one journey into disconnected traces.

## 4. Trace collection architecture on Kubernetes

A vendor-neutral model is **OpenTelemetry SDK/auto-instrumentation → OpenTelemetry Collector → trace backend** (such as Grafana Tempo, Jaeger, or another OTLP-capable platform).

```mermaid
flowchart TD
    APP["Application on Pod<br/>SDK / auto-instrumentation"] -->|"OTLP gRPC :4317<br/>or OTLP HTTP :4318"| AG["OpenTelemetry Collector<br/>agent/gateway"]
    KAPI["Kubernetes API Server<br/>Pod, namespace, owner references"] -->|"Pod metadata via RBAC"| AG
    AG -->|"enrich: k8sattributes<br/>batch, export"| BACK["Trace backend<br/>Tempo / Jaeger / other provider"]
    BACK --> UI["Trace search and waterfall"]
    UI --> LOG["Correlate logs with trace_id"]
    UI --> KUB["kubectl: Pod / Deployment / Events"]
```

Roles to distinguish:

1. **Instrumentation:** Creates spans and propagates Trace Context; may be language/framework auto-instrumentation, an SDK, or manual spans.
2. **OTLP:** Telemetry transport protocol. OTLP/gRPC commonly uses port `4317` and OTLP/HTTP commonly uses `4318`, though ports can be configured differently.
3. **Collector:** Receives, transforms/enriches metadata, batches, handles sampling, and forwards data. The Collector does not create business spans on its own if the application is not instrumented.
4. **Trace backend:** Stores, indexes/searches by supported conditions, and renders trace waterfalls.
5. **Kubernetes API:** Supplies metadata so the Collector can link telemetry sources to Pods and workloads. It is not where traces are stored.

There are two common Collector deployment patterns:

- **Workload-local agent** (e.g., DaemonSet, sidecar): usually easier to associate sources with Pods using network connections/IPs, and can reduce centralized telemetry traffic.
- **Centralized gateway** (Deployment): easier to manage export endpoints to the backend, but connections seen by the gateway may come from agents/proxies rather than the original Pod. Pass **Pod UID/resource attributes** from the source or enrich at an agent close to the Pod before forwarding.

Depending on the system, agents and gateways can be chained. The data path must ensure Pod metadata stays attached when telemetry is forwarded.

## 5. Instrumenting applications to produce meaningful traces

### 5.1. Start from user-impacting boundaries

Typically create spans for:

- Incoming requests (HTTP/RPC server) with method, templated route, status, and duration.
- Outgoing downstream calls (HTTP/RPC client), databases, caches, or message brokers.
- Significant business steps, such as `checkout.reserve_inventory`, `checkout.charge_payment`.
- Major errors: record exceptions on the span and set an appropriate status, while keeping diagnostic detail in logs.

Do not create a span for every line of code or store full request/response payloads in every span. Traces should pinpoint where time is spent or which operation failed, at a reasonable data cost.

### 5.2. Example manual span in a Java application

The snippet assumes the application already configured the OpenTelemetry SDK and the HTTP framework creates an incoming request span. Business types `Order` and `paymentClient` are illustrative only:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

private final Tracer tracer =
    GlobalOpenTelemetry.getTracer("checkout");

public Receipt placeOrder(Order order) {
    Span span = tracer.spanBuilder("checkout.place_order").startSpan();
    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("checkout.item_count", order.itemCount());
        return paymentClient.charge(order);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

When the method executes under the incoming HTTP span's context, `checkout.place_order` typically becomes a child span. For the trace chain to continue to `payment`, the HTTP client in `paymentClient` must be instrumented to inject context, and the `payment` server must extract context. Libraries/frameworks may handle this automatically or require explicit configuration.

`OTEL_*` environment variables only configure the exporter/resource of an **already-instrumented** component; they do not turn a Java process lacking an agent or SDK into a trace-emitting application.

### 5.3. Correlating logs with traces

Emit logs containing the active `trace_id` and `span_id`, for example:

```json
{
  "timestamp": "2026-11-29T02:10:11Z",
  "level": "ERROR",
  "service": "checkout",
  "message": "Payment provider timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "8ac0e50d42a2b5a6",
  "order_operation": "charge"
}
```

The `trace_id` field in logs must come from the active trace context, not an independent ID generator. To pivot from a trace to logs or vice versa, the log backend and dashboard must support querying that correlation field. **Do not put Trace ID, Span ID, or Request ID into Prometheus metric labels**, as nearly unique IDs cause cardinality explosion.

## 6. Attaching namespace, Pod UID, and version to the application

Kubernetes provides the **Downward API** so containers can read metadata about their own Pod. A controllable approach is to inject values into environment variables and then declare **OpenTelemetry Resource Attributes**.

Example Deployment `checkout`. The version label on the Pod template is updated along with the image version and rollout:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: shop-prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        app.kubernetes.io/version: "1.8.3"
    spec:
      containers:
        - name: checkout
          image: example/checkout:1.8.3
          ports:
            - containerPort: 8080
          env:
            - name: OTEL_SERVICE_NAME
              value: checkout
            - name: K8S_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: K8S_POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: K8S_POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
            - name: APP_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['app.kubernetes.io/version']
            - name: OTEL_RESOURCE_ATTRIBUTES
              value: "k8s.namespace.name=$(K8S_NAMESPACE),k8s.pod.name=$(K8S_POD_NAME),k8s.pod.uid=$(K8S_POD_UID),service.version=$(APP_VERSION)"
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: "http://otel-collector.observability.svc.cluster.local:4318"
            - name: OTEL_EXPORTER_OTLP_PROTOCOL
              value: "http/protobuf"
```

**Explanation:**

- `metadata.namespace`, `metadata.name`, and `metadata.uid` are valid fieldPaths for reading Pod metadata; the version label is retrieved via `metadata.labels['app.kubernetes.io/version']`.
- Kubernetes supports expanding **earlier-declared** environment variables using `$(VAR_NAME)` syntax in subsequent environment variable values. Thus, `OTEL_RESOURCE_ATTRIBUTES` receives fields from `K8S_NAMESPACE`, `K8S_POD_NAME`, `K8S_POD_UID`, and `APP_VERSION`.
- `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES` follow OpenTelemetry conventions; verify that your runtime/SDK or agent supports them. `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` selects OTLP/HTTP.
- The Collector address and image are **examples**; replace them with the actual service DNS, registry, protocol settings, and cluster permissions.
- The `app.kubernetes.io/version` label is accurate only when the build/deploy pipeline updates the label alongside the real artifact. You cannot reliably infer version from a mutable image tag or Deployment name alone.

**Design point:** `service.version` should come from the same release metadata that determined the image digest/build. If the deployment team uses immutable digests, you can also attach `service.instance.id` or an appropriate revision/build SHA to distinguish instances, defined consistently. Avoid putting Pod names into `service.name`; multiple Pods of the same service should aggregate under one service identity, while Pod remains a separate attribute.

Pod UID and version are attached **when the application emits telemetry**, so historical traces preserve old release information even after Pods are deleted. If you only query live Kubernetes state, the Pod that served the failing request may already be gone.

## 7. Enriching metadata with OpenTelemetry Collector

Not every application can emit full `k8s.*` attributes on its own. OpenTelemetry Collector Contrib provides the **`k8sattributes`** processor, which queries the Kubernetes API to identify the corresponding Pod and enrich telemetry with metadata.

Illustrative Collector configuration example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 5s
    limit_mib: 400
    spike_limit_mib: 100
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.deployment.name
        - k8s.node.name
    pod_association:
      - sources:
          - from: resource_attribute
            name: k8s.pod.uid
      - sources:
          - from: connection
  batch: {}

exporters:
  otlphttp:
    endpoint: http://tempo.observability.svc.cluster.local:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlphttp]
```

For this example to work, you need:

1. A Collector image containing the `k8sattributes` processor (e.g., an **otelcol-contrib** distribution), a Service listening on the declared ports, and a compatible OTLP exporter.
2. The Collector's ServiceAccount granted appropriate **read-only** permissions (typically `get/list/watch`) on the Kubernetes object types the processor needs to read, including Pods and related workload metadata. Exact RBAC rules depend on the environment.
3. The backend (Tempo in this example) having an OTLP/HTTP receiver enabled at that address; production requires infrastructure-appropriate authentication and encryption on the telemetry stream.
4. The Collector's namespace and Service name matching `OTEL_EXPORTER_OTLP_ENDPOINT` on the application side.

In this configuration, the processor prioritizes matching by `k8s.pod.uid` sent by the application. If UID is absent, it falls back to **connection** info. Connection/IP-based matching can be inaccurate or incomplete when traffic traverses proxies, NAT, agents, or another Collector gateway. In such cases, pass Pod UID from the application or enrich metadata at an agent located close to the Pod.

If manual metadata declaration is undesirable, you can use **resource detection** mechanisms available in some SDKs/agents; however, Pod/namespace/version detection capability depends on the actual runtime and environment. Regardless of approach, verify resource attributes directly on spans received by the backend.

## 8. Querying traces and linking back to Kubernetes

### 8.1. Investigating from a slow request

Suppose an application metrics dashboard shows `checkout` p95 latency rising after a rollout. A read-only investigation sequence:

1. Identify the **incident timeframe**, route/operation, and if available, a Trace ID from logs or error responses.
2. Open the trace in the backend and inspect the waterfall: which span took long, which span returned `ERROR`, and which downstream calls repeated.
3. Select the span belonging to `checkout`; read `service.name`, `service.version`, `k8s.namespace.name`, `k8s.pod.name`, and `k8s.pod.uid`.
4. Filter additional traces by the same version or Pod to see whether the issue is isolated or concentrated in one release.
5. Use `kubectl` to inspect Deployment, Pods, Events, and logs; check rollout timing, restarts, and readiness status.
6. Correlate resource metrics and application metrics to quantify impact and verify recovery after remediation.

Read-only Kubernetes state commands:

```bash
kubectl -n shop-prod get deployment checkout -o wide
kubectl -n shop-prod rollout history deployment/checkout
kubectl -n shop-prod get pods -l app=checkout -o wide --show-labels
kubectl -n shop-prod describe pod <pod-name>
kubectl -n shop-prod logs <pod-name> -c checkout --since=30m
kubectl -n shop-prod get events --sort-by=.lastTimestamp
```

For Pods already deleted after rollout, `kubectl describe pod` and `kubectl logs` normally cannot access the old Pod's data. Instead, use trace history, centralized logging, historical metrics, and rollout/deployment history over time. `rollout history` shows revisions retained in the cluster; detail depends on change records and preserved history.

### 8.2. Example trace query by namespace and version

Some backends such as Grafana Tempo support the **TraceQL** query language. For example:

```text
{ resource.service.name = "checkout" && resource.k8s.namespace.name = "shop-prod" && resource.service.version = "1.8.3" }
```

This query filters traces containing spans matching the resource attributes above. Syntax, search scope, indexing, and grouping behavior can vary across backends or versions. With Jaeger or other backends, use their **service, time, operation, and tag/resource attribute** search controls; do not assume TraceQL is supported everywhere.

To isolate a specific Pod, add `resource.k8s.pod.uid` or `resource.k8s.pod.name` if the backend receives and allows filtering by those fields. **Pod UID is more accurate than Pod name** when distinguishing old vs. new Pods across recreations.

### 8.3. Cross-checking trace data against the Pod

| Evidence in trace | Cross-check in Kubernetes | Question to answer |
| --- | --- | --- |
| `k8s.namespace.name=shop-prod` | Workload namespace | Did the trace come from the right environment? |
| `k8s.pod.name` and `k8s.pod.uid` | Pod, labels, owner references | Which rollout/revision's Pod is this? |
| `service.version=1.8.3` | Pod label, image digest/build metadata, release record | Does the running version match the published release? |
| Span status `ERROR`, high duration | Logs with matching `trace_id`; Events and container status | Business failure, dependency issue, or Pod lifecycle failure? |
| Multiple spans for same service/version | Compare Pods of that version | Version-wide bug or isolated to one Pod? |

Missing `service.version` on a trace means **missing metadata**, not proof that the request ran on a default version. Likewise, seeing `k8s.pod.name` on one span does not mean every span in that trace executed on that Pod.

## 9. Scenario: rolling update slows down one checkout version

Suppose Deployment `checkout` is rolling from **1.8.2** to **1.8.3**. Service `checkout` continues distributing requests across Ready Pods of both versions for a period. Dashboards record p95 rising from around 200 ms to over 2 seconds, with timeouts increasing.

A specific trace shows:

```text
trace_id = e2e0a5c6525740a98a2c3d18a0947751

edge [1100 ms]
└── checkout [1050 ms]
    resource.k8s.namespace.name = shop-prod
    resource.k8s.pod.name = checkout-746cb56d6b-v72mt
    resource.k8s.pod.uid = 124d52ad-9bf9-4d2a-a7c2-a4c1bc51433a
    resource.service.version = 1.8.3
    ├── inventory [35 ms]
    └── payment [940 ms]
        └── db.query [910 ms]  (db timeout/retry)
```

**Evidence-based interpretation:**

1. Thanks to `trace_id`, spans link from gateway through `checkout` to `payment`. The waterfall shows most latency lies in the payment/database branch.
2. From the `checkout` span's resource attributes, we know the request hit a **specific Pod running version 1.8.3** in namespace `shop-prod`.
3. Filter traces for version `1.8.3` and compare with `1.8.2`. If only the new version exhibits frequent timeouts, investigate changes in how `checkout` calls `payment`, retries, timeouts, or payload format.
4. Inspect logs sharing that Trace ID, check Pod restarts/readiness, and compare Deployment status, CPU/memory usage, and error/latency metrics.
5. If release 1.8.3 is confirmed to cause the failure and meets operational procedures, consider shifting traffic back/rolling back via the system's deployment mechanism, then monitor **error rate, p95 latency, and Pod state** to verify recovery.

**Do not over-infer:** a single slow trace passing through Pod `1.8.3` does not by itself prove the new version is the root cause. The `payment` and `db.query` spans point toward investigating downstream; the new version might be issuing heavier queries, or the shared database might be overloaded. Compare multiple traces, error rates, traffic, and rollout history before deciding.

With autoscaling, HPA may add Deployment replicas as load climbs. New Pods get different UIDs, but share `service.name` and `service.version` if part of the same release. Traces help distinguish **per-version** issues from **single-Pod/Node** issues; HPA metrics and replica state show whether Kubernetes is achieving desired state.

## 10. Verifying the trace collection pipeline

When traces do not show up in the backend, check each link in order:

| Symptom | Common causes | How to check |
| --- | --- | --- |
| No spans at all from service | Not instrumented; agent/SDK not loaded; wrong exporter endpoint | Verify SDK/auto-instrumentation is actually enabled; check app logs and OTLP config |
| Collector reports connection errors | Service DNS/port, NetworkPolicy, TLS/auth, or receiver not enabled | Verify network path from app → Collector and gRPC/HTTP protocol |
| Collector receives spans but backend has none | Wrong exporter endpoint, credentials, network, or data dropped | Check Collector telemetry/logs/metrics, exporter, and queue limits |
| Trace has disconnected fragments | Missing `traceparent` inject/extract; new root span created; message context lost | Check client/server instrumentation and propagation at each hop |
| Spans exist but lack namespace/Pod | `k8sattributes` not running, insufficient RBAC, or Pod association failed | Check `k8s.pod.uid` resource, association config, Pod read permissions, and agent/gateway topology |
| `service.version` empty or inaccurate | Missing Pod label, env var not expanded, release metadata out of sync with image | Compare Pod template, runtime env, span resource attributes, and actual build/version |
| Traces captured for only a few requests | Sampling enabled, Collector/backend limits, or routes uninstrumented | Check sampler, sampling decision, and collection pipeline |
| Unreasonable durations | Clock skew or instrumentation not bracketing the actual execution window | Check time sync and span start/end points |

If the Collector is named `otel-collector` in namespace `observability`, basic read commands:

```bash
kubectl -n observability get pods
kubectl -n observability get services
kubectl -n observability logs deployment/otel-collector --tail=100
kubectl -n shop-prod get deployment checkout -o yaml
```

The Collector workload may be a DaemonSet, StatefulSet, or named differently depending on installation; adjust commands to match actual resources. Do not enable Collector logging of full trace payloads in production just to inspect data, as it can expose sensitive data and generate heavy log volume.

A repeatable test is to send **one sample request** to an instrumented endpoint, record its Trace ID, search for the trace in the corresponding timeframe, confirm incoming and downstream spans plus full resource attributes are present, and cross-check version/Pod against Deployment info. If sampling is active, a single request might not be retained; check the sampler or use a test environment with appropriate trace capture enabled.

## 11. Sampling, reliability, and security

### 11.1. Sampling affects lookup coverage

Not every request needs a full trace stored. **Head sampling** decides early (usually at trace start); **tail sampling** decides after observing more spans and duration, e.g., prioritizing error or slow traces.

Example environment variables following OpenTelemetry conventions for supporting SDKs:

```yaml
- name: OTEL_TRACES_SAMPLER
  value: parentbased_traceidratio
- name: OTEL_TRACES_SAMPLER_ARG
  value: "0.10"
```

For eligible root traces, this illustrative config samples roughly 10% by Trace ID while respecting parent sampling decisions. This ratio **does not mean every error class or version receives exactly 10% coverage**, nor does the absence of traces mean there are no errors.

Tail sampling requires a Collector/topology capable of seeing all spans of the same trace, usually demanding consistent routing and enough memory/resources to buffer until the decision. Enabling tail sampling on an arbitrary gateway when a trace's spans spread across multiple Collectors can produce incomplete decisions.

### 11.2. Safe operational principles

- **Limit sensitive data:** Do not record passwords, tokens, cookies, card data, full request bodies, or unnecessary personal data in span attributes, events, `baggage`, or logs. Route fields should use templates like `/orders/{id}` instead of URLs containing user IDs.
- **Least-privilege RBAC:** The Collector only needs read access to required Kubernetes metadata. Do not grant permission to modify Deployments or read Secrets just to enrich traces.
- **Protect the telemetry path:** Use TLS, appropriate authentication, NetworkPolicies, and backend authorization. Traces reveal service architecture, request paths, and potentially internal data.
- **Bound Collector resources:** Enable batching, memory limiter, and queue/backpressure controls; monitor refused spans, export errors, pipeline latency, and backend health.
- **Retention and cost:** Define trace retention based on investigation needs; control sampling and attribute sizes. A lookup table filtering by Pod UID/version is more useful than emitting arbitrary attributes everywhere.
- **System clocks:** Keep clocks synchronized across nodes/Pods so trace waterfalls accurately reflect timing relationships and durations across systems.

**Note on alerting:** Traces excel at diagnosing individual requests, whereas overall reliability evaluation should rely on metrics with clear denominators and time windows (error rate, latency, throughput). Sampled traces are not a substitute for application SLIs/SLOs or metric alerts.

## 12. Suggested hands-on exercise

**Context:** You have a Deployment `checkout` in namespace `shop-prod` and service `payment` in another namespace; the cluster has a trace backend installed and OpenTelemetry Collector is configurable.

**Step 1 — Emit correlatable data.** Enable inbound and outbound instrumentation for `checkout`, inject/extract W3C Trace Context, and configure `OTEL_SERVICE_NAME=checkout`, `service.version`, `k8s.namespace.name`, and `k8s.pod.uid` from Pod metadata.

**Step 2 — Collect and enrich.** Ensure the Collector receives OTLP from the application, the `k8sattributes` processor has appropriate read permissions, and the backend receives spans. Verify a trace contains `k8s.pod.name`, `k8s.namespace.name`, and `service.version` along with the relevant HTTP operations.

**Step 3 — Generate a traceable request.** Send a test request with non-sensitive data; note the Trace ID from logs/response if supported by the app; open the trace and locate the call branch to `payment`. If sampling is active, choose suitable configuration in the test environment.

**Step 4 — Controlled version change.** In a lab environment, deploy version `1.8.4` with the matching version label and observe the new Pod. When traffic reaches both old and new versions during rollout, query traces by `service.version` and inspect namespace and Pod UID. Do not assume requests hit the new version until span evidence confirms it.

**Step 5 — Full evaluation.** Compare errors/latency by version, check Deployment status and resource usage, and use logs carrying the Trace ID to confirm root cause if a request fails.

**Completion criteria:**

- Find at least one complete trace from `checkout` to `payment` with a shared Trace ID and coherent span hierarchy.
- Spans from `checkout` carry `service.name`, `service.version`, `k8s.namespace.name`, and `k8s.pod.uid`; the corresponding Pod can be identified.
- Filter/group traces by version to compare during a rollout, and explain the case where an old Pod has already been deleted.
- Distinguish **traces missing due to sampling** from **traces missing due to instrumentation/exporter/propagation failures**, based on verification evidence.

## 13. Key takeaways

| When you need to know | Priority source/attribute |
| --- | --- |
| Which services did a request pass through? | Trace ID, parent/child span relationships, and `service.name` |
| Which step caused latency? | Waterfall, duration, span kind/status, operation attributes |
| Which namespace processed the request? | `k8s.namespace.name` on the **span's resource** |
| Which specific Pod instance received the request? | `k8s.pod.uid`, cross-checked with `k8s.pod.name` |
| Which version introduced errors after rollout? | `service.version` + time window + comparison across traces/metrics |
| Why are spans disconnected? | Check `traceparent` propagation between hops |
| Why is the old Pod no longer found? | Pod lifecycle, log/trace retention, and rollout history |
| Can you conclude service health from traces alone? | Must combine with SLI/SLO metrics, Kubernetes state, and logs |

Kubernetes manages the desired state of Deployments, Pods, and Services, but does not directly see the full end-to-end journey of a transaction. **Traces properly enriched with Pod, namespace, and version metadata** bridge request experience and the Kubernetes entities serving that request. With proper propagation, instrumentation, enrichment, and sampling, operations teams can investigate incidents per rollout, distinguish version-wide regressions from single-Pod failures, and make rollback, scaling, or dependency-fix decisions backed by evidence.
