# Reviewing an OpenTelemetry Design for Quality, Performance, and Security

Integrating OpenTelemetry into a Java/Spring Boot application does not end when traces appear on a dashboard. A sound design must emit meaningful telemetry, preserve cross-service relationships, avoid slowing down the critical path, control costs, and protect data. These goals interact: adding attributes can aid diagnostics yet raise cardinality; increasing sampling can improve visibility yet raise ingest volume; enabling debug logging can speed up troubleshooting yet leak sensitive payloads.

This hands-on exercise places the learner in the role of reviewer for an ordering system consisting of Java/Spring Boot services, the Java Agent or SDK, an OpenTelemetry Collector, and backends. The task is to gather evidence, uncover issues, assess risk levels, propose fixes, and verify that the revised design satisfies quality, performance, and security criteria.

## 1. Review Objectives and Scope

After this exercise, learners can:

- Map the flow of traces, metrics, and logs from applications to backends.
- Identify which component owns instrumentation and the SDK inside each JVM.
- Audit Resources, span names, attributes, metric instruments, and log correlation.
- Evaluate sampling, cardinality, histogram buckets, batching, memory, and export overhead.
- Spot sensitive data, insecure connections, and unclear access controls.
- Classify findings by severity and supporting evidence.
- Propose fixes that can be reviewed, tested, and rolled back.
- Write a decision report with owners, acceptance criteria, and residual risks.

The scope covers OpenTelemetry design for Java/Spring Boot applications and the Collector. The exercise does not require deploying a specific backend; all example endpoints and data are hypothetical for practicing reviews.

## 2. System Scenario

An e-commerce system has three services:

| Service | Role | Technology |
|---|---|---|
| `checkout-service` | Receives order requests and orchestrates | Java 21, Spring Boot |
| `inventory-service` | Checks and reserves inventory | Java 21, Spring Boot |
| `payment-service` | Authorizes payment | Java 21, Spring Boot |

The services call each other over HTTP. Applications send telemetry to an OpenTelemetry Collector gateway in the `observability` namespace. The Collector forwards data to storage platforms for traces, metrics, and logs.

~~~mermaid
flowchart LR
    U[Client] --> C[checkout-service]
    C --> I[inventory-service]
    C --> P[payment-service]
    C -->|OTLP| G[Collector gateway]
    I -->|OTLP| G
    P -->|OTLP| G
    G --> T[Traces backend]
    G --> M[Metrics backend]
    G --> L[Logs backend]
~~~

Operational questions that must be answered:

1. Which services did an order request traverse, and where did it stop?
2. What are the processing times for checkout, inventory, and payment?
3. Are payment errors tied to a downstream dependency or internal service logic?
4. Which release version and environment produced an error?
5. During an incident, can operators link logs to traces without putting personal data into metrics?

## 3. Initial Design Under Review

The implementation team submitted an initial design. The snippets below are abbreviated to highlight issues; do not use them verbatim as production configurations.

### 3.1. Application Configuration

~~~bash
OTEL_SERVICE_NAME=checkout-service-pod-7d8f9c
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=prod,service.version=latest
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_TRACES_SAMPLER=always_on
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20example-placeholder-not-a-secret
~~~

Simultaneously, the application:

- Loads the OpenTelemetry Java Agent via `-javaagent`.
- Initializes another `OpenTelemetrySdk` inside Spring configuration.
- Creates custom spans in the service layer.
- Records `request.id`, `user.id`, email, and raw URL in metric attributes for convenient dashboard filtering.
- Logs the request body on errors for debugging.

### 3.2. Custom Span Implementation

~~~java
Span span = tracer.spanBuilder("POST " + request.getRequestURI())
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("user.email", request.getUserEmail());
    span.setAttribute("request.id", request.getRequestId());
    span.setAttribute("order.id", request.getOrderId());
    return checkout();
} catch (RuntimeException error) {
    span.setAttribute("exception.message", error.getMessage());
    throw error;
} finally {
    span.end();
}
~~~

