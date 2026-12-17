# Safe and Helpful Error Messages

Error messages are part of the user interface and also a security boundary. When input data is invalid, users need to know what to fix in order to proceed. At the same time, responses must not disclose internal structures, other people's data, anti-fraud rules, or information that helps attackers enumerate the system.

A sound design separates user-facing information from operational diagnostics. Users receive clear, stable, actionable messages. The system records error codes, necessary technical context, and correlation IDs for investigation, with sensitive data removed or masked.

This lesson falls within the scope of protecting application input and output data. The focus is on turning validation results into safe, consistent, and helpful errors across both UIs and APIs.

## Learning outcomes

After this lesson, developers will be able to:

- Distinguish syntax errors, schema errors, business errors, authentication errors, authorization errors, and system errors.
- Design messages that help users fix inputs without revealing internal information.
- Build API error contracts with stable codes, appropriate messages, and correlation IDs.
- Prevent data leaks via login, account recovery, permission checks, and sensitive operations.
- Render and log error messages safely in HTML, JSON, and log contexts.
- Test error content, HTTP status codes, access controls, and diagnostic records.

## 1. Why error messages must be designed

Error messages serve two responsibilities:

1. **Assisting users:** explaining what happened, which field needs attention, and what step to take next.
2. **Protecting the system:** limiting disclosed details, avoiding reflection of malicious data, and preventing enumeration of accounts, resources, or internal configuration.

Overly generic messages like "Invalid data" force users to guess and repeatedly resubmit. Conversely, messages copied verbatim from database, parser, or framework exceptions can leak table names, paths, queries, library versions, tokens, or other users' data.

Design two separate information flows:

- **Public response:** curated content safe to display to users or API clients.
- **Internal diagnostics:** internal error codes, stack traces when needed, exception types, involved services, and correlation IDs; accessible only to authorized personnel.

~~~mermaid
flowchart TD
    A["Input data"] --> B["Parser and validator"]
    B --> C{"Result"}
    C -->|"Valid"| D["Business processing"]
    C -->|"Invalid"| E["Known error codes and fields"]
    D --> F["Public result"]
    E --> G["Map to public message"]
    G --> H["Safe response"]
    E --> I["Filtered diagnostic event"]
    D -->|"Unexpected exception"| J["Boundary error handler"]
    J --> K["Generic error message"]
    J --> L["Controlled internal log"]
~~~

Do not let parsers, ORMs, authentication libraries, or external services dictate what gets returned to clients. The application needs an error-mapping layer at the HTTP, RPC, or UI boundary to govern outgoing information.

## 2. Classify errors before writing messages

Not all errors should be expressed the same way. Classification determines the right message, HTTP status code, and level of detail.

| Error category | Examples | Information suitable for users |
|---|---|---|
| Syntax or format | Malformed JSON, unparseable date | Accepted format and field location if safe |
| Schema or validation | Missing required field, quantity out of bounds | Field to fix and clear rule |
| Business rule | Cannot transition order status | Next action or publicly permissible business reason |
| Authentication | Not signed in, invalid credentials | Safe instructions to sign in or retry |
| Authorization | Not permitted to perform operation | Brief message without revealing resources or others' permissions |
| State conflict | Data was updated elsewhere | Refresh or reload data before retrying |
| Resource limit | Request too large, rate limit exceeded | Limit or when to retry if policy allows |
| System error | Database timeout, dependent service unavailable | Temporary notice and request ID for support |

Key rules:

- Validation errors are typically 4xx errors caused by requests failing the contract. Unexpected coding or infrastructure errors must be handled as server errors, never disguised as input validation errors.
- Do not return technical exception messages just because they occurred during a user-initiated request.
- Do not turn authorization errors into validation errors. Users may submit valid data and still lack permission to perform the operation.
- Do not disclose sensitive business rules if doing so could help bypass controls, commit fraud, or enumerate data.
- Classify errors on the server based on actual state; never trust error codes sent by clients.

## 3. Write clear and actionable validation messages

A helpful message typically answers three questions:

1. Which field or operation has a problem?
2. What does the user need to fix?
3. What can they do next?

Examples:

| Less helpful message | Better message |
|---|---|
| Invalid data | Enter an email address in the format name@domain |
| Invalid value | Quantity must be an integer from 1 to 20 |
| Request failed | Choose a date that is not in the past |
| Error code 1042 | Uploaded file exceeds the allowed size limit |
| Wrong data | End date must be on or after the start date |

Good messages describe the rule at a level the user can act upon. There is no need to reveal how the validator is implemented, internal regexes, table names, or system architecture.

### 3.1 Use specific and neutral wording

- Refer to fields using familiar UI labels, such as "Email address" rather than `user.email`.
- Use short, active sentences and avoid blaming the user. "Enter a valid phone number" is better than "You entered wrong data."
- When limits exist, state units and ranges clearly: "File must be smaller than 10 MB."
- For dates and times, state the time zone or rule clearly if it affects the outcome.
- Avoid showing only a code like `E_VALIDATION_003` to users. Machine codes can accompany responses for client handling, but human-readable messages are still needed.
- Never state that an action succeeded unless the server has confirmed the outcome.

### 3.2 Provide only necessary rules

Information about length limits, formats, allowed choices, or required fields helps users complete forms. However, the level of detail must match the risk.

Examples:

- You can say "Password does not meet security requirements" and show publicly documented criteria.
- Do not reveal internal anti-fraud rules or anomaly-detection thresholds.
- For public forms, you can list required fields known from the schema.
- For sensitive operations, messages may need to be more generic to avoid confirming whether an account or resource exists.

### 3.3 Do not reflect raw input values

Do not include user- or external-system-supplied values in error messages unless necessary. Values may contain:

- HTML or JavaScript attempting XSS.
- Long strings designed to overflow UI layouts or logs.
- Newline characters designed to forge logs.
- Tokens, emails, identification numbers, or personal data.
- Sensitive content the user is not authorized to see.

Instead of returning "Email abc... is invalid," return "Email address is not in a valid format." When indicating a field, use the field name defined in the server schema rather than taking arbitrary property names from the payload as labels.

If the product has a legitimate reason to echo part of the data back, display only a length-bounded value with sensitive data removed and properly encoded for the target sink. Never do this for passwords, tokens, verification codes, or secrets.

## 4. Design an API error contract

APIs need a consistent error structure so clients can handle errors programmatically and users can understand them. Do not let each endpoint return an arbitrary format.

Responses can use Problem Details per RFC 9457, with standard fields such as `type`, `title`, `status`, `detail`, and `instance`, plus extension fields for error codes, field-level errors, and correlation IDs. Example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid input data",
  "status": 422,
  "detail": "Check the highlighted fields and try again.",
  "code": "validation_failed",
  "errors": [
    {
      "field": "email",
      "code": "invalid_format",
      "message": "Enter an email address in the format name@domain."
    },
    {
      "field": "quantity",
      "code": "out_of_range",
      "message": "Quantity must be between 1 and 20."
    }
  ],
  "requestId": "req_7f31c2"
}
~~~

This is an illustrative contract example. Real APIs must standardize required fields, code naming, field-path representation, and version compatibility policies.

### 4.1 Separate machine codes from display messages

A stable error code allows clients to react without parsing prose:

- `validation_failed`: one or more fields failed rules.
- `invalid_format`: field format is incorrect.
- `out_of_range`: value is outside allowed bounds.
- `resource_conflict`: operation conflicts with current state.
- `request_too_large`: request exceeds size limits.
- `temporarily_unavailable`: service is temporarily unable to process requests.

Error codes must remain stable across copy changes or translations. Never use translated message text in control logic. Never reuse a single code for distinct causes requiring different handling.

### 4.2 Choose HTTP status codes by semantics

