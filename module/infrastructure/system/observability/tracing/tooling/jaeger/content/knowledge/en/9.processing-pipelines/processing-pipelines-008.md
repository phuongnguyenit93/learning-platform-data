# Stripping Sensitive Information Before Exporting to Storage

Traces can carry far more data than operations teams need for latency and error analysis: access tokens, cookies, emails, phone numbers, payment details, SQL statements with literal values, URLs with query strings, or exception contents. When the collector writes these spans intact into Jaeger storage, sensitive data can surface in the UI, APIs, backups, and any system granted trace-read access.

Jaeger v2 processes traces through an OpenTelemetry Collector-based pipeline. This is an appropriate place to normalize or remove certain attributes before the exporter writes data to storage. Nevertheless, the best control still begins at instrumentation: avoid collecting data unnecessary for observability in the first place. Collector processors act as a secondary safeguard for data already generated and sent to the collector.

This lesson focuses on identifying places where sensitive data can reside, using Jaeger v2's Attributes Processor to remove or transform span attributes, distinguishing Filter Processor from redaction, and deploying the Redaction/Transform Processor from OpenTelemetry Collector Contrib when advanced policies are needed. You will also learn how to verify processed data, build fail-closed pipelines, and prevent sensitive data from leaking through a secondary exporter or pipeline.

## Learning Objectives

After this lesson, you will be able to:

- Identify sensitive data across spans, resources, events, links, span names, and status descriptions.
- Apply data minimization at instrumentation before data is emitted.
- Use the Attributes Processor to delete, replace, or hash specific span attributes.
- Use patterns to handle groups of attributes with variable names.
- Distinguish attribute redaction from dropping whole spans with the Filter Processor.
- Understand allowlists, blocked keys/values, and limitations of the Redaction Processor.
- Identify components included in the Jaeger binary and when OTel Collector Contrib or a custom distribution is required.
- Order processors properly ahead of every exporter.
- Test using synthetic fixtures, inspect logs/metrics, and prove sensitive data never reaches storage.
- Establish workflows for changing, reviewing, and rolling back data sanitization policies.

## 1. Why Sanitize Traces Before Storage?

Traces exist to explain which services a request traversed, where time was spent, and at which step errors occurred. In most cases, investigators only need the service, operation, duration, status, error code, query type, or normalized route. They rarely need tokens, passwords, full email addresses, request bodies, or literal SQL parameter values.

A span can carry many types of information:

| Telemetry Location | Example | Risk |
|---|---|---|
| Span attributes | `user.email`, `http.request.header.authorization` | Exposes identity, credentials, or sessions |
| Resource attributes | hostname, command line, cloud account ID | Exposes infrastructure or environment details |
| Span name | `GET /users/alice@example.com` | Sensitive data embedded right in operation name |
| Span events | exception message, stack trace, event payload | Exposes input data or error payloads |
| Span links | attributes attached to links | Exposes metadata from related tasks |
| Status description | error messages containing emails or queries | Exposes sensitive content inside error descriptions |
| URL | query strings containing tokens or user info | Exposes secrets inside full URLs |
| Database statement | SQL containing literal emails, card numbers, or identifiers | Exposes business data and payment info |

For instance, a payment endpoint trace might contain:

```text
service.name = payment
http.request.method = POST
http.route = /payments
http.request.header.authorization = Bearer eyJ...
user.email = customer@example.test
db.statement = SELECT * FROM customers WHERE email='customer@example.test'
```

To troubleshoot errors, ops teams may only need `service.name`, `http.request.method`, `http.route`, status code, and duration. Tokens, emails, and SQL literals do not belong in the trace.

If sensitive data has already been written to storage, stripping attributes in a new configuration does not alter old traces. Pre-existing data must be handled via backend retention, purge, backup, and access-control policies.

### Data minimization at the source

Prefer preventing sensitive data from ever being generated:

- Do not instrument request/response bodies without a clear observability purpose.
- Do not capture authorization headers, cookies, API keys, or custom headers carrying personal data.
- Use route templates like `/users/{userId}` instead of URLs containing real values.
- Record database operations or query templates instead of literal-bound statements.
- Use error codes or exception types instead of messages containing user data.
- Retain only resource attributes genuinely needed to identify services and environments.
- Review auto-instrumentation because libraries may automatically add attributes outside application code.

Collector processors serve as an extra safeguard for data that reaches the collector. If data must be stripped before leaving a trusted network zone, place the sanitizing collector inside that zone, ahead of forwarding to Jaeger or external backends.

## 2. Placement of Sanitization in the Jaeger v2 Pipeline

Jaeger v2 uses the OpenTelemetry Collector pipeline. A typical trace pipeline:

```mermaid
flowchart LR
    A["Application / SDK"] -->|OTLP| B["OTLP receiver"]
    B --> C["Sanitizing processor"]
    C --> D["Batch processor"]
    D --> E["Jaeger storage exporter"]
    E --> F["Trace storage"]
    F --> G["Jaeger Query / UI"]
```

Processors sit after the receiver and before the exporter. When spans arrive, processors inspect and modify data in collector memory. The exporter receives only the span version produced after preceding processors complete.

In Jaeger v2 configuration, `service.pipelines.traces.processors` determines which processors run and in what order. Merely declaring a processor under `processors` does not activate it.

Order example:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [jaeger_storage_exporter]
```

Here `attributes/sanitize` runs before `batch`. Batch groups sanitized spans and forwards them to the storage exporter.

If a pipeline has multiple exporters, multiple branches, or separate pipelines, ensure every path to storage passes through sanitization policies. One safe pipeline will not protect a secondary branch if that branch forwards raw data to another exporter.

### Distinguishing collector from Jaeger storage

Jaeger ingests and stores traces; processors run in the collector pipeline before writes occur. The Jaeger UI is not a redaction boundary. Hiding an attribute in the UI does not mean the attribute was removed from storage or APIs.

Verify data at the exporter or backend boundary in test environments. Do not rely solely on UI screens, since fields can remain present in stored records or API responses.

## 3. Attributes Processor: Built-In Sanitization in Jaeger v2

Jaeger v2.23 architecture documentation lists the Attributes Processor among bundled OpenTelemetry components. This processor can filter, rewrite, or enrich span attributes. Common actions include:

| Action | Effect | Example |
|---|---|---|
| `delete` | Removes attribute | Delete `user.email` |
| `update` | Replaces value when key already exists | Change `url.full` to `[REDACTED]` |
| `upsert` | Inserts or updates | Set flag `data.redacted=true` |
| `hash` | Hashes existing value | Hash `user.email` when correlation is needed |
| `extract` | Extracts values via regex to another key | Extract normalized route from URL |
| `convert` | Converts data type | Convert status code to integer |

Actions execute in declared order. For sensitive data, prefer deleting or replacing. Hashing should only be used for concrete analytical needs after assessing input-domain risks.

### Example deleting and replacing attributes

Add the processor to Jaeger v2 configuration:

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: http.request.header.set-cookie
        action: delete
      - key: user.email
        action: delete
      - key: user.full_name
        action: delete
      - key: db.statement
        action: delete
      - key: url.full
        value: "[REDACTED]"
        action: update
      - key: data.redacted
        value: true
        action: upsert

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [jaeger_storage_exporter]
```

In this example:

- Authorization, cookie, and set-cookie headers are deleted.
- Email, full name, and SQL statement are deleted.
- Full URL is replaced with a static string.
- The `data.redacted=true` flag marks spans that traversed the processor.

This configuration handles only listed keys. If instrumentation emits other keys, such as `http.request.header.x-api-key` or `payment.card.number`, those keys can still slip through. Inspect actual emitted attributes and update policies accordingly.

