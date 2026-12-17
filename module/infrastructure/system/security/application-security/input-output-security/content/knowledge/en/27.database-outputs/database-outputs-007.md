# Auditing Inputs and Query Errors Without Leaking Statements

This lesson falls within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, in the **Database Outputs** chapter. This scope covers designing controls for untrusted data entering and leaving the application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. These controls prevent injection, XSS, unsafe file handling, and data leaks through logs, APIs, and shells.

Auditing inputs and database query errors helps operations teams detect anomalous behavior, understand business errors, and investigate incidents. However, exceptions from databases or ORMs frequently contain SQL statements, parameter values, table/column names, constraints, internal paths, or connection details. Logging raw exceptions or returning them to clients can expose data schemas, personal data, tokens, or operational secrets.

The objective is to record enough information to answer **who performed which action, on what kind of data, with what outcome, and which reference ID to look up**, without recording SQL statements or sensitive values. Use structured events, static operation IDs, classified error codes, correlation IDs, and minimal metadata. Separate client-facing responses from internal diagnostics; never serialize entire exception or request objects.

## 1. Why Audit Inputs and Query Errors?

Auditing helps identify situations such as:

- An API repeatedly receiving malformed or out-of-bounds input.
- An account attempting to access objects outside its permissions.
- An update operation frequently hitting conflicts or constraint violations.
- Query timeouts, unstable database connections, or pool exhaustion.
- An integration sending payloads with the wrong version or schema.
- Anomalous patterns suggesting scanning, endpoint abuse, or injection probing.

Auditing does not mean logging entire requests and full SQL statements. Every event needs a clear purpose: security, operations, business audit, or performance diagnostics. Collect only the fields necessary for that purpose, and define who may read them and how long they are retained.

Two event categories should be distinguished:

| Event type | Question to answer | Example |
|---|---|---|
| Input audit | Does the input satisfy the contract and policy? | `accountId` wrong type, `pageSize` out of range |
| Query outcome/error | Did the data operation succeed, and which category of failure occurred? | `profile.lookup` timeout, `invoice.create` conflict |

Do not log an `"input invalid"` event and treat it as proof of an SQL injection attack. Validation failures can stem from user mistakes, outdated clients, or integration bugs. Classify by specific rule and avoid inferring attacker intent from a single invalid value.

## 2. What Should Not Appear in Logs or Responses

Database drivers and ORMs expose many properties useful during development that are inappropriate for broad-access logs or public responses.

| Data | Exposure risk | How to handle |
|---|---|---|
| Full SQL statement | Leaks schema, table/column names, business logic, and query structure | Use a predefined operation ID or query name |
| Bind parameter values | May contain emails, phone numbers, tokens, financial data, or user content | Do not log values; log only necessary metadata |
| Exception message/detail/hint | May contain SQL, input, constraint names, or internal details | Classify via error code and map to a reason code |
| Database name, host, port, connection string | Leaks topology, accounts, and connection secrets | Exclude from events; manage secrets separately |
| Table, column, constraint names | Aids inference of internal schemas and logic | Use only reviewed metadata if genuinely required |
| Stack trace | May contain queries, file paths, classes, parameters, or data | Keep in restricted diagnostic systems after redaction |
| Full request/body | May contain passwords, cookies, tokens, and personal data | Log allowlisted fields and minimal metadata |
| SQL or exceptions in HTTP responses | Reveals internal structure and implementation details to callers | Return stable error codes alongside a correlation ID |

In particular, never log error, exception, request, body, or ORM query objects directly without controlling serialization. A logger may invoke `toJSON()`, serialize nested properties, or attach stack traces automatically. A seemingly short log line can still carry SQL or parameters in nested fields.

## 3. Designing Structured Audit Events

Use a consistent event schema with fixed field names. Example:

~~~json
{
  "event": "input.validation.failed",
  "timestamp": "2026-12-12T10:15:30Z",
  "requestId": "req-opaque-id",
  "actorRef": "user-ref-opaque",
  "operation": "profile.update",
  "inputSource": "json_body",
  "field": "displayName",
  "reasonCode": "STRING_TOO_LONG",
  "observedLength": 9000,
  "outcome": "rejected"
}
~~~

