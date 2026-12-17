# Detailed Server-Side Logging with Sanitization

Logs help operations and development teams understand what happened when a request or job fails. A useful log needs enough detail to trace the processing flow, identify the component, and classify the error. However, requests, responses, exceptions, and data from external systems may contain passwords, tokens, cookies, personal data, or user content. Writing that raw data into logs turns the observability system into a new secret store, often accessible more broadly than the business database.

Within SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, this lesson belongs to the **Error handling** chapter and focuses on writing detailed server-side logs after removing or transforming sensitive data. The principle is to log structured events, select fields via an allowlist, redact before data leaves the process, limit size and retention duration, while keeping client-facing error responses safe. Structured logging does not automatically sanitize data; JSON serialization does not replace redaction either.

## 1. Which Operational Questions Should Logs Answer?

Before logging a field, identify which question it helps answer:

- Which request or job failed?
- Which service, route, component, or processing stage did the error occur in?
- Does the error belong to validation, authorization, dependency, timeout, or an internal bug?
- Which application, schema, or dependency version is running?
- When did the error occur, how long did it take, and was it retried?
- How many requests are affected, and is there an unusual spike?
- Can the log be linked to related traces or events without logging secret data?

An event log usually only needs timestamp, severity, event name, service, environment, version, request/correlation ID, route template, status/error code, duration, and selected attributes. In most cases, there is no need to store the full request body, response body, cookies, authorization headers, or every variable in scope.

Detailed logging does not mean logging as much data as possible. Valuable detail is metadata that aids root-cause analysis; raw payloads usually increase risk and cost without meaningfully improving investigability.

## 2. Classifying Data Before Logging

Establish a shared classification rule across application logs, audit logs, traces, metric labels, and error reports:

| Data Category | Examples | Handling in Standard Logs |
|---|---|---|
| Authentication secrets | Passwords, access tokens, refresh tokens, API keys, private keys | Do not log; strip before passing to logger. |
| Session/cookies | Cookie header, session ID, CSRF token | Do not log values; use request ID or a separate pseudonymous identifier if correlation is genuinely needed. |
| Personal data | Email, phone number, address, name, date of birth | Do not log unless needed; mask or pseudonymize per approved purpose. |
| Financial data | Card number, account, transaction, payment details | Do not log full data; retain only status, error type, or policy-approved trailing digits. |
| Sensitive business data | Document content, private comments, customer records | Log object ID and status; do not log raw content. |
| Internal infrastructure | Absolute paths, internal hostnames, connection strings, topology | Log only when operationally necessary and restrict access. |
| Low-sensitivity technical data | HTTP method, route template, status code, duration, error code | May log per explicit schema and limits. |
| Untrusted input | Query, header, filename, message field, user agent | Select required fields, bound length, normalize, and escape per log sink. |

Classification must account for data nested inside objects or appearing in exception messages. A field with an innocuous name like details, metadata, or context may still contain tokens or sensitive payloads. Do not assume a field is safe based on its name.

### 2.1. Allowlists Are Better Than Denylists

Design events using a list of fields allowed to be logged. For example, a failed request event might include request ID, route template, method, status code, duration, and error code. If a logger accepts the entire request object and tries to delete a few sensitive fields, a newly added framework field can slip into logs unnoticed.

Denylists remain useful as an additional safeguard, but should not be the sole mechanism. Start from intentionally constructed log objects:

- Select only fields with a clear operational purpose.
- Do not serialize entire requests, responses, user objects, or database entities.
- Do not spread objects using the spread operator if the source object could contain secret fields.
- Do not log entire exception objects from third-party libraries without knowing which fields the serializer extracts.
- When event schemas change, review data classification and update tests.

## 3. Redaction, Masking, and Pseudonymization

These data handling methods differ and should not be used interchangeably:

- **Redaction:** completely removing a value from logs or replacing it with a marker such as [REDACTED].
- **Masking:** showing only a policy-approved portion, such as the last four characters of a code.
- **Pseudonymization:** replacing an identifier with a stable token or HMAC so events can be correlated without recording the original value.
- **Aggregation:** recording counts, rates, or buckets instead of individual values.