### Deleting by pattern

The Attributes Processor supports patterns for `delete` or `hash` actions. This helps when attribute names vary:

```yaml
processors:
  attributes/sanitize:
    actions:
      - pattern: "(?i).*(password|passwd|secret|token|api[_-]?key|authorization).*"
        action: delete
      - key: user.email
        action: delete
```

The pattern above matches keys whose names contain password, secret, token, api key, or authorization case-insensitively. Test patterns against real key lists; overly broad regexes can delete legitimate attributes, whereas overly narrow regexes can miss naming variants.

For sensitive data, an explicit key allowlist is usually easier to audit than a complex blacklist pattern. When relying on blacklists alone, test many field-name variants and review new instrumentation periodically.

### Hashing instead of deleting

If you need correlation by identifier without storing the raw value, you can hash it:

```yaml
processors:
  attributes/pseudonymize:
    actions:
      - key: user.email
        action: hash
      - key: user.id
        action: hash
```

The Attributes Processor uses SHA-2-256 for the `hash` action. Hashing does not automatically equate to secure anonymization. Emails, phone numbers, or low-entropy IDs can be reversed via dictionary or brute-force attacks. If identifier correlation is unnecessary, outright deletion is safer.

When keyed pseudonymization is needed, evaluate HMAC using a securely managed secret in a supporting processor, such as Collector Contrib's Redaction Processor. Never use hashing for passwords, tokens, or credentials where there is no legitimate reason to retain a stable fingerprint.

## 4. Resource Attributes and Other Parts of a Span

The Attributes Processor focuses on span attributes. Sensitive data can also reside outside that map.

| Location | Examples | Handling |
|---|---|---|
| Span attributes | `user.email`, `db.statement` | Attributes Processor |
| Resource attributes | `host.name`, `process.command_line`, cloud account | Avoid collecting at source; use resource processor or transform if supported by distribution |
| Span name | Dynamic URL, email, or user ID | Normalize span names in instrumentation or use transform |
| Span event attributes | `exception.message`, `exception.stacktrace` | Sanitize events at source or use transform processor supporting span-event context |
| Span links | Attributes on links | Inspect instrumentation; use processor supporting link context if needed |
| Status description | Exception message carrying user data | Normalize messages at source or use transform when component supports it |
| Baggage | Tenant ID, email, session metadata | Never put sensitive data into baggage; control propagators and span-attribute conversion |

For instance, deleting `user.email` from span attributes does not automatically remove the same value if it also appears in the span name or an exception event. Define sanitization scope across the whole data model, not just a single attribute list.

### Resource processor

If your Jaeger binary or Collector distribution includes the Resource Processor, you can sanitize resource attributes with it:

```yaml
processors:
  resource/sanitize:
    attributes:
      - key: process.command_line
        action: delete
      - key: host.name
        action: delete
      - key: cloud.account.id
        action: delete
```

Then add `resource/sanitize` to the traces pipeline before the exporter. This component may not exist in every distribution or version. Check with `jaeger components` and run `jaeger validate` before deployment. If absent, place an OpenTelemetry Collector carrying the needed component in front of Jaeger or eliminate the data at source.

### Span names and exceptions

Span names should describe the operation type, not per-request data. Examples:

| Avoid | Prefer |
|---|---|
| `GET /users/alice@example.com` | `GET /users/{userId}` |
| `SELECT * FROM users WHERE email='...'` | `SELECT users by email` |
| `payment failed for card 4111...` | `Authorize payment` |

Exception messages and stack traces can expose URLs, queries, filenames, input values, or user data. When full text is unnecessary, record the exception type, error code, and a normalized message. This stops sensitive data before processors even need to act.

## 5. Redaction Processor: Allowlisting and Value Masking

The Redaction Processor in OpenTelemetry Collector Contrib supports broader policies than the Attributes Processor:

- Retains keys in an allowlist and drops disallowed keys.
- Masks values of keys matching blocked key patterns.
- Masks value substrings matching blocked value patterns.
- Permits exceptions via allowed values.
- Optionally hashes values using hash functions or HMAC.
- Can set summary mode to silent to avoid recording masked attribute names onto spans.

According to component docs, the Redaction Processor is currently Beta for traces while Alpha for logs and metrics. Distribution docs list it in Collector Contrib and Kubernetes distributions. The Jaeger v2.23 component list names Attributes Processor and Filter Processor, but does not list Redaction Processor. Do not assume standard Jaeger images include the `redaction` component.

If you need the Redaction Processor, place OpenTelemetry Collector Contrib ahead of Jaeger or build a custom Jaeger/Collector distribution containing it. Verify actual components before applying configuration.

### Allowlist example

The configuration below retains a known set of required span attributes:

```yaml
processors:
  redaction/sanitize:
    allowed_keys:
      - http.request.method
      - http.route
      - http.response.status_code
      - db.system.name
      - db.operation.name
      - error.type
    redact_all_types: true
    blocked_key_patterns:
      - "(?i).*(authorization|cookie|password|passwd|secret|token|api[_-]?key).*"
    blocked_values:
      - "(?i)Bearer\s+[A-Za-z0-9._~+/-]+=*"
    masking_string: "[REDACTED]"
    summary: silent
```

With an allowlist configuration, span attributes absent from `allowed_keys` are deleted. This is a fail-closed approach: new keys added by instrumentation are not automatically sent to the backend until reviewed and added to the allowlist.

`redact_all_types: true` tells the processor to inspect non-string values via their string representation. This helps when headers or attributes have array/numeric types; test actual data types and performance impact before enabling.

Assess operational impact before enabling a broad allowlist in production. Valid keys omitted from the list get stripped, potentially reducing troubleshooting capability. Start with test payloads, audit truly necessary keys, and roll out environment by environment.

### Allowing all keys while masking sensitive fields

If you need to preserve most attributes and mask only sensitive keys/values:

```yaml
processors:
  redaction/sanitize:
    allow_all_keys: true
    redact_all_types: true
    blocked_key_patterns:
      - "(?i).*(authorization|cookie|password|passwd|secret|token|api[_-]?key).*"
    blocked_values:
      - "(?i)Bearer\s+[A-Za-z0-9._~+/-]+=*"
      - "[0-9]{13,19}"
    masking_string: "[REDACTED]"
    summary: silent
```

When `allow_all_keys: true`, `allowed_keys` no longer applies; blocked values are still processed. The long numeric pattern illustrates matching card-like shapes. That regex can falsely match legitimate IDs or business numbers, so test against representative data and tune for your schema.

### Allowed values can override blocked values

When configuring `allowed_values` alongside `blocked_values`, values matching the allowlist can be retained even if they also match a blocked pattern. This can create unintended exceptions.

For example, a pattern permitting internal emails could let emails pass even when a broad pattern blocks email addresses. Carefully review allow/deny rule precedence and order. Never leave overly broad allowed values enabled for testing convenience in production.

### HMAC for pseudonymization

For low-entropy data such as IP addresses or sequential user IDs, unkeyed hashes are vulnerable to reversal. The Redaction Processor supports HMAC SHA-256 or HMAC SHA-512; the key must come from a secret source and meet the processor's length requirements.

Example:

```yaml
processors:
  redaction/pseudonymize:
    allow_all_keys: true
    blocked_values:
      - "(?:[0-9]{1,3}\.){3}[0-9]{1,3}"
    hash_function: hmac-sha256
    hmac_key: "${env:REDACTION_SECRET_KEY}"
    summary: silent
```

The `REDACTION_SECRET_KEY` variable must be supplied securely to the collector process. Never place keys in committed YAML, container images, command lines, or logs. Collectors needing consistent pseudonymization results must share a uniformly managed key; rotating the key changes hashes and breaks historical correlation.

