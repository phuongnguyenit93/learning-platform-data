# transform Processor and OpenTelemetry Transformation Language (OTTL)

OpenTelemetry Collector does more than receive and forward telemetry. The Collector can also normalize names and attributes, remove sensitive data, enrich metadata, rewrite log content, filter records, and transform data prior to export. For these tasks, the transform processor uses OpenTelemetry Transformation Language (OTTL) to express per-signal transformation statements.

OTTL is an expression language designed for OpenTelemetry telemetry data. It provides paths to Resource, instrumentation scope, spans, metrics, datapoints, and log records; functions such as `set`, `delete_key`, `keep_keys`, and `replace_pattern`; and `where` conditions so statements apply only when data meets specified criteria.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, the transform processor is the centralized processing tool for traces, metrics, and logs after Java/Spring Boot applications send OTLP to the Collector. Statements must be written in the right context, processor ordering must be understood, and data impacts must be tested before deployment.

## 1. Where Does the transform Processor Sit in the Pipeline?

A Collector pipeline consists of receivers, processors, and exporters. The transform processor sits inside the processor chain after receivers ingest data and before exporters send it out.

~~~mermaid
flowchart LR
    A["Java / Spring Boot"] --> B["OTLP receiver"]
    B --> C["memory_limiter"]
    C --> D["transform processor"]
    D --> E["batch processor"]
    E --> F["OTLP exporter"]
    F --> G["Backend"]
~~~

Common transform use cases:

- Normalizing attribute names or values.
- Copying attributes from Resource onto spans, metric datapoints, or logs.
- Removing unneeded keys.
- Enforcing an attribute allowlist.
- Normalizing severity text.
- Redacting substrings containing sensitive data in log bodies.
- Reshaping telemetry structure for uniform backend querying.

The transform processor is neither a receiver nor an exporter. It does not open endpoints, send OTLP, or replace a pipeline. The component must be declared in the `processors` section and referenced in `service.pipelines`.

## 2. What Is OTTL?

OTTL is an expression language for reading and modifying fields in telemetry. A statement typically takes the form:

~~~text
<function or assignment> where <condition>
~~~

Example:

~~~text
set(attributes["deployment.environment"], "production")
  where attributes["deployment.environment"] == nil
~~~

The statement above sets attribute `deployment.environment` to `production` if the key does not yet have a value. The `where` clause is optional; omitting it applies the statement to every item in the selected context.

OTTL can read fields, compare values, call functions, and modify data in types supported by the context. Syntax and available functions can expand across Collector versions. When using newer functions, check the documentation for your deployed distribution/version and run config validation with that exact binary.

## 3. Component ID and Basic Configuration

The transform processor can be declared with component ID `transform` or a named ID such as `transform/normalize`.

~~~yaml
processors:
  transform/normalize:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["deployment.environment"], "production")
            where attributes["deployment.environment"] == nil

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, transform/normalize, batch]
      exporters: [otlp]
~~~

In this example:

- `transform/normalize` is the component ID.
- `trace_statements` holds statements applied to traces.
- `context: span` selects each span as the execution context.
- `statements` is a list of OTTL statements executed in order.
- The pipeline references transform after the memory limiter and before batch.

Component names must match exactly between declaration and pipeline. If using multiple transform processors for distinct purposes, name them clearly such as `transform/traces`, `transform/log-redaction`, or `transform/metrics` for readability.

## 4. Context Defines Which Object Statements Operate On

OTTL uses contexts to specify the object type and accessible data scope. The transform processor provides contexts corresponding to each signal.

| Signal | Common context | Object |
|---|---|---|
| Traces | `resource` | Resource of the span batch |
| Traces | `scope` | Instrumentation scope |
| Traces | `span` | One span |
| Traces | `spanevent` | One span event |
| Metrics | `resource` | Resource of the metric batch |
| Metrics | `scope` | Instrumentation scope |
| Metrics | `metric` | One metric stream |
| Metrics | `datapoint` | One metric datapoint |
| Logs | `resource` | Resource of the log batch |
| Logs | `scope` | Instrumentation scope |
| Logs | `log` | One log record |

Context is not just a label. It determines which paths are valid and how many times a statement executes. For instance, `context: span` runs per span; `context: datapoint` runs per metric datapoint.

Choose a context as close as possible to the object being modified. To rename a metric stream, use the `metric` context; to filter per-series dimensions, use the `datapoint` context. Do not use the `span` context to edit log records or datapoints.

## 5. OTTL Paths and Data Regions

OTTL paths access fields of the current object. In the `span` context, examples include:

- `name`: span name.
- `kind`: span kind.
- `attributes`: span attribute map.
- `status`: span status.
- `resource.attributes`: attributes of the Resource containing the span.
- `instrumentation_scope.name`: scope name if supported by the context.

