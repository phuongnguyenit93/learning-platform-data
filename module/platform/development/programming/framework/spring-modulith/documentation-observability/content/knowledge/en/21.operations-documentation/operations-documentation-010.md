# Do not treat telemetry schemas as immutable contracts

## 1. Why must telemetry schemas be governed?

In a Spring Boot application using **Spring Modulith**, telemetry provides visibility into boundaries and interactions between application modules. For example, the `ordering` module publishes an `OrderPlaced` event, the `payment` module records the payment outcome, and the `notification` module sends notifications. Module-entry spans, event metrics, application metrics, and logs supply the data that dashboards and alerting systems use to monitor these flows.

That data is consumed by many components: Prometheus queries metric names and labels; Grafana dashboards group by module; alert rules filter on status or environment; tracing backends look up spans by attributes; log pipelines parse JSON fields; data platforms may store telemetry long-term for trend analysis. Consequently, metric names, data types, units, labels, span attributes, and log fields become an **operational interface** between producers and consumers.

This interface must be stable enough that dashboards and alerts do not break on every deploy, yet it cannot be strictly immutable. Systems evolve: modules are renamed, instrumentation improves, OpenTelemetry Semantic Conventions update, a label ceases to be useful, or an old metric is replaced. Trying to freeze every schema forever accumulates misleading names, redundant data, and outdated measurements.

The right principle is **controlled evolution**:

1. Treat telemetry schemas as interfaces with consumers and compatibility levels.
2. Classify changes as additive, behavior-changing, or breaking.
3. Communicate, version, or maintain compatibility when needed.
4. Migrate dashboards, alerts, Collectors, and data pipelines before removing old schemas.
5. Measure usage and deprecate only with supporting evidence.

This lesson belongs to the **Operations Documentation** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module teaches how to use Spring Modulith to document application module boundaries and observe runtime interactions in Spring Boot through module graphs, Actuator, event metrics, tracing, and context propagation.

### Learning objectives

After this lesson, you will be able to:

- Identify the components of a telemetry schema: metrics, spans, resources, logs, and event metadata.
- Distinguish telemetry schemas from domain event contracts and business APIs.
- Assess which changes are compatible and which can break dashboards or alerts.
- Design naming, unit, label, attribute, and cardinality rules.
- Use OpenTelemetry Semantic Conventions and schema URLs intentionally.
- Plan migrations, dual-publishing, deprecation, and field removal.
- Manage dashboards, alert rules, and Collectors as schema consumers.
- Test schemas in CI and detect drift before deployment.

## 2. What does a telemetry schema contain?

Not only the metric name is part of the schema. Each signal has its own components that must be documented.

| Signal | Schema components | Examples |
| --- | --- | --- |
| Metrics | Name, type, unit, description, temporality, labels/tags, and value semantics. | Counter of published events; Timer of listener processing latency. |
| Traces | Span name, kind, status, parent/links, attributes, events, and resource attributes. | Module entry span carrying module identifier and invocation type. |
| Logs | Timestamp, severity, body, resource fields, trace/span correlation, and structured attributes. | JSON log with `service.name`, `traceId`, `event.name`. |
| Resources | Service identity, deployment environment, version, instance, and cloud/container metadata. | `service.name=shop-service`, `service.version=2.4.0`. |
| Event metrics | Event type, publishing module, outcome if any, custom tags. | `module.events.published` by module and event type. |

### 2.1. Metric schema

A metric is more than a name. For instance, a latency metric can carry different meanings:

| Property | Example |
| --- | --- |
| Name | `shop.module.listener.duration` |
| Type | Timer / histogram |
| Unit | `seconds` |
| Description | Listener execution duration from start to completion |
| Tags | `module`, `event_type`, `outcome` |
| Aggregation | `count`, `sum`, histogram buckets |

If you keep the name unchanged while switching the unit from seconds to milliseconds, queries and alerts can break silently with no syntax errors. If you switch a Timer to a Gauge or change semantics from processing duration to queue delay, dashboards still show numbers, but their interpretation is wrong.

### 2.2. Trace schema

Trace schemas cover span names, attributes, statuses, events, links, and resource attributes. Example:

~~~text
Span name: spring.modulith.module
Attributes:
  module.identifier = "payment"
  module.method = "authorize"
  module.invocation-type = "BEAN"
Status: ERROR
Resource:
  service.name = "shop-service"
  service.version = "2.4.0"
~~~

Span names and attribute keys are used by dashboards, queries, and alerts. Renaming an attribute key from `module.identifier` to `module.name` can cause saved queries to find zero spans even though the application continues exporting traces successfully.

### 2.3. Log schema

Log schemas include field names and semantics:

~~~json
{
  "@timestamp": "2026-11-27T03:00:00.123Z",
  "severity": "ERROR",
  "service.name": "shop-service",
  "module.identifier": "payment",
  "event.name": "PaymentAuthorizationFailed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

This is an illustrative example, not a mandatory schema. If the log pipeline parses the `trace_id` field, changing it to `traceId` requires updating parsers, dashboards, and correlation links.

## 3. A telemetry schema is not a domain event contract

These two contracts are related, but serve different purposes:

| Characteristic | Domain event contract | Telemetry schema |
| --- | --- | --- |
| Purpose | Transmit business events between modules or services. | Observe, diagnose, measure, and alert. |
| Consumers | Event listeners, integration adapters, business systems. | Dashboards, alerts, Collectors, log/tracing backends, analytics. |
| Content | Business facts consumers need to perform work. | Metadata, measurements, and context for observability. |
| Compatibility | Can directly impact business processing. | Can break queries, dashboards, alerts, or historical analysis. |
| Change policy | Versioning and migration per event contract. | Compatibility windows, migration, and deprecation per telemetry consumers. |

For example, adding a `shippingAddress` field to `OrderPlaced` is a domain event change. Adding the `module.identifier` span attribute or `outcome` metric tag is a telemetry schema change. Do not stuff trace IDs, span IDs, or every observability attribute into domain event payloads solely for dashboard querying convenience.

An event publication counter is also not an event payload. The `module.events.published` metric indicates an instrumented publication; the `OrderPlaced` payload carries business facts. Renaming a metric should not force an event contract change, and altering an event payload should not silently change metric semantics.

## 4. Principles of stability and evolution

Telemetry schemas should follow several principles:

1. **Stabilize semantics before names:** the same metric name must maintain consistent meaning, unit, and aggregation.
2. **Additive before destructive:** adding a field/attribute/tag is usually safer than renaming or removing an active field.
3. **Never promise eternal immutability:** explicitly document version, owner, and support window of a schema.
4. **Consumer-aware:** check dashboards, alerts, SLOs, data pipelines, and historical queries before making changes.
5. **Make migrations observable:** dual-publish or emit schema-version markers if needed.
6. **Do not mechanically version everything:** only create a new metric name version when semantics or compatibility genuinely require it.
7. **Keep cardinality low:** never add unique identifiers as metric labels.
8. **Follow shared conventions:** prefer OpenTelemetry Semantic Conventions and system naming conventions.

Schemas need sufficient documentation so others know which fields are guaranteed, which are optional, data types, units, allowed values, cardinality, and lifecycle.

## 5. Classifying changes by compatibility impact

You cannot conclude a change is safe just because code compiles or exporters still run. Evaluate from both producer and consumer perspectives.

| Change type | Example | Risk | Recommendation |
| --- | --- | --- | --- |
| Additive | Adding a new optional span attribute; adding a label with a small value domain. | Usually low, though it can raise cardinality or change query grouping. | Can roll out directly after assessing cost and privacy. |
| Rename | Renaming `module.identifier` to `module.name`; renaming a metric. | Old queries no longer match. | Dual-publish or migrate consumers before removing the old field. |
| Remove | Deleting an active label, attribute, or log field. | Dashboards, alerts, and ETL jobs can break. | Deprecate, measure usage, and provide a transition window. |
| Semantic change | Same metric name switching from event published to listener completed. | Historical data is no longer comparable. | Use a new name or version; never change semantics silently. |
| Type change | Counter to Gauge; Timer to DistributionSummary. | Query aggregations and units may break. | Treat as breaking; create a new metric and migrate. |
| Unit change | Seconds to milliseconds. | Alert thresholds and charts are off by a factor of 1,000. | Rename or update unit metadata per conventions; migrate queries and alerts. |
| Cardinality change | Adding `orderId`/`customerId` as a tag. | Time series spike sharply; cost and memory surge. | Never put unique IDs into metric labels. |
| Allowed-value change | `outcome` adds `PARTIAL` or changes `SUCCESS` to `OK`. | Old dashboard filters may miss data. | Add value and update consumers; document the enum. |

### 5.1. Additive changes are not always harmless

Adding a span attribute usually does not break queries filtering on older attributes. However, adding a metric label can multiply time series. For instance, a metric with 5 modules and 3 outcomes has at most 15 combinations; adding a `region` label with 20 values can raise that to 300 combinations.

Adding an enum value can also break dashboards if queries use an allowlist or alerts only match `SUCCESS`/`ERROR`. Thus, additive changes still require assessing cardinality, filters, and semantics.

### 5.2. Semantic changes are breaking even if names stay the same

Suppose `shop.module.listener.duration` initially measures time from listener start to completion. A release changes it to measure time from event publication to listener completion. Name and unit stay the same, yet the new metric now includes queue/commit delay.

The p95 dashboard will shift dramatically and latency alerts may fire continuously. This is a breaking semantic change; create a new metric whose name and description clearly reflect queue delay or processing duration.

## 6. Naming rules and metadata

### 6.1. Metric names

Metric names should:

- Use stable names describing what is measured.
- Have clear units, preferring base units such as seconds and bytes.
- Distinguish counts, durations, sizes, and states.
- Never embed environment, instance, module ID, or tenant into the metric name; use appropriate labels/resource attributes.
- Never change type/semantics under the same name.

Examples:

| Metric | Meaning | Type/unit |
| --- | --- | --- |
| `shop.module.invocations` | Number of instrumented module entries. | Counter, count. |
| `shop.module.listener.duration` | Listener processing time. | Timer, seconds. |
| `shop.event.processing.delay` | Delay from publication to processing start. | Timer/distribution, seconds. |
| `shop.event.publication.failures` | Number of failed publications under defined semantics. | Counter, count. |

These are illustrative custom names. With Micrometer, registries may convert names to their own conventions—for example, Prometheus uses underscores and corresponding suffixes. Always verify actual names on Actuator `/metrics` and `/prometheus`.

### 6.2. Labels/tags

Choose tags representing bounded sets:

~~~java
Counter.builder("shop.module.invocations")
    .description("Number of instrumented module invocations")
    .tag("module", moduleIdentifier)
    .tag("invocation_type", invocationType)
    .tag("outcome", outcome)
    .register(meterRegistry)
    .increment();
~~~

The example above illustrates attaching tags with small value domains. `moduleIdentifier`, `invocationType`, and `outcome` must be constrained by an application-managed catalog.

Avoid tags such as:

- `trace_id`, `span_id`.
- `order_id`, `customer_id`, `email`.
- URL paths containing dynamic IDs or query strings.
- Full exception messages.
- SQL statements or message payloads.

These values create high cardinality or may contain sensitive data. When investigating a single request, use trace/log correlation instead of metric labels.

### 6.3. Span attributes and OpenTelemetry Semantic Conventions

For traces, prefer standardized semantic conventions for HTTP, databases, messaging, deployments, and service resources. For example, `service.name`, `service.version`, and `deployment.environment.name` are widely understood resource attributes in OpenTelemetry.

Spring Modulith-specific attributes such as module identifier should have clear namespaces and documented semantics. Do not rename standard conventions to local preferences because other backends, dashboards, or instrumentations may depend on the standard keys.

OpenTelemetry Semantic Conventions can evolve across versions; some conventions go through migration or renaming phases. Record the convention version/schema URL when supported by instrumentation, and read migration guides rather than assuming keys remain immutable forever.

### 6.4. Resource attributes differ from span attributes

Resources describe the entity producing telemetry, such as service, version, environment, host, or container. Span attributes describe a specific operation, such as module, method, or event type.

Do not set `service.version` as an individual span attribute on every span if it is a process-wide attribute. Do not set `orderId` as a resource attribute because resources attach to many spans and can severely inflate cardinality.

## 7. Spring Modulith schemas and event metrics

Spring Modulith provides helpful telemetry, but treat meter names and tags as part of an integration surface that can evolve across versions.

### 7.1. Module-entry observations

Insight/observability integrations can create module-entry observations at instrumented module API entry points. Common tags include:

- `module.identifier`
- `module.name`
- `module.method`
- `module.invocation-type`

Dashboards or tracing queries can use these tags to filter modules. When upgrading Spring Modulith, check release notes and actual span output to confirm keys, types, and allowed values. Do not assume every method or self-invocation produces a span.

### 7.2. Event publication metrics

Spring Modulith provides event publication metrics, including the aggregate `module.events.published` meter and per-module/event-type counters in corresponding integrations. Meter names, tag keys, and registry export formatting may change when upgrading the framework or registry.

Verification procedure:

~~~bash
curl -s http://localhost:8080/actuator/metrics/module.events.published
curl -s http://localhost:8080/actuator/prometheus
~~~

Check:

1. Is the meter registered?
2. Which keys appear in `availableTags`?
3. How does the Prometheus exporter transform names and tags?
4. Is any filter dropping meters or tags?
5. Which exact keys do current dashboards and alerts depend on?

The publication counter does not prove listeners completed. If you need to track outcomes, create dedicated meters with clear semantics such as listener attempts, completions, or failures; document retry and transaction semantics explicitly.

### 7.3. ModulithEventMetricsCustomizer

Spring Modulith allows customizing tags on per-event metrics via `ModulithEventMetricsCustomizer` in supported versions. This extension point can add low-cardinality business classifications such as channel or event source.

~~~java
@Bean
ModulithEventMetricsCustomizer eventMetricsCustomizer() {
    return metrics -> metrics.customize(
        OrderPlaced.class,
        (event, builder) -> builder.tags(
            "channel",
            event.channel().name().toLowerCase(Locale.ROOT)
        )
    );
}
~~~

This snippet assumes the event exposes `channel()` and the API matches your Spring Modulith version. Before relying on this tag, verify which meter it appears on and confirm dashboards query that exact meter. Do not assume custom tags on per-event counters automatically apply to the aggregate counter.

### 7.4. Module identifiers have broad blast radius

Renaming a module can affect:

- Module graphs and `Documenter` documentation.
- `module.identifier` on spans.
- Event metric tags or meter names.
- Dashboard variables and groupings.
- Alert rules, recording rules, and runbooks.
- Log fields and historical queries.

Therefore, renaming a module identifier should be handled as a telemetry schema migration, even when refactoring a package or class is an internal code change. Update consumers alongside the release plan and keep old/new name mappings during the transition window if backends need historical correlation.

## 8. Versioning: when should a schema be versioned?

Not every attribute addition warrants a version bump. Choose governance based on impact scope:

| Scope | Governance approach |
| --- | --- |
| Adding optional attribute, semantics unchanged | Additive change; update schema docs, no major version bump required. |
| Adding a tag with a new value domain | Document allowed values and verify dashboards/alerts. |
| Changing metric type/unit/meaning | Create a new metric or new schema version; keep old metric during migration. |
| Renaming span/log field | Dual-write or support both old/new keys; deprecate old key after consumers migrate. |
| Changing standard convention | Document convention/schema URL and migration path per upstream guidance. |
| Changing resource identity | Plan carefully because service/environment grouping, retention, and dashboards may split series. |

### 8.1. Version the metric name or add a version label?

Do not add a `schema_version` label to every metric just for versioning. That label multiplies time series and forces dashboards to handle multiple series. For breaking semantic changes, a new metric name is usually clearer and easier to migrate.

Example:

~~~text
shop.module.listener.duration
shop.module.listener.processing.duration
~~~

The first metric can continue reflecting the old semantics during deprecation; the second carries the new semantics. Exact names should follow organizational naming conventions.

### 8.2. Versioning span/log schemas

For spans and logs, you can:

- Keep old attributes while adding new attributes during a transition period.
- Record `schema_url`/schema version on instrumentation or resources where supported.
- Include `service.version` in the resource to identify the application version emitting telemetry.
- Normalize field names in the Collector if multiple producer versions must be supported.

`service.version` does not completely replace schema versioning: one service version may emit multiple schemas, or multiple service versions may emit the same schema. Keep application version and telemetry contract version distinct.

## 9. Consumers of telemetry schemas

Producers are not the only side to consider. Before changing a schema, list all consumers.

| Consumer | Depends on | Risk when schema changes |
| --- | --- | --- |
| Prometheus recording rules | Metric name, labels, type, unit. | Rules stop matching or aggregate incorrectly. |
| Alert rules | Queries, thresholds, label selectors. | Alerts go silent or misfire. |
| Grafana dashboards | Queries, variables, field names, units. | Blank panels or wrong units displayed. |
| Tracing backend queries | Span names, attributes, resource fields. | Searches/filters stop finding spans. |
| Log parsers | JSON field names, timestamp, severity. | Parse errors or dropped fields. |
| Data warehouse/ETL | Schemas, event time, dimensions. | Ingestion jobs fail or historical data becomes inconsistent. |
| SLO/reporting | Metric semantics, aggregation windows. | SLI meaning shifts without an intentional SLO change. |
| Runbooks | Metric names, endpoints, dashboard links. | Investigation instructions become outdated. |

### 9.1. Managing dashboards and alerts as code

Store dashboard provisioning, Prometheus rules, and Collector configurations in version control. When renaming a metric/tag:

1. Find all queries referencing the old name.
2. Find alert/recording rules using the old label.
3. Find dashboard variables and transformations.
4. Find log parsers or trace queries depending on the field.
5. Update runbooks and operational guides.
6. Test queries against both old and new data before removing the field.

Not all consumers live in the same repository. Maintain an owner/catalog or notification process for platform teams, SREs, and data teams.

### 9.2. Dashboards must tolerate mixed-version rollouts

During a rolling deployment, some instances may emit the old schema while others emit the new schema. Queries must handle both during migration, or dashboards should clearly display the selected version.

If both old and new fields appear simultaneously, avoid summing two series representing the same request. Filter by service version, group separately, or use unified queries with deduplication logic.

## 10. Controlled migration workflow

A safe telemetry schema migration typically follows these steps:

~~~mermaid
flowchart TD
    A["Propose schema change"]
    B["Assess compatibility and consumers"]
    C{"Breaking change?"}
    D["Additive rollout"]
    E["Dual-publish / dual-read"]
    F["Migrate dashboards, alerts, ETL"]
    G["Observe mixed-version and usage"]
    H["Deprecate old field"]
    I["Remove after compatibility window"]
    J["Update schema docs and runbooks"]
    A --> B --> C
    C -->|"No"| D --> F --> G --> J
    C -->|"Yes"| E --> F --> G --> H --> I --> J
~~~

### 10.1. Step 1 — Propose and state rationale

Each change should document:

- Current field/metric/span and current semantics.
- Problem being solved.
- New schema and intended semantics.
- Owning producer/service/module.
- Known consumers.
- Compatibility window and target deprecation/removal dates.
- Cardinality, privacy, storage, and query cost risks.

Do not change schemas just because a new name looks “prettier” without clear operational benefit.

### 10.2. Step 2 — Classify and approve

Mark the change as additive, behavior-changing, or breaking. For breaking changes, telemetry owners, dashboard/alert owners, and consuming teams must sign off on the plan.

A heavy approval process is not required for every optional attribute; however, changes to metric semantics, units, resource identities, or event processing outcomes can affect SLOs and reporting and must be reviewed.

### 10.3. Step 3 — Dual-publish or adapter

For metric renames:

~~~java
meterRegistry.counter(
    "shop.module.invocations",
    "module", moduleIdentifier,
    "outcome", outcome
).increment();

// Only during the compatibility window: new metric reflects identical semantics.
meterRegistry.counter(
    "shop.module.entry.count",
    "module", moduleIdentifier,
    "outcome", outcome
).increment();
~~~

The example above illustrates dual-publishing two counters with identical semantics. Evaluate cost and ensure dashboards do not sum both series into double counts. Consider a Collector adapter or recording rule if that is cleaner than instrumenting twice in the producer.

For span/log field renames, emit both old and new keys temporarily or normalize in the Collector. Never dual-write indefinitely; set a clear owner and end date.

### 10.4. Step 4 — Migrate consumers before removing

A typically safe order:

1. Deploy the producer emitting the new schema while retaining the old schema.
2. Deploy Collectors/parsers supporting both.
3. Migrate dashboards and alerts to the new schema.
4. Confirm new queries return data and test alerts work.
5. Monitor remaining producers/consumers using the old schema.
6. Deprecate and remove the old schema after the compatibility window.

For metric renames, ensure dashboards never sum old and new metrics simultaneously if both measure the same event. For trace/log fields, check whether historical queries need fallback to the old key during the retention period.

### 10.5. Step 5 — Observe and roll back

During rollout, monitor:

- Ratio of instances emitting new vs. old schema.
- New time series count and cardinality growth.
- Query errors, no-data panels, and alert firings.
- Collector parse/rejection errors.
- Backend ingest volume, storage, and index latency.
- Unexpected changes in SLOs/SLIs.

If the new schema breaks consumers, roll back the producer or temporarily restore the adapter. Never remove the old field before migration is verified successful.

### 10.6. Step 6 — Deprecate and remove

Deprecation requires:

- Notice that the old field will stop being emitted.
- Documentation for the new schema and example queries.
- Deprecation date and target removal date.
- Migration instructions for consumers.
- How to audit remaining usage.
- Owner handling exceptions or unmigrated consumers.

Remove only after evidence confirms consumers have migrated or owners accept losing compatibility. For historical data, retain mapping/documentation explaining why old series ended.

## 11. Collectors and pipeline transformations are also schema boundaries

Collectors can rename, add, drop, or normalize attributes/labels. Those processors are part of the contract seen by dashboards.

For example, a Collector might normalize environment labels or map old attributes to new keys. When making changes:

- Verify processors preserve the intended resource/span scope.
- Avoid overwriting source values without documentation.
- Monitor dropped attributes and transformation errors if exposed by processors.
- Ensure traces/metrics/logs pipelines apply consistent mappings where required.
- Version-control Collector config and deploy in a controlled manner.

Do not use Collector transformations to mask a broken producer schema over the long term. Adapters are useful during compatibility windows; producers still need to be migrated and documented.

### 11.1. OpenTelemetry schema URL

OpenTelemetry supports attaching a schema URL to resources/scopes to indicate which schema describes the telemetry. During schema transitions, schema URLs can help consumers determine which mapping to apply if supported by the ecosystem/tooling in use.

Do not invent fake schema URLs or assume every backend automatically migrates attributes based on URLs. Confirm the SDK, Collector, exporter, and backend actually preserve and understand that metadata. Otherwise, versioning must still follow standard producer-consumer workflows.

### 11.2. Semantic Conventions migration

When upgrading OpenTelemetry instrumentation or semantic conventions:

1. Read convention release notes/migration guides.
2. Identify old attributes, new attributes, and dual-support phases.
3. Check whether the SDK/agent can emit both keys.
4. Update trace queries, dashboards, and data pipelines.
5. Test with sample traces in staging.
6. Remove old keys only once consumers have migrated.

## 12. Testing telemetry schemas in CI

Telemetry schemas can be tested like interfaces. The goal is not to freeze every field, but to catch unintended changes and require changers to update consumers.

### 12.1. Metric contract tests

A test can boot the application context, execute a representative action, and verify:

- Required metrics are registered.
- Types and units match semantics.
- Required tag keys are present.
- Values fall within the allowed list.
- No tags contain unique IDs or sensitive data.

Example check with Micrometer `MeterRegistry`:

~~~java
Meter meter = meterRegistry.find("shop.module.invocations")
    .tag("module", "payment")
    .meter();

assertThat(meter).isNotNull();
assertThat(meter.getId().getType()).isEqualTo(Meter.Type.COUNTER);
assertThat(meter.getId().getTag("outcome")).isEqualTo("SUCCESS");
~~~

This is an illustrative test; metric names, tags, and APIs must match your implementation. With a Prometheus registry, also check exposition output because meter names may be normalized.

### 12.2. Span schema snapshots

In integration tests, trigger a representative operation and collect spans using an in-memory exporter or appropriate test tracer. Assert fields that must remain stable:

- Span name or operation convention.
- Resource attributes such as `service.name`.
- Module attributes used in dashboards.
- Status and error recording.
- Parent/child relationships or links if tests verify propagation.

Avoid brittle full-span snapshots if the SDK adds internal attributes across versions. Assert only the contract consumers genuinely depend on.

### 12.3. Structured log schema checks

Write a sample log record and parse its JSON to verify:

- Timestamp carries offset/UTC per convention.
- Severity maps correctly.
- `service.name`, module, and event fields exist.
- Trace/span IDs use expected field names.
- No tokens, sensitive payloads, or out-of-policy personal data appear.

### 12.4. Consumer contract tests

Dashboards and alerts should also be tested:

- PromQL parses cleanly and queries return series against fixture data.
- Dashboard panels do not go `no-data` when the new schema is emitted.
- Alert tests transition to `firing` when fixtures satisfy trigger conditions.
- Log parsers read both old and new schemas during compatibility windows.
- Trace queries find spans by the new attributes.

Representative telemetry fixtures can be stored per version to test parsers, queries, and migrations. Strip sensitive data from fixtures.

### 12.5. Schema diffs in pull requests

A PR modifying instrumentation should include a table:

| Item | Content to record |
| --- | --- |
| Old schema | Current metric/span/log fields. |
| New schema | New fields, renamed fields, or new semantics. |
| Compatibility | Additive, behavior-changing, or breaking. |
| Consumers | Affected dashboards, alerts, ETL jobs, runbooks. |
| Migration | Dual-publish, adapters, rollout, and deprecation window. |
| Validation | Metric/span/log tests, queries, and alerts. |

If no schema changes occur, the PR can still explicitly note that the instrumentation contract is unchanged so reviewers know it was evaluated.

## 13. Cardinality, privacy, and storage cost

Schema evolution can drive up costs even without immediately breaking dashboards.

### 13.1. Metric cardinality

Prometheus creates time series per combination of metric name and label values. Adding a label with thousands of values can cause series counts to surge.

Example:

| Label | Hypothetical value count |
| --- | ---: |
| `module` | 8 |
| `outcome` | 4 |
| `region` | 5 |
| `customer_id` | 100,000 |

Combinations can jump from 8 × 4 × 5 = 160 to 16 million if `customer_id` is added. This is only an illustrative calculation; actual counts depend on observed combinations, but it shows why unique IDs do not belong in metric labels.

### 13.2. Span attributes also have costs

Trace backends generally tolerate higher-cardinality attributes than metric labels, yet still incur indexing, storage, and query costs. Avoid attaching full request/response bodies, SQL text, tokens, or personal data to every span.

Only add an attribute if it aids querying/investigation and has retention, masking, and access control rules.

### 13.3. Logs can expose sensitive data

Log schemas must specify:

- Which fields are allowed to be logged.
- Which fields must be masked or hashed.
- Which fields must never be logged (access tokens, passwords, payment secrets).
- Who can query logs and retention periods.
- How personal data is handled per organizational policy.

Schema changes are not an excuse to dump entire business payloads into logs. Use allowlists and minimal structured fields.

## 14. Ownership and lifecycle governance

A schema can only evolve safely when producer and consumer owners are known.

| Role | Responsibility |
| --- | --- |
| Module owner | Defines module telemetry semantics and ensures accurate instrumentation. |
| Observability/platform owner | Maintains shared conventions, Collector pipelines, and the schema catalog. |
| Dashboard/alert owner | Updates queries, thresholds, and tests consumers. |
| Data platform owner | Checks ETL, retention, and historical compatibility. |
| Service owner | Coordinates rollouts, versions, and rollbacks. |

### 14.1. Minimum schema catalog

Each critical metric/span/log field should have:

- Canonical name and old aliases if any.
- Description of semantics.
- Producer owner.
- Type, unit, and allowed values.
- Labels/attributes and expected cardinality.
- Sensitivity/privacy classification.
- Known consumers.
- Initial version, active/deprecated status, and removal date.
- Links to dashboards, alerts, runbooks, and tests.

The catalog can live in YAML, repository docs, or a central metadata system. A small catalog does not require a new platform; what matters is reviewing and updating it alongside code.

### 14.2. Lifecycle states

A simple lifecycle:

~~~text
PROPOSED -> ACTIVE -> DEPRECATED -> REMOVED
~~~

- `PROPOSED`: schema is under review and not yet a supported contract.
- `ACTIVE`: producer emits it and consumers may rely on it.
- `DEPRECATED`: still emitted during the compatibility window, but no new consumers should adopt it.
- `REMOVED`: producer no longer emits it; historical mappings may remain in documentation.

Do not leave fields in `DEPRECATED` indefinitely. Every legacy schema needs an owner, deadline, and removal criteria.

## 15. Troubleshooting when schema changes cause telemetry to disappear

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Dashboard panel blank after deploy | Metric name or tag key changed. | Check `/actuator/metrics`, `/actuator/prometheus`, and old/new queries. |
| Alert stops firing despite rising errors | Alert selector misses new labels or semantics changed. | Run query directly; inspect labels and alert fixtures. |
| p95 jumps/drops suddenly | Unit, histogram buckets, or timer semantics changed. | Check units, bucket boundaries, count/sum, and metric version. |
| Metric cardinality rises | Added high-cardinality tag or dynamic URL/ID. | Compare active series before/after; drop unbounded labels. |
| Trace query cannot find module | Attribute key/value or span name changed. | Open raw spans; compare resource/span attributes. |
| Log parser reports missing field | JSON field renamed/retyped or timestamp format changed. | Inspect raw logs, parser errors, and schema compatibility. |
| ETL job fails after upgrade | Schema mapping or field type changed. | Check schema registry/fixtures, backfills, and consumer versions. |
| Historical data splits in two | Old and new producers emit two metric/schema names. | Group by `service.version`/schema; update unified query. |
| Module rename breaks alerts | Module identifier used as tag and filter. | Compare module graph, span tags, event metric labels, and dashboard variables. |
| New metric doubles | Dual-publishing while dashboard sums old and new series. | Inspect query aggregation and compatibility logic. |

### Investigation workflow

1. Pinpoint when the schema changed relative to deployments.
2. Compare raw telemetry before and after the change.
3. Verify whether the producer is emitting data.
4. Verify whether the Collector is renaming/filtering/dropping fields.
5. Run new and old queries directly against the backend.
6. Check dashboards, alerts, and ETL consumers.
7. If needed, re-enable old fields or an adapter during the compatibility window.
8. Update the catalog and runbooks after resolving.

## 16. Pre-release checklist for new schemas

Before deploying a telemetry change, confirm:

1. **Semantics:** new metric/span/log fields are clearly defined without ambiguity against old fields.
2. **Type and unit:** counter, gauge, timer, histogram, and units do not shift implicitly.
3. **Naming:** names comply with Micrometer/OpenTelemetry and system conventions.
4. **Labels/attributes:** allowed values are bounded; no unique IDs added to metrics.
5. **Privacy:** no secrets, tokens, payloads, or out-of-policy personal data emitted.
6. **Module identity:** module identifier changes are evaluated across graph, spans, event metrics, and dashboards.
7. **Consumers:** dashboards, alerts, recording rules, log parsers, trace queries, ETL, and runbooks are reviewed.
8. **Compatibility:** additive vs. breaking changes are classified.
9. **Migration:** dual-publish/adapter, compatibility window, and removal date exist if needed.
10. **Testing:** metric/span/log schemas and consumer queries have CI/staging tests.
11. **Mixed version:** rolling deployments can handle old and new producers simultaneously.
12. **Rollback:** there is a path to revert to the old schema or enable an adapter if consumers fail.
13. **Cost:** cardinality, storage, ingestion, and query costs are estimated.
14. **Ownership:** producer and consumer owners know the change schedule.
15. **Documentation:** schema catalog, dashboards, and runbooks are updated.

## 17. Hands-on exercises

### Exercise 1 — Classify schema changes

A PR makes three changes: adds a `module.operation` span attribute, changes a metric unit from milliseconds to seconds, and changes the tag `outcome=SUCCESS` to `outcome=OK`. Classify each change as additive or breaking. List potentially affected consumers and required migrations.

### Exercise 2 — Dual-publishing metrics

Create a new counter metric with the same semantics as an old metric. Emit both in staging. Update the Grafana dashboard to read only the new metric and confirm it does not double-count both series. Then propose a removal date for the old metric based on usage.

### Exercise 3 — Changing a module identifier

Rename the `notification` module in an experimental branch. Inspect the module graph, module-entry span attributes, event metrics, Grafana variables, and alert rules. List every consumer requiring migration before release.

### Exercise 4 — Metric contract testing

Write a test using `MeterRegistry` confirming the invocation metric is of type Counter, the `module` tag belongs to the allowed catalog, and `customer_id` is absent. Try adding a new high-cardinality tag and explain why tests should block it.

### Exercise 5 — Mixed-version deployment

Simulate two instances: instance A emits the old schema and instance B emits the new schema. Write a query or adapter supporting both during the compatibility window. Verify dashboards do not double-count and alerts do not miss outcomes.

### Exercise 6 — Deprecation and consumer inventory

Pick a span attribute or log field currently used by a dashboard. Build a consumer inventory, deprecation date, usage measurement method, and removal criteria. Write a short runbook for handling an unmigrated consumer.

### Self-check questions

**Question 1.** Why should telemetry schemas not be treated as strictly immutable?

**Answer:** Instrumentation, framework conventions, module structure, and operational needs evolve. Schemas must evolve, but with a compatibility policy so consumers do not break unexpectedly.

**Question 2.** Is adding a metric label always a safe additive change?

**Answer:** No. A new label can spike cardinality or alter query groupings and alert filters.

**Question 3.** When should a new metric name be created?

**Answer:** When a metric changes type, unit, or semantics such that old and new data are no longer directly comparable. Do not keep the same name and silently change meaning.

**Question 4.** Why inventory consumers before removing a span attribute?

**Answer:** Dashboards, alerts, trace queries, ETL jobs, and runbooks may rely on that attribute; removing it early breaks them or corrupts behavior.

**Question 5.** Is `service.version` equivalent to a telemetry schema version?

**Answer:** No. It identifies the application version emitting telemetry; one service version can emit multiple schemas, and multiple service versions can emit the same schema.

**Question 6.** What are the risks of dual-publishing metrics?

**Answer:** Higher ingestion/cardinality costs and potential double-counting if dashboard queries read both old and new metrics together.

**Question 7.** Is the `module.events.published` event metric a domain event contract?

**Answer:** No. It is publication telemetry; the domain event payload is the business contract for listeners and integration consumers.

## 18. References

- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): naming and attribute conventions for traces, metrics, logs, and resources.
- [OpenTelemetry — Schema](https://opentelemetry.io/docs/specs/otel/schemas/): schema URLs and telemetry schema transitions.
- [OpenTelemetry — Resource](https://opentelemetry.io/docs/concepts/resources/): resource attributes identifying the telemetry-producing entity.
- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): metric streams, temporality, aggregation, and attributes.
- [Micrometer — Meter](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): meter types, naming, and tags.
- [Micrometer — Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html): naming rules and registry conversions.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module-entry observations, event metrics, and Insight Starter.
- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html): application events and the Event Publication Registry.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): time series, metric names, and labels.
- [Prometheus — Instrumentation Practices](https://prometheus.io/docs/practices/instrumentation/): naming, labels, cardinality, and instrumentation guidance.

**Key takeaway:** telemetry schemas are operational interfaces between applications and consumers such as Collectors, dashboards, alerts, tracing backends, and data pipelines. Keep semantics, types, and units stable; allow controlled evolution; assess cardinality/privacy; and migrate consumers before removing fields. With Spring Modulith, changing a module identifier or event metrics can simultaneously impact module graphs, spans, dashboards, and alert rules. Good schema governance lets the system evolve while operators still interpret data accurately.
