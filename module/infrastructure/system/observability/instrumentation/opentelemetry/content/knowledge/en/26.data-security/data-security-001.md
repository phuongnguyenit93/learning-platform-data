# Classifying Information Allowed to Be Recorded and Transmitted

Telemetry helps diagnose systems, but every span, metric data point, and log record is also a copy of data created while the application is running. URLs can contain emails or session tokens; HTTP headers can contain access tokens; SQL queries can contain customer values; exception messages can push request content into logs; metric labels can expose personal identifiers and create very high cardinality. When telemetry is sent from Java/Spring Boot to the Collector and then to multiple backends, the data may pass through additional network zones, queues, storage files, and access groups.

Therefore, before instrumenting an operation, you need to decide **which information is allowed to be recorded, which information may only be recorded after transformation, and which information must never be put into telemetry**. This decision must apply consistently to traces, metrics, logs, Resource attributes, baggage, and all export paths. Do not wait until the Collector to handle all sensitive data: preventing data from being created at the source is the most effective measure.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Data Security chapter. The content guides building data classification, allowlists/denylists for telemetry, identifying personal information and secrets, data minimization in Java/Spring Boot, masking/deletion at the Collector, protecting transport and backends, and leak testing using synthetic data.

## 1. Why Does Telemetry Need a Data Policy?

Telemetry is often sent automatically and appears in more places than the original business data. A single request can generate server spans, client spans, database spans, log records, and metric measurements. Records may be batched, retried, stored in queues, routed through a Collector gateway, and replicated to multiple backends.

~~~mermaid
flowchart LR
    A["Java / Spring Boot"] --> B["SDK / Java agent"]
    B --> C["OTLP network"]
    C --> D["Collector receiver"]
    D --> E["Processors / queues"]
    E --> F["Trace backend"]
    E --> G["Metrics backend"]
    E --> H["Log backend"]
    I["Data policy"] -.-> A
    I -.-> B
    I -.-> D
    I -.-> F
~~~

A sensitive field recorded in a span can continue to appear in:
- Logs created within the same Context.
- Span events or exception stack traces.
- Collector debug output.
- Persistent sending queues.
- Backend indexes, search results, or alert notifications.
- Exports or archives retained longer than the original data.

Simply deleting data in a dashboard does not mean the data has been removed from queues, storage, or other copies. The policy must define points of collection, transformation, transmission, storage, access, and retention duration.

### 1.1 Goals of Classification

A good policy must balance three requirements:

1. **Security and privacy:** do not collect unnecessary data, secrets, or restricted data.
2. **Diagnostic capability:** retain sufficient fields to identify the service, operation, errors, latency, and trace relationships.
3. **Operability:** structured data, appropriate cardinality, easy searchability, and no backend overload.

Recording as much as possible should not be treated as a way to improve observability. Good telemetry is telemetry that is useful for operational questions and has a controlled data scope.

## 2. Classifying Data Before Instrumenting

Four internal classification levels can be used as a starting point. Organizations need to adapt the names and criteria according to their security policies.

| Level | Examples | Telemetry Rule |
|---|---|---|
| Public | Public service name, published release version, route template without identifiers | May be recorded if needed for operations |
| Internal | Internal component name, operation name, environment, technical status | Only send to approved telemetry systems |
| Confidential | Email, phone number, user/tenant ID, order ID, customer info, proprietary business data | Do not record by default; only use minimized/pseudonymized forms when purposeful and approved |
| Restricted / Secret | Password, access token, refresh token, private key, session cookie, API key, payment card data, authentication credentials | Do not record or transmit in telemetry |

This table is an illustrative model. A field may belong to a different level depending on context, industry, contracts, and organizational policy. For example, an internal service name may be considered Internal; an IP address may be protected data depending on the environment and applicable regulations.

### 2.1 Classify by Context, Not Only by Field Name

Field names do not always indicate sensitivity level. `customer_reference` may be a harmless internal code in a test system, but it can identify a customer in production. `url.path` may be just a route template, yet it can also contain an email or account number if the application embeds values into the path.

Questions to ask:
- Does the value identify an individual or organization?
- Can the value be used to access an account or perform an action?
- Can business, financial, health, or location data be inferred from it?
- Can the value be linked to a person when combined with other fields?
- Does the telemetry consumer truly need the full value for diagnosis?

Classify based on identifiability and the impact of data exposure, not solely on attribute names.

