# Do Not Reflect Raw Input in Error Responses

Error responses are data leaving the application and may be rendered, logged, forwarded, or automatically processed by another system. Therefore, error messages must also comply with output data protection rules. When an application embeds raw input directly into an error message, the request sender can control content appearing in browsers, logs, dashboards, terminals, or API responses.

Within the input/output security module, this principle applies to every intake and response boundary: HTTP requests, producer messages, form data, filenames, query parameters, headers, and JSON payloads. Return a stable error code along with enough information for the client to fix the request; keep diagnostic data in controlled internal channels. Never use sender-supplied strings as public error messages.

## 1. Why Reflecting Input in Errors Is Dangerous

A validation error often looks harmless if it merely appends an invalid value to a sentence. For example, the application returns:

~~~text
Invalid value: <img src=x onerror=alert(1)>
~~~

If the frontend inserts this message into the DOM via an HTML-interpreting mechanism, the error content can become reflected XSS. Wrapping the response in JSON does not eliminate the risk: the client may read the **detail** field and assign it to **innerHTML**. Data passing through JSON still requires safe handling at the final display sink.

Reflecting input also causes other issues:

- **Secret leakage:** errors can repeat access tokens, cookies, passwords, API keys, personal data, or sensitive business data that a user sent by mistake.
- **Internal structure leakage:** messages from databases, parsers, operating systems, or libraries can reveal table names, SQL queries, absolute paths, hostnames, software versions, stack traces, and configurations.
- **Log injection:** input containing CR/LF or control characters can forge log lines, corrupt events, or mislead operators.
- **Header injection:** if an error string is placed into headers such as **X-Error-Message** or **Location** without controls, newline characters can corrupt response structure on unsafe processing stacks.
- **XSS in operational tools:** dashboards, admin pages, dead-letter queue UIs, and support tools may display error messages. A dangerous value stored and later rendered can still cause stored XSS.
- **Denial of service and noise:** very long or deeply nested inputs inflate error responses and increase serialization, storage, and rendering costs.
- **Information disclosure via error differences:** overly detailed error text can help enumerate accounts, resources, data fields, or internal processing states.

Input does not need to be an attack payload. A filename containing personal data, a long search string, or a malformed payload can also be logged and surface where the sender did not expect.

## 2. Two-Tier Error Information Design

Clearly separate client-facing information from operations-facing information.

| Channel | Purpose | Appropriate Content |
|---|---|---|
| Public error response | Help the client understand why the request was rejected and how to fix it | HTTP status, stable error code, generic message, known field names, per-field error codes, request ID |
| Internal logs and diagnostics | Support investigation, remediation, and monitoring | Request ID, route template, error type, error code, authenticated producer/service, controlled stack trace when needed |
| Raw data for special investigation | Incident analysis or evidence per an approved process | Collected only with clear justification, restricted access and retention, secrets masked or stripped |

Never copy raw exceptions or request copies from internal channels into public responses. Likewise, do not assume internal logs can safely store all input: logs are often replicated across multiple systems, accessed by many people, and retained for long periods. Record only the minimum necessary attributes.

A good error response typically answers three questions: at what level did the request fail, what can the client do next, and what code should be provided when contacting support. It does not need to repeat the input content that caused the error.

Safe JSON response example:

~~~json
{
  "type": "about:blank",
  "title": "Request validation failed",
  "status": 422,
  "code": "INVALID_REQUEST",
  "requestId": "req_7Kp4m2Qx",
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "Email address has an invalid format."
    }
  ]
}
~~~

The **code**, **field**, and **message** fields are derived from application-defined lists. **requestId** is generated on the server side. The response does not contain the email value submitted by the client, exception messages, or stack traces. If using the Problem Details format for HTTP APIs, standard fields such as **type**, **title**, **status**, **detail**, and **instance** can be used; extension fields must also be constructed from controlled data. Never put raw input into **detail** or **instance**.

## 3. Selecting Detail Levels by Error Category

Clients need enough information to take action, but the level of detail must fit the error type and trust boundary.