The fields above are illustrative; IDs must be generated by or retrieved from a trusted server context. Never take `actorRef`, `operation`, or `reasonCode` directly from the user payload. `field` should be a known schema field name, not an arbitrary key from the request.

A query failure event can look like:

~~~json
{
  "event": "database.operation.failed",
  "timestamp": "2026-12-12T10:15:31Z",
  "requestId": "req-opaque-id",
  "operation": "profile.lookup.v1",
  "databaseRole": "primary",
  "errorClass": "QUERY_TIMEOUT",
  "sqlStateClass": "08",
  "durationMs": 3000,
  "retryable": true,
  "outcome": "failed"
}
~~~

Do not include `sql`, `query`, `parameters`, `detail`, `hint`, `constraint`, `table`, `column`, or `connectionString` in the event. `sqlStateClass` is only a curated code group; verify driver error codes before classifying. Never put the entire exception into an `error` field.

Events should be emitted at a layer where schema and redaction are controlled. Use a structured JSON logger instead of free-form string concatenation. Event names, operation IDs, and reason codes should be static values in code or a reviewed registry, making searching and aggregation possible without storing query contents.

## 4. Auditing Inputs Without Storing Raw Values

When validation fails, most cases do not require recording the raw value. Useful information typically includes:

- Endpoint or operation ID.
- Input source: path, query, header, cookie, JSON body, upload, or message.
- Known schema field name.
- Violated rule: wrong type, out of bounds, missing field, too long, oversized, or invalid enum.
- Length, data type, element count, or payload size, provided such metadata is not sensitive.
- Outcome: rejected, re-authentication required, rate-limited, or quarantined.
- Controlled request ID and actor reference.

Example:

~~~js
function auditInvalidInput(logger, context, issue) {
  logger.warn({
    event: "input.validation.failed",
    requestId: context.requestId,
    actorRef: context.actorRef,
    operation: "profile.update",
    field: issue.fieldName,
    reasonCode: issue.reasonCode,
    observedLength: issue.observedLength,
    outcome: "rejected"
  }, "Input rejected by validation");
}
~~~

`issue.fieldName` and `issue.reasonCode` must come from an application-defined validator/schema. Never put `issue.value`, `request.body`, or validator exception objects into the event. If repeated patterns must be tracked, use reason codes, sizes, data types, and frequencies instead of storing raw payloads.

An actor ID is not always needed. For public or pre-authentication endpoints, use a request ID and appropriate source metadata; avoid excessive identifying trails. IP addresses can also be personal data: collect only with clear purpose, restricted access, and defined retention.

## 5. When Is Input Fingerprinting Needed?

Some investigations need to know whether multiple events share the same value without storing that value. A keyed HMAC with a system-managed secret may be used, but only when explicitly approved:

- HMAC resists brute-force reversal better than unkeyed hashes for low-entropy values.
- Never use plain hashes of emails, phone numbers, identifiers, or guessable values.
- Never use fingerprints as proof of identity or as authorization keys.
- Restrict read access, retention, and correlation scope for fingerprints.
- Rotate keys periodically; after rotation, new fingerprints will no longer match old fingerprints directly without a transition plan.

In most cases, reason codes and size metadata are sufficient. Fingerprinting is not a default and should not be added simply because a logger has a hash field available.

## 6. Classifying Query Errors Instead of Logging Raw Exceptions

Database errors should be mapped into a stable set of reason codes. Example:

| Internal error category | Operational meaning | Suggested event code |
|---|---|---|
| Input validation/parse | Input fails schema before querying | `INPUT_INVALID` |
| Unique conflict | Record violates uniqueness constraint | `DATA_CONFLICT` |
| Foreign key/reference conflict | Referenced record missing or cannot be deleted/updated | `REFERENCE_CONFLICT` |
| Data conversion/range | Value cannot be converted or is out of range | `DATA_CONSTRAINT` |
| Query timeout | Operation exceeded deadline | `QUERY_TIMEOUT` |
| Connection unavailable | Could not acquire connection or DB unavailable | `DB_UNAVAILABLE` |
| Permission/configuration | DB account or configuration insufficient | `DB_CONFIGURATION_ERROR` |
| Unknown database error | Insufficient detail to classify | `DB_OPERATION_FAILED` |

