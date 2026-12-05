# Documenting telemetry changes during upgrades

Every time you upgrade Spring Boot, Spring Modulith, Micrometer, Micrometer Tracing, or OpenTelemetry, the application may change how telemetry is created, named, attributed, exported, and stored. An upgrade may leave business logic completely unchanged while still causing dashboards to lose series, alerts to stop matching, traces to miss spans, logs to lose correlation IDs, or the Collector to receive data on a different endpoint.

Therefore, upgrading observability dependencies requires a **telemetry change record** accompanying the upgrade record. This document captures signals before and after the change, the rationale, compatibility level, impact on dashboards/alerts/SLOs, verification steps, and rollback plan. It helps on-call operators understand where data changed and how to read new data after deployment.

This lesson belongs to the **Operations Documentation** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The scope covers module graphs, Actuator, event metrics, module spans, context propagation, logs, sampling, OTLP exporters, the Collector, and dashboards/alerts consuming those signals.

> **Principle:** do not assume how telemetry will change solely from a version bump. Cross-check release notes, migration guides, the dependency graph, effective configuration, and runtime data. Version examples in this lesson are illustrative scenarios with official sources; projects must record the exact versions they run.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Build a telemetry inventory before upgrading.
2. Classify changes across metrics, traces, logs, event publications, resource attributes, and OTLP transport.
3. Record meter/span names, tags/attributes, units, cardinality, and semantic meanings before/after.
4. Cross-check release notes of Spring Boot, Spring Modulith, Micrometer, and OpenTelemetry.
5. Detect breaking changes affecting dashboards, PromQL, alerts, SLOs, and retention.
6. Design telemetry compatibility tests in CI, staging, and canary.
7. Plan dual-read/dual-write or controlled transitions when schemas change.
8. Record deployment evidence, rollback decisions, and operational owners.

## 2. Why document telemetry during upgrades?

Telemetry is the interface between the application and operational systems. Dashboards, alert rules, SLO queries, log search, and tracing backends all depend on the shape of emitted data.

For example, a dashboard might query:

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

If the metric name, tag key, or URI normalization changes, the dashboard can return empty results even though the application continues serving requests normally. Similarly, an alert relying on an old span attribute might fail to detect errors after instrumentation changes semantic conventions.

A telemetry change record helps answer:

- Which version and configuration produced the old data?
- Which version and configuration produce the new data?
- Is the change additive, semantic, breaking, or purely transport-related?
- Which dashboards/alerts are affected?
- Can old and new data be compared directly?
- Which queries, retention settings, sampling rules, or Collector pipelines need updating?
- What criteria prove the rollout can proceed?
- When must we roll back and how do we restore dashboards/alerts?

### Telemetry is an operational contract

A telemetry contract should define at a minimum:

| Component | Required content |
| --- | --- |
| Producer | Application, module, library, or agent generating the signal |
| Signal | Metrics, traces, logs, or event/publication state |
| Identity | `service.name`, version, environment, module identifier |
| Schema | Metric/span/log names, tag/attribute keys, data types, units |
| Semantics | What the signal measures, when it fires, and its scope |
| Transport | OTLP/HTTP, OTLP/gRPC, Prometheus scrape, or log pipeline |
| Destination | Collector, metrics backend, tracing backend, log backend |
| Consumer | Dashboards, alerts, SLOs, runbooks, audits/reports |
| Compatibility | Additive, compatible, migration-required, or breaking |
| Evidence | Release notes, config diff, scrape, trace, log, test results |

## 3. Scope and items to inventory

Before upgrading, list every component that can produce or consume telemetry:

| Area | What to inspect |
| --- | --- |
| Spring Boot | Actuator, auto-configuration, observation conventions, logging patterns, tracing, and OTLP properties |
| Spring Modulith | Insight starter, module spans, event publication metrics, Event Publication Registry |
| Micrometer | Observation handlers, meter names, tags, registries, filters, naming conventions |
| Micrometer Tracing | Bridges, samplers, propagators, MDC correlation, span processors |
| OpenTelemetry SDK | Resource, instrumentation scope, semantic conventions, exporters, schema URLs |
| OpenTelemetry Collector | Receivers, processors, exporters, routing, tail sampling, authentication |
| Prometheus | Scrape targets, metric names, labels, recording rules, and alert rules |
| Tracing backend | Service filters, span attributes, retention, queries, and trace search |
| Logging backend | Pattern/JSON schema, MDC fields, parsing, index mappings, retention |
| Dashboards/SLOs | Queries, units, thresholds, grouping, annotations, and owners |
| Deployment | Environment variables, secrets, ports, service DNS, rollout, and rollback |

