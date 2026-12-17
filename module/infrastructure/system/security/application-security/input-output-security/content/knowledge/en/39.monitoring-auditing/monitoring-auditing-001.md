# Logging Validation Failures by Category and Endpoint

Validation failures are an important signal for data quality, API experience, and application security. When a request fails to meet the input contract, the application must reject it in a controlled manner and record sufficient information so the operations team knows which endpoint failed, which rule category was violated, whether the trend is increasing, and whether investigation is required.

If logs only record a generic sentence such as “request invalid”, the operations team cannot easily distinguish between a client sending malformed data, a frontend regression, a partner integration schema mismatch, or a source probing the endpoint. Conversely, if the entire request body, rejected value, token, or full headers are logged, logs can expose sensitive data and introduce additional log injection risks. If raw URLs or field values are used as metric labels, the monitoring system can suffer from cardinality explosion.

An appropriate design logs validation failures using a stable taxonomy, associates them with normalized HTTP methods and route templates, uses controlled error codes, stores minimal metadata, and redacts sensitive data. Logs, metrics, and audit events serve different purposes and should not share an arbitrary schema. This lesson covers how to classify, record, aggregate, alert on, and test validation failures while still protecting user data.

## 1. Why Log by Category and Endpoint?

An isolated validation failure is usually not a security incident. Users may miss a field, send the wrong data type, or use an older client version. The value of monitoring comes from observing trends and context.

For example, the same increase in error rate can mean different things:

- Account creation endpoint sees an increase in email format errors right after a frontend release: possibly a UI regression.
- Partner webhook endpoint sees an increase in schema errors after the partner changes its payload: possibly contract drift.
- Upload endpoint sees an increase in file size errors: possibly a change in user behavior or an inappropriate limit.
- Search endpoint receives many pattern errors from a single source: possibly a buggy client, bot, or scanning activity.
- Admin endpoint receives unusual enum errors from a high-privilege account: possibly requires checking configuration or client changes.

A log that only says “validation failed” cannot distinguish these cases. A log containing the entire payload creates its own risks and does not aggregate well.

Logging by category and endpoint helps:

- Identify which endpoints have high error rates.
- Find frequently violated constraints or error codes.
- Compare behavior before and after deployment.
- Detect schema drift between client and server.
- Prioritize UX or integration fixes.
- Recognize unusual patterns that may be related to abuse.
- Preserve operational evidence without storing sensitive payloads.

## 2. Distinguishing Validation Failures from Other Error Types

Not all failed requests should be lumped into validation failures. Each group has a different meaning, owner, and response workflow.

| Category | Examples | Appropriate Recording Location |
|---|---|---|
| Transport/protocol error | Body too large, invalid framing, timeout while receiving body | HTTP server/proxy telemetry |
| Parse/deserialization error | Malformed JSON, incompatible token type | API request error log |
| Syntax validation failure | Missing required field, pattern mismatch, exceeds max length | Validation event |
| Semantic validation failure | Reference code does not exist, disallowed state | Domain/service event |
| Authorization failure | Caller lacks permission for the operation | Security event |
| Conflict/state failure | Stale version, duplicate resource | Application/domain event |
| Internal failure | Validator malfunction, provider exception, code bug | Application error/exception log |

For example, syntactically invalid JSON may be rejected before Bean Validation is invoked. A field that matches the pattern but does not exist in the database is a semantic error. A user lacking permission to select another account is an authorization failure. These categories should not all be labeled generically as “constraint violation”.

Proper classification prevents dashboards and alerts from drawing false conclusions. If every HTTP 400 is counted as a validation failure, malformed bodies, unsupported content types, and business contract errors get mixed together.

## 3. Designing a Stable Validation Failure Taxonomy

A taxonomy is a set of error categories and codes managed as part of the API/application contract. Choose categories stable enough to be compared across multiple versions.

Example categories:

| Category | Suggested Code | Meaning |
|---|---|---|
| Required | REQUIRED | Required value is missing or null |
| Empty/blank | EMPTY | Empty string or collection when disallowed |
| Type | TYPE_MISMATCH | Value does not match the expected type |
| Format | FORMAT | Does not match syntax or pattern |
| Length | LENGTH | Exceeds length or size limit |
| Range | RANGE | Value falls outside the allowed range |
| Collection | COLLECTION_SIZE | Element count does not meet limits |
| Unknown field | UNKNOWN_FIELD | Contains a field outside the accepted schema |
| Enum | UNSUPPORTED_VALUE | Value is not within the allowed set |
| Nested object | NESTED_INVALID | A nested element or child object is invalid |
| Cross-field | FIELD_COMBINATION | Multiple fields fail a combined structural rule |
| Semantic | DOMAIN_RULE | Syntactically valid value that is invalid per business rules |

Codes must have clear definitions and must not change meaning across releases. Do not generate a new code for each user-submitted value. For example, do not generate a separate error code for each invalid username; use FORMAT or a stable constraint code.

You can retain an internal constraint identifier such as NotBlank, Size, or Pattern to assist developers, but public API error codes should remain stable and not depend on class or provider names unless compatibility is guaranteed.

### Avoiding Overly Granular or Overly Generic Taxonomies

An overly generic taxonomy with only a single INVALID_INPUT code will not help analysis. An overly granular taxonomy can produce thousands of hard-to-manage codes and destabilize dashboards.

A practical guideline:

- Group by causes that require different remediation actions.
- Separate syntax from semantics and authorization.
- Use stable codes with clear owners and documentation.
- Keep constraint/provider names in a secondary field if helpful.
- Do not embed raw values, user IDs, or URLs into error codes.
- Maintain versioning or a deprecation process when changing the taxonomy.

## 4. Recording Endpoints via Route Templates

Endpoints should be recorded using a normalized route template or operation ID, never using the raw request URL as the primary label.

Examples:

| Do Not Use | Use Instead |
|---|---|
| /users/928374/profile | /users/{userId}/profile |
| /orders/ORD-9281/items/17 | /orders/{orderId}/items/{itemId} |
| /search?q=alice&token=... | /search |
| /files/private-name-2026.pdf | /files/{fileId} |
| Raw URL sent by the client | Route template resolved by the router |

Raw URLs can contain IDs, emails, tokens, search terms, or personal data. They also create high metric cardinality because every distinct path or query value can become a separate label.

You should record:

- Normalized HTTP method.
- Route template or operation ID.
- Service name and environment from deployment configuration.
- API version if applicable.
- Verified client/application version if necessary.
- Tenant tier or client class if it has a finite, controlled set of values.

Do not use client-supplied headers to override the route template or service identity. The route should be obtained from the router after the request has matched. If the request does not match any route, use a fixed route label such as unmatched instead of storing the raw path in a metric label.

## 5. Structured Events for Validation Failures

Use structured logging so that every validation failure becomes an event with dedicated fields. Avoid building message strings by concatenating request data.

Example event:

~~~json
{
  "timestamp": "2026-12-12T12:00:00Z",
  "level": "info",
  "event": "request.validation_failed",
  "service": "account-api",
  "environment": "production",
  "http_method": "POST",
  "route": "/accounts",
  "api_version": "v2",
  "failure_category": "FORMAT",
  "error_code": "USERNAME_FORMAT",
  "constraint": "Pattern",
  "field_path": "username",
  "request_id": "req-8f3a",
  "client_type": "web"
}
~~~

This is an illustrative schema. Fields such as service, environment, route, timestamp, and request ID must come from a trusted server/proxy source. Do not allow the request body to declare the level, event name, or route.

An event may contain multiple violations. There are two common approaches:

- One event per request, containing a bounded list of violations.
- One event per violation, tagged with the same request ID and total violation count.

The first approach reduces event volume but requires capping the number of items in the list. The second approach makes per-type aggregation easier but can significantly increase volume. Choose based on your needs and set caps so that a request with thousands of invalid fields does not generate thousands of log records.

## 6. Field Paths and Constraint Identifiers

The field path identifies which part of the request DTO is invalid. Use the property path generated by Bean Validation or the framework, then normalize it according to the API schema.

Examples:

- username
- contact.email
- addresses[].postalCode
- items[].quantity

Avoid recording specific array indices in metric labels if indices can vary without bound. In logs, you can keep a bounded index or a templated field path, while metrics should use normalized paths like items[].quantity.

Constraint identifiers can record NotBlank, Size, Pattern, Positive, or internal custom codes. However:

- Do not use free-text messages as labels.
- Do not include rejected values in the field path.
- Do not log internal class names if they unnecessarily expose implementation details.
- Map constraints to a stable taxonomy before emitting the event.
- For custom validators, require an explicit error code rather than inferring one from the message.

Validation messages can be localized and change wording; they are poor identifiers for grouping metrics. Use stable error codes, reserving messages solely for human readability or API responses.

## 7. Do Not Log Rejected Values by Default

Rejected values may contain passwords, OTPs, access tokens, emails, phone numbers, payment details, personal content, or strings crafted for log forging. Logging full values increases privacy risks and log injection exposure.

Information usually sufficient for monitoring:

- Validation failure category.
- Normalized field path.
- Endpoint template and method.
- Total violation count.
- Input size by bucket.
- Verified client version or integration ID if needed.
- Request/correlation ID.
- Processing outcome and status code.

If you need to know data characteristics, use non-sensitive metadata such as a length bucket or character class enum. For example, record length_bucket=32_to_64 instead of logging the user-entered string.

Do not hash every rejected value and store it as a default workaround. Hashing values can still create user-linkable data, allow dictionary attacks on common inputs, and increase cardinality. Only use fingerprints when there is a clear purpose, an appropriate keyed secret hash, and approved retention.

### Redaction Must Be Field-Based, Not Just Message-Based

A logger might automatically redact password or token fields, but nested objects and changing field names can let data leak through. Validation event design should select an allowlist of fields from the start. Redaction is an additional defense layer, not a justification for logging the entire request.

## 8. Distinguishing Logs, Metrics, and Audit Events

These three data types serve different purposes:

| Type | Objective | Appropriate Content |
|---|---|---|
| Log event | Investigate a specific request or event | Request ID, route, failure code, normalized field path |
| Metric | Track trends and trigger alerts | Counters by route, method, category, code |
| Audit event | Evidence of auditable actions | Authenticated actor, action, target, outcome, timestamp, correlation |

Do not turn every validation failure into an audit event. A routine syntactically invalid request is usually not an action that needs long-term storage in an audit trail. Audit events should be reserved for meaningful actions such as permission changes, configuration updates, critical data operations, or security events requiring policy-mandated traceability.

Metrics should not contain request IDs, user IDs, raw field values, or raw URLs. Those values have very high cardinality. Log events can include the request ID for investigation, whereas metrics should only use dimensions with a finite set of values.

If investigation by actor is needed, use an authenticated identifier in logs with appropriate access control and retention; avoid putting the actor ID into a metric label.

## 9. Metrics by Endpoint and Failure Category

A counter metric can be named something like validation_failures_total. Labels should have a controlled set of values:

~~~text
validation_failures_total{
  service="account-api",
  method="POST",
  route="/accounts",
  category="FORMAT",
  code="USERNAME_FORMAT"
}
~~~

Do not add labels such as username, email, request_id, raw_url, rejected_value, or query_string. These values can differ on every request, creating millions of time series and increasing memory, cost, and query latency in the monitoring backend.

Commonly useful dimensions:

- service: fixed service name.
- environment: dev/staging/production from configuration.
- method: GET/POST/PUT/PATCH/DELETE and the supported method set.
- route: route template or operation ID.
- category: validation category enum.
- code: registered list of error codes.
- client_type: controlled set of clients if needed.

If the number of routes or codes is large, cap the number of combinations and select the most important dimensions. Do not add a label simply because the field is available.

### Counters, Rates, and Ratios

Counters accumulate the total number of failures. To compare endpoints with different traffic volumes, include request counts or validation attempts:

- Failure count: number of validation failures.
- Request count: number of processed requests.
- Failure ratio: failures / requests, using the same definition and time window.
- Unique affected clients: measured by a separate controlled analytics system, not necessarily as a metric label.
- p95/p99 processing time: check whether validation increases latency.

An endpoint with 100 failures out of 1 million requests is very different from an endpoint with 100 failures out of 200 requests. Looking only at counts can lead to wrong prioritization.

## 10. Unmatched Endpoints and Pre-Router Errors

A request that fails to match a route may be rejected before the controller or Bean Validation executes. Do not record it as a DTO validation failure.

Separate events can be logged instead:

- route_not_found
- unsupported_method
- unsupported_media_type
- request_body_too_large
- malformed_request
- deserialization_failed

