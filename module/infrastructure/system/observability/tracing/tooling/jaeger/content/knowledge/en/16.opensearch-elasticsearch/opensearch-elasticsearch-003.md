# Field Mappings, Templates, and Attribute Type Conflicts

Jaeger v2 can store traces in Elasticsearch or OpenSearch. Both systems are search databases with schema mappings: each field is assigned a data type such as `keyword`, `text`, `long`, `double`, `boolean`, `date`, `object`, or `nested`. Mappings determine how data is stored, indexed, filtered, sorted, and aggregated. If the same field receives incompatible data types, write operations can fail or queries across multiple indices can yield inconsistent results.

Jaeger creates indices for spans and related metadata, and relies on corresponding mappings/templates to query traces. OpenTelemetry attributes can carry string, boolean, integer, floating-point, bytes, array, or map types. Therefore, it is important to understand how Jaeger represents tags, how Elasticsearch/OpenSearch infers types when dynamic mapping is active, and how index templates are applied when new indices are created.

## 1. What Is Mapping and How Does It Affect Jaeger?

A mapping is the schema definition of an index. It tells Elasticsearch/OpenSearch which fields are strings for exact matching, which are numbers for comparisons, which are timestamps, and which are nested structures.

| Mapping type | Common purpose | Examples |
|---|---|---|
| `keyword` | Strings for exact filtering, grouping, or aggregations | `serviceName`, `operationName`, `traceID` |
| `text` | Text tokenized for full-text search | Long descriptions or log contents |
| `long` / `integer` | Integers | Epoch timestamps, status codes, counts |
| `double` / `float` | Floating-point numbers | Measured values or durations converted to numeric units |
| `boolean` | True/false values | Feature flags or boolean attributes |
| `date` | Points in time | Timestamps stored in declared date/epoch format |
| `object` | Nested JSON objects | Object-shaped resources or metadata |
| `nested` | Arrays of objects preserving per-element field relationships | Lists of tags or events having key/type/value |

Mappings directly affect search. For example, service names requiring exact filtering suit `keyword`; if mapped only as `text`, queries may be tokenized and behave unexpectedly. Timestamps need consistent mappings for time-range queries; durations need numeric types for threshold filtering or aggregations. A misconfigured mapping can result in traces being written yet impossible to search or analyze properly.

## 2. Core Fields in a Jaeger Span Document

Exact schemas depend on the Jaeger release and storage plugin, but Jaeger Elasticsearch/OpenSearch span documents typically contain core fields similar to the following:

| Field | Role | Typical mapping type |
|---|---|---|
| `traceID` | Trace identifier | `keyword` |
| `spanID` | Span identifier | `keyword` |
| `operationName` | Span operation name | `keyword` |
| `startTime` | Start time in epoch microseconds | `long` |
| `startTimeMillis` | Start time in epoch milliseconds for time queries | `date` with appropriate format |
| `duration` | Span duration, typically in microseconds | `long` |
| `process.serviceName` | Name of the service producing the span | `keyword` |
| `references` | Relationships to other spans/traces | Typically `nested` or plugin-defined structure |
| `tags` | Attributes attached to the span | `nested` in the traditional Jaeger schema |
| `logs` | Events/logs attached to the span | Nested structure, typically using `nested` for fields |

This table describes fields commonly found in Jaeger schemas, not a guarantee that every release or backend plugin uses the exact same names and types. Before writing custom templates, retrieve the actual mapping from a Jaeger-created index and compare it against the sample mapping of the exact version. Do not replace core mappings with a custom-designed schema and expect Jaeger Query to remain compatible.

Example of reading current mappings:

```http
GET /jaeger-span-*/_mapping
```

If index names were changed via `index_prefix`, replace `jaeger-span-*` with the actual pattern. In a cluster containing multiple older/newer indices, reading mappings across a wildcard helps detect fields with differing types across indices.

## 3. Why Jaeger Tags Need Explicit Data Types

OpenTelemetry attributes can be strings, booleans, integers, or doubles. If all values were coerced into a single string, numeric and boolean queries would be hard to evaluate accurately. The traditional Jaeger schema represents tags as a structure with `key`, `type`, and typed value fields corresponding to the data type.

Illustrative mapping snippet for `nested` tags:

```json
{
  "tags": {
    "type": "nested",
    "properties": {
      "key": { "type": "keyword" },
      "type": { "type": "keyword" },
      "value": { "type": "keyword", "ignore_above": 256 },
      "value_bool": { "type": "boolean" },
      "value_long": { "type": "long" },
      "value_double": { "type": "double" },
      "value_binary": { "type": "binary" }
    }
  }
}
```

This is an example explaining how values are separated by type, not a replacement for the official mapping template of the running Jaeger release. When `tags` is `nested`, search conditions can bind `key` and `value` within the same tag element. Changing `nested` to `object` can cause queries over tag arrays to cross-match a key from one element with a value from another element.

Example of a span with two tags:

```json
{
  "tags": [
    { "key": "http.status_code", "type": "int64", "value_long": 503 },
    { "key": "http.route", "type": "string", "value": "/orders/{id}" }
  ]
}
```

The status code tag is an integer; the route is a string. The typed-value structure allows storing both data types without requiring a single `value` field to change types across documents. Actual representation may differ by Jaeger version and storage implementation; always prioritize the mapping bundled with Jaeger.

## 4. Dynamic Mapping and Attribute Type Conflicts

When an index receives an unmapped field, Elasticsearch/OpenSearch can infer its type from the first value seen. This mechanism is called dynamic mapping. It is convenient for flexible data but dangerous if the same field is sent with multiple types.

For example, the first document sends:

```json
{ "http.status_code": 503 }
```

The engine may create a `long` mapping. A later document sends:

```json
{ "http.status_code": "503" }
```

Because the field is already defined as numeric, the string may fail to parse, causing a `mapper_parsing_exception`. If the first value was a string, the mapping could become `keyword`, and subsequent numeric documents would no longer be treated as true numeric fields.

Common conflict scenarios:

| First value | Subsequent value | Risk |
|---|---|---|
| `42` | `"42"` | `long` and `keyword` are incompatible |
| `true` | `"true"` | `boolean` and `keyword` |
| `2026-12-08T10:00:00Z` | `"unknown"` | `date` cannot parse arbitrary strings |
| `{ "region": "ap-southeast-1" }` | `"ap-southeast-1"` | `object` vs scalar string |
| Array of objects | Single object or scalar | Object/nested structure no longer uniform |
| `nested` | `object` | Mapping cannot be changed directly between the two types |

A mapping created from the first document affects every subsequent document in that index. Ingestion order can therefore cause errors to appear only after a new service or application version starts emitting data.

## 5. Conflicts Caused by Reusing Attribute Names with Different Meanings

A root cause is multiple development teams reusing the same attribute name without aligning on type and semantics. For example:

- Service A sends `tenant.id` as integer `123`.
- Service B sends `tenant.id` as string `"acme-123"`.
- Service C sends `tenant.id` as an object containing `id` and `region`.

Identical names with differing meanings and types prevent schema stability. Organization-wide attribute conventions are needed:

1. Define field names, semantics, data types, and units.
2. Use the same type across all services and programming languages.
3. If meanings differ, use distinct names instead of reusing one key.
4. Normalize data at instrumentation or the Collector before export if necessary.
5. Set explicit mappings for important fields before the first index is created.

Example conventions:

| Attribute | Standard type | Valid example |
|---|---|---|
| `tenant.id` | `string` | `"acme-123"` |
| `http.response.status_code` | integer | `503` |
| `deployment.environment.name` | `string` | `"production"` |
| `retry.count` | integer | `2` |
| `feature.enabled` | boolean | `true` |
| `queue.wait_ms` | number | `17.5` |

Do not emit numbers as strings simply because a legacy service does so. Fix the emitter or normalize intentionally, because numeric queries, range filters, and aggregations require real numeric types.

## 6. Index Templates Control Mappings Before Index Creation

An index template is a configuration blueprint applied when Elasticsearch/OpenSearch creates a new index matching a pattern. Templates can define settings, mappings, and aliases. For Jaeger, templates ensure span/service/dependency indices are created with the mappings Jaeger Query expects.

Jaeger storage typically uses indices grouped by data type and time, such as `jaeger-span-*`, `jaeger-service-*`, and `jaeger-dependencies-*`. Actual prefixes and patterns vary with storage configuration. Templates must match the patterns created by Jaeger.

Inspect templates on the cluster:

```http
GET /_index_template
GET /_template
```

Recent Elasticsearch/OpenSearch versions provide composable index templates via `/_index_template`; `/_template` is the legacy API and may still be needed by older versions/configurations. Do not assume all OpenSearch and Elasticsearch versions share the same capabilities or template precedence rules. Verify which API your cluster supports.

