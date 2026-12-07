# Choosing Exporters Based on Collector or Backend Capabilities

The exporter determines where telemetry goes and over which protocol. In a Java/Spring Boot application, the OpenTelemetry SDK can export directly to a backend or send OTLP to an OpenTelemetry Collector. The Collector can then pass OTLP through, convert formats, filter data, route to multiple destinations, or use a vendor-specific exporter.

Choosing an exporter requires checking both sides together: **which exporter components are compiled into your running Collector distribution** and **which signals the target backend actually accepts over which protocols**. An exporter documented online yet absent from your current Collector image cannot be used. Conversely, a backend advertising OTLP support does not mean every version or every signal is enabled on that endpoint.

This article walks through choosing exporters for traces, metrics, and logs in a Java/Spring Boot → Collector → backend architecture. It focuses on OTLP-native backends, specialized exporters, Prometheus Remote Write, fan-out, data compatibility, authentication, reliability, operational cost, and pre-deployment verification.

## Distinguishing application exporters from Collector exporters

Exporters exist in two places with distinct roles:

- **Application exporter** receives data from the OpenTelemetry SDK and sends it out of the JVM. In most architectures, the application uses an OTLP exporter to send to a Collector.
- **Collector exporter** receives data after receivers/processors and forwards it to a backend. The Collector can use an OTLP exporter, another protocol's exporter, or a vendor-provided exporter.

~~~mermaid
flowchart LR
    A["Spring Boot<br/>OpenTelemetry SDK"] --> B["OTLP exporter<br/>in JVM"]
    B --> C["Collector<br/>OTLP receiver"]
    C --> D["Batch / filter / transform"]
    D --> E["Exporter A<br/>OTLP"]
    D --> F["Exporter B<br/>Prometheus Remote Write"]
    D --> G["Exporter C<br/>Vendor-specific"]
    E --> H["OTLP backend"]
    F --> I["Metrics backend"]
    G --> J["Specialized backend"]
~~~

Keeping OTLP between the application and Collector decouples applications from final backends. When changing backends, operators often only need to update the Collector configuration, provided the new backend has a compatible exporter and data maps appropriately.

Sending directly from the SDK to the backend can make sense for a small system or an OTLP-native backend with a stable endpoint. However, that pushes credentials, retry policies, endpoints, and backend migrations into each application's configuration. Across multiple services, a Collector usually provides a cleaner governance boundary.

## Deciding based on backend ingest capabilities

Before picking a component, map out the backend's capabilities:

| Question | What to verify |
|---|---|
| Does the backend accept OTLP? | Whether OTLP/gRPC, OTLP/HTTP, or both are supported |
| Which signals are accepted? | Traces, metrics, logs; support may not be uniform |
| Does it require separate endpoints? | Host, port, path, tenant, or ingest endpoint |
| What authentication is required? | API key, bearer token, mTLS, cloud identity, or headers |
| What data limits apply? | Payload size, request rate, cardinality, retention |
| What mapping is required? | Semantic conventions, metric naming, resource attributes, histograms |
| Are required features supported? | Exemplars, trace context in logs, histograms, temporality |
| Is routing required? | Region, tenant, project, or data stream |

Never select an exporter based purely on product name. Check the backend's ingest documentation, service version, provisioned workspace/project endpoints, and enabled signals. An endpoint accepting traces does not necessarily accept metrics or logs.

## Common exporter categories

| Exporter category | Target receiver | Typical signals | When appropriate |
|---|---|---|---|
| OTLP gRPC | OTLP receiver over gRPC/HTTP2 | Traces, metrics, logs depending on backend | Backend or gateway accepting OTLP/gRPC |
| OTLP HTTP | OTLP receiver over HTTP | Traces, metrics, logs depending on backend | Backend accepting OTLP/HTTP or HTTP-preferred networks |
| Prometheus Remote Write | Remote Write receiver/API | Metrics | Metrics backends supporting Prometheus Remote Write |
| Prometheus scrape endpoint | Prometheus server scrape | Metrics | Pull-based model where Collector or app exposes metrics endpoint |
| Vendor-specific exporter | Vendor API/gateway | Depends on component | When vendor auth, mapping, or custom features are required |
| Debug exporter | Console/log output | Data for debugging | Development and pipeline verification, not production storage |

