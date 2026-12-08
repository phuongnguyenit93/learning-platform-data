# Error message

An error message describes an operation that could not be completed. In web applications, error messages appear in multiple places: browser UI, API responses, server-side logs, and incident tracking systems. The same error may require different phrasing for users, developers, and operations teams.

A good message helps users understand what happened and what step to take next. It also helps engineering teams locate the right issue. However, messages sent to the browser are public data to anyone who can access the page. Putting stack traces, queries, internal paths, tokens, or infrastructure details into a message can unintentionally expose information that aids attackers.

In web application security, error message design must balance three requirements: clarity, stability for programmatic handling, and not leaking internal information. This lesson covers classifying errors, formatting responses, displaying messages safely in the browser, and storing diagnostic information in the right place.

## Objectives

After this lesson, you can:

- Distinguish user-facing messages, application error codes, and diagnostic details for engineering teams.
- Choose appropriate HTTP statuses and design a stable API error structure.
- Handle HTTP errors, network errors, timeouts, and request cancellations in JavaScript.
- Display messages safely, avoiding XSS and avoiding sensitive information disclosure.
- Design authentication, authorization, and validation errors to minimize information leakage.
- Link displayed messages to server-side logs using correlation IDs.

## Error messages in the processing flow

An error often passes through multiple layers. For example, a user submits a form, the browser calls an API, the server validates data, accesses the database, and returns a result. If a step fails, the application must decide what information is sent to the user and what information is stored only internally.

```mermaid
flowchart TD
    A[User action] --> B[Browser sends request]
    B --> C[Server processes]
    C --> D{Result}
    D -->|Success| E[Return data]
    D -->|Expected error| F[Classify and generate error code]
    D -->|Unexpected error| G[Hide internal details and generate incident ID]
    F --> H[Safe response]
    G --> I[Controlled diagnostic log]
    I --> H
    H --> J[Browser maps to appropriate message]
    J --> K[Display using safe DOM API]
```

In this flow, three types of information must be kept separate:

| Information type | Audience | Example | Requirement |
|---|---|---|---|
| User message | Person using the application | "Your session has expired. Please sign in again." | Clear, actionable, contains no secrets |
| Machine-readable error code | Frontend or API integration client | `SESSION_EXPIRED` | Stable, documented, independent of translated wording |
| Diagnostic details | Internal logs or monitoring systems | Exception type, stack trace, involved service | Access-controlled, sensitive data scrubbed, and subject to retention limits |

Do not use a single string for all three purposes. Wording may change by language and product experience; error codes should remain stable so the frontend can handle them. Internal details need to be sufficient for investigation but should not appear in public responses.

## Classifying errors before generating messages

Classifying errors helps select the right handling approach. Some errors are normal outcomes of business rules, some come from network or dependency states, and some are unexpected errors requiring investigation.

### Input and business rule errors

Validation errors occur when data does not meet published formats or rules, such as a malformed email or an empty required field. Messages should clearly indicate which field needs correction and how to fix it. Do not reflect untrusted input verbatim into HTML or logs.

Business errors can occur when the current state does not allow the operation, for example a record was already updated by another session. Explain the state and next action, such as reloading data or choosing another option.

### Authentication and authorization errors

Authentication errors indicate the application cannot verify the current identity or session. Authorization errors indicate the current identity is not allowed to perform the operation. Messages must follow the system's security policy, especially when distinguishing the two cases could reveal the existence of an account or resource.

For example, a login screen can use a generic message "Invalid login credentials" for both a nonexistent account and a wrong password. This reduces account enumeration risk. For private resources, some systems also return the same response for nonexistent and unauthorized access to avoid confirming that a resource exists. This decision must be consistent with the permission model and product requirements.

### Network and service errors

Network errors can be caused by lost connectivity, DNS, TLS, proxies, CORS, or an unresponsive server. Browsers sometimes provide only a generic error to JavaScript, while the specific cause appears in Network or Console.

