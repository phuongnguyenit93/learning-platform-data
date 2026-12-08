# Schema validation, output filtering, and error handling

A secure API must control data in both directions. On incoming requests, the server must verify that payloads match the contract, have valid types, respect bounds, and fit business rules. Before outgoing responses are sent, the server must return only fields the caller is permitted to see. When errors occur, the API must respond according to a stable error contract without leaking stack traces, SQL statements, secrets, internal hostnames, or the existence of resources the caller is not allowed to know about.

These three control groups reinforce each other without replacing one another:

- **Schema validation** verifies input/output structure and bounds against the contract.
- **Output filtering** determines which fields and records may appear in the response based on principal, tenant, and business context.
- **Error handling** translates failures into safe, consistent, and operable responses.

In an API security reference architecture, controls must be applied at the right boundaries: the gateway can validate protocols, body sizes, and partial schemas; the application authenticates and enforces business checks; the service enforces object/property authorization; the response mapper emits only permitted DTOs; and the error handler standardizes errors at the HTTP boundary.

## 1. Request and response processing architecture

A reference flow can be organized as follows:

~~~mermaid
flowchart TD
    A[Client request] --> B[Gateway: protocol, size, route limits]
    B --> C[Parse and schema validation]
    C --> D[Authentication]
    D --> E[Function authorization]
    E --> F[Business validation]
    F --> G[Scoped resource lookup]
    G --> H[Object/property authorization]
    H --> I[Business operation]
    I --> J[Output projection and filtering]
    J --> K[Response serialization]
    K --> L[Client response]
    C --> X[Central error mapping]
    D --> X
    E --> X
    F --> X
    G --> X
    H --> X
    I --> X
    J --> X
    X --> L
~~~

The exact ordering can vary by framework and anti-enumeration requirements. For instance, some endpoints must check authentication before reading large bodies; others need scoped lookups so they never confirm resources outside the tenant. However, all side effects must occur after mandatory checks, and every successful response must pass through the output contract.

| Component | Primary responsibility | Should not be solely entrusted with |
|---|---|---|
| API gateway | Body/header limits, route/method checks, content types, coarse rate limits | Object authorization and business validation |
| Parser/schema validator | Syntax, types, required fields, ranges, and structure | Resource ownership or user permissions |
| Authentication | Identifying the principal/client/workload | Deciding all readable fields |
| Authorization | Function, object, property, and tenant scope checks | Replacing data validation |
| Domain/service layer | Invariants and state transitions | Directly trusting unvalidated DTOs |
| Output mapper | Projecting data into permitted response DTOs | Directly serializing entities/database rows |
| Error handler | Standardizing status codes, error codes, and correlation IDs | Returning internal exceptions to clients |

## 2. Distinguishing schema validation from business validation

Schema validation checks whether a request conforms to the structural shape published by the API. Business validation checks whether that data is valid in the current state of the system.

Example order-creation request:

~~~json
{
  "customerReference": "cus-1042",
  "items": [
    {
      "productId": "prd-7",
      "quantity": 2
    }
  ],
  "currency": "VND"
}
~~~

Schema validation can verify:

- `customerReference` is a string within length bounds.
- `items` is an array with at least one element.
- `productId` matches the expected format.
- `quantity` is an integer within the allowed range.
- `currency` is in the supported enum.
- No fields exceed size or nesting limits.

Business validation must verify:

- The customer belongs to the principal's tenant or the principal has a valid relationship.
- The product is currently active for sale and orderable.
- Prices are retrieved from a trusted server source rather than accepted from the client.
- Quantities do not exceed inventory or purchase limits.
- The tenant is permitted to use this currency.
- The current workflow state allows creating an order.

A valid schema does not mean a request is authorized. A payload can fully conform to JSON Schema while still trying to swap tenants, manipulate prices, or perform an unauthorized operation.

### 2.1. Validation is not authorization

Do not use rules like "`tenantId` must be a valid UUID" in place of verifying the caller has permission on that tenant. Correct formatting only proves syntactic validity.