Specific codes depend on the driver and database. For instance, `SQLSTATE` can be used for grouping if the driver exposes a reliable `code` field, but do not assume all DBMSs share identical codes or semantics. Write a dedicated adapter for your database/driver and test the mapping using controlled errors.

Never forward raw database messages verbatim as `reasonCode`. Messages can vary by version, locale, and schema, or contain query data. Reason codes must be application-defined enums.

## 7. Safe Query Error Handling Example in Node.js

The following example uses a static operation ID and extracts only selected properties. The query and parameters are passed solely to the driver, never to the logger:

~~~js
async function findProfile(db, logger, context, profileId) {
  const startedAt = Date.now();
  const operation = "profile.lookup.v1";

  try {
    return await db.query({
      name: operation,
      text: "SELECT id, display_name FROM profile WHERE id = $1",
      values: [profileId]
    });
  } catch (error) {
    const classification = classifyDatabaseError(error);

    logger.error({
      event: "database.operation.failed",
      requestId: context.requestId,
      operation,
      errorClass: classification.reasonCode,
      sqlStateClass: classification.sqlStateClass,
      durationMs: Date.now() - startedAt,
      retryable: classification.retryable,
      outcome: "failed"
    }, "Database operation failed");

    throw new AppError("PROFILE_LOOKUP_FAILED", {
      statusCode: classification.publicStatus
    });
  }
}
~~~

`classifyDatabaseError` must selectively inspect driver-provided error codes rather than serializing the error object. For instance, never log `error.message`, `error.stack`, `error.query`, `error.parameters`, `error.detail`, or the entire `error`. `AppError` carries only mapped error codes and statuses; HTTP middleware builds the public response separately.

The query in this example uses bind parameter `$1` rather than concatenating `profileId` into SQL. Parameterized queries are the control against SQL injection, while safe auditing prevents leaks on errors. Both must be implemented together.

## 8. Do Not Log SQL Statements Instead of Operation IDs

When identifying which query failed, use stable operation names, versions, or registry IDs:

| Do not log | Log instead |
|---|---|
| Full SQL text | `profile.lookup.v1` |
| Query with interpolated parameter values | `invoice.create.v2` |
| Table/column names from exceptions | `operation=invoice.create.v2, errorClass=DATA_CONFLICT` |
| SQL with full parameter arrays | `parameterCount=2, parameterTypes=["uuid","integer"]` if truly needed |
| Full exception message | Reason code, classified `SQLSTATE` class, duration |

Operation names must be static and never contain user input. If you need to distinguish query versions across deployments, increment the version in the operation ID or use an application-managed statement ID.

Some telemetry systems generate query fingerprints from SQL to group similar queries. If used, configure them not to collect statement text or parameter values; verify how the agent handles literals, comments, prepared statements, and errors. Fingerprints may still reveal patterns or schemas when correlated with other metadata, so restrict access.

## 9. Query Parameters, Dynamic Identifiers, and Input Validation

Parameterized queries separate data values from SQL syntax:

~~~js
await db.query(
  "SELECT id FROM orders WHERE customer_id = $1 AND status = $2",
  [customerId, orderStatus]
);
~~~

Never construct queries using template strings with input:

~~~js
// Unsafe: input can alter the SQL structure.
const sql = "SELECT id FROM orders WHERE customer_id = '" + customerId + "'";
~~~

Bind parameters generally apply only to values, not directly to table names, column names, `ORDER BY` keywords, or sort directions. If input selects an identifier, map an enum option to a fixed identifier list:

~~~js
const sortColumns = {
  newest: "created_at",
  amount: "total_amount"
};

const sortColumn = sortColumns[requestedSort];
if (!sortColumn) {
  throw new AppError("INVALID_SORT_FIELD", { statusCode: 400 });
}

const sql = "SELECT id, total_amount FROM orders ORDER BY " +
  sortColumn + " DESC";
~~~

This example concatenates only an identifier selected from a fixed map; all other data values still require bind parameters. Input validation enforces business contracts, yet does not replace parameterization. Audits should log `reasonCode=INVALID_SORT_FIELD` rather than logging the raw `requestedSort` string if it may hold untrusted data.

