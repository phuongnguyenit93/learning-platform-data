# Telemetry Schema and Checking Name or Unit Changes

Telemetry is a data contract between the application, OpenTelemetry SDK/Agent, Collector, backend, and the dashboards/alerts consuming that data. This contract encompasses metric names, units, data types, meanings, attributes, Resource, Instrumentation Scope, aggregation, and temporality. When a component renames a metric or changes its unit without a compatibility plan, the backend may create new series, queries may return wrong results, or alerts may stop firing without any obvious error.

Therefore, telemetry changes must be governed like API changes: identify owners, document schemas, classify compatibility impact, test producers and consumers, roll out transitions in phases, and only then retire the legacy schema. Never change the unit or meaning of a metric under the same name without checking every downstream system that relies on it.

## 1. What Does a Telemetry Schema Include?

For metrics, a schema contract should describe at least:

- Metric name and business/technical meaning.
- Unit following a consistent unit convention.
- Instrument type and metric data type.
- Appropriate aggregation and temporality.
- Allowed attributes, data types, and meaning of each key.
- Resource identity and Instrumentation Scope.
- Histogram boundaries or aggregation configuration, if any.
- Owner, schema version, lifecycle status, and deprecation plan.

Example of a condensed contract:

~~~yaml
metric:
  name: app.order.processing.duration
  description: Time spent processing an order
  unit: s
  instrument: histogram
  data_type: histogram
  temporality: cumulative
  attributes:
    - name: order.channel
      type: string
      allowed_values:
        - web
        - mobile
        - partner
    - name: result
      type: string
      allowed_values:
        - success
        - failure
  explicit_bucket_boundaries:
    - 0.01
    - 0.05
    - 0.1
    - 0.25
    - 0.5
    - 1
    - 2.5
  owner: commerce-platform
  schema_version: 2
~~~

This is an internal governance contract example, not a mandatory OTLP configuration. Its purpose is to ensure producers and consumers agree on the exact meaning before a metric is emitted.

## 2. Distinguishing Name, Unit, and Meaning

The metric name identifies the measurement; the unit tells how to interpret the value; the description explains the meaning. All three must remain consistent.

Examples:

| Name | Unit | Meaning |
| --- | --- | --- |
| `app.order.processing.duration` | `s` | Time spent processing an order |
| `app.order.payload.size` | `By` | Size of the order payload |
| `app.orders.completed` | `{request}` or `{order}` per chosen semantics | Number of completed orders |
| `app.worker.active` | `{worker}` | Number of active workers |

Avoid embedding the unit into the metric name when a dedicated `unit` field can express it. Likewise, do not alter the description to mask a change in metric semantics. If a metric previously measured end-to-end request duration and now measures only internal processing time, that is a semantic change even if the name and unit remain unchanged.

## 3. Units Should Follow UCUM Conventions

OpenTelemetry recommends UCUM units so backends and tools interpret measurements consistently. Common units:

| Quantity | Example unit | Meaning |
| --- | --- | --- |
| Duration | `s` | seconds |
| Duration in milliseconds | `ms` | milliseconds |
| Data | `By` | bytes |
| Data rate | `By/s` | bytes per second |
| Ratio | `1` | dimensionless |
| Request count | `{request}` | number of requests |
| Connection count | `{connection}` | number of connections |

Do not invent non-standard unit strings when standard units exist. In particular, never record durations in milliseconds while declaring the unit as seconds; data may still export cleanly, yet every unit-aware chart and alert will be wrong.

## 4. Metric Names Are Part of the Contract

Metric names are referenced across backend queries, dashboards, recording rules, alert rules, and reports. Renaming a metric can break existing consumers so they no longer find the series.

Example changes:

| Old schema | New schema | Impact |
| --- | --- | --- |
| `app.order.duration` | `app.order.processing.duration` | Series name changes |
| `app.http.requests` | `app.http.server.requests` | Consumers must update queries |
| `app.payload.bytes` | `app.payload.size` | Must confirm equivalent meaning |
| `app.orders.count` | `app.orders.completed` | May change the scope of counted events |

Do not rename metrics purely for aesthetics. Before renaming, verify the new name accurately describes the measurement and aligns with module/service naming conventions.

