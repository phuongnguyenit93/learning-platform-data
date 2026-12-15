# Error response contract

## 1. Why do error responses need a security contract?

APIs do not exchange data only on success paths. Malformed requests, expired tokens, insufficient permissions, missing resources, rate limits, and dependency failures all create distinct response paths.

If these paths are handled ad hoc, the same error might return JSON at one moment, HTML at another, and HTTP 200 containing a failure message at another. Another exception can leak stack traces, database queries, tokens, or data outside the client's permissions.

An **error response contract** specifies how an API represents and handles errors so clients can make accurate decisions while the system preserves data, identity, and access-control boundaries.

A complete contract must answer:

1. Which HTTP status code represents which outcome category?
2. Which field do clients use to classify errors programmatically?
3. What information may be disclosed publicly, and what belongs solely in protected diagnostic channels?
4. Can the client retry, or must it fix the request, re-authenticate, or inspect operation state?
5. Do errors share a consistent shape when originating from the application, gateway, and other processing branches?
6. Which identifier correlates an incident without placing secrets in the response?

In the security requirements module, the goal goes beyond readable messages. Contracts must be concrete enough for consistent implementation and verifiable across both expected and unexpected failure paths.

## 2. Error contracts span multiple layers simultaneously

An error response typically involves multiple components:

| Component | Responsibility | Example |
| --- | --- | --- |
| HTTP status | Categorize outcome per HTTP semantics | 401, 403, 409, 429, 503 |
| Headers | Convey protocol and policy metadata | Auth challenges, `Retry-After`, `Cache-Control` |
| Media type | Specify how to parse the body | `application/problem+json` per API profile |
| Stable error code | Enable machine branching by clients | `REQUEST_VALIDATION_FAILED` |
| Public message | Explain within permitted disclosure bounds | "Request data is invalid." |
| Structured details | Help correct a specific mistake | Field `/items/0/quantity` violates public constraint |
| Correlation ID | Link events to support and observability channels | `requestId`, error occurrence identifier |

A well-formed body with the wrong status code still creates a broken contract. Conversely, the right status code is insufficient if the body leaks sensitive data or forces clients to parse localized prose strings.

Layers must also agree. A body carrying `status: 422` must not ship on an HTTP 500 status line emitted by another converter. Headers indicating retryability must not contradict guidance for that error category.

## 3. Threat model on error response paths

| Threat | How errors become a problem | Property to protect |
| --- | --- | --- |
| Internal data leakage | Raw exceptions serialized verbatim | Disclose only catalog-approved info |
| Account or resource enumeration | Differing messages reveal existence | Consistent disclosure policy per object and endpoint |
| Client misreads outcome | Every error returns 200 or one generic code | Semantically accurate and stable classification |
| Duplicate operations via retry | Client retries without knowing whether execution occurred | Retry safety and outcome-lookup mechanisms |
| Credential leakage | Error bodies, URLs, or headers contain tokens | Data minimization and storage controls |
| Error-amplified load | Responses carry thousands of errors or expensive error handling | Bounds on size, item count, and error processing time |
| Log injection and forged data | Request IDs or messages echo raw input verbatim | Typed, bounded diagnostic data with clear provenance |
| Control-bypassing error paths | Gateway serves debug HTML or error handler leaks entities | Contract covers all error-emitting points within scope |

Not every endpoint needs to hide the exact same details. For example, a public catalog API may report an item does not exist, whereas a personal account endpoint may need to mask existence from unauthorized callers. Policy must make this decision intentionally rather than letting whichever exception happens to throw first decide.

## 4. Build an error taxonomy before picking JSON shape

Classify errors by what clients need to do and what the system may disclose, not by internal Java class names or internal module names.

A taxonomy might include:

- Request violates syntax or representation contract.
- Data fails public constraints.
- Missing or unaccepted authentication evidence.
- Valid identity with insufficient permissions.
- Resource absent or existence disclosure disallowed.
- Conflict with current resource state.
- Rate or resource limit reached.
- System or dependency unable to complete processing.
- Operation outcome unknown to the client.

Two distinct internal exceptions may map to one public error. Conversely, a generic technical failure like a timeout may require different contracts depending on whether it occurred before or after a business side effect.

Class names like `DatabaseConstraintViolationException` or driver messages must never become API error codes. Those names tie to implementation, change easily, and can reveal internal architecture.

## 5. Choose HTTP status codes with consistent semantics

