# API-First, Code-First, and Keeping Contracts Synchronized with Implementation

## 1. When OpenAPI and the Actual API Diverge

A development team publishes in OpenAPI that `POST /orders` returns **201 Created**, a `Location` header, and JSON matching the `Order` schema. Yet the actual Spring controller returns **200 OK** with a JPA entity that differs from the schema. SDKs generated from OpenAPI may fail to handle it properly; frontend tests still stay "green" because mocks rely on the documentation, while production has already drifted from the contract.

This is **contract drift**: what clients are promised differs from the API's actual behavior. It does not happen only with JSON bodies, but also with URIs, methods, queries, statuses, headers, content types, authentication, error responses, and compatibility rules.

**OpenAPI** describes an HTTP API surface in a structured, machine-readable format. However, an `openapi.yaml` file does not automatically guarantee that controllers, security filters, databases, and gateways follow that specification. You need a **process to synchronize the contract with implementation**, regardless of whether you choose API-first or code-first.

This lesson belongs to the **OpenAPI Contracts** chapter of the **INTEGRATION_API_REST** module: learning REST design based on resources, URIs, HTTP methods/statuses, clear data contracts, pagination, caching, idempotency, authentication/authorization, error handling, and testing with Java/Spring or equivalent technology.

### After This Lesson, You Will Be Able To

- Explain the difference between **API-first** and **code-first**, and choose the right approach for your context.
- Define the contract's **source of truth** and change-review responsibilities.
- Design an OpenAPI 3.1 excerpt consistent with HTTP requests/responses and security.
- Use Spring MVC, validation, and OpenAPI generation from code without confusing documentation with enforcement.
- Build a **lint → diff → generate → test → publish** pipeline to detect drift.
- Evaluate breaking changes, write contract/integration tests, and handle migration scenarios.

## 2. An "API Contract" Is Broader Than a YAML File

An HTTP contract includes at least:

| Part of the Contract | Questions It Must Answer | Example |
|---|---|---|
| Resource/URI | Which resource, with what identity? | `/orders/{orderId}` |
| Method | Read, create, replace, update, delete? | `GET`, `POST` |
| Parameters | Which path/query/header inputs are allowed, required, and what constraints apply? | `size: integer, 1..100` |
| Request body | Media type, fields, requiredness, nullability, and validation | `application/json`, minimum 1 in `items` |
| Response | Status, headers, media type, and schema | `201` + `Location` + `Order` |
| Authentication/authorization | Which login mechanism and resource permissions are required? | Bearer token; only tenant-owned orders visible |
| Error contract | Stable statuses and error codes, and what details may be exposed | `409 ORDER_CONFLICT`, Problem Details |
| Compatibility | What counts as a breaking change? | Do not arbitrarily change `size` to string |
| Behavioral rules | Things OpenAPI cannot easily express completely | Order state transitions, idempotency, pagination ordering |

OpenAPI describes **communication shape and structure** well. Rules like "each `Idempotency-Key` creates at most one order", "tenant A cannot view tenant B's orders", and "the next page does not repeat elements when data is stable" require additional **descriptions, ADRs, business tests, and security tests**. Do not treat a formal specification as the entirety of business logic.

**Three kinds of evidence** should go together: (1) a reviewed specification, (2) an implementation returning correct HTTP, and (3) automated tests proving correspondence.

## 3. Where Do API-First and Code-First Differ?

**API-first (contract-first/spec-first)**: the team designs the HTTP contract first, usually in OpenAPI, and reviews it with consumers; afterwards they write controllers, generate interfaces/SDKs, and build tests based on it.

**Code-first**: the team writes resources/controllers/DTOs first, then uses annotations and tools like `springdoc-openapi` to extract OpenAPI from the application. The specification can be a generated artifact that is reviewed and published.

Do not interpret API-first as "no prototyping allowed" or code-first as "no design needed". The difference is **the primary edited source and the order of decisions**.

