# Input, output, schema, and error response checklist

In the **Deployment Checklist** chapter of the `SECURITY_API_SECURITY` module, an API is ready for production only when inputs are validated, outputs are constrained by permissions, schemas have clear contracts, and errors are returned safely. HTTPS or authentication cannot stop malformed payloads, mass assignment, internal property leaks, resource-exhausting parsers, or error responses exposing stack traces.

This checklist applies to each endpoint and business flow. Identify who calls the endpoint, which objects are operated on, what data may be read or written, which resource limits must apply, and what the client is permitted to know when a request fails. Gateway checks can reduce load and block obviously invalid requests, but services must still validate data and permissions at the business ownership boundary.

## 1. Define the contract for each endpoint

Before checking schemas, maintain an endpoint inventory and versioned request/response contracts. Each endpoint should document:

- HTTP method, route template, API version, and permitted client types.
- Required authentication mechanism, issuer/audience, or workload identity.
- Required function permissions and object/tenant authorization.
- Path parameters, query parameters, headers, and request body.
- Content type, encoding, body size, element count, and depth limits.
- Response schemas per status code, allowed fields, and data classification.
- Error schema, stable error codes, and client retry semantics.
- Rate limits, timeouts, pagination, concurrency, and processing cost.
- Side effects, idempotency, and workflow state transitions.

Do not share a single schema across an entire API if endpoints differ in permissions and data. For example, `GET /accounts/{id}` may return balance to the owner, whereas an administrative endpoint requires audit fields; the two responses should use separate DTOs and policies.

### Sample control matrix

| Area | Question to answer | Pre-deploy evidence |
|---|---|---|
| Input | Which fields and values may callers send? | OpenAPI/schemas, validation rules, and negative tests |
| Authorization | Is the principal allowed to act on this object/tenant? | Policy tests across multiple principals and objects |
| Output | Which fields may the caller see? | Response DTOs/schemas and data classification review |
| Error | Which error codes reach the client without leaking internals? | Error contract tests and log redaction tests |
| Resource limits | Are payloads, lists, files, parsers, and operations bounded? | Boundary tests, rate/concurrency tests |
| Observability | Can requests be traced without logging secrets/PII? | Structured logs, correlation IDs, and dashboards |

## 2. Input validation checklist

### 2.1 Validate all input sources

Inputs are not limited to JSON bodies. Validate data arriving from:

- Path parameters such as `accountId`, `invoiceId`, or `tenantId`.
- Query parameters, filters, sorting, pagination, search expressions, and field selections.
- Client-sent headers, including `Content-Type`, `Accept`, idempotency keys, and custom headers.
- Request bodies, nested objects, arrays, enums, and polymorphic data.
- File uploads, multipart fields, filenames, MIME types, and metadata.
- Webhook/callback payloads, broker messages, and data from other services.
- URLs/hostnames the server will fetch or resource references within payloads.

Never assume data from internal services is trustworthy. Responses from external or internal systems still require schema and business validation before altering state or triggering outbound requests.

### 2.2 Validate syntax, types, and value ranges

For each field, explicitly define:

- Required vs. optional; whether `null` is accepted.
- Data type and format: UUID, timestamp, decimal, enum, email, or identifier.
- Min/max length, numeric range, and precision.
- Maximum elements in arrays, nested object depth, and total payload limits.
- Normalization rules: Unicode, whitespace, casing, and canonical representation.
- Server-enforced defaults; never let clients dictate security defaults.

For example, `amount` must be an exact decimal within business bounds; `pageSize` must have an upper cap; `status` must accept only published enums. Successful parsing does not equate to valid data: negative numbers, excessive amounts, or invalid state transitions must still be rejected.

### 2.3 Block mass assignment and server-owned fields

Never bind request bodies directly into JPA entities or domain objects containing sensitive properties. Fields such as the following must normally be determined or guarded by the server:

