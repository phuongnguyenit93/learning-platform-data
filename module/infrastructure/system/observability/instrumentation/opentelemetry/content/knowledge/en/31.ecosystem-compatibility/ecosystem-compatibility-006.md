# Deprecated OpenTracing/OpenCensus Shims: Identifying and Migrating Legacy Systems

OpenTracing and OpenCensus are the two predecessor instrumentation platforms to OpenTelemetry. In long-lived Java/Spring Boot applications, HTTP client, gRPC, database libraries, or business code may still call the APIs of those two platforms. OpenTelemetry Java provides shims so those legacy components can continue emitting telemetry through the OpenTelemetry SDK during migration.

These shims are now marked deprecated. That means the ecosystem recommends moving to native OpenTelemetry APIs and instrumentation; it does not mean every shim artifact has been deleted immediately or that applications using shims stop working overnight. You need to accurately identify legacy APIs, verify artifacts and versions, maintain a unified export path, and replace instrumentation incrementally with testing.

## 1. Distinguishing OpenTracing, OpenCensus, and OpenTelemetry

The two predecessor projects had different scopes:

- **OpenTracing** focused on a vendor-neutral tracing API for tracers, spans, scopes, and propagation.
- **OpenCensus** provided both tracing and stats/metrics, along with agent and protocol components.
- **OpenTelemetry** unifies the direction of both projects, providing APIs, SDKs, instrumentation, semantic conventions, and OTLP for traces, metrics, and logs.

| Platform | Primary Signals/APIs | Common Java Components |
| --- | --- | --- |
| OpenTracing | Traces | `io.opentracing.Tracer`, `Span`, `Scope`, `GlobalTracer` |
| OpenCensus | Traces and metrics/stats | `io.opencensus.trace`, `io.opencensus.stats`, `StatsRecorder` |
| OpenTelemetry | Traces, metrics, logs | `io.opentelemetry.api`, SDK, and OTLP exporters |

OpenTelemetry is not just a package rename. Data models, Context, metric instruments, semantic conventions, and export mechanisms can differ. A shim bridges an old API to the new SDK; it does not automatically turn every legacy instrumentation into native OpenTelemetry instrumentation.

## 2. What Does Deprecated Mean Today?

Distinguish three levels:

1. **Predecessor projects/APIs sunsetted:** OpenTracing and OpenCensus have been archived.
2. **Compatibility requirements in the OpenTelemetry Specification deprecated:** the project no longer requires new compatibility implementations across every SDK.
3. **Specific shim artifacts deprecated:** shim APIs are flagged as discouraged for new development, though they may still remain available to support legacy systems.

Current milestones:

| Item | Deprecated Milestone | Earliest Removal Milestone Stated in Specification |
| --- | --- | --- |
| OpenTracing compatibility requirements | March 2026 | No earlier than March 2027 |
| OpenCensus compatibility requirements | June 2026 | No earlier than June 2027 |

OpenCensus was archived in 2023. OpenTelemetry documentation also makes clear that deprecating compatibility requirements does not mean removing shims immediately; existing shims can continue to be supported during the transition period.

In OpenTelemetry Java, the READMEs of both the OpenTracing shim and OpenCensus shim warn of their deprecated status and recommend migrating to the OpenTelemetry API. Because artifacts and support levels can vary by release, check the README, Javadoc, and release notes for your exact version before upgrading.

## 3. Identifying Shims in a Java Codebase

Search for legacy imports and dependencies before changing configurations.

| Indicator | Likely Using |
| --- | --- |
| `io.opentracing.Tracer` | OpenTracing API |
| `io.opentracing.util.GlobalTracer` | OpenTracing global tracer |
| `io.opentracing.Span` and `io.opentracing.Scope` | OpenTracing manual instrumentation |
| `io.opencensus.trace.Tracing` | OpenCensus tracing |
| `io.opencensus.stats.Stats` | OpenCensus metrics/stats |
| `io.opencensus.exporter.*` | OpenCensus exporter |
| `opentelemetry-opentracing-shim` | Bridge from OpenTracing API to OpenTelemetry SDK |
| `opentelemetry-opencensus-shim` | Bridge from OpenCensus traces/metrics to OpenTelemetry |

Beyond source code, inspect the dependency tree because third-party libraries can pull in OpenTracing or OpenCensus APIs as transitive dependencies. Do not remove an artifact merely because it appears in the dependency tree; determine which library actually calls the API and whether a shim is providing compatibility for it.

