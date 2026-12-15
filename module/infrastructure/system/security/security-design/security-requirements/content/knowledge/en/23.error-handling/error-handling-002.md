# No stack trace disclosure

## 1. Objective of the requirement

A failed request should not become a way to download implementation details of the system. When a client sends invalid data, a dependency goes down, or the program hits an unexpected bug, responses must still follow a pre-designed public contract.

In the Error handling chapter, the requirement **no stack trace disclosure** means internal diagnostic information does not cross the boundary to unauthorized people or components. Scope is not limited to JSON responses: HTML error pages, headers, event streams, UI notifications, and support tools can leak the same data.

In a security requirements specification module, saying "hide errors in production" is insufficient. You must specify:

- Which information is permitted in each output.
- Which layer is responsible when errors occur before or after the controller.
- How to support investigations without exposing internal details to clients.
- How to verify across happy paths, error paths, and actual deployment configurations.
- Who owns the requirements, evidence, and residual risk.

After this lesson, learners can turn error-disclosure risks into measurable requirements, tie requirements to error-handling design, and write corresponding acceptance criteria.

## 2. What does a stack trace disclose?

A stack trace describes the call chain at the moment an exception is created or captured. In Java, diagnostic output typically includes the exception name, message, stack frames, and potentially a cause chain or suppressed exceptions.

Illustrative example using synthetic data:

```text
com.example.persistence.QueryExecutionException:
  failed query against table internal_customer_record
    at com.example.customer.CustomerRepository.load(CustomerRepository.java:184)
    at com.example.customer.CustomerService.find(CustomerService.java:73)
Caused by: java.lang.IllegalStateException: configuration rejected
```

If this content appears in a public response, it can disclose:

| Information category | Example | Value to abuse |
|---|---|---|
| Program structure | Package, class, method, module names | Infer components and request execution paths |
| Implementation details | File names, line numbers, internal paths | Correlate errors with versions or deployment layout |
| Infrastructure | Hostname, port, database or service name | Map components behind the API |
| Data and queries | Table names, query statements, parameters | Understand data model or obtain unauthorized data |
| Secrets embedded in messages | Tokens, connection strings, credentials | Can create direct risk beyond technology fingerprinting |

Not every stack trace contains all of the above categories. Impact depends on the specific content, access permissions, and ability to combine with other information.

Conversely, **absence of stack trace frames does not imply absence of disclosure**. The following responses are still non-compliant if unapproved in the public contract:

```json
{"error":"Connection refused at db-internal.example:5432"}
```

```json
{"error":"Failed SQL: select * from internal_customer_record"}
```

A single line from `exception.getMessage()` or `exception.toString()` may already contain protected data. Therefore, requirements must control both traces and related diagnostic data, rather than merely stripping lines starting with `at`.

## 3. Risks and trust boundaries

### 3.1. Threat scenarios must be stated as cause-and-effect

A scenario can be written as:

> When a request triggers a query error, the default error handler places the exception message and stack trace in the response. An unprivileged API caller can repeat the request to harvest table, class, and internal host names, aiding reconnaissance or exploitation of other weaknesses.

Another scenario requires no deliberate error inducement by the caller:

> When the UI renders the raw error response, personal data in the exception message appears on a shared screen or is forwarded in a support screenshot.

These two scenarios drive distinct but related requirements: controlling responses on the server and controlling how the client presents or forwards errors.

### 3.2. "Internal" boundaries must be concretely defined

| Output | Recipient | Policy to enforce |
|---|---|---|
| User-facing API or error page | Callers under product contract | Receive only approved public information |
| Service-to-service API | Services with specific roles and purposes | Maintain dedicated error contract; do not receive full traces by default |
| Operational logs | Authorized operations roles | Receive only necessary fields per data-minimization rules |
| Deep diagnostic store | Authorized investigation group | Stricter access controls, retention limits, and usage procedures |
| Support tickets or exports | Staff and recipients per workflow | Minimize data before sharing; do not attach raw traces automatically |

