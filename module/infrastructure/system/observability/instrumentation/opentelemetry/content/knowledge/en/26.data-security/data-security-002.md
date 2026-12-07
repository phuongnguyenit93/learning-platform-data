# Limiting Data in URLs, Headers, Queries, and Exceptions

Telemetry helps diagnose requests and errors, but URLs, HTTP headers, queries, and exceptions can contain tokens, personal information, or sensitive business data. When the Java Agent or OpenTelemetry SDK records these values into spans, logs, or attributes, the data can be routed through the Collector to multiple backends, each with different access policies and retention periods.

The safe approach is to collect only the data needed for diagnosis, prefer allowlists, normalize URLs into route templates, avoid logging or putting secrets into spans, and apply additional filtering before export. The Collector serves as a second line of defense; sensitive data should be stripped right at the application before entering the telemetry pipeline.

## 1. Why Are URLs, Headers, Queries, and Exceptions Risky?

These fields frequently carry content controlled by users, clients, or external systems:

| Source | Data That May Appear | Risk |
| --- | --- | --- |
| URL path/query | email, record ID, access token, search term, session ID | Exposure of identifiers, personal info, or secrets |
| HTTP headers | Authorization, Cookie, API key, session token, tenant metadata | Unauthorized access takeover or identity linking |
| Database query | literal values, email, account number, transaction data | Exposure of business data and personal info |
| Exception message | token, connection string, payload, input data | Secret exposure via error messages |
| Stack trace | SQL, file path, internal host, configuration | Disclosure of system structure and data in exceptions |
| Log body | request/response payload, object serialization | Over-collection of unnecessary data |

For example, a URL such as `/reset?token=...` can leak a one-time credential. An `Authorization` header can contain a bearer token. A concatenated SQL statement can contain an email or payment value. An exception from an HTTP library can embed the full URL or part of the headers into its message.

Telemetry should not be treated as harmless simply because it serves system observability. Apply the same classification, minimization, access control, and retention principles as other logging/monitoring systems.

## 2. Start with Data Minimization

Before enabling capture of a field, identify the operational question that field helps answer. If you only need to know which route a request hit, a route template is usually sufficient; there is no need to store the full URL or query string.

A data selection workflow:

1. List attributes emitted by the Java Agent, SDK, and logging framework.
2. Identify which fields are necessary for debugging, SLOs, or incident investigation.
3. Classify fields that may contain secrets, PII, or business data.
4. Select an allowlist of safe fields with appropriate cardinality.
5. Remove or transform remaining fields right at the source.
6. Use the Collector to enforce additional policy before export.
7. Verify actual data in the backend after changes.

Do not collect a field merely because instrumentation is capable of recording it. Every attribute should have a clear purpose, owner, and required retention duration.

## 3. URLs: Prefer Route Templates Over Full URLs

URLs can contain sensitive data in both the path and query string. For example:

~~~text
https://api.example.com/customers/alice@example.com/orders?access_token=secret&email=alice@example.com
~~~

Values useful for tracing are typically the route template and method:

~~~text
http.request.method = GET
http.route = /customers/{customerId}/orders
http.response.status_code = 200
~~~

The route template preserves endpoint structure without putting customer IDs or query values into telemetry. Do not use the full URL as the span name because each dynamic value creates a distinct span name and makes traces hard to group.

Practical rules:

- Prefer route templates such as `/orders/{orderId}`.
- Do not record query strings without an approved need.
- Do not put tokens, emails, or search data into span names.
- If query types need to be distinguished, record only a category with a bounded set of values.
- Inspect actual URL attributes because field names may vary by semantic conventions and instrumentation version.

In current semantic conventions, attributes such as `url.full`, `url.path`, `url.query`, and `http.route` may appear. Older instrumentation may emit `http.url` or `http.target`. Check actual payloads and the version in use; do not assume every version emits the same keys.

## 4. Query Strings Often Contain Secrets

Query strings are often written to access logs, proxy logs, or URL attributes if instrumentation is configured to collect full URLs. Risky values include:

- `access_token`, `refresh_token`, `id_token`.
- `code` or `state` in OAuth callbacks.
- `email`, `phone`, `account`, or customer identifiers.
- Search terms that may contain personal information.
- Signed URLs or temporary credentials.
- Session IDs or reset tokens.

Do not rely on renaming parameters to protect data. Strip query strings from telemetry when unnecessary. If only specific parameters are permitted, create new attributes from an allowlist in the application rather than recording the entire query and trying to filter it later.

Example of information to keep:

~~~text
url.path = /oauth/callback
http.route = /oauth/callback
oauth.flow = authorization_code
~~~

Do not record the actual authorization code, state value, or token. Even a short-lived value can be abused within its validity window if leaked.