## 6. Redaction Processor in a Collector Ahead of Jaeger

Because Redaction Processor is not listed among Jaeger v2.23 components, the following example targets an OpenTelemetry Collector Contrib placed in front of Jaeger. This collector receives OTLP from applications, sanitizes spans, and exports OTLP to Jaeger.

```mermaid
flowchart LR
    A["Application"] -->|OTLP| B["OTel Collector Contrib"]
    B --> C["Redaction Processor"]
    C --> D["Batch"]
    D -->|OTLP| E["Jaeger v2 Collector"]
    E --> F["Jaeger storage"]
    F --> G["Jaeger Query / UI"]
```

Illustrative configuration example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  redaction/sanitize:
    allowed_keys:
      - http.request.method
      - http.route
      - http.response.status_code
      - db.system.name
      - error.type
    redact_all_types: true
    blocked_key_patterns:
      - "(?i).*(authorization|cookie|password|secret|token|api[_-]?key).*"
    blocked_values:
      - "(?i)Bearer\s+[A-Za-z0-9._~+/-]+=*"
    masking_string: "[REDACTED]"
    summary: silent

  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [redaction/sanitize, batch]
      exporters: [otlp/jaeger]
```

In this example, `jaeger-collector:4317` is the DNS name of the Jaeger Service exposing an OTLP/gRPC receiver. `tls.insecure: true` is only appropriate for testing inside trusted networks without TLS; production requires TLS configuration and proper certificate verification.

This configuration sanitizes only span attributes per Redaction Processor rules. If sensitive data appears in span names, resources, events, or status descriptions, add corresponding sanitization steps or prevent generating that data in applications.

When using a custom Jaeger distribution, you can embed the Redaction Processor directly inside the Jaeger pipeline after building and verifying the component. Never copy a `redaction` config into a standard Jaeger binary and assume it will run.

## 7. Transform Processor and OTTL for Complex Cases

The Transform Processor uses OpenTelemetry Transformation Language (OTTL) to handle more flexible conditions and transformations. For instance, deriving a pseudonymous key from an attribute and then deleting the raw value, or deleting fields inside span events.

The `transform` component normally comes from OpenTelemetry Collector Contrib. Verify it exists in your running distribution before using it. Do not assume every Jaeger v2 image carries the same set of processors.

Illustrative example in a Collector distribution containing the Transform Processor:

```yaml
processors:
  transform/sanitize:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - set(attributes["user.id.pseudonymous"], SHA256(attributes["user.id"])) where attributes["user.id"] != nil
          - delete_key(attributes, "user.id")
          - delete_key(attributes, "user.email")
          - delete_key(attributes, "http.request.header.authorization")
      - context: spanevent
        statements:
          - delete_key(attributes, "exception.message")
          - delete_key(attributes, "exception.stacktrace")
```

Here, the first statement computes the hash before deleting the original ID. For small value spaces, unkeyed SHA-256 remains susceptible to reversal; if keyed pseudonymization is required, use a securely managed HMAC mechanism.

`error_mode: propagate` propagates execution errors up the pipeline rather than silently skipping them. For mandatory data protection policies, avoid error modes that skip failed transformations and keep exporting raw spans. Verify processor error behavior and test to guarantee batches are not forwarded when critical sanitization steps fail.

### Replacing part of a URL

If you only want to keep the path and strip the query string, generating route templates at source is best. When handling this in the collector, the Transform Processor can rewrite values via regex:

```yaml
processors:
  transform/url:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - replace_pattern(attributes["url.full"], "\\?.*$", "?[REDACTED]") where attributes["url.full"] != nil