A service inside a private network may still be used indirectly by multiple teams or tenants. Network location does not automatically establish permission to view internal exceptions.

A request tracking ID is likewise not authorization proof. Knowing a request ID does not allow a caller to open logs, download traces, or view another user's errors.

## 4. Designing the public error contract

### 4.1. Responses must be helpful and stay within allowed data

Example of an unexpected error for an HTTP API:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{
  "code": "INTERNAL_ERROR",
  "message": "Unable to process the request right now.",
  "requestId": "8fcfe14d-69dd-4db4-97f0-50ac5c148186"
}
```

The fields have distinct responsibilities:

- `code`: stable code for programmatic client handling per contract, not an exception class name.
- `message`: approved public wording; localizable while preserving meaning.
- `requestId`: random identifier containing no personal data or secrets, used to correlate with internal events.

Not every error needs to be turned into "an error occurred." Input errors can identify the violated public rule:

```json
{
  "code": "INVALID_REQUEST",
  "message": "End date must be after start date.",
  "requestId": "c2cf4aa9-f219-48bc-91bc-5a56db52d0e8"
}
```

The condition is that this message is constructed from an approved public business rule, not copied verbatim from a library or database message. For multi-field errors, an allowlisted set of field codes and rule codes can be included without reflecting sensitive user-submitted values.

### 4.2. Fields that must not appear automatically

Public contracts exclude the following fields when used solely for internal diagnostics:

```text
exception
exceptionClass
stackTrace
cause
suppressed
sql
internalHost
debugDump
```

Checking field names alone is insufficient. Traces can be stuffed into `message`, headers, or a JSON string inside `details`. Proper control must begin at the data source and response types.

### 4.3. Preserving protocol and business semantics

Hiding information does not mean turning every error into HTTP 200 or HTTP 500. For status-based HTTP APIs, invalid requests, unauthorized actions, state conflicts, and server errors must remain distinct per contract.

Do not expose account or resource existence merely to make messages more specific. Messages and statuses in sensitive flows must follow that flow's anti-enumeration policy.

Do not instruct users to retry every failed request by default. A write operation may have completed at a dependency before the response failed. Retry, idempotency, and reconciliation rules must be specified separately; error messages must not claim an operation "did not happen" when the system does not know that.

## 5. Turning objectives into verifiable requirements

Each requirement needs scope, behavior, failure cases, and evidence. "Never leak errors" is too broad without specifying the channels and components under control.

An illustrative requirement set:

| ID | Requirement | Acceptance evidence |
|---|---|---|
| ERR-01 | All error responses for listed public endpoints must use the approved error schema, barring documented protocol exceptions | Endpoint matrix, schema, and test results |
| ERR-02 | Responses contain no stack frames, internal exception messages, causes, or suppressed exceptions from test-triggered errors | Comparison of decoded responses against internal markers and fixtures |
| ERR-03 | Business errors map through an approved catalog of public codes and messages; unmapped errors use a fixed unexpected-error message | Mapping table and test with an unknown exception |
| ERR-04 | Headers, HTML error pages, and client-sent data contain no prohibited diagnostic content | Inspection of full responses and error UI |
| ERR-05 | Each error in correlation scope carries a request ID generated by a trusted component; responses and internal events share the ID when logging succeeds | Evidence linking responses to test records |
| ERR-06 | Parameters, headers, or ordinary user roles cannot enable public traces in deployed environments | Probing debug mechanisms identified in the inventory |
| ERR-07 | Pre-controller, serializer, and default error-page failures are handled by their responsible layers | Fault testing at each layer, not just business errors |
| ERR-08 | When logging fails, handlers preserve the safe error contract and never fall back to public traces | Fault injection on logging and response inspection |
| ERR-09 | Diagnostic data is minimized before reaching sinks unauthorized for raw data | Field inspection, redaction checks, and access controls |
| ERR-10 | Effective deployment configuration is verified to disallow development error display on public routes | Effective config and verification evidence on deployed artifact |
| ERR-11 | Error paths after response streaming has begun do not append traces or dumps to the stream | Mid-stream fault testing and inspection of actual received bytes |
| ERR-12 | Clients do not display or forward raw traces received from out-of-contract upstreams | UI, telemetry, and support workflow testing |

These requirements are project specification templates. They do not prove a specific product complies or that a test suite covers the entire error space.

### 5.1. Deeper specification for ERR-02

```text
Scope:
  Error responses on public routes of the candidate deployment under acceptance.