## 5. Changing Units Under the Same Metric Name Is a Breaking Change

Suppose an older metric emitted duration in milliseconds:

~~~java
histogram.record(250); // unit: ms
~~~

Later, the code is changed to record seconds:

~~~java
histogram.record(0.250); // unit: s
~~~

If the metric name stays identical while unit and scale change, some backends create a separate stream, some queries misread the values, or dashboards display values off by a factor of 1000. Actual behavior depends on the backend and ingestion pipeline; never rely on the backend automatically detecting a unit mismatch.

The safer path is to publish a new metric with an explicit contract, for example:

| Metric | Unit | Value for the same measurement |
| --- | --- | ---: |
| `app.order.duration.ms` | `ms` | `250` |
| `app.order.processing.duration` | `s` | `0.250` |

The unit suffix in the first example merely illustrates a legacy schema. For new schemas, prefer the `unit` field and a name describing the quantity. Never write two different scales into the same metric identity.

## 6. Changing Metric Type Is Also a Breaking Change

Metric type determines semantics and which downstream operations are valid.

| Type | Meaning | Change considerations |
| --- | --- | --- |
| Counter / Monotonic Sum | Cumulative value that only increases | Changing to Gauge alters semantics |
| UpDownCounter | Value that can increase or decrease | Not equivalent to Counter |
| Histogram | Distribution of observations | Changing to Gauge loses the distribution |
| Gauge | Value observed at collection time | Cannot be summed like a Counter |

For instance, active worker count can go up and down and should not be modeled as a monotonic Counter. If an existing metric used the wrong type and needs fixing, publish a new contract and migrate consumers; never silently switch types under the same metric name.

## 7. Attributes Are Part of the Schema

Attributes define dimensions distinguishing data points. Changing attribute keys, types, or semantics can cause the backend to create new series or cause queries to stop matching.

Examples:

| Old | New | Risk |
| --- | --- | --- |
| `http.method` | `http.request.method` | Old dashboards fail to find the dimension |
| `route` with full URL | `http.route` as route template | Values and cardinality change |
| `status` as string | `status` code as integer | Query/label matching changes |
| `region` from request | `region` from Resource detector | Data source and scope change |

Do not focus solely on key names. Verify value semantics, data types, allowed value sets, cardinality, and whether the attribute belongs on Resource vs. data points. Moving an attribute from Resource to data point is also a schema change because grouping and querying change.

## 8. Histogram Boundaries Are a Governable Contract

Histogram explicit bucket boundaries affect how backends compute distributions and percentiles. Changing boundaries can make before-and-after data incomparable within the same query.

Old schema example:

~~~yaml
explicit_bucket_boundaries:
  - 0.1
  - 0.5
  - 1
  - 5
~~~

New schema:

~~~yaml
explicit_bucket_boundaries:
  - 0.01
  - 0.05
  - 0.1
  - 0.25
  - 0.5
  - 1
  - 2.5
~~~

Adding buckets can improve low-latency resolution, but the backend must handle histogram streams and transition boundaries properly. Do not mix data with different boundaries as if they share one schema unless the backend supports compatible conversions.

## 9. Temporality Also Affects Interpretation

Sums and Histograms can be exported with cumulative or delta temporality. This is part of the contract because queries and backends need to know what interval each point represents.

- Cumulative: aggregation since the start time of the series.
- Delta: aggregation for the current interval.

Changing temporality can break rate/total queries. A dashboard assuming cumulative may miscalculate when given delta; a pipeline assuming delta may double-count when given cumulative.

When changing temporality, verify SDK exporter preferences, `MetricReader`, Collector processors, backend ingest semantics, and all queries. Never change only one side.

## 10. Resource and Instrumentation Scope Must Also Stay Stable

Resource describes the source emitting telemetry, such as service name, environment, and instance. Instrumentation Scope describes the library or module creating the metric.

| Component | Example | Role |
| --- | --- | --- |
| Resource | `service.name=order-service` | Identifies the emitting service |
| Resource | `deployment.environment.name=production` | Identifies the environment |
| Instrumentation Scope | `com.example.orders` | Identifies the metric-producing module |
| Scope version | `2.1.0` | Instrumentation library version |
| Schema URL | URI of applied schema | Indicates associated schema version/semantics |