Similarly, a role field might match an enum even though the client has no authority to set its own role. Never bind system fields such as `tenantId`, `ownerId`, `role`, `status`, `approvedBy`, or `internalFlags` directly from request DTOs to entities.

## 3. Building an API schema contract

The schema is a contract between client, gateway, and backend. It can be described with OpenAPI/JSON Schema, protobuf, or a protocol-appropriate contract. Contracts must be versioned and checked in CI so clients and servers do not interpret payloads differently.

An illustrative request schema:

~~~yaml
type: object
additionalProperties: false
required:
  - customerReference
  - items
  - currency
properties:
  customerReference:
    type: string
    minLength: 1
    maxLength: 80
  items:
    type: array
    minItems: 1
    maxItems: 50
    items:
      type: object
      additionalProperties: false
      required: [productId, quantity]
      properties:
        productId:
          type: string
          pattern: '^[A-Za-z0-9_-]{1,64}$'
        quantity:
          type: integer
          minimum: 1
          maximum: 100
  currency:
    type: string
    enum: [VND, USD]
~~~

This is an example contract; exact syntax must match the JSON Schema/OpenAPI version used by the project.

### 3.1. Unknown fields and forward compatibility

For sensitive endpoints, rejecting unknown fields helps catch client mistakes and reduces mass assignment risks. However, the policy must be explicitly defined per version:

- Request schemas can set `additionalProperties: false` for strict contracts.
- If forward compatibility is required, permit only namespaced extension fields with clear rules.
- Never silently bind unknown fields into entities.
- Unknown fields must never alter permissions, tenant, owner, or state.
- New versions must be rolled out under a contract and migration plan.

Do not enable "ignore all unknown fields" and assume data is safe. Nor should existing field semantics change across versions without an explicit contract.

### 3.2. Structural and resource limits

Schemas need explicit limits for:

- Body size before parsing.
- String lengths and property counts.
- Array element counts and object nesting depth.
- Query parameter counts and header lengths.
- Pagination size, batch size, and filter counts.
- Regex/patterns that could trigger ReDoS.
- Multipart part counts, file sizes, and decompressed sizes.

Limits must be enforced at both the gateway and the application as appropriate. Do not rely solely on a schema validator after an entire huge body has already been buffered into memory.

### 3.3. Duplicate keys and parser differentials

Some JSON parsers handle duplicate keys by taking the first value, while others take the last value. If the gateway, validator, and object mapper disagree, the same request could be validated against one value and executed against another.

Example:

~~~json
{
  "tenantId": "tenant-A",
  "tenantId": "tenant-B"
}
~~~

For sensitive fields or ambiguous inputs, reject duplicate keys or canonicalize once at the trust boundary. Test identical payloads across gateway and backend to catch differences in decoding, Unicode normalization, query parameters, and header parsing.

## 4. Layered validation

Do not lump all validation into a single controller annotation. Each layer checks what it has sufficient context to verify.

| Layer | Checks | Example |
|---|---|---|
| Edge/protocol | Method, content type, body/header size, encoding | Reject bodies over 1 MB |
| Syntax/parser | JSON/XML/protobuf parsing | Reject malformed JSON |
| Schema/DTO | Required, type, format, range, enum | `quantity` from 1 to 100 |
| Authentication | Token/session/workload credentials | Issuer, audience, signature, expiry |
| Function authorization | Permission to invoke action | `orders:create` |
| Resource lookup | Tenant/owner scope | Look up order in current tenant |
| Object/property authorization | Relationships and accessible fields | Only owner or support role can view |
| Domain/business | Invariants and state transitions | Cannot cancel shipped orders |
| Persistence boundary | Constraints and transactions | Unique keys, foreign keys, row-level security |

### 4.1. Fail closed when validation is uncertain

If the parser cannot understand a payload, the schema version is unsupported, or a critical validation service is unavailable, do not accept the request automatically. Return a contract-compliant error and perform no side effects.

For dependencies used to verify permissions or security validity, never fall back to "allow" when the dependency times out. Fallbacks must align with the threat model and never weaken authorization.

### 4.2. Never trust data validated only by the frontend

Client-side validation only improves UX. Attackers can send raw HTTP requests directly or tamper with requests. The server must always parse, validate, and authorize independently.