Service errors can be timeouts, rate limits, temporarily unavailable dependencies, or gateway errors. User-facing messages should indicate whether to retry or contact support. Do not state that an operation completely failed if the actual outcome is undetermined—for example, an order creation request disconnected after the server already processed it.

### Unexpected errors

Unexpected errors include unhandled exceptions, programming bugs, configuration errors, or infrastructure failures. Public responses should contain a generic message and an incident ID for lookup. Stack traces, queries, file paths, hostnames, and request data must stay in protected internal diagnostic channels.

## Choosing appropriate HTTP statuses

HTTP statuses describe results at the protocol level. Frontends and other clients can rely on statuses to choose behavior, so do not return `200 OK` for every case and bury errors in the response body.

| Status | Common meaning | Example message or behavior |
|---|---|---|
| `400 Bad Request` | Malformed syntax or fundamentally invalid request | Invalid request format |
| `401 Unauthorized` | Missing or invalid authentication credentials | Prompt to sign in again |
| `403 Forbidden` | Server understands request but refuses permission | You do not have permission to perform this action |
| `404 Not Found` | Resource not found or system intentionally hides resource existence | Requested content not found |
| `409 Conflict` | Current state conflicts with the operation | Data has changed; reload before saving |
| `422 Unprocessable Content` | Content is parseable but violates processing rules | One or more fields need review |
| `429 Too Many Requests` | Client sent too many requests within the allowed window | You are acting too quickly; try again later |
| `500 Internal Server Error` | Unexpected error during server-side processing | Unable to complete request at this time |
| `502 Bad Gateway` | Gateway received invalid response from upstream service | Service is temporarily experiencing issues |
| `503 Service Unavailable` | Service cannot currently handle the request | Service is busy; try again later |
| `504 Gateway Timeout` | Gateway did not receive a timely response | Request took too long |

The specific status depends on the API contract and business context. For instance, validation errors may use `400` or `422` per API convention; what matters is consistent usage and accurately describing the outcome. For `429` or `503`, a `Retry-After` header can be provided if the server knows an appropriate retry time.

Do not automatically retry every error. Retrying a read operation is generally safer than retrying payment or order creation. For operations with side effects, design idempotency keys or result lookup mechanisms to avoid duplicate execution when the client does not know if the previous request succeeded.

## Designing API error structure

Error responses should have a stable structure so clients can handle them without parsing prose. A standard option is **Problem Details for HTTP APIs**, defined in RFC 9457. The common media type is `application/problem+json`.

