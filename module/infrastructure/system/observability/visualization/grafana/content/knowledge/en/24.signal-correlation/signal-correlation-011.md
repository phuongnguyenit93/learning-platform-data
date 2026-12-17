# Comparing Correlation Capabilities by Data Source and Version

> **Chapter:** Signal Correlation  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal correlation, access control, and provisioning. This lesson compares capabilities across Grafana core, datasource plugins, backends, instrumentation, and OpenTelemetry pipelines.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the roles of Grafana core, datasource plugins, storage backends, instrumentation SDKs/agents, and OpenTelemetry Collector.
2. Explain why a feature visible in Grafana's UI can still fail if the backend has not stored the data or the application does not emit the required context.
3. Read a capability matrix across four levels: natively supported, configuration required, version/plugin dependent, and no direct correlation.
4. Compare paths for metrics → traces, metrics → logs, logs → traces, traces → logs, traces → metrics, and traces → profiles.
5. Identify prerequisites for exemplars, Loki derived fields, Tempo trace-to-logs, correlations, data links, service graphs, and profile integrations.
6. Collect actual running versions of Grafana, plugins, Prometheus, Loki, Tempo, Pyroscope, and OpenTelemetry components.
7. Build a compatibility matrix documenting versions, configurations, schemas, permissions, and test results rather than relying solely on feature names.
8. Recognize limitations caused by sampling, retention, clock skew, tenant isolation, label mismatches, and datasource permissions.
9. Design fallbacks when a correlation path is unsupported in the current stack.
10. Complete an end-to-end capability test lab and record PASS/FAIL/BLOCKED/NOT APPLICABLE evidence.

**Central question:** “For the exact versions currently running, which component generates, stores, queries, and renders each link between metrics, logs, traces, and profiles?”

## 2. Correlation Is a Chain Capability, Not a Single Button

A correlation journey requires multiple components working together:

~~~mermaid
flowchart LR
    A["Application / SDK"] --> B["Context propagation"]
    A --> C["Metrics + exemplars"]
    A --> D["Structured logs"]
    A --> E["Traces / spans"]
    A --> F["Profiles"]
    B --> E
    C --> G["Prometheus / metrics backend"]
    D --> H["Loki / log backend"]
    E --> I["Tempo / trace backend"]
    F --> J["Pyroscope / profile backend"]
    G --> K["Grafana core + datasource plugins"]
    H --> K
    I --> K
    J --> K
    K --> L["Data links / correlations / Explore"]
~~~

Grafana provides UI and navigation mechanisms, yet it cannot invent trace IDs inside logs, propagate context across message queues, or recover exemplars Prometheus never stored.

### 2.1. Five Layers to Distinguish

| Layer | Responsibility | Example Components | Check Question |
|---|---|---|---|
| Application/instrumentation | Emits metrics, logs, spans, profiles; injects/extracts context | OpenTelemetry SDK, agent, profiler | Are trace ID and service attributes present? |
| Pipeline/collector | Receives, processes, standardizes, filters, exports telemetry | OpenTelemetry Collector, Alloy, or compatible pipeline | Are attributes dropped or renamed? |
| Backend | Stores and queries each signal type | Prometheus, Loki, Tempo, Pyroscope | Does the backend ingest and retain linking fields? |
| Datasource plugin | Translates queries and results between Grafana and backends | Prometheus, Loki, Tempo, Pyroscope plugins | Does the plugin support the feature at this version? |
| Grafana core/UI | Renders panels, Explore, links, correlations, and context | Grafana dashboards/Explore | Does the UI render cleanly and preserve context? |

A correlation path only works when all involved layers align. When one layer is missing, identify that exact gap rather than blindly upgrading every component.

## 3. Support Levels in the Capability Matrix

This lesson uses four statuses:

| Status | Meaning | Example |
|---|---|---|
| Native / available | Component provides baseline support within its scope | Prometheus querying metrics; Loki querying logs |
| Configuration required | Capability exists but requires configuring datasources, field mappings, feature flags, or permissions | Loki derived field pointing to Tempo |
| Version/plugin dependent | Availability or behavior varies by Grafana core, plugin, backend, or edition | Correlations UI, trace-to-logs options |
| No direct correlation | Component does not build this link itself; requires an intermediate layer or extra data | Metrics cannot pinpoint a single request's logs without trace ID/time/service context |

