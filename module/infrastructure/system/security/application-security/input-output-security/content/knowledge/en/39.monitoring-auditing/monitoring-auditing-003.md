# Detecting Anomalous Input Without Logging Sensitive Payloads

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **Monitoring and Auditing** chapter. It guides how to identify anomalous input behaviors using metadata, error codes, statistics, and behavioral signals while protecting payloads that may contain passwords, tokens, cookies, personal information, account data, or malicious content. The goal is to enable operations teams to detect abuse, probing, injection attempts, and integration bugs without turning logs, metrics, or traces into a duplicate store of sensitive data.

Core principle: **record what happened and how anomalous it is, not the full data submitted by the user**. Use event schemas with pre-selected fields, limit data by purpose, redact at the source, govern log pipelines, and set detection thresholds based on frequency, error type, size, patterns, and context. Not logging payloads does not mean abandoning security telemetry; an application can still emit rich, actionable signals without storing raw content.

## 1. Why Detect Anomalous Input?

Invalid input can stem from many causes:

- Users entering an incorrect format or omitting data.
- Outdated clients no longer matching the API schema after an upgrade.
- Bugs in frontend, mobile apps, or integrated services.
- Bots or scripts probing endpoints, fields, and data types.
- Attackers attempting SQL injection, XSS, path traversal, template injection, or parser edge cases.
- A compromised account sending high volumes of unusual requests.
- Payloads crafted to exhaust CPU, RAM, or storage, or to stall parsers.
- An external data source changing formats or sending batches of malformed data.

A single invalid request is usually insufficient to conclude an attack. However, a sequence of events can reveal suspicious behavior: the same client repeatedly sending non-existent fields, trying multiple data types against the same endpoint, incrementally increasing payload size, repeating unusual encodings, or cycling rapidly across numerous resource IDs.

Input monitoring helps distinguish normal usage mistakes, integration errors, and behaviors requiring investigation. It also provides historical trend evidence to improve validation, rate limiting, and API contracts.

## 2. Why Not Log Raw Payloads?

Request bodies and headers can contain data that applications must never store in logs:

- Passwords, OTPs, recovery codes, API keys, bearer tokens, and session cookies.
- Authorization headers, CSRF tokens, or signed URLs.
- Emails, phone numbers, addresses, identifiers, and personal data.
- Document contents, images, uploaded files, or form inputs.
- Payment details, medical records, profiles, or sensitive business content.
- Query strings carrying access tokens, reset tokens, or private search terms.
- Attacker-controlled payloads containing exploit strings, control characters, or massive volumes of data.

Raw payloads can be replicated across many systems: application logs, reverse proxies, API gateways, APM traces, error trackers, SIEMs, dashboards, alert emails, backups, and data lakes. Once dispersed, purging every copy is extremely difficult.

Logs often have broader access permissions and longer retention than business databases. Therefore, logging raw payloads expands the number of systems capable of accessing sensitive data, creating insider risks, third-party vendor leaks, and retention policy violations.

Never log payloads even for temporary debugging unless an approved mechanism exists to restrict content, viewers, retention, and storage locations. Prioritize metadata sufficient to reproduce the error category without keeping real values.

## 3. Record Metadata Instead of Input Values

A useful event typically records:

- Timestamp and event type.
- Server-generated request/correlation ID.
- Route template and HTTP method, not the full URL with query string.
- Schema-constrained field name or field code.
- Failed validation rule/code.
- Expected data type and generalized observed data type.
- Length or size in defined units.
- Element count, object depth, or field count where relevant.
- Processing outcome: rejected, throttled, quarantined, or accepted with warning.
- Request source at the necessary level of detail with reduced sensitivity.
- API/schema version or handling component.

Example of a safer event:

~~~json
{
  "event": "input_validation_failed",
  "requestId": "req-8d7f...",
  "route": "/api/profiles",
  "method": "POST",
  "field": "email",
  "rule": "INVALID_FORMAT",
  "expectedType": "string",
  "observedType": "string",
  "length": 412,
  "outcome": "rejected"
}
~~~