In a modular monolith application, list the relevant modules such as `order`, `inventory`, `billing`, and `notification`. The same process usually shares one `service.name`; module identity should live in span names/attributes or logger/module metadata per instrumentation. Do not represent each application module as an independent service in documentation if the actual architecture remains a single application.

### Signal inventory by module

Example inventory table:

| Module/flow | Metrics | Traces | Logs | Operational consumers |
| --- | --- | --- | --- | --- |
| `order` | Request count, latency, event published | HTTP span, module invocation span | Order lifecycle, validation failures | Order dashboard, error-rate alert |
| `inventory` | Listener success/failure, backlog, stock operations | Module span, event listener span | Reservations, retries, exceptions | Backlog alert, inventory runbook |
| `billing` | Payment outcome, duration | Payment/module span | Gateway results, timeouts | Payment SLO, latency alert |
| `notification` | Delivery count, failures | Notification span | Provider responses, retries | Delivery dashboard |

This table is a structural example. Replace signal names with the actual meters/spans/logs verified in the application.

## 4. Classifying telemetry changes

Not every change carries the same risk. Classify changes before deciding on rollout:

| Category | Example | Action |
| --- | --- | --- |
| **Additive** | Adding a new attribute or metric | Check cardinality, storage, and consumers |
| **Rename** | Renaming meter name, span name, log field, or tag key | Update queries and consumers; needs transition plan |
| **Semantic** | Keeping the name but changing meaning, recording point, or scope | Update descriptions, SLOs, and alerts |
| **Type/unit** | Counter to timer, milliseconds to seconds | Fix queries, thresholds, units, and recording rules |
| **Cardinality** | Adding high-value tags such as order ID or tenant ID | Evaluate cost and bounds before release |
| **Removal** | Removing a metric, span attribute, or log field | Find all consumers and set retirement timeline |
| **Transport/configuration** | Changing OTLP endpoint, protocol, headers, or exporter | Check network, auth, TLS, pipeline, and loss window |
| **Sampling** | Changing sampler or sampling rate | Evaluate trace coverage, cost, and investigability |
| **Lifecycle/state** | Changing event publication states or completion timing | Update dashboards/alerts and runbooks for new semantics |
| **Resource identity** | Changing `service.name`, environment, or service version | Update filters, grouping, ownership, and alert routing |

A metric that keeps the same name while shifting from “event published” to “event completed” is a major semantic change. Conversely, adding a stable attribute may be additive yet still increase cardinality if its values are unbounded.

### Compatibility matrix

| Scenario | Compatible with old consumers? | Migration needed? |
| --- | --- | --- |
| Adding a new metric, keeping old metric | Usually yes | Update dashboards when adopting the new signal |
| Adding an optional attribute | Usually yes | Check whether parsers/queries enforce strict schemas |
| Renaming a metric/tag | Not guaranteed | Yes |
| Changing unit or instrument type | No | Yes |
| Changing metric meaning while keeping name | Not semantically | Yes; needs clear name/versioning or migration |
| Removing a queried span attribute | No | Yes |
| Changing service identity | May break historical data grouping | Yes |
| Changing endpoint/transport | No if receiver is not yet compatible | Yes |
| Lowering sampling | Backend receives fewer traces | Evaluate investigation/SLO impact |

## 5. Pre-upgrade evidence collection workflow

Do not start a change record solely by reading release notes. Capture an actual baseline:

1. Record versions of Spring Boot, Spring Modulith, Micrometer, Micrometer Tracing, OpenTelemetry SDK/exporters, and Collector.
2. Save the dependency tree or Gradle dependency insight to verify actually resolved versions.
3. Export the meter list from `/actuator/metrics` and scrape `/actuator/prometheus`.
4. Snapshot or export active dashboards, alert rules, and SLO queries.
5. Capture a representative set of traces: successful requests, failing requests, cross-module flows, and async listeners.
6. Collect sample logs showing correlation IDs/MDC fields and JSON logs if used.
7. Save Collector configuration, endpoints, protocols, processors, and exporters.
8. Record sampling probability, parent sampler, tail sampling policy, and retention.
9. Record traffic baseline: requests/s, spans/trace, event publications/s, listener duration, log volume.
10. Store evidence in a versioned, timestamped release/upgrade artifact.

