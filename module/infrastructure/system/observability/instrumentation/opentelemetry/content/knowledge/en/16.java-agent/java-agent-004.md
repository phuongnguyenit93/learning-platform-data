# Configuring the Agent with Environment Variables or System Properties

## Learning Objectives

After this lesson, learners can:

- Attach the OpenTelemetry Java agent to a Java/Spring Boot process at JVM startup.
- Distinguish environment variables, Java system properties, and agent configuration files.
- Apply the correct precedence order when multiple sources declare the same property.
- Convert property names in the form otel.* to OTEL_* environment variables.
- Configure the service resource, OTLP exporter, sampler, and propagator.
- Enable or disable instrumentation per library when needed.
- Apply configuration to launch commands, containers, and deployment environments.
- Diagnose configuration errors without exposing credentials or sensitive data.

## 1. Role of the OpenTelemetry Java Agent

The OpenTelemetry Java agent provides automatic instrumentation for JVM applications. The agent loads at JVM startup, observes supported libraries and frameworks, and generates telemetry such as spans, metrics, or log records according to each instrumentation's capabilities.

For Java/Spring Boot applications, the agent can automatically instrument components such as HTTP servers/clients, JDBC, messaging clients, and many common libraries. As a result, development teams can start collecting telemetry without modifying individual business calls.

The agent must be loaded using the -javaagent JVM option. Configuration properties can be supplied via:

- **System properties:** JVM properties passed via the -D option.
- **Environment variables:** process environment variables.
- **Configuration file:** a Java properties file read by the agent at startup.

These sources configure the same agent and autoconfigure SDK. They are not three separate SDKs. Choosing one source as the primary configuration helps avoid conflicts and lets operators know exactly which values are in effect.

## 2. Attaching the Agent to a Spring Boot Application

Download the OpenTelemetry Java agent compatible with your Java version and deployment environment, store the JAR in a stable location, and add -javaagent to the startup command.

Example:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -jar application.jar
~~~

The -javaagent and -D options must be placed in the JVM arguments section, before -jar and the application filename. If placed after -jar, the JVM may treat them as program arguments rather than JVM configuration.

You can use the JAVA_TOOL_OPTIONS variable to add JVM options without directly modifying the launch command:

~~~bash
export JAVA_TOOL_OPTIONS="-javaagent:/opt/otel/opentelemetry-javaagent.jar"
export OTEL_SERVICE_NAME="order-service"
java -jar application.jar
~~~

JAVA_TOOL_OPTIONS is read automatically by the JVM. This is convenient for containers or process-management platforms, but remember that the variable can be inherited by child JVMs launched from that process or environment. Check the scope of application to avoid unintended instrumentation.

If the agent is not loaded, OTEL_* variables may still exist in the environment without any Java agent reading them. First confirm the JAR exists, the path is right, and the -javaagent option is actually present in the launch command.

## 3. Precedence Order Among Configuration Sources

OpenTelemetry Java agent reads configuration from multiple sources in descending order of precedence:

1. JVM system properties.
2. Environment variables.
3. Java properties configuration file.
4. Values added via the AutoConfigurationCustomizerProvider mechanism.

If the same property is declared in multiple sources, the value from the higher-precedence source is used. For example, if the properties file sets service name to order-service but the JVM has -Dotel.service.name=order-api, the system property wins.

| Source | Example | When Appropriate |
|---|---|---|
| System property | -Dotel.service.name=order-service | Need to override in the JVM launch command |
| Environment variable | OTEL_SERVICE_NAME=order-service | Docker, Kubernetes, CI/CD, and runtime platforms |
| Agent properties file | otel.service.name=order-service | Want to manage a set of configurations in a file |
| Autoconfiguration SPI | AutoConfigurationCustomizerProvider | Custom integration at library or platform level |

Do not declare the same property in multiple places without a clear reason. When an incident occurs, overridden settings can mislead operators into reading a file and thinking its value is active while the JVM or environment has set a different value.

