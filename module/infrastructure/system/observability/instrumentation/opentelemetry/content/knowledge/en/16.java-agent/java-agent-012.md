# Debugging the Agent and Verifying No Duplicate Data Is Emitted

OpenTelemetry Java Agent automatically instruments many frameworks and libraries in the JVM, primarily to produce traces and some metrics without modifying individual call sites in application code. Logs must be wired through a compatible appender or logging bridge; merely setting a logs exporter does not automatically turn every Logback/Log4j event into a LogRecord. When integrating into Spring Boot, verify whether the agent is actually loaded, which configuration is active, which instrumentations are enabled, and whether data flows through multiple pipelines simultaneously.

Two common operational issues are the agent not working as expected and data being recorded multiple times. Startup logs lacking agent details, a wrong OTLP endpoint, or overridden configuration can prevent telemetry from appearing. Conversely, running the Java Agent, Spring Boot starter, self-configured SDK, appender, and a Collector reading logs from files at the same time can create overlapping instrumentation or export paths.

This lesson explains how to debug the Java Agent in JVM/Spring Boot and verify data uniqueness across traces, metrics, and logs. The focus is on checking effective configuration, identifying emission sources, distinguishing duplicated data from valid spans, isolating each signal, and tracing the pipeline from application to Collector/backend.

## Where Does the Java Agent Operate?

OpenTelemetry Java Agent is loaded into the JVM using the javaagent option at process startup. The agent uses the JVM's instrumentation mechanism to transform or wrap classes of supported frameworks and libraries. As a result, operations like receiving HTTP requests, calling HTTP clients, querying JDBC, or processing messaging can generate spans without adding manual code everywhere.

Overall flow:

~~~mermaid
flowchart TD
    A["JVM starts"] --> B["Load OpenTelemetry Java Agent"]
    B --> C["Read config and initialize SDK"]
    C --> D["Instrument frameworks / libraries"]
    D --> E["Spring Boot app handles requests"]
    E --> F["Traces / Metrics / Logs if appender or bridge exists"]
    F --> G["Processors and exporters"]
    G --> H["OpenTelemetry Collector"]
    H --> I["Observability backend"]
~~~

The Java Agent does not replace the JVM, Spring Boot, or logging backends. The agent adds instrumentation and an SDK to the process. The application may still contain manual instrumentation code, Micrometer, logging appenders, or another SDK; therefore, know what data each component generates or sends.

## Verifying the Agent Is Loaded

The javaagent option must appear in the JVM launch command and point to a valid JAR file. Example:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-service \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar application.jar
~~~

For containers, the path after javaagent must exist inside the container. A file on the host machine that is not mounted into the container cannot be loaded by the JVM.

Check in order:

1. Confirm the agent JAR file exists in the runtime environment and the process account has read permission.
2. Check that the launch command has exactly one javaagent option pointing to the intended agent.
3. Confirm javaagent is placed before the -jar option and the path is not split by spaces or quoting errors.
4. Check stdout/stderr during JVM startup for the OpenTelemetry Java Agent banner and messages.
5. Check that the agent version and Java runtime version are compatible.
6. If running in Kubernetes or containers, inspect the actual entrypoint, command, volume mounts, and image.

You can use jcmd to inspect the command line and system properties of a running process:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
~~~

VM.command_line verifies the actual javaagent option. VM.system_properties checks the JVM's system properties. Output may contain internal endpoints or sensitive details; share only redacted versions with secrets and private environment info removed.

If no agent info appears in startup logs, do not investigate the Collector first. Verify the JVM loaded the right agent JAR; if the agent is not loaded, downstream exporter settings cannot take effect.

## Enabling Debug Mode for the Java Agent

When deeper diagnosis is needed, enable Java Agent debug mode with an environment variable:

~~~bash
OTEL_JAVAAGENT_DEBUG=true
~~~

Or using a system property:

~~~bash
-Dotel.javaagent.debug=true
~~~

Then restart the application in a development or staging environment and collect stdout/stderr from the moment the JVM starts. Debug mode produces extensive details about instrumentation, class transformation, and configuration. Enable it only during investigation and turn it off afterward.

When reading debug logs, look for these groups of information:

- Agent version and Java runtime.
- Which instrumentations were installed, activated, or skipped.
- Errors when transforming classes or incompatible frameworks.
- Resource configuration and service identity.
- Initialized TracerProvider, MeterProvider, LoggerProvider, and exporters.
- OTLP connection errors, timeouts, authentication, or TLS issues.

