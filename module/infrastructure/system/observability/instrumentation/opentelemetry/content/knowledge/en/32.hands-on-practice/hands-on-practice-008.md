# Building a Collector Pipeline for Normalization, Filtering, and Redaction

This hands-on lab builds an OpenTelemetry Collector pipeline for a Java/Spring Boot application. The pipeline receives traces, metrics, and logs over OTLP; normalizes Resource attributes so all signals share the same service identity; filters out unnecessary spans/log records such as health checks; deletes attributes that risk exposing sensitive data; and inspects processed output before sending to a backend.

The goal is to create an explainable and verifiable processing path. Normalization makes data easy to group and query. Filtering reduces noise and ingest costs. Redaction reduces the risk of leaking tokens, cookies, emails, or SQL statements containing literals outside application boundaries. Each action requires a clear policy so diagnostic data or SLI/SLO signals are not accidentally dropped.

## Expected Outcomes

After this lab, learners can:

- Configure an OTLP receiver for gRPC and HTTP.
- Normalize Resource attributes across traces, metrics, and logs.
- Distinguish Resource attributes from span, log, and datapoint attributes.
- Filter health check telemetry using intentional conditions.
- Remove sensitive attributes using the `attributes` processor.
- Mask a simple log body pattern using the `transform` processor and understand regex limitations.
- Order processors appropriately.
- Inspect post-processing output with the `debug` exporter.
- Confirm that SLI/SLO metrics are not unintentionally filtered.
- Move the test pipeline to a real backend with TLS, authentication, and reviewed policies.

## Lab Architecture

In the lab, the Java Agent/SDK sends OTLP to the Collector. The Collector normalizes Resources, strips sensitive attributes, filters health telemetry, and batches data before the `debug` exporter displays the results.

~~~mermaid
flowchart LR
    A[Spring Boot + Java Agent] -->|OTLP gRPC/HTTP| B[OTLP Receiver]
    B --> C[Memory limiter]
    C --> D[Resource normalization]
    D --> E[Attribute redaction]
    E --> F[Filter health noise]
    F --> G[Batch]
    G --> H[Debug exporter]
~~~

This is a lab-environment pipeline. When moving to production, replace the `debug` exporter with a backend exporter and enable TLS/authentication. Do not leave `detailed` debug output enabled long-term, as it may print sensitive payloads.

## Environment Setup

Requirements:

- A Java runtime compatible with the Spring Boot application.
- OpenTelemetry Java Agent or OpenTelemetry SDK configured.
- Docker or a Collector binary to run the Collector.
- OpenTelemetry Collector Contrib distribution containing the required processors.
- An application HTTP endpoint to generate test requests.
- Somewhere to observe output, such as the Collector terminal.

Use an organization-tested Collector Contrib version and pin its version/image digest. Do not use the `latest` tag in production pipelines because components and schemas can change across releases.

Create a lab directory and a configuration file named `collector.yaml`. Create files only inside your practice workspace; this guide illustrates configuration contents and does not ask you to alter existing production configuration files.

## Step 1: Identifying Data to Normalize and Remove

Before writing configuration, draft a policy table. Example for an ordering service in a staging environment:

| Data Type | Attribute or Condition | Action | Reason |
| --- | --- | --- | --- |
| Resource | `service.namespace` | Upsert to `commerce` | Group services by domain. |
| Resource | `deployment.environment.name` | Upsert to `staging` in lab | Distinguish environments. |
| Span attributes | `http.request.header.authorization` | Delete | Keep bearer tokens out of traces. |
| Span/log attributes | `http.request.header.cookie` | Delete | Cookies may contain session identifiers. |
| Span/log attributes | `user.email` | Delete | Strip PII from telemetry. |
| Span attributes | `db.statement` or `db.query.text` | Delete or sanitize at source | SQL may contain sensitive literals. |
| Traces | `http.route` equals `/actuator/health` | Drop per policy | Reduce probe trace noise. |
| Logs | `event.name` equals `health.check` | Drop per policy | Reduce repetitive health check logs. |
| Metrics | SLI/SLO and saturation metrics | Keep | Preserve core alerting data. |

Attribute names must match the exact keys emitted by your application/agent. Semantic Conventions evolve across instrumentation versions; inspect actual output before applying policies. If the producer uses a different name, update the policy to match the running schema rather than blindly adding numerous aliases.