**Do not treat “supported” as meaning enabled or tested.** Version capability does not mean deployment config enabled it, instrumentation emitted data, or user accounts hold permissions.

### 3.1. Four Questions for Every Capability

1. Does the capability exist? Do the core/plugin/backend versions implement that mechanism?
2. Does the data exist? Do instrumentation and pipelines emit and store required fields?
3. Is the configuration set? Are datasources, mappings, feature flags, links, and tenants accurate?
4. Are permissions and tests verified? Can the target user role open destination data and do results align?

If any answer is “no,” that correlation path is not ready for operations.

## 4. Capability Map by Source

| Component | Primary Data Type | Common Correlation Capabilities | Does Not Handle Alone |
|---|---|---|---|
| Grafana core | UI, dashboards, Explore, links | Data links, correlations, context navigation, exemplar visualization (version-dependent) | Does not instrument apps or store telemetry |
| Prometheus | Metric time series | Stores/queries exemplars if config and version support; labels enable filtering/grouping | Not a log or trace store |
| Loki | Logs | Queries streams/log fields; derived fields and trace links if datasource/Grafana support | Does not generate trace context in apps |
| Tempo | Distributed traces | Trace search; trace-to-logs; service graph/metrics integration per config | Does not generate logs or profile samples |
| Pyroscope | Continuous profiles | Queries profiles by service/labels/time; links profiles/traces when integration supports | Does not replace request trace paths |
| OpenTelemetry SDK/agent | Instrumentation and context | Creates spans, propagates context, emits metric/log correlation fields per config | Not a storage backend |
| OpenTelemetry Collector | Telemetry pipeline | Transforms/normalizes attributes, routes/exports signals | Does not guarantee backends retain every field |

Specific capabilities vary by version and plugin. Check the version inspection section and per-journey matrix before claiming stack support.

## 5. Capability Matrix by Link Path

The table below is a diagnostic guide. “Conditional” means versions, configurations, and real data must be confirmed.

| Journey | Source → Target | Key Deciding Components | General Support Level | Key Prerequisites |
|---|---|---|---|---|
| Metrics → traces via exemplar | Prometheus → Tempo | Instrumentation, Prometheus, Grafana Prometheus/Tempo plugins | Conditional | Exemplar trace ID emitted, stored, returned, and openable in Tempo |
| Metrics → logs by service/time | Prometheus → Loki | Grafana data links/correlations, both datasources | Configuration required | Service/environment/region mapping and time range |
| Logs → traces via trace ID | Loki → Tempo | Structured logs, Loki derived fields, Grafana, Tempo datasource | Config/version dependent | Logs carry parseable trace ID; Tempo target accurate |
| Traces → logs by span | Tempo → Loki | Tempo datasource trace-to-logs config, Loki datasource | Config/version dependent | Span/resource attributes map cleanly to log labels/fields |
| Traces → metrics | Tempo → Prometheus | Tempo datasource, Prometheus datasource, metric attributes | Config/version dependent | Metric query/filter mapping and matching dimensions |
| Traces → service graph | Tempo → metrics backend/Grafana | Tempo metrics generator or compatible pipeline | Configuration required | Span metrics/service graph processor and backend metrics |
| Traces → profiles | Tempo → Pyroscope | Grafana integrations, profile labels/context, instrumentation | Version/plugin dependent | Profiles have compatible service/time/context |
| Profiles → traces | Pyroscope → Tempo | Profile UI/integration and trace context if present | Version/plugin dependent | Profiles link trace/span or offer fallback path |
| Logs → metrics | Loki → metrics backend | Log-derived metrics or query/recording rules | Custom design required | Controlled metric definitions, labels, and semantics |

This matrix does not claim every installation supports everything identically. It helps pinpoint which components to check and which evidence to collect.

## 6. Grafana Core and Datasource Plugins

### 6.1. Grafana Core Provides the Experience Layer

Grafana core typically handles:

- Dashboards and panel layouts;
- Explore;
- data links and dashboard links;
- variables and time ranges;
- correlations when supported by the version;
- rendering exemplar markers when supplied by datasources/plugins;
- preserving context when switching datasources or dashboards.