Changing `service.name` can split series and affect service-scoped dashboards. Changing the Instrumentation Scope version does not necessarily mean the metric schema changed, though you should check whether names, attributes, or semantics changed.

Do not use `service.version` as a substitute for schema version. Application version identifies the build; schema version identifies the telemetry contract.

## 11. Schema URL Identifies the Schema Without Migrating Data Automatically

OpenTelemetry can attach a schema URL to Resource or Instrumentation Scope when supported by the SDK/API. This URL indicates which schema governs the interpretation of those attributes or telemetry.

Schema URLs are useful when:

- Migrating from older semantic conventions to newer ones.
- Identifying Resource attributes by schema version.
- Determining which conventions governed scope metadata generation.
- Allowing downstream components to identify the schema of incoming data.

A schema URL does not automatically rewrite metric names, units, or attributes in the backend. Actual conversion requires components and schema mappings that implement translation; otherwise, the schema URL is purely identifying metadata.

When changing a schema URL, confirm that merged or transformed Resources/Scopes share compatible semantics. Never attach a new URL to old data that still conforms to the old schema.

## 12. Semantic Conventions Provide the Foundation for Shared Schemas

Semantic conventions standardize names and meanings of attributes, spans, metrics, and events across technologies such as HTTP, databases, RPC, and messaging.

When upgrading conventions:

1. Read the migration notes of the relevant semantic convention.
2. List old keys and new keys.
3. Identify which keys changed name, meaning, or type.
4. Verify the Java Agent/SDK instrumentation version.
5. Inspect Collector transforms and backend mappings.
6. Update queries, dashboards, and alerts.
7. Run a canary deployment before upgrading everything.

Do not assume every old key maps one-to-one to a new key. A single old key may split into multiple keys or carry a different semantic scope.

## 13. Classifying Compatibility Changes

A governance policy should classify changes before merging:

| Change type | Example | Severity |
| --- | --- | --- |
| Add new metric | Add a metric measuring queue depth | Usually additive |
| Add optional attribute | Add a low-cardinality result category | Additive, but review cardinality |
| Update description | Clarify meaning without altering semantics | Usually compatible |
| Rename metric | Rename a metric currently in use | Breaking for consumers |
| Change unit/scale | `ms` to `s` | Breaking |
| Change metric type | Counter to Gauge | Breaking |
| Change attribute key/type/meaning | String status to integer code | Breaking for queries |
| Change histogram boundaries | Add or change buckets | Requires migration and testing |
| Change temporality | Cumulative to delta | Breaking for consumers |
| Change Resource identity | `service.name` changes | Can split series and ownership |
| Narrow/change attribute values | Route or status normalization | May alter grouping/cardinality |

"Additive" does not mean risk-free. Adding a dynamic attribute such as user ID can trigger a cardinality explosion even while existing queries continue running.

## 14. Naming and Unit Rules for New Metrics

When designing a new metric:

- Choose a stable, clear name following organizational conventions.
- Use the `unit` field instead of embedding units in the name.
- Use appropriate UCUM units.
- Write a description precisely stating the quantity and scope.
- Select an instrument type matching the semantics.
- Keep attributes bounded to controlled value sets.
- Never use request ID, trace ID, or user ID as metric dimensions.
- Determine the aggregation and temporality required by the backend.
- Record the metric owner and consumers.

Metric names should not contain dynamic values, specific tenants, deployment versions, or pod names. Those belong in Resource or appropriate attributes.

## 15. Versioning Telemetry Schemas

Organizations should maintain a central place to manage contracts—such as a schema repository, metrics catalog, or module-colocated manifests. Each contract needs an owner and a lifecycle status.

Recommended statuses:

- Draft: under design.
- Active: producer emits and consumers are permitted to rely on it.
- Deprecated: discouraged for new consumers; has a scheduled retirement date.
- Retired: producer has stopped emitting and legacy consumers have migrated.

Schema versions should increment on changes per internal policy. You do not have to embed version numbers in every metric name; versions can be tracked in a schema registry, manifest, or appropriate schema URL. What matters is that producers and consumers can identify the active contract.

