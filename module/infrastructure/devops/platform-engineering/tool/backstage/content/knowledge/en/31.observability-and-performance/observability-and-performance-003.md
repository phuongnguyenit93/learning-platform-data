# Integrating Metrics or Tracing via Version-Supported Mechanisms

In the `DEVOPS_BACKSTAGE` module, the portal is a distributed application comprising a frontend, backend, Catalog, TechDocs, identity provider, and numerous plugins integrated with external systems. When the portal is slow or a plugin fails, looking solely at application logs is often insufficient to determine whether a request is slow in the frontend, Backstage backend, database, Kubernetes API, or CI/CD service. Metrics reveal trends and blast radius; tracing shows a request's path across components.

This lesson guides you on selecting an observability integration approach suited to your running Backstage version. The focus is on using telemetry mechanisms supported by the version or runtime, prioritizing OpenTelemetry for metrics and distributed tracing, exporting data via OpenTelemetry Collector, and connecting to existing observability backends. It also covers measuring Catalog/TechDocs/plugin flows, building dashboards and alerts, testing performance, protecting telemetry data, and verifying the integration after deployment.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish metrics, traces, and logs, and understand what questions each answers.
- Inspect Backstage, Node.js, and package versions to select compatible telemetry mechanisms.
- Distinguish observability APIs/services provided by a Backstage release from runtime-level instrumentation.
- Integrate the OpenTelemetry SDK into the Backstage backend using pre-load initialization before loading the application.
- Export metrics and traces via OTLP to an OpenTelemetry Collector.
- Create custom metrics and spans for plugins without depending on internal implementations.
- Measure request rate, error rate, latency, Catalog processing, TechDocs, and dependency calls.
- Build dashboards, SLIs/SLOs, and alerts with appropriate thresholds.
- Test sampling, context propagation, shutdown flush, and protection of sensitive data.

## 2. How Metrics, Tracing, and Logs Complement Each Other

| Telemetry type | Primary question | Example in Backstage |
|---|---|---|
| Metrics | How often does an issue happen? Is the trend rising or falling? | Request rate, p95 latency, 5xx rate, event loop lag, Catalog refresh failures |
| Traces | Which components did a specific request traverse and where was it slow? | Browser → Backstage backend → Catalog service → database or Kubernetes API |
| Logs | What happened at a specific moment in time? | Plugin timeout, Catalog processing error, permission denial, TechDocs publish failure |

Metrics are suited for dashboards and alerting because they aggregate over time. Traces break latency down span by span. Logs provide event details and error messages. Whenever possible, correlate logs with `trace_id` and `span_id` to pivot from a dashboard spike to a specific request.

### 2.1. Key Signals for a Developer Portal

- **Availability:** percentage of successful requests to the backend and critical routes.
- **Latency:** request processing duration, p50/p95/p99, and external dependency duration.
- **Traffic:** requests/second, session counts, or task volume by plugin.
- **Errors:** HTTP 4xx/5xx, timeouts, frontend exceptions, and background task failures.
- **Saturation:** CPU, memory, event loop delay, database pools, queues, and connection limits.
- **Freshness:** Catalog refresh lag, TechDocs build/publish lag, and data synchronization from providers.

Do not use a single "portal healthy" indicator to replace these signals. The backend may return 200 while Catalog data is stale; pages may render while a critical plugin continuously times out.

## 3. Identifying Version-Supported Observability Mechanisms

Backstage is distributed across many packages and evolves over time in its backend system, plugin APIs, frontend system, and configuration. Do not assume every version exposes the same built-in metrics service or tracing API. Before choosing an approach, verify the exact versions of your application and packages.

### 3.1. Version Inventory

In your Backstage repository, record:

- Versions of the Backstage app, backend, and relevant `@backstage/*` packages.
- Node.js version and how the backend is started in containers/CI.
- Which backend system is in use and how plugins are registered.
- Any observability/OpenTelemetry packages already present in the dependency tree.
- Your organization's current logging, health check, metrics endpoint, or tracing setup.
- Whether the runtime supports Node preloading via `--import` or an equivalent bootstrap mechanism.

Example dependency inspection commands:

```bash
node --version
yarn --version
yarn why @backstage/backend-defaults
yarn why @backstage/backend-plugin-api
yarn why @opentelemetry/api
yarn why @opentelemetry/sdk-node
```