### 3.3. Collector Configuration

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  debug:
    verbosity: detailed
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [debug, otlp/backend]
    metrics:
      receivers: [otlp]
      exporters: [debug, otlp/backend]
    logs:
      receivers: [otlp]
      exporters: [debug, otlp/backend]
~~~

The initial design does not specify:

- Who owns the SDK and Resource configuration.
- How workloads authenticate when sending OTLP.
- Redaction processors, batching, memory limits, and queue policies.
- Metric `View`s, histogram boundaries, and cardinality budgets.
- Sampling policies across services.
- Access controls, retention, and data deletion procedures.
- Pre-rollout testing and rollback procedures.

## 4. Repeatable Review Workflow

Do not begin by editing individual config lines immediately. A reviewer must first understand objectives, gather evidence, and establish component boundaries.

~~~mermaid
flowchart TD
    A[1. Define goals and SLOs] --> B[2. Map telemetry paths]
    B --> C[3. Gather config and runtime evidence]
    C --> D[4. Assess quality]
    D --> E[5. Assess performance and cost]
    E --> F[6. Assess security and data]
    F --> G[7. Rank findings]
    G --> H[8. Propose fixes and tests]
    H --> I[9. Canary and verify]
    I --> J[10. Acceptance decision]
~~~

### Step 1: Define Goals and SLOs

Document operational requirements, such as:

- 99% of checkout requests complete within 800 ms.
- Failures calling inventory or payment must be visible in traces.
- Error logs must link to traces without containing credentials or personal data.
- The Collector must not noticeably increase request latency.
- Metrics and traces ingest costs remain within the team's budget.

SLOs must have clear measurement definitions. For example, a latency SLO requires agreeing on start/end points, routes, request types, and timeout handling. Do not judge instrumentation quality without knowing which questions it must answer.

### Step 2: Map Telemetry Paths

Diagram the path for each signal individually:

| Signal | Source | Processing Path | Destination |
|---|---|---|---|
| Traces | Java Agent and custom spans | OTLP receiver → processors → traces exporter | Trace backend |
| Metrics | Java Agent, SDK, or Micrometer bridge | OTLP receiver → processors → metrics exporter | Metrics backend |
| Logs | Logging framework/bridge | OTLP receiver → processors → logs exporter | Log backend |

Confirm endpoints, protocols, ports, TLS termination, authenticators, processor order, and exporters at every hop. A service might send directly to a gateway, through a sidecar, or through an agent proxy; never guess topology solely from endpoint names.

### Step 3: Gather Evidence

At minimum, the reviewer needs:

- Versions of JDK, Spring Boot, Java Agent, OpenTelemetry API/SDK, and Collector.
- How the SDK is initialized and which component owns exporters.
- Final Resources emitted on traces, metrics, and logs.
- One synthetic trace traversing all three services.
- One request duration metric and one request count metric.
- One log record carrying trace context.
- Rendered Collector config and the actual running distribution version.
- Export failures, dropped points, queue pressure, CPU, memory, and payload volumes.
- Data classification, access, retention, and redaction policies.

Do not ask for real secrets during a review. Simply verify where secrets are sourced, who can read them, and how rotation works.

## 5. Assessing Telemetry Quality

Quality answers the question: is the data accurate, semantically complete, consistent, and correlatable?

### 5.1. SDK Ownership and Duplicate Instrumentation

The initial design loads the Java Agent while also creating an `OpenTelemetrySdk` inside the same JVM. This is a red flag requiring investigation. Two SDKs/providers can have differing Resources, samplers, exporters, and lifecycles; auto-instrumentation may emit spans duplicating custom instrumentation.

The reviewer must establish:

- Does the Java Agent or the application own the SDK runtime?
- Does custom instrumentation use the same `OpenTelemetry` instance?
- Does a Spring Boot starter auto-configure a provider?
- Does a Micrometer bridge export the same metric twice?
- Are multiple OTLP exporters sending the same signal?

Select one clear SDK ownership model. If the Java Agent manages the SDK, use the API supported by the agent to create custom spans. If the application owns the SDK, configure agents/starters so no unintended second SDK path is created.