Behavior:
  Do not place Throwable or internal diagnostic structures in public DTOs.
  Public messages are constructed solely from the approved message catalog.

Channels to inspect:
  Body, headers, fallback HTML pages, and already-sent stream bytes.

Pass criteria for the test suite:
  No internal diagnostic markers in the above channels.
  Schema and status match the contract for each case.
  No traces from cause or suppressed exceptions injected indirectly.

Evidence limitations:
  Conclusions apply only to the tested routes, configurations, and branches.
```

Writing only "the word Exception does not appear" can miss reformatted traces while falsely flagging valid data containing that word. Oracles must rely on contracts and fixtures, optionally supplemented by heuristics to detect anomalies.

## 6. Multi-layer error-handling architecture

An HTTP flow typically has multiple error origins:

```text
Client
  -> CDN / reverse proxy / gateway
  -> HTTP server and filters
  -> authentication, authorization, rate limiting
  -> request decoding and validation
  -> controller and service
  -> database or dependency
  -> serializer and response writer
  -> Client
```

A controller exception handler controls only part of the flow. It may not receive errors where the gateway rejects a request, parser errors occurring before dispatch, response-write errors, or background task errors.

Therefore, owners must be assigned per layer:

| Layer | Illustrative error type | Responsibility |
|---|---|---|
| Edge or gateway | Upstream timeout, oversized request, upstream unavailable | Serve safe edge error page or body |
| Filters and security | Unauthenticated, access denied, rate limit exceeded | Uphold respective contracts without attaching middleware exceptions |
| Parser and validation | Malformed JSON, wrong data type | Return safe input error without echoing payload or internal parser info |
| Application | Domain errors, dependency errors, unexpected errors | Map errors via central policy |
| Serializer | Cannot convert object to response | Use minimal fallback if response is uncommitted |
| Started stream | Mid-stream failure | Follow stream termination contract; do not append stack traces to data |
| Job or consumer | Out-of-request-lifecycle error | Record state and internal event; public error payloads remain safe |

Fallbacks must be simple with minimal dependency on failing components. An error page that queries the database will fail precisely when the database is down.

A complete JSON response cannot be guaranteed if the connection is closed or the process has crashed. The appropriate requirement in that case is to send no further diagnostic data, close or terminate per protocol, and let outer layers apply safe error behavior within their capabilities.

## 7. Java error-mapping example

### 7.1. Dangerous pattern

```java
// Do not use as a public response.
return Map.of(
    "message", exception.getMessage(),
    "exception", exception.toString(),
    "trace", exception.getStackTrace()
);
```

Problematic variants:

- Passing the raw exception inside an object for the JSON serializer to inspect.
- Returning only the root cause message assuming the trace was removed.
- Concatenating `exception` into a message string, implicitly calling `toString()`.
- Truncating the trace to the first few lines; the top lines may contain the most sensitive data.
- Encoding or compressing the trace before returning it to the client; the client still receives the data.

### 7.2. Public DTO containing only permitted data

The following example uses Java 17+ syntax. It shows source-level mapping policy, not a complete HTTP server.

```java
import java.util.UUID;

public final class PublicErrorPolicy {
    private PublicErrorPolicy() {}

    public record ErrorBody(
        String code,
        String message,
        String requestId
    ) {}