- `id`, `ownerId`, `tenantId`, `createdBy`, `approvedBy`.
- `role`, `permissions`, `isAdmin`, `accountStatus`.
- `price`, `balance`, `riskLevel`, `verifiedAt`.
- `paymentStatus`, `settlementState`, `auditMetadata`.

Use request DTOs containing only caller-writable fields, then map explicitly to command/domain models. Choose a consistent policy for disallowed fields: reject under a closed schema or ignore under a published extensible contract. Never silently apply sensitive fields simply because a binder recognizes property names.

Safer DTO example:

```java
public record CreateTransferRequest(
    @NotNull UUID sourceAccountId,
    @NotNull UUID destinationAccountId,
    @NotNull @DecimalMin("0.01") @Digits(integer = 12, fraction = 2)
    BigDecimal amount,
    @NotBlank @Pattern(regexp = "VND|USD") String currency
) {}
```

The server derives owner and tenant from the verified principal, verifies permission on the source account, and then creates the transfer. Do not add `ownerId`, `tenantId`, or `status` to the DTO merely for client convenience.

### 2.4 Validate business rules and authorization independently

Schema validation answers whether data has the right shape and range. Business validation checks business preconditions; authorization checks whether the principal may perform the action. None of these steps replace the others.

For example, when creating a transfer:

1. Validate `amount`, `currency`, UUIDs, and idempotency key.
2. Authenticate principal and verify `transfer:create` permission.
3. Verify the source account belongs to the tenant and the principal has rights to use it.
4. Verify account status, limits, balance, and transaction state.
5. Persist transaction/outbox atomically and idempotently.

Do not mask all authorization failures under a generic schema error if doing so breaks required auditing. At the same time, responses may return `404` instead of `403` when policy requires concealing object existence; this choice must align with the contract and must not replace internal audit logging.

### 2.5 Validate Content-Type, encoding, and parsers

- Accept only published media types for the endpoint, such as `application/json` or specific multipart types.
- Return `415 Unsupported Media Type` when media types are unsupported per contract.
- Validate charset/encoding and reject malformed encodings instead of guessing across multiple encodings.
- Enforce body size limits at both the gateway and application; do not rely solely on `Content-Length`, which may be absent or inaccurate.
- Limit JSON nesting depth, string/number sizes, object/array counts, and parse time.
- For XML, disable DTDs and external entities to prevent XXE.
- Disable broad polymorphic deserialization/default typing for untrusted data.
- Limit multipart part count, file size, total size, upload duration, and extraction.

If an endpoint supports compressed requests, also limit the decompressed size to prevent high-ratio decompression bombs. Parsers must enforce resource limits, and parse errors must never leak stack traces.

### 2.6 Validate URLs and resource references to prevent SSRF

When inputs contain URLs, callback addresses, image URLs, or hostnames the server will access:

- Prefer allowlisting hostnames/protocols/ports per registered integrations.
- Allow only required schemes, typically HTTPS; reject user-info and malformed URLs.
- Inspect DNS resolution and target IPs, blocking loopback, private, link-local, multicast, and metadata services per network policy.
- Re-validate redirects; never follow redirects to out-of-policy hosts/IPs.
- Prevent DNS rebinding by pinning/validating the connected IP and enforcing egress controls.
- Set timeouts, response size limits, and content-type allowlists.

Valid URL syntax does not prove the destination is safe. Runtime network egress policies are needed to limit blast radius if application-level validation is bypassed.

### 2.7 Resource limits and abuse prevention

Each endpoint requires limits matched to its cost:

- Body size, header size, array length, and nesting depth.
- `pageSize`, offset, filter count, sort fields, and query complexity.
- Request timeouts, downstream timeouts, and overall deadlines.
- Rate limits by IP, identity, tenant, and route.
- Concurrency caps for CPU/DB-heavy or background operations.
- File upload sizes, archive entry counts, decompressed sizes, and parser execution time.
- Batch sizes, manipulated object counts, and side effects per request.