## 4. The Two Shims Have Different Adapter Directions

Shim names can be misleading. Both feed legacy telemetry into the OpenTelemetry pipeline, but their API mechanisms are not identical.

- **OpenTracing shim:** takes an `OpenTelemetry` instance and creates an implementation of OpenTracing `Tracer`. Legacy libraries call the OpenTracing API; spans are recorded through the OpenTelemetry Tracer/SDK.
- **OpenCensus shim:** allows OpenCensus instrumentation to send trace spans into the OpenTelemetry trace pipeline; for metrics, the shim provides a `MetricProducer` so the SDK collects OpenCensus metrics.

~~~mermaid
flowchart TD
    A[Legacy OpenTracing instrumentation] --> B[OpenTracing Tracer shim]
    C[Legacy OpenCensus instrumentation] --> D[OpenCensus trace bridge]
    C2[OpenCensus stats] --> E[OpenCensus MetricProducer]
    B --> F[OpenTelemetry SDK]
    D --> F
    E --> F
    F --> G[OTLP exporter]
    G --> H[OpenTelemetry Collector]
    H --> I[Telemetry backend]
~~~

A shim is an adapter running inside the application process. It is not a Collector processor or receiver and does not replace configuring the SDK, Resource, sampling, exporters, or the Collector.

## 5. The OpenTracing Shim in Java

The OpenTracing shim lets an application use the OpenTelemetry SDK as its export foundation while unmigrated libraries continue calling the OpenTracing API.

Maven artifact:

~~~xml
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-opentracing-shim</artifactId>
</dependency>
~~~

Manage versions synchronously with the OpenTelemetry Java BOM or platform dependency management. Do not pin a shim version mismatched with the API/SDK without verifying the compatibility matrix.

Example creating an OpenTracing `Tracer` from an `OpenTelemetry` instance:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.opentracingshim.OpenTracingShim;
import io.opentracing.Tracer;
import io.opentracing.util.GlobalTracer;

OpenTelemetry openTelemetry = obtainConfiguredOpenTelemetry();

Tracer legacyTracer =
    OpenTracingShim.createTracerShim(openTelemetry);

GlobalTracer.registerIfAbsent(legacyTracer);
~~~

Once registered, legacy libraries obtain the tracer from OpenTracing `GlobalTracer` and record spans through the shim. `obtainConfiguredOpenTelemetry()` represents the instance already configured by the application, framework, or Java Agent; it is not a built-in OpenTelemetry API method.

If the Java Agent or Spring Boot integration already owns the global SDK, obtain the exact `OpenTelemetry` instance managed by the runtime. Do not spin up an extra standalone SDK just to initialize the shim, as doing so can create two pipelines, two Resource identities, or two separate exporters.

## 6. Verifying `GlobalTracer` Registration

`GlobalTracer.registerIfAbsent()` does not replace a previously registered tracer. If a framework or agent has already registered a different implementation, the new shim may never be used.

Before rollout:

- Identify what initializes the OpenTelemetry SDK.
- Identify what registers OpenTracing `GlobalTracer`.
- Check bootstrap ordering in the Spring context or application server.
- Confirm legacy libraries actually invoke the `GlobalTracer` configured by the application.
- Verify two tracer implementations are not competing.
- Generate a test trace and confirm legacy spans appear in the same backend alongside new OpenTelemetry spans.

Do not instantiate an OpenTelemetry SDK per Spring bean or per request. Providers and exporters typically have application-scoped lifecycles.

## 7. Keeping OpenTracing Instrumentation Running During Transition

Legacy code example:

~~~java
Tracer tracer = GlobalTracer.get();

Span span = tracer.buildSpan("inventory.reserve").start();
try (io.opentracing.Scope scope = tracer.scopeManager().activate(span)) {
    inventoryService.reserve(sku);
} catch (RuntimeException error) {
    span.setTag("error", true);
    throw error;
} finally {
    span.finish();
}
~~~

When the OpenTracing shim is properly registered, spans from this snippet can flow through the OpenTelemetry SDK and OTLP exporter. Operations can then be migrated one by one to the OpenTelemetry API:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

Tracer tracer = openTelemetry.getTracer("com.example.inventory");