These events can be aggregated by method, service, and an unmatched route group. Do not use the raw path as a metric label. If investigating a specific path is needed, store it in redacted logs with length caps and escaping suited for the target format.

Similarly, requests rejected at the WAF or reverse proxy may never reach the application logger. Align taxonomies between the edge and the application to avoid double counting or falsely assuming the application processed the request.

## 11. Distinguishing User Errors from Abuse Signals

A validation failure does not equal an attack. Users can mistype, clients can be outdated, or API documentation may be unclear. Do not assign high severity to every invalid request.

Suggested classification:

| Scenario | Initial Interpretation | Action |
|---|---|---|
| A few Required/Format errors on a form | Normal behavior | Informational metrics and logs |
| Sudden spike after deployment | Possible regression | Compare versions and rollback/fix if needed |
| An integration produces widespread schema errors | Possible contract drift | Contact the integration owner via the proper process |
| Repeated errors from the same verified credential/IP | Possible automation or abuse | Correlate with rate limits and auth events |
| Unusual patterns across multiple endpoints | Possible probing | Investigate alongside WAF/security telemetry |
| Validation failures on sensitive endpoints combined with auth failures | Possible enumeration/probing | Increase monitoring; do not conclude from a single event |

Use multiple combined signals: frequency, endpoint, authenticated actor, verified network source, error type, authentication state, rate limits, and historical behavior. A single strange character string is not enough to conclude an attack.

Do not store or share IPs or actors outside the organization's stated purpose and privacy policy. Use buckets or pseudonymous identifiers in analysis if required by purpose.

## 12. Severity and Priority Levels

Severity should reflect impact and the need for action, not merely the fact that validation failed.

One way to classify:

- INFO: routine input errors expected in the API.
- WARN: elevated error rates, client integration drift, or unusual patterns needing review.
- ERROR: internal errors in the validator/provider, not invalid client values.
- SECURITY: events correlated with evaluated abuse signals or policy violations.

Do not log routine validation failures at ERROR if doing so creates false alerts and drowns out genuine system errors. Do not accept severity supplied by the client or inferred from field content.

Separate failure events from validator exceptions. If a provider throws an exception due to a bug or broken dependency, that is an internal error requiring a separate alert. If the provider returns a ConstraintViolation per contract, that is a client/input validation outcome.

## 13. Correlation and Trace Context

Request IDs and trace IDs link validation failures across the gateway, application logs, downstream services, and responses. They should be generated or verified at a trusted boundary.

Principles:

- Generate a request ID if no trusted value exists.
- When receiving a correlation ID from a gateway, trust it only if the request comes from an authenticated gateway.
- Do not let clients arbitrarily set trace IDs and then treat them as actor evidence.
- Do not use request IDs as metric labels.
- Propagate trace context across services using the chosen standard.
- Avoid recording full URLs or queries containing credentials in span attributes.
- Cap the number of violations/events attached to a single trace.

Correlation enables investigation without copying the entire payload into every service. Each layer should record only the data required for its responsibilities.

## 14. Integrating Bean Validation in Java

In a Java application using Jakarta Bean Validation, the controller or framework can obtain the error set from BindingResult or the corresponding exception. A logging adapter should translate provider errors into the application's taxonomy.

Spring MVC pseudocode example:

~~~java
@PostMapping("/accounts")
public ResponseEntity<?> create(
        @Valid @RequestBody CreateAccountRequest request) {
    accountService.create(request);
    return ResponseEntity.accepted().build();
}

@ExceptionHandler(MethodArgumentNotValidException.class)
ResponseEntity<ProblemDetail> handleValidation(
        MethodArgumentNotValidException exception,
        HttpServletRequest request) {

    List<ValidationFailure> failures =
        mapToSafeFailures(exception.getBindingResult());

    validationLogger.record(
        routeTemplate(request),
        request.getMethod(),
        failures
    );

    return validationProblem(failures);
}
~~~

This is pseudocode that must be adapted to your Spring version and error contract. The key point is to map errors to a safe structure before logging. Do not pass the entire BindingResult or rejected value objects directly into the logger without control.

A log model can look like:

~~~java
record ValidationFailure(
    String category,
    String code,
    String fieldPath,
    String constraint
) {}
~~~