Example validation response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields need attention.",
  "instance": "urn:request:8f1c2a",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT"
    }
  ]
}
```

Standard fields have specific meanings:

- `type`: URI identifying the problem type. Clients can use this value to recognize the error kind.
- `title`: short, stable title for the problem type.
- `status`: corresponding HTTP status. The actual HTTP response status remains authoritative at the protocol layer.
- `detail`: human-readable description of the specific occurrence. Include only content approved for public exposure.
- `instance`: identifier for a specific error occurrence, if needed.

`code` and `errors` in the example are API-defined extension members. `code` should come from a published list, such as `VALIDATION_FAILED`, `SESSION_EXPIRED`, or `RATE_LIMITED`. `field` must be a field name belonging to the API schema. Do not include raw input values in error responses unless necessary.

A `500` error response can be shorter:

```json
{
  "type": "https://api.example.com/problems/internal",
  "title": "Internal server error",
  "status": 500,
  "detail": "The request could not be completed.",
  "instance": "urn:request:8f1c2a",
  "code": "INTERNAL_ERROR",
  "requestId": "8f1c2a"
}
```

This response contains no exception names, stack traces, SQL queries, file paths, or request data. `requestId` is a lookup code for support teams to find the corresponding internal record. This code is not an authentication token and must not be used to grant log access.

### Rules for error contracts

- Keep error codes stable across wording changes or translations.
- Clearly define statuses, error codes, extension fields, and retry behavior.
- Return only allowlisted fields; avoid serializing exception objects directly.
- Do not place secrets in URLs, `detail`, `instance`, or headers.
- Use `Cache-Control: no-store` for responses that may contain session-specific info or sensitive data.
- Ensure errors from different services are mapped to the application's unified public contract.

## Displaying errors safely in the browser

Frontends typically receive errors from APIs and display them on the page. Response content must be treated as untrusted data, even when coming from a server in the same system. An endpoint might reflect user-submitted data, a proxy might return an error page, or a dependent service might return non-conforming content.

### Do not insert messages as HTML

Do not put error messages directly into `innerHTML`:

```js
// Unsafe: message may contain HTML or scripts from an untrusted source.
errorBox.innerHTML = message;
```

Display text using `textContent`:

```js
errorBox.textContent = "Unable to save changes. Please review and try again.";
```

When using a UI framework, prefer default auto-escaped text binding mechanisms. Avoid raw HTML insertion APIs like `dangerouslySetInnerHTML` for error content. If the product genuinely requires rich text, use an allowlist sanitization pipeline appropriate for the HTML context; simple custom string escaping is insufficient for all contexts.

### Mapping error codes to UI messages

The frontend can use known error codes to select controlled, localized messages. This avoids directly displaying untrusted `detail` strings:

```js
const publicMessages = {
  VALIDATION_FAILED: "Please check the highlighted fields.",
  SESSION_EXPIRED: "Your session has expired. Please sign in again.",
  RATE_LIMITED: "You are making requests too quickly. Please try again later.",
  INTERNAL_ERROR: "Unable to complete the request right now. Please try again later."
};

function messageForProblem(problem, status) {
  const code = typeof problem?.code === "string" ? problem.code : "";

  if (Object.hasOwn(publicMessages, code)) {
    return publicMessages[code];
  }

  if (status === 401) {
    return "Your session is no longer valid. Please sign in again.";
  }

  if (status === 403) {
    return "You do not have permission to perform this action.";
  }

  if (status >= 500) {
    return "The service is experiencing issues. Please try again later.";
  }

  return "The request could not be completed. Please check your information and try again.";
}
```

Only codes in the allowlist are mapped directly. Do not treat `problem.detail`, `problem.title`, or arbitrary error strings as HTML. In environments supporting multiple API versions, handle unknown codes with a fallback message.

### Handling HTTP errors, network errors, and aborts

`fetch()` generally only rejects on network-layer errors or aborted requests. Responses with status `400`, `404`, or `500` still resolve to a `Response` object; the application must check `response.ok` or `response.status`.

```js
async function readProblem(response) {
  const contentType = response.headers.get("content-type") ?? "";

  if (!contentType.includes("application/problem+json")) {
    return null;
  }

  try {
    const body = await response.json();
    return body && typeof body === "object" && !Array.isArray(body)
      ? body
      : null;
  } catch {
    return null;
  }
}