## 4. Rules for Converting System Properties to Environment Variables

Most properties in the form otel.* can be converted into environment variables using the rules:

1. Convert the entire name to uppercase.
2. Replace dots and hyphens with underscores.

Examples:

| System property | Environment variable |
|---|---|
| otel.service.name | OTEL_SERVICE_NAME |
| otel.resource.attributes | OTEL_RESOURCE_ATTRIBUTES |
| otel.exporter.otlp.endpoint | OTEL_EXPORTER_OTLP_ENDPOINT |
| otel.traces.sampler | OTEL_TRACES_SAMPLER |
| otel.traces.sampler.arg | OTEL_TRACES_SAMPLER_ARG |
| otel.instrumentation.common.default-enabled | OTEL_INSTRUMENTATION_COMMON_DEFAULT_ENABLED |
| otel.instrumentation.jdbc.enabled | OTEL_INSTRUMENTATION_JDBC_ENABLED |

This rule applies to corresponding configuration property names. Not every environment variable starting with OTEL is SDK configuration; some variables like JAVA_TOOL_OPTIONS belong to the JVM and are used to load the agent.

For instrumentation properties whose library names contain hyphens, convert hyphens to underscores in the environment variable name. Always cross-reference instrumentation names with the supported list and the version in use.

## 5. Configuring Resource and Service Name

Resource describes the source producing telemetry. With the Java agent, service name is one of the most important attributes because backends use it to group data by service.

Commonly used properties:

| Environment variable | System property | Meaning |
|---|---|---|
| OTEL_SERVICE_NAME | otel.service.name | Logical name of the service |
| OTEL_RESOURCE_ATTRIBUTES | otel.resource.attributes | Additional resource attributes |

Example:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2
~~~

Or:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.resource.attributes=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2 \
  -jar application.jar
~~~

otel.service.name takes higher precedence than the service.name attribute declared inside otel.resource.attributes. Therefore, set the primary service name in one clear place and avoid declaring two different values.

Resource attributes should be stable per service or instance. Do not put request IDs, user IDs, order IDs, or per-request changing data into resource because they do not describe the telemetry source at the service level and can increase cardinality.

## 6. Configuring the OTLP Exporter

The Java agent can export traces, metrics, and logs via OTLP to an OpenTelemetry Collector or a compatible endpoint. Key properties:

| Environment variable | System property | Meaning |
|---|---|---|
| OTEL_TRACES_EXPORTER | otel.traces.exporter | Exporter for traces |
| OTEL_METRICS_EXPORTER | otel.metrics.exporter | Exporter for metrics |
| OTEL_LOGS_EXPORTER | otel.logs.exporter | Exporter for logs |
| OTEL_EXPORTER_OTLP_PROTOCOL | otel.exporter.otlp.protocol | OTLP protocol |
| OTEL_EXPORTER_OTLP_ENDPOINT | otel.exporter.otlp.endpoint | General endpoint for signals |
| OTEL_EXPORTER_OTLP_TRACES_ENDPOINT | otel.exporter.otlp.traces.endpoint | Signal-specific endpoint for traces |
| OTEL_EXPORTER_OTLP_METRICS_ENDPOINT | otel.exporter.otlp.metrics.endpoint | Signal-specific endpoint for metrics |
| OTEL_EXPORTER_OTLP_LOGS_ENDPOINT | otel.exporter.otlp.logs.endpoint | Signal-specific endpoint for logs |

Common exporters include otlp, console, and none; traces may support other exporters such as zipkin, and metrics may support prometheus. Supported values depend on the signal and version. Use none to disable exporting a signal when needed.

### 6.1. Choosing the Protocol

OTLP commonly offers two options:

- grpc: transmits over gRPC, typically using Collector port 4317.
- http/protobuf: transmits OTLP over HTTP with protobuf, typically using port 4318.