For example, to investigate login failures, you usually only need the success/failure outcome, categorized reason, pseudonymized tenant, and request ID. You do not need to log passwords, tokens, or full emails. If you need to know whether multiple failures relate to the same account, use an HMAC with a dedicated logging secret rather than an unkeyed hash easily brute-forced over a small email space.

Do not use masking to justify logging data that policy requires forbidding. Part of a token may still be sensitive; some masked identifiers can still identify a user when combined with other data. Define purpose, re-identification risk, access controls, and retention before using pseudonymization.

## 4. Sanitizing Before Writing to Sinks

Redaction should occur inside the application before log events are sent to stdout, files, collectors, message brokers, or external services. If redaction only happens at the dashboard, raw data already exists in the log store or intermediate pipeline.

A secure pipeline:

~~~text
Request / event / exception
          |
          v
  Select fields via allowlist
          |
          v
  Classify and redact
          |
          v
  Length limit / normalization
          |
          v
  Structured logger + serializer
          |
          v
  Collector / log storage / SIEM
          |
          v
  Access control, retention, and audit
~~~

Each downstream layer still needs its own protection because logs can be forwarded, transformed, or exported to other systems. However, never send raw sensitive data out of the process assuming the collector will strip it.

### 4.1. Node.js Example with Structured Logging

Example using Pino to log an event constructed from an allowlist:

~~~js
import pino from "pino";

const logger = pino({
  redact: {
    paths: [
      "req.headers.authorization",
      "req.headers.cookie",
      "password",
      "accessToken",
      "refreshToken",
      "apiKey"
    ],
    censor: "[REDACTED]"
  }
});

function logRequestFailure(req, error, durationMs) {
  logger.error({
    event: "request_failed",
    requestId: req.id,
    method: req.method,
    route: req.route?.path ?? "unmatched",
    statusCode: 500,
    durationMs,
    errorCode: safeErrorCode(error)
  }, "Request failed");
}
~~~

This example deliberately logs only selected fields. The redact configuration acts as a fallback layer if an object with sensitive paths reaches the logger; it does not replace an allowlist and cannot detect every secret embedded in free-form strings. route should be the route template, not a raw URL with query strings. safeErrorCode must return a stable application-controlled code, not take the raw exception message.

Do not pass the entire req object into the logger just because the redact config lists a few paths. Frameworks may add new fields, or bodies/queries may sit elsewhere. Construct event objects explicitly at call sites.

### 4.2. Python: Using Selected Fields and Filters

~~~python
import logging

logger = logging.getLogger("application")

def log_payment_failure(request_id, operation, error_code, duration_ms):
    logger.error(
        "operation_failed",
        extra={
            "event": "payment_operation_failed",
            "request_id": request_id,
            "operation": operation,
            "error_code": error_code,
            "duration_ms": duration_ms,
        },
    )
~~~

This snippet logs only selected metadata; formatters/handlers must serialize fields into structured events and apply redaction/size limits per policy. Do not use logger.exception to automatically log exceptions that might contain request data, SQL, tokens, or absolute paths without inspecting the serializer and filters. When a stack trace is needed, produce a controlled representation and send it to a sink with appropriate permissions.

### 4.3. Do Not Rely Solely on Logger Redaction

Path-based redaction generally cannot detect secrets inside arbitrary free-form strings. For instance, a token may appear inside an exception message, URL query, SQL diagnostic, body snippet, or process output. A secret might be encoded, renamed, or nested deeply outside configured paths.

Therefore:

1. Keep secret data out of log objects from the start.
2. Use an event schema allowlist.
3. Redact known sensitive fields as a second line of defense.
4. Inspect error serializers and transport formatters.
5. Test logs emitted by frameworks, middleware, SDKs, and dependencies.

## 5. Logging Detailed Exceptions Safely

