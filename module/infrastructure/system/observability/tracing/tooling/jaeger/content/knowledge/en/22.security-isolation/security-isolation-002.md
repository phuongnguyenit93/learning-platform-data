# Reducing Collected Data and Masking Sensitive Information Before Storage

Traces help reconstruct a request's path across multiple services, yet span attributes, events, and resource attributes can contain sensitive information. Common examples include access tokens in HTTP headers, login session cookies, user emails, query strings with personal data, SQL statements containing input values, or exception messages holding internal information.

Jaeger stores traces for search and incident investigation. Therefore, unnecessary data should be removed right at instrumentation or before entering storage. With Jaeger v2, the OpenTelemetry Collector-based pipeline allows using processors to delete, transform, or drop spans before the exporter. If Kafka sits in the middle, sanitization must happen before writing to the topic because Kafka is also a durable data store.

## 1. Principle of Reducing Data at the Source

The safest measure is not collecting sensitive data when there is no clear observability need. A processor can delete an attribute before storage, yet data already created can still appear temporarily in memory, queues, debug logs, or another pipeline.

Apply in order:

1. **Create only necessary span attributes:** keep information that helps classify service, operation, status, and dependencies.
2. **Do not record payloads:** avoid request/response bodies, cookies, authorization headers, passwords, and message contents.
3. **Normalize values:** use route templates instead of full URLs; use operation names instead of parameterized queries.
4. **Sanitize at ingress:** apply processors before the Kafka exporter or storage exporter.
5. **Inspect every path:** ensure no other receiver/pipeline sends raw data to storage.
6. **Limit access and retention:** reduce the number of people who can view traces and how long data is kept.

A useful trace usually only needs `service.name`, `deployment.environment.name`, span name, span kind, status, duration, and a few attributes with controlled cardinality. You do not need to store the entire request to know which service is slow or which dependency returned an error.

## 2. Identifying Sensitive Data in Telemetry

The following fields must be reviewed before enabling instrumentation or sending traces to Jaeger:

| Location | Example | Typically Appropriate Handling |
| --- | --- | --- |
| HTTP request headers | `authorization`, `cookie`, `proxy-authorization`, `x-api-key` | Do not capture; if already captured, delete before export |
| HTTP response headers | `set-cookie`, internal tokens or headers | Do not capture or delete |
| URL | Query string with email, token, account number | Keep only necessary scheme/host/route; delete query |
| Request/response body | Form contents, profiles, transaction payloads | Do not place in span attributes or events |
| Database | SQL statement with literals or bind values | Keep `db.system.name`, operation, and collection/table name when appropriate; avoid raw statements |
| User identity | Email, phone number, username, customer ID | Drop if not needed; use controlled pseudonymous IDs if correlation is required |
| Exception | Message, stack trace with paths or input data | Keep only exception type and status; sanitize message/stacktrace |
| Messaging | Message body, credential headers, tenant/customer data | Keep necessary destination and operation; drop payload |
| Resource attributes | Hostname, IP, cloud instance ID, tenant | Keep only fields needed for operations and authorization |

Not every attribute is sensitive in every system. Classify them based on organizational data policy, trace usage purpose, and personal identifiability. Values like `service.name` or `http.request.method` are generally useful and much lower risk than request bodies or access tokens.

## 3. Normalizing Instrumentation Before Export

Instrumentation determines what data gets put into spans. Configure the SDK or auto-instrumentation to capture only headers and attributes on an allowlist. Do not enable collecting all HTTP headers and rely on a processor to remove every sensitive field accurately.

For HTTP server spans:

- Keep route templates like `GET /orders/{orderId}` instead of actual URLs `/orders/839271?email=...`.
- Keep method, status code, and protocol when needed for analysis.
- Do not capture authorization, cookie, set-cookie, or API keys.
- Do not store request bodies, response bodies, or raw query strings.

For database spans:

- Keep the database system type, operation, and database/schema name if policy allows.
- Avoid recording SQL statements containing literals, bind parameters, or customer data.
- If the query type is needed, record a normalized operation such as `SELECT orders` instead of the verbatim SQL statement.

For exceptions:

- Keep exception type and error status.
- Inspect `exception.message` and `exception.stacktrace` before export.
- Do not put token contents, form data, or authentication credentials into error messages.

Renaming routes and reducing attributes at the source also helps control cardinality. Each URL with dynamic IDs or distinct query parameters can generate many operation/attribute values, increasing storage costs and making search results difficult to group.