OpenTelemetry Java agent version 2.x uses http/protobuf as the default protocol. Standalone SDK autoconfigure setups may have a different default. To avoid depending on version- or distribution-specific defaults, explicitly set the protocol in deployment configuration.

Example using HTTP/protobuf:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

With a general endpoint as a base URL, the HTTP exporter appends per-signal paths, such as /v1/traces, /v1/metrics, and /v1/logs.

If configuring separate per-signal endpoints with HTTP/protobuf, provide the full paths:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://otel-collector:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://otel-collector:4318/v1/logs
~~~

Per-signal endpoints take higher precedence than the general endpoint. For gRPC, typically use the Collector's base address without appending HTTP per-signal paths.

### 6.2. Configuring Headers, Timeout, and Compression

Additional exporter properties:

| Environment variable | System property | Purpose |
|---|---|---|
| OTEL_EXPORTER_OTLP_HEADERS | otel.exporter.otlp.headers | Shared headers for signals |
| OTEL_EXPORTER_OTLP_TRACES_HEADERS | otel.exporter.otlp.traces.headers | Signal-specific headers for traces |
| OTEL_EXPORTER_OTLP_TIMEOUT | otel.exporter.otlp.timeout | Export timeout, in milliseconds |
| OTEL_EXPORTER_OTLP_COMPRESSION | otel.exporter.otlp.compression | Payload compression, e.g., gzip |

Headers are typically declared as comma-separated key=value pairs. Authenticated endpoints may require tokens or API keys, but never hardcode secrets in committed configuration files, Docker images, or logs. Retrieve values from a secret manager or the deployment platform's secret mechanism.

If using HTTPS or mTLS, configure certificates and keys using the corresponding exporter properties. Ensure trust chains, hostnames, and certificate file read permissions are valid for the Java process.

## 7. Configuring Sampling

Sampling determines which traces are recorded. The Java agent supports configuring the sampler with these properties:

| Environment variable | System property | Meaning |
|---|---|---|
| OTEL_TRACES_SAMPLER | otel.traces.sampler | Sampler type |
| OTEL_TRACES_SAMPLER_ARG | otel.traces.sampler.arg | Sampler argument if applicable |

Commonly used values:

| Sampler | Meaning |
|---|---|
| always_on | Record every new trace |
| always_off | Record no new traces |
| traceidratio | Select by trace ID ratio |
| parentbased_always_on | Follow parent decision; root uses always_on |
| parentbased_always_off | Follow parent decision; root uses always_off |
| parentbased_traceidratio | Follow parent decision; root uses trace ID ratio |

Example selecting roughly 10% of root traces:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

The ratio lies between 0 and 1. With a parent-based sampler, child spans follow their parent's decision along the corresponding branch. This configuration preserves trace consistency across services when context is propagated properly.

Do not choose a ratio solely based on cost-reduction goals. Consider throughput, storage costs, rare-error investigation needs, sampling policies at the Collector, and the fact that traces dropped at the head sampler are lost before reaching the Collector.

## 8. Configuring Propagators

Propagators define the context format injected into HTTP headers, gRPC metadata, or message headers and extracted on the receiving side.

Common variable:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

tracecontext enables W3C Trace Context; baggage enables W3C Baggage. Other options such as b3, b3multi, jaeger, or xray may be supported depending on the version and libraries.

When services share the W3C standard, tracecontext,baggage is usually appropriate. Do not enable extra formats just because they exist; multiple propagators can increase complexity when a system receives headers from multiple sources.

Baggage can propagate across many services. Do not put tokens, passwords, session cookies, or sensitive personal data into baggage. Control allowed fields and limit size.

## 9. Enabling and Disabling Instrumentation

The Java agent typically enables supported instrumentations by default. If you need to limit scope, you can disable specific instrumentations or switch to an allowlist model.

Disable one instrumentation:

~~~bash
OTEL_INSTRUMENTATION_JDBC_ENABLED=false
~~~

Equivalent system property:

~~~bash
-Dotel.instrumentation.jdbc.enabled=false
~~~

You can disable default instrumentation and then enable only selected ones:

~~~bash
OTEL_INSTRUMENTATION_COMMON_DEFAULT_ENABLED=false
OTEL_INSTRUMENTATION_SPRING_WEBMVC_ENABLED=true
OTEL_INSTRUMENTATION_JDBC_ENABLED=true
~~~

The name spring-webmvc in system properties is converted to SPRING_WEBMVC in environment variables. Look up the exact instrumentation names in the agent version's support list.

Selective enabling is an advanced configuration. One instrumentation may depend on another to function properly. When disabling defaults, verify transitive dependencies and test the full request flow. For most applications, disabling only duplicate or unnecessary instrumentations carries lower risk than disabling everything and re-enabling piece by piece.

## 10. Java Agent-Specific Properties

Besides SDK properties, the Java agent has several agent-specific settings:

| Environment variable | System property | Meaning |
|---|---|---|
| OTEL_JAVAAGENT_CONFIGURATION_FILE | otel.javaagent.configuration-file | Path to Java properties file |
| OTEL_JAVAAGENT_DEBUG | otel.javaagent.debug | Enable agent debug logging |
| OTEL_JAVAAGENT_EXTENSIONS | otel.javaagent.extensions | Load extension JAR or directory of JARs |
| OTEL_JAVAAGENT_LOGGING | otel.javaagent.logging | How internal agent logs are output |
| OTEL_JAVAAGENT_ENABLED | otel.javaagent.enabled | Enable or disable the agent |

You can enable debug when investigating initialization errors:

~~~bash
OTEL_JAVAAGENT_DEBUG=true
~~~

Debug logs can be very verbose and produce large output. Enable only during controlled troubleshooting; avoid leaving this mode enabled long-term in production.

The Java agent supports logging modes such as simple, none, and application depending on the version. The application mode can route internal agent logs to the application's logging framework; test classloader and application logging setup before using it in production.

Extensions allow adding custom instrumentation or components. Load only extensions whose origin, version, and compatibility with the agent have been verified. Extensions run in the same application process and can affect performance, classloading, and security.

## 11. Using a Java Properties File

When there are many properties, you can group them into a .properties file:

~~~properties
otel.service.name=order-service
otel.resource.attributes=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2

otel.traces.exporter=otlp
otel.metrics.exporter=otlp
otel.logs.exporter=otlp

otel.exporter.otlp.protocol=http/protobuf
otel.exporter.otlp.endpoint=http://otel-collector:4318

otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
otel.propagators=tracecontext,baggage
~~~

Assuming the file is stored at /etc/otel/agent.properties, load it with a system property:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.javaagent.configuration-file=/etc/otel/agent.properties \
  -jar application.jar
~~~

Or use an environment variable:

~~~bash
OTEL_JAVAAGENT_CONFIGURATION_FILE=/etc/otel/agent.properties
~~~

The configuration file must be packaged or mounted into the container with appropriate read permissions. Do not place secrets directly inside the file if it may be stored in source control or broadly distributed.

## 12. Deployment Example Using Environment Variables

Example of a Spring Boot application running in a container and exporting all three signals to the Collector using HTTP/protobuf:

~~~yaml
services:
  order-service:
    image: example/order-service:1.4.2
    environment:
      JAVA_TOOL_OPTIONS: "-javaagent:/opt/otel/opentelemetry-javaagent.jar"
      OTEL_SERVICE_NAME: "order-service"
      OTEL_RESOURCE_ATTRIBUTES: "service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2"
      OTEL_TRACES_EXPORTER: "otlp"
      OTEL_METRICS_EXPORTER: "otlp"
      OTEL_LOGS_EXPORTER: "otlp"
      OTEL_EXPORTER_OTLP_PROTOCOL: "http/protobuf"
      OTEL_EXPORTER_OTLP_ENDPOINT: "http://otel-collector:4318"
      OTEL_TRACES_SAMPLER: "parentbased_traceidratio"
      OTEL_TRACES_SAMPLER_ARG: "0.10"
      OTEL_PROPAGATORS: "tracecontext,baggage"