Do not confuse agent debug logs with application business logs. Debug output may go to stderr and is not necessarily sent into the OpenTelemetry Logs pipeline. Do not leave debug enabled indefinitely in production because logs are very large and can expose internal configuration.

## Verifying Effective Configuration

The Java Agent can accept configuration from system properties, environment variables, and supported configuration files. A valid setting in a file is not guaranteed to be the effective setting if the command line, container manifest, or deployment platform passes another value.

Variables commonly checked:

| Configuration | Purpose | Example |
|---|---|---|
| OTEL_SERVICE_NAME | Service identity in Resource | orders-service |
| OTEL_RESOURCE_ATTRIBUTES | Additional Resource attributes | service.version=1.4.0,deployment.environment.name=staging |
| OTEL_EXPORTER_OTLP_ENDPOINT | Default OTLP endpoint | http://otel-collector:4317 |
| OTEL_TRACES_EXPORTER | Exporter for traces | otlp |
| OTEL_METRICS_EXPORTER | Exporter for metrics | otlp |
| OTEL_LOGS_EXPORTER | Exporter for Logs SDK if LogRecord source exists | otlp |
| OTEL_JAVAAGENT_DEBUG | Enable agent debug logging | true |

Explicit configuration example:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
~~~

Not every application needs all three signals enabled. Enable only signals whose pipelines are configured and needed. Specifically, OTEL_LOGS_EXPORTER only configures the Logs SDK exporter; the application still needs an appender or bridge feeding events from Logback/Log4j into the Logs API. Exporter value none can temporarily disable a signal during controlled testing. Verify the exact configuration mechanism and deployed agent version.

When debugging, build a table of expected versus actual configuration for each environment. Pay special attention to endpoint, protocol, TLS, headers, service.name, and per-signal exporters. Never post full environment dumps or JVM properties onto public tickets as they may contain tokens or connection details.

## Checking Resource to Distinguish Processes

Multiple replicas of the same service typically share the same service.name but must have distinct instance identifiers. Resource distinguishes processes:

| Attribute | Meaning | Example |
|---|---|---|
| service.name | Logical name of the service | orders-service |
| service.version | Application version | 1.4.0 |
| service.instance.id | Running instance identifier | orders-pod-7f8c |
| deployment.environment.name | Deployment environment | staging |

If the backend displays multiple records with the same service.name, you cannot immediately conclude they are duplicates. They may come from legitimate replicas. Compare service.instance.id, pod/container identity, Resource, and timestamps.

Do not assign the same service.instance.id to multiple concurrently running processes. This makes distinguishing emission sources difficult and can cause conflicts when backends aggregate data.

## Distinguishing Duplicate Data from Valid Telemetry

Two spans with the same name are not necessarily duplicates. A request may pass through multiple layers performing similar work, execute a retry, or call the same dependency multiple times. Compare identifiers and span structure rather than merely counting names.

For traces, a span is identified by the pair of Trace ID and Span ID. If the same identifier pair appears multiple times in the backend, investigate whether the same span was sent over multiple paths or ingested twice by the backend. If span names match but Span IDs differ, they may be two valid executions.

For metrics, check metric name, unit, type, Resource, instrumentation scope, attributes, temporality, and timestamp. Two series with the same name but different service.instance.id or dimensions can be two valid sources. For logs, OpenTelemetry does not mandate a single unique ID for every LogRecord; use an application-generated event identifier for events being reconciled, along with timestamp, Resource, trace context, and body.

~~~mermaid
flowchart TD
    A["Backend displays multiple records"] --> B{"Are identifiers identical?"}
    B -->|"No"| C["Compare Resource, scope, and attributes"]
    C --> D["May be multiple instances or multiple valid operations"]
    B -->|"Yes"| E["Check multiple instrumentation/export paths"]
    E --> F["Agent + starter / manual SDK"]
    E --> G["Appender + stdout/file receiver"]
    E --> H["Collector fan-out or multiple pipelines"]
    F --> I["Isolate each source and re-verify"]
    G --> I
    H --> I
~~~

## Sources of Duplicate or Overlapping Traces

The following scenarios commonly cause overlapping spans:

| Source | Symptom | How to Check |
|---|---|---|
| Java Agent and Spring Boot OpenTelemetry starter both auto-instrument frameworks | Two boundary spans for the same HTTP request or library call | Identify which auto-instrumentation mechanisms are active |
| Auto-instrumentation and manual span wrap the same operation | Spans with identical names or describing the same operation | Compare Span ID, parent, instrumentation scope, and span creation site |
| Two instrumentation modules cover the same library | Nested spans or two similar spans for one call | Check instrumentations enabled by the agent and framework version |
| Two Java Agents passed to the JVM | Multiple agents transform classes or create pipelines | Inspect the complete launch command |
| Two independent SDKs/providers export together | Same business data exported through two pipelines | Check the provider used by manual code and the agent |