If the workspace uses npm or pnpm, run the equivalent commands. Check `package.json`, the lockfile, and release notes for your exact version; do not upgrade a single OpenTelemetry package to a different major version from the rest of its suite.

### 3.2. Choosing an Integration Path

| Integration path | When to use | What to verify |
|---|---|---|
| Telemetry mechanism provided by your Backstage distribution/version | Your organization runs a Backstage version or internal platform with official metrics/tracing guidance | API/config schema, stability level, exporters, and compatibility for that exact release |
| OpenTelemetry SDK at Node runtime | Backend runs on Node.js and needs HTTP, database, or dependency call instrumentation | Node version, preload order, package compatibility, and OTLP endpoint |
| OpenTelemetry API in internal plugins | Business metrics/spans are needed for plugin operations | SDK/provider is initialized; API imports are public package exports |
| Instrumentation at ingress/service mesh | Network traffic measurement is needed without modifying the app | Trace context attachment capability, visibility limits, and lack of business spans |

If your version provides an official observability mechanism, prefer it and follow its migration guide. Otherwise, you can instrument the Node backend using the OpenTelemetry runtime. Do not invent a `coreServices.metrics` or `coreServices.tracing` or import private modules when your package/version does not publish those APIs.

### 3.3. Checking APIs Before Use

For any proposed package or service API:

1. Check the package version in the lockfile.
2. Read the documentation/release notes for that exact version.
3. Verify the API is part of the public package exports.
4. Check API stability/deprecation and peer dependencies.
5. Write a small test in staging before adopting it in shared plugins.

Config key names, backend extensions, and package exports can change between releases. Do not copy a configuration from another Backstage version and assume it is a stable contract.

## 4. Reference OpenTelemetry Architecture

A common architecture for the Backstage backend:

```mermaid
flowchart LR
    A[Browser / Frontend] --> B[Ingress / Gateway]
    B --> C[Backstage Backend on Node.js]
    C --> D[Catalog / TechDocs / Plugins]
    C --> E[Database / Git Provider / Kubernetes API]
    C --> F[OpenTelemetry SDK]
    F -->|OTLP metrics + traces| G[OpenTelemetry Collector]
    G --> H[Prometheus / Metrics backend]
    G --> I[Tempo / Jaeger / Trace backend]
    C --> J[Structured Logs]
    J --> K[Log backend]
```

Primary flow:

1. The SDK initializes providers for metrics and traces inside the Node process.
2. Instrumentation captures HTTP/database/dependency spans; plugins can add business metrics/spans.
3. The SDK exports telemetry via OTLP.
4. The OpenTelemetry Collector receives, batches, processes, and forwards data.
5. The metrics backend stores time series; the tracing backend stores traces; the log backend stores logs that can be linked to traces.
6. Dashboards and alerts consume metrics; detailed investigation uses traces and logs.

The Collector establishes a useful operational boundary: the application only needs to know the OTLP endpoint; sampling, routing, batching, and exporter configuration can be managed centrally. Do not have each plugin send directly to a different vendor if your organization already operates a telemetry gateway.

## 5. Integrating OpenTelemetry into the Backstage Backend

The example below illustrates a Node.js backend using the OpenTelemetry SDK and OTLP. This is a runtime integration approach, not a built-in Backstage core API present in every version.

### 5.1. Installing Compatible Packages

A commonly used package set:

```bash
yarn --cwd packages/backend add \
  @opentelemetry/api \
  @opentelemetry/sdk-node \
  @opentelemetry/auto-instrumentations-node \
  @opentelemetry/exporter-trace-otlp-http \
  @opentelemetry/exporter-metrics-otlp-http \
  @opentelemetry/sdk-metrics
```

Packages must use versions compatible with one another and with the Node.js runtime. Pin versions in the manifest/lockfile, check peer dependencies, and test on the exact production Node image. If your Backstage distribution already integrates OpenTelemetry, do not install a second SDK in the same process; two competing providers can prevent metrics/spans from exporting as expected.

### 5.2. Creating a Bootstrap File

Create a runtime file `otel-bootstrap.mjs` in the backend package or at a path packaged into the container:

```javascript
import { NodeSDK } from '@opentelemetry/sdk-node';
import { getNodeAutoInstrumentations } from '@opentelemetry/auto-instrumentations-node';
import { OTLPTraceExporter } from '@opentelemetry/exporter-trace-otlp-http';
import { OTLPMetricExporter } from '@opentelemetry/exporter-metrics-otlp-http';
import { PeriodicExportingMetricReader } from '@opentelemetry/sdk-metrics';

const sdk = new NodeSDK({
  traceExporter: new OTLPTraceExporter(),
  metricReader: new PeriodicExportingMetricReader({
    exporter: new OTLPMetricExporter(),
    exportIntervalMillis: 30000,
  }),
  instrumentations: [
    getNodeAutoInstrumentations({
      '@opentelemetry/instrumentation-fs': {
        enabled: false,
      },
    }),
  ],
});

sdk.start();

const shutdownTelemetry = async () => {
  try {
    await sdk.shutdown();
  } catch (error) {
    process.stderr.write(`OpenTelemetry shutdown failed: ${String(error)}\n`);
  }
};

process.once('SIGTERM', () => void shutdownTelemetry());
process.once('SIGINT', () => void shutdownTelemetry());
```

This code assumes the package versions support the imported exports. If your SDK version has a different API, consult the package documentation and matching examples; do not work around it by importing internal files. You can toggle individual instrumentations as needed to reduce overhead and avoid collecting unnecessary data.

### 5.3. Initializing Instrumentation Before the Application

Auto-instrumentation must be registered before HTTP/database libraries are loaded so it can patch the modules properly. A low-intrusion approach is Node preloading if your Node version/runtime supports it:

```bash
export NODE_OPTIONS="--import=/app/otel-bootstrap.mjs"
# Then run the image/workspace's existing backend start command.
```

In production containers, configure `NODE_OPTIONS` in the deployment environment or entrypoint; the path must exist inside the image. Verify `node --help` in the runtime supports `--import`. If your organization's Backstage launcher provides an official bootstrap hook, prefer the documented hook. Never place the telemetry bootstrap after the backend has already imported plugin modules.

### 5.4. Configuring Service Identity and the OTLP Endpoint

Example environment variables:

```bash
OTEL_SERVICE_NAME=backstage-backend
OTEL_RESOURCE_ATTRIBUTES=service.namespace=developer-platform,deployment.environment=production,service.version=1.25.0
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

The version value is only an example. `OTEL_SERVICE_NAME` should remain stable across replicas of the same service; `service.version` changes with each release. Never put tokens into resource attributes. If the Collector requires authentication or TLS, configure headers/CA/credentials per environment via your secret manager; do not transmit OTLP in plaintext over untrusted networks.

A 10% sampling rate is an example for normal traffic. Choose a ratio based on throughput, cost, and investigation needs. Head sampling can drop error traces before the outcome is known; if retaining error traces is required, consider tail sampling at the Collector and test Collector memory/capacity.

## 6. Configuring the OpenTelemetry Collector

The Collector receives OTLP, batches data, and forwards traces to the trace backend and metrics to a Prometheus exporter. Conceptual configuration example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  prometheus:
    endpoint: 0.0.0.0:9464
  otlp/tempo:
    endpoint: tempo.observability.svc:4317
    tls:
      ca_file: /etc/otel/certs/ca.crt

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/tempo]
```

Endpoints and TLS CAs must match the actual trace backend. Collector component names and configuration can change across Collector releases; validate the config with the exact binary/container version before deploying. In production, add a memory limiter, appropriate retry/queue settings, health checks, resource limits, and network protections so the receiver endpoint cannot be accessed outside its intended scope.

Prometheus can scrape the Collector's exporter endpoint:

```yaml
scrape_configs:
  - job_name: otel-collector
    static_configs:
      - targets: ['otel-collector.observability.svc:9464']
```

The scrape endpoint should only be exposed inside a controlled observability network. Never expose receiver/metrics ports to the Internet.

## 7. Creating Custom Metrics for Backstage Plugins

Auto-instrumentation measures infrastructure and common library activity. Business plugins still need metrics meaningful to operators, such as entity lookup counts or provider sync durations.

### 7.1. Counters and Histograms

Example using the OpenTelemetry API inside a backend plugin:

```typescript
import { metrics } from '@opentelemetry/api';
import { performance } from 'node:perf_hooks';

const meter = metrics.getMeter('backstage.plugin.catalog-extension');

const lookupCounter = meter.createCounter('catalog_lookup', {
  description: 'Number of catalog lookups performed by the plugin',
});

const lookupDuration = meter.createHistogram('catalog_lookup_duration_seconds', {
  description: 'Duration of catalog lookup operations',
  unit: 's',
});

export async function lookupEntity(entityRef: string) {
  const startedAt = performance.now();
  let result = 'success';

  try {
    return await catalogClient.getEntityByRef(entityRef);
  } catch (error) {
    result = 'error';
    throw error;
  } finally {
    lookupCounter.add(1, { result });
    lookupDuration.record((performance.now() - startedAt) / 1000, {
      result,
      operation: 'entity_lookup',
    });
  }
}
```

