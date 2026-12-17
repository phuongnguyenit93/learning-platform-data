# Structured Logging with Explicit Field Types

## Objectives

Structured logging records each event as named fields with defined data types rather than concatenating everything into a free-form text string. For example, a payment event may have `event.name` as a string, `severity` as an enum, `duration_ms` as a number, `success` as a boolean, and `trace_id` as an identifier string. A stable structure helps systems search, filter, alert, and correlate events more accurately.

Logs remain an output sink. Values inside logs can come from requests, other services, databases, or end users. If fields are unbounded, data types vary per request, or logs are rendered as HTML without encoding, the system can suffer log injection, secret leakage, query errors, and high storage costs.

After this lesson, you will be able to:

- Design event schemas with stable field names and explicit data types.
- Distinguish structured logging from merely writing JSON strings or concatenating message strings.
- Choose appropriate types for timestamps, durations, IDs, monetary amounts, severity, and statuses.
- Validate, bound, and redact data before logging.
- Maintain schema versions and compatibility across producers, collectors, and log backends.
- Protect logs from injection and handle them safely when rendering or exporting.

## 1. What Is Structured Logging?

Free-form text logs typically pack multiple values onto one line:

```text
2026-12-12 user 108 paid order 9001 in 143ms success=true
```

A machine reader must guess the position and meaning of each value. If the message changes in code or contains spaces, delimiters, or newlines, log querying and analysis become fragile.

Structured logging represents the same event as discrete fields:

```json
{
  "timestamp": "2026-12-12T12:37:00.143Z",
  "severity": "INFO",
  "event_name": "order.payment.completed",
  "service_name": "checkout-api",
  "order_id": "ord_9001",
  "actor_id": "user_108",
  "duration_ms": 143,
  "success": true
}
```

Each field has a stable name, a typed value, and a defined meaning. Log systems can filter `severity = INFO`, group by `event_name`, compute percentiles on `duration_ms`, or search by `order_id` without re-parsing prose.

Structured logging is not merely serializing a string to JSON. If an application logs a single `message` field containing all concatenated values, the data still lacks structure. The goal is keeping key attributes as independent, schema-defined fields.

## 2. Designing Event Schemas Before Logging

An event schema should specify:

- Event name and business meaning.
- Required and optional field lists.
- Data types, measurement units, formats, and bounds for each field.
- Data sources and trust levels.
- Rules for masking, stripping, or pseudonymizing sensitive data.
- Version and compatibility policy when the schema evolves.

Example schema for an API event:

| Field | Type | Meaning and rules |
| --- | --- | --- |
| `timestamp` | RFC 3339 UTC timestamp/string | Time of event; a single consistent format |
| `severity` | enum/string | Accepts only `DEBUG`, `INFO`, `WARN`, `ERROR`, or chosen standard set |
| `event_name` | string/enum | Fixed event name, not taken arbitrarily from request |
| `service_name` | string | Service identifier from deployment configuration |
| `schema_version` | integer or string version | Event contract version |
| `trace_id` | string | Trace identifier in a defined format |
| `request_id` | string | Correlation ID generated or validated at a trusted boundary |
| `actor_id` | string/null | Minimized ID; preserve leading zeros if significant |
| `duration_ms` | number | Duration in milliseconds, not a string with units |
| `success` | boolean | True/false outcome, not the string `"true"` |
| `http_status_code` | integer | HTTP code within valid range |
| `error_code` | string/null | Stable error code, not arbitrary exception text |

Field names should be consistent across services. If one place uses `duration`, another uses `elapsed`, and another uses `time_ms`, aggregate queries must handle multiple names. You may adopt OpenTelemetry semantic conventions or a compatible internal convention, provided the convention and mapping are documented.

## 3. Choosing Accurate Data Types

### 3.1. Timestamps and Durations

Timestamps representing absolute points in time should be stored in UTC with an explicit format, such as RFC 3339:

```json
{
  "timestamp": "2026-12-12T12:37:00.143Z",
  "duration_ms": 143
}
```

Do not log durations as free-form strings like `"143 milliseconds"` if systems need to compute on them. Pick a fixed unit, reflect the unit in the field name (`duration_ms`, `duration_ns`), and never mix units within the same field.

### 3.2. IDs as Strings When Integrity Matters

IDs are not necessarily numeric measurements. If an ID has leading zeros, alphabetic characters, large length, or does not support arithmetic operations, store it as a string:

```json
{
  "customer_id": "0001842",
  "order_id": "ord_9001"
}
```

Converting `0001842` to a number loses leading zeros. Very large integers can also exceed the precision of some JSON/JavaScript runtimes. Use numeric types only for quantities with defined value ranges and arithmetic semantics.