## 10. Mapping Query Errors to Public Responses

Clients need enough detail to handle failures appropriately, without seeing SQL or database structure. Example:

| Situation | Possible response | Safe content |
|---|---|---|
| Malformed input | 400 or 422 | Allowlisted error code and field/reason |
| Business conflict | 409 | `RESOURCE_CONFLICT` or approved business message |
| Resource does not exist | 404 if policy permits revealing existence | `RESOURCE_NOT_FOUND` |
| DB temporarily unavailable | 503 | `SERVICE_TEMPORARILY_UNAVAILABLE` and appropriate retry guidance |
| Unexpected error | 500 | `INTERNAL_ERROR` alongside a correlation ID |

Never return:

- SQL statements or query parameters.
- Database, schema, table, column, or constraint names.
- Database hostnames, connection strings, or account names.
- Exception messages, stack traces, file paths, or request contents.
- Details confirming that a sensitive record exists if doing so exceeds caller permissions.

Business error messages must also avoid enumeration. For example, on account lookup, returning "account does not exist" can disclose account existence; consider generic messages depending on the flow and threat model.

Example response:

~~~json
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "Unable to complete the request.",
    "requestId": "req-opaque-id"
  }
}
~~~

The correlation ID lets support look up controlled internal events. Never use predictable IDs as a substitute for authorization or allow callers to view internal logs.

## 11. Prevent Logging and APM Tools from Collecting SQL Automatically

Even when application code does not log queries, data can still be collected by:

- ORM debug mode or query loggers.
- Database driver debug output.
- APM agents and distributed tracing instrumentation.
- Error reporters that serialize exceptions automatically.
- Reverse proxies or API gateways logging request/response bodies.
- Container console logs forwarded to centralized logging systems.
- Performance profilers storing statement text and parameter values.

Audit configuration across the entire pipeline. Disable default SQL/parameter collection if unnecessary; when telemetry is needed, allow only operation name, duration, row count, query fingerprint, or reviewed metadata. Check errors raised before logger redaction runs as well as nested fields inside exceptions.

Redaction should operate in multiple layers: before emitting events, at the logger/collector, and at the viewing UI. However, never rely on redaction as an excuse to send full secrets into the pipeline. The best approach is avoiding collection of sensitive fields from the start.

## 12. Log Injection and User-Controlled Data

Untrusted input may contain CR/LF, control characters, oversized strings, or content forging log structure. If a logger writes free-form strings, an attacker can forge lines, break log parsers, or inflate storage costs.

Controls:

- Use structured logging with fixed keys and a standard JSON serializer.
- Never use input to construct field names, event names, or log levels.
- Never concatenate input directly into log messages.
- If a value genuinely must be logged, cap length, strip/escape control characters, and apply data-type-specific redaction.
- Never log raw SQL, raw request bodies, passwords, cookies, tokens, or sensitive parameters.
- Rate-limit events for repeated invalid inputs; keep counters/aggregates to avoid log flooding.

Structured logging separates fields, yet it does not remove sensitive data automatically. A JSON event containing a `rawInput` field is still a leak if that field holds tokens or personal information.

## 13. Access Control, Retention, and Integrity of Audit Logs

Audit logs may contain actor references, IPs, operations, timestamps, and query statuses. This data still requires protection.

- Grant log read access strictly by role; developers do not automatically need access to all production audits.
- Encrypt in transit and at rest per platform policy.
- Set retention periods aligned with purpose, obligations, and sensitivity; automatically purge expired logs.
- Audit access/exports of logs and protect logs against unauthorized modification or deletion.
- Synchronize system clocks and use timestamps with timezones.
- Distinguish security/compliance audits from shorter-retention debug telemetry.
- Avoid writing logs into the same failing database if doing so could lose evidence; use pipelines/queues with appropriate durability.

Do not retain logs indefinitely just because they might be useful for investigations. Over-collection increases the impact if logs are accessed without authorization.

## 14. Common Mistakes