| Criterion | API-First | Code-First |
|---|---|---|
| Primary source of truth | Version-controlled OpenAPI specification | Code mappings, DTOs, and annotations |
| Starting a change | Review contract first | Change code, generate/review spec |
| Early consumer involvement | Easy to mock/build SDKs before backend is ready | Must export spec early for feedback |
| Reducing schema drift | Strong when generated interfaces and tests are used | Strong when the generator reflects code accurately and output is verified |
| Risks | Nice spec ignored by code; generator lacks support for all schemas | Annotations miss statuses/errors/security; accidental schema exposure |
| Best suited for | Public APIs, multi-team/SDKs, changes requiring approval | Internal APIs, small teams, Spring-centric, rapid iteration |
| Shared requirement | CI verifies spec against implementation | CI verifies implementation against published spec |

An organization can **combine** both approaches: design API-first contracts at public boundaries; use code-first for internal APIs while always diffing generated OpenAPI against an approved baseline.

## 4. Two Development Loops and Drift-Prevention Checkpoints

```mermaid
flowchart TD
  A{Choose authoring source}
  A -->|API-first| B[Author OpenAPI, review with consumers/security]
  A -->|Code-first| C[Write Spring controller/DTO/annotations]
  B --> D[Lint, compatibility diff, generate stubs/SDK]
  C --> E[Generate OpenAPI, review diff against baseline]
  D --> F[Implement and run HTTP contract tests]
  E --> F
  F --> G[Publish spec with verified build]
```

You must distinguish between the **authoring source** (where edits are made), **generated artifacts** (SDKs, interfaces, or reproducible `openapi.json`), and the **published baseline** (the version consumers are actively using). API-first does not allow editing generated stubs instead of editing the spec. Code-first does not allow hand-editing the generated spec and hoping code changes to match. Both must test **real HTTP**, not just YAML files.

## 5. OpenAPI 3.1: Order Contract Example

Suppose an application has two main operations: creating an order and reading an order. The contract uses **OpenAPI 3.1** (schemas based on JSON Schema 2020-12); APIs/tooling on other versions must verify support before switching.

```yaml
openapi: 3.1.0
info:
  title: Orders REST API
  version: 1.0.0
servers:
  - url: https://api.example.test
security:
  - bearerAuth: []

paths:
  /orders:
    post:
      operationId: createOrder
      summary: Create an order
      description: >
        Idempotency-Key applies to one logical create operation;
        the same key and same request do not create a new order within the retention window.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 160
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
          headers:
            Location:
              required: true
              schema: { type: string, format: uri-reference }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/BadRequest'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '409':
          $ref: '#/components/responses/Conflict'

  /orders/{orderId}:
    get:
      operationId: getOrder
      summary: Get an order permitted to view
      parameters:
        - name: orderId
          in: path
          required: true
          schema: { type: string }
      responses:
        '200':
          description: Order details
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '404':
          description: No order visible to caller
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT

  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      additionalProperties: false
      properties:
        customerId:
          type: string
          minLength: 1
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/OrderItemRequest'
    OrderItemRequest:
      type: object
      required: [sku, quantity]
      additionalProperties: false
      properties:
        sku: { type: string, minLength: 1 }
        quantity: { type: integer, minimum: 1 }
    Order:
      type: object
      required: [id, status, createdAt]
      properties:
        id: { type: string }
        status:
          type: string
          enum: [PENDING, PAID, CANCELLED]
        createdAt:
          type: string
          format: date-time
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        code: { type: string }

  responses:
    BadRequest:
      description: Invalid request
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Unauthorized:
      description: Missing or invalid authentication credentials
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Conflict:
      description: Business conflict or idempotency key conflict
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
```

This is an **intentionally minimal example**: a production product also needs 403/422/429/500 where appropriate, request/response examples, rate limits, authorization scopes, and business errors. `bearerFormat: JWT` is only a format hint; it **does not enable JWT verification** in the server.

### Points to Read from the Spec

- `operationId` must be **unique and stable** if SDK/code generation relies on this name.
- `path` parameters must have `required: true`.
- `POST /orders` promises **201 + Location + Order JSON**; a controller returning 200 violates this.
- `CreateOrderRequest.required` constrains the **presence** of `items`; `minItems: 1` constrains length; `customerId` authorization must still be checked in the service.
- `additionalProperties: false` is an extensibility decision for requests: clients sending extra fields outside the schema may be rejected if runtime enforces it.
- Global `security` requires bearer auth; it does not replace per-order authorization rules.
- Error responses use `application/problem+json`, with `code` as an application extension rather than a mandatory member of Problem Details.