### Baseline snapshot

Example snapshot metadata:

~~~yaml
snapshot:
  captured_at: "2026-11-27T10:30:00+07:00"
  environment: staging
  application:
    service_name: shop-application
    service_version: 2.7.4
    git_revision: "<commit-sha>"
  dependencies:
    spring_boot: "<resolved-version>"
    spring_modulith: "<resolved-version>"
    micrometer: "<resolved-version>"
    micrometer_tracing: "<resolved-version>"
    opentelemetry_sdk: "<resolved-version>"
    opentelemetry_collector: "<image-tag>"
  sampling:
    head_probability: 0.25
    tail_sampling_enabled: false
  exporters:
    traces: "otlp-http"
    metrics: "prometheus"
    logs: "json-file"
  evidence:
    prometheus_scrape: "artifacts/baseline/prometheus.txt"
    trace_examples: "artifacts/baseline/traces/"
    log_examples: "artifacts/baseline/logs.jsonl"
    collector_config: "artifacts/baseline/otel-collector.yaml"
~~~

The values in the example only illustrate the structure. Never commit secrets, access tokens, customer data, or real payloads into snapshots. Use placeholders for commits, versions, and real release paths.

## 6. Reading release notes and dependency diffs

Cross-check changes at every layer, not just the Spring Boot version:

- Spring Boot release notes and configuration property changes.
- Spring Modulith release notes, API changes, and migration notes.
- Micrometer/Micrometer Tracing migration guides.
- OpenTelemetry SDK/exporter release notes and semantic convention status.
- Collector distribution/component changes.
- Prometheus client/registry changes.
- Logging backend changes such as Logback/Log4j2.

Record each finding as a row in the change record, along with source, applicable version, and confidence level. Clearly distinguish:

- **Confirmed:** release notes or migration guides explicitly state behavior changed.
- **Observed:** tests/runtime diff show data actually changed.
- **Potential:** likely to impact, not yet verified.
- **Not applicable:** checked and that feature is not used.

Do not mark “no impact” just because the build succeeds. An application can start cleanly while Prometheus series are renamed or the trace backend stops receiving required span attributes.

## 7. Change example: Spring Modulith 2.1 to 2.2

Spring Modulith 2.2 introduced two notable changes to the event publication lifecycle:

1. By default, marking a publication completed participates in the listener's transaction. Completion status and the listener's business changes can commit or roll back together.
2. `FAILED` and `ABANDONED` publications are distinguished. `ABANDONED` indicates a publication will no longer be retried under the policy.

These are semantic changes to the Event Publication Registry and operations, and should not be described automatically as a metric name rename. Inspect your project's code/dashboards/alerts to see which statuses they read and which transaction semantics they assume.

### Example change record

| Item | Before upgrade | After upgrade | Impact to document |
| --- | --- | --- | --- |
| Listener business transaction | Listener completion and registry update might not share a transaction under old behavior | Completion participates in the listener transaction by default | Verify atomicity, failure/retry, and when publications leave the backlog |
| Failed publication | No separate abandoned state | Distinct `FAILED` and `ABANDONED` | Dashboards/alerts must separate retryable failures from abandoned publications |
| Backlog alert | Might only filter incomplete/failed | Must define handling for abandoned | Add separate alert and manual recovery runbook |
| Recovery | Resubmit failed via version-appropriate API | Must inspect new API/policy and status | Test retries, idempotency, and auditing |

Example alert requiring update for the new semantics:

~~~promql
shop_event_listener_abandoned{
  event_type="OrderCompleted"
} > 0
~~~

The series above is a custom metric built by the application from registry state; do not assume Spring Modulith exports a metric with this exact name out of the box.

### Questions to answer when recording changes

- Does any listener depend on completion markers occurring outside the transaction?
- Do dashboards merge `FAILED` and `ABANDONED`?
- Do runbooks explain how to resubmit abandoned publications?
- Do any consumers treat incomplete publication count as the exact count of unique business events?
- Is the completion mode `DELETE`, `UPDATE`, or `ARCHIVE`?
- Must publication history be preserved to compare before/after?

## 8. Change example: Spring Boot 4.2 and OpenTelemetry conventions

Spring Boot 4.2.0-M2 release notes describe several observability changes to include in a change record:

- OpenTelemetry semantic conventions can be opted into via `management.observations.conventions: open-telemetry`.
- When using this convention, some older meter name customization properties such as `management.observations.http.server.requests.name` no longer take effect.
- Common OTLP configuration is available under `management.opentelemetry.otlp` for endpoint, headers, and compression; signal-specific properties take precedence when set.
- MDC trace/span keys can change via `management.tracing.mdc.trace-id-key` and `management.tracing.mdc.span-id-key`; the default correlation pattern follows the new keys.

This example comes from published milestone release notes. When upgrading to a specific stable release, cross-check the release notes/configuration changelog for that exact version before applying changes.

### Example property diff to document

~~~yaml
# Illustrative configuration before switching conventions.
management:
  observations:
    conventions: default
    http:
      server:
        requests:
          name: http.server.requests
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://otel-collector:4318/v1/traces
~~~

~~~yaml
# Illustrative configuration after opting into OpenTelemetry conventions
# and using the shared OTLP HTTP base endpoint.
management:
  observations:
    conventions: open-telemetry
  opentelemetry:
    otlp:
      endpoint: http://otel-collector:4318
      headers:
        Authorization: "<secret-from-secret-store>"
      compression: gzip
~~~

The two snippets above only illustrate property shapes. Verify endpoints, paths, placeholders, transport, and property names for your exact Spring Boot minor version. Never copy secrets into committed YAML.

When changing conventions, do not just edit metric names in dashboards. Cross-check metric names, instrument types, units, label/tag keys, span names, kinds, statuses, attribute keys, resource attributes, log correlation fields, MDC keys, alert thresholds, SLO queries, and Collector processors filtering/routing on old names or attributes.

## 9. Change example: Micrometer Prometheus registry

The Micrometer 1.17 migration guide describes new behavior when two different meter names map to the same Prometheus name after suffix rules. For example, counters `test` and `test.total` can collide after Prometheus appends the `_total` suffix. Before 1.17, one meter might silently vanish from scrapes without a clear error; starting in 1.17, the later-registered meter may be rejected with a warning log.

This is an important check during upgrades:

1. Scan meter names before deployment.
2. Check for collisions after registry normalization rules.
3. Inspect registration failure logs.
4. Confirm scrapes have no duplicate series.
5. Add meter registration tests for internal instrumentation.

Conflict example:

~~~java
registry.counter("test").increment();
registry.counter("test.total").increment(42);
~~~

Do not name meters ad hoc. Inspect actual Prometheus exposition and avoid registering meters of different types that could generate the same metric family/time series.

## 10. Tracking metrics before and after upgrades

For each critical meter, document:

| Field | Content |
| --- | --- |
| Meter name | Micrometer name and exported name |
| Instrument | Counter, Gauge, Timer, DistributionSummary |
| Unit | Seconds, bytes, items, or business unit |
| Tags | Key, value domain, optional/required |
| Cardinality | Expected series count and limit |
| Semantics | What causes the meter to increment/change value |
| Reset/lifecycle | Whether counter resets per process or business window |
| Consumer | Dashboards, alerts, SLOs, recording rules |
| Change | Added, renamed, removed, semantic change |

### Metric diff table

| Meter | Before | After | Consumer | Migration |
| --- | --- | --- | --- | --- |
| HTTP request count | Baseline name/labels | Verified new name/labels | Request dashboard | Update PromQL if changed |
| HTTP duration | Baseline unit/percentiles | New unit/aggregation | Latency SLO | Verify unit |
| `module.events.published` | Publication counter | Check new exposition | Event dashboard | Do not treat as completion metric |
| Listener completion | Custom counter | Custom counter/registry gauge | Consumer alert | Keep semantics and labels stable |
| Export failure | Collector/SDK metric | New Collector/SDK metric | Telemetry pipeline alert | Check component name |

For Spring Modulith, `module.events.published` is a publication metric. Do not change its description to “listener processed” unless a separate metric genuinely measures completion.

### Checking cardinality

Estimate series count:

\[
\text{series count} \approx \prod_{i=1}^{n} |\text{distinct values of tag}_i|
\]

For example, a metric with `module` (5 values), `event_type` (12 values), and `outcome` (3 values) has at most around 180 combinations before accounting for other dimensions. Adding `order_id` with millions of values can cause cardinality to grow uncontrollably.

Do not add trace ID, span ID, publication UUID, customer ID, or order ID to metric tags. Keep per-request/event identifiers in traces/logs; use bounded tags for metrics.

## 11. Tracking traces and module spans before/after upgrades

