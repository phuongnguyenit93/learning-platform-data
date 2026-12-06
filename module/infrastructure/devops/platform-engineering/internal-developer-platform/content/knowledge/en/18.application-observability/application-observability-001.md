# Providing Logs, Metrics, and Distributed Traces Configuration by Default

A developer selects the **“Create HTTP service”** template in the Internal Developer Platform (IDP). Within minutes, they have a repository, pipeline, deployment environment, and test endpoint. However, when the API starts slowing down, they have to figure out how to configure a logger, add a metrics library, attach a tracing SDK, create dashboards, and request permission to view the data. A golden path that creates applications quickly but forces every team to build observability from scratch still leaves a heavy operational burden.

An **Internal Developer Platform as an internal product** must deliver a different experience: **an application created from a template already has baseline observability upon deployment**, under a secure, verifiable configuration with clear discovery paths in the service catalog. Developers focus on product logic; the Platform Team manages shared standards such as telemetry collection, service identity, access control, retention, cost, and data quality.

In the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, the **Application Observability** chapter begins by designing **observability by default**: configurations for **logs**, **metrics**, and **distributed traces** delivered through templates, libraries/SDKs, and platform infrastructure. The goal is not merely “having data in a monitoring system,” but helping development teams answer: **what is wrong with the system, how are users affected, which requests are slow, and where should we investigate?**

> Guiding principle: **sufficient by default, secure by design, consistent across services, and extensible on demand**. APIs, YAML, dashboard names, and paths in this lesson are illustrative examples; during implementation, verify against actual SDK, Collector, and internal policy versions.

## 1. Observability Does Not Mean Collecting Massive Amounts of Data

**Monitoring** typically checks known signals: CPU usage, error rate, latency, and readiness. **Observability** is broader: from telemetry, operations teams can ask new questions about internal system behavior without logging into individual machines or redeploying the application just to add logs.

The three common data types complement one another:

| Signal | Strongest Question Answered | Example for `billing-api` Service |
|---|---|---|
| **Logs** | What event happened, and in what context? | Request rejected due to `INVALID_INVOICE_STATE`, with request ID and error code |
| **Metrics** | How large is the issue, and how does it evolve over time? | HTTP 5xx rate over 5 minutes; p95 request duration |
| **Distributed traces** | Which components did a request traverse, and at which step was it slow or failing? | API → auth → database → queue → worker, with spans and duration per segment |

For example, a customer reports slow payments. Metrics show p95 latency rising above the normal threshold; traces show most of the time is spent in a database call; logs reveal some requests had to retry due to timeouts. **None of the three data types can replace the other two.**

However, “collect everything” is not the right goal. Putting customer data into logs, creating a metric label per user ID, or recording every trace at high load can cause data leaks, drive up costs, degrade application performance, and make critical signals harder to find.

### 1.1. Minimum Outcomes of a Good Template

When a developer creates a new service and deploys it successfully, they should be able to:

1. Open a **standard dashboard** from the service catalog to view appropriate traffic, errors, latency, and saturation.
2. Filter **structured logs** by service, environment, version, and time range.
3. Open the **distributed trace** of a failing or slow request using a trace ID or corresponding link.
4. Know that telemetry is configured with the appropriate endpoint, identity, retention, and read permissions.
5. Have sample alerts/rules or guidance for selecting SLOs based on service criticality.
6. Avoid copying tokens, URLs containing credentials, or secret configurations into the repository.
7. Have a smoke test proving signals **actually reached the backend**, not merely that the application started successfully.

That is a **usable default experience**, not just adding a dependency to a project.

## 2. Defining “Default” as a Product Contract

Observability by default means the platform provides a **telemetry contract** that templates and runtimes follow.

| Scope | What the Platform Should Provide by Default | What the Application Team Can Add |
|---|---|---|
| **Identity** | `service.name`, namespace/team, environment, version, deployment ID | Standardized and permitted business attributes |
| **Logs** | Structured JSON, timestamp, severity, correlation/trace ID when present, stdout/stderr | Domain events, error codes, sanitized debug info |
| **Metrics** | HTTP server duration, request count, error rate, runtime/process metrics where appropriate | Queue, payment, batch, and business metrics |
| **Traces** | Server spans and propagation over HTTP/gRPC/messaging; exporter/collector | Spans for business steps or uninstrumented libraries |
| **Transport** | OTLP or standard telemetry mechanism, managed Collector/gateway | No need to build a separate pipeline |
| **Security** | TLS, workload identity, secret filtering, read/write RBAC, telemetry quotas | Application-specific data rules |
| **Experience** | Dashboard/log/trace links in catalog, runbooks, documentation | SLOs, business alerts, and additional dashboards |
| **Operations** | Pipeline health, drop/error metrics, sampling/cardinality budgets | Monitoring service signal quality |

Contract criteria should be explicitly documented in the registry/template version, rather than simply stating “monitoring enabled.” For example:

- Logs must include `timestamp`, `severity`, `service.name`, `deployment.environment.name`, `message`, and `trace_id`/`span_id` when in a trace context.
- HTTP metrics must distinguish method, route pattern, and status class or status code in a way that avoids unbounded cardinality.
- Traces must connect across at least internal HTTP calls and retain slow/error traces appropriately for system capacity.
- Each service in the catalog has an owner, dashboard URL, and telemetry lookup documentation; read permissions are enforced per tenant/team.

**Default does not mean immutable.** Application teams can increase detail, add SLOs, or disable a signal with valid justification, but changes must go through a controlled mechanism without breaking security or cost guardrails.

## 3. Start from the Developer Journey, Not from Tools

