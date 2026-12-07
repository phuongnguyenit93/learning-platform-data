# attributes Processor and resource Processor

OpenTelemetry Collector has two processors commonly used to normalize metadata: the **attributes processor** and the **resource processor**. Both add, update, or delete key-value pairs, but they operate on two different scopes.

- **attributes processor** modifies attributes attached to individual telemetry records: spans, span events, metric data points, and log records.
- **resource processor** modifies Resource attributes describing the entity emitting telemetry, such as a service, process, container, or host.

Distinguishing these two scopes correctly avoids placing per-request data onto an entire service, prevents corrupting service identity, and keeps metadata consistent across traces, metrics, and logs.

## 1. How Do Resource and Record Attributes Differ?

Every telemetry record can carry data at multiple levels. Resource describes the emitting source; attributes describe the specific event or measurement.

| Scope | Attached to | Examples |
| --- | --- | --- |
| Resource attributes | A telemetry emitting source | service.name, service.version, deployment.environment.name |
| Span attributes | An operation in a trace | http.request.method, payment.provider |
| Span event attributes | An event inside a span | exception.type, retry.attempt |
| Metric data point attributes | A time series / data point | http.route, response.status |
| Log record attributes | A log record | error.type, order.channel |

For example, service name and environment are usually Resource attributes because they describe the process or service emitting data. HTTP method, route, and payment outcome belong on the record because they vary per request or operation.

~~~mermaid
flowchart TD
    R[Resource: service.name, environment] --> S[Telemetry signal]
    S --> T[Span / Metric Data Point / LogRecord]
    T --> A[Record attributes: route, result, error]
    T --> B[Timestamp, body, value, span context]
~~~

Resource is attached to telemetry before records are exported. Many spans, metric data points, and log records from the same source can share the same Resource. Record attributes have a narrower scope and can vary from request to request.

## 2. What Does the attributes Processor Do?

The attributes processor edits telemetry record attributes in a Collector pipeline. It is suitable when normalizing key-value pairs, removing sensitive fields, renaming keys, or adding record-level metadata.

Common actions:

| Action | Behavior |
| --- | --- |
| insert | Adds the key only if it does not already exist |
| update | Updates the key only if it already exists |
| upsert | Inserts or updates the key |
| delete | Deletes the key |
| hash | Hashes the key's value as supported by the processor |

Some versions or configurations also support advanced actions such as extract or convert. Check the documentation for your exact Collector distribution/version before using those actions.

Example deleting sensitive header attributes and normalizing payment outcome:

~~~yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: payment.result
        value: accepted
        action: upsert
      - key: legacy.region
        action: delete
~~~

This processor acts on record attributes in the signals whose pipelines include it. It does not alter Resource attributes, log bodies, span names, or metric values.

## 3. What Does the resource Processor Do?

The resource processor edits Resource attributes. It is suitable for adding or normalizing emitting-source metadata such as namespace, environment, or cloud region.

Example:

~~~yaml
processors:
  resource/identity:
    attributes:
      - key: service.namespace
        value: commerce
        action: insert
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: cloud.region
        value: ap-southeast-1
        action: insert
~~~

Here, the processor inserts namespace and cloud region if absent, and sets environment to production. These attributes describe the telemetry source rather than an individual request.

The resource processor does not change span attributes, metric data point attributes, or log record attributes. To delete a field inside individual log records, use the attributes processor in the logs pipeline.

## 4. Choosing the Right Processor for the Question You Need to Answer

| Requirement | Appropriate processor | Scope |
| --- | --- | --- |
| Add deployment environment for a service | resource | Resource attributes |
| Normalize service namespace | resource | Resource attributes |
| Remove authorization header from spans | attributes | Span attributes |
| Normalize payment result on each span | attributes | Span attributes |
| Remove sensitive fields from log records | attributes | Log attributes |
| Add a dimension to metric data points | attributes | Metric attributes |
| Rename a request attribute | attributes | Record attributes |
| Attach cloud region to the emitting source | resource | Resource attributes |

A simple self-check: if the value answers "which service/instance did this telemetry come from?", it usually belongs on Resource. If it answers "what characterizes this specific request, span, measurement, or log?", it usually belongs on record attributes.