Contracts must specify which status codes apply within the API scope. The table below offers design guidance; exact mappings must be published for the respective endpoints.

| Status | Common context | Points to specify |
| --- | --- | --- |
| 400 | Malformed syntax or unsupported representation | Broken JSON, unparseable params, conflicting credentials per contract |
| 401 | Missing accepted authentication evidence for protected resource | Challenge matching auth mechanism; no out-of-contract HTML login redirects |
| 403 | Principal identified yet action forbidden | Omit policy internals or out-of-scope resource details |
| 404 | Resource absent or existence intentionally masked | Existence-hiding policy must stay consistent |
| 405 | Method unsupported on resource | `Allow` header reflects supported methods per protocol |
| 409 | Request conflicts with current state | Clients may need to read fresh state before deciding next steps |
| 412 | Request precondition failed | E.g., an update condition with `If-Match` no longer holds |
| 413 | Request content exceeds allowed limit | Must cover rejections at both proxy and application |
| 415 | Request media type unsupported | Do not return internal parser errors instead of representation contract |
| 422 | Content understood yet violates semantic API constraints | Distinguish from 400 via published rules rather than random framework behavior |
| 429 | Caller exceeded traffic policy limits | Retry guidance if available; never leak other users' identities or limits |
| 500 | Unexpected server error | Generic public message with correlation identifier |
| 502 | Gateway/proxy received invalid upstream response | Do not forward raw internal upstream responses to clients |
| 503 | Service temporarily unable to handle requests | Distinguish availability error from invalid credentials |
| 504 | Gateway/proxy received no timely upstream response | Do not assume upstream operation was never executed |

A project may select 400 for most validation errors, or separate 400 and 422 via clear contracts. What must be avoided is the same error category shifting status codes unpredictably across libraries or controllers.

Do not return HTTP 200 for a failed synchronous request and force clients to search for the word "error" in the body. That breaks client handling, caching, retries, and observability.

Distinguish task status APIs: a GET reading job status can succeed with 200 and return `state: FAILED`, because the status-read request succeeded. The job's failure is status data under the asynchronous contract, not an excuse for synchronous operations to return 200 when failing.

## 6. A JSON profile for public errors

APIs may use Problem Details with media type `application/problem+json`, or another clearly defined error schema. Consistency and explicit security rules are what matter.

Example profile for a validation error:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-demo-7f3

{
  "type": "https://api.example.test/problems/request-validation",
  "title": "Invalid request data",
  "status": 422,
  "detail": "Check the listed fields and resubmit the request.",
  "instance": "/error-occurrences/err-demo-7f3",
  "code": "REQUEST_VALIDATION_FAILED",
  "requestId": "req-demo-7f3",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity must be greater than 0."
    }
  ]
}
```

Domains, identifiers, and values in the example are illustrative only. The problem type URI is a stable design identifier; clients do not need to fetch that URL to decide how to handle every response.

### Field responsibilities

| Field | Meaning in illustrative profile | Security and stability constraints |
| --- | --- | --- |
| `type` | Problem category identifier | Server-selected from catalog, never arbitrarily from request or exception |
| `title` | Short error category title | May be localized; never used for client branching logic |
| `status` | Corresponding response status | Must match actual HTTP status line |
| `detail` | Public explanation for this occurrence | Contains only approved content, never raw concatenated exception messages |
| `instance` | Occurrence identifier | Must not embed full request URLs, sensitive queries, or secrets |
| `code` | Application error code for clients | Finite set, stable meaning, not an internal class name |
| `requestId` | Request correlation identifier | Not a credential or authorization to access diagnostic data |
| `errors` | Publicly disclosable item details | Bounded count, length, field names, and message types |

Project profiles must state which fields are mandatory. Do not assume every illustrative field is mandatory across all Problem Details usages.

`instance` is not automatically a public endpoint allowing anyone to fetch full error details. If a lookup endpoint exists, it needs dedicated authentication and authorization; knowing a request ID does not authorize reading someone else's logs or data.

### Stable machine codes; human messages can evolve

Clients should branch on `code` or `type` per contract, never comparing `detail == "Token expired"`. Prose can be translated, corrected, or rephrased without altering machine code semantics.

A code like `ORDER_STATE_CONFLICT` should keep its published meaning. Do not reuse it for payment failures or unrelated data errors just to reduce code counts. Also never build dynamic codes embedding user IDs, table names, or request values.

## 7. Policy separating public info from diagnostic info

An error requires two distinct perspectives:

```text
Classified internal cause
    → map to safe public code, status, and message
    → record controlled diagnostic event in access-restricted channel