The mapper should use an allowlist for category/code, normalize the field path, and drop the rejected value. For nested paths or indices, convert them to a templated form if used for metrics.

### Separating Log Mappers from Response Mappers

API responses and internal logs do not necessarily contain the same information. A response may need a user-friendly message and field path; logs may need deployment version, request ID, and route template. Create two separate mappers from the same normalized violation set to avoid accidentally returning internal metadata to the client.

## 15. Do Not Log Messages as Identifiers

Default provider messages can change across versions, locales, or configurations. Messages can also contain information about the constraint and field, but they are not stable codes for aggregation.

Do not group dashboards by:

- Full message strings.
- Rejected values.
- Free-text exception messages.
- Internal class names.
- Full regex patterns.
- Raw property paths with arbitrary indices.

Group by registered categories and error codes instead. You can retain the provider constraint name as a bounded dimension or secondary log field to help developers locate the cause, while controlling versions and cardinality.

## 16. Baseline- and Rate-Based Alerting

Good alerts detect significant changes rather than firing on every validation error.

Signals include:

- Failure ratio exceeding baseline per endpoint.
- Rapid rise in a category compared to the previous window.
- A client version exhibiting an unusual failure rate.
- Critical endpoints experiencing more errors than normal.
- Multiple routes showing increased errors after a deployment.
- Validation failures accompanied by authentication failures or rate-limit events.

Alerts should include:

- Service, environment, method, and route template.
- Primary category/code.
- Failure count and request count within the window.
- Baseline or comparison with the prior period.
- Most recent deployment version.
- Link to a dashboard/log query using safe dimensions.
- Owner guidance and triage steps.

Do not set the same absolute threshold for every endpoint. High-traffic endpoints naturally have higher counts; low-traffic endpoints may need ratios and minimum sample counts to avoid noise.

If using anomaly detection, verify input data and cardinality. Never let raw client-controlled labels create a flood of series that destabilize the alerting system.

## 17. Sampling and Event Retention

Sampling can reduce log volume, but it must be applied intentionally. Uniformly sampling all validation failures can cause rare yet critical patterns to be missed.

Recommendations:

- Metric counters should capture all occurrences across bounded dimensions if the system supports it.
- Routine log events can be sampled or aggregated during high volume.
- Security-relevant events require a separate retention policy and may not be sampled in the same way.
- Internal validator/provider exceptions should not be heavily sampled if they affect service health.
- Emit a metric tracking sampled/dropped events so operators understand data completeness.
- Keep a small set of redacted samples for investigation without retaining raw payloads.

During a large burst, aggregate by window and route/category instead of writing one log record per violation. However, ensure a request ID or sample record remains available for investigation when needed.

## 18. Privacy, Retention, and Access Control

Validation logs can reveal personal data or internal structural details. Apply data minimization and purpose-based retention.

- Collect only the fields needed for operations and security.
- Redact tokens, cookies, passwords, and sensitive data.
- Restrict log access by role.
- Set distinct retention periods for operational logs and audit records.
- Encrypt log data in transit and at rest per system policy.
- Audit access or export of sensitive logs when required.
- Delete or aggregate data once retention expires.
- Do not put personal data into metric labels or public dashboards.

Do not use logs as a secondary storage repository for request bodies. If payloads must be stored to debug an integration issue, use a dedicated support mechanism with proper consent/authorization, redaction, short retention, and restricted access.

## 19. Testing Validation Monitoring

Tests must verify not only that validation rejects properly, but also that events are recorded with the right taxonomy and do not leak data.

| Test | Scenario | Expected Result |
|---|---|---|
| Required | Required field is missing | Correct REQUIRED category/code |
| Format | Pattern mismatch | Stable FORMAT code |
| Length | Exceeds max length | LENGTH is recorded |
| Nested field | Nested child field is invalid | Normalized field path |
| Multiple violations | Single request has multiple errors | Number of events/list items is capped |
| Route template | Requests have different IDs | Same route template label |
| Raw URL | Query contains a token | Does not appear in logs/metrics |
| Rejected value | Input contains password or PII | Not recorded |
| High cardinality | Many distinct user IDs/field values | Metric series remain bounded |
| Invalid JSON | Malformed body | Classified as parse error, not Bean Validation |
| Semantic failure | Valid pattern but non-existent ID | Separate domain failure |
| Provider exception | Validator throws internal error | Separate internal error event |
| CR/LF | Field contains newline/control chars | Log record is not forged |
| Correlation | Request passes through gateway | Request ID is verified and kept consistent |
| Sampling | Burst of validation errors | Full metrics; log sampling is measured |
| Alert | Failure rate rises above baseline | Alert includes route/category and owner |

