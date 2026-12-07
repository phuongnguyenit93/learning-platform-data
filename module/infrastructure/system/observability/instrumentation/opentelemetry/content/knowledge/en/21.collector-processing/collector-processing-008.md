# Policy-Driven Normalization of Names, Attributes, and Severities

A Java/Spring Boot system can consist of multiple services, multiple development teams, and multiple versions of instrumentation libraries. The same concept may be recorded under different names: one service emits the HTTP method as `http.method`, while another uses `http.request.method`; one application logs level `ERR`, while another logs `ERROR`; some sources attach `deployment.environment`, while others use `deployment.environment.name`. When data reaches the backend, dashboards and alerts have to account for all these variants, making queries complex and prone to gaps.

OpenTelemetry Collector can normalize telemetry before export. The resource processor updates attributes describing the emitting source; the attributes processor adds, modifies, deletes, or hashes attributes on telemetry; the transform processor uses OTTL to change structures and values; and the filter processor drops unneeded data. These processors enable applying centralized policies to traces, metrics, and logs without immediately modifying every application.

In the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module, Collector-side normalization helps Java/Spring Boot services share consistent semantic conventions, unify log severities, and reduce sensitive-data risk. Policies should be versioned, tested, and applied at the right data boundaries to avoid losing information needed for investigation.

## 1. What Problem Does Normalization Solve?

Normalization ensures the same meaning is represented consistently across multiple telemetry sources. Common goals include:

- Aligning attribute names with semantic conventions.
- Aligning Resource attribute names such as service, namespace, version, and environment.
- Standardizing enum values such as HTTP method, outcome, region, or log severity.
- Keeping data types consistent so backends query and aggregate accurately.
- Removing sensitive data or disallowed attributes before export.
- Reducing cardinality by removing unique identifiers from metric dimensions.
- Ensuring dashboards and alerts rely on a shared data contract.

Normalization does not mean renaming everything to an invented scheme. For HTTP, RPC, database, and log attributes, prefer OpenTelemetry semantic conventions. For application-specific attributes, use clear namespaces such as `app.*`, `payment.*`, or `business.*`.

## 2. Identifying the Right Data Layer to Normalize

OpenTelemetry distinguishes Resource, instrumentation scope, signal records, and per-record attributes. Placing attributes at the right layer keeps data from being misinterpreted.

| Layer | Description | Examples |
|---|---|---|
| Resource | Process or entity emitting telemetry | `service.name`, `service.version`, `deployment.environment.name` |
| Instrumentation scope | Library or instrumentation creating data | Scope name and version |
| Span attributes | Attributes of an operation in a trace | `http.request.method`, `http.route`, `error.type` |
| Metric attributes | Analysis dimensions of a data point | `http.request.method`, `http.response.status_code` |
| Log attributes | Structured fields of a log record | `payment.provider`, `exception.type` |
| Log severity | Standardized severity of a log record | `severity_text`, `severity_number` |

For example, `service.name=orders-api` is a Resource attribute because it describes the emitting source of many spans, metrics, and logs. `http.route=/orders/{orderId}` is an attribute of a request/span or metric data point. Do not put route into Resource because each request can have a different route.

## 3. Defining a Normalization Policy Before Configuring

Before writing processors, create a mapping table listing old names, standard names, data types, target signals, and precedence when both names exist simultaneously.

| Legacy source | Proposed standard name | Type | Scope |
|---|---|---|---|
| `http.method` | `http.request.method` | string | Span/metric/log if present |
| `http.status_code` | `http.response.status_code` | integer | Span/metric/log if present |
| `deployment.environment` | `deployment.environment.name` | string | Resource |
| `error.kind` | `error.type` | string | Span/log |
| `app.outcome` | `app.operation.outcome` | string enum | Span/metric/log |
| `level=ERR` | `severity_text=ERROR` and matching severity number | severity | Log |

Do not map fields solely because their names look similar. Confirm that semantics, data types, and units match. For example, a legacy duration attribute might be in milliseconds while a standard metric expects seconds; renaming without converting values will make dashboards wrong.

The policy must also define:

1. Which source is authoritative when both old and new names exist.
2. Whether to retain the old name during migration or delete it immediately.
3. How to handle invalid or unrecognized values.
4. Which attributes are allowed to be exported externally.
5. Which signals the policy applies to: traces, metrics, logs, or all.
6. How to test and when to remove backward-compatibility mappings.

## 4. Which Processor Handles Each Normalization Task?

| Processor | Primary role | Example usage |
|---|---|---|
| resource | Add, edit, or delete Resource attributes | Normalize environment and namespace |
| attributes | Act on span, log, or metric data point attributes per configuration | Delete tokens, hash permitted identifiers, add static labels |
| transform | Transform telemetry with OTTL | Rename keys, transform values, rename metrics, map severity |
| filter | Drop spans, metrics, or log records conditionally | Drop debug logs or disallowed metrics |
| redaction (if in distribution) | Mask or strip sensitive data by rule | Hide identifier strings in bodies/attributes |

Not every Collector distribution includes the same set of processors. Component names, OTTL functions, and configuration schemas can vary by version. Check which components exist in the deployed binary and validate configurations with that exact version.

## 5. Normalizing Resource Attributes

The resource processor fits when adding or normalizing attributes describing services and environments. Example setting a default environment for a staging pipeline:

~~~yaml
processors:
  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: staging
        action: upsert
      - key: service.namespace
        value: commerce
        action: insert
~~~

Common actions:

| Action | Meaning |
|---|---|
| insert | Add only if key does not exist |
| update | Update only if key already exists |
| upsert | Insert or update |
| delete | Delete key |
| hash | Hash value as supported by processor |
| convert | Convert data type per configuration |

In the example, `environment` is upserted to `staging`; `namespace` is added only if missing from the source. If workloads run across different environments, do not hard-code one value in a Collector config shared across all environments. Inject values via deployment configuration or split pipelines per environment.

Do not arbitrarily overwrite `service.name` or `service.instance.id` supplied by applications or resource detectors. If the Collector must enforce identity, define trusted sources and clear precedence rules.

## 6. Normalizing Span, Log, and Metric Attributes

The attributes processor operates on telemetry record attributes. Example removing disallowed fields:

~~~yaml
processors:
  attributes/remove_sensitive:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
      - key: session.token
        action: delete
~~~

The processor must be attached to pipelines carrying data with those keys. If a key lives in Resource, use the Resource processor or appropriate transform context; the attributes processor does not automatically replace all Resource-level handling.

For sensitive data, deleting in the Collector is an additional defense layer. Prefer not collecting secrets in the application at all. If data has traveled over the network from the application to the Collector, it still existed inside the process and on that hop prior to deletion.

## 7. Renaming Attributes with Transform Processor and OTTL

The transform processor uses OpenTelemetry Transformation Language (OTTL) to operate in contexts such as span, log record, metric, or Resource. Example migrating legacy HTTP attributes to standard names on spans:

~~~yaml
processors:
  transform/normalize_http:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["http.request.method"], attributes["http.method"]) where attributes["http.request.method"] == nil and attributes["http.method"] != nil
          - set(attributes["http.response.status_code"], Int(attributes["http.status_code"])) where attributes["http.response.status_code"] == nil and attributes["http.status_code"] != nil
          - delete_key(attributes, "http.method")
          - delete_key(attributes, "http.status_code")
~~~

Here, standard names are populated only when unset. Old keys are then removed so backends do not have to handle two variants. Casting status code to integer is only appropriate if the legacy source actually stores numbers as strings; if the source type is already integer, no conversion is needed.

During migration, you may temporarily keep old keys for comparison. Once dashboards, alerts, and consumers have migrated to standard names, add the deletion step for old keys. Do not keep both permanently because it increases complexity and can cause queries to double-count or double-sum.

OTTL can report errors when data types or contexts are invalid. Choose `error_mode` according to policy: `ignore` allows continuing when a statement errors but can mask failed mappings; `propagate` surfaces errors so pipelines do not silently export bad data. During rollout, monitor transform errors and test with real data.

## 8. Normalizing Metric Names and Metric Attributes

Metric name, unit, type, and aggregation jointly define the meaning of a measurement. Rename a metric only when semantics are equivalent. Example migrating a legacy name to a new semantic convention name:

~~~yaml
processors:
  transform/normalize_metric_names:
    error_mode: ignore
    metric_statements:
      - context: metric
        statements:
          - set(name, "http.server.request.duration") where name == "http.server.duration"
~~~

If the old and new metrics have different units or aggregations, do not just rename. Convert values or keep two distinct metrics until semantics are verified.

Metric attributes can spawn new time series. For instance, `http.route` with route templates has bounded cardinality; `user.id` or `order.id` can have millions of values. You can delete identifier attributes in the `datapoint` context:

~~~yaml
processors:
  transform/limit_metric_dimensions:
    error_mode: ignore
    metric_statements:
      - context: datapoint
        statements:
          - delete_key(attributes, "user.id")
          - delete_key(attributes, "order.id")
          - delete_key(attributes, "session.id")
~~~

Only delete dimensions after confirming dashboards and alerts do not depend on them. For metrics, prefer dimensions with small value sets such as method, route template, status class, outcome, or dependency name.

## 9. Normalizing Log Severity

OpenTelemetry log records carry both `severity_text` and `severity_number`. Severity text preserves the logging framework's level label; severity number enables consistent comparisons across frameworks and languages.

Severity ranges:

| Level | Severity number |
|---|---:|
| TRACE | 1–4 |
| DEBUG | 5–8 |
| INFO | 9–12 |
| WARN | 13–16 |
| ERROR | 17–20 |
| FATAL | 21–24 |

If a library emits `ERR` while the standard system expects `ERROR`, update both text and number so the two fields do not contradict each other. OTTL example:

~~~yaml
processors:
  transform/normalize_log_severity:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - set(attributes["log.level.original"], severity_text) where severity_text == "ERR"
          - set(severity_text, "ERROR") where severity_text == "ERR"
          - set(severity_number, SEVERITY_NUMBER_ERROR) where severity_text == "ERROR" and severity_number < SEVERITY_NUMBER_ERROR
          - set(severity_text, "WARN") where severity_text == "WARNING"
          - set(severity_number, SEVERITY_NUMBER_WARN) where severity_text == "WARN" and severity_number < SEVERITY_NUMBER_WARN
~~~

The example preserves the original label in `log.level.original` to ease migration. Specific mappings must reflect how the source framework uses levels; do not automatically turn every `WARNING` into `ERROR`, or every exception into `FATAL`. If `severity_number` is already higher than expected, do not lower it solely because text has a lower value; investigate the data source before deciding.

If the logging bridge/appender already maps severity accurately per OpenTelemetry, do not repeat the mapping in the Collector. Processors should only fix known, test-verified variants.

## 10. Normalizing Enums and Attribute Values

Besides key names, attribute values also need consistency. For example, one team logs `success`, another `ok`, and another `SUCCESS`. OTTL can normalize them to a single enum set:

~~~yaml
processors:
  transform/normalize_outcome:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["app.operation.outcome"], "success") where attributes["app.operation.outcome"] == "ok" or attributes["app.operation.outcome"] == "SUCCESS"
          - set(attributes["app.operation.outcome"], "failure") where attributes["app.operation.outcome"] == "failed" or attributes["app.operation.outcome"] == "ERROR"
~~~

Mappings need explicit ordering and conditions. If `ERROR` is a severity rather than an outcome, do not lump it into the same enum. Do not convert unrecognized values into `success`; use `unknown` or leave them unchanged to avoid turning failure data into false successes.

## 11. Filtering Telemetry After Normalization

The filter processor drops data based on OTTL conditions. Ordering is critical: if a filter relies on normalized severity or attributes, transform must run before filter.

Example dropping logs below WARN after mapping:

~~~yaml
processors:
  filter/drop_low_severity:
    error_mode: ignore
    logs:
      log_record:
        - 'severity_number < SEVERITY_NUMBER_WARN'
~~~

Log filtering policies must weigh environment and investigation needs. Dropping DEBUG/INFO can reduce costs but also removes context needed to understand incidents. You can use separate pipelines for development and production environments, or filter only identified loggers/categories.