This event identifies the endpoint, field, rule, and length of the rejected value. It does not log the actual email. Length itself can still be sensitive metadata in some contexts; record it only with a clear purpose, and prefer buckets over exact numbers.

Do not add generic fields such as payload, requestBody, rawValue, or exceptionMessage to the event schema. An arbitrary field easily becomes a bypass to log data that policy intends to exclude.

## 4. Designing an Allowlist-Based Event Schema

Log events should follow a schema governed like an API contract. Every field needs a defined name, type, purpose, sensitivity level, data source, and retention.

Example:

| Field | Source | Purpose | Rule |
|---|---|---|---|
| event | Server constant | Classify the event | Accepts only enum values. |
| requestId | Server | Correlation | Random ID containing no user data. |
| route | Route template | Group by endpoint | Never use raw URL/query. |
| method | HTTP server | Classify request | GET/POST/PATCH... |
| field | Schema validation | Locate frequently failing fields | Allowlisted field name or field code. |
| rule | Validator mapping | Identify failure reason | Stable code; never use exception text. |
| observedType | Type classifier | Detect mismatches | Use generalized labels only. |
| lengthBucket | Validator | Detect abnormal sizes | Bounded bucket; do not store value. |
| outcome | Server | Track decision | accepted/rejected/throttled. |
| principalRef | Auth layer | Analyze repeats per principal | Pseudonymous ID, only when needed and authorized. |

Do not let requests specify event names, route labels, severity, logger names, or arbitrary fields. If attackers control these fields, they can cause high metric cardinality, pollute dashboards, or inject forged records into monitoring systems.

Use server-side enums and mappings to convert internal errors into event codes. Whenever the schema changes, review its impact on privacy, retention, alerts, and dashboards before deployment.

## 5. Detecting Anomalies via Rules and Behavior

Input signals can be grouped by type:

| Signal Group | Examples | Monitoring Value |
|---|---|---|
| Schema/type mismatch | Sending object instead of string, unknown fields, invalid enums | Buggy client or probing. |
| Format/encoding | Invalid Unicode, control characters, inconsistent encodings | Parser edge cases or input manipulation. |
| Boundary | Strings, arrays, or objects exceeding limits | Resource abuse or validation bugs. |
| Repetition | Repeating the same rule failure multiple times | Automation, brute-force probing, or client bugs. |
| Distribution | Multiple distinct fields failing within a short window | Fuzzing or schema discovery. |
| Resource access | Probing many unrelated IDs or tenants | Enumeration or authorization probing. |
| Protocol | Unsupported Content-Type, malformed body | Client mismatch or parser probing. |
| Rate/volume | Sudden spikes in requests, bytes, or error rates | Bots, abuse, or integration incidents. |

A rule should describe the target behavior, time window, entity grouping, and response level. For example: a principal triggering many validation failures on the same route in a short window; an IP/network bucket probing multiple non-existent routes; or request volume exceeding thresholds alongside a rising parser error rate.

Do not conclude an attack solely from a special character or a single validation failure. Legitimate business data can contain quotes, brackets, Unicode, or payload-like strings. Classify based on schema, usage context, frequency, and combined signals.

## 6. Quantifying Anomalies Without Retaining Content

Several useful features can be represented as numbers or buckets:

- Byte length of the request body.
- Character length of text fields.
- Number of elements in an array.
- Number of unrecognized fields.
- Depth of parsed JSON/XML.
- Number of decode/normalization passes required.
- Ratio of validation failures to total requests.
- Number of distinct endpoints called within a window.
- Failure count per rule code.
- Parser output size or number of rejected records.

Buckets reduce granularity and cardinality. Example:

| Bucket | String Length |
|---|---:|
| 0 | Empty |
| 1_32 | 1–32 characters |
| 33_128 | 33–128 characters |
| 129_512 | 129–512 characters |
| 513_2k | 513–2,048 characters |
| over_2k | Over 2,048 characters |