| Status | Common cases | Notes |
|---|---|---|
| `400 Bad Request` | Syntactically invalid or unparseable request | Suitable for malformed JSON |
| `401 Unauthorized` | Missing or invalid authentication credentials | Typically requires an authentication challenge |
| `403 Forbidden` | Caller identified, but action is not permitted | Consider `404` if hiding resource existence is required |
| `404 Not Found` | Resource does not exist or is intentionally hidden | Do not confirm resources belonging to another tenant |
| `409 Conflict` | Conflict with current state | For example, resource version changed |
| `413 Content Too Large` | Request body exceeds size limit | No need to reflect the body |
| `415 Unsupported Media Type` | Unsupported `Content-Type` | State accepted media types if appropriate |
| `422 Unprocessable Content` | Request syntax is valid, yet content fails rules | Well-suited for many validation errors |
| `429 Too Many Requests` | Rate limit exceeded | May include `Retry-After` per policy |
| `500 Internal Server Error` | Unexpected server error | Public message must be generic |
| `503 Service Unavailable` | Service temporarily unavailable | May provide `Retry-After` if known |

These are common guidelines rather than a mandate that every API use the exact same status for every case. What matters is a consistent, documented contract and never returning `2xx` for a failed operation.

### 4.3 Limit details in responses

- Return only field names from the public schema. Never echo arbitrary client-supplied property names into responses.
- Cap the number of returned errors. For instance, show at most the first few errors and include a summary notice if more remain.
- Never return raw input, raw bodies, stack traces, SQL, table names, hostnames, system paths, or configuration.
- Never put secrets, tokens, cookies, signatures, or personal data into `detail`, `instance`, or `requestId`.
- Prevent error responses from being unexpectedly cached if they contain user-specific data or sensitive state.
- Use a standard JSON serializer. Never build JSON strings by concatenating messages or input values.

## 5. Prevent information leaks through authentication and authorization errors

Overly detailed error messages can become tools for enumerating accounts, resources, or permissions.

### 5.1 Login and account recovery

If a login screen returns:

- "Email not found" when the account does not exist.
- "Wrong password" when the account exists but the password is incorrect.

An attacker can test lists of emails to identify active accounts. For public login flows, use a generic response such as "Invalid login credentials." Specific causes can be recorded in controlled internal logs.

Similarly, for password recovery requests, public messages should avoid confirming whether an email exists. A message like "If a matching account exists, recovery instructions will be sent" reduces account enumeration risk. Email-sending flows must also enforce rate limits and abuse protections.

### 5.2 Resources and tenants

In multi-tenant systems, errors can reveal whether a record in another tenant exists. If policy requires concealment, return the same public response for both nonexistent resources and resources the caller is not allowed to know about.

Do not return an error like "Order 123 belongs to Company ABC" to an unauthorized caller. Authorization checks must happen on the server based on verified identity and trusted tenant context. Never treat a tenant ID in the request body as proof of authorization.

### 5.3 Error messages and side channels

Beyond text content, differences in processing time, status codes, response sizes, or retry behavior can also leak information.

- For sensitive operations, keep public responses consistent across branches outsiders must not distinguish.
- Avoid queries or email-sending behaviors that diverge markedly depending on whether an account exists.
- Rate-limit and monitor enumeration behavior.
- Do not rely on generic error messages as a substitute for access control or brute-force protections.

You do not need every error to have identical response timing. Assess side channels according to operation sensitivity and practical exploitability.

## 6. Handle errors in the application without leaking exceptions

The boundary error-handling layer must translate internal errors into allowed public error types. Only expected errors should map to specific messages. Unknown exceptions must become generic errors.

The TypeScript example below illustrates using predefined error codes rather than returning raw exception messages:

~~~ts
type PublicField = "email" | "quantity";
type PublicCode = "required" | "invalid_format" | "out_of_range";

const messages = {
  email: {
    required: "Enter an email address.",
    invalid_format: "Enter an email address in the format name@domain.",
    out_of_range: "Email address is too long."
  },
  quantity: {
    required: "Enter a quantity.",
    invalid_format: "Quantity must be an integer.",
    out_of_range: "Quantity must be from 1 to 20."
  }
} as const;

function publicIssue(
  field: PublicField,
  code: PublicCode
) {
  return {
    field,
    code,
    message: messages[field][code]
  };
}