The trace contract should record span name and kind, parent/child relationships, attributes and data types, status/error recording, resource attributes, instrumentation scope, propagators, context carriers, sampling policy, and exporters.

With Spring Modulith, capture several representative flows:

~~~text
HTTP POST /orders
  └─ order module invocation
       ├─ inventory module invocation
       └─ OrderCompleted publication
            └─ inventory listener
~~~

Compare traces before/after:

| Item | Verification question |
| --- | --- |
| Root span | Do name, kind, and status remain as expected? |
| Module span | Did names and module attributes change? |
| Event listener span | Does it continue the original trace or start a new trace per design? |
| Context | Are `traceparent`, baggage, and MDC propagated across async boundaries? |
| Sampling | Are root/child decisions consistent? |
| Export | Does the Collector receive all spans over the expected protocol and endpoint? |
| Privacy | Do new attributes introduce sensitive data into traces? |

Do not treat differing trace IDs across two runs as an error; every new request gets a new trace ID. Compare structure, span names, attributes, and parent relationships across identical scenarios.

### Semantic conventions and schemas

OpenTelemetry semantic conventions define standard span/metric names, units, attributes, and meanings so multiple instrumentations/backends interpret data consistently. When upgrading instrumentation, check convention maturity/stability and schema URLs if present.

Do not assume every instrumentation guarantees a stable telemetry shape. Instrumentations marked unstable may change span/metric names or attributes across versions. For stable instrumentations, check stability guarantees and corresponding schema migrations.

## 12. Tracking logs and correlation fields

For each logging backend, document console/file patterns or JSON schemas, trace ID/span ID MDC keys, business correlation ID/request ID/event ID, field parsers/index mappings, redaction, masking, and retention.

Example log contract:

~~~json
{
  "timestamp": "2026-11-27T10:30:00+07:00",
  "level": "INFO",
  "service.name": "shop-application",
  "service.version": "2.8.0",
  "traceId": "trace-example",
  "spanId": "span-example",
  "module": "inventory",
  "message": "Reservation completed"
}
~~~

The JSON only illustrates the schema; actual values must come from the application's encoder and MDC. If MDC keys change, check both correlation patterns and log parsers. If structured logging emits separate fields, do not assume `logging.pattern.correlation` automatically updates the JSON schema.

Do not put tokens, cookies, passwords, payment details, or personal payloads in change records. Only store redacted sample logs.

## 13. OTLP exporter and Collector configuration diff

Document configuration per signal:

| Signal | Transport | Endpoint | Headers/auth | Compression | Receiver/pipeline |
| --- | --- | --- | --- | --- | --- |
| Traces | OTLP/HTTP or gRPC | Trace endpoint | Secret reference | gzip/none | OTLP receiver → processors → trace exporter |
| Metrics | OTLP or Prometheus scrape | Metrics endpoint | Secret reference | gzip/none | Metrics receiver/pipeline |
| Logs | OTLP or file/agent | Logs endpoint | Secret reference | gzip/none | Logs receiver/pipeline |

When endpoints, headers, or compression are configured globally, document the precedence between common properties and signal-specific properties. For HTTP, verify `/v1/traces`, `/v1/metrics`, and `/v1/logs` paths; do not infer the endpoint of all signals from one signal.

### Collector diff

Check receiver protocols and ports, TLS/authentication/network exposure, batch/memory limiter/retry/queue settings, tail sampling policies and trace-aware routing, attribute/resource processors, exporter destinations/timeouts, and Collector self-observability.

Changing exporter endpoints can create a data gap during rollout. Document the cutover time, how the new receiver is verified, and whether the old backend must remain available for historical queries.

## 14. Dashboard, alert, and SLO migration

Every telemetry change must be traced to its consumers. Use an impact table:

| Consumer | Dependent query | Telemetry change | Action |
| --- | --- | --- | --- |
| HTTP dashboard | Metric name, URI tag, unit | Convention/name/unit | Update queries and panel units |
| Module graph dashboard | `/actuator/modulith` schema | Module structure/endpoint | Compare JSON schema and permissions |
| Event dashboard | Publication counter, registry status | Lifecycle/metric semantics | Separate publish, complete, failed, abandoned |
| Trace search | Span name/attributes/service name | Span/attribute conventions | Update filters and saved queries |
| Log search | MDC/JSON fields | Key/parser changes | Update parser/index mappings |
| Error alert | Error status/tag/query | Semantic change | Replay test and verify alert |
| SLO | Request count/latency/error rate | Meter name/unit/sampling | Recalculate baseline if semantics changed |