### 2.2 Distinguish Technical Identifiers from Business Identifiers

Some identifiers are necessary for observability:
- Trace ID and Span ID link operations within a trace.
- `service.name` identifies the service.
- `service.instance.id` identifies an instance.
- `http.route` describes the route template.
- Operation name describes the technical operation.

Business identifiers such as user ID, email, order ID, account number, or session ID can create links to an individual or transaction. Record them only when there is a clear purpose, policy basis, and appropriate minimization. Do not use them as metric labels.

## 3. Data Commonly Appearing in Traces, Metrics, and Logs

The same data can appear across multiple signals. Inventory must be done by location, not only by signal type.

| Telemetry Location | Data That May Be Exposed | Default Policy to Consider |
|---|---|---|
| HTTP URL | Query token, email, order ID, search term | Record route template; strip or mask sensitive query params |
| HTTP headers | Authorization, Cookie, API key, session ID | Do not capture secret headers |
| Span attributes | User ID, tenant ID, request/response fields | Allowlist technical attributes |
| Span events | Exception, validation details, payload fragments | Keep only sanitized error information |
| Database spans | SQL literals, bind values, table/tenant names | Record normalized operation/summary |
| Log body | Request body, password, email, token, stack trace | Do not log payload; sanitize message |
| Log attributes | MDC, correlation IDs, user context | Allowlist and classify each key |
| Resource | Hostname, pod name, cloud/account metadata | Use only necessary operational identity |
| Metric dimensions | User ID, order ID, session ID | Do not use high-cardinality identifiers |
| Baggage | Context values propagated across service boundaries | Propagate only allowlisted keys/values |
| Exception | Message, SQL, URL, file path, input values | Strip input data and secrets |

### 3.1 URLs and Routes

Full URLs can contain sensitive data in both path and query:

~~~text
https://shop.internal/orders/ORD-731?email=person@example.invalid&token=CANARY_SECRET
~~~

Instead of recording the raw URL, it is usually better to record:
- HTTP method.
- Route template such as `/orders/{orderId}`.
- Response status code.
- Server address or peer service if needed.
- Selected query parameters, if truly necessary.

Do not assume the route template is always generated correctly by the framework. If the application builds spans manually, use the route template instead of the path with real values substituted.

### 3.2 HTTP Headers

Headers typically not permitted to be recorded verbatim:
- `Authorization`
- `Cookie` and `Set-Cookie`
- Headers containing API keys or session tokens.
- Headers containing email, phone number, or identifying information.
- Internal headers containing credentials or signed requests.

If header diagnosis is needed, record a status attribute such as `auth.scheme=Bearer` or `request.has_authorization=true`, not the credential. Only capture approved headers using an explicit allowlist.

### 3.3 Database Statements

Database spans help identify the database system, operation, and execution time. SQL statements may contain literal values or business information:

~~~sql
SELECT * FROM customer
WHERE email = 'person@example.invalid'
  AND account_number = '0000123456'
~~~

Do not record the full statement if it may contain real data. Prefer the database system, operation name, query summary, or a statement with literal values stripped according to instrumentation capabilities. Do not put bind parameters into span attributes or logs.

### 3.4 Logs and Exceptions

Log bodies and exception messages are often hard-to-spot leak vectors because they can contain free-form content. Dangerous examples include:
- "Login failed for person@example.invalid".
- "Invalid password: ...".
- "Request payload: {...}".
- SQL exceptions with query literals.
- Stack traces with URLs or file paths containing data.
- Validation errors reflecting raw user input values.

Replace them with useful but less sensitive information: error category, operation, status code, exception type, and standardized messages.

## 4. Building Allowlists and Denylists

An allowlist specifies which fields are permitted to be recorded; a denylist specifies which fields or patterns must be removed. For sensitive data, both approaches should be combined:
- Allowlists for well-structured and tightly controllable sources.
- Denylists to block known sensitive keys such as token, password, cookie.
- Source-side prevention so secret data is never generated in the first place.

Example allowlist for HTTP spans:

| Attribute | Allowed? | Condition |
|---|---|---|
| `http.request.method` | Yes | Standard enum value |
| `http.route` | Yes | Route template, no real IDs |
| `http.response.status_code` | Yes | Status number |
| `server.address` | Conditional | Allowed internal host |
| `url.full` | Restricted | Only when query/path are sanitized |
| `user.email` | No by default | Only with approval and specific purpose |
| `http.request.header.authorization` | No | Secret |
| `http.request.header.cookie` | No | Session credential |
| `db.statement` | Restricted | Must strip literal/bind values |

