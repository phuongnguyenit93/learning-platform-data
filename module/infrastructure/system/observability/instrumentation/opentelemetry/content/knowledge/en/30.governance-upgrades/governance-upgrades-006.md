# Upgrading Semantic Conventions Without Breaking Existing Queries

OpenTelemetry semantic conventions define the names, data types, and meanings of attributes, metrics, and related telemetry fields. When conventions change, a single upgrade of the Java agent, instrumentation library, or SDK can change attribute names, metric names, units, or data representations. Traces may still export cleanly while dashboards no longer find `http.method`, alerts query stale metric names, or log correlation loses a Resource attribute the system relies on.

Upgrading semantic conventions is therefore a data contract change. You need to inventory telemetry producers and consumers, choose a compatible transition strategy, test queries before rollout, and preserve rollback capability. The SDK version, instrumentation version, and semantic schema version are related, but they are not the same concept.

## 1. Semantic Conventions Are the Observability Data Contract

Semantic conventions standardize how an operation is described so diverse libraries, frameworks, and backends agree on the same meaning. They cover:

- Attribute names and types, such as `http.request.method`, `server.address`, and `db.system.name`.
- Metric names, units, instrument types, and aggregation expectations.
- Resource attributes identifying services, processes, hosts, containers, and deployments.
- Span names, span kinds, and operation-specific attributes.
- Log attributes and exception fields.

If every service invents different names for the same concept, queries have to know every naming variant. Semantic conventions standardize schemas so dashboards and alerts can be shared. When a convention updates, however, consumers must adapt to the new schema.

For example, an HTTP server span uses attributes describing the method, route, and response status. If attribute names change, traces still exist, yet old queries stop matching. For metrics, changing metric names or units can cause queries to miscalculate or return empty results.

## 2. Distinguishing Version Types

When investigating telemetry changes, record at least three version types:

| Version type | Description | What it does not represent |
|---|---|---|
| OpenTelemetry API/SDK version | Version of the API, SDK, and runtime components | Does not automatically determine all semantic conventions emitted by instrumentation |
| Instrumentation version | Version of the Java agent, starter, or instrumentation library | Not synonymous with schema version |
| Semantic schema version | Schema version describing conventions and schema conversions | Not the application or backend version |

For instance, upgrading the Java agent can change both instrumentation and conventions at once. Upgrading the SDK while holding instrumentation steady may leave attribute names unchanged. A library may emit data under Development/Alpha/Beta or Stable conventions depending on its version and opt-in configuration.

Never deduce the schema version solely from `service.version`. Record the exact artifacts/versions of the agent, starter, SDK, Collector, and backend in release records so you can cross-reference them when queries change.

## 3. Maturity of Semantic Conventions

Semantic conventions progress through maturity stages—typically Development, Alpha, Beta, Stable, and Deprecated. Early-stage conventions may change names, types, or semantics in later releases; Stable conventions carry stronger compatibility guarantees per project policy.

When planning an upgrade:

- Prefer stable conventions for critical dashboards and alerts.
- Document where Development/Alpha/Beta conventions are still in use.
- Do not mix two semantics merely because their names look similar.
- Read migration notes for the exact instrumentation release.
- Check opt-in modes if instrumentation provides choices between old/new conventions or dual-emit modes.

Some instrumentation supports opt-in configuration for semantic conventions, such as the `OTEL_SEMCONV_STABILITY_OPT_IN` environment variable. Supported values and behavior depend on the specific instrumentation and version; never assume every Java module supports the exact same set of values. Consult the documentation for your exact Java agent/starter before deploying.

If a dual-emit mode for old and new conventions is available (often indicated by a suffix like `/dup` in certain instrumentations), it helps during migration but can increase attribute counts or create extra metric families. Verify the exact emitted data and how your backend handles it before enabling broadly.

## 4. Schema URL and Its Role

OpenTelemetry can attach `schema_url` to a Resource or Instrumentation Scope to indicate which schema the data follows. A schema URL typically points to a published schema version, helping downstream systems determine which schema generated the data.

Schema URLs are useful for:

- Identifying the schema version attached to a Resource or scope.
- Analyzing data arriving from different instrumentation releases.
- Assisting tools capable of applying schema transformations.
- Investigating why the same service emits attributes in two formats.

A schema URL does not automatically fix dashboards or rename attributes inside the backend. If the backend/Collector lacks schema translation support, recording a schema URL provides metadata only; consumers must still handle old and new schemas. Do not treat a schema URL as sole proof that every attribute in a record has been migrated.

## 5. Changes That Commonly Affect Queries

Semantic convention migrations can impact multiple layers:

| Change | Illustrative example | Possible impact |
|---|---|---|
| Attribute rename | `http.method` → `http.request.method` | Old trace queries fail to find spans by method |
| Attribute split | A legacy URL field represented as separate URL attributes | Queries must select the new fields |
| Attribute type change | Numeric values normalized into another type or enum | Old filters/comparisons become invalid |
| Metric rename | Old duration metric to new request duration metric | Dashboards/alerts querying the old metric return empty |
| Unit change | Milliseconds to seconds | Thresholds and math must convert units |
| Resource attribute change | Resource field names standardized | Group-by service/environment may lose data |
| Span name/semantics change | Operation name or span kind changes | Span-name queries or service maps may shift |
| Cardinality change | New attribute has more distinct values | Backend series count and costs increase |

The names in this table illustrate categories of changes, not a migration list valid for every release. Always consult the migration guide for your actual convention and instrumentation version.

## 6. HTTP Conventions Example: Field Names and Semantics

An HTTP migration may shift older attributes to newly standardized names. Illustrative examples:

| Legacy convention you might see | Newer convention you might use | Meaning to preserve |
|---|---|---|
| `http.method` | `http.request.method` | HTTP request method |
| `http.status_code` | `http.response.status_code` | HTTP response status code |
| `http.url` | `url.full` | Full URL per corresponding convention |
| `net.peer.name` | `server.address` or `client.address` depending on role | Server/client endpoint |
| `net.peer.port` | `server.port` or `client.port` depending on role | Endpoint port |

Do not perform mechanical find-and-replace by name. For instance, `net.peer.name` can describe different endpoints depending on span kind and connection role. Before converting to `server.address` or `client.address`, identify whether the span is client or server and check the official mapping.

HTTP metrics can also change names and units. A common migration example is `http.server.duration` (unit `ms`) moving to `http.server.request.duration` (unit `s`); on the client side, `http.client.duration` moving to `http.client.request.duration` with a corresponding unit change. Metric names exported through Prometheus exporters may be normalized into another form, so cross-check both the OTLP metric name and the actual name stored in the backend. When changing from milliseconds to seconds, values and histogram bucket boundaries must be interpreted in the new unit; old queries/thresholds cannot stay the same merely by swapping the metric name. Verify temporality and aggregation if the backend ingests OTLP metrics.

## 7. Inventory Before Upgrading

Do not start by swapping out the Java agent everywhere. First inventory your current schema and the consumers relying on it.

### Telemetry Source Inventory

- Java agent, Spring Boot starter, and instrumentation libraries in use.
- Micrometer registries/bridges and Prometheus scrape jobs.
- Self-configured SDKs/providers and custom spans/metrics/logs.
- Collector receivers, processors, connectors, and exporters.
- Backends/tenants/indexes and how Resource/Instrumentation Scope are stored.

### Schema Inventory

- Attribute names, types, allowed values, and locations (span, event, log, resource).
- Metric names, units, types, temporality, aggregations, and attributes.
- Span names/kinds and Resource attributes.
- Schema URLs and instrumentation scope versions, if present.
- Whether custom application attributes collide in name or semantics with new conventions.

### Query Dependency Inventory

- Dashboard variables and filters.
- Alert rules, SLO calculations, and recording rules.
- Trace search templates and saved queries.
- Log parsing, routing, and correlation rules.
- Service maps, derived metrics, and telemetry-reading automations.
- Runbooks and incident response documentation.

Record query owners, criticality, and verification steps. A dashboard without an owner is still a consumer; assign someone responsible before rollout.

