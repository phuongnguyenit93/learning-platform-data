# Adding, Modifying, and Deleting Attributes with the Right Processor

Traces received from applications often need normalization before storage. A service might emit inconsistent environment names, legacy instrumentation might still produce deprecated attribute keys, or spans might contain sensitive headers that must not be stored. In Jaeger v2, OpenTelemetry Collector processors can add, update, normalize, or strip attributes right inside the trace pipeline before the exporter sends data to storage.

Choosing the right processor depends on where the attribute is attached. Resource attributes describe the service or instance emitting telemetry; span attributes describe an operation; event attributes describe an event within a span. The `resource` processor fits changes to Resources, `attributes` handles span attributes via straightforward actions, and `transform` uses OpenTelemetry Transformation Language (OTTL) when conditional rules or more complex logic are needed.

## 1. Where Are Attributes Processed in the Pipeline?

A trace pipeline in the OpenTelemetry Collector comprises receivers, processors, and exporters. The receiver ingests OTLP; processors handle data in declared order; the exporter forwards traces to the backend. Because Jaeger v2 is built on the Collector, adding or removing attributes happens inside the pipeline prior to the storage step.

```mermaid
flowchart LR
    A["Application / OTLP"] --> B["Receiver"]
    B --> C["Resource processor"]
    C --> D["Attributes processor"]
    D --> E["Transform processor"]
    E --> F["Batch processor"]
    F --> G["Jaeger storage exporter"]
    G --> H["Trace storage"]
    H --> I["Jaeger Query / UI"]
```

Each attribute type has its own scope:

| Location | Examples | Appropriate Processor |
|---|---|---|
| Resource attributes | `service.name`, `service.version`, `deployment.environment.name` | `resource` or `transform` in the resource context |
| Span attributes | `http.route`, `http.response.status_code`, `app.retry.count` | `attributes` or `transform` in the span context |
| Span event attributes | Details of an event inside a span | `attributes` or `transform` with the span event context |
| Attributes needing conditions or complex transformations | Conditional key renaming, value normalization, deleting source key after transfer | `transform` with OTTL |

Do not pick a processor solely because its name sounds fitting. Determine whether the attribute lives on the Resource or on the Span first. To normalize a service's environment, edit the Resource. To delete an authorization header from individual spans, edit span attributes. To create an attribute only when a source field exists, use conditional OTTL.

## 2. Distinguishing `resource`, `attributes`, and `transform` Processors

### Resource processor

The `resource` processor modifies Resource attributes. It is well-suited for adding or standardizing telemetry source identity, such as deployment environment, service namespace, or a platform-managed label.

Example:

```yaml
processors:
  resource/standardize:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: insert
```

`upsert` inserts the key if missing and updates it if present. `insert` adds the key only when absent, thus avoiding overwriting application-provided values. In multi-service or multi-environment setups, do not hardcode a static value across all Resources if the Collector receives traffic from multiple sources. Static values are only appropriate when the pipeline genuinely represents a single known environment or service scope.

### Attributes processor

The `attributes` processor executes straightforward actions on span or event attributes, such as adding keys, updating values, deleting fields, or hashing values. It is a readable choice when rules can be expressed as a list of actions.

Example deleting sensitive headers and normalizing an application attribute:

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: app.legacy.route
        action: delete
      - key: app.release.channel
        value: stable
        action: upsert
```

Actions in the list execute in order. If multiple actions affect the same key, order can alter the final result. Keep action lists short, clear in purpose, and free of conflicting actions.

### Transform processor

The `transform` processor uses OTTL to write conditional rules or manipulate multiple fields. It fits cases requiring source-value inspection, restructuring attributes, conditional normalization, or handling Resources, spans, and events in one processor.

Example: if a span lacks `http.route` but has a custom route template, copy the value to the standard key and delete the old key:

```yaml
processors:
  transform/normalize:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["http.route"], attributes["app.route_template"]) where attributes["http.route"] == nil and attributes["app.route_template"] != nil
          - delete_key(attributes, "app.route_template")