### 4.1 Do Not Rely on a Denylist Alone

Denylists can miss new key names or data embedded inside a free-form string. For example, a regex blocking the key `password` will not catch a secret inside `message`, `error.description`, or `url.full`.

Therefore:
- Control inputs at instrumentation.
- Capture only allowed headers.
- Use route templates.
- Do not record request/response bodies.
- Standardize exception messages.
- Verify output using canaries.
- Use the Collector as an additional defense layer.

### 4.2 Rules for Each Field

For each attribute planned to be recorded, maintain metadata:
- Key name and signal/context.
- Operational purpose.
- Data classification.
- Value source.
- Whether it needs to be kept verbatim.
- Whether it needs to be masked/hashed/dropped.
- Expected cardinality.
- Backends/tenants allowed to receive it.
- Retention and responsible owner.

This catalog helps review instrumentation changes and prevents a new library from automatically adding sensitive fields.

## 5. Data Minimization Directly in Java/Spring Boot

The most important principle is to generate telemetry containing only necessary information. The Collector cannot guarantee removing data everywhere if it has already been written to application logs, debug output, or another pipeline.

Safer manual instrumentation example:

~~~java
Span span = tracer.spanBuilder("orders.lookup").startSpan();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("http.request.method", "GET");
    span.setAttribute("http.route", "/orders/{orderId}");
    span.setAttribute("http.response.status_code", 200);
    span.setAttribute("order.lookup.result", "found");

    orderService.lookup(orderId);
} catch (RuntimeException error) {
    span.setAttribute("error.type", error.getClass().getSimpleName());
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

The example only records operation, route template, status, and error type. It does not record `orderId`, request body, email, or exception message. In real code, record exceptions according to a sanitized policy and manage span lifecycle appropriately.

### 5.1 Do Not Log Request Bodies for "Temporary Debugging"

Logging full request/response bodies usually carries high risk:
- Payloads can contain passwords or payment data.
- Schema changes cause new sensitive fields to appear.
- Logs can be shipped to multiple backends.
- Debug mode may remain enabled longer than intended.
- Large payloads increase cost and cardinality/volume.

If you need to understand request types, record non-sensitive metadata such as content type, payload size, operation name, and validation result. If sample payloads are needed, use synthetic fixtures in tests.

### 5.2 Standardize Errors Instead of Reflecting Input

Instead of:

~~~java
logger.error("Payment failed for card {}", cardNumber, exception);
~~~

Use a message with sensitive data removed:

~~~java
logger.error(
    "Payment authorization failed; error.type={}",
    exception.getClass().getSimpleName()
);
~~~

Do not put PAN, CVV, access tokens, passwords, or request content into logs. Exception objects may contain sensitive messages; passing an exception directly to a logger can also log its stack trace or message. Only record exceptions evaluated as compliant with the policy.

## 6. Java Agent Configuration and Capture Policy

The Java agent can automatically instrument HTTP server/client, database, messaging, and frameworks. Automation increases coverage, but it also means the agent may capture attributes that the application team did not explicitly write.

When enabling auto-instrumentation:
- Check attributes captured by specific instrumentations.
- Define a header capture allowlist.
- Do not enable capturing all request headers.
- Inspect URL/query and database statements.
- Inspect exception events.
- Disable or restrict unnecessary instrumentations.
- Test against the exact Java agent version in use.

Some instrumentations have dedicated configuration to capture request/response headers. Property names and behavior vary by instrumentation and agent version; follow the documentation of the deployed version. Configure only an allowlist of approved headers, such as a technical header that contains no credentials. Do not use wildcards to capture all headers.

### 6.1 Resource Attributes

Resource should typically contain:
- `service.name`
- `service.namespace`
- `service.version`
- `deployment.environment.name`
- `service.instance.id`

Avoid putting values such as user ID, account ID, email, request ID, or tokens into Resource. Resource is attached to many records and may be widely replicated in the backend. Hostname, pod name, cloud account, and region also need to be classified according to infrastructure sensitivity.

Service identity configuration example:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.0,deployment.environment.name=production
~~~

Do not put secrets into `OTEL_RESOURCE_ATTRIBUTES`; Resource values may be exported in every signal.

## 7. Baggage and Trace Context: Propagate Only Necessary Information

W3C Baggage allows propagating key/value pairs across service boundaries alongside trace context. Baggage is not a secret store and can be sent via HTTP headers to downstream services.

Do not put the following values into baggage:
- Access/refresh tokens.
- Passwords or session cookies.
- Email, phone, or user profiles.
- Payment/account data.
- Request bodies or business information not needed for tracing.

Only propagate small, purposeful, allowlisted keys, such as a non-sensitive routing hint if the system genuinely needs it. Check propagation and limit baggage size. Do not trust baggage from external sources without validation.

### 7.1 Trace Context Headers Are Not Credentials

W3C Trace Context typically uses the `traceparent` header to carry Trace ID, Parent Span ID, and trace flags; `tracestate` may carry vendor-defined state. These fields serve correlation, not authentication tokens, and must not be used to grant access permissions. Propagation may be permitted per policy, but trust boundaries, header size, and behavior on invalid values must be controlled. Do not put personal data or custom secrets into `tracestate`.

Trace ID and Span ID are technical identifiers, not a replacement for authorization. Knowing a Trace ID must never grant access to traces or business data. The backend still requires authentication and access control.

## 8. Metrics: Avoid Personal Data in Dimensions

Metric attributes become dimensions/labels to group time series. Using user ID, email, order ID, or Trace ID as labels both risks data exposure and creates very high cardinality.

Avoid:

~~~java
requestCounter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("user.id"), userId,
        AttributeKey.stringKey("order.id"), orderId
    )
);
~~~