## 4. Using the Attributes Processor to Delete Span Attributes

Jaeger v2 can use the OpenTelemetry Collector `attributes` processor in the traces pipeline. This processor performs actions on span attributes before the exporter sends the data onward.

Example deleting headers and fields that should not be stored:

~~~yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: http.response.header.set_cookie
        action: delete
      - key: http.request.header.proxy-authorization
        action: delete
      - key: http.request.header.x-api-key
        action: delete
      - key: url.query
        action: delete
      - key: db.statement
        action: delete
      - key: user.email
        action: delete
      - key: enduser.id
        action: delete
~~~

Attribute names must match the actual data emitted by the SDK or instrumentation. For HTTP headers captured under OpenTelemetry semantic conventions, names may take the form `http.request.header.<header-name>` and values may be string arrays. Inspect sample spans in a test environment to confirm the exact keys before applying.

`action: delete` removes the attribute from the span before forwarding. If you want to keep a field but replace it with a fixed value, use the processor's appropriate update action; do not overwrite with an empty string if that misleads readers into thinking the original value was empty.

## 5. Sanitizing Resource Attributes

Identifying information does not reside only on spans. Resource attributes describe the process or workload generating telemetry; they are commonly attached to every span of the service.

Use the `resource` processor to delete unnecessary fields:

~~~yaml
processors:
  resource/sanitize:
    attributes:
      - key: user.email
        action: delete
      - key: host.id
        action: delete
      - key: cloud.instance.id
        action: delete
      - key: process.command_line
        action: delete
~~~

Keep service-identifying fields necessary for querying, such as:

- `service.name`
- `service.namespace`
- `deployment.environment.name`

If the organization uses tenants or clusters to segregate data, keep only approved identifiers that contain no personal information. Do not delete `service.name` arbitrarily because Jaeger uses it to group services and find traces.

## 6. Handling Span Events and Exception Attributes

A span can contain events, links, and attributes outside the span-level attributes section. For instance, exception events often carry `exception.type`, `exception.message`, and `exception.stacktrace`. Deleting `exception.message` from span attributes does not necessarily delete the same key inside an event.

When instrumentation emits exception events, inspect all of:

- Span attributes.
- Attributes of each span event.
- Resource attributes.
- Span links and attributes attached to links if the application places data there.

OpenTelemetry Collector Contrib includes the `transform` processor with OTTL to transform telemetry contexts. Example deleting messages and stacktraces from exception events:

~~~yaml
processors:
  transform/sanitize-events:
    error_mode: ignore
    trace_statements:
      - context: spanevent
        statements:
          - 'delete_key(attributes, "exception.message")'
          - 'delete_key(attributes, "exception.stacktrace")'
~~~

Add this processor only if the deployed Jaeger/Collector distribution includes the `transform` component and supports the corresponding OTTL context. When strict data protection is required, do not let `error_mode: ignore` allow transform errors to be silently ignored without monitoring: inspect processor logs/metrics and consider failing the pipeline or blocking non-compliant data.

Another approach is to prevent instrumentation from generating messages/stacktraces with sensitive data in the first place. This avoids the data appearing in any intermediate queue or exporter.

## 7. Example OTLP Pipeline Sanitizing Before Writing to Storage

The following example illustrates a direct ingest path. Processors are declared in `service.pipelines.traces` in the exact order they must execute:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: http.response.header.set_cookie
        action: delete
      - key: url.query
        action: delete
      - key: db.statement
        action: delete

  resource/sanitize:
    attributes:
      - key: user.email
        action: delete
      - key: process.command_line
        action: delete

  filter/health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
        - 'attributes["http.route"] == "/ready"'

  batch: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - attributes/sanitize
        - resource/sanitize
        - filter/health
        - batch
      exporters: [jaeger_storage_exporter]
~~~

This is an illustrative pipeline excerpt; it must be combined with exporter and storage backend declarations for the deployment. Ordering matters: delete sensitive fields, drop unneeded spans, then batch and send to storage. `filter/health` drops spans with health-check routes from the pipeline; use it only if the organization does not need health-check traces for diagnosis.

In a real environment, confirm the processors are present in the Jaeger v2 distribution in use. Jaeger v2 is based on OpenTelemetry Collector, but the component list depends on the build. If a component is not registered, the process will error when loading the configuration.