Grafana core does not replace backend APIs/query engines. A link may open Explore cleanly yet fail at the target query due to plugins, tenants, datasources, or permissions.

### 6.2. Datasource Plugins Have Separate Lifecycles

One Grafana instance can run Prometheus, Loki, Tempo, and Pyroscope plugins at independent versions. Plugins may be:

- bundled with Grafana;
- updated independently;
- installed from the plugin catalog;
- customized by vendors;
- restricted by edition or deployment environment.

Do not infer plugin versions from Grafana server version. Inspect plugins under Grafana Administration/Plugins or deployment metadata.

### 6.3. Identically Named Features May Differ

For example, the trace-to-logs UI may vary in how service attributes, tags, filter fields, or time shifts are configured. Derived fields may appear in datasource config with varying options. Correlations may have a dedicated management UI or depend on plugins.

When guides reference a specific button, record the exact tested version. Without a pinned version, describe configuration goals and verification steps rather than asserting permanent menu paths.

## 7. Prometheus: Metrics and Exemplars

### 7.1. Metric Labels Are the Basis for Filtering/Grouping

Prometheus labels commonly track:

- service;
- environment;
- region;
- cluster;
- namespace;
- version;
- route template.

Labels must maintain controlled cardinality. Never add trace IDs/request IDs as ordinary per-request labels.

### 7.2. Exemplars Are a Conditional Bridge

Exemplars attach metadata, usually a trace ID, to a metric observation. For metrics → trace to work, you need:

1. Instrumentation emitting exemplars.
2. Exporters/clients and Prometheus/backends supporting exemplar ingestion.
3. Exemplar storage/feature configuration enabled per version requirements.
4. Grafana datasource plugin able to query exemplars.
5. Panels displaying markers.
6. Tempo datasource configured as destination.
7. Traces existing, within retention, and accessible to users.

Do not assume a histogram metric automatically carries exemplars. Missing markers may stem from instrumentation, backend storage, plugins, time range, or data sampling.

### 7.3. Metric Queries Are Not Trace Queries

PromQL aggregates p95, error rate, and RPS. Prometheus does not return full spans. Exemplars are merely linking metadata pointing to sample traces; you still need a trace backend like Tempo or a compatible source.

### 7.4. Checking Capability

- Verify Prometheus build/version.
- Check exemplar storage configuration for that exact version.
- Confirm metric samples contain exemplars via backend/API or Grafana Explore.
- Confirm datasource plugin and panel support marker display.
- Click markers as Viewer and verify Tempo trace IDs.

## 8. Loki: Logs, Parsed Fields, and Derived Fields

### 8.1. Logs Can Carry Trace Context

Structured logs should contain fields such as:

~~~json
{
  "timestamp": "2026-12-08T10:15:30.120Z",
  "level": "error",
  "service_name": "checkout",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment dependency timeout"
}
~~~

This example is not a mandatory schema. Check actual fields, casing, and parsers.

### 8.2. Derived Fields Create Paths to Traces

The Loki datasource in Grafana can configure derived fields to extract trace IDs from log lines or parsed fields and create links to Tempo. Prerequisites:

- Loki datasource/plugin version supports the needed feature;
- log field/regex captures the exact trace ID;
- Tempo datasource is declared;
- mapping to trace ID/query/URL is accurate;
- permissions exist on the target datasource;
- trace still exists within retention.

Derived fields do not create traces. If logs lack trace IDs or context failed to propagate, no accurate value exists to link.

### 8.3. Trace ID Should Be a Field, Not a Stream Label

Trace ID changes per request. Making it a Loki stream label drives cardinality up sharply. Keep it in log bodies/parsed fields or structured metadata depending on pipeline/version capabilities, then use derived fields.

### 8.4. Checking Queries

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
~~~

If `environment` is structured metadata or a JSON field rather than a stream label, the initial selector must change. Queries must reflect where fields are stored.

## 9. Tempo: Traces, Trace-to-Logs, and Service Graphs

### 9.1. Trace Storage and Search

Tempo stores distributed traces and supports queries/searches depending on backend, version, and configuration. Trace queries require instrumented and exported attributes; Grafana cannot locate spans that were never sent or expired past retention.

