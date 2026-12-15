# API error response: inventorying and protecting error responses

An **API error response** is the response an API sends back when it cannot complete a request as expected. Errors can arise from request syntax, authentication, authorization, business rules, resource limits, dependent services, or unexpected failures. Error responses typically contain an HTTP status code, headers, body, and request correlation details; for APIs using other protocols, they may use protocol-specific status codes and metadata.

Error responses are part of the attack surface because they reveal how a system handles invalid requests and can inadvertently disclose internal information. Stack traces, database table names, file paths, library versions, internal hostnames, SQL queries, tokens, or configuration details inside error messages help outsiders learn about internal architecture. Conversely, overly generic or inconsistent responses can cause clients to misbehave, retry improperly, or obscure attack indicators.

An **API error response inventory** catalogs the error types an API can return, triggering conditions, status codes, body structures, disclosed data, retry behavior, relevant headers, logging, owners, and controls. The goal is to ensure responses stay helpful for clients while disclosing only necessary information, remaining traceable for operations, and staying consistent between gateways and backends.

## 1. Why inventory error responses?

APIs typically traverse multiple processing layers: CDN or WAF, API gateway, authentication, application, data services, and third-party systems. Each layer can emit different error responses. Without inventorying, clients may receive inconsistent formats or contents; one layer might leak stack traces while another masks details; or downstream dependency errors might pass verbatim to the outside.

Inventorying API error responses helps organizations:

- Identify every layer capable of generating or transforming error responses.
- Standardize status codes, error codes, body schemas, and headers.
- Detect leaked sensitive data or implementation details.
- Distinguish client errors, access errors, business errors, and system errors.
- Prevent authentication or authorization errors from unintentionally disclosing account or resource existence.
- Define proper retry, timeout, rate-limit, and circuit-breaker behaviors.
- Ensure logs and traces support investigation without storing secrets or sensitive payloads.
- Track error contract changes to avoid breaking integrated clients.

A good error response serves two distinct audiences: clients need to know what to do next, while operations teams need enough internal context to diagnose issues. Those two needs do not require the same level of detail. Detailed diagnostic data belongs in access-controlled logs or observability systems rather than public responses.

## 2. API error categories to inventory

Classifying by root cause helps determine appropriate status codes, content, and behavior. A single status code does not always convey full cause because the same code applies across multiple scenarios.

| Error Category | Examples | Questions to Check |
|---|---|---|
| Invalid request | Malformed JSON, missing required field, wrong data type | Does the response pinpoint fields to fix without leaking sensitive data? |
| Authentication | Missing token, expired token, or invalid signature | Does the message leak tokens, algorithms, or account status? |
| Authorization | Valid identity, but action is not permitted | Does the response disclose unauthorized resources or privileges? |
| Not found | Route, resource, or version does not exist | Should resource existence be hidden in this specific context? |
| Business conflict | Order state disallows cancellation, duplicate data | Does the response explain rules adequately without exposing internal state? |
| Resource limits | Rate limit, quota, payload too large | Are appropriate retry guidance or limit hints provided? |
| Timeouts and dependencies | Slow database, unavailable upstream | Are transient retryable errors distinguished from non-retryable errors? |
| Unexpected server error | Unhandled exception, programming bug | Does the response suppress stack traces and internal details? |
| Gateway or proxy error | Upstream failure, misrouted path, TLS or DNS failure | Are errors standardized and linked to a request ID? |
| Protocol or content error | Unsupported Content-Type, unreadable body | Does the server respond with published status and format? |

Document both expected and unexpected errors. Expected errors belong in the API contract; unexpected errors require a safe, stable fallback response independent of exception internals.

## 3. HTTP status codes and security semantics

Status codes are the first signal clients use to decide next steps. Semantically accurate codes prevent misguided retries and reduce unnecessary information disclosure.