```

The condition avoids overwriting an existing `http.route`. After copying, the statement deletes the custom field so the stored schema retains only the standard key. With `error_mode: ignore`, statement errors are ignored so processing continues; monitor Collector logs and metrics to spot OTTL rules not applying as expected. Where strict guarantees are required, choose an appropriate error handling mode instead of silently ignoring failures.

## 3. Common Actions of the Attributes Processor

Common actions:

| Action | Behavior | Use Case |
|---|---|---|
| `insert` | Inserts key if key does not exist | Adding default labels without overwriting source data |
| `update` | Changes value only if key already exists | Normalizing fields created by instrumentation |
| `upsert` | Inserts if missing or updates if present | Applying standard values to all matching spans |
| `delete` | Deletes key | Removing deprecated or sensitive attributes |
| `hash` | Hashes attribute value | Reducing direct visibility of an identifier in certain scenarios |
| `extract` | Extracts attributes from a string via regular expression | Splitting subfields out of a text attribute |
| `convert` | Converts data type to a supported type | Standardizing attribute data types |

Not every action applies to all data types or component versions. Check the documentation for the Collector version packaged in Jaeger v2 to confirm supported actions and configuration fields. For instance, type conversion fails when a value cannot be converted; check logs or metrics to see whether data was skipped.

Hashing is not equivalent to deletion or complete anonymization. Hashed values can still allow linking requests, guessing original values over small domains, or creating privacy risks. Do not use `hash` to make tokens, passwords, or personal data safe. For secrets, prefer deleting them before export to storage.

## 4. Choosing the Right Processor for Your Goal

| Goal | Recommended Processor | Example |
|---|---|---|
| Add environment to Resource | `resource` | `deployment.environment.name=production` |
| Add namespace if missing | `resource` | `service.namespace=commerce` with action `insert` |
| Strip tokens or cookies from spans | `attributes` | Delete authorization/cookie headers |
| Standardize release label on spans | `attributes` | Upsert `app.release.channel` |
| Rename route only when standard field is missing | `transform` | OTTL condition on `http.route` |
| Move data from legacy key to new key then delete legacy key | `transform` | Set new field, then `delete_key` old field |
| Apply different rules depending on value or span type | `transform` | OTTL conditions using attributes and span context |

When an operation can be accomplished with simple actions, `attributes` or `resource` is usually easier to operate. Use `transform` when conditional expressions or multi-step logic are truly needed. Overly complex configurations increase reading, testing, and troubleshooting overhead.

A given attribute should be modified at a single layer with clear ownership. If the SDK, edge Collector, and gateway all overwrite `deployment.environment.name`, operators struggle to determine which source sets the final value. Agree on a source of truth: the SDK can provide service identity and version; the Kubernetes Collector adds pod metadata; the gateway can standardize organization-managed fields.

## 5. Combining Multiple Processors in a Jaeger v2 Pipeline

The example below illustrates wiring processors into a traces pipeline. `jaeger_storage_exporter` is assumed to be configured to write to the corresponding Jaeger v2 backend; extensions and storage backends are declared in the deployment's storage configuration section.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512

  resource/standardize:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: insert

  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: app.legacy.route
        action: delete

  transform/normalize:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["http.route"], attributes["app.route_template"]) where attributes["http.route"] == nil and attributes["app.route_template"] != nil
          - delete_key(attributes, "app.route_template")

  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/standardize
        - attributes/sanitize
        - transform/normalize
        - batch
      exporters: [jaeger_storage_exporter]
```

The key aspect is the processor order in `service.pipelines.traces.processors`:

1. `memory_limiter` controls memory as load climbs.
2. `resource/standardize` adds or normalizes Resource attributes.
3. `attributes/sanitize` deletes span fields not permitted for storage.
4. `transform/normalize` transforms attributes conditionally.
5. `batch` groups data before export.