Select buckets based on your schema and threat model. Do not log exact lengths when buckets suffice to detect the behavior. For binary or multipart payloads, measure byte counts and part counts; do not attempt full decoding just to emit telemetry.

Size limits must be enforced within parsers and request handlers, not merely detected after reading the entire request into memory. Telemetry observes events; it does not replace resource limits.

## 7. Do Not Log Query Strings, Headers, and Rejected Values by Default

Many frameworks enable default access logs that record the full request line or URL. Query parameters can carry tokens, emails, search terms, reset codes, or private data. Headers can carry cookies and authorization credentials.

Review the following:

- Reverse proxy access logs.
- Web server access logs.
- Framework request logging middleware.
- HTTP client/server debug logging.
- APM agents auto-capturing requests/responses.
- Exception trackers auto-attaching local variables.
- Gateway logs and WAF events.
- Application audit logs.

Prefer logging route templates, methods, statuses, durations, and byte counts. To distinguish endpoints, use route names like /api/users/{id} instead of actual URLs containing identifiers or queries. Never log Authorization, Cookie, Set-Cookie, Proxy-Authorization, token query parameters, or bodies by default.

Do not log rejected values in Spring or equivalent objects in other frameworks. Extract only controlled field names, mapped constraint codes, and approved metadata.

## 8. Redact at the Source, Do Not Rely Downstream

Redaction means removing or replacing sensitive data before writing or shipping events to other systems. Perform it as close to where the data originates as possible.

Do not rely entirely on a log collector or SIEM to strip secrets after the application has already emitted raw payloads. In the interim, the data has passed through agents, buffers, networks, queues, or intermediate storage.

Design by these principles:

1. Never place raw payloads into event objects.
2. Construct fields exclusively from allowlists and server-side enums.
3. Redact or drop sensitive fields before calling the logger.
4. Configure loggers and APMs not to auto-capture sensitive bodies or headers.
5. Validate downstream pipelines as a defense-in-depth layer.
6. Test log files, consoles, trace exporters, and alert payloads.

Regex-based redaction is an auxiliary layer, not a primary design. Tokens can appear in multiple encodings, nested objects, or exception messages. The safest approach is keeping sensitive data out of events from the outset.

## 9. Hashing and Pseudonymization: Use with Purpose

Sometimes you need to determine whether multiple events involve the same principal or identifier without storing the cleartext identifier. A pseudonymous reference can be used.

For example, instead of logging verbatim emails or IPs, the system can compute an HMAC using a dedicated secret key for telemetry:

~~~text
principalRef = HMAC-SHA-256(telemetryKey, canonicalPrincipalId)
~~~

Considerations:

- Unkeyed hashes of emails, phone numbers, or small-domain IDs can be reversed via dictionary attacks.
- HMAC with a protected secret key mitigates offline guessing from leaked logs.
- Pseudonyms still link activities of the same individual and may still qualify as personal data under applicable policies.
- Use a dedicated key for telemetry; never reuse signing keys, encryption keys, or application secrets.
- Plan for key rotation; rotating keys can break historical correlation unless a migration strategy exists.
- Apply domain separation/purpose-specific inputs to prevent linking the same reference across systems that should not share it.
- Never use an HMAC reference as a credential or authorization token.

Generate pseudonymous IDs only when there is a clear analytical purpose. When aggregating by IP without needing exact client identity, consider subnet buckets or network classes instead of full addresses. Even truncated IPs must be evaluated against privacy policies and context.

## 10. Distinguishing Logs, Metrics, and Traces

The three telemetry pillars have distinct uses and risks:

| Type | Best Used For | Risks to Control |
|---|---|---|
| Logs/events | Investigating a specific event with structured context | Can contain sensitive data and persist long-term. |
| Metrics | Tracking trends, rates, and thresholds | High label cardinality consumes resources and can leak identifiers. |
| Traces | Following execution flows across services | Span attributes, baggage, and events can accidentally capture payloads/headers. |