### 9.2. Trace-to-Logs

Tempo datasources can configure trace-to-logs to open Loki using span/resource attributes:

- service name;
- namespace;
- pod/instance;
- environment;
- trace ID if logs contain the matching field;
- appropriate time shift/time range.

Field mappings and log opening behavior depend on datasource plugin/version. Test a known trace and inspect the generated Loki query.

### 9.3. Service Graphs Do Not Appear Automatically Just Because Tempo Exists

Service graphs usually require span data with complete attributes plus a metrics/service-graph generation pipeline, such as processors or metrics generators supported by the stack. Generated metrics are exported to a compatible backend before Grafana can render the visualization.

Verify:

1. Spans contain service/resource attributes.
2. Client/server or dependency span relationships are identifiable.
3. Tempo metrics generator or required processors are enabled.
4. Metrics reach Prometheus/compatible backends.
5. Dashboards/plugins have matching panels and queries.
6. Labels/service mappings stay consistent.

Do not treat an empty service graph as proof of zero dependencies; the metrics generator pipeline may be disabled or spans may lack attributes.

### 9.4. Trace-to-Metrics

Some integrations let you pivot from traces to metrics by service or span attributes. This requires mappings between span/resource attributes and Prometheus labels, valid query templates, and datasource UIDs. If traces label service `checkout` while metric labels use `app`, define explicit mappings.

## 10. Pyroscope and Continuous Profiling

### 10.1. Profiles Have Their Own Schema

Profile data typically carries labels like service, environment, region, version, runtime, and profile type. These labels select workloads/time windows without necessarily containing trace IDs.

### 10.2. Profile Correlation Depends on Integration

Linking from traces/spans to profiles may require:

- Grafana core/plugins supporting corresponding profile views or correlations;
- compatible Pyroscope datasource/plugin;
- profile labels matching service/environment/version;
- profile windows covering span timing;
- instrumentation/profilers supplying span/trace context if request-level linking is required;
- access permissions to the profile datasource.

If profiles aggregate strictly by service/time, that is scope-level correlation, not a single request's exact profile.

### 10.3. Profile Type Shapes Interpretation

CPU, allocation, in-use heap, goroutine, mutex, and block profiles answer different questions. Never open a CPU profile and conclude there are no memory or lock contention issues.

### 10.4. Checking Support

- Identify Pyroscope backend and plugin versions.
- Confirm which profile types are collected.
- Inspect labels/service identities.
- Open profiles in the same time range as traces.
- If span-level profile integration exists, test a known span.
- Record clearly whether results are service-level or request/span-level profiles.

## 11. OpenTelemetry: Instrumentation and Pipelines

OpenTelemetry is not a Grafana-specific backend. It provides APIs, SDKs, instrumentation, propagators, and the Collector to emit/route telemetry.

### 11.1. SDKs and Propagators

Applications can:

- create spans;
- inject/extract trace context;
- emit metrics;
- add trace ID/span ID to logs if logging integrations support it;
- attach resource attributes like `service.name`, `service.version`, and `deployment.environment`.

Inspect language/runtime, SDK version, auto-instrumentation agents, and exporters.

### 11.2. Collector Processors

The Collector can receive, transform, enrich, filter, batch, and export telemetry. Processors or transform rules can:

- rename attributes;
- inject environment;
- scrub sensitive fields;
- standardize service attributes;
- route signals to multiple backends.

If metrics use one label name while traces use another resource attribute, fix the pipeline before writing extra data links to compensate.

### 11.3. Context Propagation Across HTTP and Messaging

W3C Trace Context usually uses `traceparent`/`tracestate` for HTTP. Message queues must inject/extract context via message headers/metadata or equivalent mechanisms. Check every boundary, especially async consumers and scheduled jobs.

### 11.4. Version Compatibility at the Instrumentation Layer

SDKs, auto-instrumentation agents, Collectors, and backends evolve independently. Check:

- semantic conventions version;
- propagator configuration;
- exporter protocol (OTLP/gRPC or HTTP);
- attribute mappings;
- receiver/processor/exporter support;
- backend ingestion support.

A backend accepting OTLP does not guarantee it preserves every attribute or supports every signal/profile type.