Do not use filters to hide transform errors. If a mapping fails and `severity_number` remains wrong, the filter may mistakenly drop important logs. Inspect record counts before/after each processor and monitor error metrics.

## 12. Redaction and Protecting Sensitive Data

Fields commonly needing removal or masking include:

- Authorization headers, bearer tokens, API keys, cookies, and session secrets.
- Emails, phone numbers, addresses, and unneeded personally identifiable information.
- Request/response bodies containing payment details or user data.
- Query parameters containing tokens or credentials.
- User IDs/order IDs/session IDs from metric dimensions unless there is an approved operational reason.

Prefer blocking at the source: instrumentation should not collect secrets. In the Collector, use appropriate attributes/transform/redaction processors to delete or mask any leftovers. For free-form string log bodies, deleting a single attribute does not guarantee secrets inside the message content are gone; handle the body using suitable redaction mechanisms and test multiple payload shapes.

Do not hash sensitive data and assume it is safe by default. Values with small keyspaces such as emails or phone numbers can be reversed via dictionary attacks. Hash only with a clear purpose, appropriate algorithm, and corresponding salt/key management policy.

## 13. Processor Order in the Pipeline

Processors run in the order listed in the pipeline. A practical order might be:

1. `memory_limiter` to protect the Collector under rising load.
2. Resource normalization to add or normalize service/environment identity.
3. Transform/attributes to normalize names, types, and values.
4. Redaction/filter to remove disallowed or unneeded data.
5. Tail sampling for traces if the pipeline uses Collector-side sampling policies.
6. `batch` to group data prior to export.

Actual ordering depends on objectives. If a filter relies on a renamed attribute, transform must run before filter. If tail sampling evaluates status/error attributes, normalize them before sampling. Placing batch before processors that inspect individual records should be reviewed carefully, since batching changes how data is grouped even if it does not alter record meanings.

Example traces pipeline:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: insert
  transform/normalize_http:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["http.request.method"], attributes["http.method"]) where attributes["http.request.method"] == nil and attributes["http.method"] != nil
          - delete_key(attributes, "http.method")
  batch:
    timeout: 5s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/environment, transform/normalize_http, batch]
      exporters: [otlp]
~~~

This example illustrates traces only. To normalize metrics and logs, configure processors with corresponding statements/contexts and attach them to metrics or logs pipelines. Do not assume declaring a processor runs it automatically across all signals; pipelines must reference the component.

## 14. Policies Can Be Shared, Not Applied Blindly

Resource normalization can share the same logic across traces, metrics, and logs when the same workload emits all three signals. However, record attributes and severity exist only on their respective signals. For example:

| Policy | Traces | Metrics | Logs |
|---|---|---|---|
| Normalize service Resource | Yes | Yes | Yes |
| Normalize HTTP method | Span attributes | Data point attributes | Log attributes if recorded |
| Delete user ID | Span attributes | Data point attributes | Log attributes/body |
| Normalize severity | Not applicable | Not applicable | Yes |
| Rename metric | Not applicable | Yes | Not applicable |
| Normalize error type | Span attributes/events | Dimension if designed | Log attributes |

One Collector processor can support multiple signals, yet contexts must be declared properly. Do not copy a span statement into logs or metrics without checking schema and data types.

## 15. Versioning and Migrating Semantic Conventions

Semantic conventions evolve over time. A new instrumentation version may rename attributes, metrics, or spans; backends may receive data from both old and new agents concurrently during a rollout.

A migration process should include:

1. Identifying the current convention version and target version.
2. Mapping old keys/metrics to new keys/metrics.
3. Checking types, units, cardinality, and semantics before renaming.
4. Running compatibility processors during the transition period.
5. Updating dashboards, alerts, recording rules, and downstream consumers.
6. Measuring the percentage of data still using old keys.
7. Removing compatibility mappings once legacy sources are retired.

Do not rename a metric while keeping an incompatible unit or aggregation. Do not delete old keys before consumers have migrated. Record the policy version or timestamp in deployment configs so changes remain traceable.

## 16. Avoiding Semantics Loss During Normalization

Common pitfalls:

| Mistake | Consequence | Prevention |
|---|---|---|
| Renaming solely because two keys look similar | Two different semantics get merged | Verify meanings and units |
| Overwriting Resource identity with default value | Multiple services receive the same name | Use `insert` or authoritative identity source |
| Changing only `severity_text` | Severity text and number mismatch | Map both fields together |
| Deleting old keys before dashboard migration | Existing queries lose data | Run a compatibility window |
| Promoting dynamic IDs to metric attributes | Cardinality and costs spike | Use route templates/enums or remove dimensions |
| Using `error_mode: ignore` without monitoring errors | Broken mappings keep exporting silently | Monitor transform errors and test data |
| Filtering before normalization | Important records dropped mistakenly | Place transform before filter |
| Deleting attribute while forgetting log body | Secrets remain in log message | Redact body at source or suitable processor |
| Applying statement in wrong signal context | Processor errors or leaves data unchanged | Write separate tests for traces/metrics/logs |

## 17. Testing Normalization Policies

Before rollout, build a representative dataset covering legacy names, standard names, invalid values, and missing attributes:

1. Span with `http.method` but lacking `http.request.method`.
2. Span carrying both the standard name and legacy name with different values.
3. Resource with legacy environment, standard environment, or neither.
4. Metric with legacy name, known unit, and known aggregation.
5. Metric data point carrying user/order/session IDs.
6. Logs with `ERR`, `ERROR`, `WARNING`, `WARN`, and inconsistent severity numbers.
7. Log body containing a synthetic token to verify redaction.
8. Records with missing keys or wrong data types.

Verify:

- Standard names are populated properly without overwriting authoritative values.
- Severity text and number remain consistent.
- Metric name, unit, and aggregation preserve semantics.
- Resource identity is not misassigned.
- Secrets are absent from outputs.
- Cardinality does not grow from dynamic dimensions.
- Filters drop only policy-targeted records.
- Transform errors are surfaced and traceable.

You can use the Collector debug exporter in a test environment to inspect post-processor output. Do not leave the debug exporter enabled long-term on sensitive telemetry since it can print full payloads to Collector logs.

## 18. Troubleshooting

| Symptom | Possible cause | Remediation |
|---|---|---|
| Backend still sees legacy keys | Processor missing from pipeline or OTTL condition does not match | Check pipelines and transform diagnostics |
| Standard key exists with wrong value | Wrong data type or mapping | Check source, type conversion, and precedence |
| `severity_text` is ERROR while number is INFO | Only one severity field updated | Synchronize severity number per policy |
| Important logs disappear | Filter ran before normalization or overly broad condition | Reorder and inspect sample records |
| Metric time series surge | Dynamic IDs remain in attributes or mapping added new dimensions | Inspect cardinality and drop dimensions |
| Service name changed | Resource processor used `upsert` in wrong place | Choose authoritative identity source and right action |
| Transform processor errors | Invalid OTTL syntax/context or version mismatch | Validate using exact Collector binary |
| Secrets still appear | Secret sits in body or unexpected key name | Redact at source and expand test cases |
| Legacy and new data coexist | Migration ongoing or legacy keys not yet deleted | Track migration window and consumer readiness |

## 19. Normalization Policy Implementation Workflow

1. Inventory currently emitted Resource attributes, span attributes, metric dimensions, and log fields.
2. Select semantic conventions and module-specific conventions.
3. Map old/new names, types, units, precedence, and applicable signals.
4. Choose appropriate Resource, attributes, transform, filter, or redaction processors.
5. Order processors so normalization runs before filters/sampling depending on those attributes.
6. Test against success cases, error cases, missing keys, wrong types, and sensitive data.
7. Roll out in stages, monitoring transform errors and Collector outputs.
8. Update dashboards, alerts, and downstream consumers to standard names.
9. Remove legacy keys once migration is complete.
10. Version policies and review when upgrading Java Agent, SDK, or Collector.

With **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, Collector-side normalization establishes a shared data contract across Java/Spring Boot applications. The Resource processor keeps identity consistent; the attributes and transform processors normalize names, types, and values; severity mapping unifies log levels; and filter/redaction remove disallowed data. When policies are versioned, tested per signal, and properly ordered in pipelines, traces, metrics, and logs become straightforward to query while preserving operational semantics.