## 5. HTTP Headers: Do Not Capture Bulk Headers by Default

Headers can contain credentials, cookies, and identifying information. Headers to especially avoid collecting include:

- `Authorization` and `Proxy-Authorization`.
- `Cookie` and `Set-Cookie`.
- `X-API-Key` or custom API key headers.
- `X-Auth-Token`, session tokens, and CSRF tokens.
- Headers containing passwords or signed credentials.
- Internal headers containing personal data or tenant secrets.

Only enable header capture when there is a specific goal and an allowlist. For example, a non-sensitive request ID may be needed for correlation, but confirm that its value contains no personal data or tokens.

The OpenTelemetry Java Agent provides options to capture request/response headers for certain HTTP instrumentations. Illustrative example with two headers evaluated as safe:

~~~bash
OTEL_INSTRUMENTATION_HTTP_SERVER_CAPTURE_REQUEST_HEADERS=x-request-id
OTEL_INSTRUMENTATION_HTTP_CLIENT_CAPTURE_REQUEST_HEADERS=x-request-id
~~~

These properties depend on the instrumentation and agent version. Only configure capture for specific needed headers; do not use wildcards or capture all headers. Check option names in the documentation for your exact Java Agent version and verify output data before deployment.

If a header contains a tenant identifier, evaluate whether it is sensitive data or can be linked back to an individual. Header names do not determine value safety.

## 6. Propagating Trace Context Does Not Mean Capturing All Headers

W3C Trace Context typically uses `traceparent` and `tracestate` to propagate context between services. These are headers for propagation, distinct from capturing all request headers as span attributes.

Baggage can carry additional key-value pairs across service boundaries. Do not put access tokens, emails, session IDs, or sensitive data into baggage. Baggage can propagate across multiple services and may appear in telemetry depending on instrumentation configuration.

Principles:

- Propagate only the trace context needed for tracing.
- Use baggage only for small, non-sensitive metadata with a clear purpose.
- Do not capture all headers just to ensure trace propagation.
- Do not put tokens into `traceparent`, `tracestate`, or baggage.
- Verify whether proxies/gateways strip or alter headers per security policy.

## 7. Database Queries: Avoid Recording Literal Parameter Values

Database instrumentation can record attributes describing the DBMS, operation, and query. Keys depend on semantic conventions and version, such as `db.system.name`, `db.operation.name`, `db.query.text`, or older keys like `db.statement`.

Parameterized queries are generally safer than directly concatenating values into SQL:

~~~java
String sql = "SELECT id, status FROM orders WHERE customer_id = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, customerId);
    try (ResultSet result = statement.executeQuery()) {
        // Process results.
    }
}
~~~

Even when using prepared statements, check whether actual instrumentation records the query template or bind parameter values. Do not assume every driver or instrumentation strips parameter values.

Avoid patterns like:

~~~java
String sql = "SELECT * FROM users WHERE email = '" + email + "'";
log.debug("Executing SQL: {}", sql);
~~~

The email value is concatenated into the query and may appear in logs or telemetry. Use prepared statements and do not log rendered SQL containing real data.

## 8. Record Only Necessary Database Metadata

For diagnosis, typically only the following is needed:

- Database system or driver type.
- Operation such as SELECT, INSERT, UPDATE.
- Collection/table or namespace if policy permits.
- Duration, status, and error type.
- A query template with literal values stripped if truly needed.

Avoid recording:

- Bind parameters or row data.
- Connection strings containing username/password.
- Database URLs containing credentials.
- Full queries with literal values.
- Table/tenant names if they reveal sensitive data.
- Exception messages containing SQL or connection strings.

If query text is needed for performance investigations, prefer normalized templates and restrict access. Query text can contain comments, literals, table names, or application-concatenated data; review before enabling capture.

## 9. Exception Messages and Stack Traces Can Disclose Data

Exceptions are useful for finding root causes, but messages are not always safe. Libraries may embed URLs, headers, queries, payloads, or connection strings into exception messages.

Risky example:

~~~java
throw new IllegalStateException(
    "Payment failed for card " + cardNumber +
    " using token " + accessToken
);
~~~

A better approach is to emit a standardized error type and internal error code:

~~~java
throw new PaymentGatewayException(
    "Payment authorization failed",
    "PAYMENT_PROVIDER_TIMEOUT"
);
~~~

When logging errors:

~~~java
log.error(
    "Payment authorization failed provider={} errorCode={}",
    providerName,
    errorCode
);
~~~

If stack traces are needed for debugging, send them only to a log sink with appropriate access controls and retention. Inspect actual exception messages/stack traces to ensure they do not contain tokens, payloads, card details, or personal data.

