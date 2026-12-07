# Declarative Configuration with YAML and Version Support

A Java/Spring Boot application can receive OpenTelemetry configuration from environment variables, Java system properties, SDK initialization code, or a declarative YAML file. YAML consolidates Resource, propagator, sampler, processor, metric reader, and exporter configuration into one structured document. This enables operations teams to review and manage telemetry configuration alongside deployment manifests.

However, not every OpenTelemetry Java SDK, Java agent, or Spring Boot integration reads the same YAML format. Distinguish between the **declarative configuration format**, the **file schema version**, and the **support level of the running implementation**. A syntactically valid YAML file may still go unrecognized by the SDK or reference components not yet supported by the current distribution.

## 1. Ways to Configure OpenTelemetry

There are three common ways to configure the SDK:

| Configuration Method | Characteristics | When Suitable |
|---|---|---|
| Environment variables and system properties | Simple key-value pairs, convenient for containers and JVM launches | Minimal config varying across environments |
| Programmatic Java API | Granular control over providers, processors, readers, samplers, and exporters | Applications needing custom init logic or deep integration |
| Declarative YAML file | Groups components into a reviewable, version-controlled structure | Systems aiming to standardize config across apps and environments |

These methods can coexist in a system, yet multiple sources should not own the same property without clear precedence rules. For example, if `service.name` appears in YAML, environment variables, and Java code, clearly establish which source is authoritative and verify the final value in emitted telemetry.

### 1.1. Declarative YAML Differs from Spring Boot's application.yml

Spring Boot uses `application.yml` to configure application beans and properties. OpenTelemetry Declarative Configuration uses its own schema describing OTel SDK components. Both use YAML syntax, which does not mean the SDK automatically reads arbitrary keys inside `application.yml`.

You can keep a separate OTel config file, such as `otel-sdk.yaml`, and point to it using the mechanism supported by your Java SDK or Java agent. With implementations supporting the standard `OTEL_CONFIG_FILE` variable, set it to the YAML file path. If your SDK or agent version does not yet support this mechanism, setting the variable will not load the file.

Do not paste the OTel declarative structure into `application.yml` expecting the Java agent to understand it. To manage settings via Spring configuration, use an integration or explicit code that reads Spring properties and initializes the SDK accordingly.

### 1.2. YAML Does Not Replace SDK Lifecycle Management

The YAML file describes how the SDK should be configured. The application still needs a component responsible for the lifecycle of providers, exporters, and background workers. When the Java agent or a starter owns the SDK, let that integration start and stop the SDK. When the application configures the SDK via the Java API, the application must handle shutdown accordingly.

Do not load a YAML configuration to create one SDK while also initializing a second independent SDK in code without an explicit reason. Two pipelines can emit duplicate telemetry, carry different Resources, or apply inconsistent samplers and exporters.

## 2. Basic Structure of a Declarative Configuration File

A file following OpenTelemetry Declarative Configuration includes a format version field and sections describing Resource, propagators, and per-signal providers. The example below illustrates a configuration with Resource, W3C propagators, a trace sampler, OTLP exporters, a metric reader, and a log processor.

~~~yaml
file_format: "1.0"

resource:
  attributes:
    - name: service.name
      value: checkout-service
    - name: service.namespace
      value: commerce
    - name: service.version
      value: "1.8.0"
    - name: deployment.environment.name
      value: production

propagator:
  composite:
    - tracecontext
    - baggage

tracer_provider:
  sampler:
    parent_based:
      root:
        trace_id_ratio_based:
          ratio: 0.10
  processors:
    - batch:
        exporter:
          otlp:
            protocol: grpc
            endpoint: http://otel-collector:4317

meter_provider:
  readers:
    - periodic:
        interval: 60000
        exporter:
          otlp:
            protocol: grpc
            endpoint: http://otel-collector:4317

logger_provider:
  processors:
    - batch:
        exporter:
          otlp:
            protocol: http/protobuf
            endpoint: http://otel-collector:4318
~~~

This is an illustrative declarative structure; confirm the exact schema and supported components for your deployed implementation version before production use. Some SDK releases may not support every logs feature, detector, or exporter described in the schema.

### 2.1. The file_format Field

`file_format` identifies the configuration format version the file follows. It is the schema version of the file, not the version of the Java SDK, Java agent, or Spring Boot.