### Checking Metric Cardinality

Generate multiple requests with varying path IDs and rejected values while targeting the same route template and error code. Verify that metrics only create series along approved dimensions and do not spawn new series per client value.

### Checking Log Redaction

Use synthetic data containing token markers, password markers, emails, and CR/LF sequences. Verify that secret markers do not appear in logs while field metadata remains sufficient to classify the failure. Never use real credentials in tests.

## 20. Triage Workflow for Unusual Validation Failure Spikes

When a dashboard detects a spike:

1. Identify the service, environment, route template, and method.
2. Check which category/error code is increasing.
3. Correlate the timing with deployments, schema changes, and client releases.
4. Inspect verified client types/versions or integration IDs.
5. Cross-check request counts, auth failures, rate-limit events, and proxy telemetry.
6. Review redacted log samples by request ID.
7. Distinguish between regression, contract drift, normal user data, and signs of abuse.
8. Choose an action: fix client/server, update the contract, improve UX, rate limit, or open a security investigation.
9. Document the decision and monitor rates after the change.

Do not raise limits or relax constraints merely to make dashboard errors drop. First determine whether the current contract matches product needs and whether the change would expand the attack surface.

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Logging only “invalid request” | Endpoint and cause are unknown | Taxonomy and route templates |
| Logging the entire request body | Leaks secrets/PII, increases cost | Metadata allowlist and redaction |
| Using raw URLs as metric labels | Cardinality explosion and query leaks | Route templates |
| Using messages as error codes | Dashboards shift with locale/provider | Stable error codes |
| Lumping parse, syntax, semantic, and auth errors | False alerts and slow triage | Separate taxonomies |
| Logging every error at ERROR | Alert noise, hides internal errors | Impact-based severity |
| Emitting unbounded events per violation | Log flooding | Cap violations and aggregate |
| Sampling all events uniformly | Drops rare signals | Event-class-based sampling |
| Trusting client headers for request identity | Forged metadata | Trusted proxy/context |
| Using rejected values for debugging | Log injection and privacy risk | Length buckets, codes, and redacted samples |

## 22. Implementation Checklist

- [ ] A stable, documented validation failure taxonomy exists.
- [ ] Transport, parse, syntax, semantic, authorization, and internal errors are separated.
- [ ] Method and route template/operation ID are logged; raw URLs are not used as metric labels.
- [ ] Structured logging is used with a versioned/owned event schema.
- [ ] Categories and error codes come from an allowlist, not generated from raw input/messages.
- [ ] Field paths are normalized; array indices do not create unbounded cardinality.
- [ ] Rejected values, passwords, tokens, cookies, and raw request bodies are not logged by default.
- [ ] Timestamps, severity, service, route, and request IDs come from trusted sources.
- [ ] Metrics use bounded dimensions; no user IDs, request IDs, or raw values.
- [ ] Request counts are recorded to compute failure ratios rather than relying only on absolute counts.
- [ ] Severity distinguishes normal client errors from validator/provider failures.
- [ ] Logs, metrics, and audit events have distinct purposes and retention policies.
- [ ] Correlation IDs are verified at trusted boundaries.
- [ ] Clear rate/size limits, aggregation, and sampling policies are defined.
- [ ] Log encoding prevents CR/LF and control-character forging.
- [ ] Dashboards and alerts use baselines, minimum sample counts, and clear ownership.
- [ ] Tests cover taxonomy, route templates, redaction, cardinality, parse-vs-validation, and alerts.
- [ ] Triage process checks deployment/client drift before relaxing validation rules.

Logging validation failures by category and endpoint turns input errors into actionable operational signals. Use a stable taxonomy, route templates, structured events, and bounded metric dimensions; keep rejected values and sensitive payloads out of default logs. Separate syntax errors, business errors, authorization failures, and internal errors so alerts reach the right owners at the right severity. Finally, test classification accuracy, privacy, log integrity, and cardinality so monitoring aids investigation without becoming a new source of risk.