Do not let clients supply arbitrary filter/sort fields that turn the API into an unbounded query engine. Use field allowlists and parameterized queries; never concatenate SQL, shell commands, or expressions from user input.

## 3. Output validation checklist

### 3.1 Use response DTOs and field allowlists

Never return JPA entities, ORM objects, or internal domain objects directly. Serialize dedicated response DTOs tailored to the endpoint and caller role, including only approved fields.

Pay special attention to:

- Secrets, tokens, credential references, or internal key material.
- Password hashes, recovery codes, MFA seeds, and session metadata.
- Internal notes, fraud scores, moderation states, or risk signals.
- Tenant IDs, owner IDs, or relationships unnecessary for the caller.
- Database IDs, internal paths, stack details, and configuration metadata.
- Fields intended solely for admin/support or internal services.

Hiding fields in the frontend UI is not protection. If the API emits a field in JSON, callers can read it via devtools or an HTTP client.

### 3.2 Constrain output by principal, object, and tenant

Responses must reflect server-side authorization decisions. Verify:

- Does the object belong to a tenant/owner the principal may view?
- Does the caller have permission for each sensitive field or data category?
- Do list/search/export queries filter by tenant at the data access layer?
- Are nested objects, attachments, signed URLs, and related resources independently checked?
- Can bulk responses include objects from other tenants due to missing filters?
- Are caches segregated by principal/tenant and permissions?

Do not check permissions only on detail endpoints while assuming list, count, autocomplete, export, or download endpoints are safe. Every access path to the same data requires matching policies.

### 3.3 Output schema and data minimization

Define response schemas per status code and role. Verify:

- Required fields, data types, enums, and formats.
- Sensitive fields appear only when policy permits.
- No internal properties leak from automatic serialization.
- Collections enforce pagination and total element limits.
- Timestamp/timezone and decimal representations are consistent.
- Excess data is not returned merely because entities have eager-loaded relationships.
- No cross-tenant data leaks into nested/list/export responses.

For personal data, return only fields necessary for the endpoint's purpose. Use masking or tokenized references when full values are unnecessary. Output filtering does not replace data access authorization; both must be applied.

### 3.4 Caching and response headers

For user-, tenant-, or permission-dependent responses, configure caching appropriately such as `Cache-Control: private` or `no-store` depending on sensitivity. Never let shared caches store private responses and serve them to other principals. If responses vary by `Origin`, use `Vary: Origin`; if dependent on authentication context, do not assume a simple `Vary` suffices to isolate all caches.

Check CDNs, reverse proxies, gateways, browser caches, and application caches. Cache keys must include required context, or shared caching must be disabled for private data. When roles/permissions are revoked, define invalidation so stale responses are no longer served.

## 4. Schema and API contract checklist

### 4.1 OpenAPI/JSON Schema is a contract, not complete runtime security

Schemas publish types, fields, required properties, enums, formats, and responses. However, a valid schema cannot prove the caller has rights on an object or that a business state transition is permitted.

Before deployment:

- OpenAPI accurately reflects paths, methods, parameters, requests/responses, and error statuses.
- Request schemas define appropriate `required`, types, lengths, ranges, enums, and collection limits.
- Response schemas do not advertise internal fields or out-of-purpose sensitive data.
- Security schemes describe authentication mechanisms, while permission/tenant policies are tested separately.
- Schema references, discriminators, and polymorphic subtypes are strictly bounded.
- Schema versioning and API versioning compatibility rules are documented.
- CI checks breaking changes and contract diffs before merging.

Note: how validators evaluate JSON Schema `format` depends on dialect and library settings; never assume `format: email`, `uri`, or `date-time` is automatically enforced as a validation assertion. Enable strict format validation or validate explicitly.

### 4.2 Unknown fields and backward compatibility

Choose a clear policy for unrecognized fields:

- Closed schemas reject unknown fields—useful on command/write endpoints to catch malformed clients or mass assignment attempts.
- Open schemas ignore new fields to support additive evolution, while ensuring unknown fields are never bound into internal models.
- Avoid a single blanket policy when endpoints have differing compatibility requirements.