Metrics should use bounded labels such as route template, method, validation code, outcome, and service name. Never use raw user IDs, emails, request IDs, tokens, full URLs, or input values as labels. Each distinct value creates a new time series, risking overload of the metrics backend.

Traces should record span names, route templates, statuses, durations, and error codes. Never put request bodies, response bodies, authorization headers, cookies, or rejected values into span attributes or baggage. Audit auto-instrumentation configurations because agents can capture HTTP metadata that application code never explicitly logs.

Logs can hold richer event details than metrics, yet must obey the same data minimization and retention principles.

## 11. Structured Logging and Preventing Log Injection

Use structured logging so each event is a record with separate fields. Avoid concatenating raw input into log strings.

Example of what not to do:

~~~java
log.warn("Invalid input: " + rawValue);
~~~

This directly records an untrusted value that may contain passwords/PII, newlines, or control characters.

Replace it with an event containing selected fields:

~~~java
log.atWarn()
    .addKeyValue("event", "input_validation_failed")
    .addKeyValue("requestId", requestId)
    .addKeyValue("route", "/api/profiles")
    .addKeyValue("field", "email")
    .addKeyValue("rule", "INVALID_FORMAT")
    .addKeyValue("observedType", "string")
    .addKeyValue("lengthBucket", "129_512")
    .log("Input rejected by schema validation");
~~~

This example uses the SLF4J 2.x fluent key-value API; for other loggers/encoders, use an equivalent structured event mechanism. Never add rawValue, request bodies, or exception messages to the event.

Structured logging does not automatically redact data. If a payload is placed inside a JSON field, the serializer only escapes syntax; it does not scrub secrets. You must also escape newlines/control characters in allowed text fields so attackers cannot forge log lines or corrupt event structures in text sinks.

## 12. Java/Spring: Logging Validation Events Without Rejected Values

In Spring, MethodArgumentNotValidException contains FieldError objects, which can include rejected values. Extract only allowlisted field names and mapped constraint codes. Never serialize the entire exception or binding result.

Illustrative example:

~~~java
private void recordValidationFailure(
        String requestId,
        String routeTemplate,
        FieldError error) {

    String field = publicFieldNames.contains(error.getField())
            ? error.getField()
            : "unknown";

    String rule = mapConstraintCode(error.getCode());
    Object rejected = error.getRejectedValue();

    String observedType = classifyInputType(rejected);
    String lengthBucket = rejected instanceof CharSequence text
            ? bucketLength(text.length())
            : "not_applicable";

    log.atWarn()
            .addKeyValue("event", "input_validation_failed")
            .addKeyValue("requestId", requestId)
            .addKeyValue("route", routeTemplate)
            .addKeyValue("field", field)
            .addKeyValue("rule", rule)
            .addKeyValue("observedType", observedType)
            .addKeyValue("lengthBucket", lengthBucket)
            .log("Request rejected by validation");
}
~~~

The classifyInputType function should return only finite labels such as null, string, number, boolean, array, object, or unknown; do not log arbitrary class names. mapConstraintCode must map internal constraints to stable codes rather than using validator-generated messages. publicFieldNames is a schema-based allowlist, never populated from arbitrary payload field names.

This illustrative code must be adapted to your actual logger and Java version. Its purpose is to demonstrate building telemetry from metadata; never add error.getRejectedValue() to logs or responses.

## 13. Detecting Injection Attempts Without Storing Payloads

Suspicious behavior can be identified from structural signals:

- Repeatedly sending fields with incorrect types on the same endpoint.
- High frequency of requests rejected by parsers.
- Repeated invalid encodings or control characters in fields that disallow them.
- Persistent oversized strings or abnormally deep payloads.
- Sudden spikes in unrecognized fields.
- Numerous requests probing different routes or parameters within a short window.
- Elevated error rates immediately after a client version update.
- A principal exhibiting behavior significantly diverging from historical baselines.

You do not need to store injection payload strings to detect trends. You can record rule codes such as INVALID_ENUM, UNEXPECTED_CONTROL_CHAR, JSON_DEPTH_LIMIT, UNSUPPORTED_MEDIA_TYPE, or SCHEMA_FIELD_UNKNOWN.