Span span = tracer.spanBuilder("inventory.reserve").startSpan();
try (Scope scope = span.makeCurrent()) {
    inventoryService.reserve(sku);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(io.opentelemetry.api.trace.StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Do not keep both instrumentation blocks for the same operation after migration. If auto-instrumentation already creates spans for HTTP or database calls, custom spans should represent distinct business operations; otherwise, traces can become duplicated.

## 8. Crucial Limitation of the OpenTracing Shim: Baggage

OpenTracing and OpenTelemetry manage Context/Baggage differently. OpenTracing Baggage is attached to `SpanContext`; OpenTelemetry Baggage is held inside OpenTelemetry `Context`.

When Baggage is set via the OpenTracing API, it does not automatically show up in the OpenTelemetry API and is not injected by OpenTelemetry propagators as native Baggage. Consequently, a codebase using both APIs concurrently may produce spans properly while losing Baggage metadata across service boundaries.

If the application uses Baggage:

1. Inventory every place reading/writing Baggage via the OpenTracing API.
2. Migrate Baggage operations to the OpenTelemetry API as a coordinated batch of changes.
3. Verify the W3C Baggage propagator.
4. Confirm downstream services receive the expected key-values.
5. Do not place secrets or PII into Baggage.

Do not treat successful Trace ID linking as proof that Baggage is also propagating properly.

## 9. Semantic Conventions Can Alter Dashboards

OpenTracing instrumentations often emit tags following library or vendor conventions. OpenTelemetry instrumentations use standardized attributes and semantic conventions. Replacing an instrumentation library can change the emitted data:

- Span names.
- Tag/attribute keys.
- HTTP route and status attributes.
- Error representation.
- Database operation and query attributes.
- Resource service identity.
- Span kind or parent-child relationships.

A dashboard querying legacy tags may stop showing data after swapping instrumentation, even when traces continue exporting normally.

Before replacing a library, capture several representative traces, compare old and new schemas, and prepare updated dashboards/alerts. Collector transforms can provide a short compatibility window, but transforms do not replace updating consumers over the long term.

## 10. The OpenCensus Shim in Java

The OpenCensus shim supports applications using OpenTelemetry instrumentation that still depend on legacy libraries built on OpenCensus. It allows spans from both APIs to export through the same OpenTelemetry pipeline and preserves parent-child relationships when the bridge is configured properly.

Maven artifact:

~~~xml
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-opencensus-shim</artifactId>
</dependency>
~~~

This Java artifact may carry alpha status depending on the release. Check version, stability, and dependency compatibility before deploying to production. Do not confuse an artifact's presence in a repository with a promise of indefinite API stability.

For traces, the Java shim documentation describes adding the dependency so OpenCensus spans flow through the OpenTelemetry tracer. The application configures OpenTelemetry exporters; there is no need to initialize a parallel OpenCensus exporter just to ship those same spans.

## 11. OpenCensus Metrics Require Registering `MetricProducer`

For metrics, adding the dependency alone is not enough. The application must register the OpenCensus `MetricProducer` with `MeterProvider` so the OpenTelemetry `MetricReader` collects metrics from OpenCensus global state.

Example:

~~~java
import io.opentelemetry.opencensusshim.OpenCensusMetricProducer;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

PeriodicMetricReader reader =
    PeriodicMetricReader.builder(otlpMetricExporter).build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .registerMetricReader(reader)
        .registerMetricProducer(OpenCensusMetricProducer.create())
        .build();
~~~

`otlpMetricExporter` is a preconfigured `MetricExporter`. The API may change across releases; check the Javadoc for the artifact in use. Do not register duplicate `MetricProducer`s if the application framework already handles registration.

OpenCensus metrics are collected from global state via the producer mechanism. This does not convert every OpenCensus instrument into an OpenTelemetry instrument in source code; legacy code continues using the old API until migrated.

## 12. Scope of Bridged Metrics and Data Model Limits

The bridge can translate several OpenCensus metric/stat types to OpenTelemetry metrics. However, the two data models are not completely equivalent.

Points to check:

- Gauge, Counter, cumulative Histogram, and Summary have corresponding mappings depending on shim/version.
- Gauge Histograms are not necessarily required to be supported.
- OpenCensus may contain aggregation statistics without direct representations in OTLP.
- Attribute/context semantics may differ.
- Prometheus exporters may append type/unit suffixes under different conventions than the old OpenCensus exporter.
- Histogram buckets and temporality may require adjustment.
- Metric names/attributes may change after migration.

For example, OpenCensus supports Sum of Squared Deviations in some aggregations; the OTLP metric data model has no corresponding field to preserve this statistic intact. If dashboards or analyses rely on that statistic, define a replacement before retiring the old system.

## 13. Context Propagation When Migrating from OpenCensus

OpenCensus had its own propagation mechanisms, including `TextFormat` and `BinaryPropagation` in certain integrations. OpenTelemetry recommends W3C Trace Context for standard cross-service propagation.

When migrating:

- Identify current propagation formats across HTTP/gRPC/messaging.
- Configure the W3C TraceContext propagator in OpenTelemetry.
- If gRPC or legacy libraries still require OpenCensus `BinaryPropagation`, verify bridge/instrumentation support and configure it explicitly.
- Do not change propagation formats at the same time as major instrumentation changes without end-to-end tests.
- Verify Trace ID, parent Span ID, and sampling flags across every service.

Receiving a header does not mean traces are stitched accurately. Confirm child spans actually share the Trace ID and point to the expected parent.

## 14. Compatibility Limitations of the OpenCensus Trace Bridge

Some OpenCensus behaviors have no exact equivalent in OpenTelemetry:

| Legacy Behavior | Difference to Verify |
| --- | --- |
| Assigning a parent after span creation | OpenTelemetry determines the parent at span creation time |
| Adding links after span creation | OpenTelemetry does not support adding links post-creation |
| Per-span custom samplers | OpenTelemetry attaches samplers to `TracerProvider` |
| Debug/defer trace flags | May require closest mapping to supported `TraceFlags` |
| Proprietary binary propagation | Requires adapters/propagators matching libraries and transports |

If legacy code relies on these behaviors, the shim may not preserve semantics completely. Write targeted tests for those cases rather than assuming every API method maps one-to-one.

## 15. Identifying Legacy OpenCensus Agents and Protocols

Some systems do not only use the OpenCensus Java API, but also run the OpenCensus Agent or send the OpenCensus protocol to an older collector.

This is a separate migration track from in-process shims:

1. Deploy the OpenTelemetry Collector with the OpenCensus receiver and OTLP receiver if supported by the chosen distribution.
2. Configure equivalent processors/exporters and verify data reaches the backend.
3. Shift workloads sending the OpenCensus protocol to the new Collector's OpenCensus receiver endpoint.
4. Verify data and propagation.
5. Decommission the old OpenCensus Agent.
6. Migrate applications to the OpenTelemetry SDK/API and OTLP exporter.
7. Once no workloads emit the OpenCensus protocol, evaluate removing the legacy receiver.

Not every Collector distribution ships the same components. Check that the receiver is built into the binary and supported on your pinned version before designing the rollout.

## 16. Phased OpenTracing Migration

A practical roadmap:

1. **Inventory:** locate OpenTracing APIs, tracer implementations, instrumentation libraries, and global registrations.
2. **Prepare OpenTelemetry:** configure the SDK or establish Java Agent/framework SDK ownership.
3. **Add the shim:** expose an OpenTracing `Tracer` backed by the `OpenTelemetry` instance.
4. **Preserve the export path:** use exporters/Collector to continue shipping telemetry to the existing backend.
5. **Verify parity:** compare traces, parent-child relationships, sampling, and dashboards.
6. **Migrate instrumentation:** replace libraries or operations incrementally with OpenTelemetry APIs/instrumentation.
7. **Update consumers:** update dashboards, alerts, SLOs, and runbooks to new semantic conventions.
8. **Remove the shim:** only after no dependencies invoke the OpenTracing API.

Migration can proceed module by module or service by service. There is no need to rewrite an entire application in a single release if the shim satisfies current needs and has been tested.

## 17. Phased OpenCensus Migration

For applications using both traces and metrics:

1. Inventory OpenCensus Tracing, Stats, exporters, propagation, and agents/protocols.
2. Configure the OpenTelemetry SDK, Resource, and OTLP exporters.
3. Add the OpenCensus shim to preserve spans from legacy libraries.
4. Register `OpenCensusMetricProducer` if metrics bridging is needed.
5. Confirm parent-child traces and metric data points reach the backend.
6. Migrate one instrumentation library to its OpenTelemetry equivalent.
7. Compare metric names, units, attributes, histograms, and temporality.
8. Update dashboards/alerts.
9. Repeat for remaining libraries.
10. Remove the shim and OpenCensus dependencies once no code or library uses them.

If only OpenCensus traces are used without stats, do not add `MetricProducer`. If only metrics are used, clarify collection and exporter configuration; do not assume the trace bridge automatically activates the metrics bridge.

## 18. Migrating Third-Party Libraries

Many applications do not call OpenTracing/OpenCensus directly; third-party dependencies are often the source of legacy telemetry.

Build an inventory by category:

| Category | What to Check |
| --- | --- |
| Spring MVC/WebFlux | Old vs. new auto-instrumentation, span duplication |
| HTTP clients | Client spans, routes, statuses, and propagation |
| gRPC | Client/server spans and `BinaryPropagation` |
| Database/JDBC | DB spans, query attributes, and error semantics |
| Messaging | Producer/consumer spans, message headers, and links |
| Framework annotations | Legacy annotations such as `@Traced` and replacements |
| Logging | Trace context/MDC correlation if present |

Prefer actively maintained OpenTelemetry equivalents. When swapping an instrumentation library, observe the new data and update consumers before broad rollout. Do not simply bump a dependency version and assume the telemetry schema stays unchanged.

## 19. Avoiding Duplicate Instrumentation with the Java Agent

The Java Agent can automatically instrument Spring, HTTP clients, databases, and many libraries. Keeping legacy agents, OpenTracing plugins, OpenCensus instrumentation, and OTel Agent instrumentation enabled simultaneously can generate multiple spans for the same operation.

Check:

- Are two agents instrumenting the same framework?
- Do both auto-generated spans and custom spans cover the exact same operation?
- Are there two independent SDKs/providers or exporters?
- Are there multiple `GlobalTracer` registrations?
- Does one request produce two identical server spans or client spans?

Disable legacy instrumentations one by one via configuration, then confirm traces remain complete. Maintain one export path and one clear SDK owner per process.

## 20. Preserving Dashboards and Alerts During Migration

Shims maintain API compatibility, not identical output data across migrations. Swapping instrumentation or exporters can alter schemas.

Compare before/after:

- Span names and span kinds.
- Old tags vs. new attributes.
- Resource `service.name`/`version`/`environment`.
- Error status and exception events.
- Metric names, units, and data types.
- Histogram boundaries, counts, sums, and temporality.
- Baggage and propagation.
- Sampling and trace completeness.

Legacy dashboards can be kept alive temporarily using Collector transforms or dual pipelines, but avoid double-counting old and new data. Set a sunset date for compatibility dashboards and retire them only once owners confirm the new queries are accurate.

## 21. End-to-End Testing Before Removing Shims

A test suite should verify:

1. Requests entering Spring Boot create a server span.
2. Legacy OpenTracing spans are recorded through the OpenTelemetry SDK.
3. New OpenTelemetry spans can be children of legacy spans or vice versa via Context.
4. Outbound HTTP calls to another service preserve Trace ID and parent relationships.
5. OpenCensus spans export through the same trace pipeline.
6. OpenCensus metrics appear after collection when `MetricProducer` is registered.
7. Resource `service.name`/`version`/`environment` do not change unexpectedly.
8. Baggage and W3C propagation are tested explicitly.
9. Histograms, metric units, and attributes match the contract.
10. There are no duplicate spans or duplicate metric series.
11. Exporters/Collector show no unexpected send failures or refused data.
12. Updated dashboards and alerts reflect migrated data.

Test at least one synchronous flow, one asynchronous flow, and one cross-service boundary. For metrics, compare known values before/after bridging to catch scaling or aggregation discrepancies.

## 22. Rollback and Conditions for Removing Shims

During transition, maintain a controlled rollback path:

- Pin versions of the SDK, shims, agent, and instrumentation libraries.
- Save pre-change exporter/Collector configurations.
- Canary a single service or a fraction of traffic.
- Monitor missing spans, duplicate spans, and metric drift.
- Keep legacy dashboards available during the reconciliation window.
- Be ready to roll back dependencies/configs if propagation or export breaks.

Only remove a shim when:

- No code directly invokes the legacy API.
- No runtime libraries rely on the legacy API.
- No legacy instrumentation plugins remain active.
- Metrics/traces are verified through the OpenTelemetry API.
- Dashboards/alerts/consumers have switched over.
- The dependency tree contains no legacy shims or APIs outside approved exceptions.

Do not delete a shim just because a few application classes were updated; transitive libraries may still depend on the legacy API.

## 23. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| OpenTracing spans do not appear | Shim unregistered or SDK is not the exporting instance | Check `GlobalTracer` and OpenTelemetry ownership |
| OpenTracing and OTel create two separate traces | Context/propagators not wired properly | Check parent context and propagation |
| Baggage disappears | OpenTracing Baggage not read by OTel propagators | Migrate baggage API calls to OpenTelemetry |
| OpenCensus spans never reach backend | Missing shim or unconfigured SDK exporter | Check dependencies and OTel exporter |
| OpenCensus metrics missing | `OpenCensusMetricProducer` not registered | Register producer with `MeterProvider` |
| Incorrect metric values | Data model/unit/temporality mapping differs | Compare `MetricData` against the contract |
| Empty dashboards after migration | Semantic conventions or metric names changed | Update queries and dashboards |
| Trace contains duplicate spans | Agent and legacy instrumentation both active | Keep only one instrumentation per operation |
| gRPC traces split | Missing `BinaryPropagation` or context adapter | Check gRPC propagation |
| Build fails after SDK upgrade | Incompatible shim/API versions | Align BOM, JDK, and artifact versions |
| Shim no longer recommended | Specification and Java APIs are deprecated | Plan migration to native OTel APIs |

## 24. Migration Checklist

- [ ] Inventory OpenTracing/OpenCensus APIs and transitive dependencies.
- [ ] Distinguish runtime shims from Collector receivers/processors.
- [ ] Check deprecation status and release notes for the exact Java artifacts.
- [ ] Establish whether the Java Agent, Spring starter, or application owns the SDK.
- [ ] Use the OpenTelemetry SDK and OTLP exporter as the unified export path.
- [ ] For OpenTracing, create the tracer shim and verify `GlobalTracer` registration.
- [ ] For OpenCensus traces, add the bridge and verify parent-child relationships.
- [ ] For OpenCensus metrics, register `OpenCensusMetricProducer`.
- [ ] Test Baggage and W3C Trace Context explicitly.
- [ ] Verify gRPC `BinaryPropagation` if workloads still require it.
- [ ] Evaluate semantic conventions, metric units, and data model changes.
- [ ] Verify there is no duplicate instrumentation.
- [ ] Update dashboards, alerts, SLOs, and runbooks.
- [ ] Canary, compare data, and prepare a rollback plan.
- [ ] Migrate instrumentation incrementally to the OpenTelemetry API.
- [ ] Remove shims once no dependencies use the legacy APIs.

OpenTracing/OpenCensus shims serve as a bridge allowing legacy systems to continue emitting telemetry through OpenTelemetry while applications migrate incrementally. Deprecation is a signal to plan leaving legacy APIs behind, not an instruction to delete running artifacts immediately. For Java/Spring Boot, understand the direction of each bridge, configure a single unified SDK/export pipeline, verify limits around Baggage, propagation, metric data models, and semantic conventions, and migrate instrumentation and consumers in phases. Once no libraries depend on legacy APIs and new data is verified, remove shims to slim down dependencies and simplify the system.

## References

- [OpenTelemetry — Migrating from OpenTracing](https://opentelemetry.io/docs/compatibility/migration/opentracing/)
- [OpenTelemetry — OpenTracing Compatibility status](https://opentelemetry.io/docs/specs/otel/compatibility/opentracing/)
- [OpenTelemetry — OpenCensus Compatibility and migration path](https://opentelemetry.io/docs/specs/otel/compatibility/opencensus/)
- [Deprecating OpenTracing compatibility requirements](https://opentelemetry.io/blog/2026/deprecating-opentracing-compatibility/)
- [Deprecating OpenCensus compatibility requirements](https://opentelemetry.io/blog/2026/deprecating-opencensus-compatibility/)
- [OpenTelemetry Java instrumentation ecosystem](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java OpenTracing shim README](https://github.com/open-telemetry/opentelemetry-java/tree/main/opentracing-shim)
- [OpenTelemetry Java OpenCensus shim README](https://github.com/open-telemetry/opentelemetry-java/tree/main/opencensus-shim)