Do not use Resource to store request IDs, user IDs, order IDs, or per-request routes. These values do not describe the emitting source and can cause data to be tagged at the wrong scope.

## 5. Understanding insert, update, upsert, and delete

Four basic actions control how data is modified:

- **insert:** adds only when the key does not exist; keeps the existing value if already present.
- **update:** changes the value only when the key already exists; does not create a new key.
- **upsert:** always ensures the key has the specified value, whether it existed previously or not.
- **delete:** removes the key if present; no value needs to be declared.

Illustrative example:

~~~yaml
processors:
  attributes/normalize:
    actions:
      - key: deployment.zone
        value: zone-a
        action: insert
      - key: payment.status
        value: normalized
        action: update
      - key: telemetry.owner
        value: platform
        action: upsert
      - key: user.password
        action: delete
~~~

If the record already has `deployment.zone`, `insert` preserves the source value. If `payment.status` does not exist yet, `update` does not create it. `upsert` writes `platform` regardless of whether the key existed beforehand.

Choose actions according to data precedence:

- Use `insert` when you want to keep reliable metadata from the source and only fill in missing values.
- Use `update` when you only want to normalize a field that was already emitted.
- Use `upsert` when the Collector must enforce a uniform value.
- Use `delete` when a field is not allowed downstream or is no longer useful.

## 6. Adding or Normalizing Resource Attributes

Resource attributes are usually set in the SDK/Java Agent at the source. The Collector can supplement infrastructure metadata or apply shared normalization rules.

Example service identity fallback:

~~~yaml
processors:
  resource/fallback:
    attributes:
      - key: service.name
        value: unknown-service
        action: insert
      - key: deployment.environment.name
        value: staging
        action: insert
~~~

With `insert`, the existing `service.name` from the SDK is preserved; `unknown-service` is only added if the source did not provide that key. This is a fallback, not a replacement for configuring service name in the application.

If you use `upsert` for `service.name`, the Collector overwrites service identity from every source passing through that pipeline. That is only suitable when a pipeline serves a single service or has routing/matching conditions ensuring the value applies properly. On a gateway receiving telemetry from many services, do not set a fixed `service.name` via `upsert` across all data.

## 7. Normalizing Attributes for Traces

Example traces pipeline removing unneeded fields and normalizing a business attribute:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  attributes/trace-cleanup:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: payment.provider
        value: bank-a
        action: update
  resource/trace-resource:
    attributes:
      - key: deployment.environment.name
        value: production
        action: insert
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/trace-resource, attributes/trace-cleanup, batch]
      exporters: [debug]
~~~

The resource processor adds environment if the source did not provide it. The attributes processor only updates `payment.provider` if that key already exists and deletes the authorization attribute. Batch groups spans before forwarding.

Attribute names must match the actual emitted data. Semantic conventions may represent some headers as array-typed attributes; inspect actual payloads and the instrumentation version before writing deletion rules.

## 8. Normalizing Attributes for Metrics

The attributes processor can modify metric data point attributes. This is useful for renaming legacy dimensions, deleting unneeded labels, or normalizing values.

Example:

~~~yaml
processors:
  attributes/metric-dimensions:
    actions:
      - key: region
        value: ap-southeast-1
        action: upsert
      - key: customer.email
        action: delete
~~~

If you need to add metadata describing the service or instance across all metrics, use the resource processor instead of adding the same dimension to every data point.

Be cautious when deleting metric attributes. Attributes define distinct time series. Deleting a dimension can make previously distinct series identical; the backend or exporter may encounter duplicate series or altered aggregations. Test queries, aggregations, and cardinality before rolling out broadly.

## 9. Normalizing Attributes for Logs

Log record attributes hold structured data for searching and filtering. The attributes processor can remove sensitive fields or rename keys to follow shared conventions.

Example:

~~~yaml
processors:
  attributes/log-cleanup:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: user.password
        action: delete
      - key: error.category
        value: application
        action: upsert
~~~