```

Never build responses by serializing exceptions or returning `exception.getMessage()` directly. Such strings can carry query fragments, internal service addresses, input data, or library details outside the API contract.

### Data excluded from public disclosure by default

- Stack traces, class names, line numbers, and server file paths.
- SQL queries, internal table names, or non-API storage structures.
- Authorization headers, access tokens, refresh tokens, session tokens, and API keys.
- Passwords, password hashes, private keys, or integration secrets.
- Full request bodies or raw upstream provider responses.
- Info about resources or tenants the caller is unauthorized to know.
- Anti-fraud rules or internal control details that aid evasion.

"Log-only" also does not mean logging everything. Logs, traces, and support systems need their own data policies, read permissions, retention, and redaction. A stack trace helps diagnostics, yet accompanying sensitive values still require scrubbing.

### Do not echo data just because the client sent it

A request may contain credentials, personal data, or data belonging to another user via an intermediate flow. Returning full input when validation fails can push that data into client logs, proxies, or support tools unexpectedly.

Usually clients only need to know which field failed and a public constraint code. If echoing a value is truly required, define explicit data types, length caps, and where the value will be consumed.

Always use a JSON serializer to construct error bodies. Public messages carrying special characters must never be manually concatenated into JSON, and clients must never pass error body values straight into `innerHTML`.

## 8. Validation errors: enough to fix requests without exposing internal models

Structured validation errors help clients highlight fields and guide users. However, that structure must align with the public request schema.

Required constraints include:

1. Field paths reference the public request schema, never internal entity or variable names.
2. Error codes belong to a stable catalog such as `REQUIRED`, `INVALID_FORMAT`, `OUT_OF_RANGE`.
3. Rejected values are omitted when potentially sensitive.
4. Secret fields or fields the caller lacks permission to use are never enumerated.
5. Error item counts and total response sizes are bounded.
6. Deterministic ordering or truncation rules are defined if clients need stable rendering.

For example, `/items/0/quantity` is helpful when the public request defines `items` and `quantity`. Conversely, `paymentEntity.processorCredential.secretValue` leaks an internal model outside the contract.

If a client sends an unsupported key, the API need not echo that raw key verbatim in the response. Invalid field names are also untrusted input—potentially oversized or containing characters harmful in logs and UIs.

### Error bounds must be an explicit requirement

A request with thousands of bad items must not cause the server to generate an error response many times larger than the request. Projects need maximum error counts, length limits, and truncation indicators if features require them.

No single number fits every API. Limits should reflect valid request sizes, client UX, and system resource budgets.

## 9. Authentication, authorization, and existence-hiding errors

### 9.1. Missing or unaccepted authentication evidence

For bearer-token APIs, a missing-credential response might be:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED",
  "requestId": "req-demo-auth-01"
}
```

Challenges must match the actual authentication mechanism and scenario. Contracts must also tell clients how to act when tokens are rejected, rather than assuming every 401 resolves via infinite request retries.

### 9.2. Insufficient permissions

A 403 does not need to explain internal role lists or missing rule names. Clients may need to know the action is forbidden, whereas detailed diagnostics belong strictly to authorized support purposes.

### 9.3. Do not disclose resource existence

When hiding existence of out-of-scope resources from unauthorized callers, APIs may return responses matching nonexistent resources. Align status, body, and auxiliary signals.

For instance, never mask with 404 while returning `detail: "Order belongs to another customer"`. Similarly, headers, error counts, or another endpoint can re-expose what the main message masked.

A uniform response does not by itself eliminate all inference channels. For sensitive functions, check observable differences in messages, metadata, and processing behavior, while avoiding absolute timing promises if the architecture cannot uphold them.

For login, registration, or account recovery, existence-disclosure messages need dedicated policies. Never reuse routine validation details to accidentally open an account enumeration oracle.

## 10. Retries must tie to operation state

A 5xx code or timeout does not always prove the operation never ran. The server may have committed data or a dependency may have processed a payment before the response dropped.

Therefore, never assume an error body carrying `retryable: true` suffices for clients to blindly resend any request.

Distinguish at least:

- Requests rejected before executing the operation, backed by system evidence.
- Operations guaranteed unapplied by transaction design or known outcome.
- Outcomes unknown to the client or error-returning component.