| Status | Common Meaning | Security and Operational Notes |
|---|---|---|
| `400 Bad Request` | Malformed syntax or unprocessable request | Never echo raw input that may contain secrets or malicious markup |
| `401 Unauthorized` | Missing or invalid credentials | Use appropriate `WWW-Authenticate` header; avoid overly specific token-validation reasons |
| `403 Forbidden` | Caller identified, but action is denied | Never return privilege details or data about unauthorized objects |
| `404 Not Found` | Route or resource does not exist | In some contexts used to hide resource existence; must be applied consistently |
| `405 Method Not Allowed` | HTTP method not supported for resource | `Allow` header should reflect contract-supported methods |
| `409 Conflict` | Request conflicts with current state | Explain actionable conditions without leaking another party's data |
| `413 Content Too Large` | Request body exceeds limit | Enforce limits appropriately at gateway and application |
| `415 Unsupported Media Type` | Unsupported Content-Type | Never return parser exceptions or received body contents |
| `422 Unprocessable Content` | Valid syntax, but data fails processing rules | Validation messages must restrict echoed fields and values |
| `429 Too Many Requests` | Caller exceeded rate or quota limit | May return `Retry-After`; avoid disclosing internal thresholds unnecessarily |
| `500 Internal Server Error` | Unexpected server error | Public content must be generic with a correlation reference |
| `502 Bad Gateway` | Gateway received invalid response from upstream | Never forward raw internal upstream errors or sensitive headers |
| `503 Service Unavailable` | Service temporarily unavailable | May provide `Retry-After` if warranted; avoid retry storms |
| `504 Gateway Timeout` | Gateway did not receive timely upstream response | Distinguish gateway timeouts from app deadlines and monitor upstreams |

Do not pick `401`, `403`, or `404` arbitrarily merely to mask bugs. Choose statuses based on protocol semantics and data protection policies. When preventing account or resource enumeration, keep responses consistent in content, status, and observable side channels without breaking legitimate client handling.

## 4. Consistent error response structure

Error contracts should use a stable, machine-parseable format independent of human-language wording. For HTTP APIs, RFC 9457 Problem Details—commonly served with media type `application/problem+json`—provides a solid standard.

Standard Problem Details fields include:

- `type`: URI identifying the problem type; may use `about:blank` when no specific type applies.
- `title`: short, stable summary of the error type.
- `status`: corresponding HTTP status code.
- `detail`: safe explanation of the specific occurrence.
- `instance`: URI or identifier referencing the specific error occurrence.

APIs can extend with fields like `code`, `errors`, or `traceId`, provided meanings, types, and compatibility rules are clearly defined. Never place stack traces, queries, exception class names, server paths, or credentials into extensions.

Example safe validation response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-7f31a9
```

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields do not meet the required format.",
  "instance": "/requests/req-7f31a9",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "Enter a valid email address."
    }
  ]
}
```

This example pinpoints the field requiring correction with a stable error code. It does not echo back the submitted email value and discloses no internal validator or exception details. If field names or validation rules themselves are sensitive in a specific flow, restrict detail further.

### 4.1. Machine-readable error codes vs. user messages

Clients should branch on `code` or stable `type` identifiers rather than parsing `detail` strings that may be localized or reworded. Error codes need namespaces or conventions to avoid collisions; never use raw exception text as public codes.

User-facing messages should be concise and actionable. For instance, "Your session has expired, please sign in again" is far safer and clearer than "JWT validation failed at JwtVerifier.java:81". Implementation specifics belong inside access-controlled logs.

### 4.2. Compatibility and versioning of error contracts

Adding optional fields is far less disruptive than changing types or removing active fields. Never alter the meaning of a published error code without a compatibility plan. Clients should handle unknown error codes with safe default behavior rather than assuming every error follows an identical structure.

When an API supports multiple versions or client groups, record which error contract version applies per endpoint and when legacy formats sunset.

## 5. Information that must not be disclosed in responses

Public error responses should contain only what clients need to understand and react. Keep the following inside internal operational systems:

- Stack traces, class names, packages, modules, and source line numbers.
- File paths, deployment directories, environment variables, and runtime configs.
- Hostnames, internal IP addresses, upstream hostnames, and network topology.
- SQL/NoSQL queries, table names, indices, and internal schema layout.
- Tokens, cookies, API keys, passwords, secrets, authorization codes, and session identifiers.
- Request/response bodies containing personal data, payment details, or business secrets.
- Vulnerable component versions or unnecessary debug details.
- Raw exception details from databases, message brokers, cloud providers, or third-party vendors.

Example unsafe response:

```json
{
  "error": "SQLException",
  "message": "Connection failed to db-prod-03.internal:5432; relation customer_tokens does not exist",
  "stack": "at com.example.auth.TokenRepository.find(TokenRepository.java:184)..."
}
```

This response exposes an internal hostname, database port, table name, and source code structure. Public responses should return a generic message with a correlation ID, while internal logs store sanitized exceptions in an access-restricted system.

### 5.1. Do not blindly echo input data

Validation errors sometimes echo invalid values so clients know what failed. This can inadvertently leak passwords, tokens, personal info, or strings crafted to break rendering. When echoing is needed, return only non-sensitive, normalized fields; by default never echo authentication, payment, or secret fields.

### 5.2. Preventing account and resource enumeration

Login, password recovery, user invitation, and identifier lookup flows can be abused to enumerate existing accounts. In these flows, consider uniform messages, statuses, and consistent processing times alongside rate limiting and anomaly monitoring.

For resources owned by other users, a `403` response can reveal the resource exists. Some APIs return `404` by policy to hide existence. If adopted, apply it consistently across equivalent paths and ensure clients cannot exploit discrepancies to act improperly.

## 6. Handling exceptions and dependency errors

A core principle is decoupling internal exceptions from the public error contract. Centralized error handlers should map exceptions into defined error types, appropriate status codes, and correlation references—never returning verbatim exceptions or upstream error bodies.

### 6.1. Categorizing errors at the application boundary

Errors can be grouped as:

- Expected input errors: validation, parsing, media type, or invalid parameters.
- Identity errors: missing, expired, or invalid credentials.
- Permission errors: caller unauthorized to perform the action.
- Business errors: current state disallows the operation.
- Dependency errors: timeout, unavailable, quota, or invalid upstream response.
- Unexpected system errors: unmapped exceptions.

Each category needs mapped status codes, error codes, messages, retry guidance, and log levels. Never catch every exception and return `200` with `{ "success": false }`; that breaks HTTP semantics and confuses gateways, caches, monitors, and clients.

### 6.2. Upstream and vendor errors

When an API calls downstream services, never forward raw bodies, headers, or internal statuses directly to clients without review. An upstream may emit hostnames, request IDs, tenant details, or vendor-specific error traces. Backends should translate errors into the public contract while retaining upstream statuses and correlation IDs in controlled internal logs.

Distinguish transient retryable errors from errors that retries cannot resolve. Timeouts, `503`, or certain network errors may be transient; `400`, `401`, or validation errors generally require changing the request or credentials. Clients must not retry indefinitely or retry non-idempotent writes lacking idempotency protection.

### 6.3. Fallbacks and circuit breakers

When using fallbacks or circuit breakers, responses should indicate temporary unavailability rather than fabricating success results. Record dependency state, timeout durations, and circuit state in telemetry. For writes, determine whether the upstream processed the request prior to timeout; use idempotency keys or status lookups to avoid duplicate transactions.

## 7. Headers, caching, and response content

Error headers are also part of the attack surface. Inventories should record headers emitted for each error category.

| Header | Purpose | Points to Control |
|---|---|---|
| `Content-Type` | Specifies body format | Correct media type; prevent JSON content from being interpreted as HTML |
| `Cache-Control` | Controls caching | Errors containing personal data or identity-dependent outcomes typically need `no-store` or strict policy |
| `WWW-Authenticate` | Declares auth scheme for `401` | Never include sensitive info in challenges or error descriptions |
| `Retry-After` | Guides retry timing | Value must align with quotas and service health |
| `X-Request-ID` or `traceparent` | Links responses to logs/traces | Never use predictable IDs for authorization or embed personal data |
| `Vary` | Lists headers affecting representation | Configure properly so caches never mix responses across users or tenants |
| `Access-Control-*` | Controls browser cross-origin reading | Never reflect arbitrary `Origin` headers or grant overly broad credentials |

Error responses containing user- or tenant-specific information must not be publicly cached. Inspect caching across CDNs, gateways, reverse proxies, and browsers. `Vary` or `Cache-Control` cannot compensate for flawed cache-key design.

Set accurate `Content-Type` headers and encode outputs appropriately for the format. If an error message includes user-submitted data, prevent generating executable HTML or script content. Never inject error messages directly into HTML pages without context-appropriate escaping.