### Do not translate SLO thresholds blindly

If a metric changes unit or calculation method, old thresholds may no longer make sense. For example, duration changes from milliseconds to seconds, histogram bucket boundaries change, request filtering/URI normalization changes, error status mapping changes, or lower sampling reduces trace counts while request counts stay unchanged.

Keep the business SLO intact if the business definition did not change. If the measurement implementation changes, document the conversion, parallel-run window, and start point of the new baseline.

### Query compatibility plan

When renaming a metric or attribute:

1. If possible, emit both old and new signals in parallel during a transition period.
2. Create new dashboard/alert queries and compare results against old queries.
3. Record the deprecation/retirement date of the old name.
4. Update runbooks and ownership.
5. Delete old queries only after the compatibility window ends and no consumers remain.

Do not maintain two equivalent metrics indefinitely if doing so increases cost or causes confusion. Set an end date for dual publishing.

## 15. Testing telemetry in CI and staging

Observability tests must verify both structure and meaning:

| Test | What to verify |
| --- | --- |
| Meter contract test | Name, type, unit, and tags of critical meters |
| Prometheus scrape test | No duplicate names/series; metrics are exported |
| Trace contract test | Span name, kind, parent, status, and attributes |
| Context propagation test | Trace/MDC flows across executors, event listeners, and async boundaries |
| Log schema test | JSON fields, correlation keys, and redaction |
| Collector config validation | Valid receivers, processors, exporters, and pipelines |
| Dashboard query test | Queries return data with new telemetry |
| Alert rule test | Alerts fire/clear on expected scenarios |
| Load/cardinality test | Series count, spans/s, queues, memory, and export failures |

### Minimum verification scenario

1. Send a successful HTTP request.
2. Send a controlled failing HTTP request.
3. Call across at least two application modules.
4. Publish an event and verify listener completion.
5. Trigger a listener failure and check registry status.
6. Run an async listener to verify context propagation.
7. Check metric scrapes and log correlation.
8. Inspect the trace in the backend.
9. Test alerts using controlled data/scenarios.
10. Generate enough traffic to observe cardinality and Collector capacity.

Do not merely verify that the application starts. An exporter can fail silently after a request succeeds; dashboard queries can also break without affecting the health endpoint.

## 16. Rollout, canary, and rollback

A safe observability rollout should be divided into stages:

~~~mermaid
flowchart TD
    A["Inventory and old baseline"] --> B["Read release notes, build telemetry diff"]
    B --> C["CI: contract tests + query tests"]
    C --> D["Staging: run representative flows and load tests"]
    D --> E{"New telemetry meets criteria?"}
    E -->|"No"| R["Halt rollout, fix or rollback"]
    E -->|"Yes"| F["Canary one instance / small traffic slice"]
    F --> G{"Metrics, traces, logs, and alerts stable?"}
    G -->|"No"| R
    G -->|"Yes"| H["Expand rollout"]
    H --> I["Verify dashboards, SLOs, and runbooks"]
    I --> J["Close migration, archive evidence"]
~~~

### Canary checklist

- New service identity appears accurately.
- Scrape targets are healthy and metric series contain data.
- No duplicate meter registrations or scrape errors.
- Span trees contain expected root/child/module spans.
- Trace/log correlation works.
- Event publication and listener completion are observed separately.
- Collector queues, memory, rejected spans, and exporter failures are within thresholds.
- Dashboards/alerts show no unexpected gaps.
- No abnormal cardinality or cost spikes.

### Rollback plan

Rollback plans must state:

1. Last known good application and dependency versions.
2. Old Collector config/image and old endpoints.
3. Old dashboard/alert rule versions.
4. How to handle dual-published metric names/schemas.
5. Which data was written to the new backend and whether it remains queryable.
6. Whether event publication/registry state is compatible upon downgrade.
7. Who has authority to trigger rollback and the trigger conditions.

Rolling back code does not automatically roll back registry data written by the newer version. If event publication schema/lifecycle changed, verify backward/forward data readability and persistence migrations before rolling out.

## 17. Telemetry change record template

The following template can be used in pull requests or release artifacts. Each release should create its own record, linking to release notes, dependency diffs, and evidence.