A platform can use OpenTelemetry alongside different Prometheus-compatible backends, log storage, and tracing backends. The underlying technology matters, but **the user experience is where you validate whether the configuration is useful**.

~~~mermaid
flowchart LR
    A["Developer selects template in catalog"] --> B["Scaffold service + telemetry defaults"]
    B --> C["Build / deploy via golden path"]
    C --> D["Application emits logs, metrics, traces"]
    D --> E["Platform-managed Collector / agents"]
    E --> F["Backends: logs / metrics / traces"]
    F --> G["Catalog links + dashboards + triage"]
    G --> H["Developer / on-call analyzes incident"]
    H --> I["Feedback to improve template & platform"]
~~~

Configuration goes through the following stages:

1. **Scaffolding:** generate the repository with logger, instrumentation/bootstrap, manifests, and test configuration.
2. **Build:** version libraries, verify no embedded secrets, and check required metadata.
3. **Deploy:** attach resource attributes from trusted systems such as deployment metadata and the catalog.
4. **Runtime:** application emits signals; collector/agent processes and forwards telemetry under controls.
5. **Discover:** dashboard/log search/trace search links are attached to the service page.
6. **Operate:** when errors occur, users have trace/log lookup by ID and runbook links without asking the Platform Team for URLs.
7. **Evolve:** the telemetry contract is versioned and tested when upgrading templates, Collectors, or backends.

### 3.1. Responsibilities of the Platform Team and Service Teams

| Task | Platform Team | Service Team |
|---|---|---|
| Design naming conventions and resource attributes | Owns shared standard | Complies and gives feedback |
| Provide SDK/bootstrap, Collector, backend/exporter | Provides and maintains compatibility and cost | Uses via template |
| Encryption, secrets, permissions, retention | Sets guardrails and operates platform | Avoids putting sensitive data in telemetry |
| Business flow instrumentation | Provides examples/SDK | Owns domain-specific steps |
| Minimal dashboards, triage links | Creates and links by default | Adds useful dashboards |
| SLOs for critical services | Provides framework | Selects objectives based on user impact |
| Troubleshoot missing pipeline data | Owns ingest/collector/backend | Assists debugging application-side emitter |

**The Platform Team should not have to manually edit individual repositories** to enable logs, metrics, or tracing. That is precisely why they belong in the golden path.

## 4. Unified Identity to Correlate the Three Signals

A slow request is only easy to investigate if logs, metrics, traces, and the service catalog describe **the same service** using consistent metadata.

### 4.1. Recommended Identity Fields

| Logical Field | Example | Suggested Trusted Source |
|---|---|---|
| `service.name` | `billing-api` | Action/template registry or service catalog |
| `service.namespace` | `payments` | Managed namespace/team |
| `service.version` | `2.4.1` | Build artifact or deployment metadata |
| `deployment.environment.name` | `staging` | Platform deployment configuration |
| `k8s.namespace.name` | `payments-staging` | Kubernetes metadata from agent/processor |
| `k8s.pod.name` or workload ID | Pod/instance ID | Controlled cluster metadata |
| `telemetry.sdk.*` | SDK name, language, version | Populated automatically by SDK |
| `trace_id` / `span_id` | Corresponding hex IDs | Verified/standardized tracing context |
| `service.id` (internal attribute) | `svc_billing_01` | Catalog entity ID invariant across display renames |

Some of the names above come from **OpenTelemetry** conventions; exact names and requirements can change across semantic convention versions, so pin versions and test migrations. Here, `service.id` is an **illustrative internal custom attribute**, not a claim of a standard semantic convention.

### 4.2. Identity Is Not a Metric Label for Every Purpose

`service.name`, environment, and version are valuable for grouping. However, `trace_id`, `request_id`, `user_id`, `order_id`, pod UID, or message ID typically have very high cardinality.

- **Logs:** may contain permitted request/trace IDs to look up specific events.
- **Traces:** use trace/span IDs to link steps of a request.
- **Metrics:** **do not** use request/trace/user IDs as default time-series labels/attributes.
- **Catalog:** use a durable ID for ownership, not ephemeral hostnames as service identity.

A common mistake is adding raw `http.target` or a URL containing path parameters to metric labels. For instance, `/customers/12345/orders/678` creates many distinct series. Instead, use a **route template** like `/customers/{customerId}/orders/{orderId}`; if the route is unknown, pick a bounded fallback and never emit full URLs as labels.

## 5. Default Logs: Structured, Easy to Filter, and Secret-Free

### 5.1. Why Structured JSON Logs?

Free-form logs like:

~~~text
Payment failed for user 38172 while processing request ABC123
~~~

are hard to parse into standardized fields, prone to leaking personal data, and difficult to link to traces. A structured record is better:

~~~json
{
  "timestamp": "2026-12-01T09:20:30.125Z",
  "severity": "ERROR",
  "service": {
    "name": "billing-api",
    "version": "2.4.1"
  },
  "environment": "staging",
  "message": "invoice_processing_failed",
  "error": {
    "code": "INVALID_INVOICE_STATE",
    "type": "ValidationError"
  },
  "http": {
    "method": "POST",
    "route": "/invoices/{invoiceId}/pay",
    "status_code": 409
  },
  "trace_id": "4c7a1d94a71b4b3097157ca6d946aa31",
  "span_id": "e44f1dc403a1b2d3"
}
~~~

This is an **illustrative application log schema**, not a claim that every key is an OpenTelemetry semantic convention name. The platform needs a shared schema or mapping to the chosen backend standard. Fields like service/environment can be injected at the collector rather than repeated in every log line, provided final queries have complete context.