### 3.3. Booleans, Enums, and Statuses

True/false values should be true booleans, not strings. Statuses with a finite set should use stable enum strings, such as `"approved"`, `"rejected"`, or `"pending"`. Do not use free-form descriptive sentences as statuses, as wording or language changes break queries.

Do not automatically treat any value other than `false` as `true`. When parsing input data, validate the exact type before writing the event.

### 3.4. Currency and Decimals

Avoid floating-point numbers for monetary amounts if binary rounding errors can alter meaning. You can record integers in the smallest currency unit alongside the currency:

```json
{
  "amount_minor": 125050,
  "currency": "VND"
}
```

Or use a decimal string per schema convention when decimal precision is required. Explicitly document unit, scale, and currency; never log `amount: 1250` without specifying whether it is major units, minor units, or another denomination.

### 3.5. Null, Missing Fields, and Empty Fields

A schema should distinguish:

- Omitted field: no data or not applicable.
- Field with value `null`: field is known, value is absent.
- Empty string: string value exists with length 0.
- Empty array: list is known and currently has zero items.

Do not replace all cases with strings like `"null"`, `"N/A"`, or `"unknown"`. Such values complicate queries and can skew analytical logic.

## 4. Use Fixed Fields Instead of String Concatenation

Bad example:

```javascript
logger.info(
  "payment for user " + userId +
  " order " + orderId +
  " took " + duration + "ms"
);
```

Information is merged into one string; users can introduce newlines or delimiters into values, making logs hard to read or forging lines.

Structured logging example:

```javascript
logger.info(
  {
    event_name: "order.payment.completed",
    actor_id: validatedUserId,
    order_id: validatedOrderId,
    duration_ms: elapsedMilliseconds,
    success: true
  },
  "Payment completed"
);
```

This example follows the style of loggers supporting object fields; exact syntax varies by library. Fields stay separate; the message is a fixed description without concatenated request data.

Do not construct field names from input like `logger.info({ [request.query.field]: value })`. Field names must come from the schema or fixed code. Allowing arbitrary keys lets senders overwrite fields like `severity`, `actor_id`, `event_name`, or generate thousands of fields that hinder querying and waste resources.

## 5. Complete Example of an Event with Explicit Field Types

An API request-rejection event might look like:

```json
{
  "timestamp": "2026-12-12T12:37:00.143Z",
  "severity": "WARN",
  "event_name": "api.request.rejected",
  "schema_version": 1,
  "service_name": "profile-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "req_01JEV2Y8QX",
  "http_method": "POST",
  "route_template": "/api/profile",
  "http_status_code": 400,
  "error_code": "invalid_display_name",
  "duration_ms": 12,
  "success": false
}
```

Values such as method, route template, status, and error code have defined domains. Do not log full raw URLs if queries might contain tokens or PII; prefer route templates and approved parameters.

Do not log the entire request body for debugging convenience. If you need to know which field failed, log the field name and a stable validation code, such as `invalid_field: "display_name"`, after bounding the value and ensuring it contains no sensitive data.

## 6. Validating Data Before Logging

Structured logging does not mean passing every received object into the logger. Construct events from a schema allowlist:

1. Pick a fixed event name.
2. Extract only fields needed for operations or investigation.
3. Validate types and value ranges.
4. Limit string lengths, item counts, and object size.
5. Redact or pseudonymize sensitive data.
6. Serialize with a standard logging/JSON library.

Pseudocode example:

```typescript
type RequestRejectedEvent = {
  event_name: "api.request.rejected";
  severity: "WARN" | "ERROR";
  request_id: string;
  route_template: string;
  http_status_code: number;
  error_code: string;
  duration_ms: number;
};

function buildRejectedEvent(input: UntrustedRequestContext): RequestRejectedEvent {
  return {
    event_name: "api.request.rejected",
    severity: input.isServerFailure ? "ERROR" : "WARN",
    request_id: validateOrCreateRequestId(input.requestId),
    route_template: knownRouteTemplate(input.route),
    http_status_code: validateHttpStatus(input.status),
    error_code: allowedErrorCode(input.errorCode),
    duration_ms: clampDuration(input.durationMs)
  };
}
```

This is pseudocode: validation functions must reject or replace invalid values per policy rather than merely casting types. `route_template` should come from the router or a fixed mapping, not a raw path that might contain IDs or secrets.

## 7. Protecting Sensitive and Private Data

Logs are often shipped to centralized systems accessible by multiple operations teams or vendors. Logged data can outlive the original response and be copied across many systems.

Do not log directly:

- Passwords, OTPs, access tokens, refresh tokens, API keys, or private keys.
- Session cookies, `Authorization` headers, or configuration secrets.
- Full payment card numbers, security codes, or financial authentication credentials.
- Request/response bodies containing PII or health data without an explicit need and authorization.
- File contents, binary payloads, or large data unnecessary for investigation.

Instead:

- Log error codes, event types, outcomes, and necessary correlation IDs.
- Partially mask identifiers if investigative purposes allow, e.g., keeping only the last few characters.
- Use pseudonymous IDs or reference tokens instead of direct data.
- Enforce retention, access control, encryption, and auditing on the log backend.
- Separate restricted-access security logs from routine debug logs when needed.

Hashing does not automatically anonymize data. Values with a small space such as email addresses or phone numbers can be reversed via dictionary attacks if hashed without a secret. Use pseudonymization only under a controlled design, and never log secrets or sensitive data merely because they were hashed.

## 8. Log Injection and Handling Untrusted Characters

Log injection occurs when untrusted data alters the structure or interpretation of a log record. For example, a username containing CR/LF can forge lines if a logger writes plain text without encoding; control characters can distort terminals or log viewers.

Structured loggers using standard JSON serializers typically escape control characters inside strings, keeping one event inside one valid JSON record. Still, verify how loggers, collectors, and exporters process data. Do not manually concatenate JSON strings or manually escape with a generic function.

Principles:

- Keep field names fixed; never take field names from requests.
- Bound strings and remove or safely represent control characters per policy.
- Do not let input alter severity, event name, or service identity.
- Use standard serializers and validate that output records are well-formed.
- When exporting logs to terminals, CSV, HTML, or other systems, encode for that exact target sink.
- Do not allow log contents to be interpreted as templates, SQL, or HTML.

You do not need to strip every special character from every field. For investigative data, values can be kept bounded and properly serialized; the key is preventing them from breaking record structure or triggering execution in display sinks.

## 9. Field Types Must Remain Consistent Across Producers and Collectors

A schema is only useful if all producers follow it consistently. If `duration_ms` is sometimes a number, sometimes a string, and sometimes an object, statistical queries can fail or return wrong results.

Inconsistent example:

```json
{"duration_ms": 120}
{"duration_ms": "120"}
{"duration_ms": "120ms"}
```

Consistent example:

```json
{"duration_ms": 120}
{"duration_ms": 87}
{"duration_ms": 340}
```

Enforce contracts and validation at the producer; collector/ingestion pipelines should also validate schema, types, and sizes. Do not silently coerce every mistyped value to a string or number if that hides producer bugs. Mistyped records can be routed to a quarantine/dead-letter stream or tagged with an ingest error code per policy.

### 9.1. Field Names and Semantic Conventions

Choose one naming convention (e.g., `snake_case` or your adopted standard convention) and apply it throughout. Do not mix `userId`, `user_id`, and `userid` for the same concept. Field names should indicate meaning, units, or namespace where needed.

### 9.2. Schema Versions and Compatible Changes

When adding optional fields, older consumers can usually ignore them if the contract permits. Changing a field's type, meaning, unit, or name is a breaking change. You can add `schema_version`, version the event name, or use a schema registry so consumers know how to interpret events.

Do not repurpose an old field for a new meaning just because the name is similar. For instance, do not change `duration_ms` from milliseconds to microseconds under the same name. Create a new field or version and update dashboards, alerts, queries, and consumers.

## 10. Cardinality, Size, and Storage Cost

Explicit field types do not mean every value should be indexed or used as a dimension. A field with unbounded distinct values—such as raw URLs, emails, request IDs, or exception messages—can spike cardinality and indexing costs.

Distinguish:

- **Log attributes:** may hold correlation IDs or investigative data, but must have appropriate bounds and retention.
- **Metric labels:** should have low cardinality; do not use user IDs, request IDs, or raw URLs as labels.
- **Trace attributes:** add only necessary attributes; avoid logging secrets and large bodies.

Set limits on event size, field count, string length, array element count, and object depth. Do not pass whole request objects, ORM entities, or exception graphs to the logger; pick necessary fields and serialize per schema.

## 11. Severity, Event Names, and Correlation Fields

### 11.1. Severity Is an Enum

Severity must reflect the level of attention required, not user-determined data. Pick a consistent value set and mapping, for example:

| Level | When to use |
| --- | --- |
| `DEBUG` | Details for development or controlled investigation |
| `INFO` | Normal operations worth recording |
| `WARN` | Abnormal situations the system can still handle |
| `ERROR` | Failed operations requiring investigation or handling |

Do not let requests pass `severity=INFO` to downgrade alerts or `severity=ERROR` to create noise. The logger selects severity from internal state and a fixed mapping.