## 6. Required, Null, Format, and Validation Easily Drift

| Intent | OpenAPI 3.1 | Runtime Verification |
|---|---|---|
| Field must be present | `required: [name]` | Validation/DTO mapping |
| Field allows null | `type: [string, 'null']` | Jackson and null handling |
| Non-empty string | `minLength: 1` | `@NotBlank` or equivalent rule |
| List with at least one element | `type: array`, `minItems: 1` | `@NotEmpty`, `@Valid` |
| Positive integer | `type: integer`, `minimum: 1` | `@Min(1)` and overflow |
| Timestamp | `type: string`, `format: date-time` | Standard JSON serialization/parsing |
| Enum | `enum` | Java enum and forward compatibility |
| Unknown fields | `additionalProperties` | Jackson unknown-property policy |

**`required` only forces a field to be present; it does not force a string to be non-empty.** OpenAPI 3.1's JSON Schema differs in part from 3.0; do not use 3.0-style `nullable: true` instead of union type `type: [string, 'null']` in 3.1. Generators, linters, and validators must support the corresponding dialect. Runtime enforcement also depends on how Bean Validation, deserialization, and error handling are enabled.

## 7. API-First in a Java/Spring Project

Workflow: **design OpenAPI → review with consumers/security → lint/diff → generate interfaces/mocks/SDK → implement Spring → HTTP/security tests → publish**.

```text
api/openapi.yaml     (authoring source)
   -> generated-api/ (do not edit manually)
   -> controller/service/DTO
   -> integration + contract tests
   -> publish corresponding version
```

Do not assume every code generator supports all of OpenAPI 3.1, especially `oneOf`, `discriminator`, or unions/nullability. Verify generated DTOs and serialization with tests. If a complex schema is unsupported, document the limitation and agree on a reviewed workaround.

**Single source of truth:** request schema changes must start in the spec. Every generated output must be reproducible; CI fails if regeneration produces unexpected diffs.

## 8. Code-First in Spring: The Controller Is the Starting Point

A team using Spring Boot can write resources and DTOs first, then use `springdoc-openapi` to expose `/v3/api-docs` (an example path under common configuration) to export OpenAPI. Dependencies and setup must match the running Spring Boot version; **do not hard-pin a version from this example**.

Illustrative controller:

```java
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import jakarta.validation.Valid;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;

@RestController
@RequestMapping("/orders")
@SecurityRequirement(name = "bearerAuth")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    @Operation(operationId = "createOrder", summary = "Create an order")
    @ApiResponses({
        @ApiResponse(responseCode = "201", description = "Created"),
        @ApiResponse(responseCode = "400", description = "Invalid request"),
        @ApiResponse(responseCode = "409", description = "Conflict")
    })
    ResponseEntity<OrderDto> create(
            @Valid @RequestBody CreateOrderRequest request,
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            Authentication authentication) {

        OrderDto order =
            service.createAuthorizedIdempotently(
                authentication, idempotencyKey, request);

        return ResponseEntity
            .created(URI.create("/orders/" + order.id()))
            .body(order);
    }

    @GetMapping("/{orderId}")
    @Operation(operationId = "getOrder", summary = "Read an order")
    ResponseEntity<OrderDto> get(
            @PathVariable String orderId,
            Authentication authentication) {
        return ResponseEntity.ok(
            service.getVisibleOrder(authentication, orderId));
    }
}
```

DTO using Jakarta Bean Validation:

```java
import java.time.OffsetDateTime;
import java.util.List;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

record OrderItemRequest(
    @NotBlank String sku,
    @Min(1) int quantity
) {}

record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderItemRequest> items
) {}

record OrderDto(
    String id,
    String status,
    OffsetDateTime createdAt
) {}
```

**This is illustrative code, not a standalone application:** it lacks `OrderService`, Spring Security configuration, the corresponding `SecurityScheme`, exception handlers, OpenAPI descriptions/response schemas, validation error mapping, and tests. Adding `@SecurityRequirement` alone does not make an endpoint require a token: **Spring Security must enforce it**.

### Where Generated Specs Can Differ from Expectations