Use dimensions with controlled value sets:

~~~java
requestCounter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("http.route"), "/orders/{orderId}",
        AttributeKey.stringKey("http.request.method"), "GET",
        AttributeKey.stringKey("http.response.status_code"), "200"
    )
);
~~~

These dimensions still need review against semantic conventions and metric design. Do not use a raw URL path containing IDs instead of a route template.

### 8.1 If You Need to Link Metrics to Traces

Use exemplars instead of putting Trace ID into metric attributes. An exemplar can hold the trace context of a representative measurement, depending on SDK filter/reservoir and backend support. This allows jumping from a histogram/metric point to a trace without creating a series per Trace ID.

## 9. Pseudonymization, Hashing, and Masking

When distinguishing entities without storing the original identifier is required, pseudonymization can be considered. However, pseudonymized data can still be linked back to a person or entity if keys, mappings, or auxiliary data exist.

| Technique | Result | Limitations |
|---|---|---|
| Delete | Removes the field completely | Loses ability to analyze by that field |
| Mask | Replaces part with a placeholder | Remaining part may still be identifiable |
| Truncate/generalize | Reduces granularity, e.g., age group/region | May still be sensitive when combined |
| Hash | Creates a deterministic hash value | Reversible via dictionary on small domains; still linkable |
| HMAC/tokenization | Replaces with a pseudonym protected by secret/mapping | Requires key/mapping management and rotation |
| Aggregation | Keeps only aggregated numbers | Must avoid groups small enough to infer individuals |

### 9.1 Hashing Does Not Equal Anonymization

Emails or phone numbers have predictable value domains. Unsalted hashes or deterministic hashes can be reversed via dictionary lookup. HMAC with a secret key provides better control but still produces pseudonyms that can link occurrences together.

Only use pseudonymization when:
- There is a clear purpose.
- Key/mapping controls are in place.
- Retention and access policies exist.
- Cross-linking risk has been evaluated.
- Results are not used as metric dimensions if cardinality is high.

If individual-level linking is not needed, deletion or aggregation is usually safer than keeping hashes.

## 10. Protecting Data at the Collector

The Collector acts as an additional control layer before export. You can use `attributes`, `transform`, `redaction`, or `filter` processors depending on the goal and components available in the distribution.

Example deleting known sensitive keys:

~~~yaml
processors:
  attributes/privacy:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: session.id
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/privacy, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [attributes/privacy, batch]
      exporters: [otlp/backend]
~~~

This example only deletes exact-name keys in contexts supported by the processor. It does not automatically scan all free-form strings, log bodies, span events, Resource, or nested JSON. Verify the scope of the component/version and create separate rules for each context.

### 10.1 Masking URL Queries

Illustrative `transform` processor example masking a token in a URL string:

~~~yaml
processors:
  transform/privacy:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - replace_pattern(attributes["url.full"], "([?&]token=)[^&]+", "$1[REDACTED]") where attributes["url.full"] != nil