Illustrative example; `catalogClient` is a plugin-supplied dependency. The Metric API creates no-op instruments if a provider is not configured, so verify the SDK/provider has initialized before testing whether metrics are exported.

### 7.2. Choosing Low-Cardinality Labels

Prefer labels such as:

- `plugin`: catalog, techdocs, kubernetes.
- `operation`: entity_lookup, docs_render, cluster_query.
- `result`: success, error, timeout.
- `status_class`: 2xx, 4xx, 5xx.

Do not use `user_id`, email, token, raw URL, request ID, or arbitrary entity names as metric labels. These values can generate millions of time series, inflate costs, and risk leaking data. When specific request/entity identifiers are needed, use access-controlled traces/logs with appropriate retention.

### 7.3. Stable Metric Naming

- Counters typically use a `_total` suffix or follow the backend's naming convention.
- Durations should be measured in seconds using histograms so percentiles can be calculated.
- Metric names should describe unit and behavior; do not embed release numbers in metric names.
- Document metric names, units, labels, and owners.
- Do not create a new metric for every entity or route when a bounded categorical label can be used.

Exporters may normalize metric/label names when translating OTLP to Prometheus. Inspect the actual `/metrics` endpoint so dashboards and queries use exact names.

## 8. Adding Tracing for Plugins and Dependency Calls

Tracing breaks an operation down into spans with parent-child relationships. Auto-instrumentation can create spans for HTTP clients/servers and supported libraries; plugins should add business spans for steps not automatically instrumented.

```typescript
import {
  SpanStatusCode,
  trace,
} from '@opentelemetry/api';

const tracer = trace.getTracer('backstage.plugin.catalog-extension');

export async function refreshEntity(entityRef: string) {
  return tracer.startActiveSpan('catalog.refresh_entity', async span => {
    span.setAttribute('catalog.entity.kind', 'Component');
    span.setAttribute('catalog.operation', 'refresh');

    try {
      const entity = await catalogClient.getEntityByRef(entityRef);
      const result = await providerClient.refresh(entity);
      span.setAttribute('catalog.refresh.result', 'success');
      return result;
    } catch (error) {
      span.recordException(error as Error);
      span.setStatus({ code: SpanStatusCode.ERROR });
      throw error;
    } finally {
      span.end();
    }
  });
}
```

Do not write tokens, emails, Secret contents, or customer payloads into span attributes. If `entityRef` could reveal sensitive information or create high cardinality in the trace backend, consider recording only kind/operation and using trace IDs to correlate investigations. Place span boundaries around meaningful operations; avoid creating spans for tiny loop iterations.

### 8.1. Context Propagation

W3C Trace Context uses `traceparent` and `tracestate` headers to propagate context across compliant services. When Backstage calls a Git provider, Kubernetes API, or internal service, verify instrumentation injects/extracts context and downstream preserves headers. Some external providers do not return trace context; in those cases, the trace may terminate at the outbound request span.

Do not blindly forward all browser headers to external systems. Forward only allowed headers through proxies/gateways and prevent external clients from controlling sampling/baggage in ways that could be abused.

### 8.2. Correlating Logs with Traces

Structured logs should include `trace_id`, `span_id`, `service.name`, plugin/operation, and internal request ID if policy allows. If your Backstage version's logging framework does not automatically inject trace context, add correlation via a logger wrapper or supported instrumentation; do not patch private logger internals. Avoid repeating the same stack trace across every span/log if it causes data explosion.

## 9. Metrics to Monitor in Backstage