## 16. Building an Inventory Before Changing Metrics

Before renaming or changing units, find every place the metric is consumed:

- Dashboards and panels.
- Alert rules and recording rules.
- SLO calculations.
- Operational reports and business metrics.
- Queries inside runbooks.
- Other services reading the metrics API.
- ETL or data warehouse pipelines.
- Exporters, Collector transforms, and relabel rules.

Record owners, usage levels, and migration deadlines. If you do not know who uses a metric, you cannot confirm the change is safe.

Do not search only application repositories for metric names. Queries may live in Grafana, Prometheus rule files, Terraform, Helm values, or dedicated dashboard management systems.

## 17. Migration Process for Renames or Unit Changes

A safe migration typically follows these stages:

1. **Inventory:** locate producers and all consumers of the old schema.
2. **Contract:** define the new metric, unit, type, attributes, and semantics.
3. **Review:** get approval from application owners, platform/observability, and dashboard owners.
4. **Implement:** emit the new metric; if needed, continue emitting the old metric during the transition period.
5. **Validate:** compare old/new data under identical workloads and verify unit conversions.
6. **Migrate consumers:** update dashboards, alerts, recording rules, and runbooks.
7. **Observe:** run in parallel for a long enough window to validate data and alerting.
8. **Deprecate:** mark the old metric deprecated and announce the retirement date.
9. **Retire:** stop emitting the old metric once consumers have migrated and the retention window has passed.

Do not skip inventory or validation simply because the new metric has started appearing in the backend.

## 18. Dual-Publish Does Not Mean Summing Both Metrics

During a transition period, the producer may emit both old and new metrics under separate names. This enables side-by-side comparison, but risks double counting if queries sum both.

Example:

~~~java
oldDuration.record(durationMillis);
newDuration.record(durationMillis / 1000.0);
~~~

These two histograms represent the exact same event in two different schemas. Never sum counts or sums from both into a single dashboard panel. Use separate comparison panels, or write queries selecting only one metric at a time.

If the backend supports recording rules normalizing to one unified name/unit, ensure the rule reads from only one source per phase and never double-counts data.

## 19. Unit Conversions Must Be Tested with Known Values

Example converting milliseconds to seconds:

~~~java
double durationSeconds = durationMillis / 1000.0;
newDuration.record(durationSeconds);
~~~

Tests should verify easily recognizable inputs:

| Old input | Expected new output |
| ---: | ---: |
| `1 ms` | `0.001 s` |
| `250 ms` | `0.25 s` |
| `1000 ms` | `1 s` |
| `2500 ms` | `2.5 s` |

Check not just single samples, but also histogram distribution, count, sum, and bucket assignments. Integer division truncates decimals; use numeric types with sufficient precision.

Never convert units by changing metadata alone. If the recorded value stays `250` while the unit changes from `ms` to `s`, the data is wrong by 1000x.

## 20. Validating Schemas with `InMemoryMetricReader`

Java SDK testing lets you collect `MetricData` in memory to assert names, types, units, descriptions, attributes, and aggregations before export.

Skeleton example:

~~~java
InMemoryMetricReader reader = InMemoryMetricReader.create();

SdkMeterProvider provider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();

Meter meter = provider.get("com.example.orders", "2.0.0");

DoubleHistogram duration = meter.histogramBuilder(
        "app.order.processing.duration")
    .setDescription("Time spent processing an order")
    .setUnit("s")
    .build();

duration.record(0.25);

Collection<MetricData> data = reader.collectAllMetrics();
~~~

Tests should assert the new metric has the expected name, unit, type, and point values. Close the provider after the test. Align SDK/testing artifacts via the BOM; exact APIs depend on the Java SDK version.

## 21. Contract Tests for Attributes and Temporality

Beyond name/unit, verify:

- Data points carry the expected attribute keys and value types.
- No dimension changed semantics.
- Resource service identity is accurate.
- Instrumentation Scope matches the expected module/version.
- Histogram boundaries are accurate.
- Sum/Histogram temporality matches the exporter/reader.
- Cardinality does not grow unexpectedly.
- Schema URL matches if the contract relies on schema URLs.

A contract test should fail whenever a change accidentally modifies a unit, metric type, or attribute key without updating the contract. Tests should not merely check that a metric exists.