OpenTelemetry exception semantic conventions can represent exception type, message, and stack trace. Do not enable or export these fields by default without assessing the data they might contain.

## 10. Do Not Serialize Full Request/Response Objects into Logs

A common mistake is logging raw request or response objects for quick debugging. Objects can contain nested fields, credentials, cookies, personal data, and large payloads. Schema changes over time also make manual filtering prone to missing new fields.

Instead of:

~~~java
log.info("Incoming request: {}", objectMapper.writeValueAsString(request));
~~~

Log selected fields:

~~~java
log.info(
    "Order request received channel={} operation={}",
    safeChannel,
    "order.submit"
);
~~~

Create a DTO/log view containing only allowed fields. Do not use `toString()` on domain objects as a log format if you cannot control which fields it prints.

## 11. Configure Java Agent by Allowlist

The Java Agent supports several options to capture HTTP headers for the corresponding instrumentation. Start with an empty allowlist or only safe required fields, then expand through review.

Example configuration capturing a correlation header:

~~~bash
OTEL_INSTRUMENTATION_HTTP_SERVER_CAPTURE_REQUEST_HEADERS=x-request-id
OTEL_INSTRUMENTATION_HTTP_SERVER_CAPTURE_RESPONSE_HEADERS=x-request-id
OTEL_INSTRUMENTATION_HTTP_CLIENT_CAPTURE_REQUEST_HEADERS=x-request-id
~~~

This is only an example of selecting a header, not a recommendation to capture for every system. Headers may be forwarded to backends and accessible to many telemetry users. Verify option names and behavior for your agent version, and also check whether headers are additionally logged by the logging framework or proxies.

Do not configure values such as `authorization`, `cookie`, `set-cookie`, or `api-key` in the capture list.

## 12. Additional Filtering at the OpenTelemetry Collector

The Collector can delete record attributes before export. Example using the `attributes` processor to remove known keys:

~~~yaml
processors:
  attributes/sanitize:
    actions:
      - key: url.query
        action: delete
      - key: url.full
        action: delete
      - key: http.url
        action: delete
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: db.query.text
        action: delete
      - key: db.statement
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [otlp/backend]
~~~

This example illustrates keys that may need filtering; keep only keys that actually appear in the telemetry of your deployed version. If `url.full` is deleted, normalized `http.route` or `url.path` can still be retained to group requests.

The `attributes` processor only modifies attributes on records. It does not automatically remove data in log Body, exception messages, or other fields not specified by actions. For logs, check both attributes and Body. For Resource attributes, use a dedicated `resource` processor if resource-level metadata needs handling.

Collector filtering is an additional defense layer. If the application has already sent data through another exporter or logs were written to files before reaching the Collector, deletion at the Collector cannot recall the emitted copies.

## 13. Handling Log Body and Exceptions with Dedicated Policy

Log Body can be a free-form string or complex structure. Deleting an attribute named `authorization` does not affect a Body containing the same token.

To protect Body:

- Avoid putting request/response payloads into logs.
- Use structured logging with a field allowlist.
- Standardize exception messages in the application.
- If the Collector transforms Body, use only OTTL/processors confirmed to support the exact body type and version.
- Inspect string bodies, map bodies, and nested fields.
- Test with clearly identifiable fake tokens to verify removal.

Do not apply broad regexes across all log messages without testing. An overly broad pattern can strip diagnostic data; an overly narrow pattern can let secrets slip through.

## 14. Protecting URLs at Proxies and Access Logs

URL data may be recorded before reaching the Java Agent, such as at an ingress controller, reverse proxy, API gateway, or load balancer.

Review the entire path:

- Do ingress access logs record query strings?
- Does the gateway log full URLs when requests fail?
- Does the proxy log request headers or upstream headers?
- Do error logs embed URLs or payloads into messages?
- Does another APM agent capture URLs independently?

If `url.query` is only deleted at the Collector, the full URL can still exist in proxy access logs or application log files. The data policy must cover all recording points, not just the OTLP pipeline.

## 15. Retention, Access Control, and Data Transmission

Even after telemetry is minimized, the backend still requires operational policies:

- Use TLS between applications, Collector, and backends over untrusted networks.
- Restrict read access to traces/logs containing exception details.
- Enforce permissions by team, environment, and tenant.
- Configure retention per usage purpose.
- Record audit logs for sensitive data access.
- Do not use the telemetry backend as storage for original business data.
- Control exports to external vendors or different geographic regions per organizational policy.

Trace IDs and correlation IDs are generally not authentication secrets, but they can allow linking multiple events to the same person or transaction. Consider linkability and access permissions when retaining them long-term.

## 16. Testing Sensitive Data Before Rollout