## 5. Validation example in Spring Boot

In Spring Boot 3, Bean Validation uses the `jakarta.validation` namespace. DTOs should contain only client-supplied fields; server-managed fields are derived from the principal or domain state.

~~~java
public record CreateOrderRequest(
    @NotBlank
    @Size(max = 80)
    String customerReference,

    @NotEmpty
    @Size(max = 50)
    List<@Valid CreateOrderItemRequest> items,

    @NotNull
    CurrencyCode currency
) {}

public record CreateOrderItemRequest(
    @NotBlank
    @Pattern(regexp = "^[A-Za-z0-9_-]{1,64}$")
    String productId,

    @NotNull
    @Min(1)
    @Max(100)
    Integer quantity
) {}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderApplicationService orderService;

    public OrderController(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal ApiPrincipal principal) {

        OrderResponse response = orderService.create(request, principal);
        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
~~~

The service must still enforce permissions and business rules:

~~~java
@Transactional
public OrderResponse create(
        CreateOrderRequest request,
        ApiPrincipal principal) {

    TenantId tenantId = principal.requireTenantId();
    authorization.require(principal, "orders:create", tenantId);

    Customer customer = customerRepository
            .findByReferenceAndTenantId(request.customerReference(), tenantId)
            .orElseThrow(ResourceNotFoundException::new);

    List<ValidatedOrderItem> items =
            productPolicy.validatePurchasableItems(request.items(), tenantId);

    Order order = orderFactory.create(
            tenantId,
            customer,
            items,
            request.currency());

    return orderMapper.toResponse(order, principal);
}
~~~

This snippet is an architectural pattern. Types such as `ApiPrincipal`, `TenantId`, authorization, and mapper must be implemented for the application. Never take the tenant from the request body and never trust client-submitted order totals.

## 6. Output filtering: return only permitted data

Output filtering determines which fields and records may appear in the response. It is an independent control from input validation.

An entity might contain:

~~~java
class UserEntity {
    UUID id;
    String email;
    String displayName;
    String passwordHash;
    String mfaSecret;
    String recoveryCodeHash;
    String internalRiskScore;
    UUID tenantId;
    boolean locked;
}
~~~

If a controller serializes the entity directly, newly added fields in the future can accidentally leak into API responses. Use response DTO allowlists containing only fields intended for disclosure.

~~~java
public record UserProfileResponse(
    UUID id,
    String displayName,
    String maskedEmail
) {}
~~~

DTO allowlists reduce overexposure risk, but authorization is still required. A user may be permitted to view basic profile details without seeing the full email; a support role may have different permissions; a tenant admin may view only users inside their own tenant.

### 6.1. Output filtering by principal and property

Responses can be segmented by use case:

| Caller/context | Permitted fields |
|---|---|
| User viewing their own profile | `displayName`, verified email per policy, preferences |
| User viewing another user's profile | `displayName` and public details |
| Tenant admin | Tenant administrative fields, excluding authentication secrets |
| Support operator | Needed support fields, with auditing and masking |
| Public client | Only published public fields |

Never return password hashes, MFA seeds, recovery codes, API secrets, signing keys, or internal risk flags in public DTOs.

### 6.2. Field-level authorization

Some fields may be returned only if the caller holds a specific permission. Create separate projections or policy-aware mappers. Avoid using reflection to serialize all fields and trying to strip sensitive ones at the end.

~~~java
public UserAdminResponse toAdminResponse(UserEntity user, ApiPrincipal actor) {
    authorization.requireCanViewUserAdminFields(actor, user);

    return new UserAdminResponse(
            user.id(),
            user.displayName(),
            user.email(),
            user.locked());
}
~~~

If the caller lacks permission to view the email, the safe choice is a different DTO or a masked value per contract. Never include the field in the response and hope the frontend hides it.

### 6.3. Collections and pagination

Output filtering must happen before computing totals, facets, aggregates, or pagination metadata. If the database counts all resources and only filters returned items, `total` can reveal the count of out-of-tenant data.

Similarly, exports/reports/searches must apply the same tenant and object policies. Never treat export endpoints as secondary paths less critical than single-resource read endpoints.

## 7. Error handling is part of the security boundary

Error responses must give clients enough information to recover and support users, without revealing implementation details.

Never return directly:

- Stack traces, internal class names, or package names.
- SQL queries, table/column names, or database error details.
- Internal hostnames, IPs, ports, filesystem paths, or cloud resource IDs.
- Access tokens, API keys, cookies, secrets, or request signing material.
- Sensitive request/response contents.
- Details of resources or tenants the caller is not permitted to know about.
- Exception messages from dependencies if they contain URLs, headers, or credentials.

Instead, return a stable error code, a general message, an appropriate status code, and a correlation ID to support investigation.

## 8. Standardizing error responses with Problem Details

RFC 9457 defines Problem Details for HTTP APIs. Responses can use the `application/problem+json` media type:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Invalid request",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "correlationId": "req-7f3a",
  "invalidParams": [
    {
      "name": "items[0].quantity",
      "reason": "must be greater than or equal to 1"
    }
  ]
}
~~~