### 5.2. Default Log Levels

| Level | When to Use | Principle |
|---|---|---|
| `DEBUG` | Investigating a specific flow in a controlled environment | Disabled or restricted by default in production; contains no secrets |
| `INFO` | Significant lifecycle events, not overly frequent | Do not log every request as multiple duplicate records |
| `WARN` | Issue occurred that did not completely break the operation | Include reason code and impact level |
| `ERROR` | Operation failed or requires human attention | An error should have one primary log point with trace/correlation attached |
| `FATAL` or `CRITICAL` | Service cannot continue operating under the application model | Use sparingly, with clear alerts and actions |

There is no requirement for every successful request to emit a separate `INFO` log if access logs are already provided or metrics/traces are sufficient. Excessive data increases cost and obscures real errors.

### 5.3. Container-Friendly Collection

An easy-to-operate default is for applications to write **structured logs to stdout/stderr** while platform-managed agents/collectors gather them. Applications do not need to write persistent files inside containers, because the filesystem can be lost when pods are replaced.

If using the OpenTelemetry logs SDK or direct OTLP logs, the template must clearly specify export mechanics and permissions; do **not both ship stdout via a node agent and export the same logs via OTLP** without deduplication, as this easily duplicates data.

### 5.4. Fields That Must Be Strictly Controlled

- **Never log:** access/refresh tokens, auth cookies, passwords, private keys, connection strings with credentials, or request bodies containing sensitive data.
- **Do not log raw** headers, query strings, or exception contexts without passing an allowlist.
- **Minimize PII:** emails, addresses, account numbers, customer data; record only with valid purpose and appropriate retention.
- **Do not rely solely on regex redaction:** many secrets lack easily detectable patterns.
- **Do not allow debug overrides** to arbitrarily disable guardrails in production.

A good error event typically includes a **stable error code** and **trace ID**, without needing the full payload.

## 6. Default Metrics: Traffic, Errors, Latency, Saturation

Metrics are aggregated time-series data. For HTTP services, a baseline set helps teams observe **RED** (Rate, Errors, Duration); for resources/workers, **USE** (Utilization, Saturation, Errors) can be used.

### 6.1. Minimum Metrics Contract

| Group | Metric / Signal | Purpose |
|---|---|---|
| **Traffic** | Request count or rate by valid route/method | Understand traffic volume and hot endpoints |
| **Errors** | 5xx rate or errors by standardized type | Know when users are affected |
| **Duration** | Request duration histogram and p50/p95/p99 when samples suffice | Detect latency and tail latency |
| **Availability** | Probe results and error budget per defined SLI | Track user-perceived quality |
| **Saturation** | CPU, memory, queue depth, worker concurrency, or connection pool | Diagnose capacity limits |
| **Dependency** | Duration/errors of database/HTTP client/queue | Identify slow dependencies |
| **Telemetry health** | Export success/failure, queue backlog, dropped records | Distinguish healthy app from broken observability pipeline |

Choose **histograms** for latency so aggregation across services/instances works properly; do not compute system-wide p95 by averaging per-pod p95 values. Histogram boundaries, units, and aggregation must be backend-compatible.

Avoid defining three different metric names for the same HTTP duration if the instrumentation framework already emits a standard one. Templates should **check for duplicate metrics** between auto-instrumentation and manual code.

### 6.2. The Cardinality Trap

A metric with dimensions:

~~~text
service= billing-api
environment= staging
http.method= POST
http.route= /invoices/{invoiceId}/pay
http.response.status_code= 409
~~~

is relatively well-controlled. But adding `customerId`, `traceId`, and `fullUrl` causes time-series counts to explode and risks exposing sensitive data.

Default conventions should include:

1. **Allowlist dimensions** per action/service and environment.
2. **Route templating** instead of dynamic URLs; normalize business errors into bounded codes.
3. **Cardinality budgets** and alert thresholds for metrics with excessive labels.
4. **Consistent units** such as seconds for duration and bytes for memory where appropriate; never mix ms and s in the same metric.
5. **Version semantic conventions** and metric renames to prevent broken dashboards after upgrades.
6. **Aggregation/retention** suited to detail level rather than keeping all high-resolution time series forever.

Do not put `userId`, `requestId`, or `traceId` in metric labels by default; to link a datapoint to a trace, use **exemplars** when supported by the system and allowed by access policy.

### 6.3. Application-Specific Metrics Need Business Meaning

Beyond HTTP metrics, a billing system might include:

- Accepted or rejected invoice requests by **standardized reason code**.
- Invoice processing queue depth; age of oldest message.
- Task success rate after retries, bounded retry counts.
- Time from command submission to completion.

No metric should use invoice ID or customer ID as a label. For specific IDs, operators switch to authorized logs/traces.

## 7. Default Distributed Traces: Following a Request Across Services

An application may receive an HTTP request, call Auth service, read PostgreSQL, and publish an event to a queue. Measuring only end-to-end duration makes it hard to tell which step introduced latency.

~~~mermaid
flowchart LR
    A["HTTP incoming request"] --> B["billing-api server span"]
    B --> C["auth-service client/server spans"]
    B --> D["PostgreSQL client span"]
    B --> E["Queue publish span"]
    E --> F["invoice-worker consumer span"]
    F --> G["Downstream API span"]
~~~

A **trace** consists of **spans** representing related operations; each span typically has start/end times, a name, status, attributes, and appropriate parent/links.

### 7.1. Default Instrumentation Points