## 12. Journey Matrix and Common Failure Points

| Journey | Required Data | Key Configuration | Common Failure Points |
|---|---|---|---|
| Metrics → trace exemplar | Metric sample + exemplar trace ID | Exemplar storage, datasource, markers, Tempo link | Exemplars not emitted/stored; trace expired |
| Metrics → logs | Service/time/region | Data links or correlation mappings | Service label mismatch; overly wide time range |
| Logs → trace | Trace ID in logs | Loki parser/derived field, Tempo datasource | Wrong regex; unparsed field |
| Trace → logs | Span/resource attributes and log fields | Tempo trace-to-logs mapping | Different attribute names; Viewer lacks Loki access |
| Trace → metrics | Span attributes and metric labels | Trace-to-metrics mapping/query | Missing matching labels; wrong datasource UID |
| Trace → profile | Service/time or span context | Pyroscope integration/plugin | Only aggregate profiles exist; missing span correlation |
| Service graph | Dependency spans and generated metrics | Tempo metrics generator/processor + metrics backend | Missing client/server spans or generator disabled |
| Logs → metrics | Log events with stable schema | Log-derived metrics/recording rules | Counting log lines as requests; label cardinality |

## 13. Collecting Versions Across the Entire Stack

### 13.1. Build an Inventory Before Comparing Capabilities

Never record merely “Grafana 11” or “Prometheus 2.x.” Record complete details:

| Component | Version Info to Record | Suggested Inspection Source |
|---|---|---|
| Grafana server | Full version/build/edition | About/Server information or health/build API |
| Prometheus datasource plugin | Plugin ID and version | Grafana Plugins/Administration |
| Loki datasource plugin | Plugin ID and version | Grafana Plugins/Administration |
| Tempo datasource plugin | Plugin ID and version | Grafana Plugins/Administration |
| Pyroscope datasource plugin | Plugin ID and version | Grafana Plugins/Administration |
| Prometheus backend | Version/build | Status/build info endpoint or deployment image |
| Loki backend | Version/build | Build info endpoint or deployment image |
| Tempo backend | Version/build | Build info endpoint or deployment image |
| Pyroscope backend | Version/build | Deployment image/release metadata |
| OTel SDK/agent | Library/agent version | Dependency lockfile, runtime startup metadata |
| OTel Collector | Distribution/version | Binary version or deployment image |
| Instrumentation | Language/runtime/agent | Build manifest and deployment metadata |

UI/API paths vary by edition, plugin, and version. Always rely on actual running build metadata rather than `latest` tags or docs from another environment.

### 13.2. Distinguish Server Version from Plugin Version

A Grafana server may run independently updated plugins. If an issue sits inside the Tempo plugin, upgrading Grafana core might not fix it. Conversely, newer plugins may require newer Grafana core/APIs.

Record both versions separately and check plugin compatibility requirements.

### 13.3. Pin Image Tags and Dependencies

In container/Helm deployments, record image tags or digests for backends and Collectors. In apps, record SDK/agent dependency versions. Avoid relying on `latest` tags for incident reproduction, as tags can later point to different builds.

### 13.4. Inventory Template to Fill

~~~yaml
environment: lab
grafana:
  server_version: "<actual version>"
  edition: "<actual edition>"
  plugins:
    prometheus: "<plugin version>"
    loki: "<plugin version>"
    tempo: "<plugin version>"
    pyroscope: "<plugin version>"
backends:
  prometheus: "<actual version>"
  loki: "<actual version>"
  tempo: "<actual version>"
  pyroscope: "<actual version>"
instrumentation:
  otel_sdk: "<language and version>"
  otel_collector: "<distribution and version>"
  propagator: "<configured format>"
tested_at: "<date/time>"
~~~

This is a documentation template, not a provisioning file for direct deployment. Never put secrets, tokens, or tenant credentials inside inventories.

## 14. Reading a Version-Aware Compatibility Matrix

A useful matrix answers at least six fields:

| Field | Example Content |
|---|---|
| Capability | Loki log-to-trace derived field |
| Grafana core | Tested version/build |
| Datasource plugin | Loki plugin version and Tempo plugin version |
| Backend | Loki/Tempo versions |
| Prerequisites | Trace ID in logs; Tempo datasource UID; permissions |
| Result/evidence | PASS, FAIL, BLOCKED, test link ID, or redacted screenshot |