~~~

The regex above only handles a single query pattern with key `token`. It does not cover all encodings, casing, key aliases, or secrets embedded in the path. Test with multiple fixtures and do not treat a single regex as a universal solution.

### 10.2 Redaction and Allowlists

If the distribution includes the `redaction` processor, an allowlist can be used to keep only approved keys. Exact configuration depends on the component/version. Allowlists reduce the risk of missing new keys, but must be tested so critical fields such as Resource identity, status, route, or trace correlation are not accidentally stripped.

Processors must be placed on every pipeline and export branch carrying sensitive data. Another debug/archive branch must not bypass the policy.

### 10.3 Error Mode and Fail-Closed

If a transform expression fails, some modes may ignore the error and continue forwarding the record. For sensitive data, continuing to export unsanitized records can violate policy.

Determine:
- When a rule fails, is the record exported?
- Is the record dropped or the pipeline halted?
- Which internal telemetry records the error?
- Does it affect queues and throughput?
- Are wrong-type/null/missing-field inputs tested?

Fail-closed can cause telemetry loss when rules fail, but it avoids sending unprotected data. Choose semantics per policy and test in practice; do not let default error modes dictate unintended security behavior.

## 11. Protecting Transport and Endpoints

After data is sanitized, protect the transport path:

- Use TLS for OTLP over untrusted networks.
- Use mTLS when mutual authentication is required.
- Use authentication headers or appropriate extensions.
- Restrict network access to the Collector receiver.
- Do not expose receivers publicly without controls.
- Manage tokens/certificates through a secret store.
- Rotate credentials and certificates.
- Do not disable certificate validation as a temporary fix.

Gzip only compresses payloads; it does not encrypt data. TLS protects the transport channel, but does not keep data safe once stored by the backend. Both transport and storage must be protected.

## 12. Access Control, Retention, and Storage

Telemetry often contains internal technical data, so backends require access control:
- Authentication for users and service accounts.
- RBAC by team, project, environment, or tenant.
- Separate read access for production traces/logs from admin privileges.
- Audit access and exports.
- Restrict sharing of dashboards, alerts, and query links.
- Do not include sensitive logs in public notifications.

Retention should fit the purpose:
- Keep detailed logs only as long as needed.
- Keep traces per sampling/retention policy.
- Keep aggregated metrics longer if trend analysis is needed.
- Purge queues/archives upon expiration.
- Ensure backups and replicas adhere to corresponding retention.

If the Collector uses a persistent queue, telemetry awaiting export may reside on disk. Protect volumes, file permissions, encryption at rest, and capacity. Do not treat queues as long-term data storage.

## 13. Testing Policies with Synthetic Canaries

Security testing should use clearly identifiable synthetic data. Create distinct canaries per context:

| Location | Canary |
|---|---|
| Span attribute | `CANARY_SPAN_SECRET_731` |
| URL query | `CANARY_QUERY_SECRET_731` |
| Header | `CANARY_HEADER_SECRET_731` |
| Log body | `CANARY_LOG_SECRET_731` |
| Exception message | `CANARY_EXCEPTION_SECRET_731` |
| Resource attribute | `CANARY_RESOURCE_SECRET_731` |
| Baggage | `CANARY_BAGGAGE_SECRET_731` |
| Metric attribute | `CANARY_METRIC_ID_731` |

Emit test telemetry through the application, Java agent, Collector, and test backend. Then search for each canary in:
- SDK/exporter debug output.
- Collector receiver/processor/exporter logs.
- All pipelines and export branches.
- Backend traces, metrics, and logs.
- Persistent queues/test volumes if authorized for inspection.
- Test alerts, dashboards, and notifications.

The expected result is that forbidden canaries do not appear at any destination. Simultaneously confirm that required technical fields remain intact.

### 13.1 Test Transformed Variants as Well

A secret may appear in forms such as:
- URL-encoded.
- Base64.
- Different casing.
- Inside a JSON string.
- Inside multi-line exception stack traces.
- Inside nested attributes or events.

Do not create a fixture with only one `password` key and conclude all fields are protected. Tests must reflect how real data can be serialized and moved across signals.

### 13.2 Negative and Positive Assertions

**Negative assertions:**
- No forbidden tokens, passwords, cookies, emails, or canaries.
- No raw request bodies.
- No personal identifiers in metric dimensions.
- No secrets in Resource or baggage.