### 5.2. Resource Identity

In the initial design, `service.name` embeds the Pod name, causing every replica to appear as a distinct service. The value `service.version=latest` fails to identify any concrete release.

A Resource contract should mandate:

| Attribute | Expected Value | Verification Method |
|---|---|---|
| `service.name` | Logical service name, stable across replicas | Compare Resources across multiple Pods |
| `service.namespace` | Logical group per taxonomy | Cross-check service catalog |
| `service.version` | Running build/release version | Cross-check release metadata |
| `service.instance.id` | Process/instance ID | Distinct per instance, stable over lifecycle |
| `deployment.environment.name` | Standard `development`, `staging`, or `production` | Check value across all three signals |
| `k8s.namespace.name` | Kubernetes namespace | Cross-check Pod metadata |

Never add request ID, user ID, or order ID to Resource. Resource describes the telemetry source, not individual requests.

### 5.3. Span Names and Parent-Child Relationships

Span names must describe operations with a stable value set. Names like `POST /orders/12345` or `POST /orders/98765` proliferate per request. Use route templates such as `POST /orders/{orderId}` or business operation names such as `order.authorize`.

Verify:

- Server spans represent inbound requests.
- Client spans wrap outbound HTTP calls.
- Downstream server spans share the trace ID and have valid parent relationships.
- Custom spans wrap exact operations and always end.
- Errors are recorded with appropriate status/events without placing sensitive raw exception messages in attributes.
- Span names contain no IDs or user-supplied inputs.

Standardized custom span example:

~~~java
Span span = tracer.spanBuilder("order.validate").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("order.operation", "validate");
    return validateOrder();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

`order.operation` is only an illustrative attribute; use keys from the team's agreed schema. Exception recording must control contents to avoid storing personal data or secrets in messages or stack context.

### 5.4. Context Propagation

A distributed trace must propagate trace context across HTTP clients/servers and async boundaries. The reviewer should run a synthetic request and confirm:

1. `checkout-service` creates a server span.
2. The inventory call creates a client span.
3. `inventory-service` creates a server span with the same trace ID.
4. The payment call continues the trace context.
5. Logs in each service carry matching trace ID/span ID when written inside active contexts.

If a trace splits into independent traces, check the W3C Trace Context propagator, HTTP instrumentation, executor/thread contexts, and messaging instrumentation. Never synthesize trace IDs from request IDs.

### 5.5. Metric Semantics

Select instruments by meaning:

| Question | Suitable Instrument | Example |
|---|---|---|
| How many requests? | Counter | `app.checkout.requests` |
| How many requests currently in progress? | UpDownCounter or Observable Gauge per semantics | `app.checkout.active_requests` |
| How long did requests take? | Histogram | `http.server.request.duration` or schema-defined app metric |
| Current queue depth? | Observable Gauge | `app.inventory.queue.depth` |

Duration metrics need consistent units—typically seconds under current semantic conventions. Histogram boundaries should reflect SLOs and real distributions. If the SLO is 800 ms, having a boundary at `0.8` seconds makes calculating compliance ratios clearer.

### 5.6. Log Correlation

Log records need the right Resource and trace context when emitted inside an active span. You do not need to insert raw trace IDs into every metric. Verify logging bridge/MDC integration for your exact Java Agent or starter version; never assume every logging framework correlates automatically.

Log bodies should contain standardized operational details such as `payment.authorization.failed`, error categories, or error codes. Avoid request bodies, Authorization headers, emails, and SQL parameters.

## 6. Assessing Performance and Cost

Performance must be measured on representative workloads. Overhead cannot be concluded solely from configuration or span counts.

### 6.1. Sampling

`always_on` retains every created trace, which can inflate CPU, network, Collector memory, and backend ingest. Conversely, aggressive downsampling can drop traces needed for troubleshooting.

The reviewer must specify:

- Expected trace rate per service and environment.
- Head sampling versus tail sampling.
- How services preserve consistent trace decisions.
- Whether errors or latency outliers must be preferentially kept.
- Whether tail samplers have sufficient memory, decision wait windows, and routing affinity.
- Impact on trace completeness and exemplars.