The Java Agent and manual instrumentation code can coexist. This is a valid design when manual code adds business spans that the agent does not instrument. Problems arise when both unintentionally create spans for the exact same operation boundary.

If the agent already creates an HTTP server span, do not create an additional manual server span for the same request just to record a trace ID. Instead, create child spans for specific business steps inside the request span. If you need to disable an automatic instrumentation in favor of custom instrumentation, use that instrumentation's disable property matching the exact name and agent version; do not hastily disable the entire agent.

## Sources of Duplicate Metrics

Metrics can be duplicated when the same quantity is measured by multiple libraries or providers:

- Java Agent instruments HTTP/JDBC while the application also creates metrics for the same operation.
- Micrometer registry and OpenTelemetry MeterProvider both emit metrics with the same meaning.
- A library is auto-instrumented while manual instrumentation also records measurements.
- Two exporter processes or two Collector pipelines send the same metric stream to the same backend.

When comparing, check metric name, unit, instrument type, Resource, instrumentation scope, and attributes. Same name with different unit or scope may indicate two distinct metric streams; the same quantity with identical dimensions from two emitters can sum together and inflate counts.

If the application uses Micrometer, clarify the active bridge: direct Micrometer registry export, Micrometer-to-OpenTelemetry bridge, or a separate exporter. Do not configure multiple simultaneous export paths for the same meter registry unless the destination backend is designed to handle duplicates.

## Sources of Duplicate Logs

Duplicate logs usually stem from multiple collection paths for the same event:

1. Logback or Log4j OpenTelemetry appender sends a LogRecord via OTLP.
2. Console/file appender still writes the same event to stdout or a file.
3. Collector filelog receiver reads stdout/file and sends the log to the backend.
4. Another logging bridge or appender also exports the same event via OTLP.

Console and OTLP can be two distinct destinations without duplication if only one path reaches the backend. Duplication happens when both the OTLP appender and the Collector filelog pipeline deliver the same event to the same log backend.

To investigate, emit a unique test message with an easily identifiable event ID in staging. Search for that ID at each source and in the backend. Temporarily disable one path at a time to determine which path produces the second record. Do not use messages containing personal data or secrets as test markers.

## Checking the Path Through the Collector

Even if the application exports only once, the Collector can receive data from multiple receivers or feed the same data into multiple pipelines. Inspect the Collector configuration:

- Which receiver accepts OTLP from the Java Agent?
- Which receiver reads stdout/file or receives data from another agent?
- Is a receiver attached to multiple pipelines for the same signal?
- Do multiple pipelines export to the same backend through multiple paths?
- Is there a connector or routing exporter creating intentional copies?
- Are multiple Collector gateways/agents receiving the same log or metric source?

One receiver can belong to multiple pipelines. This is valid when each pipeline serves a different destination, yet if two pipelines send the same signal to the same backend, data can appear twice. Distinguish intentional fan-out from accidental duplication.

In staging, you can use the Collector's debug exporter to inspect received data before sending to the backend. Keep it enabled briefly and reduce volume if possible; verbose logs can grow large and contain sensitive attributes.

## Process for Isolating Each Signal

When unsure whether duplicates originate from traces, metrics, or logs, investigate each signal separately:

1. Record a single test operation and its execution timestamp.
2. Inspect the backend separately for traces, metrics, and logs.
3. Temporarily disable one signal's exporter in staging using the appropriate setting, keeping the other two signals active.
4. Re-run the exact operation and observe how data changes.
5. Restore the disabled signal and move to the next signal.
6. After identifying the duplicated signal, isolate each instrumentation source or receiver.
7. Change only one source at a time so results can be compared clearly.

Example solely for isolating traces in staging:

~~~bash
OTEL_TRACES_EXPORTER=none
~~~

Do not leave this diagnostic setting in production if the system requires traces. Record original values and restore them after testing. If the SDK is configured via system properties or another file, verify effective values rather than changing only an environment variable.

## Layered Java Agent Debugging Workflow

### Layer 1: JVM and Agent

- Check javaagent path and file read permissions.
- Check agent JAR version and Java runtime.
- Confirm only the expected agent instance is present.
- Collect startup logs and check for class transformation errors.
- Use jcmd to inspect the actual process command line.