Extension fields such as `code`, `correlationId`, and `invalidParams` must be defined in the API contract. Do not echo rejected values or sensitive data in `invalidParams`. On endpoints that must conceal resource existence, ensure error codes or details do not distinguish "resource exists but is forbidden" from "resource does not exist".

### 8.1. Status codes by error type

| HTTP status | Common meaning | Example |
|---|---|---|
| 400 | Invalid request syntax/parameters | Malformed JSON, invalid query format |
| 401 | Missing or invalid credentials | Expired token or invalid signature |
| 403 | Authenticated but missing function permission | Missing `orders:cancel` |
| 404 | Resource does not exist or concealed per policy | Out-of-tenant resource when existence concealment applies |
| 405 | Method not supported | Endpoint has no DELETE |
| 409 | State or idempotency conflict | Order already processed |
| 413 | Payload too large | Body exceeds limit |
| 415 | Unsupported media type | Unaccepted `Content-Type` |
| 422 | Syntactically valid but unprocessable per contract | Semantically invalid field combination |
| 429 | Caller exceeded rate limit | Per-user/tenant quota |
| 500 | Unexpected internal error | Bug or invariant violation |
| 502 | Gateway received invalid response from upstream | Upstream protocol error |
| 503 | Service temporarily unavailable | Open circuit breaker or exhausted capacity |
| 504 | Timeout waiting on upstream | Dependency exceeded timeout budget |

Specific status codes must follow the API contract and framework semantics. Never return 500 for every validation error; never return 200 with an embedded error object unless the API contract explicitly specifies that convention.

### 8.2. 403 vs. 404 in object authorization

403 can be used for missing function permissions on an endpoint, while 404 can conceal resources outside the permitted scope. When choosing concealment, responses for nonexistent and concealed resources must match across status, body, headers, and caching behavior per threat model.

Never perform side effects and then return 404. Scoped lookup and object authorization must execute before reading/writing sensitive data.

## 9. Centralized error mapping in Spring Boot