function toPublicError(error: unknown, requestId: string) {
  if (isKnownValidationError(error)) {
    const errors = error.issues
      .map((issue) => mapToAllowedPublicIssue(issue))
      .filter((issue) => issue !== undefined)
      .slice(0, 10);

    return {
      status: 422,
      body: {
        code: "validation_failed",
        detail: "Check the highlighted fields and try again.",
        errors,
        requestId
      }
    };
  }

  // Log filtered internal diagnostics; never expose error.message in the response.
  logInternalFailure({ requestId, error });

  return {
    status: 500,
    body: {
      code: "internal_error",
      detail: "An error occurred while processing the request. Please try again later.",
      requestId
    }
  };
}
~~~

`isKnownValidationError`, `mapToAllowedPublicIssue`, and `logInternalFailure` are application-level implementations. They must verify actual error types, map fields from the known schema, and strip sensitive data. Never coerce an arbitrary exception into a validation error just to avoid returning a `500` status.

### 6.1 Keep root causes on the server

For investigation, internal logs can store:

- Internal error code and exception type.
- Request ID or correlation ID.
- Endpoint, application version, and dependent services.
- Timestamp, duration, and processing status.
- Violated field or validation rule, provided it contains no sensitive data.

Do not store entire request bodies by default. If partial storage is needed for investigation, enforce explicit purpose, access restrictions, retention limits, encryption, and redaction policies. Stack traces belong only in appropriate environments and for authorized personnel; never return them to clients.

### 6.2 Do not mask programming bugs with validation messages

A null-reference error, query error, or configuration error is not "invalid user data." If every exception is caught and returned as `400`, operations loses signal on real incidents and clients may retry erroneously.

Catch expected errors only where sufficient context exists to handle them. For unexpected errors, log once at the boundary, return a generic message, and signal to monitoring that a server error occurred.

## 7. Display errors safely in the UI

Even when messages are server-generated, content can include field names or data from external sources. The UI must still render them appropriately for the context.

### 7.1 HTML and DOM

- Use auto-escaping template/binding mechanisms to display messages as plain text.
- Avoid placing messages into `innerHTML`, event attributes, or script blocks.
- Never build HTML by concatenating strings with input values.
- If formatted HTML messages must be displayed, use only a maintained allowlist sanitizer and restrict permitted sinks.

Example:

~~~tsx
// Render message as text; the framework performs escaping.
<p role="alert">{error.message}</p>

// Unsafe: error content is interpreted as HTML.
errorContainer.innerHTML = error.message;
~~~

### 7.2 JavaScript, URLs, and JSON

- Pass error details into JavaScript via data binding or JSON serialization; never concatenate strings into source code.
- When building URLs for error pages or help links, encode each path segment/query parameter and verify scheme and host.
- API responses must use a standard JSON serializer. Serialization preserves JSON structure, yet does not replace validation or output encoding when clients place that content into HTML.
- Never put messages containing sensitive data in URL query strings, as URLs appear in history, access logs, analytics, and referrers.

### 7.3 User experience and accessibility

- Associate errors with the exact field and show a summary message when multiple errors exist.
- Move focus appropriately to the first invalid field or the error summary region after submission.
- Use screen-reader attributes such as `aria-invalid`, `aria-describedby`, and live-region containers.
- Do not rely on color alone to indicate errors; include icons or text descriptions.
- Preserve valid non-sensitive inputs users already entered when policy permits. Never retain passwords, OTP codes, or secrets after an error.
- Do not wipe the entire form when only one field is invalid.
- When errors stem from stale data versions, guide users to reload or review updated data instead of re-entering everything.
- Do not place sensitive error messages into browser notifications or lock-screen notifications.

## 8. Log errors without introducing new vulnerabilities

Logs help detect failures and investigate incidents, yet they are also an output sink for untrusted data.

- Use structured logging, writing values into distinct fields rather than concatenating into free-form lines.
- Never log passwords, access tokens, API keys, cookies, OTPs, webhook signatures, or full payment details.
- Redact per schema before logging; do not rely solely on regexes over serialized strings.
- Bound field lengths. Strip or encode CR, LF, and control characters to prevent log forging.
- Do not log raw inputs, query strings, or external service responses unnecessarily.
- Use request IDs to correlate public responses with internal logs; request IDs must not contain secrets or sensitive identifiers.
- Restrict log read permissions, enforce appropriate retention, and protect log export pipelines.
- Do not use free-form error text as metric labels. Use error codes and a bounded label set to prevent unbounded cardinality growth.