Publish "not executed" only when the system truly holds a guarantee. Exception handlers cannot infer that merely from exception classes.

### Client guidance by error group

| Response group | Possible client action | Limits to state |
| --- | --- | --- |
| 400 or 422 | Fix request per contract | Do not blindly repeat malformed requests |
| 401 | Run supported auth/refresh flow | Cap attempts; avoid infinite refresh loops |
| 403 | Stop operation or follow permission-request process | Do not retry with unchanged permissions hoping to succeed |
| 409 or 412 | Read fresh state; resolve conflict or update precondition | Do not blindly overwrite newer state |
| 429 | Wait per policy with suitable backoff | Honor `Retry-After` if present; cap retries |
| 503 or 504 | Retry when operation and contract permit | Consider idempotency and possible unknown execution |
| Unexpected 500 | Act per operation type and recovery contract | Do not assume every 500 means rollback |

A temporary error response might use:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/service-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "requestId": "req-demo-availability-01"
}
```

The 30-second figure illustrates a system decision, not a guarantee that every outage resolves by then. Send retry guidance only when consistent with policy, and ensure headers never contradict body guidance fields.

### Idempotency and outcome lookup

For operations like payment creation or order placement, contracts may require idempotency keys or operation IDs so clients can look up outcomes. Specify key scope by principal, retention lifetime, mismatched-payload behavior, and concurrent request handling.

Keys are not access permissions. Someone knowing a key or operation ID must not automatically read another user's outcome. Replayed responses must also enforce current data policies.

These rules belong at the operation design level and cannot be patched in merely by adding a "please try again" string inside an error handler.

## 11. Request IDs and correlation metadata

Request IDs connect public responses to observability events. They should have bounded length, a controlled format, and contain no personal data or credentials.

If accepting client-supplied identifiers, validate format, cap length, prevent confusion, and keep them separate from trusted internal correlation IDs. Never echo an arbitrary client header verbatim into response headers or logs.

Requirements should specify:

- Where identifiers are generated and whether they propagate across layers.
- Whether body fields and headers share the same value or relationship.
- Which identifier clients should supply when contacting support.
- How lookup data keyed by identifier is protected.
- That identifiers are never accepted as bearer credentials.

A message can say "Contact support with the request ID," yet never embed a public link exposing raw logs or stack traces. If a lookup UI exists, viewing permissions and public fields require separate design.

## 12. Cover the application, gateway, and special paths

An in-app exception handler does not control every response. Requests can be blocked for size at reverse proxies, rate-limited at gateways, or timed out before reaching controllers.

Therefore, inventory every error-emitting point:

| Emission point | Examples | What to align |
| --- | --- | --- |
| Gateway or reverse proxy | 413, 429, 502, 503, 504 | Status, media type, minimal body, request ID, public data |
| Request reading layer | Broken JSON, unsupported media type | Do not leak raw parser errors or body fragments |
| AuthN and AuthZ | Missing token, invalid token, insufficient rights | Challenge, existence-hiding policy, stable messages |
| Validation and business logic | Invalid fields, state conflicts | Error codes and public details matching schema |
| Dependency integration | Timeouts or invalid upstream responses | Never forward secrets or raw upstream bodies |
| Catch-all error handler | Unclassified exceptions | Generic public error and controlled diagnostic event |

If a layer cannot produce the full schema, contracts must state its minimal profile or real limitations. Never promise "every error returns JSON" when a component still emits unexpected HTML.

### Content negotiation and HTTP methods

APIs should publish error media types and behavior when `Accept` is unsupported or requests cannot parse. Never let error content-negotiation failures trigger a secondary error loop.

Clients can be instructed to send `Accept` headers supporting both success and error media types. Browser UIs rendering HTML error pages still require escaping and dedicated data policies; never interpolate raw exceptions into HTML.

For `HEAD`, contracts must obey omitting message bodies; do not flag missing error bodies on `HEAD` as JSON schema violations. Headers and status codes must still match protocol and resource scope.

### Caching and retention

Errors can carry user-specific info or reveal resource existence. Responses prohibited from caching need appropriate policies, such as `no-store` on identified sensitive error groups.

Never assume 4xx or 5xx responses are never cached. Inspect status semantics, headers, and actual layer configurations. A permission-scoped 404 must not be served to another principal simply because its body looks generic.

## 13. When responses already started or operations run asynchronously

### 13.1. Committed responses

Once headers and partial body bytes are flushed, the server generally cannot change the status code to emit a fresh error response. If streaming JSON fails mid-stream, appending an error object at the end does not form a valid JSON document.

Streaming contracts must specify how failures appear in the chosen protocol or how clients detect incomplete streams. In-stream error messages still require their own schemas and data policies.

When complete JSON documents of bounded size are required, designs may buffer responses before committing. For large payloads, weigh delivery mechanics and error behavior rather than promising handlers can always replace responses.

### 13.2. Asynchronous jobs

A job-creation request may return 202 when work is accepted rather than finished. Separate:

- Errors when accepting the job-creation request.
- Job execution status.
- Errors when reading status or downloading results.

Each needs its own contract. Job failure metadata must not carry stack traces or dependency data just because it sits inside a status object rather than an HTTP error response.

Reading job status and results requires authorization checks. A job ID or request ID does not replace access control.

## 14. Error mapping design and fallbacks

An error-handling component can rely on a controlled mapping catalog:

```text
Classified internal error category
    → HTTP status
    → public code and problem type
    → public message template
    → required headers
    → cache policy
    → permitted details
    → event logging level and diagnostic reason code