Spring Boot 3 supports `ProblemDetail` and `@RestControllerAdvice`. Categorized exceptions can be mapped into a single unified contract.

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException ex) {

        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setType(URI.create(
                "https://api.example.test/problems/validation-failed"));
        problem.setTitle("Invalid request");
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty(
                "invalidParams",
                ex.getBindingResult().getFieldErrors().stream()
                        .limit(20)
                        .map(error -> Map.of(
                                "name", safeFieldName(error.getField()),
                                "reason", safeValidationCode(error)))
                        .toList());

        return ResponseEntity.badRequest().body(problem);
    }

    @ExceptionHandler(ResourceNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound() {
        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setTitle("Resource not found");
        problem.setProperty("code", "RESOURCE_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> handleUnexpected(Exception exception) {
        String correlationId = RequestCorrelation.currentId();

        log.error("Unhandled API failure, correlationId={}", correlationId,
                exception);

        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        problem.setTitle("An unexpected error occurred");
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("correlationId", correlationId);

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(problem);
    }

    private String safeFieldName(String field) {
        if (field == null || field.length() > 100) return "unknown";
        return field.replaceAll("[^A-Za-z0-9_.\\[\\]-]", "_");
    }

    private String safeValidationCode(FieldError error) {
        return switch (error.getCode() == null ? "" : error.getCode()) {
            case "NotBlank", "NotNull", "NotEmpty" -> "REQUIRED_VALUE";
            case "Size" -> "INVALID_LENGTH";
            case "Min", "Max", "DecimalMin", "DecimalMax" -> "OUT_OF_RANGE";
            case "Pattern" -> "INVALID_FORMAT";
            default -> "INVALID_VALUE";
        };
    }
}
~~~

Adapt the example to the application's exception taxonomy. Do not log exceptions containing credentials or sensitive payloads unless the logging pipeline performs redaction. Production systems need dedicated handlers for authentication, access denied, rate limiting, dependency timeouts, and domain conflicts.

### 9.1. Do not let exception handlers swallow security errors

A catch-all handler can accidentally turn an authorization failure into a 500 or return 200. Define explicit handler precedence and test key exceptions. Never catch all exceptions and return a success response or default fallback.

## 10. Logging and correlation for errors

Public error responses and internal logs serve different levels of detail:

| Information | Client response | Internal log/audit |
|---|---|---|
| Stable error code | Yes | Yes |
| HTTP status | Yes | Yes |
| Correlation ID | Yes | Yes |
| Stack trace | No | Controlled, when needed |
| SQL/internal host | No | Only when needed and protected |
| Principal/tenant reference | Restricted per contract | Can be pseudonymized |
| Secrets/tokens | No | Never log |
| Rejected values | Generally no | Never log if sensitive |
| Authorization decision | Generic message | Detailed audit event per policy |

Logs should record route templates, methods, policy versions, verified principal/tenant references, and error codes. Never log raw query strings, Authorization headers, or full bodies. Correlation IDs assist log lookup, but they are not credentials and must never be used as proof of identity.

## 11. Reference pattern for schema evolution

Schemas evolve over time. Changes can be compatible or breaking:

- Adding optional fields can be compatible if servers/clients handle unknown fields properly.
- Adding required fields commonly breaks older clients.
- Changing types, enum semantics, or ranges can cause older requests to be rejected.
- Removing fields or changing field meanings can break consumers.
- Tightening validation can block payloads previously accepted.

Safe workflow:

1. Version contracts and schemas.
2. Check backward/forward compatibility by producer/consumer role.
3. Build a test corpus from sanitized valid requests.
4. Run contract tests across client, gateway, and backend.
5. Roll out via canary or versioned routes when needed.
6. Monitor validation failures by schema version.
7. Maintain deprecation and rollback plans.

Do not loosen schemas indefinitely just to avoid compatibility issues; doing so expands the attack surface. Unknown fields and new enums need explicit policies.

## 12. Testing schema validation, output filtering, and error handling

Tests must verify both the response and the system state after the request. A request returning 400 that still writes to the database or emits an event is a severe defect.

| Test category | Scenario | Verification target |
|---|---|---|
| Syntax | Malformed JSON, wrong encoding | Controlled rejection, no crash |
| Schema | Missing fields, wrong types, unknown enums | Stable error code, no side effects |
| Boundary | Min/max, max+1, large arrays/deep nesting | Limits enforced before resource exhaustion |
| Unknown fields | Sending `tenantId`, `ownerId`, `role`, or `status` | No mass assignment |
| Authentication | Missing, expired, or wrong-audience token | 401 per contract |
| Function authorization | Missing scope/action | 403 or published policy |
| Object authorization | Out-of-tenant resource | Deny; consistent concealment if applicable |
| Property authorization | Sending unwritable fields | Fields remain unchanged and unexposed |
| Output filtering | Serializing entities with secret fields | Secret/internal fields omitted |
| Collections/exports | Counts, pagination, multi-tenant reports | Computed and returned only for caller's permitted data |
| Error mapping | Database/HTTP client exceptions | No stack traces, SQL, hosts, or credentials leaked |
| Error consistency | Nonexistent vs. concealed resources | Equivalent responses per concealment policy |
| Dependency failure | Timeouts, open circuit, malformed responses | Appropriate error code/status, never fail-open |
| Correlation | Multiple services handling one request | Traces/logs correlate without trusting IDs as identity |
| Schema evolution | Legacy client sending old payloads | Compatibility/deprecation matches contract |

### 12.1. Verifying no side effects on rejected requests

For write endpoints, tests should inspect:

- Database rows and transaction state.
- Outbox/event/message counts.
- Downstream call counts.
- Cache/idempotency records.
- Audit records and actor/resource scopes.
- Secrets or sensitive fields in responses/logs.

Do not assert only the status code. On authorization and validation failures, system state must uphold invariants.

### 12.2. Property-based and fuzz testing

Generate payloads from the schema and mutate types, ranges, duplicate keys, Unicode, nesting, and unknown fields. Key properties:

- Invalid inputs produce no side effects.
- System fields cannot be mass-assigned.
- Callers cannot read fields outside the allowlist.
- Tenant A cannot read or modify tenant B's resources.
- Error responses contain no secrets/internal exceptions.
- Every response conforms to the published output schema.

Save failing seeds and turn them into regression tests. Run fuzzing in isolated environments with CPU, memory, and time limits.

## 13. Monitoring and operating controls

Track these signals:

- Validation failure rates by route, schema version, and client.
- Rates of unknown fields/type mismatches or limit-exceeding payloads.
- Authorization denials by route/action and tenant reference.
- Output filtering decisions or stripped field counts at aggregate level when needed.
- Error responses by stable error code and status.
- Dependency errors, timeouts, and circuit breaker states.
- Rejected requests that produced side effects (when detected via reconciliation).
- Schema drift across gateway, OpenAPI, and backend.

Metric labels should have bounded cardinality: route template, method, error code, schema version, dependency. Never use raw user IDs, emails, resource IDs, or request IDs as labels. Detailed logs require appropriate access control and retention.

## 14. Reference architecture checklist

- [ ] Versioned schema contracts exist for every endpoint/method.
- [ ] Gateway enforces protocol, header, and body limits before deep parsing.
- [ ] Parsers, gateway, and backend interpret paths/queries/headers/bodies consistently.
- [ ] Schema validation verifies required fields, types, ranges, enums, lengths, depth, and collection sizes.
- [ ] Unknown fields and duplicate keys have clear policies; system fields never bind directly from clients.
- [ ] Business validation verifies state and authoritative data on the server.
- [ ] Authentication and function/object/property authorization execute independently of validation.
- [ ] Tenant scope comes from the verified principal/context, never directly from the body.
- [ ] All queries and collection metadata are scoped by permissions/tenant.
- [ ] Responses use DTO allowlists; entities/database rows are never serialized directly.
- [ ] Output filtering applies across fields, collections, exports, and error paths.
- [ ] Error contracts are stable, using Problem Details or another published format.
- [ ] Status codes distinguish validation, authentication, authorization, conflict, quota, and dependency failures per contract.
- [ ] Error responses never leak stack traces, SQL, internal hosts, secrets, or out-of-policy resource existence.
- [ ] Concealment policies are consistent between nonexistent and forbidden resources when required.
- [ ] Correlation IDs link logs/traces without being treated as credentials.
- [ ] Schema evolution includes compatibility tests, rollouts, and deprecation plans.
- [ ] Tests verify both responses and side effects, not just status codes.
- [ ] Fuzz/property tests cover payloads, parser differentials, and output filtering.
- [ ] Logging/metrics neither leak sensitive data nor create unbounded cardinality.

## 15. Design principles

Schema validation confirms payloads match contracts and stay within bounds; business validation confirms data fits business state; authorization decides what the caller may do on resources; output filtering decides which data may leave the server; error handling provides stable responses without disclosing implementation details.

Use versioned contracts, DTO allowlists, scoped resource lookups, centralized error mapping, and tests verifying both responses and side effects. Gateway and backend must interpret requests consistently; all success, error, collection, and export paths must obey the same tenant/property policies. **A secure API must control data before using it, before returning it, and even when errors occur.**