Exceptions often hold useful debugging information, but messages may include input, SQL, URLs with tokens, filenames, connection strings, or external system data. Stack traces can expose internal paths, package names, query fragments, or values sitting on the call stack.

An error event should prioritize:

- Normalized error class/type.
- Stable application or dependency error code.
- Processing stage and operation.
- Retryable vs. permanent classification.
- Request/correlation ID.
- Component/service version.
- Inspected stack trace sent only to an appropriately permissioned log store when genuinely needed.

Do not return verbatim stack traces or exception messages to clients. Clients typically only need an error code, a generic message, a request ID, and appropriate next steps. Technical details remain in controlled server logs.

### 5.1. Example Converting Exceptions into Safe Error Events

~~~js
function safeErrorCode(error) {
  if (error?.code === "DEPENDENCY_TIMEOUT") {
    return "DEPENDENCY_TIMEOUT";
  }
  if (error?.code === "VALIDATION_FAILED") {
    return "VALIDATION_FAILED";
  }
  return "INTERNAL_ERROR";
}

function toSafeErrorEvent(error) {
  return {
    errorType: allowedErrorTypes.has(error?.name)
      ? error.name
      : "UnknownError",
    errorCode: safeErrorCode(error),
    retryable: isKnownTransientError(error)
  };
}
~~~

This example outputs only schema-defined metadata. In a real system, allowedErrorTypes and classification functions must be defined in the application. Do not include error.message in events by default. If a stack trace is required for diagnosis, log it separately after inspecting for potential secrets, bounding size, and restricting viewer permissions.

### 5.2. Tiering Log Detail

Logs can be separated by sensitivity and purpose:

- **Operational logs:** events, components, error codes, duration, and correlation ID; accessible by operations teams per role.
- **Restricted diagnostic logs:** stack traces or deeper diagnostics, only when needed, with narrow access, short retention, and auditing.
- **Audit logs:** recording who performed which action on which resource and the outcome; requiring integrity and dedicated write permissions.

Do not log raw request/response copies to restricted logs as a shortcut. If incident response genuinely needs payloads, use a dedicated evidence capture workflow with approval, encryption, expiration, and auditing; do not turn debug logging into a permanent secret store.

## 6. Do Not Log Entire Requests, Responses, or Headers

Some middleware includes automatic request/response logging modes. Default configurations may record URLs, queries, headers, bodies, cookies, or responses. Review each plugin and disable default capture unless needed.

Fields to avoid or handle specially:

| Source | Risk | Safe Alternative |
|---|---|---|
| Authorization header | Bearer token, Basic credentials, or API key | Log auth scheme, authentication outcome, and pseudonymized principal ID if needed. |
| Cookie / Set-Cookie | Session ID, refresh token, and login state | Log session event ID or request ID; do not log cookie values. |
| Query string | Reset token, email, search term, or personal data | Log route template and selected parameter names; omit sensitive values. |
| Request body | Passwords, payment data, records, or file contents | Log schema version, size, field validation code, and object ID. |
| Response body | PII, secrets, or another tenant's data | Log status, response size, and outcome; do not capture body by default. |
| Full URL | Queries may hold secrets; paths may hold sensitive IDs | Log route template or URL stripped of query/fragment and direct identifiers. |
| User-Agent / Referer | Arbitrary strings, URLs containing sensitive data | Bound length, parse/normalize, and log only if purposeful. |
| SQL/connection errors | Queries, bind values, hostnames, and credentials | Log operation, database error code, and controlled query fingerprint. |

If payload debugging is needed, create a temporary, narrowly scoped mechanism: target specific tenants/requests, strip sensitive fields per schema, limit bytes, enforce automatic expiration, and audit who enabled/disabled it. Never enable system-wide body logging in production to chase a localized bug.

## 7. Preventing Log Injection and Preserving Event Structure

Untrusted input may contain CR, LF, tabs, control characters, or strings spoofing severity/timestamps. Concatenating input into text log lines allows an attacker to forge fake log entries, corrupt analysis tools, or cover tracks.

Countermeasures:

- Prefer structured logging with a standard JSON serializer.
- Never concatenate input directly into log templates or field names.
- Bound the length of every user-controlled field.
- Normalize or escape CR/LF and control characters per log format.
- Use fixed event names and severities from code; never let clients choose log levels.
- Avoid logging raw multiline payloads; if needed, store as separate artifacts with restricted access.
- Check downstream parsers, terminals, SIEMs, CSV exports, and dashboards.

JSON serialization escapes characters required to keep JSON valid, but does not automatically redact or guarantee safe rendering in all downstream systems. If logs are exported to HTML, encode for HTML context; if exported to CSV/Excel, handle formula injection; if rendered in a terminal, escape control sequences. Each sink has its own rules.

### 7.1. Bounding and Normalizing Logged Input

For fields such as an external reference or filename, log only when necessary, limit bytes/length, and convert control characters into safe representations. Do not arbitrarily trim or strip characters if doing so destroys investigative evidence; you can retain a hash or reference to separately stored evidence.

Never use unbounded input as log keys or metric labels. An attacker can send millions of distinct values, inflating cardinality, storage costs, and making dashboards unusable. Use fixed field names and classify values into predefined buckets.

## 8. Correlation IDs and Trace Context

Correlation IDs link logs across gateways, services, queues, and workers without logging payloads. Ideally, the server generates a random request ID per request or validates the ID format from a trusted system before use. Never treat a client-sent ID as proof of identity or permission.

For distributed tracing:

- Parse traceparent per standard format and reject malformed values.
- Do not log full baggage if it may contain PII or secrets.
- Propagate only allowlisted baggage fields and bound their size.
- Do not use trace IDs as authorization keys.
- Do not put user IDs/emails into span names or metric labels.
- Preserve the same correlation ID across message metadata when contracts and policies permit.

Trace attributes are also telemetry output and require the same data classification as logs. Using OpenTelemetry or a tracing SDK does not automatically guarantee data sanitization.

## 9. Redaction in the Log Pipeline

Application-level redaction is the first layer. Collectors, processors, and SIEMs can apply additional policies to reduce risk if events arrive from an un-updated service. However, collectors receive data only after it has left the process; raw data may still reside in network buffers, spool files, or queues.

Pipeline design:

1. **Application:** allowlist event fields, redact secrets, limit sizes.
2. **Transport:** TLS, service-to-service authentication, and dedicated queues/topics.
3. **Collector:** validate schemas, drop disallowed fields, apply secondary redaction.
4. **Storage:** encryption at rest, per-index/tenant access control, and retention.
5. **Search/export:** audit queries, restrict exports, and encode per output context.
6. **Deletion:** handle expiration, purge copies, snapshots, and archives per policy.

Never grant a log collector access to business databases solely to enrich metadata. Do not send logs containing secrets to telemetry vendors or SaaS platforms without evaluating data residency, retention, access, and subprocessors.

## 10. Access Control, Retention, and Integrity

Logs can remain sensitive even after redaction. Apply:

- Role-based access control by duty; do not grant every developer or operator access to every index.
- Separate read, export, pipeline administration, and log deletion permissions.
- Audit queries/exports for sensitive or restricted diagnostic logs.
- Encrypt in transit and at rest; manage keys separately.
- Retain logs according to purpose and legal requirements; never retain indefinitely.
- Limit copies in caches, backups, archives, and personal machines.
- Protect audit/security log integrity using append-only write permissions or appropriate tamper-evident controls.
- Synchronize clocks and keep timestamps/timezones unambiguous.

Do not use long retention to compensate for missing correlation IDs or missing metadata. Log the exact information needed for investigation and delete it when the retention purpose expires.

## 11. Application Logs, Audit Logs, and Security Events

These three log types may share infrastructure but serve different purposes:

| Type | Examples | Characteristics |
|---|---|---|
| Application/operational log | Failed request, timeout, job completion | Supports debugging and operations; often has volume-based sampling/retention. |
| Audit log | Who changed permissions, downloaded documents, or updated config | Requires actor, action, target, outcome, timestamp, and integrity; independent of debug level. |
| Security event | Login failure, policy violation, suspicious input, or rate limit trigger | Requires classification, correlation, alerting, and response workflows. |