Structured logging example:

~~~ts
logger.warn("input_validation_failed", {
  requestId,
  route: "POST /profile",
  errorCode: "validation_failed",
  invalidFields: ["email", "quantity"]
});
~~~

This example logs known field names and an error code, without logging user-submitted values. If field names come from a dynamic schema, map them against an allowed field list before logging.

## 9. Cap error counts and prevent system overload

A request may contain thousands of fields or deeply nested structures. Returning every error can spike CPU, memory, response size, and client processing cost.

- Cap request size before parsing.
- Cap nesting depth, element counts, and validation duration.
- Return only the first few errors or a limited count per field, with a summary message if more exist.
- Avoid running expensive database queries for every validation error. Separate shape validation from business checks requiring resource lookups.
- Rate-limit endpoints prone to abuse.
- Avoid echoing entire payloads inside error responses.
- For bulk imports, report row-level results using bounded error codes, pagination, or access-controlled result files; never let one row's error leak another row's data.

When checking whether a value exists in the system, weigh cost and access control. Never turn validation into an API for enumerating accounts, emails, order IDs, or resources.

## 10. Testing error messages

Testing must verify both public responses and logged internal diagnostics.

### 10.1 API contract tests

- Status codes match error types.
- `Content-Type` is accurate and JSON parses cleanly.
- Error fields are stable, carrying machine codes and messages in supported languages.
- Clients can handle error codes without parsing prose.
- Error counts are bounded.
- Responses contain no stack traces, SQL, system paths, internal hostnames, or secrets.
- Error responses contain no raw input outside allowed fields.

### 10.2 Security tests

Test inputs such as:

- Strings containing HTML tags, event handlers, or XSS payloads.
- Strings with quotes, brackets, separators, and unusual Unicode characters.
- Very long or multi-line strings.
- Unexpected field names, deeply nested fields, and keys outside the schema.
- Tokens, mock passwords, or sensitive data placed into malformed fields.
- Requests probing nonexistent accounts, existing accounts, and cross-tenant accounts.

Verify that responses do not reflect dangerous payloads, the UI renders them as text, logs contain no secrets, and sensitive branches do not disclose information beyond policy.

### 10.3 Operational and UX tests

- Messages are properly localized and free of internal codes or confusing phrasing.
- Errors attach to the correct fields and are accessible via keyboard/screen readers.
- Users know what next step to take.
- Request IDs appear in both responses and logs in the exact same format.
- Unexpected server errors trigger appropriate alerts or telemetry rather than being misclassified as validation errors.
- Retries or form resubmissions do not cause duplicate side effects.

## 11. Pre-release checklist

- [ ] Validation, business, authentication, authorization, and system errors are classified separately.
- [ ] Messages state clearly what users must fix at a publicly safe level of detail.
- [ ] Machine error codes are stable and separated from localized text.
- [ ] Field names in responses are mapped from the public schema.
- [ ] Raw inputs, tokens, passwords, and sensitive data are never reflected.
- [ ] Login and account recovery do not disclose account existence.
- [ ] Authorization errors do not disclose resources or tenants outside the caller's scope.
- [ ] HTTP status codes and `Content-Type` match the API contract.
- [ ] Unexpected exceptions return generic messages; diagnostics reside solely in controlled logs.
- [ ] JSON responses use standard serialization; UI renders error messages as text.
- [ ] Logs are structured, redact secrets, cap lengths, and handle control characters.
- [ ] Error counts, request sizes, and validation costs are bounded.
- [ ] Tests cover XSS, log forging, account enumeration, oversized inputs, and cross-tenant access.
- [ ] Messages are clear, accessible, and provide guidance on next steps.

## Conclusion

Safe error messages must be specific enough for users to fix issues and constrained enough not to disclose internal data or structure. Classify errors first, map them to stable public codes and messages, use only known fields, avoid reflecting raw inputs, and handle unexpected exceptions with generic responses. The UI must render messages appropriately for the context; logs must be structured, redacted, and access-controlled. When public and internal information flows are designed separately, applications remain both usable and secure at their boundaries.