## 8. Dropping Unnecessary Spans with the Filter Processor

Not every span needs to be stored. Health checks, readiness probes, background polling, or certain high-volume operations with little investigative value can be dropped before the exporter.

Example:

~~~yaml
processors:
  filter/noisy:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
        - 'attributes["http.route"] == "/ready"'
        - 'attributes["http.route"] == "/metrics"'
~~~

The filter processor uses the OpenTelemetry Transformation Language (OTTL). Conditions under `traces.span` are evaluated on each span; matching spans are dropped from the pipeline.

Do not drop spans based solely on service name if that service also handles business requests. Nor should you drop all error spans or high-duration spans to reduce costs: those are typically the most important data when investigating incidents.

When dropping a span in the middle of a trace, the trace tree can lose an intermediate link. If you only want to remove certain attributes, use the `attributes`/`transform` processor instead of `filter`. If you need to reduce whole traces probabilistically, use an intentional sampling policy and understand its impact on trace completeness.

## 9. Distinguishing Filtering, Sampling, and Redaction

The three mechanisms solve three different problems:

| Mechanism | Effect | Use When |
| --- | --- | --- |
| Redaction/attribute deletion | Keeps the span but removes sensitive values | The span has investigative value but contains fields that must be masked |
| Filtering | Drops spans or telemetry matching conditions | Data has no observability value or is prohibited from collection |
| Sampling | Keeps only a subset of traces per policy | Need to control trace volume and cost |

Sampling is not a measure for protecting sensitive data. Traces selected to be kept can still contain tokens, emails, or request payloads. Sanitize data before sampling and before any intermediate storage.

Tail sampling may need to hold spans in memory to decide based on error status or latency; consequently, sensitive data has already entered the collector before sampling makes a decision. Do not use sampling as an information-masking layer.

## 10. Should Identifiers Be Hashed or Replaced?

The attributes processor supports a `hash` action for certain value transformation needs. Hashing can preserve the ability to compare the same value across multiple traces, yet it does not automatically render data anonymous.

For example, emails or phone numbers have a small value space and can be guessed by hashing a candidate list. If you need to correlate events without storing the original identifier, prefer tokenization or keyed HMAC controlled by the application/service, with key management and rotation processes.

Do not hash:

- Passwords, access tokens, refresh tokens, or API keys for the purpose of "safe storage."
- Secret data that traces do not need to use.
- Identifiers that can be inferred back via a small dictionary without proper safeguards.

If correlation is not needed, deleting the field is simpler and lower risk. If correlation is needed, use a well-designed pseudonymous identifier and evaluate re-identification risk.

## 11. Sanitizing Before Kafka and Intermediate Queues

In a Collector → Kafka → Jaeger Ingester architecture, Kafka stores records in logs according to retention. If sanitization occurs only at the ingester, raw data has already been persisted in the Kafka topic.

~~~text
Application
   |
   | OTLP
   v
OpenTelemetry Collector
   |
   +--> attributes/resource/transform sanitize
   |
   +--> filter or policy-based sampling
   |
   v
Kafka topic (sanitized)
   |
   v
Jaeger Ingester
   |
   +--> additional verification/sanitization
   |
   v
Jaeger storage
~~~

Place the sanitizer before the Kafka exporter so the topic does not receive sensitive data. An additional check layer can be applied at the ingester as defense in depth, especially when the topic has multiple producers or can receive records from another pipeline.

If the Collector and Jaeger run in the same process, identify precisely which pipeline exports to Kafka and which writes directly to storage. Every outbound path must be checked; one clean pipeline does not protect another pipeline.

## 12. Verifying Data After Sanitization

Do not merely confirm that the configuration loads successfully. Create test traces with synthetic sensitive values and inspect at every point:

1. Create a span with mock authorization header, cookie, URL query, database statement, and exception message.
2. Send the trace via OTLP.
3. Inspect the output after the sanitizer using an appropriate debug exporter in a lab environment.
4. If Kafka is present, read a record in the test topic to confirm the data was sanitized before being written.
5. Write the span to storage and retrieve the trace via Jaeger Query.
6. Inspect span attributes, resource attributes, events, and links.
7. Confirm retained fields are still sufficient to search by service, operation, status, and route.
8. Send another valid span to confirm processors did not accidentally delete necessary operational data.

Use only synthetic data in tests. Never create traces containing real tokens or personal information to test redaction capability.

## 13. Handling Data Already Stored Before a New Policy