~~~

This snippet illustrates the container environment section. The image must contain the agent JAR at the specified path and the Collector must have an OTLP HTTP receiver listening at the configured address. The service hostname on the container network must resolve from order-service.

When deploying with Kubernetes, environment variables can be declared in a Deployment, ConfigMap, or Secret. Use ConfigMap for non-sensitive configuration and Secret for credentials. Do not store exporter tokens in public manifests.

## 13. Tuning Batching and Export Intervals

As traffic grows, you may need to tune the batch processor and metric reader. Common properties:

| Environment variable | System property | Effect |
|---|---|---|
| OTEL_BSP_SCHEDULE_DELAY | otel.bsp.schedule.delay | Interval between span batch exports, in milliseconds |
| OTEL_BSP_MAX_QUEUE_SIZE | otel.bsp.max.queue.size | Maximum spans queued |
| OTEL_BSP_MAX_EXPORT_BATCH_SIZE | otel.bsp.max.export.batch.size | Maximum spans per batch |
| OTEL_BSP_EXPORT_TIMEOUT | otel.bsp.export.timeout | Maximum time for one export |
| OTEL_METRIC_EXPORT_INTERVAL | otel.metric.export.interval | Interval between metric exports, in milliseconds |

Do not increase queue sizes indefinitely to mask exporter or Collector errors. If the backend cannot keep up, large queues can increase memory usage and only delay data loss. Consider throughput, export duration, timeouts, retries, heap size, and Collector capacity.

These properties are typically read during SDK initialization. Changing environment variables after the JVM is already running does not cause the SDK to reload configuration automatically; a process restart is normally required to apply changes.

## 14. Java Agent and Spring Boot Starter

Both the Java agent and the OpenTelemetry Spring Boot starter can autoconfigure the SDK and instrument applications in their own ways. When selecting a solution, clearly identify which component is responsible for creating the SDK, configuring exporters, and installing instrumentation.

Principles:

- Use the Java agent if you want to attach instrumentation externally via -javaagent.
- Use the Spring Boot starter if you want integration via Spring's dependency and configuration model.
- Avoid accidentally loading two SDK autoconfiguration or instrumentation mechanisms simultaneously.
- If manual instrumentation is needed, use the OpenTelemetry API compatible with the chosen agent model.
- Inspect real traces to detect duplicate spans or two exporter pipelines sending data simultaneously.

If the application already initializes an SDK in code, understand how the global OpenTelemetry instance is selected and how the agent interacts with that SDK. Do not create an extra SDK just to test a different exporter configuration without checking lifecycle and providers.

## 15. Declarative Configuration with YAML and Version Differences

Newer Java agent versions also support declarative configuration using YAML via the otel.config.file property. Current documentation notes support in the Java agent starting from version 2.26.0, and this feature remains experimental. This is a different mechanism from the Java properties file loaded by otel.javaagent.configuration-file.

When using declarative configuration, check the schema and supported feature list for the exact agent version. Do not assume all legacy environment variables or system properties map automatically into YAML. If your deployment uses environment variables and system properties, continue using the corresponding OTEL_* names until you have a separate migration and testing plan.

Always pin the agent version and read release notes when upgrading. Default configurations, supported instrumentations, property names, and integration behavior can change across versions.