Do not record audit events simply by adding a debug log line that might be sampled out or disabled by environment. Auditable actions must flow through a durable mechanism with dedicated write permissions. Conversely, do not treat application logs as an official audit trail without appropriate integrity, retention, and access controls.

## 12. Example Safe Event for Validation Errors

A structured event might look like:

~~~json
{
  "timestamp": "2026-12-12T10:15:30.000Z",
  "severity": "WARN",
  "event": "api_validation_failed",
  "service": "orders-api",
  "environment": "production",
  "request_id": "req_7f2a...",
  "route": "/api/v2/orders",
  "method": "POST",
  "schema_version": "v2",
  "error_code": "INVALID_FIELD",
  "field_path": "items[2].quantity",
  "duration_ms": 14
}
~~~

This event identifies the endpoint, version, field path, and error without storing the request body or user-submitted value. In implementation, timestamp, service, and environment are produced from trusted runtime/config; the request ID must be validated or server-generated. field_path must be bounded and must not contain field values.

If value-based error analysis is needed, consider logging classified categories such as below_minimum or invalid_format instead of the raw value. Do not log entire values merely because it makes reproducing bugs easier.

## 13. Example Handling Exceptions and Responding to Clients

The server can record a controlled diagnostic event while returning a generic error:

~~~js
function handleUnexpectedError(error, req, res, logger) {
  const requestId = req.id;

  logger.error({
    event: "unhandled_request_error",
    requestId,
    route: req.route?.path ?? "unmatched",
    method: req.method,
    errorType: allowedErrorTypes.has(error?.name)
      ? error.name
      : "UnknownError",
    errorCode: safeErrorCode(error)
  }, "Request failed");

  res.status(500).json({
    error: {
      code: "INTERNAL_ERROR",
      message: "An error occurred. Please try again later.",
      requestId
    }
  });
}
~~~

This example does not log error.message or stack traces in operational logs. If a stack trace is needed, add it via a separate diagnostic path after inspection and redaction; only authorized personnel may view it. Never send error.message, SQL, absolute paths, or dependency responses to clients. The request ID gives users a reference for support teams to locate the corresponding log.

Do not let errors occurring inside the logger itself mask the original error or cause the request to crash uncontrollably. Logging failures need minimal metrics/fallbacks; fallbacks must not print raw secrets to the console.

## 14. Sampling and Bounding Log Volume

Sampling can reduce costs for repetitive events or successful traces, but must not drop mandatory audit/security events. Rules:

- High-volume successful requests can be sampled while retaining aggregate metrics.
- Retain error logs per policy while limiting duplicate storms and payload sizes.
- Never randomly sample mandatory audit events.
- Do not let attackers trigger log floods by repeatedly sending malformed requests.
- Rate-limit logs per event class/actor/tenant and track metrics for dropped events.
- When sampling traces, retain error-related or high-latency traces per policy.

Never silently drop logs when the system is overloaded. Emit metrics for dropped logs, collector backlogs, and disk pressure; maintain operational fallbacks so teams know observability is degraded.

## 15. Testing Redaction and Log Output

Redaction must be tested like a security control. Tests should use dummy values shaped like tokens, cookies, passwords, emails, URL queries, and exceptions containing secret markers; verify the markers never appear in any log output.