| Location | Recommended Signal | Controls Needed |
|---|---|---|
| Inbound HTTP/gRPC | Server span, route template, status, duration | Do not put raw URLs containing secrets into attributes |
| Outbound HTTP/gRPC | Client span, peer/service metadata, status | Propagate context and isolate tenants appropriately |
| Database driver | Client span, operation/type, and duration | Do not record raw SQL containing sensitive values |
| Queue producer/consumer | Messaging spans and context propagation/links | Duplicate events, async delay, trust boundaries |
| Background job | Root/linked span, job type, attempt | Do not create spans spanning hours of waiting |
| Business operation | Custom spans for key steps | Do not create spans for trivial computations |

Traces answer **which specific request was slow**; metrics answer **how many requests were slow**. The platform should provide links from latency charts to trace exemplars or matching trace queries, depending on the backend.

### 7.2. Propagating Trace Context Over HTTP

An example W3C Trace Context header:

~~~http
GET /v1/invoices/123
traceparent: 00-4c7a1d94a71b4b3097157ca6d946aa31-e44f1dc403a1b2d3-01
~~~

The `traceparent` header contains trace ID, parent span ID, and flags. Servers can use valid context to connect spans. **Do not use trace ID as proof of authentication or authorization**: external clients can set trace headers themselves. At trust boundaries, validate context, control baggage, and enforce propagation/sampling policies.

Never send access tokens or PII via `baggage`. Baggage propagates to downstream services and increases cost/header size.

### 7.3. Asynchronous Workflows

A trace root span does not have to stay open for the entire duration of a job waiting hours for approval or in a queue. A better design is:

- The receiving API records `requestId` and the HTTP call trace.
- The outbox/message carries event ID, job ID, and permitted context.
- The worker starts a new trace or a span linked (**span link**) to the producer context per the instrumentation model.
- Logs and audits retain `requestId`/`jobId` to trace back even after the original trace expires from retention.

**Trace sampling can drop some spans**, so audits of approvals, permissions, and resources **must not rely on tracing** as the sole evidence.

## 8. OpenTelemetry Is a Suitable Standardization Layer for Golden Paths

**OpenTelemetry (OTel)** provides APIs, SDKs, instrumentation, and a Collector to generate, process, and ship logs/metrics/traces in a relatively vendor-neutral manner. An IDP can adopt open standards to reduce the number of integrations each team has to manage.

That does not mean enabling an SDK automatically gives you all three telemetry types. Distinguish clearly:

- **Application API/SDK:** creates spans/metrics and, when appropriate, logs with resource/context.
- **Auto-instrumentation:** adds telemetry for supported frameworks/libraries.
- **Collector/agent:** receives, processes, limits, forwards, and monitors the pipeline.
- **Backend:** storage, querying, dashboards, alerting, and retention.
- **Service catalog:** helps users locate where to view data for the right service.

### 8.1. Two Common Collection Topologies

**Option A — Application → local collector/sidecar → gateway/backend.**

~~~text
Application
    └── OTLP -> Local Collector in the same pod/node
                   └── TLS + auth -> Telemetry Gateway
                                       └── Logs/Metrics/Traces backends
~~~

Pros: applications do not know backend credentials; retry, batching, and routing are controlled by the platform. Cons: requires operating a local agent/sidecar, accounting for resources, and securing the endpoint.

**Option B — Application OTLP → cluster collector service → backend.**

~~~text
Application
    └── OTLP -> Protected Collector service in cluster
                   └── TLS + auth -> Backends
~~~

Pros: fewer sidecars, centralized operations. Cons: the collector service needs sufficient HA, network policies, tenant routing, and load limits. **Never expose an unauthenticated OTLP endpoint publicly**, especially when a Collector serves multiple tenants.

For **container stdout logs**, a node/DaemonSet agent can read container logs and attach Kubernetes metadata. Configuring OTLP `logs` in a Collector **does not automatically collect stdout** if the application does not send OTLP logs or lacks a dedicated receiver.

## 9. Example Default Configuration in a Golden-Path Template

Configuration should be **parameterized by the deployment system** rather than hard-coding hosts, tenants, tokens, or secrets into source code.

### 9.1. Application Configuration Manifest

A template can generate environment variables according to the telemetry contract. Example for an app running in a pod with a Collector sidecar listening on loopback:

~~~yaml
# Illustrative container snippet in a Kubernetes Deployment.
# service/version/environment values must come from trusted metadata.
containers:
  - name: billing-api
    image: registry.example.internal/billing-api:2.4.1
    env:
      - name: OTEL_SERVICE_NAME
        value: "billing-api"
      - name: OTEL_RESOURCE_ATTRIBUTES
        value: "service.namespace=payments,service.version=2.4.1,deployment.environment.name=staging"
      - name: OTEL_EXPORTER_OTLP_ENDPOINT
        value: "http://127.0.0.1:4318"
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: "http/protobuf"
      - name: OTEL_TRACES_EXPORTER
        value: "otlp"
      - name: OTEL_METRICS_EXPORTER
        value: "otlp"
      - name: OTEL_LOGS_EXPORTER
        value: "none"
      - name: OTEL_PROPAGATORS
        value: "tracecontext,baggage"
    resources:
      requests:
        cpu: "100m"
        memory: "128Mi"
      limits:
        memory: "512Mi"
~~~

**Note:** this is a **snippet**, not a full Kubernetes Deployment. OpenTelemetry-related variable names and values depend on the language/SDK/auto-instrumentation in use and must be tested against pinned versions. `OTEL_LOGS_EXPORTER=none` in this example indicates **logs go via stdout/node agent**, avoiding duplication if the app also sent logs over OTLP; if choosing OTLP logs, update the entire pipeline consistently.