Not every exporter category ships in every Collector distribution. Some components live only in Collector Contrib or vendor distributions; some support only one signal. Check the component list of your exact binary/image before writing configuration.

## When should you choose the OTLP exporter?

OTLP is the natural choice when the target backend or gateway supports OTLP and needs no special protocol translation. Two common Collector components exist:

- **otlp:** sends over gRPC.
- **otlphttp:** sends over HTTP.

Example Collector configuration forwarding traces, metrics, and logs to an OTLP/gRPC endpoint:

~~~yaml
exporters:
  otlp/observability:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/observability]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/observability]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/observability]
~~~

`insecure: true` is appropriate only for isolated development networks or links already protected by other means. Production should configure TLS and backend authentication. Replace the example endpoint with the real endpoint, including the right port and service requirements.

If the backend accepts OTLP/HTTP:

~~~yaml
exporters:
  otlphttp/observability:
    endpoint: https://telemetry.example.net
    headers:
      X-Tenant-ID: team-orders
~~~

With the OTLP/HTTP exporter, `endpoint` is normally a base URL; the exporter appends per-signal paths. If a backend requires a custom path or prefix, verify exporter semantics and backend documentation before configuring. Never append `/v1/traces` to a shared base endpoint if the exporter already adds paths automatically.

OTLP pass-through preserves the OpenTelemetry data model end-to-end, reducing the risk of losing attributes during conversion. Still, verify the backend supports the exact metric types, log records, resource attributes, and semantic conventions emitted by your application.

## When is a specialized exporter needed?

A specialized exporter fits when the backend does not accept OTLP directly or needs a specific API/protocol. For example, a metrics backend might ingest Prometheus Remote Write; an observability platform might ship an exporter to inject tenant headers, map resources, or target a specific data stream.

Before choosing one, verify:

1. Is the component present in your running Collector distribution?
2. Does the component support the required signal?
3. Is it actively maintained and compatible with your Collector version?
4. How does it preserve or transform attributes, timestamps, exemplars, and metric temporality?
5. Does it impose limits or schema changes compared to OTLP?
6. Which API key, region, tenant, or endpoint does the backend require?

Never add an exporter merely because its component name sounds right. Check both component and backend docs. A traces-only exporter cannot be wired into a metrics pipeline; the Collector will reject the configuration or data will not arrive where expected.

## Choosing Prometheus Remote Write for metrics

Prometheus Remote Write fits when a metrics backend ingests data via the Remote Write protocol. This is a metrics export path, not a replacement exporter for traces or logs.

Example configuration:

~~~yaml
exporters:
  prometheusremotewrite/metrics:
    endpoint: https://metrics.example.net/api/v1/write
    headers:
      X-Scope-OrgID: team-orders

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheusremotewrite/metrics]
~~~

This example assumes the backend provides a Remote Write endpoint and accepts a tenant header. Obtain exact header names, authentication, TLS, and paths from backend documentation. The `prometheusremotewrite` component does not accept traces or logs.

When converting OTLP metrics to Prometheus Remote Write, verify:

- Whether metric names are normalized or get suffixes added.
- How resource attributes are converted into labels.
- Which attributes are dropped or incompatible with the label model.
- Whether histograms map to classic histograms or another backend-supported form.
- How delta/cumulative temporality is handled.
- Whether exemplars and trace IDs are preserved.
- Whether cardinality and time series counts stay within backend limits.

Do not assume conversion is lossless. The OpenTelemetry and Prometheus metric models share similarities but are not identical. Compare values and dimensions before and after translation.

## Choosing Prometheus scrape instead of Remote Write

Another option is exposing a metrics endpoint for Prometheus to scrape actively. This fits organizations already operating pull-based Prometheus who want Prometheus to control scrape intervals, service discovery, and relabeling.

Distinguish:

| Model | Who initiates connection? | Use case |
|---|---|---|
| Prometheus scrape | Prometheus calls metrics endpoint | Service or Collector exposes metrics |
| Remote Write | Collector pushes metrics to backend | Backend ingests pushed data over Remote Write |
| OTLP metrics | SDK/Collector sends OTLP | Backend or gateway supports OpenTelemetry Metrics |

Do not enable both scraping and Remote Write for the same set of metrics to the same backend without a clear purpose. Doing so can cause the same measurement to appear via multiple ingestion paths or with differing label sets.

## Choosing separate exporters per signal

All three signals do not have to share a single exporter. The Collector allows each pipeline to use an appropriate exporter:

~~~yaml
exporters:
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true

  prometheusremotewrite/metrics:
    endpoint: https://metrics-backend.example.net/api/v1/write

  otlphttp/logs:
    endpoint: https://logs-backend.example.net

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheusremotewrite/metrics]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlphttp/logs]
~~~

This is an illustrative architecture example. Each exporter requires its corresponding component in the Collector distribution; backends must accept the matching protocol, signal, and headers. TLS and authentication have been omitted here to focus on exporter selection.

Splitting pipelines by signal enables:

- Sending traces to a trace backend.
- Sending metrics to a metrics system.
- Sending logs to a log backend.
- Applying distinct processors and retention policies per signal.
- Switching one signal's backend without changing the other two.

When splitting destinations, verify cross-signal correlation. For example, logs and traces in two different backends still need matching Trace IDs/Span IDs and Resource attributes so operators can pivot from logs to traces.

## Choosing a Collector distribution containing the required components

The OpenTelemetry Collector ships in multiple distributions. Core, Contrib, Kubernetes distributions, or vendor-packaged builds contain different sets of components. A specific exporter component might:

- Be included in your current distribution.
- Exist only in Collector Contrib.
- Exist only in a vendor-specific distribution.
- Be absent from your image, requiring a custom Collector build.
- Have changed configuration syntax or been removed in a newer release.

Before configuring an exporter, inspect the binary you run:

1. Identify the exact image name, tag, and Collector version.
2. Check the list of components compiled into the binary.
3. Cross-check your chosen exporter against that version's component documentation.
4. Check exporter configuration syntax for that version.
5. Run config validation using the exact binary/image slated for deployment.
6. Confirm staging and production images include the same component set.

If an exporter is missing from the binary, YAML configuration cannot download it at runtime. Pick an available exporter, switch to an appropriate distribution, or build a custom Collector with OpenTelemetry Collector Builder. Custom builds increase maintenance responsibility for updates, security patches, and component testing.

Do not pick a Collector distribution solely because it includes an exporter while ignoring support policies, update cadence, and reliability. For critical components, establish who maintains them and how to upgrade safely.

## Fan-out to multiple backends

The Collector can export the same signal to multiple exporters within one pipeline. For example, sending traces to both a primary backend and a secondary archive:

~~~yaml
exporters:
  otlp/primary:
    endpoint: primary-traces:4317
    tls:
      insecure: true
  otlp/secondary:
    endpoint: secondary-traces:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary, otlp/secondary]
~~~

Fan-out is useful during migrations, for backups, or when multiple teams share telemetry. However, it multiplies outbound traffic, storage costs, and export requests. If the secondary backend slows down or fails, assess its impact on the shared pipeline and configure appropriate queues and retries.

Do not confuse intentional fan-out with accidental duplication. In fan-out, each backend receives one copy by design; duplication occurs when the same backend receives multiple unintended copies through overlapping paths.

If one backend is not permitted to receive all attributes or sensitive data, create a separate pipeline with filter/redaction processors before exporting. Never send the exact same payload to every target expecting the backend to strip disallowed data.

## Evaluating data compatibility

Network connectivity to an exporter is not enough to guarantee the backend interprets telemetry properly. Verify compatibility at the data level:

| Data | Compatibility questions |
|---|---|
| Resource attributes | Does the backend keep `service.name`, `service.version`, environment, and instance identity? |
| Span attributes | Are there limits on count, size, or value types? |
| Span events/links | Are they preserved intact? |
| Metrics | Which of Sum, Gauge, Histogram, and ExponentialHistogram does the backend accept? |
| Temporality | Is delta/cumulative supported or properly converted? |
| Exemplars | Are trace IDs preserved to link metrics with traces? |
| Logs | Are severity, body, attributes, and trace context preserved? |
| Timestamps | Are precision and time units preserved? |
| Semantic conventions | Are attribute/metric names kept or mapped properly? |

Some exporters translate data into a target model less expressive than OTLP. For instance, turning metric attributes into Prometheus labels requires capping cardinality; shipping logs to a system with only a message string may require mapping body structure and attributes.

Test with representative payloads containing all key fields: Resource, attributes, exceptions, span links, histograms, exemplars, and trace correlation. Inspect data after backend ingestion rather than only checking that the exporter logged no errors.

## Security and authentication per backend

Exporters must satisfy each destination's security requirements:

- TLS to authenticate servers and encrypt data in transit.
- mTLS to authenticate both client and server.
- API keys or bearer tokens to authenticate workloads/tenants.
- Routing headers to select projects, regions, or tenants.
- Secret managers providing credentials at runtime.

Each exporter may configure authentication differently. The Collector may use authentication extensions or component-specific headers. Do not assume OTLP exporter header syntax applies unchanged to vendor-specific exporters.

Never store tokens, API keys, or private keys in repositories, images, or logs. Restrict secret read permissions and design rotation without dropping telemetry during rollouts. When multiple backends require different credentials, manage each exporter separately and avoid sharing a single over-privileged token.

## Reliability, queues, and backpressure

Each exporter may have its own timeouts, retries, sending queues, and error handling. When a backend slows down, queues fill; when retries stretch out, memory and export latency rise. Assess the full picture:

- Export timeouts and retry backoff.
- Sending queue size and consumer concurrency.
- Batch processor upstream of the exporter.
- Memory limiter and payload limits.
- Backend outage duration the system must tolerate.
- Behavior during Collector restarts or pod terminations.
- Data loss risk when queues fill or shutdown skips flushing.

Never grow queues unboundedly to mask a slow backend. Large queues drive up memory and can trigger Collector OOMs. Define acceptable data-loss targets, outage tolerance, and catch-up throughput once the backend recovers.

If one pipeline feeds multiple exporters, a slow target can affect shared processing depending on configuration and implementation. For strict fault isolation, consider separate pipelines or a dedicated Collector tier so a secondary backend cannot degrade the primary backend.

## Cost and ingest limits

A technically compatible exporter can still be cost-prohibitive. Backends may bill by span count, metric series, log bytes, ingest volume, or retention. Each extra exporter also consumes network bandwidth, CPU, and memory.

Before committing, estimate:

- Requests/second and average spans per trace.
- Metric series count and collection frequency.
- Log records/second and average record size.
- Attribute counts and cardinality.
- Sampling rates and retention periods.
- Number of fan-out destinations.
- Ingest, storage, query, and egress fees.

To control costs, apply sampling or filtering at the right layer. For traces, head sampling can cut volume right at the SDK; tail sampling in the Collector requires seeing all candidate spans. For metrics, curb cardinality and pick useful instruments/dimensions. For logs, adjust log levels and drop low-value or sensitive data.

Never treat an exporter as a substitute for data governance policies. Exporters deliver data to destinations; deciding what telemetry to collect and keep must be designed deliberately.

## Scenario-based selection examples

| Scenario | Starting choice | Rationale and conditions |
|---|---|---|
| Backend accepts OTLP for all three signals | OTLP exporter from Collector | Preserves OpenTelemetry model, simple configuration |
| Backend only accepts traces via OTLP | OTLP for traces; separate destinations for metrics/logs | Avoids sending signals the endpoint does not support |
| Metrics backend only accepts Prometheus Remote Write | `prometheusremotewrite` for metrics | Verify label mapping, temporality, and histograms |
| System uses Prometheus scrape | Expose metrics endpoint and configure scrape | Suits pull-based service discovery |
| Backend needs vendor API or tenant routing | Specialized exporter or vendor OTLP gateway | Verify component, signal support, and authentication |
| Need to send traces to two places during migration | Collector OTLP fan-out | Monitor costs and failures per destination |
| Backend exporter missing from Collector image | Switch to distribution containing it or custom build | Evaluate support and maintenance lifecycle |
| App has many services and backend may change | OTLP from SDK to Collector | Centralizes backend config, decouples applications |