~~~yaml
telemetry_change:
  id: "OBS-2026-042"
  title: "Upgrade Spring Boot and Spring Modulith"
  status: "proposed" # proposed | verified | deployed | rolled_back
  owner: "platform-observability"
  reviewers:
    - "application-team"
    - "sre"

  release:
    application: "shop-application"
    from:
      spring_boot: "<old-version>"
      spring_modulith: "<old-version>"
      micrometer: "<old-version>"
      micrometer_tracing: "<old-version>"
      opentelemetry: "<old-version>"
    to:
      spring_boot: "<new-version>"
      spring_modulith: "<new-version>"
      micrometer: "<new-version>"
      micrometer_tracing: "<new-version>"
      opentelemetry: "<new-version>"
    git_revision: "<commit-sha>"

  changes:
    - signal: "metrics"
      producer: "spring-modulith-insight"
      name_before: "module.events.published"
      name_after: "module.events.published"
      semantic_change: false
      compatibility: "compatible"
      consumers:
        - "event-dashboard"
        - "event-publication-alert"
      action: "verify scrape and keep query"
      evidence: "<release-note-or-test-link>"

    - signal: "event-publication"
      producer: "spring-modulith-event-publication-registry"
      field_before: "FAILED"
      field_after: "FAILED, ABANDONED"
      semantic_change: true
      compatibility: "migration-required"
      consumers:
        - "event-backlog-dashboard"
        - "event-recovery-runbook"
      action: "add abandoned series and separate alert"
      evidence: "<release-note-or-test-link>"

  runtime:
    service_name: "shop-application"
    environment: "staging"
    sampling:
      strategy: "parent-based-ratio"
      probability: 0.25
    exporters:
      traces: "otlp-http"
      metrics: "prometheus"
      logs: "json"

  validation:
    dependency_diff: "pass"
    meter_contract: "pass"
    prometheus_scrape: "pass"
    trace_contract: "pass"
    log_schema: "pass"
    collector_pipeline: "pass"
    dashboard_queries: "pass"
    alert_rules: "pass"
    load_test: "pending"

  rollout:
    canary: "one-instance"
    start: "<timestamp>"
    success_criteria:
      - "no missing critical meter"
      - "no duplicate Prometheus series"
      - "module spans visible"
      - "event backlog remains within SLA"
    rollback_trigger:
      - "critical metric disappears"
      - "export failure exceeds threshold"
      - "alert query stops matching"
    rollback_revision: "<previous-known-good>"

  evidence:
    baseline: "<artifact-location>"
    after_upgrade: "<artifact-location>"
    dashboards: "<dashboard-links>"
    alerts: "<rule-links>"
    runbook: "<runbook-link>"
~~~

This is a template, not real release data. Replace all placeholders with verified versions, queries, evidence, and decisions. Do not mark `VERIFIED` after only reading release notes without running tests/runtime comparisons.

## 18. Review checklist for upgrade pull requests

### Before merging

- [ ] Recorded old/new versions of all observability dependencies.
- [ ] Read release notes/migration guides for every relevant component.
- [ ] Saved baseline metrics, traces, logs, and Collector config.
- [ ] Classified changes as additive/semantic/breaking.
- [ ] Listed affected dashboards, alerts, SLOs, and runbooks.
- [ ] Verified meter names, types, units, tags, and cardinality.
- [ ] Verified span names, attributes, resource identity, and context propagation.
- [ ] Verified MDC/log fields and structured logging schema.
- [ ] Verified OTLP endpoints, headers, TLS, compression, and Collector pipeline.
- [ ] Written or updated telemetry contract tests.
- [ ] Documented rollout and rollback plans.

### After deploying

- [ ] Prometheus scrape succeeds with no duplicate series.
- [ ] Critical metrics appear with expected labels/units.
- [ ] Traces contain module spans and expected parent relationships.
- [ ] Logs contain correlation fields and parsers read them correctly.
- [ ] Event publication/consumer completion statuses are accurate.
- [ ] Dashboards and alerts return accurate data.
- [ ] Collector shows no abnormal rejected/failed telemetry.
- [ ] Cardinality, memory, ingestion, and storage are within budget.
- [ ] Runbooks and change records are updated with deployment evidence.
- [ ] Recorded retirement date for old telemetry schemas if dual publishing is used.