### Layer 2: SDK Configuration

- Check service.name and Resource attributes.
- Check each signal's exporter.
- Check OTLP endpoint, protocol, TLS, and headers.
- Verify no system property or environment variable causes unintended overrides.
- Check whether the agent and manual code share the same OpenTelemetry instance or use separate providers.

### Layer 3: Instrumentation

- Identify which frameworks and libraries the agent instruments.
- Find the root/first span and spans sharing the same name within a request.
- Compare Span ID, Parent Span ID, Span Kind, and instrumentation scope.
- Determine which spans come from the agent, starter, or manual code.
- Disable overlapping instrumentation individually in staging and re-test.

### Layer 4: Exporter and Collector

- Check connection errors, retries, timeouts, and batch processor settings.
- Confirm the Collector receives the expected record count from the test source.
- Inspect receivers, processors, and exporters of each pipeline.
- Verify no two paths send identical data to the same backend.
- Compare data before and after the Collector to pinpoint where duplicates arise.

### Layer 5: Backend

- Query by Trace ID, Span ID, or test event ID.
- Compare timestamps, Resource, service.instance.id, and instrumentation scope.
- Check whether backend ingestion retries or indexing mechanisms cause duplicate display.
- Distinguish physical duplicate records from two distinct spans in the same trace.

## Symptoms and Causes Reference Table

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| No spans exported | Agent not loaded, traces exporter off, or wrong endpoint | JVM command line, startup logs, exporter config |
| Two nearly identical server spans | Agent and starter or manual instrumentation both wrap the request | Span ID, parent, scope, and enabled instrumentations |
| Same Span ID appears twice | Same span exported over multiple paths or duplicate backend ingest | Check SDK/provider, Collector, and backend |
| Identical span names but different IDs | Two valid operations, retries, or two instrumentation layers | Parent-child relationship and timestamps |
| Metrics nearly doubled | Two meter registries/providers record the same metric | Scope, Resource, attributes, and export paths |
| Every log appears twice | OTLP appender and Collector filelog both emit | Event ID, appender, and Collector receiver |
| Data appears under two services | Resource/service.name configured differently or multiple providers | Compare Resource and effective config |
| Only some pods have duplicates | Inconsistent images, agent versions, or env vars across pods | Compare startup args and Resource per instance |
| Agent debug shows no instrumentation info | Debug flag not applied or agent not loaded | Check javaagent and property/env |

## Testing to Verify No Duplicates Are Emitted

A verification test can use a test endpoint issuing a request with a unique correlation ID, then verify:

- Only one server span exists for the HTTP request boundary owned by instrumentation.
- Child spans corresponding to business operations have the right parent.
- The same span does not appear twice with identical Trace ID and Span ID.
- Metrics increment by the exact expected amount matching operation count.
- The test log marker appears the expected number of times in the backend.
- Resource and instrumentation scope show the expected emission source.
- When disabling one export path in staging, only data from that path disappears.

Do not expect every request to produce only one span. A real request can produce a server span, service spans, client spans, database spans, and other valid child spans. The goal is for each operation boundary to be instrumented once as designed, not to force the entire trace down to one span.

## Principles for Fixes and Rollout

- Select one primary mechanism to own auto-instrumentation for each framework boundary.
- Use the Java Agent when broad instrumentation without code changes is needed; use a starter or self-configured SDK when application architecture demands explicit control.
- Allow manual instrumentation to add business spans while avoiding repeating agent-created spans.
- Use a unified OpenTelemetry SDK/provider for manual code if data should enter the agent's pipeline.
- Choose a single export path per signal to a backend, unless fan-out is intentionally designed.
- For logs, decide explicitly between an OTLP appender or Collector stdout/file collection; avoid sending the same event via both paths to the same backend.
- Standardize service.name, service.instance.id, and instrumentation scope to trace emission sources.
- Change instrumentation or Collector pipelines step by step, test in staging, then roll out.
- After confirming duplicates are resolved, disable debug mode and save the verified configuration.

The Java Agent simplifies telemetry collection in the JVM, but reliability depends on knowing which agent is running, which configuration is effective, and which paths data traverses. By debugging layer by layer across JVM, SDK, instrumentation, Collector, and backend—and comparing span IDs, Resource, and instrumentation scope—development teams can distinguish true duplicates from valid spans. Each signal should have a clear instrumentation and export path; that is the foundation for operating OpenTelemetry reliably in Java/Spring Boot applications.