## 22. Checking Dashboards and Alerts Before Retiring the Old Schema

A metric can be emitted accurately while dashboards remain wrong if queries still use old names or assume old units.

Check:

- Have panel queries switched to the new metric?
- Do display units match the metric unit?
- Have alert thresholds been converted?
- Do any recording rules still read the old metric?
- Has SLO calculation semantics changed?
- Do any dashboards accidentally sum both old and new metrics?
- Do runbooks and annotations reflect the new name/unit?

For example, a 500 ms threshold equals 0.5 s. If a metric moves from `ms` to `s` while the alert threshold remains `500`, the alert becomes meaningless.

## 23. Monitoring Migration and Deciding When to Retire the Old Metric

During dual-publish, track:

- Percentage of producers emitting the new metric.
- Number of services/instances still emitting the old metric.
- Dashboards/alerts still querying the old metric.
- Discrepancies in count/sum after unit conversion.
- Missing data and cardinality post-migration.
- Backend ingestion errors.
- Whether owners have confirmed migration completion.

Retire the old metric only once producer coverage and consumer migration meet agreed criteria. The deprecation window should be long enough to span team deployment cycles, dashboard reviews, retention, and release processes.

## 24. Common Failures

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Dashboard drops 1000x | Unit changed from `ms` to `s` without updating queries/thresholds | Update units and thresholds together |
| New metric appears as a separate series | Metric name or Resource identity changed | Update consumers and migration plan |
| Backend shows same name with inconsistent units | Producer versions emit different scales | Split into a new schema/metric; never mix scales |
| Alert stops firing | Query still uses old name or old threshold | Inspect alert rules and recording rules |
| Histogram percentiles shift abnormally | Bucket boundaries or unit changed | Check bucket schema and conversions |
| Query no longer matches attributes | Key/type/value semantics changed | Update queries and contract tests |
| Cardinality spikes after migration | Added an attribute with many dynamic values | Bound dimensions and normalize routes |
| Old and new metrics double-counted | Dual-publish active while query sums both | Select only one source per calculation |
| Schema URL changed but data did not | Expected URL to auto-transform telemetry | Add supported mapping/transform or fix producer |
| Instrumentation Scope change mistaken for schema change | Confusing scope version with metric contract | Verify metric schema independently |

## 25. Governance Checklist for Telemetry Schema Changes

- [ ] Metric has an owner and a documented contract.
- [ ] Name, description, unit, type, and semantics are clearly specified.
- [ ] UCUM units are used and actual scale is verified.
- [ ] Attributes, data types, and expected cardinality are declared.
- [ ] Associated Resource, Instrumentation Scope, aggregation, and temporality are recorded.
- [ ] Change is classified as additive or breaking.
- [ ] Unit or meaning is never changed under the same metric identity without migration.
- [ ] Histogram boundaries and temporality are verified.
- [ ] Schema URL is used appropriately; not treated as an auto-conversion tool.
- [ ] All dashboards, alerts, SLOs, runbooks, and consumers are inventoried.
- [ ] New contract is published and reviewed by relevant owners.
- [ ] Time-bounded dual-publish used if needed, avoiding double counting.
- [ ] Unit conversions are tested with known values.
- [ ] Contract tests cover name/type/unit/attributes/Resource/Scope.
- [ ] Dashboard queries, thresholds, and display units are verified.
- [ ] Coverage and discrepancies are monitored during migration.
- [ ] Old metric marked deprecated with an announced retirement date.
- [ ] Old metric stopped only after consumers have migrated.

Telemetry schemas form the contract between producers and every system consuming the data. Changing names, units, types, attributes, boundaries, or temporality can alter how backends interpret data and how dashboards/alerts behave. By managing owned contracts, classifying breaking changes, testing `MetricData`, and migrating in phases, teams can upgrade instrumentation without losing comparability or silently corrupting operational metrics.

## References

- [OpenTelemetry Metrics API](https://opentelemetry.io/docs/specs/otel/metrics/api/)
- [OpenTelemetry Metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)
- [OpenTelemetry semantic conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry schema URL and schema concepts](https://opentelemetry.io/docs/specs/otel/schemas/)