- `@ApiResponse(responseCode="201")` is declared, yet the service throws an exception mapped to 200/500.
- `@Valid` is missing, or validation only runs in code while the generated schema lacks `minItems`/`minLength`.
- `@NotBlank`/`@NotEmpty` in the DTO does not replace `customerId` authorization.
- `Location` header, `Idempotency-Key`, and error content types are omitted from descriptions.
- A Jackson DTO renames a property with `@JsonProperty`, yet OpenAPI annotations do not reflect it accurately.
- Nullability, enum values, polymorphism, and Java time serialization differ from what the generator assumes.
- The controller is role-protected, yet the spec only states generic bearer auth.
- `OrderDto` response omits fields that a previously published spec required.

Therefore, **"OpenAPI generated successfully" does not mean "the API conforms to the published contract"**.

## 9. Connecting Security Specs to Runtime Security

The OpenAPI contract describes the mechanism:

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
security:
  - bearerAuth: []
```

**However, the server itself must configure** token verification, issuer/audience, expiry, signature, and per-resource authorization. In Spring Security, authentication may be handled by OAuth2 Resource Server or an appropriate mechanism; OpenAPI does not create filters automatically.

Contracts and tests must separate:

- **401 Unauthorized**: missing or invalid authentication credentials; typically includes `WWW-Authenticate` per scheme.
- **403 Forbidden**: authenticated but not permitted.
- **404 Not Found**: can be used to hide resource existence per policy, but must be documented and tested consistently.

Example: a user belonging to tenant A sends `GET /orders/{id}` for tenant B. Even if `id` matches the string schema, runtime must **not return B's order**. That cannot be proven by `security: bearerAuth` in YAML.

### Tooling Warnings and Data Leakage

- Control access to documentation endpoints like `/v3/api-docs` and the docs UI according to organizational policy; documentation can reveal internal routes/capabilities.
- Never place real tokens, passwords, secrets, sensitive internal endpoints, or real personal data in examples.
- Do not use `@Schema(hidden=true)` as a runtime data-hiding mechanism: DTOs/serializers and permissions decide the actual body.
- If only some operations are public, they can declare `security: []` to override global security; review carefully and test **truly public** endpoints to avoid accidentally exposing the entire API.
- Role/scope and ownership authorization must be tested; adding requirements in the spec is purely descriptive.

## 10. Contract Synchronization Requires Different CI Gates

| Check Gate | Purpose |
|---|---|
| **Parse/validate** | Valid YAML/JSON, `$ref` targets exist, and OpenAPI structure is valid |
| **Lint** | Consistent `operationId`, naming, security, errors, and pagination |
| **Compatibility diff** | Compare new version with published baseline, detect breaking changes |
| **Generate/reproducibility** | Regenerating SDK/interfaces/spec produces no unexpected diffs |
| **HTTP contract tests** | Runtime returns right methods, statuses, headers, JSON, and error schemas |
| **Security/consumer tests** | Authentication, tenant/role checks, and legacy clients still work |
| **Release gate** | Spec/SDK published together with the exact verified build |

**API-first:** lint source spec → generate interfaces/SDK → implement → test HTTP against spec. **Code-first:** build controller/DTO → export OpenAPI → review diff against baseline → test HTTP. Tools such as **Spectral**, **openapi-diff**, and **OpenAPI Generator** are examples; 3.1 support, configuration, and breaking-change rules vary by version. Do not treat lint tools as a substitute for behavioral testing.

Simply checksumming a YAML file will not catch a controller changing from `201` to `200`. You must **test actual responses** and compare code-first output against the published contract.

## 11. Breaking Changes Must Be Viewed from the Consumer's Perspective

| Change | Typical Assessment |
|---|---|
| Removing an operation or changing GET to POST | Breaking: alters URI/method contract |
| Changing request `quantity` from integer to string | Breaking: parsing and SDK change |
| Adding a **required** request field | Breaking: old clients do not send it |
| Tightening max `size` from 100 → 20 | Potentially breaking: old requests become 400 |
| Replacing `201 + Location` with `200` | Breaking for consumers relying on status/header |
| Removing a required response field | Breaking or high risk |
| Adding an optional response field | Usually compatible, though strict clients may fail |
| Adding a response enum value | Risky for exhaustive switch statements |
| Changing auth/permission policy | Potentially breaking for accessibility |
| Changing default sort/pagination | Behaviorally breaking even when JSON shape is unchanged |

**Requests and responses have asymmetric compatibility directions:** requiring clients to send an additional request field differs from the server returning an additional response field. Clarify which cases affect consumers before labeling a change "non-breaking". When intentionally breaking a contract, establish a versioning/migration plan, deprecation, and consumer tests; never silently drop an old API.

## 12. Ensuring Error Contracts Are Not Forgotten

An API spec may be very thorough for 200/201 yet omit error responses, leaving SDKs unaware of how to parse `application/problem+json`. Each operation should publish **the errors that actually apply**: 400, 401, 403, 404, 409, 422, 429, or 5xx as designed.

Response example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-conflict",
  "title": "Order conflict",
  "status": 409,
  "code": "ORDER_CONFLICT",
  "detail": "The order cannot be updated in its current state."
}
```