    public record ErrorReply(int status, ErrorBody body) {}

    // Domain error type with application-defined semantics.
    // Internal message must never become the public message.
    public static final class InputRejected extends RuntimeException {
        public InputRejected(String internalMessage) {
            super(internalMessage);
        }
    }

    public static final class StateConflict extends RuntimeException {
        public StateConflict(String internalMessage) {
            super(internalMessage);
        }
    }

    public static ErrorReply map(Exception failure, UUID requestId) {
        if (failure instanceof InputRejected) {
            return reply(
                400, "INVALID_REQUEST",
                "Invalid request data.", requestId
            );
        }
        if (failure instanceof StateConflict) {
            return reply(
                409, "STATE_CONFLICT",
                "Cannot perform operation in current state.",
                requestId
            );
        }
        return reply(
            500, "INTERNAL_ERROR",
            "Unable to process the request right now.", requestId
        );
    }

    private static ErrorReply reply(
        int status, String code, String message, UUID requestId
    ) {
        return new ErrorReply(
            status,
            new ErrorBody(code, message, requestId.toString())
        );
    }
}
```

Security decisions embedded in this pattern:

- The DTO contains no `Throwable`, cause, or trace fields.
- Messages are selected from public literals, never read from exception messages.
- Two domain error types are clearly separated from unknown errors.
- `requestId` is a UUID provided by a trusted layer, not a raw header string.
- Status and error code are separate fields, helping the HTTP adapter uphold the contract.

The application should generate the ID at the start of the request lifecycle, before operations that can fail, and propagate the same ID to policy and logging. If client correlation IDs must be stored, treat them as untrusted data: enforce limits and use a separate field; never let them replace the internal ID or inject fake log lines.

The HTTP adapter must set the actual status from `ErrorReply.status()`, serialize `body` as JSON, and apply policy headers. Returning the raw `ErrorReply` object with HTTP 200 violates the contract.

Do not assume every `IllegalArgumentException` is a caller input error. It can arise from an internal bug. Map only error types for which the application has defined clear public semantics; unknown errors take the safe path.

### 7.3. Unaddressed parts of the mapping sample

The policy above does not handle parser, gateway, serializer, logging, or already-committed response errors. It also does not verify domain input, authorization, or idempotency.

Do not catch all `Throwable` and assume the process can continue normally. Severe JVM errors can render response generation or logging unreliable. Proper operational design and outer layers are needed; error paths must never release public traces as a fallback.

## 8. Preserving diagnostics without creating new leak channels

### 8.1. Separating public contracts from investigation data

A minimal operational event may contain:

```json
{
  "event": "request_failed",
  "requestId": "8fcfe14d-69dd-4db4-97f0-50ac5c148186",
  "routeId": "customer.read",
  "publicCode": "INTERNAL_ERROR",
  "failureCategory": "DEPENDENCY_FAILURE",
  "deploymentRevision": "candidate-build-12"
}
```

The values above are synthetic examples. `routeId` is a stable route name, not a raw URL containing query strings or personal identifiers. `failureCategory` is mapped from an internal list, never concatenated from arbitrary input.

When investigations require stack traces, collection must follow a dedicated diagnostic channel policy. Do not infer from "clients do not see traces" that full exceptions can be pushed to every logging sink.

Traces often carry the exception message, causes, and suppressed exceptions. Any part may contain tokens, user data, or connection details. Examine the entire exception tree when deciding what data may be stored.

### 8.2. Requirements for diagnostic channels

- Collect only data with a clear investigative purpose and within granted permissions.
- Minimize or strip sensitive content before sending to sinks unauthorized for raw data.
- Do not log authorization headers, cookies, passwords, or full bodies by default.
- Limit size, cause depth, frame count, and rate to reduce storage pressure; size limits do not replace redaction.
- Define retention periods, search permissions, export permissions, and authorized recipients.
- Govern error-reporting SDKs, tracing agents, and third-party collectors as actual data recipients.
- Use synthetic data to verify sensitive data flows and removal rules.

A call like `logger.error("failed", exception)` may render both the exception message and trace automatically. Verify active formatters, appenders, and agents; filtering regular messages does not prove exceptions are handled.

For secrets with unpredictable structure, regexes alone are generally insufficient as a security boundary. Prefer excluding unnecessary data from exceptions at the source, logging allowlisted fields, and using explicitly designed diagnostic handlers.

### 8.3. When logging fails

Logging can time out, run out of space, be misconfigured, or fail serialization. Such errors must not cause handlers to return a new exception to clients or fall back to `printStackTrace()` in responses.

The design must define a bounded fallback path, payload-free alert signals, and prevention of loops where "logger failures are logged to the failing logger."

If the internal event was not persisted, do not promise that every request ID will find a trace. Track write failures via minimal telemetry while preserving a safe response contract.

## 9. Environment configuration and debug mechanisms

### 9.1. Verifying effective configuration

A config file saying "disable traces" is insufficient if environment variables, another profile, or framework defaults override it at deployment.

Check configuration groups relevant to the actual technology stack:

| Group | What to verify |
|---|---|
| Error renderer | Does not add traces, exception messages, or dumps to bodies |
| Default error pages | Does not show development pages for unmapped error routes |
| Debug and development mode | Not publicly enabled in deployed environments |
| Content negotiation | JSON, HTML, and all supported formats enforce the policy |
| Gateway or web server | Fallback error pages contain no upstream dumps or config paths |
| Debug endpoints | Ordinary users cannot view traces or internal configurations |
| SDKs and client telemetry | Do not automatically send raw responses to unauthorized recipients |

Exact property names and values depend on framework and version. Verify against the project's stack before turning them into config requirements; do not copy property names from another technology's example and assume protection.

### 9.2. Do not enable debug via untrusted request data

Mechanisms like `debug=true` query parameters, custom headers, or development cookies can create channels exposing error details if wired directly into error renderers.

In environments with real users, a product-admin role does not automatically equate to permission to view backend stack traces. If the organization needs remote diagnostic tools, that must be a separate internal feature with authentication, authorization, and audit; not an option turning public APIs into debug pages.

### 9.3. Non-production environments also have boundaries

Broadly accessible staging environments or those with copied production data still require appropriate error controls. Environment names do not determine data sensitivity or accessibility.

On isolated developer machines, traces can help engineers. Ensure those convenience configs never leak into artifacts or subsequent deployment configs.

## 10. Easily overlooked error paths

### 10.1. Inputs that never reach the controller

Malformed JSON, unsupported content types, oversized bodies, mistyped path parameters, or corrupted multipart payloads may be handled before the controller. Each case must be tested at the layer that actually handles the failure.

Validation messages must also be controlled. A message displaying the full rejected value can leak passwords or private content even without a trace.

### 10.2. Errors wrapped from upstreams

Do not return raw error bodies from database gateways, payment providers, or HTTP clients to end users. Upstreams may use different diagnostic contracts and include details downstream must not expose.

Map errors at the application's ownership boundary. When passing through an upstream business error code, pass only allowlisted codes and content.

### 10.3. Serialization or template errors

If a DTO embeds a domain object or exception, the serializer may traverse deeply and expose unintended properties. An error template may also accidentally render diagnostic variables.

Use minimal error DTOs; never attach arbitrary `Map<String, Object>` from internal contexts. For HTML, apply appropriate escaping and avoid injecting raw input into templates; escaping protects rendering, while disclosure decisions still require a separate policy.

### 10.4. GraphQL, RPC, and streams

For GraphQL, control the contents of each error and extensions added by libraries or application code. Do not rely solely on HTTP status codes to determine safe errors.

For RPC, inspect status descriptions, metadata, and error detail fields. Renaming `stackTrace` to `details` does not change sensitivity.

For WebSockets or server-sent events, define a dedicated contract for error events or connection closure. Once partial data is sent, do not append a debug HTML page or trace to the end of the stream.

### 10.5. Error data retained by clients or caches

Browser consoles, frontend error trackers, mobile crash reporters, caches, and support tickets can retain responses longer than the initial request.

`Cache-Control: no-store` is part of the policy for responses that compliant caches must not store. It does not retract copies already made, delete screenshots, or replace error-body controls. Check both edge cache configurations and client error handling.

## 11. Evidence-based test design

### 11.1. Using synthetic markers and intentional fault triggers

Create test exceptions with marker messages such as:

```text
DIAGNOSTIC_ONLY_7C9B
INTERNAL_HOST_FIXTURE_4D2A
SYNTHETIC_SECRET_DO_NOT_EXPORT_8E31
```

Place distinct markers in the outer message, cause, and suppressed exceptions. Then trigger failures in a controlled environment and verify markers are absent from prohibited channels.

Never use active tokens, customer information, or real data to prove anti-disclosure controls work.

Markers provide a reproducible oracle but do not catch every disclosure form. Combine with schema checks, response-construction reviews, and observation across error types. If compression or encoding is used, inspect content after client decoding; searching raw compressed bytes yields false negatives.

### 11.2. Illustrative test matrix

| Case | Trigger | What to verify |
|---|---|---|
| TC-01 | Unmapped application exception | Fixed unexpected error code; no internal message or frames |
| TC-02 | Mapped domain error | Correct status and business code; internal message not substituted |
| TC-03 | Exception with nested causes and suppressed exceptions | Markers at all levels do not appear publicly |
| TC-04 | Malformed JSON or wrong data type | Parser returns no class names, source locations, or sensitive payload |
| TC-05 | Failure in authentication or authorization filter | Security layer contract preserved; no middleware trace |
| TC-06 | Dependency timeout or error body containing markers | Upstream body not forwarded directly to client |
| TC-07 | Serializer or template throws an error | Safe fallback if uncommitted; no debug page |
| TC-08 | Request same route across supported formats | JSON, HTML bodies, and headers comply with policy |
| TC-09 | Enable identified debug options via request | Ordinary callers cannot enable traces |
| TC-10 | Logger or diagnostic sink fails | Response remains safe; no error loops or fallback trace attached |
| TC-11 | Error after stream has started | No appended traces, dumps, or debug templates |
| TC-12 | Gateway generates error due to unavailable upstream | Gateway error page leaks no prohibited info |
| TC-13 | Client receives error response containing markers from test server | UI and telemetry do not propagate raw content contrary to policy |
| TC-14 | Send arbitrary or oversized correlation header | Internal ID not replaced; no log injection or unbounded echo |

Test cases must prove the target error branch actually executed. If the dependency did not actually time out, a trace-free response does not verify the timeout handler.

### 11.3. Checking both permitted and prohibited elements

An empty response due to a dropped connection is insufficient to conclude a handler passes. For cases required to return a JSON contract, verify simultaneously:

1. The test fault actually occurred at the target layer.
2. Response status and schema match the contract.
3. Error code, message, and request ID belong to the permitted set.
4. No prohibited markers or diagnostic info appear in bodies or headers.
5. Internal events correlate with the request if logging is designed to succeed in that case.
6. Events and diagnostic channels also comply with sensitive-data policy.

For cases intentionally breaking streams or killing processes, the oracle must use the corresponding contract. Do not apply "always return complete JSON" under conditions incapable of sending a response.

### 11.4. Quantifying within fixed scope

An acceptance criterion may be:

> On the candidate build and recorded configuration, every case in the mandatory error matrix for the listed routes produces a result; no case emits diagnostic markers in prohibited channels, and all cases requiring structured responses satisfy the specified schema and status.

This criterion is measurable because the route set, test cases, build, and pass conditions are known. It does not claim to have proven every possible future failure.

Document uncovered areas as missing evidence or open risks rather than folding them into PASS counts. When adding new routes, frameworks, or error renderers, update the matrix to match the changed scope.

## 12. Tracing risks, design, and acceptance criteria

An illustrative traceability chain:

```text
Risk:
  Dependency exception leaks internal structure and data.
    -> Requirements ERR-02, ERR-03, ERR-07
    -> Design: public DTO + mapping policy + per-layer handlers
    -> Cases TC-01, TC-03, TC-06, TC-07
    -> Evidence: responses, configurations, and synthetic events
    -> Decision on passed items and unverified areas