### 11.2. Stable Event Names

Event names should be machine-readable identifiers, such as `auth.login.failed`, `file.upload.rejected`, or `api.request.completed`. Do not build event names by concatenating usernames, paths, or exception messages. Variable content belongs in separate fields.

### 11.3. Request ID and Trace ID

Correlation IDs link logs belonging to the same request or distributed trace. If accepting IDs from clients, restrict length, characters, and format; never allow arbitrary values to become control fields or unbounded log content. You can generate a new request ID at the edge and preserve valid trace context according to the chosen standard.

Do not treat a request ID as proof of authentication. It serves only for correlation. Do not put tokens or personal data into IDs.

## 12. Exceptions and Stack Traces

Exceptions can carry sensitive information such as SQL statements, file paths, internal hostnames, request values, or secrets in messages. Do not log whole exception objects blindly.

An error event might log:

```json
{
  "severity": "ERROR",
  "event_name": "database.query.failed",
  "error_code": "db_timeout",
  "exception_type": "DatabaseTimeoutError",
  "retryable": true,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Stack traces should only be written to places with appropriate access permissions, with defined redaction and retention. If the logger provides a structured exception field API, use it; avoid concatenating stack traces into the message. End clients should receive only a generic error code and correlation ID, never internal details.

## 13. Implementation Example with an Object-Field Logger

Node.js example illustrating schema-compliant event logging:

```javascript
logger.info(
  {
    event_name: "file.upload.completed",
    schema_version: 1,
    file_id: validatedFileId,
    owner_id: pseudonymousOwnerId,
    media_type: verifiedMediaType,
    size_bytes: verifiedSizeBytes,
    duration_ms: elapsedMs,
    success: true
  },
  "File upload completed"
);
```

`validatedFileId`, `pseudonymousOwnerId`, `verifiedMediaType`, and `verifiedSizeBytes` must be generated or validated within the application. Do not include original filenames, file contents, or tokens if unnecessary. `media_type` must come from content verification results, not solely from a client-sent header.

If your logging library supports child loggers or context fields, attach `service_name`, `trace_id`, and `request_id` to the context. Ensure context fields cannot be overwritten by request data and do not lose their types during serialization.

## 14. Testing Structured Logging

Tests must verify the actual schema and emitted content:

| Category | Test Case | Expected Result |
| --- | --- | --- |
| Field types | Boolean, integer, duration, and ID | Stable types matching schema |
| Timestamps | Events across multiple services | UTC and consistent format |
| Required fields | Event missing `event_name` or severity | Rejected or flagged as schema error |
| Enums | Severity or status outside allowed set | Not logged as a valid value |
| Duplicate/conflicting fields | Context and event both supply `service_name` | Clear precedence rule; input cannot overwrite trusted metadata |
| Log injection | Strings with CR/LF, tabs, and control chars | Record stays valid; no forged lines |
| Sensitive data | Token, cookie, password, or PII in input/exception | Redacted or omitted |
| Large values | Oversized strings, arrays, objects | Bounded or omitted per policy |
| Dynamic field names | Request tries to inject keys like `severity` or `event_name` | Not accepted as field names |
| Schema evolution | Producer adds field or changes type | Consumer handles per version; breaking changes detected |
| Ingestion | Malformed JSON or schema mismatch | Flagged/quarantined rather than silently corrupted |
| Downstream rendering | Logs viewed in UI, terminal, or exported to CSV | Encoded per sink; no markup/formula execution |

Tests should parse actual records with a JSON parser and assert by type, rather than only comparing message strings. For log backends, verify the ingestion pipeline preserves numbers/booleans/nulls and does not coerce every field to a string.

## 15. Implementation Review Checklist

- Does each event have a fixed name and documented schema?
- Do fields have explicit types, units, limits, and semantics?
- Do timestamps, durations, IDs, currencies, booleans, and enums use appropriate types?
- Is request data selected via a field allowlist rather than logging whole objects?
- Are field names, severity, event names, and service identities protected from input overwrites?
- Does the logger serialize structure using a standard library?
- Are CR/LF and control characters handled to prevent log forging?
- Are tokens, passwords, cookies, secrets, and PII redacted or stripped?
- Are event size, string length, field count, and cardinality bounded?
- Do producers and collectors validate the same schema/version?
- Are field type or semantic changes managed as contract changes?
- Do log viewers, exports, and downstream systems encode according to each target sink?

Structured logging with explicit field types turns logs into machine-queryable and governable data. When field names are stable, types and units are defined, data is bounded/redacted, and standard serializers preserve structure, systems can analyze events more reliably while reducing log injection and data leakage risks.
