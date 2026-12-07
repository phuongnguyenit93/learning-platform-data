# Masking or Removing Sensitive Data Before Export

OpenTelemetry Collector can filter, delete, or transform telemetry before sending it to backends. This is an important defense layer because traces, metrics, and logs can contain access tokens, cookies, personal information, payment data, SQL statements, or request/response contents. If sensitive data is exported intact, it can spread across storage systems, dashboards, backups, and analytics tools.

A sound safety policy starts in the application: emit only fields genuinely needed for diagnosis and strip secrets before telemetry leaves the process. The Collector adds a centralized control layer to process data arriving from multiple applications, normalize schemas, and catch anything missed at the source. Collector-side redaction should not be treated as an excuse to send raw sensitive data over the network.

## 1. Identify Sensitive Data Before Configuring

Before writing processors, determine which data must never be exported, which may be kept only after transformation, and which can be recorded normally. A practical policy typically classifies:

| Data category | Examples | Typically appropriate handling |
|---|---|---|
| Authentication secrets | `Authorization`, bearer tokens, API keys, session cookies, passwords | Delete completely; do not hash as a substitute for secrets |
| Payment data | Card numbers, security codes, account details | Remove; keep only approved status codes or method types |
| Personal data | Email, phone number, address, personal identifiers | Do not record unless needed; if correlation is needed, pseudonymize per policy |
| Request/response data | Body, query strings, custom headers | Keep only allowlisted fields and enforce size limits |
| Database data | SQL bind values, connection strings, credentials | Strip bind values and credentials; keep only needed operation/database metadata |
| Sensitive infrastructure data | Full command lines, internal paths, specific hostnames | Assess per threat model; truncate or remove when unneeded |
| Observability metadata | Trace ID, span ID, service name, route templates | Usually retained for investigation, subject to access and retention policies |

No single list fits every organization. Data owners must define sensitivity levels, intended usage, access controls, and retention periods before deciding which fields are permitted in telemetry.

## 2. Locate Where Sensitive Data Lives in Telemetry

A sensitive field can appear in multiple places. Deleting a familiar attribute is insufficient if the same data also resides in a body, event, or exception message.

| Signal | Locations to check | Examples |
|---|---|---|
| Traces | Span attributes, span events, Resource attributes, exception attributes, injected baggage | URL queries, captured headers, SQL statements, user emails |
| Metrics | Data point attributes, Resource attributes, metric exemplars if present | User ID, tenant ID, request ID |
| Logs | Log body, LogRecord attributes, Resource attributes, exceptions/stack traces | Request body, bearer tokens, cookies, emails |

Resource attributes attach to many records, so a mistaken field on Resource can spread widely. Baggage can propagate across multiple services; putting sensitive data into baggage can cause it to reappear downstream even after the initial log or span was scrubbed.

Check both data collected automatically by the Java agent and data added manually in application code. For instance, HTTP instrumentation may capture headers by configuration; JDBC instrumentation may record statements; business code may attach entire request objects to spans or logs.

## 3. Apply Data Minimization Directly in the Application

The most effective defense is never generating telemetry containing unnecessary data. Instead of serializing entire objects, pick a few diagnostically meaningful fields.

Safer logging example:

```java
logger.atWarn()
        .addKeyValue("payment.provider", providerName)
        .addKeyValue("payment.operation", "authorize")
        .addKeyValue("payment.result", "declined")
        .addKeyValue("error.type", "ProviderDeclined")
        .log("Payment authorization did not complete");
```

This example logs operation type and outcome rather than request bodies, card numbers, or tokens. Exact logging APIs differ across SLF4J/Logback/Log4j; the principle is putting only permitted fields into records.

For manual spans, only attach attributes with appropriate cardinality and sensitivity:

```java
span.setAttribute("payment.provider", providerName);
span.setAttribute("payment.operation", "authorize");
span.setAttribute("payment.result", "declined");
```

Do not add `Authorization`, cookies, passwords, or raw payment payloads onto spans. Do not use `Span.isRecording()` as a gate to skip sanitization; data must be protected regardless of whether a sampler keeps the span.

With the Java agent, enable capturing headers, query parameters, or SQL text only when justified by a reviewed need. Disable unnecessary capture and check instrumentation property names for your exact agent version. Specific properties may vary across versions.

