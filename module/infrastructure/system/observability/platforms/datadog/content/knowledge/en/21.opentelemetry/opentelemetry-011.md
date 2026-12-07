# Migrating Instrumentation and Avoiding Overlapping SDKs

Migrating instrumentation means changing how an application generates telemetry while preserving visibility into required behavior. This work touches span-emitting code, auto-instrumentation libraries, context-managing SDKs, export paths, and queries consuming the data.

In the Datadog module, the goal of a migration is continuing to investigate errors and latency with metrics, logs, and traces, while avoiding duplicate recording, broken context, or unexpected collection costs.

## 1. Distinguish components before making changes

OpenTelemetry API, SDK, and instrumentation play different roles:

| Component | Role | Example |
|---|---|---|
| API | Interface for app code to record telemetry | Get tracer, create span, set attribute |
| Instrumentation | Observes an operation and calls the corresponding API or mechanism | Instrument HTTP server, JDBC, Kafka |
| SDK | Implements recording, processing, and telemetry management | TracerProvider, sampler, processor |
| Exporter | Sends telemetry to destination | OTLP exporter |
| Collector or Agent | Receives and processes data outside the app process | Enriches metadata, routes |
| Install or inject mechanism | Loads libraries into the workload | Java agent, operator, startup wrapper |

An application having an `opentelemetry-api` dependency does not mean it is running an extra SDK. Conversely, an application might not declare an agent in its Dockerfile yet still receive injection from the platform at deployment time.

