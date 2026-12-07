# Configuring the Starter via application.properties or application.yml

The OpenTelemetry Spring Boot starter allows configuring the SDK and instrumentation using standard Spring Boot configuration. Instead of hard-coding endpoints, service names, or sampling policies in Java, the application can declare properties in `application.properties` or `application.yml`, then use profiles and environment variables to vary them across deployment environments.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, this configuration style helps Java/Spring Boot applications emit traces, metrics, and logs with a unified Resource, send telemetry via OTLP to the Collector, and control sampling/instrumentation per environment. This lesson focuses on the starter dependency, both configuration formats, endpoint/protocol, Resource, sampler, signal exporters, profile overrides, logging integration, and verifying actual configuration.

## 1. What Does the Spring Boot Starter Handle?

The OpenTelemetry Spring Boot starter integrates the SDK and matching instrumentations into the Spring Boot lifecycle. When the starter is properly configured and initialized, the application can use OpenTelemetry APIs and supported integrations without manually constructing every provider/exporter in business code.

A typical configuration includes:

- **Resource:** identifies the service, version, environment, and instance.
- **OTLP exporter:** endpoint and protocol to send telemetry to the Collector.
- **Signal exporters:** enable/disable traces, metrics, and logs according to the capabilities of the version in use.
- **Sampler:** decides which traces are recorded at the SDK.
- **Instrumentation:** enables/disables integrations corresponding to frameworks or libraries.
- **Spring profiles/environment:** supplies different values across local, staging, and production.

The starter commonly reads properties prefixed with `otel.*`. These properties are based on OpenTelemetry Java autoconfigure settings and integrated into Spring Boot configuration. The exact list and support scope may change by starter version; consult the documentation accompanying your project's dependency version.

## 2. Adding the Spring Boot Starter Dependency

The commonly used artifact is `opentelemetry-spring-boot-starter` under group `io.opentelemetry.instrumentation`. Manage versions using the OpenTelemetry Instrumentation BOM so instrumentation components remain compatible.