`http://127.0.0.1:4318` is only valid when the Collector sidecar actually runs **in the same pod/network namespace**, not for a cluster-wide Collector service. When using a cluster collector service, use a protected internal URL, mTLS, or policy-based identity/routing.

### 9.2. Illustrative Collector Pipeline

An **OpenTelemetry Collector** can ingest OTLP from the app, limit memory, and batch before sending to a telemetry gateway. The example below only illustrates the pipeline; TLS, identity, secrets, backend endpoints, and HA must be fully engineered for production.

~~~yaml
# Illustrative OTel Collector YAML for an internal Collector.
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "127.0.0.1:4317"
      http:
        endpoint: "127.0.0.1:4318"

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
    spike_limit_mib: 64
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/telemetry_gateway:
    endpoint: "telemetry-gateway.platform.svc.cluster.local:4317"
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/telemetry_gateway]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/telemetry_gateway]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/telemetry_gateway]
~~~

This example only shows the OTLP route. **The `logs` configuration does not automatically read container stdout**; if the app writes JSON to stdout, a separate node agent/receiver with metadata parsing and security policies is required. If OTLP logs are not used, the `logs` pipeline can be omitted from the sidecar Collector to avoid unnecessary configuration.

**Production checklist:** appropriate Collector version, trusted gateway CA/certificate, network policies, workload authentication/mTLS, exporter queues/retries, memory/CPU limits, multi-tenant routing, quotas, and monitoring of the Collector itself. Enabling `tls.insecure=false` **alone does not satisfy** all workload identity/authorization requirements.

### 9.3. JSON Log Configuration

Templates should provide a shared logger/formatter rather than letting each service invent key names. Example pseudo-configuration:

~~~yaml
logging:
  output: stdout
  format: json
  minLevel:
    local: DEBUG
    staging: INFO
    production: INFO
  fields:
    include:
      - timestamp
      - severity
      - message
      - service.name
      - deployment.environment.name
      - service.version
      - trace_id
      - span_id
      - error.code
    exclude:
      - authorization
      - cookie
      - password
      - access_token
      - refresh_token
  messagePolicy:
    avoidRawRequestBody: true
    avoidRawQueryString: true
    structuredErrorCodes: true
~~~

This is an **application contract**, not syntax configuration for every logger. Field exclusion relies on **actual allowlist/SDK mechanisms** and does not guarantee removing every secret if the app logs them directly inside `message`. Test for data leaks using fake fixtures.

### 9.4. Template-Generated Dashboards and Catalog Links

The service catalog page should contain authorized links:

~~~yaml
# Illustrative internal metadata fragment.
service:
  id: svc_billing_01
  name: billing-api
  owner: payments-team
  environment: staging
  observability:
    dashboardRef: dashboard://service/svc_billing_01/staging
    logsRef: logs://service/svc_billing_01/staging
    tracesRef: traces://service/svc_billing_01/staging
    runbookRef: docs://services/billing-api/operations
    telemetryProfile: http-service-v2
~~~

These `Ref` values are illustrative logical identifiers, not verified direct download URLs. If the backend uses URLs, the Portal can open the right view scoped by service/environment, while read access is still enforced by the observability system. **Never embed credentials or API keys in dashboard URLs.**

## 10. Code in Templates: Instrument Without Vendor Lock-In

A starter project can include an internal library/bootstrap managing instrumentation and context propagation. Pseudocode:

~~~text
main():
    config = loadValidatedTelemetryConfig()
    resource = buildResourceFromTrustedDeploymentMetadata(config)

    tracerProvider = initializeTracerProvider(
        resource = resource,
        exporter = configuredOtlpExporter(),
        sampler = configuredSampler()
    )

    meterProvider = initializeMeterProvider(
        resource = resource,
        exporter = configuredOtlpMetricsExporter()
    )

    logger = initializeStructuredLogger(
        output = stdout,
        level = config.logLevel,
        fields = allowlistedFields(),
        injectTraceContext = true
    )

    instrumentHttpServer(tracerProvider, meterProvider)
    instrumentHttpClient(tracerProvider)
    instrumentDatabaseClient(tracerProvider)
    instrumentMessagingWhenSupported(tracerProvider)

    application = startBusinessApplication()
    onShutdown():
        flushTelemetryWithinBoundedDeadline()
        closeExporters()
~~~

This pseudocode uses conceptual function names; each language has different SDKs/instrumentation whose specific setup must be verified. Notably, **do not create multiple tracer/meter providers** if a framework/agent already initializes them, as that can produce duplicate spans/metrics or broken context.

### 10.1. Just-Enough Instrumentation

- Attach middleware at request boundaries to measure HTTP server duration and create server spans.
- Propagate context across HTTP clients and queues per standard, while validating trust boundaries.
- Use custom spans for a few critical business steps, not for every function.
- Use structured error codes in logs instead of stuffing sensitive exception payloads into spans.
- Ensure graceful shutdown flushes within a bounded deadline; **never let failing exporters block business requests indefinitely**.

If the telemetry backend is unavailable, service policy may let the application keep processing with bounded buffering/retries while **the platform alerts on observability loss**. For controlled flows with mandatory audit requirements, losing telemetry must never be treated as permission to skip auditing.

## 11. Sampling: Keeping Useful Traces While Controlling Cost

Not every system can store 100% of production traces. Templates should provide an appropriate sampling policy rather than picking a fixed ratio for all environments without data.

### 11.1. Head Sampling and Tail Sampling