`type/title/status/detail` are common members of **Problem Details (RFC 9457)**; `code` is an API-defined extension. Clients should not infer retry behavior from the `detail` string, because text can change or be localized.

In Spring, you must test **`@ControllerAdvice`/exception mappings and security filters**: authentication errors can be emitted before the controller, so method-level annotations are **not enough** to describe actual 401/403 behavior.

## 13. Contract Tests: Verifying HTTP Responses Against the Spec

**Unit testing a DTO is not enough.** You must invoke HTTP through Spring MVC/security filters and verify:

- Method/path/query parsing and validation.
- Status/`Location`/`Content-Type`/`Cache-Control` when required by the contract.
- Response body fields/types/requiredness/nullability.
- Authentication/authorization and errors.
- Pagination/cursor/idempotency at contract boundaries.
- Body variants for both success and error paths, not just happy paths.

MockMvc example (assuming security fixtures and a corresponding service mock):

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;

mockMvc.perform(post("/orders")
        .with(user("buyer"))
        .header("Idempotency-Key", "checkout-123456")
        .contentType("application/json")
        .content("""
            {"customerId":"c-1",
             "items":[{"sku":"SKU-1","quantity":2}]}
            """))
    .andExpect(status().isCreated())
    .andExpect(header().string("Location",
        org.hamcrest.Matchers.matchesPattern(".*/orders/.+")))
    .andExpect(content().contentTypeCompatibleWith("application/json"))
    .andExpect(jsonPath("$.id").isString())
    .andExpect(jsonPath("$.status").exists());

mockMvc.perform(post("/orders")
        .with(user("buyer"))
        .header("Idempotency-Key", "checkout-123456")
        .contentType("application/json")
        .content("""
            {"customerId":"c-1","items":[]}
            """))
    .andExpect(status().isBadRequest());
