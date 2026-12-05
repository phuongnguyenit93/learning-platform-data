# Exporter Fails to Send Data

> **Chapter:** Troubleshooting
> **Scope:** Spring Modulith Documentation & Observability on Spring Boot. Focuses on diagnosing cases where module event metrics, module-entry spans, or other telemetry signals fail to appear in OpenTelemetry Collector or the observability backend even though the application processes business requests normally.

## 1. Understand the "Exporter Fails to Send Data" Symptom

The `shop` application is split into `orders`, `inventory`, and `payments` application modules. The team generated the module graph with Spring Modulith, exposed `/actuator/modulith`, published `OrderPlaced` from `orders`, and configured trace/metric export to OpenTelemetry Collector. Yet the dashboard shows no `module.events.published` data and no module spans, while REST APIs return HTTP 200.

The fault can occur **before the exporter, at the exporter, inside the Collector, or downstream of the Collector**. A log line containing `traceId` does not prove the trace was exported; HTTP 200 on `/actuator/modulith` only proves the architecture endpoint works. To find the root cause, determine **which signal is lost and at which stage**.

After this lesson, you will be able to:

1. Distinguish the module graph, Micrometer metrics, tracing, and data export mechanisms.
2. Inspect runtime dependencies, effective configuration, sampling, endpoints, protocols, and credentials.
3. Trace the path through OpenTelemetry Collector and the backend using observable evidence.
4. Use a controlled probe to separate signal creation failures from transport failures.
5. Verify the fix with regression tests, including cross-module context propagation.

**Priority rule:** inspect one layer at a time, record the evidence, and move to the next layer. Do not crank up sampling, enable global debug logging, or raise timeouts/queues across the board before knowing where data drops.

## 2. Telemetry Path Map

~~~mermaid
flowchart LR
    A["Business logic: orders, payments"] --> B["Spring Modulith instrumentation"]
    B --> C["Micrometer Observation / MeterRegistry"]
    C --> D["Tracing bridge + span exporter"]
    C --> E["Metrics registry / meter exporter"]
    D --> F["Collector OTLP receiver"]
    E --> F
    F --> G["Processors / routing / filter"]
    G --> H["Collector exporter"]
    H --> I["Trace/metrics backend"]
    I --> J["Query / dashboard"]
    K["ApplicationModules / Documenter"] --> L["Module graph / docs"]
    L -. "Static architectural data" .-> J
~~~

The diagram combines two push paths for diagnostic clarity. `Prometheus` typically **pulls (scrapes)** from `/actuator/prometheus`; in that model, the app does not actively push metrics along `E → F`. `Documenter` builds module documentation at build time, while `/actuator/modulith` publishes module structure via Actuator; **neither proves traces reached the backend**.

| Evidence | What It Actually Proves | What It Does Not Prove |
| --- | --- | --- |
| `/actuator/modulith` returns graph | Application module detection and Actuator are working. | Traces/metrics, tracer, or exporter are active. |
| `/actuator/metrics/module.events.published` has a value | Micrometer registered/recorded the domain event publish metric. | The metric was exported to Collector/backend. |
| Logs contain `traceId` / `spanId` | A trace context existed on the logging thread. | The span was sampled/exported or ingested by the backend. |
| Exporter logs show HTTP/gRPC success | An export request was accepted at the protocol layer by the target. | The backend stored it and the query UI displays the signal. |
| Collector reports `receiver accepted` | The Collector ingested the corresponding payload. | Processors kept it and downstream exporters delivered it. |
| Backend query returns new metric/trace | Data arrived where it can be queried. | Every business branch/module has full instrumentation. |

Spring Modulith provides module-entry spans for instrumented calls across module APIs. It also emits metrics:

- `module.events.published`: aggregate counter for published domain events.
- `module.events.published.$moduleIdentifier.$simpleEventTypeName`: per-module, per-event-type counter.

Module spans commonly carry `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`. **Missing these signals** may mean no event was published, the call bypassed instrumented points, component scope was wrong, or runtime instrumentation is absent; it is not automatically an exporter network fault.

## 3. First 10-Minute Isolation Procedure

To avoid guessing, fill out a compact incident card:

| Field | Example to Record |
| --- | --- |
| Running artifact | JAR SHA-256 / image digest, Git revision if available |
| Versions | Spring Boot, Spring Modulith, Micrometer, OpenTelemetry SDK/Collector |
| Environment | Profile, pod/host/namespace, management port, service name |
| Missing signal | Traces, metrics, or both; only module spans or all HTTP spans |
| Detection time | Absolute timestamp and time zone |
| Protocol | OTLP HTTP 4318, gRPC 4317, Zipkin, or Prometheus scrape |
| Effective destination | Resolved DNS/host/port/path after overrides |
| Evidence | Test request ID, counter value, exporter errors, receiver/collector counters |

Then follow the decision tree:

~~~mermaid
flowchart TD
    A["No data in dashboard"] --> B{"Does app generate signals?"}
    B -->|"No"| C["Check events, instrumentation, sampling"]
    B -->|"Yes"| D{"Right registry/tracer and exporter?"}
    D -->|"No"| E["Check runtime dependencies, profile, properties"]
    D -->|"Yes"| F{"Can app reach receiver?"}
    F -->|"No"| G["DNS, port, protocol, TLS, auth, timeout"]
    F -->|"Yes"| H{"Did Collector receive signals?"}
    H -->|"No"| I["Receiver/pipeline/route/firewall"]
    H -->|"Yes"| J{"Did Collector forward to backend?"}
    J -->|"No"| K["Processor/filter/queue/retry/exporter"]
    J -->|"Yes"| L["Query by service, timeframe, tenant, labels"]
~~~

**Quick reading tip:** if the metric appears in `/actuator/metrics` but not in the OTLP receiver, focus on the registry/exporter or transport. If Collector reports accepted yet the backend has no data, inspect the Collector pipeline and backend. If `/actuator/metrics` already lacks the metric, investigate metric creation first.

## 4. Check Dependencies in the Packaged Artifact

Spring Modulith's **Insight starter** includes Actuator support and module observability, yet still needs additional dependencies to export telemetry to receivers like OTLP/Zipkin. Docs modules that generate diagrams do not provide a trace exporter either.

Gradle Groovy DSL example for **Spring Boot 4.x compatible with Spring Modulith 2.2.x**, assuming the app already has the Spring Boot plugin and business starters:

~~~groovy
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Tracer/OTLP exporter: use Spring Boot's BOM.
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'

    // Only needed if pushing metrics via OTLP.
    runtimeOnly 'io.micrometer:micrometer-registry-otlp'
}
~~~

Example for **Spring Boot 3.5.x** with Spring Modulith on a Boot 3.5-compatible line (pick the exact BOM for your project):

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
    runtimeOnly 'io.micrometer:micrometer-registry-otlp'
}
~~~

**Common pitfall:** Boot 3.5 uses `management.otlp.tracing.*`; Boot 4.x uses exporter properties under `management.opentelemetry.tracing.export.otlp.*`. Boot 4.x docs also include shared OTLP properties across signals. Before editing YAML, confirm the framework version and which property names the binder recognizes. The two snippets above are **version-specific alternatives**, not a single set to merge together.

Inspect the packaged JAR:

~~~bash
# Only applies to Spring Boot-style executable JARs.
jar tf shop.jar | grep 'BOOT-INF/lib/spring-modulith'
jar tf shop.jar | grep 'BOOT-INF/lib/micrometer'
jar tf shop.jar | grep 'BOOT-INF/lib/opentelemetry'
~~~

On PowerShell, use `jar tf shop.jar | Select-String 'BOOT-INF/lib'`. If Gradle/Maven includes a dependency on the test classpath while the JAR lacks the runtime exporter, IDE tests may pass while deployments stay silent. Even when dependencies exist, inspect **auto-configuration conditions**: an exporter or registry might be disabled by a property, overriding bean, or a starter mismatched with the Spring Boot line.

**Better verification:** generate the dependency tree from the exact build producing the JAR, cross-check the running artifact's hash and active profiles/overrides; do not rely on a `build.gradle` from another commit.

## 5. Inspect Signal Sources Inside the Application

### 5.1. Start from the Most Basic Signal

When Actuator metrics are enabled and exposed on the management port, run:

~~~bash
curl -i http://localhost:19090/actuator/health
curl -sS http://localhost:19090/actuator/metrics
curl -sS http://localhost:19090/actuator/metrics/jvm.memory.used
curl -sS http://localhost:19090/actuator/metrics/module.events.published
~~~

Port `19090` is just an example. Without a separate management port, the default path is usually `/actuator` on the application port. If endpoints require authorization, authenticate with a valid test identity; do not disable security for a "quick check."

Interpreting results:

- `/actuator/metrics` returns 404/403: verify endpoint availability, `management.endpoints.web.exposure.include`, security, and target port first.
- `jvm.memory.used` has data while `module.events.published` is missing: `MeterRegistry` works; verify **whether a domain event actually published** and check Modulith instrumentation.
- Even JVM metrics are absent: check Actuator, `MeterRegistry`, custom registries/filters, and exposure configuration.
- `module.events.published` exists yet the dashboard is empty: isolate to **metric export or backend** instead of modifying event-publishing logic.

**Metrics can use lazy registration.** Trigger a test flow that publishes an event, capture counters before/after, and compare using the exact same tag set. With multiple replicas, send the request and read metrics on **the exact same instance**; otherwise load balancing will skew counts.

### 5.2. Distinguish Trace Errors from Context Errors

When module `orders` calls `inventory`:

1. HTTP server span exists, **module-entry span missing**: check Spring Modulith interceptors, module API bean placement, proxy invocation, version, and component scanning.
2. Module spans appear in separate traces: check `@Async`, task executors, Reactor, message brokers, and context propagation. The exporter may already be working fine.
3. Spans exist in-process/logs yet Collector receives nothing: focus on exporter, sampling, and networking.
4. No traces exist at all: check tracer bridge, SDK/no-op fallback, sampling, and exporter, and ensure an instrumented request actually ran.

Calling a method on the **same bean via `this.someMethod()`** can bypass the Spring proxy, so do not expect every internal method to produce a module span. When making outbound HTTP calls via `RestClient`/`WebClient`, use Spring Boot–configured builders so tracing context propagates; across executors or reactive pipelines, configure appropriate context propagation.

### 5.3. Use a Business-Independent Probe

If the app runs but telemetry presence is uncertain, create a small intentional probe in a test environment. For instance, enable a controller only under profile `telemetry-smoke`:

~~~java
package com.example.shop.diagnostics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("telemetry-smoke")
class TelemetryProbeController {

    private final MeterRegistry meters;
    private final ObservationRegistry observations;

    TelemetryProbeController(MeterRegistry meters,
                             ObservationRegistry observations) {
        this.meters = meters;
        this.observations = observations;
    }

    @PostMapping("/internal/telemetry-probe")
    String probe() {
        this.meters.counter("lesson.export.probe").increment();
        return Observation.createNotStarted("lesson.export.probe", observations)
                .observe(() -> "ok");
    }
}
~~~

This is a **sample application diagnostic snippet**, not meant to be added to production systems. Protect the endpoint with network policies and authentication in test environments, and remove the profile/probe after diagnosis. The `lesson.export.probe` metric tests the metric pipeline even before business events fire; `Observation` tests span emission when a tracing bridge is configured. If the probe reaches the backend while `module.events.published` does not, the fault lies in **Modulith's event source or instrumentation**, not the general OTLP channel.

## 6. Check Exporter Configuration for Your Exact Version

### 6.1. Boot 4.x Example: Pushing Traces and Metrics Over OTLP/HTTP

Staging example where an internal Collector exposes an OTLP HTTP receiver at `otel-collector:4318`:

~~~yaml
spring:
  application:
    name: shop

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,modulith"
  tracing:
    sampling:
      probability: 1.0  # Use only for short controlled tests.
  opentelemetry:
    tracing:
      export:
        otlp:
          transport: http
          endpoint: "http://otel-collector:4318/v1/traces"
  otlp:
    metrics:
      export:
        url: "http://otel-collector:4318/v1/metrics"
        step: 10s
~~~

On Boot 4, `spring-boot-starter-opentelemetry` supports OpenTelemetry/OTLP tracing. OTLP metric pushing is a separate path handled by `micrometer-registry-otlp`. Sharing one Collector **does not mean** a single exporter or single property covers every signal type.

### 6.2. Boot 3.5.x Example: Older Tracing Property Naming