Datadog recommends running a single SDK per application process to avoid duplicate instrumentation. Both the DDOT SDK and upstream OpenTelemetry SDK can consume instrumentation written with the OpenTelemetry API. [Instrument your applications](https://docs.datadoghq.com/opentelemetry/instrument/).

"One SDK" does not mean only a single provider object for every signal. Traces, metrics, and logs have separate providers. What matters is knowing which component owns initialization and export for each signal, avoiding two independent systems claiming responsibility for the same data.

### Different scenarios to distinguish

| Scenario | Meaning |
|---|---|
| OpenTelemetry API in code, one SDK supplied by agent | A valid deployment pattern when supported |
| Two independent tracing SDKs in the same process | Risk of competing context and instrumentation |
| Old SDK on instance A, new SDK on instance B | Can be used for canary or rollout |
| One SDK exports to Collector, Collector routes to two backends | Routing change; does not create a second SDK inside the app |
| Datadog Agent running out-of-process alongside OpenTelemetry SDK | Check data ingestion role; do not assume two in-app SDKs |
| Manual business span nested inside automatic HTTP span | May be intentional; verify meaning of each span |

Do not decide to remove a library solely because its name contains "OpenTelemetry." Identify whether it is an API, SDK, instrumentation, bridge, or exporter, and whether it is actually active.

## 2. Separate three migration goals

Three changes are often bundled into one task:

1. Changing backend or delivery path.
2. Changing the runtime SDK.
3. Changing instrumentation and data conventions.

For instance, an application already using the upstream OpenTelemetry SDK can send data to Datadog without changing SDKs. Installing an SDK and routing telemetry are two separate choices. [Using upstream OpenTelemetry SDKs](https://docs.datadoghq.com/opentelemetry/instrument/upstream_otel_sdks/).

If the goal is solely changing the OTLP destination, first see whether you can keep instrumentation and SDK untouched and only change the export pipeline. Swapping the SDK in the same batch creates multiple possible explanations for any shift on charts.

If the goal is using a feature requiring the DDOT SDK, plan the SDK swap and verify that feature by language, version, and dependent components. Do not assume being able to send OTLP means every Datadog feature is available. [Feature compatibility](https://docs.datadoghq.com/opentelemetry/compatibility/).

### A sufficiently clear goal statement

```text
Service: checkout-api
Current state: upstream OpenTelemetry Java agent
Goal: swap SDK, keep custom spans using OpenTelemetry API
Keep stable: service, environment, observed routes
Telemetry destination: existing Collector confirmed compatible
Initial scope: a small group of canary instances
Success: no duplicate spans, accurate cross-service traces, logs correlate
Rollback: pre-migration artifact and startup configuration
```

This is a decision-recording template, not a directive that every system must switch to the same SDK.

## 3. Inventory the actual state

Before editing, map the path for each signal:

```mermaid
flowchart LR
    I[Auto and manual instrumentation] --> S[SDK owning the signal]
    S --> P[Processors and exporter]
    P --> R[Agent or Collector]
    R --> D[Datadog]
    C[Build and inject mechanism] --> S
    E[Effective configuration] --> S
```

Effective configuration is the configuration the process actually receives after combining source code, environment variables, startup flags, base image, framework, and injection mechanisms.

Datadog's configuration migration guidance calls for inventorying where TracerProvider, MeterProvider, LoggerProvider, exporters, and intentional settings are registered before making changes. [Adapt an existing setup to DDOT](https://github.com/DataDog/opentelemetry-examples/blob/main/guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/ADAPT-EXISTING-CONFIG.md).

### Minimum inventory table

| Item | Information to record |
|---|---|
| Runtime | Language, version, framework |
| SDK | Distribution name, version, loading method |
| Auto instrumentation | Enabled libraries or integrations |
| Manual code | APIs, annotations, business wrappers |
| Providers | Who initializes each provider and when |
| Export | Protocol, endpoint, batching, retries |
| Context | Inject/extract format and async propagation |
| Identification | Service, environment, version, resource attributes |
| Sampling | Decisions in SDK, Collector, or elsewhere |
| Logs | Appender/bridge, stdout, collection path |
| Metrics | SDK, Micrometer, JMX, scrape, or DogStatsD |
| Additional features | Profiling, debugger, security, database monitoring |
| Intentional config | Disabled integrations, redaction, filters |

Do not save secrets or auth header values in the inventory table. Recording secret names and providers is enough to establish ownership.

### Easily overlooked activation sources

- Java: `-javaagent`, `JAVA_TOOL_OPTIONS`, app server config, base image, and SDK init code.
- Node.js: preload via `NODE_OPTIONS`, `dd-trace` bootstrap, OpenTelemetry init modules, and import order.
- Python: startup wrappers, auto-instrumentation, distro packages, site customization, and in-app SDK init.
- .NET: profiler installed by auto-instrumentation and OpenTelemetry configuration in host/DI.
- Go: SDK and wrappers compiled into the binary, build-time instrumentation tools, and init config.
- Kubernetes: annotations, operator, admission webhooks, init containers, library volumes, and injected env vars.

Do not treat this checklist as a list of variables to delete en masse. Each item is simply a place to look for evidence.

## 4. Establish one owner per instrumented operation

Even a single SDK can double-record if two instrumentations observe the same operation. For example, an HTTP client is instrumented by the agent while code also wraps the call in another integration describing the same request.

Datadog specifies using only one instrumentation per integration when combining OpenTelemetry instrumentation libraries with the Datadog SDK. Compatibility also depends on language and library. [Using upstream OpenTelemetry instrumentation libraries](https://docs.datadoghq.com/opentelemetry/instrument/ddot_sdks/instrumentation_libraries/).

A decision table could look like:

| Operation | Expected owner | Additional instrumentation |
|---|---|---|
| Receiving HTTP request | Chosen agent | Do not add a second tracing middleware for the same request |
| Outbound HTTP call | Chosen SDK integration | Do not wrap again with an equivalent integration |
| JDBC call | JDBC instrumentation | Keep separate business span if meaningful |
| Purchase policy check | Manual code using API | Keep because it describes a business step |
| Reading message | Chosen messaging integration | Verify consumer context and semantics |

Do not equate every pair of nested spans with duplicate recording. A server span and a business span can describe two distinct scopes. An HTTP call that genuinely retries can also produce multiple meaningful calls.

Before disabling instrumentation, write down "which operation does this span represent" and "is another span already describing that exact operation."

## 5. Choose a concrete migration path

### Keep current SDK, change export path

Applies when the current SDK and instrumentation already meet requirements. Main work is verifying receiver, protocol, metadata, and export path to Datadog.

In this case, do not add a second SDK just to gain a second exporter. If comparing two backends is required, design data routing from a single chosen source with cost and security controls.

### Keep OpenTelemetry API, swap implementation

Business code continues calling the standard API; changes focus on bootstrap, packages, or agent supplying the SDK, plus implementation-specific configuration.

For Java using the Datadog trace provider via the OpenTelemetry API, documentation guides depending only on the API, avoiding initializing another OpenTelemetry SDK, and enabling API support with `DD_TRACE_OTEL_ENABLED=true`. [OpenTelemetry API support for Java](https://docs.datadoghq.com/opentelemetry/instrument/ddot_sdks/api_support/).

This is API interoperability. Merely flipping this flag is insufficient to conclude traces switched to OTLP or that all signals changed delivery paths.

### Switch between upstream SDK and DDOT SDK

Current documentation notes DDOT SDKs are in Preview. The migration path may replace packages, auto-instrumentation images, or build-time instrumentation tools while retaining OpenTelemetry API instrumentation. Implementation-specific provider, processor, and exporter configs must be reviewed. [Using DDOT SDKs](https://docs.datadoghq.com/opentelemetry/instrument/ddot_sdks/).

Therefore, list what stays and what changes:

| Keep when compatible | Review or replace |
|---|---|
| Custom spans using standard API | Self-registration code for SDK/provider |
| Standardized business attributes | SDK-specific span processors |
| Agreed service and environment names | Manually initialized exporters |
| Decisions on which integrations to disable | Agent or auto-instrumentation image |
| Verification scenarios | Features only supplied by old implementation |

When migrating in reverse toward the upstream SDK, code depending on Datadog-specific APIs must also be evaluated. Standard APIs reduce edit scope, yet do not guarantee every extension transfers unchanged.

## 6. Java example: keep custom spans and remove overlapping bootstrap

Suppose `checkout-api` runs an agent injected by the platform. A change adds code creating `SdkTracerProvider`, `OpenTelemetrySdk`, and an exporter inside the app to create custom spans.

Problematic structure:

```text
Agent auto-instruments HTTP/JDBC and manages SDK
                     +
App creates another tracing SDK/provider/exporter
                     +
Business instrumentation unclear which provider it gets
```

To add business spans, use the API supported by the agent rather than initializing an independent SDK. The OpenTelemetry Java agent exposes GlobalOpenTelemetry so API code accesses the active implementation. [Extending instrumentations with the API](https://opentelemetry.io/docs/zero-code/java/agent/api/).

### API-only custom instrumentation

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class CheckoutInstrumentation {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("checkout.business");

    private CheckoutInstrumentation() {
    }

    public static void validateCart(Runnable validation) {
        Span span = TRACER.spanBuilder("checkout.validate_cart").startSpan();
        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("checkout.validation.type", "policy");
            validation.run();
        } catch (RuntimeException error) {
            span.setStatus(StatusCode.ERROR, "validation_failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
```

This example creates a span for the business validation step, sets it as the current context for the synchronous scope, and ends the span. It creates no provider, registers no global SDK, and configures no exporter.

The error description here is a bounded value, avoiding automatically recording full error text that could hold sensitive data. If exception events are needed, add them only after defining an appropriate data policy.

This is a synchronous Java example. If `validation` only launches async work and returns immediately, the span above will end before the real work completes. In that case, instrument along the async lifecycle and propagate context properly.

### Changes in bootstrap

For the goal "agent owns tracing," inspect and remove redundant independent tracing SDK initialization:

```text
Review:
- Creating a separate SdkTracerProvider in application startup
- Registering global OpenTelemetrySdk from the application
- Creating a second BatchSpanProcessor and tracing exporter
- Registering HTTP/JDBC instrumentation duplicating the agent

Keep when appropriate:
- OpenTelemetry API dependency
- Business custom spans
- Defined attributes
- One chosen agent loading mechanism
```

Removing SDK/exporter dependencies must follow signals and the dependency graph. If another library still uses that package for logs or metrics supported under the current architecture, resolve the dependency path before deleting it.

Do not swap `buildAndRegisterGlobal()` for another global registration style just to silence an "already registered" error. Fix actual bootstrap ownership.

## 7. Avoid loading two Java tracing agents

An illustrative configuration to avoid:

```text
-javaagent:/opt/telemetry/dd-java-agent.jar
-javaagent:/opt/telemetry/opentelemetry-javaagent.jar
```

Both tracing agents can instrument common libraries simultaneously. Swapping the order of the two flags is not a method for controlling duplicate data.

Choose one of the two target configurations after verifying compatibility:

```text
Target using Datadog Java agent:
java -javaagent:/opt/telemetry/dd-java-agent.jar -jar checkout-api.jar

Target using upstream OpenTelemetry Java agent:
java -javaagent:/opt/telemetry/opentelemetry-javaagent.jar -jar checkout-api.jar
```

Paths are illustrative; this is not a complete export configuration. Choose organization-approved versions, endpoints, credentials, and signal settings per implementation.

Check both command-line flags and flags injected via the environment. Deleting a line in the entrypoint is insufficient if `JAVA_TOOL_OPTIONS` or an operator keeps loading the other agent.

An agent serving a different purpose, such as a separate diagnostic tool, is not automatically a second tracing SDK. Evaluate compatibility by actual functionality rather than banning every process from having more than one Java agent.

### Selectively disabling instrumentation

The upstream OpenTelemetry Java agent supports `otel.instrumentation.[name].enabled=false` to disable a specific integration. Integration names must be checked against the list for your version. [Suppressing specific instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/disable/).

Illustrative property example:

```text
-Dotel.instrumentation.jdbc.enabled=false
```

Apply only when JDBC instrumentation has another owner and you have verified no gaps appear. Do not copy this property to the Datadog SDK assuming it has identical effect.

Disabling all instrumentation on an agent also does not fully resolve independent packages, providers, exporters, and context. The target architecture should clearly show which mechanism remains active after migration.

## 8. Other runtimes also need one clear bootstrap site

### Node.js

Avoid letting a platform preload initialize tracing while the app also creates an independent `NodeSDK` for the same tracing path. Also verify instrumentation loads before the libraries to be instrumented.

A migration bug can appear in two directions:

- Keeping both old and new bootstraps: two systems patch or create spans together.
- Removing old bootstrap but placing new bootstrap after frameworks are imported: instrumentation may be missing.

Initialization order and supported APIs depend on version. Follow the guide for the exact distribution rather than splicing init snippets from two separate guides into one file.

### Python

Check which wrapper launches the app and whether startup code still invokes its own SDK configuration. Task queue workers, web servers, and forked processes can have distinct initialization lifecycles.

Document whether providers are created before or after worker processes fork and who manages shutdown. Do not use a single web request test to conclude all background workers migrated properly.

### .NET

Distinguish profiler-based auto-instrumentation from in-app OpenTelemetry registration. Record which instrumentations, Activity sources, meters, and exporters are configured on the host.

When switching implementations, check whether old registrations remain active. Do not remove every OpenTelemetry package just because a new profiler appeared; verify what each package does.

### Go

Check wrappers, middleware, global providers, and build-time instrumentation tools. A fresh binary may still embed old instrumentation even when manifests only changed environment variables.

For compiled runtimes, rollback requires the matching artifact. Changing environment variables alone will not revert instrumentation compiled into the binary.

## 9. Control injection on Kubernetes

The OpenTelemetry Operator can inject and configure auto-instrumentation libraries for workloads via `Instrumentation` resources and annotations. Therefore, inspect the actual Pod after mutation alongside the source configuration. [Injecting auto-instrumentation](https://opentelemetry.io/docs/platforms/kubernetes/operator/automatic/).

An illustrative scenario:

```text
Base image already has tracing bootstrap A
          +
Workload annotation asks operator to inject B
          +
Another admission policy still injects library A
```

To migrate with control:

1. Identify the controller or team owning each injection mechanism.
2. Select exactly one mechanism for the canary workload.
3. Inspect init containers, volumes, command, args, and environment after mutation.
4. Cross-check startup logs and actual SDK versions.
5. Recreate workloads via rollout; do not assume existing Pods switch SDKs on their own.

Do not change an annotation and conclude the library inside the running process changed. Verify the actual image or loaded library.

Nor should you disable cluster-wide injection to fix a single service. Scope changes to the workload and use defined platform configurations.

## 10. Preserve trace context across the transition

During rolling deployments, instances may run different SDKs. They must exchange context in a compatible format.

Datadog supports multiple propagation formats, including Datadog and W3C Trace Context; inject and extract settings can differ. Dedicated Datadog variables take precedence over `OTEL_PROPAGATORS`, so inspect the effective configuration. [Trace context propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/).

Service example:

```mermaid
flowchart LR
    G[Gateway] --> A[Old Checkout instance]
    G --> B[New Checkout instance]
    A --> P[Payment]
    B --> P
    B --> Q[Queue]
    Q --> W[Worker]
```

The test suite must cover:

| Path | What to confirm |
|---|---|
| Gateway → old instance | Pre-migration baseline behavior |
| Gateway → new instance | Trace continues accurately |
| New instance → old payment | Two-way context compatibility |
| Old instance → new dependency | Parent preserved when downstream changes |
| Producer → queue → consumer | Context carried properly in messages |
| Internal async tasks | Context not lost across thread switches |

For each request, compare trace ID, parent span ID, and structural relationships per expected semantics. Do not compare only displayed ID strings in two logs, as display formatting may differ.

Do not alter sampling by manually editing header flags without understanding the SDK. Context propagation and sampling decisions interact yet remain two distinct parts to verify.

Never put customer identifiers or secrets into baggage for migration convenience. Baggage can traverse multiple calls and cross service boundaries.

## 11. Preserve the telemetry data contract in use

A telemetry contract is the set of meanings that dashboards, monitors, investigative queries, and operators depend on.

An SDK swap can change operation names, attribute names, span kinds, resources, units, or aggregations. Separate valid changes from new semantics from collection bugs.

| Contract element | Question to check |
|---|---|
| Service | Did it change to unknown or a different name? |
| Environment | Does canary accidentally land in production queries? |
| Version | Can old and new rollouts be distinguished? |
| HTTP route | Is route still normalized, or did it turn into a URL with IDs? |
| Errors | Are synthetic errors recorded as expected? |
| Duration | Are unit and measurement scope still equivalent? |
| Database | Are needed calls visible, and sensitive data avoided? |
| Metrics | What happened to names, types, dimensions, and temporality? |
| Logs | Does trace context enter records and get parsed accurately? |

Datadog recommends against setting `DD_*` and `OTEL_*` variables describing the same concept simultaneously in ways that create conflicting values. Pick one convention and verify mapping per SDK. [OpenTelemetry environment variable interoperability](https://docs.datadoghq.com/opentelemetry/config/environment_variable_support/).

Example configuration requiring clarification:

```text
DD_SERVICE=checkout
OTEL_SERVICE_NAME=checkout-api

DD_ENV=production
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=staging
```

Do not guess which value wins by order of appearance in a file. Standardize the configuration source, inspect actual runtime values, and confirm data after ingestion.

If semantic shifts require updating monitors, prepare new monitors based on observed data. Do not bulk-rename every query without confirming both metrics share the same meaning.

## 12. Metrics and logs must be migrated separately

Swapping the tracing SDK does not prove logs and metrics travel the right path. A service may have multiple valid measurement sources, yet each source needs a clear owner and purpose.

### Avoid duplicate metrics

For instance, a checkout count counter may exist in both Micrometer and the OpenTelemetry API. If both increment per request and map to the same backend name, totals can double.

Illustrative measurement source table:

| Measurement | Chosen source | What to check during migration |
|---|---|---|
| Completed checkouts | One business instrument | Not incremented in both old and new wrappers |
| HTTP duration | Chosen instrumentation | Units, dimensions, and measurement scope |
| JVM memory | Designated runtime source | Do not accidentally enable a second equivalent path |
| Messages processed | Consumer instrumentation or chosen business metric | How retries are counted semantically |

A business counter and an APM request metric can both be useful because they answer different questions. The problem is summing them as one source and calling that throughput.

### Avoid duplicate logs

For example, Logback has an old appender exporting OTLP, a new appender also exporting OTLP, while stdout continues to be collected by the platform. Determine which data is genuinely duplicated and which path to keep.

When changing providers or appenders:

- Check whether logger bridges are registered twice.
- Confirm logs inside an active span carry expected context.
- Inspect multiline exceptions or JSON bodies after the pipeline.
- Test logs outside requests to know behavior without a span.
- Verify flush on shutdown and short-lived tasks.

Do not drop an appender merely because logs fail to link to traces. The fault may lie in lost context or post-ingestion parsing mappings.

## 13. Spot duplicate data with evidence

Symptoms to investigate:

| Symptom | Hypothesis | Additional evidence |
|---|---|---|
| Two server spans nearly simultaneous | Two instrumentations intercepting the same request | Scope, SDK metadata, startup command |
| One operation splits into two traces | Two independent contexts/providers | Headers, trace IDs, and bootstrap |
| Span count surges after rollout | Overlapping instrumentation or broader coverage | Compare span types on identical scenario |
| Metric nearly doubled | Two writers or two export paths | Cross-check instrument sources and known load |
| Identical log appears twice | Duplicate appender or collector path | Timestamps, content, source, and pipeline |
| "provider already registered" warning | Multiple global initializers | Stack/bootstrap and startup order |
| Missing spans after removing SDK | Accidentally removed instrumentation owner | Check enabled integrations and lifecycle |

Scope and metadata are clues, not conditions always present or sufficient to conclude. Combine runtime inspection with data checks.

### A controlled comparison

Suppose a test scenario sends 40 requests with no retries, each producing:

- One server span.
- One cart-validation business span.
- One HTTP client span calling payment.

The illustrative expectation is 120 spans across those three roles if instrumentation, sampling, and the entire export path retain everything. After migration, if 160 spans appear, identify which span type increased. If every request has two HTTP client spans for the same outbound call, that gives a concrete investigation lead.

These exact numbers do not apply by default to every application. Frameworks can create additional valid internal spans. First establish the expected span set for your own scenario.

Do not fix duplicate spans by lowering sampling or randomly dropping half the data in the Collector. That hides symptoms while keeping the overhead of two instrumentations inside the app.

## 14. Canary by instance group, not by installing two SDKs to compare

A practical migration sequence:

### Phase 1: record the baseline

Using the current version, generate test load covering successful requests, errors, slow requests, and async processing. Record app metrics, trace structure, log correlation, CPU, memory, and latency.

### Phase 2: prepare the new artifact

Swap to the chosen bootstrap or instrumentation image. Remove overlapping provider/exporter registrations while keeping compatible API instrumentation and intentional settings. Inspect config after injection.

### Phase 3: migrate a small group

Old instances run the old SDK; canary runs the new SDK. Use version or bounded deployment metadata to distinguish them while keeping service aligned to the agreed model.

Run the same scenario and compare behavior. In production, load across the two groups may differ, so normalize by request count, request type, and time window.

### Phase 4: expand based on evidence

Expand only after explaining material discrepancies. After each step, verify both telemetry and application health.

### Phase 5: finish configuration cleanup

Remove unused legacy config at the right ownership sites: bootstrap, dependencies, deployment manifests, and injection mechanisms. Update delivery diagrams, owners, and rollback artifacts.

Comparing on separate instances avoids having two SDKs mutate the same process. If two backends must receive the same source, design that in the routing layer with clear responsibilities.

## 15. Completion criteria and rollback

An acceptance checklist should specify concrete evidence:

| Check group | Illustrative completion criterion |
|---|---|
| Initialization | Single chosen SDK active, no competing bootstraps remain |
| Integrations | Every key operation has an identified instrumentation owner |
| Traces | Test requests show expected structure and parent relationships |
| Propagation | Flows across old/new services and queues succeed |
| Metrics | Test totals, units, and dimensions accurate |
| Logs | Error logs searchable and properly linked |
| Metadata | Service, environment, version consistent |
| Features | Required capabilities verified independently |
| Resources | Overhead stays within team-defined budget |
| Cost | Collection volume changes are explained |
| Rollback | Defined artifact, config, and application scope ready |

Do not apply one universal overhead threshold to every system. Teams must choose thresholds based on resources, SLOs, and actual load.

### Signals to halt rollout

- Critical traces split or lose cross-service relationships.
- Unexplained surge in recorded volume.
- Signals used by active alerts go missing.
- Repeated startup or provider registration errors.
- Application errors, latency, or resource consumption exceed bounds.
- Mandatory features fail under the new combination.

Rollback means redeploying the pre-defined artifact and configuration. Relevant injection mechanisms must also be restored; changing one variable inside a container does not revert binaries or agents.

Do not delete historical data to make dashboards appear continuous. Record the timestamp of the instrumentation change and explain the transition point in analyses.

## 16. Case study: duplicate HTTP spans after changing deployment platform

The checkout team moved to a new cluster. The application image already contained an OpenTelemetry bootstrap. The new cluster also injected Datadog tracing into the same workload.

After deployment, the team observed:

- Some requests had two nearly simultaneous server spans.
- HTTP client span count increased even though payment calls stayed steady.
- Logs occasionally linked to a different trace from the one being viewed.
- CPU rose at the exact time of rollout.

### Investigation

The team compared command lines and environments inside actual Pods, finding two loading mechanisms. They also confirmed application code registered a separate exporter.

These observations carried more weight than the hypothesis "Datadog is duplicating traces on its own," because they pointed to multiple owners inside the process.

### Remediation

1. Select the target implementation based on feature requirements.
2. Disable the other injection mechanism for the canary workload.
3. Keep custom spans using the compatible API.
4. Remove the redundant tracing SDK bootstrap and independent exporter.
5. Verify metadata, propagation, and integrations.
6. Re-run load tests before expanding rollout.

### Verification

The team did not stop at checking that span count dropped. They verified requests still carried business spans, HTTP client calls still linked to payment, error logs used the right context, and business metrics still matched test load.

That is the difference between "less data" and "properly migrated instrumentation."

## 17. Exercise: designing a migration

A Spring Boot service currently has:

- An agent auto-instrumenting HTTP and JDBC.
- Custom spans written with the OpenTelemetry API.
- A starter auto-configuring the OpenTelemetry SDK.
- Micrometer sending business metrics.
- Logback writing stdout, plus an OTLP appender.
- A Kubernetes operator capable of injecting instrumentation.

The team wants to change SDKs to standardize on a new platform.

Create a plan table for each component:

| Component | Keep, replace, or remove | Owner after migration | Required evidence |
|---|---|---|---|
| Current agent | Decide per goal | Specify clearly | Actual loaded SDK |
| Starter SDK | Review bootstrap | Specify clearly | No overlapping provider registration |
| Custom spans API | Evaluate compatibility | Business code | Spans remain in traces |
| Micrometer | Keep or migrate per separate plan | Chosen metric source | Accurate totals and units |
| Logback/appender | Define log path | Chosen export path | No duplicates, valid context |
| Operator injection | Define application scope | Platform team | Mutated Pod matches target |

Then design a scenario covering successful requests, failed requests, slow dependencies, retries, and async tasks. Document pre-run expectations, canary identification, rollout halt thresholds, and rollback artifacts.

A complete plan must answer four questions: which component creates the data, which implementation processes it, which path delivers it to Datadog, and what evidence proves each operation is recorded exactly once with the intended meaning.