| Area | Metrics/Signals | Used to detect |
|---|---|---|
| HTTP backend | Request count, duration histogram, 4xx/5xx, in-flight | Slow APIs or rising errors |
| Node runtime | CPU, RSS/heap, GC pauses, event loop delay | Saturation, memory leaks, or event loop blocking |
| Database | Query duration, pool active/idle/wait, connection errors | Slow queries, pool exhaustion, or DB unavailability |
| Catalog | Entity refresh duration, processing errors, ingestion backlog, stale age | Catalog not updating or processor errors |
| TechDocs | Generate/publish duration, failure count, serving 404/5xx | Docs build/publish/serve errors |
| Kubernetes plugin | Cluster API latency, timeouts, forbidden/error counts | RBAC/network/provider issues |
| Git/CI integrations | Provider request latency, rate limits, auth errors | API quota or credential issues |
| Frontend | Page load, route transitions, JS exceptions, failed chunks | Slow UX or broken bundles |
| Identity | Login failures, session errors, permission denials | Auth/config regressions |

Not every plugin emits all of these metrics out of the box. Use this as an inventory checklist: use built-in metrics if your version/plugin provides them, add custom instrumentation where needed, and clearly mark which metrics are custom. Do not assume Catalog/TechDocs expose identical metric names across releases.

## 10. SLIs, SLOs, and Dashboards

A portal should define SLIs around critical user journeys, not just process health.

Examples:

| SLI | Definition | Illustrative SLO |
|---|---|---|
| Backend availability | Percentage of requests to core APIs not returning server errors | 99.9% monthly |
| API latency | p95 latency of critical Catalog query requests | Under 500 ms during normal operating hours |
| Catalog freshness | Percentage of source entities refreshed within the defined SLA | 95% of source entities automatically refreshed within 30 minutes |
| TechDocs availability | Percentage of successful documentation read requests | 99.9% |
| Login success | Percentage of valid logins completed | Aligned with the organization's identity SLO |

These thresholds are illustrative conversation starters; measure a baseline, group by user journey, and agree on targets with service owners. Do not apply the same latency threshold to every route, as large Catalog queries and static docs pages have different characteristics.

### 10.1. Minimum Dashboard

An overview dashboard should include:

1. Backend availability and error rate.
2. Request rate and p50/p95/p99 latency.
3. CPU, memory, event loop lag, and restart count.
4. Database pool usage, query latency, and connection failures.
5. Catalog refresh/processing backlog and age of stale entities.
6. TechDocs build/publish failures and serving errors.
7. Plugin dependency latency, timeouts, and rate limits.
8. Frontend JS exceptions, page loads, and failed asset requests.
9. Trace exemplars or links from metrics to corresponding traces.

### 10.2. PromQL Examples

Using the custom metric from the earlier example, PromQL can calculate the error ratio:

```promql
sum(rate(catalog_lookup_total{result="error"}[5m]))
/
clamp_min(sum(rate(catalog_lookup_total[5m])), 1)
```

Estimating p95 duration from a histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(catalog_lookup_duration_seconds_bucket[5m])
  )
)
```

Final metric names depend on the exporter and naming normalization. Inspect the Prometheus endpoint before writing queries; do not assume `_bucket` or label names if the exporter transforms them.

## 11. Alerting and Incident Triage

Alerts should reflect developer impact and include actionable steps.

| Alert | Example condition | First action |
|---|---|---|
| Backstage backend error rate high | 5xx ratio exceeds threshold over consecutive windows | Check error traces, recent releases, and dependency status |
| API latency degraded | p95 exceeds SLO for 10 minutes | Inspect span breakdown, DB pool, and outbound calls |
| Catalog refresh stale | Stale entity ratio exceeds threshold | Check processors, source providers, and scheduler backlog |
| TechDocs publish failures | Multiple consecutive publish failures | Check CI, publisher identity, and storage |
| Event loop lag high | Delay exceeds steady-state threshold | Check CPU-bound tasks, GC, and synchronous work |
| Collector export failures | Rising queue/retry/drops | Check Collector capacity and downstream backends |

Avoid alerting on brief, non-impactful spikes. Use multi-window or sustained conditions, separate warnings from page-worthy incidents, and embed runbook links in alerts.

### 11.1. Investigating a Slow Request

1. Use the dashboard to identify the affected route/plugin and when latency spiked.
2. Pick a high-latency exemplar/trace.
3. Identify the dominant span: backend processing, DB, Git provider, or Kubernetes API.
4. Open structured logs using the trace ID.
5. Compare against recent releases/config changes and the baseline.
6. Choose a remediation: roll back, reduce concurrency, scale capacity, or fix a query/dependency.
7. Verify the SLI recovers and document the root cause.

## 12. Performance Measurement and Bottleneck Isolation

Metrics and traces pinpoint bottlenecks before optimization. A practical workflow:

### 12.1. Establishing a Baseline

- Record app/plugin versions, Node image, and config.
- Use the same dataset/fixtures with an entity count close to production.
- Run a warm-up before measuring.
- Measure p50/p95/p99, throughput, error rate, CPU, memory, and DB pool.
- Separate cold start from steady state.
- Repeat across multiple runs and document the test environment.

### 12.2. Distinguishing CPU, I/O, and Dependency Bottlenecks

| Symptom | Likely cause | How to verify |
|---|---|---|
| High CPU, high event loop delay, long internal spans | CPU-bound or synchronous blocking | CPU profile, flame graph, look for large JSON transforms/serialization |
| Low CPU but slow requests, long outbound spans | Slow I/O or dependency | Check Git/Kubernetes/identity API latency and timeouts |
| High DB pool wait, long query spans | Slow queries or pool exhaustion | Query plans, connection pool, and lock waits |
| Continuously growing heap, rising GC pauses | Memory leak or unbounded cache | Heap snapshot, allocation profile, and cache cardinality |
| Only one plugin is slow | Plugin-specific dependency/logic | Compare spans/metrics by plugin and operation |

Do not immediately scale up replicas when latency rises. If the bottleneck is the database or an external rate limit, adding replicas can increase load and worsen the incident.

### 12.3. Controlled Load Testing

You can use a load-testing tool like k6 or an internal tool. Select appropriate endpoints and user flows, use a minimally scoped test token, and never run destructive tests against production. Cap VUs/rate, set a duration, monitor error budgets, and abort automatically if the backend/DB hits hard thresholds.

Simple k6 example for an authenticated Catalog API in staging:

```javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  vus: 5,
  duration: '2m',
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<800'],
  },
};