For example, `file_format: "1.0"` indicates the document uses format version 1.0. The implementation must understand that schema version and the declared fields. Do not arbitrarily bump `file_format` just to silence parser warnings; check the matching schema docs and SDK support.

Track two versioning axes:

- **Schema version:** defines YAML structure and field semantics.
- **Implementation version:** the Java SDK, agent, or integration version capable of parsing the schema and building components.

A newer schema may introduce fields or components an older implementation does not recognize. Conversely, a newer implementation may retain backward compatibility with older schemas according to its compatibility policy.

### 2.2. Resource Attributes

The `resource` section declares metadata identifying the telemetry source, such as service name, namespace, version, and environment. These attributes are shared to group traces, metrics, and logs.

Follow a consistent naming convention:

- `service.name` stays the same across replicas of the same service.
- `service.version` reflects the running release.
- `deployment.environment.name` clearly distinguishes development, staging, and production.
- `service.instance.id` is assigned uniquely per instance when distinguishing replicas.

Do not put request IDs, user IDs, or order IDs into Resource because they vary per operation. Those belong in span or log attributes when justified and after controlling cardinality and privacy.

### 2.3. Propagator

The `propagator` section defines how context passes across service boundaries. For example, combining `tracecontext` and `baggage` enables W3C Trace Context and W3C Baggage.

Propagators must align across communicating services. If a service extracts a different context format than the sender injects, traces can split. Baggage can propagate across services, so never put tokens, passwords, personal data, or secrets into it.

### 2.4. Tracer Provider and Sampler

The `tracer_provider` section configures the sampler and span processors. For example, a parent-based sampler with a 10% ratio for root traces. Child spans inherit the parent's decision per sampler rules.

`ratio: 0.10` is an illustrative ratio. In practice, weigh traffic volume, investigation requirements, and storage budgets. If using tail sampling at the Collector, route spans sharing a Trace ID to the same Collector so full trace data stays together.

The `batch` processor buffers spans before the OTLP exporter sends them. This is the common choice for long-running request-serving applications because it reduces export calls. For short-lived tasks, pay attention to flushing or shutdown so queued data gets exported.

### 2.5. Meter Provider and Reader

The `meter_provider` section describes how the SDK collects and exports metrics. A periodic reader collects data at intervals and passes it to an exporter. In the example, `interval: 60000` represents a 60,000-millisecond interval where the implementation uses milliseconds per schema.

Too short an interval increases export frequency and Collector load; too long an interval delays dashboard updates. Choose the interval based on observability goals, metric volume, and backend limits.

### 2.6. Logger Provider

The `logger_provider` section describes the Logs SDK pipeline, such as a batch processor and an OTLP exporter over HTTP/protobuf. Declaring this section alone does not guarantee every SLF4J or Logback log in the application automatically becomes an OTel log record. You need a matching logging bridge, appender, or instrumentation to forward framework logs into the Logs SDK.

If the application only writes logs to stdout and a separate log collector agent ships them, configuring OTLP logs in the SDK may not be needed yet. Pick one clear collection path to avoid shipping the same record twice.

## 3. Specifying the YAML File When Running Java

When the Java SDK or Java agent supports Declarative Configuration, the file path can be supplied via the standard `OTEL_CONFIG_FILE` environment variable.

Linux example:

~~~bash
export OTEL_CONFIG_FILE=/etc/otel/otel-sdk.yaml
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Container example:

~~~yaml
services:
  checkout:
    image: example/checkout:1.8.0
    environment:
      OTEL_CONFIG_FILE: /etc/otel/otel-sdk.yaml
    volumes:
      - ./otel-sdk.yaml:/etc/otel/otel-sdk.yaml:ro
~~~

This container snippet illustrates mounting the configuration file. Ensure the path exists inside the container, the process has read permission, and your running Java agent/SDK version actually supports loading the config file.

If the implementation does not support `OTEL_CONFIG_FILE`, use the mechanisms provided by that version—typically environment variables, Java system properties, or the Java API. Do not assume an unsupported variable will automatically translate into equivalent properties.

## 4. Support Level by Version

YAML parsing capability depends on implementation and version. Do not infer support solely from using Java, Spring Boot, or a particular OpenTelemetry API version.

Evaluate across these layers:

| Component | What to Verify |
|---|---|
| OpenTelemetry API | API used in code; the API itself does not include a YAML parser |
| OpenTelemetry SDK | Whether a declarative config loader module/mechanism is present |
| SDK autoconfigure | Whether it accepts the file path and constructs providers from config |
| Java agent | Whether the agent version supports file config and the fields used |
| Spring Boot starter | Whether it integrates declarative schema or only starter-specific properties |
| Exporter | Whether required artifacts and protocols exist on classpath or distribution |
| Resource detector | Whether detectors are packaged, enabled, and permitted to run |

### 4.1. SDK or Agent Without Declarative YAML Support

An older release may support only familiar settings such as `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_EXPORTER_OTLP_ENDPOINT`, Java system properties, or programmatic autoconfiguration. In that case, a declarative YAML file will not be loaded under the new schema.

How to handle:

1. Confirm the exact running versions of the SDK, agent, and autoconfigure artifacts.
2. Read the configuration documentation for that exact version.
3. Use supported environment variables or system properties, or configure via the Java API.
4. If YAML is required, plan an upgrade to an implementation version supporting the desired schema.
5. Re-test sampler, exporter, Resource, and propagators after upgrading.

Avoid writing a custom YAML parser that maps a subset of fields into the SDK without a clear design. Custom parsers easily diverge from the standard schema and complicate upgrades.

### 4.2. Implementations Supporting Declarative Configuration

When the Java SDK or agent supports config files, verify the exact fields implemented. A schema may define more components than are packaged in your Java build.

For instance, the parser might understand `tracer_provider`, while the distribution lacks the matching OTLP exporter, or logs support is incomplete in that release. A syntactically valid configuration can still fail at startup due to missing components.

Inspect startup logs for messages about unreadable files, unsupported schema versions, unrecognized fields, or missing classpath components. Then verify actual exported data, because clean startup does not prove all three signals are working.

### 4.3. Upgrading Schema or SDK

When changing `file_format`, Java agent, SDK, or exporters, roll out changes step by step:

- Read release notes for the exact artifacts and schema.
- Check whether existing fields remain supported with the same semantics.
- Verify component names, protocols, and time units.
- Test the configuration in staging.
- Compare Resource, sampler, metric reader, and exported data before and after upgrading.
- Promote to production only after verifying behavior.

Never upgrade a single OpenTelemetry Java artifact in isolation if related modules end up on incompatible versions. Use the BOM or dependency management to keep API, SDK, autoconfigure, and exporters aligned with the release guidance.

## 5. Combining YAML with Environment Variables and System Properties

Declarative configuration is often managed alongside deployment settings. However, when the same property appears in multiple sources, know which value the implementation selects.

For example, `service.name` may appear in YAML and `OTEL_SERVICE_NAME`; `endpoint` may appear in YAML and `OTEL_EXPORTER_OTLP_ENDPOINT`. Precedence between the file and other configuration sources depends on the implementation and version. Do not assume environment variables always win or YAML always wins.

A safe workflow:

1. Pick one authoritative source per property group.
2. Minimize repeating the same key across multiple sources.
3. If environment overrides are needed, document the override mechanism supported by your implementation.
4. Inspect effective Resource and exporter values after startup.
5. Record the effective configuration along with agent/SDK versions in operational docs.

Non-sensitive info such as service name, version, protocol, and endpoint can live in YAML. Credentials, tokens, and private keys should come from a secret store or platform security mechanism. Never commit secrets into Git-managed config files.

## 6. Separating Configuration by Environment

A group of services can share one config structure while varying environment, endpoints, and sampling. You can maintain a base file and produce environment-specific files, or use configuration mechanisms supported by the implementation.

Common differences:

| Property | Development | Staging | Production |
|---|---|---|---|
| service.name | checkout-service | checkout-service | checkout-service |
| deployment.environment.name | development | staging | production |
| OTLP endpoint | Local Collector | Staging Collector | Production Collector |
| Trace sampling | High for testing | Sized for load tests | Sized to budget and ops requirements |
| Log verbosity | Can be more detailed | Controlled | Per production policy |

Keep the service name stable across environments; express the environment via its own Resource attribute. Do not invent different service names just to tell staging from production if the backend supports filtering by environment.