## 4. Common Processors Used for Sanitization

The Collector offers several components that can participate in data policies. Choose processors based on the data type to process and the components included in your deployed binary.

| Processor | Role | Use cases |
|---|---|---|
| `attributes` | Insert, update, hash, or delete span/log attributes and supported attributes | Strip headers, drop user identifiers, or replace attribute values |
| `transform` | Use OTTL to edit, delete, replace, or normalize data in supported contexts | Process LogRecord bodies, span attributes, events, or data point attributes |
| `filter` | Drop entire telemetry records/items matching conditions | Drop health-check spans or debug logs that must not be exported |
| `redaction` | Enforce key allowlists/blocklists or mask data per component capability | Centralized redaction policy when the distribution includes this component |

Names, configuration, and signal support for each processor depend on Collector version and distribution. `attributes`, `transform`, and `filter` exist in common distributions, though you should still inspect your actual binary. The redaction processor may reside in Contrib or a specific distribution; do not assume every binary includes it.

Do not confuse deleting an attribute with dropping the whole record. `attributes` or `transform` can strip one field while keeping the span/log; `filter` drops the entire record when conditions match. Pick the behavior matching investigative needs and data policy.

## 5. Deleting or Hashing Attributes with the attributes Processor

The attributes processor can execute actions such as `delete`, `hash`, `insert`, `update`, or `upsert` depending on version. The example below deletes disallowed fields and hashes an internal identifier allowed by policy in pseudonymized form:

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: db.connection_string
        action: delete
      - key: customer.reference
        action: hash
```

Then attach the processor to each pipeline needing protection:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/sanitize, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, attributes/sanitize, batch]
      exporters: [otlp]
```

This example assumes those keys actually exist in incoming data and the component supports the active signals. Attribute names must match the exact emitted schema; inspect OTLP output before deploying to avoid missing keys due to naming differences.

Hashing is not absolute anonymization. Unkeyed hashes can be reversed for small value spaces such as emails or phone numbers. Hash only when there is an explicit, approved correlation purpose and risk assessment; for credentials, complete deletion is normally the right approach.

## 6. Transforming Bodies and Nested Structures with the transform Processor

The attributes processor focuses on attributes. Sensitive data can reside inside LogRecord bodies or nested structures, where the transform processor with OTTL may fit better.

Illustrative example deleting attributes and masking tokens in a string body:

```yaml
processors:
  transform/log-sanitize:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - delete_key(attributes, "http.request.header.authorization")
          - delete_key(attributes, "http.request.header.cookie")
          - replace_pattern(body, "Bearer [A-Za-z0-9._-]+", "Bearer [REDACTED]")
```

`replace_pattern` here illustrates a string body. If `body` is a structured map/object, target the specific key according to its OTTL type and context; do not apply one string expression across every body type. `error_mode: ignore` also warrants caution: if a transform statement fails, the record may pass through uncleaned. For sensitive data, choose a safe error policy and test malformed/missing fields.

You can use `trace_statements` for span attributes or `metric_statements` for data point attributes if your processor version supports those contexts. Verify OTTL functions and contexts in documentation for your exact release. Do not assume a statement written for log bodies works unchanged for span events or metric datapoints.

## 7. Using filter When an Entire Record Must Be Dropped

Sometimes a record must not be exported in any form, such as logs containing forbidden debug payloads or spans from an internal probe endpoint that should not enter the backend. The filter processor can drop records based on attributes, severity, or supported fields.

Example policy rules:

- Drop debug logs from a specific namespace.
- Drop health-check spans if the organization does not need to store them.
- Drop metrics with test names disallowed from production pipelines.

When using filter, verify whether the condition means "match to drop" or the corresponding semantics of your deployed processor version. An inverted expression can mistakenly drop all data. Write tests with both matching and non-matching records and check output counts.

Do not use filter instead of redaction when only a single field needs removal. Deleting an attribute preserves the record's diagnostic value; dropping the entire record can erase evidence of errors or critical events.

## 8. Redaction Processor and Allowlists

Some distributions provide a redaction processor capable of allowlisting keys, blocking keys by pattern, or masking values. This is helpful when organizations want centralized policies, though exact component names, schemas, and maturity depend on the build.

Two main approaches:

- **Blocklist:** specify fields or patterns to delete/mask. Easy to start with, but risks missing new keys or spelling variants.
- **Allowlist:** keep only permitted fields. Safer for well-defined schemas and strict security needs, though it requires updating when schemas evolve.

For highly sensitive data, an allowlist is typically easier to control than trying to detect every possible secret. Regardless of processor, verify which of body, attributes, events, and nested values it processes; do not assume one redaction policy recurses across every structure.

Before using it, verify the component exists in the binary via `otelcol components`, check configuration for the exact version, and validate with the deployment binary. If the component is absent, use available processors or build an appropriate distribution.

## 9. Processor Order in the Pipeline

Redaction must occur before data is exported. A pipeline typically puts the memory limiter first, followed by deletion/transformation/filtering, then batch and exporter:

```mermaid
flowchart LR
    A[OTLP receiver] --> B[Memory limiter]
    B --> C[Sanitize / Redact]
    C --> D[Filter if needed]
    D --> E[Batch]
    E --> F[Exporter]
    F --> G[Backend]
```

Example:

```yaml
service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, attributes/sanitize, transform/log-sanitize, batch]
      exporters: [otlp]
```

If `batch` is placed before redaction, raw data sits inside the batch processor prior to cleaning. Even though batch is not long-term storage, placing protective policies early in the pipeline reduces the number of components exposed to sensitive data.

## 10. Every Fan-Out Branch Must Be Protected

One receiver can feed the same telemetry into multiple pipelines. If only one branch runs redaction, the remaining branch can still export raw data.

```mermaid
flowchart TD
    A[OTLP receiver] --> B[Pipeline primary]
    A --> C[Pipeline archive]
    B --> D[Redaction primary]
    C --> E[Redaction archive]
    D --> F[Backend primary]
    E --> G[Archive backend]
```

With multiple pipelines, clearly verify:

- Which receivers fan out to which pipelines.
- Which pipelines are authorized to receive sensitive data.
- Which redaction/filtering each branch applies before exporting.
- Whether any exporter or connector forwards data into another uncleaned pipeline.
- Whether a debug exporter or diagnostic logs might accidentally print raw payloads.

Do not assume that deleting a field on one branch cleans copies on other branches. Every export path must enforce its own policy or pass through a guaranteed shared sanitization point prior to fan-out.

## 11. Controlling Resource Attributes and Baggage

Resource attributes attach to many telemetry records from the same source. Keep only necessary service identifiers such as `service.name`, `service.version`, `deployment.environment.name`, and permitted runtime metadata. Do not put tokens, emails, user IDs, or per-request data onto Resource.

Baggage can be injected into downstream requests. Do not use baggage to store personal info or credentials. If baggage is not needed for diagnostics, disable baggage propagation or filter keys at trust boundaries. Deleting baggage from span attributes upon receipt does not necessarily remove baggage headers already sent to other services.

## 12. Protecting Metrics and Avoiding Sensitive Cardinality

Metric attributes become time-series dimensions. Keys such as `user.email`, `session.id`, `request.id`, or `payment.card.number` are both sensitive and high-cardinality.

Do not put personal identifiers into metrics to track individual users. To measure activity, use small bounded categories such as `payment.provider`, `payment.result`, `http.request.method`, or `error.type`. To investigate a specific request, use trace/log correlation with permitted IDs and proper access controls.

When sanitizing metrics in the Collector, target the right data point attributes context. Deleting a Resource attribute and deleting a datapoint attribute act on two different scopes; preserve `service.name` to distinguish sources if required by policy.

## 13. Exceptions and Stack Trace Data

Exception messages and stack traces can embed input values, SQL, URLs, or downstream responses. For example, an exception message `Failed to authorize token=...` can leak secrets even when separate attributes have been deleted.

Recommendations:

- Do not log raw exception messages if they can contain sensitive input data.
- Retain exception type and sanitized error details if sufficient for diagnosis.
- Bound stack traces per policy and strip payload fragments.
- Inspect span events and log records generated from the same exception; cleaning one place does not guarantee the other is clean.
- Do not put credentials into exception text expecting Collector regexes to catch them.

## 14. Testing Redaction Before Production

A redaction policy must be tested with representative data covering both normal and edge cases:

1. Build traces, metrics, and logs containing synthetic values such as bearer tokens, cookies, emails, SQL bind values, and test payment data.
2. Send them through the exact intended receivers and pipelines.
3. Inspect outputs after each processor or use a test exporter to verify targeted fields are deleted/masked.
4. Check data in `Body`, nested maps, span events, exception attributes, Resource, and datapoint attributes.
5. Test keys with mixed case, aliases, and near-matching patterns.
6. Test missing, null, wrong-type values, and malformed payloads.
7. Test `error_mode` when transforms fail to run redaction.
8. Verify every pipeline on receiver fan-out and every exporter/connector.
9. Confirm debug logs, retry queues, and backends do not receive unintended raw data.

Use only synthetic data in tests; never use production tokens, payment details, or personal data. A test verifying only that the processor config is valid does not prove the policy removed secrets from every location.

## 15. Operations and Handling Detected Leaks

Redaction must be managed as a security policy that evolves alongside application schemas and versions:

- Store policies with Collector configs in source control.
- Review log/span attribute schema changes when adding new fields.
- Monitor dropped records or stripped fields if components expose internal telemetry.
- Restrict access to Collector debug endpoints and diagnostic logs.
- Protect exporter queues, persistent queues, and file buffers because they can hold pre-export payloads.
- Set backend retention and access controls matching the residual sensitivity of telemetry.
- If a secret is discovered to have been exported, revoke/rotate credentials and clean copies per incident response procedures; deleting only in the final backend is insufficient.

Do not enable the debug exporter at high verbosity in production without evaluating what content could be printed. Collector diagnostic logging must also comply with data protection policies.

## 16. Common Pitfalls

| Pitfall | Consequence | Remediation |
|---|---|---|
| Deleting only the `authorization` attribute | Tokens may remain in body, events, or other headers | Inspect entire records and actual schemas |
| Redacting only in the Collector | Secrets left the application before removal | Minimize and sanitize at the source prior to export |
| Configuring only one pipeline | Other fan-out branches can export raw data | Apply policy on every branch or sanitize before fan-out |
| Hashing emails/tokens and assuming safety | Can be reversed or re-identified | Delete secrets; pseudonymize only with policy and risk review |
| Using filter to delete one field | Loses entire records needed for investigation | Use attributes/transform to strip individual fields |
| Applying regex across all body types | Fails on maps/nested AnyValues or errors | Handle according to data type and OTTL context |
| `error_mode: ignore` without monitoring transform errors | Unsanitized records can still pass through | Choose a safe error policy and test malformed inputs |
| Redaction processor absent from binary | Collector fails to start or ignores component | Check `components`; use matching distribution/custom build |
| Neglecting exceptions and stack traces | Sensitive data persists in error telemetry | Sanitize exception sources and verify both logs and spans |
| Putting user/request data in Resource | Data spreads across many records and spikes cardinality | Keep Resource stable; put event data at record level or omit |

## Implementation Checklist

- [ ] Classify sensitive fields and define data permitted for export.
- [ ] Minimize data directly inside Java/Spring Boot applications.
- [ ] Check whether auto-instrumentation captures headers, URLs, SQL, or message metadata.
- [ ] Sanitize span attributes, events, log bodies, Resource, and metric datapoints per signal.
- [ ] Use `attributes` to delete/modify attributes; use `transform` for body/nested values where appropriate.
- [ ] Use `filter` only when entire records must be dropped.
- [ ] Confirm the redaction processor is present in the binary before using it.
- [ ] Place sanitizers before batch and exporters.
- [ ] Protect every fan-out branch and every connector/export path.
- [ ] Keep secrets out of baggage and Resource attributes.
- [ ] Test with synthetic tokens, synthetic PII, bodies, exceptions, nested values, and malformed data.
- [ ] Control debug logs, queues, backend access, encryption, and retention.
- [ ] Maintain a credential rotation/revocation runbook in case sensitive data is exported.

Masking or removing sensitive data must start at the emitting source and be re-verified at the Collector before export. The attributes processor fits deleting or transforming attributes; transform handles supported structures and bodies; filter drops entire records; and the redaction processor can provide centralized policies when available in the binary. By auditing every signal, every fan-out branch, and exception data, Java/Spring Boot applications can retain sufficient diagnostic context without leaking secrets into observability systems.