| Category | Test Case | Expected Result |
|---|---|---|
| Secret fields | Authorization, cookie, password, API key | Absent from logs; removed or replaced with marker. |
| Nested objects | Secrets in nested objects, arrays, or metadata | Properly redacted; event allowlist does not accidentally serialize raw objects. |
| Exceptions | Message/stack containing tokens, SQL binds, or URL queries | Does not leak through error serializers or fallback loggers. |
| URLs | Query containing reset tokens or emails | Only route template or sensitive-data-stripped URL is logged. |
| CR/LF | Input containing newlines, tabs, and control characters | Cannot spoof events or break log structure. |
| Long input | Very long fields or many fields | Bounded; does not cause log amplification. |
| Unicode | Control characters, bidi, and unusual strings | Displays safely in collector/dashboard/export. |
| Unknown fields | Request has new field containing a secret | Does not appear automatically when log schema uses an allowlist. |
| Trace baggage | Attributes containing PII or tokens | Stripped or allowlisted per policy. |
| CSV/HTML export | Logs containing equals signs, formula prefixes, or markup | Output is encoded/neutralized per target sink. |
| Access control | Unauthorized user searches restricted logs | Denied and access attempt is audited. |
| Retention | Expired events in indices, archives, and backups per policy | Data deleted or rendered inaccessible on schedule. |
| Log outage | Collector unavailable or disk nearly full | Metrics/alerts emitted; fallback does not log raw secrets. |

Tests should inspect actual output after formatters, transports, and collectors, not merely invoke an isolated redact function. For every framework/SDK, add regression tests on version upgrades because serializers may change which fields they emit.

## 16. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Logging full requests/responses | Leaks tokens, PII, and business payloads. | Build events from a field allowlist. |
| Redacting only at dashboards | Raw data is already transmitted and stored in the pipeline. | Redact in the application before the first sink. |
| Assuming JSON logging strips secrets | JSON only serializes; it does not remove sensitive data. | Combine allowlists and redaction. |
| Logging raw exception objects | Messages/stacks may contain input, SQL, or credentials. | Convert to safe error events; isolate stacks with controls. |
| Using generic regex to catch all tokens | May miss new formats or strip useful data. | Keep secrets out of events; schemas and allowlists are the primary layer. |
| Logging raw URLs | Queries/fragments may contain tokens or PII. | Log route templates and selected parameter metadata. |
| Concatenating input into text logs | CR/LF can cause log injection. | Structured logging, bounds, and sink-specific escaping. |
| Using user input as metric labels | Cardinality and costs grow without bound. | Use enum labels with finite value sets. |
| Retaining logs indefinitely | Increases unauthorized access risk and retention violations. | Set purpose-based retention, purge copies and archives. |
| Enabling broad debug logs in production | Widespread collection of payloads/secrets. | Use scoped, time-bound, audited, redacted debug logging. |
| Using application logs as audit logs | Events can be sampled, dropped, or altered. | Use a dedicated audit pipeline with integrity controls. |

## 17. Design and Review Checklist

1. Does every log event have a clear operational purpose and a field allowlist schema?
2. Is serializing full requests, responses, users, database entities, and exception objects avoided?
3. Are passwords, tokens, cookies, API keys, connection strings, and personal data stripped before the first sink?
4. Does redaction cover nested fields, error serializers, middleware, SDKs, and fallback loggers?
5. Are stack traces necessary, inspected, bounded, and protected by separate access permissions?
6. Are URLs stripped of sensitive queries/fragments; are headers stripped of Authorization/Cookie?
7. Is untrusted input length-limited and escaped against log injection?
8. Is structured JSON parsed properly at collectors and re-encoded for HTML/CSV/terminal sinks?
9. Are correlation IDs/trace contexts validated and free of PII/secrets?
10. Does the log store enforce RBAC, encryption, search/export auditing, and retention/deletion?
11. Do audit events and security events use appropriate pipelines without being lost to debug sampling?
12. Are there metrics/alerts for log drops, log floods, collector outages, and DLQs/backlogs?
13. Do regression tests check secret markers after formatters, transports, and collectors?
14. Is there a temporary debugging procedure with scope, owner, expiry, and auditing?

Detailed server-side logging must preserve information identifying the request, component, version, error category, and processing stage while stripping secret data before writing. Build events from allowlists, redact in the application, bound inputs and outputs, protect log stores with appropriate access controls and retention, and return generic errors with a request ID to clients. Structured logging keeps events structured; it does not make data safe by itself. Test the entire pipeline to ensure secrets never leak through formatters, collectors, exports, or fallback loggers.