```

The regex preserves the portion before the question mark and replaces the query string. Test with URL-encoded strings, multiple question marks, fragments, and varied URL shapes. Do not rely on this regex alone if URLs can carry credentials in user-info or sensitive data inside path segments.

## 8. Filter Processor: When Whole Spans Must Be Dropped

The Filter Processor drops entire spans or span events matching conditions. It is useful when an entire class of spans must never be stored, though it is not a replacement for sanitizing attribute values.

Example dropping spans carrying a prohibited data classification:

```yaml
processors:
  filter/restricted:
    error_mode: propagate
    traces:
      span:
        - 'attributes["data.classification"] == "restricted"'
```

Dropping spans can leave traces missing a link and break timeline completeness. Jaeger architecture explicitly warns that the Filter Processor can yield broken traces. Use it only when policy mandates dropping the entire span and ops teams accept the analytical trade-off.

If you only need to strip `user.email` or mask a token, use an attribute-sanitizing processor. Do not drop entire traces when a single attribute can be safely removed.

## 9. Choosing a Processor by Scenario

| Requirement | Appropriate Processor | Notes |
|---|---|---|
| Delete fixed keys like email or cookie | Attributes Processor | Listed in Jaeger v2.23 components |
| Replace a value with a fixed string | Attributes Processor | Use `update` for existing keys |
| Hash an attribute for correlation | Attributes Processor | Unkeyed SHA-2-256; not strict anonymization |
| Delete keys by pattern | Attributes Processor | Test regex to avoid misses or false positives |
| Allowlist keys and mask values by regex | Redaction Processor | Collector Contrib/K8s; check distribution and stability |
| Handle event fields or complex expressions | Transform Processor | Requires distribution with transform and OTTL |
| Delete resource attributes | Resource Processor or Transform | Verify availability; prefer not collecting at source |
| Drop whole spans | Filter Processor | Can leave traces incomplete |
| Avoid collecting data from the start | Instrumentation/SDK | Highest-priority control layer |

There is no need to enable every processor in every pipeline. Pick the simplest approach satisfying policy, then verify post-processing data and collector performance.

## 10. Processor Order and Export Paths

Processor order dictates what downstream receives. Sanitization processors must run before the exporter and before any branch capable of writing data.

A common order:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - attributes/sanitize
        - batch
      exporters: [jaeger_storage_exporter]
```

The memory limiter can sit early to control memory pressure. Sanitization runs before batching and exporting. When using multiple transformation processors, order them by data dependency: for instance, compute pseudonymous values before deleting original keys.

### Pipelines with multiple exporters

Suppose the same trace goes to Jaeger and a secondary archive exporter. Both destinations must receive sanitized data. If you create two separate pipelines from a receiver, place protective processors in each pipeline.

```mermaid
flowchart TB
    A["OTLP receiver"] --> B["Sanitize"]
    B --> C["Batch"]
    C --> D["Jaeger exporter"]
    C --> E["Archive exporter"]
    D --> F["Jaeger storage"]
    E --> G["Archive storage"]
```

If a secondary branch attaches ahead of sanitization or uses a separate receiver bypassing policy, raw data can still be stored. Diagram every path from receivers to exporters, including Kafka, debug exporters, file exporters, and auxiliary pipelines.

### Debug exporter and logs

The debug exporter can print spans into collector logs to aid testing. If enabled ahead of sanitization, logs become a leak vector for sensitive data. Use only synthetic data in test environments and never turn on full-attribute verbosity in production.

Processor error logs also require scrutiny. Avoid summary or diagnostic metadata configurations that list sensitive attribute names if the key names themselves reveal details. With the Redaction Processor, `summary: silent` disables processor-generated summary attributes.

## 11. Testing Sanitization Policies

Never deploy a data-protection policy purely because YAML validates. Send spans carrying known synthetic values, then inspect data after processors and at storage.

### Test fixture data

Create sample spans with synthetic values:

| Key | Synthetic Input Value | Expected Result |
|---|---|---|
| `http.request.header.authorization` | `Bearer TEST_TOKEN_123` | Deleted or masked |
| `http.request.header.cookie` | `session=TEST_SESSION` | Deleted |
| `user.email` | `demo@example.test` | Deleted or pseudonymized |
| `db.statement` | `SELECT ... 'demo@example.test'` | Deleted or normalized |
| `url.full` | `https://example.test/pay?token=TEST_TOKEN_123` | Query stripped or whole URL replaced |
| `http.route` | `/payments/{paymentId}` | Retained if policy allows |

Never use real tokens, real personal information, or real card numbers as test fixtures.

### Test steps

1. **Verify component availability.** Run `jaeger components` to confirm processors exist in the binary. For Contrib components, check that specific distribution.
2. **Validate configuration.** Run `jaeger validate --config config.yaml` for Jaeger configs; for Collector Contrib, run its corresponding validate command.
3. **Send synthetic spans.** Use a test app or OTLP generator with known keys/values.
4. **Observe post-processor output.** In an isolated environment, attach a debug exporter after sanitization to inspect output.
5. **Check Jaeger UI and API.** Search for the trace and inspect span details; verify sensitive values are gone.
6. **Check backend directly if possible.** Query stored records to ensure data is not merely hidden in the UI.
7. **Test processing failures.** Send unexpected types or values; verify the pipeline never silently exports raw data if a protection step fails.
8. **Inspect every exporter.** Verify archive, Kafka, debug, and secondary pipelines receive only sanitized data.

### Pass/fail criteria

A sanitization policy passes only when:

- All sensitive fixtures are properly deleted or masked.
- Required observability attributes remain intact.
- No sensitive data remains in span names, resources, events, links, or status descriptions left unhandled by processors.
- No export branch bypasses the processor.
- Sanitization errors never result in exporting raw spans.
- Logs and diagnostic summaries do not re-expose sensitive data or key names.
- Performance and export error rates stay within operational thresholds.

## 12. Monitoring Sanitization Operations

Processors can emit metrics or diagnostic attributes tracking how many fields were deleted or masked. These figures help detect when new instrumentation begins emitting sensitive keys.

Monitor:

- Spans received and exported before/after enabling policies.
- Attributes deleted or masked where statistics are exposed by processors.
- Processing errors and rejected batches.
- Export failure rates and queue utilization.
- Attribute cardinality changes after sanitization.
- Services/operations with frequently stripped fields.

With the Redaction Processor, the summary option controls diagnostic metadata added to spans. `debug` can list processed key names for integration testing; `info` records only counts; `silent` adds no summary. Under strict security requirements, avoid letting summaries expose sensitive key names.

Never emit logs or diagnostic metrics containing raw values. Statistics should use counts, processor IDs, or policy groups instead of attribute contents.

## 13. Deploying on Kubernetes

When Jaeger runs on Kubernetes, pipeline configuration is typically mounted from a ConfigMap. Secrets or secret providers supply HMAC keys, certificates, and credentials. Ensure every collector replica runs the exact same sanitization policy.

Checklist of items to verify:

- ConfigMap updates are synchronized with collector rollouts.
- All replicas run the same config version and image.
- HMAC secrets are mounted or injected securely, never committed to public manifests.
- NetworkPolicy routes applications through the sanitizing collector ahead of Jaeger when that serves as a mandatory security boundary.
- No alternate direct OTLP Service lets applications bypass the sanitizing collector.
- Secondary exporters, Kafka, or archive paths do not receive raw data.
- Readiness reports ready only after config and processors load cleanly.
- Rollouts can roll back, though rollback will not recover previously dropped sensitive data.

When placing OTel Collector Contrib as a sanitization tier in front of Jaeger, applications must send OTLP to that collector's Service. Jaeger accepts traffic only from the intermediate collector. Enforce NetworkPolicies and DNS Services so no unintended direct path to Jaeger exists.

## 14. Policy Governance and Safe Change Management

Sanitization policies should be managed as part of security configuration:

1. Catalog prohibited data and permitted observability data.
2. Define standard keys per semantic conventions and application custom keys.
3. Assign owners to each data category and processor rule.
4. Review changes to regexes, allowlists, blocked values, and exceptions.
5. Use synthetic fixtures in CI to test before/after processor output.
6. Pin Jaeger/Collector and component versions; components can change schema or stability.
7. Roll out environment by environment while monitoring processed span counts.
8. Maintain config rollback, while recognizing rollback does not restore deleted historical data.
9. Enforce retention and purging on older traces if sensitive data was previously stored.
10. Re-audit whenever adding new instrumentation, frameworks, or services.

Never add allowlist exceptions solely to fix a broken query without confirming the data is truly needed. If a sensitive field is needed for investigations, look for normalized or pseudonymous substitutes instead of keeping raw values.

## 15. Example Analysis of a Data Leak Incident

A team discovers payment service traces contain authorization headers and SQL statements with emails. Remediation workflow:

1. Identify the two leaking keys: `http.request.header.authorization` and `db.statement`.
2. Inspect instrumentation to stop capturing auth headers and switch SQL literals to operation templates.
3. Add delete actions in the Jaeger collector's Attributes Processor.
4. Check whether any service emits the same data under other keys or inside span events.
5. Send synthetic fixtures carrying fake tokens and emails.
6. Verify values are stripped prior to export and absent from Jaeger UI/API.
7. Check debug exporter, logs, Kafka, and archive to confirm no raw path remains.
8. Determine whether older traces require purging under retention policy.
9. Add the fixture to configuration tests to prevent regressions.

Desired outcome: traces retain service, operation, HTTP status, duration, and essential error context, while credentials and personal data are never persisted.

## 16. Pre-Production Checklist

- [ ] Instrumentation does not capture unnecessary bodies, credentials, or PII.
- [ ] Reviewed span attributes, resources, span names, events, links, and status descriptions.
- [ ] Attributes Processor deletes or replaces known sensitive keys.
- [ ] Patterns tested against diverse key variants.
- [ ] Hashing used only where legitimately needed; reversal risks assessed.
- [ ] Redaction Processor used only when included in the distribution with verified version.
- [ ] Allowlists reviewed; no overly broad allowed-value exceptions.
- [ ] Transform/Resource Processor availability checked before configuring.
- [ ] Filter used only when dropping whole spans; broken-trace risk assessed.
- [ ] Sanitization processors run ahead of every exporter and storage branch.
- [ ] Sanitization errors never export raw spans.
- [ ] Debug exporter used solely with synthetic fixtures in isolated environments.
- [ ] Diagnostic summaries do not leak sensitive keys or values.
- [ ] All collector replicas and ingest paths enforce the same policy.
- [ ] Fixture tests pass and verified at storage/API.
- [ ] Remediation process defined for existing traces if sensitive data was previously persisted.
- [ ] Configs, image tags, secrets, and rollbacks are securely managed.

## Conclusion

Stripping sensitive data before export is part of pipeline design, not an exercise in hiding fields in the Jaeger UI. Prioritize preventing instrumentation from generating unneeded data, then use Jaeger v2's built-in Attributes Processor to delete or transform known span attributes. When regex-based allowlisting and value masking are required, place OpenTelemetry Collector Contrib's Redaction Processor ahead of Jaeger or build a custom distribution after verifying components. Finally, test at exporter and storage boundaries to prove every data path is sanitized.

## References

- [Jaeger v2.23 — Architecture and Components](https://www.jaegertracing.io/docs/2.23/architecture/)
- [OpenTelemetry — Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/)
- [OpenTelemetry Collector — Transforming Telemetry](https://opentelemetry.io/docs/collector/transforming-telemetry/)
- [OpenTelemetry Collector Contrib — Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor)
- [OpenTelemetry Collector Contrib — Redaction Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/redactionprocessor)
- [OpenTelemetry Collector Contrib — Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor)
- [OpenTelemetry — Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/)