### 14.1. Do Not Assign a Minimum Version Without Verification

Product docs can change feature behavior across minor/patch releases, plugin builds, feature flags, or editions. Without a specific verified stack, mark it version-dependent and describe how to verify. Never infer a minimum version from old blog posts or menu labels.

### 14.2. Test Compatibility in Pairs

Do not check Grafana core against Prometheus in isolation. Many paths require source/target plugin pairs:

- Prometheus datasource + Tempo datasource for exemplars;
- Loki datasource + Tempo datasource for derived fields;
- Tempo datasource + Loki datasource for trace-to-logs;
- Tempo datasource + Pyroscope datasource for trace/profile;
- Tempo metrics generator + Prometheus backend + Grafana panels for service graphs.

### 14.3. Verify Configurations and Data After Upgrades

After upgrading any component:

1. Record old/new versions.
2. Read release notes/migration notes for that exact component.
3. Check plugin compatibility.
4. Check whether config fields changed names/defaults.
5. Check schema/attribute mappings.
6. Run smoke tests for each journey.
7. Check Viewer permissions.
8. Save results and rollback paths per procedure.

Do not assume Grafana loading successfully proves all correlations still work.

## 15. Fallbacks When a Capability Is Unavailable

If a correlation path is unsupported or cannot yet be enabled, provide an alternative investigation path with clearly stated accuracy.

| Missing Capability | Fallback | Precision/Limitation |
|---|---|---|
| No exemplars | Data link from metrics to Loki/Tempo by service/time | Scope-level, does not pinpoint specific requests |
| Logs lack trace ID | Search logs by service, instance, timestamp, request correlation ID if available | May mix multiple requests |
| No trace-to-logs integration | Open Loki Explore with pre-filled query and time range | Users must verify filters |
| No trace-to-profile | Open Pyroscope by service/time/profile type | Aggregate profile, not exact span |
| No service graph | Query span metrics or build dependency dashboards from standardized data | Requires dedicated pipeline/aggregation |
| Viewer lacks target permissions | Show clear status/authorized investigative paths | Never widen permissions solely to make links run |
| Backend expired retention | Use long-term metrics and surviving incident records | Cannot recover deleted traces |

### 15.1. Label Correlation Confidence Levels

In dashboards or runbooks, you can annotate:

- Request-level: has trace ID/exemplar and target opens exact trace.
- Service/time-level: filters by service and time window.
- Resource-level: links by pod, instance, cluster, or region.
- Statistical profile-level: aggregated profile within a window.
- Unavailable: lacks required data or permissions.

This classification clarifies link certainty for on-call engineers.

## 16. End-to-End Capability Testing

### 16.1. Prepare a Known Fixture

Generate or pick a lab request traversing two services. Record:

- service name;
- environment;
- UTC timestamp;
- trace ID;
- span ID;
- log record;
- metric observation/exemplar if available;
- profile time window if available.

Never use customer data or production tokens as fixtures.

### 16.2. Test Each Layer Independently

1. Application: was the trace created and context propagated?
2. Collector: were attributes preserved/standardized?
3. Backend: were metrics/logs/traces/profiles ingested?
4. Datasource: do direct queries return matching data?
5. Grafana: do links/correlations carry accurate context?
6. Viewer: can the target role access permitted data?

Testing layer by layer isolates bugs far faster than merely clicking the final link.

### 16.3. Minimum Test Matrix

| ID | Journey | Action | PASS When |
|---|---|---|---|
| C-01 | Metrics → Explore | Query metric by service/time | Results match scope |
| C-02 | Metrics → exemplar → trace | Select exemplar marker | Opens exact trace ID |
| C-03 | Metrics → logs | Open data link | Loki shows matching service/time |
| C-04 | Logs → trace | Click derived field | Tempo opens exact trace |
| C-05 | Trace → logs | Open trace-to-logs | Loki filters exact attributes |
| C-06 | Trace → metrics | Open related query | Metric scope matches span |
| C-07 | Trace → profile | Open profile link if available | Matching service/time/profile type |
| C-08 | Service graph | View dependency graph | Shows data from enabled pipeline |
| C-09 | Viewer access | Repeat C-02 through C-07 as Viewer | Proper access without Admin |
| C-10 | No data/retention | Test nonexistent or old ID | Displays clear state, never falsely Healthy |