## 8. Correlation IDs, logging, and monitoring

Clients need a reference ID to report incidents without receiving internal details. Use a request ID or trace ID generated or verified at a trust boundary. If clients are allowed to submit a correlation ID, validate its format, bound its length, and never treat it as identity proof.

Internal logs can record:

- Request ID/trace ID, timestamp, and service/method.
- Normalized HTTP status or internal error code.
- Exception type, originating component, and related dependency.
- Caller identity as an appropriate identifier—never log tokens.
- Latency, retries, timeouts, and circuit-breaker state.
- Validation or authorization failure indicators without storing sensitive payloads.
- Owner, application version, and environment to aid investigation.

Never log full request bodies or headers by default. Redact or strip `Authorization`, `Cookie`, `Set-Cookie`, API keys, passwords, tokens, recovery codes, and unnecessary personal data. Logging systems must enforce access controls, retention windows, and integrity protection.

Useful monitoring signals include:

- Error rates by endpoint, error code, caller, and version.
- Spikes in `401`, `403`, `404`, `422`, or `429`.
- Rising `5xx` errors, timeouts, or upstream failures.
- A caller repeatedly submitting invalid input variants.
- Errors concentrated on a single tenant, account, or resource ID.
- Unusual response body or header sizes.
- Changes in error format, status mapping, or headers after releases.

Monitoring should avoid alert fatigue from normal user mistakes. Combine frequency, endpoint sensitivity, caller context, and time trends to distinguish operational bugs from probing activity.

## 9. Inventorying across API layers

Errors can originate at multiple layers. Record both the originating layer and where responses are transformed.

| Layer | Error Examples | Controls to Review |
|---|---|---|
| CDN/WAF | Blocked requests, rate limits, oversized body | Error templates, headers, caching, and request IDs |
| API gateway | Missing routes, quotas, auth policies | Status mapping, response transformations, and logs |
| Authentication layer | Missing/expired tokens, bad signatures | Challenges, generic messages, anti-enumeration |
| Application | Validation, authorization, business conflicts | Error schemas, exception mapping, returned data |
| Database/cache | Constraints, connections, timeouts | Suppress queries, schemas, hostnames, and credentials |
| Downstream service | Unavailable, timeouts, business errors | Upstream mapping, retries, circuit breakers, correlation |
| Runtime/platform | Resource exhaustion, crashes, startup failures | Generic responses, telemetry, incident playbooks |

A single error can traverse multiple layers. For example, a database timeout may map to `500` in the app, turn into `502` at the gateway, and get replaced with an HTML error page at the CDN. Inventorying must inspect the final response received by clients as well as intermediary logs rather than testing only the backend.

## 10. Prioritizing findings for remediation

| Finding | Potential Impact | Initial Remediation Direction |
|---|---|---|
| Response contains stack traces or internal paths | Exposes implementation and tech stack | Return generic messages; store sanitized exceptions internally |
| Response echoes tokens or secrets | Credential leakage | Strip data from responses, revoke leaked secrets, audit logs |
| Upstream errors forwarded verbatim | Exposes vendor hostnames, schemas, or internals | Normalize errors at application/gateway boundaries |
| Response differences reveal account existence | Assists enumeration | Standardize responses on sensitive flows and rate-limit |
| Personalized error responses publicly cached | Cross-user or cross-tenant data leakage | Fix `Cache-Control`, cache keys, and CDN policies |
| Semantically wrong status codes | Clients mis-retry or ignore errors | Standardize statuses and error code contracts |
| Missing request IDs or correlated logs | Hampers incident triage and tracing | Add correlation IDs and controlled telemetry |
| Logs store tokens or full payloads | Creates secondary secret stores | Redact fields, restrict access, and bound retention |
| `429`/`503` lack proper retry guidance | Retry storms or client breakage | Provide `Retry-After` and bounded backoff guidance |
| Breaking error schema changes | Legacy clients fail to handle errors | Version contracts, run contract tests, communicate changes |

Prioritize by reachability, information sensitivity, number of affected endpoints, chaining potential, and client scope. A `500` leaking stack traces on a public endpoint warrants rapid remediation; a validation error naming only a non-sensitive field may carry lower priority if no other risks exist.