Templates must be installed before the first index is created. Once an index exists, updating a template does not retroactively alter the old index's mapping. This is a common reason operators modify a template yet type-conflict errors persist on existing indices.

## 7. Composable Templates and Component Template Structure

With composable templates, an index template can combine multiple component templates. This allows separating shared mappings, settings, and Jaeger-specific mappings. Illustrative example of a component template for custom attributes:

```json
PUT /_component_template/jaeger-custom-attributes
{
  "template": {
    "mappings": {
      "properties": {
        "deployment.environment.name": { "type": "keyword" },
        "http.response.status_code": { "type": "long" },
        "retry.count": { "type": "long" }
      }
    }
  }
}
```

An index template can reference component templates via `composed_of`:

```json
PUT /_index_template/jaeger-span-custom
{
  "index_patterns": ["jaeger-span-*"],
  "priority": 300,
  "composed_of": [
    "jaeger-base-mappings",
    "jaeger-custom-attributes"
  ],
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1
    }
  }
}
```

This illustrates the composable template mechanism, not a complete template that can directly replace Jaeger's template. The name `jaeger-base-mappings` is only a placeholder for a component template containing the original mappings of the exact Jaeger release. All fields and structures required by Jaeger storage/query must be preserved.

Specifically, if multiple composable index templates match `jaeger-span-*`, the template with the highest priority wins. Creating a new template with higher priority that omits Jaeger base mappings can strip core mappings. Before applying, verify which template will win and that `composed_of` includes all required mappings.

With legacy templates, multiple templates can apply simultaneously and mappings are merged according to engine rules. Avoid creating conflicting legacy templates or relying on implicit ordering without checking actual results.

## 8. Explicit Mappings for Custom Attributes

To query business attributes frequently, establish a consistent schema. For example, a system with `deployment.environment.name`, `http.response.status_code`, and `retry.count` may require `keyword`, `long`, and `long`.

An explicit mapping can declare:

```json
{
  "properties": {
    "deployment": {
      "properties": {
        "environment": {
          "properties": {
            "name": { "type": "keyword" }
          }
        }
      }
    },
    "http": {
      "properties": {
        "response": {
          "properties": {
            "status_code": { "type": "long" }
          }
        }
      }
    },
    "retry": {
      "properties": {
        "count": { "type": "long" }
      }
    }
  }
}
```

This mapping snippet only applies if attributes are stored as top-level fields in object structure as shown. In the traditional Jaeger schema, span attributes reside inside the `nested` `tags` array with key/type/value. If the storage plugin does not flatten attributes into top-level fields, top-level mappings will not automatically create new tag search capabilities. Verify the tag storage mode of your Jaeger release and storage plugin before adding custom mappings.

Do not enable unrestricted dynamic mapping for high-cardinality attributes. User IDs, request IDs, session IDs, or URLs with dynamic IDs can generate huge numbers of terms and bloat index size. Only map specific fields when there is a clear query need, while evaluating cardinality and data policies.

## 9. Dynamic Templates and Limits of Type Inference

Dynamic templates allow applying mapping rules to new fields based on name, path, or detected data type. For example, you can map new fields under a custom namespace as `keyword`:

```json
{
  "dynamic_templates": [
    {
      "custom_labels_as_keyword": {
        "path_match": "custom_labels.*",
        "mapping": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  ]
}
```

This rule suits string labels with controlled cardinality. Do not apply it to arbitrary fields: fields that are actually numbers or booleans would be turned into strings and lose numeric queryability. Dynamic templates also cannot change the type of a field already mapped in an existing index.

A safe strategy includes:

- Explicit mappings for core fields and critical business attributes.
- Dynamic templates constrained to clearly standardized namespaces.
- `dynamic: false` for objects holding arbitrary data that does not need indexing, if schema and plugin allow.
- Restricting free-form dynamic mapping where users/services may emit arbitrary keys.

Do not blindly apply `dynamic: strict` across the entire Jaeger document. Jaeger may introduce fields in newer releases or plugins may include dedicated metadata; overly broad strict mapping can reject valid documents. If using strict, limit it to custom objects controlled and tested by your team.

## 10. Querying to Inspect Mappings and Detect Type Conflicts

Useful APIs:

```http
# View mappings of span indices
GET /jaeger-span-*/_mapping

# View indices and storage size
GET /_cat/indices/jaeger-*?v

# View composable templates
GET /_index_template

# View legacy templates
GET /_template

# Check field capabilities across multiple indices
GET /jaeger-span-*/_field_caps?fields=tags.*,process.*,startTime*,duration
```

`_field_caps` helps compare field types across multiple indices and shows whether fields are searchable or aggregatable. If a field of the same name has different types across indices, the response lists multiple types. This indicates something to investigate before running wildcard queries.

When write errors occur, inspect bulk item responses and Jaeger exporter logs. A single bulk request may contain many documents; some items succeed while others fail. Look for errors such as `mapper_parsing_exception`, `failed to parse field`, `object mapping for [...] tried to parse field as object, but found a concrete value`, or similar type conflicts. Do not assume the entire batch was lost from a single item error; check succeeded/failed item counts and exporter retry behavior.

## 11. Fixing Incorrect Mappings in Existing Indices

Elasticsearch/OpenSearch does not allow changing an already-mapped field's type directly from `long` to `keyword`, from `object` to `nested`, or vice versa within the same index. Installing a new template affects only indices created afterward; it does not fix older mappings.

Safe remediation workflow:

1. Identify which indices have incorrect mappings using `_mapping` and `_field_caps`.
2. Determine which data needs to be kept, retention periods, and the impact on Jaeger Search.
3. Design the correct mapping for new indices, including all fields required by Jaeger.
4. Update templates in the way supported by the Jaeger release and verify the effective template.
5. Create new indices or wait for Jaeger to create indices via rollover/time-based naming using the new template.
6. If old data must be retained, use `_reindex` or an appropriate migration process; type conversions require explicit scripts/transforms and must handle unparseable documents.
7. Verify document counts, mappings, Search, trace details, and Jaeger Query lookups on the new indices.
8. Switch aliases/prefixes or read/write configs per the backend and Jaeger version procedure.
9. Delete old indices only after confirming data migration, restorable backups, and retention requirements.

Do not delete Jaeger indices just to "refresh mappings" without backups and explicit acceptance of trace loss. Jaeger can create new indices, but historical data will be lost if old indices are deleted. Nor should you reindex directly into an index currently receiving Jaeger writes without planning for write aliases, ingestion, and consistency.

### Converting Mistyped Values

Suppose a custom field `retry.count` was created as `keyword` when it should be `long`. You can create a new index with a numeric mapping, then use a reindex script to convert valid numeric strings into numbers. Values like `"unknown"` that cannot be parsed must be handled explicitly: drop the field, move it to another field, or send it to a dead-letter/error log per data policy. Do not coerce all unparseable values to `0`, as that distorts telemetry semantics.

## 12. Avoiding Conflicts Between Elasticsearch and OpenSearch

Elasticsearch and OpenSearch share many mapping/template concepts, yet full API and feature compatibility should not be assumed. Differences depend on version, fork divergence, legacy/composable template APIs, and storage plugins.

When supporting both backends:

- Use mappings and templates provided by the exact Jaeger release for the respective backend.
- Verify `/_index_template`, `/_component_template`, and `/_template` APIs on the actual cluster version.
- Do not apply a new Elasticsearch template to an older OpenSearch cluster without testing.
- Verify analyzers, date formats, nested queries, dynamic templates, and field capabilities.
- Run ingest/search smoke tests on each backend independently rather than inferring results from the other.
- Keep attribute type conventions uniform in instrumentation to reduce mapping differences across clusters.

If maintaining self-managed index templates, record the Jaeger version, backend version, template version, and applied date. When upgrading Jaeger or the backend, diff the new template against the active template before rollout.

## 13. Common Mapping Errors and Troubleshooting

| Symptom | Possible cause | Remediation |
|---|---|---|
| `mapper_parsing_exception` when writing spans | Field received a value incompatible with its mapped type | Inspect the offending field and value; normalize at source or create new index with right mapping |
| Tag search returns no results | Tags live in a `nested` structure or type/value mismatches query | Check tag mapping and how Jaeger Query builds nested queries |
| Some indices query fine, others fail | Same field mapped differently across daily indices | Use `_field_caps`, align templates, and migrate old indices |
| New template does not change mappings | Index already existed before template update | Create a new index/reindex; templates do not modify existing indices |
| Documents rejected after enabling `dynamic: strict` | Jaeger or a plugin emits undeclared fields | Scope down strict mapping, add compatible fields, or use original Jaeger template |
| Field mapped as `text` and cannot aggregate | Dynamic mapping chose `text` instead of `keyword` | Use a `keyword` subfield or new mapping; verify whether Jaeger queries that field |
| Wildcard query reports type conflict | Indices matched by wildcard have fields of the same name with different types | Standardize mappings via index templates and migrate older indices |
| New data dropped yet logs only show partial bulk errors | Some items in bulk request failed | Count success/failure items, inspect retries, and check exporter/backend logs |
| Index bloats from custom attributes | High-cardinality dynamic fields or too many arbitrary keys | Standardize attributes, limit indexed fields, and use controlled namespaces |