~~~yaml
spring:
  application:
    name: shop

management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: "http://otel-collector:4318/v1/traces"
    metrics:
      export:
        url: "http://otel-collector:4318/v1/metrics"
        step: 10s
~~~

The Boot 3.5 example requires `micrometer-tracing-bridge-otel` and `opentelemetry-exporter-otlp` alongside Actuator; see `management.otlp.tracing.*` for tracing configuration. **Consult Javadoc/configuration metadata for your exact deployed version**, because upgrading Boot 3 → 4 can leave legacy properties silently inactive.

In real deployments, inject URLs/tokens via external configuration sources or a secret manager. Never put bearer tokens directly into docs, source code, debug commands logged to shell history, or dashboards.

### 6.3. OTLP/HTTP and OTLP/gRPC: Right Host Is Not Enough

| Component | OTLP over HTTP/protobuf | OTLP over gRPC |
| --- | --- | --- |
| Conventional default port | `4318` | `4317` |
| Signal path | `/v1/traces`, `/v1/metrics`, `/v1/logs` | Uses gRPC service/method, not HTTP paths |
| Request format | HTTP POST with Protobuf payload and appropriate content type | HTTP/2 gRPC and Protobuf |
| Typical misconfiguration | Pointing to root `/` or wrong `/v1/...`, proxy blocking POST. | Sending HTTP client traffic to gRPC receiver, mismatched TLS/h2c. |

The port values above are **conventions**, not guarantees that the Collector/ingress listens there. Environments with TLS, port mapping, or gateways must use actual deployment values.

**Do not use `curl GET http://host:4318/v1/traces` to conclude an exporter is broken.** OTLP ingest endpoints expect POST requests with valid payloads; a 404/405/415 from GET or empty POST proves at most that some HTTP handler was reached, not that valid span batches are accepted. A reliable test sends real signals from the app and checks Collector receiver counters or debug exporter logs.

## 7. Check Effective Configuration and Enable/Disable Flags

When the exporter stays silent, inspect **bound runtime values**:

- Active profiles (`spring.profiles.active`), `application-{profile}.yaml` inside/outside the JAR, and `spring.config.import`.
- Environment variables, system properties, command-line arguments, and platform-injected configs.
- Flags disabling exporters, registries, or SDKs; signs that exporter auto-configuration did not create beans.
- Signal-specific URLs overriding general URLs, especially on Boot lines supporting `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`.
- Sampling rate, Observation/Meter filters, service name, resource attributes, and backend tenant/namespace.

On Boot 4.x, key properties include `management.tracing.sampling.probability`, `management.opentelemetry.tracing.export.otlp.endpoint`, `management.otlp.metrics.export.url`, and their enable flags. With the OpenTelemetry SDK, `OTEL_SDK_DISABLED=true` or `management.opentelemetry.enabled=false` disables the SDK. A Micrometer metrics registry can still operate independently, so do not infer trace status from metrics.

When authorized in internal environments, `/actuator/env` and `/actuator/configprops` help inspect config sources/bindings; Spring Boot normally masks sensitive values. **Do not enable `show-values=always` or paste full `env` dumps into tickets**, since endpoints may contain secrets. If possible, print a redacted "effective config fingerprint": Boot/Modulith versions, active profiles, exporter types, host/port/path, sampling, and enable flags.

### Interfering Configuration Bugs

For example, in Kubernetes, `application-staging.yaml` sets the Collector to `otel-collector:4318`, while a Helm value sets `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` to a different service. Consequently, metrics arrive at Collector A, traces go to Collector B, and dashboards only query A.

On Boot 4.x, **signal-specific** settings can override the generic `management.opentelemetry.otlp.endpoint`. With OTel environment variables, generic endpoints often have `/v1/traces` or `/v1/metrics` appended per HTTP conventions, whereas signal-specific endpoints are taken literally as supplied. Always confirm the **post-binding** URL rather than guessing path concatenation.

## 8. Check Network, TLS, and Export Error Codes

Test strictly **from where the application process actually runs**. Inside a container, `localhost` refers to the app container itself, not the host machine or a Collector in another pod.

Basic connectivity checks:

~~~bash
# Run inside the app pod/container or an environment on the same network.
getent hosts otel-collector
nc -vz otel-collector 4318