The Collector executes processors in pipeline order. Merely declaring a processor in the `processors` section does not run it; the exact instance name must be referenced in the pipeline. Names like `attributes/sanitize` or `resource/standardize` consist of component type and instance name. If you rename an instance, update the pipeline accordingly.

If the pipeline also contains filter or sampling processors, place them after the attributes required by filter/sampling conditions have been normalized. If a sampling policy depends on `app.release.channel` but that field is added only after the sampler, the sampling decision will not see that value. For tail sampling, also ensure all spans of the same trace are routed to the same sampler.

## 6. Adding Attributes Safely

Adding attributes helps querying and analysis when source data lacks context. However, do not automatically stamp a static value onto every span if it does not apply to every request.

For example, adding a release channel label to all spans in a pipeline only makes sense if that pipeline receives telemetry exclusively from the canary group. If a gateway receives data from both stable and canary deployments, stamping `app.release.channel=stable` at the gateway corrupts canary data. In that case, let the application or Resource detector supply the real value, or split pipelines by authenticated source.

Similarly, `deployment.environment.name` should reflect the workload's environment. A central gateway receiving traces from multiple clusters should not upsert every Resource to `production`. You can add metadata at Collectors closer to the source, or use conditional processors based on verified labels.

When adding a new attribute, determine:

- Does the name match an existing Semantic Convention?
- Is the attribute on Resource, span, or event?
- Are the data type and value domain stable?
- Where is the value obtained, and is it trustworthy?
- Does it increase cardinality or expose sensitive information?
- Does the backend need to index this field for querying?

Prefer standard OpenTelemetry names when a convention exists. For custom attributes, use a dedicated namespace such as `app.*`, documenting definitions and data types so services do not invent conflicting variants with the same meaning.

## 7. Modifying and Renaming Attributes Safely

When renaming an attribute, you may need to copy the value from the old key to the new key, verify the new key is populated, and then delete the old key. If source data can be absent or the new key already exists, add conditions to avoid unintended overwrites.

The OTTL example earlier only moves `app.route_template` when `http.route` does not yet exist. That approach preserves standard values provided by instrumentation. Without the condition, the transform could overwrite the standard route with a stale or inaccurate value.

For major schema changes, roll out in phases:

1. Add the new field at the source or in the processor.
2. During transition, keep the old field if existing dashboards or queries still depend on it.
3. Verify new traces carry the standard field with the expected type and value.
4. Update queries, dashboards, and investigation runbooks to the new field.
5. Delete the old field once no consumers depend on it.

Do not rename or delete `service.name` arbitrarily. It is a critical Resource attribute used by Jaeger to classify services and build the service list. If service names must be standardized, establish a compatibility plan for historical queries, dashboards, and dependent tools.

## 8. Deleting Sensitive Attributes and Controlling Data

Processors are a useful layer for stripping data that should not enter trace storage. For example, authorization headers, cookies, query parameters containing tokens, or sensitive business attributes can appear via auto-instrumentation. Identify the actual keys generated by the instrumentation version in use and delete those exact fields.

The `attributes/sanitize` example deletes two specific header fields. In practice, HTTP attribute names can depend on Semantic Conventions and instrumentation versions. Inspect a test trace to confirm key names before enforcing policy. If you need to delete multiple keys by pattern or condition, use `transform` with OTTL or filters depending on Collector version capabilities.

Strip sensitive data as early as possible in the pipeline, before exporting to the backend or forwarding to another Collector tier. If sensitive data has already been forwarded through a gateway or stored in an upstream queue, deleting it at the Jaeger v2 backend cannot recall copies already sent. In multi-tier architectures, enforce sanitization at the first boundary where the data appears.

Do not treat hashing, masking, or renaming as absolute protection. Tokens and secrets must be removed; personal data must be handled according to privacy, retention, and access policies. Also restrict access to configurations and debug endpoints because they can expose data before processors strip it.