This processor only affects record attributes. It does not automatically edit the log `Body`. If a secret is written directly in `Body`, deleting attributes will not remove that secret; handle it at the source or use a processor capable of modifying body contents if supported by your distribution.

Do not treat hashing a field as complete anonymization. For values with small domains such as email domains, area codes, or statuses, an observer can reverse them by trying possible values. Prefer avoiding unnecessary data and filtering at the source.

## 10. The Same Processor Can Be Used Across Multiple Pipelines

A component can be referenced in multiple pipelines if it supports the corresponding signals. Configuration must still clearly show where each processor is applied.

~~~yaml
processors:
  resource/common:
    attributes:
      - key: deployment.environment.name
        value: production
        action: insert
  attributes/remove-secrets:
    actions:
      - key: user.password
        action: delete
      - key: api.key
        action: delete
  batch:

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/common, attributes/remove-secrets, batch]
      exporters: [otlp/traces-backend]
    metrics:
      receivers: [otlp]
      processors: [resource/common, attributes/remove-secrets, batch]
      exporters: [otlp/metrics-backend]
    logs:
      receivers: [otlp]
      processors: [resource/common, attributes/remove-secrets, batch]
      exporters: [otlp/logs-backend]
~~~

This example illustrates referencing processors; exporters must be declared accordingly in a complete configuration. Before reusing a processor across multiple signals, confirm the actions and keys make sense for each data type. For example, `user.password` may appear in logs but not in metrics.

If each signal needs different policies, create separate component instances such as `attributes/traces`, `attributes/metrics`, and `attributes/logs` to avoid accidentally applying the same rule to unrelated data.

## 11. Processor Order in a Pipeline

The Collector executes processors in the order listed in the pipeline. Order can affect the final result.

Example:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/identity, attributes/sanitize, batch]
      exporters: [otlp/backend]
~~~

Meaning:

1. `memory_limiter` protects memory early in the pipeline.
2. `resource/identity` adds emitting-source metadata.
3. `attributes/sanitize` deletes or normalizes record attributes.
4. `batch` groups data before exporting.

If one processor needs to read a value before another processor deletes it, place the reading processor first. If you add a Resource attribute and use a downstream condition based on that Resource, the order must also ensure the data already exists.

No single fixed order fits every pipeline. Arrange processors according to data dependencies and processing goals.

## 12. Conditions and Pipeline Scope

A processor applies only to the signal pipeline in which it is declared. An attributes processor in the traces pipeline does not automatically run on logs or metrics.

To apply policies by service, namespace, or other conditions, combine processors with filters or routing mechanisms supported in your Collector distribution. Do not assume the resource processor automatically selects the right service when a gateway receives data from multiple applications.

When applying different rules per environment or service group:

- Split pipelines by receiver/exporter or appropriate routes.
- Use filter/routing processors supported by the distribution.
- Only use fixed `upsert` when data scope is already isolated.
- Inspect data after each branch to avoid applying policies to the wrong traffic.

## 13. Security and Sensitive Data

Both attributes and Resource can be exported to backends. They are not safe storage simply because they are called metadata.

Fields to consider removing or protecting:

- Authorization headers, access tokens, and API keys.
- Passwords, session cookies, and secrets.
- Emails, phone numbers, or personally identifiable information.
- Query strings containing tokens or private data.
- Business payloads unneeded for observability.

The attributes processor can delete or hash record attributes; the resource processor can delete or normalize Resource attributes. However, processors do not replace source-side data controls. If sensitive data resides in log `Body`, exception messages, or span event bodies, attribute rules will not cover those fields.

Prefer not emitting sensitive data from the application in the first place. Use the Collector as an additional defense layer, not the sole layer.

## 14. Cardinality and Backend Impact

Adding attributes to metrics can increase the number of time series. For example, adding `user.id` to every data point can cause series counts to grow with the number of users.

Resource attributes also distinguish emitting sources and can increase data groups if continuously changing values are used. Resource is suited for service, instance, cluster, or namespace; it is not suited for request IDs or user IDs.

When normalizing or deleting attributes:

- Identify which dimensions are actually needed for queries.
- Avoid adding per-request unique values to metrics.
- Do not delete a dimension if dashboards need to distinguish important groups.
- Verify whether the backend can handle series after a dimension is deleted.
- Monitor active series count and storage costs after changes.