# Test the HTTP/TLS path in use (does not send valid OTLP payload).
curl -v --connect-timeout 3 http://otel-collector:4318/
~~~

On PowerShell:

~~~powershell
Resolve-DnsName otel-collector
Test-NetConnection -ComputerName otel-collector -Port 4318
~~~

Minimal containers may lack these utilities; substitute approved internal diagnostic tools. **Successful DNS resolution and TCP connect do not prove the receiver accepts OTLP**.

| Symptom | Likely Error Category | Isolation Direction |
| --- | --- | --- |
| `UnknownHostException` / DNS failure | Wrong service name, DNS, or network namespace. | Check service discovery from the app pod/host. |
| `Connection refused` | No listener on that port, wrong service `targetPort`, Collector down. | Check target address, receiver binding, container/service ports. |
| Connect timeout | Firewall, NetworkPolicy, routing, proxy, or unresponsive target. | Check traffic in the app → collector direction, not just reverse. |
| `SSLHandshakeException` / certificate verify failed | CA/truststore, hostname/SNI, mTLS, or expired certificate. | Check certificate chain and TLS config; never disable TLS verification. |
| HTTP 401/403 | Missing/invalid token, auth header, tenant, or permissions. | Check secret injection, headers, and receiver/backend policy. |
| HTTP 404/405/415 | Wrong `/v1/traces`/`/v1/metrics` path, wrong HTTP method/media type, or ingress route. | Verify OTLP/HTTP receiver and exporter config; do not rely on GET probes. |
| gRPC `UNIMPLEMENTED` or HTTP/2 errors | Wrong protocol/port, proxy lacks gRPC support, receiver missing service. | Compare OTLP/gRPC vs. OTLP/HTTP, TLS/h2c, ingress rules. |
| HTTP 429/503, `RESOURCE_EXHAUSTED`, timeout | Overload or downstream backpressure. | Compare accepted/failed, queues, rate limits, Collector/backend resources. |
| HTTP 400 / `INVALID_ARGUMENT` | Invalid payload, attributes exceed limits, wrong encoding/protocol. | Inspect detailed error and processor/receiver config; avoid infinite retries. |

**Rule for auth errors:** verify the token is loaded and sent to the right target, logging only the presence of masked headers/tokens; never log raw secrets or run `curl -v` with real tokens in shared terminals/channels.

## 9. Inspect the Collector Stage by Stage

OpenTelemetry Collector only processes a signal when its **receiver is configured and attached to that signal's pipeline**. Defining `receivers.otlp` while forgetting to add `otlp` under `service.pipelines.traces.receivers` prevents traces from flowing as expected.

Example Collector config for **diagnosis in an isolated environment**, using the debug exporter to inspect data passing through the pipeline:

~~~yaml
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
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

This sample verifies **app → collector** without sending to production backends. Do not alter a shared Collector serving multiple apps just to turn on debug; run an isolated test Collector or dedicated diagnostic route if allowed. The debug exporter can print telemetry containing sensitive attributes, so restrict access and log retention.

Questions when inspecting the Collector:

1. Is Collector listening on `4318` and/or `4317` on the right interface, and do services/pods map the right ports?
2. Do `service.pipelines.traces` and `service.pipelines.metrics` list the OTLP receiver, processors, and exporters?
3. Do receiver counters rise after the probe? Internal metrics typically include `otelcol_receiver_accepted_*` or `otelcol_receiver_refused_*`.
4. What do downstream exporter counters and logs show? Usually `otelcol_exporter_sent_*` or `otelcol_exporter_send_failed_*` (verify exact names for your Collector version).
5. Are processors dropping/rewriting resource names or routing to another tenant? Tail sampling may deliberately drop traces.
6. Are queues/retries backed up, or is data dropped due to wait timeouts, memory limits, or restarts?

If `receiver accepted > 0` yet `exporter sent = 0`, focus on **processors, routing, queues, and exporters**. If `exporter sent` rises yet dashboards show nothing, check tenant, permissions, retention, ingestion lag, and backend query filters. Internal metrics are guides: depending on version and configuration, names may change or be disabled.

### When the Collector Is Overloaded or Unable to Deliver