When adding response fields, verify whether older clients parse strictly. When removing/changing request fields, plan versioning/deprecation. Test schema validation with old payloads, new payloads, and invalid payloads.

### 4.3 Contract alignment between gateway and service

Even if the gateway validates requests, services must protect their domain boundaries. Gateways may bypass or lag behind new schema versions; internal requests may call backends directly; message consumers bypass HTTP gateways. Enforce schema validation in the owning service or consumer boundary.

Do not assume gateway response transformations are always safe. Verify header forwarding, body transformations, path rewrites, duplicate parameters, and how the gateway handles `Content-Length`, transfer encoding, and content types.

## 5. Error response checklist

### 5.1 Use a stable error contract

Error responses are part of the API contract. Consider `application/problem+json` per RFC 9457 to standardize `type`, `title`, `status`, `detail`, and `instance`, adding machine-readable error codes as extension fields.

Example:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "detail": "One or more request fields are invalid.",
  "instance": "/api/transfers",
  "errors": [
    {
      "field": "amount",
      "code": "OUT_OF_RANGE"
    }
  ],
  "requestId": "req_01J9Z8D5H4J4W0X7"
}
```

This example returns only field names and standardized error codes, never echoing input values that may contain PII or secrets. `detail` must be safe to show clients; technical diagnostic details belong in access-controlled logs.

### 5.2 Choose consistent status codes

| Status | Common usage | Security considerations |
|---|---|---|
| `400 Bad Request` | Invalid request syntax or structure | Do not return parser stack traces or byte offsets containing sensitive data |
| `401 Unauthorized` | Missing or invalid credentials | Use `WWW-Authenticate` where appropriate; do not disclose specific account/secret details |
| `403 Forbidden` | Authenticated but insufficient permissions | May use `404` if policy requires concealing object existence |
| `404 Not Found` | Resource missing or concealed by policy | Response must not aid ID/tenant probing |
| `409 Conflict` | State, version, or idempotency conflict | Expose only enough state for client handling |
| `413 Content Too Large` | Request body/file exceeds limit | Enforced before parsers consume excessive resources |
| `415 Unsupported Media Type` | Content type not supported | Do not arbitrarily attempt parsing under another format |
| `422 Unprocessable Content` | Syntactically valid but violates validation/business rules | Stable error codes, no echoing sensitive data |
| `429 Too Many Requests` | Rate limit/quota exceeded per policy | Include `Retry-After` when retry window is known |
| `500 Internal Server Error` | Unexpected server error | Return generic message and request ID only |
| `502/503/504` | Dependency/gateway failure or timeout | Never leak internal hostnames, credentials, or topology |

Specific status codes must remain consistent with the active contract. Never use `200 OK` for business errors or `500` for every failure type to blur distinctions; clients rely on accurate statuses for retry handling and display.

### 5.3 Prevent information leakage via error details

Never return:

- Stack traces, class names, packages, file paths, or line numbers.
- SQL queries, database schemas/tables, connection strings, or internal hosts.
- Tokens, cookies, API keys, secrets, signing keys, or credential provider responses.
- Full request/response bodies, PII, or other tenants' object data.
- Policy expressions, role mappings, or internal rules that aid privilege probing.
- Unfiltered exception messages returned by dependencies or parsers.

Use centralized exception mapping to translate internal errors into stable error codes. Never let individual controllers construct ad-hoc error responses, which risks one endpoint accidentally exposing exception messages while others hide them.

### 5.4 Avoid creating attacker oracles

Overly detailed response differences can help attackers enumerate accounts, tokens, object IDs, or internal states. For login/password reset, avoid disclosing whether an email exists. For sensitive objects, consider returning `404` for both nonexistent objects and unauthorized objects, while internal audits still record the true reason code.

Not all responses need to be identical; balance client handling, usability, and enumeration risk. If response timing also discloses state, evaluate timing side channels on sensitive endpoints.

## 6. Spring example: validation and error mapping

The controller receives a request DTO and triggers Bean Validation:

```java
@RestController
@RequestMapping("/api/transfers")
class TransferController {
    private final TransferService transferService;