## 9. Diagnosing When a Processor Does Not Modify Data as Expected

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Attribute is not added | Processor not wired into pipeline, `insert` action encountered existing key, or wrong key name | Check pipeline and action |
| Old value remains | Used `insert` instead of `update`/`upsert`, or processor did not run | Verify action and order |
| Attribute overwritten unintentionally | Used `upsert` with static value across multiple sources | Check pipeline scope and data sources |
| Resource unchanged while span attribute changed | Used `attributes` processor for Resource or wrong OTTL context | Use `resource` processor or `resource` context |
| OTTL did not migrate field | Incorrect condition, wrong key name, or incompatible data type | Check input data and transform errors |
| Trace disappears after adding processor | Misconfigured filter/sampling, processing error, or exporter pipeline disconnected | Check logs, metrics, processor order, and exporter |
| Sensitive header still visible | Wrong attribute name, field located in event, or data exported before sanitize tier | Inspect actual span/events and processor placement |
| Pipeline fails to start | Component absent from Jaeger v2 distribution or invalid config schema | Read startup errors and confirm packaged components |

To debug, send a test trace carrying easily recognizable attributes. Compare data before and after each processor using the debug exporter or observation tools supported by your build. If enabling the debug exporter in test environments, ensure tokens or sensitive data are not printed to logs.

Inspect Collector startup logs to catch unsupported components or schema errors. Once the pipeline runs, monitor spans received, spans exported, processor errors, dropped spans, queues, and latency. If the trace still exists but an attribute is missing, focus on processors and contexts. If entire traces vanish, check filters, sampling, exporters, and storage.

## 10. Process for Rolling Out Processor Changes

An attribute change can affect every trace passing through the pipeline, so roll it out with control:

1. **Inspect source data:** capture a sample trace and check Resource, span, events, and actual data types.
2. **Choose the processor:** use `resource` for Resource attributes, `attributes` for simple actions, and `transform` for conditional logic.
3. **Write minimal rules:** add or remove only required keys; avoid changing unrelated fields in the same change.
4. **Verify components:** confirm the processor and OTTL version exist in the Jaeger v2 image or Collector distribution.
5. **Test the pipeline:** run a test trace and compare before/after; inspect normal spans, error spans, and events if present.
6. **Deploy incrementally:** update staging first, then roll out to production within an appropriate scope.
7. **Monitor results:** watch logs, metrics, queues, dropped spans, and queryability of modified fields.
8. **Prepare rollback:** keep the pre-change configuration and know how to restore it if the processor drops data or breaks queries.

Remember that processor configurations only affect telemetry passing through the pipeline after the configuration takes effect. Traces already stored in the backend are not retroactively updated when processors change. Modifying historical data requires a separate backend migration or processing job; Collector processors cannot alter already written data.

## 11. Production Readiness Checklist for Processors

- Confirmed whether the attribute lives on Resource, span, or event.
- Selected the right `resource`, `attributes`, or `transform` processor based on scope and complexity.
- Actions `insert`, `update`, `upsert`, and `delete` match intended semantics.
- OTTL rules have clear conditions and deliberate error handling.
- Processors are wired into the right traces pipeline in the right order.
- Components and schemas exist in the deployed Jaeger v2 distribution.
- Sensitive attributes are deleted before data leaves controlled boundaries.
- Not overwriting `service.name`, version, or environment with out-of-scope static values.
- Tested normal traces, error traces, and cases with missing source attributes.
- Monitoring logs, metrics, dropped spans, exporters, and queryability post-rollout.
- Rollback configuration and updated schema documentation ready for dashboards, queries, and ops teams.

In Jaeger v2, processors are where trace data gets normalized before storage and querying. Choosing `resource` for source identity, `attributes` for simple span actions, and `transform` for conditional OTTL rules keeps pipelines readable and controllable. By placing processors in the right spot, in the right order, and verifying outputs before export, operators can enrich context, strip unnecessary data, and maintain a consistent trace schema across services.