## 8. Creating a Compatibility Matrix

Every change should have a mapping row from the old convention to the new convention:

| Signal | Old field | New field | Semantics/unit change | Consumers to update | Compatibility approach |
|---|---|---|---|---|---|
| Traces | `http.method` | `http.request.method` | Same meaning once mapping verified | Trace filters | Queries read both during transition |
| Traces | `http.status_code` | `http.response.status_code` | Same response status | Error dashboards | Normalize at ingest or update queries |
| Metrics | Legacy duration metric | New request duration metric | May change unit `ms` → `s` | Latency dashboards/SLOs | Separate queries or controlled unit conversion |
| Resource | Legacy Resource field | New Resource field | Confirm semantics | Service inventory | Dual-read/normalization |

Do not mark "same meaning" based on name alone. If semantics change, document exactly how the new query logic must change. The mapping matrix serves as the verification checklist for instrumentation, Collector transforms, and dashboard migrations.

## 9. Compatibility Strategies: Dual-Read, Dual-Emit, or Normalize

There are three common approaches. Choose one primary strategy per convention rather than enabling all of them at once.

| Strategy | Approach | Pros | Risks |
|---|---|---|---|
| Dual-read | Queries accept both old and new names | Minimal ingest changes; easy gradual query rollout | Complex queries; old/new metrics may need unit conversion |
| Dual-emit | Instrumentation emits both old and new conventions during transition if supported | Gives consumers time to migrate | Increases payload, cardinality, metric volume, and risk of double counting |
| Normalize at ingest | Collector/backend converts old schema to canonical schema | Downstream queries use a single schema | Transform must be exact; data loss if mapping is wrong; requires version-aware routing |

### Dual-Read

For span attributes with equivalent semantics, queries can use a fallback: read the new field if present, otherwise read the old field. For metrics, handle metric names and units separately. Never sum two metric families representing the same measurement, or you will double-count.

### Dual-Emit

Enable only when instrumentation supports it and you understand the exact output. If a metric is emitted as both old and new families, dashboards must never sum both families in the same chart/SLO. Monitor added volume and cardinality throughout the dual-emit window.

### Normalize at Ingest

Collector transforms or backend ingest pipelines can normalize old fields into canonical new fields. Avoid overwriting the new field if it already exists; if both exist with different values, emit diagnostic metrics/logs to detect the conflict instead of silently picking one value.

## 10. Example Attribute Normalization in the Collector

For span attributes with equivalent semantics and verified mappings, the transform processor can copy the old value to the new field and delete the old field. Illustrative OTTL example:

```yaml
processors:
  transform/semconv:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["http.request.method"], attributes["http.method"]) where attributes["http.method"] != nil and attributes["http.request.method"] == nil
          - delete_key(attributes, "http.method") where attributes["http.request.method"] != nil

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [transform/semconv, batch]
      exporters: [otlp]
```

This is an example for one specific attribute mapping. Confirm OTTL syntax and transform support for your deployed Collector version. Do not apply this pattern to every `net.peer.*` or URL field without distinguishing client/server roles. If both old and new fields exist with differing values, handle conflicts explicitly; the example above preserves an existing new field without overwriting it.

Do not use this copy/delete technique to change metric duration units. Converting milliseconds to seconds requires scaling values and histogram boundaries according to exact semantics, not merely renaming the metric. Metric migrations should be handled by appropriate instrumentation/versions or separately tested pipeline transforms.

## 11. Keeping Dashboards and Alerts Compatible

Dashboards and alerts are usually the most vulnerable consumers because they contain queries hardcoded to field/metric names.

Before rollout:

1. Export or snapshot current queries.
2. Record metric names, labels/attributes, units, and aggregations in use.
3. Author new queries matching the new convention.
4. Run old and new queries over matching time windows with corresponding data.
5. Compare series counts, request rates, error rates, and latency distributions.
6. For histograms, confirm bucket boundaries and units before comparing percentiles.
7. Update alert thresholds and SLO windows if units or aggregations changed.
8. Retain old queries throughout the rollback window.