| Approach | When Decided? | Strengths | Limitations |
|---|---|---|---|
| **Head sampling** | Early, when trace/root is created | Reduces data before transmission; simpler | Can miss rare failing or slow requests |
| **Tail sampling** | After observing enough spans within a window | Can prioritize errors/slow/critical routes | Consumes memory, requires gathering spans of a trace, adds latency bounds |
| **Hybrid** | Depends on scale and requirements | Balances cost and investigation capability | Requires managing consistency and practical effectiveness |

You cannot “recover” a trace already dropped by head sampling if its spans were never sent to the tail sampler; designs must explicitly state the decision point. With multiple Collector replicas, tail sampling may require routing all spans of the same trace to the appropriate instance.

### 11.2. Default Sampling Profiles by Environment

Example **policy principles**, not production configuration numbers:

- **Local/dev:** prioritize having enough spans for learning/debugging, with traffic caps.
- **Staging:** relatively high sampling to test flows and catch regressions.
- **Production:** budget-driven sampling; prioritize error/slow traces and critical traffic where infrastructure supports it.
- **Critical business flows:** decided based on SLOs and observability needs while respecting data-protection rules.

**Never use sampling to protect secrets.** If sensitive data is placed into spans, even a low sampling rate can still store that data. Prevent it at the source and via policy-driven processors.

## 12. Security, Authorization, Tenant Isolation, and Retention

A platform collecting telemetry from many services can become a centralized store of sensitive data. Observability by default must include guardrails before allowing services to send data.

### 12.1. Control Points

| Boundary | Minimum Controls |
|---|---|
| **Application → Collector** | Internal endpoint, workload identity/network policy, payload/rate limits |
| **Collector → Gateway/backend** | TLS, authentication, correct tenant assignment, least-privilege write access |
| **Ingest pipeline** | Allowlist/resource mapping, label limits, sensitive data handling, quotas |
| **Storage** | Tenant/namespace isolation, encryption, retention, policy-driven deletion |
| **Query/API** | RBAC/ABAC by service, environment, team; separate permissions for logs/traces |
| **Portal/catalog** | Pointer links, not credential-bearing URLs; enforce permissions on open |
| **Export/support** | Audit access/exports and filter data by purpose |
| **Telemetry configuration** | GitOps/Policy-as-Code or change-managed, reviewed source |

### 12.2. Retention Must Vary by Data Type

Example **policy framework**:

- **Aggregated metrics:** can be kept longer at downsampled resolutions because costs are relatively controllable.
- **Detailed logs:** retention based on environment, sensitivity, and cost.
- **Traces:** retention depends on sampling, traffic volume, and investigation needs.
- **Approval/authorization audits:** managed **separately** under governance obligations, independent of trace retention windows.
- **Resource/catalog ownership:** follows resource lifecycle, not deleted when telemetry expires.

Do not set a blanket “30 days for everything” without security, legal, and budget requirements. Each profile should publish its retention periods and query availability for consumers.

### 12.3. What Data Should Never Be in Telemetry?

- Secrets: tokens, passwords, private keys, auth cookies, connection strings with credentials.
- Unnecessary PII or customer data.
- Raw SQL with sensitive bind values, full request/response bodies.
- Baggage carrying sensitive info that propagates to other services.
- Metric labels accepting free-form user input or high-cardinality business data.

**Protecting data at the source** is most important; processors can further filter or transform, but you should not expect a single Collector to fix every misconfigured application logger.

## 13. Ensuring Operability When the Telemetry Pipeline Fails

Observability must observe **itself**. If a Collector fails or the backend fills up, dashboards may go blank while the application keeps serving requests.

### 13.1. Failure Flows to Anticipate

~~~text
Application serving normally
    |
    +--> Local Collector stops accepting OTLP
    |       -> SDK queue fills up, dropped spans/metrics increase
    |
    +--> Gateway cannot reach backend
    |       -> Collector bounded retry/buffering
    |
    +--> Log agent loses permission to read stdout
            -> Logs stop arriving even though app still prints JSON
~~~

SDK exporters must not block business requests indefinitely. Use bounded queues, timeouts, backpressure, and alerts when telemetry is lost. For security/audit requirements mandating guaranteed evidence, use a dedicated reliable audit architecture; best-effort logs/traces cannot substitute.

### 13.2. Default Monitoring for Collectors/Agents

| Metric / Event | Meaning |
|---|---|
| Records received vs exported by signal/tenant | Detect ingest/export gaps |
| Dropped records due to memory limiter/queue/quota | Know when telemetry was lost |
| Export errors/retries/send latency | Detect backend/transport failures |
| Collector CPU, memory, queue utilization | Prevent the collector from becoming a bottleneck |
| Time from application event to query availability | Detect data lag |
| Number of services missing telemetry after deploy | Catch golden-path regressions |
| Cardinality and ingest volume by service/team | Control costs and dangerous labels |
| Collector/gateway availability by zone/cluster | Ensure fault tolerance |

A **post-deploy smoke test** should verify not only the application's `/healthz` endpoint but also that sample logs, metrics, and traces for the service reached the backend **within a published wait window**. Distinguish “service has no traffic yet” from “pipeline is broken” using synthetic requests or non-sensitive test events.

## 14. Default SLOs and Dashboards: From Telemetry to Action

Having logs, metrics, and traces is not enough without a path to interpret **service quality**.

### 14.1. Standard Dashboard for an HTTP Service

A page can include:

| Component | Question Answered |
|---|---|
| Request rate | How many requests are users sending? |
| Error rate by route/status class | Which flows are failing? |
| Request duration p50/p95/p99 | How slow is it for users? |
| Top slow routes | Which endpoints need investigation? |
| Pod restarts/OOM, CPU/memory | Does the runtime have resource issues? |
| Dependency latency/errors | Are databases, queues, or downstream APIs having issues? |
| Recent deployments/version | Does it correlate with a new deploy? |
| Log/trace deep links | Jump directly to specific records |
| SLO/error budget (if applicable) | How are quality objectives impacted? |

For background workers, dashboards need queue depth, age, processing time, retries, and dead-letter metrics instead of irrelevant HTTP charts. Golden paths should categorize **service profiles**: HTTP API, batch worker, event consumer, scheduled job, data pipeline—never force the same dashboard on every type.

### 14.2. Minimal Actionable Alerts

Alerts should rely on signals reflecting **user impact** or actionable platform failures, avoiding noise.

- Critical services: error rate or latency exceeding SLO over an appropriate window.
- Workers: queue age exceeding threshold or rising job failures.
- Collector/gateway: high telemetry drops, exporter errors, or an abnormal group of services losing data.
- Catalog/links: dashboards inaccessible to authorized users or resource metadata missing an owner.

Every alert needs an **owner, severity, runbook, dashboard/log/trace links**, and deduplication rules. An example threshold must never be published as a mandatory SLO for every team.

## 15. Testing Default Observability in the Pipeline

Golden paths should turn observability into **automatically verifiable acceptance criteria**.

### 15.1. Test Matrix

| Scenario | Expected Outcome | Verification Method |
|---|---|---|
| Create new service from template | Has telemetry bootstrap and metadata | Inspect repository/manifests |
| Deploy staging successfully | Correct `service.name`/environment/version | Query telemetry backend |
| Send synthetic HTTP 2xx | Traffic metric present, plus trace if sampling/profile allows | Query histogram/counter and trace |
| Send simulated application error | Log has error code and trace context | Query logs/trace with matching ID |
| Call across two services | Trace links client/server spans properly | Check parent/link and durations |
| Publish/consume message | Context follows async model | Verify consumer trace and job ID |
| Route with path parameter | Metric uses route template | No per-ID URL labels emitted |
| Send request with fake secret | Secret does not appear in logs/traces/metric labels | Scan authorized output/ingest |
| Enable debug in sensitive env | Does not bypass data policies | Check config and sample events |
| Collector/gateway temporarily disconnected | App does not hang indefinitely; telemetry alert fires | Fault injection + check drops/retries |
| Logs sent via stdout agent | Single record with proper metadata | No duplication from OTLP logs |
| App and Collector restart | Data resumes without excessive context loss | Test reconnect, bounded buffers |
| Worker deploys new version | Dashboard does not lose series due to uncontracted rename | Contract/migration test |
| Non-team member opens telemetry link | Denied or filtered by role | RBAC/tenant isolation test |
| Service has no traffic | Synthetic probe distinguishes quiet from broken pipeline | Telemetry health check |
| Backend lacks trace due to sampling | UI explains appropriately rather than claiming “no requests” | Test sampling policy |
| Upgrade template/SDK version | No duplicate telemetry or wrong names | Regression test |

**Note:** if the production profile samples below 100%, a test sending a single request **does not guarantee** its trace is kept. In test environments, use a controlled test sampling profile or collector-level verification signals to evaluate the pipeline.

### 15.2. Metadata Contract Testing

A simple test can verify at least:

~~~text
assert deployedService.serviceName == catalogEntity.name
assert deployedService.environment == deploymentTarget.environment
assert logs.haveRequiredFields()
assert logs.doNotContainKnownTestSecrets()
assert metrics.haveAllowedLabelsOnly()
assert metrics.useRouteTemplateInsteadOfRawIds()
assert traceServiceNameMatchesCatalog()
assert dashboardLinkExistsAndIsAuthorized()
assert telemetryPipelineHealthIsObservable()
~~~

This is criteria pseudocode, not an executable script. The Platform Team should provide verification tools or shared test libraries so teams do not have to build checks manually.

## 16. Preventing Duplicate Instrumentation and Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Providing templates without telemetry bootstrap | Each team hacks together loggers/SDKs | Build default profiles and initializers |
| Installing SDK without verifying backend ingest | Code exists without useful logs/traces | Post-deploy smoke test |
| Creating 3 loggers/exporters for one event | Duplicate logs, higher cost | One collection path per log source |
| Using `userId`, `traceId` as metric labels | Cardinality explosion | Allowlists, route templating, and testing |
| Printing raw SQL/request bodies in spans | PII/credential leaks | Minimal semantic attributes, sanitization |
| Leaving debug on indefinitely in production | High cost, data exposure risk | Log level profiles and change permissions |
| Reusing `service.name` across unrelated systems | Mixed dashboard/trace data | Naming + namespace/env/version |
| Setting `service.version` to ephemeral pod name | Cannot distinguish stable releases | Use build artifact/deployment version |
| Not propagating trace context across queues | Broken traces in async flows | Proper messaging instrumentation/links |
| Trusting `traceparent` as identity | Can be spoofed | Independent AuthN/AuthZ and trust boundaries |
| Tail sampling without grouping spans of a trace | Incomplete traces | Design tail sampler routing/scaling |
| Putting unbounded exporter retries in request path | Slow or failing applications | Bounded queues/timeouts and monitoring |
| Single Collector accepting all tenants without auth/routing | Mixed or leaked data across teams | Workload identity, routing, and RBAC |
| Creating dashboards without catalog links | Users do not know where to look | Service-scoped links and authorization |
| Alerting on CPU for all services regardless of impact | Alert fatigue | SLO/actionable conditions, owner/runbook |
| Treating best-effort logs/traces as immutable audits | Missing evidence due to sampling/drops | Dedicated business audit with proper guarantees |
| No owner for telemetry profiles | Hard to upgrade SDKs/collectors, drift | Versioning, ownership, review, and migration |