Create fake test data, never real tokens or personal information. For example, use easily searchable strings like `TEST_SECRET_123` and `TEST_EMAIL@example.invalid`.

Workflow:

1. Send a request with a simulated token query parameter.
2. Send a request with simulated `Authorization`/`Cookie` headers.
3. Run a database query with test parameters.
4. Generate an exception message containing the marker string.
5. Emit logs with Body and attributes covering test cases.
6. Collect telemetry at the Collector and test backend.
7. Search for marker strings in span attributes, Resource, events, log attributes, log Body, and exporter debug output.
8. Verify permitted fields such as route templates remain intact.
9. Inspect proxy/access logs and application log files.
10. Save test results as part of the instrumentation change.

Tests must verify both unintended data capture and whether filters mistakenly strip fields needed for diagnosis.

## 17. Processing Selection Table by Data Source

| Source | Preferred Approach | Additional Filtering Layer |
| --- | --- | --- |
| URL path/query | Route template, drop sensitive query at source | Collector attributes/filter on actual keys |
| HTTP headers | No capture by default; explicit allowlist | Delete sensitive header attributes |
| SQL/database | Parameterized query, do not capture bind values | Filter query attributes if required by policy |
| Exception | Safe error type/code, normalized message | Inspect exception attributes and log Body |
| Request/response body | Do not log full payload | Tested transform if truly required |
| Baggage | Propagate only non-sensitive metadata | Restrict propagators and inspect baggage |
| Resource | Only service/instance/environment metadata | Resource processor to normalize, not replace data minimization |

Filtering at the source reduces the chance of sensitive data being copied to multiple systems. Filtering at the Collector helps enforce policy centrally, but cannot protect records already written elsewhere beforehand.

## 18. Common Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Token appears in trace | URL query or header was captured | Disable unnecessary capture, filter at source and Collector |
| Secret still appears after attributes processor | Secret is in log Body or exception message | Handle at logger/exception or transform the right field |
| URL contains user ID | Span name or `url.full` uses dynamic values | Use `http.route`/route template |
| SQL contains email or account number | Query literal or instrumentation captures query text | Use prepared statements, drop sensitive query text |
| Stack trace leaks connection string | Exception message contains config | Normalize messages and restrict where stack traces are stored |
| Baggage contains personal data | Application propagates overly broad metadata | Propagate only non-sensitive keys |
| Header capture spikes unexpectedly | Wildcard or full capture enabled | Switch to a small allowlist |
| Collector filter has no effect | Wrong key or pipeline does not reference processor | Inspect actual payload and `service.pipelines` |
| Access logs still contain token | Proxy logs URL before Collector | Configure redaction at ingress/gateway |
| Cannot diagnose errors after filtering | Policy strips required diagnostic fields | Keep safe error type, route template, and status |

## 19. Telemetry Data Protection Checklist

- [ ] Identify which fields may contain secrets, PII, or business data.
- [ ] Collect only attributes with a clear operational purpose.
- [ ] Use route templates instead of full URLs with dynamic IDs.
- [ ] Drop query strings when unnecessary.
- [ ] Do not capture `Authorization`, `Cookie`, API keys, or session tokens.
- [ ] Use an allowlist when capturing HTTP headers.
- [ ] Do not put secrets or PII into baggage.
- [ ] Use prepared statements and avoid recording bind parameter values.
- [ ] Check `db.query.text`/`db.statement` per instrumentation version.
- [ ] Standardize exception messages and review stack traces.
- [ ] Do not serialize full request/response objects into logs.
- [ ] Check log Body separately; `attributes` processor does not automatically sanitize Body.
- [ ] Filter additionally at the Collector using actual keys.
- [ ] Review ingress, proxies, gateways, and access logs.
- [ ] Protect OTLP with TLS, authentication, and appropriate network policies.
- [ ] Restrict access permissions and retention at the backend.
- [ ] Test with fake secrets across traces, metrics, logs, and proxy logs.

Limiting data in URLs, headers, queries, and exceptions is part of instrumentation design, not a final cleanup step. For Java/Spring Boot, prioritize route templates, header allowlists, parameterized queries, standardized exception messages, and selective log fields. The Collector can strip known attributes before export, but it cannot replace preventing secrets from appearing in Body, log files, or intermediate systems. By testing the entire telemetry path and applying appropriate access/retention controls, teams can keep enough context for diagnosis without collecting data beyond their needs.

## References

- [OpenTelemetry HTTP semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/)
- [OpenTelemetry database semantic conventions](https://opentelemetry.io/docs/specs/semconv/db/)
- [OpenTelemetry Collector attributes processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor)
- [OpenTelemetry Java Agent configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)