Do not delete Trace ID, Span ID, `service.name`, `http.route`, or `exception.type` merely to shrink payloads. These fields are often required for correlation and diagnostics. If sensitive data appears in bodies, stack traces, or custom attributes, define dedicated policies; deleting one attribute does not automatically scrub every place that data appears.

## Step 2: Configuring the OTLP Receiver and Processors

Use the configuration below as a starting point for the lab. Processors are ordered as: memory limiter, Resource normalization, sensitive attribute deletion, health telemetry filtering, and then batching.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128

  resource/normalize:
    attributes:
      - key: service.namespace
        value: commerce
        action: upsert
      - key: deployment.environment.name
        value: staging
        action: upsert

  attributes/redact:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: db.statement
        action: delete
      - key: db.query.text
        action: delete

  filter/drop-health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/actuator/health"'
    logs:
      log_record:
        - 'attributes["event.name"] == "health.check"'

  batch:
    send_batch_size: 512
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/normalize, attributes/redact, filter/drop-health, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, resource/normalize, attributes/redact, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, resource/normalize, attributes/redact, filter/drop-health, batch]
      exporters: [debug]
~~~

Key points:

- The OTLP receiver opens both gRPC 4317 and HTTP 4318 on the lab network.
- The `resource` processor inserts or updates `service.namespace` and `deployment.environment.name`.
- The `attributes` processor deletes the listed sensitive keys.
- The `filter` processor applies only to `traces` and `logs` in this example; metrics are not health-filtered.
- The `batch` processor groups items before export.
- The `debug` exporter prints post-processor data for verification.

Values like 512 MiB and batch size 512 are lab settings only. Production must be sized according to container memory limits, throughput, payload sizes, and pipeline count. For a gateway receiving multiple services, do not hardcode the same `service.namespace` or environment across all sources if values must remain service-specific. You can standardize around workload-supplied Resource attributes and upsert defaults only when missing.

## Step 3: Understanding the Scope of Each Processor

### Resource Processor

The `resource` processor operates on Resource attributes—metadata describing the entity producing telemetry. For example, `service.name`, `service.namespace`, `service.version`, and `deployment.environment.name` normally belong to Resource.

Use the `resource` processor when you need to:

- Add missing namespace or environment attributes.
- Standardize Resource values per policy.
- Strip prohibited Resource attributes before leaving the boundary.
- Keep service identity consistent across traces, metrics, and logs.

Do not use the `resource` processor as a substitute for span attributes or log attributes. To delete `user.email` from individual spans or log records, use the `attributes` processor or an appropriate `transform` processor.

### Attributes Processor

The `attributes` processor operates on signal attributes per component configuration. In the example, the `delete` action removes sensitive keys with exact name matches. You can use `upsert` to normalize a non-sensitive attribute or `hash` when permitted by policy and risk-assessed.

Hashing is not equivalent to absolute anonymization. Emails, phone numbers, or IDs from small domains can be reversed via dictionary attacks if hashed without an appropriate secret salt. For personal data unneeded for diagnostics, deletion is usually safer than keeping hashes.

This processor does not automatically scan arbitrary strings inside log bodies, exception messages, SQL literals, stack traces, or nested JSON strings. Therefore, distinguish structured attribute deletion from free-form content redaction.

### Filter Processor

The `filter` processor drops spans/records matching a condition. It does not mask a single field; it drops the entire matched item. Use filters for noise that can be safely discarded such as health probes, not to hide tokens or emails.

Filter conditions should rely on stable attributes. Do not drop all spans with `ERROR` status or all `WARN`/`ERROR` logs merely to cut costs; doing so can erase critical investigative data.

### Batch Processor

Batching groups multiple telemetry items into export requests. It reduces network requests, but it is not a redaction tool, does not guarantee durable persistence, and does not replace retries/queues. Place `batch` after normalization/filtering processors to avoid batching data already known to be unwanted.

## Step 4: Redacting Free-Form Log Bodies

The `attributes` processor removes only listed attribute keys. If an application writes a log body as a string like:

~~~text
login failed for user=demo password=hunter2
~~~

deleting `user.email` does not scrub the password inside the body. There are three layers of defense:

1. Best: never log secrets or PII in the application in the first place.
2. For structured fields: use structured logging and delete the exact attribute at the Collector.
3. For string bodies: use a `transform`/redaction processor tested against real samples, while maintaining sanitization policies at the source.

Optional example using the `transform` processor to replace a simple query-style pattern in log bodies:

~~~yaml
processors:
  transform/redact-body:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - replace_pattern(body, "password=[^& ]+", "password=[REDACTED]")
~~~

This illustrates matching strings formatted as `password=value`. It is not a universal filter for JSON, URL encoding, multiline stack traces, or all log formats. Regexes can miss variants or corrupt valid content. Test with positive and negative sample sets before deploying; do not treat this regex as your sole security boundary.

If adding this processor to the main configuration, place it in the `logs` pipeline after the receiver and before the exporter—ideally after `attributes/redact` and before `filter/batch`. The `transform` component must exist in your running Collector distribution. Validate configuration with the exact binary/version.

## Step 5: Running the Collector in the Lab

If using Docker, mount `collector.yaml` read-only and pin the chosen image version. Example Linux/macOS command:

~~~bash
docker run --rm \
  -p 4317:4317 \
  -p 4318:4318 \
  -v "$PWD/collector.yaml:/etc/otelcol-contrib/config.yaml:ro" \
  otel/opentelemetry-collector-contrib:<tested-version> \
  --config=/etc/otelcol-contrib/config.yaml
~~~

Replace `<tested-version>` with a tested tag; do not use the placeholder literally. If running on Windows PowerShell, adjust the mount path syntax for Docker Desktop and the current directory. Read startup logs to confirm the Collector loaded the receiver, processors, exporter, and all three pipelines.

If the configuration has errors, the Collector usually reports missing components, invalid fields, or processor initialization failures. Do not ignore startup errors and proceed to test the application; first confirm the right distribution and config were loaded.

## Step 6: Configuring the Java Agent to Send OTLP

When the application runs on the same host as the Collector, the Java Agent can send OTLP/HTTP to `localhost` port 4318:

~~~bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging,service.version=1.0.0

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

If the application runs in another container, `localhost` refers to the application container, not the Collector. Use the Collector's DNS/service name on the Docker network or Kubernetes Service, such as `http://otel-collector.observability.svc:4318`.

If using OTLP/gRPC, configure the corresponding protocol and port. Do not send HTTP/protobuf to a receiver with only gRPC enabled. Check JVM exporter logs if receiver `accepted` counts do not rise.

In this lab, the `resource` processor upserts `environment` to `staging`. In production, avoid hardcoding `staging` in shared configurations; manage environment per deployment and avoid overwriting accurate metadata provided by individual workloads.

## Step 7: Generating Test Data

Send a normal business request and a health check request. For instance, if the application exposes corresponding endpoints:

~~~bash
curl http://localhost:8080/api/orders
curl http://localhost:8080/actuator/health
~~~

Create test logs with synthetic fields to verify redaction. Use synthetic data only:

~~~json
{
  "message": "test request",
  "user.email": "alice@example.test",
  "http.request.header.authorization": "Bearer fake-token",
  "http.request.header.cookie": "SESSION=fake-session",
  "http.route": "/api/orders"
}
~~~

Create another sample log body with a fake password to test the transform if body redaction is enabled. Never use real tokens, cookies, or user data in the lab.

If the app lacks sample endpoints, use a demo service emitting server spans and log records, or create manual spans/logs in a test harness. The goal is to generate all fields requiring verification rather than depending on one specific endpoint.

## Step 8: Verifying Post-Processing Output

With `debug` exporter `verbosity: basic`, inspect Collector output. Confirm:

- Resource has `service.namespace=commerce`.
- Resource has `deployment.environment.name=staging` in the lab.
- Service name and version remain true to source.
- Attributes `authorization`, `cookie`, `user.email`, and `db.statement` are absent.
- Business span `/api/orders` still appears.
- Span `/actuator/health` is dropped per policy.
- Log event `health.check` is dropped per policy.
- Metrics still appear because the `metrics` pipeline does not use `filter/drop-health`.
- Trace ID, Span ID, status, and necessary exception attributes remain intact.

Verification table:

| Input Data | Expected Result | Verdict |
| --- | --- | --- |
| Business span with `http.route=/api/orders` | Exported | PASS if present in debug output. |
| Health span with `http.route=/actuator/health` | Filtered out | PASS if absent. |
| Log with `event.name=health.check` | Filtered out | PASS if absent. |
| Span/log with `authorization` or `cookie` | Key deleted | PASS if value absent from output. |
| Span/log with `user.email` | Key deleted | PASS if value absent from output. |
| Resource missing environment | Upserted to `staging` in lab | PASS if output Resource has the value. |
| SLI/SLO metric | Retained | PASS if still present. |
| Log body with `password=value` | Replaced only if body transform enabled and pattern matches | PASS if fake string is redacted. |

If output does not match, verify the pipeline loaded the right file, receiver and exporter match signals, attribute keys are spelled properly, and processors are wired into the pipeline. Do not conclude redaction succeeded merely because summary output hides attributes; use an appropriate debug verbosity in the lab with synthetic data to verify accurately.

## Step 9: Checking Processor Ordering

Processor order can change the result:

~~~text
receiver
  -> memory_limiter
  -> resource normalization
  -> attribute redaction
  -> filter
  -> optional body transform
  -> batch
  -> exporter
~~~

Guidelines:

- Place `memory_limiter` early to control memory pressure.
- Normalize Resource before downstream processors rely on Resource attributes.
- Redact before any exporter or fan-out branch that can send data outward.
- Filter after keys used as filter conditions are established.
- Batch near the exporter to group processed data.
- If multiple exporters exist, ensure all branches receive redacted data.

If creating multiple pipelines or connectors, inspect every path. Redacting in one pipeline does not protect another pipeline receiving data directly from the receiver. Do not attach a `debug` exporter on an unredacted branch.

## Step 10: Checking Both Resource and Signal Attributes

Sensitive data can reside in many places:

| Location | Examples | Controls |
| --- | --- | --- |
| Resource attributes | Environment-specific cloud/resource labels, custom deployment metadata | `resource` processor and source policies. |
| Span attributes | Headers, URL queries, user/email, SQL statements | `attributes`/`transform` processors and instrumentation config. |
| Span events | Exception messages, custom event attributes | Sanitize in code and inspect event payloads. |
| Log attributes | `user.email`, cookies, request headers | `attributes`/`transform` processors. |
| Log body | Text strings, JSON strings, stack traces | Structured logging, source sanitization, or tested transforms. |
| Metric datapoint attributes | User ID, tenant ID, request ID | Delete sensitive dimensions and control cardinality. |

The `attributes` processor in this example deletes explicitly declared keys; it does not automatically detect variations like `Authorization`, `authorization_header`, or nested payloads. Inventory actual attribute keys, test variants, and keep policies synchronized with producers.

## Step 11: Ensuring Critical Data Is Not Lost

Both filtering and redaction can drop needed information if configured too broadly. Before applying, confirm:

- Error spans are not filtered out simply because a route is missing from an allowlist.
- Status, `exception.type`, or trace context needed for diagnostics are not deleted.
- SLI/SLO metrics are not filtered out alongside health spans.
- `service.name`, `service.version`, or environment are not removed.
- Metric types, units, temporality, or histogram aggregations are unaltered.
- Log severity or timestamps are preserved.
- Hashing is not used as anonymization if values can be reversed.
- Raw bodies or secrets are not written to debug logs.

In production, run a canary test that produces a business trace, an SLI metric, and a sanitized `ERROR` log. Confirm all three reach the backend after enabling the policy.

## Step 12: Switching Exporters to the Backend

Once the lab passes, replace the `debug` exporter with your backend exporter. Example OTLP exporter using TLS:

~~~yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend.observability.svc.cluster.local:4317
    tls:
      ca_file: /etc/otelcol/certs/backend-ca.crt
~~~

Configure authentication as required by the backend, store credentials in a Secret/secret manager, and mount certificates read-only. Never place tokens or private keys directly in public YAML. Add retries and sending queues per reliability needs; size queues according to request rate, payload size, and expected outage duration.

In production, do not bind receivers to all interfaces without network restrictions. Combine TLS/mTLS, authentication, NetworkPolicy/firewalls, and source allowlists for OTLP senders. Keep health/debug endpoints in a dedicated management scope.