If maintaining multiple YAML files, keep the same schema version and attribute conventions across them. Use code review to catch missing fields, endpoints pointing to the wrong environment, or improper sampling ratios.

## 7. Validating YAML Files Before Deployment

Before running the application, check both YAML syntax and schema compatibility:

1. **Syntax:** consistent indentation, valid colons and quotes, no mixed tabs and spaces.
2. **Schema version:** `file_format` is supported by the implementation.
3. **Config fields:** field names and data types match the schema.
4. **Components:** samplers, processors, readers, detectors, and exporters are supported.
5. **Path:** file is mounted or placed at a path readable by the process.
6. **Endpoints:** host, port, protocol, and TLS match the Collector.
7. **Values:** sampling ratios fall in valid range; intervals and timeouts use correct units.
8. **Security:** no credentials or secret data included.

Running a YAML syntax parser alone does not prove the file is valid against the OpenTelemetry schema. If your implementation offers a validator or startup validation, use it. Otherwise, test in an isolated environment and check startup logs.

### 7.1. Verifying Data After Loading Configuration

Once the application starts, check each signal:

- **Traces:** verify spans from test requests appear with the right service name and expected sampler behavior.
- **Metrics:** confirm metrics export periodically with the right Resource.
- **Logs:** confirm the logging bridge or appender actually forwards logs to the chosen pipeline.
- **Propagation:** send a request across two services and verify they share the same trace.
- **Collector:** confirm the receiver ingests data, processors do not drop unintentionally, and exporters forward cleanly.

If a signal is missing, trace from the application through the Collector to the backend. Never conclude YAML is fully working merely because the application started without errors.

## 8. Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| YAML has no effect | SDK/agent lacks file config support or reads a different path | Check version and file-loading mechanism |
| Parser reports unsupported schema | `file_format` is newer than the implementation supports | Compare schema against SDK version |
| Exporter not found | Missing artifact or component in the distribution | Check dependencies and component support |
| Traces appear but metrics do not | Meter provider or reader unconfigured/unsupported | Check `meter_provider` and metric pipeline |
| Logs do not appear | Missing bridge/appender feeding framework logs into Logs SDK | Check log collection path |
| Wrong endpoint | Multiple config sources declare endpoint | Check precedence and effective config |
| Resource differs across signals | Providers initialized from different config sources | Compare Resource across each provider |
| Upgrade drops a field | Schema or component changed across versions | Read release notes and run compatibility tests |

## 9. Configuration Management Principles

- Use declarative YAML when the running implementation genuinely supports the schema and required components.
- Distinguish `file_format` from Java SDK, Java agent, and Spring Boot versions.
- Do not treat `application.yml` as an OTel declarative file without an integration reading it.
- Choose one authoritative source per property and document override rules.
- Keep `service.name`, Resource, and propagators consistent across signals and services.
- Tune exporters, samplers, and metric readers to actual load.
- Never place credentials or private keys inside committed config files.
- Keep API, SDK, autoconfigure, and exporter versions synchronized via a BOM or dependency management.
- Test schema, components, and exported data before upgrading production.
- Record schema version, SDK/agent versions, and effective configuration for troubleshooting.

## 10. Deployment Checklist

- [ ] Confirmed Java SDK or Java agent supports declarative configuration.
- [ ] `file_format` is within schema versions supported by the implementation.
- [ ] YAML file path is passed using a mechanism supported by that version.
- [ ] Resource attributes accurately reflect service, version, and environment.
- [ ] Propagators match communicating services.
- [ ] Sampler and span processors are configured for observability goals.
- [ ] Meter provider and periodic reader use appropriate intervals.
- [ ] Logs pipeline includes a bridge/appender if shipping framework logs.
- [ ] Exporters and Collector align on protocol, endpoint, and TLS.
- [ ] No duplicate configuration causes unintended overrides.
- [ ] Inspected startup logs and live traces, metrics, and logs data.
- [ ] Validated configuration in staging before production rollout.

## Conclusion

Declarative YAML helps manage Resource, propagator, sampler, processor, reader, and exporter configuration in one structured document. Usability depends on the schema version and support level of each Java SDK, Java agent, or Spring Boot integration. Verify that the implementation loads the file, supports the required components, and applies the expected override rules; then validate actual traces, metrics, and logs data. With clear versioning and source ownership, teams can deploy telemetry consistently across environments and upgrade safely.