A query returning non-empty results does not prove correctness. For example, if the old metric measured milliseconds and the new metric measures seconds, the two values must be converted to the same unit before comparing (divide milliseconds by 1,000 to obtain seconds). For histograms, do not change numbers only in the final query: confirm bucket boundaries, sums, and counts are represented consistently before computing percentiles or SLOs. Verify units and distributions before swapping dashboards.

## 12. Avoiding Double Counting During Dual-Emit

If instrumentation emits both old and new conventions, two metric families may represent the same requests. Designate one family as the source of truth for any given dashboard or SLO at a time.

Example rules:

- Legacy dashboards continue reading the old metric while new dashboards read the new metric.
- Never sum both families into a single total request count.
- Never merge old and new histograms if their units/bucket layouts differ.
- Tag rollout cohorts/versions to compare within the same service group.
- Set an end date for dual-emit and assign an owner to disable the old convention.

For traces, having both old and new attribute sets on the same span does not necessarily create duplicate spans, though it increases record size and can create query ambiguity. For logs, two equivalent keys can conflict when parsers or backends select different fields. Check all three signals.

## 13. Upgrading Java Instrumentation by Cohort

Upgrading by cohort catches issues before the entire fleet changes schemas:

1. Pick a canary service with representative traffic and a small blast radius.
2. Pin Java agent/starter/SDK versions; document semantic opt-in properties.
3. Upgrade instrumentation in a test environment and verify attribute/metric output.
4. Run query contract tests and dashboard comparisons.
5. Roll out to the canary and monitor telemetry volume, cardinality, and query health.
6. Expand to a cohort of similar services.
7. Upgrade remaining services in dependency order.
8. Disable compatibility mode/old conventions once consumers have migrated.

Do not upgrade the agent, SDK, Collector, and backend simultaneously unless necessary. When many layers change at once, pinpointing which layer caused schema drift is very difficult. Whenever possible, break changes into small releases that can roll back independently.

## 14. Managing Schemas When Services Upgrade at Different Times

In a distributed system, services often run multiple instrumentation versions concurrently. The backend can therefore receive both old and new schemas within the same trace or under the same service name.

To keep queries stable:

- Attach `service.version`, deployment environment, and instrumentation scope version.
- Maintain consistent Resource identity across replicas of the same service.
- Record schema URLs when supported by the SDK/instrumentation and inspect actual values.
- Keep queries backward-compatible during fleet migration.
- Avoid normalizing fields based solely on `service.name` if one service runs multiple instrumentation versions; use scope/schema metadata or a reliable rollout label.
- Track record ratios by schema cohort to see how many producers remain on the old convention.

Do not assume every span in a trace was generated by the same version. A request can traverse an upgraded service A and an un-upgraded service B; queries must handle both schemas.

## 15. Semantic Conventions for Logs and Resource

Upgrades affect more than HTTP spans and metrics. Logs and Resource attributes may also be standardized under new conventions.

Check:

- Resource keys such as `service.name`, `service.version`, `service.instance.id`, and deployment environment.
- Exception fields and exception event attributes.
- Log severity, body, and structured attributes.
- Instrumentation Scope name/version to identify which library created the record.
- Mappings between MDC fields, log attributes, and Resource attributes.

Never move request-specific fields onto the Resource just to preserve an old query. Resource describes the source; log/span attributes describe the event or operation. If a convention renames a Resource field, migrate group-by dashboards and service inventories together.

## 16. Query Contract Tests

Instead of merely testing that telemetry exports, create contract tests for schemas and critical queries.

A test suite can verify:

- Spans contain required attributes per the new convention.
- Attribute types and allowed values are accurate.
- Metric names, units, instrument types, and aggregations are accurate.
- Resource carries the expected `service.name` and environment.
- Schema URL/Instrumentation Scope version are recorded if supported at runtime.
- Log severity/body/trace correlation did not change unexpectedly.
- Dashboard/alert queries produce equivalent results during the migration window.
- No double counting occurs when both old and new schemas appear.

Example testing span data with an in-memory exporter:

```java
SpanData span = spanExporter.getFinishedSpanItems().get(0);

assertThat(span.getAttributes().get(AttributeKey.stringKey("http.request.method")))
        .isEqualTo("GET");
assertThat(span.getAttributes().get(AttributeKey.longKey("http.response.status_code")))
        .isEqualTo(200L);
```

This snippet illustrates a contract test for a target schema. Actual attributes and data types must match your semantic convention and instrumentation version; do not manually add standard attributes if instrumentation already emits them. If exporter/test APIs change across SDK versions, align test dependencies with the runtime.

## 17. Rollout and Rollback Workflow

A safe migration defines clear gates to proceed or revert:

| Stage | Proceed criteria | Rollback triggers |
|---|---|---|
| Lab/test | Attribute/metric schema accurate; tests pass | Missing fields, wrong units, or instrumentation errors |
| Canary | Both new and old queries work; volume/cardinality within budget | Missing alert data, duplicates, or broken queries |
| Partial rollout | Cohorts remain distinguishable; dashboards compatible | Error rate or telemetry cost breaches threshold |
| Fleet rollout | Query contracts pass fleet-wide | Critical service incompatible or backend overloaded |
| Remove legacy | No producers/consumers remain on old schema | Traffic/queries still depend on old convention |

Rollback is not merely downgrading the Java agent version. You may also need to revert queries/dashboards, Collector transforms, and opt-in properties. Retain old artifacts, configurations, and query snapshots throughout the rollback window. If the backend already ingested data under the new schema, rolling back the producer does not delete that new data; queries must still read both schemas during the transition.

## 18. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Upgrading Java agent without checking conventions | Attribute/metric renames leave dashboards blank | Read migration notes and run schema tests before rollout |
| Treating SDK version as schema version | Cannot tell which producers emit old vs. new schemas | Record SDK, instrumentation, and schema metadata separately |
| Renaming only attribute names in queries | Misses changes in types, units, or semantics | Review the entire contract, not just names |
| Summing old and new metrics during dual-emit | Double-counts requests/latency | Designate one family as authoritative per query |
| Changing milliseconds to seconds while keeping thresholds | Alerts/SLOs are off by a factor of a thousand | Convert units and recalibrate thresholds |
| Transforming all `net.peer.*` identically | Client/server endpoints mapped incorrectly | Map by span role per convention migration guide |
| Normalizing in Collector without version awareness | Overwrites new fields or mishandles new records | Guard against existing new fields and identify schema cohorts |
| Upgrading the entire fleet at once | Large blast radius, hard to rollback | Canary and roll out by cohort |
| Deleting old queries too early | Cannot investigate un-migrated services | Wait until old producers and consumers reach end of life |
| Testing only traces while ignoring logs/metrics | Dashboards or alerts still break | Test all three signals and Resource |

## Upgrade Checklist

- [ ] Record Java agent, starter, SDK, Collector, and schema versions.
- [ ] Inventory semantic attributes, metric names, units, types, and Resource fields.
- [ ] Inventory dashboards, alerts, SLOs, saved queries, and runbooks.
- [ ] Build an old → new compatibility matrix, including semantics and units.
- [ ] Verify Development/Alpha/Beta/Stable/Deprecated maturity and version-specific opt-in options.
- [ ] Inspect schema URL and instrumentation scope metadata where applicable.
- [ ] Choose dual-read, dual-emit, or normalization per migration.
- [ ] Never sum old and new metric families sharing semantics.
- [ ] Write schema/query contract tests for traces, metrics, logs, and Resource.
- [ ] Canary roll out by cohort and monitor volume/cardinality/query health.
- [ ] Prepare rollback for instrumentation, Collector transforms, and dashboards.
- [ ] Remove compatibility logic only after legacy producers and consumers are gone.

A semantic convention upgrade is a contract change between telemetry producers and consumers such as dashboards, alerts, SLOs, and automations. Pin down exact instrumentation/schema versions, build an old-to-new mapping covering both semantics and units, and transition via dual-read, dual-emit, or appropriate normalization. Testing queries against before/after data and rolling out by cohort lets Java/Spring Boot services upgrade conventions while keeping active queries functional throughout migration.