## 14. Mapping/Template Design Workflow for Jaeger

A repeatable workflow:

1. Lock down the Jaeger version and Elasticsearch/OpenSearch backend version.
2. Obtain the baseline mapping/template shipped by the Jaeger release.
3. Inventory actual attributes emitted by applications, including names and data types.
4. Identify core fields, fields needed for querying/aggregation, and fields that do not need indexing.
5. Standardize attribute schemas across services and languages.
6. Add custom mappings using compatible template mechanisms while preserving Jaeger base mappings.
7. Install templates before new indices are created and verify template priority/composition.
8. Send test spans containing string, integer, double, and boolean types; verify documents and Search.
9. Use `_field_caps` to verify consistency across indices after rollover.
10. Monitor bulk item errors and mapping exceptions after rollout.

## 15. Hands-On Exercise: Reproducing and Fixing a Type Conflict

Run this in a test Elasticsearch/OpenSearch cluster, never against production indices:

1. Create a test index mapping `retry.count` as `long`.
2. Index a document with `retry.count: 3` and confirm success.
3. Attempt to index a document with `retry.count: "three"`; observe the parse/mapping error.
4. Call `_mapping` and `_field_caps` to confirm the field is currently `long`.
5. Create a template for new indices with the standardized data type.
6. Create a new index, send valid documents, and inspect the mapping.
7. If migrating old data, run `_reindex` on test indices and handle unconvertible values.
8. Run a range query and aggregation on `retry.count` to confirm numeric behavior works.
9. Repeat with an object/scalar or date/string case to understand other conflict patterns.

Success criteria are met when you can explain how dynamic mapping picked a type from the first document, why a field type cannot change in place on an existing index, and how templates apply to new indices. Learners should also be able to detect mapping discrepancies across multiple indices using `_field_caps`.

## 16. Pre-Application Checklist for Mappings/Templates

- [ ] Jaeger release and Elasticsearch/OpenSearch versions identified.
- [ ] Baseline Jaeger mappings/templates saved.
- [ ] Core fields for trace, service, operation, timestamp, and duration preserved.
- [ ] `tags`/`logs.fields` preserve the nested semantics required by storage/query.
- [ ] Custom attributes have consistent names, types, and meanings across services.
- [ ] Critical or unstable-type fields do not rely on dynamic mapping.
- [ ] Dynamic templates apply only to standardized namespaces.
- [ ] Composable templates have correct priority and `composed_of`; they do not unintentionally replace Jaeger templates.
- [ ] Templates applied before new indices are created.
- [ ] Mappings and field capabilities verified across all relevant indices.
- [ ] Reindex/rollover and backup plan prepared if existing indices have wrong mappings.
- [ ] Bulk item errors and Jaeger Query verified after changes.
- [ ] Historical indices not deleted before verifying backups and migration.

Mappings and index templates form the foundation for reliable Jaeger Search on Elasticsearch/OpenSearch. Keep baseline mappings shipped with your Jaeger release, standardize custom attribute types, install templates prior to creating new indices, and monitor type conflicts at the individual bulk-item level. Once a mapping is wrong in an existing index, new indices must be created and data migrated through a verified procedure; simply editing a template will not alter existing field types.

## References

- [Jaeger - Elasticsearch storage](https://www.jaegertracing.io/docs/latest/storage/elasticsearch/)
- [Jaeger - OpenSearch storage](https://www.jaegertracing.io/docs/latest/storage/opensearch/)
- [Elasticsearch - Mapping](https://www.elastic.co/guide/en/elasticsearch/reference/current/mapping.html)
- [Elasticsearch - Index templates](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-templates.html)
- [Elasticsearch - Field capabilities API](https://www.elastic.co/guide/en/elasticsearch/reference/current/search-field-caps.html)
- [OpenSearch - Index templates](https://docs.opensearch.org/latest/im-plugin/index-templates/)