async function saveSettings(settings) {
  const errorBox = document.querySelector("[role='alert']");

  try {
    const response = await fetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(settings)
    });

    if (!response.ok) {
      const problem = await readProblem(response);
      errorBox.textContent = messageForProblem(problem, response.status);
      return;
    }

    errorBox.textContent = "";
    // Update UI after saving successfully.
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      // Request was intentionally aborted; do not display as a server outage.
      return;
    }

    // Do not log full requests, tokens, or form data to Console.
    console.warn("[settings] No response received from server");
    errorBox.textContent = "Unable to connect to the service. Please check your network and try again.";
  }
}
```

This example assumes the page has an alert element with `role="alert"`. In real applications, verify the element exists, manage loading state, and ensure messages are announced to assistive technologies. Do not use a single broad `catch` to turn every error into a network error: programming bugs, parsing errors, or configuration errors may need separate handling and reporting.

CORS errors often prevent JavaScript from reading the response and yield only a generic error. Inspect CORS configuration and the request in DevTools Network; you cannot infer the server-side status or error body solely from a generic `fetch()` message.

### Accessible and helpful messages

Messages should appear near the relevant UI area, be readable by screen readers, and not rely solely on color. For form errors, associate errors with the corresponding field via `aria-describedby`, mark invalid state with `aria-invalid` where appropriate, and move focus to an error summary region if submission fails.

A good message typically answers three questions: which action did not complete, what the user can do next, and whether assistance is needed. Avoid showing exception codes or asking users to interpret stack traces.

## Preventing information leakage through error messages

Error messages can become a channel for probing system structure. Attackers can send varied requests and compare content, statuses, response times, or body sizes to infer internal state.

### Do not disclose implementation details

Do not send the following to clients unless there is an explicit public need:

- Stack traces, exception class names, file paths, or source line numbers.
- SQL queries, table names, column names, search queries, or database driver details.
- Internal hostnames, private IP addresses, ports, service names, framework versions, and deployment configuration.
- Tokens, cookies, authentication headers, API keys, secrets, or session contents.
- Full request bodies, response bodies from dependent services, or personal data.

A message like "Unable to complete request" is suitable for users; internal logs can record the exception type and stack trace for investigation. These two outputs serve different purposes.

### Limiting account and resource enumeration

If a login endpoint returns "email not found" for nonexistent accounts but "wrong password" for existing ones, attackers can harvest account lists. Use generic messages and rate limiting for cases that must remain confidential.

For private resources, a `404` response can be used to conceal resource existence when required by policy. When doing so, keep behavior reasonably consistent across status, body, and processing time; changing wording while still leaking obvious differences through other channels does not solve the issue.

Generic messages do not replace security controls. The server must still authenticate, enforce per-resource authorization, and apply appropriate rate limits.

### Preventing XSS from error content

A message might contain user-controlled data, such as a filename, field name, or search term. If that content is concatenated into HTML, URLs, or attributes without context-appropriate handling, displaying the error can become XSS.

For example, if the server reflects a filename in `detail`, never insert that string into `innerHTML`. Use `textContent` or framework context-aware escaping. For support links, construct URLs only from controlled routes; never use arbitrary URL strings from an error message as `href`.

## Logging errors server-side

Public messages must be minimal and safe. Engineering teams still need sufficient data to investigate. Log details server-side using a structured logger, access controls, and retention policies.

A diagnostic record may include:

- Server-generated request ID or incident ID.
- Timestamp, environment, normalized route, or operation.
- HTTP status, internal error code, and exception type.
- Stack trace in a protected logging system, if needed.
- Correlation ID linking traces or requests in dependent services.

Log only strictly necessary fields. Avoid storing access tokens, cookies, passwords, full bodies, payment details, or personal data. If a user identifier is needed for investigation, use an approved internal identifier and restrict access.

Conceptual error handling logic example:

```js
function handleUnexpectedError(error, request, response, logger) {
  const requestId = crypto.randomUUID();

  // classifyError and logged fields must follow the internal log schema.
  logger.error({
    requestId,
    route: request.routeName,
    errorType: classifyError(error)
  }, "Unhandled request error");

  response
    .status(500)
    .type("application/problem+json")
    .set("Cache-Control", "no-store")
    .send({
      type: "https://api.example.com/problems/internal",
      title: "Internal server error",
      status: 500,
      detail: "The request could not be completed.",
      code: "INTERNAL_ERROR",
      requestId
    });
}
```

This illustrates an Express-style handler; `classifyError`, `logger`, and `request.routeName` must be implemented according to the application's framework. In real implementations, middleware must check that headers have not already been sent, distinguish known errors from unexpected errors, and avoid letting errors thrown inside the error handler itself leak information. Stack traces can be sent to an internal observability system via a scrubbing pipeline rather than serializing the `error` object directly into the response.

### Correlation IDs and user support

Request IDs link public messages to internal logs. Users can provide this code when contacting support; authorized staff use it to look up the incident.

The server should generate a random ID of sufficient length and attach it to both the response and logs. If accepting a correlation ID from a client or proxy, validate its format, enforce length limits, and explicitly decide whether to trust it or generate a new internal ID. Do not use correlation IDs as secrets or authentication mechanisms.

When multiple services participate in a request, distributed tracing context can be propagated according to observability standards. Filter accepted headers and prevent arbitrary client input from altering routing, access control, or identity fields in logs.

## Error handling at security boundaries

Error messages must remain consistent with the application's security controls:

- **Authentication:** login messages should not aid account enumeration; expired sessions should guide re-authentication.
- **Authorization:** every request must be authorized on the server. Denial messages must not leak data about resources the user is not permitted to view.
- **CORS:** browser CORS errors do not prove the API rejected the request. Check origin configuration, preflight, and response headers in Network.
- **CSRF:** if a CSRF token is invalid, return an appropriate error without reflecting the token or cookie value in the body.
- **CSP and Trusted Types:** violations can be captured via browser reporting mechanisms; report payloads must be treated as untrusted input and sanitized before storage or display.
- **Rate limiting:** return `429` when appropriate, provide retry guidance, and avoid exposing internal thresholds if doing so aids abuse.

Do not rely on frontend error messages to enforce these rules. The frontend only helps users understand results; security decisions must be enforced server-side and at corresponding control layers.

## Testing error message quality

Testing should verify both public content and internal data. The following scenarios can serve as an API and UI checklist:

| Scenario | What to verify |
|---|---|
| Send malformed data | Status and error code match contract; message clearly explains how to fix |
| Send unauthenticated request | Auth response matches policy; does not leak account info |
| Access unauthorized resource | Server denies access; response contains no resource data |
| Trigger server-side exception in test environment | Client receives generic error and request ID; stack trace appears only in protected logs |
| Send string like `<img src=x onerror=alert(1)>` to reflectable field | UI renders string as plain text; no element created or script executed |
| API returns non-JSON or malformed JSON body | Frontend displays fallback message without crashing |
| Request times out or is aborted | UI distinguishes lost connection from intentional cancellation |
| Response has status `429` or `503` | Retry behavior follows policy and `Retry-After` if present |
| Logs receive data containing CR/LF or very long strings | Logger normalizes, truncates, and preserves record structure |

Additionally, verify that error codes do not change arbitrarily across versions, translations do not alter handling logic, and messages are not cached unexpectedly. Tests must use synthetic data, never real tokens or profiles.

## Practice

Design an error contract for an account email update API. The API can return three scenarios:

1. Malformed email address.
2. Expired login session.
3. Unexpected error while saving data.

For each scenario, define the HTTP status, stable error code, user-facing message, and which fields are permitted in logs. Then implement a frontend function mapping known error codes to user-friendly wording and displaying it with `textContent`.

Use the following test string as input to verify XSS resistance:

```text
<img src=x onerror=alert(1)>
```

The string must appear as plain text. No `img` tag may be created and no JavaScript may execute. Next, simulate a `500` response containing a mock `stack` field and confirm the UI does not display that field. Server-side, store only scrubbed diagnostic info in test logs.

## Key takeaways

- Separate user messages, machine-readable error codes, and internal diagnostic details.
- Use semantically accurate HTTP statuses and a stable API error schema.
- Do not return stack traces, SQL queries, internal paths, tokens, or personal data to clients.
- `fetch()` does not reject solely because a response has status `4xx` or `5xx`; check `response.ok`.
- Treat error content from APIs as untrusted data; render using `textContent` or safe text binding.
- Use generic messages when account or resource enumeration must be mitigated.
- Log necessary details server-side with proper access controls, scrubbing, and retention.
- Use request IDs to aid investigation; they do not replace authentication or authorization.