| Mistake | Why it is unsafe | How to fix |
|---|---|---|
| `logger.error(error)` or serializing full exceptions | Can contain SQL, parameters, details, and stack traces | Selectively log reason code, `SQLSTATE` class, and duration |
| Logging raw requests for input auditing | Can contain tokens, passwords, and personal data | Log field/rule/length and request ID |
| Returning `error.message` to clients | Databases can expose schemas, statements, or constraints | Map to public error codes |
| Logging query text instead of operation IDs | Leaks query logic and schema names | Use static operation names, versions, or statement IDs |
| Redacting only in the log UI | Raw data remains in collectors and exports | Avoid collecting secrets upfront; redact across layers |
| Letting input determine log keys/events | Can break structure or forge events | Static keys/events and structured logging |
| Auditing only validation failures | Misses timeouts, conflicts, and DB failures | Record query outcomes by error category |
| Logging every error at `error` level | Log floods obscure real incidents | Tier severities, rate-limit, and aggregate |
| Using plain hashes for PII fingerprints | Guessable values can be reversed | Avoid fingerprinting or use approved keyed HMAC |
| Leaving ORM/APM SQL debug enabled in production | Queries may be collected outside the application logger | Audit drivers, ORMs, APMs, and collectors |

## 15. Testing Auditing and Query Errors

Testing must demonstrate that neither internal logs nor public responses contain SQL statements, sensitive parameters, or out-of-policy database details.

Test matrix:

| Scenario | Expected result |
|---|---|
| Wrong-type or out-of-bounds input | Event includes field, reason code, and request ID; no raw value |
| Input containing CR/LF or oversized strings | Event remains a single valid record; data is bounded/escaped |
| Successful query | Records operation ID, duration, and outcome if needed; no SQL/parameters |
| Unique constraint conflict | Conflict reason code; no leaked constraint, table, or message |
| Query timeout | Timeout error class, duration, and retryability; generic response |
| Database unavailable | Classified availability event; no leaked host or connection string |
| SQL syntax/configuration error | No raw query or error message logged; approved diagnostic code recorded |
| Exception holding sensitive parameter | Absent from logs, traces, APM, and responses |
| ORM/APM debug enabled | Configuration verified so statements/parameters are not collected out of policy |
| Unexpected failure | 500 response with correlation ID; internal details kept in restricted logs |
| Repeated errors | Rate limiting/aggregation prevents log floods |
| Unauthorized log viewer | Cannot read or export audit events |

In tests, supply a synthetic sentinel marker such as `TEST_SECRET_DO_NOT_LOG` as input/parameter and search logs, traces, responses, and telemetry artifacts for it. Confirm the marker never appears. Use controlled error fixtures; never intentionally trigger errors against production data or log real statements just to test.

## 16. Review Checklist

- [ ] Clear purpose and schema exist for input audit and query error events.
- [ ] Events use server-managed request/correlation IDs and operation IDs.
- [ ] Raw requests, passwords, cookies, tokens, and sensitive parameters are never logged.
- [ ] SQL text, interpolated queries, and full exception objects are never logged.
- [ ] Query errors map to stable reason codes and error categories.
- [ ] `SQLSTATE`/driver codes are used only after verifying the adapter and mapping.
- [ ] Clients receive generic error codes, safe messages, and correlation IDs.
- [ ] Queries use parameterized statements; dynamic identifiers come from allowlists.
- [ ] Loggers use static schemas/keys and guard against log injection and log floods.
- [ ] ORMs, drivers, APMs, tracing, gateways, and collectors do not capture SQL/parameters out of policy.
- [ ] Audit logs enforce access control, retention, encryption, and export controls.
- [ ] Marker tests prove secrets and queries never leak into logs, traces, or responses.

## Conclusion

Auditing inputs and query errors must support detection, investigation, and operations without turning logs or responses into database leakage channels. Emit structured events with request IDs, static operation IDs, field/rule metadata, reason codes, error categories, and durations—never log SQL text, parameter values, or serialize entire exceptions. Classify errors via driver-specific adapters, return stable public error codes, and keep internal diagnostics in systems with explicit access controls, redaction, and retention. Audit ORMs, APMs, and collectors as well, and test with synthetic markers to prove statements and sensitive data never leak into logs or responses.