export default function () {
  const response = http.get(
    `${__ENV.BACKSTAGE_URL}/api/catalog/entities/by-query?filter=kind=component`,
    {
      headers: {
        Authorization: `Bearer ${__ENV.BACKSTAGE_TEST_TOKEN}`,
      },
    },
  );

  check(response, {
    'catalog query returns 200': res => res.status === 200,
  });
  sleep(1);
}
```

Endpoints and filters may vary by Catalog API version and auth setup. Use only a dedicated test token; never hardcode tokens in scripts, source control, or test results. Start with low load and ramp up within approved capacity.

## 13. Sampling, Cardinality, and Telemetry Cost

Observability carries CPU, memory, network, storage, and operational costs. Increasing telemetry without limits can slow down the very system being observed.

### 13.1. Trace Sampling

- Head sampling decides early in the SDK; simple and reduces traffic.
- Parent-based sampling honors the sampling decision of the parent trace.
- Tail sampling at the Collector can retain traces based on status/latency, but requires buffering and capacity.
- Keep higher sampling rates in staging or canary releases when investigating.
- Verify trace context across proxies and service meshes.

Sampling policies must be consistent across the architecture. If an upstream service does not sample but a downstream service starts a new trace anyway, traces can fragment. If every service samples independently, trace graphs can miss spans.

### 13.2. Metric Cardinality

Every unique combination of labels creates a time series. Unbounded label values such as entity IDs, user emails, request IDs, or full URLs cause cardinality to explode. Use enums or bounded value groups; keep detailed identifiers in policy-controlled traces and logs.

### 13.3. Retention and Data Governance

- Metrics are generally retained longer than detailed traces; choose retention by purpose.
- Traces can contain URLs, headers, or exceptions; scrub sensitive data.
- Do not capture request/response bodies by default.
- Never include access tokens, cookies, authorization headers, passwords, or Secrets in telemetry.
- Restrict who can view traces/logs and audit access per policy.
- Maintain retention/deletion policies matching organizational and legal requirements.

## 14. Protecting Telemetry Endpoints and Credentials

- Expose the OTLP receiver only on internal networks or behind an authenticated gateway.
- Enable TLS/mTLS between the backend, Collector, and exporters when crossing trust boundaries.
- Use workload identity/secret managers for credentials; never commit tokens to YAML.
- Restrict egress from the Backstage backend to the Collector and necessary dependencies.
- Protect Prometheus scrape endpoints from public access.
- Segregate telemetry by environment/tenant when isolation is required.
- Do not allow frontend browsers to send telemetry directly to unauthenticated internal endpoints.
- Apply rate limits and payload size limits at the collector/gateway.

Frontend browser telemetry is a separate integration path: it requires evaluating consent/privacy, CORS, CSP, sampling, user identifiers, and browser transmission behavior. Do not attempt to enable browser instrumentation by reusing the backend's Node SDK.

## 15. Testing the Telemetry Integration

### 15.1. Startup Verification

1. Confirm the Node runtime picks up the preload/bootstrap file.
2. Confirm the SDK initializes once per process.
3. Verify the backend still starts and passes health checks when the Collector is temporarily unavailable under the retry policy.
4. Confirm there are no duplicate provider or instrumentation registration errors.

### 15.2. Metrics Verification

- Send both successful and failing Catalog requests in staging.
- Confirm counters increment with the expected labels.
- Confirm histograms record observations and buckets.
- Verify metrics appear in the Collector/Prometheus.
- Confirm no label contains user IDs, entity IDs, or arbitrary URLs.

### 15.3. Tracing Verification

- Call a route that makes a dependency call.
- Confirm both server and outbound spans appear.
- Confirm parent-child relationships and continuous trace IDs.
- Trigger a controlled test error to verify span status `ERROR` and safe exception recording.
- Confirm traces can be opened from a dashboard/exemplar or searched by service/operation.

### 15.4. Shutdown and Disconnect Testing

- Send `SIGTERM` in staging and confirm the SDK flushes/shuts down within the grace period before the process exits.
- Temporarily disconnect the Collector and observe retry/queue/drop behavior.
- Restore the Collector and confirm exporting resumes.
- Ensure telemetry failures do not fail business requests when the architecture defines telemetry as best-effort.
- Configure timeouts and queue limits so memory does not fill up when downstream telemetry is disconnected.

## 16. Runbook When Metrics or Traces Do Not Appear

### A. Neither Metrics Nor Traces Appear

1. Confirm the correct process has `NODE_OPTIONS`/bootstrap set.
2. Check that the bootstrap path exists inside the container.
3. Review startup logs for import/exporter errors.
4. Confirm the SDK initializes only once and providers register before app modules load.
5. Check the OTLP endpoint, protocol, DNS, TLS, and network policy.
6. Inspect the Collector receiver/pipeline and downstream exporters.

### B. Traces Appear, Metrics Do Not

1. Inspect `PeriodicExportingMetricReader` and the metric exporter.
2. Confirm custom metrics are recorded after provider initialization.
3. Check the Collector metrics pipeline and Prometheus exporter.
4. Check scrape targets, the `/metrics` endpoint, and metric name normalization.
5. Check exporter logs for temporality/aggregation/version mismatch errors.

### C. Metrics Appear, Traces Are Broken

1. Verify auto-instrumentation loads before the libraries being instrumented.
2. Check W3C `traceparent` across proxies and outbound clients.
3. Check sampling decisions and parent-based policies.
4. Verify whether downstream supports trace context.
5. Add custom spans at plugin boundaries if a dependency is not auto-instrumented.

### D. Telemetry Increases Load or Leaks Data

1. Reduce sampling or disable unnecessary instrumentations.
2. Remove high-cardinality labels and scrub sensitive attributes.
3. Bound batch/queue sizes and check Collector capacity.
4. Disable capturing sensitive bodies/headers.
5. Audit access policies, retention, and logs.
6. If any credential was exposed, revoke/rotate it and follow the incident response procedure.

## 17. Lab: Measuring Catalog Entity Lookup Latency

### Context

Developers report that entity pages occasionally load slowly. The team suspects the Catalog extension plugin spends significant time calling the backend and database, but lacks evidence to separate internal processing time from dependency wait time.

### Step 1 — Environment Setup

1. Use Backstage staging running the same plugin/version as production.
2. Configure the OpenTelemetry bootstrap and Collector per compatible guidance.
3. Set `OTEL_SERVICE_NAME=backstage-backend` and resource attributes for staging.
4. Confirm metrics and traces reach the observability backend.

### Step 2 — Add Metrics

1. Create counter `catalog_lookup_total` with label `result`.
2. Create histogram `catalog_lookup_duration_seconds`.
3. Use only bounded labels `result` and `operation`.
4. Confirm the metrics increment on both successful and failed lookups.

### Step 3 — Add Trace Spans

1. Create span `catalog.refresh_entity` around the business operation.
2. Allow auto-instrumentation to create HTTP/database spans where supported.
3. Record status/errors and span duration.
4. Confirm no tokens or sensitive payloads appear in attributes.

### Step 4 — Establish a Baseline

1. Run the same request suite under low load.
2. Record p50/p95/p99, error ratio, CPU, heap, and DB pool metrics.
3. Save representative traces for fast and slow requests.

### Step 5 — Introduce a Controlled Bottleneck

In staging, add artificial delay to a mock dependency or use a high-latency test service. Do not inject delay into production dependencies. Re-run the same load and confirm the histogram increases and traces show the outbound span dominating execution time.

### Step 6 — Restore and Sign Off

1. Remove the artificial delay.
2. Confirm metrics and traces return to baseline.
3. Create dashboard panels and alerts for latency and errors.
4. Write a runbook linking alerts to trace queries and dependency owners.
5. Document package versions, sampling policy, and dashboard URLs in internal release notes.

### Completion Criteria

| Item | Evidence |
|---|---|
| Version compatibility | Package/runtime versions and API paths documented |
| SDK initialization | Bootstrap runs before Backstage backend with a single active provider |
| Metrics | Counters/histograms exported and queryable |
| Tracing | Traces include server, plugin, and dependency spans appropriately |
| Correlation | Trace IDs link to structured logs |
| Performance | Baseline and delayed test runs are quantitatively differentiated |
| Security | No tokens/PII; endpoints restricted and TLS configured |
| Resilience | Collector unavailability does not crash business flows; shutdown flush verified |

## 18. Common Mistakes

- **Assuming all Backstage versions share the same metrics/tracing service:** APIs and config vary across releases.
- **Initializing the SDK after importing backend/plugins:** auto-instrumentation misses already-loaded modules.
- **Installing two OpenTelemetry SDKs/providers:** telemetry duplicates or fails to export consistently.
- **Instrumenting only HTTP:** critical business spans and dependencies are missed.
- **Using entity/user/request IDs as metric labels:** cardinality and costs spike sharply.
- **Recording tokens/headers/bodies in spans:** leaks credentials and sensitive data.
- **Setting sampling too low without a plan to retain error traces:** makes rare incidents hard to investigate.
- **Exposing OTLP/Prometheus endpoints publicly:** creates an attack surface and leaks metadata.
- **Failing to flush on shutdown:** loses final telemetry during rollouts/restarts.
- **Alerting solely on process health:** misses stale Catalogs or failing critical plugins.
- **Adding replicas before finding the bottleneck:** can overload the DB or upstream providers further.
- **Treating populated dashboards as done:** does not prove metrics are accurate, traces are contiguous, or access is secure.

## 19. Pre-Production Observability Checklist

### Compatibility and Bootstrap

- [ ] Backstage, Node.js, and OpenTelemetry package versions verified.
- [ ] Integration path is supported by the current version or runtime.
- [ ] No private services/APIs assumed to be public contracts.
- [ ] SDK/bootstrap runs before backend/plugin modules load.
- [ ] Only one provider/SDK owner exists in the process.

### Metrics and Tracing

- [ ] Request rate, error rate, latency, and saturation are covered.
- [ ] Business metrics exist for Catalog/TechDocs/critical plugins.
- [ ] Spans exist for critical operations and dependencies.
- [ ] Context propagation and sampling have been tested.
- [ ] Label cardinality and metric naming are governed.
- [ ] Logs include trace correlation where supported by the version.

### Collector and Operations

- [ ] OTLP endpoints are protected by network policy and TLS/auth as needed.
- [ ] Collector has batching, queue/retry, resource limits, and health checks.
- [ ] Prometheus/trace backends have appropriate retention and capacity.
- [ ] Dashboards, SLIs/SLOs, alerts, and runbooks are in place.
- [ ] Shutdown flush and Collector outages have been tested.

### Security and Privacy

- [ ] Tokens, cookies, passwords, Secrets, and sensitive bodies are not captured.
- [ ] PII and high-cardinality identifiers are not used as metric labels.
- [ ] Access to dashboards/logs/traces is controlled and audited.
- [ ] Browser telemetry undergoes separate privacy/CORS/CSP review if enabled.

Metrics and tracing move Backstage from "seems slow" to concrete evidence about requests, dependencies, and failing components. Start by verifying version-supported mechanisms, initializing instrumentation in the right order, shipping telemetry through the Collector, and adding business metrics and spans at plugin boundaries. When dashboards, traces, logs, and SLOs align with user behavior, platform teams can catch regressions early, optimize the true bottlenecks, and operate the portal safely.