Example proportional head sampling in the Java SDK:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

This example retains roughly 10% of traces by trace ID ratio while respecting parent decisions per the selected sampler. It does not guarantee retaining all error traces. If keeping error or slow traces is required, evaluate tail sampling at the Collector; spans of the same trace must route to the same sampling decision point with adequate resources for the decision window.

### 6.2. Metric Cardinality

Placing `request.id`, `user.id`, email, order ID, and raw URLs into metric attributes creates massive combinations. Metrics backends can spawn thousands or millions of unintended series.

Replace them with dimensions from bounded sets:

- `http.route` using route templates.
- `http.request.method` using finite HTTP methods.
- `http.response.status_code` using status codes.
- `outcome` using `success`, `failure`, `timeout`.
- `deployment.environment.name` using a consistent taxonomy.

Traces and logs may retain select correlation IDs under proper policies and access controls; never promote them into metric dimensions.

### 6.3. Histogram Bucket Budget

For an explicit histogram with `B` boundaries, each data point holds `B+1` bucket counts. Adding boundaries enlarges data point payloads. When backends convert to Prometheus classic histograms, each bucket can become a separate time series.

Evaluate:

- Are boundaries aligned with SLOs and key alert thresholds?
- Are there excessive buckets in ranges that serve no operational decision?
- Do services sharing metric semantics use compatible boundaries?
- Does the backend store OTLP histograms natively or convert them to Prometheus classic/native histograms?
- Do total data points and attributes stay within budget?

Do not pick the maximum number of buckets arbitrarily. Base boundaries on latency distributions and required queries.

### 6.4. Processors, Batching, and Memory

The Collector should configure an appropriate memory limiter and batch processor. `batch` reduces export calls by grouping data points; it does not reduce cardinality or per-histogram bucket counts.

Illustrative configuration:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s
    send_batch_size: 512
    send_batch_max_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

This example must be combined with your deployment's full receivers/exporters and verified against your Collector distribution/version. `send_batch_max_size` caps element counts in a batch, not byte size. Measure actual request sizes, export latency, queue pressure, and backend ingest.

### 6.5. Measuring Overhead

Run the same workload in at least two modes:

1. Instrumentation disabled or equivalent baseline.
2. Instrumentation enabled with the target production configuration.

Compare:

| Metric | Baseline | With OTel | Delta |
|---|---:|---:|---:|
| p50 request latency | Measured | Measured | Computed from measurements |
| p95 request latency | Measured | Measured | Computed from measurements |
| p99 request latency | Measured | Measured | Computed from measurements |
| Process CPU | Measured | Measured | Computed from measurements |
| Heap/GC pressure | Measured | Measured | Computed from measurements |
| Export bytes/second | N/A or baseline | Measured | Computed from measurements |
| Collector CPU/memory | Baseline | Measured | Computed from measurements |
| Dropped telemetry | Measured | Measured | Must stay within acceptable threshold |

Never insert fabricated numbers into reports. Repeat benchmarks with representative concurrency and request mixes, documenting hardware, JDK, agent/SDK version, sampling, exporters, and Collector resources.

## 7. Assessing Security and Data Policies

Security requires inspecting data from the source through transport, Collector, backend, and operational logs.

### 7.1. Data Classification

| Class | Examples | Rule |
|---|---|---|
| Technical | HTTP method, route template, status, service version | Collect per schema |
| Internal operational | Cluster, namespace, queue name, error category | Access restricted to operational need |
| Confidential business | Order reference, tenant metadata, payment outcome | Purpose-bound, minimized, and access-controlled |
| Personal data | Email, phone, user identity, contextual IP | Avoid collecting or process under approved policy |
| Secret/restricted | Passwords, tokens, API keys, cookies, private keys | Never record into telemetry |

### 7.2. Auditing Risky Fields

The initial design contains:

- `user.email` in spans.
- `request.id` and `user.id` in metric attributes.
- Raw URLs containing path identifiers.
- Request bodies in error logs.
- Authorization tokens in OTLP headers.
- `detailed` debug exporter capable of printing full payloads.

These items must be resolved before production. Collector redaction cannot prevent sensitive data from crossing the network or appearing in logs upstream of processors. Preventing instrumentation from emitting prohibited fields is the first line of defense.

### 7.3. TLS, mTLS, and Authentication

Production OTLP endpoints require TLS. Clients must verify the Collector's CA and hostname. With mTLS, the Collector verifies client certificates against a trusted CA. Receivers can also require authenticators for bearer tokens or credentials via supported extensions.

Example Java Agent using OTLP gRPC over TLS/mTLS:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
~~~

Certificate/key files must be mounted from a Secret/secret manager with restricted read permissions and rotation. Never put private keys or tokens into Git, container images, or logs. If bearer tokens are required, inject them from Secrets and verify the receiver authenticator is genuinely enabled.

### 7.4. Debug Exporter and Log Exposure

The `debug` exporter with `verbosity: detailed` can print span attributes, log bodies, and metric data points to stdout/stderr. If Collector logs are forwarded to a shared logging platform, payloads may be replicated to places with broader read permissions.

In production:

- Do not leave the `debug` exporter permanently enabled without explicit justification and limits.
- Redact before any exporter branch capable of logging payloads.
- Limit signals, replicas, verbosity, and activation duration.
- Restrict read permissions on Collector logs.
- Turn off debug mode after investigation.

### 7.5. Access, Tenants, and Retention

Define who can view traces/logs containing business data, who manages retention, and who can export or share data. In multi-tenant setups, do not route solely based on an unverified client-supplied `tenant.id`.

Retention must be set by signal and purpose. If a secret is discovered to have been ingested, deleting the attribute in the current pipeline does not purge data already stored in backends, indexes, archives, or backups. You need an incident response process to rotate credentials and purge copies per policy.

## 8. Findings Table for the Initial Design

The table below illustrates how to document findings. Severities must be confirmed against actual exposure and organizational standards.

| ID | Category | Finding | Suggested Severity | Impact |
|---|---|---|---|---|
| Q-01 | Quality | Java Agent and programmatic SDK both own runtime | High | Duplicate telemetry; inconsistent Resource/sampler/exporter |
| Q-02 | Quality | `service.name` varies per Pod and version is `latest` | High | Cannot group services or identify releases |
| Q-03 | Quality | Span name contains raw URL; context propagation unverified | Medium/High | Span name cardinality and broken traces |
| P-01 | Performance | Request/user IDs and raw URLs used as metric dimensions | Critical/High | Series explosion, inflated ingest and storage |
| P-02 | Performance | `always_on` with no volume budget | High | Elevated CPU, network, and backend costs |
| P-03 | Performance | Histogram, collection, and export budgets undefined | Medium | Payloads and memory may exceed estimates |
| S-01 | Security | Plaintext OTLP and insecure backend exporter | Critical across untrusted networks | Risk of eavesdropping or data tampering |
| S-02 | Security | Static token declared in configuration | Critical if real token committed/logged | Credential exposure and difficult rotation |
| S-03 | Security | Email, request body, and exception message in telemetry | High/Critical by data class | Personal/business data leakage |
| S-04 | Security | Detailed debug across all signals | High | Sensitive payloads appear in Collector logs |
| G-01 | Governance | Missing owner, retention, access, and rollback plans | Medium/High | Hard to govern changes and respond to incidents |

### 8.1. Severity Classification

| Level | Meaning | Action |
|---|---|---|
| Critical | Secrets/prohibited data exposed or unprotected endpoint across unsafe trust boundaries | Block rollout or handle immediately via incident process |
| High | Fault likely to break key observability, incur major costs, or widen attack surface | Fix before production or expanded canary |
| Medium | Meaningful impact with temporary mitigations available | Assign owner and deadline in release plan |
| Low | Clarity or maintainability improvement | Log in backlog and track |