However, do not classify an input as an injection merely because it contains quotes, brackets, <, >, slashes, or SQL keywords. Such characters can be legitimate in prose, names, or business content. Detection must rely on context and specific validation rules rather than generic character blacklists.

## 14. Baselines, Thresholds, and Time Windows

Static thresholds can be overly sensitive for systems with fluctuating traffic. Choose time windows and baselines tailored to each endpoint, principal type, and usage pattern.

Illustrative examples:

| Signal | Evaluation Method | Initial Response |
|---|---|---|
| Validation failures spike several times above baseline in 5 minutes | Error rate by route and client bucket | Trigger an investigation alert. |
| One principal triggers repeated failures on the same rule in a short window | Count events per pseudonymous principal reference | Throttle or require additional verification. |
| Request bodies repeatedly exceed limits | Byte buckets and rejection counts | Reject at ingress and apply rate limiting. |
| Many non-existent routes probed from a single source | Route template/status distribution | Increase monitoring or apply rate limiting. |
| Parser errors rise simultaneously across multiple instances | Aggregate by service/version | Check rollouts, dependencies, or anomalous traffic. |

Exact numbers must be calibrated with real data rather than copied across endpoints. Upload, search, login, and administrative APIs have different traffic distributions.

Use rolling windows, percentiles, or time-of-day baselines where appropriate. You can require multiple independent signals before firing high-severity alerts to reduce false positives. Never delay blocking a request that breaches a hard limit just because its anomaly score is low; hard limits must still be enforced synchronously at the request boundary.

## 15. Distinguishing Anomaly Detection from Validation and Enforcement

These three layers have distinct responsibilities:

- **Validation:** decides whether input satisfies schemas and business rules.
- **Enforcement:** rejects, throttles, quarantines, or demands verification when policy is violated.
- **Monitoring/anomaly detection:** observes events, spots trends, and alerts on abnormal behavior.

Do not wait for the monitoring system to detect an issue before rejecting oversized payloads. Validation and resource limits must execute synchronously in the request path.

Likewise, do not automatically block users solely because of a high anomaly score when the signal could be a client bug or product change. For unambiguous rules like exceeding hard body limits, reject directly. For ambiguous behaviors, increase telemetry, apply cautious rate limiting, or require step-up verification per risk policy.

Anomaly detection is a decision-support signal, not definitive proof of malicious intent.

## 16. IPs, User IDs, and Identifiable Dimensions

IP addresses, user IDs, device IDs, and tenant IDs can constitute personal or sensitive data depending on context. Record only the dimensions necessary for investigation.

Options:

- Use pseudonymous principal references instead of emails or usernames.
- Use HMAC references when correlating events for the same principal is required.
- Truncate IPs to subnets or network buckets when sufficient for the goal.
- Use route templates instead of URLs containing resource identifiers.
- Omit full device fingerprints or User-Agents from routine events when unnecessary.
- Restrict access to dimensions capable of re-identification.
- Define shorter retention periods for detailed data.

Do not assume truncated IPs or hashed IDs are anonymous in all cases. Linking with external datasets can still enable re-identification. Follow applicable privacy policies, legal bases, and internal organizational regulations.

## 17. Protecting the Log Pipeline and Alerting System

Even minimized events require protection:

- Transmit logs over encrypted and authenticated channels.
- Enforce role- and purpose-based access control; do not grant all developers read access to all security events.
- Separate security logs from routine debug logs when operational requirements differ.
- Encrypt storage and backups.
- Enforce retention, deletion, and legal holds per policy.
- Audit log search, export, and download actions.
- Bound event sizes and queue/buffer capacities.
- Monitor log loss, drop rates, and collector availability.
- Never include payloads in alert emails, chat notifications, or automated tickets.
- Ensure dashboards do not display sensitive identifiers to unauthorized viewers.

A saturated log pipeline or attacker-induced cardinality explosion can cause critical events to be dropped. Set quotas and priorities for critical security events, monitor collector health, and alert when telemetry is dropped.