Adding a processor affects only telemetry passing through the pipeline after the configuration is applied. Traces already stored in Elasticsearch/OpenSearch, Kafka, archives, or backups are not cleaned automatically.

If sensitive data is found to already exist:

- Identify the backends, indices, topics, archives, and backups containing the data.
- Assess the scope and retention duration.
- Restrict access immediately while planning remediation.
- Apply deletion, reindex, or purge procedures according to backend capabilities and retention requirements.
- Check snapshots/backups and data copies per organizational policy.
- Document remediation results and verify with sample queries.

Do not delete an entire index or Kafka topic solely to remove one attribute without evaluating the impact on valid traces. Reindexing must also account for old source data potentially remaining in snapshots or topic retention.

## 14. Restricting Access and Operational Logs

Redaction before storage is one layer of protection; it does not replace access control. The Query API and Jaeger UI can display all stored attributes, so:

- Restrict who can access the Query service.
- Use TLS and authentication at the appropriate ingress/gateway.
- Separate storage administration permissions from trace viewing permissions.
- Restrict debug logs containing OTLP payloads or bulk requests.
- Do not write credentials in YAML, ConfigMaps, or command lines.
- Protect Kafka topics, dead-letter topics, archives, and backups similarly to trace storage.

In particular, processors can log transformation errors or attribute values depending on configuration. Check log levels and debug exporters before enabling in production to prevent sensitive data from being copied into system logs.

## 15. Deployment Checklist

- [ ] Identified types of sensitive data that can appear in spans, events, links, and resources.
- [ ] SDK/auto-instrumentation captures only necessary headers/attributes.
- [ ] Do not collect request/response bodies, credentials, or unnecessary payloads.
- [ ] `attributes` processor removes sensitive span attributes.
- [ ] `resource` processor handles Resource attributes that should not be stored.
- [ ] Exception event attributes have been inspected and sanitized.
- [ ] Filters drop only spans with clear policy; do not drop critical error spans.
- [ ] Sanitizers run before the Kafka exporter and storage exporter.
- [ ] All traces pipelines and ingress paths enforce the policy.
- [ ] Test traces confirm sensitive data does not appear in Kafka/storage.
- [ ] Query UI/API, logs, archives, and backups have appropriate access controls/retention.
- [ ] Have a plan for handling previously stored sensitive data.

## 16. Hands-On Lab

Deploy Jaeger v2 with an OTLP receiver and a test storage backend. Create a demo application sending spans with synthetic attributes:

- `http.request.header.authorization`
- `http.request.header.cookie`
- `url.query`
- `db.statement`
- `user.email`
- `http.route`
- `http.response.status_code`

Steps:

1. Record a trace without a sanitizer and observe the attributes in the lab environment.
2. Add `attributes/sanitize` to delete authorization, cookie, URL query, SQL statement, and email.
3. Add `resource/sanitize` to remove unnecessary Resource attributes.
4. If instrumentation creates exception events, use the transform processor or modify the source to drop sensitive messages/stacktraces.
5. Add a filter for `/health` and confirm only spans belonging to that route are dropped.
6. Send a business request with an error to confirm error spans are still retained.
7. If Kafka is used, read records from the topic to confirm data is clean before being persisted in the log.
8. Query the trace via Jaeger UI/API and confirm useful attributes remain.
9. Try sending a new key containing a synthetic sensitive value to test whether the allowlist/denylist policy covers it.
10. Document backends, queues, and backups that would require remediation if old data were found already stored.

Learners complete the lab when they can explain why data must be reduced at the source, configure processors for span and resource attributes, distinguish filtering from sampling, sanitize before Kafka, and verify sensitive data does not reach storage.

## 17. References

- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): configuring OpenTelemetry Collector pipelines in Jaeger v2.
- [OpenTelemetry Collector – Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor): deleting, updating, hashing, and managing span attributes.
- [OpenTelemetry Collector – Resource Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/resourceprocessor): transforming Resource attributes.
- [OpenTelemetry Collector – Filter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor): dropping telemetry by OTTL conditions.
- [OpenTelemetry Collector – Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor): OTTL for span, event, and resource contexts.
- [OpenTelemetry – HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): HTTP attribute names and instrumentation conventions.
- [OpenTelemetry – Database Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/db/): attributes for database spans and data considerations when collecting.
- [OpenTelemetry – Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): guidelines for handling sensitive data in telemetry.