Collector can queue, retry with backoff, and eventually **drop data** if downstream stays unreachable, queues fill, or retry windows expire. Reduce sampling/tag volume, inspect CPU/memory, tune queue/batch limits, and restore downstream health before scaling resources. Never set unbounded queues, as they can cause OOMs. When restart-safe durability is required, consult Collector docs and project infrastructure for persistent queues/storage; never assume default in-memory queues prevent data loss.

## 10. Distinguish Issues Across Three Common Exporter Types

| Delivery Model | How It Works | First Checkpoint |
| --- | --- | --- |
| **OTLP traces** | App/SDK sends sampled/batched spans to receiver, Collector forwards them. | Tracer/bridge, sampling, `/v1/traces` or gRPC endpoint, receiver accepted spans. |
| **OTLP metrics** | `OtlpMeterRegistry` pushes every `step` interval to `/v1/metrics`. | Meter exists in app, OTLP registry, `management.otlp.metrics.export.url`, receiver accepted metric points. |
| **Prometheus scrape** | Prometheus calls `/actuator/prometheus` every scrape interval. | Prometheus registry, endpoint exposure/access, target `UP` status, relabeling. |

With **Prometheus**, the app does not actively push metrics over OTLP. Diagnose using `curl` from the **Prometheus target network**, HTTP status of `/actuator/prometheus`, `scrape_configs`, `metrics_path`, `scheme`, TLS, auth, and target labels. If `/actuator/metrics` has the meter while `/actuator/prometheus` does not, check registry registration, meter filters, scrape timing, and Prometheus metric name conversion. Micrometer's `module.events.published` name will not look identical inside Prometheus.

With **OTLP metrics**, expect a delay of at least one `step` interval plus transport/ingest latency. Wait across several cycles when evaluating and check timestamps. With traces, sampling and batching are two separate steps: sampling can prevent spans from exporting; batching can export spans after the HTTP response already returned.

## 11. When Data Reached the Backend but Is Invisible

Some incidents reported as "exporter not sending" happen even when the exporter works fine:

- Dashboard filters mismatch `service.name`, `deployment.environment`, tenant, namespace, or application/module tags.
- Time range/timezone excludes the send window, or clock skew exists between app and backend.
- The trace was sampled, yet the query searches for another span name; module spans do not cover every method call.
- Metrics were renamed per backend conventions, labels merged, tags dropped, or cardinality limits hit.
- Collector exporter reported accepted, yet the backend ingestion pipeline is lagging, retention expired, or the user lacks view permissions.
- The backend displays only one signal type (traces or metrics) while the app sent the other.

Verify with easily searchable data: one test request with an exact timestamp, fixed `service.name`, one controlled probe counter increment, and a `traceId` from logs (never an ID containing secrets). When searching directly by `traceId`, confirm it was sampled; a log containing a `traceId` for an unsampled trace is valid behavior.

### Context Propagation Is Not an Exporter Bug

If `orders` publishes an event and `inventory`'s listener runs `@Async`, **two disconnected traces** may appear. Check the executor, `ContextPropagatingTaskDecorator`/Micrometer Context Propagation, Reactor context, and message broker propagation depending on your stack. After restoring context, verify span linkage; **never look solely at span counts** and conclude the exporter was fixed. Trace structure and parent/child/span links depend on actual context propagation.

## 12. Remediation Checklist and Acceptance Criteria

Proceed in order, capturing evidence at each gate:

| Gate | Action | Pass Condition |
| --- | --- | --- |
| **A. Artifact** | Inspect JAR/image, dependencies, and actual versions. | Modulith Insight/observability and matching tracer/exporter/registry present at runtime. |
| **B. Generation** | Send test HTTP request and business event; query Actuator metrics. | Meter and at least one observation/span appear for the instrumented flow. |
| **C. Configuration** | Verify active profiles, effective endpoints, enable flags, sampling, exporter type. | Runtime uses the intended URL, path, protocol, and registry/tracer. |
| **D. Transport** | Test DNS/TCP/TLS/auth from the exact process namespace. | Zero connection, certificate, or authorization errors. |
| **E. Collector ingest** | Check receiver metrics/logs or isolated debug exporter. | Collector ingests fresh signals after probe. |
| **F. Collector egress** | Check processors, filters, queues, retries, backend exporter. | Corresponding data forwards to backend with no abnormal drops. |
| **G. Query** | Search by time range, tenant, service, and trace ID. | Signals appear with expected service/module tags. |
| **H. Regression** | Exercise domain events, cross-module APIs, and async listeners. | Event metrics increment, module spans appear, context propagates as designed. |