Maven example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry.instrumentation</groupId>
            <artifactId>opentelemetry-instrumentation-bom</artifactId>
            <version>${otel.instrumentation.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.opentelemetry.instrumentation</groupId>
        <artifactId>opentelemetry-spring-boot-starter</artifactId>
    </dependency>
</dependencies>
```

`otel.instrumentation.version` is a project-managed property; choose a release version compatible with the Spring Boot and Java versions in use. Do not mix arbitrary versions of the starter with different instrumentation libraries.

If the project already uses the OpenTelemetry Java agent to own the SDK and auto-instrument frameworks, clearly decide the integration model before adding the starter. Running both the agent and the starter without intentional configuration can produce duplicate instrumentation or multiple SDKs/pipelines. Normally, choose one mechanism to own the SDK per process.

## 3. Basic Configuration with application.properties

The following example declares service identity, Resource attributes, OTLP endpoint, protocol, signal exporters, and sampler:

```properties
# Service identity and Resource
otel.service.name=checkout-api
otel.resource.attributes=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=staging

# OTLP destination
otel.exporter.otlp.endpoint=http://otel-collector:4317
otel.exporter.otlp.protocol=grpc

# Signal exporters
otel.traces.exporter=otlp
otel.metrics.exporter=otlp
otel.logs.exporter=otlp

# SDK sampling
otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
```

Meaning of the properties:

| Property | Purpose |
|---|---|
| `otel.service.name` | Sets `service.name` on the Resource |
| `otel.resource.attributes` | Adds key-value Resource attributes |
| `otel.exporter.otlp.endpoint` | Address of the OTLP Collector/backend |
| `otel.exporter.otlp.protocol` | Selects `grpc` or `http/protobuf` |
| `otel.traces.exporter` | Selects the exporter for traces |
| `otel.metrics.exporter` | Selects the exporter for metrics |
| `otel.logs.exporter` | Selects the exporter for logs if supported by SDK/starter version |
| `otel.traces.sampler` | Selects the sampler for traces |
| `otel.traces.sampler.arg` | Sampler argument, e.g., ratio 0.10 |

With `parentbased_traceidratio` and argument `0.10`, root traces are sampled at a target rate of 10%; child spans follow the parent-based decision. This ratio does not guarantee keeping exactly 10% in every short window.

### 3.1. Choosing the Right OTLP Endpoint and Protocol

Two common configurations:

| Protocol | Common endpoint | Default Collector port |
|---|---|---:|
| OTLP/gRPC | `http://otel-collector:4317` | 4317 |
| OTLP/HTTP protobuf | `http://otel-collector:4318` | 4318 |

The endpoint and protocol must match the OTLP receiver enabled on the Collector. When configuring HTTP/protobuf, set:

```properties
otel.exporter.otlp.endpoint=http://otel-collector:4318
otel.exporter.otlp.protocol=http/protobuf
```

When using OTLP/HTTP, the exporter may automatically append signal paths such as `/v1/traces`, `/v1/metrics`, or `/v1/logs` according to OTLP endpoint rules. If configuring separate endpoints per signal, verify the exact paths and how the exporter handles URLs in your version.

Do not use the gRPC port with the HTTP/protobuf protocol or vice versa. If the Collector enables TLS or authentication, configure the corresponding certificates and credentials; do not send production telemetry over unencrypted HTTP across untrusted networks.

## 4. Same Configuration with application.yml

Spring Boot allows expressing the same properties as nested YAML:

```yaml
otel:
  service:
    name: checkout-api
  resource:
    attributes: "service.namespace=commerce,service.version=2.8.0,deployment.environment.name=staging"
  exporter:
    otlp:
      endpoint: http://otel-collector:4317
      protocol: grpc
  traces:
    exporter: otlp
    sampler: parentbased_always_on
  metrics:
    exporter: otlp
  logs:
    exporter: otlp
```

The YAML example uses `parentbased_always_on` to keep traces according to parent-based decisions without needing an extra sampler argument. If you want `parentbased_traceidratio` with a ratio, you can declare the argument property as a full top-level key:

```yaml
otel:
  traces:
    sampler: parentbased_traceidratio

"otel.traces.sampler.arg": "0.10"
```

In YAML, `otel.resource.attributes` is a comma-separated list string of key-value pairs. Quoting it helps prevent the parser from misinterpreting special characters. Do not declare `sampler` as both a scalar and an object in the same map; YAML does not allow a single key to hold both structures simultaneously.

## 5. Resource: Consistent Service Identity

Resource attributes are attached to telemetry to identify its origin. For a Spring Boot application, configure at least:

- `service.name`: stable logical name of the service.
- `service.version`: running release version.
- `service.namespace`: domain or service group if your organization has a convention.
- `deployment.environment.name`: environment such as `development`, `staging`, `production`.
- `service.instance.id`: instance identifier if the platform can provide one stably for the instance's lifetime.

Example:

```properties
otel.service.name=checkout-api
otel.resource.attributes=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production
```

`service.name` should be identical across replicas of the same service. `service.instance.id` distinguishes individual replicas. Do not put request ID, trace ID, user ID, or order ID into Resource because they vary per operation.

Resource should be consistent across traces, metrics, and logs. If signals are produced by the same SDK instance, the starter can apply a shared Resource; if providers are configured separately, verify that Resources do not diverge.

## 6. Per-Environment Configuration with Spring Profiles

Spring Boot supports profile-specific configuration files. You can keep shared settings in `application.yml`, then place environment-specific endpoints and metadata in `application-dev.yml`, `application-staging.yml`, or `application-prod.yml`.

Example shared configuration:

```yaml
otel:
  service:
    name: checkout-api
  exporter:
    otlp:
      protocol: grpc
  traces:
    exporter: otlp
  metrics:
    exporter: otlp
```

Example `application-dev.yml`:

```yaml
otel:
  resource:
    attributes: "service.namespace=commerce,deployment.environment.name=development"
  exporter:
    otlp:
      endpoint: http://localhost:4317
  traces:
    sampler: always_on
```

Example `application-prod.yml`:

```yaml
otel:
  resource:
    attributes: "service.namespace=commerce,deployment.environment.name=production"
  exporter:
    otlp:
      endpoint: ${OTEL_EXPORTER_OTLP_ENDPOINT}
  traces:
    sampler: parentbased_traceidratio

"otel.traces.sampler.arg": "0.10"
```

Activate the profile via Spring Boot's mechanism, such as `SPRING_PROFILES_ACTIVE=prod`. Note that `otel.resource.attributes` in a profile file can replace the value of the same property from the shared configuration rather than concatenating automatically; declare the complete set of desired attributes after overrides.

## 7. Using Environment Variables and External Configuration

Do not hard-code production endpoints or credentials into committed configuration files. You can use environment variables as defaults or let the deployment environment supply them directly.

Example `application.yml` using placeholders:

```yaml
otel:
  service:
    name: ${OTEL_SERVICE_NAME:checkout-api}
  exporter:
    otlp:
      endpoint: ${OTEL_EXPORTER_OTLP_ENDPOINT:http://localhost:4317}
      protocol: ${OTEL_EXPORTER_OTLP_PROTOCOL:grpc}
```

Common variables:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
SPRING_PROFILES_ACTIVE=prod
```

Spring Boot applies property source precedence. Environment variables, system properties, command-line arguments, and profile-specific configuration can override values packaged inside the JAR. When a property does not behave as expected, inspect the effective values in Spring Environment and the configuration the starter actually receives.

Do not print the entire Environment or values containing credentials to logs. If using OTLP headers for authentication, store secrets in a secret manager or the platform's secure configuration mechanism.

## 8. Configuring Samplers and Trace Ratios

The sampler decides which traces are recorded at the SDK. Common choices:

| Sampler | Meaning |
|---|---|
| `always_on` | Records all root traces |
| `always_off` | Records no traces |
| `traceidratio` | Selects root traces by trace ID ratio |
| `parentbased_always_on` | Respects parent; root traces are sampled |
| `parentbased_always_off` | Respects parent; root traces are dropped |
| `parentbased_traceidratio` | Respects parent; root traces are sampled by ratio |

Example 10% configuration:

```properties
otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
```

A parent-based sampler helps downstream services honor the sampled decision propagated in W3C Trace Context. If tail sampling at the Collector is needed to retain error or slow traces, the SDK must export sufficient spans to the Collector; a trace dropped by a head sampler cannot be recovered by a tail sampler.

Choose the ratio based on goals and actual traffic. Higher ratios aid investigation but increase bandwidth, memory, and backend cost. Do not change the sampler on a single service without evaluating the impact on cross-service traces.

## 9. Enabling/Disabling Instrumentation as Needed

The starter can expose properties to enable/disable instrumentation or adjust the behavior of individual integrations. Properties typically use the `otel.instrumentation.*` prefix; for example, default instrumentation behavior may be controlled via `otel.instrumentation.common.default-enabled` in supported versions.

Example:

```properties
otel.instrumentation.common.default-enabled=true
```

Exact property names to toggle a specific instrumentation depend on the module and version. Before adding a key like `otel.instrumentation.<name>.enabled`, verify that the instrumentation name and property are supported by your current starter. An unrecognized property may be ignored or fail to produce the intended effect.

Enable the integrations actually needed, then inspect traces to confirm:

- HTTP server spans are created properly at the request boundary.
- HTTP client spans link to the parent server/business span.
- JDBC or messaging spans appear when the corresponding integration is supported.
- No two integrations instrument the same library in a way that creates duplicate spans.

## 10. Logs: An Exporter Does Not Automatically Capture Every SLF4J Event

The `otel.logs.exporter` property configures the exporter for the Logs SDK if the starter/SDK version supports the logs signal. However, declaring the exporter alone does not necessarily convert every `logger.info(...)` call from SLF4J/Logback into an OpenTelemetry LogRecord automatically.

To capture logs from logging frameworks, an appropriate integration is needed—such as an OpenTelemetry appender/bridge, agent logging instrumentation, or a pipeline collecting structured logs from stdout/files. Choose one primary collection path to avoid sending the same event through both an OTLP appender and a Collector file receiver.

When configuring logs, check:

- Whether the logging bridge/appender is compatible with the Spring Boot and Logback/Log4j2 versions.
- Whether LogRecords share the same Resource as traces and metrics.
- Whether severity, body, and attributes map accurately.
- Whether trace ID/span ID are attached when logging inside an active span.
- Whether there is duplicate ingestion across OTLP appender, stdout, and file receivers.

If the starter version does not yet support a specific signal or logging integration, do not assume the exporter property will supply the missing functionality automatically.

## 11. Distinguishing OpenTelemetry Properties from Spring Boot Actuator/Micrometer

Spring Boot Actuator and Micrometer have their own set of configuration properties. For example, `management.otlp.metrics.export.*` or `management.prometheus.metrics.export.*` control Micrometer's registries/exporters. The `otel.*` properties control the OpenTelemetry SDK/starter through its corresponding mechanism.

Both pipelines can coexist, though they are not automatically the same data source:

| Configuration group | Pipeline | Example |
|---|---|---|
| `otel.*` | OpenTelemetry SDK | `otel.exporter.otlp.endpoint` |
| `management.*` | Spring Boot Actuator/Micrometer | `management.endpoint.metrics.enabled` |
| Micrometer Prometheus registry | Exposes Micrometer's Prometheus endpoint | `management.prometheus.metrics.export.enabled` depending on version |

If both a Micrometer registry and the OpenTelemetry Metrics SDK are enabled, define which metric belongs to which pipeline. Inspect bridges or registry integrations to avoid exporting the same measurement twice or with differing names/Resources.

## 12. Securing Endpoints and Credentials

OTLP endpoints can receive data revealing topology, operations, errors, and system load. Protect both the telemetry-sending application and the receiving Collector:

- Use TLS when sending over untrusted networks.
- Configure authentication headers as required by the gateway/backend.
- Do not commit tokens, passwords, or private keys in `application.properties`.
- Restrict network access to Collector receivers.
- Do not expose debug/metrics endpoints more broadly than necessary.
- Audit Resource attributes, span attributes, and log records to avoid secrets/PII.
- Control access permissions and retention in the backend.

If the Collector runs within the same trusted network, internal HTTP may be used in development environments; production should follow the platform's TLS and authentication policies. Do not disable certificate verification merely to work around TLS errors.

## 13. Verifying Configuration After Startup

A syntactically valid configuration is not guaranteed to be picked up by the starter or accepted by the Collector. After starting the application, verify actual data:

1. Confirm the starter dependency is the intended version and no unexpected second SDK/provider exists.
2. Confirm the active Spring profile.
3. Inspect `service.name`, `service.version`, and environment in Resource.
4. Confirm endpoint/protocol match the Collector's OTLP receiver.
5. Send a test request and locate the server span along with child spans.
6. Verify trace ID propagation over HTTP or messaging.
7. Check whether the sampler produces a trace ratio near target over a sufficiently large window.
8. Verify metrics arrive at the backend with accurate names, units, and attributes.
9. Check the logging bridge/appender separately if exporting SLF4J logs.
10. Inspect Collector receiver/exporter logs and TLS/authentication errors.

For configuration issues, check Spring Boot and OpenTelemetry startup logs, but avoid leaving verbose debug logging enabled long-term in production as overly detailed logs can expose sensitive metadata and increase cost.

## 14. Common Mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| No spans | Starter not initialized, exporter disabled, or sampler dropping traces | Check dependencies, profile, exporter, and sampler |
| Collector receives no telemetry | Wrong endpoint or protocol | Match `4317/grpc` and `4318/http/protobuf` against the receiver |
| Resource missing `service.name` | `otel.service.name` not configured or overridden | Inspect effective property and Resource in the backend |
| Staging config appears in production | Wrong profile or environment override | Check `SPRING_PROFILES_ACTIVE` and property precedence |
| Traces broken across services | Propagator or HTTP/message instrumentation inactive | Check W3C headers and instrumentation on both sides |
| SLF4J logs missing in OTLP | Only `otel.logs.exporter` configured, no logging bridge/appender | Add compatible integration or use file/stdout collection |
| Logs/metrics/traces have different service identities | Providers or pipelines using different Resources | Unify Resource attributes and configuration sources |
| Duplicate spans | Starter and Java agent both instrumenting or overlapping SDK/pipelines | Choose one SDK owner and review instrumentation |
| Metrics appear twice | Micrometer and OpenTelemetry both exporting measurements | Define metric ownership and enabled bridges/registries |

## 15. Adoption Workflow for a Spring Boot Service

1. Select the Spring Boot starter as the integration mechanism and identify a compatible version.
2. Manage dependencies with the Instrumentation BOM.
3. Set stable `otel.service.name` and Resource attributes.
4. Choose an OTLP protocol and endpoint matching the Collector receiver.
5. Enable signal exporters supported by your starter version.
6. Choose a sampler based on traffic and investigation goals.
7. Create shared configuration and separate profiles for local/staging/production.
8. Use environment variables or a secret manager for per-environment endpoints/credentials.
9. Choose a logging bridge/appender if routing SLF4J logs into the OpenTelemetry Logs pipeline.
10. Verify there is no unintended overlap with a Java agent or Micrometer pipeline.
11. Send a test request and verify traces, metrics, and logs at the Collector/backend.
12. Document the effective configuration and how to switch profiles so operations can reproduce it.

## 16. Key Takeaways

- The OpenTelemetry Spring Boot starter lets you declare SDK configuration using `otel.*` in `application.properties` or `application.yml`.
- Use the Instrumentation BOM to keep instrumentation dependencies compatible.
- `otel.service.name` and `otel.resource.attributes` identify the telemetry-emitting service and environment.
- Endpoint and protocol must match the OTLP receiver; gRPC typically uses 4317 and HTTP/protobuf typically uses 4318.
- Configure traces, metrics, and logs exporters per supported signals/versions.
- `parentbased_traceidratio` combines with a sampler argument to control the root trace sampling ratio.
- Spring profiles and environment variables separate per-environment configuration; always check effective values.
- `otel.logs.exporter` alone does not guarantee all SLF4J logs are captured; a compatible logging integration is required.
- `otel.*` differs from Micrometer/Actuator's `management.*`; avoid exporting duplicate metrics.
- Pick one SDK owner per process and verify actual traces/metrics/logs after startup.