```

This is an **illustrative test snippet**, not a standalone runnable class. If the application enables session-based CSRF protection, configure CSRF tests accordingly. If testing a JWT Resource Server, use a token/claims fixture or an appropriate mock JWT tool instead of only `user("buyer")`.

### Contract Validators Differ from Manual Assertions

MockMvc helps verify concrete behavior; adding an **OpenAPI response validator** can check response JSON/status/media types against the schemas in the spec. However, a validator does not know that user B must not see order A unless there is a **dedicated security test**.

Tests must also include **negative cases**. An API that is contract-compliant on 201 but returns 500 for `items=[]` still violates its published contract for 400.

## 14. Systematically Turning Specs into Test Cases

Do not test only the happy path. For `createOrder`, turn each constraint into an independent test:

| Contract Rule | Mandatory HTTP Test |
|---|---|
| `Idempotency-Key` required | Missing header → published error |
| `items.minItems=1`, `quantity.minimum=1` | Empty array or `quantity=0` → validation error |
| `201 + Location + Order` | Verify actual status, URI, and body |
| Bearer authentication | No token → 401; wrong tenant → no data leaked |
| `409` conflict | Same key, different payload → stable error code and no new record |
| `createdAt` date-time, status enum | JSON serializes according to schema |

Schema-driven tests can generate varied inputs to verify data types; **business invariants** such as authorization and duplicate prevention still require dedicated integration tests.

## 15. Synchronizing Both Published Specs and Running Servers

The spec and source code may be in sync in CI while **deployment** runs an older binary or a gateway rewrites paths/headers. Tie builds/releases to the OpenAPI version or hash; smoke-test several operations via the **public gateway URL**, not just MockMvc. Pay special attention to status, `Location`, `Content-Type`, path prefixes, and authentication in real environments.

`servers.url` can differ across staging/production; configure it per environment rather than hard-coding one hostname. With code-first, review the **generated diff** as a public API change. Do not treat Swagger UI screenshots or YAML checksums as sole proof of runtime correctness.

## 16. PR/Release Policies to Prevent Contract Drift

- **API-first:** update OpenAPI before or within the PR, regenerate interfaces/SDKs, and run HTTP tests against the reviewed contract.
- **Code-first:** update controllers/DTOs/annotations, regenerate OpenAPI, and review the diff against the published baseline.
- **Both:** breaking changes require owner/consumer approval; auth/tenant policies must have security tests.
- **Release:** publish specs/SDKs together with the build that passed contract tests; do not deploy behavior that breaks the baseline outside a migration plan.
- **When generators lack support:** document the limitation and add targeted tests instead of silently editing generated output.

**Anti-pattern:** a controller changes `201` to `200`, the test only checks that the body is non-null, and the spec still says `201`. Status/header test gates and contract diffs must fail the PR.

## 17. Practice Exercise: Refactoring the Orders API

Current controller:

```java
@PostMapping("/orders")
public OrderEntity create(@RequestBody OrderEntity input) {
    return service.save(input);
}
```

Frontend expects `201 + Location`; requests have `customerId` and at least one item with a positive quantity; authentication, strict tenant scoping, and Problem Details validation errors are required. Do the following:

1. Write OpenAPI 3.1 for POST and GET by ID, including schemas, security, statuses/errors, and `Location`.
2. For **API-first**, outline the authoring source, review, generation, implementation, and CI gates; for **code-first**, refactor to DTOs + `@Valid`, export OpenAPI, and review the diff.
3. Write MockMvc tests for 201/Location, invalid body, missing auth, wrong tenant, and 409.
4. Classify breaking changes: adding an optional response field, adding a required request field, changing `quantity` from integer to string.
5. Explain why `security: bearerAuth` in the spec does not replace runtime authorization.

**Hint:** APIs with multiple independent SDKs/clients often benefit from API-first; an internal Spring team may choose code-first. Both still need HTTP tests, security tests, compatibility diffs, and version management.

## 18. Pre-Release OpenAPI Contract Checklist

- [ ] Clearly chose API-first or code-first per endpoint and **one primary authoring source**.
- [ ] Published baseline version, owner, and breaking-change review process established.
- [ ] Methods, URIs, `operationId`, and path/query/header params are accurate and stable.
- [ ] Request/body schemas reflect requiredness/nullability/min/max/enums and runtime validation.
- [ ] Success responses include statuses, `Content-Type`, and headers like `Location`/`ETag` where needed.
- [ ] Error responses have appropriate statuses/media types/schemas and stable error codes.
- [ ] Security schemes, operation requirements, and resource/tenant permissions are tested separately.
- [ ] No JPA entities, secrets, stack traces, or PII exposed via schemas/examples/runtime.
- [ ] OpenAPI validator/linter runs in CI with the right version/dialect.
- [ ] Spec/SDK/generated code are reproducible; no uncontrolled edits to generated output.
- [ ] CI diffs the new spec against the published baseline and flags breaking changes.
- [ ] Contract tests invoke real HTTP, not just compare DTOs or read annotations.
- [ ] Negative tests cover 400/401/403/404/409 per contract.
- [ ] Integration/smoke tests check gateway/path prefixes, content negotiation, and `Location`.
- [ ] Spec is released alongside the matching build/deployment; consumer migration is planned.

## 19. Conclusion

**Both API-first and code-first can produce high-quality REST APIs** if the team defines the **source of truth**, reviews changes, and requires the implementation to prove contract conformance. API-first prioritizes consumer alignment before coding; code-first prioritizes describing from actual mappings/DTOs. Neither approach eliminates drift automatically.

The ultimate goal is not creating a pretty OpenAPI file, but ensuring **what the spec publishes is what clients actually receive over HTTP** — including statuses, headers, schemas, errors, and access control. Treat OpenAPI, CI compatibility checks, HTTP contract tests, and security tests as **one unified chain of evidence** from design to release.