### Practice Scenario: Missing Both Traces and Metrics

**Facts:** `/actuator/modulith` returns valid JSON and `/actuator/health` succeeds. `/actuator/metrics/module.events.published` shows a count, yet Collector records zero metric points. Dashboards show zero traces.

**Sound investigation path:**

1. Confirm runtime contains `OtlpMeterRegistry`, the tracing bridge/exporter, and exact dependencies for Boot 3.x/4.x. Without the OTLP registry, Actuator metrics can still display from another registry, so "local metrics exist" does not prove OTLP push is enabled.
2. Inspect `management.otlp.metrics.export.url` and the tracing endpoint for your exact version. If both point to `localhost:4318` inside the app pod while the Collector lives in another pod, identify this as a destination error.
3. Fix destinations via environment configuration, restart with the exact same artifact, and send a probe. Read receiver metrics to confirm accepted traces/metrics.
4. If metrics reach Collector while traces do not, check the tracing bridge, exporter, and sampling; with `management.tracing.sampling.probability=1.0` strictly on staging, send a new request and wait through the export flush cycle.
5. If Collector accepts yet backend queries remain empty, check exporter pipelines and tenant/time filters. Confirm the right service via `service.name`.
6. Conclude when probe metrics and traces appear, `module.events.published` increments after a real event, module-entry spans record instrumented cross-module calls, and no recurring exporter errors appear.

**Not complete** if you only changed one property without evidence of data arriving at Collector/backend. **Complete** when you pinpoint the failing stage, fix that stage, run a repeatable verification, and confirm no telemetry breaks in other business flows.

## 13. Operational Practices to Maintain

1. **Never export secrets:** avoid putting tokens, cookies, private certificates, sensitive payloads, or customer data into span attributes, event tags, or debug logs.
2. **Bound diagnostic sampling:** `1.0` helps brief troubleshooting, yet can overload production. Restore production sampling policies immediately after verification.
3. **Alert across stages:** monitor app event processing, Collector receiver accepted, exporter failed/dropped, and backend ingest/query independently.
4. **Record version/config fingerprints:** especially during Spring Boot/Modulith upgrades, collector image updates, or OTLP protocol changes.
5. **Protect Actuator:** restrict `/actuator/env`, `/actuator/configprops`, `/actuator/modulith`, and `/actuator/prometheus` by network and role per operational need.
6. **Do not treat test slices as real exporter proof:** Spring Boot may skip exporter auto-configuration in `@SpringBootTest`; integration checks must run with appropriate configs or deployed artifacts.

## 14. Key Takeaways and References

**Root-cause path:** always trace **signal created → registry/tracer → exporter → receiver → collector pipeline → backend → dashboard**. Every hop needs its own evidence. Spring Modulith covers module boundary instrumentation; Micrometer and Spring Boot handle bridges/registries/exporters; Collector and the backend handle ingest, processing, and queries.

Primary references (match your running branch):

1. [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module-entry spans, event metrics, Insight starter, and Actuator.
2. [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): bridge/exporter and `management.otlp.tracing.*`.
3. [Spring Boot 4.0 — Tracing](https://docs.spring.io/spring-boot/4.0/reference/actuator/tracing.html): OpenTelemetry starter and `management.opentelemetry.tracing.export.otlp.*`.
4. [Spring Boot 4.0 — Observability](https://docs.spring.io/spring-boot/4.0/reference/actuator/observability.html): OTLP exporters, environment variables, disabled SDK, and context.
5. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registries, OTLP metrics, Prometheus, and metrics endpoints.
6. [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure and endpoint security.
7. [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/): receiver/pipeline/exporter errors and signals to inspect.
8. [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/): retries, sending queues, and conditions that drop data.

**Version note:** Spring Boot 3.5 and 4.x use different dependency and configuration property names. Always cross-check documentation and configuration metadata for **the exact version pinned in your build** before editing configs or deployment scripts.