## 11. Scoped testing of error responses

Before testing, confirm APIs, versions, environments, callers, test data, rate limits, and approvers. Prioritize contract tests, staging tests, and read-only config inspections. In production, execute only approved safe requests.

Verification steps may include:

1. Reconcile API docs against actual status codes and error schemas.
2. Send malformed or incomplete test requests in an approved environment.
3. Confirm authn/authz errors do not leak tokens, accounts, or others' data.
4. Check `404`/`403` responses against resource-hiding policies.
5. Check quota and rate-limit errors, including `Retry-After` if used.
6. Simulate dependency timeouts or failures in test environments to inspect upstream mapping.
7. Inspect bodies, headers, caches, and logs for sensitive data.
8. Confirm request IDs resolve to sanitized log entries.
9. Run contract tests with existing clients to confirm compatibility.

Never intentionally exhaust resources, crash dependencies, or send oversized payloads to production without separate approval and bounds. Never use real tokens or real personal data to test error reflection. Record redacted evidence and distinguish reproducible findings from assumptions.

## 12. Example API error response record

The example below describes a validation error for an order-creation API. Values only illustrate inventory structure.

```yaml
api_error_response:
  id: ERR-ORDERS-VALIDATION-001
  service: order-api
  endpoint: POST /v1/orders
  environment: production
  trigger:
    category: request-validation
    condition: invalid-or-missing-field
  response:
    protocol: HTTP
    status: 422
    content_type: application/problem+json
    schema_version: problem-details-v1
    error_code: VALIDATION_FAILED
    client_detail: field-level-safe-message
  information_disclosure:
    stack_trace: prohibited
    internal_hostname: prohibited
    query_or_schema: prohibited
    credentials_and_tokens: prohibited
    sensitive_input_echo: prohibited
  headers:
    cache_control: no-store
    request_id: generated-at-trusted-edge
  operations:
    log_category: validation-failure
    redact_sensitive_fields: true
    correlation: request-id-and-trace-id
  ownership:
    owner_team: commerce-platform
    technical_contact: commerce-oncall
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: api-contract-and-staging-test
    validation_status: owner-confirmed
```

When verifying, confirm status and body match the contract, responses do not echo sensitive values, caches do not store inappropriate content, and request IDs locate sanitized logs. Also test gateway and downstream failure paths to ensure the same endpoint does not emit divergent formats when errors originate in different layers.

## 13. API error response inventory checklist

- [ ] Endpoints, API versions, environments, and error-generating layers are identified.
- [ ] Request, authentication, authorization, business, quota, dependency, and system errors are categorized.
- [ ] Status codes align with HTTP semantics and the API contract.
- [ ] Error codes are stable, machine-readable, and decoupled from prose messages.
- [ ] Bodies follow a consistent schema and accurate content type.
- [ ] Stack traces, paths, hostnames, queries, schemas, and internal configs are suppressed.
- [ ] Tokens, secrets, cookies, and sensitive request data are never echoed.
- [ ] Login/account-recovery flows mitigate enumeration where appropriate.
- [ ] Upstream errors are mapped rather than forwarded verbatim to clients.
- [ ] Retry, timeout, `429`, `503`, and `Retry-After` behaviors are defined.
- [ ] `Cache-Control`, `Vary`, CORS, and `Content-Type` headers are reviewed.
- [ ] Request IDs/trace IDs link responses to internal logs.
- [ ] Logs are redacted, access-controlled, and governed by retention limits.
- [ ] Gateways and backends return contract-consistent errors.
- [ ] Contract tests cover common errors and verify client compatibility.
- [ ] Changes to error schemas, status mappings, and headers follow lifecycle governance.

## Conclusion

API error responses are part of both the communication contract and the attack surface. An inventory must capture root causes, statuses, schemas, headers, disclosed data, retry behaviors, originating layers, and owners. Public responses should give clients just enough actionable guidance, while exception internals and diagnostic data remain in access-controlled logging systems. By standardizing errors across gateways and backends, protecting data in responses and logs, correlating request IDs, and testing compatibility, organizations curb information disclosure and help both clients and operations teams handle failures safely.