| Scenario | Appropriate Response | Avoid Returning |
|---|---|---|
| Invalid JSON syntax | **400 INVALID_JSON** stating the request body is not valid JSON | The malformed JSON snippet, parser exception, or positions containing secret content |
| Validation failure | **422 INVALID_REQUEST** and a list of known fields with error codes | Invalid values, the entire object, or sensitive internal rules |
| Missing authentication | **401 AUTHENTICATION_REQUIRED** | Received tokens, cookies, signature verification details |
| Insufficient permission | **403 FORBIDDEN** or generic response per policy | Internal role names, policy expressions, data of other resources |
| Resource not found | **404 NOT_FOUND** per disclosure policy | Database queries, storage paths, info aiding private resource probing |
| File rejected | **415 UNSUPPORTED_MEDIA_TYPE** or **422 FILE_REJECTED** | Temporary paths, client-sent filenames if unnecessary, sensitive scanner output |
| Limit exceeded | **413 PAYLOAD_TOO_LARGE** or **429 TOO_MANY_REQUESTS** | Internal sizes, sensitive protection thresholds, or infrastructure state |
| Unexpected error | **500 INTERNAL_ERROR** with request ID | Stack traces, SQL queries, exception messages, environment variables, or config |

HTTP codes must reflect proper protocol semantics. Do not turn every error into **200 OK** with a **success=false** field, as clients, proxies, and monitoring systems will struggle to interpret it correctly. Similarly, do not return **500** for all validation errors: client-submitted errors generally need a 4xx status and a stable error code.

For authentication and authorization, consider whether two differing responses reveal the existence of an account or resource. For example, in a password recovery flow, a generic message may be preferable to confirming whether an email is registered. This decision must remain consistent with the service's data protection policy.

## 4. Generating Error Messages from Defined Codes and Rules

Do not take the following directly from input or exceptions to construct responses:

- Invalid values, search strings, header names, filenames, or payload snippets.
- **exception.message**, **str(error)**, parser diagnostics, or messages from database drivers.
- File paths, SQL statements, shell commands, internal URLs, or bucket names.
- Stack traces, internal class names, table names, hostnames, infrastructure IP addresses, or configurations.
- Tokens, cookies, authorization headers, session IDs, passwords, or personal data.

Instead, map internal errors to public codes and predefined messages. A validator may know that the email field has an invalid format, yet the response only needs to state that the **email** field has an invalid format. If the client needs to distinguish multiple error types, use codes like **REQUIRED**, **INVALID_FORMAT**, **OUT_OF_RANGE**, or **UNSUPPORTED_VALUE**; there is no need to return the offending value.

For field names not recognized by the schema, do not reflect arbitrary key names. Return a generic error for **body** or **request**, or include only paths present in the schema allowlist. Limit the number of returned errors so payloads do not bloat when a request contains thousands of invalid fields.

Public messages should be stable, concise, and localizable. Clients can rely on error codes to display language-appropriate content. Never force clients to parse free-form prose or exception text to decide control flow.

## 5. API Error-Handling Middleware Example

The following JavaScript snippet illustrates mapping validation errors and unexpected errors to public responses. Field codes and validation codes must come from an application-controlled schema.

~~~javascript
const PUBLIC_VALIDATION_CODES = new Set([
  "REQUIRED",
  "INVALID_FORMAT",
  "OUT_OF_RANGE",
  "UNSUPPORTED_VALUE"
]);

function toPublicValidationErrors(issues) {
  return issues.slice(0, 20).map((issue) => {
    // Only return field paths recognized by the schema.
    const field = knownSchemaPath(issue.path) || "body";
    const code = PUBLIC_VALIDATION_CODES.has(issue.publicCode)
      ? issue.publicCode
      : "INVALID_VALUE";

    return {
      field,
      code
    };
  });
}

function apiErrorHandler(err, req, res, next) {
  // requestId is generated server-side by trusted middleware.
  const requestId = req.context.requestId;
  const isValidationError = err instanceof RequestValidationError;

  const status = isValidationError ? 422 : 500;
  const code = isValidationError
    ? "INVALID_REQUEST"
    : "INTERNAL_ERROR";

  // Log minimal metadata; do not log request body or err.message.
  logger.error({
    requestId,
    route: req.route ? req.route.path : "unmatched",
    method: req.method,
    errorClass: classifyErrorForLogs(err),
    code
  }, "request failed");

  const body = isValidationError
    ? {
        type: "about:blank",
        title: "Request validation failed",
        status,
        code,
        requestId,
        errors: toPublicValidationErrors(err.issues)
      }
    : {
        type: "about:blank",
        title: "Internal Server Error",
        status,
        code,
        requestId
      };

  res
    .status(status)
    .type("application/problem+json")
    .json(body);
}
~~~

Key invariants to maintain during implementation:

- **req.context.requestId** must be generated and validated by a trusted server or gateway. Do not copy an arbitrary header as the request ID without format, length, and anti-spoofing rules.
- **knownSchemaPath** returns only known fixed field names. Never return raw **issue.path**, especially when paths can contain client-chosen keys.
- **issue.publicCode** must be mapped through an allowlist. Do not include **issue.message**, **issue.input**, or raw error objects in responses.
- The logger in the example does not receive the full **err**. If a stack trace is needed to investigate unexpected errors, send it to an internal sink with appropriate permissions, secret masking policies, and retention limits.
- Do not send exception messages or stack traces in response headers. Response bodies use the framework's JSON serializer, never manual string concatenation.

This is an illustrative example; middleware structure, error types, and logger APIs must be adapted to the actual framework. The principle remains constant: only application-controlled fields may appear in responses.

## 6. Output Encoding Remains Necessary Even After Constructing Safe Errors

Even an application-defined message can be placed into the wrong context. Output encoding must happen where data is emitted, because each context has distinct syntax rules.

| Display or Usage Context | Handling |
|---|---|
| JSON API | Use the framework's JSON serializer; do not concatenate strings to build JSON |
| HTML text or attribute | Use template auto-escaping or context-appropriate HTML encoding |
| JavaScript | Avoid embedding error messages into script code; pass data via safe JSON and update DOM through proper APIs |
| URL or redirect | Do not put error strings into URLs; parse and allowlist redirect targets if navigation is required |
| HTTP header | Use only values with controlled formats; do not let input or exception text construct headers |
| SQL | Use parameterized queries; do not concatenate error messages or input into statements |
| Shell | Do not pass error messages or input into shell commands; use fixed-argument process APIs if process execution is truly needed |
| Logs and terminals | Use structured logging, bound lengths, and handle control characters per target format |

| Technique | Role at Request and Error Response Boundaries |
|---|---|
| Input validation | Check type, length, format, and business rules before processing. Errors should only identify known fields and rule codes; no need to return failed values. |
| Canonicalization | Convert data to a uniform representation per protocol rules before comparison or checking. Avoid multiple decodings and reject ambiguous representations. |
| Sanitization | Transform data for a specific purpose, such as stripping control characters from log fields if policy permits. Never treat sanitization as guaranteeing string safety across all contexts. |
| Output encoding | Encode data at the output point per target syntax: JSON serializer for JSON, HTML encoding for HTML text/attributes, and appropriate APIs for DOM. |

Validation, canonicalization, and sanitization process data at different stages; they do not replace output encoding. A value that passed validation can still contain characters with special meaning in HTML or JavaScript. For error responses, the safest practice is keeping raw input out of messages; if an allowed field label must be displayed, it still must be encoded at the consuming sink. A JSON serializer protects JSON syntax, yet the frontend must still render strings as text rather than HTML.

Example of how the frontend should render error content as text:

~~~javascript
const message = responseBody.title || "Request failed";
document.querySelector("#error-message").textContent = message;
~~~

Never use **innerHTML** to insert API error messages into the page:

~~~javascript
// Unsafe: response string is interpreted as HTML.
document.querySelector("#error-message").innerHTML = responseBody.detail;
~~~

Even if the backend currently sends only static messages, the frontend should still use text-rendering APIs. This preserves the safety boundary if responses change or another service returns untrusted content in the future.

JSON encoding is not HTML encoding. A properly JSON-serialized string can become dangerous when the frontend reads it and inserts it into HTML. Similarly, URL encoding does not replace scheme/host validation, and HTML escaping does not make a shell command safe.

## 7. Handling Errors Related to Files and Parsers

Uploaded files often contain significant user-controlled data: filenames, extensions, MIME types, content, document metadata, and declared paths. Do not reflect these values in error responses.

For example, instead of returning:

~~~text
Cannot open C:\uploads\customer\secret-report.xlsx: parser failed at ...
~~~

return a stable message:

~~~json
{
  "status": 422,
  "code": "FILE_REJECTED",
  "message": "The uploaded file could not be processed.",
  "requestId": "req_7Kp4m2Qx"
}
~~~

On the server side:

- Generate internal storage names; never use client filenames as physical paths.
- Check size, actual content type, format signatures, and structure before processing.
- Limit processing time, memory, page counts, entry counts, and decompression depth.
- Do not return temporary paths, internal directory names, scanner messages, or parser exceptions to clients.
- If users need to know which file was rejected, show only a validated safe label encoded at the UI. Consider omitting the original name if filenames may contain sensitive data.
- Record error codes, request IDs, and processing types in logs. Avoid storing file contents or sensitive metadata unless necessary.

For JSON, XML, archive, or document format decoding errors, do not return snippets of the malformed data. Parser diagnostics can contain payload fragments or internal information. Map them to codes like **INVALID_JSON**, **UNSUPPORTED_DOCUMENT**, or **FILE_REJECTED**.