These are starting points for evaluation, not one-size-fits-all templates. Always verify ingest capabilities of your specific backend version and Collector component.

## Verifying exporters before production

Validation should progress from config syntax to real ingested data:

1. Record the Collector distribution, version, and target exporter components.
2. Confirm the backend accepts the intended transport and signals.
3. Start with a minimal configuration containing one pipeline and one exporter.
4. Validate config using the exact Collector binary/image planned for deployment.
5. Send one trace, metric, and log bearing distinct test markers.
6. Inspect Resource, scope, attributes, timestamps, histograms, and trace correlation inside the backend.
7. Test bad credentials, wrong endpoints, and temporary backend downtime to verify alerts and retries.
8. Measure queues, memory, export latency, and dropped data under production-like load.
9. When using fan-out or conversions, compare counts and contents before and after each branch.
10. Roll out to canary, observe, and then expand.

A configuration accepted by the Collector only proves YAML syntax and component registration are valid. It does not prove the backend accepts all signals or preserves semantics. Verifying actual ingestion is mandatory.

## Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Collector reports exporter does not exist | Component absent from current distribution | Inspect binary/image and pick a suitable distribution or custom build |
| Pipeline fails to start | Exporter does not support signal or wrong config schema | Check component docs and signal pipeline |
| Export succeeds yet backend shows no traces | Wrong project/tenant, endpoint, or backend traces ingest disabled | Check endpoint, headers, auth, and backend signal settings |
| Metrics missing dimensions | Exporter/backend mapping dropped Resource attributes or labels | Check mapping and attribute allowlists |
| Wrong histograms/percentiles | Backend does not support source aggregation/temporality | Check conversion, temporality, and bucket mapping |
| Logs lose trace context | Exporter or backend drops Trace ID/Span ID | Inspect LogRecord before and after pipeline |
| HTTP 401/403 | Invalid backend token or permissions | Check secrets, scopes, and headers |
| Queue grows steadily | Slow backend, retries, or ingest throttling | Check capacity, timeout, batch, and queue settings |
| One failing backend impacts pipeline | Multiple exporters sharing pipeline or resources | Consider splitting pipelines/Collectors and setting limits |
| Duplicate data appears | Fan-out or overlapping pipelines feeding the same backend | Trace each exporter and ingest path |

## Exporter selection checklist

- Confirm whether the backend accepts OTLP/gRPC, OTLP/HTTP, or a proprietary protocol.
- Verify backend support for traces, metrics, and logs independently.
- Choose application exporters primarily for the nearest receiver; in multi-service systems this is typically OTLP to a Collector.
- Check the Collector distribution, version, and available exporter components.
- Choose specialized exporters only when required for protocol, mapping, or feature compatibility.
- For Prometheus Remote Write, use only for metrics and verify label/cardinality mapping.
- For Prometheus scrape, define the exposed endpoint and service discovery.
- Use distinct exporters per signal when backends differ.
- Verify Resource, scope, semantic conventions, histograms, temporality, and exemplars after ingest.
- Configure TLS, authentication, tenants, and secret rotation separately per target.
- Evaluate queues, retries, timeouts, backpressure, and dropped data.
- Estimate ingest, retention, egress, and fan-out costs.
- Validate config with the exact Collector image before rollout.
- Send test telemetry and verify in the backend, followed by a canary rollout.

Choosing an exporter is a compatibility decision spanning telemetry producers, the Collector, and backends. When a backend supports OTLP fully, OTLP exporters preserve OpenTelemetry data consistently and minimize application coupling. When a backend requires another protocol, specialized exporters or Prometheus Remote Write can fit—provided you verify mappings, signal support, and component availability in your Collector distribution. Assessing data fidelity, security, reliability, and cost upfront keeps Java/Spring Boot pipelines resilient as backends or observability requirements evolve.