```

Illustrative pseudocode:

```text
renderFailure(failure, requestContext):
    classification = classifyWithinTrustedCatalog(failure)

    if classification is unknown:
        classification = INTERNAL_ERROR_PUBLIC_PROFILE

    occurrenceId = createBoundedOpaqueIdentifier()

    recordDiagnosticEvent(
        classification,
        occurrenceId,
        redactAndLimitDiagnostics(failure, requestContext)
    )

    publicProblem = createProblemFromApprovedTemplate(
        classification,
        occurrenceId,
        approvedPublicDetails(failure)
    )

    return encodeAndWriteAccordingToContract(publicProblem)
```

`approvedPublicDetails` does not mean dumping every exception property into a map. It must extract only known fields from permitted data for that error class.

The error-handling layer itself can fail due to serialization, out-of-memory, or configuration errors. Before responses commit, systems should have a minimal fallback matching contract: accurate status and small public body independent of complex data or failing services. Never fall back to debug pages or raw exception serialization.

If a response has already begun streaming, apply the streaming contract. Never report a fresh success or append arbitrary JSON to mask a failed transmission.

## 15. Observability and resource limits

Public contracts do not need to carry full diagnostics. Operational events can capture error category codes, route templates, correlation IDs, emission layers, and appropriate severity.

Points to design:

- Never use full URLs, user IDs, or request IDs as unbounded metric labels.
- Distinguish expected input errors, abuse signals, and system failures so alerts stay meaningful.
- Never log tokens or request bodies solely because the status is an error.
- Cap error message lengths, validation error counts, and attached metadata.
- Format and bound log inputs structurally to prevent forged log lines.
- Define SLIs and owners for contract violations like unexpected HTML or status/body mismatches.

4xx errors are not automatically "the client's fault" operationally; a bad schema rollout can cause floods of rejected valid clients. Similarly, not every expected error warrants an individual alert. Monitor patterns, rates, and system impact.

## 16. Verifiable security requirement templates

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| ERROR-01 | In-scope error categories map to defined statuses, public codes, schemas, and headers | Compare error catalog against actual responses across all branches |
| ERROR-02 | Machine codes stay stable and never derive from class names or exception messages | Changing language or equivalent internal causes leaves public code semantics unchanged |
| ERROR-03 | Bodies omit stack traces, credentials, internal data, or unlisted sensitive values | Trigger errors carrying identifiable test markers and inspect output channels |
| ERROR-04 | HTTP status and body `status` match whenever the profile includes that field | Verify at HTTP level across all in-scope deployment layers |
| ERROR-05 | Validation errors reference public request schemas with bounded resources | Send invalid requests at multiple depths; inspect field paths, item counts, sizes |
| ERROR-06 | AuthN/AuthZ errors adhere to protocol mechanisms and disclosure policies | Verify challenges, statuses, and public signals for unauthorized callers |
| ERROR-07 | Retry guidance makes no false claims about business outcomes | Simulate timeouts before/after effects and check client behavior per operation type |
| ERROR-08 | Request IDs are generated or validated within bounds and never act as credentials | Send invalid IDs and inspect responses, logs, and lookup permissions |
| ERROR-09 | Gateways, proxies, and applications satisfy committed error profiles | Test size, rate-limit, timeout, and app errors through real call paths |
| ERROR-10 | Error responses follow proper cache and content-negotiation policies | Test per-principal isolation, unsupported `Accept`, and `HEAD` |
| ERROR-11 | Streaming and async job errors have dedicated contracts | Inject mid-stream errors; verify job status and result read permissions |
| ERROR-12 | Fallback error handling leaks no details and never expands output | Fault-inject handler/serialization in controlled tests and check minimal response |

Requirements achieve full acceptance only when deployment scope is clear. Unit-testing an exception handler alone cannot confirm the gateway does not return debug HTML on upstream timeouts.

## 17. Illustrative acceptance scenarios

### 17.1. Request violating public constraints

```text
Given:
  The API specifies quantity must be greater than 0.
  Validation profile publishes status 422 and code REQUEST_VALIDATION_FAILED.