## 8. Logging Errors Without Copying Secrets

Logs need to link events belonging to the same request and identify the failing component. A server-generated request ID is the right bridge between responses and logs. Clients may send their own request ID to aid tracing, but the server should not trust it as a unique identifier or allow it to replace the internal ID.

A structured event log might record:

~~~json
{
  "event": "request_failed",
  "requestId": "req_7Kp4m2Qx",
  "route": "/v1/accounts/{accountId}",
  "method": "POST",
  "status": 422,
  "errorCode": "INVALID_REQUEST",
  "errorClass": "RequestValidationError"
}
~~~

Prefer logging route templates instead of full URLs to avoid storing query strings containing tokens or personal data. Never log Authorization, Cookie, request bodies, passwords, access tokens, session IDs, or sensitive field values. Avoid using arbitrary input as metric names or labels because it can cause cardinality explosions.

If diagnosing a specific field is required, log the schema field name, failed rule code, and general data category. Collect sample values only with explicit approval and clear justification; values must be bounded, masked, and access-controlled. Plain hashing is not always sufficient to protect data with small or predictable value domains.

When logging externally supplied strings is truly necessary, bound their length, escape control characters per the log format, and use a structured serializer. Escaping logs does not make data trustworthy for an HTML dashboard; log-viewing UIs must still output-encode for their context.

## 9. Testing to Prove Input Is Not Reflected

Error response tests must inspect bodies, headers, logs, and error-consuming UIs. Checking only the HTTP status is insufficient.

Use test values with unique markers, such as **REFLECT_TEST_8f2c**, to verify they never appear outside permitted places. The test suite should cover:

- Strings with quotes, angle brackets, HTML tags, event attributes, and JavaScript-like strings.
- CR, LF, tabs, control characters, unusual Unicode, and very long strings.
- Malformed JSON, unknown keys, deeply nested structures, wrong data types, and duplicate fields.
- Filenames, MIME types, fake paths, malformed archives, and documents with unusual metadata.
- Tokens, cookies, or password-like strings placed in test fields to verify data masking.
- Errors from databases, filesystems, parsers, HTTP clients, and child processes to verify exception messages do not leak into responses.
- Unauthenticated requests, insufficient permission, and non-existent resources to verify responses do not leak sensitive information.

Specific test criteria:

1. Public responses contain only status, error code, static message, and permitted metadata fields.
2. No input values, exception messages, stack traces, SQL queries, internal paths, or secrets appear in response bodies or headers.
3. Request IDs are server-generated with bounded format and length, appearing consistently in responses and logs.
4. Validation issue counts and response sizes are bounded.
5. Logs contain no tokens, cookies, passwords, or sensitive bodies; control characters cannot forge log lines.
6. Frontends render error text via safe APIs without interpreting it as HTML or JavaScript.
7. Unexpected errors return generic responses with appropriate statuses; diagnostic details remain exclusively in controlled internal systems.

Have regression tests for each endpoint and each error type. A small change like adding **err.message** to a response or switching from **textContent** to **innerHTML** can break the security boundary.

## 10. Pre-API-Release Checklist

- [ ] Error responses are treated as untrusted output and follow a dedicated design policy.
- [ ] Raw input, headers, filenames, payloads, or exception messages are not reflected.
- [ ] Public error codes are stable; messages are predefined and contain no sensitive data.
- [ ] Field names in validation responses come from schemas/allowlists, not arbitrary request keys.
- [ ] Unexpected errors return generic messages; stack traces and infrastructure details stay in controlled internal channels.
- [ ] Request IDs are generated server-side and used to link responses to logs.
- [ ] JSON responses are serialized by libraries; frontends use text APIs or safe rendering mechanisms.
- [ ] HTML, JavaScript, URLs, headers, SQL, shells, and logs are handled according to their exact context.
- [ ] File-processing errors do not leak paths, metadata, or parser/scanner diagnostics.
- [ ] Logs are bounded, redacted of secrets, protected against log injection, and do not use input as metric labels.
- [ ] Tests cover attack strings, long input, Unicode, parser errors, and dependency errors.
- [ ] Tests verify marker values are not reflected into responses or logs.

The principle to uphold across every endpoint is: **clients receive safe error codes and guidance; internal systems receive the minimum diagnostic information needed**. When error responses do not copy raw input, the application reduces risks of XSS, secondary-system injection, and data leakage while still helping clients fix requests and operations trace incidents via request IDs.