## 16. Diagnosing Configuration Errors

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| No telemetry | Agent JAR not loaded or wrong path | Check -javaagent, JAVA_TOOL_OPTIONS, and startup logs |
| Service name is unknown_service | Service name not set or configuration overridden | Check OTEL_SERVICE_NAME and -Dotel.service.name |
| Collector receives no data | Wrong endpoint, protocol, port, or receiver | Verify ports 4317/4318 and receiver config |
| HTTP exporter reports path errors | Per-signal endpoint missing /v1/traces, /v1/metrics, or /v1/logs | Check per-signal endpoints |
| Traces sent but metrics missing | Metrics exporter disabled or reader unconfigured | Check OTEL_METRICS_EXPORTER and metric pipeline |
| Logs not visible | Missing suitable log bridge/instrumentation or logs exporter disabled | Check logging support and OTEL_LOGS_EXPORTER |
| Library spans missing | Instrumentation disabled or library unsupported | Check instrumentation name and version |
| Duplicate spans | Agent and starter/manual instrumentation both create spans | Check loaded instrumentation mechanisms |
| Services do not connect in same trace | Propagator mismatch or header stripped by proxy/gateway | Check OTEL_PROPAGATORS and traceparent header |
| Environment variable change has no effect | SDK initialized before change | Restart JVM and check precedence sources |
| Properties file values unused | System property or environment variable overrides it | Check precedence order |

When deeper diagnosis is needed, enable OTEL_JAVAAGENT_DEBUG briefly. Once the issue is identified, turn off debug and keep logs at an appropriate level.

## 17. Security and Configuration Operations

Configuration properties may contain endpoints, authentication headers, certificate paths, and resource metadata. Manage them as part of runtime configuration:

- Do not commit tokens or API keys to source control.
- Do not print authentication headers in startup logs.
- Use Secrets or a secret manager to supply credentials.
- Restrict read permissions on configuration files and certificates.
- Use TLS when telemetry traverses untrusted networks.
- Do not place personal data or dynamic identifiers into resource attributes.
- Restrict Collector and backend access by environment.
- Monitor export errors and queue capacity to detect telemetry loss.

Do not treat trace IDs, baggage, or client-sent metadata as authentication data. Propagation fields serve observability and should be filtered across trust boundaries.

## 18. Rollout Process for Java/Spring Boot Applications

A deployment process can proceed in order:

1. Select a Java agent version and pin the JAR in the image or deployment directory.
2. Attach the agent using -javaagent or JAVA_TOOL_OPTIONS.
3. Set service name and resource attributes per environment.
4. Choose an exporter and protocol compatible with the Collector receiver.
5. Configure a general endpoint or per-signal endpoints.
6. Select a sampler suited to traffic and trace retention strategy.
7. Configure consistent propagators across services.
8. Disable instrumentation only with a clear reason and after checking dependencies.
9. Verify startup logs, resource, traces, metrics, and logs in the backend.
10. Test a cross-service request to confirm trace context propagates correctly.
11. Check exporter errors, timeouts, TLS, and secret access permissions.
12. Document the authoritative configuration source to prevent unexpected overrides.

## References

- [OpenTelemetry Java agent — Getting started](https://opentelemetry.io/docs/zero-code/java/agent/getting-started/)
- [OpenTelemetry Java agent — Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Java agent — Suppressing specific instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/disable/)
- [OpenTelemetry Java SDK — Configure the SDK](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Java agent — Declarative configuration](https://opentelemetry.io/docs/zero-code/java/agent/declarative-configuration/)

## Conclusion

The OpenTelemetry Java agent is loaded via -javaagent and accepts configuration from system properties, environment variables, or a Java properties file. System properties have the highest precedence, followed by environment variables and then the configuration file. OTEL_* variables are typically formed by uppercasing the system property name and replacing dots and hyphens with underscores. When deploying Spring Boot, explicitly configure the service resource, OTLP protocol/endpoint, exporter, sampler, and propagator; verify per-library instrumentation and avoid loading two autoconfiguration mechanisms simultaneously. Pin the agent version, protect secrets, and verify the full path to the Collector so the configuration operates reliably.