## Step 13: Monitoring the Collector Itself

The Collector itself must be monitored. Key metric groups:

- Receiver accepted/refused across traces, metrics, and logs.
- Processor dropped/refused and component errors.
- Exporter sent/failed, retries, and latency.
- Queue size/capacity and enqueue failures.
- CPU, memory, restarts, OOMs, and storage usage.
- Canary freshness from application to backend.

Internal metric names can change across Collector versions/distributions. Check the actual binary before building dashboards. A health endpoint returning 200 does not prove exporters are succeeding; cross-check receiver, processor, exporter, and backend ingest.

## Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Collector fails to start | Processor missing from distribution or invalid YAML schema | Use matching Collector Contrib, inspect startup errors, and validate config. |
| Receiver receives no data | Wrong port/protocol, DNS, TLS, or NetworkPolicy | Match Java Agent endpoint and receiver protocol. |
| Resource not normalized | Processor not wired into pipeline or wrong key | Check component ID, pipeline, and actual output. |
| Sensitive attribute remains | Actual key named differently or inside body/event | Inventory keys; sanitize at source and inspect all signals. |
| Business spans also filtered | Filter condition too broad or wrong route | Use specific conditions and test positive/negative cases. |
| Metrics disappear | Filter wired into `metrics` pipeline or misconfigured processor | Separate pipelines by signal and inspect accepted/exported metrics. |
| Log body unredacted | `attributes` processor does not process bodies | Sanitize in app or use a tested `transform`/redaction rule. |
| No data in backend | Exporter failure, full queue, or wrong credentials | Inspect send failures, retries, queue, and backend responses. |
| Duplicate data | Two pipelines/exporters sending or retries after lost response | Check fan-out, idempotency/deduplication, and routing. |

## Extension Exercises

1. Add `service.version` to Resource and verify the same value across traces, metrics, and logs.
2. Replace the health filter with a policy dropping static asset spans while retaining error spans.
3. Add a new sensitive key to the test fixture and update the redaction policy.
4. Create a JSON log body containing a fake password field; test source sanitization or an appropriate transform.
5. Send the same canary to two backends in a test environment and confirm both receive redacted data.
6. Measure volume before and after filtering to quantify ingest reduction.
7. Write a test confirming SLI/SLO metrics are not filtered.
8. Introduce a misspelled attribute key to prove negative tests catch inactive policies.

## Completion Criteria

The lab is complete when:

- The Collector starts with the validated configuration.
- The OTLP receiver accepts all three signals.
- Resource attributes are normalized per policy.
- Selected sensitive attributes do not appear in exporter output.
- Log bodies are sanitized at source or via a verified transform.
- Health spans/logs are filtered properly while business traces remain.
- Important metrics continue exporting.
- Required trace context and exception details remain intact.
- No exporter branch bypasses redaction.
- You can explain what each processor does and why that order was chosen.
- Production config includes TLS/authentication, secret management, and network restrictions.

## Pre-Production Checklist

- [ ] Inventoried attribute keys from actual applications and agents.
- [ ] Identified sensitive data requiring deletion or sanitization.
- [ ] Tested key and body variants, including inputs not matching regexes.
- [ ] Verified filters do not drop critical telemetry.
- [ ] Tested traces, metrics, and logs individually.
- [ ] Confirmed all exporter branches receive post-redaction data.
- [ ] Pinned Collector version/distribution and validated config.
- [ ] Sized memory limiter, batch, queue, and exporter for expected load.
- [ ] Enabled TLS/authentication and restricted OTLP access sources.
- [ ] Disabled detailed debug output after testing.
- [ ] Set up canaries and dashboards tracking accepted/refused/sent/failed.
- [ ] Established owners, rollback plan, and policy review process.

Building a Collector pipeline for normalization, filtering, and redaction is an exercise in telemetry quality control and risk management. Normalizing Resources keeps traces, metrics, and logs describing the same service consistently; filtering removes noise under clear conditions; redaction deletes or masks sensitive data before export. Check each signal, each attribute location, and every exporter branch. Promote the pipeline to production only after canaries confirm required data remains correlated, sensitive fields no longer appear, and the Collector is protected by sound operational settings.