Do not assign Critical automatically just because a pattern appears in an example. Verify whether the endpoint is public, whether the token is a placeholder or real credential, whether data flows to production, and what backend/log retention applies.

## 9. Proposed Revised Design

The target design should assign clear responsibilities:

- Either Java Agent or SDK/starter owns the instrumentation runtime per a documented decision.
- Applications create custom spans with stable names and approved attributes.
- Resource identity comes from release/deployment metadata.
- Metrics use finite dimensions and SLO-aligned histogram boundaries.
- Sampling has an owner and budget.
- OTLP to Collector uses TLS/mTLS and receiver authentication.
- Collector enforces memory limiter, redaction, batching, and export routing.
- Backends enforce access control, tenant isolation, and retention.
- CI includes resource contracts, policy tests, and integration tests.

~~~mermaid
flowchart LR
    A[Spring Boot services] -->|OTLP TLS / mTLS| B[Collector receiver]
    B --> C[Memory limiter]
    C --> D[Redaction / policy]
    D --> E[Batch]
    E --> F[Signal exporters]
    F --> G[Traces backend]
    F --> H[Metrics backend]
    F --> I[Logs backend]
    J[CI policy and integration tests] --> A
    J --> B
~~~

## 10. Revised Application Configuration

### 10.1. Stable Resource

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production
~~~

Service name remains identical across replicas. Instance identity can come from runtime detectors or deployment metadata per policy. Version comes from the build/release instead of `latest`.

### 10.2. Choosing One SDK Owner

If using the Java Agent, do not manually instantiate a second provider/exporter outside the design. Custom instrumentation uses APIs supported by the agent without creating another global SDK. If the application owns the SDK, centralize exporter, Resource, sampler, reader, and shutdown setup in application configuration.

### 10.3. OTLP Endpoint and TLS

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
~~~

If the receiver requires a token alongside mTLS, inject headers from a Kubernetes Secret or secret manager per deployment mechanism. Never commit real values. Verify the endpoint hostname matches the server certificate's SAN.

### 10.4. Sampling and Metric Dimensions

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

This rate is only an illustrative test value; choose based on volume, SLOs, investigation needs, and budget. Metrics retain bounded dimensions such as route template, method, status, or outcome; omit request, user, and trace IDs.

## 11. Revised Collector Configuration

The following example illustrates an mTLS gRPC receiver, memory limiter, redaction for known attributes, batching, and TLS export to the backend. Combine with appropriate auth extensions, receivers/exporters, and the schema of your running Collector distribution/version.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otelcol/tls/server.crt
          key_file: /etc/otelcol/tls/server.key
          client_ca_file: /etc/otelcol/client-ca/ca.crt

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  attributes/redact:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
  batch:
    timeout: 5s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  otlp/backend:
    endpoint: telemetry-backend.observability.svc:4317
    tls:
      ca_file: /etc/otelcol/backend-ca/ca.crt

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [otlp/backend]
~~~

Notes when reviewing this example:

- `client_ca_file` and server cert/key provide receiver mTLS; verify Collector version behavior with test clients both with and without certificates.
- Exporter TLS is configured independently of receiver TLS.
- The `attributes` processor deletes only declared attribute keys; it does not automatically scrub log record bodies, nested payloads, or exception messages. Prevent those at instrumentation or use a `transform` processor matching your Collector version, then test with synthetic markers.
- Collector redaction is an additional defense layer. Instrumentation must not emit prohibited data in the first place.
- `memory_limiter` should appear early in the pipeline, with limits grounded in actual container memory limits.
- `send_batch_max_size` caps element counts, not bytes.
- If receiver bearer/OIDC authentication is required, declare the matching extension present in the binary and validate schema/version.

## 12. Post-Fix Verification Plan

A fix is accepted only with evidence. Divide tests into layers:

| Test | Input/Data | Verification Target |
|---|---|---|
| Resource contract | Start each service | Service name/version/environment accurate and consistent across all three signals |
| Trace integration | Checkout request calling inventory and payment | Shared trace ID, accurate span hierarchy, and route templates |
| Error path | Simulated payment failure | Accurate span status/error category without leaking exception payloads |
| Metric contract | Record known request counts/durations | Accurate instrument, unit, count/sum/buckets, and attributes |
| Cardinality test | Send many distinct request IDs | Series do not multiply by request ID |
| Log correlation | Log inside active span | Log records carry trace/span context where integration supports it |
| TLS/mTLS | Valid client vs. missing/invalid certificate | Valid clients accepted; invalid clients rejected |
| Auth test | Valid, expired, and wrong-audience tokens | Receiver enforces policy properly |
| Redaction test | Synthetic markers in attributes/bodies | Prohibited markers absent from exporter output |
| Load test | Representative workload | Latency, CPU, memory, queues, and export bytes stay within budget |
| Upgrade test | Target agent/SDK/Collector versions | No schema regressions or out-of-budget dropped data |

Unit tests for the SDK can use in-memory readers/exporters. Integration tests must run the real Java Agent or Spring Boot context with a test Collector instance. Never use production backends to test sensitive data.

## 13. Acceptance Criteria

Before expanding rollout, the reviewer and owner must agree on measurable criteria:

### Quality

- All services carry schema-compliant `service.name`, version, and environment.
- A synthetic request produces a trace spanning checkout, inventory, and payment.
- Span names are stable; parent-child links and statuses are accurate.
- Metric names, units, attributes, and histogram boundaries meet SLOs.
- Logs carry correlation context per the chosen integration.
- No duplicate spans/metrics arise from overlapping SDK ownership.

### Performance

- Sampling rates and tail-sampling policies have owners, targets, and budgets.
- Metric cardinality fits within the agreed budget.
- Histogram buckets match SLOs and backend representations.
- p95/p99 overhead, CPU, heap/GC, Collector memory, and export bytes are measured.
- No dropped telemetry exceeds acceptable thresholds.
- Collector queues/retries and backend ingest have dashboards and alerts.

### Security

- Production OTLP is protected by TLS; mTLS/auth are tested if required by policy.
- No tokens, passwords, cookies, private keys, or sensitive request bodies appear in telemetry.
- Redaction tests pass upstream of exporter branches.
- Secrets come from secret managers/Kubernetes Secrets with read restrictions and rotation.
- Debug exporter is not permanently active outside approved policies.
- Backend access, tenant isolation, and retention have designated owners.

### Operations and Governance

- Owners are assigned for agent/SDK, Resource schema, Collector pipelines, and data policies.
- Version matrix is pinned with release notes reviewed.
- Configs are managed as code with auditability.
- Canary, rollback, and incident procedures exist.
- Runtime config post-rollout matches desired config.

## 14. Sample Review Report

Each finding should cite evidence and concrete actions. Avoid vague remarks like "improve observability" without specifying location, impact, and verification steps.

~~~text
REVIEW ID:
SERVICE:
REVIEWER:
DATE:
AGENT / SDK / SPRING BOOT / COLLECTOR VERSIONS:
SCOPE:

DECISION:
  ACCEPT
  ACCEPT WITH ACTIONS
  BLOCK

FINDING:
  ID:
  CATEGORY: QUALITY | PERFORMANCE | SECURITY | GOVERNANCE
  SEVERITY: CRITICAL | HIGH | MEDIUM | LOW
  EVIDENCE:
  IMPACT:
  RECOMMENDATION:
  OWNER:
  DUE DATE:
  VALIDATION:

MEASUREMENTS:
  BASELINE:
  INSTRUMENTED:
  SAMPLING:
  CARDINALITY:
  EXPORT VOLUME:
  COLLECTOR CPU / MEMORY:
  DROPPED TELEMETRY:

RESIDUAL RISKS:
ROLLBACK PLAN:
ACCEPTANCE EVIDENCE:
~~~

A strong finding can be verified independently. Example:

~~~text
ID: P-01
CATEGORY: PERFORMANCE
SEVERITY: HIGH
EVIDENCE: Metric app.checkout.requests includes request.id in data point attributes.
IMPACT: Every request can spawn a new series, inflating ingest and storage.
RECOMMENDATION: Remove request.id from metric dimensions; keep correlation IDs in traces/logs per policy.
OWNER: checkout-service team
VALIDATION: Send 10,000 requests with distinct IDs; series count does not grow with request count.
~~~

## 15. Group Review Exercise

Divide into three roles:

- **Application owner:** explains instrumentation, Resource, span/metric/log schemas, and SDK lifecycle.
- **Platform/SRE reviewer:** explains Collector topology, sampling, batching, capacity, and export paths.
- **Security/data reviewer:** classifies data, verifies TLS/auth, redaction, access, and retention.

Each group performs:

1. Read the initial design and mark items lacking evidence.
2. Select the three highest-impact findings.
3. Write down the evidence needed to confirm each finding.
4. Propose the smallest fix satisfying requirements.
5. Design a test proving the fix works.
6. Document residual risks and issue a decision: ACCEPT, ACCEPT WITH ACTIONS, or BLOCK.

Do not judge a review by finding count. A good review uncovers high-impact risks, articulates impact, and defines clear validation criteria.

## 16. Challenge Questions

1. If both the Java Agent and programmatic SDK initialize, how do you prove telemetry is duplicated or Resources differ?
2. Why should `service.name` exclude Pod names or versions?
3. When should request IDs stay in spans/logs while being excluded from metric attributes?
4. Does head sampling guarantee retaining all error traces? When is tail sampling needed?
5. Why does adding histogram boundaries enlarge payloads without necessarily increasing OTLP series counts?
6. How are paths handled differently when OTLP HTTP uses a shared endpoint versus signal-specific endpoints?
7. Why does Collector redaction not replace preventing secrets at instrumentation?
8. How do you prove mTLS genuinely requires and validates client certificates?
9. Where besides the Collector itself can the `debug` exporter expose data?
10. If in-memory tests pass yet metrics are absent in the backend, which layers should you investigate next?
11. How do you detect runtime config drift from Git?
12. When changing semantic conventions or metric names, what backward-compatibility plan is needed?

## 17. Final Decision Checklist

- [ ] Observability objectives and SLOs are defined.
- [ ] Paths for traces, metrics, and logs are mapped.
- [ ] SDK owner within each JVM is clear.
- [ ] Resource schema is stable and unified.
- [ ] Span names, attributes, and context propagation are accurate.
- [ ] Metrics have appropriate instruments, units, dimensions, and boundaries.
- [ ] Sampling has a defined policy and budget.
- [ ] Overhead is measured under representative load.
- [ ] Collector has appropriate memory, batching, and export policies.
- [ ] OTLP transport, TLS/mTLS, and authentication are verified.
- [ ] Secrets and personal data do not appear in telemetry.
- [ ] Redaction is tested upstream of exporter branches.
- [ ] Backend access, tenants, and retention have owners.
- [ ] Versions/configs are pinned, reviewed, and audited.
- [ ] Canary, rollback, and incident response plans exist.
- [ ] Findings have owners, deadlines, and validation evidence.

## 18. Review Conclusion Principles

An OpenTelemetry design should only be accepted when telemetry answers the right operational questions, overhead is measured within budget, and data is protected end-to-end. Quality depends on SDK ownership, Resource identity, span hierarchy, context propagation, metric semantics, and log correlation. Performance depends on sampling, cardinality, histogram resolution, collection frequency, batching, queues, and Collector capacity. Security depends on data minimization, source redaction, TLS/mTLS, authentication, secret lifecycle, access control, and retention.

Reviewers must document findings, evidence, impact, severity, owners, remediations, and validation tests. Major changes should go through canary rollouts, compare against baselines, and include rollback plans. A config that looks valid does not prove end-to-end telemetry works; only test results and runtime measurements validate a design under real conditions.

## References

- [OpenTelemetry Java SDK](https://opentelemetry.io/docs/languages/java/sdk/)
- [OpenTelemetry Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry security](https://opentelemetry.io/docs/security/)