    TransferController(TransferService transferService) {
        this.transferService = transferService;
    }

    @PostMapping
    ResponseEntity<TransferResponse> create(
            @Valid @RequestBody CreateTransferRequest request,
            @AuthenticationPrincipal ApiPrincipal principal) {
        TransferResponse response = transferService.create(principal, request);
        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
```

The service continues checking authorization and business rules; Bean Validation does not replace those two steps. The response uses a dedicated DTO to avoid serializing entities.

With Spring Framework 6+, `ProblemDetail` can be used in the exception handler:

```java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException ex,
            HttpServletRequest request) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.UNPROCESSABLE_ENTITY);
        problem.setTitle("Request validation failed");
        problem.setDetail("One or more request fields are invalid.");
        problem.setType(URI.create(
            "https://api.example.com/problems/validation-error"));
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty("requestId", safeRequestId(request));
        problem.setProperty("errors", ex.getBindingResult().getFieldErrors().stream()
            .map(error -> Map.of(
                "field", safeFieldName(error.getField()),
                "code", "INVALID_VALUE"))
            .toList());
        return ResponseEntity.unprocessableEntity().body(problem);
    }
}
```

This is a skeleton example; add imports and adapt to your Spring version. Never put `error.getRejectedValue()` or `ex.getMessage()` into responses because rejected values can contain PII, tokens, or attacker-controlled payloads. `safeRequestId` must come from a validated internal correlation context rather than reflecting an arbitrary header.

In production, handlers must cover authentication failures, access denied, not found, conflict, rate limits, and unexpected exceptions. Internal logs should capture error codes, sanitized exception classes, request/trace IDs, and service name—never raw bodies or secrets.

## 7. Pre-deployment testing checklist

### 7.1 Positive and negative input tests

- Minimal and full valid payloads are accepted.
- Missing required fields, `null`, wrong types, unknown enums, and malformed formats are rejected.
- Exact boundary values are accepted; out-of-range min/max values are rejected.
- Overly long strings, deep nesting, and oversized arrays are bounded.
- Duplicate JSON keys, malformed encodings, and unsupported content types obey parser policy.
- Unknown fields and server-owned fields cannot cause mass assignment.
- Query filters/sorts cannot inject arbitrary SQL or expressions.
- Disallowed URLs/hostnames, redirects, and private IPs are blocked per SSRF policy.
- File uploads/archives enforce size, type, and decompression limits.

### 7.2 Authorization and output tests

- Principals without permission are rejected.
- Same-tenant non-owners are rejected when policy requires ownership.
- Tenant A cannot read/modify Tenant B's objects.
- List, search, nested resources, batch, export, and download enforce identical boundaries.
- Responses contain no password hashes, tokens, internal notes, or admin-only fields.
- Role/permission changes propagate to caches and responses within defined timelines.
- Nonexistent and concealed objects do not create unintended oracles.

### 7.3 Error response tests

- Every error returns stable status and error codes per contract.
- `401` and `403` are distinguished semantically; `404` concealment is consistent where applied.
- Validation errors never echo sensitive rejected values.
- Unexpected exceptions never return stack traces, SQL, internal hosts, or class paths.
- Dependency timeouts leak no URLs/credentials and return appropriate statuses.
- `429` includes `Retry-After` when applicable; clients are not instructed to retry unrecoverable errors.
- Error responses include a request ID for troubleshooting without directly echoing caller-controlled IDs.

### 7.4 Contract, fuzzing, and regression

- OpenAPI linting and schema validation run in CI.
- Breaking changes are detected before merging.
- Contract tests across gateway, service, and consumers are up to date.
- Fuzz/property-based tests target parsers, boundaries, Unicode, nested structures, and enums.
- Regression tests exist for previously discovered bugs.
- Concurrency, body limits, pagination, timeouts, and rate limits are tested.
- Side-effect verification: rejected requests produce no database changes, messages, payments, or notifications.

## 8. Deployment and operations checklist

### Before deployment

- [ ] Endpoint inventory and OpenAPI contract are reviewed.
- [ ] Authentication, function-level, and object-level authorization are documented/tested.
- [ ] Request DTOs are separated from entities; server-owned fields cannot be overwritten.
- [ ] Validation covers types, required fields, ranges, lengths, enums, and business rules.
- [ ] Content types, encodings, body sizes, parser depths, and upload limits are configured.
- [ ] URL/outbound references enforce SSRF allowlists and egress policies.
- [ ] Response DTOs include only fields allowed for principal/object/tenant.
- [ ] Pagination, query complexity, rate limits, timeouts, and concurrency are bounded.
- [ ] Error schemas/status codes are stable and leak no internals.
- [ ] CI runs OpenAPI linting, schema/contract tests, negative security tests, and regression tests.

### After deployment

- [ ] Smoke tests run through gateway/ingress and actual backend access paths.
- [ ] Verify status codes, response schemas, and cache headers on both success and error responses.
- [ ] Test different principals on the same object and objects belonging to another tenant.
- [ ] Confirm rejected requests produce zero side effects.
- [ ] Monitor rates of `400`, `401`, `403`, `404`, `413`, `415`, `422`, `429`, and `5xx` per route template.
- [ ] Logs/traces carry request IDs without tokens, raw bodies, or out-of-policy PII.
- [ ] Alerts exist for validation spikes, anomalous authorization denials, oversized payloads, and parser/resource exhaustion.
- [ ] Rollback/feature flags and owners are ready if contracts or validation cause widespread client failures.

### Lifecycle maintenance

- [ ] Schemas and error contracts have versions, owners, and compatibility policies.
- [ ] Field/enum/status changes are reviewed for client impact.
- [ ] Deprecations/migrations have schedules and telemetry for legacy clients.
- [ ] Tests are updated whenever endpoints, sensitive fields, or new workflows are added.
- [ ] Redaction, retention, and log access rules are reviewed periodically.
- [ ] Drift between OpenAPI, gateway, runtime validators, and code is detected automatically.

## 9. Signs of unready production status

Do not release if any of the following critical issues remain:

- Request bodies bind directly into entities holding privilege or tenant fields.
- Object read/write endpoints check roles without checking ownership/tenant.
- Outputs return raw entities or serializers capable of leaking internal properties.
- Body sizes, pagination, nesting depths, or uploads lack limits.
- Caller-supplied URLs are fetched by the server without SSRF controls.
- Error responses return stack traces, SQL, credentials, or sensitive rejected values.
- Gateway validates inputs while backend/consumer boundaries lack validation.
- No tests prove denied requests produce zero side effects.
- Error logs contain raw tokens, cookies, request bodies, or cross-tenant data.

## 10. Handover evidence for operations

Every release should retain a traceable evidence bundle:

- OpenAPI/schema version and commit/release ID.
- Lint, contract test, schema test, and security test results.
- List of modified endpoints/routes and associated data classifications.
- Policy versions for authentication/authorization and resource limit configurations.
- Verified sample success/error responses containing no production data.
- Post-deployment smoke test results and verification correlation IDs.
- Owner, rollback plan, feature flags, and client incompatibility handling.
- Active exceptions, approvers, and expiration dates.

Do not include secrets, production payloads, or PII in handover artifacts. Evidence must suffice to prove controls were verified without creating extra copies of sensitive data.

Input validation, output filtering, schema contracts, and error responses form parts of a single API boundary. When each endpoint uses explicit DTOs, enforces object/tenant permissions, bounds resources, allowlists responses, and emits safe errors, the system reduces mass assignment, data leakage, parser abuse, and internal information disclosure. Mark ready for production only when both configurations and test evidence exist for success, failure, and side-effect paths.