When:
  Client sends quantity failing the constraint.

Then:
  Both HTTP status and body status are 422.
  Machine code does not depend on message language.
  Details reference only fields in the public schema.
  Body contains neither full request nor internal entity info.
```

### 17.2. Unexpected exception holding sensitive data

```text
Given:
  An internal test-environment error has a message containing a sensitive marker string.
  The cause lacks a detailed public mapping.

When:
  The error reaches the catch-all handler before the response commits.

Then:
  Client receives a generic public error per contract.
  The marker string and stack trace never appear in the response.
  An appropriate correlation identifier is present.
  Diagnostic channels apply redaction and separate read permissions.
```

### 17.3. Resource requiring existence masking

```text
Given:
  Policy forbids principal A from knowing whether principal B's resource exists.

When:
  A accesses an out-of-scope resource and a nonexistent resource.

Then:
  Public responses adhere to the identical existence-hiding policy.
  No detail, header, or sub-code leaks the forbidden distinction.
  Internal events still aid diagnostics per proper access rights.
```

### 17.4. Timeout on a state-changing operation

```text
Given:
  An operation creation API has an idempotency or outcome-lookup contract.
  Timeouts can occur after a dependency already executed the effect.

When:
  Client fails to receive a complete response.

Then:
  Responses and docs never claim the operation did not run without evidence.
  Client follows the published recovery mechanism instead of arbitrarily resending a new operation.
  Status lookup or result retrieval still enforces authorization.
```

## 18. Verification matrix for error contracts

| Scenario group | What to observe |
| --- | --- |
| Broken JSON, invalid empty body, wrong-type params | Status, media type, error code, zero parser internals leaked |
| Missing fields, out-of-range values, many invalid items | Structured error list, no secret echoing, bounded size |
| Missing token, invalid token, insufficient permissions | Status semantics, challenge, disclosure policy |
| Missing or out-of-scope resource | Zero public signals violating policy |
| Update conflicts and failed `If-Match` preconditions | Clients know how to recover without blind overwrites |
| Rate limits and temporary service unavailability | `Retry-After` if present and backoff per contract |
| Upstream errors, timeouts pre/post effect | Never forward raw upstream bodies; make no false outcome promises |
| Gateway-blocked requests | Minimal profile, request ID, no uncontracted HTML |
| Unsupported `Accept`, `HEAD`, invalid methods | Clear protocol behavior, zero cascading errors in handlers |
| Oversized request ID or input | Bounded length and zero dangerous reflection |
| Caching and multiple principals | User-scoped errors never replayed to wrong callers |
| Exception handler or serialization failures | Safe minimal fallback when response can still be written |
| Streaming and failed jobs | Clients interpret outcomes per stream/task contract |
| Language or client-version changes | Stable machine codes; clients avoid parsing natural-language prose |

Evidence should capture real HTTP responses traversing in-scope components alongside permitted observability events. Reading source code alone or capturing one UI message screenshot does not prove all error paths uphold the contract.

## 19. Maintaining contracts as systems evolve

Whenever adding new endpoints, dependency types, permission conditions, or business errors, determine public mappings before relying on framework defaults. Unknown errors must land in a safe generic profile rather than expanding external details automatically.

Changing machine codes, statuses, or retry semantics can break active clients. Manage compatibility, documentation, and transition windows properly. Rewording human-facing prose should never break clients following published machine codes.

Error contracts succeed when clients receive enough info to act accurately, diagnostics never cross public boundaries, and failures never turn into security bypass paths. Rules governing data, permissions, caching, and operation outcomes must hold their meaning even when the happy path cannot complete.