## 18. Sampling and Retaining Critical Events

Sampling lowers volume, yet risks missing rare or high-value signals. Differentiate clearly:

- Successful access logs can be sampled based on traffic and operational needs.
- Common validation failures can be aggregated by bucket and time window.
- High-severity security events, such as confirmed credential abuse or serious policy violations, may require retaining every individual event per policy.
- Payloads exceeding hard limits should emit metadata events even though the request body is discarded.
- Repeated events can be aggregated to prevent log floods while preserving counts, first/last seen timestamps, and severity.

Do not sample randomly prior to classification if doing so could drop investigable events. Perform minimal classification first, then apply event-class-based sampling and aggregation.

If samples must be kept for debugging, use synthetic data or test fixtures only. Do not store raw production payloads in routine logs; if a special forensic workflow exists, it must have explicit approval, access control, encryption, scope, and expiration.

## 19. Alerts Must Have Clear Context and Actions

An actionable alert should answer:

- Which signal crossed its threshold?
- When did it start and end?
- Which route/service/version is affected?
- What is the event count and ratio compared to baseline?
- Which rule codes stand out?
- Does it affect one principal bucket or many clients?
- Were there concurrent deployments or dependency changes?
- Who is the owner, and what is the first investigation step?

Alerts must never include payloads, tokens, emails, or rejected values. Include only event codes, counts, route templates, appropriate request references, and links to role-restricted dashboards.

Avoid firing separate alerts for individual routine validation failures. Use aggregation, deduplication, and severity levels to prevent alert fatigue. An alert without an owner or next step will quickly be ignored.

## 20. Retention, Deletion, and Purpose Limitation

Telemetry must have retention aligned with its purpose. Never retain detailed events indefinitely just because storage is available.

Define:

- Retention periods for security events and access logs.
- Lifetimes for pseudonymous identifiers and associated keys.
- Deletion workflows for retention expiration or valid erasure requests.
- Legal hold rules during active incidents.
- Who is authorized to export and share events.
- Whether data is used for internal analytics or model training, and whether a separate policy governs it.
- How copies are purged across backups, archives, SIEMs, and data lakes.

Never use security logs as a payload archive replacing the database. When an incident demands detailed forensic data, invoke a controlled workflow rather than expanding default collection to every request.

## 21. Testing to Prove Payloads Never Leak into Telemetry

Tests must not merely assert that the logger was called. Inject synthetic markers into sensitive positions and inspect every sink capable of receiving events.

Example fixture:

~~~text
password marker: SECRET_PASSWORD_MARKER
token marker: SECRET_TOKEN_MARKER
email marker: PRIVATE_EMAIL_MARKER
payload marker: RAW_INPUT_MARKER
path marker: INTERNAL_PATH_MARKER
~~~

Test cases:

- Validation failure requests containing synthetic passwords/tokens in the body.
- Authorization headers and cookies containing markers.
- Query strings containing reset tokens or private data.
- Rejected values containing newlines, tabs, Unicode, and very long strings.
- Exception messages containing synthetic markers.
- Multipart filenames and parser errors containing internal paths.
- APM/trace auto-instrumentation checking for captured bodies or headers.
- Alert payloads and dashboards confirming no raw values are displayed.
- Event schemas rejecting fields outside the allowlist.
- Redaction failing closed when schemas or fields are unrecognized.

Expected outcome: markers never appear in logs, metric labels, traces, alerts, or error trackers; events still contain request ID, route template, rule code, size bucket, and outcome sufficient for investigation.

Use synthetic markers; never use production secrets in tests. Test both success and failure paths, as many loggers only dump raw payloads along exception paths.

## 22. Java Example for Testing Log Events

Use a test appender or log capture to verify that emitted events contain approved metadata and exclude rejected values:

~~~java
@Test
void validationEventDoesNotContainRejectedValue() {
    String marker = "SECRET_PASSWORD_MARKER";

    FieldError error = new FieldError(
            "profileRequest",
            "email",
            marker,
            false,
            new String[] {"Email"},
            null,
            "invalid"
    );

    auditService.recordValidationFailure(
            "req-test-123",
            "/api/profiles",
            error
    );

    String capturedLog = testAppender.eventsAsText();

    assertThat(capturedLog).contains("input_validation_failed");
    assertThat(capturedLog).contains("req-test-123");
    assertThat(capturedLog).contains("INVALID_FORMAT");
    assertThat(capturedLog).doesNotContain(marker);
}
~~~

Adapt the FieldError constructor, appender, and assertions to match your project's Spring and SLF4J versions. The essential goal is inspecting the final serialized log output rather than only checking the event object prior to encoding.

Add tests for trace exporters and gateway logs if those components automatically collect HTTP metadata.

## 23. Common Mistakes

- **Logging raw bodies for debugging:** creates copies of sensitive data across multiple systems.
- **Redacting only at the SIEM:** data has already left the application and passed through buffers or collectors.
- **Hashing emails with unkeyed SHA-256:** small-domain values remain vulnerable to dictionary attacks.
- **Using raw URLs as metric labels:** causes high cardinality and can leak query tokens.
- **Logging rejected values from validation exceptions:** field errors can contain passwords or PII.
- **Treating every quote or special character as an attack:** creates false positives and obscures context.
- **Blocking users over a single validation error:** normal client mistakes get misclassified as abuse.
- **Sampling all events uniformly:** can drop critical security events.
- **Putting request IDs or user IDs into metric labels:** drives unnecessary cardinality growth.
- **Letting APMs auto-capture bodies/headers:** bypasses application logging policies.
- **Including payloads in alerts:** spreads sensitive data into emails, chats, and tickets.
- **Retaining logs indefinitely:** amplifies blast radius if log storage suffers unauthorized access.
- **Skipping tests on final log output:** formatters, encoders, or middleware can inject unexpected data.

## 24. Implementation Checklist

- [ ] Every input anomaly event has a clear purpose.
- [ ] Event schemas use allowlisted fields and server-side enums.
- [ ] Route templates, methods, rule codes, type/size metadata, and outcomes are logged.
- [ ] Request bodies, rejected values, passwords, tokens, cookies, and raw query strings are never logged.
- [ ] Exception messages and stack traces are kept out of public channels and inappropriate sinks.
- [ ] Redaction happens at the source; downstream redaction acts only as an auxiliary layer.
- [ ] Length/size buckets are used when exact counts are unnecessary.
- [ ] Pseudonymous identifiers use dedicated HMAC/keys for correlation; unkeyed hashes are never used for small-domain data.
- [ ] Metric labels stay within bounded cardinality; no raw user IDs, request IDs, or input values.
- [ ] Traces and APMs do not auto-capture sensitive bodies or headers.
- [ ] Per-endpoint baselines, rolling windows, thresholds, and deduplication are configured.
- [ ] Multiple signals are combined to lower false positives; hard limits remain enforced synchronously.
- [ ] IP/user/device dimensions are minimized and governed by privacy policies.
- [ ] Log pipelines enforce encryption, access control, auditing, quotas, and retention.
- [ ] Alerts include only necessary metadata, with clear owners and next steps.
- [ ] Sampling/aggregation never drops high-severity events.
- [ ] Synthetic marker tests cover logs, metrics, traces, APMs, and alerts.
- [ ] Tests exercise validation failures, parser errors, exceptions, and successful requests.

## 25. Conclusion

It is possible to detect anomalous input without storing payloads by logging structured events, stable validation codes, route templates, data types, size buckets, frequencies, and outcomes. Design events around allowlists, redact at the source, and verify logs, metrics, traces, APMs, and alerting pipelines. Use baselines and multi-signal correlation to separate client mistakes from suspicious activity; enforce validation and resource limits synchronously in the request path. Pseudonymization, sampling, and retention must each have clear purposes, bounds, and independent controls. Sound telemetry supports thorough incident investigation without turning monitoring into a repository of sensitive raw payloads.