## 17. Sample Profile Configuration in the Service Catalog

One way to help an IDP scale is designing reusable **telemetry profiles**. A profile does not need to cover every backend detail, just enough to scaffold and verify.

~~~yaml
# Illustrative platform catalog pseudoconfiguration, not a fixed schema.
telemetryProfile:
  id: http-service-v2
  supportedActionTemplates:
    - service.http-api
    - service.grpc-api

  identity:
    from:
      - serviceCatalog
      - trustedDeploymentMetadata
    required:
      - service.name
      - service.namespace
      - service.version
      - deployment.environment.name

  logs:
    output: stdout
    format: json
    minLevelProduction: INFO
    traceCorrelation: enabled
    policy:
      rawRequestBody: forbidden
      secrets: forbidden

  metrics:
    httpServer: enabled
    requestDurationHistogram: enabled
    labels: [service, environment, routeTemplate, method, statusClass]
    forbiddenLabels: [userId, requestId, traceId, fullUrl]

  traces:
    httpServer: enabled
    httpClient: enabled
    databaseClient: enabled-if-supported
    messaging: enabled-if-supported
    propagation: [tracecontext]
    samplingProfile: environment-controlled

  transport:
    protocol: otlp
    collector: platform-managed
    credentials: workload-identity
    tls: required-where-remote

  discovery:
    dashboard: generated
    logsLink: generated
    tracesLink: generated
    runbookLink: required-for-production

  validation:
    telemetrySmokeTest: required
    cardinalityBudgetCheck: required
    secretLeakTest: required
    catalogOwnershipCheck: required
~~~

Labels like `enabled-if-supported` and `tls: required-where-remote` are **illustrative policy language**, not values directly understood by the OTel Collector. When building the real engine, include schema validation, clear error messages, and runtime-generated configurations.

### 17.1. Profile Versioning

If profile `http-service-v2` changes metric names or attributes, the platform needs:

- Changelogs and compatibility guidelines for dashboards/alerts.
- Ability to pin profile versions per service/template.
- SDK/Collector upgrade guides and support windows for older versions.
- Contract tests for signals and cardinality.
- Dashboard/query migrations when semantic conventions change.
- Mechanisms to track adoption rates and non-compliant services.

Never silently change `service.name` or key metric structures just by upgrading an instrumentation library.

## 18. Reviewing Design from User and Platform Team Perspectives

Before publishing a new golden path, answer:

1. **Do new services have usable logs/metrics/traces immediately after deploy?** Is actual ingest tested?
2. **Is metadata consistent between signals and the catalog?** What is the authoritative source for service/owner/env?
3. **Are logs structured with sufficient trace correlation?** Are unnecessary credentials and PII stripped?
4. **Do metrics have stable labels/cardinality budgets?** Are latency histograms, errors, and traffic appropriately covered?
5. **Do traces connect across critical protocols?** Can slow/failing requests be investigated despite sampling?
6. **How is the Collector managed and secured?** Are TLS/auth, quotas, retries, health, and isolation in place?
7. **Is there duplicate ingestion?** Especially between stdout logs and OTLP logs.
8. **Are retention and read permissions published per profile/environment?** Are outsiders blocked?
9. **Are dashboards, runbooks, and log/trace links in the catalog?** Are permissions valid upon opening?
10. **What does the application do when the telemetry backend fails?** Is overhead bounded and observability loss alerted?
11. **Who owns SDK/template/profile upgrades?** Are there regression tests and migration plans?
12. **Are SLOs and DX measured?** Can users self-diagnose incidents without asking the Platform Team?

### Hands-On Exercise: Observability for a Preview Environment

The platform team builds a **“Create preview environment for pull request”** golden path. Each preview has an HTTP API and a background worker, uses an isolated namespace, a 48-hour TTL, and test data. Design default observability:

**Scenario A — API returns 500:** a synthetic request triggers an API error. You need to see the error metric and structured log with error code/trace ID, and a trace showing the path to the database if sampled.

**Scenario B — Worker is stuck:** messages are consumed but processed slowly. Dashboards need queue age/depth, retries, and processing duration; traces can link to producer context instead of keeping a single span open for 20 minutes.

**Scenario C — Cardinality spike:** a developer attaches `pullRequestId` or full preview URLs to a metric label. The profile must block/warn via allowlists and cardinality tests, while logs/traces may retain the ID under access controls if truly needed for investigation.

**Scenario D — Collector failure:** the application still handles requests, but the backend receives no traces. The platform must have drop/retry metrics and separate pipeline alerts rather than claiming no user requests occurred just because dashboards are empty.

**Scenario E — Cross-team access:** a developer outside the service team opens the dashboard/logs of another preview. The API/observability backend must enforce RBAC/ABAC or tenant isolation rather than relying on URL obscurity.

Write a telemetry contract for the HTTP API and worker, propose Collector/agent configuration, metric label allowlists, log fields, trace propagation, dashboards, retention, and at least eight tests proving observability works **after deployment**, not just “exporter enabled.”

**Providing logs, metrics, and distributed traces by default is a platform capability, not repetitive work in every repository.** When an IDP packages instrumentation, transport, security, dashboards, and testing into golden paths, developers receive services that are **operable and diagnosable from day one**, while the Platform Team gets a clear contract to control costs, data, and observability quality at scale.