**Positive assertions:**
- `service.name`, version, and environment remain accurate.
- Trace ID/Span ID correlation remains intact.
- HTTP route template, status, and operation name remain.
- Log severity and error category remain.
- Metric name, unit, value, and aggregation are not unexpectedly altered.

A processor can make negative tests pass by dropping all telemetry. Positive assertions help catch that bug.

## 14. Checking Every Path, Not Just the Main Pipeline

The Collector can have multiple receivers, pipelines, connectors, and exporters. One sanitized pipeline does not guarantee all other branches are protected.

Map the graph from source to every backend:
- OTLP traces, metrics, and logs.
- Prometheus scrape.
- Filelog or other receivers.
- Connectors bridging signals.
- Debug/archive exporters.
- Persistent queues and retry storage.

For each branch, verify:
1. Privacy processors run before export.
2. No raw exporter bypass exists.
3. Endpoints and tenants are correct.
4. TLS/authentication works.
5. Retention and access policies are appropriate.

If the same receiver is used by multiple pipelines, each pipeline has its own processor chain. Do not assume processors in pipeline A automatically run on pipeline B.

## 15. Sampling Is Not a Data Protection Measure

Sampling reduces the volume of telemetry retained, but it does not guarantee sensitive data is not recorded or transmitted:
- Selected traces can still contain secrets.
- Tail sampling receives data before deciding whether to keep the trace.
- Logs and metrics may not be subject to the same sampling policy.
- Debug output or receiver logs may record raw data before sampling.

Do not use sampling as a substitute for data minimization/redaction. Every selected record must still comply with the data policy.

## 16. Handling Telemetry Discovered to Contain Prohibited Data

When a canary or real data is detected in telemetry:

1. Identify the signal, service, environment, and timeframe.
2. Identify the field and instrumentation producing the data.
3. Pause or restrict the at-risk export path according to incident procedures.
4. Block the data at the source and fix the capture policy.
5. Add protective processors at the Collector as a defense layer.
6. Check all pipelines/backends receiving the data.
7. Identify affected queues, archives, backups, and retention.
8. Coordinate with backend owners to process records under the organization's deletion/incident procedure.
9. Rotate credentials if tokens/secrets were exposed.
10. Create regression fixtures to prevent recurrence.
11. Document scope, timeframe, data, and remediation actions.

Do not assume deleting a trace in the backend UI deletes all copies in indexes, archives, queues, backups, or downstream sinks. Handle according to platform incident and retention procedures.

## 17. Checklist Before Allowing a Field into Telemetry

### Classification and Purpose
- [ ] Identified source and owner of the field.
- [ ] Classified as Public/Internal/Confidential/Restricted per policy.
- [ ] Has a concrete diagnostic purpose.
- [ ] Can it be replaced by a route template, category, or aggregation?
- [ ] Identified the signals and contexts where the field appears.

### Source-Side Collection
- [ ] Do not capture Authorization/Cookie/API key/session secrets.
- [ ] Do not record passwords, payment data, or raw request bodies.
- [ ] URLs/queries and database statements are sanitized.
- [ ] Exception/log messages do not reflect sensitive inputs.
- [ ] Resource contains only approved operational identities.
- [ ] Baggage contains only allowlisted keys/values.
- [ ] Metric dimensions contain no high-cardinality IDs.

### Processing and Transmission
- [ ] Collector processors run on all export branches.
- [ ] Error mode/fail-closed is defined.
- [ ] TLS/authentication and network policies are configured.
- [ ] Secrets are not in source/config/logs.
- [ ] Queues/persistent storage are protected.
- [ ] Backend has appropriate RBAC, audit, and retention.

### Testing and Operations
- [ ] Synthetic canaries sent end-to-end.
- [ ] Negative assertions confirm secrets are absent.
- [ ] Positive assertions confirm useful telemetry remains.
- [ ] Debug exporter is used only with test data.
- [ ] Owner and incident handling process exist.
- [ ] Instrumentation/agent/Collector changes have regression tests.

Classifying information before recording and transmitting enables OpenTelemetry to provide sufficient diagnostic data without turning traces, metrics, and logs into replicas of business data or secrets. Prioritize preventing collection in Java/Spring Boot, use allowlists and data minimization, protect all pipelines in the Collector, encrypt transport, enforce backend access/retention controls, and test with synthetic canaries. Sampling, compression, or a single processor cannot replace an end-to-end data policy.