### 16.4. Record Reproducible Evidence

Each test records:

- Grafana server version;
- plugin versions;
- backend versions;
- dashboard UID/revision;
- datasource UIDs (no secrets);
- tenant/role;
- query/time range;
- authorized test trace ID;
- outcome and timestamp.

Redact sensitive information before storing screenshots or issues.

## 17. Layer-by-Layer Troubleshooting

| Symptom | First Layer to Check | Evidence to Gather |
|---|---|---|
| Missing exemplar markers | Instrumentation/metrics backend | Are exemplars emitted and stored? |
| Marker exists yet trace fails to open | Datasource plugin/Tempo | ID, UID, tenant, retention, permissions |
| Logs lack trace ID | Application/Collector | Context injection and structured logging |
| Derived field shows no link | Loki plugin/config | Regex/parsed field and target datasource |
| Trace-to-logs opens wrong service | Tempo plugin/mapping | Resource attributes and log labels |
| Trace is fragmented | Instrumentation/propagator | Headers/message metadata at each hop |
| Profile fails to open from trace | Pyroscope integration | Profile labels, time window, span context |
| Service graph blank | Tempo metrics generator | Processor, exporter, metrics backend |
| Link works only for Admin | RBAC/datasource | Viewer datasource and folder permissions |
| Works in lab, fails in prod | Provisioning/environment | UID, tenant, base path, labels, versions |
| Link breaks after upgrade | Version/config migration | Release notes, plugin compatibility, config diff |
| Target query overly broad | Data link/context | Filter values, All selection, time range |

### 17.1. Ordered Diagnostics

When a journey fails:

1. Verify source data exists.
2. Verify linking fields/attributes have values.
3. Run the target query manually in Explore.
4. Check datasource plugin and backend versions.
5. Check link/correlation configuration.
6. Check time range, timezone, tenant, and retention.
7. Repeat as Viewer.
8. Check whether provisioning overwrote UI configurations.

Do not upgrade everything at once before identifying which component lacks capability or regressed.

## 18. Case Study: Grafana Upgrade Breaks Log-to-Trace

### 18.1. Symptom

Following a Grafana and Loki datasource plugin upgrade, on-call engineers still see logs in Explore, yet the Trace ID field no longer displays links to Tempo.

### 18.2. Hypotheses to Separate

- New plugin changed how derived fields are parsed/rendered.
- Tempo datasource UID changed during provisioning.
- Log pipeline changed field name from `traceID` to `trace_id`.
- Regex no longer matches a new log format.
- Viewer lacks Tempo permissions.
- Tempo retention expired for the older test trace.
- Wrong URL/base path or tenant context.

### 18.3. Investigation Steps

1. Record Grafana server version before/after.
2. Record Loki and Tempo datasource plugin versions.
3. Open a log line and confirm the real trace ID field exists.
4. Test regex/field extraction against newer logs.
5. Run a direct Tempo query by trace ID.
6. Check datasource UID and target mappings.
7. Test Admin and Viewer to isolate permissions.
8. Inspect provisioning sources and release notes.

### 18.4. Conclusion and Rollback

If direct Tempo queries still locate the trace, the fault likely lies in extraction/link/plugin/config. You can restore the tested plugin/config version via change management, then fix mappings in lab before rolling out again.

Do not assume the backend lost traces just because links vanished.

## 19. Lab: Building a Compatibility Matrix for a Grafana Stack

### 19.1. Prerequisites

Read access to version info and datasource configs in a lab environment. If a backend is absent (e.g., Pyroscope), mark NOT APPLICABLE instead of installing extra components on your own.

### 19.2. Step A — Collect Inventory

Fill out the Section 13 template for Grafana, plugins, backends, and instrumentation. Capture/record version evidence from the actual environment.

### 19.3. Step B — Compare Capabilities

Use this table and populate statuses:

| Capability | Grafana Core/Plugin | Backend | Instrumentation | Status |
|---|---|---|---|---|
| Prometheus exemplar display | Recorded version | Prometheus version/config | Exemplars emitted? | PASS/FAIL/BLOCKED |
| Loki derived field → Tempo | Loki/Tempo plugins | Loki/Tempo versions | Trace ID in logs? | PASS/FAIL/BLOCKED |
| Tempo trace-to-logs | Tempo plugin/config | Loki/Tempo versions | Service attributes? | PASS/FAIL/BLOCKED |
| Trace-to-metrics | Tempo plugin/config | Prometheus version | Matching labels? | PASS/FAIL/BLOCKED |
| Trace/profile correlation | Profile plugin/config | Pyroscope version | Profile context/labels? | PASS/FAIL/BLOCKED |
| Service graph | Dashboard/plugin | Tempo generator + metrics backend | Dependency spans? | PASS/FAIL/BLOCKED |

### 19.4. Step C — Pick a Test Trace

Send a lab request across gateway → checkout → payment. Verify:

- one trace has expected spans;
- trace ID appears in checkout/payment logs if logging context is configured;
- service/resource attributes align;
- metrics carry exemplars if supported by the stack.

### 19.5. Step D — Run Per-Journey Tests

Execute C-01 through C-10 from Section 16. Never mark PASS if the page opened without verifying IDs/scopes.

### 19.6. Step E — Test a Missing-Capability Scenario

For example, disable or leave exemplars unconfigured in lab, then test the fallback metrics → logs by service/time. Explicitly note accuracy dropping from request-level to service/time-level.

Never disable production telemetry to create a test scenario.

### 19.7. Step F — Write Conclusion

Conclusions must state:

- which capabilities PASSED;
- capabilities marked FAIL/BLOCKED/NOT APPLICABLE;
- version/plugin/backend combinations;
- configurations needing updates;
- current fallbacks;
- upgrade risks;
- tests to repeat after changes.

## 20. Checklist Before Publishing a Correlation Matrix

- [ ] Recorded full version/build of Grafana server.
- [ ] Recorded versions separately for each datasource plugin.
- [ ] Recorded versions/builds of Prometheus, Loki, Tempo, and Pyroscope if present.
- [ ] Recorded OpenTelemetry SDK/agent/Collector versions and propagator.
- [ ] Distinguished capabilities of UI, plugins, backends, and instrumentation.
- [ ] Verified exemplars are emitted, stored, queried, and open traces.
- [ ] Verified Loki trace ID fields and derived field mappings.
- [ ] Verified Tempo trace-to-logs and matching attributes.
- [ ] Verified trace-to-metrics mappings and datasource UIDs.
- [ ] Verified service graph has metrics generator/processor pipelines.
- [ ] Verified profile types, labels, time ranges, and trace/profile integration.
- [ ] Tested context propagation across required HTTP/gRPC and message queues.
- [ ] Verified service/environment/region/version schemas across sources.
- [ ] Verified time ranges, timezones, clock skew, and ingestion delays.
- [ ] Documented sampling and retention limits.
- [ ] Tested as Viewer and within the exact tenant.
- [ ] No secrets or sensitive data in URLs/screenshots.
- [ ] Fallbacks defined when a capability is unsupported.
- [ ] Every PASS includes evidence and test timestamp.
- [ ] Post-upgrade regression tests defined.
- [ ] Minimum versions not assumed without verifying release/plugin requirements.
- [ ] Provisioning and datasource mappings managed/reviewed.
- [ ] Correlation not mistaken for causal proof.

## 21. Key Takeaways

**Correlation capability sits at the intersection of Grafana core, datasource plugins, backends, instrumentation, configuration, data, and permissions.** Grafana provides links and Explore experiences; Prometheus can store exemplars; Loki provides parsed fields and derived fields; Tempo connects traces to logs/metrics; Pyroscope supplies profiles; OpenTelemetry generates and propagates context. No single component guarantees the entire journey on its own.

Record versions per layer, map out every linking path, verify fields/schemas/time ranges, and test with a lab request carrying a known trace ID. When capabilities are absent, use fallbacks and explicitly document reduced correlation precision. A strong matrix does not just say “supported”—it specifies **which versions were tested, what configs are required, what data must exist, who holds access, and what evidence proves the link actually works**.