For a metric datapoint, accessible paths include:

- `attributes`: datapoint dimensions.
- `value`: datapoint value according to metric type.
- `resource.attributes`: Resource attached to the metric.
- Timestamp and exemplar fields supported by the context.

In the `log` context, common paths include:

- `body`: log content.
- `severity_text` and `severity_number`: log severity.
- `attributes`: log record attributes.
- `trace_id` and `span_id`: trace context attached to the log.
- `resource.attributes`: service/process metadata.

Paths must match the OTTL schema and context. Missing fields or mismatched types can raise statement errors. Use conditions checking for `nil` or data types before transforming when incoming data is heterogeneous.

## 6. Using set to Add or Update Values

`set(target, value)` assigns a value to a target path. It can be used to add metadata, normalize fields, or set defaults.

Example adding environment to spans when absent:

~~~yaml
processors:
  transform/environment:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["deployment.environment"],
                resource.attributes["deployment.environment.name"])
            where attributes["deployment.environment"] == nil
              and resource.attributes["deployment.environment.name"] != nil
~~~

Example adding service name to datapoints:

~~~yaml
processors:
  transform/metrics:
    error_mode: ignore
    metric_statements:
      - context: datapoint
        statements:
          - set(attributes["service.name"], resource.attributes["service.name"])
            where attributes["service.name"] == nil
              and resource.attributes["service.name"] != nil
~~~

Copying Resource attributes onto spans or datapoints can make backend querying convenient, but can also duplicate metadata and inflate payload size. Only do so when your backend or data convention genuinely requires that dimension.

## 7. Using delete_key to Remove Attributes

`delete_key(map, key)` removes a key from a map. This is a direct way to strip unneeded attributes or data forbidden from export.

Example removing emails and tokens from span attributes:

~~~yaml
processors:
  transform/redact-traces:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - delete_key(attributes, "user.email")
          - delete_key(attributes, "access.token")
~~~

Example removing sensitive data from log attributes:

~~~yaml
processors:
  transform/redact-logs:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - delete_key(attributes, "user.email")
          - delete_key(attributes, "http.request.header.authorization")
~~~

Redaction must run before any exporter that could receive sensitive data. If a receiver fans out into multiple pipelines, each branch can have its own processor chain; ensure no branch sends unredacted data to an unauthorized backend.

Deleting an attribute does not guarantee the same data is absent from the body, events, Resource, or another key. Audit all places where the data may appear.

## 8. Using keep_keys to Enforce an Allowlist

If you only want to keep a specific set of attribute keys, `keep_keys(map, [keys])` removes all keys outside the list.

~~~yaml
processors:
  transform/allowlist:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - keep_keys(attributes, [
              "http.request.method",
              "http.route",
              "http.response.status_code",
              "deployment.environment"
            ])
~~~

Allowlists can shrink payloads and curb high-cardinality attributes. However, verify that keys needed for error investigation, operation classification, and SLO queries remain intact.

Do not apply an allowlist on span attributes if the same spans still need other semantic convention attributes for the backend. Test queries and dashboards before broad rollout. You can build a dedicated pipeline for a backend that requires a minimal attribute set.

## 9. Using where for Conditional Transformations

The `where` clause runs a statement only when the condition evaluates to true. This is helpful when telemetry comes from multiple services or instrumentation versions.

Example setting route only when the key is missing:

~~~yaml
trace_statements:
  - context: span
    statements:
      - set(attributes["http.route"], attributes["url.path"])
        where attributes["http.route"] == nil
          and attributes["url.path"] != nil
~~~

Example normalizing severity text:

~~~yaml
log_statements:
  - context: log
    statements:
      - set(severity_text, "WARN")
        where severity_text == "WARNING"
~~~

Conditions should be specific and nil-safe. If a field may be missing, comparing or converting it directly without checking can raise statement errors. Do not assume every service emits the exact same set of attributes.

## 10. String Replacement and Data Normalization

OTTL includes string-handling functions for normalizing values. For instance, `replace_pattern` can replace regular expression matches inside a string field.

Example masking password values inside a string log body:

~~~yaml
processors:
  transform/redact-body:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - replace_pattern(body, "password=[^ ]+", "password=[REDACTED]")
~~~

This example only works when `body` is actually a string and the message format is known. If `body` is a map or complex structure, target the specific child field instead of running regex across the whole body.

Other string functions may support pattern matching, concatenation, case conversion, or content parsing. Exact function names, signatures, and input types must be verified against the OTTL version bundled with your Collector. Avoid overly broad regexes that may accidentally erase diagnostic details.

## 11. Applying transform to Traces

Trace statements are commonly used to normalize span names, attributes, statuses, or span events.

Example setting an attribute on spans from the orders service:

~~~yaml
processors:
  transform/traces:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["app.component"], "order-service")
            where resource.attributes["service.name"] == "orders-service"
~~~

Span events can be handled using their own context when event names or event attributes need normalization:

~~~yaml
trace_statements:
  - context: spanevent
    statements:
      - delete_key(attributes, "debug.payload")
~~~

Do not delete attributes needed for semantic conventions or error investigation. Changing span names also affects backend grouping and queries; use stable names and avoid embedding order IDs or request IDs into span names.

## 12. Applying transform to Metrics

Metric statements can modify metric metadata or datapoint attributes. Distinguish:

- The `metric` context edits name, description, unit, or metadata of the metric stream.
- The `datapoint` context edits attributes and values of individual data points for supported metric types.

Example renaming a metric stream:

~~~yaml
processors:
  transform/metric-name:
    error_mode: ignore
    metric_statements:
      - context: metric
        statements:
          - set(name, "app.orders.duration")
            where name == "orders.processing.duration"
~~~

Example removing high-cardinality dimensions from datapoints:

~~~yaml
metric_statements:
  - context: datapoint
    statements:
      - delete_key(attributes, "request.id")
      - delete_key(attributes, "user.id")
~~~

Renaming a metric requires updating dashboards, alerts, and recording rules. Deleting dimensions reduces cardinality but also removes the ability to break down by those dimensions. Test series counts and backend queries after making changes.

Do not change `unit` unless measurement values are converted accordingly. Changing unit metadata without converting values corrupts the meaning of the numbers.

## 13. Applying transform to Logs

Log statements can normalize severity, body, and attributes.

Example:

~~~yaml
processors:
  transform/logs:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - set(severity_text, "WARN")
            where severity_text == "WARNING"
          - delete_key(attributes, "session.token")
          - delete_key(attributes, "user.email")
~~~

If the log body is a string, pattern-replacement functions can mask parts of the message. If the body is a map, access the exact child key per schema instead of stringifying the whole body.

Trace correlation fields such as trace ID and span ID must be preserved if the backend uses them to jump from logs to traces. Before deleting or renaming attributes, check how the log bridge and Collector attach correlation to records.

## 14. error_mode Controls How Statement Errors Are Handled

An OTTL statement can fail due to missing fields, type mismatches, unsupported function inputs, or invalid paths. The transform processor provides `error_mode` to specify behavior on error.

Common modes:

| Mode | General behavior | When to consider |
|---|---|---|
| `ignore` | Records error in diagnostic logs and proceeds to the next statement | When an invalid record should not halt the pipeline |
| `silent` | Ignores error and continues without logging per-statement errors | When dedicated monitoring exists and log noise must be avoided |
| `propagate` | Propagates error out of the processor; the record/batch may be dropped per error handling | When transformation errors must be treated as critical |

Verify exact mode behavior in your running Collector version. `ignore` does not mean the statement succeeded; it simply allows the pipeline to continue after an error. `propagate` can cause telemetry to be dropped, so it must be tested and alerted on.

Do not pick `silent` merely to hide configuration bugs. During development, diagnostic logs are valuable for catching wrong paths or wrong data types.

## 15. transform Processor Order in a Pipeline

Processor ordering determines which data is visible and transformed at each stage.

~~~yaml
service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, transform/redact, filter/noise, batch]
      exporters: [otlp]
~~~

A common order:

1. Memory limiter placed early to throttle when the Collector experiences memory pressure.
2. Transform redaction removes sensitive data before data reaches exporters.
3. Filter drops unneeded records per policy.
4. Batch groups records prior to export.

Actual order depends on goals. If filter reads an attribute that transform will delete, filter must run before that deletion. If transform adds an attribute used for routing, routing must run after that attribute is created.

Do not share one processor chain if different destinations have different redaction requirements. Split pipelines so every export branch receives the right policy.

## 16. Combining transform with Filter and Routing

Transform modifies telemetry contents; filter decides which records are kept or dropped; routing decides which pipeline/destination records go to. The three capabilities complement each other without replacing one another.

| Requirement | Appropriate mechanism |
|---|---|
| Change an attribute value | Transform |
| Remove sensitive keys | Transform or dedicated processor |
| Drop records conditionally | Filter |
| Send records to different branches | Appropriate routing processor/connector |
| Group records into batches | Batch |
| Limit memory | Memory limiter |

For example, transform can normalize `deployment.environment`, and routing can then route based on that normalized value. If routing ran before transform, conditions might fail to match services using different attribute names.

Explicitly design behavior when records match no route, match multiple routes, or lack the routing attribute. Do not assume renaming a pipeline automatically classifies data.

## 17. Protecting Sensitive Data

The transform processor can support redaction at the Collector layer, but redaction must be designed across the entire data path.