## 19. Common mistakes when documenting telemetry migrations

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Recording only dependency versions | Unclear what runtime data actually changed | Record schema diff and before/after evidence |
| Comparing only metric names | Misses units, types, tags, and semantic meaning | Document the complete meter contract |
| Treating publication counter as completion | Alerts report healthy while listeners have not processed | Use registry and completion metrics |
| Not inventorying dashboards/alerts | Old queries return empty after deployment | Trace every consumer before merging |
| Not checking cardinality | Storage costs spike unexpectedly | Calculate series budget and bound tag values |
| Using sampled traces to count requests | Skewed SLOs/error rates | Use full-traffic metrics for SLOs |
| Testing only Actuator health | Exporters or backends can still be broken | Test scrapes, traces, logs, and Collector end-to-end |
| Not keeping old snapshots | Cannot compare or roll back queries | Save versioned, timestamped baselines |
| Not documenting convention stability | Unstable instrumentations change schemas unexpectedly | Record maturity, release, and schema version |
| Rolling back code while forgetting registry data | Old version cannot read new publications | Check persistence compatibility before rollout |
| No end date for dual publishing | Two schemas persist indefinitely | Record deprecation date and owner |

## 20. Hands-on exercise: creating a change record for an upgrade

Suppose the team is preparing to upgrade Spring Boot, Spring Modulith, and Micrometer in an application with `order`, `inventory`, and `billing` modules.

1. Record the current BOM/dependency tree and target versions.
2. Export Prometheus scrape, sample traces, sample logs, and Collector config.
3. Read release notes for each component and highlight observability changes.
4. Build a diff table for metrics, traces, logs, resource identity, and event registry.
5. Find dashboards, alerts, SLOs, and runbooks using old names/attributes.
6. Run the new version in staging and collect the same baseline data types.
7. Compare meter names, units, labels, span trees, MDC fields, and exporter output.
8. Test event publication success, failure, retry, and `ABANDONED` if supported by the version.
9. Run dashboard queries and Prometheus rule tests against the new data.
10. Measure cardinality, spans/second, Collector memory, and export failures.
11. Complete rollout/canary criteria and record evidence in the change record.
12. Close the migration only after SRE/application owners confirm and old queries follow the deprecation plan.

Summary table template:

| Signal | Baseline | After upgrade | Compatibility | Consumers to update | Evidence |
| --- | --- | --- | --- | --- | --- |
| Metrics | … | … | … | … | … |
| Traces | … | … | … | … | … |
| Logs | … | … | … | … | … |
| Event registry | … | … | … | … | … |
| OTLP/Collector | … | … | … | … | … |
| Dashboards/alerts | … | … | … | … | … |

### Self-check questions

1. Why is a dependency tree insufficient to prove telemetry compatibility?
2. What is the difference between a metric name change and a metric semantic change?
3. Why should baseline scrapes/traces/logs be saved before upgrading?
4. When Spring Boot opts into OpenTelemetry semantic conventions, which consumers may be affected?
5. Why can `module.events.published` not substitute for listener completion?
6. When Spring Modulith adds the `ABANDONED` state, what must change in dashboards and runbooks?
7. Why should Prometheus meter name collisions be checked before deployment?
8. Why can adding a new tag still be a high-risk change?
9. When changing the shared OTLP endpoint, which precedence rules and signal paths must be verified?
10. What conditions must be met before deleting an old telemetry schema?

## 21. Summary

Documenting telemetry changes is part of the production upgrade workflow. A good change record captures old/new versions and configurations, describes changes to metrics/traces/logs/event lifecycles, identifies affected consumers, compatibility levels, test evidence, rollout, and rollback.

Compare runtime data before and after instead of relying on dependency names or assuming patch/minor upgrades leave telemetry unchanged. With Spring Modulith, pay special attention to module spans, event publication lifecycles, and publication metrics; with Spring Boot/Micrometer/OpenTelemetry, check conventions, meter registration, MDC, resource attributes, and the OTLP pipeline. Close the migration only after dashboards, alerts, SLOs, the Collector, and runbooks have been verified on data from the new version.

## References

- [Spring Modulith 2.2 GA release notes](https://spring.io/blog/2026/11/19/spring-modulith-2-2-ga-2-1-3-and-2-0-10-released/).
- [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Boot 4.2.0-M2 Release Notes — Observability improvements](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2.0-M2-Release-Notes).
- [Micrometer 1.17 Migration Guide](https://github.com/micrometer-metrics/micrometer/wiki/1.17-Migration-Guide).
- [OpenTelemetry — Telemetry Stability](https://opentelemetry.io/docs/specs/otel/telemetry-stability/).
- [OpenTelemetry — General Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/general/).
- [OpenTelemetry — How to write semantic conventions](https://opentelemetry.io/docs/specs/semconv/how-to-write-conventions/).
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).