## 15. Distinguishing Processors from SDK Configuration

Some metadata can be set in both the application and the Collector. Decide ownership layers to avoid conflicts.

| Metadata | Preferred location | Collector role |
| --- | --- | --- |
| service.name | SDK/Java Agent or application config | Provide fallback if missing; avoid wrong overwrites |
| service.version | SDK/Java Agent or deployment config | Can normalize when source omits it |
| deployment.environment.name | Deployment/SDK config | Can enrich based on agent/gateway environment |
| http.route | HTTP instrumentation at source | Can filter or normalize record attribute |
| payment.provider | Business instrumentation at source | Can rename keys or delete per policy |
| cloud.region | Resource detector or infrastructure | Can enrich if Collector knows the node/cluster |

Setting data at the source preserves accurate context as telemetry traverses multiple Collector tiers. Processors are suited for centralized normalization or adding metadata unknown to the source.

## 16. Testing Rules Before Broad Rollout

A processor change can affect traces, metrics, and logs simultaneously. Test each signal and compare data before and after.

Suggested procedure:

1. Create test payloads with clearly distinct Resource attributes and record attributes.
2. Send payloads through a staging pipeline.
3. Inspect Resource after the resource processor.
4. Inspect span/log/metric attributes after the attributes processor.
5. Confirm `Body`, span names, metric values, and timestamps were not altered unexpectedly.
6. Test `insert`/`update`/`upsert` actions when keys are both present and absent.
7. Verify sensitive keys have disappeared from every location requiring redaction.
8. Check cardinality and backend queries.
9. Deploy a canary, monitor for errors, and roll back if data is wrong.

You can use the debug exporter in test environments to inspect processor output. Do not use the debug exporter as a production backend without a clear operational reason.

## 17. Common Errors

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| `service.name` does not change | Used attributes processor while `service.name` lives on Resource | Use resource processor |
| Request attribute does not change | Used resource processor for a record attribute | Use attributes processor |
| Rule does not run | Processor declared but missing from pipeline | Add to the signal's `service.pipelines` |
| Source value overwritten | Used `upsert` instead of `insert` | Choose action based on data ownership |
| New key does not appear | Used `update` when key did not exist | Use `insert` or `upsert` |
| Secret still appears in logs | Secret resides in `Body` or another field | Filter at source or handle the actual field containing the data |
| Metric series spike/change unexpectedly | Adding or deleting dimensions changed series identity | Test cardinality and queries |
| Wrong metadata across multiple services | Static `upsert` on a shared gateway | Split pipelines or rely on source data |
| Processor not recognized | Collector binary lacks the component | Check distribution/version |
| Different results between traces and logs | Processor referenced in only one pipeline | Configure each signal separately |

## 18. Selection and Configuration Checklist

- [ ] Determine whether data belongs to Resource or record attributes.
- [ ] Use the resource processor for service/process/host metadata.
- [ ] Use the attributes processor for span, event, metric data point, and log record attributes.
- [ ] Choose `insert`, `update`, `upsert`, or `delete` according to data precedence.
- [ ] Do not overwrite service identity from multiple sources with a fixed value.
- [ ] Add the processor to the appropriate signal pipelines.
- [ ] Confirm processor order satisfies data dependencies.
- [ ] Verify actual keys and data types emitted by instrumentation.
- [ ] Do not assume the attributes processor modifies log `Body`.
- [ ] Remove secrets at the source and use processors as an extra defense layer.
- [ ] Assess cardinality when adding/deleting metric dimensions.
- [ ] Test results with the debug exporter or a staging backend.
- [ ] Verify your Collector distribution supports the actions used.
- [ ] Monitor data after rollout and keep a rollback plan.

The attributes processor and resource processor both normalize metadata, but at two different scopes. The resource processor describes the telemetry emitting source; the attributes processor describes individual spans, metric data points, or log records. Choosing the right processor, action, and pipeline helps the Collector clean data, add metadata, and maintain consistency across traces, metrics, and logs without corrupting service identity or unintentionally increasing cardinality.