Points to check:

- Could sensitive data reside in span attributes, span events, log bodies, log attributes, or Resource?
- Do all pipelines with exporters run redaction before exporting?
- Are there direct export paths from SDKs bypassing the Collector?
- Do other receivers read stdout/files containing unredacted copies?
- Does any backend receive a copy prior to transform?
- Could debug exporters or diagnostic logs inadvertently log sensitive payloads?

Deleting a key in the `span` context does not remove the same value from log bodies or Resource. With multi-pipeline fan-out, redacting in one branch does not protect the remaining branches. When data must never leave the application, prevent generating sensitive data at the source and use the Collector as an additional control layer.

## 18. Performance and Payload Size

Every statement adds processing work for the Collector. Complex regexes, parsing large bodies, numerous transformations, or multiple pipelines can increase CPU and memory usage.

Recommendations:

- Transform only necessary fields.
- Avoid regexes prone to excessive backtracking.
- Do not parse JSON bodies if the backend does not need those fields.
- Use allowlists to cap attributes where appropriate.
- Place the memory limiter early in pipelines.
- Monitor processor errors, queues, export latency, CPU, and memory.
- Test with payload sizes and throughput close to production.

The batch processor usually follows transform to group processed data. If transform significantly increases payload sizes, revisit batch size and memory budget.

## 19. Testing OTTL Before Production

A transform configuration should be tested with the exact Collector binary and representative data.

Suggested workflow:

1. Identify the signal and context each statement targets.
2. Create sample data covering present keys, nil keys, wrong types, and boundary values.
3. Write statements with appropriate `where` clauses.
4. Run the validate command of the target Collector distribution/version.
5. Use the debug exporter or a test environment to inspect data before and after transform.
6. Confirm only intended fields changed.
7. Confirm trace IDs, span IDs, Resource, and required semantic attributes remain intact.
8. Simulate statement errors and confirm `error_mode` behaves properly.
9. Measure CPU/memory under realistic payloads.
10. Inspect every pipeline and destination to ensure no branch skips redaction.

Example validate command:

~~~bash
otelcol validate --config=/etc/otelcol/config.yaml
~~~

Executable names and subcommands may differ across distributions; use the exact binary in your deployment image. Validating configuration syntax does not replace testing OTTL logic against real data.

## 20. Common Mistakes When Writing OTTL

| Symptom | Possible cause | Remediation |
|---|---|---|
| Collector fails to start | Invalid YAML structure or component missing from binary | Check distribution and validate |
| OTTL reports unknown function | Function absent in running version | Check OTTL version and function name |
| Statement errors on nil | Field not checked before use | Add `where` condition |
| Attribute unchanged | Wrong context or wrong path | Verify signal/context and field path |
| Only some services are normalized | Instrumentation emits inconsistent attributes | Inspect incoming data and conditions |
| Log body not redacted | Body is not a string or data lives in another key | Check body type and record structure |
| Backend missing dimensions | `keep_keys`/`delete_key` removed queried keys | Compare queries/dashboards against allowlist |
| Telemetry lost | `error_mode: propagate` or overly broad filter conditions | Check diagnostic logs and policies |
| Sensitive data still appears | Unredacted pipeline branch or value resides in body/resource | Audit all signals, contexts, and exporters |
| CPU spikes after transform | Expensive regex, parsing, or too many statements | Simplify and benchmark |

## 21. transform Processor Design Checklist

- [ ] Choose the right component ID and reference it in pipelines.
- [ ] Select the context matching the signal and target object.
- [ ] Verify field paths and data types before using them.
- [ ] Use `where` to handle nil fields or heterogeneous data.
- [ ] Use `set`/`delete_key`/`keep_keys` deliberately.
- [ ] Do not remove needed Resource, scope, or semantic attributes.
- [ ] Apply redaction on every export path.
- [ ] Pick an appropriate `error_mode` and monitor statement errors.
- [ ] Position transform properly relative to filter, routing, and batch.
- [ ] Evaluate CPU, memory, and payload size.
- [ ] Validate using the exact Collector distribution/version.
- [ ] Test data before/after transform across all pipeline branches.

## 22. Conclusion

The transform processor paired with OTTL enables transforming traces, metrics, and logs in the Collector using statements with contexts, paths, functions, and conditions. Context defines the target object; statements describe the modification; `where` scopes applicability; `error_mode` governs how pipelines react when statements fail.

Start from clear data objectives, choose the right context, guard against nil values and type mismatches, and position transform properly in the processor chain. Redaction must cover every export branch; metric name or attribute changes must be verified against dashboards and alerts. Validating with the exact Collector version and testing on representative data ensures OTTL normalizes telemetry without inadvertently losing critical information or breaking pipelines.