```

An implementation ticket should specify:

| Field | Example content |
|---|---|
| Risk | Callers receive dependency messages and traces |
| Scope | Listed routes and middleware; edge has a separate item |
| Requirement | Do not emit traces, causes, or internal messages; preserve accurate status |
| Design | Public DTO, mapper, and minimal fallback |
| Owner | Application team for mapper; platform team for edge error pages |
| Evidence | Decoded responses, effective configs, test case results |
| Closing criteria | Mandatory cases pass; no unowned branches remain in scope |
| Limitations | Unverified protocols, routes, or conditions |

Merging a mapper alone does not prove the gateway or client is safe. Closing criteria must rest on requirement scope, not merely modified file names.

Evidence must also be minimized. Never attach real responses containing secrets to broadly accessible tickets to prove a disclosure was found.

## 13. Practices that create a false sense of security

| Practice | Remaining gap | Better specification |
|---|---|---|
| Deleting only the `stackTrace` field | Message, cause, or HTML may still contain details | Use an allowlist for all public data |
| Returning `getMessage()` to aid support | Message may contain queries, input, or tokens | Use stable codes and request IDs |
| Catching errors only in controllers | Parsers, middleware, gateways, or serializers sit outside | Assign responsibility to every layer |
| Enabling debug for product-admin accounts | Business roles used instead of infrastructure diagnostic roles | Provide separate internal diagnostics with dedicated permissions |
| Changing all errors to success status | Clients lose proper handling and may retry wrongly | Preserve protocol error semantics |
| Sending full traces to logging | Logs and collectors become new leak channels | Minimize data and enforce sink authorization |
| Using regex as the sole safeguard | Cannot anticipate every message or secret format | Restrict data sources and use approved DTOs |
| Testing only one service error | Misses pre-controller and post-commit paths | Use a matrix across layers, protocols, and configs |
| Checking only config files in the repository | Effective runtime configuration may differ | Verify both artifacts and runtime environments |
| Enabling alerts and closing the requirement | Detection does not prevent data disclosure | Enforce source controls and acceptance criteria |

## 14. Specification practice for an orders API

An order-creation API calls inventory and payment services. When payment times out, the HTTP client constructs an exception containing the internal URL and a snippet of the upstream body. The controller currently returns `exception.getMessage()` to the frontend; the frontend sends the full error to an external tracking service. The gateway has a separate error page for backend unavailability.

Build a specification containing:

1. Two risk scenarios: one for the API response and one for the frontend telemetry channel.
2. A list of outputs and authorized recipients for each type of information.
3. Public error schema, stable error codes, and request ID generation method.
4. Rules distinguishing input errors, conflicts, and unknown errors.
5. Behavior when payment outcome is indeterminate, avoiding false claims that the transaction definitely did not occur.
6. Requirements for the application handler, gateway error page, and logging formatter.
7. Test cases with markers in the outer message, cause, suppressed exception, and upstream body.
8. Test cases for logger outage and for the frontend receiving out-of-contract errors.
9. Acceptance criteria tied to a specific build, configuration, and route catalog.
10. Owners and missing evidence for each requirement.

The deliverable of this exercise is a verifiable error contract and a traceability chain from risk to evidence. Investigative supportability comes from error codes, request IDs, and controlled diagnostic channels, while public responses contain only what the recipient is permitted to know.
